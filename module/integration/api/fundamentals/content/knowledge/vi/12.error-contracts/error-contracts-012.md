# Hướng dẫn phía gọi xử lý mã lỗi mới và lỗi không nhận diện được

Một API đang hoạt động sẽ thay đổi theo thời gian. Server có thể bổ sung quy tắc kiểm tra, trả mã lỗi nghiệp vụ mới hoặc sử dụng mã HTTP mà phiên bản client cũ chưa từng gặp. Nếu phía gọi chỉ chấp nhận một danh sách mã lỗi cố định, một thay đổi nhỏ trên server có thể khiến chương trình dừng, hiển thị thông báo sai hoặc lặp lại thao tác gây tác dụng phụ.

Trong chương **Thiết kế lỗi như một phần của hợp đồng** của module **INTEGRATION_API_FUNDAMENTALS**, mục tiêu là thiết kế API như một hợp đồng giao tiếp ổn định giữa các hệ thống. Bài này tập trung vào **khả năng thích ứng của phía gọi (client/consumer)** khi gặp mã lỗi mới hoặc không nhận diện được: cách hiểu HTTP status và mã lỗi nghiệp vụ, quyết định khi nào được retry, xử lý payload không mong đợi và công bố chính sách tương thích.

## 1. Vì sao client phải chuẩn bị cho lỗi chưa biết?

Giả sử một ứng dụng gọi API để xác nhận đơn hàng. Ban đầu API trả:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/invalid-order",
  "title": "Order cannot be confirmed",
  "status": 422,
  "code": "ORDER_ADDRESS_REQUIRED",
  "detail": "Đơn hàng chưa có địa chỉ giao hàng."
}
~~~

Client đã lập trình để nhận diện **ORDER_ADDRESS_REQUIRED** và yêu cầu người dùng nhập địa chỉ. Sau đó, server bổ sung một kiểm tra địa bàn giao hàng:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/invalid-order",
  "title": "Order cannot be confirmed",
  "status": 422,
  "code": "DELIVERY_REGION_UNSUPPORTED",
  "detail": "Địa điểm giao hàng chưa được hỗ trợ."
}
~~~

**DELIVERY_REGION_UNSUPPORTED** là mã mới. Client cũ có thể chưa biết cách hướng dẫn cụ thể, nhưng vẫn biết từ **HTTP 422** rằng yêu cầu chưa thể xử lý với dữ liệu hiện tại. Hành vi dự phòng phù hợp là **dừng thao tác, hiển thị thông báo an toàn và cho người dùng chỉnh sửa hoặc liên hệ hỗ trợ**. Không nên coi mã không biết là thành công hoặc tự động gửi lại cùng dữ liệu.

Client nên coi tập mã lỗi ứng dụng có thể được **mở rộng** theo thời gian, kể cả khi server tài liệu hóa những mã lỗi đã biết tại thời điểm phát hành. Mã lỗi mới chỉ thực sự tương thích với client cũ khi client có quy tắc fallback đúng và server giữ ổn định ý nghĩa các tầng lỗi.

## 2. Phân biệt ba tầng thông tin trong một lỗi

Một response lỗi thường chứa nhiều lớp mang mục đích khác nhau:

| Tầng | Ví dụ | Phía gọi dùng để làm gì? |
| --- | --- | --- |
| **HTTP status** | **409**, **422**, **429**, **503** | Xác định nhóm tình huống và hành vi dự phòng |
| **Loại lỗi và mã ứng dụng** | **type** URI, **code: "DELIVERY_REGION_UNSUPPORTED"** | Áp dụng nhánh xử lý chuyên biệt khi client đã biết mã |
| **Thông điệp và dữ liệu hỗ trợ** | **title**, **detail**, **invalid-params**, **request_id** | Hiển thị phù hợp, ghi log và hỗ trợ chẩn đoán |

**HTTP status** là tín hiệu giao thức đầu tiên mà client có thể sử dụng ngay cả khi không đọc được body. **Mã lỗi ứng dụng** bổ sung độ chính xác, chẳng hạn phân biệt “thiếu địa chỉ” với “địa bàn chưa hỗ trợ”, dù cả hai có thể thuộc 422.

Với **Problem Details** (RFC 9457, media type **application/problem+json**):

