# Khả năng tương thích khi producer và consumer khác phiên bản

Trong một hệ thống phân tán, producer và consumer thường được phát hành độc lập. Producer có thể là API server, dịch vụ phát sự kiện hoặc thành phần ghi dữ liệu; consumer có thể là ứng dụng web, ứng dụng di động, dịch vụ nhận sự kiện hoặc job xử lý nền. Khi hai phía không được nâng cấp cùng lúc, chúng có thể trao đổi dữ liệu dù đang chạy các phiên bản khác nhau.

Đây là tình huống bình thường trong triển khai thực tế: server được cập nhật trước client, mobile app cũ vẫn còn trên thiết bị người dùng, hàng đợi còn giữ sự kiện được tạo từ phiên bản trước, hoặc nhiều dịch vụ được rollout theo từng nhóm. Một thay đổi hợp lệ với phiên bản mới vẫn có thể làm hỏng consumer cũ nếu schema, kiểu dữ liệu, ý nghĩa trường hoặc hành vi giao thức thay đổi không tương thích.

**Khả năng tương thích phiên bản (version compatibility)** là khả năng các phiên bản producer và consumer khác nhau tiếp tục trao đổi và xử lý dữ liệu theo hợp đồng đã cam kết. Kiểm thử cần xác định rõ tổ hợp phiên bản nào phải hoạt động, dữ liệu nào được trao đổi, cách xử lý trường mới hoặc thiếu, và thứ tự triển khai nào an toàn.

Bài học này tập trung vào việc thiết kế kiểm thử khi producer và consumer khác phiên bản. Trọng tâm là lập ma trận tương thích, nhận diện thay đổi phá vỡ hợp đồng, kiểm tra schema và ngữ nghĩa, kiểm soát triển khai từng bước, và xác minh rằng các phiên bản đang được hỗ trợ vẫn giao tiếp đúng trong thời gian chuyển đổi.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích vì sao producer và consumer có thể chạy khác phiên bản.
- Phân biệt tương thích ngược và tương thích xuôi theo góc nhìn rõ ràng.
- Xây dựng ma trận kiểm thử giữa các phiên bản producer và consumer.
- Nhận diện thay đổi tương thích và thay đổi phá vỡ hợp đồng.
- Kiểm tra schema, trường tùy chọn, giá trị mặc định, enum và kiểu dữ liệu.
- Thiết kế contract test cho nhiều phiên bản được hỗ trợ.
- Kiểm tra dữ liệu cũ được consumer mới đọc và dữ liệu mới được consumer cũ xử lý.
- Lập kế hoạch triển khai mở rộng rồi thu hẹp (expand-contract).
- Kiểm thử API, sự kiện, message và dữ liệu được lưu qua nhiều phiên bản.
- Quản lý deprecation, thời gian hỗ trợ và bằng chứng tương thích.

## 1. Producer và consumer có thể khác phiên bản như thế nào?

Producer tạo hoặc cung cấp dữ liệu. Consumer nhận, đọc hoặc sử dụng dữ liệu đó. Một hợp đồng có thể là HTTP API, message/event schema, file trao đổi, bảng dữ liệu hoặc giao thức nội bộ.

Ví dụ:

- API server phiên bản 3 phục vụ ứng dụng di động phiên bản 1.
- Dịch vụ Đơn hàng phát OrderCreated phiên bản 2 trong khi dịch vụ Báo cáo vẫn xử lý payload phiên bản 1.
- Worker mới đọc message cũ còn tồn tại trong queue.
- Consumer mới được triển khai trước producer mới.
- Một ứng dụng khách bên thứ ba cập nhật chậm hơn dịch vụ cung cấp API.

### 1.1. Vì sao không thể giả định hai phía nâng cấp cùng lúc?

Một số nguyên nhân thường gặp:

- Rolling deployment cập nhật từng instance thay vì thay toàn bộ cùng lúc.
- Canary hoặc blue-green deployment giữ đồng thời nhiều phiên bản.
- Mobile app không thể buộc mọi người dùng cập nhật ngay.
- Dịch vụ bên ngoài do nhóm hoặc tổ chức khác quản lý.
- Queue, log hoặc kho sự kiện lưu dữ liệu lâu hơn một lần phát hành.
- Batch job chạy theo lịch và có thể chưa được khởi động lại.
- Rollback có thể đưa producer hoặc consumer về phiên bản cũ.

Do đó, một bản phát hành có thể gặp nhiều tổ hợp phiên bản trong cùng thời gian. Kiểm thử chỉ chạy producer mới với consumer mới sẽ bỏ qua rủi ro version skew.

### 1.2. Hợp đồng là ranh giới tương thích

Hợp đồng xác định điều producer cung cấp và điều consumer được phép dựa vào:

- Tên, kiểu, định dạng và ý nghĩa của trường.
- Trường bắt buộc, tùy chọn, nullable và giá trị mặc định.
- Các giá trị enum hoặc mã trạng thái được hỗ trợ.
- Quy tắc xác thực, giới hạn và đơn vị.
- Cách biểu diễn ngày giờ, số tiền và định danh.
- Cấu trúc lỗi và mã lỗi.
- Thứ tự, tính lặp, idempotency và tác dụng phụ.
- Quy tắc phân trang, lọc, sắp xếp và phiên bản schema.

Hai phiên bản có thể cùng dùng JSON và vẫn không tương thích nếu thay đổi ý nghĩa của một trường hoặc giả định mà consumer dựa vào.

## 2. Tương thích ngược và tương thích xuôi

Các thuật ngữ backward compatibility và forward compatibility đôi khi được dùng theo góc nhìn của producer, consumer hoặc giao thức. Để tránh hiểu nhầm, luôn ghi rõ phiên bản nào đang phát dữ liệu và phiên bản nào đang đọc dữ liệu.

Trong bài này, dùng quy ước sau:

- **Producer mới → consumer cũ:** producer mới vẫn tạo dữ liệu mà consumer cũ có thể xử lý. Đây thường là yêu cầu tương thích ngược của producer.
- **Producer cũ → consumer mới:** consumer mới vẫn xử lý được dữ liệu do producer cũ tạo. Đây thường là yêu cầu tương thích xuôi của consumer.

### 2.1. Ma trận phiên bản cơ bản

Giả sử producer có P1 và P2; consumer có C1 và C2:

| Producer | Consumer | Tình huống | Câu hỏi cần xác minh |
|---|---|---|---|
| P1 | C1 | Phiên bản cũ cùng thế hệ | Hành vi nền có đúng không? |
| P2 | C1 | Producer mới, consumer cũ | C1 có đọc được dữ liệu do P2 tạo không? |
| P1 | C2 | Producer cũ, consumer mới | C2 có xử lý được dữ liệu thiếu trường mới không? |
| P2 | C2 | Phiên bản mới cùng thế hệ | Hợp đồng mới có hoạt động đúng không? |

Hai tổ hợp chéo P2-C1 và P1-C2 thường là nơi bộc lộ lỗi version skew. Không nên chỉ kiểm tra P1-C1 và P2-C2.

### 2.2. Tương thích không chỉ là parse thành công

Consumer có thể parse được payload nhưng vẫn xử lý sai nghiệp vụ. Ví dụ:

- Trường amount vẫn là number nhưng đổi đơn vị từ đồng sang nghìn đồng.
- Trường status vẫn là string nhưng giá trị CANCELLED được hiểu thành COMPLETED.
- Trường createdAt vẫn là chuỗi nhưng chuyển từ UTC sang giờ địa phương mà không có offset.
- Producer mới gửi giá trị enum mà consumer cũ ánh xạ mặc định thành trạng thái thành công.

Vì vậy cần kiểm tra cả cú pháp, schema và ý nghĩa nghiệp vụ.

### 2.3. Tương thích nguồn, nhị phân và dữ liệu

Trong một số hệ sinh thái, còn có các khái niệm:

- **Source compatibility:** mã consumer có thể biên dịch khi dùng phiên bản thư viện mới.
- **Binary compatibility:** chương trình đã biên dịch vẫn có thể liên kết và chạy với thư viện mới theo nền tảng hỗ trợ.
- **Wire/data compatibility:** dữ liệu trên mạng hoặc trong message vẫn được phiên bản kia giải mã và hiểu đúng.
- **Behavioral compatibility:** kết quả và tác dụng phụ vẫn tuân theo hành vi mà consumer dựa vào.

Một thay đổi có thể tương thích về schema nhưng phá vỡ hành vi. Ví dụ, API vẫn trả HTTP 200 và đúng kiểu JSON nhưng thay đổi cách sắp xếp kết quả hoặc quy tắc phân trang.

## 3. Nhận diện thay đổi tương thích và thay đổi phá vỡ

Không có quy tắc “thêm trường luôn an toàn” hoặc “đổi tên trường chỉ là refactor”. Tác động phụ thuộc schema, parser, chính sách unknown fields và cách consumer sử dụng dữ liệu.

### 3.1. Thay đổi thường có khả năng tương thích

Các thay đổi sau thường có thể tương thích nếu hợp đồng và implementation tuân theo điều kiện phù hợp:

- Thêm trường tùy chọn vào response hoặc event, trong khi consumer cũ bỏ qua trường chưa biết.
- Thêm endpoint mới mà không thay đổi endpoint cũ.
- Thêm giá trị metadata không bắt buộc.
- Bổ sung khả năng mà consumer cũ không cần sử dụng.
- Mở rộng giới hạn theo cách không làm thay đổi hành vi đã cam kết.

Tuy nhiên, parser strict có thể từ chối trường mới; schema có thể cấm additional properties; hoặc consumer có thể dùng exhaustive switch trên enum. Cần kiểm tra hành vi thực tế.

### 3.2. Thay đổi thường phá vỡ hợp đồng

| Thay đổi | Rủi ro với consumer |
|---|---|
| Xóa trường đang được dùng | Consumer không tìm thấy dữ liệu |
| Đổi tên trường | Parser hoặc binding không ánh xạ được |
| Đổi kiểu dữ liệu | Deserialization thất bại hoặc ép kiểu sai |
| Chuyển trường tùy chọn thành bắt buộc | Producer cũ không gửi trường mới |
| Đổi đơn vị hoặc ý nghĩa trường | Consumer tính toán sai dù parse thành công |
| Xóa giá trị enum | Nhánh xử lý cũ có thể không còn đúng |
| Thêm enum nhưng consumer không xử lý giá trị lạ | Consumer có thể crash hoặc dùng fallback nguy hiểm |
| Đổi cấu trúc lồng nhau | Đường dẫn dữ liệu cũ không còn tồn tại |
| Đổi định dạng thời gian | Sai thời điểm, múi giờ hoặc độ chính xác |
| Đổi mã lỗi hoặc semantics retry | Consumer xử lý lỗi sai hoặc tạo tác dụng phụ trùng |
| Đổi thứ tự hoặc ngữ nghĩa phân trang | Consumer bỏ sót hoặc xử lý trùng dữ liệu |

### 3.3. Trường tùy chọn và giá trị mặc định

Khi thêm trường mới, cần xác định:

- Consumer cũ có bỏ qua trường không biết không?
- Consumer mới có xử lý được payload cũ thiếu trường không?
- Nếu trường thiếu, giá trị mặc định là gì?
- Giá trị null có khác với không có trường không?
- Producer có thể gửi trường với giá trị rỗng không?
- Schema có cho phép unknown fields không?

Không được tự chọn mặc định theo trực giác. Ví dụ, thiếu isPaid không nhất thiết tương đương false; nó có thể biểu thị dữ liệu chưa được xác định.

### 3.4. Enum và trạng thái mới

Thêm một giá trị enum có thể làm consumer cũ lỗi nếu parser hoặc switch không có nhánh mặc định. Nguy hiểm hơn, consumer có thể ánh xạ giá trị chưa biết thành một trạng thái có quyền cao hoặc trạng thái hoàn tất.

