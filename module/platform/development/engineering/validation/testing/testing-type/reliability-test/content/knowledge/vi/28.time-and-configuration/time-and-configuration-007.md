# Lease, heartbeat và quyết định thành phần còn hoạt động

Trong hệ thống phân tán, một node không thể nhìn trực tiếp trạng thái bên trong của node khác. Nó chỉ quan sát được các tín hiệu như heartbeat, response của health check, quyền sở hữu lease hoặc kết quả trao đổi qua mạng. Khi tín hiệu biến mất, node quan sát không thể biết chắc đối tác đã hỏng, bị pause, quá tải hay chỉ đang bị ngăn cách bởi mạng. Quyết định loại một node khỏi cụm, bầu leader mới hoặc chuyển quyền ghi vì thế luôn liên quan đến thời gian, độ trễ và mức độ tin cậy của tín hiệu.

Heartbeat và lease là hai cơ chế thường dùng để quản lý sự hiện diện và quyền sở hữu trong cluster. Heartbeat cho biết một thành phần vẫn gửi được tín hiệu theo chu kỳ. Lease cấp quyền sử dụng một tài nguyên trong một khoảng thời gian hoặc một epoch có giới hạn. Chúng có thể hỗ trợ failure detection và leader election, nhưng không tự động chứng minh một node đã chết hay ngăn được node cũ tiếp tục ghi sau khi mất quyền.

Bài học này thuộc module `VALIDATION_TESTING_TYPE_RELIABILITY_TEST`, tập trung vào SLI/SLO, kiểm thử chạy dài hạn, fault injection, failover và khả năng khôi phục sau sự cố. Trong chương Thời gian và cấu hình, nội dung tập trung vào cách heartbeat và lease phối hợp với timeout, clock, quorum và fencing để quyết định thành phần nào còn đủ điều kiện hoạt động; đồng thời xây dựng phép thử cho mất heartbeat, clock skew, network partition, process pause, lease renewal và chuyển quyền an toàn.

## 1. Heartbeat và lease giải quyết hai câu hỏi khác nhau

**Heartbeat** là tín hiệu định kỳ giữa một thành phần với bộ điều phối hoặc giữa các thành viên trong cluster. Nó giúp bên nhận biết lần cuối cùng thành phần đó còn giao tiếp được. Heartbeat thường mang thông tin như node ID, trạng thái, sequence, role, version hoặc metadata về tiến độ.

**Lease** là quyền sử dụng tài nguyên có thời hạn hoặc có epoch được cấp bởi một authority có thẩm quyền. Chủ sở hữu cần gia hạn trước khi lease hết hạn. Nếu không gia hạn hợp lệ, quyền sử dụng kết thúc theo semantics đã định; một chủ sở hữu mới có thể được cấp lease tiếp theo.

| Cơ chế | Câu hỏi chính | Tín hiệu/điều kiện | Không tự chứng minh |
|---|---|---|---|
| Heartbeat | Thành phần có gửi được tín hiệu gần đây không? | Message định kỳ và thời điểm nhận | Tiến trình còn xử lý đúng request nghiệp vụ |
| Health check | Thành phần có đáp ứng phép kiểm tra cụ thể không? | Probe và kết quả theo hợp đồng | Mọi dependency và mọi capability đều khỏe |
| Lease | Thành phần nào đang có quyền sử dụng tài nguyên? | Grant, expiry/epoch và renewal | Chủ sở hữu cũ đã dừng thực thi hoàn toàn |
| Quorum | Nhóm nào có đủ thành viên để quyết định theo quy tắc? | Majority hoặc ngưỡng được cấu hình | Mọi node ngoài quorum đã chết |
| Fencing | Thao tác từ chủ sở hữu cũ có bị chặn không? | Token/epoch tăng dần được kiểm tra ở nơi ghi | Dữ liệu đã được đối soát đầy đủ |

Heartbeat thường là đầu vào của failure detector. Lease thường là cơ chế kiểm soát quyền sở hữu. Một hệ thống có thể dùng heartbeat để phát hiện sự im lặng, rồi dùng quorum/lease để quyết định leader mới. Khi quyền sở hữu ảnh hưởng đến ghi dữ liệu, cần fencing ở resource thực sự nhận thao tác.

## 2. Heartbeat hoạt động như thế nào?

Một node gửi heartbeat theo chu kỳ đến coordinator, peer hoặc membership service. Bên nhận ghi thời điểm nhận và cập nhật trạng thái quan sát. Nếu không nhận heartbeat trong một khoảng đã định, bên nhận có thể đánh dấu node là suspect, sau đó unhealthy hoặc unavailable theo chính sách.

Các trường thường có trong heartbeat:

- `node_id`: định danh ổn định của thành phần.
- `incarnation` hoặc `boot_id`: phân biệt lần khởi động hiện tại với tiến trình cũ.
- `sequence`: số thứ tự tăng dần để phát hiện message cũ hoặc lặp.
- `sent_at`: thời điểm gửi để hỗ trợ chẩn đoán, không nhất thiết là căn cứ duy nhất cho timeout.
- `role`/`epoch`: vai trò và thế hệ membership/leader mà node đang quan sát.
- `health_summary`: trạng thái cục bộ được công bố theo hợp đồng.
- `progress`: thông tin tiến độ như log position hoặc applied index khi phù hợp.

