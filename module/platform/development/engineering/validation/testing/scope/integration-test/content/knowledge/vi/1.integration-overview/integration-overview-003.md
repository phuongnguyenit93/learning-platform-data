# Phân biệt kiểm thử đơn vị, kiểm thử tích hợp, kiểm thử hợp đồng và E2E

> **Chương:** Tổng quan tích hợp  
> **Phạm vi:** Kiểm thử tích hợp trong hệ thống có API, service, database, messaging và các phụ thuộc bên ngoài. Bài học sử dụng hệ sinh thái Java, JUnit, Spring TestContext và Testcontainers làm ví dụ, đồng thời chỉ ra cách tổ chức fixture, transaction và dữ liệu để bộ test chạy ổn định trong CI.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **unit test**, **integration test**, **contract test** và **end-to-end test (E2E)** dựa trên *ranh giới thực sự được kiểm chứng*, thay vì tên class hoặc annotation.
2. Chọn cấp kiểm thử phù hợp với loại lỗi: sai quy tắc nghiệp vụ, sai tương tác giữa thành phần, không tương thích giao diện trao đổi hoặc hỏng luồng người dùng.
3. Xác định phần nào cần dùng dependency thật, phần nào nên giả lập có kiểm soát để kiểm thử đủ tin cậy và dễ xác định nguyên nhân khi lỗi.
4. Viết một kiểm thử tích hợp Spring Boot dùng PostgreSQL thật qua Testcontainers và biết các vấn đề thường gặp với fixture, transaction, cô lập dữ liệu và CI.

## 2. Một hệ thống, bốn câu hỏi khác nhau

Giả sử một hệ thống bán hàng thực hiện luồng sau:

1. Người dùng gửi `POST /orders` với `externalId`, danh sách sản phẩm và số lượng.
2. `OrderController` xác thực dữ liệu đầu vào và gọi `OrderService`.
3. `OrderService` áp dụng quy tắc nghiệp vụ, sau đó `OrderRepository` ghi đơn vào PostgreSQL.
4. Hệ thống phát sự kiện `OrderCreated` lên Kafka; một service khác nhận sự kiện để xử lý thanh toán.
5. Giao diện cho người dùng thấy đơn hàng đã được tạo.

```mermaid
flowchart LR
    U[Người dùng / trình duyệt] --> API[Order API]
    API --> S[OrderService]
    S --> DB[(PostgreSQL)]
    S --> K[(Kafka)]
    K --> P[Payment Service]
    P --> PD[(Payment DB)]
```

Không có một loại test nào chứng minh được mọi điều về luồng trên với cùng mức chi phí và độ chính xác chẩn đoán:

- **Unit test:** Hàm tính tổng tiền hoặc từ chối số lượng âm có đúng trong điều kiện xác định không?
- **Integration test:** API, Spring context, service, mapping JPA và PostgreSQL thật có phối hợp để lưu đúng đơn hàng không? Hoặc producer có thực sự gửi được sự kiện mà consumer đọc được qua broker thật không?
- **Contract test:** Bên gọi và bên cung cấp API/sự kiện có cùng hiểu trường, kiểu dữ liệu, mã phản hồi và các quy tắc tương thích không?
- **E2E test:** Từ hành động của người dùng đến kết quả quan sát được, toàn bộ hệ thống đã triển khai có hoạt động đúng không?

### Bảng so sánh nhanh

