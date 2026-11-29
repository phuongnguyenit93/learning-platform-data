# XGROUP và vòng đời nhóm tiêu thụ trong Redis Streams

Redis Streams là cấu trúc dữ liệu lưu các bản ghi có thứ tự theo **Stream ID**, phù hợp với sự kiện học tập, công việc nền, cập nhật trạng thái và những luồng xử lý cần đọc lại dữ liệu. Với một consumer đọc trực tiếp bằng `XREAD`, ứng dụng phải tự lưu vị trí đã đọc. Khi nhiều tiến trình Java cùng xử lý một luồng, **consumer group** giúp Redis quản lý tiến độ phân phối bản ghi và những bản ghi đã giao nhưng **chưa được xác nhận**.

Nhóm lệnh **`XGROUP`** điều khiển vòng đời này: tạo group, thay đổi vị trí bắt đầu, tạo consumer, xóa consumer và hủy group. Tuy nhiên, chỉ biết `XGROUP CREATE` chưa đủ. Muốn vận hành an toàn, cần hiểu `XREADGROUP`, `XACK`, **Pending Entries List (PEL)**, cơ chế nhận lại công việc từ consumer gặp sự cố, retention, giám sát lag và giới hạn của bảo đảm xử lý.

Bài thuộc chương **Streams** của mô-đun `DATABASE_ENGINE_KEY_VALUE_REDIS`. Các ví dụ sử dụng sự kiện giả lập của nền tảng học tập để liên hệ với thiết kế key, Java client, persistence, replication, clustering và chẩn đoán hiệu năng. Mục tiêu là xây dựng được một consumer group có thể khởi tạo, xử lý, phục hồi và dọn dẹp **đúng phạm vi**.

## 1. Stream, group và consumer là ba khái niệm khác nhau

Giả sử ứng dụng phát sự kiện học viên hoàn thành bài học:

```text
Stream key: edu:events:lesson-completed

Entry ID     Fields
1000-0       event=completed student_id=7  lesson_id=101
1001-0       event=completed student_id=8  lesson_id=101
1002-0       event=completed student_id=7  lesson_id=102
```

Một **Stream** có thể có nhiều **consumer group** độc lập. Trong mỗi group có nhiều **consumer** cùng chia công việc:

```mermaid
flowchart LR
    P["Producer / XADD"] --> S["Stream: lesson-completed"]
    S --> G1["Group: progress-workers"]
    S --> G2["Group: analytics-workers"]
    G1 --> C1["Consumer: worker-a"]
    G1 --> C2["Consumer: worker-b"]
    G2 --> C3["Consumer: analytics-1"]
```

| Thành phần | Trách nhiệm | Không nên nhầm với |
| --- | --- | --- |
| **Stream** | Lưu bản ghi và ID theo thứ tự; producer thêm bằng `XADD` | Queue bị xóa ngay sau khi giao |
| **Consumer group** | Theo dõi vị trí phân phối và trạng thái pending của **riêng group đó** | Một Stream mới hoặc một process Java |
| **Consumer** | Định danh một thành viên xử lý trong group | Một kết nối TCP bắt buộc hoặc một thread tự động được Redis khởi chạy |
| **PEL** | Theo dõi entry đã giao cho group nhưng chưa `XACK`, kèm chủ sở hữu và thông tin giao lại | Nơi lưu payload độc lập với Stream |

Một entry có thể được **mỗi group** nhận và xử lý theo mục đích của group đó. Nhưng **trong một group**, khi đọc các entry mới bằng `XREADGROUP ... >`, Redis phân phối chúng cho những consumer, thay vì tự gửi mỗi entry mới cho tất cả consumer.

Tên consumer là **một chuỗi định danh do ứng dụng chọn**. Redis không khởi chạy worker, không lập lịch retry nghiệp vụ, không biết trạng thái commit của PostgreSQL và không tự gọi HTTP callback. Chương trình Java vẫn phải đọc, xử lý, xác nhận, retry và giám sát.

## 2. Các nhánh lệnh XGROUP và thao tác liên quan

Cú pháp tổng quát của những lệnh quản trị chính:

```text
XGROUP CREATE key group <id | $> [MKSTREAM] [ENTRIESREAD entries-read]
XGROUP SETID key group <id | $> [ENTRIESREAD entries-read]
XGROUP CREATECONSUMER key group consumer
XGROUP DELCONSUMER key group consumer
XGROUP DESTROY key group
```

| Lệnh | Ý nghĩa | Lưu ý vận hành |
| --- | --- | --- |
| `XGROUP CREATE` | Tạo một group và vị trí bắt đầu | Phân biệt `0-0` với `$` |
| `XGROUP SETID` | Thay đổi ID cuối đã được group đánh dấu là phân phối | Có thể làm bỏ qua hoặc đọc lại lịch sử; **không tự xóa PEL** |
| `XGROUP CREATECONSUMER` | Tạo sẵn định danh consumer trong group | Không tạo process; consumer cũng có thể được tạo khi đọc |
| `XGROUP DELCONSUMER` | Xóa consumer và các pending thuộc consumer đó khỏi PEL | **Nguy cơ mất theo dõi công việc chưa ACK** |
| `XGROUP DESTROY` | Hủy group và trạng thái pending liên quan | Stream và entry gốc vẫn còn |
| `XREADGROUP` | Consumer lấy bản ghi mới hoặc đọc lại pending của chính mình | Cách dùng `>` khác với ID `0` |
| `XACK` | Xác nhận xử lý, loại ID khỏi PEL của group | **Không xóa entry khỏi Stream** |
| `XPENDING`, `XAUTOCLAIM` | Xem và nhận lại pending không được xử lý | Cần chính sách retry, idle time và idempotency |

`XGROUP` là nhóm lệnh quản trị, không phải lệnh đọc message cho worker. Group có thể được tạo và tồn tại ngay cả khi chưa có consumer nào; consumer có thể có tên trong group mà không có tiến trình nào đang chạy.

