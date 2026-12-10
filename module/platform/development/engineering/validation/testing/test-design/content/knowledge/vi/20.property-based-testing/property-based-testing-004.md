# Ràng buộc dữ liệu hợp lệ và nguy cơ lọc bỏ quá nhiều mẫu

## Mục tiêu và phạm vi

Kiểm thử dựa thuộc tính (Property-Based Testing – PBT) tạo nhiều dữ liệu đầu vào theo một chiến lược sinh mẫu, thực thi hệ thống và kiểm tra các thuộc tính phải luôn đúng. Thay vì chỉ chuẩn bị một số ví dụ cố định, người kiểm thử mô tả miền dữ liệu, quan hệ giữa các trường và quy tắc nghiệp vụ để công cụ có thể tạo nhiều trường hợp khác nhau, bao gồm cả những tổ hợp khó nghĩ ra bằng tay.

Một phần quan trọng của PBT là xác định dữ liệu nào hợp lệ cho từng mục tiêu kiểm thử. Dữ liệu có thể cần đúng kiểu, nằm trong miền giá trị, thỏa quan hệ giữa các trường, tham chiếu đến thực thể tồn tại hoặc tuân theo trạng thái nghiệp vụ. Tuy nhiên, nếu áp dụng quá nhiều điều kiện lọc, công cụ có thể loại bỏ phần lớn mẫu được sinh ra. Khi đó, test chạy rất lâu, không đạt đủ số mẫu, chỉ còn một nhóm dữ liệu hẹp hoặc bỏ qua chính những trường hợp lỗi mà nhóm cần tìm.

Trong phạm vi **VALIDATION_TESTING_TEST_DESIGN**, bài học tập trung vào cách đặc tả ràng buộc dữ liệu hợp lệ, phân biệt điều kiện tiền đề với thuộc tính cần kiểm tra, chọn cách sinh dữ liệu phù hợp và theo dõi tỷ lệ mẫu bị loại. Người kiểm thử cần bảo đảm mỗi ràng buộc có nguồn và mục đích rõ ràng. Một điều kiện chỉ nên loại mẫu khi mẫu đó thực sự nằm ngoài miền của mục tiêu đang kiểm tra. Nếu hệ thống phải nhận và từ chối dữ liệu sai, dữ liệu đó cần được giữ trong một nhóm kiểm thử âm riêng.

Sau bài học, người học có thể:

- Giải thích vai trò của miền dữ liệu và ràng buộc trong PBT.
- Phân biệt dữ liệu hợp lệ, dữ liệu không hợp lệ và dữ liệu chưa xác định theo mục tiêu kiểm thử.
- Phân loại ràng buộc kiểu, miền giá trị, quan hệ, nghiệp vụ, trạng thái và môi trường.
- Viết điều kiện tiền đề có thể kiểm tra và truy vết đến yêu cầu.
- Phân biệt precondition, assumption, generator constraint và property oracle.
- Chọn giữa sinh dữ liệu có cấu trúc, sinh phụ thuộc và lọc mẫu.
- Nhận biết nguy cơ khi tỷ lệ mẫu bị loại quá cao.
- Đo tỷ lệ chấp nhận, tỷ lệ loại và phân bố mẫu thực tế.
- Phát hiện constraint mâu thuẫn, quá chặt hoặc loại nhầm lớp dữ liệu quan trọng.
- Thiết kế generator cho cả miền hợp lệ và các lớp đầu vào không hợp lệ.
- Duy trì các giá trị biên, trường hợp hiếm và tổ hợp rủi ro.
- Bảo đảm shrinker vẫn tạo được ví dụ nhỏ hơn nhưng hợp lệ cho mục tiêu.
- Báo cáo rõ phạm vi, giới hạn và chất lượng của dữ liệu sinh.

## 1. Ràng buộc dữ liệu trong property-based testing

PBT bắt đầu từ một thuộc tính cần đúng với nhiều đầu vào. Công cụ sinh dữ liệu để tìm phản ví dụ (counterexample) làm thuộc tính bị vi phạm. Chất lượng của kết quả phụ thuộc vào ba yếu tố:

1. Generator tạo được dữ liệu phù hợp với mục tiêu.
2. Property mô tả đúng hành vi cần xác minh.
3. Miền dữ liệu và ràng buộc không vô tình loại mất các trường hợp có giá trị.

Ví dụ, một hàm tính tổng đơn hàng nhận danh sách mặt hàng, số lượng, đơn giá và mức giảm giá. Generator cần tạo dữ liệu có cấu trúc đúng để hàm có thể xử lý. Nhưng nếu generator chỉ tạo đơn có một mặt hàng, số lượng bằng 1 và giảm giá bằng 0, test có thể chạy hàng nghìn lần mà không kiểm tra được các quan hệ quan trọng.

### 1.1. Miền dữ liệu (Input Domain)

Miền dữ liệu là tập các giá trị mà một đầu vào hoặc tổ hợp đầu vào có thể nhận trong phạm vi kiểm thử.

Ví dụ:

- quantity là số nguyên dương.
- unit_price là số tiền không âm.
- currency thuộc danh sách tiền tệ được hỗ trợ.
- items là danh sách có số phần tử trong giới hạn được quy định.
- delivery_date không sớm hơn order_date.
- customer_id tham chiếu đến một khách hàng hợp lệ trong fixture.

Miền dữ liệu có thể rất lớn hoặc vô hạn. Với số nguyên, miền có thể là mọi giá trị từ 0 đến giới hạn kiểu dữ liệu. Với chuỗi, miền có thể gồm mọi chuỗi Unicode thỏa độ dài và định dạng. PBT không nhất thiết duyệt hết miền; generator chọn mẫu theo chiến lược đã định.

### 1.2. Ràng buộc (Constraint)

Ràng buộc là điều kiện giới hạn giá trị hoặc quan hệ giữa các giá trị. Ví dụ:

- 0 < quantity <= max_quantity.
- discount_amount <= subtotal.
- start_date <= end_date.
- Nếu payment_method là WALLET thì wallet_account_id phải có giá trị.
- Nếu account_status là LOCKED thì login_allowed phải là false.
- Tổng phân bổ cho các dòng phải bằng tổng yêu cầu phân bổ.

Một ràng buộc có thể xuất phát từ kiểu dữ liệu, hợp đồng API, yêu cầu nghiệp vụ, cấu trúc dữ liệu hoặc điều kiện thiết lập môi trường.

### 1.3. Dữ liệu hợp lệ phụ thuộc mục tiêu kiểm thử

Không có một tập dữ liệu hợp lệ duy nhất cho mọi test.

Ví dụ, amount = -1 có thể không hợp lệ cho luồng xử lý thanh toán thành công, nhưng lại là đầu vào hoàn toàn cần thiết cho test xác minh API từ chối số tiền âm.

Tương tự:

- Một user_id không tồn tại không hợp lệ khi kiểm tra luồng tạo đơn thành công.
- Cùng user_id đó lại hữu ích khi kiểm tra phản hồi cho tham chiếu không tồn tại.
- Một ngày kết thúc trước ngày bắt đầu không hợp lệ cho luồng đặt lịch thành công.
- Nhưng đó là trường hợp âm cần kiểm tra để bảo đảm hệ thống từ chối khoảng ngày sai.

Vì vậy, phải ghi rõ miền dữ liệu theo mục tiêu:

- **Generator hợp lệ:** tạo dữ liệu được kỳ vọng đi qua luồng xử lý bình thường.
- **Generator âm:** tạo dữ liệu sai có chủ đích để kiểm tra xác thực và từ chối.
- **Generator khám phá:** tạo dữ liệu rộng hơn, có thể bao gồm trạng thái hoặc tổ hợp chưa được phân loại, để tìm hành vi bất ngờ.

Không dùng bộ lọc của luồng thành công để loại mọi đầu vào âm khỏi toàn bộ chiến dịch kiểm thử.

