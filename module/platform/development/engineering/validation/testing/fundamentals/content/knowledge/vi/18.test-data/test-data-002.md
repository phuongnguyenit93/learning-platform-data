# Dữ liệu hợp lệ, không hợp lệ, thiếu và dư thừa

> **Chương:** Dữ liệu kiểm thử  
> **Module:** VALIDATION_TESTING_FUNDAMENTALS — xây dựng nền tảng kiểm thử phần mềm từ phân biệt error, defect, failure đến verification, validation, cấp độ và loại kiểm thử; thiết kế test case, chuẩn bị dữ liệu và môi trường, lựa chọn kiểm thử thủ công hoặc tự động, ghi nhận lỗi và đánh giá mức bao phủ theo rủi ro.

## 1. Vì sao phải thiết kế dữ liệu kiểm thử có chủ đích?

Một khách hàng đặt vé xem phim. API nhận thông tin khách hàng, suất chiếu, ghế, mã giảm giá và phương thức thanh toán. Một test chỉ gửi dữ liệu thuận lợi: mọi trường đều có, đúng kiểu, mã giảm giá hợp lệ và ghế còn trống. Test pass, nhưng điều đó chưa cho biết hệ thống xử lý thế nào khi:
- Email sai định dạng hoặc số điện thoại chứa ký tự không được hỗ trợ.
- Trường bắt buộc bị bỏ khỏi request.
- Trường có mặt nhưng mang giá trị null, chuỗi rỗng hoặc chỉ có khoảng trắng.
- Mã giảm giá không tồn tại hoặc đã hết hạn.
- Ghế đã được khách khác giữ.
- Request chứa trường lạ mà API không định nghĩa.
- Cùng một giao dịch được gửi lặp.
- Dữ liệu liên quan không nhất quán, chẳng hạn đơn tham chiếu tới suất chiếu không tồn tại.

Các tình huống này có thể làm lộ lỗi validation, lỗi nghiệp vụ, lỗi bảo mật, sai lệch dữ liệu hoặc failure khi tích hợp. Nếu chỉ kiểm tra dữ liệu hợp lệ, nhóm thường chỉ chứng minh được luồng thuận lợi.

**Dữ liệu kiểm thử (test data)** là dữ liệu đầu vào, trạng thái dữ liệu ban đầu và dữ liệu liên quan được dùng để kích hoạt hành vi cần kiểm tra, đối chiếu kết quả và tái hiện tình huống. Dữ liệu có thể nằm trong request, database, file, message queue, cache, cấu hình hoặc dịch vụ bên ngoài.

Bốn nhóm trong bài này là:
- **Dữ liệu hợp lệ:** đáp ứng kiểu, cấu trúc, ràng buộc và quy tắc nghiệp vụ trong bối cảnh đang kiểm tra.
- **Dữ liệu không hợp lệ:** vi phạm một hoặc nhiều điều kiện được quy định.
- **Dữ liệu thiếu:** thiếu trường, giá trị hoặc quan hệ mà tình huống yêu cầu; cần phân biệt trường bị bỏ qua với null và rỗng.
- **Dữ liệu dư thừa:** có thêm trường, bản ghi, phần tử, giá trị lặp hoặc thông tin không cần thiết so với hợp đồng/phạm vi. Hệ thống phải xử lý theo quy tắc rõ ràng, không tự ý bỏ qua hay chấp nhận.

### Mục tiêu học tập

Sau bài này, người học có thể:
- Phân biệt dữ liệu hợp lệ, không hợp lệ, thiếu và dư thừa theo test basis.
- Thiết kế dữ liệu theo kiểu, định dạng, miền giá trị, ràng buộc và quy tắc nghiệp vụ.
- Phân biệt trường bị bỏ qua, null, chuỗi rỗng, khoảng trắng và giá trị mặc định.
- Tạo dữ liệu biên, dữ liệu quan hệ và tổ hợp có rủi ro.
- Kiểm tra dữ liệu dư thừa, trường không được hỗ trợ và bản ghi trùng.
- Chuẩn bị dữ liệu an toàn, cô lập, có thể lặp lại và dọn dẹp được.
- Xác minh kết quả bằng oracle ở API, giao diện, database và side effect.
- Đánh giá coverage dữ liệu theo rủi ro và ghi rõ giới hạn.

## 2. Dữ liệu phải xuất phát từ quy tắc và mục tiêu kiểm thử

Không nên tạo dữ liệu chỉ vì “có sẵn một tài khoản”. Trước khi chọn giá trị, hãy xác định:
1. Hành vi hoặc requirement cần kiểm tra.
2. Điều kiện đầu vào và trạng thái ban đầu.
3. Quy tắc validation và quy tắc nghiệp vụ.
4. Kết quả mong đợi khi dữ liệu được chấp nhận hoặc từ chối.
5. Nơi cần quan sát kết quả và side effect.
6. Rủi ro nếu hệ thống xử lý sai.

Ví dụ requirement: “Chỉ ghế AVAILABLE mới được giữ; một ghế không có hai lượt giữ còn hiệu lực cùng lúc.”

Dữ liệu quan trọng gồm:
- Suất chiếu tồn tại và đang mở bán.
- Ghế A12 có trạng thái AVAILABLE, HELD hoặc SOLD.
- Khách H1/H2 có quyền đặt vé.
- Thời điểm server và thời hạn giữ.
- Hold record hiện có và quan hệ với khách.
- Hai request cùng ghế nếu kiểm tra concurrency.

Một chuỗi ký tự hợp lệ về định dạng chưa chắc hợp lệ về nghiệp vụ. Ví dụ seatId = A12 có thể đúng định dạng nhưng ghế không tồn tại hoặc đã bán.

### 2.1. Các lớp kiểm tra dữ liệu

