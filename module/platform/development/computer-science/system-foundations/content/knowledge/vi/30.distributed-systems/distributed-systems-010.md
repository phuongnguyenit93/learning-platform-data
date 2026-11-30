# Bầu chọn nút dẫn đầu và vai trò của đồng thuận

Trong một hệ phân tán, nhiều máy cùng phối hợp để lưu dữ liệu hoặc cung cấp một dịch vụ. Không có một bộ nhớ chung và cũng không có chiếc đồng hồ toàn cục hoàn hảo để mọi máy quan sát cùng một thời điểm. Thông điệp có thể bị trễ, mất hoặc đến không đúng thứ tự; một nút có thể dừng đột ngột; mạng có thể bị chia cắt khiến các nhóm nút không liên lạc được với nhau.

Để tiếp tục hoạt động trong những điều kiện đó, nhiều hệ thống chọn một nút làm **leader** (nút dẫn đầu) để điều phối việc ghi dữ liệu, phân phối công việc hoặc quản lý cấu hình. Nhưng chọn được leader chưa đủ để bảo đảm các nút có cùng một trạng thái. Hệ thống còn cần **đồng thuận** (*consensus*) để các nút đi đến cùng một quyết định, chẳng hạn thống nhất giá trị được ghi hoặc thứ tự các thao tác trong nhật ký.

Bầu chọn leader và đồng thuận có liên hệ chặt chẽ nhưng giải quyết hai bài toán khác nhau. Bầu chọn trả lời “nút nào đang điều phối?”; đồng thuận trả lời “các nút đã thống nhất điều gì và theo thứ tự nào?”. Các giao thức như Raft và Paxos kết hợp vai trò leader với cơ chế đồng thuận để duy trì trạng thái nhất quán khi một số nút gặp sự cố.

## 1. Vì sao hệ phân tán cần leader?

Giả sử một dịch vụ lưu trữ có năm nút. Mỗi nút giữ một bản sao của dữ liệu. Khi ứng dụng gửi yêu cầu cập nhật, hệ thống cần quyết định:

- Nút nào nhận và sắp xếp các yêu cầu ghi?
- Những nút nào phải lưu bản ghi trước khi cập nhật được xem là đã cam kết?
- Nếu nút đang điều phối bị tắt, nút nào tiếp quản?
- Nếu mạng bị chia thành hai nhóm, nhóm nào được phép tiếp tục nhận ghi?

Một cách tổ chức phổ biến là mô hình leader-follower:

```mermaid
flowchart TD
    C[Ung dung / client] --> L[Leader]
    L --> F1[Follower 1]
    L --> F2[Follower 2]
    L --> F3[Follower 3]
    L --> F4[Follower 4]
    F1 --> L
    F2 --> L
    F3 --> L
    F4 --> L
```

Leader nhận yêu cầu, đề xuất thứ tự thao tác và phối hợp sao chép dữ liệu sang follower. Follower lưu bản sao và phản hồi trạng thái cho leader. Khi leader lỗi, các nút còn lại có thể tổ chức bầu chọn để tìm người thay thế.

Mô hình này giúp đơn giản hóa việc sắp xếp thao tác ghi: thay vì để mọi nút tự quyết định thứ tự, hệ thống có một điểm điều phối được chọn theo quy tắc chung. Tuy nhiên, leader có thể trở thành điểm nóng về tải và là thành phần cần được thay thế nhanh khi gặp sự cố. Quan trọng hơn, follower chỉ được xem là đồng bộ theo một quy tắc xác định; việc nhận được một bản ghi từ leader chưa chắc có nghĩa bản ghi đó đã được cam kết an toàn.

Leader cũng không nhất thiết xử lý mọi thao tác. Một số hệ thống cho phép đọc từ follower với mức nhất quán được quy định, hoặc phân chia vai trò theo shard, partition hay nhóm dịch vụ. Nội dung bài tập trung vào nhóm nút cùng duy trì một trạng thái logic và cần thống nhất quyền điều phối.

## 2. Bầu chọn leader và đồng thuận là hai bài toán khác nhau

**Bầu chọn leader** (*leader election*) là quá trình các nút chọn một nút làm người điều phối trong một nhiệm kỳ hoặc một thời kỳ. Một thuật toán bầu chọn thường cần bảo đảm rằng các nút còn hoạt động cuối cùng nhận biết cùng một leader, nếu các giả định về liên lạc và lỗi được đáp ứng.

**Đồng thuận** (*consensus*) là bài toán để các nút thống nhất một giá trị hoặc một chuỗi quyết định. Một giao thức đồng thuận thường được mô tả bằng ba thuộc tính:

- **Agreement (đồng ý):** không có hai nút đúng cùng quyết định hai giá trị khác nhau cho cùng một vị trí quyết định.
- **Validity (hợp lệ):** giá trị được quyết định phải là giá trị được một nút đề xuất theo quy tắc giao thức; giao thức không tự tạo ra một giá trị tùy ý.
- **Termination (kết thúc):** các nút đúng cuối cùng đưa ra quyết định, khi những giả định về thời gian và khả năng liên lạc của giao thức được đáp ứng.

Hai nhóm thuộc tính thường được gom thành:

- **Safety (an toàn):** điều xấu không xảy ra, chẳng hạn hai giá trị mâu thuẫn cùng được cam kết.
- **Liveness (tiến triển):** điều tốt cuối cùng xảy ra, chẳng hạn hệ thống có thể tiếp tục cam kết yêu cầu mới.

Safety và liveness phải được xem xét riêng. Khi mạng bị chia cắt, một hệ thống có thể dừng nhận ghi vì không có đủ quorum. Việc từ chối ghi làm giảm liveness trong thời gian phân vùng, nhưng có thể cần thiết để giữ safety.

| Câu hỏi | Bầu chọn leader | Đồng thuận |
|---|---|---|
| Kết quả chính | Nút điều phối hiện tại | Giá trị hoặc thứ tự thao tác đã thống nhất |
| Vấn đề cần giải quyết | Ai có quyền dẫn dắt trong nhiệm kỳ này? | Quyết định nào được xem là đã thống nhất? |
| Cơ chế thường gặp | Timeout, phiếu bầu, nhiệm kỳ, ưu tiên nút | Đề xuất, quorum, ghi nhận chấp nhận, nhật ký và quy tắc commit |
| Rủi ro nếu làm sai | Hai leader cùng hoạt động hoặc không có leader | Hai trạng thái mâu thuẫn cùng được xem là đã cam kết |

Một thuật toán bầu chọn đơn giản có thể chọn ra một nút mà không sao chép hay thống nhất dữ liệu. Ngược lại, đồng thuận có thể được xây dựng mà không duy trì một leader cố định. Trong thực tế, Raft và Multi-Paxos dùng leader để điều phối nhiều vòng quyết định, nhưng các quy tắc quorum và nhật ký mới là phần bảo vệ tính nhất quán.

## 3. Mô hình lỗi và phát hiện leader gặp sự cố

Một nút im lặng không nhất thiết đã bị hỏng. Nó có thể đang xử lý chậm, bị quá tải, bị mất gói tin hoặc chỉ bị ngăn cách bởi một phân vùng mạng. Vì thế, hệ phân tán thường không thể xác định chắc chắn một nút đã chết chỉ bằng việc không nhận được phản hồi trong một khoảng thời gian.

Các loại sự cố phổ biến gồm:

| Loại sự cố | Biểu hiện | Hệ quả |
|---|---|---|
| Crash-stop | Nút dừng và không hoạt động trở lại trong thời gian xét | Nút không còn gửi thông điệp hoặc bỏ phiếu |
| Crash-recovery | Nút dừng rồi khởi động lại | Nút có thể mất trạng thái trong RAM nhưng phục hồi trạng thái đã lưu bền vững |
| Mất hoặc trễ thông điệp | Request, response hoặc heartbeat không đến đúng hạn | Nút khác có thể nghi ngờ leader không còn hoạt động |
| Phân vùng mạng | Các nhóm nút không liên lạc được với nhau | Có thể xuất hiện nhiều nhóm tự cho rằng leader đã mất |
| Lỗi Byzantine | Nút gửi thông tin sai, mâu thuẫn hoặc cố ý gây hại | Cần mô hình và giao thức mạnh hơn crash fault |

Trong hệ thống đồng bộ, có thể đặt giới hạn trên cho thời gian truyền thông điệp và xử lý. Nhưng nhiều mạng thực tế có độ trễ biến động, nên giao thức thường dựa vào timeout để **nghi ngờ** lỗi. Timeout là tín hiệu để bắt đầu bầu chọn, không phải bằng chứng toán học rằng leader cũ đã dừng.

Nếu timeout quá ngắn, các đợt trễ mạng bình thường có thể kích hoạt bầu chọn liên tục. Nếu timeout quá dài, thời gian phát hiện leader lỗi và phục hồi sẽ tăng. Các giao thức như Raft dùng timeout bầu chọn ngẫu nhiên trong một khoảng cấu hình để giảm khả năng nhiều nút cùng bắt đầu bầu chọn một lúc.

### Vì sao mạng bất đồng bộ gây khó khăn?