| Tiêu chí | Unit test | Integration test | Contract test | E2E test |
|---|---|---|---|---|
| Đối tượng chính | Một đơn vị logic nhỏ | Sự phối hợp giữa các thành phần thật trong **ranh giới đã chọn** | Thỏa thuận trao đổi giữa hai phía của một giao diện | Luồng nghiệp vụ xuyên các thành phần đã triển khai |
| Ví dụ cho hệ thống đơn hàng | `calculateTotal()` trả đúng số tiền | `POST /orders` ghi bản ghi vào PostgreSQL thật | `OrderCreated` có `orderId`, `total`, `currency` theo thỏa thuận | Người dùng đặt hàng và thấy trạng thái phù hợp trên UI |
| Dependency thường dùng | Mock, stub, fake hoặc đối tượng thuần | Database, broker, HTTP server hay framework thật trong phạm vi test; mock phần nằm ngoài phạm vi khi cần | Provider/consumer được kiểm chứng riêng bằng schema, interaction hoặc contract artifact | Các service và hạ tầng gần môi trường vận hành thực |
| Lỗi thường phát hiện | Nhánh xử lý, tính toán, validation nghiệp vụ | Mapping, SQL, serialization, transaction, wiring, broker, thứ tự tương tác | Trường bị đổi tên, thiếu field, kiểu dữ liệu hoặc hành vi API không tương thích | Routing, authentication, cấu hình triển khai, luồng liên service hoặc hành vi giao diện |
| Tốc độ/chi phí tương đối | Thường nhanh nhất | Phụ thuộc số thành phần và container thực | Thường nhanh nếu xác minh cô lập | Thường chậm và khó chẩn đoán nhất |
| Khi test hỏng | Vùng lỗi hẹp | Vùng lỗi bằng phạm vi tích hợp đã dựng | Bất đồng tại ranh giới trao đổi | Cần khoanh vùng qua nhiều service, môi trường và log |

Các mức trên **bổ sung cho nhau**. Một bài test gọi API qua HTTP chưa mặc nhiên là E2E; nó có thể là integration test nếu chỉ chạy một ứng dụng cùng database. Ngược lại, test chạy nhiều container chưa mặc nhiên là E2E nếu chỉ kiểm chứng một tương tác kỹ thuật.

## 3. Unit test: chứng minh quy tắc trong phạm vi hẹp

Unit test tập trung vào hành vi của một hàm hoặc đối tượng, với đầu vào và kỳ vọng rõ ràng. Các phụ thuộc không phải mục tiêu kiểm thử thường được thay bằng mock/stub để lỗi không đến từ database, network hoặc broker.

Ví dụ quy tắc: một đơn hàng có số lượng `0` hoặc âm phải bị từ chối trước khi truy cập kho hàng. Mã minh họa dưới đây giả định `OrderService` nhận `InventoryGateway` qua constructor:

```java
@ExtendWith(MockitoExtension.class)
class OrderServiceTest {
    @Mock InventoryGateway inventory;
    @InjectMocks OrderService service;

    @Test
    void rejectsNonPositiveQuantityBeforeCallingInventory() {
        assertThrows(InvalidOrderException.class,
            () -> service.place("SKU-1", 0));

        verifyNoInteractions(inventory);
    }
}
```

Tên class, method và kiểu lỗi thuộc ứng dụng minh họa; khi áp dụng cần thay bằng API thực của dự án. Kết quả test cung cấp bằng chứng về quy tắc `quantity > 0`, **không** chứng minh được `OrderRepository` có lưu đúng bảng, transaction có commit hay sự kiện có được phát ra Kafka.

**Nên dùng unit test khi:** thuật toán, chính sách giảm giá, trạng thái chuyển đổi, điều kiện biên hoặc kiểm tra dữ liệu có thể xác minh độc lập. Đặt nhiều trường hợp biên ở cấp này giúp tránh lặp một ma trận lớn lên các kiểm thử đắt hơn.

## 4. Integration test: chứng minh các thành phần thật phối hợp đúng

Integration test chọn một ranh giới có ý nghĩa và thực thi các thành phần trong ranh giới đó cùng nhau. Ví dụ:

- **API → service → database:** kiểm tra Spring routing, JSON mapping, validation, service, JPA/SQL và PostgreSQL.
- **Repository → database:** kiểm tra query, migration, constraint, locking hoặc transaction của database thật.
- **Producer → broker → consumer:** kiểm tra serialization, topic/routing key, publish/consume và xử lý message với Kafka/RabbitMQ thật.
- **Service → HTTP dependency:** kiểm tra HTTP client và xử lý timeout/status/body với HTTP stub như WireMock; test này kiểm tra client integration với giao thức/stub, chưa chứng minh server bên ngoài đang chạy đúng.

