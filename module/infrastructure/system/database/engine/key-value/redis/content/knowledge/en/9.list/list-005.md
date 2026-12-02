# BLPOP, BRPOP và kết nối dành cho lệnh chặn trong Redis

Redis List là một cấu trúc dữ liệu có thứ tự, cho phép thêm và lấy phần tử ở **đầu trái** hoặc **đầu phải**. Hai lệnh **BLPOP** và **BRPOP** giúp consumer **đợi** cho tới khi có phần tử thay vì liên tục gọi LPOP/RPOP. Đây là cơ sở để xây dựng hàng đợi tác vụ đơn giản, hệ thống producer–consumer và worker chạy nền.

Vấn đề không chỉ nằm ở cách viết lệnh. Một lệnh blocking có thể giữ **một kết nối Redis** đang chờ trong thời gian dài. Nếu ứng dụng Java dùng lại chính kết nối đó cho các lệnh GET, SET, INCR hay publish công việc, những lệnh phía sau có thể không được xử lý kịp. Đồng thời, việc pop phần tử **không tạo cơ chế xác nhận hoàn thành công việc**: worker chết sau khi nhận phần tử thì dữ liệu đã bị lấy khỏi List nguồn.

Bài học thuộc chương **List** của module Redis, tập trung vào ngữ nghĩa BLPOP/BRPOP, timeout, nhiều khóa, kết nối chuyên dụng, Java/Lettuce và chiến lược tăng độ tin cậy khi ứng dụng cần xử lý công việc có giá trị.

## 1. List và các hướng thêm, lấy phần tử

Một List trong Redis là dãy có thứ tự. Các phần tử giữ nguyên thứ tự theo các lệnh thêm vào đầu hoặc cuối:

| Lệnh | Tác dụng |
| --- | --- |
| **LPUSH key value [value ...]** | Thêm phần tử vào **bên trái** List. |
| **RPUSH key value [value ...]** | Thêm phần tử vào **bên phải** List. |
| **LPOP key [count]** | Lấy và xóa phần tử ở **bên trái**; nếu rỗng trả nil. |
| **RPOP key [count]** | Lấy và xóa phần tử ở **bên phải**; nếu rỗng trả nil. |
| **BLPOP key [key ...] timeout** | Chờ tới khi lấy được phần tử ở **bên trái** của một List. |
| **BRPOP key [key ...] timeout** | Chờ tới khi lấy được phần tử ở **bên phải** của một List. |
| **LLEN key** | Đếm số phần tử hiện còn trong List. |
| **LRANGE key start stop** | Đọc một phần hoặc toàn bộ List, **không** lấy phần tử ra. |

Ví dụ tạo một List:

~~~bash
redis-cli DEL lab:list:basic
redis-cli RPUSH lab:list:basic job-A job-B job-C
# (integer) 3

redis-cli LRANGE lab:list:basic 0 -1
# 1) "job-A"
# 2) "job-B"
# 3) "job-C"
~~~

Danh sách theo thứ tự **trái → phải**:

~~~text
Đầu trái                                    Đầu phải
   |                                            |
   v                                            v
[ job-A ]  <-->  [ job-B ]  <-->  [ job-C ]
   ^                                            ^
   |                                            |
 LPOP / BLPOP                               RPOP / BRPOP
~~~

Nếu lấy bằng **LPOP** hoặc **BLPOP**, phần tử đầu tiên là **job-A**. Nếu lấy bằng **RPOP** hoặc **BRPOP**, phần tử đầu tiên là **job-C**. Sự khác biệt này quyết định hàng đợi của bạn là FIFO hay LIFO.

### 1.1. Hai cách xây dựng FIFO

Có thể dùng một trong hai cặp sau:

~~~text
RPUSH để thêm bên phải + BLPOP để lấy bên trái
LPUSH để thêm bên trái + BRPOP để lấy bên phải
~~~

Cả hai đều lấy phần tử vào trước ra trước (**FIFO**) khi producer thêm theo trình tự bình thường.

Ngược lại, **LPUSH + BLPOP** hoặc **RPUSH + BRPOP** lấy từ chính phía vừa thêm và có tính chất **LIFO** (ngăn xếp). Không suy ra FIFO chỉ từ tên lệnh BLPOP hoặc BRPOP; phải xét **cả hướng producer đẩy vào**.

## 2. BLPOP: chờ rồi lấy phần tử ở đầu trái

### 2.1. Cú pháp

~~~redis
BLPOP key [key ...] timeout
~~~

Lệnh kiểm tra các List được chỉ định:

- Nếu đã có phần tử khả dụng, Redis **lấy và xóa** một phần tử ở đầu trái của List được chọn rồi trả kết quả ngay.
- Nếu tất cả List đều trống hoặc chưa tồn tại, Redis đưa client vào trạng thái **blocked**, chờ một trong các List có phần tử hoặc chờ hết thời hạn.
- Nếu timeout hết mà không có phần tử, trả kết quả **nil/null** theo giao thức và client.
- Nếu thao tác trên một khóa có kiểu dữ liệu không phải List, Redis báo lỗi kiểu dữ liệu không phù hợp.

Khi thành công, BLPOP trả **hai thông tin**: tên List đã cung cấp phần tử và giá trị phần tử đó. Đây không phải một String đơn lẻ.

### 2.2. Thực hành với hai cửa sổ terminal

**Terminal A — consumer:**

~~~bash
redis-cli DEL lab:queue:jobs
redis-cli BLPOP lab:queue:jobs 10
~~~

Lệnh ở terminal A có thể chờ tối đa **10 giây**. Trong khoảng này, ở **terminal B — producer**:

~~~bash
redis-cli RPUSH lab:queue:jobs task-001
# (integer) 1
~~~

Nếu producer thêm trước khi hết 10 giây, terminal A nhận kết quả tương tự:

~~~text
1) "lab:queue:jobs"
2) "task-001"
~~~

Sau đó:

~~~bash
redis-cli LLEN lab:queue:jobs
# (integer) 0
~~~

**BLPOP đã lấy và loại bỏ phần tử khỏi List**. Nếu không có producer đẩy dữ liệu trong thời hạn, BLPOP trả nil; đó là **kết quả timeout bình thường của lệnh chặn**, không nhất thiết là lỗi kết nối.

### 2.3. Redis có thể chặn khi List chưa tồn tại

Redis thường không giữ một key List rỗng: khi phần tử cuối cùng bị pop, key List có thể biến mất khỏi keyspace. Điều này không cản trở BLPOP.

~~~bash
redis-cli DEL lab:queue:waiting
redis-cli BLPOP lab:queue:waiting 5
~~~

Dù key chưa tồn tại, BLPOP vẫn có thể đợi. Khi producer **RPUSH** hoặc **LPUSH** phần tử vào key đó, Redis có thể đánh thức client đang chờ. Không cần tạo sẵn một List rỗng trước khi consumer khởi động.

## 3. BRPOP: chờ rồi lấy phần tử ở đầu phải

### 3.1. Cú pháp

~~~redis
BRPOP key [key ...] timeout
~~~

**BRPOP** giống BLPOP về nguyên tắc blocking, timeout và dạng kết quả, nhưng lấy phần tử **ở cuối phải** của List.

Ví dụ thực hành độc lập:

**Terminal A:**

~~~bash
redis-cli DEL lab:queue:emails
redis-cli BRPOP lab:queue:emails 10
~~~

**Terminal B:**

~~~bash
redis-cli LPUSH lab:queue:emails email-001
# (integer) 1
~~~

Nếu producer chạy trong thời gian A đang chờ, A nhận:

~~~text
1) "lab:queue:emails"
2) "email-001"
~~~

Trong một ví dụ List có sẵn:

~~~bash
redis-cli DEL lab:list:direction
redis-cli RPUSH lab:list:direction A B C
redis-cli RPOP lab:list:direction
# "C"
redis-cli LPOP lab:list:direction
# "A"
redis-cli LRANGE lab:list:direction 0 -1
# 1) "B"
~~~

**BLPOP** và **BRPOP** đều là lệnh **blocking pop**, không phải cơ chế subscribe/broadcast. Mỗi phần tử bị lấy ra chỉ giao cho **một lần pop thành công** trong luồng thực thi hiện tại. Một producer có thể thêm nhiều phần tử, nhiều worker có thể lấy mỗi worker một phần tử; không có fan-out tự động đến mọi subscriber như Pub/Sub.

## 4. Timeout của BLPOP/BRPOP và những timeout khác

### 4.1. Tham số cuối cùng là timeout tính bằng giây

~~~redis
BLPOP queue:jobs 5
BRPOP queue:jobs 0
~~~

- **5**: đợi tối đa khoảng 5 giây để có phần tử.
- **0**: chờ **vô hạn** ở tầng lệnh Redis cho đến khi có phần tử hoặc kết nối/trạng thái client bị can thiệp.
- Trên các phiên bản Redis hỗ trợ, timeout có thể là số giây dạng thập phân; nên kiểm tra phiên bản Redis và API client nếu cần giới hạn dưới một giây.

Timeout **chỉ được dùng khi chưa lấy được phần tử**. Nếu List đã có phần tử, Redis trả kết quả ngay, không cố chờ đủ 5 giây.

### 4.2. Timeout của lệnh Redis khác với timeout phía Java

Giả sử:

~~~text
BLPOP queue:jobs 30           # Redis được phép chờ đến 30 giây
Command timeout Java = 3 giây # Java chỉ đợi tối đa 3 giây
~~~

Sau 3 giây, Java client có thể báo timeout, trong khi ở phía Redis **lệnh blocking có thể vẫn đang chờ**. Nếu một phần tử được thêm vào ở giây thứ 4, tùy hành vi client và kết nối, phần tử có thể đã được pop nhưng ứng dụng không còn xử lý kết quả đó.

Vì vậy phải xác định quan hệ thời gian:

| Lớp | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| **BLPOP/BRPOP timeout** | 10 giây | Redis chờ phần tử trước khi trả nil. |
| **Connect timeout** | 2 giây | Giới hạn thời gian thiết lập kết nối TCP của client. |
| **Command/read timeout của Java** | 12–15 giây | Thời gian client chờ kết quả lệnh; nên lớn hơn thời gian block có hữu hạn cộng khoảng dự phòng phù hợp. |
| **Pool wait timeout** | 1 giây | Chờ mượn một kết nối từ pool; có thể xảy ra trước khi gửi BLPOP. |
| **Redis server timeout** | Cấu hình timeout trong redis.conf | Chính sách ngắt client thông thường khi nhàn rỗi; không thay thế deadline của lệnh blocking. |
| **TCP keepalive / proxy idle timeout** | Phụ thuộc hệ điều hành hoặc thiết bị mạng | Kiểm tra sức sống của đường TCP hoặc chính sách của mạng trung gian. |

Các số trên **chỉ là ví dụ**, không phải khuyến nghị cố định. Mục tiêu là tránh đặt timeout phía Java quá ngắn so với thời gian chặn chủ động của Redis. Với BLPOP timeout bằng **0** (đợi vô hạn), phải thiết kế riêng cơ chế dừng worker và giới hạn chờ của ứng dụng; không tự suy ra command timeout hữu hạn sẽ hủy tác vụ ở server.

### 4.3. Redis server timeout không phải command timeout

Trong cấu hình Redis:

~~~conf
# Đóng client thông thường idle sau 600 giây.
timeout 600

# TCP keepalive được cấu hình ở tầng socket, đơn vị giây.
tcp-keepalive 300
~~~

