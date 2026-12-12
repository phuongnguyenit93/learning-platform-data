# Kiểm thử tích hợp là gì và những lỗi tương tác mà nó tìm kiếm

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích kiểm thử tích hợp (integration testing) xác minh điều gì, khác gì với unit test và end-to-end test.
- Xác định ranh giới tích hợp cần kiểm tra giữa API, service, database, message broker và hệ thống bên ngoài.
- Nhận diện các lỗi chỉ xuất hiện khi những thành phần vốn chạy đúng riêng lẻ phối hợp với nhau.
- Thiết kế ca kiểm thử dựa trên hành vi quan sát được và trạng thái thực sự được lưu hoặc truyền đi.
- Lựa chọn Spring TestContext, JUnit, Testcontainers, fixture và cách cô lập dữ liệu phù hợp để test chạy ổn định trên CI.

## 1. Kiểm thử tích hợp là gì?

**Kiểm thử tích hợp** là hoạt động kiểm tra một hoặc nhiều **đường tương tác giữa các thành phần thực** của hệ thống nhằm xác nhận rằng chúng phối hợp đúng theo hợp đồng đã thống nhất. Một service có thể vượt qua toàn bộ unit test nhưng vẫn thất bại khi ghép với database, bộ chuyển đổi JSON, cơ chế transaction, message broker hoặc một HTTP API khác.

Ví dụ, với thao tác tạo đơn hàng, ta có luồng:

~~~mermaid
flowchart LR
    Client["HTTP client"] --> API["REST controller"]
    API --> Service["OrderService"]
    Service --> Repo["OrderRepository"]
    Repo --> DB[("PostgreSQL")]
    Service --> Outbox["Outbox / publisher"]
    Outbox --> Broker[("Message broker")]
    Service --> Payment["Payment HTTP client"]
    Payment --> Ext["Payment provider"]
~~~

Một bài kiểm thử tích hợp có thể gửi yêu cầu vào controller, cho service và repository chạy thật, rồi xác nhận hàng dữ liệu đã được ghi trong PostgreSQL. Một bài khác có thể chạy producer cùng broker và consumer để xác minh sự kiện được định tuyến, giải mã và xử lý đúng. **Không bắt buộc bật toàn bộ sơ đồ trong mỗi test**; phải chọn đường tương tác đúng với rủi ro cần kiểm tra.

Ba thành phần làm nên một bài test tích hợp có ý nghĩa:

1. **Ranh giới rõ ràng:** test đi qua những adapter, lớp hay tiến trình nào; thành phần nào chạy thật, thành phần nào được thay bằng test double.
2. **Tình huống đầu vào có kiểm soát:** dữ liệu, cấu hình, phản hồi phụ thuộc và thời điểm bắt đầu được chuẩn bị nhất quán.
3. **Kết quả kiểm chứng được:** ngoài HTTP status hoặc giá trị trả về, test quan sát tác động thực như dữ liệu commit, event được nhận, transaction rollback hay lời gọi HTTP được gửi đúng.

Vì vậy, việc khởi chạy Spring ApplicationContext mà không kiểm tra một hành vi tương tác cụ thể chỉ là kiểm tra khởi động ứng dụng, chưa đủ để bảo vệ một luồng nghiệp vụ.

## 2. Phân biệt các mức kiểm thử

| Mức | Phạm vi điển hình | Ví dụ khẳng định | Loại lỗi nổi bật |
| --- | --- | --- | --- |
| Unit test | Một hàm/lớp, phụ thuộc thường được thay thế | Tính tổng tiền đúng khi có giảm giá | Quy tắc, nhánh logic, tính toán |
| Integration test | Hai hay nhiều thành phần kết nối qua ranh giới thật | POST tạo đơn chạy qua controller, service, JDBC và PostgreSQL; đơn được commit | Cấu hình, ánh xạ, SQL, transaction, giao thức |
| Contract test | Giao diện trao đổi giữa bên cung cấp và bên tiêu thụ | JSON response có các trường và kiểu mà consumer kỳ vọng | Hai phía thay đổi hợp đồng không tương thích |
| End-to-end test | Hành trình từ điểm vào hệ thống qua nhiều hệ thống đã triển khai | Khách tạo đơn rồi thấy trạng thái giao hàng | Lỗi phối hợp ở quy mô toàn hệ thống, hạ tầng, triển khai |

