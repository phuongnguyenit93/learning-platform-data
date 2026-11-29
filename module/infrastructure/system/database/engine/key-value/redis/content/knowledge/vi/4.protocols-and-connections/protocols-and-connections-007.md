# Thời gian chờ kết nối, thời gian chờ lệnh và hủy yêu cầu trong Redis

Trong hệ thống dùng Redis làm cache, lưu trạng thái phiên, bộ đếm, hàng đợi hoặc xử lý Streams, ứng dụng cần biết **mất bao lâu để kết nối**, **được chờ bao lâu để nhận kết quả một lệnh** và **điều gì xảy ra khi ứng dụng ngừng chờ**. Ba câu hỏi này liên quan với nhau nhưng không có cùng đáp án.

Một lỗi rất dễ gây mất dữ liệu hoặc thực hiện thao tác hai lần là hiểu **command timeout** theo nghĩa “Redis đã hủy lệnh”. Thực tế, timeout thường cho biết **client không nhận được kết quả trong thời hạn của nó**. Redis có thể chưa thấy lệnh, đang thực thi lệnh, hoặc đã thực thi xong nhưng phản hồi chưa về tới ứng dụng. Bài học thuộc chương **Giao thức và kết nối** của module Redis, đi từ giao thức RESP và kết nối TCP đến cách đặt timeout cho Java client, thao tác hủy phù hợp và chiến lược xử lý kết quả chưa chắc chắn.

## 1. Vòng đời một yêu cầu Redis

Thông thường, một Redis client trao đổi lệnh và phản hồi qua kết nối TCP theo giao thức **RESP** (Redis Serialization Protocol). Khi dùng TLS, dữ liệu RESP được truyền bên trong kênh TLS. Ứng dụng có thể dùng một kết nối chia sẻ, connection pool hoặc nhiều kết nối riêng cho các kiểu công việc khác nhau.

~~~mermaid
sequenceDiagram
    participant App as Ứng dụng Java
    participant Client as Redis client / pool
    participant Net as TCP / TLS / mạng
    participant Redis as Redis server
    App->>Client: Mượn kết nối hoặc gửi lệnh
    opt Chưa có kết nối sẵn
        Client->>Net: DNS, TCP connect, TLS nếu bật
        Net->>Redis: Thiết lập phiên TCP/TLS
        Redis-->>Client: Phiên sẵn sàng; AUTH/HELLO khi cần
    end
    Client->>Net: Gửi yêu cầu RESP
    Net->>Redis: Chuyển lệnh
    Redis->>Redis: Xếp lịch, thực thi, tạo phản hồi
    Redis-->>Net: Phản hồi RESP
    Net-->>Client: Dữ liệu nhận được
    Client-->>App: Kết quả hoặc lỗi
~~~

Trong một yêu cầu điển hình, ứng dụng có thể chờ ở nhiều công đoạn:

1. **Đợi lấy kết nối** từ pool khi mọi kết nối đang bận.
2. **Phân giải tên máy và thiết lập TCP** nếu cần mở kết nối mới.
3. **Bắt tay TLS, xác thực và khởi tạo phiên** như AUTH/HELLO, tùy cách cấu hình.
4. **Đưa lệnh vào hàng đợi phía client**, ghi dữ liệu lên socket và chờ Redis xử lý.
5. **Đọc phản hồi** từ Redis và hoàn thành tác vụ ứng dụng.

Không nên giả định chỉ một tham số timeout có thể kiểm soát chính xác tất cả các bước trên. Phạm vi tính thời gian của từng tham số phụ thuộc thư viện Java, phiên bản và cấu hình kết nối.

| Loại giới hạn thời gian | Đơn vị thường gặp | Nơi cấu hình | Khi hết hạn |
| --- | --- | --- | --- |
| **Pool acquisition timeout** | ms, s | Pool phía ứng dụng | Không mượn được kết nối trong thời hạn; chưa nhất thiết gửi lệnh Redis. |
| **Connect timeout** | ms, s | TCP socket / Redis client | Nỗ lực thiết lập TCP tới địa chỉ đích vượt thời hạn. |
| **TLS / handshake timeout** | ms, s | Client hoặc thư viện TLS | Không hoàn thành các bước thiết lập phiên đúng hạn. |
| **Command timeout** | ms, s | Redis client | Client không nhận đủ kết quả lệnh theo deadline; trạng thái thực thi phía Redis có thể chưa rõ. |
| **Read / socket timeout** | ms, s | Thư viện mạng, nếu có | Không đọc được dữ liệu theo chính sách socket; cần xem cách thư viện ánh xạ thành lỗi lệnh. |
| **Redis server timeout** | s | Tham số **timeout** của Redis | Redis có thể đóng client thông thường đã nhàn rỗi quá lâu; không phải deadline cho một lệnh. |
| **Thời gian chờ của lệnh blocking** | ms hoặc s tùy lệnh | Tham số của chính lệnh Redis | Redis ngừng chờ điều kiện và trả kết quả timeout của lệnh blocking. |

