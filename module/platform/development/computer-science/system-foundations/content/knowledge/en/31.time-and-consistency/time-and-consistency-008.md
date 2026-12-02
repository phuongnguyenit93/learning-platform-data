# Phân biệt tính nhất quán bản sao với tính cô lập của giao dịch

Một cơ sở dữ liệu phân tán có thể lưu cùng dữ liệu trên nhiều replica để tăng khả năng chịu lỗi và mở rộng đọc. Đồng thời, nhiều transaction có thể chạy đồng thời và cùng đọc hoặc cập nhật dữ liệu. Hai cơ chế này tạo ra hai câu hỏi khác nhau:

- **Replica consistency (tính nhất quán bản sao):** các replica nhìn thấy và áp dụng các lần ghi theo thứ tự nào? Một lần ghi đã được xác nhận có xuất hiện khi client đọc từ replica khác không?
- **Transaction isolation (tính cô lập của giao dịch):** các transaction đồng thời được phép quan sát ảnh hưởng của nhau đến mức nào? Một transaction có thể thấy dữ liệu chưa commit, đọc hai lần ra hai kết quả hoặc tạo ra trạng thái vi phạm quy tắc nghiệp vụ không?

Hai bảo đảm này liên quan nhưng độc lập. Một hệ thống có thể sao chép dữ liệu rất nhất quán nhưng vẫn cho phép anomaly do transaction isolation yếu. Ngược lại, một replica đơn lẻ có thể thực thi transaction ở mức Serializable nhưng một client đọc từ replica trễ vẫn thấy dữ liệu cũ. Muốn đánh giá đúng hành vi database, cần xác định cả mô hình nhất quán giữa replica và mức cô lập transaction.

Trong module **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS**, bài học này kết nối replication, thời gian, đồng thời, MVCC và độ tin cậy dữ liệu. Ta sẽ phân biệt các mô hình nhất quán replica, các mức cô lập SQL, các anomaly phổ biến, linearizability và serializability, sau đó áp dụng vào định tuyến đọc/ghi, giao dịch phân tán và kiểm thử hệ thống.

## 1. Hai lớp bảo đảm, hai câu hỏi

Hãy hình dung một database có primary P và hai replica R1, R2:

~~~text
                  +----> Replica R1
Client -> Primary P
                  +----> Replica R2

Transaction concurrency: nhiều client cùng đọc/ghi trên P
Replication: thay đổi từ P được truyền đến R1 và R2
~~~

Khi hai client cùng cập nhật số dư trên P, transaction isolation quyết định chúng có thể nhìn thấy và ghi đè thay đổi của nhau ra sao.

Sau khi một transaction commit trên P, replication consistency quyết định khi nào R1 và R2 nhận thay đổi, thứ tự chúng áp dụng và liệu một client đọc từ R2 có thấy lần ghi vừa được xác nhận hay không.

Ví dụ:

1. Transaction T1 cập nhật số dư từ 100 lên 80 và commit trên P.
2. P xác nhận commit cho client.
3. R2 chưa nhận log mới.
4. Client gửi truy vấn đọc đến R2 và nhận 100.

Đây có thể là replica lag; nó không tự chứng minh transaction isolation trên P bị lỗi. Nếu T1 và T2 trên P có thể đọc/ghi lẫn nhau theo một cách gây vi phạm invariant, đó là câu hỏi isolation riêng.

## 2. Từ consistency có nhiều nghĩa

Từ **consistency** thường được dùng trong nhiều ngữ cảnh:

| Cụm từ | Ý nghĩa |
|---|---|
| ACID consistency | Transaction đưa database từ một trạng thái thỏa invariant sang trạng thái khác cũng thỏa invariant, nếu ứng dụng và constraint được định nghĩa đúng |
| Replica consistency | Các bản sao có quan hệ và thứ tự quan sát dữ liệu theo một mô hình đã định nghĩa |
| Strong consistency | Cụm từ tổng quát thường chỉ một bảo đảm đọc/ghi mạnh; cần nêu chính xác linearizability, sequential consistency hoặc semantics khác |
| Eventual consistency | Nếu không có ghi mới và việc truyền thông tiếp tục, các replica cuối cùng sẽ hội tụ |
| Transaction isolation | Quy tắc kiểm soát cách các transaction đồng thời quan sát và tác động lên nhau |

ACID consistency không đồng nghĩa replica consistency. ACID consistency nói về invariant dữ liệu trước và sau transaction; replica consistency nói về quan hệ giữa các bản sao. Transaction isolation là một thuộc tính khác trong ACID, điều khiển tương tác đồng thời.

Khi tài liệu nói database có strong consistency, cần hỏi strong theo nghĩa nào, ở thao tác đọc/ghi nào, với phạm vi replica nào và trong điều kiện lỗi nào.

## 3. Replication: dữ liệu được sao chép ra sao?

Replication duy trì nhiều bản sao của dữ liệu hoặc log để tăng availability, throughput đọc và khả năng khôi phục.

### Primary-replica (leader-follower)

Một primary nhận ghi và phát thay đổi sang các replica:

1. Client gửi transaction đến primary.
2. Primary thực hiện transaction và tạo log record.
3. Log được gửi đến replica.
4. Replica nhận, ghi hoặc áp dụng log theo chính sách.
5. Các replica phục vụ đọc theo routing và consistency policy.

Mô hình này đơn giản hóa thứ tự ghi vì một primary quyết định thứ tự cho phạm vi dữ liệu mà nó quản lý. Nó không tự bảo đảm mọi replica đọc đều mới nhất; điều đó phụ thuộc replication mode và read policy.

