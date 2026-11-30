# Raft hoặc Paxos ở mức khái niệm: thống nhất một nhật ký có thứ tự

Một dịch vụ phân tán thường chạy trên nhiều máy để tăng khả năng chịu lỗi và duy trì hoạt động khi một máy bị hỏng. Nhưng khi nhiều máy cùng lưu một bản sao dữ liệu, chúng cần thống nhất rằng thao tác nào xảy ra trước, thao tác nào xảy ra sau và trạng thái nào được xem là đã chấp nhận. Nếu mỗi máy tự quyết định thứ tự cập nhật, các bản sao có thể đi lệch nhau và trả lời những kết quả mâu thuẫn.

**Đồng thuận (consensus)** giải quyết bài toán để nhiều nút thống nhất một giá trị hoặc một chuỗi quyết định dù thông điệp có thể bị trễ, mất và một số nút có thể dừng hoạt động. Một ứng dụng quan trọng là **replicated log**: các nút thống nhất cùng một nhật ký lệnh có thứ tự, rồi áp dụng các lệnh đó lên máy trạng thái của mình.

Bài học này dùng **Raft** làm ví dụ khái niệm. Raft tổ chức các nút thành follower, candidate và leader; leader điều phối việc ghi nhật ký, sao chép mục nhật ký sang follower và xác nhận mục đã commit khi đạt đa số. Paxos là một họ thuật toán đồng thuận khác có cùng mục tiêu nền tảng; cuối bài sẽ đặt Raft cạnh Paxos để làm rõ điểm chung và khác biệt ở mức khái niệm.

Trong module **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS**, nội dung này kết nối kiến thức mạng, lưu trữ, tiến trình và độ tin cậy của hệ phân tán. Trọng tâm là hiểu cách một nhóm máy tạo ra thứ tự cập nhật thống nhất, giới hạn của đa số khi mạng bị chia cắt và những điều ứng dụng vẫn phải tự xử lý.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích bài toán đồng thuận trong hệ thống phân tán và vai trò của replicated log.
- Mô tả vai trò follower, candidate và leader trong Raft.
- Giải thích election term, heartbeat, RequestVote và AppendEntries ở mức khái niệm.
- Mô tả cách leader sao chép log và xác định mục nào đã commit.
- Giải thích vì sao đa số tạo ra các quorum giao nhau và hỗ trợ giữ an toàn dữ liệu.
- Phân biệt safety với liveness khi một phần cluster mất kết nối.
- Phân biệt mục log đã nhận, đã commit và đã được áp dụng lên state machine.
- Nhận diện giới hạn của consensus: lỗi Byzantine, tác dụng phụ ngoài state machine, đọc tuyến tính và cấu hình thành viên.
- So sánh mục tiêu chung của Raft và Paxos ở mức khái niệm.

## 1. Bài toán: nhiều bản sao cần cùng một thứ tự

Giả sử một dịch vụ quản lý số dư tài khoản chạy trên ba máy. Mỗi máy lưu một bản sao dữ liệu. Hai yêu cầu đến gần như đồng thời:

1. Gửi 100.000 đồng vào tài khoản.
2. Rút 50.000 đồng khỏi tài khoản.

Nếu máy A áp dụng gửi tiền trước rồi rút tiền, còn máy B áp dụng rút tiền trước rồi gửi tiền, các bản sao có thể tính ra trạng thái khác nhau. Với những thao tác không giao hoán, thứ tự thực thi ảnh hưởng đến kết quả.

Một cách giải quyết là thống nhất thứ tự lệnh trước, rồi yêu cầu mọi bản sao áp dụng cùng thứ tự đó:

~~~text
Client commands
      |
      v
Consensus protocol
      |
      v
Ordered replicated log
      |
      +------------------+
      |                  |
      v                  v
 State machine A     State machine B
      |                  |
      v                  v
  State A             State B
~~~

Ví dụ nhật ký đã thống nhất:

~~~text
Index 1: OpenAccount(73)
Index 2: Deposit(73, 100000)
Index 3: Withdraw(73, 50000)
Index 4: SetLimit(73, 200000)
~~~

Nếu mọi bản sao bắt đầu từ cùng trạng thái, áp dụng cùng các lệnh theo cùng thứ tự và các lệnh có tính xác định, chúng sẽ đi đến cùng trạng thái logic.

Đây là ý tưởng của **state machine replication**. Consensus giúp các nút thống nhất nhật ký lệnh; state machine áp dụng nhật ký đó để tạo trạng thái dịch vụ.

### 1.1. Vì sao không chỉ gửi lệnh cho tất cả máy?

Nếu client tự gửi cùng một lệnh đến mọi nút, các thông điệp có thể đến theo thứ tự khác nhau. Một nút có thể nhận lệnh A trước B, nút khác nhận B trước A. Việc gửi bản sao không tự tạo ra thứ tự chung.

