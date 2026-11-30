# Đồng thuận, bầu chọn nút dẫn đầu và trật tự cập nhật

Giả sử một nền tảng học tập có ba máy chủ lưu trạng thái đăng ký lớp. Học viên A và B đồng thời xin **chỗ cuối cùng**. Một máy chủ mất kết nối, một máy chủ khởi động lại, còn máy chủ thứ ba vẫn nhận yêu cầu. Làm sao hệ thống xác định **ai được đăng ký**, tránh hai máy chủ cùng cấp chỗ và bảo đảm máy chủ mới lên không làm mất các thay đổi đã xác nhận?

Trong một chương trình chạy trên một máy, có thể sử dụng khóa, transaction và một trình tự lệnh. Trong **hệ thống phân tán**, các máy có bộ nhớ riêng, trao đổi qua mạng có thể chậm/mất gói, và không có đồng hồ vật lý toàn cục bảo đảm mọi máy nhìn các sự kiện theo cùng thứ tự. Khi máy chủ hiện tại biến mất, những máy còn lại còn phải xác định ai có quyền điều phối **dòng cập nhật tiếp theo**.

**Đồng thuận phân tán (*distributed consensus*)** giúp một nhóm nút đi đến quyết định nhất quán về một giá trị hoặc một chuỗi quyết định, trong mô hình lỗi đã xác định. Các thuật toán như **Raft** và họ **Paxos** dùng cơ chế **quorum, nhiệm kỳ/phiên, biểu quyết và nhật ký** để xây dựng một *replicated state machine*: nhiều bản sao có thể áp dụng **cùng một dãy lệnh theo cùng thứ tự**.

Bài thuộc chương **Hệ thống phân tán**, nằm trong module **COMPUTER_SCIENCE_FUNDAMENTALS**. Định hướng module là xây dựng nền tảng khoa học máy tính từ tư duy tính toán, biểu diễn thông tin, logic, thuật toán, cấu trúc dữ liệu và độ phức tạp, đồng thời kết nối với hệ điều hành, mạng, cơ sở dữ liệu và những bài toán thực tế. Bài dùng sơ đồ, lịch sự kiện, phép tính quorum, Python minh họa và tình huống nền tảng học tập. **Các ví dụ Python là mô hình giáo khoa, không phải một thư viện Raft/Paxos đủ an toàn cho triển khai thực.**

## 1. Mục tiêu học tập

Sau bài, người học có thể:

1. Giải thích vì sao **nhân bản dữ liệu** không tự bảo đảm các bản sao có cùng nội dung và cùng thứ tự cập nhật.
2. Phân biệt **consensus, leader election, leader lease, replication, commit, apply và client acknowledgement**.
3. Nêu rõ mô hình nút, thông điệp, phân hoạch mạng, lỗi dừng/crash–recovery và giới hạn của giả thiết **crash fault**.
4. Phân tích thuộc tính **safety, liveness**, tính nhất quán tiền tố log và vì sao đa số nút lại quan trọng.
5. Tính quorum đa số cho N nút và số lỗi nút có thể chịu trong cấu hình `2f+1`.
6. Mô tả Raft ở mức khái niệm qua **follower, candidate, leader, term, election timer và voting**.
7. Giải thích các điều kiện **log up-to-date**, **AppendEntries**, kiểm tra `prevLogIndex`/`prevLogTerm`, và **commitIndex**.
8. Phân biệt **entry đã nhận**, **đã lưu bền**, **đã commit**, **đã apply** và **đã phản hồi client**.
9. Hiểu vì sao leader cũ, mạng chia đôi, tin nhắn trễ và restart cần **term/fencing**.
10. So sánh **thứ tự tổng**, **thứ tự nhân quả**, đồng hồ Lamport, linearizability, serializability và tính nhất quán của phép đọc.
11. Nhận diện giới hạn **FLP**, lựa chọn nhất quán/sẵn sàng khi partition, và khác biệt giữa đồng thuận với giao dịch xuyên shard.
12. Biết cách tiếp cận **reconfiguration, snapshot, compaction, idempotency, backpressure và kiểm thử lỗi**.

## 2. Bản sao dữ liệu chưa đủ để có một kết quả duy nhất

Giả sử ba máy A, B, C cùng lưu:

```text
course_id = 42
capacity = 30
enrolled = 29
```

Hai request tới hai nút khác nhau:

```text
Client X --> A: "Đăng ký 1 chỗ"
Client Y --> B: "Đăng ký 1 chỗ"

A đọc enrolled=29 -> ghi 30, trả thành công.
B đọc enrolled=29 -> ghi 30, trả thành công.
C chưa nhận được một trong hai cập nhật.
```

Nếu mỗi nút tự quyết định theo bản sao của mình, cả X và Y có thể nhận xác nhận **cùng một chỗ**. Sau đó sao chép các giá trị `enrolled=30` về C không tự khôi phục việc **ai thực sự có quyền đăng ký**.

### 2.1. Cần thống nhất lệnh, không chỉ thống nhất giá trị cuối

Một thiết kế replicated state machine không chỉ hỏi “giá trị `enrolled` hiện là bao nhiêu?” mà hỏi:

1. Lệnh `Enroll(X)` hay `Enroll(Y)` được chấp nhận trước?
2. Lệnh nào được **commit** trong một thứ tự chung?
3. Khi áp dụng theo thứ tự đó, lệnh thứ hai có phải nhận `FULL`?
4. Mọi bản sao có thể **replay** cùng thứ tự để được kết quả như nhau không?

Một thuật toán đồng thuận cho **thứ tự lệnh** là một thành phần quan trọng. Nhưng trạng thái “không vượt capacity” còn cần **hàm áp dụng lệnh đúng và bất biến nghiệp vụ rõ ràng**.

### 2.2. Đồng thuận khác đồng bộ file

`rsync`, sao lưu file, gửi sự kiện bất đồng bộ hoặc copy một bảng theo chu kỳ có thể đưa dữ liệu giữa máy, nhưng **không tự chọn thứ tự duy nhất giữa hai thao tác cạnh tranh**.

Đồng thuận nhắm vào việc quyết định một giá trị/log theo giao thức. Cơ chế replication truyền trạng thái, cơ chế lưu bền giữ dữ liệu qua restart, còn ứng dụng phải bảo đảm **mỗi lệnh được diễn giải chính xác**.

## 3. Mô hình hệ thống: nút, mạng, lỗi

Trước khi phát biểu “thuật toán bảo đảm điều gì”, phải xác định **mô hình lỗi**.

### 3.1. Nút

Một nút (*node*) thường gồm một process và trạng thái trên bộ nhớ/đĩa. Một nút có thể:

- Đang hoạt động và gửi/nhận message.
- Chậm hoặc treo một phần.
- **Crash**: dừng hoạt động.
- **Restart**: lên lại từ dữ liệu bền được lưu.
- Mất kết nối với một phần hoặc toàn bộ những nút khác.

Trong mô hình **crash-fault**, nút được giả định không cố tình gửi message gian dối trái giao thức. Đây **không** phải mô hình Byzantine, nơi nút có thể gửi thông tin mâu thuẫn/độc hại.

### 3.2. Mạng

Thông điệp có thể:

- Trễ lâu hoặc đến với thứ tự khác.
- Bị rơi, cần gửi lại.
- Bị lặp do retry.
- Đến sau khi người gửi đã mất vai trò leader.
- Đi được theo hướng A→B nhưng không đi được B→A trong một khoảng.

**Không có phản hồi** không chứng minh bên kia đã chết: cũng có thể do packet loss, network partition, overload hoặc timeout quá ngắn.

### 3.3. Đồng hồ và timeout

Đồng hồ vật lý giữa máy có thể lệch nhau; độ trễ mạng không luôn có cận biết trước. Raft dùng **election timeout** để phát hiện *nghi ngờ* leader không còn liên lạc được và khởi động bầu cử, không phải để chứng minh leader đã crash.

Đồng bộ đồng hồ **không phải điều kiện để chọn duy nhất leader theo lập luận an toàn dựa trên term/quorum** trong Raft cơ bản. Nhưng các biến thể dùng **lease** có thể cần giả thiết thời gian bổ sung.

### 3.4. Lỗi ổ đĩa và mất trạng thái bền

Nếu nút crash nhưng còn dữ liệu bền cần thiết, nó có thể phục hồi. Nếu đĩa bị mất trắng hoặc ghi dở, cần quy trình **repair/replacement**. Tính an toàn của thuật toán giả định những trường được yêu cầu lưu bền (như `currentTerm`, `votedFor`, log) được giữ đúng qua restart theo giao thức.

### 3.5. Một bảng phạm vi

| Vấn đề | Raft theo mô hình chuẩn xử lý? | Điều kiện/giới hạn |
| --- | --- | --- |
| Một nút crash rồi khởi động lại | Có, trong phạm vi crash–recovery | Persistent state bền và phục hồi đúng |
| Một số message trễ hoặc mất | Có về safety; progress phụ thuộc mạng | Retry, timer và kết nối về sau đủ ổn định |
| Network partition | Safety cần giữ; một partition có thể mất khả năng ghi | Cần quorum để commit |
| Nút gửi hai log bịa khác nhau có chủ đích | Không theo crash-fault Raft thông thường | Cần giao thức/chính sách Byzantine khác |
| Tất cả bản sao mất dữ liệu bền | Không bảo đảm khôi phục dữ liệu đã mất vật lý | Backup/DR, storage durability |
| Bug trong hàm xử lý lệnh | Không tự chữa | State machine đúng, deterministic, kiểm thử |
| Client gửi lại request sau timeout | Không tự ngăn tác động trùng | Request ID/dedup/idempotency |

## 4. Hai họ thuộc tính: safety và liveness

Phân tích đồng thuận phải phân biệt:

- **Safety:** “điều xấu không bao giờ xảy ra”, ví dụ **hai quyết định đã commit không mâu thuẫn ở cùng một vị trí log**.
- **Liveness:** “điều tốt cuối cùng sẽ xảy ra”, ví dụ một đề xuất hợp lệ cuối cùng được quyết định khi điều kiện liên lạc và tài nguyên cho phép.

### 4.1. Safety không nên phụ thuộc vào network nhanh

Một thuật toán đồng thuận đúng phải tránh commit hai lịch xung đột dù:

- Mạng chậm hơn dự kiến.
- Có election cạnh tranh.
- Message cũ tới trễ.
- Leader cũ không biết nó đã mất quyền.

Nhiều giao thức ưu tiên **từ chối hoặc chờ** khi không có đủ bằng chứng, thay vì commit một quyết định không an toàn.

### 4.2. Liveness cần giả thiết tiến triển

Trong mạng hoàn toàn bất đồng bộ với khả năng crash, không thể kỳ vọng một thuật toán đồng thuận xác định luôn quyết định trong **mọi** lịch đối kháng (liên hệ định lý FLP ở phần sau). Giao thức thực dùng timeout, randomness và giả thiết mạng đủ ổn định trong những khoảng thời gian để đạt tiến triển.

### 4.3. Safety không có nghĩa dữ liệu luôn truy cập được

Một nhóm 5 nút chỉ còn liên lạc 2 nút có thể không đủ quorum để ghi tiếp, dù hai nút vẫn chạy tốt và lưu dữ liệu cũ. **Không ghi tiếp** khi không có quorum là một hành vi bảo vệ safety, không phải bằng chứng thuật toán mất tính đúng.

## 5. Đồng thuận trên một giá trị và trên chuỗi lệnh

**Consensus một lần (single-decree)**: các nút đề xuất một giá trị, cố đưa tới một quyết định duy nhất.

**Replicated log / multi-decree consensus**: sử dụng nhiều quyết định có thứ tự để tạo dãy:

```text
Log index   1            2            3             4
Command     Create(42)   Enroll(X)    Enroll(Y)     Cancel(X)
```

Từng entry có **vị trí log**; trạng thái được tính bằng cách áp dụng các entry **đã commit** theo đúng thứ tự.

### 5.1. State machine replication

```mermaid
flowchart LR
    CL["Client requests"] --> L["Leader: đề xuất log"]
    L --> R1["Replica A"]
    L --> R2["Replica B"]
    L --> R3["Replica C"]
    R1 --> S1["State machine A"]
    R2 --> S2["State machine B"]
    R3 --> S3["State machine C"]
```

Sơ đồ nhấn mạnh **log commit là đầu vào**; không phải mọi replica nhận lệnh đều được apply ngay trước commit. Mỗi state machine phải dùng **cùng logic deterministic** đối với cùng chuỗi lệnh và cùng trạng thái ban đầu.

### 5.2. Deterministic là yêu cầu quan trọng

Nếu lệnh là `AwardPoints(student, +5)`, các nút có thể áp dụng như nhau. Nếu lệnh là `AwardPoints(student, random())` hoặc `AssignSeat(now(), random())` với random/time tự gọi **tại từng replica**, các bản sao có thể lệch state dù log giống nhau.

Giải pháp có thể là đưa **giá trị đã xác định** vào lệnh đã được thống nhất, chẳng hạn `AssignSeat(student, seat_id=27)`. Các đầu vào ảnh hưởng kết quả phải cùng nhau được quyết định, thay vì mỗi replica tự đọc clock hay dịch vụ ngoài.

### 5.3. Không tự tạo side effect khi replay

Một lệnh đã commit có thể được apply lại từ log hoặc snapshot trong quá trình phục hồi. Nếu khi apply lệnh lại **gửi email** hoặc **trừ tiền qua dịch vụ ngoài**, tác động có thể trùng. State machine nên quản lý **state và ý định side effect** bằng cơ chế idempotency/outbox phù hợp.

## 6. Quorum: vì sao “đa số” tạo giao nhau?

Giả sử nhóm có N **voter** với trọng số ngang nhau. Một **majority quorum** có kích thước:

\[
q=\left\lfloor\frac{N}{2}\right\rfloor+1.
\]

Ví dụ:

| Số voter N | Quorum q | Có thể mất tối đa N−q voter mà vẫn đủ quorum |
| ---: | ---: | ---: |
| 1 | 1 | 0 |
| 2 | 2 | 0 |
| 3 | 2 | 1 |
| 4 | 3 | 1 |
| 5 | 3 | 2 |
| 6 | 4 | 2 |
| 7 | 4 | 3 |
| 9 | 5 | 4 |

Với cấu hình lẻ `N=2f+1`, đa số là `f+1`; hệ có thể chịu tối đa **f voter không khả dụng**, nếu các nút còn lại **có thể giao tiếp và lưu bền theo yêu cầu**.

### 6.1. Chứng minh giao nhau

Với hai tập quorum `Q_1` và `Q_2` trên cùng N voter:

\[
|Q_1|>|V|/2,\qquad |Q_2|>|V|/2.
\]

Nếu không giao nhau, tổng kích thước ít nhất `|Q_1|+|Q_2|>N`, mâu thuẫn với hai tập đều nằm trong N voter. Do đó:

\[
Q_1\cap Q_2\ne\varnothing.
\]

Giao nhau tạo nền tảng để ràng buộc **quyết định sau biết về quyết định trước** thông qua metadata, vote và log rules. **Quorum giao nhau một mình chưa đủ**: protocol phải sử dụng thông tin từ phần giao đúng cách mới bảo đảm safety.

### 6.2. Vì sao 4 voter không chịu nhiều lỗi hơn 3 voter?

Với 3 voter cần 2, mất 1 còn 2. Với 4 voter cần 3, mất 1 còn 3. Mất 2 thì cấu hình 4 chỉ còn 2, **không đủ quorum**.

