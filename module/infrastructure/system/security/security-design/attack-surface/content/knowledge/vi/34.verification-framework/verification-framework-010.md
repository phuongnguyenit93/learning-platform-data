# API schema validation

## Mục tiêu

API schema validation là quá trình kiểm tra request và response có tuân theo hợp đồng dữ liệu mà API công bố hay không. Schema xác định cấu trúc, kiểu dữ liệu, trường bắt buộc, giới hạn, định dạng và quan hệ giữa các trường. Khi server xác thực schema nghiêm ngặt, dữ liệu không hợp lệ được chặn sớm, giảm nguy cơ lỗi parser, injection, mass assignment, xử lý ngoài dự kiến và rò rỉ dữ liệu qua response.

Schema validation là một lớp trong kiểm soát API. Nó cần kết hợp với authentication, authorization, kiểm tra nghiệp vụ, giới hạn tài nguyên và xử lý lỗi an toàn. Một request hợp lệ theo schema vẫn có thể không được phép đối với người gọi hoặc không hợp lệ theo trạng thái nghiệp vụ. Ngược lại, một response đúng schema không tự chứng minh người dùng chỉ nhận được dữ liệu mà họ được quyền xem.

Sau bài học, người học có thể:

- Thiết kế schema rõ ràng cho request, response và các phiên bản API.
- Áp dụng kiểm tra kiểu, trường, định dạng, giới hạn và cấu trúc lồng nhau.
- Triển khai validation ở đúng ranh giới và xử lý lỗi nhất quán.
- Phòng tránh mass assignment, dữ liệu dư thừa và các trường hợp parser không nhất quán.
- Kiểm thử schema bằng dữ liệu hợp lệ, không hợp lệ, biên và kiểm tra tương thích.

## 1. Vai trò của schema validation

API nhận dữ liệu từ client, đối tác, service nội bộ và job tự động. Không nên tin rằng caller luôn gửi đúng cấu trúc hoặc tuân thủ tài liệu. Client có thể lỗi thời, bị sửa đổi hoặc gửi trường ngoài dự kiến. Một integration có thể gửi giá trị null, kiểu dữ liệu khác hoặc object quá sâu. Nếu ứng dụng chỉ kiểm tra ở giao diện, người gọi có thể bỏ qua giao diện và gửi request trực tiếp.

Schema validation giúp tạo hợp đồng có thể thực thi giữa producer và consumer. Nó làm rõ:

- Những trường nào được chấp nhận và trường nào bắt buộc.
- Kiểu dữ liệu, định dạng, độ dài, miền giá trị và số phần tử.
- Object lồng nhau, cấu trúc mảng và các biến thể hợp lệ.
- Phiên bản schema và quy tắc tương thích khi API thay đổi.
- Cấu trúc response được phép trả về cho từng operation.

Đặt validation ở server hoặc lớp tin cậy gần server. Client-side validation hữu ích cho trải nghiệm người dùng nhưng không phải ranh giới bảo mật. API gateway có thể kiểm tra một số điều kiện tổng quát, nhưng logic trong ứng dụng vẫn phải xác minh dữ liệu trước khi sử dụng.

## 2. Phân biệt schema, nghiệp vụ và quyền truy cập

Ba lớp kiểm tra trả lời các câu hỏi khác nhau:

| Lớp | Câu hỏi | Ví dụ |
|---|---|---|
| Schema validation | Dữ liệu có đúng cấu trúc và miền giá trị không? | `quantity` là số nguyên dương và không vượt giới hạn |
| Business validation | Dữ liệu có hợp lệ trong trạng thái nghiệp vụ hiện tại không? | Sản phẩm còn hàng và đơn hàng chưa bị khóa |
| Authorization | Người gọi có được thực hiện hành động trên tài nguyên này không? | Người dùng chỉ sửa hồ sơ thuộc tenant của họ |

Không thay thế một lớp bằng lớp khác. Schema có thể yêu cầu `accountId` nhưng không thể chứng minh caller có quyền truy cập account đó. Business validation có thể kiểm tra trạng thái đơn hàng nhưng vẫn cần xác thực kiểu và kích thước dữ liệu trước khi chạy logic. Authorization cần được thực hiện ở mỗi operation và object liên quan.

