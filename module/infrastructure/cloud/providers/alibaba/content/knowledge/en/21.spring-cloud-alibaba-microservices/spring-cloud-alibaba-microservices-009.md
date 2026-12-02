# Seata và cân nhắc giao dịch phân tán trong Spring Cloud Alibaba

Trong module **CLOUD_PROVIDERS_ALIBABA**, người học thiết kế và vận hành ứng dụng trên Alibaba Cloud: quản trị tài khoản/RAM, VPC, ECS, OSS, RDS, container, serverless, tích hợp sự kiện, quan sát hệ thống, bảo mật và kiểm soát chi phí. Bài thuộc chương **Microservices với Spring Cloud Alibaba** này giải thích **Apache Seata**, các chế độ xử lý giao dịch phân tán và **khi nào không nên dùng một giao dịch phân tán đồng bộ**.

Một nền tảng đào tạo trên Alibaba Cloud có ba dịch vụ Spring Boot: `order-service` tạo đơn hàng trong **ApsaraDB RDS for MySQL**, `inventory-service` giữ chỗ lớp học trong một RDS khác, `account-service` cập nhật ví học viên. Các service giao tiếp qua Spring Cloud OpenFeign hoặc HTTP; Nacos/MSE có thể cung cấp khám phá dịch vụ và cấu hình. Nếu giữ chỗ thành công nhưng tạo đơn hàng thất bại, hệ thống phải hoàn tác một cách **đúng nghiệp vụ**. Nếu bên thứ ba đã thu tiền, không thể giả định `ROLLBACK` SQL tại một database sẽ “hoàn tác” charge ở cổng thanh toán.

**Điểm mấu chốt:** Seata điều phối **nhiều nhánh giao dịch** qua các service/nguồn dữ liệu hỗ trợ, nhưng **không biến mọi API, message queue, webhook hay thanh toán bên ngoài thành một ACID transaction**. Giữa AT, TCC, Saga và XA có sự khác biệt lớn về **thời gian giữ khóa, khả năng cô lập, cách rollback, tính xâm nhập vào mã và chi phí vận hành**. Lựa chọn bắt đầu từ **bất biến nghiệp vụ và fault model**, không bắt đầu bằng một annotation.

> **Phạm vi và phiên bản:** các ví dụ dùng Java/Spring Boot, Alibaba Cloud RDS MySQL, ACK/ECS, Nacos và Seata. Tài liệu Spring Cloud Alibaba 2025.x liệt kê bản Seata tương thích **2.5.0** cho các release `2025.0.0.0` và `2025.1.0.0`; Apache Seata có hướng dẫn triển khai **v2.6** riêng. **Không tự nâng Seata runtime/client từ 2.5.0 lên 2.6.0** trên một Spring Cloud Alibaba BOM mà chưa kiểm tra dependency/behavior compatibility. SQL, YAML và endpoint bên dưới là **lab tham chiếu** hoặc pseudocode được ghi rõ, không phải lệnh cần chạy trên production.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **giao dịch cục bộ**, **giao dịch phân tán**, **eventual consistency**, **compensation** và **idempotency**.
2. Chỉ ra vì sao `@Transactional` của Spring **không** tự giao dịch giữa hai database độc lập hoặc nhiều HTTP services.
3. Giải thích đúng vai trò của Seata **TC (Transaction Coordinator)**, **TM (Transaction Manager)** và **RM (Resource Manager)**.
4. Vẽ quá trình tạo **XID**, truyền ngữ cảnh giao dịch, đăng ký branch và toàn bộ vòng đời global transaction.
5. Diễn giải **AT phase 1/phase 2**: before/after images, `undo_log`, global lock, local commit và rollback bằng compensation.
6. Nắm giới hạn **AT write isolation/read isolation**, các trường hợp SQL/data source chưa hỗ trợ và nguy cơ ghi ngoài proxy.
7. So sánh **AT, TCC, Saga, XA** theo atomicity, isolation, latency, compensating code, lock duration và phù hợp business.
8. Thiết kế TCC với **Try/Confirm/Cancel**, xử lý **idempotent retry**, empty rollback và hanging.
9. Thiết kế Saga với các hành động tiến/đền bù, hiểu rằng **đền bù không phải đảo ngược lịch sử** và Saga thiếu isolation tự động.
10. Cấu hình dependency Seata phù hợp **Spring Cloud Alibaba BOM**, đăng ký TC qua Nacos và chuẩn bị `undo_log` đúng phiên bản.
11. Dùng `@GlobalTransactional` tại orchestration boundary, phân biệt nó với `@Transactional` của từng nhánh.
12. Kiểm tra **XID propagation** qua OpenFeign/HTTP và nguy cơ mất XID trong async threads hoặc message queue.
13. Thực hiện lab thành công/thất bại cho RDS MySQL AT, đối soát dữ liệu và rollback bằng SQL an toàn.
14. Thiết kế phương án thay thế **transactional outbox + idempotent consumer**, hoặc Saga/event-driven workflow với reconciliation.
15. Lập SLO/metrics và runbook: global timeout, lock conflict, rollback retry, `undo_log` growth, TC HA, database failover.
16. Phân tích bảo mật, blast radius, chi phí, điều kiện GO/NO-GO trước khi đưa giao dịch phân tán vào production.

## 2. Vì sao cần giao dịch phân tán?

### 2.1. `@Transactional` không bao trùm các microservices

Spring `@Transactional` điều phối một transaction manager/resource scope, thông thường **một database/datasource**. Nếu một service gọi thêm HTTP endpoint:

~~~java
// PSEUDOCODE: @Transactional chỉ bảo đảm phần DB thuộc transaction manager này.
@Transactional
public void enroll(String orderId) {
    orderRepository.create(orderId);           // RDS của order-service
    inventoryClient.reserveSeat(orderId);      // RDS khác, chạy trong service khác
    billingClient.charge(orderId);             // Cổng thanh toán ngoài hệ thống
}
~~~

Khi `billingClient.charge` ném exception, database đơn hàng có thể rollback, **nhưng reservation ở inventory-service có thể đã commit**; bên thứ ba có thể đã thu tiền. Cùng một call stack Java không tạo ra transaction scope phân tán. **Spring Cloud Alibaba hỗ trợ tích hợp Seata** để phối hợp những nhánh có hỗ trợ, nhưng RPC khác engine/SDK vẫn phải tham gia đúng ngữ cảnh.

### 2.2. Ba lớp nhất quán cần phân biệt

| Mức | Bảo đảm mong muốn | Ví dụ |
| --- | --- | --- |
| **Local ACID** | Atomicity, consistency, isolation, durability trong một RDS transaction | Insert `orders` + `order_items` cùng DB |
| **Globally coordinated branches** | Nhiều nhánh tham gia điều phối commit/rollback theo chế độ Seata | Trừ số chỗ và tạo đơn trên hai RDS MySQL |
| **Eventual consistency workflow** | Các hành động local hoàn tất theo thời gian, có retry/compensation | Tạo đơn, giữ chỗ, gửi email, kích hoạt quyền qua MQ |

**Không nên mở distributed transaction** nếu hai bảng có thể được ghi an toàn trong **một local transaction**, hoặc nếu chỉ cần thông báo bất đồng bộ bằng **outbox**. Phân tán làm tăng số failure states, kết nối TC và thời gian phản hồi.

### 2.3. Mô hình vấn đề

~~~mermaid
flowchart LR
  API["POST /enrollments"] --> O["order-service / RDS Orders"]
  O --> I["inventory-service / RDS Seats"]
  I --> A["account-service / RDS Wallet"]
  A --> PAY["External payment provider"]
  O -.-> E["ApsaraMQ event"]
  P["Failure after some local commits"] --> Q{"How to recover?"}
  Q --> AT["Seata AT/TCC/XA where supported"]
  Q --> SAGA["Saga: forward + compensation"]
  Q --> OUT["Outbox and idempotent event workflow"]
~~~

**Seata không bao phủ tự động** cổng thanh toán/webhook/email/OSS/ApsaraMQ, vì những hệ thống này không trở thành XA/AT resource chỉ nhờ `@GlobalTransactional` ở phía Java.

## 3. Kiến trúc Seata: TC, TM, RM, XID

### 3.1. Các vai trò chính

| Thành phần | Chạy ở đâu? | Vai trò |
| --- | --- | --- |
| **TC — Transaction Coordinator** | `seata-server`, có thể nhiều replicas trong ACK/ECS | Duy trì trạng thái global/branch transactions và điều phối commit/rollback |
| **TM — Transaction Manager** | SDK trong service **khởi tạo** global transaction | Begin, commit, rollback transaction toàn cục và quyết định theo business exception |
| **RM — Resource Manager** | SDK trong service **tham gia nhánh** | Đăng ký branch, báo trạng thái, thực thi commit/rollback và quản lý tài nguyên |
| **XID** | Từ TC, truyền trong call context | Định danh global transaction; liên kết tất cả participating branches |
| **Branch ID** | TC cấp cho từng nhánh | Định danh branch transaction nằm dưới một XID |
| **undo_log** | **Mỗi business database** tham gia AT | Before/after data images để tự động rollback nhánh AT |
| **Global lock** | Điều phối qua TC, thường được TC lưu trong lock store | Bảo vệ isolation write giữa các AT global transactions |

Một service có thể đóng vai **TM** ở request đầu và **RM** cho branch DB của chính nó. Seata TC **không phải** một transaction log bí mật thay RDS; trạng thái điều phối phải được **lưu bền** với availability/backup phù hợp.

### 3.2. Đường đi giao dịch

~~~mermaid
sequenceDiagram
  autonumber
  participant C as API Client
  participant O as Order TM/RM
  participant TC as Seata TC
  participant I as Inventory RM
  participant D1 as RDS Order
  participant D2 as RDS Inventory
  C->>O: POST /enroll
  O->>TC: Begin global transaction
  TC-->>O: XID
  O->>D1: Local order business SQL + undo_log
  O->>TC: Register/order branch and global lock
  D1-->>O: Local branch commit
  O->>I: RPC with XID
  I->>D2: Local reserve SQL + undo_log
  I->>TC: Register/inventory branch and global lock
  D2-->>I: Local branch commit
  I-->>O: Business result
  alt All branches success
    O->>TC: Global commit
    TC-->>O: Commit accepted/completed per mode
    TC->>I: Phase-2 cleanup/release
  else Failure/timeout
    O->>TC: Global rollback
    TC->>I: Apply undo/compensation
    TC->>O: Apply undo/compensation
    TC-->>O: Global status
  end
~~~

**Sơ đồ là logic tổng quan**, không mô tả chính xác thứ tự mọi network packet. Trong AT, **branch registration, global-lock check và ghi undo log** gắn với quá trình commit của **local transaction** thông qua proxy, còn phase-2 commit chủ yếu dọn log/lock. **Lệnh HTTP XID được truyền** chỉ khi framework integration/instrumentation thực sự hoạt động.

### 3.3. Phân biệt service registry và transaction coordinator

**Nacos** có thể làm **service registry/config center**, còn **Seata TC** làm **transaction coordinator**. MSE/Nacos không tự đảm nhiệm chức năng TC chỉ vì các services đăng ký cùng registry. Trong Alibaba Cloud, có thể triển khai Seata TC **trên ACK hoặc ECS** và dùng **Nacos/MSE registry endpoint** được phép; cần xây dựng HA, state store, DNS/network/security và backup riêng.

Seata cung cấp nhiều kiểu registry/config (file, Nacos và các hệ được hỗ trợ), storage TC như file/db/redis/raft tùy phiên bản. **File mode** phù hợp lab; **db/raft mode** có thể phù hợp production sau khi đọc đúng tài liệu vận hành và kiểm sự tương thích với version.

### 3.4. XID propagation là điều kiện tham gia nhánh

Khi `@GlobalTransactional` tạo XID, request sang inventory-service phải mang XID và phía nhận phải gắn XID vào đúng transaction context. Nếu SDK interceptor không có hoặc HTTP client khác cơ chế đã hỗ trợ, nhánh bên kia có thể **commit như một giao dịch cục bộ bình thường**, không rollback cùng global XID.

Kiểm chứng XID **bằng quan sát phía nhận và branch registration**, không chỉ dựa vào header tồn tại trong request. **Không nhận XID từ client Internet và coi nó đáng tin**: Seata transaction context chỉ nên lưu chuyển nội bộ qua authenticated services.

## 4. AT mode: cơ chế tự động rollback cho RDS quan hệ

### 4.1. Điều kiện của AT

Seata **AT (Automatic Transaction)** phù hợp khi:

- Dữ liệu ở **RDBMS có local ACID** và JDBC/Seata hỗ trợ.
- Business SQL có thể được Seata proxy, hỗ trợ undo before/after images.
- **Business tables có primary key** phù hợp và cấu trúc SQL tương thích.
- **Mỗi business database** được tạo `undo_log` đúng schema của phiên bản Seata đang triển khai.
- Seata **DataSourceProxy** được sử dụng **một lần**, không bị nested double-proxy/không bypass cho critical writes.
- Global XID được truyền và branches đăng ký được với TC.

**Không phải mọi engine/driver/SQL feature đều tương thích AT**. Một số thao tác DDL, trigger, stored procedure, bulk/multi-table SQL hoặc database-specific syntax có thể không được proxy/undo như kỳ vọng; phải đối chiếu support matrix và thử rollback thật.

### 4.2. Hai pha của AT khác 2PC XA truyền thống

