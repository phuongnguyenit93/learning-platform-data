# Trường bắt buộc, trường tùy chọn, null và giá trị mặc định

Hợp đồng API không chỉ quy định tên và kiểu dữ liệu của một trường. Nó còn phải làm rõ trường đó có bắt buộc xuất hiện hay không, có được phép nhận giá trị null hay không, điều gì xảy ra khi client bỏ qua trường và hệ thống có áp dụng giá trị mặc định nào không. Bốn khái niệm này liên quan với nhau nhưng không đồng nghĩa.

Một lỗi phổ biến là coi trường tùy chọn như thể nó luôn có thể nhận null, hoặc coi giá trị mặc định trong tài liệu schema là hành vi chắc chắn được máy chủ thực thi. Hai cách hiểu này có thể khiến client gửi request khác nhau, server xử lý không nhất quán và test case bỏ sót lỗi hợp đồng.

Bài học này hướng dẫn cách phân tích và kiểm thử trường bắt buộc, trường tùy chọn, null và giá trị mặc định trong API. Trọng tâm là phân biệt trạng thái có mặt và giá trị, xác định kỳ vọng cho từng tổ hợp, kiểm tra hành vi ở request và response, xử lý cập nhật dữ liệu, xác minh lỗi và duy trì khả năng truy vết tới hợp đồng.

## 1. Bốn khái niệm cần phân biệt

Một thuộc tính trong API cần được xem xét ít nhất theo bốn câu hỏi độc lập:

1. **Bắt buộc (required):** Thuộc tính có phải xuất hiện trong payload hay không?
2. **Tùy chọn (optional):** Client có thể bỏ qua thuộc tính hay không?
3. **Cho phép null (nullable):** Nếu thuộc tính xuất hiện, giá trị null có hợp lệ hay không?
4. **Giá trị mặc định (default):** Khi thuộc tính bị bỏ qua hoặc không được cung cấp, hệ thống có áp dụng giá trị thay thế nào không?

Hai câu hỏi đầu chủ yếu nói về sự hiện diện của thuộc tính. Câu hỏi thứ ba nói về giá trị được gửi. Câu hỏi thứ tư nói về hành vi khi thiếu giá trị theo hợp đồng.

Ví dụ, một request tạo hồ sơ có thể định nghĩa:

- **fullName:** bắt buộc, không được null.
- **nickname:** tùy chọn, không được null nếu có mặt.
- **middleName:** tùy chọn và cho phép null.
- **status:** tùy chọn; nếu bỏ qua, server gán pending.

Các quy tắc này dẫn đến kết quả khác nhau khi client gửi thiếu trường, gửi null hoặc gửi một giá trị cụ thể.

### 1.1. Bắt buộc không có nghĩa là không được null trong mọi schema

Một trường bắt buộc thường có nghĩa là thuộc tính phải xuất hiện trong object. Điều đó chưa tự động xác định giá trị của thuộc tính có thể là null hay không.

Ví dụ, nếu hợp đồng cho phép middleName bắt buộc nhưng nullable, request phải chứa thuộc tính middleName, song giá trị có thể là null. Đây là trường hợp ít gặp trong một số thiết kế sản phẩm nhưng hợp lệ về mặt mô hình dữ liệu.

Ngược lại, một trường tùy chọn có thể không nullable: client được phép bỏ qua trường, nhưng nếu gửi trường thì phải gửi giá trị thuộc kiểu hợp lệ.

### 1.2. Tùy chọn không đồng nghĩa với có giá trị mặc định

Một trường có thể tùy chọn mà không có default. Khi client bỏ qua, server có thể:

- Giữ trường không tồn tại.
- Lưu null theo quy tắc nội bộ.
- Dùng một giá trị do nghiệp vụ xác định.
- Từ chối vì điều kiện khác dù schema cho phép bỏ qua.
- Kế thừa giá trị từ cấu hình hoặc đối tượng liên quan.

Không được suy ra hành vi chỉ từ từ “optional”. Phải đọc hợp đồng để biết điều gì xảy ra khi trường vắng mặt.

### 1.3. Null không giống trường bị bỏ qua

Trong JSON, hai payload sau khác nhau:

~~~json
{
  "nickname": null
}
~~~

~~~json
{}
~~~

Payload thứ nhất có thuộc tính nickname với giá trị null. Payload thứ hai không có thuộc tính đó.

Sự khác biệt có thể ảnh hưởng đến:

- Validation.
- Áp dụng giá trị mặc định.
- Cập nhật dữ liệu hiện có.
- Quy tắc xóa trường.
- Mapping giữa JSON và kiểu dữ liệu trong ứng dụng.
- Tương thích giữa client và server.

Test cần tạo riêng hai trường hợp này khi hợp đồng phân biệt chúng.

## 2. Mô hình trạng thái của một thuộc tính

Để thiết kế test có hệ thống, hãy xem một thuộc tính theo trạng thái hiện diện và giá trị.

| Trạng thái | Ý nghĩa | Câu hỏi cần xác minh |
|---|---|---|
| Absent | Thuộc tính không xuất hiện | Có được phép bỏ qua không? |
| Present with null | Thuộc tính có mặt và giá trị là null | Null có được cho phép không? |
| Present with valid value | Có mặt với giá trị hợp lệ | Giá trị có được chấp nhận và xử lý đúng không? |
| Present with invalid value | Có mặt nhưng sai kiểu hoặc sai miền | Server từ chối thế nào? |
| Present with empty value | Có mặt với chuỗi rỗng, mảng rỗng hoặc object rỗng | Rỗng có hợp lệ và khác null không? |

Empty không phải một trạng thái chung cho mọi kiểu dữ liệu. Chuỗi rỗng, mảng rỗng, object rỗng, số 0 và Boolean false có ý nghĩa riêng. Không nên gộp chúng với null hoặc absent.

### 2.1. Ma trận kiểm tra cơ bản

Giả sử trường displayName là bắt buộc và không nullable, kiểu string, không cho phép chuỗi rỗng.

| Đầu vào | Phân loại | Kỳ vọng |
|---|---|---|
| Không có displayName | Absent | Từ chối vì thiếu trường bắt buộc |
| displayName: null | Null | Từ chối vì không nullable |
| displayName: "Lan" | Giá trị hợp lệ | Chấp nhận |
| displayName: "" | Chuỗi rỗng | Từ chối theo quy tắc không rỗng |
| displayName: "   " | Chỉ có khoảng trắng | Theo quy tắc trim/blank của hợp đồng |
| displayName: 123 | Sai kiểu | Từ chối validation |

Ma trận này làm rõ rằng một trường bắt buộc cần nhiều test hơn một trường hợp “có dữ liệu”. Trường hợp có mặt nhưng sai kiểu, null hoặc rỗng có thể kích hoạt các quy tắc khác nhau.

### 2.2. Ma trận cho trường tùy chọn

Giả sử nickname là optional, không nullable và nếu có thì phải là string:

| Đầu vào | Kỳ vọng |
|---|---|
| Không có nickname | Chấp nhận; giữ trạng thái vắng mặt theo hợp đồng |
| nickname: "Mây" | Chấp nhận |
| nickname: null | Từ chối |
| nickname: "" | Chấp nhận hoặc từ chối theo quy tắc chuỗi rỗng |
| nickname: 25 | Từ chối sai kiểu |

