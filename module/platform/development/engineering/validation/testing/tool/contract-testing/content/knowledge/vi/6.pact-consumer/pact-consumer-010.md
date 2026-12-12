# Nhận diện request không khớp và tương tác chưa được thực thi

Một consumer contract test có thể thất bại dù ứng dụng chưa gọi provider thật. Đây không hẳn là lỗi của Pact: **Pact mock server đang kiểm tra xem HTTP client thực sự gửi request có giống kỳ vọng mà consumer đã mô tả hay không**. Nếu Order Service gọi sai đường dẫn, thiếu header, gửi body khác hoặc hoàn toàn không gọi Inventory Service, test cần chỉ ra điều đó trước khi hợp đồng được đưa tới provider.

Hai nhóm sự cố quan trọng nhất là:

1. **Request không khớp (request mismatch/unexpected request):** consumer có gửi HTTP request tới Pact mock server, nhưng request thực tế không khớp interaction mong đợi.
2. **Tương tác chưa được thực thi (unexercised/missing interaction):** một interaction được khai báo để kiểm tra nhưng không có request nào thỏa nó trong thời gian test; consumer có thể chưa gọi endpoint, gọi nhầm mock server, đi vào nhánh khác hoặc kết thúc sớm.

Hai hiện tượng có thể xuất hiện **cùng lúc**. Chẳng hạn, consumer gửi `GET /api/reservations` trong khi Pact đợi `POST /api/reservations`: mock server nhìn thấy một request ngoài kỳ vọng, còn interaction `POST` vẫn chưa được thỏa mãn. Việc chẩn đoán đúng hai vế tránh sửa sai nơi hoặc làm matcher trở nên quá lỏng.

Bài học tập trung vào Pact JVM consumer tests với **JUnit Jupiter**, Java/Spring HTTP client, phương pháp đọc kết quả match, xác định nguyên nhân và giữ những lỗi này trở thành tín hiệu đáng tin trong CI/CD. Pact Broker và provider verification được đề cập để phân biệt rõ **lỗi tại consumer mock** với **lỗi tương thích của provider thật**.

## 1. Pact mock server so khớp những gì?

Một Pact interaction HTTP thường gồm ba thành phần:

- **Mô tả và tiền điều kiện:** `uponReceiving(...)` đặt tên tình huống; `given(...)` mô tả provider state dùng khi provider verification.
- **Request kỳ vọng:** HTTP method, path, query, headers và body kèm matching rules nếu cần.
- **Response mô phỏng:** HTTP status, headers và body mà mock server trả cho request phù hợp.

Khi consumer gửi request, mock server tìm một interaction có thể khớp theo các tiêu chí đã khai báo. Nếu tìm được, mock trả response theo interaction; nếu không, mock ghi nhận yêu cầu không mong đợi hoặc khác biệt so với kỳ vọng và việc kiểm thử thường thất bại. Cách hiển thị thông báo và mã HTTP trả về khi mismatch có thể thay đổi theo **phiên bản Pact JVM và cấu hình mock server**, vì vậy không nên dùng một mã trả về cố định như dấu hiệu duy nhất để kết luận lỗi.

### Bốn nhóm kết quả cần tách biệt

| Tình huống | Consumer đã gửi request? | Đã thỏa interaction mong đợi? | Nơi cần kiểm tra đầu tiên |
|---|---|---|---|
| **Interaction matched** | Có | Có | Assertions về cách client xử lý response |
| **Request mismatched/unexpected** | Có, nhưng khác kỳ vọng | Không, đối với interaction đó | Diff giữa actual và expected request |
| **Expected interaction not exercised** | Không có request khớp; có thể không gửi gì | Không | Đường thực thi mã consumer, URL mock, nhánh điều kiện |
| **Response xử lý sai** | Có, request có thể đã khớp | Có thể có | Jackson/DTO, HTTP error mapper, logic consumer |

Đừng đánh đồng “client đã gọi URL” với “interaction đã được thỏa”. Gửi request sai path tới mock server không làm interaction đúng path trở thành đã thực thi.

## 2. Vòng đời kiểm thử trong JUnit Jupiter

Với Pact JVM dòng 4.x, consumer test thường sử dụng `PactConsumerTestExt`:

```java
@ExtendWith(PactConsumerTestExt.class)
class InventoryClientPactTest {

    @Pact(consumer = "OrderService", provider = "InventoryService")
    RequestResponsePact reservation(PactDslWithProvider builder) {
        // Định nghĩa interaction
        return builder
            .uponReceiving("a reservation request")
            .path("/api/reservations")
            .method("POST")
            .willRespondWith()
            .status(201)
            .toPact();
    }

    @Test
    @PactTestFor(pactMethod = "reservation")
    void testReservation(MockServer mockServer) {
        // Gọi HTTP adapter thực tế tới mockServer.getUrl()
    }
}
```

Ví dụ trên chỉ minh họa cách nối annotation, chưa phải contract đầy đủ của API giữ hàng. Các vai trò chính:

- `@ExtendWith(PactConsumerTestExt.class)` đăng ký extension với Jupiter.
- `@Pact` đánh dấu phương thức xây dựng contract và đặt tên consumer/provider.
- `@PactTestFor(pactMethod = "...")` chọn đúng Pact definition dùng trong test.
- `MockServer` được Pact cung cấp để test lấy base URL/port đang lắng nghe.
- `@Test` của `org.junit.jupiter.api.Test` khiến Jupiter nhận diện và thực thi test method.