**Tiêu chí phân loại:** cần có ít nhất một tương tác thật giữa các thành phần được chọn. Dùng `@SpringBootTest` nhưng mock mọi repository, broker và HTTP client không tự động đem lại bằng chứng tích hợp với những phụ thuộc ấy. `@WebMvcTest` là một *slice test* hữu ích để kiểm tra tầng MVC, song không chứng minh việc lưu vào database. `@DataJpaTest` kiểm tra JPA/repository; nếu mặc định dùng H2 thì không chứng minh được hành vi riêng của PostgreSQL.

### 4.1. Ví dụ Spring Boot, JUnit và Testcontainers

Giả định ứng dụng có endpoint `POST /orders` trả HTTP `201` với `status = CREATED`, bảng `orders(external_id, status, ...)` và migration đã được cấu hình chạy khi khởi động. Mục tiêu là kiểm chứng đường đi từ HTTP request đến **bản ghi thật trong PostgreSQL**. Đoạn test sau dành cho Java 17+, JUnit Jupiter, Spring Boot 3.1+ có hỗ trợ `@ServiceConnection`, cùng các dependency Spring Boot Test, Spring JDBC và Testcontainers PostgreSQL/JUnit Jupiter.

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.web.servlet.MockMvc;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@SpringBootTest
@AutoConfigureMockMvc
@Testcontainers
class OrderApiPersistenceIT {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;