Cũng không đủ nếu mỗi nút tự chọn lệnh tiếp theo theo đồng hồ cục bộ. Đồng hồ máy có thể lệch, thông điệp có thể trễ và một nút có thể mất kết nối. Thời điểm một máy nhìn thấy sự kiện không chứng minh rằng các máy khác đã nhìn thấy cùng thứ tự.

Consensus cung cấp một quy tắc phối hợp để thống nhất quyết định, ngay cả khi việc trao đổi thông điệp không hoàn hảo.

## 2. Consensus, replicated log và state machine

Ba khái niệm thường đi cùng nhau nhưng có vai trò khác nhau:

- **Consensus:** các nút thống nhất một quyết định hoặc một giá trị.
- **Replicated log:** lưu các quyết định theo một thứ tự chỉ số, thường mỗi mục chứa lệnh và thông tin term.
- **State machine:** thực thi các lệnh đã commit theo đúng thứ tự để cập nhật trạng thái ứng dụng.

Trong một hệ thống Raft, log là chuỗi mục có thứ tự. Mỗi mục thường chứa:

- **Index:** vị trí của mục trong log.
- **Term:** term mà leader tạo mục đó.
- **Command:** lệnh hoặc dữ liệu cần áp dụng.

Ví dụ:

| Index | Term | Command |
|---:|---:|---|
| 1 | 1 | OpenAccount(42) |
| 2 | 1 | SetRole(42, reader) |
| 3 | 2 | CreateProject(9) |
| 4 | 2 | AddMember(9, 42) |

Index xác định thứ tự trong log. Term cho biết mục được tạo trong giai đoạn lãnh đạo nào. Hai trường này giúp follower kiểm tra xem phần đầu log có khớp với leader hay không.

Một mục có thể đã được lưu trên một hoặc vài nút nhưng chưa được commit. **Commit** là trạng thái mà giao thức xem mục đã được chấp nhận an toàn và có thể áp dụng vào state machine. Sau khi commit, các nút áp dụng mục theo thứ tự index.

Không nên nhầm ba trạng thái:

1. **Received/appended:** nút đã nhận và ghi mục vào log cục bộ.
2. **Committed:** giao thức đã xác định mục được chấp nhận.
3. **Applied:** nút đã thực thi lệnh lên state machine cục bộ.

Một mục có thể đã được append nhưng chưa commit; mục đã commit có thể chưa được một nút áp dụng ngay vì nút đó đang bận hoặc vừa khởi động lại.

## 3. Mô hình lỗi và giả định của Raft

Raft được thiết kế để xử lý lỗi kiểu crash hoặc crash-recovery trong một nhóm nút không cố ý gửi thông tin sai. Các nút có thể:

- Dừng đột ngột hoặc khởi động lại.
- Bị chậm do tải, lập lịch hoặc I/O.
- Mất hoặc nhận trễ thông điệp.
- Bị tách thành các nhóm không thể liên lạc qua mạng.
- Khôi phục sau khi lỗi và tiếp tục tham gia cluster.

Raft không phải thuật toán chịu lỗi Byzantine. Nó không bảo vệ trước một nút cố ý nói dối, giả mạo thông điệp hoặc gửi log tùy ý để phá hoại đồng thuận. Mô hình Byzantine cần cơ chế và giả định khác.

### 3.1. Vì sao cần đa số?

Với một cluster có \(N\) nút, Raft dùng quorum là đa số:

\[
Q = \left\lfloor \frac{N}{2} \right\rfloor + 1
\]

Ví dụ:

| Số nút | Đa số cần có | Số lỗi crash có thể chịu được trong điều kiện thông thường |
|---:|---:|---:|
| 1 | 1 | 0 |
| 3 | 2 | 1 |
| 5 | 3 | 2 |
| 7 | 4 | 3 |

Cluster 5 nút cần ít nhất 3 nút để bầu leader và commit mục log. Nếu 2 nút dừng hoạt động, 3 nút còn lại vẫn có thể tiến hành. Nếu chỉ còn 2 nút, chúng không có đa số nên không thể commit mục mới.

### 3.2. Quorum giao nhau

Hai nhóm đa số trong cùng một tập thành viên cố định luôn có ít nhất một nút chung. Ví dụ với 5 nút:

- Quorum A: nút 1, 2, 3.
- Quorum B: nút 3, 4, 5.

Hai quorum giao nhau tại nút 3.

Sự giao nhau giúp thông tin đã được chấp nhận bởi một đa số không thể bị một đa số khác bỏ qua tùy tiện. Kết hợp với quy tắc bỏ phiếu và tính đầy đủ của log, quorum giúp bảo vệ các mục đã commit khi leader thay đổi.

Đây là lý do cluster 5 nút không thể chia thành hai nhóm 3 nút độc lập trong cùng cấu hình thành viên: mỗi nhóm 3 sẽ cần dùng chung ít nhất một nút, và một nút không thể đồng thời hoạt động độc lập trong hai phía của một partition.

### 3.3. Đa số không có nghĩa là mọi lỗi đều được giải quyết

Quorum chịu được một số lỗi crash và partition theo giả định của giao thức. Nó không tự bảo vệ trước:

- Mất toàn bộ site hoặc nhiều miền lỗi cùng lúc vượt ngưỡng.
- Dữ liệu bị hỏng đồng loạt do lỗi phần mềm.
- Quản trị viên xóa dữ liệu trên tất cả bản sao.
- Nút Byzantine hoặc thông tin xác thực bị xâm phạm.
- Mọi nút cùng mất dữ liệu bền vững do lỗi storage hoặc cấu hình.

Vì vậy, consensus không thay thế backup, replication địa lý, kiểm tra tính toàn vẹn hoặc bảo vệ quyền quản trị.

## 4. Ba vai trò của nút trong Raft

Mỗi nút Raft thường ở một trong ba trạng thái:

~~~text
              Election timeout
      +--------------------------------+
      |                                v
  FOLLOWER ----------------------> CANDIDATE
      ^                                |
      |                                | Nhận phiếu đa số
      |                                v
      +----------------------------- LEADER
                 Higher term             |
                                          |
                                  Leader failure /
                                  election timeout
                                          |
                                          v
                                      CANDIDATE
~~~

### 4.1. Follower

Follower nhận heartbeat và các mục log từ leader. Nó có thể trả lời yêu cầu bỏ phiếu và AppendEntries. Trong thiết kế cơ bản, client thường gửi yêu cầu ghi đến leader; follower có thể chuyển tiếp hoặc trả lời thông tin leader tùy cách triển khai.

Follower không tự quyết định commit một lệnh mới bằng cách chỉ nhận lệnh từ client. Nó tuân theo leader đã được bầu hợp lệ.

### 4.2. Candidate

Khi follower không nhận heartbeat trong khoảng thời gian quy định, nó có thể bắt đầu một cuộc bầu cử:

- Tăng term.
- Chuyển sang candidate.
- Bỏ phiếu cho chính mình.
- Gửi RequestVote đến các nút khác.
- Chờ phiếu bầu.

Nếu nhận được đa số phiếu trong term đó, candidate trở thành leader. Nếu nhận heartbeat hợp lệ từ leader có term đủ mới, candidate chuyển lại follower. Nếu không có ai thắng, một election timeout khác có thể kích hoạt cuộc bầu cử mới.

### 4.3. Leader

Leader điều phối việc nhận lệnh ghi, thêm mục vào log của mình và sao chép chúng sang follower. Nó theo dõi mức độ đồng bộ log của các follower và xác định khi nào mục đạt điều kiện commit.

Leader gửi heartbeat định kỳ để follower biết rằng cluster đang có leader. Nếu leader dừng hoặc bị cô lập khỏi đa số, phần còn lại của cluster có thể bầu leader mới.

## 5. Term và bầu leader

**Term** là số thế hệ bầu cử tăng dần. Có thể xem term như một mốc phân biệt các giai đoạn lãnh đạo.

Mỗi nút lưu term lớn nhất mà nó đã biết. Khi nhận thông điệp có term cao hơn, nút phải cập nhật term và chuyển về follower. Nhờ vậy, một leader cũ không thể tiếp tục hành động như leader hợp lệ sau khi biết có term mới hơn.

### 5.1. Election timeout ngẫu nhiên

Nếu mọi follower cùng bắt đầu bầu cử đúng một thời điểm, các phiếu có thể bị chia đều. Raft dùng election timeout được chọn ngẫu nhiên trong một khoảng để giảm khả năng các nút cùng tranh cử.

Ví dụ, follower không nhận heartbeat trong thời gian timeout của nó thì bắt đầu election. Một nút khác có thể có timeout dài hơn và nhận được RequestVote trước khi tự tranh cử.

Timeout cần được chọn phù hợp với độ trễ mạng và tải hệ thống. Nếu timeout quá ngắn, cluster có thể tổ chức bầu cử không cần thiết. Nếu quá dài, thời gian phát hiện leader lỗi và khôi phục lãnh đạo sẽ lâu hơn.

### 5.2. RequestVote và điều kiện bỏ phiếu

Candidate gửi yêu cầu bỏ phiếu chứa term và thông tin log cuối cùng, thường gồm lastLogIndex và lastLogTerm.

Một follower chỉ bỏ phiếu cho candidate nếu:

- Term của yêu cầu không cũ hơn term mà follower biết.
- Follower chưa bỏ phiếu cho candidate khác trong term đó.
- Log của candidate đủ mới theo quy tắc so sánh log của Raft.

Quy tắc log đủ mới rất quan trọng. Một candidate không có các mục đã commit không được phép thắng chỉ nhờ nhận đủ phiếu một cách ngẫu nhiên. Follower so sánh term của mục cuối trước; nếu bằng nhau thì so sánh index.

### 5.3. Không phải cứ có leader là cluster luôn ghi được

Leader cần quorum để commit mục mới. Nếu leader chỉ liên lạc được với một thiểu số, nó không thể hoàn tất commit theo quy tắc đa số. Phần còn lại của cluster có đa số có thể bầu leader mới.