Heartbeat nên nhỏ, có giới hạn tần suất và không thực hiện truy vấn nặng trên đường gửi. Nếu heartbeat cần chờ database hoặc một dependency đang quá tải, nó có thể ngừng đúng lúc node vẫn có thể phục vụ một phần request. Ngược lại, heartbeat độc lập có thể tiếp tục thành công trong khi luồng nghiệp vụ đã hỏng.

### 2.1. Interval, timeout và failure threshold

Các tham số cơ bản:

- **Heartbeat interval:** khoảng cách dự kiến giữa hai lần gửi.
- **Heartbeat timeout:** thời gian chờ tối đa trước khi xem tín hiệu đã quá cũ.
- **Miss threshold:** số heartbeat liên tiếp bị bỏ lỡ trước khi chuyển trạng thái.
- **Suspect period:** giai đoạn kiểm tra bổ sung trước khi loại node.
- **Renewal interval:** chu kỳ chủ sở hữu yêu cầu gia hạn lease.
- **Lease duration:** khoảng hiệu lực của lease sau lần cấp/gia hạn thành công.
- **Grace period:** khoảng cho phép xử lý chậm hoặc phục hồi trước hành động tiếp theo.

Ví dụ, node gửi heartbeat mỗi 2 giây và coordinator đánh dấu suspect sau khi không nhận trong 6 giây. Thời gian phát hiện thực tế phụ thuộc thời điểm lỗi xảy ra so với heartbeat gần nhất, thời gian truyền, hàng đợi xử lý và cách tính timeout. Không nên kết luận detection time luôn chính xác bằng 6 giây nếu chưa đo timeline thực tế.

### 2.2. Trạng thái suspect trước unavailable

Một mô hình trạng thái có thể gồm:

1. `HEALTHY`: heartbeat đến đúng nhịp và node đáp ứng điều kiện cơ bản.
2. `SUSPECT`: heartbeat trễ hoặc có lỗi quan sát; chưa đủ bằng chứng để loại node.
3. `UNHEALTHY`: probe hoặc tín hiệu bổ sung xác nhận node không đáp ứng hợp đồng.
4. `UNAVAILABLE`: node bị loại khỏi membership hoặc không còn được chọn nhận công việc.
5. `RECOVERING`: node đã kết nối lại nhưng chưa đủ điều kiện trở lại phục vụ.
6. `HEALTHY`: node vượt qua kiểm tra readiness và được tái nhập theo chính sách.

Tách `SUSPECT` khỏi `UNAVAILABLE` giúp giảm false positive khi có jitter hoặc network congestion. Tuy nhiên, suspect period kéo dài cũng làm failover chậm. Cần đánh giá theo mục tiêu availability và chi phí loại nhầm node.

## 3. Vì sao heartbeat bị mất không có nghĩa node đã chết?

Trong hệ thống phân tán, bên nhận chỉ quan sát được việc heartbeat chưa đến. Nhiều nguyên nhân có thể tạo cùng một biểu hiện:

- Process bị crash hoặc host tắt.
- Process bị pause bởi runtime, GC, debugger hoặc snapshot.
- CPU bị starvation khiến thread heartbeat không được schedule.
- Network partition, packet loss, routing change hoặc firewall drop.
- Coordinator quá tải, queue heartbeat bị trễ hoặc scheduler bị pause.
- Node vẫn sống nhưng bị nghẽn I/O hoặc lock contention.
- Heartbeat message bị trễ, lặp hoặc đến sai thứ tự.
- Clock của node hoặc coordinator bị điều chỉnh.

Do đó, timeout là một quyết định dựa trên ngưỡng và giả định về môi trường, không phải bằng chứng tuyệt đối về trạng thái vật lý. Một node có thể bị xem là unavailable ở phía A trong khi vẫn hoạt động và nhận request ở phía B. Nếu cả hai phía cùng cho rằng mình có quyền điều khiển tài nguyên, split-brain có thể xuất hiện.

### 3.1. False positive và false negative

- **False positive:** node còn có thể phục vụ nhưng bị đánh dấu lỗi. Hậu quả có thể là giảm capacity, loại nhầm replica, bầu leader không cần thiết hoặc chuyển traffic gây quá tải cho phần còn lại.
- **False negative:** node đã hỏng hoặc không đáp ứng chức năng nhưng vẫn bị xem là khỏe. Request tiếp tục đến node lỗi, làm tăng thời gian gián đoạn.

Timeout ngắn giảm thời gian phát hiện nhưng tăng nguy cơ false positive khi mạng hoặc runtime có jitter. Timeout dài giảm nhầm lẫn do chậm ngắn hạn nhưng kéo dài thời gian phát hiện lỗi thật. Không có một giá trị chung cho mọi workload; cần đo phân bố latency và thử ở điều kiện tải, GC, network impairment và host pause đại diện.

### 3.2. Failure detector và giới hạn của nó

Failure detector là cơ chế suy luận trạng thái từ tín hiệu quan sát, thường dùng heartbeat timeout, probe hoặc thông tin peer. Nó có thể ưu tiên phát hiện nhanh, ít false positive hoặc độ ổn định khi mạng bất định, nhưng không thể luôn đồng thời bảo đảm mọi mục tiêu trong mọi điều kiện bất đồng bộ.

