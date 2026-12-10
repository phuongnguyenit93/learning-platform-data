# Liệt kê đầu vào, đầu ra, trạng thái và tác dụng phụ

Khi phân tích một yêu cầu để thiết kế kiểm thử, người kiểm thử cần xác định hệ thống nhận những dữ liệu nào, trả về điều gì, đang ở trạng thái nào và tạo ra những thay đổi nào bên ngoài phản hồi trực tiếp. Bốn nhóm thông tin này mô tả hành vi có thể quan sát của một chức năng. Chúng giúp chuyển một câu mô tả nghiệp vụ thành các điều kiện kiểm thử cụ thể, từ đó xây dựng test case có dữ liệu, kết quả mong đợi và bằng chứng xác minh.

Trong phạm vi **VALIDATION_TESTING_TEST_DESIGN**, việc liệt kê đầu vào, đầu ra, trạng thái và tác dụng phụ là một phần quan trọng của phân tích yêu cầu. Kết quả phân tích cung cấp nền tảng cho việc chọn phân lớp tương đương, giá trị biên, bảng quyết định, kiểm thử chuyển trạng thái và kiểm thử theo rủi ro. Nếu chỉ kiểm tra phản hồi hiển thị mà bỏ qua trạng thái lưu trữ hoặc tác dụng phụ, bộ kiểm thử có thể báo thành công trong khi hệ thống đã tạo ra dữ liệu sai, gửi thông báo trùng hoặc làm thay đổi tài nguyên ngoài dự kiến.

## 1. Bốn góc nhìn về hành vi của chức năng

Một chức năng có thể được mô tả bằng bốn câu hỏi:

| Góc nhìn | Câu hỏi cần trả lời | Ví dụ thông tin cần liệt kê |
|---|---|---|
| Đầu vào (input) | Hệ thống nhận dữ liệu và ngữ cảnh nào? | Tham số, nội dung yêu cầu, người dùng, quyền, cấu hình, thời điểm, dữ liệu hiện có |
| Đầu ra (output) | Hệ thống trả về hoặc cung cấp kết quả nào? | Dữ liệu phản hồi, mã kết quả, thông báo, tệp, báo cáo, sự kiện được công bố |
| Trạng thái (state) | Trước và sau thao tác, đối tượng ở trạng thái nào? | Trạng thái hiện tại, điều kiện chuyển, trạng thái mới, chuyển đổi bị cấm |
| Tác dụng phụ (side effect) | Thao tác làm thay đổi hoặc kích hoạt điều gì khác? | Ghi cơ sở dữ liệu, giữ hàng, trừ tiền, gửi email, phát sự kiện, cập nhật cache |

Bốn góc nhìn có liên quan nhưng không thay thế nhau. Ví dụ, một API tạo đơn hàng có thể nhận danh sách sản phẩm và địa chỉ giao hàng làm đầu vào, trả về mã đơn hàng làm đầu ra, chuyển đơn sang trạng thái **PENDING_PAYMENT**, đồng thời giữ tồn kho và phát sự kiện cho hệ thống khác. Nếu chỉ kiểm tra mã đơn hàng được trả về, người kiểm thử chưa xác minh được đơn hàng có được lưu đúng, hàng có bị giữ quá số lượng hay sự kiện có bị phát nhiều lần không.

### 1.1. Xác định ranh giới chức năng

Trước khi liệt kê bốn nhóm thông tin, cần xác định chức năng đang được phân tích bắt đầu và kết thúc ở đâu. Một thao tác có thể đi qua giao diện, API, dịch vụ nghiệp vụ, cơ sở dữ liệu và các hệ thống tích hợp. Người kiểm thử cần thống nhất thành phần nào thuộc phạm vi kiểm tra và thành phần nào là phụ thuộc bên ngoài.

Ví dụ, khi phân tích chức năng tạo đơn hàng:

- Đầu vào có thể đến từ ứng dụng khách hàng hoặc một hệ thống bán hàng khác.
- Dịch vụ đơn hàng xác thực yêu cầu, tính tổng tiền và tạo bản ghi đơn hàng.
- Dịch vụ kho giữ số lượng hàng cần thiết.
- Hệ thống sự kiện nhận thông tin đơn hàng mới.
- Dịch vụ thông báo có thể gửi thông tin đến khách hàng sau khi nhận sự kiện.

Ranh giới này giúp xác định nơi lấy dữ liệu kiểm chứng. Mã phản hồi API có thể được đọc từ client; trạng thái đơn hàng có thể được kiểm tra qua API truy vấn hoặc cơ sở dữ liệu kiểm thử; việc giữ kho có thể được xác minh bằng số lượng khả dụng hoặc bản ghi reservation; sự kiện có thể được xác minh qua event log hoặc công cụ kiểm thử tích hợp.

### 1.2. Phân biệt đầu ra và tác dụng phụ

Đầu ra là kết quả mà chức năng cung cấp theo hợp đồng đã công bố, thường là phản hồi trực tiếp hoặc một kết quả được định nghĩa rõ. Tác dụng phụ là thay đổi hoặc hành động phát sinh trong quá trình xử lý, có thể ảnh hưởng đến dữ liệu, tài nguyên hay thành phần khác.

Ranh giới này phụ thuộc vào hợp đồng của chức năng. Nếu API được thiết kế để trả về một báo cáo đã tạo, tệp báo cáo là đầu ra. Nếu API trả về mã yêu cầu và âm thầm lưu một tác vụ nền để tạo báo cáo, việc ghi tác vụ là tác dụng phụ có thể quan sát. Một bản ghi đơn hàng có thể vừa là kết quả nghiệp vụ chính vừa là thay đổi trạng thái lưu trữ; vì vậy khi lập danh sách, nên ghi rõ **giá trị trả về**, **dữ liệu được tạo/cập nhật** và **tác động đến hệ thống khác** thay vì tranh luận về một nhãn duy nhất.

