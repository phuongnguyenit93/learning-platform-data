# Giới hạn quyền truy cập của cơ chế chuẩn bị trạng thái

Trong Pact provider verification, một interaction chỉ có ý nghĩa khi provider ở đúng tiền điều kiện. Nếu Order Service mong Inventory Service trả `409/INSUFFICIENT_STOCK`, verifier cần đặt tồn kho của một SKU về 0 trước khi gửi request. Việc này thường do một **provider state handler** mang annotation `@State` thực hiện; khi verifier chạy từ xa, có thể cần một **state-change endpoint** hoặc cơ chế thiết lập fixture tương đương.

Khả năng tạo, xóa và thay đổi dữ liệu để kiểm thử rất hữu ích, nhưng cũng là quyền lực nhạy cảm. Một handler có thể sửa tồn kho, tài khoản, quyền người dùng, khóa idempotency hoặc trạng thái đơn hàng. Nếu dùng chung tài khoản database quyền cao, mở endpoint setup ra mạng công cộng hoặc cho phép Pact artifact chỉ định câu SQL tùy ý, một cơ chế phục vụ kiểm thử có thể biến thành đường truy cập không được kiểm soát.

**Mục tiêu bài học:** thiết kế việc chuẩn bị provider state theo nguyên tắc **quyền tối thiểu (least privilege)**, giới hạn môi trường và tài nguyên được phép sửa, phân biệt quyền của verifier với quyền của consumer, bảo vệ dữ liệu test, xác minh ranh giới bảo mật và quản trị các quyền này trong CI/CD. Ví dụ sử dụng Java/Spring Boot, Pact JVM, Pact Broker và một Inventory Service có API giữ hàng.

## 1. Provider state là gì và có quyền làm gì?

Một consumer có thể mô tả interaction:

```java
@Pact(consumer = "OrderService", provider = "InventoryService")
RequestResponsePact insufficientStock(PactDslWithProvider builder) {
    return builder
        .given("SKU-901 has no available stock")
        .uponReceiving("a reservation request when stock is exhausted")
        .path("/api/reservations")
        .method("POST")
        .headers(Map.of("Content-Type", "application/json"))
        .body(new PactDslJsonBody()
            .stringValue("sku", "SKU-901")
            .integerValue("quantity", 2))
        .willRespondWith()
        .status(409)
        .headers(Map.of("Content-Type", "application/problem+json"))
        .body(new PactDslJsonBody()
            .stringValue("code", "INSUFFICIENT_STOCK"))
        .toPact();
}
```

`given(...)` khai báo một điều kiện cần có **trước khi provider verification phát request**. Nó không tự thay đổi database. Ở phía provider, nhóm sở hữu Inventory Service ánh xạ tên state này đến một hàm setup được kiểm soát, ví dụ:

```java
@State("SKU-901 has no available stock")
void noAvailableStock() {
    inventoryFixture.setAvailable("SKU-901", 0);
}
```

Ở đây `inventoryFixture` là tiện ích test do dự án tự xây dựng; `@State` thuộc tích hợp Pact provider, còn tên method và thao tác fixture do nhóm provider quyết định.

**Ranh giới tin cậy quan trọng:** Pact artifact có thể **yêu cầu một state đã được provider hỗ trợ**, nhưng không nên có quyền định nghĩa mã lệnh, câu SQL hay quyền truy cập mới cho provider. Bên sở hữu provider phải kiểm soát **state nào được phép thực hiện, với tham số nào, trên môi trường nào và dưới danh tính nào**.

Có ba vai trò cần tách rõ:

| Vai trò | Việc được phép thực hiện | Việc không nên được quyền |
|---|---|---|
| **Consumer author** | Viết Pact interaction và tên/provider-state parameters cần thiết | Chạy câu SQL tùy ý, mở khóa production hoặc tạo tài khoản quản trị |
| **Provider verifier** | Đọc Pact, yêu cầu setup state hợp lệ, gửi request và đối chiếu response | Truy cập mọi database, bật chế độ bỏ qua authorization, gọi API quản trị không liên quan |
| **Provider state handler/fixture** | Thiết lập đúng dữ liệu test được cấp phép | Sửa dữ liệu tenant khác, xóa toàn bộ hệ thống, truy cập secret production |

Hãy coi state setup là một **bề mặt có quyền ghi** cần được quản trị như migration/test data management, không phải một tiện ích vô hại.

## 2. Luồng dữ liệu và những ranh giới tin cậy

```mermaid
flowchart TD
    A[Consumer code + Pact interactions] --> B[Pact Broker / Pact file]
    B --> C[Provider verifier CI]
    C --> D{Tên state và tham số được cho phép?}
    D -->|Không| X[Fail closed: từ chối setup]
    D -->|Có| E[Provider state handler]
    E --> F[Test-only fixture service]
    F --> G[(Database / broker cô lập)]
    C --> H[HTTP request theo Pact]
    H --> I[Ứng dụng provider thật]
    I --> G
    I --> J[HTTP response thực]
    J --> C
```

Luồng này bao gồm hai kiểu quyền khác nhau:

- **Control plane của kiểm thử:** nạp Pact, yêu cầu chuẩn bị state, thiết lập dữ liệu, dọn dữ liệu và công bố kết quả.
- **Data plane của API:** gửi request như một client bình thường và kiểm tra response, bao gồm authentication/authorization của chính API.

Không nên dùng quyền quản trị của state setup làm danh tính cho request HTTP đang được xác minh. Ví dụ, state handler có thể seed một reservation thuộc tenant `tenant-order-test`, nhưng verifier vẫn phải gửi request với principal/role phù hợp để kiểm tra API authorization thật. Nếu mọi request được chạy bằng superuser test, nhánh `403 Forbidden` có thể không bao giờ được kiểm chứng.

### 2.1. Hai mô hình triển khai state setup

**Mô hình A — Handler trong cùng tiến trình test:** JUnit Jupiter provider verification khởi chạy Spring Boot test context, gọi `@State` method trực tiếp trong JVM của test rồi phát HTTP request tới provider trên cổng test. Đây thường là lựa chọn đơn giản hơn vì không cần công bố endpoint setup qua HTTP.

