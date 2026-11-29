# Pipeline với giao dịch, lệnh chặn và Cluster

## 1. Bài toán: giảm round trip nhưng vẫn giữ đúng ngữ nghĩa Redis

Trong một ứng dụng Java dùng Redis làm cache, bộ đếm, hàng đợi và nơi lưu trạng thái tạm thời, một request đôi khi phải gửi hàng chục hoặc hàng trăm lệnh. Nếu gọi từng lệnh rồi **chờ phản hồi mới gửi lệnh tiếp theo**, độ trễ mạng (*round-trip time*, RTT) có thể lớn hơn đáng kể so với thời gian Redis thực thi mỗi lệnh.

**Pipelining** cho phép client gửi một chuỗi lệnh **mà không phải chờ phản hồi của từng lệnh trước khi gửi lệnh kế tiếp**. Redis vẫn thực thi lệnh theo các quy tắc của giao thức, còn client nhận và đối chiếu những phản hồi tương ứng. Đây là một kỹ thuật tối ưu **trao đổi mạng và thông lượng**, không phải cơ chế giao dịch mới.

Ví dụ ứng dụng cần tăng ba bộ đếm:

~~~text
Không pipeline:
Client -- INCR A --> Redis -- reply --> Client
Client -- INCR B --> Redis -- reply --> Client
Client -- INCR C --> Redis -- reply --> Client

Có pipeline:
Client -- INCR A, INCR B, INCR C --> Redis
Client <-- reply A, reply B, reply C -- Redis
~~~

~~~mermaid
sequenceDiagram
    participant C as Java client
    participant R as Redis
    Note over C,R: Gửi tuần tự, đợi từng phản hồi
    C->>R: INCR A
    R-->>C: 1
    C->>R: INCR B
    R-->>C: 1
    C->>R: INCR C
    R-->>C: 1
    Note over C,R: Pipeline, nhiều lệnh được gửi trước khi đọc đủ phản hồi
    C->>R: INCR A
    C->>R: INCR B
    C->>R: INCR C
    R-->>C: 2
    R-->>C: 2
    R-->>C: 2
~~~

Điểm dễ nhầm là: **pipeline không làm ba lệnh trở thành một thao tác nguyên tử**. Trên Redis primary, lệnh từ client khác vẫn có thể được thực thi giữa những lệnh do một client gửi theo pipeline. Nếu cần giữ bất biến nghiệp vụ xuyên nhiều lệnh, phải dùng **lệnh nguyên tử phù hợp, MULTI/EXEC, WATCH hoặc Lua/Redis Functions** trong phạm vi được hỗ trợ.

Chủ đề của bài là ba tương tác quyết định tính đúng đắn:

1. **Pipeline + giao dịch:** cách gửi MULTI, lệnh được queue và EXEC; vì sao WATCH không thể dùng như một chuỗi lệnh đoán trước.
2. **Pipeline + lệnh chặn:** tại sao BLPOP, XREAD BLOCK, XREADGROUP BLOCK nên chạy trên kết nối riêng và không trộn với batch thông thường.
3. **Pipeline + Redis Cluster:** cách client phân nhóm theo node/slot, xử lý MOVED/ASK, lỗi từng lệnh và kết quả một phần.

Sau bài học, người đọc có thể thiết kế batch an toàn bằng Java Lettuce, tự kiểm tra lỗi/timeout và chọn cách đo hiệu năng trên Redis thực tế.

## 2. Pipelining hoạt động ở tầng giao thức như thế nào?

### 2.1. Client gửi trước, nhận phản hồi sau

Redis sử dụng giao thức yêu cầu–phản hồi RESP. Một lệnh có dạng một mảng các đối số, ví dụ:

~~~text
*2\r\n
$4\r\n
INCR\r\n
$12\r\n
lab:pipe:ctr\r\n
~~~

Chuỗi trên mô tả một request RESP với hai đối số: **INCR** và key **lab:pipe:ctr**. Các ký hiệu **\r\n** biểu thị byte CRLF trong giao thức, không phải ký tự người dùng cần gõ giữa các phần của key.

Client có thể viết liên tiếp nhiều request đã mã hóa vào cùng socket TCP. Redis gửi các response tương ứng. Với các lệnh yêu cầu–phản hồi thông thường trên **một connection**, client phải ghép phản hồi đúng với lệnh đã gửi theo **thứ tự**; một response có thể là kết quả hợp lệ, null hoặc một **error reply**.

**Pipeline không phải “gửi một lệnh lớn”**. Server vẫn nhận nhiều lệnh độc lập. Không có yêu cầu mọi lệnh thuộc một batch sẽ thành công hoặc thất bại cùng nhau.

### 2.2. Mô hình thời gian

Giả sử có \(N\) lệnh nhỏ độc lập, RTT mạng là \(R\), và thời gian xử lý trung bình mỗi lệnh tại server là \(S\).

Nếu client đợi từng phản hồi, một ước lượng đơn giản:

\[
T_{\text{sequential}} \approx N(R+S)
\]

Nếu gom cả \(N\) lệnh trong một batch pipeline đủ nhỏ, ước lượng lý tưởng:

\[
T_{\text{pipeline}} \approx R+NS+T_{\text{encode/decode}}
\]

Đây **không phải công thức cam kết độ trễ**: còn TCP buffering, băng thông, congestion, xử lý client, queue, event loop, dữ liệu trả về và giới hạn bộ nhớ. Lợi ích đáng kể khi **RTT chiếm tỷ lệ lớn**; khi Redis đã bão hòa CPU hoặc các lệnh rất nặng, pipeline không tự tăng khả năng xử lý cốt lõi của server.

Ví dụ minh họa: 100 lệnh nhỏ qua kết nối có RTT khoảng 2 ms có thể phải chờ xấp xỉ 100 lượt mạng nếu gọi tuần tự, nhưng một batch pipeline có thể giảm đáng kể số lần đợi. Không dùng ví dụ này làm dự báo throughput production khi chưa đo.

### 2.3. Tại sao cần giới hạn kích thước batch?

Khi client gửi nhiều lệnh nhanh hơn tốc độ đọc kết quả, phản hồi có thể được giữ trong **output buffer phía Redis** hoặc bộ đệm TCP/client. Một batch quá lớn có thể:

- Tăng bộ nhớ client vì giữ lệnh, future và kết quả chờ xử lý.
- Tăng áp lực bộ nhớ server khi client không đọc phản hồi kịp.
- Làm tăng latency của các request khác trên cùng node.
- Khi xảy ra lỗi, khó xác định những lệnh nào đã chạy, đặc biệt nếu client chỉ nhìn một exception chung.
- Giữ nhiều dữ liệu tại application lâu hơn cần thiết.

Hãy chia thành **batch hữu hạn**, ví dụ bắt đầu đo ở các kích thước 50, 100, 500 lệnh với workload thật, thay vì giả định 10.000 lệnh luôn tối ưu. Đây chỉ là các mốc thử nghiệm, **không phải khuyến nghị cứng** cho mọi hệ thống.

### 2.4. Đọc phản hồi là trách nhiệm bắt buộc

Một pipeline không được “fire-and-forget” tùy tiện nếu ứng dụng cần biết kết quả. Redis có thể trả:

~~~text
INCR counter:a       -> integer 1
SET key value        -> OK
HGET wrong-type-key  -> WRONGTYPE error
INCR counter:b       -> integer 8
~~~

Lỗi ở lệnh thứ ba **không tự hoàn tác** kết quả lệnh thứ nhất, thứ hai hay thứ tư. Một client thư viện thường biểu diễn kết quả qua **Future/Promise**, danh sách response hoặc exception gắn với từng command. Phải kiểm tra **từng phản hồi** khi nghiệp vụ phụ thuộc vào thành công của toàn bộ batch.

## 3. Pipeline, batch, MULTI/EXEC và Lua là bốn khái niệm khác nhau

| Cơ chế | Mục tiêu | Tính nguyên tử | Có thể rẽ nhánh theo kết quả của lệnh trước ngay trong cùng lượt? |
| --- | --- | --- | --- |
| Gọi lệnh tuần tự | Đơn giản, có thể dùng kết quả lệnh trước để quyết định lệnh sau | Từng lệnh | **Có**, nhưng nhiều round trip |
| **Pipeline** | Giảm thời gian đợi mạng | **Không** thêm nguyên tử xuyên lệnh | **Không** nếu chưa nhận phản hồi |
| **MULTI/EXEC** | Thực thi một chuỗi lệnh đã xếp liên tiếp tại Redis | Có phạm vi transaction Redis, **không có rollback runtime tổng quát** | Không: lệnh trong MULTI trả QUEUED trước EXEC |
| **WATCH + MULTI/EXEC** | Đọc–kiểm tra–ghi lạc quan khi key chưa đổi | EXEC abort nếu WATCH bị invalidated | Logic nhánh nằm ở client, thường cần nhiều lượt |
| **Lua/Redis Function** | Kiểm tra điều kiện và cập nhật trong một lượt phía Redis | Một script/function không bị command khác chen giữa; **không tự rollback khi lỗi runtime** | **Có**, ở logic trong Redis |

### 3.1. Pipeline KHÔNG tự khóa dữ liệu

Ví dụ hai client cùng thêm số lượt xem bằng:

~~~text
Pipeline A: GET views; SET views 101
Pipeline B: GET views; SET views 101
~~~

Nếu cả hai đã đọc giá trị cũ là 100, vẫn có nguy cơ **lost update**. Hơn nữa, trong một pipeline thuần, client không thể biết giá trị GET vừa được gửi để tự tính toán lệnh SET tiếp theo trước khi nhận phản hồi. Nếu tự tính sẵn từ snapshot cũ, race condition không biến mất.

Đối với counter, hãy dùng **INCR/INCRBY**. Nếu cần kiểm tra nhiều điều kiện, dùng WATCH/CAS hoặc script phù hợp.

### 3.2. Pipeline không giống xử lý song song ở server

Redis thường tuần tự hóa việc xử lý lệnh trên primary đối với thao tác dữ liệu lõi, dù các thành phần IO, module hoặc cách triển khai có thể có nhiều luồng. Pipeline **chồng lấp truyền mạng với quá trình xử lý**, không có nghĩa Redis sẽ chạy mọi lệnh trong batch trên các CPU khác nhau như một pool task.

Khi cần phân tải thật sự cho nhiều master trong Cluster, phải thiết kế key phân tán theo slot; chỉ bật pipeline trên một key cực nóng không khiến key đó tự chia sang các shard.

### 3.3. Không có “all-or-nothing” cho một pipeline thường