Thiết kế tương thích nên xác định:

- Consumer cũ xử lý giá trị không biết thế nào.
- Có giữ nguyên raw value để log hoặc chuyển tiếp không.
- Fallback có an toàn và không tạo tác dụng phụ không.
- Giá trị mới có cần versioned endpoint hoặc event type riêng không.

Chỉ phương án được hợp đồng quy định mới được xem là đúng.

## 4. Ví dụ schema: sự kiện OrderCreated

Giả sử producer phát sự kiện JSON cho dịch vụ Kho vận và Báo cáo.

### 4.1. Payload phiên bản 1

~~~json
{
  "eventType": "OrderCreated",
  "eventVersion": 1,
  "orderId": "ORD-1001",
  "amount": 250000,
  "currency": "VND"
}
~~~

Consumer C1 biết các trường eventType, eventVersion, orderId, amount và currency.

### 4.2. Payload phiên bản 2 có trường bổ sung

~~~json
{
  "eventType": "OrderCreated",
  "eventVersion": 2,
  "orderId": "ORD-1001",
  "amount": 250000,
  "currency": "VND",
  "customerReference": "CUS-42",
  "promoCode": "WELCOME"
}
~~~

Việc thêm customerReference và promoCode có thể tương thích với C1 nếu:

- Hai trường mới không bắt buộc với consumer cũ.
- C1 bỏ qua trường không biết.
- Schema consumer cũ không từ chối unknown properties.
- Các trường cũ giữ nguyên kiểu và ý nghĩa.

Consumer C2 cũng phải đọc được payload phiên bản 1. Nếu C2 yêu cầu customerReference luôn có mặt, P1-C2 sẽ thất bại.

### 4.3. Ma trận test cho hai phiên bản

| Test | Producer | Consumer | Dữ liệu | Kỳ vọng |
|---|---|---|---|---|
| API-COMP-01 | P1 | C1 | Payload v1 | Hành vi nền đúng |
| API-COMP-02 | P2 | C1 | Payload v2 có trường mới | C1 bỏ qua trường mới và xử lý đúng trường cũ |
| API-COMP-03 | P1 | C2 | Payload v1 thiếu trường mới | C2 dùng quy tắc thiếu trường đã xác định |
| API-COMP-04 | P2 | C2 | Payload v2 | C2 xử lý cả trường cũ và mới |
| API-COMP-05 | P2 | C1 | Payload v2 có enum mới | C1 xử lý unknown enum an toàn theo hợp đồng |
| API-COMP-06 | P1 | C2 | Payload v1 thiếu metadata | Không giả định metadata luôn tồn tại |

### 4.4. Kiểm tra ngữ nghĩa

Không chỉ parse JSON. Cần xác minh:

- amount vẫn biểu diễn cùng đơn vị tiền tệ.
- currency vẫn dùng mã được quy định.
- orderId vẫn duy nhất và giữ nguyên semantics.
- Event được xử lý đúng một lần theo cơ chế idempotency.
- Trường mới không làm thay đổi tổng tiền hoặc trạng thái đơn hàng ngoài hợp đồng.

## 5. Kiểm thử API khi server và client khác phiên bản

Trong HTTP API, producer thường là server và consumer là client. Một server mới có thể phải hỗ trợ nhiều client cũ cùng lúc.

### 5.1. Request compatibility

Kiểm tra client cũ gửi request lên server mới:

- Trường cũ vẫn được chấp nhận.
- Trường tùy chọn mới không trở thành bắt buộc ngoài kế hoạch.
- Giá trị mặc định của request không đổi ngoài hợp đồng.
- Header xác thực và content negotiation vẫn hoạt động.
- Mã lỗi và cấu trúc lỗi vẫn được client hiểu.

Kiểm tra client mới gửi request tới server cũ nếu tình huống triển khai yêu cầu hỗ trợ:

- Client mới có thể gửi trường mới mà server cũ bỏ qua hay không?
- Server cũ có từ chối unknown fields không?
- Client có cơ chế fallback hoặc capability negotiation không?
- Client có gọi endpoint chưa tồn tại trên server cũ không?

Không phải hệ thống nào cũng cần hỗ trợ client mới với server cũ. Phạm vi phải được xác định trong chính sách rollout và hỗ trợ phiên bản.

### 5.2. Response compatibility

Kiểm tra server mới trả response cho client cũ:

- Trường cũ vẫn có kiểu và ý nghĩa ổn định.
- Trường mới không làm parser strict thất bại.
- Enum mới được xử lý an toàn.
- Thứ tự, phân trang và filter giữ đúng hợp đồng.
- Mã trạng thái HTTP và error payload không đổi ngoài kế hoạch.

Kiểm tra server cũ trả response cho client mới:

- Client mới xử lý được trường bị thiếu.
- Có giá trị mặc định hoặc trạng thái “chưa biết” phù hợp.
- Không suy ra thành công từ dữ liệu thiếu.
- Không truy cập trường mới khi chưa kiểm tra khả năng tồn tại.

### 5.3. Ví dụ thay đổi response

P1:

~~~json
{
  "id": "course-10",
  "title": "Testing Basics",
  "registrationOpen": true
}
~~~

P2:

~~~json
{
  "id": "course-10",
  "title": "Testing Basics",
  "registrationOpen": true,
  "remainingSeats": 12
}
~~~

Nếu C1 bỏ qua trường không biết, P2-C1 có thể tương thích. C2 cần xử lý payload P1 không có remainingSeats; nếu trường này quyết định có cho ghi danh hay không, consumer không thể tự giả định 0 hoặc một số lớn. Hợp đồng phải định nghĩa fallback, truy vấn bổ sung hoặc khả năng không hỗ trợ phiên bản cũ.

## 6. Kiểm thử thay đổi schema và serialization

Schema evolution là quá trình thay đổi cấu trúc dữ liệu theo thời gian mà vẫn duy trì các cam kết tương thích.