| Pha | AT thực hiện | Hệ quả |
| --- | --- | --- |
| **Phase 1** | Proxy đọc before image → thực thi DML → ghi after image + `undo_log` trong **cùng local transaction** → đăng ký branch/global lock → **local COMMIT** | Local DB locks/connections được nhả; dữ liệu business đã có thể nhìn thấy |
| **Phase 2 commit** | TC thông báo kết thúc, RM chủ yếu **cleanup undo log** và giải phóng global lock | Nhanh/bất đồng bộ ở nhiều implementations |
| **Phase 2 rollback** | RM lấy undo log, kiểm dữ liệu hiện tại phù hợp after image, thực hiện compensating DML theo before image rồi cleanup | Phải xử lý conflicts, retry, dirty writes nếu có writer ngoài coordination |

**AT không phải XA prepare giữ DB transaction mở cho đến global decision.** Vì phase 1 đã local commit, **đọc thường có thể nhìn thấy dữ liệu trung gian trước final global decision**. Đây là đánh đổi quan trọng nhất của AT: ít giữ local locks nhưng không có isolation tương đương một serializable global ACID transaction mặc định.

### 4.3. Ví dụ nguyên lý undo

Giả sử `seat_capacity.available=10`:

~~~text
Before image:  available = 10
Business DML:  UPDATE seat_capacity SET available = 9 WHERE course_id = 'java'
After image:   available = 9
Local branch:  COMMIT business UPDATE + undo_log in same DB TX
Global result:
  COMMIT    -> remove undo log / global lock
  ROLLBACK  -> verify current image; write available = 10
~~~

Nếu writer ngoài Seata cùng sửa `available=7` giữa hai pha, rollback không được “cứ thế viết 10” vì sẽ làm mất cập nhật hợp lệ. Seata AT có **after-image validation**/dirty-data detection và **global lock** cho những writers phối hợp. Một writer ngoài proxy có thể phá bất biến; **quản trị đường ghi DB** là một phần của thiết kế.

### 4.4. Global write lock so với database row lock

Seata **global lock** là trạng thái do TC điều phối để đồng bộ **những AT branches biết Seata**, không phải thay cho MySQL row lock:

- Local SQL update vẫn lấy row/transaction locks của InnoDB.
- Trước khi local commit, AT phải **lấy/kiểm global lock** cho rows affected.
- Nếu không lấy được global lock, nhánh có thể retry rồi rollback local transaction khi hết timeout.
- Global rollback cần local row lock để undo; nhánh khác có thể đang giữ local lock và đợi global lock gây tranh chấp, nên Seata có retry policy để tránh deadlock vô hạn.
- Global lock **không ngăn tất cả clients khác đọc thường** một row đã local commit.
- Writer từ cron/DB console/ETL **không đi qua Seata proxy** có thể bỏ qua cơ chế global lock.

### 4.5. Read isolation: không hứa read-committed toàn cục mặc định

Tài liệu Seata AT mô tả local isolation từ `READ COMMITTED` trở lên, nhưng **AT global read isolation mặc định có thể tương đương read-uncommitted theo ngữ nghĩa phân tán**: một transaction khác có thể đọc dữ liệu branch đã local commit trong khi global XID còn pending.

Nếu một luồng thực sự cần **global lock-aware read**, Seata proxy `SELECT ... FOR UPDATE` trong ngữ cảnh thích hợp và kiểm global lock. Điều này **thêm lock wait/latency**, không có nghĩa mọi `SELECT` tự trở thành globally serialized. **Đừng lấy số dư/available seats đang ở pha AT trung gian làm trạng thái nghiệp vụ cuối nếu reader không có consistency contract.**

### 4.6. Failure window của AT

~~~mermaid
flowchart TD
  START["TM begins XID"] --> B1["Branch 1 local TX + undo"]
  B1 --> B2["Branch 2 local TX + undo"]
  B2 --> Q{"Any branch fails or XID times out?"}
  Q -->|"No"| COMMIT["Global commit: cleanup logs / locks"]
  Q -->|"Yes"| ROLLBACK["Global rollback: validate after images"]
  ROLLBACK --> CONFLICT{"Dirty data / local lock conflict?"}
  CONFLICT -->|"No"| UNDO["Apply before images and finish"]
  CONFLICT -->|"Yes"| ALERT["Retry + alert; manual reconciliation if needed"]
  COMMIT --> DONE["Business status confirmed"]
  UNDO --> DONE
~~~

**Global timeout không tự đảm bảo mọi branch đã rollback ngay tức thì.** TC có thể ghi trạng thái rollback-retrying khi RM/network/DB thất bại; cần monitoring, reconciliation và operator runbook, không chỉ catch exception tại controller.

## 5. So sánh AT, TCC, Saga và XA

| Tiêu chí | **AT** | **TCC** | **Saga** | **XA** |
| --- | --- | --- | --- | --- |
| Cơ chế | Auto undo qua JDBC proxy | Business-level Try/Confirm/Cancel | Local commit và forward/compensation | XA prepare/commit/rollback |
| Local DB transaction ở phase 1 | **Commit sớm** cùng undo | Try/reserve commit | Mỗi step commit độc lập | **Prepare**, giữ resource |
| Isolation mặc định | Không hoàn toàn global read isolation | Do business implement | Không có isolation tự động | XA resources chịu giữ locks |
| Code xâm nhập | Thường ít nếu SQL hỗ trợ | Cao, 3 methods mỗi action | Trung bình–cao, state/compensation | Ít business code, nhiều DB/driver constraints |
| Phù hợp | Nhiều RDS/JDBC nghiệp vụ ngắn | Đặt chỗ/đóng băng tài nguyên có thể reserve | Workflow dài, external/legacy APIs | DB hỗ trợ XA, cần strict coordination |
| Có thể gọi external payment/email tự động rollback? | Không | Chỉ khi service có business Cancel đáng tin | Có compensation nếu định nghĩa được | Không nếu resource không XA |
| Độ dài workflow nên có | Ngắn | Ngắn/trung bình, reserve có TTL | Trung bình/dài | Ngắn, tránh giữ lock lâu |
| Rủi ro nổi bật | Dirty reads/writes ngoài proxy, global-lock conflict | Empty rollback, hanging, duplicate Confirm/Cancel | Compensation thất bại, không isolation | Lock retention, coordinator/network failures |
| Vận hành | TC/undo logs/lock store | TC + reservation/fence tables | State engine/step logs/compensations | XA in-doubt XIDs/resources |

**Không có mode tốt nhất trong mọi trường hợp.** Seata AT thường là cách **đơn giản** cho 2–3 MySQL services **được kiểm soát** và transaction ngắn; TCC phù hợp khi cần **reservation semantics**; Saga thích hợp workflow dài và không thể giữ global lock; XA phù hợp khi có DB/XA support và chi phí giữ locks được chấp nhận.

### 5.1. Ma trận quyết định nhanh

| Câu hỏi | Nếu “Có” | Hướng phù hợp |
| --- | --- | --- |
| Các bảng ở **cùng một RDS transaction**? | Có | **Local `@Transactional`**, không cần Seata |
| Nhiều RDS MySQL, JDBC SQL AT hỗ trợ, flow ngắn? | Có | Đánh giá **AT** và test concurrency/rollback |
| Cần reserve seats/wallet trước final decision? | Có | Đánh giá **TCC** với freeze/reservation |
| Có người dùng chờ phê duyệt, bên thanh toán/email bên ngoài? | Có | **Saga/outbox + reconciliation** |
| DB/driver hỗ trợ XA và cần strong atomic coordination? | Có | Đánh giá **XA**, kiểm lock timeout và recovery |
| Chỉ cần phát event sau RDS commit? | Có | **Transactional outbox**, không dùng global TX chỉ để gửi MQ |
| Đòi hỏi strict global serializable reads toàn bộ workflow? | Có | Không coi AT/Saga mặc định đáp ứng; cân nhắc localize state, database design, locks |
| Không có team vận hành TC/Saga/recovery? | Có | Đơn giản hóa boundary trước, giảm số distributed writes |

## 6. TCC: Try, Confirm, Cancel và những lỗi phải thiết kế trước

### 6.1. Tại sao TCC hợp với giữ chỗ lớp học?

Giả sử khóa học Java có 10 ghế trống. Khi người học bấm đăng ký, hệ thống **giữ 1 ghế** nhưng chỉ chính thức trừ ghế sau khi đơn hàng hợp lệ. Đó là một **reservation** rõ ràng:

1. **Try**: kiểm tra điều kiện, **reserve** ghế hoặc số tiền, ghi reservation có unique business key; chưa tạo side effect không đảo ngược.
2. **Confirm**: chuyển reservation sang trạng thái `CONFIRMED`, tiêu thụ tài nguyên đã reserve.
3. **Cancel**: giải phóng reservation, chuyển về `CANCELLED` nếu Try từng chạy.

TCC đưa điều phối qua TC/TM/RM nhưng **phần giữ chỗ/hủy/khẳng định là code của ứng dụng**, không phải Seata tự đọc before image rồi rollback SQL như AT.

~~~mermaid
sequenceDiagram
  participant TM as Enroll service TM
  participant TC as Seata TC
  participant INV as Inventory TCC resource
  participant ACC as Wallet TCC resource
  TM->>TC: Begin global XID
  TM->>INV: Try reserve seat(orderId)
  INV-->>TM: Reservation recorded
  TM->>ACC: Try reserve payment(orderId)
  ACC-->>TM: Amount frozen
  alt All Try success
    TM->>TC: Commit global
    TC->>INV: Confirm seat reservation
    TC->>ACC: Confirm wallet hold
  else Any Try fails
    TM->>TC: Rollback global
    TC->>ACC: Cancel wallet hold, if any
    TC->>INV: Cancel seat, if any
  end
~~~

### 6.2. Trạng thái reservation và invariant

| Trạng thái | Đã giữ tài nguyên? | Có được Confirm? | Có được Cancel? |
| --- | --- | --- | --- |
| `NONE` | Chưa | Không, thiếu Try | Có thể nhận empty rollback, ghi fence |
| `TRIED` | Có, chưa hoàn tất | Có, chuyển `CONFIRMED` | Có, giải phóng thành `CANCELLED` |
| `CONFIRMED` | Tài nguyên đã được tiêu thụ | Retry Confirm idempotent | Không “hủy” tùy tiện; phải có nghiệp vụ hoàn tiền/hoàn chỗ riêng |
| `CANCELLED` | Đã giải phóng | Không được late Confirm | Retry Cancel idempotent |
| `SUSPENDED` | Late Try bị cấm | Không | Empty rollback đã được ghi nhận |

Một thiết kế tốt có **PK/unique order_id** cho reservation và **conditional updates** theo trạng thái. Ví dụ, available và reserved counters phải không âm, tổng tickets phải theo bất biến:

\[
\text{total seats}=\text{available}+\text{reserved}+\text{confirmed}
\]

(trong mô hình không có refund/expired seats; hệ thật cần xác định business states đầy đủ).

### 6.3. Pseudocode business action cho TCC

~~~java
// PSEUDOCODE API (các tên annotation tương ứng với Seata TCC).
// Triển khai thật cần Spring bean/resource registration và client version đúng.
public interface SeatReservationTcc {
    @TwoPhaseBusinessAction(
        name = "seatReservationTcc",
        commitMethod = "confirm",
        rollbackMethod = "cancel",
        useTCCFence = true
    )
    boolean tryReserve(
        BusinessActionContext context,
        @BusinessActionContextParameter(paramName = "orderId") String orderId,
        @BusinessActionContextParameter(paramName = "courseId") String courseId
    );

    boolean confirm(BusinessActionContext context);
    boolean cancel(BusinessActionContext context);
}
~~~

`useTCCFence=true` minh họa **fence mechanism** của Seata trong các phiên bản hỗ trợ; không bật nếu chưa tạo đúng `tcc_fence_log` và kiểm semantics/version. **Code thật** phải đảm bảo Try/Confirm/Cancel dùng cùng `XID/branchId/business key` và trạng thái DB có thể phục hồi qua retries. Đừng viết Confirm/Cancel bằng một `UPDATE count=count-1` không guard vì retry có thể trừ hai lần.

### 6.4. Ba vấn đề kinh điển của TCC

| Lỗi | Tình huống | Cơ chế |
| --- | --- | --- |
| **Idempotence** | TC gửi `Confirm` hoặc `Cancel` nhiều lần do timeout | Key riêng cho action/XID/branch và idempotent state transition |
| **Empty rollback** | Cancel đến nhưng Try chưa tạo reservation | Ghi tombstone/fence **đã Cancel**, trả thành công an toàn |
| **Hanging** | Cancel đến trước Try; sau đó Try tới muộn | Fence `SUSPENDED/CANCELLED` chặn Try muộn |

~~~mermaid
sequenceDiagram
  participant TC as TC
  participant R as TCC Resource
  TC->>R: Try(reservation A)
  Note over TC,R: Network drop: Try may not arrive
  TC->>R: Cancel(reservation A)
  R->>R: No reservation; persist empty rollback fence
  R-->>TC: Cancel OK
  Note over TC,R: Delayed Try arrives
  TC->>R: Try(reservation A) delayed
  R->>R: Fence says cancelled/suspended
  R-->>TC: Reject late Try
~~~

Không chỉ trả success cho empty rollback rồi **không ghi marker**: Try đến sau có thể giữ chỗ vĩnh viễn. Seata TCC fence (`tcc_fence_log`) giúp giải quyết ba vấn đề, nhưng business code vẫn phải xử lý **unique keys, capacity checks, compensation behavior và external failures**.