**Mô hình B — Thiết lập từ xa:** verifier chạy ở tiến trình/container khác hoặc provider được chạy trên môi trường riêng. Một cơ chế setup state qua HTTP, message hoặc job có thể được dùng để chuẩn bị dữ liệu. Đây là một bề mặt mạng mới và cần kiểm soát danh tính, phân quyền, network access và vòng đời endpoint.

Nếu mô hình A đáp ứng nhu cầu, **không nên tự thêm endpoint setup từ xa** chỉ vì tiện. Giảm bề mặt tấn công là một cách thực hiện least privilege hiệu quả.

## 3. Mô hình đe dọa: điều gì có thể xảy ra nếu cấp quyền quá rộng?

| Nguồn rủi ro | Quyền quá rộng | Hậu quả có thể có | Kiểm soát ưu tiên |
|---|---|---|---|
| Pact state name/params ngoài mong đợi | Handler thực thi tác vụ động theo chuỗi | Truy cập/xóa dữ liệu không định trước | Allowlist tên state, schema và kiểm tra tham số |
| CI runner dùng tài khoản DB admin | Quyền trên mọi schema/database | Sửa/xóa dữ liệu ngoài phạm vi test | Tài khoản test riêng, grants tối thiểu |
| State endpoint công khai | Ai có URL cũng gọi được setup | Reset dữ liệu, tạo user, thay trạng thái | Không triển khai production; private network + xác thực mạnh |
| Test và production dùng chung credentials | Setup vô tình kết nối production | Sự cố dữ liệu sản xuất | Tách tài khoản, secret, endpoint và hạ tầng |
| State handler không giới hạn tenant | Có thể sửa mọi tenant | Rò rỉ hoặc phá dữ liệu tenant khác | Tenant test cố định, row isolation, kiểm tra ownership |
| Cleanup dùng `DELETE` toàn bảng | Quyền và phạm vi quá rộng | Xóa dữ liệu test của job khác | Xóa theo namespace/run ID, môi trường dùng riêng |
| Log Pact/CI chứa secrets | Lộ credential từ artifact/log | Truy cập trái phép hệ thống khác | Redact, secret manager, quyền truy cập artifact |
| Provider state bỏ qua auth của API | Test request luôn được coi là admin | False confidence về `401/403` | Giữ security chain thật, test identity tách biệt |
| Broker/Pact artifact không được quản trị | Tên state lạ và inputs không tin cậy | Kích hoạt lỗi hoặc thao tác không được kiểm soát | Pin contract version, review, fail unknown state |

Bề mặt rủi ro không chỉ là endpoint mạng. Một `@State` method chỉ chạy trong test JVM vẫn có thể gây hại nếu test runner được cấp network access và credentials của môi trường không đúng.

## 4. Nguyên tắc quyền tối thiểu áp dụng cho provider state

Thiết kế an toàn nên thỏa **năm giới hạn đồng thời**:

1. **Giới hạn mục đích:** mỗi state chỉ thiết lập đúng tiền điều kiện cần cho một nhóm interaction; không cung cấp công cụ quản trị tổng quát.
2. **Giới hạn môi trường:** chỉ hoạt động trên môi trường kiểm thử được chỉ định rõ, không dựa vào một header `X-Test-Mode` mà client có thể tự gửi.
3. **Giới hạn tài nguyên:** chỉ sửa các bảng, hàng, topic, queue hoặc tenant test cần thiết.
4. **Giới hạn danh tính và thời gian:** dùng identity/credential chuyên dụng, token ngắn hạn và quyền chỉ trong phiên chạy CI nếu có thể.
5. **Giới hạn quan sát và khôi phục:** có audit tối thiểu, dữ liệu có thể dọn sạch và verification failure không để lại trạng thái dùng chung không kiểm soát.

Một quy tắc đánh giá dễ nhớ:

> State setup cần đủ quyền để **tạo đúng bối cảnh kiểm thử**, nhưng không được có quyền để **đổi hành vi hoặc dữ liệu ngoài bối cảnh đó**.

Chẳng hạn, kiểm thử thiếu hàng chỉ cần đặt `available=0` cho một SKU thuộc tenant test. Không cần tài khoản superuser có thể sửa giá, thông tin khách hàng, role hoặc bảng thanh toán.

## 5. Để provider tự sở hữu danh sách state được phép

Không nên xây một dispatcher tự động nhận tên state rồi gọi method/SQL dựa trên tên đó. Thay vào đó, tạo các handler cụ thể do repository provider quản lý:

```java
@State("SKU-901 has no available stock")
void noStock() {
    fixture.resetReservationsFor("tenant-pact", "SKU-901");
    fixture.setAvailable("tenant-pact", "SKU-901", 0);
}

@State("SKU-901 has five units available")
void enoughStock() {
    fixture.resetReservationsFor("tenant-pact", "SKU-901");
    fixture.setAvailable("tenant-pact", "SKU-901", 5);
}
```

Điều này có ba lợi ích: state name thể hiện rõ ý nghĩa, thao tác có thể review trong code, và Pact không thể yêu cầu một state mới chưa được provider chấp thuận mà âm thầm chạy mã tùy ý.

**Unknown state phải làm verification thất bại.** Không nên chuyển mọi tên state không nhận diện thành “setup mặc định thành công” vì như vậy test có thể chạy trên dữ liệu sai rồi trả kết quả giả.

### 5.1. Tránh API setup dạng “thực thi bất kỳ”

Ví dụ thiết kế **không nên dùng**:

```json
{
  "action": "executeSql",
  "sql": "DELETE FROM reservations",
  "database": "any"
}
```

Hoặc:

```json
{
  "state": "run-command",
  "params": {
    "command": "some shell command"
  }
}
```

State handler không nên biến input từ Pact artifact thành quyền thực thi SQL/shell, tên đường dẫn file hoặc lệnh quản trị. Cho dù Broker là hệ thống nội bộ, artifact vẫn đi qua nhiều tác giả, nhánh và hệ thống CI; phải coi những trường do phía khác cung cấp là **dữ liệu có độ tin cậy giới hạn**.

## 6. Provider-state parameters: dữ liệu đầu vào không phải giấy phép

Pact có thể mô tả state kèm parameters, ví dụ:

```json
{
  "name": "stock level for test SKU",
  "params": {
    "sku": "SKU-901",
    "available": 0
  }
}
```

