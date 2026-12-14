# Môi trường sẵn sàng so với sản phẩm đạt yêu cầu

## Mục tiêu học tập

Một bộ kiểm thử chỉ có thể cung cấp bằng chứng đáng tin khi môi trường chạy đủ điều kiện. Tuy nhiên, môi trường mở được ứng dụng, API trả lời hoặc pipeline xanh không chứng minh sản phẩm đạt yêu cầu. Ngược lại, khi một test không chạy được vì cơ sở dữ liệu ngừng hoạt động, không thể kết luận chức năng sản phẩm sai chỉ từ trạng thái đó.

Hai câu hỏi cần được tách riêng:

- **Môi trường đã sẵn sàng để kiểm thử chưa?** Các thành phần, cấu hình, dữ liệu, quyền, dịch vụ phụ thuộc và khả năng quan sát có đáp ứng điều kiện chạy test không?
- **Sản phẩm có đạt yêu cầu không?** Hành vi thực tế của build đang kiểm tra có đáp ứng yêu cầu, quy tắc và tiêu chí chất lượng trong phạm vi đã kiểm thử không?

Sau bài học, người học có thể:

- Phân biệt readiness của môi trường với kết luận chất lượng sản phẩm.
- Xây dựng tiêu chí vào kiểm thử (entry criteria) và checklist sẵn sàng môi trường.
- Kiểm tra build, cấu hình, phụ thuộc, dữ liệu, quyền, cô lập và khả năng quan sát.
- Phân biệt smoke/preflight của môi trường với kiểm thử chức năng sản phẩm.
- Phân loại PASS, FAIL, BLOCKED và NOT RUN đúng nguyên nhân.
- Đánh giá độ tương đồng môi trường, drift cấu hình và rủi ro của phụ thuộc giả lập.
- Ghi nhận giới hạn bằng chứng và đưa ra kết luận có phạm vi rõ ràng.

## 1. Hai câu hỏi khác nhau

Giả sử nhóm đang kiểm thử chức năng chuyển tiền. API không phản hồi vì dịch vụ cơ sở dữ liệu trong môi trường staging bị dừng. Test không thể xác minh số dư sau chuyển tiền. Đây là vấn đề readiness hoặc phụ thuộc môi trường; kết quả của ca kiểm thử là BLOCKED. Chưa có bằng chứng để kết luận logic chuyển tiền của sản phẩm đúng hay sai.

Trong một trường hợp khác, môi trường hoạt động bình thường, request được xử lý, nhưng tài khoản nguồn bị trừ hai lần khi client retry. Đây là failure của sản phẩm trong điều kiện đã kiểm tra. Ca test có thể được đánh dấu FAIL và cần điều tra defect.

Một môi trường sẵn sàng chỉ cho biết có thể tiến hành kiểm thử trong phạm vi xác định. Nó không bảo đảm mọi chức năng đúng. Một sản phẩm có thể có defect dù môi trường ổn định. Một môi trường không sẵn sàng cũng không chứng minh sản phẩm có defect; nó chỉ ngăn nhóm thu thập bằng chứng cần thiết.

### 1.1. Readiness là điều kiện để kiểm thử

**Mức sẵn sàng của môi trường kiểm thử (test environment readiness)** là mức độ môi trường đáp ứng những điều kiện cần thiết để thực hiện một tập hoạt động kiểm thử cụ thể. Readiness có thể bao gồm:

- Đúng build hoặc artifact cần kiểm tra.
- Các dịch vụ và hạ tầng cần thiết đang hoạt động.
- Cấu hình và feature flag phù hợp với mục tiêu test.
- Dữ liệu và trạng thái ban đầu có thể thiết lập.
- Tài khoản và quyền truy cập hoạt động.
- Kết nối với dịch vụ phụ thuộc được kiểm soát.
- Có log, metric, trace hoặc cơ chế thu bằng chứng.
- Môi trường đủ ổn định và được cô lập theo yêu cầu.

Readiness luôn gắn với một phạm vi. Môi trường có thể sẵn sàng cho kiểm thử API đơn lẻ nhưng chưa sẵn sàng cho end-to-end vì dịch vụ thanh toán sandbox chưa hoạt động.

### 1.2. Đạt yêu cầu là kết luận dựa trên bằng chứng

