# Giao dịch phân tán, two-phase commit và tình huống bị chặn

## 1. Vì sao giao dịch phân tán khó hơn giao dịch trong một cơ sở dữ liệu?

Một giao dịch trong một cơ sở dữ liệu thường được quản lý bởi một transaction manager. Cơ sở dữ liệu có thể dùng log ghi trước (write-ahead log), khóa, version hoặc cơ chế tương đương để bảo đảm các thuộc tính ACID trong phạm vi của nó.

Một nghiệp vụ thực tế có thể chạm tới nhiều hệ thống độc lập. Ví dụ, tạo đơn hàng cần giữ tồn kho ở Inventory Service, ghi đơn ở Order Database và thu tiền ở Payment Service. Mỗi hệ thống có dữ liệu, tiến trình, log và thời điểm lỗi riêng. Nếu một bước thành công nhưng bước tiếp theo thất bại, trạng thái tổng thể có thể bị lệch.

**Giao dịch phân tán (distributed transaction)** là giao dịch phối hợp thay đổi trên nhiều resource manager hoặc dịch vụ sao cho kết quả cuối cùng tuân theo một quy tắc nhất quán chung. Một mục tiêu thường gặp là tính nguyên tử: các participant cùng commit hoặc cùng abort.

**Two-phase commit (2PC)** là giao thức commit nguyên tử gồm hai pha: *prepare* và *commit/abort*. Coordinator hỏi tất cả participant xem họ có thể commit hay không. Chỉ khi mọi participant trả lời YES, coordinator mới quyết định COMMIT. Nếu có NO hoặc không thể hoàn tất việc thu thập phiếu theo chính sách, coordinator quyết định ABORT.

2PC bảo vệ tính nguyên tử trong mô hình lỗi và giả định của giao thức, nhưng có một giới hạn quan trọng: participant đã PREPARED có thể bị chặn khi không liên lạc được với coordinator để biết quyết định cuối cùng. Đây là **blocking problem**.

Trong môn **Computer Science System Foundations**, chủ đề này kết nối giao dịch ACID, log bền vững, mạng, đồng bộ phân tán, phục hồi sau crash, nhất quán dữ liệu và thiết kế dịch vụ.

## 2. Phân biệt giao dịch cục bộ và giao dịch phân tán

Một transaction cục bộ thường chỉ cần một resource manager điều phối các thao tác trong một phạm vi dữ liệu. Khi commit, transaction manager ghi nhận kết quả theo cơ chế của hệ thống lưu trữ.

Một transaction phân tán có nhiều participant:

~~~text
Một nghiệp vụ: tạo đơn hàng
    |
    +--> Order Database
    |
    +--> Inventory Database
    |
    +--> Payment Resource Manager
    |
    +--> Loyalty / Credit Service
~~~

Nếu Order Database commit nhưng Inventory không giữ được hàng, hệ thống có thể tạo đơn không thể giao. Nếu Payment đã thu tiền nhưng Order Service timeout trước khi ghi trạng thái, khách hàng có thể thấy lỗi dù tiền đã bị trừ.

Không phải mọi chuỗi lời gọi giữa nhiều microservice đều là distributed transaction. Nếu các bước độc lập và chấp nhận trạng thái cuối cùng hội tụ, có thể dùng event-driven workflow hoặc Saga. 2PC phù hợp khi các resource manager hỗ trợ giao thức commit chung và nghiệp vụ thực sự cần quyết định nguyên tử.

## 3. Các vai trò trong two-phase commit

2PC có hai vai trò chính:

- **Coordinator (điều phối):** tạo transaction toàn cục, gửi yêu cầu prepare, thu thập phiếu, ghi quyết định COMMIT/ABORT bền vững và thông báo kết quả.
- **Participant / Resource manager (bên tham gia):** quản lý tài nguyên hoặc dữ liệu cục bộ, chuẩn bị transaction, trả lời YES/NO và thực hiện quyết định toàn cục.

Một ứng dụng có thể gọi transaction manager; transaction manager làm coordinator và điều phối các resource manager như database hoặc hệ thống hỗ trợ XA.

~~~mermaid
flowchart TD
    A["Application"]
    C["Transaction Coordinator"]
    P1["Participant 1<br/>Order DB"]
    P2["Participant 2<br/>Inventory DB"]
    P3["Participant 3<br/>Payment RM"]
    A --> C
    C <-->|"Prepare / Vote / Decision"| P1
    C <-->|"Prepare / Vote / Decision"| P2
    C <-->|"Prepare / Vote / Decision"| P3
~~~

Coordinator không nhất thiết là một máy chủ vật lý riêng. Nó có thể là thư viện hoặc tiến trình trong ứng dụng. Điều quan trọng là giao thức có một vai trò chịu trách nhiệm đưa ra quyết định toàn cục và lưu quyết định đó đủ bền vững để phục hồi.

## 4. Pha 1: Prepare và bỏ phiếu

Coordinator gửi thông điệp PREPARE tới tất cả participant. Mỗi participant kiểm tra xem transaction cục bộ có thể commit hay không.

Một participant chỉ nên trả lời **YES / PREPARED** sau khi:

1. Kiểm tra các điều kiện và ràng buộc cần thiết.
2. Hoàn thành các công việc cục bộ có thể làm trước commit.
3. Ghi trạng thái prepared vào log bền vững.
4. Giữ các khóa hoặc tài nguyên cần thiết để bảo đảm có thể commit sau này.
5. Đảm bảo có thể phục hồi trạng thái prepared sau khi process hoặc máy bị crash.

Nếu không thể bảo đảm commit, participant trả lời **NO** và có thể abort transaction cục bộ, giải phóng tài nguyên theo giao thức.

Phiếu YES là một cam kết giao thức, không chỉ là lời nói “hiện tại tôi thấy ổn”. Participant đã bước vào trạng thái không thể tự ý commit hoặc abort tùy ý; nó phải chờ quyết định toàn cục hoặc quy tắc phục hồi được giao thức cho phép.

