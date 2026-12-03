# Trạng thái dùng chung và trạng thái được cô lập

Một chương trình có thể thực hiện nhiều công việc cùng lúc: nhiều thread xử lý request, nhiều task chạy trên scheduler, nhiều process phối hợp, hoặc nhiều service cùng cập nhật một dữ liệu nghiệp vụ. Khi những đơn vị thực thi đó cần thông tin chung, hệ thống phải quyết định **trạng thái được chia sẻ hay được sở hữu riêng**, và cách các bên quan sát, cập nhật, trao đổi trạng thái đó.

**Shared state (trạng thái dùng chung)** cho phép nhiều đơn vị thực thi truy cập cùng một trạng thái logic. Nếu nhiều bên có thể ghi, hệ thống cần quy tắc đồng bộ và nhất quán để tránh cập nhật chồng lấn hoặc quan sát dữ liệu dở dang.

**Isolated state (trạng thái được cô lập)** đặt dữ liệu dưới quyền sở hữu riêng của một đơn vị thực thi hoặc một miền xử lý. Các bên khác trao đổi qua message, command, event, snapshot hoặc API. Cách này giảm việc nhiều bên cùng sửa một vùng dữ liệu, nhưng cần thiết kế giao tiếp, quyền sở hữu và xử lý lỗi.

Hai cách không loại trừ nhau. Một hệ thống thực tế thường dùng trạng thái cục bộ cho từng request hoặc worker, một số dữ liệu bất biến được chia sẻ để đọc, một số vùng mutable được bảo vệ bằng lock/atomic, và một kho dữ liệu chung được cập nhật qua transaction hoặc service.

Bài học thuộc **RUNTIME_FUNDAMENTALS – Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Runtime ở đây là runtime của chương trình và phần mềm nói chung, không thuộc một language cụ thể. Các nguyên tắc áp dụng cho thread, task, process, actor, service, hệ thống phân tán và các môi trường thực thi khác.

## 1. State là gì trong một chương trình?

**State (trạng thái)** là dữ liệu ảnh hưởng đến hành vi hoặc kết quả của chương trình tại một thời điểm. State có thể là:

- Giá trị biến, object và cấu trúc dữ liệu trong bộ nhớ.
- Trạng thái của một request, session, task hoặc workflow.
- Cache, bộ đếm, queue và registry.
- Kết nối, transaction, file handle hoặc tài nguyên đang mở.
- Dữ liệu được lưu trong database, file, message broker hoặc service khác.
- Trạng thái thiết bị, cảm biến hoặc phần cứng mà chương trình điều khiển.

Ví dụ, một service bán hàng có trạng thái tồn kho, đơn hàng, giỏ hàng, phiên đăng nhập và bộ đếm request. Một phần state chỉ tồn tại trong thời gian xử lý request; một phần cần tồn tại qua restart; một phần được nhiều worker cùng truy cập.

Khi nói shared state hay isolated state, cần xác định **đang nói tới lớp state nào và ranh giới nào**. Một object có thể là cục bộ trong một process, trong khi dữ liệu nghiệp vụ tương ứng lại được chia sẻ thông qua database.

## 2. Đồng thời và song song tạo ra nhu cầu quản lý state

**Concurrency (đồng thời)** là tổ chức nhiều công việc có thể tiến triển xen kẽ hoặc độc lập trong cùng một khoảng thời gian. **Parallelism (song song)** là thực hiện nhiều công việc thực sự cùng lúc trên các đơn vị xử lý khác nhau.

Cả hai đều làm phát sinh câu hỏi về state:

- Công việc nào được phép đọc dữ liệu?
- Công việc nào được phép sửa dữ liệu?
- Hai cập nhật có thể diễn ra cùng lúc không?
- Nếu cùng sửa một giá trị, kết quả nào được chấp nhận?
- Khi một bên hoàn tất, bên khác nhìn thấy kết quả vào thời điểm nào?

~~~mermaid
flowchart TD
    A["Nhiều đơn vị thực thi"]
    A --> B["Shared state"]
    A --> C["Isolated state"]
    B --> D["Cần quy tắc truy cập và đồng bộ"]
    C --> E["Cần quy tắc trao đổi và ownership"]
    D --> F["Tính đúng đắn khi truy cập đồng thời"]
    E --> G["Tính đúng đắn khi chuyển trạng thái"]
~~~

Không phải cứ chạy trên nhiều core mới cần quan tâm. Hai task trên cùng một thread event loop vẫn có thể xen kẽ tại điểm chờ và cùng thao tác lên một state. Ngược lại, nhiều thread chạy song song nhưng mỗi thread dùng dữ liệu riêng có thể tránh phần lớn tranh chấp state.

## 3. Shared state: nhiều bên cùng truy cập một trạng thái

Shared state xuất hiện khi nhiều đơn vị thực thi có thể quan sát hoặc thay đổi cùng một dữ liệu logic. Trong một process, chúng có thể cùng tham chiếu một object hoặc vùng nhớ. Giữa nhiều process, chúng có thể dùng shared memory, file, database, cache server hoặc service API.

~~~mermaid
flowchart TD
    A["Thread / task A"] --> S["State dùng chung"]
    B["Thread / task B"] --> S
    C["Thread / task C"] --> S
    S --> D["Dữ liệu hoặc tài nguyên chung"]