## 2. Liệt kê đầu vào

Đầu vào gồm dữ liệu được truyền trực tiếp và ngữ cảnh ảnh hưởng đến quyết định xử lý. Một yêu cầu có thể không truyền một giá trị trong payload nhưng chức năng vẫn phụ thuộc vào giá trị đó, chẳng hạn danh tính người dùng đăng nhập, quyền truy cập, cấu hình hệ thống, thời điểm hiện tại hoặc trạng thái bản ghi đã tồn tại.

### 2.1. Các nhóm đầu vào thường gặp

| Nhóm | Nội dung cần ghi nhận | Ví dụ |
|---|---|---|
| Dữ liệu nghiệp vụ | Trường dữ liệu, kiểu, định dạng, ý nghĩa | Mã sản phẩm, số lượng, địa chỉ giao hàng |
| Tham số điều khiển | Tùy chọn làm thay đổi cách xử lý | Trang, kích thước trang, chế độ xem, cờ xem trước |
| Danh tính và quyền | Ai thực hiện, vai trò và phạm vi được phép | Customer ID, vai trò quản trị viên, quyền tạo đơn |
| Ngữ cảnh hệ thống | Giá trị được lấy từ môi trường hoặc cấu hình | Múi giờ, tiền tệ mặc định, giới hạn số lượng |
| Trạng thái có sẵn | Dữ liệu hiện tại mà xử lý cần đọc | Tồn kho, trạng thái tài khoản, voucher đã sử dụng |
| Tín hiệu bên ngoài | Sự kiện hoặc phản hồi từ hệ thống phụ thuộc | Kết quả xác thực, trạng thái cổng thanh toán |

Với từng đầu vào, nên ghi tối thiểu:

- Tên trường hoặc nguồn dữ liệu.
- Ý nghĩa nghiệp vụ và nơi cung cấp.
- Kiểu dữ liệu, định dạng, đơn vị đo và quy tắc chuẩn hóa.
- Bắt buộc hay tùy chọn; giá trị mặc định nếu bị bỏ trống.
- Miền giá trị hợp lệ, giới hạn dưới/trên và các lớp dữ liệu không hợp lệ.
- Điều kiện phụ thuộc với trường khác.
- Quy tắc quyền truy cập và dữ liệu nhạy cảm.
- Cách hệ thống phản hồi khi thiếu, sai định dạng hoặc mâu thuẫn.

Không nên chỉ ghi “số lượng là số nguyên”. Cần biết số lượng có bắt buộc lớn hơn 0 không, giới hạn tối đa là bao nhiêu, có cho phép giá trị rất lớn không và hệ thống xử lý số vượt giới hạn thế nào. Những chi tiết này tạo ra cơ sở để thiết kế phân lớp tương đương và kiểm thử giá trị biên.

### 2.2. Phân biệt đầu vào bắt buộc, tùy chọn và được suy ra

Ba loại đầu vào này thường bị nhầm lẫn:

- **Bắt buộc:** yêu cầu phải cung cấp hoặc hệ thống phải có trước khi xử lý, ví dụ danh sách sản phẩm trong yêu cầu tạo đơn.
- **Tùy chọn:** có thể bỏ qua; nếu bỏ qua, hệ thống áp dụng mặc định hoặc thực hiện một nhánh xử lý được xác định, ví dụ ghi chú giao hàng.
- **Được suy ra:** hệ thống lấy từ ngữ cảnh hoặc tính từ dữ liệu khác, ví dụ **customerId** lấy từ phiên đăng nhập thay vì tin vào một trường do client gửi.

Với trường tùy chọn, phải xác định khác biệt giữa không gửi trường, gửi **null**, gửi chuỗi rỗng và gửi giá trị mặc định. Các biểu diễn này có thể mang ý nghĩa khác nhau. Với dữ liệu được suy ra, cần kiểm tra nguồn dữ liệu đáng tin cậy và quyền truy cập. Ví dụ, nếu người dùng có thể sửa **customerId** trong payload để tạo đơn dưới danh tính người khác, đây là lỗi phân quyền nghiêm trọng.

### 2.3. Kiểm tra miền giá trị và quan hệ giữa các đầu vào

Mỗi trường riêng lẻ có thể hợp lệ nhưng tổ hợp của chúng vẫn không hợp lệ. Vì vậy, phân tích cần xem cả quy tắc trên từng trường và quy tắc giữa các trường.

Ví dụ:

- Ngày kết thúc phải sau ngày bắt đầu.
- Số lượng đặt không được vượt quá tồn kho có thể bán.
- Mã giảm giá chỉ dùng được với một số nhóm sản phẩm.
- Địa chỉ giao hàng phải thuộc khu vực dịch vụ hỗ trợ.
- Tổng số lượng của các dòng hàng phải nằm trong giới hạn của một đơn.

Các quan hệ này là cơ sở để lập bảng quyết định hoặc chọn các tổ hợp cần kiểm tra. Khi có nhiều điều kiện, hãy xác định rõ điều kiện nào độc lập, điều kiện nào phụ thuộc và kết quả mong đợi khi nhiều điều kiện cùng không đạt.

## 3. Liệt kê đầu ra