**Tăng số voter chẵn không tự tăng failure tolerance so với số lẻ ngay trước đó**, nhưng tăng nhu cầu network/storage/quản lý.

### 6.3. Quorum không chỉ là “số phản hồi bất kỳ”

Một quorum dùng để **bầu leader**, một quorum dùng để **replicate entry** có thể có yêu cầu về **term, log freshness, record được lưu bền và membership hợp lệ**. Đếm được ba HTTP 200 từ ba máy không có nghĩa có bằng chứng commit của Raft.

## 7. Mạng phân hoạch và nhóm đa số

Với năm nút `A,B,C,D,E`, mạng tách:

```text
Partition 1: A -- B -- C       (3/5)

Partition 2: D -- E            (2/5)
```

Nhóm ba nút **có thể** đạt quorum để bầu leader và commit entries theo rules. Nhóm hai nút không đủ quorum nên **không được commit log mới** với cấu hình năm voter cố định.

### 7.1. Nút thiểu số không nhất thiết biết mình là thiểu số

D và E có thể vẫn nghĩ A/B/C đã chết, khởi động election hoặc nhận yêu cầu client. Nhưng không đủ vote, chúng không thể hoàn thành election/commit theo protocol.

### 7.2. Khi mạng nối lại

Các nút nhận term/log thông tin mới và giao thức reconciliation đưa log về trạng thái hợp lệ. Các entry **chưa commit** trên leader cũ có thể bị thay thế để khớp log đã quyết định. **Không được hứa trước với client rằng entry chưa commit đã có hiệu lực bền vững**.

### 7.3. Thiểu số có thể phục vụ đọc không?

Nó có thể trả dữ liệu **cũ** nếu ứng dụng cho phép stale reads, nhưng không thể tùy tiện khẳng định **linearizable read** chỉ vì bản sao còn dữ liệu. Hợp đồng API phải làm rõ đọc mới nhất, đọc theo phiên hay đọc eventual/stale.

### 7.4. Quorum và availability

Khi partition xảy ra, thiết kế ưu tiên tính nhất quán mạnh có thể **từ chối thao tác ghi** ở nhóm thiểu số. Đây là một ví dụ cụ thể về đánh đổi giữa safety/consistency và khả dụng theo từng phân hoạch.

## 8. Bầu chọn leader không phải toàn bộ bài toán consensus

**Leader election** chọn một nút làm nơi đề xuất/cộng tác điều phối lệnh. Nhưng chỉ gọi một nút là “leader” chưa giải quyết:

- Cách ngăn hai leader **cùng commit** những lệnh khác nhau.
- Cách bảo đảm leader mới **không mất các entry đã commit**.
- Cách xử lý leader cũ gửi message trễ.
- Cách lưu bền vote và log qua restart.
- Cách cho client đọc thấy state đúng.

### 8.1. “Một leader mỗi term” khác “một người tưởng mình là leader”

Trong Raft, một nút có thể tin nó vẫn là leader term 5 do mất mạng, trong khi đa số đã bầu leader term 6. **Tại thời điểm thực tế có thể có hai nút tự nhận vai trò leader của các term khác nhau**, nhưng quy tắc term/quorum/log không cho phép chúng cùng commit hai quyết định xung đột như nhau.

### 8.2. Leader cũ phải bị fencing

Raft có thể từ chối RPC có **term cũ** trong nhóm. Tuy nhiên, một leader cũ nếu còn giữ quyền gọi **hệ thống ngoài protocol** (ví dụ gửi lệnh trực tiếp tới storage/thiết bị) cần cơ chế **fencing token** hoặc xác thực quyền điều phối tại chính hệ ngoài đó. Chỉ timeout leader ở phần mềm không đủ bảo vệ những side effect vượt ngoài log.

### 8.3. Một leader được bầu nhờ heartbeat không phải nguồn chân lý duy nhất

Leader có thể dừng giữa chừng; quyền quyết định cần dựa trên **quorum đã xác nhận và những quy tắc persistence**. Không lấy dấu “leader alive” hay một record leader trên cache làm bằng chứng rằng mọi cập nhật trước đó đã commit.

## 9. Raft: các vai trò và term

Raft là thuật toán đồng thuận thiết kế cho **replicated log** trong mô hình crash fault, thường được giảng qua ba vai trò:

- **Follower:** theo dõi leader, xử lý RPC và chưa chủ động phát động lệnh mới.
- **Candidate:** khởi động election khi nghi leader không còn, xin phiếu.
- **Leader:** tiếp nhận đề xuất, nhân bản log và điều phối commit/apply.

Mỗi nút có một **currentTerm**, tăng qua các đợt bầu cử. Term là **số thế hệ logic**, không phải timestamp và không phụ thuộc vào việc đồng hồ hai nút trùng nhau.

### 9.1. Trạng thái bền và trạng thái bay hơi

Một cách phân loại theo Raft cơ bản:

| Loại | Trạng thái | Mục đích |
| --- | --- | --- |
| Bền trên mọi nút | `currentTerm` | Nhớ term mới nhất đã thấy |
| Bền trên mọi nút | `votedFor` | Hạn chế phiếu bầu trong một term |
| Bền trên mọi nút | `log[]` | Chứa entry theo index và term |
| Bay hơi trên mọi nút | `commitIndex` | Index cao nhất được biết là committed |
| Bay hơi trên mọi nút | `lastApplied` | Index cao nhất đã áp vào state machine |
| Bay hơi trên leader | `nextIndex[follower]` | Vị trí log tiếp theo định gửi cho follower |
| Bay hơi trên leader | `matchIndex[follower]` | Index cao nhất leader biết follower đã sao chép khớp |

**Lưu ý:** những triển khai thực có thể persist thêm metadata/snapshot, và state machine đã apply cần cơ chế snapshot/khôi phục tương ứng. Bảng mô tả **khung cơ bản**, không phải schema đủ cho một hệ triển khai an toàn.

### 9.2. Entry có index, term và command

```text
Index:      1        2        3        4
Term:       1        1        2        2
Command:   C1       C2       C3       C4
```

**Log index** là vị trí trong dãy; **term của entry** ghi term của leader khi thêm entry. Hai khái niệm này **không giống** đồng hồ vật lý hay ID request do client tạo.

### 9.3. Follower thấy term mới hơn

Khi nhận message có term cao hơn `currentTerm`, nút cập nhật term bền, bỏ vai trò leader/candidate nếu đang giữ, và xử lý message theo quy tắc protocol. Message với **term cũ hơn** bị từ chối theo rules; không để RPC trễ của leader cũ ghi đè điều kiện của thế hệ mới.

## 10. Chu kỳ bầu cử leader trong Raft

Một election phổ biến:

```mermaid
sequenceDiagram
    participant A as Node A (candidate)
    participant B as Node B (follower)
    participant C as Node C (follower)
    Note over A: Election timeout
    Note over A: Tăng currentTerm, vote cho mình
    A->>B: RequestVote(term=5, lastLogIndex, lastLogTerm)
    A->>C: RequestVote(term=5, lastLogIndex, lastLogTerm)
    B-->>A: voteGranted=true
    Note over A: 2/3 phiếu gồm self-vote
    Note over A: Trở thành leader term 5
    A->>B: AppendEntries(term=5, heartbeat)
    A->>C: AppendEntries(term=5, heartbeat)
```

### 10.1. Follower chờ heartbeat

Leader thường gửi `AppendEntries` rỗng hoặc có entries định kỳ. Follower có thể **reset election timer theo những sự kiện hợp lệ mà giao thức chỉ định**, chẳng hạn nhận AppendEntries từ leader hợp lệ hay cấp vote. Không nên để **message giả, message term cũ hoặc mọi RPC bất kỳ** vô điều kiện kéo dài timer.

### 10.2. Candidate tự bỏ một phiếu

Khi hết election timeout, follower chuyển thành candidate, tăng `currentTerm`, **vote cho chính mình**, persist `currentTerm/votedFor` và gửi `RequestVote` cho các voter khác.

### 10.3. Đạt majority

Với ba voter, candidate cần **2 phiếu**, có thể gồm phiếu của chính mình. Nếu nhận đủ phiếu trong **cùng term** và không bị thông tin term mới hơn làm mất tư cách, nó trở thành leader của term ấy.

### 10.4. Split vote

Với nhiều candidate đồng thời, phiếu có thể chia đều nên **chưa có leader**. Sau timeout được **randomize**, các nút có thể thử election term mới. Randomization giúp giảm khả năng các candidate liên tục bắt đầu cùng lúc, nhưng không chứng minh tiến triển có deadline cố định trong mọi lịch mạng.

### 10.5. Vì sao một term không có hai leader được bầu hợp lệ?

Raft giới hạn mỗi voter **chỉ bỏ phiếu cho tối đa một candidate trong một term** và lưu `votedFor` bền qua restart. Hai candidate khác nhau cùng lấy majority trong một term sẽ đòi hai quorum giao nhau; nút thuộc giao phải bỏ phiếu hai lần, mâu thuẫn quy tắc.

**Lập luận phụ thuộc** persistence và hành vi vote đúng protocol; nếu một nút reset trạng thái vote sau crash hoặc bị điều khiển gian dối, kết luận theo mô hình không còn áp dụng.

## 11. Không chỉ đủ phiếu: ứng viên phải có log đủ mới

Một nút vừa khởi động lại có thể thiếu nhiều entries đã commit. Nếu chỉ bầu dựa trên heartbeat và số phiếu, nó có thể trở thành leader rồi làm mất lịch sử đúng. Raft dùng **election restriction**.

### 11.1. Quy tắc “up-to-date”

Khi nhận `RequestVote`, voter so **term của entry cuối cùng** và **index của entry cuối cùng** của candidate với log của mình:

1. Candidate có `lastLogTerm` **cao hơn** → log được xem là mới hơn theo tiêu chí.
2. Nếu term bằng nhau, candidate cần `lastLogIndex` **ít nhất bằng** voter.
3. Nếu term nhỏ hơn → không đạt điều kiện up-to-date.

Đây là phép so **theo cặp có thứ tự từ điển**:

\[
(\text{lastLogTerm},\text{lastLogIndex}).
\]

### 11.2. Ví dụ

| Nút | lastLogTerm | lastLogIndex |
| --- | ---: | ---: |
| A | 4 | 8 |
| B | 3 | 20 |
| C | 4 | 9 |

Log A được xem **up-to-date hơn B** vì term cuối cao hơn, dù index nhỏ hơn. C được xem mới hơn A khi term bằng nhau mà index lớn hơn.

Quy tắc không có nghĩa **A chứa mọi entry B từng thấy**. Nó là một phần của lập luận an toàn kết hợp với **Log Matching, Leader Completeness và quorum**.

### 11.3. Các điều kiện cấp vote

Ngoài term và log up-to-date, một voter chỉ cấp phiếu nếu **chưa vote cho ứng viên khác trong term đó** (hoặc đang tái xác nhận vote cho cùng candidate), và các điều kiện protocol phù hợp khác được thỏa.

`votedFor` cần được persist **trước khi phản hồi vote thành công** theo yêu cầu durability. Nếu trả vote trước khi ghi bền, một crash–restart có thể khiến cùng nút vote lần nữa trong cùng term.

### 11.4. Leader Completeness

Một thuộc tính quan trọng của Raft là **Leader Completeness**: nếu một log entry được commit trong một term, entry đó sẽ xuất hiện trong log của leader được bầu ở **mọi term cao hơn**, theo các quy tắc và giả định của Raft.

Không chứng minh thuộc tính này chỉ bằng câu “leader mới có index dài nhất”. Chính **majority overlap + vote restriction + log consistency rules** là các thành phần then chốt.

## 12. Leader nhân bản log qua AppendEntries

Khi nhận một command cần cập nhật, leader đề xuất một entry ở **vị trí kế tiếp** trong log của mình và gửi qua `AppendEntries`.

Thông tin khái niệm của một RPC:

```text
AppendEntries:
    term             = term hiện tại của leader
    leaderId         = id leader
    prevLogIndex     = vị trí entry trước các entry gửi
    prevLogTerm      = term ở prevLogIndex
    entries[]        = các entry mới (có thể rỗng khi heartbeat)
    leaderCommit     = commitIndex leader đã biết
```

### 12.1. Vì sao phải có prevLogIndex và prevLogTerm?

Follower kiểm tra phần tiền tố log đã khớp với leader tại vị trí ngay trước đoạn mới. Nếu follower **không có entry tại index đó hoặc term không khớp**, nó từ chối lần append để leader điều chỉnh vị trí và thử lại.

Nhờ đó, một entry mới không được đặt lên một tiền tố **không được chứng minh là khớp**.

### 12.2. Log Matching Property

Nếu hai log chứa một entry có **cùng index và cùng term**, theo quy tắc Raft đúng, entries trước đó có cùng nội dung/index tương ứng. Thuộc tính này dựa trên việc leader tạo index kế tiếp và follower chỉ chấp nhận append khi **prefix match**.

### 12.3. Ví dụ leader và follower lệch phần đuôi

```text
Leader L, term 5:
Index:  1   2   3   4   5
Term:   1   1   2   5   5
Cmd:    A   B   C   D   E

Follower F (đuôi cũ chưa commit):
Index:  1   2   3   4   5
Term:   1   1   2   3   3
Cmd:    A   B   C   X   Y

Hai log cùng prefix qua index 3, nhưng xung đột từ index 4.
```

Leader phát hiện việc append tại prefix chưa khớp, điều chỉnh `nextIndex` để đưa follower quay về điểm khớp, rồi follower **xóa các entry xung đột chưa thuộc tiền tố đã commit an toàn** theo quy tắc và append `D,E` từ leader.

Không có nghĩa follower được phép **xóa tùy ý một entry đã commit**. An toàn được bảo đảm khi leader, quorum và election restriction đúng giao thức.

### 12.4. Không phải mọi follower phải có dữ liệu mới ngay lập tức

Với năm voter, leader có thể nhân bản entry tới majority rồi commit trong khi một số follower bị chậm. Khi follower hồi phục, leader tiếp tục đồng bộ log. Vì vậy **tất cả bản sao giống nhau ngay tại mọi thời điểm** không phải thuộc tính bắt buộc của hệ Raft đang hoạt động.

### 12.5. nextIndex và matchIndex

Leader theo dõi:

- `nextIndex[F]`: index bắt đầu thử gửi tới follower F.
- `matchIndex[F]`: index cao nhất leader biết đã được nhân bản khớp trên F.

Đây là **trạng thái điều phối**, không tự là commitIndex của toàn cluster. Nhận được xác nhận append từ một follower chưa đủ quyết định entry đã commit.

## 13. Commit: khi nào một entry được quyết định?

**Append thành công** vào log của một nút chưa tương đương **commit** của replicated state machine.

Raft leader dùng thông tin nhân bản trên quorum cùng các quy tắc term để tiến `commitIndex`.

### 13.1. Ví dụ ba voter

```text
Nhóm: A (leader), B, C

Client gửi SetScore(42, 90) --> A

A lưu entry log #8 term 5
A gửi AppendEntries tới B và C
B lưu đúng entry #8 term 5 -> ACK
C đang mất kết nối

Leader A biết entry #8 đã nằm trên A và B = 2/3.
Theo điều kiện commit của term hiện tại, A có thể commit #8.
Sau đó A trả kết quả tương ứng cho client khi thỏa hợp đồng apply.
```

Ở ví dụ này, entry thuộc **current term** của leader, đã được nhân bản bền theo giao thức trên majority và leader đã xác nhận những điều kiện cần.

### 13.2. Quy tắc term của Raft khi commit bằng majority count