### 6.1. Các trường hợp cần kiểm tra

- Trường được thêm, xóa hoặc đổi tên.
- Trường đổi kiểu hoặc độ chính xác.
- Trường chuyển từ required sang optional hoặc ngược lại.
- Trường null, rỗng và không có mặt.
- Unknown fields.
- Unknown enum values.
- Trường lồng nhau hoặc mảng rỗng.
- Số nguyên lớn, số thập phân và overflow.
- Ngày giờ, timezone và định dạng timestamp.
- Version marker hoặc schema ID.

### 6.2. JSON

Với JSON, hành vi phụ thuộc parser và schema validation:

- Một số consumer bỏ qua trường không biết.
- Một số consumer dùng schema strict và từ chối trường bổ sung.
- Trường bị thiếu có thể nhận undefined, null hoặc default tùy ngôn ngữ.
- Kiểu số có thể mất độ chính xác khi chuyển sang kiểu số thực giới hạn.

Test cần dùng đúng parser và validator mà ứng dụng thực tế sử dụng. Kiểm tra JSON bằng cách parse trong một thư viện khác chưa đủ chứng minh consumer thật tương thích.

### 6.3. Protocol Buffers

Với Protocol Buffers, cần quản lý field number và quy tắc tương thích của schema:

- Không tái sử dụng field number đã xóa.
- Đánh dấu field number hoặc tên đã bỏ là reserved theo quy tắc áp dụng.
- Thêm field mới theo cách phù hợp với reader cũ.
- Xem xét enum mới và cách consumer cũ xử lý giá trị không biết.
- Không đổi kiểu field tùy tiện dù một số wire type có thể tương thích ở mức mã hóa.

Khả năng wire-compatible không đồng nghĩa semantics-compatible. Thay đổi ý nghĩa của field number đang tồn tại vẫn có thể làm dữ liệu bị hiểu sai.

### 6.4. Avro và schema registry

Với Avro hoặc schema registry, cần xác định chính sách tương thích được cấu hình:

- BACKWARD: schema reader mới có thể đọc dữ liệu được ghi bởi schema cũ theo định nghĩa của registry.
- FORWARD: reader cũ có thể đọc dữ liệu được ghi bởi schema mới.
- FULL: hỗ trợ cả hai hướng.
- TRANSITIVE: kiểm tra tương thích với nhiều phiên bản trước đó theo cấu hình.

Tên chính sách và chi tiết kiểm tra phụ thuộc nền tảng. Không chỉ dựa vào kết quả đăng ký schema; cần chạy test với dữ liệu serialized thực và consumer thật hoặc adapter tương ứng.

## 7. Thay đổi enum, trạng thái và semantics

Thêm một trường có thể không gây lỗi parse, nhưng thêm giá trị enum có thể khiến consumer cũ không biết phải làm gì.

Ví dụ trạng thái đơn hàng:

~~~text
PENDING
PAID
SHIPPED
DELIVERED
~~~

Phiên bản mới thêm:

~~~text
REFUNDED
~~~

Consumer cũ có thể:

- Ném exception vì switch không có nhánh.
- Bỏ qua message.
- Gán giá trị mặc định không an toàn.
- Xem trạng thái lạ như DELIVERED.
- Giữ raw value và chuyển sang trạng thái cần xử lý thủ công.

Chỉ phương án được hợp đồng quy định mới được xem là đúng.

### 7.1. Test unknown enum

Tạo payload có giá trị enum mà consumer hiện tại chưa biết:

- Kiểm tra parse có thất bại không.
- Nếu parse thành công, kiểm tra nhánh fallback.
- Xác minh không tạo tác dụng phụ sai.
- Xác minh log hoặc metric ghi nhận giá trị lạ nếu yêu cầu.
- Xác minh message có được retry, đưa vào dead-letter queue hoặc xử lý thủ công theo chính sách.

### 7.2. Thay đổi ý nghĩa mà không đổi tên trường

Đây là loại thay đổi nguy hiểm vì schema diff có thể không phát hiện.

Ví dụ:

- amount đổi từ đơn vị đồng sang đơn vị nghìn đồng.
- createdAt đổi từ thời điểm tạo đơn sang thời điểm nhận vào hệ thống.
- isActive đổi từ “tài khoản được phép đăng nhập” sang “tài khoản chưa bị xóa”.
- status=COMPLETED đổi nghĩa từ “đã xử lý” sang “đã xác nhận thanh toán”.

Contract test cần kiểm tra giá trị và ngữ nghĩa bằng ví dụ chuẩn, bất biến hoặc dữ liệu được xác nhận. Chỉ so sánh kiểu JSON không thể phát hiện semantic break.

## 8. Chiến lược triển khai expand-contract

Khi producer và consumer không thể nâng cấp cùng lúc, thay đổi schema thường cần triển khai theo nhiều bước. Mẫu **expand-contract** giúp giữ tương thích trong thời gian chuyển đổi.

### 8.1. Giai đoạn Expand

Mở rộng hệ thống để hỗ trợ cả hợp đồng cũ và mới:

1. Consumer được cập nhật để chấp nhận dữ liệu cũ và mới.
2. Consumer xử lý trường mới theo quy tắc fallback an toàn khi trường vắng mặt.
3. Producer vẫn phát dữ liệu theo hợp đồng cũ hoặc chỉ thêm trường tùy chọn.
4. Test xác minh consumer mới đọc được payload cũ.

### 8.2. Giai đoạn Migrate

Chuyển dần producer và consumer:

1. Triển khai consumer mới trước nếu nó có thể đọc cả dữ liệu cũ.
2. Xác minh các instance consumer mới đã sẵn sàng.
3. Triển khai producer mới theo canary hoặc rolling deployment.
4. Theo dõi lỗi parse, unknown fields, retry, DLQ và metric theo phiên bản.
5. Xác minh dữ liệu mới được xử lý đúng.

Thứ tự triển khai có thể khác tùy hướng tương thích. Nếu producer mới không thể được consumer cũ đọc, cần cập nhật consumer trước hoặc dùng versioned endpoint/topic.