Cần phân biệt **deadline cho toàn bộ thao tác nghiệp vụ** với từng timeout kỹ thuật. Chẳng hạn HTTP request có deadline 800 ms, trong khi connect timeout là 2 giây và command timeout là 3 giây. Nếu không phối hợp các hạn mức, một yêu cầu ở tầng dưới có thể tiếp tục chạy sau khi HTTP request đã hết thời gian.

## 2. Connect timeout: giới hạn thời gian thiết lập kết nối

### 2.1. Điều gì được tính là kết nối thành công?

Để gửi lệnh, client cần có một đường giao tiếp có thể sử dụng. Đối với Redis trên TCP, quá trình có thể gồm:

- Phân giải DNS của hostname thành địa chỉ IP.
- Thử thiết lập kết nối TCP tới Redis hoặc địa chỉ proxy/load balancer.
- Thực hiện bắt tay TLS nếu Redis yêu cầu TLS.
- Gửi các lệnh khởi tạo cần thiết như AUTH, HELLO, SELECT; trong Redis Cluster, client còn có thể cần thông tin topology.

**Connect timeout** thường giới hạn công đoạn **TCP connect**. Không mặc định xem nó là ngân sách thời gian chung cho DNS, TLS, xác thực, khám phá cluster và lệnh đầu tiên. Một số client có chính sách deadline riêng cho những bước này.

Ví dụ:

- TCP connect được phép chờ tối đa **2 giây**.
- Sau khi TCP hoàn thành, client còn phải bắt tay TLS và xác thực.
- Lệnh GET đầu tiên tiếp tục chịu **command timeout**.

Vì thế, “connect timeout 2 giây” không có nghĩa toàn bộ quá trình từ lúc khởi tạo Redis client đến khi ứng dụng nhận được GET chắc chắn xong trong 2 giây.

### 2.2. Các nguyên nhân connect timeout

| Nguyên nhân | Biểu hiện | Cần kiểm tra |
| --- | --- | --- |
| Sai địa chỉ, cổng hoặc DNS | Không thể tới máy chủ, lỗi phân giải hostname | Host/port, bản ghi DNS, cấu hình service discovery. |
| Mạng không thông hoặc firewall chặn | TCP connect treo rồi hết hạn, hoặc connection refused | Đường đi, security group, firewall, route, proxy. |
| Redis hoặc proxy quá tải khi nhiều client kết nối cùng lúc | Tăng lỗi tạo kết nối trong giờ cao điểm | Số client, giới hạn **maxclients**, backlog, connection churn. |
| Dịch vụ dùng TLS nhưng client cấu hình sai | TCP có thể kết nối, sau đó handshake thất bại | TLS endpoint, chứng chỉ, SNI, giao thức được bật. |
| Redis Cluster đổi topology hoặc failover | Kết nối tới node cũ lỗi, topology cập nhật chậm | Cluster-aware client, seed node và cơ chế reconnect. |

Trong lỗi **connection refused**, hệ điều hành có thể báo lỗi ngay thay vì đợi hết connect timeout; còn khi gói TCP bị drop im lặng, connect timeout có khả năng là giới hạn quyết định. Các lỗi như **NOAUTH** hoặc **WRONGPASS** là lỗi xác thực; tăng connect timeout thường không giải quyết được.

### 2.3. Nguyên tắc thiết kế

Đặt connect timeout **hữu hạn** và phù hợp với độ trễ giữa ứng dụng và Redis. Với Redis cùng vùng mạng, một mức cỡ vài giây có thể là điểm bắt đầu để thử nghiệm, nhưng không có giá trị cố định đúng cho mọi hệ thống. Kết hợp retry có **giới hạn số lần**, **exponential backoff** và **jitter** để tránh nhiều replica cùng tạo bão kết nối sau sự cố.

Không nên khởi tạo và đóng một Redis client mới cho mỗi HTTP request. Phần lớn Java client như Lettuce quản lý kết nối lâu dài và tự reconnect. Phần cấu hình pool, nếu sử dụng, cần cân đối với số pod và giới hạn kết nối thực tế của Redis.

## 3. Command timeout: thời gian ứng dụng chờ kết quả lệnh

### 3.1. Timeout không đồng nghĩa lệnh bị rollback

**Command timeout** là thời hạn mà client áp dụng cho việc đợi kết quả. Trong thời gian đó có thể xảy ra các công đoạn:

~~~mermaid
flowchart LR
    A["Ứng dụng gửi lệnh"] --> B["Hàng đợi client"]
    B --> C["Gửi qua TCP"]
    C --> D["Redis nhận và thực thi"]
    D --> E["Gửi phản hồi"]
    E --> F["Client nhận kết quả"]
    T["Deadline lệnh hết hạn"] -.-> B
    T -.-> C
    T -.-> D
    T -.-> E
~~~

Phạm vi đo timeout có thể bao gồm cả thời gian chờ lệnh trong hàng đợi, thời gian truyền mạng và thời gian nhận phản hồi. Chi tiết thời điểm bắt đầu đếm và cách xử lý lệnh đã timeout phụ thuộc client. Redis server thường không biết deadline của ứng dụng đối với các lệnh thông thường.

Giả sử ứng dụng gửi:

~~~redis
INCR stats:page-views
~~~

