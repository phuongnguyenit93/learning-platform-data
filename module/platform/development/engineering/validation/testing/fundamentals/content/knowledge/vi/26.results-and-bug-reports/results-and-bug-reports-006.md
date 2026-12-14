# Tiêu đề báo lỗi mô tả hành vi quan sát được

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vai trò của tiêu đề defect trong việc tìm kiếm, phân loại, ưu tiên và điều phối xử lý lỗi.
2. Viết tiêu đề ngắn gọn nhưng đủ ngữ cảnh để người đọc nhận ra hành vi sai.
3. Phân biệt điều quan sát được với giả thuyết về nguyên nhân gốc và đề xuất giải pháp.
4. Nêu điều kiện, đối tượng hoặc hành động quan trọng trong tiêu đề mà không biến tiêu đề thành toàn bộ bước tái hiện.
5. Chọn mức chi tiết phù hợp theo loại lỗi, nền tảng, vai trò, dữ liệu và phạm vi ảnh hưởng.
6. Nhận diện tiêu đề mơ hồ, quá dài, mang tính phán xét, trùng lặp hoặc chứa thông tin nhạy cảm.
7. Cải thiện tiêu đề defect bằng cách chuyển từ mô tả chung chung sang mô tả cụ thể, có thể tìm kiếm và kiểm chứng.

## 1. Vì sao tiêu đề defect quan trọng?

Tiêu đề là phần đầu tiên mà người đọc nhìn thấy trong danh sách defect, kết quả tìm kiếm, thông báo hoặc bảng theo dõi công việc. Người nhận thường dùng tiêu đề để quyết định có cần mở báo cáo, vấn đề thuộc khu vực nào, có trùng với lỗi đã biết hay cần chuyển cho nhóm nào.

Một tiêu đề tốt giúp người đọc nhanh chóng hiểu:

- Hành vi nào đang xảy ra?
- Đối tượng hoặc chức năng nào bị ảnh hưởng?
- Điều kiện quan trọng nào làm lỗi xuất hiện?
- Kết quả quan sát được khác với kỳ vọng ở điểm nào?

Ví dụ:

- Mơ hồ: “Đặt hàng bị lỗi”.
- Rõ hơn: “Đặt đơn với tồn kho đủ trả lỗi OUT_OF_STOCK”.

Tiêu đề thứ hai nêu hành động, điều kiện và kết quả quan sát. Người đọc có thể đoán được khu vực cần xem xét mà chưa phải mở toàn bộ nội dung.

Tiêu đề không cần kể mọi bước tái hiện, giải thích toàn bộ nguyên nhân hay đề xuất cách sửa. Những thông tin đó thuộc các trường chi tiết trong defect report. Tiêu đề cần làm tốt một nhiệm vụ: nhận diện ngắn gọn hành vi sai được quan sát.

## 2. Tiêu đề mô tả quan sát, không suy đoán nguyên nhân

Khi phát hiện defect, người kiểm thử thường có một giả thuyết về nguyên nhân. Nhưng điều quan sát được và nguyên nhân gốc là hai loại thông tin khác nhau.

Ví dụ, test gửi request tạo đơn và nhận HTTP 500. Người kiểm thử có thể nghi ngờ database timeout, nhưng nếu chưa có log hoặc trace chứng minh, tiêu đề không nên khẳng định database gây ra lỗi.

| Loại thông tin | Ví dụ | Nên đặt ở đâu? |
| --- | --- | --- |
| Hành vi quan sát | API tạo đơn trả HTTP 500 khi tồn kho đủ | Tiêu đề và Actual Result |
| Kỳ vọng | API phải tạo đơn và trả HTTP 201 | Expected Result |
| Điều kiện tái hiện | Sản phẩm ACTIVE, tồn kho 5, số lượng đặt 2 | Preconditions và Steps |
| Giả thuyết | Có thể lỗi xảy ra khi truy vấn Inventory Service | Ghi trong phần điều tra, kèm mức độ chắc chắn |
| Nguyên nhân đã xác nhận | Truy vấn tồn kho dùng sai tên trường sau migration | Root Cause sau khi có bằng chứng |
| Giải pháp | Sửa mapping trường và thêm migration test | Fix plan hoặc implementation notes |

