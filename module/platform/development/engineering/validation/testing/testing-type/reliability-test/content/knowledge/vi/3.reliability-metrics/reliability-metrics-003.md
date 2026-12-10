# Availability theo thời gian và theo yêu cầu khác nhau thế nào

## Mục tiêu bài học

Trong kiểm thử độ tin cậy, Availability (khả năng sẵn sàng phục vụ) có thể được đo theo hai góc nhìn: dịch vụ sẵn sàng trong bao nhiêu thời gian và bao nhiêu yêu cầu hợp lệ được xử lý thành công. Hai cách đo này cùng mô tả khả năng phục vụ nhưng có mẫu số, cách diễn giải và điểm mù khác nhau.

Sau bài học, bạn có thể:

- Giải thích và tính availability theo thời gian (*time-based availability*) và theo yêu cầu (*request-based availability*).
- Nhận biết vì sao cùng một khoảng gián đoạn có thể tạo ra tỷ lệ request thành công rất khác nhau tùy lưu lượng.
- Chọn SLI phù hợp, định nghĩa mẫu số và tiêu chí thành công để đặt SLO có thể kiểm chứng.
- Kết hợp hai phép đo khi kiểm thử lỗi phụ thuộc, quá tải, chạy dài hạn, fault injection và failover.
- Đọc error budget và diễn giải bằng chứng khả dụng cùng độ trễ, tính đúng đắn dữ liệu, RTO và RPO.

## 1. Availability đo điều gì?

Availability trả lời câu hỏi: khi người dùng hoặc hệ thống phụ thuộc cần một chức năng, chức năng đó có sẵn để sử dụng hay không? Một tiến trình còn chạy hoặc một máy chủ trả lời health check chưa đủ để chứng minh dịch vụ khả dụng. Ví dụ, API vẫn trả HTTP 200 nhưng không ghi được đơn hàng vì cơ sở dữ liệu mất kết nối thì chức năng đặt hàng vẫn không khả dụng.

Trước khi tính availability, cần xác định rõ:

- **Chức năng được đo:** đăng nhập, đọc dữ liệu, ghi giao dịch hay toàn bộ hành trình người dùng.
- **Đối tượng đo:** tất cả người dùng, một vùng, một tenant, một endpoint hoặc một nhóm yêu cầu.
- **Điều kiện sẵn sàng:** kết quả nghiệp vụ hợp lệ, ngưỡng phản hồi, khả năng truy cập và các điều kiện phụ thuộc.
- **Cửa sổ đo:** một giờ, một ngày, 7 ngày hoặc 30 ngày.
- **Nguồn dữ liệu:** probe tổng hợp, log/metric/trace từ lưu lượng thực, hoặc kết hợp nhiều nguồn.

Nếu các điều kiện này không thống nhất, hai nhóm có thể báo cáo hai tỷ lệ availability khác nhau dù cùng quan sát một hệ thống.

## 2. Availability theo thời gian

### 2.1. Định nghĩa và công thức

Availability theo thời gian (*time-based availability*) đo phần thời gian mà dịch vụ đáp ứng tiêu chí sẵn sàng trong tổng thời gian quan sát đủ điều kiện.

\[
\text{Availability}_{time} =
\frac{\text{Thời lượng khả dụng}}{\text{Tổng thời lượng quan sát hợp lệ}}\times 100\%
\]

Nếu đo trong một cửa sổ liên tục, có thể tính:

\[
\text{Availability}_{time} =
\frac{T_{window}-T_{unavailable}}{T_{window}}\times 100\%
\]

Trong đó:

- `T_window` là tổng thời lượng của cửa sổ đo sau khi áp dụng quy tắc loại trừ đã công bố.
- `T_unavailable` là tổng thời lượng dịch vụ không đáp ứng tiêu chí sẵn sàng.

Một hệ thống đo theo chu kỳ có thể kiểm tra bằng probe mỗi vài giây hoặc mỗi phút. Mỗi khoảng chỉ được tính là khả dụng nếu probe xác minh được chức năng theo tiêu chí đã định. Cần ghi nhận độ phân giải của phép đo: probe mỗi phút có thể bỏ sót một lần gián đoạn ngắn xảy ra giữa hai lần kiểm tra.