Sau 3 giây, Java client báo **TimeoutException**. Có ít nhất ba khả năng:

1. Lệnh chưa được gửi tới Redis, do đang xếp hàng ở client hoặc kết nối bị lỗi.
2. Redis đã nhận và đang xử lý, hoặc đang chờ điều kiện của một lệnh blocking.
3. Redis đã tăng bộ đếm thành công nhưng phản hồi đến muộn hoặc bị mất trên đường về.

Nếu tự động gửi lại **INCR** sau timeout mà lần đầu thực tế đã thành công, bộ đếm có thể tăng **hai lần**. Redis không tự tạo giao dịch phân tán giữa ứng dụng và mạng để khôi phục trạng thái “chắc chắn chưa chạy”.

### 3.2. Ví dụ về deadline

| Mốc | Sự kiện |
| --- | --- |
| 0 ms | Ứng dụng gửi **INCR orders:processed**. |
| 15 ms | Lệnh tới Redis và được thực thi; bộ đếm tăng một đơn vị. |
| 25 ms | Redis đưa phản hồi vào kênh TCP. |
| 3000 ms | Client vẫn chưa nhận được phản hồi hợp lệ; command timeout 3 giây hết hạn. |
| Sau 3000 ms | Ứng dụng thấy lỗi timeout dù thay đổi dữ liệu có thể đã xảy ra. |

Đây là một tình huống minh họa, không khẳng định TCP luôn có thể mất phản hồi theo trình tự đó. Mục đích là nhấn mạnh việc **thiếu phản hồi không chứng minh thiếu tác dụng phụ**.

### 3.3. Lý do một lệnh GET cũng có thể timeout

GET thường có thời gian thực thi phía Redis ngắn, nhưng vẫn có thể mất nhiều thời gian từ góc nhìn ứng dụng khi:

- Ứng dụng xếp nhiều lệnh vào cùng kết nối đang bận hoặc đang chờ lệnh trước.
- Có nhiều lượt kết nối lại, thay đổi topology, hoặc phát sinh độ trễ mạng.
- Redis gặp tải lớn, lệnh dài đang chiếm event loop hoặc máy chủ thiếu tài nguyên.
- TLS/proxy, client event loop hoặc thread ứng dụng bị nghẽn.
- Pool bão hòa khiến thời gian đợi kết nối chiếm hết ngân sách nghiệp vụ.

**SLOWLOG** chỉ ghi nhận các lệnh vượt ngưỡng thời gian thực thi trên server, và không phản ánh toàn bộ thời gian truyền mạng hay xếp hàng phía client. Không thấy lệnh trong SLOWLOG chưa đủ để kết luận Redis request end-to-end không chậm.

### 3.4. Cách chọn command timeout

Chọn theo **độ trễ đo được**, độ ưu tiên nghiệp vụ và kiểu lệnh:

- GET/SET cache thường có deadline ngắn hơn một tác vụ nền dùng lệnh blocking.
- Truy vấn có dữ liệu lớn, pipeline lớn hoặc quá trình failover cần chính sách phù hợp thay vì sao chép cùng một giá trị mọi nơi.
- Đặt timeout ứng dụng trong mối quan hệ với deadline HTTP, số lần retry và giới hạn retry tổng.
- Với tải tăng cao, đo latency trung vị, p95/p99 và tỷ lệ lỗi timeout trước khi tăng hạn mức; timeout quá dài có thể khiến request bị treo lâu và chiếm tài nguyên.

Một command timeout lớn có thể làm lỗi bị phát hiện chậm, nhưng timeout quá nhỏ lại tạo ra nhiều kết quả chưa rõ và retry dư thừa. **Không dùng tăng timeout để thay cho việc điều tra bottleneck.**

## 4. Hủy yêu cầu: hủy ở tầng nào và tác dụng tới đâu?

Ứng dụng có thể chủ động ngừng chờ do người dùng đóng trang, HTTP request bị hủy, Java Future bị cancel hoặc deadline vượt quá giới hạn. Tuy nhiên **hủy công việc phía ứng dụng** và **hủy việc Redis đã nhận lệnh** là hai việc khác nhau.

### 4.1. Theo giai đoạn thực thi

| Lệnh đang ở đâu? | Điều ứng dụng có thể làm | Có đảm bảo Redis chưa thực thi? |
| --- | --- | --- |
| Chưa đưa vào client hoặc chưa mượn được kết nối | Ngừng tạo tác vụ, hủy chờ pool | Có thể biết chưa gửi nếu ứng dụng kiểm soát chắc chắn giai đoạn này. |
| Trong hàng đợi phía client, chưa gửi qua socket | Một số thư viện hỗ trợ loại lệnh khỏi hàng đợi hoặc hủy Future | **Phụ thuộc thư viện và thời điểm**; có race khi lệnh vừa được dispatch. |
| Đã ghi lên socket | Hủy Future/callback, đóng kết nối nếu cần | **Không**. Lệnh có thể đã tới Redis. |
| Redis đang thực thi lệnh thông thường | Không có lệnh RESP chung kiểu “CANCEL request-id” để hoàn tác mọi lệnh | **Không**. |
| Redis đã thực thi và đang trả phản hồi | Client có thể ngừng nhận/hiển thị kết quả | **Không**. Tác dụng phụ đã xảy ra. |