Giả sử batch gồm ba thao tác:

~~~text
SET order:901:status "paid"
INCR orders:paid
LPUSH order:901:events "payment-recorded"
~~~

Nếu lệnh LPUSH lỗi WRONGTYPE, hai lệnh trước vẫn có thể đã thành công. Nếu đây là một invariant nghiệp vụ, cần ranh giới nguyên tử/kiểm tra phù hợp, hoặc state machine và cơ chế sửa chữa. Không gọi một batch pipeline là **transaction** trong tài liệu nghiệp vụ chỉ vì nó được gửi trong một lượt mạng.

## 4. Kết hợp pipeline với MULTI/EXEC

### 4.1. Gửi một transaction mà không chờ giữa các lệnh

Có thể gửi chuỗi giao thức:

~~~text
MULTI
INCR lab:pipe:tx:counter
HSET lab:pipe:tx:record status accepted
EXEC
~~~

Client có thể pipeline **MULTI + các lệnh + EXEC** trên **cùng connection** để giảm số lượt đợi mạng. Redis vẫn thực thi theo ngữ nghĩa:

1. MULTI trả **OK**.
2. Mỗi lệnh bên trong được xếp hàng và trả **QUEUED**.
3. EXEC thực thi chuỗi đã xếp, trả danh sách kết quả thực tế hoặc trạng thái abort.

~~~mermaid
sequenceDiagram
    participant C as Java client
    participant R as Redis
    C->>R: MULTI
    C->>R: INCR counter
    C->>R: HSET record status accepted
    C->>R: EXEC
    R-->>C: OK
    R-->>C: QUEUED
    R-->>C: QUEUED
    R-->>C: [integer, integer]
~~~

**Tính nguyên tử** đến từ **MULTI/EXEC**, **không đến từ pipeline**. Pipeline ở đây chỉ tối ưu cách gửi lệnh.

### 4.2. Lỗi trong MULTI cần đọc cả phản hồi EXEC

Redis phân biệt:

- **Lỗi khi xếp lệnh** (sai cú pháp/đối số): EXEC có thể trả **EXECABORT**, không thực thi danh sách.
- **Lỗi khi thực thi** (như WRONGTYPE): một phần tử trong kết quả EXEC có thể là lỗi, trong khi các lệnh khác đã được thực thi.
- **EXEC abort vì WATCH**: các lệnh đã xếp không được thực thi, phản hồi abort/null theo thư viện.
- **Timeout sau khi gửi EXEC**: client chưa biết transaction có hoàn thành hay không; không được đồng nhất với abort.

Ví dụ:

~~~text
MULTI
INCR lab:pipe:tx:a
LPUSH lab:pipe:tx:string-key x  # Nếu key là String, lỗi runtime
INCR lab:pipe:tx:b
EXEC
~~~

Hai INCR **vẫn có thể thành công** dù LPUSH bị WRONGTYPE. Pipeline không làm thay đổi quy tắc này và không bổ sung rollback.

### 4.3. Không trộn transaction của hai request trên một connection

Trạng thái MULTI/WATCH gắn với **Redis connection**, không gắn với một thread Java hay một HTTP request:

~~~text
Request A: MULTI
Request B: SET other-key 1
Request A: INCR counter
Request A: EXEC
~~~

Nếu request A và B dùng chung một connection đang trong MULTI mà không có cơ chế kiểm soát, lệnh của B có thể bị queue vào **transaction của A**. Đây là lỗi nghiêm trọng dù mỗi request có dùng Future riêng.

**Quy tắc:** dùng connection riêng hoặc cơ chế tuần tự hóa/transaction API của client có isolation đúng cho mỗi transaction. Không bật/tắt buffering toàn connection giữa các worker đang dùng chung connection.

### 4.4. Pipelining không giúp tạo nhánh if trong MULTI

~~~text
MULTI
GET stock           -> QUEUED
IF stock > 0 ...    -> không có kết quả GET để Java quyết định ở đây
DECR stock
EXEC
~~~

Muốn “chỉ trừ kho nếu còn hàng”, lựa chọn thông thường:

- **WATCH + GET + kiểm tra ở client + MULTI/EXEC**, với retry nếu bị xung đột.
- **Lua/Function** kiểm tra và DECRBY ngay trong một thao tác.
- Một lệnh Redis nguyên tử có điều kiện, nếu ngữ nghĩa nghiệp vụ trùng chức năng sẵn có.

Nếu phải trả về kết quả của GET trước khi quyết định có gửi DECR, **đợi phản hồi là cần thiết**; không nên cố ép toàn bộ flow vào một pipeline không có nhánh.

## 5. Pipeline và WATCH: đọc–kiểm tra–ghi cần ranh giới hai pha

### 5.1. WATCH theo dõi key trước EXEC

**WATCH** là cơ chế kiểm soát đồng thời lạc quan (*optimistic concurrency control*). Redis giám sát một hay nhiều key trên **connection của client**. Nếu một key bị thay đổi trước EXEC, transaction WATCH bị **abort**; ứng dụng đọc lại trạng thái và thử lại khi phù hợp.

Ví dụ trừ tồn kho với điều kiện stock ≥ 1:

~~~text
Pha đọc/ra quyết định:
    WATCH stock
    GET stock           -> cần nhận kết quả thực
    nếu stock <= 0:
        UNWATCH
        return OUT_OF_STOCK

Pha ghi có điều kiện:
    MULTI
    DECR stock
    EXEC                -> commit hoặc abort do conflict
~~~

Hai pha này **không thể gộp toàn bộ thành một batch đoán trước mà vẫn giữ đúng kiểm tra ở Java**, bởi GET phải được trả về trước khi ứng dụng quyết định có gửi DECR hay không.

### 5.2. Pipeline có thể dùng trong từng pha

Giả sử ứng dụng WATCH hai key cùng slot rồi đọc ba trường độc lập:

~~~text
WATCH account:{user42}:profile account:{user42}:limits
HMGET account:{user42}:profile status tier
GET account:{user42}:limits
~~~

Ứng dụng có thể gửi **những lệnh đọc độc lập** theo pipeline sau WATCH, nhưng **phải đợi đủ kết quả** rồi mới xác định thay đổi cần xếp trong MULTI.

Nếu đã có quyết định, **MULTI + lệnh cập nhật + EXEC** có thể được gửi theo pipeline một cách hợp lệ trên **cùng connection**. Không có “pipeline tự động hóa” việc đánh giá kết quả giữa hai pha.

~~~mermaid
flowchart TD
    A["WATCH những key liên quan"] --> B["Đọc trạng thái (có thể pipeline đọc)"]
    B --> C["Chờ phản hồi, kiểm tra bất biến"]
    C --> D{"Có được phép ghi?"}
    D -- "Không" --> E["UNWATCH, trả từ chối"]
    D -- "Có" --> F["MULTI + lệnh ghi + EXEC (có thể pipeline)"]
    F --> G{"EXEC abort?"}
    G -- "Có" --> H["Retry giới hạn + backoff"]
    H --> A
    G -- "Không" --> I["Kiểm tra phản hồi từng lệnh"]
~~~

### 5.3. Các lỗi thiết kế liên quan WATCH và pipeline

| Lỗi | Vì sao sai | Cách sửa |
| --- | --- | --- |
| Pipeline WATCH, GET, DECR, EXEC mà không kiểm tra GET | Điều kiện stock có thể không đạt; DECR vẫn chạy | Đợi dữ liệu GET rồi mới quyết định |
| WATCH trên connection A, MULTI/EXEC trên connection B | WATCH chỉ áp dụng cho connection đã WATCH | Giữ cùng connection trong toàn flow |
| Chia connection WATCH cho nhiều HTTP request | WATCH/MULTI của các request can thiệp nhau | Connection chuyên biệt hoặc isolation được client bảo đảm |
| Retry vô hạn khi EXEC abort | Contention cao gây starvation và tăng tải | Retry hữu hạn với jitter/backoff |
| Coi timeout khi EXEC là WATCH abort | EXEC có thể đã commit nhưng reply bị mất | Request ID/idempotency và đối soát |
| Dùng WATCH để theo dõi riêng một field Hash | Redis WATCH theo **key**, không theo field | Tách state phù hợp hoặc Lua CAS theo field/revision |

**Lưu ý TTL:** việc expire hoặc eviction một key WATCH có thể làm EXEC abort. Không tự coi mọi abort là do client khác sửa dữ liệu; sau abort phải kiểm tra trạng thái mới và chính sách khi key đã mất.

### 5.4. Khi Lua phù hợp hơn

Nếu luật chỉ là “đọc stock, so với quantity, trừ nếu đủ”, Lua/Function ngắn thường gọn hơn WATCH và hai round trip:

~~~lua
-- KEYS[1] = stock key; ARGV[1] = quantity nguyên dương
local amount = tonumber(ARGV[1])
local current = tonumber(redis.call('GET', KEYS[1]))
if not current or not amount or amount < 1
        or amount ~= math.floor(amount)
        or current < 0 or current ~= math.floor(current) then
    return redis.error_reply('ERR invalid stock/quantity')
end
if current < amount then
    return 0
end
redis.call('DECRBY', KEYS[1], amount)
return 1
~~~

Script được Redis thực thi thành một đơn vị không bị lệnh từ client khác chen vào. Tuy nhiên, script chạy quá lâu có thể chặn server; lỗi runtime không tự rollback những ghi trước lỗi; và một lần EVAL thành công nhưng **mất phản hồi** vẫn cần cơ chế xử lý retry an toàn.

## 6. Pipeline và lệnh chặn: tránh tự khóa connection của mình

### 6.1. Lệnh chặn có mục tiêu khác pipeline

Những lệnh có thể **đợi dữ liệu mới** gồm:

| Lệnh | Mục đích | Tình huống chặn |
| --- | --- | --- |
| **BLPOP / BRPOP** | Đợi và lấy phần tử từ List | List chưa có phần tử phù hợp |
| **BZPOPMIN / BZPOPMAX** | Đợi phần tử Sorted Set | Không có member phù hợp |
| **XREAD ... BLOCK** | Đợi entry Stream sau một ID | Chưa có entry phù hợp |
| **XREADGROUP ... BLOCK** | Đợi entry mới trong consumer group | Group chưa có entry mới cho yêu cầu đó |

Các lệnh này rất hữu ích cho worker vì không phải liên tục polling Redis. Nhưng mục tiêu của chúng là **treo yêu cầu cho đến khi có dữ liệu hoặc hết thời gian chờ**. Ngược lại, pipeline tối ưu việc gửi/nhận nhiều yêu cầu sẵn sàng chạy.