**Sản phẩm đạt yêu cầu** nghĩa là có bằng chứng phù hợp cho thấy build được kiểm tra đáp ứng các yêu cầu và tiêu chí đã xác định trong phạm vi, cấu hình, dữ liệu và điều kiện thực thi cụ thể.

Bằng chứng có thể đến từ:

- Kết quả test case và test suite.
- Kiểm tra hành vi, dữ liệu và trạng thái sau thao tác.
- Kiểm thử tích hợp và hệ thống.
- Kiểm thử phi chức năng theo ngưỡng đã xác định.
- Báo cáo lỗi, xác nhận sửa lỗi và hồi quy.
- Bao phủ yêu cầu, quy tắc và rủi ro.

Một lần triển khai thành công, một health check xanh hoặc một bộ smoke test đạt không đủ để kết luận toàn bộ sản phẩm đạt yêu cầu.

## 2. So sánh readiness và chất lượng sản phẩm

| Khía cạnh | Môi trường sẵn sàng | Sản phẩm đạt yêu cầu |
| --- | --- | --- |
| Câu hỏi | Có thể chạy kiểm thử đáng tin cậy không? | Hành vi sản phẩm có đáp ứng yêu cầu không? |
| Đối tượng | Hạ tầng, cấu hình, dịch vụ phụ thuộc, dữ liệu, quyền và công cụ | Build, chức năng, quy tắc, trạng thái và thuộc tính chất lượng |
| Bằng chứng | Health check, cấu hình, kết nối, fixture, quyền, log/trace | Test result, expected/actual, assertion, trạng thái và báo cáo |
| Ví dụ đạt | Database truy cập được, schema đúng, tài khoản test hoạt động | Phí giao hàng tính đúng tại ngưỡng |
| Ví dụ không đạt | Thiếu secret test, service phụ thuộc không khởi động | Đơn bị tính sai phí dù môi trường bình thường |
| Trạng thái khi thiếu bằng chứng | Chưa sẵn sàng hoặc BLOCKED theo phạm vi | Chưa thể kết luận đạt |

Không dùng một nhãn chung như “staging xanh” để đại diện cho cả hai. Báo cáo cần nói rõ môi trường đã đạt tiêu chí nào và sản phẩm đã có bằng chứng cho yêu cầu nào.

## 3. Xác định phạm vi và tiêu chí readiness

Trước khi kiểm tra môi trường, hãy xác định mục tiêu của lượt chạy. Điều kiện cần cho unit test có thể rất khác với điều kiện cho system test hoặc kiểm thử hiệu năng.

### 3.1. Xác định loại kiểm thử và phạm vi

Ví dụ:

- **Unit/component test:** cần runtime, dependency giả lập và fixture nhỏ.
- **API test:** cần đúng endpoint, xác thực, schema và dữ liệu.
- **Integration test:** cần các service liên quan, kết nối và hợp đồng tương thích.
- **System/end-to-end:** cần ứng dụng, dịch vụ phụ thuộc, tài khoản, dữ liệu và luồng người dùng.
- **Performance test:** cần cấu hình tài nguyên, tải, dữ liệu và phép đo đủ đại diện.
- **Security test:** cần quyền được phê duyệt, phạm vi thử nghiệm và môi trường phù hợp.

Không yêu cầu tất cả dịch vụ hoạt động nếu phạm vi test không sử dụng chúng. Nhưng phải ghi rõ dịch vụ nào được giả lập, dịch vụ nào đang chạy thật và kết luận bị giới hạn ra sao.

### 3.2. Entry criteria

**Entry criteria** là các điều kiện phải thỏa trước khi bắt đầu một hoạt động kiểm thử. Ví dụ:

- Build đã được triển khai và định danh rõ.
- Migration đã chạy đúng phiên bản.
- Cấu hình cần thiết đã được xác nhận.
- Dịch vụ phụ thuộc quan trọng có thể truy cập.
- Fixture hoặc dữ liệu test đã sẵn sàng.
- Tài khoản và quyền đã được cấp.
- Có thể quan sát log hoặc trạng thái cần thiết.
- Không có sự cố môi trường đã biết làm mất ý nghĩa kết quả.

Entry criteria cần có cách xác minh. “Môi trường ổn định” quá chung; nên định nghĩa health check nào phải đạt, trong khoảng thời gian nào và dịch vụ nào là bắt buộc.

### 3.3. Readiness theo phạm vi

Có thể dùng bảng trạng thái:

| Phạm vi | Readiness | Điều kiện còn thiếu |
| --- | --- | --- |
| Unit test tính phí | Sẵn sàng | Không có |
| API tạo đơn | Sẵn sàng có điều kiện | Sandbox giao hàng đang dùng response giả lập |
| End-to-end đặt hàng | Chưa sẵn sàng | Sandbox thanh toán không phản hồi |
| Performance test | Chưa sẵn sàng | Dữ liệu và cấu hình tải chưa đại diện |

Một môi trường có thể sẵn sàng một phần. Không nên ghi toàn môi trường “READY” nếu một phạm vi quan trọng vẫn bị chặn.

## 4. Các thành phần cần kiểm tra trước khi chạy

### 4.1. Build và artifact

Xác minh:

- Đúng commit, build number, image digest hoặc package version.
- Artifact đã triển khai thành công.
- Các instance đang chạy cùng phiên bản dự kiến.
- Không có instance cũ nhận request ngoài ý muốn.
- Phiên bản test code tương thích với build.

Tên nhánh hoặc nhãn môi trường chưa đủ để nhận diện artifact. Khi có thể, lưu định danh bất biến như commit SHA hoặc container digest.

### 4.2. Cấu hình và feature flag

Kiểm tra các cấu hình ảnh hưởng đến kết quả:

- Endpoint và connection string.
- Locale, timezone và đơn vị tiền tệ.
- Feature flag.
- Timeout, retry và rate limit.
- Cấu hình xác thực và quyền.
- Giới hạn tài nguyên.
- Cấu hình cache, queue và scheduler.

Không chia sẻ secret trong báo cáo hoặc log. Chỉ xác minh secret đã được nạp và hoạt động qua cơ chế an toàn.

### 4.3. Cơ sở dữ liệu và schema

Xác minh:

- Database có thể truy cập.
- Đúng database/schema dành cho test.
- Migration đã chạy đúng phiên bản.
- Constraint, index và default cần thiết đã tồn tại.
- User test có đúng quyền đọc/ghi.
- Dữ liệu seed được nạp đúng và có thể đọc lại.
- Không có dữ liệu từ một run khác làm thay đổi điều kiện.

Health check kết nối thành công chưa chứng minh schema đúng. Cần kiểm tra phiên bản migration hoặc một truy vấn xác minh có mục tiêu.

### 4.4. Dịch vụ phụ thuộc và tích hợp

Liệt kê các phụ thuộc cần thiết:

- Identity/authentication.
- Payment hoặc billing sandbox.
- Email/SMS hoặc notification test sink.
- Search, cache và message broker.
- Dịch vụ đối tác hoặc API ngoài.
- Object storage hoặc file service.

Với mỗi phụ thuộc, ghi rõ đang dùng thật, sandbox, stub hay mock. Kiểm tra hợp đồng, phiên bản và khả năng quan sát response. Nếu một phụ thuộc bị giả lập, kết luận chỉ bao phủ hành vi tương ứng với mô hình giả lập.

### 4.5. Tài khoản, quyền và chứng thư

Xác minh tài khoản thử nghiệm:

- Đăng nhập được.
- Có đúng vai trò và phạm vi dữ liệu.
- Không bị khóa hoặc hết hạn.
- Có đủ quyền cho mục tiêu test.
- Không có quyền vượt quá mức cần thiết.

Với chứng thư, token hoặc khóa test, kiểm tra chúng còn hiệu lực và đúng môi trường. Không ghi giá trị bí mật vào fixture.

### 4.6. Khả năng quan sát

Trước khi chạy, bảo đảm có thể thu thập bằng chứng cần thiết:

- Log có correlation/request ID.
- Metric quan trọng có thể truy cập.
- Trace liên kết được qua các service.
- Test runner lưu actual result.
- Có cách đọc trạng thái dữ liệu sau thao tác.
- Đồng hồ hệ thống và timestamp đủ tin cậy.

Nếu test thất bại nhưng không có log hoặc trace để xác định request đã đi đến đâu, việc điều tra có thể bị kéo dài. Observability là một phần của readiness.

## 5. Smoke test môi trường và smoke test sản phẩm

Từ “smoke test” đôi khi được dùng cho nhiều mục tiêu. Cần ghi rõ smoke đang kiểm tra môi trường hay kiểm tra chức năng cơ bản của sản phẩm.

### 5.1. Environment preflight

Preflight môi trường kiểm tra những điều kiện tối thiểu để test có thể bắt đầu:

- Endpoint phản hồi.
- Database và queue truy cập được.
- Phiên bản và schema đúng.
- Fixture có thể tạo và đọc lại.
- Tài khoản test đăng nhập được.
- Log và trace hoạt động.

Mục tiêu là phát hiện môi trường chưa sẵn sàng trước khi chạy bộ test chính.

### 5.2. Product smoke test

Product smoke test kiểm tra một số luồng hoặc chức năng cốt lõi của build:

- Người dùng đăng nhập.
- API tạo một đối tượng đơn giản.
- Dữ liệu được lưu và đọc lại.
- Một luồng nghiệp vụ chính hoàn tất.

Product smoke test đã bắt đầu thu thập bằng chứng về hành vi sản phẩm. Nếu nó thất bại, cần phân loại nguyên nhân: defect, môi trường, dữ liệu, cấu hình hoặc testware.

### 5.3. Không đánh đồng hai kết quả

Environment preflight PASS chỉ cho phép tiến hành product smoke. Product smoke PASS chỉ cho thấy các luồng đã chọn hoạt động trong điều kiện đã chạy. Không kết luận toàn bộ yêu cầu đạt chỉ từ hai bước này.

## 6. Mức tương đồng giữa môi trường test và môi trường đích

Môi trường test không nhất thiết phải giống production ở mọi chi tiết. Tuy nhiên, các khác biệt có thể ảnh hưởng đến kết quả cần được nhận diện và đánh giá.

### 6.1. Environment parity

Các khía cạnh nên so sánh:

- Hệ điều hành, runtime và phiên bản thư viện.
- Cấu hình mạng, DNS, TLS và proxy.
- Database engine, phiên bản và schema.
- Số instance, tài nguyên CPU/RAM và giới hạn.
- Cache, queue và scheduler.
- Feature flag và cấu hình nghiệp vụ.
- Dữ liệu, kích thước và phân bố dữ liệu.
- Dịch vụ ngoài và mức độ giả lập.

Không cần sao chép production một cách máy móc. Hãy xác định những đặc tính ảnh hưởng đến mục tiêu test và giữ chúng đủ tương đồng.

### 6.2. Ghi nhận khác biệt

Ví dụ:

| Thành phần | Môi trường test | Môi trường đích | Ảnh hưởng có thể có |
| --- | --- | --- | --- |
| Payment | Sandbox | Nhà cung cấp thật | Không xác minh được hành vi thanh toán thật |
| Dữ liệu | 10.000 đơn tổng hợp | Hàng triệu đơn | Chưa đủ bằng chứng về hiệu năng dữ liệu lớn |
| Instance | 1 instance | Nhiều instance | Chưa bao phủ một số lỗi phân tán |
| Email | Sink giả lập | Nhà cung cấp email | Chỉ xác minh nội dung và yêu cầu gửi |
| Feature flag | Bật cờ thử nghiệm | Có thể tắt khi phát hành | Cần test cả cấu hình phát hành |

Khác biệt không tự động làm test vô giá trị. Nhưng báo cáo phải nêu giới hạn và không mở rộng kết luận vượt quá điều kiện đã kiểm tra.

### 6.3. Configuration drift

**Configuration drift** là tình trạng cấu hình môi trường lệch khỏi cấu hình đã định hoặc lệch giữa các môi trường. Drift có thể khiến cùng build cho kết quả khác nhau.

Để kiểm soát:

- Quản lý cấu hình bằng mã hoặc nguồn có version.
- So sánh cấu hình quan trọng trước khi chạy.
- Ghi feature flag và biến môi trường liên quan.
- Tránh chỉnh tay không ghi nhận.
- Theo dõi thay đổi trong suốt test run.

## 7. Cô lập môi trường và dữ liệu

Cô lập giúp một lần chạy không làm thay đổi điều kiện của lần chạy khác hoặc gây tác động ngoài phạm vi.

### 7.1. Cô lập theo namespace hoặc tenant

Có thể cấp namespace, tenant, database schema hoặc ID prefix riêng cho từng run. Điều này giúp:

- Tránh dữ liệu trùng hoặc ghi đè.
- Dễ truy vết tài nguyên do test tạo.
- Cho phép chạy song song.
- Dọn dẹp đúng phạm vi.

Nếu hệ thống không hỗ trợ namespace, cần có cơ chế khóa hoặc lịch chạy tuần tự cho tài nguyên dùng chung.

