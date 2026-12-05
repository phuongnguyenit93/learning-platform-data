# Chọn timeout từ phân bố độ trễ và mục tiêu dịch vụ

## 1. Vì sao timeout phải dựa trên số đo?

Timeout quyết định một thao tác được phép chờ hoặc chạy trong bao lâu trước khi ứng dụng coi nó đã quá hạn. Trong runtime, thao tác đó có thể là chờ queue, lấy connection từ pool, thiết lập socket, gọi dịch vụ từ xa, chạy truy vấn database, đọc file hoặc chờ khóa.

Đặt timeout quá ngắn làm các thao tác hợp lệ bị hủy khi hệ thống có dao động bình thường. Người dùng nhìn thấy lỗi dù dịch vụ vẫn có khả năng hoàn thành. Nếu ứng dụng retry ngay, số request tăng lên đúng lúc hệ thống đang chậm, khiến tình trạng quá tải nặng hơn.

Đặt timeout quá dài khiến request giữ thread, virtual thread, connection, socket, buffer, transaction và object context lâu hơn cần thiết. Khi downstream bị treo, tài nguyên tích lũy trong hàng đợi và pool có thể làm cạn năng lực phục vụ của cả ứng dụng.

Vì vậy, timeout cần được chọn từ ba nhóm thông tin:

1. **Phân bố độ trễ thực tế** của thao tác trong điều kiện tải đại diện.
2. **Mục tiêu dịch vụ** như latency SLO, tỷ lệ lỗi cho phép và thời gian tối đa người gọi chấp nhận.
3. **Ngân sách tài nguyên và thời gian tổng** của request, bao gồm queueing, cleanup và các bước downstream.

Không có một giá trị timeout đúng cho mọi endpoint hoặc mọi dependency. Một thao tác đọc cache trong cùng vùng mạng có phân bố khác với truy vấn báo cáo lớn hoặc lời gọi dịch vụ bên ngoài. Cần phân loại workload, đo đúng phân bố và kiểm tra quyết định bằng tải thực tế.

## 2. Phân biệt timeout, deadline và budget

Ba khái niệm thường bị dùng lẫn nhau nhưng có phạm vi khác nhau.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Timeout | Khoảng thời gian tối đa một thao tác được phép chờ/chạy | Chờ lấy connection tối đa 80 ms |
| Deadline | Thời điểm tuyệt đối muộn nhất request còn được phép hoàn tất | Request phải kết thúc trước thời điểm T |
| Remaining budget | Thời gian còn lại tới deadline tại thời điểm hiện tại | Còn 240 ms cho lời gọi downstream và cleanup |

Timeout thường bắt đầu khi một thao tác cụ thể được gọi. Nếu mỗi tầng tự đặt lại timeout đầy đủ, tổng thời gian request có thể lớn hơn nhiều so với dự kiến.

Deadline được tạo một lần ở biên request và truyền qua các tầng. Mỗi tầng tính thời gian còn lại rồi đặt giới hạn nhỏ hơn hoặc bằng phần ngân sách còn lại.

Ví dụ, request có deadline 900 ms. Sau khi chờ queue 100 ms và lấy connection 80 ms, phần còn lại chỉ còn 720 ms. Không được bắt đầu lời gọi database với timeout mới 900 ms.

Một timeout chỉ giới hạn việc chờ ở API tương ứng. Nó không nhất thiết dừng công việc phía server, rollback transaction, giải phóng buffer hoặc hủy task bất đồng bộ. Cancellation và cleanup cần được thiết kế riêng, theo đúng hợp đồng của thư viện.

## 3. Đọc phân bố độ trễ thay vì chỉ nhìn giá trị trung bình

### 3.1. Trung bình không mô tả được tail latency

Giả sử một API có 10.000 request trong một khoảng đo:

- Phần lớn hoàn thành trong 40 ms.
- Một nhóm nhỏ mất 250 ms.
- Một số ít mất 1.200 ms vì chờ lock hoặc downstream.

Giá trị trung bình có thể vẫn trông chấp nhận được, trong khi một phần người dùng gặp độ trễ rất cao. Timeout dựa trên average dễ đặt quá thấp cho tail hoặc quá cao để bảo vệ tài nguyên.

Các percentile thường được dùng:

| Percentile | Cách hiểu |
|---|---|
| p50 | Một nửa request hoàn thành nhanh hơn hoặc bằng giá trị này |
| p90 | Khoảng 90% request nhanh hơn hoặc bằng giá trị này |
| p95 | Khoảng 95% request nhanh hơn hoặc bằng giá trị này |
| p99 | Khoảng 99% request nhanh hơn hoặc bằng giá trị này |
| p99.9 | Khoảng 99,9% request nhanh hơn hoặc bằng giá trị này |

Ví dụ p99 bằng 180 ms nghĩa là khoảng 99% mẫu có latency không vượt 180 ms trong cửa sổ đo. Khoảng 1% còn lại chậm hơn hoặc bị kiểm duyệt bởi timeout.

### 3.2. Tail latency ảnh hưởng tới request tổng hợp

Một request có thể gọi nhiều dependency. Nếu một request cần tất cả các lời gọi con hoàn thành, chỉ một dependency chậm cũng có thể kéo dài toàn bộ request.

Giả sử một request gọi song song 20 dependency. Nếu mỗi dependency có xác suất 0,1% vượt ngưỡng, xác suất có ít nhất một dependency vượt ngưỡng, trong giả định độc lập, xấp xỉ:

\[
1-(1-0,001)^{20} \approx 1,98\%
\]

