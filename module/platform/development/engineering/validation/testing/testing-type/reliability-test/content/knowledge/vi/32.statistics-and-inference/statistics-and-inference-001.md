# Chọn đơn vị quan sát theo request, sự cố hoặc thời gian hoạt động

Một kết quả kiểm thử độ tin cậy có thể trông rất tốt hoặc rất xấu tùy vào cách đếm. Nếu đếm theo request, một sự cố kéo dài có thể tạo ra hàng nghìn hoặc hàng triệu request lỗi. Nếu đếm theo sự cố, toàn bộ đợt gián đoạn đó có thể chỉ là một sự kiện. Nếu đo theo thời gian hoạt động, ta biết dịch vụ đã không đáp ứng trong bao lâu, nhưng có thể không thấy đầy đủ số người dùng hoặc giao dịch bị ảnh hưởng.

Không có một đơn vị quan sát phù hợp cho mọi câu hỏi. Trước khi thu thập hoặc phân tích dữ liệu, cần xác định điều muốn kết luận: xác suất một request thất bại, tần suất xảy ra sự cố, thời lượng gián đoạn, tỷ lệ thời gian sẵn sàng hay mức độ ảnh hưởng đến người dùng. Đơn vị quan sát, mẫu số và phương pháp suy luận phải khớp với câu hỏi đó.

## 1. Phân biệt câu hỏi, đơn vị quan sát và đơn vị suy luận

Ba khái niệm thường bị trộn lẫn:

- **Đơn vị quan sát:** đối tượng mà mỗi dòng dữ liệu hoặc mỗi phép đo mô tả, chẳng hạn một request, một sự cố, một phút hoạt động, một instance hoặc một tenant.
- **Đơn vị phân tích:** đối tượng được tổng hợp hoặc đưa vào mô hình thống kê. Đơn vị này có thể trùng với đơn vị quan sát, nhưng cũng có thể là một nhóm request theo ngày, một sự cố theo vùng hoặc một cửa sổ dịch vụ theo giờ.
- **Đơn vị suy luận:** phạm vi mà kết luận muốn áp dụng, chẳng hạn mọi request đủ điều kiện trong một tháng, các sự cố của một dịch vụ trong một năm hoặc khả năng sẵn sàng của một vùng triển khai.

Ví dụ, log có một dòng cho mỗi request nhưng câu hỏi là “mỗi tháng dịch vụ gặp bao nhiêu sự cố độc lập?”. Đếm số dòng log lỗi sẽ không trả lời được câu hỏi đó. Nhiều request có thể cùng thất bại do một sự cố duy nhất.

Trước khi chọn đơn vị, hãy viết câu hỏi thành một đại lượng cần ước lượng, thường gọi là estimand:

| Câu hỏi | Đại lượng cần ước lượng | Đơn vị phù hợp |
|---|---|---|
| Một request đủ điều kiện có khả năng thất bại bao nhiêu? | Tỷ lệ request lỗi | Request |
| Dịch vụ gặp sự cố nghiêm trọng với tần suất nào? | Số sự cố trên một lượng thời gian hoặc mức phơi nhiễm | Sự cố và thời gian phơi nhiễm |
| Một sự cố thường kéo dài bao lâu? | Phân bố thời lượng sự cố | Sự cố |
| Dịch vụ sẵn sàng trong bao nhiêu phần trăm thời gian? | Tỷ lệ thời gian đáp ứng tiêu chí | Khoảng thời gian |
| Có bao nhiêu người dùng hoặc giao dịch bị ảnh hưởng? | Phạm vi tác động nghiệp vụ | Người dùng, tenant hoặc giao dịch |

Đơn vị quan sát phải được định nghĩa đủ rõ để hai người phân tích độc lập có thể tạo ra cùng một tập dữ liệu.

## 2. Khi nào nên quan sát theo request?

### 2.1. Câu hỏi phù hợp

Request là đơn vị phù hợp khi cần đánh giá hành vi của từng lần gọi dịch vụ:

- Tỷ lệ request thành công hoặc thất bại.
- Phân bố latency và các phân vị p50, p95, p99.
- Tỷ lệ timeout, retry, từ chối do quá tải hoặc lỗi theo loại.
- Khác biệt giữa route, phương thức, vùng, tenant hoặc loại giao dịch.
- Ảnh hưởng của một thay đổi đến trải nghiệm trên mỗi request.

Ví dụ SLI request-based có thể là:

Tỷ lệ thành công = số request đủ điều kiện thành công / tổng số request đủ điều kiện.

