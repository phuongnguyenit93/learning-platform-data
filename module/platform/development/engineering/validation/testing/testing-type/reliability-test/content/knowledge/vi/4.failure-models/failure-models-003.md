# Lỗi hoàn toàn, lỗi một phần và thành phần phản hồi chậm

## Mục tiêu bài học

Trong hệ thống phân tán, một thành phần có thể ngừng hoạt động hoàn toàn, chỉ lỗi với một phần yêu cầu hoặc vẫn phản hồi nhưng chậm bất thường. Ba tình huống này tạo ra cách xử lý và rủi ro khác nhau. Nếu coi mọi lỗi đều là “dịch vụ down”, nhóm kiểm thử có thể bỏ sót lỗi âm thầm, lỗi dây chuyền, giao dịch hoàn tất muộn hoặc dữ liệu không nhất quán.

Sau bài học, bạn có thể:

- Phân biệt lỗi hoàn toàn (*complete failure*), lỗi một phần (*partial failure*) và thành phần phản hồi chậm (*slow component*).
- Nhận diện các mô hình lỗi thường gặp như crash, omission, network partition, timing và sai kết quả.
- Giải thích vì sao một thành phần vẫn “sống” có thể làm hệ thống không đáng tin cậy.
- Thiết kế kịch bản fault injection để kiểm tra phát hiện, cô lập, fallback, retry và failover.
- Chọn SLI/SLO và bằng chứng dữ liệu phù hợp để xác nhận hệ thống phục hồi an toàn.

## 1. Mô hình lỗi là gì?

Mô hình lỗi (*failure model*) mô tả cách một thành phần có thể sai lệch so với hành vi mà thành phần khác mong đợi. Nó giúp nhóm kiểm thử xác định loại sự cố cần mô phỏng, triệu chứng cần quan sát và phản ứng hệ thống cần chứng minh.

Ba khái niệm nên được phân biệt:

- **Fault (tác nhân/lỗi gốc):** nguyên nhân có thể kích hoạt sai lệch, chẳng hạn mất điện, lỗi phần mềm, cấu hình sai hoặc mạng bị phân đoạn.
- **Error (trạng thái sai):** trạng thái nội bộ không còn đúng, chẳng hạn bộ đếm sai, dữ liệu trong bộ nhớ khác dữ liệu bền vững hoặc hàng đợi bị kẹt.
- **Failure (hỏng chức năng):** hành vi quan sát được không đáp ứng hợp đồng, chẳng hạn request thất bại, phản hồi sai hoặc hoàn tất quá muộn.

Một fault có thể tạo ra error bên trong nhưng chưa làm người dùng thấy failure. Ngược lại, một failure có thể xuất hiện sau một chuỗi fault và error. Kiểm thử độ tin cậy cần quan sát cả nguyên nhân được đưa vào lẫn hậu quả ở ranh giới dịch vụ và nghiệp vụ.

## 2. Lỗi hoàn toàn (complete failure)

Lỗi hoàn toàn xảy ra khi một chức năng hoặc toàn bộ dịch vụ không thể hoàn thành bất kỳ thao tác hợp lệ nào trong phạm vi đang xét. Ví dụ, tất cả instance của API ghi đơn hàng đều không thể nhận kết nối hoặc mọi yêu cầu ghi đều thất bại vì cơ sở dữ liệu chính không thể truy cập.

### 2.1. Các biểu hiện phổ biến

- Tiến trình dừng, container thoát hoặc instance không còn nhận request.
- Kết nối bị từ chối, DNS không phân giải được hoặc cổng dịch vụ không phản hồi.
- Tất cả replica của một chức năng đều không sẵn sàng.
- Thành phần thiết yếu như xác thực, cơ sở dữ liệu hoặc dịch vụ định tuyến bị ngừng, khiến luồng nghiệp vụ không thể tiếp tục.
- Health check có thể báo lỗi rõ ràng; tuy nhiên, health check chỉ có giá trị nếu kiểm tra đúng chức năng mà người dùng cần.

### 2.2. Mô hình crash và fail-stop

**Crash failure** là trường hợp một tiến trình hoặc máy chủ dừng thực thi và không tiếp tục xử lý. Khi khởi động lại, nó có thể hoạt động trở lại nhưng trạng thái trong bộ nhớ đã mất hoặc phải được khôi phục.

