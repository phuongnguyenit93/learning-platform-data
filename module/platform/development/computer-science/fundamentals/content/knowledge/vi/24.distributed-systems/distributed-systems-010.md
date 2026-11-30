# Khả dụng, chịu lỗi và chi phí phối hợp giữa các nút

> **Chương:** Hệ thống phân tán  
> **Học phần:** COMPUTER_SCIENCE_FUNDAMENTALS — xây dựng nền tảng khoa học máy tính qua tư duy tính toán, biểu diễn thông tin, logic, thuật toán, cấu trúc dữ liệu và độ phức tạp; kết nối khái niệm với hoạt động của chương trình, hệ điều hành, mạng, cơ sở dữ liệu và các bài toán thực tế.

Một ứng dụng chỉ chạy trên một máy có thể ngừng phục vụ khi máy ấy tắt. Để tăng độ tin cậy, nhóm kỹ sư triển khai ba máy và lưu dữ liệu trên nhiều nút. Nhưng một vấn đề mới xuất hiện: máy A đã ghi một đơn hàng, trong khi máy B chưa nhận bản sao; một kết nối mạng chập chờn khiến C tưởng A đã chết; hai nút cùng tự nhận vai trò leader; rồi client nhận timeout dù đơn hàng có thể đã được ghi thành công. **Thêm nút không tự động xóa lỗi; nó thay đổi loại lỗi mà hệ thống phải giải quyết.**

Bài học này nghiên cứu ba khái niệm liên quan nhưng **không đồng nghĩa**:

- **Khả dụng (availability):** khi có một yêu cầu hợp lệ, dịch vụ có phục vụ được theo tiêu chuẩn và thời hạn đã cam kết không?
- **Chịu lỗi (fault tolerance):** hệ thống có thể tiếp tục đáp ứng một số yêu cầu về chức năng, dữ liệu và an toàn khi những lỗi đã được xác định xảy ra không?
- **Chi phí phối hợp (coordination cost):** các nút phải trao đổi bao nhiêu thông điệp, chờ bao lâu, giữ bao nhiêu trạng thái, hoặc từ chối bao nhiêu thao tác để đạt những bảo đảm chung?

~~~mermaid
flowchart LR
    U["Client: ghi đơn hàng"] --> A["Nút A"]
    A --> B["Nút B"]
    A --> C["Nút C"]
    B -. "Mạng chậm / mất gói" .- C
    A --> R{"Cần ACK của những nút nào?"}
    R --> F["Trả kết quả, timeout hoặc retry"]
~~~

Giả sử nút A đã ghi dữ liệu rồi gửi cho B và C. Nếu A **trả thành công ngay**, độ trễ có thể thấp nhưng một sự cố ngay sau đó có thể làm mất dữ liệu chưa nhân bản. Nếu A **chờ những bản sao đủ mạnh**, độ an toàn dữ liệu có thể tăng theo giao thức nhưng yêu cầu phải trả thêm round trip và có thể **không hoàn tất** khi mạng bị chia cắt. Không có cấu hình chung duy nhất tối ưu mọi loại yêu cầu.

Các ví dụ trong bài sử dụng **nút logic, replica, cụm dịch vụ, client, thông điệp và đồng hồ**. Một nút có thể là process, máy ảo, máy vật lý hoặc thành viên của một dịch vụ lưu trữ. Khi cần minh họa một hệ thống cụ thể, bài sẽ ghi rõ **giả định** thay vì coi lựa chọn của một DBMS hoặc consensus protocol là luật chung của mọi hệ phân tán. Các đoạn Python là ví dụ học tập, **không được chạy khi biên soạn bài**.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **fault, error, failure**, availability, reliability, resilience và fault tolerance trong một tình huống cụ thể.
2. Nêu rõ **fault model** trước khi tuyên bố hệ thống “chịu lỗi”.
3. Phân tích lỗi **crash-stop, crash-recovery, timeout, partition, mất/thứ tự lại gói, lỗi phần mềm chung và dữ liệu hỏng**.
4. Hiểu tại sao timeout không chứng minh một nút đã chết và vì sao **partial failure** là đặc trưng của hệ phân tán.
5. Tính **availability fraction, downtime budget, SLI/SLO** và giải thích hạn chế của các phép tính trung bình.
6. Đánh giá **sự dư thừa (redundancy)**, failure domains, failover và giới hạn của công thức xác suất độc lập.
7. Phân biệt nhân bản **đồng bộ, bất đồng bộ, quorum, primary–replica và multi-leader** ở mức bảo đảm.
8. Giải thích chính xác trực giác **CAP khi có network partition**, tránh kết luận sai rằng “một hệ chỉ chọn hai trong ba thuộc tính” trong mọi thời điểm.
9. Phân biệt **linearizability, serializability, eventual consistency, read-your-writes và convergence**, đồng thời hiểu ranh giới của từng cam kết.
10. Mô tả tại sao **leader election, consensus, quorum, epoch/term, fencing token và leases** cần phối hợp chặt chẽ.
11. Tính điều kiện **quorum intersection** và nhận ra rằng \(R+W>N\) **chưa tự tạo linearizable register**.
12. Phân tích các thành phần chi phí: **số message, round trips, RTT, bandwidth, log replication, lock contention, tail latency và cross-region latency**.
13. Thiết kế **timeouts, retry, idempotency, backoff, circuit breaker, bulkhead, backpressure** mà không làm nặng thêm sự cố.
14. Phân biệt **node failover** với **durable recovery, RPO/RTO và backup**; không coi replica là backup.
15. Lập luận cách xử lý **unknown commit outcome**, transaction/outbox và tác dụng phụ xuyên nhiều dịch vụ.
16. Đề xuất mô hình kiến trúc dựa trên **invariants, failure model, consistency requirements, SLO và chi phí**, không chỉ theo tên công nghệ.
17. Phân tích lịch sự kiện, kiểm thử **fault injection** và xác định những bằng chứng còn thiếu khi quan sát sự cố.

## 2. Hệ thống phân tán và các đơn vị bảo đảm

### 2.1. Vì sao một chương trình có nhiều nút lại khác một chương trình đa luồng?

Trong một process, nhiều threads có thể dùng shared memory và primitive đồng bộ theo memory model của ngôn ngữ/hệ điều hành. Trong hệ thống phân tán, những process/nút thường trao đổi qua **message passing**; chúng không có một heap chung mặc định hoặc một bộ đếm thời gian tuyệt đối chung đáng tin.

~~~text
Một process đa luồng              Hệ phân tán
┌────────────────────┐             ┌──────────────────┐
│ Thread 1 Thread 2  │             │ Nút A: state A   │
│    Shared memory   │             └────────┬─────────┘
└────────────────────┘                      │ Network
                                            ▼
                                   ┌──────────────────┐
                                   │ Nút B: state B   │
                                   └──────────────────┘
~~~

Một nút không thể đọc tức thì biến local của nút khác. Nó phải **gửi yêu cầu, nhận thông điệp, đọc một bản sao hoặc tham gia giao thức**. Nút khác có thể đã đổi trạng thái trong khoảng thời gian message đang truyền.

### 2.2. Nút không luôn tương ứng một máy vật lý

“Ba replicas” có thể là ba processes trên **một host**, ba VMs cùng một rack, hoặc ba máy ở những vùng địa lý khác nhau. Nếu ba processes chạy chung host, một lần mất điện host có thể hạ tất cả. Vì vậy số lượng nút logic **không đủ** để kết luận hệ thống chịu được mất một máy, một availability zone hay một region.

Muốn tuyên bố chịu lỗi cần nói **mức độ độc lập của failure domains**, ví dụ:

- Process/OS instance.
- Physical host hoặc hypervisor.
- Rack, switch, power distribution unit.
- Availability zone/data center.
- Region, mạng WAN, nhà cung cấp.
- Database/storage backend, DNS hoặc control plane chung.

### 2.3. Dịch vụ và dữ liệu có thể có ranh giới khác nhau

Một hệ thống thường có nhiều tầng:

~~~mermaid
flowchart TD
    C["Client"] --> L["Load balancer / gateway"]
    L --> A["App node A"]
    L --> B["App node B"]
    A --> D["Database primary"]
    B --> D
    D --> R["Database replica"]
    A --> Q["Message broker"]
    B --> Q
~~~

Nếu B còn chạy khi A hỏng, tầng ứng dụng **có thể vẫn sẵn sàng**. Nhưng nếu DB primary duy nhất hỏng và hệ thống không có đường failover hợp lệ, cả A và B có thể **không phục vụ được thao tác ghi**. Điều kiện availability của toàn bộ request là điều kiện phối hợp giữa **mọi phụ thuộc trên đường thực thi**.

### 2.4. Phân biệt fault, error và failure

Trong một cách dùng thuật ngữ tin cậy hệ thống:

- **Fault (nguyên nhân sai hỏng):** phần cứng, phần mềm, cấu hình hoặc tác nhân khác có khả năng tạo lỗi, ví dụ NIC hỏng.
- **Error (trạng thái sai):** trạng thái bên trong hệ thống không khớp trạng thái mong muốn, ví dụ replica có entry bị hỏng.
- **Failure (thất bại quan sát được):** dịch vụ không thực hiện đúng hành vi cam kết tại ranh giới được đánh giá, ví dụ một request hợp lệ không hoàn tất trong deadline.

Chuỗi nhân quả có thể là:

~~~text
Disk fault → checksum error → data replica unavailable
           → client read timeout nếu không có replica thay thế
~~~

Không phải **mọi fault đều tạo failure**: cơ chế phát hiện, dự phòng và phục hồi có thể che khuất lỗi khỏi người dùng. Không phải **mọi timeout** đều chứng minh một fault phần cứng: hệ thống có thể chậm do quá tải hoặc queueing.

### 2.5. Availability khác reliability

**Availability** thường quan tâm tới khả năng phục vụ tại thời điểm hoặc qua khoảng thời gian đã định. **Reliability** liên quan xác suất hệ thống duy trì hành vi đúng **liên tục trong một khoảng thời gian** dưới mô hình cho trước.

Ví dụ một dịch vụ restart mỗi phút và phục vụ được 59 giây trên 60 giây có thể đạt một tỉ lệ “time up” nhất định, nhưng một giao dịch dài 2 phút **không bao giờ hoàn tất**. Availability trung bình cao ở một chỉ số không bảo đảm reliability của từng workflow.

### 2.6. Fault tolerance không phải high availability đồng nghĩa tuyệt đối

**Fault tolerance** cần phát biểu “chịu được loại lỗi nào” và “giữ được cam kết gì”. Hệ thống có thể:

- Chịu được một nút crash và tiếp tục nhận ghi.
- Chịu được một nút crash nhưng chỉ cho phép đọc.
- Giữ đúng dữ liệu nhưng ngừng phục vụ ghi khi mạng partition.
- Phục hồi sau crash trong vài phút nhưng không đáp ứng SLO availability rất cao.

**High availability (HA)** nhấn vào khả năng phục vụ gần như liên tục theo mục tiêu; **fault tolerance** là các cơ chế/đặc tính khi lỗi xảy ra. Một hệ có thể ưu tiên **safety hơn availability** khi không đủ quorum; đó có thể là hành vi **đúng thiết kế**, không phải thiếu tính đúng của thuật toán.

### 2.7. Safety và liveness

Hai cách phân loại rất hữu ích trong thuật toán phân tán:

- **Safety:** điều xấu **không xảy ra**. Ví dụ không có hai leader khác nhau cùng commit hai lịch ghi mâu thuẫn cho một log.
- **Liveness:** điều tốt **cuối cùng có thể xảy ra** dưới các giả định cần thiết. Ví dụ một request hợp lệ cuối cùng được hoàn tất nếu đủ nút hoạt động và mạng đạt điều kiện tiến triển.

Một protocol có thể hy sinh tiến triển tạm thời để giữ safety:

~~~text
Partition xảy ra
  → không đủ quorum
  → từ chối ghi mới
  → tránh hai lịch commit trái nhau
~~~

Nhưng không thể chỉ nói “liveness được bảo đảm” nếu hệ thống có thể bị partition **vô hạn** hoặc đối thủ tiếp tục trì hoãn mọi message; phải nêu điều kiện khôi phục kết nối, fairness và giả định thời gian.

### 2.8. Ba câu hỏi kiểm định một cam kết

Khi gặp câu “cluster có độ tin cậy cao”, hãy hỏi:

1. **Sự cố gì?** Crash-stop một nút, mạng chia cắt, mất zone, lỗi ứng dụng đồng loạt, hoặc corrupt dữ liệu?
2. **Phục vụ cái gì?** Read, write, transaction nhiều key, login, thanh toán, query phân tích?
3. **Đến mức nào?** Không mất dữ liệu đã xác nhận, hoàn tất dưới 500 ms, có thể trả giá trị cũ, RPO/RTO bao nhiêu?

Một lời hứa đáng kiểm chứng cần đủ **fault model + observable behavior + threshold + scope**.

## 3. Partial failure: không nhìn thấy nhau chưa chắc đã chết

### 3.1. Crash-stop và crash-recovery

**Crash-stop:** một nút ngừng thực thi và **không trở lại** trong mô hình thuật toán đang xét. Các nút còn lại biết nút đã mất chỉ qua những dấu hiệu tương ứng.

**Crash-recovery:** nút có thể chết rồi khởi động lại, có thể mất trạng thái volatile nhưng còn dữ liệu durable. Khi trở lại, nó phải biết **log term, phiên bản dữ liệu và trạng thái được phép tham gia**.

Một giao thức an toàn với crash-stop **không tự an toàn với crash-recovery** nếu sau restart nút quên term và có thể ký nhận một quyết định cũ trái với log đã commit.

### 3.2. Mạng không bảo đảm timing tuyệt đối

Một mô hình **asynchronous** không giả định một cận thời gian cố định biết trước cho:

- Thời gian một message truyền giữa nút.
- Thời gian một tiến trình được scheduler cho chạy.
- Thời gian một nút phản hồi.

Một request chờ 5 giây chưa phản hồi có thể vì đối tác **đã crash**, nhưng cũng có thể vì **mạng chậm, GC pause, CPU overload, disk stall hoặc packet loss**.

### 3.3. Timeout là một nghi ngờ, không phải bằng chứng

Ví dụ:

~~~text
T0: A gửi heartbeat tới B.
T1: B bận pause 4 giây, không trả lời.
T2: A timeout sau 2 giây và nghi B đã chết.
T3: B tiếp tục hoạt động, tin mình vẫn đang là leader.
~~~

Nếu A lập tức chọn leader mới và cả leader cũ/mới đều được phép ghi trực tiếp vào storage không có **term/fencing**, có thể xảy ra **split-brain**. Vì vậy “heartbeat timeout” chỉ là đầu vào cho **failure detector và giao thức đổi quyền**, không tự chứng minh B đã ngừng tác động.

### 3.4. Partition là gì?

**Network partition** là tình huống liên lạc giữa những nhóm nút không đạt những điều kiện cần của hệ thống, có thể do mất kết nối, chặn gói hoặc độ trễ/mất gói khiến một số nút không giao tiếp hữu ích.

~~~text
Nhóm 1: A ↔ B       X X X       Nhóm 2: C ↔ D
                   Partition
~~~

Các nhóm có thể còn chạy CPU, còn đĩa và vẫn nhận request từ client trong nhóm của mình. Đây là **partial failure**: không phải toàn hệ thống đều chết.

Một nút bị phân vùng **không nhất thiết nhận biết chính mình bị phân vùng**; nó chỉ quan sát thiếu phản hồi ở những liên kết cụ thể.

### 3.5. Mất, lặp và đảo thứ tự thông điệp

Trong mô hình mạng thực tế, ứng dụng phải chuẩn bị cho:

- Message không đến do lỗi/timeout.
- Retry khiến **bản sao request** được gửi lại.
- Message đến trễ sau khi client đã bỏ cuộc.
- Message khác tuyến hoặc phiên đến theo thứ tự không dự đoán được.
- Kết nối TCP bị cắt khi một request đã được xử lý nhưng response chưa tới client.

TCP cung cấp byte stream theo thứ tự **trong một connection còn hoạt động**, nhưng **không bảo đảm thực thi exactly-once của yêu cầu nghiệp vụ qua những lần reconnect/retry**.

### 3.6. Byzantine fault không phải crash fault

**Crash/omission fault:** nút có thể ngừng hoặc bỏ phản hồi nhưng không chủ ý gửi những thông tin mâu thuẫn tùy ý theo mô hình.

**Byzantine fault:** nút có thể gửi thông tin không nhất quán hoặc độc hại tới các đối tác khác nhau theo mô hình, ví dụ một replica ký xác nhận hai giá trị khác nhau.

Nhiều giao thức consensus phổ biến dùng trong DB cluster, chẳng hạn họ Raft, được thiết kế chủ yếu cho **crash faults**, không phải chịu lỗi Byzantine tổng quát. Muốn Byzantine fault tolerance cần **mô hình, số nút, xác thực và thuật toán khác**; không suy “3 replicas chịu 1 crash” tương đương “3 replicas chịu 1 nút độc hại”.

### 3.7. Lỗi chung (common-mode failure)

Ba máy cùng dùng:

- Một nguồn điện.
- Một DNS resolver hay một load balancer.
- Một phiên bản phần mềm chứa cùng bug.
- Cùng thông tin cấu hình/secret hết hạn.
- Cùng storage backend hoặc control plane.

thì một lỗi tại phụ thuộc chung có thể khiến **cả ba đồng thời không phục vụ được**. Lỗi tương quan phá giả định đơn giản rằng các bản sao **hỏng độc lập**. Để phân tích availability cần vẽ cả **dependency graph và failure domains**, không chỉ đếm nodes.

### 3.8. Clock không phải nguồn chân lý đơn giản

Các máy có **wall clock** khác nhau do drift, skew, NTP adjustment hoặc điều kiện vận hành. Timestamp do A tạo sau timestamp của B **không chắc nghĩa sự kiện A đã xảy ra sau sự kiện B** nếu không có thêm giao thức.

Sử dụng:

- **Monotonic clock** để đo elapsed time/deadline cục bộ.
- **Logical clocks / sequence numbers / terms** để theo dõi quan hệ thứ tự cần thiết.
- **Distributed clock assumptions** khi một protocol thật sự dựa trên clock skew bound.

Một lease dựa vào thời gian mà không xét drift, pause và fencing có thể cho phép leader cũ **tiếp tục ghi sau khi lease đã được bên khác nhận**.

### 3.9. Một incident có thể gồm nhiều lỗi nối nhau

~~~mermaid
flowchart TD
    A["Network latency tăng"] --> B["Heartbeat timeout"]
    B --> C["Failure detector nghi leader chết"]
    C --> D["Election / failover"]
    D --> E["Nhiều clients retry cùng lúc"]
    E --> F["Replica mới quá tải"]
    F --> G["Thêm timeout và retry"]
~~~

Đây là ví dụ về **vòng khuếch đại lỗi**. Một lần mạng chậm có thể tạo **retry storm** khiến dịch vụ tiếp tục không hồi phục dù kết nối đã tốt hơn. Bài toán chịu lỗi vì vậy bao gồm **kiểm soát tải và phục hồi có giới hạn**, không chỉ phát hiện nút chết.

## 4. Đo khả dụng: SLI, SLO, downtime và error budget

### 4.1. Phải định nghĩa thế nào là “phục vụ được”

Một dịch vụ trả HTTP 200 nhưng mất 20 giây trong khi hợp đồng yêu cầu dưới 500 ms có **khả dụng** không? Câu trả lời phụ thuộc cách đặt **Service Level Indicator (SLI)**.

Ví dụ một SLI dựa trên request:

\[
\mathrm{Availability}_{\mathrm{request}}
=\frac{\text{số request hợp lệ hoàn tất đúng chuẩn}}
{\text{tổng số request hợp lệ trong phạm vi đo}}.
\]

“Đúng chuẩn” có thể yêu cầu:

- Không trả lỗi dịch vụ ngoài những loại lỗi client được loại trừ.
- **Đáp ứng trong latency threshold**.
- Dữ liệu không stale quá giới hạn cho phép.
- Giao dịch không vi phạm invariant.

Một **HTTP 200 với nội dung sai** không nên được coi là thành công ở SLI tính đúng; một HTTP 404 cho tài nguyên thật sự không tồn tại có thể **không phải lỗi availability của server**.

### 4.2. Time-based và request-based availability

Hai cách đo không giống nhau:

**Time-based:** tỉ lệ khoảng thời gian dịch vụ “up” theo phương pháp kiểm tra.

\[
A_{\mathrm{time}}
=\frac{T_{\mathrm{measured}}-T_{\mathrm{unavailable}}}
{T_{\mathrm{measured}}}.
\]

**Request-based:** tỉ lệ request đáp ứng chuẩn trong cửa sổ đo. Nếu sự cố xảy ra đúng giờ cao điểm, request-based SLI có thể xấu hơn time-based SLI nhiều. Một vài điểm health-check thành công cũng **không chứng minh** mọi đường đi nghiệp vụ đang khả dụng.

### 4.3. “Số chín” và downtime budget

Với một tháng giả định **30 ngày**:

\[
T=30\times24\times60=43\,200\ \mathrm{phút}.
\]

Nếu tính availability theo thời gian, ngân sách không khả dụng:

\[
D=(1-A)\times T.
\]

| Availability target | Tỉ lệ lỗi/thời gian không khả dụng | Downtime tương đương trong 30 ngày |
| --- | ---: | ---: |
| 99% | 1% | 432 phút = 7 giờ 12 phút |
| 99,9% | 0,1% | 43,2 phút |
| 99,95% | 0,05% | 21,6 phút |
| 99,99% | 0,01% | 4,32 phút |
| 99,999% | 0,001% | 0,432 phút = 25,92 giây |

Bảng chỉ là phép chuyển đổi **mục tiêu theo thời gian cho tháng 30 ngày**, không phải cam kết của một nhà cung cấp. Với request-based SLI, “43,2 phút” không phải cách diễn dịch chính xác nếu traffic thay đổi theo giờ.

### 4.4. SLO khác SLA

- **SLI:** số đo, ví dụ `successful_requests / valid_requests`.
- **SLO (Service Level Objective):** mục tiêu nội bộ/kỹ thuật, ví dụ ít nhất 99,9% request dưới 500 ms và đáp ứng đúng.
- **SLA (Service Level Agreement):** thỏa thuận với khách hàng, có thể bao gồm định nghĩa, miễn trừ và điều khoản xử lý khi không đạt.

