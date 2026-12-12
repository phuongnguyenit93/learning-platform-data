# Hợp đồng cho phản hồi lỗi và trường hợp không có body

## 1. Hợp đồng HTTP không chỉ mô tả phản hồi 200

Khi xây dựng API bằng Spring Boot, ví dụ quen thuộc là consumer gửi `GET /products/sku-42` và provider trả HTTP 200 cùng JSON sản phẩm. Tuy nhiên, consumer còn phải xử lý nhiều kết quả khác: sản phẩm không tồn tại, dữ liệu nhập sai, tài nguyên đã bị tạo trước đó, không có quyền truy cập hoặc một thao tác thành công nhưng **không trả nội dung**.

Nếu contract testing chỉ bảo vệ phản hồi thành công có body, provider có thể vô tình đổi 404 thành 200, xóa mã lỗi ổn định hoặc trả JSON rỗng sau lệnh DELETE mà consumer vẫn tưởng mọi thứ tương thích. Những thay đổi đó ảnh hưởng hành vi giao tiếp dù DTO thành công không đổi.

**HTTP contract phải mô tả đúng status, header và sự hiện diện hoặc vắng mặt của response body theo từng tình huống.** Với Spring Cloud Contract (SCC), ta dùng DSL Groovy để mô tả các tương tác này, sinh provider tests và stub cho consumer. Với Pact, consumer cũng có thể định nghĩa interaction lỗi hoặc response chỉ có status, rồi yêu cầu provider xác minh.

Ví dụ xuyên suốt:

- `product-provider`: Spring Boot API cung cấp sản phẩm.
- `checkout-consumer`: ứng dụng đặt hàng gọi sản phẩm, có thể xóa bản nháp hoặc kiểm tra lỗi.
- `GET /products/sku-42`: thành công, trả JSON.
- `GET /products/missing`: lỗi 404 với JSON mã lỗi.
- `DELETE /products/sku-42`: thành công, trả 204 No Content.
- `POST /products`: ví dụ mở rộng cho lỗi 400 và 409.

Bài thuộc chương **DSL hợp đồng HTTP** trong module thực hành kiểm thử hợp đồng Java/Spring với Pact, Pact Broker và Spring Cloud Contract. Bạn sẽ học cách diễn đạt từng tình huống bằng DSL, tránh các assertion sai về response body, và bảo vệ logic xử lý lỗi của cả provider lẫn consumer.

Sau bài này, bạn có thể:

1. Phân biệt lỗi HTTP có JSON body và response không có body.
2. Chọn status code phù hợp với hành vi nghiệp vụ và cách consumer xử lý.
3. Viết SCC DSL cho 404, 400, 409 và 204.
4. Nhận biết khác biệt giữa không có body, body rỗng, JSON `null`, `{}` và `[]`.
5. Kiểm tra behavior bằng generated provider tests, Pact interactions và test HTTP trực tiếp.
6. Thiết kế fixture cô lập để các hợp đồng thành công/lỗi không phụ thuộc thứ tự chạy.
7. Đưa các hợp đồng lỗi vào CI/CD để phát hiện thay đổi phá vỡ tích hợp.

## 2. Chọn status code theo ý nghĩa, không theo sự tiện lợi của controller

HTTP status không phải một chi tiết trang trí. Nó có thể quyết định consumer deserialize response thành DTO nào, có retry hay không, có hiển thị lỗi nhập liệu hay yêu cầu đăng nhập lại.

| Trường hợp | Status thường dùng | Body có thể được thiết kế thế nào? | Consumer cần làm gì? |
|---|---|---|---|
| Lấy sản phẩm thành công | 200 OK | JSON sản phẩm | Deserialize DTO |
| Request sai cấu trúc/tham số | 400 Bad Request | JSON có mã lỗi và thông tin field | Hiển thị/sửa request |
| Chưa xác thực hoặc credential không hợp lệ | 401 Unauthorized | Có thể có JSON lỗi, không bắt buộc | Xử lý authentication |
| Đã xác thực nhưng không có quyền | 403 Forbidden | Có thể có JSON lỗi | Không retry vô hạn |
| Không tìm thấy tài nguyên | 404 Not Found | Có thể có JSON lỗi hoặc không body | Xử lý tài nguyên vắng mặt |
| Xung đột trạng thái nghiệp vụ | 409 Conflict | JSON mã lỗi, đôi khi kèm thông tin xung đột | Chuyển nhánh xử lý |
| Xóa tài nguyên thành công, không cần biểu diễn kết quả | 204 No Content | **Không có response body** | Chỉ kiểm tra thành công |
| Thao tác tạo tài nguyên thành công | 201 Created | Có thể có representation và Location | Lưu ID/Location nếu contract quy định |
| Yêu cầu được nhận để xử lý bất đồng bộ | 202 Accepted | Có thể có hoặc không có body | Theo dõi trạng thái nếu API có cơ chế đó |
| Lỗi bất ngờ phía server | 500 Internal Server Error | Có thể có JSON lỗi an toàn | Thông báo/retry theo policy |

