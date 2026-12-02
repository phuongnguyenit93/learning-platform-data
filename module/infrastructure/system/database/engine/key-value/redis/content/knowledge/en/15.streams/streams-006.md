# XREADGROUP và phân phối thông điệp trong nhóm

## 1. Bài toán: nhiều worker cùng xử lý một luồng sự kiện

Redis Streams lưu một chuỗi các **entry có ID** và tập trường–giá trị (field/value), phù hợp cho log sự kiện, hàng đợi công việc và tích hợp bất đồng bộ giữa những dịch vụ Java. Nếu nhiều worker phải **chia nhau** công việc từ một stream, việc mỗi worker tự gọi **XREAD** từ cùng một vị trí không đủ: mọi worker có thể đọc những entry giống nhau và xử lý trùng.

Redis giải quyết bài toán phối hợp bằng **consumer group** và lệnh **XREADGROUP**. Mỗi consumer group theo dõi tiến độ phân phối thông điệp và những entry đã giao nhưng chưa được xác nhận xử lý. Các consumer trong **cùng một group** chia nhau các entry mới; các group **khác nhau** duy trì tiến độ độc lập và có thể xử lý cùng một entry theo những mục đích khác nhau.

Ví dụ dịch vụ nhận đơn hàng:

~~~text
Stream: orders:events

Entry 1710000000000-0  {orderId: 901, type: created}
Entry 1710000001000-0  {orderId: 902, type: created}
Entry 1710000002000-0  {orderId: 903, type: created}

Group: fulfillment
  Consumer: worker-a
  Consumer: worker-b
  Consumer: worker-c
~~~

Group **fulfillment** cần phân phối những sự kiện cho ba worker để xử lý. Redis không tự chạy Java handler, không tự hoàn thành nghiệp vụ và không tự xác nhận thông điệp: worker phải đọc, thực thi tác vụ và **XACK** khi đã xử lý thành công.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt stream, entry ID, consumer group, consumer và **Pending Entries List (PEL)**.
2. Tạo group với **XGROUP CREATE**, chọn điểm bắt đầu **0** hay **$** và gọi đúng cú pháp **XREADGROUP**.
3. Giải thích cách **>** lấy entry mới và ID như **0** đọc lại những entry đang pending của chính consumer.
4. Phân phối công việc giữa nhiều consumer, hiểu **COUNT**, **BLOCK**, **NOACK** và sự khác nhau giữa các group.
5. Dùng **XACK**, **XPENDING**, **XAUTOCLAIM/XCLAIM** để xác nhận và phục hồi công việc khi worker chết.
6. Thiết kế handler **idempotent**, xử lý trùng/lỗi/timeout, giám sát backlog và sử dụng Java Lettuce.

## 2. Mô hình Consumer Group trong Redis Streams

### 2.1. Những đối tượng cần phân biệt

| Đối tượng | Vai trò | Ví dụ |
| --- | --- | --- |
| **Stream** | Redis key lưu các entry theo ID | **orders:events** |
| **Entry** | Bản ghi gồm ID và các cặp field/value | **1710000001000-0**, **orderId=902** |
| **Consumer group** | Trạng thái phân phối/tiến độ độc lập trên một stream | **fulfillment** |
| **Consumer** | Tên worker logic thuộc group; được tạo/ghi nhận khi hoạt động | **worker-a** |
| **Last-delivered ID** | Mốc group đã phân phối đến đâu | Được Redis theo dõi trong metadata của group |
| **PEL của group** | Những entry đã giao nhưng chưa được ACK | Gồm các entry pending của những consumer trong group |
| **PEL theo consumer** | Những pending entry hiện được gán cho consumer đó | Ví dụ 2 entry đang chờ worker-a |

Một stream có thể có **nhiều group**, và mỗi group có nhiều consumer. Mỗi group có tiến độ và PEL riêng. Một entry có thể đã được ACK trong group A nhưng vẫn pending trong group B.

~~~mermaid
flowchart TD
    P["Producer: XADD orders:events"] --> S["Redis Stream: orders:events"]
    S --> G1["Group: fulfillment"]
    S --> G2["Group: analytics"]
    G1 --> A["Consumer worker-a"]
    G1 --> B["Consumer worker-b"]
    G2 --> C["Consumer metrics-1"]
    A --> PA["XACK sau khi xử lý"]
    B --> PB["XACK sau khi xử lý"]
    C --> PC["XACK độc lập"]
~~~

**Lưu ý về sơ đồ:** Redis không chủ động đẩy entry như một bộ điều phối job chạy ở server. Các consumer **gửi XREADGROUP**; Redis trả entry phù hợp khi có dữ liệu. Group A và B được tổ chức logic trên cùng stream, không phải hai bản sao stream.

### 2.2. PEL có nghĩa gì?

Khi một consumer gọi **XREADGROUP** để nhận entry **mới** trong chế độ ghi nhận mặc định, Redis:

1. Chọn những entry thích hợp theo tiến độ group.
2. Gán chúng cho consumer gọi lệnh.
3. Ghi nhận entry vào **Pending Entries List** của group và consumer.
4. Trả ID và field/value cho ứng dụng.

Sau khi Java handler xử lý thành công, client gọi **XACK** để xóa trạng thái pending của entry trong group đó. **XACK không xóa bản ghi gốc trong stream**. Những entry đã ACK vẫn có thể tồn tại để group khác đọc hoặc để hệ thống lưu lịch sử, cho đến khi được trim/xóa theo chính sách riêng.

Nếu consumer chết trước khi ACK, entry vẫn pending; Redis không tự biết liệu nghiệp vụ đã thành công hay chưa. Một consumer khác có thể **claim** entry đó sau thời gian chờ phù hợp và xử lý lại.

### 2.3. Consumer group không bảo đảm exactly-once

Trong một group, một entry mới thường được phân phối tới **một consumer tại một thời điểm** khi các consumer cùng đọc tiến độ mới. Đây là cách chia công việc, nhưng **không phải cam kết rằng side effect của ứng dụng chỉ diễn ra một lần trong mọi sự cố**.

Ví dụ:

~~~text
Worker A XREADGROUP nhận entry E
Worker A ghi dữ liệu vào database thành công
Worker A crash trước khi gửi XACK
Redis vẫn thấy E pending
Worker B claim E và xử lý lại
=> Side effect có thể chạy hai lần nếu thiếu idempotency
~~~

Mô hình phù hợp để thiết kế là **at-least-once khi ứng dụng có cơ chế phục hồi/retry phù hợp**: entry có thể được xử lý lặp sau lỗi. Redis không tự bảo đảm mọi entry sẽ được hoàn tất nếu worker ngừng hoạt động mà không có quy trình giám sát/claim, và không cung cấp transaction nguyên tử giữa Redis ACK với database hoặc API ngoài Redis.

## 3. Chuẩn bị stream và tạo consumer group

### 3.1. Thêm entry bằng XADD

Cú pháp cơ bản:

~~~text
XADD key * field value [field value ...]
~~~

Ví dụ trên Redis lab ở cổng 6379 (dấu sao được đặt trong dấu nháy để shell không tự mở rộng):

~~~bash
redis-cli -p 6379 XADD lab:stream:orders "*" orderId 901 type created
redis-cli -p 6379 XADD lab:stream:orders "*" orderId 902 type created
redis-cli -p 6379 XRANGE lab:stream:orders - +
~~~

Redis sinh một **entry ID** theo định dạng **milliseconds-sequence**, ví dụ 1790000000000-0. ID thực tế phụ thuộc thời điểm server xử lý lệnh, nên không hardcode ID ví dụ khi chạy lab. Entry chứa các cặp field/value ở dạng dữ liệu; Redis không tự xác thực schema đơn hàng hoặc đảm bảo field orderId luôn có mặt.

### 3.2. Tạo group với XGROUP CREATE

Cú pháp:

~~~text
XGROUP CREATE key groupname id [MKSTREAM] [ENTRIESREAD entries-read]
~~~

Hai điểm bắt đầu quan trọng:

| ID khi CREATE | Ý nghĩa |
| --- | --- |
| **0** hoặc **0-0** | Cho phép group bắt đầu đọc từ những entry đã có trong stream |
| **$** | Đặt mốc tại entry mới nhất đang tồn tại; group chủ yếu đọc những entry được thêm **sau** lúc tạo |

Thử tạo group phục vụ cả backlog:

~~~bash
redis-cli -p 6379 XGROUP CREATE lab:stream:orders fulfillment 0
~~~

Nếu muốn tạo group và tạo stream rỗng khi key chưa tồn tại:

~~~bash
redis-cli -p 6379 XGROUP CREATE lab:stream:new-orders fulfillment 0 MKSTREAM
~~~

**MKSTREAM** cho phép tạo một stream rỗng nếu key chưa tồn tại. Nếu tạo group trên key chưa có mà không dùng MKSTREAM, Redis có thể báo lỗi key không tồn tại.

Lệnh CREATE trên một group đã tồn tại trả lỗi **BUSYGROUP**. Không nên phá group và tạo lại trong production chỉ để loại bỏ lỗi đó: xóa group có thể phá hủy tiến độ/PEL và làm thay đổi cơ chế xử lý backlog. Trong quy trình khởi tạo idempotent, ứng dụng hoặc công cụ triển khai phải phân biệt **group đã tồn tại đúng cấu hình** với lỗi thực sự.

