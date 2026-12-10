# Xác định kết quả cho đầu vào không hợp lệ và điều kiện lỗi

Một test case kiểm tra lỗi chỉ có giá trị khi người kiểm thử biết chính xác hệ thống phải phản hồi thế nào trước đầu vào không hợp lệ hoặc một điều kiện xử lý không được đáp ứng. Kết quả mong đợi cần mô tả điều người gọi quan sát, dữ liệu nào được chấp nhận hoặc từ chối, trạng thái hệ thống sau thao tác và những tác dụng phụ nào được phép xảy ra.

Trong phạm vi **VALIDATION_TESTING_TEST_DESIGN**, việc xác định kết quả cho đầu vào không hợp lệ là bước chuyển quy tắc nghiệp vụ thành tiêu chí kiểm thử có thể xác minh. Người kiểm thử cần phân biệt lỗi cú pháp, lỗi kiểu dữ liệu, lỗi miền giá trị, vi phạm quy tắc nghiệp vụ, xung đột trạng thái, lỗi xác thực/phân quyền và sự cố từ hệ thống phụ thuộc. Mỗi nhóm có nguyên nhân, phản hồi và cách xử lý khác nhau. Nếu tất cả đều được gom thành một thông báo “thất bại”, test case sẽ thiếu độ chính xác và khó xác định sản phẩm có hành xử đúng hay không.

## 1. Kết quả mong đợi của một trường hợp lỗi

**Kết quả mong đợi (expected result)** là mô tả trước về hành vi mà hệ thống phải thể hiện khi test case được thực hiện với tiền điều kiện và dữ liệu đã xác định. Với trường hợp lỗi, kết quả mong đợi không chỉ là “hệ thống báo lỗi”. Nó cần trả lời các câu hỏi:

- Hệ thống có từ chối yêu cầu hay tiếp tục xử lý?
- Từ chối ở bước nào và theo quy tắc nào?
- Người gọi nhận mã trạng thái, mã lỗi và thông báo gì?
- Lỗi được gắn với trường dữ liệu hoặc điều kiện nghiệp vụ nào?
- Hệ thống có giữ nguyên dữ liệu và trạng thái trước thao tác không?
- Có tác dụng phụ nào đã xảy ra hoặc bị cấm xảy ra?
- Người gọi có thể sửa dữ liệu, thử lại hay cần hành động khác?
- Có bằng chứng nào để xác minh kết quả?

Ví dụ, nếu yêu cầu tạo đơn có số lượng bằng 0, kết quả mong đợi có thể gồm: hệ thống từ chối với lỗi dữ liệu số lượng không hợp lệ; chỉ rõ dòng hàng và trường số lượng; không tạo đơn; không giữ tồn kho; không phát sự kiện tạo đơn. Kết quả này đủ cụ thể để kiểm tra phản hồi API, dữ liệu lưu trữ và event log.

### 1.1. Phân biệt lỗi đầu vào với lỗi vận hành

Không phải mọi phản hồi thất bại đều xuất phát từ đầu vào không hợp lệ.

| Nhóm tình huống | Nguyên nhân | Cách diễn giải |
|---|---|---|
| Đầu vào không hợp lệ | Thiếu trường bắt buộc, sai kiểu, sai định dạng hoặc ngoài miền giá trị | Người gọi cần sửa dữ liệu hoặc cấu trúc yêu cầu |
| Vi phạm quy tắc nghiệp vụ | Dữ liệu có định dạng hợp lệ nhưng không thỏa điều kiện nghiệp vụ | Yêu cầu bị từ chối theo quy tắc đã xác nhận |
| Xung đột trạng thái | Thao tác không phù hợp với trạng thái hiện tại hoặc dữ liệu đã thay đổi | Người gọi cần đọc trạng thái mới hoặc thực hiện luồng khác |
| Lỗi xác thực/phân quyền | Danh tính không hợp lệ hoặc không có quyền thực hiện | Yêu cầu bị từ chối theo chính sách truy cập |
| Lỗi phụ thuộc/hạ tầng | Cơ sở dữ liệu, dịch vụ bên ngoài hoặc mạng không sẵn sàng | Có thể cần retry hoặc xử lý sự cố; không kết luận dữ liệu đầu vào sai |
| Lỗi nội bộ | Hệ thống gặp tình huống không xử lý được | Trả lỗi theo hợp đồng, ghi nhận để điều tra và tránh lộ chi tiết nội bộ |

Phân biệt đúng nhóm lỗi giúp người kiểm thử chọn expected result phù hợp. Ví dụ, một yêu cầu có số lượng hợp lệ nhưng dịch vụ kho tạm thời không phản hồi không nên bị trả về như lỗi “số lượng không hợp lệ”. Nếu gán sai loại lỗi, người dùng có thể sửa dữ liệu vô ích trong khi nguyên nhân thực sự là sự cố vận hành.

### 1.2. Kết quả phải quan sát và đo được

Tránh viết expected result bằng những cụm từ chung chung như:

- Hệ thống xử lý đúng.
- Hiển thị lỗi phù hợp.
- Không có vấn đề.
- Dữ liệu không bị ảnh hưởng.

Thay vào đó, hãy chỉ ra dấu hiệu có thể xác minh. Ví dụ:

- HTTP status là **422** theo hợp đồng API của dự án.
- Mã lỗi là **INVALID_QUANTITY**.
- Chi tiết lỗi tham chiếu đến **items[0].quantity**.
- Không có bản ghi đơn hàng mới.
- Số lượng tồn kho khả dụng không đổi.
- Không có sự kiện **OrderCreated** được phát.
- Phản hồi chứa mã tương quan để tra cứu log, nhưng không chứa stack trace hoặc thông tin bí mật.

Mỗi expected result nên gắn với một nguồn yêu cầu hoặc tiêu chí chấp nhận. Nếu yêu cầu chưa định nghĩa mã lỗi, thứ tự lỗi hoặc hành vi dữ liệu sau thất bại, cần ghi thành câu hỏi cần xác nhận. Không tự biến sở thích của người kiểm thử thành quy tắc sản phẩm.