Một leader bị cô lập có thể chưa biết ngay rằng nó đã mất quyền điều phối. Tuy nhiên, nó không thể tạo một mục commit hợp lệ nếu không nhận được xác nhận từ đa số. Khi nhận thông điệp có term mới, nó phải hạ vai trò.

## 6. Sao chép log bằng AppendEntries

Sau khi được bầu, leader nhận lệnh ghi và thêm mục mới vào log cục bộ. Sau đó nó gửi AppendEntries đến follower.

Một yêu cầu AppendEntries về mặt khái niệm chứa:

- Term của leader.
- Thông tin mục log ngay trước phần được gửi (prevLogIndex, prevLogTerm).
- Các mục log cần sao chép.
- leaderCommit, tức commit index mà leader đã biết.

Follower kiểm tra term và tính nhất quán của tiền tố log. Nếu mục ngay trước phần mới không khớp, follower từ chối yêu cầu để leader điều chỉnh vị trí đồng bộ. Khi tiền tố khớp, follower có thể xóa phần log xung đột chưa được bảo vệ bởi quy tắc commit rồi ghi các mục mới.

### 6.1. Log Matching Property

Raft duy trì một tính chất quan trọng gọi là **Log Matching Property**:

Nếu hai log có một mục tại cùng index và cùng term, thì các mục trước đó của hai log cũng phải giống nhau.

Tính chất này được hỗ trợ bởi việc follower chỉ chấp nhận phần log mới khi mục đứng trước khớp cả index và term.

Ví dụ, leader gửi:

~~~text
prevLogIndex = 4
prevLogTerm  = 2
entries      = [ (5, term 3, "AddMember") ]
~~~

Follower chỉ nhận phần mới nếu mục số 4 của nó có term 2. Nếu không khớp, follower báo thất bại để leader lùi về một điểm khớp hơn và thử lại.

### 6.2. Follower có thể đang thiếu hoặc có log thừa

Một follower vừa khởi động lại có thể thiếu các mục mới. Một follower từng thuộc leader cũ có thể chứa một số mục chưa commit mà leader hiện tại không còn dùng.

Leader điều chỉnh vị trí gửi để follower khớp tiền tố log. Mục chưa commit có thể bị thay thế bởi log của leader hợp lệ. Mục đã commit phải được giữ lại theo các bảo đảm an toàn của Raft.

Không phải mọi mục từng được ghi trên một follower đều chắc chắn là quyết định cuối cùng. Điều quan trọng là trạng thái commit và các quy tắc giữ log đã commit.

## 7. Khi nào một mục log được commit?

Một mục log được xem là committed khi leader xác định rằng mục đó đã được sao chép đến một đa số nút theo quy tắc commit của Raft.

Trong một cluster 5 nút, nếu leader và ít nhất hai follower khác đã ghi mục đó, mục có thể đạt quorum 3/5. Leader theo dõi chỉ số log đã được sao chép trên từng follower và cập nhật commit index khi điều kiện được thỏa mãn.

Có một chi tiết quan trọng trong Raft: leader chỉ trực tiếp nâng commit index dựa trên một mục có term bằng term hiện tại khi mục đó đã được sao chép trên đa số. Các mục của term trước sẽ được commit gián tiếp khi một mục thuộc term hiện tại đứng sau chúng được commit. Quy tắc này giúp bảo đảm an toàn khi leader thay đổi.

### 7.1. Ví dụ commit trên cluster 5 nút

~~~text
Cluster: A, B, C, D, E
Leader: A
Quorum: 3

A: [1, 2, 3, 4]
B: [1, 2, 3, 4]
C: [1, 2, 3, 4]
D: [1, 2]
E: [1, 2]

Mục 4 đã có trên A, B, C => 3/5 => đạt đa số
~~~

Nếu mục 4 đáp ứng quy tắc term commit, leader có thể đánh dấu mục đó và các mục trước là committed, rồi thông báo commit index cho follower qua các lần AppendEntries tiếp theo.

### 7.2. Mục được commit khác với mục chỉ được ghi trên đa số trong mọi trường hợp

Không nên giản lược rằng “thấy cùng một mục trên ba máy là luôn commit” mà bỏ qua term và trạng thái log. Quy tắc Raft kết hợp số lượng bản sao với term của mục và lịch sử lãnh đạo. Điều kiện này bảo vệ cluster trước các trường hợp leader cũ và leader mới có log khác nhau.

Ứng dụng cũng không nên trả lời client rằng một lệnh đã được chấp nhận bền vững chỉ vì leader vừa ghi mục vào log cục bộ. Hợp đồng ghi thường chỉ xác nhận thành công sau khi mục đã commit và được áp dụng theo quy trình của hệ thống.

## 8. Áp dụng log lên state machine

Khi mục đã commit, mỗi nút áp dụng các mục theo thứ tự index lên state machine cục bộ.

Ví dụ:

~~~text
Committed log
   |
   v
Apply index 1: CreateAccount(73)
   |
   v
