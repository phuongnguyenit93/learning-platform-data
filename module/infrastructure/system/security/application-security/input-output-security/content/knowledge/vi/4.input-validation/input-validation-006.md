# Thông báo lỗi an toàn và hữu ích

Thông báo lỗi là một phần của giao diện và cũng là một ranh giới bảo mật. Khi dữ liệu đầu vào không hợp lệ, người dùng cần biết điều gì cần sửa để tiếp tục. Đồng thời, phản hồi không được tiết lộ cấu trúc nội bộ, dữ liệu của người khác, quy tắc chống gian lận hoặc thông tin giúp kẻ tấn công dò tìm hệ thống.

Một thiết kế tốt tách biệt thông tin dành cho người dùng với thông tin chẩn đoán dành cho đội vận hành. Người dùng nhận được thông điệp rõ ràng, ổn định và có thể hành động. Hệ thống ghi lại mã lỗi, ngữ cảnh kỹ thuật cần thiết và mã tương quan để điều tra, với dữ liệu nhạy cảm đã được loại bỏ hoặc che giấu.

Bài học này thuộc phạm vi bảo vệ dữ liệu đầu vào và đầu ra của ứng dụng. Trọng tâm là cách chuyển kết quả validation thành lỗi an toàn, nhất quán và hữu ích trong giao diện lẫn API.

## Kết quả cần đạt

Sau bài học, người phát triển có thể:

- Phân biệt lỗi cú pháp, lỗi schema, lỗi nghiệp vụ, lỗi xác thực, lỗi phân quyền và lỗi hệ thống.
- Thiết kế thông báo giúp người dùng sửa dữ liệu mà không tiết lộ thông tin nội bộ.
- Xây dựng hợp đồng lỗi API có mã ổn định, thông điệp phù hợp và mã tương quan.
- Ngăn rò rỉ dữ liệu qua lỗi đăng nhập, khôi phục tài khoản, kiểm tra quyền và các thao tác nhạy cảm.
- Hiển thị và ghi log thông báo lỗi an toàn theo đúng ngữ cảnh HTML, JSON và log.
- Kiểm thử nội dung lỗi, mã HTTP, quyền truy cập và dữ liệu chẩn đoán.

## 1. Vì sao thông báo lỗi cần được thiết kế

Thông báo lỗi có hai nhiệm vụ:

1. **Hỗ trợ người dùng:** giải thích điều gì đã xảy ra, trường nào cần chú ý và bước tiếp theo nên làm gì.
2. **Bảo vệ hệ thống:** giới hạn thông tin được tiết lộ, tránh phản chiếu dữ liệu độc hại và không tạo kênh dò tìm tài khoản, tài nguyên hoặc cấu hình nội bộ.

Thông báo quá chung chung như “Dữ liệu không hợp lệ” khiến người dùng phải đoán và dễ gửi lại nhiều lần. Ngược lại, thông báo lấy nguyên exception từ database, parser hoặc framework có thể tiết lộ tên bảng, đường dẫn, câu truy vấn, phiên bản thư viện, token hay dữ liệu của người khác.

Hãy thiết kế hai luồng thông tin riêng:

- **Phản hồi công khai:** nội dung đã được chọn lọc, có thể hiển thị cho người dùng hoặc client API.
- **Chẩn đoán nội bộ:** mã lỗi nội bộ, stack trace khi cần, loại exception, dịch vụ liên quan và correlation ID; chỉ người có quyền mới được truy cập.

~~~mermaid
flowchart TD
    A["Dữ liệu đầu vào"] --> B["Parser và validator"]
    B --> C{"Kết quả"}
    C -->|"Hợp lệ"| D["Xử lý nghiệp vụ"]
    C -->|"Không hợp lệ"| E["Mã lỗi và field đã biết"]
    D --> F["Kết quả công khai"]
    E --> G["Ánh xạ sang thông báo công khai"]
    G --> H["Response an toàn"]
    E --> I["Sự kiện chẩn đoán đã lọc"]
    D -->|"Exception bất ngờ"| J["Bộ xử lý lỗi tại boundary"]
    J --> K["Thông báo lỗi chung"]
    J --> L["Log nội bộ có kiểm soát"]