Phải xác định request nào thuộc mẫu số. Nếu chỉ tính các request đã hoàn tất và bỏ qua timeout hoặc kết nối bị ngắt, tỷ lệ thành công có thể bị thổi phồng. Request bị từ chối có chủ đích do load shedding cũng cần được phân loại theo định nghĩa SLI, không tự động xóa khỏi mẫu số.

### 2.2. Định nghĩa một request đủ điều kiện

Một request record nên có các trường đủ để phân loại:

- Request ID hoặc correlation ID.
- Thời điểm bắt đầu và kết thúc.
- Route hoặc operation đã chuẩn hóa.
- Kết quả: thành công, lỗi, timeout, bị từ chối hoặc chưa xác định.
- Loại lỗi và thành phần phát sinh lỗi nếu biết.
- Vùng, instance, phiên bản và tenant đã được xác thực.
- Có retry hay không, số lần retry và kết quả cuối cùng.
- Thời gian xử lý và thời gian chờ.
- Cờ xác định request thuộc phạm vi SLI hoặc thử nghiệm.

Một thao tác nghiệp vụ có thể tạo nhiều request do retry. Nếu câu hỏi là “tỷ lệ lần gọi API thất bại”, mỗi lần gọi có thể là một đơn vị. Nếu câu hỏi là “tỷ lệ giao dịch nghiệp vụ thất bại”, cần nhóm các lần gọi có cùng transaction hoặc idempotency key thành một đơn vị nghiệp vụ. Hai mẫu số trả lời hai câu hỏi khác nhau.

### 2.3. Ưu điểm và giới hạn

Ưu điểm của request-level:

- Có số lượng quan sát lớn, dễ phân tích theo route và thời gian.
- Phản ánh trực tiếp trải nghiệm của lần gọi.
- Phù hợp với tỷ lệ lỗi, latency và throughput.
- Có thể so sánh trước/sau thay đổi nếu traffic và cách đo tương đương.

Giới hạn:

- Các request trong cùng một sự cố thường có tương quan, không độc lập.
- Request có chi phí và tầm quan trọng khác nhau.
- Lưu lượng lớn có thể khiến một số thời điểm hoặc tenant chi phối kết quả tổng thể.
- Retry có thể làm một lỗi nghiệp vụ xuất hiện thành nhiều lỗi request hoặc che lỗi nếu retry thành công.
- Chỉ lấy mẫu request thành công hoặc trace được lưu có thể tạo thiên lệch.

Không nên diễn giải 10 triệu request là 10 triệu phép thử độc lập nếu nhiều request cùng dùng một node, cùng database hoặc cùng đi qua một sự cố. Số lượng lớn không tự động làm cho khoảng tin cậy hẹp trở nên đáng tin.

## 3. Khi nào nên quan sát theo sự cố?

### 3.1. Câu hỏi phù hợp

Sự cố là đơn vị phù hợp khi muốn hiểu độ tin cậy ở cấp sự kiện:

- Có bao nhiêu sự cố trong một tháng hoặc một năm?
- Tần suất sự cố nghiêm trọng thay đổi thế nào sau một cải tiến?
- Thời gian phát hiện, xử lý và phục hồi là bao lâu?
- Sự cố có tái diễn ở cùng dependency hoặc cùng loại nguyên nhân không?
- Mỗi sự cố ảnh hưởng đến bao nhiêu request, người dùng, tenant hoặc vùng?

Một sự cố cần có quy tắc bắt đầu và kết thúc. Ví dụ, có thể bắt đầu khi SLI vượt ngưỡng vi phạm liên tục trong một khoảng xác định, và kết thúc khi dịch vụ trở lại ngưỡng cùng duy trì ổn định trong cửa sổ xác nhận. Quy tắc này phải được định nghĩa trước, nếu không một đợt suy giảm có thể bị chia thành nhiều sự cố hoặc gộp nhiều sự cố độc lập thành một.

### 3.2. Những trường dữ liệu cần ghi

Một incident record có thể gồm:

- Incident ID duy nhất.
- Thời điểm bắt đầu, phát hiện, xác nhận, giảm ảnh hưởng và kết thúc.
- Dịch vụ, vùng, dependency và phiên bản bị ảnh hưởng.
- Nguyên nhân gốc nếu đã xác định; nếu chưa, ghi là chưa biết.
- Mức độ nghiêm trọng và tiêu chí phân loại.
- Thời lượng ảnh hưởng.
- Số request lỗi, tổng request trong thời gian đó và tỷ lệ lỗi.
- Số tenant/người dùng/giao dịch bị ảnh hưởng.
- RTO/RPO mục tiêu và kết quả thực tế nếu có phục hồi dữ liệu.
- Thời điểm bắt đầu hành động, thời điểm dịch vụ phục hồi và thời điểm backlog ổn định.
- Có sự cố liên quan hoặc tái diễn hay không.