Đây là lý do không nên dùng một test duy nhất để đại diện cho mọi trường optional. Ít nhất cần xác minh hành vi khi absent và khi present với giá trị hợp lệ; null và giá trị biên được bổ sung theo hợp đồng.

## 3. Trường bắt buộc trong request

Trường bắt buộc thường đại diện cho dữ liệu mà server cần để thực hiện nghiệp vụ. Nếu thiếu trường, server phải từ chối request theo hợp đồng và trả lỗi đủ rõ để client sửa.

Ví dụ API tạo đăng ký khóa học yêu cầu:

~~~json
{
  "studentId": "STU-1001",
  "courseId": "COURSE-200",
  "startDate": "2027-01-15"
}
~~~

Giả sử cả ba trường đều bắt buộc và không nullable.

Các test cần xem xét:

- Thiếu từng trường riêng lẻ.
- Thiếu nhiều trường cùng lúc.
- Trường xuất hiện nhưng null.
- Sai kiểu dữ liệu.
- Chuỗi rỗng hoặc chỉ có khoảng trắng nếu không hợp lệ.
- Giá trị có kiểu đúng nhưng không tồn tại hoặc không thuộc miền nghiệp vụ.
- Giá trị biên về độ dài, định dạng hoặc phạm vi.

### 3.1. Thiếu một trường tại một thời điểm

Để xác định lỗi nào do trường nào, nên bắt đầu bằng cách giữ các trường còn lại hợp lệ và bỏ một trường mục tiêu.

| Test ID | Dữ liệu thay đổi | Kết quả mong đợi |
|---|---|---|
| TC-REQ-01 | Bỏ studentId | Từ chối vì thiếu studentId |
| TC-REQ-02 | Bỏ courseId | Từ chối vì thiếu courseId |
| TC-REQ-03 | Bỏ startDate | Từ chối vì thiếu startDate |

Nếu API trả nhiều lỗi validation cùng lúc, test có thể xác minh tập lỗi gồm tất cả trường thiếu. Cần căn cứ vào hợp đồng về thứ tự, cấu trúc và số lượng lỗi; không khẳng định chỉ một lỗi nếu server được phép trả nhiều lỗi.

### 3.2. Thiếu nhiều trường cùng lúc

Một test thiếu nhiều trường hữu ích để kiểm tra tổng hợp lỗi và khả năng xử lý payload không đầy đủ. Tuy nhiên, nó không thay thế các test thiếu từng trường khi cần truy vết chính xác.

Hãy xác minh:

- Có liệt kê đủ các trường bắt buộc bị thiếu không?
- Tên trường trong lỗi có nhất quán với schema không?
- Lỗi có thể được client phân tích máy móc không?
- Server có tránh tạo đăng ký một phần không?
- Có tác động phụ nào xảy ra trước khi validation hoàn tất không?

### 3.3. Required lồng trong object

Một object có thể là tùy chọn, trong khi các trường bên trong object là bắt buộc khi object xuất hiện.

Ví dụ:

~~~json
{
  "contact": {
    "email": "learner@example.test",
    "phone": "0900000000"
  }
}
~~~

Hợp đồng có thể quy định:

- contact là optional.
- Nếu contact có mặt, email là required.
- phone là optional.
- Cả email và phone không được null khi xuất hiện.

Khi đó cần test riêng:

- Bỏ toàn bộ contact.
- contact là object rỗng.
- contact chỉ có email.
- contact thiếu email nhưng có phone.
- contact là null.
- contact sai kiểu, ví dụ chuỗi.
- email là null.
- phone là null.

Không được suy luận rằng các trường con trở thành bắt buộc khi object cha vắng mặt. Phải xác định quy tắc conditional required từ hợp đồng.

## 4. Trường tùy chọn trong request

Trường tùy chọn cho phép client không gửi thuộc tính trong một request hợp lệ. Điều này hữu ích khi:

- Dữ liệu chỉ cần trong một số luồng.
- Server có thể suy ra thông tin.
- Một thuộc tính chỉ có ý nghĩa với một loại đối tượng.
- API cần tương thích với client cũ.
- Thuộc tính được cập nhật độc lập.

Ví dụ, khi tạo thông báo:

~~~json
{
  "recipientId": "USR-1001",
  "message": "Lịch học đã được cập nhật",
  "channel": "email"
}
~~~

channel có thể optional nếu server có kênh mặc định. scheduledAt có thể optional nếu thông báo được gửi ngay khi không có lịch hẹn.

### 4.1. Xác minh khi bỏ qua trường optional

Không chỉ kiểm tra response có thành công. Hãy xác định:

- Trường có bị bỏ qua hoàn toàn không?
- Server có gán default không?
- Giá trị được lưu có khác với giá trị response không?
- Có dùng cấu hình người dùng hoặc cấu hình tổ chức để suy ra không?
- Hành vi có khác giữa POST và PATCH không?
- Bỏ trường có làm thay đổi hành vi của trường khác không?

Nếu hợp đồng quy định absent có nghĩa là “không yêu cầu xử lý thuộc tính”, test phải xác minh server không tự ý thay đổi thuộc tính hiện có.

### 4.2. Trường optional phụ thuộc điều kiện

Một trường có thể chỉ bắt buộc khi một trường khác có giá trị nhất định.

Ví dụ:

- deliveryMethod là courier thì deliveryAddress bắt buộc.
- deliveryMethod là pickup thì pickupLocationId bắt buộc.
- deliveryAddress không được gửi trong luồng pickup nếu hợp đồng cấm.

Có thể mô hình hóa bằng bảng quyết định:

| deliveryMethod | deliveryAddress | pickupLocationId | Kỳ vọng |
|---|---|---|---|
| courier | Có và hợp lệ | Không cần | Chấp nhận |
| courier | Thiếu | Bất kỳ | Từ chối thiếu địa chỉ |
| pickup | Không cần | Có và hợp lệ | Chấp nhận |
| pickup | Bất kỳ | Thiếu | Từ chối thiếu điểm nhận |
| Giá trị không hỗ trợ | Bất kỳ | Bất kỳ | Từ chối |

Các điều kiện trong ví dụ cần được thay bằng quy tắc thực tế của API. Test nên bao phủ cả tổ hợp hợp lệ và không hợp lệ, đặc biệt khi trường optional trở thành required theo điều kiện.

## 5. Null và nullable

Trong JSON, null là một giá trị riêng. Nó không phải chuỗi "null", chuỗi rỗng, số 0 hay thuộc tính vắng mặt.

| Payload | Giá trị |
|---|---|
| Object rỗng | Không có thuộc tính |
| middleName là null | Có thuộc tính, giá trị null |
| middleName là chuỗi rỗng | Có thuộc tính, chuỗi rỗng |
| middleName là chuỗi "null" | Có thuộc tính, văn bản gồm bốn ký tự |
| middleName là 0 | Có thuộc tính, số 0 |
| middleName là false | Có thuộc tính, Boolean false |