### 2.1. Không biến giả thuyết thành sự thật

Tiêu đề như “Database bị lỗi khi tạo đơn” có thể sai nếu nguyên nhân thực tế là gateway định tuyến nhầm. Nếu tiêu đề chỉ mô tả “API tạo đơn trả HTTP 500 khi tồn kho đủ”, nó vẫn đúng kể cả khi nguyên nhân sau đó được xác định ở database, gateway hoặc logic ứng dụng.

Một nguyên tắc hữu ích:

**Tiêu đề nói điều đã thấy; phần điều tra nói điều đang nghi ngờ; kết luận nguyên nhân chỉ ghi khi đã có bằng chứng.**

### 2.2. Tránh gán lỗi cho một cá nhân hoặc nhóm

Không dùng tiêu đề như:

- “Developer làm sai API”.
- “QA cấu hình nhầm”.
- “Nhóm backend phá luồng thanh toán”.

Những câu này mang tính quy kết và không giúp tái hiện vấn đề. Hãy mô tả hành vi, điều kiện và kết quả.

## 3. Cấu trúc một tiêu đề defect dễ hiểu

Không có một mẫu duy nhất phù hợp cho mọi tổ chức. Một cấu trúc thường hữu ích là:

**[Đối tượng hoặc điều kiện] + [hành động] + [kết quả quan sát được]**

Ví dụ:

- “Tài khoản VIEWER truy cập được báo cáo quản trị”.
- “Đơn đã thanh toán vẫn chuyển sang trạng thái CANCELLED”.
- “Tìm kiếm từ khóa có dấu trả về danh sách rỗng”.
- “Phiên đăng nhập vẫn hợp lệ sau thời điểm hết hạn”.

Có thể dùng dạng:

**Khi [điều kiện], [đối tượng] [hành vi thực tế] thay vì [kỳ vọng quan trọng].**

Ví dụ:

“Khi tồn kho bằng 0, API đặt hàng vẫn tạo đơn thay vì từ chối yêu cầu”.

Tiêu đề này hữu ích vì mô tả được điều kiện, hành vi sai và đối chiếu quan trọng. Tuy nhiên, nếu tiêu đề trở nên dài, hãy rút gọn phần kỳ vọng và để chi tiết ở Expected Result.

### 3.1. Những thành phần có thể đưa vào

| Thành phần | Khi nào cần | Ví dụ |
| --- | --- | --- |
| Đối tượng | Khi có nhiều vai trò hoặc loại tài nguyên | Tài khoản VIEWER, đơn đã thanh toán |
| Điều kiện | Khi lỗi chỉ xuất hiện trong một trạng thái cụ thể | Khi tồn kho bằng 0 |
| Hành động | Để người đọc nhận ra thao tác | Đăng nhập, đặt hàng, tải báo cáo |
| Kết quả quan sát | Thành phần quan trọng nhất | Trả HTTP 500, tạo đơn trùng, vẫn cho truy cập |
| Nền tảng hoặc bối cảnh | Khi lỗi chỉ xảy ra trên một môi trường/thiết bị | Trên trình duyệt Safari ở chế độ riêng tư |
| Phạm vi dữ liệu | Khi phân biệt được loại dữ liệu ảnh hưởng | Với địa chỉ có ký tự tiếng Việt |

Không cần đưa tất cả thành phần vào mọi tiêu đề. Chỉ giữ chi tiết giúp phân biệt lỗi này với các lỗi tương tự.

## 4. Từ tiêu đề chung chung tới tiêu đề có giá trị

### 4.1. Ví dụ: lỗi chức năng