~~~

Lợi ích của shared state:

- Nhiều bên có thể đọc cùng dữ liệu mà không phải gửi bản sao qua lại.
- Cập nhật có thể được nhìn thấy qua một nguồn dữ liệu chung.
- Dễ biểu diễn một số cấu trúc cộng tác như cache, registry hoặc bảng trạng thái.
- Có thể giảm chi phí serialization và truyền message trong một số kiến trúc.

Rủi ro:

- Nhiều bên có thể ghi xung đột.
- Dữ liệu có thể bị quan sát ở trạng thái trung gian.
- Lock hoặc atomic contention có thể giảm throughput.
- Một bên có thể giữ lock quá lâu và chặn bên khác.
- Vòng đời object khó quản lý nếu nhiều bên cùng giữ reference.
- Một thay đổi nhỏ có thể ảnh hưởng nhiều thành phần không nhìn thấy nhau.

Shared state không mặc nhiên xấu. Nó cần **quyền truy cập rõ ràng, quy tắc đồng bộ và invariant có thể kiểm tra**.

## 4. Isolated state: một miền thực thi sở hữu dữ liệu

Isolated state là dữ liệu được quản lý trong một miền sở hữu riêng. Miền đó có thể là một task, một worker, một actor, một process hoặc một service. Những đơn vị khác không sửa trực tiếp state đó; chúng gửi yêu cầu hoặc trao đổi bản sao/snapshot.

~~~mermaid
flowchart TD
    A["Caller A"] -->|"command / message"| W1["Worker A"]
    B["Caller B"] -->|"command / message"| W2["Worker B"]
    W1 --> S1["State riêng A"]
    W2 --> S2["State riêng B"]
    W1 <-->|"message / result"| W2
~~~

Lợi ích:

- Một miền có thể tự bảo vệ invariant của state mà không cần nhiều bên cùng giữ lock.
- Giảm data race do không có nhiều writer trực tiếp trên cùng vùng dữ liệu.
- Dễ xác định nơi chịu trách nhiệm cập nhật và cleanup.
- Có thể cô lập lỗi, quyền và tài nguyên theo process/service.
- Dễ kiểm thử từng đơn vị với input/output rõ ràng.

Đánh đổi:

- Cần gửi message hoặc sao chép dữ liệu.
- Có độ trễ và chi phí serialization/IPC/network.
- Có thể xuất hiện dữ liệu cũ do snapshot hoặc cache.
- Phải xử lý timeout, retry, message trùng và thứ tự message.
- Một miền sở hữu duy nhất có thể trở thành nút thắt nếu tải tập trung.

Isolated state không có nghĩa dữ liệu không bao giờ được chia sẻ. Nó có nghĩa **quyền thay đổi state được tập trung hoặc phân chia rõ**, còn các bên khác tương tác qua giao thức.

## 5. Chia sẻ bộ nhớ và chia sẻ dữ liệu logic không giống nhau

Hai process có thể không dùng chung một địa chỉ ảo nhưng vẫn cùng cập nhật một dữ liệu logic trong database. Ngược lại, nhiều thread có thể cùng đọc một object trong RAM nhưng object đó bất biến và không có cập nhật sau khi công bố.

| Trường hợp | Chia sẻ bộ nhớ vật lý/địa chỉ? | Chia sẻ state logic? |
| --- | --- | --- |
| Hai thread cùng tham chiếu một object mutable | Thường cùng không gian địa chỉ và object | Có |
| Hai thread đọc một object immutable | Có thể cùng tham chiếu | Có dữ liệu chung, nhưng không có writer thay đổi |
| Hai process dùng shared memory | Có vùng vật lý được ánh xạ chung theo cơ chế OS | Có |
| Hai service đọc/ghi cùng database row | Không cần chung RAM | Có |
| Hai worker có bản snapshot riêng từ cùng dữ liệu | Không nhất thiết | Có nguồn gốc logic chung nhưng mỗi bản có thể lệch theo thời gian |
| Hai process có cache riêng | Không | Có thể lưu bản sao của cùng dữ liệu logic |

Vì vậy, “process isolation” không tự giải quyết consistency của database hoặc service dùng chung. Nó chỉ tạo một ranh giới về bộ nhớ và tài nguyên process theo cơ chế hệ điều hành.

## 6. Rủi ro của shared mutable state

Shared mutable state là trạng thái dùng chung mà nhiều bên có thể thay đổi. Đây là trường hợp cần chú ý nhất.

Giả sử hai worker cùng tăng một bộ đếm bằng thao tác đọc, cộng một rồi ghi:

~~~text
Worker A: read counter = 10
Worker B: read counter = 10
Worker A: write counter = 11
Worker B: write counter = 11
~~~

Kết quả cuối là 11, dù có hai lần tăng. Một cập nhật đã bị mất. Đây là ví dụ **lost update**.

~~~mermaid
sequenceDiagram
    participant A as Worker A
    participant S as Shared counter
    participant B as Worker B
    A->>S: Đọc 10
    B->>S: Đọc 10
    A->>S: Ghi 11
    B->>S: Ghi 11
    Note over A,B: Hai lần tăng nhưng kết quả chỉ tăng một