~~~

Không để parser, ORM, thư viện xác thực hoặc dịch vụ bên ngoài tự quyết định nội dung trả cho client. Ứng dụng cần có một lớp ánh xạ lỗi tại ranh giới HTTP, RPC hoặc giao diện để kiểm soát thông tin đi ra.

## 2. Phân loại lỗi trước khi viết thông báo

Không phải mọi lỗi đều nên được diễn đạt giống nhau. Phân loại giúp chọn thông điệp, mã HTTP và mức chi tiết phù hợp.

| Nhóm lỗi | Ví dụ | Thông tin phù hợp cho người dùng |
|---|---|---|
| Cú pháp hoặc định dạng | JSON sai cú pháp, ngày không đọc được | Định dạng được chấp nhận và vị trí trường nếu an toàn |
| Schema hoặc validation | Thiếu trường bắt buộc, số lượng ngoài giới hạn | Trường cần sửa và quy tắc dễ hiểu |
| Quy tắc nghiệp vụ | Không thể chuyển trạng thái đơn hàng | Hành động tiếp theo hoặc lý do ở mức nghiệp vụ được phép công khai |
| Xác thực | Chưa đăng nhập, thông tin đăng nhập không đúng | Hướng dẫn đăng nhập hoặc thử lại an toàn |
| Phân quyền | Không có quyền thực hiện thao tác | Thông báo ngắn, không tiết lộ tài nguyên hoặc quyền của người khác |
| Xung đột trạng thái | Dữ liệu đã được cập nhật ở nơi khác | Làm mới dữ liệu hoặc tải lại trước khi thử |
| Giới hạn tài nguyên | Request quá lớn, gửi quá nhanh | Giới hạn hoặc thời điểm có thể thử lại nếu chính sách cho phép |
| Lỗi hệ thống | Database timeout, dịch vụ phụ thuộc không sẵn sàng | Thông báo tạm thời và mã yêu cầu để hỗ trợ |

Một số quy tắc quan trọng:

- Lỗi validation thường là lỗi 4xx do request không đáp ứng hợp đồng. Lỗi lập trình hoặc hạ tầng bất ngờ phải được xử lý như lỗi server, không được giả thành lỗi nhập liệu.
- Không trả thông báo kỹ thuật của exception chỉ vì nó xảy ra trong một request do người dùng gửi.
- Không biến lỗi phân quyền thành lỗi validation. Người dùng có thể nhập dữ liệu đúng nhưng vẫn không có quyền thực hiện thao tác.
- Không tiết lộ quy tắc nghiệp vụ nhạy cảm nếu thông tin đó có thể giúp né kiểm soát, gian lận hoặc dò tìm dữ liệu.
- Phân loại lỗi ở server dựa trên trạng thái thực tế; không tin mã lỗi do client gửi lên.

## 3. Viết thông báo validation rõ ràng và có thể hành động

Một thông báo hữu ích thường trả lời ba câu hỏi:

1. Trường hoặc thao tác nào có vấn đề?
2. Người dùng cần sửa điều gì?
3. Có thể làm gì tiếp theo?

Ví dụ:

| Thông báo kém hữu ích | Thông báo tốt hơn |
|---|---|
| Dữ liệu lỗi | Nhập địa chỉ email theo định dạng tên@miền |
| Invalid value | Số lượng phải là số nguyên từ 1 đến 20 |
| Request failed | Chọn một ngày không nằm trong quá khứ |
| Error code 1042 | Tệp tải lên vượt quá giới hạn dung lượng cho phép |
| Sai dữ liệu | Ngày kết thúc phải bằng hoặc sau ngày bắt đầu |

Thông báo tốt mô tả quy tắc ở mức người dùng có thể sửa. Không cần tiết lộ cách validator được cài đặt, regex nội bộ, tên bảng hoặc cấu trúc của hệ thống.

### 3.1 Dùng từ ngữ cụ thể và trung lập