Các tính năng có mốc phiên bản cần biết: Streams/consumer group có từ Redis 5.0; `XGROUP CREATECONSUMER` và `XAUTOCLAIM` có từ Redis 6.2; tùy chọn `ENTRIESREAD` liên quan đến theo dõi lag được bổ sung ở Redis 7.0. Kiểm tra **phiên bản Redis server** và API Java client trước khi dùng.

```redis
INFO server
COMMAND INFO XGROUP
COMMAND INFO XAUTOCLAIM
```

Một câu lệnh có thể tồn tại trong server nhưng một **tùy chọn mới** của nó vẫn chưa được hỗ trợ trên phiên bản cũ. Chỉ xem phiên bản của `redis-cli` hoặc thư viện Jedis không đủ để khẳng định capability của server đang kết nối.

## 3. XGROUP CREATE: chọn đọc lịch sử hay chỉ dữ liệu mới

### 3.1. Tạo Stream có sẵn rồi tạo group

Chạy trên Redis lab riêng:

```redis
DEL lab:stream:course-events
XADD lab:stream:course-events 1000-0 event completed student_id 7 lesson_id 101
XADD lab:stream:course-events 1001-0 event completed student_id 8 lesson_id 101
XADD lab:stream:course-events 1002-0 event completed student_id 7 lesson_id 102
XLEN lab:stream:course-events
XRANGE lab:stream:course-events - +
XGROUP CREATE lab:stream:course-events progress-workers 0-0
```

Ba ID `1000-0`, `1001-0`, `1002-0` được đặt **cố định để dễ kiểm chứng**; chỉ dùng khi đã xóa key lab trước đó. Với producer thật, thường dùng `XADD key * ...` để Redis tạo ID tăng dần. `XLEN` ở đây bằng **3**.

`XGROUP CREATE ... 0-0` có nghĩa group đặt **vị trí cuối đã phân phối** tại điểm khởi đầu, để consumer có thể nhận các entry hiện còn từ đầu Stream bằng `XREADGROUP ... >`. Nó **không lập tức giao các entry**, cũng không làm chúng trở thành pending cho tới khi consumer đọc.

### 3.2. Ý nghĩa của `0-0` và `$`

| ID lúc tạo group | Hành vi cơ bản khi đọc `>` lần đầu |
| --- | --- |
| `0-0` (có thể dùng `0`) | Nhận các entry cũ hiện còn, theo thứ tự Stream |
| `$` | Bỏ qua các entry đã có tại thời điểm tạo; nhận **entry thêm sau đó** |
| ID cụ thể, ví dụ `1001-0` | Bắt đầu nhận entry có ID **lớn hơn** mốc đó |

Ví dụ riêng để tránh làm thay đổi group chính:

```redis
DEL lab:stream:only-new
XADD lab:stream:only-new 1000-0 event old
XGROUP CREATE lab:stream:only-new live-workers $
XREADGROUP GROUP live-workers consumer-a STREAMS lab:stream:only-new >
XADD lab:stream:only-new 1001-0 event new
XREADGROUP GROUP live-workers consumer-a STREAMS lab:stream:only-new >
```

Lần đọc `>` đầu **không có entry mới** nên trả nil/null; sau `XADD`, consumer nhận entry `1001-0`. Bản ghi `1000-0` vẫn nằm trong Stream, nhưng không được group `live-workers` phân phối theo chế độ “chỉ đọc từ hiện tại trở đi”.

**Cẩn thận khi dùng `$` cho một group phải xử lý backlog:** group mới sẽ không tự đọc những entry đã tồn tại. Khi cần backfill lịch sử, dùng `0-0` hoặc một ID bắt đầu được xác định rõ.

### 3.3. Tạo group khi Stream chưa tồn tại

Mặc định, tạo group trên key Stream chưa có sẽ báo lỗi. Dùng tùy chọn `MKSTREAM` nếu muốn Redis tạo Stream **rỗng** rồi tạo group:

```redis
XGROUP CREATE lab:stream:empty-stream first-workers 0-0 MKSTREAM
TYPE lab:stream:empty-stream
XLEN lab:stream:empty-stream
XINFO GROUPS lab:stream:empty-stream
```

Kết quả: `TYPE` là `stream`, `XLEN` bằng 0 và group đã tồn tại. `MKSTREAM` **không thêm một entry mẫu** và không bảo đảm rằng producer sẽ bắt đầu gửi dữ liệu.

Nếu thử `XGROUP CREATE` với tên group **đã tồn tại** trên cùng Stream, Redis báo lỗi `BUSYGROUP`; việc khởi tạo từ nhiều Java instance phải xử lý trường hợp “group đã được tạo” một cách có chủ đích, thay vì cứ xóa rồi tạo lại group khi khởi động.

## 4. Từ group đến consumer: XREADGROUP và Pending Entries List

Khi group `progress-workers` đã được tạo tại `0-0`, một tiến trình worker có thể đọc:

```redis
XREADGROUP GROUP progress-workers worker-a COUNT 2 STREAMS lab:stream:course-events >
```

Lệnh này nhận hai entry `1000-0` và `1001-0`; chúng trở thành **pending thuộc consumer `worker-a`** cho tới khi được `XACK`. Sau đó một worker khác:

```redis
XREADGROUP GROUP progress-workers worker-b COUNT 2 STREAMS lab:stream:course-events >
```

sẽ nhận entry còn lại `1002-0`. Bây giờ:

```redis
XPENDING lab:stream:course-events progress-workers
XINFO GROUPS lab:stream:course-events
XINFO CONSUMERS lab:stream:course-events progress-workers
```

`XPENDING` dạng tổng quan cho biết số pending cùng dải ID và số pending theo consumer. Trong tình huống chưa ACK entry nào, tổng pending bằng **3**; worker-a sở hữu 2, worker-b sở hữu 1. `XINFO` cung cấp thông tin group/consumer, số pending và các thống kê hữu ích để chẩn đoán.