Trong mô hình bất đồng bộ hoàn toàn, không có giới hạn trên đã biết cho thời gian thông điệp đến nơi. Một nút bị chậm vô hạn trong mắt các nút khác có thể trông giống một nút đã chết. Kết quả kinh điển FLP cho biết không có thuật toán đồng thuận tất định nào bảo đảm kết thúc trong mọi lịch thực thi của mô hình bất đồng bộ hoàn toàn khi có thể xảy ra ít nhất một crash fault.

Điều đó không có nghĩa đồng thuận thực tế là bất khả thi. Các hệ thống thực tế dùng giả định bổ sung như **partial synchrony**: sau một thời điểm nào đó, độ trễ mạng và xử lý sẽ nằm trong giới hạn đủ ổn định. Timeout, ngẫu nhiên hóa và retry giúp hệ thống tiến triển khi môi trường đáp ứng các giả định đó, trong khi quy tắc quorum và nhật ký bảo vệ safety.

## 4. Các thuật toán bầu chọn leader cơ bản

Trước khi xét Raft và Paxos, có thể xem hai thuật toán bầu chọn kinh điển để hiểu cách các nút phối hợp chọn một điều phối viên.

### Bully algorithm

Trong thuật toán Bully, mỗi nút có một ID duy nhất và ID lớn hơn được ưu tiên làm leader. Khi một nút nghi ngờ leader lỗi, nó gửi thông điệp `ELECTION` đến các nút có ID cao hơn:

1. Nếu không nút nào có ID cao hơn phản hồi, nút khởi tạo tự tuyên bố là leader và thông báo cho các nút khác.
2. Nếu có nút ID cao hơn phản hồi, nút đó tiếp tục tổ chức bầu chọn.
3. Cuối cùng, nút còn hoạt động có ID cao nhất được ưu tiên sẽ thông báo `COORDINATOR`.

```mermaid
sequenceDiagram
    participant N1 as Node 1
    participant N2 as Node 2
    participant N3 as Node 3
    N1->>N2: ELECTION
    N2-->>N1: OK
    N2->>N3: ELECTION
    N3-->>N2: OK
    N3->>N1: COORDINATOR
    N3->>N2: COORDINATOR
```

Ví dụ, nút 1 phát hiện leader cũ không phản hồi. Nút 2 còn hoạt động trả lời nút 1, rồi nút 2 hỏi nút 3. Nếu nút 3 cũng còn hoạt động, nó trở thành coordinator theo quy tắc ID lớn nhất.

Ưu điểm của Bully là ý tưởng đơn giản, dễ mô phỏng. Nhược điểm là số thông điệp có thể tăng nhanh khi nhiều nút cùng khởi động bầu chọn; nó dựa vào khả năng phát hiện lỗi và giả định các nút có thể liên lạc trực tiếp. Quan trọng hơn, chọn được coordinator theo ID không tự tạo ra một nhật ký sao chép an toàn và không ngăn coordinator cũ tiếp tục tác động lên tài nguyên bên ngoài.

### Ring election

Trong thuật toán vòng (*ring election*), các nút được sắp thành một vòng logic. Nút phát hiện leader lỗi gửi thông điệp bầu chọn theo chiều vòng. Các nút còn hoạt động đưa ID của mình vào thông điệp; khi thông điệp quay lại hoặc hoàn tất một vòng, hệ thống chọn ID theo quy tắc, thường là ID lớn nhất. Sau đó một thông điệp thông báo leader mới được truyền quanh vòng.

```mermaid
flowchart LR
    A[Node A] --> B[Node B]
    B --> C[Node C]
    C --> D[Node D]
    D --> A
```

Ring election có thể giảm nhu cầu mọi nút liên lạc trực tiếp với tất cả nút khác, nhưng thời gian bầu chọn phụ thuộc đường đi qua vòng và cách xử lý nút không phản hồi. Nó cũng chỉ giải quyết việc chọn coordinator. Muốn thống nhất trạng thái dữ liệu, hệ thống vẫn cần cơ chế đồng thuận hoặc một giao thức sao chép có bảo đảm tương đương.

## 5. Quorum và nguyên tắc đa số

Một **quorum** là tập con các nút đủ điều kiện để một hành động được xem là hợp lệ theo giao thức. Trong nhiều hệ thống chịu lỗi crash, quorum được chọn theo đa số (*majority*).

Với `N` nút, kích thước quorum đa số là:

\[
Q = \left\lfloor \frac{N}{2} \right\rfloor + 1
\]

Ví dụ:

| Tổng số nút | Quorum đa số | Số nút crash có thể chịu được |
|---:|---:|---:|
| 1 | 1 | 0 |
| 3 | 2 | 1 |
| 5 | 3 | 2 |
| 7 | 4 | 3 |

Với `N = 2f + 1`, quorum đa số có kích thước `f + 1`, cho phép hệ thống tiếp tục khi tối đa `f` nút crash, với giả định các nút còn lại và mạng đáp ứng điều kiện của giao thức.