Apply index 2: Deposit(73, 100000)
   |
   v
Apply index 3: Withdraw(73, 50000)
   |
   v
Current account balance: 50000
~~~

Các nút có thể áp dụng ở tốc độ khác nhau. Một nút đang tải cao có thể chậm hơn nhưng vẫn phải áp dụng cùng thứ tự. Sau khi bắt kịp, trạng thái logic của nó sẽ hội tụ với các nút còn lại nếu state machine xác định và bắt đầu từ trạng thái tương thích.

### 8.1. Tính xác định của state machine

Để cùng log tạo ra cùng trạng thái, việc áp dụng lệnh phải có tính xác định. Nếu lệnh phụ thuộc vào thời gian cục bộ, số ngẫu nhiên hoặc trạng thái bên ngoài mà các nút tự đọc khác nhau, chúng có thể tạo ra kết quả khác nhau.

Một thiết kế thường ghi kết quả đã quyết định vào lệnh log, hoặc bảo đảm các giá trị phụ thuộc môi trường được lấy từ một nguồn thống nhất trước khi đưa vào log.

Ví dụ, thay vì mỗi nút tự gọi đồng hồ để đặt created_at, leader có thể đưa timestamp đã chọn vào command. Mọi state machine áp dụng cùng timestamp đó.

### 8.2. Tác dụng phụ bên ngoài state machine

Consensus bảo vệ thứ tự các lệnh trong log; nó không tự bảo đảm một email, khoản thanh toán hoặc lệnh gọi API bên ngoài chỉ xảy ra đúng một lần.

Nếu mỗi nút áp dụng lệnh SendEmail và gửi email trực tiếp, cùng một lệnh có thể tạo nhiều email. Cần tách trạng thái đã commit khỏi việc phát tác dụng phụ, ví dụ dùng transactional outbox, worker duy nhất có cơ chế deduplication hoặc một hệ thống ngoài hỗ trợ idempotency.

Tương tự, khi client timeout sau khi lệnh đã commit, client có thể gửi lại. Ứng dụng cần request ID hoặc idempotency key để nhận diện yêu cầu trùng. Consensus không tự biến mọi API thành exactly-once.

## 9. Safety và liveness

Hai thuộc tính quan trọng khi đánh giá thuật toán đồng thuận là safety và liveness.

### 9.1. Safety: không chấp nhận các quyết định mâu thuẫn

Safety nói rằng hệ thống không được tạo ra kết quả sai theo quy tắc đã định. Với replicated log, các nút không được commit hai lệnh khác nhau tại cùng một index. Một khi mục đã commit, leader sau này phải bảo toàn mục đó và các mục cần thiết trước nó.

Raft dựa vào các quy tắc về term, bỏ phiếu, độ mới của log, replication và commit để duy trì các tính chất như:

- Mỗi term có tối đa một leader hợp lệ.
- Leader chỉ thêm mục vào cuối log của mình.
- Các log khớp ở một index và term thì phần trước cũng khớp.
- Leader mới phải có log đủ mới để bảo toàn các mục đã commit.
- Các state machine không áp dụng hai lệnh khác nhau tại cùng một index đã commit.

### 9.2. Liveness: cuối cùng có thể tiếp tục tiến triển

Liveness nói rằng hệ thống có thể hoàn tất công việc trong những điều kiện phù hợp. Raft cần một đa số có thể liên lạc, thông điệp cuối cùng được truyền, thời gian xử lý đủ ổn định và các timeout cho phép bầu được leader.

Nếu mạng bị partition khiến không bên nào có đa số, cluster có thể giữ an toàn nhưng không commit được lệnh mới. Đây là lựa chọn có chủ đích: không tạo ra hai lịch sử đã commit mâu thuẫn chỉ để mọi phía tiếp tục ghi.

### 9.3. Ví dụ partition 3–2

Cluster có 5 nút bị chia thành hai nhóm:

~~~text
Partition A:  A --- B --- C       Partition B: D --- E
              3 nút               2 nút

Quorum cần: 3
A có thể bầu leader và commit nếu các nút A, B, C liên lạc được.
Bên D, E không có quorum nên không thể commit lệnh mới.
~~~

Nếu leader cũ nằm ở nhóm 2 nút, nó mất khả năng commit. Nhóm 3 nút có thể bầu leader mới. Khi kết nối phục hồi, các nút ở nhóm thiểu số đồng bộ lại theo leader có term mới.

Cluster không bảo đảm mọi client ở mọi partition đều có thể ghi. Client kết nối vào phía thiểu số có thể nhận lỗi, timeout hoặc được chuyển hướng tùy triển khai.

### 9.4. Safety không đồng nghĩa với không mất dữ liệu trong mọi thảm họa

Raft bảo vệ các mục đã commit theo mô hình lỗi và giả định lưu trữ bền vững của giao thức. Nếu nhiều nút cùng mất ổ đĩa, có lỗi firmware làm hỏng dữ liệu trên nhiều bản sao hoặc toàn bộ site bị phá hủy, quorum không thể tự khôi phục dữ liệu đã mất.