### Ý nghĩa đặc biệt của `>`

Khi dùng:

```redis
XREADGROUP GROUP progress-workers worker-a STREAMS lab:stream:course-events >
```

`>` nghĩa là **xin những entry mới chưa được phân phối cho group**. Nó **không** tự phát lại các entry đang nằm trong PEL. Nếu cả ba entry đã được giao và producer chưa thêm entry mới, lệnh đọc với `>` trả nil/null dù `XPENDING` vẫn báo pending.

Nếu muốn **đọc lại pending do chính worker-a sở hữu**, dùng một ID lịch sử, thường là `0`:

```redis
XREADGROUP GROUP progress-workers worker-a COUNT 10 STREAMS lab:stream:course-events 0
```

Lệnh này có thể trả `1000-0` và `1001-0`, là những entry đã giao cho **worker-a** nhưng chưa ACK. Nó **không tự chuyển** pending của worker-b sang worker-a; việc nhận lại công việc từ một consumer khác cần `XCLAIM` hoặc `XAUTOCLAIM`. Đọc lại pending có thể thay đổi thống kê giao lại; không nhầm retry với tạo một entry mới trong Stream.

### Blocking read

```redis
XREADGROUP GROUP progress-workers worker-a COUNT 10 BLOCK 2000 STREAMS lab:stream:course-events >
```

`BLOCK 2000` cho phép đợi tối đa khoảng **2 giây** để có entry mới (đơn vị mili giây); hết thời gian có thể trả nil. `BLOCK 0` có nghĩa đợi vô hạn cho tới khi có dữ liệu hoặc kết nối bị ngắt. Không dùng blocking read vô hạn mà không có cơ chế shutdown, timeout, health check và reconnect phù hợp trong ứng dụng.

## 5. XACK: xác nhận xử lý, không phải xóa sự kiện

Luồng xử lý bình thường của một worker:

```mermaid
flowchart TD
    A["XREADGROUP nhận entry"] --> B["Entry được đưa vào PEL"]
    B --> C{"Xử lý nghiệp vụ thành công?"}
    C -->|"Có"| D["XACK stream group id"]
    D --> E["Gỡ pending khỏi PEL"]
    C -->|"Chưa"| F["Giữ pending để retry/reclaim"]
    E --> G["Entry vẫn nằm trong Stream nếu chưa bị trim/xóa"]
```

Trong lab:

```redis
XACK lab:stream:course-events progress-workers 1000-0
XPENDING lab:stream:course-events progress-workers
XLEN lab:stream:course-events
XRANGE lab:stream:course-events 1000-0 1000-0
```

`XACK` trả **1** nếu ID `1000-0` đang pending trong group và được xác nhận thành công. Số pending còn **2**; `XLEN` vẫn **3**, vì xác nhận không xóa bản ghi nguồn. Nếu gọi lại `XACK` với ID đã được ACK, kết quả thường là **0** (không còn entry pending tương ứng để xác nhận).

**Thứ tự thao tác nên có chủ đích:**

1. Đọc entry và giải mã payload.
2. Thực hiện tác vụ nghiệp vụ (ví dụ cập nhật tiến độ học viên vào database).
3. Chỉ `XACK` **sau khi** kết quả nghiệp vụ đáp ứng điều kiện coi là thành công.

Nếu ACK trước rồi process lỗi, Redis không còn theo dõi entry đó trong PEL, và group có thể bỏ sót công việc. Nếu process thành công nhưng worker mất kết nối trước khi ACK, entry có thể được giao lại: ứng dụng phải chịu được việc xử lý **nhiều lần**.

Redis Streams consumer group hỗ trợ cách vận hành **at-least-once khi ứng dụng có retry và ACK đúng cách**, không tự bảo đảm **exactly-once end-to-end** qua Redis và database. Nên thiết kế idempotency dựa trên Stream ID hoặc event ID nghiệp vụ, ví dụ ràng buộc unique ở database cho mỗi sự kiện đã áp dụng.

## 6. XGROUP SETID: đổi vị trí phân phối của một group

`XGROUP SETID` thay ID cuối đã được phân phối của group. Nó hữu ích khi **khôi phục, backfill hoặc chủ động bỏ qua một đoạn lịch sử**, nhưng là thao tác quản trị có rủi ro:

```text
XGROUP SETID key group 0-0
XGROUP SETID key group $
XGROUP SETID key group 1001-0
```

Diễn giải:

- `0-0`: đặt lại vị trí để các entry có ID lớn hơn 0 có thể được phân phối bằng `>`, có nguy cơ **giao lại những bản ghi trước đây**.
- `$`: di chuyển vị trí tới cuối Stream hiện tại, khiến group bỏ qua những entry chưa phân phối trước mốc đó.
- ID cụ thể: chọn điểm bắt đầu của phần lịch sử cần tiếp tục, với điều kiện người vận hành biết chính xác ý nghĩa mốc này.

Một ví dụ **trên group lab riêng**:

```redis
XGROUP CREATE lab:stream:course-events replay-test $
XINFO GROUPS lab:stream:course-events
XGROUP SETID lab:stream:course-events replay-test 0-0
XREADGROUP GROUP replay-test replay-a COUNT 10 STREAMS lab:stream:course-events >
```

Group `replay-test` bắt đầu ở cuối nên nếu không `SETID` sẽ bỏ qua ba entry lịch sử; sau `SETID 0-0` nó có thể nhận lại cả ba. Đây là **group mới độc lập**, không ảnh hưởng `progress-workers`, nhưng mỗi entry vừa giao cho `replay-test` sẽ trở thành pending của group này cho tới khi ACK hoặc hủy group.

**Đổi SETID không xóa PEL và không hoàn tác tác dụng phụ nghiệp vụ.** Nếu một group production đã có pending, reset cursor có thể tạo tình huống khó phân biệt bản ghi mới, bản ghi đã xử lý và pending cũ. Trước khi làm, phải có kế hoạch về checkpoint, trạng thái database, idempotency và cách giám sát.