Một trường nullable cho phép null theo hợp đồng. Điều đó không có nghĩa mọi giá trị khác đều hợp lệ; kiểu và các ràng buộc khác vẫn áp dụng.

### 5.1. Khi null có ý nghĩa nghiệp vụ

Null có thể biểu thị:

- Chưa biết giá trị.
- Chưa được cung cấp.
- Không áp dụng.
- Đã được xóa.
- Chưa được xác định bởi hệ thống nguồn.
- Không có dữ liệu liên quan.

Những ý nghĩa này không giống nhau. Hãy định nghĩa null theo ngữ cảnh của từng trường và tránh dùng một giá trị null cho nhiều ý nghĩa mâu thuẫn.

Ví dụ, graduationDate là null có thể nghĩa là người học chưa tốt nghiệp. Nhưng middleName là null có thể nghĩa là không có tên đệm hoặc chưa biết. Hệ thống cần quy tắc rõ nếu những ý nghĩa này ảnh hưởng tới báo cáo hoặc xử lý nghiệp vụ.

### 5.2. Null trong trường không nullable

Nếu trường không nullable, request có thuộc tính null phải bị từ chối theo hợp đồng.

Ví dụ:

~~~json
{
  "studentId": null
}
~~~

Test nên xác minh:

- Mã lỗi hoặc cấu trúc lỗi đúng theo hợp đồng.
- Lỗi xác định đúng trường và quy tắc.
- Không tự thay null bằng chuỗi rỗng hoặc giá trị mặc định nếu hợp đồng không quy định.
- Không tạo hoặc cập nhật dữ liệu một phần.
- Không để null gây lỗi runtime không được kiểm soát.

### 5.3. Null trong trường nullable

Nếu trường nullable, cần xác minh hệ thống xử lý null đúng ý nghĩa:

- Response có trả null hay chuẩn hóa thành dạng khác?
- Dữ liệu lưu có phân biệt null với absent không?
- Logic nghiệp vụ có xử lý null rõ ràng không?
- Tính toán, lọc và sắp xếp có xử lý null theo hợp đồng không?
- Các client hoặc consumer có thể đọc giá trị null không?

Ví dụ, nếu middleName nullable, việc gửi null có thể được chấp nhận và response trả middleName là null. Không nên tự giả định server sẽ bỏ thuộc tính khỏi response.

## 6. Giá trị mặc định và thời điểm áp dụng

Default là giá trị được dùng khi client không cung cấp một thuộc tính trong điều kiện đã xác định. Cần phân biệt default do server áp dụng, default do client tự điền và default chỉ được mô tả trong schema.

Ví dụ, API tạo đăng ký có trường status:

- Nếu client bỏ qua status, server đặt pending.
- Nếu client gửi status là confirmed, server vẫn chỉ cho phép trạng thái này theo quyền và quy trình được quy định.
- Nếu client gửi status là null, server từ chối vì trường không nullable.

### 6.1. Default trong tài liệu schema không nhất thiết là hành vi tự động

Một giá trị default trong JSON Schema hoặc OpenAPI thường là thông tin mô tả giá trị được giả định hoặc đề xuất khi không có dữ liệu. Chỉ riêng việc khai báo schema không bảo đảm mọi validator hoặc server sẽ tự chèn giá trị đó vào payload.

Cần phân biệt:

- **Documented default:** giá trị được ghi trong tài liệu schema.
- **Client-side default:** client tự điền trước khi gửi request.
- **Server-side default:** server thực sự áp dụng khi thuộc tính vắng mặt.
- **Persistence default:** cơ sở dữ liệu áp dụng default khi insert không có cột.
- **Derived default:** server suy ra từ cấu hình, người dùng hoặc ngữ cảnh.

Test API phải xác minh hành vi ở ranh giới API. Nếu muốn kiểm tra default ở database, cần test ở lớp phù hợp và xác định trường hợp nào kích hoạt default của cơ sở dữ liệu.

### 6.2. Absent và null khi có default

Giả sử status optional, server-side default là pending và null không được phép.

| Request | Kết quả mong đợi |
|---|---|
| Bỏ status | Server gán pending |
| status là pending | Chấp nhận pending |
| status là confirmed | Chấp nhận hoặc từ chối theo quyền và luồng nghiệp vụ |
| status là null | Từ chối |
| status là chuỗi rỗng | Từ chối nếu không có enum rỗng |

Nếu hợp đồng quy định null cũng kích hoạt default, đó là một quy tắc khác và cần test riêng. Không được coi null tương đương absent nếu chưa có xác nhận.

### 6.3. Default tĩnh và default động

Default tĩnh có thể là pending, false hoặc một enum cố định. Default động có thể là:

- Thời điểm hiện tại.
- Ngôn ngữ theo hồ sơ người dùng.
- Múi giờ theo tổ chức.
- Mã tiền tệ theo tài khoản.
- Số lượng theo chính sách.
- Giá trị được suy ra từ tài nguyên liên quan.

Với default động, test nên kiểm tra quy tắc và miền giá trị thay vì so sánh một hằng số cố định. Ví dụ, nếu server đặt createdAt theo đồng hồ server, có thể kiểm tra timestamp nằm trong khoảng thời gian của request và có múi giờ hoặc định dạng được quy định.

### 6.4. Default có thể phụ thuộc ngữ cảnh

Nếu language bị bỏ qua, server có thể dùng ngôn ngữ của hồ sơ người dùng. Nếu không có hồ sơ, server dùng cấu hình tổ chức hoặc ngôn ngữ hệ thống. Đây là một cây quyết định, không phải một default đơn giản.

Hãy liệt kê thứ tự ưu tiên và kiểm tra từng nhánh:

1. Người dùng có ngôn ngữ riêng: dùng ngôn ngữ người dùng.
2. Người dùng không có nhưng tổ chức có: dùng ngôn ngữ tổ chức.
3. Cả hai đều không có: dùng fallback đã công bố.
4. Client gửi giá trị rõ ràng: xử lý theo quyền và chính sách ghi đè.

Không suy ra thứ tự ưu tiên từ một trường hợp duy nhất.

## 7. Trường bắt buộc, optional và nullable trong schema

Schema API cần mô tả riêng sự hiện diện, kiểu dữ liệu và nullability. Cách biểu diễn phụ thuộc phiên bản chuẩn được sử dụng.

### 7.1. JSON Schema và OpenAPI

Trong JSON Schema, danh sách required của object xác định thuộc tính phải xuất hiện. Kiểu dữ liệu và khả năng nhận null được khai báo riêng.

Ví dụ JSON Schema:

~~~json
{
  "type": "object",
  "required": ["studentId", "middleName"],
  "properties": {
    "studentId": {
      "type": "string"
    },
    "middleName": {
      "type": ["string", "null"]
    },
    "nickname": {
      "type": "string"
    }
  }
}
~~~

Trong ví dụ này:

- studentId bắt buộc và không nullable.
- middleName bắt buộc nhưng nullable.
- nickname tùy chọn và không nullable.

OpenAPI 3.1 dựa trên JSON Schema và có thể biểu diễn kiểu null theo cách tương ứng. OpenAPI 3.0 dùng cơ chế nullable: true cho một số trường hợp. Khi đọc hoặc tạo schema, cần xác định đúng phiên bản thay vì trộn cú pháp giữa các phiên bản.