**Fail-stop** là mô hình lý tưởng hóa trong đó một thành phần dừng và các thành phần còn lại có thể nhận biết chắc chắn việc dừng đó. Trong hệ thống thực tế, việc phân biệt một máy đã crash với một máy chỉ bị cô lập mạng thường khó hơn: không nhận được phản hồi chưa chứng minh được tiến trình đã chết.

Vì vậy, khi kiểm thử, cần ghi nhận cả thời điểm thành phần dừng, thời điểm hệ thống phát hiện và thời điểm chức năng thực sự được phục hồi. Không đồng nhất thời điểm tiến trình khởi động lại với thời điểm nghiệp vụ đã hoạt động bình thường.

### 2.3. Rủi ro và hành vi mong đợi

Lỗi hoàn toàn có thể gây gián đoạn trực tiếp, nhưng đôi khi dễ phát hiện hơn lỗi một phần. Hệ thống nên có hành vi xác định:

- Trả lỗi rõ ràng trong giới hạn thời gian, không giữ request vô thời hạn.
- Chuyển sang replica hoặc vùng dự phòng khi cơ chế failover được thiết kế và dữ liệu đủ điều kiện.
- Từ chối có kiểm soát nếu không thể xử lý an toàn, thay vì xác nhận thành công giả.
- Giữ hoặc đưa công việc vào hàng đợi bền vững nếu hợp đồng nghiệp vụ cho phép.
- Khi thành phần trở lại, khôi phục trạng thái, xử lý backlog và đối soát giao dịch dở dang.

Không phải mọi chức năng đều nên có fallback. Ví dụ, dịch vụ đọc danh mục có thể trả dữ liệu cache cũ trong giới hạn cho phép; dịch vụ ghi nhận thanh toán không nên tự giả lập thành công khi không thể xác nhận giao dịch.

## 3. Lỗi một phần (partial failure)

Lỗi một phần xảy ra khi chỉ một phần thành phần, request, dữ liệu, vùng hoặc chức năng bị lỗi trong khi những phần khác vẫn hoạt động. Đây là tình huống phổ biến trong hệ thống phân tán và thường khó nhận biết hơn lỗi hoàn toàn.

Ví dụ:

- Một trong năm replica bị lỗi, các replica còn lại vẫn xử lý request.
- API đọc hoạt động nhưng API ghi thất bại.
- Chỉ người dùng ở một vùng địa lý gặp timeout.
- 2% request đến dịch vụ phụ thuộc bị lỗi do một nhóm kết nối không ổn định.
- Dịch vụ đơn hàng ghi thành công nhưng sự kiện đồng bộ sang kho bị mất hoặc đến trễ.
- Một tenant bị giới hạn tài nguyên, trong khi tenant khác vẫn hoạt động bình thường.

### 3.1. Vì sao lỗi một phần dễ bị bỏ sót?

Chỉ số tổng hợp có thể che giấu lỗi cục bộ. Nếu 99% request thành công, dashboard toàn hệ thống vẫn có thể trông khỏe mạnh, dù một nhóm người dùng hoặc một luồng nghiệp vụ quan trọng đang thất bại hoàn toàn.

Để nhận diện, cần phân đoạn telemetry theo:

- Vùng, cluster, instance, replica hoặc availability zone.
- Endpoint, loại thao tác, dependency và phiên bản ứng dụng.
- Tenant, nhóm người dùng hoặc nguồn request khi được phép và phù hợp.
- Kết quả nghiệp vụ, mã lỗi, timeout và độ trễ.

Đồng thời, cần so sánh số lượng request giữa các phân đoạn. Một tỷ lệ lỗi cao ở phân đoạn chỉ có vài request có thể cần điều tra khác với tỷ lệ lỗi nhỏ nhưng ảnh hưởng hàng triệu giao dịch.

### 3.2. Omission failure: bỏ sót gửi hoặc nhận

Omission failure xảy ra khi một thông điệp hoặc thao tác được mong đợi không được gửi, không được nhận hoặc không được xử lý.

- **Send omission:** thành phần không gửi được thông điệp, ví dụ producer không đẩy được sự kiện vào broker.
- **Receive omission:** thông điệp đã đến nhưng consumer không nhận hoặc không xử lý, ví dụ worker bị kẹt hoặc mất quyền đọc partition.

