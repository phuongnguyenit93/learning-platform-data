# Viết đặc tả giao diện cho dữ liệu gửi, phản hồi và mã lỗi

Một ví dụ JSON đúng cấu trúc chưa đủ làm đặc tả tích hợp. Bên gửi còn cần biết khi nào được gửi, dữ kiện có nghĩa gì, phản hồi xác nhận bước nào và phải làm gì khi không nhận được kết quả. Bên nhận cần cùng hiểu điều kiện xử lý, khóa nhận diện và tác động nghiệp vụ được phép tạo ra.

Trong bài, “giao diện” là **hợp đồng trao đổi giữa các hệ thống**, không chỉ là màn hình. API HTTP/JSON được dùng để minh họa; cách tư duy về nghĩa dữ liệu và kết quả cũng áp dụng cho các hình thức trao đổi khác.

Các endpoint, tên trường, mã lỗi và phương án phản hồi dưới đây là giả lập để học cách đặc tả, chưa phải hợp đồng đã được một đối tác chấp thuận.

## 1. Kết quả học tập

Sau bài học, người học có thể:

- Viết đặc tả có mục đích, bên gửi/nhận, dữ liệu, điều kiện và kết quả.
- Phân biệt quy tắc nghiệp vụ với kiểu dữ liệu và định dạng truyền.
- Mô tả phản hồi tiếp nhận khác với kết quả xử lý nghiệp vụ.
- Xây dựng danh mục mã lỗi đủ để bên gọi chọn hành động tiếp theo.
- Đặc tả truyền lặp, cùng khóa khác nội dung và kết quả chưa xác định.
- Liên kết hợp đồng với nguồn quy tắc, dữ liệu và các tình huống kiểm chứng.
- Ghi rõ điều chưa biết thay vì tự đặt SLA, thẩm quyền hoặc chính sách xử lý.

