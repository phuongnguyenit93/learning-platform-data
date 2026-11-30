# Quorum, giao nhau tập phản hồi và các giả định để bảo đảm an toàn

## 1. Vì sao hệ thống phân tán cần quorum?

Trong hệ thống phân tán, dữ liệu hoặc trạng thái thường được lưu trên nhiều replica để chịu lỗi node, lỗi thiết bị và mất kết nối. Khi một client đọc hoặc ghi, hệ thống phải quyết định cần bao nhiêu replica tham gia trước khi trả lời.

Nếu chỉ cần một replica phản hồi, hệ thống có thể tiếp tục hoạt động khi phần lớn node không liên lạc được, nhưng dữ liệu đọc có thể cũ và hai phía của một network partition có thể chấp nhận các lịch sử ghi khác nhau. Nếu yêu cầu mọi replica phản hồi, hệ thống khó tiến triển khi chỉ một node chậm hoặc mất kết nối.

**Quorum** là một tập phản hồi đủ điều kiện để một thao tác hoặc quyết định được chấp nhận. Quorum thường được thiết kế sao cho các tập cần thiết có giao nhau. Nhờ giao nhau, một thao tác sau có thể quan sát được thông tin mà thao tác trước đã ghi nhận, nếu protocol và trạng thái replica đáp ứng các giả định an toàn.

Quorum xuất hiện trong database replication, distributed storage, leader election, consensus protocol và một số hệ thống khóa phân tán. Nó kết nối trực tiếp với replication, consistency, fault tolerance, network partition và failover.

## 2. Mô hình N replica

Giả sử một dữ liệu được lưu trên tập replica cố định:

\[
V = \{r_1, r_2, \ldots, r_N\}
\]

Trong đó \(N\) là tổng số replica thuộc cấu hình hiện tại.

Một thao tác có thể yêu cầu:

- **Read quorum \(R\)**: số replica cần phản hồi cho một lần đọc.
- **Write quorum \(W\)**: số replica cần xác nhận một lần ghi.
- **Quorum size \(Q\)**: kích thước một tập quorum trong giao thức cụ thể.

Các ký hiệu này là cách mô hình hóa phổ biến, không phải mọi sản phẩm đều dùng đúng tên hoặc cùng semantics. Một ACK có thể có nghĩa là đã nhận dữ liệu, đã ghi log bền vững, đã áp dụng thay đổi hoặc đã commit theo protocol.

~~~mermaid
flowchart TD
    C["Client"] --> P["Coordinator"]
    P --> A["Replica A"]
    P --> B["Replica B"]
    P --> D["Replica C"]
    A --> Q["Đủ điều kiện quorum?"]
    B --> Q
    D --> Q
    Q -->|Có| S["Hoàn tất theo protocol"]
    Q -->|Chưa| W["Chờ, retry hoặc báo lỗi"]
~~~

Quorum không nhất thiết là mọi replica. Một hệ thống ba replica có thể chỉ cần hai phản hồi để đạt majority quorum.

## 3. Tập giao nhau là gì?

Hai tập \(A\) và \(B\) giao nhau nếu tồn tại ít nhất một phần tử thuộc cả hai:

\[
A \cap B \ne \varnothing
\]

Trong replication, phần tử chung là một replica đã tham gia cả hai tập phản hồi. Nếu thao tác ghi trước và thao tác đọc sau có ít nhất một replica chung, replica đó có cơ hội mang thông tin về lần ghi đến lần đọc.

Ví dụ với ba replica:

- Write quorum: \(\{r_1,r_2\}\).
- Read quorum: \(\{r_2,r_3\}\).
- Giao nhau: \(\{r_2\}\).

Replica \(r_2\) là điểm giao nhau. Tuy nhiên, chỉ có giao nhau về thành viên chưa chứng minh rằng lần đọc sẽ trả giá trị mới nhất. Cần xem replica đã lưu dữ liệu gì, phiên bản nào, và protocol chọn kết quả đọc ra sao.