### 2.2. Ví dụ tính theo thời gian

Giả sử một dịch vụ được đo trong 24 giờ và có tổng thời gian không khả dụng là 5 phút:

\[
\frac{1440-5}{1440}\times 100\% \approx 99.6528\%
\]

Như vậy availability theo thời gian trong ngày đó xấp xỉ 99,65%. Phép tính này không phụ thuộc có bao nhiêu người dùng gửi yêu cầu trong 5 phút gián đoạn. Một khoảng mất dịch vụ vào ban đêm và một khoảng mất dịch vụ vào giờ cao điểm có cùng ảnh hưởng đến chỉ số thời gian nếu thời lượng bằng nhau.

### 2.3. Cách xác định thời gian không khả dụng

Nhóm cần định nghĩa trước một khoảng được tính là không khả dụng. Ví dụ:

- Probe không thể hoàn thành một giao dịch kiểm tra đầu-cuối trong thời hạn cho phép.
- Dịch vụ không thể thực hiện chức năng thiết yếu dù endpoint health vẫn trả lời.
- Một vùng hoặc một nhóm người dùng vượt ngưỡng lỗi đã thống nhất.
- Hệ thống trả lời nhưng kết quả không hợp lệ theo tiêu chí nghiệp vụ.

Không nên chỉ dựa vào trạng thái tiến trình. Với dịch vụ ghi đơn hàng, probe phù hợp có thể tạo một giao dịch kiểm tra, xác nhận trạng thái đã lưu và dọn dữ liệu thử nghiệm theo quy trình an toàn. Nếu chỉ ping cổng TCP, phép đo có thể báo “sẵn sàng” trong khi chức năng thật đã hỏng.

**Ưu điểm:** dễ liên hệ với thời lượng gián đoạn, thời gian bảo trì và cam kết uptime; vẫn đo được khi lưu lượng người dùng thấp hoặc không có request.

**Hạn chế:** một khoảng gián đoạn ngắn có thể có trọng số lớn như nhau dù xảy ra lúc ít hay nhiều người dùng cần dịch vụ; kết quả phụ thuộc độ phân giải probe và định nghĩa thế nào là một khoảng unavailable. Chỉ số tổng thể cũng có thể che giấu một vùng nhỏ hoặc một chức năng ít được probe.

## 3. Availability theo yêu cầu

### 3.1. Định nghĩa và công thức

Availability theo yêu cầu (*request-based availability*) đo tỷ lệ yêu cầu hợp lệ được xử lý thành công trong tổng số yêu cầu hợp lệ đã nhận trong cửa sổ đo.

\[
\text{Availability}_{request} =
\frac{\text{Số yêu cầu hợp lệ thành công}}{\text{Tổng số yêu cầu hợp lệ}}\times 100\%
\]

Ví dụ, trong 100.000 yêu cầu hợp lệ có 99.500 yêu cầu thành công:

\[
\frac{99\,500}{100\,000}\times 100\% = 99.5\%
\]

Chỉ số này phản ánh tỷ lệ thao tác thực sự thành công theo lưu lượng đã xảy ra. Một phút lỗi vào giờ cao điểm có thể ảnh hưởng nhiều request hơn một phút lỗi vào giờ thấp điểm.

### 3.2. Định nghĩa request hợp lệ và request thành công

Đây là phần quan trọng nhất của request-based SLI. Nhóm phải ghi rõ mẫu số và điều kiện thành công trước khi thu thập số liệu.

**Request được đưa vào mẫu số** thường là yêu cầu hợp lệ mà dịch vụ có trách nhiệm xử lý. Có thể loại các yêu cầu sai định dạng hoặc lỗi do người gọi vi phạm hợp đồng API, nếu quy tắc đó được công bố nhất quán. Cần thận trọng với HTTP 429: nếu dịch vụ chủ động từ chối do quá tải hoặc giới hạn năng lực của chính dịch vụ, yêu cầu đó thường phải được tính là không thành công từ góc nhìn người dùng.

**Request thành công** cần được định nghĩa theo kết quả quan sát được. Tùy chức năng, tiêu chí có thể gồm:

- Hoàn tất trong giới hạn thời gian được công bố.
- Trả kết quả đúng và đáp ứng hậu điều kiện nghiệp vụ.
- Ghi nhận giao dịch bền vững trước khi xác nhận thành công.
- Không tạo dữ liệu trùng hoặc làm mất dữ liệu đã được xác nhận.

Mã HTTP 2xx có thể là một tín hiệu, nhưng không phải lúc nào cũng đủ. Nếu API trả 200 với nội dung báo lỗi nghiệp vụ hoặc trả xác nhận trước khi dữ liệu được ghi an toàn, phép đo chỉ dựa trên mã trạng thái sẽ đánh giá quá cao availability.

### 3.3. Chọn đơn vị đếm và xử lý retry

Một thao tác của người dùng có thể tạo ra nhiều lần thử do timeout hoặc retry. Vì vậy, cần quyết định đang đo:

- **Request attempt:** từng lần gửi đến dịch vụ. Cách này hữu ích để quan sát tải và lỗi ở tầng giao tiếp.
- **Logical operation:** một ý định nghiệp vụ của người dùng, dù có nhiều lần thử. Cách này phản ánh kết quả cuối cùng mà người dùng nhận được.

Nên theo dõi cả hai khi retry có thể che giấu lỗi. Ví dụ, lần gửi đầu timeout nhưng lần retry thành công: attempt đầu vẫn là một lỗi ở tầng request, trong khi logical operation có thể hoàn tất thành công. Nếu chỉ đếm lần thử thành công cuối cùng, độ tin cậy của đường gọi ban đầu sẽ bị đánh giá quá cao. Nếu chỉ đếm attempt, trải nghiệm cuối cùng của người dùng có thể bị đánh giá thấp hơn thực tế. Đặt tên SLI cho đúng đơn vị đo để tránh nhầm lẫn.

**Ưu điểm:** phản ánh lưu lượng và tác động thực tế lên các thao tác; có thể phân tích theo endpoint, loại nghiệp vụ, vùng và nhóm người dùng.

**Hạn chế:** không có mẫu số khi không có request; lưu lượng lớn có thể chi phối kết quả tổng hợp; tỷ lệ có thể thay đổi theo giờ, mùa vụ hoặc cơ cấu endpoint. Request-based SLI cũng có thể bỏ qua thời gian dịch vụ ngừng khi không ai gửi yêu cầu.

## 4. So sánh trực tiếp hai cách đo

| Tiêu chí | Theo thời gian | Theo yêu cầu |
|---|---|---|
| Câu hỏi | Dịch vụ khả dụng trong bao nhiêu phần trăm thời gian? | Bao nhiêu phần trăm yêu cầu hợp lệ thành công? |
| Tử số | Thời lượng đạt tiêu chí sẵn sàng | Số request hợp lệ thành công |
| Mẫu số | Tổng thời lượng đo hợp lệ | Tổng request hợp lệ |
| Trọng số | Mỗi đơn vị thời gian có trọng số theo thời lượng | Mỗi request được tính theo quy tắc đếm |
| Khi lưu lượng bằng 0 | Vẫn đo được nếu có probe hoặc telemetry | Không có mẫu số để tính tỷ lệ request |
| Nhạy với giờ cao điểm | Không trực tiếp theo số request | Có, nếu lưu lượng cao tạo nhiều request hơn |
| Nguồn đo phổ biến | Synthetic probe, sự kiện trạng thái, kiểm tra đầu-cuối định kỳ | Log, metric, trace hoặc telemetry phía client/server |
| Điểm mù | Có thể bỏ qua số lượng người dùng và mức độ tải tại lúc lỗi | Có thể bỏ qua khoảng không có lưu lượng và bị chi phối bởi cơ cấu request |

Hai chỉ số không thể thay thế trực tiếp cho nhau. Một chỉ số trả lời câu hỏi về thời lượng; chỉ số còn lại trả lời câu hỏi về kết quả của các request đã phát sinh.

## 5. Vì sao cùng một sự cố cho ra hai tỷ lệ khác nhau?