Các mức này **có thể giao nhau**. Một contract test có thể dùng HTTP server thật; một integration test có thể là một lát của hệ thống đủ rộng để gần với end-to-end. Tên gọi ít quan trọng hơn việc công bố chính xác những gì test thực sự bao phủ.

Ví dụ: dùng Mockito giả lập **OrderRepository.save(...)** trong test OrderService có thể xác minh service gọi repository với tham số đúng, nhưng không thể chứng minh câu lệnh INSERT hợp lệ, khóa ngoại tồn tại hoặc commit đã xảy ra. Thay repository giả bằng PostgreSQL trong Testcontainers sẽ kiểm tra thêm các giả định đó.

## 3. Những lỗi tương tác mà integration test tìm kiếm

| Ranh giới | Lỗi có thể lọt qua unit test | Test nên quan sát |
| --- | --- | --- |
| HTTP ↔ controller ↔ service | Sai đường dẫn, Content-Type, ràng buộc validation, chuyển kiểu JSON, ánh xạ mã lỗi | Request thật nhận đúng 201/400/404/409 và nội dung response |
| Spring DI / cấu hình ↔ thành phần | Thiếu bean, nhầm profile, sai cấu hình datasource hoặc interceptor | ApplicationContext khởi tạo và luồng sử dụng đúng dependency |
| ORM/JDBC ↔ database | Sai tên cột, kiểu SQL, schema migration, khóa ngoại, giá trị null, lệch dialect | Dữ liệu được ghi/đọc đúng trong engine database mục tiêu |
| Service ↔ transaction ↔ database | Ghi một phần khi bước sau thất bại; sự kiện được công bố trước commit; transaction bị vô hiệu do lời gọi nội bộ | Các bản ghi liên quan cùng commit/rollback theo quy tắc |
| Xử lý đồng thời ↔ database | Hai request cùng trừ tồn kho, tạo mã đơn trùng, lost update, deadlock | Bất biến số lượng, uniqueness và cơ chế retry khi tranh chấp |
| Producer ↔ broker ↔ consumer | Sai topic/routing key, serializer khác phiên bản, offset/ack/retry sai, nhận trùng | Event đến consumer và trạng thái sau xử lý đúng; lặp event không gây tác động lặp |
| Service ↔ external HTTP API | Sai URL, token, header, schema response, timeout, ánh xạ 429/5xx | Client gửi request đúng và áp dụng fallback/retry theo chính sách |
| Security filter ↔ controller | Mất principal, thiếu scope/role, endpoint ngoài ý muốn không được bảo vệ | Người có/không có quyền nhận kết quả và side effect tương ứng |
| Cache ↔ nguồn dữ liệu | Đọc dữ liệu cũ sau cập nhật, sai key hoặc thời hạn hết hạn | Đọc sau ghi quan sát phiên bản dữ liệu đúng theo chính sách |
| Thời gian / số / mã hóa ↔ lưu trữ | Lệch UTC và timezone, mất precision của decimal, enum mới không đọc được | Giá trị round-trip từ request qua database rồi trả về không biến dạng |

Cần phân biệt **lỗi của thành phần** và **lỗi ở điểm nối**. Chẳng hạn, hàm tính tổng tiền sai là lỗi logic có thể bắt bằng unit test; giá được tính đúng trong Java nhưng bị làm tròn khi lưu cột DECIMAL sai precision là lỗi tích hợp với persistence.

### Các triệu chứng thực tế

