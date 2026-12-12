# Phân biệt tích hợp thành phần với tích hợp giữa các hệ thống

> **Chương:** Phạm vi và mục tiêu  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`  
> **Bối cảnh:** Thiết kế kiểm thử tích hợp để xác minh tương tác thực giữa API, service, database, messaging và phụ thuộc bên ngoài; thực hành JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để bộ test ổn định trong CI.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Nhận diện **ranh giới của đối tượng được kiểm thử** (system under test, viết tắt là SUT) để phân biệt kiểm thử tích hợp thành phần với kiểm thử tích hợp giữa các hệ thống.
2. Chọn cách dựng môi trường, phụ thuộc thật hoặc giả lập và điểm quan sát phù hợp cho từng phạm vi.
3. Viết kịch bản kiểm thử có bằng chứng về dữ liệu và tương tác, thay vì chỉ xác nhận một hàm trả về đúng giá trị.
4. Giải thích vì sao transaction, messaging bất đồng bộ và cô lập dữ liệu ảnh hưởng đến độ tin cậy của kiểm thử trong CI.

## 1. Hai phạm vi tích hợp khác nhau ở đâu?

**Kiểm thử tích hợp thành phần** (*component integration testing*) kiểm tra cách các thành phần bên trong một hệ thống phối hợp qua ranh giới của chúng. Ví dụ: HTTP controller gọi application service, service kiểm tra quy tắc nghiệp vụ, repository ghi vào PostgreSQL. Mục tiêu là tìm lỗi ở cách nối các thành phần: ánh xạ dữ liệu, cấu hình dependency injection, truy vấn, transaction hoặc xử lý lỗi.

**Kiểm thử tích hợp giữa các hệ thống** (*system integration testing*) kiểm tra cách **hai hay nhiều hệ thống có ranh giới vận hành hoặc hợp đồng giao tiếp riêng** trao đổi và xử lý dữ liệu. Ví dụ: hệ thống Đơn hàng phát sự kiện `order.created` qua Kafka; hệ thống Kho nhận sự kiện và tạo bản ghi giữ hàng. Mục tiêu là phát hiện lỗi tại hợp đồng và tương tác liên hệ thống: định dạng thông điệp, xác thực, tương thích phiên bản, truyền nhận, retry, trùng lặp, tính nhất quán cuối cùng và hành vi khi một bên không sẵn sàng.

Điểm quyết định là **ranh giới kiểm thử và các thành phần/hệ thống thực sự tham gia**, không phải tên công cụ. Dùng Testcontainers để chạy PostgreSQL thật không tự động biến một bài kiểm thử thành kiểm thử giữa các hệ thống. Tương tự, gọi REST không mặc nhiên là kiểm thử liên hệ thống: REST controller và service có thể vẫn thuộc một ứng dụng.

```mermaid
flowchart LR
    subgraph A[Hệ thống Đơn hàng]
        C[Order API] --> S[Order Service]
        S --> R[Order Repository]
        R --> D[(Order DB)]
        S --> P[Event Publisher]
    end
    P --> K[(Kafka)]
    K --> I[Inventory Consumer]
    subgraph B[Hệ thống Kho]
        I --> V[Inventory Service]
        V --> ID[(Inventory DB)]
    end
