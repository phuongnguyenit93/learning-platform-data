# Hợp đồng cho phản hồi không có body

Trong kiểm thử hợp đồng HTTP, không phải phản hồi nào cũng trả JSON hoặc văn bản. Nhiều API thông báo hoàn thành thao tác bằng **mã trạng thái và header**, không gửi response body. Ví dụ quen thuộc là `DELETE /orders/{id}` trả `204 No Content`, hoặc yêu cầu `HEAD` trả metadata của tài nguyên mà không truyền nội dung. Nếu khai báo sai trường hợp này, consumer test có thể mong một JSON không tồn tại, còn provider test có thể bỏ sót sự khác biệt quan trọng về giao thức.

Bài học thuộc phần **Hợp đồng HTTP** trong thực hành kiểm thử hợp đồng Java/Spring với Pact, Pact Broker và Spring Cloud Contract. Ta sẽ xác định chính xác ý nghĩa của “không có body”, khai báo tương tác, viết test ở consumer và provider, thiết lập dữ liệu độc lập, rồi gắn kết quả vào CI/CD để phát hiện thay đổi phá vỡ tích hợp.

## 1. “Không có body” khác gì JSON rỗng?

Body là phần nội dung thông điệp HTTP sau phần header. Một phản hồi **không có body** nghĩa là không có nội dung response được gửi. Điều này khác với một response mang nội dung hợp lệ nhưng có giá trị rỗng hoặc nhỏ.

| Phản hồi | Nội dung sau header | Có body về mặt dữ liệu? | Điều consumer quan sát được |
|---|---|---|---|
| `204 No Content` | Không có | Không | Thành công; không cần giải mã body |
| `200 OK` với `{}` | Hai ký tự `{}` | Có | Một JSON object rỗng |
| `200 OK` với `[]` | Hai ký tự `[]` | Có | Một JSON array rỗng |
| `200 OK` với `null` | Bốn ký tự `null` | Có | Giá trị JSON `null` |
| `200 OK` với `""` | Hai dấu nháy kép | Có | Chuỗi JSON rỗng |
| `200 OK` với zero-length content | Không có byte nội dung | Không có byte body | Vẫn là status `200`, với ngữ nghĩa khác `204` |

**Status code là một phần của hợp đồng.** `200` kèm zero-length content và `204` có thể đều khiến phương thức đọc body của một HTTP client trả giá trị `null`, nhưng không vì thế mà chúng tương đương. Consumer có thể kiểm tra `204` để đánh dấu xóa thành công, hoặc kiểm tra `200` để tiếp tục một nhánh xử lý khác.

Đừng dùng các cách diễn đạt mơ hồ như “trả JSON rỗng” khi thực sự muốn “không gửi body”. Một hợp đồng chính xác cần xác định status, các header cần thiết và việc consumer có kỳ vọng nội dung hay không.

## 2. Những trường hợp HTTP thường không gửi response body

| Trường hợp | Ngữ nghĩa | Điều quan trọng khi thiết kế hợp đồng |
|---|---|---|
| `204 No Content` | Server xử lý thành công, không có nội dung để gửi | Kiểm tra đúng `204`; không khai báo JSON response |
| `205 Reset Content` | Server yêu cầu user agent đặt lại giao diện nhập liệu về trạng thái ban đầu | Không gửi nội dung; consumer phải hiểu ý nghĩa của `205` |
| `304 Not Modified` | Điều kiện cache cho thấy có thể tái sử dụng bản đã lưu | Không gửi body; các header liên quan tới cache có thể rất quan trọng |
| `HEAD` với `200 OK` | Tương tự `GET` về metadata nhưng không truyền nội dung | Không có response body ngay cả khi `GET` tương ứng sẽ có body |
| `202 Accepted` | Yêu cầu được chấp nhận để xử lý, chưa chắc đã hoàn thành | Body có thể có hoặc không, tùy hợp đồng API |
| `DELETE` thành công | Thường dùng `204`; cũng có thể dùng mã khác theo API | HTTP method không tự quyết định status hoặc body |