Giả sử dịch vụ ngừng hoạt động đúng 5 phút trong một ngày 24 giờ. Availability theo thời gian luôn là:

\[
\frac{1435}{1440}\times 100\% \approx 99.6528\%
\]

Nhưng request-based availability phụ thuộc số request xảy ra trong 5 phút đó. Giả sử toàn ngày có 1.000.000 request hợp lệ:

| Thời điểm xảy ra lỗi | Request thất bại trong 5 phút | Request thành công | Availability theo request |
|---|---:|---:|---:|
| Giờ cao điểm, 1.000 request/phút | 5.000 | 995.000 | 99,5% |
| Giờ thấp điểm, 10 request/phút | 50 | 999.950 | 99,995% |

Trong ví dụ, tổng request trong ngày được giữ ở mức 1.000.000 để minh họa tác động của số request rơi vào khoảng gián đoạn. Cùng một khoảng ngừng 5 phút tạo ra request availability rất khác nhau. Chỉ số theo thời gian không thể hiện khác biệt đó; chỉ số theo request không thể hiện đầy đủ khoảng thời gian không có người dùng nào gửi yêu cầu.

Một tình huống ngược lại cũng có thể xảy ra: dịch vụ chỉ gián đoạn trong vài giây nhưng đúng lúc có lượng giao dịch rất lớn. Time-based availability có thể vẫn rất cao, trong khi request-based availability giảm đáng kể. Đây là lý do cần xem xét cả hai góc nhìn khi đánh giá dịch vụ có tải biến động.

## 6. Từ availability SLI đến SLO và error budget

*Service Level Indicator (SLI)* là chỉ số đo một khía cạnh chất lượng dịch vụ. *Service Level Objective (SLO)* là mục tiêu cho SLI trong một cửa sổ đo xác định. Cùng tên “availability”, nhưng SLO theo thời gian và SLO theo request cần công thức và error budget riêng.

### 6.1. Error budget theo thời gian

Với SLO time-based là 99,9% trong cửa sổ 30 ngày, thời gian không khả dụng cho phép là:

\[
30\times 24\times 60\times (1-0.999) = 43.2\text{ phút}
\]

| SLO theo thời gian trong 30 ngày | Thời gian unavailable cho phép |
|---:|---:|
| 99,9% | 43,2 phút |
| 99,95% | 21,6 phút |
| 99,99% | 4,32 phút |
| 99,999% | 25,92 giây |

### 6.2. Error budget theo request

Với request-based SLO 99,9%, tỷ lệ request thất bại cho phép là 0,1% số request hợp lệ trong cửa sổ. Nếu có 1.000.000 request hợp lệ, error budget tương ứng là 1.000 request thất bại.

Không thể kết luận rằng 43,2 phút downtime tương đương 1.000 request lỗi. Số request bị ảnh hưởng phụ thuộc lưu lượng tại thời điểm sự cố, còn số phút downtime không phụ thuộc lưu lượng. Nếu nhóm theo dõi cả hai SLO, cần báo cáo hai error budget riêng và xác định điều kiện hành động khi một trong hai gần cạn.

### 6.3. Ví dụ cấu hình SLI/SLO

```yaml
service: order-api
window: 30d
slos:
  availability_time:
    indicator: eligible_time_meeting_end_to_end_readiness
    target: 99.9%
  availability_request:
    indicator: successful_eligible_logical_operations / eligible_logical_operations
    target: 99.9%
    count_service_throttling_as_failure: true
    count_client_invalid_requests: false
  latency:
    indicator: end_to_end_operation_latency
    percentile: p95
    target: <= 500ms
```

Đây là ví dụ minh họa. Trước khi áp dụng, cần thống nhất cách tạo probe, cách xác định request hợp lệ, cách xử lý retry, timeout, yêu cầu bị hủy, mã 4xx/429, giao dịch được xác nhận và các khoảng bảo trì được loại trừ (nếu có). Quy tắc loại trừ phải được công bố trước và áp dụng nhất quán.

## 7. Chọn cách đo theo loại dịch vụ và mục tiêu

**Time-based availability phù hợp khi:**