Ví dụ OpenAPI 3.0 rút gọn:

~~~yaml
type: object
required:
  - studentId
properties:
  studentId:
    type: string
  middleName:
    type: string
    nullable: true
  nickname:
    type: string
~~~

middleName và nickname đều không nằm trong danh sách required nên có thể vắng mặt. middleName có thể nhận null; nickname không được null theo schema này.

### 7.2. Default trong schema

Ví dụ:

~~~yaml
properties:
  status:
    type: string
    default: pending
~~~

Dòng default mô tả giá trị mặc định trong schema. Nó không tự chứng minh server sẽ áp dụng giá trị đó khi nhận request. Hợp đồng API hoặc triển khai phải quy định rõ hành vi thực tế và test phải xác minh tại endpoint.

### 7.3. Kiểm tra schema có khớp triển khai

Có thể xảy ra các sai lệch:

- Schema ghi required nhưng server vẫn chấp nhận thiếu trường.
- Schema cho nullable nhưng server trả lỗi null.
- Schema không cho null nhưng server âm thầm chuyển null thành default.
- Schema ghi default nhưng server không áp dụng.
- Response thực tế thiếu một trường được cam kết luôn xuất hiện.
- Client sinh từ schema xử lý absent khác server.

Contract test nên so sánh schema công bố với request/response thực tế trong các trường hợp đại diện. Không chỉ kiểm tra schema có hợp lệ về cú pháp.

## 8. Request và response có quy tắc khác nhau

Một trường có thể optional trong request nhưng luôn xuất hiện trong response. Ví dụ, client không cần gửi createdAt, nhưng server luôn trả createdAt sau khi tạo tài nguyên.

Ngược lại, một trường có thể bắt buộc trong request nhưng không được trả về response vì chứa dữ liệu nội bộ.

Hãy mô tả riêng schema request và schema response.

### 8.1. Ví dụ request và response

Request:

~~~json
{
  "studentId": "STU-1001",
  "courseId": "COURSE-200"
}
~~~

Response:

~~~json
{
  "registrationId": "REG-9001",
  "studentId": "STU-1001",
  "courseId": "COURSE-200",
  "status": "pending",
  "createdAt": "2027-01-10T09:30:00Z",
  "note": null
}
~~~

Trong ví dụ:

- Client phải gửi studentId và courseId.
- Server tạo registrationId, status và createdAt.
- note có thể luôn xuất hiện trong response nhưng nullable.
- Client không được tự gửi registrationId nếu hợp đồng cấm trường này.

### 8.2. Kiểm tra response khi không có dữ liệu

Nếu response có một trường nullable, test cần xác minh server trả null hay bỏ trường khi không có dữ liệu. Hai hành vi có thể khác nhau với client sinh kiểu, bộ giải tuần tự và logic giao diện.

Ví dụ, response có thể cam kết middleName luôn hiện diện nhưng null khi chưa biết. Nếu server bỏ hẳn thuộc tính, đó có thể là vi phạm hợp đồng dù client vẫn xử lý được.

### 8.3. Trường do server quản lý

Một số trường như id, createdAt, updatedAt, status hoặc ownerId do server quản lý. Request có thể không cho phép client gửi chúng, hoặc server phải bỏ qua và không tin giá trị client gửi.

Test nên xác minh:

- Trường có bị từ chối, bỏ qua hay được chấp nhận theo hợp đồng?
- Client có thể ghi đè dữ liệu thuộc quyền server không?
- Response có phản ánh giá trị do server quản lý không?
- Việc gửi trường không được phép có tạo tác động phụ không?

Đây cũng là kiểm thử phân quyền và mass assignment, không chỉ là validation kiểu dữ liệu.

## 9. Null, absent và default khi cập nhật dữ liệu

Khác biệt giữa absent và null đặc biệt quan trọng với API cập nhật. Một request tạo mới thường diễn giải thiếu trường theo default hoặc trạng thái ban đầu. Một request cập nhật có thể diễn giải thiếu trường là “giữ nguyên giá trị hiện tại”.

Giả sử hồ sơ hiện tại:

~~~json
{
  "displayName": "An",
  "middleName": "Minh",
  "timezone": "Asia/Ho_Chi_Minh"
}
~~~

Khi cập nhật, có thể có các quy tắc:

- Absent: không thay đổi trường.
- Null: xóa giá trị nếu nullable và API hỗ trợ xóa.
- Giá trị cụ thể: thay thế giá trị hiện tại.
- Giá trị rỗng: lưu chuỗi rỗng hoặc từ chối theo hợp đồng.

### 9.1. PATCH

PATCH thường dùng để cập nhật một phần tài nguyên, nhưng ý nghĩa cụ thể phụ thuộc media type và hợp đồng.

Với một API PATCH tùy chỉnh, hợp đồng có thể quy định:

- Bỏ middleName: giữ giá trị cũ.
- middleName là null: xóa giá trị.
- middleName là chuỗi hợp lệ: cập nhật giá trị.

Test cần xác minh cả ba trường hợp và kiểm tra dữ liệu sau cập nhật.

### 9.2. JSON Merge Patch

Theo JSON Merge Patch, null trong object patch có ý nghĩa loại bỏ thành viên tương ứng khỏi tài nguyên đích. Đây là ngữ nghĩa của định dạng patch, không phải quy tắc chung cho mọi API PATCH.

Ví dụ patch:

~~~json
{
  "middleName": null
}
~~~

có thể yêu cầu xóa thành viên middleName khỏi tài nguyên. Nếu API cần biểu diễn một giá trị null thực sự thay vì xóa, cần xem xét định dạng hoặc hợp đồng phù hợp.

Array trong JSON Merge Patch thường được thay thế như một giá trị toàn bộ; không suy ra rằng phần tử array có thể được cập nhật riêng lẻ chỉ từ việc dùng PATCH.

### 9.3. JSON Patch

JSON Patch biểu diễn thao tác rõ ràng như add, remove, replace, move, copy và test. Với định dạng này, xóa thuộc tính được mô tả bằng thao tác remove, còn gán giá trị null là một thao tác replace hoặc add với value null nếu schema cho phép.

Ví dụ:

~~~json
[
  {
    "op": "remove",
    "path": "/middleName"
  }
]
~~~

và:

~~~json
[
  {
    "op": "replace",
    "path": "/middleName",
    "value": null
  }
]
~~~

Hai request có ý nghĩa khác nhau. Test phải theo đúng định dạng patch mà endpoint công bố.

### 9.4. PUT và thay thế toàn bộ tài nguyên

PUT thường biểu diễn việc thay thế tài nguyên theo hợp đồng. Trường bị bỏ khỏi payload có thể bị xóa, được đặt default hoặc làm request không hợp lệ. Không áp dụng quy tắc PATCH cho PUT nếu hợp đồng không nói vậy.

Test cần xác minh:

- Trường optional bị bỏ có giữ nguyên hay bị xóa?
- Trường có default được áp dụng lại không?
- Trường bắt buộc bị thiếu có làm request thất bại không?
- Trường nullable được gửi null có lưu đúng không?
- Các trường do server quản lý có được bảo toàn không?

