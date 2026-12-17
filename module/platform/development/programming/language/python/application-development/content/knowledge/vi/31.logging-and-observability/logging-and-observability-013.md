# Xây dựng dashboard, cảnh báo, giới hạn dung lượng và thời gian lưu theo tiêu chí sức khỏe dịch vụ

> **Trọng tâm bài học:** Nối hợp đồng sức khỏe của ứng dụng Python với dashboard, điều kiện cảnh báo và kế hoạch dung lượng, thời gian lưu bằng các phép tính ngoại tuyến trên fixture tổng hợp bất hoạt. **Nguyên tắc cốt lõi:** Giữ đúng mẫu số và độ mới dữ liệu, không biến “không biết” thành “khỏe”, và không hứa giữ bằng chứng lâu hơn khả năng của từng lớp lưu trữ.

## Mục tiêu học tập

- Chuyển yêu cầu sức khỏe dịch vụ thành SLI, SLO và hợp đồng dữ liệu rõ mẫu số.
- Phác thảo dashboard cho API Python, tác vụ nền và công việc dòng lệnh theo lịch.
- Tính ngưỡng cảnh báo từ ngân sách lỗi, xử lý lưu lượng thấp và thiếu dữ liệu.
- Ước lượng dung lượng log, metric và vùng đệm bằng đơn vị nhất quán.
- Chọn thời gian lưu theo nhu cầu điều tra, đo SLO và ngân sách; nhận ra khi hai yêu cầu mâu thuẫn.

## Từ dữ liệu quan sát đến quyết định vận hành

Một ứng dụng Python trả lời được HTTP không có nghĩa là người dùng hoàn thành được công việc. Một worker vẫn chạy có thể đang xử lý tác vụ quá hạn. Một dashboard còn đường biểu diễn có thể chỉ đang hiển thị mẫu cuối cùng từ nhiều phút trước. Ngược lại, CPU cao chưa chắc là sự cố nếu công việc vẫn hoàn thành đúng hạn và hệ thống còn dư địa.

Bài này xây dựng một chuỗi quyết định thống nhất:

```text
Cam kết với người dùng
    → định nghĩa dữ kiện đo và tiêu chí tốt/xấu
    → dashboard để nhận biết tác động và khoanh vùng
    → điều kiện cảnh báo có người chịu trách nhiệm
    → dung lượng đủ giữ bằng chứng trong thời gian cần thiết
    → kiểm tra lại bằng tình huống giả lập
```

Sơ đồ sau diễn tả luồng quyết định trên giấy, không phải pipeline triển khai:

```mermaid
flowchart TD
    A["Hợp đồng sức khỏe: đối tượng, hạn, SLO"] --> B["Fixture: số đếm và độ mới"]
    B --> C{"Dữ liệu đủ tin cậy?"}
    C -->|Có| D["Tính SLI, mẫu số và burn rate"]
    C -->|Không| E["Ghi UNKNOWN, giữ trạng thái đã biết"]
    D --> F["Dashboard: tác động và bằng chứng"]
    E --> F
    D --> G["Đối chiếu chính sách cảnh báo bất hoạt"]
    F --> H["Chọn bằng chứng và thời gian cần giữ"]
    G --> H
    H --> I["Tính riêng log, metric và vùng đệm"]
    I --> J["Nghiệm thu ngoại tuyến: đủ dung lượng và xử lý biên"]
    J -->|Chưa đáp ứng| A
```

Dashboard trả lời “đang xảy ra chuyện gì?”. Cảnh báo trả lời “điều gì đáng làm gián đoạn người trực?”. Giới hạn dung lượng bảo vệ cả dịch vụ lẫn hệ thống quan sát. Thời gian lưu quyết định sau này còn trả lời được câu hỏi nào. Bốn phần không nên được thiết kế độc lập.

### Phạm vi thực hành an toàn

Toàn bộ tên dịch vụ, số liệu, trạng thái và định mức dưới đây là **fixture tổng hợp, bất hoạt, do người học sở hữu**. Mốc thời gian là thời gian tương đối của bộ đề. Không có endpoint, tài khoản, máy chủ, dữ liệu người dùng hay kênh nhận thông báo thật.

Bài chỉ yêu cầu đọc bảng, vẽ bố cục và tính kết quả ngoại tuyến. Các khối `text` và `csv` là tài liệu để đối chiếu, không phải cấu hình nhập vào công cụ. Không tạo dashboard trên hệ thống ngoài, không tạo hoặc gửi cảnh báo thật, không chạy dịch vụ, không gây tải, không sửa giới hạn hệ thống và không xóa dữ liệu. Những phương án vận hành được nêu là quyết định thiết kế cần được đánh giá riêng trước bất kỳ triển khai thực tế nào.

## 1. Viết hợp đồng sức khỏe trước khi chọn biểu đồ

### 1.1. Tình huống xuyên suốt

Ứng dụng giả định `report-api-demo` gồm:

- Một API Python phục vụ yêu cầu đọc báo cáo.
- Các worker WSGI hoặc ASGI xử lý HTTP; bài không phụ thuộc framework cụ thể.
- Một hàng đợi cho tác vụ tạo báo cáo dài.
- Một cơ sở dữ liệu dùng chung.
- Một công việc dòng lệnh theo lịch để tổng hợp số liệu hằng ngày.

Một yêu cầu đã được API chấp nhận vào hàng đợi chưa đồng nghĩa báo cáo đã được tạo xong. Vì vậy, tách sức khỏe HTTP, sức khỏe công việc bất đồng bộ và sức khỏe công việc theo lịch.

| Luồng công việc | Điều người dùng cần | SLI đề xuất trong fixture | Mục tiêu giả định |
|---|---|---|---|
| Đọc báo cáo đồng bộ | Nhận được phản hồi hợp lệ | Số yêu cầu thành công / số yêu cầu đủ điều kiện | Ít nhất 99,9% trong 30 ngày |
| Đọc báo cáo đồng bộ | Nhận thành công và đủ nhanh | Số yêu cầu thành công trong không quá 300 ms / số yêu cầu đủ điều kiện | Ít nhất 99% trong 30 ngày |
| Tạo báo cáo nền | Có kết quả trước hạn | Số job hoàn thành thành công trong 120 giây / số job đủ điều kiện đã đến hạn đánh giá | Ít nhất 99% trong 30 ngày |
| Tổng hợp theo lịch | Có bản tổng hợp cho ngày cần dùng | Số kỳ có kết quả hợp lệ trước hạn / số kỳ phải có kết quả | Kết quả sẵn sàng trước hạn giả định của từng kỳ |

Các con số này là lựa chọn của tình huống, **không phải ngưỡng mặc định cho mọi ứng dụng Python**. Nếu nghiệp vụ chỉ cần báo cáo trong vài giờ, việc báo động sau 120 giây có thể gây nhiễu. Nếu một CLI chỉ chạy vài lần mỗi tuần, tỷ lệ lỗi HTTP không phải SLI thích hợp cho CLI đó.

### 1.2. Ghi rõ đối tượng được đếm

Hợp đồng đo cho luồng đọc báo cáo trong bài:

- Đơn vị là một lần phục vụ yêu cầu nhìn từ biên dịch vụ, không phải từng lần thử kết nối DB.
- Loại trừ health check, metric scrape và yêu cầu sai hợp đồng đã được xác định trước. Vẫn trình bày số lượng bị loại ở dashboard phụ.
- Lỗi phía dịch vụ và timeout nhìn từ biên đều là yêu cầu xấu. Không bỏ timeout chỉ vì ứng dụng không ghi được access log kết thúc.
- “Thành công” là có kết quả hợp lệ theo nghiệp vụ. Không tự xem mọi HTTP 200 là đúng nếu body chứa trạng thái thất bại.
- Với SLI “thành công và nhanh”, một yêu cầu lỗi dù phản hồi trong 10 ms vẫn là xấu.
- Các cửa sổ dùng cùng cách phân loại và cùng điểm quan sát. Không ghép mẫu số từ proxy với tử số ứng dụng nếu phạm vi chưa được đối soát.

Ký hiệu trong một cửa sổ:

```text
N = số yêu cầu đủ điều kiện
B = số yêu cầu không thành công
G = số yêu cầu thành công và thời gian ≤ 0,300 giây

availability = (N − B) / N
error_ratio  = B / N
fast_success_ratio = G / N
bad_fast_ratio     = (N − G) / N
```

Các tỷ lệ chỉ có giá trị khi `N > 0` và dữ liệu đủ tin cậy. Khi `N = 0`, ghi “không có lưu lượng trong cửa sổ”, không điền 100% thành công. Khi không biết `N` do mất dữ liệu, ghi “không xác định”, không điền 0.

Hai SLI HTTP có phần giao: yêu cầu thất bại thuộc nhóm xấu của cả hai. Không cộng hai tỷ lệ xấu để suy ra “tổng tỷ lệ sự cố”. Cũng không cộng phần trăm ngân sách lỗi của hai SLO khác nhau.

### 1.3. Đếm đúng công việc bất đồng bộ và công việc theo lịch

Đối với tác vụ nền, chỉ chia “job hoàn thành trong 5 phút vừa qua” cho “job nhận trong 5 phút vừa qua” có thể cho kết quả sai. Hai tập này không cùng cohort: job vừa nhận chưa có đủ 120 giây để đánh giá, còn job vừa xong có thể được nhận từ trước.

Một cách xác định rõ ràng cho fixture:

1. Mỗi job có mốc chấp nhận và hạn bằng mốc chấp nhận cộng 120 giây.
2. Tại thời điểm đánh giá, chỉ xét job đã đến hạn.
3. Job có kết quả thành công trước hoặc đúng hạn là tốt.
4. Job lỗi, xong trễ hoặc vẫn chưa có kết quả khi đến hạn là xấu.
5. Retry là lần thử của cùng job logic; không đếm lại thành nhiều job tốt hoặc xấu.

Bên cạnh SLI theo cohort, dashboard cần tuổi job chưa xong lâu nhất và số job đã quá hạn. Độ dài hàng đợi bằng 100 có thể bình thường với hệ thống xử lý hàng nghìn job mỗi giây, nhưng rất đáng ngại nếu tốc độ xử lý chỉ là một job mỗi phút.

Đối với CLI theo lịch, đo thời điểm thành công cuối, độ trễ so với hạn, thời gian chạy và tính hợp lệ của đầu ra. Tiến trình đã thoát với mã thành công nhưng thiếu bản tổng hợp cần dùng vẫn không đáp ứng hợp đồng nghiệp vụ.

## 2. Chuẩn hóa tín hiệu từ ứng dụng Python

### 2.1. Danh mục tín hiệu tối thiểu

Tên metric sau chỉ là từ điển thiết kế. Không có bước instrument hay thu thập dữ liệu thật trong bài.

| Tín hiệu | Loại dữ liệu phù hợp | Phạm vi, đơn vị | Quyết định được hỗ trợ |
|---|---|---|---|
| Số yêu cầu đủ điều kiện và kết quả | Counter | Theo dịch vụ, route mẫu, nhóm kết quả | Lưu lượng và tỷ lệ lỗi có trọng số |
| Thời gian phục vụ | Histogram hoặc phân bố tương đương | Giây, cùng điểm đo ở mọi worker | Tỷ lệ đạt hạn, phân vị phục vụ điều tra |
| Số request đang xử lý | Gauge | Request | Nhận biết lượng việc đang giữ tài nguyên |
| Tuổi job cũ nhất chưa xong | Gauge | Giây | Nhận biết nguy cơ trễ hạn |
| Job đến hạn, tốt, xấu | Counter theo quy ước cohort | Job logic | SLI công việc nền |
| Kết nối DB đang dùng / giới hạn | Gauge | Kết nối | Nhận biết bão hòa pool |
| Thời gian chờ lấy kết nối | Phân bố thời gian | Giây | Phân biệt chờ pool với thời gian chạy truy vấn |
| Thời điểm tổng hợp thành công cuối | Mốc thời gian | Thời gian thống nhất | Kiểm tra hạn dữ liệu đầu ra |
| Bytes log phát sinh, mất log, hàng đợi collector | Counter và gauge | Byte, bản ghi, giây | Dự báo dung lượng và chất lượng bằng chứng |
| Độ mới của dữ liệu quan sát | Mốc mẫu và độ trễ ingest | Giây | Biết có thể tin dashboard hay không |

Sự cố có thể xảy ra trước khi request đến Python. Vì vậy, từ điển đo phải chỉ rõ dữ liệu ở biên nào bao phủ trường hợp lỗi nào. “Số exception trong Python” thường không phải toàn bộ số yêu cầu xấu mà người dùng nhìn thấy.

### 2.2. Tổng hợp đúng giữa nhiều worker

Nếu worker A có 1 lỗi trong 10 request và worker B có 1 lỗi trong 990 request:

```text
Sai:  (10% + 0,1010…%) / 2 ≈ 5,0505%
Đúng: (1 + 1) / (10 + 990) = 0,2%
```

Tổng hợp số đếm rồi mới chia. Với counter tích lũy, cần lấy mức tăng hoặc tốc độ theo từng chuỗi có xử lý reset, sau đó mới tổng hợp; không trừ cơ học hai tổng toàn cụm khi worker có thể khởi động lại. Fixture trong bài đã cho số đếm theo cửa sổ nên không cần suy mức tăng từ counter.

