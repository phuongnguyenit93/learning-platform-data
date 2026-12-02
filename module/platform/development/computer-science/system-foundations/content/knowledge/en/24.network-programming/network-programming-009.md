# Tái sử dụng kết nối, giới hạn kết nối và cạn cổng tạm thời

Thiết lập một kết nối mạng có chi phí. Với TCP, hai đầu phải hoàn tất bắt tay; nếu dùng TLS, chúng còn phải thương lượng khóa và xác thực. Sau đó, ứng dụng và hệ điều hành tiếp tục dành socket, bộ đệm, trạng thái giao thức và tài nguyên kernel cho kết nối. Nếu mỗi yêu cầu ngắn đều mở rồi đóng một kết nối mới, hệ thống phải lặp lại nhiều công việc và có thể nhanh chóng chạm giới hạn file descriptor, bộ nhớ socket hoặc cổng nguồn tạm thời.

Tái sử dụng kết nối giúp nhiều yêu cầu dùng chung một kết nối còn sống. Connection pool quản lý một tập kết nối để nhiều luồng hoặc tác vụ mượn dùng theo giới hạn. Tuy nhiên, pool không được tăng vô hạn: kết nối quá nhiều có thể làm quá tải máy chủ, cơ sở dữ liệu, NAT hoặc load balancer. Khi kết nối bị đóng và mở liên tục, các socket ở trạng thái TIME_WAIT có thể giữ lại bộ bốn địa chỉ/cổng TCP trong một khoảng thời gian, làm cạn không gian cổng tạm thời trong một số kiểu tải.

Sau bài học, người học có thể:

- Giải thích chi phí tạo kết nối TCP/TLS và lợi ích của việc giữ kết nối sống để tái sử dụng.
- Phân biệt kết nối đang hoạt động, kết nối nhàn rỗi, kết nối trong pool và socket ở trạng thái TIME_WAIT.
- Thiết kế connection pool với giới hạn, thời gian chờ, thời gian sống và cách loại bỏ kết nối lỗi.
- Phân tích mối quan hệ giữa bộ bốn TCP, cổng nguồn tạm thời, TIME_WAIT và lỗi cạn cổng.
- Phân biệt giới hạn kết nối ứng dụng với giới hạn file descriptor, listen backlog, conntrack và NAT.
- Chẩn đoán lỗi kết nối bằng công cụ hệ điều hành và chọn biện pháp xử lý phù hợp.

## 1. Chi phí tạo một kết nối mới

Một kết nối TCP được xác định bởi giao thức và bộ bốn địa chỉ/cổng ở hai đầu:

- Địa chỉ IP nguồn.
- Cổng nguồn.
- Địa chỉ IP đích.
- Cổng đích.

Với TCP, hai đầu thực hiện bắt tay ba bước SYN, SYN-ACK và ACK để đồng bộ trạng thái kết nối. Sau khi kết nối được thiết lập, ứng dụng mới có thể trao đổi dữ liệu theo luồng byte có thứ tự. Nếu kết nối dùng TLS, hai bên còn thực hiện handshake TLS để xác thực và thiết lập khóa phiên. Việc này có thể thêm nhiều lượt trao đổi, phép toán mật mã và độ trễ.

Một yêu cầu ngắn gửi đến dịch vụ từ xa có thể tốn ít thời gian xử lý nghiệp vụ hơn thời gian thiết lập TCP và TLS. Nếu mỗi yêu cầu đều tạo một kết nối mới, ứng dụng còn phải:

- Phân giải DNS hoặc kiểm tra cache DNS.
- Cấp socket và file descriptor.
- Chọn cổng nguồn tạm thời.
- Thực hiện TCP handshake và có thể cả TLS handshake.
- Khởi tạo trạng thái trong kernel, NAT, firewall và load balancer.
- Đóng kết nối và chờ các trạng thái TCP liên quan được giải phóng.

Tái sử dụng kết nối loại bỏ phần lớn chi phí lặp lại đó. Kết nối có thể mang nhiều yêu cầu liên tiếp hoặc đồng thời, tùy giao thức ứng dụng.

### Kết nối TCP không phải một yêu cầu ứng dụng

TCP cung cấp luồng byte giữa hai endpoint. Nó không biết ranh giới request/response của HTTP, câu lệnh SQL hay thông điệp nghiệp vụ. Một kết nối có thể phục vụ nhiều yêu cầu nếu giao thức tầng trên hỗ trợ và hai đầu đồng ý giữ kết nối.

Ví dụ:

- HTTP/1.1 thường giữ kết nối mở để gửi nhiều request tuần tự.
- HTTP/2 cho phép nhiều stream request/response đồng thời trên một kết nối TCP.
- Một kết nối cơ sở dữ liệu có thể thực hiện nhiều truy vấn tuần tự hoặc theo khả năng multiplex của driver.
- Một kết nối RPC lâu dài có thể mang nhiều lời gọi hoặc stream.

Vì vậy, số kết nối không nhất thiết bằng số request đang xử lý. Một kết nối HTTP/2 có thể mang nhiều stream; ngược lại, một request dài có thể giữ một kết nối trong thời gian dài.

## 2. Tái sử dụng kết nối và các loại keepalive

### Kết nối tồn tại lâu hơn một request

Với giao thức hỗ trợ kết nối bền (persistent connection), client giữ socket mở sau khi một request hoàn tất. Request tiếp theo có thể sử dụng lại socket đó. Việc này giảm handshake, giảm số socket được tạo/đóng và hạn chế áp lực lên cổng nguồn tạm thời.

Trong HTTP/1.1, kết nối persistent là mặc định nếu không có chỉ thị đóng kết nối. Một kết nối thường xử lý các request tuần tự; HTTP pipelining từng được định nghĩa nhưng ít được triển khai rộng rãi vì các vấn đề về thứ tự và head-of-line ở tầng ứng dụng.