Trên Redis 7.0+, tùy chọn `ENTRIESREAD` cho `CREATE`/`SETID` hỗ trợ thông tin phục vụ theo dõi lag của group trong những tình huống phù hợp. Không đặt bừa một số `ENTRIESREAD` chỉ để màn hình lag hiển thị; giá trị này cần nhất quán với vị trí logic của group.

## 7. XGROUP CREATECONSUMER: tạo danh tính, không tạo tiến trình

Một consumer có thể xuất hiện khi lần đầu gọi `XREADGROUP` với tên mới, hoặc được **tạo trước**:

```redis
XGROUP CREATECONSUMER lab:stream:course-events progress-workers worker-c
XINFO CONSUMERS lab:stream:course-events progress-workers
```

`XGROUP CREATECONSUMER` trả **1** nếu vừa tạo một consumer mới và **0** nếu consumer đó đã tồn tại. Nhưng thao tác này:

- không mở một kết nối Redis thường trực;
- không tự tạo thread, process, Kubernetes Pod hay JVM;
- không bảo đảm worker đang online hoặc có thể xử lý;
- không tự gán pending cho consumer mới;
- không đưa dữ liệu Stream vào PEL chỉ vì tên consumer xuất hiện.

Tên consumer nên phù hợp với mục tiêu khôi phục:

| Chiến lược đặt tên | Lợi ích | Rủi ro/cần kiểm soát |
| --- | --- | --- |
| Tên ổn định theo replica/instance | Instance khởi động lại có thể đọc pending của chính tên cũ | Tránh hai process không phối hợp dùng cùng tên |
| Tên tạm theo mỗi lần start | Dễ phân biệt phiên chạy | Dễ tích tụ nhiều consumer cũ và pending chưa được reclaim |
| Tên theo workload + instance ID | Dễ giám sát ai đang xử lý | Cần dọn consumer đã ngừng sau khi xử lý pending |

Không dựa vào tên consumer như khóa phân quyền hoặc danh tính đã xác thực: Redis không xác thực rằng một kết nối thực sự là “worker-c”. Quyền truy cập được quản lý ở tầng kết nối/ACL và chính sách ứng dụng.

## 8. XGROUP DELCONSUMER: xóa tên consumer cần rất thận trọng

Cú pháp:

```text
XGROUP DELCONSUMER key group consumer
```

Lệnh xóa consumer khỏi group và trả **số entry pending thuộc consumer đó tại thời điểm xóa**. Điểm nguy hiểm: những entry pending đó cũng bị **gỡ khỏi PEL**, thay vì tự chuyển sang consumer khác.

Vì vậy, **không dùng `DELCONSUMER` như cách “chuyển việc” từ worker đã chết sang worker mới**. Làm vậy có thể làm mất khả năng theo dõi những event chưa được xử lý, mặc dù bản ghi gốc vẫn còn trong Stream nếu chưa bị trim/xóa. `XREADGROUP ... >` của worker khác sẽ không tự đọc lại chúng vì vị trí phân phối của group đã tiến lên.

Thứ tự dọn worker an toàn hơn:

1. Dừng việc nhận entry mới ở consumer dự kiến rời nhóm.
2. Cho nó ACK các entry xử lý xong; với entry còn treo, dùng chiến lược retry hoặc `XAUTOCLAIM` để chuyển quyền sở hữu cho consumer sống.
3. Kiểm tra `XPENDING` và `XINFO CONSUMERS` cho consumer cũ.
4. Chỉ khi đã xác nhận chính sách xử lý pending, mới gọi `XGROUP DELCONSUMER`.

Ví dụ trong lab, sau khi `worker-a` đã xử lý và ACK mọi entry pending của nó:

```redis
XACK lab:stream:course-events progress-workers 1001-0
XGROUP DELCONSUMER lab:stream:course-events progress-workers worker-a
```

Nếu `1001-0` đúng là pending cuối của worker-a, `DELCONSUMER` trả **0**. Nếu xóa consumer khi còn pending, con số trả về là **cảnh báo số entry bị bỏ theo dõi**, không phải số công việc đã xử lý thành công.

## 9. Nhận lại pending của consumer gặp sự cố

Nếu `worker-b` nhận entry `1002-0` nhưng bị tắt trước khi ACK, entry vẫn có thể tồn tại trong **PEL**. Worker mới không thấy nó qua `XREADGROUP ... >`. Có hai nhóm công cụ:

- `XCLAIM`: nhận những ID pending **cụ thể** từ consumer khác khi đáp ứng thời gian idle tối thiểu.
- `XAUTOCLAIM` (Redis 6.2+): quét PEL theo cursor, nhận những entry đủ thời gian idle mà không phải liệt kê sẵn toàn bộ ID.

Ví dụ:

```redis
XPENDING lab:stream:course-events progress-workers
XAUTOCLAIM lab:stream:course-events progress-workers worker-c 0 0-0 COUNT 10
```

Ở đây `0` là **min-idle-time tính bằng mili giây**, còn `0-0` là **cursor bắt đầu quét PEL**; hai số này có ý nghĩa khác nhau. Với lab cô lập và sau khi worker-a đã ACK hai entry của nó, kết quả thường chứa `1002-0` và chủ sở hữu pending chuyển thành `worker-c`.

Trong môi trường thật, **không dùng min-idle-time bằng 0 một cách tùy tiện**: các worker đang xử lý bình thường cũng có thể bị “cướp” công việc, dẫn đến hai tiến trình cùng tạo tác dụng phụ. Hãy chọn ngưỡng theo thời gian xử lý p95/p99, timeout, heartbeat và chính sách retry; thực hiện reclaim sau khi xác minh worker trước có thể đã chết/chậm.

