# Quan sát chu kỳ GC, tác vụ định kỳ và thay đổi trạng thái

Một dịch vụ có thể hoạt động ổn định trong 20 phút đầu nhưng suy giảm sau vài giờ hoặc chỉ gặp lỗi khi một tác vụ định kỳ chạy. Bộ nhớ có thể tăng dần, chu kỳ garbage collection (GC) trở nên dày hơn, batch chiếm tài nguyên đúng lúc lưu lượng đạt đỉnh, hoặc một lần làm mới token khiến nhiều kết nối cùng xác thực lại. Những vấn đề này khó xuất hiện trong bài kiểm thử ngắn vì chúng phụ thuộc vào thời gian, lịch chạy và các lần chuyển trạng thái.

Kiểm thử chạy dài hạn cần quan sát được mối quan hệ giữa tải, trạng thái ứng dụng, hoạt động của runtime và các tác vụ nền. Mục tiêu là xác định dịch vụ có giữ được SLI/SLO qua nhiều chu kỳ hay không, phát hiện xu hướng suy giảm tích lũy và kiểm tra rằng các chuyển trạng thái vẫn an toàn. Muốn kết luận có căn cứ, cần ghi lại cả thời điểm sự kiện xảy ra, số đo trước và sau sự kiện, cùng kết quả nghiệp vụ liên quan.

## 1. Vì sao cần quan sát theo thời gian?

Trong một lượt chạy ngắn, hệ thống thường ở trạng thái tương đối ổn định: cache đã được làm nóng, connection pool còn đủ kết nối, token chưa hết hạn và các tác vụ theo giờ hoặc theo ngày chưa đến lịch. Sau một thời gian, các yếu tố này thay đổi:

- Bộ nhớ được cấp phát và giải phóng qua nhiều chu kỳ; heap hoặc vùng nhớ sống có thể tăng dần.
- GC có thể chạy thường xuyên hơn, kéo dài thời gian tạm dừng hoặc tiêu thụ nhiều CPU.
- Batch, rotation, compaction, refresh hoặc cleanup có thể tạo tải nền theo chu kỳ.
- Lease, token, connection, cache entry và chứng chỉ có thể hết hạn hoặc cần làm mới.
- Autoscaling, rolling deployment, leader election và failover làm thay đổi số instance hoặc vai trò của node.
- Retry, backlog và tác vụ catch-up có thể khuếch đại một sự cố ngắn thành suy giảm kéo dài.

Các yếu tố này tương tác với nhau. Ví dụ, batch đọc dữ liệu lớn làm tăng allocation; GC chạy trong lúc request tăng; latency cao khiến client retry; retry làm tải tăng thêm và khiến batch hoàn thành muộn hơn. Nếu chỉ xem một chỉ số tổng hợp cuối bài, chuỗi nguyên nhân có thể bị che khuất.

Một bài chạy dài hạn vì vậy phải trả lời ba câu hỏi: hệ thống thay đổi như thế nào theo thời gian; điều gì xảy ra tại các mốc định kỳ hoặc chuyển trạng thái; và sau mỗi mốc, hệ thống có trở lại trạng thái phục vụ ổn định hay không.

## 2. Quan sát chu kỳ garbage collection

### 2.1. GC giải quyết vấn đề gì và có thể ảnh hưởng đến dịch vụ ra sao?

Garbage collection là cơ chế quản lý bộ nhớ tự động của runtime. GC tìm và thu hồi các đối tượng không còn được tham chiếu theo quy tắc của runtime. Cơ chế này giúp giảm nhu cầu giải phóng bộ nhớ thủ công, nhưng quá trình thu gom vẫn tiêu tốn tài nguyên và có thể ảnh hưởng đến thời gian xử lý.

Tùy runtime và thuật toán, GC có thể tạo ra các khoảng tạm dừng ứng dụng, chạy đồng thời với luồng nghiệp vụ, hoặc kết hợp cả hai. Một số hệ thống dùng nhiều thế hệ hoặc vùng nhớ; đối tượng sống lâu có thể được chuyển sang vùng khác và tốn chi phí xử lý khác với đối tượng ngắn hạn. Vì vậy, không nên giả định mọi runtime có cùng tên metric, cùng ý nghĩa của một chu kỳ hoặc cùng đặc tính tạm dừng.

Các biểu hiện cần quan sát gồm:

- **Allocation rate:** tốc độ cấp phát bộ nhớ. Tăng đột biến có thể đến từ payload lớn, object tạm, serialize, truy vấn hoặc batch.
- **Heap hoặc managed memory:** lượng bộ nhớ runtime đang quản lý và xu hướng của nó theo thời gian.
- **Live set sau GC:** lượng bộ nhớ còn được giữ sau khi đã thu gom. Nếu đường này tăng đều trong điều kiện tải và dữ liệu tương tự, cần điều tra tham chiếu còn sống, cache tăng không giới hạn hoặc rò rỉ.
- **Tần suất và thời lượng GC:** số lần thu gom, thời gian tiêu thụ CPU và thời gian tạm dừng nếu runtime cung cấp.
- **Promotion hoặc vùng nhớ sống lâu:** số đối tượng được giữ qua nhiều chu kỳ hoặc chuyển sang vùng có chi phí thu gom cao hơn.
- **GC CPU và throughput:** phần tài nguyên dành cho GC và lượng công việc ứng dụng hoàn thành trong cùng khoảng thời gian.
- **Out-of-memory và áp lực bộ nhớ:** lỗi cấp phát, paging, swap, container memory pressure hoặc restart do giới hạn bộ nhớ.

Không phải mọi lần heap tăng đều là rò rỉ. Cache có thể đang được làm nóng, dữ liệu đầu vào có thể tăng hoặc runtime có thể giữ vùng nhớ đã cấp phát để tái sử dụng. Điều cần xem là xu hướng qua nhiều chu kỳ, live set sau GC, giới hạn tài nguyên và hành vi của dịch vụ. Nếu heap tăng rồi ổn định, đó có thể là quá trình làm nóng bình thường; nếu live set tiếp tục tăng mà không có giới hạn hoặc lý do nghiệp vụ, cần điều tra sâu hơn.

### 2.2. Theo dõi trước, trong và sau mỗi chu kỳ

Đừng chỉ ghi một giá trị heap tại cuối bài. Với mỗi khoảng quan sát, hãy liên kết:

1. Mức tải và loại request đang chạy.
2. Allocation rate, heap, live set và mức sử dụng bộ nhớ của tiến trình/container.
3. Sự kiện GC bắt đầu/kết thúc, loại hoặc thế hệ thu gom nếu runtime cung cấp, thời lượng và CPU.
4. p95/p99 latency, throughput, tỷ lệ lỗi, timeout và số request đang chờ.
5. Số lần retry, độ sâu hàng đợi và trạng thái các dependency.
6. Các tác vụ nền hoặc thay đổi cấu hình trùng thời điểm.

Đặt cùng một trục thời gian cho metric và sự kiện giúp phát hiện tương quan. Chẳng hạn, nếu p99 tăng đúng lúc GC pause kéo dài, đó là một giả thuyết cần kiểm tra; vẫn cần loại trừ database chậm, CPU bị tranh chấp hoặc batch chạy cùng lúc trước khi quy kết nguyên nhân.

### 2.3. Phân biệt một số dạng bất thường

| Dấu hiệu | Khả năng cần xem xét | Bằng chứng bổ sung |
|---|---|---|
| Heap tăng lúc đầu rồi ổn định | Cache hoặc runtime đang làm nóng | Live set sau GC và mức sử dụng cache qua nhiều chu kỳ |
| Live set sau GC tăng đều | Đối tượng còn được tham chiếu, cache không giới hạn hoặc dữ liệu tích lũy | Heap profile, số lượng đối tượng theo loại, kích thước cache và nguồn giữ tham chiếu |
| GC chạy ngày càng dày | Allocation rate tăng hoặc heap còn ít khoảng trống | Allocation theo luồng nghiệp vụ, GC CPU và cấu hình heap |
| Pause dài làm p99 tăng | Stop-the-world pause hoặc áp lực bộ nhớ | GC event, latency theo thời điểm, runtime log và phép đo client |
| CPU cao nhưng throughput giảm | GC hoặc tác vụ nền chiếm CPU, lock contention | CPU profile, GC CPU, thread state và queue depth |
| Bộ nhớ container tăng nhưng heap ổn định | Native memory, buffer, thread stack hoặc page cache | RSS, native allocation, số thread, file descriptor và memory limit |
| OOM sau nhiều giờ | Tăng trưởng bộ nhớ, giới hạn container hoặc spike tải | Số đo trước sự cố, GC log, memory pressure và lý do restart |

Các dấu hiệu chỉ là hướng điều tra, không phải kết luận tự động. Ví dụ, pause dài có thể đến từ GC nhưng cũng có thể do safepoint, runtime coordination hoặc hệ điều hành. Cần đối chiếu log/runtime event với số đo độc lập của request.