SLO thường chi tiết hơn một con số availability đơn lẻ. Hệ thống có thể có **SLO riêng cho đọc, ghi, đặt hàng, thanh toán và khả năng khôi phục**, bởi mỗi loại thao tác có path/phụ thuộc khác nhau.

### 4.5. Error budget

Nếu SLO là 99,9% các request hợp lệ trong cửa sổ có \(N=2\,000\,000\) requests:

\[
E=(1-0{,}999)\times 2\,000\,000
=2\,000\text{ requests}.
\]

Đây là **error budget** theo định nghĩa request-based đã chọn. Nếu một sự cố gây 2.500 requests không đáp ứng chuẩn, hệ thống đã vượt ngân sách trong cửa sổ, dù tổng thời gian xảy ra sự cố có thể chỉ vài phút.

Error budget là **công cụ quản trị rủi ro thay đổi phần mềm và độ ổn định**, không phải “ngân sách được phép cố tình làm sai dữ liệu”. Những bất biến tiền tệ hoặc an toàn có thể cần mục tiêu **không được vi phạm** độc lập với availability budget.

### 4.6. MTBF và MTTR

Trong mô hình **repairable system** đơn giản ở trạng thái ổn định, với chu kỳ uptime và downtime có thể mô tả bằng mean time between failures (MTBF) và mean time to repair/restore (MTTR), ta thường thấy:

\[
A\approx\frac{\mathrm{MTBF}}
{\mathrm{MTBF}+\mathrm{MTTR}}.
\]

Ví dụ MTBF = 100 giờ và MTTR = 1 giờ:

\[
A\approx\frac{100}{101}\approx99{,}01\%.
\]

**Giả định của công thức rất quan trọng:** đó là mô hình trung bình cho chu kỳ uptime/downtime được định nghĩa nhất quán; không tự suy phân phối thời gian lỗi, tail latency hoặc ảnh hưởng của sự cố tương quan. Trong những tài liệu khác, MTTF và MTBF có quy ước khác cho thiết bị sửa được/không sửa được; phải thống nhất thuật ngữ.

### 4.7. Reducing MTTR đôi khi hiệu quả hơn thêm một replica

Nếu cluster có cơ chế phát hiện lỗi chậm, thủ tục failover cần thao tác thủ công và người vận hành không nhận cảnh báo, **có thêm replica** chưa chắc giảm downtime đáng kể. Giảm **thời gian phát hiện → quyết định failover → phục hồi dữ liệu → định tuyến lại request** có thể nâng availability trực tiếp.

Nhưng rút ngắn timeout quá mức cũng tăng **false suspicion và churn**. Một mục tiêu tốt phải cân đối **tốc độ phát hiện** với **độ chính xác** và chi phí bầu lại leader.

### 4.8. Latency SLO và tail latency

P50, P95, P99 là các phân vị latency trong cùng phương pháp đo. P99 = 800 ms nghĩa khoảng 99% quan sát có latency **không vượt mức ấy** theo cách tính mẫu phù hợp, không có nghĩa mọi request tối đa 800 ms.

Một request fan-out đến 20 dependencies sẽ chịu ảnh hưởng nhiều bởi **một dependency chậm** nếu phải đợi tất cả; P99 của request tổng có thể tệ hơn P99 từng thành phần theo cấu trúc phụ thuộc và tương quan.

### 4.9. User journey availability khác endpoint availability

Một hành trình “đặt hàng thành công” có thể cần:

~~~text
Login → tra sản phẩm → giữ tồn kho → thanh toán → xác nhận đơn
~~~

Nếu mỗi bước có xác suất hoàn tất riêng \(a_i\), và **giả định độc lập** (không thực tế trong nhiều lỗi chung), xác suất cả chuỗi thành công:

\[
A_{\mathrm{journey}}=\prod_{i=1}^{n}a_i.
\]

Với bốn bước, mỗi bước 99,9%:

\[
0{,}999^4\approx0{,}996006\approx99{,}60\%.
\]

Trong hệ thật, các lỗi có thể **tương quan**, bước sau chỉ diễn ra nếu bước trước thành công, có retry và fallback; công thức trên chỉ là ví dụ mô hình. Nhưng nó cho thấy vì sao **mỗi microservice 99,9%** không tự tạo user journey 99,9%.

### 4.10. Nên có cả các chỉ số về safety

Ngoài availability:

- **Số vi phạm invariant**, ví dụ hai lần bán một ghế.
- **Unknown outcome requests** chưa được reconcile.
- **Replication lag** và lỗi đọc dữ liệu stale.
- **Độ tuổi dữ liệu trong outbox** chưa được publish.
- **Số lần leader thay đổi**, quorum loss, serialization failures.
- **Khả năng restore** và thời gian thực đo.

Một dịch vụ trả lời nhanh 100% nhưng đôi khi **chấp nhận giao dịch trùng** không phải “đáng tin” theo chuẩn của bài toán tiền tệ.

## 5. Redundancy và failure domains: thêm nút chưa đủ

### 5.1. Sự dư thừa hữu ích khi các lỗi cần tránh đủ độc lập

Giả sử một nút có xác suất **không hoạt động trong một thời điểm được chọn** là \(q\), và hai nút độc lập, chỉ cần **ít nhất một nút** hoạt động. Khi đó:

\[
P(\text{cả hai hỏng})=q^2,
\]

\[
A_{1\text{-of-}2}=1-q^2.
\]

Nếu \(q=0{,}01\), availability theo mô hình:

\[
A_{1\text{-of-}2}=1-0{,}01^2=99{,}99\%.
\]

**Đây không phải dự đoán cho một dịch vụ hai server thật.** Mô hình giả định lỗi **độc lập**, hai server tương đương, load balancer/routing hoạt động, failover không có downtime và request không cần một storage chung có thể hỏng.

### 5.2. N replica nhưng yêu cầu ít nhất k sống

Nếu có \(n\) nút độc lập, mỗi nút hoạt động với xác suất \(p\), cần ít nhất \(k\) nút sống, xác suất theo mô hình binomial:

\[
A_{\ge k}=
\sum_{i=k}^{n}\binom{n}{i}p^i(1-p)^{n-i}.
\]

Với \(n=3\), \(k=2\), \(p=0{,}99\):

\[
A_{\ge2}
=\binom32p^2(1-p)+p^3
=3(0{,}99)^2(0{,}01)+(0{,}99)^3
=0{,}999702.
\]

Kết quả là **99,9702%** trong mô hình số nút đang sống; chưa tính **mạng giữa các nút, quorum membership, độ trễ, leader election và health của client path**.

### 5.3. Vì sao ba nút có thể kém khả dụng hơn hai?

Nếu thao tác yêu cầu **tất cả ba replica** phản hồi, availability lý tưởng khi mỗi nút hoạt động với \(p\) là:

\[
A_{\mathrm{all\ 3}}=p^3.
\]

Với \(p=0{,}99\), \(p^3\approx97{,}0299\%\), thấp hơn availability của một nút 99% theo mô hình. Thêm replica nhưng **bắt buộc chờ tất cả** có thể làm khả dụng thấp hơn, trong khi tăng độ bền trong một số trường hợp.

Do đó phải phân biệt:

- **Replication factor**: có bao nhiêu bản sao.
- **Ack requirement / quorum**: cần bao nhiêu bên tham gia cho một thao tác.
- **Failure independence**: các bản sao thật sự tách nhau tới mức nào.

### 5.4. Common dependency làm công thức độc lập sai

Giả sử ba app servers nằm sau **một load balancer duy nhất** và dùng **một database primary**. Nếu load balancer hoặc DB primary hỏng, cả ba app servers khỏe mạnh cũng có thể không phục vụ request.

~~~mermaid
flowchart TD
    U["Clients"] --> L["Một load balancer"]
    L --> A["App A"]
    L --> B["App B"]
    L --> C["App C"]
    A --> DB["Một DB / storage chung"]
    B --> DB
    C --> DB
~~~

Sự dư thừa phải được **đánh giá end-to-end**. Bản sao ở tầng app không loại bỏ single point of failure ở DNS, load balancer, database, secret manager hoặc mạng.

### 5.5. Replicas trên ba availability zones

Một cách triển khai:

~~~text
Zone 1: Replica A
Zone 2: Replica B
Zone 3: Replica C
~~~

Nếu mỗi zone bị mất độc lập và giao thức có thể hoạt động với **quorum 2-of-3**, cluster có thể giữ đủ số replica khi mất một zone. Nhưng cần kiểm chứng **đường mạng giữa hai zone còn lại, dữ liệu đã commit trên quorum, nguồn cấu hình chung và routing của clients**.

“Triển khai 3 AZ” không chứng minh mọi loại sự cố vùng địa lý hoặc bug rollout được chịu đựng.

### 5.6. Active–passive và active–active

**Active–passive:** một nút đang nhận lưu lượng/ghi chính; nút dự phòng chờ được promote. Cần **failover detection, data catch-up, fencing và client rerouting**.

**Active–active:** nhiều nút đồng thời phục vụ theo một contract, có thể:

- Chỉ cùng đọc/đáp ứng stateless requests.
- Cùng nhận ghi nhưng phối hợp qua **một leader/consensus log** bên dưới.
- Dùng multi-leader replication với cơ chế **conflict resolution**.

Không coi nhãn active–active đồng nghĩa **mọi nút được phép ghi cùng key mà không xung đột và không mất thông tin**.

### 5.7. Failure domain của phần mềm

Nếu cả ba replica nhận cùng một bản cập nhật chứa bug dữ liệu, chúng có thể **cùng hỏng**. Một số biện pháp:

- Rollout theo canary/rolling update.
- Version compatibility tests.
- Feature flags và rollback strategy.
- Giữ **backup bất biến/ngoài môi trường vận hành** phù hợp.
- Kiểm thử migration tương thích.

Phân vùng theo host/AZ bảo vệ trước một số lỗi hạ tầng, **không tự bảo vệ trước lỗi logic chung**.

### 5.8. Replica không phải backup

Replication có thể sao chép rất nhanh một lệnh `DELETE` sai hoặc dữ liệu bị application ghi hỏng. **Backup** cần chính sách retention, point-in-time recovery, quyền hạn và vị trí lưu khác; phải **thử restore**.

Hệ thống cần cả **replicas để phục vụ/khôi phục nhanh** và **backups để phục hồi trước những lỗi dữ liệu/khả năng phá hủy rộng**, tùy RPO/RTO.

### 5.9. Một bảng chọn số bản sao theo mục tiêu

| Kiểu triển khai | Có thể cải thiện | Chưa tự bảo đảm |
| --- | --- | --- |
| Một app server | Đơn giản, ít coordination | Chịu crash host |
| Hai app servers + load balancer | Phục vụ khi một app node hỏng nếu LB/routing ổn | DB/LB không còn SPOF |
| Ba replicas dữ liệu, majority quorum | Tolerate một replica crash trong điều kiện giao thức | WAN partition mọi phía, zero latency |
| Một primary + async replica | Đọc scale/failover tùy thiết kế | Không mất commit cuối khi primary đột ngột chết |
| Multi-region replicas | Khả năng phục vụ vùng khác sau sự cố vùng | Mọi vùng đều ghi strongly consistent với độ trễ thấp |
| Nhiều backups ở failure domains riêng | Khả năng phục hồi sau xóa nhầm/mất storage | Failover tức thì, RTO bằng 0 |

### 5.10. Failover có phải zero downtime?

Ngay cả khi dữ liệu đã có replica tốt:

1. Phát hiện hoặc nghi ngờ nút cũ không phục vụ.
2. Xác minh/đạt đủ quyền **chọn leader mới**.
3. Xử lý **fencing leader cũ**.
4. Phục hồi/integrate log hoặc dữ liệu cần thiết.
5. Định tuyến clients sang endpoint mới.
6. Phục vụ lại ở mức SLO.

Các bước có thể có **khoảng gián đoạn**. Một failover tự động không đồng nghĩa **không có lỗi request**; cần retry/idempotency và xác minh hành vi end-to-end.

## 6. Nhân bản dữ liệu: chi phí xác nhận và độ mới

### 6.1. Replication bảo vệ điều gì?

Một dữ liệu chỉ nằm trên ổ đĩa của một máy có nguy cơ không truy cập được khi máy ấy hỏng. **Replication** tạo các bản sao ở nhiều nút, giúp phục vụ read hoặc khôi phục khi bản sao khác không sẵn sàng.

Nhưng muốn biết dữ liệu **đã commit** tồn tại ở đâu, cần một giao thức:

~~~text
Client → Primary A: write X=1
A → Replica B: replicate X=1
A → Replica C: replicate X=1
Khi nào A trả success?
~~~

Trả lời câu hỏi cuối là trọng tâm đánh đổi **latency vs durability/consistency vs availability**.

### 6.2. Asynchronous replication

Ở mô hình đơn giản:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as Primary A
    participant B as Replica B
    C->>A: Write X=1
    A->>A: Lưu/commit cục bộ theo contract
    A-->>C: Success
    A->>B: Replicate X=1 (sau đó)
    B-->>A: ACK (có thể đến sau)
~~~

Ưu điểm thường gặp: **latency của client** không phải chờ replica. Nhưng nếu primary chết sau khi client đã nhận success mà **trước khi bản sao đủ mạnh** nhận/ghi dữ liệu, một failover tới replica cũ có thể **không chứa commit vừa xác nhận**.

Mức dữ liệu có thể mất cần được phát biểu theo **RPO/fault model**. Không phải mọi hệ async replication đều có cùng chính sách failover; có hệ từ chối promote replica quá cũ hoặc có cơ chế bổ sung.

### 6.3. Synchronous/quorum acknowledgment

Trong một giao thức khác, A chỉ báo success khi những bản sao cần thiết xác nhận trạng thái đã đạt mức được yêu cầu:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as Leader A
    participant B as Replica B
    participant D as Replica C
    C->>A: Write X=1
    A->>B: Replicate log entry
    A->>D: Replicate log entry
    B-->>A: ACK
    Note over A: Nếu A+B là quorum hợp lệ
    A-->>C: Success theo commit contract
    D-->>A: ACK có thể đến sau
~~~

Một **ACK** có thể có nghĩa “đã nhận vào RAM”, “đã ghi vào journal bền”, “đã áp dụng vào state machine” hoặc một mức khác. Không nên nói “sync replicated” mà không nêu **ack đã tới tầng nào**.

Synchronous/quorum acknowledgment có thể giảm cửa sổ mất dữ liệu sau lỗi cho fault model đã hứa, nhưng **mạng chậm/partition** có thể khiến commit phải chờ hoặc không tiến triển.

### 6.4. Primary–replica read có thể cũ

Nếu write được commit ở primary rồi client đọc từ replica chưa áp dụng log, có thể thấy giá trị cũ. Đây là **replication lag**, không nhất thiết là sai atomicity tại primary.

Nếu API cam kết **read-your-writes**, cần:

- Route read tới một replica đã bắt kịp commit đã thấy của client.
- Dùng **version/log position/consistency token**.
- Hoặc đọc leader theo contract hệ thống.

Một router round-robin ngẫu nhiên tới mọi replica **không tự bảo đảm** read-your-writes hoặc linearizability.

### 6.5. Multi-leader replication

Trong mô hình nhiều leader, các vùng có thể nhận ghi độc lập rồi trao đổi thay đổi. Khi hai vùng đồng thời sửa **cùng một bản ghi**, phải giải quyết conflict:

~~~text
Region A: name = "Lan"
Region B: name = "Linh"
Network partition → hai bản cùng được chấp nhận
Heal → đồng bộ: kết quả cuối là gì?
~~~

Có các chiến lược last-write-wins, merge theo domain, CRDT, conflict queue cho người dùng hoặc quy tắc đặc thù. Nhưng **last-write-wins có thể làm mất một update hợp lệ** và phụ thuộc timestamp/ordering semantics; không phù hợp cho mọi bài toán, nhất là tiền tệ.

### 6.6. CRDT và công việc phối hợp

Một số cấu trúc như **CRDT (Conflict-free Replicated Data Types)** được thiết kế để các replica có thể cập nhật trong điều kiện nhất định rồi hợp nhất mà vẫn hội tụ, với các giả định về delivery và operations.

Ví dụ một grow-only set có thể hợp nhất bằng union:

\[
S_{\mathrm{merged}}=S_A\cup S_B.
\]

Phép union có **giao hoán, kết hợp, lũy đẳng**:

\[
A\cup B=B\cup A,\quad
(A\cup B)\cup C=A\cup(B\cup C),\quad
A\cup A=A.
\]

Nhờ đó thứ tự/lặp message không làm đổi kết quả merge của loại set này. Nhưng một CRDT **không tự thực hiện invariant toàn cục** như “mỗi vé chỉ bán đúng một lần” hoặc “số dư không âm” khi các vùng nhận giao dịch độc lập; cần hạn mức/escrow hoặc phối hợp bổ sung.

### 6.7. Eventual convergence không quy định thời điểm cụ thể

Trong một giao thức eventual consistency có tiến triển, nếu không còn write mới và các cập nhật cần thiết cuối cùng được truyền/áp dụng theo assumptions, replicas có thể hội tụ. Đây là đặc tính **trong điều kiện**, không phải cam kết:

- Mọi read luôn mới.
- Các replicas hội tụ trong **đúng 100 ms** nếu chưa nêu bound.
- Dữ liệu không bị ghi đè mất tác dụng khi xung đột.
- Toàn bộ nghiệp vụ đa key giữ invariant.

### 6.8. Khi nào chọn async và khi nào chọn sync?

| Yêu cầu | Thường nghiêng về | Đánh đổi cần kiểm tra |
| --- | --- | --- |
| Cập nhật profile không cực kỳ nhạy cảm độ trễ | Async replication có thể phù hợp | Staleness, failover data loss |
| Giao dịch tiền tệ được xác nhận | Quorum/sync durability hoặc giao thức mạnh phù hợp | WAN latency, quorum loss, backup |
| Read-heavy catalogue | Replicas đọc và cache | Invalidation, read-your-writes, staleness |
| Ghi nhanh trong các vùng đang partition | Multi-leader/eventual theo domain | Conflict handling, invariant |
| Một ghế chỉ được bán một lần | Central serialization/quorum/unique reservation | Availability khi thiếu quorum, contention |

Không có tính chất “nhanh, luôn sẵn sàng, đồng bộ tức thì và không cần phối hợp” cho mọi nghiệp vụ dưới mọi network partition. Đúng thiết kế là **làm rõ điều nào phải được bảo vệ**.

### 6.9. Nhân bản không giống mã hóa xóa

**Replication** lưu nhiều bản dữ liệu (có thể trọn vẹn). **Erasure coding** có thể chia dữ liệu thành các mảnh dữ liệu/parity để khôi phục khi mất một số mảnh theo code.

Erasure coding có thể tiết kiệm dung lượng hơn lưu nhiều full copies, nhưng đọc/ghi, reconstruct, update parity và recovery có **chi phí CPU/băng thông/phối hợp** khác. Một hệ lưu trữ thường kết hợp nhiều cơ chế theo hot/cold data và yêu cầu latency.

### 6.10. Chọn cấp độ nhất quán theo từng loại thao tác

Một ứng dụng có thể chấp nhận:

- Gợi ý nội dung: stale vài phút, eventual convergence.
- Hiển thị tồn kho: stale ngắn với chỉ thị “có thể thay đổi”.
- Xác nhận bán đơn vị hàng cuối: phải giữ **invariant không bán quá số lượng**.
- Lịch sử giao dịch đã commit: đọc phải tương ứng với mốc phù hợp và không thấy bản ghi chưa đủ điều kiện.

Không phải cả hệ thống chỉ có một nhãn “strong consistency” hoặc “eventual”. Nên đặt **contract cho từng operation và mỗi nhóm dữ liệu**, rồi chọn tầng lưu trữ/phối hợp đáp ứng.

## 7. CAP: điều gì xảy ra khi mạng chia cắt?

### 7.1. CAP cần được đọc trong đúng mô hình

Trực giác CAP: đối với mô hình hệ thống dữ liệu phân tán có thể gặp **network partition**, không thể luôn đồng thời bảo đảm cả:

- **C — Consistency:** trong phát biểu CAP quen thuộc, chủ yếu gắn với **linearizability của thao tác trên đối tượng dữ liệu** theo contract, không phải “ACID consistency” trong mọi ý nghĩa.
- **A — Availability:** mọi request của client hợp lệ gửi tới một nút **không thất bại** phải nhận được một response theo mô hình (không phải chờ vô hạn), với các điều kiện định nghĩa của mô hình.
- **P — Partition tolerance:** hệ thống tiếp tục có các yêu cầu đã xác định dù một số message giữa nhóm nút bị mất/không thể trao đổi.

Đây là **giới hạn lý thuyết trong một mô hình cụ thể**, không phải công thức “chọn hai trong ba” cho mọi tình huống, không phải bảng đo SLO, và không phải tuyên bố một hệ mạnh về consistency thì lúc nào cũng chậm.

### 7.2. Một ví dụ chia cắt hai nhóm

Giả sử hai replicas A và B lưu giá trị ban đầu \(x=0\), sau đó không liên lạc được:

~~~text
Client 1 ──> A        X mạng partition X        B <── Client 2
               x=0                                  x=0

Client 1 yêu cầu: write x=1.
Client 2 yêu cầu: read x.
~~~

Nếu A trả thành công cho write và B vẫn phải trả kết quả ngay cho read, B **không biết** A đã viết giá trị 1. Nếu contract yêu cầu **linearizable read sau một write hoàn tất theo real-time order**, B không thể an toàn trả giá trị 0 như thể đó là current state.

Trong mô hình ấy, hệ thống phải chọn hành vi nào sẽ bị giới hạn:

- **Ưu tiên consistency/safety:** một phía có thể **từ chối/chờ** thao tác không thể chứng minh an toàn.
- **Ưu tiên availability của từng phía:** cho phép phản hồi trên hai phía, nhưng một read có thể **stale** hoặc write có thể tạo xung đột cần giải quyết về sau.

Không thể dựa vào một thông điệp không thể truyền để có thông tin mà nút B chưa nhận.

### 7.3. “Partition tolerance” không phải tùy chọn tắt partition

Một hệ thống chạy qua mạng thực có thể **bị chia cắt** dù kỹ sư không chọn chữ P. Khi partition xảy ra, hệ thống phải định nghĩa cách xử lý:

~~~text
Không thể liên lạc giữa nhóm A và B.
       |
       +-- Dừng/mặc định lỗi ở phía thiếu thẩm quyền.
       |
       +-- Tiếp tục phục vụ trên từng phía với dữ liệu có thể cũ.
       |
       +-- Chỉ phục vụ một tập thao tác an toàn không cần phối hợp.
~~~

“Chọn CA, không chọn P” thường không phải câu trả lời hữu ích cho một hệ phải chịu network partition thật; có thể có hệ thống **giả định mạng đáng tin, hoặc chọn không phục vụ khi partition**, nhưng phải nêu rõ mô hình và hậu quả.

### 7.4. CAP availability khác SLO 99,99%

Availability trong CAP là một điều kiện **liveness/response** lý thuyết; còn **SLO availability** có cửa sổ đo, deadline, định nghĩa success và loại request. Một hệ CP có thể đạt request-based SLO rất cao trong hạ tầng thực vì partition hiếm, dù về mặt mô hình nó sẽ **từ chối một số request khi thiếu quorum**.

Một hệ AP có thể luôn trả một response theo mô hình nhưng **trả dữ liệu stale** hoặc chưa giải quyết xung đột, nên không đạt **correctness SLO** của ứng dụng thanh toán.

### 7.5. Strong consistency không phải một nhãn duy nhất

Các khái niệm khác nhau:

| Mô hình | Câu hỏi trọng tâm |
| --- | --- |
| Linearizability | Một operation có thể xem là xảy ra ở một điểm giữa invocation và response, tôn trọng thứ tự thực của các operation không chồng lấp? |
| Serializability | Các transactions tương đương với một lịch tuần tự hợp lệ? |
| Strict serializability | Transaction serializability có thêm yêu cầu real-time order theo định nghĩa? |
| Read-your-writes | Một client sau khi ghi có nhìn thấy thay đổi của chính mình trong phạm vi hứa không? |
| Monotonic reads | Một client có tránh đọc lùi về một version cũ hơn đã thấy trước không? |
| Eventual consistency | Nếu không còn cập nhật mới và thông điệp cần thiết cuối cùng được trao đổi, replicas có hội tụ không? |

**Linearizability khác ACID consistency**, và serializability không tự tôn trọng **real-time order** ở mọi hệ. Một hệ có thể hứa một tính chất cho **một key**, nhưng không hứa cùng tính chất cho một transaction **nhiều key**.

### 7.6. Linearizability và “thời điểm xảy ra”

Giả sử:

~~~text
T0: Client A bắt đầu write(x=1).
T1: Server xác nhận write hoàn tất.
T2: Client B bắt đầu read(x), với T2 > T1.
T3: B nhận kết quả read.
~~~

Nếu hệ bảo đảm **linearizable register** và không có write khác, read của B phải thấy **1**. Nếu read bắt đầu **trong lúc write vẫn đang chồng lấp** (trước T1), một số thứ tự tương đương có thể hợp lệ; không được gán thứ tự tuyệt đối chỉ từ timestamp đơn lẻ khi operations overlap.

### 7.7. Eventual consistency và xung đột

Nếu hai phía đều nhận update khi partition:

~~~text
Giá ban đầu: 10.
Nhóm A ghi 11.
Nhóm B ghi 12.
Sau heal, cả hai phải hội tụ về giá nào?
~~~

Không có câu trả lời “đương nhiên 12” nếu chưa có conflict resolution rule. Có thể chọn last-write-wins, version vectors, domain merge, CRDT hoặc manual reconciliation. Mỗi cách giữ/mất thông tin khác nhau.

Khả dụng khi partition có thể đổi thành **chi phí xử lý xung đột sau heal**, không phải “miễn phí”.

### 7.8. Lựa chọn C/A theo từng operation

Một dịch vụ có thể:

- Cho phép **đọc cache stale** để hiển thị catalog.
- Từ chối **mua vé cuối cùng** khi không xác định được ownership/quorum.
- Cho phép ghi event tại edge rồi đồng bộ sau, với ID và quy tắc hợp nhất.
- Giữ **các invariant tiền tệ** bằng giao dịch cần phối hợp.

Thiết kế tốt thường xác định **operation nào có thể degrade an toàn**, thay vì gán một chữ “CP” hoặc “AP” cho toàn bộ hệ thống.

### 7.9. PACELC như một cách nhớ đánh đổi

Một cách mô tả thường gặp là **PACELC**: *if Partition, trade off Availability versus Consistency; Else, trade off Latency versus Consistency*. Nó giúp nhớ rằng **ngay cả khi mạng không partition**, phối hợp để đạt một số mức nhất quán có thể tăng **latency** so với trả lời từ replica local.

PACELC là **khung phân tích**, không phải một định lý thay thế mọi performance model; có nhiều tối ưu như batching, locality, caching, read lease và pipelining. Phải đo **giao thức cụ thể**.

### 7.10. Không dùng CAP để từ chối mọi bài toán thực tế

CAP không nói:

- “Bất khả thi xây DB có consistency tốt và availability cao.”
- “Một hệ chỉ có hai trong ba chữ C/A/P trong mọi thời điểm.”
- “Hễ dùng quorum là hệ CP và mọi read chính xác.”
- “Không thể dùng cache và giao dịch mạnh trong cùng ứng dụng.”
- “Mọi hoạt động mạng luôn phải chờ đồng thuận toàn cluster.”

Kết luận đúng: **khi thông tin không thể truyền giữa những nhóm có thể nhận request, một số cam kết mạnh về tính mới và đáp ứng đồng thời là bất khả thi**. Từ đó cần thiết kế **hành vi đúng và có thể giải thích** khi gặp lỗi.

## 8. Quorum: phối hợp bằng các tập nút giao nhau

### 8.1. Majority quorum là gì?

Với \(N\) voting replicas, một **majority quorum** chứa hơn một nửa số votes:

\[
q=\left\lfloor\frac{N}{2}\right\rfloor+1.
\]

| Số voting nodes \(N\) | Majority \(q\) | Số node crash có thể chịu nếu các node còn lại kết nối đủ |
| ---: | ---: | ---: |
| 1 | 1 | 0 |
| 2 | 2 | 0 |
| 3 | 2 | 1 |
| 4 | 3 | 1 |
| 5 | 3 | 2 |
| 7 | 4 | 3 |

Giới hạn ở cột cuối là **mức lỗi crash theo số lượng** trong điều kiện **các nút còn lại có thể liên lạc và phục vụ**, không phải bằng chứng về client reachability, latency hay durability. Với \(N=4\), majority 3 cũng chỉ chịu được **một lỗi**, giống \(N=3\); số nút chẵn không tự tăng crash tolerance.

### 8.2. Tại sao hai majorities luôn có giao?

Hai tập \(Q_1,Q_2\) trong vũ trụ \(N\) phần tử, nếu:

\[
|Q_1|+|Q_2|>N,
\]

thì:

\[
Q_1\cap Q_2\ne\varnothing.
\]

Lý do: nếu hai tập không giao thì tổng số phần tử của chúng **không thể vượt N**. Với majority \(q>\frac{N}{2}\), ta có \(2q>N\), nên **hai majorities bất kỳ phải có ít nhất một node chung**.

### 8.3. Quorum intersection dùng để làm gì?

Giao nhau hữu ích để những quyết định ở hai vòng/giai đoạn khác nhau có **một nút mang thông tin chung**, cho phép protocol bảo vệ thứ tự log, phiên bản hoặc quyền bỏ phiếu.

Nhưng **sự giao nhau đơn thuần không đủ**. Một protocol còn phải quy định:

- Nút trong giao phải **giữ thông tin gì và bền tới đâu**.
- Thành viên có thể **bỏ phiếu cho gì** trong mỗi term/epoch.
- Khi đọc, client phải **chọn version nào**.
- Khi write được coi commit, các ACK có thỏa tính bền phù hợp không?
- Membership changes và crash recovery có giữ invariant quorum không?

Quorum là **cấu trúc toán học phục vụ thuật toán**, không phải thuật toán hoàn chỉnh.

### 8.4. Read quorum R, write quorum W

Trong một mô hình replicated register đơn giản với \(N\) copies, các thiết kế có thể yêu cầu:

\[
R+W>N
\]

để mọi tập đọc gồm R nút giao với mọi tập ghi gồm W nút **trong cùng membership ổn định**.

Nếu cần **hai tập ghi cũng giao nhau**, ta thường xét:

\[
2W>N.
\]

Ví dụ \(N=5\), \(R=3\), \(W=3\): \(R+W=6>5\), \(2W=6>5\). Nhưng **chỉ các bất đẳng thức này không chứng minh linearizable reads/writes**.

### 8.5. Vì sao R+W>N không tự tạo strong consistency?

Một đọc có thể nhận các version:

~~~text
Replica A: v2
Replica B: v1
Replica C: v1
~~~

Nếu đọc 3 nút rồi chọn **bản được nhiều nút nhất** (v1), nó có thể trả giá trị cũ dù một write v2 đã commit theo contract tương ứng và được chỉ một subset biết ở thời điểm đọc. Một giao thức đúng cần **version ordering, read-repair/write-back, lock hoặc điều kiện commit** tùy mô hình.

Trong hệ dùng **sloppy quorums/hinted handoff** hoặc đặt replicas lên những tập động, các tập trả ACK có thể **không giao nhau theo như tính trên N home replicas**, nên phải xét thực tế giao thức, không chỉ tham số \(R,W\).

### 8.6. Majority write và một replica hỏng

Giả sử ba voting nodes A, B, C, muốn ghi log theo leader-based majority:

~~~text
Leader A nhận entry e.
A ghi entry vào log local.
A gửi e tới B và C.
B ACK hợp lệ.
C bị partition.
A+B = 2-of-3 → có thể đạt quorum commit
theo quy tắc cụ thể của protocol.
~~~

Nếu A hỏng sau commit, B có thể tham gia lựa chọn leader mới, và giao thức bầu chọn/log freshness phải bảo vệ việc **không để e bị mất khỏi lịch đã commit**. Chi tiết này đến từ **thuật toán consensus**, không chỉ tính majority.

### 8.7. Quorum write không phải đợi mọi replica

Một lợi ích của majority quorums: có thể tiếp tục khi **một số replica chậm hoặc hỏng** mà không phải chờ tất cả. Nhưng commit latency vẫn phụ thuộc vào:

- Leader nhận request nhanh thế nào.
- Log local đã durable chưa.
- **Replica nhanh thứ q-1** trong nhóm follower phản hồi thế nào.
- Băng thông/RTT của đường đi.
- CPU/serialization/disk flush.

Nếu chỉ một follower ở xa và một follower gần, leader có thể chọn ACK gần để đạt quorum trong trạng thái bình thường; nhưng sau khi follower gần chết, latency có thể tăng vọt vì phải chờ vùng xa.

### 8.8. Partition đa số và thiểu số

Với 5 voters, partition thành nhóm 3 và nhóm 2:

~~~text
Group G1: A B C (3)   X   Group G2: D E (2)
~~~

Với majority-based consensus, G1 **có thể** đạt quorum cho election/commit (nếu đủ leader/protocol state). G2 **không có majority**, nên không được tự commit một log riêng dưới cùng contract.

G2 có thể **từ chối ghi, trả lỗi/quá hạn, hoặc phục vụ dữ liệu cũ nếu API cho phép rõ**. Nút còn sống ở G2 không có nghĩa những request ghi tới G2 phải được chấp nhận.

### 8.9. Một node “witness” không nhất thiết giữ đủ data

Một hệ có thể dùng **voting witness/arbiter** để phá hòa phiếu. Nhưng nếu witness không lưu toàn bộ dữ liệu, việc đủ **election votes** không tự bảo đảm dữ liệu cần thiết có đủ replicas để phục hồi.

Thiết kế phải phân biệt **quorum cho quyền quyết định** và **quorum cho dữ liệu/durability**, theo protocol của hệ. Một cụm có thể bầu leader hợp lệ nhưng chưa thể phục vụ đọc/ghi vì thiếu copy dữ liệu.

### 8.10. Membership thay đổi là một transaction riêng

Thay 3 voters \(A,B,C\) bằng \(B,C,D\) không nên thực hiện theo kiểu “mỗi nút tự đổi danh sách thành viên khi thích”. Nếu một nhóm dùng membership cũ và một nhóm dùng membership mới không phối hợp, có thể sinh hai quorum **không giao nhau theo cấu hình khác nhau**.

Các thuật toán như **joint consensus** hoặc reconfiguration protocols giải quyết việc đổi membership an toàn theo quy tắc của chúng. Đây là một **chi phí phối hợp ẩn** khi autoscaling các nút lưu trạng thái, khác việc thêm bớt stateless app instances sau load balancer.

### 8.11. Đếm số nút sống không thay kiểm tra quorum connectivity

Giả sử có 3 nút A, B, C đều còn process chạy, nhưng:

~~~text
A không liên lạc được B hay C.
B không liên lạc được A hay C.
C không liên lạc được A hay B.
~~~

**Số nút sống = 3**, nhưng không nhóm nào có thể trao đổi thông điệp để đạt majority theo giao thức cần kết nối. Một dashboard chỉ đếm “healthy processes: 3/3” **không chứng minh dịch vụ ghi còn available**.

### 8.12. Quorum trong thực tế cần ranh giới thời gian

Ngay cả nếu cuối cùng một quorum phản hồi, client có deadline 300 ms. Nếu RTT giữa các replica 500 ms, thao tác không đáp ứng **latency SLO**. Một số thuật toán có liveness **khi mạng eventually timely**, nhưng SLO theo milliseconds là yêu cầu mạnh hơn cần đo/thiết kế rõ.

Quorum là công cụ bảo vệ **safety under failures**; nó không xóa **chi phí thời gian phối hợp**.

## 9. Leader election, consensus, term và fencing

### 9.1. Vì sao phải chọn leader?

Nếu mọi node đều tự chấp nhận write trên cùng một key mà không có conflict protocol, hai nút có thể tạo ra **hai lịch sử dữ liệu trái nhau**. Một thiết kế phổ biến là đưa thao tác ghi qua **một leader của một nhóm replica** tại một thời điểm, rồi sao chép log và commit theo protocol.

~~~mermaid
flowchart LR
    C1["Client 1"] --> L["Leader"]
    C2["Client 2"] --> L
    L --> F1["Follower B"]
    L --> F2["Follower C"]
    F1 --> L
    F2 --> L
~~~

Leader giúp tổ chức **thứ tự đề xuất** và phân phối log, nhưng leader có thể crash hoặc mất kết nối. Hệ thống cần **election và ngăn leader cũ tiếp tục ghi trái quyền**.

### 9.2. Consensus là bài toán gì?

Trong cách trình bày khái quát, **consensus** yêu cầu các participant đạt được một quyết định thống nhất theo các tính chất như:

- **Agreement:** các bên quyết định không chọn hai giá trị mâu thuẫn.
- **Validity:** quyết định thuộc tập giá trị hợp lệ được đề xuất theo định nghĩa protocol.
- **Termination/liveness:** các participant phù hợp cuối cùng quyết định **dưới những giả định tiến triển** được công bố.

Một replicated state machine dùng consensus để các replicas **áp dụng cùng một dãy lệnh đã commit theo thứ tự tương ứng**, chứ không chỉ chọn một giá trị duy nhất rồi dừng.

### 9.3. Raft ở mức trực giác

Một consensus protocol kiểu **Raft** tổ chức trạng thái như leader, follower, candidate; dùng **term** đánh số nhiệm kỳ, vote, log replication, election timeout và quy tắc commit.

~~~mermaid
stateDiagram-v2
    [*] --> Follower
    Follower --> Candidate: Election timeout
    Candidate --> Leader: Nhận đủ votes theo quy tắc
    Candidate --> Follower: Nhận term mới / leader hợp lệ
    Leader --> Follower: Quan sát term cao hơn
    Candidate --> Candidate: Không đạt quorum, thử vòng mới
~~~

Sơ đồ là **hình dung**, không chứa đầy đủ guard conditions của Raft. Raft được thiết kế với những quy tắc quan trọng về **log freshness, leader completeness, term, commit index và persistent state**; thiếu chúng thì mô phỏng “bầu người nhiều vote nhất” **không còn là Raft đúng**.

### 9.4. Term/epoch dùng để nhận diện quyền cũ

Giả sử:

~~~text
Term 17: A là leader.
A bị partition khỏi B,C.
Term 18: B được majority bầu làm leader.
A vẫn nghĩ mình là leader ở term 17.
~~~

Với protocol đúng, B/C dùng thông tin term và các quy tắc log/vote để không cho A **commit log mâu thuẫn**. Nhưng nếu A còn quyền gọi một **hệ thống bên ngoài consensus group** (ví dụ lưu file trên shared storage), thuật toán consensus nội bộ **không tự chặn** A tác động lên tài nguyên ngoài.

### 9.5. Split-brain

**Split-brain** mô tả tình trạng nhiều nhóm/instance cùng nghĩ mình là chủ thể có quyền điều khiển, dẫn tới kết quả bất nhất nếu **không có cơ chế arbitration**.

~~~text
A bị chậm, bị nghi chết.
B được chọn leader mới.
A hồi phục và tiếp tục ghi vào storage bên ngoài.
~~~

Việc có hai nút **tự nhận leader** không nhất thiết có nghĩa consensus log đã mất safety: một protocol consensus đúng có thể từ chối commit của nút cũ. Nhưng **external side effects** vẫn cần được bảo vệ bằng cơ chế quyền sở hữu tương ứng.

### 9.6. Fencing token

Một cách chống leader cũ ghi tài nguyên ngoài là cấp **token tăng đơn điệu** theo mỗi lần đổi quyền. Storage/worker nhận lệnh phải **từ chối token cũ hơn token lớn nhất đã thấy**:

~~~text
Leader A: fencing token = 41.
A bị pause.
Leader B: fencing token = 42.
B gửi WRITE(value=2, token=42) → storage chấp nhận.
A tỉnh dậy, gửi WRITE(value=1, token=41).
Storage thấy 41 < 42 → từ chối lệnh cũ.
~~~

Điều quan trọng: **token được tạo ra và kiểm tra trong một protocol nhất quán**. Chỉ đặt biến `term` trong process mà không có bộ phận **enforce token ở tài nguyên** thì không phải fencing thật.

### 9.7. Fencing token khác timestamp

Nếu A và B dùng đồng hồ tường khác nhau, timestamp của leader cũ **có thể lớn hơn** timestamp leader mới. Vì vậy “chỉ nhận timestamp lớn nhất” có thể thất bại khi clock skew.

Fencing token nên đến từ một cơ chế **tăng đơn điệu có tính thứ tự/quyền** (ví dụ counter trong service điều phối có contract phù hợp), không chỉ lấy `time.time()` trên từng máy.

### 9.8. Lease

Một **lease** cấp quyền có thời hạn. Ví dụ một coordinator cho A quyền xử lý job trong 30 giây theo một hợp đồng clock/timeouts. Nếu A không gia hạn, quyền có thể được cấp lại cho B.

Nhưng A có thể:

1. Nhận lease.
2. Bị GC pause hoặc suspend lâu.
3. Hết lease theo service điều phối.
4. B nhận lease mới.
5. A tỉnh dậy và tiếp tục thao tác cũ.

Để giữ safety, cần kiểm tra **lease validity/fencing** tại thời điểm tác động và xem xét bounds của clock drift/pause. Không dùng “A đã từng nhận lease” làm bằng chứng quyền còn hiệu lực mãi.

### 9.9. Tại sao election cần quorum?

Nếu election chỉ cần một nút tự tuyên bố leader sau timeout:

~~~text
A không thấy B → A tự leader.
B không thấy A → B tự leader.
~~~

Hai phía có thể đồng thời đưa ra lịch ghi riêng. Quorum voting cùng persistent term/log rules giúp **ràng buộc những nhiệm kỳ có thể commit**. Nhưng nếu quorum mất, hệ thống có thể phải **ngừng tiến triển** ở một số thao tác để bảo toàn safety.

### 9.10. Failure detector và false positives

Heartbeat thường dùng để nghi ngờ nút không phản hồi. Timeout quá ngắn gây **false positives** khi GC/disk/network chậm, khiến election churn và tăng tải; quá dài khiến **failover chậm**, tăng downtime.

Một số hệ dùng adaptive timeouts hoặc thống kê latency. Nhưng không có một timeout hữu hạn luôn phân biệt hoàn hảo **nút chết** với **nút cực kỳ chậm** trong mô hình bất đồng bộ không có time bound.

### 9.11. FLP và giới hạn tiến triển

Một kết quả lý thuyết nổi tiếng là **FLP impossibility**: trong mô hình **asynchronous message-passing**, với thuật toán consensus deterministic và khả năng có **một process crash** theo các giả định của định lý, không thể bảo đảm **termination trong mọi execution** đồng thời giữ các điều kiện yêu cầu.

Không được diễn dịch FLP thành “consensus ngoài đời không thể xây”. Các protocol thực dụng dựa vào **timeouts, randomized behavior hoặc giả định eventual synchrony/partial synchrony** để tiến triển trong những điều kiện vận hành đủ tốt, trong khi giữ safety khi điều kiện thời gian không thỏa.

### 9.12. Consensus khác two-phase commit

| Chủ đề | Consensus/replicated log | Two-phase commit (2PC) |
| --- | --- | --- |
| Câu hỏi chính | Các nút thống nhất thứ tự/quyết định của trạng thái replicated | Nhiều resource managers cùng quyết định commit/abort của transaction |
| Khi coordinator/leader hỏng | Có thể elect leader mới theo protocol, nếu đủ điều kiện | Prepared participants có thể block chờ quyết định |
| Cần log bền? | Có trong nhiều protocol crash-recovery | Có để recovery quyết định và prepared state |
| Giải quyết mọi external side effect? | Không | Chỉ participants hỗ trợ prepare/commit |
| Có thể kết hợp? | Có; coordinator/metadata state có thể được replicated | Có thể phối hợp với consensus ở một tầng khác |

Không khẳng định “consensus luôn tốt hơn 2PC” hay “2PC là consensus”: chúng **giải quyết các bài toán liên quan nhưng khác nhau** và có thể cùng xuất hiện trong distributed databases.

### 9.13. Read từ leader có luôn linearizable không?