Đầu ra cần được mô tả đủ để người kiểm thử biết phải quan sát điều gì và so sánh với kỳ vọng nào. Đầu ra không chỉ là một thông báo “thành công” hoặc “thất bại”; nó có thể bao gồm cấu trúc dữ liệu, mã trạng thái, mã lỗi, thông tin phân trang, tệp, sự kiện hoặc kết quả xử lý bất đồng bộ.

### 3.1. Đầu ra thành công

Với mỗi nhánh thành công, hãy xác định:

- Cấu trúc và tên trường được trả về.
- Kiểu dữ liệu, định dạng, đơn vị và độ chính xác.
- Giá trị được tính, chuyển đổi hoặc chuẩn hóa như thế nào.
- Trường nào luôn có, trường nào chỉ xuất hiện trong điều kiện nhất định.
- Mã phản hồi hoặc trạng thái hoàn tất.
- Thời điểm kết quả sẵn sàng và cách truy vấn lại nếu xử lý bất đồng bộ.

Ví dụ, phản hồi tạo đơn có thể gồm **orderId**, **status**, **totalAmount** và **currency**. Cần làm rõ **totalAmount** đã bao gồm phí vận chuyển hay thuế chưa, tiền tệ lấy từ đâu và trạng thái ban đầu là gì. Nếu chỉ kiểm tra phản hồi có trường **totalAmount**, test case vẫn có thể bỏ lọt lỗi tính tiền.

### 3.2. Đầu ra lỗi và trường hợp không thành công

Với từng điều kiện từ chối, nên xác định:

- Mã lỗi ổn định để máy khách có thể xử lý.
- Mã HTTP hoặc loại kết quả tương ứng nếu có API.
- Thông báo cho người dùng và thông tin chẩn đoán cho hệ thống.
- Trường lỗi nào được trả về khi có nhiều trường không hợp lệ.
- Có trả về lỗi đầu tiên hay danh sách tất cả lỗi.
- Có tiết lộ dữ liệu nhạy cảm hoặc thông tin nội bộ không.
- Hệ thống có giữ lại thay đổi nào trước khi trả lỗi không.

Ví dụ, nếu sản phẩm không tồn tại, API có thể trả mã **PRODUCT_NOT_FOUND**. Nếu số lượng vượt tồn kho, API có thể trả **INSUFFICIENT_STOCK**. Cần biết lỗi nào được ưu tiên nếu một yêu cầu đồng thời có cả mã sản phẩm sai và số lượng không hợp lệ. Quy tắc này ảnh hưởng đến tính ổn định của API và cách viết assertion trong test.

### 3.3. Đầu ra đồng bộ và bất đồng bộ

Một chức năng đồng bộ thường trả kết quả xử lý ngay trong phản hồi. Một chức năng bất đồng bộ có thể trả mã yêu cầu hoặc mã tác vụ trước khi kết quả cuối cùng sẵn sàng. Trong trường hợp đó, cần xác định:

- Trạng thái ban đầu của tác vụ.
- Cách truy vấn hoặc nhận thông báo khi hoàn tất.
- Các trạng thái trung gian và trạng thái kết thúc.
- Thời gian chờ tối đa và cách xử lý timeout.
- Cách biểu diễn lỗi phát sinh sau khi phản hồi ban đầu đã thành công.

Ví dụ, API tạo báo cáo có thể trả **202 Accepted** cùng **jobId**. Điều này chỉ xác nhận tác vụ đã được tiếp nhận. Test case cần truy vấn theo **jobId** để xác minh tác vụ chuyển sang **COMPLETED** và tệp báo cáo có thể tải xuống; nếu tác vụ chuyển sang **FAILED**, cần kiểm tra mã lỗi hoặc thông tin thất bại đã được quy định.

## 4. Liệt kê trạng thái và chuyển trạng thái

Trạng thái biểu thị tình trạng hiện tại của một đối tượng hoặc tiến trình. Nó giúp xác định thao tác nào được phép, điều kiện nào phải thỏa mãn và kết quả nào được kỳ vọng ở mỗi thời điểm.

### 4.1. Xác định trạng thái hiện tại và trạng thái đích

Với mỗi đối tượng nghiệp vụ, cần lập danh sách:

- Các trạng thái có thể tồn tại.
- Ý nghĩa nghiệp vụ của từng trạng thái.
- Trạng thái ban đầu khi tạo mới.
- Sự kiện hoặc hành động kích hoạt chuyển đổi.
- Điều kiện cho phép chuyển đổi.
- Trạng thái đích sau khi chuyển.
- Vai trò nào được phép thực hiện hành động.
- Trạng thái kết thúc hoặc trạng thái không thể quay lại.

Ví dụ vòng đời đơn hàng có thể gồm **PENDING_PAYMENT**, **CONFIRMED**, **CANCELLED** và **EXPIRED**. Khi tạo đơn, hệ thống đặt trạng thái **PENDING_PAYMENT**. Thanh toán thành công có thể chuyển sang **CONFIRMED**; người dùng hủy hợp lệ có thể chuyển sang **CANCELLED**; hết thời hạn thanh toán có thể chuyển sang **EXPIRED**.

### 4.2. Dùng bảng chuyển trạng thái

Một bảng chuyển trạng thái giúp làm rõ hành động hợp lệ và không hợp lệ:

| Trạng thái hiện tại | Sự kiện / hành động | Điều kiện | Trạng thái kỳ vọng |
|---|---|---|---|
| Chưa tồn tại | Tạo đơn | Dữ liệu hợp lệ, giữ được hàng | **PENDING_PAYMENT** |
| **PENDING_PAYMENT** | Thanh toán thành công | Giao dịch được xác nhận | **CONFIRMED** |
| **PENDING_PAYMENT** | Người dùng hủy | Đơn chưa được xác nhận thanh toán | **CANCELLED** |
| **PENDING_PAYMENT** | Hết hạn thanh toán | Đã quá thời hạn quy định | **EXPIRED** |
| **CONFIRMED** | Yêu cầu hủy | Theo chính sách sau xác nhận | Cần quy tắc riêng được phê duyệt |
| **CANCELLED** | Thanh toán thành công đến muộn | Đơn đã bị hủy | Phải xử lý theo quy tắc thanh toán đến muộn |

Hai dòng cuối là những tình huống cần được làm rõ trong yêu cầu. Không nên tự suy đoán đơn đã xác nhận có được hủy hay giao dịch đến muộn phải hoàn tiền theo cách nào. Khi quy tắc được xác nhận, có thể bổ sung trạng thái đích, tác dụng phụ và kết quả mong đợi.

### 4.3. Kiểm tra cả chuyển đổi hợp lệ và không hợp lệ

Chỉ kiểm tra một luồng thành công không đủ để xác minh máy trạng thái. Cần thiết kế trường hợp cho:

- Mỗi trạng thái ban đầu quan trọng.
- Mỗi chuyển đổi hợp lệ.
- Hành động bị cấm tại trạng thái hiện tại.
- Sự kiện lặp lại, chẳng hạn nhận callback thanh toán hai lần.
- Sự kiện đến sai thứ tự hoặc đến muộn.
- Hai yêu cầu cạnh tranh cùng thay đổi một đối tượng.
- Trạng thái kết thúc và nỗ lực thay đổi sau khi kết thúc.

Ví dụ, gửi sự kiện thanh toán thành công hai lần không nên làm tăng số lần ghi nhận thanh toán hoặc phát sinh xác nhận đơn hàng hai lần. Nếu người dùng hủy đơn cùng lúc với callback thanh toán, hệ thống phải có quy tắc giải quyết xung đột rõ ràng. Đây là điểm giao nhau giữa kiểm thử trạng thái, tính nhất quán dữ liệu và tác dụng phụ.

## 5. Liệt kê tác dụng phụ

Tác dụng phụ là các thay đổi hoặc hành động phát sinh ngoài giá trị trả về trực tiếp. Chúng có thể xảy ra trong cùng giao dịch hoặc được xử lý bất đồng bộ sau đó. Tác dụng phụ thường là nơi xuất hiện lỗi khó nhận ra vì phản hồi chính vẫn có vẻ đúng.

### 5.1. Nhóm tác dụng phụ phổ biến

| Nhóm | Ví dụ | Bằng chứng có thể kiểm tra |
|---|---|---|
| Lưu trữ dữ liệu | Tạo, cập nhật, xóa bản ghi | Truy vấn dữ liệu, API đọc lại, lịch sử thay đổi |
| Tài nguyên nghiệp vụ | Giữ hàng, trừ điểm, tiêu thụ hạn mức | Số dư, số lượng khả dụng, bản ghi reservation |
| Tài chính | Tạo giao dịch, giữ tiền, hoàn tiền | Mã giao dịch, sổ cái, trạng thái thanh toán |
| Tích hợp | Gọi API bên ngoài, phát sự kiện | Request log, event log, kết quả từ hệ thống phụ thuộc |
| Thông báo | Gửi email, SMS, push notification | Bản ghi gửi, message ID, trạng thái nhà cung cấp |
| Bộ nhớ đệm và tìm kiếm | Xóa cache, cập nhật chỉ mục | Giá trị cache, kết quả truy vấn tìm kiếm |
| Kiểm toán và quan sát | Ghi audit log, metric, trace | Audit record, log, metric, trace ID |

Không phải mọi log kỹ thuật đều là tác dụng phụ nghiệp vụ. Tuy nhiên, nếu yêu cầu quy định phải ghi lịch sử thay đổi, nhật ký kiểm toán trở thành đầu ra cần xác minh. Hãy phân biệt yêu cầu sản phẩm với chi tiết triển khai để chọn bằng chứng phù hợp.

### 5.2. Xác định điều kiện và số lần xảy ra

Với mỗi tác dụng phụ, cần ghi:

- Tác nhân hoặc hệ thống nhận tác động.
- Điều kiện kích hoạt.
- Thời điểm xảy ra: trước, trong hay sau khi phản hồi.
- Số lần được phép xảy ra.
- Dữ liệu được truyền đi.
- Hành vi khi tác dụng phụ thất bại.
- Cách retry, hoàn tác hoặc bù trừ.
- Cách quan sát và xác minh kết quả.

Ví dụ, khi tạo đơn hàng hợp lệ, hệ thống có thể giữ hàng một lần và phát một sự kiện **OrderCreated**. Nếu client gửi lại cùng yêu cầu do timeout, hệ thống không nên tạo đơn mới hoặc giữ hàng lần thứ hai nếu hợp đồng hỗ trợ idempotency. Nếu hệ thống gửi sự kiện theo cơ chế giao ít nhất một lần, consumer cần xử lý sự kiện trùng an toàn; yêu cầu phải chỉ rõ nơi bảo đảm tính duy nhất.

### 5.3. Xác minh tác dụng phụ khi xử lý thất bại

Một câu hỏi quan trọng là: nếu xử lý thất bại ở giữa, những thay đổi nào được phép còn lại?