## 3. Thiết kế schema theo nguyên tắc tối thiểu

Mỗi operation nên có schema riêng cho request và response. Chỉ chấp nhận trường cần thiết cho nghiệp vụ; tránh nhận một object rộng rồi chuyển trực tiếp vào model hoặc database. Các trường nhạy cảm như `role`, `ownerId`, `tenantId`, `isAdmin`, `priceOverride` hoặc trạng thái nội bộ cần được server kiểm soát, không nhận từ caller nếu không có lý do và policy rõ ràng.

Một schema tốt cần quy định:

- **Type:** string, integer, number, boolean, object, array hoặc kiểu cụ thể của giao thức.
- **Required:** trường bắt buộc và cách xử lý khi thiếu.
- **Nullability:** trường có được phép nhận `null` hay không; phân biệt với trường không xuất hiện.
- **Length/range:** giới hạn độ dài chuỗi, giá trị số và số phần tử.
- **Format:** email, date-time, UUID hoặc định dạng nghiệp vụ đã được xác định.
- **Pattern:** mẫu ký tự khi thực sự cần; tránh biểu thức quá phức tạp gây tiêu thụ CPU.
- **Object shape:** thuộc tính được phép, object lồng nhau và xử lý trường không biết.
- **Array shape:** kiểu phần tử, số lượng, tính duy nhất và giới hạn lồng nhau.
- **Enum/constant:** tập giá trị hợp lệ cho trạng thái hoặc loại dữ liệu.
- **Composition:** quy tắc cho biến thể như `oneOf`, `anyOf` hoặc `allOf` khi cần.

Giới hạn phải dựa trên yêu cầu thực tế. Một trường ghi chú có thể cần độ dài lớn hơn trường mã định danh; một mảng batch cần giới hạn số phần tử; một object lồng nhau cần giới hạn độ sâu. Không đặt giới hạn vô hạn cho chuỗi, mảng, file metadata hoặc object do caller kiểm soát.

## 4. Ví dụ schema cho request

