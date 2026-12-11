# Body rỗng, thuộc tính null và thuộc tính bị lược bỏ

Khi gửi request đến một HTTP API, ba cách biểu diễn “không có dữ liệu” thường bị nhầm lẫn: **request không mang body**, **body có cấu trúc JSON chứa giá trị `null`**, và **một thuộc tính không xuất hiện trong JSON**. Chúng có thể dẫn đến ba hành vi nghiệp vụ khác nhau: không thực hiện thao tác, xóa giá trị đã lưu, hoặc giữ nguyên giá trị cũ. Bên cạnh đó, body có độ dài bằng 0, JSON `{}`, JSON `null`, chuỗi rỗng `""` và mảng rỗng `[]` đều không phải một khái niệm.

Bài thuộc chương **Yêu cầu HTTP** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`. Mục tiêu là thiết kế client tích hợp tin cậy với JDK `HttpClient`, Spring `RestClient` và `WebClient`: chọn đúng biểu diễn, xác định contract POST/PUT/PATCH, xử lý Jackson, Content-Type, retry, quan sát và kiểm thử các tình huống request bất thường.

## 1. Sáu trạng thái thường bị gọi chung là “rỗng”

Xét endpoint `PATCH /customers/42`. Các request sau có thể trông giống nhau ở tầng nghiệp vụ nhưng khác nhau về byte và ý nghĩa:

| Trường hợp | Body trên đường truyền | Ý nghĩa ban đầu có thể phân biệt |
| --- | --- | --- |
| **Không gửi nội dung body** | Không có payload byte | Không cung cấp biểu diễn tài nguyên. Server quyết định chấp nhận hay từ chối. |
| **Body dài 0 byte** | Chuỗi byte rỗng, đôi khi được biểu diễn bằng `Content-Length: 0` | Không có byte JSON hợp lệ để parse; về mặt nội dung có thể không phân biệt được với no-body. |
| **JSON `null`** | `null` (4 byte UTF-8) | Toàn bộ giá trị JSON là `null`. Không tương đương body rỗng. |
| **JSON `{}`** | `{}` (2 byte) | Một object JSON hợp lệ không có thuộc tính nào. |
| **JSON `{"email":null}`** | Object có key `email` và giá trị JSON null | Client **có đề cập** đến `email`; tác động tùy contract. |
| **JSON `{"name":"An"}`** | Object không có key `email` | Client **không đề cập** đến `email`; tác động tùy contract. |

Đối với HTTP/1.1, một request có thể được kết thúc sau headers mà không có content; nó cũng có thể chứa `Content-Length: 0`. Ở tầng ứng dụng, hai trường hợp này thường đều có **0 byte để đọc**; client/server/framework không phải lúc nào cũng phơi bày một sự khác biệt ổn định. Trên HTTP/2/HTTP/3, framing không dựa trên header `Content-Length` giống HTTP/1.1. Vì vậy, **đừng xây nghiệp vụ phụ thuộc vào việc phân biệt no-body với zero-byte body chỉ bằng header**. Hãy định nghĩa rõ endpoint có chấp nhận nội dung rỗng hay không.

Các trường hợp dễ bỏ sót khác:

- `{"email":""}`: có thuộc tính, giá trị là **chuỗi rỗng**, khác `null`.
- `{"roles":[]}`: có thuộc tính, giá trị là **mảng rỗng**, có thể được hiểu là “xóa tất cả vai trò” nếu contract quy định.
- `{"enabled":false}` và `{"count":0}`: có giá trị thật, không phải vắng mặt.
- `{"settings":{}}`: một object con rỗng, có thể thay thế cả object hoặc không thay đổi gì tùy loại cập nhật.
- Chỉ có khoảng trắng (ví dụ một dấu cách hoặc xuống dòng): số byte **lớn hơn 0** nhưng không phải một JSON value hợp lệ độc lập.

Trong các tầng client, serializer, gateway, server và ORM, chỉ cần một tầng tự đổi `null` thành omitted (hoặc ngược lại), API có thể xử lý sai. Nhiệm vụ của client là tạo **chính xác thông điệp mà contract yêu cầu**.

## 2. Hai tầng vắng mặt: không có body và không có property

Cần trả lời hai câu hỏi độc lập:

1. **Request có mang representation body không?** Nếu không, không thể suy ra tự động rằng body là `{}`, `null` hoặc chuỗi rỗng.
2. **Nếu body là JSON object, mỗi property có xuất hiện không?** Một property có thể vắng mặt, xuất hiện với `null` hoặc xuất hiện với một giá trị cụ thể.

Ví dụ một khách hàng hiện có:

```json
{
  "id": 42,
  "displayName": "Lan",
  "phone": "0900000000",
  "marketingEnabled": true
}
```

Client muốn **đổi tên hiển thị, giữ số điện thoại và giữ trạng thái marketing**. Với contract “chỉ cập nhật thuộc tính được gửi”, payload phù hợp là:

```json
{
  "displayName": "Lan Anh"
}
```

Nếu gửi `"phone": null`, server có thể hiểu đó là yêu cầu **xóa số điện thoại**. Nếu gửi `"marketingEnabled": false` vì một biến Java `boolean` mặc định, server có thể vô tình **tắt đăng ký marketing**. Nếu client serialize cả object với các property Java `null` mà không xem xét contract, các giá trị đã lưu có thể bị xóa dù người dùng không yêu cầu.

Cùng một JSON object có thể mang ý nghĩa khác nếu endpoint được thiết kế kiểu **thay thế toàn phần**: property omitted có thể bị đặt về giá trị mặc định hoặc bị xóa. Vì thế, **không thể kết luận omitted = giữ nguyên chỉ từ nội dung JSON**; phải đọc quy tắc cập nhật của API.

## 3. HTTP method không tự quyết định ý nghĩa của null

HTTP quy định ý nghĩa chung của các method, nhưng ý nghĩa chi tiết của từng field trong JSON do **API contract** xác định.

| Method | Ý nghĩa HTTP thông thường | Cần thống nhất về body/null/omitted |
| --- | --- | --- |
| `GET` | Truy vấn biểu diễn tài nguyên | Request content không có ngữ nghĩa chung được định nghĩa; thường dùng URI/query/headers thay vì body. |
| `POST` | Gửi representation để tài nguyên đích xử lý | Tạo mới, thực thi lệnh hoặc tìm kiếm tùy endpoint; `null` và omitted có thể có quy tắc riêng. |
| `PUT` | Tạo/thay thế trạng thái của tài nguyên đích bằng representation gửi lên | Thường thiết kế đầy đủ các field; omitted có thể bị xóa hoặc được mặc định hóa theo schema, không mặc nhiên là patch. |
| `PATCH` | Áp dụng tập thay đổi lên tài nguyên | Phải xác định **định dạng patch** và cách phân biệt xóa, giữ nguyên, set null. |
| `DELETE` | Yêu cầu xóa liên kết của tài nguyên với target URI | Request content không có ngữ nghĩa chung được định nghĩa; tránh dựa vào body nếu không có hợp đồng riêng. |

Ví dụ, hai API cùng nhận `PATCH /customers/42` nhưng có thể dùng định dạng khác nhau:

- `Content-Type: application/merge-patch+json`: tuân theo **JSON Merge Patch (RFC 7396)**; trong object patch, property có giá trị `null` biểu thị xóa property.
- `Content-Type: application/json-patch+json`: tuân theo **JSON Patch (RFC 6902)**; hành động `remove` mới xóa, còn `replace` với `value: null` có thể giữ một property tồn tại với giá trị JSON null.
- `Content-Type: application/json`: có thể là kiểu cập nhật riêng của API; **không suy diễn** null = delete hay null = giữ nguyên chỉ từ method PATCH.

Với `PUT`, một server có thể yêu cầu mọi thuộc tính bắt buộc, server khác có thể đặt thuộc tính omitted thành giá trị mặc định. Với `POST` tạo tài nguyên, null có thể vi phạm ràng buộc, hoặc ngụ ý “chưa biết”. Lựa chọn phải đến từ tài liệu của API và kiểm thử hợp đồng.

## 4. JSON Merge Patch: null mang nghĩa xóa

JSON Merge Patch được định nghĩa tại RFC 7396. Với **object patch**, trường:

- **Bị lược bỏ:** không đổi property tương ứng.
- **Có giá trị khác `null`:** thêm/thay thế hoặc cập nhật đệ quy với object.
- **Có giá trị `null`:** xóa member cùng tên khỏi object đích nếu tồn tại.

Giả sử dữ liệu trước khi cập nhật:

```json
{
  "displayName": "Lan",
  "phone": "0900000000",
  "address": {
    "city": "HCM",
    "ward": "Bến Nghé"
  }
}
```

Request:

```http
PATCH /customers/42 HTTP/1.1
Host: api.example
Content-Type: application/merge-patch+json