- **type** định danh loại lỗi. Client có thể dùng URI ổn định này để nhận diện loại lỗi đã biết; không cần phải tải nội dung URL đó để xử lý request.
- **title** là mô tả ngắn dành cho người đọc; **detail** giải thích tình huống cụ thể.
- **status** trong body mô tả HTTP status gắn với vấn đề và có tính chất hỗ trợ; **HTTP status line thực tế vẫn là căn cứ để quyết định cách xử lý HTTP** nếu hai giá trị mâu thuẫn.
- **instance** xác định một lần xảy ra vấn đề; có thể hỗ trợ truy vết.
- **code**, **request_id** hay **invalid-params** chỉ là **trường mở rộng** khi API chọn công bố chúng. RFC 9457 không bắt buộc server phải có trường **code**.

**Không nên điều khiển logic bằng nội dung câu chữ trong detail hoặc title.** Những chuỗi này có thể được dịch, sửa câu chữ hoặc lược bỏ. Client chỉ phân nhánh theo **code** hoặc **type** đã được định nghĩa ổn định và có quy tắc fallback nếu gặp giá trị chưa biết.

## 3. Thứ tự quyết định khi nhận một phản hồi lỗi

Một client đủ bền vững nên đi theo trình tự:

1. **Kiểm tra có phản hồi HTTP hay không.** Timeout, lỗi DNS hoặc mất kết nối có thể không có HTTP status; đây là lỗi giao tiếp cần xử lý riêng.
2. **Đọc HTTP status thực tế.** Phân biệt lỗi do request, thiếu quyền, xung đột, quá tải hoặc lỗi server; không cần đọc JSON để biết request đã bị từ chối.
3. **Đọc Content-Type và thử parse body trong giới hạn an toàn.** Không giả định mọi lỗi đều là JSON hợp lệ.
4. **Nhận diện mã ứng dụng hoặc problem type đã biết**, nhưng chỉ sử dụng khi phù hợp với HTTP status và hợp đồng.
5. **Dùng hành vi fallback theo HTTP status/nhóm status** khi mã ứng dụng mới, bị thiếu hoặc không đọc được.
6. **Quyết định có retry hay không** dựa vào HTTP status, tính an toàn của thao tác, tiền điều kiện, chính sách idempotency và giới hạn thử lại.
7. **Ghi nhận tín hiệu để vận hành** (HTTP status, mã lỗi nếu có, correlation ID), đồng thời bảo vệ dữ liệu nhạy cảm.

Sơ đồ quyết định rút gọn:

~~~mermaid
flowchart TD
    A[Nhận kết quả gọi API] --> B{Có HTTP response?}
    B -->|Không| C[Lỗi mạng hoặc timeout: xét an toàn khi retry]
    B -->|Có| D{HTTP status thuộc nhóm nào?}
    D -->|2xx| E[Kiểm tra hợp đồng thành công]
    D -->|4xx| F[Nhận diện mã lỗi ứng dụng]
    D -->|5xx| G[Đánh giá lỗi tạm thời và retry có điều kiện]
    D -->|Khác| H[Xử lý theo ngữ nghĩa HTTP và chính sách client]
    F -->|Đã biết| I[Thao tác chuyên biệt]
    F -->|Chưa biết hoặc body lỗi| J[Fallback an toàn theo HTTP status]
    G --> K{Thao tác lặp lại có an toàn?}
    K -->|Có| L[Retry giới hạn, backoff và jitter]
    K -->|Không hoặc chưa rõ| M[Kiểm tra kết quả, tránh gửi lặp mù quáng]
~~~

**Fallback không đồng nghĩa với retry.** Với phần lớn lỗi 4xx chưa biết, phương án đúng là dừng, tải lại trạng thái hoặc yêu cầu người dùng sửa dữ liệu. Với một số lỗi 5xx, có thể retry có giới hạn nếu thao tác có tính chất cho phép retry.

## 4. Hành vi mặc định theo HTTP status

### 4.1. Ma trận xử lý cho phía gọi