Ở giai đoạn consumer test, Pact xử lý request tới mock server và kiểm tra việc các expectation được sử dụng. Việc mock trả response theo Pact **không gọi Inventory Service thật**, không kết nối database của provider và không thực thi handler `given(...)`. Provider state là cam kết về cách chuẩn bị dữ liệu khi **provider verification** chạy sau.

Một request có thể tạo mismatch ngay lúc được gửi; kiểm tra tương tác chưa được đáp ứng thường được xác định khi kết thúc vòng đời test. Vì thế thông báo lỗi có thể xuất hiện trong body/exception mà client nhìn thấy, trong log của Pact, hoặc trong failure do Jupiter extension báo sau test. Đọc **toàn bộ phần failure**, không chỉ dòng assertion đầu tiên.

## 3. Ví dụ chuẩn: interaction giữ hàng thành công

Giả sử Order Service là consumer, Inventory Service là provider. Contract đã thống nhất:

```http
POST /api/reservations HTTP/1.1
Content-Type: application/json
Accept: application/json
Idempotency-Key: order-701-reserve

{"sku":"SKU-701","quantity":2}
```

Provider được kỳ vọng trả:

```http
HTTP/1.1 201 Created
Content-Type: application/json

{"reservationId":"res-701","status":"RESERVED"}
```

Trong test này, `sku` và `quantity` được cố định để xác minh consumer gửi đúng sản phẩm/số lượng. `status=RESERVED` là giá trị mang ý nghĩa nghiệp vụ nên kiểm tra chính xác. `reservationId` có thể thay đổi ở provider thật, nên chỉ cần matcher về loại/định dạng nếu consumer không phụ thuộc giá trị tuyệt đối.

### 3.1. HTTP adapter thật của consumer

Dùng Spring `RestClient` (Spring Framework 6.1+) để minh họa. Constructor nhận base URL để test chuyển sang Pact mock server mà không thay phần logic HTTP:

```java
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

record ReserveRequest(String sku, int quantity) {}
record ReservationResponse(String reservationId, String status) {}

final class InventoryClient {

    private final RestClient http;

    InventoryClient(String baseUrl) {
        this.http = RestClient.builder()
            .baseUrl(baseUrl)
            .build();
    }

    ReservationResponse reserve(
            String sku, int quantity, String idempotencyKey) {

        return http.post()
            .uri("/api/reservations")
            .contentType(MediaType.APPLICATION_JSON)
            .accept(MediaType.APPLICATION_JSON)
            .header("Idempotency-Key", idempotencyKey)
            .body(new ReserveRequest(sku, quantity))
            .retrieve()
            .body(ReservationResponse.class);
    }
}
```

Đoạn mã minh họa dùng cùng đường xử lý serialization, headers và response mapping trong cả test và production. Với hệ thống thật, client có thể được inject `RestClient.Builder`, authentication, timeout và interceptor; cần bảo đảm test sử dụng **mã adapter thật**, không tự viết một request khác chỉ để khớp Pact.

### 3.2. Pact definition và JUnit Jupiter test

Ví dụ với Pact JVM/JUnit 5; import được trình bày để làm rõ thành phần cần dùng:

```java
import au.com.dius.pact.consumer.MockServer;
import au.com.dius.pact.consumer.Pact;
import au.com.dius.pact.consumer.dsl.PactDslJsonBody;
import au.com.dius.pact.consumer.dsl.PactDslWithProvider;
import au.com.dius.pact.consumer.junit5.PactConsumerTestExt;
import au.com.dius.pact.consumer.junit5.PactTestFor;
import au.com.dius.pact.core.model.RequestResponsePact;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;

import java.util.Map;

import static org.junit.jupiter.api.Assertions.*;

@ExtendWith(PactConsumerTestExt.class)
class InventoryClientPactTest {

    @Pact(consumer = "OrderService", provider = "InventoryService")
    RequestResponsePact reserveTwoUnits(PactDslWithProvider builder) {
        return builder
            .given("SKU-701 has at least two units available")
            .uponReceiving("a valid reservation request")
            .path("/api/reservations")
            .method("POST")
            .headers(Map.of(
                "Content-Type", "application/json",
                "Accept", "application/json",
                "Idempotency-Key", "order-701-reserve"
            ))
            .body(new PactDslJsonBody()
                .stringValue("sku", "SKU-701")
                .integerValue("quantity", 2))
            .willRespondWith()
            .status(201)
            .headers(Map.of("Content-Type", "application/json"))
            .body(new PactDslJsonBody()
                .stringType("reservationId", "res-701")
                .stringValue("status", "RESERVED"))
            .toPact();
    }

    @Test
    @PactTestFor(pactMethod = "reserveTwoUnits")
    void clientSendsExpectedRequest(MockServer mockServer) {
        InventoryClient client = new InventoryClient(mockServer.getUrl());

        ReservationResponse actual =
            client.reserve("SKU-701", 2, "order-701-reserve");

        assertNotNull(actual);
        assertEquals("RESERVED", actual.status());
        assertFalse(actual.reservationId().isBlank());
    }
}
```

Test có hai tầng xác minh: **Pact** so request với interaction và trả response theo hợp đồng; **JUnit assertions** kiểm tra adapter consumer đọc và sử dụng dữ liệu đúng. Một test chỉ gọi mock server rồi bỏ qua kết quả có thể không phát hiện lỗi map response vào DTO.

Nếu test chạy và request khớp, Pact tạo artifact JSON theo cấu hình thư mục của dự án (ví dụ `build/pacts` hoặc `target/pacts`). Artifact đó được dùng cho bước provider verification; không nên hiểu nó là bằng chứng provider đã tương thích nếu mới chạy consumer mock test.