Trong thực tế các latency có thể tương quan vì cùng chịu tải, mạng hoặc database. Công thức chỉ minh họa hiệu ứng fan-out. Khi có nhiều lời gọi con, không thể chọn timeout cho từng lời gọi như thể chúng hoạt động độc lập rồi kỳ vọng latency tổng vẫn giữ cùng percentile.

Có thể phân bổ false-timeout budget giữa các lời gọi con. Một quy tắc bảo thủ là tổng xác suất vượt ngưỡng của các bước không nên vượt ngân sách đã dành cho request tổng; phép cộng xác suất là cận trên theo union bound. Sau đó phải xác nhận bằng phân bố end-to-end thực tế.

### 3.3. Percentile cần đủ mẫu và đúng cửa sổ

Percentile ở tail cần nhiều mẫu để ổn định. Với 1.000 mẫu, p99.9 chỉ tương ứng khoảng một mẫu ở phần đuôi, nên giá trị ước lượng rất nhạy với từng request. Cần đủ mẫu, cửa sổ đo phù hợp và theo dõi biến động qua nhiều khoảng thời gian.

Không nên:

- Lấy p99 của từng instance rồi tính trung bình để đại diện cho p99 toàn hệ thống.
- Trộn request đọc nhỏ với request báo cáo lớn.
- Trộn latency giữa các vùng mạng hoặc loại tenant có hành vi khác nhau.
- Dùng một cửa sổ quá dài khiến sự cố mới bị che bởi dữ liệu cũ.
- Dùng một cửa sổ quá ngắn khiến percentile dao động mạnh.

Ưu tiên histogram hoặc sketch có thể tổng hợp đúng cách giữa instance, sau đó tính percentile từ phân bố hợp nhất. Theo dõi cả cửa sổ ngắn để phát hiện thay đổi và cửa sổ dài hơn để thấy xu hướng.

### 3.4. Timeout làm sai lệch dữ liệu latency nếu không ghi nhận đúng

Một request bị timeout ở 300 ms có latency thực chưa biết. Nó có thể đã hoàn thành ở 310 ms hoặc đã treo nhiều giây. Nếu bỏ các request timeout khỏi histogram, phân bố latency thành công sẽ có vẻ nhanh hơn thực tế.

Ghi nhận riêng:

- Latency của thao tác hoàn tất.
- Số request timeout và ngưỡng timeout tại thời điểm đó.
- Số request bị hủy bởi caller.
- Số request bị từ chối trước khi thực thi.
- Thời gian từ lúc phát cancellation tới lúc công việc thực sự kết thúc.

Timeout là một quan sát bị kiểm duyệt ở ngưỡng, không phải một mẫu hoàn thành đúng bằng ngưỡng. Đừng đưa mọi timeout vào histogram như thể thao tác đã hoàn thành chính xác tại thời điểm timeout mà không đánh dấu khác biệt.

## 4. Xác định mục tiêu dịch vụ trước khi chọn timeout

### 4.1. Latency SLO và timeout không phải cùng một ngưỡng

Latency SLO quy định tỷ lệ request cần hoàn thành trong một khoảng thời gian. Timeout là giới hạn để ngừng chờ hoặc ngừng thực thi một thao tác.

Ví dụ:

- SLO: 99,9% request thành công phải hoàn tất trong 300 ms.
- Request timeout: 700 ms.

Một request mất 450 ms vẫn có thể hoàn thành trước timeout, nhưng nó không đạt mục tiêu latency 300 ms. Timeout 700 ms bảo vệ tài nguyên khỏi việc chờ quá lâu; nó không làm cho request 450 ms trở thành đạt SLO.

Ngược lại, nếu đặt timeout 100 ms trong khi phân bố bình thường có p99 là 180 ms, nhiều request hợp lệ có thể bị hủy. Tỷ lệ timeout có thể tự tiêu thụ error budget của dịch vụ.

Hãy theo dõi riêng:

- Tỷ lệ request thành công trong latency SLO.
- Tỷ lệ request thất bại do lỗi nghiệp vụ hoặc hệ thống.
- Tỷ lệ timeout do client, server hoặc dependency.
- Tỷ lệ bị từ chối do overload.
- Tỷ lệ cancellation do caller không còn chờ.

### 4.2. Error budget giúp quyết định false timeout

Nếu SLO cho phép tối đa một tỷ lệ nhỏ request thất bại hoặc chậm, các timeout giả do cấu hình quá ngắn cũng tiêu thụ ngân sách đó.

Giả sử một dependency khỏe có p99.9 là 220 ms. Nếu timeout được đặt ở 150 ms, phần tail hợp lệ của dependency sẽ bị cắt thường xuyên. Điều đó có thể làm tăng lỗi ở tầng gọi dù dependency không thực sự hỏng.

Mục tiêu chọn timeout không phải là loại bỏ mọi tail. Mục tiêu là cân bằng:

- Chờ đủ lâu để các request khỏe có thể hoàn tất.
- Dừng đủ sớm để bảo vệ tài nguyên khi dependency thực sự bất thường.
- Không vượt deadline end-to-end.
- Giữ tỷ lệ false timeout trong phần error budget đã dành cho nó.

### 4.3. Phân loại theo loại thao tác

Không nên dùng chung một timeout cho mọi endpoint. Phân nhóm theo:

- Đọc/ghi nhỏ và thao tác báo cáo.
- Request tương tác và tác vụ nền.
- Lời gọi nội bộ và lời gọi qua Internet.
- Query có index và query scan lớn.
- Thao tác có thể retry và thao tác không idempotent.
- Tác vụ cần phản hồi nhanh và tác vụ có thể chạy lâu theo hợp đồng.

Một API có nhiều loại request nên dùng timeout theo lớp nghiệp vụ hoặc operation class. Không phân loại quá chi tiết đến mức cấu hình trở nên khó quản lý.

