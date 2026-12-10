# Leader election, health check và ngăn split-brain

Trong một hệ thống có nhiều replica, một node hoặc process có thể được chọn làm leader để điều phối ghi dữ liệu, cấp phát công việc hoặc quản lý một nhóm tài nguyên. Khi leader gặp sự cố, các node còn lại cần xác định liệu leader thực sự đã mất khả năng hoạt động hay chỉ đang chậm hoặc bị cô lập mạng. Nếu hai node cùng tin rằng mình là leader, hệ thống có thể tạo ra hai luồng ghi độc lập, cập nhật dữ liệu xung đột hoặc phát hành cùng một công việc nhiều lần. Tình huống này được gọi là **split-brain**.

Leader election, health check và cơ chế ngăn split-brain phải được thiết kế như một phần thống nhất của failover. Health check cung cấp tín hiệu về trạng thái node; leader election chọn một node có quyền điều phối; quorum, term/epoch, lease và fencing bảo vệ quyền sở hữu khi mạng phân vùng hoặc node cũ quay lại. Kiểm thử độ tin cậy cần xác minh toàn bộ chuỗi này, bao gồm dữ liệu, quyền ghi và hành vi sau phục hồi.

Bài học này thuộc chương **Chuyển đổi dự phòng** của module **kiểm thử độ tin cậy**. Mục tiêu là hiểu cách bầu leader, đánh giá health check, nhận diện split-brain, thiết kế cơ chế bảo vệ và xây dựng thí nghiệm xác minh failover an toàn theo SLI/SLO, tính nhất quán dữ liệu và RTO/RPO.

## 1. Leader và follower trong hệ thống phân tán

Trong mô hình leader-based, một nhóm node cùng quản lý một dịch vụ hoặc một tập dữ liệu. Tại một thời điểm, một node được bầu làm leader; các node còn lại giữ vai trò follower hoặc candidate tùy trạng thái của thuật toán.

Leader có thể chịu trách nhiệm:

- Nhận và sắp xếp yêu cầu ghi.
- Phân phối công việc cho worker.
- Quản lý metadata hoặc cấu hình của cụm.
- Điều phối replication hoặc commit.
- Cấp quyền sở hữu tạm thời đối với một tài nguyên.
- Phát lệnh thay đổi trạng thái đến follower.

Follower thường nhận heartbeat, theo dõi term/epoch và sao chép trạng thái từ leader. Khi follower phát hiện leader không còn đáp ứng trong khoảng thời gian quy định, nó có thể chuyển sang candidate và tham gia bầu cử.

Không phải mọi hệ thống đều dùng một leader duy nhất. Một hệ thống có thể có nhiều partition, mỗi partition có leader riêng; một số hệ thống dùng active-active hoặc multi-writer với cơ chế giải quyết xung đột khác. Bài học này tập trung vào nhóm tài nguyên có một quyền điều phối hoặc quyền ghi chính tại một thời điểm.

### 1.1. Vì sao cần leader?

Một leader duy nhất trong một phạm vi có thể giúp:
- Tuần tự hóa thao tác ghi để tránh hai node cùng quyết định thứ tự.
- Chọn một nơi điều phối công việc hoặc cấp lease.
- Đơn giản hóa việc quản lý metadata và thay đổi trạng thái.
- Hỗ trợ failover khi node đang giữ vai trò leader gặp sự cố.

Đổi lại, leader có thể trở thành điểm cần bảo vệ đặc biệt. Hệ thống phải có cách phát hiện leader không còn hoạt động, bầu leader mới và ngăn leader cũ tiếp tục ghi sau khi quyền sở hữu đã chuyển.

### 1.2. Leader election không đồng nghĩa với failover hoàn tất

Một cuộc bầu cử thành công chỉ xác định node nào được quyền lãnh đạo theo thuật toán. Dịch vụ chỉ thực sự failover thành công khi:

- Node mới có đủ trạng thái và dữ liệu cần thiết.
- Quyền ghi cũ đã bị vô hiệu hóa hoặc bị fencing.
- Routing và client biết endpoint hoặc leader mới.
- Các follower hội tụ theo giao thức replication.
- Hành trình nghiệp vụ có thể tiếp tục.
- Không có ghi xung đột hoặc side effect trùng.
- SLI phục hồi và duy trì ổn định.

Do đó, cần đo riêng thời gian phát hiện, thời gian bầu leader, thời gian chuyển quyền ghi và thời gian hành trình người dùng phục hồi.

## 2. Leader election hoạt động như thế nào?

Một thuật toán leader election xác định node có quyền điều phối trong một nhóm. Các thuật toán thực tế có thể khác nhau, nhưng thường sử dụng heartbeat, timeout, quorum và term/epoch hoặc một cơ chế tương đương.

Một chu trình đơn giản:

1. Leader hiện tại gửi heartbeat hoặc thông điệp duy trì quyền lãnh đạo.
2. Follower theo dõi thời điểm nhận heartbeat và trạng thái của leader.
3. Nếu follower không nhận heartbeat trong election timeout, nó nghi ngờ leader không còn hoạt động.
4. Một hoặc nhiều follower chuyển sang candidate và yêu cầu phiếu bầu.
5. Các node bỏ phiếu theo quy tắc của thuật toán, thường kiểm tra term và trạng thái log.
6. Candidate nhận đủ phiếu theo quorum thì trở thành leader.
7. Leader mới phát heartbeat với term/epoch mới và bắt đầu điều phối theo quyền mới.
8. Node cũ khi quay lại phải nhận biết term mới và từ bỏ quyền lãnh đạo cũ.

Đây là mô tả khái quát. Không nên tự triển khai thuật toán bầu cử bằng heartbeat và timeout đơn giản nếu hệ thống cần bảo đảm nhất quán mạnh. Các giao thức consensus như Raft hoặc Paxos bổ sung quy tắc về term, log, quorum và commit để bảo vệ trạng thái phân tán.

### 2.1. Heartbeat và election timeout

Heartbeat là thông điệp định kỳ để follower biết leader vẫn có thể liên lạc. Election timeout là khoảng thời gian follower chờ trước khi bắt đầu bầu cử khi không nhận được heartbeat hợp lệ.

Nếu timeout quá ngắn:
- Mạng có jitter hoặc packet loss có thể gây bầu cử không cần thiết.
- Leader đang bận hoặc bị GC pause có thể bị xem là mất.
- Bầu cử lặp lại làm giảm availability và tăng tải.

Nếu timeout quá dài:
- Hệ thống mất nhiều thời gian mới phát hiện leader không còn hoạt động.
- Failover kéo dài và có thể vi phạm RTO.
- Client tiếp tục gửi request đến node đã mất khả năng phục vụ.

Nhiều thuật toán dùng election timeout có độ ngẫu nhiên để giảm khả năng nhiều candidate cùng bắt đầu bầu cử một lúc. Giá trị timeout phải dựa trên latency mạng, thời gian xử lý, đặc tính workload và yêu cầu failover; không nên sao chép một giá trị mặc định mà không đo.

### 2.2. Term, epoch và generation

Term hoặc epoch là số thứ tự tăng dần đại diện cho một giai đoạn quyền lãnh đạo. Khi một leader mới được bầu, term mới giúp các node phân biệt quyết định hiện tại với quyết định cũ.

Ví dụ:
- Leader A hoạt động ở term 7.
- Mạng phân vùng khiến một nhóm node bắt đầu bầu cử.
- Nhóm có quorum bầu leader B ở term 8.
- A quay lại và gửi thông điệp ở term 7.
- Các node đã biết term 8 từ chối thông điệp cũ và yêu cầu A cập nhật trạng thái.

Term/epoch giúp nhận diện thông tin cũ, nhưng chỉ có tác dụng khi mọi thành phần có quyền quyết định hoặc ghi dữ liệu thực sự kiểm tra nó. Nếu database hoặc storage vẫn chấp nhận lệnh ghi từ leader cũ mà không kiểm tra quyền hiện hành, split-brain vẫn có thể xảy ra.

## 3. Quorum và quyền ra quyết định

Quorum là số phiếu hoặc số thành viên tối thiểu cần thiết để một quyết định được chấp nhận. Với nhóm có N thành viên và yêu cầu đa số đơn giản, quorum thường là:

\[
Q = \left\lfloor \frac{N}{2} \right\rfloor + 1
\]

Một nhóm có quorum đa số có thể chịu mất liên lạc với một phần thành viên mà vẫn giữ được một nhóm duy nhất có quyền quyết định, miễn là topology và thuật toán được thiết kế đúng.

| Số thành viên | Quorum đa số | Số thành viên có thể mất mà vẫn còn quorum |
|---:|---:|---:|
| 1 | 1 | 0 |
| 2 | 2 | 0 |
| 3 | 2 | 1 |
| 4 | 3 | 1 |
| 5 | 3 | 2 |
| 7 | 4 | 3 |

Bảng giả định quorum là đa số trên cùng một nhóm thành viên cố định. Các hệ thống thực tế có thể dùng joint consensus, weighted voting hoặc membership configuration khác.

### 3.1. Vì sao nhóm hai node thường khó chịu lỗi?

Với hai node và quorum đa số là hai, nếu một node mất liên lạc thì node còn lại không có đủ phiếu để quyết định an toàn. Nếu cho node còn lại tự nhận leader, hai phía của một network partition có thể cùng tin rằng mình có quyền.

Một witness hoặc third voter có thể giúp phân định nhóm có quorum, nhưng phải hiểu witness tham gia vào quyết định như thế nào và liệu nó có nằm trong failure domain độc lập hay không.

### 3.2. Quorum giảm availability ở phía thiểu số để bảo vệ tính nhất quán