| Tiêu đề yếu | Vấn đề | Tiêu đề tốt hơn |
| --- | --- | --- |
| “Đặt hàng lỗi” | Không rõ điều kiện và kết quả | “Đặt đơn khi tồn kho đủ trả lỗi OUT_OF_STOCK” |
| “Không hủy được” | Không rõ đối tượng và trạng thái | “Đơn PENDING_PAYMENT không chuyển sang CANCELLED khi khách xác nhận hủy” |
| “Tổng tiền sai” | Không có ngữ cảnh | “Đơn có hai sản phẩm tính tổng tiền cao hơn 20.000 đồng” |
| “Search không chạy” | Không mô tả kết quả | “Tìm kiếm SKU-100 trả về danh sách rỗng dù sản phẩm đang ACTIVE” |

### 4.2. Ví dụ: phân quyền và bảo mật

| Tiêu đề yếu | Tiêu đề tốt hơn |
| --- | --- |
| “Lỗi quyền user” | “Tài khoản VIEWER truy cập được API báo cáo quản trị” |
| “Security bug” | “Request không có quyền vẫn tải được tệp hóa đơn của khách khác” |
| “Admin page lỗi” | “Tài khoản EDITOR nhận HTTP 200 khi gọi endpoint chỉ dành cho ADMIN” |

Với lỗi bảo mật, tránh đưa token, mật khẩu, dữ liệu cá nhân hoặc thông tin bí mật vào tiêu đề. Chỉ nêu vai trò, tài nguyên và hành vi sai ở mức đủ nhận diện.

### 4.3. Ví dụ: giao diện và khả năng sử dụng

| Tiêu đề yếu | Tiêu đề tốt hơn |
| --- | --- |
| “Button lỗi” | “Nút Xác nhận bị vô hiệu hóa sau khi người dùng sửa địa chỉ giao hàng” |
| “UI lệch” | “Nhãn tổng tiền chồng lên nút thanh toán ở chiều rộng màn hình 320 px” |
| “Màn hình trắng” | “Trang chi tiết đơn hiển thị trắng sau khi mở liên kết từ email trên Safari” |

### 4.4. Ví dụ: hiệu năng và độ ổn định

| Tiêu đề yếu | Tiêu đề tốt hơn |
| --- | --- |
| “App chậm” | “API tra cứu đơn có p95 vượt 3 giây ở tải 200 request/giây” |
| “Memory leak” | “Bộ nhớ tiến trình tăng liên tục trong bài chạy tải 30 phút” |
| “Service down” | “Order Service không sẵn sàng sau khi Inventory Service phục hồi” |

Nếu chưa có đủ phép đo để kết luận “memory leak”, hãy mô tả hiện tượng bộ nhớ tăng liên tục. Từ “memory leak” là giả thuyết kỹ thuật cho tới khi được xác nhận.

### 4.5. Ví dụ: dữ liệu và tích hợp

| Tiêu đề yếu | Tiêu đề tốt hơn |
| --- | --- |
| “Import lỗi” | “Import CSV từ chối dòng có ký tự tiếng Việt trong cột địa chỉ” |
| “Webhook sai” | “Webhook OrderPaid được gửi hai lần cho cùng một orderId” |
| “Email không đúng” | “Email xác nhận đơn hiển thị sai tổng tiền khi có mã giảm giá” |

## 5. Chọn mức độ chi tiết phù hợp

Tiêu đề quá ngắn thường thiếu ngữ cảnh. Tiêu đề quá dài lại khó đọc trong danh sách và dễ lặp nội dung của phần mô tả.

### 5.1. Chi tiết nào đáng giữ?

Hãy giữ một chi tiết nếu nó giúp:

- Phân biệt lỗi với các lỗi cùng chức năng.
- Nhận diện điều kiện bắt buộc để tái hiện.
- Xác định đúng vai trò, nền tảng hoặc loại dữ liệu.
- Hiểu ngay tác động quan sát được.
- Tìm kiếm defect bằng từ khóa ổn định.