Ví dụ, hệ thống đã giữ hàng nhưng không thể tạo đơn do lỗi lưu trữ. Yêu cầu cần định nghĩa việc giữ hàng được giải phóng như thế nào. Nếu tạo đơn thành công nhưng gửi thông báo thất bại, đơn hàng có bị hủy hay thông báo được thử gửi lại? Hai trường hợp có chính sách khác nhau và cần test case riêng.

Cũng cần phân biệt:

- **Rollback:** hoàn tác các thay đổi trong một giao dịch có thể khôi phục.
- **Compensation:** thực hiện một hành động nghiệp vụ bù trừ khi các bước đã hoàn tất ở hệ thống khác và không thể rollback trực tiếp.
- **Retry:** thử lại một thao tác thất bại, có kiểm soát số lần và điều kiện.
- **Idempotency:** cùng một yêu cầu được xử lý lặp lại nhưng không tạo thêm hiệu ứng nghiệp vụ ngoài dự kiến.

Những cơ chế này phải được kiểm tra bằng bằng chứng cụ thể. Chẳng hạn, không chỉ xác minh API trả lỗi sau khi thử lại; cần kiểm tra số bản ghi, số lần giữ hàng và số sự kiện thực tế.

## 6. Quy trình phân tích một yêu cầu

Có thể áp dụng quy trình sau cho user story, tiêu chí chấp nhận, hợp đồng API hoặc quy tắc nghiệp vụ.

### Bước 1: Xác định tác nhân, mục tiêu và ranh giới

Ghi ai khởi tạo thao tác, mục tiêu nghiệp vụ là gì, thành phần nào chịu trách nhiệm và hệ thống phụ thuộc nào tham gia. Xác định rõ điểm bắt đầu, điểm kết thúc và các kênh quan sát được.

### Bước 2: Trích xuất đầu vào

Đọc từng câu trong yêu cầu và ghi lại dữ liệu trực tiếp, ngữ cảnh, trạng thái hiện có, cấu hình và tín hiệu bên ngoài. Đánh dấu trường bắt buộc, tùy chọn, mặc định và được suy ra. Ghi kiểu, định dạng, miền giá trị và quan hệ giữa các trường.

### Bước 3: Xác định đầu ra

Liệt kê mọi nhánh thành công và lỗi. Ghi cấu trúc phản hồi, mã kết quả, giá trị được tính, thông báo và kết quả bất đồng bộ. Nêu rõ dữ liệu nào có thể quan sát ngay và dữ liệu nào cần truy vấn sau.

### Bước 4: Lập mô hình trạng thái

Xác định trạng thái ban đầu, các sự kiện, điều kiện chuyển đổi, trạng thái đích và chuyển đổi bị cấm. Tìm trường hợp lặp, sai thứ tự, đến muộn hoặc cạnh tranh.

### Bước 5: Tìm tác dụng phụ

Theo từng nhánh xử lý, xác định dữ liệu được tạo/sửa/xóa, tài nguyên được giữ hoặc tiêu thụ, lời gọi tích hợp, sự kiện và thông báo. Ghi rõ số lần, thời điểm, retry, hoàn tác và bằng chứng.

### Bước 6: Tìm điểm chưa rõ và rủi ro

Đánh dấu các quy tắc chưa có kết quả xác định, mâu thuẫn giữa nguồn yêu cầu hoặc thiếu khả năng quan sát. Đánh giá tác động nếu đầu vào sai, trạng thái chuyển sai hoặc tác dụng phụ xảy ra thừa/thiếu. Gửi câu hỏi để chủ sở hữu nghiệp vụ hoặc kỹ thuật xác nhận.

### Bước 7: Chuyển kết quả thành điều kiện và test case

Mỗi quy tắc đã xác nhận cần liên kết với một hoặc nhiều điều kiện kiểm thử. Chọn kỹ thuật phù hợp: phân lớp tương đương cho nhóm dữ liệu, giá trị biên cho giới hạn, bảng quyết định cho tổ hợp điều kiện, chuyển trạng thái cho vòng đời đối tượng và kiểm thử theo rủi ro cho tác động lớn.

## 7. Ví dụ xuyên suốt: phân tích chức năng tạo đơn hàng

Phần này dùng một hợp đồng minh họa để cho thấy cách bốn nhóm thông tin trở thành cơ sở thiết kế test. Giả sử nghiệp vụ đã xác nhận các quy tắc sau:

- Khách hàng đã đăng nhập có thể tạo đơn từ một giỏ hàng không rỗng.
- Mỗi dòng hàng phải có mã sản phẩm hợp lệ và số lượng nguyên dương.
- Hệ thống chỉ chấp nhận đơn khi có đủ tồn kho cho toàn bộ các dòng hàng.
- Khi tạo thành công, đơn có trạng thái **PENDING_PAYMENT**.
- Hệ thống giữ số lượng hàng tương ứng trong 15 phút.
- Một khóa idempotency cùng nội dung yêu cầu được gửi lại phải trả về cùng đơn hàng, không tạo thêm đơn hoặc giữ hàng lần nữa.
- Sự kiện **OrderCreated** được phát sau khi đơn hàng được ghi nhận thành công.
- Nếu xác thực dữ liệu hoặc giữ hàng thất bại, không được tạo đơn một phần.

Đây là các giả định cụ thể của ví dụ. Trong dự án thực tế, thời hạn giữ hàng, quy tắc tồn kho, cơ chế phát sự kiện và hành vi retry phải lấy từ yêu cầu đã được phê duyệt.

### 7.1. Danh sách đầu vào