Đây là chính sách **kết nối**, không phải timeout của **BLPOP**. Redis xử lý client đang ở trạng thái blocked bởi lệnh blocking theo quy tắc riêng, không nên giả định timeout nhàn rỗi của client thông thường sẽ tự hủy BLPOP. TCP keepalive cũng không tạo một lệnh Redis mới hay tự trả kết quả cho worker.

## 5. Vì sao cần kết nối dành riêng cho lệnh chặn?

### 5.1. Một Redis connection có thể bị chiếm bởi BLPOP

Đường truyền RESP thông thường được tổ chức trên TCP connection. Khi client gửi **BLPOP** và server đưa connection đó vào trạng thái blocked, Redis **chưa trả phản hồi của BLPOP**. Các lệnh gửi tiếp trên cùng connection phải chờ đến khi trạng thái chặn được giải quyết theo quy tắc giao thức và client.

~~~mermaid
sequenceDiagram
    participant App as Java application
    participant Conn as Redis connection A
    participant Redis as Redis
    App->>Conn: BLPOP jobs 0
    Conn->>Redis: BLPOP jobs 0
    Note over Conn,Redis: Đợi cho đến khi có phần tử
    App->>Conn: GET cache:42
    Note over Conn: GET không có đường thực thi độc lập
    Note over App: GET có thể chờ lâu, timeout hoặc bị xếp hàng
    Note over Redis: Producer trên connection B đẩy item
    Redis-->>Conn: [jobs, item]
    Conn-->>App: Kết quả BLPOP
    Conn->>Redis: GET cache:42
    Redis-->>Conn: Giá trị GET
~~~

Điều này đặc biệt nguy hiểm trong ứng dụng dùng **Lettuce**, vốn hỗ trợ chia sẻ một kết nối thread-safe cho nhiều lệnh thông thường: thread-safe **không** đồng nghĩa các lệnh khác được phục vụ độc lập khi connection đang blocked.

**Quy tắc quan trọng:** dùng **kết nối riêng cho consumer chạy BLPOP/BRPOP**, hoặc pool/connection factory được cấu hình dành riêng cho loại tác vụ blocking, và dùng kết nối khác cho GET/SET/INCR, producer và các thao tác nghiệp vụ bình thường.

### 5.2. Kết nối riêng không nhất thiết là một server riêng

Ví dụ kiến trúc:

~~~mermaid
flowchart LR
    P["HTTP handlers / cache reads"] --> C1["Redis connection/pool thường"]
    W1["Worker 1"] --> B1["Connection blocking 1"]
    W2["Worker 2"] --> B2["Connection blocking 2"]
    PR["Producer"] --> C2["Connection producer"]
    C1 --> R["Redis node"]
    B1 --> R
    B2 --> R
    C2 --> R
~~~

Mọi connection có thể trỏ tới **cùng Redis node**. Điểm khác biệt là **không tái sử dụng một socket đang đợi BLPOP cho các request cần phản hồi ngay**.

Nếu worker có một thread đang gọi BLPOP vô hạn, thread đó có thể bị giữ ở thao tác chờ. Với API bất đồng bộ, thread Java không nhất thiết bị chặn giống API sync, nhưng **connection Redis tương ứng vẫn blocked ở phía server**. Việc chuyển sang async không tự loại bỏ yêu cầu tách đường kết nối.

### 5.3. Connection pool cần tính đúng dung lượng

Giả sử có 30 pod, mỗi pod chạy 8 consumer blocking trên **cùng một Redis node**. Chỉ riêng consumer có thể cần **30 × 8 = 240 connection** chờ lâu, chưa kể kết nối producer, cache, giám sát, tác vụ quản trị và các lần reconnect.

Nếu pool chung có **max-active = 8** và cả 8 suất đều bị BLPOP chiếm, những lệnh bình thường cần mượn connection có thể bị **pool wait timeout** dù Redis server chưa chạm **maxclients**.

Cần kiểm soát:

1. Số worker đang block đồng thời trên mỗi pod.
2. Pool hoặc connection dành riêng cho blocking.
3. Tổng số connection tới **từng Redis node** và giới hạn **maxclients**.
4. Cơ chế reconnect, shutdown và thời gian chờ của pool.
5. Thời gian chặn hữu hạn nếu worker cần được dừng/triển khai lại sạch sẽ.

## 6. Chờ trên nhiều List và thứ tự ưu tiên

Một lệnh BLPOP/BRPOP có thể nhận **nhiều key**:

~~~redis
BLPOP queue:urgent queue:normal 5
~~~

Redis kiểm tra theo **thứ tự key trong câu lệnh**. Khi nhiều List đã có phần tử ngay lúc gọi, List xuất hiện trước được chọn:

~~~bash
redis-cli DEL lab:queue:urgent lab:queue:normal
redis-cli RPUSH lab:queue:normal normal-001
redis-cli RPUSH lab:queue:urgent urgent-001

redis-cli BLPOP lab:queue:urgent lab:queue:normal 1
# 1) "lab:queue:urgent"
# 2) "urgent-001"
~~~

Sau khi urgent hết phần tử, lần gọi tiếp theo có thể lấy normal:

~~~bash
redis-cli BLPOP lab:queue:urgent lab:queue:normal 1
# 1) "lab:queue:normal"
# 2) "normal-001"
~~~

Thứ tự danh sách key giúp triển khai **ưu tiên đơn giản**, nhưng cần nhìn nhận hệ quả: nếu hàng đợi ưu tiên cao luôn đầy, hàng đợi ưu tiên thấp có thể chờ rất lâu khi worker tiếp tục chọn key ưu tiên cao.

Khi một client đang blocked trên nhiều key trống, Redis đánh thức client khi có phần tử phù hợp; thứ tự những thao tác đẩy vào các key và cách Redis xử lý các thay đổi trong giao dịch có thể ảnh hưởng key được lấy. Đừng sử dụng một BLPOP nhiều key như cơ chế lập lịch ưu tiên công bằng tuyệt đối.