Điểm quan trọng của quorum đa số là **hai quorum bất kỳ phải giao nhau ít nhất một nút**. Ví dụ, trong cụm năm nút, một quorum có ba nút. Không thể có hai tập ba nút hoàn toàn rời nhau nếu tổng cộng chỉ có năm nút. Giao điểm này giúp các quyết định đã được chấp nhận không bị một quorum khác bỏ qua, với điều kiện nút lưu giữ phiếu và trạng thái giao thức đúng quy tắc.

```mermaid
flowchart TB
    subgraph Q1[Quorum A: 3/5]
        A1[Node 1]
        A2[Node 2]
        A3[Node 3]
    end
    subgraph Q2[Quorum B: 3/5]
        B1[Node 3]
        B2[Node 4]
        B3[Node 5]
    end
    A3 --- B1
```

Quorum không có nghĩa mọi nút đều đã nhận dữ liệu. Nó có nghĩa số nút cần thiết đã tham gia theo quy tắc của giao thức. Một nút nằm ngoài quorum có thể đang chậm, mất kết nối hoặc cần đồng bộ lại sau đó.

Đa số cũng tạo ra một giới hạn có chủ ý: nếu cụm năm nút bị chia thành nhóm 2 và nhóm 3, nhóm ba có thể đạt quorum; nhóm hai không thể tự cam kết quyết định mới. Nếu cả hai nhóm đều tự nhận quyền ghi, hệ thống có nguy cơ tạo hai lịch sử mâu thuẫn.

## 6. Raft: bầu chọn leader gắn với sao chép nhật ký

Raft là một giao thức đồng thuận dựa trên leader, được thiết kế để dễ hiểu và triển khai. Nó duy trì một **replicated log** (nhật ký sao chép) có cùng thứ tự logic trên các nút. Mỗi mục nhật ký có thể đại diện cho một lệnh thay đổi trạng thái của ứng dụng.

### Trạng thái nút và term

Một nút Raft thường ở một trong ba trạng thái:

- **Follower:** nhận heartbeat và mục nhật ký từ leader; có thể bỏ phiếu cho candidate.
- **Candidate:** bắt đầu bầu chọn khi không nhận heartbeat trong thời gian quy định.
- **Leader:** nhận yêu cầu từ client, sao chép mục nhật ký tới follower và theo dõi quorum.

Mỗi vòng bầu chọn thuộc một **term** (nhiệm kỳ) tăng dần. Term đóng vai trò epoch logic: thông điệp mang term cũ có thể được nhận diện là lỗi thời. Nếu một nút thấy term mới hơn term hiện tại, nó cập nhật term và quay về follower theo quy tắc giao thức.

```mermaid
stateDiagram-v2
    [*] --> Follower
    Follower --> Candidate: Het election timeout
    Candidate --> Leader: Nhan majority vote
    Candidate --> Follower: Nhan leader / term moi
    Candidate --> Candidate: Het timeout, bat dau term moi
    Leader --> Follower: Nhan term moi hon
```

### Quy trình bầu chọn trong Raft

1. Follower không nhận heartbeat hợp lệ trước khi election timeout hết hạn.
2. Follower chuyển thành candidate, tăng term, bỏ phiếu cho chính mình và gửi `RequestVote` đến các nút khác.
3. Mỗi nút chỉ bỏ tối đa một phiếu cho mỗi term và xét điều kiện nhật ký của candidate có đủ mới hay không.
4. Candidate nhận phiếu từ đa số cụm thì trở thành leader của term đó.
5. Leader gửi heartbeat bằng thông điệp `AppendEntries` định kỳ để follower biết leader vẫn hoạt động.

Election timeout thường được chọn ngẫu nhiên trong một khoảng. Sự ngẫu nhiên làm giảm khả năng nhiều follower cùng trở thành candidate và chia phiếu lặp đi lặp lại. Nếu candidate không đạt majority trước timeout, nó có thể bắt đầu một term mới và tổ chức bầu chọn lại.

### Sao chép nhật ký và commit

Khi client gửi lệnh ghi, leader thêm lệnh vào nhật ký cục bộ và gửi mục đó đến follower bằng `AppendEntries`. Follower kiểm tra term và vị trí mục trước đó để bảo đảm các mục được nối vào đúng tiền tố nhật ký. Khi mục được lưu trên quorum, leader có thể đánh dấu mục đủ điều kiện commit theo quy tắc Raft và áp dụng lệnh vào state machine.