- Nêu tên trường bằng nhãn giao diện quen thuộc, ví dụ “Địa chỉ email” thay vì user.email.
- Dùng câu ngắn, chủ động và tránh đổ lỗi. “Hãy nhập số điện thoại hợp lệ” tốt hơn “Bạn đã nhập sai”.
- Nếu có giới hạn, nêu đơn vị và khoảng giá trị rõ ràng: “Tệp phải nhỏ hơn 10 MB”.
- Với ngày giờ, nói rõ múi giờ hoặc quy tắc nếu điều đó ảnh hưởng kết quả.
- Tránh chỉ đưa mã như E_VALIDATION_003 cho người dùng. Mã máy có thể đi kèm để client xử lý, nhưng cần có thông điệp dễ hiểu.
- Không dùng câu khẳng định rằng một hành động đã thành công nếu server chưa xác nhận kết quả.

### 3.2 Chỉ cung cấp quy tắc cần thiết

Thông tin về giới hạn độ dài, định dạng, danh sách lựa chọn hoặc trường bắt buộc thường giúp người dùng hoàn tất biểu mẫu. Tuy nhiên, mức chi tiết phải phù hợp với rủi ro.

Ví dụ:

- Có thể nói “Mật khẩu chưa đáp ứng yêu cầu bảo mật” và hiển thị các tiêu chí được phép công khai.
- Không nên tiết lộ một quy tắc chống gian lận nội bộ hoặc ngưỡng phát hiện hành vi bất thường.
- Với biểu mẫu công khai, có thể liệt kê các trường bắt buộc đã biết từ schema.
- Với thao tác nhạy cảm, thông báo có thể cần chung hơn để tránh xác nhận một tài khoản hoặc tài nguyên có tồn tại.

### 3.3 Không phản chiếu nguyên giá trị đầu vào

Không đưa giá trị do người dùng hoặc hệ thống ngoài gửi vào thông báo lỗi nếu không cần thiết. Giá trị có thể chứa:

- HTML hoặc JavaScript nhằm khai thác XSS.
- Chuỗi dài để làm tràn giao diện hoặc log.
- Ký tự xuống dòng để giả mạo log.
- Token, email, số định danh hoặc dữ liệu cá nhân.
- Nội dung nhạy cảm mà người dùng không được phép nhìn thấy.

Thay vì trả “Email abc... không hợp lệ”, hãy trả “Địa chỉ email không đúng định dạng”. Nếu cần chỉ ra trường, dùng tên trường được định nghĩa trong schema server, không lấy tên tùy ý từ payload làm nhãn.

Nếu sản phẩm có lý do chính đáng để hiển thị lại một phần dữ liệu, chỉ hiển thị giá trị đã giới hạn độ dài, đã loại bỏ dữ liệu nhạy cảm và được encode ở sink tương ứng. Không dùng thao tác này cho mật khẩu, token, mã xác thực hoặc dữ liệu bí mật.

## 4. Thiết kế hợp đồng lỗi cho API

API cần một cấu trúc lỗi nhất quán để client có thể xử lý bằng máy và người dùng có thể hiểu. Không để mỗi endpoint tự trả một định dạng tùy ý.

Một response có thể dùng Problem Details theo RFC 9457, với các trường chuẩn như type, title, status, detail, instance, và các trường mở rộng cho mã lỗi, lỗi theo field và mã tương quan. Ví dụ:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store
~~~

~~~json
{
  "type": "https://api.example.test/problems/validation",
  "title": "Dữ liệu chưa hợp lệ",
  "status": 422,
  "detail": "Kiểm tra các trường được đánh dấu rồi gửi lại.",
  "code": "validation_failed",
  "errors": [
    {
      "field": "email",
      "code": "invalid_format",
      "message": "Nhập địa chỉ email theo định dạng tên@miền."
    },
    {
      "field": "quantity",
      "code": "out_of_range",
      "message": "Số lượng phải từ 1 đến 20."
    }
  ],
  "requestId": "req_7f31c2"
}
~~~

Đây là ví dụ hợp đồng minh họa. API thực tế cần thống nhất trường nào là bắt buộc, cách đặt mã, cách biểu diễn field path và chính sách tương thích phiên bản.