Raft leader **không** được luôn lấy một entry bất kỳ thuộc **term cũ**, thấy entry đó có mặt trên majority, rồi kết luận commit chỉ bằng cách đếm bản sao. Trong Raft, leader chỉ **advance commitIndex bằng đếm majority đối với entry thuộc current term** (với logic `log[N].term == currentTerm`).

Khi một entry thuộc current term được commit, **những entry trước nó** trên leader log cũng trở thành committed theo tính chất tiền tố.

### 13.3. Vì sao có hạn chế này?

Những entry term cũ chưa được commit có thể nằm trên majority theo một lịch phức tạp, nhưng **chưa chắc bất biến ở những election tiếp theo đã khóa quyết định đó** chỉ từ một lần đếm. Ràng buộc current-term entry giải quyết trường hợp nguy hiểm trong lập luận Raft.

Đây là một chi tiết dễ sai khi tự cài Raft: **majority replication của entry term cũ không tự là đủ** để commit nó theo rules tiêu chuẩn.

### 13.4. Follower học commitIndex

Leader gửi `leaderCommit` qua `AppendEntries`. Follower có thể cập nhật:

\[
\text{commitIndex} =
\min(\text{leaderCommit},\text{lastLogIndex})
\]

khi điều kiện RPC hợp lệ và giá trị mới tiến triển. Sau đó nó apply entries chưa apply cho tới commitIndex.

### 13.5. Bốn mốc không được đồng nhất

| Mốc | Ý nghĩa | Có thể phản hồi “đã commit” chưa? |
| --- | --- | --- |
| **Received** | Nút nhận request/command | Chưa |
| **Appended/persisted locally** | Một nút có entry trong log bền | Chưa đủ quorum |
| **Replicated on quorum and committed** | Entry được quyết định theo rules | Có cơ sở để công bố commit theo hợp đồng |
| **Applied** | State machine đã thực thi entry committed | Có thể trả kết quả nghiệp vụ cụ thể |
| **Client ACK delivered** | Phản hồi đến được client | Client mới biết kết quả; response vẫn có thể thất lạc |

## 14. Apply log theo thứ tự và state machine deterministic

Trong Raft, mỗi replica giữ `commitIndex` và `lastApplied`. Nó chỉ apply **entries đã committed** theo index tăng dần:

```text
while lastApplied < commitIndex:
    lastApplied += 1
    apply(log[lastApplied].command)
```

Đây là pseudocode về **quy tắc thứ tự**, không là implementation có cơ chế bền vững và crash recovery.

### 14.1. Hàm apply phải tạo cùng kết quả

Ví dụ state máy học tập:

```text
Index 10: CreateCourse(course=42, capacity=1)
Index 11: Enroll(course=42, student=X)
Index 12: Enroll(course=42, student=Y)
```

Nếu apply function deterministic:

- Index 10 tạo lớp còn 1 chỗ.
- Index 11 chấp nhận X, số chỗ còn 0.
- Index 12 trả `FULL` cho Y.

Tất cả replica đã apply tới index 12 có thể ra **cùng trạng thái và kết quả logic**, dù entry tới mỗi máy theo thời điểm khác nhau.

### 14.2. Không apply entry chưa commit

Giả sử leader cũ gửi lệnh `Enroll(Y)` ở index 12 đến một follower nhưng chưa có quorum/commit. Nếu follower **tự apply** vào state machine và phát email ngay, sau đó entry bị thay thế bởi leader mới, **side effect không thể tự undo**.

Phải phân biệt **đã append vào log tạm** với **đã được quyết định để apply**.

### 14.3. Entry có thể quyết định kết quả thất bại

Consensus thống nhất **thứ tự lệnh**, không hứa **mọi command đều thành công về nghiệp vụ**. Lệnh `Enroll(Y)` vẫn có thể được committed/apply và tạo kết quả `FULL`, tùy thiết kế state machine.

## 15. Một timeline đầy đủ: từ request tới kết quả

```mermaid
sequenceDiagram
    participant CL as Client
    participant L as Leader A
    participant B as Follower B
    participant C as Follower C
    CL->>L: Enroll(X), request_id=R1
    Note over L: Append entry #12, term 5 và persist
    L->>B: AppendEntries(#12, term 5)
    L->>C: AppendEntries(#12, term 5)
    B-->>L: ACK entry đã lưu
    Note over L: A+B đạt quorum 2/3; entry current term
    Note over L: Commit #12, apply deterministic
    L-->>CL: Success(X), commit index #12
    L->>B: AppendEntries(leaderCommit=12)
    L->>C: AppendEntries(leaderCommit=12)
```

Sơ đồ minh họa một lịch thuận lợi; message tới C có thể bị chậm/mất, và thứ tự gửi cập nhật `leaderCommit`/ACK của người gửi tùy triển khai. Điểm cốt lõi:

1. Nhận request không phải commit.
2. Quorum đúng giao thức mới quyết định entry.
3. Apply sau commit tạo kết quả.
4. Client có thể **không nhận được ACK** dù entry đã commit.

### 15.1. Timeout phía client

Nếu A commit R1 nhưng phản hồi bị rơi, client không biết thành công hay chưa. Retry cùng request **phải được nhận dạng là cùng thao tác logic** để tránh lặp side effect, xem phần idempotency.

### 15.2. Redirect và nhầm leader

Client có thể gọi follower hoặc leader cũ. Service thường trả **not leader/redirect/hint** cho thao tác cần leader, nhưng hint có thể đã cũ. Client nên có chính sách **retry có giới hạn và làm mới discovery**, không ghi thẳng vào bất cứ node nào tự nhận leader.

## 16. Leader mất kết nối giữa chừng

Giả sử leader A ở term 5:

```text
1. A append entry #20 term 5, chỉ gửi được tới B.
2. A mất liên lạc với majority.
3. Các nút còn lại bầu C ở term 6 theo vote/log rules.
4. A vẫn chạy và tưởng mình còn làm leader term 5.
5. C nhân bản các entry mới ở term 6, commit theo quorum.
6. Một message trễ từ A tới B mang term 5 tới sau.
```

B hoặc các follower đã biết term 6 sẽ **từ chối RPC term 5**, và A khi biết term mới phải step down. A **không còn quyền commit entry mới** khi không có quorum trong term 5.

### 16.1. Entry #20 đã commit hay chưa?

Không thể trả lời chỉ từ “A đã append” hoặc “B từng nhận”. Cần biết entry có được commit theo **term rules và majority** trước khi A mất quyền hay không. Với nhóm ba nút A/B/C, nếu entry #20 là current-term entry đã được lưu bền trên A và B và A xác định được điều kiện commit, thì nó có thể đã committed; nếu chỉ lưu tại A, chắc chắn chưa đủ quorum.

### 16.2. Leader mới giữ lại entries đã commit

Election restriction và log consistency nhằm bảo đảm leader mới giữ những entries đã committed. Các entries **chưa commit** có thể bị thay thế khi reconciliation; ứng dụng tuyệt đối không dùng “đã thấy trong log một replica” làm dấu xác nhận bền.

### 16.3. Lỗi stale-leader ghi hệ thống ngoài

Nếu A ngoài việc gọi Raft RPC còn gửi `ReleaseSeat(X)` tới một dịch vụ **không thuộc replicated state machine** và dịch vụ đó không xác minh term/token, nó có thể tạo side effect trễ sau khi C đã trở thành leader.

Giải pháp có thể cần **fencing token đơn điệu** do hệ có thẩm quyền phát hành và được **đích nhận kiểm tra một cách nguyên tử** để từ chối token cũ, hoặc đưa side effect về sau một cơ chế committed log/outbox.

## 17. Term, epoch, generation và fencing token

Các hệ phân tán dùng các số **thế hệ logic** để phân biệt quyền điều phối cũ/mới.

### 17.1. Term của Raft

Term tăng qua election. Một voter không cấp hai vote cho hai candidate khác nhau trong cùng term, và nút học term lớn hơn sẽ cập nhật trạng thái.

### 17.2. Fencing token

Đối với tài nguyên ngoài Raft, một token **tăng đơn điệu trên mỗi lần cấp quyền** có thể được truyền kèm request:

```text
Worker cũ: token=41 -> WriteObject
Worker mới: token=42 -> WriteObject

Storage đã ghi nhận generation mới nhất = 42:
   từ chối WriteObject(token=41)
```

Đích ghi phải **so và cập nhật mức token cao nhất theo cơ chế đủ nguyên tử**. Chỉ đưa token vào log message mà storage không kiểm tra vẫn không tạo fencing.

### 17.3. Term không tự thay token ở mọi backend

Không phải external API nào cũng hiểu term của Raft. Nếu backend chỉ nhận file write hoặc HTTP request không có phiên bản fencing, việc election đúng trong Raft **không ngăn trực tiếp** một leader cũ gọi API đó.

### 17.4. Lease cần giả thiết thời gian

Một **lease** cấp quyền trong khoảng thời gian hữu hạn có thể giảm coordination cho một số thao tác; nhưng correctness phụ thuộc cách cấp/thu hồi, độ lệch đồng hồ hoặc giả thiết đo thời gian, network delay và khả năng process bị pause.

Không đồng nhất “leader chưa hết lease theo clock local” với “được quyền ghi vĩnh viễn”. Nếu cần bảo đảm chống stale holder, thiết kế **quorum/fencing và xác nhận tại resource** thường quan trọng hơn chỉ dựa vào timeout.

## 18. Bảo toàn log: tiền tố và thứ tự cập nhật

Một hệ replicated log cố gắng bảo đảm các replica đã commit **cùng thứ tự**:

```text
Committed log:
  1: CreateCourse
  2: Enroll(X)
  3: Enroll(Y)

Replica A applied: [1,2,3]
Replica B applied: [1,2]
Replica C applied: [1,2,3]
```

Trong điều kiện đúng giao thức, B có thể **đi sau** nhưng không được apply một **lệnh khác tại index 2** như đã committed.

### 18.1. Prefix consistency

Cùng một committed prefix, các nút áp dụng theo thứ tự xác định. Điều này không có nghĩa tất cả nút **luôn luôn** ở cùng `lastApplied` trong thời gian thực.

### 18.2. Thứ tự log khác thứ tự request đến mạng

Hai client X,Y gửi đồng thời:

```text
Client X send Enroll(X) at 10:00:00.010
Client Y send Enroll(Y) at 10:00:00.011
```

Không có yêu cầu chung rằng lệnh X **phải** ở log trước Y chỉ vì timestamp từ hai client khác nhau. Leader có thể nhận Y trước do mạng. Cần xác định **giao ước thứ tự thực** (ví dụ điều kiện linearizability của hai thao tác không chồng lấp) thay vì tự coi wall-clock của hai máy là thứ tự toàn cục.

### 18.3. Cùng index và term phải chỉ cùng một entry

Một replica không được tự tạo entry có **cùng index, cùng term nhưng command khác** khi mọi người tuân thủ leader-append-only của Raft. Đây là một trong những điều kiện hỗ trợ Log Matching Property.

### 18.4. Log chưa commit có thể phân kỳ

Trong những mạng chập chờn, các follower có thể có **đuôi chưa commit khác nhau**. Raft hòa giải đuôi sau khi có leader mới. Không dùng log thô của một follower để làm nguồn phát nghiệp vụ “đã duyệt” nếu chưa có bằng chứng commit.

## 19. Vì sao bầu leader cần random election timeout?

Nếu mọi follower dùng election timeout đúng 100 ms và cùng không nhận heartbeat, chúng có thể **đồng thời trở thành candidate**, mỗi nút tự vote và xin vote của nút khác. Nếu không ai đạt majority, election phải thử lại.

Raft thường dùng **randomized election timeout** để giảm xác suất các nút khởi động election cùng lúc.

### 19.1. Election timeout không là thời gian phát hiện lỗi chính xác

Một follower hết timeout có thể do:

- Leader crash.
- Mạng rơi heartbeat.
- Leader bị pause GC.
- Disk I/O chậm hoặc process bị CPU throttling.
- Timeout quá nhỏ so với độ trễ thực tế.

Do đó election timeout là **failure suspicion**, không phải bằng chứng chết.

### 19.2. Timer quá ngắn

Có thể sinh:

- Election liên tục.
- Term tăng nhanh.
- Leader bị thay dù vẫn khỏe.
- Latency ghi tăng do mất thời gian ổn định leader.

### 19.3. Timer quá dài

Khi leader thực sự chết, nhóm đợi lâu mới bầu lại, làm tăng **failover latency**. Phải chọn theo latency mạng, load, jitter, durability và đặc tính hạ tầng, không lấy một con số mặc định như tiêu chuẩn cho mọi cụm.

### 19.4. Pre-vote

Một số triển khai Raft hỗ trợ **pre-vote** để nút cô lập/khởi động lại không tăng term làm gián đoạn cụm đang có leader khỏe chỉ vì nó không nhận được heartbeat. Pre-vote là **phần mở rộng triển khai**, không phải mọi mô tả Raft cơ bản đều yêu cầu.

## 20. Heartbeat không tự chứng minh một lần đọc là mới nhất

Heartbeat là `AppendEntries` rỗng theo khái niệm, giúp duy trì leader–follower và lan truyền `leaderCommit`. Nhưng **một node vừa nhận heartbeat** chưa tự có đủ điều kiện để trả một **linearizable read**:

- Có thể nó là follower chưa apply tới commitIndex.
- Có thể leader cũ còn tưởng mình có quyền.
- Có thể request đọc được xử lý trước khi nhận tin có term mới.

### 20.1. Leader đọc với quorum/ReadIndex

Một phương pháp trong hệ Raft thực là leader dùng cơ chế **ReadIndex/quorum confirmation** để xác nhận quyền leader hiện tại, sau đó bảo đảm state machine đã apply qua index cần thiết trước khi trả kết quả.

Trong thiết kế Raft gốc về read-only query, leader còn cần **đã commit ít nhất một entry thuộc term hiện tại** trước khi sử dụng một số thủ tục đọc tuyến tính; chỉ “đang ở term mới” không tự đủ.

### 20.2. Đọc follower

Follower read không có giao thức bổ sung có thể **stale**. Một hệ có thể hỗ trợ follower read kèm **read index**, **lease** hoặc hợp đồng bounded staleness, nhưng phải công bố rõ điều kiện; không dùng nhãn “replicated” để tự gán linearizability.

### 20.3. Tính mới và độ trễ

| Kiểu đọc | Khả năng chi phí | Bảo đảm cần xác định |
| --- | --- | --- |
| Leader read chỉ nhìn local memory | Rẻ, nhưng có thể stale nếu mất leadership | Chưa đủ linearizable nếu không kiểm tra |
| ReadIndex/quorum check | Cần coordination, có thể chờ majority | Có thể phục vụ read tuyến tính với điều kiện protocol |
| Follower local read | Thường ít coordination | Có thể stale |
| Lease-based read | Có thể giảm round trip trong điều kiện an toàn | Phụ thuộc giả thiết lease/thời gian |
| Bounded-staleness read | Cho phép độ cũ có giới hạn theo hợp đồng | Phải đo và thực thi giới hạn thật |

## 21. Commit log và durability: RAM không phải lời hứa vĩnh viễn

Quorum replication giả định các bản sao xác nhận entry theo **yêu cầu lưu bền** của giao thức và triển khai.

### 21.1. Crash sau ACK nhưng chưa fsync

```text
Leader A nhận ACK từ follower B:
  "đã append" trong RAM nhưng chưa lưu bền.

A commit dựa vào majority tưởng tượng đó.
A và B cùng crash, mất RAM.

Sau restart, entry có thể biến mất.
```