### Multi-leader

Nhiều node có thể nhận ghi. Cần có cơ chế phân vùng dữ liệu, xác định thứ tự hoặc giải quyết xung đột. Nếu hai leader cập nhật cùng một đối tượng trong lúc partition, hệ thống có thể tạo các phiên bản khác nhau.

### Leaderless/quorum replication

Client có thể đọc/ghi qua nhiều replica. Hệ thống dùng quorum, version hoặc reconciliation để xác định kết quả. Quorum có thể cải thiện khả năng đọc thấy ghi, nhưng điều kiện R/W, membership, versioning và conflict resolution phải được xem xét cùng nhau.

## 4. Synchronous và asynchronous replication

Khác biệt quan trọng là thời điểm primary xác nhận commit so với thời điểm replica nhận hoặc lưu bền vững log.

| Kiểu | Hành vi khái quát | Đánh đổi |
|---|---|---|
| Asynchronous replication | Primary có thể xác nhận commit trước khi replica nhận log | Latency thấp hơn, nhưng replica có thể trễ và failover có thể mất các ghi gần nhất |
| Synchronous replication | Commit chờ một hoặc nhiều replica xác nhận theo cấu hình | Có thể giảm nguy cơ mất dữ liệu đã xác nhận, đổi lại tăng latency và phụ thuộc khả năng liên lạc |

Từ synchronous vẫn cần làm rõ ACK có nghĩa là:

- Replica đã nhận byte vào RAM.
- Replica đã ghi log vào page cache của hệ điều hành.
- Replica đã flush log xuống storage bền vững.
- Replica đã áp dụng log vào data page.

Các hệ thống có thể chỉ cần replica flush log, chưa cần apply vào data page, để xác nhận durability. Vì vậy, replication lag có thể được đo ở nhiều giai đoạn: received, flushed, replayed/applied.

Synchronous replication không tự động bảo đảm transaction isolation cao. Nó chủ yếu thay đổi điều kiện commit và khả năng các replica có log đã xác nhận.

## 5. Các mô hình nhất quán giữa replica

Mỗi mô hình định nghĩa những gì client được phép quan sát khi đọc/ghi qua nhiều replica.

### Linearizability

Một thao tác đọc/ghi được xem như xảy ra tại một thời điểm duy nhất nằm giữa lúc bắt đầu và kết thúc thao tác. Nếu một write hoàn tất trước khi một read bắt đầu, read phải thấy write đó hoặc một write mới hơn theo thứ tự tuyến tính.

Linearizability bảo toàn thứ tự thời gian thực của các thao tác đã hoàn tất. Nó thường là mục tiêu của hệ thống cần một góc nhìn mới nhất thống nhất cho từng đối tượng.

### Sequential consistency

Kết quả tương đương với một thứ tự tuần tự của các thao tác, và thứ tự thao tác của từng process được giữ. Nhưng thứ tự toàn cục không nhất thiết phải tôn trọng quan hệ thời gian thực giữa các client khác nhau.

Do đó, linearizability mạnh hơn sequential consistency ở yêu cầu real-time order.

### Causal consistency

Các thao tác có quan hệ nhân quả phải được quan sát theo thứ tự nhân quả ở mọi replica. Các thao tác không có quan hệ nhân quả có thể được quan sát theo thứ tự khác nhau ở các replica.

Ví dụ, nếu người dùng đăng bài rồi một người khác bình luận dựa trên bài đó, replica không nên hiển thị bình luận trước khi hiển thị bài gốc. Hai bài đăng độc lập có thể xuất hiện theo thứ tự khác nhau.

### Eventual consistency

Nếu ngừng ghi mới và các bản sao tiếp tục trao đổi, chúng sẽ hội tụ về cùng trạng thái theo cơ chế merge của hệ thống. Trong thời gian hội tụ, client có thể đọc các giá trị khác nhau từ các replica.

Eventual consistency không quy định chính xác replica sẽ trễ bao lâu và không tự bảo đảm mọi cập nhật được merge đúng nghiệp vụ. Cần hiểu conflict resolution và durability riêng.

### Bounded staleness

Hệ thống cho phép replica trễ nhưng giới hạn độ cũ theo thời gian, số phiên bản hoặc vị trí log. Ví dụ, một read có thể trả về dữ liệu trễ tối đa một khoảng đã cấu hình, nếu hệ thống thực sự cung cấp và bảo đảm giới hạn đó.

## 6. Session guarantees

Một số hệ thống cung cấp bảo đảm theo phiên client, yếu hơn linearizability toàn cục nhưng hữu ích cho trải nghiệm ứng dụng:

- **Read-your-writes:** sau khi client ghi thành công, các lần đọc tiếp theo của cùng phiên phải thấy ghi đó.
- **Monotonic reads:** một phiên không bị đọc lùi về phiên bản cũ hơn sau khi đã thấy phiên bản mới.
- **Monotonic writes:** các lần ghi của một phiên được áp dụng theo thứ tự của phiên.
- **Writes-follow-reads:** một lần ghi sau đó không được đi trước các thao tác mà phiên đã đọc và phụ thuộc vào.

Các bảo đảm này có thể được thực hiện bằng session affinity, token phiên bản, causal metadata hoặc routing đến primary. Chúng không nhất thiết bảo đảm mọi client đều nhìn thấy cùng trạng thái ngay lập tức.

## 7. Replica lag và read-after-write

Replica lag là khoảng cách giữa trạng thái log hoặc dữ liệu của primary và replica. Có thể đo theo:

- Thời gian trễ.
- Số byte log chưa nhận.
- LSN/offset chưa flush.
- LSN/offset chưa replay/apply.
- Số transaction chưa được áp dụng.