| HTTP status | Ý nghĩa thường gặp | Client nên làm gì? | Có tự động retry không? |
| --- | --- | --- | --- |
| **400 Bad Request** | Yêu cầu sai cấu trúc/đầu vào theo hợp đồng | Kiểm tra request được tạo bởi client, báo lỗi khi cần | Không với cùng request |
| **401 Unauthorized** | Thiếu hoặc sai thông tin xác thực | Thực hiện luồng xác thực/làm mới token nếu được hỗ trợ | Chỉ thử lại có kiểm soát sau khi xác thực |
| **403 Forbidden** | Không được phép thao tác | Dừng, thông báo thiếu quyền hoặc yêu cầu quyền phù hợp | Không bằng cách lặp lại |
| **404 Not Found** | Không tìm thấy tài nguyên được công bố cho caller | Kiểm tra ID, URI và trạng thái dữ liệu | Không với cùng request |
| **409 Conflict** | Xung đột trạng thái hoặc điều kiện nghiệp vụ | Đọc lại tài nguyên, đối chiếu trạng thái, đánh giá lại hành động | Không mù quáng |
| **412 Precondition Failed** | Điều kiện HTTP như **If-Match** không đạt | Lấy lại biểu diễn/ETag, kiểm tra ý định cập nhật | Không gửi lại nguyên điều kiện cũ |
| **422 Unprocessable Content** | Dữ liệu có nghĩa cú pháp nhưng không đáp ứng quy tắc xử lý | Hiển thị lỗi dữ liệu, cho sửa hoặc yêu cầu hỗ trợ | Không với dữ liệu không đổi |
| **429 Too Many Requests** | Vượt giới hạn tần suất | Tôn trọng **Retry-After** nếu có; giảm nhịp yêu cầu | Có điều kiện, giới hạn và có backoff |
| **500 Internal Server Error** | Lỗi nội bộ server | Báo lỗi tạm thời, ghi nhận correlation ID | Chỉ nếu thao tác an toàn khi lặp |
| **502 / 503 / 504** | Gateway lỗi, dịch vụ không sẵn sàng hoặc timeout ở gateway | Giảm nhịp, kiểm tra lại trạng thái khi cần | Chỉ nếu thao tác an toàn khi lặp |

**408 Request Timeout** cũng có thể là tình huống thử lại được trong những điều kiện nhất định; client phải xem xét request đã được xử lý đến đâu và tính an toàn khi gửi lại. Với **503 Service Unavailable**, header **Retry-After** có thể chỉ thời điểm cần chờ; với **429**, header này cũng thường được dùng.

Những gợi ý trong bảng là **chính sách khởi đầu**, không phải phép thay thế cho hợp đồng cụ thể của API. Ví dụ cùng **409**, một endpoint có thể cho phép client lấy version mới và quyết định lại; endpoint khác cần hoàn tất thao tác nghiệp vụ trước.

### 4.2. Nếu ngay cả mã HTTP cũng chưa được client nhận diện

Ngoài mã ứng dụng mới, client có thể gặp một **HTTP status code chưa từng được lập trình riêng**. Theo cách diễn giải HTTP, client có thể dùng **chữ số hàng trăm** để hiểu lớp phản hồi:

| Nhóm | Cách diễn giải dự phòng |
| --- | --- |
| **1xx** | Phản hồi thông tin; HTTP stack cần xử lý theo giao thức |
| **2xx** | Phản hồi thành công ở tầng HTTP; vẫn kiểm tra schema/ý nghĩa body |
| **3xx** | Phản hồi liên quan đến chuyển hướng; tuân theo chính sách redirect của client |
| **4xx** | Lỗi phía yêu cầu hoặc điều kiện truy cập; không coi là thành công và không tự retry giống hệt |
| **5xx** | Server hoặc thành phần trung gian không xử lý được; có thể cân nhắc retry an toàn |

RFC 9110 quy định khi gặp một mã trạng thái **không nhận diện được**, client phải có khả năng hiểu lớp qua chữ số đầu, có thể xem tương đương mã **x00** của lớp đó, và **không được cache response có status không nhận diện được**. Điều này là fallback cấp HTTP; nó không có nghĩa mọi mã 4xx đều có cùng nguyên nhân thực tế như 400, hoặc mọi mã 5xx đều có thể retry.

Đặc biệt, API hoặc proxy có thể dùng mã không chuẩn. Client nên ghi nhận giá trị thực đã nhận để dễ chẩn đoán, giữ hành vi dự phòng thận trọng và không tạo quy trình tự động nguy hiểm chỉ dựa trên suy đoán.

## 5. Mã lỗi ứng dụng mới: xử lý theo quy tắc “nhận diện trước, dự phòng sau”

Giả sử client đã triển khai:

| HTTP | **code** nhận diện được | Thao tác chuyên biệt |
| --- | --- | --- |
| 422 | **ORDER_ADDRESS_REQUIRED** | Đưa người dùng tới trường địa chỉ |
| 409 | **ORDER_ALREADY_SHIPPED** | Tải lại đơn hàng, khóa chức năng hủy |
| 429 | **RATE_LIMIT_EXCEEDED** | Áp dụng nhịp gửi yêu cầu thấp hơn |

Sau khi server bổ sung **DELIVERY_REGION_UNSUPPORTED** cũng dưới HTTP 422, phiên bản client cũ sẽ không có nhánh chuyên biệt. Client **không được throw chỉ vì enum không khớp** rồi làm mất khả năng hiển thị lỗi. Thay vào đó:

~~~text
HTTP 422 + ORDER_ADDRESS_REQUIRED    -> Hướng dẫn bổ sung địa chỉ
HTTP 422 + DELIVERY_REGION_UNSUPPORTED -> Lỗi dữ liệu chưa biết: cho chỉnh sửa/hỗ trợ
HTTP 422 + code bị thiếu              -> Cùng fallback cho lỗi dữ liệu
HTTP 503 + code mới                   -> Xử lý tạm thời theo HTTP 503, xét retry an toàn
~~~

**Mã lỗi ứng dụng nên được coi như chuỗi định danh có thể mở rộng**, không phải một enum khép kín mà client được phép giả định đã biết tất cả giá trị trong tương lai.

Có hai quy tắc thực tiễn:

1. **Nhánh chuyên biệt phải kiểm tra cả ngữ cảnh HTTP.** Nếu nhận **code: "ORDER_ADDRESS_REQUIRED"** nhưng HTTP là **503**, hãy ưu tiên xử lý sự cố giao thức/server theo 503, không mở ngay form địa chỉ như thể server đã kiểm tra nghiệp vụ thành công.
2. **Nhánh mặc định phải biểu diễn rõ hành vi.** Ví dụ **UNKNOWN_CLIENT_ERROR** hoặc **UNKNOWN_SERVER_ERROR** trong mô hình nội bộ, thay vì ép mã chưa biết về **ORDER_ADDRESS_REQUIRED** và đưa ra hướng dẫn sai.

Những nhãn **UNKNOWN_CLIENT_ERROR** và **UNKNOWN_SERVER_ERROR** là loại lỗi do **client tự phân loại nội bộ**, không phải giá trị mà server bắt buộc trả.

### 5.1. Mã ứng dụng và URI loại lỗi

Một API có thể dùng cả **type** chuẩn theo Problem Details và trường mở rộng **code**. Ví dụ:

~~~json
{
  "type": "https://api.example.test/problems/order-validation",
  "title": "Order validation failed",
  "status": 422,
  "code": "DELIVERY_REGION_UNSUPPORTED",
  "detail": "Địa bàn giao hàng chưa được hỗ trợ."
}
~~~

**type** có thể gom nhóm lỗi xác thực đơn hàng, còn **code** phân biệt các lý do. Một số API dùng mỗi **type** làm khóa phân nhánh và không có **code**. Client phải tuân thủ **hợp đồng cụ thể**, tuyệt đối không tự suy ra rằng một trường mở rộng luôn tồn tại hoặc cùng ngữ nghĩa trên tất cả API.

Đối với Problem Details, **type** có thể vắng mặt; giá trị mặc định khi vắng mặt là **about:blank**. Khi gặp type mới, client vẫn dùng HTTP status để xác định hướng xử lý an toàn, đồng thời giữ nguyên loại lỗi thực tế trong log chẩn đoán.

## 6. Khi response lỗi không đúng cấu trúc đã dự kiến

Trong thực tế, lỗi có thể đến từ reverse proxy, gateway, CDN hoặc cơ chế bảo vệ trước khi vào ứng dụng. Bên gọi có thể nhận:

- Một trang HTML dưới HTTP 502 thay cho **application/problem+json**.
- Body rỗng dưới HTTP 503.
- JSON hợp lệ nhưng thiếu **code**, **type** hoặc **detail**.
- **Content-Type** không như hợp đồng hoặc phần body bị cắt, khiến JSON không thể parse.
- **status** trong body không khớp HTTP status thực tế.
- Một trường mã lỗi có kiểu bất thường, chẳng hạn **code** là object thay vì string.

Các trường hợp này cần được xử lý như **lỗi vẫn có HTTP status nhưng thiếu payload máy đọc đáng tin**, không làm client crash trong nhánh xử lý lỗi.

### 6.1. Ví dụ response từ gateway

~~~http
HTTP/1.1 502 Bad Gateway
Content-Type: text/html

<html><body>Upstream unavailable</body></html>
~~~

Client không cần parse HTML để hiểu lỗi. Kết quả có thể được chuẩn hóa nội bộ như sau:

~~~json
{
  "category": "server_error",
  "http_status": 502,
  "application_code": null,
  "retry_policy": "only_if_safe",
  "message_key": "service_temporarily_unavailable"
}
~~~

Đây là **mô hình lỗi nội bộ của client** để ứng dụng hiển thị và quyết định hành vi; không phải response mà API bắt buộc tạo ra.