## 4. Request không khớp là gì? Đọc “expected” và “actual”

Hãy cố ý sửa adapter để gọi sai đường dẫn:

```java
// Sai: thiếu chữ "s" ở cuối "reservations"
return http.post()
    .uri("/api/reservation")
    .contentType(MediaType.APPLICATION_JSON)
    .accept(MediaType.APPLICATION_JSON)
    .header("Idempotency-Key", idempotencyKey)
    .body(new ReserveRequest(sku, quantity))
    .retrieve()
    .body(ReservationResponse.class);
```

Trong khi Pact vẫn mong đợi:

```text
Expected:
  method = POST
  path   = /api/reservations

Actual:
  method = POST
  path   = /api/reservation
```

Đây là **minh họa phần diff cần tìm**, không phải bản chép nguyên văn log do một phiên bản Pact cụ thể in ra. Mock có thể báo không tìm được matching interaction, liệt kê request chưa được nhận diện, hoặc nêu các khác biệt theo tiêu chí. Client cũng có thể ném exception vì mock trả error response khi request không khớp.

Nguyên nhân nằm ở **request consumer thực tế**, không phải ở response mà consumer muốn nhận. Sửa path trong adapter nếu contract đúng với API đã thống nhất. Nếu provider chính thức dùng `/api/reservation`, hợp đồng mới là thứ sai: nhóm phải xác minh tài liệu API và điều chỉnh Pact có chủ đích.

### 4.1. Các tiêu chí có thể gây mismatch

| Tiêu chí | Pact mong đợi | Consumer thực gửi | Hướng điều tra |
|---|---|---|---|
| HTTP method | `POST` | `GET` | Nhầm operation hoặc HTTP client method |
| Path | `/api/reservations` | `/api/reservation` | Sai route, prefix, slash, proxy path |
| Query | `?includeDetails=true` | `?includeDetails=false` | Sai parameter/giá trị hoặc encode |
| Header bắt buộc | `Content-Type: application/json` | `text/plain` | Serializer hoặc cấu hình header |
| Header nghiệp vụ | `Idempotency-Key: order-701-reserve` | Thiếu header | Client quên gắn khóa/đổi interceptor |
| Body field | `sku=SKU-701` | `sku=SKU-702` | Mapping request DTO sai |
| Body type | `quantity=2` (number) | `quantity="2"` (string) | Serializer sai kiểu |
| Body cấu trúc | `{"sku": "...", "quantity": 2}` | Đổi field thành `amount` | Contract hoặc DTO trôi lệch |
| Body null/vắng mặt | Có `sku` | Bỏ `sku` | Quy tắc null/serialization và input mapping |
| Media type và body | JSON object | Form URL encoded | Message converter không như dự kiến |

**Path, query, headers và body không phải một chuỗi duy nhất cần giống từng ký tự.** Pact có các quy tắc so khớp theo từng phần. Chẳng hạn JSON object không nhất thiết phải có cùng thứ tự field hay cùng whitespace. Nhưng một field bị đổi tên hoặc kiểu dữ liệu sai vẫn là thay đổi có thể phá vỡ consumer/provider.

## 5. Phân biệt mismatch, unexpected request và missing interaction

Ba nhãn thường được nhìn thấy cùng nhau trong log hoặc báo cáo, nhưng mô tả những khía cạnh khác nhau:

- **Mismatch:** có khác biệt giữa request quan sát được và một interaction kỳ vọng gần nhất hoặc có thể so sánh.
- **Unexpected request:** mock nhận một request không được contract hiện hành cho phép/không thể gán vào interaction phù hợp.
- **Missing/unused interaction:** interaction được định nghĩa nhưng không có request khớp trước khi test kết thúc.

Với một request sai path, mock có thể vừa ghi nhận unexpected request **vừa** báo expected interaction chưa được thỏa. Đây không phải hai lỗi độc lập cần sửa theo hai hướng: sửa route có thể giải quyết cả hai.

### 5.1. Ma trận chẩn đoán theo hiện tượng

| Quan sát trong test report | Cách diễn giải ưu tiên | Bước tiếp theo |
|---|---|---|
| Có HTTP request ở mock nhưng method/path sai | Request mismatch | So method/path contract với adapter |
| Mock thấy request với body khác | Request mismatch | So request DTO, serialization và matcher |
| Mock thấy lời gọi dư sau khi interaction đã thỏa | Unexpected extra request | Kiểm tra retry, interceptor hoặc lời gọi lặp |
| Không thấy request nào tới mock | Unexercised interaction | Kiểm tra base URL, nhánh code, cache, exception sớm |
| Có request sai path và expected interaction chưa dùng | Mismatch + missing | Khắc phục request sai; đừng tạo một interaction phụ để “hứng” request lỗi |
| Pact match thành công nhưng assertion DTO fail | Lỗi xử lý response ở consumer | Kiểm tra deserialize, mapping và assertion |
| Consumer Pact test xanh, provider verification đỏ | Provider không đáp ứng Pact hoặc state/test setup sai | Điều tra provider verification, không sửa consumer test tùy tiện |

Những thông báo cụ thể khác nhau theo phiên bản mock server, transport và cách IDE hiển thị exception. Chẩn đoán dựa vào **bằng chứng request đã gửi và interaction chưa được thỏa** thay vì chỉ tên exception.

## 6. Một interaction chưa được thực thi: không có request khớp

Giả sử contract quy định Order Service phải gọi Inventory Service để giữ hàng. Nhưng do lập trình sai, consumer kết thúc sớm:

```java
ReservationResponse reserveForOrder(
        String sku, int quantity, String key) {

    // Lỗi minh họa: trả kết quả giả, không gọi InventoryClient.
    return new ReservationResponse("local-placeholder", "RESERVED");
}
```

Nếu test Pact chỉ gọi phương thức này mà không có HTTP request tới mock, việc assert `status=RESERVED` có thể thành công. Tuy nhiên, interaction `reserveTwoUnits` vẫn **chưa được thực thi**. Một consumer contract test đúng phải phát hiện contract mong đợi chưa được dùng.

Ví dụ cố ý viết test sai để thấy rủi ro:

```java
@Test
@PactTestFor(pactMethod = "reserveTwoUnits")
void problematicTest(MockServer mockServer) {
    // Đã có Pact mock server, nhưng không dùng URL của nó.
    ReservationResponse result =
        new ReservationResponse("local-placeholder", "RESERVED");

    assertEquals("RESERVED", result.status());
    // Assertions xanh nhưng interaction dự kiến vẫn không được gọi.
}
```

Khi vòng đời kiểm thử được xác minh đầy đủ bởi extension, interaction chưa được sử dụng cần được báo lỗi. Không nên chỉ xem “dòng assert đã chạy” là tiêu chuẩn thành công; hãy đọc cả kết quả Jupiter và phần kiểm tra của Pact.

### 6.1. Những nguyên nhân thường gặp

1. **Early return:** validation tại consumer trả về trước khi gọi remote API.
2. **Đi vào nhánh không gọi provider:** feature flag, nhánh cache hit, circuit breaker mở, hoặc điều kiện business khác.
3. **Lỗi trước khi gửi HTTP:** serializer, input validation hoặc cấu hình authentication ném exception ngay.
4. **Sai base URL:** adapter gọi service thật hoặc một stub khác thay vì `mockServer.getUrl()`.
5. **Mock nhầm lớp:** test mock `InventoryClient` ở cấp unit test, khiến không có HTTP request thật nào đi qua.
6. **Test không đợi thao tác bất đồng bộ:** test method kết thúc trong khi reactive stream, future hoặc callback chưa phát request.
7. **Test wiring sai:** Spring bean dùng base URL cũ, hoặc `@PactTestFor` không trỏ đúng definition.
8. **Có request nhưng không khớp:** request gửi vào mock vẫn không thỏa một interaction nào; lúc này thường có thêm unexpected/mismatch report.

Cần phân biệt lỗi thứ tám với trường hợp “không gửi gì”. Với trường hợp thứ tám, có actual request để đối chiếu. Với các trường hợp 1–7, quan trọng nhất là chứng minh **tại sao đường code gửi HTTP không chạy**.

## 7. Không nhầm với test chưa được JUnit chạy

Một tương tác không được thực thi **trong test đã chạy** khác với tình huống **test method không hề được Jupiter phát hiện**.

Ví dụ dễ nhầm:

```java
// Sai trong Jupiter test class nếu import nhầm JUnit 4:
import org.junit.Test;
```

Trong khi test class khai báo `@ExtendWith(PactConsumerTestExt.class)` dành cho Jupiter, import nhầm `org.junit.Test` có thể khiến engine khác chạy test hoặc không kích hoạt Jupiter extension như mong đợi. Nếu build không báo test nào được chạy, đừng kết luận “Pact mock đã xác minh và không thấy request”. Khi đó **chưa có bằng chứng** rằng test contract đã được thực thi.

Checklist kiểm tra trước khi đọc mismatch:

- Có báo cáo Jupiter chạy đúng test class và test method hay không?
- Import có phải `org.junit.jupiter.api.Test`?
- Gradle có `useJUnitPlatform()`, hoặc Maven Surefire có cấu hình/phiên bản phù hợp?
- `PactConsumerTestExt` đã được đăng ký?
- `@PactTestFor(pactMethod = "...")` có tên method trùng `@Pact` tương ứng?
- `MockServer` có thực sự được inject và có URL được sử dụng trong adapter?
- Có phần báo cáo “tests run = 0” hoặc “test skipped” không?

Một pipeline pass nhưng không phát hiện test có thể tạo **false confidence** nghiêm trọng hơn một mismatch rõ ràng.

## 8. Lỗi query, URL encoding và base URL

### 8.1. Nhầm path với query

Pact phân biệt đường dẫn và tham số query. Với API:

```http
GET /api/products/SKU-701?warehouse=HCM&includeStock=true
Accept: application/json
```

Nếu contract mô tả `path("/api/products/SKU-701")` cùng query mong đợi, việc client gửi `includeStock=false` có thể là mismatch dù response JSON trông tương tự.

Khi tìm lỗi:

- So sánh request URL đầy đủ từ HTTP client và phần method/path/query trong interaction.
- Kiểm tra tham số bị thiếu, bị thêm hoặc có giá trị khác.
- Kiểm tra URI encoding: khoảng trắng, dấu cộng, dấu phần trăm và ký tự Unicode có thể được client encode.
- Không giả định thứ tự query string phải giống hệt từng ký tự; hãy dựa vào quy tắc matching của Pact và ngữ nghĩa các tham số.
- Không thay toàn bộ query matcher thành wildcard chỉ để qua test nếu consumer cần một giá trị cụ thể.

Một path đúng nhưng base URL sai (ví dụ `http://localhost:8080` thay vì mock port động) là **một loại lỗi routing của test**: có thể không có request nào đến Pact mock. Đây thường là nguyên nhân của “expected interaction not exercised”, không phải mismatch do Pact quan sát.

### 8.2. Context path và reverse proxy