{"phone":null,"address":{"ward":"Bến Thành"}}
```

Kết quả dự kiến theo thuật toán Merge Patch:

```json
{
  "displayName": "Lan",
  "address": {
    "city": "HCM",
    "ward": "Bến Thành"
  }
}
```

`phone` bị xóa; `displayName` và `address.city` được giữ nguyên. Payload `{}` là no-op với target là object, nhưng **body trống** không phải patch object hợp lệ. Mảng JSON trong Merge Patch được xem là một giá trị để **thay thế toàn bộ**, không có cơ chế xóa một phần tử bằng `null`.

**Giới hạn quan trọng:** Merge Patch không thích hợp nếu cần diễn đạt rõ việc **giữ một member với giá trị JSON null**. Vì `null` trong object patch là lệnh xóa, cần chọn định dạng khác (ví dụ JSON Patch) hoặc API contract khác khi null là một giá trị nghiệp vụ hợp lệ.

### JSON Patch: thao tác tường minh

Ví dụ muốn đặt `phone` thành JSON null **nhưng vẫn giữ key**, đồng thời xóa `address.ward`:

```http
PATCH /customers/42 HTTP/1.1
Host: api.example
Content-Type: application/json-patch+json

[
  {"op":"replace","path":"/phone","value":null},
  {"op":"remove","path":"/address/ward"}
]
```

Đây là hai phép toán khác nhau: `replace` đổi giá trị member thành null; `remove` loại member ra khỏi object. JSON Patch sử dụng JSON Pointer cho `path`; ký tự `~` và `/` trong tên property cần được escape theo quy tắc JSON Pointer. Phải xác định server có hỗ trợ loại media type đó; không thể chỉ đổi `Content-Type` rồi mong backend tự hiểu.

### Empty object, null literal và absent body trong PATCH

| Payload | Với API JSON Merge Patch |
| --- | --- |
| Không có body | Không có tài liệu patch để áp dụng; thông thường nên từ chối bằng lỗi hợp đồng. |
| `{}` | Không thay đổi object target (nếu target ban đầu là object). |
| `{"phone":null}` | Xóa property `phone` trên object target. |
| `{"phone":""}` | Đặt `phone` thành chuỗi rỗng. |
| Literal `null` | Thay **toàn bộ target** thành JSON null theo thuật toán merge patch; không phải “không làm gì”. |

Dòng cuối là ví dụ của quy tắc tổng quát: nếu patch không phải object, thuật toán trả về chính giá trị patch đó làm target mới. Tuy nhiên, endpoint tài nguyên cụ thể có thể từ chối một kết quả không phù hợp schema thay vì chấp nhận giá trị null toàn cục.

## 5. HTTP framing, Content-Type và JSON parse

Một body JSON hợp lệ phải chứa **một JSON value đầy đủ**: object, array, string, number, boolean hoặc literal null. Chuỗi byte dài 0 **không phải** JSON value.

Xét request body và media type:

| Content-Type | Body thực tế | Kết luận ở tầng JSON |
| --- | --- | --- |
| Không khai báo | Không có body | Không có representation JSON để deserialize. |
| `application/json` | 0 byte | Không có JSON value; parser có thể báo EOF/empty input. |
| `application/json` | `null` | Một giá trị JSON hợp lệ, bằng null. |
| `application/json` | `{}` | Một JSON object hợp lệ và không có thuộc tính. |
| `application/json` | `{"name":null}` | Một JSON object hợp lệ chứa trường name = null. |
| `text/plain` | `null` | Chuỗi văn bản gồm 4 ký tự, nếu server xử lý theo text/plain; không tự xem là JSON null. |

`Content-Type` mô tả media type của representation được gửi. `Accept` mô tả loại phản hồi client mong muốn. Gắn `Content-Type: application/json` **không tự tạo body JSON**; server cũng không thể suy ra `{}` từ header đó. Ngược lại, dùng `application/json` cho body là chuỗi rỗng có thể khiến server reject với `400 Bad Request` hoặc thông điệp lỗi parse khác tùy framework. Một body đúng cú pháp JSON nhưng sai schema có thể nhận `422 Unprocessable Content` hoặc `400`, tùy API.

Về truyền tải:

- `Content-Length: 0` cho biết độ dài content bằng 0 trong framing tương ứng, **không mô tả một giá trị JSON null**.
- `Content-Length: 4` cùng body `null` (4 byte UTF-8) biểu diễn một JSON value null nếu media type là JSON.
- HTTP/1.1 có thể sử dụng transfer coding để phân định content thay vì `Content-Length`; HTTP/2 dùng frame của giao thức.
- Không đặt `Content-Length` thủ công trên các HTTP client cao cấp khi body publisher/connector tự quản lý byte và framing; độ dài phải là **byte length**, không phải số ký tự Unicode.

**Hệ quả thiết kế:** một endpoint chấp nhận `POST` không body và một endpoint bắt buộc JSON object là hai contract khác nhau. Khi test, kiểm tra body bytes, media type, status và hành vi nghiệp vụ. Không chỉ so chuỗi nội dung sau khi framework đã tự chuyển đổi.


## 6. JDK `HttpClient`: tạo chính xác body cần gửi

JDK `HttpClient` không tự serialize một object Java sang JSON. Ta cần chủ động chọn `BodyPublisher` và encoding phù hợp, thường kết hợp một thư viện JSON như Jackson để không tự ghép JSON bằng chuỗi.

### So sánh no body, 0 byte, JSON null và object rỗng

```java
import java.net.URI;
import java.net.http.HttpRequest;
import java.net.http.HttpRequest.BodyPublishers;
import java.nio.charset.StandardCharsets;