Đối với các lệnh Redis thông thường, không tồn tại cơ chế “lệnh nào cũng có thể được hủy và rollback chỉ bằng việc đóng socket”. Một lệnh ghi đã thực thi vẫn có thể còn trong dữ liệu, AOF hoặc được replication theo cơ chế tương ứng.

Ngoài ra, nhiều Redis client cho phép **pipelining**: gửi nhiều lệnh liên tiếp mà chưa đọc phản hồi. Với một kết nối TCP, các phản hồi tuân theo thứ tự yêu cầu phù hợp với giao thức. Nếu một lệnh bị timeout nhưng kết nối còn được dùng lại, thư viện phải giữ việc ghép yêu cầu và phản hồi chính xác. Vì vậy, **không tự đọc/đẩy bỏ byte từ socket RESP để “bỏ qua” một phản hồi chậm**; sử dụng API đã được client hỗ trợ.

### 4.2. Java Future và việc ngừng chờ

Ví dụ dưới đây minh họa cơ chế chờ kết quả có thời hạn khi dùng **Lettuce**:

~~~java
import io.lettuce.core.RedisFuture;
import io.lettuce.core.api.StatefulRedisConnection;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public class RedisTimeoutExample {
    public static long increment(
            StatefulRedisConnection<String, String> connection)
            throws InterruptedException, ExecutionException, TimeoutException {

        RedisFuture<Long> pending =
                connection.async().incr("counter:page-views");

        // Deadline của phía gọi: chờ tối đa 3 giây.
        // Nó không chứng minh Redis dừng thực thi sau 3 giây.
        return pending.get(3, TimeUnit.SECONDS);
    }
}
~~~

Nếu **get(3, TimeUnit.SECONDS)** ném **TimeoutException**, Java thread không còn chờ trong lời gọi đó, nhưng Future hoặc yêu cầu có thể vẫn đang xử lý. **Future.get với timeout không tự động cancel Future**. Ngay cả khi mã gọi **pending.cancel(...)**, không thể mặc định kết luận lệnh **INCR** đã được thu hồi khỏi Redis.

Trong ứng dụng thực, cần quản lý vòng đời client/connection và đặt chính sách xử lý riêng cho kết quả chưa rõ. Đừng thêm một lệnh **INCR** nữa chỉ vì lời gọi trước timeout.

### 4.3. Đóng kết nối không phải rollback

Khi ứng dụng đóng socket:

- Các lệnh **chưa tới server** có thể không được thực thi.
- Các lệnh **đã được Redis thực thi** vẫn có tác dụng.
- Một số lệnh **đang block chờ dữ liệu** có thể được Redis giải phóng khi phát hiện kết nối đã đóng.
- Một thao tác script/function đã chạy có thể không lập tức dừng theo việc đóng kết nối từ client.

Thời gian Redis phát hiện socket đứt còn phụ thuộc TCP và mạng trung gian. Đây là lý do cần phân biệt sự cố **mất kết nối**, **timeout lệnh**, **hủy Future** và **hủy tác vụ ở server**.

## 5. Các lệnh blocking và cơ chế hủy có chủ đích

Redis có những lệnh chờ điều kiện thay vì trả phản hồi ngay, như **BLPOP**, **BRPOP**, **BZPOPMIN**, **XREAD BLOCK** và **XREADGROUP BLOCK**. Thời gian chờ của lệnh là một tham số riêng, không phải command timeout của Java client.

### 5.1. Tạo thứ tự timeout hợp lý

Ví dụ một worker đợi phần tử trong List tối đa 5 giây:

~~~redis
BLPOP queue:demo 5
~~~

Nếu Java client đặt command timeout **2 giây**, ứng dụng có thể báo timeout trước khi **BLPOP** hết thời gian chờ phía Redis. Trong lúc client đã ngừng chờ, kết nối/server có thể vẫn mang trạng thái chờ tùy cơ chế thư viện và thời điểm đóng kết nối. Với **BLPOP**, phần tử đã lấy ra sẽ bị xóa khỏi List; retry mù có thể làm ứng dụng mất kiểm soát phần tử đã lấy hoặc đợi một phần tử khác.

Một nguyên tắc hữu ích là: **command timeout của lời gọi blocking nên lớn hơn thời gian BLOCK của Redis cộng phần dự phòng cho mạng và xử lý phản hồi**, trừ khi ứng dụng cố ý thiết kế cơ chế hủy độc lập. Đối với lệnh có BLOCK bằng 0 (đợi vô hạn), nên có một chiến lược riêng cho dừng worker, reconnect và khôi phục trạng thái.

Ví dụ chờ Stream tối đa 5.000 mili giây:

~~~redis
XREAD COUNT 10 BLOCK 5000 STREAMS events:orders $
~~~

Tham số **BLOCK** của XREAD là **mili giây**, còn tham số thời gian chờ của **BLPOP** là **giây** (cú pháp còn phụ thuộc phiên bản Redis). Không đổi đơn vị tùy tiện giữa các lệnh.