Không nên dùng nguyên nhân gốc đã được ghi sau điều tra làm điều kiện chọn sự cố nếu nhãn đó chưa có tại thời điểm đo. Có thể phân tích theo nguyên nhân sau khi phân loại, nhưng phải giữ lại sự kiện chưa rõ nguyên nhân để tránh loại bỏ các trường hợp khó.

### 3.3. Ưu điểm và giới hạn

Ưu điểm:

- Một đợt lỗi kéo dài được tính là một sự kiện thay vì hàng nghìn sự kiện giả.
- Phù hợp để đánh giá tần suất sự cố, thời lượng, mức độ nghiêm trọng và khả năng phục hồi.
- Giúp so sánh các loại failure mode và dependency.
- Có thể dùng để lập phân bố thời gian giữa các sự cố.

Giới hạn:

- Số sự cố thường ít, nên ước lượng có độ bất định lớn.
- Quy tắc gom/tách sự cố có thể ảnh hưởng mạnh đến kết quả.
- Các sự cố khác nhau về mức độ và mức phơi nhiễm.
- Một incident record có thể bỏ qua nhiều request hoặc giao dịch nhỏ bên trong.
- Sự cố đang diễn ra ở cuối kỳ là quan sát chưa hoàn tất, không nên gán thời lượng cuối cùng như đã biết.

Sự cố là đơn vị phù hợp để đếm các đợt gián đoạn, nhưng không thay thế request-level khi cần đo tỷ lệ request lỗi.

## 4. Khi nào nên quan sát theo thời gian hoạt động?

### 4.1. Câu hỏi phù hợp

Đơn vị thời gian phù hợp khi câu hỏi liên quan đến availability và mức độ gián đoạn theo thời lượng:

- Dịch vụ đáp ứng tiêu chí trong bao nhiêu phần trăm thời gian?
- Mỗi tháng có bao nhiêu phút không sẵn sàng?
- Các cửa sổ 1 phút, 5 phút hoặc 1 giờ có đạt SLO không?
- Mức suy giảm kéo dài bao lâu và có lặp theo chu kỳ không?
- Dịch vụ có duy trì được trạng thái sẵn sàng qua thời gian dài không?

Một SLI time-based có thể được tính:

Availability = thời gian đủ điều kiện được xem là sẵn sàng / tổng thời gian đủ điều kiện.

Nếu cửa sổ đo gồm 30 ngày liên tục, tổng thời lượng là 43.200 phút. Nếu có 43 phút không sẵn sàng theo định nghĩa, availability time-based là:

1 - (43 / 43.200) = khoảng 99,9005%.

Kết quả này mô tả tỷ lệ thời gian. Nó không cho biết tất cả request trong thời gian sẵn sàng đều thành công, cũng không cho biết số lượng người dùng bị ảnh hưởng trong 43 phút gián đoạn.

### 4.2. Chọn độ phân giải thời gian

Có thể tổng hợp theo giây, phút, giờ hoặc ngày. Độ phân giải phải đủ nhỏ để phát hiện sự kiện quan trọng nhưng không tạo cảm giác chính xác giả.

- Cửa sổ 1 giây có thể thấy gián đoạn ngắn, nhưng nhạy với nhiễu và lỗi probe.
- Cửa sổ 1 phút dễ đọc xu hướng nhưng có thể làm phẳng một outage ngắn.
- Cửa sổ 5 phút hoặc 1 giờ phù hợp với một số SLO vận hành, nhưng có thể che đỉnh lỗi ngắn.
- Tổng hợp theo ngày hoặc tháng phù hợp báo cáo SLO dài hạn, nhưng không đủ để điều tra nguyên nhân.

Nếu một phút được đánh dấu “available” khi chỉ có một probe thành công, định nghĩa đó có thể che mất việc phần lớn request trong phút đó thất bại. Cần xác định số probe, ngưỡng thành công và cách xử lý dữ liệu thiếu.

### 4.3. Khoảng thời gian đủ điều kiện và planned maintenance

Mẫu số phải được xác định trước:

- Dùng thời gian lịch liên tục hay chỉ thời gian dịch vụ được cam kết?
- Planned maintenance có được loại khỏi SLO không?
- Vùng hoặc tenant không được cung cấp dịch vụ có nằm trong phạm vi không?
- Khoảng mất telemetry được tính là không sẵn sàng, không xác định hay bị loại?
- Dịch vụ có được coi là available nếu health endpoint trả lời nhưng thao tác nghiệp vụ không thành công?