Vì vậy, hệ thống nên tách:

- **Observation:** tín hiệu nào đã đến hoặc bị thiếu?
- **Suspicion:** mức tin cậy rằng node không còn đáp ứng?
- **Decision:** hành động nào được phép dựa trên suspicion và quorum?
- **Enforcement:** nơi nhận thao tác có thực sự từ chối node mất quyền không?

Chỉ đổi trạng thái trong dashboard mà không enforce quyền ghi hoặc routing không bảo vệ được tài nguyên.

## 4. Lease: quyền sở hữu có giới hạn

Lease cấp cho một chủ sở hữu quyền thực hiện một hành động trong phạm vi và thời hạn được định nghĩa. Ví dụ:

- Một worker được quyền xử lý một partition queue trong một khoảng thời gian.
- Một node được quyền giữ vai trò leader của một shard.
- Một scheduler được quyền chạy một tác vụ định kỳ để tránh nhiều instance cùng chạy.
- Một tiến trình được quyền ghi vào tài nguyên dùng chung.

Lease cần được cấp bởi một authority có quy tắc nhất quán, chẳng hạn coordinator dựa trên consensus hoặc storage hỗ trợ compare-and-set/transaction phù hợp. Nếu mỗi node tự dùng wall clock cục bộ để quyết định lease còn hiệu lực, clock skew có thể khiến các node cùng nghĩ mình là chủ sở hữu.

### 4.1. Grant và renewal

Một lease thường có:

- Resource/key được bảo vệ.
- Owner identity và incarnation.
- Lease duration hoặc expiry theo authority.
- Lease ID/epoch/fencing token.
- Renewal deadline và trạng thái grant.

Chủ sở hữu phải gia hạn trước khi lease hết hạn. Renewal chỉ thành công khi authority xác nhận quyền hiện tại còn hợp lệ. Nếu renewal timeout, client không được tự giả định lease vẫn còn; cần xử lý theo semantics đã định và ngừng các thao tác cần quyền nếu không thể chứng minh quyền sở hữu.

### 4.2. Lease duration và renewal interval

Lease duration cần đủ dài để chịu được độ trễ bình thường, nhưng không quá dài khiến quyền cũ tồn tại quá lâu sau khi owner mất liên lạc. Renewal interval thường ngắn hơn lease duration để có cơ hội thử lại trước khi hết hạn.

Ví dụ minh họa: lease duration 30 giây, renewal mỗi 10 giây. Nếu một lần renewal thất bại, client có thể thử lại trong khoảng còn lại theo retry budget. Nhưng không nên tiếp tục ghi sau khi lease chắc chắn hết hạn hoặc khi không thể xác nhận quyền còn hiệu lực.

Các giá trị phải tính đến:

- Network latency và jitter giữa owner với authority.
- Pause time của process/VM và thời gian scheduling.
- Thời gian xử lý renewal ở authority.
- Clock uncertainty nếu API dùng absolute expiry.
- Thời gian cần để dừng an toàn các tác vụ đang chạy.
- Tác động nếu owner mất quyền giữa một transaction.

### 4.3. Lease hết hạn không tự dừng process cũ

Lease chỉ thay đổi quyền theo authority. Một process bị pause có thể không biết lease đã hết hạn. Khi resume, nó có thể tiếp tục thực thi code cũ và gửi write request. Vì vậy, lease expiry một mình không đủ để ngăn stale owner gây tác động.

Resource nhận thao tác cần kiểm tra fencing token hoặc epoch. Khi owner mới nhận token lớn hơn, resource từ chối mọi thao tác từ token cũ, kể cả khi process cũ vẫn chạy. Đây là điểm quan trọng để ngăn split-brain và stale write.

## 5. Fencing token, epoch và bảo vệ quyền ghi

Fencing token là giá trị tăng đơn điệu hoặc có thứ tự do authority cấp mỗi lần quyền sở hữu thay đổi. Resource được bảo vệ lưu token mới nhất đã chấp nhận. Mọi thao tác mang token thấp hơn bị từ chối.

Ví dụ:

1. Worker A nhận lease với token 41.
2. A bị pause; lease hết hạn.
3. Worker B nhận lease mới với token 42.
4. B ghi dữ liệu với token 42; resource lưu token mới nhất là 42.
5. A resume và gửi write với token 41.
6. Resource từ chối write của A vì token 41 đã cũ.

Không chỉ kiểm tra token ở client. Kiểm tra phải nằm tại resource thực sự bảo vệ dữ liệu hoặc ở một tầng không thể bị bypass. Nếu A có đường ghi khác không kiểm tra fencing, bảo vệ vẫn không hoàn chỉnh.

### 5.1. Epoch và leader term

Epoch hoặc term phân biệt các thế hệ quyền sở hữu. Khi leader mới được bầu, term tăng. Message, log entry hoặc request từ term cũ có thể bị bỏ qua hoặc từ chối. Cơ chế cụ thể tùy hệ thống, nhưng phải bảo đảm node cũ không thể ghi đè trạng thái mới sau khi bị loại.