Không tự động. Một leader cũ bị partition có thể còn phục vụ read từ local state nếu chưa biết mình mất quyền. Một protocol muốn **linearizable read** cần xác nhận điều kiện leadership/commit phù hợp (ví dụ read-index/quorum heartbeat/lease đã được chứng minh an toàn) hoặc đi qua một cơ chế read có độ mạnh tương đương.

Do đó:

> “Read từ nút đang gắn nhãn leader” **không đủ** để chứng minh luôn thấy giá trị mới nhất sau failover.

### 9.14. Election không xóa chi phí vận hành

Một cụm mạnh vẫn cần:

- Theo dõi term/leader changes và nguyên nhân.
- Phát hiện log lag, slow disk, disk full.
- Quản lý membership/reconfiguration.
- Chuyển request sang leader mới và dọn connections cũ.
- Chặn writes từ old leader tới external storage.
- Kiểm tra client retries và idempotency.

Safety của consensus log và **availability của toàn ứng dụng** là hai mức kiểm chứng khác nhau.

## 10. Chi phí phối hợp: số message, RTT và critical path

### 10.1. Một thao tác cục bộ so với một thao tác cần quorum

**Local read:** một nút đã có dữ liệu phù hợp có thể đọc RAM/SSD rồi trả kết quả theo API.

**Quorum write:** nút nhận request có thể phải:

1. Chuyển request tới leader nếu mình không phải leader.
2. Serialize và append log.
3. Gửi log entry tới followers.
4. Chờ ACK đủ quorum theo contract.
5. Commit/apply hoặc xác nhận commit.
6. Trả response về client.

Với cùng dữ liệu, đường đi thứ hai có **nhiều message/round trip và điểm chờ** hơn; đổi lại nó có thể giữ một invariant quan trọng về thứ tự/durability.

### 10.2. Một mô hình độ trễ đơn giản

Gọi:

- \(T_{c\to l}\): độ trễ request từ client tới leader.
- \(T_{\mathrm{log}}\): thời gian xử lý/ghi log nội bộ cần thiết.
- \(T_{\mathrm{quorum}}\): thời gian leader chờ những replica cần thiết.
- \(T_{\mathrm{apply}}\): thời gian commit/apply theo API.
- \(T_{l\to c}\): độ trễ response.

Ta có mô hình khái niệm:

\[
T_{\mathrm{write}}
\approx T_{c\to l}+T_{\mathrm{log}}
+T_{\mathrm{quorum}}+T_{\mathrm{apply}}
+T_{l\to c}.
\]

Các thành phần **có thể chồng lấp/pipeline**, nên đây là cách chia critical path, **không phải công thức chính xác cho mọi protocol**. Nếu client nằm ở vùng xa leader, riêng hai đoạn client–leader cũng có thể là phần lớn latency.

### 10.3. Một round trip không bằng “một packet”

Một **round trip** gồm message đi và phản hồi quay lại. Một thao tác có thể phát **nhiều packets** do payload lớn, retransmission hoặc transport framing, nhưng vẫn chỉ gồm một pha đồng bộ được chờ trong algorithm.

Ngược lại, protocol có thể dùng **một connection TCP** nhưng nhiều logical round trips. Connection reuse giảm handshake overhead, không loại bỏ việc đợi quorum/commit.

### 10.4. Độ trễ mạng diện rộng

Giả sử leader ở vùng A, một follower cần thiết ở vùng B có RTT 80 ms. Nếu một commit **bắt buộc chờ ACK round trip** với B, thì riêng pha đó có cận độ trễ vào cỡ RTT theo giả định truyền message và chưa tính queue/disk/serialization; **không thể tối ưu code Python** để làm cặp máy cách xa phản hồi tức thì.

Với `T_{\mathrm{quorum}}`, khi đủ quorum phải đợi follower **chậm thứ q−1** trong tập tham gia, chứ không nhất thiết đợi follower chậm nhất toàn cluster. Khi một follower nhanh chết, người chậm trước đó có thể trở thành **nút quyết định tail latency**.

### 10.5. Coordinator tập trung làm giảm message nhưng tăng bottleneck

Trong một mô hình **star/leader broadcast**:

~~~text
Follower 1 ← Leader → Follower 2
                 ↓
             Follower 3
~~~

Leader gửi khoảng \(N-1\) messages cho một vòng broadcast tới N nút, theo mô hình không tính ACK và retry. Nhưng leader có thể phải xử lý **tất cả requests, log replication và routing**, tạo **hot spot CPU/băng thông**.

Trong mô hình **all-to-all** mỗi nút gửi tới mọi nút khác, số message hướng đi cho một vòng đầy đủ:

\[
M=N(N-1)=O(N^2).
\]

Đây là **mô hình đếm message**, không phải mọi consensus protocol đều dùng all-to-all hoặc mọi message đều có cùng kích thước. Nhiều hệ dùng cây truyền, gossip, batching hoặc hierarchical dissemination để đổi **message count, critical path và độ phức tạp**.

### 10.6. Fan-out và latency của nút chậm

Nếu một request phải gọi **mười dịch vụ và chờ tất cả**, sự kiện có một service chậm có thể làm cả request chậm. Với biến ngẫu nhiên \(T_1,\ldots,T_{10}\):

\[
T_{\mathrm{fanout}}\gtrsim\max(T_1,\ldots,T_{10})
\]

chưa tính các bước trước/sau fan-out. Nếu mỗi dịch vụ độc lập có xác suất **đáp ứng dưới deadline** \(p=0{,}99\), thì xác suất cả 10 đáp ứng dưới deadline theo mô hình độc lập:

\[
p^{10}=0{,}99^{10}\approx0{,}9044.
\]

Kết quả **~90,44%** là ví dụ cho thấy fan-out nhân hiệu ứng tail, không phải dự báo ngoài đời: latency và lỗi có thể **tương quan**, và request có thể có fallback/quorum thay vì chờ tất cả.

### 10.7. Quorum đợi k nhanh nhất có ưu và nhược

Nếu cần 3 trong 5 ACK, trong điều kiện không có yêu cầu đặc thù về replica placement, leader có thể phản hồi sau khi **ba votes hợp lệ đầu tiên** đã được xác nhận. Điều này giảm tác động của hai nút chậm.

Nhưng phải xem:

- Các ACK có đến từ replicas với **data durability contract** phù hợp không?
- Ba node có nằm cùng failure domain không?
- Chỉ nhận nhanh từ nhóm gần có dẫn tới RPO xấu khi mất region không?
- Có đủ **membership/fencing** để đảm bảo term hiện tại?

Sự nhanh của quorum không đồng nghĩa **đa dạng failure domain** nếu placement yếu.

### 10.8. Batching và group commit

Nếu mỗi write phải flush log riêng, overhead có thể cao. **Batching/group commit** có thể gom nhiều entries vào một đợt ghi/replication:

~~~text
Requests A, B, C, D đến trong cửa sổ ngắn.
       ↓
Batch / append log
       ↓
Một đợt network flush / disk sync theo protocol
       ↓
Trả kết quả cho những request đã đủ điều kiện commit
~~~

Batching có thể tăng throughput và giảm overhead bình quân, nhưng thêm **batch wait time**, tăng kích thước rollback/redo hoặc làm tail latency khác đi. Không tối ưu batch vô hạn hoặc trả ACK trước khi nhóm thật sự được commit theo contract.

### 10.9. Chi phí băng thông của replication

Giả sử leader phải sao chép mỗi write payload \(S\) bytes tới \(r\) followers, với tốc độ \(w\) writes/s. Bỏ qua headers, compression và compaction, lượng byte replica đi ra tối thiểu theo **mô hình full-copy broadcast đơn giản**:

\[
B_{\mathrm{out}}\approx w\cdot r\cdot S.
\]

Ví dụ \(w=1000\) writes/s, \(r=2\), \(S=4096\) bytes:

\[
B_{\mathrm{out}}\approx1000\times2\times4096
=8\,192\,000\ \mathrm{bytes/s}.
\]

Tức khoảng **8,192 MB/s** theo đơn vị thập phân trước overhead. Nhưng log records, indexes, WAL, compression và network ACKs có thể làm **traffic thực khác nhiều**.

### 10.10. Chi phí lưu trữ và recovery

Replication factor \(f\) cho full copies có thể khiến nhu cầu raw storage khoảng \(f\) lần dữ liệu gốc trước metadata/log/index/backup, trong mô hình đơn giản. Thêm replica cũng cần:

- **Catch-up** dữ liệu khi node mới vào cluster.
- Snapshot transfer và replay log.
- Kiểm tra checksum/corruption.
- Rebalance shards.
- Quản lý compaction, checkpoints, disk pressure.

Một replica mới **không lập tức trở thành replica đủ an toàn để tính vào quorum** nếu nó chưa được đồng bộ/được cấu hình theo protocol.

### 10.11. Coordination và hotspot

Một counter duy nhất mà mọi request phải tăng theo thứ tự mạnh có thể trở thành **single-key hot spot** dù chạy trên 100 nodes. Replication tăng khả năng phục hồi đọc và giữ state nhưng không xóa **yêu cầu tuần tự hóa cập nhật cùng một invariant**.

Có thể dùng **sharded counters/CRDT counters** khi nghiệp vụ cho phép merge và stale reads; không dùng chúng vô điều kiện cho quy tắc “không bao giờ bán vượt số ghế”.

### 10.12. Phối hợp giảm bằng cách thay đổi bài toán

Một số dữ liệu có thể không cần global order:

- Metrics có thể gom theo nút rồi hợp nhất theo cửa sổ.
- Logs có thể nhận thêm với ID và xử lý bất đồng bộ.
- Cache catalog có thể đọc stale trong giới hạn.
- Analytics có thể dùng snapshot/version.

Một số dữ liệu cần global invariant:

- Một inventory unit không bị bán hai lần.
- Một payment ID không bị charge nhiều lần.
- Một leader không được ghi vào storage sau khi mất quyền.

**Cách tối ưu phối hợp lớn nhất đôi khi là giảm phạm vi invariant cần phối hợp**, không phải làm consensus chờ ngắn hơn bằng một cờ timeout.

### 10.13. Cross-region traffic là chi phí tài chính và vận hành

Replication giữa vùng không chỉ tốn RTT và băng thông, mà còn có thể có chi phí **egress, hạ tầng, encryption, compliance, vận hành và backup**. Một hệ chọn “mọi write phải đạt quorum ở ba region” cần chứng minh yêu cầu ấy xứng đáng với **latency/availability/chi phí** thay vì áp dụng đồng loạt.

### 10.14. Critical path cần đo, không chỉ đo CPU

Nếu write mất 300 ms:

~~~text
20 ms app processing
15 ms local WAL append
210 ms waiting quorum
30 ms apply/commit work
25 ms client/network overhead
~~~

Đây là **phân rã giả định**, không phải số đo của một DB thật. Nếu bottleneck là `waiting quorum`, tăng tốc thuật toán parse JSON từ 20 ms xuống 10 ms **chỉ giảm tối đa khoảng 10 ms**, không loại bỏ đường mạng 210 ms. Cần tracing phân pha và so với correctness requirement.

## 11. Thiết kế chịu lỗi ở tầng dịch vụ

### 11.1. Timeout phải nằm trong một deadline toàn cục

Một request qua nhiều dịch vụ:

~~~text
Client → Gateway → Order service → Inventory service → Database
~~~

Giả sử client chỉ cho 1 giây nhưng mỗi dịch vụ tự đặt timeout 5 giây. Nếu Inventory treo, Gateway và Order service có thể tiếp tục làm việc **sau khi client đã bỏ cuộc**, chiếm threads/connections và tạo tải vô ích.

Nên phân biệt:

- **Connect timeout:** chờ thiết lập kết nối.
- **Read/write timeout:** chờ tiến triển I/O.
- **Per-attempt timeout:** giới hạn một lần thử.
- **Overall deadline:** thời điểm cuối cùng mà toàn operation còn ý nghĩa.

Một dịch vụ downstream nên nhận **thời gian còn lại**, không tự cấp thêm thời gian vô hạn. Dùng đồng hồ **monotonic** để tính các khoảng thời gian.

### 11.2. Timeout không đồng nghĩa cancellation đã thành công

Khi client hết deadline:

~~~text
Client: timeout → không đợi nữa.
Server: có thể vẫn xử lý, ghi DB và commit.
~~~

Một request có thể bị cancel ở giao thức/app layer nhưng đã đi qua **điểm không thể đảo**. Vì vậy thao tác có tác dụng phụ cần **request ID, idempotency và cách tra trạng thái**, không chỉ tăng timeout.

### 11.3. Retry đúng loại lỗi

Retry có thể giúp khi:

- Một nút tạm không khả dụng.
- Route vừa failover.
- Network bị mất gói/chậm ngắn hạn.
- Một transaction bị abort vì conflict và contract cho phép chạy lại.

Nhưng retry **không chữa** input sai schema, không đủ số dư, không có quyền, invariant nghiệp vụ không được thỏa hoặc dịch vụ đang quá tải nếu mọi request đều retry lập tức. Phải phân loại **transient vs permanent vs unknown outcome**, giữ ngân sách thời gian và số attempts.

### 11.4. Retry amplification

Giả sử ba tầng A→B→C, mỗi tầng cho phép **tối đa 3 attempts** đối với tầng phía sau. Một client request có thể gây nhiều attempts tới C theo worst-case đơn giản:

\[
3\times3=9
\]

với hai chặng retry; nếu tính thêm một tầng gọi phía trên cũng retry 3 lần:

\[
3^3=27.
\]

Số attempts tăng **theo tích số retry ở các tầng**. Khi C đang quá tải, retry storm có thể làm nó **khó hồi phục hơn**. Nên đặt **retry owner rõ ràng ở một hoặc ít tầng**, giới hạn attempts và tránh mỗi tầng retry độc lập vô điều kiện.

### 11.5. Exponential backoff với jitter

Một ý tưởng:

\[
d_k=\min(d_{\max},d_0 2^k),
\]

với \(d_0\) là base delay, \(k\) là lần retry, \(d_{\max}\) là trần. Thêm **jitter** để các client không cùng thức dậy:

\[
\mathrm{wait}_k\sim U(0,d_k).
\]

Ví dụ \(d_0=100\) ms, \(d_{\max}=1{,}6\) s: các trần chờ lần lượt 100, 200, 400, 800, 1600 ms. Đây là **một công thức backoff minh họa**, không phải thông số phù hợp cho mọi service. Phải tôn trọng **overall deadline** và có thể dùng `Retry-After` hoặc hint của server nếu protocol cung cấp.

### 11.6. Circuit breaker

Một **circuit breaker** có thể tạm ngừng gọi một dependency đang thất bại để tránh chiếm thêm tài nguyên:

~~~mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: Lỗi vượt ngưỡng trong cửa sổ
    OPEN --> HALF_OPEN: Hết thời gian chờ
    HALF_OPEN --> CLOSED: Probe thành công theo policy
    HALF_OPEN --> OPEN: Probe thất bại
~~~

Tên state:

- **CLOSED:** cho phép requests đi qua.
- **OPEN:** từ chối/fallback nhanh, tránh đẩy tải xuống dependency.
- **HALF_OPEN:** cho một số probes được kiểm soát để đánh giá phục hồi.

Circuit breaker cải thiện **fault containment** trong điều kiện phù hợp; nó có thể **giảm availability biểu kiến** của các request có thể thành công nếu ngưỡng/probe sai. Cần đo/điều chỉnh, không coi đây là máy tự sửa lỗi.

### 11.7. Bulkhead isolation

Nếu mọi request cùng dùng một thread pool 100 threads và một dependency chậm chiếm cả 100, các endpoint **không phụ thuộc dependency ấy** cũng có thể không còn worker.

**Bulkhead** chia tài nguyên:

~~~text
API process:
  Pool payment: 20 slots
  Pool catalog: 40 slots
  Pool reporting: 10 slots
~~~

Một nhóm bị bão hòa thì các nhóm khác **còn ngân sách**. Đánh đổi: pool nhỏ cố định có thể làm một dịch vụ còn tài nguyên nhàn rỗi nhưng pool bị đầy; có thể dùng weighted limits/dynamic quotas theo nhu cầu.

### 11.8. Backpressure

Nếu producer tạo 20.000 messages/s nhưng consumer chỉ xử lý 5.000 messages/s, queue tăng trung bình:

\[
\Delta q=20\,000-5\,000=15\,000
\quad\text{messages/s}.
\]

Sau 60 giây theo mô hình tốc độ cố định:

\[
\Delta Q=15\,000\times60=900\,000\text{ messages}.
\]

Nếu mỗi message có 1 KB payload, riêng payload đã khoảng **900 MB** theo KB thập phân, chưa tính object/log/index overhead. Thêm replica vào producer có thể còn làm queue **tăng nhanh hơn**.

Cần **bounded queues, admission control, rate limiting, backpressure propagation hoặc durable buffering** có quota. Không để process chết OOM rồi xem autoscaling là giải pháp.

### 11.9. Load shedding

Khi hệ thống không thể phục vụ tất cả requests trong SLO, có thể **từ chối sớm một số request** với lỗi/thông báo retry phù hợp thay vì để mọi request chờ quá lâu rồi timeout.

Ví dụ:

- Giữ ưu tiên cho thao tác xác nhận thanh toán hơn query analytics.
- Trả `429` hoặc `503` đúng ngữ nghĩa giao thức cho tải vượt ngưỡng.
- Tắt chức năng gợi ý không thiết yếu.
- Dùng cache stale trong **mức độ cho phép**.

Load shedding không đồng nghĩa **âm thầm bỏ một giao dịch đã xác nhận**. Quy tắc cần công bố rõ thao tác nào bị từ chối trước khi commit.

### 11.10. Fallback có điều kiện

Nếu dịch vụ gợi ý sản phẩm lỗi, ứng dụng có thể hiển thị danh sách mặc định. Nhưng nếu hệ thống thanh toán không xác nhận được số dư, không được tự “fallback” thành **chấp nhận giao dịch bất chấp invariant**.

Fallback đúng cần xác định:

- Dữ liệu cũ chấp nhận được trong bao lâu?
- Có tính nhạy cảm/tiền tệ không?
- Có thể trả kết quả degraded kèm nhãn rõ không?
- Có cơ chế reconcile sau khi dịch vụ phục hồi không?

### 11.11. Hedged requests

Một kỹ thuật giảm tail latency là **gửi request thứ hai** tới replica khác nếu lần đầu chậm quá ngưỡng, lấy kết quả phù hợp theo contract rồi hủy/không dùng kết quả còn lại.

Nó có thể hữu ích cho **read-only/idempotent operations** trên các replicas có consistency phù hợp, nhưng:

- Tăng traffic và có thể làm quá tải tệ hơn.
- Cần kiểm soát tổng số hedges.
- Không tự dùng cho **payment/write có side effects**.
- Không chọn response “nhanh nhất” nếu replica nhanh trả **dữ liệu cũ trái consistency requirement**.

### 11.12. Health checks và readiness

**Liveness check** hỏi process còn đủ khỏe để tiếp tục chạy hoặc cần restart. **Readiness check** hỏi instance có nên **nhận lưu lượng mới** hay chưa. Hai câu hỏi khác nhau:

~~~text
Nút vẫn sống nhưng đã mất DB/quorum:
  liveness: có thể TRUE
  readiness cho write: FALSE
~~~

Restart một process có thể không giúp nếu nguyên nhân là **network partition toàn cluster**, thậm chí làm tăng election churn. Health checks cần theo **năng lực của loại request**; có thể tách readiness cho đọc và ghi trong hệ cho phép.

### 11.13. Degraded mode phải có giới hạn

Một dịch vụ dùng cache khi DB mất có thể:

- Cho phép đọc catalog với nhãn “cập nhật cách đây 2 phút”.
- Từ chối thay đổi giá/tồn kho.
- Chấp nhận một thao tác queue offline với **ID durable và trạng thái pending**, nếu protocol cho phép.

Đừng dùng chung status `success` cho “đã ghi bền” và “sẽ cố gắng ghi sau”: **điều kiện thành công phải phân biệt**.

### 11.14. Graceful shutdown và rolling restart

Khi thay một node:

1. Chuyển **readiness** sang không nhận việc mới.
2. Đợi/drain những request đang xử lý trong deadline.
3. Nếu là consensus member, chuyển vai trò/leadership hoặc làm **membership change** đúng protocol.
4. Đóng connections, flush/checkpoint theo contract.
5. Đợi node thay thế bắt kịp dữ liệu trước khi coi là voting replica đủ điều kiện.

Một rolling restart vô tình **hạ quá nhiều voters cùng lúc** có thể mất quorum; do đó triển khai an toàn cần ràng buộc **max unavailable và thứ tự thay thế**.

### 11.15. Autoscaling stateless khác autoscaling stateful

Thêm 10 stateless app instances có thể tăng khả năng nhận request nếu DB còn dư công suất. Nhưng thêm 10 replicas vào một consensus group có thể:

- Tăng message/replication fan-out.
- Làm reconfiguration phức tạp.
- Cần snapshot catch-up và băng thông.
- Không tăng throughput ghi trên một key hot.

Thường phân biệt **replication group size** (đảm bảo safety/liveness) với **số shards/partitions hoặc stateless workers** (scale capacity). Tăng một đại lượng không tự giải quyết vấn đề của đại lượng kia.

## 12. Failover, recovery, RPO/RTO và trạng thái bền

### 12.1. Failover và recovery không đồng nghĩa

**Failover:** chuyển lưu lượng hoặc quyền điều khiển từ thành phần lỗi sang một thành phần khác.

**Recovery:** phục hồi trạng thái/dữ liệu/khả năng phục vụ từ log, replica, snapshot hoặc backup sau sự cố.

Một hệ có thể failover rất nhanh nhưng **mất vài updates cuối** nếu replica đang chậm; hoặc giữ dữ liệu an toàn nhưng phải mất nhiều phút recovery trước khi phục vụ.

### 12.2. Thời gian phục hồi có nhiều thành phần

Mô hình:

\[
T_{\mathrm{restore}}
\approx T_{\mathrm{detect}}
+T_{\mathrm{elect}}
+T_{\mathrm{recover\ data}}
+T_{\mathrm{reroute}}
+T_{\mathrm{warmup}}.
\]

Các bước có thể chồng lấp nên đây là cách phân tích, không phải đẳng thức chính xác trong mọi hệ. Ví dụ:

~~~text
Phát hiện lỗi: 2 s
Election/fencing: 3 s
Log recovery: 5 s
Client reroute: 2 s
Warm caches: 8 s
~~~

Một số request có thể phục vụ trước khi cache warmup xong, nhưng P99 latency có thể tệ hơn. Do đó **“node đã Ready”** và **“đã đạt SLO hoàn toàn”** cũng có thể khác thời điểm.

### 12.3. RPO

**Recovery Point Objective (RPO)** là mục tiêu về **điểm dữ liệu tối đa có thể mất** khi phục hồi từ một sự cố theo phạm vi xác định.

Ví dụ RPO 5 phút nghĩa tổ chức có thể chấp nhận khôi phục về một điểm cũ tối đa 5 phút trong fault model đã đặt. RPO 0 cho một loại sự cố cần bảo đảm **các commit được xác nhận đều còn trên đường phục hồi được phép**; nói “sync replication” chưa đủ nếu cả các bản sao đồng thời mất.

### 12.4. RTO

**Recovery Time Objective (RTO)** là mục tiêu về thời gian để **khôi phục khả năng cung cấp dịch vụ** sau sự cố. Một hệ có RPO 0 vẫn có thể có RTO dài nếu phải rebuild dữ liệu hàng terabyte hoặc chờ sửa storage.

Ngược lại, failover vài giây có thể có RTO thấp nhưng RPO xấu nếu replica được promote **chưa nhận các commits cuối**.

### 12.5. Asynchronous failover và commit bị mất

~~~text
T0: Primary A commit order 123, trả success.
T1: Replica B chưa nhận entry 123.
T2: A hỏng không thể phục hồi.
T3: B được promote.
T4: Client tra order 123 ở B → không tồn tại.
~~~

Đây là một **kịch bản có thể** của kiến trúc async replication + failover policy cho phép promote replica chậm. Muốn tránh trong một fault model cụ thể cần **protocol commit/quorum, policy promote, synchronous replication hoặc cơ chế đối chiếu** thích hợp.

### 12.6. Backup khác replica

Replication sao chép state để phục vụ/failover. Backup giữ các **điểm phục hồi** để xử lý lỗi như:

- Xóa nhầm.
- Schema migration lỗi nhưng đã commit.
- Ransomware/logic corruption lan sang replicas.
- Mất tất cả replicas trong cùng failure domain.

Backup phải có **quy trình restore được kiểm chứng**, quyền truy cập, mã hóa và lưu ở failure domain phù hợp. Một replica online bị nhận lệnh xóa bảng **không phải backup lịch sử trước khi xóa**.

### 12.7. Log recovery và tính bền

Với một replicated log, node restart có thể phải:

1. Đọc **persistent term, vote và log** theo protocol.
2. Kiểm tra phần log đã commit.
3. Catch-up entries bị thiếu.
4. Apply theo thứ tự đúng vào state machine.
5. Chỉ phục vụ reads/writes khi đã đạt điều kiện an toàn của API.

Không tự phục vụ dữ liệu cũ chỉ vì port TCP đã mở. **Process sống** chưa đồng nghĩa **replica đủ mới và an toàn**.

### 12.8. Rebuilding một replica gây tải

Một node mới cần nhận 100 GB snapshot qua mạng 100 MB/s hữu hiệu sẽ mất cận lý tưởng:

\[
T\ge\frac{100\,000\ \mathrm{MB}}
{100\ \mathrm{MB/s}}=1000\ \mathrm{s}
\]

tức khoảng **16 phút 40 giây**, chưa tính snapshot creation, checksums, retry, log replay và tải production. Nếu phải rebuild nhiều nodes cùng lúc, data transfer có thể làm **mạng/storage chung nghẽn**, ảnh hưởng những nodes còn sống.

Giải pháp có thể gồm throttling, staged recovery, snapshot incremental và ưu tiên **giữ serving capacity**; phục hồi quá hung hăng có thể làm sự cố lan rộng.

### 12.9. Failback cũng có rủi ro

Khi primary A cũ hồi phục, không thể tự động trả quyền leader cho A chỉ vì nó là primary ban đầu. A có thể thiếu committed entries mới, giữ term cũ hoặc có dữ liệu diverged. Nó phải **rejoin/catch-up và qua membership/election protocol** trước khi nhận quyền phù hợp.

Đổi leader nhiều lần chỉ vì muốn “quay về máy chính” có thể tăng downtime và log churn.

### 12.10. Giới hạn của một single-region cluster

Ba replicas trong một region có thể chịu một số host/AZ failures, nhưng khi **region-wide outage**, cả data path và control plane có thể không hoạt động. Nếu yêu cầu disaster recovery qua vùng, cần thiết kế:

- Multi-region data placement.
- Failover routing/DNS/global traffic management.
- Bảo đảm dữ liệu commit nào được giữ qua region loss.
- Khả năng xác thực, secrets, certificates và dependency service ở vùng thay thế.
- Restore/failback drills định kỳ.

Không có vùng dự phòng nào hữu ích nếu toàn bộ **credentials/configuration** chỉ nằm trong vùng đã mất.

### 12.11. Khả năng phục hồi cần diễn tập

Một runbook nên trả lời:

1. Xác định symptom và fault domain nào?
2. Bằng chứng nào cho phép **promote replica** an toàn?
3. Có cần **fence old leader** ở storage/API ngoài cluster?
4. RPO ước lượng và những client requests nào có unknown outcome?
5. Chuyển routing thế nào, có rollback/failback path không?
6. Xác minh **data invariants, replication lag và latency SLO** sau phục hồi?

Một hệ thống “có replica” nhưng chưa từng thử failover/restore có thể không đạt RTO trong sự cố thực.

## 13. Tính đúng xuyên các nút: retry, idempotency và commit không chắc chắn

### 13.1. Một request có thể đã thành công dù client nhìn thấy lỗi

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as App node A
    participant D as Quorum database
    C->>A: create_order(id=O-123)
    A->>D: Ghi order O-123 và COMMIT
    D-->>A: COMMIT thành công
    Note over A,C: Đường truyền bị ngắt trước response
    C--xA: Timeout / reset
~~~

Client không nhận được response, nhưng order **đã commit**. Nếu client tạo ID mới rồi gửi lại, hệ thống có thể tạo **hai đơn hàng**. Do đó **timeout là trạng thái kết quả không rõ ở phía client**, không tự là bằng chứng abort.

### 13.2. Client-visible outcome và durable outcome

Ba trạng thái cần phân biệt:

- **Completed:** có bằng chứng phù hợp rằng nghiệp vụ đã được commit.
- **Rejected/aborted:** có bằng chứng nghiệp vụ không được chấp nhận theo contract.
- **Unknown/pending:** chưa thể chứng minh completed hay rejected.

Khi kết quả unknown, API nên cho phép **tra trạng thái bằng ID ổn định** hoặc retry cùng ID qua một cơ chế idempotent đúng. Không nên tùy tiện trả “failed, hãy làm lại với ID mới”.

### 13.3. Idempotency key

Giả sử mỗi yêu cầu chuyển tiền có `transfer_id` duy nhất trong phạm vi người dùng/tenant. Database lưu trong **cùng transaction**:

~~~text
transfer_id = TX-001
source = A, target = B, amount = 300000
state = COMPLETED
result = ...
~~~

Khi nhận lại `TX-001`:

1. Xác minh **ID thuộc đúng identity/tenant**.
2. So **các tham số nghiệp vụ** với yêu cầu trước.
3. Nếu trùng, trả kết quả bền đã lưu, không thực hiện chuyển tiền thêm lần nữa.
4. Nếu ID trùng nhưng payload khác, báo **conflict**.
5. Nếu đang xử lý, trả/poll trạng thái theo protocol; không tự chạy hai lần song song.

Một số request có thể là naturally idempotent, nhưng các tác dụng phụ như **charge payment, gửi email, tăng counter** thường phải thiết kế deduplication rõ.

### 13.4. Unique key là điểm phối hợp

Mẫu `SELECT` xem có ID chưa rồi `INSERT` có race:

~~~text
Client A: SELECT id=TX-001 → không thấy.
Client B: SELECT id=TX-001 → không thấy.
A: INSERT TX-001.
B: INSERT TX-001.
~~~

Chỉ có câu `SELECT` không đảm bảo hai clients không cùng tạo record. Một **unique constraint/transaction serialization** trên ID giúp bảo vệ invariant. Nhưng phải lưu trạng thái **cùng tác dụng nghiệp vụ** trong một transaction để không có “ID đã ghi nhưng tiền chưa chuyển” do crash.

### 13.5. At-least-once, at-most-once và exactly-once

| Khái niệm | Trực giác | Rủi ro/thành phần bổ sung |
| --- | --- | --- |
| At-most-once | Mỗi request/event được xử lý tối đa một lần trong phạm vi protocol | Có thể **mất** nếu không retry |
| At-least-once | Retry cho tới khi có bằng chứng phù hợp trong các điều kiện tiến triển | Có thể **xử lý trùng**, cần idempotency |
| Exactly-once | Mỗi tác dụng được định nghĩa xảy ra đúng một lần trong phạm vi đã định | Cần giao thức và trạng thái phù hợp, không đến miễn phí từ TCP |

Những nhãn này chỉ có ý nghĩa khi gắn với **đối tượng quan sát**: delivery message, append log, update database hay side effect thanh toán. Một broker có cam kết “exactly-once processing” trong phạm vi của nó không tự bảo đảm **một HTTP API ngoài hệ thống chỉ bị gọi một lần**.

### 13.6. Transactional outbox

Bài toán:

~~~text
DB COMMIT order.
Process crash trước khi publish event.
~~~

Nếu DB và broker là hai hệ không có global transaction, gửi sau commit có thể mất event; gửi trước commit có thể phát event cho order chưa tồn tại.

**Transactional outbox** ghi **order + outbox record** trong cùng local transaction. Một worker riêng đọc outbox, publish event và đánh dấu theo protocol.

~~~mermaid
sequenceDiagram
    participant A as App
    participant D as DB
    participant O as Outbox dispatcher
    participant B as Broker
    A->>D: BEGIN; INSERT order + outbox; COMMIT
    D-->>A: Commit ACK
    O->>D: Đọc pending outbox
    O->>B: Publish(event_id)
    B-->>O: ACK
    O->>D: Mark published
~~~

Nếu dispatcher crash **sau broker ACK nhưng trước mark published**, event có thể được **publish lại**. Vì vậy consumer cần **idempotent processing** theo event ID, không coi outbox là bằng chứng tự động exactly-once end-to-end.

### 13.7. Ack message sau khi ghi bền

Với một broker giao nhận theo kiểu at-least-once:

~~~text
Consumer nhận event E.
BEGIN DB TRANSACTION.
Claim event_id=E bằng unique key.
Nếu chưa xử lý → cập nhật nghiệp vụ.
COMMIT.
ACK broker theo contract.
~~~

Nếu process chết sau COMMIT nhưng trước ACK, broker có thể giao lại E, và consumer nhận biết **ID đã được xử lý**. Nếu ACK **trước COMMIT**, crash sau ACK có thể làm **mất tác dụng nghiệp vụ** vì message không được giao lại.

Đây là sơ đồ mô hình; mỗi broker có quy tắc riêng về lease, visibility, replay và acknowledgment. Cần xác minh contract.

### 13.8. Distributed transaction và 2PC

Khi hai databases cần commit cùng nhau, có thể cân nhắc **two-phase commit (2PC)** nếu cả hai là resource managers hỗ trợ **prepare/commit prepared** và hệ thống có coordinator/recovery phù hợp.

~~~text
Prepare ở DB X và DB Y
  → tất cả vote YES?
  → ghi quyết định COMMIT bền
  → thông báo commit tới participants
~~~

Nhưng khi coordinator mất liên lạc sau prepare, participants có thể phải **chờ quyết định** và giữ locks. Đây là **blocking/in-doubt state**, là chi phí availability của một loại atomic commit protocol.

Đừng đánh đồng 2PC với consensus: consensus giúp thống nhất quyết định/log trong một fault model, còn 2PC là giao thức **atomic commit giữa resource managers**. Chúng có thể cùng tồn tại trong một DB phân tán.

### 13.9. Saga cho nhiều dịch vụ không hỗ trợ global transaction

Một workflow đặt chuyến đi:

~~~text
Reserve hotel → Reserve flight → Charge payment
                  |
                  +-- Thất bại → Cancel hotel reservation
~~~

Mỗi bước có thể là một **local transaction đã commit**. Bước hủy là **compensation**, không phải rollback nguyên tử của toàn hệ. Nó có thể thất bại, chậm, bị retry hoặc không xóa được mọi tác dụng đã xảy ra.

Saga cần **durable workflow state, idempotency, timeouts, lease và reconciliation**. Một “giữ chỗ” cần TTL nếu client có thể chết trước khi cancel.

### 13.10. An toàn nghiệp vụ có thể yêu cầu từ chối thao tác

Giả sử kho chỉ còn một ghế:

~~~text
Vùng A nhận lệnh mua ghế S.
Vùng B nhận lệnh mua ghế S.
Mạng giữa A và B partition.
~~~

Nếu hai vùng đều xác nhận bán thành công **không có ownership/quorum chung hoặc quota phân vùng**, có nguy cơ **double booking**. Một thiết kế giữ safety có thể:

- Chỉ cho một **home region/leader/quorum** xác nhận ghế cuối.
- Từ chối hoặc trả pending ở vùng thiếu quyền.
- Phân chia trước **inventory quotas/escrow tokens** với invariant không vượt tổng, rồi phối hợp khi hết quota.

Mô hình escrow/partition quotas có thể giảm coordination cho những thao tác nằm trong hạn mức đã phân bổ, nhưng phải có protocol chuyển quota và recovery không tạo thêm quota.

### 13.11. Reconciliation

Không phải mọi trạng thái phân tán đều có thể được giữ ngay lập tức như một DB transaction. Với hệ đồng bộ bất đồng bộ, cần **reconciliation**:

1. So sánh durable IDs/versions của các hệ.
2. Phát hiện missing/duplicate events hoặc job trạng thái mâu thuẫn.
3. Sửa bằng replay, retry, compensation hoặc manual review theo chính sách.
4. Lưu audit trail và ngăn công việc sửa bị chạy lặp gây side effects.

Reconciliation là một **cơ chế correctness hoạt động sau lỗi**, không phải bằng chứng một thiết kế thiếu tính đúng. Tuy nhiên không thể chỉ nói “sẽ reconcile sau” nếu invariant yêu cầu **không bao giờ** bị vi phạm trong lúc partition.

### 13.12. Data locality và phạm vi transaction

Một cách giảm coordination cost là đặt các dữ liệu **thường được cập nhật nguyên tử** vào cùng shard hoặc aggregate boundary:

~~~text
Order + OrderItems + Outbox event trong cùng local DB transaction.
~~~

Nếu một invariant trải qua 20 shards ở 5 regions, transaction có thể cần nhiều participants, round trips và locks hơn. Thiết kế **aggregate boundaries** đúng có thể giảm chiều rộng phối hợp mà vẫn giữ bất biến, nhưng đổi lại có thể tạo **hot shard** hoặc mất tính linh hoạt khi dữ liệu tăng.

### 13.13. Một bảng ranh giới cam kết

| Sự kiện quan sát được | Có thể kết luận | Không được tự kết luận |
| --- | --- | --- |
| TCP `sendall` thành công | Client đã đưa bytes tới transport theo API | DB đã commit |
| Quorum protocol báo commit | Đã đủ điều kiện commit của protocol cụ thể | Email đã gửi |
| Client nhận HTTP 200 | Server trả một response thành công theo contract | Mọi replica/cache đã mới |
| Broker ACK publish | Broker đã xác nhận theo delivery contract | Consumer đã commit nghiệp vụ |
| Consumer DB commit | Consumer đã ghi kết quả theo DB contract | Upstream chắc đã nhận ACK |
| Saga compensation trả success | Một hành động bù đã hoàn tất theo API | Mọi tác dụng lịch sử đã bị xóa |
| Replica được promote | Node đã nhận vai trò theo protocol | Chắc chắn RPO 0 trong mọi fault model |

### 13.14. Kết luận về retry

Khi mạng lỗi, “thử lại” có thể **làm tăng availability** nếu thao tác an toàn và tải cho phép. Nhưng thao tác có side effect cần stable request identity, durable results và một **định nghĩa rõ về unknown outcome**. Tăng số lần retry mà không có deduplication chỉ có thể làm hệ **sai nhanh hơn**.

## 14. Những tình huống thiết kế thực tế và lựa chọn đánh đổi

### 14.1. Case A — Website có ba app servers nhưng một DB

**Bối cảnh:** ba app instances chạy ở ba hosts khác nhau, một load balancer phân phối request, nhưng mọi thao tác đều gọi một database primary không có failover.

**Sự cố:** app host A chết. Load balancer bỏ A, B/C còn phục vụ: **availability có thể tốt** cho lớp app.

**Sự cố khác:** primary DB ngừng phản hồi. B/C còn sống nhưng thao tác cần DB thất bại; ba app replicas **không che được** single point of failure của storage.

**Bài học:** đánh giá **đường phụ thuộc end-to-end**. Một availability diagram phải chứa **DNS, load balancer, secret manager, DB, broker và network**, không chỉ số app pods.

### 14.2. Case B — Ba DB replicas, một nút chết

**Bối cảnh:** nhóm consensus A/B/C dùng majority 2-of-3 cho commit. A là leader, B/C là followers; log và persistent state tuân protocol.

**Sự cố:** C chết, A/B vẫn liên lạc. Một entry mới **có thể** đạt majority A+B nếu mọi điều kiện khác hợp lệ; hệ còn khả năng ghi.

**Nếu A cũng chết:** còn B đơn lẻ, **không có majority**. B không được tự nhận commit mới ở cùng protocol, dù dữ liệu cục bộ có vẻ đúng. Để mở lại khả năng ghi cần phục hồi voter, thay membership **bằng giao thức hợp lệ**, hoặc theo kế hoạch disaster recovery đã thiết kế.

**Bài học:** chịu được **một** crash ở 3 voters không đồng nghĩa chịu được **hai** crash.

### 14.3. Case C — Partition 2–1 và read từ phía thiểu số

**Bối cảnh:** A/B kết nối được nhau, C bị cách ly. Client ở gần C.

**Thao tác:** client muốn biết giá trị mới nhất của một order đã được cập nhật ở A/B.

**Khả năng:** C có thể trả bản local cũ nhanh; nhưng nếu API yêu cầu **linearizable read**, C phải xác minh điều kiện với leader/quorum hoặc **từ chối/timeout**. Nó không nên âm thầm dùng stale value rồi gắn nhãn “latest”.

**Bài học:** cách degrade hợp lý phụ thuộc **contract của operation**, không phải việc process C vẫn còn sống.

### 14.4. Case D — Network chỉ chậm, election churn

**Bối cảnh:** tại giờ cao điểm, một số nodes có GC pause 3 giây; election timeout cấu hình 500 ms.

**Hậu quả:** followers có thể nghi leader chết, nhiều elections xảy ra dù leader vẫn chạy. Mỗi election ngắt write path, tăng số requests retry, kích hoạt thêm GC/CPU và có thể tạo **feedback loop**.

**Khắc phục:** đo heartbeat/GC/disk latency; đặt timeout phù hợp, phân biệt load spike với crash, cân nhắc adaptive detector và giới hạn retry; không chỉ “restart mọi nút đang chậm”.

### 14.5. Case E — Leader cũ tiếp tục ghi shared storage

**Bối cảnh:** coordinator cấp lease cho worker A; A treo 40 giây. Lease được cấp lại cho B, nhưng A tỉnh dậy và vẫn có credential ghi shared storage.

**Rủi ro:** B ghi trạng thái mới, A tiếp tục ghi giá trị cũ, tạo **stale write** dù service điều phối đã elect B thành công.

**Khắc phục:** resource thực sự nhận write phải kiểm tra **fencing token monotonic** hoặc cơ chế quyền tương đương; thu hồi credential/lease phải có contract không để owner cũ tạo side effect trái quyền.

### 14.6. Case F — Multi-region catalog và thanh toán

**Bối cảnh:** công ty có catalog sản phẩm toàn cầu và hệ thống thanh toán.

**Catalog:** chấp nhận cache stale tối đa 2 phút. Có thể dùng replicas gần user và background replication với timestamp/age label; khi lỗi có thể phục vụ bản hợp lệ đã cache.

**Thanh toán:** client không được bị charge hai lần, giao dịch cần durable request ID và đối chiếu trạng thái với payment provider. Nếu region không thể xác minh quyền/quorum, **trả pending/unavailable** có thể tốt hơn trả success giả.

**Bài học:** một ứng dụng có thể dùng **hai chiến lược consistency/availability khác nhau** mà vẫn có kiến trúc nhất quán theo nghiệp vụ.

### 14.7. Case G — Hai region đều nhận ghi một ghế duy nhất

**Bối cảnh:** A và B nhận `buy(seat=S1)` gần như đồng thời; mạng WAN mất kết nối.

**Nếu cả hai commit độc lập** rồi chỉ dùng last-write-wins, người mua bị mất quyền sau khi đã nhận success. Điều đó có thể vi phạm **không bán quá một ghế** và hợp đồng với khách.

Lựa chọn:

- Một owner/home shard cho ghế, nơi ngoài owner không được xác nhận write.
- Quorum/consensus giữa các voters đủ điều kiện.
- Chia trước **phân vùng inventory khác nhau**, nếu mỗi ghế chỉ thuộc một owner được bảo vệ.
- Trả “reservation pending” thay vì “purchase completed” trong partition.

**Bài học:** cần xác định invariant **trước** khi chọn replication mode.

### 14.8. Case H — Replica mới gây bão mạng

**Bối cảnh:** mất một replica lưu 3 TB dữ liệu; hệ thống khởi tạo ngay ba node thay thế, tất cả tải snapshot từ leader.

**Rủi ro:** bandwidth/disk I/O của leader bị chiếm, client read/write latency tăng. Nếu health checks coi leader chậm là failure, quá trình recovery lại kích hoạt election.

**Hướng xử lý:** giới hạn số recovery song song, snapshot sources, rate limiting, ưu tiên serving capacity, quan sát lag và chỉ thêm voting member **sau khi catch-up** theo protocol.

### 14.9. Case I — Rolling deploy làm mất quorum

**Bối cảnh:** cụm 5 voters cần majority 3. Quy trình deployment tự động tắt 3 pods cùng lúc.