HTTP/2 multiplex nhiều stream trên một TCP connection. Điều này giúp nhiều request cùng tiến triển mà không cần mở một socket cho mỗi request. Tuy nhiên, các byte của nhiều stream vẫn đi qua cùng một luồng TCP; mất một segment có thể làm chậm việc giao dữ liệu cho các stream phía sau cho đến khi TCP khôi phục thứ tự.

HTTP/3 dùng QUIC trên UDP và multiplex stream ở tầng transport. Một số ảnh hưởng head-of-line giữa các stream do TCP được giảm, nhưng QUIC vẫn có quản lý mất gói, điều khiển tắc nghẽn, giới hạn stream và chi phí kết nối riêng. HTTP/3 không có nghĩa kết nối không cần giới hạn hoặc không thể bị đóng.

### TCP keepalive khác HTTP persistent connection

Hai khái niệm thường bị nhầm:

| Cơ chế | Mục đích | Hoạt động |
|---|---|---|
| HTTP persistent connection / keep-alive | Tái sử dụng một kết nối cho nhiều request | Giữ kết nối sau khi response hoàn tất |
| TCP keepalive (SO_KEEPALIVE) | Phát hiện một peer có thể đã mất khi kết nối nhàn rỗi | Kernel gửi probe sau một khoảng idle và chờ phản hồi |
| Application heartbeat | Kiểm tra tình trạng dịch vụ ở tầng ứng dụng | Ứng dụng gửi thông điệp kiểm tra theo quy ước riêng |

TCP keepalive không tự làm một kết nối có thể phục vụ nhiều request; nó chỉ hỗ trợ phát hiện peer không còn phản hồi. Thời gian mặc định của TCP keepalive trên nhiều hệ thống có thể khá dài. Ứng dụng cần đặt cấu hình phù hợp hoặc dùng heartbeat ở tầng ứng dụng khi cần phát hiện lỗi nhanh.

Persistent connection cũng không đảm bảo socket sẽ luôn sống. Server, proxy, firewall hoặc load balancer có thể đóng kết nối nhàn rỗi theo idle timeout của chúng. Client phải chấp nhận rằng một socket đã nằm trong pool có thể trở nên stale giữa lần kiểm tra cuối và lần sử dụng tiếp theo.

### TLS session resumption không phải connection reuse

TLS session resumption giúp một kết nối TLS mới thiết lập nhanh hơn bằng cách tiếp tục phiên đã được xác lập trước đó, tùy phiên bản và cơ chế TLS. Nó vẫn tạo một kết nối TCP mới (với TLS chạy trên TCP). Connection reuse giữ nguyên kết nối TCP/TLS hiện tại và tránh phải tạo một phiên transport mới. Hai kỹ thuật có thể bổ sung cho nhau.

## 3. Connection pool hoạt động như thế nào?

Connection pool là bộ quản lý kết nối có thể tái sử dụng. Thay vì mỗi request tự tạo và đóng socket, request yêu cầu pool cấp một kết nối phù hợp. Sau khi hoàn tất, client trả kết nối về pool nếu nó còn hợp lệ và giao thức cho phép tái sử dụng.

Một pool thường có các thành phần:

- **Idle connections:** kết nối đang mở nhưng chưa được tác vụ nào mượn.
- **In-use connections:** kết nối hiện đang phục vụ một tác vụ hoặc một stream.
- **Maximum connections:** giới hạn số kết nối đồng thời mà pool được phép giữ.
- **Maximum idle:** giới hạn số kết nối nhàn rỗi được giữ lại.
- **Acquire timeout:** thời gian tối đa một request chờ mượn kết nối.
- **Idle timeout:** thời gian một kết nối được phép nằm không hoạt động trong pool.
- **Maximum lifetime:** tuổi tối đa của kết nối trước khi loại bỏ, kể cả khi nó vẫn hoạt động tốt.
- **Health/validation policy:** quy tắc phát hiện kết nối đã đóng hoặc không còn dùng được.

~~~mermaid
flowchart TD
    A[Request đến] --> B{Pool có kết nối idle phù hợp?}
    B -->|Có| C[Mượn kết nối]
    B -->|Không| D{Đạt giới hạn kết nối?}
    D -->|Chưa| E[Tạo kết nối mới]
    D -->|Rồi| F[Chờ trong hàng đợi có timeout]
    F -->|Được cấp| C
    F -->|Hết hạn| G[Trả lỗi quá tải hoặc timeout]
    C --> H[Thực hiện request]
    H --> I{Kết nối còn hợp lệ và có thể reuse?}
    I -->|Có| J[Trả về pool]
    I -->|Không| K[Đóng và giải phóng]
    J --> B
~~~

Pool thường được phân vùng theo đích kết nối. Ví dụ, một client HTTP có thể duy trì pool riêng cho từng origin (scheme, hostname và port), proxy hoặc cấu hình TLS. Với cơ sở dữ liệu, pool thường gắn với endpoint, database, user hoặc các tùy chọn xác thực. Không nên đưa một kết nối đã xác thực bằng danh tính này sang yêu cầu có danh tính khác.

### Các giới hạn cần cấu hình

Một pool không giới hạn có thể tạo ra hàng nghìn socket khi tải tăng đột biến. Điều đó đẩy áp lực xuống dịch vụ đích, file descriptor, bộ nhớ kernel và NAT. Các giới hạn nên được xác định theo nhu cầu thực:

- Số kết nối tối đa cho mỗi endpoint.
- Tổng số kết nối tối đa của tiến trình.
- Số kết nối nhàn rỗi tối đa.
- Số request hoặc stream tối đa trên một kết nối nếu giao thức hỗ trợ multiplex.
- Số request tối đa được xếp hàng chờ kết nối.
- Thời gian chờ lấy kết nối.
- Thời gian nhàn rỗi và tuổi tối đa của kết nối.

Giới hạn tổng thể cần tính đến tất cả pool trong tiến trình. Nếu ứng dụng có 20 pool, mỗi pool cho phép 100 kết nối, tổng lý thuyết có thể lên đến 2.000 socket, chưa kể socket listener, log, file và các kết nối khác.

### Chọn kích thước pool

Pool quá nhỏ gây xếp hàng và tăng latency. Pool quá lớn làm tăng số socket, bộ nhớ và tải lên server. Kích thước nên dựa trên concurrency thực tế, thời gian xử lý, giới hạn của dịch vụ đích và các phép đo tải.

Ví dụ, một dịch vụ cơ sở dữ liệu chỉ chịu được 200 kết nối đồng thời. Nếu có 10 instance ứng dụng, mỗi instance không thể tùy tiện mở pool 200 kết nối; như vậy tổng có thể lên 2.000. Phải phân bổ ngân sách kết nối theo số instance, tác vụ nền, quản trị và dự phòng failover.

Một kết nối HTTP/2 có thể phục vụ nhiều stream, nên số kết nối TCP cần thiết có thể thấp hơn số request đồng thời. Nhưng giới hạn stream, flow control và khả năng xử lý của server vẫn cần được tính. Không nên ép mọi request vào một kết nối duy nhất nếu nó trở thành điểm nghẽn hoặc một lỗi của kết nối làm gián đoạn tất cả request.

## 4. Ví dụ tái sử dụng HTTP client

Nhiều thư viện HTTP đã có connection pool. Tạo một client dùng chung thường giúp tận dụng pool; tạo client mới cho từng request có thể vô tình làm mất khả năng reuse.

Ví dụ Go với net/http:

~~~go
package main

import (
    "context"
    "io"
    "net"
    "net/http"
    "time"
)

var transport = &http.Transport{
    Proxy: http.ProxyFromEnvironment,
    DialContext: (&net.Dialer{
        Timeout:   3 * time.Second,
        KeepAlive: 30 * time.Second,
    }).DialContext,
    MaxIdleConns:        200,
    MaxIdleConnsPerHost: 20,
    MaxConnsPerHost:     50,
    IdleConnTimeout:     60 * time.Second,
}

var client = &http.Client{
    Transport: transport,
    Timeout:   10 * time.Second,
}

func fetch(ctx context.Context, url string) error {
    req, err := http.NewRequestWithContext(ctx, http.MethodGet, url, nil)
    if err != nil {
        return err
    }

    resp, err := client.Do(req)
    if err != nil {
        return err
    }
    defer resp.Body.Close()

    _, err = io.Copy(io.Discard, resp.Body)
    return err
}
~~~

Trong ví dụ, client và transport được dùng chung. MaxIdleConnsPerHost giới hạn số kết nối nhàn rỗi được giữ cho mỗi host; MaxConnsPerHost giới hạn tổng kết nối đang được tạo, đang hoạt động hoặc nhàn rỗi cho host theo hành vi của Transport. Timeout của Client đặt hạn chót tổng thể cho một request/response. Ứng dụng thực tế cần chọn các giá trị theo SLO và tải, không sao chép nguyên các con số minh họa.

Đọc hết hoặc đóng response body là việc quan trọng. Nếu body không được đọc hết và đóng đúng cách, kết nối có thể không được tái sử dụng như mong đợi. Với response lớn, có thể giới hạn lượng dữ liệu đọc hoặc chủ động đóng body, chấp nhận rằng kết nối đó có thể bị loại bỏ.

Tạo một http.Client mới cho mỗi request không nhất thiết luôn tạo socket mới nếu dùng chung Transport, nhưng cấu hình mặc định và vòng đời transport có thể khiến pool không được chia sẻ. Mẫu đơn giản, dễ kiểm soát là tạo client/transport dùng chung và đóng idle connection khi ứng dụng shutdown.

## 5. Kết nối stale, idle timeout và vòng đời pool

Một kết nối idle trong pool có thể bị đóng từ xa mà client chưa biết. Ví dụ, load balancer đóng kết nối sau 60 giây nhàn rỗi, trong khi pool client giữ socket trong 5 phút. Request tiếp theo có thể nhận ECONNRESET, EOF hoặc lỗi ghi/đọc.

Các chính sách thường dùng:

- Đặt idle timeout của pool ngắn hơn idle timeout của proxy hoặc load balancer nếu biết được giới hạn đó.
- Giới hạn maximum lifetime để kết nối cũ được thay thế dần.
- Khi mượn kết nối, phát hiện trạng thái đã đóng nếu thư viện hỗ trợ.
- Loại bỏ kết nối sau lỗi transport; không trả socket lỗi về pool.
- Đặt timeout cho thao tác và acquire timeout cho hàng đợi.
- Dừng nhận request mới và drain các request đang chạy trước khi đóng pool khi ứng dụng shutdown.

Không phải lúc nào cũng có thể kiểm tra socket mà không tạo thêm I/O hoặc race. Một kiểm tra thành công ngay trước khi gửi vẫn không đảm bảo peer sẽ không đóng socket ngay sau đó. Vì vậy, ứng dụng cần xử lý lỗi ở lần sử dụng thực tế.

### DNS và tuổi kết nối

Pool có thể giữ kết nối đến IP đã được phân giải trước đó. Khi DNS thay đổi, kết nối TCP hiện tại vẫn trỏ đến endpoint cũ cho đến khi nó đóng. Các request mới có thể tiếp tục dùng socket cũ nếu pool không giới hạn tuổi. Giới hạn maximum lifetime hoặc chính sách làm mới pool giúp dịch vụ dần chuyển sang endpoint mới.

