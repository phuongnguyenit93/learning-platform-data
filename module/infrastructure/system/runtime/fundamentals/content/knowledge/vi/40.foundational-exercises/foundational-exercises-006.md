# Quan sát tài nguyên mở và đối chiếu trước sau khi kết thúc công việc

Một operation có thể mở file, tạo socket, lấy connection từ pool, đăng ký timer, tạo thread, subscribe vào event stream hoặc sinh file tạm. Những tài nguyên này cần được giải phóng khi công việc kết thúc, trừ khi chúng được chuyển quyền sở hữu hoặc được giữ lại có chủ đích. Nếu một đường lỗi bỏ qua cleanup, số lượng tài nguyên còn mở có thể tăng dần qua mỗi lần chạy, làm process cạn file descriptor, connection, thread hoặc dung lượng lưu trữ.

Bài thực hành này dùng phương pháp **chụp trạng thái tài nguyên trước và sau một workload**. Ta ghi nhận baseline, chạy một công việc có phạm vi rõ, yêu cầu công việc kết thúc hoặc bị hủy, đợi các bước cleanup hoàn tất, rồi chụp lại trạng thái. Sau đó so sánh số lượng và danh tính tài nguyên theo từng loại. Một chênh lệch dương là tín hiệu cần điều tra, chưa tự động chứng minh có leak: pool, cache, runtime initialization hoặc tài nguyên được chuyển ownership có thể được giữ lại hợp lệ.

Bài học thuộc chương **Thực hành nền tảng** của **RUNTIME_FUNDAMENTALS**. Runtime ở đây là runtime của chương trình và phần mềm nói chung, không gắn riêng với một ngôn ngữ lập trình. Các bước áp dụng cho process, service, worker, job nền, event loop, thread pool, container và VM; công cụ quan sát cụ thể phụ thuộc hệ điều hành và runtime.

## 1. Mục tiêu thực hành

Sau bài này, người học có thể:

- Xác định những loại tài nguyên mà một operation có thể mở hoặc giữ.
- Chụp baseline sau khi process đã khởi tạo ổn định.
- Kết thúc hoặc hủy workload và chờ operation thực sự đi tới trạng thái terminal.
- Chụp trạng thái sau cleanup và tính delta theo từng loại tài nguyên.
- Phân biệt tài nguyên đã được giải phóng, tài nguyên được giữ lại có chủ đích và tài nguyên có dấu hiệu bị rò rỉ.
- Lặp lại workload để nhận biết xu hướng tăng dần.
- Ghi bằng chứng đủ để người khác tái hiện và kiểm tra kết luận.

Kết quả mong đợi không chỉ là một con số “trước” và “sau”. Cần biết tài nguyên nào thay đổi, thuộc owner nào, thay đổi ở phạm vi nào và có lý do hợp lệ để tồn tại sau operation hay không.

## 2. Tài nguyên nào cần quan sát?

Tài nguyên mở (open resource) là handle, object hoặc registration cho phép process sử dụng một khả năng bên ngoài hoặc một thành phần được quản lý. Các loại thường gặp:

| Loại tài nguyên | Ví dụ | Dấu hiệu cần quan sát |
| --- | --- | --- |
| File handle / file descriptor | File đọc/ghi, log file, pipe | Số handle, đường dẫn, owner |
| Socket | TCP, UDP, Unix domain socket | Connection state, local/remote endpoint |
| Connection | Database, broker, cache, HTTP pool | Active/idle/pending, pool owner |
| Thread / worker | OS thread, worker thread | Số lượng, trạng thái, task đang giữ |
| Process / child process | Process con, helper tool | PID, parent PID, exit state |
| Timer / scheduled callback | Timer, periodic task | Registration count, callback owner |
| Subscription / listener | Event subscription, message consumer | Subscription ID, source, dispose state |
| Queue item / pending task | Job đang chờ, future chưa hoàn tất | Queue depth, task age, owner |
| Temporary file | Upload staging, scratch output | Path, size, cleanup status |
| Memory mapping | Mapped file, shared memory | Mapping count, address/range nếu có |
| Lock / synchronization object | Mutex, semaphore, event | Owner, waiter count, lifetime |

Không phải mọi loại đều có thể đếm bằng một công cụ duy nhất. OS có thể nhìn thấy file descriptor và socket; runtime có thể cung cấp số timer hoặc task; ứng dụng cần tự ghi nhận subscription và connection pool ownership.

### 2.1. Open, active và allocated là các trạng thái khác nhau

- **Open:** tài nguyên đã được tạo và chưa đóng.
- **Active/in use:** tài nguyên đang được sử dụng tại thời điểm đo.
- **Idle/pooled:** tài nguyên đang được giữ để tái sử dụng nhưng hiện không bận.
- **Pending:** operation đã được đăng ký nhưng chưa hoàn tất.
- **Allocated/reserved:** vùng hoặc capacity đã được cấp, có thể chưa được dùng.

Ví dụ connection pool có thể giữ 20 connection mở, trong đó chỉ 3 connection active và 17 idle. Chỉ nhìn số connection mở sẽ không cho biết pool đang bận hay có connection bị giữ ngoài dự kiến.

### 2.2. Không đồng nhất mọi tài nguyên với memory