Ví dụ:

~~~text
Primary:  LSN 500 --------------------> LSN 560
Replica:  LSN 500 ------> LSN 530
                         |
                         +-- còn thiếu 30 đơn vị log
~~~

Client vừa cập nhật hồ sơ trên primary rồi chuyển sang đọc từ replica có thể thấy hồ sơ cũ. Đây là read-after-write inconsistency nếu ứng dụng kỳ vọng đọc thấy ngay thay đổi của chính mình.

Một số cách xử lý:

1. Gửi các lần đọc sau ghi đến primary trong một khoảng thời gian.
2. Gắn session token/LSN vào response ghi; replica chỉ phục vụ read khi đã replay ít nhất đến mốc đó.
3. Dùng session affinity để một phiên đọc từ replica có đủ độ mới.
4. Trả trạng thái pending hoặc dữ liệu từ cache của client cho đến khi replica bắt kịp.

Không nên chờ replica theo một khoảng sleep cố định rồi giả định đã bắt kịp. Cần kiểm tra replication position hoặc dùng API consistency token của database.

## 8. Quorum đọc/ghi và giới hạn của phép cộng R + W

Trong một hệ có N replica, một số thiết kế dùng:

- W: số replica cần xác nhận write.
- R: số replica được hỏi khi read.

Điều kiện số học R + W > N làm hai tập quorum giao nhau trong một cấu hình replica cố định. W > N/2 cũng làm hai quorum ghi có giao nhau.

Tuy nhiên, giao nhau không tự bảo đảm linearizability. Cần thêm:

- Cách xác định version mới nhất.
- Cách xử lý concurrent write và conflict.
- Cách xử lý replica lỗi hoặc membership thay đổi.
- Read repair hoặc anti-entropy.
- Quy tắc commit và durability.
- Một thuật toán bảo đảm thứ tự ghi nếu cần strong consistency.

Quorum là thành phần của giao thức, không phải phép cộng đơn giản thay thế cho protocol correctness.

## 9. Transaction isolation là gì?

Transaction là một nhóm thao tác đọc/ghi được database xử lý theo một đơn vị logic. Khi nhiều transaction chạy đồng thời, database cần quyết định chúng có thể nhìn thấy các thay đổi của nhau ra sao.

**Transaction isolation** định nghĩa mức độ tách biệt giữa các transaction đồng thời. Mục tiêu là ngăn các lịch thực thi gây ra trạng thái không hợp lệ hoặc khó dự đoán, đồng thời cho phép concurrency để tăng throughput.

Ví dụ, hai transaction cùng đọc số lượng hàng tồn là 1:

- T1 kiểm tra còn hàng rồi tạo đơn.
- T2 cũng kiểm tra còn hàng rồi tạo đơn.
- Cả hai cùng giảm tồn kho.

Nếu database không kiểm soát xung đột phù hợp, cả hai có thể cùng bán một sản phẩm cuối cùng. Đây là vấn đề concurrency/isolation, dù tất cả thao tác diễn ra trên một primary duy nhất và replication không liên quan.

## 10. Các anomaly phổ biến

### Dirty read

Transaction T2 đọc dữ liệu do T1 ghi nhưng T1 chưa commit. Nếu T1 rollback, T2 đã đọc một giá trị không bao giờ trở thành trạng thái commit.

~~~text
T1: UPDATE balance = 50
T2: SELECT balance -> 50
T1: ROLLBACK
~~~

T2 đã thấy dữ liệu chưa commit.

### Non-repeatable read

T1 đọc cùng một hàng hai lần, nhưng giữa hai lần đọc T2 cập nhật và commit hàng đó. T1 nhận hai giá trị khác nhau.

### Phantom read

T1 truy vấn một tập hàng theo điều kiện. T2 thêm hoặc xóa hàng thỏa điều kiện rồi commit. Khi T1 chạy lại truy vấn, tập kết quả thay đổi.

### Lost update

Hai transaction cùng đọc một giá trị, tính toán độc lập và ghi lại. Ghi của transaction sau có thể ghi đè kết quả của transaction trước.

### Write skew

Hai transaction đọc cùng một snapshot và cập nhật các hàng khác nhau, nhưng kết hợp hai thay đổi làm vi phạm invariant chung.

Ví dụ có hai bác sĩ A và B đang trực, quy tắc yêu cầu luôn có ít nhất một bác sĩ trực. T1 đọc cả hai đang trực rồi cho A nghỉ; T2 cũng đọc snapshot đó rồi cho B nghỉ. Hai transaction cập nhật hai hàng khác nhau nên có thể cùng commit dưới snapshot isolation, làm không còn ai trực.

### Read skew

Transaction đọc nhiều giá trị liên quan ở những thời điểm không nhất quán. Ví dụ đọc số dư A trước khi chuyển tiền và số dư B sau khi chuyển tiền, khiến tổng tạm thời không khớp.

Các anomaly cụ thể phụ thuộc database, isolation level và implementation. Cùng một tên isolation level có thể có khác biệt giữa các hệ quản trị.

## 11. Các mức isolation thường gặp trong SQL

SQL định nghĩa các mức isolation tiêu chuẩn, nhưng database có thể triển khai bằng locking, MVCC hoặc kết hợp.

