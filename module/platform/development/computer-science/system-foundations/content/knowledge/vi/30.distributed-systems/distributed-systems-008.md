# Sao chép đồng bộ, bất đồng bộ và đánh đổi về độ trễ, mất dữ liệu

## 1. Vì sao hệ thống phân tán cần sao chép dữ liệu?

Một dịch vụ quan trọng thường không thể phụ thuộc vào một máy duy nhất. Máy có thể hỏng, ổ đĩa có thể mất dữ liệu, trung tâm dữ liệu có thể mất kết nối hoặc cần bảo trì. **Replication (sao chép dữ liệu)** duy trì nhiều bản sao của cùng một dữ liệu trên các tiến trình, máy hoặc vùng địa lý khác nhau.

Replication hỗ trợ:

- **Availability**: một bản sao khác có thể tiếp tục phục vụ khi một node lỗi.
- **Durability**: dữ liệu đã xác nhận ghi có thể còn tồn tại sau khi một node hoặc thiết bị hỏng.
- **Read scalability**: nhiều replica có thể chia tải đọc.
- **Disaster recovery**: bản sao ở vùng khác giúp phục hồi khi cả một địa điểm gặp sự cố.

Tuy nhiên, nhiều bản sao tạo ra một câu hỏi quan trọng: khi client ghi dữ liệu vào node chính, hệ thống phải chờ các replica khác nhận hoặc lưu dữ liệu đến mức nào trước khi trả lời thành công?

Hai cách tổ chức phổ biến:

- **Synchronous replication (sao chép đồng bộ)**: thao tác ghi chỉ được xác nhận sau khi đạt điều kiện xác nhận từ một hoặc nhiều replica theo chính sách.
- **Asynchronous replication (sao chép bất đồng bộ)**: node chính có thể xác nhận ghi trước khi các replica khác nhận hoặc lưu thay đổi.

Sự khác biệt này tạo ra đánh đổi giữa độ trễ, khả năng tiếp tục phục vụ khi mạng lỗi và lượng dữ liệu có thể mất khi node chính gặp sự cố.

Chủ đề thuộc chương Nền tảng phân tán của Computer Science System Foundations. Nó kết nối replication, network latency, log, consistency, quorum, failover và fault tolerance để giải thích điều gì thực sự được bảo đảm khi một hệ thống trả lời rằng dữ liệu đã được ghi thành công.

## 2. Mô hình leader và follower

Một mô hình phổ biến dùng một node leader (primary) nhận ghi và một hoặc nhiều follower (replica) nhận các thay đổi từ leader.

~~~mermaid
flowchart TD
    C["Client"] --> L["Leader / Primary"]
    L -->|"Log hoặc thay đổi dữ liệu"| F1["Follower A"]
    L -->|"Log hoặc thay đổi dữ liệu"| F2["Follower B"]
    L -->|"Log hoặc thay đổi dữ liệu"| F3["Follower C"]
    F1 --> R["Read từ replica (nếu chính sách cho phép)"]
    F2 --> R
    F3 --> R
~~~

Trong mô hình này:

- Client gửi write đến leader.
- Leader xác định thứ tự thay đổi và thường ghi vào write-ahead log (WAL) hoặc replication log.
- Leader gửi log hoặc dữ liệu thay đổi đến follower.
- Follower nhận, ghi bền vững hoặc áp dụng thay đổi theo giao thức.
- Client nhận phản hồi thành công tại một điểm xác nhận được xác định.

Follower có thể phục vụ đọc để giảm tải leader, nhưng đọc từ follower có thể thấy dữ liệu cũ nếu replication chưa bắt kịp. Một hệ thống phải quy định rõ khi nào được đọc từ replica và mức nhất quán nào được cung cấp.

Leader/follower chỉ là một mô hình. Một số hệ thống dùng multi-leader, leaderless replication hoặc consensus protocol với nhiều replica tham gia quyết định commit. Những mô hình đó có quy tắc xung đột và xác nhận khác nhau.

## 3. Đường đi của một thao tác ghi

Một thao tác ghi trong hệ thống có replication thường trải qua nhiều mốc:

1. Client gửi yêu cầu ghi.
2. Leader kiểm tra, thực hiện transaction hoặc tạo log record.
3. Leader ghi log vào bộ nhớ hoặc storage cục bộ.
4. Leader gửi log record đến replica.
5. Replica nhận dữ liệu, có thể ghi vào log bền vững và/hoặc áp dụng thay đổi.
6. Đạt điều kiện commit/ack của giao thức.
7. Leader trả phản hồi cho client.

Không phải hệ thống nào cũng thực hiện các bước theo đúng thứ tự này. Một số database gửi log trước khi commit; một số storage xác nhận sau khi replica flush log; một số hệ thống ghi nhận ở quorum trước khi cập nhật trạng thái đọc.

Điều quan trọng là phân biệt các mốc:

- **Sent**: dữ liệu đã được gửi qua mạng.
- **Received**: replica đã nhận dữ liệu vào bộ nhớ.
- **Persisted / flushed**: dữ liệu đã được ghi đến tầng lưu trữ mà hệ thống xem là bền vững.
- **Applied**: thay đổi đã được áp dụng vào cấu trúc dữ liệu phục vụ đọc.
- **Committed**: giao thức xác định thay đổi đã đạt điều kiện commit.
- **Acknowledged**: client đã nhận phản hồi thành công.