## 5. Thu thập dữ liệu đúng trước khi đặt timeout

### 5.1. Đo từ điểm bắt đầu tới điểm kết thúc phù hợp

Định nghĩa latency rõ ràng. Ví dụ:

- Request latency: từ lúc server nhận request tới khi response hoàn tất.
- Queue wait: từ lúc enqueue tới khi worker bắt đầu xử lý.
- Pool acquisition: từ lúc yêu cầu connection tới khi nhận được connection.
- Connect latency: từ lúc bắt đầu thiết lập kết nối tới khi socket sẵn sàng.
- Query latency: từ lúc execute bắt đầu tới khi driver trả kết quả.
- Cleanup latency: từ lúc bắt đầu hủy tới khi tài nguyên được giải phóng hoặc trả về pool.

Không cộng các metric nếu chúng chồng lấn thời gian. Ví dụ query latency có thể đã bao gồm thời gian chờ server xử lý nhưng không bao gồm thời gian chờ lấy connection. Cần thống nhất điểm đo và quan hệ giữa các span.

### 5.2. Thu thập dưới tải đại diện

Latency ở môi trường nhàn rỗi không đủ để chọn timeout production. Cần quan sát:

- Tải bình thường và peak.
- Payload nhỏ, trung bình và lớn.
- Concurrency cao.
- Cache hit và cache miss.
- Downstream chậm hoặc đang phục hồi.
- Queue gần đầy.
- Connection pool gần cạn.
- GC pause và CPU throttling của container.

Đo cả các trạng thái khỏe và các trạng thái suy giảm có thể chấp nhận. Không lấy một sự cố hiếm làm baseline cho mọi request, nhưng cũng không bỏ qua tail thường xuyên xuất hiện dưới peak load.

### 5.3. Tách phân bố theo dependency và request class

Một timeout của database không nên được chọn từ latency tổng của API nếu API còn thực hiện nhiều bước khác. Hãy đo riêng dependency và tổng request.

Nếu một endpoint có nhiều query khác nhau, đo theo query class hoặc operation name. Một query đọc khóa chính và một query tổng hợp lớn có thể có phân bố rất khác.

Dùng metric label có cardinality giới hạn. Không tạo label theo request ID hoặc tham số truy vấn không giới hạn. Dùng trace và log correlation để điều tra request riêng lẻ.

### 5.4. Theo dõi cả latency và saturation

Latency tăng thường đi cùng một hoặc nhiều dấu hiệu saturation:

- CPU gần hết quota hoặc bị throttling.
- Thread pool queue tăng.
- Connection pool active chạm maximum.
- Pool pending/waiters tăng.
- Buffer hoặc byte budget gần đầy.
- Lock contention hoặc I/O wait tăng.
- GC pause hoặc allocation pressure tăng.

Một timeout chỉ dựa trên latency mà không xem saturation có thể che giấu nguyên nhân. Khi pool đã đầy, tăng timeout chờ pool thường chỉ giữ thêm request trong hàng đợi và làm cạn bộ nhớ.

## 6. Phân rã deadline end-to-end

### 6.1. Ngân sách tổng của request

Một request có thể tiêu thụ thời gian ở nhiều giai đoạn:

\[
T_{\text{total}} =
T_{\text{queue}} +
T_{\text{acquire}} +
T_{\text{connect}} +
T_{\text{dependency}} +
T_{\text{process}} +
T_{\text{response}} +
T_{\text{cleanup}}
\]

Đây là mô hình phân rã; một số giai đoạn có thể chồng lấn nếu xử lý song song. Khi có overlap, phải dùng trace để tránh cộng trùng.

Deadline tổng phải phù hợp với thời gian người gọi chấp nhận. Các giai đoạn con chia sẻ cùng ngân sách; không được đặt mỗi giai đoạn một timeout độc lập rồi cộng dồn vượt deadline.

### 6.2. Ví dụ chia ngân sách

Một endpoint có deadline 800 ms. Sau khi đo và thử tải, nhóm thiết kế ngân sách minh họa:

| Giai đoạn | Ngân sách |
|---|---:|
| Chờ worker/queue | 40 ms |
| Lấy connection từ pool | 50 ms |
| Connect và TLS nếu cần | 100 ms |
| Xử lý dependency | 350 ms |
| Xử lý nghiệp vụ | 100 ms |
| Tạo response và ghi log | 60 ms |
| Cleanup và dự phòng | 100 ms |
| **Tổng** | **800 ms** |

Các con số là ví dụ để minh họa cách phân bổ. Nếu kết nối đã được tái sử dụng, connect/TLS có thể không xảy ra trong mỗi request. Nếu thao tác cần nhiều dependency, phải chia 350 ms theo fan-out và mức độ song song.

Dành riêng phần cleanup để rollback, đóng stream, trả connection, release buffer và ghi nhận kết quả. Nếu dùng hết deadline cho câu lệnh rồi không còn thời gian cleanup, tài nguyên có thể bị giữ lâu sau khi caller đã bỏ đi.

### 6.3. Timeout của từng bước phải nhỏ hơn remaining budget

Tại mỗi bước, tính thời gian còn lại:

\[
T_{\text{remaining}} =
T_{\text{deadline}} - T_{\text{now}}
\]

Giới hạn thực thi bước tiếp theo:

\[
T_{\text{step}} =
\min(T_{\text{configured}},\
T_{\text{remaining}}-T_{\text{cleanup reserve}})
\]

Nếu thời gian còn lại không đủ để thực hiện bước và cleanup, không bắt đầu bước mới. Trả lỗi deadline exceeded hoặc overload theo hợp đồng API.