### 3.3. Chọn 0 hay $ theo mục tiêu triển khai

Giả sử stream đã có 1.000 entry trước khi tạo group:

- **CREATE group 0**: group có thể nhận những entry đã có (phục vụ xử lý backlog/hồi cứu).
- **CREATE group $**: những entry đã có trước đó không tự xuất hiện trong luồng entry **mới** của group; chỉ các entry mới thêm về sau được phân phối theo mốc này.

Nếu ứng dụng khởi tạo group bằng **$** rồi kỳ vọng xử lý lại toàn bộ lịch sử, nó có thể “bỏ qua” backlog mà không thấy lỗi. Ngược lại, CREATE 0 trên stream lịch sử rất lớn có thể tạo khối lượng công việc ban đầu lớn.

**Chọn mốc một lần khi tạo group**, không chọn lại theo mỗi lần worker restart. Tiến độ group là trạng thái được Redis lưu; consumer sau khi reconnect cần tiếp tục đúng quy trình đọc mới và khôi phục pending chứ không tự khởi tạo/reset group.

## 4. Cú pháp XREADGROUP và ý nghĩa từng tham số

### 4.1. Cú pháp chuẩn

~~~text
XREADGROUP GROUP group consumer
           [COUNT count]
           [BLOCK milliseconds]
           [NOACK]
           STREAMS key [key ...] id [id ...]
~~~

Ví dụ một stream:

~~~bash
redis-cli -p 6379 XREADGROUP GROUP fulfillment worker-a COUNT 10 STREAMS lab:stream:orders ">"
~~~

| Thành phần | Ý nghĩa | Cần lưu ý |
| --- | --- | --- |
| **GROUP fulfillment worker-a** | Đọc với group fulfillment và danh tính consumer worker-a | Group phải tồn tại trên stream |
| **COUNT 10** | Giới hạn số entry yêu cầu trong lần đọc | Không bảo đảm đủ 10 entry; có thể ít hơn |
| **BLOCK 2000** | Chờ entry mới tối đa 2.000 mili giây | Dùng để giảm polling; 0 nghĩa là chờ không giới hạn |
| **NOACK** | Không ghi nhận thông điệp mới vào PEL để chờ XACK | Có nguy cơ mất khả năng phục hồi sau crash |
| **STREAMS** | Ngăn cách tùy chọn với danh sách stream và ID | Nếu nhiều stream: liệt kê **toàn bộ key trước**, rồi số ID tương ứng |
| **>** | Chỉ lấy entry **chưa từng được phân phối cho bất kỳ consumer nào trong group** | Dùng trong vòng lặp nhận công việc mới |
| **0**, **0-0**, hoặc ID cụ thể | Đọc các entry **đang pending thuộc chính consumer gọi lệnh**, với ID lớn hơn ID được chỉ định | Dùng khi muốn xem lại pending history, không phải luồng entry mới |

Với nhiều stream:

~~~text
XREADGROUP GROUP fulfillment worker-a COUNT 20
           STREAMS orders:domestic orders:international > >
~~~

Có hai tên stream và hai chỉ định ID **>** tương ứng. Trong Redis Cluster, các key của một lệnh nhiều stream phải đáp ứng ràng buộc **cùng hash slot**.

### 4.2. Kết quả một lần XREADGROUP trông thế nào?

Một lần đọc thành công trả về dữ liệu có cấu trúc: tên stream, các entry ID và cặp field/value. Dạng hiển thị CLI có thể khác giữa RESP2/RESP3 hoặc chế độ raw:

~~~text
stream: lab:stream:orders
  entry ID: 1790000000000-0
    orderId = 901
    type    = created
  entry ID: 1790000000500-0
    orderId = 902
    type    = created
~~~

Khi không có entry phù hợp và không dùng BLOCK, lệnh có thể trả giá trị null/nil theo ngữ nghĩa client. Nếu dùng **BLOCK 2000** mà hết thời hạn chờ, phản hồi cũng có thể là null; đó là kết quả bình thường, **không đồng nghĩa Redis gặp lỗi**. Lỗi NOAUTH, NOGROUP, WRONGTYPE hoặc timeout do driver/network phải được phân loại riêng.

### 4.3. > khác 0 như thế nào?

Hai chế độ rất khác nhau:

~~~text
XREADGROUP GROUP fulfillment worker-a STREAMS lab:stream:orders >
    -> Nhận entry MỚI chưa giao cho group.

XREADGROUP GROUP fulfillment worker-a STREAMS lab:stream:orders 0
    -> Đọc lại những entry đang PENDING do worker-a sở hữu.
~~~

**ID 0 không có nghĩa “đọc toàn bộ stream từ đầu” trong XREADGROUP**. Đối với chế độ đọc pending, nó chỉ truy cập lịch sử **pending của consumer hiện tại**; những entry đang thuộc worker-b không tự chuyển sang worker-a. Muốn nhận lại pending của consumer khác, dùng cơ chế claim.

Với một ID cụ thể thay cho 0, client có thể duyệt những pending entry có ID lớn hơn mốc được cung cấp. Đọc pending có thể ảnh hưởng metadata như số lần giao lại; vì vậy không nên dùng cách này như một công cụ quan sát vô hại khi đã có **XPENDING** phù hợp.

Khi đọc **pending history** (ID khác >), tùy chọn **BLOCK** không vận hành như cách chờ entry mới và các tùy chọn có thể bị bỏ qua theo quy tắc của Redis. Hãy tách rõ vòng lặp khôi phục pending và vòng lặp nhận entry mới.

### 4.4. COUNT và BLOCK không phải cơ chế cân bằng tải hoàn chỉnh

**COUNT** kiểm soát số entry tối đa trả về trong một lần gọi, không xác lập “mỗi worker chắc chắn nhận đúng 10 entry”. Consumer có thể nhận ít hơn khi nguồn ít dữ liệu, và một consumer nhanh có thể gọi XREADGROUP thường xuyên hơn, nhận nhiều việc hơn.

**BLOCK milliseconds** giúp consumer chờ khi chưa có entry mới, tránh liên tục truy vấn gây tốn CPU. Ví dụ:

~~~bash
redis-cli -p 6379 XREADGROUP GROUP fulfillment worker-a COUNT 5 BLOCK 2000 STREAMS lab:stream:orders ">"
~~~

Nếu có entry, Redis có thể trả sớm; nếu không, chờ tối đa khoảng hai giây. **BLOCK 0** có nghĩa chờ vô thời hạn trong giao thức, chỉ nên dùng khi driver và ứng dụng có cơ chế quản lý kết nối, shutdown, cancellation và timeout phù hợp.

**NOACK** khiến Redis không tạo pending entry cần ACK cho các thông điệp mới đọc. Đây là đánh đổi hiệu năng/metadata với khả năng phục hồi: nếu worker nhận message rồi crash, group không có entry pending để consumer khác claim theo cách thông thường. Không mặc định bật NOACK cho công việc cần bảo đảm xử lý.

## 5. Redis phân phối entry giữa các consumer như thế nào?

### 5.1. Cùng group: chia việc, không phát cho mọi consumer

Giả sử đã tạo group **fulfillment** từ đầu stream và có bốn sự kiện mới:

~~~text
orders:events
  E1: order-901
  E2: order-902
  E3: order-903
  E4: order-904

Group fulfillment:
  worker-a gọi COUNT 2, ID >
  worker-b gọi COUNT 2, ID >
~~~

Nếu worker-a nhận E1 và E2 trước, lần gọi của worker-b có thể nhận E3 và E4. **Không có quy tắc round-robin cố định** bảo đảm E1 luôn thuộc a, E2 luôn thuộc b; kết quả tùy thời điểm các consumer gọi lệnh, trạng thái group, số entry sẵn có và các điều kiện BLOCK/COUNT.

~~~mermaid
sequenceDiagram
    participant P as Producer
    participant R as Redis Stream + group
    participant A as worker-a
    participant B as worker-b
    P->>R: XADD E1, E2, E3, E4
    A->>R: XREADGROUP ... COUNT 2 ... >
    R-->>A: E1, E2 (pending của a)
    B->>R: XREADGROUP ... COUNT 2 ... >
    R-->>B: E3, E4 (pending của b)
    A->>R: XACK E1, E2
    B->>R: XACK E3, E4
~~~

Mỗi entry được giao mới một lần trong **tiến độ group**, sau đó có thể được giao lại thông qua đọc pending hoặc claim khi cần phục hồi. Cùng một **consumer name** có thể được dùng lại sau restart để truy cập pending của chính consumer đó; không nên cho nhiều tiến trình độc lập sử dụng trùng tên consumer nếu bạn cần theo dõi ownership rõ ràng.

### 5.2. Khác group: tiến độ độc lập

Giả sử tạo hai group trên cùng stream:

~~~text
Stream orders:events
  Group fulfillment -> xử lý đóng gói, giao hàng
  Group analytics   -> tổng hợp số đơn hàng
~~~