Cần backup, lưu trữ ở miền lỗi khác, kiểm tra tính toàn vẹn và kế hoạch disaster recovery. Replicated log tăng khả năng chịu một số lỗi; backup cung cấp khả năng quay về một điểm dữ liệu trước sự cố diện rộng hoặc lỗi logic.

## 10. Snapshot và rút gọn log

Log có thể tăng liên tục. Nếu giữ mọi mục từ khi cluster được tạo, dung lượng lưu trữ và thời gian khởi động lại sẽ tăng. Raft hỗ trợ **snapshot** để lưu trạng thái state machine tại một index đã áp dụng, rồi rút gọn các mục log cũ hơn.

Một snapshot cần mang thông tin đủ để follower hiểu trạng thái được chụp tương ứng với index và term nào. Khi follower quá chậm và leader không còn giữ các mục cũ cần thiết, leader có thể gửi snapshot để follower bắt kịp.

Quy trình khái quát:

1. Một nút đã áp dụng log đến index K.
2. Nó tạo snapshot của state machine tại index K.
3. Snapshot ghi nhận index và term tương ứng.
4. Các mục log trước hoặc bằng K có thể được compact theo quy tắc lưu trữ.
5. Follower bị tụt xa có thể nhận snapshot rồi tiếp tục nhận các mục log mới hơn.

Snapshot không thay thế backup dài hạn. Snapshot Raft chủ yếu phục vụ compact log và đồng bộ trạng thái trong cluster. Một lỗi logic đã được commit có thể đã xuất hiện trong snapshot; vì vậy vẫn cần backup độc lập và chính sách lưu giữ phiên bản.

## 11. Thay đổi thành viên cluster

Cluster Raft cần biết chính xác tập nút nào có quyền bỏ phiếu để tính quorum. Nếu thay đổi thành viên một cách tùy tiện, có thể tạo ra hai nhóm đa số không giao nhau và phá vỡ an toàn.

Một phương pháp trong Raft là **joint consensus**: chuyển qua một cấu hình trung gian có cả thành viên cũ và mới. Trong giai đoạn chuyển tiếp, quyết định cần đáp ứng điều kiện quorum của cả hai cấu hình theo quy tắc joint consensus. Sau khi cấu hình mới được commit, cluster chuyển sang dùng cấu hình mới.

Ở mức khái niệm, việc này giúp bảo đảm các quorum trong quá trình thay đổi vẫn giao nhau. Đây là lý do thêm hoặc xóa node trong cluster consensus phải dùng quy trình có kiểm soát, không chỉ sửa danh sách máy trên từng nút.

Thay đổi thành viên cũng cần tính đến:

- Nút mới đã bắt kịp log trước khi có quyền bỏ phiếu hay chưa.
- Nút cũ còn tham gia quorum trong giai đoạn nào.
- Cluster còn đủ đa số nếu một nút gặp lỗi trong lúc chuyển đổi hay không.
- Định danh nút, khóa, chứng thư và địa chỉ mạng có nhất quán không.

## 12. Raft và Paxos ở mức khái niệm

Raft và Paxos đều giải quyết bài toán đồng thuận trong môi trường có lỗi crash và truyền thông không hoàn hảo, nhưng cách trình bày và tổ chức quy trình khác nhau.

| Khía cạnh | Raft | Paxos |
|---|---|---|
| Mục tiêu | Thống nhất thứ tự các mục log trong replicated state machine | Thống nhất một giá trị; Multi-Paxos mở rộng thành chuỗi quyết định |
| Cách tổ chức phổ biến | Leader điều phối replication log | Proposer, acceptor và learner; Multi-Paxos thường tối ưu bằng leader ổn định |
| Vai trò term/epoch | Term gắn với các giai đoạn bầu leader và mục log | Ballot number phân biệt các đề xuất và thứ tự ưu tiên |
| Tính dễ tiếp cận | Thiết kế được trình bày thành các thành phần leader election, log replication, safety | Các pha prepare/promise và accept/accepted có thể khó theo dõi hơn |
| Quản lý log | Log matching và commit index là trọng tâm | Multi-Paxos kết hợp các quyết định Paxos theo vị trí log |
| Bảo đảm nền tảng | Safety khi có lỗi crash theo giả định | Safety khi có lỗi crash theo giả định |

### 12.1. Paxos một giá trị

Trong Paxos cơ bản, các vai trò thường được mô tả:

- **Proposer:** đề xuất một giá trị.
- **Acceptor:** tham gia chấp nhận đề xuất.
- **Learner:** tìm hiểu giá trị đã được chấp nhận theo quy tắc.

Proposer dùng số thứ tự đề xuất để xin quyền tiếp tục. Acceptor trả lời lời hứa không chấp nhận đề xuất cũ hơn, rồi có thể chấp nhận giá trị theo các quy tắc của giao thức. Khi đủ một quorum acceptor chấp nhận cùng đề xuất, giá trị được xem là đã chọn.