```

Trong sơ đồ, luồng `Order API → Order Service → Order Repository → Order DB` là một ví dụ điển hình về **tích hợp thành phần** bên trong hệ thống Đơn hàng. Luồng `Order Service → Kafka → Inventory Consumer → Inventory DB` trở thành **tích hợp giữa các hệ thống** khi bài kiểm thử chạy cả hệ thống Đơn hàng và hệ thống Kho thật trong môi trường kiểm thử, phát giao dịch và xác nhận kết quả phía Kho.

### Bảng so sánh

| Tiêu chí | Tích hợp thành phần | Tích hợp giữa các hệ thống |
|---|---|---|
| **Đối tượng** | Hai hoặc nhiều lớp, module, adapter hoặc thành phần trong một SUT | Hai hoặc nhiều SUT có trách nhiệm/hợp đồng vận hành riêng |
| **Ranh giới** | Controller–service, service–repository, service–broker adapter… | API hệ thống A–API hệ thống B, producer A–consumer B, ứng dụng–cổng thanh toán thực trong sandbox… |
| **Phụ thuộc cần chạy thật** | Những thành phần nội bộ và hạ tầng cần chứng minh hành vi, như DB hoặc broker | Các hệ thống tham gia, cùng hạ tầng và đường truyền thực tế theo phạm vi đã chọn |
| **Điểm xác nhận** | HTTP status, dữ liệu DB, event được publish, quy tắc transaction | Phản hồi/dữ liệu ở **hệ thống nhận**, trạng thái nghiệp vụ xuyên hệ thống, xử lý retry và lỗi truyền thông |
| **Lỗi thường gặp** | Sai mapping JPA, cấu hình bean, rollback thiếu, câu SQL lỗi | Sai schema hoặc version, 401/403, timeout, duplicate event, lệch trạng thái giữa các bên |
| **Chi phí chạy** | Thường thấp hơn; dễ chạy thường xuyên trên pull request | Thường cao hơn vì có nhiều tiến trình, phụ thuộc và bước dàn dựng dữ liệu |
| **Độ ổn định** | Dễ kiểm soát nếu dữ liệu và hạ tầng cô lập | Cần kiểm soát mạng, thời gian hội tụ, trạng thái của nhiều hệ thống |

> **Lưu ý về thuật ngữ:** “Component test” trong một số cách tổ chức test pyramid có thể chỉ bài kiểm thử một service với các cổng ra được stub. Bài này dùng **“kiểm thử tích hợp thành phần”** để chỉ việc kiểm tra tương tác **giữa các thành phần thật trong phạm vi một hệ thống**. Luôn ghi rõ ranh giới và những phụ thuộc nào đang chạy thật để tránh tranh luận chỉ dựa vào tên gọi.

## 2. Phân loại bằng một luồng nghiệp vụ cụ thể

Giả sử nền tảng bán hàng có hai hệ thống độc lập:

- **Order System** nhận yêu cầu tạo đơn, lưu `orders`, phát `order.created`.
- **Inventory System** tiêu thụ sự kiện, kiểm tra tồn kho và ghi `reservations`.

Các kịch bản sau có mức độ tích hợp khác nhau:

| Kịch bản | Thực sự chạy gì? | Phân loại và lý do |
|---|---|---|
| Gọi `OrderService` với repository giả, kiểm tra `save()` được gọi | Một class và mock | **Unit test**; chưa chứng minh tương tác với repository/DB thật. |
| Gửi `POST /api/orders` qua Spring MVC, service và JPA ghi PostgreSQL thật | Các thành phần Order System + DB thật | **Tích hợp thành phần**; kiểm tra chuỗi xử lý bên trong hệ thống Đơn hàng. |
| Order System phát event vào Kafka thật, không khởi động Inventory System | Order System + broker thật | **Tích hợp thành phần/hạ tầng tại phía gửi**; đã xác nhận publish nhưng chưa kiểm chứng bên nhận. |
| Order System gọi một WireMock giả lập Inventory API | Order System + bộ mô phỏng HTTP | **Kiểm thử adapter/hợp đồng tại phía gọi**; hữu ích nhưng chưa chứng minh Inventory System thực tương tác đúng. |
| Chạy Order System, Kafka và Inventory System; tạo đơn rồi thấy `reservation` trong Inventory DB | Hai hệ thống thật + broker + các DB | **Tích hợp giữa các hệ thống**; kiểm tra hành vi qua ranh giới hệ thống. |
| Người dùng duyệt UI, thanh toán, giao hàng và nhận email ở nhiều hệ thống | Toàn bộ hành trình người dùng | **End-to-end test**; có thể bao gồm tích hợp liên hệ thống, nhưng phạm vi lớn hơn. |

Một bài kiểm thử có thể kiểm tra **nhiều loại tương tác**. Cách gọi tên nên bám vào **mục tiêu và ranh giới chính**: test phát thông điệp đúng từ Order System khác với test xác nhận Inventory System xử lý thông điệp đó thành công.

## 3. Thiết kế mục tiêu, đầu vào và phép xác nhận

### 3.1. Với tích hợp thành phần

Trước khi viết test, xác định: điểm vào (controller hoặc application service), các thành phần nào phải chạy thật, phụ thuộc nào có thể thay thế và kết quả nghiệp vụ cần quan sát. Ví dụ về phép kiểm tra giá trị:

- Gửi request hợp lệ → nhận `201 Created` **và** có bản ghi `orders` tương ứng trong PostgreSQL.
- Gửi yêu cầu trùng `externalRef` → nhận `409 Conflict`, không tạo bản ghi thứ hai.
- Một bước lưu thất bại → kiểm tra transaction không để lại dữ liệu dở dang.
- Publisher được nối với broker thật → thông điệp có key, header và payload đúng; nếu chưa chạy consumer của hệ thống khác thì chỉ kết luận được về phía phát.

Nếu chỉ kiểm tra status `201` mà không quan sát DB, test có thể bỏ sót lỗi lưu trữ. Ngược lại, nếu chỉ hỏi repository có gọi `save()` thì ta mới chứng minh tương tác với mock, chưa kiểm tra ánh xạ ORM và database thật.

### 3.2. Với tích hợp giữa các hệ thống

Cần xác định hợp đồng và kết quả ở **cả hai đầu ranh giới**:

1. **Nguồn:** Hệ thống A tạo đơn, ghi mã tham chiếu duy nhất và gửi request hoặc event.
2. **Đường giao tiếp:** HTTP, Kafka hoặc giao thức đang sử dụng; kiểm tra schema, version, key, headers, auth và routing cần thiết.
3. **Đích:** Hệ thống B tiếp nhận, áp dụng nghiệp vụ và ghi nhận kết quả quan sát được.
4. **Tình huống bất thường:** timeout, lỗi tạm thời, gửi lại, event trùng, thông điệp không tương thích, hệ thống B khởi động muộn.
5. **Tiêu chí hoàn thành:** Ví dụ “trong 15 giây kể từ lúc tạo đơn, Inventory System có đúng một reservation mang mã đơn đó ở trạng thái `RESERVED`”.

Đặt assertion trên trạng thái nhận được ở hệ thống B giúp phát hiện lỗi mà việc kiểm tra “Kafka đã nhận message” không thể phát hiện: consumer deserialize sai schema, bị từ chối quyền truy cập, xử lý xong nhưng không commit hoặc xử lý sự kiện lặp thành hai reservation.

## 4. Ví dụ JUnit: tích hợp thành phần với Spring và PostgreSQL thật

Giả định Order System là ứng dụng Spring Boot có `POST /api/orders` nhận JSON `externalRef`, `sku`, `quantity`, phản hồi `201` khi tạo đơn; Flyway/Liquibase hoặc cơ chế khởi tạo schema của ứng dụng tạo bảng `orders` có cột `external_ref`. Fixture của test cần chuẩn bị SKU hợp lệ `SKU-001`. Đoạn sau là **mẫu cần điều chỉnh tên endpoint, schema và fixture theo dự án**, không phải mã chạy độc lập khi thiếu ứng dụng Order System.

```java
import java.util.UUID;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Testcontainers
@SpringBootTest
@AutoConfigureMockMvc
class OrderComponentIntegrationTest {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry properties) {
        properties.add("spring.datasource.url", postgres::getJdbcUrl);
        properties.add("spring.datasource.username", postgres::getUsername);
        properties.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;