| Đầu vào | Nguồn | Quy tắc cần kiểm tra |
|---|---|---|
| Danh tính khách hàng | Phiên đăng nhập/token | Bắt buộc xác thực; không tin **customerId** do client tự khai báo nếu không được phép |
| Danh sách dòng hàng | Request body | Không rỗng; mỗi dòng có mã sản phẩm và số lượng |
| Mã sản phẩm | Từng dòng hàng | Phải tồn tại và được phép bán |
| Số lượng | Từng dòng hàng | Số nguyên dương; không vượt giới hạn và tồn kho |
| Địa chỉ giao hàng | Request body hoặc hồ sơ khách hàng | Phải có theo chính sách; định dạng và khu vực hỗ trợ hợp lệ |
| Khóa idempotency | Header hoặc trường yêu cầu | Phải được xử lý nhất quán khi request được gửi lại |
| Tồn kho hiện tại | Dịch vụ kho | Phải đủ cho toàn bộ đơn theo quy tắc giữ hàng |

Các giá trị cần được thử gồm giỏ hàng rỗng, sản phẩm không tồn tại, số lượng bằng 0, số lượng âm, số lượng bằng tồn kho, số lượng vượt tồn kho và thiếu quyền đăng nhập. Với khóa idempotency, cần kiểm tra khóa mới, khóa đã dùng với cùng payload và khóa đã dùng với payload khác. Trường hợp cuối cần có kết quả được quy định rõ, ví dụ từ chối vì xung đột nội dung.

### 7.2. Danh sách đầu ra

| Nhánh | Đầu ra kỳ vọng |
|---|---|
| Tạo đơn thành công | Mã đơn, trạng thái **PENDING_PAYMENT**, tổng tiền, tiền tệ và thông tin tóm tắt dòng hàng |
| Thiếu xác thực | Kết quả từ chối theo hợp đồng xác thực; không trả dữ liệu đơn hàng |
| Sản phẩm không hợp lệ | Mã lỗi xác định; chỉ ra dòng hàng hoặc mã sản phẩm liên quan nếu được hỗ trợ |
| Số lượng không hợp lệ | Mã lỗi xác định; không tạo đơn |
| Không đủ tồn kho | Kết quả từ chối; thông tin tồn kho theo chính sách công bố |
| Gửi lại cùng khóa và cùng payload | Trả lại định danh/kết quả của đơn đã tạo theo hợp đồng idempotency |
| Gửi lại cùng khóa nhưng payload khác | Từ chối xung đột nếu đây là quy tắc đã xác nhận |

Khi kiểm thử tổng tiền, cần xác minh phép tính trên từng dòng và toàn đơn, quy tắc làm tròn, thuế, phí vận chuyển và giảm giá nếu những yếu tố đó thuộc phạm vi chức năng. Nếu yêu cầu chưa định nghĩa cách tính, cần làm rõ trước khi kết luận một giá trị là đúng.

### 7.3. Danh sách trạng thái

| Trạng thái | Sự kiện | Điều kiện | Kết quả |
|---|---|---|---|
| Chưa có đơn | Tạo đơn | Đầu vào hợp lệ, giữ đủ hàng | Tạo đơn **PENDING_PAYMENT** |
| **PENDING_PAYMENT** | Thanh toán thành công | Cổng thanh toán xác nhận | Chuyển sang **CONFIRMED** |
| **PENDING_PAYMENT** | Hết 15 phút | Chưa hoàn tất thanh toán | Chuyển sang **EXPIRED** và giải phóng hàng theo quy tắc |
| **PENDING_PAYMENT** | Khách hàng hủy | Được phép hủy | Chuyển sang **CANCELLED** và giải phóng hàng |
| **CONFIRMED** | Hủy đơn | Theo chính sách sau xác nhận | Cần quy tắc riêng |
| **EXPIRED** | Callback thanh toán đến muộn | Đơn đã hết hạn | Cần quy tắc xử lý giao dịch đến muộn |

Các trường hợp kiểm thử gồm tạo đơn ở trạng thái ban đầu, thanh toán thành công, hết hạn, hủy hợp lệ, cố thanh toán hoặc hủy ở trạng thái không cho phép, callback lặp và callback đến muộn. Với các nhánh chưa có quy tắc, cần ghi nhận là điểm cần xác nhận thay vì tự tạo kỳ vọng.

### 7.4. Danh sách tác dụng phụ

| Tác dụng phụ | Khi nào xảy ra | Cách xác minh |
|---|---|---|
| Ghi bản ghi đơn hàng | Khi tạo đơn thành công | Đọc lại đơn theo **orderId**; kiểm tra dữ liệu và trạng thái |
| Giữ tồn kho | Khi đủ điều kiện tạo đơn | Kiểm tra reservation và số lượng khả dụng |
| Phát **OrderCreated** | Sau khi đơn được ghi nhận | Kiểm tra event log, payload và số lần phát |
| Giải phóng hàng | Khi đơn hủy hoặc hết hạn theo quy tắc | Kiểm tra reservation đã đóng và tồn kho khả dụng được phục hồi |
| Ghi nhận khóa idempotency | Khi tiếp nhận request | Kiểm tra request lặp không tạo đơn hoặc reservation trùng |

Cần kiểm tra cả trường hợp không được phép tạo tác dụng phụ. Ví dụ, request thiếu xác thực hoặc có số lượng âm không được tạo bản ghi đơn, không được giữ hàng và không được phát **OrderCreated**. Đây là những assertion quan trọng tương đương với kiểm tra thông báo lỗi.

### 7.5. Từ danh sách sang test case