## 10. Validation của trường và cấu trúc dữ liệu

Sự hiện diện và nullability chỉ là bước đầu. Khi trường xuất hiện, cần kiểm tra kiểu, định dạng, miền giá trị và quan hệ với các trường khác.

### 10.1. Chuỗi

Các lớp dữ liệu cần xem xét:

- Chuỗi hợp lệ thông thường.
- Chuỗi rỗng.
- Chuỗi chỉ có khoảng trắng.
- Chuỗi ở độ dài tối thiểu.
- Chuỗi ở độ dài tối đa.
- Chuỗi vượt giới hạn.
- Unicode và dấu tiếng Việt.
- Ký tự điều khiển hoặc ký tự escape.
- Chuỗi có khoảng trắng đầu/cuối.
- Chuỗi có dạng giống null nhưng thực chất là văn bản.

Nếu hợp đồng có quy tắc trim, test cần xác minh server lưu giá trị đã trim hay từ chối. Không tự giả định chuẩn hóa xảy ra.

### 10.2. Số

Các lớp thường gặp:

- Số nguyên và số thập phân.
- 0 và -0 nếu kiểu hỗ trợ.
- Giá trị âm và dương.
- Giá trị biên của miền.
- Số vượt giới hạn.
- Số dạng chuỗi.
- Số quá lớn gây overflow hoặc mất chính xác.
- Giá trị có nhiều chữ số thập phân.

Đối với tiền, cần xác định kiểu biểu diễn, đơn vị và quy tắc làm tròn. JSON không có kiểu decimal riêng; server có thể dùng integer, decimal hoặc floating point nội bộ.

### 10.3. Boolean

false là một giá trị hợp lệ, không phải absent. Một lỗi thường gặp là code dùng phép kiểm tra truthy để quyết định trường có được gửi hay không, khiến false bị bỏ qua giống như không có trường.

Test cần phân biệt:

- Absent.
- null.
- false.
- true.
- Giá trị sai kiểu như chuỗi "false" hoặc số 0 nếu schema yêu cầu Boolean nghiêm ngặt.

### 10.4. Array và object

Với array:

- Absent.
- Null.
- Mảng rỗng.
- Một phần tử.
- Nhiều phần tử.
- Phần tử null.
- Phần tử sai kiểu.
- Phần tử trùng.
- Số lượng sát giới hạn và vượt giới hạn.

Với object:

- Absent.
- Null.
- Object rỗng.
- Đủ trường.
- Thiếu trường con bắt buộc.
- Trường con null.
- Trường không được định nghĩa.
- Độ sâu lồng nhau lớn.

Không được mặc định mảng rỗng tương đương absent. Một mảng rỗng có thể có nghĩa “không có phần tử nào”, trong khi absent có nghĩa “không cung cấp danh sách”.

## 11. Trường không được định nghĩa và dữ liệu dư

API có thể quy định cách xử lý thuộc tính không xuất hiện trong schema:

- Từ chối request.
- Bỏ qua trường không biết.
- Giữ trường trong metadata mở rộng.
- Cho phép trường theo một quy tắc extensibility.

Test cần kiểm tra hành vi này vì client cũ và mới có thể gửi payload khác nhau.

Ví dụ:

~~~json
{
  "studentId": "STU-1001",
  "courseId": "COURSE-200",
  "unexpectedField": "extra"
}
~~~

Không nên mặc định server luôn từ chối trường dư. Một số API cho phép bỏ qua để hỗ trợ tương thích. Tuy nhiên, trường nhạy cảm hoặc do server quản lý cần được bảo vệ khỏi mass assignment.

Test bảo mật nên thử gửi các trường như role, isAdmin, ownerId hoặc status nếu client không được phép kiểm soát chúng. Kết quả mong đợi phải dựa trên hợp đồng và chính sách phân quyền.

## 12. Thiết kế ma trận test cho từng trường

Có thể xây dựng ma trận theo các chiều độc lập:

| Chiều | Các trường hợp |
|---|---|
| Presence | Absent, present |
| Nullability | Null, non-null |
| Type | Đúng kiểu, sai kiểu |
| Content | Hợp lệ, rỗng, biên, ngoài miền |
| Default | Không có default, default tĩnh, default động |
| Context | Điều kiện phụ thuộc đúng, sai |
| Operation | Create, Read, Update, Replace |
| Permission | Có quyền, thiếu quyền, quyền thay đổi |

Không nhất thiết tạo tích Descartes của mọi chiều. Hãy dùng quy tắc nghiệp vụ và rủi ro để chọn các trường hợp có giá trị.

### 12.1. Ma trận tổng hợp cho một trường

Giả sử nickname là optional, nullable, string và không có default:

| Test ID | Payload | Kỳ vọng |
|---|---|---|
| TC-NICK-01 | Không có nickname | Chấp nhận; không tự tạo nickname |
| TC-NICK-02 | nickname là null | Chấp nhận null |
| TC-NICK-03 | nickname là "Mây" | Chấp nhận và lưu đúng |
| TC-NICK-04 | nickname là chuỗi rỗng | Theo quy tắc chuỗi rỗng |
| TC-NICK-05 | nickname là số 10 | Từ chối sai kiểu |
| TC-NICK-06 | nickname là chuỗi vượt maxLength | Từ chối theo giới hạn |

Giả sử status là optional, non-nullable, enum và có default pending:

| Test ID | Payload | Kỳ vọng |
|---|---|---|
| TC-STATUS-01 | Không có status | Server áp dụng pending |
| TC-STATUS-02 | status là pending | Chấp nhận |
| TC-STATUS-03 | status là confirmed | Theo quyền và quy trình |
| TC-STATUS-04 | status là null | Từ chối |
| TC-STATUS-05 | status là chuỗi rỗng | Từ chối enum không hợp lệ |
| TC-STATUS-06 | status là unknown | Từ chối giá trị không hỗ trợ |

### 12.2. Kiểm tra nhiều trường kết hợp

Sau khi kiểm tra từng trường độc lập, hãy kiểm tra các tương tác quan trọng:

- Trường A absent làm trường B trở thành required.
- Trường A null có làm default của B thay đổi không?
- Giá trị của A quyết định kiểu hoặc miền hợp lệ của B.
- Hai trường cùng có default có phụ thuộc thứ tự không?
- Một trường không hợp lệ có làm server bỏ qua validation của trường khác không?
- Một trường null có ảnh hưởng đến tính toán tổng hoặc trạng thái không?

Bảng quyết định giúp biểu diễn những tổ hợp có hành vi khác nhau. Với nhiều tham số, có thể dùng pairwise hoặc t-way cho phần tương tác không cần liệt kê toàn bộ, nhưng các quy tắc bắt buộc và rủi ro cao vẫn cần test trực tiếp.

## 13. Kiểm tra lỗi validation và tính nguyên tử

Khi request thiếu trường hoặc gửi null không hợp lệ, server cần trả lỗi theo hợp đồng. Đồng thời, dữ liệu không nên bị thay đổi một phần nếu thao tác được quy định là nguyên tử.