### 8.3. Giai đoạn Contract

Chỉ loại bỏ hợp đồng cũ sau khi:

- Không còn consumer được hỗ trợ phụ thuộc trường hoặc endpoint cũ.
- Queue và event retention không còn dữ liệu cũ cần đọc, hoặc consumer vẫn có đường xử lý.
- Batch job, client di động và tích hợp bên thứ ba đã được tính đến.
- Metric cho thấy phiên bản cũ không còn được sử dụng theo thời hạn quy định.
- Có kế hoạch rollback và phục hồi.

Sau đó mới xóa trường cũ, ngừng endpoint hoặc loại bỏ adapter tương thích.

### 8.4. Sơ đồ rollout

~~~mermaid
flowchart TD
    A[Hợp đồng cũ P1/C1] --> B[Expand: consumer chấp nhận dữ liệu cũ và mới]
    B --> C[Kiểm thử C2 với payload P1]
    C --> D[Migrate: triển khai producer P2 từng bước]
    D --> E[Kiểm thử P2 với consumer cũ và mới]
    E --> F[Theo dõi metric và consumer còn dùng phiên bản cũ]
    F --> G{Đã hết phụ thuộc phiên bản cũ?}
    G -- Chưa --> F
    G -- Rồi --> H[Contract: loại bỏ trường hoặc endpoint cũ]
~~~

Không nên rút ngắn giai đoạn contract chỉ vì rollout producer đã hoàn tất. Consumer cũ có thể vẫn còn tồn tại ngoài các instance server đang được quản lý.

## 9. Kiểm thử rolling deployment và mixed-version

Trong rolling deployment, nhiều phiên bản có thể cùng hoạt động. Test cần mô phỏng trạng thái hỗn hợp thay vì chỉ kiểm tra trước và sau triển khai.

### 9.1. Các tổ hợp cần xem xét

- Producer P1 và P2 cùng phát dữ liệu vào một topic.
- Consumer C1 và C2 cùng đọc queue.
- Consumer mới đọc message cũ còn tồn tại.
- Consumer cũ đọc message mới trong giai đoạn chuyển đổi.
- Retry đưa message quay lại consumer phiên bản khác.
- Rollback producer sau khi đã phát dữ liệu mới.
- Worker mới tiếp tục xử lý job được tạo bởi worker cũ.

### 9.2. Test rollback

Rollback không chỉ là đưa binary về phiên bản cũ. Dữ liệu hoặc event được tạo bởi phiên bản mới có thể vẫn còn.

Test cần xác minh:

- Phiên bản producer cũ có tiếp tục hoạt động với dữ liệu đã tạo bởi producer mới không?
- Consumer cũ có đọc được message mới còn trong queue không?
- Nếu không, có thể giữ message, chuyển đổi hoặc route sang consumer phù hợp không?
- Database schema có còn tương thích với binary cũ không?
- Rollback có làm mất dữ liệu hoặc tạo tác dụng phụ trùng không?

Nếu không thể rollback an toàn sau khi phát schema mới, cần ghi rõ điểm không thể quay lại và điều kiện phê duyệt triển khai.

### 9.3. Kiểm tra dữ liệu lịch sử

Consumer mới thường phải đọc dữ liệu được ghi từ nhiều phiên bản trước. Hãy dùng fixture đại diện:

- Payload từ phiên bản đang dùng.
- Payload từ phiên bản được hỗ trợ gần nhất.
- Payload cũ nhất còn trong thời hạn lưu giữ.
- Payload có trường thiếu hoặc giá trị mặc định theo schema cũ.
- Payload được phát trước một lần migration.

Không chỉ tạo payload mới bằng code serializer hiện tại rồi dùng nó làm dữ liệu lịch sử. Fixture cũ cần được lưu độc lập để không tự động thay đổi theo implementation mới.

## 10. Ma trận kiểm thử tương thích theo phiên bản

Ma trận giúp xác định tổ hợp nào bắt buộc phải hỗ trợ. Không phải mọi tổ hợp lịch sử đều cần chạy; phạm vi phải dựa trên chính sách hỗ trợ và thời gian tồn tại của dữ liệu.

### 10.1. Ma trận producer-consumer

| Producer | Consumer | Bắt buộc hỗ trợ? | Mục tiêu |
|---|---|---|---|
| P1 | C1 | Có | Baseline |
| P2 | C1 | Có trong giai đoạn rollout nếu client cũ còn được hỗ trợ | Producer mới không phá consumer cũ |
| P1 | C2 | Có nếu consumer mới phải đọc dữ liệu lịch sử | Consumer mới xử lý dữ liệu cũ |
| P2 | C2 | Có | Phiên bản mới cùng thế hệ |
| P0 | C2 | Theo retention và chính sách | Dữ liệu cũ nhất còn được hỗ trợ |
| P2 | C0 | Chỉ khi có cam kết hỗ trợ | Consumer cũ hơn hoặc client bên ngoài |

Ghi rõ thời điểm bắt đầu và kết thúc hỗ trợ cho từng tổ hợp. Nếu P2-C1 chỉ được hỗ trợ trong thời gian rollout, test và kế hoạch phát hành phải phản ánh đúng khoảng thời gian đó.

### 10.2. Ma trận theo chiều dữ liệu

| Chiều kiểm tra | Trường hợp | Kỳ vọng |
|---|---|---|
| Trường cũ | Có mặt và đúng kiểu | Được đọc đúng |
| Trường mới | Có mặt trong payload mới | Consumer cũ bỏ qua hoặc xử lý theo hợp đồng |
| Trường mới | Vắng mặt trong payload cũ | Consumer mới dùng fallback đã xác định |
| Trường nullable | Null tường minh | Khác với thiếu trường nếu hợp đồng quy định |
| Enum | Giá trị cũ | Xử lý đúng |
| Enum | Giá trị mới hoặc không biết | Fallback an toàn hoặc từ chối theo hợp đồng |
| Kiểu dữ liệu | Số lớn, số thập phân, chuỗi rỗng | Không mất độ chính xác hoặc diễn giải sai |
| Thời gian | UTC, offset, DST, thiếu offset | Xử lý đúng quy tắc thời gian |
| Lỗi | Mã lỗi cũ và mới | Consumer xử lý đúng |
| Tác dụng phụ | Retry hoặc xử lý lặp | Không tạo tác dụng phụ trùng ngoài chính sách |