### 6.4. Deadline phải được truyền qua ranh giới dịch vụ

Khi service A gọi B, B gọi C, mỗi tầng nên nhận deadline hoặc remaining budget đã được tính từ deadline gốc. Không để B nhận request rồi tự bắt đầu một timeout đầy đủ mới.

Có thể truyền deadline qua metadata của RPC hoặc một header nội bộ có định dạng chuẩn. Cần:

- Dùng clock monotonic cho tính toán bên trong một process.
- Nếu truyền thời điểm tuyệt đối qua mạng, xử lý sai lệch clock và ưu tiên truyền thời lượng còn lại hoặc deadline theo giao thức chuẩn.
- Không tin deadline do client bên ngoài gửi mà không xác thực và giới hạn.
- Giới hạn deadline tối đa mà service chấp nhận.
- Trừ thời gian xử lý và cleanup trước khi gọi dependency tiếp theo.

## 7. Chọn timeout từ percentile và false-timeout budget

### 7.1. Chọn percentile phù hợp với mức chịu lỗi

Một cách bắt đầu là chọn percentile latency của dependency khỏe tương ứng với tỷ lệ false timeout mà hệ thống có thể chấp nhận, sau đó cộng biên dự phòng nhỏ được xác minh bằng thử nghiệm:

\[
T_{\text{candidate}} =
P_{1-\epsilon}(L_{\text{healthy}}) + M
\]

Trong đó:

- \(P_{1-\epsilon}\) là percentile tương ứng với tỷ lệ tail \(\epsilon\) được phép.
- \(L_{\text{healthy}}\) là phân bố latency khi dependency hoạt động trong điều kiện tải đại diện.
- \(M\) là biên cho dao động mạng, scheduling và sai số đo.

Không có quy tắc rằng mọi dependency đều phải dùng p99 hoặc p99.9. Chọn \(\epsilon\) dựa trên error budget, số dependency trong fan-out và mục tiêu end-to-end. Biên M phải dựa trên số đo; không cộng một tỷ lệ tùy ý cho mọi dịch vụ.

### 7.2. Giới hạn bởi deadline của caller

Dù percentile dependency cho ra timeout lớn, thao tác vẫn không được vượt remaining budget của caller:

\[
T_{\text{effective}} =
\min(T_{\text{candidate}},\
T_{\text{remaining}}-T_{\text{cleanup}})
\]

Nếu deadline còn 120 ms nhưng dependency p99.9 là 250 ms, không thể chờ 250 ms. Hãy quyết định sớm: dùng cache/fallback, bỏ qua bước không thiết yếu, trả lỗi có kiểm soát hoặc từ chối request.

### 7.3. Phân bổ false-timeout budget cho nhiều bước

Nếu request có nhiều bước bắt buộc, mỗi bước có thể tạo false timeout. Có thể phân bổ một phần ngân sách cho từng bước sao cho tổng xác suất timeout giả không vượt mục tiêu tổng. Union bound cho một cận bảo thủ:

\[
P(\text{ít nhất một bước timeout giả})
\le \sum_i \epsilon_i
\]

Nếu có 10 bước và mỗi bước được phép timeout giả 0,1%, cận trên tổng là 1%, cao hơn nhiều so với 0,1% của một bước đơn lẻ.

Đây là lý do phải đo end-to-end sau khi đặt timeout từng dependency. Phân bố của các bước có thể tương quan, nên công thức phân bổ là công cụ lập ngân sách chứ không thay thế kiểm chứng thực tế.

### 7.4. Tránh chọn timeout từ percentile khi hệ thống đang quá tải

Nếu lấy p99 trong lúc pool đã cạn hoặc CPU đang throttling, timeout có thể bị đẩy lên rất cao. Điều đó làm cấu hình thích nghi theo sự cố và giữ request lâu hơn, khiến saturation nặng thêm.

Phân tích latency theo trạng thái:

- Baseline khỏe.
- Tải bình thường.
- Peak load nằm trong capacity đã cam kết.
- Overload hoặc downstream failure.

Timeout bảo vệ hệ thống khi vượt capacity; nó không nên tự tăng vô hạn để theo kịp trạng thái quá tải. Dùng backpressure, admission control và circuit breaker cho trạng thái suy giảm.

## 8. Chọn timeout theo từng lớp tài nguyên

### 8.1. Queue wait timeout

Thời gian chờ trong queue là một phần của latency tổng. Nếu request đã dùng gần hết deadline khi còn trong queue, không nên bắt đầu công việc tốn CPU hoặc connection.

Khi dequeue, kiểm tra deadline. Nếu đã hết hạn, loại bỏ task và giải phóng payload/lease của task. Queue phải có giới hạn số phần tử và byte; timeout không thay thế capacity limit.

### 8.2. Connection pool acquisition timeout

Timeout lấy connection phải ngắn hơn remaining request budget. Nếu pool thường xuyên hết connection, tăng acquisition timeout có thể làm nhiều request chờ hơn và giữ thêm context trong heap.

Theo dõi:

- Acquisition latency p50/p95/p99.
- Active và idle connection.
- Pending/waiters.
- Acquisition timeout rate.
- Connection usage duration.
- Thời gian giữ connection sau khi request bị hủy.

Nếu pending tăng liên tục, tìm nguyên nhân connection bị giữ lâu, query chậm hoặc pool nhỏ so với năng lực database. Không tăng pool maximum một cách máy móc vì database cũng có giới hạn connection và CPU.

### 8.3. Connect và TLS timeout

Connect timeout giới hạn thời gian thiết lập kết nối TCP. TLS handshake timeout giới hạn thời gian hoàn tất thương lượng bảo mật. Hai thao tác này khác với read/response timeout sau khi kết nối đã thiết lập.