Parameters hữu ích để tái sử dụng handler. Nhưng nếu một handler nhận `sku`, `tenant` hoặc `available` trực tiếp rồi cập nhật database không có giới hạn, một Pact ngoài mong đợi có thể yêu cầu sửa mọi SKU hoặc chuyển tồn kho thành số âm/giá trị cực lớn.

Ví dụ Java theo hướng **validate rồi mới ghi**, dùng API của fixture do dự án tự cung cấp:

```java
@State("stock level for test SKU")
void setStockLevel(Map<String, Object> params) {
    Object skuValue = params.get("sku");
    Object availableValue = params.get("available");

    if (!(skuValue instanceof String sku)
            || !sku.matches("SKU-TEST-[0-9]{1,5}")) {
        throw new IllegalArgumentException(
            "Only dedicated test SKUs are allowed");
    }

    if (!(availableValue instanceof Number amount)
            || amount.intValue() < 0
            || amount.intValue() > 20
            || amount.doubleValue() != amount.intValue()) {
        throw new IllegalArgumentException(
            "Invalid test stock quantity");
    }

    fixture.setAvailable(
        "tenant-pact", sku, amount.intValue());
}
```

Ý tưởng quan trọng:

- **Tenant không lấy từ Pact params** nếu không có lý do được ủy quyền và xác minh phù hợp; dùng tenant fixture cố định.
- Giới hạn SKU vào namespace test, không cho update mã hàng thật.
- Giới hạn range và kiểu của quantity.
- Bất kỳ giá trị sai nào đều phải fail, không tự làm tròn hoặc biến thành “mặc định”.
- Thao tác fixture chỉ nhận những trường đã được xét duyệt.

Đây là đoạn minh họa cho `Map` state params ở Pact JVM; các kiểu số thực tế sau deserialize có thể khác nhau theo version. Trong dự án thật nên chuyển đổi kiểu một cách tường minh, từ chối NaN/Infinity/tràn số và dùng bộ validate DTO/test fixture phù hợp. Khi không cần dynamic parameters, handler cố định ở mục trước **đơn giản và an toàn hơn**.

## 7. Tài khoản database cho setup state: tách khỏi admin và production

Một hướng thiết kế là dùng **database/schema test chuyên biệt** được tạo trước, chỉ cấp credential cần thiết cho fixture. Trong test pipeline:

- Account `inventory_app_test`: quyền thông thường để ứng dụng provider chạy.
- Account `inventory_fixture_writer`: quyền sửa đúng tập bảng/hàng test phục vụ chuẩn bị trạng thái.
- Account `inventory_migration_test`: quyền schema migration khi dựng môi trường test; không giữ quyền này trong runtime verifier nếu không cần.
- **Không có credential production** trong bất kỳ account nào ở trên.

Ma trận minh họa:

| Đối tượng | Quyền nên có | Quyền cần tránh |
|---|---|---|
| `inventory_fixture_writer` | `SELECT`, `INSERT`, `UPDATE`, `DELETE` trên bảng fixture cần thiết trong DB test | `CREATE DATABASE`, `DROP SCHEMA`, thay user/role, truy cập production |
| `inventory_app_test` | Quyền runtime ứng dụng trên test DB | Quyền quản trị hoặc truy cập schema khác |
| `inventory_migration_test` | DDL cần thiết trong bước provisioning | Được dùng làm datasource mặc định của state handler |
| Verifier process | Gọi handler/state endpoint được cho phép | Credential database toàn quyền nếu không cần |
| Consumer CI | Chạy Pact mock và publish contract | Kết nối DB provider hoặc gọi endpoint setup nội bộ |

Nếu hệ thống dùng PostgreSQL, SQL Server hoặc MySQL, cách thiết lập role/grant cụ thể sẽ khác. Không cần cung cấp một script `GRANT ALL PRIVILEGES` cho nhanh; hãy xác định thao tác fixture cần những bảng nào rồi cấp đúng quyền đó.

### 7.1. Least privilege còn nằm ở cấp bản ghi

Quyền `UPDATE inventory` trên một bảng test vẫn rộng nếu nhiều job chia sẻ bảng đó. Có thể thêm:

- Tenant/namespace riêng theo job.
- Số SKU test có prefix được phép.
- Row-level security khi database và kiến trúc hỗ trợ.
- Khóa dữ liệu theo test run ID.
- DB container riêng cho mỗi pipeline.
- Các hàm fixture chuyên dụng thay vì đưa raw `JdbcTemplate` cho mọi handler.

Cơ chế mạnh nhất thường là **môi trường dữ liệu riêng có thể hủy**, kết hợp credential chỉ hợp lệ trong môi trường đó.

### 7.2. Không dùng backup/restore production tùy tiện

Dữ liệu khách hàng thật không nên được copy nguyên sang môi trường verification. Nếu cần dữ liệu có cấu trúc giống production, dùng tập dữ liệu tổng hợp hoặc bản được xử lý ẩn danh theo quy trình quản trị dữ liệu. Pact interaction và logs cũng không được chứa PII, token hoặc mật khẩu thật.

## 8. Fixture service có bề mặt thao tác nhỏ

Một cách giới hạn quyền trong code là để `@State` handler gọi **fixture API chuyên dụng**, không gọi repository quản trị tổng quát.

Ví dụ khung Spring trong test source set:

```java
@Component
final class InventoryTestFixture {

    private static final String TENANT = "tenant-pact";

    private final JdbcTemplate jdbc;

    InventoryTestFixture(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    void setAvailable(String sku, int available) {
        if (!sku.matches("SKU-TEST-[0-9]{1,5}")
                || available < 0 || available > 20) {
            throw new IllegalArgumentException(
                "Out-of-scope provider-state mutation");
        }

        int updated = jdbc.update(
            "UPDATE test_inventory " +
            "SET available = ? " +
            "WHERE tenant_id = ? AND sku = ?",
            available, TENANT, sku
        );

        if (updated != 1) {
            throw new IllegalStateException(
                "Test inventory row is not available");
        }
    }
}
```

Ví dụ giả định bảng `test_inventory` đã được tạo và seed sẵn trong test DB. `JdbcTemplate` dùng parameter binding cho giá trị, không nối trực tiếp các tham số thành câu SQL. Nếu cập nhật 0 hoặc nhiều hơn 1 hàng, fixture fail thay vì âm thầm bỏ qua hoặc chỉnh sai phạm vi.