## 2. Phân loại ràng buộc dữ liệu

Phân loại ràng buộc giúp xác định nguồn, nơi áp dụng và cách kiểm tra chúng.

### 2.1. Ràng buộc kiểu và cấu trúc

Xác định dạng dữ liệu và cấu trúc tối thiểu:

- Số nguyên, số thực, chuỗi, boolean, enum.
- Mảng hoặc danh sách.
- Đối tượng lồng nhau.
- Trường bắt buộc và trường tùy chọn.
- Kiểu nullability.
- Định dạng ngày giờ, mã định danh hoặc số tiền.

Ví dụ một request tạo đơn có cấu trúc gồm customer_id, items và shipping_address. Generator hợp lệ phải tạo đối tượng theo schema. Generator âm có thể bỏ trường bắt buộc, gửi sai kiểu hoặc dùng cấu trúc lồng nhau không đúng để kiểm tra validation.

Không nên xem mọi lỗi cấu trúc là cùng một lớp. Thiếu trường, null, chuỗi rỗng và sai kiểu có thể kích hoạt các nhánh xử lý khác nhau.

### 2.2. Ràng buộc miền giá trị

Ràng buộc miền xác định giới hạn hoặc tập giá trị cho một trường:

- quantity từ 1 đến max_quantity.
- username có độ dài theo quy định.
- percentage trong khoảng 0 đến 100.
- status thuộc tập enum đã công bố.
- file_size không vượt giới hạn.

Các giới hạn cần xác định toán tử chính xác. Ví dụ 0 <= discount <= 100 khác với 0 < discount < 100. Đơn vị cũng phải rõ: byte hay kilobyte, giây hay mili giây, phần trăm nguyên hay số thập phân.

### 2.3. Ràng buộc quan hệ giữa trường

Nhiều lỗi chỉ xuất hiện khi xét nhiều trường cùng lúc:

- start_date <= end_date.
- paid_amount <= order_total.
- available_stock >= reserved_stock.
- min_price <= max_price.
- Nếu has_discount = true thì discount_code không được rỗng.
- Nếu shipping_method = EXPRESS thì destination phải thuộc khu vực hỗ trợ.

Ràng buộc quan hệ thường là nơi generator lọc quá nhiều mẫu nếu các trường được sinh độc lập rồi mới kiểm tra quan hệ.

### 2.4. Ràng buộc nghiệp vụ

Ràng buộc nghiệp vụ diễn đạt quy tắc của sản phẩm:

- Chỉ tài khoản Active mới được đăng nhập.
- Chỉ Admin có quyền phê duyệt.
- Đơn đã bàn giao không được hủy theo luồng thông thường.
- Một giao dịch không được ghi nhận thu tiền hai lần.
- Người dùng chỉ được đặt số lượng trong hạn mức của loại tài khoản.

Cần liên kết mỗi ràng buộc với Requirement ID, Rule ID hoặc quyết định đã được phê duyệt. Không suy ra chính sách từ hành vi hiện tại của implementation nếu chưa có căn cứ.

### 2.5. Ràng buộc trạng thái và lịch sử

Với kiểm thử stateful, tính hợp lệ của dữ liệu phụ thuộc vào trạng thái và chuỗi sự kiện trước đó.

Ví dụ:

- Chỉ có thể hoàn tiền khi giao dịch đã được thanh toán.
- Chỉ có thể retry khi giao dịch đang ở trạng thái cho phép retry.
- Một phiên đã hết hạn không thể dùng để xác nhận thao tác.
- Số lần thử phải phù hợp với lịch sử request đã ghi nhận.

Generator cho stateful testing cần duy trì mô hình trạng thái riêng để chỉ sinh hành động hợp lệ cho luồng đang kiểm tra. Một generator khác có thể cố ý sinh hành động sai thứ tự để kiểm tra hệ thống từ chối.

### 2.6. Ràng buộc môi trường và fixture

Một số dữ liệu chỉ hợp lệ khi môi trường có tài nguyên tương ứng:

- customer_id phải tồn tại trong database test.
- Mã tiền tệ phải được bật trong cấu hình.
- File tham chiếu phải có trong storage giả lập.
- Tài khoản phải có quyền hoặc trạng thái đã thiết lập.
- Dịch vụ ngoài phải được stub với phản hồi đã định nghĩa.

Đây là điều kiện thiết lập test. Không nên đánh đồng thiếu fixture với dữ liệu bất khả thi theo nghiệp vụ. Nếu một trường hợp có thể xảy ra trong sản phẩm nhưng test environment chưa có tài nguyên, ghi nhận là setup failure hoặc blocked.

### 2.7. Bảng phân loại

| Loại ràng buộc | Ví dụ | Nguồn cần truy vết | Cách áp dụng |
|---|---|---|---|
| Kiểu/cấu trúc | items là danh sách | API schema | Generator theo schema |
| Miền giá trị | quantity từ 1 đến 20 | Requirement / contract | Generator giới hạn miền |
| Quan hệ | start_date <= end_date | Business rule | Sinh phụ thuộc hoặc constraint |
| Nghiệp vụ | Chỉ Admin được duyệt | Access policy | Generator theo vai trò và negative tests |
| Trạng thái | Chỉ PAID mới được hoàn tiền | State model | Stateful generator |
| Môi trường | customer_id có fixture | Test setup | Fixture factory / setup |
| Thời gian | request trước deadline | SLA / rule | Clock control và time generator |

## 3. Phân biệt precondition, assumption, constraint và property

Bốn khái niệm này có liên hệ nhưng không nên dùng thay thế nhau.

### 3.1. Precondition

Precondition là điều kiện phải được thiết lập trước khi thực hiện test hoặc gọi thao tác.

Ví dụ:

- Database đã có khách hàng thử nghiệm.
- Tài khoản đang ở trạng thái Active.
- Đồng hồ test được cố định tại thời điểm xác định.
- Dịch vụ thanh toán giả lập đã được cấu hình phản hồi.

Precondition thường thuộc test setup. Nếu không thiết lập được, test có thể bị blocked; không nên coi đó là mẫu dữ liệu bị loại do constraint.

### 3.2. Assumption

Assumption là giả định được dùng khi thiết kế hoặc diễn giải test nhưng chưa phải quy tắc đã được xác nhận.

Ví dụ:

- Giả định hệ thống dùng UTC khi lưu thời điểm.
- Giả định một mã giao dịch chỉ thuộc một đơn.
- Giả định dịch vụ ngoài không thay đổi phản hồi trong một lần chạy.

Assumption phải được ghi rõ, đánh giá rủi ro và xác nhận khi cần. Không biến assumption thành constraint cứng mà không thông báo, vì điều đó có thể làm thu hẹp miền dữ liệu sai.

### 3.3. Generator constraint

Generator constraint giới hạn dữ liệu do generator tạo ra để phục vụ một mục tiêu cụ thể.

Ví dụ, khi kiểm tra tính toán tổng tiền cho đơn hợp lệ:

~~~python
quantity = integers(min_value=1, max_value=20)
unit_price = integers(min_value=0, max_value=10_000_000)
~~~

Các giới hạn trên giúp tạo dữ liệu trong miền hợp lệ của luồng tính tiền. Nếu muốn kiểm tra hệ thống từ chối quantity bằng 0 hoặc âm, phải có generator âm riêng.

### 3.4. Property / Oracle

Property là điều phải đúng sau khi chạy hệ thống với dữ liệu được sinh. Nó là tiêu chí kết luận pass/fail.

Ví dụ:

- Tổng tiền không âm.
- Tổng số lượng sau khi lưu bằng tổng số lượng đầu vào.
- Sắp xếp danh sách không làm mất hoặc nhân đôi phần tử.
- Gọi thao tác hoàn tiền hai lần với cùng idempotency key không tạo hai khoản hoàn.
- Một request không đủ quyền không làm thay đổi trạng thái dữ liệu.