### 4.1 Tách mã máy khỏi thông điệp hiển thị

Một mã lỗi ổn định cho phép client xử lý mà không phải phân tích câu văn:

- validation_failed: một hoặc nhiều trường không đáp ứng quy tắc.
- invalid_format: định dạng của trường không đúng.
- out_of_range: giá trị nằm ngoài giới hạn.
- resource_conflict: thao tác xung đột với trạng thái hiện tại.
- request_too_large: request vượt giới hạn.
- temporarily_unavailable: dịch vụ tạm thời không thể xử lý.

Mã lỗi nên ổn định qua các lần thay đổi câu chữ hoặc dịch thuật. Không dùng nội dung thông báo đã dịch làm logic điều khiển. Không tái sử dụng một mã cho nhiều nguyên nhân có cách xử lý khác nhau.

### 4.2 Chọn HTTP status theo ý nghĩa

| Status | Trường hợp thường gặp | Lưu ý |
|---|---|---|
| 400 Bad Request | Request sai cú pháp hoặc không thể phân tích | Có thể dùng cho JSON malformed |
| 401 Unauthorized | Thiếu hoặc không có thông tin xác thực hợp lệ | Thường cần challenge theo cơ chế xác thực |
| 403 Forbidden | Đã nhận diện caller nhưng không cho phép thao tác | Cân nhắc 404 nếu cần che giấu sự tồn tại của tài nguyên |
| 404 Not Found | Tài nguyên không tồn tại hoặc được cố ý che giấu | Không xác nhận tài nguyên của tenant khác |
| 409 Conflict | Xung đột với trạng thái hiện tại | Ví dụ phiên bản dữ liệu đã thay đổi |
| 413 Content Too Large | Nội dung request vượt giới hạn | Không cần phản chiếu body |
| 415 Unsupported Media Type | Content-Type không được hỗ trợ | Nêu loại nội dung được chấp nhận nếu phù hợp |
| 422 Unprocessable Content | Cú pháp request hợp lệ nhưng nội dung không đáp ứng quy tắc | Phù hợp cho nhiều lỗi validation |
| 429 Too Many Requests | Vượt giới hạn tần suất | Có thể trả Retry-After theo chính sách |
| 500 Internal Server Error | Lỗi server không dự kiến | Thông báo công khai phải chung |
| 503 Service Unavailable | Dịch vụ tạm thời không sẵn sàng | Có thể cung cấp Retry-After nếu biết |

Đây là hướng dẫn lựa chọn phổ biến, không phải yêu cầu mọi API phải dùng cùng một status cho mọi trường hợp. Quan trọng là hợp đồng nhất quán, tài liệu rõ và không dùng 2xx cho một thao tác thất bại.

### 4.3 Giới hạn chi tiết trong response

- Chỉ trả field name thuộc schema công khai. Không đưa tên thuộc tính tùy ý do client gửi vào response.
- Giới hạn số lỗi được trả về. Ví dụ, hiển thị tối đa một số lỗi đầu tiên và có một thông báo tổng quát nếu còn lỗi khác.
- Không trả raw input, raw body, stack trace, SQL, tên bảng, tên máy chủ, đường dẫn hệ thống hoặc cấu hình.
- Không đưa secret, token, cookie, chữ ký hoặc dữ liệu cá nhân vào detail, instance hay requestId.
- Không để response lỗi bị cache ngoài ý muốn nếu nó chứa dữ liệu theo người dùng hoặc trạng thái nhạy cảm.
- Dùng JSON serializer chuẩn. Không tự nối chuỗi JSON từ thông báo hoặc giá trị đầu vào.

## 5. Tránh rò rỉ thông tin qua lỗi xác thực và phân quyền

Một thông báo quá chi tiết có thể trở thành công cụ dò tìm tài khoản, tài nguyên hoặc quyền truy cập.

### 5.1 Đăng nhập và khôi phục tài khoản

Nếu màn hình đăng nhập trả:

- “Không tìm thấy email này” khi tài khoản không tồn tại.
- “Mật khẩu sai” khi tài khoản tồn tại nhưng mật khẩu không đúng.

Kẻ tấn công có thể kiểm tra danh sách email để xác định tài khoản đang hoạt động. Với luồng đăng nhập công khai, nên dùng phản hồi chung như “Thông tin đăng nhập không hợp lệ”. Có thể ghi nhận nguyên nhân cụ thể trong log nội bộ có kiểm soát.

Tương tự, với yêu cầu khôi phục mật khẩu, thông báo công khai nên tránh xác nhận email có tồn tại. Một câu như “Nếu tài khoản phù hợp tồn tại, hướng dẫn khôi phục sẽ được gửi” giảm khả năng dò tài khoản. Luồng gửi email phải có rate limit và chống lạm dụng.

### 5.2 Tài nguyên và tenant

Trong hệ thống đa tenant, lỗi có thể tiết lộ một bản ghi của tenant khác tồn tại hay không. Nếu chính sách yêu cầu che giấu, cùng một phản hồi công khai nên được dùng cho cả trường hợp không tồn tại và trường hợp caller không được phép biết tài nguyên.

Không trả lỗi như “Đơn hàng 123 thuộc công ty ABC” cho một caller không có quyền. Kiểm tra quyền phải diễn ra trên server, dựa vào danh tính đã xác thực và tenant context đáng tin cậy. Không dùng tenant ID trong body làm bằng chứng về quyền.

### 5.3 Thông báo lỗi và kênh phụ

Ngoài nội dung, khác biệt về thời gian xử lý, status code, kích thước response hoặc hành vi retry cũng có thể tiết lộ thông tin.

- Với thao tác nhạy cảm, giữ phản hồi công khai nhất quán giữa các nhánh mà người ngoài không được phân biệt.
- Tránh truy vấn hoặc gửi email khác biệt rõ rệt theo việc tài khoản có tồn tại hay không.
- Rate limit và theo dõi hành vi dò tìm.
- Không dựa vào thông báo chung để thay thế kiểm soát truy cập hoặc chống brute force.

Không cần làm mọi lỗi có thời gian phản hồi giống hệt nhau. Hãy đánh giá kênh phụ theo mức nhạy cảm của thao tác và khả năng khai thác thực tế.

## 6. Xử lý lỗi trong ứng dụng mà không lộ exception

Lớp xử lý lỗi tại boundary cần chuyển lỗi nội bộ thành một kiểu lỗi công khai đã được cho phép. Chỉ các lỗi dự kiến mới được ánh xạ thành thông điệp cụ thể. Exception chưa biết phải trở thành lỗi chung.

Ví dụ TypeScript dưới đây minh họa cách dùng mã lỗi đã định nghĩa thay vì trả trực tiếp nội dung exception:

~~~ts
type PublicField = "email" | "quantity";
type PublicCode = "required" | "invalid_format" | "out_of_range";

const messages = {
  email: {
    required: "Nhập địa chỉ email.",
    invalid_format: "Nhập địa chỉ email theo định dạng tên@miền.",
    out_of_range: "Địa chỉ email quá dài."
  },
  quantity: {
    required: "Nhập số lượng.",
    invalid_format: "Số lượng phải là số nguyên.",
    out_of_range: "Số lượng phải từ 1 đến 20."
  }
} as const;

function publicIssue(
  field: PublicField,
  code: PublicCode
) {
  return {
    field,
    code,
    message: messages[field][code]
  };
}

function toPublicError(error: unknown, requestId: string) {
  if (isKnownValidationError(error)) {
    const errors = error.issues
      .map((issue) => mapToAllowedPublicIssue(issue))
      .filter((issue) => issue !== undefined)
      .slice(0, 10);

    return {
      status: 422,
      body: {
        code: "validation_failed",
        detail: "Kiểm tra các trường được đánh dấu rồi gửi lại.",
        errors,
        requestId
      }
    };
  }

  // Ghi chẩn đoán nội bộ đã lọc; không đưa error.message ra response.
  logInternalFailure({ requestId, error });

  return {
    status: 500,
    body: {
      code: "internal_error",
      detail: "Đã xảy ra lỗi khi xử lý yêu cầu. Hãy thử lại sau.",
      requestId
    }
  };
}
~~~