Ứng dụng thật có thể được triển khai dưới `/inventory` qua API gateway, trong khi controller chỉ lắng nghe `/api/reservations`. Khi test client trực tiếp với Pact mock, cần thống nhất **hợp đồng tại ranh giới nào**:

- Consumer thật gọi gateway với prefix `/inventory` thì test có thể cần bao gồm prefix.
- Consumer thật gọi trực tiếp service với path `/api/reservations` thì contract nên phản ánh ranh giới đó.
- Không tự xóa prefix trong Pact cho “tiện” nếu production client thực sự gửi nó.
- Nếu gateway sửa đường dẫn, test gateway hoặc cấu hình route ở lớp riêng; Pact consumer test chỉ chứng minh request tại ranh giới mà nó mô phỏng.

## 9. Header mismatch: bắt buộc, động và bí mật

Một request có thể đúng method/path/body nhưng sai header:

```text
Expected:
  Content-Type: application/json
  Accept: application/json
  Idempotency-Key: order-701-reserve

Actual:
  Content-Type: text/plain
  Accept: application/json
  Idempotency-Key: (missing)
```

Vì vậy, cần kiểm tra cấu hình HTTP client, message converter, interceptor, authentication và các giá trị sinh động.

**Nguyên tắc kiểm tra:**

- Tên HTTP header không phân biệt chữ hoa/chữ thường.
- Giá trị header có cú pháp riêng; không thể coi mọi header đều là chuỗi có thể thay thế tùy ý.
- `Content-Type: application/json` khác về ý nghĩa với `text/plain`, nhưng tham số media type có thể cần quy tắc tương thích phù hợp.
- `Idempotency-Key` có thể là giá trị sinh theo order trong production; test nên dùng giá trị xác định hoặc matcher phù hợp với định dạng đã cam kết.
- Không đặt bearer token thật, cookie phiên, API key hoặc thông tin cá nhân trong Pact artifact hay log CI.

Nếu Pact đang đòi đúng token của một lần chạy cũ, đó là hợp đồng **quá chặt** về giá trị động. Nhưng nếu bỏ hoàn toàn kiểm tra header xác thực/idempotency dù consumer phụ thuộc vào nó, hợp đồng có thể **quá lỏng**. Lựa chọn matcher cần dựa trên cam kết thật, không dựa trên mong muốn làm test xanh.

## 10. Body mismatch: kiểu dữ liệu, trường và matching rules

Trong JSON, một request sau **không tương đương** request kỳ vọng khi contract yêu cầu `quantity` là integer:

```json
{
  "sku": "SKU-701",
  "quantity": "2"
}
```

`quantity` đã thành chuỗi. Mismatch có thể chỉ ra sự khác nhau giữa `expected: 2` và `actual: "2"`. Cần xem record/DTO, Jackson annotation, custom serializer hoặc dữ liệu đầu vào.

Một thay đổi khác:

```json
{
  "productId": "SKU-701",
  "quantity": 2
}
```

Nếu contract yêu cầu `sku`, việc gửi `productId` là lỗi mapping đáng chú ý. Không nên chữa bằng matcher cho phép thiếu mọi trường.

### 10.1. Exact value và matcher

Trong DSL Pact JVM, ví dụ:

```java
new PactDslJsonBody()
    .stringValue("sku", "SKU-701")
    .integerValue("quantity", 2)
```

`stringValue` và `integerValue` diễn đạt các giá trị mẫu cụ thể dùng làm expectation. Với response động có thể sử dụng:

```java
new PactDslJsonBody()
    .stringType("reservationId", "res-701")
    .stringValue("status", "RESERVED")
```

Ở đây ID có thể thay đổi vì chỉ cần phù hợp kiểu, nhưng trạng thái phải đúng giá trị đã cam kết. Chi tiết cú pháp matcher tùy Pact DSL và phiên bản đang sử dụng; phải phân biệt các helper tạo **matcher theo kiểu** với helper yêu cầu **giá trị cụ thể** khi đọc diff.

Không nên diễn giải “mọi field của response đều phải đúng từng byte”. Với JSON object, thứ tự thuộc tính và whitespace thường không có nghĩa; matcher theo cấu trúc được dùng để tránh thất bại không cần thiết. Ngược lại, việc đổi `code=INSUFFICIENT_STOCK` thành `code=INVALID_QUANTITY` là breaking change thực sự nếu client phân nhánh theo code đó.

### 10.2. Vắng mặt, null và giá trị mặc định

Ba body này có thể có hành vi khác nhau:

```json
{}
```

```json
{"quantity": null}
```

```json
{"quantity": 0}
```

Nếu client serialization bỏ field khi giá trị null, trong khi contract yêu cầu field hiện diện, test phải phát hiện. Ngược lại, với API cho phép một field tùy chọn được bỏ qua, không nên mặc định bắt buộc nó chỉ vì một JSON mẫu có nó. Những quy ước này phải được thỏa thuận giữa consumer và provider, không thể đoán chỉ từ kiểu Java primitive/wrapper.

## 11. Request dư: retry, interceptor hoặc code gọi hai lần

Một tình huống tinh vi: consumer gửi đúng request lần đầu, mock trả response như Pact, rồi client gửi lại **cùng request lần thứ hai**. Khi contract chỉ mô tả một interaction, lời gọi thứ hai có thể được ghi nhận là request không mong đợi, hoặc dẫn tới mismatch tùy cách mock server quản lý các interaction đã sử dụng.

Nguyên nhân có thể là:

- Retry interceptor tự động thử lại khi gặp status hoặc timeout.
- Consumer vừa gọi trong service vừa gọi thêm trong một listener.
- Một callback được đăng ký hai lần.
- Một HTTP client ghi nhận request rồi tự động redirect và gửi request tiếp.
- Test gọi adapter hai lần nhưng chỉ mô tả một interaction.
- Circuit breaker/fallback gọi một service khác hoặc cùng service theo đường thay thế.

**Không phải lúc nào thêm một interaction giống hệt để cho test pass cũng đúng.** Hãy xác định hợp đồng thực sự cần **một hay nhiều lời gọi**. Nếu request tạo tác động phụ như giữ hàng, lời gọi thừa có thể gây duplicate reservation. Khi có retry được phép, cần chính sách idempotency và test stateful ở provider để bảo đảm an toàn.

Đừng giả định mọi Pact consumer test có thể dùng như một kịch bản state machine nhiều bước. Mục tiêu chính là các interaction tại ranh giới API; quan hệ về side effect, số lần ghi và cạnh tranh đồng thời cần integration/scenario test bổ sung. Nếu cần nhiều interaction trong một test, cách mô tả, matching và ordering phải được thiết kế rõ theo khả năng của phiên bản Pact sử dụng.

## 12. Đừng nhầm response mapping failure với request mismatch

Giả sử request đã khớp Pact, mock trả:

```http
HTTP/1.1 201 Created
Content-Type: application/json

{"reservationId":"res-701","status":"RESERVED"}
```

Nhưng client deserialize JSON vào record sai:

```java
// Sai so với response: field trong DTO tên là "id"
record ReservationResponse(String id, String status) {}
```

Nếu cấu hình Jackson cho phép field không nhận diện và dữ liệu thiếu, `id` có thể thành null; nếu strict, client có thể ném exception. Trong cả hai trường hợp, **request đã có thể match thành công**. Lỗi nằm ở cách consumer xử lý response, không phải ở method/path/header request.

Do đó test nên assert cả kết quả consumer đọc được:

```java
ReservationResponse result =
    client.reserve("SKU-701", 2, "order-701-reserve");

assertNotNull(result);
assertEquals("RESERVED", result.status());
assertNotNull(result.reservationId());
```

Nếu test chỉ xác minh rằng lời gọi HTTP đã xảy ra, nó có thể không bắt được lỗi mapping response thành DTO hoặc logic nghiệp vụ đọc sai field.

### Dấu hiệu phân biệt

| Biểu hiện | Có thể request đã match? | Hướng tìm lỗi |
|---|---|---|
| Pact báo method/path/body mismatch | Không | HTTP request thực tế |
| Mock báo expected interaction chưa được dùng | Chưa có request khớp | Routing, nhánh consumer hoặc request sai |
| Pact không báo request mismatch, Jackson ném deserialize exception | Có | DTO, mapper, Content-Type, body response |
| Assertions về domain result fail | Có | Mapping và logic xử lý response |
| Provider verification fail sau khi consumer test xanh | Consumer mock đã match | Provider response/state hoặc Pact compatibility |

Một exception từ Spring RestClient không đủ để kết luận mismatch: nó có thể là lỗi xử lý status 4xx/5xx, lỗi parse response hoặc lỗi kết nối. Hãy đối chiếu log Pact và HTTP request trước.

## 13. Đọc mismatch report theo quy trình có thứ tự

Khi test đỏ, chẩn đoán theo các bước dưới đây thay vì thay bừa Pact hoặc adapter.

### Bước 1 — Khẳng định test thực sự chạy

Xem số test đã chạy, test method và engine. Nếu `tests run = 0` hoặc test bị skip, xử lý JUnit/Gradle/Maven trước.

### Bước 2 — Khẳng định consumer gọi đúng mock server

Kiểm tra base URL trong client test có đến từ `mockServer.getUrl()` không. Nếu client được tạo qua Spring context, kiểm tra URL được inject vào đúng bean và đúng thời điểm, không dùng giá trị cache từ một context cũ.

### Bước 3 — Đọc interaction được mong đợi

Xác định `consumer`, `provider`, `uponReceiving(...)` và `given(...)`, sau đó lấy:

- Method và path.
- Query, header bắt buộc.
- Request body và matching rules.
- Response giả lập mà client sẽ nhận khi request match.

Nếu đang chạy nhánh lỗi, bảo đảm test gắn `@PactTestFor` với đúng method Pact. Đừng đọc interaction của đường thành công khi test đang phát request hết hàng.

### Bước 4 — Lấy actual request và diff theo thứ tự

So method/path trước, sau đó query, header và body. Một sai khác rõ ràng như `POST` thành `GET` thường giải thích toàn bộ failure; không cần điều tra Jackson response khi request chưa match.

Ví dụ bảng ghi chú chẩn đoán:

| Thuộc tính | Expected | Actual | Nhận định |
|---|---|---|---|
| Method | `POST` | `POST` | Khớp |
| Path | `/api/reservations` | `/api/reservations` | Khớp |
| Header `Idempotency-Key` | `order-701-reserve` | Thiếu | Mismatch có nguyên nhân cụ thể |
| Body `quantity` | 2 (integer) | 2 (integer) | Khớp |
| Body `sku` | `SKU-701` | `SKU-701` | Khớp |

Không cần sửa body nếu nguyên nhân là header thiếu. Việc này giữ contract có tính chẩn đoán cao.

### Bước 5 — Phân loại nguyên nhân thuộc phía nào