### 6.2. Nguy cơ head-of-line blocking

Giả sử client gửi các lệnh trên **cùng một connection**, không đợi từng response:

~~~text
BLPOP lab:pipe:queue 0
SET lab:pipe:flag ready
GET lab:pipe:flag
~~~

Nếu queue rỗng, **BLPOP 0** đợi không giới hạn. Redis có thể đặt client vào trạng thái bị block ở lệnh đầu, nên các lệnh tiếp theo trên **chính connection ấy** không thể được xử lý/trả phản hồi như một pipeline bình thường cho đến khi client được đánh thức.

Đặc biệt, nếu application hy vọng lệnh **LPUSH vào cùng queue** ở phía sau một BLPOP trong **cùng connection** sẽ tự đánh thức BLPOP trước đó, thiết kế có thể bị kẹt: lệnh LPUSH đứng sau không chạy khi connection đang bị block. Cần **producer trên connection độc lập** hoặc đổi mô hình luồng công việc.

~~~mermaid
sequenceDiagram
    participant C as Connection A
    participant R as Redis
    participant P as Connection B (producer)
    C->>R: BLPOP queue 0
    Note over C,R: Connection A bị block khi queue rỗng
    C->>R: SET flag ready (gửi tiếp, chưa có phản hồi)
    C->>R: GET flag (gửi tiếp, chưa có phản hồi)
    P->>R: LPUSH queue item-1
    R-->>C: item-1 (BLPOP hoàn tất)
    R-->>C: OK (SET)
    R-->>C: ready (GET)
~~~

Sơ đồ là thứ tự logic để giải thích vấn đề; thư viện client có thể giới hạn những lệnh cho phép gửi lên một connection bị block hoặc xử lý trạng thái kết nối theo cách riêng. **Đừng dựa vào việc thư viện tự cứu một pipeline trộn lẫn blocking và non-blocking.**

### 6.3. Kết nối riêng cho lệnh chặn

Trong Java, cách tổ chức rõ ràng:

~~~text
Pool / connection A: lệnh thông thường, pipeline SET/GET/INCR
Connection B:       BLPOP hoặc XREADGROUP BLOCK cho worker-1
Connection C:       XREADGROUP BLOCK cho worker-2
Producer:           XADD/LPUSH trên connection riêng thích hợp
~~~

Connection B và C chỉ đóng vai trò consumer đợi dữ liệu. Khi được đánh thức, worker xử lý message rồi ACK/ghi kết quả bằng API/kết nối được thiết kế rõ; cần chú ý nếu có transaction hoặc script dùng trạng thái connection.

**Không phải mọi worker bắt buộc mở một socket riêng trên mọi phiên bản thư viện**: một số driver hỗ trợ multiplexing/connection management riêng cho blocking operations. Nhưng nguyên tắc cần bảo đảm là **lệnh chặn không làm kẹt những lệnh không liên quan**, và response/timeout/shutdown được quản lý an toàn.

### 6.4. BLOCK 0 không phải timeout bằng 0 mili giây

Trong những lệnh Redis chặn có tham số timeout:

- **BLPOP key 0**: chờ không giới hạn khi không có phần tử.
- **XREAD BLOCK 0 ...**: chờ vô hạn khi chưa có entry.
- **XREADGROUP BLOCK 2000 ...**: chờ tối đa khoảng 2.000 ms cho entry mới.

Một số lệnh dùng đơn vị **giây** (BLPOP) và các lệnh Streams dùng **mili giây** cho BLOCK. Không tự chuyển tham số 2 thành hai giây cho mọi lệnh.

Đặt **client command timeout** tương thích với thời gian block; ví dụ lệnh BLOCK 5000 ms nhưng client timeout 1000 ms có thể gây exception/reconnect lặp mà không phải Redis hỏng. Đối với chờ vô hạn, cần cơ chế **cancellation, shutdown, liveness check** hoặc timeout được ứng dụng kiểm soát.

### 6.5. Kết quả chờ hết hạn khác lỗi mạng

~~~text
BLPOP queue 1       -> nil khi không có phần tử trong 1 giây
XREAD BLOCK 1500 ... -> nil khi không có entry phù hợp
Connection timeout  -> không chắc yêu cầu được xử lý hay chưa
WRONGTYPE           -> lỗi loại key/đối số, không phải "không có dữ liệu"
~~~

Ứng dụng phải phân biệt **không có dữ liệu (normal idle)** với **driver/network timeout** và **Redis error reply**. Nếu mã xử lý gộp tất cả vào một nhánh “queue rỗng”, những lỗi vận hành thật có thể bị che giấu.

### 6.6. Lệnh chặn nằm trong MULTI/EXEC

**Lệnh chặn khi được thực thi bên trong transaction Redis không chờ vô hạn như khi gọi bình thường.** Ví dụ:

~~~text
MULTI
BLPOP lab:pipe:queue 0
INCR lab:pipe:processed
EXEC
~~~

Nếu List rỗng, BLPOP có thể trả **nil ngay tại EXEC**, không block để chờ producer. Lệnh INCR tiếp theo vẫn được thực thi, nên transaction này **không** đảm bảo “chỉ tăng processed khi thực sự lấy được phần tử”.

Tương tự, **XREAD/XREADGROUP với BLOCK bên trong MULTI/EXEC** không phải cách xây consumer chờ dữ liệu mới mà vẫn giữ một transaction chặn cho đến khi có entry. Muốn điều kiện “có phần tử thì pop và cập nhật thống kê”, dùng Lua/Function hoặc mô hình worker phù hợp; muốn chờ dữ liệu, dùng blocking read ở **ngoài** transaction và xử lý kết quả theo cơ chế idempotency.

**Kết luận phần này:** lệnh chặn cần được thiết kế theo **vòng đời connection và worker**, không được nhét vào pipeline lớn như một lệnh GET thông thường.

## 7. Streams và XREADGROUP: pipeline, pending và ACK phải được tách rõ

### 7.1. Một consumer group chia việc, không tự hoàn thành việc

Khi Redis Streams dùng consumer group, một worker thường:

1. **XREADGROUP GROUP ... STREAMS key >** để nhận entry mới.
2. Chạy handler Java/ghi database.
3. **XACK** sau khi handler đã hoàn thành thành công.

Nếu dùng **BLOCK** trên XREADGROUP, worker có thể đợi entry mới mà không cần gọi lệnh đọc liên tục. Tuy nhiên, entry nhận được được đưa vào **Pending Entries List (PEL)** của group cho đến khi ACK. **Pipeline không thay đổi PEL và không tự bảo đảm exactly-once**.

~~~text
Producer (connection P):
  XADD lab:pipe:events * taskId T1 type indexing
  XADD lab:pipe:events * taskId T2 type indexing

Consumer (connection C, có thể block):
  XREADGROUP GROUP workers consumer-a COUNT 10 BLOCK 2000
      STREAMS lab:pipe:events >
  -> nhận entry ID, payload; những entry mới thành pending

Handler:
  xử lý một entry thành công
  XACK lab:pipe:events workers <entry-id>
~~~

**Đừng ACK toàn batch ngay khi XREADGROUP trả về.** Nếu worker crash trước khi thực thi handler, entry đã ACK sẽ không còn pending để phục hồi theo cơ chế group.

### 7.2. Có thể pipeline XACK không?

Có, khi ứng dụng đã **xác minh riêng từng entry thực sự xử lý thành công**. Ví dụ handler đã commit xong ba entry độc lập:

~~~text
XACK stream group ID-1
XACK stream group ID-2
XACK stream group ID-3
~~~

Client có thể gửi các lệnh XACK theo pipeline để giảm RTT. Nhưng nếu ID-2 chưa được xử lý xong, không được pipeline ACK nó chỉ vì các ID khác đã thành công.

Với cùng một stream và group, **XACK key group ID-1 ID-2 ID-3** đã là một lệnh nhiều ID; trong nhiều trường hợp nó đơn giản hơn pipeline ba lệnh riêng. Khi nhận ACK count, nhớ rằng nó trả **số ID thực sự bị xóa khỏi PEL**, không phải số tác vụ nghiệp vụ đã thành công tại database.

### 7.3. Pipeline xử lý không tạo thứ tự hoàn tất nghiệp vụ

Nếu worker A và B nhận các entry khác nhau, tác vụ T2 có thể hoàn thành trước T1 dù ID của T1 nhỏ hơn. Nếu Java pipeline nhiều lệnh cập nhật state khác nhau dựa trên các entry, thứ tự **gửi lệnh** của một connection không đồng nghĩa có thứ tự commit cho mọi hệ thống ngoài Redis.

Với nghiệp vụ yêu cầu **xử lý tuần tự theo account/order ID**, cân nhắc phân vùng theo khóa nghiệp vụ hoặc dùng kiểm tra phiên bản tại database, không chỉ dựa vào thứ tự entry ID của Stream hay thứ tự future hoàn thành.

### 7.4. Đọc pending khác đọc entry mới

~~~text
XREADGROUP ... STREAMS stream >
    -> nhận entry mới chưa được phân phối trong group.

XREADGROUP ... STREAMS stream 0
    -> đọc lại pending history của chính consumer.
~~~

Đọc pending bằng ID 0 không có cùng hành vi BLOCK như đọc entry mới bằng **>**. Để cứu entry pending của consumer khác, dùng **XCLAIM/XAUTOCLAIM** theo chính sách thời gian idle; Redis không tự chuyển chúng chỉ vì consumer mới dùng pipeline XREADGROUP.

### 7.5. Retry lệnh XADD và việc sinh ID tự động

Một producer gửi **XADD key * ...**, Redis có thể tạo entry rồi response bị mất. Nếu producer retry **XADD với dấu sao**, Redis có thể tạo **entry mới, ID mới**: pipeline hay không pipeline đều không tự giúp khử trùng lặp. Cần một **event ID nghiệp vụ**, consumer idempotent/inbox hoặc mô hình outbox phù hợp.

Không nên suy ra Redis Stream và consumer group bảo đảm “mỗi request gửi một lần, mỗi handler chạy đúng một lần” trong mọi failure.

### 7.6. Tách connection theo mục đích

~~~mermaid
flowchart LR
    P["Producer: pipeline XADD ngắn"] --> S["Redis Stream"]
    S --> C["Consumer: XREADGROUP BLOCK kết nối riêng"]
    C --> H["Handler có idempotency"]
    H --> A["XACK sau commit"]
    A --> S
~~~