Nếu client dùng connection reuse, connect/TLS không xảy ra ở mọi request. Theo dõi riêng số kết nối mới và latency handshake để không quy toàn bộ request latency cho server xử lý.

### 8.4. Read/response timeout

Read timeout thường giới hạn khoảng thời gian client chờ dữ liệu hoặc phản hồi từ peer theo semantics của client library. Một số API dùng timeout cho toàn bộ response; một số dùng timeout cho từng lần đọc hoặc khoảng im lặng giữa hai lần đọc.

Đọc tài liệu client để biết chính xác. Một stream liên tục gửi từng chunk nhỏ có thể không bao giờ chạm read-idle timeout dù tổng thời gian vượt deadline. Khi cần giới hạn tổng thời gian stream, dùng deadline tổng riêng.

### 8.5. Write timeout

Write timeout giới hạn việc gửi dữ liệu bị chặn khi socket hoặc downstream không nhận đủ nhanh. Nó không giống response timeout. Nếu ghi một payload lớn, write timeout và giới hạn kích thước/buffer phải phối hợp để không giữ một lượng lớn dữ liệu trong lúc peer đọc chậm.

### 8.6. Query, lock và transaction timeout

Database có thể có các giới hạn riêng cho:

- Thời gian thực thi statement.
- Thời gian chờ lock.
- Thời gian transaction mở.
- Thời gian chờ kết nối hoặc network response.

Không dùng một query timeout để thay thế mọi giới hạn. Một câu lệnh có thể chờ lock phần lớn thời gian; lock timeout giúp phát hiện loại nghẽn đó rõ hơn. Transaction timeout cần bảo vệ connection và lock khỏi bị giữ lâu.

Sau timeout, phải xử lý cancellation, rollback và connection cleanup theo driver/database. Timeout ở client không chứng minh truy vấn server đã dừng.

### 8.7. Timeout cho tác vụ CPU-bound

Socket timeout không giới hạn một vòng lặp CPU chạy lâu. Với tác vụ tính toán, cần deadline check tại các điểm an toàn, giới hạn kích thước input, giới hạn số vòng lặp hoặc dùng cancellation token/interruption mà code có hợp đồng hỗ trợ.

Không thể dừng an toàn mọi đoạn code CPU-bound bằng cách interrupt thread rồi giả định nó đã giải phóng tài nguyên. Tác vụ phải hợp tác kiểm tra trạng thái hủy và kết thúc theo quy trình cleanup.

## 9. Dùng deadline monotonic trong Java

### 9.1. Vì sao không dùng wall clock để đo thời lượng?

System.currentTimeMillis() biểu diễn thời gian lịch. Đồng hồ hệ thống có thể được điều chỉnh bởi đồng bộ thời gian hoặc quản trị hệ thống, khiến phép trừ thời gian không còn phản ánh chính xác khoảng chờ.

System.nanoTime() phù hợp để đo khoảng thời gian trong cùng JVM. Giá trị của nó không phải timestamp có ý nghĩa bên ngoài process; chỉ dùng phép trừ giữa các lần đọc trong cùng tiến trình.

### 9.2. Tạo deadline một lần

Ví dụ helper đơn giản cho một request:

    import java.time.Duration;

    final class DeadlineExceededException extends RuntimeException {}

    final class Deadline {
        private final long deadlineNanos;

        Deadline(Duration budget) {
            if (budget.isNegative() || budget.isZero()) {
                throw new IllegalArgumentException("budget");
            }
            this.deadlineNanos =
                System.nanoTime() + budget.toNanos();
        }

        long remainingNanos() {
            return deadlineNanos - System.nanoTime();
        }

        Duration remaining() {
            return Duration.ofNanos(
                Math.max(0, remainingNanos())
            );
        }

        void throwIfExpired() {
            if (remainingNanos() <= 0) {
                throw new DeadlineExceededException();
            }
        }
    }

Ví dụ giả định budget nhỏ hơn giới hạn biểu diễn của nanoTime và được kiểm tra trước khi chuyển sang nanosecond. Với API nhận duration từ bên ngoài, cần giới hạn giá trị tối đa và xử lý overflow khi gọi toNanos hoặc cộng vào deadline.

### 9.3. Cấp timeout cho dependency

Ví dụ một client nhận Duration timeout:

    Duration cleanupReserve = Duration.ofMillis(40);
    Duration configuredLimit = Duration.ofMillis(250);

    long remaining = deadline.remainingNanos();
    long available = remaining - cleanupReserve.toNanos();

    if (available <= 0) {
        throw new DeadlineExceededException();
    }

    long callNanos = Math.min(
        configuredLimit.toNanos(),
        available
    );

    downstreamClient.call(
        Duration.ofNanos(callNanos)
    );

Không bắt đầu lời gọi nếu không còn đủ ngân sách. Sau khi lời gọi kết thúc, tính remaining budget lại trước bước tiếp theo; đừng dùng giá trị đã tính từ đầu request.

### 9.4. Deadline qua nhiều thread và callback

Khi chuyển công việc sang executor hoặc callback, truyền đối tượng deadline hoặc một giá trị bất biến tương đương. Không tạo deadline mới trong worker.

Nếu tác vụ bị queue lâu, khi worker bắt đầu phải kiểm tra deadline trước khi lấy connection hoặc cấp phát buffer lớn. Nếu hết hạn, cleanup payload/lease rồi kết thúc task.

Với callback bất đồng bộ, cần gắn cancellation signal để khi deadline hết hạn, operation đang chạy được yêu cầu dừng và tài nguyên được thu hồi sau khi operation thực sự kết thúc.

