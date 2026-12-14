# Yêu cầu chất lượng cần có điều kiện đo hoặc quan sát rõ ràng

## 1. Từ “nhanh, ổn định, dễ dùng” đến yêu cầu có thể kiểm chứng

Một nhóm phát triển nhận yêu cầu: “Trang đặt phòng phải tải nhanh, hệ thống ổn định và dễ sử dụng”. Developer có thể tối ưu API, tester có thể đo thời gian phản hồi, product owner có thể kỳ vọng người dùng hoàn thành tác vụ thuận lợi. Nhưng nếu không định nghĩa “nhanh”, “ổn định” và “dễ sử dụng” có nghĩa gì trong bối cảnh cụ thể, mỗi người sẽ đánh giá theo một cách khác nhau. Nhóm khó thống nhất **khi nào yêu cầu đã đạt**.

Yêu cầu chất lượng thường mô tả thuộc tính như hiệu năng, độ tin cậy, bảo mật, khả năng sử dụng, khả năng tiếp cận, tương thích hoặc khả năng bảo trì. Để kiểm thử được, yêu cầu cần nói rõ **điều kiện đánh giá, đại lượng hoặc hành vi quan sát, ngưỡng chấp nhận và cách thu thập bằng chứng**.

Trong chương **Yêu cầu và tiêu chí** của module **VALIDATION_TESTING_FUNDAMENTALS**, bài này giúp bạn biến những tính từ chung chung thành yêu cầu có thể đo hoặc quan sát. Sau bài học, bạn có thể:

1. Phân biệt yêu cầu chức năng với yêu cầu chất lượng và nhận diện câu chữ chưa thể kiểm thử.
2. Viết yêu cầu chất lượng có đối tượng, điều kiện, chỉ số/hành vi, ngưỡng và phương pháp đánh giá.
3. Chọn đại lượng phù hợp như p95 latency, tỷ lệ lỗi, thời gian phục hồi, tỷ lệ hoàn thành tác vụ hoặc hành vi truy cập.
4. Phân biệt mục tiêu, ngưỡng chấp nhận, baseline và điều kiện thử nghiệm.
5. Xây dựng test oracle cho yêu cầu định lượng và định tính, bao gồm cách xử lý trường hợp biên.
6. Truy vết yêu cầu chất lượng tới test condition, test case, bằng chứng và rủi ro còn lại.

**Tình huống xuyên suốt (giả định học tập):** Một ứng dụng đặt phòng họp có web UI, API và cơ sở dữ liệu. Các số liệu và ngưỡng trong bài chỉ là ví dụ để học cách viết yêu cầu; chúng không phải chuẩn phổ quát hoặc cam kết cho một hệ thống cụ thể.

## 2. Yêu cầu chất lượng là gì và vì sao cần tiêu chí rõ?

### 2.1. Yêu cầu chức năng và yêu cầu chất lượng trả lời hai câu hỏi khác nhau

- **Yêu cầu chức năng (functional requirement):** hệ thống cần làm gì, xử lý quy tắc nào, nhận đầu vào nào và tạo ra kết quả gì?
- **Yêu cầu chất lượng (quality requirement):** hệ thống cần thực hiện chức năng đó với mức chất lượng nào, trong điều kiện nào và với giới hạn chấp nhận ra sao?

Ví dụ:

| Loại | Câu mô tả | Điều cần kiểm tra |
| --- | --- | --- |
| Chức năng | Người dùng có thể đặt phòng còn trống | Đặt phòng hợp lệ tạo lịch theo quy tắc |
| Chất lượng hiệu năng | API đặt phòng phản hồi trong giới hạn đã chốt ở tải tham chiếu | Thời gian phản hồi theo percentile, tải và tỷ lệ lỗi |
| Chất lượng độ tin cậy | Sau khi dịch vụ khởi động lại, lịch đã xác nhận vẫn được giữ | Tính toàn vẹn dữ liệu sau phục hồi |
| Chất lượng khả dụng | Người dùng lần đầu có thể hoàn thành tác vụ đặt phòng mà không cần trợ giúp vượt tiêu chí | Quan sát tác vụ, lỗi thao tác và tỷ lệ hoàn thành |
| Chất lượng bảo mật | Người không có quyền không thể đọc hoặc hủy lịch của người khác | Kiểm tra quyền trên API và dữ liệu trả về |

Một tính năng có thể **đúng về chức năng nhưng chất lượng không đạt**. Ví dụ, API tạo lịch chính xác nhưng mất 15 giây để phản hồi trong giờ cao điểm. Ngược lại, trang có thể tải rất nhanh nhưng tạo lịch trùng. Cần có căn cứ riêng cho cả hai nhóm.

### 2.2. Chất lượng không thể đo bằng một con số duy nhất

Các thuộc tính chất lượng khác nhau cần phương pháp khác nhau:

| Thuộc tính | Câu hỏi chất lượng | Bằng chứng thường dùng |
| --- | --- | --- |
| **Functional suitability** — tính phù hợp chức năng | Các chức năng có đầy đủ, chính xác và phù hợp mục đích không? | Test case nghiệp vụ, oracle, kết quả đầu ra |
| **Performance efficiency** — hiệu năng | Thời gian phản hồi, thông lượng và mức sử dụng tài nguyên ra sao? | Load test, latency percentile, throughput, resource metrics |
| **Reliability** — độ tin cậy | Hệ thống duy trì và phục hồi hoạt động thế nào khi lỗi? | Soak/failover/recovery test, availability, error logs |
| **Security** — bảo mật | Tính bí mật, toàn vẹn, xác thực và phân quyền được bảo vệ ra sao? | Security test, threat-based checks, audit logs |
| **Usability** — khả năng sử dụng | Người dùng có thể hoàn thành tác vụ hiệu quả, dễ hiểu không? | Usability test, task success, thời gian và quan sát |
| **Accessibility** — khả năng tiếp cận | Người dùng có nhu cầu và cách tương tác khác nhau có thể tiếp cận chức năng không? | Keyboard, screen reader, tiêu chí tiếp cận đã chọn |
| **Compatibility** — tính tương thích | Hệ thống có hoạt động phù hợp trên môi trường/thiết bị cần hỗ trợ không? | Ma trận trình duyệt, thiết bị, API và kết quả chạy |
| **Maintainability** — khả năng bảo trì | Thay đổi, phân tích và kiểm thử hệ thống có thể thực hiện hiệu quả không? | Review, cấu trúc mã, độ phức tạp, thời gian sửa và test |
| **Portability** — khả năng chuyển đổi | Hệ thống có thể triển khai/chạy trong môi trường mục tiêu khác không? | Kiểm tra cài đặt, cấu hình và chuyển môi trường |