### 2.4. Ví dụ cách đọc xu hướng GC

Giả sử trong một bài chạy 8 giờ, heap dao động từ 2,5 đến 4 GiB. Sau mỗi chu kỳ thu gom, live set ban đầu khoảng 1,4 GiB, sau đó tăng dần lên 1,8 GiB. Đồng thời allocation rate tăng trong các giờ chạy batch và p99 latency xuất hiện đỉnh ngắn.

Chỉ riêng việc heap đạt 4 GiB chưa đủ để kết luận rò rỉ. Cần xem live set có tiếp tục tăng sau khi batch kết thúc hay không, cache có giới hạn hay không, số đối tượng giữ lại thuộc loại nào, và p99 có trùng với GC pause hay thời gian truy vấn database. Nếu live set tăng qua nhiều chu kỳ cùng một workload, cần chụp profile hoặc heap snapshot ở các mốc so sánh để tìm nguồn giữ tham chiếu.

Khi chụp profile hoặc heap dump, phải ghi nhận công cụ và chi phí của nó, vì thao tác này có thể tạo tải hoặc tạm dừng runtime. Chỉ thu thập dữ liệu chuyên sâu khi cần, theo chính sách bảo vệ dữ liệu và dung lượng đã định.

## 3. Quan sát tác vụ định kỳ

### 3.1. Tác vụ nền thường bị bỏ sót trong kiểm thử ngắn

Một dịch vụ có thể có nhiều lịch chạy khác nhau:

| Nhóm tác vụ | Ví dụ | Rủi ro cần kiểm tra |
|---|---|---|
| Tác vụ theo phút/giờ | Đồng bộ trạng thái, refresh cache, kiểm tra lease | Chạy chồng lấn, drift lịch, tạo tải đột ngột |
| Tác vụ theo ngày | Báo cáo, đối soát, tổng hợp dữ liệu, cleanup | Tranh chấp tài nguyên với traffic, xử lý dữ liệu lớn |
| Tác vụ theo chu kỳ dài | Luân chuyển chứng chỉ, backup, compaction | Hết hạn, gián đoạn kết nối hoặc tăng I/O |
| Tác vụ theo sự kiện nhưng có retry | Gửi webhook, xử lý message lỗi, retry thanh toán | Retry storm, xử lý trùng hoặc backlog kéo dài |
| Tác vụ bảo trì | Log rotation, vacuum, index rebuild, dọn file tạm | I/O spike, lock, dung lượng thiếu |
| Tác vụ điều phối | Gia hạn lease, leader election, autoscaling | Nhiều node cùng nhận việc hoặc không node nào nhận |

Khi thiết kế bài chạy, lập danh sách tác vụ theo tần suất và điều kiện kích hoạt. Ghi cả lịch cấu hình lẫn lịch thực tế. Một tác vụ được cấu hình chạy mỗi giờ nhưng liên tục bắt đầu muộn hoặc chạy lâu hơn chu kỳ có thể tích lũy backlog dù không báo lỗi trực tiếp.

### 3.2. Phân biệt fixed-rate, fixed-delay và lịch cron

Các cơ chế lập lịch có hành vi khác nhau:

- **Fixed-rate:** cố gắng bắt đầu theo các mốc cách đều. Nếu một lần chạy kéo dài quá chu kỳ, runtime hoặc scheduler có thể bỏ lượt, chạy bù hoặc cho phép chồng lấn tùy cách triển khai.
- **Fixed-delay:** lần tiếp theo bắt đầu sau một khoảng trễ tính từ khi lần trước kết thúc. Nếu tác vụ kéo dài, nhịp chạy thực tế sẽ chậm lại.
- **Cron/calendar schedule:** chạy theo giờ lịch, có thể chịu ảnh hưởng múi giờ, thay đổi giờ mùa hè ở một số khu vực, ngày nghỉ hoặc lịch tháng.

Phải xác định rõ chính sách khi tác vụ chạy lâu hơn chu kỳ: bỏ lượt, gộp lượt, chạy bù hay chạy đồng thời. Không có lựa chọn đúng cho mọi hệ thống; hành vi cần khớp với yêu cầu nghiệp vụ và được kiểm thử.

Các câu hỏi cần trả lời:

- Hai lần chạy có thể chồng lấn không?
- Nếu tiến trình khởi động lại trong lúc chạy, tác vụ có được chạy lại không?
- Nếu một node mất vai trò leader, node mới có tiếp tục đúng checkpoint không?
- Lịch bị bỏ lỡ khi hệ thống ngừng hoạt động sẽ được xử lý thế nào?
- Tác vụ có idempotent hoặc có khóa chống chạy trùng không?
- Nếu dependency chậm, timeout và retry có giới hạn không?
- Thời điểm chạy được tính theo UTC hay múi giờ nghiệp vụ?