Lúc ứng dụng dùng **pipeline XADD** để tăng throughput đầu vào, những connection **XREADGROUP BLOCK** nên được quản lý riêng. Nếu producer và consumer dùng chung một connection bị block, các lệnh XADD sau BLPOP/XREADGROUP có thể bị nghẽn như mục 6.

## 8. Pipeline trong Redis Cluster: nhóm theo node, vẫn phải tôn trọng hash slot

### 8.1. Mỗi key có chủ sở hữu slot

Redis Cluster phân bố key vào **16.384 hash slot**. Một slot có master sở hữu tại mỗi thời điểm, và topology có thể đổi do resharding/failover. Với lệnh một key, client Cluster-aware biết gửi request tới node thích hợp.

Ví dụ:

~~~text
cache:user:1     -> slot s1 -> master A
cache:user:2     -> slot s2 -> master B
cache:user:3     -> slot s3 -> master A hoặc C
~~~

Trong pipeline có nhiều key, **không có một socket chung tới một node** có thể thay thế việc định tuyến đúng cho mọi slot. Client Redis Cluster-aware thường có thể:

1. Xác định key/slot cho từng command.
2. Chọn kết nối tới master phù hợp.
3. Gửi những lệnh dành cho **cùng node** qua pipeline trên kết nối tới node đó.
4. Thu phản hồi từ các node khác nhau và ghép lại với từng request/future.
5. Xử lý chuyển hướng slot hoặc lỗi node theo khả năng/chính sách của client.

~~~mermaid
flowchart TD
    C["Java RedisClusterClient"] --> R["Router theo key/slot"]
    R --> A["Pipeline node A: GET k1, SET k3"]
    R --> B["Pipeline node B: GET k2, INCR k4"]
    R --> D["Pipeline node C: GET k5"]
    A --> F["Gắn response về đúng future"]
    B --> F
    D --> F
~~~

**Lệnh thuộc một pipeline khác node có thể hoàn thành ở những thời điểm khác nhau.** Không có cam kết toàn batch được commit theo một thứ tự nguyên tử chung trên toàn Cluster.

### 8.2. Pipeline nhiều lệnh một key khác lệnh nhiều key

Phân biệt hai trường hợp:

~~~text
Pipeline gồm:
  GET keyA
  GET keyB
  SET keyC value
~~~

Mỗi lệnh ở trên chỉ thao tác **một key**. Client Cluster-aware có thể định tuyến riêng từng lệnh tới những node khác nhau, dù ba key không cùng slot.

Ngược lại:

~~~text
MGET keyA keyB
MULTI; DECR keyA; INCR keyB; EXEC
EVAL script 2 keyA keyB
~~~

Các thao tác **multi-key atomic** này phải thỏa ràng buộc key thuộc **cùng hash slot** khi chạy trong Redis Cluster. Pipelining **không né được CROSSSLOT**, không tạo transaction phân tán trên nhiều master và không tự gộp ngữ nghĩa của hai MGET độc lập thành một snapshot đồng nhất.

Một số client có thể cung cấp API cấp cao tự tách hoặc tổng hợp một số lệnh nhiều key, nhưng phải xác nhận **ngữ nghĩa và giới hạn của chính thư viện**. Không coi tính năng fan-out là bằng chứng Redis server hỗ trợ transaction xuyên slot.

### 8.3. Hash tag khi cần giao dịch nhiều key

Tên key:

~~~text
stock:{shop42}:sku7
reservation:{shop42}:req901
~~~

Hai key có phần trong **{shop42}** giống nhau, nên cùng slot. Điều này hữu ích nếu một Lua script hoặc transaction phải cập nhật cả stock và reservation cho cùng shop.

Nhưng:

~~~text
stock:{shop42}:sku7
stock:{shop43}:sku9
~~~

có thể nằm ở hai slot khác nhau. Không thể gói cả hai vào một transaction atomic nhiều key chỉ bằng cách gửi **MULTI/EXEC** theo pipeline.

**Đánh đổi:** mọi key có cùng hash tag tập trung vào cùng một slot, một master. Nếu gắn tag **{all}** cho toàn bộ hệ thống, bạn có thể làm một master trở thành hot shard và đánh mất phần lớn lợi ích phân tán của Cluster.

### 8.4. MOVED, ASK và thay đổi topology giữa pipeline

Trong lúc resharding/failover:

- **MOVED**: node báo slot đã thuộc một node khác; client cần cập nhật/căn chỉnh topology.
- **ASK**: chuyển hướng tạm thời trong quá trình migration, thường cần gửi **ASKING** trước lệnh đến node đích theo giao thức.
- **TRYAGAIN/CLUSTERDOWN** hoặc lỗi network: có thể cần chờ hoặc kiểm tra trạng thái Cluster.

Với một pipeline đã gửi đến nhiều node, một số lệnh có thể thành công, vài lệnh có thể nhận MOVED/ASK, và một số lệnh có thể bị timeout. **Retry toàn bộ batch vô điều kiện là nguy hiểm**, nhất là nếu có INCR, LPUSH hoặc XADD tạo entry ID tự động.

Client Cluster-aware có thể tự xử lý một số redirect/retry. Nhưng hãy kiểm tra số lần retry tối đa, ứng xử khi redirect trong pipeline, và cách future trả lỗi ở đúng phiên bản client. Không mặc định các thao tác đã ghi ở node cũ sẽ được tự động rollback khi có failover.

### 8.5. Sử dụng RedisClusterClient thay vì RedisClient standalone

Trong Lettuce, **RedisClient** thường phục vụ kết nối tới một Redis instance/endpoint, còn **RedisClusterClient** hỗ trợ topology và routing của Redis Cluster. Một producer pipeline cho nhiều slot cần client có **Cluster-aware routing**:

~~~text
RedisClient               -> Redis instance / standalone
RedisClusterClient        -> Redis Cluster, routing theo slot
~~~

Khi đọc replica (nếu client/config hỗ trợ), cần hiểu rằng replica có thể **trễ so với primary**. Pipelining nhiều GET trên các replica khác nhau không tạo read snapshot nhất quán toàn hệ thống và không bảo đảm đọc được ngay kết quả ghi vừa xảy ra trên primary.

### 8.6. Pipeline cluster cần đo cả phân bố key

Một batch 100 lệnh tới một master và một batch 100 lệnh phân tán trên 8 master có hành vi độ trễ khác nhau:

- Số socket cần gửi/nhận khác nhau.
- Kích thước batch **trên mỗi node** có thể quá nhỏ hoặc quá lớn.
- Thông lượng bị giới hạn bởi node nóng nhất.
- Kết quả được tổng hợp khi một số node chậm hơn các node khác.
- Một lỗi node có thể chỉ ảnh hưởng một phần batch.

Do đó, đo **pipeline size per-node**, phần trăm lệnh đi tới hot slot và tỷ lệ MOVED/ASK, không chỉ tổng số command do Java gửi mỗi giây.

## 9. Kết quả một phần, timeout và idempotency trong pipeline

### 9.1. Ba trạng thái khác nhau của một lệnh ghi

| Trạng thái quan sát | Ý nghĩa | Có thể retry ngay không? |
| --- | --- | --- |
| **Nhận response thành công** | Server đã xử lý lệnh theo ngữ nghĩa của lệnh | Không cần retry, nhưng vẫn xét durability/failover |
| **Nhận Redis error reply** | Server phản hồi lỗi cụ thể; có thể là cú pháp, WRONGTYPE, OOM... | Phải phân loại; retry chỉ nếu có căn cứ |
| **Timeout, mất connection, không có response** | Client không biết chắc lệnh đã thực thi hay chưa | **Không retry ghi không-idempotent một cách mù quáng** |

Với pipeline 10 lệnh, có thể nhận thành công 6 lệnh đầu, lỗi một lệnh và mất kết nối trước khi thấy phần còn lại. Không thể kết luận “cả batch chưa chạy” hoặc “chắc chắn cả 10 lệnh đã chạy”.

### 9.2. Một số lệnh retry an toàn hơn những lệnh khác

| Thao tác | Nếu gửi lại sau timeout | Hướng thiết kế |
| --- | --- | --- |
| **GET key** | Đọc lại; giá trị có thể đã đổi | Thường retry được với chính sách latency |
| **SET key fixed-value** | Ghi lại cùng value; thường idempotent tại key | Xét TTL, version và side effect liên quan |
| **SADD set member** | Không thêm trùng member | Thường phù hợp retry nếu key/TTL/semantics ổn định |
| **INCR counter** | Tăng **lần nữa** | Request ID + transaction/script, hoặc đối soát |
| **LPUSH list item** | Có thể tạo phần tử trùng | Deduplication hoặc event ID |
| **XADD stream * ...** | Có thể tạo ID mới và entry trùng | Outbox/inbox/idempotent consumer |
| **DECR stock** | Có thể giảm stock lần nữa | Lua kiểm tra request ID và bất biến |
| **XACK group id** | Thường lặp trả 0 khi đã ACK | Xét trạng thái PEL và kết quả handler; không ACK trước xử lý |

**Idempotent** ở đây có nghĩa **lặp cùng thao tác không tạo tác động ngoài mong muốn ở phạm vi đã xác định**. Ví dụ SET value có thể vẫn làm thay đổi TTL/notification hoặc đè lên cập nhật mới của worker khác, nên không tự gọi nó an toàn trong mọi bài toán CAS.

### 9.3. Gắn request ID trước khi gửi batch

Đối với mỗi thao tác nghiệp vụ quan trọng, cần ID ổn định. Nếu gửi lại do timeout, ứng dụng có thể:

1. Tra cứu **kết quả/marker của request ID** tại nguồn có thẩm quyền.
2. Nếu đã hoàn thành, trả lại kết quả cũ, không lặp side effect.
3. Nếu chưa hoàn thành hoặc chưa xác định, thực hiện quy trình tiếp tục/đối soát theo hợp đồng.

Nếu marker và thay đổi Redis phải nguyên tử, đặt chúng trong **cùng Lua script hoặc transaction cùng slot**, nhưng vẫn xét lỗi runtime, persistence và failover. Nếu side effect nằm ở database/HTTP service khác, cần idempotency tại hệ thống đó hoặc outbox/inbox.

### 9.4. Một batch không thể coi là một quyết định nghiệp vụ

Ví dụ pipeline ba bước của một đơn hàng:

~~~text
DECR stock
SET reservation confirmed
XADD order-events * type confirmed
~~~

Nếu lệnh thứ ba lỗi hoặc timeout, quyết định “đặt hàng thành công” dựa trên hai phản hồi đầu chưa đủ. Ngược lại, nếu XADD đã chạy nhưng phản hồi thất lạc, gửi lại XADD * có thể sinh event trùng.