Các assertion có thể gồm:

- HTTP status code đúng.
- Error code ổn định.
- Trường lỗi được xác định chính xác.
- Message hoặc error detail không làm lộ thông tin nhạy cảm.
- Không tạo bản ghi.
- Không cập nhật một phần tài nguyên.
- Không phát sự kiện thành công.
- Không trừ tiền hoặc giữ chỗ.
- Retry sau khi sửa request hoạt động bình thường.

Ví dụ, request tạo đăng ký thiếu courseId không được tạo một bản ghi đăng ký với courseId null rồi mới trả lỗi. Test cần kiểm tra trạng thái lưu có thẩm quyền sau request.

### 13.1. Thứ tự validation và lỗi tổng hợp

Hợp đồng có thể quy định trả lỗi đầu tiên hoặc trả danh sách tất cả lỗi. Test phải theo đúng chính sách.

Nếu thứ tự lỗi không được cam kết, không nên so sánh nguyên văn danh sách lỗi theo thứ tự cố định. Có thể so sánh tập mã lỗi và đường dẫn trường. Nếu thứ tự ưu tiên có ý nghĩa cho client, cần quy định rõ.

### 13.2. Không để lỗi validation biến thành lỗi server

Dữ liệu null hoặc sai kiểu thường là đầu vào không hợp lệ. Server cần xử lý theo hợp đồng, không để phát sinh lỗi 500 không kiểm soát hoặc stack trace nội bộ.

Test nên phân biệt:

- Lỗi validation dự kiến.
- Lỗi nghiệp vụ.
- Lỗi xác thực hoặc phân quyền.
- Lỗi hạ tầng.
- Lỗi lập trình bất ngờ.

## 14. Tương thích giữa phiên bản client và server

Khi API phát triển, trường có thể được thêm mới, đổi từ required thành optional hoặc thay đổi default. Những thay đổi này có thể ảnh hưởng client hiện hữu.

### 14.1. Thêm trường optional

Thêm trường optional thường ít gây ảnh hưởng hơn thêm trường required, nhưng vẫn có thể phá client nếu:

- Server từ chối trường unknown và client mới gửi trường đó tới server cũ.
- Response mới có kiểu hoặc cấu trúc khác.
- Client sinh code không xử lý null hoặc trường mới.
- Default mới làm thay đổi hành vi nghiệp vụ.

Test tương thích nên kiểm tra client cũ với response mới và server mới với request cũ trong phạm vi hỗ trợ.

### 14.2. Thêm trường required

Thêm một trường required vào request có thể làm client cũ không gửi trường đó và bị từ chối. Đây thường là thay đổi phá vỡ tương thích nếu không có cơ chế phiên bản hoặc lộ trình chuyển đổi.

Có thể xem xét:

- Thêm trường optional trước.
- Áp dụng default server-side có căn cứ.
- Hỗ trợ song song phiên bản.
- Công bố thời gian chuyển đổi.
- Đo lường client còn sử dụng payload cũ.
- Chỉ chuyển thành required khi client được cập nhật và hợp đồng mới có hiệu lực.

### 14.3. Thay đổi default

Thay default có thể làm client không gửi trường nhận hành vi khác dù payload không đổi. Đây là thay đổi hành vi và cần được đánh giá như một thay đổi hợp đồng.

Ví dụ, default visibility đổi từ private sang public có thể ảnh hưởng quyền truy cập dữ liệu. Test hồi quy cần xác minh request bỏ trường trước và sau thay đổi theo đúng phiên bản API.

### 14.4. Thay đổi nullability

Đổi trường nullable thành non-nullable có thể khiến request cũ bị từ chối hoặc response mới không còn tương thích với client. Đổi ngược lại cũng có thể làm client nhận null trong khi kiểu sinh ra không cho phép.

Cần kiểm tra schema diff, client sinh tự động, dữ liệu lưu hiện có và các consumer của response.

## 15. Ví dụ đầy đủ: tạo hồ sơ học viên

Giả sử API tạo hồ sơ có hợp đồng:

- studentId: required, string, không nullable.
- fullName: required, string, không rỗng.
- middleName: optional, nullable string.
- email: required, string đúng định dạng.
- language: optional, không nullable; default theo hồ sơ người dùng, nếu không có thì vi.
- notificationsEnabled: optional, Boolean; default true.

### 15.1. Bảng quy tắc

| Trường | Required | Nullable | Default | Quy tắc khác |
|---|---|---|---|---|
| studentId | Có | Không | Không | Phải tồn tại và người gọi được phép sử dụng |
| fullName | Có | Không | Không | Không rỗng; giới hạn độ dài |
| middleName | Không | Có | Không | Null được giữ theo hợp đồng |
| email | Có | Không | Không | Đúng định dạng và không trùng nếu quy tắc yêu cầu |
| language | Không | Không | Theo hồ sơ, fallback vi | Chỉ nhận ngôn ngữ hỗ trợ |
| notificationsEnabled | Không | Không | true | Boolean nghiêm ngặt |

### 15.2. Bộ test đại diện

| Test ID | Thay đổi | Kết quả mong đợi |
|---|---|---|
| TC-STU-01 | Payload đủ trường hợp lệ | Tạo hồ sơ thành công |
| TC-STU-02 | Thiếu studentId | Từ chối thiếu trường |
| TC-STU-03 | studentId là null | Từ chối null |
| TC-STU-04 | fullName là chuỗi rỗng | Từ chối theo quy tắc không rỗng |
| TC-STU-05 | Bỏ middleName | Tạo hồ sơ; không tự gán tên đệm |
| TC-STU-06 | middleName là null | Chấp nhận và giữ null |
| TC-STU-07 | Bỏ language, hồ sơ có en | Dùng en |
| TC-STU-08 | Bỏ language, hồ sơ không có giá trị | Dùng vi |
| TC-STU-09 | language là null | Từ chối |
| TC-STU-10 | Bỏ notificationsEnabled | Áp dụng true |
| TC-STU-11 | notificationsEnabled là false | Giữ false, không thay bằng default |
| TC-STU-12 | notificationsEnabled là chuỗi "false" | Từ chối sai kiểu |

### 15.3. Test case chi tiết

**TC-STU-11 — Giá trị false không bị thay bằng default true**

- **Requirement ID:** REQ-STU-NOTIFY-02.
- **Mục tiêu:** Xác minh server phân biệt giá trị Boolean false với trường bị bỏ qua.
- **Tiền điều kiện:** Người gọi có quyền tạo hồ sơ; các trường bắt buộc hợp lệ; hồ sơ không có cấu hình ghi đè.
- **Input:** notificationsEnabled là false.
- **Bước thực hiện:** Gửi request tạo hồ sơ, sau đó đọc lại tài nguyên theo ID được trả về.
- **Kết quả mong đợi:** Hồ sơ được tạo; notificationsEnabled là false trong response và dữ liệu được lưu.
- **Assertion:** Giá trị không bị đổi thành true; không có default được áp dụng khi trường đã có mặt với false.
- **Lỗi có thể phát hiện:** Code dùng phép kiểm tra truthy để coi false như absent.