Không nên loại khoảng thời gian chỉ vì thiếu dữ liệu quan sát. Nếu không thể chứng minh dịch vụ đạt tiêu chí, cần phân loại là unknown hoặc theo chính sách SLI đã định. Việc âm thầm bỏ mẫu số sẽ làm availability trông tốt hơn.

## 5. Cùng một sự cố, ba đơn vị cho ba câu trả lời

Giả sử một dịch vụ có sự cố database trong 10 phút. Trong khoảng đó:

- Có 60.000 request đến.
- 18.000 request thất bại hoặc timeout.
- 42.000 request thành công.
- Một incident được mở và sau đó đóng.
- Dịch vụ không đáp ứng tiêu chí trong 10 phút của cửa sổ đo 30 ngày.

Ba cách nhìn:

| Đơn vị | Kết quả | Câu hỏi được trả lời |
|---|---|---|
| Request | 18.000 / 60.000 = 30% request lỗi trong cửa sổ sự cố | Request bị ảnh hưởng ở mức nào? |
| Sự cố | 1 incident, thời lượng 10 phút | Có bao nhiêu sự cố và sự cố kéo dài bao lâu? |
| Thời gian | 10 phút không sẵn sàng trong 43.200 phút | Tỷ lệ availability của cửa sổ 30 ngày là bao nhiêu? |

Nếu chỉ đếm request, ta có thể thấy một tỷ lệ lỗi lớn trong 10 phút nhưng không biết đó là một outage hay nhiều lỗi rời rạc. Nếu chỉ đếm incident, ta không biết có 100 hay 18.000 request bị ảnh hưởng. Nếu chỉ tính availability, ta không biết giao dịch quan trọng nào bị lỗi.

Vì vậy, một báo cáo độ tin cậy thường cần cả ba góc nhìn. Tuy nhiên, không được cộng hoặc gộp các mẫu số như thể chúng cùng một đơn vị. Mỗi kết quả phải có nhãn và định nghĩa riêng.

## 6. Tương quan và nguy cơ đếm lặp bằng chứng

### 6.1. Pseudoreplication: nhiều request nhưng ít sự kiện độc lập

Giả sử một database bị lỗi một lần và làm 50.000 request thất bại. Nếu coi mỗi request là một phép thử độc lập về khả năng database gặp sự cố, ta có thể đánh giá quá cao lượng bằng chứng. Các request cùng thất bại do một nguyên nhân chung; chúng không phải 50.000 lần database độc lập gặp lỗi.

Hiện tượng dùng nhiều quan sát có chung nguồn tác động nhưng phân tích như các quan sát độc lập được gọi là pseudoreplication. Nó có thể làm sai số chuẩn nhỏ giả tạo và khoảng tin cậy hẹp hơn thực tế.

Đơn vị độc lập phụ thuộc vào câu hỏi:

- Đánh giá trải nghiệm mỗi request: request là đơn vị đo kết quả, nhưng cần mô hình hóa tương quan theo incident, node hoặc thời gian.
- Đánh giá tần suất database outage: incident hoặc khoảng exposure là đơn vị phù hợp.
- Đánh giá độ tin cậy của node: node hoặc node-time, đồng thời xét các node dùng chung hạ tầng.
- Đánh giá tác động theo tenant: tenant hoặc tenant-time, có thể cần phân tầng theo quy mô.

### 6.2. Hiệu chỉnh cho dữ liệu phân cụm

Nếu mỗi sự cố tạo ra trung bình m request có tương quan nội cụm rho, một ước lượng gần đúng về design effect là:

Design effect = 1 + (m - 1) x rho.

Effective sample size có thể được ước lượng bằng số quan sát thô chia cho design effect. Đây là công thức giản lược cho cấu trúc cụm tương đối đồng đều; dữ liệu thực tế có thể có cụm kích thước khác nhau và nhiều tầng tương quan.

Ví dụ, có 10.000 request, trung bình 1.000 request mỗi incident và tương quan nội cụm rho = 0,02:

- Design effect = 1 + 999 x 0,02 = 20,98.
- Effective sample size gần đúng = 10.000 / 20,98, khoảng 477.

Con số 477 không thay thế phân tích đầy đủ, nhưng nhắc rằng 10.000 request trong 10 incident không tương đương 10.000 quan sát độc lập.