`XAUTOCLAIM` trả cursor để tiếp tục quét, danh sách entry đã claim và ở các phiên bản Redis phù hợp có thể thêm danh sách ID đã được dọn khỏi PEL vì payload Stream không còn. Nếu cursor khác `0-0` và cần quét tiếp, gọi lại với cursor trả về. **Một lệnh COUNT không có nghĩa đã kiểm tra toàn bộ PEL**.

Sau khi `worker-c` xử lý thành công:

```redis
XACK lab:stream:course-events progress-workers 1002-0
XPENDING lab:stream:course-events progress-workers
XGROUP DELCONSUMER lab:stream:course-events progress-workers worker-b
```

Khi cả `1001-0` và `1002-0` đã được ACK, pending của group bằng **0**. `DELCONSUMER ... worker-b` khi đó có thể trả **0**.

### Cẩn thận với việc xử lý lặp và lỗi nghiệp vụ

Một worker có thể hoàn thành cập nhật database rồi mất kết nối **trước** `XACK`. `XAUTOCLAIM` sẽ chuyển entry sang worker khác, có thể làm thao tác database chạy lần hai. Do đó cần:

- tạo khóa/unique constraint cho event ID đã xử lý;
- bảo đảm handler idempotent hoặc áp dụng logic bù trừ phù hợp;
- tách lỗi tạm thời và lỗi dữ liệu không thể xử lý;
- có giới hạn retry và nơi ghi nhận sự kiện thất bại (dead-letter workflow theo thiết kế);
- chỉ ACK khi sự kiện đã được xử lý hoặc đã được chuyển sang một quy trình xử lý lỗi bền vững.

Redis consumer group không tự cung cấp dead-letter queue và không có chính sách số lần retry mặc định cho từng loại lỗi nghiệp vụ.

## 10. XGROUP DESTROY: kết thúc group nhưng vẫn giữ Stream

Cú pháp:

```redis
XGROUP DESTROY lab:stream:course-events replay-test
```

`XGROUP DESTROY` trả **1** nếu group tồn tại và được hủy; **0** nếu group không tồn tại. Nó xóa metadata của group, consumer và thông tin pending của group đó, **không xóa key Stream hoặc các entry đang được lưu trong Stream**.

```redis
XINFO GROUPS lab:stream:course-events
XLEN lab:stream:course-events
XRANGE lab:stream:course-events - +
```

Nếu trước đó đã tạo group `replay-test`, sau khi hủy nó không còn trong `XINFO GROUPS`, nhưng `XLEN` của Stream vẫn **3**, trừ khi có thao tác trim/xóa khác.

Muốn dùng lại tên group đã hủy, cần `XGROUP CREATE` lại và chọn ID bắt đầu phù hợp. Không gọi `DESTROY` để “sửa lag cho đẹp” hoặc dọn consumer chết: nó loại bỏ **trạng thái theo dõi công việc của cả group**, nên có thể dẫn đến bỏ sót hoặc xử lý lại event tùy cách tạo lại.

Vòng đời đầy đủ có thể tóm tắt:

```mermaid
flowchart TD
    A["Stream chưa có group"] -->|"XGROUP CREATE"| B["Group tồn tại, có checkpoint"]
    B -->|"CREATECONSUMER hoặc XREADGROUP"| C["Consumer tồn tại"]
    C -->|"XREADGROUP ... >"| D["Entry được giao và vào PEL"]
    D -->|"XACK sau xử lý"| E["Pending được xác nhận"]
    D -->|"Worker lỗi"| F["Pending bị treo"]
    F -->|"XAUTOCLAIM/XCLAIM"| D
    E -->|"Tiếp tục đọc"| C
    C -->|"DELCONSUMER khi đã dọn pending"| B
    B -->|"XGROUP DESTROY"| G["Group bị hủy, Stream còn"]
```

## 11. Nhiều group trên cùng Stream: fan-out theo nhóm, chia việc trong nhóm

Giả sử cùng một sự kiện hoàn thành bài học cần cập nhật **tiến độ** và **thống kê**. Thay vì một group duy nhất phải gửi kết quả cho hai hệ thống, tạo hai group:

```redis
XGROUP CREATE lab:stream:course-events analytics-workers 0-0
XREADGROUP GROUP analytics-workers analytics-1 COUNT 10 STREAMS lab:stream:course-events >
XINFO GROUPS lab:stream:course-events
```

`analytics-workers` đọc từ đầu Stream hiện còn, **độc lập** với `progress-workers`. Cả hai group có thể có pending riêng cho cùng ID; ACK ở group này **không** ACK hộ group kia.

| Trường hợp | Hành vi |
| --- | --- |
| Hai consumer trong **cùng** group dùng `>` | Những entry mới được phân chia theo các lần đọc, không tự phát đồng thời cho tất cả |
| Hai **group** khác nhau | Mỗi group có tiến độ riêng và có thể nhận cùng entry |
| Group A ACK ID `1000-0` | PEL của group B không bị ảnh hưởng |
| Xóa group A | Group B và Stream vẫn tồn tại |
| Xóa chính Stream key | Không còn entry và cũng không còn các group gắn với key đó |

Một group thường đại diện **một mục đích xử lý**. Không tạo group mới theo mỗi request HTTP hoặc mỗi lần ứng dụng restart, vì group/consumer và các cấu trúc pending tốn tài nguyên, phải được quản lý vòng đời và có nguy cơ giữ backlog.

## 12. Giám sát group: XINFO, XPENDING và lag

Một consumer chạy bình thường chưa chắc đã có dữ liệu được xử lý đúng. Cần quan sát nhiều chỉ số khác nhau:

```redis
XINFO STREAM lab:stream:course-events
XINFO GROUPS lab:stream:course-events
XINFO CONSUMERS lab:stream:course-events progress-workers
XPENDING lab:stream:course-events progress-workers
XPENDING lab:stream:course-events progress-workers - + 10
```