Khi mạng bị chia thành hai phía, phía có quorum có thể tiếp tục bầu leader hoặc commit theo giao thức. Phía không có quorum phải từ chối các thao tác cần quyền quyết định, hoặc chuyển sang chế độ chỉ đọc nếu thiết kế cho phép.

Đây là trade-off quan trọng: hệ thống có thể từ chối một số thao tác ở phía thiểu số để tránh hai nhóm cùng ghi. Kiểm thử cần xác minh hành vi này có rõ ràng với client, có giới hạn thời gian và có thể phục hồi sau khi mạng nối lại hay không.

Không nên coi việc một phía vẫn trả lời request là bằng chứng availability tốt nếu phía đó chấp nhận ghi trái với quy tắc nhất quán.

## 4. Health check: node còn sống có đồng nghĩa đủ khỏe để làm leader?

Health check cung cấp tín hiệu về trạng thái của process, node hoặc dịch vụ. Tuy nhiên, một health check đơn lẻ không thể chứng minh một node đủ điều kiện giữ vai trò leader.

Cần phân biệt các loại kiểm tra:

- **Liveness:** process còn chạy và không bị treo theo tiêu chí cục bộ hay không.
- **Readiness:** instance có thể nhận request hoặc công việc mới hay không.
- **Dependency health:** các dependency cần thiết có thể truy cập và đáp ứng không.
- **Replication health:** node có đủ trạng thái/log để tham gia hoặc phục vụ theo giao thức không.
- **Leadership health:** node có quyền lãnh đạo hợp lệ theo term, lease hoặc quorum hiện hành không.
- **Business health:** hành trình nghiệp vụ quan trọng có thực sự hoạt động đúng không.

Một process có thể liveness healthy nhưng database connection pool đã cạn. Một follower có thể trả lời health endpoint nhưng đang tụt replication quá xa để được promote an toàn. Một leader có thể phục vụ request đọc nhưng mất quorum nên không còn quyền commit ghi.

### 4.1. Health check quá đơn giản gây failover sai

Nếu health check chỉ kiểm tra TCP port hoặc process tồn tại, nó có thể báo healthy dù:
- Thread pool bị treo.
- Request không thể hoàn tất.
- Dependency thiết yếu timeout.
- Replication lag vượt ngưỡng.
- Leader đã mất quorum.
- Storage không thể commit.
- Dữ liệu hoặc trạng thái nội bộ bị lỗi.

Ngược lại, nếu health check yêu cầu mọi dependency phụ phải hoạt động, một dịch vụ có thể bị đánh dấu unhealthy khi một chức năng không thiết yếu bị lỗi. Điều đó có thể tạo restart hoặc failover hàng loạt.

Thiết kế health check cần phản ánh mục đích sử dụng. Liveness nên kiểm tra khả năng tiến triển cục bộ; readiness phản ánh khả năng nhận traffic; điều kiện promote leader cần thêm tiêu chí về quorum, term, log freshness và trạng thái dữ liệu.

### 4.2. Health check không phải failure detector hoàn hảo

Trong hệ thống phân tán, timeout không cho biết chắc node đã chết. Node có thể:
- Bị chậm do CPU starvation hoặc garbage collection.
- Bị cô lập mạng nhưng vẫn chạy.
- Không nhận được heartbeat do packet loss.
- Bị quá tải và xử lý heartbeat trễ.
- Hoạt động bình thường nhưng phản hồi bị trễ trên đường truyền.

Do đó, health check thường là một failure detector có mức nghi ngờ, không phải bằng chứng tuyệt đối rằng node đã dừng. Thuật toán election phải xử lý sự không chắc chắn này bằng quorum và cơ chế bảo vệ quyền ghi.

## 5. Split-brain là gì và vì sao nguy hiểm?

Split-brain xảy ra khi hai node hoặc hai nhóm node cùng tin rằng mình có quyền lãnh đạo đối với cùng một phạm vi tài nguyên. Tình trạng này có thể phát sinh khi mạng phân vùng, heartbeat bị mất, timeout không phù hợp hoặc cơ chế fencing không đầy đủ.

Ví dụ:
- Cụm có leader A và follower B.
- Network partition khiến A không liên lạc được với B.
- B hoặc một nhóm khác tự bầu leader mới.
- A vẫn hoạt động và tiếp tục nhận ghi từ client còn kết nối được với A.
- B cũng nhận ghi từ client khác.
- Khi mạng nối lại, hai nhánh có trạng thái khác nhau và không có một thứ tự ghi hợp lệ duy nhất.

Hậu quả có thể gồm:
- Mất cập nhật khi một nhánh bị ghi đè.
- Hai lần xử lý cùng một công việc.
- Số dư hoặc trạng thái tồn kho không nhất quán.
- Hai primary database nhận ghi độc lập.
- File hoặc object bị sửa theo hai phiên bản khác nhau.
- Client đọc dữ liệu khác nhau tùy node.
- Khôi phục khó khăn vì không thể tự động hợp nhất mọi xung đột.