## 5. Pha 2: Quyết định COMMIT hoặc ABORT

Sau khi thu thập phiếu:

- Nếu tất cả participant trả lời YES, coordinator ghi quyết định COMMIT vào log bền vững rồi gửi COMMIT tới các participant.
- Nếu có participant trả lời NO, hoặc coordinator không thể hoàn tất việc thu thập phiếu theo deadline/chính sách, coordinator có thể quyết định ABORT, ghi quyết định đó bền vững rồi gửi ABORT.

Coordinator phải ghi quyết định toàn cục bền vững **trước khi** gửi thông điệp quyết định cho participant. Nhờ vậy, nếu coordinator crash sau khi gửi cho một số participant, tiến trình phục hồi có thể đọc log và gửi lại cùng một quyết định.

~~~mermaid
sequenceDiagram
    participant C as Coordinator
    participant P1 as Participant 1
    participant P2 as Participant 2
    participant P3 as Participant 3

    C->>P1: PREPARE
    C->>P2: PREPARE
    C->>P3: PREPARE
    P1-->>C: YES (đã ghi PREPARED)
    P2-->>C: YES (đã ghi PREPARED)
    P3-->>C: YES (đã ghi PREPARED)
    Note over C: Ghi COMMIT bền vững
    C->>P1: COMMIT
    C->>P2: COMMIT
    C->>P3: COMMIT
    P1-->>C: ACK
    P2-->>C: ACK
    P3-->>C: ACK
~~~

Nếu bất kỳ participant nào trả NO, nhánh quyết định là ABORT:

~~~mermaid
sequenceDiagram
    participant C as Coordinator
    participant P1 as Participant 1
    participant P2 as Participant 2

    C->>P1: PREPARE
    C->>P2: PREPARE
    P1-->>C: YES
    P2-->>C: NO
    Note over C: Ghi ABORT bền vững
    C->>P1: ABORT
    C->>P2: ABORT
    P1-->>C: ACK
    P2-->>C: ACK
~~~

Một timeout trong pha thu thập phiếu có thể khiến coordinator chọn ABORT. Nhưng timeout không có nghĩa participant đã nhận ABORT; participant đang PREPARED có thể vẫn phải chờ thông điệp hoặc quá trình phục hồi.

## 6. Vì sao cần log bền vững?

Thông điệp mạng có thể bị mất, lặp hoặc đến trễ. Process và máy có thể crash rồi khởi động lại. Vì vậy, các bên cần lưu đủ trạng thái giao dịch để tiếp tục đúng giao thức sau phục hồi.

Coordinator thường cần lưu các thông tin như:

- Global transaction ID.
- Danh sách participant.
- Thời điểm bắt đầu và việc đã gửi PREPARE.
- Các phiếu YES/NO đã nhận.
- Quyết định COMMIT hoặc ABORT.
- Các participant đã được thông báo và xác nhận.

Participant thường cần lưu:

- Global transaction ID và transaction cục bộ.
- Trạng thái PREPARED.
- Tài nguyên/khóa đang giữ hoặc thông tin để phục hồi chúng.
- Quyết định COMMIT/ABORT đã nhận.
- Trạng thái hoàn tất và việc đã gửi ACK.

Định dạng record cụ thể phụ thuộc implementation. Điều quan trọng là log phải đủ bền vững và có thứ tự để phục hồi không suy ra một quyết định khác với quyết định đã công bố.

## 7. Thứ tự ghi log quyết định

Một quy tắc cốt lõi:

**Coordinator phải force/flush quyết định toàn cục vào durable log trước khi gửi quyết định đó ra mạng.**

Ví dụ commit:

~~~text
Coordinator:
  1. Nhận YES từ mọi participant.
  2. Ghi COMMIT(global_txn_id) vào durable log.
  3. Flush log theo durability contract.
  4. Gửi COMMIT tới participant.
  5. Thu ACK và ghi nhận hoàn tất.
~~~

Nếu coordinator gửi COMMIT trước khi ghi log rồi crash, participant có thể đã commit trong khi coordinator phục hồi lại không biết quyết định nào đã được gửi. Điều đó có thể khiến coordinator đưa ra quyết định mâu thuẫn.

Participant cũng phải ghi PREPARED bền vững trước khi trả YES. Nếu participant trả YES rồi mất trạng thái prepared khi crash, sau phục hồi nó có thể không còn đủ thông tin hoặc khóa để thực hiện COMMIT an toàn.

## 8. State machine của coordinator

Có thể mô tả coordinator bằng các trạng thái khái quát:

| Trạng thái | Ý nghĩa |
|---|---|
| INIT | Transaction toàn cục được tạo |
| WAIT | Đã gửi PREPARE và đang chờ phiếu |
| COMMIT_DECIDED | Đã ghi COMMIT bền vững |
| ABORT_DECIDED | Đã ghi ABORT bền vững |
| COMPLETED | Đã thông báo kết quả và hoàn tất theo chính sách |

Luồng chính:

~~~mermaid
stateDiagram-v2
    [*] --> INIT
    INIT --> WAIT: Gửi PREPARE
    WAIT --> ABORT_DECIDED: Có NO hoặc timeout theo chính sách
    WAIT --> COMMIT_DECIDED: Tất cả vote YES
    COMMIT_DECIDED --> COMPLETED: Gửi COMMIT, thu ACK
    ABORT_DECIDED --> COMPLETED: Gửi ABORT, thu ACK
    COMPLETED --> [*]
~~~

Sau khi đã ghi COMMIT_DECIDED, coordinator không được đổi sang ABORT chỉ vì participant phản hồi chậm. Tương tự, sau khi đã ghi ABORT_DECIDED, coordinator không được đổi sang COMMIT. Quyết định toàn cục là bất biến.

## 9. State machine của participant

Participant có thể dùng các trạng thái khái quát:

- **ACTIVE:** đang thực hiện transaction cục bộ.
- **PREPARED / READY:** đã ghi trạng thái prepared bền vững và đã vote YES.
- **COMMITTED:** đã nhận quyết định COMMIT và hoàn tất commit cục bộ.
- **ABORTED:** đã nhận hoặc thực hiện quyết định ABORT theo giao thức.
- **READ_ONLY:** không có cập nhật cần commit và đã được phép rời giao thức theo tối ưu tương ứng.

~~~mermaid
stateDiagram-v2
    [*] --> ACTIVE
    ACTIVE --> PREPARED: Ghi PREPARED, vote YES
    ACTIVE --> ABORTED: Vote NO / abort
    PREPARED --> COMMITTED: Nhận COMMIT
    PREPARED --> ABORTED: Nhận ABORT
    COMMITTED --> [*]
    ABORTED --> [*]
~~~

Điểm đặc biệt là PREPARED là trạng thái chờ quyết định. Participant không thể tự suy ra COMMIT chỉ vì tất cả thao tác cục bộ đã sẵn sàng; nó cũng không thể tự suy ra ABORT chỉ vì coordinator tạm thời không phản hồi.

## 10. Blocking problem: tình huống bị chặn là gì?

**Blocking problem** xảy ra khi participant đã vote YES và ghi PREPARED nhưng không nhận được quyết định COMMIT/ABORT vì coordinator hoặc đường mạng gặp sự cố.

Trong lúc chờ:

- Participant phải giữ đủ thông tin để có thể commit hoặc abort sau này.
- Khóa hoặc tài nguyên liên quan có thể vẫn bị giữ.
- Transaction khác có thể bị chặn khi cần cùng dữ liệu.
- Connection pool, worker hoặc giới hạn transaction đang mở có thể bị tiêu hao.
- Nếu trạng thái in-doubt kéo dài, throughput và availability của hệ thống giảm.

~~~mermaid
sequenceDiagram
    participant C as Coordinator
    participant P1 as Participant 1
    participant P2 as Participant 2

    C->>P1: PREPARE
    C->>P2: PREPARE
    P1-->>C: YES (PREPARED)
    P2-->>C: YES (PREPARED)
    Note over C: Coordinator crash trước khi gửi quyết định
    Note over P1,P2: Đang PREPARED, chưa biết kết quả
    Note over P1,P2: Giữ trạng thái/khóa và chờ phục hồi
~~~

Đây không nhất thiết là lỗi triển khai. Nó là giới hạn liveness của 2PC cổ điển trong một số kiểu lỗi: giao thức ưu tiên không để các participant tự đưa ra những quyết định trái ngược nhau.

## 11. Vì sao participant PREPARED không thể tự timeout rồi abort?

Giả sử participant P đã vote YES. Có hai khả năng mà P chưa biết:

1. Coordinator chưa ghi quyết định COMMIT và sau đó sẽ quyết định ABORT.
2. Coordinator đã ghi COMMIT bền vững nhưng thông điệp COMMIT bị mất hoặc coordinator crash trước khi gửi tới P.

Nếu P tự abort chỉ vì không nhận được thông điệp trong 30 giây, nó có thể abort trong khi coordinator và các participant khác đã quyết định COMMIT. Kết quả là giao dịch toàn cục bị chia đôi.

Ngược lại, nếu P tự commit vì “đã chuẩn bị xong”, nó có thể commit trong khi coordinator đã quyết định ABORT do một participant khác vote NO.

Vì vậy:

- Timeout có thể giúp phát hiện nghi ngờ sự cố.
- Timeout có thể kích hoạt truy vấn coordinator hoặc recovery.
- Timeout không tự nó là quyết định commit/abort.
- Participant PREPARED cần quyết định có thẩm quyền hoặc quy tắc recovery an toàn.

Đây là khác biệt giữa **failure detection** và **transaction decision**. Một timeout chỉ cho biết chưa nhận được phản hồi đúng hạn; nó không chứng minh peer đã chết hoặc quyết định toàn cục là gì.

## 12. Các cửa sổ lỗi của coordinator

| Thời điểm coordinator crash | Trạng thái có thể có | Cách phục hồi khái quát |
|---|---|---|
| Trước khi gửi PREPARE | Chưa participant nào được yêu cầu prepare | Transaction có thể được abort khi phục hồi |
| Sau khi gửi PREPARE, trước khi nhận đủ vote | Một số participant có thể đang ACTIVE hoặc PREPARED | Đọc log, quyết định theo protocol và thông báo lại |
| Sau khi nhận đủ YES, trước khi ghi COMMIT | Chưa có quyết định COMMIT bền vững | Recovery có thể quyết định ABORT theo log/protocol |
| Sau khi ghi COMMIT, trước khi gửi COMMIT | Quyết định COMMIT đã bền vững | Gửi lại COMMIT sau phục hồi |
| Sau khi gửi COMMIT cho một số participant | Một số đã commit, số khác còn PREPARED | Gửi lại cùng quyết định COMMIT |
| Sau khi tất cả đã commit nhưng ACK bị mất | Participant có thể đã hoàn tất | Retry thông điệp/ACK theo transaction ID |

Điểm phân biệt quan trọng là quyết định đã được ghi bền vững hay chưa. Trong implementation đúng, coordinator không gửi COMMIT trước khi ghi COMMIT. Do đó, nếu log phục hồi không có COMMIT record thì không participant nào có thể hợp lệ nhận một COMMIT đã được công bố bởi coordinator đó.

## 13. Participant crash ở các thời điểm khác nhau

Participant cũng có thể crash:

- **Trước khi nhận PREPARE:** coordinator sẽ chờ vote hoặc timeout và có thể abort.
- **Trong khi thực hiện prepare, trước khi ghi PREPARED:** sau phục hồi, participant cần xác định transaction cục bộ chưa sẵn sàng và phối hợp abort.
- **Sau khi ghi PREPARED, trước khi gửi YES:** participant phục hồi trạng thái prepared từ log và cần hỏi/nhận quyết định.
- **Sau khi gửi YES, trước khi nhận quyết định:** participant ở trạng thái in-doubt.
- **Sau khi nhận COMMIT, trước khi ghi commit bền vững:** phục hồi phải dựa vào log cục bộ và quyết định toàn cục để hoàn tất.
- **Sau khi commit bền vững, trước khi gửi ACK:** coordinator có thể gửi lại COMMIT; participant phải xử lý lặp một cách idempotent.

Transaction ID giúp participant nhận diện thông điệp lặp. Ghi log và xử lý quyết định lặp là một phần thiết yếu của recovery.

## 14. Coordinator phục hồi như thế nào?

Khi coordinator khởi động lại, nó đọc durable log để tái tạo trạng thái:

1. Tìm các transaction đã hoàn tất.
2. Tìm transaction đã có COMMIT hoặc ABORT decision.
3. Gửi lại quyết định cho participant chưa ACK hoặc chưa xác nhận hoàn tất.
4. Tìm transaction còn ở WAIT hoặc chưa có quyết định.
5. Theo quy tắc recovery, quyết định tiếp tục chờ hoặc abort các transaction chưa commit.
6. Ghi quyết định phục hồi bền vững trước khi thông báo.

Một coordinator có thể giữ danh sách participant và transaction ID trong log để không bỏ sót bên đã vote YES. Nếu participant được thêm vào sau khi coordinator đã quyết định, implementation phải có quy tắc rõ ràng; không được tự thêm participant vào một transaction đã commit.

## 15. Participant phục hồi khi đang PREPARED

Participant khởi động lại có thể tìm thấy transaction ở trạng thái PREPARED trong log. Nó biết rằng transaction chưa được hoàn tất cục bộ nhưng đã vote YES.

Một quy trình recovery thường là:

1. Phục hồi transaction ID và trạng thái prepared.
2. Phục hồi khóa hoặc thông tin tài nguyên cần thiết theo cơ chế storage engine.
3. Liên hệ coordinator hoặc recovery service để hỏi quyết định.
4. Nếu nhận COMMIT, commit cục bộ và ghi log.
5. Nếu nhận ABORT, rollback cục bộ và ghi log.
6. Gửi ACK hoặc xác nhận trạng thái.
7. Giải phóng khóa và tài nguyên khi quyết định được thực thi.

Nếu coordinator không truy cập được và không có nguồn quyết định thay thế được giao thức bảo đảm, participant tiếp tục ở trạng thái in-doubt. Việc tự giải phóng khóa bằng cách abort tùy tiện có thể phá vỡ atomicity.

Trong một số termination protocol, participant có thể hỏi các participant khác để tìm bên đã biết quyết định cuối cùng. Nếu một bên đã ghi COMMIT hoặc ABORT bền vững, quyết định đó có thể được truyền tiếp theo quy tắc giao thức. Một participant chưa nhận PREPARE hoặc đã biết rằng transaction không thể commit cũng có thể cung cấp bằng chứng để kết thúc chờ trong một số trạng thái. Nhưng nếu tất cả participant được hỏi đều ở PREPARED và không bên nào biết quyết định, việc hỏi nhau không tạo ra thông tin mới: transaction vẫn bị chặn cho tới khi coordinator hoặc nguồn recovery có thẩm quyền hoạt động.

## 16. Timeout ở coordinator và timeout ở participant

Hai timeout này có vai trò khác nhau.

| Timeout | Có thể dùng để | Không tự chứng minh |
|---|---|---|
| Coordinator chờ vote | Dừng chờ vô hạn; chọn ABORT nếu chưa có COMMIT decision | Participant chắc chắn đã crash |
| Participant chờ decision | Phát hiện coordinator chậm/không liên lạc được; kích hoạt recovery query | Giao dịch đã ABORT |
| Coordinator chờ ACK | Retry thông điệp quyết định hoặc cảnh báo participant chưa xác nhận | Participant chưa commit |
| Ứng dụng chờ kết quả nghiệp vụ | Trả trạng thái pending/unknown hoặc cho phép truy vấn lại | Giao dịch toàn cục đã thất bại |

Timeout nên được cấu hình theo latency, tải, network path và SLA. Dùng một timeout quá ngắn có thể tạo abort không cần thiết; quá dài có thể làm trạng thái in-doubt tồn tại lâu và giữ khóa.

Nên dùng monotonic clock cho deadline đo thời gian cục bộ. Đồng hồ monotonic giúp tính thời lượng ổn định, nhưng không thay thế quyết định giao dịch được lưu bền vững.

## 17. Tại sao 2PC làm giảm availability?

Khi coordinator hoặc mạng giữa coordinator và participant bị partition, participant PREPARED không thể biết quyết định. Để giữ atomicity, nó có thể phải tiếp tục chờ.

Hệ quả:

- Các row hoặc resource bị khóa lâu hơn.
- Transaction khác phải chờ hoặc deadlock detector can thiệp.
- Pool kết nối và worker bị chiếm.
- Hàng đợi transaction tăng.
- Hệ thống vẫn có thể phục vụ request không liên quan nhưng các request cần tài nguyên đang khóa bị ảnh hưởng.

2PC không nhất thiết làm toàn bộ hệ thống ngừng hoạt động. Mức ảnh hưởng phụ thuộc phạm vi dữ liệu, cách cô lập transaction và khả năng tách workload. Nhưng transaction bị chặn có thể tạo hiệu ứng dây chuyền nếu giữ tài nguyên dùng chung.

## 18. Mối quan hệ giữa 2PC, atomicity và isolation

2PC giải quyết việc các participant thống nhất **một quyết định commit/abort toàn cục**. Nó không tự cung cấp mọi thuộc tính ACID.