Các mốc này không đồng nghĩa. Replica nhận log chưa chắc đã flush xuống thiết bị; đã flush log chưa chắc đã apply vào index; client timeout cũng không chứng minh transaction chưa commit.

## 4. Sao chép đồng bộ (synchronous replication)

Với synchronous replication, leader chờ một điều kiện xác nhận từ replica trước khi xác nhận thao tác ghi cho client.

Ví dụ đơn giản với một leader và một follower:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant L as Leader
    participant F as Follower
    C->>L: Ghi transaction T
    L->>L: Tạo và ghi WAL
    L->>F: Gửi WAL record T
    F->>F: Nhận và flush WAL
    F-->>L: ACK đã lưu bền vững
    L->>L: Commit theo chính sách
    L-->>C: Thành công
~~~

Trong ví dụ, client chỉ nhận thành công sau khi follower xác nhận đã lưu log bền vững. Nếu leader gặp sự cố sau phản hồi, follower đã có log cần thiết để tiếp tục hoặc phục hồi transaction theo giao thức.

### 4.1. Điều kiện xác nhận cần được định nghĩa

Từ “synchronous” có thể mang ý nghĩa khác nhau tùy sản phẩm:

- Chờ follower nhận byte vào RAM.
- Chờ follower ghi log vào page cache của hệ điều hành.
- Chờ follower flush log đến storage.
- Chờ follower áp dụng thay đổi vào dữ liệu.
- Chờ đủ số replica hoặc quorum xác nhận.

Chỉ tên chế độ không cho biết chính xác bảo đảm durability. Cần đọc tài liệu của database, message broker hoặc storage system để biết ACK đại diện cho mốc nào.

### 4.2. Lợi ích

- Giảm cửa sổ mất dữ liệu đã được xác nhận khi leader hỏng.
- Có thể bảo đảm replica đủ mới để trở thành leader theo quy tắc failover.
- Hỗ trợ các mức consistency mạnh hơn khi kết hợp với giao thức bầu chọn và commit đúng.
- Giảm khả năng client đọc lại dữ liệu đã ghi thành công nhưng không tồn tại trên node có thể được promote.

### 4.3. Chi phí

- Write latency tăng vì phải chờ mạng và xử lý của replica.
- Một replica chậm có thể kéo dài thời gian commit nếu chính sách yêu cầu chờ replica đó.
- Mất kết nối có thể khiến ghi bị block hoặc thất bại.
- Hệ thống phải xử lý timeout, retry và trạng thái không chắc chắn.
- Nhiều vùng địa lý làm round-trip time lớn hơn đáng kể.

Synchronous replication không tự động làm toàn hệ thống luôn sẵn sàng. Nếu không đạt điều kiện xác nhận, hệ thống có thể phải từ chối ghi để giữ bảo đảm nhất quán hoặc durability.

## 5. Sao chép bất đồng bộ (asynchronous replication)

Với asynchronous replication, leader có thể trả lời client ngay sau khi ghi đạt điều kiện cục bộ, trong khi việc gửi hoặc áp dụng thay đổi trên follower tiếp tục ở nền.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant L as Leader
    participant F as Follower
    C->>L: Ghi transaction T
    L->>L: Ghi và commit cục bộ
    L-->>C: Thành công
    L-)F: Gửi WAL/log T sau đó
    F->>F: Nhận, lưu và áp dụng T
~~~

Client nhận phản hồi sớm hơn vì không phải chờ follower. Nhưng nếu leader hỏng sau khi trả lời và trước khi follower nhận đủ log, thay đổi có thể bị mất khi hệ thống chuyển sang follower.

### 5.1. Lợi ích

- Write latency thường thấp hơn vì không cần đợi round trip đến replica.
- Ghi có thể tiếp tục khi một follower tạm thời mất kết nối.
- Phù hợp với replica ở xa hoặc mục tiêu disaster recovery.
- Leader có thể gom nhóm và truyền log hiệu quả hơn.

### 5.2. Chi phí

- Có cửa sổ mà dữ liệu đã được xác nhận nhưng chưa có bản sao khác.
- Replica có thể bị lag, làm truy vấn đọc trả về dữ liệu cũ.
- Failover có thể làm mất một phần log chưa được replica nhận.
- Ứng dụng cần xử lý read-after-write và retry cẩn thận.

Asynchronous replication không có nghĩa dữ liệu sẽ mất. Nó có nghĩa hệ thống chấp nhận một khoảng thời gian mà bản sao khác chưa bảo đảm có thay đổi mới nhất.

## 6. Đánh đổi về độ trễ

Trong synchronous replication, client thường phải chờ thêm thời gian truyền và xử lý ở replica. Một cách ước lượng đơn giản:

\[
T_{ack} \approx T_{local} + RTT_{replica} + T_{replica\_flush} + T_{coordination}
\]

Trong đó:

- \(T_{local}\): thời gian leader xử lý và ghi log cục bộ.
- \(RTT_{replica}\): thời gian mạng khứ hồi giữa leader và replica, tùy cách đo.
- \(T_{replica\_flush}\): thời gian replica ghi bền vững.
- \(T_{coordination}\): chi phí xác nhận, commit hoặc consensus bổ sung.

Đây là mô hình ước lượng, không phải công thức chính xác cho mọi hệ thống. Một số giai đoạn có thể chồng lấp; một số hệ thống dùng pipeline hoặc group commit.

### 6.1. Ví dụ cùng vùng và khác vùng

Giả sử:

| Thành phần | Cùng vùng dữ liệu | Khác vùng địa lý |
|---|---:|---:|
| Xử lý và ghi log leader | 2 ms | 2 ms |
| RTT đến replica | 1 ms | 70 ms |
| Flush log replica | 2 ms | 4 ms |
| Xử lý xác nhận khác | 1 ms | 2 ms |
| Tổng ước lượng | 6 ms | 78 ms |

Con số chỉ để minh họa. Mạng thực tế biến động, storage có tail latency, và hệ thống có thể có nhiều replica. Tuy vậy, ví dụ cho thấy synchronous replication liên vùng có thể làm tăng write latency đáng kể.

### 6.2. Tail latency và replica chậm

Nếu chính sách yêu cầu mọi replica trong nhóm xác nhận, một replica có latency p99 cao có thể kéo p99 write latency của leader lên.

Một số hệ thống chờ một tập con hoặc quorum thay vì mọi replica. Điều này giảm phụ thuộc vào node chậm nhất, nhưng cần giao thức đảm bảo quorum và failover đúng để tránh mất dữ liệu đã commit.

### 6.3. Group commit

Database có thể gom nhiều transaction vào một lần flush log. Thay vì mỗi transaction chờ một lần flush riêng, nhiều transaction cùng được xác nhận sau khi batch log đã bền vững.

Group commit tăng hiệu quả I/O và có thể giảm chi phí trung bình trên mỗi transaction. Tuy nhiên, transaction đầu tiên trong batch có thể phải chờ thêm một khoảng ngắn để batch hình thành.

## 7. Đánh đổi về mất dữ liệu và RPO

**Recovery Point Objective (RPO)** là mức mất dữ liệu tối đa mà tổ chức chấp nhận sau sự cố, thường được diễn đạt bằng khoảng thời gian dữ liệu có thể mất.

Với asynchronous replication, nếu leader xác nhận write ở thời điểm \(t_0\), còn follower chỉ nhận log tại \(t_1\), sự cố leader trong khoảng đó có thể làm mất các write chưa được sao chép.

~~~text
Thời gian ---------------------------------------------------->

Leader:    W1 ---- W2 ---- W3 ---- W4 ---- crash
Client:    ACK    ACK    ACK    ACK
Follower:  W1 ------------ W2 ----------- (W3, W4 chưa đến)

Sau failover:
          W1, W2 còn; W3, W4 có thể mất
~~~

Độ trễ replication có thể được đo bằng thời gian, số byte log hoặc vị trí log. RPO thực tế phụ thuộc vị trí replica mới được promote và các bản sao còn sống.

Với synchronous replication, nếu ACK chỉ được gửi sau khi đủ replica đã flush log và quy tắc failover chỉ promote replica có log đã commit, cửa sổ mất dữ liệu của write đã xác nhận có thể được thu hẹp rất nhiều. Bảo đảm này vẫn phụ thuộc số node lỗi mà hệ thống chịu được, độ bền storage và giao thức bầu chọn.

### 7.1. RPO bằng không có điều kiện

Một hệ thống có thể quảng bá RPO bằng không trong một phạm vi lỗi xác định, ví dụ một node lưu trữ hỏng nhưng quorum còn sống. Điều đó không đồng nghĩa không thể mất dữ liệu trong mọi tình huống.

Các tình huống ngoài phạm vi có thể gồm:

- Nhiều node hoặc cả vùng cùng hỏng.
- Lỗi phần mềm làm ghi sai dữ liệu được sao chép đồng bộ sang mọi replica.
- Operator xóa nhầm dữ liệu hoặc chạy migration sai.
- Thiết bị xác nhận flush nhưng thực tế không bảo đảm durability như giả định.
- Replica đồng bộ bị cấu hình sai hoặc bị loại khỏi quorum.

Replication không thay thế backup, versioning và kế hoạch khôi phục thảm họa.

## 8. Replication lag

**Replication lag** là độ chậm giữa trạng thái leader và trạng thái replica. Nó có thể được biểu diễn bằng:

- Thời gian từ lúc leader commit đến lúc replica nhận.
- Thời gian đến khi replica flush log.
- Khoảng cách vị trí log hoặc số transaction chưa áp dụng.
- Độ trễ từ lúc thay đổi xảy ra đến khi truy vấn trên replica nhìn thấy nó.

Các định nghĩa này không giống nhau. Replica có thể đã nhận và flush log nhưng apply chậm; hoặc đã apply dữ liệu nhưng metric lag vẫn đo vị trí log khác.

### 8.1. Nguyên nhân lag