| Lớp | Câu hỏi | Ví dụ |
|---|---|---|
| Cấu trúc/schema | Trường có tồn tại đúng vị trí và đúng kiểu? | quantity là integer. |
| Định dạng | Giá trị có đúng format? | Email có cấu trúc hợp lệ. |
| Miền giá trị | Giá trị có nằm trong range/enum cho phép? | quantity từ 1 đến 6. |
| Ràng buộc | Các trường có thỏa quan hệ? | endAt sau startAt. |
| Nghiệp vụ | Trạng thái có cho phép hành động? | Ghế chưa bị giữ hoặc bán. |
| Ngữ cảnh | Giá trị có hợp với người dùng, thời gian và môi trường? | Mã giảm giá áp dụng cho khu vực và ngày hiện tại. |
| Tính toàn vẹn | Dữ liệu lưu và các hệ thống liên quan có nhất quán? | Payment amount khớp order total. |

## 3. Dữ liệu hợp lệ (valid data)

Dữ liệu hợp lệ là dữ liệu đáp ứng các điều kiện áp dụng trong tình huống cụ thể. Nó không chỉ đúng kiểu mà còn phải thỏa các quy tắc liên quan.

### 3.1. Ví dụ dữ liệu hợp lệ

Request tạo lượt giữ ghế có thể có dạng:

~~~json
{
  "customerId": "H1",
  "showId": "S-101",
  "seatId": "A12",
  "quantity": 1
}
~~~

Để dữ liệu này hợp lệ trong test:
- H1 tồn tại và có quyền đặt vé.
- S-101 tồn tại, đang mở bán.
- A12 thuộc S-101 và đang AVAILABLE.
- quantity là số nguyên dương theo quy tắc.
- Request được gửi trong thời gian cho phép.
- Các dependency cần thiết sẵn sàng.

Nếu thiếu một trong các điều kiện này, payload vẫn có thể đúng schema nhưng test không còn kiểm tra happy path dự kiến.

### 3.2. Kiểm tra dữ liệu hợp lệ không chỉ kiểm tra “được chấp nhận”

Khi hệ thống chấp nhận dữ liệu, cần kiểm tra:
- Response hoặc thông báo đúng contract.
- Giá trị được lưu đúng.
- Quan hệ dữ liệu được tạo đúng.
- Không có bản ghi hoặc side effect ngoài ý muốn.
- Dữ liệu được truyền đúng sang dịch vụ phụ thuộc.
- Trạng thái cuối đáp ứng invariant nghiệp vụ.

Ví dụ API trả HTTP 201 khi giữ ghế nhưng database tạo hai hold record thì test không đạt. Không thể kết luận dữ liệu được xử lý đúng chỉ từ status code.

### 3.3. Dùng nhiều đại diện hợp lệ

Một bộ dữ liệu hợp lệ không nên chỉ có một giá trị cố định nếu miền dữ liệu rộng. Cần chọn đại diện:
- Giá trị thông thường.
- Giá trị gần biên dưới và trên.
- Các loại người dùng hoặc vai trò liên quan.
- Ngôn ngữ, locale và timezone được hỗ trợ.
- Trạng thái dữ liệu khác nhau nhưng đều hợp lệ.
- Tổ hợp nhiều điều kiện có ý nghĩa nghiệp vụ.

Mục tiêu là bao phủ các lớp tương đương có rủi ro, không phải tạo thật nhiều bản ghi giống nhau.

## 4. Dữ liệu không hợp lệ (invalid data)

Dữ liệu không hợp lệ vi phạm cấu trúc, kiểu, định dạng, miền giá trị, ràng buộc hoặc quy tắc nghiệp vụ. Test cần xác định hệ thống từ chối, chuẩn hóa hay xử lý theo contract.

### 4.1. Các loại dữ liệu không hợp lệ

| Loại | Ví dụ | Vấn đề cần phát hiện |
|---|---|---|
| Sai kiểu | quantity là chuỗi two thay vì integer | Parse/type validation. |
| Sai định dạng | Email h1-at-example | Format validation. |
| Ngoài miền | quantity = -1 hoặc 999 | Range/business constraint. |
| Enum không hỗ trợ | seatStatus = FLYING | Giá trị trạng thái không hợp lệ. |
| Sai quan hệ | endAt trước startAt | Cross-field validation. |
| Không tồn tại | showId không có trong hệ thống | Referential/business validation. |
| Trạng thái không cho phép | Ghế đã SOLD nhưng vẫn yêu cầu giữ | State/business rule. |
| Không có quyền | Khách H2 gửi request thay đổi đơn H1 | Authorization. |
| Sai chữ ký/nguồn | Callback thanh toán có chữ ký không hợp lệ | Authenticity/security validation. |

### 4.2. Một test nên cô lập nguyên nhân khi cần

Nếu gửi request có email sai, số lượng âm và showId không tồn tại cùng lúc, hệ thống có thể trả về lỗi đầu tiên. Khi đó khó biết từng quy tắc có hoạt động đúng không.

Để kiểm tra từng validation độc lập:
- Giữ các trường khác hợp lệ.
- Chỉ thay đổi một điều kiện cần kiểm tra.
- Xác minh lỗi tương ứng.
- Sau đó mới tạo test kết hợp nhiều lỗi nếu sản phẩm cần xác định thứ tự hoặc tổng hợp thông báo.

Đây là cách tránh một lỗi che lấp lỗi khác.

### 4.3. Không hợp lệ không có nghĩa phải gây crash

Với dữ liệu sai, kết quả tốt thường là:
- Từ chối theo contract.
- Trả thông báo hoặc mã lỗi phù hợp.
- Không ghi dữ liệu sai.
- Không tạo giao dịch/side effect trái phép.
- Không để lộ stack trace, secret hoặc thông tin nội bộ.
- Hệ thống tiếp tục phục vụ request hợp lệ khác.

Không kỳ vọng hệ thống chấp nhận mọi dữ liệu hoặc crash để chứng minh đã phát hiện lỗi.

## 5. Dữ liệu thiếu (missing data)

