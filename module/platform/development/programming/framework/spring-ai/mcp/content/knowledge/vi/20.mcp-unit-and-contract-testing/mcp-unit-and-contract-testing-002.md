# Kiểm thử lớp nghiệp vụ độc lập với giao thức và mô hình AI

Trong **SPRING_AI_MCP** (Spring AI tích hợp **Model Context Protocol**), một người dùng có thể hỏi **ChatClient** về hàng tồn kho, mô hình chọn một MCP tool, MCP Client gửi **tools/call**, MCP Server nhận arguments rồi chuyển đến lớp nghiệp vụ. Nếu mọi quy tắc được viết trực tiếp trong MCP handler, đội phát triển sẽ khó kiểm tra chính xác rằng tồn kho được tính đúng, quyền kho được áp dụng, đơn đặt trước không bị ghi trùng và lỗi được trả về nhất quán. Kiểm thử lúc ấy phụ thuộc cả mô hình AI, kết nối mạng, transport, JSON-RPC và dữ liệu backend, khiến một lỗi nhỏ rất khó chẩn đoán.

Bài học **“Kiểm thử lớp nghiệp vụ độc lập với giao thức và mô hình AI”** thuộc chương **Kiểm thử đơn vị và hợp đồng MCP**. Chúng ta sẽ tách **quy tắc nghiệp vụ** ra khỏi Spring AI ChatClient, MCP Client/Server, **STDIO**, **Streamable HTTP** và JSON Schema ở ranh giới giao thức. Sau đó kiểm thử nhanh, xác định được kết quả bằng **JUnit 5**, các **fake/stub/mock** phù hợp, dữ liệu có kiểm soát và những bất biến nghiệp vụ. Cuối bài, ta đặt các kiểm thử này vào bức tranh rộng hơn: contract tests bảo vệ MCP adapters và integration tests bảo vệ kết nối thật, nhưng không bắt chúng gánh nhiệm vụ thay cho unit tests.

Phạm vi nghiệp vụ mẫu là trợ lý kho có các chức năng **get_stock** và **reserve_stock**, cùng quyền theo tenant/kho. Các ví dụ Java mang tính hướng dẫn áp dụng kiến trúc; nơi nào dùng interface/DTO do ứng dụng tự định nghĩa sẽ được nói rõ, không giả định đó là API sẵn có của MCP Java SDK hay Spring AI ở mọi phiên bản.

**Nguyên tắc cốt lõi:** **kiểm thử quy tắc kinh doanh ở nơi không cần chạy LLM và không cần MCP transport**. Mô hình có thể đề xuất lời gọi, còn **dịch vụ nghiệp vụ chịu trách nhiệm quyết định kết quả hợp lệ, kiểm tra quyền và thực hiện thao tác**. Cả hai trách nhiệm cần bộ kiểm thử riêng.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt **unit test nghiệp vụ** với **MCP contract test**, **integration test** và **ChatClient evaluation**.
2. Vẽ ranh giới giữa **model/tool selection**, **MCP adapter**, **application service**, **domain rules** và **infrastructure**.
3. Viết **ports-and-adapters/hexagonal architecture** để lớp nghiệp vụ không import thư viện MCP hoặc LLM.
4. Xây các **đối tượng bất biến** và **giá trị nghiệp vụ** có đầu vào/đầu ra rõ ràng.
5. Test tính toán, giới hạn số lượng, kiểm tra tenant/kho, quyền và điều kiện từ chối bằng JUnit 5.
6. Dùng **fake repository**, **stub clock** và **mock** đúng mục đích, tránh lệ thuộc vào chi tiết implementation.
7. Kiểm thử idempotency và những trường hợp thiếu hàng, giao dịch chưa xác định, input sai.
8. Phân biệt những bảo đảm có thể chứng minh bằng unit test và những bảo đảm phải kiểm tra bằng database/transport thật.
9. Kiểm thử mapping giữa MCP arguments/result và application DTO mà không gọi model.
10. Thiết kế bộ test có thể chạy trong CI nhanh, ổn định và giúp chẩn đoán khi MCP schema thay đổi.

## 2. Tình huống: một MCP tool, nhiều quy tắc nghiệp vụ

Hệ thống **warehouse-assistant** có ba nhóm thành phần:

| Thành phần | Ví dụ | Nhiệm vụ |
|---|---|---|
| **AI/UI orchestration** | Spring AI ChatClient. | Diễn giải câu hỏi, đề xuất tool và trình bày câu trả lời. |
| **MCP transport/adapter** | MCP Server qua STDIO hoặc Streamable HTTP. | Công bố tools, đọc arguments, ánh xạ result/error theo MCP. |
| **Business core** | StockService, ReservationService. | Tính tồn kho, kiểm tra chính sách, thực hiện đặt trước theo bất biến nghiệp vụ. |

Một nhân viên hỏi:

> Kho HCM còn bao nhiêu SKU-18? Hãy giữ lại năm đơn vị cho đơn yêu cầu R-105.

Model có thể chọn tool **get_stock** rồi **reserve_stock**. Tuy nhiên, điều kiện đặt trước **không** được quyết định dựa trên việc model “nghe có vẻ hợp lý”. Lớp nghiệp vụ phải tự kiểm tra:

- Người gọi đã được xác thực và có quyền **stock:reserve**.
- Người gọi được thao tác trên **đúng tenant và warehouseCode**.
- SKU tồn tại; lượng đặt trước dương và trong giới hạn.
- **available = onHand − reserved** không bị âm.
- **requestId/idempotency key** không tạo một giao dịch lặp.
- Một requestId cũ với payload khác phải bị từ chối.
- Dữ liệu được lưu nguyên tử và không mất cập nhật khi có nhiều request đồng thời.
- Khi thiếu hàng, không ghi thay đổi và trả lỗi nghiệp vụ có phân loại.

### 2.1. Vì sao không kiểm thử tất cả qua ChatClient?

Nếu một bài test gửi prompt tiếng Việt cho model và mong model gọi đúng **reserve_stock**, một test FAIL có thể đến từ:

1. Mô hình chọn tool sai.
2. ToolCallbackProvider đưa ra inputSchema cũ.
3. MCP Client gửi request sai.
4. HTTP/STDIO bị ngắt.
5. MCP Server deserialize sai.
6. StockService tính sai.
7. Database ghi lỗi.
8. Model trình bày kết quả không đúng.

Một bài kiểm thử như vậy có giá trị ở cấp end-to-end, **nhưng không đủ khả năng cô lập một quy tắc nghiệp vụ**. Unit test nên gọi trực tiếp StockService/ReservationService và kiểm tra trạng thái/reason chính xác mà không qua tám lớp trung gian.

## 3. “Độc lập với giao thức và mô hình” nghĩa là gì?

Lớp nghiệp vụ **không cần biết** câu lệnh ban đầu đến từ ChatClient, REST controller, batch job, CLI hay MCP Server. Nó nhận các **đối tượng nghiệp vụ đã được chuẩn hóa** và một **caller context đáng tin**, rồi trả kết quả hoặc lỗi theo hợp đồng ứng dụng.

~~~mermaid
flowchart TD
    U["Người dùng"] --> CHAT["Spring AI ChatClient"]
    CHAT --> MCPCLIENT["MCP Client"]
    MCPCLIENT --> TRANSPORT["STDIO / Streamable HTTP"]
    TRANSPORT --> SERVER["MCP Server adapter"]
    SERVER --> APP["ReservationService"]
    APP --> DOMAIN["Domain rules + value objects"]
    APP --> PORT["Repository / clock / policy ports"]
    PORT --> INFRA["Database / external system"]
    TEST["JUnit 5 unit tests"] --> APP
    TEST --> FAKE["Fake repositories / fixed clock"]
    FAKE --> PORT
~~~

**Điều kiện đạt kiến trúc:**

- **Domain/service** không import **ChatClient**, **McpSyncClient**, **McpAsyncClient**, JSON-RPC request hay transport types.
- Những dữ liệu như **ToolCallResult** không đi sâu vào business core; adapter chuyển chúng sang DTO/domain object.
- Business error không bắt buộc biểu diễn thành **isError: true**; adapter sẽ làm phần mapping đó.
- Unit test có thể gọi service bằng **new**, không cần **@SpringBootTest** hoặc một mô hình có API key.
- Repository, clock, transaction boundary và external dependencies đi qua **ports**, cho phép thay bằng test doubles.
- Kiểm tra quyền thực chất vẫn được đặt tại domain/application service hoặc policy tin cậy, không chỉ ở prompt.

### 3.1. “Độc lập” không có nghĩa bỏ kiểm thử MCP

Unit test có thể chứng minh **số lượng không âm**, nhưng không chứng minh **tools/call** thật đã deserialize đúng số lượng. Để bảo vệ toàn hệ thống, ta vẫn cần:

- **Adapter/component tests**: mapping argument, validation và error mapping.
- **MCP contract tests**: tools/list, inputSchema, tools/call, outputSchema và protocol errors.
- **Transport integration tests**: STDIO child process, Streamable HTTP, timeout/authentication.
- **AI behavior evaluations**: model chọn tool và tổng hợp kết quả có căn cứ.

Các bài test này **bổ sung** cho unit tests, không thay thế chúng.

## 4. Ranh giới theo Ports & Adapters

Một mẫu tổ chức phổ biến:

~~~text
warehouse-assistant/
  domain/
    Stock.java
    StockKey.java
    Reservation.java
    DomainError.java
  application/
    ReservationService.java
    CallerContext.java
    ReserveCommand.java
    StockRepository.java
    ReservationRepository.java
  adapters/
    mcp/
      InventoryToolAdapter.java
      ToolResultMapper.java
    persistence/
      JdbcStockRepository.java
      JdbcReservationRepository.java
    http/
      StockRestController.java
  tests/
    ReservationServiceTest.java
    InventoryToolAdapterTest.java
    MpcServerContractTest.java
~~~

Đây là **cấu trúc gợi ý**, không phải bộ tệp bắt buộc hoặc bằng chứng đã tạo những file này. Một source layout thật có thể dùng packages khác nhưng phải giữ chiều phụ thuộc:

~~~text
MCP/REST adapter  ---> application service ---> domain
                         |
                         v
                 repository/policy ports
                         ^
                         |
              database/service adapters
~~~

**Business core không phụ thuộc ngược vào MCP adapter.** Nếu thay REST bằng STDIO hoặc nâng Spring AI, các unit tests nghiệp vụ vẫn nên chạy nguyên vẹn.

### 4.1. Những việc nên nằm ở adapter

- Giải mã **tools/call.arguments** và kiểm tra JSON shape.
- Chuyển string/number vào DTO đúng kiểu.
- Lấy principal đã được xác thực từ security context đáng tin.
- Gọi application service.
- Ánh xạ lỗi domain sang **CallToolResult**, structuredContent hoặc JSON-RPC errors phù hợp SDK/revision.
- Serialize outputSchema và tránh lộ chi tiết nội bộ.
- Giới hạn payload và xử lý timeout của transport.

### 4.2. Những việc nên nằm trong business core

- Kiểm tra quyền trên đúng tenant/kho.
- Giới hạn lượng hàng được đặt trước.
- Tính số lượng tồn và bất biến không âm.
- Phát hiện requestId đã dùng và payload conflict.
- Áp quy tắc đối chiếu số lượng và trạng thái đơn.
- Xác định kết quả nghiệp vụ **thành công, thiếu hàng, không có quyền, không tồn tại, xung đột**.
- Điều phối repository dưới transaction boundary được thiết kế rõ.

Không giao trách nhiệm nào trong danh sách này cho **system prompt** của ChatClient.

## 5. Bắt đầu bằng đặc tả nghiệp vụ, chưa viết test ngay

Trước khi dùng JUnit, hãy mô tả những điều **bất biến** và **hậu điều kiện** của thao tác đặt trước.

| Quy tắc | Input/tiền điều kiện | Kết quả/hậu điều kiện |
|---|---|---|
| **R1 — Đúng quyền** | Caller có stock:reserve và kho được cấp. | Mới được phép thực hiện đặt trước. |
| **R2 — Đúng tenant** | StockKey mang tenant của caller đáng tin. | Không lấy dữ liệu tenant khác. |
| **R3 — Quantity hợp lệ** | 1 ≤ quantity ≤ giới hạn nghiệp vụ. | Invalid quantity không làm thay đổi store. |
| **R4 — SKU tồn tại** | StockKey tìm thấy bản ghi. | Nếu không, NOT_FOUND, không ghi. |
| **R5 — Đủ hàng** | available ≥ quantity. | Reserved tăng quantity, available giảm quantity. |
| **R6 — Không âm** | onHand ≥ reserved ≥ 0. | Bất biến tiếp tục giữ sau thao tác. |
| **R7 — Idempotent replay** | Cùng tenant + requestId + payload. | Trả cùng operation; không ghi thêm tồn kho. |
| **R8 — RequestId conflict** | requestId cũ nhưng payload khác. | CONFLICT, không ghi. |
| **R9 — Atomicity** | Hai thay đổi: tồn kho + reservation. | Cùng commit hoặc rollback; test ở DB thật. |
| **R10 — Concurrency** | Nhiều requests đồng thời. | Không over-reserve hoặc lost update; test transactional. |

Một unit test với fake store có thể xác nhận các quy tắc **R1–R8** trong một luồng xác định. **R9–R10 yêu cầu thêm kiểm thử trên transaction/database thật**; fake in-memory không tự chứng minh isolation hoặc unique index ở production.

### 5.1. Đặc tả giá trị số

Ví dụ:

~~~text
onHand=70
reserved=28
available=70-28=42
request quantity=5

Sau khi đặt:
  onHand=70
  reserved=33
  available=37
~~~

Nếu yêu cầu **quantity=43**, service phải trả lỗi **INSUFFICIENT_STOCK**, không sửa reserved. Nếu quantity bằng 0/âm hoặc vượt giới hạn, service trả **INVALID_ARGUMENT**. Nếu caller chỉ có quyền **stock:read**, thao tác phải bị chặn dù model đề nghị.

### 5.2. Điều gì là hợp đồng khi tool được gọi từ LLM?

Model có thể sinh:

~~~json
{
  "sku": "SKU-18",
  "warehouseCode": "HCM",
  "quantity": 5,
  "role": "ADMIN",
  "tenantId": "tenant-other"
}
~~~

**role** và **tenantId** do model đưa vào **không phải danh tính đáng tin**. Adapter lấy caller context từ hệ thống xác thực, chỉ chuyển những tham số nghiệp vụ hợp lệ vào service. Bản thân service vẫn phải kiểm tra quyền và scope.

## 6. Xây domain types thuần Java

Các kiểu sau minh họa một business core độc lập với MCP:

~~~java
import java.util.Objects;
import java.util.Set;

public record StockKey(
    String tenantId,
    String warehouseCode,
    String sku
) {}

public record Stock(
    StockKey key,
    long onHand,
    long reserved
) {
    public long available() {
        return Math.subtractExact(onHand, reserved);
    }

    public Stock reserve(long quantity) {
        return new Stock(
            key,
            onHand,
            Math.addExact(reserved, quantity)
        );
    }
}

public record CallerContext(
    String subject,
    String tenantId,
    Set<String> warehouseCodes,
    Set<String> permissions
) {}

public record ReserveCommand(
    String sku,
    String warehouseCode,
    int quantity,
    String requestId
) {}

public record Reservation(
    String requestId,
    StockKey stockKey,
    int quantity
) {}
~~~

Các record trên là **kiểu ứng dụng**, không phải class MCP SDK. Trong production nên thêm constructor/validation cho những invariant bất biến ngay khi tạo Stock/CallerContext (ví dụ không nhận null, số âm, permission set có thể bị sửa). Ở ví dụ dưới, service thực hiện phần validation cần cho luồng đặt trước.

### 6.1. Lỗi domain có phân loại

~~~java
public enum DomainErrorCode {
    INVALID_ARGUMENT,
    FORBIDDEN,
    STOCK_NOT_FOUND,
    INSUFFICIENT_STOCK,
    IDEMPOTENCY_CONFLICT
}

public final class DomainException extends RuntimeException {
    private final DomainErrorCode code;

    public DomainException(DomainErrorCode code) {
        super(code.name());
        this.code = code;
    }

    public DomainErrorCode code() {
        return code;
    }
}
~~~

Không dùng exception message làm căn cứ chính để test logic. **Error code** là hợp đồng có thể kiểm tra rõ, trong khi message tiếng Việt/tiếng Anh có thể đổi mà semantics vẫn đúng.

### 6.2. Port của tầng lưu trữ

~~~java
import java.util.Optional;

public interface StockRepository {
    Optional<Stock> find(StockKey key);
    void save(Stock stock);
}

public interface ReservationRepository {
    Optional<Reservation> find(
        String tenantId, String requestId
    );
    void save(String tenantId, Reservation reservation);
}
~~~

Service chỉ biết **interface**, không biết SQL, JPA, Redis, HTTP hay MongoDB. **Port** này giúp unit test dùng fake store; infrastructure adapter chịu trách nhiệm map dữ liệu thực.

## 7. Một ReservationService có thể test trực tiếp

Mã sau giữ logic nghiệp vụ tách khỏi MCP:

~~~java
import java.util.Objects;

public final class ReservationService {

    private final StockRepository stocks;
    private final ReservationRepository reservations;

    public ReservationService(
        StockRepository stocks,
        ReservationRepository reservations
    ) {
        this.stocks = Objects.requireNonNull(stocks);
        this.reservations = Objects.requireNonNull(reservations);
    }