Memory usage có thể tăng do cache hoặc heap; file descriptor count có thể ổn định. Ngược lại, process có thể cạn socket dù RAM còn nhiều. Cần đo đúng loại tài nguyên liên quan tới triệu chứng.

## 3. Nguyên tắc so sánh trước và sau

Ta quan tâm tới chênh lệch theo từng nhóm:

\[
\Delta R = R_{after} - R_{before}
\]

Trong đó:

- \(R_{before}\): số lượng hoặc trạng thái tài nguyên trước workload.
- \(R_{after}\): số lượng hoặc trạng thái sau khi workload đã kết thúc và cleanup hoàn tất.
- \(\Delta R\): mức thay đổi cần được giải thích.

Ví dụ, process có 18 file descriptor trước khi chạy, và có 18 sau khi cleanup: delta bằng 0. Nếu có 21 sau cleanup, delta là +3. Ba handle còn lại có thể là tài nguyên hợp lệ được cache hoặc cũng có thể là handle bị quên đóng; cần xem danh tính và owner.

### 3.1. So sánh cùng phạm vi

Snapshot trước và sau phải thuộc cùng phạm vi:

- Cùng process hoặc cùng tập process.
- Cùng container/VM nếu đo ở cấp đó.
- Cùng nhóm resource.
- Cùng bộ lọc và cách đếm.
- Cùng điều kiện workload nền nếu có thể.

Không so số socket của một process với số socket toàn host rồi diễn giải delta như thể cùng một đối tượng.

### 3.2. Giữ nguyên phương pháp đo

Nếu snapshot trước dùng OS handle count còn snapshot sau dùng application pool count, hai số không tương đương. Ghi rõ nguồn, đơn vị, filter, thời điểm và cách lấy số liệu.

### 3.3. Một delta dương chưa đủ kết luận leak

Một lần chạy có thể tạo cache, mở log file lần đầu, khởi động worker hoặc khởi tạo kết nối dùng chung. Nếu các tài nguyên này được giữ lại theo thiết kế và không tăng vô hạn, đó có thể là trạng thái bình thường.

Điều cần tìm là tài nguyên không còn owner hợp lệ, không được release theo lifecycle, hoặc tăng theo số lần chạy mà không có giới hạn/eviction.

### 3.4. Luồng thực hành tổng quát

~~~mermaid
flowchart TD
    A["Khởi động và warm-up"] --> B["Chụp baseline"]
    B --> C["Chạy workload"]
    C --> D["Chụp snapshot during / peak"]
    D --> E["Ngừng nhận thêm work"]
    E --> F["Drain hoặc gửi cancellation"]
    F --> G["Đợi task, I/O và cleanup terminal"]
    G --> H["Chụp snapshot after"]
    H --> I["So sánh count và identity"]
    I --> J{"Có resource còn lại?"}
    J -->|"Không"| K["Lặp lại success / failure / cancel"]
    J -->|"Có"| L["Kiểm tra owner và retention policy"]
    L --> M{"Có owner hợp lệ và giới hạn?"}
    M -->|"Có"| N["Theo dõi ổn định qua nhiều lần chạy"]
    M -->|"Không"| O["Điều tra lifecycle và cleanup"]
    N --> K
~~~

## 4. Chuẩn bị workload có ranh giới rõ

Chọn một công việc đủ nhỏ để có thể xác định lúc bắt đầu và lúc kết thúc. Ví dụ:

- Đọc một file rồi đóng file.
- Gửi một request tới endpoint thử nghiệm.
- Lấy connection, chạy query, rồi trả connection về pool.
- Tạo một subscription, nhận message rồi unsubscribe.
- Tạo một worker task rồi đợi task kết thúc.
- Tạo file tạm, ghi dữ liệu rồi xóa file.

Workload nên có operation ID hoặc marker để nối log, trace và snapshot với cùng một lần chạy.

### 4.1. Xác định tài nguyên dự kiến

Trước khi chạy, viết ra tài nguyên nào workload sẽ sử dụng và trạng thái mong đợi sau khi hoàn tất:

| Tài nguyên | Trong lúc chạy | Sau khi hoàn tất |
| --- | --- | --- |
| Input file handle | Mở | Đóng |
| Database connection | Active hoặc borrowed | Trả về pool |
| Temporary file | Tồn tại | Xóa hoặc chuyển ownership |
| Worker task | Active | Terminal |
| Event subscription | Registered | Unregistered |
| Timer riêng của operation | Active | Cancelled/disposed |

Nếu một tài nguyên được phép tồn tại sau operation, ghi rõ owner mới và lý do giữ lại.

### 4.2. Không dùng workload có side effect ngoài kiểm soát

Dùng dữ liệu thử nghiệm và dependency có thể kiểm soát. Nếu operation ghi dữ liệu, gửi message hoặc tạo tài nguyên bên ngoài, xác định trước cách cleanup và tránh retry gây side effect trùng.

## 5. Bước 1 — Khởi động và làm nóng môi trường

Khởi động process hoặc service bằng cấu hình sẽ dùng trong thực hành. Chờ các bước initialization cần thiết:

- Runtime khởi tạo.
- Log và telemetry provider mở.
- Worker pool được tạo.
- Connection pool có thể tạo connection ban đầu.
- Cache hoặc module được nạp.
- Health/readiness check hoàn tất.