Dữ liệu thiếu xảy ra khi trường, phần tử, giá trị hoặc quan hệ cần thiết không có. Cần hiểu chính xác “thiếu” trong hợp đồng.

### 5.1. Các dạng thiếu thường gặp

- **Omitted:** trường không xuất hiện trong request.
- **Null:** trường có mặt nhưng giá trị là null.
- **Empty string:** trường có mặt với chuỗi rỗng.
- **Whitespace-only:** trường chứa khoảng trắng hoặc ký tự trắng.
- **Empty collection:** danh sách có mặt nhưng không có phần tử.
- **Missing related record:** khóa tham chiếu có nhưng bản ghi liên quan không tồn tại.
- **Missing dependency data:** dữ liệu từ service hoặc event không đến.
- **Missing state:** trạng thái cần có chưa được tạo hoặc chưa đồng bộ.

Các dạng này không tự động tương đương. API có thể:
- Dùng giá trị mặc định khi trường bị omitted.
- Từ chối null cho trường bắt buộc.
- Cho phép chuỗi rỗng đối với trường tùy chọn nhưng không cho phép khoảng trắng.
- Chấp nhận danh sách rỗng nhưng không chấp nhận thuộc tính bị bỏ qua.

Phải lấy expected result từ schema, contract và requirement.

### 5.2. Ví dụ phân biệt omitted, null và empty

~~~json
{
  "customerName": "Lan",
  "email": null,
  "phone": "",
  "notes": "   ",
  "seatIds": []
}
~~~

Trong ví dụ này:
- email là trường có mặt nhưng không có giá trị.
- phone là chuỗi rỗng.
- notes chỉ chứa khoảng trắng.
- seatIds là danh sách rỗng.
- Nếu bỏ hẳn customerName, đó là omitted.

Một test case nên nêu rõ dạng nào được gửi. Không viết “để trống email” nếu người thực hiện không biết cần bỏ field, gửi null hay chuỗi rỗng.

### 5.3. Kiểm tra giá trị mặc định

Nếu field tùy chọn bị omitted:
- Hệ thống có dùng default đúng không?
- Default có được lưu hay chỉ áp dụng khi đọc?
- Có phân biệt omitted với null không?
- Default có thay đổi theo tenant/locale/environment không?
- Có ghi đè dữ liệu hiện có ngoài ý muốn không?

Ví dụ, omitted notificationPreference có thể dùng default EMAIL; nhưng notificationPreference = null có thể mang nghĩa “xóa lựa chọn”. Cần kiểm tra theo contract thay vì suy đoán.

## 6. Dữ liệu dư thừa (extra/redundant data)

“Dư thừa” có thể xuất hiện ở nhiều tầng. Cần gọi đúng loại để xác định cách test.

### 6.1. Trường không được khai báo hoặc ngoài hợp đồng

Ví dụ API chỉ hỗ trợ customerId, showId, seatId, nhưng request thêm isAdmin = true.

~~~json
{
  "customerId": "H1",
  "showId": "S-101",
  "seatId": "A12",
  "isAdmin": true
}
~~~

Hành vi mong đợi phụ thuộc contract:
- Từ chối request vì có field không được hỗ trợ.
- Bỏ qua field lạ nhưng không thay đổi quyền.
- Lưu/forward field nếu API được thiết kế mở rộng và có quy tắc rõ.

Dù chính sách nào, hệ thống không được tin một field do client gửi để tự nâng quyền hoặc thay đổi dữ liệu nhạy cảm. Test cần xác minh cả response và security side effect.

### 6.2. Bản ghi trùng lặp

Ví dụ:
- Hai hold còn hiệu lực cho cùng một ghế.
- Hai payment record cho cùng một giao dịch logic.
- Hai tài khoản được tạo cho cùng một định danh phải duy nhất.
- Cùng một event được xử lý nhiều lần nhưng tạo nhiều vé.

Bản ghi trùng có thể đến từ retry, concurrency, import dữ liệu hoặc lỗi idempotency. Cần phân biệt:
- Duplicate request.
- Duplicate event.
- Duplicate business record.
- Duplicate test data.

Expected result có thể là từ chối bản ghi thứ hai, trả lại kết quả cũ theo idempotency hoặc cho phép bản ghi lặp nếu nghiệp vụ thực sự cho phép. Không áp một quy tắc “mọi thứ trùng đều phải bị từ chối”.

### 6.3. Phần tử hoặc dữ liệu không cần thiết

Ví dụ:
- Giỏ hàng chứa nhiều item hơn giới hạn được hỗ trợ.
- File import có cột lạ.
- Danh sách có phần tử rỗng hoặc phần tử không liên quan.
- Payload chứa metadata không thuộc phiên bản schema.
- Database có record mồ côi không còn quan hệ hợp lệ.

Test cần xác định dữ liệu dư thừa có:
- Bị từ chối rõ ràng.
- Được bỏ qua an toàn.
- Được lưu như extension theo hợp đồng.
- Gây cảnh báo hoặc đưa vào vùng cách ly.
- Làm thay đổi kết quả hợp lệ ngoài dự kiến hay không.

### 6.4. Dữ liệu dư thừa không đồng nghĩa dữ liệu lặp vô hại

Một trường không dùng có thể bị bỏ qua an toàn trong API, nhưng một bản ghi payment trùng có thể gây thu tiền hai lần. Đánh giá theo ngữ nghĩa, side effect và hậu quả, không chỉ theo số lượng field/record.

## 7. Giá trị biên và dữ liệu ngoài giới hạn

Dữ liệu thường gây lỗi ở ranh giới miền giá trị. Kết hợp phân vùng tương đương với phân tích giá trị biên giúp chọn test hiệu quả.

Ví dụ số vé mỗi đơn phải từ 1 đến 6:
- Dưới miền: 0.
- Biên dưới: 1.
- Giá trị thông thường: 3.
- Biên trên: 6.
- Trên miền: 7.