| Chỉ số | Giải thích | Tín hiệu cần điều tra |
| --- | --- | --- |
| `XLEN` | Số entry **hiện còn** trong Stream | Stream tăng không giới hạn |
| `last-delivered-id` | Mốc phân phối cuối của group | Group đứng yên dù producer thêm dữ liệu |
| `pending` | Số entry đã giao nhưng chưa ACK | Tích tụ, worker lỗi/chậm hoặc không ACK |
| `lag` (khi có) | Ước lượng số entry còn chưa giao cho group | Backlog mới tăng nhanh |
| Consumer `pending` | Pending hiện thuộc từng consumer | Một worker giữ quá nhiều entry |
| Consumer `idle` / `inactive` | Thời gian theo định nghĩa phiên bản Redis | Worker không hoạt động hoặc không tương tác có ích |

**`lag` khác `pending`**. Một group có thể có `lag = 0` nhưng vẫn nhiều pending: mọi entry đã **được giao** nhưng chưa được **xử lý xong**. Ngược lại, group có lag cao nhưng pending thấp khi worker chưa đọc kịp.

Từ Redis 7.0, server có thêm thông tin để theo dõi lag chính xác hơn trong các tình huống được hỗ trợ. Nếu group bắt đầu ở ID tùy ý, Stream bị trim/xóa hoặc lịch sử khiến server không xác định được số entry logic đã đọc, `lag` có thể là **null** thay vì số 0. Không biến `null` thành 0 trong dashboard như thể “không có backlog”.

Lệnh `XPENDING ... - + 10` trả tối đa 10 mục pending chi tiết, bao gồm ID, consumer sở hữu, thời gian idle và số lần giao. Với PEL lớn, hãy phân trang và dùng bộ lọc phù hợp thay vì yêu cầu quá nhiều bản ghi trong một lần.

**Thời gian idle của consumer:** semantics của các trường `idle` và `inactive` thay đổi theo phiên bản Redis, đặc biệt từ Redis 7.2. Cần đọc theo đúng server đang triển khai; đừng chỉ suy từ một trường idle rằng tiến trình JVM chắc chắn đã chết.

## 13. Retention, TTL và những entry pending đã mất payload

Việc giữ entry trong Stream và việc group theo dõi ACK là **hai việc khác nhau**:

- `XACK` xóa trạng thái pending khỏi PEL, **không xóa dữ liệu Stream**.
- `XDEL` hoặc `XTRIM` xóa/trim entry trong Stream theo chính sách; chúng có thể tác động đến bản ghi **vẫn pending** của group.
- `EXPIRE stream-key seconds` hoặc `DEL stream-key` có thể khiến **cả Stream lẫn group** biến mất.
- Một Stream có thể bị giới hạn độ dài bằng `XADD ... MAXLEN ~ N` hoặc `XTRIM`; không nên mặc định trimming bảo vệ an toàn mọi pending.

Ví dụ giới hạn gần đúng số entry:

```redis
XADD lab:stream:retention MAXLEN ~ 1000 * event sample student_id 7
XLEN lab:stream:retention
```

`~` cho phép Redis trim **xấp xỉ**, có thể giữ nhiều hơn ngưỡng một thời gian để tối ưu. Khi payload của một ID pending đã bị trim hoặc xóa, worker có thể không còn đủ dữ liệu để xử lý lại event đó. Những công cụ claim có thể phát hiện entry PEL không còn payload và dọn metadata cũ, nhưng **không phục hồi nội dung sự kiện đã mất**.

Khi thiết kế retention, cần trả lời:

1. Thời gian xử lý/retry tối đa là bao nhiêu?
2. Một consumer có thể offline bao lâu?
3. Có group nào chậm hơn các group còn lại không?
4. Sau khi entry bị xóa, dữ liệu nguồn có thể tái tạo lại sự kiện không?
5. Có cần archive/audit ngoài Redis hay không?

Không chọn `MAXLEN` rất nhỏ chỉ vì muốn giảm RAM nếu backlog hoặc pending có thể bị mất nội dung trước khi consumer kịp xử lý. Dùng Redis persistence, replica và chính sách backup phù hợp với yêu cầu; không coi Stream là kho lưu giữ vĩnh viễn hoặc bảo đảm không mất dữ liệu ở mọi kiểu sự cố.

## 14. Redis Cluster, vận hành Java và điểm nghẽn

### Một group thuộc về một Stream key

Các lệnh `XGROUP`, `XREADGROUP` một Stream, `XPENDING` và `XACK` đều thao tác trên Stream key. Trong Redis Cluster, key nằm tại một **hash slot**; các consumer của group không tự khiến **một Stream key phân tán trên nhiều shard**. Nếu workload rất lớn, cần cân nhắc chia thành nhiều Stream theo khóa học, tenant, phân vùng hoặc loại sự kiện; việc chia đó cũng tăng công sức quản lý group, thứ tự và tổng hợp kết quả.

Nếu `XREADGROUP` đọc **nhiều stream trong một lần gọi**, các key có thể phải thỏa ràng buộc cùng slot trong Cluster. Khi thực hành, bắt đầu với **một Stream key** để tránh nhầm giới hạn của multi-key command.

### Luồng worker Java đề xuất

Một vòng xử lý của Jedis/Lettuce/Spring Data Redis có thể được thiết kế như sau (pseudocode, **không phải mã Java có thể biên dịch nguyên xi**):

```java
// Trước vòng xử lý: tạo group một lần bằng migration/init.
// Nếu đã có group, xử lý BUSYGROUP như trạng thái kỳ vọng.

while (running) {
    // XREADGROUP GROUP progress-workers worker-a COUNT 20 BLOCK 2000
    //   STREAMS lab:stream:course-events >
    var entries = redis.readNew(group, consumer, streamKey, 20, 2000);

    for (var entry : entries) {
        try {
            // Kiểm tra idempotency theo eventId / streamEntryId.
            // Chỉ commit nghiệp vụ khi chưa xử lý sự kiện này.
            businessHandler.applyOnce(entry);

            // XACK sau khi commit/ghi nhận thành công.
            redis.ack(streamKey, group, entry.id());
        } catch (TransientException error) {
            // Chưa ACK: giữ pending để retry/reclaim có kiểm soát.
            metrics.recordFailure(entry.id(), error);
        }
    }
}
```