```mermaid
sequenceDiagram
    participant C as Client
    participant L as Leader
    participant F1 as Follower 1
    participant F2 as Follower 2
    C->>L: Command X
    L->>L: Append X to local log
    L->>F1: AppendEntries(X)
    L->>F2: AppendEntries(X)
    F1-->>L: Acknowledge
    Note over L,F2: Leader + Follower 1 = majority 2/3
    L->>L: Mark X committed (if Raft commit rule holds)
    L-->>C: Success
```

Sơ đồ giả định cụm ba nút và follower 1 đã lưu mục thành công. Trong Raft, việc đếm đa số để commit trực tiếp một mục yêu cầu mục đó thuộc term hiện tại của leader. Các mục từ term cũ được xem là đã commit gián tiếp khi một mục thuộc term hiện tại được commit theo quy tắc. Chi tiết này giúp bảo vệ an toàn khi leader thay đổi.

Raft còn có quy tắc **log matching** và điều kiện nhật ký candidate phải đủ mới khi bỏ phiếu. Nhờ đó, leader mới được bầu không thể tùy tiện ghi đè một mục đã commit trên quorum. Bầu chọn và sao chép nhật ký kết hợp để bảo vệ một lịch sử thống nhất.

### Điều gì xảy ra khi leader lỗi?

Nếu leader dừng, các follower không nhận heartbeat và sau timeout sẽ bắt đầu bầu chọn. Một candidate chỉ trở thành leader khi có majority. Leader mới kiểm tra nhật ký và tiếp tục sao chép theo quy tắc Raft. Các nút phục hồi sau phân vùng có thể nhận thông điệp từ term cao hơn, bỏ vai trò cũ và đồng bộ nhật ký với leader hiện tại.

Nếu cụm không còn majority, nó không thể bầu leader mới hợp lệ hoặc commit mục ghi mới. Điều này làm giảm khả năng phục vụ ghi nhưng ngăn một nhóm thiểu số tự tạo lịch sử riêng được xem là đã cam kết.

## 7. Paxos: đồng thuận bằng đề xuất và quorum

Paxos là họ giao thức đồng thuận kinh điển. Basic Paxos mô tả cách các nút thống nhất một giá trị; Multi-Paxos mở rộng cách tổ chức nhiều quyết định liên tiếp và thường dùng một proposer ổn định để giảm chi phí lặp lại pha chuẩn bị.

Các vai trò logic thường được mô tả là:

- **Proposer:** đề xuất một giá trị và điều phối các pha của giao thức.
- **Acceptor:** ghi nhận lời hứa và chấp nhận đề xuất theo số thứ tự (*ballot number*).
- **Learner:** tìm hiểu giá trị nào đã được chọn sau khi đủ acceptor chấp nhận.

Một vòng Basic Paxos có thể tóm tắt như sau:

1. **Prepare:** proposer chọn ballot number duy nhất và gửi `Prepare` đến các acceptor.
2. **Promise:** acceptor hứa không chấp nhận các ballot thấp hơn trong tương lai và trả lại thông tin về đề xuất cao nhất mà nó đã chấp nhận trước đó, nếu có.
3. **Accept:** nếu các phản hồi promise có đề xuất đã được accept trước đó, proposer phải chọn giá trị gắn với ballot cao nhất trong các phản hồi đó. Nếu không có acceptor nào báo đã chấp nhận giá trị, proposer có thể chọn giá trị mới của mình. Proposer gửi `Accept` cùng ballot và giá trị đã chọn.
4. **Accepted:** acceptor chấp nhận nếu lời hứa của nó chưa bị một ballot cao hơn thay thế. Khi một quorum acceptor chấp nhận cùng đề xuất, giá trị được xem là đã chọn.
5. **Learn:** learner nhận biết quyết định đã được chọn và các nút cập nhật trạng thái ứng dụng.

```mermaid
sequenceDiagram
    participant P as Proposer
    participant A1 as Acceptor 1
    participant A2 as Acceptor 2
    participant A3 as Acceptor 3
    P->>A1: Prepare(ballot 7)
    P->>A2: Prepare(ballot 7)
    P->>A3: Prepare(ballot 7)
    A1-->>P: Promise(7)
    A2-->>P: Promise(7)
    A3-->>P: Promise(7)
    P->>A1: Accept(7, value V)
    P->>A2: Accept(7, value V)
    P->>A3: Accept(7, value V)
    A1-->>P: Accepted(V)
    A2-->>P: Accepted(V)
    Note over P,A3: Quorum da chap nhan V
```

Ballot number có thứ tự toàn phần và phải được tạo sao cho các proposer không dùng cùng một số theo cách gây nhầm lẫn. Khi proposer thấy ballot cao hơn, nó phải tuân theo trạng thái đã hứa và không tiếp tục với ballot thấp hơn.