| Nhóm | Giá trị | Expected result |
|---|---:|---|
| Dưới biên | 0 | Từ chối theo validation. |
| Biên dưới | 1 | Chấp nhận nếu các điều kiện khác đạt. |
| Bên trong | 3 | Chấp nhận. |
| Biên trên | 6 | Chấp nhận. |
| Trên biên | 7 | Từ chối theo giới hạn. |

Cần làm rõ:
- Biên có bao gồm hay không (greater-than-or-equal hay greater-than).
- Đơn vị đo và quy tắc làm tròn.
- Kiểu số nguyên hay số thập phân.
- Giá trị cực lớn có thể gây overflow hoặc DoS không.
- Giá trị âm, zero và null có ý nghĩa khác nhau không.

### 7.1. Boundary test cho thời gian

Với hold hết hạn tại expiresAt, có thể kiểm tra:
- Trước thời điểm hết hạn.
- Đúng thời điểm hết hạn.
- Sau thời điểm hết hạn.
- Callback đến ngay trước/sau mốc.
- Scheduler xử lý trễ.
- Đồng hồ client và server lệch nhau.

Phải xác định nguồn thời gian có thẩm quyền, timezone và quy tắc tại đúng ranh giới. Tránh phụ thuộc vào đồng hồ máy tester.

## 8. Kiểu dữ liệu, định dạng và chuẩn hóa

Dữ liệu có thể hợp lệ về mặt nghiệp vụ nhưng khác biểu diễn. Hệ thống cần có quy tắc chuẩn hóa nhất quán.

### 8.1. Chuỗi và Unicode

Kiểm tra:
- Chuỗi ASCII và Unicode.
- Dấu tiếng Việt có dấu và dạng Unicode tổ hợp.
- Ký tự emoji hoặc ký tự ngoài BMP nếu sản phẩm hỗ trợ.
- Ký tự điều khiển, ký tự xuống dòng.
- Khoảng trắng đầu/cuối và nhiều khoảng trắng liên tiếp.
- Độ dài theo ký tự hay byte.

Không tự ý cắt bỏ hoặc biến đổi dữ liệu nếu requirement không cho phép. Với tên khách hàng, email, ghi chú và địa chỉ, cần xác định chính sách trim, normalization và giới hạn độ dài.

### 8.2. Số và tiền tệ

Kiểm tra:
- Integer, decimal, dấu âm.
- Dấu phân cách hàng nghìn/thập phân theo locale.
- Độ chính xác và làm tròn.
- Currency code.
- Giá trị zero và giá trị rất lớn.
- Tràn số và chuyển kiểu.

Không dùng số floating point nhị phân để khẳng định phép tính tiền chính xác nếu implementation yêu cầu decimal/minor units. Expected result cần theo quy tắc tiền tệ được duyệt.

### 8.3. Ngày giờ

Kiểm tra:
- ISO date/time và định dạng được hỗ trợ.
- Timezone và offset.
- Ngày nhuận, cuối tháng/năm.
- Mốc hết hạn.
- Timestamp thiếu timezone.
- Giá trị không tồn tại như ngày 30/02.
- Thời gian quá khứ/tương lai theo quy tắc.

### 8.4. File và payload

Nếu hệ thống nhận file:
- Định dạng và MIME type.
- Phần mở rộng so với nội dung thực.
- Kích thước 0, biên và vượt giới hạn.
- File bị hỏng hoặc bị cắt.
- Encoding.
- Tên file có ký tự đặc biệt.
- File có nội dung nhạy cảm hoặc mã độc theo phạm vi kiểm tra được phép.

Không dùng file nguy hiểm thật ngoài môi trường và quy trình kiểm thử được phê duyệt. Có thể dùng fixture an toàn đại diện để kiểm tra validation.

## 9. Dữ liệu quan hệ và tính toàn vẹn

Một bản ghi riêng lẻ có thể hợp lệ nhưng quan hệ với dữ liệu khác lại không hợp lệ.

Ví dụ:
- Order tham chiếu customer không tồn tại.
- Hold tham chiếu seat thuộc suất chiếu khác.
- Payment amount khác order total.
- Ticket thuộc order đã bị hủy.
- Hai hold còn hiệu lực cho cùng một seat.
- Coupon usage vượt giới hạn.
- Thời điểm paidAt sớm hơn createdAt nếu state model không cho phép.

### 9.1. Các loại ràng buộc

| Ràng buộc | Câu hỏi | Ví dụ |
|---|---|---|
| Referential integrity | Bản ghi liên quan có tồn tại và đúng quan hệ? | Order tham chiếu customer có thật. |
| Uniqueness | Giá trị có phải duy nhất? | Một payment reference không tạo hai giao dịch logic. |
| Consistency | Các giá trị có nhất quán với nhau? | Payment amount bằng số tiền order phải thu. |
| State invariant | Trạng thái có chuyển hợp lệ? | Ticket không được phát hành khi payment chưa đạt điều kiện. |
| Temporal constraint | Thứ tự thời gian có hợp lý? | Hold không thể hết hạn trước khi được tạo. |
| Authorization relation | Người dùng có quyền với bản ghi? | H2 không được xem order của H1. |

### 9.2. Tạo dữ liệu quan hệ có chủ đích

Khi setup, ghi rõ:
- ID và quan hệ giữa các bản ghi.
- Trạng thái ban đầu.
- Ai sở hữu bản ghi.
- Timestamp và nguồn thời gian.
- Constraint cần được giữ.
- Các bản ghi không được tồn tại.

Không chỉ ghi “có một order và một payment”. Cần nêu order nào liên kết payment nào, amount/currency là bao nhiêu và trạng thái mỗi bản ghi.

## 10. Kết hợp các lớp dữ liệu trong cùng một request

Một request có thể đồng thời chứa dữ liệu hợp lệ, không hợp lệ, thiếu và dư thừa. Cách kết hợp phụ thuộc mục tiêu.