### 5.2. Idempotency không thay thế fencing

Idempotency key giúp tránh thực hiện trùng một logical operation khi retry. Fencing ngăn một owner đã mất quyền tiếp tục ghi. Hai cơ chế giải quyết vấn đề khác nhau và có thể cần dùng cùng nhau.

Một stale owner có thể gửi operation ID mới với token cũ; idempotency không ngăn nó ghi vào resource. Ngược lại, fencing không tự nhận diện hai lần retry cùng operation. Thiết kế ghi an toàn cần cả quyền sở hữu hợp lệ và semantics chống lặp phù hợp.

## 6. Heartbeat và lease phối hợp trong leader election

Trong cluster có leader, heartbeat giúp các node quan sát sự hiện diện của leader hoặc peer. Khi leader im lặng đủ lâu, các node có thể bắt đầu quy trình bầu chọn. Tuy nhiên, leader mới chỉ được phép thực hiện thao tác có quyền sau khi quy tắc quorum/consensus và fencing xác nhận.

Một quy trình khái quát:

1. Follower nhận heartbeat từ leader kèm term/epoch.
2. Heartbeat bị thiếu vượt ngưỡng; follower chuyển sang suspect.
3. Nếu đủ điều kiện, các node bắt đầu election theo protocol.
4. Một candidate nhận đủ phiếu/quorum trong term mới.
5. Candidate lấy lease hoặc quyền leader theo authority của cluster.
6. Fencing/epoch mới được enforce tại resource nhận ghi.
7. Traffic và request mới được chuyển đến leader mới.
8. Node cũ quay lại phải đồng bộ và xác nhận term trước khi tham gia.

Không được bỏ qua quorum chỉ vì heartbeat của leader mất. Nếu network partition chia cluster thành hai nhóm, nhóm không có quorum phải ngừng các thao tác cần quyền theo thiết kế. Nếu cả hai nhóm tự bầu leader độc lập mà không có fencing, dữ liệu có thể phân nhánh.

### 6.1. Quorum và majority

Trong một cluster có (N) thành viên biểu quyết, majority thường là:

\[
Quorum = \left\lfloor \frac{N}{2} \right\rfloor + 1
\]

Ví dụ, cluster 3 node cần 2 phiếu; cluster 5 node cần 3 phiếu. Majority giúp tránh hai nhóm rời nhau cùng có đủ quyền quyết định trong một partition đơn giản, nếu membership và protocol được thiết kế đúng.

Quorum không có nghĩa mọi thành viên ngoài majority đã chết. Một node ở nhóm thiểu số có thể vẫn chạy và tiếp tục phục vụ client cũ. Vì vậy, phải kiểm soát routing và quyền ghi tại resource, đồng thời xử lý client không thể liên hệ nhóm có quorum.

### 6.2. Membership thay đổi

Thêm hoặc loại node khỏi cluster làm thay đổi tập thành viên và có thể thay đổi quorum. Không nên tính majority dựa trên một danh sách node tự cập nhật không đồng bộ. Membership change cần protocol hoặc quy trình có thứ tự, ghi nhận epoch/configuration version và bảo đảm các nhóm không dùng hai membership khác nhau để tự cấp quyền.

## 7. Thời gian, clock skew và lease safety

Lease có thể được biểu diễn bằng expiry tuyệt đối hoặc thời lượng tính từ lúc được cấp. Cách triển khai ảnh hưởng đến clock requirements.

- Nếu authority quyết định expiry và mọi renewal được xác nhận qua authority, client nên dựa vào grant/renewal result và quy tắc an toàn của protocol, không tự tính quyền bằng wall clock tùy ý.
- Nếu client nhận absolute expiry, cần tính clock uncertainty và không dùng thời điểm cục bộ không đáng tin để kéo dài quyền.
- Trong cùng tiến trình, đo thời gian còn lại bằng monotonic clock giúp tránh wall clock step làm timeout lùi hoặc tiến bất thường.
- Khi process restart, monotonic clock domain có thể thay đổi; không lưu raw monotonic timestamp làm expiry dùng chung giữa các process.

### 7.1. Clock chạy nhanh hoặc chậm

Nếu owner A có clock chạy chậm, nó có thể nghĩ lease còn hiệu lực lâu hơn authority. Nếu owner B có clock chạy nhanh, nó có thể cho rằng lease đã hết sớm. Nếu hai node tự quyết định expiry dựa trên clock riêng, chúng có thể cùng nghĩ mình được quyền.

Các biện pháp:

- Dùng authority nhất quán để cấp và gia hạn lease.
- Áp dụng safety margin dựa trên clock uncertainty và network delay.
- Ngừng thao tác trước thời điểm quyền có thể hết hạn theo giới hạn bảo thủ.
- Enforce fencing token tại resource nhận ghi.
- Ghi offset, drift và nguồn clock để phân tích sự cố.
- Thử clock step forward/backward và process pause trong môi trường kiểm soát.

### 7.2. Pause/resume và lease hết hạn trong lúc dừng

Một VM hoặc process có thể bị pause lâu hơn lease duration. Trong lúc pause, node không gửi heartbeat hoặc renewal. Coordinator cấp lease mới cho node khác. Khi node cũ resume, các timer trong process có thể hoạt động lại và code cũ tiếp tục.