DNS TTL không tự động đóng các kết nối đã thiết lập. Nếu dịch vụ dùng DNS để cân bằng tải, cần tính đến vòng đời kết nối và cách client chọn endpoint. Với proxy hoặc service mesh, quy tắc phân phối có thể khác.

### Retry và tính đúng đắn

Nếu một request lỗi khi socket bị đóng, client có thể không biết server đã nhận và xử lý request đến đâu. Retry có thể tạo thao tác trùng lặp. Chỉ retry tự động khi thao tác có tính idempotent hoặc ứng dụng dùng idempotency key/transaction protocol phù hợp. Dùng exponential backoff có jitter và giới hạn retry để tránh tạo thêm bão kết nối khi dịch vụ đang lỗi.

## 6. Vòng đời TCP và trạng thái TIME_WAIT

Khi ứng dụng đóng socket, TCP phải hoàn tất quy trình đóng kết nối. Một phía gửi FIN để báo không còn dữ liệu theo chiều gửi của mình. Phía kia xác nhận FIN và có thể tiếp tục gửi dữ liệu theo chiều ngược lại. Khi cả hai chiều đóng, kết nối đi qua các trạng thái TCP theo máy trạng thái.

TIME_WAIT thường xuất hiện ở phía chủ động đóng kết nối. Trạng thái này được giữ để:

- Có thể gửi lại ACK cuối nếu FIN từ peer được truyền lại.
- Ngăn segment cũ còn trễ trên mạng bị nhầm với dữ liệu của một kết nối mới dùng lại cùng bộ bốn địa chỉ/cổng.

Vì vậy, TIME_WAIT là một phần của bảo đảm đúng đắn TCP, không đơn giản là socket bị rò rỉ. Nó giữ lại thông tin trạng thái trong một khoảng thời gian sau khi ứng dụng đã đóng socket. Chi tiết thời gian và cách triển khai phụ thuộc hệ điều hành; không nên giả định một giá trị chung cho mọi nền tảng.

~~~mermaid
stateDiagram-v2
    [*] --> ESTABLISHED
    ESTABLISHED --> FIN_WAIT_1: Chủ động close / FIN
    FIN_WAIT_1 --> FIN_WAIT_2: Nhận ACK
    FIN_WAIT_2 --> TIME_WAIT: Nhận FIN / gửi ACK
    TIME_WAIT --> [*]: Hết thời gian chờ
    ESTABLISHED --> CLOSE_WAIT: Nhận FIN
    CLOSE_WAIT --> LAST_ACK: Ứng dụng close / FIN
    LAST_ACK --> [*]: Nhận ACK
~~~

Sơ đồ mô tả một đường đóng phổ biến khi một bên chủ động đóng trước. Nếu hai phía đóng gần như đồng thời, hoặc có dữ liệu chưa xác nhận, máy trạng thái có thể đi qua các trạng thái khác như CLOSING. Không phải mọi kết nối đều đi qua TIME_WAIT ở cùng một endpoint.

### Vì sao nhiều TIME_WAIT có thể là dấu hiệu của churn?

Giả sử một client gọi cùng một API 1.000 lần mỗi giây và mỗi lần tạo một TCP connection mới rồi đóng. Số kết nối mới rất cao; nhiều socket phía client có thể ở TIME_WAIT cùng lúc. Nếu tất cả kết nối đi từ một địa chỉ nguồn đến cùng một địa chỉ/cổng đích, client có thể cạn các cổng nguồn tạm thời khả dụng cho bộ tuple đó.

Nếu thay bằng một pool gồm một số lượng kết nối vừa phải, nhiều request được gửi qua từng socket. Số lần handshake và đóng kết nối giảm mạnh; số socket TIME_WAIT tạo ra mỗi giây cũng giảm.

Không nên xem số TIME_WAIT lớn là nguyên nhân duy nhất của mọi lỗi mạng. Cần kiểm tra tốc độ tạo kết nối, số endpoint đích, địa chỉ nguồn, NAT, cổng tạm thời và lỗi thực tế.

## 7. Cổng nguồn tạm thời và cạn ephemeral port

Khi ứng dụng gọi connect() mà chưa bind cổng nguồn cụ thể, hệ điều hành thường tự chọn một cổng tạm thời (ephemeral port) từ một dải cấu hình. Cổng này kết hợp với địa chỉ IP nguồn, địa chỉ IP đích và cổng đích để xác định kết nối TCP.

Ví dụ, client có thể mở:

~~~text
10.0.0.12:49152 -> 203.0.113.20:443
10.0.0.12:49153 -> 203.0.113.20:443
10.0.0.12:49154 -> 203.0.113.20:443
~~~

Nếu các kết nối được đóng nhanh, những bộ bốn tương ứng có thể còn bị giữ trong TIME_WAIT. Khi dải cổng nguồn có ít chỗ trống cho các kết nối cùng đích, thao tác connect() mới có thể thất bại do không cấp được cổng.

### Một cổng nguồn không đồng nghĩa chỉ có một kết nối

Một điểm quan trọng: TCP phân biệt kết nối bằng bộ bốn địa chỉ/cổng, không chỉ bằng cổng nguồn. Cùng một cổng nguồn có thể xuất hiện trong nhiều kết nối đến các địa chỉ hoặc cổng đích khác nhau nếu hệ điều hành có thể cấp phát các tuple riêng biệt và các quy tắc bind cho phép.

Do đó, khả năng cạn cổng phụ thuộc vào tổ hợp địa chỉ nguồn, đích và chính sách cấp phát, chứ không chỉ phép tính tổng số socket chia cho dải ephemeral port. Khi tất cả kết nối tập trung vào cùng một destination IP:port và cùng source IP, giới hạn thường dễ chạm hơn.