**Lưu ý:** kiểm tra prefix trong Java chỉ là một lớp bảo vệ; credential/database/tenant vẫn phải được cô lập. Đừng tin rằng `sku.startsWith("SKU-TEST-")` đủ để bảo vệ production khi tài khoản kết nối database thật có quyền sửa dữ liệu rộng.

Trong ứng dụng thật có thể cần reset reservation rows liên quan, seed stock trước khi update, hoặc chạy trong transaction phù hợp. Các thao tác đó phải có phương thức riêng với phạm vi rõ, không mở API `executeAnything(...)`.

## 9. Cấu hình Pact provider verification ở cùng JVM test

Trong trường hợp đơn giản, JUnit Jupiter gọi handler `@State` trong quá trình verification. Khung test:

```java
import au.com.dius.pact.provider.junit5.HttpTestTarget;
import au.com.dius.pact.provider.junit5.PactVerificationContext;
import au.com.dius.pact.provider.junit5.PactVerificationInvocationContextProvider;
import au.com.dius.pact.provider.junitsupport.Provider;
import au.com.dius.pact.provider.junitsupport.State;
import au.com.dius.pact.provider.junitsupport.loader.PactFolder;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.TestTemplate;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;

@Provider("InventoryService")
@PactFolder("src/test/resources/pacts")
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class InventoryPactProviderTest {

    @LocalServerPort
    int port;

    @Autowired
    InventoryTestFixture fixture;

    @BeforeEach
    void setTarget(PactVerificationContext context) {
        if (context != null) {
            context.setTarget(
                new HttpTestTarget("localhost", port)
            );
        }
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }

    @State("SKU-TEST-901 has no available stock")
    void unavailable() {
        fixture.setAvailable("SKU-TEST-901", 0);
    }

    @State("SKU-TEST-901 has five units available")
    void available() {
        fixture.setAvailable("SKU-TEST-901", 5);
    }
}
```

Khung này giả định đã có fixture được đăng ký trong test context, provider controller thật, test database đã seed dữ liệu và Pact interaction tương ứng. Phần `@PactFolder` chỉ minh họa cách cung cấp contract cục bộ; khi dùng Pact Broker, nguồn Pact và selectors sẽ được cấu hình riêng.

Các ranh giới trong cách làm này:

- `@State` handler là mã do **provider team** viết trong test class.
- Verifier chỉ chọn **một state đã được đăng ký** bằng tên và thực hiện request theo Pact.
- Fixture chỉ được phép sửa test DB theo các giới hạn đã đặt.
- Provider request đi qua `HttpTestTarget`, không trả response giả từ fixture.
- Không cần expose một đường HTTP setup state công khai.

Một test xanh chỉ có ý nghĩa với đúng cấu hình provider, dữ liệu test và các interaction đã chạy. JUnit báo “0 tests” hoặc thiếu provider state handler không được coi là verification thành công.

## 10. Khi nào phải có state-change endpoint từ xa?

Có những kiến trúc không thể gọi `@State` trong cùng JVM với provider, ví dụ verifier chạy trong một container riêng còn provider được triển khai trên môi trường thử nghiệm độc lập. Khi đó nhóm có thể cần một endpoint hoặc service điều phối setup fixture.

Ví dụ **giao thức minh họa**, không phải endpoint Pact chuẩn bắt buộc trong mọi stack:

```http
POST /internal/test-support/provider-state HTTP/1.1
Content-Type: application/json
Authorization: Bearer <short-lived-ci-credential>

{
  "state": "SKU-TEST-901 has no available stock",
  "params": {},
  "action": "setup"
}
```

Một số công cụ Pact verifier hỗ trợ cấu hình state-change URL hoặc callback tương ứng, nhưng tên endpoint, cấu trúc body, authentication và cách gọi setup/teardown phụ thuộc công cụ/phiên bản. Cần kiểm tra **khả năng cấu hình thực của verifier đang dùng**; đừng đưa một endpoint ví dụ vào sản phẩm rồi mặc định mọi bản Pact sẽ gọi nó.

Để thiết kế an toàn, endpoint như vậy phải đồng thời:

1. **Chỉ tồn tại trong môi trường kiểm thử cô lập.** Nếu có thể, build/test deployment riêng không chứa endpoint này ở production.
2. **Chỉ tiếp cận qua private network** hoặc loopback nếu verifier cùng host; không công bố qua public ingress.
3. **Có xác thực và phân quyền riêng** cho identity `pact-state-setup`, không dùng secret dài hạn hardcode.
4. **Chỉ cho phép POST/operation được định nghĩa**, không cung cấp API shell/SQL/URL tùy ý.
5. **Chỉ chấp nhận danh sách state và params được định nghĩa sẵn**, kiểm tra input và giới hạn kích thước.
6. **Chỉ được sửa resources thuộc test namespace**, bằng tài khoản DB/broker quyền tối thiểu.
7. **Có rate limit, timeout và audit** phù hợp, không cho một verifier điều khiển vô hạn.
8. **Fail closed** khi thiếu xác thực, state chưa đăng ký, input ngoài phạm vi hoặc test environment không hợp lệ.

**Endpoint “nội bộ” không đồng nghĩa an toàn.** Nếu accessible từ tất cả pod trong cluster, một service bị chiếm quyền có thể gọi nó. NetworkPolicy/security group và application-level authorization cần phối hợp.

## 11. Không cấp quyền setup bằng một header do client tự đặt

Một anti-pattern nguy hiểm:

```java
// Ví dụ KHÔNG nên sử dụng:
if ("true".equals(request.getHeader("X-Test-Mode"))) {
    bypassAuthorization();
    resetInventory();
}
```

Bất kỳ client nào gửi được header đó có thể kích hoạt đặc quyền nếu code chạy trong môi trường có route tương ứng. Cũng không nên dựa đơn độc vào `spring.profiles.active=test` vì một sai sót cấu hình deployment có thể bật profile này ngoài dự kiến.

Chiến lược an toàn hơn:

- Tách state setup vào **test source set**, test-only container hoặc một service chỉ được triển khai trong hệ thống kiểm thử.
- Có kiểm tra deployment policy đảm bảo artifact production **không chứa** route/admin bean phục vụ setup nếu kiến trúc cho phép.
- Nếu bắt buộc dùng cùng artifact, dùng nhiều lớp bảo vệ: profile kiểm soát qua deployment, private network, identity riêng, allowlist state và credential DB chỉ cho test.
- Giữ security filter chain của API production đối với các request Pact verification thực sự kiểm tra authentication/authorization.