### 3.3. Đo thời gian và kết quả từng lần chạy

Mỗi lần thực thi nên có định danh và các mốc có thể đối chiếu:

| Trường bằng chứng | Ý nghĩa |
|---|---|
| Job name và job/run ID | Nhận diện loại tác vụ và một lần chạy cụ thể |
| Scheduled time | Thời điểm dự kiến theo lịch |
| Actual start/end | Thời điểm thực tế bắt đầu và kết thúc |
| Duration | Thời gian xử lý |
| Trigger/reason | Lý do chạy: lịch, retry, catch-up hoặc thao tác vận hành |
| Instance/leader | Tiến trình hoặc node thực hiện |
| Input range/checkpoint | Phạm vi dữ liệu được xử lý |
| Result and counts | Thành công/thất bại, số bản ghi đọc/ghi/bỏ qua |
| Retry/overlap | Số lần thử lại và có chạy chồng lấn hay không |
| Resource usage | CPU, memory, I/O, network và queue trong lúc chạy |

Từ các mốc này, có thể tính:

- **Schedule lag:** actual start trừ scheduled time.
- **Duration:** actual end trừ actual start.
- **Completion lag:** actual end trừ scheduled time.
- **Missed run:** lượt dự kiến không có lần thực thi tương ứng trong giới hạn cho phép.
- **Overlap:** hai lần chạy cùng loại có khoảng thời gian thực thi giao nhau.

Theo dõi phân bố và xu hướng của các giá trị trên. Một job vẫn thành công nhưng schedule lag tăng dần có thể cho thấy worker thiếu năng lực, dependency chậm hoặc retry đang chiếm chỗ.

### 3.4. Kiểm tra tính đúng đắn, không chỉ kiểm tra job kết thúc

Job báo trạng thái SUCCESS không đảm bảo dữ liệu đúng. Cần đối soát:

- Phạm vi dữ liệu dự kiến và phạm vi thực tế đã xử lý.
- Bản ghi thiếu, trùng, sai thứ tự hoặc được xử lý nhiều lần.
- Checkpoint có được cập nhật sau khi dữ liệu được ghi bền vững không.
- Retry sau timeout có tạo tác dụng phụ lặp lại không.
- Tác vụ có xử lý đúng dữ liệu đến muộn hoặc dữ liệu thay đổi trong lúc chạy không.
- Lỗi một phần có được báo riêng, có thể tiếp tục hoặc khôi phục đúng không.

Ví dụ, tác vụ gửi hóa đơn có thể hoàn tất với mã thành công nhưng một phần bản ghi đã được gửi hai lần sau khi worker restart. Dùng job ID và business key để đối soát với hệ thống đích; không chỉ dựa vào log “job completed”.

## 4. Quan sát thay đổi trạng thái của hệ thống

### 4.1. Trạng thái thay đổi ở nhiều lớp

Trong một bài chạy dài hạn, trạng thái có thể thay đổi ở cấp tiến trình, instance, cụm hoặc dependency.

| Lớp | Ví dụ chuyển trạng thái | Điều cần xác minh |
|---|---|---|
| Tiến trình/runtime | Khởi động, warm-up, GC pressure, restart | Thời gian sẵn sàng, tài nguyên sau restart và mất request |
| Ứng dụng | Cache lạnh/nóng, circuit breaker đóng/mở, retry mode | Chuyển trạng thái đúng ngưỡng và phục hồi đúng điều kiện |
| Kết nối | Connection pool cạn, reconnect, token refresh | Không tạo bão kết nối, xác thực lại hoặc retry đồng loạt |
| Điều phối | Autoscaling, rolling deployment, leader election | Traffic, lease và công việc nền được phân phối đúng |
| Hạ tầng | Node drain, failover vùng, thay đổi network route | Mức gián đoạn, dữ liệu đang xử lý và thời gian phục hồi |
| Cấu hình | Feature flag, secret/certificate rotation, thay đổi giới hạn | Thay đổi được áp dụng nhất quán và có thể rollback |

Không nên chỉ ghi “đã restart” hoặc “đã scale”. Cần ghi trạng thái trước, sự kiện kích hoạt, trạng thái sau, thời gian chuyển đổi và các điều kiện để xem là ổn định.

### 4.2. Xây dựng state timeline

