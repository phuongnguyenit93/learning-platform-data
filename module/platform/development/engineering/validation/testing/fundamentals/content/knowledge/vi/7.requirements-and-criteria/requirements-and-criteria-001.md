# Đọc yêu cầu dưới góc nhìn hành vi có thể kiểm chứng

Một yêu cầu như **“Trang thanh toán phải nhanh, dễ dùng và xử lý chính xác”** nghe có vẻ hợp lý, nhưng người kiểm thử chưa thể tạo một ca thử đáng tin cậy từ câu này. “Nhanh” là bao nhiêu giây? Đo trong điều kiện tải nào? “Dễ dùng” với nhóm người dùng nào và tác vụ gì? “Chính xác” dựa trên quy tắc tính tiền nào? Nếu mỗi người tự hiểu một cách, kết quả kiểm thử và quyết định phát hành sẽ không nhất quán.

Đọc yêu cầu dưới góc nhìn kiểm thử nghĩa là tìm ra **hành vi có thể quan sát hoặc thuộc tính có thể đo**, trong **điều kiện xác định**, dựa trên **tiêu chí mong đợi có nguồn rõ ràng**. Người kiểm thử không chỉ hỏi “chức năng làm gì?” mà còn hỏi “ai kích hoạt, trạng thái ban đầu ra sao, dữ liệu nào được dùng, hệ thống phải phản hồi thế nào, điều gì không được xảy ra và bằng chứng nào chứng minh kết quả?”.

Bài học thuộc chương **Yêu cầu và tiêu chí** của mô-đun **VALIDATION_TESTING_FUNDAMENTALS**. Nội dung giúp người học đọc yêu cầu chức năng và phi chức năng, nhận diện điểm mơ hồ, chuyển yêu cầu thành điều kiện kiểm thử và acceptance criteria, xây dựng test oracle, thiết kế test case, truy vết và đánh giá thay đổi theo rủi ro.

## 1. Kết quả học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao yêu cầu là căn cứ để xác định expected result và phạm vi kiểm thử.
2. Nhận diện tác nhân, sự kiện kích hoạt, tiền điều kiện, dữ liệu, hành vi mong đợi, trạng thái sau xử lý và ngoại lệ trong một yêu cầu.
3. Phân biệt yêu cầu chức năng, quy tắc nghiệp vụ, dữ liệu/giao diện và yêu cầu phi chức năng.
4. Nhận diện câu chữ mơ hồ, thiếu điều kiện, mâu thuẫn, không khả thi hoặc không thể xác minh.
5. Chuyển yêu cầu thành acceptance criteria, test condition và test case có expected result rõ ràng.
6. Xác định nguồn test oracle và bằng chứng cần thu.
7. Thiết lập truy vết yêu cầu–rủi ro–test, phân tích tác động khi yêu cầu thay đổi và ưu tiên phần chưa được kiểm tra.

## 2. Vì sao phải đọc yêu cầu trước khi thiết kế test?

**Yêu cầu** mô tả nhu cầu, hành vi, ràng buộc hoặc thuộc tính mà sản phẩm/hệ thống cần đáp ứng. Nó là căn cứ để các bên thống nhất **điều gì được xây dựng**, **điều gì được chấp nhận** và **bằng chứng nào cần có**.

Nếu yêu cầu không rõ, những phần sau đều có thể lệch:

- **Phân tích và thiết kế:** mỗi người hiểu quy tắc nghiệp vụ khác nhau.
- **Lập trình:** mã thực hiện một giả định chưa được thống nhất.
- **Kiểm thử:** expected result được tự suy đoán hoặc lấy từ chính phần mềm.
- **Nghiệm thu:** người dùng và nhóm phát triển bất đồng về điều kiện “hoàn thành”.
- **Vận hành:** giới hạn hiệu năng, quyền, dữ liệu hoặc hành vi phục hồi không được xác định trước.

Một phép kiểm thử chỉ có thể kết luận đạt/không đạt khi có **tiêu chí mong đợi áp dụng cho điều kiện thử**. Khi thiếu căn cứ, người kiểm thử cần làm rõ yêu cầu thay vì tự đặt ra chính sách nghiệp vụ.

### 2.1. Phân biệt nhu cầu, yêu cầu và tiêu chí chấp nhận

| Khái niệm | Mô tả | Ví dụ trong thanh toán |
|---|---|---|
| **Nhu cầu/vấn đề** | Kết quả mà người dùng hoặc doanh nghiệp cần | Khách muốn biết số tiền cuối cùng trước khi xác nhận mua hàng |
| **Yêu cầu sản phẩm/hệ thống** | Điều sản phẩm phải cung cấp hoặc ràng buộc phải đáp ứng | Trang thanh toán hiển thị tiền hàng, giảm giá, phí giao hàng và tổng tiền |
| **Quy tắc nghiệp vụ** | Điều kiện quyết định kết quả nghiệp vụ | Mã SAVE10 giảm 10% trên tiền hàng, tối đa 100.000đ |
| **Acceptance criteria (tiêu chí chấp nhận)** | Điều kiện cụ thể để đánh giá hạng mục có đáp ứng mong đợi hay chưa | Với tiền hàng 800.000đ, phí giao 30.000đ và mã hợp lệ, tổng phải trả là 750.000đ |
| **Test condition** | Một khía cạnh/điều kiện cần kiểm tra | Không tính giảm giá trên phí giao hàng |
| **Test case** | Tập dữ liệu, tiền điều kiện, thao tác và kết quả mong đợi cụ thể | Tạo giỏ hàng 800.000đ, áp SAVE10, xác nhận tổng 750.000đ |

Các khái niệm có liên quan nhưng không đồng nhất. Một nhu cầu có thể được đáp ứng bằng nhiều phương án sản phẩm; một yêu cầu có thể cần nhiều acceptance criteria và test case. Một test case cũng có thể hỗ trợ xác minh nhiều yêu cầu nếu mối liên hệ được ghi rõ.

### 2.2. Đọc yêu cầu để xác minh và xác nhận

- **Verification (xác minh):** đối chiếu sản phẩm công việc hoặc phần mềm với yêu cầu/đặc tả đã chỉ định. Ví dụ, tổng tiền API trả về có đúng công thức SAVE10 đã duyệt không?
- **Validation (xác nhận sản phẩm):** đánh giá giải pháp có đáp ứng nhu cầu sử dụng dự kiến không. Ví dụ, khách hàng có hiểu các thành phần giá và tự tin hoàn tất thanh toán không?

