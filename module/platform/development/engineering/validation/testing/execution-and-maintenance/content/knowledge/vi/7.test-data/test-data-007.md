# Ẩn danh dữ liệu nhạy cảm và bảo toàn đặc trưng cần kiểm tra

Dữ liệu kiểm thử càng gần dữ liệu thực tế thì càng dễ bộc lộ lỗi liên quan tới quy mô, quan hệ, phân phối và hành vi nghiệp vụ. Tuy nhiên, dữ liệu production có thể chứa thông tin nhận diện cá nhân, thông tin tài chính, thông tin xác thực hoặc bí mật kinh doanh. Sao chép nguyên trạng dữ liệu đó sang môi trường kiểm thử làm tăng nguy cơ truy cập trái phép, rò rỉ và sử dụng sai mục đích.

Nhóm cần biến đổi hoặc tạo dữ liệu để người kiểm thử vẫn xác minh được hành vi cần thiết mà không mang theo thông tin nhạy cảm không cần thiết. Công việc này đòi hỏi cân bằng hai mục tiêu: giảm khả năng nhận diện hoặc suy ra thông tin về cá nhân, đồng thời giữ lại các đặc trưng quan trọng cho test như quan hệ giữa bản ghi, phân phối giá trị, định dạng, trạng thái, thời gian và các trường hợp biên.

**Ẩn danh dữ liệu** không đơn giản là thay tên hoặc che một vài ký tự. Một bộ dữ liệu vẫn có thể nhận diện lại cá nhân thông qua tổ hợp thuộc tính gián tiếp, dữ liệu văn bản tự do hoặc đối chiếu với nguồn bên ngoài. Vì vậy, cần đánh giá rủi ro trên toàn bộ bộ dữ liệu và ngữ cảnh sử dụng, đồng thời xác minh rằng các đặc trưng cần kiểm tra vẫn còn nguyên ý nghĩa.

Bài học này trình bày cách phân loại dữ liệu, chọn phương pháp biến đổi, bảo toàn tính liên kết và đặc trưng thống kê, đánh giá rủi ro tái nhận diện, kiểm tra chất lượng sau biến đổi và đưa quy trình vào CI/CD.

Sau bài học, người học có thể:

- Phân biệt dữ liệu định danh trực tiếp, thuộc tính gián tiếp, dữ liệu nhạy cảm, dữ liệu giả lập và dữ liệu đã ẩn danh.
- Phân biệt ẩn danh, giả danh, che dữ liệu, mã hóa và tạo dữ liệu tổng hợp.
- Xác định đặc trưng cần bảo toàn theo mục tiêu kiểm thử.
- Chọn phương pháp biến đổi phù hợp với từng loại trường dữ liệu.
- Duy trì quan hệ giữa bảng, khóa tham chiếu, phân phối và điều kiện nghiệp vụ.
- Đánh giá nguy cơ tái nhận diện và giới hạn khả năng sử dụng dữ liệu.
- Xây dựng quy trình tạo, kiểm tra, cấp phát, làm mới và xóa dữ liệu kiểm thử.
- Thu thập bằng chứng về quyền riêng tư và độ hữu ích mà không làm lộ dữ liệu gốc.

## 1. Vì sao cần ẩn danh dữ liệu kiểm thử?

Dữ liệu thật thường chứa nhiều đặc điểm mà dữ liệu mẫu tự tạo không thể hiện ngay, chẳng hạn lịch sử giao dịch dài, nhiều trạng thái hiếm, quan hệ giữa tài khoản và đơn hàng, giá trị thiếu hoặc phân phối không đồng đều. Dữ liệu đó hữu ích cho kiểm thử, nhưng giá trị nghiệp vụ không làm giảm nghĩa vụ bảo vệ thông tin.

Một bộ dữ liệu production có thể chứa:

- Họ tên, số điện thoại, email, địa chỉ và mã định danh cá nhân.
- Tài khoản, mã khách hàng, số thẻ, thông tin thanh toán hoặc lịch sử giao dịch.
- Ngày sinh, vị trí, thông tin sức khỏe hoặc thuộc tính nhạy cảm khác.
- Nội dung trao đổi, ghi chú hỗ trợ, tệp đính kèm và văn bản tự do.
- Token, mật khẩu, API key, cookie hoặc thông tin xác thực.
- Thông tin nội bộ như giá hợp đồng, chính sách chiết khấu hoặc dữ liệu vận hành.

Rủi ro không chỉ nằm ở trường có tên rõ ràng như `email`. Một tổ hợp ngày sinh, mã bưu chính, nghề nghiệp và thời điểm giao dịch có thể đủ để khoanh vùng một người. Một ghi chú hỗ trợ tưởng như không quan trọng có thể chứa tên, số điện thoại hoặc chi tiết sự việc.

Ẩn danh và tạo dữ liệu tổng hợp giúp nhóm giảm lượng thông tin nhạy cảm trong môi trường kiểm thử. Tuy nhiên, phương pháp phải phù hợp với mục tiêu. Nếu test cần kiểm tra định dạng email, có thể tạo email tổng hợp đúng cú pháp. Nếu test cần xác nhận quan hệ khách hàng - đơn hàng, cần giữ quan hệ tham chiếu. Nếu test cần kiểm tra độ tuổi ở biên, có thể tạo ngày sinh tổng hợp từ quy tắc thay vì sao chép ngày sinh thật.

### 1.1. Lợi ích vận hành

- Giảm khả năng dữ liệu kiểm thử bị dùng để nhận diện hoặc liên hệ với cá nhân thật.
- Cho phép nhiều nhóm sử dụng dữ liệu nhất quán mà không cần quyền truy cập dữ liệu production.
- Giảm rủi ro khi lưu log, ảnh chụp, báo cáo, artifact CI hoặc bản sao cơ sở dữ liệu.
- Tạo dữ liệu ổn định và tái lập cho kiểm thử hồi quy.
- Cho phép bổ sung trường hợp biên và trạng thái hiếm có kiểm soát.
- Hạn chế việc dùng dữ liệu production cho mục đích ngoài phạm vi ban đầu.

### 1.2. Nguyên tắc giảm thiểu dữ liệu

Trước khi biến đổi dữ liệu, hãy hỏi liệu test có thực sự cần trường đó hay không. Nếu không cần, loại bỏ trường khỏi bản sao kiểm thử thay vì giữ lại rồi che một phần. Nếu chỉ cần biết người dùng có đủ tuổi hay không, test có thể dùng thuộc tính `age_band` hoặc một ngày sinh tổng hợp; không cần giữ ngày sinh thật.

Áp dụng các nguyên tắc:

1. Chỉ lấy các trường và bản ghi cần cho mục tiêu kiểm thử.
2. Ưu tiên dữ liệu tổng hợp nếu dữ liệu thật không tạo thêm giá trị kiểm thử.
3. Biến đổi trong vùng xử lý được kiểm soát, giới hạn người có quyền truy cập dữ liệu gốc.
4. Kiểm tra đầu ra trước khi cấp phát sang môi trường kiểm thử.
5. Không để dữ liệu gốc xuất hiện trong log, file tạm, artifact hoặc báo cáo.
6. Đặt thời hạn lưu và quy trình xóa dữ liệu kiểm thử.