Không phải mọi 404 bắt buộc có JSON body; điều đó là quyết định thiết kế của từng API. Nhưng **nếu consumer phụ thuộc vào mã lỗi JSON**, contract phải giữ được mã đó. Tương tự, không phải mọi thành công đều trả body; một lệnh DELETE thành công có thể trả 204 và consumer không nên cố đọc `ProductDto`.

### Hợp đồng về status và body phải nhất quán

Ví dụ:

```http
HTTP/1.1 404 Not Found
Content-Type: application/json

{"code":"PRODUCT_NOT_FOUND","message":"Product not found"}
```

So với:

```http
HTTP/1.1 204 No Content

```

Phản hồi đầu tiên có body và nên công bố content type. Phản hồi thứ hai không có body; không đặt body JSON, không buộc consumer giải mã nội dung không tồn tại.

## 3. Thiết kế một cấu trúc lỗi đủ ổn định để kiểm thử

Giả sử consumer cần phân biệt lỗi sản phẩm không tồn tại với lỗi nhập liệu. Một cấu trúc nhỏ, rõ nghĩa là:

```json
{
  "code": "PRODUCT_NOT_FOUND",
  "message": "Product not found"
}
```

Ở đây:

- `code` là mã máy đọc được, ổn định để consumer quyết định nhánh xử lý.
- `message` dùng để hỗ trợ quan sát hoặc hiển thị phù hợp; nếu có bản địa hóa, câu chữ có thể thay đổi.
- Các field như `traceId`, `timestamp` hoặc `instance` có thể cần cho vận hành nhưng thường mang dữ liệu động.

**Ràng buộc những gì consumer thật sự cần, tránh đóng đinh dữ liệu biến đổi.** Nếu logic consumer dựa vào `code=PRODUCT_NOT_FOUND` nhưng không phụ thuộc vào câu tiếng Anh, contract có thể so sánh chính xác `code` và chỉ kiểm tra `message` là string khi cần.

Một số hệ thống dùng `ProblemDetail` của Spring (định dạng Problem Details), ví dụ:

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/product-not-found",
  "title": "Product Not Found",
  "status": 404,
  "detail": "No product with id sku-42"
}
```

Đây là một **phương án khác**, không phải body mà các contract bên dưới mặc định sử dụng. Khi chọn `ProblemDetail`, hãy thỏa thuận tên trường, content type `application/problem+json`, các extension ổn định và mức kiểm tra cho `detail`/`instance`. Không tự trộn shape `code/message` và shape Problem Details trong cùng một interaction rồi kỳ vọng generated test vẫn có ý nghĩa.

### Những gì không nên đưa vào hợp đồng lỗi công khai

- Stack trace Java, tên database table hoặc SQL query.
- Access token, session ID và thông tin xác thực.
- File path máy chủ, nội dung cấu hình nội bộ.
- Timestamp cố định chỉ để làm test xanh.
- Một exception class name nội bộ nếu consumer không thực sự dựa vào nó.

Contract lỗi là cam kết API bên ngoài, không phải bản sao mọi chi tiết của `Exception`.

## 4. Spring Boot provider cho ví dụ tối thiểu

Để có cùng một luồng nhất quán cho tất cả contract, ta tạo controller với dữ liệu xác định. Đây là ví dụ tối giản không dùng database; trong ứng dụng thật, fixture và trạng thái dữ liệu sẽ được quản lý riêng.

```java
package com.example.product;

import java.util.Map;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/products")
public class ProductController {

    public record ProductResponse(
            String id, String name, boolean available) {}

    public record ApiError(String code, String message) {}

    @GetMapping("/{id}")
    public ResponseEntity<?> get(@PathVariable String id) {
        if (!"sku-42".equals(id)) {
            return ResponseEntity.status(HttpStatus.NOT_FOUND)
                    .body(new ApiError(
                            "PRODUCT_NOT_FOUND",
                            "Product not found"));
        }
        return ResponseEntity.ok(new ProductResponse(
                "sku-42", "Mechanical Keyboard", true));
    }

    @DeleteMapping("/{id}")
    public ResponseEntity<Void> delete(@PathVariable String id) {
        if (!"sku-42".equals(id)) {
            return ResponseEntity.notFound().build();
        }
        return ResponseEntity.noContent().build();
    }