### 6.2. Quy tắc parser an toàn

Parser lỗi của client nên:

- Dùng **status** từ HTTP response làm nguồn chính để phân loại hành vi. Không tin một trường **status: 200** nằm trong body lỗi 500.
- Chỉ đọc những trường đã biết **sau khi kiểm tra kiểu**; với mã lỗi lạ, giữ giá trị như chuỗi chẩn đoán nhưng không tự ánh xạ sang hành động khác.
- Chấp nhận thiếu các trường tùy chọn. Tạo thông báo tổng quát khi không có **detail**.
- Giới hạn kích thước body được đọc/ghi log; lỗi trả payload lớn bất thường không nên làm cạn bộ nhớ.
- Không hiển thị nguyên HTML, stack trace, dữ liệu nội bộ hoặc nội dung không đáng tin trực tiếp như HTML cho người dùng.
- Phân biệt **không có HTTP response** với **có HTTP response nhưng body hỏng**.

Nếu thành phần mạng trả response có HTTP status hợp lệ, việc parse lỗi thất bại **không xóa bỏ ngữ nghĩa HTTP status**.

## 7. Ví dụ triển khai phân loại lỗi ở client TypeScript

Đoạn mã sau tập trung vào **phân loại và fallback**, không tự động thực thi retry. Bộ gọi phía ngoài sẽ quyết định thử lại bằng một chính sách phù hợp với từng thao tác.

~~~typescript
type FailureKind =
  | "need_auth"
  | "forbidden"
  | "not_found"
  | "invalid_input"
  | "state_conflict"
  | "stale_version"
  | "rate_limited"
  | "server_error"
  | "other_client_error"
  | "other_http_error";

type ApiFailure = {
  kind: FailureKind;
  httpStatus: number;
  appCode?: string;
  problemType?: string;
  requestId?: string;
  retryAfter?: string | null;
};

function stringField(
  value: Record<string, unknown> | null,
  name: string
): string | undefined {
  const field = value?.[name];
  return typeof field === "string" ? field : undefined;
}

async function classifyHttpFailure(response: Response): Promise<ApiFailure> {
  const status = response.status; // Tin HTTP status, không tin body.status
  const contentType = response.headers.get("content-type") ?? "";
  let problem: Record<string, unknown> | null = null;

  if (contentType.toLowerCase().includes("application/problem+json")) {
    try {
      // Production: giới hạn body size trước hoặc trong lúc đọc.
      const parsed: unknown = await response.json();
      if (parsed !== null && typeof parsed === "object" && !Array.isArray(parsed)) {
        problem = parsed as Record<string, unknown>;
      }
    } catch {
      // Body có thể rỗng, bị cắt hoặc không phải JSON hợp lệ.
    }
  }

  const appCode = stringField(problem, "code");
  const problemType = stringField(problem, "type");
  const requestId =
    response.headers.get("x-request-id") ??
    stringField(problem, "request_id");

  // Mã ứng dụng được nhận diện chỉ dẫn tới nhánh chuyên biệt
  // khi HTTP status phù hợp với hợp đồng.
  let kind: FailureKind;
  if (status === 422 && appCode === "ORDER_ADDRESS_REQUIRED") {
    kind = "invalid_input";
  } else if (status === 409 && appCode === "ORDER_ALREADY_SHIPPED") {
    kind = "state_conflict";
  } else {
    // Fallback theo HTTP status, kể cả khi appCode là giá trị mới.
    if (status === 401) kind = "need_auth";
    else if (status === 403) kind = "forbidden";
    else if (status === 404) kind = "not_found";
    else if (status === 409) kind = "state_conflict";
    else if (status === 412) kind = "stale_version";
    else if (status === 422 || status === 400) kind = "invalid_input";
    else if (status === 429) kind = "rate_limited";
    else if (status >= 500 && status < 600) kind = "server_error";
    else if (status >= 400 && status < 500) kind = "other_client_error";
    else kind = "other_http_error";
  }

  return {
    kind,
    httpStatus: status,
    appCode,
    problemType,
    requestId,
    retryAfter: response.headers.get("retry-after")
  };
}
~~~

Khi ứng dụng xử lý **kind**, nó có thể hiện thông báo hoặc hướng dẫn chuyên biệt. Ví dụ nhánh **state_conflict** có thể yêu cầu tải lại đơn hàng, còn **invalid_input** với mã chưa biết hiển thị thông báo tổng quát thay vì cố đoán trường cần sửa.