## 4. Điều kiện giao nhau giữa read quorum và write quorum

Với \(N\) replica trong cùng một tập thành viên, nếu mọi write quorum có ít nhất \(W\) replica và mọi read quorum có ít nhất \(R\) replica, điều kiện:

\[
R + W > N
\]

đảm bảo mọi read quorum và write quorum đều có ít nhất một replica chung.

### 4.1. Chứng minh bằng phản chứng

Giả sử một read quorum \(A\) và một write quorum \(B\) không giao nhau.

Khi đó:

\[
|A \cup B| = |A| + |B| \ge R + W
\]

Nhưng \(A\) và \(B\) đều là tập con của \(V\), nên:

\[
|A \cup B| \le N
\]

Nếu \(R+W>N\), hai điều kiện trên mâu thuẫn. Vì vậy \(A\cap B\) phải khác rỗng.

Lập luận tương tự còn cho cận dưới về số replica chung:

\[
|A \cap B| \ge R + W - N
\]

Nếu vế phải bằng 1, ta chỉ biết chắc có ít nhất một replica chung. Nếu lớn hơn 1, mọi cặp quorum hợp lệ phải chia sẻ ít nhất số replica tương ứng.

### 4.2. Ví dụ với N = 5

Giả sử có năm replica và:

- \(W=3\): ghi cần ba replica xác nhận.
- \(R=3\): đọc cần ba replica phản hồi.

Ta có:

\[
R+W=3+3=6>5
\]

Vì vậy, mọi read quorum gồm ba node đều giao với mọi write quorum gồm ba node ít nhất một node.

## 5. Điều kiện write-write intersection

Nếu hai thao tác ghi cũng phải giao nhau, điều kiện kích thước quorum là:

\[
2W > N
\]

Điều kiện này bảo đảm mọi hai write quorum có ít nhất một replica chung.

Ví dụ với \(N=5\), nếu \(W=3\), hai tập ghi bất kỳ gồm ba replica phải giao nhau ít nhất một replica.

Write-write intersection hữu ích khi protocol cần ngăn hai lần ghi xung đột cùng được chấp nhận trên hai tập replica rời nhau. Nhưng node chung phải có quy tắc version, serialization hoặc consensus để quyết định thứ tự. Một node chỉ nhận hai giá trị khác nhau mà không có quy tắc giải quyết thì giao nhau không tự ngăn được xung đột.

## 6. Majority quorum

Với \(N\) node, majority quorum có kích thước:

\[
Q = \left\lfloor \frac{N}{2} \right\rfloor + 1
\]

Một majority lớn hơn một nửa số node. Vì vậy, hai majority bất kỳ trong cùng cấu hình luôn giao nhau.

| Tổng node \(N\) | Majority \(Q\) | Node có thể không phản hồi mà vẫn đủ majority |
|---:|---:|---:|
| 1 | 1 | 0 |
| 3 | 2 | 1 |
| 4 | 3 | 1 |
| 5 | 3 | 2 |
| 7 | 4 | 3 |
| 9 | 5 | 4 |

### 6.1. Vì sao thường dùng số node lẻ?

Với cùng khả năng chịu lỗi node, cấu hình số node lẻ thường có hiệu quả quorum tốt hơn. Ví dụ, ba node cần hai phiếu và chịu được một node lỗi; bốn node vẫn cần ba phiếu nếu dùng majority, cũng chỉ chịu được một node lỗi.

Điều này không có nghĩa số node lẻ luôn tối ưu. Placement theo rack/zone, latency, chi phí và mô hình failure domain có thể quan trọng hơn phép đếm đơn giản.

### 6.2. Majority giao nhau tối thiểu một node

Với \(N=5\), majority có ba node. Hai tập ba node có thể giao nhau đúng một node:

- \(A=\{r_1,r_2,r_3\}\)
- \(B=\{r_3,r_4,r_5\}\)