### 5.2. CLIENT UNBLOCK

Redis có lệnh quản trị **CLIENT UNBLOCK** dành cho **client đang block bởi lệnh blocking**. Quy trình minh họa trên môi trường thử nghiệm:

Kết nối A:

~~~redis
CLIENT ID
~~~

Giả sử kết quả là **123**. Tiếp theo trên chính kết nối A:

~~~redis
BLPOP queue:demo 0
~~~

Từ kết nối quản trị B, có đủ quyền ACL:

~~~redis
CLIENT UNBLOCK 123 ERROR
~~~

Redis sẽ chủ động bỏ trạng thái block của client 123 và trả lỗi theo chế độ **ERROR**. Có thể dùng **TIMEOUT** để tạo phản hồi tương tự trường hợp lệnh blocking hết thời gian chờ. Phản hồi của **CLIENT UNBLOCK** cho biết số client đã được unblocking, không phải trạng thái rollback của bất kỳ lệnh ghi nào.

**CLIENT UNBLOCK chỉ áp dụng cho client đang bị block**, không phải cơ chế hủy chung cho GET, SET, INCR, Lua script hoặc mọi request bất kỳ. Đừng sử dụng một client ID cũ mà không kiểm tra vì kết nối có thể đã thay đổi.

### 5.3. Các cơ chế đặc biệt khác

- **CLIENT KILL** đóng kết nối client được chỉ định. Nó có thể giải phóng các kết nối bị treo, nhưng **không đảo ngược lệnh đã thực thi**. Cần quyền quản trị tương ứng và thận trọng khi lựa chọn client ID.
- **SCRIPT KILL** có thể chấm dứt một Lua script đang chạy **khi script chưa thực hiện thao tác ghi**; nếu đã ghi, Redis không cho dừng theo cơ chế thông thường vì cần giữ tính nguyên tử. Các phiên bản có Redis Functions cũng có cơ chế **FUNCTION KILL** với điều kiện tương tự. Đây là công cụ xử lý tình huống đặc biệt, không phải API hủy giao dịch ứng dụng.
- **UNSUBSCRIBE** hoặc **PUNSUBSCRIBE** dừng đăng ký kênh Pub/Sub; đây là quản lý subscription, không hoàn tác thông điệp đã gửi.

Đối với các quy trình xử lý công việc có yêu cầu khôi phục, **Redis Streams consumer groups** có cơ chế **XACK** và pending entries để theo dõi việc xác nhận xử lý. Cơ chế này thường phù hợp hơn việc dựa hoàn toàn vào **BLPOP** và giả định timeout đồng nghĩa công việc chưa được nhận.

## 6. Timeout trên Redis server và timeout ở tầng mạng

Một số tham số dễ bị đặt nhầm khi thiết kế deadline:

~~~conf
# Redis server: 0 nghĩa là không tự đóng client thông thường do idle.
timeout 0

# TCP keepalive dùng để thăm dò đường kết nối ở tầng TCP.
tcp-keepalive 300

# Số client kết nối đồng thời tối đa (ví dụ).
maxclients 10000
~~~

| Tham số | Điều nó kiểm soát | Điều nó không đảm bảo |
| --- | --- | --- |
| **timeout** trong redis.conf | Chính sách đóng kết nối client thông thường không tương tác trong một khoảng thời gian | Không phải deadline cho GET/SET/INCR đang chạy; không phải connect timeout của Java. |
| **tcp-keepalive** | Các thăm dò TCP do hệ điều hành triển khai; hỗ trợ phát hiện peer không còn hoạt động | Không bảo đảm một lệnh Redis hoàn thành đúng hạn; không phải lệnh PING tầng Redis. |
| **maxclients** | Số lượng client Redis được nhận đồng thời, phụ thuộc giới hạn OS | Không phải ngưỡng số lệnh/giây hay thời gian chờ khi pool ứng dụng bị đầy. |

Với connection pool, Redis có thể giữ socket lâu trong trạng thái idle. Nếu **timeout** trên Redis server là số dương, Redis có thể đóng kết nối đó trước lần sử dụng tiếp theo. Nếu NAT, firewall hay load balancer có **idle timeout** ngắn hơn, chúng có thể làm kết nối không sử dụng được ngay cả khi Redis có **timeout 0**.

TCP keepalive chỉ giúp quản lý trạng thái kết nối mạng; gói keepalive **không tương đương lệnh Redis và không làm mới TTL của key**. Timeout của pool, keepalive và reconnect phía Java phải được thiết kế tương thích với đường truyền thực tế.

## 7. Cấu hình phía Java với Spring Boot và Lettuce

Đối với ứng dụng dùng **Spring Boot 3.x**, **Spring Data Redis** và client **Lettuce**, có thể tham khảo cấu hình sau:

~~~yaml
spring:
  data:
    redis:
      host: redis.internal.example
      port: 6379

      # Thời gian chờ thiết lập TCP trong phạm vi hỗ trợ của client.
      connect-timeout: 2s

      # Thời gian chờ thực thi / nhận kết quả lệnh Redis phía ứng dụng.
      timeout: 3s

      lettuce:
        pool:
          max-active: 12
          max-idle: 8
          min-idle: 0
          max-wait: 1s