## 2. Phân loại dữ liệu và mức độ nhận diện

Cần lập danh mục dữ liệu trước khi chọn kỹ thuật. Cùng một phương pháp có thể phù hợp với một trường nhưng không phù hợp với trường khác.

### 2.1. Định danh trực tiếp

Định danh trực tiếp là trường có thể nhận diện một cá nhân hoặc tài khoản một cách rõ ràng, ví dụ:

- Họ tên đầy đủ.
- Email và số điện thoại.
- Số giấy tờ định danh.
- Mã tài khoản có thể tra cứu ngược về người dùng.
- Địa chỉ nhà cụ thể.
- Số tài khoản hoặc số thẻ thanh toán.

Các trường này thường cần loại bỏ, thay thế bằng giá trị tổng hợp hoặc token không thể tra cứu từ môi trường kiểm thử. Chỉ che một phần có thể không đủ nếu phần còn lại vẫn duy nhất hoặc có thể đối chiếu.

### 2.2. Thuộc tính gián tiếp (quasi-identifiers)

Thuộc tính gián tiếp không nhất thiết nhận diện một người khi đứng riêng lẻ, nhưng khi kết hợp có thể làm giảm mạnh tập người phù hợp. Ví dụ:

- Ngày sinh hoặc nhóm tuổi.
- Khu vực, mã bưu chính hoặc địa chỉ đã rút gọn.
- Nghề nghiệp, ngành làm việc hoặc tổ chức.
- Giới tính, ngôn ngữ hoặc nhóm dân số.
- Thời điểm giao dịch và giá trị giao dịch.
- Thiết bị, trình duyệt hoặc mẫu hành vi hiếm.

Các trường này cần được đánh giá theo tổ hợp và ngữ cảnh. Chuyển ngày sinh thành năm sinh có thể giảm độ chi tiết nhưng chưa chắc đủ nếu kết hợp với khu vực nhỏ và nghề nghiệp hiếm.

### 2.3. Thuộc tính nhạy cảm

Thuộc tính nhạy cảm có thể gây tác động nếu bị tiết lộ, dù không trực tiếp nhận diện người sở hữu:

- Thông tin sức khỏe hoặc hồ sơ điều trị.
- Thu nhập, nợ, lịch sử tín dụng và giao dịch.
- Tình trạng pháp lý hoặc thông tin gia đình.
- Nội dung hỗ trợ khách hàng và khiếu nại.
- Bí mật thương mại hoặc dữ liệu hợp đồng.

Cần xem xét cả khả năng liên kết. Một bộ dữ liệu không có tên nhưng giữ nguyên một thuộc tính nhạy cảm gắn với một tổ hợp quasi-identifier hiếm vẫn có thể tiết lộ thông tin về cá nhân.

### 2.4. Phân loại theo hành động xử lý

| Nhóm trường | Ví dụ | Hướng xử lý thường cân nhắc |
|---|---|---|
| Định danh trực tiếp | Email, số điện thoại, số giấy tờ | Loại bỏ, thay bằng dữ liệu tổng hợp hoặc token |
| Định danh nội bộ | Customer ID, account ID | Token hóa nhất quán trong phạm vi cần liên kết |
| Thuộc tính gián tiếp | Ngày sinh, khu vực, nghề nghiệp | Tổng quát hóa, dịch chuyển, phân nhóm hoặc tổng hợp |
| Thuộc tính nhạy cảm | Bệnh án, thu nhập, nội dung giao dịch | Loại bỏ hoặc tạo dữ liệu tổng hợp; đánh giá nguy cơ liên kết |
| Thuộc tính nghiệp vụ | Trạng thái đơn, loại sản phẩm, số lượng | Giữ hoặc biến đổi theo yêu cầu test và mức nhạy cảm |
| Bí mật kỹ thuật | Token, mật khẩu, API key | Không sao chép; cấp credential riêng cho môi trường test |
| Văn bản tự do | Ghi chú, nội dung chat, mô tả | Loại bỏ, tạo mới hoặc xử lý bằng quy trình phát hiện và rà soát riêng |

Danh mục này chỉ là điểm khởi đầu. Phân loại cuối cùng cần dựa vào dữ liệu thực tế, chính sách tổ chức và yêu cầu pháp lý áp dụng.

## 3. Phân biệt ẩn danh, giả danh và các kỹ thuật bảo vệ dữ liệu

Các thuật ngữ thường được dùng lẫn nhau nhưng mức bảo vệ và khả năng sử dụng khác nhau.

| Kỹ thuật | Mô tả | Có thể liên kết lại không? | Lưu ý |
|---|---|---|---|
| Anonymization (ẩn danh) | Biến đổi để cá nhân không còn có thể được nhận diện bằng phương tiện hợp lý trong ngữ cảnh đánh giá | Không nên còn đường liên kết hợp lý tới cá nhân | Cần đánh giá nguy cơ tái nhận diện trên toàn bộ dữ liệu và nguồn đối chiếu |
| Pseudonymization (giả danh) | Thay định danh bằng mã khác, giữ khả năng liên kết bằng khóa hoặc bảng ánh xạ riêng | Có, nếu có thông tin bổ sung hoặc khóa | Dữ liệu vẫn cần được bảo vệ như dữ liệu có thể liên kết với cá nhân |
| Masking (che dữ liệu) | Ẩn một phần hoặc thay một số ký tự | Thường có thể, tùy phần còn lại | Chủ yếu phù hợp hiển thị hạn chế; không tự động làm dữ liệu an toàn |
| Tokenization (token hóa) | Thay giá trị bằng token, có thể dùng bảng ánh xạ hoặc thuật toán có khóa | Có thể, tùy cách quản lý token | Phải bảo vệ kho token hoặc khóa |
| Encryption (mã hóa) | Chuyển dữ liệu thành dạng không đọc được nếu không có khóa giải mã | Có, với người có khóa | Mã hóa không phải ẩn danh |
| Synthetic data (dữ liệu tổng hợp) | Tạo dữ liệu mới theo schema, quy tắc hoặc đặc trưng cần thiết | Không nên bắt nguồn từ bản ghi cá nhân cụ thể | Cần kiểm tra dữ liệu tổng hợp không sao chép hoặc ghi nhớ mẫu nhạy cảm |

**Ẩn danh** là kết quả cần đánh giá; **giả danh** là một biện pháp giảm khả năng nhận diện trực tiếp nhưng vẫn giữ khả năng liên kết. Không nên gọi một bộ dữ liệu là đã ẩn danh chỉ vì đã thay tên bằng mã.

Mã hóa bảo vệ dữ liệu khi lưu hoặc truyền, nhưng người có quyền giải mã vẫn có thể đọc dữ liệu gốc. Masking có thể phù hợp cho màn hình demo hoặc log, nhưng nếu dữ liệu đầy đủ vẫn tồn tại ở phía sau thì nó không giải quyết rủi ro của bản sao.