## 10. Timeout và cancellation phải đi cùng cleanup

### 10.1. Timeout không tự giải phóng tài nguyên

Một Future có thể được đánh dấu cancelled trong khi code bên dưới vẫn đang chạy. Một HTTP client có thể ngừng chờ response trong khi server tiếp tục xử lý. Một JDBC timeout có thể yêu cầu driver hủy câu lệnh nhưng transaction vẫn cần rollback.

Khi timeout xảy ra, xác định rõ:

- Tác vụ đã dừng chưa?
- Có socket hoặc connection nào còn được giữ không?
- Buffer nào đã được cấp phát và ai sở hữu?
- Transaction có cần rollback không?
- Callback hoặc retry task có còn chạy không?
- Queue entry đã được loại bỏ và lease đã được trả chưa?

### 10.2. Trình tự cleanup

Một trình tự tổng quát:

1. Đánh dấu operation hết hạn/cancelled.
2. Ngừng nhận thêm input hoặc phát thêm task con.
3. Gửi tín hiệu cancellation tới API đang chạy nếu được hỗ trợ.
4. Chờ operation kết thúc trong giới hạn cleanup phù hợp.
5. Rollback hoặc kết thúc transaction theo hợp đồng.
6. Đóng stream, statement và resource lease.
7. Trả connection về pool hoặc evict nếu trạng thái không an toàn.
8. Ghi nhận timeout, cancellation lag và kết quả cleanup.

Không trả connection hoặc buffer về pool trong khi consumer/driver vẫn đang sử dụng chúng. Nếu cancellation không thể hoàn tất, cần có chính sách cô lập hoặc loại bỏ resource thay vì giả định nó đã dừng.

### 10.3. Cleanup cũng cần được quan sát

Đo thời gian từ lúc timeout được phát hiện tới lúc tài nguyên được giải phóng. Nếu request timeout ở 500 ms nhưng connection còn bị giữ thêm 4 giây, cấu hình timeout chưa bảo vệ pool như mong đợi.

Theo dõi số operation đã hết hạn nhưng vẫn đang cleanup. Nếu con số này tăng, driver hoặc downstream có thể không phản hồi cancellation đủ nhanh.

## 11. Kết hợp timeout với retry budget

### 11.1. Retry tiêu thụ cùng deadline

Retry không tạo thêm thời gian cho request. Mỗi attempt và mỗi khoảng backoff đều tiêu thụ remaining budget.

Ví dụ request có deadline 1 giây. Attempt đầu mất 350 ms và backoff 100 ms, còn 550 ms. Nếu attempt thứ hai cần 700 ms theo timeout cấu hình ban đầu, không được chờ đủ 700 ms; cần giới hạn theo remaining budget trừ cleanup reserve hoặc dừng retry.

### 11.2. Exponential backoff và jitter

Một lịch backoff cơ bản:

\[
d_k = \min(d_{\max}, d_0 \times 2^k)
\]

Có thể thêm jitter ngẫu nhiên để nhiều client không retry cùng thời điểm. Jitter giúp tránh đồng bộ retry sau một sự cố.

Backoff phải nằm trong deadline tổng. Nếu thời gian chờ tiếp theo đã vượt remaining budget, không bắt đầu attempt mới.

### 11.3. Chỉ retry lỗi có khả năng hồi phục

Không retry tự động mọi timeout hoặc exception. Phân loại:

- Lỗi validation hoặc lỗi nghiệp vụ: thường không retry.
- Lỗi cấu hình hoặc quyền truy cập: thường không retry.
- Lỗi kết nối tạm thời hoặc overload: có thể retry nếu còn budget và có backoff.
- Timeout của thao tác ghi có outcome không rõ: chỉ retry khi có idempotency key hoặc cơ chế tra cứu kết quả.
- Lỗi do caller cancellation: thường không retry vì caller đã rút nhu cầu.

Retry phải tôn trọng idempotency. Một timeout không chứng minh thao tác ghi chưa được commit.

### 11.4. Retry budget giới hạn khuếch đại tải

Ngoài max attempts cho từng request, hệ thống có thể đặt retry budget theo tỷ lệ hoặc số lượng trong một cửa sổ. Ví dụ, chỉ cho phép retry chiếm một phần nhỏ so với số request gốc trong cùng thời gian.

Khi retry budget cạn:

- Không tạo thêm retry.
- Trả lỗi hoặc fallback theo hợp đồng.
- Ghi metric retry budget exhausted.
- Dùng circuit breaker/admission control nếu dependency đang suy giảm.
- Tránh để mỗi tầng tự retry độc lập.

Nếu ba tầng đều retry ba lần, một request gốc có thể tạo ra tới 27 lời gọi ở tầng cuối trong trường hợp xấu nhất. Retry nên được điều phối tại một tầng có đủ ngữ cảnh hoặc có ngân sách được chia sẻ.

## 12. Ví dụ chọn timeout cho một API

Một API tìm thông tin đơn hàng có deadline 700 ms. Trace và histogram dưới peak load khỏe cho thấy:

| Giai đoạn | p50 | p95 | p99.9 |
|---|---:|---:|---:|
| Queue wait | 3 ms | 18 ms | 35 ms |
| Connection pool acquire | 2 ms | 12 ms | 28 ms |
| Database query | 25 ms | 90 ms | 170 ms |
| Gọi dịch vụ tồn kho | 35 ms | 120 ms | 210 ms |
| Xử lý và tạo response | 12 ms | 30 ms | 55 ms |

Các percentile từng hàng không thể cộng trực tiếp để suy ra percentile end-to-end, vì mẫu tail của từng giai đoạn có thể không xảy ra trên cùng request. Nhóm cần xem trace tổng và phân bố latency end-to-end để xác nhận.