### 6.5. TCC không phù hợp mọi bên thứ ba

Nếu payment provider hỗ trợ **authorize / capture / void** với idempotency keys, có thể thiết kế một TCC-like workflow (Try=authorize, Confirm=capture, Cancel=void). Nhưng provider có thể không cam kết cùng timeout/transaction rollback semantics; bản thân Seata **không tự biến những API này thành TCC resources** nếu chúng không được bọc và vận hành đúng. Nếu provider không hỗ trợ void/capture hoặc charge đã settle, cancellation có thể phải **refund** — đây là transaction mới, không phải rollback byte-exact.

### 6.6. Kiểm thử bắt buộc cho TCC

1. Hai lần Try cùng `orderId`: chỉ giữ một reservation.
2. Hai lần Confirm: không trừ ghế hai lần.
3. Hai lần Cancel: không cộng ghế hai lần.
4. Cancel trước Try: empty rollback marker, late Try bị cấm.
5. Confirm đến sau Cancel: không chuyển sang CONFIRMED.
6. Cả hai service timeout/restart giữa Try/Confirm: recovery idempotent.
7. Hết hạn reservation: release có kiểm soát, không xung đột Confirm đang chạy.
8. Hành vi qua DB unique conflict, network timeout và TC restart.

## 7. Saga: giao dịch dài cần bước tiến và đền bù

### 7.1. Ví dụ workflow 10 phút trên Alibaba Cloud

Một enrollment gồm: tạo đơn, giữ ghế, gọi payment provider, kích hoạt quyền, phát event, gửi email. Đường đi có thể kéo dài hàng phút hoặc cần người dùng xác thực 3-D Secure. **Không nên giữ một global transaction/DB lock xuyên toàn bộ thời gian đó**.

Saga lưu **orchestration state** bền vững, mỗi bước có **local commit**, nếu bước sau lỗi thì thực hiện compensation phù hợp:

~~~mermaid
flowchart TD
  NEW["Saga START"] --> ORDER["Create order PENDING"]
  ORDER --> SEAT["Reserve seat"]
  SEAT --> PAY["Authorize/capture payment"]
  PAY --> GRANT["Grant course access"]
  GRANT --> MSG["Publish notification via outbox"]
  MSG --> DONE["COMPLETED"]
  SEAT -->|"Failure"| CO["Cancel order"]
  PAY -->|"Failure"| CS["Release seat, cancel order"]
  GRANT -->|"Failure"| CP["Void/refund if allowed, release seat"]
  CO --> FAIL["FAILED/COMPENSATED"]
  CS --> FAIL
  CP --> FAIL
~~~

**Compensation là hành động nghiệp vụ mới**, ví dụ `RefundPayment`/`ReleaseSeat`, không nhất thiết khôi phục hoàn toàn tác động bên ngoài: email đã gửi không thể “unsend”; học viên có thể đã xem nội dung; phí gateway có thể không hoàn lại. Cần **business compensation policy** và audit event.

### 7.2. Orchestration vs choreography

| Mô hình | Ai biết trạng thái chuỗi? | Ưu điểm | Rủi ro |
| --- | --- | --- | --- |
| **Orchestrated Saga** | State-machine coordinator điều khiển các steps/compensations | Dễ thấy tiến trình, timeout, manual repair | Coordinator/workflow store là dependency |
| **Choreographed Saga** | Mỗi service phản ứng event, trạng thái phân tán | Decoupling tốt, mở rộng theo event | Khó quan sát logic tổng, vòng event/compensation, contract drift |

**Seata Saga** hỗ trợ state machine/annotation mode theo version, có thể định nghĩa steps và compensations. Khi chỉ có 2–3 local DB actions và không cần workflow engine, **outbox + idempotent consumers** cũng có thể đủ; không cần thêm Seata TC chỉ để “làm microservices đúng chuẩn”.

### 7.3. Mỗi bước phải có idempotency key và state guard

~~~text
Saga instance: enroll-2026-lab-001
Step A: CreateOrder(aggregateId)  -> ORDER_CREATED
Step B: ReserveSeat(orderId)      -> SEAT_RESERVED
Step C: AuthorizePayment(orderId) -> PAYMENT_AUTHORIZED
Step D: GrantAccess(orderId)      -> ACCESS_GRANTED

On failure after C:
  Compensate B: ReleaseSeat (idempotent)
  Compensate C: VoidAuthorization or Refund as policy permits
  Compensate A: MarkOrderCancelled (do not delete audit)
  Record step outcomes and unresolved compensation tasks
~~~

Trong implementation, **thứ tự đền bù** phải dựa trên dependencies và partial side effects; đôi khi nên **tiếp tục tiến tới hoàn tất (forward recovery)** thay vì rollback, nếu compensation không khả thi. Đừng mặc định Saga compensation luôn đảo toàn bộ steps theo một thứ tự duy nhất.

### 7.4. Saga không có isolation tự động

Trong Saga, mỗi step commit riêng và các transactions khác có thể thấy trạng thái trung gian. Nếu tạo credit trước rồi thu debit, người nhận có thể chi tiêu credit trước khi transaction bị compensation. **Không thể hoàn tác hành vi đã xảy ra** chỉ bằng đảo số dư.

Kỹ thuật giảm rủi ro:

- **Semantic locks**: trạng thái `PENDING` không được tiêu thụ như `CONFIRMED`.
- **Reservations** với expiry và confirmed status.
- **Versioned state transitions**/optimistic locking, không ghi đè event cũ.
- **Escrow/restricted funds** với accounting invariant.
- **Compensation action** được thiết kế từ đầu, có approval/manual fallback.
- **Audit trail** cho “đã ghi rồi hủy”, không xóa dấu vết.

### 7.5. Seata Saga state-machine definition cần phù hợp engine version

Seata Saga có thể định nghĩa process graph bằng **JSON state machine**, mỗi service task có compensation. Dưới đây là **mô hình logic**, không phải JSON schema import được đảm bảo cho mọi release:

~~~json
{
  "sagaName": "EnrollCourse",
  "version": 1,
  "steps": [
    {"name": "CreateOrder", "compensate": "CancelOrder"},
    {"name": "ReserveSeat", "compensate": "ReleaseSeat"},
    {"name": "AuthorizePayment", "compensate": "VoidOrRefundPayment"},
    {"name": "GrantAccess", "compensate": "RevokeAccess"}
  ],
  "failurePolicy": "compensate-or-forward-with-manual-review",
  "idempotencyKey": "enrollment-attempt-id"
}
~~~

**Đây là JSON kiến trúc mang tính diễn giải**, không phải cấu hình Seata engine chính thức. Với Seata Saga, phải dùng StateMachine JSON syntax/v2.x samples phù hợp với `StateMachineEngine` và chỉ publish sau khi verify state/compensation mapping.

### 7.6. Compensation phải xử lý ba tình huống

- **At-least-once retry:** cùng `RefundPayment(orderId)` nhận nhiều lần → chỉ hoàn một lần.
- **Empty compensation:** rollback event đến nhưng step gốc chưa commit → không hủy nhầm tài nguyên của người khác.
- **Hanging:** retry step gốc đến **sau** compensation → không tạo trạng thái sai.
- **Partial compensation failure:** refund provider tạm lỗi → giữ `COMPENSATION_PENDING`, retry/DLQ/escalation, không tuyên bố COMPLETED.
- **Action irreversible:** email đã gửi, third-party fee/coupon đã sử dụng → cần business resolution, thông báo đúng người.

## 8. XA: 2PC với transaction resources và long locks

### 8.1. Khác AT ở thời điểm resource release

Trong **Seata XA mode**, RDBMS phải hỗ trợ **XA protocol**. Nhánh thực hiện SQL rồi đi tới **XA prepare**, và có thể **giữ resources/locks** trong khi chờ global commit/rollback.

~~~mermaid
sequenceDiagram
  participant TM as TM
  participant TC as TC
  participant DB1 as XA DB A
  participant DB2 as XA DB B
  TM->>TC: Begin XID
  TM->>DB1: Work + XA PREPARE
  TM->>DB2: Work + XA PREPARE
  alt All prepared
    TM->>TC: Global COMMIT
    TC->>DB1: XA COMMIT
    TC->>DB2: XA COMMIT
  else Failure or timeout
    TM->>TC: Global ROLLBACK
    TC->>DB1: XA ROLLBACK
    TC->>DB2: XA ROLLBACK
  end
~~~

Ưu điểm: dựa trên transaction protocol của database để giữ trạng thái prepared; hạn chế lộ trạng thái local commit sớm như AT. Nhược điểm: **prepared/in-doubt branches giữ khóa/tài nguyên lâu**, DB logs và coordinator recovery phức tạp; khi timeout/crash có thể khiến service khác bị block. **Không triển khai XA qua một payment API/SMQ/email không hỗ trợ XA.**

### 8.2. Khi nào XA có lý?

- Chỉ gồm **các database/resources hỗ trợ XA** đã được xác minh.
- Flow **ngắn**, ít DB writes, không phải chờ người dùng/remote provider lâu.
- Business cần atomic coordination mạnh hơn một mô hình compensation có thể cung cấp.
- Team có **monitoring prepared transactions/recovery runbook** và chấp nhận throughput penalty.

**Không đánh đồng XA với “luôn an toàn hơn”**: timeout, network partitions, prepared transactions kẹt và lock starvation có thể tệ hơn eventual consistency nếu workload dài hoặc có nhiều external dependencies.

### 8.3. Seata XA vs AT: DataSource proxy phải khác

Tài liệu Seata XA mô tả dùng `DataSourceProxyXA`, trong khi AT dùng `DataSourceProxy` hoặc auto-proxy AT phù hợp. Từ Seata 2.x, có cấu hình auto-proxy chọn mode theo phiên bản. **Không double proxy** bằng cả starter auto-proxy lẫn manual wrapper, không đổi mode `AT→XA` chỉ bằng việc sửa annotation `@GlobalTransactional`.

## 9. Quyết định kiến trúc: phân tán có thật sự cần đồng bộ commit?

### 9.1. Ba lựa chọn cho hệ học trực tuyến

| Yêu cầu | Phương án ưu tiên cân nhắc | Vì sao |
| --- | --- | --- |
| Tạo order + order items cùng RDS | Local `@Transactional` | ACID đơn giản, ít failure boundaries |
| Đơn hàng và số ghế ở hai RDS nội bộ, flow < vài giây, JDBC hỗ trợ | Seata AT hoặc business reservation | Giữ nhất quán cập nhật nhiều DB nhưng phải test lock/rollback |
| Giữ ghế và giữ tiền có reserve/cancel semantics | TCC | Business control được reservation state |
| Thanh toán online, 3-D Secure, email/OSS, external APIs | Saga + outbox | Không giữ global DB locks trong thời gian dài; compensation business |
| Event sau khi RDS commit | Transactional outbox | Gắn durable event intent vào local commit |
| Cần strict DB XA coordination, XA resources hỗ trợ, flow ngắn | XA | Explicit prepare/recover nhưng lock-heavy |
| Long-running course video rendering/transcoding | Queue + idempotent job/Saga | Retry nhiều phút/giờ, không phải DB global TX |

### 9.2. Bắt đầu từ bounded context và sở hữu dữ liệu

Một anti-pattern là chia ba microservices nhưng **tất cả cùng ghi một bảng** ở RDS: Seata không chữa rối ownership. Trước khi dùng Seata, cần xác định:

- Service nào là **owner** của dữ liệu order/payment/seat?
- Có thể đưa các thay đổi atomic về **một service/database** không?
- Trạng thái `PENDING` có được business chấp nhận? Nếu có, eventual consistency có thể đơn giản hơn.
- Có cần real-time strongly consistent read hay chỉ cần **convergent state** sau vài giây?
- Khi service bên ngoài thất bại, compensation khả thi đến đâu?
- Có reconciliation ledger nào phát hiện eventual workflow bị kẹt không?
- Có đội vận hành TC/lock/undo/recovery không?

**Không nên ép HTTP, database, ApsaraMQ và bên thứ ba chung một XID** nếu các thành phần đó không có participant protocol tương thích.

### 9.3. Quyết định bằng failure budget, không bằng khẩu hiệu

Giả sử hệ thống yêu cầu không “bán quá số ghế”, nhưng chấp nhận pending 5 giây. Có thể đáp ứng bằng **atomic conditional reservation trong một RDS inventory owner**, outbox event và eventual order reconciliation. Không nhất thiết cần một distributed transaction giữa inventory và order. Nếu latency yêu cầu <200 ms và phải đồng bộ qua 4 RDS + 2 RPC, global XA/AT có nguy cơ rất khó đạt SLO.

Một thiết kế tốt thường **tối thiểu hóa số participants và thời lượng transaction**, kể cả khi đã chọn Seata.

## 10. Tích hợp Spring Cloud Alibaba, Nacos và Seata trên Alibaba Cloud

### 10.1. Chọn đúng bộ phiên bản trước khi thêm dependency

Tài liệu chính thức **Spring Cloud Alibaba 2025.x Release Notes** ghi:

| Spring Cloud Alibaba | Spring Cloud | Spring Boot | Seata tương ứng theo BOM |
| --- | --- | --- | --- |
| `2025.0.0.0` | `2025.0.0` | `3.5.0` | `2.5.0` |
| `2025.1.0.0` | `2025.1.0` | `4.0.0` | `2.5.0` |