    @PostMapping
    public ResponseEntity<?> create(
            @RequestBody Map<String, Object> input) {
        Object value = input.get("id");
        if (!(value instanceof String id) || id.isBlank()) {
            return ResponseEntity.badRequest().body(
                    new ApiError("INVALID_PRODUCT_ID",
                                 "Product id is required"));
        }
        if ("sku-42".equals(id)) {
            return ResponseEntity.status(HttpStatus.CONFLICT)
                    .body(new ApiError(
                            "PRODUCT_ALREADY_EXISTS",
                            "Product already exists"));
        }
        return ResponseEntity.status(HttpStatus.CREATED)
                .body(new ProductResponse(id, "New product", true));
    }
}
```

Những lựa chọn có chủ đích:

- GET của `missing` trả **404 + JSON** có mã lỗi.
- DELETE của `sku-42` trả **204 và không có body**.
- DELETE của ID khác trả 404 không body; API có thể chọn cách này nếu consumer không cần JSON lỗi cho thao tác xóa.
- POST có ID trống trả 400 + JSON, ID trùng trả 409 + JSON.
- GET/DELETE không thay đổi dữ liệu thật: đây là fixture tối thiểu để minh họa test không phụ thuộc thứ tự.

Controller trên không thay thế một repository/service thực tế. Khi có database, DELETE phải xóa thật hoặc đánh dấu xóa và test phải reset trạng thái trước mỗi interaction; không dùng cùng một bản ghi bị xóa làm đầu vào cho GET ở test tiếp theo.

## 5. Spring Cloud Contract DSL: mô tả lỗi 404 có JSON body

Tạo file `src/test/resources/contracts/product/get_missing_product.groovy` trong repository provider:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    name "get_missing_product"
    description "Unknown product returns a stable error code"

    request {
        method GET()
        urlPath("/products/missing")
        headers {
            accept(applicationJson())
        }
    }

    response {
        status NOT_FOUND()
        headers {
            contentType(applicationJson())
        }
        body(
            code: "PRODUCT_NOT_FOUND",
            message: "Product not found"
        )
    }
}
```

Hợp đồng này ràng buộc:

1. Consumer gọi HTTP GET đúng path.
2. Provider phản hồi status 404, không phải 200 hoặc 204.
3. Response có `Content-Type` JSON.
4. JSON chứa `code` và `message` theo ví dụ được định nghĩa.

Với contract này, nếu provider đổi `code` thành `ITEM_NOT_FOUND`, generated provider test có thể phát hiện sai khác. Nếu provider chuyển response thành HTML mặc định của một error handler, kiểm tra content type/body cũng có thể thất bại.

### Matcher linh hoạt cho nội dung thông báo

Nếu consumer chỉ phụ thuộc mã lỗi, còn message có thể được bản địa hóa, có thể nới ràng buộc **chỉ ở message**. Spring Cloud Contract hỗ trợ body matchers trong DSL, ví dụ ý nghĩa:

```groovy
response {
    status NOT_FOUND()
    headers {
        contentType(applicationJson())
    }
    body(
        code: "PRODUCT_NOT_FOUND",
        message: "Product not found"
    )
    bodyMatchers {
        jsonPath('$.message', byType())
    }
}
```

Khi dùng matcher này, `message` được kiểm tra theo kiểu thay vì bắt buộc cùng một chuỗi cụ thể; `code` vẫn là cam kết ổn định. Hãy áp dụng cấu hình matcher của phiên bản SCC trong dự án và đọc generated assertion để biết chính xác điều gì được so sánh.

Không nới toàn bộ body thành "bất kỳ JSON nào" nếu consumer cần `code`. Một matcher quá lỏng làm test xanh ngay cả khi provider đã phá vỡ nhánh xử lý lỗi.

## 6. Spring Cloud Contract DSL: HTTP 204 không có body

Tạo `src/test/resources/contracts/product/delete_existing_product.groovy`:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    name "delete_existing_product"
    description "Deleting an existing product returns no content"

    request {
        method DELETE()
        urlPath("/products/sku-42")
    }

    response {
        status NO_CONTENT()
    }
}
```

Điểm quan trọng là **không khai báo `body`** và không thêm `Content-Type: application/json` một cách máy móc. Với 204, response không mang content; client không được kỳ vọng có JSON để parse.

Đừng thay đoạn trên bằng:

```groovy
// Sai về ý nghĩa: 204 nhưng lại mô tả JSON làm response body.
response {
    status NO_CONTENT()
    body([success: true])
}
```

Nếu API cần trả `{"success": true}`, hãy chọn status phù hợp với response có body (thường là 200) và thỏa thuận contract đó; không dùng 204 đồng thời yêu cầu consumer đọc JSON.

### Phân biệt contract không khai báo body và assertion body rỗng

Trong một số cơ chế sinh test, **không khai báo body trong DSL** có thể khiến generated test chủ yếu xác minh status và các header đã khai báo, chứ không tạo một assertion độc lập kiểm tra số byte response là 0. Vì vậy, nếu cần bảo vệ nghiêm ngặt rằng provider không gửi bất kỳ nội dung nào, hãy bổ sung một HTTP integration test với assertion body rỗng và/hoặc kiểm tra trên server thực.

Ví dụ với Spring MockMvc:

```java
@SpringBootTest
@AutoConfigureMockMvc
class ProductNoContentHttpTest {
    @Autowired
    MockMvc mockMvc;