Một timeline tốt đặt các sự kiện điều phối cùng metric dịch vụ trên một trục thời gian. Mỗi sự kiện nên có:

- Tên trạng thái trước và sau.
- Thời điểm bắt đầu và kết thúc chuyển đổi.
- Nguyên nhân hoặc tác nhân kích hoạt.
- Instance, vùng hoặc dependency bị ảnh hưởng.
- Correlation ID, deployment ID hoặc change ID nếu có.
- Kết quả mong đợi và kết quả thực tế.
- SLI trước, trong và sau chuyển đổi.

Ví dụ, khi circuit breaker chuyển từ CLOSED sang OPEN, cần ghi nhận tỷ lệ lỗi hoặc latency dependency dẫn đến chuyển đổi, số request được fallback hoặc từ chối, thời gian ở trạng thái OPEN và điều kiện chuyển sang HALF-OPEN/CLOSED. Chỉ nhìn metric “breaker open” không cho biết người dùng bị ảnh hưởng bao nhiêu.

### 4.3. Các chuyển trạng thái dễ tạo lỗi hiếm

Một số tình huống đáng đưa vào kịch bản:

- **Token hoặc chứng chỉ hết hạn:** nhiều instance cùng refresh hoặc reconnect; kiểm tra jitter, cache và thời gian gián đoạn.
- **Cache refresh:** dữ liệu cũ và mới cùng tồn tại; kiểm tra tính nhất quán, stampede và khả năng phục hồi khi refresh lỗi.
- **Connection pool:** kết nối bị stale, hết hạn hoặc database failover; kiểm tra reconnect, giới hạn tạo kết nối và retry.
- **Autoscaling:** instance mới nhận traffic trước khi warm-up xong; kiểm tra readiness, cache warm-up và phân phối tải.
- **Rolling deployment:** phiên bản cũ và mới chạy song song; kiểm tra tương thích schema, message và cấu hình.
- **Leader election/lease renewal:** node mất kết nối nhưng vẫn tiếp tục xử lý; kiểm tra fencing, quyền sở hữu và tránh hai leader cùng thực hiện tác vụ.
- **Circuit breaker:** dependency hồi phục nhưng breaker không đóng lại hoặc probe phục hồi tạo thêm tải.
- **Clock drift hoặc lịch:** các node chạy job lệch thời điểm; kiểm tra nguồn đồng hồ, múi giờ và cách xử lý sự kiện đến muộn.

Với từng tình huống, xác định trước trạng thái hợp lệ, thời gian chuyển đổi tối đa, request có thể thất bại, dữ liệu cần đối soát và tiêu chí dừng thử nghiệm.

## 5. Thiết kế một bài kiểm thử chạy dài hạn

### Bước 1: Liệt kê chu kỳ cần bao phủ

Lập bảng các sự kiện có thời gian hoặc điều kiện kích hoạt:

| Sự kiện | Chu kỳ hoặc điều kiện | Bằng chứng cần thu |
|---|---|---|
| GC | Theo allocation và áp lực bộ nhớ | Heap, live set, GC count/pause, latency |
| Cache refresh | Theo TTL hoặc lịch | Thời điểm refresh, cache hit/miss, dữ liệu cũ/mới |
| Batch đối soát | Theo giờ/ngày | Job duration, schedule lag, số bản ghi và đối soát |
| Token refresh | Trước thời điểm hết hạn | Refresh latency, lỗi xác thực, reconnect và retry |
| Log rotation | Theo dung lượng hoặc lịch | Disk usage, file descriptor, lỗi ghi log |
| Autoscaling | Theo ngưỡng tải | Replica count, readiness, warm-up và phân bố request |
| Backup/compaction | Theo lịch hoặc ngưỡng dữ liệu | I/O, lock, thời gian hoàn tất và khả năng restore |

Chọn thời lượng đủ để đi qua các chu kỳ quan trọng nhiều lần nếu có thể. Nếu có job theo ngày, một bài chạy 2 giờ không thể chứng minh hành vi của job đó. Nếu sự kiện phụ thuộc token có thời hạn 12 giờ, bài chạy cần bao phủ thời điểm refresh hoặc dùng cơ chế mô phỏng thời gian đã được xác minh, đồng thời ghi rõ khác biệt so với thời gian thực.

### Bước 2: Xác định tải nền và tải biến thiên