URI endpoint = URI.create("https://api.example/commands");

// Không gửi nội dung body.
HttpRequest noBody = HttpRequest.newBuilder(endpoint)
        .POST(BodyPublishers.noBody())
        .build();

// Body dài 0 byte: cố ý minh họa một payload rỗng.
// Content-Type JSON KHÔNG biến 0 byte thành JSON hợp lệ.
HttpRequest zeroBytes = HttpRequest.newBuilder(endpoint)
        .header("Content-Type", "application/json")
        .POST(BodyPublishers.ofByteArray(new byte[0]))
        .build();

// Gửi JSON literal null: thực sự có 4 byte.
HttpRequest jsonNull = HttpRequest.newBuilder(endpoint)
        .header("Content-Type", "application/json")
        .POST(BodyPublishers.ofString("null", StandardCharsets.UTF_8))
        .build();

// Gửi JSON object rỗng: thực sự có 2 byte.
HttpRequest emptyObject = HttpRequest.newBuilder(endpoint)
        .header("Content-Type", "application/json")
        .POST(BodyPublishers.ofString("{}", StandardCharsets.UTF_8))
        .build();
```

Các đối tượng `HttpRequest` được tạo trên đây **chưa tự động phát request mạng**. Chúng chỉ thực sự được gửi khi gọi `client.send(...)` hoặc `client.sendAsync(...)`. `noBody` và `zeroBytes` có thể tạo ra request wire-level không thể phân biệt theo body, tùy framing và implementation; khác biệt nằm ở cách code biểu đạt ý định. Đừng viết bài test yêu cầu hai cách phải có header `Content-Length` khác nhau.

Với các ví dụ trên, `Content-Type: application/json` ở `zeroBytes` được dùng để **minh họa trạng thái sai contract** nếu server yêu cầu parse JSON; đây không phải cách gửi dữ liệu hợp lệ nên áp dụng trong ứng dụng. Gửi JSON `null` cũng chỉ đúng nếu endpoint **cho phép toàn bộ tài liệu là null**.

### Xây JSON patch từ field có ý định rõ ràng

Giả sử client cần đổi tên hiển thị, **xóa** số điện thoại và **không thay đổi** đăng ký marketing theo định dạng JSON Merge Patch:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.net.URI;
import java.net.http.HttpRequest;
import java.net.http.HttpRequest.BodyPublishers;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

ObjectMapper mapper = new ObjectMapper();
ObjectNode patch = mapper.createObjectNode();

patch.put("displayName", "Lan Anh");
patch.putNull("phone");       // Xuất hiện với JSON null => xóa trong Merge Patch.
patch.remove("marketingEnabled"); // Không xuất hiện => giữ nguyên.

String json = mapper.writeValueAsString(patch);
// {"displayName":"Lan Anh","phone":null}

HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://api.example/customers/42"))
        .header("Content-Type", "application/merge-patch+json")
        .header("Accept", "application/json")
        .timeout(Duration.ofSeconds(3))
        .method("PATCH", BodyPublishers.ofString(
                json, StandardCharsets.UTF_8))
        .build();
```