Node \(r_3\) là thành viên chung. Nếu \(r_3\) là node lỗi hoặc protocol không bảo vệ trạng thái của nó, giao nhau về số lượng chưa đủ để bảo đảm an toàn.

## 7. Read/write quorum không nhất thiết bằng nhau

Điều kiện \(R+W>N\) cho phép chọn kích thước đọc và ghi khác nhau.

| Cấu hình | Ví dụ với N = 5 | Đặc điểm |
|---|---|---|
| Read ưu tiên | \(R=2, W=4\) | Đọc ít replica hơn; ghi tốn nhiều phản hồi hơn |
| Cân bằng | \(R=3, W=3\) | Cả đọc và ghi cần majority |
| Write ưu tiên | \(R=4, W=2\) | Ghi cần ít phản hồi hơn; đọc phải hỏi nhiều replica |

Các ví dụ trên đều thỏa \(R+W>5\). Tuy nhiên, nếu hệ thống yêu cầu hai write bất kỳ phải giao nhau, \(W=2\) với \(N=5\) không thỏa \(2W>N\). Khi đó, protocol phải có cách khác để ngăn các ghi xung đột, hoặc cấu hình này không phù hợp với yêu cầu.

## 8. Flexible quorum

Một số hệ thống dùng **flexible quorum**, tức read quorum và write quorum có kích thước hoặc quy tắc khác majority truyền thống.

Mục tiêu có thể là giảm latency cho một loại thao tác hoặc tối ưu workload đọc/ghi. Điều kiện an toàn phụ thuộc chính xác vào các loại quorum mà protocol dùng.

Ví dụ, nếu hệ thống chỉ yêu cầu read quorum giao với write quorum, có thể chọn \(R+W>N\). Nếu hai write phải giao nhau, cần thêm điều kiện \(2W>N\), trừ khi protocol cung cấp cơ chế serialization khác.

Không nên chỉ nhìn vào số lượng ACK. Cần xác định:

- Những tập node nào được phép tạo thành quorum?
- Quorum đọc có cần giao với mọi quorum ghi hay chỉ một loại commit quorum?
- Hai lần ghi có thể được chấp nhận đồng thời không?
- Node phản hồi có bắt buộc thuộc cùng membership epoch không?
- Quorum có bao gồm node witness chỉ bỏ phiếu nhưng không lưu dữ liệu không?

## 9. Weighted quorum và failure domain

Trong một số thiết kế, replica có trọng số khác nhau. Khi đó quorum được xác định theo tổng weight thay vì số node.

Ví dụ, ba vùng có weight lần lượt 2, 1 và 1. Một quorum có thể cần tổng weight lớn hơn một ngưỡng. Tuy nhiên, việc đặt weight phải bảo đảm mọi tập quorum hợp lệ vẫn có giao nhau theo yêu cầu protocol.

Gọi tổng weight của tất cả thành viên là \(T\), ngưỡng read là \(R_w\) và ngưỡng write là \(W_w\). Nếu mỗi thành viên có weight dương, mỗi node chỉ được tính một lần và mọi quorum được chọn trong cùng membership, điều kiện:

\[
R_w + W_w > T
\]

buộc read quorum và write quorum giao nhau. Tương tự, \(2W_w>T\) buộc hai write quorum giao nhau.

Weighted quorum có thể hữu ích khi:

- Một số node có dung lượng hoặc vai trò khác nhau.
- Có witness ở vị trí riêng.
- Muốn ưu tiên một số failure domain.

Nhưng weight không thay thế placement an toàn. Nếu hai quorum có giao nhau chỉ nhờ một witness không lưu log, witness đó không thể tự cung cấp dữ liệu mới nhất cho recovery.

## 10. Giao nhau không đồng nghĩa với dữ liệu mới nhất

Đây là giới hạn quan trọng nhất của lập luận quorum đơn giản.