Một phương án tốt hơn là **đặt bất biến và marker kết quả trong một đơn vị nguyên tử ở nơi phù hợp**, rồi phát sự kiện qua outbox/consumer có dedupe. Dùng pipeline chủ yếu để tối ưu những bước **đã độc lập hoặc đã được thiết kế xử lý lỗi riêng**.

## 10. Java Lettuce: gửi pipeline và nhận đủ từng Future

### 10.1. Chuẩn bị client trong môi trường standalone

Ví dụ dùng **Lettuce** trên Redis standalone tại **127.0.0.1:6379**, không có TLS/password, phục vụ bài lab. Ứng dụng production cần cấu hình kết nối, xác thực, timeout, retry và phiên bản thư viện phù hợp. Một Redis connection chỉ được dùng cho batch bên dưới, không dùng chung với worker khác.

Với Lettuce, các lời gọi **async** trả về **RedisFuture** mà không chờ kết quả ngay. Client có thể gửi liên tiếp nhiều command; tùy cách flush/batching, chúng có thể trở thành một pipeline trên connection. Để minh họa một **batch được chủ động flush một lần**, ta tạm tắt auto-flush của connection trong phạm vi batch.

### 10.2. Ví dụ đầy đủ: 20 lần INCR trong một pipeline

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisFuture;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.async.RedisAsyncCommands;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.TimeUnit;

public final class LettucePipelineExample {
    private static final String KEY = "lab:pipe:java:counter";

    private LettucePipelineExample() {}

    public static void main(String[] args) throws Exception {
        RedisClient client = RedisClient.create("redis://127.0.0.1:6379");
        try {
            try (StatefulRedisConnection<String, String> connection =
                         client.connect()) {
                // Khởi tạo lab bằng lệnh sync TRƯỚC khi tắt auto-flush.
                connection.sync().set(KEY, "0");
                RedisAsyncCommands<String, String> async = connection.async();
                List<RedisFuture<Long>> results = new ArrayList<>();

                connection.setAutoFlushCommands(false);
                try {
                    for (int i = 0; i < 20; i++) {
                        // Chỉ ghi command vào buffer của connection.
                        results.add(async.incr(KEY));
                    }
                } finally {
                    // Cực kỳ quan trọng: flush trước khi chờ bất kỳ future nào.
                    connection.flushCommands();
                    connection.setAutoFlushCommands(true);
                }

                int ok = 0;
                for (int i = 0; i < results.size(); i++) {
                    // Có thể nhận lỗi/timeout ở TỪNG future.
                    Long value = results.get(i).get(5, TimeUnit.SECONDS);
                    System.out.printf("INCR #%d -> %d%n", i + 1, value);
                    ok++;
                }
                System.out.println("Completed replies: " + ok);
                System.out.println("Final value: " + connection.sync().get(KEY));
                connection.sync().del(KEY); // Chỉ xóa key lab.
            }
        } finally {
            client.shutdown();
        }
    }
}
~~~

Trong một lab cô lập, nếu không có writer khác và không xảy ra lỗi, các phản hồi thường tương ứng giá trị **1 đến 20**, cuối cùng GET trả **20**.

**Chú ý:** đây là demo **cố ý dùng INCR để dễ quan sát thứ tự**. Nếu kết nối mất sau khi gửi batch và trước khi nhận đủ phản hồi, **không chạy lại cả 20 INCR** một cách mù quáng trong nghiệp vụ thật; có thể đã tăng thành công một phần hoặc toàn bộ.

### 10.3. Tại sao tắt auto-flush phải dùng connection riêng?

**setAutoFlushCommands(false)** làm thay đổi cách flush lệnh ở **cấp connection**, không phải chỉ ở một phương thức Java. Nếu cùng connection đang được dùng bởi nhiều request, một request có thể:

- Đưa lệnh của mình vào batch của request khác.
- Chờ future chưa bao giờ được flush.
- Thấy độ trễ tăng bất thường vì một thao tác dài đang giữ connection.
- Trộn vào MULTI/WATCH của request khác nếu có trạng thái transaction.

Vì vậy, chỉ dùng pattern này khi bạn **kiểm soát độc quyền connection trong cả batch**. Với traffic thông thường, sử dụng API batch/pipeline được thư viện quản lý, hoặc async command được client tự flush theo cấu hình nếu đáp ứng throughput; không cần tắt auto-flush mọi lúc.

### 10.4. Không chờ future trước khi flush

Code sai:

~~~java
connection.setAutoFlushCommands(false);
RedisFuture<String> value = connection.async().get("lab:pipe:key");
String result = value.get(); // Có thể đợi mãi vì command chưa flush.
connection.flushCommands();
~~~

Sửa bằng cách **queue đủ command → flush → đợi response**. Trong production, cũng phải có timeout/cancellation để tránh giữ request vô hạn khi Redis không phản hồi.

### 10.5. Tương quan kết quả và lỗi

Trong batch 20 lệnh ở ví dụ:

- Mỗi future gắn với **một lệnh**.
- Một future hoàn tất lỗi không có nghĩa mọi future khác đều thất bại.
- Một future timeout chưa chứng minh lệnh đã/không chạy.
- Đừng chỉ kiểm tra future cuối cùng rồi xem cả batch đã thành công, đặc biệt khi các lệnh có điều kiện hoặc trả status khác nhau.

Trong ứng dụng thật, thay vì danh sách future không có ngữ cảnh, có thể lưu:

~~~text
operationId, key, commandType, RedisFuture, businessRequestId
~~~

Sau khi flush, đánh giá riêng kết quả và đưa lỗi vào telemetry/trạng thái xử lý để retry phù hợp. Không ghi raw payload nhạy cảm vào log.

### 10.6. Batch size và backpressure trong Java

Với một luồng hàng triệu event, không giữ danh sách một triệu RedisFuture trong RAM rồi flush một lần. Dùng vòng lặp batch hữu hạn:

~~~text
for each chunk of 200 events:
    acquire dedicated/pipeline connection
    submit commands for that chunk
    flush
    await/observe each result with timeout
    record failures and resolve uncertain outcomes
    release buffer/connection
~~~

**200** chỉ là điểm bắt đầu để benchmark. Giới hạn đồng thời theo **in-flight futures, RAM, output-buffer, payload size, network và latency p99**. Số event trong batch phải tương xứng với số lượng dữ liệu trả về; 200 GET trả JSON lớn có chi phí khác 200 INCR trả Integer.

## 11. Java và thiết kế connection cho transaction, blocking read, Cluster

### 11.1. Một connection không nên vừa giữ WATCH vừa phục vụ pipeline chung

Ví dụ về sơ đồ kết nối:

~~~text
HTTP read service:
    connection/pool A -> pipeline GET, MGET trong phạm vi cho phép

Business transaction:
    connection B -> WATCH -> GET -> MULTI -> writes -> EXEC
                    giữ độc quyền cho đến khi kết thúc

Queue consumer:
    connection C -> XREADGROUP BLOCK 2000 ... >
                    có cơ chế shutdown/reconnect riêng

Cluster:
    RedisClusterClient -> route lệnh theo slot / connection node
~~~

Nếu request HTTP dùng connection B trong lúc transaction đang mở, nó có thể vô tình ảnh hưởng trạng thái WATCH/MULTI; nếu dùng connection C đang block, nó có thể bị trì hoãn. Tách theo vai trò giúp các latency và lỗi dễ quan sát hơn.

### 11.2. Pseudocode WATCH trong Java

~~~text
for attempts in 1..MAX_ATTEMPTS:
    borrow dedicated connection
    WATCH inventoryKey
    stock = GET inventoryKey
    if stock < requestedQty:
        UNWATCH
        return OUT_OF_STOCK

    MULTI
    DECRBY inventoryKey requestedQty
    result = EXEC
    if result is WATCH_ABORT:
        release connection
        backoff with jitter
        continue
    if result has error:
        return ERROR_OR_RECONCILE
    return RESERVED
return BUSY
~~~

Phần này **không tự chống retry trùng** khi client mất response sau EXEC. Muốn API đặt chỗ an toàn, cần request ID và trạng thái kết quả được ghi nhận nguyên tử với thay đổi inventory hoặc tại một nguồn giao dịch có thẩm quyền.

### 11.3. Blocking read trong Java nên có vòng đời độc lập

Pseudocode consumer:

~~~text
while serviceRunning:
    messages = XREADGROUP GROUP workers consumer-a
                   COUNT 10 BLOCK 2000 STREAMS stream >
    if no messages:
        continue  # Hết thời gian chờ bình thường.
    for message in messages:
        if processIdempotently(message):
            XACK stream workers message.id
        else:
            recordFailureAndLeavePending(message.id)
~~~

Consumer mới hoặc vừa restart cần thêm đường **đọc lại PEL** của chính consumer và **claim** những entry quá idle. Một vòng lặp đọc **>** không tự nhận lại pending cũ.

Hãy dành connection/vùng concurrency thích hợp cho blocking read, đảm bảo client timeout phù hợp BLOCK, và không “tối ưu” bằng cách đặt XREADGROUP BLOCK ở đầu một pipeline gồm nhiều lệnh ghi không liên quan.

### 11.4. Cluster-aware client và in-flight command

Lettuce cung cấp **RedisClusterClient** cho Redis Cluster. Ví dụ cấu hình ý tưởng:

~~~java
import io.lettuce.core.RedisURI;
import io.lettuce.core.cluster.RedisClusterClient;
import io.lettuce.core.cluster.api.StatefulRedisClusterConnection;

public final class ClusterConnectionExample {
    public static void main(String[] args) {
        RedisClusterClient client = RedisClusterClient.create(
                RedisURI.create("redis://127.0.0.1:7000"));
        try (StatefulRedisClusterConnection<String, String> connection =
                     client.connect()) {
            // Demo: async gửi nhiều lệnh một key, client định tuyến theo slot.
            var async = connection.async();
            var f1 = async.get("lab:pipe:cluster:one");
            var f2 = async.get("lab:pipe:cluster:two");
            // Cần await/handle CẢ HAI future và lỗi/redirect theo policy.
            System.out.println(f1.toCompletableFuture().join());
            System.out.println(f2.toCompletableFuture().join());
        } finally {
            client.shutdown();
        }
    }
}
~~~

Ví dụ Java này cần **Redis Cluster lab thật** có seed tại port 7000; nếu chỉ có standalone ở 6379, không chạy đoạn Cluster mà mong thành công. Cách route, topology refresh, retry MOVED/ASK và batching có thể thay đổi theo phiên bản/config Lettuce; không tự suy diễn rằng **setAutoFlushCommands(false)** trên một cluster connection sẽ có cùng chi tiết kết nối vật lý như standalone.