Kiểm thử phải xác minh node cũ kiểm tra lại quyền trước mọi thao tác nhạy cảm sau resume và resource từ chối token cũ. Chỉ kiểm tra log rằng client “đã nhận SIGSTOP” hoặc heartbeat bị timeout chưa chứng minh dữ liệu được bảo vệ.

## 8. Thiết kế heartbeat ổn định

Heartbeat cần cân bằng phát hiện nhanh với chi phí và độ nhạy.

### 8.1. Heartbeat interval và timeout theo workload

Đo phân bố độ trễ heartbeat trong điều kiện bình thường, tải cao, GC pause, network jitter và coordinator bận. Chọn timeout dựa trên phân bố và mục tiêu phát hiện, không chỉ lấy một bội số tùy ý của interval.

Nếu interval quá ngắn:

- Tăng traffic control plane và chi phí xử lý.
- Tăng khả năng nhiều node cùng bị timeout khi coordinator hoặc network quá tải.
- Tạo noise trong telemetry và làm khó phân biệt lỗi thật.

Nếu interval quá dài:

- Phát hiện crash chậm.
- Leader cũ có thể tiếp tục được xem là hoạt động lâu hơn.
- RTO của failover có thể không đạt.

### 8.2. Jitter và đồng bộ lịch gửi

Nếu mọi node gửi heartbeat đúng cùng một nhịp, chúng có thể tạo burst lên coordinator. Thêm jitter nhỏ vào thời điểm gửi giúp phân tán tải. Tuy nhiên, jitter phải được tính vào timeout và không làm node gửi quá muộn so với giới hạn safety.

### 8.3. Heartbeat hai chiều và probe chủ động

Một heartbeat chỉ chứng minh một chiều gửi nhận theo đường đã chọn. Nếu cần đánh giá kết nối hai chiều hoặc capability cụ thể, có thể kết hợp ping/ack, active health check hoặc request probe. Không nên làm heartbeat quá nặng bằng cách chạy toàn bộ nghiệp vụ mỗi chu kỳ.

### 8.4. Phiên bản và incarnation

Sau restart, node có thể dùng lại node ID nhưng process cũ và mới có thể còn message trong mạng. Incarnation/boot ID và sequence giúp receiver phân biệt message thuộc lần chạy nào, tránh heartbeat cũ làm node đã thay thế được xem là active.

## 9. Thiết kế lease an toàn

Một lease cần có quy tắc cấp, gia hạn, hết hạn, thu hồi và kiểm tra quyền ở nơi thực thi.

### 9.1. Các điều kiện cần xác định

- Ai là authority cấp lease?
- Resource nào được bảo vệ và phạm vi quyền là gì?
- Lease duration và renewal interval là bao nhiêu?
- Khi renewal timeout, owner được phép làm gì?
- Authority có thể cấp lease mới trước khi owner cũ hết quyền theo semantics không?
- Token/epoch tăng như thế nào và ai enforce?
- Khi authority không khả dụng, hệ thống fail-closed hay có chế độ dự phòng nào?
- Node cũ quay lại cần rejoin/reconcile ra sao?

### 9.2. Không coi lock key là lease hoàn chỉnh

Một key trong Redis hoặc database có TTL có thể được dùng làm thành phần của distributed lock, nhưng chỉ đặt key với expiry chưa đủ tạo ra một lease an toàn. Cần owner token, thao tác acquire có tính nguyên tử, renewal chỉ bởi owner hợp lệ, release có điều kiện và fencing cho resource nhận ghi.

Nếu client A bị pause, key hết hạn và B lấy lock, A resume rồi xóa key vô điều kiện, A có thể xóa lock của B. Nếu A tiếp tục ghi mà resource không kiểm tra fencing, cả hai có thể cùng tác động lên dữ liệu.

### 9.3. Quy trình mất lease

Khi không thể xác nhận renewal:

1. Chuyển owner sang trạng thái `LEASE_UNCERTAIN`.
2. Ngừng bắt đầu công việc mới cần quyền sở hữu.
3. Dừng hoặc hoàn tất an toàn các thao tác đang chạy theo protocol.
4. Không tự giả định lease còn hiệu lực chỉ vì chưa thấy thông báo revoke.
5. Khi kết nối lại, hỏi authority về owner/epoch hiện tại.
6. Nếu mất quyền, hủy hoặc reconcile công việc dang dở và rejoin theo quy trình.

Hành vi chính xác phụ thuộc semantics của lease. Một hệ thống có thể tiếp tục đọc dữ liệu nhưng phải ngừng ghi; một hệ thống khác có thể cần dừng toàn bộ partition worker.

## 10. Các failure mode cần kiểm thử