### 7.2. Cô lập tài khoản và dữ liệu

Không để hai test cùng thay đổi một tài khoản, giỏ hàng, mã giảm giá có quota hoặc bản ghi giao dịch nếu kết quả phụ thuộc trạng thái. Mỗi test nên có fixture riêng hoặc reset rõ ràng.

Kiểm tra cả side effect:

- Email/SMS không gửi đến người thật.
- Thanh toán dùng sandbox.
- Job nền không xử lý nhầm dữ liệu khác.
- Queue test không chứa message tồn dư.
- Webhook không gọi endpoint production.

### 7.3. Cô lập mạng và dịch vụ ngoài

Dùng endpoint test và allowlist phù hợp. Stub/mock có thể giúp tái lập response, nhưng cần ghi rõ giới hạn vì nó không chứng minh dịch vụ thật hoạt động đúng.

Với test tích hợp, cần có hợp đồng hoặc sandbox được kiểm soát. Không để test vô tình gọi dịch vụ production do cấu hình endpoint sai.

### 7.4. Dọn dẹp sau chạy

Quy định rõ:

- Tài nguyên nào cần xóa.
- Dữ liệu nào phải giữ làm bằng chứng.
- Khi nào reset database hoặc namespace.
- Cách thu hồi token và chứng thư tạm.
- Cách xác minh cleanup hoàn tất.

Không xóa log hoặc snapshot cần thiết trước khi lưu artifact. Ngược lại, không giữ dữ liệu nhạy cảm lâu hơn mục đích kiểm thử.

## 8. Quản lý dữ liệu và trạng thái môi trường

Một môi trường có thể hoạt động nhưng dữ liệu không đúng điều kiện. Vì vậy, readiness cần bao gồm khả năng tạo và xác minh dữ liệu test.

### 8.1. Seed và fixture

Fixture cần:

- Có version.
- Có thể chạy lại hoặc reset an toàn.
- Thiết lập trạng thái rõ ràng.
- Không phụ thuộc test khác.
- Ghi lại ID dữ liệu tạo ra.
- Có cách dọn dẹp.

Sau khi seed, đọc lại các bản ghi quan trọng để xác minh trạng thái thực tế. Script exit code 0 không đủ chứng minh fixture đúng.

### 8.2. Dữ liệu đại diện

Với kiểm thử hiệu năng hoặc báo cáo, dữ liệu cần có phân bố và quy mô phù hợp. Một bảng chỉ có vài bản ghi không thể cung cấp bằng chứng về truy vấn trên dữ liệu lớn. Với test chức năng, dữ liệu tối thiểu và rõ ràng thường dễ tái lập hơn.

### 8.3. Thời gian và trạng thái

Nếu yêu cầu phụ thuộc ngày hết hạn, quota hoặc thời điểm, kiểm soát clock và timezone. Không để test phụ thuộc vào thời gian thực hiện ngẫu nhiên. Ghi thời điểm tham chiếu trong test run.

## 9. Phân biệt lỗi môi trường, testware và sản phẩm

Một ca FAIL không tự động có nghĩa sản phẩm có defect. Cần phân tích bằng chứng để xác định nguồn sai lệch.

| Nhóm nguyên nhân | Dấu hiệu | Ví dụ |
| --- | --- | --- |
| Môi trường | Dịch vụ hoặc cấu hình không đáp ứng điều kiện chạy | Database connection refused |
| Dữ liệu/setup | Tiền điều kiện không đúng | Tài khoản không có số dư như fixture khai báo |
| Testware | Script hoặc assertion sai | Test gửi sai endpoint hoặc tính expected result sai |
| Sản phẩm | Hành vi thực tế sai so với yêu cầu trong điều kiện hợp lệ | API ghi nợ hai lần |
| Phụ thuộc ngoài | Sandbox hoặc đối tác trả lỗi ngoài kiểm soát | Payment sandbox timeout |
| Không xác định | Chưa đủ bằng chứng phân loại | Log thiếu correlation ID, trạng thái không rõ |

### 9.1. Trạng thái kết quả

- **PASS:** điều kiện chạy hợp lệ và actual result đáp ứng expected result.
- **FAIL:** điều kiện chạy hợp lệ, có sai lệch của sản phẩm so với oracle.
- **BLOCKED:** không thể đánh giá vì readiness, dữ liệu hoặc phụ thuộc không đáp ứng.
- **NOT RUN:** chưa thực hiện.