Nếu đo baseline ngay lúc startup, các tài nguyên khởi tạo trễ có thể bị nhầm là tài nguyên do workload tạo ra.

### 5.1. Chọn baseline phù hợp

Có thể dùng hai baseline:

- **Startup baseline:** ngay sau khi process khởi động; hữu ích để xem chi phí khởi tạo.
- **Steady-state baseline:** sau warm-up và khi workload nền đã ổn định; phù hợp để so sánh một operation riêng.

Với bài thực hành này, ưu tiên steady-state baseline. Ghi rõ nếu dùng baseline khác.

### 5.2. Kiểm tra process identity

Ghi process ID, instance/container ID, runtime version, build ID và thời điểm. Nếu service có nhiều replica, chọn một replica hoặc xác định cách nhóm dữ liệu để không trộn lẫn tài nguyên giữa các process.

## 6. Bước 2 — Chụp snapshot trước workload

Ghi lại trạng thái theo từng loại tài nguyên đã chọn. Ví dụ bảng baseline:

| Loại | Before | Ghi chú |
| --- | ---: | --- |
| File descriptor/handle | 24 | Cùng một process |
| Socket | 5 | Bao gồm listener và outbound |
| Database connection | 8 | 2 active, 6 idle |
| Thread | 14 | Worker pool đã warm-up |
| Timer/subscription của operation | 0 | Chưa bắt đầu workload |
| Temporary file của operation | 0 | Thư mục staging sạch |

Đây là số liệu minh họa, không phải ngưỡng chuẩn cho mọi runtime.

### 6.1. Ghi cả danh tính khi có thể

Ngoài tổng số, ghi:

- File path hoặc handle identity.
- Socket endpoint và state.
- Connection pool và connection state.
- Thread ID/name và stack nếu cần.
- Timer/subscription ID.
- Temporary file path.
- Owner hoặc operation ID.

Danh tính giúp xác định tài nguyên nào còn tồn tại sau cleanup. Chỉ đếm tổng có thể bỏ qua trường hợp một handle cũ bị leak trong khi một handle mới được mở và đóng.

### 6.2. Chụp nhiều lần nếu nền có dao động

Nếu service có health check, telemetry flush hoặc background refresh, lấy vài snapshot baseline cách nhau một khoảng ngắn. Xác định khoảng dao động bình thường trước khi chạy workload.

## 7. Bước 3 — Chạy workload và quan sát tài nguyên đang mở

Ghi thời điểm bắt đầu và operation ID. Trong lúc workload chạy, quan sát:

- Tài nguyên nào được tạo.
- Tài nguyên nào chuyển sang active.
- Tài nguyên nào được lấy từ pool.
- Task/thread nào đang sở hữu hoặc sử dụng resource.
- Có queue hoặc pending operation phát sinh không.

Snapshot giữa workload hữu ích để hiểu peak usage, nhưng không dùng nó làm snapshot “sau” trong phép so sánh lifecycle.

### 7.1. Snapshot trong lúc chạy

Ví dụ:

| Loại | Before | During | Diễn giải |
| --- | ---: | ---: | --- |
| File handle | 24 | 25 | Một input file được mở |
| Socket | 5 | 5 | Dùng connection có sẵn |
| Database connection active | 2 | 3 | Một connection được borrow |
| Thread | 14 | 14 | Worker có sẵn nhận task |
| Temporary file | 0 | 1 | Tạo file staging |

Snapshot giữa workload cho thấy tài nguyên có được sử dụng như dự kiến hay không. Nó không cho biết tài nguyên có được giải phóng sau đó hay không.

### 7.2. Theo dõi peak usage riêng

Một resource có thể được mở rồi đóng trước snapshot cuối. Vì vậy before/after không đo được peak. Nếu cần capacity planning, ghi peak count hoặc event create/close trong suốt operation.

## 8. Bước 4 — Kết thúc hoặc hủy workload đúng cách

Kết thúc workload theo đường chạy bình thường trước:

1. Ngừng phát thêm input.
2. Đợi operation xử lý phần việc đã nhận.
3. Đợi child task hoàn tất.
4. Đợi I/O completion hoặc cancellation acknowledgement.
5. Chạy cleanup và release resource.
6. Xác nhận operation đã đạt terminal state.

Nếu bài kiểm tra cancellation, gửi cancellation theo API và xác nhận operation thực sự kết thúc. Caller timeout hoặc nhận được phản hồi “cancel request accepted” chưa chứng minh worker đã dừng.

### 8.1. Chờ quiescence

Quiescence là trạng thái không còn hoạt động thuộc workload đang tiếp tục tạo hoặc sử dụng tài nguyên. Tùy hệ thống, cần chờ:

- Queue của operation đã rỗng.
- Worker task đã terminal.
- Async I/O đã complete/cancelled.
- Callback cleanup đã chạy.
- Transaction đã commit/rollback.
- Subscription và timer đã dispose.
- File flush/close đã hoàn tất.

Đặt deadline cho bước chờ. Nếu hết deadline mà vẫn còn hoạt động, ghi lại trạng thái và coi đó là một phát hiện cần điều tra, không tự giả định cleanup đã xong.

### 8.2. Không đóng tài nguyên dùng chung quá sớm

Nếu connection hoặc worker được chia sẻ, operation chỉ nên trả tài nguyên về owner/pool theo contract. Không đóng toàn pool hoặc listener dùng chung chỉ để làm số đếm quay về baseline.