Ví dụ JSON Schema minh họa một request tạo địa chỉ giao hàng:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "additionalProperties": false,
  "required": ["recipient", "postalCode", "countryCode"],
  "properties": {
    "recipient": {
      "type": "string",
      "minLength": 1,
      "maxLength": 120
    },
    "postalCode": {
      "type": "string",
      "minLength": 2,
      "maxLength": 16
    },
    "countryCode": {
      "type": "string",
      "pattern": "^[A-Z]{2}$"
    },
    "deliveryNote": {
      "type": "string",
      "maxLength": 500
    }
  }
}
```

Ví dụ này chỉ chấp nhận các trường đã khai báo và giới hạn độ dài. Trong hệ thống thực tế, kiểm tra thêm quy tắc quốc gia, chuẩn hóa Unicode và điều kiện nghiệp vụ. Không xem regex hai ký tự là bằng chứng đầy đủ rằng mã quốc gia tồn tại hoặc được hỗ trợ.

Với OpenAPI, mô tả schema tại từng operation và response code. Đảm bảo contract được dùng trong review, sinh client, test và runtime validation. Với protobuf hoặc gRPC, định nghĩa message và quy tắc tương thích; nhớ rằng một số ràng buộc nghiệp vụ cần validator bổ sung ngoài kiểu cơ bản của giao thức.

## 5. Trường không biết và mass assignment

Trường không nằm trong schema có thể bị xử lý theo một trong ba cách: từ chối, bỏ qua hoặc lưu giữ. Đối với API nhận dữ liệu có tác động bảo mật, từ chối trường không biết thường giúp phát hiện client sai hợp đồng và giảm nguy cơ trường ngoài dự kiến bị bind vào model. Nếu cần tương thích ngược và bỏ qua trường mới, phải bảo đảm bộ binding không tự động ánh xạ trường đó vào thuộc tính nhạy cảm.

Mass assignment xảy ra khi ứng dụng gán toàn bộ thuộc tính của request vào object nội bộ mà không chọn lọc. Caller có thể gửi thêm trường điều khiển như owner, role, trạng thái, giá hoặc cờ nội bộ. Phòng tránh bằng cách dùng DTO/input model riêng, allowlist trường được phép ghi và ánh xạ thủ công sang model miền. Không dựa vào việc giao diện không hiển thị trường đó.

Kiểm tra các trường lồng nhau và mảng object. Một trường nhạy cảm có thể bị gửi trong object con, phần tử mảng hoặc biến thể polymorphic. Quy tắc `additionalProperties: false` cần được áp dụng đúng tại các object liên quan; chỉ đặt ở object gốc không tự động đóng mọi object con.

## 6. Xử lý kiểu dữ liệu và parser nhất quán

Các parser khác nhau có thể diễn giải dữ liệu không giống nhau. Xác định rõ cách xử lý:

- Trường bị lặp trong JSON hoặc form encoding.
- Số nguyên, số thực, giá trị quá lớn và độ chính xác tiền tệ.
- Chuỗi Unicode, ký tự null, khoảng trắng và chuẩn hóa.
- `null`, trường thiếu và chuỗi rỗng.
- Content-Type, charset, encoding và body rỗng.
- Mảng lồng nhau, object lồng sâu và tham chiếu schema đệ quy.
- Timestamp, timezone, định dạng ngày và giá trị enum không nhận diện.

Tránh chuyển đổi âm thầm từ chuỗi sang số hoặc từ số thực sang số nguyên nếu điều đó làm thay đổi ý nghĩa. Với tiền tệ, dùng biểu diễn số thập phân hoặc đơn vị nhỏ nhất được quy định, không dùng floating point thiếu kiểm soát. Từ chối payload vượt giới hạn độ sâu, kích thước hoặc thời gian parse.

Nếu API hỗ trợ JSON, XML, multipart hoặc nhiều content type, mỗi parser cần có policy rõ ràng. Không cho phép gateway và ứng dụng diễn giải cùng một request thành hai cấu trúc khác nhau. Từ chối Content-Type không hỗ trợ và xác minh charset theo hợp đồng.

## 7. Validation response và chống lộ dữ liệu

Schema response giúp kiểm tra cấu trúc dữ liệu được trả ra và phát hiện trường ngoài dự kiến. Thiết kế response DTO riêng cho từng vai trò hoặc operation. Không serialize trực tiếp database entity nếu entity chứa trường nội bộ, secret, token, flag quản trị hoặc dữ liệu không thuộc quyền người gọi.

Định nghĩa response schema cho các trạng thái thành công và lỗi. Lỗi nên có mã ổn định, thông điệp không tiết lộ stack trace, query, đường dẫn nội bộ hoặc secret. Kiểm tra response ở test hoặc runtime tùy yêu cầu; với dữ liệu nhạy cảm, có thể bổ sung policy lọc trường và kiểm tra theo role/tenant.

Response validation đặc biệt hữu ích ở ranh giới giữa service. Nếu một service bắt đầu trả thêm trường, consumer có thể vô tình lưu hoặc truyền tiếp dữ liệu nhạy cảm. Contract test giúp phát hiện thay đổi đó trước khi phát hành.

## 8. Đặt validation ở đúng lớp

Một thiết kế thường có nhiều lớp:

| Lớp | Trách nhiệm phù hợp | Giới hạn |
|---|---|---|
| API gateway | Content-Type, kích thước body, một số schema và rate limit | Không thay thế validation nghiệp vụ trong service |
| Application boundary | Validate request trước khi dùng dữ liệu | Cần thống nhất với schema và parser của gateway |
| Domain layer | Invariant và quy tắc nghiệp vụ | Không nên nhận input chưa được chuẩn hóa |
| Service-to-service client | Kiểm tra contract request/response | Cần versioning và xử lý lỗi upstream |
| CI/contract tests | Phát hiện drift và tương thích trước release | Không chứng minh mọi runtime request đều hợp lệ |

Thực hiện validation sớm trước khi ghi dữ liệu, gọi downstream hoặc thực hiện side effect. Với streaming hoặc upload lớn, xác thực header và giới hạn trước, sau đó kiểm tra từng phần theo cơ chế phù hợp. Không đọc toàn bộ body vào bộ nhớ nếu kích thước có thể lớn; dùng streaming parser và giới hạn tài nguyên.

## 9. Phản hồi lỗi validation

Khi request không hợp lệ, trả mã trạng thái và định dạng lỗi nhất quán. Có thể dùng HTTP 400 cho dữ liệu sai cú pháp hoặc không đạt schema; 415 cho media type không hỗ trợ; 413 cho body quá lớn; và 422 khi cú pháp hợp lệ nhưng nội dung không đáp ứng quy tắc xử lý theo thiết kế API. Chọn quy ước nhất quán và mô tả trong contract.

Thông báo lỗi nên chỉ ra trường hoặc quy tắc bị vi phạm ở mức đủ giúp caller sửa request. Tránh trả stack trace, đường dẫn file, tên lớp nội bộ, truy vấn database hoặc giá trị bí mật. Không phản hồi lại toàn bộ payload nếu nó có thể chứa thông tin nhạy cảm. Log nội bộ cần correlation ID và chi tiết phù hợp, có kiểm soát truy cập.

## 10. Versioning và thay đổi schema

Schema thay đổi có thể phá vỡ consumer hoặc mở rộng bề mặt tấn công. Phân loại thay đổi:

- **Thường tương thích:** thêm trường response tùy chọn có kiểm soát, nếu consumer chấp nhận trường chưa biết.
- **Có nguy cơ phá vỡ:** đổi kiểu, đổi tên, xóa trường, đổi ý nghĩa, thay enum hoặc siết validation.
- **Có tác động bảo mật:** thêm trường điều khiển, mở rộng dữ liệu response, thay đổi authorization context hoặc cho phép object rộng hơn.

Không mặc định thêm trường luôn an toàn. Với request, thêm trường mới có thể tạo đường mass assignment nếu binder tự động ánh xạ. Với response, thêm trường có thể tiết lộ thông tin hoặc làm consumer ghi dữ liệu nhạy cảm. Dùng versioning, contract test và kế hoạch deprecation; theo dõi consumer trước khi loại bỏ schema cũ.

Quản lý schema như mã nguồn: review thay đổi, kiểm tra diff, gắn version và lưu bằng chứng. Nếu dùng schema registry, kiểm soát quyền publish và quy tắc compatibility. Chặn phát hành khi schema mới vi phạm policy hoặc không tương thích với consumer quan trọng.

## 11. Kế hoạch kiểm thử schema

Kiểm thử gồm dữ liệu hợp lệ, không hợp lệ và giá trị biên. Ma trận gợi ý:

| Mã | Tình huống | Kết quả mong đợi |
|---|---|---|
| S01 | Request hợp lệ với mọi trường bắt buộc | Được xử lý theo nghiệp vụ |
| S02 | Thiếu trường bắt buộc | Bị từ chối với lỗi validation rõ ràng |
| S03 | Sai kiểu dữ liệu | Bị từ chối; không tự ép kiểu gây thay đổi ý nghĩa |
| S04 | Trường không được khai báo | Bị từ chối hoặc bỏ qua theo policy đã định; không bind vào model |
| S05 | Chuỗi vượt maxLength | Bị từ chối trước khi lưu hoặc xử lý |
| S06 | Số nằm ngoài min/max | Bị từ chối |
| S07 | Giá trị null khi schema không cho phép | Bị từ chối |
| S08 | Object lồng sâu hoặc mảng quá lớn | Bị chặn theo giới hạn tài nguyên |
| S09 | Content-Type không hỗ trợ | Trả lỗi media type phù hợp |
| S10 | Trường nhạy cảm như role/owner được gửi từ client | Không được gán vào model hoặc thay đổi quyền |
| S11 | Response có trường ngoài schema | Test phát hiện; trường nhạy cảm không được phát ra |
| S12 | Schema mới thay đổi kiểu hoặc enum | Contract test phát hiện incompatibility |

Bổ sung property-based testing hoặc fuzzing có giới hạn để tạo nhiều biến thể dữ liệu quanh schema. Đặt giới hạn thời gian, kích thước và số trường hợp; chạy trong môi trường kiểm thử. Tạo regression test cho mọi lỗi đã phát hiện.

## 12. Ví dụ: API cập nhật hồ sơ người dùng

Một API nhận object cập nhật hồ sơ với các trường `displayName`, `phone` và `notificationPreference`. Phiên bản cũ bind trực tiếp toàn bộ JSON vào entity người dùng. Trong quá trình review, nhóm phát hiện entity còn có `role`, `tenantId` và `accountStatus`.

Nhóm tạo request DTO chỉ chứa ba trường được phép, đặt giới hạn độ dài và enum cho notification preference, từ chối trường không biết và kiểm tra quyền truy cập object theo tenant. Domain layer xác minh số điện thoại theo quy tắc nghiệp vụ. Response DTO chỉ trả display name, phone đã được phép hiển thị và trạng thái preference. Contract test xác nhận caller không thể thay đổi role hoặc tenant, kể cả khi gửi các trường đó trong object lồng nhau.

Sau triển khai, nhóm kiểm tra log validation, response schema và các client cũ. Nếu client cần trường mới, thay đổi được phát hành theo version và review quyền dữ liệu trước khi mở rộng contract.

## 13. Lỗi thường gặp

- **Chỉ validate ở client:** request trực tiếp có thể bỏ qua kiểm tra. Validate ở server trước khi xử lý.
- **Schema quá rộng:** object nhận mọi thuộc tính và tăng nguy cơ mass assignment. Dùng allowlist và DTO riêng.
- **Chỉ kiểm tra kiểu:** bỏ qua độ dài, range, enum, depth và số phần tử. Đặt giới hạn tài nguyên.
- **Nhầm schema với authorization:** dữ liệu đúng định dạng vẫn có thể truy cập sai object. Kiểm tra quyền riêng.
- **Không kiểm tra response:** service có thể vô tình trả trường nội bộ. Dùng response DTO và contract test.
- **Parser không nhất quán:** gateway và ứng dụng hiểu payload khác nhau. Chuẩn hóa parser và content type.
- **Bật additionalProperties quá rộng:** trường lạ có thể đi vào model. Từ chối hoặc bỏ qua theo policy rõ ràng.
- **Thay đổi schema không có version:** consumer cũ lỗi hoặc hành vi bị đổi âm thầm. Dùng compatibility check và deprecation.
- **Lỗi trả quá nhiều chi tiết:** có thể lộ cấu trúc nội bộ. Dùng thông báo ổn định và log nội bộ có kiểm soát.

## 14. Checklist API schema validation

- [ ] Có schema riêng cho request và response của từng operation.
- [ ] Quy định type, required, nullability, format, enum và giới hạn.
- [ ] Đóng object hoặc allowlist trường được phép theo policy.
- [ ] Dùng DTO riêng và ngăn mass assignment trường nhạy cảm.
- [ ] Giới hạn body size, array length, object depth và thời gian parse.
- [ ] Thống nhất parser, Content-Type và quy tắc chuyển đổi kiểu.
- [ ] Validate ở server trước khi thực hiện side effect.
- [ ] Kiểm tra business rule và authorization riêng với schema.
- [ ] Xác minh response không chứa trường ngoài quyền hoặc ngoài contract.
- [ ] Có versioning, compatibility test và kế hoạch deprecation.
- [ ] Có test dữ liệu hợp lệ, sai kiểu, biên, trường lạ và trường nhạy cảm.
- [ ] Lưu schema version, kết quả test, owner và bằng chứng phát hành.

## Kết luận

API schema validation tạo hợp đồng dữ liệu có thể thực thi và giảm rủi ro từ request không hợp lệ, trường ngoài dự kiến, parser không nhất quán và response dư thừa. Thiết kế tốt cần schema tối thiểu, giới hạn rõ, DTO tách biệt, kiểm tra ở server, response contract và versioning có kiểm soát. Kết hợp schema với business validation, authorization và kiểm thử tương thích giúp API giữ được hành vi an toàn khi hệ thống thay đổi.