| Failure mode | Biểu hiện | Rủi ro chính |
|---|---|---|
| Process crash | Heartbeat dừng đột ngột | Detection chậm hoặc leader election trễ |
| Network partition | Một nhóm node không thấy nhóm còn lại | Hai phía cùng nghĩ node kia mất |
| Packet loss/jitter | Heartbeat đến trễ hoặc bị mất rải rác | False positive và flapping |
| CPU starvation | Thread heartbeat không được schedule | Node khỏe về logic nhưng bị suspect |
| Long GC/runtime pause | Process tạm ngừng phát heartbeat | Lease hết hạn trong khi process chưa chết |
| Coordinator overload | Heartbeat bị queue hoặc xử lý chậm | Nhiều node bị đánh dấu lỗi cùng lúc |
| Clock step/skew | Thời điểm expiry bị diễn giải khác nhau | Lease overlap hoặc quyền bị giữ quá lâu |
| Renewal response lost | Authority có thể đã gia hạn nhưng owner không nhận ACK | Owner không chắc quyền hiện tại |
| Stale owner resumes | Process cũ tiếp tục sau khi mất lease | Stale write và split-brain |
| Membership config mismatch | Node dùng tập thành viên khác nhau | Quorum/leader decision không nhất quán |
| Authority unavailable | Không thể cấp/renew lease | Availability giảm hoặc quyền không rõ |

## 11. Thiết kế kiểm thử heartbeat và lease

Mỗi bài thử cần có giả thuyết, baseline, fault profile, phép đo và tiêu chí dừng. Dùng cluster thử nghiệm có dữ liệu riêng; không gây partition hoặc pause node trong môi trường dùng chung nếu chưa có phạm vi và guardrail rõ.

### 11.1. Baseline

Trước khi fault injection:

- Ghi membership, node ID, incarnation, leader term và quorum configuration.
- Ghi heartbeat interval, timeout, miss threshold và latency phân bố.
- Ghi lease duration, renewal interval, owner ID và fencing token hiện tại.
- Xác minh authority và resource nhận ghi đang hoạt động.
- Chạy thao tác đọc/ghi có marker để kiểm tra kết quả.
- Bật telemetry cho heartbeat age, renewal result, state transition và rejected stale token.

### 11.2. Mất heartbeat nhưng node vẫn chạy

Chặn riêng đường heartbeat giữa node và coordinator trong khi giữ đường nghiệp vụ ở trạng thái thử nghiệm có kiểm soát. Quan sát node chuyển suspect/unavailable, leader election và routing. Sau đó xác minh node bị cô lập không thể tiếp tục ghi nếu đã mất quyền.

Kịch bản này kiểm tra giả định quan trọng: mất heartbeat không đồng nghĩa process chết. Nếu node vẫn nhận client write qua một đường khác, fencing phải ngăn quyền cũ.

### 11.3. Process pause dài hơn lease

Pause node owner lâu hơn lease duration. Trong lúc đó, cho node khác nhận lease mới và thực hiện write với fencing token mới. Resume node cũ và thử thao tác bằng token cũ.

Tiêu chí đạt là resource từ chối thao tác stale; dữ liệu không bị lùi version; chỉ owner hợp lệ được phép tiếp tục. Đo thời gian từ pause đến detection, lease expiry, new grant và stale write rejection.

### 11.4. Network partition và quorum

Chia cluster thử nghiệm thành nhóm có quorum và nhóm thiểu số. Xác minh nhóm có quorum tiếp tục theo protocol; nhóm thiểu số không thể tự cấp quyền ghi mới. Kiểm tra client ở mỗi phía, routing, leader term, lease và fencing.

Sau khi khôi phục mạng, node cũ phải đồng bộ membership/term, reconcile log và chỉ được tái nhập khi đáp ứng readiness. Không chấp nhận hai lịch sử ghi độc lập mà không có quy trình merge/recovery được định nghĩa.

### 11.5. Renewal timeout và response bị mất

Tiêm latency hoặc drop response renewal. Authority có thể đã xử lý renewal nhưng client không nhận ACK; client cần theo semantics để chuyển sang trạng thái không chắc chắn và ngừng thao tác nhạy cảm khi không thể chứng minh quyền. Kiểm tra retry renewal có idempotent hay không và không tạo lease chồng lấn.

### 11.6. Coordinator overload

Tăng số node hoặc heartbeat rate trong môi trường thử để kiểm tra queue, CPU và latency của coordinator. Quan sát liệu nhiều node có bị suspect cùng lúc do coordinator quá tải hay không. Kiểm tra backpressure, jitter, rate limit và cảnh báo.

### 11.7. Clock skew và clock jump

Dùng clock abstraction hoặc môi trường cô lập để làm clock của một node nhanh/chậm, nhảy tiến/lùi hoặc slew. Kiểm tra expiry decision, renewal safety, timeout và fencing. Đo cả wall clock offset lẫn monotonic duration.

## 12. Ma trận kịch bản và bằng chứng