**Hậu quả:** còn 2/5, không thể commit theo majority protocol. Một thay đổi phần mềm bình thường trở thành **availability incident**.

**Khắc phục:** giới hạn số voters unavailable, drain/leadership transfer, từng node bắt kịp log và đạt readiness trước khi thay node tiếp theo; hiểu membership reconfiguration trước khi đổi số voters.

### 14.10. Case J — Broker ngừng, database vẫn khỏe

**Bối cảnh:** API cần lưu đơn hàng rồi publish event. Broker hỏng trong 20 phút.

**Nếu publish nằm trên critical path và đợi vô hạn**, user requests có thể hết timeout dù DB hoạt động.

**Nếu dùng outbox:** API có thể commit order và outbox, trả một **trạng thái thành công được định nghĩa là “đã ghi nhận”**, còn event chờ publish. Nhưng outbox backlog tăng, cần quota, retry và SLO downstream; **không được tuyên bố email/fulfillment đã hoàn tất**.

**Bài học:** di chuyển dependency khỏi critical path có thể cải thiện availability/latency nhưng chuyển một phần công việc sang **eventual completion**, cần trạng thái đúng.

### 14.11. Case K — Asynchronous failover làm mất một write đã xác nhận

**Bối cảnh:** primary A trả `success` sau local commit; replica B chậm 5 giây; A mất storage vĩnh viễn trong cửa sổ ấy; B được promote.

**Hậu quả có thể:** B thiếu write cuối mà client đã được thông báo thành công. Đây là một câu hỏi **RPO/failover policy**, không phải chỉ thay proxy route.

**Hướng xử lý:** xác định RPO thực sự, mức synchronous replication/quorum cho thao tác nhạy cảm, durable acknowledgments, và policy không promote bản sao quá cũ nếu vi phạm cam kết; phục hồi dữ liệu từ nguồn khác nếu có.

### 14.12. Case L — DNS chuyển endpoint nhưng clients giữ connection cũ

**Bối cảnh:** sau failover, record DNS/service discovery trỏ tới nút mới; một số clients vẫn giữ **connection pool** tới nút cũ hoặc cache DNS quá lâu.

**Triệu chứng:** phần người dùng được phục vụ, phần tiếp tục timeout.

**Khắc phục:** client có reconnect policy, connection lifetime và discovery refresh phù hợp; proxy/gateway xử lý draining; không coi DNS update là **một cơ chế cắt mọi TCP connections đang tồn tại**.

### 14.13. Case M — Cache stale vượt giới hạn

**Bối cảnh:** cache giá có TTL 1 phút; backend mất quorum 10 phút. Ứng dụng cho phép stale-while-revalidate nhưng không giới hạn tuổi dữ liệu.

**Rủi ro:** khách thấy giá từ 10 phút trước và checkout dựa trên giá không còn hiệu lực.

**Lựa chọn:** có **maximum staleness budget**; với catalog có thể tiếp tục hiển thị giá tham khảo, nhưng checkout phải kiểm tra invariant giá/tồn kho tại nguồn có quyền trước khi xác nhận. Khi không thể kiểm tra, hiển thị **pending/unavailable**.

### 14.14. Case N — Incident chung của control plane

**Bối cảnh:** nhiều replica data plane khỏe, nhưng một control plane/DNS/secret provider chung mất kết nối.

**Hậu quả:** việc tạo connection mới, cấp certificate hoặc chuyển route có thể thất bại dù replicas còn RAM/CPU. Các kết nối cũ có thể tiếp tục làm việc một thời gian, gây triệu chứng **lúc được lúc không**.

**Bài học:** đánh giá độ bền của **control plane và data plane riêng**, gồm khả năng duy trì những hoạt động đã thiết lập khi control plane lỗi.

### 14.15. Case O — Thiết kế availability theo business journey

**Bối cảnh:** một thao tác mua hàng cần login, inventory, payment và email confirmation.

**Phân tích:**

- Nếu login mất, người dùng có session hiện hữu có thể còn mua theo contract, nhưng session mới có thể không vào.
- Nếu inventory mất, có thể giữ giỏ hàng nhưng **không xác nhận bán**.
- Nếu payment chưa rõ kết quả, trả **processing/unknown** kèm request ID.
- Nếu email mất, đơn hàng có thể đã commit; hệ gửi lại thông báo qua outbox sau.

**Bài học:** SLI/SLO nên đo **từng bước và user journey**, không chỉ health của microservices; một dịch vụ phụ trợ hỏng không nhất thiết phải kéo cả workflow xuống nếu ranh giới thành công được định nghĩa đúng.

### 14.16. Chốt cách chọn kiến trúc cho từng case

| Bài toán | Cần bảo vệ | Có thể đánh đổi |
| --- | --- | --- |
| Thống kê lượt xem | Hội tụ số đếm xấp xỉ theo kỳ | Độ mới tức thì, thứ tự tuyệt đối |
| Danh mục sản phẩm | Độ mới trong giới hạn | Phục vụ cache stale có nhãn |
| Tồn kho ghế cuối | Không bán trùng, không âm | Từ chối write khi thiếu quyền/quorum |
| Payment | Không charge trùng, durable outcome | Tăng latency, trạng thái pending khi thiếu bằng chứng |
| Search indexing | Eventual update, retry bền | Index lag được công bố |
| Audit log quan trọng | Không mất record đã xác nhận theo fault model | Phải chờ quorum hoặc durable storage |
| Live chat | Thứ tự/ack theo conversation contract | Có thể cho offline queue ở một số mode |
| Video streaming | Chất lượng cảm nhận và continuity | Bỏ frame cũ, giảm bitrate |

Kỹ thuật được chọn **phụ thuộc loại yêu cầu**, không chỉ số node hay sở thích công nghệ. “Mọi thao tác phải mạnh nhất” có thể không đạt latency/availability, còn “mọi thao tác eventually consistent” có thể phá invariant không thể phục hồi.

## 15. Thực hành mô phỏng bằng Python: tính quorum và fencing

### 15.1. Tại sao mô phỏng trước khi viết một cluster?

Để học điều kiện majority và xác suất, không cần tạo nhiều TCP processes hay cài đặt Raft từ đầu. Có thể **mô hình hóa bằng toán và cấu trúc dữ liệu thuần**, kiểm tra những tính chất đơn giản mà không nhầm đó là một distributed database thật.

Những ví dụ dưới đây chỉ minh họa:

- Phép tính majority.
- Điều kiện tập quorum giao nhau.
- Xác suất ít nhất k nút sống **trong mô hình độc lập**.
- Fencing token trong **một object đơn luồng**.
- Một idempotency key trong **mô hình tuần tự**.

Chúng **không chạy network, không triển khai consensus, không cung cấp transaction bền hoặc kiểm chứng đúng khi nhiều process concurrent**. Người học có thể chép sang một file thử nghiệm riêng trong môi trường của mình nếu muốn, nhưng nhiệm vụ biên soạn bài không tạo hay chạy file ấy.

### 15.2. Tính majority và số lỗi crash được chịu

~~~python
def majority(voters: int) -> int:
    if type(voters) is not int or voters <= 0:
        raise ValueError("voters phải là số nguyên dương")
    return voters // 2 + 1


def tolerated_crashes(voters: int) -> int:
    return voters - majority(voters)


assert majority(1) == 1
assert majority(2) == 2
assert majority(3) == 2
assert majority(4) == 3
assert majority(5) == 3
assert tolerated_crashes(3) == 1
assert tolerated_crashes(5) == 2
~~~

`tolerated_crashes(N)` chỉ trả **ngưỡng theo số voter còn lại** của mô hình majority. Nó không xác minh:

- Các nút còn lại **có đường mạng tới nhau**.
- Log đã ghi **bền** đúng contract.
- Client có thể kết nối vào **đúng nhóm**.
- Election/commit có hoàn tất trong **deadline**.
- Thành viên là replicas đã đồng bộ và có quyền vote.

### 15.3. Kiểm tra giao nhau bằng tập hợp

~~~python
from itertools import combinations


def all_quorums_intersect(n: int, quorum_size: int) -> bool:
    if n <= 0 or not 1 <= quorum_size <= n:
        raise ValueError("Kích thước không hợp lệ")

    members = tuple(range(n))
    quorums = [
        set(c) for c in combinations(members, quorum_size)
    ]

    return all(
        left.intersection(right)
        for left in quorums
        for right in quorums
    )


assert all_quorums_intersect(3, 2)
assert not all_quorums_intersect(4, 2)
assert all_quorums_intersect(5, 3)
~~~

Với N nhỏ, code liệt kê **tất cả tập con** để chứng minh bằng thực nghiệm. Độ phức tạp tăng rất nhanh khi N lớn:

\[
\text{số quorums có kích thước }q=\binom{N}{q}.
\]

Hai vòng kiểm tra toàn bộ cặp có số lần lên tới bậc:

\[
O\!\left(\binom{N}{q}^2\cdot q\right)
\]

trong mô hình tính chi phí giao tập bằng \(O(q)\) gần đúng. Với N lớn, dùng **chứng minh tập hợp \(2q>N\)** thay vì enumerate. Đây là liên hệ giữa **tư duy chứng minh tính đúng và phân tích độ phức tạp thuật toán**.

### 15.4. Mô hình availability độc lập

~~~python
from math import comb


def at_least_k_alive(n: int, k: int, p_alive: float) -> float:
    if type(n) is not int or type(k) is not int:
        raise TypeError("n, k phải là số nguyên")
    if not (n > 0 and 0 <= k <= n and 0 <= p_alive <= 1):
        raise ValueError("Tham số nằm ngoài miền hợp lệ")

    return sum(
        comb(n, alive)
        * p_alive ** alive
        * (1 - p_alive) ** (n - alive)
        for alive in range(k, n + 1)
    )


assert abs(at_least_k_alive(2, 1, 0.99) - 0.9999) < 1e-12
assert abs(at_least_k_alive(3, 2, 0.99) - 0.999702) < 1e-12
~~~

Đây là **phép tính binomial** cho xác suất đủ nút sống **độc lập và có cùng \(p\)**. Nó **không phải availability của ứng dụng** nếu còn phụ thuộc load balancer, leader election, quorum connectivity, disk, control plane hoặc các lỗi tương quan.

### 15.5. Mô phỏng một failure domain chung

Giả sử có ba replicas độc lập **chỉ khi nguồn điện chung hoạt động**. Nguồn điện hoạt động với xác suất \(p_{\mathrm{power}}\), còn availability có đủ replicas theo điều kiện nguồn điện khỏe là \(A_{\mathrm{replicas}\mid\mathrm{power}}\).

Theo luật xác suất có điều kiện trong mô hình đơn giản:

\[
A_{\mathrm{total}}
=p_{\mathrm{power}}\cdot A_{\mathrm{replicas}\mid\mathrm{power}}.
\]

Nếu nguồn điện có availability 99%, còn nhóm 3-of-2 khi nguồn khỏe đạt 99,9702%:

\[
A_{\mathrm{total}}
=0{,}99\times0{,}999702
\approx0{,}989705
=98{,}9705\%.
\]

Mặc dù đã có ba replicas, availability toàn dịch vụ theo mô hình **thấp hơn 99%** do phụ thuộc chung. Ví dụ này giả định nguồn điện hỏng làm tất cả replicas không sẵn sàng; chưa tính các cơ chế backup power.

### 15.6. Fencing token trong một object đơn luồng

~~~python
from dataclasses import dataclass


@dataclass
class ToyFencedRegister:
    max_seen_token: int = -1
    value: str = ""

    def write(self, token: int, value: str) -> bool:
        if type(token) is not int or token < 0:
            raise ValueError("Token không hợp lệ")
        if token < self.max_seen_token:
            return False  # Lệnh từ owner cũ.

        self.max_seen_token = token
        self.value = value
        return True


reg = ToyFencedRegister()
assert reg.write(41, "state-from-A")
assert reg.write(42, "state-from-B")
assert not reg.write(41, "stale-from-A")
assert reg.value == "state-from-B"
~~~

Mẫu này minh họa **nguyên tắc so token tại nơi chịu tác dụng ghi**. Nhưng nó **chưa phải hàng rào phân tán**:

- Token 41/42 được gán **từ ngoài**, chưa có cơ chế cấp token bền, duy nhất.
- Object là **bộ nhớ của một process**, không persist qua crash.
- Phép compare–write không được bảo vệ khi nhiều threads/processes đồng thời.
- Không xác thực owner hay chống client giả mạo token.
- Với **hai writes cùng token**, code cho phép cả hai; trong thực tế phải xác định quyền owner và serializability của thao tác.

Một hệ thật phải có **fencing authority + enforcement atomic/durable ở resource**. Đây là ranh giới giữa **mô phỏng một bất biến cục bộ** và hệ phân tán chịu lỗi.

### 15.7. Idempotency trong mô hình tuần tự

~~~python
class ToyRequestStore:
    def __init__(self):
        # ID -> (payload, result)
        self.completed = {}
        self.counter = 0

    def apply_increment(self, request_id: str, amount: int) -> int:
        if not request_id or type(amount) is not int or amount <= 0:
            raise ValueError("Request không hợp lệ")

        if request_id in self.completed:
            old_amount, old_result = self.completed[request_id]
            if old_amount != amount:
                raise ValueError("ID cũ nhưng payload thay đổi")
            return old_result

        self.counter += amount
        result = self.counter
        self.completed[request_id] = (amount, result)
        return result


store = ToyRequestStore()
assert store.apply_increment("REQ-1", 5) == 5
assert store.apply_increment("REQ-1", 5) == 5
assert store.counter == 5
~~~

Vòng logic này **đúng trong mô hình tuần tự, không crash và một instance**: cùng request ID không tăng counter hai lần. Nhưng nếu hai process đồng thời kiểm tra dict riêng, cả hai vẫn có thể tăng; nếu process restart, dict mất. Trong hệ thật, **request ID + counter/result phải được bảo vệ bởi local transaction/unique key hoặc protocol storage bền**, đồng thời xác thực owner của ID.

### 15.8. Một thuật toán retry có deadline — pseudocode

~~~python
# PSEUDOCODE — các hàm backend_* chưa được định nghĩa.
request_id = stable_id_for_one_logical_operation()
deadline = monotonic_now() + total_budget
attempt = 0

while monotonic_now() < deadline:
    try:
        outcome = backend_submit_or_query(request_id)
        if outcome.is_committed:
            return outcome
        if outcome.is_rejected:
            raise BusinessError(outcome)
        # Pending/unknown: tiếp tục tra trạng thái sau khi chờ.
    except TransientNetworkError:
        # Không kết luận lần trước đã rollback.
        pass

    attempt += 1
    remaining = deadline - monotonic_now()
    if remaining <= 0:
        break
    sleep(min(remaining, randomized_backoff(attempt)))

raise UnknownOutcome(request_id)
~~~

Ví dụ nêu **cấu trúc điều khiển**, không phải mã Python chạy độc lập. Request ID được tạo **một lần trước vòng lặp**, không thay sau mỗi timeout. Hàm backend phải có một **cơ chế truy vấn/deduplication bền**; nếu không, code chỉ lặp gửi và không hề giải quyết unknown commit.

### 15.9. Thử lịch partition bằng bảng trạng thái

Một cách kiểm chứng safety ban đầu là viết lịch:

| Thời điểm | Nút A | Nút B | Nút C |
| --- | --- | --- | --- |
| T0 | Leader term 7 | Follower term 7 | Follower term 7 |
| T1 | Mất liên lạc B,C | Trao đổi với C | Trao đổi với B |
| T2 | Còn nghĩ leader | Bầu term 8 | Vote cho term 8 |
| T3 | Gửi write với term 7 | Leader term 8 | Follower term 8 |
| T4 | Không đạt quorum để commit | Đạt quorum B+C cho entry mới | ACK term 8 |

Hỏi: lệnh T3 của A có thể được coi là commit hợp lệ không? Trong một consensus protocol bảo vệ majority log và term đúng, **không**, vì A không thể đạt quorum theo term/commit rules. Nhưng nếu A có một **đường ghi khác tới external storage**, vẫn cần **fencing token** ở storage để từ chối lệnh cũ.

### 15.10. Simulations chứng minh điều gì và chưa chứng minh điều gì?

Mô phỏng thuần:

- Hữu ích để tìm **counterexamples** và kiểm tra bất biến tổ hợp.
- Dễ lặp lại với nhiều lịch được kiểm soát.
- Giúp tách **tính đúng logic** khỏi bugs networking.

Nhưng mô phỏng **không tự đủ** vì:

- Không bao trùm mọi interleaving nếu không có systematic model checking.
- Không kiểm chứng kernel/driver/disk/crash real-world.
- Không mô hình hóa mọi delay, packet loss và lỗi chung.
- Không kiểm tra tích hợp giữa API, DB, cache, broker và client.

Để đánh giá một hệ thật cần kết hợp **chứng minh/protocol spec, unit tests, integration tests, model checking khi thích hợp, fault injection an toàn và quan sát production**.

## 16. Quan sát, chẩn đoán và kiểm thử khi lỗi xảy ra

### 16.1. Một sự cố có thể có nhiều góc nhìn

Một sự cố có thể biểu hiện khác nhau ở từng phía:

~~~text
Client:      timeout khi ghi.
App node:    thấy DB commit success.
Replica B:   có log entry nhưng chưa apply.
Replica C:   mất kết nối leader.
Gateway:     đã ngừng route tới một node.
~~~

Nếu chỉ đọc log của một process, rất dễ kết luận sai. Một incident report tốt phân biệt **sự kiện đã đo được**, **suy luận**, **giả định** và **điều chưa xác minh**.

### 16.2. Những chỉ số nền tảng

| Nhóm | Chỉ số có ích | Câu hỏi trả lời |
| --- | --- | --- |
| Request success | Success/error rate theo operation | Ai không phục vụ được và vì sao? |
| Latency | P50/P95/P99 theo endpoint | Lỗi nằm ở tail hay trung bình? |
| Resource | CPU, memory, disk, network | Có node nào đang quá tải? |
| Replication | Lag theo time/log index/bytes | Replica có theo kịp leader không? |
| Consensus | Term, leader changes, election failures | Cluster có churn hoặc split suspicion? |
| Quorum | Số voters khả dụng/kết nối | Có nhóm nào đủ điều kiện commit không? |
| Storage | WAL fsync, disk latency, disk full | Commit bị chặn ở log/storage? |
| Coordination | Quorum ACK latency, RPC retries | Chờ ở pha nào? |
| Application | Queue depth, circuit breaker, rejected requests | Có retry storm hoặc overload? |
| Recovery | Time to detect/elect/catch-up/reroute | RTO có được đáp ứng? |
| Correctness | Conflict, duplicate IDs, invariants | Có vi phạm safety hoặc cần reconcile? |
| Disaster recovery | Backup freshness, restore tests | Có phục hồi đúng theo RPO không? |

Các chỉ số cần gắn **node ID, cluster ID, service version, zone/region, request ID và thời gian đo** theo bảo mật/logging policy. Chỉ số `replica_lag=0` có thể có cách tính khác nhau giữa DBMS, nên phải hiểu **đơn vị và reference position**.

### 16.3. Distributed tracing

Một request qua nhiều services có thể có **trace ID** và span:

~~~text
Trace order-123
  Gateway        0–450 ms
    Order API    20–430 ms
      DB write   30–300 ms
        Quorum wait 45–270 ms
      Outbox    310–420 ms
~~~

Đây là **mẫu minh họa**, không phải trace thực. Nếu đồng hồ giữa nodes lệch, cần cẩn thận khi so timestamp tuyệt đối; tracing infrastructure có thể dựng causal relationships nhưng không biến wall clocks thành hoàn toàn đồng bộ.

Với unknown outcome, trace ID giúp truy vết đường đi, nhưng **trạng thái bền của business request ID** mới là nguồn kiểm chứng đã commit theo contract.

### 16.4. Quan hệ nhân quả quan trọng hơn timestamp

Các mốc:

~~~text
Node A log: 10:00:00.100 — wrote entry 15
Node B log: 10:00:00.090 — acked entry 15
~~~

Không kết luận B “ACK trước A ghi” chỉ vì B có timestamp nhỏ hơn; **wall clocks có thể lệch**. Dùng **term, log index, sequence numbers, trace links, Lamport/happens-before** để suy thứ tự logic trong phạm vi phù hợp.

Trong mô hình *happened-before*: thứ tự trong cùng process, sự kiện gửi trước sự kiện nhận message, và tính bắc cầu xác định quan hệ nhân quả. Nếu không có đường nhân quả, các sự kiện có thể concurrent; **clock value lớn hơn không tự chứng minh nhân quả ngược**.

### 16.5. Cách viết một báo cáo incident

~~~text
Quan sát: clients tại region B gặp write timeout từ 12:00:03.
Quan sát: voters A/C tiếp tục commit trong term 22.
Quan sát: voter B không liên lạc được A/C.
Quan sát: B báo local process healthy.
Giả thuyết: network partition giữa B và nhóm majority.
Chưa xác minh: gateway tại B có retry sang A/C đúng không.
Rủi ro: clients đã timeout có unknown commit outcome.
Hành động: kiểm tra request IDs trước khi retry writes.
~~~

Cách ghi này tránh **đồng nhất “process healthy” với “write service available”** và không gán nguyên nhân chắc chắn khi chưa có network evidence.

### 16.6. Fault injection an toàn

Một chiến lược kiểm thử:

1. Chọn invariant cần bảo vệ.
2. Mô tả topology, số voters, leader, write path và fault model.
3. Tiêm lỗi **có giới hạn** trong staging/lab: kill một node, tăng latency, mất gói, tách kết nối, disk đầy, pause process.
4. Ghi toàn bộ request IDs và outcomes.
5. Kiểm tra **data invariants, recovery time, quorum progression và duplicate side effects**.
6. Khôi phục environment và kiểm chứng node catch-up.

Không chạy **network partition, disk fault, process kill hoặc power cut** trên production chỉ để học nếu không có quyền/quy trình an toàn rõ ràng. Không cần mạng thật để thực hành những bài toán tổ hợp/quorum ở mục 15.

### 16.7. Ma trận fault–behavior