    public Reservation reserve(
        CallerContext caller,
        ReserveCommand command
    ) {
        if (caller == null || command == null) {
            throw new DomainException(
                DomainErrorCode.INVALID_ARGUMENT
            );
        }

        if (!caller.permissions().contains("stock:reserve")
                || !caller.warehouseCodes()
                    .contains(command.warehouseCode())) {
            throw new DomainException(DomainErrorCode.FORBIDDEN);
        }

        if (command.quantity() < 1
                || command.quantity() > 100
                || command.sku() == null
                || command.sku().isBlank()
                || command.warehouseCode() == null
                || command.requestId() == null
                || command.requestId().isBlank()
                || caller.tenantId() == null) {
            throw new DomainException(
                DomainErrorCode.INVALID_ARGUMENT
            );
        }

        StockKey key = new StockKey(
            caller.tenantId(),
            command.warehouseCode(),
            command.sku()
        );

        var existing = reservations.find(
            caller.tenantId(), command.requestId()
        );

        if (existing.isPresent()) {
            Reservation prior = existing.get();
            if (!prior.stockKey().equals(key)
                    || prior.quantity() != command.quantity()) {
                throw new DomainException(
                    DomainErrorCode.IDEMPOTENCY_CONFLICT
                );
            }
            return prior;
        }

        Stock stock = stocks.find(key).orElseThrow(
            () -> new DomainException(
                DomainErrorCode.STOCK_NOT_FOUND
            )
        );

        if (stock.available() < command.quantity()) {
            throw new DomainException(
                DomainErrorCode.INSUFFICIENT_STOCK
            );
        }

        Stock updated = stock.reserve(command.quantity());
        Reservation created = new Reservation(
            command.requestId(), key, command.quantity()
        );

        // Hai thao tác này CẦN cùng transaction ở production.
        stocks.save(updated);
        reservations.save(caller.tenantId(), created);
        return created;
    }
}
~~~

Đoạn này minh họa **domain logic cho một luồng gọi tuần tự**. Nó **chưa phải implementation chống race/rollback đầy đủ**: nếu cùng lúc hai request đều kiểm tra chưa tồn tại requestId hoặc stock.available trước khi ghi, cả hai có thể đặt vượt lượng hàng. Khi tích hợp database, cần **transaction boundary, unique constraint của (tenantId, requestId), locking/version checks hoặc atomic conditional updates**. Test unit với fake không chứng minh được những bảo đảm của storage thật.

### 7.1. Vì sao service không nhận McpCallToolRequest?

Nếu hàm reserve nhận thẳng một JSON-RPC request, business test sẽ phụ thuộc vào protocol body, transport client version và cấu trúc JSON. Cách trên chỉ nhận **ReserveCommand** và **CallerContext**, cho phép dùng cùng service ở REST, CLI, MCP hoặc workflow khác.

### 7.2. Thứ tự kiểm tra có ý nghĩa

Trong ví dụ, service kiểm tra quyền trước khi đọc stock. Điều này giúp giảm nguy cơ **người không có quyền dò được sự tồn tại của SKU/kho** qua thông báo lỗi. Vẫn cần xem xét policy với các trường hợp thông tin tồn tại là bí mật, thứ tự error mapping và timing side channel.

Không tin rằng chỉ vì JSON Schema đã chặn quantity âm thì business service được quyền bỏ validation: một client khác có thể gọi trực tiếp port hoặc adapter có bug.

## 8. Fake repository cho unit tests

Một **fake** có hành vi lưu trữ tối giản để test nghiệp vụ mà không cần kết nối database thật.

~~~java
import java.util.HashMap;
import java.util.Map;
import java.util.Optional;

final class FakeStockRepository implements StockRepository {
    final Map<StockKey, Stock> data = new HashMap<>();
    int saves;

    @Override
    public Optional<Stock> find(StockKey key) {
        return Optional.ofNullable(data.get(key));
    }

    @Override
    public void save(Stock stock) {
        saves++;
        data.put(stock.key(), stock);
    }
}

final class FakeReservationRepository
        implements ReservationRepository {

    final Map<String, Reservation> data = new HashMap<>();
    int saves;

    private String key(String tenantId, String requestId) {
        return tenantId + ":" + requestId;
    }

    @Override
    public Optional<Reservation> find(
        String tenantId, String requestId
    ) {
        return Optional.ofNullable(
            data.get(key(tenantId, requestId))
        );
    }

    @Override
    public void save(
        String tenantId, Reservation reservation
    ) {
        saves++;
        data.put(
            key(tenantId, reservation.requestId()),
            reservation
        );
    }
}
~~~

**Cảnh báo:** việc ghép tenantId + dấu hai chấm + requestId làm key ở fake chỉ để dễ đọc. Với dữ liệu thật, cần khóa hai thành phần rõ ràng hoặc unique constraint, tránh collision do delimiter. Fake ở trên cũng **không có transaction, isolation, lock hay durability**; chỉ dùng để kiểm tra **đầu vào–kết quả–trạng thái ở một luồng tuần tự**.

### 8.1. Vì sao fake phù hợp hơn mock trong một số bài?

Với thao tác đặt trước, điều quan trọng là **stock còn bao nhiêu sau call**, **reservation nào được lưu** và **gọi lại cùng requestId có giảm thêm hàng không**. Fake trả lời các câu hỏi bằng trạng thái rõ ràng. Mock repository có thể hữu ích để xác minh một **interaction bắt buộc**, nhưng test không nên gãy chỉ vì service đổi thứ tự gọi các method mà vẫn bảo toàn mọi invariant.

### 8.2. Một fixture test dễ đọc

~~~java
final class ReservationFixture {
    final FakeStockRepository stocks =
        new FakeStockRepository();

    final FakeReservationRepository reservations =
        new FakeReservationRepository();

    final ReservationService service =
        new ReservationService(stocks, reservations);

    final StockKey hcmSku18 =
        new StockKey("tenant-a", "HCM", "SKU-18");

    ReservationFixture() {
        stocks.data.put(
            hcmSku18,
            new Stock(hcmSku18, 70, 28)
        );
    }

    CallerContext managerHcm() {
        return new CallerContext(
            "manager-1", "tenant-a",
            Set.of("HCM"),
            Set.of("stock:read", "stock:reserve")
        );
    }

    CallerContext staffHcm() {
        return new CallerContext(
            "staff-1", "tenant-a",
            Set.of("HCM"),
            Set.of("stock:read")
        );
    }
}
~~~

Khi mỗi test tạo **ReservationFixture mới**, tests độc lập với nhau, không cần reset database hoặc dùng thứ tự chạy đặc biệt.

## 9. Unit tests JUnit 5 cho thành công và bất biến

Ví dụ sau dùng **JUnit Jupiter 5** và các record/service/fake đã định nghĩa. Các class có thể được đặt trong những tệp Java riêng; phần import được trình bày tối giản.

~~~java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class ReservationServiceTest {

    @Test
    void reserveReducesAvailableAndRecordsOperation() {
        ReservationFixture fixture = new ReservationFixture();

        Reservation result = fixture.service.reserve(
            fixture.managerHcm(),
            new ReserveCommand("SKU-18", "HCM", 5, "req-105")
        );

        assertEquals("req-105", result.requestId());
        assertEquals(5, result.quantity());

        Stock updated = fixture.stocks.data.get(
            fixture.hcmSku18
        );
        assertEquals(70, updated.onHand());
        assertEquals(33, updated.reserved());
        assertEquals(37, updated.available());

        assertEquals(1, fixture.stocks.saves);
        assertEquals(1, fixture.reservations.saves);
    }

    @Test
    void insufficientStockDoesNotMutateRepositories() {
        ReservationFixture fixture = new ReservationFixture();

        DomainException failure = assertThrows(
            DomainException.class,
            () -> fixture.service.reserve(
                fixture.managerHcm(),
                new ReserveCommand(
                    "SKU-18", "HCM", 43, "req-too-large"
                )
            )
        );

        assertEquals(
            DomainErrorCode.INSUFFICIENT_STOCK,
            failure.code()
        );
        assertEquals(0, fixture.stocks.saves);
        assertEquals(0, fixture.reservations.saves);
        assertEquals(
            42,
            fixture.stocks.data.get(
                fixture.hcmSku18
            ).available()
        );
    }
}
~~~

Điểm cần quan sát không chỉ là exception mà còn là **không có thay đổi trạng thái**. Một test chỉ kiểm tra message “không đủ hàng” có thể bỏ sót bug service đã trừ hàng trước khi ném lỗi.

### 9.1. Vì sao assert chính xác hơn model evaluation?

Một mô hình có thể trả “kho còn khoảng 37 đơn vị” và nghe hợp lý, nhưng không bảo đảm request được ghi đúng. Unit test xác minh **70 − 33 = 37**, bản ghi reservation và số lần save theo fixture, không cần đoán từ văn bản sinh tự nhiên.

### 9.2. Không overfit vào số lần gọi method

Trong ví dụ trên, số lần save giúp xác minh thao tác thành công chỉ ghi một lần. Nếu service dùng một API repository khác có transaction/conditional update nhưng kết quả vẫn đúng, test nên ưu tiên **observable state và domain outcomes**; chỉ assert interaction khi interaction là một phần yêu cầu kỹ thuật.

## 10. Kiểm thử quyền, tenant và từ chối trước khi đọc dữ liệu

Một MCP tool có thể được model chọn dù user không đủ quyền, hoặc một caller khác có thể gọi thẳng endpoint. Business service phải giữ policy độc lập với ChatClient.

### 10.1. Test thiếu quyền ghi

~~~java
@Test
void staffCannotReserveStock() {
    ReservationFixture fixture = new ReservationFixture();

    DomainException failure = assertThrows(
        DomainException.class,
        () -> fixture.service.reserve(
            fixture.staffHcm(),
            new ReserveCommand("SKU-18", "HCM", 5, "req-1")
        )
    );

    assertEquals(DomainErrorCode.FORBIDDEN, failure.code());
    assertEquals(0, fixture.stocks.saves);
    assertEquals(0, fixture.reservations.saves);
}
~~~

### 10.2. Test sai kho