### 10.3. Chọn ma trận theo rủi ro

Nếu có nhiều phiên bản producer và consumer, số tổ hợp có thể tăng nhanh. Có thể ưu tiên:

- Phiên bản hiện tại và phiên bản cũ nhất còn được hỗ trợ.
- Phiên bản mới nhất với tất cả consumer đang hoạt động.
- Tổ hợp chéo tại thời điểm rollout.
- Phiên bản có thay đổi schema hoặc semantics.
- Consumer có lượng sử dụng lớn hoặc hậu quả lỗi cao.
- Dữ liệu lịch sử còn nằm trong queue hoặc kho lưu trữ.

Không bỏ qua một tổ hợp chỉ vì ít được dùng nếu nó có thể làm mất dữ liệu, thu tiền sai hoặc cấp quyền trái phép.

## 11. Contract testing giữa producer và consumer

Contract testing xác minh hai phía tuân thủ cùng một hợp đồng. Khi có nhiều phiên bản, cần kiểm tra contract theo phiên bản thay vì chỉ giữ một file schema mới nhất.

### 11.1. Consumer-driven contract

Consumer mô tả những tương tác mà nó cần:

- Request hoặc message đầu vào.
- Trường bắt buộc và tùy chọn.
- Response hoặc event mà consumer sử dụng.
- Mã lỗi hoặc trạng thái mà consumer xử lý.

Producer xác minh implementation của mình đáp ứng các contract đang được hỗ trợ.

Ưu điểm:

- Phát hiện thay đổi làm hỏng consumer trước khi triển khai.
- Ghi lại nhu cầu thực tế của consumer.
- Có thể kiểm tra nhiều consumer độc lập.

Giới hạn:

- Contract chỉ bao phủ những tương tác được khai báo.
- Consumer có thể hiểu sai semantics và ghi sai kỳ vọng.
- Cần quản lý contract theo phiên bản và thời hạn hỗ trợ.

### 11.2. Provider-driven schema

Producer có thể công bố schema hoặc OpenAPI specification làm hợp đồng. Công cụ kiểm tra thay đổi giữa schema cũ và mới để cảnh báo:

- Xóa hoặc đổi tên trường.
- Đổi kiểu.
- Thêm trường bắt buộc.
- Đổi enum.
- Thay response hoặc mã lỗi.

Schema diff hữu ích nhưng không đủ phát hiện thay đổi semantics. Ví dụ, trường amount vẫn là integer nhưng đổi đơn vị. Cần test nghiệp vụ và ví dụ chuẩn.

### 11.3. Kiểm tra consumer thật với fixture cũ

Contract test nên chạy consumer mới với payload đã lưu từ các phiên bản producer cũ. Cách này phát hiện parser hoặc mapping thay đổi ngoài ý muốn.

Đồng thời, chạy producer mới và xác minh payload phát ra vẫn đáp ứng contract của consumer cũ còn được hỗ trợ. Nếu có nhiều consumer, lưu rõ từng contract và kết quả xác minh.

## 12. Kiểm thử database và dữ liệu qua phiên bản

Producer-consumer có thể trao đổi qua database chung hoặc schema lưu trữ thay vì API. Khi đó, thay đổi database cũng là thay đổi hợp đồng.

### 12.1. Expand-contract cho schema database

Một migration an toàn thường chia thành:

1. Thêm cột hoặc cấu trúc mới theo cách binary cũ vẫn hoạt động.
2. Triển khai code mới có thể đọc cả cấu trúc cũ và mới.
3. Bắt đầu ghi dữ liệu mới; nếu cần, dual-write trong giai đoạn chuyển đổi.
4. Backfill dữ liệu cũ và xác minh kết quả.
5. Chuyển consumer sang đọc cấu trúc mới.
6. Ngừng ghi hoặc đọc trường cũ sau khi đã xác minh.
7. Xóa cấu trúc cũ trong một lần phát hành riêng.

### 12.2. Test migration

- Binary cũ chạy được sau bước expand.
- Binary mới đọc được hàng cũ thiếu cột mới.
- Giá trị mặc định không làm thay đổi nghĩa dữ liệu.
- Backfill không bỏ sót hoặc nhân đôi bản ghi.
- Dual-write không tạo sai khác giữa hai cột.
- Rollback có thể thực hiện theo chính sách.
- Consumer cũ không đọc nhầm giá trị mới.

Nếu thay đổi dữ liệu lớn, cần kiểm tra hiệu năng, khóa bảng, thời gian migration và khả năng tiếp tục xử lý khi migration bị gián đoạn.

## 13. Versioning và deprecation

Versioning là cách công bố và quản lý các hợp đồng khác nhau. Có thể dùng:

- Version trong URL, ví dụ /api/v1 và /api/v2.
- Header hoặc media type.
- Version trong envelope của event.
- Schema ID hoặc subject version trong registry.
- Negotiation dựa trên capability hoặc feature flag.

Không có một cách phù hợp cho mọi hệ thống. Cần xác định version áp dụng cho endpoint, message, resource hay toàn bộ API.

### 13.1. Khi nào cần phiên bản mới?

Có thể cần phiên bản mới khi thay đổi không thể giữ tương thích với consumer được hỗ trợ, ví dụ:

- Xóa hoặc đổi tên trường đang được sử dụng.
- Đổi kiểu hoặc ý nghĩa dữ liệu.
- Thay đổi semantics của thao tác.
- Thay đổi authentication hoặc authorization theo cách phá vỡ client.
- Thay đổi quy tắc lỗi hoặc phân trang mà consumer dựa vào.