### 11.1. Ranh giới giữa setup privilege và request identity

Giả sử test consumer mong:

```http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json

{"code":"ACCESS_DENIED"}
```

State handler có thể tạo một reservation của tenant `tenant-pact`. Nhưng request HTTP tới provider nên dùng identity **không có quyền xem** reservation đó, để security layer thực sự trả `403`. Nếu verifier truyền credential của fixture writer hoặc bypass authorization, test có thể trả `200` và không còn đo đúng hành vi cần kiểm tra.

Tách biệt:

| Loại danh tính | Được phép | Không được phép |
|---|---|---|
| **State setup identity** | Tạo/đặt fixture trong test DB hoặc gọi setup endpoint | Dùng như principal đại diện cho mọi user request |
| **Authenticated test user** | Gọi API theo vai trò cụ thể | Sửa fixture trực tiếp, nâng role |
| **Unauthenticated request** | Kiểm tra 401/challenge | Nhận secret hoặc đặc quyền từ framework test |
| **Broker CI identity** | Đọc Pact/publish result theo scope | Truy cập database hay endpoint quản trị nếu không cần |

Nếu API yêu cầu JWT, có thể dùng test issuer/keys riêng và claims được giới hạn trong môi trường test. Không dùng production signing keys hay token người dùng thật trong Pact artifact.

## 12. Giữ kiểm thử authorization có giá trị

Một số nhóm giải quyết `401/403` bất ngờ khi provider verification bằng cách tắt toàn bộ Spring Security trong test. Cách làm này có thể phù hợp **chỉ khi security nằm hoàn toàn ngoài ranh giới đang xác minh và có test riêng**, nhưng không được dùng làm bằng chứng rằng provider đã đáp ứng hợp đồng authorization.

Ví dụ các interaction cần kiểm chứng:

| Provider state | Request identity | Expected response |
|---|---|---|
| Reservation tồn tại trong tenant A | Principal tenant A có quyền đọc | `200` và body đúng |
| Reservation tồn tại trong tenant A | Principal tenant B | `403` hoặc `404` theo chính sách che giấu |
| Reservation tồn tại | Không có credential | `401` nếu endpoint yêu cầu xác thực |
| Reservation không tồn tại | Principal được cấp quyền | `404` |
| Stock bằng 0 | Principal đủ quyền giữ hàng | `409/INSUFFICIENT_STOCK` |

State setup chỉ chuẩn bị tài nguyên. Quyết định có được đọc/sửa tài nguyên vẫn thuộc security/domain logic của provider khi verifier gửi request.

**Không nên** gán kết quả `200` cho principal B rồi chỉnh Pact để “phù hợp implementation”. Nếu contract yêu cầu cô lập tenant, trả `200` là một rủi ro bảo mật cần xử lý ở provider hoặc test wiring.

## 13. Đa tenant: giới hạn tài nguyên theo owner và namespace

Với API đa tenant, một state như “reservation exists” là thiếu thông tin. Tối thiểu nên rõ:

- Reservation thuộc tenant nào.
- Principal của request thuộc tenant nào.
- Dataset và idempotency key dành riêng cho test nào.
- State handler được phép tạo đối tượng trong tenant nào.

Ví dụ tên state có ý nghĩa:

```text
reservation res-test-901 belongs to tenant-pact-a
```

Và fixture chỉ cho phép những tenant thử nghiệm đã đăng ký:

```java
private static final Set<String> ALLOWED_TENANTS =
    Set.of("tenant-pact-a", "tenant-pact-b");

void prepareReservation(String tenant, String reservationId) {
    if (!ALLOWED_TENANTS.contains(tenant)
            || !reservationId.startsWith("res-test-")) {
        throw new IllegalArgumentException(
            "Out-of-scope reservation fixture");
    }

    fixtureRepository.createOrReplaceTestReservation(
        tenant, reservationId);
}
```

Đoạn mã giả định repository thực hiện câu lệnh có parameter binding và datasource test đã được hạn chế quyền. Với multi-tenant thực, có thể cần thêm **row-level security**, schema riêng hoặc database riêng để bảo vệ ngay khi code kiểm tra bị bỏ sót.

Một test tốt không chỉ kiểm tra “tenant B không đọc được dữ liệu A” mà còn chắc chắn state setup **không thể tạo dữ liệu test ngoài tenant được phép**.

## 14. Cleanup cũng phải có giới hạn quyền

Một state handler hay được viết với ý định:

```text
Before each interaction:
  TRUNCATE inventory
  INSERT known data
```

Cách này đơn giản nhưng rất nguy hiểm nếu có chung DB hoặc namespace. Nó có thể xóa dữ liệu của interaction khác và yêu cầu đặc quyền DDL/lock rộng hơn cần thiết.

Các chiến lược dọn dữ liệu theo mức độ ưu tiên:

1. **Ephemeral test database/container per pipeline:** bỏ toàn bộ môi trường sau khi job kết thúc; đơn giản về phạm vi.
2. **Namespace/tenant/test run riêng:** chỉ xóa hàng có `test_run_id` hoặc tenant của job.
3. **Trạng thái idempotent:** cập nhật đúng record test được kiểm soát, ví dụ `SET available=0 WHERE tenant_id=? AND sku=?`.
4. **Teardown có kiểm soát:** nếu tool hỗ trợ callback teardown, chỉ xóa tài nguyên do invocation tạo; vẫn phải xử lý trường hợp teardown không chạy do crash.
5. **TTL/garbage collection:** dọn những resource test còn sót, theo ownership và thời gian, không chạy câu lệnh xóa toàn bộ.

Một teardown không phải bảo đảm tuyệt đối: process có thể bị kill, network mất, hoặc verification fail giữa chừng. Phải có chiến lược tự cô lập/dọn ở cấp môi trường, không trông chờ duy nhất vào `@AfterEach` hoặc callback sau test.

### 14.1. Tính lặp lại và test chạy song song

Hai verification có thể cùng dùng `SKU-TEST-901` và thay đổi stock khác nhau. Một test mong 0, test còn lại mong 5, kết quả phụ thuộc lịch chạy. Ngoài thất bại flaky, fixture dùng chung còn có thể che dấu ranh giới quyền.