## 9. Bước 5 — Chụp snapshot sau cleanup

Sau khi workload terminal và quiescence đạt được, chụp lại cùng nhóm metric, cùng scope và cùng phương pháp.

Ví dụ:

| Loại | Before | During | After | Delta (After - Before) |
| --- | ---: | ---: | ---: | ---: |
| File handle | 24 | 25 | 24 | 0 |
| Socket | 5 | 5 | 5 | 0 |
| Database connection mở | 8 | 8 | 8 | 0 |
| Database connection active | 2 | 3 | 2 | 0 |
| Thread | 14 | 14 | 14 | 0 |
| Timer/subscription riêng | 0 | 1 | 0 | 0 |
| Temporary file riêng | 0 | 1 | 0 | 0 |

Trong ví dụ, các tài nguyên theo dõi đã trở về baseline. Điều đó là bằng chứng tốt cho lần chạy này, nhưng chưa chứng minh mọi đường lỗi đều cleanup đúng.

### 9.1. So sánh theo danh tính

Nếu tổng file handle vẫn là 24 nhưng một file handle mới còn mở và một handle cũ đã đóng, delta bằng 0 vẫn có thể che giấu leak. So sánh identity/path/owner khi công cụ hỗ trợ.

### 9.2. Ghi lại tài nguyên được giữ lại hợp lệ

Ví dụ connection pool mở thêm một connection và giữ idle để tái sử dụng. Ghi rõ:

- Connection thuộc pool nào.
- Pool có giới hạn tối đa không.
- Có idle timeout hoặc eviction policy không.
- Số lượng có ổn định sau các lần chạy tiếp theo không.

Không kết luận leak chỉ vì after lớn hơn before.

## 10. Cách đọc delta và phân loại kết quả

Một bảng phân loại hữu ích:

| Kết quả | Diễn giải ban đầu | Bước tiếp theo |
| --- | --- | --- |
| Delta = 0, identity ổn định | Resource đã được giải phóng hoặc không phát sinh | Lặp lại workload và kiểm tra đường lỗi |
| Delta dương, ổn định sau lần đầu | Có thể là lazy initialization/cache/pool warm-up | Xác định owner, giới hạn và eviction |
| Delta dương và tăng mỗi lần chạy | Có dấu hiệu leak hoặc backlog tích lũy | Theo dõi identity và lifecycle qua nhiều vòng |
| Delta âm | Resource nền đã được đóng hoặc pool thu hẹp | Xác minh thay đổi có chủ đích và không gây lỗi |
| Count không đổi nhưng identity thay đổi | Có thể đóng/mở thay thế hoặc leak bị che bởi tổng count | So sánh từng resource identity |
| Snapshot không ổn định | Có workload nền hoặc capture không cùng thời điểm | Kiểm soát tải nền và lặp capture |

### 10.1. Tài nguyên được giữ lại hợp lệ

Một số resource có lifetime dài hơn operation:

- Connection pool giữ connection idle.
- Worker pool giữ thread để nhận task tiếp theo.
- Runtime giữ cache, module hoặc code metadata.
- Logger giữ file handle.
- DNS/TLS/session cache giữ state.
- Listener socket tồn tại suốt đời service.

Đây không phải leak nếu lifetime, owner, capacity và policy thu hồi rõ ràng.

### 10.2. Dấu hiệu leak

Một resource đáng nghi khi:

- Không còn operation/owner nào cần nó.
- Không có policy giữ lại hoặc tái sử dụng.
- Không có đường cleanup tương ứng.
- Số lượng tăng theo số lần workload.
- Tài nguyên không giảm sau thời gian quiescence hợp lý.
- Resource cuối cùng tiến tới giới hạn hệ thống hoặc làm service suy giảm.

## 11. Lặp lại workload để tìm xu hướng

Một phép đo before/after chỉ là một mẫu. Hãy chạy cùng workload nhiều lần với cùng input và điều kiện:

1. Chụp baseline \(R_0\).
2. Chạy workload một lần, cleanup, chụp \(R_1\).
3. Lặp lại và chụp \(R_2, R_3, ...\).
4. Vẽ hoặc lập bảng count theo số lần chạy.
5. Kiểm tra resource nào tăng đều, tăng một lần rồi ổn định hoặc dao động.

Ví dụ:

| Số lần chạy hoàn tất | File handle | Socket | Subscription |
| ---: | ---: | ---: | ---: |
| 0 | 24 | 5 | 2 |
| 1 | 24 | 5 | 2 |
| 2 | 24 | 5 | 2 |
| 3 | 24 | 5 | 2 |
| 4 | 24 | 5 | 2 |

Kết quả ổn định gợi ý lifecycle được quản lý đúng cho workload này.

Ví dụ khác:

| Số lần chạy hoàn tất | File handle | Socket | Subscription |
| ---: | ---: | ---: | ---: |
| 0 | 24 | 5 | 2 |
| 1 | 25 | 5 | 3 |
| 2 | 26 | 5 | 4 |
| 3 | 27 | 5 | 5 |
| 4 | 28 | 5 | 6 |

Subscription và file handle tăng mỗi lần là dấu hiệu cần điều tra. Vẫn phải xác minh chúng không được lưu vào registry/cache có giới hạn hoặc thuộc một owner khác.