## 4. Xác định đặc trưng cần bảo toàn

Không thể biến đổi dữ liệu đúng cách nếu chưa biết test cần kiểm tra điều gì. Trước khi chọn phương pháp, hãy lập bản đồ giữa yêu cầu kiểm thử và đặc trưng dữ liệu cần giữ.

### 4.1. Các loại đặc trưng

| Đặc trưng | Ý nghĩa | Ví dụ kiểm thử |
|---|---|---|
| Cấu trúc (structural) | Schema, kiểu, độ dài, định dạng, trường bắt buộc | API từ chối email sai định dạng |
| Quan hệ (relational) | Khóa chính, khóa ngoại, quan hệ một-nhiều | Một khách hàng có nhiều đơn hàng |
| Nghiệp vụ (semantic) | Trạng thái và quy tắc miền nghiệp vụ | Đơn đã hoàn tất không được sửa địa chỉ giao hàng |
| Thống kê (statistical) | Phân phối, tần suất, độ lệch, cardinality | Báo cáo phân nhóm doanh thu |
| Thời gian (temporal) | Thứ tự, khoảng cách, chuỗi sự kiện | Đơn được tạo trước thanh toán và giao hàng |
| Biên và ngoại lệ | Giá trị tối thiểu, tối đa, null, trạng thái hiếm | Phí bằng 0, số lượng lớn nhất |
| Tính duy nhất | Mức độ trùng lặp hoặc duy nhất của trường | Kiểm tra email không trùng trong cùng tenant |
| Phân quyền | Quan hệ giữa vai trò và khả năng truy cập | Người dùng chỉ xem dữ liệu thuộc tenant của mình |

Một phép biến đổi có thể bảo toàn một đặc trưng nhưng phá hủy đặc trưng khác. Ví dụ, làm tròn mọi số tiền đến hàng nghìn giúp giảm độ chi tiết nhưng có thể phá test làm tròn thuế hoặc đối soát chính xác. Dịch chuyển tất cả ngày tháng cùng một khoảng có thể bảo toàn thứ tự và khoảng cách, nhưng không bảo toàn ngày lễ hoặc ngày cuối tháng.

### 4.2. Lập ma trận mục tiêu - đặc trưng

Với mỗi test suite, ghi rõ:

- Yêu cầu hoặc rủi ro cần xác minh.
- Trường dữ liệu liên quan.
- Đặc trưng bắt buộc phải giữ.
- Đặc trưng có thể làm tổng quát hoặc loại bỏ.
- Sai số hoặc giới hạn được chấp nhận.
- Phương pháp biến đổi dự kiến.
- Kiểm tra xác nhận sau biến đổi.

Ví dụ:

| Mục tiêu test | Đặc trưng phải giữ | Có thể biến đổi |
|---|---|---|
| Kiểm tra tổng tiền đơn hàng | Số lượng, đơn giá, giảm giá, quan hệ tổng | Thông tin khách hàng và địa chỉ |
| Kiểm tra phân quyền tenant | Quan hệ tenant-user-resource và vai trò | Tên, email, thông tin liên hệ |
| Kiểm tra nhắc lịch | Thứ tự sự kiện và khoảng cách thời gian | Ngày lịch cụ thể bằng date shift nhất quán |
| Kiểm tra báo cáo doanh thu | Phân phối và nhóm phân loại cần thiết | Định danh giao dịch và khách hàng |
| Kiểm tra giới hạn độ tuổi | Giá trị sát biên và kết quả phân loại | Ngày sinh thật bằng ngày tổng hợp |

## 5. Chọn kỹ thuật biến đổi phù hợp

Không có một phép biến đổi dùng được cho mọi trường. Hãy chọn theo mức nhạy cảm, yêu cầu liên kết, độ chính xác cần thiết và nguy cơ tái nhận diện.

### 5.1. Loại bỏ trường (suppression)

Loại bỏ trường không cần thiết khỏi bản sao kiểm thử. Đây thường là lựa chọn đơn giản và hiệu quả nhất khi trường không đóng góp vào mục tiêu test.

Ví dụ, nếu test chỉ cần xác nhận trạng thái giao hàng, có thể bỏ email, số điện thoại và ghi chú cá nhân của khách hàng. Nếu cần kiểm tra việc gửi thông báo, tạo địa chỉ email tổng hợp thuộc miền test được kiểm soát thay vì giữ email thật.

Cần kiểm tra phụ thuộc trước khi xóa trường. Một trường có thể không hiển thị trong giao diện nhưng vẫn được dùng trong join, audit hoặc quy tắc nghiệp vụ.

### 5.2. Thay thế bằng giá trị tổng hợp (substitution)

Thay giá trị thật bằng giá trị giả lập đúng schema và ngữ cảnh. Ví dụ:

- Tên người dùng được thay bằng tên tổng hợp.
- Email được tạo từ mã case trong miền không gửi thư thật.
- Số điện thoại dùng dải số dành cho kiểm thử theo quy định của hệ thống.
- Địa chỉ được tạo từ bộ địa chỉ test đã được kiểm soát.

Không nên dùng giá trị tùy tiện nếu ứng dụng kiểm tra định dạng, checksum, mã vùng hoặc tính duy nhất. Dữ liệu thay thế cần hợp lệ về cấu trúc nhưng không trỏ tới người hoặc tài khoản thật.

### 5.3. Token hóa và giả danh ổn định

Token hóa thay một định danh bằng token để giữ quan hệ giữa nhiều bảng. Ví dụ, cùng một customer ID xuất hiện trong bảng khách hàng, đơn hàng và hỗ trợ cần được thay bằng cùng một token trong phạm vi bộ dữ liệu.

Có thể dùng bảng ánh xạ được kiểm soát hoặc token xác định bằng thuật toán có khóa. Ví dụ minh họa dưới đây dùng HMAC để tạo token ổn định:

~~~python
import hashlib
import hmac
import os

def stable_test_token(namespace: str, source_id: str) -> str:
    key = os.environ["TEST_TOKEN_KEY"].encode("utf-8")
    message = f"{namespace}:{source_id}".encode("utf-8")
    digest = hmac.new(key, message, hashlib.sha256).hexdigest()
    return f"tok_{digest}"
~~~

Đây là **giả danh**, không phải ẩn danh tuyệt đối. Token ổn định vẫn cho phép liên kết các bản ghi của cùng một nguồn ID. Khóa phải được cấp từ secret manager, giới hạn quyền truy cập và không ghi vào log. Nên dùng namespace riêng cho từng mục đích hoặc bộ dữ liệu nếu không cần liên kết chéo giữa các đợt. Không dùng hash không khóa cho định danh có miền giá trị nhỏ hoặc dễ đoán.

Nếu dùng bảng ánh xạ token, bảo vệ bảng đó riêng với dữ liệu kiểm thử và giới hạn người có quyền tra cứu. Nếu mục tiêu là dữ liệu không thể liên kết lại, không chuyển bảng ánh xạ hoặc khóa tái nhận diện sang môi trường kiểm thử.