- Mạng chậm, mất gói hoặc gián đoạn.
- Follower thiếu CPU, RAM hoặc I/O.
- Leader tạo log nhanh hơn tốc độ follower có thể nhận và áp dụng.
- Transaction lớn hoặc DDL làm follower xử lý lâu.
- Batch apply hoặc checkpoint tạo tải đột biến.
- Replica ở xa có RTT cao.
- Một replica đang rebuild hoặc catch up sau thời gian offline.

### 8.2. Lag có thể tăng rồi giảm

Một follower có thể tạm thời chậm hơn leader nhưng sau đó bắt kịp khi tải giảm hoặc tốc độ apply tăng. Cần theo dõi cả độ lớn lag, tốc độ tăng/giảm và thời gian duy trì.

Chỉ nhìn một mẫu lag tại một thời điểm có thể gây hiểu nhầm. Ví dụ, lag 10 giây đang giảm nhanh khác với lag 10 giây tăng liên tục.

### 8.3. Đọc từ replica bị lag

Nếu ứng dụng ghi vào leader rồi lập tức đọc từ follower, kết quả có thể chưa chứa thay đổi vừa ghi. Đây là read-after-write inconsistency.

Các cách xử lý:

- Đọc từ leader cho request cần read-your-writes.
- Gắn session hoặc token chỉ vị trí log đã commit; chỉ đọc replica khi replica đã áp dụng đến vị trí đó.
- Dùng sticky routing trong một khoảng thời gian sau write.
- Chờ replica bắt kịp với timeout rõ ràng.
- Chấp nhận eventual consistency nếu nghiệp vụ cho phép.

Không nên dùng sleep cố định như một bảo đảm nhất quán. Lag thay đổi theo tải và sự cố.

## 9. Semi-synchronous replication

**Semi-synchronous replication** là mô hình trung gian: leader chờ ít nhất một điều kiện xác nhận từ một hoặc một số replica, nhưng không nhất thiết chờ mọi replica.

Ví dụ, một hệ thống có ba follower có thể yêu cầu ít nhất một follower xác nhận đã nhận hoặc đã flush log trước khi leader trả lời client. Những follower khác tiếp tục đồng bộ bất đồng bộ.

Tên “semi-sync” không đủ để biết ACK đảm bảo điều gì. Có sản phẩm chỉ chờ replica nhận dữ liệu, có sản phẩm chờ replica ghi log. Một số sản phẩm có thể tự chuyển sang asynchronous nếu không tìm được replica đủ điều kiện trong thời gian cấu hình.

### 9.1. Lợi ích và giới hạn

- Giảm write latency so với chờ tất cả replica.
- Tăng khả năng có ít nhất một bản sao khác nhận dữ liệu trước ACK.
- Có thể duy trì ghi khi một số replica không sẵn sàng.
- Không tự động tương đương quorum commit hoặc consensus.
- Nếu fallback sang async, mức bảo vệ dữ liệu thay đổi theo trạng thái runtime.

Khi dùng semi-sync, cần giám sát trạng thái đồng bộ thực tế, không chỉ cấu hình ban đầu.

## 10. Quorum replication

Một số hệ thống dùng quorum: thao tác ghi hoặc đọc cần sự tham gia của một số lượng replica nhất định.

Giả sử có \(N\) replica:

- \(W\): số replica cần xác nhận write.
- \(R\): số replica tham gia read.

Trong mô hình đơn giản, điều kiện giao nhau thường được biểu diễn:

\[
R + W > N
\]

Điều kiện này giúp tập replica đọc và tập replica ghi có ít nhất một phần tử chung nếu cả hai tập được chọn trong cùng tập \(N\) replica.

Ví dụ với \(N=3\):

| Cấu hình | Diễn giải |
|---|---|
| \(W=2\) | Write cần hai replica xác nhận |
| \(R=2\) | Read hỏi hai replica |
| \(R+W=4>3\) | Hai tập có giao nhau ít nhất một replica |

### 10.1. Quorum không tự động bảo đảm linearizability

Điều kiện giao nhau là một trực giác quan trọng, nhưng chưa đủ để chứng minh mọi thao tác đọc/ghi tuyến tính. Hệ thống còn cần:

- Quy tắc phiên bản hoặc thứ tự log.
- Cách xử lý concurrent writes.
- Quy tắc chọn giá trị mới nhất và phát hiện xung đột.
- Giao thức commit, leader epoch hoặc consensus phù hợp.
- Cách xử lý replica lỗi, stale replica và reconfiguration.

Một hệ thống Dynamo-style có thể dùng quorum nhưng vẫn cung cấp eventual consistency hoặc consistency theo phiên, tùy thuật toán. Một hệ thống consensus dùng majority quorum có thể cung cấp bảo đảm mạnh hơn nhờ quy tắc term/epoch và commit index.

### 10.2. Majority quorum

Với \(N\) node, majority thường là:

\[
Q = \lfloor N/2 \rfloor + 1
\]

Với ba node, majority là hai; với năm node, majority là ba. Hai majority bất kỳ trong cùng một cấu hình có giao nhau ít nhất một node.

Trong giao thức consensus như Raft, việc một log entry được replicate trên majority chưa phải toàn bộ câu chuyện: điều kiện commit còn gắn với term và quy tắc an toàn của giao thức. Không nên lấy công thức majority rồi tự xây một cơ chế commit mà bỏ qua protocol.