Nếu server dùng một contract khác, ví dụ `null` = đặt giá trị null nhưng **không xóa member**, phải làm theo contract đó thay vì máy móc gán ý nghĩa Merge Patch. URI trên là ví dụ cố định; với ID động, encode và tạo path segment đúng cách.

Một `HttpClient` nên được tái sử dụng trong ứng dụng để quản lý connection. Việc chọn body publisher không thay thế cấu hình connect timeout, deadline, xác thực và xử lý lỗi:

```java
// Sử dụng HttpClient được tạo dùng chung.
var response = sharedClient.send(
        request, java.net.http.HttpResponse.BodyHandlers.ofString());

if (response.statusCode() < 200 || response.statusCode() >= 300) {
    throw new IllegalStateException(
            "Update failed with HTTP " + response.statusCode());
}
```

Đoạn này giả định `sharedClient` đã được tạo trước; ví dụ tập trung vào cách gửi và đọc status. Trong sản phẩm, cần phân biệt `400`, `401`, `409`, `415`, `422`, `429` và `5xx` theo contract, không coi tất cả phản hồi ngoài 2xx là lỗi có thể retry.

## 7. Spring `RestClient` và `WebClient`

Ở Spring, serializer/message converter hoặc codec tạo byte JSON từ đối tượng. Vì thế, **cùng một DTO Java** có thể sinh JSON khác nhau khi cấu hình Jackson thay đổi.

### `RestClient`: body bị bỏ qua hay được cung cấp

Ví dụ Spring Framework 6.1+, với Jackson có trên classpath:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

RestClient client = RestClient.create("https://api.example");

// Endpoint dạng command được thiết kế để không cần request body.
client.post()
        .uri("/jobs/refresh")
        .retrieve()
        .toBodilessEntity();

ObjectMapper mapper = new ObjectMapper();
ObjectNode payload = mapper.createObjectNode();
payload.put("displayName", "Lan Anh");
payload.putNull("phone");

// PATCH có JSON Merge Patch; null sẽ là thao tác xóa theo RFC 7396.
client.patch()
        .uri("/customers/{id}", 42)
        .contentType(MediaType.parseMediaType("application/merge-patch+json"))
        .body(payload)
        .retrieve()
        .toBodilessEntity();
```

`RestClient.post().uri(...).retrieve()` không có `body(...)` biểu diễn lời gọi không cung cấp request body. Khi `body(payload)` được sử dụng, message converter chịu trách nhiệm serialize. Nếu API yêu cầu body literal `{}`, hãy gửi object rỗng rõ ràng; **không trông chờ Spring tạo `{}` chỉ vì client không gọi `body(...)`**.

Ở endpoint không trả response body, `toBodilessEntity()` là cách tiêu thụ phản hồi mà vẫn lấy status/headers. Đó là cơ chế **đọc response**, không phải cách tạo request body rỗng.

### `WebClient`: body và thời điểm request được gửi

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

WebClient client = WebClient.builder()
        .baseUrl("https://api.example")
        .build();

Mono<Void> refresh = client.post()
        .uri("/jobs/refresh")
        .retrieve()
        .bodyToMono(Void.class);

ObjectNode payload = new ObjectMapper().createObjectNode();
payload.put("displayName", "Lan Anh");
payload.putNull("phone");

Mono<Void> update = client.patch()
        .uri("/customers/{id}", 42)
        .contentType(MediaType.parseMediaType("application/merge-patch+json"))
        .bodyValue(payload)
        .retrieve()
        .bodyToMono(Void.class);
```

`Mono` trong ví dụ mô tả công việc bất đồng bộ; request thường chỉ xảy ra khi có subscription. Nếu gọi lại với `retry(...)` hoặc đăng ký subscription nhiều lần, client có thể gửi thêm request. Do đó, với thao tác cập nhật, phải xét idempotency và trạng thái attempt trước.

**Lưu ý codec:** `bodyValue(payload)` đi qua cấu hình `WebClient`, gồm các JSON encoder tương ứng. Nếu ứng dụng cấu hình codec/object mapper khác mặc định, hãy test chính xác body được sinh. Không giả định mọi `Object` hoặc `String` đều được serialize thành cùng dạng JSON.