~~~

Những vấn đề phổ biến khác:

- **Data race:** các truy cập xung đột lên cùng vùng nhớ không được đồng bộ theo memory model.
- **Race condition:** kết quả phụ thuộc thứ tự hoặc thời điểm các sự kiện, kể cả khi từng thao tác riêng lẻ hợp lệ.
- **Torn read/write:** người đọc quan sát một phần cập nhật nếu thao tác không atomic theo hợp đồng.
- **Inconsistent read:** đọc nhiều field ở những thời điểm khác nhau và nhận một tổ hợp không nhất quán.
- **Check-then-act race:** kiểm tra điều kiện rồi hành động, nhưng trạng thái thay đổi giữa hai bước.
- **Lost update:** một ghi đè kết quả cập nhật của bên khác.

Không phải mọi race condition đều là data race. Ví dụ, hai request cùng đặt chỗ cuối cùng có thể dùng từng thao tác atomic riêng nhưng vẫn vi phạm invariant nghiệp vụ nếu quy trình kiểm tra và trừ tồn kho không được phối hợp như một đơn vị.

## 7. Invariant: điều gì phải luôn đúng?

Một **invariant** là điều kiện mà hệ thống cần giữ đúng trước và sau những thao tác hợp lệ. Thiết kế shared/isolated state nên bắt đầu từ invariant thay vì chọn lock hoặc message theo thói quen.

Ví dụ:

- Số lượng tồn kho không được âm.
- Một payment chỉ được ghi nhận thành công một lần.
- Mỗi job chỉ có một worker được quyền commit kết quả tại một thời điểm.
- Tổng tiền đơn hàng bằng tổng các dòng hàng cộng thuế/phí theo quy tắc.
- Một object không được giải phóng khi vẫn còn consumer đang sử dụng.
- Một trạng thái workflow chỉ được chuyển từ những trạng thái cho phép.

Nếu invariant trải qua nhiều field hoặc nhiều object, atomic update trên một biến đơn lẻ có thể không đủ. Cần một cơ chế bảo vệ toàn bộ chuyển đổi state: mutex, transaction, actor serialization, compare-and-swap trên version, hoặc một giao thức khác.

## 8. Đồng bộ shared state bằng lock

Lock hoặc mutex cho phép một luồng tại một thời điểm đi vào vùng critical section được bảo vệ bởi cùng lock. Những luồng khác phải chờ hoặc xử lý theo chính sách của primitive.

~~~mermaid
sequenceDiagram
    participant A as Thread A
    participant L as Mutex
    participant S as Shared state
    participant B as Thread B
    A->>L: Lock
    A->>S: Đọc và cập nhật state
    B->>L: Lock
    Note over B,L: Chờ A nhả lock
    A->>L: Unlock
    L-->>B: Cho phép tiếp tục
    B->>S: Đọc state sau cập nhật
    B->>L: Unlock
~~~

Lock phù hợp khi:

- Một invariant bao gồm nhiều thao tác cần được thực hiện như một vùng không bị xen ngang.
- State mutable được nhiều thread dùng chung.
- Thời gian giữ lock ngắn và có thể kiểm soát.
- Các đường truy cập có quy tắc lock nhất quán.

Cần tránh:

- Giữ lock trong lúc chờ network hoặc I/O lâu.
- Gọi callback không kiểm soát khi đang giữ lock.
- Lấy nhiều lock theo thứ tự không nhất quán.
- Join hoặc chờ thread khác trong khi giữ lock mà thread đó cần.
- Dùng một lock toàn cục cho mọi state khi có thể phân vùng an toàn.

Lock thường tạo cả mutual exclusion lẫn quan hệ visibility/ordering theo hợp đồng của primitive. Nhưng lock không tự bảo vệ những truy cập đi vòng ngoài mà không dùng cùng giao thức.

## 9. Atomic operation: phù hợp với state nhỏ và giao thức rõ

Atomic operation cho phép đọc, ghi hoặc cập nhật một giá trị theo cách nguyên tử theo memory model. Ví dụ gồm counter, flag, sequence number hoặc trạng thái đơn giản.

~~~text
atomic counter = 0

worker:
    counter.fetch_add(1)
~~~

Một thao tác fetch-add atomic tránh lost update trên chính counter. Nhưng nếu logic gồm nhiều field như available, reserved và version, ba thao tác atomic riêng không tự bảo đảm invariant tổng thể.

Atomic operation còn có memory ordering như relaxed, acquire, release hoặc sequential consistency tùy mô hình. Atomicity và ordering là hai khái niệm khác nhau; chọn ordering phải dựa trên dữ liệu nào được công bố và quan hệ đồng bộ nào cần tạo.

Không nên dùng atomic chỉ vì nó có vẻ nhanh hơn lock. Lock có thể đơn giản và đúng hơn khi bảo vệ một invariant nhiều bước; atomic protocol phức tạp có thể khó kiểm chứng và khó bảo trì.

## 10. Immutable shared state: chia sẻ để đọc, không sửa tại chỗ

Một cách giảm tranh chấp là chia sẻ dữ liệu bất biến. Sau khi object hoặc snapshot được tạo và công bố, các bên chỉ đọc; thay đổi được biểu diễn bằng phiên bản mới.