| ID | Tình huống / dữ liệu | Kiểm tra đầu ra | Kiểm tra trạng thái và tác dụng phụ |
|---|---|---|---|
| TC-ORD-01 | Người dùng hợp lệ, giỏ hàng có sản phẩm và đủ tồn kho | Trả **orderId**, tổng tiền và **PENDING_PAYMENT** | Có một đơn; giữ đúng số lượng; phát một **OrderCreated** |
| TC-ORD-02 | Giỏ hàng rỗng | Trả lỗi theo hợp đồng | Không tạo đơn, không giữ hàng, không phát sự kiện |
| TC-ORD-03 | Số lượng bằng 0 | Trả lỗi dữ liệu không hợp lệ | Không tạo thay đổi nghiệp vụ |
| TC-ORD-04 | Số lượng đúng bằng tồn kho khả dụng | Thành công nếu quy tắc cho phép giữ toàn bộ | Giữ đúng số lượng; tồn kho khả dụng còn lại bằng 0 |
| TC-ORD-05 | Số lượng lớn hơn tồn kho một đơn vị | Trả lỗi không đủ hàng | Không tạo đơn một phần; không để reservation dở dang |
| TC-ORD-06 | Cùng idempotency key và cùng payload được gửi lại | Trả kết quả của đơn đã tạo theo hợp đồng | Chỉ một đơn, một lần giữ hàng nghiệp vụ |
| TC-ORD-07 | Cùng idempotency key nhưng payload khác | Trả lỗi xung đột nếu quy tắc đã xác nhận | Không tạo đơn thứ hai |
| TC-ORD-08 | Tạo đơn thành công rồi để hết thời hạn giữ hàng | Truy vấn thấy trạng thái **EXPIRED** | Reservation được giải phóng đúng một lần |
| TC-ORD-09 | Request không có quyền tạo đơn | Trả lỗi xác thực/phân quyền | Không ghi đơn, không giữ hàng, không phát sự kiện |

Bộ trường hợp này kiểm tra đồng thời bốn góc nhìn. Một test case có thể có nhiều assertion, nhưng cần giữ chúng rõ ràng để khi thất bại biết đó là lỗi phản hồi, lỗi trạng thái hay lỗi tác dụng phụ. Với kiểm thử tích hợp, nên lưu định danh đơn, reservation và sự kiện để có thể đối chiếu các thành phần.

## 8. Chuyển danh sách thành kỹ thuật thiết kế test

Bốn danh sách là dữ liệu đầu vào cho việc chọn kỹ thuật. Mỗi kỹ thuật phù hợp với một dạng cấu trúc khác nhau:

| Thông tin đã liệt kê | Kỹ thuật thường phù hợp | Ví dụ |
|---|---|---|
| Đầu vào có miền giá trị | Phân lớp tương đương | Số lượng hợp lệ và không hợp lệ |
| Đầu vào có giới hạn | Phân tích giá trị biên | Số lượng 0, 1, mức tối đa và vượt tối đa |
| Nhiều đầu vào ảnh hưởng một quyết định | Bảng quyết định | Đã đăng nhập, sản phẩm hợp lệ, đủ hàng, địa chỉ hỗ trợ |
| Trạng thái và sự kiện | Kiểm thử chuyển trạng thái | Đơn chờ thanh toán chuyển sang xác nhận, hủy hoặc hết hạn |
| Tác dụng phụ có hậu quả lớn | Kiểm thử theo rủi ro | Giữ hàng trùng, phát sự kiện trùng, không giải phóng hàng |
| Hành vi phụ thuộc retry hoặc xử lý đồng thời | Kiểm thử tích hợp, idempotency và cạnh tranh | Gửi lại cùng request; hai request cùng đặt số lượng cuối cùng |

Không cần áp dụng mọi kỹ thuật cho mọi yêu cầu. Hãy chọn kỹ thuật theo đặc điểm dữ liệu, logic quyết định, vòng đời đối tượng và hậu quả của lỗi. Một trường mô tả ít rủi ro có thể chỉ cần kiểm tra định dạng cơ bản; tác dụng phụ ảnh hưởng tiền hoặc tồn kho cần kiểm tra sâu hơn và có bằng chứng từ hệ thống liên quan.

## 9. Mẫu ghi nhận để truy vết

Có thể dùng bảng sau trong tài liệu phân tích yêu cầu hoặc hệ thống quản lý kiểm thử. Mỗi dòng mô tả một hành vi hoặc một quy tắc có thể kiểm chứng.

| Trường ghi nhận | Nội dung cần điền |
|---|---|
| Requirement ID | Mã yêu cầu hoặc tiêu chí chấp nhận nguồn |
| Actor / Trigger | Ai hoặc sự kiện nào khởi tạo xử lý |
| Input | Trường, nguồn, kiểu, bắt buộc/tùy chọn, miền giá trị |
| Preconditions | Trạng thái và điều kiện phải có trước khi chạy |
| Output | Phản hồi thành công, phản hồi lỗi, mã kết quả |
| State transition | Trạng thái trước, sự kiện, điều kiện, trạng thái sau |
| Side effects | Dữ liệu thay đổi, tài nguyên, tích hợp, sự kiện, thông báo |
| Failure behavior | Điều xảy ra khi từng bước hoặc phụ thuộc thất bại |
| Observability | Nơi lấy bằng chứng và cách xác minh |
| Risk / Priority | Tác động, khả năng xảy ra và mức ưu tiên |
| Test condition / Test case | Liên kết đến điều kiện và trường hợp kiểm thử |

Mẫu này giúp truy ngược từ test case về yêu cầu và từ yêu cầu đến bằng chứng. Khi một trường hợp thất bại, nhóm có thể xác định phần nào của hợp đồng bị vi phạm. Khi yêu cầu thay đổi, các liên kết cho biết cần xem lại đầu vào, đầu ra, trạng thái, tác dụng phụ và những test case liên quan.