Không nên đặt property trùng hoàn toàn với điều kiện generator chỉ để test luôn pass. Nếu generator bảo đảm mọi quantity đều dương và property chỉ kiểm tra quantity > 0, test không xác minh được hệ thống xử lý quantity như thế nào.

### 3.5. Bảng so sánh

| Khái niệm | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| Precondition | Cần chuẩn bị gì trước khi chạy? | Có khách hàng trong DB test |
| Assumption | Điều gì đang được giả định? | Đồng hồ dịch vụ đồng bộ |
| Generator constraint | Generator được phép tạo dữ liệu nào? | quantity từ 1 đến 20 |
| Property / Oracle | Kết quả nào phải luôn đúng? | Tổng tiền lưu bằng kết quả tính độc lập |

## 4. Xây dựng miền dữ liệu hợp lệ

Một miền dữ liệu tốt vừa phản ánh hợp đồng vừa giữ đủ biến thiên để tìm lỗi.

### 4.1. Bắt đầu từ nguồn có thẩm quyền

Thu thập:

- API schema hoặc type definition.
- Requirement và acceptance criteria.
- Quy tắc nghiệp vụ.
- Ràng buộc database.
- State model.
- Giới hạn cấu hình.
- Hợp đồng với dịch vụ ngoài.

Với mỗi ràng buộc, ghi nguồn, phiên bản, phạm vi và người xác nhận. Nếu các nguồn mâu thuẫn, đánh dấu cần làm rõ thay vì tự chọn điều kiện thuận tiện.

### 4.2. Tách miền thành các chiều độc lập

Ví dụ đối tượng đơn hàng:

| Trường | Miền đại diện | Ghi chú |
|---|---|---|
| quantity | 1..20 | Miền luồng đặt hàng hợp lệ |
| unit_price | 0..10.000.000 | Đơn vị tiền nhỏ nhất hoặc đồng theo contract |
| currency | VND, USD | Danh sách được hỗ trợ trong môi trường |
| discount_rate | 0..100 | Phải xác định kiểu và độ chính xác |
| shipping_method | STANDARD, EXPRESS | Có thể phụ thuộc khu vực |
| region | LOCAL, REMOTE | Ảnh hưởng phí giao hàng |
| items | 1..50 phần tử | Cần test riêng danh sách rỗng và vượt giới hạn |

Các giá trị chỉ minh họa. Trong dự án, dùng đúng miền đã phê duyệt.

### 4.3. Đưa quan hệ vào mô hình

Không chỉ định nghĩa miền từng trường. Cần ghi quan hệ:

- discount_amount <= subtotal.
- total = subtotal - discount_amount + shipping_fee.
- EXPRESS chỉ được phép ở region hỗ trợ.
- Mỗi item_id phải duy nhất trong một order nếu contract yêu cầu.
- Tổng quantity không vượt hạn mức.

Một bảng constraint có thể dùng:

| Constraint ID | Biểu thức | Loại | Nguồn | Mục tiêu |
|---|---|---|---|---|
| C-ORD-01 | quantity >= 1 | Miền | REQ-ORD-01 | Luồng tạo đơn hợp lệ |
| C-ORD-02 | discount_amount <= subtotal | Quan hệ | REQ-PRICE-02 | Tính giá |
| C-ORD-03 | EXPRESS implies region_supported | Nghiệp vụ | REQ-SHIP-04 | Chọn giao hàng |
| C-ORD-04 | item_id unique within order | Cấu trúc/nghiệp vụ | API contract | Lưu đơn |

### 4.4. Ràng buộc phải chính xác

Các chi tiết nhỏ có thể làm thay đổi miền:

- Inclusive hay exclusive: >= hay >.
- Giá trị null khác với trường bị bỏ qua.
- Chuỗi rỗng khác với chuỗi chỉ có khoảng trắng.
- Thời điểm có timezone khác với thời điểm không có timezone.
- Số tiền có scale hoặc rounding rule.
- Danh sách rỗng có thể hợp lệ ở một API nhưng không hợp lệ ở API khác.
- Một enum cũ có thể được chấp nhận khi đọc nhưng không được tạo mới.

Không rút gọn các trường hợp này nếu hợp đồng phân biệt chúng.

## 5. Hai cách tạo dữ liệu: sinh có cấu trúc và lọc mẫu

Có hai chiến lược phổ biến để bảo đảm dữ liệu sinh ra thỏa điều kiện.

### 5.1. Sinh có cấu trúc (Constructive Generation)

Generator được thiết kế để tạo dữ liệu hợp lệ ngay từ đầu.

Ví dụ thay vì sinh độc lập subtotal và discount rồi loại nếu discount > subtotal, có thể sinh subtotal trước rồi sinh discount trong khoảng từ 0 đến subtotal.

~~~python
subtotal = integers(min_value=0, max_value=1_000_000)
discount = draw(integers(min_value=0, max_value=subtotal))
net_total = subtotal - discount
~~~

Ưu điểm:

- Tỷ lệ mẫu hợp lệ thường cao.
- Ít lãng phí lần sinh.
- Quan hệ giữa các trường rõ ràng.
- Có thể kiểm soát phân bố dữ liệu và biên.
- Dễ tạo fixture phụ thuộc.

Nhược điểm:

- Generator phức tạp hơn khi có nhiều quan hệ chéo.
- Nếu logic generator sai, có thể vô tình loại cả miền quan trọng.
- Có nguy cơ generator lặp lại cùng một cách hiểu sai như implementation.

Cần review generator độc lập với code sản phẩm và đối chiếu constraint với requirement.

### 5.2. Sinh rồi lọc (Generate and Filter)

Công cụ sinh các trường độc lập, sau đó chỉ giữ mẫu thỏa điều kiện.

~~~python
@given(
    subtotal=integers(min_value=0, max_value=1_000_000),
    discount=integers(min_value=0, max_value=1_000_000),
)
def test_total(subtotal, discount):
    assume(discount <= subtotal)
    ...
~~~

Ưu điểm:

- Dễ viết khi điều kiện đơn giản.
- Có thể dùng lại generator độc lập.
- Hữu ích khi constraint khó biểu diễn trực tiếp trong generator.

Nhược điểm:

- Nhiều mẫu bị loại nếu xác suất thỏa điều kiện thấp.
- Test runner có thể phải thử rất nhiều lần mới có đủ mẫu.
- Phân bố mẫu được chấp nhận có thể lệch so với mục tiêu.
- Các vùng hiếm hoặc biên có thể gần như không xuất hiện.
- Khi constraint không thể thỏa, test có thể bị đánh dấu thiếu mẫu hoặc dừng mà không tìm được phản ví dụ.

### 5.3. Chọn chiến lược theo cấu trúc constraint

| Tình huống | Chiến lược phù hợp |
|---|---|
| Một trường phụ thuộc vào một trường khác | Sinh trường cha trước, sinh trường phụ thuộc sau |
| Quan hệ đơn giản, tỷ lệ chấp nhận cao | Có thể sinh rồi lọc |
| Nhiều quan hệ chéo, tỷ lệ chấp nhận thấp | Generator có cấu trúc hoặc solver hỗ trợ |
| Dữ liệu phụ thuộc database | Fixture factory và generator theo fixture |
| Chuỗi trạng thái | Stateful/model-based generator |
| Đầu vào sai cần kiểm tra từ chối | Generator âm riêng, không lọc bỏ |
| Constraint chưa rõ | Giữ nhãn Unknown và làm rõ trước khi loại |

## 6. Nguy cơ khi lọc bỏ quá nhiều mẫu

Lọc mẫu có thể làm test suite trông hợp lệ nhưng thực tế kiểm tra rất ít dữ liệu.

### 6.1. Tỷ lệ chấp nhận thấp