Các trường hợp `204`, `205`, `304` và phản hồi cho `HEAD` có quy tắc riêng về việc không gửi content. Ngược lại, `202` là một ví dụ về **lựa chọn thiết kế API**: có thể trả body mô tả tiến trình hoặc không trả body. Không được suy ra “không có body” chỉ từ tên method `DELETE`, `PUT` hay `POST`.

### Ví dụ `204 No Content`

Consumer gọi:

```http
DELETE /orders/O-700 HTTP/1.1
Host: order-service.example
```

Provider đáp:

```http
HTTP/1.1 204 No Content
ETag: "order-v7"

```

Response kết thúc ngay sau phần header. `ETag` ở đây chỉ là ví dụ metadata, không bắt buộc cho mọi API xóa. Với `204`, không nên thêm JSON `{}`, chuỗi `null` hay văn bản `deleted` vào response. Theo ngữ nghĩa HTTP, server **không được gửi `Content-Length` trong phản hồi `204`**, kể cả `Content-Length: 0`; vì vậy đừng đưa header này thành kỳ vọng trong hợp đồng. Nếu API không cần `ETag`, có thể chỉ trả status.

### Ví dụ `HEAD` và `304`

```http
HEAD /reports/annual HTTP/1.1
Host: report-service.example

HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Length: 18432
ETag: "report-v3"

```

`HEAD` không có response body. Tuy vậy, header `Content-Length` **có thể phản ánh kích thước body của `GET` tương ứng**, không phải số byte được gửi trong phản hồi `HEAD`. Đừng ép nó bằng 0 chỉ vì response của `HEAD` không có nội dung.

```http
GET /reports/annual HTTP/1.1
Host: report-service.example
If-None-Match: "report-v3"

HTTP/1.1 304 Not Modified
ETag: "report-v3"
Cache-Control: private, max-age=60

```

Trong tình huống cache này, `304` không trả body; consumer có thể sử dụng bản đã lưu trước đó. Đừng nhầm `304` với phản hồi lỗi hoặc cố giải mã JSON từ chính response `304`. Những header như `ETag` và `Cache-Control` có thể là một phần quan trọng của hợp đồng nếu consumer dựa vào chúng. Khác `204`, quy tắc HTTP cho phép một số trường hợp `304` chứa `Content-Length` biểu thị độ dài của nội dung `200` tương ứng, nên cũng không mặc định ép nó bằng 0.

## 3. Thiết kế một tình huống không body có thể xác minh độc lập

Xét API minh họa của `order-service`:

```text
DELETE /orders/{orderId}

Nếu đơn tồn tại và được phép xóa:
  204 No Content, không có response body

Nếu đơn không tồn tại:
  404 Not Found
  {"code":"ORDER_NOT_FOUND"}
```

Đây là quy ước của ví dụ; một dự án khác có thể quyết định trả `204` cả khi tài nguyên đã không còn. Điều cần kiểm thử là **cam kết cụ thể đã thống nhất với consumer**.

Tách thành hai tương tác:

1. **Xóa đơn tồn tại:** provider state `order O-700 exists and can be deleted`; gửi `DELETE /orders/O-700`; kỳ vọng `204`, không cần body.
2. **Xóa đơn không tồn tại:** provider state `order O-404 does not exist`; gửi `DELETE /orders/O-404`; kỳ vọng `404` cùng mã lỗi `ORDER_NOT_FOUND` mà consumer sử dụng.

Hai tình huống không phụ thuộc nhau. Để xác minh tương tác thứ hai, không cần chạy tương tác thứ nhất để xóa đơn trước. Dữ liệu và trạng thái cần thiết phải được chuẩn bị riêng cho mỗi lần xác minh provider.

## 4. Khai báo `204` không body bằng Pact JVM

Với consumer-driven contract testing, consumer định nghĩa request thực sự gửi và response mà nó cần. Trong Pact JVM, một tương tác HTTP `204` có thể được mô tả như sau:

```java
@Pact(consumer = "checkout-app", provider = "order-service")
RequestResponsePact deleteExistingOrder(PactDslWithProvider pact) {
    return pact
        .given("order O-700 exists and can be deleted")
        .uponReceiving("delete an existing order")
            .method("DELETE")
            .path("/orders/O-700")
        .willRespondWith()
            .status(204)
        .toPact();
}
```

Ở đây, phần response chỉ khai báo `.status(204)`; **không gọi `.body(...)`**. Nếu consumer không phụ thuộc header nào, cũng không cần khai báo header đáp ứng. Request `DELETE` trong ví dụ cũng không mang body, nên không có `.body(...)` ở phần request.

Đoạn mã trên là phần định nghĩa tương tác. Để có consumer contract test thực sự, cần dùng Pact mock server và **gọi mã HTTP client của consumer**. Ví dụ với JUnit 5 và Spring `RestClient`:

```java
@Test
@PactTestFor(pactMethod = "deleteExistingOrder")
void deletesOrderWithoutReadingResponseBody(MockServer mockServer) {
    RestClient client = RestClient.builder()
        .baseUrl(mockServer.getUrl())
        .build();

    ResponseEntity<Void> response = client
        .delete()
        .uri("/orders/O-700")
        .retrieve()
        .toBodilessEntity();

    assertEquals(HttpStatus.NO_CONTENT, response.getStatusCode());
    assertNull(response.getBody());
}
```

Test rút gọn này minh họa API của Pact JVM và Spring `RestClient`; lớp test thực tế cần extension Pact JUnit 5, import, dependency và cấu hình tương ứng. Trong ứng dụng production, nên gọi một **adapter hoặc client thực của consumer** thay cho đoạn khởi tạo `RestClient` tạm thời, để test bảo vệ đúng đường đi mà mã consumer sử dụng. `toBodilessEntity()` giúp consumer xử lý các response không body mà không cố chuyển đổi nội dung sang DTO.

Hai assertion có mục đích khác nhau: status bảo đảm nhánh hành vi `204`, còn body `null` thể hiện phía client không cần đối tượng response. `assertNull(response.getBody())` **không tự chứng minh** provider thật không gửi byte nội dung; hàm `toBodilessEntity()` được thiết kế bỏ qua nội dung khi chuyển response. Pact consumer test cũng chỉ chạy với mock response được khai báo, vì vậy phải có provider verification.

### Không dùng body giả để “đủ schema”

Các khai báo sau không tương đương với việc bỏ body:

```java
// Sai ý nghĩa đối với 204: ép provider phải trả JSON object.
.willRespondWith()
    .status(204)
    .body("{}")

// Sai ý nghĩa: ký tự JSON null không phải là không có body.
.willRespondWith()
    .status(204)
    .body("null")
```

Việc đặt body `""`, biểu diễn `null` hay không khai báo body có thể được thư viện, phiên bản Pact specification và verifier xử lý khác nhau. Khi thiết kế tình huống **không có body**, cách rõ ràng nhất là không định nghĩa response body và dùng status/header diễn đạt đúng ngữ nghĩa API. Không nên dựa vào suy đoán rằng một body JSON có giá trị `null` sẽ được hiểu như thiếu body.

**Giới hạn cần nhớ:** tùy phiên bản thư viện và cách biểu diễn tương tác, việc bỏ trường body khỏi Pact có thể mang nghĩa “không đặt kỳ vọng cụ thể về body” thay vì một phép kiểm tra chặt chẽ rằng wire response có đúng zero byte. Với `204`, bản thân HTTP đã quy định không có content; nếu mục tiêu là phát hiện chính xác provider trả byte trái chuẩn, bổ sung kiểm tra HTTP thực tế ở phía provider. Không nên tuyên bố chỉ một dòng `.status(204)` đã chứng minh mọi chi tiết trên đường truyền.

## 5. Xác minh provider Spring với dữ liệu cô lập

Khi provider verification chạy, Pact cần gửi request tới ứng dụng Spring thật và so sánh response nhận được với tương tác. Provider state chuẩn bị đơn `O-700` tồn tại và đủ điều kiện xóa:

```java
@Provider("order-service")
@PactBroker
class OrderProviderPactTest {

    @BeforeEach
    void setUpTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", 8080));
    }

    @State("order O-700 exists and can be deleted")
    void orderExists() {
        fixture.resetOrders();
        fixture.insertDeletableOrder("O-700");
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

Đây là bộ khung minh họa: `fixture` là helper do dự án tự cài đặt, không phải API của Pact; bài test thực tế cần thêm import, cấu hình ứng dụng, kết nối Pact Broker và xác thực phù hợp. Nếu có tương tác `404`, cần một `@State` riêng bảo đảm `O-404` **không tồn tại**. Không được dùng thao tác xóa trong tương tác `204` để chuẩn bị dữ liệu cho tương tác `404`.

Để cô lập dữ liệu giữa các lần chạy, có thể khởi tạo dữ liệu trên database dành riêng cho test, reset state trước mỗi tương tác, hoặc dùng container/schema riêng theo nhu cầu chạy song song. Với Spring Boot chạy server thật, transaction của phương thức test không nhất thiết cùng transaction xử lý request HTTP, nên việc chỉ dựa vào rollback của test có thể không đảm bảo dữ liệu được dọn đúng cách.

### Kiểm tra trực tiếp response không chứa byte nội dung

Ngoài Pact provider verification, có thể thêm một bài kiểm tra HTTP/controller cụ thể khi yêu cầu xác nhận việc không gửi body là nghiêm ngặt. Ví dụ với Spring MockMvc:

```java
mockMvc.perform(delete("/orders/O-700"))
    .andExpect(status().isNoContent())
    .andExpect(content().bytes(new byte[0]));
```

Test này cần fixture bảo đảm `O-700` có thể xóa, và `MockMvc` phải được cấu hình cho controller thực. Kiểm tra `content().bytes(new byte[0])` xác nhận payload mà MockMvc thu được là mảng byte rỗng. Nó hữu ích cho kiểm tra hành vi ở lớp ứng dụng; nếu cần khẳng định toàn bộ xử lý HTTP ngoài container hoặc proxy, hãy dùng kiểm tra qua HTTP endpoint thực và xem cả status, header, nội dung. Không biến test riêng đó thành sự phụ thuộc thứ tự với các tương tác Pact.

Nếu response `204` có `ETag` mà consumer thật sự sử dụng, thêm header này vào hợp đồng với matcher hoặc giá trị cụ thể phù hợp; nếu `ETag` chỉ là metadata ngoài nhu cầu consumer, đừng bắt mọi phiên bản provider phải trả cùng một giá trị hard-code.

## 6. Khai báo response không body bằng Spring Cloud Contract

Spring Cloud Contract cho phép mô tả tương tác bằng DSL rồi sinh bài test phía provider cùng stub để consumer test độc lập. Với tình huống `DELETE` trả `204`, một định nghĩa Groovy DSL đơn giản như sau:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description 'Delete an existing order without response body'

    request {
        method 'DELETE'
        url '/orders/O-700'
    }

    response {
        status 204
        // Cố ý không khai báo body.
    }
}
```

Trong build Spring Cloud Contract:

1. Provider lưu định nghĩa hợp đồng trong thư mục contract được build plugin cấu hình.
2. Plugin sinh test provider, kiểm tra rằng endpoint đáp ứng request và response đã mô tả.
3. Plugin có thể sinh và xuất bản stub từ hợp đồng để consumer kiểm thử client của mình mà không cần khởi động provider.
4. Pipeline gắn test và stub với phiên bản provider tương ứng, tránh lấy nhầm stub của bản phát hành khác.

DSL không tự tạo sẵn đơn `O-700` trong database. Cần cấu hình base test, fixture hoặc cơ chế setup khác cho generated provider test để dữ liệu luôn ở trạng thái ban đầu mong đợi. Khi consumer test chạy trên stub `204`, consumer cũng không nên dùng JSON parser cho response thành công.