### 10.1. Cô lập một điều kiện để kiểm tra validation

Ví dụ muốn kiểm tra quantity âm:
- Các field khác hợp lệ.
- Tài khoản và suất chiếu tồn tại.
- Ghế ở trạng thái phù hợp.
- Chỉ quantity = -1 vi phạm.

Cách này giúp biết failure có liên quan đúng validation đang thử.

### 10.2. Kiểm tra nhiều lỗi cùng lúc

Một số sản phẩm có quy tắc:
- Dừng ở lỗi đầu tiên.
- Trả danh sách mọi lỗi.
- Ưu tiên lỗi bảo mật hoặc lỗi cấu trúc trước.
- Không tiết lộ thông tin nhạy cảm dù nhiều trường sai.

Khi đó cần test riêng cho cách tổng hợp/ưu tiên lỗi. Expected result phải nêu:
- Các lỗi nào được trả.
- Thứ tự nếu contract yêu cầu.
- Field path và mã lỗi.
- Không có side effect.
- Không lộ dữ liệu nội bộ.

### 10.3. Ma trận dữ liệu minh họa

| Test | Trường hợp | Thay đổi chính | Kết quả cần xác minh |
|---|---|---|---|
| DATA-01 | Hợp lệ | Mọi field và quan hệ đều hợp lệ | Chấp nhận và lưu đúng. |
| DATA-02 | Không hợp lệ | quantity = -1 | Từ chối, không tạo hold. |
| DATA-03 | Thiếu | Bỏ seatId bắt buộc | Lỗi validation theo contract. |
| DATA-04 | Null | seatId = null | Hành vi đúng với schema, không tự hiểu như omitted. |
| DATA-05 | Rỗng | seatId = chuỗi rỗng | Từ chối nếu chuỗi rỗng không hợp lệ. |
| DATA-06 | Dư thừa | Thêm isAdmin = true | Bị từ chối hoặc bỏ qua theo contract; không nâng quyền. |
| DATA-07 | Trùng | Gửi lại cùng idempotency key | Không tạo side effect trùng. |
| DATA-08 | Quan hệ sai | showId không chứa seatId | Từ chối theo quy tắc quan hệ. |

Mỗi test nên có data fixture riêng hoặc cơ chế reset để kết quả không phụ thuộc test chạy trước.

## 11. Dữ liệu theo mục tiêu và rủi ro

Không cần tạo mọi giá trị có thể có. Chọn dữ liệu theo failure cần phát hiện.

### 11.1. Các câu hỏi ưu tiên

- Nếu dữ liệu được chấp nhận sai, hậu quả gì?
- Nếu dữ liệu bị từ chối sai, người dùng bị chặn ra sao?
- Dữ liệu có thể gây mất tiền, trùng giao dịch hoặc lộ thông tin không?
- Có xử lý dữ liệu đến từ nguồn không đáng tin?
- Có nhiều consumer hoặc hệ thống phụ thuộc?
- Có rủi ro khi retry, import, đồng bộ hoặc chạy đồng thời?
- Dữ liệu lịch sử có thể khác schema hiện tại?

### 11.2. Ví dụ ưu tiên theo rủi ro

| Vùng | Dữ liệu nên ưu tiên | Lý do |
|---|---|---|
| Thanh toán | amount âm, zero, sai currency, callback lặp, thiếu reference | Nguy cơ thu sai hoặc thu trùng. |
| Phân quyền | user khác chủ, role sai, field giả mạo, record không thuộc tenant | Nguy cơ truy cập trái phép. |
| Đặt ghế | ghế không tồn tại, đã bán, hold hết hạn, request đồng thời | Nguy cơ bán trùng hoặc mất ghế. |
| Import | field thiếu, field lạ, record trùng, encoding sai | Nguy cơ mất hoặc sai dữ liệu hàng loạt. |
| Báo cáo | null, record mồ côi, duplicate, giá trị lịch sử và quan hệ không nhất quán | Nguy cơ sai số liệu quyết định. |

## 12. Chuẩn bị dữ liệu kiểm thử

Có nhiều cách tạo dữ liệu. Chọn cách phù hợp mục tiêu, quyền truy cập và khả năng lặp.

### 12.1. Các chiến lược

- **Synthetic data:** tạo dữ liệu giả lập có cấu trúc giống thực tế nhưng không đại diện cho cá nhân thật.
- **Masked/de-identified data:** dùng dữ liệu đã được xử lý theo chính sách để giảm khả năng nhận diện.
- **Factory/fixture:** tạo dữ liệu bằng code hoặc cấu hình có version.
- **API setup:** tạo trạng thái qua API chính thức để kiểm tra cùng đường xử lý sản phẩm.
- **Database seed/migration:** nạp dữ liệu nền có kiểm soát khi cần setup nhanh.
- **Mock/stub:** giả lập dependency khi mục tiêu không phải kiểm tra hệ thống ngoài.
- **Sandbox provider:** dùng môi trường thử của đối tác cho tích hợp.
- **Snapshot/copy đã được phê duyệt:** dùng bản dữ liệu đại diện đã bảo vệ và giới hạn truy cập.

### 12.2. Chọn phương pháp theo mục tiêu

| Mục tiêu | Phương pháp thường phù hợp |
|---|---|
| Kiểm tra API validation | Gửi request trực tiếp với payload kiểm soát. |
| Kiểm tra luồng nghiệp vụ end-to-end | Setup qua API/UI và dependency đại diện. |
| Kiểm tra migration | Dữ liệu snapshot/fixture có schema và phân bố đại diện. |
| Kiểm tra concurrency | Fixture cô lập và cơ chế đồng bộ request. |
| Kiểm tra tích hợp thanh toán | Sandbox/provider test với reference riêng. |
| Kiểm tra xử lý file | Fixture file hợp lệ, hỏng, rỗng và gần/vượt giới hạn. |