Một sản phẩm có thể làm đúng yêu cầu nhưng yêu cầu chưa phản ánh đầy đủ nhu cầu. Vì vậy, đọc yêu cầu tốt vừa giúp tạo oracle cho verification, vừa giúp nhận diện câu hỏi cần đưa vào validation với người dùng/nghiệp vụ.

## 3. Hành vi có thể kiểm chứng gồm những thành phần nào?

Một yêu cầu dễ chuyển thành kiểm thử thường cung cấp hoặc cho phép làm rõ các thành phần sau:

| Thành phần | Câu hỏi | Ví dụ |
|---|---|---|
| **Tác nhân (actor)** | Ai hoặc hệ thống nào thực hiện? | Khách hàng đã đăng nhập |
| **Kích hoạt (trigger)** | Sự kiện nào bắt đầu hành vi? | Khách nhấn “Áp dụng mã” |
| **Tiền điều kiện (precondition)** | Trạng thái nào phải có trước? | Giỏ hàng hợp lệ, mã còn hiệu lực |
| **Đầu vào (input)** | Dữ liệu và định dạng nào được cung cấp? | Mã SAVE10, tiền hàng, phí giao hàng |
| **Hành vi/xử lý** | Hệ thống phải thực hiện quy tắc nào? | Tính giảm trên tiền hàng, áp dụng mức trần |
| **Kết quả quan sát được (observable outcome)** | Người dùng/API/hệ thống nhìn thấy gì? | Khoản giảm và tổng thanh toán được trả về |
| **Trạng thái sau xử lý** | Dữ liệu được lưu hoặc chuyển trạng thái thế nào? | Báo giá được tạo, đơn hàng chưa bị thanh toán |
| **Ngoại lệ và biên** | Điều gì xảy ra khi dữ liệu sai, hết hạn, lặp hoặc thiếu? | Mã hết hạn không được giảm |
| **Ràng buộc chất lượng** | Hiệu năng, bảo mật, khả dụng phải đạt ngưỡng nào? | p95 phản hồi trong giới hạn đã thống nhất |

Không phải yêu cầu nào cũng cần liệt kê cả chín mục thành một biểu mẫu. Tuy nhiên, nếu một mục ảnh hưởng đến expected result mà chưa rõ, đó là câu hỏi cần giải quyết trước khi kết luận kiểm thử.

### 3.1. Một câu yêu cầu có thể chứa nhiều hành vi

Ví dụ: “Khách hàng có thể thanh toán nhanh chóng và an toàn bằng thẻ hoặc ví điện tử.”

Câu này chứa ít nhất các khía cạnh:

- Khách hàng được quyền bắt đầu thanh toán.
- Có nhiều phương thức thanh toán.
- Mỗi phương thức có quy tắc xử lý và phản hồi riêng.
- Giao dịch phải bảo vệ dữ liệu và quyền truy cập.
- Có giới hạn thời gian phản hồi hoặc hoàn tất.
- Phải xử lý timeout, retry, hủy và trạng thái không xác định.

Nên tách thành các yêu cầu nhỏ có thể kiểm tra độc lập hoặc liên kết rõ. Nếu giữ một câu quá rộng, nhóm dễ chỉ test đường đi thuận lợi mà bỏ qua các trạng thái quan trọng.

## 4. Các loại yêu cầu và cách đọc dưới góc nhìn kiểm thử

### 4.1. Yêu cầu chức năng

Mô tả **hệ thống phải làm gì** trong điều kiện nào và phản hồi ra sao.

Ví dụ: “Khi khách hàng áp mã SAVE10 còn hiệu lực vào giỏ hàng hợp lệ, hệ thống tính khoản giảm bằng 10% tiền hàng, tối đa 100.000đ, làm tròn xuống đến đồng nguyên.”

Các điểm cần hỏi:

- Giỏ hàng hợp lệ là gì?
- Mã còn hiệu lực được xác định theo múi giờ nào?
- Giảm giá có áp dụng trước/sau thuế hoặc phí không?
- Có kết hợp mã khác không?
- Nếu mã không hợp lệ, hệ thống từ chối hay bỏ qua và hiển thị thông báo nào?
- Tổng tiền được lưu, hiển thị và gửi sang cổng thanh toán có cùng một quy tắc không?

### 4.2. Quy tắc nghiệp vụ và quy tắc dữ liệu

Quy tắc nghiệp vụ xác định kết quả được phép theo chính sách: ai có quyền, khi nào được thao tác, giới hạn gì áp dụng. Quy tắc dữ liệu quy định kiểu, định dạng, miền, độ dài, tính duy nhất hoặc quan hệ tham chiếu.

Ví dụ:

- Một tài khoản chỉ được dùng mã ưu đãi một lần cho mỗi chiến dịch.
- Số lượng sản phẩm phải là số nguyên dương.
- Ngày kết thúc phải sau ngày bắt đầu.
- Mỗi giao dịch phải tham chiếu đến một đơn hàng tồn tại.

Đừng nhầm **đầu vào hợp lệ** với **nghiệp vụ được phép**. Một mã khách hàng đúng định dạng có thể vẫn không được quyền truy cập đơn hàng đó. Một ngày có định dạng chuẩn có thể vẫn nằm ngoài lịch phục vụ.

### 4.3. Yêu cầu giao diện và tích hợp

Đối với giao diện/API, cần đọc:

- Tên trường, kiểu dữ liệu, bắt buộc/tùy chọn, giá trị mặc định.
- Đơn vị đo, quy tắc làm tròn, mã hóa và múi giờ.
- HTTP status hoặc trạng thái nghiệp vụ theo contract.
- Cấu trúc lỗi và cách ánh xạ lỗi từ dịch vụ phụ thuộc.
- Tương thích phiên bản, retry, timeout, thứ tự và tính lặp của thông điệp.

Ví dụ: “API trả tổng tiền” chưa đủ. Cần xác định **field nào**, kiểu số hay chuỗi, đơn vị tiền tệ, cách biểu diễn số thập phân, nguồn dữ liệu, trạng thái khi mã hết hạn và contract phiên bản nào được áp dụng.

### 4.4. Yêu cầu phi chức năng

Mô tả **sản phẩm hoạt động tốt đến mức nào** hoặc những thuộc tính chất lượng nào cần đạt. Ví dụ:

| Thuộc tính | Câu hỏi để làm rõ | Ví dụ tiêu chí có thể kiểm tra |
|---|---|---|
| Hiệu năng | Đo thao tác nào, tải nào, percentile nào, môi trường nào? | 95% request báo giá hoàn tất trong không quá 2 giây ở tải 100 request/giây trên môi trường đã chốt |
| Độ sẵn sàng | Tính theo khoảng nào, loại lỗi nào, bảo trì có tính không? | Mục tiêu availability theo tháng được định nghĩa với cách tính downtime cụ thể |
| Bảo mật | Tài sản, vai trò, quyền và mối đe dọa nào? | Người dùng không có quyền không thể truy cập dữ liệu đơn hàng của tài khoản khác |
| Khả dụng (usability) | Người dùng nào, tác vụ nào, đo thành công ra sao? | Tỷ lệ hoàn thành tác vụ và mức lỗi được đánh giá với mẫu người dùng mục tiêu |
| Khả năng tương thích | Thiết bị, trình duyệt, hệ điều hành, phiên bản nào? | Các luồng chính hoạt động trên ma trận môi trường đã thống nhất |
| Khả năng phục hồi | Khi thành phần lỗi thì trạng thái và dữ liệu ra sao? | Retry không tạo giao dịch trùng; trạng thái cuối được xác định theo contract |
| Khả năng bảo trì | Cần tuân thủ tiêu chuẩn/giới hạn nào? | Các quy tắc phân tích tĩnh và review bắt buộc được đáp ứng |

Không phải mọi thuộc tính đều quy về một con số đơn giản. Với bảo mật hoặc usability, có thể cần tiêu chí theo kịch bản, ma trận quyền, quan sát tác vụ và đánh giá của chuyên gia. Điều quan trọng là tiêu chí **đủ cụ thể để ra quyết định nhất quán**.

## 5. Nhận diện yêu cầu khó kiểm chứng

Một yêu cầu có thể chứa lỗi về ngôn ngữ, phạm vi hoặc logic. Người kiểm thử cần phát hiện sớm và yêu cầu làm rõ.

### 5.1. Từ mơ hồ và định tính

Các từ như **nhanh, dễ dùng, thân thiện, an toàn, ổn định, tối ưu, phù hợp, thường xuyên, sớm nhất** không tự tạo ra tiêu chí đo.

| Cách viết yếu | Vấn đề | Cách viết có thể kiểm chứng hơn |
|---|---|---|
| Hệ thống phản hồi nhanh | Không có ngưỡng, tải hoặc thao tác đo | 95% request tìm kiếm phản hồi trong ≤ 2 giây ở tải 100 request/giây trên môi trường X |
| Giao diện thân thiện | Không xác định người dùng/tác vụ | Với nhóm người dùng mục tiêu, ít nhất X/Y người hoàn thành tác vụ A mà không cần trợ giúp trong phiên thử đã định |
| Mã giảm giá áp dụng chính xác | Không có công thức và điều kiện | Mã SAVE10 giảm 10% trên tiền hàng, tối đa 100.000đ; phần lẻ làm tròn xuống; phí giao hàng không được giảm |
| Hệ thống an toàn | Không nêu tài sản, hành vi hoặc quyền | Người dùng không có quyền không thể đọc/sửa đơn hàng của tài khoản khác; các kịch bản truy cập được kiểm tra theo ma trận quyền |
| Dữ liệu được lưu kịp thời | Không rõ “kịp thời” là bao lâu | Sau khi API xác nhận thành công, trạng thái đơn phải đọc được trong tối đa 2 giây trong điều kiện tải đã định |

Các con số trong cột cuối là **ví dụ cần được chủ sở hữu yêu cầu xác nhận**, không tự động trở thành chính sách. Người kiểm thử không nên tự quyết định rằng “2 giây” là ngưỡng đúng chỉ vì dễ viết test.

### 5.2. Thiếu điều kiện và ngoại lệ

“Khách được đổi lịch” thiếu các thông tin:

- Đổi trước giờ hẹn bao lâu?
- Được đổi bao nhiêu lần?
- Có mất phí không?
- Khi chuyên viên không còn lịch thì sao?
- Nếu hai người cùng chọn một giờ cuối thì hệ thống xử lý thế nào?
- Nếu request timeout nhưng lịch đã đổi thành công, retry có đổi lần nữa không?

Những trường hợp này có thể làm expected khác nhau. Cần bổ sung điều kiện, trạng thái và phản hồi mong đợi.

### 5.3. Mâu thuẫn giữa yêu cầu

Ví dụ:

- Yêu cầu A: khách có thể hủy đơn bất kỳ lúc nào trước khi giao.
- Yêu cầu B: sau khi đơn chuyển sang trạng thái “đang giao”, không được hủy.
- Một tài liệu khác lại cho phép hủy trong vòng 15 phút sau khi “đang giao”.

Không nên chọn tài liệu mình thấy hợp lý hơn. Cần xác định nguồn có thẩm quyền, phiên bản hiện hành và quyết định nghiệp vụ. Sau khi thống nhất, cập nhật các yêu cầu và test liên quan.

### 5.4. Yêu cầu không nguyên tử hoặc chứa nhiều nghĩa

“Hệ thống phải cho phép đăng nhập nhanh, an toàn, lưu phiên và hỗ trợ mọi thiết bị” chứa nhiều tiêu chí. Nên tách thành:

1. Hành vi đăng nhập và kết quả thành công/thất bại.
2. Quy tắc xác thực và bảo vệ thông tin.
3. Thời hạn và cách quản lý phiên.
4. Ma trận thiết bị/trình duyệt hỗ trợ.
5. Ngưỡng hiệu năng và điều kiện đo.

Mỗi yêu cầu nhỏ cần giữ liên kết đến nhu cầu cha để không mất ngữ cảnh.

### 5.5. Không khả thi hoặc không có cách quan sát

“Hệ thống không bao giờ xảy ra lỗi” là mục tiêu tuyệt đối không thể chứng minh bằng một tập test hữu hạn. Hãy hỏi thuộc tính nào cần bảo đảm, điều kiện hoạt động, mức chấp nhận và cách quan sát.

Ví dụ có thể chuyển thành: “Trong điều kiện tải và môi trường X, tỷ lệ request thất bại không vượt ngưỡng Y trong khoảng đo Z”, hoặc “Khi dịch vụ thanh toán không phản hồi, đơn hàng không được đánh dấu đã thanh toán; trạng thái được ghi là chờ xử lý và có thể đối soát”. Mức ngưỡng cần do chủ sở hữu xác nhận.