Ví dụ, nếu lỗi chỉ xảy ra khi dùng tài khoản VIEWER, vai trò này là chi tiết quan trọng. Nếu lỗi xảy ra trên mọi trình duyệt và không có khác biệt nền tảng, không cần liệt kê tất cả trình duyệt trong tiêu đề.

### 5.2. Khi nào cần nền tảng hoặc phiên bản?

Thêm nền tảng khi khác biệt đó là điều kiện quan trọng:

- “Trên iOS, nút Xác nhận không phản hồi sau khi mở bàn phím”.
- “Trên Safari, phiên đăng nhập không được giữ sau khi tải lại trang”.

Không nên thêm build number hoặc tên runner vào tiêu đề nếu chúng chỉ phục vụ truy vết. Các thông tin đó thuộc trường Environment và Build/Version. Ngoại lệ là khi một phiên bản cụ thể là điều kiện phân biệt quan trọng và nhóm thường tìm kiếm theo phiên bản.

### 5.3. Không nhồi mọi chi tiết vào tiêu đề

Tiêu đề không nên chứa:

- Toàn bộ các bước tái hiện.
- Payload JSON dài.
- Stack trace.
- Request ID, token hoặc dữ liệu cá nhân.
- Danh sách nhiều thiết bị không liên quan.
- Giả thuyết nguyên nhân chưa xác nhận.
- Cách sửa chi tiết.

Đặt các nội dung đó trong phần mô tả, bằng chứng hoặc ghi chú điều tra.

## 6. Phân biệt tiêu đề với Expected Result và Actual Result

Tiêu đề tóm tắt sai khác. Expected và Actual mô tả chi tiết bằng chứng.

Ví dụ:

**Title:** Tài khoản VIEWER truy cập được API báo cáo quản trị.

**Expected Result:**

- API trả HTTP 403 theo ma trận phân quyền.
- Response không chứa dữ liệu báo cáo.
- Không ghi nhận truy cập thành công.

**Actual Result:**

- API trả HTTP 200.
- Response body chứa danh sách báo cáo.
- Request được ghi nhận là thành công trong log truy cập.

**Steps to Reproduce:**

1. Tạo hoặc sử dụng tài khoản có vai trò VIEWER.
2. Đăng nhập và lấy access token thử nghiệm.
3. Gửi GET request tới endpoint báo cáo quản trị.
4. Ghi lại HTTP status, response body đã lọc dữ liệu nhạy cảm và trace ID.

Tiêu đề không cần lặp lại tất cả expected, actual và steps. Mỗi trường có nhiệm vụ riêng:

| Trường | Câu hỏi |
| --- | --- |
| Title | Hành vi sai nào cần nhận diện? |
| Preconditions | Trạng thái ban đầu là gì? |
| Steps | Làm thế nào để tái hiện? |
| Expected | Hệ thống phải làm gì? |
| Actual | Hệ thống đã làm gì? |
| Evidence | Có bằng chứng nào hỗ trợ kết luận? |

## 7. Viết tiêu đề cho lỗi có điều kiện hoặc chỉ xảy ra đôi khi

Một số defect chỉ xuất hiện khi có tổ hợp điều kiện, theo thời điểm hoặc với dữ liệu cụ thể.

### 7.1. Lỗi phụ thuộc dữ liệu

Ví dụ:

- “Import CSV thất bại khi trường địa chỉ chứa dấu phẩy trong dấu ngoặc kép”.
- “Tính phí giao hàng sai khi khoảng cách nằm đúng ngưỡng 10 km”.
- “Tìm kiếm không tìm thấy tên khách hàng có ký tự tiếng Việt”.

Nêu loại dữ liệu hoặc giá trị biên nếu nó giúp phân biệt tình huống.

### 7.2. Lỗi phụ thuộc trạng thái

Ví dụ:

- “Phiên đã thu hồi vẫn cho phép tải dữ liệu hồ sơ”.
- “Đơn đã hoàn tiền vẫn hiển thị trạng thái PAID”.
- “Tài khoản bị khóa vẫn tạo được access token mới”.