- **Consumer sai:** adapter không thực hiện API đã thỏa thuận. Sửa adapter/serialization.
- **Pact sai:** contract lạc hậu, do test mô tả nhầm API. Chỉ sửa sau khi đối chiếu cam kết với provider và consumer thực tế.
- **Matcher quá chặt:** expectation ràng buộc giá trị runtime không thuộc hợp đồng. Dùng matcher ngữ nghĩa hơn, không bỏ hẳn kiểm tra.
- **Test setup sai:** base URL, JUnit extension, feature flag, seed data phía consumer, hoặc test không chờ reactive execution. Sửa test setup.
- **Không thể phân biệt:** lưu diff và xác nhận giao diện với nhóm provider thay vì tự ý thay đổi contract theo response mong muốn.

### Bước 6 — Chạy lại đúng lớp test và tiếp tục tới provider verification

Sau khi giải quyết consumer mismatch/unexercised interaction, chạy lại consumer test; kiểm tra Pact artifact tương ứng. Khi Pact được publish, provider verification mới kiểm tra provider thật có đáp ứng expectation hay không. Một consumer Pact test xanh **chưa** chứng minh provider đã tương thích.

## 14. Những tình huống thử âm giúp hiểu rõ cơ chế

Hãy dùng một bản sao bài thực hành hoặc branch thử nghiệm để lần lượt đưa vào những lỗi đơn giản. Không nên giữ các lỗi này trong mã production.

| Thử nghiệm cố ý | Dự kiến quan sát | Kết luận học được |
|---|---|---|
| Đổi method client từ `POST` sang `GET` | Unexpected/mismatched request, expected `POST` chưa thỏa | Request match có xét HTTP method |
| Đổi path thành `/api/reservation` | Diff path, interaction cũ chưa được dùng | Endpoint là phần quan trọng của contract |
| Đổi `quantity` sang chuỗi `"2"` | Body type mismatch khi Pact đòi integer | Không thể chỉ nhìn JSON hiển thị |
| Bỏ `Idempotency-Key` | Header mismatch | Header nghiệp vụ là một phần interaction |
| Không gọi `client.reserve(...)` | Expected interaction không được thực thi | Jupiter assertions không thay thế Pact verification |
| Gửi request tới URL provider thật | Mock server không nhận request; có thể có kết nối tới bên ngoài | Base URL phải được inject từ Pact mock |
| Gọi client hai lần thay vì một lần | Request dư hoặc mismatch tùy mock | Retry/call count cần được thiết kế |
| Đổi tên response DTO field | Request có thể khớp nhưng assert/deserialize fail | Consumer xử lý response là lớp kiểm tra riêng |
| Sửa response trong Pact mà không sửa provider | Consumer test có thể vẫn xanh với mock mới | Provider verification là bắt buộc để biết tương thích thật |

Với mỗi thử nghiệm, nên ghi lại **expected request, actual request, loại failure, nguyên nhân và cách sửa đúng**. Kỹ năng đọc kết quả quan trọng hơn việc nhớ chính xác một tên exception vốn có thể thay đổi theo phiên bản thư viện.

## 15. Tránh những cách “sửa” làm mất giá trị hợp đồng

**Bỏ yêu cầu một interaction được sử dụng chỉ để test xanh.** Nếu một Pact definition không còn cần thiết, hãy xóa hoặc chuyển nó có chủ đích cùng logic consumer. Không nên giữ một test “contract” không gọi ranh giới HTTP rồi coi đó là bằng chứng tương thích.

**Mở rộng tất cả matcher thành “bất kỳ”.** Matcher kiểu `stringType` chỉ phù hợp khi consumer phụ thuộc kiểu nhưng không phụ thuộc giá trị cụ thể. Với trạng thái hoặc mã lỗi, matcher quá lỏng có thể bỏ qua thay đổi phá vỡ.

**Sửa Pact cho giống request sai một cách tự động.** Nếu client đang thiếu header bắt buộc, sửa Pact để bỏ header sẽ che lỗi. Cần xác nhận giao diện chính thức và điều consumer phụ thuộc trước.

**Mock chính HTTP adapter đang cần kiểm tra.** `when(inventoryClient.reserve(...)).thenReturn(...)` có ích cho unit test của business service, nhưng không phải consumer contract test tại ranh giới HTTP. Không có request nào đi qua Pact mock.

**Bỏ qua extra request do retry.** Với API có side effect, lời gọi thừa có thể tạo giao dịch trùng. Điều tra retry và idempotency thay vì thêm response giả vô hạn vào stub.

**So sánh byte-by-byte các giá trị không mang ý nghĩa.** Header runtime, timestamp, UUID, thứ tự field JSON và whitespace có thể thay đổi hợp lệ. Pact matcher phải mô tả **cam kết thực tế**, không cố định giá trị tình cờ.

**Coi consumer test pass là tương thích hệ thống.** Provider cần verify Pact; Pact Broker cần kết quả với đúng phiên bản consumer/provider để hỗ trợ `can-i-deploy`. Nếu provider verification chưa chạy hoặc thiếu state, tương thích chưa được chứng minh.

## 16. Quan hệ với provider verification và Pact Broker

Sau khi consumer test match tất cả interaction cần thiết, Pact artifact được tạo cho provider dùng để xác minh. Một vòng đời minh họa:

```mermaid
flowchart TD
    A[Consumer JUnit Jupiter test] --> B{Request match Pact mock?}
    B -->|Không| C[Chẩn đoán actual vs expected request]
    B -->|Có| D{Mọi interaction yêu cầu đã dùng?}
    D -->|Không| E[Kiểm tra nhánh không gọi, URL, async và lời gọi dư]
    D -->|Có| F[Assert consumer xử lý response]
    F --> G[Publish Pact kèm consumer version]
    G --> H[Provider verification với provider states]
    H --> I{Provider thực đáp ứng Pact?}
    I -->|Không| J[Điều tra provider/state/response]
    I -->|Có| K[Publish verification result]
    K --> L[Đánh giá can-i-deploy trước triển khai]
```