- API trả **201 Created** nhưng transaction chưa commit hoặc bản ghi liên quan bị thiếu.
- Mọi test dùng H2 đều xanh, nhưng deploy lên PostgreSQL thì câu SQL hoặc migration thất bại.
- Producer gửi chuỗi JSON hợp lệ, nhưng consumer mong tên trường khác và đưa message vào dead-letter queue.
- Service retry sau timeout, tạo **hai** khoản thanh toán do thiếu idempotency key.
- Một lỗi phía provider được đổi thành HTTP 200 hoặc thành 500 chung chung, làm client hiểu sai trạng thái nghiệp vụ.
- Hai worker cùng xử lý một event, dẫn đến trừ tồn kho hai lần.
- Đường dẫn API chạy tốt khi gọi trực tiếp controller nhưng bị security filter chặn khi đi qua HTTP stack.

Mỗi ví dụ trên đều có thể xảy ra dù từng lớp vượt qua unit test riêng.

## 4. Chọn kịch bản từ bất biến nghiệp vụ

Xét hệ thống đặt hàng gồm REST API, OrderService, PostgreSQL, payment client và sự kiện **OrderCreated**. Đừng khởi đầu bằng câu hỏi “cần bao nhiêu test?”, hãy khởi đầu bằng điều gì **phải luôn đúng** sau một tình huống:

| Tình huống | Bất biến cần bảo vệ | Ranh giới phải đi qua |
| --- | --- | --- |
| Tạo đơn hợp lệ | API trả mã thành công, tồn tại đúng một đơn với dữ liệu đã xác nhận | HTTP/controller → service → repository → PostgreSQL |
| Payload thiếu hoặc sai | API trả 400; không tạo đơn ngoài ý muốn | JSON binding/validation → controller → persistence |
| Sản phẩm hết hàng | Không có tồn kho âm; không sinh bản ghi “đã xác nhận” | Service → transaction → database |
| Thanh toán thất bại | Không đánh dấu PAID; lưu trạng thái hoặc hành động bù trừ đúng với đặc tả | Service ↔ payment client ↔ database |
| Đã lưu đơn nhưng broker tạm lỗi | Event cần gửi vẫn được giữ lại để thử tiếp nếu ứng dụng dùng transactional outbox | DB transaction → outbox → publisher |
| Consumer nhận lại cùng event | Không phát sinh hai lần giao hàng hoặc ghi nợ | Broker → consumer → unique key / idempotency store |
| Người dùng khác truy cập đơn | Trả 403 hoặc 404 theo chính sách; không lộ dữ liệu | Authentication/authorization → API → repository |

Cột “bất biến” giúp test không chỉ khẳng định đã gọi một method. Với xử lý bất đồng bộ, cần xác định **mốc quan sát**: ví dụ, event cuối cùng đã được xử lý trong thời hạn hợp lý, thay vì kỳ vọng mọi việc xảy ra tức thì sau HTTP response.

## 5. Ví dụ JUnit + Spring TestContext + PostgreSQL thật

Giả sử ứng dụng dùng **Spring Boot 3.1+**, **JUnit Jupiter**, **Spring Boot Testcontainers**, **Testcontainers PostgreSQL** và một API POST /api/orders. Trong ví dụ này, fixture đã tạo customer có id 101 và sản phẩm BK-01 còn hàng; schema bảng orders được khởi tạo bằng migration của chính ứng dụng.

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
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

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Testcontainers
@SpringBootTest
@AutoConfigureMockMvc
class OrderApiIT {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;
    @Autowired ObjectMapper json;

    @Test
    void taoDonHang_tra201_vaGhiDuLieuXuongPostgres() throws Exception {
        // Fixture độc lập đã tạo customer 101 và tồn kho cho BK-01.
        String request = """
                {"customerId":101,"sku":"BK-01","quantity":2}
                """;

        String response = mvc.perform(post("/api/orders")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(request))
                .andExpect(status().isCreated())
                .andExpect(jsonPath("$.id").isNumber())
                .andReturn().getResponse().getContentAsString();

        long orderId = json.readTree(response).get("id").asLong();

        Integer count = jdbc.queryForObject(
                "SELECT COUNT(*) FROM orders WHERE id = ? AND status = 'CREATED'",
                Integer.class,
                orderId
        );
        assertThat(count).isEqualTo(1);
    }
}
~~~

**Test này xác nhận điều gì?**