## 8. Jackson: null, omitted và các chính sách serialize

Jackson thường serialize property có giá trị Java `null` thành JSON null nếu không có quy tắc loại bỏ đặc biệt. Nhưng cấu hình `@JsonInclude` ở lớp, property hoặc `ObjectMapper` có thể thay đổi kết quả.

Xét DTO:

```java
import com.fasterxml.jackson.annotation.JsonInclude;

record CustomerUpdateDefault(
        String displayName,
        String phone,
        Boolean marketingEnabled) {}

@JsonInclude(JsonInclude.Include.NON_NULL)
record CustomerUpdateSkipNull(
        String displayName,
        String phone,
        Boolean marketingEnabled) {}
```

Khi các thành phần là `("Lan Anh", null, null)`:

| Kiểu DTO và cấu hình | JSON điển hình |
| --- | --- |
| `CustomerUpdateDefault` với Jackson mặc định | `{"displayName":"Lan Anh","phone":null,"marketingEnabled":null}` |
| `CustomerUpdateSkipNull` | `{"displayName":"Lan Anh"}` |

Điều này **không thể xem là khác biệt về thẩm mỹ**. Với Merge Patch, DTO mặc định yêu cầu xóa `phone` và `marketingEnabled`, còn DTO `NON_NULL` yêu cầu giữ nguyên hai field đó.

### `NON_NULL` không cho phép biểu diễn đồng thời “xóa” và “không đổi”

Nếu nghiệp vụ cần phân biệt **ba trạng thái** đối với mỗi field — omitted, null, giá trị — thì một field kiểu `String` hoặc `Boolean` trong DTO thông thường là không đủ khi quy trình map input làm mất thông tin về sự hiện diện của property.

Ví dụ một DTO nhận cả `{}` và `{"phone":null}` thường có `phone == null` sau binding. Từ giá trị ấy không thể biết phía caller đã bỏ qua field hay chủ ý truyền null. Thêm `@JsonInclude(NON_NULL)` chỉ khiến **khi serialize** Jackson loại field có giá trị null; nó không khôi phục được trạng thái hiện diện ban đầu.

Khi cần giữ ba trạng thái, có thể dùng:

- **`ObjectNode`/`JsonNode`:** tự theo dõi property có mặt hay không và giá trị JSON tương ứng; phù hợp cho API patch có schema linh hoạt.
- **`Map<String, Object>`:** dùng `containsKey` để phân biệt key không có với key có value `null`; phải kiểm tra kiểu dữ liệu và validation riêng.
- **Kiểu wrapper theo dõi presence:** dùng mô hình ba trạng thái hoặc công cụ như `JsonNullable<T>` nếu dự án đã chấp nhận dependency và cấu hình Jackson tương ứng. Không đồng nhất `Optional.empty()` với “caller đã cố ý gửi JSON null”.

### Kiểm tra presence bằng Jackson tree

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

ObjectMapper mapper = new ObjectMapper();
JsonNode node = mapper.readTree(
        "{\"phone\":null,\"marketingEnabled\":false}");

System.out.println(node.has("phone"));       // true: key tồn tại
System.out.println(node.get("phone").isNull()); // true: JSON null
System.out.println(node.hasNonNull("phone")); // false
System.out.println(node.has("displayName")); // false: key bị lược bỏ
System.out.println(node.path("displayName").isMissingNode()); // true
System.out.println(node.has("marketingEnabled")); // true
System.out.println(node.get("marketingEnabled").asBoolean()); // false
```

`hasNonNull` sẽ trả `false` cho **cả** property null và property không tồn tại, nên **không thể chỉ dùng `hasNonNull` để quyết định xóa**. Muốn phân biệt, kiểm tra `has` trước rồi mới xét `get(...).isNull()`.

Với `Map`:

```java
import java.util.HashMap;
import java.util.Map;

Map<String, Object> data = new HashMap<>();
data.put("phone", null);

System.out.println(data.containsKey("phone")); // true
System.out.println(data.containsKey("email")); // false
```

Lưu ý `Map.of("phone", null)` của Java **không cho phép value null** và sẽ ném exception; dùng mutable map phù hợp hoặc Jackson tree khi cần truyền JSON null rõ ràng.

### Các chế độ inclusion khác cũng có hệ quả

- `Include.NON_NULL` bỏ property có giá trị Java null khi serialize.
- `Include.NON_EMPTY` có thể bỏ cả chuỗi rỗng, collection/map rỗng và các giá trị “empty” theo định nghĩa serializer; **nguy hiểm nếu client cần chủ ý gửi `""` hoặc `[]`**.
- `Include.NON_ABSENT` có thể bỏ absent reference như `Optional.empty()` khi Jackson được cấu hình module hỗ trợ; nó không tự tạo một cơ chế PATCH ba trạng thái.
- `Include.ALWAYS` yêu cầu inclusion theo cấu hình tương ứng, nhưng khi deserialize vào DTO thông thường, việc mất thông tin “property có mặt” vẫn là bài toán riêng.

**Quy tắc thiết kế:** DTO cho thao tác tạo mới, thay thế và patch nên có contract cụ thể, không tái sử dụng bừa một DTO với `@JsonInclude(NON_NULL)` cho mọi endpoint.


## 9. Schema, validation và thỏa thuận API

Một API client tin cậy cần biết **field nào bắt buộc**, **field nào được phép null**, và **field nào được phép lược bỏ**. Đây là ba trục độc lập:

1. **Required/presence:** property phải xuất hiện trong JSON object hay có thể vắng mặt?
2. **Nullable/value domain:** nếu property xuất hiện, `null` có phải giá trị hợp lệ không?
3. **Operation semantics:** property omitted/null/non-null sẽ làm gì đối với trạng thái hiện có?

Một schema trong OpenAPI 3.1/JSON Schema có thể mô tả hai trục đầu như sau:

```yaml
type: object
required:
  - displayName