IPv4 và IPv6 có không gian địa chỉ khác nhau; nhiều source IP có thể tăng số tuple có thể sử dụng. Tuy nhiên, NAT hoặc load balancer có thể gom nhiều client phía trong về một địa chỉ egress, làm giới hạn cổng trở nên tập trung ở thiết bị đó.

### Dấu hiệu cạn cổng tạm thời

Một số triệu chứng thường gặp:

- connect() thất bại với EADDRNOTAVAIL hoặc thông báo tương đương “Cannot assign requested address”.
- Lỗi tăng khi traffic hoặc tốc độ mở kết nối tăng đột biến.
- Số socket TIME_WAIT lớn, tập trung vào một cặp source/destination.
- Ứng dụng hoạt động lại khi tốc độ tạo kết nối giảm hoặc sau khi trạng thái cũ hết thời gian chờ.
- Nhiều instance sau NAT cùng gặp lỗi kết nối ra một endpoint.

Không phải mọi EADDRNOTAVAIL đều là cạn ephemeral port. Nó cũng có thể xuất hiện khi địa chỉ bind không tồn tại hoặc tài nguyên mạng không thể cấp phát. Cần xem socket bind, địa chỉ nguồn, route, dải cổng và trạng thái hệ thống.

### NAT có thể cạn cổng trước client

Khi nhiều máy hoặc container dùng chung một địa chỉ NAT để kết nối ra Internet, NAT phải ánh xạ các kết nối nội bộ thành tuple bên ngoài. Một địa chỉ egress có số lượng cổng hữu hạn. Nếu quá nhiều kết nối đồng thời hoặc churn cao đến cùng endpoint, NAT gateway có thể hết cổng dịch hoặc đạt giới hạn mapping/conntrack.

Trong trường hợp này, mỗi client riêng lẻ có thể chưa cạn ephemeral port, nhưng tổng lưu lượng qua NAT đã vượt khả năng cấp phát. Mở rộng số địa chỉ egress, phân vùng lưu lượng, tái sử dụng kết nối hoặc giảm churn có thể giúp, tùy kiến trúc mạng.

## 8. Giới hạn kết nối không chỉ là ephemeral port

Một ứng dụng có thể gặp giới hạn ở nhiều tầng khác nhau. Tăng dải cổng nguồn không giải quyết được hết các giới hạn sau.

| Tầng | Tài nguyên bị giới hạn | Triệu chứng có thể gặp |
|---|---|---|
| Tiến trình | File descriptor/socket | EMFILE, không mở được socket mới |
| Hệ điều hành | File table, socket memory, kernel memory | ENFILE, áp lực bộ nhớ, lỗi cấp phát |
| TCP client | Ephemeral port và tuple khả dụng | EADDRNOTAVAIL khi connect |
| Server listener | SYN queue và accept queue | Kết nối timeout hoặc bị từ chối khi tải cao |
| Ứng dụng server | Giới hạn worker, request hoặc connection | Request xếp hàng, latency tăng |
| NAT/firewall | Port mapping, conntrack entry | Kết nối ra ngoài thất bại hoặc timeout |
| Load balancer/proxy | Giới hạn connection, stream hoặc idle timeout | Reset, timeout hoặc 503/5xx |
| Dịch vụ đích | Connection quota, thread, memory | Từ chối kết nối, quá tải hoặc chậm |

### File descriptor

Trên Unix-like, socket được biểu diễn bằng file descriptor trong tiến trình. Một tiến trình có thể chạm giới hạn soft/hard của RLIMIT_NOFILE trước khi cạn cổng. Mỗi kết nối đang mở thường tiêu thụ một descriptor; listener, file, pipe, log và các tài nguyên khác cũng dùng descriptor.

Nếu tiến trình gặp EMFILE, cần kiểm tra giới hạn descriptor và số descriptor đang mở. Trên Linux, ENFILE thường liên quan đến giới hạn file table toàn hệ thống. Tăng số descriptor chỉ nên thực hiện sau khi đánh giá bộ nhớ, giới hạn hệ thống và số kết nối mà server đích có thể chịu.

### Listen backlog và hàng đợi accept

Server gọi listen() với một backlog để giới hạn số kết nối hoàn tất bắt tay nhưng chưa được ứng dụng accept(). Trên Linux, giá trị backlog chịu giới hạn bởi net.core.somaxconn. Hàng đợi SYN chưa hoàn tất bắt tay có cơ chế và giới hạn riêng, trong đó net.ipv4.tcp_max_syn_backlog là một tham số liên quan.

Backlog không phải giới hạn tổng số kết nối đang hoạt động mà ứng dụng có thể phục vụ. Nó là một phần của cơ chế tiếp nhận kết nối mới. Nếu accept loop không theo kịp, hàng đợi có thể đầy; nếu ứng dụng accept nhanh nhưng worker không đủ, kết nối vẫn có thể được nhận rồi xếp hàng trong tầng ứng dụng.

### Conntrack và giới hạn dịch vụ đích

Firewall/NAT stateful có thể lưu conntrack entry cho mỗi flow. Khi bảng conntrack đạt giới hạn hoặc thiết bị quá tải, các flow mới có thể bị drop hoặc timeout. Dịch vụ đích cũng có thể có giới hạn connection riêng: ví dụ database giới hạn số client, proxy giới hạn upstream connections hoặc load balancer giới hạn concurrent connections.

Vì thế, cần xác định chính xác tầng từ chối kết nối trước khi thay đổi tham số kernel.

## 9. Cấu hình cổng tạm thời và các tùy chọn socket

Trên Linux, dải cổng ephemeral dùng cho cấp phát tự động thường được xem tại:

~~~sh
cat /proc/sys/net/ipv4/ip_local_port_range
cat /proc/sys/net/ipv4/ip_local_reserved_ports
~~~

Dải thực tế phụ thuộc cấu hình hệ thống. Không nên giả định mọi máy Linux đều có cùng giá trị. Danh sách ip_local_reserved_ports loại trừ các cổng đã dành riêng khỏi một số hoạt động cấp phát tự động.

Có thể thay đổi dải ephemeral port để tăng không gian cấp phát, nhưng cần kiểm tra:

- Cổng nào đang được service local sử dụng hoặc được quy hoạch dành riêng.
- NAT/firewall/load balancer có cùng giới hạn hay không.
- Ứng dụng có bind source port cố định không.
- Số lượng kết nối tập trung vào cùng endpoint hay phân tán.
- Kernel và hệ điều hành có chính sách cấp phát/đụng độ tuple nào.

Không nên chỉ mở rộng dải cổng để che một ứng dụng tạo kết nối quá thường xuyên. Tái sử dụng kết nối và giới hạn churn thường xử lý đúng nguyên nhân ở tầng ứng dụng.

### SO_REUSEADDR và SO_REUSEPORT

Hai tùy chọn này có mục đích khác nhau và hành vi cụ thể phụ thuộc hệ điều hành:

- SO_REUSEADDR thường được dùng để cho phép bind lại địa chỉ trong một số tình huống, chẳng hạn server khởi động lại trong khi socket cũ còn ở TIME_WAIT. Nó không xóa TIME_WAIT và không cho phép tạo hai TCP connection có cùng bộ bốn đang xung đột.
- SO_REUSEPORT cho phép nhiều socket listener bind cùng địa chỉ/cổng theo các điều kiện của hệ điều hành, thường dùng để phân phối kết nối đến nhiều worker hoặc tiến trình.

Không nên bật các tùy chọn này như một cách chung để “tăng số cổng client”. Chúng không thay thế connection pooling và không giải quyết mọi dạng port exhaustion.

### Tránh chỉnh TCP TIME_WAIT một cách mù quáng

TIME_WAIT bảo vệ tính đúng đắn của TCP. Rút ngắn hoặc tái sử dụng trạng thái này không phù hợp có thể khiến segment cũ ảnh hưởng đến kết nối mới trong một số điều kiện. Các tham số kernel và chính sách tái sử dụng TIME_WAIT thay đổi theo phiên bản, namespace và hệ điều hành. Không áp dụng một sysctl từ bài hướng dẫn cũ nếu chưa hiểu điều kiện và hệ quả của nó.

Đặc biệt, tcp_fin_timeout trên Linux không phải tham số để đặt lại thời gian TIME_WAIT; nó liên quan đến trạng thái FIN_WAIT_2 khi socket mồ côi. Chỉnh nó không phải cách xử lý trực tiếp cạn ephemeral port do TIME_WAIT.

## 10. Thiết kế giới hạn và backpressure

Connection pool giải quyết chi phí tạo kết nối, nhưng bản thân pool cần cơ chế kiểm soát tải. Nếu mọi request đều được phép chờ vô hạn khi pool đầy, hàng đợi có thể tăng không giới hạn và làm latency lan rộng sang toàn hệ thống.

Một thiết kế an toàn thường có:

1. Giới hạn kết nối đồng thời theo endpoint và tổng thể.
2. Giới hạn số tác vụ chờ mượn kết nối.
3. Acquire timeout ngắn hơn deadline tổng thể của request.
4. Backpressure: khi pool đầy, giảm nhận việc hoặc trả lỗi có kiểm soát.
5. Retry có giới hạn, exponential backoff và jitter.
6. Metrics cho số kết nối idle/in-use, số request chờ, timeout, lỗi tạo kết nối và thời gian giữ kết nối.
7. Drain kết nối và request đang chạy khi shutdown hoặc đổi cấu hình.

### Giới hạn request khác giới hạn connection

Một server HTTP/2 có thể có 100 kết nối và mỗi kết nối mang nhiều stream. Giới hạn 100 connection không có nghĩa chỉ xử lý 100 request. Ngược lại, server HTTP/1.1 có thể cần nhiều kết nối hơn nếu mỗi connection chỉ phục vụ một request tại một thời điểm.

Nên giới hạn cả connection và concurrency ở tầng ứng dụng. Với HTTP/2, cần xem max concurrent streams và flow control. Với database, cần giới hạn truy vấn đang chạy và hàng đợi chờ pool. Với RPC streaming, một kết nối có thể được giữ lâu và chiếm tài nguyên trong suốt vòng đời stream.

### Ví dụ semaphore giới hạn concurrency

Một server có thể dùng semaphore để giới hạn số tác vụ đang chạy, đồng thời đặt timeout cho việc chờ slot:

~~~python
import asyncio

MAX_IN_FLIGHT = 100
REQUEST_WAIT_SECONDS = 0.5
slots = asyncio.Semaphore(MAX_IN_FLIGHT)

async def handle_request(request):
    try:
        await asyncio.wait_for(
            slots.acquire(),
            timeout=REQUEST_WAIT_SECONDS
        )
    except asyncio.TimeoutError:
        return {"status": 503, "body": "server busy"}

    try:
        result = await process_request(request)
        return {"status": 200, "body": result}
    finally:
        slots.release()
~~~

Ví dụ chỉ minh họa giới hạn tác vụ đang xử lý; framework server thực tế cần xử lý hủy coroutine, deadline, response và exception theo API của nó. Semaphore không giới hạn số TCP socket đã accept. Nếu cần giới hạn connection, phải áp dụng ở listener, proxy hoặc tầng quản lý connection tương ứng.