Bảng là gợi ý phân nhóm, không phải danh sách đầy đủ cho mọi sản phẩm. Hãy chọn thuộc tính dựa trên **mục tiêu, người dùng, kiến trúc và hậu quả nếu không đạt**.

## 3. Cấu trúc của một yêu cầu chất lượng có thể kiểm chứng

### 3.1. Sáu thành phần nên làm rõ

Một yêu cầu chất lượng hữu ích thường có các thành phần:

1. **Đối tượng/thuộc tính:** thành phần, luồng hoặc nhóm người dùng nào được đánh giá?
2. **Điều kiện:** tải, dữ liệu, thiết bị, mạng, thời điểm, trạng thái hoặc cấu hình nào?
3. **Đại lượng/hành vi quan sát:** đo thời gian, tỷ lệ, số lượng, kết quả hay hành vi cụ thể nào?
4. **Ngưỡng/tiêu chí chấp nhận:** giá trị nào đạt, giá trị nào không đạt?
5. **Phương pháp và nguồn đo:** công cụ, điểm bắt đầu/kết thúc, cách lấy mẫu, nguồn dữ liệu nào?
6. **Phạm vi và ngoại lệ:** môi trường, phiên bản, luồng nào thuộc phạm vi; điều gì được loại trừ?

Có thể dùng mẫu:

> **Trong [điều kiện và phạm vi], [đối tượng] phải [đạt đại lượng/hành vi] với [ngưỡng hoặc tiêu chí], được đánh giá bằng [phương pháp/điểm đo] trong [khoảng thời gian hoặc số lần thử].**

Mẫu này không bắt buộc phải tạo một câu văn dài. Có thể tách thành yêu cầu và bảng tiêu chí đo kèm theo, miễn mọi người hiểu giống nhau.

### 3.2. Ví dụ chuyển câu mơ hồ thành câu kiểm chứng được

| Câu mơ hồ | Vấn đề | Phiên bản có thể kiểm chứng (giả định) |
| --- | --- | --- |
| Trang phải nhanh | Không rõ trang nào, tải nào, đo từ đâu | Trong tải 50 người dùng ảo, p95 thời gian từ khi gửi request tìm phòng đến khi nhận response phải ≤ 2 giây trong bài đo 10 phút |
| Hệ thống phải ổn định | Không định nghĩa lỗi hay thời gian đánh giá | Trong bài soak test 8 giờ ở tải tham chiếu, tỷ lệ request lỗi không vượt ngưỡng đã thống nhất và không phát hiện tăng trưởng bộ nhớ không kiểm soát |
| Dễ sử dụng | Không xác định người dùng, tác vụ và tiêu chí | Ít nhất 9/10 người tham gia thuộc nhóm mục tiêu hoàn thành tác vụ đặt phòng không cần trợ giúp trực tiếp trong kịch bản đã mô tả |
| Bảo mật tốt | Không nêu tài nguyên hay hành vi cấm | Tài khoản không có quyền quản lý không thể đọc hoặc hủy booking của người khác qua UI và API; trạng thái dữ liệu không thay đổi |
| Tương thích mọi trình duyệt | “Mọi” không có phạm vi hữu hạn | Chức năng đặt phòng phải đạt bộ test đã định trên các phiên bản trình duyệt và hệ điều hành được liệt kê trong ma trận hỗ trợ |
| Khôi phục nhanh | Không rõ phục hồi thành phần nào và đo từ mốc nào | Sau khi tiến trình API chính bị dừng trong môi trường phục hồi thử nghiệm, dịch vụ phải phục hồi nhận request thành công trong ≤ 5 phút, dữ liệu booking đã xác nhận vẫn toàn vẹn |

Các ngưỡng như 2 giây, 8 giờ, 9/10 hay 5 phút chỉ **minh họa cách viết**. Không dùng chúng như chuẩn áp dụng cho mọi ứng dụng. Người phụ trách sản phẩm, kiến trúc, vận hành và các bên liên quan phải thống nhất ngưỡng dựa trên nhu cầu, rủi ro, chi phí và năng lực kỹ thuật.

### 3.3. Câu yêu cầu có thể kiểm tra không nhất thiết phải chỉ có số

Một số thuộc tính không thể mô tả đầy đủ bằng một con số duy nhất. Ví dụ:

- Người dùng có thể điều hướng form bằng bàn phím và nhận biết focus.
- Khi đặt phòng thất bại, giao diện không thể hiện nhầm trạng thái Confirmed.
- Người dùng biết cách khắc phục khi khung giờ vừa bị người khác chiếm.
- Thông tin lỗi không làm lộ dữ liệu nhạy cảm.

Các câu này vẫn có thể kiểm chứng nếu mô tả **hành vi quan sát được, bối cảnh, tiêu chí đạt và cách thu thập bằng chứng**. Định lượng là một cách tăng tính rõ ràng, không phải điều kiện duy nhất để một yêu cầu có thể kiểm thử.

## 4. Đo lường: chọn đúng đại lượng trước khi chọn ngưỡng

### 4.1. Đừng dùng một metric cho nhiều mục đích

Ví dụ “trang nhanh” có thể nói về:

- Thời gian tải tài liệu HTML ban đầu.
- Thời gian API trả kết quả.
- Thời gian nội dung quan trọng xuất hiện.
- Thời gian người dùng hoàn thành tác vụ.
- Thời gian hệ thống xử lý một giao dịch từ đầu tới cuối.

Các phép đo không thể thay thế nhau. API trả nhanh nhưng UI có thể vẫn chậm do JavaScript, tải ảnh, nhiều request phụ hoặc cách bố trí giao diện.

### 4.2. Một số đại lượng hiệu năng thường gặp

| Metric | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| **Response time / latency** | Thời gian từ điểm bắt đầu tới điểm kết thúc của một request hoặc thao tác | Phải định nghĩa điểm đo và đơn vị |
| **p50 / median** | 50% mẫu có thời gian không vượt giá trị này | Đại diện mức giữa, không thể hiện đuôi chậm |
| **p95 / p99** | 95% / 99% mẫu có thời gian không vượt giá trị này | Hữu ích để nhìn phần chậm của phân phối; cần đủ mẫu |
| **Throughput** | Số request/transaction hoàn tất trong một đơn vị thời gian | Phải nêu request thành công hay tổng request |
| **Error rate** | Tỷ lệ request hoặc giao dịch lỗi theo định nghĩa | Cần phân loại lỗi client, server, timeout và lỗi nghiệp vụ |
| **Resource utilization** | CPU, memory, disk I/O, network, connection pool | Đo cùng tải và thời gian; mức cao không tự động là failure nếu chưa có tiêu chí |
| **Queue depth / lag** | Số công việc chờ hoặc độ trễ xử lý nền | Quan trọng với kiến trúc bất đồng bộ |
| **Saturation** | Mức hệ thống chạm giới hạn tài nguyên/khả năng phục vụ | Giúp phát hiện điểm nghẽn và khả năng mở rộng |

**Trung bình (average) có thể che giấu các request rất chậm.** Ví dụ 95 request mất 0,5 giây và 5 request mất 8 giây; average vẫn có thể trông chấp nhận được trong khi nhóm người dùng ở đuôi phân phối gặp trải nghiệm xấu. Vì vậy cần chọn metric phản ánh rủi ro.

### 4.3. Ví dụ định nghĩa phép đo p95

Một yêu cầu minh họa:

> Trong bài đo 10 phút với 50 người dùng ảo đồng thời trên môi trường performance-test được cấu hình theo baseline B, p95 của thời gian từ khi API nhận request POST /v1/bookings đến khi gửi response phải không vượt 2 giây; tỷ lệ response 5xx và timeout được báo cáo riêng.

Để kiểm thử yêu cầu này, còn phải làm rõ:

- 50 người dùng ảo có tạo tải đều hay tăng dần? Có thời gian ramp-up không?
- Mỗi người dùng gửi bao nhiêu request và theo kịch bản nào?
- Có tính request bị lỗi vào tập latency không? Timeout được xử lý thế nào?
- Môi trường có cùng cấu hình DB/cache và dữ liệu đại diện không?
- Đo ở client hay server? Có bao gồm mạng không?
- Cần bao nhiêu mẫu để percentile có ý nghĩa?
- Nếu p95 đạt nhưng error rate tăng, tiêu chí kết luận tổng thể là gì?

Không nên chọn ngưỡng trước khi hiểu **mục tiêu người dùng và tải vận hành**. Một API nội bộ ít dùng có thể có mục tiêu khác với API thanh toán có nhiều người truy cập.

## 5. Mục tiêu, ngưỡng chấp nhận, baseline và điều kiện thử

### 5.1. Phân biệt bốn khái niệm

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Target / mục tiêu** | Mức mong muốn hướng tới | p95 mục tiêu 1,5 giây |
| **Acceptance threshold / ngưỡng chấp nhận** | Giới hạn để quyết định đạt/chưa đạt | p95 phải ≤ 2 giây |
| **Baseline / đường cơ sở** | Kết quả hoặc cấu hình tham chiếu để so sánh | Build hiện tại p95 = 1,8 giây ở tải 50 người dùng |
| **Test condition / điều kiện đo** | Tải, dữ liệu, môi trường, phiên bản và thời lượng của phép đo | 50 người dùng ảo, 10 phút, dataset X, build Y |

Target không nhất thiết bằng acceptance threshold. Nếu mục tiêu là 1,5 giây và ngưỡng chấp nhận là 2 giây, kết quả 1,8 giây có thể **đạt ngưỡng** nhưng chưa đạt mục tiêu tối ưu. Cần báo cáo đúng ý nghĩa thay vì ghi “tốt” hoặc “xấu” chung chung.

Baseline cũng không phải tiêu chuẩn đúng tuyệt đối. Nếu build cũ đã chậm, build mới cải thiện 20% vẫn có thể chưa đạt ngưỡng người dùng yêu cầu.

### 5.2. Điều kiện thử phải ổn định và có thể lặp lại

Một phép đo chỉ có thể so sánh khi các yếu tố quan trọng được ghi nhận:

- Build/commit, runtime, cấu hình, feature flags.
- Cấu hình CPU/RAM, DB, cache, dịch vụ phụ thuộc.
- Dung lượng và phân bố dữ liệu.
- Tải, số người dùng ảo, tốc độ request, thời lượng.
- Mạng, vị trí client/server và độ trễ mô phỏng.
- Thời điểm chạy, trạng thái khởi động nóng/lạnh.
- Cách thu thập và xử lý mẫu, percentile, lỗi và ngoại lệ.

Nếu build A đo trên môi trường nhỏ còn build B đo trên môi trường lớn, kết quả không thể so sánh trực tiếp mà không phân tích ảnh hưởng của môi trường.

## 6. Viết tiêu chí quan sát cho các thuộc tính chất lượng

### 6.1. Hiệu năng (performance efficiency)

Một yêu cầu hiệu năng nên chỉ rõ **luồng, tải, đại lượng, ngưỡng, thời lượng và điều kiện**.