### 11.5. Ngoại lệ từ thư viện không phải một kiểu duy nhất

Một Java Redis client có thể ném:

- **RedisCommandExecutionException** cho lỗi lệnh Redis trả về.
- **RedisCommandTimeoutException** cho command quá hạn.
- Lỗi kết nối/IO cho socket đóng, Redis failover hoặc routing.
- Lỗi validation/serialization trước khi lệnh được gửi.

Không nên viết một **catch (Exception) { retryWholePipeline(); }**. Phân loại lỗi **trước gửi**, **đã có error reply**, và **không chắc kết quả**; kết hợp với ngữ nghĩa idempotency của từng lệnh.

## 12. Thực hành redis-cli: so sánh tuần tự, pipeline, transaction và blocking

**Môi trường:** Redis standalone ở 127.0.0.1:6379, Redis CLI và một terminal hỗ trợ shell POSIX cho ví dụ **printf**. Nếu dùng Windows PowerShell, cú pháp printf/escape bên dưới **không** áp dụng nguyên vẹn; có thể dùng WSL/Git Bash hoặc Java Lettuce ở mục 10. Chỉ thao tác trên key có tiền tố **lab:pipe:** trong môi trường lab của bạn.

### Bước 1 — Tạo bộ đếm ban đầu

~~~bash
redis-cli -p 6379 SET lab:pipe:ctr 0
redis-cli -p 6379 GET lab:pipe:ctr
~~~

Kết quả GET ban đầu là **0**. Đừng dùng một key production để benchmark hoặc thử những lệnh có side effect.

### Bước 2 — Gửi ba INCR tuần tự

~~~bash
redis-cli -p 6379 INCR lab:pipe:ctr
redis-cli -p 6379 INCR lab:pipe:ctr
redis-cli -p 6379 INCR lab:pipe:ctr
redis-cli -p 6379 GET lab:pipe:ctr
~~~

Với không có writer khác, giá trị cuối là **3**. Mỗi lần chạy redis-cli riêng ở đây thực hiện một command thông thường, không phải pipeline. Thời gian khởi tạo process CLI cũng ảnh hưởng đến đo đạc, vì vậy không lấy tổng thời gian của bốn process làm benchmark công bằng so với connection dài hạn trong Java.

### Bước 3 — Dùng redis-cli --pipe với RESP

~~~bash
# Ví dụ cho Bash/Zsh/WSL: printf tạo các byte RESP (CRLF thực).
# Ba lệnh INCR được gửi qua một luồng đầu vào.
printf '*2\r\n$4\r\nINCR\r\n$12\r\nlab:pipe:ctr\r\n*2\r\n$4\r\nINCR\r\n$12\r\nlab:pipe:ctr\r\n*2\r\n$4\r\nINCR\r\n$12\r\nlab:pipe:ctr\r\n' | redis-cli -p 6379 --pipe
redis-cli -p 6379 GET lab:pipe:ctr
~~~

Key **lab:pipe:ctr** dài 12 byte, nên khối dữ liệu RESP khai báo **$12**. Nếu gửi đủ ba lệnh, giá trị cuối là **6**. Chế độ **--pipe** phù hợp chuyển lệnh/protocol hàng loạt; đầu ra của nó chủ yếu báo số transfer/errors và không phải API để lấy từng giá trị INCR phục vụ logic nghiệp vụ.

Hãy thử cố tình khai báo sai số byte của key trong **một môi trường test riêng** để thấy lỗi framing: giao thức RESP là **độ dài byte**, không phải số ký tự Unicode; vì vậy trong mã client thông thường, ưu tiên thư viện đã mã hóa lệnh đúng thay vì tự viết RESP.

### Bước 4 — Pipeline MULTI + lệnh + EXEC

Đặt lại counter rồi gửi một transaction bằng cùng cơ chế RESP:

~~~bash
redis-cli -p 6379 SET lab:pipe:ctr 0
printf '*1\r\n$5\r\nMULTI\r\n*2\r\n$4\r\nINCR\r\n$12\r\nlab:pipe:ctr\r\n*2\r\n$4\r\nINCR\r\n$12\r\nlab:pipe:ctr\r\n*1\r\n$4\r\nEXEC\r\n' | redis-cli -p 6379 --pipe
redis-cli -p 6379 GET lab:pipe:ctr
~~~

Với dữ liệu lab hợp lệ, stock/bộ đếm cuối là **2**. Lúc này hai INCR được nhóm trong **MULTI/EXEC**. Pipeline giúp truyền chuỗi lệnh không phải đợi phản hồi giữa từng bước; transaction cung cấp ranh giới thực thi liên tiếp trên Redis primary.

Để thấy phản hồi từng bước **OK / QUEUED / EXEC**, bạn có thể mở một phiên **redis-cli tương tác** và gõ lần lượt:

~~~text
MULTI
INCR lab:pipe:ctr
INCR lab:pipe:ctr
EXEC
~~~

Ví dụ tương tác này không chứng minh có pipeline; nó nhằm giúp quan sát semantics của transaction. Dùng một connection xuyên suốt, không chạy MULTI và EXEC trong các lần gọi redis-cli tách rời.

### Bước 5 — WATCH phải đọc kết quả rồi mới ra quyết định

Trong terminal A, dùng phiên redis-cli tương tác:

~~~text
WATCH lab:pipe:ctr
GET lab:pipe:ctr
~~~

Trong terminal B:

~~~bash
redis-cli -p 6379 INCR lab:pipe:ctr
~~~

Trở lại terminal A:

~~~text
MULTI
INCR lab:pipe:ctr
EXEC
~~~

Vì key đã thay đổi sau WATCH, EXEC của A sẽ **abort**. Đây không phải một phép thử rằng INCR có thể bị nửa chừng; đó là bằng chứng WATCH có thể phát hiện thay đổi xảy ra giữa hai pha đọc và ghi. Để dùng cho nghiệp vụ, A phải **đọc lại** và kiểm tra điều kiện khi muốn retry.

### Bước 6 — Lệnh chặn cần producer từ connection khác

Terminal A:

~~~bash
# Chờ tối đa 2 giây; 2 ở BLPOP là giây.
redis-cli -p 6379 BLPOP lab:pipe:queue 2
~~~

Nếu không có producer, sau khoảng 2 giây kết quả là nil. Để quan sát thành công, chạy lại BLPOP và trong thời gian nó đang đợi, terminal B gọi:

~~~bash
redis-cli -p 6379 LPUSH lab:pipe:queue task-1
~~~

Lúc này A nhận **tên key và phần tử task-1**, rồi thoát trạng thái chặn. Terminal B dùng connection riêng nên LPUSH có thể chạy ngay cả khi A đang chờ.

Nếu dùng:

~~~text
MULTI
BLPOP lab:pipe:queue 0
INCR lab:pipe:processed
EXEC
~~~

trong một phiên tương tác và queue rỗng, BLPOP khi thực thi trong transaction **không chờ vô hạn**; kết quả BLPOP có thể là nil và INCR vẫn chạy. Vì vậy không dùng pattern này để nói “chỉ tăng processed sau khi đã nhận task”.

### Bước 7 — Một consumer group Streams đơn giản

~~~bash
redis-cli -p 6379 XGROUP CREATE lab:pipe:stream demo 0 MKSTREAM
redis-cli -p 6379 XADD lab:pipe:stream "*" taskId T1 type indexing
redis-cli -p 6379 XREADGROUP GROUP demo worker-a COUNT 1 STREAMS lab:pipe:stream ">"
redis-cli -p 6379 XPENDING lab:pipe:stream demo
~~~

Sau khi đọc, entry thường **pending** trong group demo. Dùng ID **thực tế** từ kết quả XADD/XREADGROUP để ACK:

~~~text
XACK lab:pipe:stream demo <entry-id-thuc-te>
~~~

Nếu dùng **XREADGROUP ... BLOCK 2000 STREAMS lab:pipe:stream >** khi không có entry mới, lệnh có thể chờ tối đa khoảng hai giây. Không dùng BLOCK 0 trong CLI không có cách thoát/điều khiển thích hợp.

### Bước 8 — Redis Cluster không thể được mô phỏng chỉ với một Redis standalone

Trong Redis Cluster test đã triển khai đúng, có thể kiểm tra:

~~~text
Key A: lab:pipe:{team1}:a
Key B: lab:pipe:{team1}:b    -> cùng hash slot với A
Key C: lab:pipe:{team2}:a    -> có thể thuộc slot khác
~~~

Thử một transaction hoặc Lua nhiều key với A và B so với A và C; trường hợp khác slot có thể bị **CROSSSLOT**. Một batch pipeline gồm các **GET một key** tới A và C có thể định tuyến qua nhiều node nếu client Cluster-aware. Không dùng **redis-cli --pipe** kết nối một seed node rồi mặc định nó hỗ trợ fan-out/redirect đầy đủ như RedisClusterClient.

### Bước 9 — Dọn đúng dữ liệu lab

~~~bash
redis-cli -p 6379 DEL lab:pipe:ctr lab:pipe:queue lab:pipe:processed
redis-cli -p 6379 DEL lab:pipe:stream lab:pipe:tx:counter lab:pipe:tx:record
redis-cli -p 6379 DEL lab:pipe:tx:a lab:pipe:tx:b lab:pipe:tx:string-key
redis-cli -p 6379 DEL lab:pipe:java:counter
~~~

Chỉ dọn key thuộc lab và sau khi không còn worker đang sử dụng. Không dùng FLUSHDB/FLUSHALL để kết thúc một bài thực hành.

## 13. Pipeline và client-side caching: hiểu đúng vai trò của invalidation

### 13.1. Hai lớp tối ưu khác nhau

**Pipeline** giúp giảm round trip khi ứng dụng **vẫn gửi lệnh đến Redis**. **Client-side caching** cho phép giữ một số giá trị ngay trong bộ nhớ của ứng dụng Java, có thể **không cần gọi Redis** trong một lần cache hit.

| Khía cạnh | Pipeline | Client-side caching |
| --- | --- | --- |
| Mục tiêu | Giảm số lượt phải đợi mạng cho nhiều lệnh | Giảm số request mạng ở các lần đọc cache hit |
| Dữ liệu ở đâu? | Vẫn ở Redis, kết quả trả về client | Bản sao ở memory client |
| Cần quản lý tính mới của dữ liệu? | Lần gọi vẫn nhận dữ liệu tại thời điểm Redis thực thi | **Có**, phải quản lý TTL/invalidation/stale state |
| Có giúp atomicity nhiều lệnh? | Không | Không |
| Có loại bỏ vấn đề failover? | Không | Không, còn thêm vấn đề cache stale |