## 6. Cách đọc một yêu cầu theo trình tự

Một kỹ thuật đơn giản là đọc mỗi yêu cầu qua tám câu hỏi:

1. **Ai?** Tác nhân hoặc hệ thống nào thực hiện?
2. **Khi nào?** Sự kiện kích hoạt và tiền điều kiện là gì?
3. **Với dữ liệu nào?** Kiểu, miền, nguồn, đơn vị, quyền và trạng thái?
4. **Làm gì?** Hành vi hoặc quy tắc xử lý cụ thể?
5. **Kết quả gì?** Output, trạng thái, thông báo hoặc tác động nào quan sát được?
6. **Trong giới hạn nào?** Biên, thời gian, tải, môi trường, quyền, ngoại lệ?
7. **Căn cứ nào?** Đặc tả, quy tắc, hợp đồng hoặc người quyết định?
8. **Bằng chứng nào?** Review, phép đo, log, response, trạng thái lưu hay quan sát người dùng?

Nếu một câu hỏi chưa trả lời được nhưng ảnh hưởng đến expected result, hãy ghi thành **open question**. Có thể phân loại câu hỏi theo mức ảnh hưởng: blocker cho thiết kế test, cần xác nhận trước release, hoặc giả định ít rủi ro có thể kiểm soát.

### 6.1. Ví dụ phân tích một yêu cầu

Yêu cầu ban đầu:

> Khi khách áp dụng mã SAVE10, hệ thống giảm 10% và hiển thị tổng tiền.

Phân tích:

| Câu hỏi | Thông tin đã có | Điểm còn thiếu |
|---|---|---|
| Ai áp dụng? | Khách | Có cần đăng nhập? |
| Khi nào? | Khi áp mã | Mã còn hiệu lực? Trạng thái giỏ hàng? |
| Dữ liệu nào? | Mã SAVE10, tổng tiền | Tổng tiền gồm những thành phần nào? |
| Quy tắc? | Giảm 10% | Có trần? Làm tròn thế nào? |
| Kết quả? | Hiển thị tổng tiền | Có hiển thị số tiền giảm và phí? Lưu ở đâu? |
| Ngoại lệ? | Chưa nêu | Mã sai/hết hạn, giỏ hàng rỗng, request lặp? |
| Căn cứ? | Chưa có nguồn cụ thể | Ai phê duyệt quy tắc? |
| Bằng chứng? | Chưa có | Dùng phép tính độc lập, API hay UI? |

Không nên lập test case cuối cùng từ câu gốc rồi tự điền các giá trị thiếu. Trước tiên cần xác nhận quy tắc với người phụ trách nghiệp vụ.

## 7. Chuyển yêu cầu thành acceptance criteria và test condition

### 7.1. Viết lại yêu cầu có thể kiểm chứng

Sau khi chủ sở hữu xác nhận, giả sử quy tắc là:

**REQ-PRICE-01:** Với giỏ hàng hợp lệ và mã SAVE10 còn hiệu lực, hệ thống tính khoản giảm bằng 10% của tiền hàng trước phí giao hàng, tối đa 100.000 đồng. Phần lẻ của khoản giảm được làm tròn xuống đến đồng nguyên. Phí giao hàng được cộng sau khi giảm giá. Khi mã không hợp lệ hoặc hết hạn, khoản giảm bằng 0.

Yêu cầu này có:

- Đối tượng: giỏ hàng và mã SAVE10.
- Điều kiện: giỏ hàng hợp lệ, mã còn hiệu lực hoặc không hợp lệ/hết hạn.
- Quy tắc: 10% trên tiền hàng, mức trần, làm tròn, thứ tự cộng phí.
- Kết quả: khoản giảm và tổng tiền.
- Ngoại lệ: mã không hợp lệ/hết hạn thì giảm bằng 0.

Vẫn có thể cần làm rõ cách xác định “giỏ hàng hợp lệ”, thuế, nhiều mã, tiền âm và múi giờ hết hạn. Không giả định các quy tắc ngoài phạm vi đã duyệt.

### 7.2. Acceptance criteria theo Given–When–Then

~~~gherkin
Feature: Áp dụng mã SAVE10

  Scenario: Giảm 10% trên tiền hàng, không giảm phí giao
    Given giỏ hàng có tiền hàng 800000 đồng
    And phí giao hàng là 30000 đồng
    And mã SAVE10 còn hiệu lực
    When khách áp dụng mã SAVE10
    Then khoản giảm giá là 80000 đồng
    And tổng tiền phải trả là 750000 đồng

  Scenario: Khoản giảm không vượt mức tối đa
    Given giỏ hàng có tiền hàng 1500000 đồng
    And phí giao hàng là 30000 đồng
    And mã SAVE10 còn hiệu lực
    When khách áp dụng mã SAVE10
    Then khoản giảm giá là 100000 đồng
    And tổng tiền phải trả là 1430000 đồng

  Scenario: Mã đã hết hạn
    Given giỏ hàng có tiền hàng 800000 đồng
    And phí giao hàng là 30000 đồng
    And mã SAVE10 đã hết hạn
    When khách áp dụng mã SAVE10
    Then khoản giảm giá là 0 đồng
    And tổng tiền phải trả là 830000 đồng
~~~

Given–When–Then giúp mô tả **bối cảnh – hành động – kết quả** bằng ngôn ngữ nghiệp vụ. Không bắt buộc mọi dự án phải dùng Gherkin; có thể viết bảng hoặc văn bản nếu vẫn rõ tiền điều kiện, thao tác và expected result.

### 7.3. Từ acceptance criteria đến test condition

Từ REQ-PRICE-01 có thể tách các điều kiện:

- **TC-A:** tính đúng 10% trên tiền hàng khi mã hợp lệ.
- **TC-B:** không tính giảm trên phí giao hàng.
- **TC-C:** không vượt mức trần.
- **TC-D:** làm tròn xuống khi kết quả có phần lẻ.
- **TC-E:** mã không hợp lệ/hết hạn không được giảm.
- **TC-F:** tổng tiền được cộng theo đúng thứ tự.

Mỗi condition có thể cần nhiều test case để kiểm tra luồng bình thường, giá trị biên, trạng thái và ngoại lệ. Đừng nhầm **một acceptance criterion** với **một test case duy nhất**.

## 8. Xây dựng expected result và test oracle

**Test oracle** là nguồn hoặc phương pháp dùng để xác định kết quả mong đợi. Oracle có thể là:

- Yêu cầu đã được duyệt hoặc acceptance criteria.
- Hợp đồng API/schema và quy tắc trạng thái.
- Phép tính độc lập, bảng tham chiếu hoặc dữ liệu chuẩn đã xác nhận.
- Kết quả từ chuyên gia nghiệp vụ/người có thẩm quyền.
- Định luật hoặc bất biến của miền, ví dụ tổng phân bổ không vượt tổng nguồn.
- Kết quả của một hệ thống tham chiếu đáng tin cậy, sau khi xác minh phiên bản và phạm vi.

Không nên lấy kết quả của chính hàm đang kiểm thử làm expected. Điều đó có thể lặp lại cùng một defect trong cả sản phẩm và test.

### 8.1. Tính expected độc lập

Với REQ-PRICE-01:

~~~text
discount = min(floor(item_amount * 10 / 100), 100000)
total    = item_amount - discount + shipping_fee
~~~

Ví dụ:

| Tiền hàng | Phí giao | Giảm giá kỳ vọng | Tổng phải trả | Điều kiện |
|---:|---:|---:|---:|---|
| 800.000đ | 30.000đ | 80.000đ | **750.000đ** | Luồng thường |
| 1.500.000đ | 30.000đ | 100.000đ | **1.430.000đ** | Vượt mức trần |
| 999.999đ | 1đ | 99.999đ | **900.001đ** | Làm tròn xuống |
| 800.000đ | 30.000đ | 0đ | **830.000đ** | Mã hết hạn/không hợp lệ |

Phép tính phải khớp quy tắc được duyệt và đơn vị tiền tệ. Trong hệ thống thật, cần làm rõ cách xử lý thuế, phí khác, hoàn tiền, nhiều ưu đãi và cách biểu diễn decimal; không tự áp dụng ví dụ này cho các quy tắc chưa được thống nhất.

### 8.2. Test case hoàn chỉnh

| Trường | Ví dụ |
|---|---|
| Test ID | TC-PRICE-001 |
| Requirement | REQ-PRICE-01 |
| Mục tiêu | Xác minh phí giao hàng không nằm trong cơ sở giảm |
| Tiền điều kiện | Giỏ hàng hợp lệ, mã SAVE10 đang hoạt động, không có mã khác |
| Dữ liệu | Tiền hàng 800.000đ; phí giao hàng 30.000đ |
| Thao tác | Áp dụng SAVE10 và yêu cầu báo giá |
| Expected | Discount = 80.000đ; total = 750.000đ |
| Bằng chứng | Request/response, build, timestamp, trạng thái giỏ hàng |
| Mức ưu tiên | Cao nếu ảnh hưởng trực tiếp đến tiền |
| Kết quả thực tế | Điền khi thực thi: giá trị quan sát được và PASS/FAIL/BLOCKED |

Test case nên đủ chi tiết để người khác có thể chạy lại trong điều kiện tương đương. Không ghi “kết quả đúng” thay cho con số hoặc trạng thái cụ thể.

## 9. Thiết kế dữ liệu và điều kiện từ yêu cầu

Khi đọc yêu cầu, hãy tìm **các lớp đầu vào**, **ranh giới** và **trạng thái** có thể làm thay đổi hành vi.

### 9.1. Phân lớp tương đương

Với mã SAVE10, có thể phân lớp:

- Mã hợp lệ, còn hạn và đủ điều kiện.
- Mã không tồn tại.
- Mã đã hết hạn.
- Mã chưa đến thời điểm hiệu lực.
- Mã đã sử dụng hết số lượt.
- Mã không áp dụng cho sản phẩm trong giỏ.

Mỗi lớp cần có ít nhất một trường hợp đại diện khi hành vi được xác định giống nhau. Nếu các lớp có quy tắc khác nhau, không gộp chỉ để giảm số test.

### 9.2. Giá trị biên

Với mức giảm tối đa 100.000đ, ngưỡng tiền hàng mà 10% bằng mức trần là 1.000.000đ. Cần thử **dưới, đúng và trên** ngưỡng:

| Tiền hàng | 10% trước trần | Khoản giảm sau trần |
|---:|---:|---:|
| 999.990đ | 99.999đ | 99.999đ |
| 1.000.000đ | 100.000đ | 100.000đ |
| 1.000.010đ | 100.001đ | 100.000đ |

Nếu chỉ test tiền hàng 1.500.000đ, cả công thức đúng lẫn công thức nhầm cơ sở tính có thể đều bị chặn ở mức trần và trả cùng kết quả. Chọn dữ liệu có khả năng **phân biệt cách triển khai đúng với cách triển khai sai**.

### 9.3. Trạng thái và tổ hợp điều kiện

Với yêu cầu “không cho dùng mã đã hết hạn”, cần kiểm tra thời điểm trước, đúng và sau hạn; với yêu cầu “mỗi tài khoản chỉ dùng một lần”, cần xét trạng thái trước/sau khi dùng và request lặp. Nếu nhiều điều kiện cùng quyết định kết quả, có thể dùng **decision table** để liệt kê các tổ hợp quan trọng.

Ví dụ:

| Mã hợp lệ | Giỏ đủ điều kiện | Còn lượt | Expected |
|---|---|---|---|
| Có | Có | Có | Áp dụng mã |
| Không | Có | Có | Từ chối mã |
| Có | Không | Có | Không áp dụng cho giỏ |
| Có | Có | Không | Từ chối do hết lượt |

Bảng cần bổ sung các trạng thái khác nếu đặc tả yêu cầu; không giả định thứ tự ưu tiên thông báo khi nhiều điều kiện cùng sai nếu chưa được quyết định.

## 10. Yêu cầu phi chức năng cũng cần được kiểm chứng

Một yêu cầu chức năng thường có kết quả rõ như “tạo đơn hàng”. Yêu cầu phi chức năng thường cần làm rõ **phép đo, điều kiện đo, mẫu, ngưỡng và cách diễn giải**.

### 10.1. Hiệu năng

Yêu cầu “API báo giá nhanh” cần làm rõ:

- Endpoint và loại thao tác được đo.
- Tải đồng thời/throughput và thời gian duy trì.
- Percentile (p50/p95/p99) hay trung bình.
- Dữ liệu, môi trường, cấu hình và dịch vụ phụ thuộc.
- Ngưỡng đạt và tỷ lệ lỗi được phép.