Trạng thái ban đầu thường là chi tiết quan trọng nhất.

### 7.3. Lỗi phụ thuộc thời gian

Ví dụ:

- “Phiên đăng nhập vẫn hợp lệ tại thời điểm hết hạn”.
- “Job đối soát không chạy sau lịch 00:00 UTC”.
- “Thông báo nhắc thanh toán được gửi sau thời hạn cấu hình”.

Nếu thời gian là điều kiện chính, nêu rõ ngưỡng hoặc thời điểm. Phần chi tiết cần ghi timezone, clock source và cách tái hiện.

### 7.4. Lỗi không ổn định hoặc khó tái hiện

Ví dụ:

- “Checkout thỉnh thoảng tạo hai đơn khi hai request được gửi đồng thời”.
- “API tra cứu đơn timeout trong một số lần chạy tải cao”.
- “Trang hồ sơ không tải sau khi session refresh thất bại”.

Không dùng “randomly broken” hoặc “lúc được lúc không” nếu có thể mô tả tần suất và điều kiện. Thông tin tỷ lệ tái hiện như 3/20 lần thuộc Reproducibility, nhưng có thể đưa “thỉnh thoảng” vào tiêu đề nếu đó là đặc điểm nhận diện quan trọng.

## 8. Phân biệt bug, change request và câu hỏi

Không phải mọi điều người dùng không thích đều là defect. Tiêu đề cần phản ánh loại vấn đề đã được xác minh.

| Loại ghi nhận | Bản chất | Ví dụ tiêu đề |
| --- | --- | --- |
| Defect | Hành vi thực tế vi phạm yêu cầu hoặc hợp đồng | “Tài khoản VIEWER truy cập được báo cáo quản trị” |
| Change request | Đề xuất thay đổi hành vi hoặc bổ sung năng lực | “Cho phép xuất báo cáo theo định dạng XLSX” |
| Question/Clarification | Yêu cầu làm rõ quy tắc chưa được xác định | “Vai trò EDITOR có được xem báo cáo doanh thu không?” |
| Environment issue | Môi trường hoặc phụ thuộc không đáp ứng điều kiện | “Integration environment không kết nối được Inventory Service” |
| Test issue | Test, dữ liệu hoặc oracle có vấn đề | “Test AUTH-08 dùng expected status lỗi thời sau khi hợp đồng API đổi” |

Nếu yêu cầu chưa nói rõ hành vi mong đợi, không nên tự biến một giả định thành defect. Ghi nhận câu hỏi làm rõ, xác nhận test basis rồi mới kết luận.

## 9. Tránh tiêu đề trùng lặp và hỗ trợ tìm kiếm

Một tiêu đề tốt cần giúp nhóm tìm được defect tương tự. Hãy dùng thuật ngữ ổn định:

- Tên chức năng hoặc thành phần theo cách nhóm thống nhất.
- Mã lỗi hoặc trạng thái nghiệp vụ có ý nghĩa.
- Vai trò hoặc loại tài nguyên.
- Hành động và kết quả quan sát.

### 9.1. Tìm kiếm trước khi tạo mới

Trước khi tạo defect:

1. Tìm theo tên chức năng hoặc endpoint.
2. Tìm theo error code hoặc trạng thái quan sát.
3. Tìm theo điều kiện quan trọng như vai trò hoặc loại dữ liệu.
4. Đọc defect tương tự để xác định có phải cùng vấn đề.
5. Nếu trùng, bổ sung bằng chứng hoặc trường hợp tái hiện vào defect hiện có theo quy trình.

Không tạo tiêu đề khác nhau cho cùng một vấn đề chỉ vì người báo cáo dùng từ khác. Đồng thời, không gộp các lỗi có triệu chứng giống nhau nhưng nguyên nhân, điều kiện hoặc phạm vi ảnh hưởng khác nhau nếu việc gộp làm mất khả năng theo dõi.

### 9.2. Tránh mã nội bộ khó hiểu