    @Test
    void deleteReturns204WithoutBody() throws Exception {
        mockMvc.perform(delete("/products/sku-42"))
                .andExpect(status().isNoContent())
                .andExpect(content().string(""));
    }
}
```

Đây là test bổ sung, không thay thế generated contract test. Nó kiểm tra đúng response qua Spring MVC boundary. Trong hệ thống dùng WebFlux, có thể dùng `WebTestClient` thay vì MockMvc.

## 7. Mở rộng DSL: lỗi 400 và 409 với request body

Lỗi 400 và 409 không nên bị gộp vào một response 200 có flag `success=false` nếu API đã thống nhất dùng status HTTP tương ứng.

### 7.1. Bad Request: ID trống

Tạo `src/test/resources/contracts/product/create_invalid_product.groovy`:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    name "create_invalid_product"

    request {
        method POST()
        urlPath("/products")
        headers {
            contentType(applicationJson())
        }
        body(
            id: "",
            name: "Keyboard"
        )
    }

    response {
        status BAD_REQUEST()
        headers {
            contentType(applicationJson())
        }
        body(
            code: "INVALID_PRODUCT_ID",
            message: "Product id is required"
        )
    }
}
```

Điều được bảo vệ: provider không chấp nhận ID rỗng, trả 400 và mã lỗi mà consumer có thể xử lý. Đây là validation nghiệp vụ ở controller mẫu; với ứng dụng dùng Bean Validation, test có thể đi qua `@Valid` và `@ControllerAdvice`.

### 7.2. Conflict: ID đã tồn tại

Tạo `src/test/resources/contracts/product/create_duplicate_product.groovy`:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    name "create_duplicate_product"

    request {
        method POST()
        urlPath("/products")
        headers {
            contentType(applicationJson())
        }
        body(
            id: "sku-42",
            name: "Keyboard"
        )
    }

    response {
        status CONFLICT()
        headers {
            contentType(applicationJson())
        }
        body(
            code: "PRODUCT_ALREADY_EXISTS",
            message: "Product already exists"
        )
    }
}
```

Tại sao tách khỏi 400? `400` thường nói request không hợp lệ, còn `409` phản ánh xung đột với trạng thái hiện tại của tài nguyên theo quy ước API. Consumer có thể cho người dùng chọn ID khác hoặc kiểm tra sản phẩm tồn tại khi nhận 409, thay vì hiển thị lỗi nhập liệu chung.

Nếu provider của bạn không có thao tác tạo product, đừng copy các contract POST vào dự án rồi coi test đỏ là lỗi framework. Chỉ tạo interaction phù hợp với endpoint thật và nhu cầu consumer đã được xác nhận.

## 8. Không có body khác với `null`, `{}`, `[]` và chuỗi trống

Đây là nhóm nhầm lẫn rất phổ biến trong Java/Spring.

| Response wire | Có body? | Ý nghĩa thường gặp |
|---|---|---|
| HTTP 204, không có payload | Không | Thao tác hoàn tất nhưng không trả representation |
| HTTP 200 với `{}` | Có: JSON object rỗng | Một object tồn tại nhưng không có field được đưa ra |
| HTTP 200 với `[]` | Có: JSON array rỗng | Danh sách có 0 phần tử |
| HTTP 200 với `null` | Có: JSON literal null | Giá trị JSON null |
| HTTP 200 với `""` | Có: JSON string rỗng | Một chuỗi JSON rỗng |
| HTTP 200 với body 0 byte | Không có payload bytes, dù status là 200 | Hành vi khác 204; phải được API thỏa thuận rõ |

Consumer có thể nhận kết quả rất khác nhau:

- `List<ProductDto>` có thể được deserialize từ `[]` thành danh sách rỗng.
- `{}` có thể tạo DTO thiếu thuộc tính, hoặc gây lỗi tùy validation/Jackson.
- `null` có thể trở thành `null` Java.
- Response 0 byte khiến body reader không có JSON để parse.
- 204 thường được HTTP client biểu diễn như thành công không có representation.

Ví dụ một API tìm kiếm **thành công nhưng không tìm thấy kết quả** thường trả 200 với `[]` nếu contract cam kết danh sách. Không tự chuyển sang 204 chỉ vì danh sách trống; consumer đang trông đợi array có thể lỗi.

Ví dụ:

```http
HTTP/1.1 200 OK
Content-Type: application/json