Ví dụ có thể viết: “Trong điều kiện 100 request/giây liên tục 5 phút trên môi trường performance đã chốt, 95% request báo giá phản hồi trong ≤ 2 giây và tỷ lệ lỗi dưới ngưỡng được phê duyệt”. Nếu chưa thống nhất ngưỡng tỷ lệ lỗi, đó vẫn là open question.

### 10.2. Bảo mật và quyền

“Dữ liệu khách hàng phải an toàn” quá rộng. Hãy xác định tài sản, vai trò, ranh giới tin cậy và hành vi cần từ chối:

- Khách A không được đọc/sửa đơn hàng của khách B.
- Token hết hạn không được dùng để lấy dữ liệu bảo vệ.
- Log không ghi thông tin bí mật theo chính sách.
- Dữ liệu đầu vào không được ghép trực tiếp vào truy vấn theo cách tạo nguy cơ injection; sử dụng cơ chế truy vấn tham số hóa và kiểm tra phù hợp.

Test case cần có hai tài khoản/quyền khác nhau, trạng thái token và bằng chứng actual. Input validation không thay thế authorization hoặc encoding đầu ra.

### 10.3. Usability và khả năng tiếp cận

“Dễ dùng” cần gắn với nhóm người dùng, tác vụ và phương pháp quan sát. Ví dụ:

- Người dùng mục tiêu có thể hoàn thành tác vụ tạo đơn mà không cần hỗ trợ.
- Lỗi nhập liệu được giải thích tại trường tương ứng và có cách sửa.
- Luồng chính có thể thao tác bằng bàn phím và công nghệ hỗ trợ theo tiêu chí đã chọn.

Các con số tỷ lệ hoàn thành, thời gian và mức lỗi cần được chủ sở hữu sản phẩm/nghiên cứu xác định theo phương pháp và mẫu; không tự biến một ngưỡng tùy ý thành tiêu chuẩn.

## 11. Ghi nhận câu hỏi và quản lý thay đổi yêu cầu

Không phải mọi điểm chưa rõ đều có mức độ nghiêm trọng như nhau. Có thể dùng sổ câu hỏi:

| ID | Câu hỏi | Vì sao ảnh hưởng kiểm thử | Người cần xác nhận | Trạng thái |
|---|---|---|---|---|
| Q-01 | Phí giao hàng có được giảm không? | Expected result thay đổi | Product Owner/BA | Open |
| Q-02 | Mã hết hạn tại đúng timestamp có còn hợp lệ không? | Ca kiểm thử biên thời gian | Chủ sở hữu quy tắc khuyến mãi | Open |
| Q-03 | p95 hay trung bình là tiêu chí hiệu năng? | Phương pháp đo và kết luận khác nhau | Product/Architecture | Open |
| Q-04 | Người dùng có thể hủy đơn sau khi đóng gói không? | Trạng thái và tác động tồn kho/thanh toán | BA/Operations | Resolved khi có quyết định |

Các trạng thái **Open/Resolved** ở đây là ví dụ. Khi câu hỏi được giải quyết, ghi quyết định, người xác nhận, ngày và phiên bản yêu cầu liên quan. Đừng xóa dấu vết của giả định cũ nếu nó đã ảnh hưởng đến thiết kế/test.

### 11.1. Khi yêu cầu thay đổi

Một thay đổi “phí giao hàng không được giảm” có thể ảnh hưởng:

1. Quy tắc nghiệp vụ và tài liệu.
2. Công thức tính giá, API contract và giao diện hiển thị.
3. Test oracle và test case có/không có phí.
4. Dữ liệu kiểm thử, script tự động và báo cáo đã chạy.
5. Tích hợp với dịch vụ đơn hàng, thanh toán và hoàn tiền.

Hãy làm **impact analysis**: truy vết yêu cầu đến thành phần, test, defect và tài liệu liên quan; xác định test cần sửa, chạy lại hoặc bổ sung. Không chỉ đổi một dòng expected trong test mà không xác minh quy tắc mới với người có thẩm quyền.

### 11.2. Truy vết hai chiều

Một ma trận truy vết đơn giản:

| Requirement ID | Test condition/test ID | Kết quả | Defect/change |
|---|---|---|---|
| REQ-PRICE-01 | TC-PRICE-001, TC-PRICE-002 | Chưa chạy | — |
| REQ-PRICE-02 (mức trần) | TC-PRICE-003, TC-PRICE-004 | Chưa chạy | — |
| REQ-SEC-01 (quyền xem đơn) | TC-SEC-001, TC-SEC-002 | Chưa chạy | — |
| REQ-PERF-01 (p95) | TC-PERF-001 | Chưa chạy | — |

**Truy vết xuôi:** từ yêu cầu biết test nào chứng minh nó. **Truy vết ngược:** từ test/defect biết nó phục vụ yêu cầu hoặc rủi ro nào. Truy vết giúp phát hiện yêu cầu chưa có bằng chứng, test không có căn cứ hoặc thay đổi làm mất phạm vi.

Một yêu cầu có test liên kết chưa chắc đã được xác minh: cần biết test đã thực sự chạy, kết quả và điều kiện có phù hợp hay không.

## 12. Tiêu chí chất lượng của một yêu cầu có thể kiểm chứng

Một yêu cầu tốt thường có các đặc điểm:

| Đặc điểm | Ý nghĩa | Câu hỏi review |
|---|---|---|
| **Rõ ràng (unambiguous)** | Chỉ có một cách hiểu phù hợp trong phạm vi áp dụng | Có từ mơ hồ, thiếu đơn vị hoặc nhiều cách diễn giải không? |
| **Đầy đủ (complete)** | Có đủ điều kiện, kết quả và ngoại lệ quan trọng | Thiếu trạng thái, lỗi, dữ liệu hoặc ràng buộc nào? |
| **Nhất quán (consistent)** | Không mâu thuẫn với yêu cầu khác | Có quy tắc nào xung đột? Nguồn nào có thẩm quyền? |
| **Khả thi (feasible)** | Có thể thực hiện với công nghệ, nguồn lực và ràng buộc thực tế | Có yêu cầu không thể đạt hoặc xung đột với ràng buộc khác? |
| **Có thể kiểm chứng (verifiable/testable)** | Có thể thu bằng chứng để kết luận đạt/không đạt | Expected result hoặc cách đo là gì? |
| **Truy vết được (traceable)** | Có nguồn, ID, chủ sở hữu và liên kết đến nhu cầu | Vì sao yêu cầu này tồn tại? Ai quyết định? |
| **Ưu tiên được (prioritized)** | Biết mức quan trọng và thứ tự xử lý | Nếu không đạt thì hậu quả gì? |
| **Nguyên tử (atomic)** | Một yêu cầu không trộn nhiều hành vi độc lập | Có thể chia thành yêu cầu nhỏ mà không mất nghĩa không? |