Giả sử generator tạo độc lập hai số nguyên a và b trong khoảng 1 đến 1.000. Điều kiện là a < b. Xấp xỉ một nửa số mẫu được chấp nhận, nên tỷ lệ loại không quá lớn.

Nhưng nếu có năm biến độc lập và chỉ chấp nhận một vùng rất hẹp, tỷ lệ mẫu hợp lệ có thể giảm mạnh. Ví dụ:

- x trong 1..1.000.000.
- y trong 1..1.000.000.
- z trong 1..1.000.000.
- Chỉ nhận nếu x = y = z.

Nếu sinh độc lập và phân bố đều, xác suất ba giá trị bằng nhau xấp xỉ 1 / 1.000.000². Hầu hết mẫu sẽ bị loại.

Đây là dấu hiệu nên sinh một giá trị rồi gán hoặc suy ra các giá trị phụ thuộc, thay vì sinh ba giá trị độc lập rồi lọc.

### 6.2. Chi phí để đạt số mẫu mong muốn

Gọi p là xác suất một mẫu được chấp nhận. Để có N mẫu hợp lệ, số lần thử kỳ vọng xấp xỉ:

\[
Attempts \approx \frac{N}{p}
\]

Ví dụ:

| Tỷ lệ chấp nhận | Tỷ lệ bị loại | Số lần thử kỳ vọng để có 1.000 mẫu hợp lệ |
|---:|---:|---:|
| 100% | 0% | 1.000 |
| 50% | 50% | 2.000 |
| 10% | 90% | 10.000 |
| 1% | 99% | 100.000 |
| 0,1% | 99,9% | 1.000.000 |

Đây là ước lượng theo xác suất chấp nhận ổn định. Thực tế còn phụ thuộc cách framework sinh dữ liệu, giới hạn thử, phân bố và chiến lược thu nhỏ mẫu.

Khi p rất nhỏ, test có thể chậm, cạn ngân sách sinh mẫu hoặc không đạt số vòng chạy yêu cầu.

### 6.3. Constraint mâu thuẫn

Nếu không có mẫu nào thỏa điều kiện, p = 0. Điều này có thể do:

- Constraint thực sự mâu thuẫn.
- Miền từng trường được định nghĩa sai.
- Một giá trị biên bị loại nhầm.
- Constraint dùng sai đơn vị hoặc kiểu.
- Generator không tạo được vùng hợp lệ dù vùng đó tồn tại.
- Fixture không đáp ứng điều kiện.

Không xử lý bằng cách tăng số lần chạy vô hạn. Hãy kiểm tra tính khả thi của constraint bằng ví dụ cụ thể, solver hoặc generator có cấu trúc.

### 6.4. Thiên lệch phân bố (Distribution Bias)

Ngay cả khi tỷ lệ chấp nhận cao, mẫu sau lọc có thể không đại diện cho miền cần kiểm thử.

Ví dụ generator sinh số từ 0 đến 1.000.000 theo phân bố đều, nhưng chỉ giữ số chia hết cho 100. Tập được chấp nhận có thể bao phủ một số giá trị, nhưng có thể bỏ qua các đặc tính quan trọng của số nguyên tố, số lẻ, số gần biên hoặc các mẫu có cấu trúc khác.

Lọc theo điều kiện quan hệ có thể tạo ra phân bố có điều kiện khác với phân bố ban đầu. Cần đo phân bố sau lọc, không chỉ xem phân bố generator ban đầu.

### 6.5. Mất các trường hợp biên

Một constraint quá chặt có thể vô tình loại:

- Giá trị bằng min hoặc max.
- Danh sách rỗng nếu rỗng được phép.
- Giá trị null được hợp đồng cho phép.
- Số tiền bằng đúng số dư.
- Thời điểm đúng deadline.
- Chuỗi có độ dài tối đa.
- Tổ hợp cấu hình hiếm nhưng được hỗ trợ.

Các giá trị này thường có rủi ro cao. Nên có chiến lược sinh biên có chủ đích thay vì hy vọng random generator tình cờ chọn được.

### 6.6. Che giấu lỗi validation

Nếu generator chỉ sinh dữ liệu đã hợp lệ, test có thể không bao giờ xác minh hệ thống từ chối đầu vào sai. Ví dụ generator luôn tạo quantity >= 1 thì không thể tìm lỗi API chấp nhận quantity = 0.

Đây không phải lỗi của generator nếu mục tiêu là kiểm tra property trên miền hợp lệ. Nhưng bộ kiểm thử cần có mục tiêu âm riêng. Không lấy kết quả PBT trên miền hợp lệ làm bằng chứng rằng validation đầu vào đã đầy đủ.

## 7. Đo tỷ lệ lọc và chất lượng mẫu

Cần quan sát generator trong quá trình chạy để biết nó có đang loại quá nhiều mẫu hay không.

### 7.1. Các chỉ số cơ bản

- **Generated attempts:** tổng số mẫu được tạo trước khi áp dụng filter.
- **Accepted samples:** số mẫu thỏa constraint và được test.
- **Rejected samples:** số mẫu bị loại.
- **Acceptance rate:** accepted / generated attempts.
- **Rejection rate:** rejected / generated attempts.
- **Discard ratio by reason:** tỷ lệ loại theo từng constraint.
- **Effective test count:** số mẫu thực sự được dùng để kiểm tra property.
- **Generation time:** thời gian tạo dữ liệu.
- **Coverage of value classes:** mức xuất hiện của các lớp dữ liệu mục tiêu.

Công thức:

\[
AcceptanceRate = \frac{Accepted}{GeneratedAttempts} \times 100\%
\]

\[
RejectionRate = \frac{Rejected}{GeneratedAttempts} \times 100\%
\]

Với một tập mẫu được phân loại đầy đủ:

\[
AcceptanceRate + RejectionRate = 100\%
\]

Nếu có mẫu lỗi generator hoặc không phân loại được, báo cáo chúng riêng thay vì gộp vào accepted/rejected.

### 7.2. Đo theo từng lý do loại

Ví dụ generator tạo đơn hàng với các constraint:

- C-01: quantity hợp lệ.
- C-02: discount không vượt subtotal.
- C-03: phương thức giao hàng được hỗ trợ tại khu vực.
- C-04: currency được bật trong môi trường.

Không chỉ ghi “90% mẫu bị loại”. Cần biết constraint nào loại nhiều nhất. Nếu C-03 loại phần lớn mẫu, có thể generator khu vực và phương thức giao hàng cần sinh phụ thuộc. Nếu C-04 loại nhiều, có thể cấu hình môi trường không đồng bộ với miền đã khai báo.

### 7.3. Đặt ngưỡng cảnh báo

Dự án có thể đặt ngưỡng cảnh báo theo đặc điểm generator. Ví dụ:

- Acceptance rate thấp hơn 20%: review generator.
- Một constraint loại hơn 80% mẫu: kiểm tra quan hệ và phân bố.
- Không đạt số mẫu hợp lệ sau ngân sách thử: đánh dấu generator failure.
- Một lớp quan trọng không xuất hiện sau số vòng quy định: thêm chiến lược sinh có chủ đích.

Các con số chỉ là ví dụ, không phải chuẩn áp dụng chung. Ngưỡng nên dựa trên chi phí, framework, độ phức tạp constraint và yêu cầu coverage.

### 7.4. Không chỉ nhìn tỷ lệ tổng

Một acceptance rate 90% vẫn có thể che giấu việc một lớp quan trọng luôn bị loại. Ví dụ 90% mẫu hợp lệ là đơn Standard, nhưng không có đơn Gold nào được tạo. Vì vậy, cần theo dõi:

- Tần suất từng lớp tương đương.
- Tần suất giá trị biên.
- Tổ hợp tham số quan trọng.
- Trạng thái và vai trò.
- Kích thước dữ liệu.
- Nhóm lỗi hoặc loại đầu vào.