### 5.4. Tổng quát hóa (generalization)

Giảm độ chi tiết của giá trị để khó nhận diện hơn nhưng vẫn giữ nhóm thông tin cần cho test.

Ví dụ:

| Giá trị ban đầu minh họa | Tổng quát hóa | Mục tiêu còn giữ |
|---|---|---|
| Ngày sinh cụ thể | Nhóm tuổi 30-39 | Kiểm tra phân nhóm tuổi |
| Địa chỉ đầy đủ | Quận hoặc vùng rộng | Kiểm tra phân phối theo khu vực |
| Thu nhập chính xác | Khoảng thu nhập | Kiểm tra điều kiện theo ngưỡng |
| Thời điểm chính xác | Ngày hoặc tuần | Kiểm tra báo cáo theo kỳ |

Tổng quát hóa làm mất độ chính xác. Không dùng nhóm tuổi thay ngày sinh nếu test cần xác nhận tính toán tuổi tại một ngày tham chiếu hoặc hành vi đúng ở ranh giới sinh nhật.

### 5.5. Dịch chuyển ngày giờ (date shifting)

Có thể cộng hoặc trừ một khoảng thời gian để giữ thứ tự và khoảng cách giữa các sự kiện mà không giữ ngày thật. Khi các bảng liên quan cùng sử dụng một mốc thời gian, cần áp dụng phép dịch chuyển nhất quán cho các bản ghi thuộc cùng một thực thể hoặc bộ dữ liệu.

Ví dụ, nếu đơn hàng được tạo trước thanh toán 20 phút và giao hàng sau thanh toán 2 ngày, date shift đồng nhất có thể giữ các khoảng cách đó. Tuy nhiên, cần xem xét:

- Múi giờ và chuyển đổi daylight saving nếu hệ thống có dùng.
- Ngày cuối tháng, năm nhuận và quy tắc lịch.
- Ngày lễ hoặc giờ làm việc có ảnh hưởng nghiệp vụ.
- Thời hạn, tuổi tại thời điểm giao dịch và điều kiện hết hạn.
- Quan hệ thời gian giữa nhiều thực thể.

Nếu test phụ thuộc vào ngày lễ hoặc cuối tháng, hãy tạo lịch tổng hợp phù hợp thay vì dịch chuyển mù quáng.

### 5.6. Biến đổi số và nhiễu (perturbation)

Có thể làm tròn, dịch chuyển hoặc thêm nhiễu vào một số giá trị để giảm khả năng khớp với bản ghi gốc. Nhưng những phép biến đổi này có thể phá quan hệ nghiệp vụ.

Ví dụ, thêm nhiễu độc lập vào số lượng, đơn giá và tổng tiền có thể làm sai đẳng thức:

`total = quantity × unit_price - discount`

Nếu test xác minh phép tính, hãy tạo bộ dữ liệu tổng hợp sao cho các quan hệ được tính lại chính xác. Nếu test chỉ cần dữ liệu phân phối để kiểm tra báo cáo, có thể dùng phương pháp bảo toàn phân phối với ngưỡng sai số được định nghĩa trước.

Không thêm nhiễu tùy tiện vào dữ liệu chỉ để làm nó trông khác. Mỗi phép biến đổi cần có mục tiêu, giới hạn và kiểm tra chất lượng.

### 5.7. Tạo dữ liệu tổng hợp (synthetic data)

Dữ liệu tổng hợp được tạo mới từ schema, quy tắc nghiệp vụ, phân phối hoặc mô hình. Đây thường là lựa chọn tốt khi cần dữ liệu kiểm thử có thể kiểm soát mà không cần sao chép từng bản ghi production.

Có thể tạo dữ liệu theo:

- Schema và kiểu dữ liệu.
- Quy tắc hợp lệ và ràng buộc giữa các trường.
- Phân phối hoặc tỷ lệ trạng thái đã được xác định.
- Các trường hợp biên và lỗi có chủ đích.
- Quan hệ khóa chính/khóa ngoại.
- Chuỗi sự kiện theo thời gian.
- Các kịch bản hiếm nhưng quan trọng.

Dữ liệu tổng hợp cũng cần đánh giá. Nếu mô hình sinh dữ liệu được huấn luyện trên dữ liệu nhạy cảm, nó có thể ghi nhớ hoặc tái tạo một số bản ghi. Không mặc định mọi dữ liệu được gọi là synthetic đều an toàn; cần xem nguồn, phương pháp tạo và nguy cơ sao chép mẫu.

### 5.8. Chọn phương pháp theo mục tiêu

| Mục tiêu | Phương pháp thường phù hợp | Điều cần xác minh |
|---|---|---|
| Không cần trường định danh | Suppression | Không phá quan hệ hoặc điều kiện cần test |
| Cần định dạng hợp lệ nhưng không cần giá trị thật | Substitution hoặc synthetic | Format, uniqueness và miền test |
| Cần giữ liên kết giữa bảng | Tokenization hoặc mapping | Tính nhất quán, phạm vi liên kết và bảo vệ khóa |
| Cần giảm độ chi tiết | Generalization | Rủi ro tái nhận diện và độ hữu ích còn lại |
| Cần giữ thứ tự thời gian | Date shifting có kiểm soát | Khoảng cách, múi giờ và ranh giới lịch |
| Cần kiểm tra thống kê | Synthetic hoặc perturbation được kiểm soát | Phân phối, tương quan và sai số |
| Cần kiểm tra biên chính xác | Synthetic theo quy tắc | Expected result và các ràng buộc nghiệp vụ |

## 6. Bảo toàn quan hệ và tính toàn vẹn dữ liệu

Một bộ dữ liệu có thể đã loại bỏ thông tin nhận diện nhưng vẫn không dùng được nếu các quan hệ bị phá vỡ.

### 6.1. Khóa chính và khóa ngoại

Nếu customer ID được token hóa, mọi bảng tham chiếu tới customer đó cần dùng cùng token. Nếu mỗi bảng tạo token riêng, quan hệ một-nhiều sẽ bị đứt và các test join có thể thất bại.

Ví dụ:

| Bảng | ID nguồn | Token dùng trong test |
|---|---|---|
| customer | C-1001 | tok-customer-A |
| order | C-1001 | tok-customer-A |
| support_case | C-1001 | tok-customer-A |

Không cần token của các thực thể khác loại giống nhau. Có thể dùng namespace riêng như customer, order hoặc tenant để tránh va chạm giữa các miền ID.

### 6.2. Ràng buộc nghiệp vụ

Sau biến đổi, cần xác nhận các quan hệ như:

- Tổng tiền bằng tổng các dòng hàng sau giảm giá và thuế theo quy tắc.
- Ngày thanh toán không trước ngày tạo đơn nếu nghiệp vụ không cho phép.
- Số lượng tồn kho không âm nếu đó là invariant.
- Một giao dịch chỉ thuộc một đơn hàng theo mô hình dữ liệu.
- Vai trò và quyền truy cập vẫn khớp với tenant.
- Trạng thái chuyển tiếp tuân thủ state machine.