Không dùng cách setup nội bộ để bỏ qua chính đường xử lý cần kiểm tra. Ví dụ, nếu mục tiêu là xác minh API tạo hold, chèn trực tiếp hold vào database không thay thế test gọi API.

### 12.3. Version hóa fixture

Một fixture nên có:
- ID/tên.
- Version.
- Mục đích và test case sử dụng.
- Cấu trúc dữ liệu.
- Điều kiện môi trường.
- Cách tạo và reset.
- Owner.
- Lịch sử thay đổi.

Khi schema thay đổi, fixture cũ có thể không còn hợp lệ. Cần cập nhật có kiểm soát và biết test nào bị ảnh hưởng.

## 13. Bảo vệ dữ liệu và quyền riêng tư

Dữ liệu kiểm thử có thể chứa thông tin cá nhân, dữ liệu tài chính, thông tin xác thực hoặc bí mật kinh doanh. Không mặc định dữ liệu production được phép sao chép sang test.

### 13.1. Nguyên tắc thực hành

- Ưu tiên synthetic data.
- Chỉ dùng dữ liệu đã được phê duyệt và xử lý theo chính sách.
- Giảm thiểu trường dữ liệu cần thiết.
- Che hoặc thay thế thông tin định danh khi phù hợp.
- Không ghi password, token, secret, số thẻ hoặc dữ liệu nhạy cảm vào test case/log.
- Giới hạn quyền truy cập fixture và artifact.
- Có thời hạn lưu trữ và quy trình xóa.
- Kiểm tra rằng dữ liệu đã mask không còn dễ liên kết ngược ngoài phạm vi cho phép.

Masking không tự động bảo đảm ẩn danh. Nếu dữ liệu còn có thể tái nhận diện bằng cách kết hợp thuộc tính, cần đánh giá theo chính sách và quy định áp dụng. Với thanh toán, dùng token hoặc sandbox test value được nhà cung cấp quy định; không dùng thông tin thẻ thật.

### 13.2. Dữ liệu giả lập vẫn phải thực tế về mặt quy tắc

Synthetic data không nên chỉ là các chuỗi tùy ý. Nó cần phản ánh:
- Phân bố và quan hệ có ý nghĩa.
- Giá trị biên.
- Trạng thái hiếm nhưng quan trọng.
- Locale/timezone.
- Quy tắc nghiệp vụ và tính toàn vẹn.
- Các trường hợp không hợp lệ cần kiểm tra.

Dữ liệu giả lập quá đơn giản có thể khiến test pass nhưng bỏ lỡ lỗi xuất hiện với dữ liệu thực tế.

## 14. Tính cô lập, duy nhất và khả năng lặp lại

Test data cần tránh xung đột giữa các test và giữa các lần chạy.

### 14.1. Cô lập dữ liệu

- Dùng namespace/tenant/test run riêng nếu có.
- Tạo ID duy nhất cho mỗi execution.
- Không để test song song dùng chung ghế, coupon hoặc payment reference.
- Reset trạng thái sau test.
- Kiểm tra cleanup thành công.
- Khai báo dependency nếu test phải chạy theo thứ tự.

### 14.2. Idempotency và dữ liệu trùng

Nếu test gửi lại request:
- Dùng cùng idempotency key khi mục tiêu là kiểm tra retry của cùng một thao tác.
- Dùng key khác khi mục tiêu là hai thao tác độc lập.
- Ghi rõ event/request ID.
- Xác minh cả response lẫn side effect.
- Không nhầm duplicate do test setup với duplicate do sản phẩm.

### 14.3. Dữ liệu thời gian và ngẫu nhiên

- Dùng test clock hoặc timestamp cố định khi kiểm tra expiry.
- Ghi timezone/offset.
- Dùng seed cố định nếu sinh dữ liệu ngẫu nhiên cần tái hiện.
- Không dựa vào thời gian thực không kiểm soát.
- Với kiểm thử tải, ghi phân bố và cách sinh dữ liệu để kết quả có thể diễn giải.

## 15. Oracle và xác minh dữ liệu sau xử lý

Dữ liệu đầu vào chỉ là một nửa câu chuyện. Phải xác định dữ liệu đầu ra và trạng thái cuối cần kiểm tra.

### 15.1. Các nơi quan sát

| Nơi quan sát | Điều cần kiểm tra |
|---|---|
| UI | Thông báo, trạng thái và dữ liệu người dùng nhìn thấy. |
| API response | Status, schema, error code và field value. |
| Database | Bản ghi, quan hệ, constraint và trạng thái. |
| Event/message | Sự kiện phát ra, payload và số lần xử lý. |
| External provider | Reference, trạng thái sandbox và đối soát. |
| Audit/log | Sự kiện cần lưu, khả năng truy vết và không lộ secret. |
| Report | Tổng hợp có khớp dữ liệu nguồn không. |

### 15.2. Không kiểm tra quá sâu vào implementation nếu không cần

Nếu requirement nói API phải từ chối dữ liệu sai, response contract và trạng thái quan sát được có thể đủ. Không cần truy vấn mọi bảng nội bộ nếu điều đó làm test phụ thuộc implementation.

Nhưng với rủi ro trùng giao dịch hoặc sai tiền, cần oracle đủ mạnh để xác minh side effect và tính toàn vẹn. Có thể dùng API quản trị, event log hoặc database test được cấp quyền.

### 15.3. Expected result cho dữ liệu bị từ chối

Một test invalid data nên xác minh:
- Request bị từ chối đúng quy tắc.
- Field path/error code đúng nếu contract yêu cầu.
- Không có bản ghi sai.
- Không phát sinh payment/notification/event trái phép.
- Dữ liệu hợp lệ hiện có không bị thay đổi.
- Response không tiết lộ thông tin nhạy cảm.

## 16. Dữ liệu cho import, batch và xử lý file