An toàn của Paxos dựa trên giao nhau của quorum và quy tắc bảo toàn giá trị đã được chấp nhận. Một proposer mới không thể chỉ chọn tùy ý giá trị của mình nếu quorum phản hồi cho biết đã có một đề xuất trước đó cần được tiếp tục.

Trong Multi-Paxos, một leader/proposer ổn định có thể thực hiện pha Prepare một lần cho một chuỗi slot, sau đó đề xuất giá trị cho các slot tiếp theo bằng pha Accept cho đến khi có thay đổi leader hoặc điều kiện giao thức yêu cầu chuẩn bị lại. Cách này giảm số vòng trao đổi cho mỗi quyết định. Raft và Multi-Paxos khác nhau về cách tổ chức term, log và điều kiện bầu chọn, dù cả hai đều dùng quorum để đạt đồng thuận chịu lỗi crash.

## 8. Split-brain, epoch và fencing token

**Split-brain** xảy ra khi hai nhóm hoặc hai nút cùng tin rằng mình có quyền điều phối và cùng tác động lên một tài nguyên. Tình huống có thể xuất hiện khi leader cũ bị tách khỏi quorum nhưng vẫn liên lạc được với một số client hoặc hệ thống bên ngoài.

Ví dụ, cụm năm nút bị chia thành nhóm ba và nhóm hai. Nhóm ba có thể bầu leader mới theo giao thức quorum. Nhưng leader cũ ở nhóm hai có thể chưa biết mình đã mất quyền và tiếp tục gửi lệnh đến một thiết bị lưu trữ dùng chung. Nếu thiết bị lưu trữ chấp nhận cả lệnh của leader cũ và leader mới, dữ liệu có thể bị ghi đè hoặc hỏng.

Term hoặc epoch giúp các nút nhận biết thông điệp cũ, nhưng tài nguyên bên ngoài chỉ được bảo vệ nếu nó cũng kiểm tra quyền sở hữu hiện tại. Một cơ chế thường dùng là **fencing token**:

1. Mỗi lần cấp quyền leader mới, hệ thống tạo một token tăng đơn điệu, ví dụ 41 rồi 42.
2. Leader gửi token cùng mỗi thao tác đến tài nguyên được bảo vệ.
3. Tài nguyên lưu token lớn nhất đã chấp nhận.
4. Nếu nhận thao tác có token nhỏ hơn token đã ghi nhận, tài nguyên từ chối thao tác đó.

```mermaid
sequenceDiagram
    participant Old as Leader cu (token 41)
    participant New as Leader moi (token 42)
    participant R as Shared Storage
    New->>R: Write(data, token 42)
    R-->>New: Accept, current token = 42
    Old->>R: Write(stale data, token 41)
    R-->>Old: Reject stale token
```

Fencing token chỉ hiệu quả nếu token được cấp theo thứ tự đáng tin cậy và chính tài nguyên đích kiểm tra token trước khi thực hiện tác dụng phụ. Chỉ thêm số epoch vào log ứng dụng nhưng không có thành phần nào từ chối lệnh cũ thì chưa ngăn được split-brain ở hệ thống bên ngoài.

Một số hệ thống dùng **lease** (quyền sở hữu có thời hạn) để giới hạn thời gian leader được phép điều phối. Lease cần giả định rõ về độ lệch đồng hồ, độ trễ và cách gia hạn. Nếu đồng hồ không đáp ứng giới hạn hoặc nút bị dừng lâu rồi hoạt động lại, leader cũ có thể tưởng lease vẫn còn hiệu lực. Vì vậy, fencing token thường là lớp bảo vệ bổ sung hữu ích khi thao tác với tài nguyên ngoài giao thức đồng thuận.

## 9. Phân vùng mạng và đánh đổi giữa tiến triển với an toàn

Khi mạng bị chia thành hai nhóm, các nút trong mỗi nhóm có thể vẫn liên lạc được nội bộ nhưng không trao đổi được với nhóm kia. Một giao thức đồng thuận dựa trên quorum đa số chỉ cho phép nhóm có đủ quorum tiếp tục commit quyết định mới.

Với cụm năm nút:

- Nhóm A có ba nút: có thể bầu leader và tiếp tục commit nếu các điều kiện khác được đáp ứng.
- Nhóm B có hai nút: không đủ majority, nên không được commit ghi mới.
- Khi mạng hồi phục, các nút nhóm B liên lạc với leader hợp lệ và đồng bộ trạng thái theo giao thức.

Hệ thống có thể tiếp tục phục vụ một số thao tác đọc ở nhóm thiếu quorum nếu chính sách nhất quán cho phép, nhưng cần phân biệt rõ dữ liệu đọc có thể cũ hay không. Đọc từ follower chưa theo kịp leader có thể trả về trạng thái cũ; đọc tuyến tính (*linearizable read*) cần cơ chế bảo đảm rằng kết quả phản ánh một thứ tự nhất quán với các thao tác đã commit.