## 2. Phân loại đầu vào không hợp lệ và điều kiện lỗi

Phân loại lỗi giúp nhóm kiểm thử nhận diện các lớp tương đương, chọn giá trị biên và tạo test case có mục tiêu. Một yêu cầu có thể đồng thời chứa nhiều lỗi, vì vậy cần ghi rõ phạm vi kiểm tra cho từng nhóm và cách hệ thống xử lý khi chúng kết hợp.

### 2.1. Thiếu trường bắt buộc

Trường bắt buộc không xuất hiện trong yêu cầu hoặc không có giá trị theo hợp đồng.

Ví dụ:

- Không có danh sách dòng hàng khi tạo đơn.
- Thiếu mã sản phẩm trong một dòng hàng.
- Không có địa chỉ giao hàng khi nghiệp vụ yêu cầu địa chỉ.
- Thiếu khóa hoặc thông tin xác thực bắt buộc.

Cần xác định hệ thống kiểm tra trường nào, phản hồi lỗi ở cấp yêu cầu hay cấp trường và có trả danh sách nhiều trường còn thiếu hay chỉ lỗi đầu tiên. Với API nhận JSON, cần phân biệt một thuộc tính không tồn tại với thuộc tính được gửi rõ ràng bằng **null**.

### 2.2. Giá trị null, rỗng và chỉ chứa khoảng trắng

Các biểu diễn sau có thể mang ý nghĩa khác nhau:

- Không gửi thuộc tính.
- Gửi thuộc tính với giá trị **null**.
- Gửi chuỗi rỗng **""**.
- Gửi chuỗi chỉ chứa dấu cách hoặc ký tự trắng.
- Gửi mảng rỗng **[]** hoặc đối tượng rỗng **{}**.

Ví dụ, tên người nhận có thể bắt buộc không rỗng. Một chuỗi chỉ chứa khoảng trắng có thể cần được coi là rỗng sau khi chuẩn hóa. Một danh sách sản phẩm rỗng có thể không hợp lệ, trong khi danh sách bộ lọc rỗng có thể có nghĩa là không áp dụng bộ lọc. Expected result phải dựa vào ý nghĩa nghiệp vụ của từng trường.

### 2.3. Sai kiểu dữ liệu hoặc định dạng

Dữ liệu có thể không phù hợp với kiểu hoặc cấu trúc mà hợp đồng quy định:

- Số lượng nhận chuỗi thay vì số nguyên.
- Ngày nhận theo định dạng không được hỗ trợ.
- Email thiếu cấu trúc hợp lệ.
- Mã định danh sai định dạng.
- Trường danh sách nhận một đối tượng đơn.
- Giá trị Boolean nhận chuỗi **"true"** trong khi hợp đồng yêu cầu Boolean.

Cần làm rõ hệ thống có ép kiểu hay từ chối. Ví dụ, chuỗi **"3"** có được chuyển thành số nguyên 3 hay bị từ chối? Nếu API hỗ trợ nhiều cách biểu diễn, các trường hợp đó phải được mô tả trong hợp đồng và kiểm thử riêng.

### 2.4. Ngoài miền giá trị và vi phạm giới hạn

Giá trị đúng kiểu vẫn có thể nằm ngoài miền cho phép:

- Số lượng bằng 0 hoặc âm.
- Số lượng vượt giới hạn tối đa.
- Chuỗi dài hơn số ký tự được phép.
- Ngày nằm ngoài khoảng hỗ trợ.
- Phần trăm vượt giới hạn.
- Kích thước tệp vượt mức tối đa.

Với giới hạn dưới là 1 và giới hạn trên là 99, các giá trị cần cân nhắc gồm 0, 1, 2, 98, 99 và 100. Các giá trị ngay dưới, tại và ngay trên biên giúp xác minh toán tử so sánh và quy tắc bao gồm biên. Nếu giới hạn có thể thay đổi theo cấu hình hoặc vai trò, cần kiểm tra nguồn cấu hình và điều kiện áp dụng.

### 2.5. Vi phạm quy tắc nghiệp vụ

Đầu vào có thể đúng kiểu và đúng định dạng nhưng vẫn không được chấp nhận theo quy tắc nghiệp vụ.

Ví dụ:

- Sản phẩm tồn tại nhưng đã ngừng bán.
- Tài khoản tồn tại nhưng chưa đủ điều kiện sử dụng voucher.
- Ngày kết thúc hợp lệ về định dạng nhưng trước ngày bắt đầu.
- Đơn hàng có tổng tiền hợp lệ nhưng thấp hơn mức tối thiểu.
- Tài khoản đã sử dụng quyền lợi chỉ được dùng một lần.

Những lỗi này thường cần mã lỗi thể hiện điều kiện nghiệp vụ, thay vì trả một lỗi định dạng chung. Cần xác định dữ liệu nào trong phản hồi có thể giúp người dùng khắc phục mà không tiết lộ thông tin không được phép.

### 2.6. Mâu thuẫn giữa các trường hoặc giữa yêu cầu với trạng thái hiện tại

Mỗi trường riêng lẻ có thể hợp lệ nhưng kết hợp lại không hợp lệ:

- Ngày kết thúc sớm hơn ngày bắt đầu.
- Tổng số lượng các dòng hàng vượt giới hạn đơn.
- Mã giảm giá không áp dụng cho nhóm sản phẩm trong giỏ.
- Phiên bản tài liệu không khớp với phiên bản đang được chỉnh sửa.
- Số lượng đặt hợp lệ theo giới hạn trường nhưng vượt tồn kho hiện tại.

Các trường hợp này cần được kiểm tra ở mức quan hệ hoặc ngữ cảnh. Không nên chỉ kiểm tra từng trường độc lập rồi kết luận chức năng đã được bao phủ.