Không nên dùng một mã viết tắt chỉ nhóm nhỏ hiểu như “ORD-ERR-17” làm toàn bộ tiêu đề. Có thể đưa mã test hoặc error code vào sau mô tả nếu nó giúp tra cứu:

“Đặt đơn khi tồn kho đủ trả lỗi OUT_OF_STOCK (TC-ORD-17)”.

Người đọc vẫn hiểu hành vi ngay cả khi không biết mã.

## 10. Tiêu đề defect trong các bối cảnh khác nhau

### 10.1. API và dịch vụ

Nên nêu endpoint hoặc hành động cùng phản hồi sai:

- “POST /orders tạo đơn trùng khi gửi lại cùng idempotency key”.
- “GET /invoices trả HTTP 200 cho tài khoản không có quyền”.
- “API cập nhật địa chỉ bỏ mất trường postalCode trong response”.

Không đưa token, secret hoặc toàn bộ URL chứa thông tin nhạy cảm vào tiêu đề.

### 10.2. Giao diện người dùng

Nên nêu trang, thành phần, thao tác và biểu hiện:

- “Nút Lưu bị che khuất khi mở bàn phím trên màn hình nhỏ”.
- “Trang chi tiết đơn hiển thị tổng tiền cũ sau khi áp dụng coupon”.
- “Bộ lọc ngày không cập nhật danh sách sau khi chọn ngày kết thúc”.

### 10.3. Dữ liệu và báo cáo

Nêu loại dữ liệu, phép biến đổi hoặc kết quả sai:

- “Báo cáo doanh thu không loại đơn đã hoàn tiền khỏi tổng doanh thu”.
- “Import CSV chuyển chuỗi ngày DD/MM/YYYY thành sai tháng”.
- “Bản ghi khách hàng bị nhân đôi khi import cùng externalId”.

### 10.4. Hiệu năng và độ tin cậy

Nêu chỉ số, tải hoặc điều kiện:

- “API tìm kiếm có p95 vượt 2 giây ở tải 150 request/giây”.
- “Worker không tiếp tục xử lý message sau khi kết nối queue phục hồi”.
- “Bộ nhớ tiến trình tăng liên tục trong bài chạy tải 30 phút”.

Chỉ dùng ngưỡng đã xác định trong yêu cầu hoặc test plan. Nếu chưa có ngưỡng, ghi hiện tượng đo được và yêu cầu làm rõ tiêu chí.

## 11. Tiêu đề và mức độ nghiêm trọng không phải một

Tiêu đề mô tả hành vi. Severity đánh giá mức độ tác động. Priority thể hiện mức ưu tiên xử lý. Không dùng một từ như “Critical” để thay cho mô tả lỗi.

Ví dụ:

- “Tài khoản VIEWER truy cập được báo cáo quản trị” mô tả hành vi.
- Severity có thể cao vì liên quan tới phân quyền.
- Priority được xác định theo chính sách bảo mật, mức phơi nhiễm và thời điểm phát hành.

Một tiêu đề có chữ “Critical” nhưng không mô tả hành vi sẽ không giúp người đọc hiểu vấn đề. Hãy ghi severity và priority trong trường riêng, theo thang đo của nhóm.

## 12. Quy trình viết và rà soát tiêu đề

Có thể dùng quy trình ngắn sau:

1. **Viết hành vi quan sát:** nêu điều hệ thống thực sự làm.
2. **Xác định đối tượng:** người dùng, vai trò, đơn hàng, API, màn hình hoặc dữ liệu.
3. **Thêm điều kiện phân biệt:** trạng thái, input, nền tảng hoặc thời điểm nếu cần.
4. **Bỏ giả thuyết chưa xác nhận:** không khẳng định nguyên nhân khi chưa có bằng chứng.
5. **Rút gọn:** loại bỏ bước tái hiện, log, giải pháp và thông tin không cần thiết.
6. **Đối chiếu expected:** bảo đảm tiêu đề không nói ngược với phần Expected/Actual.
7. **Tìm defect tương tự:** kiểm tra khả năng trùng lặp và thuật ngữ.
8. **Kiểm tra quyền riêng tư:** loại token, mật khẩu, dữ liệu cá nhân và bí mật.