Khi startup, ứng dụng cần:

- khởi tạo group bằng migration/deployment một lần hoặc xử lý trường hợp `BUSYGROUP` nếu nhiều instance tranh nhau tạo;
- chọn tên consumer ổn định phù hợp khả năng resume pending của chính nó;
- khôi phục các pending cũ **trước hoặc song song có kiểm soát** với việc chỉ đọc entry mới;
- định kỳ xác định pending quá lâu để reclaim bằng ngưỡng idle thích hợp;
- xử lý `nil` khi blocking read timeout và cơ chế đóng kết nối gọn gàng khi dừng;
- giám sát tỉ lệ xử lý thành công, thời gian ACK, lag, PEL, retry, bộ nhớ và failover.

Không giả định client Java tự áp dụng exactly-once chỉ vì dùng consumer group. Trên một event ghi tiến độ học viên, xử lý lặp có thể khiến cộng điểm hai lần; ràng buộc idempotency phải nằm ở thiết kế handler và hệ thống dữ liệu có thẩm quyền.

## 15. Lab hoàn chỉnh: khởi tạo, xử lý, reclaim và dọn group

Các lệnh sau dành cho **Redis riêng để thực hành**. Không chạy `XGROUP DESTROY`, `DELCONSUMER` hoặc `DEL` trên Stream production đang có consumer thật. Ví dụ Docker không publish Redis ra host:

```bash
docker pull redis:7.4
docker run --name redis-stream-group-lab --rm -d redis:7.4
docker exec redis-stream-group-lab redis-cli PING
docker exec -it redis-stream-group-lab redis-cli
```

Sau lệnh cuối, các đoạn `redis` bên dưới được nhập trực tiếp trong `redis-cli` tương tác. Nếu tên container đã tồn tại, xác minh thuộc quyền sở hữu lab trước khi dừng hoặc thay đổi.

### Bước A — Chuẩn bị Stream và group

```redis
DEL lab:stream:exercise:jobs
XADD lab:stream:exercise:jobs 2000-0 task update_progress student_id 7
XADD lab:stream:exercise:jobs 2001-0 task update_progress student_id 8
XADD lab:stream:exercise:jobs 2002-0 task send_notification student_id 7
XLEN lab:stream:exercise:jobs
XGROUP CREATE lab:stream:exercise:jobs job-workers 0-0
XINFO GROUPS lab:stream:exercise:jobs
```

`XLEN` là **3**. Group có thể được tạo dù chưa có consumer; chưa có pending nào trước khi có lệnh đọc.

### Bước B — Phân phối entry cho hai consumer

```redis
XREADGROUP GROUP job-workers worker-a COUNT 2 STREAMS lab:stream:exercise:jobs >
XREADGROUP GROUP job-workers worker-b COUNT 2 STREAMS lab:stream:exercise:jobs >
XPENDING lab:stream:exercise:jobs job-workers
```

Worker-a nhận **2000-0, 2001-0**; worker-b nhận **2002-0**. Trước ACK, PEL của group có **3** entry.

### Bước C — ACK một entry, đọc lại pending của chính worker

```redis
XACK lab:stream:exercise:jobs job-workers 2000-0
XREADGROUP GROUP job-workers worker-a COUNT 10 STREAMS lab:stream:exercise:jobs 0
XPENDING lab:stream:exercise:jobs job-workers
```

Worker-a đọc lại pending `2001-0`; `2000-0` đã ACK không còn pending. Tổng pending vẫn **2**, gồm `2001-0` của worker-a và `2002-0` của worker-b.

### Bước D — Claim lại công việc và ACK

Trong lab, mô phỏng worker-b đã ngừng và worker-c nhận lại pending:

```redis
XACK lab:stream:exercise:jobs job-workers 2001-0
XAUTOCLAIM lab:stream:exercise:jobs job-workers worker-c 0 0-0 COUNT 10
XPENDING lab:stream:exercise:jobs job-workers
XACK lab:stream:exercise:jobs job-workers 2002-0
XPENDING lab:stream:exercise:jobs job-workers
```

Vì `2001-0` đã ACK, `XAUTOCLAIM` chỉ còn entry `2002-0` đủ điều kiện claim. Dùng idle time **0** chỉ để lab có thể tái hiện ngay; trên production phải dùng ngưỡng hợp lý để không claim công việc đang được worker khác xử lý. Sau `XACK` cuối, tổng pending bằng **0**.

### Bước E — Dọn consumer và group, xác minh Stream vẫn còn

```redis
XGROUP DELCONSUMER lab:stream:exercise:jobs job-workers worker-a
XGROUP DELCONSUMER lab:stream:exercise:jobs job-workers worker-b
XGROUP DELCONSUMER lab:stream:exercise:jobs job-workers worker-c
XGROUP DESTROY lab:stream:exercise:jobs job-workers
XLEN lab:stream:exercise:jobs
XRANGE lab:stream:exercise:jobs - +
```

Khi PEL đã bằng 0, `DELCONSUMER` chỉ xóa metadata consumer; mỗi lần gọi với consumer tồn tại sẽ trả **0 pending**. `DESTROY` hủy group nhưng `XLEN` vẫn **3**.

Cuối cùng, chỉ xóa những key của bài lab:

```redis
UNLINK lab:stream:course-events lab:stream:only-new lab:stream:empty-stream lab:stream:retention lab:stream:exercise:jobs
```

`UNLINK` trả số key thực sự được gỡ; có thể ít hơn tên khóa liệt kê nếu bạn chỉ chạy một phần lab. Không dùng `FLUSHALL`/`FLUSHDB` trên Redis chia sẻ. Thoát CLI bằng `exit`; từ terminal host có thể chạy `docker stop redis-stream-group-lab` cho container lab đã tạo.