properties:
  displayName:
    type: string
    minLength: 1
  phone:
    type:
      - string
      - "null"
  marketingEnabled:
    type: boolean
```

Theo schema này:

- `displayName` **bắt buộc có mặt** và phải là string không rỗng theo `minLength: 1`.
- `phone` **có thể vắng mặt**; nếu có mặt thì có thể string hoặc JSON null.
- `marketingEnabled` **có thể vắng mặt**; nếu có mặt phải boolean, kể cả `false`.

Schema trên **chưa quy định** việc `phone: null` có nghĩa là xóa số điện thoại hay lưu JSON null; ý nghĩa ấy phải nằm trong contract cập nhật, ví dụ “endpoint dùng JSON Merge Patch”. Với OpenAPI 3.0, biểu diễn nullable khác OpenAPI 3.1 (thường dùng `nullable: true`); không sao chép cú pháp giữa các phiên bản.

`requestBody.required` trong OpenAPI là **yêu cầu về việc cung cấp request body**, độc lập với danh sách property `required` bên trong schema. Một endpoint có request body bắt buộc nhưng cho phép object `{}` vẫn có contract khác endpoint bắt buộc field `displayName`.

### Bean Validation không tự khôi phục thông tin omitted

Ví dụ ở phía server Java:

```java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;

record CreateCustomerRequest(
        @NotBlank String displayName,
        @NotNull Boolean marketingEnabled) {}
```

Nếu controller sử dụng Bean Validation phù hợp (ví dụ `@Valid`), cả property omitted lẫn property explicit null sẽ thất bại ở các ràng buộc trên. Đó là điều hợp lý với endpoint **tạo mới có field bắt buộc**.

Nhưng nếu controller nhận `CustomerPatchRequest(String phone)`, cả `{}` lẫn `{"phone":null}` đều có thể tạo giá trị Java `phone == null`. Muốn xử lý hai trường hợp khác nhau, server cần giữ metadata về **sự hiện diện** bằng tree/map/wrapper, hoặc tách một schema patch chuyên biệt.

Đặc biệt, tránh dùng primitive `boolean` hoặc `int` trong PATCH DTO khi **omitted** phải khác `false`/`0`: primitive luôn có giá trị mặc định, dễ tạo cập nhật ngoài ý muốn.

## 10. Xử lý lỗi, retry, bảo mật và quan sát

### Phân biệt lỗi gửi body với lỗi mạng

Một request có thể thất bại ở các tầng khác nhau:

| Dấu hiệu | Cần kiểm tra |
| --- | --- |
| HTTP `400` và thông báo EOF/JSON parse | Có thực sự gửi body hợp lệ? Có lỡ gửi 0 byte với Content-Type JSON không? |
| HTTP `415 Unsupported Media Type` | `Content-Type` có đúng `application/json`, `application/merge-patch+json` hoặc định dạng server hỗ trợ không? |
| HTTP `422 Unprocessable Content` hoặc `400` kèm lỗi validation | Schema có yêu cầu property phải có mặt, không được null hoặc khác kiểu không? |
| HTTP `409 Conflict`/`412 Precondition Failed` | Trạng thái tài nguyên/phiên bản đã thay đổi; cần kiểm tra ETag, `If-Match` và contract concurrency. |
| Timeout/connection reset | Chưa chắc server **chưa xử lý** request; kết quả attempt trước có thể không xác định. |
| HTTP `2xx` nhưng trạng thái sai | Serialization đã omit property có chủ ý gửi null, hoặc server xử lý null khác contract. |

Các status trên là **ví dụ khả dĩ** theo API, không phải mapping được HTTP bắt buộc cho mọi lỗi.

### Retry đặc biệt nhạy với PATCH và POST

Nếu một `POST` tạo khách hàng bị timeout sau khi request gửi đi, gửi lại nguyên request có thể tạo bản ghi trùng. Nên dùng idempotency key **được server hỗ trợ** hoặc truy vấn trạng thái nghiệp vụ trước khi retry.

Với `PATCH`:

- JSON Merge Patch cùng nội dung thường tạo cùng trạng thái cuối khi áp dụng lặp lại trên target **không bị thay đổi bởi tác nhân khác**; nhưng server vẫn có thể sinh side effect mỗi lần hoặc xảy ra tranh chấp dữ liệu.
- JSON Patch gồm thao tác `remove` có thể **thất bại ở lần thứ hai** nếu property đã bị xóa; phép toán không mặc nhiên idempotent.
- Nếu PATCH cập nhật dữ liệu nhạy cảm, cân nhắc ETag/`If-Match` hoặc cơ chế version để ngăn ghi đè bản cập nhật mới hơn.

Retry phải có giới hạn, deadline tổng, backoff/jitter và xử lý riêng `429`/`503`. **Không tự động retry mọi request chỉ vì ngoại lệ xảy ra**. Cần kết hợp điều kiện method, body format, chính sách idempotency và khả năng xác định kết quả attempt cũ.

### Log đúng để tránh rò rỉ dữ liệu

Body chứa `null` hoặc omitted có thể mang thông tin nghiệp vụ nhạy cảm như “xóa số điện thoại”, nhưng không nên in toàn bộ body vào log mặc định. Hãy theo dõi có cấu trúc:

- Endpoint template, method, media type, status code, latency, attempt number và correlation ID.
- Số byte body được gửi; cảnh báo cho request bất thường nếu API yêu cầu nội dung khác rỗng.
- Loại lỗi: no-body, invalid JSON, validation, conflict, timeout, retry; dùng metric với nhãn giới hạn số lượng.
- Nếu cần audit sự thay đổi field, chỉ ghi **tên trường được thay đổi** hoặc thông tin được phép theo chính sách dữ liệu; che token, cookie, mật khẩu và dữ liệu cá nhân.

Khi mã hóa JSON hoặc ký số request, từng byte rất quan trọng. Body `{"phone":null}` và `{}` không tương đương, thứ tự trường/whitespace cũng có thể ảnh hưởng chữ ký nếu giao thức tính HMAC trên raw bytes. Nếu API đòi canonicalization, client và server phải dùng cùng thuật toán, cùng charset và cùng bytes thực gửi.

## 11. Kiểm thử theo tầng, từ JSON tree đến request thật

### Unit test: property omitted và explicit null

Test nhỏ với JUnit Jupiter và Jackson:

```java
import static org.junit.jupiter.api.Assertions.*;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;