### 6.1. Nhiều consumer cùng đợi một List

~~~text
Consumer A: BLPOP queue:work 0  (đã block trước)
Consumer B: BLPOP queue:work 0  (block sau)
Producer:  RPUSH queue:work job-1
~~~

Khi List chưa có phần tử và nhiều client đang chờ trên cùng key, Redis thường phục vụ những client bị blocked **theo thứ tự vào hàng đợi chờ** cho key đó. Nếu producer thêm nhiều phần tử, các consumer có thể lần lượt được phục vụ.

Không diễn giải điều này thành cam kết phân phối tải công bằng toàn hệ thống. Sau khi một consumer nhận phần tử, tốc độ xử lý và thời điểm consumer quay lại BLPOP quyết định thứ tự các lần nhận tiếp theo. Worker nhanh có thể lấy nhiều công việc hơn worker chậm.

Nếu dùng nhiều Redis Cluster node, mỗi List được định tuyến theo hash slot và trạng thái chờ là trên node quản lý key đó.

## 7. Tính nguyên tử của pop và giới hạn đảm bảo giao việc

**BLPOP và BRPOP lấy một phần tử ra khỏi List một cách nguyên tử** trên Redis server: hai worker không cùng pop một phần tử từ một List bằng hai lệnh thành công độc lập trong điều kiện keyspace không bị phục hồi/ghi lại ngoài mô hình này.

Nhưng câu “một phần tử được lấy ra một lần” **không tương đương** “một công việc được xử lý thành công đúng một lần”.

~~~mermaid
sequenceDiagram
    participant Producer as Producer
    participant Redis as Redis List
    participant Worker as Worker A
    Producer->>Redis: RPUSH jobs job-17
    Redis-->>Producer: OK / list length
    Worker->>Redis: BLPOP jobs 0
    Redis-->>Worker: [jobs, job-17]
    Note over Redis: job-17 không còn trong jobs
    Note over Worker: Worker gặp sự cố trước khi lưu kết quả
    Note over Redis,Worker: Không có ACK hoặc auto-redelivery từ BLPOP
~~~

**Điểm mất dữ liệu về mặt nghiệp vụ:** nếu worker chết **sau khi Redis đã pop nhưng trước khi công việc hoàn tất**, Redis không tự cho phần tử trở lại List. Trường hợp client bị command timeout cũng có thể dẫn tới kết quả không chắc chắn: Redis có thể đã pop phần tử trong khi ứng dụng không nhận được dữ liệu để xử lý.

Do đó, BLPOP/BRPOP phù hợp nhất với các tác vụ:

- Có thể chấp nhận mất một số phần tử, hoặc có nguồn dữ liệu khác để tái tạo.
- Chạy nền đơn giản, không cần xác nhận, retry hoặc kiểm toán từng phần tử.
- Đã có cơ chế khôi phục ở tầng nghiệp vụ và chấp nhận rủi ro pop rồi worker ngừng.

Với đơn hàng, thanh toán, email quan trọng hoặc event phải xử lý, cần bổ sung mô hình xác nhận/khôi phục hoặc chọn cơ chế hàng đợi phù hợp hơn.

## 8. Mẫu hàng đợi cải thiện độ tin cậy với BLMOVE

### 8.1. Chuyển nguyên tử từ pending sang processing

Redis 6.2 bổ sung **BLMOVE**, có thể đợi phần tử rồi **di chuyển** nó từ một List nguồn sang một List đích trong cùng thao tác:

~~~redis
BLMOVE source destination LEFT|RIGHT LEFT|RIGHT timeout
~~~

Ví dụ dùng pending theo chiều **LPUSH** và lấy ở bên phải (**FIFO**):

~~~text
Producer: LPUSH jobs:{email}:pending job-001
Consumer: BLMOVE jobs:{email}:pending jobs:{email}:processing RIGHT LEFT 10
~~~

Lệnh BLMOVE lấy phần tử ở đầu phải của **pending**, đồng thời thêm nó vào đầu trái của **processing**, rồi **trả về giá trị phần tử**. Việc chuyển hai List là nguyên tử trong phạm vi Redis node.

~~~mermaid
flowchart LR
    P["Producer LPUSH"] --> A["jobs:{email}:pending"]
    A -->|"BLMOVE RIGHT LEFT"| B["jobs:{email}:processing"]
    B --> C["Worker xử lý"]
    C -->|"LREM khi thành công"| D["Đã xác nhận"]
    B -->|"Worker chết"| R["Cần cơ chế quét và requeue"]
    R --> A
~~~

Với mẫu này, nếu worker ngừng ngay sau khi BLMOVE trả kết quả, phần tử **không biến mất khỏi mọi List**: nó vẫn có thể nằm trong processing và được một tiến trình phục hồi xét lại.

### 8.2. Xác nhận xử lý bằng LREM

Khi tác vụ hoàn tất:

~~~redis
LREM jobs:{email}:processing 1 job-001
~~~

Lệnh **LREM key 1 value** xóa một phần tử khớp giá trị bắt đầu từ đầu trái List, trả về số phần tử đã xóa. Tuy nhiên:

- Nếu nhiều job có cùng chuỗi payload, **LREM có thể xóa nhầm bản ghi**. Nên gắn **job ID duy nhất** và biểu diễn dữ liệu đủ để phân biệt.
- Cần quản lý **processing timestamp**, chủ worker và thời gian lease nếu muốn biết job nào thực sự quá hạn.
- Nếu worker chết, Redis **không tự chuyển phần tử từ processing về pending**. Phải có một reaper/recovery worker, hoặc dùng cơ chế quản lý hàng đợi có sẵn.
- Nếu worker xử lý xong nghiệp vụ rồi chết trước LREM, job có thể được giao lại và **xử lý trùng**. Cần bảo đảm idempotency khi xử lý.