### 11.1. Tăng một lần rồi ổn định

Nếu số thread tăng từ 10 lên 14 ở lần đầu rồi giữ 14, có thể runtime vừa khởi tạo worker pool. Nếu tăng 4 thread sau mỗi lần chạy, cần xem thread nào được tạo và vì sao không kết thúc.

### 11.2. Tăng rồi giảm chậm

Một số resource có idle timeout hoặc cleanup bất đồng bộ. Chụp ngay sau completion có thể thấy count cao; chờ tới thời điểm policy cleanup rồi đo lại. Ghi cả thời gian chờ để không nhầm cleanup trễ có chủ đích với leak.

### 11.3. Đừng chờ vô hạn để thấy count giảm

Nếu không có policy timeout hoặc owner không còn hoạt động, chờ lâu không giải quyết leak. Đặt một khoảng chờ dựa trên contract của hệ thống và ghi nhận resource còn lại khi hết hạn.

## 12. Theo dõi file descriptor và file handle

File descriptor/handle có thể đại diện cho:

- File thường.
- Socket.
- Pipe.
- Device.
- Event hoặc object hệ điều hành.
- Một loại resource khác tùy nền tảng.

Một process cạn handle có thể không mở được file/socket mới, dù memory còn đủ.

### 12.1. Điều cần ghi nhận

- Tổng số handle.
- Handle theo loại nếu công cụ cung cấp.
- File path hoặc object name.
- Thời điểm tạo nếu có.
- Owner/operation liên quan.
- Handle nào còn tồn tại sau workload.

### 12.2. Handle count không nhất thiết bằng file count

Một socket hoặc pipe cũng có thể chiếm descriptor/handle. Một file có thể được mở nhiều lần và tạo nhiều handle. Đọc đúng semantics của công cụ trước khi đặt tên cột hoặc so sánh.

### 12.3. Kiểm tra đường lỗi

Đảm bảo handle được đóng khi:

- Read/write thành công.
- Parse hoặc validation thất bại.
- Timeout hoặc cancellation.
- Callback ném lỗi.
- Operation con thất bại.
- Shutdown xảy ra giữa chừng.

## 13. Theo dõi socket và network connection

Socket có thể tồn tại ở nhiều trạng thái:

- Listening.
- Established.
- Connecting.
- Closing.
- Time-wait hoặc trạng thái tương đương theo OS.

Không phải mọi socket còn xuất hiện trong bảng hệ thống đều là socket leak của process. Ví dụ một số trạng thái TCP tồn tại sau khi process đóng socket theo lifecycle của giao thức và được kernel quản lý.

### 13.1. Phân biệt socket sở hữu bởi process và trạng thái kernel

Đếm socket toàn host có thể bao gồm socket của process khác và trạng thái do kernel giữ. Khi điều tra leak của một service, lọc theo process/namespace/endpoint phù hợp.

### 13.2. Connection pool

Connection pool thường giữ kết nối idle có chủ đích. So sánh:

- Open connections.
- Active/borrowed connections.
- Idle connections.
- Pending acquire waiters.
- Connection creation/close rate.
- Pool maximum và idle eviction.

Nếu active connection không giảm sau operation terminal, kiểm tra xem caller đã trả connection về pool chưa. Nếu open count giữ nguyên nhưng active count về baseline, đó có thể là hành vi pool bình thường.

## 14. Theo dõi thread, worker và process

Thread pool thường giữ worker thread sau khi task kết thúc. Vì vậy, thread count không nhất thiết trở về số ban đầu ngay sau mỗi operation.

Quan sát:

- Thread count theo process.
- Thread ID/name.
- Thread state và stack.
- Worker active/idle.
- Task đang chạy hoặc đang chờ.
- Thread tạo mới và thread kết thúc.
- Child process được tạo bởi workload.

### 14.1. Worker tồn tại lâu không tự động là leak

Worker pool có thể giữ thread để tái sử dụng. Dấu hiệu đáng nghi là số worker tăng liên tục ngoài pool maximum, thread không còn owner hoặc thread bị kẹt giữ resource.

### 14.2. Child process

Nếu workload tạo process con, cần xác định:

- Process con có được wait/join không.
- Exit code có được thu thập không.
- Pipe/stdin/stdout/stderr có được đóng không.
- Process có thể tạo child process khác không.
- Parent shutdown có dừng child theo policy không.

Process con còn sống sau khi parent operation hoàn tất có thể là leak hoặc có thể đã được chuyển ownership cho supervisor khác; cần kiểm tra contract.

## 15. Theo dõi timer, subscription và listener

Timer và subscription thường không hiện trong OS handle count dễ dàng. Chúng cần application/runtime diagnostics:

- Số timer đã đăng ký.
- Timer đang active/cancelled/disposed.
- Số listener/subscriber theo source.
- Subscription ID và owner.
- Callback đang chạy hoặc pending.
- Số event handler được gắn vào object sống lâu.

### 15.1. Vì sao subscription bị quên có thể giữ object?

Event source có thể giữ reference tới subscriber. Dù caller không còn dùng object, subscription chưa dispose có thể làm object và các resource liên quan không được thu hồi.

### 15.2. Timer và callback chạy muộn