Nếu biến đổi độc lập từng cột, các quan hệ này dễ bị phá. Hãy biến đổi theo nhóm trường liên quan hoặc tạo lại bản ghi từ quy tắc nghiệp vụ.

### 6.3. Giữ tính duy nhất và phân phối

Một số test cần dữ liệu có trường duy nhất, ví dụ email, mã đơn hoặc external reference. Nếu thay mọi email bằng cùng một địa chỉ mẫu, test uniqueness sẽ thất bại vì dữ liệu tạo ra không hợp lệ.

Có thể tạo giá trị tổng hợp duy nhất theo Case ID hoặc thực thể. Đồng thời, nếu mục tiêu test là báo cáo thống kê, cần kiểm tra phân phối sau biến đổi: tỷ lệ trạng thái, số lượng bản ghi theo nhóm, giá trị cực trị và tương quan cần thiết.

Không phải lúc nào cũng cần giữ nguyên toàn bộ phân phối production. Chỉ giữ các đặc trưng có liên quan đến mục tiêu kiểm thử, và ghi rõ sai số được chấp nhận.

## 7. Đánh giá nguy cơ tái nhận diện

Ẩn danh không phải một thao tác kỹ thuật đơn lẻ. Cần đánh giá khả năng một người có thể được nhận diện lại từ bộ dữ liệu kết hợp với thông tin khác mà người sử dụng có thể tiếp cận.

### 7.1. Liên kết với dữ liệu bên ngoài

Một bản ghi không có tên vẫn có thể độc nhất nếu có ngày sinh, khu vực nhỏ và thời điểm giao dịch hiếm. Người có quyền truy cập dữ liệu công khai hoặc dữ liệu nội bộ khác có thể đối chiếu và suy ra danh tính.

Đánh giá cần xem xét:

- Các quasi-identifier xuất hiện đồng thời.
- Mức độ hiếm của tổ hợp thuộc tính.
- Khả năng liên kết với dữ liệu công khai hoặc nguồn nội bộ khác.
- Phạm vi người có quyền truy cập.
- Mục đích sử dụng và thời gian lưu dữ liệu.
- Khả năng suy ra thuộc tính nhạy cảm ngay cả khi danh tính chưa rõ.

### 7.2. K-anonymity và giới hạn

K-anonymity là một cách đánh giá trong đó mỗi tổ hợp quasi-identifier xuất hiện ở ít nhất k bản ghi trong tập dữ liệu. Ví dụ, nếu k = 5, mỗi tổ hợp thuộc tính gián tiếp được chia sẻ bởi ít nhất năm bản ghi.

Khái niệm này giúp giảm khả năng một bản ghi bị phân biệt chỉ từ quasi-identifiers, nhưng không bảo đảm mọi thông tin đều được bảo vệ. Nếu tất cả bản ghi trong một nhóm đều có cùng thuộc tính nhạy cảm, người xem vẫn có thể suy ra thuộc tính đó. K-anonymity cũng không giải quyết đầy đủ việc liên kết với nguồn dữ liệu khác hoặc rủi ro theo thời gian.

L-diversity và t-closeness là các hướng mở rộng nhằm xem xét sự đa dạng hoặc phân phối thuộc tính nhạy cảm trong các nhóm. Chúng có thể hữu ích với phân tích dữ liệu, nhưng không thay thế đánh giá rủi ro tổng thể hoặc kiểm soát truy cập.

Không nên tuyên bố một bộ dữ liệu an toàn chỉ vì đạt một ngưỡng k. Cần xem xét mục đích, nguồn đối chiếu, loại dữ liệu và khả năng của người sử dụng.

### 7.3. Kiểm tra dữ liệu hiếm và duy nhất

Sau biến đổi, tìm các tổ hợp hiếm có thể làm lộ một cá nhân hoặc bản ghi. Kiểm tra số lượng bản ghi theo nhóm thuộc tính, các giá trị đơn nhất, chuỗi văn bản hiếm và các trường có độ chi tiết cao.

Nếu test cần một trường hợp hiếm, hãy cân nhắc tạo mới trường hợp đó bằng dữ liệu tổng hợp. Không nhất thiết giữ lại một bản ghi production hiếm để kiểm thử đúng hành vi hiếm.

### 7.4. Kiểm soát khả năng liên kết

Ngay cả khi token không thể tra ngược trực tiếp, token ổn định giữa nhiều bộ dữ liệu có thể cho phép liên kết hoạt động của cùng một thực thể. Chỉ duy trì liên kết khi mục tiêu kiểm thử cần nó. Nếu không cần liên kết xuyên bộ dữ liệu, sử dụng namespace hoặc khóa riêng cho từng bộ dữ liệu và tránh tái sử dụng token.

## 8. Quy trình tạo bộ dữ liệu kiểm thử an toàn

Một quy trình có kiểm soát giúp bảo đảm dữ liệu gốc không bị phát tán và dữ liệu sau biến đổi vẫn phù hợp với mục tiêu.

~~~mermaid
flowchart TD
    A[Xác định mục tiêu và trường dữ liệu cần thiết] --> B[Phân loại dữ liệu và đánh giá rủi ro]
    B --> C{Có cần dữ liệu nguồn thật?}
    C -->|Không| D[Tạo dữ liệu tổng hợp]
    C -->|Có| E[Phê duyệt nguồn và giới hạn phạm vi]
    E --> F[Trích xuất tối thiểu vào vùng xử lý kiểm soát]
    F --> G[Biến đổi, token hóa hoặc tổng quát hóa]
    D --> H[Kiểm tra quyền riêng tư và tính hữu ích]
    G --> H
    H --> I{Đạt tiêu chí?}
    I -->|Không| J[Điều chỉnh phương pháp và kiểm tra lại]
    J --> H
    I -->|Có| K[Phát hành bộ dữ liệu cho môi trường test]
    K --> L[Theo dõi, hết hạn và xóa an toàn]
~~~

### Bước 1: Xác định mục tiêu kiểm thử

Ghi rõ test cần kiểm tra điều gì, trường nào thực sự cần thiết và đặc trưng nào phải giữ. Tránh trích xuất toàn bộ bảng chỉ vì thuận tiện.

### Bước 2: Phân loại và đánh giá nguồn

Xác định trường định danh trực tiếp, quasi-identifier, thuộc tính nhạy cảm, bí mật kỹ thuật và thuộc tính nghiệp vụ. Xác định nguồn dữ liệu, chủ sở hữu, quyền sử dụng và phạm vi được phê duyệt.

### Bước 3: Chọn dữ liệu tổng hợp hay biến đổi dữ liệu nguồn

Ưu tiên synthetic data khi có thể mô tả bằng schema và quy tắc. Chỉ dùng dữ liệu nguồn thật khi nó tạo thêm giá trị cần thiết mà dữ liệu tổng hợp chưa đáp ứng, và đã có phê duyệt cùng biện pháp bảo vệ phù hợp.