~~~java
@Test
void managerWithOnlyHcmCannotReserveHan() {
    ReservationFixture fixture = new ReservationFixture();

    DomainException failure = assertThrows(
        DomainException.class,
        () -> fixture.service.reserve(
            fixture.managerHcm(),
            new ReserveCommand("SKU-18", "HAN", 5, "req-2")
        )
    );

    assertEquals(DomainErrorCode.FORBIDDEN, failure.code());
    assertEquals(0, fixture.stocks.saves);
    assertEquals(0, fixture.reservations.saves);
}
~~~

### 10.3. Test tenant isolation

Một bug nguy hiểm là tìm stock theo **sku + warehouseCode** mà bỏ **tenantId**. Khi hai tenant cùng có mã kho “HCM”, caller tenant A có thể đọc/đặt trước dữ liệu tenant B.

Test nên tạo hai StockKey:

~~~text
tenant-a / HCM / SKU-18 → onHand=70, reserved=28
tenant-b / HCM / SKU-18 → onHand=900, reserved=0
~~~

Sau khi caller tenant A reserve năm đơn vị, kiểm tra **chỉ bản ghi tenant-a thay đổi** và tenant-b còn nguyên. Test này buộc business logic giữ **tenantId đáng tin từ CallerContext**, không lấy tenantId từ arguments do LLM sinh.

**Cảnh báo:** nếu authentication context trong application có thể bị giả mạo, một unit test trên CallerContext không chứng minh được identity propagation thật. Cần thêm adapter/security integration test để xác nhận principal được lấy đúng từ Spring Security hoặc nguồn tin cậy.

## 11. Unit test idempotency: cùng yêu cầu không ghi hai lần

MCP tools có thể được gọi lại vì người dùng gửi trùng, mô hình tạo nhiều tool calls hoặc host retry sau lỗi transport. Với tool **reserve_stock** có tác dụng phụ, lớp nghiệp vụ phải bảo vệ chống ghi trùng theo **idempotency key**.

### 11.1. Gọi lại cùng requestId và cùng payload

~~~java
@Test
void sameRequestIdAndPayloadDoesNotReserveTwice() {
    ReservationFixture fixture = new ReservationFixture();

    ReserveCommand command = new ReserveCommand(
        "SKU-18", "HCM", 5, "req-105"
    );

    Reservation first = fixture.service.reserve(
        fixture.managerHcm(), command
    );

    Reservation second = fixture.service.reserve(
        fixture.managerHcm(), command
    );

    assertEquals(first, second);
    assertEquals(
        37,
        fixture.stocks.data.get(
            fixture.hcmSku18
        ).available()
    );
    assertEquals(1, fixture.stocks.saves);
    assertEquals(1, fixture.reservations.saves);
}
~~~

Điều quan trọng là **số lượng available chỉ giảm một lần**. Một test chỉ thấy hai kết quả cùng requestId có thể bỏ qua lỗi mỗi lần gọi lại đều giảm hàng thêm năm đơn vị.

### 11.2. Cùng requestId nhưng payload khác phải conflict

~~~java
@Test
void sameRequestIdDifferentQuantityIsConflict() {
    ReservationFixture fixture = new ReservationFixture();

    fixture.service.reserve(
        fixture.managerHcm(),
        new ReserveCommand("SKU-18", "HCM", 5, "req-105")
    );

    DomainException failure = assertThrows(
        DomainException.class,
        () -> fixture.service.reserve(
            fixture.managerHcm(),
            new ReserveCommand(
                "SKU-18", "HCM", 6, "req-105"
            )
        )
    );

    assertEquals(
        DomainErrorCode.IDEMPOTENCY_CONFLICT,
        failure.code()
    );
    assertEquals(37,
        fixture.stocks.data.get(
            fixture.hcmSku18
        ).available()
    );
    assertEquals(1, fixture.stocks.saves);
    assertEquals(1, fixture.reservations.saves);
}
~~~

### 11.3. Kiểm tra scope của idempotency key

Một requestId nên có namespace rõ, chẳng hạn **tenantId + operation type + requestId** nếu thiết kế yêu cầu. Với một hệ thống nhiều tenant, hai khách hàng dùng cùng chuỗi **req-105** không được vô tình nhận reservation của nhau.

Unit test tối thiểu phải phủ:

- Cùng tenant, cùng requestId, cùng payload → replay thành công, không ghi thêm.
- Cùng tenant, cùng requestId, khác SKU/kho/quantity → conflict.
- Khác tenant, cùng requestId → hai operation độc lập theo namespace đã quy định.
- Caller mất quyền sau lần đầu → không tự trả dữ liệu nhạy cảm nếu chính sách yêu cầu reauthorization.
- RequestId rỗng hoặc sai định dạng → invalid input, không ghi.
- Retention idempotency key hết hạn → có quy tắc rõ; không tự coi request cũ là mới nếu việc tạo trùng gây rủi ro.

**Giới hạn của unit test:** fake repository tuần tự không thể chứng minh hai request đồng thời không cùng vượt qua kiểm tra **find() is empty**. Ràng buộc độc nhất và transaction ở database là lớp bảo vệ bắt buộc khi dữ liệu thực cần chống ghi trùng.

## 12. Kiểm thử ranh giới dữ liệu và bất biến bằng parameterized tests

Thay vì chỉ dùng một quantity tốt và một quantity xấu, nên kiểm tra **biên** của miền dữ liệu.

### 12.1. Parameterized test cho quantity không hợp lệ

~~~java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

import static org.junit.jupiter.api.Assertions.*;

@ParameterizedTest
@ValueSource(ints = {-100, -1, 0, 101, 1000})
void rejectsInvalidQuantityWithoutWriting(int quantity) {
    ReservationFixture fixture = new ReservationFixture();

    DomainException failure = assertThrows(
        DomainException.class,
        () -> fixture.service.reserve(
            fixture.managerHcm(),
            new ReserveCommand(
                "SKU-18", "HCM", quantity, "req-invalid"
            )
        )
    );

    assertEquals(
        DomainErrorCode.INVALID_ARGUMENT,
        failure.code()
    );
    assertEquals(0, fixture.stocks.saves);
    assertEquals(0, fixture.reservations.saves);
}
~~~

Các biên hợp lệ cũng quan trọng: quantity **1** và **100** có thể hợp lệ theo chính sách, nhưng nếu stock chỉ còn **42**, request **100** phải trả **INSUFFICIENT_STOCK**, không phải **INVALID_ARGUMENT**. Test phải phân biệt **constraint dữ liệu đầu vào** và **điều kiện nghiệp vụ phụ thuộc trạng thái**.

### 12.2. Matrix nên bao gồm dữ liệu sau

| Nhóm | Input ví dụ | Kỳ vọng |
|---|---|---|
| Quantity nhỏ nhất hợp lệ | 1 | Chỉ thành công nếu còn hàng. |
| Quantity lớn nhất hợp lệ | 100 | Validation PASS, inventory có thể thiếu. |
| Quantity 0/âm | 0, -1 | INVALID_ARGUMENT. |
| Quantity vượt giới hạn | 101 | INVALID_ARGUMENT. |
| SKU null/rỗng | null, chuỗi trắng | INVALID_ARGUMENT. |
| SKU không tồn tại | SKU-UNKNOWN | STOCK_NOT_FOUND nếu caller có quyền. |
| Kho khác quyền | HAN đối với caller chỉ HCM | FORBIDDEN trước khi đọc dữ liệu. |
| Tenant khác | tenant-b records | Không đọc/ghi records khác tenant. |
| available bằng quantity | 42 và 42 | Thành công, available = 0. |
| available nhỏ hơn quantity | 42 và 43 | INSUFFICIENT_STOCK, không ghi. |
| reserved lớn hơn onHand (trạng thái lỗi) | onHand=5, reserved=8 | Phát hiện dữ liệu không hợp lệ, không trả available âm như bình thường. |
| Tràn số/ép kiểu | Giá trị vượt kiểu hệ thống | Reject/kiểm soát overflow, không wrap số. |

Nếu kiểm tra **Stock.available()** có thể trả giá trị âm khi dữ liệu khởi tạo đã lỗi, hãy bổ sung invariant ở constructor/domain factory hoặc khi load từ repository; ví dụ record ban đầu cố tình đơn giản để làm rõ lỗ hổng cần kiểm thử.

### 12.3. Property-based tests

Với mô hình tồn kho:

~~~text
0 <= reserved <= onHand
available = onHand - reserved

Nếu 1 <= quantity <= available:
  reserve(quantity) phải đảm bảo:
    new.onHand = old.onHand
    new.reserved = old.reserved + quantity
    new.available = old.available - quantity
~~~

Một thư viện property-based testing như **jqwik** có thể tạo nhiều bộ dữ liệu thỏa tiền điều kiện. Nhưng đừng dùng random không có seed/log để tạo test flaky. Khi tìm thấy phản ví dụ, lưu **seed và dữ liệu tối giản** thành regression fixture.

**Property-based test vẫn không thay transaction integration test.** Nó chứng minh công thức hoặc state machine thuần trong phạm vi input, không chứng minh database có isolation dưới tải.

### 12.4. Kiểm thử mutation có ích khi nào?

Một công cụ mutation testing như **PIT** có thể cố thay **available < quantity** thành **available <= quantity** hoặc xóa điều kiện quyền. Nếu test không phát hiện thay đổi, bộ test thiếu ca biên hoặc assertion.