Ví dụ giả định:

| ID | Yêu cầu chất lượng | Bằng chứng |
| --- | --- | --- |
| Q-PERF-01 | Với 50 người dùng ảo đồng thời trong 10 phút, p95 của API tìm phòng ≤ 2 giây | Load test report, latency distribution, error rate |
| Q-PERF-02 | Trong cùng tải tham chiếu, throughput thành công ≥ 40 request/giây | Số giao dịch thành công theo thời gian, log lỗi |
| Q-PERF-03 | Sau bài soak test 8 giờ ở tải 30 người dùng ảo, memory không tăng liên tục vượt baseline/giới hạn được thống nhất | Memory trend, GC/resource metrics, error log |

Không nên chỉ ghi “CPU dưới 80%” nếu không giải thích vì sao ngưỡng ấy liên quan trải nghiệm hoặc giới hạn hạ tầng. Một hệ thống có thể sử dụng CPU cao nhưng vẫn đáp ứng tốt; ngược lại CPU thấp nhưng chờ DB khiến latency cao.

### 6.2. Độ tin cậy (reliability)

Độ tin cậy liên quan khả năng duy trì và phục hồi hoạt động trong điều kiện xác định. Một số tiêu chí:

- **Availability:** tỷ lệ thời gian dịch vụ sẵn sàng theo cửa sổ đo và định nghĩa downtime.
- **Failure rate:** tần suất hoặc tỷ lệ failure trong một tập giao dịch.
- **Recovery time:** thời gian từ sự cố được xác định đến khi dịch vụ khôi phục theo tiêu chí.
- **Data integrity:** dữ liệu đã xác nhận không mất hoặc sai sau phục hồi.
- **Fault tolerance:** hành vi khi một thành phần phụ thuộc gặp lỗi.

Ví dụ yêu cầu minh họa:

> Trong bài diễn tập dừng một instance API ở môi trường resilience-test, hệ thống tiếp tục phục vụ request qua instance còn lại; không có booking Confirmed bị mất; thời gian phục hồi luồng đặt phòng không vượt 5 phút.

Để đánh giá, cần ghi rõ lỗi nào được tiêm, thời điểm bắt đầu, tiêu chí “phục hồi”, trạng thái giao dịch đang xử lý và cách đối chiếu dữ liệu. Không dùng một bài failover đơn giản để kết luận hệ thống chịu được mọi dạng sự cố.

### 6.3. Bảo mật (security)

Yêu cầu bảo mật nên mô tả **tài sản, chủ thể, hành động, quyền, điều kiện và kết quả cần quan sát**.

| Yêu cầu mơ hồ | Yêu cầu quan sát được hơn |
| --- | --- |
| Dữ liệu phải an toàn | Tài khoản không có quyền quản lý không thể đọc hoặc hủy booking của người khác qua UI hoặc API |
| Không được lộ thông tin | Response/log trong các luồng đã định không chứa token, mật khẩu hoặc trường dữ liệu bị cấm theo chính sách |
| Phải đăng nhập an toàn | Các endpoint được chỉ định từ chối request không có credential hợp lệ; kiểm tra hết hạn và thu hồi token theo hợp đồng |

Security test cần dựa trên threat model, phân quyền, dữ liệu nhạy cảm và chính sách có thẩm quyền. **Không phải chỉ có HTTP 403 là đủ**: phải kiểm tra trạng thái dữ liệu không bị thay đổi, không có side effect và thông tin phản hồi không làm lộ dữ liệu.

### 6.4. Khả năng sử dụng (usability)

“Dễ sử dụng” nên được diễn đạt thành tác vụ, người dùng và tiêu chí quan sát. Ví dụ:

> Trong usability test với 10 người thuộc nhóm nhân viên mục tiêu chưa sử dụng tính năng trước đó, ít nhất 9 người hoàn thành tác vụ đặt phòng không cần trợ giúp trực tiếp; ghi lại thời gian, lỗi thao tác và những bước gây nhầm lẫn.

Số người và tỷ lệ là **mục tiêu minh họa**, không phải ngưỡng nghiên cứu áp dụng cho mọi dự án. Khi viết yêu cầu, cần xác định tiêu chí “hoàn thành”, “trợ giúp” và cách tuyển người tham gia.

### 6.5. Khả năng tiếp cận (accessibility)

Một yêu cầu có thể quan sát:

- Người dùng có thể hoàn thành luồng đặt phòng chỉ bằng bàn phím, theo thứ tự focus hợp lý.
- Trường nhập có tên truy cập phù hợp; lỗi được liên kết với trường tương ứng.
- Trạng thái cập nhật quan trọng được công nghệ hỗ trợ nhận biết theo tiêu chí đã chọn.
- Độ tương phản và cấu trúc nội dung đáp ứng phiên bản tiêu chí tiếp cận được dự án xác định.

Nếu viện dẫn WCAG hoặc tiêu chuẩn khác, phải ghi **phiên bản, mức, phạm vi và tiêu chí áp dụng**. Một báo cáo công cụ tự động không tự chứng minh mọi tiêu chí tiếp cận đều đạt; cần đánh giá thủ công và thử với phương thức tương tác phù hợp.

### 6.6. Tương thích (compatibility)

Không viết “chạy tốt trên mọi thiết bị”. Hãy xây ma trận hỗ trợ:

| Nền tảng | Phiên bản trong phạm vi hỗ trợ | Luồng cần kiểm tra |
| --- | --- | --- |
| Chrome desktop | Các phiên bản được sản phẩm hỗ trợ tại thời điểm phát hành | Tìm phòng, đặt, hủy |
| Safari desktop | Phiên bản hỗ trợ đã chốt | Đặt phòng, ngày giờ và timezone |
| Mobile Safari | Thiết bị/phiên bản iOS trong ma trận | Form, bàn phím, trạng thái |
| Chrome Android | Thiết bị/phiên bản Android trong ma trận | Tìm kiếm, đặt, xem lịch |