- **Atomicity:** 2PC phối hợp các participant cùng commit hoặc cùng abort trong mô hình protocol.
- **Consistency:** ứng dụng và từng resource manager phải duy trì các invariant nghiệp vụ.
- **Isolation:** do các resource manager và transaction isolation level cung cấp; 2PC không tự làm dữ liệu cô lập.
- **Durability:** cần log và storage của từng participant bảo đảm commit đã được ghi bền vững.

Một giao dịch có thể atomic nhưng vẫn vi phạm invariant nghiệp vụ nếu logic ứng dụng sai. Một giao dịch có thể dùng 2PC nhưng vẫn đọc dữ liệu không đúng mức isolation mà nghiệp vụ cần.

## 19. Chi phí độ trễ của two-phase commit

Một transaction 2PC thường cần ít nhất hai vòng trao đổi logic:

1. Coordinator gửi PREPARE và nhận vote.
2. Coordinator gửi COMMIT/ABORT và nhận xác nhận hoặc hoàn tất theo chính sách.

Độ trễ tăng theo round-trip time giữa coordinator và participant, thời gian flush log, thời gian chờ khóa và số participant. Nếu participant ở nhiều vùng địa lý, pha prepare có thể phải chờ participant xa nhất.

Các yếu tố làm chi phí tăng:

- Nhiều participant.
- Mạng WAN có latency cao hoặc jitter.
- Durable log flush chậm.
- Transaction giữ khóa lâu.
- Retry khi message mất.
- Coordinator xử lý nhiều transaction đồng thời.
- Participant có workload cạnh tranh tài nguyên.

Giảm số participant, rút ngắn transaction, đặt các resource manager gần nhau và tránh gọi dịch vụ bên ngoài không hỗ trợ prepare có thể giảm chi phí.

## 20. 2PC và network partition

Trong network partition, một số participant có thể liên lạc với coordinator nhưng một số khác không thể. Coordinator không thể hoàn tất thu thập phiếu hoặc thông báo quyết định cho tất cả.

Nếu đã có participant PREPARED, chúng phải chờ quyết định. Nếu chưa có COMMIT decision, coordinator có thể quyết định ABORT theo protocol và gửi tới những bên còn liên lạc được; bên bị partition chỉ biết kết quả khi mạng phục hồi hoặc có cơ chế recovery khác.

Không nên diễn đạt rằng 2PC “chọn consistency thay availability” như một định luật đơn giản cho mọi hệ thống. Điều chính xác hơn: trong trạng thái participant đã prepared và không thể biết quyết định, protocol bảo toàn atomicity bằng cách chặn participant thay vì để nó tự quyết định độc lập. Tác động availability phụ thuộc giao dịch và phạm vi tài nguyên bị khóa.

## 21. 3PC: thêm một pha để giảm blocking

**Three-phase commit (3PC)** mở rộng 2PC bằng một pha trung gian thường gọi là PRE-COMMIT. Mục tiêu là tạo trạng thái trung gian giúp participant phân biệt trường hợp coordinator chưa thể commit với trường hợp quyết định commit đã gần như được xác lập.

Luồng khái quát:

1. **CanCommit:** coordinator hỏi participant có thể commit không; participant trả lời YES/NO.
2. **PreCommit:** nếu mọi participant trả YES, coordinator thông báo trạng thái pre-commit để participant chuẩn bị bước cuối theo protocol.
3. **DoCommit:** coordinator ra lệnh commit cuối cùng.

3PC có thể giảm blocking trong một số mô hình với giả định về giới hạn thời gian truyền thông điệp và giới hạn lỗi. Nhưng trong hệ thống bất đồng bộ thực tế, network partition hoặc trễ không giới hạn có thể làm các giả định đó không còn đúng. 3PC không phải giải pháp tổng quát để loại bỏ mọi vấn đề phục hồi phân tán.

## 22. 2PC khác consensus như thế nào?

**Consensus** là bài toán nhiều node đồng thuận một giá trị hoặc thứ tự log, dù một số node có thể crash. Các thuật toán như Raft hoặc Paxos thường dùng để sao chép trạng thái của một nhóm node.

**2PC** là giao thức commit nguyên tử phối hợp nhiều resource manager. Coordinator thu phiếu prepare và đưa ra quyết định toàn cục.

| Khía cạnh | Two-phase commit | Consensus (ví dụ Raft/Paxos) |
|---|---|---|
| Mục tiêu | Tất cả participant commit hoặc abort cùng một transaction | Các replica đồng ý một giá trị/thứ tự log |
| Vai trò | Coordinator và resource manager | Proposer/leader, acceptor/replica theo thuật toán |
| Trạng thái quan trọng | PREPARED và global decision | Quorum/commit index hoặc trạng thái accept |
| Khi mất coordinator/leader | Participant PREPARED có thể bị chặn | Nhóm có thể bầu leader mới nếu còn quorum |
| Phạm vi | Atomic commit giữa nhiều resource | Đồng thuận và sao chép trạng thái trong một nhóm |

Consensus không tự động commit một transaction trên nhiều database độc lập. Một hệ thống có thể dùng consensus để sao chép log của coordinator hoặc triển khai commit protocol chịu lỗi tốt hơn, nhưng vẫn phải xử lý trạng thái prepared và việc thực thi quyết định ở các resource manager.

Không nên coi “dùng Raft” là thay thế trực tiếp cho 2PC nếu transaction còn cập nhật nhiều hệ thống lưu trữ độc lập.

## 23. Replicate coordinator có giải quyết blocking không?

Nếu coordinator chỉ chạy trên một máy, crash của máy đó có thể khiến participant PREPARED chờ cho đến khi coordinator phục hồi. Một thiết kế có thể sao chép trạng thái coordinator bằng consensus hoặc lưu log trên storage có độ bền và khả năng failover.

Khi leader coordinator bị lỗi:

1. Nhóm coordinator bầu leader mới nếu còn quorum.
2. Leader mới đọc trạng thái transaction đã được consensus commit.
3. Nó khôi phục participant list và decision state.
4. Nó gửi lại quyết định đã được ghi bền vững.