Ví dụ, cấu hình runtime có thể được tải thành snapshot bất biến. Các worker đọc cùng snapshot mà không cần lock cho từng field. Khi cấu hình đổi, hệ thống tạo snapshot mới rồi công bố tham chiếu tới snapshot đó theo cơ chế đồng bộ phù hợp.

~~~mermaid
flowchart TD
    A["Tạo snapshot cấu hình v1"]
    A --> B["Công bố v1"]
    B --> C["Worker A đọc v1"]
    B --> D["Worker B đọc v1"]
    E["Tạo snapshot v2"]
    E --> F["Công bố v2"]
    F --> G["Worker mới đọc v2"]
    C --> H["Worker cũ kết thúc rồi giải phóng v1"]
    D --> H
~~~

Ưu điểm:

- Nhiều reader có thể truy cập đồng thời.
- Không có ghi tại chỗ nên giảm data race.
- Dễ so sánh version và tái tạo trạng thái.
- Snapshot có thể được dùng trong thời gian xử lý mà không sợ field đổi giữa chừng.

Cần quản lý lifetime của snapshot cũ. Nếu worker còn giữ reference, snapshot cũ chưa thể thu hồi. Cơ chế có thể là reference counting, epoch, grace period hoặc ownership theo scope.

## 11. Copy-on-write và snapshot riêng

**Copy-on-write (COW)** cho phép nhiều bên ban đầu cùng tham chiếu một dữ liệu, rồi tạo bản sao khi một bên cần sửa. Ý tưởng là tránh copy ngay khi chỉ đọc.

COW có thể xuất hiện ở nhiều tầng:

- OS dùng COW cho trang bộ nhớ sau một số thao tác tạo process.
- Runtime hoặc thư viện dùng COW cho cấu trúc dữ liệu.
- Ứng dụng tạo snapshot và chỉ copy phần bị thay đổi.
- Storage engine dùng page/version mới thay cho ghi đè trực tiếp.

COW giúp cô lập thay đổi, nhưng có chi phí:

- Lần ghi đầu tiên có thể phát sinh copy.
- Copy một cấu trúc lớn có thể tốn CPU và RAM.
- Nhiều writer có thể tạo nhiều bản sao.
- Cần quản lý version, lifetime và cách hợp nhất thay đổi nếu cần.

COW không tự giải quyết xung đột nghiệp vụ. Hai bản snapshot có thể cùng sửa một trường theo hai hướng khác nhau; hệ thống vẫn cần quy tắc merge hoặc chọn phiên bản thắng.

## 12. Message passing: trao đổi thay vì cùng sửa

Trong message passing, một đơn vị thực thi gửi dữ liệu hoặc yêu cầu cho đơn vị sở hữu state. Bên nhận xử lý message theo giao thức của nó và gửi kết quả/event lại nếu cần.

~~~mermaid
sequenceDiagram
    participant C as Client / caller
    participant M as Mailbox
    participant O as State owner
    C->>M: Gửi command
    M->>O: Chuyển command
    O->>O: Kiểm tra invariant và cập nhật state
    O-->>C: Trả result hoặc event
~~~

Lợi ích:

- Chỉ state owner trực tiếp sửa dữ liệu.
- Trình tự xử lý có thể được kiểm soát.
- Caller không cần biết cấu trúc nội bộ của state.
- Có thể đặt timeout, retry, audit và backpressure tại ranh giới message.
- Dễ chuyển owner sang thread, process hoặc service khác nếu giao thức ổn định.

Đánh đổi:

- Gửi message có overhead và latency.
- Dữ liệu phải có định dạng truyền được hoặc có thể chuyển quyền sở hữu.
- Caller có thể nhận kết quả muộn hoặc không nhận do timeout.
- Message có thể bị trùng, mất hoặc đến sai thứ tự tùy transport.
- Cần thiết kế idempotency, retry và xử lý lỗi.

Message passing giảm chia sẻ trực tiếp, nhưng không loại bỏ nhu cầu đồng bộ. Queue, mailbox hoặc transport vẫn cần quy tắc thread safety, ordering và durability.

## 13. Actor model và single-writer ownership

Actor là một mô hình tổ chức trong đó mỗi actor sở hữu state riêng và xử lý message tuần tự theo quy tắc của runtime. Các actor khác không trực tiếp sửa state nội bộ của nó; họ gửi message.

~~~mermaid
flowchart LR
    A["Actor A<br/>state riêng A"] <-->|"message"| B["Actor B<br/>state riêng B"]
    B <-->|"message"| C["Actor C<br/>state riêng C"]
    D["External caller"] -->|"command"| A
~~~

Mô hình single-writer giúp tránh nhiều writer cùng sửa một state. Nó đặc biệt hữu ích khi state có thể được phân vùng theo customer, session, device hoặc aggregate.

Tuy nhiên, actor không tự bảo đảm mọi vấn đề:

- Hai actor có thể cập nhật cùng một dữ liệu bên ngoài.
- Message có thể trùng hoặc đến lại sau retry.
- Actor có thể crash giữa lúc thực hiện side effect.
- Mailbox có thể tăng vô hạn nếu producer nhanh hơn consumer.
- Một actor xử lý quá nhiều việc có thể trở thành hotspot.
- Message giữa actor không mặc nhiên là durable.