~~~

Đây là ví dụ **phía ứng dụng**, không thay thế cấu hình Redis server. Cấu hình pool có hiệu lực khi dự án sử dụng cơ chế pool của Lettuce với dependency phù hợp, thường có **commons-pool2**. Lettuce cũng hỗ trợ chia sẻ kết nối an toàn cho nhiều tác vụ thông thường; không nhất thiết phải tạo nhiều pool nếu chưa có nhu cầu.

Một bảng đối chiếu nhanh:

| Thuộc tính minh họa | Ý nghĩa |
| --- | --- |
| **spring.data.redis.connect-timeout: 2s** | Ngân sách thiết lập kết nối của client. |
| **spring.data.redis.timeout: 3s** | Timeout cho thao tác lệnh Redis theo cấu hình Spring Data/Lettuce tương ứng. |
| **spring.data.redis.lettuce.pool.max-wait: 1s** | Thời gian tối đa đợi mượn kết nối khi pool được dùng và đã hết suất. |
| **spring.data.redis.lettuce.pool.max-active: 12** | Số kết nối tối đa hoạt động trong pool cấu hình. |

Các tên thuộc tính trên tương ứng dòng Spring Boot 3.x; trong Spring Boot 2.x có thể dùng tiền tố **spring.redis**. Phải kiểm tra cấu hình thực tế của phiên bản ứng dụng trước khi sao chép.

### 7.1. Kịch bản timeout phía Java

Giả sử một API HTTP có deadline 1.500 ms, nhưng Redis command timeout được đặt 3 giây. API có thể trả 504 sau 1.500 ms trong khi Redis client chưa báo command timeout. Điều đó có thể đúng nếu ứng dụng chủ ý để tác vụ nền tiếp tục, nhưng rất nguy hiểm với thao tác ghi nếu HTTP layer tự động retry và không gắn mã yêu cầu.

Để tránh sự mơ hồ:

1. Xác định **deadline của request nghiệp vụ** ở tầng HTTP / worker.
2. Dành ngân sách cho pool wait, connect, lệnh Redis và xử lý phía ứng dụng.
3. Giới hạn số lần thử lại theo deadline tổng, thay vì để mỗi lần retry có trọn command timeout.
4. Với thao tác ghi có tác dụng phụ, định nghĩa kết quả **unknown outcome** khi timeout và cơ chế đối soát/deduplicate phù hợp.

### 7.2. Lưu ý với async, reactive và reconnect

Khi Java client sử dụng CompletableFuture, Reactor hoặc các API bất đồng bộ, hủy subscriber hay cancel Future có thể chỉ ngừng chuyển kết quả lên tầng ứng dụng. Hành vi cụ thể đối với hàng đợi client, lệnh chưa gửi, kết nối đang reconnect và lệnh đã gửi phụ thuộc phiên bản thư viện.

Nếu client tự reconnect rồi phát lại lệnh, cần biết chính sách **auto-replay** và các trường hợp thư viện không chắc lệnh cũ đã được Redis thực thi hay chưa. Không coi reconnect tự động là cơ chế đạt exactly-once cho lệnh ghi.

Với **Redis Cluster**, lệnh có thể cần theo redirect **MOVED** hoặc **ASK**, phát hiện node mới và thử lại theo logic client. Tổng deadline cần tính cả hành trình này, nhất là khi failover hoặc resharding.

## 8. Retry sau timeout: phân loại theo tác dụng phụ

Khi nhận **timeout**, hãy phân loại lệnh trước khi quyết định thử lại.

| Thao tác | Nếu gửi lại sau timeout | Hướng xử lý |
| --- | --- | --- |
| **GET**, **EXISTS** | Thường không tạo tác dụng phụ ghi dữ liệu; kết quả lần sau có thể khác nếu dữ liệu thay đổi | Có thể retry có giới hạn, tùy deadline và mức nhất quán cần thiết. |
| **SET key value** cùng một giá trị | Giá trị cuối có thể như nhau; nhưng TTL, thứ tự cập nhật hoặc điều kiện NX/XX có thể làm khác ngữ nghĩa | Chỉ coi retry là an toàn khi định nghĩa nghiệp vụ thật sự idempotent. |
| **INCR**, **DECR**, **LPUSH**, **XADD** | Có nguy cơ tăng thêm, thêm phần tử hoặc ghi trùng sự kiện | Tránh retry mù; gắn mã yêu cầu và dùng logic deduplicate khi cần. |
| **LPOP**, **BLPOP** | Có thể tiêu thụ phần tử ở lần đầu dù client chưa nhận phản hồi | Cân nhắc mô hình xử lý có xác nhận/khôi phục như Streams consumer group. |
| **MULTI/EXEC**, Lua script, Redis Function | Nếu đã thực thi thành công, gửi lại có thể lặp tác dụng phụ của cả nhóm | Thiết kế mã yêu cầu, tính nguyên tử và cơ chế kiểm tra kết quả. |

### 8.1. Ví dụ thiết kế thao tác ghi có thể gửi lại