Một entry **order-901** có thể được đọc một lần bởi consumer thuộc fulfillment và một lần bởi consumer thuộc analytics. XACK trong fulfillment **không ACK thay** cho analytics. Mỗi group có PEL và last-delivered ID riêng.

Mô hình này phù hợp khi hai chức năng cần nhận cùng luồng sự kiện, trong khi mỗi chức năng có nhiều worker để chia tải nội bộ. Đừng nhầm **hai group** với **hai consumer cùng group**:

| Mục đích | Tổ chức |
| --- | --- |
| Nhiều worker chia nhau xử lý một loại tác vụ | **Một group**, nhiều consumer |
| Hai hệ thống nghiệp vụ đều cần thấy các sự kiện | **Hai group độc lập** |
| Consumer mới tiếp tục công việc của worker vừa restart | Dùng lại **consumer name** và xử lý pending |
| Worker khác tiếp quản thông điệp của consumer hỏng | **XCLAIM / XAUTOCLAIM** theo chính sách |

### 5.3. Việc hoàn thành có thể không giữ thứ tự entry ID

Entry trong một stream có ID được sắp thứ tự, nhưng các worker xử lý song song có thể hoàn thành ngược thứ tự:

~~~text
E1: order-901 -> worker-a, mất 5 giây
E2: order-902 -> worker-b, mất 1 giây

XACK E2 diễn ra trước XACK E1.
~~~

Đây không phải lỗi Redis. Nếu nghiệp vụ yêu cầu **các sự kiện của cùng một order phải được xử lý đúng thứ tự**, chỉ việc dùng một consumer group với nhiều consumer không đủ. Cần thiết kế phân vùng/định tuyến theo khóa nghiệp vụ (ví dụ order ID), một luồng xử lý tuần tự cho từng partition hoặc giao thức kiểm soát version/expected state trong database.

Số entry mỗi consumer nhận không đồng nghĩa số entry đã hoàn thành. Một consumer nhanh có thể nhận thêm nhiều entry, còn consumer chậm giữ nhiều pending; cân bằng tải hiệu quả cần quan sát cả **pending count, thời gian xử lý và lỗi**, không chỉ số lần XREADGROUP.

## 6. XACK, PEL và các lệnh quan sát tiến độ

### 6.1. ACK sau khi xử lý thành công

Cú pháp:

~~~text
XACK key group ID [ID ...]
~~~

Ví dụ sau khi worker xử lý các entry:

~~~bash
# Thay bằng ID thực tế mà XREADGROUP trả về.
redis-cli -p 6379 XACK lab:stream:orders fulfillment 1790000000000-0
~~~

**XACK** trả **số ID đã thực sự được xác nhận/xóa khỏi PEL của group**. Nếu ID đó đã được ACK từ trước, không pending trong group, hoặc không tồn tại trong PEL thì kết quả có thể là 0.

XACK có ba đặc điểm quan trọng:

- **Chỉ tác động đến PEL của group đã chỉ định.** Một group khác vẫn có tiến độ và trạng thái riêng.
- **Không xóa entry gốc khỏi stream.** XACK và XDEL/XTRIM giải quyết những mục tiêu khác nhau.
- **Không biết side effect thực tế đã hoàn thành hay chưa.** Chính ứng dụng quyết định thời điểm ACK dựa trên nghiệp vụ.

Thông thường worker chỉ ACK **sau khi** ghi database hoặc hoàn thành tác vụ cần thiết. Nếu ACK trước rồi crash, hệ thống có thể đánh mất cơ hội tự động phục hồi công việc chưa hoàn tất. Nếu xử lý xong rồi crash trước ACK, một lần retry có thể xử lý lại cùng entry; phải chuẩn bị cơ chế idempotency.

### 6.2. XPENDING: group đang còn những entry nào?

Các lệnh quan sát:

~~~bash
redis-cli -p 6379 XPENDING lab:stream:orders fulfillment
redis-cli -p 6379 XPENDING lab:stream:orders fulfillment - + 10
~~~

**XPENDING key group** dạng tổng quan thường cho biết tổng số pending, ID nhỏ nhất/lớn nhất và thống kê theo consumer. Dạng chi tiết có khoảng ID và số lượng:

~~~text
XPENDING key group start end count [consumer]
~~~

Ví dụ:

~~~bash
redis-cli -p 6379 XPENDING lab:stream:orders fulfillment - + 10 worker-a
~~~

Ở dạng chi tiết, mỗi pending entry có thông tin như **entry ID, consumer đang sở hữu, thời gian idle tính bằng mili giây và số lần giao**. Các thông tin này phục vụ điều tra và quyết định claim, nhưng **không thay thế việc biết handler đã commit dữ liệu vào hệ thống bên ngoài**.

### 6.3. XINFO: nhìn trạng thái group và consumer

~~~bash
redis-cli -p 6379 XINFO STREAM lab:stream:orders
redis-cli -p 6379 XINFO GROUPS lab:stream:orders
redis-cli -p 6379 XINFO CONSUMERS lab:stream:orders fulfillment
~~~

Các chỉ số đáng quan tâm:

| Chỉ số | Câu hỏi trả lời được |
| --- | --- |
| **length** của stream | Có bao nhiêu entry hiện còn lưu trong stream? |
| **last-generated-id** | Producer gần đây tạo entry đến ID nào? |
| **last-delivered-id** của group | Nhóm đã phân phối entry mới đến mốc nào? |
| **pending** của group | Có bao nhiêu entry đã giao nhưng chưa XACK? |
| **pending** theo consumer | Consumer nào đang giữ nhiều công việc chưa ACK? |
| **idle/inactive** của consumer (tùy phiên bản) | Consumer bao lâu không hoạt động hay không có giao tiếp hữu ích? |
| **lag** của group (nếu có/đo được) | Ước lượng số entry chưa được giao mới cho group? |

**Lag khác pending.** Một group có thể có lag bằng 0 (đã phân phối hết entry mới) nhưng pending rất lớn vì worker không ACK. Ngược lại, pending bằng 0 nhưng lag cao nghĩa là có rất nhiều entry vẫn chưa được phân phối. Một số trạng thái/phiên bản Redis có thể trả **lag không xác định**; không mặc định mọi lần đọc XINFO đều cho số lag chính xác.

### 6.4. PEL không phải hàng đợi riêng có payload đầy đủ

PEL lưu **metadata về delivery và ownership**, tham chiếu tới ID của entry trong stream. Payload được giữ trong **stream gốc**. Nếu entry bị xóa/trim trong khi vẫn pending, group có thể còn metadata pending nhưng **payload đã mất**; một lần đọc lịch sử pending có thể thấy entry không còn dữ liệu.

Vì vậy, không được dựa vào XACK để tự động giải phóng bộ nhớ stream, cũng không trim stream tùy ý chỉ vì một consumer đã ACK. Retention phải xét **mọi group còn cần dữ liệu**, thời gian xử lý chậm nhất và chính sách khôi phục.

## 7. Worker hỏng: đọc pending và chuyển quyền xử lý

### 7.1. Vì sao một entry có thể bị kẹt pending?

Một số tình huống:

1. Worker crash ngay sau khi XREADGROUP nhận entry.
2. Worker đã hoàn thành nghiệp vụ nhưng mất kết nối trước XACK.
3. Handler treo vì API/database ngoài Redis không trả lời.
4. Worker bị kill khi deploy; chưa kịp xử lý hết batch COUNT.
5. Consumer mới chỉ đọc **>**, còn các entry của lần chạy trước vẫn nằm trong PEL.

Khi đó Redis **không tự chọn một consumer khác và chuyển tất cả pending ngay lập tức**. Cần một quy trình khôi phục được viết rõ, thường gồm:

- Consumer vừa restart **đọc pending của chính mình** trước khi nhận entry mới.
- Một worker bảo trì hoặc worker khỏe **claim** những entry thuộc consumer khác đã idle đủ lâu.
- Handler xử lý lại với **idempotency** và XACK khi hoàn tất.

### 7.2. Đọc lại pending của chính consumer

Consumer **worker-a** có thể gọi:

~~~bash
redis-cli -p 6379 XREADGROUP GROUP fulfillment worker-a COUNT 10 STREAMS lab:stream:orders 0
~~~

Lệnh này cố đọc những pending entry đang thuộc **worker-a**, với ID lớn hơn 0. Nó không chuyển ownership từ worker-b. Ở chế độ pending history, Redis có thể tăng số lần delivery lại, vì vậy nên phân biệt hoạt động phục hồi này với thao tác đọc mới bằng **>**.

Khi đã xử lý/ACK những pending cũ, worker có thể chuyển sang vòng lặp lấy entry mới:

~~~bash
redis-cli -p 6379 XREADGROUP GROUP fulfillment worker-a COUNT 10 BLOCK 2000 STREAMS lab:stream:orders ">"
~~~

**Không chỉ dùng > sau khi restart** nếu bạn muốn xử lý lại pending còn sót của cùng consumer. Chúng không tự xuất hiện như entry mới; đó là nguyên nhân phổ biến khiến backlog “biến mất” khỏi góc nhìn của vòng lặp đọc mới.

### 7.3. XCLAIM: tiếp quản các ID đã biết

Cú pháp rút gọn:

~~~text
XCLAIM key group consumer min-idle-time ID [ID ...]
       [IDLE milliseconds] [TIME unix-time-ms]
       [RETRYCOUNT count] [FORCE] [JUSTID]
~~~

Ví dụ worker-b tiếp quản một entry từ consumer đã hỏng:

~~~bash
# Thay entry ID thực tế, và chỉ claim khi entry đã idle đủ ngưỡng.
redis-cli -p 6379 XCLAIM lab:stream:orders fulfillment worker-b 60000 1790000000000-0
~~~

**min-idle-time** tính bằng mili giây; ví dụ 60000 là 60 giây. Redis chỉ chuyển những entry pending đáp ứng điều kiện idle tại thời điểm xử lý. Nếu chưa đạt ngưỡng, chúng có thể không được trả về/claim.

Để tránh việc worker khỏe bị cướp việc khi vẫn đang xử lý, ngưỡng cần được chọn theo thời gian handler và chính sách heartbeat/timeout của hệ thống, không chọn bừa bằng 0 trong production.

### 7.4. XAUTOCLAIM: tìm và claim những entry idle

Redis **6.2 trở lên** hỗ trợ **XAUTOCLAIM** giúp quét PEL và tiếp quản entry đáp ứng ngưỡng idle:

~~~text
XAUTOCLAIM key group consumer min-idle-time start
           [COUNT count] [JUSTID]
~~~

Ví dụ:

~~~bash
redis-cli -p 6379 XAUTOCLAIM lab:stream:orders fulfillment worker-b 60000 0-0 COUNT 10
~~~

Redis trả một **cursor để tiếp tục quét** và những entry vừa claim; ở Redis 7.0 trở lên, phản hồi có thể chứa thêm danh sách ID đã bị xóa/trim khỏi stream nhưng còn tồn tại trong PEL và được dọn trong lần quét. Khi cursor trở về **0-0**, lượt quét hiện tại đã đến điểm kết thúc; **không** có nghĩa group không thể xuất hiện pending đủ điều kiện claim trong tương lai.

XAUTOCLAIM không đơn thuần “lấy 10 pending chắc chắn”: COUNT là giới hạn/định hướng số entry trả về, Redis có giới hạn số entry PEL được quét trong mỗi lần gọi và có thể trả ít hơn. Muốn tìm tiếp pending đủ ngưỡng, dùng cursor mà lệnh trả, thực hiện theo từng đợt có kiểm soát.

### 7.5. Claim không đảm bảo worker cũ đã ngừng chạy

Min-idle-time là dấu hiệu từ metadata Redis, **không phải bằng chứng tiến trình cũ đã chết**. Một handler có thể đang gọi API ngoài mất nhiều thời gian, khiến entry đủ idle để worker khác claim:

~~~text
Worker A nhận E, gọi API chậm
Sau 60 giây, worker B XAUTOCLAIM E
Worker B thực thi lại E
Worker A hoàn tất API, cố XACK E
~~~

Hai worker có thể cùng tạo side effect nếu thiếu kiểm soát. XACK chỉ xóa pending khi ID đang pending trong group, không tự từ chối mọi handler không còn quyền sở hữu nghiệp vụ. Khi cần bảo vệ tài nguyên ngoài, sử dụng **idempotency key** hoặc cơ chế version/fencing phù hợp tại hệ thống đích.

### 7.6. Cẩn thận với XGROUP DELCONSUMER

Lệnh **XGROUP DELCONSUMER** xóa metadata consumer trong group. Không sử dụng nó như một thao tác “dọn worker chết” vô điều kiện khi consumer còn pending: việc xóa consumer có thể làm các pending entry thuộc nó không còn đường khôi phục ownership theo cách thông thường. Trước khi xóa consumer cũ, hãy kiểm tra **XPENDING** và claim/ACK các entry cần giữ, sau đó mới làm sạch metadata theo quy trình.

Tương tự, **XGROUP DESTROY** xóa toàn bộ group và trạng thái pending của group; nó không phù hợp để sửa lỗi lag trong production. **XGROUP SETID** thay đổi mốc tiến độ của group và có thể gây bỏ qua/đọc lại entry, chỉ dùng trong thao tác vận hành có kế hoạch.

## 8. At-least-once và cách tránh xử lý nghiệp vụ trùng

### 8.1. Hai cách ACK đều có cửa sổ lỗi

Nếu ACK **trước khi** xử lý:

~~~text
XREADGROUP -> XACK -> ghi database
                   ^
             crash tại đây:
             entry không còn pending nhưng database chưa được ghi
~~~

Nếu ACK **sau khi** xử lý:

~~~text
XREADGROUP -> ghi database -> XACK
                             ^
                      crash trước ACK:
                      database đã ghi nhưng entry còn pending
~~~

Cách thứ hai thường là nền tảng để đạt **at-least-once processing** với cơ chế phục hồi, nhưng phải chấp nhận **có thể xử lý lặp**. Không có transaction nguyên tử chung giữa XACK Redis và thao tác ở database/API bên ngoài chỉ nhờ gọi tuần tự hai lệnh.

### 8.2. Idempotency theo entry ID hoặc event ID

Một thiết kế phổ biến:

1. Dùng một định danh **event ID nghiệp vụ** ổn định, hoặc **(stream key, group, entry ID)** nếu phạm vi khử trùng lặp đúng như vậy.
2. Trong **cùng transaction của database đích**, kiểm tra/ghi một **inbox/deduplication record** có unique constraint và thực hiện side effect cần thiết.
3. Nếu event đã được commit trước đó, coi đây là lần giao lại và **không lặp side effect**.
4. Sau khi database commit thành công (hoặc xác minh đã xử lý), gọi **XACK**.
5. Nếu XACK timeout, retry/claim sau đó có thể kiểm tra bảng dedupe và ACK mà không thực hiện lại tác vụ.

~~~mermaid
flowchart TD
    A["XREADGROUP nhận entry"] --> B["Kiểm tra schema + event ID"]
    B --> C{"Đã xử lý trong database?"}
    C -- "Có" --> E["XACK"]
    C -- "Chưa" --> D["DB transaction: ghi dedupe + side effect"]
    D --> F{"Commit thành công?"}
    F -- "Có" --> E
    F -- "Không" --> G["Giữ pending, retry theo chính sách"]
~~~

Đây là **mẫu thiết kế**; nếu side effect là gọi một dịch vụ ngoài không tham gia transaction database, cần hợp đồng idempotency ở API đó hoặc một kiến trúc outbox/saga/phối hợp tương ứng. Chỉ lưu bảng dedupe trước khi gọi một API không idempotent có thể tạo trạng thái “đánh dấu xong nhưng API chưa thực thi” nếu tiến trình crash.

### 8.3. XACK trả 0 không phải luôn là lỗi

Ví dụ worker-a đã ACK ID E, một yêu cầu XACK lặp có thể trả **0** vì E không còn pending trong group. Điều đó khác việc Redis từ chối quyền hoặc không nhận được phản hồi. Hãy theo dõi số ACK không khớp trong metric, nhưng diễn giải theo quy trình retry và ownership của ứng dụng.

### 8.4. Thông điệp lỗi vĩnh viễn: dead-letter queue

Một entry có field sai, schema không hỗ trợ hoặc vi phạm nghiệp vụ có thể bị retry mãi mà không bao giờ thành công. Cần phân biệt:

- **Lỗi tạm thời:** database timeout, API quá tải; retry có backoff và giới hạn.
- **Lỗi vĩnh viễn:** payload thiếu field bắt buộc, định dạng sai; đưa sang một nơi xử lý ngoại lệ (*dead-letter queue*, DLQ), lưu nguyên nhân/tracing phù hợp.
- **Lỗi không chắc chắn:** side effect có thể đã chạy nhưng ACK không thành công; kiểm tra idempotency trước khi xử lý lại.

Một cách tiếp cận DLQ là **XADD** thông tin lỗi/ID gốc vào một stream riêng, rồi **XACK** entry nguồn sau khi đã ghi nhận xử lý ngoại lệ một cách đáng tin cậy. Nếu hai thao tác nằm ở key khác slot/khác hệ thống, không mặc định chúng là nguyên tử; cần thiết kế chống mất/ghi trùng sự kiện DLQ.

**Số lần delivery trong XPENDING** hỗ trợ chẩn đoán nhưng không phải bộ đếm chính xác số lần nghiệp vụ đã được thực hiện: mỗi lần nhận lại/claim có thể ảnh hưởng thống kê, còn handler có thể crash trước hoặc sau side effect. Chính sách retry/DLQ nên dựa trên hợp đồng riêng và khả năng giám sát thực tế.

## 9. Backlog, retention và giới hạn kích thước stream

### 9.1. XACK không làm stream ngắn lại

Một hiểu nhầm phổ biến là “mọi entry đã XACK sẽ tự bị xóa”. Trên thực tế:

~~~text
XADD         -> thêm entry vào stream
XREADGROUP   -> phân phối và tạo pending
XACK         -> xóa trạng thái pending của group
XTRIM / XDEL -> loại entry gốc khỏi stream theo chính sách
~~~

Nếu producer liên tục XADD còn không có chính sách retention, **XLEN** và bộ nhớ dùng cho stream có thể tiếp tục tăng dù mọi consumer ACK rất nhanh.