Không nên diễn giải “đa số tiếp tục, thiểu số dừng” như một quy tắc chung cho mọi ứng dụng. Đây là hành vi của các giao thức quorum cụ thể với cấu hình membership đã biết. Hệ thống có thể chọn chính sách khác cho dữ liệu tạm thời hoặc dịch vụ ưu tiên tính sẵn sàng, nhưng phải nói rõ mức nhất quán và khả năng xung đột khi hợp nhất dữ liệu.

## 10. Giới hạn crash fault và Byzantine fault

Raft và các dạng Paxos thông dụng giả định nút có thể crash, khởi động lại, chậm hoặc mất thông điệp, nhưng không cố ý nói dối hay gửi các thông điệp mâu thuẫn theo cách tùy ý. Đây là mô hình **crash fault**.

Nếu nút có thể bị xâm nhập, gửi hai giá trị khác nhau cho hai nhóm, giả mạo thông điệp hoặc cố tình phá hoại, hệ thống phải xét mô hình **Byzantine fault**. Các giao thức BFT (*Byzantine Fault Tolerance*) cần cơ chế xác thực, kiểm tra và quorum khác. Trong một số mô hình BFT kinh điển, để chịu được `f` nút Byzantine cần ít nhất `3f + 1` nút và quorum được thiết kế để giao nhau đủ mạnh. Con số này phụ thuộc giả định về đồng bộ, chữ ký, xác thực và mô hình đối thủ; không thể áp dụng máy móc cho mọi giao thức.

Vì vậy, không nên chọn Raft/Paxos chỉ dựa trên việc có “đa số nút còn sống” nếu môi trường yêu cầu chịu được node độc hại. Cần xác định trước hệ thống đang bảo vệ trước crash, lỗi phần cứng, lỗi vận hành hay đối thủ chủ động.

## 11. Cấu hình và vận hành cụm leader-based

Một giao thức đúng vẫn có thể hoạt động kém nếu cấu hình timeout, mạng và lưu trữ không phù hợp. Khi triển khai, cần quan sát:

- **Leader changes:** số lần đổi leader, term tăng nhanh bất thường và thời gian bầu chọn.
- **Quorum health:** số nút đang tham gia, số follower có thể xác nhận và khoảng thời gian mất quorum.
- **Replication lag:** độ trễ follower so với leader, số mục nhật ký chưa sao chép và chưa commit.
- **Commit latency:** thời gian từ khi nhận lệnh đến khi lệnh được commit và phản hồi client.
- **Disk latency:** thời gian ghi bền vững nhật ký; lưu trữ chậm có thể làm follower bỏ heartbeat hoặc leader chậm commit.
- **Network RTT/loss:** độ trễ, mất gói và bất đối xứng giữa các nút.
- **Election timeout:** cần đủ lớn so với độ trễ bình thường và biến động mạng, nhưng không quá lớn khiến phục hồi chậm.

Các thực hành quan trọng:

1. Dùng số nút lẻ phổ biến như 3 hoặc 5 cho cụm quorum đa số; tăng số nút cần cân nhắc chi phí sao chép và vận hành.
2. Phân bố nút qua các miền lỗi độc lập, chẳng hạn máy chủ hoặc vùng sẵn sàng khác nhau, để một sự cố đơn không làm mất quorum.
3. Lưu bền vững trạng thái giao thức quan trọng như term, phiếu đã bỏ và nhật ký theo yêu cầu của giao thức trước khi xác nhận.
4. Không tự ý xóa hoặc sửa nhật ký của một nút để “làm cho nó giống leader”; dùng cơ chế snapshot và đồng bộ chính thức.
5. Thay đổi membership theo quy trình hỗ trợ chuyển cấu hình an toàn. Với Raft, joint consensus là một cách phổ biến để tránh khoảng thời gian hai cấu hình không giao nhau.
6. Kiểm thử các tình huống crash, phân vùng mạng, trễ đĩa, mất gói và khởi động lại trong môi trường thử nghiệm trước khi đưa vào vận hành.
7. Gắn mã yêu cầu và term/epoch vào log để truy vết quyết định và nhận biết thao tác từ leader cũ.

Không nên điều chỉnh timeout chỉ để giảm số lần bầu chọn khi chưa xác định nguyên nhân. Nếu follower bị chậm vì ghi đĩa hoặc CPU quá tải, tăng timeout có thể che dấu triệu chứng mà không giải quyết nút thắt.

## 12. Ví dụ: cụm năm nút xử lý một lần ghi

Giả sử cụm có các nút A, B, C, D và E. Quorum đa số là ba. A hiện là leader ở term 8.