Paxos bảo đảm an toàn nhờ quy tắc quorum giao nhau và cách proposer kế thừa giá trị đã được chấp nhận trước đó. Đây là mô tả khái niệm; các biến thể và tối ưu triển khai có chi tiết khác nhau.

### 12.2. Multi-Paxos và nhật ký

Để xây dựng một replicated log, hệ thống cần thống nhất nhiều giá trị theo thứ tự index. Chạy một phiên Paxos riêng cho mỗi index là một cách nhìn cơ bản, nhưng Multi-Paxos thường duy trì một leader/proposer ổn định để giảm chi phí lặp lại pha chuẩn bị.

Raft được thiết kế để đưa việc bầu leader và sao chép log vào một cấu trúc thống nhất, dễ mô tả và triển khai hơn cho mục tiêu replicated log. Cả hai đều cần quorum và vẫn phải xử lý mất leader, partition, lưu trữ bền vững và phục hồi follower.

## 13. Đọc và ghi trong một replicated state machine

Ghi lệnh thường đi qua leader và replicated log. Đọc dữ liệu có thể phức tạp hơn nếu yêu cầu **linearizability** — mỗi thao tác đọc/ghi phải có thể xem như xảy ra tại một thời điểm duy nhất giữa lúc gọi và lúc trả lời, phù hợp với một thứ tự thời gian thực hợp lệ.

Nếu một follower đọc state machine cục bộ ngay khi nó đang tụt hậu, nó có thể trả dữ liệu cũ. Nếu leader đọc ngay từ state machine của mình mà không kiểm tra vai trò và trạng thái quorum, một leader đã bị cô lập có thể trả lời từ lịch sử cũ.

Một triển khai cần cơ chế đọc an toàn, chẳng hạn:

- Đưa thao tác đọc vào log như một lệnh cần commit.
- Dùng ReadIndex hoặc một quy trình xác nhận quorum phù hợp.
- Dùng lease read chỉ khi các giả định về thời gian và đồng hồ của triển khai được bảo đảm.

Vì vậy, “dùng Raft” không tự động có nghĩa mọi lần đọc từ mọi replica đều tuyến tính. Cần xem hợp đồng đọc cụ thể của hệ thống.

## 14. Quan sát và vận hành cluster

Consensus là một giao thức phân tán nên khó vận hành nếu chỉ theo dõi trạng thái tiến trình. Cần quan sát cả trạng thái cluster và độ trễ đồng bộ.

Các chỉ số hữu ích gồm:

- Leader hiện tại và term hiện tại.
- Số lần bầu leader trong một khoảng thời gian.
- Thời gian bầu leader và thời gian không có leader.
- Commit index và last applied của từng nút.
- Độ trễ replication hoặc khoảng cách log giữa follower và leader.
- Tỷ lệ AppendEntries thất bại và số lần follower phải đồng bộ lại.
- Độ trễ ghi từ khi client gửi đến khi mục được commit.
- Trạng thái ổ đĩa, độ trễ fsync và lỗi lưu trữ.
- Số nút có thể liên lạc và trạng thái quorum.
- Tình trạng snapshot, compact log và thời gian follower bắt kịp.

Một follower có lastApplied thấp hơn commitIndex có thể đang chậm áp dụng, trong khi follower có log chưa khớp có thể cần đồng bộ lại. Cần phân biệt độ trễ mạng, độ trễ ghi bền vững và độ trễ state machine.

### 14.1. Các dấu hiệu bất thường

- Leader thay đổi liên tục có thể cho thấy timeout quá nhạy, mạng không ổn định hoặc tải CPU/I/O cao.
- Commit latency tăng có thể do follower chậm, quorum khó đạt hoặc storage flush chậm.
- Một follower tụt log lâu có thể làm cluster dễ mất quorum hơn khi có thêm lỗi.
- Snapshot kéo dài hoặc thất bại có thể khiến log không được compact và follower khó bắt kịp.
- Nhiều lần từ chối AppendEntries có thể phản ánh log divergence hoặc lỗi đồng bộ.

Không nên tự động tăng timeout hoặc xóa log để xử lý các triệu chứng này mà chưa xác định nguyên nhân. Can thiệp sai vào dữ liệu log có thể phá vỡ bảo đảm an toàn.

## 15. Các giới hạn và hiểu lầm thường gặp

### 15.1. “Có leader nghĩa là mọi ghi đều thành công”

Leader vẫn cần quorum để commit. Nếu mất kết nối với đa số, leader không thể bảo đảm lệnh mới đã được chấp nhận.

### 15.2. “Mọi follower đều phải hoạt động thì cluster mới ghi được”

Cluster chỉ cần đa số. Một số follower có thể dừng hoặc chậm mà cluster vẫn tiến triển, miễn là quorum còn liên lạc và các giả định khác được thỏa mãn.

### 15.3. “Mục có trên một follower là đã commit”

Mục trên một follower có thể chưa đạt quorum. Cần theo dõi commit index và quy tắc term của Raft.