~~~bash
redis-cli -p 6379 XLEN lab:stream:orders
redis-cli -p 6379 XINFO STREAM lab:stream:orders
redis-cli -p 6379 MEMORY USAGE lab:stream:orders
~~~

Trong thiết kế thực, cần xác định **cần giữ payload gốc bao lâu** cho từng group, replay, audit và khôi phục sự cố. Đặt retention tùy tiện chỉ để giảm RAM có thể làm mất dữ liệu trước khi worker chậm kịp xử lý.

### 9.2. Giới hạn bằng MAXLEN hoặc MINID

Ví dụ về cú pháp:

~~~text
XTRIM key MAXLEN ~ 100000
XTRIM key MINID ~ 1790000000000-0
~~~

- **MAXLEN** giới hạn dựa trên số entry, không phải số ngày.
- **MINID** loại những entry cũ hơn mốc ID được chọn, hữu ích khi chính sách tính theo thời gian/ID; phải hiểu ý nghĩa timestamp của ID và dữ liệu producer.
- Ký hiệu **~** yêu cầu cắt tỉa gần đúng, thường phù hợp để giảm chi phí thao tác bằng cách làm việc theo cấu trúc lưu trữ của stream, không bảo đảm kết quả đúng chính xác bằng ngưỡng.

Các câu lệnh minh họa sau **có thể xóa payload**, chỉ dùng trên stream lab đã được phép:

~~~bash
redis-cli -p 6379 XTRIM lab:stream:orders MAXLEN "~" 100000
~~~

Không mặc định rằng trim giữ nguyên mọi khả năng đọc lại pending. Nếu entry gốc đã bị xóa, PEL cũ có thể còn ID nhưng không còn payload để xử lý. Một số phiên bản Redis mới bổ sung tùy chọn liên quan cách xử lý tham chiếu của consumer group khi xóa/trim; cần đọc tài liệu của phiên bản thực tế trước khi sử dụng, không giả định cùng hành vi trên mọi Redis.

### 9.3. Chọn retention theo consumer chậm nhất

Giả sử:

~~~text
Group fulfillment xử lý gần thời gian thực (vài giây).
Group analytics có thể ngừng 2 giờ để triển khai.
Retention stream chỉ giữ 30 phút.
~~~

Analytics có thể mất payload chưa đọc hoặc chưa ACK trong thời gian ngừng dài hơn retention. Vì vậy, khi có nhiều group, retention phải phù hợp với **độ trễ phục hồi tối đa cho toàn bộ nhóm cần dữ liệu**, hoặc có nguồn sự kiện bền vững khác để replay.

Một bảng kiểm nhanh:

| Yêu cầu | Chiến lược |
| --- | --- |
| Chỉ cần xử lý gần thời gian thực, có nguồn dữ liệu khác để dựng lại | Có thể trim theo MAXLEN/time với ngân sách mất dữ liệu được xác định |
| Có group offline nhiều giờ | Retention đủ dài cho thời gian offline và thời gian bắt kịp backlog |
| Payload cần phục vụ kiểm toán lâu dài | Lưu bền ở hệ thống phù hợp; không mặc định Stream RAM là kho lưu trữ lâu dài |
| Worker xử lý message chậm và còn pending | Theo dõi PEL/idle trước khi trim; chủ động dự phòng để khôi phục |

Redis persistence RDB/AOF và replication có thể giúp bảo toàn trạng thái qua restart/failover theo cấu hình, nhưng replication thường bất đồng bộ và không bảo đảm mọi entry vừa được ACK hoặc vừa XADD đều bền vững trên replica. Nếu sự kiện không thể mất, cần phân tích RPO/RTO, retry producer, outbox và nguồn lưu trữ có thẩm quyền.

## 10. Java Lettuce: một consumer xử lý và ACK đúng thời điểm

Lettuce cung cấp API Redis Streams cho Java. Ví dụ dưới đây giả định:

- Một Redis instance lab chạy tại **127.0.0.1:6379**.
- Stream **lab:stream:java-orders** và group **fulfillment** đã được tạo bằng XGROUP CREATE.
- Producer đã XADD ít nhất một entry với field **orderId** và **type**.
- Không có mã xử lý đơn hàng thực tế; đoạn demo chỉ in thông tin để minh họa vị trí đặt handler.

Chuẩn bị dữ liệu lab bằng redis-cli:

~~~bash
redis-cli -p 6379 XGROUP CREATE lab:stream:java-orders fulfillment 0 MKSTREAM
redis-cli -p 6379 XADD lab:stream:java-orders "*" orderId 901 type created
redis-cli -p 6379 XADD lab:stream:java-orders "*" orderId 902 type created
~~~

Trong môi trường có group đã tồn tại, XGROUP CREATE trả BUSYGROUP; không xóa group để chạy ví dụ nếu nó chứa pending cần giữ.

### 10.1. Ví dụ một lần đọc và ACK

~~~java
import io.lettuce.core.Consumer;
import io.lettuce.core.RedisClient;
import io.lettuce.core.StreamMessage;
import io.lettuce.core.XReadArgs;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;
import java.util.List;
import java.util.Map;

public final class StreamGroupWorkerDemo {
    private StreamGroupWorkerDemo() {}

    public static void main(String[] args) {
        String stream = "lab:stream:java-orders";
        String group = "fulfillment";
        String consumerName = "java-worker-1";

        RedisClient client = RedisClient.create("redis://127.0.0.1:6379");
        try (StatefulRedisConnection<String, String> connection = client.connect()) {
            RedisCommands<String, String> redis = connection.sync();

            // lastConsumed: tương ứng ID ">" khi nhận entry mới của group.
            List<StreamMessage<String, String>> messages = redis.xreadgroup(
                    Consumer.from(group, consumerName),
                    XReadArgs.StreamOffset.lastConsumed(stream)
            );

            if (messages == null || messages.isEmpty()) {
                System.out.println("No new entries");
                return;
            }

            for (StreamMessage<String, String> message : messages) {
                try {
                    Map<String, String> data = message.getBody();
                    String orderId = data.get("orderId");
                    String type = data.get("type");

                    if (orderId == null || type == null) {
                        throw new IllegalArgumentException("Missing required fields");
                    }

                    // Demo: thay bằng handler nghiệp vụ idempotent thật.
                    System.out.printf("Handled %s: order=%s type=%s%n",
                            message.getId(), orderId, type);

                    // Chỉ ACK sau khi handler đã hoàn thành thành công.
                    Long acked = redis.xack(stream, group, message.getId());
                    System.out.println("ACK count = " + acked);
                } catch (RuntimeException ex) {
                    // Không ACK khi xử lý lỗi: entry còn pending
                    // để hệ thống retry/claim theo chính sách.
                    System.err.println("Pending " + message.getId()
                            + ": " + ex.getMessage());
                }
            }
        } finally {
            client.shutdown();
        }
    }
}
~~~

**Quan trọng:** xử lý trong demo chỉ là in log; trong ứng dụng thật, hoàn tất handler phải có nghĩa **side effect đã được commit hoặc có thể chứng minh an toàn để ACK**. Không tự động ACK ngay sau khi gọi một API bất đồng bộ chưa xác nhận kết quả.

API cụ thể (đặc biệt overload với COUNT/BLOCK và các tùy chọn StreamOffset) phụ thuộc phiên bản Lettuce đã khóa trong dependency. Sử dụng API/JavaDoc đúng phiên bản khi tích hợp. Ví dụ trên thực hiện **một lần đọc không blocking** để minh họa kiểu dữ liệu; một service thực tế nên có vòng lặp điều khiển, sử dụng COUNT/BLOCK hoặc async/reactive API thay vì polling bận liên tục.

### 10.2. Đọc pending khi khởi động lại

Với consumerName **java-worker-1** đã dùng trước đó, cần thiết kế một giai đoạn nhận lại những pending thuộc chính consumer trước khi nhận entry mới. Tương ứng với lệnh CLI:

~~~text
XREADGROUP GROUP fulfillment java-worker-1
           STREAMS lab:stream:java-orders 0
~~~

Trong Lettuce, có thể dùng offset cụ thể của stream cho chế độ pending:

~~~java
// Ví dụ lệnh đọc lịch sử pending của chính consumer.
List<StreamMessage<String, String>> pending = redis.xreadgroup(
        Consumer.from("fulfillment", "java-worker-1"),
        XReadArgs.StreamOffset.from("lab:stream:java-orders", "0")
);
~~~

**Đoạn trên là phần minh họa đặt trong phương thức đã có biến redis**, không phải một file Java độc lập. Khi làm thực tế, cần lặp qua các trang pending nếu số lượng lớn, tránh nhận vô hạn, đọc/ACK an toàn và xử lý các entry đã bị trim mất payload.

Nếu consumer restart với **tên mới** thay vì tên cũ, nó không tự thừa hưởng PEL của consumer cũ. Khi đó phải có worker/tác vụ phục hồi dùng **XAUTOCLAIM/XCLAIM**; đổi consumer name và chỉ XREADGROUP > có thể khiến các entry của tiến trình cũ bị kẹt mãi trong PEL.