### 8.3. BRPOPLPUSH và thay thế bằng BLMOVE

Trong Redis trước 6.2, một mẫu thường dùng là:

~~~redis
BRPOPLPUSH source destination timeout
~~~

Lệnh này lấy từ bên phải source và đẩy sang bên trái destination. Từ Redis 6.2, **BLMOVE source destination RIGHT LEFT timeout** biểu đạt cùng hướng di chuyển và được ưu tiên dùng cho code mới. **BRPOPLPUSH** được đánh dấu deprecated trong các phiên bản Redis hiện đại.

Với Redis Cluster, **source và destination cần cùng hash slot**. Hash tag như **jobs:{email}:pending** và **jobs:{email}:processing** giúp đáp ứng ràng buộc này.

BLMOVE chỉ là một thành phần của quy trình **at-least-once nếu hệ thống chủ động requeue và retry**; nó không tự tạo exactly-once, không tự xác nhận, và vẫn phụ thuộc persistence/replication của Redis.

## 9. Khi nào nên dùng Redis Streams?

**Redis Streams** cung cấp các khái niệm hữu ích cho hàng đợi công việc cần theo dõi trạng thái:

- **XADD** ghi entry vào Stream với ID.
- **XREADGROUP** cho consumer group đọc entry theo chính sách tương ứng.
- **Pending Entries List (PEL)** giúp nhóm theo dõi các entry đã được giao nhưng chưa được xác nhận.
- **XACK** xác nhận đã xử lý.
- **XAUTOCLAIM** hoặc cơ chế claim khác hỗ trợ nhận lại các entry pending quá lâu.

Mô hình Streams thuận tiện hơn List + BLMOVE nếu hệ thống cần audit, consumer groups, retry và recovery nhiều worker. Dù vậy, Streams cũng **không bảo đảm exactly-once end-to-end** chỉ nhờ XACK; consumer vẫn cần idempotency, xử lý lỗi và chính sách persistence/replication. Stream bị trim/xóa/eviction có thể làm mất dữ liệu bất chấp PEL.

| Nhu cầu | List + BLPOP/BRPOP | List + BLMOVE | Streams + consumer group |
| --- | --- | --- | --- |
| Worker chờ có dữ liệu | Có | Có | Có (XREADGROUP BLOCK) |
| Đơn giản, ít trạng thái | Rất phù hợp | Trung bình | Phức tạp hơn |
| Pop khỏi pending | Có | Có, đồng thời đưa sang processing | Entry vẫn nằm trong Stream theo chính sách retention |
| Có ACK tích hợp | Không | Không; tự xây LREM và metadata | Có XACK và PEL |
| Tự động retry job khi worker chết | Không | Không; cần reaper | Cần cấu hình/logic claim và retry |
| Dễ quan sát pending theo consumer | Không | Cần tự xây | Có cấu trúc hỗ trợ |
| Bảo đảm xử lý đúng một lần | Không | Không | Không tự động |

Việc chọn công cụ tùy vào độ tin cậy nghiệp vụ, khả năng vận hành và lượng dữ liệu cần giữ. Không cần triển khai Streams cho một hàng đợi test rất nhỏ, nhưng cũng không nên dùng BLPOP đơn giản làm hệ thống đảm bảo giao dịch nếu thiếu kế hoạch phục hồi.

## 10. Redis Cluster và nhiều khóa blocking

Với Redis Cluster, mỗi key thuộc một **hash slot**. Khi gọi BLPOP hoặc BRPOP với nhiều List trong một lệnh, các key phải đáp ứng yêu cầu định tuyến của lệnh nhiều khóa.

Ví dụ có thể gặp **CROSSSLOT**:

~~~redis
BLPOP queue:urgent queue:normal 5
~~~

Hai tên này không được bảo đảm cùng hash slot. Thiết kế key cùng hash tag nếu chúng cần được kiểm tra trong cùng một lệnh:

~~~redis
BLPOP queue:{tenant42}:urgent queue:{tenant42}:normal 5
~~~

Cả hai dùng **{tenant42}**, vì vậy cùng slot.

Một List duy nhất như **queue:{tenant42}:jobs** có thể hoạt động trên một slot mà không cần nhiều khóa cùng slot. Tuy nhiên mọi producer và consumer cho List đó đều truy cập primary phụ trách slot; nếu hàng đợi cực lớn, nó có thể trở thành điểm nóng về tải.

Các điều cần lưu ý:

1. Client cần **hỗ trợ Redis Cluster** và biết định tuyến đến đúng primary của slot.
2. Nếu xảy ra failover, slot migration hoặc mất kết nối, lệnh BLPOP đang chờ có thể bị gián đoạn và cần reconnect.
3. **Không coi số lần pop thành công trên primary cũ là bền vững tuyệt đối** khi replication bất đồng bộ và failover.
4. Nếu cần phân vùng tải, dùng nhiều List theo tenant/shard hoặc chuyển sang cấu trúc hàng đợi có quy tắc partition phù hợp.
5. Không dùng một hash tag **{global}** cho tất cả tenant chỉ để tránh CROSSSLOT, vì có thể dồn tải vào một slot.

## 11. Java với Lettuce: dành kết nối riêng cho BLPOP

Lettuce là Redis client thường dùng trong Java và Spring Data Redis. Với lệnh blocking, có thể **tạo connection riêng cho worker** và sử dụng connection khác cho producer, cache và các thao tác CRUD.

### 11.1. Consumer blocking dùng kết nối chuyên dụng

Ví dụ sau dùng Lettuce sync API:

~~~java
import io.lettuce.core.KeyValue;
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

public final class BlockingListWorker {