- Cần báo cáo thời lượng gián đoạn hoặc uptime cho một dịch vụ luôn phải sẵn sàng.
- Lưu lượng thấp, biến động mạnh hoặc có khoảng không phát sinh request.
- Muốn kiểm tra khả năng sẵn sàng liên tục bằng probe độc lập với người dùng.
- Cần đo thời gian phát hiện, thời gian failover và thời gian khôi phục.

**Request-based availability phù hợp khi:**

- Dịch vụ xử lý các request hoặc giao dịch có thể đếm được.
- Cần biết tỷ lệ thao tác thực tế thành công và phân tích theo endpoint/luồng nghiệp vụ.
- Lưu lượng thay đổi theo giờ và muốn đo tác động có trọng số theo request.
- Cần kiểm tra khả năng chịu tải, giới hạn tốc độ và lỗi một phần dưới tải thực tế.

Với dịch vụ quan trọng, nên dùng cả hai. Time-based SLI giúp phát hiện dịch vụ mất khả năng phục vụ kể cả lúc không có traffic; request-based SLI cho thấy có bao nhiêu thao tác bị ảnh hưởng. Bổ sung latency SLI để phát hiện trường hợp request vẫn thành công nhưng quá chậm. Bổ sung correctness/consistency SLI để phát hiện trường hợp phản hồi thành công nhưng dữ liệu sai.

## 8. Các điểm cần kiểm soát khi tính availability

### 8.1. Phạm vi và phân đoạn

Một tỷ lệ tổng hợp toàn hệ thống có thể che giấu sự cố tại một vùng, tenant hoặc endpoint ít lưu lượng. Nên phân tích tối thiểu theo chức năng quan trọng, vùng triển khai, nhóm người dùng và loại thao tác. Khi công bố tỷ lệ toàn cục, vẫn cần giữ khả năng truy ngược đến phân đoạn gây lỗi.

### 8.2. Mẫu số và lưu lượng không hợp lệ

Nếu tùy tiện loại request lỗi khỏi mẫu số, tỷ lệ thành công sẽ bị thổi phồng. Ví dụ, dịch vụ quá tải trả 429 nhưng nhóm loại toàn bộ 429 khỏi mẫu số thì SLI không phản ánh việc người dùng bị từ chối. Ngược lại, yêu cầu sai định dạng do client có thể không nên tính là lỗi availability của dịch vụ. Quy tắc phải dựa trên trách nhiệm của thành phần được đo và được thống nhất trước khi kiểm thử.

### 8.3. Timeout và retry

Timeout phía client có thể xảy ra trong khi server vẫn tiếp tục xử lý. Cần đo kết quả nhìn từ phía caller và đối chiếu trạng thái nghiệp vụ ở phía server để phát hiện thao tác hoàn tất muộn hoặc trùng do retry. Không nên chỉ đếm phản hồi server nếu người gọi đã bỏ cuộc hoặc thao tác không hoàn tất đúng hạn.

### 8.4. Health check và probe tổng hợp

Health check nội bộ có thể xác nhận tiến trình sống nhưng không xác nhận chức năng nghiệp vụ. Probe tổng hợp nên kiểm tra một hành trình đại diện và chạy từ vị trí gần với người dùng. Tuy nhiên, probe cũng cần giới hạn tần suất, dùng dữ liệu thử nghiệm và có cơ chế dọn dữ liệu để tránh tạo tải hoặc ảnh hưởng dữ liệu thật.

### 8.5. Cửa sổ đo và độ phân giải

SLO theo 30 ngày có thể che khuất một đợt lỗi nghiêm trọng kéo dài vài phút. Vì vậy, ngoài cửa sổ SLO, nên xem biểu đồ theo phút/giờ và các cửa sổ ngắn hơn để xác định thời điểm, phạm vi và diễn biến phục hồi. Với time-based SLI lấy mẫu, tần suất probe cần đủ để bắt được loại gián đoạn mà nhóm quan tâm.

### 8.6. Thành công về kỹ thuật và thành công nghiệp vụ