Không phải mọi yêu cầu đều cần con số. Một yêu cầu quyền truy cập có thể kiểm chứng bằng ma trận vai trò và kịch bản truy cập; một yêu cầu trải nghiệm có thể cần nghiên cứu với người dùng và tiêu chí quan sát. **Verifiable** nghĩa là có cách đánh giá đáng tin cậy, không phải nhất thiết có một con số duy nhất.

### 12.1. Checklist review trước khi chuyển yêu cầu sang kiểm thử

- [ ] Có ID, nguồn, chủ sở hữu, phiên bản và mức ưu tiên.
- [ ] Tác nhân, trigger và tiền điều kiện được xác định.
- [ ] Đầu vào, đơn vị, kiểu, miền giá trị và quy tắc nghiệp vụ rõ.
- [ ] Hành vi và kết quả quan sát được mô tả cụ thể.
- [ ] Trạng thái sau xử lý và các ngoại lệ quan trọng được làm rõ.
- [ ] Có acceptance criteria hoặc test oracle phù hợp.
- [ ] Ràng buộc phi chức năng có điều kiện đo và ngưỡng được phê duyệt.
- [ ] Không mâu thuẫn với yêu cầu khác; các giả định và câu hỏi mở được ghi lại.
- [ ] Có thể truy vết tới nhu cầu/rủi ro và thiết kế/test liên quan.

## 13. Từ yêu cầu đến kế hoạch kiểm thử và quyết định bao phủ

Không nên đo chất lượng chỉ bằng số lượng test case. Một kế hoạch cần cho thấy **yêu cầu nào, rủi ro nào, điều kiện nào và bằng chứng nào** đã được bao phủ.

### 13.1. Bao phủ yêu cầu

Một chỉ số tham khảo:

~~~text
Requirement coverage =
  số yêu cầu trong phạm vi có ít nhất một bằng chứng kiểm tra hợp lệ
  / tổng số yêu cầu trong phạm vi * 100%
~~~

Phải định nghĩa “bằng chứng hợp lệ” gồm những gì. Chỉ tạo test case hoặc liên kết test ID chưa đủ; test có thể chưa chạy, bị blocked hoặc dùng oracle sai.

### 13.2. Bao phủ điều kiện và rủi ro

Với REQ-PRICE-01, một test ở luồng bình thường không chứng minh các nhánh: mã hết hạn, trần giảm, làm tròn, phí giao, request lặp. Có thể lập ma trận:

| Rủi ro/điều kiện | Có test? | Có bằng chứng chạy? | Mức ưu tiên |
|---|---|---|---|
| Tính 10% sai cơ sở | Có | Chưa | Cao |
| Áp trần sai | Có | Chưa | Cao |
| Làm tròn sai | Có | Chưa | Trung bình/Cao tùy nghiệp vụ |
| Mã hết hạn vẫn áp dụng | Cần bổ sung nếu chưa có | Chưa | Cao |
| Tính giảm trùng khi retry | Cần bổ sung nếu có rủi ro tương ứng | Chưa | Theo đánh giá rủi ro |

Nhóm nên ưu tiên điều kiện có hậu quả lớn, dễ phát sinh hoặc khó phát hiện ở production. Không có tỷ lệ bao phủ duy nhất áp dụng cho mọi hệ thống; yêu cầu hợp đồng/pháp lý và tiêu chí bắt buộc luôn phải được đáp ứng.

### 13.3. Phân biệt trạng thái kết quả

- **Pass:** kết quả thực tế phù hợp expected trong điều kiện đã ghi.
- **Fail:** có sai lệch được xác nhận so với expected áp dụng.
- **Blocked:** chưa thể thực hiện/kết luận vì môi trường, dữ liệu, quyền hoặc phụ thuộc.
- **Not run:** chưa thực thi.
- **Not applicable:** yêu cầu/điều kiện không áp dụng trong phạm vi đã xác định, cần có lý do và người xác nhận khi phù hợp.

Không tính blocked/not run thành pass. Một báo cáo tốt nêu rõ test nào chưa chạy và hậu quả/rủi ro liên quan.

## 14. Những sai lầm thường gặp khi đọc yêu cầu

| Sai lầm | Hậu quả | Cách cải thiện |
|---|---|---|
| Bắt đầu viết test ngay khi đọc câu mô tả đầu tiên | Bỏ qua giả định và câu hỏi nghiệp vụ | Phân tích actor, trigger, dữ liệu, kết quả và ngoại lệ trước |
| Tự điền expected theo suy nghĩ cá nhân | Test có thể hợp logic nhưng sai chính sách | Xác nhận oracle với nguồn có thẩm quyền |
| Chỉ kiểm tra happy path | Bỏ sót biên, trạng thái, quyền và lỗi phụ thuộc | Thiết kế lớp tương đương, biên, decision table và state transition |
| Chỉ đọc yêu cầu chức năng | Bỏ qua hiệu năng, bảo mật, usability và phục hồi | Đọc cả yêu cầu phi chức năng và ràng buộc |
| Một test case cho cả yêu cầu lớn | Không biết nhánh nào đã thực sự được kiểm tra | Tách thành test condition và test case cụ thể |
| Coi test pass là sản phẩm phù hợp người dùng | Có thể đúng đặc tả nhưng sai nhu cầu | Kết hợp verification với product validation |
| Coi yêu cầu có thể kiểm thử là yêu cầu đã được test | Nhầm khả năng kiểm tra với bằng chứng thực thi | Theo dõi trạng thái test run và kết quả |
| Không cập nhật test sau khi đặc tả đổi | Expected cũ gây báo lỗi giả hoặc bỏ lỗi thật | Truy vết hai chiều và impact analysis |
| Dùng một con số bao phủ để kết luận chất lượng | Che giấu rủi ro chưa được kiểm tra | Báo cáo yêu cầu, điều kiện, rủi ro và bằng chứng |

## 15. Bài tập vận dụng

### Bài 1 – Tìm từ mơ hồ

Đọc yêu cầu: **“Hệ thống gửi thông báo nhanh chóng khi đơn hàng thay đổi trạng thái.”**

Hãy liệt kê ít nhất năm câu hỏi cần làm rõ trước khi viết test case.