    @Test
    void createsOrderAndPersistsItInPostgres() throws Exception {
        String externalId = UUID.randomUUID().toString();
        String body = """
            {"externalId":"%s","amount":125000}
            """.formatted(externalId);

        mvc.perform(post("/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content(body))
            .andExpect(status().isCreated())
            .andExpect(jsonPath("$.status").value("CREATED"));

        Integer saved = jdbc.queryForObject(
            "select count(*) from orders " +
                "where external_id = ? and status = ?",
            Integer.class, externalId, "CREATED");
        assertThat(saved).isEqualTo(1);
    }
}
```

Đây là **mẫu cần điều chỉnh theo API, schema, security và dependency của dự án**, không phải đoạn mã độc lập có thể chạy khi chưa có ứng dụng tương ứng. Nếu endpoint gửi Kafka trong cùng luồng, test phải cấu hình một broker thật hoặc cô lập publisher bên ngoài phạm vi; không được để nó tự gọi broker không tồn tại. Khi cần kiểm tra sự kiện, bổ sung một integration test khác dùng Kafka Testcontainers và xác minh consumer nhận được payload sau khi transaction commit.

Test trên đi qua Spring TestContext, request mapping, tầng nghiệp vụ và JDBC tới PostgreSQL. `MockMvc` thực thi Spring MVC mà không mở cổng HTTP thật; nếu muốn xác minh HTTP socket, cookie hoặc filter ở mức server triển khai, dùng `@SpringBootTest(webEnvironment = RANDOM_PORT)` với HTTP client thật.

**Điểm cần hiểu về Testcontainers:** container PostgreSQL cung cấp một hệ quản trị thật có tính chất SQL/transaction gần production hơn database in-memory khác hệ. `@ServiceConnection` để Spring Boot lấy thông tin kết nối từ container. Chạy CI cần môi trường được phép khởi động container; phiên bản image và migration nên được kiểm soát để kết quả lặp lại được.

### 4.2. Tổ chức fixture và cô lập dữ liệu

Integration test thường thất bại ngẫu nhiên do dữ liệu chia sẻ hơn là do nghiệp vụ. Thực hành nên áp dụng:

1. **Mỗi test sở hữu dữ liệu của mình:** tạo `externalId` duy nhất, không giả định ID tăng từ `1` hoặc database luôn trống.
2. **Fixture tối thiểu và có mục đích:** chỉ tạo customer, order và inventory cần cho tình huống; dùng factory/builder hoặc `@Sql` cho dữ liệu cố định dễ đọc.
3. **Dọn dữ liệu có kiểm soát:** rollback, xóa theo khóa riêng hoặc reset database/schema phù hợp mức cô lập. Tránh `deleteAll()` trên database dùng chung nếu các test chạy song song.
4. **Kiểm tra trạng thái quan sát được:** query row, kiểm tra constraint, đọc message từ broker; không chỉ `verify(mock).save(...)` nếu mục tiêu là persistence thật.
5. **Không dựa vào thứ tự chạy:** test phải PASS khi chạy đơn lẻ hoặc chạy cùng suite, trên máy lập trình lẫn CI.

`@Transactional` trên test của Spring có thể rollback phần thao tác tham gia cùng test-managed transaction; tuy nhiên không nên xem đây là cơ chế dọn sạch mặc định cho mọi integration test. Với request HTTP qua cổng thật, xử lý bất đồng bộ, transaction tự mở trong thread khác hoặc message đã publish, rollback của test **không** tự thu hồi các side effect đó. Với `MockMvc`, transaction propagation còn phụ thuộc cách ứng dụng mở transaction. Muốn kiểm tra hành vi **sau commit**, hãy để request hoàn tất và đọc từ kết nối khác hoặc dùng hook/consumer quan sát kết quả đã commit.

### 4.3. Messaging và các phụ thuộc bên ngoài

Với hệ thống event-driven, test publish/consume nên trả lời những câu hỏi cụ thể: message có đúng key/topic không, serializer/deserializer có khớp không, xử lý trùng lặp có an toàn không, retry và dead-letter hoạt động ra sao, điều gì xảy ra nếu database commit nhưng publish thất bại? Để kiểm tra Kafka thật, chạy broker bằng Testcontainers và tạo consumer/producer test riêng; để kiểm tra hợp đồng sự kiện, dùng schema hoặc consumer-driven contract bổ sung.

Đối với API bên thứ ba, dùng WireMock hoặc mock HTTP server để dựng các phản hồi `200`, `4xx`, `5xx`, timeout và malformed body khi muốn kiểm tra client, retry và fallback. Không phụ thuộc Internet hay tài khoản bên thứ ba trong suite integration chạy trên mỗi PR; nếu cần xác nhận môi trường bên ngoài thật, tổ chức một bài kiểm tra riêng có lịch chạy và điều kiện vận hành rõ ràng.

## 5. Contract test: chứng minh hai phía hiểu cùng một giao diện

**Contract** là thỏa thuận về cách các hệ thống trao đổi: endpoint, method, status code, header, field, kiểu dữ liệu, ý nghĩa và tính tương thích. Với messaging, contract bao gồm event name/version, schema payload, key và quy ước xử lý trường tùy chọn.

Ví dụ `Payment Service` tiêu thụ event:

```json
{
  "eventType": "OrderCreated",
  "eventVersion": 1,
  "orderId": "ord-123",
  "total": 125000,
  "currency": "VND"
}
```

Giả sử consumer yêu cầu `orderId` là chuỗi không rỗng, `total` là số nguyên không âm và `currency` là mã tiền tệ được hỗ trợ. Nếu producer đổi `total` thành `amountInCents` mà chưa phối hợp, hai service có thể vẫn PASS unit test riêng, thậm chí PASS integration test riêng với database và Kafka, nhưng **không còn tương thích**.

Cách làm phổ biến:

- **Schema-based:** định nghĩa OpenAPI cho HTTP, AsyncAPI/JSON Schema/Avro/Protobuf cho event, sau đó kiểm chứng request và response/payload theo schema, kèm quy ước tương thích phiên bản.
- **Consumer-driven contract:** consumer ghi lại kỳ vọng khi gọi provider; provider chạy verification với contract artifact đã công bố, thường dùng Pact hoặc Spring Cloud Contract trong hệ sinh thái phù hợp.
- **Provider verification:** chạy thực sự các endpoint/hành vi tương ứng ở phía provider, với provider state được dựng rõ ràng, tránh chỉ so sánh một JSON mẫu do chính consumer tự tạo.

Contract test thường không cần khởi động toàn bộ hệ thống thanh toán. Nó xác nhận rằng **giao diện trao đổi** phù hợp với thỏa thuận, nhưng không chứng minh dữ liệu đã được ghi, sự kiện đã được broker giao thành công hay luồng thanh toán hoàn tất. Contract cũng không thay thế việc thỏa thuận *ngữ nghĩa*: hai phía có thể cùng parse một trường nhưng hiểu khác đơn vị tiền hoặc múi giờ.

**Phân biệt contract và integration:** integration test hỏi *hai thành phần thực phối hợp có đúng không?* Contract test hỏi *mỗi phía có tuân thủ giao diện mà bên còn lại phụ thuộc không?* Có thể kiểm chứng cả hai trong cùng pipeline, nhưng đối tượng bảo đảm khác nhau.

## 6. E2E test: chứng minh hành trình người dùng trên hệ thống đã triển khai

Một E2E test cho hệ thống đơn hàng có thể mở trình duyệt, đăng nhập, chọn sản phẩm, đặt hàng và chờ giao diện hiển thị mã đơn hợp lệ. Lúc này người dùng đi qua routing, session/authentication, frontend, backend, database và có thể nhiều service khác trong môi trường kiểm thử.

Ví dụ mô tả hành vi bằng Playwright (selector và URL chỉ mang tính minh họa):

```javascript
test('người dùng tạo được đơn hàng', async ({ page }) => {
  await page.goto('/shop');
  await page.getByRole('button', { name: 'Thêm vào giỏ' }).click();
  await page.getByRole('button', { name: 'Đặt hàng' }).click();
  await expect(page.getByText(/Đơn hàng đã được tạo/)).toBeVisible();
});
```

Trong dự án thực tế cần chuẩn bị trạng thái đăng nhập, sản phẩm, inventory và môi trường test độc lập, đồng thời xác nhận kết quả cuối cùng có giá trị nghiệp vụ. Một UI báo thành công do dữ liệu giả hoặc một message hard-code là chưa đủ bằng chứng nếu mục tiêu yêu cầu backend thực xử lý đơn hàng.

E2E có phạm vi rộng nên thường dễ gặp lỗi do thời gian đồng bộ, môi trường, dependency, dữ liệu hoặc mạng. Hãy giữ số luồng E2E ở mức phù hợp với **các hành trình quan trọng**, dùng wait theo điều kiện quan sát được (không `sleep` cố định), và giữ log/trace/screenshot khi lỗi để truy nguồn nhanh.

## 7. Chọn loại test theo rủi ro thực tế

| Tình huống cần xác minh | Điểm bắt đầu phù hợp | Lý do |
|---|---|---|
| Giá giảm 10% được tính và làm tròn chính xác | Unit | Nhiều trường hợp biên, quy tắc thuần túy |
| Query JPA trả sai đơn khi dùng PostgreSQL | Integration: repository + PostgreSQL | Cần SQL, mapping và engine thật |
| `POST /orders` trả `201` nhưng không có row trong DB | Integration: API + service + DB | Cần chứng minh đường đi request → persistence |
| Field `currency` trong event bị đổi tên | Contract: producer/consumer event | Lỗi tương thích tại giao diện trao đổi |
| Kafka consumer xử lý trùng message gây tạo hai đơn | Integration: consumer + broker + DB | Cần quan sát idempotency và transaction thật |
| Người dùng đăng nhập được nhưng không thể hoàn tất đặt hàng | E2E | Rủi ro xuyên frontend, auth và nhiều service |
| HTTP client xử lý sai `429` và `Retry-After` | Integration: client + HTTP stub | Cần giao thức HTTP cùng hành vi retry, không cần provider thật |

**Quy trình chọn phạm vi:** (1) viết hành vi/loại lỗi muốn bắt; (2) xác định ranh giới thấp nhất vẫn quan sát được lỗi; (3) dùng dependency thật *trong* ranh giới ấy; (4) giả lập rõ ràng các phần bên ngoài; (5) bổ sung test cấp cao hơn cho rủi ro cấu hình và kết nối xuyên hệ thống. Đừng quyết định chỉ dựa vào tool hoặc annotation.

### Sơ đồ ra quyết định

```mermaid
flowchart TD
    A[Hành vi cần bảo đảm] --> B{Chỉ là logic trong một đơn vị?}
    B -->|Có| U[Unit test]
    B -->|Không| C{Mối lo chính là tương thích API/event?}
    C -->|Có| CT[Contract test]
    C -->|Không| D{Cần xác minh thành phần thật tương tác?}
    D -->|Có, trong ranh giới chọn| IT[Integration test]
    D -->|Cần hành trình triển khai toàn hệ thống| E[E2E test]
```

Đây là cách chọn điểm khởi đầu, không phải phân loại tuyệt đối: một tính năng quan trọng có thể cần unit test cho luật tính tiền, integration test cho transaction, contract test cho event và E2E test cho hành trình mua hàng.

## 8. Thiết kế pipeline CI có tín hiệu tốt

Một chiến lược thực dụng là chạy unit test và các kiểm chứng contract nhanh ở mọi thay đổi liên quan; chạy integration test với database/broker thật trong CI cho PR hoặc các thay đổi có ảnh hưởng; dùng một tập E2E chọn lọc để kiểm tra các luồng sống còn sau khi dựng môi trường và trước hoặc sau khi phát hành tùy quy trình của đội. Không có tỷ lệ phần trăm cố định áp dụng cho mọi sản phẩm.

Đối với integration test ổn định, cần chú ý:

| Nguy cơ | Biện pháp |
|---|---|
| Môi trường developer và CI có PostgreSQL khác nhau | Pin phiên bản image Testcontainers, chạy migration thực, tránh thay thế bằng H2 khi hành vi SQL quan trọng |
| Test song song làm rò dữ liệu | Unique key cho mỗi case, schema/container riêng khi cần, cleanup có ownership |
| Fixture phụ thuộc thứ tự hoặc đồng hồ hệ thống | Tạo dữ liệu trực tiếp trong test, inject `Clock` nếu logic thời gian cần cố định |
| Giao tiếp bất đồng bộ thất bại ngẫu nhiên | Chờ theo điều kiện với timeout hữu hạn (ví dụ Awaitility), không `Thread.sleep` rồi hy vọng |
| Test bị treo do dependency bên ngoài | Đặt timeout, sử dụng stub/fixture kiểm soát, giới hạn retry và thu thập log |
| Container tốn thời gian | Tái sử dụng context/fixture ở phạm vi phù hợp mà không chia sẻ trạng thái bẩn; tối ưu sau khi có độ tin cậy |
| Test PASS nhưng chưa kiểm tra kết quả | Assert cả HTTP status/body và side effect thực sự (row/message/observable state) |

Không dùng `@DirtiesContext` tràn lan: annotation này có thể khiến Spring TestContext khởi tạo lại context tốn kém. Chỉ dùng khi test thực sự làm thay đổi context; dữ liệu nghiệp vụ nên được cô lập và dọn bằng chiến lược riêng.

## 9. Những nhầm lẫn cần tránh

1. **“Có Spring context nên chắc chắn là integration test đầy đủ.”** Sai: cần biết các phụ thuộc nào thực sự được nối và kiểm chứng. Test MVC với repository mock không phát hiện được lỗi schema database.
2. **“Integration test phải chạy mọi service trong hệ thống.”** Sai: phạm vi tích hợp nên hẹp vừa đủ để bắt lỗi mục tiêu và giúp xác định nguyên nhân.
3. **“Contract test gọi được API thật là đủ.”** Chưa đủ: cần xác minh các thỏa thuận có ý nghĩa với consumer, gồm trường bắt buộc, kiểu dữ liệu, trạng thái và ngữ nghĩa; một lần gọi thành công không bảo đảm tương thích.
4. **“E2E là cấp tốt nhất, có thể thay mọi cấp khác.”** Sai: E2E tốn tài nguyên, khó chẩn đoán và không phù hợp để thử mọi trường hợp biên.
5. **“Test có `@Transactional` sẽ tự hoàn tác tất cả.”** Sai: transaction của test không rollback các hoạt động đã commit ở thread/process khác hoặc message đã phát ra broker.
6. **“Dùng test database in-memory là tương đương production.”** Sai với hành vi phụ thuộc dialect, constraint, isolation level hoặc migration; dùng engine thật khi đó là mục tiêu kiểm chứng.

## 10. Bài tập tự kiểm tra

Với tính năng “mỗi yêu cầu đặt hàng phải có một mã `externalId` duy nhất, và khi tạo thành công phải phát đúng một `OrderCreated`”, hãy chọn test cho từng câu hỏi sau:

| Câu hỏi | Loại test nên viết |
|---|---|
| Nếu `externalId` rỗng, service có từ chối trước khi lưu không? | **Unit:** tập trung logic validation và interaction với repository mock |
| Hai request cùng `externalId` có tạo trùng row dưới concurrency không? | **Integration:** PostgreSQL thật, unique constraint/transaction và hai request cạnh tranh |
| Consumer có đọc được `externalId` và `orderId` theo schema đã thống nhất không? | **Contract:** xác minh tương thích event producer/consumer |
| Producer có ghi sự kiện và consumer nhận được qua Kafka thật không? | **Integration:** producer + broker + consumer, kiểm chứng message và timeout |
| Người dùng đặt hàng trên giao diện và theo dõi được trạng thái không? | **E2E:** hành trình qua hệ thống triển khai |

**Câu hỏi mở:** Nếu database đã commit nhưng Kafka không nhận được message, test nào nên phát hiện? Cần một integration test bao trùm cơ chế giao tiếp giữa giao dịch lưu đơn và việc phát sự kiện (chẳng hạn transactional outbox nếu hệ thống sử dụng). Contract test không thể xác minh độ bền giao nhận; E2E có thể phát hiện triệu chứng nhưng khó chỉ rõ cơ chế hỏng.

## 11. Checklist trước khi gửi pull request

- [ ] Mỗi test có tên mô tả hành vi quan sát được và ranh giới kiểm chứng.
- [ ] Unit test bao phủ luật nghiệp vụ, input lỗi và trường hợp biên mà không cần I/O.
- [ ] Integration test dùng dependency thật tại điểm có nguy cơ (database, broker, HTTP mapping, transaction) và assert side effect tương ứng.
- [ ] Contract giữa provider/consumer được xác minh khi thay đổi API hoặc event.
- [ ] E2E tập trung vào hành trình thiết yếu và có cơ chế thu thập thông tin khi fail.
- [ ] Test có fixture độc lập, không phụ thuộc thứ tự; cleanup phù hợp khi chạy song song.
- [ ] Kiểm thử bất đồng bộ chờ theo điều kiện, có timeout; không dựa vào `sleep` cố định.
- [ ] CI dùng image/dependency có phiên bản kiểm soát và chạy được các container cần thiết.

**Kết luận:** Tên gọi một bài test phụ thuộc vào **điều nó thực sự xác minh**. Unit test bảo đảm logic cục bộ; integration test bảo đảm tương tác thật trong phạm vi chọn; contract test bảo đảm tương thích giữa các phía; E2E test bảo đảm hành trình hệ thống. Kết hợp đúng các mức giúp phát hiện lỗi gần nơi phát sinh, giữ phản hồi CI đủ nhanh và vẫn kiểm tra được các rủi ro khi những thành phần vận hành cùng nhau.