**Giới hạn của ví dụ:** **response.json()** có thể đọc toàn bộ body vào bộ nhớ. Trong production, cần áp dụng giới hạn kích thước nhận dữ liệu tại HTTP client, qua stream hoặc một lớp đọc giới hạn trước khi parse. Đoạn mã cũng giả định HTTP client đã xử lý chuyển hướng theo chính sách riêng. **Timeout/mất mạng** không có đối tượng **Response**, vì vậy phải được xử lý ở nhánh exception của thao tác gọi API.

Không nên cố “sửa” body sai định dạng bằng cách đoán trường từ HTML hoặc tìm chuỗi trong **detail**; việc này dễ tạo hành vi sai và khó bảo trì.

## 8. Retry khi gặp lỗi lạ: an toàn trước, thử lại sau

Một lỗi mới thuộc nhóm 5xx có thể là gián đoạn tạm thời, nhưng **không phải mọi yêu cầu đều an toàn khi lặp lại**.

Ví dụ client gửi:

~~~http
POST /v1/payments HTTP/1.1
Content-Type: application/json

{"order_id": "ord_901", "amount": 250000, "currency": "VND"}
~~~

Kết nối bị timeout sau khi server có thể đã tạo giao dịch. Nếu client tự gửi lại ngay một request thanh toán tương đương, có nguy cơ tạo giao dịch thứ hai. Trong trường hợp đó, client cần **truy vấn trạng thái giao dịch**, đối chiếu request ID hoặc sử dụng **idempotency key** theo hợp đồng trước khi lặp.

### 8.1. Nhận diện loại thao tác

| Thao tác | Retry khi lỗi mạng/5xx | Điều kiện |
| --- | --- | --- |
| **GET** thuần đọc | Thường có thể | Có timeout, backoff, giới hạn lượt và bảo vệ server |
| **PUT/DELETE** có ngữ nghĩa idempotent | Có thể xem xét | Server thực thi đúng hợp đồng, kiểm soát đồng thời và tác dụng phụ |
| **PATCH** | Không mặc định an toàn | Cần biết patch có idempotent không, có tiền điều kiện hay cơ chế chống lặp |
| **POST** tạo tài nguyên/giao dịch | Không mặc định an toàn | Cần idempotency key, khóa nghiệp vụ hoặc cơ chế tra cứu kết quả đáng tin |
| Hành động có hiệu ứng bên ngoài | Rất thận trọng | Có chính sách xử lý trùng và xác minh trạng thái thực tế |

Idempotent ở tầng HTTP mô tả **tác dụng dự kiến trên server của nhiều yêu cầu giống nhau**; một thao tác có thể idempotent về trạng thái nhưng vẫn phát sinh log/audit, và một API triển khai sai vẫn có thể tạo tác dụng phụ ngoài mong đợi. Client cần dựa vào hợp đồng và khả năng bảo vệ xử lý trùng trong thực tế.

### 8.2. Retry-After, backoff, jitter và giới hạn thử lại

Ví dụ server quá tải:

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: 30
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/temporary-unavailable",
  "title": "Service temporarily unavailable",
  "status": 503,
  "code": "INVENTORY_SYNC_DELAYED"
}
~~~

Client có thể chưa biết **INVENTORY_SYNC_DELAYED** nhưng vẫn xử lý **503** và đọc **Retry-After: 30** như gợi ý chờ **30 giây**. Header **Retry-After** cũng có thể chứa **HTTP-date**, không chỉ số giây. Việc thử lại vẫn cần:

1. Kiểm tra thao tác có an toàn để gửi lại.
2. Tuân thủ **Retry-After** hợp lệ nếu phù hợp với chính sách client, đồng thời giới hạn thời gian chờ tối đa.
3. Dùng **exponential backoff** có **jitter** khi không có chỉ dẫn rõ ràng, nhằm tránh nhiều client gửi lại cùng lúc.
4. Giới hạn số lượt retry, tổng thời gian và khả năng hủy; không tạo vòng lặp vô hạn.
5. Tôn trọng cơ chế **rate limit** và circuit breaker nếu hệ thống áp dụng.
6. Tránh gửi lại nếu không thể xác định kết quả của thao tác có tác dụng phụ.

**Không retry tự động mọi 5xx**: lỗi có thể bền vững do cấu hình, payload hoặc phụ thuộc khác, và retry có thể khuếch đại sự cố. Dữ liệu theo dõi lỗi giúp quyết định điều chỉnh chính sách sau khi quan sát.

## 9. Thông báo cho người dùng và log cho hệ thống