Split-brain không chỉ là hai process cùng log “I am leader”. Vấn đề cốt lõi là hai node cùng thực thi quyền độc quyền hoặc cùng chấp nhận thao tác ghi cho một tài nguyên.

## 6. Cơ chế ngăn split-brain

Một thiết kế an toàn thường kết hợp nhiều lớp. Không nên phụ thuộc vào một health check hoặc một cờ leader trong bộ nhớ.

### 6.1. Quorum và consensus

Quorum bảo đảm chỉ một nhóm có đủ quyền ra quyết định theo cấu hình. Consensus protocol duy trì thứ tự log và quy tắc commit để các node không tự ý chấp nhận trạng thái xung đột.

Trong nhóm đa số, hai quorum hợp lệ thường có giao nhau. Sự giao nhau giúp thành viên không thể bỏ phiếu cho hai lịch sử xung đột trong cùng một term theo quy tắc giao thức. Tuy nhiên, bảo đảm này phụ thuộc vào triển khai đúng, membership change an toàn và việc các node tuân thủ protocol.

Khi mất quorum, hệ thống cần từ chối thao tác cần quyền lãnh đạo hoặc commit. Nếu phía thiểu số vẫn cho phép ghi vào cùng tài nguyên, quorum ở lớp election không bảo vệ được dữ liệu.

### 6.2. Term/epoch validation

Mỗi quyết định ghi hoặc thao tác điều phối cần gắn với term/epoch hiện hành. Thành phần nhận lệnh kiểm tra term và từ chối lệnh cũ.

Ví dụ, storage nhận lệnh ghi kèm term 12. Sau khi đã chấp nhận term 13, storage từ chối mọi lệnh có term 12. Điều này ngăn leader cũ tiếp tục sử dụng quyền đã hết hiệu lực.

Term cần được lưu và cập nhật theo cách bền vững phù hợp với giao thức. Nếu chỉ lưu trong RAM, restart có thể khiến node quên term cao nhất từng thấy.

### 6.3. Fencing token

Fencing token là một giá trị tăng đơn điệu được cấp khi quyền sở hữu được chuyển. Tài nguyên được bảo vệ chỉ chấp nhận thao tác từ token mới nhất.

Ví dụ:
- Leader A nhận token 41.
- Lease của A hết hạn hoặc quyền được thu hồi.
- Leader B được cấp token 42.
- Storage đã ghi nhận token 42.
- Nếu A tiếp tục gửi ghi với token 41, storage từ chối.

Fencing đặc biệt quan trọng khi leader cũ bị pause, mất mạng hoặc bị treo rồi bất ngờ hoạt động trở lại. Lease có thể hết hạn theo thời gian, nhưng node cũ không nhất thiết biết mình đã mất quyền. Fencing tại tài nguyên đích mới ngăn được thao tác stale writer.

Token cần được kiểm tra ở nơi side effect thực sự xảy ra. Nếu chỉ kiểm tra token tại API gateway nhưng worker hoặc database có đường ghi khác, đường ghi đó vẫn có thể bỏ qua fencing.

### 6.4. Lease có thời hạn

Lease là quyền sở hữu có thời hạn. Leader được xem là có quyền khi lease còn hiệu lực và đáp ứng quy tắc gia hạn. Nếu không gia hạn được, nó phải ngừng thao tác yêu cầu quyền lãnh đạo.

Lease giúp tự động thu hồi quyền khi node mất liên lạc, nhưng cần xử lý:
- Clock drift và sai số đồng hồ.
- Pause dài do scheduler hoặc garbage collection.
- Network delay khi gia hạn.
- Lease hết hạn nhưng node cũ chưa biết.
- Việc kiểm tra lease ở nơi thực thi ghi.
- Cách cấp lease mới không tạo khoảng thời gian hai chủ thể cùng được chấp nhận.

Không nên dựa hoàn toàn vào wall-clock của từng node để quyết định quyền ghi độc quyền. Cần một nguồn cấp quyền có tính nhất quán và fencing token hoặc cơ chế tương đương ở tài nguyên được bảo vệ.

### 6.5. Quyền ghi tập trung và storage-side validation

Một hệ thống có thể yêu cầu mọi ghi đi qua một thành phần có khả năng xác minh leader/term. Database, storage hoặc broker cần từ chối thao tác từ leader cũ. Nếu ứng dụng cho phép bypass đường kiểm tra, split-brain vẫn có thể tạo side effect.

Cần kiểm tra mọi đường ghi:
- API trực tiếp.
- Background worker.
- Batch job.
- Admin tool.
- Replication hoặc repair process.
- Callback từ dependency.
- Đường retry sau timeout.

Cơ chế bảo vệ phải bao phủ tất cả nơi có thể thay đổi trạng thái.

## 7. Quy trình failover an toàn

Một quy trình failover có thể bao gồm:

1. **Detect:** phát hiện heartbeat timeout, health degradation hoặc mất quorum.
2. **Quiesce/fence old leader:** ngăn leader cũ tiếp tục ghi hoặc thực thi quyền độc quyền.
3. **Elect:** bầu leader mới theo quorum và protocol.
4. **Validate state:** xác minh log, replication position, dữ liệu và dependency cần thiết.
5. **Grant new authority:** cấp term/epoch, lease hoặc fencing token mới.
6. **Route:** cập nhật client, load balancer hoặc service discovery.
7. **Resume work:** cho phép ghi hoặc xử lý công việc khi quyền và trạng thái đã hợp lệ.
8. **Observe:** xác minh SLI/SLO, error rate, latency, replication và business invariant.
9. **Reconcile:** xử lý request, message hoặc transaction có trạng thái chưa rõ.
10. **Failback when safe:** nếu cần quay lại node cũ, thực hiện đồng bộ và chuyển quyền theo quy trình có kiểm soát.

Thứ tự cụ thể phụ thuộc protocol. Có hệ thống bầu leader trước rồi fencing thông qua term; hệ thống khác cần thu hồi quyền cũ trước khi cấp quyền mới. Điều bắt buộc là không có khoảng thời gian mà hai node cùng được tài nguyên đích chấp nhận là writer hợp lệ.

### 7.1. Failover và failback

Failover là chuyển quyền phục vụ từ node hoặc site lỗi sang node hoặc site dự phòng. Failback là đưa hệ thống trở về cấu hình hoặc node ban đầu sau khi sự cố đã được xử lý.

Failback cũng có rủi ro:
- Node cũ có dữ liệu cũ hoặc term thấp.
- Replication chưa hội tụ.
- Routing còn cache endpoint cũ.
- Hai phía cùng nghĩ mình có quyền ghi.
- Việc chuyển traffic tạo thêm một đợt tải.
- Lease hoặc fencing token không được cập nhật đồng bộ.

Không nên tự động failback chỉ vì node cũ báo healthy. Cần xác minh node đã đồng bộ trạng thái, nhận term/token hiện hành và không thể ghi bằng quyền cũ.

## 8. Health check trong quá trình election và failover

Một thiết kế tốt sử dụng nhiều tín hiệu có mục đích rõ ràng.

| Kiểm tra | Trả lời câu hỏi | Vai trò trong failover |
|---|---|---|
| Process liveness | Process có còn tiến triển cục bộ? | Phát hiện process treo hoặc crash |
| Readiness | Instance có thể nhận traffic mới? | Điều khiển routing |
| Heartbeat | Leader còn liên lạc theo giao thức? | Kích hoạt nghi ngờ và election timeout |
| Quorum status | Nhóm có đủ thành viên để quyết định? | Cho phép hoặc chặn election/commit |
| Replication freshness | Node có trạng thái đủ mới? | Quyết định có thể promote an toàn không |
| Lease/term status | Node còn quyền lãnh đạo hiện hành? | Chặn stale leader |
| Storage write probe | Ghi có thể commit theo protocol? | Xác minh đường ghi thực tế |
| Business synthetic check | Hành trình nghiệp vụ có hoạt động đúng? | Xác minh phục hồi từ góc nhìn người dùng |

Một node có thể liveness healthy nhưng không có quorum. Node đó không được tiếp tục ghi nếu protocol yêu cầu quorum. Một node có thể readiness true cho request đọc nhưng không đủ điều kiện làm leader. Vì vậy, trạng thái “healthy” cần có ngữ nghĩa cụ thể; không nên dùng một boolean duy nhất cho mọi quyết định.

### 8.1. Tránh health-check flapping

Flapping xảy ra khi trạng thái healthy/unhealthy thay đổi liên tục do timeout ngắn, jitter hoặc tải biến động. Nó có thể gây election lặp, routing thay đổi liên tục và tăng thời gian phục hồi.

Có thể giảm flapping bằng:
- Timeout và heartbeat interval phù hợp với độ trễ thực tế.
- Ngưỡng nhiều lần thất bại liên tiếp trước khi thay đổi trạng thái.
- Hysteresis giữa ngưỡng unhealthy và healthy.
- Jitter trong election timeout.
- Giới hạn tốc độ election hoặc retry.
- Theo dõi nguyên nhân timeout và tình trạng tài nguyên.
- Tránh dùng dependency phụ làm điều kiện liveness nếu không cần thiết.

Các biện pháp này cần được kiểm tra dưới tải và network jitter; không chỉ kiểm tra trong môi trường nhàn rỗi.

## 9. Ví dụ: network partition và nguy cơ split-brain

Giả sử một cụm có ba voter: A, B và C. A đang là leader. Quorum đa số là hai.

**Trạng thái bình thường**
- A gửi heartbeat đến B và C.
- A nhận ghi và replication log đến followers.
- B và C không tự nhận leader khi vẫn thấy A hợp lệ.