### 10.3. Kết nối blocking, concurrency và shutdown

Trong một ứng dụng Java chạy lâu:

1. Sử dụng **consumer name ổn định** cho một worker instance trong quá trình restart nếu định hướng khôi phục PEL cũ; tránh nhiều tiến trình active có cùng name không kiểm soát.
2. Sử dụng **COUNT** để giới hạn batch phù hợp với số handler có thể xử lý; không lấy hàng nghìn entry rồi giữ pending quá lâu nếu worker không có năng lực xử lý.
3. Sử dụng **BLOCK** có thời hạn và quản lý connection/timeout của Lettuce; thường dành connection phù hợp cho blocking read, tránh ảnh hưởng các lời gọi Redis khác dùng chung connection.
4. Tại shutdown, ngừng lấy batch mới, cố hoàn tất/ACK những message đã commit; những message còn lại để cơ chế khôi phục PEL xử lý.
5. Không có nghĩa **ackCount=1** thì dữ liệu bên ngoài đã commit; ACK chỉ là trạng thái Redis. Phải ghi metric độc lập cho commit và ACK.
6. Nếu Redis là Cluster, dùng **RedisClusterClient** hoặc client Cluster-aware, tuân thủ hash slots khi đọc nhiều stream trong cùng request.

### 10.4. Đừng coi blocking timeout là lỗi

Với XREADGROUP BLOCK 2000, hết thời gian chờ mà không có entry mới có thể là **kết quả không có dữ liệu**. Hãy phân biệt nó với client command timeout, socket timeout hoặc lỗi Redis. Cấu hình timeout của client phải phù hợp khoảng BLOCK cộng chi phí mạng/giải mã, hoặc dùng API có hỗ trợ blocking command riêng; nếu timeout ứng dụng ngắn hơn BLOCK có thể phát sinh reconnect/retry không cần thiết.

Nếu worker không ACK vì xử lý lỗi, chỉ tăng tần suất gọi **>** sẽ không lấy lại entry pending. Cần đường đi riêng cho pending recovery.

## 11. Thực hành: hai consumer chia việc, ACK và phục hồi pending

Lab này dùng Redis tại **127.0.0.1:6379**, không yêu cầu Cluster. Chỉ thao tác trên key **lab:stream:dispatch** và group minh họa. Không chạy các lệnh xóa/reset trong một môi trường dùng chung. Nên mở hai cửa sổ terminal đặt tên A và B để thấy từng worker nhận dữ liệu khác nhau.

### Bước 1 — Tạo stream và group sạch trong lab

~~~bash
# Chỉ xóa key lab do bạn kiểm soát.
redis-cli -p 6379 DEL lab:stream:dispatch
redis-cli -p 6379 XGROUP CREATE lab:stream:dispatch fulfillment 0 MKSTREAM
redis-cli -p 6379 XINFO GROUPS lab:stream:dispatch
~~~

**XGROUP CREATE** trả OK nếu thành công. Vì dùng **MKSTREAM**, stream rỗng được tạo ngay cả khi chưa có entry; ID **0** cho phép group đọc từ đầu khi producer thêm dữ liệu. Nếu bạn thấy BUSYGROUP, kiểm tra lại bước xóa key lab và chắc chắn không đụng dữ liệu của người khác.

### Bước 2 — Producer gửi bốn thông điệp

~~~bash
redis-cli -p 6379 XADD lab:stream:dispatch "*" orderId 901 type created
redis-cli -p 6379 XADD lab:stream:dispatch "*" orderId 902 type created
redis-cli -p 6379 XADD lab:stream:dispatch "*" orderId 903 type paid
redis-cli -p 6379 XADD lab:stream:dispatch "*" orderId 904 type created
redis-cli -p 6379 XRANGE lab:stream:dispatch - +
redis-cli -p 6379 XLEN lab:stream:dispatch
~~~

Mỗi XADD trả **entry ID thực tế**. XRANGE cho thấy bốn entry; XLEN trả 4. Hãy ghi lại các entry ID để làm bước ACK/claim, không dùng những ID giả định trong phần lý thuyết.

### Bước 3 — Terminal A nhận hai entry

Ở terminal A:

~~~bash
redis-cli -p 6379 XREADGROUP GROUP fulfillment worker-a COUNT 2 STREAMS lab:stream:dispatch ">"
~~~

Nếu chưa có consumer nào khác đọc, worker-a nhận hai entry đầu tiên. Redis đánh dấu hai entry đang pending thuộc worker-a. Lúc này ứng dụng A có thể xử lý từng entry, nhưng ở lab hãy **chưa ACK ngay** để quan sát PEL.

### Bước 4 — Terminal B nhận những entry còn lại

Ở terminal B:

~~~bash
redis-cli -p 6379 XREADGROUP GROUP fulfillment worker-b COUNT 2 STREAMS lab:stream:dispatch ">"
~~~

Worker-b nhận hai entry tiếp theo, không nhận lại hai entry đã giao cho worker-a. Thử hỏi thêm:

~~~bash
redis-cli -p 6379 XREADGROUP GROUP fulfillment worker-b COUNT 2 STREAMS lab:stream:dispatch ">"
~~~

Khi không còn entry mới, lệnh thường trả null/nil. **Null ở đây không có nghĩa PEL rỗng**: cả A và B vẫn có thể đang giữ pending.

### Bước 5 — Kiểm tra PEL và đọc lại pending riêng của A

~~~bash
redis-cli -p 6379 XPENDING lab:stream:dispatch fulfillment
redis-cli -p 6379 XPENDING lab:stream:dispatch fulfillment - + 10
redis-cli -p 6379 XINFO CONSUMERS lab:stream:dispatch fulfillment
~~~

Nếu chưa ACK và không có consumer khác, tổng pending thường là **4**, chia theo A và B.

Terminal A:

~~~bash
redis-cli -p 6379 XREADGROUP GROUP fulfillment worker-a COUNT 10 STREAMS lab:stream:dispatch 0
~~~

Worker-a nhận lại **hai pending của chính nó**, không nhận pending của B. Thử gọi lệnh tương ứng với worker-b và ID 0 sẽ thấy pending của B. Đây là khác biệt giữa truy vấn **pending history** và truy vấn entry mới bằng **>**.

### Bước 6 — ACK một entry, so sánh XPENDING với XLEN

Lấy **một ID thực tế** từ kết quả ở bước 3, giả sử đó là ID_A1. Thay ký hiệu **ID_A1** bằng đúng chuỗi ID số-mili-giây-sequence của môi trường lab:

~~~text
redis-cli -p 6379 XACK lab:stream:dispatch fulfillment ID_A1
~~~

XACK trả **1** nếu ID vừa được xóa khỏi PEL. Thử XACK lại cùng ID sẽ thường trả **0**.

Sau đó:

~~~bash
redis-cli -p 6379 XPENDING lab:stream:dispatch fulfillment
redis-cli -p 6379 XLEN lab:stream:dispatch
~~~

Pending giảm từ 4 còn 3; **XLEN vẫn là 4** vì ACK không xóa entry gốc.

### Bước 7 — Mô phỏng worker mất kết nối và claim trong lab

Giả sử A và B đã dừng, các entry còn pending chưa được xử lý. Worker **recovery** muốn tiếp quản:

~~~bash
# Chỉ dùng min-idle-time=0 để quan sát claim trong lab cô lập.
redis-cli -p 6379 XAUTOCLAIM lab:stream:dispatch fulfillment recovery 0 0-0 COUNT 10
redis-cli -p 6379 XPENDING lab:stream:dispatch fulfillment - + 10
~~~

**Trong lab**, ngưỡng idle 0 cho phép claim ngay để không phải chờ; **không dùng giá trị 0 làm chính sách mặc định trong production**, vì nó có thể cướp entry từ worker còn đang xử lý. Kết quả XAUTOCLAIM gồm cursor và danh sách entry được claim, có thể kèm trường thứ ba ở Redis 7.x. XPENDING cho biết những entry vừa claim đã được gán cho consumer **recovery**.

Sau khi xử lý an toàn các entry được claim, ACK bằng các ID thực tế trả về:

~~~text
redis-cli -p 6379 XACK lab:stream:dispatch fulfillment ID_1 ID_2 ID_3
~~~

Nếu bài lab diễn ra đúng trình tự và có ba pending còn lại, ACK ba ID đó sẽ giảm pending về 0. Không cần xóa stream để xóa PEL.

### Bước 8 — Group thứ hai vẫn có thể nhận cùng lịch sử

Tạo group **analytics** tại ID 0 khi bốn entry vẫn nằm trong stream:

~~~bash
redis-cli -p 6379 XGROUP CREATE lab:stream:dispatch analytics 0
redis-cli -p 6379 XREADGROUP GROUP analytics metrics-1 COUNT 10 STREAMS lab:stream:dispatch ">"
redis-cli -p 6379 XPENDING lab:stream:dispatch analytics
redis-cli -p 6379 XPENDING lab:stream:dispatch fulfillment
~~~

Group analytics nhận các entry đã tồn tại từ đầu theo mốc riêng, **kể cả khi chúng đã được ACK ở fulfillment**. Hai group có PEL độc lập. Nếu dùng **analytics $** thay vì **analytics 0** lúc tạo, các entry cũ sẽ không được phân phối theo luồng mới của analytics.