Nếu hệ thống muốn bảo đảm **entry committed tồn tại qua crash** theo fault model, nó phải dùng cơ chế persistence và **quy ước ACK** tương ứng. Không lấy một socket reply “đã nhận byte” thay cho bằng chứng log đã được lưu bền.

### 21.2. Persist term và votedFor trước khi phản hồi

Nếu voter đồng ý `voteGranted=true` rồi crash trước khi ghi `votedFor`, khi lên lại có thể bỏ phiếu cho một candidate khác **trong cùng term**, phá lập luận “mỗi voter tối đa một phiếu/term”.

### 21.3. WAL, checksum và recovery

Một triển khai có thể dùng **write-ahead log, checksum, fsync, định dạng record có khả năng phát hiện ghi dở**, cùng snapshot state machine. Chi tiết tùy storage engine; không tự cho rằng `write()` thành công nghĩa là durable sau mất điện.

### 21.4. Fault domains

Ba replica trên cùng một đĩa vật lý, cùng một host hoặc cùng nguồn điện có thể **cùng chết vì một lỗi chung**. Quorum 2/3 về số nút không có nghĩa chịu được mất nguyên cả rack/availability zone nếu cách phân bố không đáp ứng ranh giới lỗi cần thiết.

### 21.5. Durability không thay backup

Consensus giúp một nhóm replica đưa ra quyết định đồng nhất trong mô hình lỗi. Nếu operator xóa nhầm dữ liệu và lệnh xóa được commit, nó sẽ được nhân bản tới mọi node. **Backup, point-in-time recovery, audit và quyền quản trị** vẫn rất cần thiết.

## 22. Thứ tự cập nhật: thứ tự đến, thứ tự log và thứ tự nhân quả

Trong hệ phân tán, cần phân biệt nhiều khái niệm “trước–sau”.

### 22.1. Thứ tự đến mỗi nút

Giả sử client X gửi lệnh `A`, client Y gửi `B`:

```text
Node 1 nhận: A rồi B
Node 2 nhận: B rồi A
```

Mạng không bảo đảm mọi nút thấy các message độc lập theo cùng thứ tự. Không được tự apply thứ tự nhận local của từng replica nếu cần state giống nhau.

### 22.2. Thứ tự tổng được chọn bởi log

Khi log đã commit:

```text
Index 11: B
Index 12: A
```

Mọi replica apply cùng prefix phải thực hiện `B` trước `A`, dù trước đó một replica đã **nghe về A trước**.

### 22.3. Thứ tự nhân quả

Nếu thao tác B được tạo **sau khi client đã quan sát kết quả của A**, ta có quan hệ nhân quả **A happens-before B**. Nếu A và B độc lập, chúng có thể **concurrent** theo quan hệ nhân quả.

Đồng thuận trên một replicated log chọn một **thứ tự tổng cho entries**, bao gồm một thứ tự giữa nhiều thao tác không có quan hệ nhân quả. Thứ tự tổng cụ thể **không được suy từ wall-clock timestamp** của từng client.

### 22.4. Cần bảo vệ thứ tự quan sát theo hợp đồng

Nếu ứng dụng hứa **linearizable operations**, thao tác B bắt đầu sau khi A đã hoàn tất cho client thì không thể xuất hiện trước A trong lịch tuyến tính của cùng đối tượng/điểm nhất quán. Nhưng hai thao tác **chồng lấp** về thời gian có thể được tuyến tính hóa theo một trong hai thứ tự phù hợp.

## 23. Đồng hồ Lamport: biểu diễn một phần thứ tự sự kiện

**Lamport logical clock** gán số logic cho sự kiện:

1. Trước sự kiện local, tăng clock.
2. Khi gửi message, đính kèm giá trị clock.
3. Khi nhận message clock `t`, cập nhật `clock=max(clock,t)+1`.

Nếu `a → b` theo quan hệ happens-before, ta có:

\[
L(a)<L(b).
\]

**Chiều ngược không đúng:** `L(a)<L(b)` không chứng minh `a→b`.

### 23.1. Ví dụ

```text
Node A: event a, L=3 ----message(L=3)---> Node B
Node B: nhận message khi local clock=8
Node B: L=max(8,3)+1=9
```

Việc nhận message tạo quan hệ nhân quả từ `a` tới sự kiện nhận ở B, nên clock tăng đúng hướng.

### 23.2. Tổng thứ tự bằng clock và node ID

Có thể tạo thứ tự xác định bằng cách so cặp `(LamportClock, nodeID)`, nhưng **điều này một mình không đạt consensus** khi có thông điệp trễ/lỗi và các nút quyết định độc lập. Tổng thứ tự dùng để sắp xếp có thể khác với **thứ tự đã được thống nhất bền và cam kết**.

### 23.3. Vector clock

Vector clock có thể giúp xác định quan hệ nhân quả và trường hợp concurrent trong một số hệ với tập nút được theo dõi. Nó có chi phí metadata và complexity khi membership thay đổi; **không tự thay thế replicated log consensus**.

## 24. Linearizability, serializability và sequential consistency

Ba khái niệm thường bị lẫn dù trả lời những câu hỏi khác nhau.

### 24.1. Linearizability

Với các phép toán trên một đối tượng hay dịch vụ, **linearizability** yêu cầu mỗi operation trông như diễn ra nguyên tử tại một thời điểm nằm giữa lúc nó được gọi và lúc hoàn thành, đồng thời tôn trọng thứ tự real-time của những operation không chồng lấp.

Ví dụ:

```text
Client A: Write(x=5) --- ACK
                              Client B: Read(x) -> ?
```

Nếu thao tác ghi A đã hoàn tất trước khi B bắt đầu đọc, một dịch vụ tuyến tính không thể trả **giá trị cũ** khi không có thao tác ghi mới khác phù hợp.

### 24.2. Serializability

**Serializability** của các giao dịch DB yêu cầu kết quả tương đương một thứ tự giao dịch tuần tự, nhưng trong định nghĩa thông thường **không bắt buộc thứ tự đó luôn tôn trọng real-time** giữa giao dịch không chồng lấp. **Strict serializability** kết hợp tính serializable với ràng buộc thời gian thực.

### 24.3. Sequential consistency

**Sequential consistency** cho một lịch mà các thao tác có thể được xem như diễn ra theo một thứ tự tuần tự bảo toàn **thứ tự chương trình của từng client/process**. Nó **không đòi** bảo toàn mọi thứ tự real-time giữa các client khác nhau.

### 24.4. Bảng so sánh

| Mô hình | Điều kiện trọng tâm | Thận trọng |
| --- | --- | --- |
| **Total order log** | Các entries committed có cùng thứ tự | Không tự xác minh read path hay real-time ordering |
| **Sequential consistency** | Một thứ tự toàn cục bảo toàn program order | Có thể bỏ qua real-time giữa client |
| **Linearizability** | Mỗi operation có điểm tuyến tính hóa và tôn trọng real-time | Đòi hỏi read/write interface đúng protocol |
| **Serializability** | Giao dịch tương đương một lịch tuần tự | Không tự là strict serializability |
| **Strict serializability** | Serializability + real-time constraints | Cần giao thức/thực thi đủ mạnh |
| **Eventual consistency** | Với điều kiện hệ ổn định và không có update mới, các bản sao cuối cùng hội tụ theo contract | Không hứa đọc thấy giá trị mới nhất tức thì |

### 24.5. Có consensus không có nghĩa mọi API đều linearizable

Một dịch vụ có Raft cho writes nhưng phục vụ reads từ follower **không kiểm tra độ mới** có thể trả state cũ. Bởi vậy phải xét **cả đường ghi, commit, apply và đọc**, không chỉ thuật toán consensus của backend.

## 25. Đồng thuận không tự đảm bảo exactly-once nghiệp vụ

Giả sử client gửi:

```text
Request ID: 9f2a
Command: AwardPoints(student=X, +10)
```

Leader commit command tại index 21 nhưng **response bị mất**. Client retry đến leader mới. Nếu leader mới chỉ nhìn một command mới và thêm index 22, học viên có thể được cộng **20 điểm**.

### 25.1. Đồng thuận về hai entry vẫn có thể hoàn toàn đúng

Log:

```text
Index 21: AwardPoints(X,+10)
Index 22: AwardPoints(X,+10)
```

Mọi replica áp dụng giống nhau thì **consensus vẫn đúng**: hai lệnh được quyết định theo một thứ tự. Sai ở đây là **thiếu định nghĩa “hai request này thực ra cùng một thao tác logic”**.

### 25.2. Dedup bằng request ID trong state machine

Một thiết kế:

```text
State:
  scores: map[student -> points]
  processed: map[requestID -> result]

Apply AwardPoints(requestID, student, delta):
  if requestID in processed:
      return processed[requestID]
  score[student] += delta
  processed[requestID] = new_score
  return new_score
```

**`processed` phải là thành phần của replicated state/snapshot** để mọi replica replay cùng command cho cùng kết quả và không mất dedup state sau leader failover.

### 25.3. Vòng đời bảng dedup

Không thể lưu mọi request ID mãi mãi mà không có chính sách. Khi dọn ID đã cũ, cần định nghĩa **retry window/session sequence number, thời gian giữ kết quả và bảo đảm phía client không thể retry yêu cầu ngoài cửa sổ như một thao tác cũ mà hệ không nhận diện**.

### 25.4. “Exactly once” cần scope

Trong hệ thống có retry, network timeout và side effect ngoài, cần nói **exactly once cho cái gì**: một entry committed, một thay đổi state machine, một email hay một lần chuyển tiền. Raft **không tự** tạo exactly-once delivery hoặc exactly-once external side effects.

## 26. Định lý FLP: giới hạn của tiến triển trong hệ bất đồng bộ

Định lý **Fischer–Lynch–Paterson (FLP)** phát biểu trong mô hình **đồng thuận xác định, mạng hoàn toàn bất đồng bộ và thậm chí một nút có thể dừng**: không có thuật toán đảm bảo **cả safety và chắc chắn kết thúc trong mọi lịch thực thi hợp lệ** theo giả thiết đó.

### 26.1. Điều FLP không nói

FLP **không** nói mọi thuật toán consensus đều vô ích, không nói “không thể có hệ phân tán nhất quán”, cũng không cấm tiến triển trong những điều kiện mạng thường gặp.

Nó nói không thể có **bảo đảm quyết định vô điều kiện cho mọi lịch bất đồng bộ đối kháng** trong mô hình đó.

### 26.2. Giao thức thực làm gì?

Các thuật toán và hệ thống thực sử dụng:

- Timeout và failure detectors thực dụng.
- Randomized election/backoff.
- Giả thiết **partial synchrony/eventual stability** để tiến triển sau khi mạng đủ ổn định.
- Quorum để giữ safety khi một số node không sẵn sàng.

Raft có thể **tạm không commit** nếu election liên tục hoặc mất quorum, nhưng vẫn bảo vệ safety theo mô hình ngay cả khi không có tiến triển.

### 26.3. Không coi timeout là bằng chứng tuyệt đối

Nếu một node trả lời chậm, không thể phân biệt hoàn hảo “nó chết” với “mạng cực chậm” chỉ từ việc chờ hữu hạn trong mạng hoàn toàn bất đồng bộ. Đây là lý do quorum/term cần thiết thay vì chọn leader theo **một heartbeat mất**.

## 27. CAP: đánh đổi khi có network partition

**CAP** nói về mối quan hệ giữa những lựa chọn consistency/availability trong một mô hình hệ phân tán có partition, với định nghĩa chặt chẽ cho từng thuộc tính.

### 27.1. C và A trong CAP không phải mọi nghĩa thông thường

- **Consistency (C):** thường được hiểu theo mô hình **linearizability** của register/operation trong phát biểu CAP điển hình, không phải “database có CHECK constraint” hay “mọi replica cuối cùng bằng nhau”.
- **Availability (A):** mọi request tới một nút không lỗi theo điều kiện mô hình phải **nhận response** theo tiêu chuẩn yêu cầu, không phải đơn giản “uptime dashboard 99,9%”.
- **Partition tolerance (P):** hệ chịu tình huống thông điệp giữa những phần mạng bị mất/trễ vô hạn trong phân hoạch.

### 27.2. Đọc tình huống cụ thể

Nhóm năm voter tách 3–2. Nếu cả hai phía đều cho phép những lệnh ghi xung đột **commit độc lập** để luôn phản hồi thành công, hệ có thể phá linearizability khi ghép lại.

Một dịch vụ dùng quorum để giữ strong consistency thường cho phía ba voter tiếp tục trong điều kiện đủ quorum, còn phía hai voter **từ chối hoặc chờ ghi mới**. Nó chọn an toàn của quyết định thay vì availability cho mọi request ở mọi partition.

### 27.3. CAP không là nút chọn “hai trong ba” theo cách cơ học

Trong hệ thống thực còn có các đánh đổi latency, độ trễ replica, phạm vi khóa, thời gian failover, workload đọc/ghi và chế độ graceful degradation. **Không dùng nhãn CP/AP thay cho mô tả hành vi API khi partition**.

### 27.4. Khi không partition?

CAP không tự giải thích mọi tình huống latency cao trong ngày thường. Cần thêm mô hình **replication lag, queue, synchronous quorum, network RTT, consensus batching và tải dữ liệu** để phân tích.

## 28. Raft và Paxos: giống mục tiêu, khác cách tổ chức

**Paxos** là họ thuật toán đồng thuận cho phép một nhóm acceptor quyết định một giá trị mà không tạo hai giá trị đã chọn mâu thuẫn, dựa trên proposal numbers và quorum giao nhau. **Multi-Paxos** mở rộng sang nhiều vị trí log, thường tận dụng một leader ổn định để giảm việc phải cạnh tranh mỗi lần.

**Raft** tổ chức leader election, log replication và safety rules thành một thuật toán replicated log có khái niệm term, follower/candidate/leader, AppendEntries và vote restriction.

### 28.1. Paxos rất ngắn ở mức trực giác

Trong classic single-decree Paxos:

1. Proposer gửi `Prepare(n)` với proposal number n.
2. Acceptor phản hồi promise không nhận proposal thấp hơn, kèm proposal đã accept có số cao nhất nếu có.
3. Proposer phải đề xuất giá trị phù hợp với accepted proposal cao nhất được báo từ quorum; nếu chưa có, có thể chọn giá trị mới.
4. Proposer gửi `Accept(n,value)`.
5. Khi một quorum accept cùng proposal/value phù hợp, giá trị được **chosen** theo giao thức.

Đây chỉ là tóm tắt khái niệm: persistence, message retry, quorum membership, learners và những chi tiết liveness phải được xử lý đầy đủ khi triển khai.

### 28.2. Vì sao không phải chỉ cần “bầu leader theo Paxos”?

Paxos xác định một quyết định (hoặc nhiều quyết định qua biến thể), còn việc bầu/ổn định leader là phương tiện cải thiện tiến triển và hiệu năng trong Multi-Paxos. Có thể dùng leader election mà không có consensus an toàn, và có consensus mà không coi một nút luôn giữ vai trò leader vĩnh viễn.

### 28.3. So sánh