Khi mã lỗi mới xuất hiện, hai đối tượng cần thông tin khác nhau.

**Người dùng cuối** cần biết việc gì đã xảy ra ở mức có thể hành động được:

- Với lỗi nhập liệu 4xx chưa biết: “Không thể xử lý dữ liệu đã gửi. Vui lòng kiểm tra lại thông tin hoặc liên hệ hỗ trợ.”
- Với lỗi xung đột 409 hoặc 412: “Dữ liệu đã thay đổi. Vui lòng tải lại trước khi tiếp tục.”
- Với lỗi quá tải 429: “Có quá nhiều yêu cầu. Vui lòng thử lại sau.”
- Với lỗi server 5xx: “Dịch vụ tạm thời chưa sẵn sàng. Vui lòng thử lại sau.”

**Vận hành và hỗ trợ** cần dấu vết đủ để chẩn đoán mà không lộ bí mật:

~~~json
{
  "service": "orders-api",
  "operation": "confirm_order",
  "http_status": 422,
  "application_code": "DELIVERY_REGION_UNSUPPORTED",
  "problem_type": "https://api.example.test/problems/invalid-order",
  "request_id": "req_73",
  "fallback_kind": "invalid_input"
}
~~~

Không ghi access token, mật khẩu, payload nhạy cảm, dữ liệu thẻ thanh toán hay toàn bộ body lỗi một cách vô điều kiện. Nếu dùng **request_id**, client có thể gửi mã này trong báo cáo hỗ trợ để hệ thống đối chiếu log. Không dựa vào một **request_id** tùy ý do bên ngoài cung cấp mà không có cơ chế kiểm soát phù hợp.

Việc ghi log lỗi chưa biết giúp phát hiện server đã mở rộng hợp đồng hoặc một proxy đang trả phản hồi không dự kiến. Khi có nhiều yêu cầu, nên dùng metric theo **loại lỗi, HTTP status, operation** với cơ chế giới hạn cardinality; tránh dùng toàn bộ thông điệp hoặc giá trị ID ngẫu nhiên làm nhãn metric.

## 10. Phía cung cấp API nên công bố gì để client xử lý được lỗi mới?

Một hợp đồng lỗi vững cần dự liệu việc danh sách mã lỗi được mở rộng theo thời gian. Phía cung cấp nên tài liệu hóa:

| Thành phần | Nội dung cần công bố |
| --- | --- |
| **HTTP status** | Tình huống tương ứng, giới hạn và ý nghĩa của từng mã |
| **Problem type hoặc mã ứng dụng** | Chuỗi nhận diện ổn định, phạm vi, ý nghĩa và sự khác nhau giữa các loại |
| **Schema body** | Trường bắt buộc/tùy chọn, kiểu dữ liệu và khả năng xuất hiện trường mới |
| **Hướng phục hồi** | Có thể sửa request, tải lại tài nguyên, xác thực lại hay retry |
| **Chính sách retry** | Retry-After, backoff, giới hạn, idempotency key, xử lý timeout |
| **Trường có thể hiển thị** | Chuỗi dành cho người dùng, khả năng bản địa hóa và an toàn dữ liệu |
| **Tương thích** | Quy tắc khi thêm mã mới, thay HTTP status, đổi ý nghĩa hoặc bỏ mã cũ |
| **Ví dụ** | Lỗi đã biết, mã lỗi mới giả định và fallback khi body không đúng schema |

**Bổ sung mã lỗi mới không đương nhiên là thay đổi phá vỡ tương thích**, nếu nó vẫn nằm trong ngữ nghĩa HTTP và cấu trúc lỗi đã công bố, và client đã được hướng dẫn xử lý unknown. Tuy nhiên, đổi một lỗi vốn được phản hồi bằng **409** sang **200**, hoặc dùng mã mới đồng thời thay đổi hành vi phục hồi cơ bản, có thể là thay đổi phá vỡ hợp đồng dù tên mã lỗi còn hợp lệ.

Phía cung cấp cũng không nên dùng **HTTP 200 OK** rồi đặt **"success": false** hoặc **"error_code"** trong body để biểu thị một yêu cầu thất bại thông thường. Cách này làm giảm khả năng client, gateway, SDK và hệ thống observability dùng HTTP status chuẩn; nếu một API có kết quả nhiều phần tử với thành công một phần thì cần công bố cấu trúc kết quả riêng thật rõ ràng.

### 10.1. Thiết kế SDK và client generated code