## 16. Sự cố thường gặp khi vận hành group

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra hoặc xử lý |
| --- | --- | --- |
| `XGROUP CREATE` báo `BUSYGROUP` | Group đã tồn tại | `XINFO GROUPS`; không xóa/tạo lại trong startup bình thường |
| `XGROUP CREATE` báo key không tồn tại | Stream chưa được tạo | Dùng `MKSTREAM` hoặc tạo Stream theo quy trình |
| `XREADGROUP` báo `NOGROUP` | Sai Stream key/group hoặc key bị xóa/hết TTL | Kiểm tra `TYPE`, `EXISTS`, `XINFO GROUPS` |
| `XREADGROUP ... >` trả nil nhưng `XPENDING` lớn | Không còn entry **mới**; nhiều entry đã giao chưa ACK | Đọc pending của chính consumer hoặc reclaim đúng chủ sở hữu |
| Worker khác không nhận pending của worker chết | `>` không tự chuyển PEL | `XPENDING` rồi `XAUTOCLAIM`/`XCLAIM` theo ngưỡng idle |
| Pending mất theo dõi sau khi dọn consumer | `DELCONSUMER` lúc còn pending | Không dùng DELCONSUMER để reclaim; phục hồi từ nguồn nếu cần |
| `XACK` trả 0 | ID không pending trong group, đã ACK hoặc group sai | Kiểm tra ID, group và `XPENDING` |
| `lag` là null | Tracking không xác định do ID/history/trim | Không ép null thành 0; xem `XINFO`, `XPENDING` và checkpoint |
| Entry được xử lý hai lần | Crash sau commit trước ACK hoặc claim quá sớm | Idempotency, ngưỡng idle, retry/backoff và unique event ID |
| Entry pending nhưng payload đã biến mất | `XTRIM`/`XDEL` khi còn pending | Xem retention, khôi phục từ nguồn và điều chỉnh trim |
| Group mới không đọc lịch sử | Tạo tại `$` | Chọn `0-0` khi chủ đích backfill |
| Worker restart tạo nhiều tên consumer | Tên ngẫu nhiên theo lần start | Chính sách naming và dọn metadata có kiểm soát |
| Stream tăng RAM không ngừng | Producer nhanh hơn consumer, thiếu retention | `XLEN`, `INFO memory`, lag/PEL, capacity planning |
| Lệnh trên Stream báo `WRONGTYPE` | Key bị dùng để lưu String/Hash khác | `TYPE key`, rà soát quy ước key |

**Lưu ý cuối:** `XGROUP` quản lý **tiến độ giao việc và ownership**, không tự bảo đảm nghiệp vụ đã được commit hay sự kiện sẽ tồn tại mãi mãi. Một quy trình đáng tin cần nhóm đúng, ACK đúng, reclaim có chính sách, xử lý lặp an toàn, retention phù hợp và đo lường liên tục.

## 17. Bài tập và câu hỏi tự kiểm tra

1. Stream có 100 entry. Khi tạo group tại `0-0` so với `$`, consumer mới đọc `>` sẽ nhìn thấy những entry nào?
2. Tại sao `XGROUP CREATE ... MKSTREAM` không có nghĩa đã có dữ liệu để worker xử lý?
3. Một group có hai consumer A và B. A đọc ID `1000-0`, B đọc `1001-0`. `XACK` của A có xóa entry khỏi Stream hay không? Nó tác động gì tới PEL của B?
4. Sau khi cả ba entry đã được giao, `XREADGROUP ... >` có thể trả nil nhưng `XPENDING` vẫn bằng 3. Điều này có mâu thuẫn không?
5. `XREADGROUP ... 0` đọc lại pending của ai? Vì sao nó không thay thế `XAUTOCLAIM` khi muốn nhận việc của consumer khác?
6. Điều gì có thể xảy ra nếu worker đã commit database rồi chết trước `XACK`? Thiết kế idempotency dựa vào Stream ID/event ID thế nào?
7. `XGROUP SETID ... $` trên group đang tồn backlog có nguy cơ gì? Vì sao không nên dùng để “reset nhanh” dashboard?
8. Vì sao `XGROUP DELCONSUMER` khi consumer còn 20 pending là hành động nguy hiểm? Muốn chuyển việc, cần làm gì trước?
9. `XGROUP DESTROY` khác `DEL stream-key` ở điểm nào? Sau DESTROY, `XRANGE` có còn đọc được event không?
10. Tại sao `lag = 0` không bảo đảm đã xử lý xong? Khi nào `lag` có thể null?
11. Nếu Stream thường xuyên `XTRIM` nhưng consumer offline dài ngày, có rủi ro gì cho pending và khả năng recovery?
12. Trong Redis Cluster, việc tăng số consumer trên cùng một Stream có phân tán chính Stream sang nhiều shard không? Nếu không, nên cân nhắc phương án chia tải nào?

**Ghi nhớ:** `XGROUP CREATE` tạo nhóm tại **`0-0` (đọc lịch sử)** hoặc **`$` (đọc dữ liệu mới)**; `XGROUP SETID` đổi checkpoint và phải dùng rất thận trọng; `CREATECONSUMER` tạo danh tính consumer chứ không tạo worker; `DELCONSUMER` có thể **làm mất pending khỏi PEL**; `DESTROY` hủy group nhưng **không xóa entry Stream**. `XREADGROUP ... >` lấy entry mới, `XACK` xác nhận bằng cách gỡ pending, còn `XPENDING`/`XAUTOCLAIM` giúp giám sát và phục hồi công việc chưa hoàn tất. Consumer group chỉ là nền tảng phân phối: xử lý **ít nhất một lần**, idempotency, retention, durability và quan sát mới quyết định độ tin cậy của hệ thống.