| Góc nhìn | Raft | Paxos/Multi-Paxos |
| --- | --- | --- |
| Abstraction giảng dạy | Replicated log với term/leader | Consensus trên proposal, mở rộng nhiều slot |
| Điều phối bình thường | Một leader cho log | Multi-Paxos thường có leader ổn định |
| Cơ chế safety | Vote restriction, Log Matching, Leader Completeness, quorum | Promises, proposal numbers, giá trị accepted, quorum |
| Reconfiguration | Cơ chế thay membership có bảo đảm | Cần cơ chế config/slot thay membership theo biến thể |
| Đường phát triển triển khai | Nhiều biến thể trong hệ thực | Nhiều biến thể và tối ưu hóa theo ứng dụng |
| Kết luận | Không “tốt hơn” vô điều kiện | Không “chỉ dùng cho lý thuyết” |

**Quy tắc của Raft không thể thay thế máy móc cho quy tắc Paxos**; chẳng hạn proposal number/value selection trong Paxos và term/log matching trong Raft được xây để thỏa chứng minh safety riêng.

## 29. Mô hình Byzantine và vì sao “đa số” thay đổi

Raft thông thường xử lý **crash faults**: node có thể chết hoặc chậm, nhưng không chủ đích làm sai protocol. Một node Byzantine có thể ký message mâu thuẫn, nói dối về log, giả ACK hoặc gửi thông tin khác nhau tới hai phía.

### 29.1. Một con số không áp cho mọi fault model

Trong một mô hình Byzantine agreement cổ điển với partial synchrony và cơ chế xác thực phù hợp, cấu hình thường gặp yêu cầu **N≥3f+1** replica để chịu f Byzantine faults, với **quorum/commit certificates** theo giao thức. Đây **không phải công thức của mọi giao thức BFT** trong mọi giả thiết.

Ví dụ BFT thường sử dụng quorum lớn hơn majority crash-fault để bảo đảm giao nhau chứa đủ nút **không Byzantine** cho lập luận safety.

### 29.2. TLS không biến crash-fault Raft thành BFT

TLS/mTLS có thể xác thực đường truyền và node identity, nhưng một node hợp lệ bị xâm nhập vẫn có thể **gửi message gian dối dưới đúng danh tính được cấp**. Authentication **khác** kiểm soát hành vi Byzantine.

### 29.3. Chọn fault model theo thực tế

Cluster dịch vụ nội bộ do một tổ chức quản lý có thể chấp nhận mô hình crash-fault với trust boundary mạnh và audit; một mạng nhiều tổ chức không tin nhau có thể cần mô hình khác. **Không chọn N=3f+1 chỉ để “an toàn hơn” mà không dùng giao thức BFT phù hợp.**

## 30. Thay membership: thay voter an toàn không chỉ là sửa danh sách

Giả sử nhóm ban đầu có voter `{A,B,C}` và muốn chuyển sang `{C,D,E}`.

Quorum cũ có kích thước 2; quorum mới có kích thước 2. Một quorum cũ `{A,B}` và một quorum mới `{D,E}` **không giao nhau**.

Nếu hai cấu hình được dùng để quyết định entries **đồng thời, không có giao thức chuyển đổi**, hai nhóm có thể chọn leader/commit xung đột.

### 30.1. Joint consensus trong Raft

Một phương pháp Raft là **joint consensus**, chuyển qua cấu hình chung mà việc commit trong giai đoạn chuyển đổi cần **quorum của cả cấu hình cũ và cấu hình mới** theo quy tắc giao thức, rồi mới hoàn tất cấu hình mới.

```text
C_old = {A,B,C}
          |
          v
C_joint = điều kiện quorum của C_old VÀ C_new
          |
          v
C_new = {C,D,E}
```

Điều kiện giao nhau xuyên giai đoạn giúp tránh hai cấu hình hoàn toàn tách rời cùng quyết định hai lịch xung đột.

### 30.2. Các biến thể one-at-a-time

Một số triển khai Raft dùng chiến lược **thay một voter tại một thời điểm** theo những điều kiện và ràng buộc cụ thể. Không thể tự suy **mọi** cách thêm/xóa một nút tùy ý đều an toàn mà không theo giao thức membership của engine.

### 30.3. Learner và non-voting replica

Nhiều triển khai có **learner** sao chép log nhưng chưa được bỏ phiếu. Một quy trình thường dùng là:

1. Thêm learner.
2. Cho nó bắt kịp log.
3. Chuyển thành voter qua thủ tục cấu hình an toàn.
4. Xóa voter cũ khi đáp ứng điều kiện.

**Learner không được tính là voter/quorum** cho tới khi cấu hình có hiệu lực theo protocol.

### 30.4. Thêm nút không tự tăng availability ngay

Khi từ 3 voter lên 4 voter, quorum tăng từ 2 lên 3; khả năng chịu lỗi voter vẫn chỉ 1. Cấu hình membership cần xét quorum toán học, failure domains và rủi ro trong quá trình chuyển đổi.

### 30.5. Tránh thao tác cấu hình song song

Hai admin đồng thời thay membership mà không có serialization của config changes có thể làm mất an toàn hoặc tạo trạng thái khó phục hồi. **Configuration changes cũng phải đi qua một thủ tục đồng thuận được định nghĩa rõ**, không chỉnh file local trên từng nút rồi hy vọng chúng hội tụ.

## 31. Snapshot và log compaction

Nếu một cụm xử lý hàng triệu commands, lưu và replay **toàn bộ log từ ngày đầu** khiến restart, recovery và dung lượng tăng không giới hạn. Một replicated state machine cần **snapshot** hoặc cơ chế checkpoint/compaction có tính đúng.

### 31.1. Snapshot là gì?

Snapshot có thể chứa trạng thái state machine sau khi áp dụng mọi entry qua một **lastIncludedIndex**:

```text
Snapshot:
  lastIncludedIndex = 10000
  lastIncludedTerm  = 37
  state             = trạng thái sau entries 1..10000
  dedup_map         = request IDs/result chưa được phép quên
  config            = thông tin membership cần thiết theo protocol

Log giữ lại:
  10001, 10002, ...
```

Nếu snapshot được tạo và persist đúng, node có thể phục hồi bằng cách **nạp snapshot rồi replay log sau index 10000**.

### 31.2. Snapshot phải nhất quán với index

Nếu snapshot ghi “state qua index 10000” nhưng thực tế có thay đổi của entry 10001 hoặc thiếu entry 9999, replay sẽ tạo state lệch. Cần bảo đảm snapshot là **ảnh nhất quán của state machine và metadata** tại đúng index.

### 31.3. Follower quá chậm nhận InstallSnapshot

Khi leader đã compact entries cũ mà follower cần để bắt kịp, leader có thể gửi snapshot qua cơ chế **InstallSnapshot** thay vì phải truyền một tiền tố log đã bị xóa.

Sau khi follower cài snapshot an toàn, leader tiếp tục nhân bản log suffix theo giao thức.

### 31.4. Những thành phần không được bỏ trong snapshot

Nếu state machine dedup theo request ID, snapshot phải chứa trạng thái dedup tương ứng hoặc có cơ chế dựng lại an toàn. Nếu quên bảng `processed_requests` nhưng giữ balance sau commit, một request cũ có thể bị cộng điểm/trừ tiền lần hai sau recovery.

### 31.5. Compaction không giống xóa lịch sử kiểm toán

Snapshot phục vụ **recovery của replicated state machine**. Ứng dụng có thể vẫn cần **audit log/ledger lịch sử** lâu hơn để giải quyết tranh chấp hoặc đáp ứng chính sách. Xóa log consensus đã compact **không tự cho phép xóa audit trail** mà nghiệp vụ cần.

## 32. Recovery sau crash: state bền và thứ tự ghi

Ví dụ node B crash sau khi đã nhận một số entries:

```text
Trước crash:
  currentTerm=7
  votedFor=C
  log persisted qua index=120
  commitIndex in-memory=118
  applied state snapshot qua index=110

Sau restart:
  Đọc lại currentTerm, votedFor và log bền
  Nạp snapshot state machine qua index 110
  Đồng bộ lại leaderCommit/trạng thái có thẩm quyền
  Apply đúng các entries committed chưa apply
```

### 32.1. Không tự apply mọi log entry sau restart

Index 119–120 có thể **chưa commit**; nạp lại rồi apply hết chỉ vì entries hiện trên đĩa sẽ gây sai state nếu leader mới thay thế đuôi. Recovery phải xác định **ranh giới committed/applicable** theo protocol.

### 32.2. Atomic snapshot + log management

Quá trình ghi snapshot, đánh dấu metadata và xóa log suffix/prefix phải tránh crash gây trạng thái **không thể dựng lại hoặc mất entry cần thiết**. Storage engine có thể dùng WAL, manifest, atomic rename/fsync hoặc cấu trúc giao dịch khác.

### 32.3. Thay hẳn node hỏng

Nếu một node mất cả persistent state, quy trình đưa một node sạch vào cụm thường cần **thay membership và đồng bộ state** theo cách đảm bảo không mang hai node trùng identity hay tái sử dụng vote/log cũ. Không đơn giản copy thư mục data live của một node sang node khác rồi chạy hai bản cùng ID.

### 32.4. Hai nguồn backup

Replication giúp chống một số **node failures**, nhưng backup cần có **khả năng phục hồi thao tác xóa nhầm, bug state machine hoặc sự cố chung cả cluster**. Các khái niệm **RPO/RTO** là mục tiêu phục hồi nghiệp vụ, không thể suy chỉ từ q=majority.

## 33. Một log đồng thuận không bao trùm mọi shard

Hệ thống lớn thường phân vùng dữ liệu:

```text
Shard course_id 1..1000       -> Raft group G1
Shard course_id 1001..2000    -> Raft group G2
Shard users                   -> Raft group G3
```

Mỗi nhóm có **leader, quorum, term và log riêng**. Một entry committed tại index 20 của G1 không tự có thứ tự toàn cục với entry index 20 của G2.

### 33.1. Single-group ordering

Raft bảo đảm thứ tự replicated log trong **một consensus group**. Nếu nghiệp vụ chỉ cập nhật một course ở G1, việc bảo vệ bất biến có thể được gói trong state machine/transaction thuộc G1.

### 33.2. Cross-shard operation

Nếu chuyển chỗ từ lớp thuộc G1 sang lớp thuộc G2, hai nhóm có thể commit độc lập:

```text
G1: ReleaseSeat(X) -> committed
G2: ReserveSeat(Y) -> timeout / không rõ trạng thái
```

Không có **một log duy nhất** để tự đảm bảo atomicity qua hai shard. Cần giao thức transaction phân tán, saga/compensation hoặc mô hình dữ liệu tránh cập nhật chéo tùy yêu cầu.

### 33.3. Two-phase commit khác Raft consensus

**Two-phase commit (2PC)** là một giao thức điều phối commit nhiều participant: chuẩn bị (prepare) rồi quyết định commit/abort. Nó có tính chất **blocking** trong những mô hình lỗi nhất định nếu coordinator chết và các participant đã prepared, trừ khi có các cơ chế/giả thiết phục hồi bổ sung.

**Raft** giải quyết **thỏa thuận/nhân bản quyết định trong một group**, không tự biến 2PC thành một transaction xuyên các group. Hệ thống có thể kết hợp **replicated coordinator** với 2PC để tăng khả năng phục hồi quyết định, nhưng vẫn phải định nghĩa giao thức end-to-end.

### 33.4. Multi-Raft

Một hệ có thể chạy nhiều **Raft group** trên cùng tập máy cho các shard khác nhau. Điều này không tự tạo thứ tự tổng cho mọi dữ liệu toàn hệ; nó cung cấp nhiều **dòng thứ tự cục bộ theo group** cần được điều phối ở nghiệp vụ xuyên nhóm.

## 34. Bài toán throughput và latency của consensus

Quorum giúp safety nhưng tạo chi phí:

- Gửi message tới follower.
- Persist log trên các nút.
- Đợi quorum ACK và áp dụng state.
- Bầu leader lại khi cần.
- Truyền log/snapshot cho follower bị chậm.

### 34.1. Quorum có thể bị chi phối bởi follower chậm

Trong nhóm 3, leader cần 2/3, nên có thể commit với một follower nhanh và bỏ qua một follower chậm. Trong nhóm 5, leader cần 3/5; nếu chỉ có một follower phản hồi nhanh, không đủ quorum dù hai follower khác cuối cùng cũng sẽ phản hồi.

**Lưu ý:** leader phải **đếm chính nó nếu persistent state của nó đáp ứng yêu cầu**, không thể đếm một nút mạng chậm chỉ từ việc gửi request.

### 34.2. Latency theo round trip

Ở một leader ổn định, một lần replicate và nhận quorum ACK thường góp ít nhất một **round-trip mạng tới các follower cần thiết** vào đường phản hồi của write, bên cạnh storage fsync và thời gian xử lý.

Không có một con số ms chung cho mọi cụm: latency phụ thuộc khoảng cách địa lý, disk, batching, kernel/runtime, congestion và chính sách commit/ACK.

### 34.3. Batching

Leader có thể gộp nhiều commands vào một lần replicate để giảm số lần gửi/fync và tăng throughput, nhưng có thể làm một request phải **đợi batch**, tăng tail latency hoặc kích thước bộ đệm.

### 34.4. Pipelining

Một số triển khai cho nhiều AppendEntries đang bay (*in flight*) tới các follower để tận dụng băng thông/RTT. Phải giữ **ordering, matchIndex/nextIndex, backpressure và recovery** đúng khi response đến lệch thứ tự.

### 34.5. Hotspot leader

Nếu một group có tất cả writes qua leader, leader có thể là điểm nóng CPU/network/storage. Chia shard hoặc tối ưu state machine/log processing có thể giúp, nhưng tăng số group cũng tăng **metadata, election, compaction và cross-shard complexity**.

### 34.6. Tail latency và election

Một cụm có median write latency 10 ms vẫn có thể có p99 2 giây do GC pause, leader election, disk stall hoặc packet loss. Đo **p50/p95/p99, commit latency, leader changes và timeout rates** chứ không chỉ throughput.

## 35. Bảo mật message consensus

Đồng thuận crash-fault giả định các nút tuân thủ giao thức; hệ thống thực vẫn phải **chặn nút giả, sửa message và truy cập trái phép** ở tầng triển khai.

### 35.1. Danh tính và kênh

Các nhóm thường cần:

- Xác thực node identity, ví dụ mTLS với CA nội bộ.
- Giới hạn quyền kết nối/đề xuất theo membership.
- Bảo vệ private keys, credentials và rotation.
- Ghi audit cho thao tác thay membership, restore snapshot và force recovery.
- Xác thực client request và phân quyền command trước khi commit.

### 35.2. mTLS không phải BFT

Một node bị chiếm quyền có private key hợp lệ vẫn có thể tạo message ác ý. TLS chỉ xác thực **đường truyền/danh tính**, không biến Raft crash-fault thành một thuật toán Byzantine-tolerant.

### 35.3. Replay và message từ term cũ

Message cũ phải được xử lý theo **term, log index, identity, membership, session và state machine rules**, không chỉ dựa vào việc chúng đi qua TLS. RPC có thể được gửi lại hợp lệ khi timeout; server cần xử lý lặp theo protocol.

### 35.4. Quyền quản trị đặc biệt

Thao tác như **force leader, force quorum reset hoặc thay data directory** có thể làm mất an toàn nếu bỏ qua quy trình consensus. Không coi chúng là thao tác vận hành hằng ngày tương đương restart một process.

## 36. Python: tính majority và kiểm tra quorum giao nhau

Đoạn mã dưới đây **chỉ tính tập hợp và số học**, không gửi mạng hay thực hiện consensus.