| Lỗi giả lập | Điều muốn kiểm tra | Không được chấp nhận |
| --- | --- | --- |
| Leader crash | Majority còn lại elect/catch-up và phục vụ theo RTO | Mất committed entries trái contract |
| Một follower crash | Leader vẫn commit với quorum còn lại | Commit dựa trên votes không hợp lệ |
| Minority partition | Nhóm thiểu số không ghi trái consensus | Hai history commit mâu thuẫn |
| Majority partition | Có thể mất liveness nhưng giữ safety | Phản hồi success dù chưa đủ commit |
| Leader GC pause | Fencing/term chặn stale writes | Leader cũ overwrite external storage |
| Replica restart | Durable term/log và catch-up đúng | Vote sai sau khi quên persistent state |
| Message duplicate | Retry/deduplication an toàn | Nhân đôi payment/order |
| Outbox dispatcher crash | Event không mất và duplicate được xử lý | State DB committed nhưng event không còn trace |
| Broker down | Backpressure và backlog có hạn | OOM hoặc dữ liệu tự mất |
| Disk full | Từ chối commit nếu không bền | Báo success trước dữ liệu bền trái hợp đồng |
| Slow replica | Quorum latency trong SLO hoặc degrade rõ | Busy-spin/retry storm vô hạn |
| Region loss | Failover/restore theo RPO/RTO | Claim RPO 0 nếu promote bản quá cũ |
| Schema rollout | Compatibility giữa version cũ và mới | Nút cũ hiểu sai log/message mới |

### 16.8. Phân biệt safety tests và liveness tests

**Safety test:** có bao giờ hai transactions được công nhận cùng chiếm một ghế? Có bao giờ hai leaders cùng commit hai histories trái nhau? Có bao giờ committed entry bị mất sau failover theo contract?

**Liveness/performance test:** khi mất một node, hệ thống phục hồi trong bao lâu? Có bao nhiêu requests timeout? Quorum latency P99 là bao nhiêu?

Một hệ có thể **PASS safety nhưng FAIL liveness** khi partition kéo dài. Ngược lại, một hệ trả success liên tục nhưng **double booking** có thể đạt availability SLI thô cao mà **FAIL correctness**.

### 16.9. Không thể kiểm thử mọi interleaving bằng vài lần chạy

Với N nodes, nhiều message, crash/restart, timers và concurrency, số lịch khả dĩ tăng cực nhanh. Chạy integration test 100 lần trên mạng localhost thuận lợi **không chứng minh** không còn bug timing.

Kết hợp:

- **Unit/property-based tests** cho logic ID, version và quorum.
- **Deterministic simulation** có scheduler kiểm soát message.
- **Model checking** cho một mô hình nhỏ nhưng bao quát trạng thái, nếu phù hợp.
- **Fault injection** về network/disk/process.
- **Production observability** và post-incident review.

### 16.10. Model checking có giới hạn

Một mô hình TLA+/PlusCal, Alloy hoặc công cụ tương tự có thể mô tả trạng thái nút, messages delayed/dropped, actions election/append/commit và invariants safety như **không có hai committed values mâu thuẫn**.

Nhưng một model checker chỉ kiểm chứng **mô hình được viết**, không kiểm chứng toàn bộ production code nếu hai thứ sai khác. Một invariant bị **quên viết** vẫn có thể bị vi phạm ngoài đời mà mô hình báo PASS.

### 16.11. Đo latency đúng ranh giới

Nếu client `submit(order)` rồi nhận `accepted` trong 50 ms nhưng fulfillment hoàn thành 10 phút sau, phải có **hai SLI khác nhau**:

- **Admission latency:** thời gian trả `accepted` sau khi ghi durable intent.
- **Completion latency:** thời gian từ submit tới nghiệp vụ hoàn tất.

Không lấy P99 của admission để quảng cáo **fulfillment latency**. Đây là ranh giới quan trọng trong hệ dùng outbox/queue/saga.

### 16.12. Alerting theo triệu chứng và nguyên nhân

Alert “leader changed 4 times” có thể là dấu hiệu rủi ro, nhưng chưa chắc người dùng đang lỗi. Alert nên liên kết:

- **User-facing SLO burn rate**.
- Quorum loss/lag/election churn.
- DB/storage errors.
- Unknown outcome backlog.
- Outbox/queue backlog và retry rates.

Kết hợp giúp tránh hai cực: quá nhiều alert do sự kiện kỹ thuật vô hại, hoặc chỉ phát hiện khi đã mất **giao dịch nghiệp vụ**.

### 16.13. Sau sự cố không chỉ kiểm tra “service đã lên”

Một checklist phục hồi:

1. Có leader/quorum đúng và đủ **persistent state** không?
2. Replicas catch-up tới mốc commit cần thiết chưa?
3. Có requests **unknown** cần reconcile không?
4. Có duplicate events/payments/orders không?
5. Hệ thống có đang retry vượt budget hoặc giữ queue quá lớn không?
6. P99, throughput và error rate đã trở về SLO chưa?
7. Backups/DR path còn sử dụng được không?
8. Có thể giải thích **root cause, blast radius và cơ chế ngăn tái diễn** không?

Một cluster xanh trên dashboard không tự chứng minh các trạng thái nghiệp vụ **đã được phục hồi đúng**.

## 17. Ngộ nhận thường gặp và cách kiểm tra lập luận

### 17.1. Bảng đối chiếu những ngộ nhận nguy hiểm

| Ngộ nhận | Cách hiểu chính xác hơn |
| --- | --- |
| “Có ba server thì chịu được ba server hỏng.” | Majority 2-of-3 chịu được **một** voter crash trong điều kiện đủ kết nối. |
| “Thêm node luôn tăng availability.” | Có thể tăng dependency/quorum size và chi phí; cần biết k-of-n, failover, common-mode failure. |
| “Ba replicas trên một host vẫn chịu mất host.” | Host là failure domain chung; cùng lúc có thể mất cả ba. |
| “Load balancer chạy nghĩa cả dịch vụ available.” | DB, broker, DNS, auth hoặc đường client vẫn có thể lỗi. |
| “Một process khỏe là một voter có thể commit.” | Voter cần quyền, log state và quorum connectivity đúng. |
| “Heartbeat timeout chứng minh nút chết.” | Nút có thể chậm, bị pause hoặc partition; timeout chỉ tạo suspicion. |
| “Leader cũ chắc ngừng ghi sau khi election mới.” | Cần term và **fencing tại tài nguyên được ghi**. |
| “Lease hết hạn là owner cũ không còn chạy.” | Owner cũ có thể tỉnh dậy sau pause; cần fencing/ownership validation. |
| “Timestamp lớn nhất luôn thuộc leader mới.” | Clock skew làm wall-clock timestamps không đáng tin để so quyền. |
| “R+W>N nghĩa mọi read luôn linearizable.” | Quorum intersection chưa đủ; cần protocol version/commit/read validation. |
| “Majority có nghĩa chờ tất cả replicas.” | Majority chỉ cần nhiều hơn một nửa votes hợp lệ. |
| “Quorum hoạt động vì đủ process còn sống.” | Các process còn phải liên lạc được theo protocol. |
| “Thêm replica thứ tư vào nhóm ba luôn chịu thêm một crash.” | Majority 3-of-4 vẫn chịu tối đa một crash theo mô hình majority. |
| “Async replication không mất dữ liệu vì có bản sao.” | Commit có thể chưa tới replica khi primary bị mất. |
| “Replica còn sống chắc chứa mọi commit đã xác nhận.” | Còn phụ thuộc replication/ack/failover contract và log freshness. |
| “Synchronous replication luôn đảm bảo không mất dữ liệu trong mọi thảm họa.” | Phải nêu ack level, fault model, số failure domains và storage. |
| “Replica là bản backup đầy đủ.” | Xóa nhầm và corruption có thể được nhân bản; backup cần history/restore. |
| “Network partition có thể bị tắt bằng cấu hình CAP.” | Partition là lỗi môi trường có thể xảy ra; cần quy tắc xử lý. |
| “CAP nghĩa chọn hai trong ba mọi lúc.” | Giới hạn phát biểu cho hành vi dưới partition và mô hình consistency/availability cụ thể. |
| “C của CAP là ACID consistency.” | CAP C thường được gắn với linearizability trong mô hình dữ liệu; ACID C nói về invariants. |
| “CP nghĩa hệ luôn không available.” | Có thể đạt SLO cao ngoài partition; khi thiếu quorum mới hạn chế thao tác. |
| “AP nghĩa mọi kết quả đều đúng theo nghiệp vụ.” | Dữ liệu có thể stale/conflicted; cần resolution và invariant design. |
| “Eventual consistency nghĩa luôn cập nhật trong 100 ms.” | Không có bound nếu protocol chưa công bố mức thời gian. |
| “Strong consistency luôn cần một global transaction cho mọi thứ.” | Phạm vi có thể là một key/shard; các operations khác có contract riêng. |
| “Snapshot isolation là serializable.” | Có thể xảy ra write skew khi ghi hàng khác nhau. |
| “Consensus và 2PC là cùng thuật toán.” | Hai bài toán khác nhau; có thể kết hợp, có failure modes khác nhau. |
| “Raft chỉ là leader có nhiều vote nhất.” | Cần persistent term/log, rules election, replication và commit để giữ safety. |
| “Consensus đảm bảo tiến triển dưới mọi network partition.” | Liveness cần giả định connectivity/time progression; safety có thể được giữ bằng cách ngừng commit. |
| “FLP chứng minh consensus ngoài đời không thể làm.” | FLP chỉ giới hạn termination trong mô hình bất đồng bộ và giả định cụ thể. |
| “TCP send success nghĩa giao dịch đã commit.” | Transport success khác application/DB outcome. |
| “Timeout nghĩa request chắc chưa được xử lý.” | Request có thể đã commit nhưng response mất. |
| “Retry bằng request ID mới luôn sửa được timeout.” | Có thể tạo side effects trùng; cần stable ID/idempotency. |
| “Outbox bảo đảm broker publish đúng một lần.” | Có thể publish lại sau crash; consumer cần deduplication. |
| “Broker ACK nghĩa downstream DB đã commit.” | Cần hiểu ack ở tầng nào; chưa tự chứng minh business outcome. |
| “Circuit breaker tăng availability trong mọi trường hợp.” | Có thể từ chối request khả dĩ thành công nếu ngưỡng/probe sai. |
| “Retry càng nhiều càng tốt.” | Retry amplification có thể đẩy hệ quá tải sâu hơn. |
| “Queue vô hạn bảo vệ khỏi nghẽn.” | Backlog tăng có thể làm OOM; cần bounded queues/backpressure. |
| “Health check xanh nghĩa không có lỗi.” | Cần phân biệt liveness, readiness, per-operation availability và correctness. |
| “Rolling deploy stateless giống rolling deploy voters.” | Voters cần giữ quorum, membership và log catch-up đúng. |
| “RPO 0 nghĩa RTO 0.” | Dữ liệu không mất vẫn có thể cần nhiều thời gian để phục vụ lại. |
| “Bản ghi có timestamp mới hơn chắc xảy ra sau.” | Clock skew và concurrent events khiến không thể suy quan hệ nhân quả. |
| “P99 của từng service bằng P99 cả workflow.” | Fan-out, queueing và phụ thuộc làm tail latency tích lũy/thay đổi. |
| “Benchmark nhanh hơn chắc hệ tốt hơn.” | Cần cùng isolation/durability, workload, correctness và failure model. |

### 17.2. Kiểm tra một lời quảng cáo “zero downtime”

Khi một kiến trúc được mô tả là **zero downtime**, hãy hỏi:

1. **Phạm vi:** chỉ một node crash, một zone hỏng hay toàn region?
2. **Loại request:** read-only, write, transaction multi-key, payment?
3. **Độ trễ:** trong failover có request nào timeout/latency vượt SLO không?
4. **Dữ liệu:** committed records có thể mất không? Replica lag bao nhiêu?
5. **Client path:** DNS/cache/connection pools có chuyển endpoint kịp không?
6. **Safety:** leader cũ có bị fence, request trùng có idempotency không?
7. **Bằng chứng:** đã từng thực hiện chaos/failover test theo đúng topology đó chưa?

“Không có downtime quan sát được trong một lần test” **không chứng minh** zero downtime trong mọi failure executions.

### 17.3. Khi một bài toán đòi cả consistency và availability

Thay vì kết luận “bất khả thi nên không làm được”, hãy chia nhỏ:

**Phần có thể phục vụ stale:** danh mục sản phẩm, ảnh, nội dung tham khảo, metrics.

**Phần phải giữ strong invariant:** cấp phát mã duy nhất, bán ghế cuối, charge idempotent, đổi quyền leader.

**Phần có thể báo pending:** xử lý vận chuyển, gửi email, tạo báo cáo, indexing.

Sau đó thiết kế **đường commit rõ, version/ID bền, state machine và policy khi thiếu quorum**. Nhiều hệ thống thực vẫn đạt user experience tốt vì **mỗi thao tác được gán đúng ranh giới consistency**.

### 17.4. Một sơ đồ quyết định dựa trên invariant

~~~mermaid
flowchart TD
    A["Operation mới"] --> B{"Có invariant toàn cục không được vi phạm?"}
    B -->|"Không"| C["Xét replica local/cache/async + convergence"]
    B -->|"Có"| D{"Có thể phân bổ quyền/quota trước không?"}
    D -->|"Có"| E["Escrow/partition ownership với giới hạn"]
    D -->|"Không"| F["Quorum/leader/transaction cần phối hợp"]
    C --> G["Định nghĩa staleness, retry, SLO"]
    E --> G
    F --> G
    G --> H["Chọn fault model và kiểm thử"]
~~~

Sơ đồ là **khung tư duy**, không phải thuật toán chọn DB tự động. Có thể cần security, compliance, privacy, storage compatibility và cost constraints ngoài những nhánh này.

### 17.5. Năm câu hỏi kỹ thuật khi đọc một tài liệu database

1. Khi server trả `COMMIT succeeded`, **ACK đã được lưu bền ở đâu**?
2. Nếu leader chết ở thời điểm t, **replica nào được phép trở thành leader mới** và vì sao?
3. Nếu client đọc từ follower, **bằng chứng gì cho biết dữ liệu đủ mới**?
4. Nếu không có quorum, **write/read sẽ bị từ chối, chờ hay phục vụ stale**?
5. Nếu commit response mất, **client xác minh kết quả bằng ID nào**?

Không trả lời được các câu này thì “ACID, sync, quorum, HA” chỉ mới là **những từ khóa**, chưa phải một hợp đồng có thể kiểm thử.

### 17.6. Một checklist thiết kế tối thiểu

Trước khi đưa một tính năng quan trọng lên nhiều nút:

- Có **business invariant** bằng lời/công thức và test không?
- Có sơ đồ **data/control path**, failure domains và single points of failure?
- Có **SLI/SLO, RPO/RTO** gắn với workload và fault model?
- Có **replication, quorum, membership, leader fencing** đúng phạm vi?
- Có **timeouts, retry budget, backoff, idempotency**?
- Có **backpressure, bounded queues và load shedding**?
- Có **durability/backup/restore drills**?
- Có **tracing, logs, metrics về quorum/lag/commit**?
- Có **test partition, crash-recovery, rolling update, stale read và unknown outcome**?

Nếu thiếu một phần, không nhất thiết phải cài công nghệ phức tạp ngay; hãy ưu tiên **xác định ranh giới thiếu và rủi ro cụ thể** trước khi chọn giải pháp.

## 18. Bài tập có hướng dẫn và đáp án

### Bài 1 — Availability khác reliability

**Đề:** Một dịch vụ chạy được 59 phút, sau đó restart 1 phút, lặp lại trong nhiều giờ. Theo mô hình time-based đơn giản, availability là bao nhiêu? Điều đó có chứng minh một workflow cần chạy liên tục hai giờ chắc thành công không?

**Đáp án:** availability:

\[
A=\frac{59}{59+1}
=\frac{59}{60}
\approx98{,}33\%.
\]

Không. Nếu workflow cần chạy **liên tục 120 phút** mà mỗi 60 phút lại restart, nó có thể **không bao giờ hoàn thành** dù availability gần 98,33%. Cần phân biệt **điểm thời gian phục vụ được** và **reliability của một hành trình dài**.

### Bài 2 — Downtime budget 99,9%

**Đề:** Với cửa sổ đúng 30 ngày và time-based SLO 99,9%, số phút không khả dụng tối đa tương đương là bao nhiêu?

**Giải:**

\[
D=30\times24\times60\times(1-0{,}999)
=43{,}2\ \mathrm{phút}.
\]

Đây là phép chuyển cho **tháng giả định 30 ngày**. Nếu SLO dựa trên requests, phải đếm requests đúng chuẩn thay vì diễn dịch trực tiếp sang số phút.

### Bài 3 — Request-based error budget

**Đề:** Hệ có 5.000.000 requests hợp lệ, SLO success 99,95%. Ngân sách request không đạt chuẩn là bao nhiêu?

**Giải:**

\[
E=5\,000\,000\times(1-0{,}9995)
=2500\text{ requests}.
\]

Nếu 3.000 requests không đạt chuẩn, SLO bị vi phạm trong cửa sổ này theo định nghĩa đã chọn.

### Bài 4 — Hai server độc lập

**Đề:** Hai servers độc lập, xác suất mỗi server không sẵn sàng tại một thời điểm là 2%. Chỉ cần một server phục vụ. Tính xác suất cả hai đều hỏng và availability của tầng này trong mô hình.

**Giải:**

\[
P(\text{cả hai hỏng})=0{,}02^2=0{,}0004,
\]

\[
A=1-0{,}0004=0{,}9996=99{,}96\%.
\]

Kết quả chỉ có giá trị nếu **độc lập thật**, load balancer/routing không hỏng và failover không có vấn đề. Nếu hai servers cùng dùng một nguồn điện, không thể áp dụng trực tiếp xác suất độc lập ấy.

### Bài 5 — Ba voters cần bao nhiêu majority?

**Đề:** Cluster có \(N=3\) voting replicas. Một node chết, có thể còn majority không? Hai nodes chết thì sao?

**Đáp án:** \(q=\lfloor3/2\rfloor+1=2\). Mất một node còn **2/3**, có thể đạt quorum nếu liên lạc/đúng trạng thái. Mất hai còn **1/3**, không đạt majority, nên không thể commit theo thuật toán yêu cầu majority ấy.

### Bài 6 — Tại sao thêm voter thứ tư không tăng số lỗi chịu được?

**Đề:** So sánh majority và số crash có thể chịu của \(N=3\) và \(N=4\).

**Giải:**

- \(N=3,\ q=2,\ f=1\).
- \(N=4,\ q=3,\ f=1\).

Trong mô hình majority crash tolerance, cả hai chịu tối đa **một voter crash**. Thêm voter thứ tư không tự cải thiện ngưỡng; nó còn có thể làm reconfiguration/replication tốn thêm chi phí.

### Bài 7 — Hai majority có giao nhau không?

**Đề:** Với \(N=5\), hai tập có ba nodes mỗi tập. Chứng minh chúng không thể tách rời hoàn toàn.

**Giải:** nếu không giao, tổng phần tử phải \(\le5\), nhưng \(3+3=6>5\). Vậy:

\[
Q_1\cap Q_2\ne\varnothing.
\]

Giao nhau chỉ bảo đảm **có ít nhất một node chung**, chưa đủ để tuyên bố protocol giữ linearizable log khi node chung không lưu/vote/đọc version theo quy tắc.

### Bài 8 — Read/write quorum

**Đề:** \(N=5,\ R=2,\ W=4\). Kiểm tra \(R+W>N\) và \(2W>N\). Các điều kiện ấy tự chứng minh linearizable reads không?

**Giải:** \(2+4=6>5\), \(2\times4=8>5\). Các tập đọc/ghi và hai tập ghi có **giao theo mô hình tập thành viên cố định**. Nhưng **không** tự chứng minh linearizability: cần xử lý **version, commit visibility, reads, concurrent writes, membership changes và ACK durability** đúng.

### Bài 9 — Quorum mất do mạng dù process còn sống

**Đề:** Ba nodes A/B/C đều còn CPU và RAM khỏe, nhưng mọi liên kết giữa chúng đều bị cắt. Một quorum 2-of-3 có tồn tại như một tập nodes về mặt toán học không? Có đủ để chạy consensus không?

**Đáp án:** các tập **{A,B}, {A,C}, {B,C}** vẫn tồn tại về tập hợp, nhưng không nhóm nào có thể **trao đổi votes/log/ACK** để thực hiện protocol. Do đó **không có working quorum connectivity**. Đếm process live không đủ.

### Bài 10 — CAP và split partition

**Đề:** Hai replicas A/B bị partition. A trả write \(x=1\) thành công; B không nhận thông tin ấy nhưng phải trả read nhanh. Nếu read xảy ra sau khi write hoàn tất, B có chắc trả đúng theo linearizability không?

**Đáp án:** **không**. Nếu không có thêm cơ chế bảo đảm/quyền/đường giao tiếp hợp lệ, B không biết write x=1. Muốn giữ linearizable read, B có thể **từ chối/chờ hoặc chuyển tới nơi có quyền**; nếu trả local x=0 thì vi phạm yêu cầu giá trị mới theo lịch đã nêu.

### Bài 11 — CAP C có phải ACID C không?

**Đề:** Một sinh viên khẳng định “CAP C chính là constraint `balance >= 0` của ACID”. Sửa cách hiểu.

**Đáp án:** trong mô hình CAP thường dùng, **C** gắn với **linearizability/quan sát một bản ghi nhất quán qua nút**, còn **ACID C** gắn với **bất biến dữ liệu/constraints**. Chúng không đồng nhất. Một DB có thể enforce `balance>=0` trên primary và vẫn có replica stale; ngược lại, một register linearizable có thể lưu một giá trị nghiệp vụ sai nếu application viết sai.

### Bài 12 — Last-write-wins có phù hợp với thanh toán?

**Đề:** Region A và B mỗi bên trừ một khoản từ cùng số dư khi partition. Sau khi heal, system chọn record có wall-clock timestamp lớn nhất. Đó có bảo đảm bảo toàn mọi giao dịch không?

**Đáp án:** không. LWW có thể **loại bỏ một update hợp lệ**, và clock skew khiến timestamp không đáng tin để áp đặt real-time order. Thanh toán cần mô hình **idempotent ledger, giao dịch, ownership hoặc protocol giữ invariant**, không chỉ overwrite.

### Bài 13 — Leader cũ sau khi mất lease