Các phiên bản cụ thể cần được sản phẩm chốt theo dữ liệu người dùng và chính sách hỗ trợ. **Ma trận có phạm vi rõ** giúp kiểm thử có thể lặp lại; từ “mọi” không thể là tiêu chí thực thi nếu không xác định miền hỗ trợ.

### 6.7. Khả năng bảo trì (maintainability)

Một số tiêu chí có thể quan sát hoặc đo:

- Thay đổi một quy tắc đặt phòng có thể được cô lập ở module phù hợp, không phải sửa nhiều thành phần không liên quan.
- Test suite có thể chạy trong thời gian mục tiêu được thống nhất trên CI.
- Defect có log và ID đủ để khoanh vùng thành phần.
- Tài liệu API và test basis được cập nhật cùng phiên bản thay đổi.

Không nên đặt một ngưỡng độ phức tạp code duy nhất làm đại diện cho maintainability. Metric code chỉ là tín hiệu; cần kết hợp review kiến trúc, trải nghiệm sửa đổi, độ ổn định của test và khả năng chẩn đoán.

## 7. Viết yêu cầu định tính nhưng vẫn có thể kiểm chứng

### 7.1. Định tính không có nghĩa là mơ hồ

Có những yêu cầu không nên ép thành con số nếu con số làm mất ý nghĩa. Ví dụ:

> “Khi khung giờ vừa bị người khác đặt, hệ thống phải giải thích rõ rằng khung không còn khả dụng và cung cấp cách tìm khung khác mà không làm mất các thông tin người dùng đã nhập còn hợp lệ.”

Có thể kiểm tra bằng cách:

1. Thiết lập tình huống khung giờ bị chiếm sau khi người dùng mở màn hình.
2. Người dùng gửi yêu cầu đặt.
3. Quan sát thông báo, nội dung form còn giữ, đường dẫn/đề xuất tiếp tục.
4. Xác minh người dùng hiểu trạng thái và có thể chọn khung khác.
5. Ghi tiêu chí chấp nhận: không thông báo Confirmed, không xóa dữ liệu hợp lệ ngoài dự kiến, có hành động tiếp theo rõ.

### 7.2. Tạo rubric quan sát

Ví dụ rubric cho thông báo lỗi:

| Mức | Tiêu chí quan sát |
| --- | --- |
| **Đạt** | Nêu rõ khung đã hết chỗ, không báo đặt thành công, giữ thông tin phù hợp và chỉ dẫn bước tiếp theo |
| **Đạt một phần** | Không báo thành công nhưng thông điệp chung chung hoặc người dùng không biết cách tiếp tục |
| **Không đạt** | Báo Confirmed sai, mất dữ liệu quan trọng hoặc không có cách phục hồi theo yêu cầu |

Rubric nên được định nghĩa trước khi đánh giá và dùng nhất quán giữa người đánh giá. Có thể bổ sung câu hỏi kiểm tra hiểu biết của người dùng hoặc quan sát hành động thực tế.

### 7.3. Phân biệt tiêu chí tuân thủ và đánh giá trải nghiệm

- **Tuân thủ kỹ thuật:** form có label, focus order, thông báo lỗi được gắn đúng trường.
- **Trải nghiệm:** người dùng có hiểu lỗi và tìm được cách tiếp tục không?

Một form đạt các kiểm tra kỹ thuật về label vẫn có thể gây khó hiểu vì thuật ngữ nghiệp vụ. Ngược lại, một người tham gia hoàn thành tác vụ không chứng minh mọi yêu cầu accessibility được đáp ứng. Cần hai góc nhìn khi rủi ro yêu cầu.

## 8. Xác định oracle và cách đo để tránh tranh luận sau khi test

### 8.1. Định nghĩa Pass/Fail trước khi chạy

Mỗi yêu cầu chất lượng cần trả lời:

- Đại lượng hoặc hành vi nào được đo?
- Phạm vi mẫu nào được tính?
- Đơn vị và độ chính xác ra sao?
- Ngưỡng so sánh dùng dấu nhỏ hơn, nhỏ hơn hoặc bằng, lớn hơn hay lớn hơn hoặc bằng nào?
- Nếu có lỗi hoặc timeout, cách tính mẫu số thế nào?
- Dữ liệu nào được loại trừ và lý do?
- Công cụ/nguồn dữ liệu nào được xem là có thẩm quyền?

Ví dụ yêu cầu “p95 ≤ 2 giây” cần quy định p95 tính trên **tất cả request hay chỉ request thành công**. Nếu 20% request timeout và bị loại khỏi tập tính latency, p95 của phần còn lại có thể đẹp nhưng chất lượng tổng thể vẫn không đạt. Cần báo latency và tỷ lệ lỗi riêng, hoặc định nghĩa phép đo phù hợp hơn.

### 8.2. Test case cho Q-PERF-01

**TC-PERF-BOOK-01 — Đo p95 API tìm phòng ở tải tham chiếu**

- **Test basis:** Q-PERF-01 và cấu hình performance baseline B.
- **Mục tiêu:** đánh giá p95 theo điều kiện tải đã thống nhất.
- **Môi trường:** performance-test, build và cấu hình được ghi nhận; dữ liệu phòng đại diện.
- **Điều kiện:** 50 người dùng ảo đồng thời, ramp-up theo kịch bản đã duyệt, thời lượng đo 10 phút sau giai đoạn warm-up.
- **Bước:** khởi tạo dữ liệu → chạy workload tìm phòng → thu timestamp request/response → phân loại response thành công, lỗi, timeout → tổng hợp phân phối latency.
- **Expected:** p95 không vượt 2 giây; error rate được báo cáo và so với tiêu chí riêng nếu có.
- **Actual:** để trống trước khi chạy.
- **Evidence:** báo cáo load tool, cấu hình, build, số mẫu, latency percentiles, error rate, resource metrics.
- **Giới hạn:** kết quả chỉ đại diện cho workload và môi trường đã mô tả.