Nếu môi trường hỏng giữa test run, các ca chưa chạy cần được đánh dấu BLOCKED hoặc NOT RUN theo tình trạng thực tế. Không ghi PASS mặc định hoặc gộp chúng vào tổng số ca đạt.

### 9.2. Phân loại có thể thay đổi sau điều tra

Ban đầu một test có thể bị đánh dấu BLOCKED do nghi ngờ database. Sau khi xác minh database hoạt động, nhóm phát hiện query của sản phẩm làm connection pool cạn. Khi đó cần cập nhật phân loại thành failure sản phẩm hoặc defect liên quan. Ghi lại bằng chứng và lý do thay đổi trạng thái.

## 10. Ví dụ xuyên suốt: kiểm thử đặt hàng trên staging

Nhóm cần kiểm tra luồng đặt hàng có mã giảm giá và thanh toán sandbox.

### 10.1. Mục tiêu kiểm thử

- Khách hàng đăng nhập.
- Giỏ hàng có sản phẩm còn hàng.
- Mã giảm giá hợp lệ được áp dụng.
- Tổng tiền và phí giao hàng được tính đúng.
- Đơn được tạo một lần.
- Thanh toán sandbox trả kết quả được xác minh.

### 10.2. Checklist readiness

| Hạng mục | Kiểm tra | Kết quả minh họa |
| --- | --- | --- |
| Build | Đúng commit và image digest | PASS |
| Database | Kết nối và schema migration đúng | PASS |
| Catalog | Sản phẩm test tồn tại và còn hàng | PASS |
| Identity | Tài khoản test đăng nhập được | PASS |
| Coupon | Mã test còn hạn và còn lượt | PASS |
| Payment | Sandbox trả health/status theo hợp đồng | FAIL |
| Observability | Log có request ID và trace | PASS |
| Isolation | Namespace riêng cho run | PASS |

Vì payment sandbox không đáp ứng, môi trường chưa sẵn sàng cho end-to-end đặt hàng có thanh toán. Nhóm có thể tiếp tục kiểm tra các phần độc lập như tính giỏ hàng hoặc API tạo đơn nếu phạm vi đó không cần payment, nhưng phải tách kết quả và không kết luận luồng thanh toán đạt.

### 10.3. Kết quả sau khi khôi phục phụ thuộc

Sau khi sandbox được khôi phục, nhóm chạy environment preflight lại, xác minh kết nối và response. Tiếp theo mới chạy product smoke và test chức năng. Nếu thanh toán bị từ chối theo dữ liệu test nhưng hệ thống vẫn đánh dấu đơn đã thanh toán, đó là failure sản phẩm; môi trường đã sẵn sàng không làm failure biến mất.

### 10.4. Kết luận đúng phạm vi

Một báo cáo tốt có thể ghi:

- Readiness cho kiểm thử giỏ hàng: PASS.
- Readiness cho end-to-end thanh toán: BLOCKED trước khi sandbox phục hồi.
- Sau khi phục hồi: readiness PASS.
- Test tính giỏ hàng: PASS trong build và dữ liệu đã ghi.
- Test thanh toán: FAIL do trạng thái đơn không khớp response sandbox.
- Các test chưa chạy: ghi rõ NOT RUN hoặc BLOCKED.

Không ghi chung “staging PASS” hoặc “sản phẩm FAIL” nếu báo cáo không nói rõ phạm vi.

## 11. Tiêu chí dừng, tiếp tục và kết thúc

### 11.1. Khi nào dừng vì môi trường?

Dừng hoặc hoãn phần test bị ảnh hưởng khi:

- Build không xác định hoặc triển khai không đồng nhất.
- Schema không tương thích.
- Dịch vụ bắt buộc không truy cập được.
- Dữ liệu tiền điều kiện không thể thiết lập.
- Quyền truy cập không đúng hoặc không an toàn.
- Side effect có thể tác động hệ thống ngoài phạm vi.
- Không thể thu thập bằng chứng cần thiết.

Không nhất thiết dừng mọi kiểm thử nếu một thành phần không liên quan bị lỗi. Có thể tiếp tục phạm vi độc lập và ghi rõ giới hạn.

### 11.2. Khi nào tiếp tục?