Các hàm isKnownValidationError, mapToAllowedPublicIssue và logInternalFailure là phần triển khai của ứng dụng. Chúng phải kiểm tra kiểu lỗi thực tế, ánh xạ field từ schema đã biết và loại bỏ dữ liệu nhạy cảm. Không ép kiểu một exception bất kỳ thành validation error chỉ để tránh trả status 500.

### 6.1 Giữ nguyên nhân gốc ở phía server

Để điều tra, log nội bộ có thể lưu:

- Mã lỗi nội bộ và loại exception.
- Request ID hoặc correlation ID.
- Endpoint, phiên bản ứng dụng và dịch vụ phụ thuộc.
- Thời điểm, thời lượng và trạng thái xử lý.
- Field hoặc quy tắc validation bị vi phạm, nếu không chứa dữ liệu nhạy cảm.

Không mặc định lưu toàn bộ request body. Nếu cần lưu một phần để điều tra, phải có mục đích, giới hạn truy cập, thời hạn lưu giữ, mã hóa và chính sách redact. Stack trace chỉ dành cho môi trường và người có quyền phù hợp; không trả cho client.

### 6.2 Không che giấu lỗi lập trình bằng thông báo validation

Một lỗi null reference, lỗi truy vấn hoặc lỗi cấu hình không phải là “dữ liệu người dùng không hợp lệ”. Nếu mọi exception đều bị bắt và trả 400, đội vận hành sẽ mất tín hiệu về sự cố thật và client có thể tiếp tục retry sai cách.

Hãy chỉ bắt những lỗi dự kiến tại nơi có đủ ngữ cảnh để xử lý. Với lỗi không dự kiến, ghi nhận một lần tại boundary, trả thông báo chung và cho hệ thống giám sát biết đó là lỗi server.

## 7. Hiển thị lỗi an toàn trong giao diện

Ngay cả khi thông báo do server tạo ra, nội dung có thể chứa tên field hoặc dữ liệu từ nguồn ngoài. Giao diện vẫn phải hiển thị theo đúng ngữ cảnh.

### 7.1 HTML và DOM

- Dùng cơ chế binding/template tự escape để hiển thị thông báo như văn bản.
- Tránh đưa thông báo vào innerHTML, thuộc tính event hoặc đoạn script.
- Không xây HTML bằng cách nối chuỗi với giá trị đầu vào.
- Nếu phải hiển thị nội dung HTML có định dạng, chỉ dùng sanitizer allowlist được duy trì và giới hạn sink được phép.

Ví dụ:

~~~tsx
// Render thông báo như text; framework thực hiện escaping.
<p role="alert">{error.message}</p>

// Không an toàn: nội dung lỗi bị diễn giải như HTML.
errorContainer.innerHTML = error.message;
~~~

### 7.2 JavaScript, URL và JSON

- Đưa thông tin lỗi vào JavaScript bằng data binding hoặc JSON serialization; không nối chuỗi vào mã nguồn.
- Khi xây URL cho trang lỗi hoặc liên kết trợ giúp, encode từng path segment/query parameter và kiểm tra scheme, host.
- API response dùng JSON serializer chuẩn. Serialization giữ cấu trúc JSON nhưng không thay thế validation hoặc output encoding khi client đưa nội dung đó vào HTML.
- Không đặt thông báo chứa dữ liệu nhạy cảm trong URL query string vì URL có thể xuất hiện trong history, access log, analytics hoặc referrer.

### 7.3 Trải nghiệm và khả năng truy cập