| Vấn đề | Pact | Spring Cloud Contract |
|---|---|---|
| Khai báo response | `.willRespondWith().status(204)`, bỏ `.body(...)` | `response { status 204 }`, bỏ `body(...)` |
| Consumer kiểm thử | HTTP client tương tác với Pact mock server | HTTP client tương tác với stub được sinh |
| Provider xác minh | Provider verification dựa trên Pact đã công bố | Generated provider tests từ định nghĩa contract |
| Chuẩn bị dữ liệu | Provider state handler `@State` hoặc fixture tương đương | Setup trong cơ sở test của generated tests |
| Quản lý phiên bản | Pact Broker lưu Pact và kết quả verification theo phiên bản | Contract và stub artifact đi cùng phiên bản build/release |

Hai công cụ đều cần hợp đồng mô tả đúng kỳ vọng consumer. Không nên thêm body chỉ để có một object cho framework giải mã khi API cố ý không gửi nội dung.

## 7. Thiết kế hợp đồng cho `HEAD` và cache `304`

Không phải mọi phản hồi không body đều là `204`. Một consumer kiểm tra metadata bằng `HEAD` cần kỳ vọng khác:

```text
Request:
  HEAD /reports/annual

Response:
  status = 200
  Content-Type = application/pdf
  ETag = "report-v3"
  không có body
```

Hợp đồng trong trường hợp này tập trung vào status và header. Nếu consumer dựa vào `Content-Length` để hiển thị kích thước tệp, có thể đưa nó vào hợp đồng, nhưng phải hiểu đó có thể là kích thước content mà một `GET` tương ứng sẽ trả. Đừng bắt HEAD phải gửi `Content-Length: 0`.

Với `304`, một tương tác độc lập cần có request điều kiện, chẳng hạn `If-None-Match`, và provider state bảo đảm tài nguyên hiện tại có cùng ETag. Nếu test `304` chỉ chạy được sau khi một test GET đã lấy cache thì chưa độc lập: hãy tự định nghĩa ETag và bản tài nguyên tương ứng ngay trong provider state.

```text
Provider state: report annual có ETag "report-v3"
Request:        GET /reports/annual
                If-None-Match: "report-v3"
Response:       304 Not Modified
                ETag: "report-v3"
                không có body
```

Nếu consumer dùng cache, `ETag` hoặc `Cache-Control` có thể quan trọng hơn body. Khai báo những header đó theo nhu cầu sử dụng thực tế và trạng thái test ổn định. Đối với trường hợp `205`, consumer cần diễn giải tín hiệu reset theo đúng hợp đồng giao diện; không tự giả định `205` và `204` có cùng ý nghĩa chỉ vì đều không gửi body.

## 8. Những lỗi thiết kế thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
|---|---|---|
| Trả `204` nhưng serialize `{}` hoặc `null` | Vi phạm ngữ nghĩa không body; client/proxy có thể xử lý không nhất quán | Trả status `204` không kèm nội dung, kiểm tra ở provider |
| Khai báo `.body("{}")` cho `204` | Buộc hợp đồng đòi JSON vốn không có | Bỏ phần body ở response |
| Chỉ assert `getBody() == null` ở consumer | Bỏ sót `200` rỗng hoặc dữ liệu bị client loại bỏ | Assert status cụ thể; kiểm tra body ở provider nếu cần |
| Mặc định `DELETE` luôn trả `204` | Không phù hợp API có `200`, `202`, `404` hoặc tình huống khác | Dựa trên thỏa thuận API, tách từng tình huống |
| Ép `Content-Length: 0` cho `204` | Tạo kỳ vọng trái quy tắc HTTP | Không gửi/không yêu cầu header này đối với `204` |
| Ép `Content-Length: 0` cho `HEAD` | Làm sai nghĩa kích thước tài nguyên | Kiểm tra header theo tài nguyên GET tương ứng nếu consumer cần |
| Dùng chung dữ liệu thay đổi giữa tương tác `204` và `404` | Test phụ thuộc thứ tự, dễ thất bại ngẫu nhiên | Chuẩn bị provider state riêng cho từng tình huống |
| Không kiểm tra header quan trọng vì response không body | Bỏ sót phá vỡ giao tiếp cache, điều hướng hoặc kiểm soát xử lý | Khai báo đúng header consumer phụ thuộc, chẳng hạn `ETag` |