```python
from itertools import combinations
from typing import Iterable


def majority_size(voters: int) -> int:
    if voters < 1:
        raise ValueError("Cần ít nhất một voter")
    return voters // 2 + 1


def tolerable_unavailable_voters(voters: int) -> int:
    return voters - majority_size(voters)


def majorities(voters: Iterable[str]) -> list[frozenset[str]]:
    ids = tuple(voters)
    if len(set(ids)) != len(ids):
        raise ValueError("Voter IDs phải khác nhau")
    q = majority_size(len(ids))
    result: list[frozenset[str]] = []
    for size in range(q, len(ids) + 1):
        for chosen in combinations(ids, size):
            result.append(frozenset(chosen))
    return result


assert majority_size(3) == 2
assert majority_size(5) == 3
assert tolerable_unavailable_voters(4) == 1

quorums = majorities(("A", "B", "C", "D", "E"))
assert all(left & right for left in quorums for right in quorums)
```

### 36.1. Quorum giao nhau chỉ là một mảnh của safety

Phép assert cuối kiểm tra **mọi cặp đa số có ít nhất một nút chung**. Nhưng chương trình này không có log, term, persistence, network hay election restriction. Nó **không chứng minh một hệ thực có thể dùng bất kỳ ACK majority nào để commit**.

### 36.2. Độ phức tạp

`majority_size` là O(1). Hàm `majorities` liệt kê **rất nhiều tập con**, có số lượng tăng theo cấp số mũ với N. Chỉ dùng để minh họa với **nhóm nhỏ**, không tạo toàn bộ quorum của hàng nghìn nút trong chương trình vận hành.

### 36.3. Kiểm tra phân hoạch

```python
voters = {"A", "B", "C", "D", "E"}
part1 = {"A", "B", "C"}
part2 = {"D", "E"}

assert len(part1) >= majority_size(len(voters))
assert len(part2) < majority_size(len(voters))
assert part1.isdisjoint(part2)
```

Kết quả nói **partition 1 đủ số lượng voter**, không chứng minh nó chắc chắn đã có leader, đã có log mới nhất hoặc mọi storage đang khỏe.

## 37. Python: mô hình state machine deterministic và dedup

Ví dụ mô phỏng **apply những entries đã được quyết định trước đó**. Nó **không** thực hiện election, quorum, commit hoặc network.

```python
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Enroll:
    request_id: str
    course_id: int
    student_id: int


@dataclass
class CourseState:
    capacity: dict[int, int] = field(default_factory=dict)
    students: dict[int, set[int]] = field(default_factory=dict)
    processed: dict[str, tuple[Enroll, str]] = field(default_factory=dict)

    def apply(self, command: Enroll) -> str:
        previous = self.processed.get(command.request_id)
        if previous is not None:
            old_command, old_result = previous
            if old_command != command:
                return "REQUEST_ID_CONFLICT"
            return old_result

        roster = self.students.setdefault(command.course_id, set())
        if command.course_id not in self.capacity:
            result = "NOT_FOUND"
        elif command.student_id in roster:
            result = "ALREADY_ENROLLED"
        elif len(roster) >= self.capacity[command.course_id]:
            result = "FULL"
        else:
            roster.add(command.student_id)
            result = "SUCCESS"

        self.processed[command.request_id] = (command, result)
        return result


commands = [
    Enroll("r1", 42, 100),
    Enroll("r2", 42, 200),
    Enroll("r1", 42, 100),  # Retry cùng command
]

def replay(commands: list[Enroll]) -> tuple[CourseState, list[str]]:
    state = CourseState(capacity={42: 1})
    results = [state.apply(command) for command in commands]
    return state, results


state_a, answers_a = replay(commands)
state_b, answers_b = replay(commands)

assert answers_a == ["SUCCESS", "FULL", "SUCCESS"]
assert answers_b == answers_a
assert state_a.students == state_b.students == {42: {100}}
```

### 37.1. Vì sao retry trả lại SUCCESS?

`r1` đã được quyết định và apply trước đó. Khi gặp chính xác cùng request ID/payload, state machine trả **outcome đã ghi nhận** thay vì tăng enrollment lần nữa.

### 37.2. Vì sao request ID trùng với payload khác phải báo lỗi?

Hai thao tác khác nhau dùng chung một ID không được coi là cùng lệnh. Trả `REQUEST_ID_CONFLICT` giúp tránh dùng kết quả của request cũ cho request mới.

### 37.3. Thứ tự command vẫn quyết định ai thắng

Nếu đảo `r1` và `r2` trong log, học viên 200 có thể được chấp nhận trước. Đồng thuận **chọn thứ tự**, state machine **áp luật chỗ còn trống**. Không có thứ tự thực thi chung thì các replica có thể đưa ra kết quả khác.

### 37.4. Cảnh báo về mô hình

Hàm này giả định log đã committed, snapshot chứa `capacity/students/processed`, và mọi replica dùng cùng dữ liệu/mã. Nó không xử lý crash, term, storage hoặc lệnh `CreateCourse`; **không dùng nó làm implementation Raft thực**.

## 38. Python: quy tắc vote up-to-date (mô phỏng)

Một phép so nhỏ hỗ trợ ghi nhớ election restriction:

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class LogTail:
    last_term: int
    last_index: int


def candidate_is_up_to_date(
    candidate: LogTail,
    local: LogTail,
) -> bool:
    return (
        candidate.last_term,
        candidate.last_index,
    ) >= (
        local.last_term,
        local.last_index,
    )


assert candidate_is_up_to_date(
    LogTail(4, 8), LogTail(3, 20)
)
assert not candidate_is_up_to_date(
    LogTail(3, 20), LogTail(4, 8)
)
assert candidate_is_up_to_date(
    LogTail(4, 9), LogTail(4, 8)
)
```

**Đây chỉ là phần kiểm tra một điều kiện** của RequestVote. Nó **không** kiểm tra term RPC, `votedFor`, persistence, membership, timer hay network; không thể dùng hàm này để bầu leader thật.

## 39. Case study: đồng thuận cho tiến độ và đăng ký lớp

Nền tảng học tập gồm:

```text
Student clients
       |
       v
API gateway --request routing--> Replicated course service
                                     |
                          Raft group 3 voters
                          A (leader), B, C
                                     |
                          Course state machine
                          capacity, roster, request IDs
                                     |
                          Audit/outbox --> event consumers
```

Mục tiêu nghiệp vụ:

1. Mỗi lớp có số người học tối đa là `capacity`.
2. Một học viên chỉ được đăng ký **một lần** theo mô hình dữ liệu này.
3. Sau khi trả `SUCCESS`, yêu cầu đã có kết quả được commit đúng giao thức.
4. Retry sau timeout không tạo thêm đăng ký.
5. Một nút chết không được làm mất kết quả đã cam kết, trong fault model đã xác định.

### 39.1. Luồng bình thường

```text
Cluster = {A,B,C}, A leader term 8, quorum=2.
Capacity(course=42)=1.