Chọn một trong các cách:

- Mỗi test run có SKU/tenant riêng nhưng vẫn nằm trong allowed test namespace.
- Dựng database/container riêng.
- Dùng khóa hoặc tuần tự hóa một nhóm test khi không thể cô lập, với lý do và giới hạn rõ ràng.
- Đặt provider state độc lập, không dựa vào tương tác trước đó đã chạy.

## 15. Giới hạn quyền trên broker và hệ thống phụ trợ

Provider state đôi khi cần chuẩn bị message broker, cache, object storage hoặc search index. Cần áp dụng cùng nguyên tắc least privilege cho từng hệ thống.

| Hệ thống | Phạm vi nên cấp | Phạm vi cần tránh |
|---|---|---|
| Database | Schema/bảng test, hàng thuộc run/tenant | DBA/superuser, production DB |
| Kafka/RabbitMQ | Topic/queue test có prefix/namespace quy định | Quản trị toàn broker, xóa topic production |
| Redis/cache | Key prefix test và database/instance test | `FLUSHALL` trên instance dùng chung |
| Object storage | Bucket/prefix test với quyền đọc/ghi/xóa cần thiết | Xóa bucket dùng chung hoặc đọc object khách hàng |
| Search index | Index test riêng | Reindex/delete production collection |
| Identity provider test | Principal và role test hạn chế | Quản lý người dùng thật hoặc tạo global admin |
| Pact Broker | Đọc Pact phù hợp; publish verification theo provider version | Token admin không cần thiết cho runner |

Một trạng thái “user exists and authorized” không cần quyền cấp admin toàn hệ thống. Nếu cần tạo user có role, hãy dùng **test identity service** có allowlist role hoặc seed dữ liệu cố định, không cho Pact params chỉ định tùy ý `ROLE_SUPER_ADMIN`.

Với event-driven contract, chuẩn bị một message test không đồng nghĩa được publish tới topic production. Header sự kiện và message key cũng cần dùng giá trị giả, không mang dữ liệu nhạy cảm.

## 16. Pact Broker không cấp quyền điều khiển provider

Pact Broker là nơi lưu hợp đồng và kết quả verification, không phải một hệ thống cấp phép state mutations. Consumer có thể publish Pact mới, trong đó yêu cầu state:

```json
{
  "name": "stock level for test SKU",
  "params": {
    "sku": "SKU-TEST-901",
    "available": 0
  }
}
```

Provider verifier khi đọc Pact cần:

1. Chọn đúng consumer versions/branches theo chính sách.
2. Chỉ gọi những provider state được provider **đăng ký và xét duyệt**.
3. Validate params trước khi chạm dữ liệu.
4. Không tự download/execute script tùy ý kèm artifact.
5. Ghi kết quả verification theo provider version tương ứng.

**Tác giả Pact không phải quản trị viên của provider.** Dù một Pact mới được publish thành công, nó không được quyền buộc provider tạo bất kỳ người dùng, hóa đơn hay bản ghi nhạy cảm nào ngoài handler đã được triển khai và kiểm soát.

Hệ thống CI nên dùng các danh tính khác nhau:

- Consumer CI: publish Pact theo consumer version.
- Provider CI: đọc Pact thuộc phạm vi cần verify.
- Provider verification publisher: đăng kết quả cho đúng provider/version, nếu workflow yêu cầu.
- Fixture service: ghi dữ liệu test trong môi trường riêng.

Nếu một token có nhiều quyền, phải xem xét lại phân quyền hoặc thời hạn token. Không hardcode Broker URL credential hoặc DB password vào test source hay `pact.json`.

## 17. Quản lý secrets, token và dữ liệu nhạy cảm

Một cơ chế provider-state có thể bị lộ qua logs hoặc artifact ngay cả khi không có endpoint công khai.

Những nơi cần kiểm soát:

- Pact interaction body/header: không ghi `Authorization: Bearer <real token>` hay cookie phiên thực.
- Provider state parameters: không đưa mật khẩu, PII, secret, private key vào Pact.
- CI logs: redaction cho authentication headers, connection strings, token và dữ liệu lỗi.
- Build artifacts: lưu Pact/verification reports ở vị trí có ACL phù hợp.
- Test environment variables: inject từ secret manager theo scope, rotation và thời hạn.
- Logs của fixture: ghi state name, test run ID và kết quả, nhưng không dump toàn bộ record chứa dữ liệu cá nhân.
- Trace/correlation ID: hữu ích để điều tra; không thay thế authorization và không làm khóa bí mật.

Khi cần kiểm tra login hoặc token refresh, dùng **tài khoản tổng hợp** và test issuer/secret riêng, không dùng credential người dùng thật. Nếu credentials cho verification bị lộ, chúng chỉ nên có hiệu lực ở môi trường test cô lập và dễ thu hồi.

## 18. Kiểm tra cấu hình môi trường trước khi cho phép setup

Một phương án phòng vệ nhiều lớp ở khâu test fixture:

```java
@Component
final class ProviderStateEnvironmentGuard {

    private final Environment environment;

    ProviderStateEnvironmentGuard(Environment environment) {
        this.environment = environment;
    }

    void requireAllowedEnvironment() {
        boolean testProfile = Arrays.asList(
            environment.getActiveProfiles()
        ).contains("pact-provider-verification");

        String dbUrl = environment.getProperty(
            "spring.datasource.url", "");

        if (!testProfile ||
                !dbUrl.contains("inventory_pact_test")) {
            throw new IllegalStateException(
                "Provider state setup is not allowed here");
        }
    }
}
```

Đây là **guard minh họa**, không phải cơ chế bảo mật đầy đủ. So sánh substring với JDBC URL có thể bị giả mạo hoặc cấu hình nhầm; active Spring profile cũng có thể bị bật sai. Hệ thống thật cần bảo đảm ở lớp hạ tầng rằng:

- Secrets production không được cấp cho CI job verification.
- Test service account không có quyền đến production network/DB.
- Database/container test được provision riêng và có identity rõ ràng.
- Deployment production không có test-only route/permission, hoặc không thể kích hoạt chúng bằng cấu hình runtime thông thường.
- Policy-as-code/CI deployment checks chặn các manifest bật test endpoint ở môi trường production.