    public static void main(String[] args) {
        RedisClient client = RedisClient.create("redis://localhost:6379");

        try {
            // Connection này dành riêng cho vòng lặp consumer.
            try (StatefulRedisConnection<String, String> blockingConnection =
                    client.connect()) {

                RedisCommands<String, String> commands =
                    blockingConnection.sync();

                boolean running = true;

                while (running && !Thread.currentThread().isInterrupted()) {
                    // Chờ hữu hạn để có cơ hội kiểm tra trạng thái dừng.
                    KeyValue<String, String> popped =
                        commands.blpop(5, "lab:queue:jobs");

                    if (popped == null) {
                        continue; // Hết 5 giây mà chưa có job.
                    }

                    String key = popped.getKey();
                    String job = popped.getValue();

                    System.out.printf("Received from %s: %s%n", key, job);

                    // Xử lý job thực tế tại đây.
                    // Với BLPOP, job đã bị loại khỏi List nguồn.
                }
            }
        } finally {
            client.shutdown();
        }
    }
}
~~~

Để thử, mở một terminal khác:

~~~bash
redis-cli RPUSH lab:queue:jobs job-1
redis-cli RPUSH lab:queue:jobs job-2
~~~

Worker lấy các job theo FIFO do producer **RPUSH** và consumer **BLPOP**.

**Lưu ý triển khai:**

- Mẫu trên giả định Redis local không yêu cầu authentication/TLS; cấu hình client phải phù hợp môi trường thật.
- Tùy phiên bản Lettuce, thời gian chờ lệnh có thể cần được thiết lập để **command timeout lớn hơn thời gian block 5 giây**, cộng độ dự phòng. Kiểm tra cấu hình client thực tế trước khi chạy.
- Một số API thể hiện kết quả timeout bằng **null**; trong ứng dụng dùng thư viện/phiên bản khác cần kiểm tra kiểu trả về và xử lý đúng.
- Việc đặt cờ **running** thành false trong một thread khác không tự chấm dứt ngay một lời gọi BLPOP vô hạn. Chọn block hữu hạn hoặc cơ chế dừng connection có kiểm soát.
- Bài này dùng **sync API** cho dễ đọc. Khi dùng async/reactive, vẫn cần connection không bị các lệnh không liên quan sử dụng trong lúc server đang blocked.

### 11.2. Producer dùng một connection khác

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;

public final class ListProducer {

    public static void main(String[] args) {
        RedisClient client = RedisClient.create("redis://localhost:6379");

        try {
            try (StatefulRedisConnection<String, String> producerConnection =
                    client.connect()) {

                long length = producerConnection.sync().rpush(
                    "lab:queue:jobs",
                    "job-3",
                    "job-4"
                );

                System.out.println("Queue length after push: " + length);
            }
        } finally {
            client.shutdown();
        }
    }
}
~~~

Đây là ví dụ hai tiến trình để dễ quan sát. Trong một ứng dụng thực tế, có thể quản lý RedisClient dùng chung theo vòng đời dịch vụ, **không tạo RedisClient mới cho từng request**. Consumer dùng connection chuyên dụng; producer dùng connection bình thường được quản lý riêng.

### 11.3. Thiết lập Lettuce timeout phù hợp

Một cấu hình minh họa nếu muốn dành 5 giây chờ trên Redis:

~~~yaml
spring:
  data:
    redis:
      host: localhost
      port: 6379
      connect-timeout: 2s
      timeout: 8s
~~~

Cấu hình trên thuộc **Spring Boot 3.x**, mô tả command timeout phía ứng dụng. Nó **không tạo kết nối riêng** cho consumer chỉ bằng khai báo YAML. Tách connection cần thực hiện trong cấu trúc ứng dụng (ví dụ RedisConnectionFactory riêng, cấu hình pool hoặc quản lý connection chuyên dụng) tùy version Spring Data Redis/Lettuce đang sử dụng.

Khi gọi BLPOP bằng API Spring Data Redis, có thể dùng **ListOperations.leftPop(key, Duration.ofSeconds(5))** nếu phiên bản hỗ trợ; cũng phải kiểm tra connection thực tế, vì cách Spring Data Redis quản lý kết nối có thể khác với code Lettuce trực tiếp.

### 11.4. Hủy worker và shutdown

Một quy trình dừng worker hợp lý:

1. **Ngừng nhận thêm công việc mới** theo trạng thái ứng dụng.
2. Dùng **timeout hữu hạn** (ví dụ 5 giây) để BLPOP định kỳ trả về và vòng lặp kiểm tra cờ shutdown.
3. Cho phép job đã nhận được hoàn tất hoặc được xử lý theo quy tắc recovery.
4. Đóng **blocking connection**, sau đó đóng RedisClient/pool khi không còn dùng.
5. Ghi log lý do dừng và số job đang xử lý, không log payload nhạy cảm.

Nếu buộc phải dùng timeout bằng 0, cơ chế đóng kết nối hoặc unblocking có thể là phương án giải phóng worker. Tuy nhiên việc đóng connection và cancel Future **không bảo đảm** rằng Redis chưa pop một phần tử; phải chuẩn bị cho kết quả chưa chắc chắn.

## 12. CLIENT LIST, CLIENT UNBLOCK và chẩn đoán blocked client

### 12.1. Quan sát client đang blocked

Từ một **connection quản trị riêng**, có quyền phù hợp:

~~~bash
redis-cli INFO clients
redis-cli CLIENT LIST
~~~

**INFO clients** có chỉ số như **blocked_clients** cho biết số client đang chờ trong các thao tác blocking tại thời điểm truy vấn. **CLIENT LIST** liệt kê thông tin từng connection, trong đó có ID, flags, địa chỉ, tuổi kết nối, thời gian nhàn rỗi và lệnh gần đây.