### 15.4. “Consensus bảo đảm tác dụng phụ chỉ xảy ra một lần”

Consensus thống nhất thứ tự lệnh. Việc gửi email, gọi cổng thanh toán hoặc xử lý lại request vẫn cần idempotency, deduplication và reconciliation.

### 15.5. “Đa số bảo vệ trước mọi kiểu lỗi”

Raft xử lý lỗi crash theo giả định, không xử lý nút Byzantine hoặc mất dữ liệu diện rộng vượt mô hình. Cần backup, bảo vệ storage và phân tách miền lỗi.

### 15.6. “Mọi replica có thể phục vụ đọc mới nhất”

Follower có thể chậm hơn leader. Đọc tuyến tính cần một cơ chế xác nhận trạng thái phù hợp, không chỉ đọc tùy ý từ replica.

### 15.7. “Thêm node luôn làm hệ thống nhanh hơn”

Mỗi lệnh cần được sao chép và đạt quorum. Thêm node có thể tăng khả năng chịu lỗi, nhưng cũng tăng lưu lượng replication, quản lý và độ phức tạp. Throughput và latency phụ thuộc kiến trúc, mạng, storage và cách batching.

## 16. Tự kiểm tra kiến thức

1. Vì sao các replica cần thống nhất thứ tự lệnh trước khi áp dụng lên state machine?
2. Trong Raft, follower chuyển thành candidate khi nào?
3. Term giúp cluster nhận diện tình huống nào?
4. Vì sao RequestVote phải kiểm tra độ mới của log ứng viên?
5. AppendEntries dùng thông tin mục log trước đó để kiểm tra điều gì?
6. Cluster 5 nút cần bao nhiêu nút để đạt quorum? Có thể chịu bao nhiêu lỗi crash theo mô hình cơ bản?
7. Một mục log đã được append trên hai nút trong cluster 5 nút. Nó đã commit chưa?
8. Vì sao leader chỉ trực tiếp commit dựa trên mục thuộc term hiện tại theo quy tắc của Raft?
9. Điều gì xảy ra với khả năng ghi khi cluster bị chia thành partition 3–2?
10. Vì sao snapshot Raft không thay thế backup độc lập?
11. Consensus có tự bảo đảm email hoặc thanh toán chỉ xảy ra một lần không?
12. Vì sao đọc trực tiếp từ follower có thể trả dữ liệu cũ?
13. Raft và Paxos có mục tiêu nền tảng chung nào?
14. Raft xử lý được lỗi crash nhưng không xử lý loại lỗi nào?

**Gợi ý trả lời:**

1. Vì các thao tác không giao hoán có thể tạo trạng thái khác nhau nếu áp dụng theo thứ tự khác nhau.
2. Khi follower không nhận heartbeat trong thời gian election timeout và quyết định bắt đầu bầu cử.
3. Term phân biệt các giai đoạn bầu leader và giúp nút nhận biết thông điệp hoặc leader cũ.
4. Để candidate thiếu mục đã commit không thể thắng bầu cử và làm mất lịch sử đã chấp nhận.
5. Kiểm tra tiền tố log có khớp về index và term trước khi nhận phần mới.
6. Cần 3/5 nút; có thể chịu 2 lỗi crash nếu các nút còn lại liên lạc được và storage hoạt động đúng.
7. Chưa. Hai bản sao chưa đạt đa số 3/5.
8. Quy tắc này ngăn leader mới suy luận sai về trạng thái commit của các mục term cũ.
9. Phía 3 nút có thể bầu leader và commit; phía 2 nút không có quorum nên không thể commit lệnh mới.
10. Snapshot phục vụ compact log và đồng bộ replica; lỗi logic đã commit có thể nằm trong snapshot và snapshot có thể cùng miền lỗi với cluster.
11. Không. Tác dụng phụ ngoài state machine cần idempotency, deduplication hoặc outbox/reconciliation.
12. Follower có thể chưa nhận hoặc chưa áp dụng các mục commit mới nhất.
13. Cả hai giúp nhiều nút thống nhất quyết định trong môi trường có lỗi crash và thông điệp không hoàn hảo.
14. Raft không chịu lỗi Byzantine, tức nút cố ý gửi thông tin sai hoặc hành xử tùy ý.

## 17. Kết luận

Raft minh họa cách một nhóm nút thống nhất một nhật ký lệnh có thứ tự: leader được bầu theo term, nhận lệnh, sao chép log sang follower và commit khi đạt đa số theo quy tắc an toàn. Các nút áp dụng mục đã commit theo cùng thứ tự để duy trì trạng thái logic nhất quán.

Quorum giúp cluster tiếp tục hoạt động khi một số nút crash, nhưng một phía không có đa số phải dừng commit để bảo vệ safety. Consensus cũng chỉ giải quyết phần thống nhất thứ tự quyết định; ứng dụng vẫn cần xử lý tác dụng phụ, request trùng, đọc tuyến tính, backup và các lỗi ngoài mô hình.