Với import/batch, một file có thể chứa nhiều record thuộc các nhóm khác nhau. Cần xác định hệ thống xử lý theo transaction toàn bộ hay chấp nhận từng dòng.

Ví dụ file import khách hàng:
- Dòng hợp lệ.
- Email sai định dạng.
- Thiếu customer ID bắt buộc.
- Dòng trùng email.
- Cột không được hỗ trợ.
- Dòng có encoding không hợp lệ.
- File rỗng hoặc vượt giới hạn.

Các câu hỏi:
- Một dòng sai có làm rollback cả file không?
- Hệ thống có tiếp tục xử lý dòng khác?
- Báo cáo lỗi có chỉ ra row/column không?
- Dòng trùng được reject, merge hay update?
- Có lưu một phần dữ liệu khi batch fail?
- Có thể chạy lại file mà không tạo record trùng?
- File gốc và dữ liệu lỗi được lưu/bảo vệ bao lâu?

Không tự chọn expected result cho partial success nếu nghiệp vụ chưa quy định. Đây là hành vi cần được đặc tả rõ.

## 17. Coverage dữ liệu và đánh giá theo rủi ro

Coverage không chỉ là số lượng record hoặc payload đã gửi. Cần xác định đang đo loại bao phủ nào.

### 17.1. Các góc nhìn coverage

- **Partition coverage:** các lớp tương đương hợp lệ/không hợp lệ đã có đại diện.
- **Boundary coverage:** giá trị ở dưới, tại và trên ranh giới đã được thử.
- **Presence coverage:** omitted, null, empty, whitespace và present được xem xét khi có ý nghĩa.
- **Rule coverage:** các quy tắc validation/nghiệp vụ quan trọng đã được kiểm tra.
- **Combination coverage:** các tổ hợp điều kiện được kiểm tra theo tiêu chí đã chọn.
- **Relationship coverage:** quan hệ, uniqueness và invariant dữ liệu được kiểm tra.
- **Data lifecycle coverage:** tạo, cập nhật, xóa, hết hạn, retry và cleanup.
- **Source coverage:** nguồn dữ liệu và dependency quan trọng đã được đại diện.

### 17.2. Ví dụ báo cáo có mẫu số

Giả sử có 12 partition dữ liệu được xác định trong phạm vi:
- 9 partition đã có test.
- 2 partition có test nhưng chưa chạy.
- 1 partition chưa có test.

Có thể báo:
- Partition có thiết kế test: 11/12 = 91,7%.
- Partition đã thực thi: 9/12 = 75%.
- Partition đã pass: cần đếm riêng theo kết quả thực thi, không lấy số thiết kế làm mẫu số pass.

Phải nói rõ blocked/not run và test pass/fail. Không tính một partition đã bao phủ chỉ vì có payload trong tài liệu nếu chưa có test hoặc bằng chứng phù hợp.

### 17.3. Ưu tiên theo hậu quả

| Rủi ro | Dữ liệu cần ưu tiên |
|---|---|
| Thu tiền sai/trùng | amount âm, zero, sai currency, callback lặp, thiếu reference. |
| Lộ dữ liệu | User khác chủ, role sai, field giả mạo, record không thuộc tenant. |
| Sai tồn kho/ghế | Record trùng, trạng thái đồng thời, quan hệ mồ côi, thời điểm hết hạn. |
| Mất dữ liệu import | Field thiếu, field lạ, dòng lỗi, encoding, record trùng và retry. |
| Sai báo cáo | Null, record mồ côi, duplicate, giá trị lịch sử và quan hệ không nhất quán. |

Không cần ưu tiên mọi lớp dữ liệu như nhau. Hãy chọn tập dữ liệu đủ để cung cấp bằng chứng có giá trị cho failure có hậu quả cao.

## 18. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách làm tốt hơn |
|---|---|---|
| Chỉ dùng dữ liệu hợp lệ | Bỏ sót validation và xử lý lỗi. | Bao phủ valid, invalid, missing và extra theo rủi ro. |
| Gộp omitted, null và empty | Không kiểm tra đúng contract. | Tạo test riêng khi semantics khác nhau. |
| Gọi mọi field lạ là lỗi | Có thể trái với API extension policy. | Xác định contract: reject, ignore hay support. |
| Chỉ kiểm tra response | Bỏ sót side effect hoặc dữ liệu sai. | Đối chiếu trạng thái, quan hệ và hệ thống phụ thuộc. |
| Dùng dữ liệu dùng chung | Test tranh chấp, không tái hiện ổn định. | Cô lập fixture và tạo ID riêng. |
| Dùng dữ liệu production không kiểm soát | Rủi ro riêng tư và bảo mật. | Ưu tiên synthetic hoặc dữ liệu đã được phê duyệt/bảo vệ. |
| Không kiểm tra bản ghi trùng | Retry/concurrency có thể tạo giao dịch hoặc vé trùng. | Test idempotency và uniqueness. |
| Dùng dữ liệu quá đơn giản | Không đại diện cho biên và quan hệ thật. | Tạo fixture có trạng thái và ràng buộc thực tế. |
| Không reset sau test | Kết quả phụ thuộc thứ tự chạy. | Cleanup, reset và kiểm tra trạng thái nền. |
| Đếm payload thành coverage | Báo cáo phóng đại mức kiểm thử. | Định nghĩa partition/rule/combination và mẫu số. |

## 19. Bài tập thực hành

### Tình huống

Một API tạo đơn đặt vé nhận:
- customerId bắt buộc.
- showId bắt buộc.
- seatIds là danh sách từ 1 đến 6 ghế.
- couponCode tùy chọn.
- notes tùy chọn, tối đa 200 ký tự.

Hệ thống phải đảm bảo:
- Khách có quyền đặt.
- Suất chiếu đang mở bán.
- Ghế thuộc suất chiếu và còn khả dụng.
- Coupon nếu có phải hợp lệ theo chính sách.
- Không tạo đơn trùng khi client retry cùng idempotency key.