### 12.1. Công thức rà soát nhanh

Hãy đọc tiêu đề rồi tự hỏi:

- Người chưa mở defect có hiểu chức năng nào bị ảnh hưởng không?
- Có biết hành vi sai được quan sát không?
- Có điều kiện nào cần thiết để phân biệt lỗi không?
- Có câu nào đang đoán nguyên nhân hoặc đổ lỗi không?
- Có thể rút gọn mà không mất ý nghĩa không?
- Có chứa dữ liệu nhạy cảm không?

Nếu phần lớn câu trả lời là có theo hướng tích cực, tiêu đề thường đã đủ tốt.

## 13. Các lỗi thường gặp khi viết tiêu đề

| Lỗi | Vì sao không tốt | Cách sửa |
| --- | --- | --- |
| Quá chung chung: “Không hoạt động” | Không biết chức năng hoặc kết quả | Nêu hành động và biểu hiện cụ thể. |
| Chỉ ghi tên màn hình: “Trang đơn hàng” | Không mô tả lỗi | Nêu trạng thái hoặc thao tác gây ra lỗi. |
| Đoán nguyên nhân: “Database lỗi” | Có thể sai và dẫn dắt điều tra lệch | Mô tả response hoặc hành vi quan sát. |
| Nêu giải pháp: “Thêm cache cho API” | Giải pháp chưa được xác nhận | Mô tả API chậm dưới điều kiện đo được. |
| Gán trách nhiệm: “Backend làm hỏng checkout” | Mang tính quy kết | Nêu hành vi checkout sai. |
| Quá dài như một đoạn văn | Khó quét trong danh sách | Giữ đối tượng, điều kiện và kết quả chính. |
| Thiếu điều kiện phân biệt | Khó tìm kiếm và tái hiện | Thêm vai trò, trạng thái hoặc loại dữ liệu quan trọng. |
| Chứa token hoặc email thật | Lộ thông tin nhạy cảm | Dùng vai trò hoặc dữ liệu test đã ẩn danh. |
| Dùng từ mơ hồ: “thỉnh thoảng lỗi” | Không cho biết hiện tượng | Nêu điều kiện và biểu hiện cụ thể; ghi tần suất ở phần Reproducibility. |
| Nhồi severity vào tiêu đề | Trộn hai loại thông tin | Dùng trường Severity/Priority riêng. |

## 14. Checklist chất lượng tiêu đề defect

### Nội dung

- [ ] Mô tả hành vi thực tế đã quan sát.
- [ ] Nêu đúng đối tượng hoặc chức năng bị ảnh hưởng.
- [ ] Có điều kiện quan trọng nếu lỗi phụ thuộc trạng thái hoặc dữ liệu.
- [ ] Dùng thuật ngữ nghiệp vụ/kỹ thuật ổn định.
- [ ] Không khẳng định nguyên nhân chưa xác nhận.
- [ ] Không biến tiêu đề thành đề xuất giải pháp.

### Khả năng đọc và tìm kiếm

- [ ] Ngắn gọn, đọc hiểu được khi đứng riêng trong danh sách.
- [ ] Không lặp toàn bộ bước tái hiện hoặc stack trace.
- [ ] Có từ khóa phân biệt với defect tương tự.
- [ ] Không dùng mã nội bộ khó hiểu làm nội dung duy nhất.

### Bảo mật và tính chính xác

- [ ] Không chứa token, mật khẩu, secret hoặc dữ liệu cá nhân.
- [ ] Phù hợp với Expected Result và Actual Result.
- [ ] Không gán lỗi cho cá nhân hoặc nhóm.
- [ ] Severity/Priority được ghi ở trường riêng.
- [ ] Đã tìm kiếm defect tương tự trước khi tạo mới.