| Mức | Bảo đảm khái quát | Anomaly còn có thể gặp |
|---|---|---|
| Read Uncommitted | Có thể đọc dữ liệu chưa commit | Dirty read và các anomaly khác |
| Read Committed | Mỗi câu lệnh đọc dữ liệu đã commit tại thời điểm đọc | Non-repeatable read, phantom và lost update tùy implementation |
| Repeatable Read | Các hàng đã đọc được bảo vệ/nhìn nhất quán trong transaction theo semantics của DB | Phantom hoặc write skew có thể còn tùy DB |
| Snapshot Isolation | Transaction đọc từ một snapshot nhất quán; nhiều implementation phát hiện xung đột ghi trên cùng hàng | Write skew và một số serialization anomaly vẫn có thể xảy ra |
| Serializable | Kết quả tương đương một thứ tự tuần tự của các transaction | Database có thể abort/retry transaction để giữ tính tương đương |

Đây là bảng khái quát, không thay thế tài liệu cụ thể của PostgreSQL, MySQL/InnoDB, SQL Server, Oracle hoặc hệ quản trị khác.

### Read Committed

Mỗi statement thường nhìn thấy dữ liệu đã commit trước thời điểm statement bắt đầu hoặc theo snapshot của statement. Hai SELECT trong cùng transaction có thể thấy hai phiên bản khác nhau nếu transaction khác commit giữa chúng.

### Repeatable Read

Mục tiêu là bảo đảm transaction đọc lại cùng dữ liệu đã đọc vẫn thấy phiên bản ổn định theo semantics của hệ quản trị. Cách xử lý phantom và write skew khác nhau theo implementation.

### Serializable

Database bảo đảm các transaction đồng thời có kết quả tương đương với một lịch thực thi tuần tự. Cơ chế có thể khóa, phát hiện xung đột hoặc kiểm tra dependency. Transaction có thể bị abort và ứng dụng cần retry toàn bộ transaction khi nhận serialization failure.

## 12. MVCC và snapshot

**Multi-Version Concurrency Control (MVCC)** lưu nhiều phiên bản của một hàng để reader có thể đọc snapshot phù hợp trong khi writer tạo phiên bản mới.

Ví dụ:

~~~text
Row account_1:
  Version v1: balance = 100, visible to older snapshot
  Version v2: balance = 80, committed later

Transaction Tread started before v2 commit -> may read v1
Transaction Tnew started after v2 commit  -> may read v2
~~~

MVCC giảm việc reader và writer chặn nhau trong nhiều workload. Tuy nhiên, MVCC không tự làm mọi transaction Serializable. Snapshot isolation có thể cho phép write skew; mức Serializable thường cần kiểm soát dependency bổ sung hoặc cơ chế khác.

**Snapshot Isolation (SI)** thường cấp cho transaction một snapshot nhất quán tại thời điểm bắt đầu (hoặc một mốc snapshot do engine xác định). Các transaction có thể đọc song song từ snapshot của mình; khi hai transaction cùng ghi một hàng, nhiều implementation sẽ phát hiện xung đột và abort một transaction. Nhưng nếu chúng ghi các hàng khác nhau trong khi cùng dựa trên một invariant chung, cả hai vẫn có thể commit và tạo write skew. SI vì thế mạnh hơn Read Committed trong nhiều tình huống đọc lặp, nhưng không tương đương Serializable.

MVCC trong một database cũng khác với replication: nhiều phiên bản phục vụ snapshot của transaction là vấn đề concurrency control; nhiều replica giữ bản sao dữ liệu là vấn đề phân phối dữ liệu.

## 13. Serializability và linearizability không giống nhau

Hai thuật ngữ đều nói về thứ tự nhưng bảo vệ những điều khác nhau:

| Thuộc tính | Đơn vị được sắp thứ tự | Yêu cầu chính |
|---|---|---|
| Serializability | Transaction | Kết quả tương đương một thứ tự tuần tự của transaction |
| Linearizability | Thao tác đọc/ghi trên đối tượng | Mỗi thao tác có điểm hiệu lực giữa invocation/response và tôn trọng real-time order |
| Strict serializability | Transaction | Serializability cộng với việc bảo toàn thứ tự thời gian thực giữa transaction |

Một database đơn nút có thể cung cấp Serializable transaction nhưng không có replica. Một hệ replication linearizable vẫn cần định nghĩa transaction semantics; linearizability của thao tác đơn không tự bảo đảm một transaction nhiều bước là Serializable nếu transaction không được bao phủ bởi protocol phù hợp.

Strong replica consistency và strong transaction isolation có thể cùng cần thiết, nhưng không thể thay thế cho nhau.

## 14. Hai trục độc lập: replica consistency và transaction isolation

Có thể xem chất lượng database theo hai trục:

| | Isolation yếu | Isolation mạnh |
|---|---|---|
| Replica consistency yếu | Transaction có thể gặp anomaly và replica có thể trả dữ liệu cũ/phân kỳ | Transaction trên một node có thể Serializable, nhưng đọc qua replica trễ vẫn có thể cũ |
| Replica consistency mạnh | Các replica phối hợp thứ tự đọc/ghi tốt, nhưng transaction đồng thời vẫn có thể gây anomaly theo isolation level | Cả thứ tự replica và tương tác transaction đều được kiểm soát theo mục tiêu mạnh |

Ví dụ cụ thể:

- **Replica mạnh, isolation yếu:** primary và replica tuân theo một thứ tự cập nhật đồng nhất, nhưng database chạy Read Committed và hai transaction vẫn có thể gặp lost update nếu ứng dụng dùng read-modify-write không được bảo vệ.
- **Isolation mạnh, replica yếu:** transaction trên primary chạy Serializable, nhưng ứng dụng đọc từ async replica nên có thể thấy trạng thái cũ so với một commit vừa hoàn tất.
- **Cả hai mạnh:** transaction được thực thi theo semantics Serializable/strict serializable và các read/write phân tán tuân thủ linearizable hoặc mô hình mạnh đã công bố.
- **Cả hai yếu:** có thể vừa thấy dữ liệu cũ trên replica vừa gặp anomaly do transaction concurrency.