### 2.7. Xung đột trạng thái, trùng lặp và thao tác không được phép

Một yêu cầu hợp lệ về cấu trúc vẫn có thể không được thực hiện vì đối tượng đang ở trạng thái không phù hợp:

- Hủy một đơn đã giao.
- Thanh toán một đơn đã hết hạn.
- Sửa một hồ sơ đã khóa.
- Tạo bản ghi trùng với khóa duy nhất đã tồn tại.
- Gửi lại một thao tác không hỗ trợ idempotency.

Kết quả có thể là xung đột trạng thái hoặc xung đột dữ liệu. Cần xác định hệ thống trả trạng thái hiện tại hay thông tin xung đột, có cho phép làm mới rồi thử lại không và có thay đổi nào đã được ghi trước khi từ chối không.

### 2.8. Xác thực, phân quyền và giới hạn tần suất

Các điều kiện này không phải lỗi định dạng đầu vào, nhưng là nhánh từ chối quan trọng cần có expected result riêng:

- Token thiếu, sai chữ ký hoặc hết hạn.
- Người dùng đã đăng nhập nhưng không có quyền trên tài nguyên.
- Người dùng cố truy cập dữ liệu thuộc tài khoản khác.
- Vượt giới hạn số yêu cầu trong một khoảng thời gian.
- Thiếu quyền thực hiện hành động quản trị.

Phản hồi cần phù hợp với chính sách bảo mật. Trong một số trường hợp, hệ thống phải tránh tiết lộ tài nguyên có tồn tại hay không. Với giới hạn tần suất, có thể cần trả thời gian chờ hoặc thông tin retry theo hợp đồng.

## 3. Xác định hợp đồng phản hồi lỗi

Một phản hồi lỗi tốt cần nhất quán, có thể được máy xử lý và đủ thông tin để người dùng hoặc người vận hành hiểu bước tiếp theo. Không phải mọi API đều dùng cùng cấu trúc, nhưng dự án cần quy định các thành phần tối thiểu.

### 3.1. Những thành phần cần xác định

| Thành phần | Mục đích | Ví dụ |
|---|---|---|
| Mã trạng thái giao thức | Cho biết loại kết quả ở mức HTTP hoặc giao thức | **400**, **401**, **403**, **409**, **422** |
| Mã lỗi nghiệp vụ | Cho biết quy tắc hoặc điều kiện bị vi phạm | **INVALID_QUANTITY**, **INSUFFICIENT_STOCK** |
| Thông báo | Giải thích ngắn gọn cho người gọi | “Số lượng phải lớn hơn 0.” |
| Chi tiết lỗi | Chỉ ra trường hoặc đối tượng liên quan | **items[0].quantity** |
| Mã tương quan | Hỗ trợ tra cứu log giữa các thành phần | **requestId** |
| Hướng xử lý | Gợi ý sửa dữ liệu hoặc hành động tiếp theo | Kiểm tra số lượng và gửi lại yêu cầu |

Mã lỗi nên ổn định để client không phải phân tích chuỗi thông báo. Thông báo có thể được dịch hoặc thay đổi cách diễn đạt, trong khi mã lỗi giữ nguyên ý nghĩa. Không nên dùng thông báo hiển thị làm định danh duy nhất của lỗi.

### 3.2. Chọn mã trạng thái phù hợp

Với API HTTP, một số mã thường gặp gồm:

| HTTP status | Ý nghĩa thường dùng | Ví dụ tình huống |
|---|---|---|
| **400 Bad Request** | Yêu cầu không thể xử lý do cú pháp hoặc cấu trúc không hợp lệ | JSON sai cú pháp, request không đọc được |
| **401 Unauthorized** | Thiếu hoặc không có thông tin xác thực hợp lệ | Token thiếu, sai hoặc hết hạn |
| **403 Forbidden** | Đã xác định danh tính nhưng không được phép thực hiện | Người dùng không có quyền hủy đơn |
| **404 Not Found** | Tài nguyên được yêu cầu không được tìm thấy hoặc được cố ý che giấu | Mã đơn không tồn tại trong phạm vi người dùng được phép thấy |
| **409 Conflict** | Yêu cầu xung đột với trạng thái hoặc dữ liệu hiện tại | Bản ghi trùng khóa, phiên bản đã thay đổi |
| **422 Unprocessable Content** | Cấu trúc yêu cầu đọc được nhưng nội dung không đáp ứng điều kiện xử lý theo hợp đồng | Số lượng âm, ngày kết thúc trước ngày bắt đầu |
| **429 Too Many Requests** | Vượt giới hạn tần suất | Gửi quá nhiều yêu cầu trong cửa sổ thời gian |
| **500 Internal Server Error** | Lỗi không dự kiến trong xử lý nội bộ | Ngoại lệ không được xử lý |
| **503 Service Unavailable** | Dịch vụ tạm thời không sẵn sàng | Dịch vụ phụ thuộc ngừng hoạt động |

Cách dùng cụ thể phải tuân theo hợp đồng của API và quy ước dự án. Ví dụ, một dự án có thể dùng **400** cho nhiều loại lỗi validation; dự án khác tách **400** cho cú pháp và **422** cho nội dung không hợp lệ. Điều quan trọng là lựa chọn nhất quán, có tài liệu và có test xác minh.

Không được trả **500** chỉ vì người dùng gửi dữ liệu không hợp lệ. Ngược lại, sự cố cơ sở dữ liệu hoặc dịch vụ phụ thuộc không nên bị giả dạng thành lỗi validation. Nếu API hỗ trợ retry, cần xác định điều kiện, giới hạn và thông tin thời gian chờ.

### 3.3. Ví dụ cấu trúc phản hồi lỗi

Một API có thể sử dụng cấu trúc thống nhất như sau:

~~~json
{
  "code": "VALIDATION_FAILED",
  "message": "Request contains invalid fields.",
  "details": [
    {
      "field": "items[0].quantity",
      "code": "INVALID_QUANTITY",
      "message": "Quantity must be greater than zero."
    }
  ],
  "requestId": "req-8f21"
}
~~~

Đây là cấu trúc minh họa, không phải định dạng bắt buộc. Nếu dự án áp dụng Problem Details theo RFC 9457, cần kiểm tra đúng các trường và quy ước của định dạng đó. Trong mọi trường hợp, expected result nên xác minh mã lỗi, vị trí trường, kiểu dữ liệu của phản hồi và những thông tin không được xuất hiện như mật khẩu, token, truy vấn nội bộ hoặc stack trace.

### 3.4. Thông báo cho người dùng và thông tin chẩn đoán

Thông báo cho người dùng nên nói điều gì cần sửa, dùng ngôn ngữ dễ hiểu và tránh đổ lỗi. Log nội bộ có thể chứa thêm thông tin kỹ thuật để điều tra, nhưng không nên trả toàn bộ chi tiết nội bộ cho client.

Ví dụ:

- Thông báo người dùng: “Số lượng phải lớn hơn 0.”
- Mã lỗi máy đọc: **INVALID_QUANTITY**.
- Thông tin log: request ID, route, phiên bản dịch vụ, mã lỗi nội bộ và stack trace được lưu ở hệ thống có quyền truy cập phù hợp.

Test case cần xác minh cả tính hữu ích và giới hạn tiết lộ. Một thông báo có thể quá chung chung khiến người dùng không biết sửa trường nào; một thông báo quá chi tiết có thể làm lộ cấu trúc hệ thống hoặc dữ liệu nhạy cảm.

## 4. Xác định kết quả khi có một hoặc nhiều lỗi

Một yêu cầu có thể chứa một lỗi hoặc nhiều lỗi cùng lúc. Hợp đồng cần quy định hệ thống dừng ở lỗi đầu tiên hay trả về danh sách lỗi. Quy tắc này ảnh hưởng đến expected result và cách thiết kế test data.

### 4.1. Trả lỗi đầu tiên (fail-fast)

Hệ thống dừng khi gặp lỗi đầu tiên theo thứ tự xác định. Cách này phù hợp khi:

- Các bước xử lý phụ thuộc chặt chẽ vào nhau.
- Không thể đánh giá các trường tiếp theo nếu trường trước không hợp lệ.
- Cần dừng sớm để bảo vệ tài nguyên hoặc bảo mật.
- Hợp đồng yêu cầu một lỗi duy nhất.

Nếu dùng fail-fast, cần xác định thứ tự kiểm tra có ổn định không. Ví dụ, request vừa thiếu xác thực vừa chứa số lượng âm thì hệ thống có thể từ chối xác thực trước khi đọc nội dung nghiệp vụ. Test case phải phản ánh thứ tự được quy định.

### 4.2. Trả nhiều lỗi (aggregate validation)

Hệ thống thu thập nhiều lỗi độc lập và trả về cùng lúc. Cách này hữu ích với biểu mẫu hoặc request có nhiều trường có thể kiểm tra độc lập, giúp người dùng sửa trong một lần.

Nếu trả nhiều lỗi, cần xác định:

- Những loại lỗi nào có thể được tổng hợp.
- Có bỏ qua các kiểm tra phụ thuộc khi dữ liệu nền không hợp lệ không.
- Một trường có thể có nhiều lỗi cùng lúc không.
- Thứ tự lỗi có ổn định không.
- Có giới hạn số lượng lỗi trả về không.
- Có chuẩn hóa tên trường và mã lỗi không.

Ví dụ, nếu tên người nhận rỗng và email sai định dạng, hệ thống có thể trả cả hai lỗi. Nhưng nếu toàn bộ JSON sai cú pháp, hệ thống có thể không xác định được các trường để tổng hợp.

### 4.3. Quy tắc ưu tiên lỗi

Khi nhiều điều kiện cùng sai, cần biết lỗi nào được ưu tiên. Thứ tự này có thể liên quan đến bảo mật, tính nhất quán hoặc khả năng diễn giải.

Ví dụ:

1. Xác thực và phân quyền được kiểm tra trước khi tiết lộ thông tin tài nguyên.
2. Cấu trúc request được kiểm tra trước các quy tắc nghiệp vụ phụ thuộc vào cấu trúc đó.
3. Quy tắc dữ liệu độc lập có thể được tổng hợp.
4. Điều kiện phụ thuộc trạng thái hiện tại chỉ được đánh giá khi tài nguyên và quyền truy cập đã được xác định.

Đây là một thứ tự minh họa. Dự án phải định nghĩa trình tự thực tế và kiểm tra bằng test case có nhiều lỗi. Không nên mặc định mọi hệ thống phải dùng cùng thứ tự.

## 5. Xác định trạng thái và tác dụng phụ khi yêu cầu bị từ chối

Một phản hồi lỗi đúng chưa đủ chứng minh xử lý đúng. Hệ thống có thể trả lỗi nhưng vẫn tạo bản ghi một phần, giữ hàng, trừ tiền hoặc phát sự kiện. Vì vậy, expected result phải mô tả cả điều được phép thay đổi và điều bắt buộc không thay đổi.

### 5.1. Xác định tính nguyên tử

Với thao tác được yêu cầu thực hiện như một đơn vị nghiệp vụ, cần xác định tính nguyên tử (atomicity): nếu một điều kiện bắt buộc không đạt, hệ thống có được phép giữ lại một phần thay đổi không?

Ví dụ, tạo đơn hàng gồm ba dòng sản phẩm. Nếu hai dòng đầu hợp lệ nhưng dòng thứ ba vượt tồn kho, hợp đồng có thể yêu cầu từ chối toàn bộ đơn. Khi đó expected result gồm:

- Không có đơn hàng mới được tạo.
- Không giữ hàng cho hai dòng đầu.
- Không trừ điểm hoặc áp dụng quyền lợi một phần.
- Không phát sự kiện **OrderCreated**.
- Không ghi nhận giao dịch thanh toán.
- Nếu đã tạo reservation tạm thời trong quá trình xử lý, reservation phải được giải phóng theo quy tắc.

Một số hệ thống có quy tắc xử lý từng phần. Khi đó, yêu cầu phải nói rõ dòng nào thành công, dòng nào thất bại và kết quả tổng hợp ra sao. Người kiểm thử không được tự giả định mọi thao tác đều nguyên tử.

### 5.2. Phân biệt thay đổi bị cấm và log được phép

Khi từ chối một yêu cầu, hệ thống có thể vẫn ghi audit log, metric hoặc log vận hành. Đây không nhất thiết là thay đổi nghiệp vụ sai. Cần phân biệt:

- **Thay đổi nghiệp vụ bị cấm:** tạo đơn, trừ tiền, giữ hàng, thay đổi quyền, phát sự kiện thành công.
- **Dấu vết vận hành được phép:** log lỗi, audit record theo chính sách, metric đếm request bị từ chối.
- **Tác dụng phụ cần xác định rõ:** gửi thông báo cho người dùng, ghi nhận lần đăng nhập thất bại, tăng bộ đếm giới hạn tần suất.

Expected result nên nêu chính xác nhóm nào không được xảy ra và nhóm nào cần được ghi nhận. Tránh yêu cầu “không có bất kỳ dữ liệu nào được ghi” nếu hệ thống bắt buộc lưu audit log.

### 5.3. Lỗi xảy ra sau một bước đã thành công

Một luồng có thể gồm nhiều bước: xác thực request, giữ tài nguyên, lưu bản ghi và phát sự kiện. Nếu bước sau thất bại, hệ thống cần rollback, compensation hoặc retry theo hợp đồng. Test case phải kiểm tra kết quả cuối cùng sau khi cơ chế đó hoàn tất.

Ví dụ, nếu giữ tồn kho thành công nhưng ghi đơn thất bại, reservation không được treo vô thời hạn. Nếu ghi đơn thành công nhưng phát sự kiện tạm thời thất bại, hệ thống có thể dùng outbox hoặc retry để bảo đảm sự kiện cuối cùng được chuyển đi. Không nên kết luận lỗi chỉ từ phản hồi ban đầu nếu quy trình bất đồng bộ được thiết kế để hoàn tất sau đó; cần kiểm tra trạng thái cuối theo thời hạn và tiêu chí đã định.

## 6. Quy trình xây dựng expected result cho trường hợp lỗi

Có thể dùng quy trình sau cho mỗi điều kiện từ chối.

### Bước 1: Xác định điều kiện kích hoạt lỗi

Ghi rõ trường dữ liệu, giá trị, trạng thái hoặc điều kiện nghiệp vụ làm phát sinh lỗi. Dùng dữ liệu cụ thể thay vì mô tả mơ hồ như “đầu vào xấu”.

### Bước 2: Xác định lớp lỗi

Phân loại lỗi là cú pháp, thiếu trường, kiểu dữ liệu, miền giá trị, quan hệ trường, quy tắc nghiệp vụ, trạng thái, quyền truy cập hay lỗi phụ thuộc. Nếu một yêu cầu có nhiều lỗi, ghi rõ các lỗi độc lập và thứ tự xử lý được kỳ vọng.

### Bước 3: Xác định phản hồi theo hợp đồng

Ghi mã trạng thái, mã lỗi, thông báo, trường liên quan, cấu trúc phản hồi và thông tin tương quan. Xác định có trả một lỗi hay nhiều lỗi và có quy tắc ưu tiên nào.

### Bước 4: Xác định trạng thái sau xử lý

Ghi đối tượng có được tạo, cập nhật, khóa, hủy hoặc chuyển trạng thái không. Với trường hợp bị từ chối, nêu trạng thái trước và sau cần được giữ nguyên hoặc thay đổi theo quy tắc.

### Bước 5: Xác định tác dụng phụ

Liệt kê dữ liệu, tài nguyên, sự kiện, thông báo hoặc lời gọi tích hợp được phép và bị cấm. Nếu có xử lý bù trừ, xác định thời hạn hoàn tất và bằng chứng.

### Bước 6: Xác định khả năng khắc phục hoặc retry

Người gọi cần sửa dữ liệu, đăng nhập lại, xin quyền, làm mới dữ liệu hay chờ dịch vụ? Có được retry an toàn không? Nếu retry, có nguy cơ tạo giao dịch trùng không?

### Bước 7: Viết assertion có thể xác minh

Tách expected result thành các assertion độc lập: phản hồi, dữ liệu, trạng thái, tác dụng phụ, bảo mật và khả năng retry. Liên kết mỗi assertion với yêu cầu hoặc tiêu chí chấp nhận.

## 7. Ví dụ xuyên suốt: tạo đơn hàng với dữ liệu không hợp lệ

Giả sử API tạo đơn hàng có hợp đồng minh họa:

- Khách hàng phải đăng nhập và có quyền tạo đơn.
- Danh sách dòng hàng không được rỗng.
- Mỗi dòng phải có mã sản phẩm đang được phép bán và số lượng nguyên từ 1 trở lên.
- Tồn kho phải đủ cho toàn bộ đơn.
- Nếu thành công, hệ thống tạo đơn ở trạng thái **PENDING_PAYMENT**, giữ hàng và phát **OrderCreated**.
- Nếu đầu vào không hợp lệ hoặc không đủ hàng, toàn bộ yêu cầu bị từ chối và không tạo đơn một phần.
- Lỗi validation trả **422**; lỗi cú pháp JSON trả **400**; thiếu xác thực trả **401**; không có quyền trả **403**; xung đột dữ liệu hiện tại trả **409**.

Các quy tắc trên là giả định của ví dụ để minh họa cách viết expected result. Trong dự án thực tế, mã trạng thái, mã lỗi và chính sách nguyên tử phải được lấy từ hợp đồng đã xác nhận.