Giả sử write quorum là \(\{r_1,r_2,r_3\}\), đã ghi giá trị \(v_2\). Một read quorum sau đó là \(\{r_3,r_4,r_5\}\). Hai tập giao nhau tại \(r_3\).

Nếu \(r_3\) đã lưu \(v_2\), nhưng coordinator đọc các replica khác trước và chọn \(v_1\) mà không so sánh version, kết quả vẫn có thể cũ.

Để tận dụng giao nhau, protocol cần thêm:

- Version, timestamp logic, term hoặc log index để so sánh trạng thái.
- Quy tắc chọn giá trị đã commit mới nhất.
- Quy tắc xử lý ghi đồng thời và conflict.
- Quy tắc không cho replica cũ ghi đè trạng thái mới.
- Cơ chế read repair hoặc anti-entropy khi cần hội tụ.

Quorum intersection là điều kiện cấu trúc; consistency còn phụ thuộc thuật toán vận hành trên cấu trúc đó.

## 11. Crash fault và Byzantine fault

Quorum thường được giải thích trước hết trong mô hình **crash fault**: node có thể dừng, mất kết nối hoặc không phản hồi, nhưng không cố ý gửi thông tin sai hoặc hành xử tùy tiện.

**Byzantine fault** cho phép node lỗi gửi thông điệp sai, mâu thuẫn, giả mạo hoặc phối hợp với node lỗi khác.

Một giao thức an toàn trong crash-fault model không tự động an toàn trước Byzantine behavior.

### 11.1. Quorum trong crash fault

Trong Raft hoặc Paxos điển hình, majority quorum được dùng để đạt giao nhau giữa các quyết định. Các node được giả định tuân thủ protocol, và an toàn còn dựa trên quy tắc term/ballot, log matching, commit và persistence.

### 11.2. Quorum trong Byzantine fault

Với \(N=3f+1\) replica và tối đa \(f\) replica Byzantine, nhiều giao thức BFT dùng quorum \(2f+1\).

Hai quorum \(2f+1\) trong tổng số \(3f+1\) node giao nhau ít nhất:

\[
2(2f+1)-(3f+1)=f+1
\]

Nếu tối đa \(f\) node Byzantine, phần giao nhau có ít nhất một node trung thực.

Đây là ví dụ phổ biến cho một cấu hình BFT, không phải công thức dùng nguyên trạng cho mọi protocol Byzantine. Protocol cụ thể còn cần chữ ký hoặc xác thực thông điệp, view/epoch, quy tắc prepare/commit và giới hạn lỗi.

## 12. Replica giao nhau phải giữ trạng thái như thế nào?

Để một replica chung có giá trị đối với an toàn, nó cần giữ thông tin đủ để protocol nhận biết quyết định trước đó.

Tùy hệ thống, thông tin này có thể gồm:

- Log entry và index.
- Term, epoch hoặc ballot.
- Commit index hoặc certificate.
- Version vector hoặc causal metadata.
- Chữ ký hoặc bằng chứng quorum.
- Trạng thái đã flush bền vững nếu protocol dựa vào durability.

Nếu node khởi động lại rồi quên một phiếu đã cấp, hoặc log chưa được lưu bền vững trước ACK, protocol có thể phá vỡ giả định giao nhau trên trạng thái thực tế.

## 13. Quorum và consensus

Consensus là bài toán để các node thống nhất một giá trị hoặc thứ tự quyết định trong điều kiện thông điệp trễ, mất và node lỗi. Quorum thường là thành phần cốt lõi của consensus.

### 13.1. Vai trò của quorum trong Raft

Raft dùng majority để:

- Bầu leader.
- Replicate log entry.
- Xác định một số log entry đã commit theo quy tắc của protocol.

Một node không thể tự tuyên bố leader chỉ vì nó còn sống. Nó cần nhận phiếu từ majority trong một term. Leader mới phải tuân thủ quy tắc log freshness khi xin phiếu.