Ở một số phiên bản, **flags** có ký hiệu **b** đối với client đang blocked. Đừng dựa hoàn toàn vào một ký hiệu nếu phiên bản Redis hoặc cách xuất metric đã thay đổi; hãy đối chiếu lệnh hiện hành và tài liệu của đúng bản.

Ví dụ:

~~~bash
redis-cli INFO clients
# ... blocked_clients:3 ...

redis-cli CLIENT LIST
# ... id=123 ... flags=b ... cmd=blpop ...
~~~

Đây là **đầu ra minh họa**, không phải kết quả cố định.

### 12.2. Bỏ trạng thái block bằng CLIENT UNBLOCK

Ở terminal A:

~~~bash
redis-cli CLIENT ID
# Ví dụ trả 123
redis-cli BLPOP lab:queue:empty 0
~~~

Ở terminal B:

~~~bash
redis-cli CLIENT UNBLOCK 123 ERROR
# (integer) 1 nếu có một client đang blocked được unblocking
~~~

Redis trả lỗi về terminal A do chế độ **ERROR**. Có thể dùng:

~~~redis
CLIENT UNBLOCK 123 TIMEOUT
~~~

để tạo phản hồi tương tự khi lệnh blocking hết thời gian chờ.

**CLIENT UNBLOCK** chỉ áp dụng cho client đang bị block theo cơ chế Redis hỗ trợ; không phải lệnh hủy chung cho mọi GET/SET/INCR hoặc rollback thao tác đã hoàn tất. Thao tác quản trị cần quyền ACL phù hợp và phải xác nhận **ID đúng connection** trước khi dùng.

### 12.3. CLIENT KILL có thể đóng connection

Nếu cần chấm dứt hẳn một connection, Redis còn có **CLIENT KILL ID <id>**. Đây là hành động đóng connection, không thu hồi công việc đã được pop hoặc thao tác ghi đã thực thi. Dùng trong quy trình xử lý sự cố có kiểm soát, tránh đóng nhầm connection của ứng dụng khác.

### 12.4. Những dấu hiệu thường gặp

| Triệu chứng | Nguyên nhân cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| GET/SET bị timeout khi consumer BLPOP 0 | Dùng chung socket với lệnh blocking | Cấp connection riêng cho consumer. |
| Pool báo hết connection dù Redis vẫn còn chỗ | Các suất pool đều bị worker giữ khi block | Pool riêng, tăng/tối ưu kích thước pool hợp lý. |
| Worker cứ timeout mỗi 5 giây, không nhận job | Không có producer, producer sai key/DB, job không được enqueue | Kiểm tra key, kết nối, RPUSH/LPUSH và log producer. |
| Job có trong List nhưng worker không lấy | Worker đang chờ key khác, dùng sai Redis node, lỗi kết nối hoặc TYPE sai | Kiểm tra LLEN, TYPE, CLIENT LIST, key name và routing. |
| Worker nhận job rồi tiến trình chết, job biến mất | BLPOP đã xóa phần tử, không có ACK | Cân nhắc BLMOVE/Streams với phục hồi và idempotency. |
| Có backlog dài dù nhiều worker | Worker xử lý chậm, số consumer thấp, hot slot hoặc downstream nghẽn | Quan sát LLEN, tốc độ enqueue/dequeue, CPU và số worker. |
| App báo command timeout trước khi BLPOP hết hạn | Command timeout phía client ngắn hơn blocking timeout | Điều chỉnh ngân sách thời gian và cơ chế cancel. |
| Sau failover worker mất kết nối | Kết nối cũ đến node không còn phục vụ slot | Reconnect bằng cluster-aware client, xử lý kết quả chưa rõ. |
| Không thể BLPOP nhiều List trên Cluster | Các key khác hash slot | Thiết kế hash tag chung cho key liên quan. |

### 12.5. Metric nên theo dõi

Ở **Redis**: số lượng blocked clients, connected clients, rejected connections, LLEN của những hàng đợi quan trọng, INFO stats, INFO memory, độ trễ và tình trạng replication.

Ở **ứng dụng Java**: số worker đang chờ, số job enqueue/dequeue mỗi giây, thời gian từ lúc enqueue tới lúc nhận, thời gian xử lý, lỗi command timeout/reconnect, số lần requeue và số job pending quá hạn (nếu dùng BLMOVE).

**LLEN chỉ đo số phần tử còn trong List hiện tại**. Với BLPOP, job đang xử lý đã rời List; LLEN = 0 không chứng minh hệ thống không còn job dang dở.

## 13. Những tình huống dễ hiểu sai

### 13.1. BLPOP trong MULTI/EXEC

Các lệnh blocking được gọi trong một giao dịch **MULTI/EXEC** không hoạt động như một lời gọi BLPOP độc lập có thể chờ vô hạn. Khi List không có phần tử, lệnh blocking trong ngữ cảnh giao dịch có thể trả kết quả nil thay vì chặn EXEC chờ dữ liệu.

Không dùng **MULTI/EXEC + BLPOP** để xây dựng quy trình “đợi đến khi có job rồi mới chạy toàn bộ giao dịch”. Nếu cần chờ rồi chuyển trạng thái atomically, dùng BLMOVE cho mô hình List phù hợp hoặc công cụ hàng đợi khác.

### 13.2. Command timeout không chứng minh chưa pop

~~~text
t=0s: Java gửi BLPOP queue 10
t=2s: Producer thêm job
t=3s: Client Java báo timeout do bị nghẽn/đường mạng
~~~

Redis **có thể đã pop job ở t=2s** nhưng client không nhận được phản hồi hợp lệ trước deadline. Nếu ngay lập tức retry, có thể nhận job khác, còn job cũ cần được đối soát theo mô hình nghiệp vụ.

### 13.3. Một consumer không phải subscription