Một bài toán cần tăng bộ đếm **một lần cho mỗi request ID**. Có thể giữ dấu đã xử lý kèm kết quả bằng một script nguyên tử trên Redis:

~~~lua
-- KEYS[1]: dedup marker của request
-- KEYS[2]: counter
-- ARGV[1]: TTL của marker theo giây, ví dụ 86400

local previous = redis.call('GET', KEYS[1])
if previous then
    return tonumber(previous)
end

local updated = redis.call('INCR', KEYS[2])
redis.call('SET', KEYS[1], updated, 'EX', tonumber(ARGV[1]))
return updated
~~~

Gọi script với hai key, ví dụ:

- **dedup:{orders}:req-abc123**
- **counter:{orders}**

Hai key dùng cùng hash tag **{orders}** để tương thích yêu cầu cùng hash slot khi thực thi script trên Redis Cluster. Nếu response của lần gọi đầu bị mất, một lần gọi lại **với cùng request ID**, trong khi marker còn tồn tại, sẽ trả về kết quả đã ghi thay vì tăng bộ đếm lần nữa.

**Giới hạn của ví dụ:** marker có TTL nên chỉ bảo vệ trong cửa sổ thời gian đó; có thể bị eviction nếu chính sách bộ nhớ cho phép; failover và độ bền dữ liệu cũng ảnh hưởng đến việc đảm bảo kết quả. Script không thay thế thiết kế giao dịch bền vững nếu nghiệp vụ cần bảo đảm cao. Cần kiểm tra hành vi chạy script trên phiên bản Redis đang triển khai và lựa chọn thời gian giữ marker dựa trên yêu cầu nghiệp vụ.

### 8.2. Retry nên được kiểm soát như thế nào?

- Đặt **số lần thử tối đa** và **deadline tổng**.
- Sử dụng backoff và jitter khi nhiều instance cùng khôi phục.
- Phân biệt lỗi có thể thử lại (mạng gián đoạn, failover tạm thời) với lỗi không giúp ích khi retry (sai mật khẩu, lệnh sai cú pháp, ACL từ chối).
- Dùng idempotency key hoặc trạng thái xử lý nghiệp vụ khi lệnh có tác dụng phụ.
- Ghi lại request ID, key liên quan và loại kết quả **success / failed / unknown**, tránh log giá trị nhạy cảm.

## 9. Theo dõi và phân tích sự cố

Các lệnh sau có thể dùng trong môi trường cho phép kiểm tra:

~~~bash
# Kết nối, xác thực và gửi PING thông qua redis-cli.
redis-cli -h 127.0.0.1 -p 6379 PING

# Xem cấu hình server có thể ảnh hưởng vòng đời kết nối.
redis-cli CONFIG GET timeout
redis-cli CONFIG GET tcp-keepalive
redis-cli CONFIG GET maxclients

# Quan sát client và thống kê kết nối.
redis-cli INFO clients
redis-cli INFO stats
redis-cli CLIENT LIST

# Phân tích độ trễ phía Redis.
redis-cli SLOWLOG GET 10
redis-cli LATENCY LATEST
redis-cli INFO commandstats
~~~

Lệnh **CONFIG GET** hoặc **CLIENT LIST** có thể cần quyền ACL phù hợp; môi trường managed Redis có thể giới hạn các lệnh quản trị. Nếu dùng TLS hoặc authentication, cấu hình redis-cli tương ứng và tránh để mật khẩu hiện trực tiếp trong lịch sử shell.

| Dấu hiệu | Khả năng cần kiểm tra | Bước tiếp theo |
| --- | --- | --- |
| Connect timeout khi mới khởi động | DNS, TCP route, firewall, proxy, Redis không tiếp nhận kết nối | Kiểm tra khả năng kết nối tại đúng địa chỉ và cổng, số lần kết nối bị từ chối. |
| Không tạo được kết nối khi scale nhiều pod | Pool mở quá nhiều kết nối, **maxclients**, file descriptor hoặc backlog | Đo **connected_clients**, **rejected_connections** và tổng pool trên từng node. |
| Command timeout chỉ xảy ra khi tải tăng | Queue client, event loop, mạng, lệnh server chậm, pipeline lớn | Đo end-to-end p95/p99, SLOWLOG, tài nguyên máy chủ và hàng đợi client. |
| Request timeout nhưng **INCR** vẫn làm tăng bộ đếm | Client hết deadline sau khi lệnh đã tới Redis | Xem kết quả là **unknown**, thiết kế request ID và cơ chế đối soát. |
| Lệnh blocking trả timeout phía client trước khi Redis hết thời gian BLOCK | Command timeout đặt ngắn hơn thời gian server được phép block | Điều chỉnh ngân sách timeout hoặc chọn chiến lược hủy block có chủ đích. |
| Lỗi chỉ xuất hiện sau thời gian không sử dụng | Redis idle timeout, NAT/proxy idle timeout, socket pool cũ | Kiểm tra **timeout**, TCP keepalive, pool validation và reconnect. |
| Thời gian chờ tăng khi Redis Cluster failover | Redirect, mất node, cập nhật topology và reconnect | Theo dõi topology, số retry, deadline tổng và kết quả thao tác ghi chưa rõ. |