### 13.2. CLIENT TRACKING và thông báo invalidation

Khi Redis và client hỗ trợ **client-side caching/tracking**, Redis có thể theo dõi key đã đọc và gửi thông báo **invalidation** khi dữ liệu tương ứng thay đổi. Với RESP3, những thông báo này có thể là **push messages**; với RESP2 có thể cần cơ chế redirect/connection được cấu hình thích hợp theo client và phiên bản.

Nếu ứng dụng vừa pipeline nhiều GET vừa dùng tracking:

- Không tự triển khai parser chỉ giả định mỗi byte nhận từ socket đều là phản hồi cho GET kế tiếp.
- Phải có client/driver hiểu thông điệp invalidation và phân phối về cache đúng key.
- Phải quản lý cache invalidation sau reconnect/topology change và cache miss/stale window.
- Đừng coi pipeline GET là một **snapshot nhất quán** khi dữ liệu đồng thời thay đổi.

Ví dụ logic:

~~~text
Java request 1:
    GET product:42 (cache miss) -> Redis -> lưu kết quả ở local cache

Java request 2:
    local cache hit -> không gọi Redis

Writer:
    HSET product:42 price 199

Redis tracking:
    phát invalidation thích hợp -> Java phải bỏ/cập nhật cache
~~~

Đây là luồng khái niệm, không phải lời bảo đảm invalidation luôn đến ngay trước khi request Java tiếp theo được xử lý. Việc cập nhật liên tục, connection loss hoặc race giữa reply GET và invalidation cần được thư viện caching xử lý theo đúng giao thức.

### 13.3. Cache ở client không thay WATCH hoặc transaction

Không làm:

~~~text
stock = localCache.get(stockKey)
if stock > 0:
    redis.DECREMENT(stockKey)
~~~

và cho rằng local cache sẽ được invalidation đủ nhanh để bảo đảm stock không âm. Đối với **bất biến nghiệp vụ**, phải kiểm tra và ghi tại nguồn có ranh giới atomic phù hợp (lệnh điều kiện, WATCH/CAS, Lua, database có transaction), không đặt quyết định quan trọng trên bản sao local có thể stale.

### 13.4. Cân nhắc cache hit ratio và pipeline chung

Nếu 90% GET đã là local cache hit, batch pipeline GET còn lại có thể nhỏ hơn nhiều. Ngược lại, nếu tần suất thay đổi cao, invalidation liên tục có thể làm tăng cache churn và khiến lợi ích caching thấp.

Hãy đo riêng:

- **Local cache hit ratio** và số request thực sự được gửi đến Redis.
- Latency của những lệnh còn lại sau khi bỏ cache hit.
- Chi phí thông báo invalidation, độ trễ áp dụng và reconnect.
- Số connection dùng cho tracking, blocking worker, pipeline và transaction.

Không tối ưu pipeline size trên tổng request HTTP khi thực tế chỉ một phần nhỏ request chạm Redis.

## 14. Hiệu năng và vận hành: đo đúng, tránh pipeline quá lớn

### 14.1. Một benchmark cần có đối chứng công bằng

Để kiểm tra pipeline có giúp hệ thống của bạn hay không:

1. Chạy **cùng tập lệnh**, cùng payload, cùng tỷ lệ đọc/ghi ở hai chế độ tuần tự và pipelined.
2. Dùng **connection dài hạn** ở cả hai chế độ để tránh chênh lệch thời gian khởi tạo process/socket.
3. Đo **RTT mạng**, throughput (ops/s), thời gian từng batch và latency p50/p95/p99.
4. Thử các **batch size** hữu hạn: 1, 20, 50, 100, 500 là các mốc bắt đầu để khảo sát, không phải cấu hình mặc định cho mọi hệ thống.
5. Theo dõi memory client/server, output buffer, CPU node Redis và số in-flight command.
6. Trong Cluster, đo theo **node** và slot/hot key, không chỉ tổng lệnh từ application.
7. Thử khi Redis nhàn rỗi lẫn khi server/ứng dụng có tải nền gần production.

Nếu phần lớn thời gian nằm ở handler Java, database ngoài, TLS handshake lặp hoặc Redis CPU đã bão hòa, pipeline có thể không cải thiện end-to-end latency tương ứng với mức giảm RTT.

### 14.2. Throughput cao không luôn đồng nghĩa latency tốt

Một worker gom 10.000 GET thành một batch có thể đạt nhiều lệnh/giây hơn nhưng khiến request đầu phải **đợi tích lũy đủ batch**, memory tăng và response cuối chậm. Nếu mục tiêu API interactive p99 thấp, batch nhỏ với flush theo **số lệnh hoặc thời gian tối đa** thường dễ cân bằng hơn.

Ví dụ chính sách minh họa:

~~~text
flush khi đủ 100 command
hoặc flush sau tối đa 3 ms từ khi bắt đầu gom batch
hoặc flush trước khi request đến deadline
~~~

Những ngưỡng 100 và 3 ms phải được kiểm chứng bằng đo thực nghiệm. **Không để request chờ gom batch lâu hơn deadline của chính nó.**

### 14.3. Giám sát output buffer và connection

Các công cụ Redis phổ biến:

~~~bash
redis-cli -p 6379 INFO clients
redis-cli -p 6379 INFO commandstats
redis-cli -p 6379 INFO memory
redis-cli -p 6379 INFO stats
redis-cli -p 6379 SLOWLOG GET 10
redis-cli -p 6379 CLIENT LIST
~~~

Trong dữ liệu **CLIENT LIST** và INFO clients, các trường/tên metric có thể thay đổi theo phiên bản Redis. Tìm tín hiệu về:

- **Số connection** đang hoạt động, kết nối bị block và kết nối ngừng hoạt động.
- **Output buffer** của client tăng bất thường; có thể client không đọc reply đủ nhanh.
- **Input buffer** hoặc queue tăng khi client gửi rất nhanh.
- **Rejected connections**, lỗi timeout và kết nối bị đóng.
- Lệnh cụ thể bị chậm trong **SLOWLOG**, cùng với CPU và memory của Redis.

**SLOWLOG** đo thời gian xử lý lệnh theo ngưỡng trong server, không bao gồm toàn bộ thời gian chờ mạng và client-side queue. Cần kết hợp telemetry **Lettuce futures/flush, network RTT, pool wait** và Redis server.

### 14.4. Tách chỉ số theo loại workload

| Loại workload | Điều cần quan sát |
| --- | --- |
| Pipeline GET/SET nhỏ | Kích thước batch, RTT, bytes/result, p99 |
| Pipeline INCR/XADD | Số request ID, duplicate count, unknown outcomes |
| MULTI/EXEC | EXEC abort, runtime errors, transaction latency |
| WATCH/CAS | Conflict rate, số retry, thời gian giữa WATCH và EXEC |
| Lua/Function | Thời gian chạy script, blocked server, kết quả lỗi |
| BLPOP/XREAD BLOCK | Blocking duration, timeout bình thường, số connection đang block |
| XREADGROUP + XACK | Pending count, consumer lag, oldest pending, duplicate handling |
| Redis Cluster | MOVED/ASK, số node liên quan, hot slot, partial failures |
| Client-side cache | Cache hit ratio, invalidation count, reconnect/stale observations |

Một pipeline có ít lỗi transport nhưng **tỷ lệ command error cao** (WRONGTYPE, OOM, READONLY) vẫn là một pipeline không khỏe. Ngược lại, một worker XREADGROUP BLOCK thường xuyên trả nil vì không có event **không nhất thiết** đang có lỗi vận hành.

### 14.5. Các lỗi và phản ứng phù hợp

| Triệu chứng | Nguyên nhân có thể | Phản ứng |
| --- | --- | --- |
| Pipeline chậm hơn gọi tuần tự | Batch quá nhỏ, payload lớn, CPU bão hòa, client buffer sai | Profile và kiểm tra RTT/throughput |
| Future không hoàn thành | Chưa flush, connection block, socket lỗi | Kiểm tra auto-flush, blocking command và timeout |
| Bị kẹt sau BLPOP 0 | Lệnh block giữ connection, lệnh producer nằm sau trên cùng connection | Dùng connection producer riêng, giới hạn BLOCK |
| XREADGROUP BLOCK trả nil | Hết thời gian chờ, không có entry mới | Xử lý nhánh idle, không báo Redis error mặc định |
| MULTI/EXEC có lỗi một command | WRONGTYPE hoặc lỗi runtime | Xem từng kết quả EXEC; không giả định rollback |
| EXEC trả abort | WATCH key bị thay đổi | Đọc lại, retry bounded |
| Redis trả CROSSSLOT | Transaction/script/multi-key khác slot | Thiết kế key/hash tag hoặc kiến trúc khác |
| MOVED/ASK trong batch | Slot di chuyển hoặc topology stale | Cluster-aware retry theo lệnh và policy |
| Timeout khi ghi | Không rõ lệnh đã chạy chưa | Idempotency/đối soát, không retry mù |
| XADD tạo event trùng | Retry XADD * sau mất reply | Event ID và consumer idempotent |
| Output buffer tăng mạnh | Client gửi nhanh nhưng không đọc kết quả | Giảm batch/in-flight, xử lý response đều đặn |
| Cache local stale | Tracking không áp dụng invalidation hoặc connection mất | Invalidate/rebuild cache, kiểm tra client support |
| Latency chỉ cao ở một node | Hot slot/key hoặc node quá tải | Xem phân bố key và topology |
| Lỗi READONLY | Client gửi ghi đến replica | Chọn đúng primary và theo dõi failover |

### 14.6. Kế hoạch phục hồi khi mất connection giữa pipeline

Ví dụ client gửi 500 lệnh nhưng không có đủ phản hồi:

~~~text
sent:       500
acknowledged-success: 320
acknowledged-error:     3
unknown-outcome:       177
~~~

Các số trên là **một ví dụ trạng thái ứng dụng**, không phải Redis tự cung cấp phân loại này. Client phải đánh dấu kết quả theo từng operation, xử lý 320 lệnh có phản hồi thành công, phân loại ba lỗi rõ ràng và **177 lệnh chưa biết kết quả** theo giao thức idempotency hoặc đối soát. Không được coi 177 lệnh chắc chắn chưa chạy chỉ vì chưa nhận response.