    private final String ref = "it-" + UUID.randomUUID();

    @Test
    void createOrderPersistsThroughHttpServiceAndJpa() throws Exception {
        mvc.perform(post("/api/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {"externalRef":"%s","sku":"SKU-001","quantity":2}
                    """.formatted(ref)))
            .andExpect(status().isCreated());

        Integer rows = jdbc.queryForObject(
                "select count(*) from orders where external_ref = ?",
                Integer.class, ref);
        assertEquals(1, rows);
    }

    @AfterEach
    void cleanOrder() {
        jdbc.update("delete from orders where external_ref = ?", ref);
    }
}
```

Đây là **tích hợp thành phần** vì `MockMvc` đi qua Spring MVC, service và lớp truy cập dữ liệu trong **một ứng dụng**; PostgreSQL do Testcontainers khởi tạo là hạ tầng thật. `MockMvc` mô phỏng request ở tầng servlet mà không cần mở cổng HTTP của server; bài test **không** kiểm chứng kết nối mạng hoặc giao tiếp với hệ thống Kho.

Fixture `SKU-001` phải được tạo một cách xác định, chẳng hạn qua script dữ liệu test. Trong ứng dụng có nhiều bảng liên quan, cleanup phải xóa đúng thứ tự hoặc dùng database/schema cô lập cho từng bài. UUID hạn chế đụng mã khi chạy song song, nhưng tự nó không thay thế cho việc dọn dữ liệu hay cô lập state.

Không nên mặc định rằng gắn `@Transactional` lên mọi bài kiểm thử sẽ giải quyết được việc cleanup. Rollback của transaction do Spring TestContext quản lý có thể áp dụng cho xử lý đồng bộ trong cùng luồng giao dịch của test, nhưng **không bao trùm** công việc trên tiến trình khác, request HTTP tới server riêng hoặc message đã được consumer khác commit. Cần xác nhận ranh giới transaction thực tế của ứng dụng.

## 5. Ví dụ JUnit: kiểm thử tích hợp Order System ↔ Inventory System

Môi trường test chạy **cả hai ứng dụng**, Kafka, database Order và database Inventory. Test tạo đơn qua API của Order System rồi truy vấn API của Inventory System. Hai biến môi trường `ORDER_SERVICE_URL` và `INVENTORY_SERVICE_URL` trỏ đến các endpoint nội bộ trong môi trường test. Hợp đồng ví dụ: `POST /api/orders` nhận `externalRef`; Inventory cung cấp `GET /api/reservations?orderRef=...` trả JSON có `orderRef` và `status`.

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.UUID;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;

import static org.awaitility.Awaitility.await;
import static org.junit.jupiter.api.Assertions.assertEquals;

class OrderInventorySystemIntegrationTest {
    private final HttpClient http = HttpClient.newHttpClient();
    private final ObjectMapper json = new ObjectMapper();
    private final String orderUrl = System.getenv("ORDER_SERVICE_URL");
    private final String inventoryUrl = System.getenv("INVENTORY_SERVICE_URL");

    @Test
    void newOrderEventuallyCreatesOneInventoryReservation() throws Exception {
        String ref = "it-" + UUID.randomUUID();
        HttpRequest createOrder = HttpRequest.newBuilder()
                .uri(URI.create(orderUrl + "/api/orders"))
                .header("Content-Type", "application/json")
                .POST(HttpRequest.BodyPublishers.ofString(
                        "{\"externalRef\":\"" + ref
                        + "\",\"sku\":\"SKU-001\",\"quantity\":2}"))
                .build();

        HttpResponse<String> created =
                http.send(createOrder, HttpResponse.BodyHandlers.ofString());
        assertEquals(201, created.statusCode());

        await().atMost(Duration.ofSeconds(15))
                .pollInterval(Duration.ofMillis(250))
                .untilAsserted(() -> {
                    HttpRequest getReservation = HttpRequest.newBuilder()
                            .uri(URI.create(inventoryUrl
                                    + "/api/reservations?orderRef=" + ref))
                            .GET().build();
                    HttpResponse<String> response = http.send(
                            getReservation, HttpResponse.BodyHandlers.ofString());

                    assertEquals(200, response.statusCode());
                    JsonNode reservation = json.readTree(response.body());
                    assertEquals(ref, reservation.path("orderRef").asText());
                    assertEquals("RESERVED", reservation.path("status").asText());
                });
    }
}
```

Điểm khác biệt là assertion cuối được thực hiện **qua API của Inventory System**, chứng minh Order → Kafka → Inventory đã hoạt động tới trạng thái nghiệp vụ đích. Test dùng `Awaitility` vì consumer xử lý bất đồng bộ; `Thread.sleep(5000)` không chứng minh hệ thống hội tụ và thường làm CI chậm, chập chờn. Thời hạn 15 giây là ví dụ: cần hiệu chỉnh từ SLO và đặc tính của môi trường, không nâng tùy tiện để che lỗi.

Bài ví dụ mới khẳng định có reservation ở trạng thái `RESERVED`; để xác minh **“đúng một”**, API/hợp đồng thực tế cần cho phép đếm hoặc liệt kê reservation theo `orderRef`, rồi assert số lượng bằng một. Cần bổ sung test gửi lại cùng event để kiểm chứng idempotency. Với môi trường có authentication, service discovery hoặc endpoint khác, hãy dựng đúng cấu hình và điều chỉnh request; các endpoint trên chỉ là hợp đồng giả định của bài.

## 6. Những điểm kỹ thuật quyết định độ tin cậy

### 6.1. Phụ thuộc thật, giả lập và hợp đồng

Tổ chức test theo câu hỏi cần trả lời. Nếu cần xác minh JPA mapping hoặc SQL, hãy chạy database tương ứng thật (thường qua Testcontainers). Nếu cần kiểm tra serialize/publish event qua Kafka, hãy dùng broker thật trong test. Nếu cần kiểm tra **tích hợp thực với Inventory System**, phải có một môi trường chạy phiên bản Inventory System thích hợp; WireMock mô phỏng đáp án dự kiến chỉ chứng minh Order System hành xử đúng với **hợp đồng được mô phỏng**.

Mock/stub vẫn có giá trị để tạo tình huống lỗi hiếm gặp hoặc tránh gọi dịch vụ có chi phí. Hãy ghi rõ trong tên và tài liệu test rằng bài test chỉ kiểm chứng adapter hay contract phía gọi, sau đó bổ sung bài test liên hệ thống với provider thật ở cấp phù hợp. Không dùng một mock đã cấu hình để kết luận nhà cung cấp thực sự tương thích.

### 6.2. Transaction, outbox và dữ liệu nằm ở đâu

Trong một hệ thống, lỗi thường nằm ở phạm vi transaction: service lưu hai bản ghi, bản ghi sau thất bại thì bản ghi đầu có bị rollback hay không? Với hai hệ thống, **không giả định có một transaction ACID duy nhất** kéo qua HTTP/Kafka và hai database. Dòng xử lý có thể cần outbox, idempotency, retry, dead-letter topic hoặc saga/compensation tùy kiến trúc.

Ví dụ test một lần tạo đơn thành công nhưng Inventory tạm dừng; khi Inventory chạy lại, sự kiện phải được xử lý và reservation xuất hiện mà không tạo bản ghi trùng. Chọn phép kiểm chứng dựa trên đảm bảo của hệ thống (at-least-once, idempotent consumer, v.v.), không tự suy ra “exactly once” chỉ vì broker đang được cấu hình một tùy chọn giao hàng.

### 6.3. Fixture và cô lập dữ liệu

Fixture tốt cần xác định rõ điều kiện ban đầu và có thể chạy lại nhiều lần: sản phẩm có tồn kho, mã tham chiếu duy nhất, trạng thái ban đầu của order và reservation. Với test tích hợp thành phần, có thể reset DB/container hoặc cleanup theo giao dịch. Với test liên hệ thống, phải làm sạch **cả hai phía** hoặc tạo tenant/namespace/test-id riêng và đảm bảo eventual processing của lần trước không ảnh hưởng lần sau.

Không để các test trong CI phụ thuộc thứ tự, cùng sửa một hàng cố định hoặc dùng dữ liệu có sẵn trong môi trường staging chia sẻ. Khi chạy song song, cần đặt namespace, topic/group, schema hoặc tài nguyên theo run nếu kiến trúc cho phép. Xử lý cả nhánh thất bại để không để lại thông điệp đang chờ và reservation treo.

### 6.4. Quan sát lỗi bất đồng bộ

Test liên hệ thống thường thất bại do thời gian hội tụ. Tối ưu cho bằng chứng: polling có timeout hữu hạn, assertion có thông điệp rõ, log correlation ID, trạng thái producer/consumer, thông tin trace, offset hoặc event key. Không chờ một khoảng cố định rồi hy vọng dữ liệu đã sẵn sàng. Phân biệt timeout do bản thân hệ thống xử lý chậm với lỗi cấu hình mạng, schema hoặc consumer chết.

## 7. Chọn phạm vi theo mục tiêu kiểm thử

| Cần chứng minh điều gì? | Phạm vi nên bắt đầu | Bằng chứng tối thiểu |
|---|---|---|
| Request đi qua controller/service và lưu đúng vào PostgreSQL | Tích hợp thành phần | HTTP status + bản ghi DB thật |
| Lỗi trong service khiến transaction rollback đúng | Tích hợp thành phần | State DB trước/sau thao tác lỗi |
| Ứng dụng tạo event đúng schema trên Kafka | Tích hợp thành phần phía producer | Event thực với key, headers, schema, payload đúng |
| Consumer của Inventory nhận và xử lý event từ Order | Tích hợp giữa các hệ thống | Dữ liệu hoặc trạng thái nghiệp vụ trong Inventory |
| Order gọi Inventory bằng thông tin auth và schema tương thích | Tích hợp giữa các hệ thống | Request tới provider thật + kết quả/ảnh hưởng phía provider |
| Một quy trình từ giao diện người dùng qua nhiều hệ thống hoàn thành | End-to-end | Trạng thái cuối của hành trình người dùng |

Trong CI, có thể chạy nhiều test tích hợp thành phần trên mỗi pull request vì phạm vi gọn và dễ cô lập; dành một bộ **smoke test liên hệ thống** quan trọng cho pipeline tích hợp/deploy và bộ kiểm thử lỗi/retry đầy đủ cho những lần chạy chuyên sâu hơn. Đây là cách phân bổ theo chi phí và rủi ro, không phải quy tắc bắt buộc: các luồng liên hệ thống trọng yếu vẫn có thể cần được chạy thường xuyên nếu môi trường đủ ổn định.

## 8. Bài tập tự áp dụng

Xét chức năng **hoàn tiền**: `Payment API` ghi yêu cầu vào PostgreSQL, publish `refund.requested` sang Kafka; `Billing System` xử lý và cập nhật tình trạng hoàn tiền. Hãy xác định loại kiểm thử cho từng phép xác nhận:

1. `PaymentService` ghi đúng trạng thái `PENDING` vào database thật.
2. Sự kiện `refund.requested` đã được publish vào topic thật, nhưng Billing System không chạy.
3. Billing System nhận event, xử lý và trả về trạng thái `REFUNDED` khi được truy vấn bằng mã tham chiếu.
4. Billing System nhận lại cùng event hai lần nhưng chỉ có một giao dịch hoàn tiền.

**Gợi ý đáp án:** (1) tích hợp thành phần; (2) tích hợp thành phần ở phía phát và hạ tầng messaging; (3) và (4) tích hợp giữa các hệ thống **nếu** Payment System và Billing System thật cùng tham gia. Nếu câu (4) chỉ bơm trực tiếp event vào một Billing System độc lập để thử consumer với DB của nó, đó là tích hợp các thành phần **trong Billing System** ở phạm vi đã dựng, chưa chứng minh luồng Payment → Billing.

## 9. Checklist trước khi đưa test vào CI

- [ ] Đã ghi rõ SUT, ranh giới thành phần/hệ thống và các dependency chạy thật.
- [ ] Assertion quan sát hiệu ứng cần chứng minh, không dừng ở mock invocation hoặc phản hồi trung gian.
- [ ] Request, event, schema, auth và trường định danh liên hệ thống được xác định bằng hợp đồng cụ thể.
- [ ] Fixture độc lập, dữ liệu có thể tái tạo; cleanup hoặc cô lập hoạt động cả khi test thất bại.
- [ ] Không trông chờ rollback của test để dọn dữ liệu ở tiến trình/hệ thống khác.
- [ ] Với xử lý bất đồng bộ, polling có timeout và thông tin chẩn đoán rõ ràng.
- [ ] Có đường kiểm thử cho lỗi và replay/idempotency tại những ranh giới quan trọng.
- [ ] Test chạy lặp lại và chạy song song trong CI không cần thứ tự hay dữ liệu có sẵn.

**Ghi nhớ:** Muốn phân biệt hai loại kiểm thử, hãy hỏi: *“Tôi đang chứng minh các thành phần trong **một hệ thống** phối hợp đúng, hay đang chứng minh **nhiều hệ thống thật** phối hợp qua một hợp đồng và ranh giới vận hành?”* Câu trả lời quyết định môi trường cần dựng, phép quan sát và mức độ tin cậy của kết luận.