Tạo workload đại diện cho hoạt động bình thường, đỉnh tải, tải thấp và các thời điểm batch chạy. Nêu rõ phân bố đọc/ghi, kích thước payload, concurrency, tốc độ tăng/giảm và thời gian giữ tải. Nếu chỉ chạy tải cố định, có thể bỏ lỡ lỗi khi chuyển từ idle sang burst hoặc khi batch cạnh tranh với traffic trực tuyến.

### Bước 3: Chốt SLI/SLO và tiêu chí trạng thái

Chọn các chỉ số dịch vụ như tỷ lệ thành công, p95/p99 latency, throughput, queue depth và tính đúng đắn dữ liệu. Bổ sung chỉ số runtime như live set, allocation rate, GC pause và resource pressure; chỉ số tác vụ như schedule lag, duration, missed run, overlap; và chỉ số điều phối như instance count, readiness, restart, leader và breaker state.

Xác định ngưỡng trước khi chạy. Ví dụ: p99 không vượt ngưỡng trong cửa sổ tải, job hoàn tất trước lần chạy tiếp theo, không có overlap ngoài dự kiến, live set sau GC không tăng liên tục vượt giới hạn và dữ liệu sau batch phải đối soát đủ.

### Bước 4: Gắn sự kiện với dữ liệu đo

Đồng bộ đồng hồ giữa ứng dụng, worker, collector và máy tạo tải. Dùng timestamp thống nhất, tốt nhất có lưu cả UTC và múi giờ nghiệp vụ khi lịch phụ thuộc địa phương. Gắn job ID, instance ID, deployment ID và correlation ID để truy vấn được một sự kiện qua nhiều nguồn.

Đảm bảo event time và ingest time được phân biệt. Telemetry đến muộn không có nghĩa sự kiện xảy ra muộn. Nếu có khoảng mất dữ liệu quan sát, ghi rõ khoảng đó để tránh kết luận sai rằng hệ thống không có sự cố.

### Bước 5: Đưa vào các chuyển trạng thái có kiểm soát

Sau khi có baseline, chủ động kích hoạt một số thay đổi phù hợp với môi trường thử nghiệm: restart instance, rolling deploy, refresh credential, chuyển leader, làm chậm dependency hoặc để một job chạy lâu hơn chu kỳ. Chỉ thay đổi một yếu tố tại một lượt nếu cần tìm nguyên nhân. Ghi điều kiện dừng và cách đưa hệ thống về trạng thái an toàn.

Không cần tạo mọi sự cố trong một lượt duy nhất. Các kịch bản riêng giúp hiểu rõ nguyên nhân; một lượt kết hợp sau đó có thể kiểm tra tương tác giữa các chu kỳ nếu đã có cơ sở.

### Bước 6: Kiểm tra khả năng ổn định lại

Sau GC lớn, batch, failover hoặc deploy, kiểm tra xem latency, throughput, queue và tài nguyên có trở lại phạm vi bình thường không. Một hệ thống có thể tiếp tục trả request nhưng backlog không giảm, số retry còn cao hoặc live set tiếp tục tăng. Khi đó trạng thái phục vụ chưa thực sự ổn định.

Đối soát dữ liệu trước và sau sự kiện. Với giao dịch đang chạy, phân loại rõ giao dịch đã xác nhận, chưa xác nhận và đang xử lý tại thời điểm chuyển trạng thái. Xác minh idempotency, checkpoint và khả năng tiếp tục sau restart.

### Bước 7: Kết thúc và phân tích xu hướng

Không chỉ lấy snapshot cuối cùng. So sánh các cửa sổ đầu, giữa và cuối bài; xem xu hướng live set, schedule lag, job duration, queue depth, latency và tỷ lệ lỗi. Đánh dấu các sự kiện đã kích hoạt và kiểm tra xem tác động có lặp lại theo chu kỳ hay tăng dần theo thời gian.

## 6. Ví dụ: dịch vụ xử lý đơn hàng chạy liên tục 24 giờ

Giả sử một dịch vụ xử lý đơn hàng cần chạy liên tục qua một chu kỳ ngày. Kịch bản sử dụng tải trực tuyến biến thiên, batch đối soát mỗi giờ, refresh token trước khi hết hạn, cache refresh định kỳ và một lần rolling deployment có kiểm soát.

Các câu hỏi kiểm thử:

1. Live set sau GC có ổn định sau giai đoạn warm-up hay tiếp tục tăng trong 24 giờ?
2. GC pause có làm p99 vượt SLO trong giờ cao điểm không?
3. Batch đối soát có hoàn tất trước lần chạy tiếp theo và không chạy chồng lấn không?
4. Khi token refresh, tỷ lệ lỗi xác thực và số kết nối mới có tăng đột biến không?
5. Instance mới có chỉ nhận traffic sau khi readiness và warm-up đạt yêu cầu không?
6. Sau deploy, các giao dịch đang xử lý và batch checkpoint có được tiếp tục an toàn không?