Triệu chứng có thể là số lượng sự kiện đầu vào lớn hơn số sự kiện hoàn tất, backlog tăng, sequence bị thiếu hoặc một giao dịch không xuất hiện ở hệ thống đích. Đo request HTTP thành công đơn thuần có thể bỏ sót lỗi này nếu API xác nhận trước khi sự kiện được lưu bền vững.

### 3.3. Network partition

Network partition là tình trạng một số thành phần không thể trao đổi thông điệp với nhau, dù từng thành phần vẫn chạy. Ví dụ, hai vùng dữ liệu không còn liên lạc được; mỗi vùng có thể nhìn thấy trạng thái khác nhau về thành phần còn lại.

Rủi ro chính gồm:

- Một bên coi bên kia đã chết và tiếp tục nhận ghi, tạo nguy cơ split brain.
- Replica không nhận được cập nhật, dẫn đến dữ liệu lệch hoặc đọc dữ liệu cũ.
- Hệ thống chờ quorum không đạt được điều kiện để commit.
- Retry và timeout làm tăng tải trong khi kết nối chưa phục hồi.

Thiết kế cần xác định quyền ghi trong từng trạng thái, quy tắc quorum, fencing/lease nếu có và cách đồng bộ khi mạng trở lại. Kịch bản kiểm thử phải xác minh rằng chỉ một phía có quyền ghi hợp lệ khi kiến trúc yêu cầu single-writer, và dữ liệu được đối soát sau khi partition kết thúc.

### 3.4. Lỗi sai kết quả hoặc Byzantine

Một thành phần có thể vẫn phản hồi nhưng trả dữ liệu sai, không nhất quán hoặc khác nhau giữa các lần gọi. Trong mô hình phân tán, **Byzantine failure** mô tả hành vi tùy ý hoặc mâu thuẫn của một thành phần, thay vì chỉ dừng hoặc bỏ sót thông điệp.

Trong kiểm thử ứng dụng thông thường, các trường hợp thực tế hơn có thể là:

- Service trả HTTP 200 nhưng payload sai hoặc thiếu trường bắt buộc.
- Một replica trả giá trị cũ, replica khác trả giá trị mới.
- Đồng hồ hệ thống lệch làm thứ tự sự kiện bị hiểu sai.
- Dữ liệu bị hỏng hoặc một bản ghi bị thay đổi ngoài quy tắc nghiệp vụ.

Không nên mặc định hệ thống có khả năng chịu mọi Byzantine failure nếu kiến trúc không thiết kế cho mô hình đó. Với phạm vi kiểm thử ứng dụng, hãy xác định loại dữ liệu sai có thể xảy ra và xác minh kiểm tra hợp lệ, đối soát, phát hiện sai lệch và quy trình cách ly.

## 4. Thành phần phản hồi chậm (slow component)

Thành phần phản hồi chậm vẫn hoạt động và có thể trả kết quả đúng, nhưng thời gian xử lý vượt ngưỡng mà caller hoặc nghiệp vụ chấp nhận. Đây là dạng lỗi timing/performance. Nó thường nguy hiểm vì hệ thống có vẻ còn sống, trong khi tài nguyên và hàng đợi dần cạn kiệt.

### 4.1. Nguồn gốc phổ biến

- CPU hoặc I/O quá tải, garbage collection kéo dài hoặc thiếu bộ nhớ.
- Khóa tranh chấp, truy vấn thiếu chỉ mục hoặc transaction giữ tài nguyên quá lâu.
- Network latency tăng, packet loss hoặc kết nối chập chờn.
- Dịch vụ phụ thuộc phản hồi chậm hoặc có giới hạn thông lượng thấp.
- Hàng đợi tăng nhanh hơn tốc độ worker xử lý.
- Một số request có dữ liệu lớn hoặc đường xử lý đặc biệt tốn tài nguyên.

### 4.2. Vì sao chậm có thể trở thành lỗi hoàn toàn?

Giả sử API có timeout 2 giây và dependency thường phản hồi trong 100 ms. Khi dependency tăng độ trễ lên 5 giây:

1. Request của caller hết thời gian chờ sau 2 giây.
2. Công việc phía server có thể vẫn tiếp tục chạy trong 3 giây còn lại.
3. Caller retry vì không biết thao tác đầu tiên đã hoàn tất hay chưa.
4. Kết nối và worker bị giữ lâu hơn, làm số request đồng thời tăng.
5. Hàng đợi đầy, request mới bị từ chối và dịch vụ có thể chuyển từ chậm sang không khả dụng.