### Bước 4: Trích xuất tối thiểu và biến đổi trong vùng kiểm soát

Giới hạn trường, bản ghi, thời gian và người có quyền truy cập. Biến đổi trước khi chuyển dữ liệu sang môi trường test. Không để bản sao thô trong thư mục chia sẻ, log, artifact hoặc máy cá nhân.

### Bước 5: Kiểm tra quyền riêng tư và tính hữu ích

Chạy các kiểm tra về trường nhạy cảm còn sót, nguy cơ liên kết, dữ liệu duy nhất, tính toàn vẹn, phân phối và các đặc trưng nghiệp vụ. Kết quả cần có tiêu chí pass/fail rõ.

### Bước 6: Cấp phát có kiểm soát

Gắn bộ dữ liệu với phiên bản, mục đích, owner và thời hạn. Cấp quyền tối thiểu cho nhóm hoặc pipeline cần sử dụng.

### Bước 7: Làm mới và xóa

Làm mới theo lịch hoặc khi schema thay đổi. Khi hết mục đích sử dụng, xóa dữ liệu và bản sao liên quan theo chính sách lưu trữ, bao gồm artifact, cache và file tạm trong phạm vi kiểm soát.

## 9. Ví dụ: ẩn danh bộ dữ liệu khách hàng và đơn hàng

Giả sử nhóm cần kiểm thử báo cáo đơn hàng, phân quyền theo tenant và tính tổng tiền. Dữ liệu nguồn có các bảng customer, order và order_item.

### 9.1. Mục tiêu và đặc trưng cần giữ

| Mục tiêu | Trường hoặc quan hệ cần giữ |
|---|---|
| Kiểm thử báo cáo | Ngày giao dịch theo kỳ, trạng thái, số lượng, tổng tiền và nhóm sản phẩm |
| Kiểm thử phân quyền | Quan hệ tenant-customer-order và vai trò |
| Kiểm thử tính tiền | Số lượng, đơn giá, giảm giá, thuế và tổng tiền |
| Kiểm thử uniqueness | Email test phải duy nhất trong phạm vi tenant |
| Bảo vệ thông tin | Không giữ tên, email, số điện thoại hoặc địa chỉ thật |

### 9.2. Dữ liệu nguồn minh họa

| customer_id | Tên | Email | Khu vực | tenant_id |
|---|---|---|---|---|
| C-1001 | Nguyễn An | an@example.invalid | Khu vực A | T-01 |
| C-1002 | Trần Bình | binh@example.invalid | Khu vực B | T-01 |

Các giá trị trong bảng chỉ là dữ liệu minh họa. Khi xử lý dữ liệu thực tế, không đưa giá trị định danh gốc vào báo cáo hoặc tài liệu kiểm thử.

### 9.3. Phương án biến đổi

- Thay customer_id bằng token ổn định trong phạm vi bộ dữ liệu.
- Tạo tên và email tổng hợp; email dùng miền test không gửi thư ra ngoài.
- Tổng quát hóa khu vực theo cấp đủ rộng cho báo cáo.
- Thay tenant ID bằng token nhưng giữ quan hệ giữa tenant, customer và order.
- Giữ số lượng, đơn giá và quy tắc giảm giá nếu cần kiểm tra phép tính; nếu các giá trị này nhạy cảm, tạo bộ số tổng hợp thỏa cùng các điều kiện.
- Dịch chuyển ngày giao dịch nhất quán nếu cần giữ thứ tự và khoảng cách.
- Tạo lại các ghi chú văn bản tự do thay vì chỉ thay tên trong nội dung cũ.

### 9.4. Kết quả sau biến đổi

| customer_token | Tên tổng hợp | Email test | Khu vực | tenant_token |
|---|---|---|---|---|
| tok-customer-A | Khách hàng 001 | customer-001@test.invalid | Vùng 1 | tok-tenant-01 |
| tok-customer-B | Khách hàng 002 | customer-002@test.invalid | Vùng 2 | tok-tenant-01 |

Các token được tạo theo quy tắc nhất quán để bảng order có thể tham chiếu cùng customer. Dữ liệu sau biến đổi vẫn cần được kiểm tra về uniqueness, referential integrity và khả năng tái nhận diện; bảng minh họa không tự chứng minh rằng dữ liệu đã ẩn danh.

### 9.5. Xác minh sau biến đổi

- Không còn tên, email, số điện thoại hoặc địa chỉ nguồn.
- Không còn ghi chú tự do chứa định danh hoặc bí mật.
- Các khóa ngoại vẫn tham chiếu đúng.
- Tổng tiền và quan hệ dòng hàng vẫn hợp lệ.
- Tenant isolation vẫn được kiểm tra đúng.
- Phân phối trạng thái đơn và số lượng bản ghi nằm trong ngưỡng đã định nghĩa.
- Dữ liệu hiếm có thể nhận diện đã được loại bỏ hoặc tạo lại.
- Bộ dữ liệu có version, owner, mục đích và thời hạn.

## 10. Kiểm tra chất lượng dữ liệu sau biến đổi

Không nên cấp phát dữ liệu chỉ vì job masking chạy thành công. Cần hai nhóm kiểm tra độc lập: quyền riêng tư và tính hữu ích cho test.

### 10.1. Kiểm tra quyền riêng tư

| Kiểm tra | Câu hỏi |
|---|---|
| Direct identifier scan | Còn tên, email, số điện thoại, mã định danh hoặc địa chỉ nguồn không? |
| Secret scan | Có token, mật khẩu, API key hoặc credential không? |
| Free-text review | Ghi chú, mô tả và tệp đính kèm có chứa thông tin nhận diện không? |
| Quasi-identifier analysis | Có tổ hợp thuộc tính quá hiếm hoặc duy nhất không? |
| Linkability assessment | Có thể nối với nguồn khác để nhận diện cá nhân không? |
| Token scope review | Token có bị tái sử dụng giữa các bộ dữ liệu không cần liên kết không? |
| Access review | Ai có thể đọc dữ liệu, mapping và khóa biến đổi? |
| Retention review | Dữ liệu và bản sao có thời hạn xóa rõ không? |

Quét tự động giúp phát hiện mẫu phổ biến nhưng không thay thế review theo ngữ cảnh. Ví dụ, một số điện thoại có thể được viết bằng nhiều định dạng; tên người có thể xuất hiện trong văn bản tự do; một mã khách hàng có thể không khớp regex nhưng vẫn tra cứu được trong hệ thống nội bộ.

### 10.2. Kiểm tra tính hữu ích

| Đặc trưng | Cách xác minh |
|---|---|
| Schema | Kiểu, trường bắt buộc, độ dài và miền giá trị đúng |
| Referential integrity | Không có khóa ngoại mồ côi ngoài trường hợp test có chủ đích |
| Uniqueness | Các trường cần duy nhất vẫn duy nhất |
| Business invariants | Tổng tiền, trạng thái và quan hệ nghiệp vụ hợp lệ |
| Distribution | Tỷ lệ trạng thái, nhóm và giá trị nằm trong ngưỡng |
| Temporal consistency | Thứ tự và khoảng cách sự kiện còn đúng |
| Boundary coverage | Các giá trị biên và trường hợp hiếm cần test vẫn có |
| Reproducibility | Cùng phiên bản và seed tạo ra dữ liệu có thể tái lập |