Không thể suy ra một trục từ trục còn lại.

## 15. Ví dụ 1: replica trễ không phải dirty read

Giả sử:

1. T1 cập nhật tên khách hàng từ Lan thành Linh.
2. T1 commit trên primary.
3. Replica R1 chưa replay log mới.
4. Client đọc từ R1 và nhận tên Lan.

Đây là stale read do replication lag. Giá trị Lan có thể là một phiên bản đã commit trước đó; nó không phải dữ liệu chưa commit.

Dirty read lại là trường hợp client thấy một thay đổi chưa commit, có thể bị rollback. Hai trường hợp có ý nghĩa khác nhau:

| Hiện tượng | Nguồn gốc | Ví dụ |
|---|---|---|
| Stale read | Replica chưa nhận/apply phiên bản mới | R1 trả về Lan sau khi primary đã commit Linh |
| Dirty read | Isolation cho phép thấy dữ liệu chưa commit | T2 thấy Linh trước khi T1 commit; T1 sau đó rollback |

## 16. Ví dụ 2: replica mạnh không ngăn write skew

Giả sử database dùng một cơ chế replication đồng bộ, mọi replica đều nhận cùng lịch sử commit theo thứ tự nhất quán. Nhưng transaction engine dùng Snapshot Isolation.

Hai transaction cùng đọc bảng lịch trực:

~~~text
Initial state: Doctor A on_call = true
               Doctor B on_call = true
Invariant: at least one doctor must remain on call

T1 snapshot: A=true, B=true
T2 snapshot: A=true, B=true

T1 writes A=false
T2 writes B=false

T1 commits
T2 commits (different rows; no write-write conflict)
~~~

Các replica có thể sao chép chính xác cả hai commit. Dữ liệu sau replication nhất quán giữa các replica nhưng invariant nghiệp vụ đã bị vi phạm. Đây là write skew do isolation, không phải replication divergence.

Để ngăn anomaly, có thể dùng Serializable, khóa một hàng đại diện cho invariant, hoặc thiết kế constraint/transaction phù hợp với database.

## 17. Ví dụ 3: Serializable transaction nhưng đọc replica cũ

Giả sử primary thực thi transaction Serializable:

1. T1 chuyển 20 đơn vị từ A sang B và commit.
2. Primary có A=80, B=70.
3. Replica R2 chưa replay transaction, vẫn có A=100, B=50.
4. Một client đọc cả hai số dư từ R2 và nhận tổng 150, nhưng từng số dư chưa phản ánh giao dịch mới.

Transaction trên primary có thể hoàn toàn Serializable. Client vẫn thấy trạng thái cũ do read routing sang replica trễ. Nếu client đọc A từ primary và B từ replica, nó thậm chí có thể ghép hai phiên bản khác thời điểm và nhận một tổ hợp không tương ứng với snapshot nhất quán.

Muốn đọc một tập dữ liệu nhất quán, cần dùng cùng snapshot/transaction semantics trên một nguồn có bảo đảm phù hợp, hoặc dùng replica có thể phục vụ tại một consistency point đã xác định.

## 18. Read routing: primary, replica và session

Read routing quyết định client đọc từ đâu:

- **Read from primary:** thường thấy các commit đã được primary xác nhận theo semantics của primary, nhưng tăng tải đọc trên primary.
- **Read from any replica:** mở rộng throughput nhưng có thể trả dữ liệu cũ nếu replica lag.
- **Read from replica with consistency token:** replica chỉ phục vụ khi đạt mốc log/session cần thiết.
- **Session stickiness:** giữ một phiên đọc/ghi trên cùng node hoặc đảm bảo node được chọn có đủ phiên bản.

Một ứng dụng có thể chọn chính sách theo loại truy vấn:

| Truy vấn | Chính sách gợi ý |
|---|---|
| Hiển thị hồ sơ ngay sau khi người dùng cập nhật | Primary hoặc read-your-writes token |
| Báo cáo tổng hợp chấp nhận trễ vài giây | Replica với bounded staleness |
| Kiểm tra số dư trước giao dịch | Transaction có isolation phù hợp và nguồn đọc có consistency phù hợp |
| Feed xã hội có thể hội tụ dần | Causal/session consistency có thể đủ tùy trải nghiệm |
| Kiểm tra invariant quan trọng | Nguồn và transaction semantics mạnh, không đọc tùy ý từ replica trễ |

Chính sách cần được ghi rõ ở API/service contract, không để mỗi endpoint tự chọn ngẫu nhiên.

## 19. Đọc nhiều hàng cần một snapshot nhất quán

Ngay cả khi từng lần đọc riêng lẻ là linearizable, một chuỗi nhiều lần đọc không nhất thiết tạo thành một snapshot chung nếu giữa các lần đọc có ghi mới.

Ví dụ:

1. Client đọc A=100.
2. Transaction chuyển 20 từ A sang B và commit.
3. Client đọc B=70.

Client ghép A cũ và B mới, tạo tổng 170 trong khi tổng thực tế luôn là 150. Đây là read skew do các lần đọc không cùng snapshot.

Một transaction read-only với snapshot ổn định có thể giải quyết vấn đề ở tầng isolation. Nhưng nếu snapshot được lấy từ một replica chưa đồng bộ đến mốc mong muốn, dữ liệu vẫn có thể cũ so với primary. Vì vậy, cần cả snapshot isolation và replica freshness phù hợp.