BLPOP không phát bản sao cùng phần tử cho tất cả worker. Nếu muốn nhiều hệ thống nhận cùng một sự kiện, phải thiết kế fan-out: nhiều hàng đợi, Pub/Sub, hoặc Streams với consumer groups riêng tùy mức độ bền vững cần thiết.

### 13.4. Lệnh blocking không tự bảo đảm persistence

Khi RPUSH trả thành công, dữ liệu có thể chưa được fsync bền vững hoặc replication đầy đủ. Khi worker nhận job, việc pop cũng là một thay đổi dữ liệu. Nếu primary bị lỗi và failover xảy ra trước khi cập nhật được truyền/lưu theo cấu hình, trạng thái List sau khôi phục có thể không giống trạng thái client đã quan sát.

Các yêu cầu giao dịch quan trọng cần đánh giá RDB/AOF, replication, retry/idempotency và nguồn sự thật bên ngoài, thay vì dựa vào BLPOP như một cam kết bền vững tuyệt đối.

## 14. Thực hành trên Redis local hoặc staging

Chỉ chạy trong môi trường riêng dành cho học tập, sử dụng prefix **lab:**.

### Bài 1 — Kiểm tra FIFO theo hai hướng

Chạy:

~~~bash
redis-cli DEL lab:list:fifo1 lab:list:fifo2

redis-cli RPUSH lab:list:fifo1 A B C
redis-cli BLPOP lab:list:fifo1 1

redis-cli LPUSH lab:list:fifo2 A B C
redis-cli BRPOP lab:list:fifo2 1
~~~

Cả hai lần blocking pop trả phần tử **A** nếu List chưa bị thay đổi bởi tiến trình khác. Giải thích cách thứ tự các phần tử hình thành ở hai phương án.

### Bài 2 — Quan sát block khi List chưa tồn tại

Trên terminal A:

~~~bash
redis-cli DEL lab:list:wait
redis-cli BLPOP lab:list:wait 10
~~~

Trên terminal B, trong khoảng 10 giây:

~~~bash
redis-cli RPUSH lab:list:wait first-job
~~~

Quan sát terminal A trả về tên key và giá trị. Lặp lại nhưng không đẩy phần tử để xem kết quả nil khi timeout.

### Bài 3 — Kiểm tra thứ tự nhiều key

~~~bash
redis-cli DEL lab:list:high lab:list:low
redis-cli RPUSH lab:list:low low-001
redis-cli RPUSH lab:list:high high-001

redis-cli BLPOP lab:list:high lab:list:low 1
redis-cli BLPOP lab:list:high lab:list:low 1
~~~

Dự đoán lần đầu nhận high, lần hai nhận low. Phân tích trường hợp high luôn có backlog và low chờ rất lâu.

### Bài 4 — Quan sát blocked_clients

Trên terminal A chạy:

~~~bash
redis-cli BLPOP lab:list:never 0
~~~

Trên terminal B:

~~~bash
redis-cli INFO clients
redis-cli CLIENT LIST
~~~

Tìm số blocked_clients và thông tin client đang chờ. Nếu muốn dừng qua lệnh quản trị, xác nhận client ID thực tế trước khi gọi **CLIENT UNBLOCK <id> ERROR**; trong CLI thực tế thay <id> bằng số, không gõ nguyên ký hiệu ngoặc.

### Bài 5 — Mô phỏng lỗi worker sau BLPOP

1. Producer đưa job-1 vào List.
2. Worker dùng BLPOP lấy job-1.
3. Giả lập worker chết ngay sau khi nhận mà chưa lưu kết quả.
4. Kiểm tra LLEN: liệu job-1 còn trong List không?
5. Đề xuất thiết kế BLMOVE hoặc Streams để một worker khác có thể nhận lại job.

### Bài 6 — Thiết kế 20 pod Java

Giả sử mỗi pod có 4 consumer blocking và một pool cache riêng. Hãy tính tối thiểu số kết nối blocking về một Redis node (**20 × 4 = 80**), sau đó kể thêm các nguồn connection khác cần tính. Trình bày cách shutdown worker, đặt thời gian chờ lệnh, giám sát backlog và xử lý failover.

### Câu hỏi tự đánh giá

1. Kết hợp hướng push/pop nào tạo FIFO khi dùng BLPOP hoặc BRPOP?
2. Vì sao BLPOP có thể chặn khi key List chưa tồn tại?
3. Khi hết timeout BLPOP trả gì, và điều đó có đồng nghĩa Redis kết nối thất bại không?
4. Vì sao Lettuce connection thread-safe vẫn không nên dùng chung cho BLPOP và GET?
5. Khi có ba List trong BLPOP, Redis chọn List nào nếu tất cả đều có phần tử?
6. Vì sao một job đã được BLPOP có thể mất nếu worker chết trước khi xử lý xong?
7. BLMOVE cải thiện điều gì so với BLPOP, và vẫn còn phải tự xây phần nào?
8. Tại sao CLIENT UNBLOCK không phải cơ chế rollback?
9. Khi nào nên ưu tiên Streams consumer group thay vì List blocking?
10. Trong Redis Cluster, các key của BLPOP nhiều List cần tuân thủ quy tắc gì?
11. Vì sao command timeout của Java cần được xem xét cùng timeout blocking trên Redis?
12. LLEN = 0 có chứng minh không còn công việc đang xử lý không?

**Điểm cần nhớ:** **BLPOP** chờ và lấy phần tử ở đầu trái; **BRPOP** chờ và lấy ở đầu phải. Dùng cặp push/pop nhất quán để bảo đảm thứ tự hàng đợi. Mỗi consumer blocking nên có **connection Redis riêng hoặc pool chuyên dụng**, cùng timeout và cơ chế dừng phù hợp. Với công việc quan trọng, phải bổ sung **xác nhận, phục hồi và idempotency**, hoặc sử dụng Redis Streams thay vì giả định BLPOP tự bảo đảm xử lý thành công.