[]
```

Khác hẳn:

```http
HTTP/1.1 204 No Content

```

Chọn một semantics nhất quán, viết vào contract và bảo vệ bằng test. Không dùng `body: null` trong SCC với ý định diễn đạt "hoàn toàn không có response bytes"; hãy bỏ khai báo body và bổ sung kiểm tra HTTP khi cần.

## 9. Các response không có body khác: HEAD, 304 và 205

Không phải chỉ 204 mới có quy tắc không truyền nội dung.

### HEAD

HTTP HEAD dùng để lấy metadata của một representation tương ứng mà không gửi content trong response. Status có thể là 200 hoặc 404 tùy tài nguyên, và server có thể gửi những header phản ánh GET tương ứng. **Không giả định HEAD phải trả status 204**.

Nếu consumer cần HEAD, contract nên mô tả method HEAD, path, status và những header hữu ích như `ETag` hoặc `Last-Modified`; không khai báo JSON body.

### 304 Not Modified

Khi consumer gửi request có điều kiện, ví dụ `If-None-Match` trùng ETag, provider có thể trả 304. Response này không có content body; consumer nên sử dụng representation đã cache theo quy tắc HTTP cache.

```http
GET /products/sku-42 HTTP/1.1
If-None-Match: "product-v7"

HTTP/1.1 304 Not Modified
ETag: "product-v7"
```

Contract phải diễn đạt request header điều kiện và status/header response; không tạo body JSON sau 304.

### 205 Reset Content

205 báo client nên reset giao diện nhập liệu theo semantics HTTP. Nó cũng không được gửi nội dung response body. Đây là status đặc thù; không thay thế tùy tiện cho 204 sau DELETE nếu consumer không có hành vi reset tương ứng.

### Header của response không body

Không tự yêu cầu `Content-Type: application/json` khi không có representation JSON. Với 204, không đặt `Content-Length` theo cách phát sinh body; phần HTTP framework sẽ xử lý message framing. Tránh assert các header truyền tải như `Transfer-Encoding` khi chúng không thuộc cam kết mà consumer thực sự cần.

Các header metadata như `ETag` vẫn có thể mang ý nghĩa ở những response không body. Contract có thể kiểm tra chúng nếu consumer phụ thuộc vào chúng, nhưng không nhầm metadata với payload.

## 10. Generated provider tests cần có base class và test target thật

SCC đọc các contract và sinh mã kiểm thử. Trong cấu hình Spring MVC, có thể cho generated tests kế thừa base class được khởi động bằng Spring Test:

```java
package com.example.product;

import io.restassured.module.mockmvc.RestAssuredMockMvc;
import org.junit.jupiter.api.BeforeEach;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
public abstract class ContractVerifierBase {

    @Autowired
    MockMvc mockMvc;

    @BeforeEach
    void configureContractTarget() {
        RestAssuredMockMvc.mockMvc(mockMvc);
    }
}
```

Trong Gradle plugin cấu hình base class tương ứng, ví dụ:

```groovy
contracts {
    baseClassForTests = 'com.example.product.ContractVerifierBase'
}
```

Plugin/test dependency và version Spring Boot phải khớp với mode dùng MockMvc. Nếu dự án dùng WebFlux hoặc chạy HTTP server trên cổng thật, cần thay target tương ứng; không pha hai cơ chế test rồi coi lỗi khởi động là lỗi contract.

Luồng quan sát:

```mermaid
flowchart TD
    A[HTTP Contract DSL] --> B[Generate provider tests]
    B --> C[Run against Spring controller and converters]
    C --> D{Match status / headers / body?}
    D -->|Yes| E[Provider verification PASS]
    D -->|No| F[FAIL: identify response mismatch]
    A --> G[Generate stub mappings]
    G --> H[Consumer HTTP client test]
```

**Test provider xanh phải xuất phát từ các test thực sự chạy**, không phải Gradle task xanh rỗng vì DSL đặt sai thư mục hoặc task bị bỏ qua. Khi kiểm tra response không body, hãy nhớ giới hạn của generated assertions nếu DSL không tạo assertion payload.

## 11. Pact: mô tả tương tác lỗi và không body từ phía consumer

Spring Cloud Contract thường do producer quản lý hợp đồng. Pact đi theo cách consumer mô tả những tương tác thật mà nó cần và provider sau đó verify. Cả hai đều bảo vệ HTTP boundary, nhưng luồng quản lý contract và cách tạo bằng chứng khác nhau.

### Pact cho lỗi 404

Ví dụ ý nghĩa interaction trong Pact JVM:

```java
@Pact(consumer = "checkout-consumer",
      provider = "product-provider")