## 8. Thiết kế generator để giảm lọc mà vẫn giữ đa dạng

Mục tiêu không phải loại bỏ mọi filter. Mục tiêu là tạo dữ liệu hợp lệ hiệu quả và không làm mất vùng quan trọng.

### 8.1. Sinh trường phụ thuộc theo thứ tự

Nếu B phụ thuộc A, hãy sinh A trước rồi sinh B trong miền phù hợp.

Ví dụ:

~~~python
subtotal = draw(integers(min_value=0, max_value=1_000_000))
discount = draw(integers(min_value=0, max_value=subtotal))
shipping_fee = draw(integers(min_value=0, max_value=100_000))
total = subtotal - discount + shipping_fee
~~~

Generator này tạo quan hệ discount <= subtotal ngay từ đầu. Nếu total là giá trị cần kiểm tra, hãy để hệ thống tự tính total trong test và so sánh với oracle độc lập; không chỉ lấy total đã được generator tính rồi so sánh với chính nó.

### 8.2. Dùng generator kết hợp (Composite Generator)

Generator kết hợp tạo một đối tượng hoàn chỉnh từ nhiều generator nhỏ:

- Sinh customer.
- Sinh địa chỉ thuộc vùng hỗ trợ.
- Sinh danh sách item.
- Sinh phương thức giao hàng tương thích.
- Kết hợp thành order hợp lệ.

Tách generator nhỏ giúp tái sử dụng và kiểm tra riêng. Tuy nhiên, cần tránh generator quá khớp với cấu trúc nội bộ của implementation.

### 8.3. Sinh từ miền hợp lệ đã biết

Có thể bắt đầu bằng một fixture hợp lệ đã được xác nhận, sau đó thay đổi từng chiều:

- Thay đổi quantity.
- Thay đổi unit price.
- Thay đổi số item.
- Thay đổi currency.
- Thay đổi khu vực.
- Thay đổi loại tài khoản.

Cách này hữu ích khi miền dữ liệu có nhiều quan hệ phức tạp. Cần bảo đảm fixture ban đầu không trở thành trường hợp duy nhất được sinh.

### 8.4. Sinh theo lớp tương đương và biên

Thay vì random hoàn toàn, chia miền thành lớp:

- Số lượng tối thiểu.
- Số lượng thông thường.
- Số lượng tối đa.
- Giá trị dưới biên.
- Giá trị trên biên.
- Giá trị mặc định.
- Giá trị hiếm hoặc đặc biệt.

Có thể dùng weighted generation để tăng xác suất cho các lớp rủi ro cao. Tỷ trọng phải được ghi lại để hiểu phân bố.

### 8.5. Sinh có điều kiện

Khi một tham số quyết định miền của tham số khác, dùng nhánh generator có điều kiện.

Ví dụ:

- Nếu payment_method là CARD thì sinh card_token hợp lệ.
- Nếu payment_method là WALLET thì sinh wallet_id.
- Nếu shipping_method là EXPRESS thì sinh địa chỉ thuộc khu vực hỗ trợ.
- Nếu account_status là LOCKED thì không sinh session hợp lệ cho luồng đăng nhập thành công.

Tuy nhiên, nếu mục tiêu là kiểm tra hệ thống từ chối tổ hợp sai, phải tạo generator âm để cố ý sinh EXPRESS ở vùng không hỗ trợ hoặc thiếu token.

### 8.6. Sinh dữ liệu bằng solver

Khi constraint phức tạp, có thể dùng SAT/SMT hoặc constraint solver để tìm nghiệm. Quy trình:

1. Mô tả miền từng biến.
2. Mô tả quan hệ và điều kiện nghiệp vụ.
3. Kiểm tra constraint có nghiệm.
4. Yêu cầu solver tạo nghiệm.
5. Kiểm tra nghiệm với schema và fixture thực tế.
6. Lấy nhiều nghiệm có độ đa dạng.
7. Bổ sung giá trị biên và lớp đặc biệt.

Solver tìm được một nghiệm không có nghĩa miền đã được khám phá đầy đủ. Nếu chỉ lấy cùng một nghiệm hoặc nghiệm rất giống nhau, PBT vẫn có thể thiếu đa dạng.

## 9. Giữ lại các lớp dữ liệu quan trọng

Generator cần có chủ đích về phân bố. Random không đồng nghĩa với bao phủ tốt.

### 9.1. Giá trị biên

Với miền [min, max], cần cân nhắc:

- min.
- min + 1.
- Giá trị điển hình.
- max - 1.
- max.
- Ngoài miền: min - 1 và max + 1 cho test âm.

Nếu generator hợp lệ chỉ sinh [min, max], test âm cần một generator khác để tạo ngoài miền.

### 9.2. Giá trị đặc biệt

Tùy kiểu dữ liệu, cần xem xét:

- 0 và -0.
- Số âm.
- Số rất lớn.
- NaN hoặc Infinity nếu kiểu và hợp đồng cho phép nhận chúng.
- Null.
- Chuỗi rỗng.
- Chuỗi chỉ có khoảng trắng.
- Unicode kết hợp.
- Ký tự điều khiển.
- Danh sách rỗng.
- Phần tử trùng.
- Timestamp ở ranh giới múi giờ.
- Ngày nhuận.
- Giá trị đúng deadline.

Không phải tất cả giá trị đặc biệt đều hợp lệ. Điều quan trọng là xác định trường hợp nào thuộc miền hợp lệ và trường hợp nào cần được hệ thống từ chối.

### 9.3. Phân bố kích thước

Với danh sách hoặc cấu trúc lồng nhau, cần sinh:

- Rỗng nếu được phép.
- Một phần tử.
- Hai phần tử.
- Kích thước thông thường.
- Kích thước gần giới hạn.
- Kích thước tối đa.
- Vượt giới hạn cho negative test.

Nếu generator chỉ chọn danh sách nhỏ, lỗi hiệu năng, lỗi chỉ số hoặc lỗi xử lý phần tử cuối có thể bị bỏ sót.

### 9.4. Tổ hợp hiếm

Một số tổ hợp hiếm nhưng quan trọng:

- Vai trò Admin với tài khoản bị khóa.
- Đơn giá bằng 0 với giảm giá tối đa.
- Thanh toán thành công đúng lúc timeout.
- Danh sách tối đa có một phần tử trùng.
- Khu vực biên của vùng giao hàng.
- Locale có ký tự Unicode nhiều byte.

Có thể tăng trọng số hoặc tạo generator chuyên biệt cho các tổ hợp này.

## 10. Tách kiểm thử miền hợp lệ và miền không hợp lệ

Một chiến lược PBT hoàn chỉnh cần cả hai nhóm.

### 10.1. Generator cho luồng hợp lệ

Generator hợp lệ tạo dữ liệu thỏa hợp đồng để kiểm tra thuộc tính nghiệp vụ:

- Tính tổng tiền đúng.
- Bảo toàn phần tử sau sắp xếp.
- Phân trang không bỏ sót bản ghi.
- Retry idempotent.
- Chuyển trạng thái chỉ đi theo quy tắc cho phép.
- Serialize rồi deserialize không làm mất thông tin theo hợp đồng.

### 10.2. Generator cho đầu vào không hợp lệ

Generator âm tạo một hoặc nhiều vi phạm có chủ đích:

- Thiếu trường bắt buộc.
- Sai kiểu.
- Vượt giới hạn.
- Quan hệ trường mâu thuẫn.
- Tham chiếu không tồn tại.
- Trạng thái không cho phép thao tác.
- Quyền không đủ.
- Token hoặc chữ ký không hợp lệ.

Expected result phải được xác định: từ chối, trả lỗi cụ thể, giữ dữ liệu nguyên trạng, ghi log hoặc đưa vào xử lý ngoại lệ.

### 10.3. Vi phạm một điều kiện và nhiều điều kiện