### 7.1. Bảng điều kiện lỗi và kết quả mong đợi

| ID | Đầu vào / điều kiện | Phản hồi mong đợi | Trạng thái và tác dụng phụ |
|---|---|---|---|
| TC-ERR-01 | JSON sai cú pháp | **400**, mã lỗi cú pháp theo hợp đồng | Không tạo đơn, không giữ hàng, không phát sự kiện |
| TC-ERR-02 | Thiếu danh sách dòng hàng | **422**, lỗi **items** bắt buộc | Không thay đổi dữ liệu nghiệp vụ |
| TC-ERR-03 | Danh sách dòng hàng rỗng | **422**, lỗi **EMPTY_ORDER** hoặc mã đã quy định | Không tạo đơn và không giữ hàng |
| TC-ERR-04 | Số lượng bằng 0 | **422**, lỗi **INVALID_QUANTITY** gắn với trường số lượng | Không tạo đơn, không giữ hàng |
| TC-ERR-05 | Số lượng âm | **422**, lỗi **INVALID_QUANTITY** | Không tạo thay đổi nghiệp vụ |
| TC-ERR-06 | Số lượng là chuỗi không được hỗ trợ | Lỗi kiểu dữ liệu theo hợp đồng | Không tạo đơn hoặc reservation |
| TC-ERR-07 | Mã sản phẩm không tồn tại | Mã lỗi sản phẩm không tìm thấy theo chính sách công bố | Không giữ hàng cho bất kỳ dòng nào |
| TC-ERR-08 | Sản phẩm tồn tại nhưng đã ngừng bán | Mã lỗi quy tắc sản phẩm không khả dụng | Không tạo đơn |
| TC-ERR-09 | Tồn kho nhỏ hơn số lượng yêu cầu | **409** hoặc mã lỗi tồn kho theo hợp đồng | Không giữ một phần; không tạo đơn |
| TC-ERR-10 | Thiếu token hợp lệ | **401** | Không thực hiện xử lý nghiệp vụ |
| TC-ERR-11 | Token hợp lệ nhưng không có quyền | **403** | Không tạo đơn, không giữ hàng |
| TC-ERR-12 | Dữ liệu trùng khóa duy nhất | **409** | Không ghi bản ghi trùng |
| TC-ERR-13 | Dịch vụ kho không sẵn sàng | **503** hoặc lỗi phụ thuộc theo hợp đồng | Không tạo đơn một phần; reservation tạm thời phải được xử lý theo quy tắc |
| TC-ERR-14 | Gửi lại cùng yêu cầu đã tạo đơn với cùng khóa idempotency | Trả lại kết quả của đơn đã tạo theo hợp đồng | Không tạo đơn hoặc giữ hàng lần thứ hai |

Bảng này cho thấy cùng một kết quả “không thành công” có thể có nhiều nguyên nhân và cách phản hồi. TC-ERR-13 là lỗi phụ thuộc, không phải đầu vào không hợp lệ. TC-ERR-14 là trường hợp retry hợp lệ và cần kiểm tra tính idempotent, không phải lỗi validation.

### 7.2. Ví dụ phản hồi cụ thể cho số lượng không hợp lệ

Request minh họa:

~~~json
{
  "items": [
    {
      "productId": "SKU-100",
      "quantity": 0
    }
  ]
}
~~~

Expected result có thể được viết như sau:

1. API trả HTTP **422**.
2. Mã lỗi là **INVALID_QUANTITY**.
3. Chi tiết lỗi tham chiếu **items[0].quantity**.
4. Thông báo nêu rõ số lượng phải là số nguyên lớn hơn hoặc bằng 1.
5. Không có **orderId** được tạo.
6. Không có bản ghi đơn hàng mới.
7. Không có reservation tồn kho.
8. Không phát **OrderCreated**.
9. Có thể ghi log/audit theo chính sách, không chứa token hoặc dữ liệu bí mật.

Các assertion về phản hồi nên được kiểm tra tại API boundary. Các assertion về đơn hàng, reservation và sự kiện cần được xác minh qua kênh quan sát tương ứng. Nếu chỉ kiểm tra HTTP **422**, test case chưa chứng minh hệ thống không tạo tác dụng phụ ngoài dự kiến.

### 7.3. Khi nhiều trường cùng không hợp lệ

Giả sử request có cả số lượng bằng 0 và thiếu địa chỉ giao hàng. Nếu hợp đồng quy định tổng hợp lỗi độc lập, expected result có thể yêu cầu:

- Trả một phản hồi validation duy nhất.
- Có hai mục lỗi tương ứng với **items[0].quantity** và **shippingAddress**.
- Mỗi mục có mã lỗi ổn định.
- Thứ tự mục lỗi theo quy tắc đã công bố, hoặc không kiểm tra thứ tự nếu hợp đồng không bảo đảm.
- Không tạo đơn, giữ hàng hoặc phát sự kiện.

Nếu hệ thống dùng fail-fast, expected result phải chỉ rõ lỗi được trả trước. Không nên viết test mong đợi hai lỗi nếu hợp đồng chỉ cam kết một lỗi đầu tiên.

## 8. Thiết kế test case cho các lớp dữ liệu lỗi

### 8.1. Phân lớp tương đương

Chia đầu vào không hợp lệ thành các lớp có hành vi được kỳ vọng tương tự. Với số lượng:

| Lớp | Ví dụ đại diện | Kết quả mong đợi |
|---|---|---|
| Thiếu giá trị | Không có trường **quantity** | Từ chối vì thiếu trường bắt buộc |
| Null | **quantity: null** | Từ chối theo quy tắc null |
| Sai kiểu | **quantity: "abc"** | Từ chối kiểu dữ liệu |
| Số không | **quantity: 0** | Từ chối vì không lớn hơn 0 |
| Số âm | **quantity: -1** | Từ chối miền giá trị |
| Số thập phân | **quantity: 1.5** | Từ chối nếu chỉ chấp nhận số nguyên |
| Vượt giới hạn | **quantity** lớn hơn mức tối đa | Từ chối vì vượt giới hạn |