## 10. Những điểm dễ bỏ sót

| Điểm dễ bỏ sót | Vì sao gây rủi ro | Câu hỏi kiểm tra |
|---|---|---|
| Ngữ cảnh không nằm trong payload | Kết quả phụ thuộc quyền, cấu hình, thời gian hoặc dữ liệu hiện có | Chức năng còn phụ thuộc nguồn nào ngoài request? |
| Giá trị mặc định | Bỏ trường có thể tạo hành vi khác với gửi giá trị rỗng | Không gửi, **null**, chuỗi rỗng và giá trị mặc định có khác nhau không? |
| Nhánh lỗi | Chỉ mô tả luồng thành công khiến test không có oracle cho trường hợp từ chối | Mỗi điều kiện không hợp lệ trả kết quả gì và có thay đổi dữ liệu không? |
| Trạng thái trung gian | Xử lý bất đồng bộ có thể bị kẹt hoặc chuyển sai thứ tự | Có trạng thái chờ, timeout, retry và trạng thái kết thúc nào? |
| Tác dụng phụ lặp | Retry hoặc callback trùng có thể tạo hiệu ứng nhiều lần | Cùng một yêu cầu hoặc sự kiện đến nhiều lần thì số lần tác động là bao nhiêu? |
| Thất bại một phần | Một dịch vụ thành công, dịch vụ khác thất bại có thể để lại dữ liệu không nhất quán | Thay đổi nào được rollback hoặc bù trừ? |
| Khả năng quan sát | Không có bằng chứng thì không thể xác minh hành vi ngoài phản hồi | Có API đọc lại, log, event hoặc mã tương quan nào để kiểm tra? |
| Đồng thời | Hai yêu cầu riêng lẻ đều đúng nhưng chạy cùng lúc có thể phá vỡ bất biến | Điều gì xảy ra khi hai thao tác tranh cùng một tài nguyên? |

Đặc biệt, cần xác định các bất biến nghiệp vụ: những điều kiện luôn phải đúng sau mọi thao tác hợp lệ. Ví dụ, số lượng đã giữ không được vượt tồn kho có thể bán; một khóa idempotency không tạo nhiều đơn; một đơn không thể vừa ở trạng thái **CONFIRMED** vừa **CANCELLED**. Bất biến giúp thiết kế kiểm thử có mục tiêu rõ ràng cho các tình huống đồng thời, retry và lỗi một phần.

## 11. Checklist rà soát trước khi thiết kế test case

**Đầu vào**
- Đã liệt kê dữ liệu trực tiếp, ngữ cảnh, quyền, cấu hình và trạng thái có sẵn chưa?
- Đã xác định kiểu, định dạng, đơn vị, giá trị mặc định và miền hợp lệ chưa?
- Đã phân biệt trường bắt buộc, tùy chọn và được suy ra chưa?
- Đã xác định quan hệ và phụ thuộc giữa các trường chưa?

**Đầu ra**
- Đã mô tả nhánh thành công, nhánh lỗi và kết quả bất đồng bộ chưa?
- Đã xác định cấu trúc, mã kết quả, độ chính xác và thời điểm sẵn sàng chưa?
- Đã nêu quy tắc khi có nhiều lỗi cùng lúc chưa?

**Trạng thái**
- Đã liệt kê trạng thái ban đầu, trạng thái trung gian và trạng thái kết thúc chưa?
- Đã xác định sự kiện, điều kiện và quyền cho từng chuyển đổi chưa?
- Đã xét chuyển đổi bị cấm, sự kiện lặp, đến muộn và cạnh tranh chưa?

**Tác dụng phụ**
- Đã liệt kê thay đổi dữ liệu, tài nguyên, tích hợp, sự kiện và thông báo chưa?
- Đã xác định thời điểm, số lần và điều kiện phát sinh chưa?
- Đã quy định retry, idempotency, rollback hoặc compensation chưa?
- Đã xác định bằng chứng để kiểm tra tác dụng phụ thành công và trường hợp không được phép xảy ra chưa?

**Truy vết và rủi ro**
- Mỗi quy tắc đã có mã hoặc liên kết về nguồn yêu cầu chưa?
- Các điểm chưa rõ đã được ghi thành câu hỏi cần xác nhận chưa?
- Các tác dụng phụ có hậu quả lớn đã được đánh giá rủi ro và ưu tiên kiểm tra chưa?
- Có thể truy từ yêu cầu đến test condition, test case và kết quả thực thi không?

## 12. Kết luận

Liệt kê đầu vào, đầu ra, trạng thái và tác dụng phụ giúp người kiểm thử nhìn một chức năng như một hợp đồng hành vi đầy đủ. Đầu vào cho biết hệ thống nhận và dựa vào dữ liệu nào. Đầu ra xác định kết quả có thể quan sát. Trạng thái mô tả vòng đời và các chuyển đổi được phép. Tác dụng phụ cho biết dữ liệu, tài nguyên và hệ thống liên quan bị tác động ra sao.

Khi bốn nhóm thông tin được mô tả rõ, người kiểm thử có thể xác định điều kiện kiểm thử, chọn kỹ thuật phù hợp và viết test case có kết quả mong đợi cụ thể. Việc duy trì truy vết từ yêu cầu đến bằng chứng thực thi giúp phát hiện khoảng trống, đánh giá tác động khi thay đổi và tập trung kiểm thử vào những hành vi có rủi ro cao.