**Yêu cầu:**
1. Đề xuất dữ liệu hợp lệ cho một đơn.
2. Tạo ít nhất một trường hợp sai kiểu, sai miền, sai quan hệ và sai trạng thái.
3. Phân biệt couponCode omitted, null, empty và whitespace.
4. Thiết kế test cho seatIds bị thiếu, rỗng, có 7 phần tử và chứa ghế trùng.
5. Thiết kế test payload có field dư isAdmin.
6. Nêu expected result và side effect cần xác minh.
7. Đề xuất fixture, cách cô lập và cleanup.

### Gợi ý lời giải

| Test | Dữ liệu | Kết quả mong đợi |
|---|---|---|
| VALID-01 | Customer có quyền; show mở; 2 ghế AVAILABLE; coupon omitted | Tạo đơn theo default đã quy định; không tự áp coupon. |
| INVALID-01 | seatIds có 7 phần tử | Từ chối theo giới hạn; không tạo đơn. |
| INVALID-02 | seatIds chứa ghế thuộc show khác | Từ chối theo quan hệ. |
| INVALID-03 | Ghế đã SOLD | Từ chối giữ/đặt ghế; không phát hành vé. |
| MISSING-01 | Bỏ customerId | Lỗi trường bắt buộc theo contract. |
| MISSING-02 | seatIds là danh sách rỗng | Từ chối vì số lượng ghế nhỏ hơn 1. |
| EXTRA-01 | Thêm isAdmin = true | Reject hoặc ignore theo contract; không nâng quyền. |
| DUP-01 | Hai ghế có cùng seatId | Từ chối hoặc chuẩn hóa theo quy tắc được duyệt; không tạo vé trùng. |
| RETRY-01 | Gửi lại cùng request và idempotency key | Không tạo đơn/payment/ticket thứ hai. |

Với coupon:
- Omitted: kiểm tra default.
- Null: kiểm tra semantics null theo schema.
- Empty: kiểm tra chuỗi rỗng.
- Whitespace: kiểm tra trim/normalization nếu có.
Không giả định bốn trường hợp này giống nhau.

## 20. Mẫu test data record và checklist

### 20.1. Mẫu record dữ liệu

~~~yaml
dataSetId: BOOKING-HOLD-VALID-01
version: 1
purpose: Tao du lieu hop le cho test giu ghe
scope:
  environment: staging-test
  testCases:
    - TC-HOLD-001
entities:
  customer:
    id: H1
    role: CUSTOMER
    status: ACTIVE
  show:
    id: S-101
    status: ON_SALE
  seat:
    id: A12
    showId: S-101
    status: AVAILABLE
relationships:
  - customer H1 duoc phep dat ve
  - seat A12 thuoc show S-101
setup:
  method: approved_test_fixture
cleanup:
  method: reset_fixture
  verify: khong con hold hoac order tu lan chay truoc
sensitivity: synthetic
~~~

Mẫu này minh họa cách mô tả fixture. Không lưu secret hoặc dữ liệu cá nhân thật trong YAML/Markdown; giá trị thực tế cần tuân theo schema và công cụ của dự án.

### 20.2. Checklist

**Phân loại và thiết kế**
- [ ] Đã xác định test basis và rule áp dụng?
- [ ] Có dữ liệu hợp lệ đại diện cho luồng chính?
- [ ] Có dữ liệu sai kiểu, định dạng, miền, quan hệ hoặc trạng thái khi cần?
- [ ] Đã phân biệt omitted, null, empty, whitespace và empty collection?
- [ ] Đã xác định field lạ, phần tử dư, bản ghi trùng và dữ liệu không liên quan?
- [ ] Đã chọn giá trị biên và tổ hợp theo rủi ro?

**Chuẩn bị và bảo vệ**
- [ ] Fixture có ID/version, owner và cách reset?
- [ ] Dữ liệu cô lập giữa test và giữa execution?
- [ ] Quan hệ và trạng thái ban đầu được xác minh?
- [ ] Dữ liệu nhạy cảm được loại bỏ, tổng hợp hoặc bảo vệ theo chính sách?
- [ ] Dependency/sandbox và thời gian được kiểm soát?

**Thực thi và kết luận**
- [ ] Expected result có oracle ở lớp phù hợp?
- [ ] Kiểm tra cả response, trạng thái lưu và side effect cần thiết?
- [ ] Test invalid xác minh không tạo dữ liệu sai?
- [ ] Test duplicate xác minh idempotency/uniqueness theo contract?
- [ ] Coverage có loại, mẫu số và trạng thái rõ?
- [ ] Blocked/not run và rủi ro tồn dư được ghi?

## 21. Ghi nhớ

Dữ liệu kiểm thử cần được chọn theo quy tắc và rủi ro. **Dữ liệu hợp lệ** chứng minh hệ thống xử lý đúng luồng được phép; **dữ liệu không hợp lệ** kiểm tra khả năng từ chối an toàn; **dữ liệu thiếu** kiểm tra semantics của trường và quan hệ vắng mặt; **dữ liệu dư thừa** kiểm tra field lạ, phần tử hoặc bản ghi lặp và side effect ngoài hợp đồng.

Hãy phân biệt rõ omitted, null, empty và whitespace; kết hợp dữ liệu biên, dữ liệu quan hệ, trạng thái và concurrency. Chuẩn bị fixture có version, cô lập giữa các test, bảo vệ dữ liệu nhạy cảm và xác minh kết quả ở nơi phù hợp. Một payload được gửi không tự động là coverage; phải có expected result, oracle và bằng chứng.

Trước khi chạy test, hãy hỏi: **“Dữ liệu này đại diện cho quy tắc hoặc rủi ro nào, trạng thái ban đầu có đúng không, hệ thống phải chấp nhận/từ chối điều gì và tôi sẽ chứng minh kết quả bằng cách nào?”**