Tiếp tục khi các điều kiện bắt buộc cho phạm vi cụ thể đã đạt, dữ liệu và cấu hình có thể tái lập, các phụ thuộc cần thiết đã sẵn sàng và bằng chứng có thể thu thập.

### 11.3. Exit criteria của sản phẩm

**Exit criteria** quy định điều kiện để kết thúc một hoạt động kiểm thử hoặc đề xuất chấp nhận. Ví dụ:

- Các test ưu tiên cao đã chạy.
- Không còn defect nghiêm trọng chưa xử lý hoặc có quyết định chấp nhận rủi ro.
- Bao phủ yêu cầu/rủi ro đạt mục tiêu đã thống nhất.
- Test bị BLOCKED hoặc NOT RUN được liệt kê.
- Kết quả hồi quy và xác nhận sửa lỗi có bằng chứng.
- Rủi ro còn lại được người có thẩm quyền xem xét.

Exit criteria của sản phẩm khác với readiness checklist. Môi trường sẵn sàng là điều kiện để bắt đầu hoặc tiếp tục; exit criteria dựa trên kết quả kiểm thử và mức rủi ro chấp nhận được.

## 12. Báo cáo readiness và bằng chứng chất lượng

Nên tách báo cáo thành hai phần.

### 12.1. Báo cáo môi trường

Ghi:

- Tên và mục tiêu môi trường.
- Build, schema và cấu hình.
- Thành phần và phụ thuộc bắt buộc.
- Kết quả health check/preflight.
- Fixture, tài khoản và quyền.
- Khác biệt với môi trường đích.
- Sự cố, thời điểm và phạm vi bị ảnh hưởng.
- Trạng thái READY, PARTIALLY READY hoặc NOT READY theo phạm vi.

### 12.2. Báo cáo sản phẩm

Ghi:

- Build và phạm vi yêu cầu.
- Test suite và test case đã chạy.
- PASS, FAIL, BLOCKED và NOT RUN.
- Defect và bằng chứng.
- Bao phủ yêu cầu, quy tắc và rủi ro.
- Giới hạn do môi trường hoặc dữ liệu.
- Exit criteria và rủi ro còn lại.

### 12.3. Mẫu báo cáo ngắn

~~~text
Môi trường: staging-order
Phạm vi: kiểm thử API tạo đơn và thanh toán sandbox
Build: <commit-or-digest>

READINESS
- Build/schema: PASS
- Database: PASS
- Identity: PASS
- Payment sandbox: PASS
- Test data/namespace: PASS
- Logs/traces: PASS
- Readiness kết luận: READY cho phạm vi đã nêu

PRODUCT EVIDENCE
- ORDER-001: PASS
- ORDER-002: FAIL
- PAYMENT-003: BLOCKED
- Regression coverage: <scope-and-gaps>

Kết luận:
- Defect: <ticket-reference>
- Ca chưa chạy: <reason>
- Rủi ro còn lại: <description>
- Người quyết định: <owner>
~~~

## 13. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Xem health check xanh là sản phẩm đạt | Chỉ chứng minh một số thành phần phản hồi | Chạy test theo yêu cầu và oracle |
| Gọi mọi lỗi test là defect sản phẩm | Tạo ticket sai và che khuất vấn đề môi trường | Phân loại môi trường, dữ liệu, testware, phụ thuộc và sản phẩm |
| Gọi môi trường READY chung chung | Che giấu phạm vi bị chặn | Ghi readiness theo loại test và phụ thuộc |
| Không xác minh build | Kết quả không gắn với artifact rõ ràng | Lưu commit, build hoặc digest |
| Bỏ qua drift cấu hình | Cùng build có kết quả khác giữa môi trường | So sánh cấu hình quan trọng và version |
| Dùng chung dữ liệu mutable | Test ảnh hưởng lẫn nhau | Namespace, fixture riêng và cleanup |
| Mock nhưng báo đã kiểm tra tích hợp thật | Phóng đại bằng chứng | Ghi rõ stub/mock/sandbox và giới hạn |
| Không có observability | Khó phân biệt lỗi hệ thống và lỗi sản phẩm | Chuẩn bị log, trace, ID và cách đọc trạng thái |
| Tiếp tục test khi phụ thuộc bắt buộc hỏng | Kết quả không có ý nghĩa hoặc gây side effect | Đánh dấu BLOCKED và giới hạn phạm vi |
| Gộp BLOCKED vào PASS | Bao phủ bị thổi phồng | Báo trạng thái từng ca riêng |
| Không đánh giá parity | Bỏ sót khác biệt chỉ xuất hiện ở môi trường đích | Ghi khác biệt và rủi ro còn lại |