Nếu SDK sinh lớp exception cho từng mã ứng dụng, cần một lớp **ApiError** hoặc **UnknownApiError** nền chứa HTTP status, mã ứng dụng dạng string và request ID. Đừng sinh code dạng enum đóng rồi làm quá trình giải mã thất bại với bất kỳ giá trị mới nào.

Nếu dùng pattern matching theo enum đã biết, bắt buộc có **default branch** cho giá trị chưa biết. Khi không xác định được loại lỗi, SDK vẫn nên cung cấp **response status** và dữ liệu chẩn đoán an toàn thay vì mất toàn bộ nội dung lỗi.

### 10.2. Kiểm thử khả năng chịu mã lỗi mới

Không chỉ kiểm thử mã lỗi được tài liệu hóa hiện tại. Bộ contract test hoặc consumer test nên thử chủ động những response sau:

| Ca kiểm thử | Kết quả mong muốn |
| --- | --- |
| **422** với **code** chưa biết | Không crash; hiển thị lỗi dữ liệu dự phòng |
| **409** với **type** chưa biết | Nhận biết xung đột; không tự gửi lại hành động |
| **503** với mã ứng dụng mới và **Retry-After** | Áp dụng chính sách lỗi tạm thời và chỉ retry khi an toàn |
| **502** với HTML từ proxy | Không cố parse như JSON; phân loại server error |
| **500** với body rỗng | Có thể hiển thị thông báo mặc định |
| **application/problem+json** thiếu **code** | Vẫn phân loại theo HTTP status |
| **code** là object hoặc number | Không crash; bỏ qua giá trị không đúng kiểu |
| Body **status** khác status HTTP | HTTP status quyết định phân loại |
| Mã HTTP không nhận diện được trong nhóm **4xx** | Xử lý fallback lỗi client; không cache phản hồi chưa nhận diện |
| Timeout sau **POST** tạo thanh toán | Không tự tạo thanh toán trùng; dùng cơ chế truy vấn/idempotency |

Một bài kiểm thử tốt còn khẳng định **không có tác dụng phụ ngoài ý muốn**: không thanh toán trùng, không tạo đơn trùng, không gửi email nhiều lần chỉ vì retry và không ghi thông tin nhạy cảm khi gặp lỗi lạ.

## 11. Tình huống vận dụng

Một client tích hợp vận chuyển trước đây biết hai mã lỗi của API đơn hàng: **ORDER_ADDRESS_REQUIRED** (HTTP 422) và **ORDER_ALREADY_SHIPPED** (HTTP 409). Sau khi server triển khai tính năng mới, client lần lượt nhận:

1. **422** với **code: "DELIVERY_REGION_UNSUPPORTED"**, có Problem Details hợp lệ.
2. **503** với **code: "INVENTORY_SYNC_DELAYED"** và **Retry-After: 30**.
3. **502** trả HTML từ gateway thay cho JSON.
4. Timeout sau khi gửi **POST /v1/payments**, không nhận được HTTP response.
5. Một mã HTTP **4xx** mới mà thư viện client chưa nhận diện riêng.

Hãy đề xuất hành vi cho từng trường hợp: client phân loại bằng tín hiệu nào, có thể hiển thị thông báo gì, khi nào cần dừng và yêu cầu hỗ trợ, khi nào có thể retry, và thông tin tối thiểu nào phải ghi log? Đặc biệt với trường hợp thứ tư, giải thích vì sao **không có response không có nghĩa là chưa tạo thanh toán**.

**Đáp án gợi ý:** Trường hợp 1 giữ hành vi fallback cho lỗi dữ liệu **422**; trường hợp 2 áp dụng chính sách lỗi tạm thời của **503** và chỉ retry khi thao tác an toàn; trường hợp 3 dùng status **502** mà không phụ thuộc body; trường hợp 4 kiểm tra kết quả giao dịch và cơ chế idempotency trước khi gửi lại; trường hợp 5 dùng lớp **4xx**, không tự coi là lỗi có thể lặp. Cả năm tình huống đều phải cho client tiếp tục hoạt động ở mức có thể kiểm soát và ghi nhận mã lỗi thực để phân tích.

**Điểm cần ghi nhớ:** Client không cần biết trước mọi mã lỗi tương lai, nhưng phải biết **cách hành động an toàn khi chưa biết**. HTTP status cho hướng xử lý chung; mã ứng dụng và Problem Details bổ sung xử lý chuyên biệt khi được nhận diện. Fallback rõ ràng, parser chịu lỗi, retry có điều kiện và hợp đồng tương thích giúp hệ thống tích hợp vẫn đáng tin cậy khi API phát triển.