### 13.2. Vai trò của quorum trong Paxos

Paxos dùng quorum ở các phase prepare và accept. Các quorum được thiết kế để quyết định đã được chấp nhận trước đó không thể bị một proposal sau bỏ qua theo cách vi phạm safety.

Các biến thể Paxos có thể dùng nhiều cấu hình quorum khác nhau, nhưng phải duy trì các điều kiện giao nhau mà proof của protocol yêu cầu.

### 13.3. Quorum không phải consensus

Chọn đủ số ACK theo một công thức không tự tạo thành consensus protocol. Cần có thứ tự proposal, quy tắc chọn leader/ballot, xử lý message đến muộn, persistence và recovery. Một ứng dụng tự đếm ba phản hồi trong năm node nhưng không xử lý các trường hợp này vẫn có thể gặp split brain hoặc mất quyết định đã commit.

## 14. Quorum, leader election và fencing

Trong mô hình leader-based, quorum có thể giúp bầu leader mới sau khi leader cũ mất kết nối. Nhưng node cũ có thể vẫn chạy trong một network partition và tiếp tục tin rằng nó là leader.

Để tránh hai leader cùng ghi:

- Dùng term/epoch tăng đơn điệu.
- Mọi thao tác ghi phải gắn với quyền leader hiện hành.
- Storage hoặc downstream resource cần từ chối token/epoch cũ khi cần fencing.
- Leader mới chỉ phục vụ sau khi đạt điều kiện election và recovery theo protocol.

Heartbeat timeout chỉ cho biết một node không phản hồi đúng hạn; nó không chứng minh node đó đã tắt. Mạng có thể bị partition trong khi tiến trình cũ vẫn hoạt động.

## 15. Network partition và safety so với liveness

**Safety** nghĩa là hệ thống không đưa ra kết quả sai, ví dụ không commit hai giá trị xung đột cho cùng một vị trí log. **Liveness** nghĩa là hệ thống có thể tiếp tục tiến triển và hoàn tất thao tác.

Khi mạng bị partition:

- Chỉ phía có thể tạo quorum mới có thể tiếp tục các quyết định cần quorum trong protocol majority thông thường.
- Phía còn lại có thể phải từ chối hoặc chờ, dù các node ở đó vẫn chạy.
- Nếu cả hai phía đều tự chấp nhận ghi mà không có cơ chế bảo vệ, có thể tạo hai lịch sử xung đột.

Quorum thường ưu tiên safety bằng cách ngăn phía không đủ phiếu commit. Đổi lại, một số thao tác không thể hoàn tất trong partition.

## 16. Giả định membership cố định

Điều kiện \(R+W>N\) giả định các quorum được chọn từ cùng một tập thành viên \(V\) với kích thước \(N\).

Trong hệ thống thật, membership có thể thay đổi khi:

- Thêm hoặc loại replica.
- Thay node lỗi.
- Di chuyển replica sang rack hoặc zone khác.
- Thay đổi weight.
- Chuyển cấu hình replication factor.

Nếu client hoặc coordinator dùng hai danh sách membership khác nhau mà không có protocol chuyển tiếp an toàn, hai quorum có thể không giao nhau dù mỗi bên đều tưởng mình đạt majority.

## 17. Reconfiguration và joint consensus

Thay đổi membership cần xử lý như một quyết định phân tán. Một cách phổ biến trong Raft là **joint consensus**: trong giai đoạn chuyển tiếp, quyết định phải được chấp nhận theo cả cấu hình cũ và cấu hình mới.

~~~mermaid
flowchart TD
    A["Cấu hình cũ: Cold"] --> B["Cấu hình chuyển tiếp: Cold + Cnew"]
    B --> C["Cấu hình mới: Cnew"]
    B --> D["Quorum theo cả hai cấu hình"]
~~~