### 10.3. Định nghĩa ngưỡng chấp nhận

Không có một ngưỡng thống kê phù hợp cho mọi loại test. Nhóm cần định nghĩa mức sai khác chấp nhận được theo mục tiêu.

Ví dụ:

- Với test tính tiền chính xác, các giá trị và quan hệ tính toán phải khớp tuyệt đối.
- Với test báo cáo phân phối, tỷ lệ theo nhóm có thể chấp nhận sai số trong khoảng được phê duyệt.
- Với test thời gian, thứ tự sự kiện phải giữ nguyên; khoảng cách có thể cần giữ chính xác hoặc trong ngưỡng.
- Với test định dạng, chuỗi tổng hợp phải thỏa schema và các quy tắc hợp lệ.

Nếu không có tiêu chí định lượng, người review khó xác định dữ liệu sau biến đổi còn hữu ích hay không.

## 11. Tích hợp quản lý dữ liệu vào CI/CD

Dữ liệu kiểm thử nên được quản lý như một artifact có phiên bản, có nguồn gốc và có kiểm tra trước khi sử dụng.

### 11.1. Các bước trong pipeline

1. Kiểm tra schema và phiên bản bộ dữ liệu.
2. Tạo hoặc trích xuất dữ liệu tối thiểu theo phạm vi được phê duyệt.
3. Chạy biến đổi hoặc tạo dữ liệu tổng hợp.
4. Quét định danh trực tiếp, secret và mẫu văn bản nhạy cảm.
5. Kiểm tra nguy cơ tái nhận diện theo policy.
6. Kiểm tra quan hệ, ràng buộc và phân phối.
7. Đóng gói artifact, gắn version và metadata.
8. Cấp phát vào môi trường test với quyền tối thiểu.
9. Thu thập kết quả và xóa dữ liệu khi hết hạn.

Pipeline cần fail closed nếu bước bảo vệ dữ liệu bắt buộc không chạy hoặc không thể kết luận. Không được tự động phát hành artifact chỉ vì job biến đổi đã kết thúc với exit code thành công.

### 11.2. Phiên bản hóa và tái lập

Một manifest dữ liệu kiểm thử nên ghi:

| Trường | Mục đích |
|---|---|
| dataset_id | Mã định danh bộ dữ liệu |
| dataset_version | Phiên bản nội dung |
| schema_version | Phiên bản cấu trúc |
| transformation_version | Phiên bản quy tắc biến đổi |
| generator_version | Phiên bản công cụ tạo dữ liệu tổng hợp |
| seed_reference | Tham chiếu seed nếu cần tái lập |
| source_reference | Tham chiếu nguồn đã được phê duyệt, không chứa bản ghi thô |
| privacy_check | Phiên bản và kết quả kiểm tra quyền riêng tư |
| utility_check | Kết quả kiểm tra đặc trưng và ràng buộc |
| owner | Nhóm chịu trách nhiệm |
| purpose | Mục đích sử dụng |
| expiry | Thời hạn hoặc điều kiện xóa |

Không lưu seed hoặc mapping nếu chúng có thể làm lộ thông tin nguồn. Chỉ lưu tham chiếu được kiểm soát và thông tin đủ để tái tạo trong vùng được phép.

### 11.3. Dữ liệu riêng cho mỗi lần chạy

Khi test tạo hoặc cập nhật bản ghi, nên cấp namespace hoặc dữ liệu riêng theo run ID và worker. Điều này tránh các job chạy song song tác động lẫn nhau.

Sau run, dọn dẹp dữ liệu được tạo theo chính sách. Nếu cần giữ lại để điều tra defect, chuyển sang vùng lưu trữ được kiểm soát, gắn thời hạn và giới hạn quyền đọc.

### 11.4. Không dùng dữ liệu test để gửi ra hệ thống thật

Địa chỉ email, số điện thoại, webhook, payment endpoint và các tích hợp ngoài cần được cấu hình để không gửi dữ liệu kiểm thử tới người hoặc hệ thống thật. Dùng sandbox, mock hoặc sink chuyên dụng. Kiểm tra cấu hình môi trường trước khi chạy các test có tác động gửi thông báo hoặc tạo giao dịch.

## 12. Bảo mật và quản trị vòng đời dữ liệu

Ẩn danh dữ liệu là một phần của quy trình quản trị, không chỉ là một script biến đổi.

### 12.1. Phân quyền theo vai trò

- Nhóm quản trị dữ liệu nguồn chỉ cấp quyền cho người có nhiệm vụ rõ ràng.
- Job biến đổi chạy trong vùng cô lập với quyền tối thiểu.
- Người kiểm thử chỉ truy cập artifact đã qua kiểm tra.
- Khóa token hoặc bảng ánh xạ được lưu riêng, không đi kèm artifact.
- Người phê duyệt có thể xem báo cáo kiểm tra mà không cần xem dữ liệu gốc.

### 12.2. Làm mới dữ liệu

Làm mới khi schema thay đổi, quy tắc nghiệp vụ thay đổi hoặc dữ liệu hiện tại không còn đại diện cho test. Trước khi thay thế bộ dữ liệu đang được dùng, cần ghi version mới và xác nhận các suite phụ thuộc đã tương thích.

Không cập nhật âm thầm nội dung của một version đã được dùng làm bằng chứng. Run cũ phải tiếp tục tham chiếu được version dữ liệu mà nó đã sử dụng.

### 12.3. Xóa dữ liệu và bản sao

Khi dữ liệu hết hạn, xóa theo phạm vi lưu trữ đã xác định:

- Cơ sở dữ liệu kiểm thử và file seed.
- Artifact pipeline và báo cáo có chứa bản ghi.
- Cache, bản export và thư mục tạm.
- Bản sao trong môi trường chia sẻ hoặc máy runner.
- Mapping hoặc khóa token nếu không còn mục đích sử dụng và việc xóa được phê duyệt.

Cần kiểm tra chính sách backup và retention của nền tảng vì xóa một file đang hoạt động không nhất thiết xóa mọi bản sao lưu.

### 12.4. Xử lý sự cố dữ liệu

Nếu phát hiện dữ liệu gốc hoặc secret xuất hiện trong môi trường test:

1. Hạn chế truy cập hoặc cô lập artifact bị ảnh hưởng.
2. Ghi nhận phạm vi, thời gian và hệ thống có bản sao.
3. Thực hiện quy trình ứng phó sự cố và thông báo cho owner có thẩm quyền.
4. Xóa hoặc thay thế dữ liệu theo quy trình đã được phê duyệt.
5. Kiểm tra log, artifact và bản sao liên quan.
6. Sửa pipeline hoặc quy tắc biến đổi để ngăn tái diễn.
7. Lưu bằng chứng xử lý mà không sao chép lại dữ liệu nhạy cảm.