Một lỗi tinh vi là thay `204` thành `200` nhưng vẫn trả không byte nội dung. Bộ giải mã body có thể không phản ánh sự khác nhau này; contract test cần kiểm tra status và hành vi ứng dụng consumer liên quan đến status. Ngược lại, đổi `204` sang `202` thể hiện việc tác vụ mới **được chấp nhận để xử lý**, chưa chắc đã hoàn thành: đây là thay đổi ngữ nghĩa dù cả hai phản hồi đều có thể không có body.

## 9. Gắn hợp đồng không body với CI/CD và phiên bản dịch vụ

Trong hệ thống nhiều dịch vụ Java/Spring, kiểm thử hợp đồng cho response không body vẫn đi theo quy trình đầy đủ:

1. **Consumer test:** chạy mã HTTP client thật với Pact mock server hoặc stub Spring Cloud Contract. Assert đúng status và các header cần thiết; không buộc deserialize JSON trong nhánh `204`.
2. **Provider verification:** chuẩn bị state độc lập, chạy tương tác trên ứng dụng provider, xác minh status và header. Bổ sung kiểm tra HTTP/controller không byte content khi cần ràng buộc nghiêm ngặt.
3. **Công bố và gắn phiên bản:** với Pact, publish hợp đồng theo phiên bản consumer và kết quả verification theo phiên bản provider lên Pact Broker; với Spring Cloud Contract, quản lý phiên bản contract/stub cùng artifact build.
4. **Kiểm tra tương thích trước triển khai:** dùng kết quả xác minh của đúng các phiên bản dự kiến chạy cùng nhau. Với Pact Broker, có thể dùng `can-i-deploy` nếu quy trình và thông tin môi trường đã được cấu hình phù hợp.

Ví dụ, phiên bản mới của `order-service` đổi `DELETE /orders/{id}` từ `204` sang `200` với `{ "deleted": true }`. Consumer cũ chỉ nhận `204` là thành công. Contract test sẽ phát hiện status không khớp trong provider verification; kết quả tương thích giữa các phiên bản có thể được ghi nhận trên Broker trước khi deploy. Nếu không quản lý phiên bản và kết quả xác minh, hợp đồng đúng nhưng cũ có thể tạo cảm giác an toàn giả.

## 10. Danh sách kiểm trước khi hoàn tất tương tác

Khi thiết kế một phản hồi không body, hãy tự kiểm tra:

1. **Status chính xác là gì?** `204`, `205`, `304`, `HEAD 200` hoặc một trường hợp API tùy biến khác đều có ngữ nghĩa riêng.
2. **Không có content thật hay chỉ là giá trị JSON rỗng?** Xác định rõ `no body` khác `{}`, `[]`, `null`, `""`.
3. **Consumer cần header nào?** Ví dụ `ETag`, `Cache-Control`, metadata liên quan; tránh ràng buộc header vô ích.
4. **DSL có vô tình thêm body?** Với Pact hoặc Spring Cloud Contract, không khai báo JSON body nếu response không chứa nội dung.
5. **Test consumer có assert status?** Không chỉ dựa vào đối tượng body là `null`.
6. **Provider state có độc lập?** Tự chuẩn bị dữ liệu cho từng tương tác, không dựa vào kết quả test chạy trước.
7. **Provider có thực sự tuân thủ giao thức?** Khi yêu cầu chặt chẽ, kiểm tra zero byte ở controller/HTTP và kiểm tra header theo quy tắc của status/method.
8. **Kết quả đã gắn đúng phiên bản?** Đảm bảo contract, verification và artifact stub trùng với phiên bản dịch vụ được kiểm tra và triển khai.

Một hợp đồng cho response không body vẫn là **hợp đồng đầy đủ**: nó xác định request, điều kiện nghiệp vụ, mã trạng thái và những metadata mà consumer sử dụng. Thiết kế rõ ràng giúp consumer không cố giải mã nội dung không tồn tại, provider tuân thủ đúng HTTP và CI/CD phát hiện sớm sự thay đổi phá vỡ tích hợp.