**Gợi ý:** Trạng thái nào? Gửi qua kênh nào? Ai nhận? “Nhanh chóng” là bao lâu từ mốc nào? Nếu dịch vụ gửi thông báo không sẵn sàng thì retry thế nào? Có gửi trùng không? Người dùng tắt thông báo thì sao? Làm thế nào xác định đã gửi/đã nhận/đã đọc?

### Bài 2 – Viết acceptance criteria

Yêu cầu gốc: **“Người dùng có thể đổi mật khẩu.”**

Hãy viết tiêu chí cho đổi mật khẩu thành công, mật khẩu hiện tại sai và mật khẩu mới không thỏa chính sách. Chỉ rõ tiền điều kiện, hành động và kết quả.

**Gợi ý:** Given tài khoản đã đăng nhập và phiên còn hiệu lực; When người dùng nhập mật khẩu hiện tại đúng và mật khẩu mới thỏa chính sách; Then mật khẩu mới được lưu và đăng nhập sau đó dùng mật khẩu mới. Với mật khẩu hiện tại sai hoặc mật khẩu mới không đạt chính sách, hệ thống từ chối thay đổi, không cập nhật credential và trả thông báo theo contract. Chính sách mật khẩu cụ thể phải do chủ sở hữu bảo mật/nghiệp vụ xác nhận.

### Bài 3 – Phân tích giá trị biên

Quy tắc quy định mã giảm 10% tối đa 100.000đ. Hãy chọn ba giá trị tiền hàng để kiểm tra dưới, đúng và trên ngưỡng; tính expected khi phí giao là 30.000đ.

**Đáp án tham khảo:**

| Tiền hàng | Giảm giá | Tổng |
|---:|---:|---:|
| 999.990đ | 99.999đ | 929.991đ |
| 1.000.000đ | 100.000đ | 930.000đ |
| 1.000.010đ | 100.000đ | 930.010đ |

### Bài 4 – Đọc yêu cầu phi chức năng

Yêu cầu: **“API phải có độ sẵn sàng cao.”** Hãy đề xuất các thông tin cần chốt để biến thành tiêu chí có thể đánh giá.

**Gợi ý:** mục tiêu phần trăm, khoảng thời gian đo, phạm vi endpoint, định nghĩa downtime, loại lỗi được tính, cửa sổ bảo trì, nguồn giám sát, vùng triển khai, phụ thuộc bên ngoài và cách báo cáo. Các con số cần được chủ sở hữu xác nhận.

### Bài 5 – Truy vết thay đổi

Ban đầu, phí giao hàng được tính sau khi giảm giá. Sau khi phát triển, chủ sản phẩm đổi quy tắc: mã giảm giá được áp dụng cả trên phí giao hàng.

Hãy nêu những thành phần phải xem xét tác động.

**Gợi ý:** yêu cầu/quy tắc nghiệp vụ, acceptance criteria, test oracle, test data và expected, code tính giá, API/UI, tích hợp thanh toán/đơn hàng, báo cáo đã chạy, tài liệu hỗ trợ và hoàn tiền. Cần xác nhận chính sách mới trước khi sửa expected.

### Bài 6 – Phân biệt bằng chứng

Nhóm báo cáo: “Tất cả test case đã pass, vậy tính năng đáp ứng người dùng.”

Hãy nêu lý do kết luận chưa đủ và đề xuất bằng chứng bổ sung.

**Gợi ý:** test có thể chỉ đối chiếu đặc tả; cần kiểm tra đặc tả có phản ánh nhu cầu hay không. Bổ sung nghiên cứu/kiểm thử tác vụ với người dùng mục tiêu, bối cảnh thật, tiêu chí hoàn thành và phân tích phản hồi. Nêu rõ phạm vi mẫu và giới hạn suy luận.

## 16. Checklist đọc yêu cầu trước khi kiểm thử

- [ ] Tôi biết yêu cầu phục vụ **nhu cầu hoặc rủi ro nào**, ai là chủ sở hữu và phiên bản nào có hiệu lực.
- [ ] Tôi xác định được actor, trigger, tiền điều kiện và trạng thái liên quan.
- [ ] Tôi hiểu đầu vào: kiểu, đơn vị, miền, nguồn, quyền và dữ liệu biên.
- [ ] Tôi có thể mô tả hành vi và kết quả quan sát được bằng expected cụ thể.
- [ ] Tôi đã tìm điều kiện ngoại lệ, lỗi, retry, đồng thời, thời gian và chuyển trạng thái quan trọng.
- [ ] Yêu cầu phi chức năng có cách đo, điều kiện đo và ngưỡng được xác nhận.
- [ ] Tôi biết test oracle đến từ đâu và ai có thẩm quyền xác nhận khi còn mơ hồ.
- [ ] Acceptance criteria đủ rõ để chuyển thành test condition và test case.
- [ ] Mỗi test case có dữ liệu, tiền điều kiện, thao tác, expected, môi trường và bằng chứng.
- [ ] Có truy vết hai chiều giữa yêu cầu, rủi ro, test, defect và thay đổi.
- [ ] Tôi phân biệt được yêu cầu có thể kiểm thử với kết quả test thực tế và kết quả validation người dùng.

## 17. Ghi nhớ

Đọc yêu cầu dưới góc nhìn kiểm thử là **tìm ra điều kiện và hành vi có thể quan sát hoặc đo lường**, đồng thời xác định **nguồn expected result đáng tin cậy**. Một yêu cầu tốt phải rõ, đủ, nhất quán, khả thi, truy vết được và có cách đánh giá; các từ như “nhanh”, “an toàn” hay “dễ dùng” cần được chuyển thành tiêu chí phù hợp với mục đích và bối cảnh.

Hãy đi từ **nhu cầu → yêu cầu → acceptance criteria → test condition → test case → bằng chứng**, và giữ liên kết khi yêu cầu thay đổi. Test case không thay thế việc làm rõ chính sách; test pass không tự chứng minh mọi rủi ro đã được bao phủ hoặc sản phẩm đã phù hợp với người dùng.

Một bộ kiểm thử có giá trị trả lời được: **đang chứng minh yêu cầu nào, trong điều kiện nào, bằng dữ liệu và oracle nào, kết quả ra sao, phần nào chưa kiểm tra và rủi ro còn lại là gì**. Đó là nền tảng để kiểm thử có mục tiêu, có truy vết và hỗ trợ quyết định chất lượng một cách đáng tin cậy.