Nếu p95 = 1,8 giây nhưng tỷ lệ timeout = 10%, không thể chỉ ghi “Pass” nếu mục tiêu chất lượng còn yêu cầu tỷ lệ lỗi thấp. Cần áp dụng **quy tắc kết hợp tiêu chí** đã thống nhất.

### 8.3. Test case cho Q-USABILITY-01

**TC-USE-BOOK-01 — Người dùng mục tiêu tự hoàn thành tác vụ đặt phòng**

- **Test basis:** Q-USABILITY-01, kịch bản và tiêu chí tuyển người tham gia.
- **Mục tiêu:** xem người dùng mới có thể hoàn thành tác vụ và hiểu trạng thái cuối không.
- **Đối tượng:** người tham gia phù hợp với nhóm nhân viên mục tiêu, chưa được hướng dẫn trước về vị trí thao tác.
- **Bối cảnh:** thiết bị và mạng theo môi trường nghiên cứu đã xác định; dữ liệu phòng giả lập.
- **Nhiệm vụ:** “Hãy tìm một phòng phù hợp cho cuộc họp ngày mai và đặt lịch từ 09:00 đến 10:00.”
- **Expected:** người tham gia chọn đúng phòng/thời gian, hoàn tất đặt, nhận biết trạng thái Confirmed mà không cần trợ giúp vượt tiêu chí.
- **Quan sát:** hoàn thành/không, thời gian, lỗi, điểm cần trợ giúp, cách người dùng diễn giải thông báo.
- **Evidence:** bảng quan sát ẩn danh, kịch bản, thiết bị, phiên bản, ghi chú có đồng ý phù hợp.
- **Giới hạn:** kết quả mẫu nhỏ không đại diện tự động cho toàn bộ người dùng.

Với nghiên cứu sử dụng, test oracle có thể là **rubric đã định nghĩa trước** thay vì một giá trị số duy nhất. Phải nêu rõ ai đánh giá, cách giải quyết bất đồng và những yếu tố có thể gây thiên lệch.

## 9. Từ yêu cầu chất lượng đến kế hoạch kiểm thử

### 9.1. Ma trận truy vết ví dụ

| Requirement ID | Thuộc tính | Tiêu chí | Test condition / Test ID | Bằng chứng |
| --- | --- | --- | --- | --- |
| Q-PERF-01 | Hiệu năng | p95 API tìm phòng ≤ 2 giây ở tải tham chiếu | TC-PERF-BOOK-01 | Latency distribution, workload, build |
| Q-REL-01 | Độ tin cậy | Sau failover, booking Confirmed không mất | TC-REL-RECOVERY-01 | Trạng thái trước/sau, recovery time, logs |
| Q-SEC-01 | Bảo mật | Non-owner không đọc/hủy booking người khác | TC-SEC-OWNER-01 | Response, state unchanged, audit |
| Q-USE-01 | Khả năng sử dụng | Người dùng mục tiêu hoàn thành tác vụ theo rubric | TC-USE-BOOK-01 | Task result, time, observations |
| Q-ACC-01 | Tiếp cận | Luồng đặt phòng có thể thao tác bằng bàn phím theo tiêu chí đã chọn | TC-ACC-KEYBOARD-01 | Focus sequence, accessible name, manual findings |
| Q-COMP-01 | Tương thích | Luồng cốt lõi đạt trên nền tảng trong ma trận hỗ trợ | TC-COMP-MATRIX-01 | Kết quả theo browser/device/version |
| Q-MAINT-01 | Bảo trì | Bộ test hồi quy chạy trong ngưỡng CI đã thống nhất | TC-CI-DURATION-01 | Pipeline duration, flaky rate, test reports |

Các ID là ví dụ. Mỗi hàng cần có người sở hữu, phiên bản yêu cầu, ưu tiên và trạng thái thực thi trong dự án.

### 9.2. Chọn test thủ công hay tự động

| Tự động hóa phù hợp khi | Thủ công/quan sát có ích khi |
| --- | --- |
| Có metric, ngưỡng và dữ liệu tạo được ổn định | Đánh giá cách người dùng hiểu thông báo |
| Cần chạy hồi quy hiệu năng ở workload cố định | Khám phá điểm gây nhầm lẫn trong luồng mới |
| Có thể kiểm tra quyền và trạng thái cuối qua API | Đánh giá mức dễ tiếp cận với phương thức tương tác thực tế |
| Cần lặp test tương thích trên ma trận thiết bị | Quan sát hành vi trên thiết bị và bối cảnh thực |

Hai cách không loại trừ nhau. Có thể tự động đo p95 và kiểm tra API, sau đó thực hiện usability test để hiểu vì sao người dùng vẫn mất nhiều thời gian hoàn thành toàn bộ tác vụ.

### 9.3. Rủi ro nếu chỉ chọn metric dễ đo

Nhóm có thể tập trung p95 API vì dễ lấy số, nhưng bỏ qua:

- Người dùng không biết phòng đã được đặt hay chưa.
- Người dùng dùng bàn phím không thể hoàn thành form.
- Hệ thống lưu lịch sai múi giờ.
- Sau failover, booking mất dù API vẫn phản hồi nhanh.
- Lỗi bảo mật hiếm nhưng tác động lớn.

**Dễ đo không đồng nghĩa quan trọng nhất.** Chọn yêu cầu chất lượng dựa trên mục tiêu, hậu quả và nhóm người dùng; chọn metric sau khi hiểu rủi ro.

## 10. Điều kiện thử nghiệm và khả năng lặp lại

### 10.1. Ghi rõ môi trường cho từng phép đo

Một yêu cầu chất lượng có thể chỉ đạt trong điều kiện cụ thể. Khi chạy test, cần lưu:

- Build/commit và phiên bản dependency.
- Cấu hình server, DB, cache, feature flag.
- Thiết bị, trình duyệt, hệ điều hành, runtime.
- Vị trí mạng, độ trễ, giới hạn băng thông nếu có.
- Dataset và kích thước dữ liệu.
- Số người dùng ảo, tốc độ, thời lượng, kịch bản.
- Mốc thời gian, múi giờ và đồng hồ tham chiếu.
- Công cụ, cách tính metric, mẫu bị loại và lý do.

Nếu không lưu những thông tin này, người khác khó tái lập kết quả hoặc giải thích vì sao build mới có số đo khác.

### 10.2. Tránh “tối ưu số đo” bằng cách làm sai mục tiêu

Ví dụ nhóm giảm p95 bằng cách trả response “OK” trước khi lưu booking. API trông nhanh hơn nhưng hệ thống có thể mất lịch khi tiến trình bị dừng. Đây là tối ưu metric sai vì chỉ đo latency mà không kiểm tra **tính toàn vẹn và độ tin cậy**.

Mỗi metric nên được đặt cạnh các chỉ số bảo vệ cần thiết:

- Latency đi cùng error rate và tính đúng của giao dịch.
- Throughput đi cùng số giao dịch thành công và dữ liệu cuối.
- Availability đi cùng khả năng hoàn thành tác vụ và phục hồi.
- Task completion đi cùng lỗi nghiêm trọng, nhầm trạng thái và khả năng tiếp cận.

Không nên để một chỉ số trở thành mục tiêu duy nhất nếu nó có thể bị cải thiện bằng cách làm giảm chất lượng khác.

## 11. Xử lý yêu cầu chất lượng mơ hồ hoặc không thể đo trực tiếp

### 11.1. Khi người yêu cầu chỉ dùng tính từ

Ví dụ “hệ thống phải rất an toàn”. Hãy đặt câu hỏi:

- Tài sản cần bảo vệ là gì?
- Chủ thể nào có thể truy cập?
- Hành động nào được phép/cấm?
- Mối đe dọa hoặc rủi ro nào đang quan tâm?
- Kết quả sai được quan sát qua đâu?
- Phạm vi kiểm tra, môi trường và phiên bản nào?
- Tiêu chí chấp nhận dựa trên chính sách hay quyết định nào?

Không tự chuyển “rất an toàn” thành “không có lỗ hổng bảo mật” hoặc một điểm số tùy ý.

### 11.2. Khi không thể đưa ra một ngưỡng duy nhất

Một số yêu cầu có thể cần **rubric nhiều mức**, đánh giá chuyên gia hoặc bằng chứng định tính. Ví dụ, khả năng sử dụng có thể có tiêu chí:

- Không có người dùng nào trong mẫu bị dẫn tới trạng thái đặt thành công giả.
- Phần lớn người dùng mục tiêu hoàn thành tác vụ không cần trợ giúp trực tiếp.
- Các điểm vướng nghiêm trọng được ghi nhận và xử lý.
- Người dùng hiểu đúng bước tiếp theo khi không còn phòng.

Đây vẫn là tiêu chí kiểm chứng được nếu định nghĩa rõ mẫu, tác vụ, cách đánh giá và điều kiện dừng. Nếu chỉ nói “giao diện thân thiện”, chưa đủ.

### 11.3. Khi các bên chưa thống nhất ngưỡng

Ghi lại:

- Yêu cầu gốc và nguồn sở hữu.
- Các phương án ngưỡng cùng hệ quả.
- Bằng chứng baseline hoặc dữ liệu người dùng.
- Rủi ro nếu chọn quá cao/quá thấp.
- Người có thẩm quyền ra quyết định và thời hạn chốt.

Có thể tiếp tục kiểm thử các điều kiện đã rõ, nhưng những test phụ thuộc ngưỡng chưa được thống nhất phải ở trạng thái **Pending Clarification** hoặc tương đương. Không tự chọn một ngưỡng rồi dùng nó làm cơ sở mở defect.

## 12. Những sai lầm thường gặp khi viết yêu cầu chất lượng

| Sai lầm | Hậu quả | Cách cải thiện |
| --- | --- | --- |
| Dùng “nhanh”, “ổn định”, “dễ dùng” mà không định nghĩa | Người viết và tester hiểu khác nhau | Chỉ rõ metric/hành vi, điều kiện và tiêu chí |
| Chỉ nêu ngưỡng nhưng không nêu tải | Test không đại diện cho mục tiêu vận hành | Ghi workload, thời lượng và môi trường |
| Dùng average thay cho percentile khi cần nhìn đuôi chậm | Che giấu nhóm request rất chậm | Chọn p95/p99 và báo error rate |
| Không xác định điểm bắt đầu/kết thúc phép đo | Các kết quả không so sánh được | Định nghĩa measurement boundary |
| Gộp latency và error rate vào một kết luận | Hệ thống chậm/lỗi có thể bị che khuất | Định nghĩa tiêu chí riêng và quy tắc tổng hợp |
| Viết “hỗ trợ mọi thiết bị” | Không có ma trận thực thi hữu hạn | Chốt nền tảng và phiên bản được hỗ trợ |
| Chỉ dùng công cụ tự động cho accessibility/usability | Bỏ sót vấn đề cần quan sát và đánh giá con người | Kết hợp kiểm tra tự động, thủ công và người dùng |
| Không quản lý phiên bản yêu cầu | Test Pass/Fail theo căn cứ lỗi thời | Version baseline và truy vết thay đổi |
| Dùng metric dễ đo làm mục tiêu duy nhất | Tối ưu một chỉ số nhưng làm hỏng chất lượng khác | Ghép metric với guardrail và rủi ro |
| Chỉ viết expected, không viết nguồn oracle | Tranh luận khi kết quả khác nhau | Ghi nguồn và người xác nhận |

## 13. Bài thực hành: viết lại yêu cầu chất lượng cho dịch vụ đặt phòng

### 13.1. Đề bài

Nhóm sản phẩm nhận các mô tả:

- “Tìm phòng phải nhanh.”
- “Không được mất lịch.”
- “Giao diện phải dễ hiểu.”
- “Bảo mật phải tốt.”
- “Hỗ trợ các trình duyệt phổ biến.”

Hãy viết lại thành ít nhất **năm yêu cầu chất lượng** có điều kiện đo hoặc quan sát rõ. Mỗi yêu cầu cần nêu:

1. ID và thuộc tính chất lượng.
2. Đối tượng/luồng.
3. Điều kiện môi trường/tải/nhóm người dùng.
4. Metric hoặc hành vi quan sát.
5. Ngưỡng/tiêu chí chấp nhận hoặc rubric.
6. Phương pháp và bằng chứng.
7. Rủi ro còn lại nếu đạt tiêu chí.

### 13.2. Ví dụ đáp án tham khảo

| ID | Yêu cầu chất lượng giả định | Phép kiểm tra |
| --- | --- | --- |
| Q1 — Performance | Ở 50 người dùng ảo trong 10 phút trên performance-test, p95 API tìm phòng ≤ 2 giây; error rate báo riêng theo ngưỡng đã thống nhất | Load test, latency và error report |
| Q2 — Reliability | Sau khi dừng một instance API trong bài failover, booking Confirmed không mất; dịch vụ nhận request thành công trở lại trong ≤ 5 phút | Fault injection, recovery timing, so sánh dữ liệu trước/sau |
| Q3 — Security | Tài khoản không phải owner không thể đọc/hủy booking qua UI hoặc API; dữ liệu không thay đổi | Authorization tests, response, state verification |
| Q4 — Usability | Ít nhất 9/10 người thuộc nhóm mục tiêu hoàn thành tác vụ đặt phòng không cần trợ giúp trực tiếp và hiểu trạng thái cuối | Usability task test, rubric, observation |
| Q5 — Compatibility | Luồng tìm, đặt và hủy đạt bộ test cốt lõi trên các browser/device/version được liệt kê trong support matrix | Compatibility matrix và test results |

Ngưỡng và số người trong ví dụ chỉ dùng để minh họa cách viết. Người làm bài cần nêu vì sao các mức đó phù hợp hoặc ghi rõ **cần product owner/architect xác nhận**.

### 13.3. Câu hỏi tự kiểm tra

1. “API nhanh” nhưng tỷ lệ timeout tăng thì có thể kết luận đạt hiệu năng không? **Không**, cần xem tiêu chí latency và error rate cùng nhau.
2. Một test usability 10 người đều hoàn thành có chứng minh mọi người dùng đều dễ sử dụng không? **Không**, kết quả chỉ có phạm vi của mẫu và bối cảnh đã thử.
3. Vì sao phải ghi tải và môi trường? **Để biết điều kiện phép đo và có thể tái lập/so sánh kết quả.**
4. Nếu yêu cầu chỉ ghi “hỗ trợ trình duyệt phổ biến”, có thể mở bug khi một phiên bản bất kỳ lỗi không? **Chưa đủ căn cứ**, cần support matrix và phiên bản hiệu lực.
5. Yêu cầu định tính có kiểm thử được không? **Có**, nếu có hành vi quan sát và rubric/tiêu chí chấp nhận rõ.
6. Ai quyết định ngưỡng chất lượng? **Các bên có thẩm quyền theo quy trình sản phẩm**, dựa trên nhu cầu, rủi ro và năng lực vận hành; tester không tự đặt ngưỡng thay họ.

## 14. Mẫu ngắn dùng trong dự án

Có thể dùng cấu trúc sau cho mỗi yêu cầu chất lượng:

~~~text
Requirement ID:
Tên thuộc tính chất lượng:
Đối tượng / luồng:
Mục đích người dùng hoặc rủi ro:
Điều kiện thử (tải, dữ liệu, môi trường, nhóm người dùng):
Metric / hành vi quan sát:
Đơn vị và cách đo:
Ngưỡng / tiêu chí chấp nhận:
Nguồn oracle / người phê duyệt:
Test method / cấp độ:
Bằng chứng cần lưu:
Phạm vi loại trừ / rủi ro còn lại:
Phiên bản / ngày hiệu lực:
~~~

Mẫu này giúp product, developer, tester và vận hành trao đổi bằng cùng một ngôn ngữ. Với yêu cầu phức tạp, có thể tách tiêu chí thành nhiều dòng hoặc bảng để tránh một câu quá dài.

## 15. Tổng kết: chất lượng phải được mô tả bằng điều kiện có thể đánh giá

Một yêu cầu chất lượng chỉ thực sự hữu ích cho kiểm thử khi người liên quan hiểu **đang đánh giá thuộc tính nào, trong điều kiện nào, đo/quan sát bằng cách nào và mức nào được chấp nhận**. Không phải mọi thuộc tính đều cần một con số; hành vi định tính vẫn kiểm chứng được nếu có bối cảnh, tiêu chí và bằng chứng rõ.

Khi nhận yêu cầu “nhanh, ổn định, dễ dùng, an toàn”, hãy chuyển nó thành các câu hỏi cụ thể:

- Nhanh **ở luồng nào, tải nào, p95 hay thời gian tác vụ, đo từ đâu đến đâu?**
- Ổn định **trong khoảng thời gian nào, với failure nào, phục hồi và dữ liệu cuối ra sao?**
- Dễ dùng **đối với ai, trong tác vụ nào, tiêu chí hoàn thành và trợ giúp thế nào?**
- An toàn **đối với tài sản nào, vai trò nào, hành động nào bị cấm và kiểm tra ở đâu?**
- Tương thích **trên những nền tảng/phiên bản nào và bộ chức năng nào?**

Sau đó truy vết từng yêu cầu tới **test condition → test case → kết quả và bằng chứng → rủi ro còn lại**. Cách làm này giúp kiểm thử không dừng ở câu “đã chạy test”, mà cung cấp căn cứ để đánh giá chất lượng và ra quyết định phát hành có trách nhiệm.