## 13. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách cải thiện |
|---|---|---|
| Chỉ thay tên và email | Quasi-identifiers hoặc văn bản tự do vẫn nhận diện được | Đánh giá toàn bộ trường và tổ hợp thuộc tính |
| Gọi token hóa là ẩn danh | Bỏ qua khả năng liên kết qua khóa hoặc mapping | Phân loại đúng là giả danh và bảo vệ thông tin bổ sung |
| Dùng hash không khóa cho ID dễ đoán | Có thể dò ngược bằng thử các giá trị phổ biến | Dùng tokenization hoặc HMAC có khóa được quản lý |
| Biến đổi từng cột độc lập | Phá khóa ngoại và quy tắc nghiệp vụ | Biến đổi theo thực thể và nhóm trường liên quan |
| Che dữ liệu quá mạnh | Test không còn dữ liệu biên hoặc phân phối cần thiết | Xác định utility requirement trước khi biến đổi |
| Giữ nguyên ghi chú tự do | Có thể còn tên, địa chỉ, số điện thoại hoặc chi tiết hiếm | Loại bỏ hoặc tạo mới nội dung tổng hợp |
| Dùng dữ liệu tổng hợp nhưng không kiểm tra | Dữ liệu có thể sai schema hoặc quan hệ | Validate cấu trúc, phân phối và invariant |
| Dịch chuyển ngày không nhất quán | Thứ tự và khoảng cách sự kiện bị sai | Dùng offset nhất quán theo thực thể hoặc dataset |
| Dùng chung token giữa mọi bộ dữ liệu | Tạo khả năng liên kết chéo không cần thiết | Tách namespace hoặc khóa theo mục đích |
| Không xóa artifact cũ | Dữ liệu lưu quá thời hạn và mở rộng phạm vi rủi ro | Quản lý retention và xác minh xóa |
| Chỉ kiểm tra privacy hoặc chỉ utility | Dữ liệu có thể an toàn nhưng vô dụng, hoặc hữu ích nhưng lộ thông tin | Có hai bộ tiêu chí độc lập trước khi phát hành |

## 14. Checklist trước khi cấp phát dữ liệu kiểm thử

- [ ] Mục tiêu test và trường dữ liệu cần thiết đã được xác định.
- [ ] Nguồn dữ liệu và quyền sử dụng đã được phê duyệt.
- [ ] Định danh trực tiếp, quasi-identifier, thuộc tính nhạy cảm và secret đã được phân loại.
- [ ] Đã ưu tiên loại bỏ trường không cần thiết.
- [ ] Phương pháp biến đổi phù hợp với từng trường và mục tiêu.
- [ ] Token hoặc mapping được bảo vệ riêng và giới hạn phạm vi liên kết.
- [ ] Khóa chính, khóa ngoại và quan hệ nghiệp vụ vẫn hợp lệ.
- [ ] Định dạng, uniqueness, phân phối và trường hợp biên được kiểm tra.
- [ ] Văn bản tự do và tệp đính kèm đã được xử lý.
- [ ] Nguy cơ tái nhận diện và liên kết với nguồn ngoài đã được đánh giá.
- [ ] Secret, credential và dữ liệu cá nhân không xuất hiện trong artifact.
- [ ] Dataset version, schema version và transformation version được ghi lại.
- [ ] Owner, mục đích, quyền truy cập và thời hạn lưu được xác định.
- [ ] Có quy trình làm mới, thu hồi và xóa dữ liệu.
- [ ] Bộ dữ liệu đã qua cả privacy validation và utility validation.

## 15. Chỉ số theo dõi chất lượng dữ liệu đã biến đổi

| Chỉ số | Ý nghĩa | Cách sử dụng |
|---|---|---|
| Tỷ lệ trường nhạy cảm được xử lý | Mức độ bao phủ của quy tắc biến đổi | Tìm trường chưa có phương pháp hoặc owner |
| Số phát hiện định danh còn sót | Rủi ro dữ liệu bị lộ | Theo dõi theo loại trường và nguồn |
| Tỷ lệ quan hệ toàn vẹn đạt | Mức độ giữ cấu trúc giữa các bảng | Phát hiện tokenization hoặc transformation làm đứt quan hệ |
| Sai khác phân phối | Mức độ bảo toàn đặc trưng thống kê cần test | Đánh giá theo nhóm và ngưỡng chấp nhận |
| Tỷ lệ test dùng được với dataset | Mức độ đáp ứng mục tiêu kiểm thử | Phân tích test bị thiếu dữ liệu hoặc fixture |
| Số bộ dữ liệu hết hạn | Nợ quản trị và rủi ro lưu trữ | Thu hồi hoặc gia hạn có phê duyệt |
| Tỷ lệ pipeline có privacy/utility gate | Mức độ tự động hóa kiểm soát | Phát hiện quy trình phát hành thiếu bước |
| Số lần dữ liệu nguồn xuất hiện trong artifact | Tín hiệu sự cố hoặc lỗi quy trình | Điều tra, cô lập và ngăn tái diễn |

Không nên tối ưu một chỉ số riêng lẻ. Tỷ lệ trường đã biến đổi cao không chứng minh bộ dữ liệu không thể tái nhận diện. Phân phối gần dữ liệu nguồn cũng không tự chứng minh test có đủ giá trị. Hãy xem xét kết quả privacy và utility cùng mục tiêu sử dụng, phạm vi truy cập và thời hạn lưu.

## 16. Nguyên tắc vận hành cần ghi nhớ

- Chỉ dùng dữ liệu cần thiết cho mục tiêu kiểm thử.
- Phân loại định danh trực tiếp, thuộc tính gián tiếp, dữ liệu nhạy cảm và secret.
- Phân biệt ẩn danh với giả danh, masking, tokenization và mã hóa.
- Xác định đặc trưng cần giữ trước khi chọn phép biến đổi.
- Bảo toàn quan hệ, ràng buộc nghiệp vụ, phân phối và trường hợp biên có liên quan.
- Đánh giá nguy cơ tái nhận diện trên toàn bộ dữ liệu và ngữ cảnh sử dụng.
- Ưu tiên dữ liệu tổng hợp khi đáp ứng được yêu cầu.
- Kiểm tra quyền riêng tư và tính hữu ích bằng hai nhóm tiêu chí riêng.
- Phiên bản hóa dataset, schema và quy tắc biến đổi.
- Bảo vệ mapping, khóa và artifact; cấp quyền tối thiểu và xóa khi hết hạn.

Một bộ dữ liệu kiểm thử tốt không cần giữ lại danh tính thật để giữ được giá trị kiểm thử. Khi nhóm xác định rõ đặc trưng cần bảo toàn, chọn phép biến đổi phù hợp và xác minh cả quyền riêng tư lẫn tính toàn vẹn, dữ liệu có thể tiếp tục hỗ trợ kiểm thử đáng tin cậy mà giảm nguy cơ làm lộ thông tin nhạy cảm.