Actor cần supervision, backpressure, timeout, idempotency và persistence khi nghiệp vụ yêu cầu.

## 14. Process và service isolation

Process isolation tạo ranh giới không gian địa chỉ và một số tài nguyên do OS quản lý. Một process lỗi có thể được cô lập khỏi process khác tốt hơn so với các thread trong cùng process, dù vẫn có thể ảnh hưởng qua CPU, RAM, file, database hoặc dịch vụ chung.

Service isolation đưa ranh giới lên mức thành phần triển khai. Mỗi service có thể sở hữu một phần dữ liệu và cung cấp API/event cho phần còn lại.

| Ranh giới | Mức cô lập thường có | Giao tiếp thường gặp |
| --- | --- | --- |
| Task/coroutine | Logic và context theo runtime; thường vẫn chung process memory | Scheduler, channel, future, message |
| Thread | Luồng thực thi riêng, thường chung address space | Shared memory, lock, atomic, queue |
| Process | Address space riêng theo OS | Pipe, socket, shared memory, IPC |
| Container/VM | Ranh giới tài nguyên hoặc môi trường mạnh hơn tùy cấu hình | Network, volume, IPC được cấp |
| Service/máy | Ranh giới triển khai và lỗi mạng | API, message broker, database, event |

Cô lập process giúp tránh truy cập pointer trực tiếp giữa hai process, nhưng dữ liệu logic vẫn có thể được chia sẻ qua database hoặc message broker. Nếu nhiều service cùng sửa một bản ghi mà không có transaction hoặc concurrency control, race nghiệp vụ vẫn xảy ra.

## 15. Ownership: ai được quyền thay đổi và giải phóng state?

Một thiết kế tốt cần trả lời rõ **ai sở hữu state**. Ownership có thể là:

- Một thread/task duy nhất.
- Một actor hoặc worker.
- Một process/service.
- Một transaction hoặc request scope.
- Một subsystem chịu trách nhiệm quản lý tài nguyên.

Quyền sở hữu bao gồm nhiều câu hỏi:

1. Ai tạo state?
2. Ai được phép đọc?
3. Ai được phép sửa?
4. Ai có thể chuyển quyền sở hữu?
5. Ai chịu trách nhiệm cleanup?
6. Nếu owner crash, state được phục hồi hoặc chuyển cho ai?
7. Các reader còn giữ snapshot cũ tới khi nào?

Không phải mọi reader đều là owner. Một worker có thể mượn dữ liệu trong thời gian xử lý, còn một registry sở hữu vòng đời object. Cần phân biệt **quyền truy cập**, **quyền sửa** và **trách nhiệm lifetime**.

### 15.1. Chuyển quyền sở hữu

Khi gửi một buffer cho worker, hệ thống có thể:

- Copy buffer để worker có bản riêng.
- Chuyển ownership để caller không dùng tiếp.
- Chia sẻ buffer bất biến.
- Dùng shared memory với protocol đồng bộ.
- Gửi ID để worker tải dữ liệu từ storage.

Mỗi lựa chọn có chi phí và hợp đồng khác nhau. Chuyển ownership có thể giảm copy nhưng cần bảo đảm caller không tiếp tục truy cập sau khi chuyển.

## 16. State cục bộ theo request và context propagation

Một request thường có state riêng như request ID, deadline, user identity, tracing context, locale và dữ liệu trung gian. Để tránh nhiều request sửa lẫn nhau, state này nên có lifetime theo request hoặc task.

Khi request được chuyển sang worker hoặc task khác, context cần được truyền theo hợp đồng. Không nên giả định mọi thread-local variable tự động đi theo task khi scheduler chuyển task sang thread khác.

Các vấn đề cần lưu ý:

- Context có được copy hay tham chiếu?
- Cancellation và deadline có được truyền tiếp?
- Identity/permission có được xác thực ở ranh giới mới?
- Context có bị giữ quá lâu sau khi request kết thúc?
- Callback chạy muộn có còn dùng được context cũ?
- Dữ liệu nhạy cảm có bị ghi vào log hoặc message không?

Request-local state giảm chia sẻ mutable giữa các request, nhưng những dependency dùng chung như connection pool, cache hoặc configuration vẫn cần ownership và synchronization riêng.

## 17. Shared state trong database: transaction và concurrency control

Một database là state store dùng chung về mặt logic. Nhiều process hoặc service có thể đọc và cập nhật cùng dữ liệu. Process isolation không thay thế concurrency control của database.

Ví dụ hai request cùng mua sản phẩm cuối cùng:

1. Request A đọc tồn kho bằng 1.
2. Request B cũng đọc tồn kho bằng 1.
3. Cả hai quyết định có thể đặt hàng.
4. Nếu cập nhật không được kiểm soát, hệ thống có thể bán vượt tồn kho.

Cách xử lý có thể gồm:

- Transaction với isolation phù hợp.
- Atomic conditional update, ví dụ chỉ trừ nếu quantity còn đủ.
- Optimistic concurrency bằng version.
- Pessimistic locking trên bản ghi hoặc vùng dữ liệu.
- Partition ownership để một worker xử lý tuần tự các cập nhật của một key.

