# Phân biệt kiểm thử trước phát hành với quan sát hệ thống đang chạy

## 1. Một bộ test trước phát hành đạt không có nghĩa production luôn khỏe

Một đội phát triển ứng dụng thương mại điện tử kiểm thử checkout trên môi trường staging. Unit test, integration test và end-to-end test đều PASS. Nhóm phát hành phiên bản mới. Trong vài phút đầu, một số khách hàng không thể hoàn tất thanh toán vì dịch vụ xác minh địa chỉ của đối tác phản hồi chậm. Test staging không phát hiện tình huống này do sandbox của đối tác ổn định hơn production và dữ liệu tải thử không giống lưu lượng thật.

Nhóm vận hành nhìn thấy tỷ lệ lỗi checkout tăng, độ trễ của dịch vụ địa chỉ tăng và hàng đợi xử lý giao dịch bắt đầu tồn đọng. Nhờ các tín hiệu đó, đội có thể khoanh vùng phụ thuộc, giảm lưu lượng vào phiên bản mới và khôi phục dịch vụ.

Hai hoạt động đã tạo ra hai loại bằng chứng khác nhau:

- **Kiểm thử trước phát hành (pre-release testing):** chủ động tạo điều kiện, đầu vào và trạng thái đã xác định để đánh giá sản phẩm có đáp ứng yêu cầu và tiêu chí hay không.
- **Quan sát hệ thống đang chạy (production monitoring/observability):** thu thập và phân tích tín hiệu từ hệ thống thật để hiểu trạng thái vận hành, phát hiện bất thường, chẩn đoán sự cố và đánh giá trải nghiệm thực tế.

Kiểm thử trước phát hành giúp tìm defect trước khi nhiều người dùng bị ảnh hưởng. Quan sát production giúp phát hiện điều kiện thực tế mà môi trường thử nghiệm không tái hiện đầy đủ. Hai hoạt động bổ sung cho nhau, nhưng **không thay thế nhau**: dashboard xanh không chứng minh mọi yêu cầu đã được kiểm thử; test suite xanh cũng không bảo đảm hệ thống đang hoạt động tốt trong production.

Trong module **VALIDATION_TESTING_FUNDAMENTALS**, người học xây dựng nền tảng kiểm thử từ error, defect, failure đến verification, validation, cấp độ/loại kiểm thử, thiết kế test case, dữ liệu/môi trường, kiểm thử thủ công/tự động, ghi nhận lỗi và đánh giá coverage theo rủi ro. Bài học thuộc chương **Kiểm thử trong SDLC**, tập trung vào cách kết hợp kiểm thử trong vòng đời phát triển với monitoring và observability sau triển khai để tạo vòng phản hồi liên tục.

Sau bài học, bạn có thể:

- Phân biệt mục tiêu, phương pháp, thời điểm và giới hạn của kiểm thử trước phát hành với monitoring/observability production.
- Giải thích log, metric, trace và cách chúng hỗ trợ phát hiện, điều tra failure.
- Phân biệt health check, synthetic monitoring, real user monitoring và kiểm thử chủ động trên production.
- Thiết kế các tín hiệu vận hành gắn với hành trình và rủi ro nghiệp vụ.
- Sử dụng canary, feature flag, rollout có kiểm soát và rollback dựa trên bằng chứng.
- Chuyển incident và phản hồi production thành yêu cầu, test condition, regression test và cải tiến sản phẩm.
- Bảo vệ dữ liệu người dùng khi thu thập telemetry và khi điều tra sự cố.

## 2. Kiểm thử trước phát hành là gì?

**Kiểm thử phần mềm** là tập hợp hoạt động tĩnh và động nhằm đánh giá sản phẩm, phát hiện defect, cung cấp thông tin về chất lượng và giảm rủi ro. Trong ngữ cảnh bài này, kiểm thử trước phát hành thường được thực hiện trên môi trường phát triển, test, tích hợp, staging hoặc môi trường tiền production trước khi phiên bản được đưa tới người dùng thật.

Các hoạt động thường có:

| Hoạt động | Mục tiêu | Ví dụ |
| --- | --- | --- |
| **Review yêu cầu và thiết kế** | Phát hiện thiếu sót, mâu thuẫn và giả định sai trước khi chạy mã | Review chính sách retry thanh toán |
| **Unit testing** | Kiểm tra logic nhỏ trong điều kiện cô lập | Hàm tính tổng tiền và phí giao hàng |
| **Integration testing** | Kiểm tra giao tiếp giữa các thành phần | Checkout gọi dịch vụ kho và thanh toán |
| **System / end-to-end testing** | Kiểm tra hành trình hoặc hệ thống tích hợp | Khách tạo đơn, thanh toán và nhận xác nhận |
| **Acceptance testing / UAT** | Đánh giá theo tiêu chí chấp nhận và mục tiêu người dùng/nghiệp vụ | Nhân viên và khách đại diện thử luồng đặt hàng |
| **Performance testing** | Đánh giá độ trễ, thông lượng, khả năng chịu tải | Mô phỏng checkout ở mức tải đã định |
| **Security testing** | Tìm điểm yếu và kiểm tra kiểm soát bảo mật | Thử truy cập đơn hàng của tài khoản khác |
| **Recovery / resilience testing** | Kiểm tra hành vi khi phụ thuộc hoặc thành phần bị lỗi | Mất kết nối dịch vụ thanh toán rồi phục hồi |

Kiểm thử trước phát hành thường có lợi thế là **kiểm soát điều kiện**: có thể tạo dữ liệu biên, reset trạng thái, mô phỏng timeout, chạy lại một kịch bản và so sánh với oracle rõ ràng. Nhưng môi trường thử nghiệm chỉ đại diện cho production ở mức nhất định. Nếu cấu hình, dữ liệu, tải, mạng, đối tác hoặc cách sử dụng khác nhau, bằng chứng có giới hạn.

### 2.1. Kiểm thử tĩnh và kiểm thử động đều có thể diễn ra trước phát hành

- **Kiểm thử tĩnh:** review yêu cầu, thiết kế, code, cấu hình hoặc tài liệu mà không cần thực thi chương trình.
- **Kiểm thử động:** chạy phần mềm với dữ liệu và điều kiện xác định, sau đó so sánh kết quả thực tế với expected result.

Cả hai đều có thể phát hiện defect trước khi triển khai. Tuy nhiên, một bản review tốt không đo được độ trễ production, còn một bài test trên staging không chứng minh mọi điều kiện sử dụng thật đều đã được thử.

### 2.2. Môi trường trước phát hành có thể khác production