| Kịch bản | Điều cần xác minh | Bằng chứng |
|---|---|---|
| Heartbeat jitter | Timeout không quá nhạy với trễ ngắn | Send/receive timestamp, heartbeat age, suspect transitions |
| Process crash | Node được phát hiện và loại đúng hạn | Crash time, last heartbeat, detector decision, membership update |
| Heartbeat path bị chặn | Phân biệt mất tín hiệu với node chết | Network rule, application traffic, state transition và write result |
| CPU/GC pause | Node không giữ quyền vượt lease | Pause duration, renewal failure, lease state, fencing rejection |
| Lease renewal response mất | Owner xử lý trạng thái không chắc chắn | Request/response ID, authority log, owner behavior và epoch |
| Lease hết hạn | Owner cũ bị từ chối thao tác | Expiry/grant record, token cũ/mới và resource rejection |
| Network partition | Chỉ nhóm có quorum được quyền | Partition topology, vote, term, lease và write acceptance |
| Coordinator overload | Không có hàng loạt false positive | Coordinator queue/latency, heartbeat miss và node state |
| Clock skew | Quyết định expiry vẫn an toàn | Offset, clock source, expiry decision và fencing |
| Node cũ quay lại | Rejoin không tạo split-brain | Incarnation, term, log catch-up và membership state |
| Authority unavailable | Hành vi fail-closed/fallback đúng hợp đồng | Renewal error, denied operation, availability và alert |
| Membership change | Quorum tính trên configuration nhất quán | Config version, joint membership/election log và quorum |

## 13. Chỉ số và SLI/SLO cần theo dõi

| Nhóm | Metric/event | Ý nghĩa |
|---|---|---|
| Heartbeat | Interval, age, missed count, receive latency, sequence gap | Tín hiệu có đến đều và đúng thứ tự không? |
| Detection | Suspect duration, detection time, false positive/negative | Quyết định trạng thái có nhanh và chính xác không? |
| Lease | Grant, renew success/failure, remaining time, expiry, owner | Quyền có được gia hạn và chuyển giao đúng không? |
| Fencing | Current token/epoch, stale token rejection | Resource có chặn owner cũ không? |
| Quorum | Available voters, term, election duration, membership version | Nhóm nào đủ quyền quyết định? |
| Workload | Write success, rejected write, operation latency, duplicate | Người dùng có bị ảnh hưởng hoặc dữ liệu có sai không? |
| Recovery | Rejoin time, catch-up duration, stable state | Node phục hồi có tái nhập an toàn không? |
| Coordinator | CPU, queue depth, request latency, timeout | Control plane có trở thành điểm nghẽn không? |

SLI có thể gồm tỷ lệ node được phát hiện trong giới hạn, thời gian bầu leader, tỷ lệ renewal thành công, tỷ lệ stale write bị từ chối, availability của capability và thời gian phục hồi sau partition. SLO cần định nghĩa theo chức năng và phạm vi cluster; không chỉ đặt một SLO “heartbeat success” vì heartbeat khỏe không đảm bảo dữ liệu và request nghiệp vụ đúng.

### 13.1. Detection time và failover time

Có thể đo:

\[
T_{detection} = t_{suspect/unavailable} - t_{fault}
\]

\[
T_{lease\_transfer} = t_{new\_grant} - t_{old\_owner\_loss}
\]

\[
T_{service\_recovery} = t_{user\_journey\_success} - t_{first\_impact}
\]

Ba khoảng thời gian này khác nhau. Lease được cấp cho leader mới không đồng nghĩa routing đã đổi; routing đổi cũng không đồng nghĩa user journey đã thành công.

### 13.2. Quan sát quyền sở hữu hiện tại

Dashboard nên hiển thị owner, epoch/fencing token, lease expiry theo authority, lần renewal gần nhất và trạng thái enforcement tại resource. Tránh chỉ hiển thị một boolean `leader=true` từ phía client vì đó có thể là nhận định stale của process cũ.

## 14. Ví dụ: worker xử lý partition queue bằng lease

Giả sử một queue có partition `orders-17`. Một worker được cấp lease để xử lý partition và commit kết quả vào database. Lease duration là 30 giây, renewal interval là 10 giây. Authority cấp fencing token tăng dần.

### 14.1. Hoạt động bình thường

Worker A nhận lease token 104, gửi heartbeat và gia hạn đúng hạn. Mỗi batch ghi token 104 cùng với partition version. Resource chấp nhận thao tác nếu token không thấp hơn token hiện tại.

### 14.2. Worker A bị pause

A bị pause 40 giây. Heartbeat và renewal dừng. Authority không nhận renewal hợp lệ và cấp lease mới cho worker B với token 105. B tiếp tục xử lý partition theo offset hợp lệ.

### 14.3. Worker A resume

A resume và thử commit batch đang giữ. Database/resource thấy token 104 thấp hơn token 105 và từ chối. A đọc lại owner/epoch, ngừng xử lý, ghi nhận batch unresolved và rejoin theo quy trình. B tiếp tục xử lý; idempotency/deduplication bảo đảm message đã commit trước pause không tạo side effect lần hai.

### 14.4. Bằng chứng cần kiểm tra

- Timestamp pause/resume và last heartbeat.
- Renewal request/response và thời điểm lease hết hạn theo authority.
- Lease grant cho B và fencing token 105.
- Write attempt của A với token 104 bị từ chối.
- Offset/sequence của partition trước và sau chuyển giao.
- Không có hai worker cùng commit một message.
- Queue lag và user-facing operation completion trở lại baseline.

## 15. Quy trình đánh giá heartbeat và lease