Đây là một con đường dẫn đến lỗi dây chuyền (*cascading failure*). Timeout không tự động hủy công việc ở phía server; cần cơ chế cancellation hoặc kiểm tra trạng thái thao tác để tránh xử lý tiếp không cần thiết.

### 4.3. Tail latency và slow requests

Độ trễ trung bình có thể che giấu một nhóm request rất chậm. Hãy theo dõi p50, p95, p99 và phân bố độ trễ theo endpoint/dependency. Ví dụ, p50 vẫn là 100 ms nhưng p99 tăng lên 8 giây có nghĩa là một nhóm nhỏ request đang chịu ảnh hưởng lớn.

Với tác vụ bất đồng bộ, đo riêng:

- Thời gian chờ trước khi worker bắt đầu xử lý.
- Thời gian thực thi của worker.
- Tuổi của thông điệp cũ nhất trong hàng đợi.
- Thời gian từ lúc tiếp nhận đến lúc hoàn tất nghiệp vụ.

Chỉ đo thời gian chạy của worker sẽ bỏ qua thời gian chờ có thể chiếm phần lớn trải nghiệm.

## 5. So sánh ba nhóm biểu hiện

| Tiêu chí | Lỗi hoàn toàn | Lỗi một phần | Thành phần phản hồi chậm |
|---|---|---|---|
| Biểu hiện | Không thể hoàn thành chức năng trong phạm vi đo | Một số request, vùng hoặc chức năng thất bại | Vẫn phản hồi nhưng vượt ngưỡng thời gian |
| Phạm vi | Có thể toàn dịch vụ hoặc toàn chức năng | Một phần replica, tenant, vùng hoặc request | Có thể chỉ một dependency hoặc nhóm request |
| Dấu hiệu | Kết nối thất bại, crash, toàn bộ probe lỗi | Tỷ lệ lỗi theo phân đoạn, dữ liệu thiếu hoặc lệch | p95/p99 tăng, queue và thời gian giữ tài nguyên tăng |
| Rủi ro nổi bật | Gián đoạn dịch vụ | Lỗi bị che bởi số liệu tổng hợp, split brain hoặc dữ liệu lệch | Retry amplification, cạn pool và lỗi dây chuyền |
| Cách bảo vệ | Failover, từ chối có kiểm soát, phục hồi | Phân đoạn, cô lập lỗi, quorum và đối soát | Timeout, deadline, giới hạn đồng thời và backpressure |
| Bằng chứng chính | Thời gian unavailable và thời điểm phục hồi | Lỗi theo phân đoạn, dữ liệu thiếu/lệch | Phân vị độ trễ, queue depth, throughput và timeout |

Ba nhóm không loại trừ lẫn nhau. Một dependency chậm có thể gây lỗi một phần trước, sau đó khiến toàn bộ API không khả dụng. Khi phân tích sự cố, hãy ghi rõ nguyên nhân khởi phát, biểu hiện trực tiếp và hậu quả thứ cấp.

## 6. Cơ chế phát hiện và cô lập lỗi

### 6.1. Timeout và deadline

Timeout giới hạn thời gian chờ của một thao tác. Deadline là thời điểm cuối cùng mà toàn bộ hành trình được phép hoàn tất. Khi gọi nhiều dependency nối tiếp hoặc song song, cần truyền ngân sách thời gian còn lại xuống các tầng dưới để một dependency không sử dụng hết thời gian của caller.

Timeout quá dài giữ tài nguyên và làm lỗi lan rộng; timeout quá ngắn có thể loại bỏ các request hợp lệ. Ngưỡng cần dựa trên phân bố độ trễ, yêu cầu nghiệp vụ và khả năng phục hồi.

### 6.2. Retry có giới hạn

Retry hữu ích với lỗi tạm thời, nhưng retry không giới hạn có thể làm dependency đang quá tải tệ hơn. Một chính sách an toàn thường có:

- Số lần thử tối đa và tổng deadline.
- Exponential backoff và jitter để tránh nhiều client retry cùng lúc.
- Chỉ retry lỗi có khả năng phục hồi và thao tác có thể lặp an toàn.
- Idempotency key hoặc cơ chế chống trùng cho thao tác ghi.
- Ngân sách retry ở cấp request hoặc service để giới hạn tải bổ sung.