Joint configuration giúp duy trì giao nhau giữa các quyết định khi tập thành viên thay đổi. Chi tiết cụ thể phụ thuộc protocol; không thể chỉ cập nhật danh sách node trên từng máy theo ý muốn rồi tiếp tục dùng công thức majority cũ.

### 17.1. Vì sao thêm node không chỉ là tăng N?

Nếu một phía dùng \(N=3\), majority là 2; phía khác đã chuyển sang \(N=5\), majority là 3. Một tập hai node của cấu hình cũ và một tập ba node của cấu hình mới có thể không giao nhau nếu membership khác nhau.

Protocol reconfiguration phải quy định thứ tự chuyển đổi, quorum nào có hiệu lực và khi nào có thể loại cấu hình cũ.

## 18. Witness và replica chỉ bỏ phiếu

Một **witness** có thể tham gia quorum hoặc election mà không lưu toàn bộ dữ liệu ứng dụng. Nó giúp phân xử trong một số kiến trúc HA.

Witness có thể giúp xác định phía nào có quyền tiếp tục, nhưng không thể thay thế data replica khi cần phục hồi nội dung. Nếu một quorum chỉ giao nhau ở witness, proof về giao nhau của phiếu không tự chứng minh rằng dữ liệu mới nhất còn trên node có thể phục hồi.

Cần phân biệt:

- **Voting member**: có quyền bỏ phiếu trong quorum.
- **Data-bearing replica**: lưu dữ liệu hoặc log cần cho recovery.
- **Learner/non-voting replica**: nhận log nhưng không tham gia quyết định quorum.

Các vai trò này khác nhau giữa sản phẩm và protocol.

## 19. Quorum và durability

Một replica trả ACK không nhất thiết đã lưu dữ liệu bền vững. Nếu ACK được gửi khi log mới nằm trong RAM hoặc page cache, mất điện có thể làm trạng thái đó biến mất.

Để quorum hỗ trợ durability, cần xác định:

- ACK xảy ra trước hay sau flush.
- Storage có bảo đảm flush đúng nghĩa không.
- Log và metadata cần thiết có được lưu bền vững không.
- Node restart có phục hồi đúng term, vote và log không.
- Quorum certificate hoặc quyết định commit có được giữ đủ lâu không.

Durability còn phụ thuộc filesystem, controller cache, thiết bị lưu trữ và failure model. Quorum count không thay thế hợp đồng durability của storage.

## 20. Read quorum và cách chọn giá trị

Khi một read quorum trả về nhiều phiên bản, coordinator cần biết giá trị nào có thể được trả về.

Một số chiến lược:

- Chọn version cao nhất theo quy tắc version hợp lệ của hệ thống.
- Dùng log index/commit index để xác định dữ liệu đã commit.
- Đọc từ leader có thẩm quyền nếu protocol yêu cầu.
- Dùng read repair để cập nhật replica cũ sau khi phát hiện khác biệt.
- Dùng causal metadata hoặc version vector khi hệ thống cho phép concurrent updates.

Không phải lúc nào timestamp lớn nhất cũng là giá trị đúng. Đồng hồ vật lý có thể lệch; hai ghi có thể đồng thời; timestamp do client cung cấp có thể không đáng tin. Protocol phải định nghĩa thứ tự và conflict resolution.

## 21. Sloppy quorum, hinted handoff và giới hạn giao nhau

Một số hệ thống ưu tiên availability bằng cách cho phép node coordinator ghi tạm lên replica thay thế khi replica đích không truy cập được. Cơ chế này thường được gọi là **sloppy quorum**; sau đó dữ liệu có thể được chuyển về replica dự kiến bằng **hinted handoff**.

Khi đó, tập node nhận ghi có thể không còn là quorum trong membership cố định ban đầu. Điều kiện \(R+W>N\) trên tập node gốc không tự động chứng minh read quorum sẽ giao với tập node thay thế.

Các hệ thống dùng sloppy quorum cần thêm versioning, reconciliation, repair và quy tắc conflict. Đây là một đánh đổi consistency/availability có chủ đích, không nên đánh giá bằng công thức quorum đơn giản.