Cancel timer không nhất thiết hủy callback đã bắt đầu chạy. Khi đo sau operation, cần đợi callback đang active hoàn tất hoặc xác minh nó không còn sử dụng resource.

### 15.3. Listener dùng chung

Một listener toàn service có thể sống lâu hơn từng request. Không được dispose listener dùng chung khi một request kết thúc; phải phân biệt ownership cấp request và cấp service.

## 16. Theo dõi temporary file và tài nguyên lưu trữ

Temporary file có thể bị bỏ lại khi:

- Operation crash trước cleanup.
- Exception xảy ra trước bước delete.
- Process bị terminate cưỡng bức.
- File handle vẫn mở nên xóa chưa thành công trên một số nền tảng.
- Cleanup job bị trễ.
- File được chuyển ownership nhưng metadata không cập nhật.

### 16.1. Theo dõi path và owner

Ghi path, size, creation time, operation ID và trạng thái cleanup. Đừng chỉ đếm số file trong thư mục nếu thư mục dùng chung cho nhiều process.

### 16.2. Cleanup khi process kết thúc

Một số file có thể được OS tự xóa khi handle cuối đóng; một số file tồn tại bền vững. Không nên dựa vào hành vi đặc thù nền tảng nếu ứng dụng cần portable. Có thể dùng thư mục staging riêng và job reconciliation có ownership metadata.

## 17. Async operation và thời điểm snapshot

Một operation có thể trả kết quả cho caller trước khi mọi công việc nền kết thúc, tùy API và thiết kế. Nếu chụp snapshot ngay khi caller nhận response, tài nguyên của child task có thể vẫn đang được sử dụng hợp lệ.

Trước khi chụp “after”, xác nhận:

- Parent operation terminal.
- Child task đã hoàn tất hoặc được chuyển ownership rõ ràng.
- I/O completion/cancellation đã được xác nhận.
- Callback và continuation liên quan đã xử lý.
- Connection và handle đã release hoặc trả về pool.
- Timer/subscription của operation đã dispose.

### 17.1. Caller complete không nhất thiết worker complete

Một API có thể trả trạng thái accepted hoặc queued; đó là xác nhận đã nhận công việc, không phải đã hoàn tất. Một API timeout có thể ngừng chờ nhưng server-side operation vẫn chạy.

Phải chọn mốc snapshot dựa trên terminal state của operation cần đo.

### 17.2. Late completion

Nếu operation hoàn tất sau snapshot sau, tài nguyên có thể giảm ở thời điểm muộn hơn. Ghi lại late completion và chụp thêm một snapshot sau khoảng thời gian được quy định, thay vì kết luận từ một mốc quá sớm.

## 18. Ví dụ thực hành: một operation đọc file và truy vấn database

Giả sử một worker nhận job, mở file input, lấy connection database, ghi kết quả vào file tạm rồi trả kết quả.

### 18.1. Resource contract

| Resource | Owner | Khi nào release |
| --- | --- | --- |
| Input file handle | Job operation | Sau khi đọc xong hoặc khi lỗi |
| Database connection | Job trong lúc borrow | Trả về pool sau query/transaction |
| Temporary file | Job operation | Xóa sau publish hoặc khi thất bại |
| Worker task | Worker pool | Terminal sau success/failure/cancel |
| Pool connection | Pool/service | Có thể tiếp tục mở ở trạng thái idle |

### 18.2. Pseudocode lifecycle

~~~text
run_job(input_path, cancellation):
    input = open_file(input_path)
    connection = null
    temp = null
    try:
        check_cancelled(cancellation)
        connection = pool.acquire(deadline, cancellation)
        temp = create_temp_file(job_id)
        rows = read_and_process(input, connection, cancellation)
        write_result(temp, rows)
        check_cancelled(cancellation)
        publish_result(temp)
        temp = null          # ownership transferred by publish
    finally:
        if temp is not null:
            delete_and_close(temp)
        if connection is not null:
            pool.release(connection)
        close(input)
~~~

Đây là pseudocode minh họa ownership. API thực tế có thể dùng scope/guard/defer/finally hoặc resource manager khác. Nếu publish_result chuyển file sang owner mới, việc đặt temp = null biểu thị operation không còn sở hữu file đó.

### 18.3. Kết quả snapshot minh họa

| Resource | Before | During | After |
| --- | ---: | ---: | ---: |
| Input file handle | 24 | 25 | 24 |
| Database connection open | 8 | 8 | 8 |
| Database connection active | 2 | 3 | 2 |
| Temporary file của job | 0 | 1 | 0 |
| Worker thread | 12 | 12 | 12 |
| Active job task | 0 | 1 | 0 |

Kết quả cho thấy file handle và active connection trở về baseline; pool vẫn giữ tổng số connection mở; worker thread được tái sử dụng; task kết thúc; file tạm được xóa hoặc chuyển ownership theo contract.

## 19. Công cụ quan sát theo nền tảng

Chọn công cụ dựa trên loại resource và OS/runtime:

| Nguồn/công cụ | Có thể quan sát | Lưu ý |
| --- | --- | --- |
| Process metrics/API | Thread count, handle count, memory | Phụ thuộc OS và quyền |
| OS process inspector | File/handle, socket, child process | Có thể cần quyền nâng cao |
| Network connection table | Socket state và endpoint | Lọc theo process/namespace |
| Runtime diagnostics | Task, thread pool, timer, GC, event | Phụ thuộc runtime/provider version |
| Application resource registry | Subscription, pool, timer và owner | Cần instrumentation của ứng dụng |
| Filesystem inventory | Temporary file, size và age | Cần lọc theo workspace/operation |
| Distributed tracing | Operation và dependency lifetime | Cần correlation context |