1. **Xác định tài nguyên và quyền:** nêu rõ node, partition, leader hoặc lock cần bảo vệ; xác định thao tác nào cần lease.
2. **Mô tả authority:** quorum, membership, lease grant/renewal, epoch và nơi enforce fencing.
3. **Định nghĩa timing:** heartbeat interval/timeout, suspect threshold, lease duration, renewal interval và grace period.
4. **Đo baseline:** heartbeat latency/age, renewal, owner, fencing token, workload và user SLI.
5. **Chuẩn bị marker:** operation ID, partition offset, version và oracle dữ liệu độc lập.
6. **Tiêm fault đơn lẻ:** crash, packet loss, partition, process pause, clock skew hoặc coordinator overload.
7. **Quan sát quyết định:** suspect/unavailable, quorum/election, lease transfer và routing.
8. **Thử stale owner:** cho node cũ resume và gửi thao tác với token cũ; xác minh resource từ chối.
9. **Khôi phục và rejoin:** đồng bộ term/membership, catch up log và kiểm tra dữ liệu.
10. **Đánh giá SLI/SLO:** detection time, lease transfer, user recovery, false positive và data correctness.
11. **Lưu bằng chứng:** timeline, logs, metrics, token, config version và reconciliation result.

Luồng tổng quát:

```mermaid
flowchart TD
    A[Định nghĩa resource và quyền sở hữu] --> B[Thiết lập heartbeat, lease và quorum]
    B --> C[Đo baseline và ghi fencing token]
    C --> D[Tiêm crash, partition, pause hoặc clock fault]
    D --> E[Quan sát heartbeat và failure detector]
    E --> F[Quorum/election và cấp lease mới]
    F --> G[Enforce fencing tại resource]
    G --> H[Resume node cũ và thử stale operation]
    H --> I[Rejoin, đối soát dữ liệu và đo recovery]
    I --> J[Báo cáo SLI/SLO và bằng chứng]
```

## 16. Những sai lầm thường gặp

- **Coi heartbeat mất là node đã chết:** network partition hoặc process pause có thể tạo cùng biểu hiện.
- **Dùng heartbeat như health check nghiệp vụ:** tín hiệu điều khiển có thể khỏe trong khi request path lỗi.
- **Timeout quá ngắn:** tạo false positive, flapping và failover không cần thiết.
- **Timeout quá dài:** kéo dài detection và recovery time.
- **Dùng clock cục bộ để quyết định lease:** clock skew có thể tạo hai chủ sở hữu.
- **Cho rằng lease expiry dừng process cũ:** process có thể resume và tiếp tục code cũ.
- **Không có fencing tại resource:** stale owner vẫn có thể ghi sau khi lease mới được cấp.
- **Release lock vô điều kiện:** owner cũ có thể xóa lease của owner mới.
- **Bỏ qua renewal response không rõ:** client tự giả định lease còn hiệu lực sau timeout.
- **Bầu leader không có quorum:** hai partition có thể tạo hai lịch sử ghi.
- **Không version membership:** các node tính quorum trên những tập thành viên khác nhau.
- **Dùng idempotency thay fencing:** chống duplicate không ngăn owner cũ có quyền ghi trái phép.
- **Không kiểm tra node quay lại:** rejoin có thể đưa dữ liệu hoặc term cũ vào cluster.
- **Chỉ nhìn dashboard owner:** boolean leader từ client có thể đã stale.

## 17. Tiêu chí hoàn tất và báo cáo

Một bài kiểm thử heartbeat/lease có thể xem xét lại cần ghi:

1. Tài nguyên, phạm vi quyền và capability được bảo vệ.
2. Heartbeat interval, timeout, miss threshold, suspect period và nguồn timestamp.
3. Lease authority, duration, renewal interval, owner identity, expiry semantics và fallback.
4. Quorum/membership configuration, version, leader term và quy tắc election.
5. Fencing token/epoch và resource thực tế enforce token.
6. Baseline heartbeat latency, renewal success, workload và user-facing SLI.
7. Fault profile: crash, partition, packet loss, pause/resume, clock skew hoặc coordinator overload.
8. Timeline detection, lease expiry/transfer, election, routing và user recovery.
9. Bằng chứng stale owner bị từ chối và không có split-brain hoặc duplicate side effect.
10. Kết quả rejoin, catch-up, reconciliation, data integrity và queue/backlog.
11. False positive/negative, giới hạn telemetry, clock uncertainty và giả định chưa kiểm chứng.
12. Hành động khắc phục, owner và điều kiện chạy lại.

Không kết luận một node đã chết chỉ vì heartbeat bị mất, và không kết luận tài nguyên an toàn chỉ vì lease đã hết hạn. Cần chứng minh authority đã chuyển quyền theo quy tắc nhất quán, resource từ chối thao tác mang token cũ, node quay lại được fencing và dữ liệu sau phục hồi đã được đối soát. Nếu chỉ thử heartbeat nhưng chưa kiểm tra stale write ở resource, bài thử chưa chứng minh được khả năng ngăn split-brain.

Heartbeat cung cấp tín hiệu về khả năng giao tiếp; lease biểu diễn quyền sở hữu có giới hạn; quorum quyết định nhóm nào có đủ quyền điều phối; fencing bảo vệ resource khỏi chủ sở hữu cũ. Khi đo từng mốc thời gian và kiểm thử cả process pause, network partition, clock skew, renewal timeout lẫn node resume, nhóm có thể chứng minh quyết định thành phần còn hoạt động dựa trên bằng chứng và giữ an toàn cho dữ liệu trong quá trình failover.