### 9.1. Metric nên đưa lên dashboard

Ở **ứng dụng**: số lần connect timeout, command timeout, pool wait timeout, thời gian thực hiện lệnh end-to-end, số lần retry/reconnect, queue depth (nếu thư viện cung cấp), số lệnh đang chờ và trạng thái circuit breaker nếu hệ thống dùng.

Ở **Redis**: **connected_clients** từ INFO clients, **rejected_connections** từ INFO stats, số kết nối đến, thời gian thực thi lệnh từ SLOWLOG, thông tin độ trễ từ LATENCY và tải máy chủ.

Đo **mức tăng** của các bộ đếm tích lũy theo cửa sổ thời gian, không chỉ nhìn giá trị tuyệt đối. Ghép các metric với thời điểm deploy, auto-scaling, thay đổi routing và failover sẽ giúp nhận diện nguyên nhân tốt hơn.

### 9.2. Log để điều tra nhưng không làm lộ dữ liệu

Nên log **operation**, **request ID/correlation ID**, node đích, thời điểm bắt đầu, deadline còn lại, thời gian đã chờ, kết quả (success/error/unknown) và số lần retry. Tránh log mật khẩu Redis, token phiên, khóa chứa định danh nhạy cảm hoặc toàn bộ payload người dùng.

## 10. Bài thực hành trên Redis local hoặc staging

Thực hành trên một Redis dành riêng cho phát triển để không ảnh hưởng công việc khác.

**Bước 1 — Tách thời gian chờ.** Tạo một ứng dụng Java hoặc cấu hình Spring Boot với **connect-timeout: 2s** và **timeout: 3s**. Truy vấn PING/GET trong điều kiện mạng bình thường. Thử dùng sai cổng đến một dịch vụ không lắng nghe để quan sát lỗi kết nối; không kết luận mọi lỗi sai cổng đều đợi đủ 2 giây.

**Bước 2 — Quan sát lệnh blocking.** Tạo một kết nối cho lệnh **BLPOP queue:demo 5**. Nếu client đặt command timeout 2 giây, kiểm tra sự khác nhau giữa thời hạn phía client và 5 giây chờ ở Redis. Dùng khóa bài thực hành riêng để không tiêu thụ dữ liệu của ứng dụng khác.

**Bước 3 — Thử CLIENT UNBLOCK.** Trên kết nối A gọi **CLIENT ID**, sau đó thực hiện **BLPOP queue:demo 0**. Từ kết nối B gửi **CLIENT UNBLOCK <id> ERROR** (thay **<id>** bằng ID thực tế). Kiểm tra kết quả trả về của cả hai kết nối. Trong thử nghiệm thực tế, nhập số ID, không nhập dấu ngoặc nhọn.

**Bước 4 — Quan sát Redis idle timeout.** Kiểm tra **CONFIG GET timeout**; nếu được phép, thử thay đổi giá trị trên môi trường riêng và để một client bình thường idle. Phân biệt Redis đóng kết nối với command timeout trên Java. Sau đó khôi phục giá trị cấu hình ban đầu.

**Bước 5 — Phân tích kết quả chưa rõ.** Giả định lệnh **INCR counter:demo** đã gửi nhưng client hết command timeout. Viết ra hai kịch bản “chưa chạy” và “đã chạy nhưng mất phản hồi”, rồi thiết kế cách có request ID để giảm rủi ro gửi hai lần. Không cần tạo sự cố mạng thật để hiểu bất định này.

### Câu hỏi tự đánh giá

1. Một Redis client có **connect timeout 2 giây** và **command timeout 3 giây**. Vì sao thời gian từ khi ứng dụng khởi tạo client đến khi GET xong vẫn có thể lớn hơn 5 giây?
2. Phân biệt ba hành động **Future.cancel**, **CLIENT UNBLOCK** và **CLIENT KILL**. Hành động nào có thể làm rollback một INCR đã thực thi?
3. Tại sao **BLPOP queue 10** thường không phù hợp với command timeout 2 giây nếu không có chính sách hủy riêng?
4. Khi **SLOWLOG** không ghi nhận lệnh chậm nhưng ứng dụng vẫn báo command timeout, cần kiểm tra thêm các lớp nào?
5. Khi nào retry GET tương đối an toàn, còn retry INCR cần request ID và logic chống lặp?
6. Nếu HTTP request đã trả lỗi vì deadline, điều gì có thể xảy ra với lệnh Redis đang trong hàng đợi hoặc đã gửi qua TCP?
7. Vì sao **timeout 0** trong redis.conf không thể dùng để bảo đảm mọi lệnh Redis đều chạy không giới hạn và không bị timeout phía Java?

Khi thiết kế timeout cho Redis, hãy định nghĩa rõ **ngân sách chờ của ứng dụng**, **giai đoạn nào đã gửi lệnh**, và **chính sách đối với kết quả chưa chắc chắn**. Chính sự phân biệt này giúp triển khai cache, bộ đếm, hàng đợi, giao dịch và consumer Streams ổn định khi mạng chập chờn hoặc khi hệ thống phải reconnect, scale và failover.