| Chiều khác biệt | Môi trường test/staging | Production |
| --- | --- | --- |
| Dữ liệu | Dữ liệu tổng hợp, seed hoặc đã khử định danh | Dữ liệu thật, đa dạng và biến động |
| Tải | Mô hình tải do đội tạo | Lưu lượng thực, đột biến, nhiều kiểu hành vi |
| Phụ thuộc | Mock, stub hoặc sandbox | Dịch vụ/đối tác thật với chính sách và trạng thái thật |
| Cấu hình | Gần production nhưng có thể khác | Cấu hình triển khai, feature flag và tài nguyên thật |
| Người dùng | Tester, nhân viên, nhóm UAT nhỏ | Người dùng đa dạng, hành vi không dự đoán hết |
| Quan sát | Log chi tiết, quyền truy cập dễ hơn | Bị giới hạn bởi chi phí, riêng tư, sampling và bảo mật |
| Khả năng reset | Thường có thể tạo lại trạng thái | Không thể tùy ý xóa hoặc hoàn nguyên giao dịch thật |

Vì vậy, kế hoạch kiểm thử cần ghi rõ môi trường và giới hạn. “Đã test trên staging” là một phát biểu về nơi đã thử, không phải bằng chứng rằng production có cùng điều kiện.

## 3. Monitoring và observability là gì?

**Monitoring (giám sát)** là hoạt động thu thập, theo dõi và đánh giá tín hiệu vận hành để biết hệ thống có đang đáp ứng các mục tiêu đã định hay không, đồng thời cảnh báo khi xuất hiện dấu hiệu bất thường.

**Observability (khả năng quan sát)** là khả năng suy luận trạng thái bên trong của hệ thống từ những tín hiệu mà hệ thống phát ra. Observability giúp đội điều tra câu hỏi chưa biết trước, ví dụ: “Vì sao chỉ đơn hàng có voucher ở một vùng cụ thể bị chậm?”, thay vì chỉ phát hiện một ngưỡng đã được cấu hình.

Hai khái niệm liên quan nhưng không đồng nghĩa:

- Monitoring thường tập trung vào những tín hiệu và điều kiện đã dự đoán trước, có dashboard và alert.
- Observability cung cấp ngữ cảnh và khả năng truy vấn để hiểu các tương tác phức tạp hoặc bất thường chưa được dự đoán.
- Monitoring tốt cần nền tảng telemetry có chất lượng; observability tốt cần dữ liệu có ngữ cảnh, liên kết và được thiết kế có chủ đích.

### 3.1. Ba loại telemetry phổ biến: logs, metrics và traces

| Loại tín hiệu | Mô tả | Câu hỏi hỗ trợ trả lời | Ví dụ |
| --- | --- | --- | --- |
| **Logs (nhật ký)** | Sự kiện hoặc thông điệp có thời điểm, mức độ và ngữ cảnh | Điều gì đã xảy ra trong một request cụ thể? | Payment callback bị từ chối do chữ ký không hợp lệ |
| **Metrics (chỉ số)** | Giá trị số được tổng hợp theo thời gian hoặc nhãn | Mức độ thường xuyên, độ lớn và xu hướng ra sao? | Tỷ lệ checkout lỗi, p95 latency, queue lag |
| **Traces (dấu vết phân tán)** | Chuỗi span biểu diễn đường đi của một request qua nhiều thành phần | Request chậm hoặc lỗi ở thành phần nào? | Checkout → inventory → payment → order service |

Ba loại này bổ sung cho nhau:

- Metric cho thấy **có điều bất thường**.
- Trace giúp khoanh vùng **đường đi và thành phần liên quan**.
- Log cung cấp **chi tiết sự kiện** trong từng thành phần.

Không phải cứ thu thật nhiều log là có observability. Nếu thiếu correlation ID, span context, tên sự kiện nhất quán hoặc metric đúng mục tiêu, đội vẫn khó điều tra. Ngược lại, log quá chi tiết có thể tốn chi phí và vô tình chứa dữ liệu nhạy cảm.

### 3.2. Ví dụ telemetry có ngữ cảnh

Một log có cấu trúc có thể trông như sau:

~~~json
{
  "timestamp": "2026-12-14T10:20:30Z",
  "level": "ERROR",
  "service": "checkout",
  "event": "payment_confirmation_timeout",
  "request_id": "req-example-001",
  "order_ref": "order-test-042",
  "dependency": "payment-provider",
  "duration_ms": 5000,
  "retry_attempt": 1
}
~~~