Có thể dùng cluster-robust standard errors, bootstrap theo incident hoặc mô hình phân cấp khi phù hợp. Khi số cụm rất ít, các phương pháp này cũng có giới hạn; cần trình bày rõ độ bất định và tránh kết luận quá mạnh.

## 7. Chọn mẫu số và cách tính tỷ lệ

Một tỷ lệ luôn có tử số và mẫu số. Hai phần phải cùng định nghĩa phạm vi và cửa sổ.

### 7.1. Request error rate

Request error rate = số request đủ điều kiện lỗi / tổng số request đủ điều kiện.

Ví dụ có 250 request lỗi trong 100.000 request đủ điều kiện:

250 / 100.000 = 0,25%.

Phải nêu rõ:

- Timeout có được tính là lỗi không?
- Request bị client hủy có được tính không?
- Request bị load shedding có nằm trong mẫu số không?
- Retry được đếm như request riêng hay gộp thành một thao tác nghiệp vụ?
- Request nội bộ health check có nằm trong SLI không?
- Lỗi ở client, gateway và server được quy về cùng một kết quả như thế nào?

### 7.2. Incident rate theo thời gian phơi nhiễm

Khi mức phơi nhiễm thay đổi, số sự cố đơn thuần không đủ để so sánh. Có thể tính:

Incident rate = số sự cố / tổng thời gian phơi nhiễm.

Ví dụ, 6 sự cố trong 3.000 service-hours tương đương 2 sự cố trên 1.000 service-hours.

Exposure có thể là service-hours, node-hours, vùng-tháng hoặc một đơn vị phù hợp với câu hỏi. Nếu đo lỗi của từng node, node-hours có thể phù hợp hơn tổng thời gian lịch. Nếu đo outage của toàn dịch vụ, service-hours hoặc service-days có thể hợp lý hơn.

Không so sánh số sự cố giữa hai giai đoạn nếu một giai đoạn có gấp đôi thời gian hoạt động hoặc gấp nhiều lần số node mà không điều chỉnh exposure.

### 7.3. Availability theo thời gian

Availability time-based = thời gian sẵn sàng / thời gian đủ điều kiện.

Availability request-based = request thành công / request đủ điều kiện.

Hai chỉ số có thể khác nhau. Một outage ngắn vào giờ cao điểm có thể ảnh hưởng nhiều request nhưng ít phút; một outage dài vào thời gian ít traffic có thể ảnh hưởng nhiều thời gian nhưng ít request. Báo cáo cần nói rõ dùng loại availability nào.

### 7.4. MTTR và thời lượng sự cố

MTTR thường được dùng với nghĩa mean time to repair hoặc mean time to recovery tùy tổ chức. Cần định nghĩa rõ:

- Bắt đầu tính từ lúc sự cố xảy ra, được phát hiện hay được xác nhận?
- Kết thúc khi mitigation bắt đầu có hiệu quả, dịch vụ đạt SLI hay toàn bộ backlog đã xử lý?
- Sự cố tái diễn trong cùng đợt có được xem là một incident không?

Trung bình thời lượng có thể bị chi phối bởi một sự cố rất dài. Nên báo cáo median, p90 hoặc phân bố thời lượng cùng với mean. Với sự cố chưa kết thúc ở cuối kỳ, thời lượng bị kiểm duyệt (censored); không được coi thời điểm kết thúc kỳ báo cáo là thời điểm phục hồi.

## 8. Chọn phương pháp suy luận theo loại dữ liệu

### 8.1. Tỷ lệ request lỗi: mô hình nhị thức

Nếu mỗi đơn vị là một request và kết quả là thành công/thất bại, có thể bắt đầu bằng mô hình nhị thức. Tỷ lệ mẫu là số lỗi chia tổng request. Khoảng tin cậy Wilson thường hữu ích hơn xấp xỉ chuẩn đơn giản, đặc biệt khi tỷ lệ nhỏ hoặc số lỗi ít.

Tuy nhiên, mô hình nhị thức cơ bản giả định các kết quả độc lập với cùng xác suất. Khi request phân cụm theo incident, tenant, node hoặc thời gian, cần điều chỉnh sai số chuẩn hoặc dùng mô hình có cấu trúc phụ thuộc.

### 8.2. Số sự cố: mô hình đếm và Poisson

Khi quan sát số sự cố trong một lượng thời gian phơi nhiễm, mô hình Poisson có thể là điểm bắt đầu nếu sự kiện hiếm, độc lập và có tốc độ trung bình tương đối ổn định trong điều kiện đã xác định.

Rate = số incident / exposure.