**TC-STU-07 — Default ngôn ngữ lấy từ hồ sơ người dùng**

- **Requirement ID:** REQ-STU-LANGUAGE-01.
- **Mục tiêu:** Xác minh default theo ngữ cảnh khi client bỏ qua language.
- **Tiền điều kiện:** Người dùng hiện tại có language là en; fallback của hệ thống là vi.
- **Input:** Request không có trường language.
- **Bước thực hiện:** Tạo hồ sơ bằng người dùng hiện tại, đọc lại tài nguyên.
- **Kết quả mong đợi:** Ngôn ngữ của hồ sơ mới là en.
- **Assertion:** Server dùng hồ sơ người dùng trước fallback hệ thống; response và dữ liệu lưu nhất quán.
- **Lỗi có thể phát hiện:** Server luôn dùng fallback hoặc lấy nhầm ngôn ngữ từ cấu hình khác.

## 16. Ví dụ đầy đủ: cập nhật hồ sơ bằng PATCH

Giả sử hồ sơ hiện có middleName là Minh, và API PATCH quy định:

- Absent: giữ nguyên.
- Null: xóa giá trị.
- String hợp lệ: thay giá trị.
- Chuỗi rỗng: từ chối.

Các test:

| Test ID | Patch payload | Kết quả mong đợi |
|---|---|---|
| TC-PATCH-01 | Object rỗng | middleName vẫn là Minh |
| TC-PATCH-02 | middleName là null | middleName được xóa hoặc đặt null theo hợp đồng |
| TC-PATCH-03 | middleName là Quang | middleName thành Quang |
| TC-PATCH-04 | middleName là chuỗi rỗng | Từ chối; dữ liệu cũ không đổi |
| TC-PATCH-05 | middleName là số 10 | Từ chối sai kiểu; dữ liệu cũ không đổi |

### 16.1. Test case chi tiết

**TC-PATCH-01 — Bỏ qua trường không làm thay đổi giá trị hiện tại**

- **Requirement ID:** REQ-PROFILE-PATCH-01.
- **Mục tiêu:** Phân biệt absent với null trong thao tác cập nhật một phần.
- **Tiền điều kiện:** Hồ sơ tồn tại; middleName đang là Minh; người gọi có quyền cập nhật.
- **Input:** PATCH body là object rỗng.
- **Bước thực hiện:** Gửi PATCH và đọc lại hồ sơ.
- **Kết quả mong đợi:** Request được xử lý theo hợp đồng; middleName vẫn là Minh.
- **Assertion:** Trường không bị xóa, đặt null hoặc gán default.
- **Bằng chứng:** Request, response, dữ liệu trước và sau cập nhật.

**TC-PATCH-02 — Null xóa giá trị theo quy tắc API**

- **Requirement ID:** REQ-PROFILE-PATCH-02.
- **Mục tiêu:** Xác minh null có ý nghĩa xóa giá trị trong endpoint này.
- **Tiền điều kiện:** Hồ sơ có middleName; API cho phép xóa trường này bằng null.
- **Input:** middleName là null.
- **Kết quả mong đợi:** Giá trị tên đệm được xóa hoặc biểu diễn null đúng theo response contract.
- **Assertion:** Không giữ lại giá trị cũ; không thay bằng chuỗi rỗng hoặc default khác.
- **Bằng chứng:** Request, response và trạng thái lưu.

Các kỳ vọng trên chỉ áp dụng cho hợp đồng PATCH giả định của ví dụ. Nếu endpoint dùng JSON Merge Patch hoặc JSON Patch, phải dùng đúng semantics của media type đó.

## 17. Kiểm tra default và null ở lớp lưu trữ

API có thể ánh xạ absent và null vào cùng hoặc khác cách biểu diễn trong cơ sở dữ liệu. Cần biết lớp nào chịu trách nhiệm áp dụng default.

Ví dụ:

- Client bỏ trường status.
- API layer áp dụng pending.
- Database nhận giá trị pending.

Hoặc:

- API layer không gán status.
- Database default pending khi insert không có cột.

Hai triển khai có thể cho response giống nhau nhưng có khác biệt về transaction, trigger, migration và các đường ghi dữ liệu khác.

Test ở lớp API xác minh hợp đồng quan sát được. Test tích hợp hoặc persistence xác minh default của database nếu đó là trách nhiệm cần bảo vệ.

### 17.1. Null và SQL NULL

SQL NULL không giống chuỗi rỗng hoặc số 0. Khi mapping từ JSON, cần xác định:

- JSON null được lưu thành SQL NULL hay bị từ chối?
- Absent có làm cột nhận default không?
- Cột có constraint NOT NULL không?
- ORM có tự gán default hoặc bỏ qua null không?
- Query và aggregate xử lý NULL thế nào?

Đừng suy ra hành vi API chỉ từ schema database. Hợp đồng công khai mới là căn cứ cho test API.

### 17.2. Kiểm tra không ghi dữ liệu một phần

Nếu request có nhiều trường và một trường không hợp lệ, cần xác minh transaction không để lại dữ liệu dở dang. Ví dụ, thiếu email không được tạo hồ sơ mà không có email nếu email là required.

Có thể kiểm tra số bản ghi trước và sau, quan hệ khóa ngoại, audit log và sự kiện phát ra. Chọn bằng chứng phù hợp với kiến trúc và tính nguyên tử được cam kết.

## 18. Contract testing và kiểm thử schema

Contract testing xác minh provider và consumer tuân theo hợp đồng chung. Với trường required, optional, nullable và default, cần kiểm tra cả hai phía.

### 18.1. Provider contract test

Provider cần xác minh:

- Request thiếu required bị từ chối.
- Optional có thể absent.
- Null được chấp nhận đúng nơi.
- Null bị từ chối đúng nơi.
- Default được áp dụng đúng điều kiện.
- Response tuân thủ required và nullability đã công bố.
- Unknown fields được xử lý theo chính sách.
- Error schema nhất quán.

### 18.2. Consumer contract test

Consumer cần xác minh:

- Có thể bỏ qua trường optional khi phù hợp.
- Không gửi null vào trường non-nullable.
- Xử lý response có null.
- Xử lý trường mới hoặc trường không có trong response nếu hợp đồng cho phép.
- Không dựa vào default mà server chưa cam kết.
- Phân biệt false, 0, empty và absent khi serialize request.

### 18.3. Kiểm tra serialize và deserialize

Một client có thể làm mất khác biệt giữa absent và null khi chuyển object nội bộ thành JSON. Ví dụ, một thư viện serializer có thể bỏ trường null, hoặc luôn phát trường với null.

Cần kiểm tra payload thực tế trên wire, không chỉ object trước serialize. Với response, kiểm tra consumer deserialize có giữ đúng trạng thái null hoặc optional không.

## 19. Truy vết trường dữ liệu với yêu cầu và test

Mỗi trường quan trọng nên có một bản ghi quy tắc đủ rõ để tạo test và bảo trì khi schema thay đổi.