Apache Seata có **v2.6 deployment guide** ở tài liệu hiện hành. Seata Server/SDK 2.6 có các yêu cầu và tính năng (như console tách NamingServer từ 2.4) khác ví dụ Seata 1.5.x. **Tách rõ SCA dependency baseline và standalone Seata release**; nếu nâng dependency Seata thủ công, phải chạy compatibility tests, xem BOM/dependency tree và hướng dẫn loại bỏ starter transitive đúng của Seata.

**Không copy nguyên file Spring Cloud Alibaba 2.2.x** (Spring Boot 2.3/Seata 1.x) vào dự án 2025.x; package names, configuration, serialization, SQL scripts và API may khác.

### 10.2. Maven BOM và dependency minh họa

~~~xml
<!-- Maven snippet cho Spring Boot 3.5 / Spring Cloud 2025.0 / SCA 2025.0.0.0.
     Project đã có Spring Boot parent hoặc BOM tương ứng. -->
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>org.springframework.cloud</groupId>
      <artifactId>spring-cloud-dependencies</artifactId>
      <version>2025.0.0</version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
    <dependency>
      <groupId>com.alibaba.cloud</groupId>
      <artifactId>spring-cloud-alibaba-dependencies</artifactId>
      <version>2025.0.0.0</version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
  </dependencies>
</dependencyManagement>

<dependencies>
  <dependency>
    <groupId>com.alibaba.cloud</groupId>
    <artifactId>spring-cloud-starter-alibaba-seata</artifactId>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-jdbc</artifactId>
  </dependency>
  <dependency>
    <groupId>com.mysql</groupId>
    <artifactId>mysql-connector-j</artifactId>
    <scope>runtime</scope>
  </dependency>
  <!-- Với RPC dùng Spring Cloud OpenFeign tương thích BOM,
       thêm starter OpenFeign và test XID propagation. -->
</dependencies>
~~~

Đây là **trích đoạn POM, không phải `pom.xml` đầy đủ**. Parent/version property và Java target phải đúng Spring Boot đang dùng; cần kiểm **Maven effective POM/dependency tree** trong quy trình build riêng. **Không khai báo cùng lúc** `spring-cloud-starter-alibaba-seata` và một `seata-spring-boot-starter` khác version mà không exclude theo hướng dẫn 2.6, vì có nguy cơ trùng auto-configuration/SDK.

### 10.3. Cấu hình lab qua Nacos Registry/Config

Seata sử dụng **transaction group → TC cluster** để tìm coordinator phù hợp. Một deployment có thể dùng Nacos làm registry/config:

~~~yaml
# application.yml — tham khảo cho các business services.
# KHÔNG PHẢI config production đã được kiểm toàn bộ.
spring:
  application:
    name: order-service
  datasource:
    url: jdbc:mysql://rds-lab.internal:3306/seata_order_lab
    username: app_user_from_secret
    password: PROVIDED_BY_SECRET_INJECTION

seata:
  enabled: true
  tx-service-group: enroll-lab-tx-group
  enable-auto-data-source-proxy: true
  data-source-proxy-mode: AT
  registry:
    type: nacos
    nacos:
      application: seata-server
      server-addr: nacos-lab.internal:8848
      group: SEATA_GROUP
      namespace: lab-namespace-id
      cluster: default
  config:
    type: nacos
    nacos:
      server-addr: nacos-lab.internal:8848
      group: SEATA_GROUP
      namespace: lab-namespace-id
      data-id: seataServer.properties
~~~

**Các key có thể thay đổi theo bản Seata/SCA**; mẫu nhấn mạnh **registry application, Nacos namespace/group, transaction group, auto-proxy**. Đừng hardcode user/password thật như `app_user_from_secret`; dùng Secret Manager/Kubernetes Secret injection được quản trị và **không đưa Secret object vào Git**. Nếu dùng Seata release có thay đổi naming như `data-id` hoặc `dataId`, **đối chiếu chính xác generated configuration metadata** của version được chọn.

Trong **Nacos Config Center** (DataId `seataServer.properties`, group `SEATA_GROUP` trong lab, theo config guide phù hợp), ví dụ mapping:

~~~properties
service.vgroupMapping.enroll-lab-tx-group=default
~~~

Ý nghĩa: transaction group `enroll-lab-tx-group` của business service tìm TC cluster tên `default`. **Đây không phải group của Nacos service registry**; hai khái niệm dễ nhầm. TC phía server cũng phải đăng ký đúng application/group/namespace/cluster. Trên production, nên có **registry/TC cluster HA** và test failover.

### 10.4. Khi dùng Seata client 2.6 độc lập

Tài liệu **Seata v2.6 Beginner Deployment Guide** cho phép dùng trực tiếp:

~~~xml
<dependency>
  <groupId>org.apache.seata</groupId>
  <artifactId>seata-spring-boot-starter</artifactId>
  <version>2.6.0</version>
</dependency>
~~~

Nếu dự án đã dùng `spring-cloud-starter-alibaba-seata` từ BOM SCA quản lý Seata 2.5.0, **không thêm đoạn 2.6.0 trên một cách vô điều kiện**. Hướng dẫn Apache Seata về nâng bản nêu **loại bỏ transitive starter** của SCA rồi khai báo starter mới và kiểm compatibility. Trong bài lab khởi đầu với **một cặp version đã được BOM công bố**, tránh tự nâng runtime.

### 10.5. Triển khai TC và store

~~~mermaid
flowchart LR
  ORDER["order-service pod(s)"] --> NACOS["Nacos / MSE registry"]
  INV["inventory-service pod(s)"] --> NACOS
  NACOS --> TC1["Seata TC pod A"]
  NACOS --> TC2["Seata TC pod B"]
  TC1 --> STORE["TC state store (DB/HA mode)"]
  TC2 --> STORE
  ORDER --> RDS1["RDS order: orders + undo_log"]
  INV --> RDS2["RDS inventory: seats + undo_log"]
  STORE --> BK["Backup + monitoring"]
~~~

Trên Alibaba Cloud:

1. **Seata TC** chạy trên ACK/ECS với **private VPC networking**, chỉ được business services/ops truy cập.
2. **Nacos/MSE registry** nằm trong mạng/phạm vi cho phép, có auth/namespace isolation.
3. **TC state** ở database store hoặc mode HA được hỗ trợ, có backup và kiểm failover.
4. **Business databases RDS** là nơi lưu dữ liệu nghiệp vụ và `undo_log` AT; không đồng nhất TC store với business databases.
5. **Service-to-service RPC** cần truyền XID/trace context qua gateway/service discovery theo framework.
6. **Multi-AZ** cho TC pods không đủ nếu TC store/Nacos chỉ nằm một AZ hoặc quyền mạng lỗi.
7. **Disaster recovery cross-Region** không tự động do Seata; RDS/Nacos/TC state cần chiến lược restore/checkpoint và reconciliation.
8. Mỗi lớp có quota/latency/cost; đừng triển khai TC public internet.

Trong Seata **v2.6**: TC mặc định RPC port **8091**; NamingServer/Console khi dùng loại này có thành phần riêng (Console **8081**), khác các tài liệu cũ dùng `7091`. Không dùng một port mặc định từ Seata 1.x để chẩn đoán Seata 2.x mà không xem runtime.

### 10.6. AT business DB khác TC store DB

| Database | Bảng | Chức năng |
| --- | --- | --- |
| **RDS Order** | `orders`, `undo_log` | Dữ liệu order và rollback images của order branch |
| **RDS Inventory** | `seats`, `undo_log` | Dữ liệu inventory và rollback images của inventory branch |
| **Seata TC store** | `global_table`, `branch_table`, `lock_table`, `distributed_lock`, `vgroup_table` trong schema/version tương ứng | Trạng thái global/branch/locks/coordinator mapping |

**Không tạo các bảng TC vào mọi business schema** hoặc chỉ tạo `undo_log` ở coordinator rồi tưởng các RMs sẽ dùng chung. Lấy SQL scripts ở **đúng tag Seata**: `script/client/at/db/` cho business `undo_log`; `script/server/db/` cho TC store. **Không tự sinh schema TC 2.6 từ bài blog 1.x**.

### 10.7. Seata datasource proxy và ORM compatibility

Seata AT cần proxied **DataSource** thực sự được DAO/MyBatis/JPA dùng. Với `seata-spring-boot-starter`, auto proxy thường được bật theo guide 2.6. Nếu custom multiple data sources, MyBatis-Plus dynamic datasource hoặc manual DataSourceProxy:

- Phải chọn **một** cơ chế proxy (auto **hoặc** manual).
- Kiểm datasource nào đang được transaction manager dùng, có double wrapping không.
- Mỗi RM connection phải biết XID/branch đúng; transactions không đi qua proxy có thể bỏ qua undo/global lock.
- Với XA, chọn proxy XA và DB driver hỗ trợ, không giữ AT proxy.
- Cấu hình **transaction manager propagation** và Spring AOP đúng; self-invocation of annotated method có thể bypass interceptor.
- Kiểm SQL/ORM support của bản Seata đang dùng; không tự coi mọi native query/procedure/trigger đều được rollback.

## 11. Lab AT với Spring Boot, Seata và hai RDS schemas

### 11.1. Mục tiêu, môi trường và an toàn

**Mục tiêu:** nhìn thấy một XID xuyên service, commit hai local branches khi thành công, và khi lỗi ở inventory branch, Seata hoàn tác `orders` đã local commit. Dùng **MySQL lab và Nacos/Seata TC lab**, không dùng RDS production hoặc tài khoản RAM admin.

| Thành phần | Giá trị mẫu |
| --- | --- |
| Orchestrator | `enroll-coordinator`, Spring Boot lab |
| RM 1 | `order-service`, datasource `seata_order_lab` |
| RM 2 | `inventory-service`, datasource `seata_inventory_lab` |
| Database | 1 MySQL lab instance có **2 schemas** (đủ cho học tập), hoặc 2 RDS lab instances |
| TC | Seata Server phiên bản **tương thích với SCA BOM** |
| Registry | Nacos lab private, namespace/group riêng |
| RPC | OpenFeign/RestTemplate tương thích + XID propagation integration |
| Data | Đơn hàng, khóa học và chỗ giả, không PII |
| AT schema | `undo_log` ở **cả hai schemas** |
| Expected failure | Inventory refuse/exception làm global rollback |
| Monitoring | XID, branch state, undo_log count, SQL row values |
| Cleanup | Chỉ tài nguyên lab có approval |

Lab dùng hai schemas trên cùng instance để tiết kiệm chi phí; trong production, hai microservices có thể có RDS riêng. **Lab không chứng minh toàn bộ kết quả failover của hai RDS instances/AZ khác nhau**. Không bật public DB endpoint, dùng private access và secrets.

### 11.2. Bước 1 — Khởi tạo hai business schemas lab

~~~sql
-- CHỈ TRÊN MYSQL LAB ĐÃ ĐƯỢC ỦY QUYỀN.
-- CREATE DATABASE được cố ý để lỗi nếu tên đã tồn tại,
-- không tự DROP dữ liệu người khác cho dễ chạy lại.
CREATE DATABASE seata_order_lab CHARACTER SET utf8mb4 COLLATE utf8mb4_bin;
CREATE DATABASE seata_inventory_lab CHARACTER SET utf8mb4 COLLATE utf8mb4_bin;