**Guard trong code là lớp phụ**, không phải lý do để dùng credential quyền cao trong cùng runtime.

## 19. Kiểm thử tính giới hạn quyền của chính state setup

Không chỉ thiết kế policy trên giấy. Tạo các test âm nhằm xác nhận setup **không được vượt ranh giới**.

| Trường hợp thử | Kỳ vọng |
|---|---|
| Gọi state không đăng ký | Setup thất bại rõ ràng, không chạy fallback tùy ý |
| `sku=PROD-SKU-1` trong params | Từ chối trước khi ghi database |
| `tenant=tenant-real` | Từ chối hoặc không cho consumer truyền tenant ngoài allowlist |
| `available=-1` hoặc giá trị cực lớn | Validation fail |
| Request tới remote state endpoint không có auth | `401`/`403` hoặc bị network chặn |
| Identity `pact-state-setup` gọi operation quản trị khác | Bị từ chối |
| CI runner thử truy cập production DB | Không có network route/credential |
| Setup một run, kiểm tra tenant/run khác | Không thay đổi record ngoài phạm vi |
| Cleanup trong trạng thái có dữ liệu job khác | Chỉ xóa resource thuộc run được phép |
| Cùng `@State` gọi hai lần | Kết quả idempotent hoặc xử lý được theo thiết kế |

Các bài test này là **ví dụ để tổ chức xây dựng trong môi trường triển khai thực**, không phải lệnh được thực thi trong bài học. Trong một kiến trúc có security group hoặc NetworkPolicy, việc test từ network segment không được phép có thể cần một pipeline security riêng với quyền và khả năng quan sát phù hợp.

### 19.1. Test điều kiện 401/403 không được vô tình bypass

Ngoài việc thử state setup, cần test API:

```text
Given: reservation thuộc tenant-pact-a tồn tại
When:  principal tenant-pact-b gọi GET reservation
Then:  provider trả 403 hoặc 404 theo chính sách API

Given: reservation tồn tại
When:  request không có thông tin xác thực
Then:  provider trả 401 nếu API yêu cầu authentication
```

Ở đây fixture writer có thể tạo reservation, nhưng HTTP request phải đi qua security chain theo identity của consumer giả lập. Nếu test dùng `permitAll()` cho mọi route, hai interaction có thể mất giá trị.

## 20. Xử lý lỗi setup: fail closed, không che mismatch

Khi provider state setup không thành công, cần báo lỗi **setup** thay vì tiếp tục verification trên một trạng thái không biết.

Ví dụ nếu fixture không tìm thấy SKU:

```java
int affected = jdbc.update(
    "UPDATE test_inventory SET available = ? "
        + "WHERE tenant_id = ? AND sku = ?",
    0, "tenant-pact", "SKU-TEST-901"
);

if (affected != 1) {
    throw new IllegalStateException(
        "Expected exactly one test inventory row");
}
```

Những trường hợp cần fail rõ:

- State name không tồn tại.
- Params sai schema hoặc vượt phạm vi.
- Không kết nối được database test.
- Cập nhật 0 hoặc nhiều hơn 1 record ngoài dự kiến.
- Fixture không visible trong transaction request.
- Remote state endpoint bị từ chối vì thiếu quyền.
- Không thể xóa hoặc cô lập dữ liệu sau test theo chính sách.

Không trả thành công giả rồi để provider response thành `404/409` và bắt developer debug nhầm thành lỗi API. Phân biệt hai nhóm report:

| Loại failure | Bằng chứng nên có | Cách xử lý |
|---|---|---|
| **Provider state setup failed** | State name, run ID, lý do validation/quyền/fixture | Sửa quyền, params, môi trường hoặc fixture |
| **Provider response mismatch** | Interaction, expected/actual status/header/body | Điều tra implementation hay contract |
| **Provider verification not executed** | 0 interactions, không tải được Pact/test skipped | Sửa CI/JUnit/Broker selectors |
| **Provider integration invariant failed** | Kết quả stateful test nhiều bước | Điều tra nghiệp vụ/transaction |

Đừng tự động “retry setup vô hạn” khi nhận `403` hoặc validation error; đó thường là lỗi quyền/cấu hình không tự biến mất. Retry có giới hạn chỉ phù hợp cho lỗi hạ tầng tạm thời và thao tác idempotent.

## 21. Những đánh đổi khi giảm quyền

Ít quyền hơn đôi khi làm setup phức tạp hơn, nhưng đó là tín hiệu thiết kế hữu ích.

**Vấn đề:** handler không đủ quyền tạo một role admin để test `403`.

**Cách tiếp cận:** seed sẵn các test users/roles trong image dữ liệu hoặc test identity provider, rồi handler chỉ chọn user fixture đã có. Khi cần tạo account mới, cấp quyền qua API test chuyên biệt với role allowlist.

**Vấn đề:** fixture cần reset toàn bộ database để test ổn định.

**Cách tiếp cận:** dựng database/container per test job, hoặc nhóm fixture theo namespace/run ID. Không cấp quyền `DROP DATABASE` cho mọi Pact state handler.

**Vấn đề:** verifier ở ngoài mạng của provider.

**Cách tiếp cận:** đưa verifier vào cùng private network/cluster test hoặc dùng tunnel/identity ngắn hạn có kiểm soát. Không mở public ingress cho state setup chỉ để đơn giản hóa CI.

**Vấn đề:** endpoint test cần cùng codebase với ứng dụng.

**Cách tiếp cận:** ưu tiên module/build test riêng; nếu không thể, dùng deployment policy, profile, network controls, authentication và DB account test độc lập. Không coi annotation `@Profile` đơn độc là hàng rào an ninh.

**Vấn đề:** một consumer muốn thêm state mới.

**Cách tiếp cận:** consumer đề xuất một tiền điều kiện nghiệp vụ; provider review và tạo handler với phạm vi cụ thể. Contract review là hoạt động phối hợp, không cấp quyền ghi dữ liệu theo ý tác giả Pact.

## 22. Đưa chính sách quyền vào CI/CD

Một pipeline kiểm thử hợp đồng an toàn có thể chia thành các cổng:

```mermaid
flowchart TD
    A[Consumer CI sinh và publish Pact] --> B[Provider CI chọn Pact phù hợp]
    B --> C[Provision môi trường test cô lập]
    C --> D[Cấp credentials quyền tối thiểu]
    D --> E[Kiểm tra state name và params]
    E -->|Hợp lệ| F[Setup fixture trong test namespace]
    E -->|Từ chối| X[Fail verification]
    F --> G[Provider verification trên ứng dụng thật]
    G --> H[Stateful/security tests bổ sung]
    H --> I[Dọn môi trường và thu hồi secrets]
    I --> J[Publish kết quả theo provider version]
    J --> K[can-i-deploy đánh giá tương thích]
```

Các kiểm soát ở mỗi điểm:

1. **Trước khi provision:** chỉ dùng runner có quyền cần thiết, kiểm tra nguồn Pact/branch/version theo chính sách.
2. **Provision:** test DB/broker/identity độc lập, không có route và secrets production.
3. **Cấp quyền:** credentials theo job, không dùng tài khoản DBA hoặc token Broker admin.
4. **Setup:** allowlist state và params, audit và từ chối mọi mutation vượt phạm vi.
5. **Verification:** gửi request tới implementation provider thật; giữ behavior security được cam kết.
6. **Hậu kiểm:** provider integration tests xác minh idempotency, tenant isolation, concurrency và TTL nếu thuộc phạm vi.
7. **Cleanup:** chỉ xóa tài nguyên test của run, hủy container/namespace khi có thể, revoke credential.
8. **Publish:** gắn Pact content và verification result với đúng consumer/provider versions.
9. **Deploy:** `can-i-deploy` chỉ sử dụng bằng chứng tương thích đã ghi nhận; nó không tự kiểm tra an toàn của quyền fixture.

Không nên publish một verification result “PASS” nếu state setup thất bại hoặc không có interaction nào thực sự được xác minh. Pipeline phải phân biệt `setup error`, `contract mismatch` và `no tests executed`.

## 23. Vận hành, audit và phản ứng khi bị lộ quyền

Ngay cả trong môi trường test, cần đủ thông tin để phát hiện setup bất thường.

Một audit record hợp lý có thể chứa:

```json
{
  "runId": "ci-verify-901",
  "provider": "InventoryService",
  "state": "SKU-TEST-901 has no available stock",
  "environment": "pact-test",
  "resourceScope": "tenant-pact",
  "outcome": "SUCCESS",
  "timestamp": "2026-12-12T10:30:00Z"
}
```

Không cần log raw DB credential, bearer token hoặc body chứa thông tin người dùng. Nếu state endpoint bị gọi ngoài CI window, từ một identity không quen thuộc hoặc với state không được phép, hệ thống nên ghi nhận và cảnh báo phù hợp.

Nếu phát hiện credential setup bị lộ:

- Thu hồi/rotate credential và tokens tương ứng.
- Kiểm tra audit về các mutation trong test namespace.
- Xác nhận endpoint chưa từng được expose tới production.
- Hủy môi trường test bị ảnh hưởng và tạo lại dữ liệu tổng hợp.
- Rà soát artifact/log để xác định nơi rò rỉ.
- Sửa scope/network/policy trước khi bật lại verification.

Không nên chỉ thay password mà giữ nguyên một endpoint setup công khai; phải khắc phục cả nguyên nhân khiến quyền bị sử dụng ngoài phạm vi.

## 24. Checklist thiết kế cơ chế provider-state an toàn

- [ ] Mỗi state có mục đích nghiệp vụ rõ ràng, tên được provider chấp thuận.
- [ ] Unknown state làm verification fail, không có dispatcher chạy lệnh tùy ý.
- [ ] Tham số state có schema, giới hạn kiểu, range và allowlist tài nguyên.
- [ ] Tenant, SKU, reservation và test run ID được giới hạn trong namespace kiểm thử.
- [ ] Không nhận raw SQL, shell command, file path hoặc URL tùy ý từ Pact params.
- [ ] Ưu tiên `@State` local trong JVM khi không cần state endpoint từ xa.
- [ ] Nếu có remote endpoint, nó không public và được bảo vệ bằng network isolation cùng authentication/authorization.
- [ ] Test setup không thể bị bật chỉ bằng header do bất kỳ HTTP client nào gửi.
- [ ] Production artifact/deployment không chứa hoặc không thể kích hoạt đường setup theo thiết kế.
- [ ] Fixture dùng credential database/broker quyền tối thiểu, không có production secrets.
- [ ] Quyền được giới hạn ở bảng, hàng, topic, bucket và tenant thật sự cần.
- [ ] Không dùng thao tác cleanup toàn cục trên môi trường dùng chung.
- [ ] State setup idempotent, độc lập thứ tự và không tranh chấp với job chạy song song.
- [ ] State fixture visible với request HTTP thực của provider verifier.
- [ ] Provider request identity tách biệt khỏi state-setup identity.
- [ ] Các interaction `401`/`403` vẫn đi qua security behavior thật cần kiểm chứng.
- [ ] Có test âm cho state không được phép, params sai, tenant ngoài phạm vi và endpoint không xác thực.
- [ ] Pact/CI logs và artifact không chứa token, PII, mật khẩu hoặc secret production.
- [ ] Broker/CI/fixture dùng các danh tính và scopes tách biệt.
- [ ] Setup failures không bị nuốt hoặc gắn nhãn nhầm thành provider response mismatch.
- [ ] Có cleanup và credential revocation kể cả khi CI job thất bại.
- [ ] Verification result được gắn với đúng Pact và phiên bản provider.
- [ ] CI/CD có cổng bảo đảm không deploy state endpoint vào môi trường ngoài phạm vi.

**Kết luận:** cơ chế chuẩn bị provider state là một phần thiết yếu của Pact provider verification nhưng cũng là một chức năng có quyền **thay đổi dữ liệu hệ thống**. Giải pháp không phải tắt hẳn state setup hoặc cho verifier quyền quản trị để tiện chạy test; giải pháp là **giới hạn danh sách state, kiểm tra parameters, cô lập môi trường, dùng credential tối thiểu và tách quyền setup khỏi quyền gọi API**. Khi các giới hạn này được kiểm tra bằng test âm, audit và policy CI/CD, Pact verification vẫn xác minh được hành vi provider thật mà không biến công cụ kiểm thử hợp đồng thành một đường quản trị vượt quyền.