Ví dụ trên một số nền tảng:

- Hệ Unix-like có thể dùng lsof, ss, công cụ process inspector hoặc dữ liệu /proc nếu được hỗ trợ.
- Windows có thể dùng Process Explorer/Handle hoặc API quản lý process để quan sát handle và thread.
- Container platform có thể cung cấp process metrics, cgroup counters và container diagnostics.

Tên lệnh, quyền và output thay đổi theo OS/version. Các ví dụ này là gợi ý công cụ, không phải lệnh portable dùng được ở mọi nơi.

### 19.1. Quyền truy cập và dữ liệu nhạy cảm

Danh sách handle, socket endpoint, file path, process command line và dump có thể tiết lộ cấu trúc hệ thống hoặc thông tin nhạy cảm. Chỉ thu thập trong phạm vi được phép, bảo vệ file snapshot và redact dữ liệu không cần thiết.

### 19.2. Công cụ quan sát cũng có chi phí

Quét handle hoặc lấy dump thường xuyên có thể tốn CPU/I/O và làm thay đổi timing. Dùng tần suất phù hợp, ưu tiên snapshot nhẹ và tăng độ chi tiết khi có giả thuyết cụ thể.

## 20. Thiết kế phép thử để kết luận đáng tin cậy

Một phép thử tốt cần kiểm soát:

- Cùng build và runtime version.
- Cùng process/instance hoặc cùng cách tổng hợp.
- Cùng input và số lần chạy.
- Cùng concurrency và workload nền.
- Cùng thời gian chờ cleanup/quiescence.
- Cùng filter và công cụ snapshot.
- Cùng policy pool/cache/idle timeout.

### 20.1. Có đối chứng

Chạy một lượt không thực hiện operation để quan sát tài nguyên nền tự thay đổi. Nếu service định kỳ refresh connection hoặc log, baseline có thể dao động dù không có workload thử nghiệm.

### 20.2. Kiểm tra success, failure và cancellation

Cleanup phải được kiểm tra trên nhiều đường:

- Thành công.
- Validation thất bại.
- I/O lỗi.
- Dependency timeout.
- Cancellation.
- Process shutdown.

Một operation có thể cleanup đúng trên success nhưng leak resource khi exception xảy ra giữa hai bước.

### 20.3. Tách warm-up khỏi phép đo

Chạy một số lượt warm-up để runtime tạo pool/cache cần thiết, rồi mới ghi baseline steady-state. Nếu mục tiêu là kiểm tra startup leak, hãy đo riêng từ process start và ghi rõ đó là một bài thử khác.

## 21. Các lỗi thực hành thường gặp

**Chụp snapshot sau ngay khi caller nhận response.** Child task hoặc I/O có thể vẫn chạy; chờ terminal state và quiescence trước.

**So sánh số đếm khác scope.** Phải dùng cùng process, container hoặc host và cùng bộ lọc.

**Kết luận leak từ một delta dương.** Có thể là pool/cache/lazy initialization; kiểm tra owner, giới hạn và xu hướng.

**Chỉ nhìn tổng handle count.** Một leak có thể bị che bởi resource khác vừa đóng; so sánh identity khi có thể.

**Cho rằng thread count phải trở về baseline.** Thread pool có thể giữ worker để tái sử dụng.

**Đóng connection pool để ép số đếm giảm.** Có thể phá resource dùng chung; operation cần trả connection về pool theo contract.

**Bỏ qua async completion.** Caller timeout không chứng minh operation phía dưới đã dừng.

**Không kiểm tra đường lỗi.** Leak thường chỉ xuất hiện khi exception, cancellation hoặc shutdown.

**Chạy workload nền không kiểm soát.** Health check, telemetry và refresh có thể làm số liệu dao động.

**Dùng công cụ quá nặng quá thường xuyên.** Snapshot/dump có thể tạo overhead và ảnh hưởng service.

## 22. Bảng ghi kết quả thực hành

Có thể dùng mẫu sau cho mỗi lần chạy:

| Trường | Giá trị cần ghi |
| --- | --- |
| Build/runtime version | Artifact và runtime đang kiểm tra |
| Process/instance | PID, container/VM hoặc instance ID |
| Workload ID | ID duy nhất của lần chạy |
| Workload input | Loại input, số lượng, kích thước |
| Start/end time | Thời điểm bắt đầu và operation terminal |
| Cleanup/quiescence | Điều kiện và thời gian chờ |
| Resource type | File, socket, connection, thread, timer... |
| Before | Count và identity trước workload |
| During/peak | Count hoặc peak trong workload nếu có |
| After | Count và identity sau cleanup |
| Delta | After trừ Before |
| Expected retained | Resource hợp lệ được giữ và owner |
| Evidence | Snapshot, trace, log hoặc command output |
| Conclusion | Stable, expected retention, suspicious hoặc leak confirmed |

Không điền kết luận “leak confirmed” chỉ từ delta. Cần bằng chứng về owner/lifetime và xu hướng hoặc reproduction.