Điều này giảm phụ thuộc vào một process coordinator đơn lẻ. Tuy nhiên:

- Nếu không còn quorum, nhóm consensus cũng không thể tiến triển.
- Participant vẫn cần xử lý recovery và thông điệp lặp.
- Resource manager vẫn phải giữ prepared state và tuân theo decision.
- Replication không xóa chi phí network round trip hoặc khóa transaction.

Một biến thể như Paxos Commit dùng các instance consensus để quyết định outcome của distributed transaction, nhưng đổi lại có thêm chi phí và độ phức tạp. Cần chọn protocol theo failure model và yêu cầu availability.

## 24. XA và transaction manager

**XA** là một chuẩn giao diện để transaction manager phối hợp nhiều resource manager hỗ trợ distributed transaction, thường theo mô hình 2PC.

Các thành phần thường gặp:

- **Application:** thực hiện nghiệp vụ trong transaction.
- **Transaction Manager (TM):** điều phối global transaction.
- **Resource Manager (RM):** database hoặc resource có khả năng prepare/commit/rollback.
- **XA interface:** giao diện để TM yêu cầu RM tham gia và thực hiện các pha.

Trong hệ Java, JTA thường cung cấp API transaction ở tầng ứng dụng; XA resource adapter kết nối tới resource manager tương thích.

Không phải mọi database, message broker hoặc HTTP service đều hỗ trợ XA. Một REST API thanh toán thông thường không thể tự nhiên nhận lệnh PREPARE rồi giữ giao dịch ở trạng thái prepared. Nếu một participant không hỗ trợ protocol, không thể giả vờ rằng toàn bộ workflow đang được bảo vệ bởi 2PC.

## 25. Read-only optimization và presumed abort

Một số implementation tối ưu giao thức để giảm log và message.

### Read-only participant

Nếu participant tham gia nhưng không có thay đổi cần commit và có thể chứng minh điều đó, nó có thể vote READ_ONLY. Nó không cần giữ trạng thái prepared như participant có cập nhật và có thể rời giao thức theo quy tắc implementation. Coordinator không cần gửi pha quyết định tới participant read-only đó.

### Presumed abort

Một số protocol dùng giả định mặc định ABORT khi coordinator phục hồi không tìm thấy record COMMIT phù hợp. Cách tối ưu này có thể giảm log record hoặc message trong đường abort. Chi tiết phụ thuộc biến thể protocol và implementation.

Không được tự suy ra presumed abort từ một file log thiếu dữ liệu nếu không hiểu durability và recovery contract của transaction manager.

## 26. Heuristic commit/rollback và nguy cơ phá vỡ atomicity

Một resource manager có thể cung cấp công cụ quản trị để giải quyết transaction in-doubt bằng heuristic commit hoặc heuristic rollback. Đây là quyết định cưỡng bức ở phía resource manager khi không thể chờ coordinator.

Rủi ro:

- Một participant heuristic commit trong khi global decision là ABORT.
- Một participant heuristic rollback trong khi global decision là COMMIT.
- Các participant đi đến kết quả khác nhau.
- Transaction manager báo heuristic mixed hoặc heuristic hazard tùy tình huống và implementation.

Heuristic resolution là biện pháp vận hành khẩn cấp, không phải bước bình thường của 2PC. Trước khi dùng, cần xác minh coordinator log, participant logs, trạng thái các resource khác và chấp nhận rủi ro nhất quán. Sau đó phải đối soát và sửa dữ liệu nghiệp vụ nếu cần.

## 27. Ví dụ: tạo đơn hàng với tồn kho và thanh toán

Giả sử một đơn hàng cần ba cập nhật:

- Order DB: tạo đơn.
- Inventory DB: giữ số lượng hàng.
- Payment RM: authorize khoản thanh toán.

Nếu cả ba resource manager hỗ trợ prepare/commit trong cùng một global transaction, 2PC có thể phối hợp kết quả.

~~~mermaid
sequenceDiagram
    participant A as Order Application
    participant T as Transaction Manager
    participant O as Order DB
    participant I as Inventory DB
    participant P as Payment RM

    A->>T: Begin global transaction
    T->>O: PREPARE create order
    T->>I: PREPARE reserve stock
    T->>P: PREPARE authorize payment
    O-->>T: YES
    I-->>T: YES
    P-->>T: YES
    Note over T: Ghi COMMIT bền vững
    T->>O: COMMIT
    T->>I: COMMIT
    T->>P: COMMIT
    O-->>T: ACK
    I-->>T: ACK
    P-->>T: ACK
    T-->>A: Transaction committed
~~~

Nếu Inventory trả NO vì hết hàng, coordinator ghi ABORT và gửi ABORT cho các participant. Nếu Payment đã PREPARED nhưng coordinator crash trước khi gửi quyết định, Payment có thể giữ trạng thái in-doubt và cần chờ recovery.

Trong thực tế, cổng thanh toán bên ngoài thường không hỗ trợ XA prepare. Khi đó, ví dụ này chỉ là mô hình khái niệm; không thể đưa một HTTP payment API vào 2PC nếu nhà cung cấp không hỗ trợ giao thức tương ứng.

## 28. Khi nào nên chọn Saga thay vì 2PC?

**Saga** chia một workflow dài thành nhiều transaction cục bộ. Nếu bước sau thất bại, hệ thống chạy các **compensating action** để đưa nghiệp vụ về trạng thái chấp nhận được.

Ví dụ:

1. Reserve inventory.
2. Authorize payment.
3. Create shipment.
4. Nếu shipment thất bại, void authorization và release inventory.

Saga không tạo một transaction ACID nguyên tử xuyên suốt mọi hệ thống. Compensating action là thao tác nghiệp vụ mới, có thể thất bại hoặc chỉ bù trừ một phần. Trong thời gian workflow chạy, trạng thái trung gian có thể được nhìn thấy.