**Đề:** A có token 10, bị pause. B được cấp token 11 và ghi storage. A tỉnh dậy với token 10. Nếu storage kiểm tra token tăng đơn điệu, lệnh A có được chấp nhận không?

**Đáp án:** phải **từ chối** lệnh A nếu 10 nhỏ hơn token lớn nhất đã áp dụng 11. Nhưng chỉ lưu token trên client không đủ; enforcement phải ở **resource nhận write**, và token phải được cấp từ cơ chế đáng tin.

### Bài 14 — Heartbeat false positive

**Đề:** Leader pause 4 giây, election timeout 1 giây. Followers có thể nghĩ leader đã chết. Điều đó chứng minh nó thật sự crash không?

**Đáp án:** không. Nó có thể bị GC pause, CPU starvation, disk stall hoặc mạng chậm. Failure detector chỉ tạo **suspicion**; safety cần term, quorum, fencing thay vì dựa một kết luận “đã chết” không thể chứng minh từ timeout.

### Bài 15 — FLP nói gì?

**Đề:** Một người nói “FLP chứng minh không thể triển khai consensus trên cloud”. Đúng không?

**Đáp án:** không. FLP giới hạn **termination deterministic trong mọi execution** ở mô hình asynchronous message-passing với khả năng crash theo các giả định của định lý. Protocol thực dùng **timeouts, randomization, eventual/partial synchrony** để đạt progress dưới điều kiện phù hợp, vẫn giữ safety.

### Bài 16 — Đếm số message all-to-all

**Đề:** Trong một lượt broadcast all-to-all đơn giản, N nodes, mỗi node gửi một thông điệp tới mọi node khác. Với N=8, có bao nhiêu thông điệp hướng đi?

**Giải:**

\[
M=N(N-1)=8\times7=56.
\]

Đây là phép đếm **56 thông điệp hướng đi**, không tính response/retry và không có nghĩa mọi consensus protocol dùng all-to-all. Với mô hình leader broadcast tới 7 followers, một lượt gửi từ leader chỉ khoảng 7 messages trước ACK.

### Bài 17 — Replication bandwidth

**Đề:** Leader có 2 follower, mỗi giây ghi 2.000 payloads, mỗi payload 2 KiB. Theo mô hình full payload copy, cần bao nhiêu bytes/s outbound replication chưa tính overhead?

**Giải:**

\[
B=2000\times2\times2048
=8\,192\,000\ \mathrm{bytes/s}.
\]

Khoảng **8,192 MB/s** theo đơn vị thập phân, chưa tính headers/log/ACK/compression. Trong thực tế traffic có thể cao hoặc thấp hơn theo cách encode/compress và protocol.

### Bài 18 — Quorum latency và follower chậm

**Đề:** Cluster có leader A và followers B/C. Cần 2-of-3 ACK, A đã có local vote. B phản hồi sau 25 ms, C sau 200 ms. Trong mô hình không có yêu cầu placement khác, A cần chờ C không?

**Đáp án:** **không nhất thiết**. A+B là majority hợp lệ theo mô hình; pha quorum có thể hoàn tất sau B trả ACK phù hợp, tức khoảng 25 ms cùng local processing. Nếu B chết, A phải chờ C; latency có thể tăng. Còn phải xét **ACK có thực sự durable và entry commit theo protocol không**.

### Bài 19 — Fan-out và xác suất đủ nhanh

**Đề:** Một request phải đợi cả 5 dependencies. Mỗi dependency độc lập có xác suất hoàn tất dưới deadline là 98%. Tính xác suất cả 5 đều đúng hạn.

**Giải:**

\[
P(\text{all fast})=0{,}98^5\approx0{,}90392
\approx90{,}39\%.
\]

Kết quả là mô hình **độc lập**, không đo lường thật. Nếu dependencies có common bottleneck hoặc load spikes tương quan, xác suất khác. Quorum/fallback có thể thay điều kiện “phải đợi tất cả”.

### Bài 20 — Chi phí RTT

**Đề:** Commit cần một lượt leader→follower→leader mà follower nằm ở region khác với RTT 90 ms. Có thể bảo đảm pha ấy hoàn tất trong 10 ms chỉ bằng tối ưu code của leader không?

**Đáp án:** không theo **giả định bắt buộc chờ round trip ấy**. RTT vật lý/queue/network đã vượt 10 ms; tối ưu CPU chỉ giảm phần local processing. Có thể đổi **replica placement, quorum topology hoặc contract** nếu nghiệp vụ cho phép, chứ không thể viết code để xóa ràng buộc đường truyền.

### Bài 21 — Retry amplification

**Đề:** Gateway, Service A và Service B mỗi tầng cho tối đa 3 attempts tới tầng dưới theo một cấu trúc ba lớp retry. Trong mô hình worst-case nhân attempts, có thể tạo bao nhiêu lần gọi tới dependency cuối?

**Giải:**

\[
3^3=27\text{ attempts}.
\]

Nếu dependency đang overload, 27 attempts trên một request có thể làm tình hình nặng hơn. Cần **retry budget, chọn owner retry rõ, backoff + jitter và overall deadline**.

### Bài 22 — Queue bị tích tụ

**Đề:** Producer tạo 12.000 messages/s, consumer chỉ xử lý 7.000 messages/s. Trong 3 phút, queue tăng bao nhiêu messages nếu tốc độ không đổi?

**Giải:**

\[
\Delta Q=(12\,000-7\,000)\times180
=900\,000\text{ messages}.
\]

Queue không giới hạn có thể dẫn tới OOM hoặc disk full. Cần **bounded queue/backpressure/load shedding/durable buffering** với policy rõ, không chỉ tăng số producer nodes.

### Bài 23 — RPO và RTO

**Đề:** Một hệ chấp nhận tối đa 2 phút dữ liệu có thể mất khi mất region và yêu cầu dịch vụ hoạt động lại trong 30 phút. Gọi tên hai mục tiêu.

**Đáp án:** **RPO = 2 phút** và **RTO = 30 phút** trong fault model “mất region” đã nêu. RPO về **điểm dữ liệu**, RTO về **thời gian phục vụ lại**. Kiểm thử failover/restore mới cho biết hệ có thực tế đạt hai mục tiêu không.

### Bài 24 — Async replica và unknown commit

**Đề:** Primary A đã trả `success` cho order 123, nhưng replica B chưa nhận entry; A mất toàn bộ storage rồi B được promote. Có thể xảy ra điều gì?

**Đáp án:** B có thể **thiếu order 123**, trái kỳ vọng của người dùng rằng `success` sẽ bền qua sự cố. Muốn loại rủi ro này theo fault model phải dùng **ack/durability/replication/failover policy mạnh hơn** và kiểm chứng RPO, không chỉ tạo một replica async.

### Bài 25 — Unknown outcome sau network timeout

**Đề:** Client gửi yêu cầu chuyển tiền `transfer_id=TX-9`, DB đã commit nhưng response mất. Client cần làm gì?

**Đáp án:** giữ **cùng transfer ID**, tra kết quả bền hoặc retry qua API idempotent kiểm tra ID/payload. Không tạo ID mới rồi chuyển thêm lần nữa. Nếu chưa biết kết quả, trả **pending/unknown** thay vì kết luận rollback.

### Bài 26 — Transactional outbox

**Đề:** App commit đơn hàng rồi process crash trước khi publish event. Thiết kế thay đổi đơn giản để lưu bền ý định publish, và nêu tại sao consumer vẫn cần chống trùng.

**Đáp án:** ghi **order và outbox record** trong cùng local transaction, dispatcher publish sau commit. Nếu dispatcher crash **sau publish nhưng trước mark published**, nó có thể publish lại. Consumer dùng **event ID + durable deduplication** và commit nghiệp vụ theo contract trước ACK.

### Bài 27 — Circuit breaker là thắng lợi về availability?

**Đề:** Dependency lỗi 50% requests, circuit breaker bật OPEN, gateway lập tức từ chối 100% những requests cần dependency đó. Có thể khẳng định availability của endpoint đã tăng không?

**Đáp án:** không theo metric success của endpoint ấy; có thể đã **giảm success rate** trong lúc OPEN. Nhưng nó có thể giảm queueing, bảo vệ các dịch vụ khác và cho dependency thời gian hồi phục. Cần phân biệt **fault containment** với **availability trực tiếp của từng operation** và điều chỉnh ngưỡng/probe.

### Bài 28 — Rolling deploy và majority

**Đề:** Cụm 5 voters, majority 3. Công cụ deployment cùng lúc dừng 3 voters, còn 2 voter khỏe. Có còn quorum không và cần sửa gì?

**Đáp án:** **không**, 2 nhỏ hơn majority 3. Cần hạn chế unavailable voters theo policy, drain/transfer leadership, mỗi node mới catch-up đủ điều kiện rồi mới thay voter kế tiếp; membership changes phải theo protocol.

### Bài 29 — Đọc replica và linearizability

**Đề:** Client đã nhận write(x=1) success, ngay sau đó đọc một replica trả x=0. Nếu API hứa linearizable read và không có write khác, kết quả có phù hợp không?

**Đáp án:** **không** nếu read bắt đầu sau write đã hoàn tất theo real-time order. Replica có thể stale. Muốn giữ contract, đọc phải đi qua **một đường có điều kiện read đủ mạnh**, ví dụ verify leadership/quorum/read-index/consistency token theo protocol.

### Bài 30 — Thiết kế một dịch vụ đặt vé chịu lỗi

**Đề:** Dịch vụ bán ghế duy nhất cần xử lý 10.000 requests/s, chạy ba availability zones và bảo đảm không bán hai lần. Người dùng ở zone bị partition vẫn có thể mở trang nhưng không được nhận success nếu không đủ quyền. Đề xuất kiến trúc và kiểm thử.

**Gợi ý lời giải:**

1. **Invariant:** mỗi ghế có tối đa một reservation/owner đã được commit; payment idempotent theo ID.
2. **Phân phối dữ liệu:** mỗi ghế được gán vào một shard/owner hoặc một consensus group có protocol giữ uniqueness.
3. **Voters:** đặt các replicas ở failure domains phù hợp, ví dụ 3 voters, majority 2; đánh giá AZ connectivity.
4. **Write path:** conditional update/unique constraint trong transaction hoặc replicated state machine đúng, không để hai zones tự xác nhận.
5. **Reads:** trang ghế có thể hiển thị trạng thái gần đúng nếu có nhãn, nhưng checkout phải dùng authoritative state.
6. **Partition:** nhóm thiếu quorum trả `unavailable` hoặc `pending`, không xác nhận bán ghế.
7. **Idempotency:** request ID bền, payload validation và tra status khi response mất.
8. **Payment:** payment intent/ID provider, saga/compensation nếu cần, không xem payment API là một phần DB transaction.
9. **Outbox:** ghi event đặt vé trong cùng transaction rồi dispatch, consumer dedupe.
10. **Backpressure:** admission control, bounded queues, retry budget và circuit breakers cho các dependencies.
11. **Recovery:** xác minh log commit/failover, fencing leader cũ, RPO/RTO, backup và rejoin node.
12. **Fault tests:** mất 1 AZ, partition 2–1, leader pause, duplicate messages, crash trước/sau commit và broker down; chứng minh invariant không bị phá.

Không có một con số **10.000 requests/s** nào tự cho biết cần bao nhiêu nodes: phải phân biệt **reads, writes, độ nóng từng ghế, network round trips, DB lock contention và workload peak**.

### 18.1. Câu hỏi tự kiểm tra nhanh

**1. Một node không trả heartbeat có chắc đã chết?**  
Không. Có thể bị GC pause, disk stall hoặc network partition.

**2. Majority 3-of-5 có chịu được ba crash không?**  
Không; chỉ tối đa hai theo ngưỡng số lượng và connectivity phù hợp.

**3. Quorum intersection có đồng nghĩa linearizable data?**  
Không; cần protocol log/version/commit/read đúng.

**4. CAP availability có cùng nghĩa uptime SLO 99,9% không?**  
Không; mô hình lý thuyết và metric vận hành khác nhau.

**5. Hai vùng cùng ghi khi partition có thể không mất thông tin?**  
Có thể nếu domain hỗ trợ merge/CRDT/quota phù hợp; không mặc nhiên với LWW.

**6. Synchronous replication có xóa mọi rủi ro mất dữ liệu?**  
Không; còn fault model, ACK durability, placement và backups.

**7. RPO và RTO có giống nhau không?**  
Không; một cái đo dữ liệu có thể mất, một cái đo thời gian phục hồi.

**8. Leader term lớn hơn có đủ chặn old leader ghi external storage?**  
Chưa đủ nếu storage không enforce token/quyền tương ứng.

**9. Retry sau timeout có chắc safe?**  
Không đối với side effects nếu không có stable ID và idempotency.

**10. Outbox bảo đảm consumer không nhận trùng không?**  
Không; consumer vẫn phải dedupe theo contract.

**11. Queue vô hạn có giải quyết overload không?**  
Không, nó chuyển tải thành backlog và nguy cơ cạn RAM/disk.

**12. Một service đang healthy có thể không ready cho write không?**  
Có, ví dụ mất quorum nhưng process còn sống.

**13. Thêm một follower ở region xa luôn làm commit nhanh hơn?**  
Không. Có thể tăng latency khi cần ACK từ vùng ấy và tăng băng thông/recovery cost.

**14. Một data replica còn sống có thể stale không?**  
Có; độ mới phụ thuộc replication/commit/read contract.

**15. Failover xong có thể có request unknown outcome không?**  
Có; client mất response ở ranh giới commit và phải tra trạng thái bằng ID.

**16. Safety đúng có đồng nghĩa hệ luôn tiến triển không?**  
Không; hệ có thể ngừng ghi khi không đủ quorum để giữ safety.

## 19. Tổng kết: khả dụng và tính đúng phải đi cùng ranh giới

### 19.1. Mười hai nguyên tắc quan trọng nhất

**Một — Hệ phân tán có partial failure.** Một nút có thể còn sống nhưng không liên lạc được với nút khác; timeout chỉ là **nghi ngờ**, không phải bằng chứng crash.

**Hai — Khả dụng phải đo theo thao tác và thời gian.** SLI/SLO cần định nghĩa success, latency threshold, scope và cửa sổ đo; một server “up” không chứng minh cả user journey thành công.

**Ba — Chịu lỗi cần nêu fault model.** Ba processes cùng host không chịu được host failure; ba replicas cùng bug không tránh được common-mode failure.

**Bốn — Replica và backup giải quyết các lớp lỗi khác nhau.** Replication hỗ trợ phục vụ/failover; backup có lịch sử/khả năng khôi phục giúp chống xóa nhầm, corruption lan rộng và mất storage theo fault model.

**Năm — CAP là giới hạn về thông tin khi partition.** Không thể đồng thời cho mọi phía trả kết quả ngay và bảo đảm chúng luôn thấy một giá trị mới nhất theo linearizability khi nhóm nút không thể trao đổi thông tin cần thiết.

**Sáu — Majority quorum là cấu trúc tập hợp.** Hai majorities giao nhau, nhưng **giao nhau không tự tạo ra một protocol dữ liệu đúng**; cần log/term/ACK/read/version semantics.

**Bảy — Consensus giữ một thứ tự quyết định trong phạm vi.** Nó không khiến leader cũ chắc đã ngừng mọi side effect; những tài nguyên ngoài phải có **fencing hoặc quyền sở hữu được enforce**.

**Tám — Safety và liveness là hai mục tiêu khác nhau.** Có thể từ chối ghi khi mất quorum để giữ invariant; khi phục hồi connectivity, hệ có thể tiến triển lại theo protocol.

**Chín — Phối hợp có chi phí thật.** Cross-region RTT, network bytes, WAL/fsync, leader bottleneck và quorum chờ node chậm đều ảnh hưởng latency/throughput/tail performance.

**Mười — Chịu lỗi ở tầng dịch vụ đòi giới hạn tải.** Timeouts, retry budget, backoff/jitter, circuit breakers, bounded queues và load shedding ngăn một fault nhỏ biến thành retry storm/OOM.

**Mười một — Kết quả commit có thể không rõ ở client.** TCP timeout không chứng minh rollback; thao tác có side effect phải có **stable ID, durable outcome và idempotency**.

**Mười hai — Kiểm thử lỗi phải kiểm chứng cả correctness lẫn khả năng phục vụ.** Sau failover cần kiểm tra committed entries, duplicate side effects, backlog và latency SLO — không chỉ “process đã lên”.

### 19.2. Bảng phân biệt năm ranh giới

| Ranh giới | Điều được bảo vệ theo thiết kế đúng | Điều không tự được bảo vệ |
| --- | --- | --- |
| Process | Bộ nhớ, handles, vòng đời local | Trạng thái của nodes khác |
| TCP connection | Byte stream có thứ tự trong phiên theo transport | Exactly-once nghiệp vụ qua reconnect |
| Local DB transaction | Atomicity/isolation/durability theo DB contract | Email, broker hoặc DB ngoài phạm vi |
| Consensus group | Log/quyết định thống nhất theo protocol và fault model | External side effects, backup, client availability |
| Application workflow | Invariant và tiến trình nghiệp vụ theo state machine | Không tự có nếu chỉ ghép nhiều HTTP requests |

Khi thiết kế một bước mới, hãy xác định **thao tác đó thuộc ranh giới nào**; nếu nó vượt ranh giới, cần một giao thức bổ sung.

### 19.3. Một khung lựa chọn thực dụng

| Yêu cầu | Một hướng có thể phù hợp | Giá phải xem |
| --- | --- | --- |
| Tăng tính sẵn sàng stateless API | Nhiều app instances, load balancing, readiness | DB/LB dependencies, failover, health checks |
| Chịu một replica crash khi ghi | 3 voters, majority protocol đúng | Leader election, quorum latency, WAL |
| Đọc nhanh gần người dùng | Read replicas/cache với staleness contract | Read-your-writes, invalidation, lag |
| Không bán trùng một ghế | Authoritative owner/quorum/unique reservation | Write availability khi partition, contention |
| Truyền sự kiện sau DB commit | Transactional outbox + deduplication | Dispatch lag, duplicate publish |
| Multi-region disaster recovery | Replication + backup + DR runbook | RPO/RTO, region failover, egress, testing |
| Không double-charge khi client retry | Idempotency key + durable result | Storage/unique constraints, provider contract |
| Phục vụ tốt dưới overload | Backpressure, bounded queues, load shedding | Những request bị từ chối có kiểm soát |
| Giảm phối hợp | Thiết kế domain aggregate, locality, CRDT khi phù hợp | Conflict handling và giới hạn invariants |

Không có một **kiến trúc tối ưu duy nhất** cho mọi workload. Mục tiêu không phải “luôn có nhiều nodes nhất”, mà là **số nút, cách phối hợp và mức cam kết vừa đủ để giữ đúng hành vi nghiệp vụ trong fault model được chấp nhận**.

### 19.4. Checklist cuối cho thiết kế hệ thống phân tán

Trước khi nói một dịch vụ “highly available và fault-tolerant”, hãy xác minh:

1. **Operation contract:** read/write/payment có cùng yêu cầu consistency không?
2. **SLO:** success và deadline đo ở đâu, theo request hay theo thời gian?
3. **Safety invariant:** điều gì tuyệt đối không được xảy ra, kể cả khi partition?
4. **Fault model:** chịu một process, host, AZ, region, partition, crash-recovery hay corrupt data?
5. **Placement:** replicas nằm ở failure domains nào, có phụ thuộc chung nào?
6. **Quorum/consensus:** majority, membership, term, committed log và reads tuân protocol nào?
7. **Leader fencing:** old owner có còn cách tác động lên external resource không?
8. **Durability:** ACK được bảo đảm bền ở đâu và trên những media nào?
9. **RPO/RTO:** sau mất dữ liệu hoặc zone, mất bao nhiêu commit và phục hồi bao lâu?
10. **Cost:** RTT, bandwidth, disk flush, message amplification và cross-region traffic?
11. **Retries:** stable ID, timeout budget, jitter, dedupe và trạng thái unknown?
12. **Load protection:** queue giới hạn, bulkhead, circuit breaker và fail-fast behavior?
13. **Recovery:** snapshot catch-up, backup restore, failback và membership changes?
14. **Observability:** trace IDs, quorum/leader metrics, lag, error budget và invariant violations?
15. **Tests:** leader pause, partition, stale reads, duplicates, disk full, broker down và rolling deploy?

Nếu một mục chưa có câu trả lời, đó là **rủi ro cần làm rõ**, không phải bằng chứng chắc chắn hệ đã sai. Nhưng không nên tự tuyên bố một bảo đảm mà **chưa xác định được điều kiện và cách kiểm chứng**.

### 19.5. Kết luận

**Khả dụng** giúp người dùng tiếp tục nhận được dịch vụ, **chịu lỗi** giúp hệ thống giữ những cam kết đã chọn khi từng bộ phận hỏng, và **phối hợp giữa các nút** giúp những trạng thái riêng biệt đi tới một quyết định chung. Ba yếu tố có mối liên hệ đánh đổi: chờ quorum có thể tăng độ tin cậy của một commit nhưng tốn RTT và có thể chặn write khi partition; trả lời từ replica local có thể nhanh và khả dụng hơn nhưng phải quản lý **độ cũ và xung đột**; tăng số nút giúp dự phòng nhưng cũng tăng **số thành phần, vận hành, log/recovery traffic và lỗi tương quan**.

Giải pháp bền vững bắt đầu từ **đặc tả nghiệp vụ**: cái gì phải đúng trong mọi lịch chạy, chấp nhận stale bao lâu, có được báo pending không, dữ liệu đã xác nhận phải sống sót qua lỗi nào, và user cần dịch vụ trong bao lâu. Sau đó mới chọn **replication, quorum, consensus, cache, idempotency, outbox, saga, circuit breaker và backup** cho đúng ranh giới.

Nhìn từ nền tảng khoa học máy tính, đây là nơi **logic bất biến, mô hình tính toán bất đồng bộ, phân tích độ phức tạp, thời gian và xác suất, đồng thời, giao thức mạng, lưu trữ bền và thiết kế thuật toán** gặp nhau. Hiểu các giới hạn thông tin và chi phí phối hợp giúp kỹ sư không chỉ tạo một cụm máy “còn chạy”, mà tạo ra **một hệ thống có thể giải thích khi nào sẽ trả lời, khi nào phải chờ hoặc từ chối, và vì sao dữ liệu vẫn đúng sau sự cố**.