RequestResponsePact missingProduct(PactDslWithProvider pact) {
    return pact
            .given("product missing does not exist")
            .uponReceiving("request for a missing product")
            .path("/products/missing")
            .method("GET")
            .willRespondWith()
            .status(404)
            .headers(Map.of("Content-Type", "application/json"))
            .body(new PactDslJsonBody()
                    .stringValue("code", "PRODUCT_NOT_FOUND")
                    .stringType("message", "Product not found"))
            .toPact();
}
```

Ở đây `code` được ràng buộc bằng giá trị; `message` được mô tả là string. Consumer Pact test cần gọi client thật với mock server và xác nhận logic phân nhánh khi nhận 404, không chỉ tạo Pact file bằng DSL rồi dừng.

### Pact cho DELETE trả 204

```java
@Pact(consumer = "checkout-consumer",
      provider = "product-provider")
RequestResponsePact deleteProduct(PactDslWithProvider pact) {
    return pact
            .given("product sku-42 exists")
            .uponReceiving("delete an existing product")
            .path("/products/sku-42")
            .method("DELETE")
            .willRespondWith()
            .status(204)
            .toPact();
}
```

Không gọi `body(...)` sau `status(204)`. Nếu cần xác minh tuyệt đối body 0 byte, kiểm tra thêm với HTTP integration test bởi vì "không có matcher body" chưa chắc biến thành assertion riêng về độ dài payload trong mọi verifier/version.

Provider verification phải chuẩn bị state `product sku-42 exists` và `product missing does not exist` theo mỗi interaction. Nếu chạy với database, state handler cần tạo/xóa fixture tương ứng trước test, không phụ thuộc thứ tự các tương tác.

## 12. Consumer Spring xử lý lỗi và 204 khác nhau

Provider contract PASS không tự chứng minh consumer xử lý response đúng. Consumer nên test chính HTTP client thật với response stub/mock server.

### Đọc response thành công và phân nhánh 404

Ví dụ dùng Spring `RestClient`:

```java
public ProductDto find(String id) {
    return restClient.get()
            .uri("/products/{id}", id)
            .accept(MediaType.APPLICATION_JSON)
            .retrieve()
            .onStatus(
                    status -> status.value() == 404,
                    (request, response) -> {
                        throw new ProductNotFoundException(id);
                    })
            .body(ProductDto.class);
}
```

Ví dụ này phân nhánh theo status; nếu consumer cần dùng mã lỗi `PRODUCT_NOT_FOUND`, phần handler phải đọc body lỗi bằng mapper phù hợp rồi kiểm tra `code`. Không để consumer deserialize mọi 404 trực tiếp thành `ProductDto` và coi field null là kết quả "không tìm thấy".

Đừng tự retry mọi 400/404/409. Lỗi validation hoặc xung đột nghiệp vụ thường cần hành động khác với lỗi transient 503/timeout; retry policy phải dựa vào semantics API và tính idempotent của request.

### Với 204: chỉ đọc status, không parse ProductDto

```java
public void remove(String id) {
    ResponseEntity<Void> response = restClient.delete()
            .uri("/products/{id}", id)
            .retrieve()
            .toBodilessEntity();

    if (response.getStatusCode().value() != 204) {
        throw new IllegalStateException(
                "Unexpected delete status: " +
                response.getStatusCode());
    }
}
```

`toBodilessEntity()` thể hiện rằng consumer không mong chờ representation. Một client cố gọi `body(ProductDto.class)` sau 204 có thể nhận `null`; logic không nên tự coi `null` là một DTO hợp lệ.

Với 404 từ DELETE, API mẫu trả 404 không body. Consumer cần xử lý theo status; đừng cố đọc cùng một `ApiError` nếu contract cho thao tác DELETE không hứa body lỗi.

## 13. Test data isolation: cùng endpoint, các nhánh khác nhau

Một bộ contract test có thể chứa GET, DELETE và POST cho cùng ID `sku-42`. Nếu DELETE thật xóa record trong database test, GET thực thi sau đó có thể nhận 404, làm suite flake. Nếu POST tạo sản phẩm trùng, một lần chạy sau có thể nhận 409 thay vì 201.

Để giữ test độc lập:

1. Dùng database test riêng, không dùng dữ liệu production.
2. Tạo fixture đúng trạng thái trước mỗi interaction.
3. Reset dữ liệu sau test hoặc dùng transaction/schema riêng theo cấu hình.
4. Khi chạy song song, tránh các test sửa cùng một record và cùng một database.
5. Dùng ID riêng cho tình huống thành công, missing và conflict khi cần.
6. Nếu test cần timestamp, token hoặc UUID, dùng matcher và source dữ liệu có thể điều khiển.
7. Không dựa vào thứ tự file DSL hoặc thứ tự method do JUnit tạo.

Với Pact provider states, có thể thiết kế:

| Provider state | Fixture |
|---|---|
| `product sku-42 exists` | Insert sản phẩm sku-42 vào database test |
| `product missing does not exist` | Xóa hoặc bảo đảm không có ID missing |
| `product sku-42 already exists` | Dùng cho POST 409 |
| `product sku-42 can be deleted` | Insert bản ghi riêng để DELETE trả 204 |

SCC có thể sử dụng phương thức khởi tạo test dữ liệu ở base class/hook hoặc test setup do DSL hỗ trợ, tùy cách triển khai. Không coi annotation/provider state của Pact là một tính năng tự động có cùng cú pháp trong SCC.

## 14. Những sai lầm thường gặp với lỗi và no-content

| Triệu chứng | Nguyên nhân khả dĩ | Hướng xử lý |
|---|---|---|
| Generated contract test cho 404 nhận 200 | Controller trả mặc định 200 khi có object lỗi | Dùng `ResponseEntity` hoặc exception handler để đặt status đúng |
| 404 trả HTML thay vì JSON | Error handler mặc định/gateway khác contract | Cấu hình response lỗi phù hợp và test qua HTTP |
| 404 trả đúng mã nhưng đổi `code` | DTO/exception mapper đổi field | Giữ mã lỗi đã cam kết hoặc phối hợp migration |
| 400 trở thành 500 | Exception validation không được xử lý | Ánh xạ lỗi đầu vào thành response 400 theo policy |
| 409 bị gom thành 400 | Không phân biệt validation với conflict | Thống nhất semantics với consumer |
| 204 có JSON body trong DSL | Nhầm thành công không content với response có status success | Bỏ body hoặc chọn status phù hợp có body |
| 200 `[]` bị đổi thành 204 | Coi danh sách rỗng là không có body | Giữ array theo contract consumer cần |
| 204 test xanh nhưng vẫn nghi body bất thường | Generated test chỉ kiểm status | Thêm HTTP test assert chuỗi rỗng/không có bytes |
| 404 test lúc PASS lúc FAIL | Dữ liệu missing bị tạo bởi test khác | Cô lập fixture/provider state |
| Consumer nhận 204 rồi ném lỗi JSON parse | Client cố deserialize body | Dùng API không đọc body, ví dụ `toBodilessEntity()` |
| Consumer Pact test xanh, provider lỗi production | Chưa chạy/publish provider verification hoặc dùng version khác | Verify đúng Pact với provider build, quản lý version |
| Assertion message quá chặt | Text được localize/đổi theo dữ liệu | Ràng buộc code ổn định; matcher cho message khi phù hợp |

Khi điều tra, so sánh **HTTP status + Content-Type + body bytes thực tế** trước khi xem DTO Java. Nếu có API gateway/security filter, test ở đúng ranh giới để phát hiện response bị thay đổi trước khi consumer nhận.

## 15. Mở rộng lên CI/CD và quản lý tương thích

Một pipeline provider có thể:

```text
Contract DSL (200 / 400 / 404 / 409 / 204)
    -> generateContractTests
    -> run provider tests against Spring controller
    -> verify HTTP no-body semantics where required
    -> generate and publish versioned stubs
    -> package immutable provider artifact