## 23. Bài tập tự thực hành

### Bài tập A — File handle

1. Chọn một operation đọc file thử nghiệm.
2. Chụp file handle baseline của process.
3. Chạy operation và quan sát handle tăng.
4. Đợi operation hoàn tất.
5. Chụp lại và tìm handle thuộc file thử nghiệm.
6. Lặp lại nhiều lần để kiểm tra số handle có tăng đều không.

**Kỳ vọng:** Handle của file được đóng sau operation. Nếu file handle còn mở, tìm owner và đường code chưa cleanup.

### Bài tập B — Connection pool

1. Chụp tổng connection và active connection.
2. Chạy một job cần database.
3. Quan sát active connection tăng.
4. Đợi job terminal.
5. Chụp lại tổng và active connection.
6. Lặp lại và so sánh pool count với pool maximum.

**Kỳ vọng:** Active count trở về mức nền; open count có thể giữ nguyên do pool reuse. Không yêu cầu đóng connection idle nếu pool được thiết kế để giữ chúng.

### Bài tập C — Subscription hoặc timer

1. Ghi số subscription/timer trước operation.
2. Tạo subscription/timer có owner rõ.
3. Kết thúc hoặc hủy operation.
4. Dispose/unregister theo API.
5. Chụp số lượng và identity sau cleanup.
6. Lặp lại nhiều lần và kiểm tra xu hướng.

**Kỳ vọng:** Subscription/timer riêng của operation được loại bỏ; listener toàn service có thể tiếp tục tồn tại nếu có owner hợp lệ.

### Bài tập D — Cancellation khi đang chờ

1. Tạo operation chờ một queue hoặc I/O có thể kiểm soát.
2. Chụp tài nguyên khi operation đang chờ.
3. Gửi cancellation.
4. Xác nhận waiter được đánh thức và operation terminal.
5. Chụp tài nguyên sau cleanup.
6. Kiểm tra không còn task mồ côi hoặc handle bị giữ.

**Kỳ vọng:** Cancellation request được truyền tới waiter; tài nguyên chỉ được release sau khi operation không còn sử dụng chúng.

## 24. Tự kiểm tra

**Câu 1.** Vì sao cần chụp baseline sau warm-up?

**Trả lời:** Runtime, worker pool, logger và connection pool có thể khởi tạo tài nguyên trễ. Baseline steady-state giúp tách tài nguyên nền khỏi tài nguyên do workload thử nghiệm tạo ra.

**Câu 2.** Công thức delta là gì?

**Trả lời:** Delta bằng số lượng sau cleanup trừ số lượng trước workload, với cùng scope và cùng phương pháp đo.

**Câu 3.** Delta dương có chứng minh resource leak không?

**Trả lời:** Không. Resource có thể được giữ lại hợp lệ bởi pool, cache hoặc lazy initialization. Cần xác định owner, policy và xu hướng qua nhiều lần chạy.

**Câu 4.** Vì sao cần chụp snapshot trong lúc workload chạy?

**Trả lời:** Snapshot during cho biết resource peak hoặc resource được tạo trong operation; before/after không thể hiện tài nguyên đã mở rồi đóng trước snapshot cuối.

**Câu 5.** Vì sao thread count có thể không trở về baseline?

**Trả lời:** Thread pool có thể giữ worker để tái sử dụng. Cần xem active/idle, pool maximum và xu hướng thread count.

**Câu 6.** Vì sao cần so sánh resource identity ngoài tổng count?

**Trả lời:** Một resource cũ có thể bị leak trong khi resource khác đóng, làm tổng count không đổi. Identity giúp nhận diện đúng object còn tồn tại.

**Câu 7.** Caller timeout có đủ để chụp snapshot sau không?

**Trả lời:** Không. Operation phía dưới có thể tiếp tục chạy. Cần xác nhận terminal state, I/O completion/cancellation và cleanup.

**Câu 8.** Vì sao connection pool có thể giữ open connection sau operation?

**Trả lời:** Pool giữ connection idle để tái sử dụng. Cần phân biệt open count với active/borrowed count và kiểm tra pool policy.

**Câu 9.** Nên kiểm tra những đường kết thúc nào?

**Trả lời:** Success, failure, timeout, cancellation và shutdown vì mỗi đường có thể đi qua cleanup khác nhau.

**Câu 10.** Khi nào có thể kết luận leak đáng tin cậy hơn?

**Trả lời:** Khi resource không còn owner hợp lệ, không có policy giữ lại, không được release theo lifecycle và số lượng/identity tiếp tục tích lũy qua các lần chạy sau quiescence.

**Ghi nhớ:** Chụp snapshot trước, trong và sau workload trong cùng phạm vi; chờ operation terminal và cleanup/quiescence trước khi lấy số liệu sau. So sánh cả count lẫn identity của file handle, socket, connection, thread, timer, subscription và temporary file. Delta dương có thể là pool/cache hợp lệ; hãy xác minh owner, giới hạn, eviction và xu hướng qua nhiều lần chạy. Kiểm tra success, failure, timeout, cancellation và shutdown; giữ bằng chứng về thời điểm, công cụ, filter và resource owner. Phương pháp này áp dụng cho runtime của chương trình và phần mềm nói chung, độc lập với ngôn ngữ lập trình.