Một bảng mốc có thể được lập như sau:

| Mốc | Hoạt động | Kiểm tra chính |
|---|---|---|
| 0–30 phút | Warm-up và tải nền | Baseline, cache, heap và throughput |
| 30 phút–4 giờ | Tải biến thiên và nhiều chu kỳ GC | Live set, GC pause, p99 và queue |
| Mỗi giờ | Batch đối soát | Schedule lag, duration, overlap và số bản ghi |
| Trước hạn token | Refresh credential | Lỗi xác thực, reconnect, retry và thời gian refresh |
| Giữa bài chạy | Rolling deployment | Readiness, traffic shift, request đang xử lý và checkpoint |
| Cuối 24 giờ | Đối soát và phân tích xu hướng | Dữ liệu, backlog, live set và SLI cuối kỳ |

Giả sử batch đầu tiên chạy 8 phút nhưng đến cuối bài chạy mất 17 phút, trong khi lịch vẫn là mỗi 15 phút. Đây là dấu hiệu có nguy cơ chồng lấn hoặc backlog tăng. Cần kiểm tra lượng dữ liệu mỗi lượt, thời gian truy vấn, tài nguyên cạnh tranh và chính sách scheduler. Job có trạng thái thành công không đủ để chứng minh hệ thống đáp ứng lịch nếu lần sau bắt đầu trước khi lần trước kết thúc.

Giả sử p99 tăng trong một số đỉnh trùng với GC pause và batch. Cần so sánh các lượt có batch và không có batch, kiểm tra GC event, CPU và I/O. Nếu hai yếu tố cùng xảy ra, có thể cần tách kịch bản để định lượng ảnh hưởng, sau đó chạy một lượt kết hợp để xác minh tương tác. Không kết luận GC là nguyên nhân chỉ vì hai biểu đồ cùng tăng.

Cuối cùng, đối soát số đơn hàng được tạo, cập nhật và hoàn tất với nguồn dữ liệu có thẩm quyền. Nếu deploy hoặc restart làm một batch được chạy lại, xác minh không có đơn hàng hoặc tác vụ thanh toán bị xử lý trùng.

## 7. Phân tích nguyên nhân từ chuỗi sự kiện

Khi phát hiện bất thường, nên dựng timeline theo thứ tự:

1. SLI bắt đầu lệch khỏi baseline.
2. Metric runtime hoặc tác vụ nền thay đổi.
3. Sự kiện trạng thái xảy ra.
4. Hàng đợi, retry hoặc dependency phản ứng.
5. Dịch vụ phục hồi hoặc tiếp tục suy giảm.
6. Dữ liệu nghiệp vụ được đối soát.

Ví dụ: p99 tăng lúc 02:00. Timeline cho thấy batch bắt đầu lúc 01:58, allocation rate tăng lúc 01:59, GC pause xuất hiện lúc 02:00, queue depth tăng lúc 02:01 và batch kết thúc lúc 02:12. Đây là chuỗi bằng chứng hữu ích để kiểm tra giả thuyết batch làm tăng allocation và cạnh tranh CPU. Cần tiếp tục so sánh lượt chạy không có batch hoặc với kích thước batch khác để xác định quan hệ nhân quả.

Nếu p99 tăng đúng lúc rolling deployment, hãy kiểm tra readiness, tỷ lệ traffic vào instance mới, cache warm-up, kết nối và phiên bản schema. Nếu p99 tăng sau token refresh, kiểm tra số lần refresh đồng thời, lỗi xác thực, reconnect và retry. Timeline giúp thu hẹp giả thuyết, còn thử nghiệm đối chứng giúp xác nhận.

## 8. Các sai lầm thường gặp