## 20. Transaction isolation trên nhiều replica hoặc shard

Trong database phân mảnh, một transaction có thể đọc/ghi nhiều shard. Isolation cần điều phối xung đột giữa các shard, còn replication cần sao chép log của từng shard.

Các cơ chế có thể gồm:

- Distributed locking.
- Two-phase commit (2PC) để thống nhất commit/abort giữa participant.
- Distributed timestamp hoặc snapshot timestamp.
- Serializable validation trên các shard.
- Consensus để thống nhất log/leader của từng shard.

**Atomic commit không đồng nghĩa transaction isolation.** 2PC có thể bảo đảm các participant cùng commit hoặc cùng abort, nhưng riêng 2PC không ngăn mọi anomaly do các transaction đồng thời. Isolation cần protocol concurrency control phù hợp.

Tương tự, consensus trên từng shard giúp replica của shard thống nhất log, nhưng không tự tạo một snapshot toàn cục nhất quán cho transaction đọc nhiều shard.

## 21. Replication và durability

Durability trả lời câu hỏi: sau khi commit được xác nhận, dữ liệu có tồn tại qua sự cố theo hợp đồng hệ thống không?

Replication có thể hỗ trợ durability bằng cách lưu log trên nhiều node, nhưng cần xác định:

- Commit chờ bao nhiêu replica?
- Replica ACK khi nhận hay khi flush?
- Primary có thể xác nhận khi mất quorum không?
- Failover chọn replica nào?
- Có thể mất các ghi đã ACK trong một failure mode nào không?

Transaction isolation không bảo đảm durability. Một transaction Serializable vẫn có thể mất sau crash nếu commit chưa được lưu bền vững theo cam kết.

Replica consistency cũng không tự bảo đảm backup. Nếu một thao tác xóa nhầm được replicate đến mọi node, mọi replica có thể nhất quán với nhau nhưng dữ liệu vẫn mất. Backup và point-in-time recovery giải quyết bài toán khác.

## 22. Các tình huống lỗi và điều cần phân biệt

| Tình huống | Vấn đề chính | Câu hỏi cần kiểm tra |
|---|---|---|
| Primary commit, replica chưa nhận log | Replication lag | Read có được phép stale không? |
| Transaction đọc dữ liệu chưa commit | Isolation | Isolation level có cho dirty read không? |
| Hai transaction cập nhật hàng khác nhau, phá invariant chung | Isolation | Có write skew/serialization anomaly không? |
| Client đọc từ hai replica khác nhau và thấy phiên bản lùi | Session/replica consistency | Có monotonic reads/read-your-writes không? |
| Hai leader ghi độc lập khi partition | Replication/conflict control | Có quorum, fencing hoặc conflict resolution không? |
| Transaction nhiều shard commit một phần | Atomic commit/durability | Có distributed commit protocol không? |
| Commit đã xác nhận nhưng mất sau crash | Durability | ACK/flush/replication contract là gì? |
| Hai lần SELECT trong transaction thấy snapshot khác | Isolation | Isolation level và MVCC snapshot semantics ra sao? |

Phân loại đúng giúp chọn đúng biện pháp. Tăng isolation không sửa được routing đến replica quá cũ; tăng replication không sửa được write skew trong transaction engine.

## 23. Thiết kế API với consistency requirement rõ ràng

Thay vì dùng một nhãn chung như strong consistency, API có thể mô tả yêu cầu cụ thể:

- Read-your-writes cho phiên vừa cập nhật.
- Monotonic reads để client không thấy dữ liệu lùi.
- Bounded staleness tối đa theo thời gian hoặc log position.
- Linearizable read cho thao tác cần trạng thái mới nhất.
- Snapshot read cho nhiều truy vấn cần cùng một điểm nhìn.
- Serializable transaction cho cập nhật có invariant liên hàng.

Ví dụ API cập nhật hồ sơ có thể trả về một consistency token:

~~~json
{
  "profile_id": "u-42",
  "commit_position": "partition-3:LSN-92810"
}
~~~

Client gửi token trong lần đọc sau. Service có thể chờ replica đạt position đó hoặc route đến primary. Token là minh họa; định dạng và semantics thực tế phụ thuộc database.

## 24. Chọn isolation level theo invariant

Không nên chọn Serializable cho mọi thao tác chỉ vì đó là mức mạnh nhất, cũng không nên chọn Read Committed chỉ vì throughput cao. Hãy xác định invariant:

- Mỗi đơn hàng chỉ được trừ tồn kho nếu tồn kho đủ.
- Tổng tiền chuyển giữa hai tài khoản phải được bảo toàn.
- Luôn có ít nhất một người trực.
- Một mã định danh chỉ được cấp một lần.
- Một reservation không được vượt quá capacity.

Sau đó xác định các transaction có thể xung đột trên hàng, predicate hoặc aggregate nào. Dùng unique constraint, check constraint, row lock, optimistic version hoặc Serializable tùy trường hợp.

Một số invariant có thể được bảo vệ bằng constraint ở database, hiệu quả và rõ ràng hơn việc dựa vào code đọc-kiểm tra-ghi không khóa.

## 25. Kiểm thử transaction isolation

Kiểm thử isolation cần chạy nhiều transaction đồng thời với lịch xen kẽ được kiểm soát.

Ví dụ lost update:

~~~text
Initial value = 10

T1: read value -> 10
T2: read value -> 10
T1: write value = 11
T2: write value = 12
T1: commit
T2: commit

Expected under a correct protected increment:
value = 12 if increments are serialized (10 + 1 + 1)
~~~