HTTP 2xx, kết nối thành công hoặc health check xanh không chứng minh một giao dịch đúng. Với thao tác ghi dữ liệu, tiêu chí thành công nên kiểm tra xác nhận bền vững, khả năng đọc lại, tính duy nhất và trạng thái cuối cùng. Availability không thay thế chỉ số tính đúng đắn dữ liệu.

## 9. Thiết kế kiểm thử cho hai loại availability

Mỗi bài kiểm thử cần có giả thuyết, tải nền, điều kiện gây lỗi, cửa sổ đo, chỉ số quan sát, điều kiện dừng và tiêu chí phục hồi. Bảng dưới đây gợi ý cách thu thập bằng chứng.

| Kịch bản | Đo theo thời gian | Đo theo request | Kiểm tra bổ sung |
|---|---|---|---|
| Dừng dịch vụ có kiểm soát | Thời điểm bắt đầu/kết thúc unavailable, tổng thời lượng | Số request lỗi trong khoảng dừng | Cảnh báo và thời gian phát hiện |
| Lỗi vào giờ cao điểm và thấp điểm | So sánh thời lượng unavailable | So sánh số lượng và tỷ lệ request lỗi | Phân đoạn theo lưu lượng và chức năng |
| Quá tải | Các khoảng probe không đạt tiêu chí | Tỷ lệ thành công, 429, 5xx, timeout | p95/p99, throughput, queue depth |
| Lỗi một phụ thuộc | Thời gian chức năng bị ảnh hưởng | Request lỗi theo endpoint phụ thuộc | Timeout, retry, circuit breaker, backlog |
| Failover | Khoảng gián đoạn từ lúc phát hiện đến khi chức năng hoạt động ổn định | Request thất bại trong chuyển vùng | Split brain, giao dịch mất/trùng, RTO/RPO |
| Chạy dài hạn (soak test) | Tổng thời lượng đạt tiêu chí qua toàn bài | Tỷ lệ thành công theo từng khoảng thời gian | Xu hướng rò rỉ tài nguyên, độ trễ và backlog |
| Không có traffic | Probe vẫn xác nhận khả năng sẵn sàng | Không có mẫu số request | Ghi nhận rõ “không có traffic”, không tự gán 100% |

### 9.1. Ví dụ kiểm thử failover

Giả sử một API có hai vùng phục vụ. Nhóm chủ động làm một vùng không sẵn sàng trong môi trường kiểm thử:

1. Ghi lại trạng thái sẵn sàng ban đầu và chạy tải nền ổn định.
2. Ghi timestamp khi bắt đầu fault injection.
3. Theo dõi probe đầu-cuối theo chu kỳ để xác định khoảng unavailable.
4. Thu thập request thực tế hoặc request thử nghiệm: tổng số request hợp lệ, số thành công, timeout, 5xx và 429.
5. Ghi thời điểm vùng dự phòng tiếp nhận tải và thời điểm giao dịch kiểm tra hoạt động ổn định.
6. Đối soát giao dịch đã xác nhận trước, trong và sau failover.
7. Tính time-based availability, request-based availability, thời gian phát hiện và RTO; kiểm tra điểm dữ liệu khôi phục theo RPO.

Tiêu chí đạt có thể gồm: chức năng phục hồi trong RTO; request availability không vượt ngưỡng lỗi cho phép; dữ liệu đã xác nhận không bị mất hoặc trùng; không có split brain; và backlog được xử lý trong giới hạn. Không kết luận failover thành công chỉ vì probe trở lại xanh.

## 10. Ví dụ tổng hợp: dịch vụ đặt hàng

Một dịch vụ đặt hàng có thể có các kết quả sau trong cùng cửa sổ 30 ngày:

- Probe đầu-cuối đạt tiêu chí trong 99,95% tổng thời gian.
- Có 10.000.000 logical operation hợp lệ, trong đó 9.998.000 hoàn tất thành công: request-based availability là 99,98%.
- p95 latency của thao tác đặt hàng là 420 ms, trong giới hạn SLO 500 ms.
- Có 12 giao dịch đã xác nhận nhưng chưa đồng bộ sang dịch vụ kho trong thời hạn cho phép; đây là vấn đề consistency cần điều tra dù request availability vẫn cao.