- Gắn lỗi với đúng trường và hiển thị cả thông báo tổng quan khi có nhiều lỗi.
- Đặt focus hợp lý vào trường lỗi đầu tiên hoặc vùng tổng hợp lỗi sau khi submit.
- Dùng thuộc tính hỗ trợ trình đọc màn hình như aria-invalid, aria-describedby và vùng thông báo phù hợp.
- Không chỉ dùng màu sắc để báo lỗi; thêm biểu tượng hoặc nội dung văn bản.
- Giữ lại dữ liệu hợp lệ người dùng đã nhập nếu chính sách cho phép. Không giữ mật khẩu, mã OTP hoặc dữ liệu bí mật sau lỗi.
- Không xóa toàn bộ biểu mẫu khi chỉ một trường sai.
- Khi lỗi do phiên bản dữ liệu đã thay đổi, hướng dẫn tải lại hoặc xem dữ liệu mới thay vì yêu cầu nhập lại toàn bộ.
- Không đưa thông báo nhạy cảm vào thông báo trình duyệt hoặc notification trên màn hình khóa.

## 8. Ghi log lỗi mà không tạo thêm lỗ hổng

Log giúp phát hiện lỗi và điều tra sự cố, nhưng cũng là đầu ra của dữ liệu không tin cậy.

- Dùng structured logging, ghi giá trị vào field riêng thay vì nối thành một dòng tự do.
- Không log mật khẩu, access token, API key, cookie, mã OTP, chữ ký webhook hoặc dữ liệu thanh toán đầy đủ.
- Redact theo schema trước khi ghi log; không chỉ dựa vào regex trên chuỗi đã serialize.
- Giới hạn độ dài field. Loại bỏ hoặc encode CR, LF và control character để ngăn log forging.
- Không ghi nguyên raw input, query string hoặc response từ dịch vụ ngoài khi không cần thiết.
- Dùng request ID để liên kết response công khai với log nội bộ; request ID không được chứa secret hoặc thông tin nhận dạng nhạy cảm.
- Giới hạn quyền đọc log, đặt retention phù hợp và bảo vệ hệ thống export log.
- Không dùng nội dung lỗi tự do làm metric label. Dùng mã lỗi và tập nhãn có giới hạn để tránh cardinality tăng không kiểm soát.

Ví dụ log có cấu trúc:

~~~ts
logger.warn("input_validation_failed", {
  requestId,
  route: "POST /profile",
  errorCode: "validation_failed",
  invalidFields: ["email", "quantity"]
});
~~~

Ví dụ này ghi tên field đã biết và mã lỗi, không ghi giá trị người dùng đã nhập. Nếu tên field được lấy từ schema động, cần ánh xạ sang danh sách field được phép trước khi log.

## 9. Giới hạn số lỗi và tránh làm quá tải hệ thống

Một request có thể chứa hàng nghìn field hoặc cấu trúc lồng nhau rất sâu. Trả toàn bộ lỗi có thể làm tăng CPU, bộ nhớ, kích thước response và chi phí xử lý phía client.

- Giới hạn kích thước request trước khi parse.
- Giới hạn độ sâu, số phần tử và thời gian validation.
- Chỉ trả một số lỗi đầu tiên hoặc một số lỗi theo field; kèm thông báo tổng hợp nếu còn lỗi.
- Không chạy các truy vấn database đắt tiền cho từng lỗi validation. Tách kiểm tra hình dạng dữ liệu khỏi kiểm tra nghiệp vụ cần truy cập tài nguyên.
- Rate limit các endpoint dễ bị lạm dụng.
- Tránh trả lại toàn bộ payload trong một response lỗi.
- Với bulk import, trả kết quả theo từng dòng bằng mã lỗi giới hạn, phân trang hoặc tệp kết quả có quyền truy cập riêng; không để một dòng lỗi làm lộ dữ liệu của dòng khác.

Nếu cần kiểm tra giá trị có tồn tại trong hệ thống, cân nhắc chi phí và quyền truy cập. Không biến validation thành một API dò tìm tài khoản, email, mã đơn hàng hoặc tài nguyên.

## 10. Kiểm thử thông báo lỗi

Kiểm thử phải xác nhận cả nội dung công khai lẫn dữ liệu nội bộ được ghi lại.

### 10.1 Kiểm thử hợp đồng API