Nếu biến động lớn hơn giả định Poisson (overdispersion), có thể cần mô hình negative binomial, phân tầng theo loại dịch vụ hoặc phương pháp khác. Nếu các sự cố có xu hướng xuất hiện thành cụm sau một thay đổi, giả định sự kiện độc lập không còn phù hợp.

### 8.3. Thời lượng và thời gian giữa các sự cố

Thời lượng incident thường lệch phải: nhiều sự cố ngắn và một số ít sự cố dài. Median và các phân vị giúp mô tả tốt hơn một con số trung bình đơn lẻ.

Nếu quan tâm thời gian đến sự cố tiếp theo hoặc thời gian phục hồi, phân tích survival có thể hữu ích. Phương pháp này xử lý được quan sát bị kiểm duyệt, ví dụ sự cố chưa phục hồi khi kết thúc cửa sổ dữ liệu. Cần ghi rõ thời điểm bắt đầu, sự kiện kết thúc và lý do kiểm duyệt.

### 8.4. Availability theo cửa sổ thời gian

Các cửa sổ thời gian liên tiếp thường có tương quan: một outage kéo dài có thể làm nhiều phút liên tiếp bị đánh dấu unavailable. Không được coi mỗi phút là một quan sát độc lập khi tính khoảng tin cậy cho khả năng sẵn sàng.

Có thể phân tích chuỗi thời gian, dùng block bootstrap hoặc mô hình có tương quan theo thời gian. Độ dài block và cửa sổ phải phù hợp với chu kỳ sự cố. Nếu chỉ cần báo cáo SLI theo hợp đồng, tính tỷ lệ theo định nghĩa đã thống nhất và trình bày rõ đây là số đo quan sát, không nhất thiết là suy luận thống kê về mọi giai đoạn tương lai.

## 9. Sự kiện hiếm và trường hợp không quan sát thấy lỗi

Không quan sát thấy lỗi trong một lượt thử không chứng minh xác suất lỗi bằng không. Với n phép thử độc lập, cùng xác suất lỗi và khả năng phát hiện đầy đủ, nếu không thấy lỗi thì quy tắc gần đúng “3/n” cho cận trên 95% của xác suất lỗi.

Ví dụ:

| Số request độc lập | Số lỗi quan sát | Cận trên gần đúng 95% |
|---:|---:|---:|
| 100 | 0 | 3% |
| 1.000 | 0 | 0,3% |
| 100.000 | 0 | 0,003% |

Đây là minh họa theo giả định độc lập và xác suất ổn định. Nếu 100.000 request cùng chạy trong một giờ trên cùng một node và không có fault injection, kết quả không chứng minh được xác suất outage hiếm của toàn hệ thống. Muốn đánh giá tần suất sự cố, cần exposure đủ dài và các điều kiện lỗi phù hợp.

Với số sự cố Poisson bằng 0 trong exposure T, cận trên một phía 95% của rate gần đúng là 3/T. Nếu có 0 sự cố trong 2.000 service-hours, cận trên gần đúng là 1,5 sự cố trên 1.000 service-hours. Kết quả này vẫn phụ thuộc giả định rate ổn định và sự kiện độc lập.

Một câu hỏi thiết kế thử nghiệm khác là cần bao nhiêu phép thử để có xác suất phát hiện ít nhất một lỗi bằng mức mong muốn. Nếu xác suất lỗi trên mỗi phép thử độc lập là p, xác suất thấy ít nhất một lỗi trong n phép thử là:

P(phát hiện ít nhất một lỗi) = 1 - (1 - p)^n.

Để chọn n, phải xác định mức p nhỏ nhất mà thử nghiệm muốn phát hiện và mức xác suất phát hiện mong muốn. Nhưng nếu các lần thử không độc lập hoặc fault chưa đại diện, phép tính này không phản ánh đúng khả năng phát hiện thực tế.

## 10. Tránh thiên lệch khi chọn đơn vị và mẫu

### 10.1. Survivorship bias

Nếu chỉ phân tích request có response hoàn chỉnh, các request timeout hoặc mất kết nối có thể biến mất khỏi tập dữ liệu. Kết quả latency và success rate khi đó có vẻ tốt hơn thực tế.

Hãy tạo record ở thời điểm request bắt đầu hoặc dùng nguồn đo phía client để biết cả request không hoàn tất. Xác định cách phân loại kết nối bị đóng, timeout, hủy và telemetry thiếu.

### 10.2. Sampling bias