CREATE TABLE seata_order_lab.orders (
  order_id VARCHAR(64) NOT NULL PRIMARY KEY,
  course_id VARCHAR(64) NOT NULL,
  learner_id VARCHAR(64) NOT NULL,
  state VARCHAR(16) NOT NULL,
  amount_minor BIGINT NOT NULL,
  created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE seata_inventory_lab.seats (
  course_id VARCHAR(64) NOT NULL PRIMARY KEY,
  available INT NOT NULL,
  confirmed INT NOT NULL DEFAULT 0,
  updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

INSERT INTO seata_inventory_lab.seats
  (course_id, available, confirmed)
VALUES ('course-java-lab', 3, 0);
~~~

Đây là **demo schema**. Production cần tenant scope/unique constraints, versioning, audit, payment ledger và tránh tin `learner_id` do caller tự khai. Một lệnh insert phải có DB permission được ủy quyền và transaction owner rõ.

### 11.3. Bước 2 — Tạo `undo_log` cho mỗi schema

**Bảng `undo_log` là thành phần bắt buộc cho AT**; DDL thay đổi theo phiên bản/engine. Ví dụ MySQL tham khảo schema tài liệu Seata v2.x:

~~~sql
CREATE TABLE seata_order_lab.undo_log (
  id BIGINT NOT NULL AUTO_INCREMENT,
  branch_id BIGINT NOT NULL,
  xid VARCHAR(128) NOT NULL,
  context VARCHAR(128) NOT NULL,
  rollback_info LONGBLOB NOT NULL,
  log_status INT NOT NULL,
  log_created DATETIME(6) NOT NULL,
  log_modified DATETIME(6) NOT NULL,
  PRIMARY KEY (id),
  UNIQUE KEY ux_undo_log (xid, branch_id),
  KEY ix_log_created (log_created)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE seata_inventory_lab.undo_log
LIKE seata_order_lab.undo_log;
~~~

**Để chạy lab đúng version**, ưu tiên áp SQL từ Seata tag đã chọn thay vì lấy đoạn minh họa làm nguồn DDL cuối. Không thay/xóa bảng `undo_log` trên production để reset một rollback kẹt; mất rollback info có thể khiến **không thể khôi phục dữ liệu như dự kiến**.

### 11.4. Bước 3 — Chọn và cấu hình TC store/registry

- Tạo Seata TC **lab**, dùng store file chỉ khi một node lab chấp nhận mất state khi crash, hoặc DB/HA store theo guide.
- Dùng **schema TC riêng** (script/server/db) nếu store mode=db, không phải schema `seata_order_lab`.
- Đăng ký TC vào Nacos với tên `seata-server`, group/namespace/cluster đúng.
- Tạo transaction group mapping `enroll-lab-tx-group=default`, trỏ services đến Nacos.
- Đảm bảo TC port 8091/registry có thể truy cập từ tất cả các lab pods qua private network; không mở toàn Internet.
- Khởi động TC trước các business services, sau đó kiểm logs cho biết TC registration thành công.

**Không gọi `seata-server` chỉ bằng Docker local host nếu các services chạy trong ACK khác host**. Dùng DNS/Service discovery theo topology và đảm bảo Nacos registries phản ánh địa chỉ pod/service có thể kết nối.

### 11.5. Bước 4 — Giữ XID trong coordinator và branches

~~~java
// Java / Spring Boot pseudocode cho transaction boundary.
// import org.apache.seata.spring.annotation.GlobalTransactional;
// import org.apache.seata.core.context.RootContext;

@Service
public class EnrollmentCoordinator {
    private final OrderClient orderClient;
    private final InventoryClient inventoryClient;

    public EnrollmentCoordinator(OrderClient order, InventoryClient inventory) {
        this.orderClient = order;
        this.inventoryClient = inventory;
    }

    @GlobalTransactional(name = "enroll-course", rollbackFor = Exception.class)
    public void enroll(String orderId, String learnerId, String courseId) {
        String xid = RootContext.getXID();
        if (xid == null) {
            throw new IllegalStateException("Seata global XID missing");
        }

        orderClient.createPending(orderId, learnerId, courseId);
        inventoryClient.reserve(courseId, orderId);
        // Nếu reserve ném exception và propagation đúng, global rollback.
    }
}
~~~

**Quan trọng:** method `enroll` phải được gọi **qua Spring proxy bean**, không chỉ `this.enroll(...)` self-invocation. Đừng bắt exception từ `inventoryClient.reserve` rồi chỉ trả JSON `success:false` nhưng không throw: TM có thể đi theo nhánh **global commit** nếu không nhận được failure signal.

### 11.6. Bước 5 — Branch order và inventory

~~~java
// PSEUDOCODE RM order-service; HTTP Controller/Feign definitions omitted.
@Service
public class OrderBranchService {
    private final JdbcTemplate jdbc;

    public OrderBranchService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void createPending(String orderId, String learnerId, String courseId) {
        requireGlobalXid(); // assert RootContext.getXID()!=null
        jdbc.update(
          "INSERT INTO orders(order_id, course_id, learner_id, state, amount_minor) "
        + "VALUES (?, ?, ?, 'PENDING', 100000)",
          orderId, courseId, learnerId
        );
    }

    private void requireGlobalXid() {
        if (RootContext.getXID() == null) {
            throw new IllegalStateException("Branch did not join global TX");
        }
    }
}

@Service
public class InventoryBranchService {
    private final JdbcTemplate jdbc;

    public InventoryBranchService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void reserve(String courseId, String orderId) {
        requireGlobalXid();
        int n = jdbc.update(
          "UPDATE seats SET available=available-1, confirmed=confirmed+1 "
        + "WHERE course_id=? AND available>0",
          courseId
        );
        if (n != 1) {
            throw new IllegalStateException("NO_AVAILABLE_SEAT");
        }
    }

    private void requireGlobalXid() {
        if (RootContext.getXID() == null) {
            throw new IllegalStateException("Branch did not join global TX");
        }
    }
}
~~~

**Đây là mẫu khung không phải code compile-ready**: classes/imports/Feign controllers đã lược bỏ. `orderId` ở `reserve` chưa được dùng để tạo idempotency record: **production phải có business reservation key** để tránh hai lần reserve cùng order hoặc nhiều người cùng dùng một ghế, dù có Seata. Bản lab cố ý dùng SQL đơn giản để quan sát AT rollback; không dùng cho ledger hay payment thật.

### 11.7. Bước 6 — Truyền XID qua Feign/HTTP

- Với **Spring Cloud Alibaba Seata integration** đúng phiên bản, OpenFeign/RestTemplate có thể tự truyền transaction context (theo SCA quick start).
- Phía order/inventory service: log `RootContext.getXID()` trong phạm vi lab và so nó với XID trong coordinator.
- Xác nhận **global and branch registrations** tại Seata TC, không chỉ XID có giá trị.
- Nếu dùng custom OkHttp/WebClient/gRPC, queue/ApsaraMQ hoặc thread pool, **không coi XID tự động propagation**; test instrumentation tương ứng, có khi phải tự thiết kế propagation/transaction boundary.
- **Không truyền XID từ untrusted public headers**; ở edge/API gateway nên loại bỏ headers nội bộ nhạy cảm.
- **Không giữ một XID sống qua một sự kiện MQ được consumer xử lý vài phút sau** rồi coi đó là branch đồng bộ của AT. Với async workflow, dùng Saga/outbox.

### 11.8. Bước 7 — Test thành công

Gọi coordinator qua test client được ủy quyền:

~~~http
POST /lab/enrollments
Content-Type: application/json
X-Lab-Token: REPLACE_WITH_AUTHORIZED_TEST_TOKEN

{"orderId":"order-lab-1001","learnerId":"learner-lab-7","courseId":"course-java-lab"}
~~~

**Bắt buộc:** endpoint trên chỉ là HTTP request **minh họa**; controller/security chưa được đưa vào skeleton. Cần tạo lab endpoint và xác thực thích hợp trước khi chạy. Không dùng body có PII thật.

Trước test, expected seats `available=3, confirmed=0`; sau thành công:

~~~sql
SELECT order_id, state FROM seata_order_lab.orders
WHERE order_id='order-lab-1001';

SELECT course_id, available, confirmed
FROM seata_inventory_lab.seats
WHERE course_id='course-java-lab';
~~~

**Kỳ vọng giả định:** một row order, seats `available=2, confirmed=1`, global transaction được đánh dấu completed/committed. Sau phase-2 cleanup, `undo_log` có thể đã rỗng; **không lấy undo_log=0 tại một thời điểm bất kỳ làm bằng chứng XID chưa từng chạy**.

### 11.9. Bước 8 — Test rollback có chủ đích

Trong **lab**, cấu hình inventory branch nhận test flag `X-Lab-Fail-After-Order=true` từ một endpoint được xác thực chỉ cho test, hoặc dùng test double đã được phê duyệt để ném exception **sau order branch local commit** nhưng **trước inventory branch thành công**.

~~~text
Global XID started
  order branch local COMMIT (order-lab-fail-1002 exists temporarily)
  inventory branch throws NO_AVAILABLE_SEAT / injected failure
  TM global ROLLBACK
  Seata TC instructs order RM rollback
  order undo_log restores before image; order row removed
  inventory unchanged
  global state reaches rollback-completed after retries, if necessary
~~~

**Không cố tình làm đầy RDS hoặc xóa TC production** để tạo lỗi. Chờ TC rollback hoàn tất hoặc timeout và xem failed/retrying status trước khi nghiệm thu.

~~~sql
-- Sau khi xác nhận global rollback đã hoàn thành:
SELECT COUNT(*) AS order_should_be_absent
FROM seata_order_lab.orders
WHERE order_id='order-lab-fail-1002';

SELECT available, confirmed FROM seata_inventory_lab.seats
WHERE course_id='course-java-lab';
~~~

**Expected:** order count **0**, inventory không thay đổi so với trước failed test. Nếu rollback kẹt và `undo_log` vẫn còn, báo FAIL và điều tra thay vì tự delete undo rows.

### 11.10. Bước 9 — Thử mất XID bằng integration test, không can thiệp production

Tạo một **HTTP client mock/stub** không propagates XID trong staging. Kết quả dự kiến:

- Order/inventory service kiểm `RootContext.getXID()` và **fail closed** khi thiếu XID trong branch bắt buộc tham gia global TX.
- Coordinator nhận exception và rollback thay vì âm thầm để một nhánh commit độc lập.
- Một integration test khác dùng đúng Feign instrumentation chứng minh **cả hai branches có cùng XID**.

**Không cố tạo rollback “pass” khi branch chưa đăng ký TC**. Trước khi tuyên bố framework làm việc, cần kiểm TC transaction/branch status và DB state.

### 11.11. Bước 10 — Kết quả lab và cleanup

| Phép kiểm | Bằng chứng |
| --- | --- |
| Build/dependency compatibility | Spring Boot/Cloud/SCA/Seata versions đúng BOM |
| TC reachable | Registry mapping/port 8091 đúng |
| XID propagation | Cùng XID trong coordinator và mỗi RM |
| Commit case | Orders row có, inventory giảm một |
| Rollback case | Orders row không còn, inventory không giảm |
| undo cleanup | Phase-2 completion sau thời gian phù hợp |
| Concurrent enrollment | Không có available<0 hoặc oversell |
| Failure injection | Mock/test feature được giới hạn ở staging |
| Log/security | Không lộ credentials, student data, XID từ public request |
| Cost/cleanup | Không còn resources lab tính phí ngoài kế hoạch |

Sau lab, dọn **chỉ** các business tables/schemas lab, TC lab, Nacos namespace/test service, pod/secret riêng và metrics/logs theo approval. **Không xóa bảng `undo_log`/`global_table`/`lock_table` trên instance TC đang phục vụ nhiều ứng dụng**, không xóa shared Nacos/RDS/VPC/RAM resources.

## 12. Fault model: timeout, commit chưa rõ và bẫy rollback

### 12.1. Global outcome khác phản hồi HTTP

Một client nhận `504 Gateway Timeout` khi `POST /enrollments` có thể rơi vào hai thực tế:

- **Case A:** TM/TC chưa commit, global rollback rồi, đơn hàng không tồn tại.
- **Case B:** các branches đã commit/global commit thành công, nhưng HTTP response mất.
- **Case C:** global transaction đang ở `Committing/CommitRetrying/RollbackRetrying`; TC cần thêm thời gian phục hồi.
- **Case D:** một RM không nhận XID hoặc write đi ngoài proxy nên **local commit xảy ra nhưng không được điều phối**.

Với cùng một client timeout, không thể đoán chính xác outcome. Bảo vệ bằng **stable idempotency key (order/enrollment attempt)** và endpoint tra trạng thái theo **authoritative business database**, không retry tạo order ID mới.

### 12.2. Ma trận lỗi và hành vi kỳ vọng

| Thời điểm/sự cố | AT | TCC/Saga/XA | Bằng chứng và xử lý |
| --- | --- | --- | --- |
| TM crash trước Begin XID | Chưa có global TX | Chưa có global TX | Local business request chưa được cam kết, retry key ổn định |
| TC inaccessible trước Begin | Không bắt đầu XID | Không bắt đầu | Fail fast/return 503; không lặng lẽ chạy không global TX |
| Branch mất XID | Có thể commit local ngoài AT | TCC resource có thể không đăng ký | Fail closed bằng assertion; contract tests |
| Network timeout sau branch local commit | TC có thể quyết định rollback | TCC/Saga step có thể đã xảy ra | Tra global/branch status, không tự gọi business reverse tùy tiện |
| AT `undo_log` thiếu | Không có before-image rollback | TCC/Saga không dùng `undo_log` AT | No-go, sửa DDL/proxy và kiểm trước khi enable |
| AT phase-2 undo gặp row bị writer khác đổi | Dirty-data/rollback conflict | N/A trong cùng semantics | Alert, điều tra dữ liệu, không tắt validation tùy tiện |
| AT global lock conflict | Branch có thể retry/timeout | TCC reserve xung đột theo app | Rút ngắn TX, sửa hot row, chọn chiến lược khác |
| TCC Cancel trước Try | Không phải TCC | Empty rollback/hanging | Fence/tombstone, không late Try |
| TCC Confirm retry | Không phải TCC | Có thể double charge/resource | Idempotent state machine/unique keys |
| Saga compensation không khả thi | Không phải AT undo | Workflow ở COMPENSATION_PENDING | Manual escalation/forward recovery |
| XA prepared branch và TC crash | Không phải XA | Locks có thể giữ đến recovery | HA TC/store, prepared XID investigation |
| RDS failover khi rollback | Rollback retry có thể bị kẹt | Retry branch/compensation tùy mode | Restore connectivity, TC retries, reconciliation |
| Payment provider đã charge | AT rollback DB **không undo charge** | Saga refund/void nếu API hỗ trợ | Business ledger/outbox và idempotency |
| ApsaraMQ publish ACK lost | Không thể tự rollback event | Saga event step cần dedupe | Outbox publisher retries cùng event ID |
| Caller retry POST sau 504 | Có thể lặp global TX mới | Có thể lặp TCC/Saga | Business request dedupe trước Begin |
| TC store mất trạng thái | Không biết global locks/branch | Có thể mất recovery context | Backup/HA store, disaster recovery drill |

### 12.3. Không swallow exception tại TM boundary

~~~java
// Anti-pattern: hệ thống đánh dấu giao dịch thành công dù branch lỗi.
@GlobalTransactional
public Result badEnroll(String orderId) {
    orderClient.create(orderId);
    try {
        inventoryClient.reserve(orderId);
    } catch (Exception ex) {
        return Result.failed("Inventory rejected"); // Có nguy cơ TM thấy normal return.
    }
    return Result.success();
}

// Pseudocode tốt hơn: exception đi ra global TX interceptor.
@GlobalTransactional(rollbackFor = Exception.class)
public Result enrollOrThrow(String orderId) {
    orderClient.create(orderId);
    inventoryClient.reserve(orderId); // throw on business failure
    return Result.success();
}
~~~

**Lưu ý:** Seata global rollback được quyết định bởi **transaction interceptor/result** của framework; kiểu code bắt exception, log rồi return success có thể làm mất tín hiệu rollback. Nếu hệ thống dùng business error codes, chuyển những error codes bắt buộc rollback thành exception ở TM boundary. Đồng thời, không dùng global TX cho flow đã trả 202 và xử lý async ngoài transaction lifetime.

### 12.4. Rollback conflict khác backend exception

- **Business exception** ở phase 1: TM yêu cầu rollback.
- **Global lock conflict**: nhánh không lấy global lock theo policy; có thể rollback/retry local.
- **Undo validation conflict**: current data khác recorded after image, có nguy cơ dirty write ngoài proxy. Không “force restore before image” nếu chưa biết ai là owner của cập nhật sau.
- **Rollback retry**: TC đang tiếp tục cố khôi phục. Một HTTP 500 từ client không có nghĩa rollback cuối cùng đã fail hoặc đã xong.
- **Unretryable failure**: cần DB/TC/operator can thiệp theo runbook, có bằng chứng.
- **TCC/Saga compensation failure**: business action/third-party API cần retry/corrective action, không chỉ giải quyết bằng một câu SQL update undo.

### 12.5. Timeout budget và số participants

Giả sử Seata global timeout được cấu hình 60 giây, nhưng mỗi service HTTP timeout 30 giây và một client retry 3 lần ở 2 tầng. Trên cùng flow có thể hết timeout toàn cục trong lúc client còn cố retry, tạo **các nhánh với trạng thái không mong muốn**. Phải tính:

\[
T_{\text{global}} > T_{\text{critical path expected}} + T_{\text{bounded retries}} + \text{margin},
\]

đồng thời **không đặt global timeout quá dài** vì AT global lock hoặc XA prepared locks kéo dài.

Một ví dụ ngân sách cho flow 3 nhánh **đồng bộ, ngắn**:

| Thành phần | Thời gian budget (ví dụ) |
| --- | ---: |
| Order DB write | 150 ms |
| Inventory RPC + DB write | 250 ms |
| Account RPC + DB write | 300 ms |
| TC overhead/network | 100 ms |
| Dự phòng biến động | 200 ms |
| **Tổng target** | **1.000 ms** |

Số trên là **mục tiêu lab giả định**, không phải latency chuẩn Seata/Aliyun. Nếu cổng thanh toán hoặc user interaction phải mất **vài phút**, đừng kéo AT/XA timeout lên hàng phút chỉ để bao trùm workflow; dùng Saga/outbox.

### 12.6. Idempotency ngoài phạm vi Seata

Ngay cả khi một XID commit đúng một lần, **client có thể tạo XID thứ hai** khi retry POST với business key mới. Do đó:

- `(tenant_id, enrollment_attempt_id)` unique ở RDS.
- Request hash kiểm cùng key/cùng payload.
- Business order ID và TCC reservation ID không thay đổi qua retries.
- Consumer of events từ committed transaction cần inbox dedupe.
- External provider idempotency key bắt buộc theo contract của provider.
- Không lấy `XID` làm business idempotency key duy nhất, vì XID mới sinh cho lần gọi mới.

## 13. Lựa chọn thay thế: transactional outbox, idempotent consumers và reconciliation

### 13.1. RDS transaction + event intent có thể giải quyết bài toán nhỏ hơn

Nếu mục tiêu chỉ là **sau khi order commit thì phải phát event**, Seata distributed TX **không cần thiết**. Một local transaction ghi `orders` và `event_outbox` cùng lúc:

~~~mermaid
sequenceDiagram
  participant API as Spring Boot order-service
  participant RDS as RDS MySQL
  participant PUB as Outbox publisher
  participant MQ as ApsaraMQ
  participant INV as Inventory consumer
  API->>RDS: BEGIN; INSERT order + event_outbox
  RDS-->>API: COMMIT
  API-->>API: Return 202 / operation ID
  PUB->>RDS: Claim PENDING event
  PUB->>MQ: Publish stable event_id
  MQ-->>PUB: ACK (or timeout unknown)
  PUB->>RDS: Mark SENT after ACK
  MQ->>INV: At-least-once delivery
  INV->>INV: Processed-event dedupe + DB TX
  INV-->>MQ: Consumer ACK after commit
~~~

**Commit thành công của RDS đảm bảo event intent tồn tại**; publisher chạy sau commit và retry khi MQ unavailable. Broker ACK mất có thể tạo duplicate send, vì vậy consumer phải **idempotent**. Đây không phải global atomic commit giữa RDS và MQ: nó đảm bảo **eventual reliable delivery** trong giới hạn RDS/outbox retention, retry và operations.

### 13.2. Schema outbox tối giản

~~~sql
-- Chỉ dành cho database lab; không chạy trên RDS production.
CREATE TABLE event_outbox (
  event_id VARCHAR(128) NOT NULL PRIMARY KEY,
  aggregate_id VARCHAR(64) NOT NULL,
  aggregate_version BIGINT NOT NULL,
  event_type VARCHAR(64) NOT NULL,
  payload JSON NOT NULL,
  state VARCHAR(20) NOT NULL DEFAULT 'PENDING',
  attempts INT NOT NULL DEFAULT 0,
  next_attempt_at DATETIME(6) NULL,
  created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  sent_at DATETIME(6) NULL,
  KEY ix_pending (state, next_attempt_at, created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
~~~

Việc gửi event cần có trạng thái `PENDING / SENDING / SENT / ERROR_REVIEW`, claim lease/CAS và retention. Không đánh dấu SENT trước broker ACK; nếu crash sau ACK nhưng trước SENT, re-drive có thể phát hai broker messages cùng event ID — downstream dedupe theo business key.

### 13.3. Consumer idempotent và giới hạn external side effect

~~~sql
-- DB của consumer trong lab.
CREATE TABLE processed_events (
  consumer_name VARCHAR(64) NOT NULL,
  event_id VARCHAR(128) NOT NULL,
  processed_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  PRIMARY KEY (consumer_name, event_id)
) ENGINE=InnoDB;
~~~

Trong **cùng transaction consumer DB**, insert marker nếu chưa có và thực hiện side effect local; commit rồi mới ACK message/commit offset. Nếu cả marker và business state không cùng transaction, crash có thể làm mất effect hoặc tạo duplicate. Với email/payment API ngoài DB, cần provider idempotency hoặc **outbox tiếp theo**, không coi transaction RDS có thể rollback email đã gửi.

### 13.4. So sánh outbox và Seata AT

| Tiêu chí | **Seata AT** | **Outbox + event-driven** |
| --- | --- | --- |
| Business flow | Đồng bộ nhiều branches tham gia global XID | Bất đồng bộ, nhiều local commits |
| Latency API | Chờ các RPC/transaction outcome | Có thể trả 202 sau local durable commit |
| Atomicity giữa DBs | Điều phối global rollback theo AT mode | Eventual consistency và compensation |
| Failure model | Global locks/undo/TC availability | Retries, duplicate events, backlogs, reconciliation |
| Thích hợp | Flow ngắn, vài RDS JDBC đã kiểm soát | Notification, workflow dài, mixed resources |
| Độ phức tạp | DataSource proxy, TC state và locks | Outbox dispatcher, inbox/dedupe và state machine |
| Bảo mật | TC/XID/undo logs/private RPC | MQ identities/outbox payload protection |
| Observability | XID/branch/global status | Event ID, outbox age, consumer lag |
| SLO | Short-lived global transaction | Time-to-convergence và backlog freshness |

**Không xem outbox là “kém đúng” hoặc Seata là “luôn đúng hơn”**: chúng phục vụ **consistency contracts khác nhau**. Nếu yêu cầu có thể chấp nhận trạng thái PENDING, outbox/Saga thường hợp với cloud-native messaging và external dependencies hơn.

### 13.5. Reconciliation là hàng rào cuối

Ví dụ scheduler theo khoảng thời gian:

~~~text
For all PAID orders older than allowed convergence threshold:
  if enrollment entitlement missing:
    verify event_outbox and consumer receipts
    re-drive event idempotently or open incident
  if seat reservation still PENDING too long:
    inspect saga/TC state and owner-approved compensation
  if payment duplicated:
    compare provider ledger and internal payment_attempt_id
    stop automatic retry; escalate refund/adjustment

Never blindly UPDATE balances or DELETE orders to hide mismatches.
~~~

Đối soát phải có **scope/time window/business key**, metrics count và output action được audit. Không chỉ nhìn Seata TC hiển thị “global completed” để kết luận cổng thanh toán hoặc enrollment email cũng thành công.

## 14. Vận hành Seata TC trên Alibaba Cloud: HA, metrics, logs và DR

### 14.1. Các dependency trong production

| Phụ thuộc | Rủi ro | Yêu cầu |
| --- | --- | --- |
| **Seata TC pods** | Crash, mất kết nối, rolling upgrade | Nhiều replicas/health probes/graceful shutdown |
| **TC state store** | DB failover, disk/Redis persistence mất state | HA backup, recovery test, không dùng file mode một node làm production HA |
| **Nacos/MSE registry** | Sai namespace/group, discovery fail | Redundant registry endpoints, private VPC, auth/monitor |
| **Business RDS** | Transaction stalls, undo_log growth, lock waits | RDS HA, slow query, schema/undo retention |
| **RPC between services** | Timeout/partition, XID lost | Retries có budget, XID propagation tests, tracing |
| **ACK pods / ECS** | Pod churn, service restarts | Connection draining, readiness, HPA có quota |
| **ApsaraMQ** | Event retries/lag | Outbox/inbox, DLQ và tách transaction boundary |
| **Secrets/RAM** | Lộ TC credentials, DB password | KMS/Secrets Manager, least privilege, rotation |
| **CloudMonitor/SLS** | Thiếu bằng chứng incident | Alert on global retries/timeouts/locks/undo |
| **Billing** | TC nodes, DB/network/storage/logs tăng | Budget/headroom và deprovisioning |

### 14.2. File, DB, Redis và Raft store của TC

Tài liệu Seata v2.6 mô tả:

- **File mode**: phù hợp standalone/simple lab, lưu sessions ra local files. Không có cluster durability tự động nếu pod disk ephemeral.
- **DB mode**: có thể dùng chung state/global locks trên database, phù hợp HA khi DB cũng HA; thêm latency và maintenance burden.
- **Redis mode**: phù hợp high-throughput, nhưng phải cấu hình Redis persistence/HA để tránh mất transaction state khi restart.
- **Raft mode**: cơ chế đồng thuận tích hợp state/storage giữa TC nodes; triển khai phải theo topology/number of voters/persistent volumes đúng tài liệu.

**Không có “tốt nhất mặc định”**. Cân nhắc **RPO/RTO cho transaction state**, vị trí AZ, private networking, backup, consistency và cách khôi phục sau quorum loss. Seata TC state mất có thể nghiêm trọng hơn việc thiếu monitoring: RM còn undo nhưng không biết phải commit hay rollback.

### 14.3. Metrics/alerts tối thiểu

| Metric / signal | Nguồn | Vì sao cần |
| --- | --- | --- |
| Active global transactions | TC/Seata console/metrics | Có nhiều XIDs kéo dài không |
| Commit/rollback count và rate | TC logs/metrics | Nhịp và failure rate |
| Global timeout count | TC/TM | Flow vượt deadline |
| `Committing/CommitRetrying/RollbackRetrying` kéo dài | TC status table/console | Branch đang kẹt phục hồi |
| Global lock conflicts/retries | TC/RM | Hot-row contention, throughput giảm |
| Branch registration failures | RM/TC | XID/registry/proxy misconfiguration |
| `undo_log` row count/age/bytes | Business RDS | Rollback state chưa cleanup, retention issue |
| RDS lock waits/deadlocks | RDS metrics/slow logs | AT/XA contention |
| XA prepared/in-doubt transaction count | DB engine/ops API | Có resources đang bị giữ |
| TCC fence / Saga state backlog | Business DB/state engine | Retry/compensation kẹt |
| CPU/memory/network/p99 RPC latency | TC pod/ACK/CloudMonitor | Saturation/failover |
| XID + trace correlation | SLS/OpenTelemetry logs | Truy vết nguyên nhân xuyên service |
| Outbox pending age/DLQ | DB/MQ | E2E reliability ngoài Seata |
| RDS failover, TC store errors | CloudMonitor/DB audit | Khôi phục sau sự cố |
| Cost by resource group | Billing/Cost Center | Chi phí môi trường lab/production |

### 14.4. Global timeout và lock contention

Nếu workload có `hot row` như một record thống kê ghế cho tất cả học viên, mỗi global TX đều update record đó, tạo **global-lock hotspot**. Tăng số ACK pods có thể **tăng lock conflicts**, không tăng throughput. Cách xử lý:

1. Thu nhỏ transaction critical section, giảm số branches/RPC.
2. Tránh thao tác đọc lâu, external HTTP blocking ở trong global TX.
3. Phân bổ dữ liệu/partition theo business key nếu hợp invariant.
4. Dùng **reservation owner** với local atomic conditional update và outbox thay vì global TX cho every request.
5. Tune lock retry/timeout **sau khi đo**, không tăng vô hạn.
6. Kiểm SQL indexes và RDS row lock spans; transaction slow gây kéo dài global lock.
7. Với TCC, reserve capacity theo business key thay vì global DB row hotspot nếu hỗ trợ.

### 14.5. Recovery và thao tác console nguy hiểm

Seata 2.6 Console có khả năng **stop/retry global transaction, sửa trạng thái, delete transaction/branch/global lock**. **Không dùng Force Delete Global Transaction/Global Lock để “dọn đỏ dashboard”**: tài liệu cảnh báo có thể gây **dirty writes**, vì xóa state/lock trước khi rollback hoàn tất làm mất hàng rào consistency.

Runbook tối thiểu khi rollback kẹt:

1. Định danh XID, branch ID, service/RDS, global status và thời điểm timeout.
2. Chụp evidence/tracing, kiểm **business key** và phía nào authoritative.
3. Kiểm TC/RDS connectivity, error logs, schema and `undo_log` availability.
4. Kiểm row hiện tại, after-image validation, writer ngoài proxy và lock waits.
5. Khôi phục dependency/permission/network trước, cho TC retry theo chính sách nếu lỗi tạm.
6. Nếu trạng thái không tự phục hồi, DBA/SRE và business owner cùng duyệt action có thể làm.
7. Không force rollback/delete khi chưa biết external side effects (charge/refund/notification).
8. Sau recovery, đối soát order–seat–payment–enrollment theo stable IDs.
9. Ghi root cause/preventive actions và kéo các testcase thành regression tests.

### 14.6. Security, privacy và multi-tenant isolation

- **Seata RPC/Console không phơi trực tiếp ra Internet**; dùng private networking, service credentials/mTLS nếu deployment hỗ trợ.
- Nacos/MSE registry và TC store được đặt trong **VPC và namespace/config scopes** có IAM/RAM least privilege.
- TC Console và DB cần auth, audit người có thể **force delete global lock**.
- XID là internal transaction context; đừng tin XID từ user-supplied header hoặc cho client Internet chọn global transaction.
- `undo_log` có thể chứa **before/after images của dữ liệu nhạy cảm**, kể cả PII/payment fields. Bảo vệ backup, disk encryption, log access và retention; không export rollback_info ra ticket công khai.
- Traces cần `trace_id, xid, branch_id, service, status` nhưng **không cần raw learner name/email/payment data**.
- Mỗi tenant có business auth/data ownership riêng; Seata **không thực thi tenant authorization** chỉ vì các branches cùng XID.
- Security group/whitelist của RDS, Nacos và TC phải tối thiểu; giữ Secrets Manager/KMS cho credentials thay vì Git/Java source.

### 14.7. Chi phí và hiệu năng

\[
C_{\text{Seata architecture}} \approx
C_{\text{TC compute+HA}}
+C_{\text{TC state DB/Redis}}
+C_{\text{business RDS overhead}}
+C_{\text{network/RPC}}
+C_{\text{logs+monitoring}}
+C_{\text{operations/DR}}.
\]

AT thêm **before/after image queries, `undo_log` writes, global lock coordination** và phase-2 cleanup; XA có thể tăng **DB lock duration/blocked queries**; Saga/TCC thêm **business-state tables/compensations** và code/operations. Không dùng chi phí tính theo số lines Java thay cho đo **accepted throughput, P95 latency, RDS IOPS, lock wait, restart recovery duration và cost per successful enrollment**.

Trong Alibaba Cloud, tài nguyên tính phí riêng tùy sản phẩm/Region/instance (ACK nodes, RDS, Tair, Nacos/MSE, SLS, CloudMonitor). **Seata OSS là phần mềm**, nhưng **hạ tầng và vận hành nó không miễn phí**.

## 15. Troubleshooting: Seata không rollback hoặc giao dịch bị kẹt

### 15.1. Tra cứu theo triệu chứng

| Triệu chứng | Nguyên nhân thường gặp | Bước kiểm chứng và xử lý |
| --- | --- | --- |
| `@GlobalTransactional` chạy nhưng XID null | Annotation không qua Spring proxy, starter/auto-config thiếu, disabled | Kiểm bean proxy, dependencies, transaction interceptor, starter logs |
| Coordinator có XID nhưng inventory branch không có | HTTP/Feign interceptor không truyền/rebind XID | Log phía nhận, kiểm transport/framework integration, fail closed |
| Branch local commit nhưng không rollback | RM không đăng ký global transaction, DataSource bypass | Kiểm TC branch table, actual proxied datasource, rollback test |
| `undo_log` table not found | Thiếu AT DDL trong **business schema** | Tạo từ đúng Seata version script sau approval |
| `undo_log` quá nhiều rows | Phase-2 cleanup/TC communication lỗi, transactions kẹt | Kiểm XID statuses, cleanup worker, RM connectivity; không delete thủ công |
| Rollback báo dirty data | Writer ngoài proxy thay current image sau phase 1 | Điều tra business key/after image/SQL writers, manual reconciliation |
| Global lock timeout | Hot row, local lock + global lock contention, retry budget | Rút ngắn TX, giảm participants, tránh hotspot, tune từ metrics |
| XA prepared locks giữ quá lâu | TC unavailable hoặc branch in-doubt | Kiểm XA state/TC recovery; DBA điều phối, tránh force commit riêng lẻ |
| TCC Cancel không chạy đúng | Không đăng ký resource, wrong action name, exception | Kiểm TCC registration, Try/Confirm/Cancel interface, branch logs |
| TCC Confirm chạy hai lần | Callback/retry không idempotent | Unique/fence + state transition guards |
| TCC late Try giữ tài nguyên sau Cancel | Thiếu empty rollback/hanging fence | `tcc_fence_log` và tombstones, integration tests |
| Saga rollback xong email vẫn gửi | Email là side effect irreversible | Business compensation/notification workflow, audit |
| Saga state machine kẹt | Compensation API lỗi/timeout, state logs không ghi bền | State engine logs, retry/recovery/manual intervention |
| `@Transactional` trong branch không hoạt động | Self-invocation, sai transaction manager, method visibility | Test transaction boundaries and Spring AOP |
| Gọi internal service trả error code nhưng TM commit | Exception bị catch/normalize thành success | Re-throw mapped business exception tại TM boundary |
| Dùng Nacos nhưng không tìm được TC | Namespace/group/application/cluster/vgroup mapping sai | So registry entries, service.vgroupMapping, network port |
| TC connection timeout 8091 | VPC/security group/DNS/service name/network policy | Private connectivity, health, cluster routing |
| Seata Console 7091 không tồn tại | Copy ví dụ Seata 1.5.x sang 2.4+ | Kiểm NamingServer/Console version/port đúng |
| Upgrade Seata mất startup | BOM version mismatch, duplicate starters/classes | Xem dependency tree và theo upgrade guide/compatibility tests |
| TC pod restart mất trạng thái | Store=file trên ephemeral filesystem, store không HA | DB/raft/HA storage, backup + restore drill |
| Redis TC store restart mất data | Persistence/replication setup yếu | Xem Redis durability config, recovery runbook |
| RDS failover làm rollback retry | RM datasource reconnect chưa kịp | Phục hồi connections, theo dõi TC status và undo logs |
| Global transaction đã COMMITTED nhưng order có duplicate | Caller retry tạo XID mới không có idempotency | Stable business key, RDS uniqueness |
| MQ event bị gửi hai lần | Publish timeout/ACK loss, producer retry | Transactional outbox + consumer idempotent marker |
| Payment đã charge nhưng AT rollback order | External API không tham gia DB transaction | Reconciliation, refund/void theo provider policy |
| Source code sử dụng Seata nhưng service không cần global TX | Dùng tool để thay business ownership boundary | Gộp local TX hoặc chọn Saga/outbox đơn giản hơn |
| Log hiển thị success nhưng business state sai | Chỉ kiểm TC status, thiếu invariants | Query order-seat-account-payment/ledger bằng business IDs |
| Ứng dụng p95 tăng sau bật Seata | Undo images, DB locks, TC RPC, nhiều branches | Load test, traces, RDS locks, hotspot analysis |
| Chi phí RDS/CloudMonitor tăng | Undo_logs, TC DB load, logs/traces high cardinality | Retention/budget/observability sampling đúng |

### 15.2. Runbook điều tra rollback thất bại

1. Xác nhận **Region, Seata/SC Alibaba versions, TC node, transaction group, RDS instance IDs**.
2. Lấy **XID/branchIds và traceId** của operation (không tiết lộ dữ liệu cá nhân).
3. Kiểm XID status: `Begin, Committing, CommitRetrying, Rollbacking, RollbackRetrying, TimeoutRollbacking` hoặc trạng thái version cụ thể.
4. Kiểm **các branches đã đăng ký**; nếu thiếu một branch, kiểm XID propagation/auto-proxy.
5. Kiểm `undo_log` ở từng RM business DB (không nhầm TC DB), global lock và current row status.
6. Đối chiếu **request/response timeout** và mọi ngoại lệ bị swallow ở TM.
7. Kiểm RDS connectivity/row locks/deadlocks và TC state store/registry health.
8. Nếu rollback báo dirty write, khoanh vùng **writers không qua Seata proxy** và thao tác batch/admin.
9. Không tự **force delete XID/lock** hoặc sửa `undo_log.rollback_info`; bảo toàn chứng cứ cho DBA/SRE.
10. Khôi phục dependencies, quan sát retry automatic theo policy; khi cần, thực hiện retry/manual control **có phê duyệt** theo Seata Console guide.
11. Đối soát **business invariant** (còn bao nhiêu ghế, order status, wallet ledger, payment provider charge).
12. Nếu compensation không thể hoàn tất, tạo incident/corrective action thay vì chỉ trả 200 cho client.
13. Sau phục hồi, ghi số transactions bị ảnh hưởng, RPO/RTO và thiếu sót tests/configuration.
14. Bổ sung regression test cho failure window vừa gặp; không xem “TC status green” là đủ.

### 15.3. SQL kiểm tra chỉ đọc trong database lab

~~~sql
-- CHỈ query lab, không sửa hoặc xóa undo_log.
SELECT COUNT(*) AS orders_count FROM seata_order_lab.orders;

SELECT course_id, available, confirmed
FROM seata_inventory_lab.seats
WHERE course_id='course-java-lab';

-- Nếu undo cleanup kẹt, chỉ xem metadata; không đọc raw rollback_info
-- vì nội dung có thể chứa before/after images nhạy cảm.
SELECT xid, branch_id, log_status, log_created
FROM seata_order_lab.undo_log
ORDER BY log_created DESC
LIMIT 20;

SELECT xid, branch_id, log_status, log_created
FROM seata_inventory_lab.undo_log
ORDER BY log_created DESC
LIMIT 20;
~~~

Các câu trên **chỉ phù hợp demo schema** đã tạo trong Mục 11. Cấu trúc/permissions của TC store khác và có thể thay theo version; không truy vấn `global_table` production với account không được cấp quyền.

## 16. Bài tập tình huống: kiến trúc phân tán trên Alibaba Cloud

### 16.1. Tình huống A — Hai RDS và một thanh toán ngoài hệ thống

Một nền tảng đào tạo có:

- `order-service` trên ACK dùng **RDS MySQL A**.
- `seat-service` trên ACK dùng **RDS MySQL B**.
- `payment-service` gọi **third-party PSP** có `authorize/capture/refund`, mức độ idempotency cần xác minh.
- `notification-service` gửi email qua service bên ngoài.
- Các services gọi qua OpenFeign, service discovery ở Nacos/MSE.
- Mục tiêu: không oversell, không double charge, API p95 dưới 400ms khi hệ khỏe, có thể chấp nhận `PENDING` tối đa 30 giây cho enrollment.
- Peak 800 enrollments/phút, hotspot vài courses; rollback MTTR cần dưới 15 phút, nhưng refunds có thể kéo dài.

**Nhiệm vụ:**

1. Phân loại consistency requirement cho `orders`, `seats`, `payments`, `notifications`.
2. Chỉ ra bước nào có thể nằm trong **local ACID** và bước nào không thể rollback qua Seata AT.
3. Vẽ một kiến trúc **Seata AT chỉ cho Order+Seat**, sau đó đánh giá transaction duration/hot row.
4. Vẽ một kiến trúc **seat reservation owner + outbox/Saga**; chọn phương án có RPO/business SLO hợp hơn.
5. Nếu dùng **TCC**, định nghĩa chính xác Try/Confirm/Cancel cho seat và PSP.
6. Tạo sequence cho failure: charge succeeded nhưng HTTP timeout, hệ thống không biết outcome.
7. Định nghĩa stable `payment_attempt_id` và unique constraints chống double charge.
8. Phân tích nếu TM rollback nhưng PSP đã capture — compensation nào được phép, ai phê duyệt?
9. Thiết kế **business status**: PENDING, SEAT_RESERVED, PAYMENT_AUTHORIZED, COMPLETED, COMPENSATION_PENDING, FAILED.
10. Nêu **XID propagation**, internal auth và không nhận XID do mobile client gửi.
11. Đề xuất metrics: TC retries, lock waits, outbox oldest age, payment reconciliation lag và oversell count.
12. Lập kế hoạch DR khi RDS failover giữa phase 1 và phase 2.
13. Đo backpressure/concurrency khi 10.000 học viên cùng đăng ký một khóa.
14. Lập cost analysis: thêm TC HA/store/undo logs so với Saga/outbox/queue.
15. Đưa ra quyết định và ghi **điều kiện bác bỏ** nếu load test cho thấy ngưỡng latency/lock conflicts vượt SLO.

**Hướng giải phù hợp thường là:** quyền sở hữu capacity đặt ở seat-service và thực hiện **atomic conditional reserve** ngay tại RDS của nó; dùng **idempotency/outbox/Saga** cho payment/enrollment dài và external side effects. Seata AT có thể phù hợp một **đoạn ngắn giữa các RDS** nếu scope được kiểm và hot row chưa là bottleneck. Không có duy nhất một kiến trúc đúng; quyết định phải dựa trên **nghiệp vụ và phép thử**.

### 16.2. Tình huống B — TC crash giữa giao dịch

Giả sử order-service đã local commit business row + undo; inventory-service đang chờ global lock. TC pod chính restart và Nacos registry cập nhật trễ. Người học phải:

- Phân biệt TC **file store** với **DB/raft HA** và điều gì xảy ra khi mất local files.
- Chỉ ra global/branch status và undo logs cần bảo toàn.
- Xác định client retry có tạo XID mới không, và cách business idempotency ngăn duplicate order.
- Giải thích vì sao **force delete global lock** có thể tạo dirty write.
- Lập recovery drill trên **staging**, kiểm failover không làm data diverge.
- Kiểm **global timeout** và local HTTP timeouts.
- Ghi RTO/RPO cho coordinator state và business transaction.
- Đưa ra evidence hậu recovery: order/inventory invariants, failed branches, user impact.

### 16.3. Rubric đánh giá bài tập/lab

| Tiêu chí | Bằng chứng đạt |
| --- | --- |
| Giải thích giao dịch | `@Transactional` local vs Seata global XID rõ ràng |
| TC/TM/RM | Đúng vai trò, branch registration, global decision |
| AT | Phase 1 local commit/undo/global lock và phase 2 cleanup/rollback |
| Isolation | Phân biệt global dirty read/write và DB row lock |
| TCC | Try/Confirm/Cancel + fence/idempotent/empty rollback/hanging |
| Saga | Forward/compensations, lack of isolation, manual recovery |
| XA | Prepare/lock duration và in-doubt recovery |
| Versioning | Spring Boot/Cloud/SCA/Seata theo BOM/upgrade checks |
| Cloud deployment | ACK/ECS, Nacos, RDS business/TC stores và HA/security |
| Integration | Seata proxy, XID through Feign, exceptions propagation |
| Data correctness | Commit/rollback lab, business invariants và idempotency |
| Recovery | Không force delete state, có DB/TC/Seata status evidence |
| Alternative | Outbox/reconciliation đúng lúc, không lạm dụng Seata |
| Observability | XID/branch, undo, lock retry, RDS p95, MQ lag |
| Safety/cost | Lab riêng, secret protection, cleanup và budget |

## 17. Câu hỏi tự kiểm tra

1. Vì sao `@Transactional` không rollback một HTTP request ở service khác?
2. TC, TM, RM và XID khác nhau ở đâu?
3. Nếu API coordinator tự đóng vai RM cho DB, có được phép đồng thời là TM không?
4. Seata TC khác Nacos/MSE registry về nhiệm vụ gì?
5. Trong AT phase 1, local RDS transaction có commit chưa?
6. `undo_log` dùng ở DB nào, có phải chỉ ở TC store không?
7. Trước và sau image giúp rollback AT ra sao?
8. Global lock khác InnoDB row lock ở điểm nào?
9. Mọi `SELECT` trong AT đều được globally isolated theo `READ COMMITTED` không?
10. Vì sao writer ngoài Seata proxy có thể làm AT rollback xung đột?
11. AT rollback có khôi phục được email đã gửi hoặc charge PSP không?
12. Tại sao `undo_log` phải được ghi **cùng local transaction** với business data?
13. Seata AT có cần SQL/primary key hỗ trợ không?
14. Điều gì xảy ra nếu DataSource bị double-proxy?
15. `@GlobalTransactional` tự truyền XID qua một custom queue consumer sau 10 phút không?
16. Vì sao exception bị catch rồi return có thể dẫn tới global commit?
17. TCC Try/Confirm/Cancel tương ứng với hành động giữ chỗ nào?
18. TCC empty rollback có nghĩa là gì?
19. Nếu Cancel tới trước Try, cần làm gì để ngăn late Try?
20. `tcc_fence_log` giúp giải quyết những lỗi nào?
21. Khi Saga compensation gửi refund, refund có phải rollback nguyên tử DB ban đầu không?
22. Saga có isolation tự động giữa các bước local commits không?
23. Vì sao Saga nên dùng versioned states/semantic locks?
24. XA giữ resource ở giai đoạn nào và vì sao throughput có thể giảm?
25. Khi nào local `@Transactional` tốt hơn mọi mode Seata?
26. Với order + outbox cùng RDS, Seata có bắt buộc chỉ để gửi message không?
27. Outbox publisher có thể gửi duplicate khi broker ACK mất không?
28. Vì sao consumer phải dùng durable event ID/inbox dedupe?
29. Có thể dùng XID làm idempotency key cho một user retry POST mới không?
30. Spring Cloud Alibaba `2025.0.0.0` dùng Spring Boot/Seata version nào trong release matrix?
31. Seata v2.6 Console/NamingServer khác hướng dẫn v1.5 như thế nào?
32. Vì sao không cài trực tiếp seata-spring-boot-starter v2.6 bên cạnh SCA starter quản lý v2.5?
33. Seata TC file storage có phù hợp HA trên ACK với ephemeral disks không?
34. TC DB mode cần nhóm bảng nào và khác `undo_log` như thế nào?
35. XID ở coordinator có nhưng branch service không thấy thì kiểm tra gì?
36. RDS failover giữa global rollback có thể dẫn tới trạng thái gì?
37. Có thể xóa global lock bằng Console để hết cảnh báo rồi coi là khôi phục thành công không?
38. Chỉ số nào giúp phát hiện global transactions kẹt hoặc undo cleanup chậm?
39. Payment external API đã thành công nhưng HTTP 504: hành động an toàn kế tiếp là gì?
40. Nếu enrollment PENDING 30 giây được chấp nhận, kiến trúc nào thường hợp với async workflows?
41. Hot row inventory khiến global lock conflict, tăng pods có thể cải thiện không?
42. Tại sao Seata không thay thế phân quyền tenant trên RDS?
43. Khi phase 2 AT rollback báo dirty-data conflict, có nên tắt data validation để cưỡng ép rollback không?
44. Vì sao metrics “global transaction committed” chưa đủ chứng minh học viên được cấp quyền?
45. Lab nào chứng minh khác nhau giữa lỗi RM không nhận XID và lỗi branch thất bại nhưng có XID?

**Gợi ý đáp án:** (1) chỉ local resource; (2) coordinator/originator/participant/transaction ID; (3) có; (4) discovery/config vs transaction coordination; (5) đã commit; (6) mỗi business DB AT; (7) lưu snapshot để undo; (8) TC coordination vs DB lock; (9) không; (10) bypass global lock/ảnh dữ liệu bị đổi; (11) không; (12) atomic rollback information; (13) có; (14) interceptor/undo không ổn định; (15) không; (16) interceptor không thấy failure; (17) reserve/confirm/release; (18) Cancel đến khi Try chưa ghi; (19) fence/tombstone; (20) idempotent, hanging, empty rollback; (21) không, nghiệp vụ bù trừ; (22) không; (23) trạng thái trung gian có thể bị nhìn thấy; (24) sau XA prepare; (25) tất cả changes trong cùng DB; (26) không, outbox; (27) có; (28) chống duplicate business effect; (29) không, mỗi global request có XID khác; (30) Boot 3.5.0/Seata 2.5.0; (31) từ 2.4 console tách NamingServer 8081; (32) incompatibility/double starter; (33) không; (34) global/branch/lock/distributed_lock/vgroup vs business undo; (35) Feign/interceptor/config; (36) rollback retry; (37) không, dirty writes; (38) XID/branch retries/undo count+age; (39) tra authoritative payment status và dedupe; (40) Saga/outbox; (41) không, có thể tệ hơn; (42) Seata chỉ phối hợp transaction; (43) không, điều tra; (44) cần business ledger/consumer state; (45) assertion XID branch vs rollback integration test.

## 18. Tổng kết và tài liệu chính thức

### 18.1. Những điều cần ghi nhớ

**Seata hữu ích khi bài toán thật sự cần phối hợp nhiều nhánh giao dịch, nhưng không thay thế thiết kế data ownership, idempotency hay recovery plan.**

- `@Transactional` chỉ xử lý một transaction scope local thông thường; `@GlobalTransactional` dùng Seata TM/TC/RM để phối hợp các branches được hỗ trợ.
- **AT** có **phase 1 local commit + undo_log + global lock** và phase 2 commit cleanup hoặc rollback từ before image. **AT không bảo đảm strict global read isolation mặc định**.
- **TCC** dùng Try/Confirm/Cancel do business định nghĩa; cần xử lý idempotent retry, empty rollback, hanging và reservation ledger.
- **Saga** là chuỗi local commits và compensations; phù hợp các bước dài, các external APIs, nhưng **không có isolation tự động**.
- **XA** dùng XA prepare và có thể giữ locks/resources chờ global decision; phù hợp use cases ngắn với XA-capable DB, cần recovery cho in-doubt transactions.
- Trên Alibaba Cloud, Seata TC chạy trên ACK/ECS; Nacos/MSE làm registry/config, RDS lưu business data/undo và TC HA store riêng; RAM/Secrets/VPC/SLS/CloudMonitor giúp vận hành an toàn.
- **Spring Cloud Alibaba/Seata phải đúng BOM/SDK matrix**; phiên bản server/console/SQL scripts thay đổi. Không ghép tùy ý các snippets từ Seata 1.x và 2.x.
- Với payment, email, MQ và tác vụ lâu, cân nhắc **outbox + idempotent consumer + Saga/reconciliation** thay vì kéo XID qua workflow async.
- XID/transaction commit status **không thay** business invariants; sau sự cố phải đối soát order, seats, wallet và provider ledger.
- Đánh giá latency, RDS lock contention, global timeout, TC recovery, HA/DR và chi phí trước khi rollout production.

### 18.2. Spring Cloud Alibaba chính thức

- [Spring Cloud Alibaba 2025.x — Release Notes và bảng Spring Boot/Cloud/Seata compatibility](https://sca.aliyun.com/en/docs/2025.x/overview/version-explain/)
- [Spring Cloud Alibaba 2025.x — Seata Quick Start, starter, Nacos, Feign/XID propagation](https://sca.aliyun.com/en/docs/2025.x/user-guide/seata/quick-start/)
- [Spring Cloud Alibaba — Seata Advanced Guide](https://sca.aliyun.com/en/docs/2025.x/user-guide/seata/advanced-guide/)
- [Spring Cloud Alibaba GitHub — releases và examples](https://github.com/alibaba/spring-cloud-alibaba/releases)

### 18.3. Apache Seata: cơ chế và triển khai

- [Apache Seata — What Is Seata? AT, TCC, Saga, XA](https://seata.apache.org/docs/overview/what-is-seata/)
- [Apache Seata — AT Mode, before/after images, write isolation](https://seata.apache.org/docs/dev/mode/at-mode/)
- [Apache Seata — Transaction Isolation trong AT](https://seata.apache.org/docs/user/appendix/isolation/)
- [Apache Seata — TCC Mode và Try/Confirm/Cancel](https://seata.apache.org/docs/user/mode/tcc/)
- [Apache Seata — TCC Fence, idempotence/empty rollback/hanging](https://seata.apache.org/blog/seata-tcc-fence/)
- [Apache Seata — Saga Mode và compensation](https://seata.apache.org/docs/user/mode/saga/)
- [Apache Seata — XA Mode và database locking trade-off](https://seata.apache.org/docs/v2.0/user/mode/xa/)
- [Apache Seata v2.6 — Beginner Deployment Guide, TC storage, datasource auto-proxy](https://seata.apache.org/docs/ops/deploy-guide-beginner/)
- [Apache Seata — High Availability deployment](https://seata.apache.org/docs/ops/deploy-ha/)
- [Apache Seata — Nacos configuration center](https://seata.apache.org/docs/user/configuration/nacos/)
- [Apache Seata — Parameter Configuration: timeout/undo/proxy/locks](https://seata.apache.org/docs/user/configurations/)
- [Apache Seata — Transaction Control and Global Lock Console (dangerous operations)](https://seata.apache.org/docs/user/console/transaction-control/)
- [Apache Seata — FAQ on datasource proxy and XID propagation](https://seata.apache.org/docs/overview/faq/)

### 18.4. Alibaba Cloud cho hạ tầng tham chiếu

- [Container Service for Kubernetes (ACK) documentation](https://www.alibabacloud.com/help/en/ack/)
- [ApsaraDB RDS for MySQL documentation](https://www.alibabacloud.com/help/en/rds/)
- [Microservices Engine (MSE) documentation](https://www.alibabacloud.com/help/en/mse/)
- [Simple Log Service (SLS) documentation](https://www.alibabacloud.com/help/en/sls/)
- [CloudMonitor documentation](https://www.alibabacloud.com/help/en/cloudmonitor/)
- [Resource Access Management (RAM) documentation](https://www.alibabacloud.com/help/en/ram/)
- [ApsaraMQ for RocketMQ documentation](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/)

**Khi triển khai thật**, kiểm tra **Seata release + SCA BOM, data source/driver, TC store HA, network/private access, RDS engine support matrix, SQL scripts, SDK/XID propagation, load-test outcome và giá theo Region**. Bài học mô tả kiến trúc và thao tác **trên lab đã được ủy quyền**; không chạy DDL, fault injection, force delete global transactions hoặc rollback thử trên production.