Có hai kiểu test âm:

- **Một vi phạm mỗi mẫu:** giúp xác định chính xác rule nào không được kiểm tra đúng.
- **Nhiều vi phạm cùng lúc:** giúp kiểm tra độ ổn định, thứ tự validation, xử lý lỗi tổng hợp và khả năng chống crash.

Không chỉ dùng dữ liệu vi phạm nhiều điều kiện vì khi test fail khó xác định nguyên nhân. Cũng không chỉ dùng một vi phạm nếu hệ thống có quy tắc ưu tiên hoặc tổng hợp lỗi cần xác minh.

### 10.4. Không lọc mất negative cases

Nếu generator tạo mọi dữ liệu rồi áp dụng assume(is_valid), toàn bộ đầu vào sai sẽ bị loại. Đó là cách thiết kế phù hợp cho property chỉ áp dụng trên miền hợp lệ, nhưng không thể dùng để kiểm tra validation.

Tách rõ:

- Property trên miền hợp lệ.
- Property về từ chối dữ liệu không hợp lệ.
- Property về khả năng phục hồi sau request lỗi.
- Property về tính nhất quán khi dữ liệu biên hoặc bất thường xuất hiện.

## 11. Ví dụ thực hành: generator cho đơn hàng

Giả sử hệ thống tạo đơn với các trường:

- items: danh sách mặt hàng.
- quantity: số lượng từng mặt hàng.
- unit_price: đơn giá.
- discount: khoản giảm.
- shipping_fee: phí giao hàng.
- total: tổng phải trả.

Yêu cầu minh họa:

- Mỗi quantity từ 1 đến 20.
- Unit price không âm.
- Discount không vượt subtotal.
- Total bằng subtotal trừ discount cộng shipping fee.
- Đơn có ít nhất một item.
- Một order không có item_id trùng.

### 11.1. Constraint cho dữ liệu hợp lệ

| ID | Constraint | Ý nghĩa |
|---|---|---|
| C-01 | 1 <= quantity <= 20 | Số lượng hợp lệ |
| C-02 | unit_price >= 0 | Đơn giá không âm |
| C-03 | discount >= 0 | Giảm giá không âm |
| C-04 | discount <= subtotal | Giảm giá không vượt tiền hàng |
| C-05 | total = subtotal - discount + shipping_fee | Công thức tổng |
| C-06 | items.length >= 1 | Đơn có ít nhất một item |
| C-07 | item_id unique | Không trùng mã item |

Các constraint là ví dụ. Cần xác minh cách làm tròn, đơn vị tiền, phí giao hàng âm hay dương và giới hạn số item theo hợp đồng thực tế.

### 11.2. Sinh dữ liệu theo quan hệ

~~~python
items = draw(non_empty_lists(item_generator, max_size=50))
subtotal = sum(item.quantity * item.unit_price for item in items)
discount = draw(integers(min_value=0, max_value=subtotal))
shipping_fee = draw(integers(min_value=0, max_value=100_000))
~~~

Sau đó gọi hệ thống tạo đơn với items, discount và shipping_fee. Property tính expected_total bằng một oracle độc lập đã được review, rồi so sánh với total hệ thống trả về hoặc lưu trữ.

Không lấy trực tiếp hàm tính tổng của implementation làm oracle. Nếu cùng một công thức sai được dùng ở cả hai phía, test có thể tự xác nhận lỗi.

### 11.3. Những trường hợp cần giữ

- Một item với quantity = 1.
- Một item với quantity = 20.
- Nhiều item có item_id khác nhau.
- Unit price = 0 nếu hợp đồng cho phép.
- Discount = 0.
- Discount = subtotal.
- Shipping fee = 0.
- Danh sách gần kích thước tối đa.
- Tổng tiền ở gần giới hạn kiểu hoặc giới hạn nghiệp vụ.

### 11.4. Generator âm

Tạo các nhóm riêng:

| Nhóm | Dữ liệu | Expected result |
|---|---|---|
| Invalid quantity | 0 hoặc lớn hơn 20 | Từ chối theo validation |
| Negative price | unit_price < 0 | Từ chối |
| Excessive discount | discount > subtotal | Từ chối hoặc áp dụng rule đã phê duyệt |
| Empty items | items rỗng | Từ chối nếu đơn yêu cầu item |
| Duplicate item | item_id lặp | Kết quả theo contract |
| Overflow | Tổng vượt giới hạn | Từ chối an toàn, không lưu dữ liệu sai |

Không dùng một filter chung để loại các trường hợp này khỏi mọi test.

## 12. Tránh property và constraint tự xác nhận lẫn nhau

Một lỗi thiết kế thường gặp là generator và oracle cùng sử dụng một logic hoặc một giả định sai.

### 12.1. Generator không nên thay thế oracle

Nếu generator tạo total = subtotal - discount và property chỉ kiểm tra total bằng chính biểu thức được dùng để tạo, test không kiểm tra phép tính của hệ thống.

Cách tốt hơn:

- Generator tạo items, discount và shipping_fee.
- Hệ thống tự tính total.
- Test dùng một cách tính độc lập theo quy tắc đã phê duyệt.
- So sánh kết quả và side effect.

### 12.2. Không đưa thuộc tính cần kiểm tra thành điều kiện lọc

Giả sử cần kiểm tra hệ thống không bao giờ tạo số dư âm. Nếu generator chỉ tạo request mà theo logic generator đã bảo đảm số dư sau giao dịch không thể âm, test có thể không bao giờ chạm vào lỗi hệ thống cho phép rút vượt số dư.

Nên phân biệt:

- Điều kiện để dữ liệu đầu vào hợp lệ.
- Điều kiện cần được kiểm tra sau khi hệ thống xử lý.
- Đầu vào âm được dùng để xác minh hệ thống từ chối.

Không lọc theo kết quả mà test đang cần chứng minh.

### 12.3. Oracle độc lập

Oracle có thể đến từ:

- Công thức nghiệp vụ được phê duyệt.
- Bảng quyết định.
- Hợp đồng API.
- Một implementation tham chiếu đã được kiểm tra độc lập.
- Bất biến dữ liệu.
- Kết quả đối chiếu với phép tính đơn giản, rõ ràng.

Nếu oracle phức tạp, nên review riêng và tạo ví dụ cố định để kiểm tra chính oracle trước khi dùng trong PBT.

## 13. Shrinking và tác động của constraint

Khi PBT tìm được phản ví dụ, framework thường cố thu nhỏ đầu vào để tạo ví dụ đơn giản nhất vẫn làm property thất bại. Quá trình này gọi là shrinking.

### 13.1. Vì sao shrinking quan trọng?

Một phản ví dụ có thể gồm 50 item, nhiều trường và chuỗi thao tác dài. Shrinking giúp giảm:

- Kích thước danh sách.
- Giá trị số.
- Độ dài chuỗi.
- Số bước trong sequence.
- Số trường tùy chọn.
- Độ phức tạp của cấu trúc.

Ví dụ lỗi chỉ xảy ra khi hai item có cùng mã. Shrinker có thể giảm danh sách từ 50 item xuống hai item trùng nhau, giúp xác định nguyên nhân rõ hơn.

### 13.2. Constraint quá chặt có thể cản shrinking

Nếu generator hoặc filter chỉ chấp nhận một vùng hẹp, shrinker có thể:

- Thử nhiều giá trị nhỏ hơn nhưng bị filter loại.
- Không tìm được ví dụ nhỏ hơn.
- Tốn thời gian để giữ quan hệ giữa nhiều trường.
- Làm phản ví dụ cuối cùng vẫn phức tạp.
- Không giữ được trạng thái hợp lệ của chuỗi.

Generator có cấu trúc và các hàm shrink tương thích với quan hệ dữ liệu thường giúp thu nhỏ hiệu quả hơn.

### 13.3. Bảo toàn quan hệ khi shrink