class NullVsMissingTest {
    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void explicitNullDiffersFromMissingField() throws Exception {
        JsonNode missing = mapper.readTree("{}");
        JsonNode withNull = mapper.readTree("{\"phone\":null}");
        JsonNode withEmptyString =
                mapper.readTree("{\"phone\":\"\"}");

        assertFalse(missing.has("phone"));
        assertTrue(missing.path("phone").isMissingNode());

        assertTrue(withNull.has("phone"));
        assertTrue(withNull.get("phone").isNull());

        assertTrue(withEmptyString.has("phone"));
        assertTrue(withEmptyString.get("phone").isTextual());
        assertEquals("", withEmptyString.get("phone").asText());
    }

    @Test
    void patchCanRepresentDeleteAndUnchanged() {
        var object = mapper.createObjectNode();
        object.putNull("phone");

        assertTrue(object.has("phone"));   // Yêu cầu xóa (Merge Patch).
        assertFalse(object.has("email"));  // Không thay đổi email.
    }
}
```

Test serialization cho DTO nên tạo `ObjectMapper` hoặc Spring JSON codec **đúng cấu hình của ứng dụng**, thay vì một mapper mặc định riêng không đại diện thực tế.

### Integration test: quan sát raw HTTP body

MockWebServer (OkHttp) hoặc WireMock có thể đóng vai server để kiểm tra body thật, không chỉ kiểm tra object Java trước khi serialize. Ví dụ dùng MockWebServer, JUnit Jupiter và JDK client:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;

class RequestBodyWireTest {
    @Test
    void sendsLiteralJsonNullAsFourBytes() throws Exception {
        try (MockWebServer server = new MockWebServer()) {
            server.enqueue(new MockResponse().setResponseCode(200));

            var request = HttpRequest.newBuilder(
                    server.url("/payload").uri())
                    .header("Content-Type", "application/json")
                    .POST(HttpRequest.BodyPublishers.ofString(
                            "null", StandardCharsets.UTF_8))
                    .build();

            var response = HttpClient.newHttpClient().send(
                    request, HttpResponse.BodyHandlers.discarding());

            assertEquals(200, response.statusCode());

            RecordedRequest recorded =
                    server.takeRequest(2, TimeUnit.SECONDS);
            assertNotNull(recorded);
            assertEquals("application/json",
                    recorded.getHeader("Content-Type"));
            assertEquals("null", recorded.getBody().readUtf8());
        }
    }
}
```

Ví dụ yêu cầu thư viện `okhttp3:mockwebserver` và dependency kiểm thử JUnit. Để tránh phụ thuộc thời điểm hoặc mạng thật, dùng local fake server và timeout có giới hạn. Có thể tái sử dụng client ở nhiều test nếu cần kiểm tra connection pool; ở ví dụ này chỉ minh họa **byte body thực tế**.

### Ma trận test tối thiểu

| Đầu vào | Assert cần có |
| --- | --- |
| Không gọi `body(...)` / `noBody()` | Request có 0 byte content; server xử lý theo contract |
| Publisher chứa 0 byte | Không bị serializer bí mật biến thành `{}` |
| JSON literal `null` | Body thực sự là `null`; server phản hồi theo contract |
| JSON object `{}` | Body dài 2 byte và được parse thành object rỗng |
| Field omitted | JSON không có tên field; server giữ nguyên nếu contract patch quy định |
| Field explicit null | JSON có key và value null; server xóa/đặt null tùy media type |
| Chuỗi rỗng, mảng rỗng, `false`, `0` | Không bị serializer/mapper bỏ nhầm |
| Jackson `NON_NULL`/`NON_EMPTY` | Có test chứng minh không vô tình mất hành động cập nhật |
| Sai Content-Type, body 0 byte nhưng yêu cầu JSON | Server trả lỗi dự kiến, không âm thầm ghi mặc định |
| PATCH JSON Patch có `remove` được retry | Kết quả/khả năng lỗi phù hợp với giao ước idempotency |
| Timeout sau khi gửi POST | Không tạo tác dụng phụ trùng khi retry bằng cơ chế được hỗ trợ |
| Response body và request body riêng biệt | Test kiểm chứng cả chiều gửi và nhận, không nhầm `toBodilessEntity()` với request no-body |