- **@SpringBootTest** mở Spring ApplicationContext để dùng controller, service, repository, mapping và transaction của ứng dụng.
- **@AutoConfigureMockMvc** mô phỏng request qua Spring MVC mà không mở cổng TCP thật. Nó kiểm tra routing, binding, filter áp dụng trong MockMvc và tầng application, **không chứng minh** hành vi của mạng hay web server khi triển khai.
- **@Container** khởi động PostgreSQL riêng cho lớp test; **@ServiceConnection** cung cấp chi tiết kết nối cho Spring Boot từ container. Cách này yêu cầu dependency và phiên bản Spring Boot tương ứng.
- **JdbcTemplate** đọc database thật sau khi API xử lý xong. Assertion kiểm tra **tác động được lưu**, thay vì chỉ tin vào response hoặc một lời gọi mock.

Đây là **mẫu minh họa**: tên endpoint, bảng/cột, dữ liệu fixture, trạng thái CREATED và dependency cần khớp với ứng dụng thực tế. Nếu nghiệp vụ cho phép tạo đơn ở trạng thái PENDING thì assertion phải phản ánh trạng thái đó, không mặc định CREATED.

Muốn kiểm tra **socket, HTTP server và cấu hình cổng**, dùng **@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)** với một HTTP client thật (chẳng hạn TestRestTemplate hoặc WebTestClient được cấu hình phù hợp). Muốn kiểm tra SQL đặc thù PostgreSQL, hãy giữ PostgreSQL thật; thay bằng H2 có thể bỏ lọt khác biệt dialect, index và ràng buộc.

### Thử thêm đường lỗi

Từ ca “tạo đơn thành công”, xây dựng các biến thể có mục tiêu:

1. Gửi quantity âm: kỳ vọng 400 và số đơn trong DB không tăng.
2. Gửi sku không tồn tại: xác minh mã lỗi theo hợp đồng và không có dữ liệu dở dang.
3. Buộc bước ghi thứ hai thất bại: xác minh transaction rollback toàn bộ các thay đổi cần tính nguyên tử.
4. Gửi hai request trùng khóa idempotency: hệ thống không tạo hai đơn hoặc hai lệnh thanh toán.
5. Dùng cùng request nhưng người gọi thiếu quyền: xác minh status và không tạo side effect.

Đừng áp đặt giá trị status, rollback hay retry từ ví dụ nếu ứng dụng có chính sách nghiệp vụ khác. Hãy dùng tiêu chí chấp nhận của hệ thống để định nghĩa kết quả đúng.

## 6. Tích hợp messaging và phụ thuộc bên ngoài

### Message broker

Đối với luồng **OrderCreated → broker → ShippingConsumer**, nên có ít nhất một test dùng đúng công nghệ broker trong production (ví dụ Kafka hoặc RabbitMQ chạy bằng Testcontainers) để kiểm tra topic/queue, routing, serialization và consumer. Một test chỉ gọi thẳng phương thức **onMessage(...)** sẽ bỏ qua phần lớn ranh giới đó.

Các tình huống cần ưu tiên: schema message tương thích, message có thể nhận lại nhiều lần, consumer thất bại giữa xử lý và acknowledge, retry/dead-letter đúng cấu hình, và thứ tự message nếu nghiệp vụ có yêu cầu. **“Exactly once” ở lớp nghiệp vụ** thường cần khóa idempotency hoặc ràng buộc uniqueness; không nên suy ra từ việc broker chỉ gửi một message trong một lần test.

Để xác minh thao tác ghi DB và xuất event có độ tin cậy, có thể dùng **transactional outbox**: tạo đơn và bản ghi outbox trong cùng transaction; publisher đọc outbox rồi gửi message. Test cần xác minh đơn và outbox cùng commit hoặc rollback, và trường hợp publish lỗi vẫn giữ trạng thái đủ để retry. Đây là một lựa chọn kiến trúc, không phải yêu cầu cho mọi ứng dụng.

### HTTP API bên ngoài

Đối với payment provider do bên thứ ba vận hành, integration test thường khởi chạy server giả lập ở **ranh giới mạng** (như WireMock hoặc MockWebServer) thay vì gọi môi trường production. Lúc đó HTTP client của ứng dụng vẫn chạy thật, còn bên cung cấp trả các phản hồi có kiểm soát.