## 22. Ví dụ: phân tích một cấu hình năm node

Giả sử hệ thống có năm replica \(A,B,C,D,E\), dùng write quorum 3 và read quorum 3.

Một lần ghi:

\[
W_1 = \{A,B,C\}
\]

Một lần đọc sau đó:

\[
R_1 = \{C,D,E\}
\]

Hai tập giao nhau tại \(C\). Nếu \(C\) đã lưu bền vững log của write và protocol buộc read chọn trạng thái có version/log position phù hợp, lần đọc có thể nhận biết write trước.

### 22.1. Khi một node lỗi

Nếu \(E\) lỗi, read quorum có thể dùng \(\{A,C,D\}\) hoặc một tập ba node khác còn sống. Với ba node sẵn sàng, thao tác vẫn có thể đạt quorum.

### 22.2. Khi hai node lỗi

Nếu chỉ còn ba node liên lạc được, majority 3 vẫn có thể hoạt động. Nếu chỉ còn hai node, không đủ quorum; protocol majority thường phải dừng các quyết định cần quorum.

### 22.3. Khi có partition 3–2

Phía ba node có thể tạo majority; phía hai node không thể. Nếu cả hai phía cùng chấp nhận ghi, hệ thống không còn tuân thủ giả định quorum an toàn.

## 23. Những lỗi thiết kế và hiểu nhầm thường gặp

| Hiểu nhầm hoặc lỗi | Hệ quả | Cách hiểu đúng |
|---|---|---|
| \(R+W>N\) tự động bảo đảm linearizability | Đọc có thể vẫn trả version cũ | Cần ordering, commit và read protocol |
| Chỉ cần có một node giao nhau | Node chung có thể lỗi hoặc thiếu log | Xác định crash/Byzantine model và durability |
| Mọi ACK đều giống nhau | Nhầm received với durable/committed | Định nghĩa semantics của ACK |
| Majority chỉ là công thức số học | Có thể quên term, epoch và log rules | Majority là thành phần của protocol |
| Tự đổi membership trên từng node | Hai cấu hình có thể tạo quorum rời nhau | Dùng reconfiguration protocol |
| Witness được tính như data replica | Có thể không còn dữ liệu để recover | Tách voting member và data-bearing replica |
| Sloppy quorum vẫn thỏa công thức trên N gốc | Node nhận ghi có thể nằm ngoài tập replica ban đầu | Phân tích tập thành viên thực tế và repair |
| Heartbeat timeout chứng minh leader đã chết | Partition có thể tạo hai leader | Dùng epoch, quorum và fencing |
| Quorum luôn tiếp tục hoạt động khi partition | Phía không đủ quorum phải dừng | Phân biệt safety và liveness |
| Replication/quorum thay thế backup | Lỗi logic có thể lan qua mọi replica | Duy trì backup độc lập và kiểm thử restore |

## 24. Checklist kiểm tra một thiết kế quorum

Trước khi triển khai, hãy xác định:

1. Tập thành viên \(V\) và giá trị \(N\) là gì?
2. Những tập node nào được coi là read quorum?
3. Những tập node nào được coi là write/commit quorum?
4. Điều kiện giao nhau nào cần thiết: read-write, write-write hay cả hai?
5. Replica chung có phải data-bearing replica không?
6. ACK có nghĩa received, flushed, persisted hay committed?
7. Protocol dùng version, term, epoch và log index nào?
8. Node restart có giữ vote, term và log bền vững không?
9. Hệ thống giả định crash fault hay Byzantine fault?
10. Khi network partition, phía nào được phép tiến triển?
11. Cách ngăn leader cũ tiếp tục ghi là gì?
12. Membership được thay đổi theo protocol nào?
13. Có witness, learner hoặc non-voting replica không?
14. Có sloppy quorum hoặc hinted handoff không?
15. Đã kiểm thử failover, partition, restart và phục hồi log chưa?
16. Có backup độc lập và quy trình restore không?