Chỉ assert dấu `Content-Length: 0` khi giao thức/transport và contract **thực sự yêu cầu** điều đó. Từ góc nhìn API, điều bền vững hơn là kiểm tra nội dung byte, media type và hành vi bên nhận.

## 12. Bài tập tình huống: cập nhật hồ sơ khách hàng

Hệ thống có endpoint:

```http
PATCH /profiles/42 HTTP/1.1
Host: profile.example
Content-Type: application/merge-patch+json
```

Trạng thái hiện tại:

```json
{
  "displayName": "Lan",
  "phone": "0900000000",
  "marketingEnabled": false,
  "roles": ["customer"]
}
```

Người dùng muốn **đổi displayName thành “Lan Anh”, xóa số điện thoại**, không thay đổi trạng thái marketing và roles.

### Phương án đúng với JSON Merge Patch

```json
{
  "displayName": "Lan Anh",
  "phone": null
}
```

Ở đây:

- `displayName` có mặt với giá trị mới.
- `phone` có mặt với `null` để yêu cầu **xóa**.
- `marketingEnabled` bị omitted để giữ `false`.
- `roles` bị omitted để giữ mảng hiện có.

Kết quả dự kiến:

```json
{
  "displayName": "Lan Anh",
  "marketingEnabled": false,
  "roles": ["customer"]
}
```

### Những phương án sai và tại sao

1. `{}`: không thay đổi gì; tên và phone đều không được cập nhật.
2. `{"displayName":"Lan Anh"}`: đổi tên nhưng **không xóa phone**.
3. DTO có `phone == null` nhưng serialize bằng `@JsonInclude(NON_NULL)`: serializer có thể tạo ra phương án (2), gây lỗi nghiệp vụ âm thầm.
4. `{"marketingEnabled":false,"roles":[]}`: tuy `false` giống trạng thái hiện tại, `roles: []` yêu cầu **xóa tất cả vai trò** trong semantics Merge Patch. Không gửi các field không có chủ ý thay đổi.
5. Literal `null`: không diễn đạt “xóa trường phone”; đây là patch của toàn bộ giá trị tài nguyên và thường bị schema endpoint từ chối.

**Bài mở rộng:** nếu nghiệp vụ yêu cầu giữ member `phone` nhưng gán JSON null (thay vì xóa), hãy thiết kế API dùng JSON Patch hoặc một operation riêng có thể biểu diễn ý định đó, đồng thời test trạng thái tài nguyên sau khi cập nhật. Đừng dùng Merge Patch và kỳ vọng server suy diễn ý định ngược với RFC 7396.

## 13. Checklist thiết kế trước khi triển khai

- [ ] Xác định request có body hay không, và endpoint xử lý **0 byte** như thế nào.
- [ ] Phân biệt **body absent**, JSON literal `null`, `{}`, property `null` và property **omitted**.
- [ ] Định nghĩa POST/PUT/PATCH cùng **Content-Type** và semantics cụ thể; không giả định mọi PATCH đều là Merge Patch.
- [ ] Với Merge Patch, chỉ gửi field cần thay đổi; hiểu `null` là **xóa member**.
- [ ] Nếu cần lưu JSON null như một giá trị, dùng contract có thể biểu diễn điều đó, chẳng hạn JSON Patch.
- [ ] Kiểm tra Jackson `@JsonInclude`, value mặc định, nullable/required và DTO ba trạng thái.
- [ ] Đặt Content-Type đúng; không coi zero-byte input là JSON hợp lệ chỉ vì header ghi `application/json`.
- [ ] Test byte thực gửi và hành vi server đối với `""`, `[]`, `false`, `0`, null và omitted.
- [ ] Áp dụng deadline, xác thực, giới hạn retry, idempotency và kiểm soát concurrency của HTTP client.
- [ ] Theo dõi lỗi parse/schema và sự khác biệt contract mà không log body/token nhạy cảm.

### Tài liệu tham khảo

- [RFC 9110 – HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) – ý nghĩa method, content, media type và HTTP status.
- [RFC 8259 – The JavaScript Object Notation (JSON) Data Interchange Format](https://www.rfc-editor.org/rfc/rfc8259) – JSON values và literal `null`.
- [RFC 7396 – JSON Merge Patch](https://www.rfc-editor.org/rfc/rfc7396) – semantics omitted và property null khi cập nhật.
- [RFC 6902 – JavaScript Object Notation (JSON) Patch](https://www.rfc-editor.org/rfc/rfc6902) – `add`, `remove`, `replace` và giá trị null.
- [JDK `HttpRequest.BodyPublishers`](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpRequest.BodyPublishers.html) – no-body, byte array và string publishers.
- [Spring REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) – `RestClient` và message converters.
- [Spring WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html) – `WebClient` và body encoder.
- [Jackson `JsonInclude`](https://github.com/FasterXML/jackson-annotations/wiki/Jackson-Annotations) – quy tắc inclusion khi serialize.
- [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.1.html) – requestBody, JSON Schema và nullable type.