Đây là ví dụ dữ liệu giả lập. Trong production, \`order_ref\` cần là định danh phù hợp chính sách; không ghi token, số thẻ, OTP, mật khẩu hoặc dữ liệu cá nhân không cần thiết. Trace ID/request ID nên giúp liên kết sự kiện mà không tiết lộ bí mật.

Một số metric có thể theo dõi:

~~~text
checkout_requests_total{result="success"}
checkout_requests_total{result="failure"}
checkout_duration_seconds
payment_callback_retry_total
payment_queue_lag_seconds
orders_pending_payment
~~~

Tên metric và nhãn chỉ là ví dụ. Tránh đưa ID người dùng hoặc ID đơn hàng có độ đa dạng rất lớn vào metric label vì có thể tạo cardinality cao và tăng chi phí lưu trữ. Dùng log/trace với quyền truy cập phù hợp cho ngữ cảnh chi tiết.

### 3.3. Monitoring không chỉ là uptime

Một website trả HTTP 200 vẫn có thể không hoàn thành giao dịch. Ví dụ:

- Trang checkout tải được nhưng nút thanh toán không hoạt động.
- API tạo đơn trả 200 nhưng DB không lưu trạng thái.
- Payment provider xác nhận giao dịch nhưng callback không được xử lý.
- Đơn được tạo nhưng thông báo không tới người dùng.
- Dữ liệu được trả về nhưng người dùng không hiểu hoặc không thể hoàn tất nhiệm vụ.

Vì vậy, theo dõi cần gắn với **hành trình và kết quả nghiệp vụ**, không chỉ trạng thái tiến trình hoặc máy chủ.

## 4. Phân biệt kiểm thử trước phát hành với quan sát production

| Tiêu chí | Kiểm thử trước phát hành | Monitoring / observability production |
| --- | --- | --- |
| **Mục tiêu chính** | Đánh giá hành vi theo yêu cầu/rủi ro trong điều kiện đã chọn | Biết tình trạng vận hành và hiểu điều đang xảy ra với hệ thống thật |
| **Thời điểm** | Trước khi phát hành hoặc trước khi mở rộng rollout | Trong và sau khi triển khai, liên tục khi dịch vụ hoạt động |
| **Điều kiện** | Thường có thể kiểm soát, cô lập, reset và tái hiện | Điều kiện thật, biến động, không thể tùy ý reset |
| **Đầu vào** | Test data, kịch bản, test procedure, môi trường thử | Request thật, sự kiện thật, telemetry, synthetic probe |
| **Oracle** | Expected result, acceptance criteria, contract, ngưỡng đo | SLI/SLO, baseline, alert rule, business invariant và điều tra |
| **Kết quả** | PASS/FAIL/BLOCKED/INCONCLUSIVE, defect và evidence | Alert, dashboard, incident, trend, trace và đánh giá tác động |
| **Khả năng lặp** | Có thể lặp với cùng dữ liệu/điều kiện tương đối ổn định | Khó lặp chính xác cùng một lưu lượng và hành vi production |
| **Rủi ro thao tác** | Có thể reset dữ liệu, dùng sandbox, giả lập lỗi | Tác động trực tiếp đến người dùng, tiền và dữ liệu thật |
| **Giới hạn** | Không bao phủ hết điều kiện thật | Không chủ động kiểm tra mọi trường hợp hoặc chứng minh mọi yêu cầu |

### 4.1. Hai câu hỏi không nên đánh đồng

- Kiểm thử trước phát hành hỏi: **“Trong điều kiện này, sản phẩm có đáp ứng tiêu chí đã xác định không?”**
- Monitoring production hỏi: **“Trong lưu lượng và điều kiện hiện tại, hệ thống đang hoạt động ra sao, có tín hiệu bất thường nào không?”**

Ví dụ, test trước phát hành có thể gửi callback thanh toán lặp và xác minh chỉ có một giao dịch nghiệp vụ. Monitoring production có thể theo dõi tỷ lệ callback lặp, tỷ lệ giao dịch pending quá lâu và số giao dịch bị đối soát. Monitoring có thể phát hiện một xu hướng đáng ngờ, nhưng cần điều tra và test có mục tiêu để xác định nguyên nhân.

### 4.2. Một số hoạt động ở ranh giới giữa hai nhóm

| Hoạt động | Bản chất | Lưu ý |
| --- | --- | --- |
| **Health check** | Kiểm tra nhanh dịch vụ hoặc phụ thuộc có sẵn sàng không | Không chứng minh toàn bộ nghiệp vụ hoạt động đúng |
| **Synthetic monitoring** | Tự động tạo giao dịch kiểm tra định kỳ bằng tài khoản/dữ liệu kiểm soát | Có thể phát hiện journey hỏng, nhưng phải cô lập dữ liệu và tránh tác động nghiệp vụ thật |
| **Real User Monitoring (RUM)** | Thu thập tín hiệu trải nghiệm từ trình duyệt/thiết bị người dùng thật | Cho thấy hiệu năng/interaction thực tế; không tự chứng minh logic backend đúng |
| **Production smoke test** | Kiểm tra tập chức năng nhỏ sau triển khai | Cần giới hạn thao tác, dùng dữ liệu an toàn và có kế hoạch dọn dẹp |
| **Canary analysis** | So sánh tín hiệu của nhóm lưu lượng dùng phiên bản mới với baseline/nhóm cũ | Là cơ chế đánh giá rollout, không thay thế test trước phát hành |
| **Chaos/resilience experiment** | Chủ động tạo lỗi có kiểm soát để đánh giá khả năng chịu lỗi | Trên production cần guardrail, phạm vi và quyền phê duyệt nghiêm ngặt |

Một synthetic transaction có thể là một bài kiểm thử chủ động chạy trong production, nhưng việc theo dõi kết quả của nó cũng là monitoring. Phải mô tả rõ phần nào là phép thử, phần nào là quan sát tín hiệu.

## 5. Tín hiệu vận hành nên gắn với mục tiêu người dùng và nghiệp vụ

Một dashboard tốt không chỉ hiển thị CPU, RAM và uptime. Nó nên trả lời liệu người dùng có hoàn thành nhiệm vụ quan trọng hay không và những phụ thuộc nào ảnh hưởng tới kết quả.

### 5.1. Ví dụ cho hành trình checkout

| Mục tiêu nghiệp vụ | Tín hiệu có thể theo dõi | Điều tín hiệu không tự chứng minh |
| --- | --- | --- |
| Khách tạo được đơn | Tỷ lệ checkout hoàn tất, số đơn được tạo, tỷ lệ lỗi theo bước | Không chứng minh mọi đơn có giá đúng |
| Thanh toán được ghi nhận một lần | Số giao dịch thành công, callback retry, duplicate event, reconciliation mismatch | Metric tổng hợp không tự chứng minh từng giao dịch không trùng |
| Khách biết trạng thái đơn | Tỷ lệ truy vấn trạng thái, lỗi gửi thông báo, support contact liên quan | Không chứng minh người dùng hiểu đúng nội dung |
| Checkout phản hồi kịp thời | p50/p95/p99 latency, timeout rate | Trung bình thấp không loại trừ tail latency cao |
| Kho được cập nhật nhất quán | Inventory mismatch, reservation age, failed release | Cần đối chiếu dữ liệu và điều tra nguyên nhân |

### 5.2. SLI, SLO và SLA

Các khái niệm này thường dùng trong quản lý độ tin cậy dịch vụ:

- **SLI (Service Level Indicator):** chỉ số đo một khía cạnh chất lượng dịch vụ, ví dụ tỷ lệ request checkout thành công hoặc p95 latency.
- **SLO (Service Level Objective):** mục tiêu nội bộ cho SLI trong một cửa sổ thời gian, ví dụ tỷ lệ request thành công ít nhất 99,9% trong 30 ngày.
- **SLA (Service Level Agreement):** cam kết dịch vụ với khách hàng/đối tác, có thể bao gồm điều khoản và hậu quả nếu không đạt.

Ví dụ minh họa:

| Thành phần | Nội dung |
| --- | --- |
| SLI | Tỷ lệ request checkout hợp lệ hoàn tất thành công |
| SLO | Ít nhất 99,9% trong cửa sổ 30 ngày, theo định nghĩa request và loại trừ đã thống nhất |
| SLA | Cam kết theo hợp đồng với khách hàng, có điều kiện và biện pháp xử lý riêng |

Không nên tự suy ra SLA từ SLO. Cũng cần định nghĩa **mẫu số**: request hợp lệ nào được tính, request do người dùng hủy có loại trừ không, lỗi của bên thứ ba tính thế nào. Nếu không có định nghĩa, metric có thể bị hiểu khác nhau.

### 5.3. Độ trễ nên nhìn theo phân vị

Giả sử 95% request phản hồi trong 400 ms nhưng 5% còn lại mất 8 giây. Độ trễ trung bình có thể che giấu trải nghiệm rất chậm của một nhóm người dùng. Vì vậy nên theo dõi phân vị như p50, p95 và p99 cùng tỷ lệ timeout, phân loại theo endpoint hoặc vùng khi có ích.

Không nên chia metric thành quá nhiều nhãn có cardinality cao hoặc thu thập định danh người dùng không cần thiết. Chọn các chiều giúp điều tra như endpoint, vùng triển khai, phiên bản, loại kết quả hoặc phụ thuộc.

## 6. Synthetic monitoring và health check

### 6.1. Health check: dịch vụ có sẵn sàng không?

Health check thường có hai loại:

- **Liveness:** tiến trình còn sống và có thể tiếp tục chạy hay cần được khởi động lại?
- **Readiness:** dịch vụ đã sẵn sàng nhận lưu lượng chưa, các phụ thuộc cần thiết đã ở trạng thái phù hợp chưa?

Ví dụ endpoint:

~~~http
GET /health/live
GET /health/ready
~~~

Tên endpoint là minh họa. Không nên để liveness phụ thuộc vào mọi hệ thống bên ngoài nếu việc một phụ thuộc tạm lỗi sẽ khiến nền tảng liên tục restart dịch vụ. Readiness cần phản ánh điều kiện thực sự cần để nhận traffic.

**Health check xanh không chứng minh nghiệp vụ đúng.** API có thể sẵn sàng nhưng vẫn tính sai giá, trả sai quyền hoặc không hoàn tất thanh toán.

### 6.2. Synthetic monitoring: chủ động kiểm tra một hành trình nhỏ

Một synthetic transaction có thể chạy định kỳ:

1. Mở trang sản phẩm thử nghiệm.
2. Thêm một mặt hàng test vào giỏ.
3. Gọi API báo giá.
4. Kiểm tra kết quả có cấu trúc và thời gian phản hồi.
5. Kết thúc trước bước tạo giao dịch thật hoặc dùng tài khoản/nhà cung cấp sandbox được thiết kế riêng.

Synthetic monitoring hữu ích để phát hiện lỗi từ góc nhìn bên ngoài, kể cả khi không có người dùng thật đang thao tác. Nhưng cần kiểm soát:

- Tài khoản và dữ liệu synthetic được đánh dấu rõ.
- Không gửi email/SMS cho khách thật hoặc tạo đơn/thu tiền thật ngoài ý muốn.
- Có cleanup và đối soát dữ liệu synthetic.
- Lịch chạy và timeout không gây tải đáng kể.
- Alert phân biệt lỗi probe với lỗi sản phẩm.

### 6.3. Real User Monitoring (RUM)

RUM thu thập tín hiệu từ phiên người dùng thực, ví dụ:

- Thời gian tải trang và các chỉ số trải nghiệm trình duyệt.
- Lỗi JavaScript, request thất bại và tương tác bị gián đoạn.
- Loại thiết bị, browser, phiên bản ứng dụng hoặc vùng ở mức tổng hợp phù hợp.

RUM giúp phát hiện trải nghiệm xấu trên thiết bị hoặc mạng mà staging không đại diện. Nhưng RUM không tự xác định nguyên nhân backend và không thể kết luận một nghiệp vụ đúng chỉ từ việc trang tải nhanh.

## 7. Rollout có kiểm soát: kết nối phát hành và quan sát

Thay vì đưa ngay phiên bản mới đến toàn bộ người dùng, đội có thể phát hành theo từng giai đoạn và quan sát tín hiệu trước khi mở rộng.

### 7.1. Canary release

**Canary release** triển khai phiên bản mới cho một phần nhỏ lưu lượng hoặc nhóm người dùng trước, sau đó so sánh các chỉ số với phiên bản ổn định. Nếu tín hiệu đạt tiêu chí, mở rộng dần; nếu có bất thường, dừng hoặc rollback.

Ví dụ:

| Giai đoạn | Lưu lượng phiên bản mới | Điều cần quan sát |
| --- | ---: | --- |
| Canary ban đầu | 1% | Error rate, latency, checkout success, lỗi theo phụ thuộc |
| Mở rộng | 5% | Xu hướng có ổn định qua thời gian và nhiều nhóm người dùng? |
| Mở rộng tiếp | 25% | Có tăng lỗi theo vùng, thiết bị hoặc phương thức thanh toán? |
| Phát hành rộng | 100% | Các SLI/SLO và chỉ số nghiệp vụ có duy trì? |

Tỷ lệ chỉ là ví dụ. Cần xác định thời lượng mỗi giai đoạn, cỡ mẫu đủ để quan sát, ngưỡng dừng và nhóm người dùng phù hợp. Nếu lưu lượng thấp, 1% có thể không đủ request để kết luận.

### 7.2. Blue-green deployment

Blue-green duy trì hai môi trường/nhóm triển khai tương ứng:

- **Blue:** phiên bản đang phục vụ.
- **Green:** phiên bản mới được triển khai và kiểm tra trước khi chuyển lưu lượng.

Sau khi kiểm tra readiness và các tín hiệu phù hợp, có thể chuyển traffic sang green. Nếu có lỗi, chuyển lại blue nếu dữ liệu và migration cho phép.

Blue-green không tự bảo đảm rollback an toàn. Thay đổi schema không tương thích hoặc giao dịch đã ghi theo format mới có thể khiến quay lại phiên bản cũ khó khăn. Cần thiết kế tương thích ngược, migration nhiều bước và kế hoạch phục hồi.

### 7.3. Feature flag

Feature flag cho phép bật/tắt tính năng theo nhóm, môi trường hoặc điều kiện. Nó giúp:

- Giới hạn tác động của một tính năng mới.
- Thử nghiệm trên một nhóm người dùng.
- Tắt nhanh chức năng gây sự cố mà không cần triển khai lại trong một số kiến trúc.
- So sánh hành vi giữa các nhóm khi thiết kế thử nghiệm phù hợp.

Feature flag cũng tạo thêm nhánh trạng thái. Cần test cả flag bật/tắt, tổ hợp với quyền, cấu hình, phiên bản và hành vi khi flag thay đổi. Không nên để flag tạm thời tồn tại vô thời hạn mà không có owner và kế hoạch dọn dẹp.

### 7.4. Quyết định tiếp tục, dừng hay rollback

Trước khi rollout, thống nhất:

- Những SLI/metric nào phải quan sát?
- Baseline lấy từ đâu và nhóm so sánh nào phù hợp?
- Ngưỡng nào kích hoạt dừng mở rộng?
- Ai có quyền dừng/rollback?
- Điều kiện dữ liệu nào khiến rollback không an toàn?
- Người dùng đang giao dịch dở được xử lý ra sao?
- Làm thế nào kiểm tra sau rollback?

Đừng đợi sự cố nghiêm trọng rồi mới quyết định ai có quyền rollback. Điều kiện và người chịu trách nhiệm phải được xác định trước.

## 8. Kiểm thử trên production: khi nào và với guardrail nào?

Một số phép thử chỉ có ý nghĩa trong môi trường thật, nhưng production chứa dữ liệu và giao dịch thật. Cần phân biệt **quan sát thụ động** với **thử nghiệm chủ động**.

### 8.1. Quan sát thụ động

Đây là cách thu thập telemetry từ hoạt động người dùng và dịch vụ mà không chủ động tạo giao dịch kiểm thử. Ví dụ: đo latency, error rate, tỷ lệ checkout hoàn tất, callback retry và queue lag.

Ưu điểm: phản ánh điều kiện thực. Giới hạn: chỉ quan sát những hành vi thực sự xảy ra, không đảm bảo đã gặp các tình huống hiếm như callback đảo thứ tự hoặc hai request cạnh tranh cùng tài nguyên.

### 8.2. Synthetic hoặc smoke test trên production

Có thể chạy một số kiểm tra nhỏ sau deploy để xác minh tuyến truy cập, readiness và hành trình an toàn. Phải có:

- Tài khoản/dữ liệu được thiết kế riêng.
- Hạn mức tần suất và tải.
- Chặn các thao tác có thể thu tiền, gửi thông báo thật hoặc ảnh hưởng khách khác.
- Dọn dữ liệu và theo dõi tác dụng phụ.
- Người chịu trách nhiệm và cách dừng ngay khi có bất thường.

### 8.3. Chaos engineering / fault injection

Chaos engineering là thực hành tạo ra sự gián đoạn có kiểm soát để kiểm tra khả năng chịu lỗi và phục hồi. Ví dụ: mô phỏng một service phụ thuộc không phản hồi, tăng độ trễ hoặc làm mất một instance trong phạm vi đã định.

Không nên tùy tiện gây lỗi trên production. Trước thử nghiệm cần:

1. Nêu giả thuyết và mục tiêu cụ thể.
2. Xác định blast radius (phạm vi tác động tối đa).
3. Chọn nhóm dịch vụ/người dùng và thời gian phù hợp.
4. Thiết lập guardrail, monitoring và điều kiện abort.
5. Chuẩn bị rollback/khôi phục và người có quyền dừng.
6. Thông báo các bên liên quan và đánh giá kết quả sau thử.

Chaos experiment không phải trò tạo lỗi ngẫu nhiên. Nó phải có giả thuyết, giới hạn và bằng chứng để cải thiện resilience.

### 8.4. Những điều không được xem nhẹ

Không chạy destructive test, fuzzing diện rộng, load/stress test lớn hoặc thử nghiệm xóa dữ liệu trên production nếu chưa có quy trình, phê duyệt và biện pháp bảo vệ phù hợp. Với các thử nghiệm có thể ảnh hưởng khách hàng, thanh toán hoặc dữ liệu, ưu tiên môi trường chuyên dụng và dữ liệu synthetic.

## 9. Từ tín hiệu production đến điều tra và cải tiến

Monitoring chỉ có giá trị khi đội biết phải làm gì khi có cảnh báo. Một vòng xử lý phổ biến:

~~~mermaid
flowchart TD
    A["Telemetry: logs, metrics, traces, RUM"] --> B["Phát hiện bất thường / alert"]
    B --> C["Triage: mức ảnh hưởng, phạm vi, thời điểm"]
    C --> D["Điều tra trace, log, dependency và thay đổi gần đây"]
    D --> E["Giảm tác động: flag, traffic shift, rollback hoặc workaround"]
    E --> F["Xác định nguyên nhân và sửa"]
    F --> G["Kiểm thử xác nhận và regression"]
    G --> H["Deploy có kiểm soát và theo dõi lại"]
    H --> I["Post-incident review / cập nhật rủi ro và test basis"]
    I --> A
~~~

### 9.1. Phân biệt alert, incident và defect

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Alert** | Tín hiệu/cảnh báo rằng một điều kiện cần chú ý đã xảy ra | Tỷ lệ checkout lỗi vượt ngưỡng trong 5 phút |
| **Incident** | Sự kiện làm gián đoạn hoặc suy giảm dịch vụ/nghiệp vụ cần phối hợp xử lý | Nhiều khách không thể thanh toán |
| **Defect** | Khiếm khuyết trong yêu cầu, thiết kế, mã, cấu hình hoặc dữ liệu | Retry callback không được bảo vệ bởi idempotency |

Không phải mọi alert đều là incident, và không phải mọi incident đều do defect trong mã. Có thể do phụ thuộc ngoài, cấu hình, quá tải, dữ liệu hoặc hành vi sử dụng. Một incident có thể dẫn đến nhiều defect hoặc hành động cải tiến.

### 9.2. Điều tra theo câu hỏi

Khi checkout lỗi tăng:

1. **Tác động:** bao nhiêu request/khách hàng bị ảnh hưởng? Có giao dịch đã thu tiền nhưng đơn chưa xác nhận không?
2. **Phạm vi:** lỗi tập trung ở phiên bản, vùng, phương thức thanh toán, thiết bị hay phụ thuộc nào?
3. **Thời điểm:** bắt đầu khi nào? Có trùng với deploy, config change, traffic spike hoặc thay đổi đối tác?
4. **Đường đi:** trace cho thấy thời gian tăng ở service nào? Có queue lag hoặc retry bất thường?
5. **Tình trạng dữ liệu:** trạng thái đơn, thanh toán và tồn kho có nhất quán?
6. **Giảm tác động:** có thể tắt flag, giảm traffic, chuyển provider hoặc rollback an toàn không?
7. **Bằng chứng:** log/trace nào hỗ trợ giả thuyết, giả thuyết nào đã bị bác bỏ?

Không nên đưa ra root cause chỉ từ một biểu đồ. Dùng nhiều tín hiệu và kiểm chứng giả thuyết.

### 9.3. Incident cần tạo ra test hoặc cải tiến phù hợp

Sau incident, hãy hỏi:

- Có test basis hoặc acceptance criteria nào thiếu?
- Điều kiện kích hoạt failure có thể tái hiện trong môi trường test không?
- Test nào đã chạy nhưng không phát hiện? Oracle hoặc điểm quan sát có yếu không?
- Có thể bổ sung unit, integration, system, performance hoặc resilience test nào?
- Cần thêm metric, log, trace, alert hoặc runbook nào?
- Có cần thay đổi thiết kế, quy trình phát hành hay chính sách rollback?

Không phải mọi incident đều giải quyết bằng cách thêm một test case. Nếu nguyên nhân là thiếu capacity, cần thay đổi thiết kế/tài nguyên và monitoring; nếu là quy trình xử lý thủ công không rõ, cần cải thiện runbook; nếu là yêu cầu mơ hồ, cần PO làm rõ và cập nhật test basis.

## 10. Ví dụ xuyên suốt: phát hiện giao dịch thanh toán bị treo

### 10.1. Yêu cầu và rủi ro

Giả sử yêu cầu minh họa:

1. Khi payment provider xác nhận giao dịch thành công, đơn được cập nhật trạng thái thanh toán phù hợp.
2. Callback lặp không tạo ghi nhận thanh toán hoặc tác dụng phụ trùng.
3. Nếu provider timeout, trạng thái đơn phải có thể truy vấn; không tự kết luận thất bại nếu chưa biết giao dịch đã được xử lý hay chưa.
4. Nhóm vận hành có thể phát hiện giao dịch pending quá lâu và đối soát theo quy trình.

Rủi ro chính: khách đã bị trừ tiền nhưng đơn vẫn pending; khách thanh toán lại; hệ thống ghi nhận trùng; giao dịch không được phát hiện để xử lý.

### 10.2. Bằng chứng trước phát hành

| Test ID | Điều kiện | Expected result | Giới hạn |
| --- | --- | --- | --- |
| PAY-T01 | Callback thành công đến một lần | Đơn và payment record chuyển trạng thái đúng | Chưa thử callback lặp |
| PAY-T02 | Cùng callback đến hai lần | Chỉ một ghi nhận nghiệp vụ | Chưa thử cạnh tranh song song |
| PAY-T03 | Hai callback cùng ID đến đồng thời | Không có ghi nhận trùng | Phụ thuộc khả năng mô phỏng concurrency |
| PAY-T04 | Provider timeout trước khi có kết quả | Đơn ở trạng thái chưa xác định phù hợp, có thể truy vấn | Sandbox có thể khác provider thật |
| PAY-T05 | DB commit xong nhưng response mất, sau đó retry | Không tạo giao dịch/đơn trùng | Cần fault injection đúng điểm commit |
| PAY-T06 | Callback không đến trong thời hạn | Có thể phát hiện trạng thái treo theo chính sách | Cần định nghĩa thời hạn và quy trình đối soát |

### 10.3. Tín hiệu production cần quan sát

| Metric / log / trace | Điều cần phát hiện | Phản ứng gợi ý |
| --- | --- | --- |
| \`payment_pending_age_seconds\` | Giao dịch pending lâu hơn ngưỡng | Tạo alert, đưa vào đối soát |
| \`payment_callback_retry_total\` | Retry tăng đột biến | Kiểm tra provider, timeout và consumer |
| \`payment_reconciliation_mismatch_total\` | Provider và DB không đồng nhất | Mở quy trình đối soát, không tự sửa mù |
| \`checkout_error_rate\` | Tỷ lệ checkout lỗi tăng | Triage theo phiên bản, vùng và phụ thuộc |
| Trace checkout | Service nào chậm hoặc lỗi | Khoanh vùng API/provider/DB/queue |
| Structured event log | Giao dịch nào chuyển trạng thái và vì sao | Điều tra một transaction theo correlation ID |

Tên metric chỉ là ví dụ. Cần xác định đơn vị, nhãn, cửa sổ thời gian, threshold và cách tránh đếm trùng.

### 10.4. Một tình huống điều tra minh họa

Sau deploy, alert cho thấy số giao dịch pending trên 10 phút tăng. Nhóm quan sát:

- Error rate của payment callback tăng.
- p95 của provider API tăng.
- Queue lag của consumer cũng tăng.
- Số đơn pending tăng nhưng số payment record thành công không tăng tương ứng.

Các tín hiệu này giúp xác định khu vực cần điều tra, nhưng chưa đủ để kết luận provider là nguyên nhân duy nhất. Trace cho thấy callback đến muộn; log cho thấy consumer retry; kiểm tra DB cho thấy một số transaction đã commit nhưng offset queue chưa được ghi nhận. Nhóm phát hiện khả năng xử lý lặp sau restart.

Hành động:

1. Giảm tác động bằng cách giới hạn luồng retry hoặc tạm dừng rollout nếu cần.
2. Đối soát giao dịch với provider theo transaction ID; không tự động thu tiền lần nữa.
3. Sửa cơ chế idempotency/transaction theo nguyên nhân đã xác nhận.
4. Bổ sung test fault injection cho trường hợp commit xong nhưng consumer chưa ack.
5. Chạy retest và regression trên môi trường tích hợp.
6. Phát hành canary và theo dõi pending age, callback retry, mismatch và checkout success.
7. Cập nhật runbook và review sau incident.

Điểm quan trọng: monitoring phát hiện vấn đề trong điều kiện thật; kiểm thử tái hiện và kiểm tra bản sửa; rollout có kiểm soát cung cấp thêm bằng chứng khi phiên bản mới quay lại production.

## 11. Thiết kế alert có ích và tránh cảnh báo nhiễu

Một alert tốt nên phản ánh vấn đề có ý nghĩa và giúp người nhận biết cần hành động gì. Không nên cảnh báo cho mọi biến động nhỏ.

### 11.1. Các thành phần của alert

| Thành phần | Cần xác định |
| --- | --- |
| **Điều kiện** | Metric/log/event nào vượt ngưỡng hoặc thay đổi bất thường? |
| **Cửa sổ thời gian** | Xảy ra trong bao lâu, có cần liên tục nhiều lần? |
| **Mức độ** | Warning, critical hay chỉ cần theo dõi? |
| **Tác động** | Người dùng hoặc quy trình nào bị ảnh hưởng? |
| **Owner / route** | Ai nhận và xử lý? Có escalation không? |
| **Runbook** | Cần kiểm tra gì, thao tác nào an toàn, khi nào rollback? |
| **Hạn chế** | False positive, sampling, độ trễ dữ liệu hoặc điều kiện loại trừ? |

### 11.2. Alert theo triệu chứng và alert theo nguyên nhân

- **Symptom-based alert:** cảnh báo tác động nhìn thấy từ góc người dùng, như checkout success rate giảm.
- **Cause-oriented alert:** cảnh báo tín hiệu có thể là nguyên nhân, như DB connection pool cạn hoặc queue lag tăng.

Alert theo triệu chứng giúp đội tập trung vào trải nghiệm và mức ảnh hưởng. Alert theo nguyên nhân giúp khoanh vùng sớm. Nên kết hợp có chọn lọc, tránh tạo hàng trăm alert kỹ thuật không rõ tác động.

### 11.3. Tránh alert fatigue

Nếu cảnh báo quá nhiều, trùng lặp hoặc không thể hành động, người trực dễ bỏ qua. Hãy:

- Chọn ngưỡng dựa trên baseline và mục tiêu dịch vụ.
- Gom nhóm cảnh báo cùng nguyên nhân.
- Dùng thời gian duy trì để tránh nhiễu nhất thời.
- Gắn link dashboard/runbook và owner.
- Review alert sau incident và sau các cảnh báo giả.
- Xóa hoặc sửa alert không còn phù hợp khi kiến trúc đổi.

## 12. An toàn và riêng tư khi quan sát production

Telemetry có thể chứa dữ liệu nhạy cảm. Quan sát tốt không có nghĩa thu mọi thứ.

Các nguyên tắc:

1. **Data minimization:** chỉ thu dữ liệu cần cho mục tiêu vận hành/điều tra.
2. **Redaction/masking:** che token, email, số điện thoại, thông tin thanh toán và dữ liệu định danh khi không cần thiết.
3. **Access control:** giới hạn ai xem log, trace, dashboard và dữ liệu chi tiết.
4. **Retention:** đặt thời gian lưu phù hợp với mục đích và quy định áp dụng.
5. **Encryption:** bảo vệ dữ liệu khi truyền và khi lưu trữ theo chính sách.
6. **Audit:** ghi nhận truy cập hoặc xuất dữ liệu nhạy cảm khi cần.
7. **Synthetic identity:** dùng tài khoản kiểm thử được quản lý riêng cho synthetic monitoring.

Không đưa thông tin bí mật vào metric label hoặc URL. Một trace có thể liên kết nhiều dịch vụ và vô tình tập hợp dữ liệu nhạy cảm; cần review instrumentation như review mã.

## 13. Phân công trách nhiệm giữa kiểm thử và vận hành

Kiểm thử trước phát hành và monitoring production cần phối hợp giữa nhiều vai trò:

| Vai trò | Trước phát hành | Trong/sau phát hành |
| --- | --- | --- |
| **Product Owner / nghiệp vụ** | Xác định mục tiêu, tiêu chí, rủi ro và điều kiện chấp nhận | Đánh giá tác động người dùng, quyết định phạm vi/ưu tiên và chấp nhận rủi ro theo thẩm quyền |
| **Developer** | Viết unit/integration test, review và sửa defect | Điều tra lỗi, theo dõi telemetry dịch vụ, sửa và cải thiện instrumentation |
| **QA / Tester** | Thiết kế test strategy, thực thi, đánh giá coverage và evidence | Phân tích escaped defect, bổ sung regression, phối hợp tái hiện sự cố |
| **SRE / Operations** | Review readiness, alert, dashboard, runbook, rollback | Theo dõi SLI/SLO, triage, phục hồi và quản lý incident |
| **Security / Privacy** | Threat review, test kiểm soát và dữ liệu | Theo dõi sự cố bảo mật, điều tra và kiểm soát dữ liệu telemetry |
| **UX / Support** | Đánh giá hành trình và tiêu chí usability | Thu thập phản hồi, vấn đề người dùng và mức độ hiểu sản phẩm |

Không có một quy tắc chung rằng QA phải sở hữu mọi dashboard hoặc SRE phải chịu trách nhiệm mọi defect. Hãy xác định service owner, test owner, incident commander và quyền quyết định phát hành theo cơ cấu thực tế.

## 14. Sai lầm thường gặp

| Nhầm lẫn | Hệ quả | Cách hiểu phù hợp |
| --- | --- | --- |
| “Tất cả test staging PASS nên production chắc chắn ổn.” | Bỏ qua khác biệt tải, dữ liệu, cấu hình và phụ thuộc thật | Dùng rollout có kiểm soát và quan sát production |
| “Monitoring xanh nghĩa là yêu cầu đã được kiểm thử.” | Không có bằng chứng cho điều kiện chưa xảy ra | Duy trì test case và test coverage theo yêu cầu/rủi ro |
| “HTTP 200 nghĩa là giao dịch thành công.” | Có thể trạng thái nghiệp vụ hoặc tác dụng phụ sai | Theo dõi business outcome và đối soát |
| “CPU thấp nghĩa là hệ thống khỏe.” | Có thể queue lag, lỗi nghiệp vụ hoặc phụ thuộc ngoài | Kết hợp metric kỹ thuật và metric hành trình |
| “Càng nhiều log càng dễ điều tra.” | Chi phí cao, nhiễu và nguy cơ lộ dữ liệu | Thu telemetry có ngữ cảnh và mục tiêu |
| “Health check xanh nghĩa là chức năng dùng được.” | Health check không bao phủ mọi journey | Thêm synthetic/business checks phù hợp |
| “Canary 1% đủ để kết luận.” | Mẫu có thể quá nhỏ hoặc không đại diện | Xem lượng request, thời gian, nhóm và rủi ro |
| “Rollback luôn an toàn.” | Migration hoặc dữ liệu mới có thể không tương thích | Thiết kế migration và rollback trước khi deploy |
| “Production test có thể chạy như staging.” | Có thể tạo giao dịch, thu tiền hoặc làm hỏng dữ liệu thật | Dùng guardrail, dữ liệu synthetic và quyền rõ |
| “Incident là lỗi của một người.” | Bỏ qua nguyên nhân hệ thống và kiểm soát thiếu | Phân tích điều kiện, quyết định và cải tiến phòng ngừa |

## 15. Bài tập thực hành

### Bài 1 — Phân loại hoạt động

Gắn nhãn **PRE-RELEASE TEST**, **MONITORING/OBSERVABILITY**, **PRODUCTION SYNTHETIC CHECK** hoặc **ROLLOUT ANALYSIS**:

1. Chạy unit test kiểm tra tính phí giao hàng tại các giá trị biên.
2. Theo dõi p95 latency của checkout theo phiên bản.
3. Tài khoản synthetic tạo một đơn test an toàn mỗi 10 phút và xác minh trạng thái.
4. So sánh error rate giữa canary và phiên bản stable.
5. Dùng trace để tìm service gây chậm một request production.

**Gợi ý:** (1) PRE-RELEASE TEST; (2) MONITORING; (3) PRODUCTION SYNTHETIC CHECK; (4) ROLLOUT ANALYSIS; (5) OBSERVABILITY/điều tra production.

### Bài 2 — Thiết kế tín hiệu cho một yêu cầu

Yêu cầu: “Đơn thanh toán thành công phải được ghi nhận một lần và khách xem được trạng thái.”

Hãy đề xuất:

- Ba test condition trước phát hành.
- Ba metric hoặc log/trace signal cần quan sát production.
- Một alert có thể hành động.
- Một giới hạn của bằng chứng.

**Gợi ý:** Test callback lặp, callback đồng thời, timeout rồi retry; theo dõi callback retry, reconciliation mismatch, pending age; alert khi pending age vượt ngưỡng hoặc mismatch tăng; metric tổng hợp không chứng minh từng giao dịch, cần trace/đối soát.

### Bài 3 — Đọc một tình huống canary

Phiên bản mới được mở cho 5% lưu lượng. Sau 10 phút:

- Checkout success giảm từ 98,5% xuống 91%.
- p95 latency tăng từ 1,2 giây lên 4,8 giây.
- CPU không thay đổi đáng kể.
- Trace cho thấy dịch vụ địa chỉ ngoài phản hồi chậm.

Bạn sẽ đề xuất tiếp tục mở rộng, dừng rollout hay rollback? Nêu bằng chứng còn cần xem.

**Gợi ý:** Dừng mở rộng và đánh giá rollback/traffic shift theo tiêu chí đã thống nhất. Kiểm tra mẫu số, nhóm người dùng, thời gian, error classification, provider status, tác động đến giao dịch đang xử lý và khả năng rollback dữ liệu. CPU bình thường không bác bỏ lỗi phụ thuộc ngoài.

### Bài 4 — Health check và business check

Một API \`/health/ready\` trả 200, nhưng khách không thể hoàn tất thanh toán. Hãy đề xuất hai synthetic/business check an toàn và nêu cách tránh tạo giao dịch thật.

**Gợi ý:** Kiểm tra luồng báo giá hoặc tạo payment intent sandbox với tài khoản synthetic; không capture tiền thật, không gửi thông báo cho khách thật, cleanup và gắn định danh test riêng.

### Bài 5 — Chuyển incident thành cải tiến

Incident: sau khi consumer restart, một số callback được xử lý lặp và tạo tác dụng phụ trùng. Hãy đề xuất:

1. Một biện pháp giảm tác động tức thời.
2. Một hướng sửa nguyên nhân.
3. Hai test trước phát hành cần bổ sung.
4. Hai telemetry signal cần thêm.
5. Một hành động trong post-incident review.

**Gợi ý:** Tạm giới hạn consumer/retry theo runbook và đối soát giao dịch; sửa idempotency/transaction; test consumer crash sau commit trước ack và callback lặp đồng thời; theo dõi duplicate event, reconciliation mismatch; cập nhật risk/test basis/runbook và kiểm tra hiệu quả.

### Bài 6 — Phân biệt monitoring với validation

Dashboard cho thấy 99,9% request đặt lịch trả HTTP 200. Người dùng vẫn gọi tổng đài vì không biết lịch đã được xác nhận hay chưa. Hãy giải thích vì sao metric này chưa đủ và đề xuất bằng chứng bổ sung.

**Gợi ý:** HTTP 200 đo phản hồi kỹ thuật, không đo hiểu biết của người dùng. Cần business state metric, tỷ lệ yêu cầu PENDING quá lâu, lỗi gửi thông báo, UAT/real-user feedback và kiểm tra người dùng có diễn giải đúng trạng thái hay không.

## 16. Checklist kết hợp kiểm thử và quan sát

### Trước phát hành

- [ ] Requirement, acceptance criteria, risk và test oracle đã rõ.
- [ ] Test case bao gồm đường đi chính, biên, lỗi, retry và trạng thái quan trọng theo rủi ro.
- [ ] Unit, integration, system, acceptance và non-functional test được chọn phù hợp.
- [ ] Môi trường, dữ liệu, mock/sandbox và khác biệt với production được ghi nhận.
- [ ] Có tiêu chí release/rollback và người có quyền quyết định.
- [ ] Telemetry cần thiết đã được thiết kế và kiểm tra, không chứa dữ liệu nhạy cảm không cần thiết.

### Khi triển khai

- [ ] Health/readiness và synthetic checks phù hợp đã sẵn sàng.
- [ ] Canary/rollout có phạm vi, thời lượng, ngưỡng dừng và baseline.
- [ ] Dashboard có business outcome cùng tín hiệu kỹ thuật.
- [ ] Alert có owner, mức độ, runbook và escalation.
- [ ] Rollback, migration và xử lý giao dịch đang dở đã được đánh giá.

### Sau phát hành

- [ ] Theo dõi SLI/SLO, error rate, latency, queue lag và hành trình người dùng.
- [ ] Alert/incident được triage theo tác động, không chỉ theo máy chủ.
- [ ] Log/metric/trace đủ ngữ cảnh để điều tra và tuân thủ quyền riêng tư.
- [ ] Defect production được liên kết với requirement/risk/test phù hợp.
- [ ] Incident review tạo hành động cụ thể cho code, test, thiết kế, telemetry hoặc runbook.
- [ ] Test suite và test basis được cập nhật theo hiểu biết mới.

## 17. Ghi nhớ

**Kiểm thử trước phát hành chủ động tạo điều kiện để đánh giá sản phẩm theo yêu cầu; monitoring và observability cho biết hệ thống đang hoạt động ra sao trong điều kiện thực.** Một bên cung cấp bằng chứng có kiểm soát trước khi triển khai; bên kia phát hiện bất thường, đo trải nghiệm và giúp điều tra trong khi hệ thống phục vụ người dùng.

Đội phát triển cần kết hợp cả hai: kiểm thử để giảm defect và rủi ro trước phát hành; telemetry, alert và rollout có kiểm soát để phát hiện vấn đề thực tế; incident review để chuyển hiểu biết mới thành thay đổi thiết kế, test, vận hành và quy trình. Chất lượng trong SDLC không dừng ở thời điểm deploy — nó tiếp tục được đánh giá và cải thiện trong suốt thời gian sản phẩm hoạt động.