### Bước 9 — Xem lại stream và dọn lab

~~~bash
redis-cli -p 6379 XRANGE lab:stream:dispatch - +
redis-cli -p 6379 XLEN lab:stream:dispatch
redis-cli -p 6379 XINFO GROUPS lab:stream:dispatch
redis-cli -p 6379 DEL lab:stream:dispatch
~~~

Lệnh DEL cuối xóa **toàn bộ stream lab và metadata các group của nó**. Chỉ thực hiện khi bài thực hành kết thúc và không có người khác dùng stream. Không dùng FLUSHALL/FLUSHDB để dọn một bài.

## 12. Các lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra/xử lý |
| --- | --- | --- |
| **NOGROUP** khi XREADGROUP | Group chưa tạo trên stream, sai key/group, hoặc group đã bị xóa | Kiểm tra XINFO GROUPS, quy trình XGROUP CREATE |
| **BUSYGROUP** khi XGROUP CREATE | Group cùng tên đã tồn tại | Coi là trạng thái khởi tạo hợp lệ nếu cấu hình đúng; không tự phá group |
| XREADGROUP **>** trả null dù XPENDING cao | Không còn entry mới; tồn tại backlog pending | XREADGROUP với 0 cho owner hoặc XAUTOCLAIM |
| Consumer mới không nhận entry cũ | Group đã CREATE với **$** hoặc group tiến độ đã vượt qua entry | Kiểm tra mốc group; cần kế hoạch replay nếu muốn xử lý lịch sử |
| **BLOCK** hết hạn không có dữ liệu | Không có entry mới trong thời gian chờ | Xử lý nhánh không có dữ liệu, không coi là exception mặc định |
| Worker nhận lại cùng entry | Pending bị đọc lại, claim hoặc timeout trước ACK | Idempotent handler, kiểm tra XPENDING và ACK |
| PEL tăng liên tục | Handler xử lý/ACK chậm, lỗi lâu, hoặc có poison message | Quan sát XPENDING, thời gian idle, lỗi và số lần retry |
| **XLEN** tăng dù pending=0 | XACK không xóa entry gốc | Thiết kế XTRIM/retention phù hợp |
| Pending ID nhưng payload không còn | Entry bị XDEL/XTRIM trong khi còn pending | Kiểm tra retention, xử lý tombstone/payload mất |
| **WRONGTYPE** | Key chứa String/Hash/ZSet thay vì Stream | Quy ước tên key, TYPE và sửa đường ghi sai |
| **NOAUTH / NOPERM** | Chưa xác thực/không đủ ACL cho stream/group | Kiểm tra tài khoản, key pattern và quyền lệnh |
| **OOM** | Bộ nhớ Redis/tài nguyên vượt giới hạn ghi | Điều tra RAM, retention, maxmemory/eviction |
| **READONLY** | Ghi/ACK nhầm replica chỉ đọc | Cập nhật endpoint primary/master |
| **CROSSSLOT** | Một XREADGROUP đọc nhiều stream khác hash slot | Co-location bằng hash tag hoặc đổi kiến trúc phân vùng |
| **MOVED / ASK** | Redis Cluster chuyển hướng slot | Dùng cluster-aware client và xử lý cập nhật topology |
| Timeout phía Java | BLOCK dài hơn client timeout, nghẽn mạng/connection hoặc Redis chậm | Đồng bộ timeout, đo độ trễ, không coi lệnh chắc chắn chưa chạy |

### 12.1. Chẩn đoán theo ba lớp

**Lớp dữ liệu:** XLEN bao nhiêu, producer có XADD đúng key, ID và schema không? Trimming có xóa entry quá sớm không?

**Lớp group:** XINFO GROUPS cho last-delivered-id/lag/pending thế nào? XPENDING đang ở consumer nào, idle bao lâu, có group bị tạo với $ nhầm không?

**Lớp ứng dụng:** handler mất bao lâu, database/API có quá tải không, số lần timeout, commit, retry, claim và XACK thất bại là bao nhiêu? Kết quả Redis không cho biết trực tiếp side effect ở database đã commit hay chưa.

Phân lớp giúp tránh giải pháp sai như “tăng COUNT để hết pending” khi nguyên nhân thực tế là handler luôn lỗi hoặc consumer khác đang giữ những entry không được claim.

## 13. Hiệu năng và vận hành nhiều consumer

### 13.1. Điều tiết số entry đang xử lý

Một consumer có thể đọc batch lớn rất nhanh rồi xử lý từng entry chậm. Trong khi đó PEL của nó tăng và các entry mới vẫn bị phân phối thêm nếu ứng dụng tiếp tục gọi XREADGROUP. Cần kiểm soát **in-flight work**:

- Chọn **COUNT** dựa trên năng lực xử lý thực tế và thời gian handler, không dựa vào tổng lượng backlog.
- Giới hạn số handler chạy đồng thời theo connection pool, CPU và quota dịch vụ đích.
- ACK từng entry hoặc theo một batch **đã xác minh xử lý thành công**, không ACK toàn bộ batch chỉ vì một entry đầu chạy xong.
- Dừng đọc thêm khi in-flight vượt ngưỡng và ưu tiên khôi phục pending già.
- Dùng **BLOCK** và các timeout thích hợp để giảm CPU khi không có entry mới.

Nếu mỗi entry mất trung bình 2 giây và consumer xử lý tuần tự, đọc 1.000 entry một lượt có thể khiến entry cuối idle rất lâu trước khi đến lượt, kích hoạt **claim sớm không cần thiết**. Batch nhỏ hơn hoặc worker xử lý song song có kiểm soát thường dễ vận hành hơn.

### 13.2. Đo lag và pending một cách đúng ngữ nghĩa

| Metric | Vì sao cần |
| --- | --- |
| **Producer rate / XADD mỗi giây** | Biết tốc độ đầu vào |
| **Delivery rate / XREADGROUP nhận được** | Biết tốc độ phân phối cho group |
| **ACK rate / XACK thành công** | Biết tốc độ hoàn tất theo Redis |
| **Pending count + tuổi pending lớn nhất** | Phát hiện worker chậm, chết hoặc poison message |
| **Group lag nếu xác định được** | Phát hiện backlog chưa được giao mới |
| **Handler duration p50/p95/p99** | Phát hiện xử lý chậm hoặc nghẽn dịch vụ ngoài |
| **Claim count, redelivery count** | Đánh giá độ ổn định và áp lực phục hồi |
| **DLQ count** | Phát hiện payload hỏng hoặc lỗi nghiệp vụ vĩnh viễn |
| **XLEN và MEMORY USAGE** | Theo dõi chi phí retention của stream |
| **Reconnect, Redis errors, client timeout** | Phân biệt lỗi kết nối với lỗi xử lý |

Tỷ lệ **ACK rate** thấp hơn **delivery rate** trong thời gian dài thường khiến pending tăng, nhưng không tự chỉ ra nguyên nhân: có thể do business handler, mạng, timeout hoặc ACK chưa được gọi. Cần nhìn đồng thời số pending, thời gian idle và log xử lý.

### 13.3. Consumer group không tự bảo đảm công bằng

Redis không phân phối như một bộ cân bằng tải với chính sách round-robin nghiêm ngặt theo tenant/user. Một consumer xử lý nhanh có thể lấy nhiều entry hơn; consumer chậm vẫn giữ pending. Nếu cần fairness giữa các tenant hoặc ưu tiên tác vụ, có thể tổ chức nhiều stream/partition hay scheduler ở tầng ứng dụng, hiểu rằng việc này tăng độ phức tạp về điều phối và số lượng group.

### 13.4. Redis Cluster và nhiều stream

Khi dùng Redis Cluster, một stream key thuộc một trong **16.384 hash slot**. Một lời gọi XREADGROUP tới **một stream** định tuyến theo slot đó. Một lời gọi đọc **nhiều stream cùng lúc** phải tuân thủ ràng buộc cùng slot.

~~~text
jobs:{tenant-42}:high
jobs:{tenant-42}:normal
~~~

Hai stream cùng tag **tenant-42** nằm cùng slot và có thể phù hợp để đọc chung, nhưng làm tập tải của tenant đó tập trung trên một shard. Nếu các tenant khác có tag riêng, có cơ hội phân tải. Không gắn mọi stream trên toàn hệ thống cùng một tag **{all}** chỉ để tránh CROSSSLOT: nhiều slot/master sẽ không giúp chia tải của nhóm được gom vào một slot duy nhất.

Khi sử dụng nhiều stream trong một lệnh, consumer group phải được thiết lập phù hợp với các stream tương ứng; một group được tạo trên stream A **không tự động tồn tại** trên stream B.

### 13.5. Bảo mật và schema thông điệp

XREADGROUP trả payload do producer ghi; Redis không xác thực **orderId, amount, tenantId hay loại event**. Handler phải kiểm tra field bắt buộc, miền giá trị, nguồn tin cậy và quyền xử lý trước khi gọi tài nguyên ngoài. Không tin rằng mọi entry trong stream đều hợp lệ chỉ vì nó đến từ Redis.