| Tiêu chí | 2PC | Saga |
|---|---|---|
| Mô hình | Prepare rồi quyết định commit/abort toàn cục | Nhiều local transaction và compensation |
| Tài nguyên | Participant giữ prepared state/khóa | Mỗi bước commit cục bộ |
| Thời gian | Thường phù hợp transaction ngắn | Phù hợp workflow dài |
| Khi participant lỗi | Có thể in-doubt/block | Retry, compensation hoặc manual recovery |
| Nhất quán | Atomic commit theo protocol | Eventual/business consistency |
| Yêu cầu | Resource manager hỗ trợ prepare | Có thể triển khai qua API/event và action bù trừ |

Nếu workflow kéo dài qua nhiều dịch vụ, cần tương tác người dùng hoặc gọi nhà cung cấp bên ngoài, Saga thường thực tế hơn 2PC.

## 29. TCC: Try, Confirm, Cancel

**TCC** là mẫu giao dịch ở tầng nghiệp vụ:

- **Try:** kiểm tra và giữ trước tài nguyên.
- **Confirm:** xác nhận sử dụng tài nguyên khi toàn workflow thành công.
- **Cancel:** giải phóng reservation khi workflow thất bại.

Ví dụ Inventory có thể giữ 2 sản phẩm trong một khoảng thời gian. Nếu thanh toán thành công, Confirm chuyển reservation thành xuất kho; nếu thất bại, Cancel giải phóng hàng.

TCC yêu cầu API nghiệp vụ được thiết kế để hỗ trợ reservation và các thao tác Confirm/Cancel idempotent. Nó không phải 2PC ở tầng database; các bước là lời gọi nghiệp vụ có trạng thái và timeout riêng. Reservation cần expiry/reaper và reconciliation nếu coordinator chết giữa workflow.

## 30. Transactional outbox và giới hạn của nó

Một lỗi phổ biến trong microservice là cập nhật database và publish event bằng hai thao tác riêng:

~~~text
1. COMMIT order vào database
2. Publish OrderCreated lên message broker
~~~

Nếu process crash giữa hai bước, database có đơn nhưng broker không có event.

**Transactional outbox** ghi dữ liệu nghiệp vụ và một bản ghi outbox trong cùng local database transaction. Một relay đọc outbox rồi publish event; consumer xử lý idempotent.

~~~mermaid
flowchart LR
    A["Order Service"]
    D[("Database<br/>Order + Outbox")]
    R["Outbox Relay"]
    Q[["Message Broker"]]
    C["Consumer"]
    A -->|"Một local transaction"| D
    D --> R
    R --> Q
    Q --> C
~~~

Outbox không biến nhiều database thành một transaction 2PC. Nó bảo đảm atomicity giữa business row và outbox row trong cùng database; việc publish và consume vẫn cần retry, duplicate handling và idempotency.

## 31. Xử lý message lặp và fencing

Coordinator có thể gửi PREPARE, COMMIT hoặc ABORT nhiều lần vì ACK bị mất. Participant cần xử lý thông điệp lặp dựa trên global transaction ID và trạng thái đã lưu.

Nguyên tắc:

- Cùng transaction ID và cùng quyết định: xử lý idempotent, trả lại ACK nếu đã hoàn tất.
- Nhận quyết định mâu thuẫn với decision đã ghi: phát hiện protocol violation, không âm thầm ghi đè.
- Message thuộc transaction cũ: không áp dụng vào transaction mới.
- Coordinator leader thay đổi: dùng epoch/generation hoặc cơ chế fencing phù hợp để ngăn coordinator cũ gửi lệnh lỗi thời.

Fencing token là giá trị tăng đơn điệu hoặc định danh thế hệ mà resource manager có thể kiểm tra. Nó hữu ích khi hệ thống có failover và nguy cơ một coordinator cũ tiếp tục hoạt động sau khi quyền điều phối đã chuyển.

## 32. Thiết kế transaction ngắn và giới hạn phạm vi khóa

2PC có thể giữ khóa từ lúc PREPARED tới khi quyết định được thực thi. Transaction càng dài, xác suất gặp lỗi và chi phí blocking càng lớn.

Thiết kế nên:

- Chỉ đưa các thao tác thực sự cần atomic commit vào global transaction.
- Không chờ người dùng hoặc dịch vụ bên ngoài không hỗ trợ prepare trong khi giữ transaction.
- Giảm số participant.
- Tránh giữ transaction mở qua xử lý CPU dài.
- Chọn isolation level và khóa phù hợp.
- Đặt timeout cho giai đoạn nghiệp vụ, nhưng không biến timeout thành quyết định cục bộ trái protocol.
- Theo dõi tuổi transaction PREPARED và số khóa đang giữ.

Nếu một nghiệp vụ có thể chia thành bước bền vững và compensation, hãy cân nhắc Saga thay vì mở transaction phân tán dài.

## 33. Quan sát và vận hành 2PC

Các metric và log hữu ích:

| Tín hiệu | Ý nghĩa |
|---|---|
| Số transaction PREPARED | Quy mô transaction đang chờ quyết định |
| Tuổi lớn nhất của PREPARED | Transaction in-doubt kéo dài |
| Prepare latency | Thời gian thu thập vote |
| Commit/abort latency | Thời gian hoàn tất pha quyết định |
| Vote NO và prepare timeout rate | Participant từ chối hoặc phản hồi chậm |
| Coordinator recovery count | Số lần phục hồi coordinator |
| Participant recovery count | Số lần participant phục hồi |
| Lock wait / lock duration | Ảnh hưởng của prepared transaction tới workload |
| Heuristic outcome count | Các quyết định cưỡng bức cần điều tra |
| Retry và duplicate decision count | Chất lượng truyền thông điệp và recovery |

Log nên có global transaction ID, participant ID, coordinator epoch, phase, state transition và timestamp. Không ghi dữ liệu nhạy cảm hoặc credential vào log.

Cảnh báo nên tập trung vào transaction PREPARED vượt ngưỡng tuổi, coordinator không thể phục hồi, participant không nhận decision và số lượng lock wait tăng bất thường.