## 25. Tự kiểm tra

1. Quorum là gì và vì sao hệ thống phân tán dùng nó?
2. Điều kiện \(R+W>N\) bảo đảm điều gì?
3. Vì sao \(2W>N\) bảo đảm hai write quorum giao nhau?
4. Với \(N=5\), majority quorum có bao nhiêu node?
5. Hai majority bất kỳ giao nhau tối thiểu bao nhiêu node?
6. Vì sao quorum intersection không tự bảo đảm đọc được giá trị mới nhất?
7. Read quorum và write quorum có thể có kích thước khác nhau không?
8. Flexible quorum cần kiểm tra những loại giao nhau nào?
9. Weighted quorum khác quorum đếm node như thế nào?
10. Crash fault khác Byzantine fault ra sao?
11. Vì sao một cấu hình BFT thường dùng \(N=3f+1\) và quorum \(2f+1\)?
12. Replica chung cần giữ những thông tin gì để hỗ trợ safety?
13. Quorum tham gia vào Raft/Paxos như thế nào?
14. Vì sao quorum count không tự tạo thành consensus protocol?
15. Network partition ảnh hưởng safety và liveness ra sao?
16. Vì sao thay đổi membership cần joint consensus hoặc protocol tương đương?
17. Witness có thay thế data-bearing replica được không?
18. ACK trước flush ảnh hưởng durability thế nào?
19. Sloppy quorum làm thay đổi giả định giao nhau ra sao?
20. Vì sao quorum không thay thế backup?

**Gợi ý trả lời:** Quorum là tập phản hồi đủ điều kiện; \(R+W>N\) buộc read và write quorum giao nhau; \(2W>N\) buộc hai write quorum giao nhau; với năm node majority là ba; hai majority giao nhau ít nhất một node; node chung cần mang version/log và read protocol phải chọn trạng thái hợp lệ; R và W có thể khác nhau; flexible quorum phải chứng minh mọi cặp tập cần thiết giao nhau; weighted quorum đếm tổng weight; crash node dừng còn Byzantine node có thể gửi thông tin sai; \(3f+1\) với \(2f+1\) tạo giao nhau ít nhất \(f+1\), trong đó có node trung thực nếu tối đa f Byzantine; replica cần log, term/epoch, index và commit evidence; Raft/Paxos dùng quorum cho election và commit/accept; consensus còn cần ordering, persistence và recovery; partition có thể buộc phía không đủ quorum dừng để giữ safety; joint consensus bảo vệ giao nhau khi đổi membership; witness chỉ bỏ phiếu không lưu đủ dữ liệu; ACK trước flush có thể mất khi node hỏng; sloppy quorum có thể ghi lên node thay thế ngoài tập gốc; lỗi logic có thể lan sang replica nên cần backup độc lập.

## 26. Kết luận

Quorum giới hạn những tập replica đủ điều kiện xác nhận một thao tác hoặc quyết định. Với tập thành viên cố định gồm \(N\) replica, điều kiện \(R+W>N\) bảo đảm read quorum giao với write quorum, còn \(2W>N\) bảo đảm hai write quorum giao nhau. Majority là trường hợp phổ biến, nhưng flexible và weighted quorum có thể phù hợp với các mục tiêu latency hoặc failure domain khác nhau. Giao nhau về thành viên chỉ là nền tảng toán học: an toàn thực tế còn cần replica giữ log bền vững, version và epoch nhất quán, quy tắc commit/read đúng, xử lý crash hoặc Byzantine fault phù hợp, cùng protocol reconfiguration và fencing. Khi đánh giá một thiết kế, phải nêu rõ membership, failure model, ACK semantics, safety, liveness và cách phục hồi; chỉ đếm đủ phản hồi không đủ để chứng minh một hệ thống phân tán an toàn.