Không lấy trung bình p95 của các worker để thành p95 của dịch vụ. Muốn suy phân vị chung từ histogram phải tổng hợp phân bố tương thích rồi tính phân vị. Phân vị đã tính sẵn từ summary không có phép gộp tương đương đơn giản. Xem [Prometheus: Histograms and summaries](https://prometheus.io/docs/practices/histograms/).

Nếu mục tiêu là “99% thành công trong 300 ms”, nên giữ trực tiếp số đếm đáp ứng điều kiện đó hoặc một phân bố đủ phân giải tại mốc cần xét. Chỉ một số p95 không chứng minh được SLO 99%. Một biểu đồ trung bình 80 ms cũng không bác bỏ việc một phần người dùng phải chờ nhiều giây.

### 2.3. Kiểm soát cardinality ngay từ từ điển đo

Một chuỗi thời gian được xác định bởi tên metric và bộ nhãn. Nhãn có miền giá trị không giới hạn làm số chuỗi và chi phí tăng khó dự đoán. Prometheus khuyến nghị tránh các chiều như user ID hoặc email trong nhãn metric. Xem [Metric and label naming](https://prometheus.io/docs/practices/naming/).

Quy ước của fixture:

- Dùng route mẫu `/reports/{report_id}`, không dùng đường dẫn chứa từng mã báo cáo.
- Nhãn gồm `service`, `environment`, `route`, `method`, nhóm `outcome` nếu có ý nghĩa.
- Request ID và trace ID, nếu cần, thuộc dữ liệu điều tra có kiểm soát; không làm nhãn phân nhóm metric.
- Chỉ đưa phiên bản phát hành vào nơi có vòng đời và chi phí được kiểm soát; annotation trên trục thời gian có thể đủ cho câu hỏi “sau đợt phát hành nào?”.

Ví dụ cận trên lý thuyết của một counter có 8 route, 2 method, 5 nhóm kết quả, 3 môi trường và 4 instance trong mỗi môi trường:

```text
8 × 2 × 5 × 3 × 4 = 960 tổ hợp nhãn
```

Đây là cận theo tích Descartes, không khẳng định mọi tổ hợp đều xuất hiện. Không nhân thêm số request trong ngày vì số request làm counter tăng, không tự sinh chuỗi mới. Nhưng nếu gắn một giá trị request ID mới vào mỗi request thì xuất hiện churn chuỗi liên tục.

Đối với một classic histogram giả định không có nhãn `outcome`, nếu có 8 bucket tính cả `+Inf`, cộng `_sum` và `_count`, cận số chuỗi là:

```text
Nhóm nhãn: 8 × 2 × 3 × 4 = 192
Chuỗi:     192 × (8 + 2) = 1.920
```

Cách nhân này dành cho classic histogram của ví dụ; không áp nguyên sang native histogram hay kiểu lưu trữ khác. Số chuỗi, tần suất lấy mẫu và cấu trúc mẫu đều cần có trong mô hình chi phí.

## 3. Thiết kế dashboard từ câu hỏi của người trực

### 3.1. Ba tầng thông tin

**Tầng 1: tác động và độ tin cậy của dữ liệu.** Người đọc cần biết phạm vi đang xem, có bao nhiêu người dùng hoặc yêu cầu bị ảnh hưởng, SLI nào xấu, dữ liệu mới đến đâu. Luôn hiển thị dịch vụ, môi trường, múi giờ, cửa sổ và thời điểm mẫu mới nhất.

**Tầng 2: khoanh vùng.** Phân tách route hoặc nhóm tác vụ quan trọng, so sánh phiên bản phát hành, lưu lượng, lỗi và độ trễ. Số tổng có thể che một route ít lưu lượng nhưng quan trọng; dùng hợp đồng sức khỏe riêng nếu route đó có yêu cầu riêng.

**Tầng 3: nguyên nhân và bằng chứng.** Trình bày pool DB, thời gian chờ, worker, event-loop lag nếu phù hợp mô hình ASGI, hàng đợi và tài nguyên. Cho phép nối sang mẫu log hoặc trace đã được lọc, không đưa payload nhạy cảm vào panel tổng quan.

```text
┌────────────────────────────────────────────────────────────┐
│ report-api-demo | fixture | cửa sổ 5 phút | dữ liệu mới: 20s │
├───────────────────┬───────────────────┬────────────────────┤
│ Request/s + N     │ Thành công %      │ Thành công ≤300ms %│
├───────────────────┴───────────────────┴────────────────────┤
│ Lỗi theo thời gian + phân chia route quan trọng             │
│ Tỷ lệ đạt hạn + phân bố thời gian + mốc phát hành giả định   │
├─────────────────────────────┬──────────────────────────────┤
│ Job quá hạn, tuổi lớn nhất   │ Pool DB, chờ DB, worker      │
├─────────────────────────────┴──────────────────────────────┤
│ Ingest lag | dữ liệu mất | dung lượng | số ngày còn truy vấn │
└────────────────────────────────────────────────────────────┘
```

Không buộc mọi panel dùng cùng phép tổng hợp. Counter theo cửa sổ cần số tăng; mức pool có thể cần giá trị hiện tại và đỉnh; thời gian thành công cuối cần so với thời điểm hiện tại của fixture. Nhãn đơn vị và cách tổng hợp phải đủ rõ để người khác tái tính được con số.

### 3.2. Quy tắc hiển thị tránh “xanh giả”

- Panel phần trăm đi kèm mẫu số. “50% lỗi” trên 2 request không giống trên 200.000 request.
- Vẽ đường mục tiêu bên cạnh giá trị; chú thích mục tiêu theo tháng khác ngưỡng cảnh báo nhanh.
- Để khoảng trống khi dữ liệu thiếu. Không nối đường qua quãng mất dữ liệu mà không có dấu hiệu.
- Màu xám hoặc trạng thái chữ cho “không xác định”; không dùng màu xanh như khi đã đo được khỏe.
- Biểu đồ nên có trục và đơn vị ổn định. Ghi rõ dùng byte thập phân hay đơn vị nhị phân.
- Tách dữ liệu quan sát thực tế khỏi dự báo, dữ liệu mô phỏng khỏi dữ liệu thật.
- Không để bộ lọc do người xem chọn ngầm thay đổi ý nghĩa một cảnh báo đã định nghĩa cho toàn dịch vụ.

### 3.3. Fixture dashboard và phép tính mong đợi

Hai dòng dưới là số đếm tại cùng một thời điểm đánh giá. Cửa sổ 5 phút nằm trong cửa sổ 60 phút, **không cộng hai dòng**. Dữ liệu đầy đủ, cùng phạm vi, không có counter reset cần xử lý.

```csv
window_minutes,eligible_requests,failed_requests,fast_success_requests
60,720000,14400,690000
5,60000,1800,56000
```

Dữ kiện bổ sung cho panel hiện tại:

```text
Mẫu quan sát gần nhất cách thời điểm đánh giá: 20 giây
Ngưỡng độ mới chấp nhận cho fixture:           60 giây
Pool DB đang dùng / tối đa:                   18 / 20 kết nối
Tuổi job chưa xong lâu nhất:                  85 giây
Số job đã quá hạn 120 giây:                   0
```

Ở cửa sổ 5 phút, dashboard phải cho:

| Đại lượng | Tính toán | Kết quả |
|---|---|---|
| Lưu lượng trung bình | 60.000 / 300 giây | 200 request/s |
| Tỷ lệ lỗi | 1.800 / 60.000 | 3% |
| Tỷ lệ thành công | 58.200 / 60.000 | 97% |
| Tỷ lệ thành công và nhanh | 56.000 / 60.000 | Khoảng 93,3333% |
| Số yêu cầu xấu theo tiêu chí nhanh | 60.000 − 56.000 | 4.000 |
| Thành công nhưng chậm | 58.200 − 56.000 | 2.200 |
| Mức dùng pool | 18 / 20 | 90% |

Kết luận đúng là người dùng đang chịu tỷ lệ thất bại và trễ cao trong cửa sổ ngắn. Pool gần giới hạn là một hướng điều tra, chưa phải bằng chứng nguyên nhân. Job chưa quá hạn theo snapshot, nhưng chưa đủ để chứng minh SLO job trong 30 ngày đạt mục tiêu.

Không thể suy ra p95 hay p99 chính xác từ hai số đếm “tất cả” và “thành công trong 300 ms”. Panel phân vị phải ghi thiếu dữ liệu nếu fixture không cấp phân bố. Không tự điền một phân vị để dashboard trông đầy đủ.

## 4. Chuyển sức khỏe dịch vụ thành chính sách cảnh báo

### 4.1. Chọn điều đáng làm gián đoạn người trực

Một cảnh báo cần có tác động, người chịu trách nhiệm và việc có thể làm. Prometheus khuyến nghị tập trung vào triệu chứng người dùng nhìn thấy, giữ cảnh báo đơn giản và có dashboard hỗ trợ tìm nguyên nhân. Xem [Prometheus: Alerting](https://prometheus.io/docs/practices/alerting/).

Trong thiết kế của tình huống:

| Quan sát | Cách xử lý dự kiến trên giấy | Lý do |
|---|---|---|
| Người dùng lỗi nhiều, ngân sách lỗi bị tiêu thụ nhanh | Mức cần phản ứng ngay | Tác động đã hiện hữu |
| Job sắp hoặc đã vượt hạn nghiệp vụ | Mức theo tác động và thời gian còn lại | Tiến trình còn sống không bảo đảm đầu ra đúng hạn |
| Dự báo vùng đệm hết trước thời gian phục hồi dự kiến | Mức cần xử lý sớm | Có nguy cơ mất bằng chứng hoặc gây cạn đĩa |
| CPU cao nhưng SLI tốt và còn dư địa | Panel điều tra, chưa tự nâng thành báo động khẩn | Chưa chứng minh tác động |
| Lỗi đơn lẻ ở dependency nhưng request cuối vẫn thành công | Ghi nhận để phân tích xu hướng | Tránh báo trùng nhiều tầng cho một hiện tượng |
| Mất dữ liệu quan sát | Trạng thái riêng, đánh giá theo mức mất khả năng quan sát | Không biết sức khỏe không đồng nghĩa khỏe |

“Mức cần phản ứng ngay” ở đây chỉ là nhãn của kết quả mô phỏng, không gửi tới bất kỳ ai.

### 4.2. Ngân sách lỗi và tốc độ tiêu thụ

Với mục tiêu availability 99,9%, phần lỗi cho phép là:

```text
q = 1 − 0,999 = 0,001 = 0,1%

burn_rate = error_ratio / q
```

Burn rate bằng 1 nghĩa là tỷ lệ lỗi trong cửa sổ đang bằng phần lỗi cho phép. Burn rate bằng 20 nghĩa là tỷ lệ đó cao gấp 20 lần, không có nghĩa “đã tiêu thụ 20% ngân sách tháng”. Ngân sách còn lại cần số lỗi và số yêu cầu của cả kỳ SLO.

Để chọn một ngưỡng thiết kế, có thể quy đổi phần ngân sách muốn bảo vệ trong một khoảng thời gian. Với kỳ 30 ngày, `T = 720 giờ`, cửa sổ dài `w = 1 giờ`, mức tiêu thụ dự kiến `f = 2%`:

```text
r = f × T / w = 0,02 × 720 / 1 = 14,4
Ngưỡng tỷ lệ lỗi tương ứng = 14,4 × 0,001 = 0,0144 = 1,44%
```

Đây là quy đổi theo thời gian để chọn chính sách khi lưu lượng tương đối đều. Với SLO theo request và lưu lượng biến động, phần ngân sách thực đã tiêu thụ là `số lỗi trong cửa sổ / ngân sách lỗi tính theo tổng request của kỳ`, không mặc nhiên bằng `r × w / T`.

Cách cảnh báo theo burn rate và kết hợp cửa sổ dài/ngắn được trình bày trong [Google SRE Workbook: Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/). Bài này dùng ý tưởng đó cho số liệu tổng hợp, không cung cấp quy tắc vận hành sẵn dùng.

### 4.3. Đặc tả bất hoạt cho fixture HTTP

Đây là hợp đồng tính toán riêng của bài, **không phải Prometheus rule, Grafana provisioning hay cấu hình gửi thông báo**:

```text
Tên chính sách mô phỏng: HTTP_AVAILABILITY_FAST_BURN_DEMO
Mẫu số:                  request đủ điều kiện theo hợp đồng ở mục 1
Ngân sách lỗi:           q = 0,001
Cửa sổ dài / ngắn:       60 phút / 5 phút
Điều kiện tỷ lệ:         burn_60m ≥ 14,4 VÀ burn_5m ≥ 14,4
Điều kiện đủ mẫu:        N_60m ≥ 1.000 VÀ N_5m ≥ 100
Điều kiện độ mới:        mẫu gần nhất không quá 60 giây
Dữ liệu mất/lỗi đọc:     UNKNOWN, không đổi thành khỏe
Không có request:        NO_TRAFFIC, không thực hiện phép chia
Kết quả:                 chỉ ghi trạng thái vào bảng đáp án ngoại tuyến
```

Ngưỡng đủ mẫu là giả định sư phạm, không phải kiểm định thống kê hoặc khuyến nghị chung. Cửa sổ dài xác nhận mức lỗi đáng kể; cửa sổ ngắn xác nhận hiện tượng vẫn đang tiếp diễn. Hai điều kiện là **VÀ**, không phải HOẶC.

Trên fixture dashboard:

```text
burn_60m = (14.400 / 720.000) / 0,001 = 20
burn_5m  = (1.800 / 60.000) / 0,001   = 30
```

Cả hai vượt 14,4, đủ mẫu và dữ liệu mới nên kết quả là `BREACH`: thỏa điều kiện xấu của chính sách mô phỏng. Đây chưa phải khẳng định một hệ thống thật đã phát cảnh báo.

Đối với SLO “99% thành công và nhanh”, ngân sách xấu là 1%, không phải 0,1%:

```text
burn_fast_60m = (30.000 / 720.000) / 0,01 ≈ 4,1667
burn_fast_5m  = (4.000 / 60.000) / 0,01    ≈ 6,6667
```

Không lấy ngân sách của availability để chia cho tỷ lệ chậm, và không dùng `B` thay cho `N − G` khi đánh giá SLI thành công và nhanh. Một SLO khác cần chính sách riêng được chọn theo tác động của nó.

### 4.4. Cửa sổ đánh giá không phải thời gian chờ xác nhận

Ba đại lượng dễ bị nhầm:

- **Cửa sổ dữ liệu:** ví dụ 5 phút dùng để tính tỷ lệ.
- **Chu kỳ đánh giá:** bao lâu tính lại một lần.
- **Thời gian chờ xác nhận:** điều kiện phải giữ bao lâu trước khi chuyển thành trạng thái cần thông báo.

Cửa sổ 5 phút không có nghĩa sự cố luôn được phát hiện sau đúng 5 phút. Độ trễ còn phụ thuộc tỷ lệ lỗi, thời điểm lấy mẫu, ingest, nhịp đánh giá và thời gian chờ. Cộng thêm mọi khoảng chờ một cách tùy tiện có thể làm chậm phản ứng quá mức.

Để hình dung chống dao động mà không phụ thuộc engine, dùng máy trạng thái sư phạm sau:

```text
NORMAL
  → PENDING khi lần đánh giá đủ dữ liệu đầu tiên có BREACH
PENDING
  → FIRING khi lần đánh giá đủ dữ liệu kế tiếp vẫn BREACH
  → NORMAL nếu lần kế tiếp đủ dữ liệu và không BREACH
FIRING
  → RECOVERING khi lần đánh giá đủ dữ liệu đầu tiên không BREACH
RECOVERING
  → NORMAL sau lần đánh giá đủ dữ liệu kế tiếp vẫn không BREACH
  → FIRING nếu BREACH trở lại
Bất kỳ trạng thái nào
  → UNKNOWN khi mất điều kiện tin cậy dữ liệu
```

Ở `UNKNOWN`, không tuyên bố sự cố đã phục hồi. Lưu riêng trạng thái đã biết gần nhất để người đọc biết trước lúc mù dữ liệu đang có vấn đề gì; khi có lại dữ liệu, bắt đầu xác nhận lại từ kết quả mới. Đây là quy ước của fixture, không mô tả mặc định của một công cụ cụ thể.

Nếu dùng số lần đánh giá liên tiếp, phải biết khoảng cách giữa các lần. Hai lần cách nhau một giây không tương đương hai lần cách nhau một phút. Khi triển khai ở một công cụ khác, các chuyển trạng thái, mất chuỗi và khoảng chờ cần được ánh xạ, kiểm chứng riêng.

### 4.5. Thiếu dữ liệu, lưu lượng thấp và lỗi truy vấn

Tách ít nhất các tình huống sau:

| Tình huống | Điều đã biết | Không được suy ra |
|---|---|---|
| Có mẫu mới, bộ đếm không tăng | Không có request theo nguồn đo đó | Mọi luồng nghiệp vụ đều khỏe |
| Không còn mẫu mới | Nguồn quan sát thiếu hoặc trễ | Tỷ lệ lỗi bằng 0 |
| Truy vấn đọc dữ liệu thất bại | Không tính được điều kiện | Dịch vụ đã phục hồi |
| Còn mẫu nhưng một instance biến mất | Tập chuỗi thay đổi | Năng lực không đổi hoặc chỉ có ít request hơn |
| Có ít request, một request lỗi | Tỷ lệ cao nhưng bằng chứng ít | Có thể bỏ qua mọi lỗi trên dịch vụ ít lưu lượng |

Grafana phân biệt `No Data` khi truy vấn thành công nhưng không có điểm dữ liệu và `Error` khi việc đánh giá truy vấn thất bại; các trạng thái đặc biệt này áp dụng cho Grafana-managed alert rules. Xem [Grafana: No Data and Error states](https://grafana.com/docs/grafana/latest/alerting/fundamentals/alert-rule-evaluation/nodata-and-error-states/). Không giả định hệ thống khác có cùng ngữ nghĩa hoặc cùng mặc định.

Đối với dịch vụ ít lưu lượng, điều kiện đủ mẫu có thể khiến cảnh báo theo tỷ lệ không bao giờ đủ điều kiện. Cần chọn tín hiệu khác gắn với hợp đồng: kỳ chạy không có kết quả, job vượt hạn, hoặc kiểm tra tổng hợp do chủ sở hữu cho phép trong một thiết kế riêng. Trong bài không tạo hay thực hiện kiểm tra nào. Quan trọng là ghi rõ khoảng trống phát hiện, không đổi chữ “thiếu mẫu” thành “bình thường”.

### 4.6. Nội dung, phân nhóm và trách nhiệm

Một kết quả cảnh báo hữu ích cần đủ thông tin để hành động mà không bắt người nhận đoán ngữ cảnh:

```text
Kết quả mô phỏng:       FIRING
Dịch vụ/phạm vi:        report-api-demo / fixture / luồng đọc báo cáo
Tác động quan sát:      1.800 / 60.000 request thất bại trong 5 phút
Tỷ lệ và ngưỡng:        burn 5m = 30, burn 60m = 20; ngưỡng = 14,4
Độ mới:                20 giây
Nhóm chịu trách nhiệm: demo-application-owner (chỉ là nhãn)
Bằng chứng liên quan:  bảng dashboard và fixture của bài
Bước đầu trên giấy:    kiểm tra phạm vi lỗi, mốc thay đổi, độ mới và pool DB
Điều kiện kết thúc:    dữ liệu đủ tin cậy và tiêu chí phục hồi đã thỏa
```

Phân nhóm theo dịch vụ, môi trường và triệu chứng; không mặc định mỗi pod tạo một thông báo độc lập cho cùng ảnh hưởng toàn dịch vụ. Chỉ tách route, tenant class hay vùng nếu cần người xử lý khác hoặc có SLO khác. Không đưa request ID vào khóa phân nhóm.

Thiết kế cũng cần chủ sở hữu, mức ưu tiên, cách bàn giao, thời điểm xem lại và quy tắc kết thúc khoảng bảo trì. Một khoảng tạm ngưng thông báo không sửa được SLI. Với fixture chỉ ghi những trường này vào tài liệu, không tạo kênh liên lạc hay cơ chế im lặng thật.

## 5. Tính dung lượng bằng mô hình có đơn vị

### 5.1. Phân biệt các lớp dữ liệu

Không lấy kích thước log thô để suy thẳng ra tổng đĩa. Các lớp có thể khác nhau:

```text
Ứng dụng tạo bản ghi
    → bộ đệm cục bộ chưa nén
    → dữ liệu đã truyền
    → payload lưu trữ sau nén
    → index và metadata
    → bản sao
    → khoảng trống cho hoạt động và tăng trưởng
```

Ngoài đĩa còn có băng thông ingest, khả năng ghi, độ trễ truy vấn, CPU nén, bộ nhớ cho chuỗi metric và hàng đợi. Tăng thời gian lưu không giải quyết được bộ đệm đã đầy trước khi dữ liệu đến kho lưu trữ.

Trong toàn bộ phép tính dưới đây:

- `1 GB = 1.000.000.000 byte`; không đổi ngầm sang GiB.
- `1 ngày = 86.400 giây`.
- Các tốc độ là trung bình dài hạn, trừ khi ghi rõ là đỉnh.
- Hệ số nén, index, metadata và dự phòng đều là giả định fixture, không phải benchmark của sản phẩm.
- “Chừa 25% dung lượng tổng” nghĩa là dữ liệu được dùng tối đa 75% dung lượng cấp phát. Phải chia cho `0,75`, không chỉ nhân `1,25`.

### 5.2. Fixture log: từ request/s đến GB cần cấp phát

Dữ kiện toàn bộ dịch vụ, **đã cộng mọi worker**, chưa có replication:

| Tham số | Giá trị giả định |
|---|---:|
| Lưu lượng trung bình | 1.000 request/s |
| Số sự kiện log trung bình cho mỗi request | 0,5 |
| Sự kiện nền ngoài request | 20 sự kiện/s |
| Kích thước trung bình một sự kiện sau serialize UTF-8, kể cả phân cách | 900 byte |
| Payload sau nén / payload thô | 0,35 |
| Index | 25% payload đã nén |
| Metadata bổ sung | 1 GB/ngày cho một bản sao |
| Số bản sao độc lập | 2 |
| Thời gian lưu lớp nóng | 7 ngày |
| Khoảng trống dự phòng | 25% dung lượng được cấp |

Phép tính mong đợi:

```text
Sự kiện/s = 1.000 × 0,5 + 20 = 520
Byte thô/s = 520 × 900 = 468.000

Thô/ngày = 468.000 × 86.400
          = 40.435.200.000 byte = 40,4352 GB

Payload nén/ngày = 40,4352 × 0,35 = 14,15232 GB
Một bản sao/ngày = 14,15232 × 1,25 + 1 = 18,6904 GB

Dữ liệu 7 ngày, 2 bản sao = 18,6904 × 7 × 2 = 261,6656 GB
Cấp phát tối thiểu theo mô hình = 261,6656 / 0,75
                               ≈ 348,8875 GB
```

Làm tròn lên khoảng **349 GB** là kết quả số học của mô hình, không phải cam kết đủ cho vận hành thực. Còn phải xem hệ số tăng trưởng, chu kỳ compaction, giới hạn của từng node, thời gian không liên lạc được với kho và sự thay đổi kích thước bản ghi khi có lỗi. Không nhân thêm số worker lần nữa vì tốc độ đầu vào đã là tổng dịch vụ.

Nếu tổng ngân sách cấp phát chỉ là 400 GB, số ngày nguyên tối đa theo đúng các giả định trên:

```text
Dung lượng được phép dùng = 400 × 0,75 = 300 GB
Số ngày = floor(300 / (18,6904 × 2)) = 8 ngày
```

Kế hoạch 7 ngày vừa mô hình này. Kế hoạch 30 ngày thì cần:

```text
18,6904 × 30 × 2 / 0,75 = 1.495,232 GB
```

Không thể tuyên bố 400 GB đáp ứng 30 ngày chỉ vì đặt một trường thời gian lưu là 30 ngày. Cần thay đổi ngân sách, khối lượng dữ liệu, phân tầng hoặc yêu cầu lưu, rồi tính lại. Không tự giảm chất lượng bằng chứng quan trọng chỉ để khớp một số ngày mong muốn.

### 5.3. Vùng đệm là một bài toán riêng

Giả sử thiết kế dành 12 GB dung lượng vật lý riêng cho vùng đệm log chưa nén, trong đó chỉ được dùng 9 GB để chừa 25%. Dùng tốc độ thô từ fixture:

```text
Thời gian chứa ở trung bình = 9.000.000.000 / 468.000
                            ≈ 19.230,77 giây ≈ 5,34 giờ

Ở đỉnh bằng 2 lần trung bình:
Thời gian chứa ≈ 2,67 giờ

Nhu cầu cho gián đoạn 2 giờ ở tốc độ đỉnh:
468.000 × 2 × 7.200 = 6.739.200.000 byte = 6,7392 GB
```

Trong mô hình, vùng đệm 9 GB dùng được đáp ứng hai giờ ở đỉnh đã nêu. Nó không bảo đảm đáp ứng sự cố dài hơn hoặc log tăng hơn hai lần. Cần thấy được tuổi bản ghi cũ nhất trong đệm, byte đang chờ, bản ghi bị bỏ và tốc độ xả sau khi kết nối phục hồi.

Nếu tốc độ xả tối đa chỉ bằng tốc độ log mới sinh thì backlog không bao giờ giảm. Với tốc độ xả `d` và tốc độ sinh `g`, chỉ khi `d > g` mới có thể ước lượng:

```text
Thời gian xả backlog ≈ dung lượng backlog / (d − g)
```

Đây là mô hình tốc độ không đổi, bỏ qua retry và biến động. Không dùng nó để hứa thời gian phục hồi khi chưa có dữ liệu phù hợp.

### 5.4. Fixture metric: số chuỗi và khoảng lấy mẫu

Dữ kiện độc lập với fixture log:

```text
Số chuỗi hoạt động ổn định:          200.000
Khoảng lấy mẫu:                      15 giây
Số ngày giữ dữ liệu thô:              30 ngày
Chi phí payload giả định:             3 byte/mẫu
Phần head/WAL/index và chi phí khác:  40 GB cho một node, theo fixture
Khoảng trống dự phòng:                25% dung lượng được cấp
```

Kết quả mong đợi cho một node:

```text
Mẫu/s       = 200.000 / 15 ≈ 13.333,33
Mẫu/ngày    = 200.000 × 86.400 / 15 = 1.152.000.000
Payload/ngày = 1.152.000.000 × 3 byte = 3,456 GB
Payload 30 ngày = 103,68 GB

Tổng dữ liệu giả định = 103,68 + 40 = 143,68 GB
Cấp phát theo mô hình = 143,68 / 0,75 ≈ 191,5733 GB/node
```

Nếu có hai replica với cùng dữ liệu và mỗi replica giữ đủ 30 ngày, cần khoảng 383,1467 GB cấp phát tổng theo mô hình. Replica không làm mỗi node chỉ phải giữ nửa khoảng thời gian. Không cộng kết quả này với fixture log nếu đang giải riêng bài sizing metric.

Hệ số 3 byte/mẫu không phải đặc tính bảo đảm của Prometheus. Một mẫu histogram phức hợp cũng không nhất thiết có chi phí như một mẫu float. Chi phí thực còn phụ thuộc churn, nhãn, loại mẫu, head, WAL, index và nén. Tăng cardinality có thể làm bộ nhớ cạn trước khi đĩa đầy; tăng khoảng lấy mẫu có thể giảm mẫu lưu nhưng làm mất độ phân giải phát hiện biến động ngắn.

### 5.5. Giới hạn theo thời gian không thay được giới hạn theo dung lượng

Trong tài liệu Prometheus 3.9, khi đồng thời có chính sách retention theo thời gian và kích thước, điều kiện đến trước có hiệu lực. Dữ liệu hết hạn được dọn theo block và không tức thời; cần khoảng trống ngoài dữ liệu giữ lại. Xem [Prometheus 3.9: Storage](https://prometheus.io/docs/prometheus/3.9/storage/). Đây là đối chiếu cơ chế ở một phiên bản được ghi rõ, không phải khuyến nghị cài phiên bản đó.

Bài không cung cấp cờ dòng lệnh hay cấu hình retention. Khi lập thiết kế thực tế phải đối chiếu tên tham số, phạm vi giới hạn và hành vi theo phiên bản backend đang dùng, thay vì sao chép cấu hình giữa các phiên bản.

Nguyên tắc tổng quát cần giữ trong bảng thiết kế:

- Giới hạn dung lượng là hàng rào bảo vệ, không phải lời hứa số ngày còn dữ liệu.
- Quota từng tenant, toàn cụm, từng node và từng lớp lưu có thể là bốn giới hạn khác nhau.
- Phải tách dữ liệu được tính vào quota khỏi file tạm, buffer, index hoặc bản sao không nằm trong quota đó.
- Đo cả “số ngày thực tế còn truy vấn được”. Số ngày dự kiến trong tài liệu có thể không còn đúng sau khi lưu lượng tăng.
- Không chờ đĩa đạt 100% mới xem xét. Cần so thời gian còn lại với thời gian người phụ trách cần để xử lý.

## 6. Chọn thời gian lưu dựa trên câu hỏi cần trả lời

### 6.1. Ma trận lưu trữ giả định

Các thời hạn sau là lựa chọn học tập cho `report-api-demo`, không phải yêu cầu tuân thủ hay mặc định sản phẩm:

| Lớp dữ liệu | Nhu cầu | Thời gian đề xuất trong fixture | Giới hạn cần ghi rõ |
|---|---|---:|---|
| Log ứng dụng đã loại dữ liệu nhạy cảm | Điều tra chi tiết sự cố gần đây | 7 ngày nóng | Dùng mô hình dung lượng mục 5.2 |
| Metric thô | Xem biến động ngắn, đối chiếu triển khai | 30 ngày | Dùng mô hình độc lập mục 5.4 |
| Tổng số tốt/xấu theo khoảng và phạm vi cố định | Tính SLO, so xu hướng dài hơn | 90 ngày | Không khôi phục chi tiết từng request |
| Trace đã được lấy mẫu theo thiết kế | Phân tích đường đi và điểm chờ | 3 ngày | Không suy số request thật từ mẫu thiên lệch |
| Kết quả CLI theo lịch và mốc thành công | Đối soát các kỳ bị trễ | 90 ngày | Cần lưu kỳ phải chạy, không chỉ kỳ đã chạy |

Không phải mọi loại dữ liệu đều đã có ngân sách trong ví dụ. Dòng 90 ngày là yêu cầu chức năng cần được sizing riêng; không suy nó đã nằm trong 349 GB log hay 192 GB metric mỗi node. Thời gian lưu dài hơn không mặc nhiên có nghĩa bản sao lưu hoặc khả năng phục hồi tốt hơn.

Với SLO trượt 30 ngày, nên có dữ liệu tốt/xấu đầy đủ cho khoảng tính và phần biên cần thiết theo lịch đánh giá. Nếu chỉ có log chi tiết 7 ngày, vẫn có thể tính SLO 30 ngày khi đã giữ đúng số đếm tổng hợp. Nhưng không thể hứa điều tra chi tiết một request bất kỳ cách đây 20 ngày chỉ từ các số đếm ấy.

### 6.2. Tổng hợp mà không làm hỏng SLI

Khi giảm độ phân giải, giữ tử số và mẫu số, không chỉ giữ phần trăm đã tính:

```text
Khoảng A: 1 lỗi / 10 request
Khoảng B: 1 lỗi / 990 request

Lưu cho tổng hợp: tổng lỗi = 2, tổng request = 1.000
Tỷ lệ lỗi chung = 0,2%
```

Tương tự, SLI thành công trong hạn cần giữ tổng số tốt và tổng số đủ điều kiện. Với histogram, việc tổng hợp cần giữ ý nghĩa bucket và schema tương thích. Chỉ giữ p95 của từng phút sẽ không cho phép tái tính p95 chính xác cho một tháng.

Dữ liệu tổng hợp phải ghi schema, đơn vị, các nhóm loại trừ và phiên bản định nghĩa SLI. Nếu giữa tháng đổi “request thành công” từ mã HTTP sang kết quả nghiệp vụ, không nên nối hai chuỗi thành một SLO mà không chú thích sự thay đổi.

### 6.3. Log Python, nhiều process và trách nhiệm rotation

Trong Python 3.13, `RotatingFileHandler` hỗ trợ xoay log theo kích thước, còn `TimedRotatingFileHandler` xoay theo thời gian. Xem [Python 3.13: logging.handlers](https://docs.python.org/3.13/library/logging.handlers.html). Không xem rotation là chính sách lưu tập trung hoàn chỉnh hoặc bảo đảm giữ đủ số ngày.

Đặc biệt với nhiều worker WSGI/ASGI, không mặc định nhiều process có thể ghi và xoay cùng một file an toàn bằng handler chuẩn. Python Cookbook nêu giới hạn ghi chung một file từ nhiều process và mô hình gom bản ghi về một nơi ghi. Xem [Python 3.13 Logging Cookbook: Logging to a single file from multiple processes](https://docs.python.org/3.13/howto/logging-cookbook.html#logging-to-a-single-file-from-multiple-processes).

Ở mức thiết kế, xác định một chủ thể chịu trách nhiệm cho từng lớp: ứng dụng phát sự kiện, runtime giữ stdout/stderr, collector đệm và chuyển tiếp, backend quản lý lưu tập trung. Nếu từng worker có file hoặc buffer riêng, tính cả số worker và phần tăng tạm thời khi phát hành cuốn chiếu. Nếu đầu vào đã là tổng dịch vụ như fixture log thì không nhân lại.

Nếu cả ứng dụng lẫn runtime đều ghi bản sao của cùng một sự kiện vào cùng backend, dung lượng thực có thể tăng vì trùng lặp. Cần đối soát đếm sự kiện từ đầu đến cuối, không chỉ nhìn dung lượng từng file.

### 6.4. Bảo vệ bằng chứng và dữ liệu nhạy cảm

Lưu lâu hơn làm tăng chi phí và phạm vi dữ liệu phải bảo vệ. Chỉ giữ trường cần thiết; không đưa token, mật khẩu, cookie hoặc toàn bộ body vào log để “phòng khi cần”. Kiểm soát quyền đọc, trường được truy vấn và khả năng xuất dữ liệu theo vai trò.

Một yêu cầu bảo toàn bằng chứng hợp lệ có thể mâu thuẫn với chu kỳ hết hạn thông thường. Khi đó cần người có thẩm quyền quyết định phạm vi, thời hạn và quyền truy cập theo quy trình của tổ chức. Không tự diễn giải bảng retention của bài thành chính sách pháp lý. Trong phạm vi bài, chỉ ghi nhận phương án; không đổi chính sách thật hay thao tác xóa, xoay, hết hạn bất kỳ dữ liệu nào.

## 7. Quan sát chính hệ thống quan sát

Một dashboard đẹp không có giá trị nếu ingestion đã ngừng mà đường biểu diễn vẫn giữ giá trị cuối. Thêm một hàng riêng cho chất lượng dữ liệu:

| Chỉ báo | Câu hỏi cần trả lời |
|---|---|
| Tuổi mẫu mới nhất, ingest lag | Dữ liệu có đủ mới để đánh giá không? |
| Số chuỗi/instance kỳ vọng và đang có | Có phần dịch vụ nào biến mất khỏi tầm nhìn không? |
| Sự kiện hoặc span bị bỏ | Bao nhiêu bằng chứng không đến được nơi lưu? |
| Hàng đợi và tuổi dữ liệu đệm | Còn chịu được gián đoạn bao lâu? |
| Thời gian/lỗi đánh giá điều kiện | Chính sách có thực sự được tính không? |
| Dung lượng, tăng trưởng, số ngày còn dữ liệu | Kế hoạch lưu còn đúng không? |
| Lỗi truy vấn dashboard | Người trực có đang nhìn một màn hình không đầy đủ không? |

Một số dự báo đơn giản trên fixture mới, độc lập với sizing ở trên:

```text
Dung lượng được phép dùng: 300 GB
Đang dùng:                 230 GB
Tốc độ tăng ròng:           10 GB/giờ

Thời gian đến giới hạn ≈ (300 − 230) / 10 = 7 giờ
```

Nếu cần 8 giờ để thực hiện phương án xử lý đã được phê duyệt, mốc 7 giờ là không đủ dư địa dù mức dùng hiện tại mới khoảng 76,67% giới hạn sử dụng. Nếu tăng ròng bằng 0 hoặc âm, không chia máy móc để ra thời gian vô nghĩa; ghi mô hình tuyến tính không dự báo cạn theo xu hướng hiện tại. Dự báo cũng cần khoảng tin cậy hoặc ít nhất ghi rõ cửa sổ đo tốc độ và giả định tốc độ giữ nguyên.

Không “chữa” mất dữ liệu bằng cách bỏ qua lỗi đánh giá. Mất khả năng quan sát cần có trạng thái riêng, mức ưu tiên riêng và chủ sở hữu. Trong một triển khai được phép, việc đánh giá cả đường đi thông báo là một yêu cầu thiết kế khác với việc chỉ có rule hợp lệ; bài này không gửi thử thông báo hay kết nối ra ngoài.

## Sản phẩm mẫu: Phiếu nghiệm thu thiết kế quan sát ngoại tuyến

### Bối cảnh và đầu vào

Người học là chủ sở hữu bộ fixture bất hoạt `report-api-demo`, cần bàn giao một phiếu thiết kế nối từ SLI đến bằng chứng còn truy vấn được. Dùng đúng số đếm HTTP và snapshot mục 3.3, chính sách mục 4.3, máy trạng thái mục 4.4 và mô hình log, buffer, metric mục 5. Các fixture sizing độc lập; không cộng chúng thành tổng ngân sách dịch vụ.

Để hoàn thiện nhánh xác nhận, giả định có **hai lần đánh giá cách nhau một phút**, mỗi lần được bộ đề cấp cùng các số đếm cửa sổ và snapshot mới như mục 3.3. Đây là hai bộ cửa sổ trượt chồng lấn, không phải hai tập request độc lập. Bắt đầu ở `NORMAL`. Ngân sách của riêng kho log là 400 GB; buffer 12 GB vật lý là phần riêng như mục 5.3. Không cấp thêm dữ kiện về cohort job, phân bố latency hay dung lượng cho lớp tổng hợp 90 ngày.

### Sản phẩm đầu ra hoàn chỉnh trên giấy

| Thành phần bàn giao | Nội dung phiếu đã điền | Điều kiện chấp nhận và giới hạn |
|---|---|---|
| Hợp đồng đo HTTP | Availability = thành công / đủ điều kiện, mục tiêu 99,9% trong 30 ngày; thành công trong 300 ms, mục tiêu 99% trong 30 ngày | Dùng cùng phạm vi và nhóm loại trừ mục 1; chưa kết luận kết quả SLO cả tháng từ cửa sổ ngắn |
| Hàng tác động trên dashboard | 5 phút: N = 60.000, 200 request/s, availability 97%, thành công trong hạn khoảng 93,3333%; mẫu mới 20 giây so với giới hạn 60 giây | Ghi cả mẫu số, cửa sổ và độ mới; p99 là “chưa có phân bố”, không tự điền |
| Hàng khoanh vùng | Pool DB 18/20 = 90%; job cũ nhất 85 giây, 0 job quá hạn 120 giây | Pool chỉ là manh mối; snapshot job không đủ để tính SLO cohort 30 ngày |
| Điều kiện và trạng thái mô phỏng | Burn availability 60 phút = 20, 5 phút = 30, đều ≥ 14,4; đủ mẫu. Hai kết quả `BREACH` liên tiếp cho `PENDING → FIRING` | Chỉ ghi kết quả trên giấy; chủ sở hữu là nhãn `demo-application-owner`; thông tin tác động, bằng chứng và điều kiện kết thúc lấy theo mẫu mục 4.6, không gửi thông báo |
| Kho log nóng | Một bản sao/ngày 18,6904 GB; 7 ngày × 2 bản sao = 261,6656 GB dữ liệu; cần khoảng 349 GB cấp phát, trong ngân sách 400 GB | 400 GB có 300 GB dùng được khi chừa 25%; tối đa 8 ngày nguyên theo mô hình, không hứa 30 ngày |
| Buffer chưa nén riêng | 12 GB vật lý, 9 GB được dùng; hai giờ ở đỉnh cần 6,7392 GB, nhỏ hơn 9 GB | Chỉ đủ dưới giả định đỉnh gấp hai; cần tốc độ xả lớn hơn tốc độ sinh để giảm backlog, chưa có số liệu để cam kết thời gian xả |
| Metric thô và dữ liệu dài hạn | Metric 30 ngày cần khoảng 191,5733 GB/node; hai replica khoảng 383,1467 GB cấp phát theo mô hình riêng | Không trừ số này vào 400 GB của kho log. Lớp tổng số tốt/xấu 90 ngày vẫn phải sizing riêng; chưa nghiệm thu toàn bộ chi phí lưu trữ |
| Quyền truy cập và bằng chứng | Chỉ định lớp log đã lọc trường nhạy cảm cho điều tra 7 ngày; tổng số tốt/xấu dùng tính SLO dài hơn | Tổng hợp không thay thế log chi tiết của request ngày thứ 20; mọi thay đổi triển khai hoặc thời hạn thật nằm ngoài bài |

### Phân tích lựa chọn thiết kế và nhánh ngoại lệ

1. **Giữ tác động cạnh độ mới:** hàng đầu có tỷ lệ, mẫu số và tuổi mẫu để một con số cũ không bị hiểu thành sức khỏe hiện tại. Pool được đưa xuống phần khoanh vùng vì tương quan chưa chứng minh nguyên nhân.
2. **Tách điều kiện khỏi trạng thái:** hai cửa sổ xác định `BREACH` trong mỗi lần, còn hai lần liên tiếp mới chuyển trạng thái theo quy ước sư phạm. Nhờ vậy phiếu không nhầm cửa sổ 5 phút với thời gian chờ xác nhận.
3. **Tách lớp lưu và đơn vị:** log đã nén có bản sao, buffer chưa nén, metric theo số mẫu. Tính riêng giúp tránh dùng hệ số 0,35 của log cho buffer hoặc coi replica là chia đôi số ngày.
4. **Tách số học đạt khỏi phạm vi chưa đủ dữ liệu:** 349 GB chỉ chứng minh kho log khớp giả định 7 ngày. Các lớp 90 ngày và SLO cohort chưa có đủ đầu vào phải để rõ “chưa nghiệm thu”, không tô xanh toàn bộ thiết kế.

Các tiêu chí Given–When–Then hoàn tất phiếu mà không thực hiện hành động bên ngoài:

| Given: dữ kiện đã có | When: ca xét ngoại tuyến | Then: đầu ra bắt buộc |
|---|---|---|
| Trạng thái đầu `NORMAL`, hai bộ fixture mới cách nhau một phút | Cả hai lần cùng đủ mẫu và cùng vượt ngưỡng ở hai cửa sổ | Ghi lần 1 `PENDING`, lần 2 `FIRING`; không tạo hay gửi cảnh báo thật |
| Đang ở `FIRING` trong nhánh trên | Mẫu cuối của lần kế tiếp đã 90 giây, lớn hơn giới hạn 60 giây | Ghi `UNKNOWN`, giữ `FIRING` là trạng thái tin cậy gần nhất; không ghi phục hồi và không tái dùng tỷ lệ cũ như dữ liệu mới |
| Kho log có 400 GB cấp phát, chừa 25% | Người đọc thay yêu cầu trên giấy thành giữ log nóng 30 ngày | Ghi không đáp ứng: cần 1.495,232 GB theo mô hình; chuyển đề xuất ngân sách/phân tầng cho người có trách nhiệm cân nhắc, không xóa hay đổi retention thật |

## Bài thực hành

Chỉ sử dụng dữ kiện được cho. Không chạy phần mềm, không thay đổi hay thu thập dữ liệu từ hệ thống nào. Các bài độc lập với nhau, trừ khi đề nói rõ.

### Bài 1: Đọc dashboard mà không bịa phân vị

Dùng fixture mục 3.3:

1. Tính số request thành công nhưng chậm trong 60 phút.
2. Tính availability và tỷ lệ thành công trong hạn của cửa sổ 60 phút.
3. Có đủ dữ liệu để tính p99 chính xác hay không?
4. Vì pool DB dùng 90%, có thể khẳng định DB là nguyên nhân lỗi HTTP không?
5. Hai cửa sổ có tổng cộng 780.000 request độc lập hay không?

### Bài 2: Kiểm tra chính sách burn rate

Dùng mục tiêu availability 99,9%, ngưỡng 14,4 ở cả hai cửa sổ, đủ mẫu khi `N_60m ≥ 1.000` và `N_5m ≥ 100`. Dữ liệu mới, trừ dòng ghi rõ mất dữ liệu. Đây là các ca độc lập tại một thời điểm; chưa áp máy trạng thái xác nhận nhiều lần.

| Ca | N trong 60 phút | Lỗi 60 phút | N trong 5 phút | Lỗi 5 phút | Dữ kiện khác |
|---|---:|---:|---:|---:|---|
| A | 100.000 | 200 | 10.000 | 10 | Đủ dữ liệu |
| B | 720.000 | 14.400 | 60.000 | 1.800 | Đủ dữ liệu |
| C | 720.000 | 14.400 | 60.000 | 12 | Đủ dữ liệu |
| D | 0 | 0 | 0 | 0 | Có mẫu mới xác nhận không tăng |
| E | Không biết | Không biết | Không biết | Không biết | Mẫu cuối đã quá hạn độ mới |
| F | 50 | 1 | 10 | 1 | Đủ mẫu quan sát nhưng ít request |

Với mỗi ca, ghi burn rate nếu tính được, rồi chọn `BREACH`, `NO_BREACH`, `NO_TRAFFIC`, `UNKNOWN` hoặc `INSUFFICIENT_TRAFFIC`. Không đồng nhất các kết quả không phải `BREACH` với sức khỏe tốt.

### Bài 3: Phân biệt tình trạng và chuyển trạng thái

Bắt đầu ở `NORMAL`. Áp máy trạng thái sư phạm mục 4.4 cho chuỗi đánh giá cách nhau một phút:

```text
Lần:                  1          2          3            4
Kết quả đủ tin cậy:    BREACH     BREACH     NO_BREACH    NO_BREACH
```

Ghi trạng thái sau mỗi lần. Sau đó xét một nhánh khác, cũng bắt đầu ở `NORMAL`: `BREACH`, `UNKNOWN`. Có được ghi đã phục hồi sau lần hai hay không?

### Bài 4: Đánh đổi dung lượng và thời gian lưu

Một kho log tổng hợp bất hoạt có:

```text
Tốc độ:                        200 sự kiện/giây
Kích thước thô mỗi sự kiện:     500 byte
Payload sau nén / thô:         0,5
Index và metadata:             đã bao gồm trong payload của đề này
Bản sao:                       1
Dung lượng cấp phát:           100 GB
Khoảng trống dự phòng:         20% tổng cấp phát
Mong muốn giữ:                 20 ngày
```

1. Tính GB lưu mỗi ngày.
2. Tính số ngày nguyên tối đa theo dung lượng.
3. Tính dung lượng cần cấp để đáp ứng 20 ngày theo mô hình.
4. Nếu không được tăng dung lượng, hãy nêu hai hướng sửa thiết kế để người có trách nhiệm cân nhắc, không thực hiện bất kỳ thay đổi nào.

## Đáp án gợi ý

<details>
<summary>Đáp án Bài thực hành 1–4</summary>

### Bài 1

- Thành công 60 phút: `720.000 − 14.400 = 705.600`.
- Thành công nhưng chậm: `705.600 − 690.000 = 15.600`.
- Availability: `705.600 / 720.000 = 98%`.
- Thành công trong hạn: `690.000 / 720.000 ≈ 95,8333%`.
- Không có phân bố nên không tính được p99 chính xác.
- Pool 90% là manh mối cần đối chiếu với thời gian chờ và tác động, chưa chứng minh quan hệ nhân quả.
- Không cộng hai cửa sổ vì cửa sổ 5 phút là một phần của 60 phút.

### Bài 2

| Ca | Burn 60 phút | Burn 5 phút | Kết quả và diễn giải |
|---|---:|---:|---|
| A | 2 | 1 | `NO_BREACH`: chưa thỏa ngưỡng chính sách này; không kết luận SLO tháng chắc chắn đạt |
| B | 20 | 30 | `BREACH`: đủ cả điều kiện tỷ lệ, mẫu số và độ mới |
| C | 20 | 0,2 | `NO_BREACH`: cửa sổ ngắn không còn thỏa; khác với khẳng định đã hoàn toàn khỏe |
| D | Không xác định | Không xác định | `NO_TRAFFIC`: không chia 0/0 |
| E | Không tính được | Không tính được | `UNKNOWN`: không dùng giá trị cũ để giả làm mẫu mới |
| F | 20 | 100 | `INSUFFICIENT_TRAFFIC`: tỷ lệ cao nhưng không qua điều kiện mẫu số của fixture |

Ca F cho thấy chính sách có khoảng trống với lưu lượng thấp. Cần chọn chiến lược riêng cho hợp đồng loại dịch vụ này; không đơn giản biến ca F thành bình thường rồi bỏ qua.

### Bài 3

Chuỗi thứ nhất: `PENDING → FIRING → RECOVERING → NORMAL`.

Nhánh thứ hai: `PENDING → UNKNOWN`. Chưa có bằng chứng phục hồi. Kết quả này tuân theo máy trạng thái đã định nghĩa trong bài, không phải tuyên bố mọi engine cảnh báo chuyển trạng thái như vậy.

### Bài 4

```text
Thô/giây = 200 × 500 = 100.000 byte
Thô/ngày = 100.000 × 86.400 = 8,64 GB
Lưu/ngày = 8,64 × 0,5 = 4,32 GB

Dung lượng được dùng = 100 × 0,8 = 80 GB
Số ngày nguyên = floor(80 / 4,32) = 18 ngày

Dữ liệu 20 ngày = 4,32 × 20 = 86,4 GB
Cấp phát cần thiết = 86,4 / 0,8 = 108 GB
```

Kho hiện tại thiếu 8 GB cấp phát so với mô hình 20 ngày. Có thể đề xuất phân tầng dữ liệu cũ sang lớp được phép với ngân sách riêng, hoặc giảm bản ghi lặp/không cần thiết sau khi đánh giá tác động đến điều tra. Một phương án khác là thương lượng lại yêu cầu lưu với chủ sở hữu. Không tự xóa dữ liệu, tắt log lỗi quan trọng hay rút thời gian lưu thực để làm bài tính khớp.

</details>

## Câu hỏi tự kiểm tra

1. SLI, SLO và điều kiện cảnh báo khác nhau ở điểm nào? Vì sao không dùng ngay mục tiêu SLO tháng làm mọi ngưỡng cảnh báo ngắn hạn?
2. Vì sao một job được API chấp nhận chưa được tính là kết quả tốt của SLI “hoàn thành trong 120 giây”?
3. Burn rate bằng 20 có đồng nghĩa đã tiêu thụ 20% ngân sách lỗi tháng không? Cần thêm dữ kiện gì để biết ngân sách còn lại?
4. Đổi nhãn route mẫu sang từng `report_id` làm chi phí metric thay đổi theo cơ chế nào, dù số tên metric không đổi?
5. Vì sao chỉ lưu phần trăm thành công từng ngày không đủ để tính chính xác SLI của cả kỳ khi lưu lượng thay đổi?
6. Đặt thời gian lưu 30 ngày có bảo đảm còn 30 ngày dữ liệu nếu backend đồng thời áp giới hạn dung lượng không? Cần ghi thêm chỉ báo nghiệm thu nào?

<details>
<summary>Đáp án Câu hỏi tự kiểm tra 1–6</summary>

1. **SLI là phép đo, SLO là mục tiêu cho phép đo trong một kỳ, điều kiện cảnh báo là tiêu chí cần phản ứng.** Cửa sổ ngắn và dài có mục đích khác nhau; cảnh báo cần cân nhắc tốc độ mất ngân sách, mức mẫu và tác động, không chỉ so từng phút với mục tiêu tháng.
2. **Chấp nhận chỉ xác nhận đã nhận việc.** Phải đợi job đến hạn đánh giá, đối chiếu kết quả thành công và mốc hoàn thành với hạn; nếu tính ngay job mới nhận vào mẫu số thì cohort chưa đủ thời gian được đánh giá công bằng.
3. **Không.** 20 là tỷ lệ lỗi quan sát chia cho tỷ lệ lỗi cho phép, không phải tỷ phần ngân sách đã dùng. Cần số yêu cầu đủ điều kiện và số lỗi của cả kỳ SLO tương ứng để tính ngân sách và mức đã tiêu thụ theo request.
4. **Mỗi bộ giá trị nhãn khác nhau có thể sinh chuỗi thời gian mới.** Mã báo cáo tăng không giới hạn làm tăng cardinality và churn dù vẫn một tên metric; route mẫu giữ tập nhãn có giới hạn, mã chi tiết nếu cần thuộc bằng chứng điều tra được kiểm soát.
5. **Các ngày không có cùng trọng số.** Muốn gộp đúng phải giữ số tốt và tổng đủ điều kiện rồi chia tổng tốt cho tổng mẫu số; trung bình các phần trăm làm ngày ít request có trọng số sai.
6. **Không bảo đảm.** Với cơ chế thời gian/kích thước nêu ở mục 5.5, giới hạn đến trước chi phối dữ liệu giữ lại. Cần đối chiếu dung lượng theo tốc độ tăng và đo số ngày thực tế còn truy vấn được, không chỉ kiểm tra trường thời gian cấu hình.

</details>

## Lỗi thường gặp và cách sửa

| Lỗi | Vì sao nguy hiểm | Thiết kế thay thế |
|---|---|---|
| Chỉ vẽ CPU, RAM và trạng thái process | Không biết người dùng có đạt mục tiêu không | Đặt SLI trải nghiệm ở hàng đầu |
| Lấy trung bình tỷ lệ giữa worker | Worker ít tải bị cho trọng số sai | Cộng số đếm rồi chia |
| Lấy trung bình p95 hoặc chỉ giữ p95 dài hạn | Không tái tạo được phân bố chung | Giữ phân bố phù hợp hoặc số tốt/tổng |
| Biến mất dữ liệu thành 0 lỗi | Dashboard xanh khi quan sát hỏng | Phân biệt không lưu lượng, không dữ liệu và lỗi truy vấn |
| Chỉ báo động theo mỗi dependency | Một ảnh hưởng tạo nhiều thông báo trùng | Nhóm theo triệu chứng, giữ dependency cho điều tra |
| Đặt ngưỡng đủ mẫu rồi quên dịch vụ ít tải | Khoảng trống phát hiện không được quản lý | Chọn tín hiệu theo hạn nghiệp vụ hoặc kỳ chạy |
| Tăng thời gian lưu mà không sizing lại | Chạm giới hạn dung lượng trước số ngày mong muốn | Tính byte/ngày, bản sao, index và khoảng trống |
| Dùng hệ số nén của log cho metric hoặc buffer | Nhầm các lớp có cách lưu khác nhau | Sizing riêng từng lớp |
| Nhân 1,25 khi muốn chừa 25% tổng đĩa | Dự phòng thực tế chỉ là 20% tổng mới | Chia dữ liệu cần giữ cho 0,75 |
| Giữ log vô thời hạn “cho chắc” | Tăng chi phí và phạm vi dữ liệu nhạy cảm | Lưu theo câu hỏi, quyền truy cập và thời hạn rõ |
| Nhiều worker cùng quản lý rotation một file | Quyền sở hữu ghi không rõ, dễ sai với nhiều process | Xác định nơi ghi và rotation cho từng lớp |
| Để chính hệ thống quan sát không có chỉ báo sức khỏe | Sự cố thu thập che luôn sự cố dịch vụ | Theo dõi độ mới, dữ liệu mất, backlog và dung lượng |

## Checklist trước khi xuất bản

- [ ] Ghi đối tượng được đếm, nhóm loại trừ, điểm quan sát và hạn đánh giá cho HTTP, job và CLI; retry không thành job logic mới.
- [ ] Đặt SLI, mẫu số, cửa sổ, đơn vị và độ mới cạnh nhau trên bản phác dashboard; panel p99 chưa có phân bố phải ghi thiếu dữ liệu.
- [ ] Phép gộp giữa worker dùng tổng tử số/tổng mẫu số; không trung bình tỷ lệ hay phân vị để giả làm giá trị toàn dịch vụ.
- [ ] Phiếu chính sách ghi đúng ngân sách của từng SLO, điều kiện VÀ giữa hai cửa sổ và điều kiện đủ mẫu của fixture.
- [ ] Kết quả ngoại tuyến phân biệt `NO_TRAFFIC`, `INSUFFICIENT_TRAFFIC`, `UNKNOWN` và `NO_BREACH`; không coi tất cả là sức khỏe tốt.
- [ ] Đáp án chuỗi trạng thái khớp nhịp đánh giá; nhánh mất dữ liệu không bị ghi là phục hồi, có trạng thái tin cậy gần nhất.
- [ ] Mỗi lớp log, buffer và metric có mô hình riêng, ghi GB thập phân, bản sao và phần chi phí đã tính; không nhân worker lần hai.
- [ ] Phần chừa trống tính trên tổng cấp phát bằng phép chia đúng; số ngày nguyên được làm tròn xuống, dung lượng cần cấp làm tròn lên.
- [ ] Ma trận lưu phân biệt chi tiết và tổng hợp, nêu rõ lớp chưa sizing; số ngày hứa giữ không vượt giới hạn dung lượng theo mô hình.
- [ ] Phiếu có chủ sở hữu dạng nhãn, giới hạn quyền đọc và loại bỏ trường nhạy cảm; không chứa endpoint, tài khoản hay người nhận thật.
- [ ] Kiểm tra cả độ mới, dữ liệu bị bỏ, backlog và dự báo cạn của hệ thống quan sát; ghi rõ giả định tốc độ tăng và điều kiện xả backlog.
- [ ] Toàn bộ đầu ra là tài liệu fixture bất hoạt: không import cấu hình, không chạy dịch vụ, không tạo/gửi cảnh báo và không xóa hay đổi chính sách dữ liệu thật.

## Kết luận

Một thiết kế quan sát tốt nối được bốn câu hỏi: người dùng đang trải nghiệm gì, lúc nào cần người xử lý, bằng chứng nằm ở đâu và còn tồn tại được bao lâu. Với ứng dụng Python, câu trả lời phải bao phủ cả HTTP, tác vụ nền và công việc theo lịch, đồng thời hiểu giới hạn của nhiều worker và hệ thống thu thập.

Bắt đầu bằng hợp đồng đo, giữ mẫu số rõ ràng, không biến “không biết” thành “khỏe”, và tính dung lượng theo từng lớp dữ liệu. Dashboard, cảnh báo và retention khi đó trở thành những phần của cùng một quyết định về sức khỏe dịch vụ, thay vì ba cấu hình rời rạc.

## Tài liệu tham khảo

- [Google SRE Workbook: Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/)  
  Tra cứu ngân sách lỗi, burn rate và cách kết hợp cửa sổ dài/ngắn khi thiết kế tiêu chí cảnh báo.
- [Prometheus: Histograms and summaries](https://prometheus.io/docs/practices/histograms/)  
  Tra cứu sự khác nhau giữa histogram và summary, giới hạn của việc tổng hợp phân vị và lựa chọn dữ liệu cho SLI độ trễ.
- [Prometheus 3.9: Storage](https://prometheus.io/docs/prometheus/3.9/storage/)  
  Đối chiếu cơ chế retention theo thời gian/kích thước và các phần dung lượng cần cân nhắc trong đúng phiên bản được bài dẫn chiếu.
- [Grafana: No Data and Error states](https://grafana.com/docs/grafana/latest/alerting/fundamentals/alert-rule-evaluation/nodata-and-error-states/)  
  Tra cứu ý nghĩa thiếu dữ liệu và lỗi đánh giá đối với Grafana-managed alert rules; không suy mặc định này cho mọi backend.
- [Python 3.13 Logging Cookbook: Logging to a single file from multiple processes](https://docs.python.org/3.13/howto/logging-cookbook.html#logging-to-a-single-file-from-multiple-processes)  
  Tra cứu giới hạn ghi chung file từ nhiều process và mô hình tập trung nơi ghi để xác định trách nhiệm rotation trong ứng dụng nhiều worker.