Sau khi kiểm tra trace, nhóm đặt một ngân sách minh họa:

- Queue wait tối đa 40 ms.
- Pool acquisition tối đa 35 ms.
- Database statement tối đa 180 ms.
- Inventory call tối đa 220 ms nhưng không vượt remaining deadline.
- Nghiệp vụ và response dùng phần còn lại.
- Giữ 80 ms cho cleanup và dự phòng.

Nếu queue wait đã dùng 35 ms và pool acquisition dùng 28 ms, thời gian còn lại cho các bước sau phải được tính lại từ deadline. Không cộng lại timeout ban đầu cho database và inventory.

Nếu inventory call có p99.9 là 210 ms nhưng chỉ còn 150 ms trước cleanup reserve, timeout thực tế của call là tối đa 150 ms. Hệ thống cần quyết định có thể fallback dữ liệu cũ, bỏ qua phần không thiết yếu hoặc trả lỗi deadline. Không chờ 220 ms rồi mới phát hiện request đã vượt deadline.

Sau triển khai, nhóm theo dõi tỷ lệ timeout, tỷ lệ SLO latency miss, pool waiters, cancellation lag và phân bố end-to-end. Nếu timeout giả tăng trong trạng thái khỏe, xem lại phân bố hoặc ngân sách. Nếu timeout xảy ra chủ yếu khi saturation tăng, xử lý capacity/backpressure thay vì chỉ tăng timeout.

## 13. Những lỗi cấu hình timeout thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Chọn timeout từ latency trung bình | Cắt phần tail bình thường | Dùng histogram và percentile phù hợp |
| Dùng một timeout cho mọi endpoint | Request nhanh bị chờ lâu, request dài bị cắt sớm | Phân loại theo operation |
| Mỗi tầng reset timeout đầy đủ | Tổng thời gian vượt deadline | Truyền deadline/remaining budget |
| Chọn p99 từng bước rồi cộng lại | Không phản ánh phân bố tổng và fan-out | Đo end-to-end, phân bổ false-timeout budget |
| Bỏ timeout khỏi histogram thành công mà không đếm riêng | Percentile trông nhanh giả tạo | Ghi timeout/censored sample riêng |
| Tăng timeout khi pool đang cạn | Giữ thêm request và connection waiter | Giảm tải, sửa saturation và giới hạn queue |
| Dùng read-idle timeout thay tổng deadline | Stream gửi chậm từng phần có thể chạy vô hạn | Dùng deadline tổng riêng |
| Nghĩ timeout tự hủy server work | CPU, lock và connection vẫn bị giữ | Propagate cancellation và cleanup |
| Retry ngay khi timeout | Khuếch đại tải | Backoff, jitter và retry budget |
| Retry thao tác ghi không idempotent | Có thể ghi trùng hoặc cập nhật hai lần | Idempotency key và tra cứu outcome |
| Dùng wall clock cho elapsed time | Clock adjustment làm sai thời lượng | Dùng monotonic clock |
| Không dành thời gian cleanup | Resource bị giữ sau khi caller timeout | Reserve cleanup budget và đo cancellation lag |

## 14. Quan sát timeout trong production

### 14.1. Metrics cốt lõi

Theo dõi tối thiểu:

| Nhóm | Metric |
|---|---|
| Request | Latency histogram, SLO success ratio, timeout count |
| Timeout | Timeout theo loại và tầng, configured timeout, remaining budget |
| Dependency | Latency histogram, error rate, connect/read/query timeout |
| Queue | Queue wait, depth, oldest age, reject và pending count |
| Pool | Acquisition latency, active/idle, waiters, acquisition timeout |
| Cancellation | Cancel requested, cancel sent, operation stopped, cleanup duration |
| Retry | Attempts/request, backoff time, retry budget used/exhausted |
| Runtime | CPU throttling, heap, GC pause, direct memory, thread/virtual thread |
| Resource | Connection hold time, buffer in-use, transaction duration |

Dùng label có cardinality giới hạn như endpoint class, dependency name, region hoặc result category. Không gắn request ID vào metric label.

### 14.2. Đọc dấu hiệu để tìm nguyên nhân

**Timeout tăng nhưng dependency latency vẫn ổn định**

Có thể timeout đặt thấp hơn phân bố bình thường, remaining budget bị tiêu thụ ở queue/pool hoặc clock/deadline được truyền sai.

**Timeout tăng cùng pool waiters**

Có thể query hoặc transaction giữ connection quá lâu, pool không đủ capacity hoặc downstream chậm. Tăng pool maximum có thể làm database quá tải hơn.

**Request timeout nhưng operation vẫn chạy**

Cancellation chưa được truyền tới API thực thi, driver không phản hồi hoặc cleanup đang chờ. Đo cancellation lag và số operation còn sống sau deadline.

**Retry tăng cùng latency**

Có nguy cơ retry amplification. Xem retry theo từng tầng, backoff, retry budget và circuit breaker.

**Timeout tập trung ở payload lớn**

Có thể timeout không phản ánh một vấn đề chung của dependency mà do payload size, decode CPU, buffer pressure hoặc I/O. Tách phân bố theo kích thước và operation class.

### 14.3. Theo dõi timeout giả và timeout do sự cố

Không phải mọi timeout đều có cùng ý nghĩa. Có thể phân loại:

- False timeout: dependency khỏe nhưng thao tác vượt ngưỡng cấu hình.
- Saturation timeout: CPU, queue hoặc pool đã chạm capacity.
- Dependency failure timeout: peer không phản hồi hoặc network lỗi.
- Caller deadline timeout: request hết ngân sách tổng trước khi bước hiện tại hoàn tất.
- Cancellation: caller chủ động không cần kết quả nữa.