Chọn một đại diện từ mỗi lớp thường giúp giảm số test case. Tuy nhiên, cần tách lớp nếu các giá trị có phản hồi hoặc tác dụng phụ khác nhau. Ví dụ, thiếu trường và **null** có thể được xử lý khác nhau theo hợp đồng API.

### 8.2. Phân tích giá trị biên

Nếu số lượng hợp lệ nằm trong khoảng từ 1 đến 99, các giá trị nên kiểm tra gồm:

- 0: ngay dưới biên thấp.
- 1: đúng biên thấp.
- 2: ngay trên biên thấp.
- 98: ngay dưới biên cao.
- 99: đúng biên cao.
- 100: ngay trên biên cao.

Các trường hợp này kiểm tra việc bao gồm biên và phát hiện lỗi dùng sai toán tử. Nếu số lượng còn bị giới hạn bởi tồn kho hiện tại, cần phân biệt giới hạn cấu hình của trường với giới hạn động theo dữ liệu kho.

### 8.3. Bảng quyết định cho nhiều điều kiện

Giả sử việc tạo đơn phụ thuộc vào xác thực, sản phẩm khả dụng và tồn kho. Có thể dùng bảng quyết định để chọn tổ hợp:

| Quy tắc | R1 | R2 | R3 | R4 |
|---|---:|---:|---:|---:|
| Người dùng đã xác thực | Có | Không | Có | Có |
| Sản phẩm khả dụng | Có | Có | Không | Có |
| Đủ tồn kho | Có | Có | Có | Không |
| **Kết quả** | Tạo đơn | Từ chối xác thực | Từ chối sản phẩm | Từ chối tồn kho |
| **Tác dụng phụ** | Theo luồng thành công | Không có thay đổi nghiệp vụ | Không giữ hàng | Không giữ một phần |

Bảng này dùng một điều kiện sai tại mỗi quy tắc để làm rõ kết quả. Nếu cần kiểm tra trường hợp nhiều điều kiện sai cùng lúc, bổ sung tổ hợp và xác định thứ tự hoặc cơ chế tổng hợp lỗi. Bảng quyết định cũng giúp bảo đảm mọi nhánh có kết quả mong đợi rõ ràng.

### 8.4. Kiểm thử trạng thái và xung đột

Với điều kiện phụ thuộc trạng thái, tạo test case cho thao tác hợp lệ và thao tác bị từ chối ở từng trạng thái quan trọng.

Ví dụ, khi hủy đơn:

- Hủy đơn đang **PENDING_PAYMENT**: có thể được chấp nhận nếu chính sách cho phép.
- Hủy đơn đã **CANCELLED**: trả kết quả theo quy tắc idempotency hoặc xung đột đã định nghĩa.
- Hủy đơn **CONFIRMED**: xử lý theo chính sách sau xác nhận.
- Hủy đơn không tồn tại: trả lỗi không tìm thấy hoặc phản hồi che giấu theo chính sách.
- Hủy đơn thuộc tài khoản khác: từ chối mà không tiết lộ dữ liệu trái phép.

Expected result cần bao gồm trạng thái sau thao tác và việc giải phóng tài nguyên có xảy ra đúng một lần hay không.

## 9. Kiểm tra tính an toàn và khả năng khắc phục của phản hồi lỗi

### 9.1. Không tiết lộ thông tin nhạy cảm

Phản hồi lỗi không nên chứa:

- Mật khẩu, token, khóa bí mật hoặc cookie phiên.
- Stack trace và đường dẫn nội bộ.
- Câu truy vấn hoặc thông tin kết nối cơ sở dữ liệu.
- Dữ liệu cá nhân của người dùng khác.
- Chi tiết giúp dò tìm tài nguyên hoặc tài khoản nếu chính sách yêu cầu che giấu.

Test case bảo mật cần kiểm tra nội dung phản hồi, header và log có thể truy cập từ phía người dùng. Thông tin chẩn đoán nội bộ nên được bảo vệ bằng quyền truy cập phù hợp.

### 9.2. Không tạo tác dụng phụ khi bị từ chối

Với mỗi điều kiện từ chối, xác định các hành động không được phép xảy ra. Ví dụ, một request không có quyền hủy đơn không được thay đổi trạng thái, hoàn tiền hoặc gửi thông báo hủy. Kiểm tra cả dữ liệu lưu trữ lẫn các sự kiện đã phát.

### 9.3. Retry phải an toàn

Một số lỗi có thể khắc phục bằng cách thử lại; một số lỗi cần sửa dữ liệu hoặc thay đổi trạng thái trước. Phân biệt:

- **Không nên retry ngay:** sai cú pháp, sai kiểu, thiếu quyền hoặc vi phạm quy tắc nghiệp vụ chưa thay đổi.
- **Có thể retry sau khi khắc phục:** token hết hạn sau khi đăng nhập lại, xung đột phiên bản sau khi tải dữ liệu mới.
- **Có thể retry theo chính sách:** dịch vụ tạm thời không sẵn sàng, giới hạn tần suất đã hết thời gian chờ.
- **Retry cần idempotency:** yêu cầu tạo giao dịch có thể đã thành công nhưng phản hồi bị mất.

Nếu client retry một yêu cầu tạo đơn sau timeout, hệ thống phải xử lý theo hợp đồng idempotency để tránh tạo đơn hoặc giữ hàng trùng. Expected result nên kiểm tra cả phản hồi retry và số lượng tác dụng phụ thực tế.

## 10. Truy vết lỗi từ yêu cầu đến kết quả kiểm thử

Mỗi trường hợp lỗi cần liên kết với nguồn yêu cầu, điều kiện kiểm thử, test case và bằng chứng. Ví dụ:

| Mức truy vết | Ví dụ |
|---|---|
| Requirement | BR-ORD-04: số lượng mỗi dòng phải là số nguyên dương |
| Test condition | CON-ORD-04: từ chối số lượng không phải số nguyên dương |
| Test case | TC-ERR-04: số lượng bằng 0; TC-ERR-05: số lượng âm |
| Expected result | Mã **INVALID_QUANTITY**, tham chiếu đúng trường, không tạo đơn hoặc giữ hàng |
| Execution | RUN-ORD-NEG-01: HTTP response, truy vấn đơn hàng, reservation và event log |
| Defect nếu có | BUG-ORD-12: phản hồi đúng nhưng vẫn tạo reservation |

Truy vết hai chiều giúp trả lời:

- Yêu cầu nào chưa có test case cho điều kiện lỗi?
- Test case nào kiểm tra một quy tắc đã thay đổi?
- Một defect vi phạm điều kiện nào và có ảnh hưởng đến các nhánh khác không?
- Khi sửa lỗi, cần chạy lại những test nào để xác minh và kiểm tra hồi quy?

Không nên chỉ liên kết defect với một thông báo lỗi. Nếu lỗi nằm ở việc hệ thống tạo reservation dù request bị từ chối, test case cần liên kết với quy tắc nguyên tử và tác dụng phụ, ngoài quy tắc validation của trường.

## 11. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Expected result chỉ ghi “hiển thị lỗi” | Không biết mã lỗi, trường lỗi hay hành vi dữ liệu có đúng không | Ghi phản hồi, trạng thái và tác dụng phụ cụ thể |
| Gộp mọi lỗi thành một mã chung | Client khó xử lý và test khó phân biệt nguyên nhân | Định nghĩa mã lỗi ổn định theo nhóm hoặc quy tắc |
| Nhầm lỗi đầu vào với sự cố hệ thống | Người dùng bị yêu cầu sửa dữ liệu khi hệ thống đang lỗi | Phân loại validation, business, authorization, conflict và dependency |
| Chỉ kiểm tra phản hồi HTTP | Bỏ sót bản ghi, reservation hoặc sự kiện được tạo sai | Xác minh cả dữ liệu và tác dụng phụ |
| Không kiểm tra null, rỗng và thiếu trường riêng biệt | Bỏ sót khác biệt trong cách giải mã và chuẩn hóa dữ liệu | Tạo lớp kiểm thử riêng theo hợp đồng |
| Không quy định thứ tự lỗi | Test không ổn định khi request có nhiều lỗi | Xác định fail-fast, tổng hợp lỗi hoặc thứ tự ưu tiên |
| Tiết lộ chi tiết nội bộ trong thông báo | Tạo nguy cơ bảo mật | Tách thông báo client khỏi log nội bộ |
| Retry mà không kiểm tra idempotency | Có thể tạo giao dịch hoặc tác dụng phụ trùng | Kiểm tra cùng khóa, cùng payload và kết quả sau retry |
| Không xác minh xử lý thất bại một phần | Dữ liệu có thể ở trạng thái dở dang | Kiểm tra rollback, compensation và thời hạn hoàn tất |

## 12. Checklist xác định kết quả mong đợi cho trường hợp lỗi

**Phân loại điều kiện**
- Đã xác định chính xác dữ liệu hoặc trạng thái kích hoạt lỗi chưa?
- Đã phân biệt lỗi cú pháp, kiểu, miền giá trị, quy tắc nghiệp vụ, quyền và sự cố phụ thuộc chưa?
- Đã xét thiếu trường, **null**, chuỗi rỗng và giá trị mặc định chưa?
- Đã kiểm tra quan hệ giữa các trường và điều kiện trạng thái chưa?

**Phản hồi**
- Mã trạng thái và mã lỗi có đúng hợp đồng không?
- Thông báo có chỉ ra vấn đề và cách khắc phục phù hợp không?
- Chi tiết lỗi có tham chiếu đúng trường hoặc đối tượng không?
- Quy tắc fail-fast hay tổng hợp lỗi có được xác định không?
- Phản hồi có tránh tiết lộ dữ liệu và thông tin nội bộ không?

**Trạng thái và tác dụng phụ**
- Trạng thái đối tượng sau khi từ chối có đúng không?
- Có bản ghi, reservation, giao dịch hoặc sự kiện nào bị tạo ngoài dự kiến không?
- Có yêu cầu audit log hoặc metric nào vẫn phải được ghi nhận không?
- Nếu xử lý thất bại giữa chừng, rollback hoặc compensation có hoàn tất đúng không?

**Retry và truy vết**
- Người gọi cần sửa dữ liệu, làm mới trạng thái hay chờ trước khi thử lại?
- Retry có an toàn và có idempotency khi cần không?
- Expected result có các assertion quan sát được không?
- Test case có liên kết với yêu cầu, điều kiện kiểm thử và bằng chứng thực thi không?

## 13. Kết luận

Xác định kết quả cho đầu vào không hợp lệ và điều kiện lỗi đòi hỏi mô tả rõ nguyên nhân từ chối, phản hồi theo hợp đồng, trạng thái sau xử lý và các tác dụng phụ được phép hoặc bị cấm. Người kiểm thử cần phân biệt lỗi dữ liệu với vi phạm nghiệp vụ, xung đột trạng thái, lỗi truy cập và sự cố vận hành. Với nhiều lỗi trong một request, cần xác định quy tắc fail-fast hoặc tổng hợp lỗi để kết quả có thể kiểm chứng.

Khi expected result được viết cụ thể, test case có thể kiểm tra cả phản hồi trực tiếp lẫn tính toàn vẹn dữ liệu, trạng thái, bảo mật và khả năng retry. Liên kết những kết quả này với yêu cầu và bằng chứng thực thi giúp nhóm phát hiện lỗi có ý nghĩa và đánh giá chính xác hệ thống xử lý tình huống bất thường ra sao.