## 11. Quan sát và chẩn đoán trên Linux

Khi gặp lỗi mở kết nối, cần phân biệt cạn descriptor, cạn cổng nguồn, TIME_WAIT cao, listener quá tải và NAT/conntrack. Không nên dựa vào một chỉ số duy nhất.

### Xem số lượng socket theo trạng thái

~~~sh
ss -s
ss -tan state established
ss -tan state time-wait
ss -ltn
~~~

- ss -s cho tổng quan số socket theo loại/trạng thái.
- state established cho các kết nối đang thiết lập xong.
- state time-wait cho các socket ở TIME_WAIT.
- ss -ltn cho các socket TCP đang lắng nghe và hàng đợi hiện tại.

Để xem các kết nối theo đích cụ thể:

~~~sh
ss -tan dst 203.0.113.20:443
~~~

Địa chỉ trong ví dụ là địa chỉ tài liệu minh họa; thay bằng endpoint thật của hệ thống cần điều tra.

### Kiểm tra cổng và descriptor

~~~sh
cat /proc/sys/net/ipv4/ip_local_port_range
cat /proc/sys/net/ipv4/ip_local_reserved_ports
ulimit -n
cat /proc/sys/fs/file-nr
cat /proc/net/sockstat
~~~

Các nguồn này giúp xem dải cổng tự động, cổng dành riêng, giới hạn descriptor của shell/tiến trình, số file handle được cấp phát và một số thống kê socket. ulimit trong shell không nhất thiết phản ánh chính xác limit của service do systemd hoặc container khởi chạy; cần xem cấu hình tiến trình thực tế.

### Kiểm tra listener và backlog

~~~sh
ss -ltn
sysctl net.core.somaxconn
sysctl net.ipv4.tcp_max_syn_backlog
~~~

ss -ltn hiển thị các listener và hàng đợi liên quan. Khi nghi ngờ backlog đầy, cần kết hợp số liệu kernel, log ứng dụng và metrics accept loop; chỉ tăng somaxconn không giải quyết được nếu ứng dụng không accept đủ nhanh.

### Kiểm tra file descriptor của một tiến trình

~~~sh
ls /proc/1234/fd | wc -l
cat /proc/1234/limits
~~~

Thay 1234 bằng PID thật. Có thể dùng lsof -p PID nếu đã cài đặt. So sánh số descriptor đang mở với giới hạn soft/hard để nhận diện EMFILE.

### Kiểm tra conntrack/NAT

Nếu máy có vai trò firewall hoặc NAT, kiểm tra số liệu conntrack và log của gateway. Trên Linux có thể dùng conntrack tools nếu đã cài, hoặc xem các bộ đếm kernel phù hợp. Trong môi trường cloud, cần kiểm tra metrics của NAT gateway, load balancer và quota cổng dịch vụ từ nhà cung cấp. Việc kiểm tra conntrack toàn bảng có thể tốn tài nguyên; ưu tiên bộ đếm và số liệu tổng hợp trước.

## 12. Quy trình điều tra một sự cố cạn kết nối

Giả sử một service bắt đầu báo lỗi connect() khi lưu lượng tăng. Có thể điều tra theo thứ tự:

1. **Ghi nhận lỗi chính xác.** Phân biệt EADDRNOTAVAIL, EADDRINUSE, EMFILE, ENFILE, ETIMEDOUT, ECONNREFUSED và ECONNRESET. Mỗi lỗi gợi ý một tầng khác nhau.
2. **Đo tốc độ tạo kết nối.** So sánh số connect/close mỗi giây với số request và mức reuse. Tỷ lệ kết nối mới trên mỗi request cao có thể chỉ ra pool chưa được dùng.
3. **Quan sát trạng thái TCP.** Đếm ESTABLISHED, TIME_WAIT, SYN-SENT, CLOSE_WAIT và các trạng thái bất thường; phân nhóm theo source/destination.
4. **Kiểm tra ephemeral range.** Xem dải cổng, reserved ports và số kết nối tập trung đến một endpoint.
5. **Kiểm tra descriptor.** So sánh số socket và file descriptor với RLIMIT_NOFILE và giới hạn hệ thống.
6. **Kiểm tra đường mạng trung gian.** Xác định NAT, conntrack, proxy hoặc load balancer có giới hạn cổng và connection hay không.
7. **Kiểm tra server đích.** Xem accept queue, giới hạn connection, worker, thread và database pool.
8. **Áp dụng biện pháp theo nguyên nhân.** Ưu tiên reuse, giới hạn concurrency, backpressure, timeout và giảm retry storm; chỉ điều chỉnh kernel hoặc hạ tầng khi số liệu cho thấy đúng giới hạn đó.

Một số dấu hiệu giúp phân biệt:

| Dấu hiệu | Hướng nghi ngờ đầu tiên |
|---|---|
| EADDRNOTAVAIL khi mở kết nối ra cùng một đích; TIME_WAIT tăng nhanh | Ephemeral port exhaustion hoặc nguồn địa chỉ/cổng không cấp được |
| EMFILE và số descriptor gần giới hạn tiến trình | RLIMIT_NOFILE hoặc rò rỉ descriptor |
| ENFILE trên nhiều tiến trình cùng máy | File table toàn hệ thống |
| Kết nối mới timeout khi server tải cao, accept queue tăng | Server không accept kịp hoặc backlog/worker quá tải |
| Chỉ lỗi khi đi qua NAT, nhiều instance cùng egress | NAT port mapping hoặc conntrack capacity |
| ECONNRESET/EOF khi lấy socket idle từ pool | Kết nối stale do peer/proxy đóng trước |
| Latency tăng dù connection ổn định | Pool quá nhỏ, hàng đợi acquire hoặc dịch vụ đích quá tải |