Nếu có thể bổ sung theo cách tương thích, nên cân nhắc mở rộng hợp đồng thay vì tạo version mới không cần thiết. Tuy nhiên, quyết định phải dựa trên client thực tế và chính sách hỗ trợ.

### 13.2. Quy trình deprecation

Một trường hoặc endpoint cũ nên có:

- Thông báo deprecation rõ ràng.
- Thời điểm bắt đầu ngừng khuyến nghị.
- Thời hạn hỗ trợ và ngày loại bỏ.
- Cách phát hiện consumer còn sử dụng.
- Hướng dẫn chuyển sang hợp đồng mới.
- Kênh xử lý cho consumer không thể nâng cấp đúng hạn.

### 13.3. Kiểm thử deprecation

- Consumer cũ vẫn hoạt động trong thời gian cam kết.
- Consumer mới sử dụng trường hoặc endpoint mới.
- Metric nhận diện request hoặc message theo phiên bản.
- Cảnh báo được phát khi consumer cũ vẫn còn sử dụng gần thời điểm loại bỏ.
- Sau khi loại bỏ, phản hồi lỗi có hướng dẫn và mã ổn định theo chính sách.

Không xóa trường chỉ vì đã phát thông báo deprecation. Cần bằng chứng rằng consumer được hỗ trợ đã chuyển đổi hoặc có quyết định chấp nhận rủi ro.

## 14. Thiết kế test case cho version compatibility

Một test case tương thích phiên bản nên ghi rõ:

| Trường | Nội dung |
|---|---|
| Test ID | Mã định danh |
| Producer version | Phiên bản tạo dữ liệu |
| Consumer version | Phiên bản đọc dữ liệu |
| Contract/schema | Phiên bản hợp đồng |
| Fixture | Payload hoặc dữ liệu đầu vào |
| Tiền điều kiện | Trạng thái, cấu hình và feature flag |
| Hành động | Gửi request, phát event hoặc đọc dữ liệu |
| Kết quả mong đợi | Parse, mapping và hành vi nghiệp vụ |
| Tác dụng phụ | Ghi dữ liệu, phát event, retry hoặc quyền truy cập |
| Bằng chứng | Log, response, schema validation và dữ liệu cuối |

### 14.1. Ví dụ test case P2-C1

**Mục tiêu:** xác minh producer mới P2 không phá consumer cũ C1.

**Tiền điều kiện**

- C1 là phiên bản còn được hỗ trợ.
- P2 phát payload v2 có thêm trường tùy chọn.
- C1 bỏ qua trường không biết theo hợp đồng.

**Thực hiện**

1. Tạo payload v2 bằng serializer của P2.
2. Gửi payload tới consumer C1.
3. Quan sát kết quả parse và xử lý.
4. Kiểm tra trạng thái nghiệp vụ và tác dụng phụ.

**Kết quả mong đợi**

- C1 không thất bại chỉ vì có trường mới.
- Các trường cũ được ánh xạ đúng.
- Hành vi nghiệp vụ giữ nguyên.
- Không tạo bản ghi trùng hoặc tác dụng phụ ngoài hợp đồng.

### 14.2. Ví dụ test case P1-C2

**Mục tiêu:** xác minh consumer mới C2 xử lý dữ liệu cũ P1.

**Tiền điều kiện**

- P1 không phát trường customerReference.
- C2 hỗ trợ payload cũ.
- Hợp đồng quy định cách biểu diễn khi thiếu trường.

**Thực hiện**

1. Dùng fixture v1 được lưu từ phiên bản P1.
2. Đưa fixture vào C2.
3. Kiểm tra mapping, xử lý và trạng thái cuối.

**Kết quả mong đợi**

- C2 không crash khi trường mới vắng mặt.
- Dùng đúng giá trị mặc định hoặc trạng thái chưa xác định theo hợp đồng.
- Không suy diễn dữ liệu thiếu thành một giá trị nghiệp vụ sai.

## 15. Kiểm thử tương thích trong CI/CD

Có thể tích hợp các bước kiểm tra vào pipeline:

1. Lấy schema hoặc contract hiện tại và phiên bản đã phát hành.
2. Chạy schema diff và phân loại thay đổi.
3. Chạy consumer contract tests.
4. Chạy provider verification cho các contract được hỗ trợ.
5. Chạy test consumer mới với fixture của producer cũ.
6. Chạy test producer mới với consumer cũ được hỗ trợ.
7. Chạy integration test cho các ranh giới có rủi ro cao.
8. Kiểm tra migration và rollback nếu có thay đổi dữ liệu.
9. Lưu kết quả theo phiên bản và commit.

### 15.1. Cổng chất lượng

Một pipeline có thể chặn phát hành khi:

- Thay đổi phá vỡ contract mà không có version mới hoặc kế hoạch chuyển đổi.
- Consumer đang được hỗ trợ không đọc được payload mới.
- Consumer mới không đọc được dữ liệu lịch sử bắt buộc.
- Schema không hợp lệ hoặc provider verification thất bại.
- Migration không tương thích với binary đang chạy.
- Test tác dụng phụ hoặc idempotency thất bại.

Không nên chỉ dựa vào schema diff để tự động quyết định mọi thay đổi. Một số thay đổi cần đánh giá semantics và chính sách nghiệp vụ.

### 15.2. Dùng fixture theo phiên bản

Fixture cần có:

- Tên phiên bản producer.
- Schema hoặc event version.
- Nguồn tạo và thời điểm lưu.
- Ý nghĩa dữ liệu.
- Consumer versions đã xác minh.
- Hash hoặc kiểm tra tính toàn vẹn nếu cần.

Không tự động ghi đè fixture cũ bằng serializer mới. Nếu fixture cũ được tạo lại từ code hiện tại, test có thể mất khả năng phát hiện lỗi tương thích với dữ liệu lịch sử.

## 16. Những rủi ro đặc biệt cần kiểm tra

### 16.1. Mobile client cũ