Nếu end_date phụ thuộc start_date, khi shrink start_date hoặc end_date phải giữ quan hệ ngày hợp lệ cho property đang kiểm tra.

Nếu quantity và subtotal phụ thuộc nhau, không shrink subtotal độc lập khiến dữ liệu trở nên không hợp lệ ngoài ý muốn.

Cần xác định mục tiêu shrink:

- Giữ mẫu trong miền hợp lệ để thu nhỏ phản ví dụ của property hợp lệ.
- Với negative testing, giữ đúng loại vi phạm cần tái hiện.
- Không biến phản ví dụ thành một đầu vào thuộc lớp khác trong lúc shrink.

### 13.4. Ghi seed và phản ví dụ

Khi phát hiện lỗi, lưu:

- Seed hoặc thông tin tái tạo.
- Input sau shrinking.
- Phiên bản generator.
- Phiên bản property.
- Constraint và assumption áp dụng.
- Môi trường và cấu hình.
- Chuỗi thao tác nếu là stateful.
- Log và kết quả quan sát.

Một phản ví dụ nhỏ, tái hiện ổn định sẽ hữu ích hơn một báo cáo chỉ nói rằng “random test thỉnh thoảng fail”.

## 14. Ràng buộc trong stateful property-based testing

Với stateful PBT, generator tạo chuỗi hành động thay vì chỉ một đối tượng dữ liệu.

Ví dụ một tài khoản ngân hàng:

- deposit(amount).
- withdraw(amount).
- transfer(target, amount).
- close_account().
- reopen_account() nếu chính sách cho phép.

Model state lưu số dư, trạng thái tài khoản và lịch sử giao dịch. Generator hợp lệ chọn hành động phù hợp trạng thái; generator âm cố ý thử hành động bị cấm.

### 14.1. Precondition cho hành động

| Hành động | Precondition của luồng hợp lệ | Negative case |
|---|---|---|
| deposit | Tài khoản Active, amount hợp lệ | Tài khoản Closed hoặc amount âm |
| withdraw | Active, đủ số dư, amount hợp lệ | Vượt số dư, tài khoản Locked |
| transfer | Hai tài khoản tồn tại và đủ quyền | Tài khoản đích không tồn tại |
| close | Trạng thái cho phép đóng | Đóng lặp hoặc đang có giao dịch pending |
| reopen | Chính sách cho phép mở lại | Reopen trạng thái không thể khôi phục |

### 14.2. Invariant sau mỗi hành động

Ví dụ:

- Số dư không âm nếu sản phẩm không cho phép thấu chi.
- Tổng ghi nợ và ghi có cân bằng theo quy tắc sổ cái.
- Tài khoản Closed không nhận giao dịch mới.
- Một transaction_id không được ghi nhận hai lần.
- Trạng thái model và trạng thái hệ thống phải đồng bộ theo hợp đồng.

Không dùng generator chỉ để chọn hành động hợp lệ rồi bỏ qua mọi hành động bị cấm. Cần có test riêng xác minh hệ thống xử lý hành động sai theo quy tắc.

### 14.3. Tách model state và system state

Trong stateful testing, model state dùng để dự đoán kết quả. System state là trạng thái thực tế của ứng dụng. Sau mỗi thao tác, so sánh chúng theo các thuộc tính đã xác định.

Nếu model state được cập nhật bằng cùng logic với implementation, có thể xuất hiện lỗi tự xác nhận. Cần giữ mô hình tham chiếu đơn giản, độc lập và được đối chiếu với requirement.

## 15. Xử lý constraint mâu thuẫn hoặc thay đổi

Ràng buộc thường thay đổi theo yêu cầu, cấu hình và phiên bản sản phẩm.

### 15.1. Kiểm tra tính khả thi của constraint

Trước khi chạy PBT ở quy mô lớn:

1. Liệt kê miền từng trường.
2. Liệt kê quan hệ và guard.
3. Tìm ít nhất một ví dụ hợp lệ đã biết.
4. Tìm các giá trị biên.
5. Kiểm tra các constraint có mâu thuẫn không.
6. Dùng solver hoặc sinh mẫu thử nếu quan hệ phức tạp.
7. Xác minh các lớp quan trọng vẫn sinh được.
8. Ghi constraint chưa rõ để xác nhận.

Một ví dụ hợp lệ đã biết (witness) giúp phát hiện generator bị khóa hoàn toàn. Tuy nhiên, một witness không chứng minh mọi miền hoặc mọi lớp đều được sinh.

### 15.2. Phân tích constraint theo từng bước

Nếu acceptance rate thấp, tắt hoặc đo từng constraint một cách có kiểm soát để xác định điều kiện gây loại mẫu. Không bỏ constraint trong bộ test chính chỉ để tăng số mẫu; trước hết phải xác định constraint đó có căn cứ hay không.

Có thể dùng bảng:

| Constraint | Mẫu bị loại | Tỷ lệ loại | Hành động |
|---|---:|---:|---|
| C-01 | 2% | Thấp | Giữ |
| C-02 | 75% | Cao | Review quan hệ và cách sinh |
| C-03 | 8% | Vừa | Kiểm tra phân bố khu vực |
| C-04 | 0% | Không | Xác minh constraint có được thực thi không |

### 15.3. Khi requirement thay đổi

Nếu giới hạn quantity đổi từ 20 lên 50:

- Cập nhật generator.
- Cập nhật các giá trị biên.
- Cập nhật generator âm.
- Kiểm tra phân bố kích thước.
- Kiểm tra shrinker.
- Cập nhật expected result nếu quy tắc liên quan thay đổi.
- Chạy lại test và lưu phiên bản.

Không chỉ sửa một con số trong generator rồi giữ nguyên báo cáo coverage cũ.

### 15.4. Constraint phụ thuộc cấu hình

Một số giới hạn thay đổi theo tenant, khu vực hoặc feature flag. Generator cần biết cấu hình nào đang được kiểm tra.

Ví dụ max_quantity = 20 cho Standard và 50 cho Gold. Có thể:

- Sinh account type trước.
- Lấy giới hạn theo loại account từ cấu hình hoặc oracle được phê duyệt.
- Sinh quantity trong miền tương ứng.
- Tạo test âm ở giới hạn + 1.

Không hard-code một giới hạn chung nếu nghiệp vụ có nhiều chính sách.

## 16. Quy trình thiết kế PBT với ràng buộc dữ liệu

Có thể áp dụng trình tự sau:

1. **Chốt mục tiêu:** property nào cần xác minh và trong phạm vi nào?
2. **Xác định miền:** kiểu, cấu trúc, giá trị và trạng thái.
3. **Thu thập constraint:** lấy từ requirement, schema, policy và state model.
4. **Phân loại:** precondition, assumption, generator constraint hay property oracle.
5. **Tách miền hợp lệ và không hợp lệ:** xác định nhóm generator tương ứng.
6. **Chọn cách sinh:** constructive, dependent, composite, solver hoặc generate-and-filter.
7. **Xác minh khả thi:** tạo witness, kiểm tra mâu thuẫn và biên.
8. **Đo chất lượng generator:** acceptance rate, rejection reason và phân bố.
9. **Giữ lớp rủi ro:** biên, giá trị hiếm, tổ hợp quan trọng và lịch sử lỗi.
10. **Thiết kế oracle:** độc lập với generator và implementation.
11. **Kiểm tra shrinking:** bảo toàn constraint và loại phản ví dụ.
12. **Chạy PBT:** ghi seed, số mẫu, thời gian và kết quả.
13. **Phân loại lỗi:** property failure, generator failure, fixture failure hoặc môi trường.
14. **Cập nhật:** điều chỉnh generator và constraint khi requirement thay đổi.
15. **Báo cáo:** nêu miền, giả định, tỷ lệ lọc, lớp chưa được sinh và giới hạn còn lại.