## 11. Synchronous replication không đồng nghĩa với consensus

Synchronous replication mô tả khi nào leader chờ replica xác nhận. Consensus giải quyết cách nhiều node thống nhất một thứ tự hoặc giá trị trong điều kiện lỗi và thông điệp đến trễ.

Một cấu hình database primary/standby có thể đồng bộ WAL nhưng vẫn cần một cơ chế failover bên ngoài để quyết định ai được làm primary. Nếu hai node cùng được phép nhận ghi sau partition, có thể xảy ra split brain.

Consensus protocol như Raft hoặc Paxos bổ sung các khái niệm:

- Term/epoch hoặc ballot để phân biệt thế hệ leader.
- Quorum để ra quyết định.
- Log ordering và commit index.
- Quy tắc bầu leader và ngăn leader cũ tiếp tục ghi hợp lệ.

Synchronous replication có thể là một phần của hệ thống consensus hoặc database HA, nhưng hai khái niệm không thay thế nhau.

## 12. Failover và nguy cơ split brain

**Failover** chuyển vai trò phục vụ từ leader lỗi sang một replica được chọn. Quy trình này phải xác định replica nào đủ mới và ngăn leader cũ tiếp tục ghi.

~~~mermaid
stateDiagram-v2
    [*] --> PrimaryA
    PrimaryA --> DetectFailure: Mất heartbeat hoặc lỗi
    DetectFailure --> ElectLeader: Kiểm tra quorum và log
    ElectLeader --> PrimaryB: Bầu chọn thành công
    PrimaryB --> RecoverA: Node A quay lại
    RecoverA --> FollowerA: Đồng bộ lại theo epoch mới
~~~

### 12.1. Split brain

Split brain xảy ra khi hai node hoặc hai nhóm node cùng tin rằng mình là leader hợp lệ và cùng nhận ghi. Điều này có thể tạo hai lịch sử dữ liệu khác nhau.

Để tránh:

- Dùng quorum hoặc một cơ chế điều phối có thẩm quyền.
- Gắn leader với term/epoch tăng đơn điệu.
- Fencing node cũ trước khi node mới nhận ghi khi giao thức yêu cầu.
- Dùng lease chỉ khi đồng hồ, thời hạn và điều kiện an toàn được thiết kế đúng.
- Không cho phép hai primary cùng ghi vào một storage backend nếu không có cơ chế khóa/fencing.

### 12.2. Fencing

Fencing ngăn node cũ tiếp tục tác động đến tài nguyên sau khi quyền leader đã chuyển. Có thể dùng storage fencing, lease epoch, token thế hệ hoặc cơ chế hạ tầng phù hợp.

Chỉ phát hiện leader cũ mất heartbeat không đủ để chứng minh nó đã dừng. Mạng có thể partition trong khi tiến trình cũ vẫn chạy.

## 13. Đồng bộ liên vùng địa lý

Replication trong cùng rack hoặc cùng vùng thường có RTT thấp hơn replication giữa các vùng địa lý. Vì vậy, kiến trúc thường phân biệt:

- Replica đồng bộ trong cùng vùng để chịu lỗi node hoặc rack.
- Replica bất đồng bộ sang vùng xa để phục hồi khi thảm họa.
- Backup độc lập để phục hồi khi lỗi logic hoặc xóa nhầm lan sang replica.

### 13.1. Vì sao không luôn đồng bộ mọi vùng?

Nếu mỗi write phải chờ xác nhận từ vùng cách xa hàng chục hoặc hàng trăm mili giây, latency người dùng tăng và khả năng ghi khi đường mạng liên vùng bị lỗi giảm.

Một hệ thống có thể chọn:

- Ghi đồng bộ trong vùng gần để đạt độ bền trong phạm vi lỗi cục bộ.
- Gửi bất đồng bộ sang vùng DR để giảm latency.
- Chấp nhận RPO khác không cho thảm họa mất toàn vùng, nếu yêu cầu nghiệp vụ cho phép.

Đây là lựa chọn dựa trên RPO, RTO, latency và chi phí, không có cấu hình tối ưu chung cho mọi dịch vụ.

### 13.2. RTO

**Recovery Time Objective (RTO)** là thời gian mục tiêu để khôi phục dịch vụ sau sự cố. RPO đo mức dữ liệu có thể mất; RTO đo thời gian dịch vụ có thể ngừng hoặc suy giảm.

Một hệ thống có RPO gần bằng không vẫn có thể có RTO dài nếu failover, kiểm tra dữ liệu hoặc khôi phục hạ tầng mất nhiều thời gian.

## 14. Replication trong database

Database thường sao chép log thay đổi thay vì gửi lại toàn bộ database sau mỗi transaction.

### 14.1. Write-ahead log

WAL ghi lại thay đổi theo thứ tự trước khi page dữ liệu tương ứng được ghi xuống vị trí cuối cùng. Replica có thể nhận WAL và replay để tái tạo trạng thái.

~~~text
Client transaction
       |
       v