Nếu kết quả cuối là 11 hoặc 12 tùy thứ tự ghi mà một increment bị mất, ứng dụng cần atomic update, locking hoặc isolation phù hợp. Một test đơn lẻ không đủ; cần lặp lại với nhiều interleaving và kiểm tra invariant.

## 26. Kiểm thử replica consistency

Kiểm thử replica consistency tập trung vào lịch sử thao tác qua các node:

1. Ghi một giá trị kèm request ID và thời gian bắt đầu/kết thúc.
2. Chờ response commit.
3. Đọc ngay từ primary và từng replica.
4. Ghi nhận phiên bản/LSN và kết quả.
5. Thử đọc đồng thời trong lúc replication lag hoặc network partition.
6. Kiểm tra read-your-writes, monotonic reads và giới hạn staleness theo hợp đồng.
7. Thử failover và xác minh các write đã ACK còn tồn tại theo durability contract.

Với linearizability, cần kiểm tra lịch sử operation và real-time ordering, không chỉ so sánh snapshot cuối cùng. Với eventual consistency, cần kiểm tra hội tụ khi ngừng ghi và mạng hoạt động lại, đồng thời kiểm tra conflict resolution.

## 27. Observability: đo hai lớp riêng

Nên tách dashboard và alert cho replication với transaction isolation.

### Replica/replication metrics

- Replication lag theo thời gian, byte và log position.
- Received, flushed và replayed LSN/offset.
- Số replica healthy, quorum state và leader term.
- Read routing theo primary/replica.
- Stale read hoặc consistency-token wait.
- Conflict, reconciliation và anti-entropy activity.
- Failover và dữ liệu có nguy cơ mất theo RPO.

### Transaction/concurrency metrics

- Transaction duration và số transaction đồng thời.
- Lock wait time, deadlock count.
- Serialization failure và retry count.
- Conflict/abort rate.
- Long-running transaction và snapshot age.
- Query latency theo isolation level.
- Constraint violation và application invariant failure.

Một hệ thống có replication lag bằng 0 vẫn có thể có deadlock hoặc write skew. Một hệ thống không có serialization failure vẫn có thể trả stale read từ replica. Hai nhóm metrics cần được xem cùng nhau nhưng không gộp thành một chỉ số.

## 28. Quy trình chẩn đoán khi client thấy dữ liệu sai

Khi người dùng báo dữ liệu cũ hoặc không nhất quán, hãy thu thập:

1. Request đã đọc/ghi vào endpoint nào?
2. Transaction nào đã commit, isolation level nào được dùng?
3. Read xảy ra trên primary hay replica?
4. Replica đã nhận, flush và replay đến log position nào?
5. Client có yêu cầu read-your-writes hoặc snapshot semantics không?
6. Có transaction đồng thời nào cập nhật cùng hàng hoặc invariant liên quan không?
7. Có retry, timeout hoặc commit outcome không rõ không?
8. Có failover, partition hoặc conflict resolution gần thời điểm đó không?

Sau đó phân loại:

- Giá trị cũ nhưng đã commit trước đó: kiểm tra replica lag và session guarantees.
- Giá trị chưa commit: kiểm tra dirty-read behavior và transaction isolation.
- Mất cập nhật: kiểm tra lost update, locking và write conflict.
- Tập kết quả thay đổi trong cùng transaction: kiểm tra snapshot và isolation level.
- Hai nhánh dữ liệu khác nhau: kiểm tra multi-leader, partition và conflict resolution.

Không nên kết luận database bị hỏng chỉ từ một read stale; cũng không nên bỏ qua anomaly nghiệp vụ chỉ vì replica cuối cùng đã hội tụ.

## 29. Ví dụ lựa chọn bảo đảm cho ứng dụng

| Use case | Replica consistency | Transaction isolation |
|---|---|---|
| Trang hồ sơ vừa cập nhật | Read-your-writes hoặc đọc primary | Read Committed thường đủ nếu cập nhật một hàng |
| Báo cáo phân tích trễ vài phút | Eventual/bounded staleness có thể chấp nhận | Snapshot read để báo cáo có điểm nhìn ổn định |
| Chuyển tiền giữa hai tài khoản | Read/write route đến nguồn có consistency phù hợp; commit durability rõ | Serializable hoặc transaction/locking bảo toàn invariant |
| Đặt chỗ cuối cùng | Strong read/write hoặc reservation protocol có quyền sở hữu rõ | Serializable/constraint/atomic conditional update |
| Feed nhiều vùng | Causal/session consistency có thể phù hợp | Isolation theo từng thao tác ghi và quy tắc merge |
| Counter telemetry | Eventual consistency hoặc CRDT nếu phép merge hợp lệ | Có thể dùng atomic update/sharded counter; không cần Serializable toàn cục |

Đây là gợi ý thiết kế, không phải cấu hình mặc định cho mọi database. Cần xác minh semantics thực tế của engine và nghiệp vụ.

## 30. Những hiểu nhầm thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Replica đồng bộ nghĩa là transaction Serializable | Replication đồng bộ không tự ngăn write skew hoặc lost update |
| Serializable nghĩa là đọc từ replica nào cũng mới nhất | Serializable nói về transaction schedule; replica freshness là bảo đảm khác |
| Eventual consistency nghĩa là dữ liệu có thể mất | Eventual convergence và durability là hai thuộc tính khác nhau |
| Replica lag là dirty read | Replica lag thường trả phiên bản cũ đã commit; dirty read thấy dữ liệu chưa commit |
| Quorum luôn bảo đảm linearizability | Còn phụ thuộc protocol, versioning, membership và quy tắc read/write |
| 2PC bảo đảm transaction isolation | 2PC bảo đảm atomic commit; isolation cần concurrency control riêng |
| MVCC tự động cung cấp Serializable | Snapshot isolation có thể vẫn cho write skew |
| Linearizability và serializability là một | Một cái nói về thứ tự thao tác theo real time; một cái nói về thứ tự transaction |
| Strong consistency là một thuật ngữ đủ rõ | Cần nêu mô hình, phạm vi và failure assumptions |
| Backup và replication là tương đương | Xóa nhầm có thể được replicate; backup phục vụ khôi phục độc lập |