Một bộ kịch bản hữu ích gồm: 200/201 thành công, 400 do request không hợp lệ, 401 khi token sai, 429 bị giới hạn tần suất, 503 tạm lỗi, response body khác schema và timeout. Kiểm tra **URL, method, header, body**, chuyển đổi lỗi, retry/backoff, và việc lặp request có kèm idempotency key khi cần.

Test với mock HTTP server chỉ xác minh **ứng dụng tuân thủ hợp đồng đã mô phỏng**. Nó không thể chứng minh provider thật hiện vẫn thực hiện đúng hợp đồng; khi cần, bổ sung contract test hoặc một số kiểm tra có kiểm soát với sandbox của provider.

## 7. Fixture, transaction và cô lập dữ liệu

Test ổn định phải có thể chạy riêng, chạy lại và chạy theo thứ tự bất kỳ mà vẫn cho cùng kết quả với cùng mã nguồn, cấu hình và dữ liệu đầu vào.

| Thực hành | Vì sao cần | Lưu ý |
| --- | --- | --- |
| Container database tạm theo test suite/lớp | Cô lập khỏi database máy cá nhân và CI khác | Dùng migration thật; tránh phụ thuộc một schema dựng tay lỗi thời |
| Fixture nhỏ, đặt tên có nghĩa | Người đọc thấy rõ trạng thái ban đầu | Chỉ tạo customer, product, tồn kho cần cho kịch bản; tránh seed toàn bộ production |
| Cleanup hoặc rollback có chủ đích | Test không làm bẩn dữ liệu của nhau | Cleanup phải tôn trọng khóa ngoại; cấu hình song song cần phân vùng dữ liệu |
| Mã định danh duy nhất | Tránh xung đột giữa test chạy đồng thời | Có thể dùng UUID hoặc namespace riêng cho mỗi test |
| Đồng hồ có thể điều khiển | Kiểm tra hạn thanh toán, TTL, ngày hết hạn | Inject Clock khi có thể; đừng phụ thuộc giờ thật hoặc timezone máy CI |
| Chờ theo điều kiện cho async | Consumer và publisher có độ trễ | Poll đến khi bất biến đúng hoặc timeout; tránh Thread.sleep cố định |
| Log và bằng chứng khi thất bại | Dễ truy nguyên lỗi không ổn định | Ghi request/correlation id, lỗi container và trạng thái DB/message liên quan |

**Cẩn thận với @Transactional trên phương thức test:** Spring TestContext thường rollback transaction do test quản lý sau mỗi test, tiện cho nhiều repository test. Nhưng khi request chạy qua HTTP server trên thread khác, transaction phía server không nằm trong transaction của test; rollback phía test **không thể được coi là cleanup**. Với messaging/async cũng vậy. Ngay cả khi dùng MockMvc cùng thread, rollback của test có thể che lỗi về commit thực tế. Muốn xác minh dữ liệu đã commit, hãy để nghiệp vụ tự quản lý transaction và kiểm tra trạng thái sau khi request hoàn tất, với cơ chế cleanup riêng.

Cô lập dữ liệu không chỉ là xóa bảng. Đừng để các bài test chia sẻ topic, consumer group, cache key, cổng server hay đối tượng mutable toàn cục theo cách khiến kết quả phụ thuộc vào thứ tự thực thi.

## 8. Quy trình thiết kế một ca integration test đáng tin