## 34. Kiểm thử lỗi cho distributed transaction

Không chỉ kiểm thử đường thành công. Hãy chủ động tạo lỗi tại các điểm chuyển trạng thái:

1. Participant crash trước khi nhận PREPARE.
2. Participant crash sau khi ghi PREPARED nhưng trước khi gửi YES.
3. Coordinator crash sau khi nhận một phần vote.
4. Coordinator crash sau khi nhận tất cả YES nhưng trước khi ghi decision.
5. Coordinator crash sau khi ghi COMMIT nhưng trước khi gửi message.
6. Mạng mất COMMIT tới một participant.
7. ACK bị mất khiến coordinator gửi COMMIT lặp.
8. Participant crash sau commit bền vững nhưng trước ACK.
9. Network partition kéo dài khi participant PREPARED.
10. Coordinator failover trong khi process cũ còn hoạt động.

Sau mỗi thử nghiệm, kiểm tra:

- Tất cả participant cuối cùng có cùng global decision không?
- Có transaction PREPARED bị treo không?
- Khóa và tài nguyên có được giải phóng sau recovery không?
- Message lặp có gây commit hai lần không?
- Log có đủ dữ liệu để khôi phục không?
- Có heuristic outcome hoặc dữ liệu cần reconciliation không?

Fault injection phải chạy trong môi trường kiểm thử có thể khôi phục; không tạo partition hoặc kill process tùy tiện trên hệ thống production.

## 35. Các sai lầm thường gặp

- **Nghĩ rằng YES nghĩa là đã commit:** YES chỉ xác nhận participant đã PREPARED và sẵn sàng tuân theo decision.
- **Để participant tự abort sau timeout:** có thể mâu thuẫn với COMMIT đã được coordinator ghi.
- **Gửi COMMIT trước khi ghi log:** coordinator crash có thể làm mất quyết định đã công bố.
- **Trả YES trước khi ghi PREPARED bền vững:** participant có thể không phục hồi được lời hứa commit.
- **Coi ACK TCP là ACK transaction:** cần acknowledgement ở tầng giao dịch.
- **Cho rằng 2PC tự cung cấp isolation:** isolation do resource manager và transaction settings quyết định.
- **Cho rằng consensus tự thay thế 2PC:** consensus và atomic commit giải quyết các bài toán khác nhau.
- **Cho rằng 3PC loại bỏ mọi blocking:** nó dựa trên giả định đồng bộ và failure model cụ thể.
- **Dùng 2PC với HTTP API không hỗ trợ prepare:** participant không thể tham gia đúng protocol.
- **Giữ transaction lâu:** làm tăng lock contention và xác suất in-doubt.
- **Bỏ qua duplicate message:** retry là bình thường; xử lý phải idempotent.
- **Dùng heuristic resolution như thao tác thường ngày:** có thể phá vỡ atomicity.
- **Nhầm Saga với rollback nguyên tử:** compensation là hành động nghiệp vụ mới, không xóa lịch sử đã xảy ra.

## 36. Quy trình lựa chọn và triển khai

Khi thiết kế một nghiệp vụ nhiều hệ thống, hãy trả lời:

1. Có thật sự cần atomic commit giữa các resource manager không?
2. Mỗi participant có hỗ trợ prepare/commit/rollback và durable recovery không?
3. Ai là coordinator và coordinator log được lưu ở đâu?
4. Participant giữ khóa/tài nguyên nào sau khi vote YES?
5. Quyết định COMMIT/ABORT được ghi bền vững trước khi gửi như thế nào?
6. Participant phục hồi PREPARED bằng cách nào?
7. Điều gì xảy ra khi coordinator crash hoặc network partition?
8. Timeout ở từng pha được xử lý thế nào mà không tự suy ra decision?
9. Message lặp và coordinator failover được bảo vệ bằng transaction ID/epoch ra sao?
10. Có giới hạn transaction duration và admission control không?
11. Cần metric/cảnh báo nào cho transaction in-doubt?
12. Nếu 2PC quá đắt hoặc participant không hỗ trợ, có thể dùng Saga, TCC hoặc outbox không?
13. Quy trình đối soát và xử lý heuristic/manual recovery là gì?
14. Những failure window nào đã được fault-injection test?

## 37. Ghi nhớ

- Giao dịch phân tán phối hợp nhiều resource manager để thống nhất kết quả nghiệp vụ.
- 2PC có hai pha: PREPARE/vote và COMMIT/ABORT.
- Participant chỉ vote YES sau khi ghi PREPARED bền vững và có thể phục hồi.
- Coordinator phải ghi quyết định toàn cục bền vững trước khi gửi COMMIT/ABORT.
- Sau khi decision đã được ghi, coordinator không được đổi quyết định.
- Participant PREPARED chưa commit; nó đang chờ decision toàn cục.
- Blocking xảy ra khi participant PREPARED không thể liên lạc với coordinator hoặc nguồn recovery.
- Timeout phát hiện chậm/trục trặc, không tự chứng minh transaction đã abort.
- Durable log cho phép coordinator và participant phục hồi sau crash.
- 2PC phối hợp atomicity; isolation, consistency và durability còn phụ thuộc resource manager và ứng dụng.
- 2PC có thể giữ khóa và làm giảm availability khi lỗi kéo dài.
- 3PC giảm blocking trong một số giả định nhưng không giải quyết mọi network partition.
- Consensus sao chép quyết định trong một nhóm; nó không tự commit nhiều resource manager độc lập.
- XA cung cấp giao diện phối hợp 2PC cho resource manager tương thích.
- Saga và TCC phù hợp workflow dài nhưng dùng compensation/reservation thay cho atomic commit toàn cục.
- Transactional outbox kết hợp business data và event record trong một local transaction, nhưng consumer vẫn cần idempotency.
- Recovery, retry, transaction ID, fencing và observability là phần bắt buộc của một hệ thống 2PC vận hành được.