Client X -> A: Enroll(req=RX, student=X, course=42)
A append log index 70 term 8.
A and B persist index 70; C chậm.
A commit index 70 (term hiện tại, majority 2/3).
State machine apply RX: SUCCESS; roster={X}.
A trả SUCCESS cho X.
```

**Tất cả nội dung trên là tình huống giả định.** Không phải kết quả benchmark hoặc kết quả đã chạy trên cluster.

### 39.2. Y gửi yêu cầu trong lúc C chưa bắt kịp

```text
Client Y -> A: Enroll(req=RY, student=Y, course=42)
A append index 71 term 8, replicate tới B.
Entry 71 commit, apply sau index 70 -> FULL.
A trả FULL cho Y.
```

Không cần đợi C nếu quorum được thỏa. Khi C hồi phục, nó nhận entries theo thứ tự và apply `RX` trước `RY`, dẫn tới cùng roster.

### 39.3. A chết sau commit, trước ACK

```text
RX đã commit tại index 70 trên A+B.
A chết trước khi gửi SUCCESS.
Client X không biết kết quả.
B/C bầu leader mới sau khi có quorum, nếu đủ điều kiện log.
Client X retry cùng request_id=RX.
```

Leader mới phải giữ entry đã commit theo Leader Completeness. **State machine đã dedup RX** có thể trả lại `SUCCESS` mà không thêm chỗ lần hai.

Nếu ứng dụng không lưu `request_id`/outcome trong trạng thái được nhân bản, log consensus vẫn đúng nhưng nghiệp vụ có thể **xử lý trùng request**.

### 39.4. A mất quorum nhưng chưa chết

```text
A bị cô lập.
B và C còn liên lạc, có quorum 2/3.
B/C bầu leader mới khi vote/log conditions cho phép.
A vẫn nhận request nhưng không thể có quorum mới.
```

A có thể trả **not leader/unavailable/timeout** cho request mới, hoặc vẫn tự nhận leader cũ cho tới khi biết term cao hơn; **không được commit** entry mới khi không có quorum theo protocol.

### 39.5. Tránh trạng thái “gửi mail thành công khi transaction còn pending”

Ứng dụng không nên gửi email xác nhận ngay khi leader **mới append uncommitted entry**. Một thiết kế:

1. Replicated state machine commit và apply enrollment.
2. Ghi **ý định thông báo** trong state hoặc outbox phù hợp.
3. Relay xử lý thông báo sau quyết định bền.
4. Consumer chống gửi trùng trong phạm vi có thể bằng idempotency/reconciliation.

Thư thông báo là side effect bên ngoài; không được giả định Raft rollback email nếu entry sau đó không được commit.

### 39.6. Nâng cấp quy tắc “lớp đầy”

Nếu hệ còn hỗ trợ:

- Hủy đăng ký.
- Đăng ký danh sách chờ.
- Ưu tiên học viên theo tiêu chí.
- Thay capacity của khóa học.
- Chuyển chỗ giữa các lớp.

thì state machine cần lệnh và bất biến bổ sung. Ví dụ `Cancel(X)` phải giảm số chỗ **một lần**, còn `Enroll(X)` gửi lại sau khi đã hủy không thể tự được coi là “same request” nếu mang ID mới và nghiệp vụ cho phép đăng ký lại.

### 39.7. Không nhầm consensus với công bằng lịch tiếp nhận

Leader có thể quyết định thứ tự hai request chồng lấp **không trùng thứ tự timestamp trên máy client**. Nếu nghiệp vụ hứa xử lý theo quy tắc công bằng đặc biệt (ví dụ một queue đặt trước có thứ tự được xác thực), phải **đưa quy tắc đó thành dữ liệu và logic được đồng thuận**, không chỉ dựa vào ai kết nối TCP trước.

## 40. Chẩn đoán một cụm Raft mất khả năng ghi

Giả sử API bắt đầu trả `503 Service Unavailable` cho writes, trong khi vài node vẫn hoạt động. Runbook khái quát:

### 40.1. Bước 1 — Xác định scope

- Cluster/group nào bị ảnh hưởng?
- Nhiều Raft group hay chỉ một shard?
- Có bao nhiêu **voter thực tế**, quorum là bao nhiêu theo **membership đang hiệu lực**?
- Client đang gọi leader, follower hay qua proxy?
- Lỗi đọc cũng xảy ra hay chỉ linearizable writes?

### 40.2. Bước 2 — Quan sát election

- Leader ID/term hiện tại ở từng nút (chú ý thời điểm đo).
- Tốc độ tăng term và leader changes.
- Election timeouts, failed votes, split votes.
- Có follower bị pause CPU/GC hoặc mạng chập chờn?
- Có leader nhận message **higher term** và step down?

Không dùng một ảnh chụp “A leader” làm bằng chứng rằng toàn hệ **đồng thời** công nhận A theo một term nhất quán.

### 40.3. Bước 3 — Xác định quorum

Với N=5, q=3. Nếu chỉ hai voter có thể trao đổi RPC bền vững, cluster **không đủ khả năng commit log mới**. Kiểm tra network connectivity, membership, identity và tình trạng storage trên từng voter.

**Không “sửa nhanh” bằng cách sửa file local để hạ quorum** khi chưa theo thủ tục recovery riêng của hệ, vì có thể tạo một lịch mới xung đột với log đã committed.

### 40.4. Bước 4 — So index

Quan sát theo tài liệu engine:

- `lastLogIndex` và `lastLogTerm`.
- `commitIndex` và `lastApplied`.
- `matchIndex` / `nextIndex` từ leader tới follower nếu có.
- Lag của follower, thời gian fsync và errors.
- Snapshot transfer/compaction progress.

Một follower có `lastLogIndex` cao nhưng entries chưa commit **không nhất thiết mới hơn theo election restriction** so với follower có `lastLogTerm` cao.

### 40.5. Bước 5 — Bảo toàn dữ liệu

Trước khi thay node hay restore snapshot, cần:

1. Xác định những entries **đã commit**.
2. Xác định tính bền vững của storage/snapshot.
3. Sao lưu hoặc chụp trạng thái theo quy trình hệ thống.
4. Không xóa/ghi đè dữ liệu của nhiều voter cùng lúc.
5. Đưa node mới vào bằng membership protocol được hỗ trợ.

### 40.6. Bước 6 — Kiểm tra sau khôi phục

Sau khi đủ quorum và có leader ổn định:

- Các write mới **được commit và trả outcome đúng**.
- Không mất entries đã acknowledged.
- Follower dần bắt kịp commitIndex/apply.
- Không có election storm hoặc fsync/timeout quá hạn.
- Client retry không tạo tác động trùng.
- Snapshot/backup và giám sát hạn mức còn hoạt động.

## 41. Fault injection và kiểm thử an toàn của đồng thuận

Không cần cố làm hỏng cluster sản xuất. Thử nghiệm nên dùng **môi trường cách ly**, simulator hoặc mô hình kiểm chứng, với dữ liệu không nhạy cảm.

### 41.1. Các lịch cần kiểm thử

| Tình huống | Hành vi đúng cần quan sát |
| --- | --- |
| Leader crash trước append | Không được ACK commit cho entry chưa tồn tại |
| Leader crash sau local append, trước quorum | Entry chưa đủ quyết định có thể bị bỏ, không được ACK sai |
| Leader crash sau quorum commit, trước client ACK | Retry không lặp tác động nghiệp vụ |
| Follower nhận AppendEntries term cũ | Từ chối theo term rules |
| Hai candidate cùng term | Không thể có hai majority leaders được bầu hợp lệ |
| Message `RequestVote` đến trễ | Không phá quy tắc `currentTerm`/`votedFor` |
| Follower có log dài nhưng term cuối cũ | Vote dựa `lastLogTerm` trước `lastLogIndex` |
| Follower log có suffix xung đột | Reconcile mà không làm mất committed prefix |
| Cluster tách 3–2 (N=5) | Chỉ phía có quorum có thể commit mới |
| Thiểu số cố phục vụ linearizable read | Phải dùng thủ tục đúng hoặc từ chối/đọc stale có nhãn |
| Nút restart sau vote | Không bầu hai leader cùng term vì quên vote |
| Node phục hồi từ snapshot | Restore state/dedup đúng index, replay suffix |
| Thay membership giữa partition | Không cho hai config tách rời cùng commit |
| Disk fsync thất bại | Không báo ACK bền thành công giả |
| Duplicate client request | Dedup/outcome ổn định theo request ID |
| Backend ngoài nhận stale-leader action | Fencing token/authority check nếu cần |

### 41.2. Điều cần assert

Không chỉ đo “có leader sau X giây”:

- **Election Safety:** tối đa một leader được bầu hợp lệ trong một term.
- **Log Matching:** cùng index và term thì prefix khớp.
- **Leader Completeness:** entries đã commit tồn tại trong mọi leader về sau.
- **State Machine Safety:** không hai replica apply command khác nhau tại cùng index đã committed.
- **Application invariants:** ví dụ không vượt capacity, không điểm bị cộng trùng.
- **Progress khi điều kiện đủ:** có eventual election/commit sau khi mạng ổn định và đủ quorum, theo giả thiết cụ thể.

### 41.3. Property-based và model checking

Một state machine nhỏ có thể được mô hình hóa với **message reorder/drop/duplicate, crash/restart và timers**. Với hệ production, các kỹ thuật formal specification/model checking (ví dụ đặc tả kiểu TLA+) có thể giúp kiểm tra những lịch hiếm khó tái hiện bằng test thông thường.

**Chạy một lần 100 request thành công không chứng minh thuật toán an toàn với mọi lịch mạng.** Tương tự, một test simulator với tập lịch hữu hạn cũng không tự là chứng minh hình thức cho toàn hệ.

### 41.4. Chaos testing không thay khả năng phục hồi dữ liệu

Khi thử kill process hoặc phân hoạch network trên môi trường staging, cần quan sát **durability, commit status và client outcomes**; đừng chỉ nhìn dashboard “service trở lại xanh”. Kiểm thử không được dùng cách xóa data directories ngẫu nhiên khi chưa có kế hoạch recovery.

## 42. Những hiểu nhầm thường gặp

| Hiểu nhầm | Vấn đề | Cách hiểu đúng |
| --- | --- | --- |
| Replicate ba bản sao thì luôn nhất quán | Chưa có thứ tự/commit chung | Cần protocol consensus và state machine đúng |
| Leader election tự đồng nghĩa consensus | Leader có thể cũ/chưa đủ quorum | Term, vote restriction, replication, commit |
| Không thấy heartbeat nghĩa leader chết | Có thể mạng chậm/partition | Failure suspicion chứ không phải chứng minh |
| Mọi node đều thấy cùng message theo thứ tự | Network có reorder/loss | Commit log quyết định thứ tự chung |
| Log có entry nghĩa entry đã committed | Có thể chỉ append local | Quorum + term rules |
| Majority ACK bất kỳ đủ commit | Term, config, log match, durability quan trọng | Theo chính xác protocol |
| Leader được bầu mới có log dài nhất theo index | Term cuối được ưu tiên | So `(lastTerm,lastIndex)` |
| Term là đồng hồ thời gian thực | Term là logical generation | Không so term với ngày giờ |
| Leader cũ tự biết bị mất quyền ngay | Có thể vẫn bị cô lập | Chặn commit nhờ quorum/term; fence external effects |
| Hai leader tự nhận vai trò là safety hỏng | Có thể thuộc term khác nhau, một bên không có quorum | Phân biệt niềm tin local và quyền commit |
| Ba node chịu được hai lỗi | Quorum 2/3 | Chỉ chịu tối đa một voter không khả dụng |
| Bốn node chịu được hai lỗi | Quorum 3/4 | Chỉ chịu một lỗi voter |
| Có quorum nên chắc chắn có tiến triển ngay | Election có thể lặp/chậm | Liveness cần ổn định/timing assumptions |
| Entry term cũ trên majority luôn commit được | Raft có quy tắc current-term commit | Commit current-term entry để kéo prefix |
| Follower đã nhận leaderCommit nên đã apply xong | Apply có thể trễ | Theo dõi `lastApplied` |
| Máy nhanh hơn được quyền thành leader | Vote dựa term, log freshness, majority | Performance không là quy tắc bầu duy nhất |
| Snapshot có thể bỏ dedup map | Retry tạo tác động trùng sau recovery | Snapshot state cần thiết |
| Tắt verify mTLS không ảnh hưởng safety | Node giả có thể gửi RPC | Identity và trust boundaries quan trọng |
| mTLS biến Raft thành BFT | Nút đúng identity vẫn có thể hành động Byzantine | Fault model phải phù hợp |
| Consensus một shard đảm bảo transaction mọi shard | Mỗi group có log riêng | Cần cross-shard protocol |
| 2PC và Raft cùng là một thứ | Transaction commit khác quyết định replicated log | Có thể phối hợp nhưng không đồng nhất |
| Leader local read luôn tuyến tính | Leader có thể stale | ReadIndex/quorum hoặc lease đủ điều kiện |
| Follower read luôn mới | Follower có thể lag | Định nghĩa read consistency |
| Thứ tự log phải theo timestamp client | Clock có thể lệch; request chồng lấp | Nêu real-time/causal contract |
| Lamport timestamp tự tạo consensus | Chỉ tạo đồng hồ logic/quan hệ thứ tự | Cần agreement và commit |
| Serializability luôn là linearizability | Khác real-time constraints | Phân biệt transaction vs single operations |
| Raft bảo đảm không lặp email | Side effect ngoài state machine | Outbox/idempotency |
| Client timeout nghĩa lệnh chưa commit | Response có thể mất sau commit | Request ID và truy vấn trạng thái |
| CAP nghĩa “chỉ được chọn bất kỳ hai” | C/A/P có định nghĩa cụ thể khi partition | Diễn đạt hành vi theo tình huống |
| FLP nói consensus bất khả thi thực tế | Giới hạn guaranteed termination trong mô hình | Safety và eventual progress với giả thiết |
| Replica ở cùng host = ba fault domains | Lỗi host chung có thể hạ tất cả | Phân bố theo failure domains |
| Tất cả node replicate cùng lệnh là backup đủ | Xóa nhầm cũng được replicate | Backup/PITR/audit độc lập |

## 43. Bài tập vận dụng có lời giải

### Bài 1 — Replication không phải đồng thuận

**Đề:** Ba nút giữ ba bản sao của một bộ đếm. A và B đồng thời cập nhật theo giá trị local rồi gửi bản sao sang C. Vì sao có thể mất một lượt tăng?

**Lời giải:** A và B có thể cùng đọc 10, cùng ghi 11; replication chỉ phát tán giá trị 11 mà **không thống nhất thứ tự hai lệnh tăng**. Cần thiết kế state machine với log thứ tự và cập nhật cộng dồn đúng.

### Bài 2 — Định nghĩa consensus

**Đề:** Tại sao đồng thuận không đơn giản là chọn máy có IP nhỏ nhất làm leader?

**Lời giải:** Một quy tắc ID không bảo đảm **chỉ một máy được quyền commit**, không bảo vệ entries đã committed và không giải quyết mạng phân hoạch. Cần term, quorum, election/log safety và durability.

### Bài 3 — Safety và liveness

**Đề:** Cluster không có quorum nên từ chối ghi mới. Nó đã vi phạm safety chưa?

**Lời giải:** **Chưa.** Nó có thể mất **liveness/availability** cho writes nhưng vẫn giữ safety bằng cách không quyết định entry khi không đủ bằng chứng.

### Bài 4 — Quorum 3 voter

**Đề:** Với N=3 voter, cần bao nhiêu phiếu để bầu leader?

**Lời giải:** `q=⌊3/2⌋+1=2`. Candidate có thể tính **phiếu của chính mình** nếu đã vote theo giao thức.

### Bài 5 — Quorum 5 voter

**Đề:** Với N=5 voter, q bao nhiêu và có thể thiếu tối đa bao nhiêu voter mà vẫn đạt đa số?

**Lời giải:** `q=3`, có thể thiếu tối đa `5−3=2` voter, nếu ba voter còn lại có thể liên lạc và hoạt động đúng.

### Bài 6 — Quorum 4 và 5

**Đề:** Tại sao nhóm 4 voter không có khả năng chịu nhiều lỗi voter hơn nhóm 3?

**Lời giải:** N=4 cần 3/4, chỉ thiếu 1; N=3 cần 2/3, cũng chỉ thiếu 1. Nhóm 5 cần 3/5, mới chịu được 2.

### Bài 7 — Giao quorum

**Đề:** Chứng minh không thể có hai tập con độc lập kích thước 3 trong tập 5 voter.

**Lời giải:** Hai tập độc lập sẽ có tổng 6 phần tử khác nhau, lớn hơn 5; mâu thuẫn. Vì vậy **hai majority quorums phải giao nhau**.

### Bài 8 — Đủ giao nhau đã là consensus chưa?

**Đề:** Hai quorum có phần giao nhau. Chỉ điều đó đã bảo đảm không commit hai log xung đột?

**Lời giải:** **Không.** Protocol còn phải ràng buộc **vote, term, log consistency, persistence và commit rules** để nút thuộc phần giao cung cấp thông tin an toàn.

### Bài 9 — Partition 3–2

**Đề:** Cluster 5 voter bị tách 3 và 2. Bên nào có thể commit command mới trong membership cố định?

**Lời giải:** Chỉ phía có **3 voter** có thể thỏa majority theo quy tắc; phía 2 voter không được commit. Bên 3 voter còn phải đáp ứng điều kiện election/log/storage.

### Bài 10 — Follower đọc dữ liệu cũ

**Đề:** Follower C chưa apply entry 10, trong khi leader đã commit/apply entry 10. C trả kết quả của entry 9 cho client. Có thể gọi đó là linearizable read không?

**Lời giải:** Không mặc định. Nếu client đọc sau write đã hoàn tất, trả phiên bản cũ có thể **vi phạm linearizability**. Cần ReadIndex/quorum/lease protocol phù hợp hoặc công bố stale-read.

### Bài 11 — Một term có hai leader được bầu?

**Đề:** Với 5 voter, hai candidate khác nhau có thể cùng thu 3 phiếu hợp lệ trong cùng term khi mỗi voter chỉ bỏ một phiếu không?

**Lời giải:** **Không.** Hai quorum ba phiếu giao nhau, voter thuộc giao sẽ phải vote hai candidate trong cùng term, trái quy tắc bền.

### Bài 12 — Hai leader cùng tin mình đúng

**Đề:** A tin mình leader term 7 khi đã bị cô lập; B được bầu leader term 8. Sự tồn tại hai niềm tin đó tự chứng minh split-brain commit?

**Lời giải:** **Không.** Niềm tin local có thể trễ; A thiếu quorum để commit mới, B dùng term/quorum hiện hành. Phải đánh giá **các quyết định committed**, không chỉ nhãn role.

### Bài 13 — Điều kiện log up-to-date

**Đề:** A có last tail (term=4,index=8), B có (term=3,index=20). Theo Raft, log nào up-to-date hơn?

**Lời giải:** **A**, vì so `lastLogTerm` trước và 4>3. Index chỉ xét khi term cuối bằng nhau.

### Bài 14 — Tie-break theo index

**Đề:** Hai tail là (term=5,index=100) và (term=5,index=103). Tail nào mới hơn theo RequestVote?

**Lời giải:** Tail index **103** vì term bằng nhau và index cao hơn.

### Bài 15 — Vote sau crash

**Đề:** Voter đã gửi vote cho A term 9 nhưng chưa lưu `votedFor`; crash/restart rồi vote cho B term 9. Rủi ro?

**Lời giải:** Nút bỏ **hai phiếu trong cùng term**, phá lập luận election safety. Phải persist `currentTerm/votedFor` đúng trước khi phản hồi.

### Bài 16 — AppendEntries prefix

**Đề:** Leader gửi entry index 8 với `prevLogIndex=7, prevLogTerm=4`; follower có index 7 nhưng term=3. Có thể append ngay không?

**Lời giải:** **Không.** Follower từ chối vì tiền tố không khớp; leader điều chỉnh nextIndex/retry để đồng bộ đúng.

### Bài 17 — Log chưa commit bị thay thế

**Đề:** Một follower có entry X chưa commit ở index 20 của term cũ. Leader mới có entry Y cùng index thuộc term mới. Có thể X bị xóa?

**Lời giải:** Có thể, theo reconciliation rules nếu X **chưa commit** và log của leader mới hợp lệ. **Không được xóa một prefix đã committed**.

### Bài 18 — Mốc append và commit

**Đề:** Leader lưu entry ở đĩa riêng, nhưng chưa có ACK nào từ follower trong cụm 3 voter. Nó đã có đa số chưa?

**Lời giải:** **Chưa**; mới 1/3. Không được báo committed chỉ từ append local.

### Bài 19 — Majority của current term

**Đề:** Một entry current term đã được lưu bền ở leader và một follower trong cụm 3 voter, với matching prefix và điều kiện protocol. Có thể commit không?

**Lời giải:** Có thể, vì 2/3 đạt quorum và entry thuộc **current term** của leader. Cần leader nắm bằng chứng nhân bản đúng và thỏa đầy đủ quy tắc.

### Bài 20 — Entry term cũ

**Đề:** Leader term 7 thấy entry term 5 trên majority. Nó có được advance commitIndex **chỉ bằng phép đếm này** theo Raft tiêu chuẩn không?

**Lời giải:** **Không.** Raft advance commitIndex bằng majority count cho **entry thuộc current term**; khi một entry term 7 được commit, prefix term cũ trước nó cũng được commit.

### Bài 21 — CommitIndex và lastApplied

**Đề:** `commitIndex=50`, `lastApplied=47`. Replica có thể trả kết quả state machine ở index 50 ngay không?

**Lời giải:** Không thể nếu kết quả yêu cầu đã apply qua 50; nó còn phải apply **48,49,50 theo đúng thứ tự**. Commit và apply là hai mốc khác nhau.

### Bài 22 — Nút nhận heartbeat

**Đề:** Một follower vừa nhận heartbeat term hiện tại. Nó có chắc chứa và apply mọi committed entry?

**Lời giải:** **Không.** Có thể follower đang lag hoặc chưa apply; phải xét `leaderCommit`, local log và `lastApplied`.

### Bài 23 — Lệnh không deterministic

**Đề:** Entry log là `AssignSeat(student, random())`, mỗi replica tự tạo random. Điều gì có thể xảy ra?

**Lời giải:** Các replica tạo seat khác nhau dù cùng log. Nên đưa **seat ID được quyết định** vào command, hoặc có cách tạo ngẫu nhiên deterministic được chỉ định rõ.

### Bài 24 — Quorum và thời gian thực

**Đề:** Client A nhận ACK của write X, sau đó client B bắt đầu linearizable read. Read có được trả state cũ trước X không, giả sử không có write ngược sau đó?

**Lời giải:** **Không.** Linearizability phải tôn trọng real-time order của các operation không chồng lấp; read phải nhìn X hoặc state mới hơn hợp lệ.

### Bài 25 — Concurrent operations

**Đề:** Hai client gửi commands X,Y gần như cùng lúc, chưa ai nhận ACK khi request còn lại bắt đầu. Log có bắt buộc X trước Y theo timestamp local?

**Lời giải:** Không. Chúng **chồng lấp**, hệ có thể chọn một thứ tự hợp lệ tùy protocol/logic, không dựa vào wall-clock của hai client.

### Bài 26 — Lamport clock

**Đề:** Nút B có Lamport clock 10, nhận message clock 7. Sau event nhận, clock mới?

**Lời giải:** `max(10,7)+1=11`.

### Bài 27 — Thứ tự Lamport

**Đề:** Nếu `L(a)=3` và `L(b)=9`, có chứng minh a gây ra b không?

**Lời giải:** **Không.** `a→b` kéo theo `L(a)<L(b)`, nhưng chiều ngược không đúng; a và b có thể concurrent.

### Bài 28 — Linearizable vs serializable

**Đề:** Một hệ DB có serializable transactions. Có thể suy mọi thao tác đọc/ghi ở API ngoài DB là linearizable?

**Lời giải:** Không. Serializability không tự áp đặt **thứ tự real-time** và không bao trùm cache, replica hay side effects. Cần thiết kế strict serializability/linearizable API nếu đó là hợp đồng.

### Bài 29 — Timeout và duplicate

**Đề:** `AwardPoints(X,+10)` commit nhưng client timeout, sau đó retry cùng lệnh với request ID mới. Raft có tự ngăn cộng 20 không?

**Lời giải:** Không. Hai entry hợp lệ vẫn có thể được commit. Cần **request ID ổn định và dedup replicated state**, hoặc cơ chế idempotency nghiệp vụ tương đương.

### Bài 30 — Dedup sau snapshot

**Đề:** Snapshot chỉ lưu `scores` nhưng bỏ `processed_request_ids`. Sau restore, client retry lệnh cũ. Rủi ro?

**Lời giải:** Replica có thể xử lý lệnh **lần nữa** vì quên đã xử lý. Dedup state cần nằm trong snapshot hoặc được dựng lại bằng cơ chế an toàn tương đương.

### Bài 31 — External fencing

**Đề:** Leader cũ có term 5 vẫn gọi một object store ngoài Raft; leader mới term 6 cũng ghi object đó. Object store không kiểm tra term. Raft có tự chặn lần ghi cũ?

**Lời giải:** Không. Cần **fencing token** và logic kiểm tra tại resource, hoặc đưa tác động qua quy trình commit/outbox có bảo đảm phù hợp.

### Bài 32 — Fencing token

**Đề:** Storage đã chấp nhận generation 22; yêu cầu mang generation 21 tới sau. Với policy fencing đơn điệu, xử lý thế nào?

**Lời giải:** **Từ chối** token 21 và không cho nó ghi đè state do holder mới hơn quản lý. Việc so token cần thực hiện theo cơ chế atomic/đáng tin cậy ở storage.

### Bài 33 — Raft và Paxos

**Đề:** Trong Paxos single-decree, proposer thấy acceptor trong quorum đã accept một proposal có number cao nhất. Nó có được bỏ qua giá trị đó và tùy chọn giá trị khác không?

**Lời giải:** Theo classic Paxos, nó phải đề xuất **giá trị của accepted proposal có số cao nhất** trong các phản hồi phù hợp, nhằm bảo vệ tính duy nhất của giá trị chosen.

### Bài 34 — BFT

**Đề:** Một cluster Raft 5 voter dùng mTLS, có thể chịu một node gửi ACK/log giả một cách có chủ đích mà vẫn hưởng mọi bảo đảm crash-fault Raft không?

**Lời giải:** **Không có bảo đảm đó** theo mô hình Raft tiêu chuẩn. mTLS xác thực danh tính nhưng không ngăn node hợp lệ nói dối; cần fault model và giao thức Byzantine phù hợp.

### Bài 35 — Thay membership

**Đề:** Cũ `{A,B,C}`, mới `{C,D,E}`. Hai majority `{A,B}` và `{D,E}` có giao nhau không? Rủi ro?

**Lời giải:** **Không giao nhau**. Nếu hai cấu hình được phép commit độc lập trong lúc chuyển đổi, có thể quyết định xung đột. Cần joint consensus hoặc reconfiguration protocol an toàn.

### Bài 36 — Learner

**Đề:** Thêm một learner mới vào nhóm 3 voter. Có được tính learner này là phiếu thứ hai trong majority 2/3 trước khi promote không?

**Lời giải:** Không. Learner sao chép nhưng **không vote**, chỉ được tính khi membership thay đổi hợp lệ để nó thành voter.

### Bài 37 — Snapshot

**Đề:** Snapshot tại index 100, log còn entries 101–105. Khi recovery, có nên apply lại từ index 1 không?

**Lời giải:** Sau khi nạp snapshot nhất quán đến 100, cần replay **phần log committed sau 100** theo quy trình. Apply lại 1–100 không đúng nếu snapshot đã chứa tác động đó mà không có cơ chế đặc biệt.

### Bài 38 — Shard

**Đề:** Một DB dùng G1 Raft cho account A, G2 cho account B. G1 commit trừ tiền nhưng G2 chưa commit cộng tiền. Có thể gọi hai thay đổi là một transaction nguyên tử chưa?

**Lời giải:** Không. Mỗi group có log riêng; cần **cross-shard transaction/saga/coordination** phù hợp.

### Bài 39 — FLP

**Đề:** FLP có nói “không thể vận hành consensus trong thực tế” không?

**Lời giải:** **Không.** Nó giới hạn **guaranteed termination trong mọi lịch** của mô hình xác định, bất đồng bộ với crash. Giao thức thực dựa trên điều kiện tiến triển, timeout và randomness.

### Bài 40 — CAP

**Đề:** Trong partition 3–2 của cluster 5 voter, phía hai voter từ chối writes để tránh split-brain. Điều này phản ánh đánh đổi gì?

**Lời giải:** Giữ tính nhất quán/safety bằng cách **không đáp ứng thành công writes** ở phía không có quorum. Hệ không đạt availability cho mọi phía partition theo định nghĩa mô hình, dù hai node còn sống.

### Bài 41 — Đọc local leader

**Đề:** Node A từng là leader nhưng bị cô lập; nó vẫn trả giá trị local cho read mới. Nếu client cần linearizability thì thiếu điều gì?

**Lời giải:** Thiếu xác nhận **A vẫn có thẩm quyền và state đã apply đủ**, ví dụ ReadIndex/quorum confirmation hoặc lease có đủ giả thiết.

### Bài 42 — Kiểm thử sự kiện crash

**Đề:** Test chỉ assert “sau khi kill leader, leader khác xuất hiện”. Có đủ kiểm tra consensus safety không?

**Lời giải:** Chưa. Phải assert **committed log không phân kỳ, không mất ACKed writes, không apply hai command khác nhau cùng index**, và các yêu cầu retry không làm hỏng invariant.

## 44. Checklist thiết kế, triển khai và vận hành

Trước khi tuyên bố một dịch vụ phân tán sử dụng đồng thuận đúng và đủ tin cậy, hãy kiểm những câu hỏi sau.

### 44.1. Mô hình dữ liệu và mục tiêu nhất quán

1. **Bất biến nào** cần giữ, ví dụ không đăng ký vượt capacity hay không cộng điểm hai lần?
2. Những command nào phải được quyết định trong **cùng log/consensus group**?
3. Lệnh có **deterministic** với mọi replica và cùng trạng thái ban đầu?
4. Nguồn nondeterminism (clock, random, HTTP, DB ngoài) đã được xử lý thành input được thống nhất chưa?
5. API hứa **linearizable, sequential, bounded-staleness hay eventual reads**?
6. Khi client timeout sau commit, ứng dụng xác định outcome qua **request ID/idempotency** thế nào?
7. Trạng thái dedup có được **replicate, snapshot và phục hồi** đúng không?
8. Có external side effect nào phải đi qua **outbox/fencing/reconciliation** không?

### 44.2. Quorum và fault model

9. Cluster có bao nhiêu **voter thực**, quorum tính theo **membership hiện hành** là bao nhiêu?
10. Số node được thiết kế để không khả dụng tối đa có khớp `q=⌊N/2⌋+1`?
11. Các node nằm trên những **failure domains độc lập** theo mục tiêu dịch vụ chưa?
12. Mô hình xử lý **crash/partition** hay cần chống **Byzantine behavior**?
13. Nút bị partition không đủ quorum có được ngăn commit **entry mới**?
14. Có đường nào trả write ACK **trước majority commit** không?
15. Có monitoring để phân biệt **network partition, slow node, disk stall và CPU throttling**?

### 44.3. Election và log safety

16. `currentTerm` và `votedFor` có persist **trước khi phản hồi RPC** theo protocol?
17. Candidate có được kiểm tra **lastLogTerm rồi lastLogIndex**, thay vì chỉ index?
18. Voter có thể bỏ **hai phiếu cho hai candidate khác nhau cùng term** sau restart không?
19. Khi nhận term cao hơn, leader/candidate có **step down** đúng cách?
20. Follower có kiểm tra `prevLogIndex` và `prevLogTerm` trước khi append?
21. Đuôi log xung đột có được sửa mà không làm mất **committed prefix**?
22. Leader có dùng đúng **current-term commit restriction**?
23. `commitIndex` và `lastApplied` có được phân biệt và apply theo index?
24. Leader cũ gọi tài nguyên ngoài protocol có bị **fencing** không?
25. Election timeout, heartbeat và pre-vote (nếu có) đã được cấu hình theo tải thực?

### 44.4. Durability và recovery

26. ACK từ follower có ý nghĩa **durable** đúng fault model hay chỉ đã nhận vào RAM?
27. Log record, term và vote được bảo vệ trước **torn write/corruption/crash** bằng storage engine thích hợp?
28. Snapshot chứa **state, lastIncludedIndex/term, dedup, cấu hình liên quan** với ranh giới nhất quán?
29. Sau recovery, node có tránh **apply entry chưa committed**?
30. Nếu follower chậm hơn phần log đã compact, **InstallSnapshot** có làm việc đúng?
31. Khi thay một node mất sạch data, quy trình có ngăn **trùng node ID/nhầm membership**?
32. Có **backup/PITR/audit** độc lập với consensus replication?

### 44.5. API và tích hợp

33. Clients có cơ chế khám phá/retry leader mà không tạo **retry storm**?
34. Khi không có quorum, API trả **unavailable/timeout** phù hợp thay vì ACK giả?
35. ReadIndex hoặc cơ chế đọc nhất quán có chờ **state machine apply tới index cần thiết**?
36. Những request **chồng lấp** có luật thứ tự rõ ràng theo sản phẩm?
37. Khi shard chứa nhiều Raft groups, cross-shard updates có **transaction/saga** phù hợp?
38. Side effect ngoài DB đã dùng outbox/idempotency khi cần?
39. Replica reads/stale caches có hợp đồng **freshness** rõ với client?

### 44.6. Hiệu năng và bảo mật

40. Metrics có **leader changes, term changes, quorum RTT, append latency, fsync latency**?
41. Có quan sát **commitIndex–lastApplied lag**, follower matchIndex lag và snapshot transfer?
42. Có giới hạn queue, lượng command in flight và kích thước batch để tránh OOM?
43. Có đo **throughput, p95/p99 write/read latency, election latency** dưới tải và lỗi?
44. Các RPC consensus có xác thực node identity, phân quyền membership và bảo vệ kênh?
45. Thay đổi cấu hình/force recovery có quyền quản trị, audit và quy trình an toàn?
46. Đã kiểm thử **network drop/reorder/duplicate, crash/restart, delayed messages và split votes**?
47. Đã kiểm tra những **bất biến nghiệp vụ** chứ không chỉ “leader xuất hiện”?
48. Đã nói rõ những bảo đảm **ngoài phạm vi** của fault model chưa?

### Bảng tóm tắt khái niệm

| Thuật ngữ | Ý nghĩa ngắn |
| --- | --- |
| **Consensus** | Quyết định nhất quán về giá trị/chuỗi lệnh trong fault model |
| **Replicated state machine** | Các bản sao apply cùng lệnh đã commit, cùng thứ tự, deterministic |
| **Safety** | Không commit những quyết định mâu thuẫn theo invariant |
| **Liveness** | Cuối cùng tiến triển khi giả thiết kết nối/tài nguyên đủ |
| **Quorum** | Tập voter đủ điều kiện để quyết định/bầu theo protocol |
| **Majority** | `⌊N/2⌋+1` trong nhóm equal-weight voters |
| **Term** | Thế hệ logic của election/leadership trong Raft |
| **Leader** | Nút đề xuất và điều phối replicated log |
| **RequestVote** | RPC đề nghị bỏ phiếu với term và metadata log |
| **AppendEntries** | RPC đồng bộ log/heartbeat và leaderCommit |
| **Log Matching** | Cùng index và term suy ra cùng prefix theo rules |
| **Leader Completeness** | Leader term sau giữ mọi entry đã committed trước |
| **commitIndex** | Index cao nhất node biết committed |
| **lastApplied** | Index cao nhất state machine đã áp dụng |
| **Snapshot** | Ảnh trạng thái nhất quán qua một committed log index |
| **Fencing** | Ngăn holder/leader cũ thực hiện side effect sau thế hệ mới |
| **Linearizability** | Mỗi operation nguyên tử theo một thứ tự tôn trọng real-time |
| **Serializable** | Các giao dịch tương đương một lịch tuần tự theo mô hình |
| **Lamport clock** | Thứ tự logic tương thích happens-before, không chứng minh nhân quả ngược |
| **Raft** | Consensus replicated log theo leader/term/votes |
| **Paxos** | Họ consensus theo proposal numbers, acceptors, quorums |
| **FLP** | Giới hạn guaranteed termination của consensus trong asynchronous crash model |
| **CAP** | Đánh đổi consistency/availability trong mô hình có partition |
| **Joint consensus** | Chuyển membership với giao quorum cũ/mới an toàn |
| **Multi-Raft** | Nhiều consensus groups, thường theo shard |

## 45. Kết luận

**Đồng thuận là cơ chế quyết định một lịch sử chung giữa nhiều nút trong điều kiện mạng và máy có thể lỗi.** Với một replicated state machine, mục tiêu không phải khiến mọi replica luôn có cùng dữ liệu ngay lập tức, mà là đảm bảo **entries đã commit không mâu thuẫn, mỗi replica áp dụng chúng theo cùng thứ tự, và các quyết định đã xác nhận không bị mất khi thay leader theo fault model**. Cơ chế **majority quorum** tạo sự giao nhau giữa các tập ra quyết định, nhưng phải kết hợp với **term, biểu quyết bền, log matching, leader completeness và quy tắc commit** mới mang lại safety.

Trong **Raft**, follower nghi leader đã mất khi quá election timeout; candidate tăng term và xin phiếu; leader được bầu hợp lệ nhân bản log qua `AppendEntries`; **current-term entry được commit theo đúng quorum rules** rồi các replica apply tiền tố đã commit. Khi xảy ra partition, nhóm thiểu số có thể không thể ghi tiếp. Đây là một lựa chọn nhằm giữ tính đúng, không phải yêu cầu mọi request luôn phải thành công. Các giới hạn như **FLP**, các đánh đổi **CAP**, và sự khác nhau giữa **Raft, Paxos, BFT** nhắc chúng ta rằng mọi bảo đảm đều gắn với mô hình mạng và lỗi cụ thể.

**Có thứ tự log chưa đủ để một ứng dụng trở thành hệ thống đúng.** Đường đọc phải có mức nhất quán được xác định; side effect ngoài hệ cần **fencing/outbox**; retry sau timeout cần **idempotency**; snapshot phải giữ đủ trạng thái; các thao tác qua nhiều shard có thể cần **transaction phân tán**. Đồng thời, durability yêu cầu lưu bền đúng trước ACK, membership thay đổi theo giao thức an toàn, và backup vẫn cần thiết ngay cả khi mọi bản sao đã đồng thuận với một lệnh xóa nhầm.

Với nền tảng học tập, đồng thuận giúp mọi bản sao thống nhất **ai nhận chỗ học cuối cùng, bài nộp nào đã được chấp nhận và lệnh cập nhật nào có hiệu lực trước**. Thiết kế tốt luôn bắt đầu từ **bất biến nghiệp vụ, phạm vi lỗi, ranh giới commit và mức nhất quán API**, sau đó lựa chọn giao thức và cách vận hành đáp ứng chúng. **Một hệ thống phân tán đáng tin cậy không chỉ biết chọn nút dẫn đầu, mà còn biết khi nào được quyết định, quyết định nào đã bền vững và khi nào bắt buộc phải từ chối để không đưa ra hai sự thật mâu thuẫn.**