- Status code đúng với loại lỗi.
- Content-Type đúng và JSON parse được.
- Các trường lỗi ổn định, có mã máy và thông điệp theo ngôn ngữ được hỗ trợ.
- Client có thể xử lý mã lỗi mà không phân tích câu chữ.
- Số lượng lỗi được giới hạn.
- Không có stack trace, SQL, đường dẫn hệ thống, hostname nội bộ hoặc secret trong response.
- Response lỗi không chứa raw input ngoài các trường được phép.

### 10.2 Kiểm thử bảo mật

Thử các giá trị đầu vào như:

- Chuỗi chứa thẻ HTML, event handler hoặc payload XSS.
- Chuỗi có dấu nháy, dấu ngoặc, dấu phân cách và ký tự Unicode bất thường.
- Chuỗi rất dài hoặc có nhiều dòng.
- Tên field lạ, field lồng sâu và key không thuộc schema.
- Token, mật khẩu giả lập hoặc dữ liệu nhạy cảm đặt trong các trường sai định dạng.
- Request xác định tài khoản không tồn tại, tài khoản tồn tại và tài khoản thuộc tenant khác.

Xác nhận rằng response không phản chiếu payload nguy hiểm, UI hiển thị như text, log không chứa secret và các nhánh nhạy cảm không tiết lộ thông tin vượt quá chính sách.

### 10.3 Kiểm thử vận hành và trải nghiệm

- Thông điệp dịch đúng, không chứa mã nội bộ hoặc câu văn khó hiểu.
- Lỗi được gắn đúng field và có thể truy cập bằng bàn phím/trình đọc màn hình.
- Người dùng biết bước tiếp theo cần làm.
- Request ID xuất hiện trong response và log theo cùng một định dạng.
- Lỗi server bất ngờ tạo alert hoặc telemetry phù hợp, không bị phân loại nhầm thành lỗi validation.
- Retry hoặc gửi lại biểu mẫu không gây side effect trùng lặp.

## 11. Checklist trước khi phát hành

- [ ] Lỗi validation, nghiệp vụ, xác thực, phân quyền và hệ thống được phân loại riêng.
- [ ] Thông báo nêu rõ điều người dùng cần sửa ở mức được phép công khai.
- [ ] Mã lỗi máy ổn định và tách khỏi thông điệp đã dịch.
- [ ] Field name trong response được ánh xạ từ schema công khai.
- [ ] Không phản chiếu raw input, token, mật khẩu hoặc dữ liệu nhạy cảm.
- [ ] Login và khôi phục tài khoản không tiết lộ sự tồn tại của tài khoản.
- [ ] Lỗi phân quyền không tiết lộ tài nguyên hoặc tenant ngoài phạm vi caller.
- [ ] HTTP status và Content-Type phù hợp với hợp đồng API.
- [ ] Exception bất ngờ trả thông báo chung; chẩn đoán chỉ nằm trong log có kiểm soát.
- [ ] Response JSON được serialize chuẩn; UI hiển thị thông báo như text.
- [ ] Log có cấu trúc, redact secret, giới hạn độ dài và xử lý control character.
- [ ] Số lỗi, kích thước request và chi phí validation có giới hạn.
- [ ] Có kiểm thử cho XSS, log forging, dò tài khoản, dữ liệu quá dài và truy cập chéo tenant.
- [ ] Thông báo dễ hiểu, có thể truy cập và có hướng dẫn bước tiếp theo.

## Kết luận

Thông báo lỗi an toàn cần đủ cụ thể để người dùng sửa vấn đề và đủ giới hạn để không tiết lộ dữ liệu hoặc cấu trúc nội bộ. Hãy phân loại lỗi trước, ánh xạ sang mã và thông điệp công khai ổn định, chỉ dùng field đã biết, không phản chiếu dữ liệu thô và xử lý exception bất ngờ bằng phản hồi chung. UI phải render thông báo theo đúng ngữ cảnh; log phải có cấu trúc, redact và được kiểm soát quyền truy cập. Khi hai luồng công khai và nội bộ được thiết kế riêng, ứng dụng vừa dễ sử dụng vừa giữ được ranh giới bảo mật.