**Network partition**
- A bị cô lập khỏi B và C.
- B và C còn liên lạc với nhau, tạo thành nhóm có quorum.
- Nhóm B/C bầu leader mới ở term cao hơn.
- A không có quorum nên phải ngừng commit ghi.
- Storage hoặc đường ghi từ chối lệnh cũ của A khi term mới đã được chấp nhận.

**Khi mạng nối lại**
- A nhận thông tin term cao hơn.
- A từ bỏ vai trò leader cũ và đồng bộ trạng thái.
- Client được chuyển về leader hiện hành.
- Dữ liệu và log được kiểm tra trước khi A trở lại làm follower hoặc tham gia election sau này.

Nếu A vẫn chấp nhận ghi độc lập trong lúc bị cô lập, khi mạng nối lại có thể xuất hiện hai lịch sử dữ liệu. Quorum trong cụm consensus không đủ nếu ứng dụng hoặc storage cho phép A bypass giao thức.

~~~mermaid
flowchart TD
    A[Ba node A, B, C; A là leader] --> B[Network partition: A tách khỏi B và C]
    B --> C[Nhóm B/C còn quorum]
    C --> D[B/C bầu leader mới, term tăng]
    B --> E[A mất quorum]
    E --> F[A phải ngừng ghi]
    D --> G[Storage chấp nhận quyền ghi mới]
    F --> H[Mạng nối lại]
    G --> H
    H --> I[A nhận term mới và đồng bộ]
    I --> J[Kiểm tra dữ liệu và trạng thái cụm]
~~~

Sơ đồ minh họa hành vi an toàn. Trạng thái thực tế phải được xác minh qua protocol, storage-side fencing và audit log.

## 10. Thiết kế thí nghiệm kiểm thử leader election

Một bài test nên có giả thuyết rõ ràng, failure scope và bằng chứng về quyền ghi.

Ví dụ giả thuyết:
> Khi leader bị mất liên lạc với đa số thành viên, nhóm có quorum sẽ bầu leader mới theo term tăng; phía không có quorum ngừng commit; storage từ chối mọi ghi từ leader cũ; sau khi mạng phục hồi, cụm hội tụ và không có transaction bị mất hoặc ghi trùng ngoài delivery contract.

Trước khi chạy:
- Xác nhận số voter, quorum và topology.
- Ghi leader hiện tại, term/epoch và replication position.
- Xác nhận node nào có quyền ghi tại storage.
- Tạo giao dịch thử với ID duy nhất và audit trail.
- Ghi baseline SLI, latency, error rate và replication lag.
- Kiểm tra dashboard và event log của election.
- Chuẩn bị điều kiện dừng và cách khôi phục network/fault.

Trong khi chạy:
- Ghi thời điểm partition bắt đầu và target bị ảnh hưởng.
- Quan sát heartbeat, election timeout, vote và term.
- Xác minh phía thiểu số không commit ghi.
- Xác minh leader mới có đủ quorum và trạng thái cần thiết.
- Thử ghi từ client đi đến cả hai phía nếu môi trường cho phép.
- Xác minh storage từ chối stale leader.
- Theo dõi SLI, error rate, latency và dữ liệu.

Sau khi chạy:
- Gỡ partition.
- Xác minh node cũ nhận term mới và từ bỏ quyền cũ.
- Kiểm tra log replication, transaction và business invariant.
- Đối soát dữ liệu trước/sau.
- Xác minh failback nếu kịch bản có thực hiện.
- Đo thời gian phục hồi và so sánh RTO/SLO.

## 11. Ma trận kịch bản cần kiểm tra

| Kịch bản | Mục tiêu | Hành vi mong đợi | Bằng chứng |
|---|---|---|---|
| Leader process crash | Phát hiện leader mất thật | Election mới diễn ra, quyền ghi chuyển an toàn | Exit event, election term, first successful write |
| Leader pause/GC stall | Phân biệt chậm với mất | Không có hai writer được chấp nhận | Heartbeat, pause duration, fencing rejection |
| Network partition leader với quorum | Kiểm tra split-brain prevention | Nhóm có quorum tiếp tục; phía thiểu số không commit | Membership, votes, term, storage audit |
| Follower mất liên lạc | Xác minh quorum vẫn đúng | Leader giữ quyền nếu còn quorum | Quorum state, heartbeat, commit |
| Mất quorum toàn cụm | Kiểm tra fail-closed | Không node nào tự ý ghi độc quyền | Rejected writes, error response, audit |
| Health-check flapping | Kiểm tra ổn định election | Không election storm ngoài chính sách | State transitions, election count, alert |
| Stale leader quay lại | Kiểm tra fencing | Token/term cũ bị từ chối | Fencing token, storage rejection |
| Replication lag cao | Kiểm tra điều kiện promote | Node chưa đủ trạng thái không được promote sai | Log index/offset, lag, promotion decision |
| Failback | Kiểm tra quay về node cũ | Đồng bộ xong, quyền cũ không được tái sử dụng | Term, token, routing, reconciliation |
| Restart sau partition | Kiểm tra trạng thái bền vững | Node khởi động với term và membership đúng | Persistent state, election logs, membership |