Phân loại này giúp quyết định nên điều chỉnh timeout, tăng capacity, giảm tải, sửa cancellation hay cải thiện dependency.

## 15. Kiểm thử lựa chọn timeout

### 15.1. Kiểm thử phân bố latency

Chạy tải ở nhiều mức concurrency và payload. Thu histogram cho từng operation class và end-to-end. So sánh p50, p95, p99, p99.9 cùng timeout rate và SLO miss.

Không chỉ kiểm thử khi hệ thống nhàn rỗi. Chạy tại mức tải mà capacity plan cam kết và có một số kịch bản suy giảm có kiểm soát.

### 15.2. Fault injection

Mô phỏng:

- Dependency phản hồi chậm hơn baseline.
- Network connect chậm hoặc bị reset.
- Database chờ lock.
- Pool hết connection khả dụng.
- Consumer xử lý queue chậm.
- CPU throttling và GC pause.
- Response stream bị ngắt giữa chừng.
- Caller hủy request khi operation đang chạy.

Xác nhận timeout xảy ra ở đúng tầng và không làm rò rỉ connection, buffer, socket hoặc task.

### 15.3. Kiểm tra deadline propagation

Tạo request có deadline ngắn, sau đó thêm độ trễ ở từng tầng. Xác nhận:

- Mỗi tầng nhận remaining budget đã giảm.
- Không tầng nào reset timeout về giá trị đầy đủ.
- Không bắt đầu bước mới khi không còn đủ budget và cleanup reserve.
- Task trong queue hết hạn được loại bỏ và cleanup.
- Retry không vượt deadline tổng.

### 15.4. Kiểm tra retry amplification

Tạo lỗi tạm thời ở dependency và quan sát số attempt ở mọi tầng. Xác nhận retry có backoff/jitter, không vượt max attempts hoặc retry budget, và không tạo đợt tải đồng bộ sau khi dependency phục hồi.

### 15.5. Kiểm tra sau timeout

Sau khi caller nhận timeout, quan sát thêm:

- Query hoặc operation phía server còn chạy không?
- Connection đã được trả hoặc evict chưa?
- Buffer và byte budget đã được trả chưa?
- Transaction đã commit, rollback hay outcome unknown?
- Task nền còn giữ heap hoặc queue slot không?
- Số operation đang cleanup có giảm về mức nền không?

Một timeout chỉ được xem là bảo vệ tài nguyên hiệu quả khi phần công việc và resource lifecycle phía sau cũng được xử lý đúng.

## 16. Checklist chọn timeout trước khi triển khai

- [ ] Xác định rõ timeout đang giới hạn queue, pool, connect, read, write, query hay toàn request.
- [ ] Định nghĩa latency SLO và false-timeout budget.
- [ ] Thu histogram dưới tải đại diện, phân theo operation class và dependency.
- [ ] Có đủ mẫu để percentile tail ổn định.
- [ ] Ghi timeout/censored request riêng, không bỏ chúng khỏi số liệu.
- [ ] Đo latency end-to-end cùng latency từng giai đoạn.
- [ ] Không cộng trực tiếp percentile của các giai đoạn để suy ra percentile tổng.
- [ ] Xem xét fan-out và phân bổ false-timeout budget cho các bước bắt buộc.
- [ ] Chọn percentile và margin theo error budget, không dùng một quy tắc chung.
- [ ] Chia deadline tổng thành ngân sách queue, pool, dependency, xử lý và cleanup.
- [ ] Truyền deadline/remaining budget qua mọi tầng.
- [ ] Dùng monotonic clock để đo thời lượng trong process.
- [ ] Giới hạn deadline tối đa nhận từ caller.
- [ ] Kiểm tra cancellation và cleanup sau timeout.
- [ ] Đặt timeout pool/query/network theo đúng semantics của driver và client.
- [ ] Dùng retry budget, backoff, jitter và idempotency phù hợp.
- [ ] Theo dõi timeout rate, SLO miss, saturation, retry và cancellation lag.
- [ ] Kiểm thử peak load, dependency slowdown, pool exhaustion và caller cancellation.
- [ ] Xác nhận tài nguyên trở về mức nền sau timeout và shutdown.

## 17. Kết luận

Timeout cần được chọn từ phân bố độ trễ thực tế và mục tiêu dịch vụ. Percentile cho biết tail latency, SLO xác định mức dịch vụ cần đạt, còn deadline tổng giới hạn thời gian mà request có thể tiêu thụ qua mọi tầng.

Khi thiết kế:

1. Đo histogram theo từng loại thao tác và end-to-end.
2. Chọn percentile dựa trên false-timeout budget và số dependency trong request.
3. Phân bổ deadline tổng cho queue, pool, connect, dependency, xử lý và cleanup.
4. Truyền remaining budget thay vì reset timeout ở mỗi tầng.
5. Phân biệt timeout với cancellation; xác nhận operation thực sự dừng và resource được thu hồi.
6. Giữ retry trong cùng deadline, có backoff, jitter, giới hạn attempt và idempotency.
7. Theo dõi timeout giả, saturation, retry amplification và cancellation lag sau triển khai.

Một timeout phù hợp cho phép thao tác khỏe hoàn tất trong giới hạn dịch vụ, đồng thời ngăn công việc bất thường giữ tài nguyên runtime quá lâu. Chất lượng của cấu hình chỉ được xác nhận khi số đo latency, tỷ lệ lỗi và vòng đời tài nguyên cùng đáp ứng mục tiêu dưới tải thực tế.