Áp dụng TLS, ACL, tách quyền producer/consumer và hạn chế quyền quản trị group theo nhu cầu. Tránh log raw payload chứa token, thông tin cá nhân hoặc dữ liệu thanh toán. Với DLQ, chỉ lưu thông tin lỗi đủ chẩn đoán và có chính sách retention/kiểm soát truy cập riêng.

## 14. Chọn consumer group đúng bài toán

### 14.1. XREAD, XREADGROUP, Pub/Sub và Lists khác nhau ra sao?

| Cơ chế | Đặc tính đáng chú ý | Phù hợp khi |
| --- | --- | --- |
| **XREAD** | Client tự theo dõi ID; không có consumer group/PEL do XREAD tự tạo | Muốn đọc một stream theo vị trí riêng, tự quản lý checkpoint |
| **XREADGROUP** | Group phân phối entry, giữ PEL và có XACK/claim | Nhiều worker chia việc, cần phục hồi pending |
| **Redis Pub/Sub** | Gửi cho subscriber đang nghe; không có lịch sử/pending tương đương Streams | Thông báo thời gian thực chấp nhận bỏ lỡ khi offline |
| **Redis List + BLPOP** | Hàng đợi FIFO đơn giản; phần tử bị lấy ra khi pop | Trường hợp đơn giản, không cần PEL/group/ID và replay tích hợp |
| **Hệ hàng đợi chuyên dụng khác** | Có thể có partitioning, retention, kiểm soát delivery khác tùy sản phẩm | Cần đánh giá thông lượng, độ bền, vận hành và giao thức phù hợp |

Không cần chọn Streams cho mọi sự kiện. Khi cần thông báo thoáng qua, Pub/Sub có thể đơn giản hơn. Khi cần consumer group với cơ chế pending, retry/claim và nhiều nhóm xử lý độc lập trên cùng stream, XREADGROUP cung cấp nền tảng trực tiếp.

### 14.2. Bảng quyết định nhanh cho XREADGROUP

| Câu hỏi | Cách chọn | Không nên làm |
| --- | --- | --- |
| Muốn xử lý backlog có sẵn khi tạo group? | **XGROUP CREATE ... 0** | Tạo bằng $ rồi nghĩ sẽ đọc toàn bộ lịch sử |
| Chỉ muốn nhận entry thêm từ sau khi group được tạo? | **XGROUP CREATE ... $** | Dùng 0 mà không dự trù backlog |
| Nhận công việc mới của group? | **XREADGROUP ... STREAMS key >** | Gọi 0 và mong nhận tất cả entry mới |
| Đọc lại pending của chính consumer? | **XREADGROUP ... STREAMS key 0** | Chỉ gọi > sau restart |
| Nhận lại pending của consumer khác? | **XAUTOCLAIM/XCLAIM** | Đổi consumer name rồi chờ pending tự xuất hiện |
| Xác nhận đã xử lý? | **XACK** | Dùng XDEL thay XACK như một thao tác tương đương |
| Quan sát pending/consumer? | **XPENDING**, **XINFO GROUPS/CONSUMERS** | Chỉ nhìn XLEN rồi kết luận không có backlog |
| Giảm polling khi hết dữ liệu mới? | **BLOCK** có thời hạn | Loop gọi XREADGROUP liên tục không backoff |
| Tránh xử lý side effect trùng? | **Idempotent handler + dedupe/transaction phù hợp** | Tin rằng XREADGROUP là exactly-once |
| Giới hạn bộ nhớ stream? | **Retention/XTRIM** có đánh giá lag và PEL | Trim trước khi consumer chậm xử lý xong |

### 14.3. Những hiểu nhầm phổ biến

| Nhận định sai | Cách hiểu đúng |
| --- | --- |
| “Mọi consumer trong group đều nhận mọi entry.” | Các consumer **cùng group** chia nhau entry mới; các **group khác** có tiến độ độc lập. |
| “XREADGROUP luôn phân phối round-robin.” | Việc giao phụ thuộc các lời gọi đọc và trạng thái group, không cam kết vòng tròn cố định. |
| “Đã giao cho consumer thì coi như xử lý xong.” | Entry còn pending cho đến khi XACK hoặc có thao tác quản trị phù hợp. |
| “Worker chết thì Redis tự lập tức chuyển entry sang worker khác.” | Cần quy trình đọc pending/claim với ngưỡng idle hợp lý. |
| “XREADGROUP với 0 đọc lại toàn bộ stream.” | Nó đọc pending của consumer đó, không phải lịch sử mọi entry. |
| “XACK xóa entry trong stream.” | XACK chỉ loại entry khỏi PEL của group; payload vẫn nằm trong stream nếu chưa trim/xóa. |
| “XPENDING bằng 0 nghĩa là group không có việc.” | Có thể vẫn còn entry mới chưa được phân phối; cần xem lag/tiến độ. |
| “Group lag bằng 0 nghĩa là mọi nghiệp vụ xong.” | Có thể còn pending nhiều; delivery khác với completion. |
| “NOACK vẫn phục hồi pending như bình thường.” | NOACK bỏ qua tạo PEL cho những entry mới nhận. |
| “ACK sau ghi database bảo đảm exactly-once.” | Crash trước ACK có thể redeliver; cần idempotency. |
| “CLAIM chứng minh worker trước đã ngừng xử lý.” | Idle chỉ cho biết thời gian không có activity liên quan; handler cũ có thể vẫn chạy. |
| “Mọi stream có cùng group name tự nhiên dùng chung checkpoint.” | Group được tạo và theo dõi **trên từng stream key**, không tự liên kết. |

## 15. Câu hỏi tự kiểm tra và tình huống thực tế

1. Một stream có group **billing** với consumer A và B. Nếu A nhận một entry bằng XREADGROUP với **>**, B có tự nhận entry đó trong lần đọc **>** kế tiếp không?
2. Vì sao một worker restart bằng cùng consumer name nên đọc pending với **0** trước khi chờ entry mới?
3. Khác biệt giữa **XREADGROUP >** và **XREADGROUP 0** về ownership là gì?
4. XACK trả 1 hoặc 0 nói lên điều gì? Nó có xóa payload gốc không?
5. Một group có **lag=0** nhưng **pending=10000**. Vấn đề có thể nằm ở đâu?
6. Producer đã XADD 100 entry trước khi tạo group với **$**. Vì sao worker đọc **>** không nhận 100 entry đó?
7. Worker A ghi database xong nhưng crash trước ACK; worker B claim và xử lý lại. Cần cơ chế nào để tránh cập nhật tài khoản hai lần?
8. Có nên dùng **min-idle-time=0** cho XAUTOCLAIM ở production để khôi phục nhanh nhất không? Vì sao?
9. Hai group **fulfillment** và **analytics** đọc cùng stream. ACK trong fulfillment có làm analytics mất entry không?
10. Nếu stream bị trim mất payload trong khi PEL còn ID, worker có thể phục hồi dữ liệu từ riêng PEL không?
11. Vì sao hai event cùng order ID có thể hoàn thành sai thứ tự dù entry ID của stream tăng dần?
12. Vì sao không thể coi COUNT 10 là cam kết có đúng 10 entry hoặc mỗi worker nhận số lượng bằng nhau?
13. Trong Redis Cluster, XREADGROUP đọc hai stream key khác slot có khả thi bằng một request chuẩn không?
14. Một consumer gọi XREADGROUP BLOCK 2000 nhưng driver timeout sau 500 ms. Điều gì cần điều chỉnh?
15. Khi nào nên dùng Pub/Sub thay cho consumer group của Streams?

**Gợi ý:** (1) thông thường không, entry đã được giao mới cho A và pending trong group; (2) pending cũ không nằm trong luồng >; (3) > giao mới, 0 chỉ đọc pending của chính consumer; (4) XACK cho biết số ID vừa được xóa khỏi PEL, không xóa stream; (5) handler/ACK bị chậm hoặc lỗi; (6) $ đặt mốc sau entry cũ; (7) dedupe/idempotent transaction; (8) không, dễ claim từ worker khỏe đang xử lý; (9) không, group độc lập; (10) không, PEL chủ yếu giữ metadata; (11) chạy song song nên hoàn thành có thể đảo thứ tự; (12) COUNT là giới hạn theo lần đọc; (13) phải tuân thủ cùng hash slot; (14) cấu hình timeout tương thích BLOCK; (15) khi chỉ cần thông báo thoáng qua không yêu cầu lịch sử/pending.

**Kết luận:** **XREADGROUP** là cơ chế đọc Redis Streams theo **nhóm consumer**, giúp nhiều worker chia nhau entry mới và giữ trạng thái **pending** để phục hồi công việc chưa được xác nhận. Dùng **>** để đọc entry mới, dùng **0** để khôi phục pending của chính consumer, dùng **XPENDING/XINFO** để quan sát, **XCLAIM/XAUTOCLAIM** để tiếp quản và **XACK** sau khi handler đã xử lý thành công. Giá trị thực tế của consumer group không nằm ở việc Redis tự bảo đảm exactly-once, mà ở khả năng xây dựng một luồng xử lý **at-least-once có giám sát, idempotency, backpressure và retention phù hợp** trong hệ thống Java có nhiều worker.