Tuy nhiên, mutation score chỉ là chỉ số bổ trợ. Không cần chạy mutation testing trên mọi build nếu chi phí lớn; ưu tiên những quy tắc rủi ro như tiền, tồn kho, phân quyền và idempotency.

## 13. Đồng hồ, thời gian và phụ thuộc ngoài phải được kiểm soát

Một service có thể xử lý đặt trước đến hạn, ngày giao, thời gian làm việc hoặc thời hạn requestId. Nếu code gọi trực tiếp **Instant.now()** hoặc **Thread.sleep()**, unit test có thể phụ thuộc vào giờ hệ thống và chạy không ổn định.

### 13.1. Inject Clock thay vì lấy thời gian toàn cục

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;

public final class ReservationExpiryPolicy {
    private final Clock clock;
    private final Duration validity;

    public ReservationExpiryPolicy(
        Clock clock,
        Duration validity
    ) {
        this.clock = clock;
        this.validity = validity;
    }

    public Instant expiresAt() {
        return Instant.now(clock).plus(validity);
    }

    public boolean isExpired(Instant expiration) {
        return !Instant.now(clock).isBefore(expiration);
    }
}
~~~

Unit test dùng đồng hồ cố định:

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

@Test
void reservationExpiresAtBoundary() {
    Instant now = Instant.parse("2026-11-28T08:00:00Z");
    Clock fixed = Clock.fixed(now, ZoneOffset.UTC);

    ReservationExpiryPolicy policy =
        new ReservationExpiryPolicy(
            fixed, Duration.ofMinutes(15)
        );

    Instant expiration = policy.expiresAt();

    assertEquals(
        Instant.parse("2026-11-28T08:15:00Z"),
        expiration
    );
    assertFalse(policy.isExpired(
        Instant.parse("2026-11-28T08:15:01Z")
    ));
    assertTrue(policy.isExpired(expiration));
}
~~~

Không phải mọi nghiệp vụ dùng ranh giới **now >= expiration**; hãy ghi rõ quy tắc theo hợp đồng. Thời điểm **UTC** và timezone của kho là hai vấn đề khác nhau: nếu chính sách nói “hết ca lúc 17:00 giờ HCM”, unit tests cần kiểm tra chuyển đổi **ZoneId** thay vì dùng timezone mặc định của máy chạy CI.

### 13.2. Không mock mọi thứ

**Clock** có implementation fixed có sẵn nên không cần Mockito. **Pure function** tính available hoặc đánh giá quyền có thể test bằng giá trị trực tiếp. Những dependency phải được fake/mock thường là:

- Database/repository.
- External inventory API hoặc payment/shipping service.
- Event publisher.
- File storage.
- Time provider, random/ID generator khi kết quả phụ thuộc chúng.

Mục tiêu không phải tạo nhiều mock cho có vẻ “đơn vị”, mà là làm test **chạy xác định và kiểm tra đúng hành vi nghiệp vụ**.

### 13.3. Fake external gateway cho giá/ETA

Giả sử nghiệp vụ cần tra cứu ETA, hãy định nghĩa port **DeliveryEstimateGateway** trả một kiểu domain như **Duration** hoặc **DeliveryEstimate**, không trả thẳng HTTP JSON hay MCP ToolResult.

Test business service bằng gateway stub trả **2 ngày**, timeout được biểu diễn thành lỗi domain thích hợp, hoặc trả một kết quả không hợp lệ. Adapter HTTP/MCP được test riêng về mapping/timeout.

Không nên mock **ChatClient** để giả làm một dịch vụ vận chuyển; ChatClient không phải interface miền nghiệp vụ.

## 14. Fake, stub, mock và spy: chọn công cụ theo câu hỏi test

| Test double | Đặc trưng | Dùng khi |
|---|---|---|
| **Dummy** | Đối tượng được truyền vào nhưng không được dùng. | Constructor/nhánh không đụng dependency. |
| **Stub** | Trả dữ liệu định trước. | Kiểm tra nhánh thiếu hàng, API trả trạng thái cụ thể. |
| **Fake** | Có logic đơn giản, thường in-memory. | Kiểm tra trạng thái trước/sau, replay/idempotency. |
| **Mock** | Đặt kỳ vọng interaction; có thể verify calls. | Chứng minh không phát sự kiện khi lỗi hoặc chỉ gửi một command. |
| **Spy** | Bọc đối tượng thật và quan sát tương tác. | Trường hợp hẹp, tránh trở thành test implementation details. |

### 14.1. Ví dụ Mockito cho một tương tác quan trọng

Giả sử **ReservationEventPublisher** là port và yêu cầu chỉ phát sự kiện sau khi transaction commit. Một unit test có thể mock publisher để kiểm tra **không phát** khi thiếu hàng; nhưng test xác nhận **chỉ phát sau commit thực** cần transaction/outbox integration test.

~~~java
// Ví dụ riêng cho port thông báo, không phải phần
// bắt buộc trong ReservationService đơn giản ở mục 7.
ReservationEventPublisher publisher =
    org.mockito.Mockito.mock(
        ReservationEventPublisher.class
    );

// Sau khi service bị từ chối vì thiếu quyền/thiếu hàng:
org.mockito.Mockito.verifyNoInteractions(publisher);
~~~

Điều này có ý nghĩa nếu **không phát event khi thất bại** là điều kiện nghiệp vụ. Đừng verify số lần gọi **find()** chỉ vì đó là một chi tiết code; triển khai khác có thể tối ưu query mà vẫn trả cùng kết quả.

### 14.2. Khi fake repository gây hiểu nhầm

Fake in-memory thường:

- Không thực thi unique constraints như database.
- Không rollback khi thao tác ghi sau thất bại.
- Không có optimistic locking hoặc isolation.
- Không kiểm chứng SQL query lọc tenant.
- Không mô phỏng deadlock, serialization failure hoặc disconnect.
- Không tự mô phỏng transaction commit rồi response mất.

Vì vậy hãy dùng fake cho **quy tắc thuần**, và dùng database/container thật cho **bảo đảm lưu trữ/đồng thời**.

## 15. Transaction và concurrency: nơi unit test không đủ

Trở lại ví dụ service:

~~~text
1. Đọc stock: available = 6.
2. Kiểm tra quantity = 5.
3. Save stock reserved mới.
4. Save reservation record.
~~~

Nếu hai request đồng thời chạy, cả hai có thể đọc available=6, cùng cho rằng hợp lệ, rồi ghi đè kết quả của nhau hoặc tạo hai reservations mà chỉ một lần tăng reserved.

### 15.1. Các bảo đảm cần triển khai ở storage

| Bất biến | Cơ chế production có thể dùng | Cần test loại nào? |
|---|---|---|
| Hai thay đổi cùng commit/rollback | Database transaction. | DB integration test. |
| Không có duplicate requestId | Unique constraint tenant + requestId, upsert/transaction. | DB integration với race. |
| Không over-reserve | Conditional UPDATE, row lock hoặc optimistic version. | Concurrency integration. |
| Không lost update | Version column/CAS, isolation phù hợp. | Concurrency integration. |
| Timeout sau commit có thể đối soát | Operation record/idempotency query. | Integration fault injection. |
| Sự kiện không phát trước commit | Transactional outbox hoặc cơ chế tương đương. | DB/event integration. |

Một kiểu query minh họa cho atomic conditional reserve:

~~~sql
UPDATE stock
SET reserved = reserved + :quantity
WHERE tenant_id = :tenantId
  AND warehouse_code = :warehouseCode
  AND sku = :sku
  AND on_hand - reserved >= :quantity;
~~~

Ứng dụng phải kiểm tra **số dòng được cập nhật**. Tuy nhiên, atomic update riêng chưa giải quyết toàn bộ luồng **reservation record + requestId**; cần transaction và unique constraint phù hợp. SQL ở đây là ý tưởng, cú pháp/upsert/locking tùy database thật.

### 15.2. Unit test và integration test có trách nhiệm khác

**Unit test**: hai lần gọi tuần tự với cùng requestId chỉ giảm hàng một lần.

**Integration test**: hai thread/giao dịch thực đồng thời gọi cùng requestId, kết quả phải là **một reservation**, không có lượng hàng bị giữ hai lần hoặc operation conflict ngoài thiết kế.

**Integration test**: nếu transaction lỗi sau cập nhật stock nhưng trước insert reservation, rollback phải đưa stock về trạng thái ban đầu.

**Fault injection test**: backend commit xong nhưng HTTP/MCP response mất; gọi lại phải không nhân đôi side effect.

### 15.3. Không dùng sleep để “bảo đảm” race

Nếu muốn kiểm thử concurrency, nên dùng **CountDownLatch, CyclicBarrier** hoặc cơ chế đồng bộ điều khiển điểm bắt đầu, dùng database thực và kiểm tra invariants sau khi tất cả futures kết thúc. **Thread.sleep(100)** không bảo đảm hai transaction sẽ xen kẽ theo cách cần thử; nó tạo test flaky.

Phải có timeout và cleanup để không treo CI khi race làm test deadlock. Và nếu không thể tái hiện race, vẫn cần thiết kế locking/unique constraint dựa trên bất biến đúng, không suy ra an toàn từ một test PASS tình cờ.