Không nên chạy tất cả kịch bản đồng thời. Bắt đầu bằng một failure mode, xác minh bằng chứng và khả năng phục hồi, sau đó mới kết hợp với tải hoặc lỗi dependency.

## 12. Đo thời gian và SLI/SLO trong failover

Một timeline failover nên tách các mốc:

- fault_requested_at: yêu cầu tạo lỗi.
- fault_applied_at: partition hoặc crash thực sự có hiệu lực.
- leader_failure_suspected_at: follower bắt đầu nghi ngờ leader.
- election_started_at: bắt đầu bầu cử.
- new_leader_elected_at: candidate có đủ quyền theo protocol.
- write_authority_granted_at: tài nguyên chấp nhận quyền mới.
- first_successful_write_at: giao dịch ghi đầu tiên commit thành công.
- old_leader_fenced_at: quyền ghi cũ bị từ chối.
- service_restored_at: hành trình nghiệp vụ phục hồi ổn định.
- data_reconciled_at: đối soát hoàn tất.

Các chỉ số có thể tính:
- Detection delay = leader_failure_suspected_at − fault_applied_at.
- Election duration = new_leader_elected_at − election_started_at.
- Authority transfer delay = write_authority_granted_at − new_leader_elected_at.
- Write recovery time = first_successful_write_at − fault_applied_at.
- Service recovery time = service_restored_at − impact_started_at.

Tên và điểm bắt đầu của các chỉ số cần được định nghĩa thống nhất. Không lấy election complete làm service restored nếu write path hoặc hành trình người dùng chưa hoạt động.

Theo dõi thêm:
- Election count và leader change rate.
- Heartbeat delay/missed heartbeat.
- Quorum availability.
- Replication lag và log commit index.
- Fencing rejection count.
- Stale leader write attempts.
- Error rate, p95/p99 và throughput.
- Transaction duplicate/missing/conflict.
- RTO/RPO thực tế.

## 13. Ví dụ đặc tả thí nghiệm

Mẫu dưới đây kiểm tra network partition và stale leader. Giá trị chỉ minh họa, cần thay bằng cấu hình được phê duyệt của môi trường thử.

~~~yaml
experiment_id: REL-FAILOVER-ELECTION-004
scenario: leader-partition-and-stale-writer
objective: Verify quorum election and prevent split-brain writes

topology:
  voters: [node-a, node-b, node-c]
  quorum: 2
  initial_leader: node-a
  storage_write_validation: term-and-fencing-token

preconditions:
  - All nodes are healthy and synchronized
  - Initial term and replication position are recorded
  - Test tenant and transaction IDs are isolated
  - Baseline SLI and business invariants are verified

injection:
  type: network-partition
  source: node-a
  isolated_from: [node-b, node-c]
  duration_minutes: 2

hypothesis:
  - Node-b and node-c retain quorum and elect one new leader
  - Node-a cannot commit writes without quorum
  - Storage rejects writes carrying the stale term or fencing token
  - No duplicate or conflicting business transaction is accepted
  - Cluster converges after network connectivity returns

observations:
  - heartbeat_delay
  - election_count
  - election_started_at
  - new_leader_elected_at
  - current_term
  - quorum_state
  - replication_lag
  - fencing_rejection_count
  - successful_write_rate
  - transaction_conflict_count

acceptance:
  - At most one leader has accepted write authority
  - Minority partition cannot commit protected writes
  - New leader has valid quorum and eligible state
  - Old leader is fenced before it can write after reconnect
  - Data invariants hold after reconciliation
  - Critical service journey recovers within approved objective

stop_conditions:
  - More than one node is accepted as writer
  - Data conflict or invariant violation is detected
  - Fault affects nodes or tenants outside the test scope
  - Monitoring or fault removal path becomes unavailable

recovery:
  - Remove network partition
  - Verify old leader observes the newer term
  - Reconcile logs and transactions
  - Confirm one current leader and stable follower state
  - Verify business journey and SLI stability window

evidence:
  - Election and membership logs
  - Heartbeat and network events
  - Term and fencing-token audit
  - Storage write audit
  - Metrics, traces and UTC timeline
  - Transaction reconciliation report
~~~

Một bài test chỉ được xem là hợp lệ khi fault thực sự tạo ra partition dự kiến và telemetry đủ để xác minh cả hai phía. Nếu tool chỉ ngắt traffic client nhưng vẫn để các node trao đổi heartbeat bình thường, đó không phải là kiểm thử partition giữa các voter.

## 14. Đọc kết quả và phân loại lỗi

Một số kết quả cần được phân loại rõ:

- **Election không diễn ra:** có thể heartbeat/timeout không kích hoạt, candidate không đủ phiếu hoặc cấu hình membership sai.
- **Election lặp liên tục:** có thể timeout quá ngắn, jitter cao, node quá tải hoặc mạng không ổn định.
- **Không có leader khi mất quorum:** có thể là hành vi fail-closed đúng thiết kế; cần đánh giá availability và thông điệp lỗi.
- **Hai node cùng báo leader:** cần điều tra term, quorum và nguồn dữ liệu quyền lãnh đạo; nếu cả hai cùng được storage chấp nhận ghi thì là split-brain nghiêm trọng.
- **Leader mới được bầu nhưng không ghi được:** có thể thiếu trạng thái, replication lag, quyền storage hoặc dependency.
- **Leader cũ ghi được sau khi quyền chuyển:** fencing/term validation chưa bao phủ đường ghi.
- **Failover thành công nhưng dữ liệu sai:** cần kiểm tra commit, replication, idempotency, conflict resolution và reconciliation.
- **Failback tạo lỗi:** node cũ chưa đồng bộ, routing cũ còn tồn tại hoặc quyền lãnh đạo chưa được cập nhật.

Kết luận cần dựa trên audit của nơi thực thi quyền ghi, không chỉ dựa trên log của process. Hai process có thể cùng ghi “leader” do bug hoặc trạng thái cục bộ; bằng chứng quyết định là tài nguyên dùng chung có chấp nhận cả hai hay không.

## 15. Những sai lầm thường gặp

- **Dùng health check như bằng chứng node đã chết:** timeout có thể do network hoặc overload.
- **Bầu leader mới mà không thu hồi quyền cũ:** tạo khoảng thời gian hai writer cùng hoạt động.
- **Chỉ lưu leader flag trong bộ nhớ:** restart có thể làm mất term hoặc trạng thái membership.
- **Cho phép phía thiểu số tiếp tục ghi:** làm mất lợi ích bảo vệ của quorum.
- **Dùng lease mà không fencing:** leader cũ bị pause có thể tiếp tục ghi sau khi lease hết hạn.
- **Chỉ fencing ở gateway:** worker, admin tool hoặc đường ghi khác có thể bypass.
- **Promote follower quá lag:** leader mới có thể thiếu dữ liệu đã commit.
- **Election timeout quá ngắn:** tạo election storm và giảm availability.
- **Election timeout quá dài:** failover chậm và có thể vượt RTO.
- **Chỉ kiểm tra node process:** không xác minh storage, client routing và hành trình nghiệp vụ.
- **Coi failover xong là failback an toàn:** node cũ có thể còn dữ liệu hoặc quyền cũ.
- **Không kiểm tra stale leader quay lại:** split-brain có thể chỉ xuất hiện sau khi partition kết thúc.
- **Kết luận từ log leader:** cần kiểm tra nơi side effect thực sự được commit.

## 16. Checklist kiểm thử leader election và split-brain

- [ ] Đã xác định leader, follower, candidate và phạm vi tài nguyên được bảo vệ.
- [ ] Membership, quorum và failure domain được ghi rõ.
- [ ] Heartbeat interval và election timeout phù hợp với độ trễ thực tế.
- [ ] Health check phân biệt liveness, readiness, dependency, replication và leadership.
- [ ] Có term/epoch hoặc cơ chế generation để nhận diện quyền cũ.
- [ ] Storage hoặc mọi điểm ghi kiểm tra fencing token/quyền hiện hành.
- [ ] Phía không có quorum không thể commit thao tác được bảo vệ.
- [ ] Node chưa đủ trạng thái không được promote sai.
- [ ] Có kiểm thử network partition, leader crash, pause và stale leader resume.
- [ ] Có kiểm thử health-check flapping và election storm.
- [ ] Failback xác minh đồng bộ dữ liệu và cập nhật quyền lãnh đạo.
- [ ] Timeline tách detection, election, authority transfer và service restoration.
- [ ] SLI/SLO, RTO/RPO, replication lag và business invariant được đo.
- [ ] Audit chứng minh chỉ một writer được storage chấp nhận.
- [ ] Evidence gồm membership, term, token, log, metric, trace và reconciliation.

## 17. Ghi nhớ

Leader election chọn node có quyền điều phối; health check cung cấp tín hiệu về trạng thái; quorum và consensus giới hạn nhóm có quyền quyết định; term/epoch và fencing ngăn leader cũ tiếp tục thao tác bằng quyền đã hết hiệu lực. Split-brain xảy ra khi nhiều node cùng được chấp nhận là leader hoặc writer cho cùng phạm vi tài nguyên.

Kiểm thử cần đi qua cả leader crash, network partition, mất quorum, health-check flapping, stale leader quay lại và failback. Bằng chứng quan trọng nhất không chỉ là node nào tự nhận leader, mà là nơi ghi dữ liệu có thực sự từ chối quyền cũ và chỉ chấp nhận một luồng ghi hợp lệ hay không. Chỉ kết luận failover an toàn khi dữ liệu, hành trình nghiệp vụ, SLI/SLO và thời gian phục hồi đều được xác minh.