## 15. Bài tập thực hành

### Bài tập 1 — Viết lại tiêu đề chung chung

Tiêu đề hiện tại: “Checkout lỗi”. Bằng chứng cho thấy khi khách dùng coupon hợp lệ, API trả tổng tiền trước giảm giá. Hãy viết tiêu đề mới.

**Gợi ý tự đối chiếu:** “Checkout vẫn trả tổng tiền trước giảm giá khi áp dụng coupon hợp lệ”. Tiêu đề nêu hành vi và điều kiện; chi tiết mã coupon, input và số tiền thuộc phần tái hiện.

### Bài tập 2 — Loại bỏ giả thuyết nguyên nhân

Tiêu đề hiện tại: “Redis bị lỗi làm trang hồ sơ không tải”. Quan sát hiện có chỉ cho thấy trang hồ sơ trả HTTP 500 và chưa có trace xác nhận Redis. Hãy sửa tiêu đề.

**Gợi ý tự đối chiếu:** “Trang hồ sơ trả HTTP 500 khi tải thông tin tài khoản”. Giả thuyết Redis có thể ghi trong phần điều tra với trạng thái chưa xác nhận.

### Bài tập 3 — Thêm điều kiện phân biệt

Tiêu đề hiện tại: “Không đăng nhập được”. Lỗi chỉ xảy ra với tài khoản đã bị khóa; hệ thống vẫn cấp access token mới. Hãy viết tiêu đề.

**Gợi ý tự đối chiếu:** “Tài khoản bị khóa vẫn nhận được access token mới khi đăng nhập”. Vai trò điều kiện và hành vi sai đã rõ.

### Bài tập 4 — Rút gọn tiêu đề quá dài

Tiêu đề hiện tại: “Khi người dùng mở trang danh sách đơn hàng trên Safari phiên bản mới nhất, đăng nhập bằng tài khoản VIEWER, chọn bộ lọc ngày bắt đầu là ngày đầu tháng và ngày kết thúc là ngày cuối tháng, sau đó nhấn nút Áp dụng thì API trả danh sách không đúng và trang hiển thị dữ liệu của tháng trước”. Hãy rút gọn.

**Gợi ý tự đối chiếu:** “Bộ lọc ngày trên Safari hiển thị đơn hàng của tháng trước”. Nếu vai trò VIEWER là điều kiện bắt buộc để tái hiện, có thể thêm “với tài khoản VIEWER”. Các bước chi tiết và phiên bản trình duyệt nằm trong phần Environment/Steps.

### Bài tập 5 — Phân biệt defect với change request

Người dùng đề nghị thêm nút xuất báo cáo XLSX, trong khi yêu cầu hiện tại chỉ hỗ trợ CSV. Đây có phải defect không? Tiêu đề nên viết thế nào?

**Gợi ý tự đối chiếu:** Đây là change request nếu sản phẩm đang đáp ứng đúng yêu cầu hiện tại. Tiêu đề có thể là “Bổ sung tùy chọn xuất báo cáo theo định dạng XLSX”. Nếu tài liệu đã yêu cầu XLSX nhưng hệ thống chỉ xuất CSV, khi đó mới là defect với tiêu đề mô tả hành vi thiếu.

## Ghi nhớ để áp dụng

Tiêu đề defect tốt cho người đọc biết hành vi sai nào đã được quan sát và trong điều kiện nào. Hãy nêu đối tượng, hành động và kết quả; chỉ thêm nền tảng hoặc dữ liệu khi chúng giúp phân biệt lỗi. Giữ giả thuyết nguyên nhân, giải pháp, bước tái hiện và bằng chứng ở các trường riêng.

Trước khi gửi defect, đọc tiêu đề như một người chưa biết sự cố: họ có hiểu vấn đề mà không cần đoán không? Nếu câu trả lời là có, tiêu đề đã hỗ trợ tốt cho tìm kiếm, phân loại, điều phối và xác minh bản sửa.