1. **Chọn rủi ro:** ví dụ đơn đã trả 201 nhưng không lưu được, consumer xử lý trùng, hoặc client hiểu sai response 503.
2. **Vẽ đường đi:** liệt kê điểm vào, các thành phần chạy thật, ranh giới được giả lập, cùng trạng thái cần quan sát.
3. **Định nghĩa bất biến:** mô tả kết quả bằng nghiệp vụ, dữ liệu và trạng thái cuối; ưu tiên assertion quan sát được.
4. **Tạo fixture tối thiểu:** khởi tạo đủ khách hàng, sản phẩm, quyền, cấu hình và trạng thái phụ thuộc cần thiết.
5. **Kích hoạt qua điểm vào thật:** HTTP, repository adapter, publish event hoặc consumer; tránh gọi tắt một method nếu điểm nối đó là mục tiêu của test.
6. **Quan sát cả đầu ra và tác động:** status, response, hàng dữ liệu, event, HTTP request sang dependency và trạng thái rollback/retry.
7. **Kiểm tra tình huống âm:** invalid input, lỗi database, timeout, trả trùng, thiếu quyền hoặc tranh chấp đồng thời theo mức rủi ro.
8. **Chạy lại trong môi trường cô lập:** có timeout hợp lý, cleanup rõ ràng và đủ chẩn đoán khi CI thất bại.

Một test không nhất thiết cần nhiều assertion; các assertion phải cùng chứng minh **một bất biến**. Nếu test đòi hỏi fixture quá lớn hoặc rất nhiều hệ thống, hãy cân nhắc chia theo ranh giới để lỗi dễ khoanh vùng.

## 9. Những hiểu lầm cần tránh

- **“Có @SpringBootTest là đã có integration test tốt.”** Khởi tạo context phát hiện lỗi wiring, nhưng chưa kiểm tra đường tương tác và trạng thái nghiệp vụ nếu không kích hoạt chúng.
- **“Mock repository rồi gọi service vẫn kiểm tra được database.”** Mock chỉ kiểm tra cách service dùng repository, không kiểm tra driver, migration, constraint và transaction thật.
- **“Mọi integration test phải gọi dịch vụ bên ngoài thật.”** Một server giả lập HTTP có kiểm soát thường phù hợp hơn để kiểm tra client của mình; khả năng tương thích với provider thật cần kênh xác minh bổ sung.
- **“Dùng database in-memory luôn đủ.”** Chỉ đúng nếu rủi ro không phụ thuộc engine/dialect mục tiêu và có bằng chứng phù hợp.
- **“Test pass là event chỉ xử lý đúng một lần.”** Chạy một lần không chứng minh tính idempotent khi giao hàng trùng hoặc retry.
- **“Rollback test giải quyết mọi vấn đề cô lập.”** Background worker, request từ thread khác và dịch vụ ngoài có vòng đời transaction riêng.

## 10. Bài thực hành tự kiểm tra

Thiết kế ba ca integration test cho một API **POST /api/reservations**: service kiểm tra số chỗ còn lại, ghi reservation vào PostgreSQL và công bố **ReservationCreated** qua broker.

- **Ca A — thành công:** request hợp lệ trả trạng thái theo API contract; DB có reservation và số chỗ giảm đúng; event thể hiện cùng reservation ID.
- **Ca B — hết chỗ:** không tạo reservation vượt sức chứa; không phát event thành công; kết quả lỗi đúng contract.
- **Ca C — nhận event lặp:** consumer nhận cùng event hai lần nhưng chỉ tạo một tác động nghiệp vụ ở hệ thống đích.

Với mỗi ca, hãy ghi rõ: **điểm vào**, **thành phần thật**, **test double nếu có**, **fixture**, **bất biến**, **cách quan sát DB/broker**, **cách cleanup**, và **giới hạn bao phủ**. Nếu không thể chỉ ra cơ chế nào khiến test bắt được lỗi bạn lo ngại, hãy điều chỉnh ranh giới hoặc assertion trước khi viết thêm mã.

## Ghi nhớ

Kiểm thử tích hợp trả lời câu hỏi: **“Khi các thành phần này thực sự tương tác, chúng có giữ đúng hợp đồng và bất biến nghiệp vụ không?”** Giá trị của nó nằm ở việc tìm lỗi tại điểm nối: ánh xạ HTTP, cấu hình Spring, schema và transaction của database, message serialization/retry/idempotency, và hành vi client trước phụ thuộc bên ngoài. Hãy dùng JUnit, Spring TestContext, Testcontainers cùng fixture và cô lập dữ liệu để biến những rủi ro ấy thành bằng chứng lặp lại được trên CI.