Primary database
       |
       +--> WAL record
                |
                +--> Local durable log
                |
                +--> Send to replica
                          |
                          v
                     Replica WAL
                          |
                          v
                     Replay / apply
~~~

### 14.2. Shipping, receiving, flushing và replay

Trong database có thể phân biệt:

- Log generation: primary tạo WAL record.
- Log shipping: primary gửi record qua mạng.
- Log receiving: standby nhận record.
- Log flushing: standby lưu log theo yêu cầu durability.
- Replay/apply: standby áp dụng log để cập nhật trạng thái database có thể đọc.

Một replica có thể nhận WAL nhanh nhưng replay chậm. Do đó, metric receive lag và replay lag cần được theo dõi riêng.

### 14.3. Read replica

Read replica giảm tải truy vấn đọc nhưng có thể trả dữ liệu cũ. Một số ứng dụng dùng primary cho các truy vấn sau ghi và replica cho báo cáo hoặc truy vấn chấp nhận eventual consistency.

Nếu replica lag vượt ngưỡng, hệ thống có thể tạm ngừng route đọc sang replica hoặc chọn replica khác.

## 15. Replication trong message broker và log system

Message broker có thể lưu mỗi partition hoặc log segment trên nhiều broker. Một leader replica nhận produce request, follower fetch log và xác nhận theo cấu hình.

Các thuật ngữ thường gặp:

- **Replication factor**: số bản sao của partition.
- **Leader replica**: replica nhận ghi và thường phục vụ đọc chính.
- **Follower replica**: replica theo log từ leader.
- **In-sync replicas (ISR)**: tập follower đáp ứng tiêu chí đồng bộ của broker.
- **Acknowledgement policy**: số hoặc loại replica cần xác nhận trước khi producer nhận thành công.

Ví dụ, một broker có thể yêu cầu leader và các replica trong ISR xác nhận theo policy. Nếu ISR giảm dưới mức tối thiểu, broker có thể từ chối ghi để tránh xác nhận một write có mức an toàn thấp hơn cấu hình.

Không nên suy ra rằng mọi broker có semantics giống database transaction. Cần xem chính xác ack policy, ISR membership, unclean leader election và durability của log.

## 16. Replication và consistency model

Consistency model mô tả những gì client có thể quan sát khi dữ liệu được cập nhật trên nhiều replica.

### 16.1. Strong consistency / linearizability

Linearizability yêu cầu mỗi thao tác có thể được xem như xảy ra tại một thời điểm duy nhất giữa lúc bắt đầu và kết thúc, đồng thời tôn trọng thứ tự thời gian thực của các thao tác không chồng lấn.

Một hệ thống có thể đạt linearizability bằng giao thức commit và đọc phù hợp, thường phải phối hợp qua quorum hoặc leader có thẩm quyền.

Synchronous replication có thể hỗ trợ strong consistency, nhưng chỉ chờ replica ACK chưa đủ nếu read path và failover không tuân thủ thứ tự commit.

### 16.2. Eventual consistency

Eventual consistency cho phép các replica tạm thời khác nhau, với điều kiện nếu không có cập nhật mới và việc truyền thông tiếp tục, chúng cuối cùng sẽ hội tụ.

Nó phù hợp với một số workload như feed, analytics hoặc cache phân tán, nơi dữ liệu cũ trong một khoảng thời gian có thể chấp nhận được.

### 16.3. Các bảo đảm theo phiên

Một ứng dụng có thể cần:

- **Read-your-writes**: sau khi client ghi, chính client đó đọc lại thấy thay đổi.
- **Monotonic reads**: client không thấy trạng thái lùi về phiên bản cũ hơn đã đọc trước đó.
- **Monotonic writes**: các ghi của một client được áp dụng theo thứ tự.
- **Writes-follow-reads**: ghi sau một lần đọc giữ quan hệ thứ tự cần thiết với dữ liệu đã đọc.

Các bảo đảm theo phiên có thể đạt bằng routing, session token, version hoặc causal metadata mà không yêu cầu mọi client luôn đọc từ leader.

## 17. Timeout, retry và kết quả không chắc chắn

Một client gửi write và chờ ACK. Nếu timeout, có ít nhất ba khả năng:

1. Request chưa đến leader.
2. Leader đã nhận nhưng chưa commit.
3. Write đã commit và ACK bị mất trên đường về.

Client không thể kết luận write thất bại chỉ từ timeout.

### 17.1. Idempotency key

Để retry an toàn, ứng dụng có thể gửi một idempotency key hoặc request ID duy nhất. Server lưu kết quả của request đó và trả lại kết quả cũ nếu nhận cùng ID lần nữa.

Điều này giúp tránh tạo hai giao dịch logic khi client không biết lần trước đã commit hay chưa.

### 17.2. Retry không giải quyết replication lag

Retry write có thể làm tăng tải và tạo duplicate nếu server không có idempotency. Với read từ replica lag, retry liên tục vào cùng replica không đảm bảo dữ liệu sẽ mới ngay.

Cần xác định lỗi là timeout, leader change, stale read hay replication lag và áp dụng retry/backoff/routing tương ứng.

## 18. Failure modes và điều gì có thể mất?