## 13. Các chiến lược khắc phục

### Giảm connection churn

- Dùng HTTP client, database client hoặc RPC channel dùng chung.
- Bật persistent connection và cấu hình pool theo endpoint.
- Không tạo rồi hủy client/transport ở mỗi request.
- Dùng HTTP/2 hoặc HTTP/3 khi cả client, server và hạ tầng hỗ trợ.
- Tái sử dụng TLS connection; cân nhắc session resumption cho kết nối mới.

### Kiểm soát concurrency

- Đặt max connection theo endpoint và tổng thể.
- Giới hạn request/stream đồng thời, không chỉ số socket.
- Đặt acquire timeout và hàng đợi có giới hạn.
- Trả lỗi quá tải sớm hoặc giảm tốc độ nhận việc khi pool đầy.
- Tránh retry không giới hạn; dùng backoff, jitter và retry budget.

### Quản lý vòng đời

- Đặt idle timeout phù hợp với proxy/load balancer.
- Giới hạn tuổi kết nối để làm mới DNS và phân phối tải.
- Đóng socket lỗi; không trả socket stale về pool.
- Drain request và stream đang hoạt động khi shutdown.
- Giữ buffer và trạng thái request cho đến khi thao tác hoàn tất; không tái sử dụng kết nối khi giao thức chưa cho phép.

### Mở rộng hạ tầng khi đã chứng minh giới hạn

Nếu đã giảm churn và giới hạn concurrency hợp lý nhưng vẫn chạm giới hạn hạ tầng, có thể xem xét:

- Tăng số địa chỉ nguồn hoặc phân phối egress qua nhiều NAT gateway.
- Tăng quota connection hoặc port mapping ở load balancer/NAT.
- Phân vùng client theo nhiều endpoint hoặc nhiều instance đích.
- Tăng file descriptor limit và tài nguyên socket sau khi đánh giá RAM.
- Điều chỉnh backlog và worker để server accept/serve đủ nhanh.
- Tăng ephemeral port range nếu dải hiện tại thực sự là nút thắt và không xung đột cổng dành riêng.

Không nên áp dụng tất cả thay đổi cùng lúc. Thay đổi một giới hạn có thể chỉ chuyển nút thắt sang tầng kế tiếp, ví dụ tăng số kết nối client làm database hoặc NAT quá tải.

## 14. Những điểm cần nhớ

- Tái sử dụng kết nối giúp giảm TCP/TLS handshake, số socket mới và áp lực cổng nguồn.
- HTTP persistent connection, TCP keepalive và application heartbeat là ba cơ chế khác mục đích.
- Connection pool cần giới hạn kết nối, hàng đợi, thời gian chờ, idle timeout và maximum lifetime.
- Kết nối trong pool có thể stale vì server, proxy hoặc load balancer đóng nó khi idle.
- TCP phân biệt kết nối bằng bộ bốn địa chỉ/cổng; một source port có thể được dùng cho các tuple khác nhau nếu quy tắc cấp phát cho phép.
- TIME_WAIT bảo vệ TCP khỏi segment cũ và hỗ trợ retransmission ACK cuối; nó không đơn giản là rò rỉ socket.
- Ephemeral port exhaustion thường dễ xảy ra khi tạo kết nối mới liên tục đến cùng endpoint từ cùng source IP.
- NAT có thể cạn port mapping dù từng client riêng lẻ chưa hết cổng.
- File descriptor, listen backlog, conntrack, socket memory và quota của server đều có thể giới hạn kết nối.
- SO_REUSEADDR và SO_REUSEPORT có mục đích riêng; chúng không thay thế connection pooling.
- Cần đo trạng thái socket, tốc độ connect/close, descriptor, backlog và NAT trước khi chỉnh sysctl.
- Pool và backpressure tốt giúp bảo vệ cả client lẫn dịch vụ đích khi tải tăng.

## 15. Tự kiểm tra cách hiểu

1. Một client gửi 500 request HTTP/1.1 đến cùng server. Vì sao giữ một số kết nối persistent có thể hiệu quả hơn mở 500 TCP connections?
2. TCP keepalive có thay thế HTTP persistent connection không? Giải thích mục tiêu của từng cơ chế.
3. Vì sao một kết nối HTTP/2 có thể mang nhiều request đồng thời nhưng vẫn có thể gặp giới hạn concurrency?
4. TIME_WAIT giữ thông tin gì và bảo vệ TCP khỏi vấn đề nào?
5. Một client chỉ có 20.000 ephemeral ports trong dải cấu hình. Vì sao không thể kết luận nó chỉ có thể mở tối đa 20.000 TCP connections đến mọi máy đích?
6. Tại sao nhiều container phía sau một NAT gateway có thể cạn port mapping dù mỗi container còn nhiều cổng nguồn?
7. Phân biệt EMFILE, ENFILE và EADDRNOTAVAIL trong một sự cố mở socket.
8. Vì sao tăng listen backlog không nhất thiết làm tăng số request server xử lý đồng thời?
9. Khi nào cần đặt maximum lifetime cho kết nối trong pool? DNS thay đổi có tự động chuyển kết nối TCP hiện tại sang IP mới không?
10. Một request thất bại khi dùng lại socket idle. Vì sao retry có thể gây thao tác trùng lặp và cần điều kiện gì để retry an toàn?

Hãy lần theo một request từ lúc ứng dụng mượn kết nối, gửi dữ liệu, nhận response rồi trả socket về pool. Sau đó xét trường hợp peer đóng socket, pool đầy, hoặc client mở quá nhiều kết nối mới. Khi phân biệt được giới hạn ở ứng dụng, TCP, tiến trình, kernel và NAT, bạn có thể chọn cách giảm tải đúng tầng thay vì chỉ tăng một con số cấu hình.