## 17. Mẫu biểu dùng trong thực tế

### 17.1. Mẫu đặc tả miền và constraint

| Parameter ID | Field | Type | Domain | Constraint ID | Source |
|---|---|---|---|---|---|
| P-01 | quantity | Integer | 1..20 | C-01 | REQ-ORD-01 |
| P-02 | unit_price | Integer | 0..MAX | C-02 | API contract |
| P-03 | discount | Integer | 0..subtotal | C-03 | REQ-PRICE-02 |
| P-04 | currency | Enum | VND, USD | C-04 | ENV/POLICY |

### 17.2. Mẫu constraint register

| Constraint ID | Expression | Type | Source | Generator strategy | Status |
|---|---|---|---|---|---|
| C-01 | 1 <= quantity <= 20 | Domain | REQ-001 | Range generator | Approved |
| C-02 | discount <= subtotal | Relational | REQ-002 | Dependent generator | Approved |
| C-03 | EXPRESS implies supported_region | Business | REQ-003 | Conditional generator | Approved |
| C-04 | customer_id exists | Fixture | Test setup | Fixture factory | Ready |

### 17.3. Mẫu generator health report

| Metric | Value | Interpretation |
|---|---:|---|
| Generated attempts | 10.000 | Tổng số mẫu thử sinh |
| Accepted samples | 8.500 | Mẫu được đưa vào property |
| Rejected samples | 1.500 | Mẫu bị filter |
| Acceptance rate | 85% | Tỷ lệ chấp nhận |
| Rejection rate | 15% | Tỷ lệ loại |
| Effective test count | 8.500 | Số lần property thực sự được kiểm tra |
| Generation time | 4,2 s | Chi phí sinh dữ liệu |

Số liệu chỉ minh họa. Cần đo từ framework thực tế và phân loại lý do loại.

### 17.4. Mẫu test case PBT

| Field | Nội dung |
|---|---|
| Test ID | TC-PBT-001 |
| Requirement ID | REQ-PRICE-02 |
| Property | Tổng tiền được tính đúng |
| Generator version | ORDER-GEN-v1 |
| Input domain | quantity, price, discount, shipping |
| Constraints | C-01, C-02, C-03 |
| Oracle | Công thức độc lập đã phê duyệt |
| Example count | Số mẫu được yêu cầu |
| Seed | Seed tái tạo |
| Shrunk counterexample | Phản ví dụ nhỏ nhất |
| Result | Pass / Fail / Gave up / Blocked |
| Evidence | Input, output, log và phiên bản |

### 17.5. Mẫu quyết định loại mẫu

| Field | Nội dung |
|---|---|
| Filter ID | FILTER-001 |
| Condition | discount > subtotal |
| Source | REQ-PRICE-02 |
| Target suite | Valid-order property |
| Rejection reason | Đầu vào ngoài miền của luồng hợp lệ |
| Negative suite | TC-INVALID-DISCOUNT |
| Review | Approved |
| Recheck trigger | Requirement hoặc pricing rule thay đổi |

Mẫu này giúp chứng minh một lớp bị loại khỏi generator hợp lệ vẫn được kiểm tra ở bộ test âm nếu sản phẩm cần từ chối lớp đó.

## 18. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Dùng một miền hợp lệ cho mọi mục tiêu | Bỏ mất đầu vào âm cần kiểm tra | Tách generator theo mục tiêu |
| Sinh độc lập rồi lọc quan hệ hiếm | Lãng phí phần lớn mẫu | Sinh phụ thuộc hoặc dùng solver |
| Không đo acceptance rate | Không nhận ra generator đang loại quá nhiều | Theo dõi accepted/rejected và lý do |
| Constraint mâu thuẫn | Không tạo được mẫu | Kiểm tra witness, miền và solver |
| Constraint quá chặt | Bỏ mất lớp hợp lệ và giá trị biên | Review nguồn và phân bố sau lọc |
| Chỉ nhìn tỷ lệ tổng | Lớp quan trọng có thể không xuất hiện | Đo coverage theo lớp và tổ hợp |
| Lọc theo property cần chứng minh | Test tự loại phản ví dụ | Tách generator constraint khỏi oracle |
| Dùng cùng logic cho generator và oracle | Lỗi có thể tự xác nhận | Tạo oracle độc lập |
| Không có negative generator | Không kiểm tra validation | Sinh lớp sai có chủ đích |
| Không giữ seed và counterexample | Khó tái hiện lỗi | Lưu seed, input đã shrink và phiên bản |
| Shrinker phá quan hệ dữ liệu | Phản ví dụ không còn đúng mục tiêu | Bảo toàn constraint khi shrink |
| Không phân biệt fixture failure với infeasible | Báo cáo sai trạng thái test | Tách blocked/setup khỏi miền dữ liệu |
| Hard-code constraint cấu hình | Test lỗi thời khi chính sách thay đổi | Sinh theo cấu hình có phiên bản |
| Tăng số lần chạy để chữa filter kém | Tăng chi phí mà không tăng đa dạng | Thiết kế lại generator và đo phân bố |

## 19. Checklist trước khi bàn giao

- [ ] Mục tiêu property và phạm vi dữ liệu được xác định rõ.
- [ ] Miền dữ liệu có nguồn từ requirement, schema hoặc policy.
- [ ] Ràng buộc kiểu, miền, quan hệ, nghiệp vụ, trạng thái và môi trường được phân loại.
- [ ] Precondition, assumption, generator constraint và property oracle được phân biệt.
- [ ] Dữ liệu hợp lệ và không hợp lệ có chiến lược sinh riêng khi cần.
- [ ] Constraint có ID, biểu thức, nguồn và trạng thái phê duyệt.
- [ ] Các ràng buộc phụ thuộc được sinh có cấu trúc nếu lọc độc lập quá tốn kém.
- [ ] Có ít nhất một witness hợp lệ cho mỗi miền quan trọng.
- [ ] Tính khả thi và mâu thuẫn của constraint đã được kiểm tra.
- [ ] Acceptance rate và rejection rate được đo.
- [ ] Lý do loại mẫu được phân loại.
- [ ] Phân bố sau lọc được kiểm tra theo lớp, biên và tổ hợp rủi ro.
- [ ] Các giá trị biên và trường hợp hiếm được giữ lại có chủ đích.
- [ ] Negative cases không bị filter của valid suite loại khỏi toàn bộ chiến dịch.
- [ ] Property oracle độc lập với generator và implementation.
- [ ] Shrinker bảo toàn loại dữ liệu và quan hệ cần thiết.
- [ ] Seed, counterexample, generator version và môi trường được lưu.
- [ ] Fixture failure và blocked được phân biệt với infeasible.
- [ ] Constraint thay đổi có phân tích tác động và cập nhật coverage.
- [ ] Báo cáo nêu rõ miền, giới hạn, lớp chưa được sinh và giả định còn mở.

## Kết luận

Ràng buộc dữ liệu giúp PBT tạo mẫu phù hợp với miền và quy tắc cần kiểm tra. Nhưng một bộ lọc quá chặt có thể loại gần hết mẫu, làm chậm test, gây thiên lệch phân bố và bỏ qua giá trị biên hoặc đầu vào âm quan trọng. Cần phân biệt điều kiện tiền đề, giả định, constraint của generator và property dùng làm oracle.

Ưu tiên sinh dữ liệu có cấu trúc khi các trường phụ thuộc nhau; dùng lọc khi điều kiện đơn giản và tỷ lệ chấp nhận hợp lý. Theo dõi số mẫu sinh, mẫu được chấp nhận, lý do loại và phân bố sau lọc. Giữ riêng các generator âm để xác minh hệ thống từ chối dữ liệu sai. Một property-based test đáng tin cậy cần có miền dữ liệu có căn cứ, generator đủ đa dạng, oracle độc lập và phản ví dụ có thể tái tạo.