| Sự cố | Synchronous với quorum đúng | Asynchronous |
|---|---|---|
| Một follower chậm | Có thể làm tăng latency nếu cần follower đó; quorum có thể dùng replica khác | Leader thường vẫn ghi, lag có thể tăng |
| Một follower mất kết nối | Ghi tiếp nếu còn đủ quorum theo policy | Leader thường tiếp tục ghi |
| Leader hỏng ngay sau ACK | Write đã commit trên quorum có thể được giữ khi failover đúng | Write chưa đến replica có thể mất |
| Mất toàn bộ vùng chính | Phụ thuộc replica ở vùng khác có đồng bộ hay không | Có thể mất phần log chưa truyền sang vùng DR |
| Lỗi logic hoặc xóa nhầm | Có thể lan ngay sang replica đồng bộ | Có thể lan sau một khoảng trễ |
| Split brain | Consensus/fencing đúng giúp ngăn hai leader hợp lệ | Async đơn thuần không giải quyết split brain |

Không có replication mode nào tự xử lý mọi loại lỗi. Replication bảo vệ trước một số dạng lỗi phần cứng và node; backup, versioning, access control và quy trình vận hành xử lý các nhóm rủi ro khác.

## 19. Chọn chế độ theo yêu cầu nghiệp vụ

| Yêu cầu | Hướng thiết kế thường cân nhắc |
|---|---|
| Giao dịch tài chính cần bảo toàn write đã xác nhận trong phạm vi lỗi node | Synchronous/quorum commit với failover có consensus hoặc cơ chế an toàn tương đương |
| Feed hoặc cache chấp nhận dữ liệu cũ ngắn hạn | Asynchronous replication |
| Disaster recovery liên vùng, ưu tiên latency tại vùng chính | Async cross-region với RPO được chấp nhận |
| Cần latency thấp nhưng có ít nhất một bản sao nhận log trước ACK | Semi-synchronous, sau khi xác minh chính xác semantics |
| Đọc mở rộng, chấp nhận stale read có giới hạn | Read replicas và routing theo lag/session |
| Cần phục hồi sau xóa nhầm hoặc ransomware | Backup độc lập, immutable backup và kiểm thử restore; replication đơn thuần không đủ |

Các gợi ý này cần được điều chỉnh theo workload, giao thức và khả năng của sản phẩm cụ thể.

## 20. Đo lường và giám sát

Để vận hành replication, nên theo dõi:

- Write latency p50/p95/p99.
- Thời gian leader chờ ACK.
- RTT và packet loss giữa leader/follower.
- Log bytes sent, received, flushed và applied.
- Replication lag theo thời gian và theo log position.
- Số replica healthy, in-sync và số node có thể bỏ qua.
- Số lần synchronous mode fallback sang async nếu sản phẩm hỗ trợ.
- Số lần leader election, failover và thời gian phục hồi.
- Queue backlog, disk flush latency và apply throughput.
- Tình trạng quorum và commit index/epoch nếu giao thức cung cấp.

### 20.1. Đừng chỉ đặt cảnh báo theo lag trung bình

Lag trung bình thấp có thể che giấu một replica bị tụt rất xa. Nên theo dõi từng replica, lag lớn nhất, xu hướng và thời gian duy trì.

Với hệ thống dùng quorum, cần cảnh báo khi số replica đủ điều kiện xác nhận tiến gần ngưỡng tối thiểu. Nếu chỉ cảnh báo khi quorum đã mất, đội vận hành có thể không còn thời gian xử lý trước khi ghi bị gián đoạn.

### 20.2. Đo đúng mốc

Nếu metric chỉ đo thời gian follower nhận log, nó không cho biết log đã flush hay replay. Khi mục tiêu là read-after-write, cần đo đến thời điểm dữ liệu có thể đọc được. Khi mục tiêu là durability, cần hiểu chính xác flush semantics.

## 21. Ví dụ tính cửa sổ mất dữ liệu

Giả sử leader tạo 5.000 log record mỗi giây. Follower bất đồng bộ bị chậm 2 giây tại thời điểm leader hỏng.

Ước lượng số record chưa đến follower:

\[
5.000 \times 2 = 10.000 \text{ record}
\]

Đây chỉ là ước lượng nếu tốc độ log ổn định và lag đo đúng khoảng thời gian. Một record có thể đại diện transaction nhỏ hoặc lớn; số record không trực tiếp bằng số giao dịch hay số byte mất.

Nếu tốc độ log là 8 MiB/s và replica lag 2 giây, backlog theo byte xấp xỉ:

\[
8 \text{ MiB/s} \times 2 \text{ s} = 16 \text{ MiB}
\]

Nếu follower vẫn nhận dữ liệu nhưng replay chậm, 16 MiB có thể đã nằm bền vững trên follower; nguy cơ mất dữ liệu khác với trường hợp 16 MiB chưa hề được gửi. Cần phân biệt receive lag, durable lag và apply lag.

## 22. Checklist thiết kế replication

Trước khi đưa hệ thống vào production, hãy trả lời:

1. Leader và follower được bầu/chỉ định theo giao thức nào?
2. ACK của write đại diện cho received, flushed, applied hay committed?
3. Có bao nhiêu replica phải xác nhận?
4. Hệ thống chịu được bao nhiêu node lỗi mà vẫn tiếp tục ghi?
5. Khi không đủ replica, ghi sẽ block, fail hay fallback sang async?
6. Client timeout thì xác định kết quả transaction bằng cách nào?
7. Retry có idempotency key hoặc request ID không?
8. Read replica có thể stale đến mức nào?
9. Làm thế nào bảo đảm read-your-writes?
10. Failover chọn replica nào và ngăn leader cũ ra sao?
11. Có fencing hoặc term/epoch để tránh split brain không?
12. RPO/RTO được cam kết trong phạm vi lỗi nào?
13. Replication liên vùng là sync hay async?
14. Backup có độc lập với replication không?
15. Đã diễn tập mất node, partition mạng và restore dữ liệu chưa?

## 23. Những hiểu nhầm thường gặp

| Hiểu nhầm | Vì sao sai | Cách hiểu đúng |
|---|---|---|
| Synchronous nghĩa là mọi replica đều có dữ liệu | Một số hệ thống chỉ chờ một replica hoặc quorum | Đọc chính xác ACK policy |
| Replica đã nhận log nghĩa là đã bền vững | Dữ liệu có thể chỉ nằm trong RAM hoặc page cache | Phân biệt received, flushed và applied |
| Async luôn làm mất dữ liệu | Dữ liệu có thể bắt kịp trước sự cố | Async tạo cửa sổ rủi ro, không bảo đảm sẽ mất |
| Sync bảo đảm không mất dữ liệu trong mọi thảm họa | Phạm vi lỗi và durability có giới hạn | Xác định failure model và backup |
| Quorum là đủ để có linearizability | Còn cần ordering, version, commit và read protocol | Quorum là một thành phần của giao thức |
| Timeout nghĩa là write thất bại | ACK có thể bị mất sau khi commit | Xử lý kết quả không chắc chắn và idempotency |
| Replica lag chỉ là thời gian | Có thể đo theo receive, flush, apply hoặc log position | Xác định metric cụ thể |
| Replication thay thế backup | Lỗi logic có thể lan sang mọi replica | Backup độc lập và kiểm thử restore |
| Hai node không liên lạc được thì một node chắc chắn đã chết | Có thể chỉ là network partition | Dùng quorum, epoch và fencing |

## 24. Tự kiểm tra

1. Synchronous replication khác asynchronous replication ở thời điểm ACK nào?
2. Vì sao synchronous replication thường làm tăng write latency?
3. Một follower nhận log có đồng nghĩa log đã durable không?
4. Replication lag có thể được đo theo những mốc nào?
5. Vì sao đọc từ follower ngay sau khi ghi có thể trả dữ liệu cũ?
6. RPO khác RTO như thế nào?
7. Semi-synchronous replication khác chờ mọi replica ra sao?
8. Điều kiện \(R+W>N\) nói lên điều gì và không tự bảo đảm điều gì?
9. Vì sao quorum cần kết hợp với log ordering và epoch?
10. Synchronous replication khác consensus như thế nào?
11. Split brain là gì và fencing giúp gì?
12. Vì sao timeout không chứng minh write chưa commit?
13. Idempotency key giúp retry an toàn ra sao?
14. Vì sao replication không thay thế backup?
15. Cần phân biệt receive lag và replay lag để chẩn đoán điều gì?

**Gợi ý trả lời:** Sync chờ điều kiện xác nhận replica trước ACK còn async ACK trước khi replica bắt kịp; sync thêm RTT và flush latency; nhận log chưa chắc flush; lag có thể đo receive/flush/apply/log position; follower có thể chưa apply write; RPO đo lượng dữ liệu có thể mất còn RTO đo thời gian khôi phục; semi-sync chờ một tập con hoặc điều kiện xác nhận; \(R+W>N\) tạo giao nhau trong mô hình đơn giản nhưng không tự tạo linearizability; quorum cần version/order/commit rules; replication là truyền thay đổi còn consensus thống nhất thứ tự và leader; fencing ngăn leader cũ tiếp tục ghi; timeout có thể xảy ra sau commit; idempotency key giúp server nhận diện retry cùng thao tác; lỗi logic có thể lan đến replica nên cần backup độc lập; receive lag và replay lag phân biệt dữ liệu đã tới với dữ liệu đã áp dụng.

## 25. Kết luận

Sao chép đồng bộ và bất đồng bộ khác nhau chủ yếu ở điều kiện xác nhận write. Đồng bộ chờ replica hoặc quorum đạt một mốc xác định trước ACK, nhờ đó giảm cửa sổ mất dữ liệu nhưng tăng latency và phụ thuộc khả năng liên lạc với replica. Bất đồng bộ ACK sớm hơn và thường có latency thấp, nhưng tạo replication lag và nguy cơ mất các thay đổi chưa được sao chép khi leader hỏng. Semi-sync và quorum là các lựa chọn trung gian, nhưng bảo đảm thực tế phụ thuộc ACK semantics, log ordering, epoch, commit protocol và failover. Thiết kế tốt phải nêu rõ failure model, RPO/RTO, read consistency, retry semantics và backup độc lập; không thể đánh giá an toàn chỉ bằng nhãn sync hay async.