Lấy mẫu đều một phần request có thể bỏ qua lỗi hiếm, tenant ít traffic hoặc route có tải đột biến. Nếu sampling phụ thuộc vào kết quả (ví dụ giữ trace lỗi nhiều hơn trace thành công), tập dữ liệu không còn là mẫu ngẫu nhiên để ước lượng tỷ lệ lỗi trực tiếp.

Khi sampling có xác suất chọn khác nhau, cần lưu sampling probability và dùng trọng số phù hợp nếu muốn ước lượng tổng thể. Nếu không biết xác suất chọn, không nên dùng mẫu trace đã lấy để tính request error rate toàn hệ thống.

### 10.3. Survivorship của sự cố và định nghĩa incident

Nếu chỉ ghi các incident được con người xác nhận, các sự cố nhỏ hoặc ngắn có thể bị bỏ sót. Nếu một hệ thống tự động tạo ticket cho mọi cảnh báo, một outage duy nhất có thể thành nhiều incident.

Hãy xác định quy tắc gom nhóm theo thời gian, dependency, vùng và symptom; lưu cả raw alert và incident đã hợp nhất. Khi thay đổi quy tắc phân loại, cần ghi mốc thay đổi để tránh so sánh trực tiếp các giai đoạn không tương đương.

### 10.4. Cửa sổ thời gian và traffic mix

So sánh hai phiên bản trong các thời điểm có traffic mix khác nhau có thể dẫn đến kết luận sai. Ví dụ, phiên bản mới được thử vào giờ thấp điểm với nhiều request cache hit, còn phiên bản cũ được đo vào giờ cao điểm với nhiều request ghi.

Có thể phân tầng theo route, vùng, tenant, loại request và mức tải; hoặc dùng thiết kế A/B/so sánh đồng thời nếu có thể. Báo cáo cả kết quả tổng thể lẫn kết quả theo nhóm quan trọng.

## 11. Quy trình chọn đơn vị quan sát

**Bước 1 — Viết câu hỏi quyết định.** Cần biết xác suất lỗi của request, số sự cố, thời lượng outage, availability hay tác động nghiệp vụ?

**Bước 2 — Chọn đại lượng cần ước lượng.** Định nghĩa rõ tử số, mẫu số, exposure, cửa sổ thời gian và phạm vi suy luận.

**Bước 3 — Chọn đơn vị quan sát.** Request, transaction, incident, service-minute, node-hour, tenant hoặc một đơn vị khác phù hợp.

**Bước 4 — Kiểm tra cấu trúc phụ thuộc.** Request có cùng incident không? Nhiều node có dùng chung storage không? Các phút có nằm trong cùng outage không?

**Bước 5 — Xác định cách lấy mẫu.** Lấy toàn bộ dữ liệu hay sampling? Có phân tầng theo route, vùng, tenant hoặc mức tải không? Có lưu xác suất chọn không?

**Bước 6 — Chọn phương pháp phân tích.** Tỷ lệ nhị thức, rate theo exposure, phân bố thời lượng, survival analysis, mô hình phân cấp hoặc chuỗi thời gian.

**Bước 7 — Kiểm tra độ nhạy và giới hạn.** Thử các quy tắc incident grouping khác nhau, xem tác động của dữ liệu thiếu và báo cáo giả định độc lập.

**Bước 8 — Diễn giải đúng phạm vi.** Nêu rõ kết quả áp dụng cho loại request, dịch vụ, vùng, tải và khoảng thời gian nào; không khái quát vượt ra ngoài dữ liệu.

## 12. Ví dụ: đánh giá một thay đổi cải thiện độ tin cậy

Một nhóm kỹ thuật thay đổi connection pool và retry policy. Họ muốn biết thay đổi có cải thiện độ tin cậy hay không. Chỉ báo cáo “tỷ lệ lỗi giảm” là chưa đủ vì có thể có ba tác động khác nhau:

1. Tỷ lệ request lỗi giảm.
2. Số incident database giảm.
3. Tổng thời gian unavailable giảm.

Thiết kế đánh giá:

- **Request-level:** so sánh error rate, p95/p99 và timeout theo route, vùng và mức tải. Dùng cùng định nghĩa request đủ điều kiện và tính cả request không hoàn tất.
- **Incident-level:** đếm incident liên quan connection pool hoặc database trên 1.000 service-hours; dùng cùng quy tắc grouping và severity ở hai giai đoạn.
- **Time-level:** so sánh phút unavailable và availability trong các cửa sổ tương đương; đánh dấu các outage kéo dài và khoảng telemetry thiếu.
- **Business-level:** đối soát số giao dịch thất bại, trùng hoặc phải retry thủ công.