```

Consumer pipeline dùng stub hoặc Pact mock server để chạy client thật, bao gồm cả nhánh lỗi. Không chỉ assert body success; cần assert client:

- Nhận 404 và trả kết quả/exception đúng.
- Phân biệt 400 và 409.
- Không parse JSON khi nhận 204.
- Không retry vô hạn với lỗi không nên retry.
- Đọc đúng `Content-Type` và error code đã cam kết.

Nếu nhóm dùng Pact Broker, consumer publish Pact cho đúng application version, provider publish verification results và dùng `can-i-deploy` trước khi deploy vào environment đích. Nếu dùng SCC stub, publish stub artifact đúng version và cho consumer pin version phù hợp. **SCC generated tests không tự động tạo ra Pact Broker verification evidence**, nên không đánh đồng hai luồng.

Với nhiều consumer versions đang chạy, thay đổi mã lỗi hoặc chuyển 404 JSON sang 404 không body có thể là breaking change dù provider unit tests vẫn xanh. Cần biết consumer nào còn phụ thuộc body lỗi trước khi đổi contract.

## 16. Bài thực hành: từ DSL lỗi đến bộ kiểm thử có ý nghĩa

Thực hành với `product-provider` và `checkout-consumer`:

1. Tạo controller Spring Boot trả GET 200 cho `sku-42`, GET 404 JSON cho `missing` và DELETE 204 cho `sku-42`.
2. Viết contract Groovy cho GET 404 với `code=PRODUCT_NOT_FOUND`.
3. Viết contract DELETE 204, không khai báo `body` hoặc `Content-Type`.
4. Bổ sung contract POST 400 khi ID trống và POST 409 khi ID trùng.
5. Cấu hình SCC verifier và base test class phù hợp; quan sát generated tests thật.
6. Chạy contract tests và ghi nhận từng interaction; không đánh dấu xanh nếu task không chạy test.
7. Cố tình đổi 404 thành 200; xác nhận contract test đỏ, rồi sửa lại.
8. Cố tình đổi `PRODUCT_NOT_FOUND` thành mã khác; quan sát test lỗi.
9. Viết HTTP test cho DELETE 204 dùng `content().string("")`.
10. Ở consumer, gọi RestClient thật với stub, kiểm tra 404 và 204 qua status/logic tương ứng.
11. Thử đổi `[]` thành no-body trong endpoint trả danh sách để tự giải thích tại sao đó là thay đổi contract.
12. Đưa test lỗi và no-content vào pipeline và giữ version artifact/stub rõ ràng.

### Ma trận kết quả để ghi

| Interaction | Status kỳ vọng | Body kỳ vọng | Provider test | Consumer test |
|---|---:|---|---|---|
| GET `/products/sku-42` | 200 | JSON product | PASS/FAIL | PASS/FAIL |
| GET `/products/missing` | 404 | JSON error code | PASS/FAIL | PASS/FAIL |
| DELETE `/products/sku-42` | 204 | Không body | PASS/FAIL | PASS/FAIL |
| POST `/products` với ID rỗng | 400 | JSON validation error | PASS/FAIL | PASS/FAIL |
| POST `/products` với ID trùng | 409 | JSON conflict error | PASS/FAIL | PASS/FAIL |

Mỗi ô PASS/FAIL phải là kết quả của phép kiểm tra thực tế trên đúng phiên bản. Test DSL chỉ mô tả cam kết; test chạy trên provider/client thật mới tạo bằng chứng.

## 17. Checklist và tự đánh giá

- [ ] Mỗi tình huống lỗi được mô tả bằng status code có ý nghĩa.
- [ ] Contract lỗi bảo vệ field máy đọc được mà consumer dùng.
- [ ] Message/timestamp/trace ID được match đúng mức độ ổn định.
- [ ] 204/304/HEAD không bị gán JSON body một cách tùy tiện.
- [ ] Phân biệt không body với `null`, `{}`, `[]` và `""`.
- [ ] Generated provider tests có chạy interaction lỗi và no-content thực sự.
- [ ] Có HTTP assertion bổ sung khi cần chứng minh body đúng 0 byte.
- [ ] Consumer dùng HTTP client thật và xử lý 404/400/409/204 đúng contract.
- [ ] Fixture cô lập, không phụ thuộc thứ tự DELETE/GET/POST.
- [ ] Hợp đồng và verification được gắn với version đúng trước release.

Các câu hỏi tự đánh giá:

1. Vì sao 404 có JSON error body và 404 không có body là hai hợp đồng khác nhau?
2. Vì sao 204 không nên khai báo `body([success: true])`?
3. Khác biệt giữa 200 trả `[]` và 204 không trả gì là gì?
4. Nếu consumer chỉ xử lý theo `code`, có nên exact-match toàn bộ `message` và `timestamp` không?
5. Tại sao một generated test xanh khi DSL bỏ body chưa đủ để kết luận body HTTP chắc chắn 0 byte?
6. Làm thế nào để DELETE contract không phá GET contract khi chạy song song?
7. Pact consumer tests và SCC provider-generated tests bảo vệ những ranh giới nào?

**Điểm cốt lõi:** phản hồi lỗi và trường hợp không body là phần thiết yếu của hợp đồng HTTP, không phải ngoại lệ ngoài phạm vi kiểm thử. Hãy mô tả status, header và body chính xác theo hành vi consumer cần; không tạo JSON ở 204, không đánh đồng body rỗng với JSON rỗng, và kiểm tra cả provider lẫn HTTP client thật. Khi đó, Spring Cloud Contract và Pact giúp phát hiện thay đổi phá vỡ giao tiếp ngay cả khi các luồng thành công 200 vẫn xanh.