| Trường truy vết | Câu hỏi |
|---|---|
| API / Operation ID | Endpoint hoặc operation nào? |
| Field path | Trường nằm ở đâu trong payload? |
| Direction | Request, response hay cả hai? |
| Required | Có bắt buộc xuất hiện không? |
| Nullable | Có cho phép null không? |
| Default | Giá trị nào và ai áp dụng? |
| Validation | Kiểu, định dạng, miền và giới hạn nào? |
| Conditional rule | Có phụ thuộc trường hoặc trạng thái khác không? |
| Update semantics | Absent, null và value có ý nghĩa gì khi cập nhật? |
| Requirement / Rule ID | Quy tắc nghiệp vụ nguồn nào? |
| Test IDs | Test nào xác minh từng trường hợp? |
| Evidence | Response, bản ghi, log hoặc schema diff nào? |

### 19.1. Truy vết hai chiều

Từ schema hoặc yêu cầu, nhóm cần tìm được test xác minh:

- Trường bắt buộc.
- Trường optional.
- Nullability.
- Default.
- Điều kiện phụ thuộc.
- Hành vi cập nhật.
- Response contract.

Từ một test, nhóm cần truy ngược được trường, endpoint, quy tắc và phiên bản hợp đồng mà test đang bảo vệ.

Nếu trường thay đổi từ optional thành required, ma trận truy vết giúp xác định các client và test bị ảnh hưởng. Nếu default thay đổi, có thể tìm được các test request không gửi trường đó.

## 20. Quy trình thiết kế test cho trường API

Có thể áp dụng quy trình sau:

1. **Xác định operation:** chọn endpoint và schema request/response.
2. **Liệt kê field path:** ghi cả trường lồng nhau và trường do server quản lý.
3. **Đọc required:** xác định trường nào phải xuất hiện.
4. **Đọc nullability:** xác định trường nào được phép nhận null.
5. **Xác định default:** ghi giá trị, nguồn và thời điểm áp dụng.
6. **Đọc validation:** kiểu, enum, format, length, range và quan hệ liên trường.
7. **Xác định semantics cập nhật:** phân biệt absent, null và value cho POST, PUT, PATCH.
8. **Tạo ma trận:** chọn trường hợp absent, null, valid, invalid, empty và boundary.
9. **Xác định oracle:** schema, yêu cầu hoặc hợp đồng nào xác định kết quả.
10. **Viết assertion:** kiểm tra response, trạng thái lưu và tác động phụ phù hợp.
11. **Kiểm tra tương thích:** xem client cũ, client mới và phiên bản server.
12. **Truy vết:** liên kết test với field path, operation và requirement.
13. **Rà soát:** bảo đảm không nhầm default mô tả với default thực thi.

### 20.1. Mẫu test case

| Trường | Nội dung |
|---|---|
| Test ID | Mã test |
| API / Operation | Endpoint và method |
| Requirement ID | Yêu cầu nguồn |
| Field path | Đường dẫn thuộc tính |
| Required / Optional | Trạng thái hiện diện |
| Nullable | Quy tắc null |
| Default | Giá trị và nguồn default |
| Initial state | Trạng thái tài nguyên nếu là update |
| Request payload | Payload chính xác |
| Expected status | HTTP status hoặc kết quả operation |
| Expected response | Schema và giá trị cần xác minh |
| Persistence assertion | Trạng thái lưu nếu thuộc phạm vi |
| Side effects | Sự kiện, giao dịch hoặc thông báo |
| Evidence | Request, response, bản ghi và log |

## 21. Checklist rà soát hợp đồng

Trước khi hoàn tất thiết kế test, hãy kiểm tra:

- Required và nullable đã được mô tả độc lập chưa?
- Absent có khác null không?
- Chuỗi rỗng, mảng rỗng, object rỗng, 0 và false có được xét riêng không?
- Default là mô tả schema, client-side hay server-side?
- Nguồn và thứ tự ưu tiên của default đã rõ chưa?
- Trường nested có required condition không?
- Trường do server quản lý có được bảo vệ không?
- Unknown fields được xử lý thế nào?
- POST, PUT và PATCH có semantics riêng được xác định chưa?
- Null trong PATCH có nghĩa xóa hay gán null?
- Error response có đúng cấu trúc và không làm lộ dữ liệu không?
- Request lỗi có để lại dữ liệu hoặc tác động một phần không?
- Response có giữ đúng required và nullability không?
- Client serialize và deserialize có giữ được khác biệt absent/null không?
- Schema và triển khai có khớp nhau không?
- Test có liên kết tới operation, field path và requirement không?

## 22. Những sai sót thường gặp

**Đồng nhất required với non-nullable:** Required chỉ nói thuộc tính phải xuất hiện; nullability là quy tắc riêng. Hãy kiểm tra hai chiều độc lập.

**Đồng nhất optional với nullable:** Optional cho phép bỏ trường. Nếu có mặt, null vẫn có thể không hợp lệ.

**Coi null giống absent:** Hai payload có ngữ nghĩa khác nhau và có thể tạo kết quả khác trong cập nhật. Hãy viết test riêng.

**Coi false hoặc 0 là thiếu:** Logic truthy có thể làm mất giá trị hợp lệ. Hãy kiểm tra serialize và xử lý giá trị Boolean hoặc số.

**Cho rằng schema default tự được áp dụng:** Default có thể chỉ là annotation. Hãy xác minh server thực sự áp dụng ở endpoint.

**Chỉ kiểm tra response thành công:** Server có thể trả response đúng nhưng lưu sai dữ liệu hoặc tạo tác động phụ. Hãy kiểm tra trạng thái có thẩm quyền.

**Không kiểm tra trường nested:** Object cha optional không có nghĩa mọi trường con đều optional khi object xuất hiện. Hãy mô hình hóa điều kiện lồng nhau.

**Dùng một quy tắc cho mọi HTTP method:** Absent trong POST, PUT và PATCH có thể mang ý nghĩa khác. Hãy theo semantics endpoint.

**Mặc định null trong PATCH luôn có nghĩa xóa:** Điều này chỉ đúng với định dạng hoặc hợp đồng quy định. Hãy xác định media type và semantics.

**Bỏ qua trường do server quản lý:** Client có thể thử gửi role, ownerId hoặc status. Hãy kiểm tra chống mass assignment và phân quyền.

**Không xác minh lỗi validation:** Lỗi 500 hoặc ghi dữ liệu một phần có thể bị bỏ sót nếu test chỉ kiểm tra request bị từ chối.

**Không rà soát tương thích khi đổi required/default/nullability:** Thay đổi schema có thể làm client cũ lỗi hoặc thay đổi hành vi. Hãy đánh giá consumer và phiên bản API.

## Kết luận

Thiết kế test cho trường API cần tách biệt sự hiện diện, khả năng nhận null và hành vi default. Trường required có thể nullable; trường optional có thể không nullable; null khác absent; giá trị default trong schema không tự bảo đảm server sẽ áp dụng. Người kiểm thử cần xác định các quy tắc này riêng cho request, response và từng phương thức cập nhật, sau đó xây dựng ma trận dữ liệu, assertion và truy vết phù hợp. Khi kiểm tra cả validation, default, trạng thái lưu, tác động phụ và tương thích client-server, bộ test sẽ phát hiện được những sai lệch hợp đồng thường bị bỏ qua.