Giả sử trước thay đổi có 4 incident trong 2.000 service-hours; sau thay đổi có 3 incident trong 3.000 service-hours. Số đếm giảm từ 4 xuống 3, nhưng rate thay đổi từ 2 xuống 1 incident trên 1.000 service-hours. Đây là so sánh đã điều chỉnh exposure. Tuy nhiên, chỉ có 7 incident nên độ bất định vẫn lớn; chưa nên tuyên bố chắc chắn thay đổi làm giảm incident rate nếu khoảng tin cậy còn rộng hoặc các điều kiện vận hành khác nhau.

Đồng thời, giả sử request error rate giảm từ 0,40% xuống 0,25%, nhưng p99 tăng nhẹ. Có thể retry đã biến một số lỗi thành thành công cuối cùng nhưng kéo dài latency. Cần báo cáo cả tỷ lệ lỗi và latency, đồng thời xem số lần retry, số thao tác nghiệp vụ không xác định và chi phí dependency.

Ba đơn vị quan sát cung cấp các góc nhìn bổ trợ. Chúng không thể thay thế lẫn nhau và không nên gộp thành một con số “reliability score” nếu chưa định nghĩa cách tổng hợp.

## 13. Checklist cho báo cáo thống kê

| Nội dung | Câu hỏi cần xác minh |
|---|---|
| Câu hỏi | Kết luận cần trả lời là xác suất request lỗi, tần suất incident, thời lượng hay availability? |
| Estimand | Đại lượng cần ước lượng được định nghĩa rõ chưa? |
| Đơn vị | Request, transaction, incident, time interval hay exposure unit? |
| Tử số/mẫu số | Có định nghĩa cùng phạm vi, cửa sổ và điều kiện đủ tiêu chuẩn không? |
| Phụ thuộc | Request cùng incident, node hoặc thời gian có bị coi nhầm là độc lập không? |
| Exposure | Hai giai đoạn có cùng thời lượng, số node hoặc mức hoạt động không? |
| Sampling | Có thiên lệch, sampling probability hoặc nhóm bị bỏ sót không? |
| Dữ liệu thiếu | Timeout, canceled request và telemetry gap được phân loại thế nào? |
| Phương pháp | Mô hình nhị thức, Poisson, survival hay time series có phù hợp giả định không? |
| Độ bất định | Có khoảng tin cậy, số mẫu và giới hạn giả định không? |
| Phân tầng | Route, tenant, vùng, mức tải và phiên bản có khác nhau không? |
| Diễn giải | Kết luận có bị khái quát vượt quá phạm vi quan sát không? |

## 14. Mẫu kết luận

**Câu hỏi:** [đại lượng hoặc quyết định cần đánh giá].

**Đơn vị quan sát:** [request, transaction, incident, service-minute, node-hour hoặc đơn vị khác].

**Định nghĩa mẫu:** [điều kiện đủ tiêu chuẩn, cửa sổ thời gian, tử số, mẫu số và exposure].

**Cấu trúc dữ liệu:** [cụm theo incident, node, tenant, vùng hoặc thời gian; giả định độc lập].

**Phương pháp:** [ước lượng tỷ lệ/rate/thời lượng, khoảng tin cậy và phương pháp xử lý phụ thuộc].

**Kết quả:** [ước lượng, độ bất định, số quan sát và phân tầng quan trọng].

**Giới hạn:** [sampling, telemetry thiếu, số incident ít, cửa sổ chưa đủ dài hoặc điều kiện không tương đương].

**Kết luận:** [điều gì dữ liệu hỗ trợ và điều gì cần thêm bằng chứng].

## 15. Ghi nhớ

Request trả lời câu hỏi về kết quả của từng lần gọi; incident trả lời câu hỏi về số lượng và đặc điểm các đợt sự cố; thời gian hoạt động trả lời câu hỏi về availability trong một cửa sổ. Mỗi đơn vị có mẫu số, giả định và giới hạn riêng.

Trước khi tính tỷ lệ hoặc khoảng tin cậy, hãy xác định đại lượng cần ước lượng, cách chọn mẫu và cấu trúc phụ thuộc. Nhiều request cùng thất bại trong một outage không phải nhiều sự cố độc lập; nhiều phút liên tiếp trong cùng outage không phải các quan sát thời gian độc lập. Báo cáo tốt cần nêu đơn vị, mẫu số, exposure, cách xử lý dữ liệu thiếu, độ bất định và phạm vi kết luận. Khi đó, số liệu SLI/SLO và tần suất sự cố mới phản ánh đúng câu hỏi độ tin cậy cần trả lời.