Đặc biệt, khi client timeout nhưng server có thể đã commit, retry cần kiểm tra kết quả cũ bằng idempotency key hoặc operation ID trước khi thực hiện lại.

### 6.3. Circuit breaker và bulkhead

**Circuit breaker** tạm ngừng gọi một dependency khi tỷ lệ lỗi hoặc timeout vượt ngưỡng, sau đó thử lại có kiểm soát ở trạng thái half-open. Nó giúp ngăn caller tiếp tục tiêu tốn tài nguyên vào dependency đang lỗi.

**Bulkhead** chia pool kết nối, worker hoặc giới hạn đồng thời theo dependency/luồng công việc. Khi một dependency chậm, nó không được phép chiếm hết tài nguyên của các chức năng khác.

Hai cơ chế này cần được kiểm thử ở cả ba trạng thái: bình thường, mở/ngăn gọi và phục hồi. Cần xác minh ngưỡng chuyển trạng thái, thời gian mở mạch, số request probe ở half-open và việc đóng mạch sau khi dependency ổn định.

### 6.4. Backpressure và fallback

Backpressure làm chậm hoặc từ chối đầu vào khi hệ thống không thể xử lý nhanh bằng tốc độ tiếp nhận. Hàng đợi cần giới hạn dung lượng, chính sách từ chối và cơ chế quan sát backlog.

Fallback có thể là cache, dữ liệu gần nhất hoặc chức năng thay thế. Fallback phải thể hiện rõ độ mới và giới hạn dữ liệu. Không dùng dữ liệu cũ cho thao tác mà nghiệp vụ yêu cầu trạng thái mới nhất, và không giả lập xác nhận thành công cho thao tác ghi chưa được commit.

## 7. Thiết kế fault injection theo mô hình lỗi

Fault injection đưa một lỗi có chủ đích vào môi trường kiểm thử được kiểm soát. Mỗi kịch bản cần ghi rõ giả thuyết, phạm vi, tải nền, thời lượng, chỉ số, điều kiện dừng và cách phục hồi. Ví dụ:

| Mô hình | Cách mô phỏng | Quan sát | Tiêu chí đạt gợi ý |
|---|---|---|---|
| Crash hoàn toàn | Dừng một instance hoặc một worker | Thời gian phát hiện, lỗi request, khả năng failover | Chức năng phục hồi trong RTO, không xác nhận thành công giả |
| Omission | Bỏ một tỷ lệ thông điệp hoặc làm consumer tạm dừng | Số sự kiện nhận/gửi/hoàn tất, backlog, sequence thiếu | Phát hiện được thông điệp thiếu; xử lý lại không mất hoặc trùng |
| Network partition | Chặn kết nối giữa hai vùng hoặc replica trong môi trường thử nghiệm | Quorum, quyền ghi, độ trễ, trạng thái replica | Không split brain; dữ liệu hội tụ hoặc có quy trình đối soát |
| Lỗi một phần | Làm một replica hoặc một nhóm request thất bại | Tỷ lệ lỗi theo vùng/instance/endpoint | Lỗi được cô lập; phần khỏe tiếp tục phục vụ trong giới hạn |
| Dependency chậm | Thêm độ trễ và jitter vào dependency | p95/p99, timeout, pool, retry, queue depth | Deadline và backpressure có hiệu lực; không khuếch đại quá tải |
| Sai payload | Trả trường thiếu hoặc giá trị không hợp lệ | Validation error, dữ liệu bị từ chối, cảnh báo | Không ghi dữ liệu sai; lỗi được phát hiện và truy vết |

Không đưa fault injection vào môi trường production nếu chưa có quy trình được phê duyệt, giới hạn phạm vi và cơ chế dừng khẩn cấp. Trước khi bắt đầu, xác định rõ đối tượng thử nghiệm, mức tải tối đa, dữ liệu thử, người chịu trách nhiệm và cách khôi phục.

### 7.1. Ví dụ: dependency phản hồi chậm

Giả sử dịch vụ đơn hàng gọi dịch vụ kiểm tra tồn kho. Thiết kế bài thử như sau:

1. Chạy tải nền đại diện và ghi baseline cho p50/p95/p99, throughput, timeout và queue depth.
2. Tăng độ trễ dependency theo từng mức, ví dụ 300 ms, 1 giây và 3 giây; giữ một tỷ lệ nhỏ request lỗi nếu cần kiểm tra lỗi hỗn hợp.
3. Quan sát timeout, deadline, retry, circuit breaker, pool kết nối và số worker đang bận.
4. Kiểm tra các luồng không phụ thuộc tồn kho vẫn hoạt động, nếu kiến trúc cho phép cô lập.
5. Gỡ fault và theo dõi tốc độ drain backlog, độ trễ trở về baseline và trạng thái đơn hàng.
6. Đối soát các thao tác đã timeout để phát hiện đơn trùng, đơn thiếu hoặc xác nhận sai.

Tiêu chí đạt không chỉ là API trả lời lại. Hệ thống cần giữ giới hạn tài nguyên, không tạo retry storm, không ghi nhận sai trạng thái tồn kho và phục hồi trong giới hạn SLO/RTO đã thống nhất.

## 8. Chỉ số và bằng chứng cần thu thập

Không có một metric đơn lẻ nào mô tả đủ mô hình lỗi. Hãy kết hợp các nhóm sau:

| Nhóm đo | Chỉ số hoặc bằng chứng | Mục đích |
|---|---|---|
| Availability | Tỷ lệ probe thành công, tỷ lệ request hợp lệ thành công, thời lượng unavailable | Xác định chức năng có phục vụ được không |
| Latency | p50/p95/p99, timeout rate, deadline exceeded | Nhận diện thành phần chậm và tail latency |
| Capacity | Throughput, số request đồng thời, pool utilization, queue depth | Phát hiện nghẽn và cạn tài nguyên |
| Dependency | Tỷ lệ lỗi theo dependency, thời gian kết nối, circuit breaker state | Khoanh vùng thành phần gây ảnh hưởng |
| Messaging | Số thông điệp nhận/gửi/ack, tuổi backlog, dead-letter count, sequence gap | Phát hiện omission và xử lý trễ |
| Data correctness | Số bản ghi thiếu/trùng, idempotency conflict, checksum, kết quả đối soát | Xác minh dữ liệu không bị hỏng |
| Recovery | Timestamp phát hiện/phục hồi, RTO, RPO, thời gian drain backlog | Chứng minh khả năng khôi phục |

Với mỗi phép đo, lưu timestamp đồng bộ, phiên bản ứng dụng, vùng/instance và mã tương quan request hoặc operation ID. Điều này giúp nối một lỗi ở dependency với hậu quả cuối cùng trong luồng nghiệp vụ.

### 8.1. Liên hệ với SLI/SLO

Một SLI availability cần định nghĩa thành công theo chức năng. Với request-based SLI, hãy xác định request hợp lệ và xử lý rõ 429, timeout, retry cùng thao tác đã commit muộn. Với time-based SLI, probe phải xác minh hành trình đại diện thay vì chỉ kiểm tra tiến trình sống.

Nên bổ sung SLI latency và correctness/consistency. Một request trả 2xx nhưng chậm hơn deadline hoặc trả dữ liệu sai không nên được xem là thành công đầy đủ. Mục tiêu SLO cần xuất phát từ yêu cầu nghiệp vụ; các ngưỡng trong ví dụ kiểm thử không tự động trở thành cam kết production.

### 8.2. RTO và RPO sau sự cố

- **RTO (Recovery Time Objective):** thời gian tối đa nghiệp vụ chấp nhận để chức năng được khôi phục.
- **RPO (Recovery Point Objective):** khoảng thời gian dữ liệu tối đa có thể bị mất, tính theo điểm dữ liệu có thể khôi phục.

Đo RTO từ mốc bắt đầu sự cố đã thống nhất đến thời điểm giao dịch đầu-cuối hoạt động ổn định. Đo RPO bằng timestamp hoặc sequence cuối cùng được khôi phục đầy đủ và hợp lệ so với mốc tham chiếu. Sau crash, omission hoặc partition, cần đối soát giao dịch đã xác nhận, backlog, bản ghi thiếu/trùng và trạng thái giữa các replica.

## 9. Quy trình phân tích một failure

Khi một bài kiểm thử phát hiện lỗi, có thể phân tích theo trình tự:

1. **Xác định phạm vi:** chức năng, endpoint, vùng, tenant và nhóm request bị ảnh hưởng.
2. **Phân loại biểu hiện:** lỗi hoàn toàn, lỗi một phần, phản hồi chậm, bỏ sót thông điệp hay sai kết quả.
3. **Tìm fault khởi phát:** crash, network partition, quá tải, cấu hình, dữ liệu hoặc dependency.
4. **Theo dõi chuỗi tác động:** error nội bộ nào xuất hiện và failure nào đến với caller/người dùng?
5. **Kiểm tra cơ chế bảo vệ:** timeout, retry, circuit breaker, bulkhead, backpressure, fallback và failover.
6. **Đánh giá dữ liệu:** thao tác nào đã commit, thao tác nào chưa rõ kết quả, có mất hoặc trùng dữ liệu không?
7. **Đo phục hồi:** thời điểm phát hiện, phục hồi chức năng, drain backlog, RTO và RPO.
8. **Ghi bằng chứng và rủi ro còn lại:** metric, log, trace, operation ID, kết quả đối soát và hành động khắc phục.

Mẫu ghi nhận:

```text
Chức năng và phạm vi:
Mô hình lỗi: complete | partial | slow | omission | partition | incorrect result
Fault được đưa vào hoặc nguyên nhân nghi ngờ:
Triệu chứng quan sát được:
Tỷ lệ request bị ảnh hưởng:
Độ trễ p95/p99 và queue depth:
Hành vi timeout/retry/circuit breaker/fallback:
Tác động dữ liệu và kết quả đối soát:
Thời gian phát hiện:
Thời gian phục hồi / RTO:
Điểm dữ liệu khôi phục / RPO:
Tiêu chí đạt hoặc không đạt:
Rủi ro còn lại và hành động tiếp theo:
```

## 10. Những sai lầm thường gặp

- **Chỉ kiểm tra crash:** bỏ qua lỗi một phần và thành phần vẫn chạy nhưng phản hồi chậm.
- **Chỉ xem metric tổng thể:** che giấu một vùng, tenant hoặc replica đang lỗi.
- **Coi timeout là bằng chứng thao tác chưa thực hiện:** server có thể đã commit trước khi caller hết thời gian chờ.
- **Retry mọi lỗi:** khuếch đại quá tải và tạo thao tác trùng.
- **Chỉ kiểm tra health check:** không phát hiện chức năng nghiệp vụ hoặc dependency đã hỏng.
- **Chỉ xác nhận failover chuyển vùng:** bỏ qua split brain, backlog và dữ liệu chưa hội tụ.
- **Kết thúc bài thử ngay khi dependency hồi phục:** bỏ sót thời gian xử lý backlog và lỗi tồn dư.
- **Đánh đồng RTO với thời gian tiến trình khởi động:** bỏ qua kiểm tra giao dịch đầu-cuối và dữ liệu.

## 11. Checklist hoàn thành

- [ ] Đã phân biệt lỗi hoàn toàn, lỗi một phần và thành phần phản hồi chậm.
- [ ] Đã nhận diện crash, omission, network partition và sai kết quả phù hợp với kiến trúc.
- [ ] Đã mô tả phạm vi ảnh hưởng theo chức năng, vùng, replica và loại request.
- [ ] Đã kiểm tra timeout, deadline, retry có giới hạn và idempotency.
- [ ] Đã xác minh circuit breaker, bulkhead, backpressure hoặc fallback khi có áp dụng.
- [ ] Đã theo dõi latency phân vị, throughput, queue depth và lỗi theo dependency.
- [ ] Đã đối soát dữ liệu và thông điệp sau khi fault được gỡ bỏ.
- [ ] Đã đo thời gian phát hiện, phục hồi, RTO và RPO theo mốc rõ ràng.
- [ ] Đã lưu đủ log, metric, trace, timestamp và mã tương quan để tái kiểm tra.

Lỗi hoàn toàn thường dễ nhìn thấy, lỗi một phần dễ bị che khuất trong số liệu tổng hợp, còn thành phần phản hồi chậm có thể âm thầm tiêu thụ tài nguyên và kích hoạt lỗi dây chuyền. Phân biệt đúng ba mô hình giúp nhóm chọn phép thử và cơ chế bảo vệ phù hợp, đồng thời chứng minh được hệ thống phục hồi mà không làm mất hoặc nhân đôi dữ liệu.