**Transaction isolation level** quy định những hiện tượng đọc/ghi nào được phép trong transaction. Tên gọi như read committed, repeatable read hoặc serializable có semantics cụ thể theo database; không nên suy ra mọi engine triển khai giống hệt nhau chỉ từ tên mức isolation.

## 18. Consistency: các bên nhìn thấy cùng một phiên bản state khi nào?

Khi state được chia sẻ qua snapshot, cache, replica hoặc service, các bên có thể nhìn thấy những phiên bản khác nhau.

Một số mức hành vi thường gặp:

- **Strong consistency:** thao tác hoàn tất theo hợp đồng bảo đảm các lần đọc sau quan sát kết quả đã commit trong phạm vi được xác định.
- **Eventual consistency:** nếu không có cập nhật mới và hệ thống tiếp tục hoạt động, các bản sao có thể hội tụ về cùng trạng thái.
- **Read-your-writes:** một client có thể đọc thấy cập nhật mà chính nó vừa thực hiện theo session/context được bảo đảm.
- **Monotonic reads:** các lần đọc tiếp theo không quay về phiên bản cũ hơn trong phạm vi được bảo đảm.

Đây là các khái niệm consistency ở tầng dữ liệu phân tán; semantics cụ thể phụ thuộc hệ thống lưu trữ và giao thức.

Một snapshot cục bộ có thể nhất quán bên trong nhưng đã cũ so với nguồn. Isolated state giải quyết ai được quyền sửa, còn consistency giải quyết **bản cập nhật được nhìn thấy khi nào và theo quy tắc nào**.

## 19. Hybrid design: kết hợp state riêng và state dùng chung

Phần lớn hệ thống không chọn một cực duy nhất. Một thiết kế hybrid có thể:

- Dùng request-local state cho dữ liệu trung gian.
- Dùng immutable shared snapshot cho cấu hình.
- Dùng lock hoặc atomic cho một số counter trong process.
- Dùng actor/single-writer cho state có invariant phức tạp.
- Dùng database transaction cho state nghiệp vụ bền vững.
- Dùng cache cục bộ có TTL/version cho dữ liệu đọc nhiều.
- Dùng message/event để đồng bộ thay đổi giữa service.

~~~mermaid
flowchart TD
    R["Request / task"]
    L["State riêng theo request"]
    C["Immutable config snapshot"]
    A["Actor / single writer"]
    DB["Database transaction"]
    Q["Message / event channel"]
    R --> L
    L -->|"đọc"| C
    L -->|"command"| A
    A -->|"commit"| DB
    A -->|"publish event"| Q
    Q -->|"cập nhật projection/cache"| C
~~~

Điểm quan trọng là mỗi state có một mô hình ownership và consistency riêng. Đừng dùng một lock toàn cục để bảo vệ cả hệ thống nếu có thể tách ownership; cũng đừng tách thành nhiều actor/service nếu một cấu trúc đơn giản trong cùng process đã đủ.

## 20. Cách chọn shared state hay isolated state

| Câu hỏi | Shared state thường phù hợp khi | Isolated state thường phù hợp khi |
| --- | --- | --- |
| Nhiều bên có cần cập nhật ngay cùng dữ liệu không? | Có và có protocol đồng bộ rõ. | Có thể gửi command tới owner. |
| Invariant có trải qua nhiều field không? | Có thể bảo vệ bằng transaction/lock phù hợp. | Một owner xử lý tuần tự giúp giữ invariant. |
| Đọc nhiều, ghi ít? | Immutable snapshot hoặc read-mostly sharing. | Copy/snapshot cục bộ nếu cần độc lập. |
| Cần cô lập crash/quyền? | Chia sẻ trong một miền tin cậy nhỏ. | Process/service boundary. |
| Độ trễ giao tiếp có nhạy cảm? | Shared memory có thể tránh IPC/network. | Message có thể đủ nhanh hoặc cần ranh giới rõ. |
| Dữ liệu có vòng đời dài và bền vững? | Shared durable store với transaction. | Service sở hữu dữ liệu và cung cấp API. |
| Có nhiều writer cạnh tranh? | Chỉ khi contention và synchronization được kiểm soát. | Partition hoặc single-writer có thể phù hợp hơn. |

Một số dấu hiệu gợi ý:

- Nếu nhiều bên chỉ cần đọc, immutable sharing thường đơn giản.
- Nếu nhiều bên cần sửa cùng invariant, dùng transaction/lock hoặc chuyển quyền ghi về một owner.
- Nếu cần cô lập lỗi và quyền, process/service boundary có giá trị.
- Nếu dữ liệu nhỏ, có thể copy để giảm coupling và tranh chấp.
- Nếu dữ liệu lớn, cân nhắc snapshot, COW, shared memory hoặc truyền ID thay vì copy toàn bộ.

## 21. Các ví dụ theo bối cảnh

### 21.1. Bộ đếm request

Một counter thống kê có thể dùng atomic increment nếu chỉ cần tổng số và không phải phối hợp với nhiều field khác. Nếu counter cần reset cùng cửa sổ thời gian và snapshot nhất quán, cần protocol bảo vệ thao tác reset/đọc hoặc dùng sharded counters rồi tổng hợp.

### 21.2. Cache cấu hình