## 14. Checklist trước khi bắt đầu kiểm thử

1. **Phạm vi:** Đã xác định loại test và các phụ thuộc bắt buộc chưa?
2. **Build:** Có đúng artifact và định danh build không?
3. **Schema:** Migration và cấu trúc dữ liệu có đúng phiên bản không?
4. **Cấu hình:** Endpoint, feature flag, locale, timezone và giới hạn có đúng không?
5. **Dịch vụ:** Các service bắt buộc có hoạt động và đúng sandbox không?
6. **Dữ liệu:** Fixture đã được tạo, đọc lại và xác minh trạng thái chưa?
7. **Quyền:** Tài khoản có đúng vai trò và phạm vi không?
8. **Cô lập:** Test có thể chạy mà không ảnh hưởng dữ liệu hoặc dịch vụ ngoài không?
9. **Observability:** Có log, trace, metric và request ID cần thiết không?
10. **Parity:** Khác biệt với môi trường đích đã được ghi nhận chưa?
11. **An toàn:** Secret, dữ liệu cá nhân và side effect có được kiểm soát không?
12. **Readiness:** Kết luận READY/PARTIALLY READY/NOT READY có gắn với phạm vi cụ thể không?

## 15. Bài tập tự kiểm tra

Nhóm kiểm thử chuẩn bị staging cho ứng dụng bán hàng. Build đã triển khai đúng. Database truy cập được nhưng migration mới chưa chạy. Tài khoản test đăng nhập được. Payment sandbox phản hồi chậm. Log ứng dụng hoạt động nhưng trace xuyên service chưa được cấu hình. Bộ fixture tạo giỏ hàng thành công, nhưng dữ liệu sản phẩm dùng chung với một nhóm test khác.

Hãy:

1. Phân loại readiness theo từng phạm vi: API tính giỏ hàng, API tạo đơn và end-to-end thanh toán.
2. Xác định điều kiện nào phải xử lý trước khi chạy.
3. Phân biệt test nào có thể tiếp tục và test nào cần BLOCKED.
4. Nêu bằng chứng cần thu thập để kết luận sản phẩm đạt yêu cầu.

<details>
<summary>Gợi ý đáp án</summary>

- **API tính giỏ hàng:** có thể chưa sẵn sàng nếu migration ảnh hưởng schema hoặc fixture dùng chung làm thay đổi dữ liệu. Cần xác minh schema, cô lập sản phẩm/giỏ hàng và đọc lại trạng thái seed trước khi chạy.
- **API tạo đơn:** chưa nên chạy nếu migration mới là bắt buộc cho luồng tạo đơn. Sau khi migration đúng phiên bản và dữ liệu được xác minh, có thể chạy API test nếu không phụ thuộc payment.
- **End-to-end thanh toán:** chưa sẵn sàng nếu payment sandbox không ổn định và trace xuyên service là điều kiện cần để điều tra kết quả. Cần khôi phục hoặc kiểm soát sandbox, cấu hình trace và cô lập fixture.
- **BLOCKED:** dùng cho ca không thể đánh giá vì migration, phụ thuộc hoặc dữ liệu chưa sẵn sàng. Không đánh dấu FAIL sản phẩm chỉ vì sandbox timeout.
- **Bằng chứng sản phẩm:** test case gắn với yêu cầu, expected result độc lập, actual result, dữ liệu và trạng thái sau thao tác, build, log/trace và phạm vi bao phủ. Preflight PASS không thay thế các bằng chứng này.

</details>

## Ghi nhớ

Môi trường sẵn sàng và sản phẩm đạt yêu cầu là hai kết luận khác nhau. Readiness cho biết một phạm vi kiểm thử có đủ build, cấu hình, dịch vụ, dữ liệu, quyền, cô lập và khả năng quan sát để chạy đáng tin hay không. Chất lượng sản phẩm phải được đánh giá bằng kết quả kiểm thử so với yêu cầu và oracle, cùng bao phủ và rủi ro còn lại. Hãy xác định readiness theo phạm vi, phân biệt preflight với product smoke, phân loại BLOCKED và FAIL đúng nguyên nhân, ghi nhận khác biệt môi trường và chỉ kết luận trong giới hạn bằng chứng đã thu thập.