**Consumer mismatch** nghĩa là client chưa gửi request phù hợp với kỳ vọng được mô tả trên mock. **Provider verification mismatch** nghĩa là provider thật chưa trả đúng expectation khi verifier thực thi interaction với dữ liệu state tương ứng. Hai loại thất bại cần được báo cáo riêng để xác định đúng nhóm chịu trách nhiệm.

Pact Broker có thể lưu Pact và kết quả verification theo phiên bản/branch, rồi giúp đánh giá khả năng triển khai của tổ hợp phiên bản. Broker **không** sửa mismatch và **không** suy ra tương thích cho những interaction chưa được mô tả hoặc provider chưa xác minh.

Với Spring Cloud Contract, tư tưởng kiểm tra request/response và stub tương tự ở mức mục tiêu, nhưng cơ chế khai báo, sinh test và kiểm soát interaction khác Pact. Không nên lấy thông báo mismatch hoặc annotation của một framework áp vào framework kia.

## 17. Ghi log và báo cáo CI sao cho có thể hành động

Trong CI, một dòng “contract test failed” không đủ để người phát triển biết cần làm gì. Một báo cáo hữu ích nên chứa:

- Test class/method, tên consumer/provider và mô tả `uponReceiving(...)`.
- Phiên bản Pact JVM/JUnit Jupiter và commit/build đang chạy.
- Danh sách interaction mong đợi nhưng chưa được thỏa, nếu có.
- Actual HTTP method/path/query và khác biệt header/body quan trọng.
- Dạng failure: request mismatch, unexpected request, missing interaction, hay client assertion/deserialize.
- Tên artifact Pact, phiên bản consumer và trạng thái publish/verification tách biệt.
- Hướng dẫn tái hiện bằng test cụ thể, không cần khởi chạy provider thật.

**Bảo mật log:** loại bỏ `Authorization`, cookie phiên, API key, thông tin cá nhân và dữ liệu khách hàng. Không tự động dump mọi request body vào CI log nếu body có thể chứa thông tin nhạy cảm. Có thể lưu log chi tiết đã được redacted trong artifact kiểm thử có quyền truy cập hạn chế và thời hạn lưu trữ phù hợp.

Để test ổn định:

1. Dùng cổng mock server động và `mockServer.getUrl()`.
2. Cô lập cấu hình, feature flags và nhánh cache có thể ngăn HTTP call.
3. Không phụ thuộc vào thứ tự Jupiter test methods.
4. Với client bất đồng bộ, chờ đúng kết quả và xử lý timeout có giới hạn để không kết thúc trước khi request được gửi.
5. Ghim phiên bản Pact/JUnit phù hợp với build, tránh nâng cấp ngầm.
6. Không publish một Pact cũ hoặc artifact sinh từ build đã không chạy đúng consumer tests.
7. Để provider thực hiện verification riêng và công bố kết quả theo đúng version.

Một CI build chỉ nên được coi là vượt cổng consumer contract khi test **thực sự chạy**, interaction được kiểm tra thành công và assertions về cách client xử lý response đáp ứng kỳ vọng.

## 18. Checklist chẩn đoán nhanh

- [ ] JUnit Jupiter đã phát hiện và chạy test method tương ứng.
- [ ] `PactConsumerTestExt` được đăng ký; `@PactTestFor` chọn đúng `@Pact` definition.
- [ ] Client đang gọi mock server qua `mockServer.getUrl()`, không gọi provider thật.
- [ ] Test đi qua HTTP adapter production của consumer, không mock chính adapter đó.
- [ ] Đã so actual và expected method/path, sau đó query/header/body.
- [ ] Đã phân biệt request không khớp với interaction không nhận request nào.
- [ ] Nếu có unexpected request, đã kiểm tra lời gọi dư, retry, redirect và interceptor.
- [ ] Nếu interaction chưa được sử dụng, đã kiểm tra early return, cache, feature flag, exception trước HTTP và async execution.
- [ ] Đã phân biệt mismatch request với lỗi deserialize/logic xử lý response.
- [ ] Matcher chỉ nới lỏng những phần biến động hợp lệ; mã lỗi/trạng thái quan trọng vẫn đủ chặt.
- [ ] Không dùng token, credential hoặc dữ liệu nhạy cảm thật trong contract/log.
- [ ] Pact artifact chỉ được xử lý theo kết quả test hợp lệ và gắn với version consumer tương ứng.
- [ ] Sau consumer test, provider verification được chạy trên ứng dụng provider thật với state cô lập.
- [ ] CI không đánh đồng “tests run = 0”, “consumer mock test pass” và “provider compatible”.

**Kết luận:** request mismatch trả lời câu hỏi **“consumer đã gửi điều gì khác với hợp đồng?”**; interaction chưa được thực thi trả lời **“vì sao kỳ vọng này chưa có request nào thỏa?”**. Tách hai câu hỏi, kiểm tra actual so với expected, rồi đối chiếu đường code HTTP client và vòng đời JUnit Jupiter sẽ giúp sửa đúng nguyên nhân. Pact có giá trị cao nhất khi test buộc consumer **thực sự đi qua ranh giới HTTP**, giữ matcher đúng mức cam kết và tiếp tục đưa hợp đồng đã xác minh cục bộ tới provider verification cùng cổng tương thích CI/CD.