Nếu hệ thống không thể đối soát chính xác những ghi quan trọng, cần thay đổi mô hình ghi ngay từ đầu: batch command có request ID và marker, transactional outbox, hoặc nguồn dữ liệu khác có khả năng commit idempotent.

## 15. Checklist quyết định và câu hỏi tự kiểm tra

### 15.1. Ma trận lựa chọn

| Bài toán | Cách thường phù hợp | Tránh |
| --- | --- | --- |
| 200 GET độc lập trên Redis standalone | **Pipeline/async batch** với size hữu hạn | Đợi 200 RTT nếu không cần |
| 200 INCR không cần gắn vào nghiệp vụ khác | **Pipeline INCR** nếu retry semantics chấp nhận được | Retry toàn bộ batch không-idempotent sau timeout |
| Chuyển hai field liên quan và cần cùng thực thi | **HSET nhiều field** hoặc MULTI/EXEC thích hợp | Gọi hai SET rồi coi pipeline là transaction |
| Trừ stock khi còn đủ | **Lua/Function** hoặc WATCH/CAS | GET rồi DECR trong pipeline |
| Đặt nhiều lệnh transaction và giảm RTT | **Pipeline MULTI + commands + EXEC** | Tự cho rằng pipeline tạo nguyên tử |
| Cần đọc để Java quyết định ghi | **WATCH → read → decide → MULTI/EXEC** | Không chờ GET mà vẫn rẽ nhánh |
| Worker đợi List/Stream | **BLPOP/XREAD BLOCK** ở connection phù hợp | Trộn vào pipeline GET/SET thông thường |
| ACK nhiều entry đã commit | **XACK nhiều ID** hoặc pipeline ACK có kiểm soát | ACK trước khi xử lý |
| Batch nhiều key trên Redis Cluster | **Cluster-aware client** định tuyến từng command | Gửi mọi key tới một node seed |
| Atomic transaction nhiều key trong Cluster | **Cùng hash slot** | Nghĩ pipeline sẽ tự giao dịch xuyên slot |
| Local cache có tracking | **Client hỗ trợ invalidation đúng protocol** | Dùng cache stale để quyết định stock/quyền |

### 15.2. Các ngộ nhận nguy hiểm

| Nhận định sai | Cách hiểu đúng |
| --- | --- |
| “Pipeline nghĩa là tất cả lệnh chạy đồng thời trong Redis.” | Pipeline giảm thời gian chờ giữa các request; server vẫn xử lý lệnh theo ngữ nghĩa của nó. |
| “Cùng một pipeline là atomic.” | Pipeline không bảo đảm atomicity nhiều lệnh. |
| “Pipeline + MULTI nghĩa là mọi lỗi đều rollback.” | MULTI/EXEC không rollback tổng quát khi lỗi runtime. |
| “Có thể WATCH, GET, tính toán, EXEC bằng một batch mù.” | Cần nhận dữ liệu GET để quyết định; WATCH còn cần đúng connection. |
| “BLPOP 0 là không chờ.” | Timeout 0 của BLPOP là chờ vô hạn. |
| “Lệnh BLPOP bên trong MULTI sẽ chờ dữ liệu rồi commit.” | Trong transaction, lệnh chặn không hoạt động như một consumer chờ bình thường. |
| “XREADGROUP trả entry nghĩa là công việc xong.” | Entry còn pending cho đến khi ACK và xử lý cần idempotency. |
| “Pipelining làm XACK tự an toàn nếu handler lỗi.” | XACK sai thời điểm có thể đánh mất khả năng phục hồi. |
| “Mọi lệnh trong Cluster pipeline phải cùng slot.” | Các lệnh **đơn key riêng biệt** có thể định tuyến theo slot khác nhau; **transaction/multi-key** có ràng buộc khác. |
| “RedisClient standalone luôn định tuyến được pipeline Cluster.” | Cần Cluster-aware client và cấu hình topology. |
| “MOVED/ASK có nghĩa mọi lệnh trong batch chưa chạy.” | Có thể có thành công một phần và retry từng lệnh khác nhau. |
| “Timeout = Redis chưa ghi.” | Lệnh có thể đã commit nhưng response mất. |
| “Đọc future cuối cùng đủ chứng minh cả pipeline đúng.” | Cần xét từng future/command. |
| “Tắt auto-flush chỉ ảnh hưởng thread hiện tại.” | Trạng thái flush có thể thuộc **cả connection**. |
| “Client-side cache tự đem lại transactional consistency.” | Local cache vẫn có thể stale; bất biến cần kiểm tra ở nguồn có thẩm quyền. |

### 15.3. Câu hỏi tự kiểm tra

1. Pipeline giảm RTT như thế nào và có làm ba lệnh SET nguyên tử không?
2. Khi nào dùng một lệnh **INCRBY** tốt hơn GET → tính toán trong Java → SET?
3. Nếu lệnh thứ ba trong pipeline năm lệnh trả WRONGTYPE, bốn lệnh còn lại có chắc chắn bị hủy không?
4. Vì sao có thể pipeline MULTI + INCR + HSET + EXEC mà vẫn cần đọc kết quả EXEC theo từng lệnh?
5. Tại sao WATCH và GET cần được tách khỏi pha MULTI/EXEC khi Java phải quyết định dựa trên giá trị GET?
6. WATCH có theo dõi một field Hash riêng hay toàn bộ key?
7. Vì sao pipeline BLPOP queue 0 rồi LPUSH queue item trên cùng connection có nguy cơ bị kẹt?
8. Khác biệt về đơn vị timeout giữa BLPOP và XREAD BLOCK?
9. BLPOP với timeout 0 bên trong MULTI có chờ vô hạn để nhận phần tử không?
10. Sau XREADGROUP, nếu Java handler lỗi, có nên pipeline XACK entry đó để giảm RTT không?
11. Tại sao ACK một entry rồi XTRIM stream là hai vấn đề khác nhau?
12. Redis Cluster có cho pipeline riêng nhiều GET một key tới nhiều slot không? Điều đó khác gì MGET hoặc Lua hai key?
13. Hash tag có tác dụng gì và vì sao không nên dùng cùng một tag cho toàn bộ hệ thống?
14. MOVED/ASK trong một pipeline có chứng minh mọi lệnh đã thất bại không?
15. Vì sao retry toàn bộ pipeline INCR sau network timeout nguy hiểm?
16. Trong Lettuce, vì sao phải flush trước khi chờ RedisFuture khi auto-flush tắt?
17. Vì sao không dùng chung connection đang WATCH/MULTI hoặc đang block cho nhiều HTTP request không kiểm soát?
18. Client-side caching khác pipelining ở điểm gì? Vì sao invalidation không thay thế CAS khi trừ tồn kho?
19. Khi so sánh benchmark, tại sao phải dùng cùng payload, connection dài hạn và đo p95/p99?
20. Bạn sẽ lưu những metadata gì để phục hồi 100 lệnh chưa biết kết quả sau khi mất connection?

### 15.4. Gợi ý trả lời

1. Client gửi nhiều lệnh trước khi chờ phản hồi; không tạo nguyên tử giữa các lệnh.
2. Khi cần tăng counter không có thêm điều kiện khác; INCRBY là lệnh nguyên tử.
3. Không, pipeline không rollback lệnh khác.
4. QUEUED chưa phải kết quả nghiệp vụ; EXEC có thể abort hoặc chứa lỗi runtime từng command.
5. Java chưa thể ra quyết định nếu chưa nhận GET; cả WATCH/EXEC phải ở đúng connection.
6. WATCH giám sát key.
7. Lệnh blocking đầu giữ connection, lệnh phía sau có thể chưa chạy để giải phóng nó.
8. BLPOP dùng giây, Streams BLOCK dùng mili giây.
9. Không; thao tác blocking bên trong MULTI/EXEC không hoạt động như khi gọi độc lập.
10. Không; chỉ ACK sau khi handler hoàn tất đúng hợp đồng.
11. XACK chỉ xóa trạng thái pending của group, XTRIM cắt dữ liệu gốc của stream.
12. Có nếu client Cluster-aware định tuyến riêng; multi-key atomic cần cùng slot.
13. Gom các key cùng slot để transaction/script hợp lệ, nhưng dồn tải một slot.
14. Không; có thể một số lệnh đã chạy hoặc trả thành công.
15. INCR có thể tăng lần nữa; cần request ID và đối soát.
16. Future có thể chờ vô hạn nếu lệnh chưa được gửi khỏi buffer.
17. Trạng thái transaction và blocking gắn với connection, dễ gây xen lệnh và nghẽn.
18. Cache lưu bản sao local, pipeline vẫn gửi lệnh tới Redis; quyết định quan trọng cần dữ liệu nguyên tử.
19. Nếu khác dữ liệu/process setup, kết luận throughput/latency dễ sai lệch.
20. Operation ID, command, key, payload fingerprint, request ID nghiệp vụ, trạng thái response và dữ liệu đối soát.

### 15.5. Bài tập thiết kế

Thiết kế một service Java nhận batch 500 sự kiện cập nhật sản phẩm, trong đó:

- Một số event chỉ cần **SET** một cache key xác định.
- Một số event cần **INCR** bộ đếm, không được tăng trùng khi retry.
- Một consumer đọc Stream bằng **XREADGROUP BLOCK 2000**.
- Một nghiệp vụ phải trừ stock khi còn đủ.
- Các key phân bố trên nhiều master Redis Cluster.
- Ứng dụng có local cache dùng invalidation.

Hãy trình bày **sơ đồ connection**, phân loại lệnh nào được pipeline, lệnh nào phải vào Lua/transaction, cách quản lý XACK và chính sách retry khi 30 future không nhận đủ phản hồi. Định nghĩa metric latency, command error, pending, cache hit ratio và MOVED/ASK để xác nhận hệ thống hoạt động đúng khi tăng tải.

**Kết luận:** **Pipelining là công cụ giảm round trip, không phải giao dịch, khóa hay giải pháp chống xử lý trùng.** Khi đi cùng **MULTI/EXEC**, pipeline chỉ tối ưu cách gửi; với **WATCH**, phải có pha đọc rồi ra quyết định; với **BLPOP/XREAD/XREADGROUP BLOCK**, cần kiểm soát connection để tránh nghẽn; với **Redis Cluster**, client phải route theo slot/node và xử lý lỗi từng lệnh. Trong ứng dụng Java, hiệu năng pipeline chỉ có giá trị khi vẫn duy trì đúng ranh giới nguyên tử, idempotency, backpressure, cơ chế nhận phản hồi và chính sách phục hồi kết quả chưa xác định.