Ứng dụng di động có thể tồn tại lâu trên thiết bị người dùng. Cần xác định:

- Các phiên bản app tối thiểu được hỗ trợ.
- Server có duy trì API cũ trong thời hạn nào.
- Có feature negotiation hoặc forced upgrade không.
- App cũ xử lý trường và enum mới thế nào.
- Cách đo lượng client còn dùng phiên bản cũ.

### 16.2. Queue và event replay

Message có thể tồn tại trong queue hoặc event store sau khi producer đã được nâng cấp. Consumer mới phải xử lý payload lịch sử; consumer cũ có thể vẫn nhận event mới trong giai đoạn rollout.

Test cần xem:

- Retention period.
- Replay từ offset cũ.
- Dead-letter queue.
- Retry và thứ tự sự kiện.
- Schema version trong envelope.
- Consumer group chạy nhiều phiên bản.

### 16.3. Cache và dữ liệu được serialize

Cache có thể giữ object hoặc payload được ghi bởi phiên bản cũ. Khi nâng cấp:

- Consumer mới đọc được cache entry cũ không?
- Consumer cũ có đọc được entry mới không?
- Cache key có thay đổi không?
- TTL và invalidation có tạo trạng thái hỗn hợp không?
- Có cần version prefix trong key hoặc format không?

### 16.4. Security và authorization

Một thay đổi schema có thể ảnh hưởng đến quyền:

- Trường role mới hoặc enum permission mới.
- Default permission khi trường vắng mặt.
- Token claim thay đổi tên hoặc kiểu.
- Scope mới chưa được client cũ hiểu.

Test phải bảo đảm giá trị không biết hoặc trường thiếu không vô tình cấp quyền. Fallback an toàn thường là từ chối hoặc trạng thái chưa xác định theo chính sách, không tự động nâng quyền.

## 17. Các sai lầm thường gặp

| Sai lầm | Hậu quả | Cách cải thiện |
|---|---|---|
| Chỉ test producer mới với consumer mới | Bỏ sót version skew | Chạy ma trận P2-C1 và P1-C2 khi cần |
| Cho rằng thêm trường luôn tương thích | Consumer strict có thể từ chối | Kiểm tra unknown fields và schema |
| Cho rằng consumer mới luôn đọc dữ liệu cũ | Trường mới bắt buộc có thể làm crash | Test fixture của producer cũ |
| Chỉ kiểm tra parse thành công | Semantics có thể đã đổi | Kiểm tra đơn vị, trạng thái và tác dụng phụ |
| Đổi ý nghĩa trường mà không đổi tên | Consumer tính toán sai nhưng schema vẫn hợp lệ | Dùng contract và ví dụ nghiệp vụ |
| Không xử lý enum mới | Consumer cũ crash hoặc fallback nguy hiểm | Test unknown enum |
| Xóa trường ngay sau khi producer mới phát hành | Consumer cũ và dữ liệu lịch sử bị hỏng | Expand-contract và theo dõi usage |
| Không kiểm tra rollback | Binary cũ có thể không đọc dữ liệu mới | Test rollback với dữ liệu đã phát sinh |
| Tạo lại fixture cũ bằng serializer mới | Mất bằng chứng dữ liệu lịch sử | Lưu fixture bất biến theo phiên bản |
| Chỉ dựa vào semantic version | Version label không chứng minh contract | Kiểm tra schema, semantics và consumer thực |
| Bỏ qua mobile và consumer bên thứ ba | Client cũ vẫn tồn tại ngoài rollout | Xác định chính sách hỗ trợ và đo usage |

## 18. Checklist kiểm thử khả năng tương thích phiên bản

- [ ] Đã xác định producer, consumer và hợp đồng trao đổi.
- [ ] Đã liệt kê các phiên bản producer và consumer còn được hỗ trợ.
- [ ] Đã xác định tổ hợp P mới/C cũ và P cũ/C mới cần kiểm tra.
- [ ] Đã phân biệt tương thích parse, schema và semantics.
- [ ] Trường mới, trường thiếu, null và default được kiểm tra.
- [ ] Unknown fields và unknown enum được kiểm tra.
- [ ] Kiểu dữ liệu, đơn vị, độ chính xác và timestamp được kiểm tra.
- [ ] Mã lỗi, retry, idempotency và tác dụng phụ được kiểm tra.
- [ ] Consumer mới đọc được fixture lịch sử cần hỗ trợ.
- [ ] Producer mới vẫn phục vụ consumer cũ trong thời gian cam kết.
- [ ] Rolling deployment và mixed-version được kiểm tra.
- [ ] Rollback được kiểm tra với dữ liệu đã tạo bởi phiên bản mới.
- [ ] Migration database theo expand-contract được kiểm tra nếu có.
- [ ] Contract test chạy cho các phiên bản được hỗ trợ.
- [ ] Schema diff được bổ sung bằng kiểm tra semantics.
- [ ] Deprecation có thời hạn, metric và kế hoạch loại bỏ.
- [ ] Fixture cũ được lưu độc lập và có nguồn phiên bản.
- [ ] Rủi ro còn lại và tổ hợp không hỗ trợ được ghi rõ.

## Kết luận

Producer và consumer khác phiên bản là trạng thái phổ biến trong hệ thống phân tán. Khả năng tương thích cần được kiểm tra theo tổ hợp phiên bản và theo cả schema lẫn ý nghĩa nghiệp vụ. Hãy lập ma trận P/C, kiểm tra dữ liệu mới với consumer cũ và dữ liệu cũ với consumer mới, chú ý trường thiếu, unknown fields, enum, kiểu, đơn vị và tác dụng phụ. Khi triển khai thay đổi phá vỡ, dùng expand-contract, theo dõi consumer còn hoạt động và chỉ loại hợp đồng cũ sau khi có bằng chứng. Contract test, fixture theo phiên bản, integration test và kiểm tra rollback giúp phát hiện lỗi trước khi version skew ảnh hưởng người dùng hoặc làm sai dữ liệu.