Các con số này minh họa rằng availability cao không tự động chứng minh độ trễ, tính nhất quán hoặc khả năng phục hồi đều đạt yêu cầu. Nhóm cần đọc từng SLI theo đúng định nghĩa và kết hợp chúng để đánh giá độ tin cậy.

## 11. Quy trình lựa chọn và xác minh SLI

1. **Chọn chức năng:** xác định hành trình hoặc API quan trọng cần bảo vệ.
2. **Chọn góc nhìn:** cần đo thời lượng sẵn sàng, kết quả request hay cả hai?
3. **Định nghĩa mẫu số:** tổng thời gian hợp lệ hoặc tập request hợp lệ; ghi rõ quy tắc loại trừ.
4. **Định nghĩa thành công:** kiểm tra kết quả nghiệp vụ, giới hạn thời gian và trạng thái dữ liệu.
5. **Chọn nguồn đo:** probe độc lập, telemetry request hoặc kết hợp.
6. **Đặt cửa sổ và mục tiêu:** SLO, ngưỡng cảnh báo và error budget tương ứng.
7. **Tạo sự cố có kiểm soát:** dừng dịch vụ, làm chậm phụ thuộc, quá tải hoặc failover.
8. **Thu thập bằng chứng:** timestamp, log, metric, trace, số request, probe và dữ liệu đối soát.
9. **Tính và giải thích:** báo cáo riêng time-based và request-based; phân đoạn kết quả và chỉ ra giới hạn phép đo.
10. **Xác minh phục hồi:** kiểm tra chức năng đầu-cuối, backlog, tính nhất quán, RTO và RPO.

## 12. Những sai lầm thường gặp

- **Đồng nhất uptime của máy chủ với availability của chức năng:** bỏ sót lỗi phụ thuộc và lỗi nghiệp vụ.
- **Dùng một tỷ lệ tổng hợp duy nhất:** che giấu lỗi ở vùng hoặc endpoint ít traffic.
- **Tính request success chỉ bằng mã 2xx:** bỏ qua kết quả sai hoặc thao tác chưa được lưu bền vững.
- **Loại 429 khỏi mẫu số dù dịch vụ đang quá tải:** làm tỷ lệ request thành công cao giả tạo.
- **Để retry che mất lỗi lần đầu:** không nhìn thấy độ tin cậy của đường gọi và nguy cơ thao tác trùng.
- **Báo request availability 100% khi không có request:** không có mẫu số thì cần ghi nhận không có dữ liệu và dùng probe độc lập.
- **Quy đổi phút downtime thành số request lỗi cố định:** bỏ qua lưu lượng tại thời điểm sự cố.
- **Chỉ kiểm tra availability sau failover:** bỏ qua tính đúng đắn dữ liệu, backlog, RTO và RPO.

## 13. Checklist hoàn thành

- [ ] Đã giải thích đúng sự khác nhau giữa availability theo thời gian và theo request.
- [ ] Đã tính được cả hai tỷ lệ từ dữ liệu đầu vào.
- [ ] Đã định nghĩa rõ chức năng, cửa sổ đo, mẫu số và tiêu chí thành công.
- [ ] Đã xác định cách xử lý request không hợp lệ, 429, timeout, retry và request bị hủy.
- [ ] Đã kiểm tra trường hợp lưu lượng cao, thấp và không có traffic.
- [ ] Đã phân đoạn theo endpoint, vùng hoặc luồng nghiệp vụ quan trọng.
- [ ] Đã liên kết SLI với SLO và error budget đúng đơn vị đo.
- [ ] Đã kết hợp availability với latency, correctness/consistency và bằng chứng RTO/RPO.
- [ ] Đã lưu log, metric, trace, timestamp và kết quả đối soát để có thể tái kiểm tra.

Time-based availability cho biết dịch vụ sẵn sàng trong bao lâu; request-based availability cho biết bao nhiêu thao tác hợp lệ đã thành công. Dùng đúng định nghĩa và kết hợp hai phép đo giúp nhóm kiểm thử thấy cả thời lượng gián đoạn lẫn tác động thực tế lên lưu lượng, từ đó đánh giá độ tin cậy có căn cứ hơn.