## 31. Bài tập phân loại anomaly

Với mỗi tình huống, hãy xác định vấn đề chính là replica consistency, transaction isolation, durability hay nhiều lớp cùng lúc:

1. T1 commit trên primary; client đọc từ replica và thấy giá trị cũ.
2. T2 đọc giá trị T1 chưa commit; sau đó T1 rollback.
3. Hai transaction đọc cùng tồn kho rồi cùng bán sản phẩm cuối cùng.
4. Một commit đã ACK nhưng mất sau khi primary và replica cùng gặp sự cố.
5. Client đọc phiên bản 12 rồi chuyển sang replica trả phiên bản 10.
6. Hai transaction cùng snapshot, cập nhật hai hàng khác nhau và làm vi phạm invariant tổng.

Gợi ý:

- (1) Replica lag/session consistency.
- (2) Dirty read/isolation.
- (3) Isolation và invariant nghiệp vụ.
- (4) Durability/replication ACK contract.
- (5) Monotonic reads/session consistency.
- (6) Write skew/isolation.

## 32. Bài tập thiết kế

Một dịch vụ đặt chỗ có primary và hai replica. Người dùng có thể đọc danh sách chỗ trống từ replica, nhưng thao tác đặt chỗ được ghi vào primary. Hai người dùng đồng thời đặt chỗ cuối cùng.

Hãy trả lời:

1. Replica consistency nào phù hợp cho màn hình danh sách chỗ trống?
2. Có thể chấp nhận danh sách trễ vài giây không?
3. Thao tác đặt chỗ cần isolation/constraint gì để không đặt trùng?
4. Sau khi đặt thành công, làm sao bảo đảm người dùng đọc lại thấy chỗ đã đặt?
5. Nếu primary failover ngay sau commit, durability contract nào cần kiểm tra?

Một thiết kế có thể cho phép danh sách hiển thị stale trong giới hạn, nhưng thao tác đặt phải được xác thực nguyên tử trên nguồn có quyền ghi. Sau khi thành công, service có thể trả consistency token hoặc route lần đọc tiếp theo đến primary/replica đã bắt kịp.

## 33. Checklist đánh giá database

### Replica consistency

- [ ] Mô hình là primary-replica, multi-leader hay quorum/leaderless?
- [ ] Commit ACK khi log được nhận, flush hay apply?
- [ ] Replica lag được đo theo received/flushed/replayed position chưa?
- [ ] Read routing có thể trả stale read không?
- [ ] Có read-your-writes và monotonic reads không?
- [ ] Có bounded staleness hoặc consistency token không?
- [ ] Quorum và conflict resolution có được mô tả rõ không?
- [ ] Failover có bảo toàn các write đã ACK theo durability contract không?

### Transaction isolation

- [ ] Isolation level mặc định của database là gì?
- [ ] Có thể gặp dirty read, non-repeatable read, phantom, lost update hoặc write skew không?
- [ ] Invariant nghiệp vụ nào cần được bảo vệ?
- [ ] Có constraint, atomic update, row lock hoặc Serializable phù hợp không?
- [ ] Ứng dụng xử lý serialization failure/deadlock bằng retry có giới hạn không?
- [ ] Nhiều truy vấn cần cùng snapshot có nằm trong một transaction không?
- [ ] Transaction dài có giữ snapshot/lock quá lâu không?

### End-to-end

- [ ] API có công bố rõ consistency và isolation semantics không?
- [ ] Có test lịch concurrent transaction và test replica history không?
- [ ] Dashboard tách replication lag khỏi lock/serialization metrics không?
- [ ] Backup/PITR có được kiểm tra độc lập với replication không?

## 34. Kết nối với thời gian, replication và đồng thời

Replica consistency xác định cách các bản sao quan sát thứ tự ghi và mức độ mới của dữ liệu. Transaction isolation xác định cách các transaction đồng thời nhìn thấy và thay đổi dữ liệu. Linearizability, sequential consistency, causal consistency và eventual consistency mô tả hành vi giữa các replica; Read Committed, Repeatable Read, Snapshot Isolation và Serializable mô tả tương tác giữa transaction.

Hai lớp cần phối hợp ở đường đọc/ghi. Một transaction Serializable có thể được thực thi đúng trên primary nhưng client vẫn đọc dữ liệu cũ từ replica trễ. Các replica có thể hội tụ hoàn hảo nhưng vẫn sao chép một kết quả write skew đã vi phạm invariant. Atomic commit, durability, backup và conflict resolution tiếp tục là các khía cạnh riêng cần thiết kế.

Khi đánh giá một database, hãy hỏi hai câu riêng: **các replica bảo đảm client nhìn thấy phiên bản nào và theo thứ tự nào; các transaction đồng thời được phép quan sát và tạo ra những lịch thực thi nào?** Khi câu trả lời được định nghĩa rõ cho từng API và nghiệp vụ, hệ thống mới có thể cân bằng tính đúng đắn, latency, throughput và khả năng chịu lỗi.