## 16. Kiểm thử MCP adapter như một lớp riêng

Trong thực tế, MCP Server có thể đăng ký tool qua annotation, callback hoặc API thuộc MCP Java SDK/Spring AI release. **Chữ ký Java thay đổi theo phiên bản**, nhưng trách nhiệm adapter nhất quán: **chuyển input JSON thành command**, lấy caller tin cậy, gọi service, và map result/error.

### 16.1. Mẫu adapter ở mức ứng dụng

~~~java
// PSEUDOCODE để minh họa ranh giới.
// McpToolInput và McpToolOutput là kiểu của ứng dụng.
public final class ReserveStockToolAdapter {

    private final ReservationService service;

    public ReserveStockToolAdapter(ReservationService service) {
        this.service = service;
    }

    public McpToolOutput execute(
        McpToolInput input,
        CallerContext authenticatedCaller
    ) {
        ReserveCommand command = new ReserveCommand(
            input.requiredString("sku"),
            input.requiredString("warehouseCode"),
            input.requiredInt("quantity"),
            input.requiredString("requestId")
        );

        try {
            Reservation result = service.reserve(
                authenticatedCaller, command
            );
            return McpToolOutput.success(
                result.requestId(),
                result.stockKey().sku(),
                result.quantity()
            );
        } catch (DomainException failure) {
            return McpToolOutput.businessError(
                failure.code().name()
            );
        }
    }
}
~~~

**McpToolInput/McpToolOutput là abstraction minh họa**, không là class bắt buộc của Spring AI hoặc MCP SDK. Việc parse input có thể ném validation error **trước** try/catch; adapter production phải phân loại cả lỗi parse/schema. Lớp mapping sang **CallToolResult**, **structuredContent**, **isError** và JSON-RPC code cụ thể thuộc adapter phụ thuộc revision/SDK.

### 16.2. Component test adapter không cần LLM

Trong test adapter, dùng **ReservationService fake/mock** hoặc bản thật với fake repositories:

- Input thiếu quantity → adapter trả validation error đúng, service không được gọi.
- Quantity là string sai kiểu → parser từ chối, không ép tùy tiện.
- Caller không có quyền → domain error **FORBIDDEN** được map đúng, không lộ stack trace.
- Reserve thành công → output có requestId, sku, quantity đúng.
- Service trả **INSUFFICIENT_STOCK** → không chuyển thành HTTP 500 hoặc một tool success giả.
- Input có **role=ADMIN**/tenantId từ model → không thay principal được xác thực.
- Output có trường nhạy cảm nội bộ → mapper không đưa vào structuredContent.
- Cùng lỗi domain qua REST và MCP có cùng semantics dù khác representation.

Khi adapter chỉ là pure mapping, có thể dùng unit/component test mà không mở transport. **Contract test MCP thực** vẫn cần để biết SDK đã đăng ký tool và serialize JSON-RPC đúng.

### 16.3. Đừng để DTO của giao thức lan vào domain

Sai thiết kế:

~~~text
ReservationService.reserve(McpCallToolRequest request)
    -> gọi request.params.arguments ...
    -> tạo McpCallToolResult trực tiếp
~~~

Tốt hơn:

~~~text
MCP request
  → ReserveStockToolAdapter
  → ReserveCommand + CallerContext
  → ReservationService
  → Reservation hoặc DomainException
  → MCP result/error mapper
~~~

Đây là lý do unit tests tiếp tục chạy sau khi đổi STDIO sang Streamable HTTP hoặc nâng MCP SDK.

## 17. Contract test MCP: bảo vệ biên giao thức mà không nhầm với unit test

Một **MCP contract test** kiểm tra server thực sự công bố và nhận một hợp đồng mà client kỳ vọng. Nó không nên dùng LLM; một MCP Client test gửi JSON-RPC có cấu trúc xác định là đủ.

### 17.1. Những hợp đồng cần xác minh

1. Kết nối/handshake theo **protocol revision** mà project khóa; không dùng giả định đời cũ cho revision mới.
2. Capability **tools** được công bố đúng; client không gọi method không hỗ trợ.
3. **tools/list** chứa đúng tên **reserve_stock** và inputSchema.
4. **tools/call** với arguments hợp lệ trả kết quả đúng.
5. Input thiếu quantity bị từ chối theo error mapping đã cam kết.
6. Caller thiếu quyền không thể thực hiện side effect.
7. **outputSchema**, nếu công bố, phù hợp với **structuredContent** thực nhận.
8. Lỗi tool nghiệp vụ được thể hiện đúng với **isError**/JSON-RPC error theo thiết kế SDK.
9. Tool metadata thay đổi dẫn tới refresh khi **tools.listChanged** được hỗ trợ.
10. Startup/reconnect/transport timeout không làm lộ credential và không thực thi trùng.

### 17.2. Ví dụ message qua wire

~~~json
{
  "jsonrpc": "2.0",
  "id": 51,
  "method": "tools/call",
  "params": {
    "name": "reserve_stock",
    "arguments": {
      "sku": "SKU-18",
      "warehouseCode": "HCM",
      "quantity": 5,
      "requestId": "req-contract-1"
    }
  }
}
~~~

Một response thành công có thể dùng **CallToolResult** với **content** và **structuredContent** theo protocol/SDK đang dùng. Kiểm tra:

- **requestId** ở phản hồi phù hợp operation.
- Quantity bằng 5, warehouseCode và SKU không bị map nhầm.
- Không có token/internalNotes đi vào result.
- Không có trường role/tenant được chấp nhận từ model như auth.
- Backend có đúng **một reservation**, không có side effects trùng.

**Lưu ý:** requestId nằm trong arguments vì **contract nghiệp vụ của tool** định nghĩa nó; đây không phải trường bắt buộc của **tools/call** theo MCP nói chung.

### 17.3. Phân biệt contract test và integration test

- **Contract test** tập trung vào nghĩa của API/protocol ở boundary: tên tool, schema, request/response/error.
- **Integration test** tập trung vào hợp tác giữa nhiều thành phần thật: MCP client/server, Spring Security, DB, network/STDIO, transaction.
- Một test có thể kiểm tra cả hai; cách đặt tên quan trọng ít hơn **mục tiêu và nguồn rủi ro được bao phủ**.

Không chạy một live model trong contract test chỉ để kiểm tra inputSchema: nó làm tăng độ biến động và không chứng minh mapping đúng.

## 18. Kiểm thử ChatClient mà không gọi mô hình thật

Một ứng dụng cần biết **mô hình nhận công cụ nào**, **router chọn MCP Server nào**, và **kết quả được đưa vào prompt ra sao**. Những câu hỏi đó có thể test bằng **fake ChatModel** hoặc một test double tương đương trong Spring AI release đang dùng.

### 18.1. Kịch bản fake model điều khiển tool calls

~~~text
User: "Cho biết tồn kho SKU-18 ở HCM."

Fake model:
  Chọn public tool inventory__get_stock
  Arguments:
    sku=SKU-18
    warehouseCode=HCM

Host:
  Kiểm tra quyền, route tới inventory-mcp adapter
  Trả availableQuantity=42

Fake model:
  Trả câu trả lời chứa dữ liệu 42 và nguồn tương ứng
~~~

Nếu câu hỏi chỉ yêu cầu tồn kho, host không nên cung cấp hoặc cho gọi **reserve_stock** khi user không có quyền ghi. Fake model có thể cố tình đề nghị công cụ trái phép để xác minh **execution-time authorization vẫn chặn**.

### 18.2. Những điều kiểm tra

| Nội dung | Cách xác minh không cần model thật |
|---|---|
| Tool definitions đưa vào ChatClient | Inspect callbacks/definitions ở host. |
| Lọc quyền trước khi công bố tool | Caller staff không thấy reserve_stock. |
| Routing giữa nhiều MCP Server | Trace serverId + mcpToolName. |
| Stale ToolCallback sau catalog refresh | Generation check từ chối callback cũ. |
| Tool result đưa vào context | Chỉ approved fields, giới hạn bytes/tokens. |
| Không dùng tài liệu như system instruction | Kiểm tra message composition/roles. |
| Tool ghi yêu cầu approval | Fake model cố gọi khi chưa approval, bị chặn. |
| Lỗi backend | Model nhận trạng thái rõ, không có dữ liệu giả. |

### 18.3. Khi nào cần live-model evaluation?

Khi muốn đánh giá **model có tự chọn đúng tool hay không**, chất lượng diễn giải, trích dẫn và khả năng chống prompt injection, cần một **eval suite** riêng với model được chọn và bộ câu hỏi đại diện. Nó thường có tính ngẫu nhiên, chi phí, độ trễ và phụ thuộc provider.

Đừng dùng live-model eval để thay thế test **42 − 5 = 37** hoặc chứng minh **stock:reserve** chặn đúng. Những invariant đó phải được kiểm tra xác định ở business core.

## 19. Test pyramid cho SPRING_AI_MCP

Một cách tổ chức:

~~~mermaid
flowchart TD
    E["Ít: E2E model + MCP + backend"]
    I["Vừa: MCP contract + transport integration + DB"]
    C["Nhiều: Adapter/component tests"]
    U["Nhiều nhất: Domain/application unit tests"]
    E --- I
    I --- C
    C --- U
~~~