OpenAPI cung cấp cách mô tả API HTTP để người và công cụ hiểu hoạt động, dữ liệu và phản hồi. Tuy nhiên, một tệp mô tả đúng cấu trúc vẫn cần nội dung nghiệp vụ có căn cứ; tên trường và mã trạng thái không tự giải thích mọi hệ quả của giao diện. [OpenAPI Specification 3.1.1](https://spec.openapis.org/oas/v3.1.1.html)

## 2. Đặc tả giao diện cần trả lời những gì?

| Lớp | Câu hỏi chính | Đầu ra thực hành |
|---|---|---|
| Mục đích | Trao đổi để hoàn thành việc gì? | Phạm vi nghiệp vụ và điểm kết thúc |
| Vai trò | Ai gửi, ai nhận, ai xác nhận dữ kiện? | Danh mục luồng và nguồn |
| Dữ liệu | Mỗi trường có nghĩa gì, được biểu diễn thế nào? | Từ điển, schema, ví dụ |
| Xử lý | Điều kiện nào được kiểm tra và hành động nào xảy ra? | Quy tắc, thứ tự, phụ thuộc |
| Phản hồi | Bên gọi được biết điều gì sau từng kết quả? | Hợp đồng phản hồi thành công và lỗi |
| Ngoại lệ | Gửi lại, thiếu, trùng, mất phản hồi hoặc xung đột thì sao? | Ngữ nghĩa thử lại và kết quả chưa xác định |
| Kiểm chứng | Dựa vào đâu để kết luận đáp ứng? | Ca, bằng chứng và giới hạn |

Một giao diện có thể kết thúc ở việc tiếp nhận để xử lý sau. Không được gọi phạm vi đó là hoàn tất toàn bộ nghiệp vụ nếu các bước phía sau chưa được kiểm chứng.

### 2.1. Bên gửi không luôn là nguồn nghiệp vụ

Một cổng trung gian có thể chuyển tiếp dữ kiện từ nguồn khác. Đặc tả cần chỉ ra nguồn nội dung, nơi ánh xạ và bên trực tiếp gửi ở từng chặng.

Tương tự, bên nhận phản hồi có thể chỉ hiển thị kết quả, không có quyền sửa dữ kiện nguồn. Quyền gọi, quyền sử dụng dữ liệu và quyền hiệu chỉnh cần được xác định theo trách nhiệm thực tế.

### 2.2. Câu hỏi trước khi chọn cấu trúc JSON

- Đây là lệnh yêu cầu thực hiện hay thông báo một sự kiện?
- Một thông điệp biểu thị một đối tượng nghiệp vụ hay một lô?
- Kết quả cần ngay hay có phần xử lý sau?
- Bên gọi cần biết đã nhận, đã ghi nhận hay đã hoàn tất hành động nào?
- Khóa nào nhận diện nghiệp vụ; khóa nào chỉ nhận diện lần truyền?
- Nguồn nào xác nhận dữ kiện và quy tắc?
- Phần nào chưa có căn cứ để chốt?

Đừng để một mẫu JSON có sẵn vô tình quyết định những câu trả lời này.

## 3. Đặc tả dữ liệu gửi

### 3.1. Một hàng từ điển trường phải có nghĩa

| Thông tin | Cần mô tả |
|---|---|
| Tên và đường dẫn trường | Vị trí trong thông điệp, nhận diện rõ khi báo lỗi |
| Nghĩa nghiệp vụ | Dữ kiện biểu thị gì, dùng cho điều kiện hoặc kết quả nào |
| Nguồn | Ai/hệ thống nào cung cấp và xác nhận |
| Kiểu và cách biểu diễn | Chuỗi, số, boolean, đối tượng; định dạng cụ thể nếu có |
| Đơn vị/phạm vi | VND, thời điểm, miền mã hoặc phạm vi định danh |
| Bắt buộc | Khi nào phải có, phụ thuộc hành động/điều kiện nào |
| Giá trị thiếu | Phân biệt không gửi, null, rỗng và chưa biết |
| Kiểm tra | Miền, ranh giới, quan hệ với trường khác |
| Chuyển đổi | Quy tắc ánh xạ hoặc chuẩn hóa có căn cứ |
| Ví dụ | Giá trị minh họa, không tự thay danh mục hợp lệ |
| Quy tắc nguồn | Mã/phiên bản và nội dung liên quan |

Không tự đặt độ dài, hạn mức hoặc tập mã vì cần điền kín mẫu. Nếu giới hạn kỹ thuật cần được chọn, ghi đây là quyết định thiết kế cần xác nhận, kèm ảnh hưởng tới dữ liệu thực tế.

### 3.2. Vắng trường, null và rỗng không tự đồng nghĩa

Ví dụ giả lập về một trường:

- Không gửi: trường không có trong thông điệp.
- Gửi null: trường có nhưng không mang một giá trị cụ thể.
- Gửi chuỗi rỗng: đã có một giá trị chuỗi, độ dài bằng 0.
- Gửi “UNKNOWN”: một mã ký hiệu, chỉ có nghĩa nếu hợp đồng định nghĩa.

Với cập nhật, vắng trường có thể được thiết kế là giữ nguyên, còn null có thể nghĩa xóa hoặc chưa biết. Không được mặc định cách hiểu đó cho mọi API. Hợp đồng phải nói rõ từng trường và hành động.

Không tự đổi giá trị thiếu thành 0 hoặc false. Việc đó có thể làm mất thông tin và khiến quyết định nghiệp vụ đi sai nhánh.

### 3.3. Định danh khác đại lượng

Một mã vận đơn chứa chữ số vẫn có thể là định danh chuỗi. Chuyển sang số có thể làm mất số 0 đầu hoặc đổi cách ghép khóa. Cần xác nhận cách biểu diễn, phân biệt chữ hoa/thường và quy tắc khoảng trắng theo nguồn; không chuẩn hóa tùy ý.

Số tiền là đại lượng có đơn vị. Giá trị, chuỗi người dùng nhập và cách truyền cần được phân biệt. Nếu nguồn yêu cầu số nguyên dương, một schema hoặc biểu thức kiểm tra phải giữ cả “nguyên” và “dương”, không chỉ lớn hơn 0.

### 3.4. Mốc thời gian phải có ý nghĩa

Nên phân biệt:

- Thời điểm nghiệp vụ xảy ra.
- Thời điểm bên gửi tạo/gửi thông điệp.
- Thời điểm bên nhận quan sát.
- Thời điểm thực hiện bước xử lý.

Định dạng thời gian không tự chứng minh thứ tự nghiệp vụ hoặc độ tin cậy của đồng hồ. Nếu logic phụ thuộc thời gian, cần nguồn, quy ước và quy tắc xử lý dữ kiện đến muộn. Không tự dùng mốc nhận cuối để kết luận trạng thái nghiệp vụ cuối.

## 4. Kiểm tra cấu trúc và kiểm tra nghiệp vụ

Schema có thể diễn đạt kiểu, trường bắt buộc và một số ràng buộc. Nó chưa tự xác nhận dữ kiện thuộc đúng đối tượng, nguồn có quyền hoặc hành vi được phép theo trạng thái hiện tại.

| Kiểm tra | Ví dụ |
|---|---|
| Cấu trúc/cú pháp | Nội dung có đọc được theo định dạng và schema không? |
| Miền dữ liệu | Số tiền có nguyên dương, mã có thuộc miền được xác nhận không? |
| Quan hệ dữ kiện | Đầu vào nào phải đạt trước quyết định tiếp theo? |
| Quyền và phạm vi | Chủ thể có được thao tác trên đối tượng này không? |
| Tình trạng hiện tại | Hành động còn phù hợp ở lúc xử lý không? |
| Nhận diện truyền lặp | Đây là ý định mới hay gửi lại cùng yêu cầu? |

Các kiểm tra quyền vẫn cần thực hiện phù hợp. Quy tắc “kiểm tra tiền trước” trong tình huống phê duyệt là thứ tự nghiệp vụ giữa tiền, chứng từ và chọn cấp; nó không có nghĩa bỏ qua kiểm soát quyền gọi giao diện.

Nếu trả nhiều lỗi một lần, cần nói rõ lỗi nào có thể kiểm tra độc lập. Không được chạy quyết định nghiệp vụ có tác động trên dữ kiện chưa đạt chỉ để tạo đủ danh sách thông báo.

## 5. Ví dụ hợp đồng tiếp nhận sự kiện giao hàng

### 5.1. Dữ kiện nghiệp vụ đã cho

Tình huống giả lập có sự kiện API giao hàng **đến sai thứ tự, gửi trùng hoặc thất lạc**. Đối soát theo **mã vận đơn + mã sự kiện**.

Dữ kiện chưa có danh sách trạng thái, thứ tự nghiệp vụ, SLA, nguồn truy vấn lại hoặc cơ chế hiệu chỉnh. Không tự thêm những điều đó vào hợp đồng như quy tắc đã được xác nhận.

### 5.2. Các lựa chọn bổ sung của bản nháp

Để minh họa, bài **đề xuất một hợp đồng giả lập**:

- S gửi một sự kiện cho mỗi yêu cầu tới I.
- I tiếp nhận để xử lý tiếp; phản hồi tiếp nhận không khẳng định trạng thái giao hàng đã cập nhật.
- Endpoint minh họa là POST /shipping-events.
- Nội dung JSON gồm hai thành phần khóa và một đối tượng dữ kiện.
- Cùng cặp khóa, cùng nội dung theo phép so sánh được thống nhất là truyền lại.
- Cùng cặp khóa, khác nội dung được ghi là xung đột, không tự ghi đè.

Đây là lựa chọn để học cách viết đặc tả, chưa phải khả năng hoặc cam kết của đối tác thật. Phép so sánh nội dung, cấu trúc dữ kiện, quyền gọi và cơ chế theo dõi kết quả còn cần xác nhận trước triển khai.

### 5.3. Từ điển bản nháp

| Trường đề xuất | Kiểu | Điều kiện của bản nháp | Nghĩa/giới hạn |
|---|---|---|---|
| trackingNumber | string | Có mặt, không rỗng | Mã vận đơn; không tự chuyển sang số |
| eventId | string | Có mặt, không rỗng | Dùng cùng trackingNumber để đối soát |
| eventData | object | Có mặt | Dữ kiện sự kiện; cấu trúc và danh mục nghiệp vụ chưa được cung cấp |

Hai điều kiện “không rỗng” là lựa chọn cấu trúc của bản nháp minh họa, không xác định định dạng thực tế của một nhà vận chuyển. Chưa có độ dài tối đa hoặc biểu thức mã để điền.

Nếu eventData chứa mốc thời gian hoặc mã trạng thái, các trường đó cần từ điển, nguồn và ánh xạ riêng. Không dùng một đối tượng tùy ý thay phần đặc tả nghiệp vụ còn thiếu rồi kết luận giao diện đã hoàn chỉnh.

### 5.4. Ví dụ yêu cầu

```http
POST /shipping-events
Content-Type: application/json
```

```json
{
  "trackingNumber": "VD-DEMO-01",
  "eventId": "EV-DEMO-A",
  "eventData": {
    "sourceCode": "CODE_DEMO"
  }
}
```

sourceCode và CODE_DEMO chỉ minh họa một trường bên trong dữ kiện. Chưa có căn cứ cho danh mục hoặc ý nghĩa trạng thái. Ví dụ không bao gồm thông tin xác thực thật; đặc tả triển khai phải xác định cơ chế và phạm vi gọi cùng bên kỹ thuật phù hợp.

### 5.5. Schema khung để phát hiện phần còn thiếu

```yaml
type: object
required:
  - trackingNumber
  - eventId
  - eventData
properties:
  trackingNumber:
    type: string
    minLength: 1
  eventId:
    type: string
    minLength: 1
  eventData:
    type: object
    description: Cấu trúc nghiệp vụ và các ràng buộc cần được xác nhận.
```

Đây là **mảnh schema**, không phải tài liệu OpenAPI hoàn chỉnh. Nó chỉ mô tả khung, chưa kiểm soát nội dung eventData, trường ngoài danh sách, phân quyền hoặc logic sự kiện.

Một quyết định về việc chấp nhận/từ chối trường bổ sung cần được ghi rõ theo chiến lược tương thích. Không tự áp “bỏ qua mọi trường lạ” hoặc “từ chối mọi trường lạ” mà chưa xem tác động giữa các phiên bản.

## 6. Đặc tả phản hồi thành công

### 6.1. “Thành công” của thao tác nào?

Trong ví dụ tiếp nhận để xử lý sau, có thể chọn 202 cho yêu cầu mới đã được tiếp nhận. Theo HTTP, 202 không nói xử lý đã hoàn tất. Hợp đồng phải chỉ ra nghĩa bổ sung mà hệ thống thực sự bảo đảm, không suy một phản hồi này thành trạng thái nghiệp vụ cuối. [RFC 9110 — 202 Accepted](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.3.3)

**Phương án phản hồi giả lập:**

```json
{
  "receiptId": "RCPT-DEMO-01",
  "trackingNumber": "VD-DEMO-01",
  "eventId": "EV-DEMO-A",
  "receiptStatus": "ACCEPTED_FOR_PROCESSING"
}
```

receiptId là nhận diện tiếp nhận được đề xuất, khác khóa sự kiện nghiệp vụ. Trong bản nháp này, ACCEPTED_FOR_PROCESSING chỉ nghĩa I đã hoàn tất bước tiếp nhận được mô tả để xử lý tiếp, không khẳng định:

- Mọi bên phía sau đã tiêu thụ.
- Trạng thái giao hàng đã đổi.
- Chuỗi sự kiện đã đầy đủ.
- Việc giao hàng đã hoàn tất.

Muốn cam kết đã lưu ở đâu, khả năng khôi phục hoặc thời gian xử lý, hợp đồng phải có bằng chứng và quyết định thiết kế tương ứng. Không lấy riêng mã 202 làm cam kết đó.

### 6.2. Gửi lại cùng sự kiện

Có thể thiết kế phản hồi 200 cho cùng cặp khóa và nội dung đã tiếp nhận, với kết quả minh họa:

```json
{
  "receiptId": "RCPT-DEMO-01",
  "trackingNumber": "VD-DEMO-01",
  "eventId": "EV-DEMO-A",
  "receiptStatus": "ALREADY_ACCEPTED"
}
```

Đây là lựa chọn của bản nháp. ALREADY_ACCEPTED vẫn chỉ xác nhận phạm vi tiếp nhận, không chứng minh nghiệp vụ sau đó thành công. Không đặt tên “PROCESSED” nếu chưa có bằng chứng xử lý tương ứng.

Hợp đồng cũng cần xác định khi hai lần gửi đến gần nhau, cách nhận diện và kết quả có còn nhất quán không. Chi tiết hiện thực do bên kỹ thuật lựa chọn và kiểm chứng; BA cần giữ nghĩa không tạo thêm tác động do truyền lặp.

### 6.3. Theo dõi xử lý sau tiếp nhận

Nếu cần biết kết quả sau đó, phải đặc tả cơ chế đã được xác nhận: truy vấn, thông báo kết quả, đối soát hoặc một cách khác. Không tự thêm một endpoint đọc kết quả hay cam kết callback khi bên cung cấp chưa có.

Cơ chế đó cần nói trạng thái nào của bước xử lý, đối tượng nào, nguồn nào và cách liên hệ về sự kiện/yêu cầu trước. Một thông điệp kết quả sau này là một luồng riêng, có bên gửi/nhận, dữ liệu và lỗi riêng.

## 7. Mã lỗi cần giúp bên gọi chọn hành động

### 7.1. Mã HTTP khác mã ứng dụng

Mã HTTP mô tả loại phản hồi theo giao thức. Mã ứng dụng có thể chỉ nguyên nhân cụ thể trong miền tích hợp. Câu chữ chi tiết phục vụ người đọc; bên gọi không nên phải phân tích một câu tiếng Việt để quyết định nhánh xử lý.

Một danh mục nên có:

- Mã ổn định và nghĩa.
- Điều kiện phát sinh.
- Mã HTTP hoặc loại phản hồi tương ứng khi áp dụng.
- Trường/đối tượng liên quan.
- Hành động đã xảy ra hoặc được bảo đảm chưa xảy ra.
- Hướng xử lý và điều kiện được thử lại.
- Thông tin nào được phép trả cho người gọi.
- Ví dụ và ca kiểm chứng.

Không chỉ ghi “lỗi 001, thử lại”. Thử lại dữ kiện sai không tự làm nó đúng; thử lại một tác vụ kết quả chưa biết có thể tạo lặp nếu không có hợp đồng phù hợp.

### 7.2. Danh mục bản nháp cho giao hàng

Các ánh xạ sau là **phương án giả lập**, cần thống nhất trong hợp đồng thật.

| Điều kiện | HTTP đề xuất | Mã ứng dụng đề xuất | Hành vi của bản nháp |
|---|---:|---|---|
| Không đọc được JSON | 400 | INVALID_JSON | Từ chối nội dung không đọc được, không tiếp nhận sự kiện mới |
| JSON đọc được nhưng thiếu/sai trường theo schema | 422 | INVALID_EVENT_INPUT | Trả chi tiết trường phù hợp; sửa dữ liệu trước khi gửi lại |
| Cùng cặp khóa, khác nội dung | 409 | EVENT_KEY_CONFLICT | Không ghi đè bản đã có; cần xác minh nguồn/hợp đồng |
| Không đủ quyền theo cơ chế được chọn | 403 khi phù hợp tình huống xác thực | FORBIDDEN_OPERATION | Không thực hiện hành động bị cấm; chi tiết phải phù hợp quyền xem |
| Tạm không phục vụ | 503 khi phù hợp nguyên nhân | SERVICE_UNAVAILABLE | Không suy ra tác động nghiệp vụ chỉ từ mã; theo điều kiện thử lại đã xác nhận |

422 trong bản nháp dùng cho nội dung có thể đọc nhưng không đạt điều kiện; 400 dùng cho JSON hỏng. Đây không phải cách phân loại duy nhất cho mọi API.

409 biểu thị xung đột với trạng thái tài nguyên hiện tại; việc chọn nó cho cùng khóa khác nội dung cần đi cùng nghĩa và hướng xử lý trong hợp đồng. [RFC 9110 — 409 Conflict](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.10)

Chi tiết xác thực, lỗi truy cập, định dạng không hỗ trợ hoặc giới hạn tải phải được bổ sung theo thiết kế thật. Không coi bảng này bao phủ mọi lỗi chỉ vì có một dòng lỗi kỹ thuật chung.

### 7.3. Ví dụ Problem Details

RFC 9457 cung cấp cấu trúc problem details để mô tả lỗi HTTP có thể được máy đọc. Có thể dùng cấu trúc đó và thêm trường mở rộng có tài liệu, thay vì tạo nhiều định dạng lỗi rời rạc. [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457.html)

**Ví dụ giả lập cho xung đột:**

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
```

```json
{
  "type": "https://example.com/problems/event-key-conflict",
  "title": "Event key conflict",
  "status": 409,
  "detail": "Cặp mã vận đơn và mã sự kiện đã có nội dung khác.",
  "code": "EVENT_KEY_CONFLICT",
  "trackingNumber": "VD-DEMO-01",
  "eventId": "EV-DEMO-A"
}
```

Địa chỉ example.com là URI minh họa cho loại lỗi, không phải tài liệu lỗi của một dịch vụ thật. code và các trường định danh là phần mở rộng đề xuất; hợp đồng phải mô tả chúng. Nội dung trả phải phù hợp quyền xem, không tự đưa toàn bộ bản tin khác hoặc chi tiết nội bộ ra ngoài.

Phần status trong nội dung phải nhất quán với phản hồi HTTP khi được cung cấp. Bên gọi cần dùng loại/mã ổn định theo hợp đồng, không phụ thuộc nguyên văn detail.

### 7.4. Chi tiết lỗi theo trường

Ví dụ một danh sách lỗi có thể ghi đường dẫn eventId và nguyên nhân bắt buộc/không rỗng theo bản nháp. Đường dẫn phải có quy ước rõ để bên gọi biết trường nào cần sửa.

Nếu dùng tên “errors” hoặc “invalidParams”, đó là phần mở rộng cần đặc tả, không tự là danh sách chuẩn có sẵn cho mọi Problem Details. Cần thống nhất kiểu, nhiều lỗi, thứ tự và trường hợp không thể phân tích đầu vào.

## 8. Mất phản hồi, thử lại và tính đúng nghiệp vụ

### 8.1. Không nhận kết quả khác với nhận lỗi có nghĩa rõ

Cần phân biệt:

| Quan sát của bên gọi | Điều biết được | Chưa thể tự kết luận |
|---|---|---|
| Nhận phản hồi từ chối dữ liệu theo hợp đồng | Yêu cầu không đạt điều kiện đã nêu | Mọi loại từ chối đều thử lại được ngay |
| Nhận xác nhận tiếp nhận | Bước tiếp nhận đạt nghĩa đã cam kết | Toàn bộ nghiệp vụ đã hoàn tất |
| Hết thời gian chờ/mất kết nối | Chưa nhận được phản hồi đầy đủ | Bên nhận chưa thực hiện |
| Nhận lỗi từ thành phần trung gian | Có vấn đề ở một chặng quan sát | Thành phần phía sau chắc chắn chưa xử lý |
| Nhận kết quả nghiệp vụ sau đó | Kết quả trong phạm vi cơ chế đó | Mọi bản sao khác đã cập nhật |

Nếu không biết hành động đã xảy ra hay chưa, cần trạng thái **kết quả chưa xác định** ở phía điều phối hoặc theo dõi. Đây là nhận định về bằng chứng, không phải một mã HTTP luôn được phía nhận gửi về.

### 8.2. Đặc tả thử lại bằng điều kiện

Hợp đồng cần trả lời:

- Cùng ý định nghiệp vụ được nhận diện thế nào?
- Gửi lại cần giữ định danh nào?
- Có cơ chế kiểm tra kết quả trước không?
- Các loại lỗi nào cần sửa dữ liệu hoặc quyền trước?
- Khi nào không nên thử lại tự động?
- Giới hạn thử lại và bên chịu trách nhiệm được xác nhận ở đâu?
- Nếu cùng định danh nhưng nội dung đổi thì xử lý thế nào?
- Kết quả trước đó còn được nhận diện trong phạm vi nào?

Không tự đặt số lần, khoảng chờ hoặc thời hạn lưu nhận diện. Nếu các điều kiện đó chưa có, phải ghi là khoảng trống của hợp đồng.

Một cờ “retryable: true” đơn lẻ chưa nói đủ phải gửi lại bằng định danh nào và tác động có thể đã xảy ra. Hướng xử lý cần phù hợp loại thao tác và bằng chứng.

### 8.3. Truyền lại không phải sửa sự kiện

Trong ca giao hàng, cùng cặp mã và nội dung tương đương theo hợp đồng có thể là truyền lại. Nếu nội dung đổi, không được chỉ dùng cùng endpoint rồi mặc định ghi đè.

Một giao diện hiệu chỉnh, nếu cần, phải có căn cứ về nguồn, quyền, phiên bản và ảnh hưởng tới kết quả đã phát sinh. Đề bài chưa có cơ chế đó. Bản nháp chỉ xác định giữ xung đột để làm rõ, không tự chọn bản thắng.

### 8.4. Đến sai thứ tự và thất lạc không được “sửa” bằng một mã thành công

Tiếp nhận sự kiện muộn không tự cho biết nó có thay trạng thái hiện tại không. Cần quy tắc xác định trạng thái và nguồn đầu vào.

Không thấy sự kiện trong tập nhận cũng không tự là mã “chưa xảy ra”. Muốn kết luận thiếu so nguồn, phải biết tập nguồn bao phủ gì, mốc nào và có cùng phạm vi không.

Cặp mã vận đơn + mã sự kiện phục vụ nhận diện/đối soát; nó không tự chứng minh toàn bộ chuỗi đầy đủ hoặc dựng lại được sự kiện mất.

## 9. Phiên bản, quyền và bằng chứng trong hợp đồng

### 9.1. Thay đổi hợp đồng theo nghĩa sử dụng

Các thay đổi cần xem tác động gồm:

- Đổi kiểu, đơn vị hoặc định dạng.
- Thêm trường bắt buộc.
- Đổi nghĩa giá trị thiếu/null.
- Thêm giá trị vào danh mục mà bên nhận chưa biết.
- Đổi nghĩa mã phản hồi hoặc kết quả “thành công”.
- Đổi cách nhận diện truyền lặp.
- Đổi quy tắc nghiệp vụ dù schema giữ nguyên.

Một thay đổi có vẻ chỉ thêm trường vẫn có thể ảnh hưởng bên nhận nghiêm ngặt. Cần chọn cơ chế tương thích và chuyển tiếp, không tự gán nhãn “không phá vỡ” chỉ vì JSON vẫn đọc được.

### 9.2. Quyền của giao diện cần cùng nghĩa với quy trình

Đặc tả phải biết ai được gửi/đọc/hiệu chỉnh loại dữ kiện nào, trên đối tượng nào. Không dùng việc có thông tin xác thực để suy mọi hành động đều được phép.

BA phối hợp để ghi chính sách và kết quả, còn cơ chế thực thi cần được bên kỹ thuật thiết kế phù hợp. Không đưa token, mật khẩu thật hoặc chi tiết nội bộ vào ví dụ tài liệu.

Bài không tạo một chính sách quyền mới. Phần chưa được cung cấp cần được xác nhận theo bối cảnh.

### 9.3. Liên kết để kiểm chứng được

Mỗi giao diện nên nối tới:

- Nhu cầu và quy tắc nguồn.
- Dữ liệu và nguồn xác nhận.
- Bước quy trình hoặc mô hình quyết định dùng nó.
- Phiên bản schema và đặc tả phản hồi.
- Tình huống kiểm chứng.
- Bằng chứng triển khai trong phạm vi nếu có.
- Câu hỏi và sai lệch còn mở.

Ví dụ đúng cấu trúc chỉ là một ca. Cần kiểm tra thiếu trường, sai miền, truyền lặp, xung đột, mất phản hồi và kết quả phía sau khi chúng thuộc phạm vi.

## 10. Ca phê duyệt chi phí độc lập

### 10.1. Dữ kiện phải giữ trong đặc tả

Tình huống giả lập xác định:

1. **Tiền phải là số nguyên dương**, kiểm tra trước tiên.
2. Tiền hợp lệ nhưng thiếu chứng từ thì **trả bổ sung trước chọn cấp**.
3. Phiếu hợp lệ, đủ chứng từ:
   - **Dưới 20.000.000 đồng:** trưởng bộ phận duyệt.
   - **Từ 20.000.000 đồng**, gồm bằng ngưỡng: giám đốc duyệt.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Chưa có danh mục chứng từ, nguồn xác nhận đầy đủ, SLA, mục tiêu, quyền sửa quy tắc hoặc lịch hiệu lực. Không tự điền.

### 10.2. Dữ liệu và kết quả khác nhau

Nếu chọn tiền là số JSON trong một bản nháp, phần ràng buộc giá trị có thể được diễn giải bằng mảnh schema:

```yaml
type: integer
exclusiveMinimum: 0
description: Số tiền VND; giới hạn biểu diễn kỹ thuật cần được xác nhận.
```

Đây chỉ là một lựa chọn biểu diễn minh họa. Định dạng, khả năng biểu diễn số lớn và hợp đồng thật phải thống nhất giữa các bên; không tự đặt hạn mức nghiệp vụ theo khả năng mặc định của một công cụ.

“Tình trạng chứng từ” không mặc định là boolean do người gọi tự khai rồi luôn được tin. Cần nguồn xác nhận. Chưa biết phải được phân biệt với thiếu/đầy đủ nếu trường hợp đó thuộc phạm vi.

Với số tiền 20 triệu thiếu chứng từ, kết quả nghiệp vụ là trả bổ sung, **chưa chọn giám đốc**. Đây có thể là kết quả bình thường của một thao tác đánh giá, không bắt buộc là lỗi kỹ thuật. Nếu thiết kế một thao tác khác là “gửi tới cấp duyệt”, không đạt điều kiện có thể được biểu diễn khác. Phải xác định mục đích thao tác trước khi gán mã.

### 10.3. Không gộp chọn cấp với phê duyệt cuối

Các kết quả đề xuất trong đặc tả cần có nghĩa riêng:

- Chưa đạt kiểm tra tiền.
- Cần bổ sung chứng từ.
- Cấp phù hợp đã được tính.
- Phân công thực tế đã được tạo.
- Người nhận đã bắt đầu xử lý.
- Quyết định phê duyệt cuối đã được ghi.

Dữ kiện bài chỉ xác định một số quy tắc, chưa mô tả toàn bộ hành vi cuối. Không tự trả “APPROVED” chỉ vì phép tính ngưỡng cho giám đốc.

### 10.4. Nguồn dữ liệu cho phép đo

**Tỷ lệ sai cấp lần đầu:**

- Mẫu số: phiếu tiền nguyên dương, chứng từ đã xác nhận đầy đủ và cấp giao đầu thực tế đã xác minh.
- Tử số: các phiếu trong mẫu số có cấp giao đầu khác cấp đúng theo quy tắc.
- Giữ lỗi đầu dù chuyển đúng sau.
- Tiền không hợp lệ hoặc thiếu chứng từ đã chọn cấp báo riêng là vi phạm điều kiện định tuyến.
- Mẫu số 0 không phải 0% sai.

**Chờ hoàn tất = lúc người nhận lần đầu bắt đầu xử lý − lúc phân công lần đầu.**

Có đủ hai mốc xác minh thì tính chờ hoàn tất. Có mốc giao và xác nhận chưa bắt đầu tại mốc chốt thì báo tuổi chờ đang mở. Chưa xác minh tình trạng thì báo chưa xác định, không gán 0 và không tự coi đang mở.

Người nhận sai cấp bắt đầu vẫn là mốc người nhận đầu. Ví dụ giao đầu 09:00, sai cấp bắt đầu 09:04, giao lại 09:10, đúng cấp bắt đầu 09:18: chờ người nhận đầu là **4 phút**; từ giao đầu đến đúng cấp bắt đầu **18 phút**; từ giao lại đến đúng cấp bắt đầu **8 phút**. Dùng tên/định nghĩa riêng cho các phép đo.

Đặc tả cần biết sự kiện nào cung cấp các mốc này. Phản hồi API, bấm nút và mở màn hình không tự có cùng nghĩa. Không suy SLA hoặc phê duyệt xong khi bài chưa có căn cứ.

## 11. Ca hoàn tiền độc lập

Dữ kiện: đơn hàng **900.000 đồng**, hai khoản hoàn **300.000** và **200.000 đồng**, yêu cầu thứ hai gửi trùng.

Tổng hoàn duy nhất **500.000 đồng**, còn **400.000 đồng**. Lần truyền lại không tạo khoản thứ ba.

Hợp đồng cần làm rõ:

- Cách nhận diện một yêu cầu nghiệp vụ mới và lần truyền lại.
- Phản hồi của yêu cầu đã có mang nghĩa gì.
- Kết quả đã thực hiện được tra cứu/đối soát bằng nguồn nào.
- Khi mất phản hồi, bên gọi biết và chưa biết điều gì.
- Nếu cùng nhận diện mà số tiền đổi, cần cơ chế nào.

Dữ kiện chưa có khóa kỹ thuật hoàn tiền. Không tự lấy cặp mã vận đơn + mã sự kiện hoặc gộp mọi khoản cùng số tiền thành trùng. Hai ý định khác nhau có thể có dữ kiện giống nhau; cần căn cứ nhận diện.

Một thông báo lỗi mạng không cho phép tự tạo yêu cầu mới để “chắc chắn hoàn”. Đó có thể dẫn tới tác động lặp nếu yêu cầu trước đã thực hiện.

## 12. Hai bài lựa chọn dùng hợp đồng riêng

- Fit-Gap so sánh **hai phương án CRM**.
- Lựa chọn nhà cung cấp dùng **ba hồ sơ độc lập**, loại bên **chưa chứng minh đủ điều kiện trước khi chấm điểm**.

Nếu tích hợp truyền kết quả đánh giá, cần giữ mã bộ hồ sơ, tiêu chí/phiên bản, nguồn bằng chứng và tình trạng. Một điểm hợp lệ về kiểu số không chứng minh hồ sơ được phép chấm.

Chưa có bằng chứng không được tự biến thành “đạt” hoặc một điểm 0 mang nghĩa khác. Không dùng mã phản hồi “thành công” của việc truyền điểm để thay xác nhận điều kiện.

Bài không cung cấp chức năng CRM thật hay nội dung điều kiện cụ thể. Không trộn dữ liệu của hai bài hoặc áp các ngưỡng tiền ở ca khác vào tiêu chí đánh giá.

## 13. Kiểm chứng đặc tả trước khi dùng làm căn cứ triển khai

### 13.1. Đọc bằng vai trò của bên gọi

Bên gọi phải trả lời được:

- Tôi được gửi loại dữ kiện nào, khi nào và cho đối tượng nào?
- Mỗi trường bắt buộc hoặc có điều kiện nghĩa là gì?
- Tôi nhận kết quả gì nếu đạt, chưa đạt hoặc chưa xác minh được?
- Tôi có thể dựa vào phản hồi để tiếp tục bước nào?
- Nếu mất phản hồi, tôi phải giữ nhận diện nào và kiểm tra ở đâu?
- Nếu nhận một mã chưa biết hoặc phản hồi không đúng hợp đồng thì làm gì?
- Phần nào còn cần hỏi, chưa được phép tự đoán?

Nếu chỉ xem ví dụ thuận lợi, các câu hỏi sau thường chưa có câu trả lời.

### 13.2. Đọc bằng vai trò của bên nhận

Bên nhận phải hiểu:

- Nguồn và độ tin cậy của dữ kiện.
- Nghĩa từng kiểm tra và thứ tự nghiệp vụ.
- Tác động được phép tạo và điều kiện không được thực hiện.
- Cách nhận diện lặp, xung đột và trạng thái chưa biết.
- Nghĩa của mỗi phản hồi mà mình cam kết.
- Bằng chứng cần cung cấp cho đối soát.
- Phụ thuộc giữa tiếp nhận và xử lý phía sau.

Đặc tả không nên cam kết một mức kết quả mà bên nhận chưa có khả năng chứng minh.

### 13.3. Ma trận ca kiểm chứng

| Nhóm | Ca có ích | Câu hỏi cần trả lời |
|---|---|---|
| Dữ liệu đúng | Thông điệp theo bản nháp | Thành công xác nhận bước nào? |
| Cú pháp | Nội dung không đọc được | Có phân biệt lỗi đọc với lỗi nghiệp vụ không? |
| Trường | Thiếu, null, rỗng, sai kiểu | Có kết quả nhất quán với từ điển/schema không? |
| Miền và quan hệ | Giá trị biên, điều kiện chưa đạt | Có giữ quy tắc và thứ tự không? |
| Truyền lặp | Cùng khóa/nội dung | Có thêm tác động nghiệp vụ không? |
| Xung đột | Cùng khóa/khác nội dung | Có tự ghi đè hoặc bỏ mất khác biệt không? |
| Thứ tự | Sự kiện đến muộn | Có suy sai từ thứ tự nhận không? |
| Phản hồi mất | Bên gọi chưa biết kết quả | Có tạo ý định mới ngoài căn cứ không? |
| Quyền | Chủ thể không được phép trên đối tượng | Có bảo toàn quyền ở nơi xử lý không? |
| Xử lý sau | Đã tiếp nhận, bước sau chưa xong | Có báo sai thành hoàn tất nghiệp vụ không? |
| Phiên bản | Một bên dùng cấu trúc/nghĩa khác | Có biết phạm vi tương thích và lỗi không? |

Ma trận không phải kết quả kiểm thử đã chạy. Các ca triển khai phải có dữ kiện, môi trường, kết quả mong đợi và bằng chứng phù hợp.

### 13.4. Đóng câu hỏi và quản lý thay đổi

Một câu hỏi nên ghi nội dung chưa rõ, tác động, nguồn cần xác nhận và phần việc chưa thể dựa vào giả định. Khi có câu trả lời, cập nhật từ điển/schema, ví dụ, danh mục phản hồi và ca kiểm chứng liên quan.

“Đã trao đổi” chưa chứng minh tất cả tài sản đã khớp. Nếu đổi mã lỗi, nghĩa ACCEPTED hoặc cấu trúc trường, cần biết bên gọi nào phụ thuộc và phiên bản nào được triển khai.

Giữ bản lịch sử để giải thích giao dịch/kiểm thử cũ. Không tự lấy ngày sửa tài liệu làm ngày hiệu lực hoặc mặc định mọi thông điệp cũ phải theo hợp đồng mới.

## 14. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Chỉ có JSON mẫu | Không biết miền, điều kiện và lỗi | Có từ điển, quy tắc, phản hồi và ca |
| Schema đúng là coi nghiệp vụ đúng | Thiếu kiểm tra nguồn/quyền/trạng thái | Nối schema với điều kiện thực tế |
| Vắng/null/rỗng bị gộp | Cập nhật sai hoặc mất thông tin | Định nghĩa theo trường và thao tác |
| Định danh chuyển thành số | Mất nghĩa hoặc sai khóa | Giữ biểu diễn đã xác nhận |
| 202 bị hiểu đã hoàn tất | Bên gọi tiến bước khi kết quả chưa có | Ghi rõ phạm vi tiếp nhận |
| 200 bị hiểu mọi nghiệp vụ đều thành công | Bỏ kết quả ứng dụng cụ thể | Định nghĩa từng phản hồi |
| Phân tích detail để điều khiển luồng | Câu chữ đổi làm hỏng tích hợp | Dùng loại/mã ổn định được đặc tả |
| Một mã “ERROR” cho mọi tình huống | Không biết sửa, hỏi hay thử lại | Phân loại nguyên nhân và hành động |
| Mọi 5xx đều coi chưa thực hiện | Có thể tạo lặp khi gửi lại | Giữ kết quả chưa biết nếu chưa có bằng chứng |
| Trùng đồng nghĩa lỗi | Bên gửi lặp không nhận kết quả đúng ý nghĩa | Có hợp đồng xử lý lại cùng ý định |
| Cùng khóa khác dữ liệu luôn ghi đè | Mất xung đột hoặc làm sai trạng thái | Xác minh cơ chế hiệu chỉnh |
| “Nhận cuối” là “trạng thái cuối” | Sai khi đến muộn | Cần quy tắc nghiệp vụ có nguồn |
| Đơn vị tiền không rõ | Chọn nhánh sai dù kiểu số đúng | Ghi đơn vị và ánh xạ |
| Ví dụ tự điền chính sách | Yêu cầu không có căn cứ được triển khai | Gắn nhãn giả lập, giữ câu hỏi mở |
| Hợp đồng đổi nhưng ví dụ/ca cũ | Các bên làm theo căn cứ khác nhau | Theo dõi phiên bản và phụ thuộc |

## 15. Bài tập tự thực hành

Các tình huống dưới đây giả lập. Dùng dữ kiện trong đề, không tự tạo SLA, thứ tự trạng thái, cơ chế quyền hoặc thời hạn thử lại.

### Bài 1. Hoàn thiện nghĩa dữ liệu

Bản nháp giao hàng yêu cầu trackingNumber và eventId là chuỗi có mặt, không rỗng; eventData là đối tượng có mặt, cấu trúc nghiệp vụ còn cần xác nhận. Đối soát theo mã vận đơn + mã sự kiện.

Một người viết:

> eventId là số, dùng một mình để đối soát. Không gửi trường hoặc gửi null đều tự đổi thành chuỗi rỗng. eventData nhận gì cũng được vì schema đã có type object.

Yêu cầu:

1. Nêu các điểm lệch hoặc chưa có căn cứ.
2. Viết lại điều có thể xác định từ bản nháp.
3. Nêu ba nội dung còn phải làm rõ trước triển khai.
4. Giải thích vì sao schema khung không chứng minh eventData đủ nghĩa.

### Bài 2. Phản hồi và kết quả thực tế

Dùng hợp đồng giả lập của bài:

- Yêu cầu mới tiếp nhận để xử lý sau: 202, ACCEPTED_FOR_PROCESSING.
- Cùng cặp khóa/nội dung đã nhận: 200, ALREADY_ACCEPTED.
- Cùng cặp khóa/khác nội dung: 409, EVENT_KEY_CONFLICT, không tự ghi đè.

Yêu cầu:

- Nêu kết luận được phép từ từng phản hồi.
- Nêu vì sao cả 202 và 200 trên chưa chứng minh đã giao hàng.
- Nêu bước thông tin cần thêm nếu bên gọi muốn biết trạng thái xử lý sau.
- Nếu cùng khóa khác dữ kiện, có được tự đổi eventId để vượt lỗi không? Cần làm rõ điều gì?

### Bài 3. Không nhận được phản hồi

S gửi một yêu cầu tới I, hết thời gian chờ mà chưa nhận phản hồi. Không có bằng chứng bước xử lý đã dừng ở đâu.

Một người đề nghị tạo mã sự kiện mới rồi gửi lại cho chắc.

Hãy phân tích điều biết/chưa biết, rủi ro của đổi mã và các câu hỏi hợp đồng cần trả lời. Không tự kết luận I chưa nhận hoặc đã xử lý.

### Bài 4. Gán kết quả nghiệp vụ đúng mục đích

Quy tắc phê duyệt:

- Tiền nguyên dương kiểm tra trước.
- Tiền hợp lệ nhưng thiếu chứng từ thì trả bổ sung trước chọn cấp.
- Phiếu hợp lệ, đủ chứng từ dưới 20 triệu tới trưởng bộ phận; từ 20 triệu tới giám đốc.

Hãy nêu kết quả theo nguồn cho:

1. Giá trị số 0.
2. Giá trị số không nguyên 1,5.
3. 20.000.000 đồng, thiếu chứng từ.
4. 20.000.000 đồng, đủ chứng từ.
5. 19.999.999 đồng, đủ chứng từ.

Giải thích vì sao cần xác định thao tác là “đánh giá điều kiện” hay “gửi tới cấp duyệt” trước khi gán HTTP/mã ứng dụng. Không tự đặt thông báo hoặc quyền triển khai đã được chấp thuận.

### Bài 5. Mã lỗi có thể dùng được

Một lỗi trả về:

```json
{
  "message": "Không được, có lỗi",
  "retry": true
}
```

Chưa có mã, trường, phạm vi tác động hoặc điều kiện thử lại.

Hãy đề xuất các loại thông tin cần bổ sung. Phân biệt thông tin cho người đọc với mã để hệ thống chọn nhánh; không tự đặt cơ chế kỹ thuật cụ thể ngoài mục đích.

### Bài 6. Hoàn tiền độc lập

Đơn 900.000 đồng có hai khoản hoàn 300.000 và 200.000 đồng; yêu cầu thứ hai gửi trùng. Bên gọi thấy ba lần gửi và muốn hiển thị “đã hoàn 700.000”.

Hãy nêu kết quả đúng, điều hợp đồng phải phân biệt và lý do không thể chỉ dùng số tiền để nhận diện mọi yêu cầu trùng. Không dùng khóa giao hàng cho hoàn tiền.

### Bài 7. Nguồn cho phép đo độc lập

Dùng định nghĩa trong bài:

- Có 5 phiếu tiền nguyên dương, chứng từ đủ đã xác nhận, cấp giao đầu thực tế đã xác minh.
- Hai phiếu sai đầu; một trong hai sau đó đã chuyển đúng.
- Một phiếu khác thiếu chứng từ nhưng đã chọn cấp.
- Trong nhóm 5 phiếu, ba phiếu có chờ hoàn tất 3, 6 và 9 phút; một phiếu xác nhận chưa bắt đầu, tuổi chờ 20 phút tại mốc chốt; một phiếu chưa xác minh tình trạng.

Tính kết quả, nêu nhóm báo riêng và các sự kiện cần đặc tả. Nêu giới hạn khi chưa có SLA, mục tiêu hoặc kết quả duyệt cuối.

## 16. Gợi ý tự đối chiếu

### Bài 1

Dùng eventId riêng làm mất thành phần mã vận đơn của khóa. Đổi định danh thành số chưa có căn cứ và có thể mất biểu diễn. Tự gộp vắng/null/rỗng trái điều kiện của bản nháp và làm mất thông tin.

Có thể giữ trackingNumber + eventId là hai chuỗi có mặt, không rỗng theo bản nháp, eventData là đối tượng phải tiếp tục đặc tả. Không kết luận mọi nội dung bên trong đều hợp lệ vì type object.

Cần làm rõ cấu trúc và danh mục eventData, nguồn/thẩm quyền dữ kiện, phép so nội dung, định dạng mã, trường bổ sung, phiên bản và cơ chế theo dõi xử lý. Có thể chọn ba mục có tác động rõ để trả lời đề.

### Bài 2

| Phản hồi | Kết luận trong bản nháp |
|---|---|
| 202/ACCEPTED_FOR_PROCESSING | Bước tiếp nhận đạt nghĩa đã cam kết; xử lý sau chưa được chứng minh hoàn tất |
| 200/ALREADY_ACCEPTED | Cùng sự kiện/nội dung đã được tiếp nhận; không tạo lần tiếp nhận nghiệp vụ mới theo hợp đồng |
| 409/EVENT_KEY_CONFLICT | Có cùng khóa với nội dung khác; bản nháp không ghi đè và cần xác minh |

Không phản hồi nào trên tự nói việc giao hàng đã hoàn tất. Cần cơ chế kết quả/đối soát đã được xác nhận và quy tắc trạng thái.

Tự đổi eventId có thể biến cùng ý định thành sự kiện khác theo nhận diện. Chưa có quyền hay cơ chế hiệu chỉnh để làm vậy. Cần xác minh dữ kiện là sửa hợp lệ hay lỗi và cách biểu diễn hiệu chỉnh trong hợp đồng.

### Bài 3

Chỉ biết S chưa nhận phản hồi đầy đủ. Chưa biết I chưa nhận, đang xử lý hay đã thực hiện nhưng mất phản hồi.

Đổi mã có thể làm mất nhận diện lần truyền lại và tạo thêm tác động. Cần hợp đồng về giữ khóa, kiểm tra kết quả, nhận diện lặp, trường hợp được thử lại, phạm vi lưu nhận diện và trách nhiệm xử lý kết quả chưa chắc chắn. Bài không đặt thời hạn hoặc số lần thử.

### Bài 4

- 0: không đạt số nguyên dương, chưa đi vào chọn cấp.
- Giá trị không nguyên 1,5: không đạt điều kiện tiền.
- 20 triệu thiếu chứng từ: trả bổ sung trước chọn cấp.
- 20 triệu đủ chứng từ: giám đốc.
- 19.999.999 đồng đủ chứng từ: trưởng bộ phận.

Một thao tác đánh giá có thể trả “cần bổ sung” như kết quả bình thường của đánh giá; thao tác yêu cầu chuyển cấp có thể chưa được thực hiện vì điều kiện thiếu. Mã giao thức và ứng dụng cần nhất quán với mục đích, không được gán chỉ từ một từ “lỗi”.

Chưa có danh mục chứng từ, quyền, thông báo hoặc SLA để tự thêm. Chọn cấp không tự là phân công hay phê duyệt cuối.

### Bài 5

Cần mã/loại ổn định, điều kiện phát sinh, trường/đối tượng liên quan khi phù hợp, nghĩa tác động, hướng xử lý và điều kiện thử lại. Nếu HTTP, cần ánh xạ trạng thái/content type và cấu trúc có thể kiểm chứng.

message phục vụ người đọc; hệ thống không nên phải dựa vào nguyên văn câu để phân nhánh. retry true không đủ: còn phải biết thử lại cùng ý định thế nào và kết quả trước có thể đã xảy ra không.

Không cần trả stack trace hoặc dữ kiện ngoài quyền xem. Chỉ cung cấp thông tin hữu ích và có căn cứ cho bước tiếp theo.

### Bài 6

Tổng duy nhất **500.000 đồng**, còn **400.000 đồng**. Ba lần gửi gồm lần lặp yêu cầu thứ hai, không phải ba khoản nghiệp vụ.

Hợp đồng phải phân biệt ý định mới, truyền lại, kết quả đã thực hiện và kết quả chưa biết. Cùng số tiền không tự chứng minh trùng trong mọi trường hợp vì hai ý định khác nhau có thể cùng giá trị. Cơ chế khóa hoàn tiền chưa được cung cấp.

### Bài 7

- Sai cấp lần đầu: **2/5 × 100% = 40%**.
- Sửa đúng sau đó không xóa lỗi đầu.
- Phiếu thiếu chứng từ đã chọn cấp báo riêng là vi phạm điều kiện định tuyến.
- Trung bình chờ hoàn tất: **(3 + 6 + 9)/3 = 6 phút**.
- Báo riêng một phiếu đang mở tuổi chờ 20 phút và một phiếu chưa xác định.
- Không gán 0 hoặc tự coi chưa xác minh là đang mở.

Cần đặc tả nguồn điều kiện, cấp đúng, cấp giao đầu thực tế, mốc giao đầu và bắt đầu của người nhận đầu; mốc chốt/xác nhận chưa bắt đầu phải có nghĩa. Không lấy một ACK hoặc thời điểm bấm nút thay các sự kiện đó khi chưa có căn cứ.

Trung bình chỉ mô tả ba khoảng hoàn tất. Không có SLA, mục tiêu hoặc kết quả duyệt cuối để kết luận đạt SLA, mọi phiếu đã xong hay giá trị đã cải thiện.

## 17. Bảng kiểm đặc tả dữ liệu, phản hồi và mã lỗi

- Mục đích, bên gửi/nhận và điểm kết thúc được xác định.
- Dữ liệu có nghĩa, nguồn, kiểu, đơn vị và miền áp dụng.
- Vắng, null, rỗng và chưa biết được phân biệt khi liên quan.
- Khóa nghiệp vụ khác nhận diện lần truyền.
- Điều kiện/thứ tự nghiệp vụ không bị thay bởi schema.
- Phản hồi thành công nêu đúng bước đã được xác nhận.
- Có cách xác nhận xử lý sau nếu phạm vi cần và khả năng đã được chứng minh.
- Mã lỗi ổn định, điều kiện và hành động tiếp theo có nghĩa.
- Không dùng câu chữ chi tiết làm khóa điều khiển luồng.
- Mất phản hồi không bị coi chắc chắn chưa thực hiện.
- Truyền lặp và cùng khóa khác nội dung có hợp đồng riêng.
- Tương thích/phiên bản được xét theo nghĩa, không chỉ hình dạng JSON.
- Quyền, nguồn và dữ liệu được phép trả đã được làm rõ.
- Ví dụ, schema, danh mục phản hồi và ca kiểm chứng cùng căn cứ.
- Phần mô phỏng và câu hỏi mở không bị che thành đã hoàn tất.

Đặc tả giao diện tốt giúp hai bên hiểu cùng một lời hứa: gửi dữ kiện nào, nhận lại điều gì và có thể dựa vào kết quả để làm gì tiếp theo. Phần chưa xác minh cần được nhìn thấy rõ để tích hợp không phải vận hành bằng suy đoán.

## Tài liệu tham khảo

- [OpenAPI Specification 3.1.1](https://spec.openapis.org/oas/v3.1.1.html): tham chiếu cách mô tả API HTTP, dữ liệu và phản hồi.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): tham chiếu nghĩa mã phản hồi HTTP.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457.html): tham chiếu cấu trúc mô tả lỗi HTTP có thể được máy đọc.

Các mã ứng dụng, endpoint, schema khung và kết quả phản hồi trong bài là phương án giảng dạy giả lập. Chúng chưa bao phủ một dịch vụ triển khai hoàn chỉnh; cần được hoàn thiện bằng nguồn, quyền, cấu trúc dữ kiện và khả năng thực tế của các bên.