Tạo snapshot immutable, công bố version mới khi reload. Worker hiện tại có thể hoàn tất với snapshot cũ; worker mới dùng snapshot mới. Nếu thay đổi cấu hình phải có hiệu lực tức thời, cần thêm quy tắc chuyển đổi hoặc barrier ở cấp ứng dụng.

### 21.3. Giỏ hàng

Có thể gắn giỏ hàng với một owner theo user/session để cập nhật tuần tự. Nếu nhiều thiết bị cùng sửa, cần version, optimistic concurrency hoặc merge policy. Cô lập state trong một process không giải quyết xung đột giữa thiết bị.

### 21.4. UI và worker

UI thread sở hữu widget state. Worker xử lý ảnh hoặc đọc file rồi gửi kết quả về UI qua message. Worker không sửa trực tiếp widget nếu framework yêu cầu thao tác UI trên thread sở hữu.

### 21.5. Shared memory giữa process

Một process ghi vào vùng shared memory, process khác đọc. Cần layout/ABI rõ, atomic flag hoặc primitive IPC phù hợp, ownership của buffer và quy tắc crash recovery. Chỉ ánh xạ cùng vùng nhớ không tự tạo synchronization.

### 21.6. Worker xử lý job

Mỗi job có state riêng và được giao cho một worker. Nếu job cần retry, cần lưu version/status và idempotency key. Nếu nhiều worker cùng claim job, storage cần atomic claim hoặc lease/fencing.

## 22. Quan sát và chẩn đoán vấn đề state

Khi có lỗi đồng thời, cần thu thập bằng chứng về **ai truy cập state nào, theo thứ tự nào và dưới quyền sở hữu nào**.

| Triệu chứng | Nguyên nhân có thể | Dữ liệu cần xem |
| --- | --- | --- |
| Counter thiếu cập nhật | Lost update hoặc thao tác không atomic | Số writer, protocol cập nhật, atomic/lock usage |
| State có tổ hợp field không hợp lệ | Inconsistent read hoặc invariant không được bảo vệ | Lock scope, transaction boundary, version |
| Request đọc dữ liệu cũ | Snapshot/cache/replica stale | Version, cache age, consistency contract |
| Thread bị chặn lâu | Lock contention hoặc lock giữ qua I/O | Lock wait time, owner thread, critical section |
| Deadlock | Lock order cycle hoặc chờ lẫn nhau | Thread dump, lock graph, wait-for graph |
| Queue/mailbox tăng liên tục | Producer nhanh hơn consumer | Queue depth, age, processing rate, backpressure |
| Message xử lý trùng | Retry, redelivery hoặc timeout không rõ kết quả | Message ID, idempotency key, delivery attempts |
| Object không được giải phóng | Nhiều owner/reference hoặc cleanup thiếu | Retainer graph, lifecycle, subscription/registry |
| Một actor/service quá tải | State partition hotspot | Key distribution, mailbox depth, CPU, latency |
| Process tách biệt nhưng dữ liệu vẫn xung đột | Shared database/service không có concurrency control | Transaction log, row version, conflict/retry |

Log hữu ích nên có request ID, entity/key ID, state version, owner/worker ID, message ID, operation và kết quả commit. Tránh ghi payload nhạy cảm hoặc toàn bộ state nếu không cần.

## 23. Kiểm thử tính đúng đắn của shared và isolated state

Kiểm thử đồng thời cần chủ động tạo các lịch thực thi khác nhau thay vì chỉ chạy một lần và hy vọng race xuất hiện.

Một số kỹ thuật:

- **Stress test:** tăng số worker và số lần cập nhật để làm lộ contention hoặc race.
- **Deterministic scheduling:** điều khiển điểm yield/barrier để tái tạo thứ tự cụ thể nếu runtime hỗ trợ.
- **Race detector:** phát hiện một số truy cập bộ nhớ xung đột không được đồng bộ; phạm vi phát hiện phụ thuộc công cụ.
- **Invariant checks:** xác minh điều kiện nghiệp vụ sau mỗi thao tác hoặc transaction.
- **Fault injection:** làm worker/process dừng giữa các bước, gây timeout hoặc gửi message trùng.
- **Version conflict tests:** cho hai caller cùng cập nhật một version để kiểm tra conflict handling.
- **Lifecycle tests:** đóng session, hủy task hoặc restart process rồi xác minh state và tài nguyên được cleanup.

Một test không phát hiện race không chứng minh giao thức đúng. Cần kết hợp lập luận về ownership, synchronization và memory model với kiểm thử nhiều lịch thực thi.

## 24. Anti-pattern cần tránh

- **Global mutable state không có owner:** nhiều thành phần tùy ý sửa cùng dữ liệu.
- **Lock toàn cục cho mọi thứ:** tạo contention và coupling không cần thiết.
- **Một lock cho nhiều invariant không liên quan:** khiến các thao tác độc lập chặn nhau.
- **Copy state mà không có version:** dễ ghi đè cập nhật mới bằng snapshot cũ.
- **Chuyển pointer qua ranh giới process:** địa chỉ không có ý nghĩa trong address space khác.
- **Fire-and-forget message cho thao tác quan trọng:** không có xác nhận, retry hoặc durability.
- **Actor mailbox không giới hạn:** producer có thể làm bộ nhớ tăng vô hạn.
- **Assume process isolation giải quyết mọi race:** database và service vẫn là state dùng chung logic.
- **Dùng atomic cho invariant nhiều field:** từng field atomic nhưng tổ hợp có thể sai.
- **Giữ lock khi gọi network/callback:** tăng nguy cơ deadlock và latency.
- **Dùng weak reference cho dữ liệu cần ownership:** object có thể biến mất giữa lúc sử dụng.
- **Không có cleanup khi owner kết thúc:** subscription, handle hoặc state registry còn giữ tài nguyên.