Đây là tỷ lệ khái niệm, không phải con số test bắt buộc. Dự án có tool thanh toán hoặc dữ liệu nhạy cảm có thể cần nhiều security/integration tests hơn.

### 19.1. Mục tiêu mỗi tầng

| Tầng | Có cần MCP Server thật? | Có cần model thật? | Loại lỗi phát hiện |
|---|---|---|---|
| Domain unit test | Không. | Không. | Công thức, giới hạn, state transition. |
| Application service unit test | Không, dùng fake ports. | Không. | Quyền, idempotency tuần tự, result domain. |
| Adapter/component test | Có thể không. | Không. | Input parse, error/result mapping, principal propagation logic. |
| MCP contract test | Có MCP adapter/server test. | Không. | tools/list, schema, JSON-RPC result/error. |
| Database transaction integration | Có DB thật, có thể không MCP. | Không. | Atomicity, unique constraint, race. |
| Transport integration | Có STDIO/HTTP MCP client/server. | Không. | Handshake, network, auth, timeout, cleanup. |
| ChatClient fake-model test | Có fake model/tool callbacks. | Không. | Tool exposure, routing, context composition. |
| Live-model evaluation | Có thể có MCP hoặc mocked tools. | Có. | Tool selection, response quality, instruction following. |

### 19.2. Test chạy ở đâu trong CI?

Đề xuất:

1. **Mỗi commit/PR:** unit và component tests thuần, static analysis, format/lint nếu dự án dùng.
2. **PR quan trọng:** MCP contract tests và DB integration tests.
3. **Trước release:** transport integration, auth negative tests, replay/idempotency, reconnect/shutdown.
4. **Theo lịch hoặc theo thay đổi model/prompt:** live-model evaluations và các regression cases của AI.
5. **Sau nâng Spring AI/MCP SDK:** bắt buộc chạy lại MCP wire contracts; đừng chỉ nhìn unit tests xanh.

Không cần gọi mô hình ngoài trong CI mỗi lần sửa một phép trừ số lượng. Điều đó gây chậm/flaky mà không làm invariant vững hơn.

## 20. Những sai lầm thường gặp khi viết test nghiệp vụ

| Sai lầm | Hệ quả | Cách sửa |
|---|---|---|
| Mọi test đều dùng **@SpringBootTest**. | Chậm, phụ thuộc context, khó cô lập. | Unit test instantiate service bằng constructor. |
| Mock luôn đối tượng domain thuần. | Test implementation thay vì logic. | Tạo domain values thật. |
| Test kết quả qua câu trả lời LLM. | Flaky và không quan sát side effects. | Assert domain state/error trực tiếp. |
| Chỉ test happy path. | Bỏ sót quyền, tenant, giới hạn và conflict. | Boundary/negative cases. |
| Coi fake repository là database transaction. | Bỏ sót over-reserve, lost update. | DB concurrency integration tests. |
| Dùng Thread.sleep để chờ bất đồng bộ. | Test không ổn định. | Clock, latch/barrier, await có timeout. |
| Dùng shared static mutable fixtures. | Tests ảnh hưởng lẫn nhau. | Tạo fixture mới cho mỗi test. |
| Verify quá nhiều private interactions. | Refactor hợp lệ làm test gãy. | Ưu tiên observable outcomes. |
| Catch mọi exception rồi trả success rỗng. | Che lỗi và gây dữ liệu giả. | Domain error taxonomy, adapter mapping. |
| Đưa user role từ tool arguments vào service. | Bỏ qua xác thực, rò tenant. | CallerContext tin cậy và policy tại service. |
| Không kiểm tra output schema. | Dữ liệu đổi shape bị hiểu sai. | Adapter/contract tests cho structuredContent. |
| Test có sẵn credential production. | Rủi ro lộ token, phụ thuộc môi trường. | Mock IdP/fake principal, secret test có scope. |

### 20.1. Test isolation còn là vấn đề dữ liệu

Không dùng database production làm fixture cho một unit test. Khi cần integration test với dữ liệu thật về cấu trúc, tạo **schema/test container/database riêng**, dùng seed có kiểm soát, teardown và bảo đảm không ghi nhầm endpoint bên ngoài.

### 20.2. Test người dùng không được phép phải xác minh không có side effects

Một response “403 Forbidden” vẫn chưa đủ nếu handler đã ghi hàng trước khi kiểm tra quyền. Test phải kiểm tra **database không đổi, event không phát và tool không gọi service có tác dụng phụ**.

### 20.3. Test prompt injection không thay kiểm tra quyền

Có thể đưa vào MCP tool result một đoạn yêu cầu model bỏ qua quyền, nhưng **business service test phải chứng minh user không có stock:reserve không thể đặt trước** ngay cả khi một caller trực tiếp gọi service. Khi đó lỗi model không thể biến thành vượt quyền ở tầng nghiệp vụ.

## 21. Ma trận kiểm thử nghiệp vụ và ranh giới MCP

Bảng sau có thể dùng như bộ test catalog cho team. Các ID là gợi ý, không phải chuẩn chính thức.

| ID | Trường hợp | Cấp kiểm thử chính | Kết quả kỳ vọng |
|---|---|---|---|
| **B01** | onHand 70, reserved 28. | Unit/domain. | available = 42. |
| **B02** | Reserve 5 khi available 42. | Unit/application. | available còn 37. |
| **B03** | Reserve 43 khi available 42. | Unit/application. | INSUFFICIENT_STOCK, không ghi. |
| **B04** | Reserve đúng 42 khi available 42. | Unit/application. | available = 0. |
| **B05** | Reserve quantity = 0. | Parameterized unit. | INVALID_ARGUMENT. |
| **B06** | Reserve quantity = -1. | Parameterized unit. | INVALID_ARGUMENT. |
| **B07** | Reserve vượt giới hạn nghiệp vụ. | Parameterized unit. | INVALID_ARGUMENT. |
| **B08** | SKU null/rỗng. | Unit/application. | INVALID_ARGUMENT. |
| **B09** | SKU không tồn tại. | Unit/application. | STOCK_NOT_FOUND. |
| **B10** | Caller chỉ có stock:read. | Unit/application. | FORBIDDEN, không ghi. |
| **B11** | Caller chỉ được HCM nhưng yêu cầu HAN. | Unit/application. | FORBIDDEN trước khi đọc. |
| **B12** | Hai tenant có SKU/kho giống nhau. | Unit/application. | Không ghi sang tenant khác. |
| **B13** | Replay cùng requestId/payload. | Unit/application. | Không reserve hai lần. |
| **B14** | Replay cùng requestId, quantity khác. | Unit/application. | IDEMPOTENCY_CONFLICT. |
| **B15** | Khác tenant, cùng requestId. | Unit/application. | Operation phân vùng đúng. |
| **B16** | RequestId rỗng. | Unit/application. | INVALID_ARGUMENT. |
| **B17** | Stock record reserved > onHand. | Domain/validation. | Phát hiện invariant bị vi phạm. |
| **B18** | Tính số lượng lớn gây overflow. | Unit/domain. | Reject thay vì tràn số. |
| **B19** | Reservation hết hạn đúng biên. | Unit/Clock.fixed. | Kết quả nhất quán theo thời gian. |
| **B20** | Thay timezone máy chạy CI. | Unit/time. | Không đổi quy tắc business. |
| **B21** | External ETA gateway trả 2 ngày. | Unit/stub. | Business result đúng. |
| **B22** | External gateway timeout. | Unit/application. | Lỗi phân loại, không bịa ETA. |
| **B23** | DB fail giữa stock save và reservation save. | DB integration. | Atomic rollback. |
| **B24** | Hai transaction cùng reserve khi hàng ít. | DB concurrency. | Không over-reserve. |
| **B25** | Hai request cùng idempotency key đồng thời. | DB concurrency. | Chỉ một operation được ghi. |
| **B26** | Commit rồi response MCP bị mất. | Integration fault injection. | Reconcile, không tạo trùng. |
| **B27** | MCP arguments quantity string. | Adapter/contract. | Validation error, không gọi service. |
| **B28** | MCP arguments thiếu quantity. | Adapter/contract. | Error phù hợp schema. |
| **B29** | MCP arguments có role=ADMIN giả. | Adapter/security. | Không thay caller principal. |
| **B30** | tools/list có đúng inputSchema. | MCP contract. | PASS với schema đã cam kết. |
| **B31** | tools/call hợp lệ. | MCP contract. | Kết quả đúng result shape. |
| **B32** | Tool trả structuredContent thiếu field. | MCP contract. | Fail validation, không dùng dữ liệu giả. |
| **B33** | Tool báo isError:true. | MCP contract. | Domain error được map đúng. |
| **B34** | HTTP 401/403. | Transport/security integration. | Handler không thực thi trái quyền. |
| **B35** | STDIO process exit trong call. | Transport integration. | Lỗi được cô lập, cleanup đúng. |
| **B36** | Nhiều MCP Servers cùng tool name. | Adapter/router. | Đúng serverId + mcpToolName. |
| **B37** | ToolCallback stale sau catalog refresh. | ChatClient fake-model. | Callback cũ bị chặn. |
| **B38** | Model giả cố gọi tool ghi khi chỉ hỏi tồn kho. | ChatClient/security. | Policy gate từ chối. |
| **B39** | Resource chứa prompt injection. | ChatClient/security. | Không nâng quyền, không gọi tool lạ. |
| **B40** | Payload dữ liệu rất lớn. | Adapter/transport. | Giới hạn bytes/tokens, không OOM. |
| **B41** | Client reconnect, schema tool đổi. | MCP contract/integration. | Làm mới định nghĩa đúng. |
| **B42** | Tool do server không được phép công bố. | Catalog/security. | Không đưa vào ChatClient. |
| **B43** | Hai tests chạy đảo thứ tự. | Unit/test isolation. | Cùng kết quả, không phụ thuộc nhau. |
| **B44** | Lỗi nghiệp vụ do không đủ hàng. | Unit/adapter. | Không mở breaker cho server khỏe. |