1. Client gửi lệnh `set balance = 500` đến A.
2. A thêm lệnh vào log và gửi mục đó cho B, C, D, E.
3. A nhận xác nhận từ B và C. Khi xét cả A, B, C, cụm đã có ba bản sao và đạt quorum.
4. Theo quy tắc commit của giao thức, A đánh dấu mục đủ điều kiện commit và áp dụng lệnh vào state machine.
5. A phản hồi thành công cho client; các follower còn lại có thể nhận cập nhật commit trong heartbeat hoặc lần trao đổi tiếp theo.

Giả sử ngay sau đó A bị crash. B, C, D và E không nhận heartbeat. Sau timeout, một follower có log đủ mới bắt đầu term 9 và xin phiếu. Candidate chỉ trở thành leader nếu nhận được đa số phiếu. Nhật ký đã commit trên quorum không được phép biến mất khi leader mới được bầu; các quy tắc log và bỏ phiếu giúp bảo vệ điều này.

Nếu mạng chia thành nhóm `{A, B}` và `{C, D, E}`, nhóm ba có thể bầu leader mới và tiếp tục commit. A ở nhóm hai có thể chưa biết mình đã mất quyền. Khi A gửi lệnh tới tài nguyên ngoài cụm, hệ thống tích hợp cần dùng term hoặc fencing token để từ chối thao tác lỗi thời. Khi mạng nối lại, A phải nhận term mới và đồng bộ log theo giao thức.

## 13. Tự kiểm tra

**Tình huống 1:** Một nút có ID lớn nhất được thuật toán Bully chọn làm leader. Điều đó có chứng minh dữ liệu trên nút này là bản sao mới nhất và an toàn không?

Không. Bully chọn coordinator theo ID và thông tin phản hồi; nó không tự bảo đảm nhật ký đã được sao chép hoặc quyết định đã được quorum commit. Hệ thống cần cơ chế đồng thuận/sao chép dữ liệu riêng.

**Tình huống 2:** Trong cụm năm nút, chỉ hai nút còn liên lạc được với nhau. Hai nút đó có thể commit ghi mới theo quorum đa số không?

Không. Quorum đa số của năm là ba. Nhóm hai có thể tiếp tục một số công việc cục bộ theo chính sách, nhưng không thể tuyên bố quyết định mới đã được commit bởi giao thức majority.

**Tình huống 3:** Vì sao Raft dùng election timeout ngẫu nhiên?

Để giảm khả năng nhiều follower cùng hết timeout, cùng trở thành candidate và chia phiếu. Sự ngẫu nhiên giúp một candidate có cơ hội nhận majority nhanh hơn.

**Tình huống 4:** Một candidate nhận majority phiếu. Nó đã có thể trả mọi yêu cầu ghi thành công ngay chưa?

Chưa. Nó trở thành leader, nhưng mỗi lệnh ghi vẫn phải được sao chép và commit theo quy tắc nhật ký/quorum của Raft. Bầu chọn leader không đồng nghĩa mọi lệnh mới đã được đồng thuận.

**Tình huống 5:** Leader cũ bị phân vùng mạng nhưng vẫn gửi lệnh tới một thiết bị lưu trữ dùng chung. Cách nào giúp thiết bị từ chối lệnh lỗi thời?

Fencing token tăng đơn điệu, được thiết bị lưu trữ kiểm tra trước khi thực hiện lệnh. Khi đã chấp nhận token mới hơn, thiết bị từ chối mọi thao tác mang token cũ.

**Tình huống 6:** Raft có chịu được một nút cố ý gửi thông điệp mâu thuẫn để phá hoại không?

Không theo mô hình lỗi chuẩn của Raft. Raft chịu crash fault và một số lỗi liên lạc, không phải Byzantine fault. Môi trường có nút độc hại cần giao thức BFT và giả định bảo mật tương ứng.

## Kết luận

Bầu chọn leader giúp hệ phân tán chọn nút điều phối, còn đồng thuận bảo đảm các nút thống nhất giá trị hoặc thứ tự thao tác đã cam kết. Timeout và heartbeat giúp phát hiện nghi ngờ lỗi; quorum, term, quy tắc nhật ký và điều kiện commit bảo vệ safety khi leader thay đổi hoặc mạng bị chia cắt. Raft và Paxos là hai cách tổ chức đồng thuận phổ biến dựa trên quorum. Khi tích hợp với tài nguyên bên ngoài, fencing token giúp ngăn leader cũ tiếp tục tác động sau khi mất quyền. Thiết kế đúng cần xác định mô hình lỗi, giới hạn quorum, chính sách đọc/ghi và cách quan sát phục hồi trước khi triển khai.