- **Chạy chưa đủ một chu kỳ:** bài test kết thúc trước khi batch, rotation hoặc token refresh xảy ra nên bỏ qua lỗi theo lịch.
- **Chỉ xem CPU và memory trung bình:** đỉnh ngắn của GC pause hoặc p99 latency bị làm phẳng trong trung bình.
- **Chỉ nhìn heap cuối bài:** không thấy live set sau từng GC và xu hướng tăng trưởng.
- **Tắt tác vụ nền để bài chạy dễ ổn định:** vô tình loại bỏ hành vi cần xác minh của môi trường thực tế.
- **Không ghi lịch thực tế:** không phát hiện schedule lag, missed run hoặc overlap.
- **Không kiểm tra dữ liệu sau job:** job có thể báo thành công nhưng bỏ sót hoặc xử lý trùng bản ghi.
- **Không liên kết event và metric:** thiếu timestamp, ID hoặc đồng hồ lệch khiến không xác định được sự kiện nào đi trước.
- **Restart để xóa triệu chứng:** bộ nhớ hoặc backlog trở lại bình thường nhưng nguyên nhân tích lũy vẫn tồn tại.
- **Kết luận từ tương quan:** GC, batch và latency cùng tăng chưa chứng minh yếu tố nào gây ra yếu tố nào.
- **Bỏ qua giai đoạn phục hồi:** request đã thành công trở lại nhưng queue, retry hoặc dữ liệu chưa hội tụ.

## 9. Checklist cho báo cáo chạy dài hạn

| Nhóm | Nội dung cần xác nhận |
|---|---|
| Phạm vi | Phiên bản, cấu hình, môi trường, tải, thời lượng và các chu kỳ đã bao phủ |
| GC/runtime | Allocation rate, heap, live set sau GC, pause, GC CPU, OOM và memory pressure |
| Tác vụ định kỳ | Lịch dự kiến/thực tế, start/end, duration, schedule lag, missed run, overlap và retry |
| Tính đúng đắn của job | Input range, checkpoint, số bản ghi đọc/ghi, lỗi một phần, trùng/thiếu và đối soát |
| Trạng thái | Restart, deployment, autoscaling, leader, token, connection pool, breaker và cache |
| SLI dịch vụ | Tỷ lệ thành công, p95/p99, throughput, queue depth và SLO theo cửa sổ |
| Timeline | Timestamp đồng bộ, event time, ingest time, job ID, instance ID và change ID |
| Phục hồi | Thời điểm trở lại tiêu chí phục vụ, backlog đã giảm, retry ổn định và dữ liệu hội tụ |
| Giới hạn | Chu kỳ chưa được bao phủ, telemetry thiếu, tác vụ bị bỏ qua hoặc môi trường khác production |

## 10. Mẫu kết luận

**Phạm vi chạy:** [phiên bản, môi trường, tải, thời lượng và các chu kỳ đã đi qua].

**GC/runtime:** [allocation rate, heap, live set sau GC, tần suất và pause, xu hướng tài nguyên].

**Tác vụ định kỳ:** [job, lịch dự kiến/thực tế, schedule lag, duration, missed run, overlap và kết quả đối soát].

**Thay đổi trạng thái:** [sự kiện, trạng thái trước/sau, thời gian chuyển đổi, SLI trong quá trình và kết quả].

**Kết quả dịch vụ:** [SLI/SLO, lỗi, throughput, backlog và tính đúng đắn dữ liệu].

**Kết luận được hỗ trợ:** [hành vi đã xác minh qua những chu kỳ và điều kiện nào].

**Giới hạn và bước tiếp theo:** [chu kỳ chưa chạy, bằng chứng thiếu, giả thuyết cần kiểm tra hoặc lượt thử đối chứng].

Kết luận cần nêu rõ số chu kỳ thực tế đã quan sát. “Không có lỗi trong 24 giờ” không có nhiều ý nghĩa nếu tác vụ quan trọng chạy mỗi tuần hoặc token có thời hạn dài hơn một ngày. Nếu chưa thể chờ đủ chu kỳ, hãy ghi rõ phạm vi và bổ sung một kịch bản mô phỏng thời gian đã được xác minh.

## 11. Ghi nhớ

Độ tin cậy dài hạn phụ thuộc vào xu hướng và các sự kiện xảy ra theo thời gian. Quan sát GC giúp phát hiện áp lực bộ nhớ, pause và tăng trưởng live set; quan sát tác vụ định kỳ giúp tìm schedule lag, chạy chồng lấn, retry và sai lệch dữ liệu; quan sát thay đổi trạng thái giúp xác minh warm-up, refresh, restart, deployment, autoscaling và failover.

Một bài chạy dài hạn có giá trị phải bao phủ các chu kỳ liên quan, đồng bộ sự kiện với metric, kiểm tra dữ liệu sau mỗi chuyển trạng thái và xác nhận dịch vụ thực sự ổn định trở lại. Báo cáo nên trình bày xu hướng qua nhiều chu kỳ, những giới hạn còn lại và bằng chứng cụ thể hỗ trợ kết luận SLI/SLO cũng như khả năng phục hồi của dịch vụ.