## 25. Quy trình thiết kế state cho một tính năng mới

1. Liệt kê state cần lưu và thời gian sống của từng phần.
2. Xác định các đơn vị thực thi đọc hoặc ghi state.
3. Viết invariant nghiệp vụ và điều kiện không được vi phạm.
4. Chọn owner cho mỗi state hoặc partition.
5. Phân loại dữ liệu: immutable, mutable shared, local copy, durable store.
6. Nếu shared mutable, chọn lock/atomic/transaction và định nghĩa critical section.
7. Nếu isolated, định nghĩa message/API, ownership transfer và response.
8. Xác định consistency, versioning, retry, idempotency và backpressure.
9. Thiết kế cleanup, cancellation và phục hồi khi owner crash.
10. Đo contention, copy cost, queue latency, memory và throughput.
11. Kiểm thử lịch thực thi bất lợi, message trùng và failure giữa chừng.
12. Ghi lại hợp đồng state để thành phần khác không truy cập ngoài quy tắc.

### 25.1. Bản ghi ownership mẫu

~~~text
State name:
Purpose:
Owner:
Readers:
Writers:
Mutability:
Lifetime:
Synchronization:
Consistency/version:
Transfer or message protocol:
Failure/recovery:
Cleanup:
Metrics and alerts:
~~~

Mẫu này giúp mỗi vùng state có một người chịu trách nhiệm và một hợp đồng truy cập rõ ràng.

## 26. Những nhầm lẫn cần tránh

**“Shared state luôn cần lock.”** Không. Dữ liệu immutable, atomic protocol hoặc một mô hình đồng bộ khác có thể phù hợp. Nhưng mutable shared state vẫn cần quy tắc truy cập an toàn.

**“Isolated state nghĩa là không có dữ liệu chung.”** Không. Các miền cô lập vẫn có thể chia sẻ dữ liệu logic qua message, database, cache hoặc snapshot.

**“Process isolation loại bỏ race condition.”** Không. Nó cô lập address space, nhưng các process vẫn có thể cạnh tranh trên file, database, socket hoặc service.

**“Atomic counter đủ để bảo vệ toàn bộ object.”** Không. Atomicity của một field không bảo vệ invariant nhiều field hoặc lifetime object.

**“Message passing không cần đồng bộ.”** Không. Mailbox, queue, transport và durable store vẫn có ordering, concurrency và failure semantics riêng.

**“Copy snapshot luôn giải quyết consistency.”** Không. Snapshot có thể cũ và có thể ghi đè cập nhật mới nếu thiếu version/conflict policy.

**“Một actor không thể bị race.”** Actor có thể tuần tự hóa việc xử lý state nội bộ, nhưng side effect bên ngoài, nhiều actor cùng ghi một store và message retry vẫn cần kiểm soát.

**“Dùng nhiều process là tự động an toàn hơn.”** Process boundary tăng cô lập, nhưng thêm IPC, serialization, failure mode và chi phí vận hành.

## 27. Ghi nhớ

**Shared state** cho phép nhiều đơn vị thực thi cùng quan sát hoặc cập nhật một trạng thái logic. Nó thuận tiện cho dữ liệu dùng chung, nhưng mutable shared state cần synchronization, ownership và invariant rõ ràng.

**Isolated state** đặt quyền sửa trong một miền sở hữu. Những bên khác trao đổi qua message, command, event, snapshot hoặc API. Nó giảm truy cập trực tiếp và giúp quản lý lifetime, nhưng cần xử lý giao tiếp, consistency, retry và failure.

Khi lựa chọn, hãy tập trung vào sáu câu hỏi:

1. **Ai sở hữu state?** Ai tạo, sửa, đọc và giải phóng?
2. **Có bao nhiêu writer?** Nhiều writer trực tiếp hay một owner nhận command?
3. **Invariant nằm ở đâu?** Một field, nhiều field, một object graph hay nhiều service?
4. **Đồng bộ bằng gì?** Lock, atomic, transaction, actor mailbox hay message protocol?
5. **Các bên nhìn thấy phiên bản nào?** Cần snapshot, version, strong consistency hay eventual consistency?
6. **Khi lỗi xảy ra thì sao?** Retry, duplicate, cancellation, owner crash và cleanup được xử lý thế nào?

Một thiết kế tốt thường kết hợp state riêng, dữ liệu bất biến dùng chung và những điểm chia sẻ mutable được kiểm soát chặt. Mục tiêu là làm rõ quyền sở hữu và cách phối hợp để các công việc đồng thời giữ đúng trạng thái của chương trình và phần mềm nói chung, không phụ thuộc ngôn ngữ lập trình.