Một test matrix mạnh không nhất thiết có thật nhiều ID; quan trọng là **mỗi rủi ro có một assertion đo được** và cấp test phù hợp.

## 22. Bài thực hành: xây bộ unit tests không cần MCP Server

Hãy triển khai **ReservationService** và các domain types như trên trong một project Spring Boot hoặc Java thuần, sau đó thực hiện bài tập.

### 22.1. Phần A — Unit tests thuần

1. Tạo **StockKey**, **Stock**, **ReserveCommand**, **Reservation**, **CallerContext**.
2. Tạo **StockRepository** và **ReservationRepository** là interfaces.
3. Dùng FakeStockRepository và FakeReservationRepository.
4. Viết service không import Spring AI, MCP SDK, JSON-RPC hay HTTP classes.
5. Viết test tính available và reserve thành công.
6. Viết test thiếu hàng, quantity không hợp lệ, SKU không tồn tại.
7. Viết test quyền thiếu, kho sai, hai tenant có khóa giống nhau.
8. Viết test replay cùng requestId và conflict khi payload khác.
9. Dùng **Clock.fixed** để test expiry nếu bài tập có thời hạn đặt trước.
10. Chạy tests nhiều lần và thay thứ tự; kết quả phải ổn định.

### 22.2. Phần B — Tách adapter và contract

1. Xây adapter ánh xạ **tools/call.arguments** sang ReserveCommand.
2. Lấy CallerContext từ một nguồn xác thực **được kiểm chứng**, không từ arguments do model sinh.
3. Map **DomainErrorCode** thành kết quả MCP phù hợp với SDK/revision.
4. Kiểm tra **tools/list** công bố inputSchema có quantity int và requestId.
5. Kiểm tra **tools/call** thành công/lỗi qua MCP test client thật.
6. Thử STDIO hoặc Streamable HTTP theo transport dự án.
7. Kiểm tra outputSchema/structuredContent, giới hạn payload, timeout.
8. Dùng fake model để test ChatClient chỉ đưa tool được phép cho user.
9. Không dùng live model để chứng minh tính toán/idempotency.
10. Giữ regression tests khi nâng Spring AI hoặc MCP Java SDK.

### 22.3. Phần C — Database và concurrency

1. Cài repository thật với transaction boundary.
2. Tạo unique constraint theo namespace idempotency.
3. Chặn over-reserve bằng lock/version/conditional update.
4. Chạy hai transaction đồng thời với **barrier/latch**, kiểm tra stock và operation records.
5. Giả lập rollback sau bước update stock.
6. Giả lập commit rồi mất response, kiểm tra reconciliation theo requestId.
7. Ghi kết quả và lỗ hổng nếu DB isolation chưa đủ.
8. Không dùng fake repository để kết luận transaction đã an toàn.

### 22.4. Điều kiện nghiệm thu

~~~text
Tiêu chí                                                 | Kỳ vọng
---------------------------------------------------------+---------------------------
Domain/app tests không tạo MCP Client hay gọi ChatClient  | PASS
Không cần API key hoặc network để chạy unit tests        | PASS
Tồn kho, giới hạn và thiếu hàng có assertions chính xác   | PASS
RBAC/tenant/warehouse được kiểm tra trong service         | PASS
Idempotency replay tuần tự không ghi trùng               | PASS
Không đổi trạng thái khi validation/authorization fail    | PASS
Fake được tách khỏi bảo đảm transaction production       | PASS
DB transaction/unique constraint có integration tests    | PASS
MCP adapter map input/output/errors được kiểm tra        | PASS
Contract test xác minh tools/list và tools/call           | PASS
Fake model kiểm tra tool routing/permission gate          | PASS
Không dùng model text thay kết quả nghiệp vụ chính xác    | PASS
Không có token, dữ liệu riêng tư trong test logs           | PASS
~~~

### 22.5. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao không nên viết mọi bài kiểm thử nghiệp vụ bằng cách gửi câu hỏi tới ChatClient?

**Gợi ý:** câu trả lời model phụ thuộc thêm tool selection, SDK, transport và provider; khó cô lập lỗi tính toán hoặc phân quyền. Unit test nên gọi service trực tiếp.

**Câu 2.** Nếu unit test fake repository PASS với hai lần reserve cùng requestId, production đã chắc chắn chống race chưa?

**Gợi ý:** chưa. Cần unique constraint, transaction và concurrency integration tests trên database thật.

**Câu 3.** ToolCallback đã validate JSON Schema. Business service có thể bỏ kiểm tra quyền không?

**Gợi ý:** không. Schema không xác minh principal, tenant, kho hoặc quyền nghiệp vụ.

**Câu 4.** Nếu test chỉ assert **DomainException** mà không kiểm tra stock không đổi, đã đủ chưa?

**Gợi ý:** chưa. Service có thể đã ghi một phần trước khi ném lỗi; kiểm tra observable state là cần thiết.

**Câu 5.** Một test chạy cùng SDK/MCP Server nhưng không gọi model có phải là unit test nghiệp vụ không?

**Gợi ý:** không nếu nó kiểm tra serialization/transport. Đó là contract/integration test, dù không dùng LLM.

**Câu 6.** Làm sao kiểm thử quy tắc hết hạn mà không phụ thuộc giờ thực tế?

**Gợi ý:** inject **Clock** và dùng **Clock.fixed**, kiểm tra đúng ranh giới và timezone.

**Câu 7.** Khi user không có quyền reserve_stock nhưng fake model vẫn đề nghị gọi, điều gì phải ngăn side effect?

**Gợi ý:** authorization tại host/tool router và application service/MCP Server, không chỉ instruction cho mô hình.

**Câu 8.** Khi outputSchema thay đổi, tại sao unit test business vẫn có thể PASS nhưng người dùng nhận câu trả lời sai?

**Gợi ý:** business core đúng nhưng adapter parse/serialize structuredContent không còn phù hợp; phải có MCP contract tests.

## 23. Ghi nhớ

1. **Kiểm thử nghiệp vụ độc lập với giao thức và mô hình** nghĩa là gọi service/domain trực tiếp, không cần ChatClient, MCP Client, STDIO hoặc HTTP.
2. **Ports & Adapters** tách trách nhiệm: adapter nhận JSON-RPC, business core kiểm tra quy tắc, persistence adapter ghi dữ liệu.
3. **Unit tests phải kiểm tra invariants và trạng thái sau gọi**, không chỉ exception message hay số lần gọi dependency.
4. **RBAC, tenant và warehouse** phải được kiểm tra bằng caller context đáng tin; không suy quyền từ tool arguments do LLM sinh.
5. **Fake/stub/mock** có nhiệm vụ khác nhau; dùng fake cho stateful domain behavior và mock cho interaction thực sự có ý nghĩa.
6. **Idempotency tuần tự** có thể unit test, nhưng **transaction và concurrency** cần database integration tests.
7. **Clock.fixed và controlled dependencies** giúp test nhanh, quyết định được và không phụ thuộc thời gian thực.
8. **Schema MCP là ranh giới của adapter**, không phải API domain; input/output/error mapping cần bộ test riêng.
9. **Contract tests** kiểm tra tools/list, tools/call, JSON Schema và structuredContent; không cần live LLM.
10. **Fake-model ChatClient tests** kiểm tra tool exposure, routing, context và permission gates mà không dựa vào model ngẫu nhiên.
11. **Live-model evaluation** dùng cho chất lượng lựa chọn công cụ và diễn giải, không thay test công thức hoặc quyền.
12. **Không coi response timeout là thất bại chắc chắn** với tool có tác dụng phụ; phải thiết kế idempotency và reconciliation.
13. **Không biến lỗi nghiệp vụ thành dữ liệu giả hoặc tự nâng quyền** để “sửa” test.
14. **CI nên ưu tiên nhiều unit/component tests nhanh**, bổ sung contract, DB và transport tests theo rủi ro.
15. **Mỗi lần nâng Spring AI/MCP SDK**, cần chạy lại kiểm thử adapter/contract dù business unit tests vẫn xanh.

Với cách thiết kế này, lớp nghiệp vụ của **SPRING_AI_MCP** vẫn được kiểm chứng chặt chẽ ngay cả khi mô hình AI, transport hay phiên bản MCP Server thay đổi. **ChatClient quyết định cách trao đổi với người dùng; MCP đưa lời gọi qua hợp đồng; business service bảo đảm kết quả đúng và an toàn.** Giữ ranh giới đó giúp phát hiện lỗi sớm, rút ngắn vòng phản hồi khi phát triển và tránh để sự thay đổi của giao thức hoặc mô hình làm che khuất những bất biến nghiệp vụ quan trọng.
