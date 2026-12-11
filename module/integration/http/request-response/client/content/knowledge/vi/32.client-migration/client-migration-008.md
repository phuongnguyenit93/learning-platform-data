# Triển khai từng phần, theo dõi số đo và chuẩn bị rollback

Trong module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**, thay thư viện HTTP client không chỉ là đổi từ `RestTemplate` sang `RestClient`, từ `RestClient` sang JDK `HttpClient`, hoặc từ blocking sang `WebClient`. Cùng một request JSON có thể đi qua transport engine, request factory/connector, connection pool, TLS, proxy, serialization, status handling, retry và observability khác nhau. Một thay đổi hoạt động trong unit test vẫn có thể làm tăng timeout, tạo HTTP attempts ngoài dự kiến, làm mất trace hoặc gửi lại POST đã được đối tác xử lý.

Bài thuộc chương **Chuyển đổi client**, chủ đề **Triển khai từng phần, theo dõi số đo và chuẩn bị rollback**. Mục tiêu là xây dựng chiến lược chuyển đổi có thể kiểm soát: giữ hai implementation song song qua một application port, dùng feature flag định tuyến ổn định theo operation/cohort, kiểm thử trước rollout, tăng tỷ lệ canary theo các cổng số đo định nghĩa sẵn, chuẩn bị nút quay về implementation cũ và đối chiếu trạng thái những operation đã gửi.

Các ví dụ dùng Java 17+, Spring Framework 6.1+ khi nhắc `RestClient`, Spring Boot 3.2+ cho bean wiring tương ứng, JUnit 5 và HTTP-loopback test server. Tên class/metric/config trong ví dụ là thiết kế tham khảo, không tự động tồn tại trong một dự án cụ thể.

> **Nguyên tắc:** Một migration an toàn phải trả lời trước lúc triển khai: **ai được chuyển, chuyển cái gì, kiểm chứng bằng số nào, lúc nào dừng và rollback ra sao**. Rollback chỉ đổi đường đi của những lời gọi tiếp theo; nó **không hoàn tác** request đã đến hệ thống đối tác.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt deployment, activation, canary, shadow, dual-run, fallback và rollback.
2. Chọn đơn vị rollout phù hợp: downstream, operation, tenant, nhóm người dùng, instance hoặc vùng.
3. Thiết kế feature flag có default an toàn, kill switch và phân nhóm nhất quán.
4. Tách application port khỏi HTTP client để hai adapters cùng tồn tại.
5. Đảm bảo một logical operation sử dụng nhất quán implementation và idempotency context qua retries.
6. Biết khi nào có thể shadow GET và vì sao không tự động nhân đôi POST.
7. Lập baseline và các guardrails về correctness, status, error category, latency, CPU, memory và pool.
8. Đếm đúng logical operations và physical HTTP attempts để phát hiện retry amplification.
9. So sánh metrics giữa canary/control mà không nhầm khác biệt traffic mix thành regression.
10. Đặt điều kiện giữ nguyên, tăng tỷ lệ, ngừng hoặc rollback cho từng pha.
11. Kiểm tra TLS/proxy/converter/timeout/retry/redirect/auth trước khi bật flag.
12. Viết runbook rollback có owner, lệnh thao tác, xác minh, phục hồi và điều tra.
13. Phân biệt rollback router với hủy in-flight requests hoặc rollback remote side effects.
14. Kiểm thử concurrency, cancellation, long-lived streaming và shutdown lifecycle khi chuyển client.
15. Thực hành các bài test và checklist để tạo migration plan có thể audit.

## 2. Bài toán minh họa

Dịch vụ Orders hiện dùng `LegacyOrdersAdapter` dựa trên Spring `RestTemplate` và Apache HttpClient 5. Nhóm muốn chuyển sang `CandidateOrdersAdapter` dùng `RestClient` với request factory mới hoặc JDK HttpClient.

Ứng dụng có hai operations:

- `findOrder(orderId)`: GET `/v1/orders/{id}`, không có side effect theo contract.
- `createOrder(command, idempotencyKey)`: POST `/v1/orders`, tạo resource và **chỉ được retry nếu partner thực sự hỗ trợ idempotency key**.

Các rủi ro khi bật toàn bộ traffic cùng lúc:

- Candidate vô tình không gắn Authorization/correlation header.
- Candidate dùng JSON naming strategy khác, tạo lỗi 400/422.
- Response 404 được map khác.
- Connection pool candidate nhỏ khiến pending acquire tăng.
- Candidate đổi semantics timeout hoặc bỏ deadline.
- Retry mặc định tạo thêm requests, nhất là với POST.
- TLS truststore/proxy routing khác staging.
- Span/Micrometer meter của candidate không được đăng ký.
- Application fallback sang legacy sau POST timeout, tạo thêm side effect.

Mục tiêu không phải “candidate chạy được”, mà là **candidate có behavior parity ở những contract cần giữ** và có cách dừng ngay nếu số đo xấu.

## 3. Phân biệt deployment, activation, canary, shadow và rollback

| Khái niệm | Thực chất | Có gửi request cho candidate? | Nguy cơ chính |
| --- | --- | --- | --- |
| Deploy dark | Đưa code/bean vào runtime nhưng chưa route traffic | Không | Resource startup/config mới |
| Activation | Bật feature flag cho traffic đã xác định | Có | Regression thực |
| Canary | Một phần nhỏ **real requests** được xử lý bởi candidate | Có | Nhóm canary chịu tác động |
| Progressive rollout | Tăng tỷ lệ từ từ theo gates | Có | Tín hiệu muộn/selection bias |
| Shadow/read mirror | Gửi bản sao request để đối chiếu, không dùng candidate result | Có, thường chỉ read | Tăng QPS/PII/rate quota |
| Dual-run writes | Chạy hai write paths | Có | Trùng side effect; thường cấm |
| Fallback | Khi candidate lỗi, thử legacy **trong cùng logical operation** | Có thể | Duplicate POST, deadline amplification |
| Rollback | Đổi routing/config/deploy trở lại phiên bản ổn định | Chặn new calls sau khi flag có hiệu lực | In-flight calls và state tồn đọng |

**Canary không phải shadow.** Trong canary, một phần request thật trả kết quả của candidate cho caller. Trong shadow, application vẫn dùng kết quả legacy, candidate result chỉ để quan sát; nhưng shadow có thể tạo tải, log dữ liệu hoặc side effects.

**Rollback không phải fallback.** Rollback là quyết định điều phối traffic; fallback là retry/failover theo từng lời gọi. Không thêm fallback mù cho POST để che regression.

## 4. Ranh giới rollout: thay theo operation trước, tỷ lệ sau

Có nhiều cách phân nhóm:

| Đơn vị | Ưu điểm | Hạn chế |
| --- | --- | --- |
| Downstream | Cô lập partner/pool/truststore | Một downstream vẫn có nhiều operations |
| Operation | Chuyển GET trước POST | Cần router hiểu từng operation |
| Tenant/cohort | Ổn định với một nhóm khách hàng | Traffic không đều giữa tenants |
| Logical operation ID | Nhất quán trong một command | Một tenant có thể gặp old/new ở các calls khác |
| User/account | Phù hợp trải nghiệm người dùng | Dữ liệu nhạy cảm, session consistency |
| Instance/pod | Dễ deploy canary theo replica | Một request có thể đổi pod ở retry |
| Region/zone | Cô lập hạ tầng | Không đại diện cho các vùng khác |
| Random per request | Dễ code | **Không sticky**; nguy hiểm với retries và state |

Đề xuất tham khảo cho Orders:

1. Bắt đầu với `findOrder` vì đây là read-only theo contract.
2. Dùng tenant-based stable cohort, có thể giới hạn một allowlist nội bộ trước.
3. Khi GET đủ bằng chứng, cân nhắc POST **riêng** với idempotency và reconciliation.
4. Candidate ratio ở mỗi operation là **một cờ độc lập**.
5. Đường route của một operation đã bắt đầu phải được giữ ổn định qua retry; long-running job cần persisted decision.

Không chọn canary bằng `Math.random() < percentage` ở mọi attempt. Một retry có thể nhảy từ old sang new, làm số đo khó diễn giải và nguy cơ duplicate side effects.

## 5. Các bất biến phải giữ khi rollout

**Bất biến (invariants)** là những điều phải đúng trong mọi pha:

1. Application business contract không phụ thuộc HTTP library cụ thể.
2. Một logical POST có **một idempotency key cố định**.
3. Retry attempts của cùng operation dùng route đã chọn trước (hoặc persisted route nếu có resume).
4. Request body, tenant, auth audience và destination được xác minh như contract.
5. Không double-submit write chỉ để shadow candidate.
6. Mỗi attempt tôn trọng deadline còn lại; total call deadline không nhân theo retry.
7. Error categories (auth, validation, throttled, transient, outcome unknown) không bị trộn.
8. Candidate và legacy có giới hạn đồng thời/rate/pool an toàn.
9. Traffic mới có thể chuyển về legacy bằng kill switch được kiểm thử.
10. Rollback không xóa lịch sử logical operation và không giả định remote side effect đã bị hủy.
11. Logging, metrics và traces không chứa access token/idempotency key/PII trong labels.
12. Nếu candidate thất bại, không chuyển một lệnh POST sang legacy trong cùng operation khi outcome chưa được xác định.

### 5.1. Mô hình trạng thái operation

~~~mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> ROUTE_SELECTED
    ROUTE_SELECTED --> IN_FLIGHT
    IN_FLIGHT --> SUCCEEDED: Accepted result
    IN_FLIGHT --> REJECTED: Deterministic business rejection
    IN_FLIGHT --> UNKNOWN_OUTCOME: Lost response / timeout after send
    IN_FLIGHT --> RETRY_WAIT: Retryable and safe
    RETRY_WAIT --> IN_FLIGHT: Same route + same key
    UNKNOWN_OUTCOME --> RECONCILING
    RECONCILING --> SUCCEEDED: Partner confirms commit
    RECONCILING --> REJECTED: Partner confirms no commit/rejected
    RECONCILING --> MANUAL_REVIEW: Unresolved
    SUCCEEDED --> [*]
    REJECTED --> [*]
    MANUAL_REVIEW --> [*]
~~~

Rollback thay các quyết định route **mới**; nó không tự đưa `UNKNOWN_OUTCOME` thành `REJECTED`.

## 6. Kiến trúc ports-and-adapters để chuyển đổi an toàn

Giữ application interface ổn định:

~~~java
public record CallContext(
        String tenantId,
        String logicalOperationId,
        String idempotencyKey) {}

public record OrderView(String id, String status) {}

public record CreateOrderCommand(
        String customerId, long amountMinor) {}

public interface OrdersGateway {
    OrderView findOrder(String orderId, CallContext context);
    OrderView createOrder(
            CreateOrderCommand command,
            CallContext context);
}
~~~

Hai adapters thực hiện cùng port:

~~~java
public final class LegacyOrdersAdapter implements OrdersGateway {
    // RestTemplate / Apache HC5 + converters + interceptors.
    @Override
    public OrderView findOrder(String id, CallContext ctx) {
        throw new UnsupportedOperationException("Example skeleton");
    }

    @Override
    public OrderView createOrder(
            CreateOrderCommand command, CallContext ctx) {
        throw new UnsupportedOperationException("Example skeleton");
    }
}

public final class CandidateOrdersAdapter implements OrdersGateway {
    // RestClient / JDK + equivalent application contract.
    @Override
    public OrderView findOrder(String id, CallContext ctx) {
        throw new UnsupportedOperationException("Example skeleton");
    }

    @Override
    public OrderView createOrder(
            CreateOrderCommand command, CallContext ctx) {
        throw new UnsupportedOperationException("Example skeleton");
    }
}
~~~

Hai class trên là **khung minh họa về dependency direction**, không phải code có thể gửi HTTP ngay; các adapter hoàn chỉnh phải có implementation và contract tests trước khi rollout.

### 6.1. Đường phụ thuộc

~~~mermaid
flowchart TD
    A["Application use case"] --> P["OrdersGateway port"]
    P --> R["RoutingOrdersGateway"]
    R --> F["RolloutPolicy / decision store"]
    R --> L["LegacyOrdersAdapter"]
    R --> N["CandidateOrdersAdapter"]
    L --> TL["RestTemplate + Apache HC5"]
    N --> TN["RestClient / JDK / WebClient"]
    L -.-> M["Common application metrics"]
    N -.-> M
~~~

Application không biết mình đang dùng RestClient hay HttpClient. Những khác biệt HTTP-specific nằm trong adapters và anti-corruption mapper.

### 6.2. Không xây dựng hai clients trên mỗi request

Khởi tạo hai clients/transport resources một lần theo lifecycle của ứng dụng, sau đó router chỉ **chọn** adapter cho operation. Tạo HTTP client/connection pool mới mỗi request phá reuse và khiến rollback/metrics khó kiểm soát.

Cần tính cả tài nguyên khi cả hai engines tồn tại:

- Hai connection pools có thể nhân đôi maximum connections.
- Hai event-loop resources nếu candidate là WebClient/Reactor Netty.
- Hai TLS contexts/truststores.
- Hai bộ metrics, thread counts và memory buffers.
- Cần graceful cleanup sau khi candidate hoàn toàn ổn định và không còn active operations của legacy.

## 7. Feature flag: safe default và kill switch

Thiết kế một cấu hình có scope theo operation:

~~~java
public record RolloutSettings(
        int findOrderPercent,
        int createOrderPercent,
        boolean globallyEnabled,
        boolean emergencyDisable) {

    public RolloutSettings {
        if (findOrderPercent < 0 || findOrderPercent > 100
                || createOrderPercent < 0
                || createOrderPercent > 100) {
            throw new IllegalArgumentException(
                    "Rollout percentage must be 0..100");
        }
    }
}
~~~

Đây là policy state, không phải cơ chế fetch dynamic config. Một service thực nên dùng config snapshot/thread-safe provider được giám sát.

**Safe defaults:**

- `findOrderPercent=0`.
- `createOrderPercent=0`.
- `globallyEnabled=false`.
- `emergencyDisable=false` khi bình thường; bật true để ngừng candidate ngay.
- Nếu flag provider unavailable, dùng fallback **legacy** theo fail-safe policy đã xác minh, hoặc frozen last-known-safe config nếu được quyết định trước.

Kill switch phải được test ở cả code và vận hành. Một flag trong source chưa đủ nếu thay flag phải build/deploy lại nhiều phút.

### 7.1. Ưu tiên của kill switch

Khi một operation mới chọn route:

1. Emergency disable → legacy.
2. Global enabled false → legacy.
3. Operation được phép canary không?
4. Sticky assignment hoặc cohort bucket.
5. Candidate nếu thuộc tỷ lệ cho phép, legacy nếu không.

**Không dùng kill switch để đổi route bên trong một in-flight POST.** Lệnh đã bắt đầu cần hoàn tất hoặc reconcile theo route/idempotency context đã ghi; rollback chỉ tác động operations mới.

## 8. Stable cohort selection

Nếu mỗi request chọn client bằng random, metrics và behavior không ổn định. Nên dùng deterministic bucket dựa trên identifier ổn định như tenant ID (được hash, không log raw ID), operation name và một salt cố định.

Ví dụ helper:

~~~java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

public final class StableCohort {
    private StableCohort() {}

    public static int bucket10k(
            String tenantId,
            String operation,
            String rolloutSalt) {

        if (tenantId == null || tenantId.isBlank()
                || operation == null || operation.isBlank()) {
            throw new IllegalArgumentException(
                    "Tenant and operation are required");
        }

        String stableKey = rolloutSalt
                + ":" + operation + ":" + tenantId;

        try {
            byte[] digest = MessageDigest
                    .getInstance("SHA-256")
                    .digest(stableKey.getBytes(StandardCharsets.UTF_8));

            long unsigned = Integer.toUnsignedLong(
                    ByteBuffer.wrap(digest).getInt());

            // 0..9999; deterministic for same input.
            return (int) (unsigned % 10_000L);

        } catch (NoSuchAlgorithmException impossibleOnStandardJdk) {
            throw new IllegalStateException(
                    "SHA-256 unavailable",
                    impossibleOnStandardJdk);
        }
    }

    public static boolean candidate(
            int percent, int bucket10k) {

        if (percent < 0 || percent > 100
                || bucket10k < 0 || bucket10k >= 10_000) {
            throw new IllegalArgumentException(
                    "Invalid percentage or bucket");
        }

        return bucket10k < percent * 100;
    }
}
~~~

SHA-256 ở đây giúp tạo deterministic distribution, **không phải cơ chế xác thực bảo mật**. Trong production dùng stable hashing scheme được đặc tả rõ cho mọi runtime/language, không thay salt/encoding giữa các đợt rollout nếu không chủ động muốn đổi cohort. Modulo 10000 tạo độ lệch phân phối cực nhỏ với 32-bit values; có thể chọn hash-to-bucket chuẩn khác nếu hệ thống cần phân phối chính xác hơn.

### 8.1. Quy tắc ổn định cohort

- Cùng tenant và operation → cùng bucket, cùng policy snapshot.
- Tăng 1% lên 5% → 1% đầu giữ nguyên, thêm 4% traffic.
- Không đưa raw tenant/order ID vào metrics label.
- Nếu tenant lớn chiếm 50% traffic, tỷ lệ **số tenants** không đồng nghĩa tỷ lệ **requests**.
- Nếu cần giới hạn tải theo request rate, đo traffic thực hoặc dùng allowlist/cohort theo volume.
- Với một operation đã chạy, feature flag snapshot cần được ghi lại/đóng băng khi applicable.

## 9. Route decision phải được cố định cho POST

Một retry decorator có thể gọi router nhiều lần. Nếu percentage thay đổi giữa attempts, cùng operation có thể đi qua cả hai HTTP clients. Đây là rủi ro đặc biệt với POST.

Đề xuất cho write operations:

1. Application tạo `logicalOperationId` và `idempotencyKey`.
2. Đọc rollout settings một lần.
3. Chọn legacy/candidate một lần.
4. Lưu client version cùng operation record trước khi gửi request (nếu job có thể restart).
5. Thực hiện retry **bên trong route đã chọn**, không gọi lại router cho mỗi attempt.
6. Nếu response mất, giữ route/key và reconcile.
7. Nếu rollout bị rollback, các operation mới về legacy; operation đã chọn route tiếp tục theo persisted state hoặc được đưa vào controlled recovery workflow.

### 9.1. Persistent decision store

Đối với distributed/restartable jobs, dùng transactional repository/key-value store được thiết kế:

~~~java
public enum ClientVersion {
    LEGACY,
    CANDIDATE
}

public interface RouteDecisionStore {
    // Atomic get-or-create by globally unique operation ID;
    // otherwise use a tenant-scoped composite key.
    ClientVersion getOrAssign(
            String logicalOperationId,
            java.util.function.Supplier<ClientVersion> proposal);
}
~~~

`getOrAssign` cần là **atomic**: hai worker xử lý cùng logical operation không được ghi hai route khác nhau. Khóa phải duy nhất toàn hệ thống; nếu operation ID chỉ duy nhất **trong một tenant**, phải dùng khóa tổng hợp `(tenantId, logicalOperationId)` để không vô tình dùng chung decision giữa hai tenants. Nếu có thể, record này nằm cùng transaction với operation state/idempotency context theo thiết kế hệ thống; kiểm tra transaction boundaries và uniqueness constraint.

Một in-memory map chỉ phù hợp unit tests và single-process demo; **không phải** persistent implementation cho cluster/job restart.

### 9.2. Router minh họa

~~~java
import java.util.Objects;
import java.util.function.Supplier;

public final class RoutingOrdersGateway implements OrdersGateway {
    private final OrdersGateway legacy;
    private final OrdersGateway candidate;
    private final Supplier<RolloutSettings> settings;
    private final RouteDecisionStore decisions;
    private final String rolloutSalt;

    public RoutingOrdersGateway(
            OrdersGateway legacy,
            OrdersGateway candidate,
            Supplier<RolloutSettings> settings,
            RouteDecisionStore decisions,
            String rolloutSalt) {

        this.legacy = Objects.requireNonNull(legacy);
        this.candidate = Objects.requireNonNull(candidate);
        this.settings = Objects.requireNonNull(settings);
        this.decisions = Objects.requireNonNull(decisions);
        this.rolloutSalt = Objects.requireNonNull(rolloutSalt);
    }

    @Override
    public OrderView findOrder(String orderId, CallContext ctx) {
        RolloutSettings snapshot = settings.get();
        ClientVersion route = choose(
                "find-order", ctx.tenantId(),
                snapshot.findOrderPercent(), snapshot);

        return target(route).findOrder(orderId, ctx);
    }

    @Override
    public OrderView createOrder(
            CreateOrderCommand command, CallContext ctx) {

        if (ctx.logicalOperationId() == null
                || ctx.logicalOperationId().isBlank()
                || ctx.idempotencyKey() == null
                || ctx.idempotencyKey().isBlank()) {
            throw new IllegalArgumentException(
                    "Stable operation ID and idempotency key required");
        }

        ClientVersion route = decisions.getOrAssign(
                ctx.logicalOperationId(),
                () -> {
                    RolloutSettings snapshot = settings.get();
                    return choose(
                            "create-order", ctx.tenantId(),
                            snapshot.createOrderPercent(), snapshot);
                });

        // Only one selected delegate receives this POST operation.
        return target(route).createOrder(command, ctx);
    }

    private ClientVersion choose(
            String operation,
            String tenant,
            int percentage,
            RolloutSettings snapshot) {

        if (snapshot.emergencyDisable()
                || !snapshot.globallyEnabled()) {
            return ClientVersion.LEGACY;
        }

        int bucket = StableCohort.bucket10k(
                tenant, operation, rolloutSalt);

        return StableCohort.candidate(percentage, bucket)
                ? ClientVersion.CANDIDATE
                : ClientVersion.LEGACY;
    }

    private OrdersGateway target(ClientVersion route) {
        return route == ClientVersion.CANDIDATE
                ? candidate : legacy;
    }
}
~~~

**Giới hạn rõ ràng của ví dụ:** Router cố định route cho POST qua decision store, nhưng không tự implement retry, deadline, persistence của idempotency key, auth, metrics hoặc circuit breaker. Các phần đó thuộc adapters/orchestrator và phải có tests. Với GET, route được chọn cho mỗi method invocation; nếu cả một **logical read** có nhiều retries ở tầng bên ngoài, cũng nên freeze route trước retry hoặc lưu context cùng invocation.

### 9.3. Test đổi flag khi operation đang chạy

Test critical:

- Trước POST chọn CANDIDATE.
- Record route CANDIDATE được lưu.
- Cập nhật flag xuống 0/emergency disable.
- Worker resume **cùng operation ID**.
- Assert `getOrAssign` trả CANDIDATE của operation cũ; **không** tạo request mới sang legacy.
- Operation **mới** sau kill switch → LEGACY.
- Nếu policy yêu cầu dừng mọi candidate traffic khẩn cấp vì lỗi bảo mật, phải có luồng quarantine/reconciliation riêng cho in-flight writes, không âm thầm đảo route.

## 10. Spring dependency injection và composition root

Một cấu hình Spring có thể cung cấp hai named adapters và router làm bean ứng dụng chính:

~~~java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Primary;

@Configuration
public class OrdersMigrationConfiguration {

    @Bean
    @Primary
    OrdersGateway ordersGateway(
            @Qualifier("legacyOrdersGateway") OrdersGateway legacy,
            @Qualifier("candidateOrdersGateway") OrdersGateway candidate,
            java.util.function.Supplier<RolloutSettings> settings,
            RouteDecisionStore decisionStore) {

        return new RoutingOrdersGateway(
                legacy, candidate, settings,
                decisionStore, "orders-migration-v1");
    }
}
~~~

Giả định hai beans `legacyOrdersGateway` và `candidateOrdersGateway`, Supplier settings và decision store được khai báo riêng. Trong Spring, injection của `Supplier<RolloutSettings>` không tự động có ở mọi cấu hình: cần cung cấp bean Supplier (hoặc thay bằng interface `RolloutSettingsProvider`) và đăng ký các dependency đúng.

Để tránh ambiguity/recursive injection:

- Gắn qualifiers rõ.
- Chỉ router là `@Primary` khi các consumers inject OrdersGateway.
- Không inject unqualified OrdersGateway vào chính factory tạo router.
- Không tự build HTTP client trong từng method.
- Để pool/connector có lifecycle managed và cleanup.
- Trong test có thể inject fake adapters mà không chạy network.

### 10.1. Feature flag provider

Giao diện thích hợp hơn Supplier trong production:

~~~java
public interface RolloutSettingsProvider {
    RolloutSettings current();
}
~~~

Provider có thể đọc atomic snapshot từ cấu hình đã xác minh, không nhất thiết gọi remote config service trên **mỗi** HTTP request. Cần:

- Safe default khi provider lỗi.
- Giới hạn stale config hoặc policy last-known-safe.
- Audit người thay flag/thời điểm/thay đổi.
- Cơ chế propagate cập nhật đến mọi replicas.
- Khả năng khôi phục flag sau restart.
- Test race giữa config update và route selection.

## 11. Lộ trình rollout theo phases

Không có tỷ lệ mặc định phù hợp mọi hệ thống. Một lộ trình **minh họa**:

**Phase 0:** Deploy dark (0% candidate).  
**Phase 1:** Synthetic/internal allowlist và smoke test qua luồng kiểm soát riêng, chưa route traffic đại trà.  
**Phase 2:** Canary nhỏ khoảng 1% GET traffic.  
**Phase 3:** 5% → 10% → 25% GET theo gates.  
**Phase 4:** 50% → 100% GET, tiếp tục theo dõi.  
**Phase 5:** POST với idempotency contract đã kiểm chứng; bắt đầu riêng, nhỏ hơn và giữ lâu hơn.  
**Phase 6:** Quiescence/retire legacy chỉ sau khi hết recovery window và rollback requirement.

Các phần trăm **không phải khuyến nghị cố định**. Với traffic thấp, 1% có thể chỉ cho vài requests/ngày, chưa đủ quan sát p99. Với một tenant lớn, 1% số tenants có thể tạo tải cao hơn dự tính. Tăng tỷ lệ cần căn cứ số **actual requests**, phân phối operation/tenant, thời gian quan sát và khả năng rollback.

### 11.1. Gate của mỗi pha

Trước khi chuyển pha phải có:

1. Đủ số request đại diện cho các paths/statuses cần quan sát.
2. Không có correctness/security regression nghiêm trọng.
3. Error category/timeout/retry/HTTP attempts trong khoảng cho phép.
4. Latency p95/p99 không vượt guardrail với sample phù hợp.
5. Pool/CPU/heap/GC không bị saturation.
6. Metrics, logs và traces đang hoạt động và phân biệt candidate/legacy.
7. Kill switch và rollback runbook vẫn khả dụng.
8. Owner/SRE/on-call xác nhận promotion theo change policy.

Dừng tại một pha là **kết quả bình thường** khi chưa đủ evidence. Không tăng % chỉ vì “đã tới ngày trong lịch”.

## 12. Preflight trước khi bật canary

### 12.1. Functional/contract parity

Kiểm tra cùng bộ fixtures trên legacy và candidate:

- URL/path/query/percent-encoding.
- Method và Accept/Content-Type.
- Authorization, correlation, tenant, idempotency headers.
- JSON field names, enum/date/timezone, null/unknown fields.
- Status 200/201/202/204, empty body/JSON null.
- 400/401/403/404/409/412/422/429/5xx mapping.
- Error response code/body và redaction.
- Redirect 301/302/303/307/308 theo policy.
- Content-Encoding gzip và max decoded size.
- Streaming, partial response và cancellation.
- Retry count, Retry-After và deadline.

### 12.2. Transport/integration parity

Dùng local HTTP/HTTPS test server, staging hoặc test proxy có kiểm soát để xác minh:

- DNS/proxy/CONNECT.
- TLS certificate trust, hostname verification, mTLS nếu có.
- HTTP/1.1 vs HTTP/2 negotiation.
- Connection reuse, pool pending, idle eviction.
- Connect timeout, response/read timeout và deadline.
- Connection reset, stale connection, truncated body.
- Streaming body close/release và cancellation.
- Gzip behavior có/không transparent decompression.
- Max concurrency, rate limiting và bulkhead.
- Thread/event-loop resource cleanup.

MockRestServiceServer phù hợp request contract của RestClient/RestTemplate, nhưng **không chứng minh TLS, pool, proxy hoặc socket timeout thật**. Với WebClient/JDK HttpClient cần hooks/HTTP loopback server phù hợp.

### 12.3. Operational readiness

- Dashboard so sánh old/new đã được tạo và kiểm tra dữ liệu.
- Alerts có owner và mức severity.
- Kill switch có quyền thao tác được giới hạn và kiểm thử.
- Runbook quay về legacy không yêu cầu build code mới.
- Autoscaling/pool capacity đủ khi cả hai engines cùng tồn tại.
- Audit/change record có liên kết commit, config revision và flag version.
- Rollback drill không làm mất in-flight operations.
- Hệ thống đối tác biết kế hoạch nếu tăng connection/QPS.
- Secret/token/TLS profile của candidate đã được xác minh.

## 13. Shadow testing: chỉ khi an toàn và có giá trị

Shadow có thể so sánh request behavior/response mapping mà chưa sử dụng candidate result trong business decision.

~~~mermaid
sequenceDiagram
    participant App
    participant Old as Legacy client
    participant New as Candidate client
    participant API as Partner
    App->>Old: GET /orders/A-101
    Old->>API: Real GET
    API-->>Old: 200 + JSON
    Old-->>App: Authoritative result
    opt Safe, sampled shadow read
        App-->>New: Independent shadow GET
        New->>API: Secondary GET
        API-->>New: 200 + JSON
        New-->>App: Compare only; never return to caller
    end
~~~

### 13.1. Shadow read vẫn có rủi ro

Một GET có thể là safe theo HTTP semantics nhưng vẫn:

- Tiêu tốn quota/rate limit.
- Ghi access logs hoặc cập nhật last-access counters/cache.
- Truy cập dữ liệu nhạy cảm, có nghĩa vụ privacy.
- Tạo thêm charge từ partner.
- Thay đổi hit rates/cache warming.
- Có side effects không đúng HTTP contract.

Vì thế cần **cho phép rõ** theo API contract, owner và egress/rate/privacy policy. Shadow traffic phải có cap riêng, timeout ngắn, không làm chậm response authoritative và có cơ chế disable.

### 13.2. Không shadow POST bằng cách gửi hai requests thật

Sai:

~~~java
// SAI: hai side-effect POST với một command.
OrderView result = legacy.createOrder(command, context);
candidate.createOrder(command, context); // Có thể tạo order thứ hai.
return result;
~~~

Dùng contract fixtures hoặc recorded replay trên sandbox/mock upstream cho POST. Nếu phải kiểm tra server-side idempotency, thực hiện trong môi trường có key/transaction semantics được partner chấp thuận, không thử “double-write” trên production.

### 13.3. So sánh kết quả đúng cách

Candidate/legacy GET results có thể khác vì dữ liệu thay đổi giữa hai requests. Khi so sánh:

- Dùng version/ETag/snapshot hoặc thời gian kiểm tra nếu API hỗ trợ.
- So sánh semantic fields quan trọng, không so raw JSON whitespace/order.
- Phân loại mismatch do eventual consistency vs codec/mapping.
- Không log toàn bộ PII để debug mismatch.
- Giới hạn comparator latency, exceptions và output retention.

## 14. Canary thực: cohort phải có chất lượng dữ liệu

Canary trả candidate result cho một phần traffic thật. Cần đo control và canary tương đồng về:

- Operation mix (GET vs POST).
- Payload size, content type và response distribution.
- Tenant tiers/regions.
- Token provider, proxy route, TLS topology.
- Request concurrency và time of day.
- Retry/status mix và upstream behavior.

Nếu canary chỉ gồm internal test tenants, p95 rất đẹp nhưng có thể không đại diện cho tenants có 10 MiB response hoặc rate-limited workflows.

### 14.1. Tỷ lệ cấu hình khác tỷ lệ thực

Ví dụ `candidatePercent=5` được tính trên tenant hash, nhưng 5% tenants có thể tạo 20% requests. Dashboard cần hiển thị:

- Configured cohort percent.
- Actual percentage of logical operations routed candidate.
- Actual percentage of physical HTTP attempts.
- Per-operation traffic split.
- Distribution theo response size, status, region hoặc tenant tier ở dạng aggregated/non-sensitive.

Không đưa raw tenant IDs vào metrics labels. Nếu cần audit một operation cụ thể, lưu protected operation record với route decision, không dùng high-cardinality tag.

### 14.2. Canary và random routing có nguy cơ nhiễu

Random routing per request có thể làm một tenant lúc dùng legacy, lúc candidate; lỗi inconsistent output bị che trong averages. Sticky cohort giúp so sánh ổn định, nhưng vẫn phải kiểm tra selection bias; có thể dùng controlled randomized cohorts đã cố định cho toàn thời gian thử nghiệm.

## 15. Đo đúng: logical operation khác HTTP attempt

Một operation GET có thể phát ba attempts do 503, còn một POST có thể gọi token endpoint rồi POST. Do đó cần đo riêng:

| Chỉ số | Ý nghĩa | Tránh nhầm |
| --- | --- | --- |
| Logical operations | Số business calls | Không bằng HTTP attempts |
| Physical HTTP attempts | Requests gửi qua client | Có thể gồm retries/redirects |
| Retry count | Attempts sau lần đầu | Không tính initial |
| Status distribution | Response codes per attempt | Không tự phản ánh final outcome |
| Final application outcome | Success/business rejection/unknown | Không giống last status |
| Operation latency | Từ caller bắt đầu đến terminal outcome | Có thể gồm backoff |
| Attempt latency | Một HTTP exchange | Không gồm toàn operation |
| Pool acquire wait | Chờ connection/stream slot | Không phải upstream latency |
| Response body bytes | Encoded/decoded theo boundary | Không mặc nhiên wire bytes |
| In-flight operations | Active logical calls | Không bằng connections |

### 15.1. Metrics tags gọn và an toàn

Đề xuất các **tên metric minh họa**:

~~~text
integration.operation.total{
    downstream="orders",
    operation="find-order",
    client_version="candidate",
    outcome="success"}

integration.operation.duration{
    downstream="orders",
    operation="find-order",
    client_version="candidate"}

integration.http.attempts.total{
    downstream="orders",
    operation="find-order",
    client_version="candidate",
    status_class="5xx"}

integration.retry.total{downstream,operation,client_version,reason}
integration.pool.acquire.duration{downstream,client_version}
integration.pool.pending{downstream,client_version}
integration.client.errors{downstream,operation,client_version,error_category}
~~~

Đây không phải tên mặc định của Micrometer/OpenTelemetry; nếu dự án đã có metric conventions, mở rộng tương thích và tránh double instrumentation. Tags phải low-cardinality: không có raw URL, order ID, idempotency key, token, email hoặc trace ID.

### 15.2. Không che lỗi trong phần trăm aggregate

Cùng error rate 1% có thể có hai tình huống rất khác:

- 1% GET 404 hợp lệ.
- 1% POST transport timeout sau khi side effect có thể đã commit.

Hãy phân loại:

- Transport connect/IO failures.
- Pool acquire timeout.
- TLS/proxy/auth errors.
- 429 throttled.
- 5xx upstream errors.
- JSON/codec/protocol errors.
- Business rejected/404 theo contract.
- Unknown outcome của side-effect operations.
- Cancel/deadline exceeded.
- Retries exhausted.

Một sự tăng nhỏ nhưng mới xuất hiện ở **wrong-order/duplicate-write** có thể yêu cầu dừng ngay dù latency và tổng 5xx đẹp.

**Điểm chốt phần chuẩn bị:** Phải có route ổn định, số đo theo operation và client version, rule dừng định trước và cơ chế xử lý in-flight writes trước khi tăng traffic candidate.

## 16. Thiết kế SLI/SLO và guardrails trước khi chuyển traffic

Không đợi có sự cố rồi mới nghĩ “số nào là xấu”. Mỗi lần tăng canary phải có tiêu chí được phê duyệt từ trước, chia thành:

- **Hard-stop correctness/security:** một lỗi có ảnh hưởng nghiêm trọng đã được xác nhận có thể yêu cầu rollback tức thì dù sample còn nhỏ.
- **Reliability guardrails:** timeout, error categories, retry amplification, unexpected HTTP attempts và queue saturation.
- **Performance guardrails:** p95/p99 logical operation latency, throughput, pool acquire, CPU, heap, GC.
- **Telemetry health:** thiếu metrics/traces làm mất khả năng giám sát → thường **hold**, không tự tăng %.
- **Business safety:** duplicate order, inconsistent order state, wrong tenant, wrong idempotency key.

### 16.1. Phân loại stop / hold / promote

| Tín hiệu | Hành động tham khảo | Vì sao |
| --- | --- | --- |
| Confirmed cross-tenant data exposure | Rollback ngay, kích hoạt incident process | Lỗi bảo mật nghiêm trọng |
| Confirmed duplicate write | Rollback, chặn write route, reconcile | Side effect không thể tự undo |
| Wrong Authorization audience/host | Rollback, kiểm tra secret exposure | Trust boundary bị sai |
| Confirmed JSON semantic corruption | Rollback, xác định phạm vi dữ liệu | Correctness không đạt |
| Candidate timeout rate tăng rõ so với control | Rollback hoặc giữ canary tùy policy | Reliability regression |
| Retry attempts/operation tăng đột ngột | Hold/rollback, kiểm tra nested retries | Traffic amplification |
| Pool pending/GC/CPU tăng đến ngưỡng nguy hiểm | Hold/rollback | Resource saturation |
| p95/p99 xấu nhưng sample nhỏ | Hold, thu thêm dữ liệu | Chưa đủ confidence |
| Candidate metrics mất/thiếu labels | Hold; có thể rollback nếu không còn quan sát | Không có evidence để promote |
| Tất cả guardrails đạt, đủ traffic và thời gian | Xem xét promote | Không đảm bảo auto-promote vô điều kiện |

Một hard-stop cần có khả năng rollback **nhanh hơn chu kỳ dashboard bình thường**. Phải có owner rõ, quyền thay flag, thông báo và cơ chế xác nhận traffic đã chuyển.

### 16.2. SLI định nghĩa chính xác

Ví dụ:

\[
\text{Logical success rate} =
\frac{\text{số operation thành công theo application contract}}
{\text{tổng operation đủ điều kiện trong cửa sổ}}
\]

\[
\text{Retry amplification} =
\frac{\text{số physical HTTP attempts tới business upstream}}
{\text{số logical operations tới business upstream}}
\]

\[
\text{Timeout rate} =
\frac{\text{số logical operations kết thúc timeout}}
{\text{tổng logical operations đủ điều kiện}}
\]

Các mẫu số phải đồng nhất theo operation, client version, time window và traffic eligibility. Nếu có token fetch, redirects hoặc pagination, quy định chúng có được tính trong numerator của retry amplification không. Tốt nhất có metric riêng cho business request attempts so với auxiliary HTTP calls.

### 16.3. Threshold minh họa, không phải giá trị mặc định

Một kế hoạch cụ thể có thể viết:

~~~yaml
rolloutGateExample:
  window: 30m
  operation: find-order
  minimumEligibleCandidateCalls: 2000
  criticalFailures:
    - confirmed-credential-leak
    - confirmed-cross-tenant-response
    - confirmed-duplicate-side-effect
  reliability:
    maxTimeoutAbsoluteIncreasePercentagePoints: 0.30
    maxUnexpectedAttemptIncreasePerOperation: 0.05
  performance:
    maxP95RelativeIncreasePercent: 15
    watchP99ButRequireSufficientSample: true
  telemetry:
    candidateMetricsPresent: true
    tracesSampledAndCorrelated: true
  actionIfInsufficientData: HOLD
~~~

Đây là **policy example** với số tùy chọn giả định. Không tự đưa vào production vì hệ thống có SLO, baseline, phân phối request và độ rủi ro khác nhau. Với payment/write operation, tolerance có thể phải thấp hơn nhiều.

## 17. So sánh canary với control sao cho không tự đánh lừa

### 17.1. Đừng so hai aggregate khác traffic mix

Ví dụ candidate xử lý 90% GET đơn giản, trong khi legacy xử lý phần lớn export lớn. Candidate p95 thấp hơn không chứng minh engine mới nhanh hơn. Ngược lại candidate có thể nhận toàn bộ tenants qua proxy chậm nên p95 xấu hơn không do HTTP client.

Cần phân tầng:

- Operation: find/create/list/export.
- Payload size buckets.
- Tenant tier/cohort, không tag tenant ID.
- Region/zone/proxy route.
- Cold vs reused connection nếu đo.
- 2xx/4xx/5xx distribution.
- Retry count và response encoding.
- Time window/time of day.

Nếu không đủ traffic cho mỗi subgroup, ghi rõ uncertainty thay vì tạo nhiều kết luận từ percentile nghèo mẫu.

### 17.2. Percentiles ở canary nhỏ rất dễ nhiễu

Giả sử 20.000 GET trong một khoảng, candidate 5% có khoảng 1.000 requests. Một p99 tính từ 1.000 samples chỉ đại diện vùng khoảng **10 observations chậm nhất**. Một spike đơn lẻ có thể làm p99 thay đổi mạnh.

Đừng dựa hoàn toàn vào một p99 trong một cửa sổ ngắn:

- Dùng nhiều cửa sổ đủ traffic và load patterns.
- Xem histogram distribution, p50/p95/p99 cùng error rate.
- Kiểm tra config và sample size ở từng operation.
- Đối chiếu candidate với control cùng thời điểm.
- Với dữ liệu thưa, dùng error/correctness tests và hold thay vì “p99 đạt”.
- Tránh kết luận thống kê từ các requests có tương quan mạnh (cùng tenant/server incident).

### 17.3. Absolute change vs relative change

Nếu timeout rate tăng từ 0.1% lên 0.2%:

- Absolute increase: **0.1 điểm phần trăm**.
- Relative increase: **100%**.

Hai chỉ số trả lời câu hỏi khác nhau. Policy phải nói rõ dùng absolute, relative hay cả hai. Khi baseline gần zero, relative ratio dễ bùng nổ và khó ra quyết định.

### 17.4. Cùng lúc có upstream incident

Nếu cả candidate và legacy cùng tăng 503 do upstream outage, rollback candidate có thể không giải quyết vấn đề. Tuy nhiên, nếu candidate phát nhiều retries hơn hoặc tự kích hoạt double POST, vẫn phải dừng phần regression riêng.

Guardrail should compare:

- Candidate và control trong cùng window.
- Traffic volume và operation mix.
- Upstream status/latency, network/proxy events.
- Physical attempts per logical call.
- Engine-specific pool pending/connection errors.

## 18. Triển khai dashboard và tracing parity

### 18.1. Dashboard tối thiểu

Một bảng giám sát nên có:

| Panel | Series cần có |
| --- | --- |
| Traffic split | Logical operations legacy/candidate theo operation |
| Final outcome | Success, business failure, unknown, timeout |
| HTTP status | 2xx/4xx/429/5xx per attempt |
| Errors | TLS, DNS, connect, read, pool timeout, decode |
| Latency | Logical p50/p95/p99, attempt p95/p99 |
| Retry | Retries/operation, backoff duration, exhausted |
| Pool | Active/idle/pending/acquire wait, connection creation |
| Resources | CPU, heap, GC pause, thread/event-loop |
| Body | Raw/encoded/decoded size buckets nếu instrument được |
| Auth/security | 401/403, token refresh, rejected destinations |
| Deployment/flags | Version, flag revision, percent history |

### 18.2. Correlation và tracing

Với một logical operation:

- Parent span mô tả operation.
- Mỗi HTTP attempt có child span/event khi instrumentation cho phép.
- Route decision là attribute low-cardinality như client_version.
- Retry reason và attempt index giúp debug.
- Không dùng operation ID/idempotency key làm metric labels.
- Traces/logs có thể mang protected correlation identifier theo policy dữ liệu.
- Sampling phải đủ để có evidence của lỗi mà không log raw bodies.

### 18.3. Tránh double instrumentation

Khi candidate bật Micrometer Observation auto-instrumentation và ứng dụng vẫn wrap thủ công:

- Một request có thể sinh hai spans.
- Counter có thể tăng hai lần.
- Operation latency bị đo ở boundaries khác nhau.
- Error status mapping có thể bị ghi khác.

Trước rollout, test metrics/tracing parity với local HTTP server và verify số events/meter tags hợp lý. Không so đơn giản metric tên giống nhau nếu semantic boundary đã thay.

### 18.4. Logs phục vụ rollback

Log có cấu trúc, có giới hạn:

~~~text
timestamp
downstream=orders
operation=create-order
client_version=candidate
rollout_revision=r42
outcome=unknown
http_attempts=2
error_category=transport_timeout
duration_ms=...
correlation_ref=<redacted-safe-ref>
~~~

Đây là schema minh họa; không đưa raw key, token, customer ID, body hoặc query secrets vào log. Khi rollback, cần có thể biết **nhóm operations nào đã vào candidate**, nhưng dữ liệu định danh chi tiết phải được bảo vệ trong audit store phù hợp.

## 19. Release controller: state machine của rollout

Một automation/control plane có thể dùng các states:

~~~mermaid
stateDiagram-v2
    [*] --> DISABLED
    DISABLED --> DARK_DEPLOYED: Deploy candidate, 0%
    DARK_DEPLOYED --> TESTING: Contract/integration smoke
    TESTING --> CANARY: Preflight PASS
    CANARY --> HOLD: Data insufficient / suspicious
    HOLD --> CANARY: Evidence resolved
    CANARY --> RAMPING: Gates PASS
    RAMPING --> HOLD: Any soft failure
    RAMPING --> FULL: Gates PASS at all stages
    CANARY --> ROLLBACK: Hard stop / guardrail breach
    RAMPING --> ROLLBACK: Hard stop / guardrail breach
    FULL --> ROLLBACK: Regression within rollback window
    ROLLBACK --> VERIFY_OLD: Flag 0% for new traffic
    VERIFY_OLD --> RECOVER: In-flight review + reconciliation
    RECOVER --> DISABLED: Stable, incident closed
~~~

**Không cần tự động promote hoàn toàn** nếu đội vận hành chưa đủ dữ liệu hoặc chưa có thử nghiệm thực tế về kill switch. Automation có thể tự dừng/rollback theo hard-stop rõ nhưng promotion nên phụ thuộc change policy và business risk.

### 19.1. Một gate evaluator minh họa

~~~java
public record CanaryWindow(
        long operations,
        long timeouts,
        long serverFailures,
        long httpAttempts,
        double p95Millis,
        boolean telemetryComplete) {

    public CanaryWindow {
        if (operations < 0 || timeouts < 0
                || serverFailures < 0 || httpAttempts < 0
                || !Double.isFinite(p95Millis)
                || p95Millis < 0) {
            throw new IllegalArgumentException("Invalid metrics window");
        }
    }

    double timeoutRate() {
        return operations == 0
                ? 0.0 : (double) timeouts / operations;
    }

    double attemptsPerOperation() {
        return operations == 0
                ? 0.0 : (double) httpAttempts / operations;
    }
}

public enum GateAction {
    HOLD, PROMOTE, ROLLBACK
}

public final class CanaryGate {
    // Chỉ là policy demo; thresholds phải do hệ thống định nghĩa.
    public GateAction evaluate(
            CanaryWindow candidate,
            CanaryWindow control,
            boolean confirmedCriticalFailure) {

        if (confirmedCriticalFailure) {
            return GateAction.ROLLBACK;
        }
        if (!candidate.telemetryComplete()
                || !control.telemetryComplete()
                || candidate.operations() < 2_000
                || control.operations() < 2_000) {
            return GateAction.HOLD;
        }

        double timeoutDelta =
                candidate.timeoutRate() - control.timeoutRate();

        if (timeoutDelta > 0.003) { // +0.3 percentage points.
            return GateAction.ROLLBACK;
        }

        double attemptsDelta =
                candidate.attemptsPerOperation()
                        - control.attemptsPerOperation();

        if (attemptsDelta > 0.05) {
            return GateAction.HOLD;
        }

        if (candidate.p95Millis()
                > control.p95Millis() * 1.15) {
            return GateAction.HOLD;
        }

        return GateAction.PROMOTE;
    }
}
~~~

Các record/class public phải đặt ở files Java riêng khi triển khai. Đây là **minh họa cách mã hóa gate**, không phải policy production. Nó chưa làm thống kê confidence interval, chưa phân tầng traffic, chưa kiểm tra business correctness, chưa dùng serverFailure rate, chưa xét absolute SLO hoặc time windows. Đừng đưa vào production chỉ vì compile.

### 19.2. Gate tests quan trọng

- Confirmed critical failure → ROLLBACK ngay.
- Candidate thiếu metrics → HOLD.
- Candidate/control thiếu samples → HOLD.
- Timeout regression vượt ngưỡng → ROLLBACK.
- Retry amplification vượt ngưỡng → HOLD.
- p95 regression vượt ngưỡng → HOLD.
- Mọi gates đạt → eligible to PROMOTE, nhưng vẫn cần operator approval nếu change policy yêu cầu.
- Candidate traffic có selection bias → HOLD dù score nhìn tốt.

## 20. Rollback triggers và mức độ ưu tiên

### 20.1. Triggers không chờ thêm dữ liệu

Rollback ngay/incident khi xác minh:

- Authorization/cookie leak sang origin sai.
- TLS hostname verification vô hiệu hóa.
- Cross-tenant data exposure.
- Candidate làm sai mapping số tiền/trạng thái order.
- Side-effect POST trùng hoặc thiếu idempotency key.
- Schema conversion làm hỏng dữ liệu nghiệp vụ.
- Deadlock/resource leak nghiêm trọng, đe dọa availability.
- Candidate tạo call amplification tới mức ảnh hưởng upstream quota.

Không chờ “đủ 2.000 samples” khi lỗi correctness/security nghiêm trọng đã được xác minh.

### 20.2. Triggers cần nhiều cửa sổ

- p95/p99 regression chưa rõ significance.
- CPU/GC tăng nhưng chưa saturation.
- Số lỗi 503 tăng cùng lúc ở control.
- Metrics có drift nhỏ do instrumentation khác.
- Candidate có ít traffic.
- Một tenant đặc biệt có payload lớn không đại diện.

Giữ canary hoặc giảm % trong lúc điều tra. Đừng auto-promote khi hệ thống không còn khả năng quan sát.

## 21. Runbook rollback: trước, trong và sau

**Runbook phải được viết và diễn tập trước rollout.** Đây là quy trình mẫu, không phải lệnh chạy trên một hệ thống cụ thể.

### 21.1. Trước sự cố

Chuẩn bị:

- Owner chính, người dự phòng, on-call và escalation path.
- Feature flag identifier theo operation/downstream.
- Cách đặt candidate share về 0 và bật emergency kill switch.
- Quyền truy cập dashboard/log/trace/config audit.
- Cách xác nhận cập nhật đến tất cả replicas.
- Dữ liệu operation ID, client version, idempotency/reconciliation trong store được bảo vệ.
- Giới hạn số operations đang in-flight.
- Legacy transport resource vẫn sẵn sàng, pool đủ phục vụ 100% new traffic.
- Phương án rollback code/deployment nếu flag không đủ.
- External partner/support contact khi có side-effect discrepancy.
- Thời gian/điều kiện tối đa giữ legacy available.

### 21.2. Khi phát hiện regression

1. **Đánh dấu incident và đóng băng promotion.** Không tăng thêm percentage.
2. **Dừng routing mới sang candidate** bằng kill switch hoặc đặt percentage=0.
3. **Ghi audit**: rollout revision, thời điểm, operator, lý do, affected operations.
4. **Xác minh actual traffic**: logical operations newly routed candidate giảm về 0 sau propagation window; không chỉ nhìn config UI.
5. **Không hủy mù quáng in-flight POST**: phân loại đã gửi/đang chờ/outcome unknown.
6. **Giữ hoặc drain resources an toàn**: tránh close candidate pool khi còn active response streams.
7. **Quan sát legacy capacity**: pending pool, max connections, error/latency sau khi quay traffic.
8. **So sánh metrics sau rollback**: các guardrails có trở về baseline?
9. **Reconcile business side effects**: đánh dấu UNKNOWN_OUTCOME, gọi status lookup bằng operation key nếu contract cho phép.
10. **Thông báo incident update** với phạm vi ảnh hưởng, next actions, risk và owners.

### 21.3. Sau khi hệ thống ổn định

- Xác định root cause và reproducible test.
- Chụp config/version/telemetry đã redacted.
- Lập danh sách operations cần đối soát (theo protected audit store, không export PII tùy tiện).
- Xác nhận không có duplicate writes, missing writes hoặc data corruption.
- Tạo regression test trước đợt rollout tiếp theo.
- Điều chỉnh gates/feature flags/runbook nếu cần.
- Không xóa legacy adapter hoặc persistent decision records khi còn unresolved operations.
- Chỉ resume canary khi đã có change approval mới và evidence.

### 21.4. Verify không đồng nghĩa config đã update

Một lệnh “candidatePercent=0” được lưu không đảm bảo mọi instance lập tức nhận:

- Có cache/TTL của feature-flag provider.
- Có in-flight requests đã chọn candidate.
- Có job retries/resumes với persisted candidate route.
- Có event-loop stream đang giữ connection.
- Có service instances không nhận config do partition.

Hãy đo **new route decisions** và **actual wire attempts** sau propagation window; xác định rõ những candidate calls hợp lệ do in-flight recovery.

## 22. Rollback của POST và in-flight operations

### 22.1. Ba trạng thái cần phân biệt

| Trạng thái | Ý nghĩa | Hành động phù hợp |
| --- | --- | --- |
| Chưa gửi request | Có thể định tuyến operation mới sang legacy | Không có remote side effect |
| Đang gửi / response chưa đủ | Kết quả chưa chắc chắn | Giữ context, chờ deadline/reconcile |
| Đã nhận 2xx/accepted | Server đã xác nhận outcome theo contract | Không gửi tạo lần nữa |
| Received business rejection | Operation bị từ chối | Không tự retry như transient |
| Connection reset sau khi gửi POST | Có thể đã commit | UNKNOWN_OUTCOME, reconcile |

### 22.2. Không fallback new → old khi POST outcome unknown

~~~java
// SAI nếu candidate POST có thể đã được partner commit.
try {
    return candidate.createOrder(command, context);
} catch (RuntimeException timeoutOrFailure) {
    return legacy.createOrder(command, context);
}
~~~

Cách này có thể tạo một resource hai lần, đặc biệt nếu legacy và candidate không dùng cùng idempotency key hoặc request body canonicalization khác.

Nếu provider **thật sự hỗ trợ** idempotency và cả hai adapters cùng giữ key/body/audience, có thể cân nhắc safe replay nhưng phải có policy và test chặt. Default bảo thủ hơn là:

- Không auto-fallback side-effect call sau ambiguous failure.
- Lưu operation state `UNKNOWN_OUTCOME`.
- Reconcile bằng partner status/idempotency lookup nếu có.
- Chỉ phát lại với same key khi server contract và total deadline cho phép.
- Nếu không thể xác định, đưa vào manual review/compensating workflow có audit.

### 22.3. Rollback flag không rollback dữ liệu

Nếu candidate đã gửi một DELETE hoặc create order, đổi route về legacy **không undo** operation đó. Nếu candidate ghi schema mới mà legacy không đọc được, traffic rollback còn có thể phá consistency. Vì vậy kiểm tra **backward compatibility của dữ liệu và protocol** trước migration write path; có thể cần expand/contract rollout ở phía provider, versioned DTO hoặc read compatibility trước khi đổi writer.

### 22.4. Long-lived stream/async jobs

Với WebClient/streaming uploads:

- Một stream có thể còn chạy lâu sau khi flag về 0.
- Close connector/pool ngay có thể gây body truncation.
- Cancellation không bảo đảm side effect phía server dừng.
- Cần quiesce/drain có deadline riêng và kiểm tra resource leak.
- Message redelivery/job resume phải dùng persisted route/idempotency context hoặc controlled reconciliation.

## 23. Fallback cho GET cũng có điều kiện

GET thường safe/idempotent, nên fallback từ candidate sang legacy **có thể** chấp nhận nếu:

- Operation thật sự read-only theo upstream contract.
- Chưa vượt total deadline.
- Retry/fallback budget tổng có giới hạn.
- Cùng auth audience, tenant và destination hợp lệ.
- Không che dữ liệu sai bằng cách im lặng fallback.
- Candidate lỗi được đếm và cảnh báo dù legacy trả thành công.

Nếu candidate bị JSON schema mismatch, fallback giúp user nhận được dữ liệu nhưng cũng có thể che regression khỏi dashboard chỉ theo final success. Metrics phải ghi candidate attempt failure và final outcome riêng.

### 23.1. Bounded read fallback

Một thiết kế minh họa (không phải policy mặc định):

~~~java
OrderView getWithFallback(
        String id,
        CallContext ctx,
        java.time.Duration remainingBudget) {

    if (remainingBudget.isZero()
            || remainingBudget.isNegative()) {
        throw new IllegalStateException("Deadline exhausted");
    }

    try {
        return candidate.findOrder(id, ctx);
    } catch (PartnerTransientException ex) {
        // Chỉ fallback khi remaining deadline còn đủ,
        // request là read-only và cùng trust boundary.
        metrics.recordCandidateFailure("transient");
        return legacy.findOrder(id, ctx);
    }
}
~~~

`PartnerTransientException` và `metrics` là abstractions cần định nghĩa trong dự án. Đây là fragment để minh họa error taxonomy; production phải truyền remaining deadline thật xuống cả hai clients, tránh hai full request timeouts nối tiếp, không fallback auth/security/protocol violations tự động.

## 24. Kiểm thử router và kill switch bằng fake adapters

Trước khi mở network canary, chứng minh route logic chỉ gọi **một adapter** cho một invocation.

### 24.1. In-memory decision store chỉ dùng cho test

~~~java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.function.Supplier;

public final class TestRouteDecisionStore
        implements RouteDecisionStore {

    private final ConcurrentMap<String, ClientVersion> routes =
            new ConcurrentHashMap<>();

    @Override
    public ClientVersion getOrAssign(
            String operationId,
            Supplier<ClientVersion> proposal) {

        return routes.computeIfAbsent(
                operationId, ignored -> proposal.get());
    }
}
~~~

`ConcurrentHashMap.computeIfAbsent` giúp atomically choose trong **một JVM**. Nó không lưu bền sau restart và không đồng bộ giữa replicas; không dùng làm production decision store.

### 24.2. Fake gateway có counters

~~~java
import java.util.concurrent.atomic.AtomicInteger;

public final class CountingOrdersGateway implements OrdersGateway {
    public final AtomicInteger finds = new AtomicInteger();
    public final AtomicInteger creates = new AtomicInteger();
    private final String version;

    public CountingOrdersGateway(String version) {
        this.version = version;
    }

    @Override
    public OrderView findOrder(String id, CallContext ctx) {
        finds.incrementAndGet();
        return new OrderView(id, version);
    }

    @Override
    public OrderView createOrder(
            CreateOrderCommand cmd, CallContext ctx) {
        creates.incrementAndGet();
        return new OrderView(ctx.logicalOperationId(), version);
    }
}
~~~

### 24.3. JUnit: rollback chỉ ảnh hưởng operation mới

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;

class RoutingOrdersGatewayTest {

    @Test
    void killSwitchAffectsNewPostButKeepsPersistedRoute() {
        CountingOrdersGateway legacy =
                new CountingOrdersGateway("legacy");
        CountingOrdersGateway candidate =
                new CountingOrdersGateway("candidate");

        AtomicReference<RolloutSettings> flags =
                new AtomicReference<>(
                        new RolloutSettings(100, 100, true, false));

        RoutingOrdersGateway router = new RoutingOrdersGateway(
                legacy,
                candidate,
                flags::get,
                new TestRouteDecisionStore(),
                "fixed-salt");

        CreateOrderCommand command =
                new CreateOrderCommand("C-7", 12000);

        CallContext oldOperation =
                new CallContext("tenant-A", "op-1", "idem-1");

        OrderView initial = router.createOrder(
                command, oldOperation);

        assertEquals("candidate", initial.status());

        // Operator rolls back traffic for NEW operations.
        flags.set(new RolloutSettings(0, 0, true, true));

        // Simulate resume/retry of already assigned operation
        // without real HTTP side effects (fake gateway only).
        OrderView resumed = router.createOrder(
                command, oldOperation);

        assertEquals("candidate", resumed.status());

        CallContext newOperation =
                new CallContext("tenant-A", "op-2", "idem-2");

        OrderView newResult = router.createOrder(
                command, newOperation);

        assertEquals("legacy", newResult.status());
        assertEquals(2, candidate.creates.get());
        assertEquals(1, legacy.creates.get());
    }

    @Test
    void disabledFlagRoutesReadsToLegacy() {
        CountingOrdersGateway legacy =
                new CountingOrdersGateway("legacy");
        CountingOrdersGateway candidate =
                new CountingOrdersGateway("candidate");

        RoutingOrdersGateway router = new RoutingOrdersGateway(
                legacy, candidate,
                () -> new RolloutSettings(100, 100, false, false),
                new TestRouteDecisionStore(),
                "fixed-salt");

        OrderView result = router.findOrder(
                "A-101",
                new CallContext("tenant-A", "read-1", ""));

        assertEquals("legacy", result.status());
        assertEquals(1, legacy.finds.get());
        assertEquals(0, candidate.finds.get());
    }
}
~~~

Test dùng fake adapters nên không có remote side effects. Trong ứng dụng thật, **resuming một POST** phải dùng idempotency/reconciliation protocol; route persistence không tự bảo đảm command không bị thực thi hai lần.

### 24.4. Những tests phải bổ sung

- 0% candidate: toàn bộ new operations đi legacy.
- 100% candidate: toàn bộ eligible new operations đi candidate.
- 1%/5%: deterministic bucket and monotonic cohort assignment.
- Cùng tenant, operation → cùng route khi config không đổi.
- Emergency disable ưu tiên hơn percentage.
- Flag provider lỗi → fail-safe behavior theo design.
- Hai threads cùng operation ID → một atomic stored decision.
- Two replicas/restart → route persisted đúng, không reset in-memory.
- Feature flag update trong lúc operation đang chạy → route không đổi.
- Không ghi raw tenant/key vào metrics.
- Sticky cohort không ảnh hưởng authorization/scope.
- Kill switch có thể thao tác và hiệu lực quan sát được.

## 25. HTTP characterization và wire tests trước rollout

Fake router tests không xác minh HTTP behavior. Với hai adapters phải có contract tests theo **đúng transport**.

### 25.1. Tests chung cho cả hai implementations

| Case | Legacy expectation | Candidate expectation |
| --- | --- | --- |
| GET 200 JSON | Same domain result | Same domain result |
| GET 404 | Same not-found mapping | Same |
| POST 201 | Same order result | Same |
| POST 409/422 | Business error | Same |
| HTTP 429 Retry-After | Parsed and bounded | Same |
| HTTP 503 GET retries | Same attempts/deadline | Same |
| HTTP 503 POST | Same idempotency safety | Same |
| Malformed JSON | Protocol error | Same |
| Redirect cross-host | No credential leak | Same |
| Timeout after POST body | UNKNOWN_OUTCOME | Same |
| Identity/gzip | Same decoded result | Same |
| Connection reset | Same safe error taxonomy | Same |
| Empty body/204 | Same contract | Same |
| Cancellation | No extra retry | Same |
| Pool limit/concurrency | Within allowed budget | Within allowed budget |

### 25.2. Ví dụ MockWebServer: hai clients, một response contract

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestTemplate;

class MigrationHttpParityTest {

    @Test
    void legacyAndCandidateDecodeSameResult() throws Exception {
        MockWebServer upstream = new MockWebServer();
        upstream.start();

        try {
            String body = """
                    {"id":"A-101","status":"PAID"}
                    """;

            upstream.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .addHeader("Content-Type", "application/json")
                    .setBody(body));

            upstream.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .addHeader("Content-Type", "application/json")
                    .setBody(body));

            String base = upstream.url("/").toString();

            RestTemplate oldClient = new RestTemplate();
            RestClient newClient = RestClient.builder()
                    .baseUrl(base)
                    .build();

            OrderView oldResult = oldClient.getForObject(
                    base + "v1/orders/A-101", OrderView.class);

            OrderView newResult = newClient.get()
                    .uri("/v1/orders/{id}", "A-101")
                    .accept(MediaType.APPLICATION_JSON)
                    .retrieve()
                    .body(OrderView.class);

            assertEquals(oldResult, newResult);
            assertEquals(2, upstream.getRequestCount());

            RecordedRequest oldWire =
                    upstream.takeRequest(1, TimeUnit.SECONDS);
            RecordedRequest newWire =
                    upstream.takeRequest(1, TimeUnit.SECONDS);

            assertNotNull(oldWire);
            assertNotNull(newWire);
            assertEquals("GET", oldWire.getMethod());
            assertEquals("GET", newWire.getMethod());
            assertEquals(oldWire.getPath(), newWire.getPath());

        } finally {
            upstream.shutdown();
        }
    }
}
~~~

Ví dụ này xác minh basic decoding/method/path qua HTTP socket loopback. Trong thực tế phải dùng **actual configured beans/request factories**, không chỉ `new RestTemplate()` và default RestClient, nếu muốn chứng minh production config. Thêm auth/headers/redirect/timeout/TLS/observable spans theo migration contract. Test trên không chứng minh connection pool, TLS hoặc side-effect idempotency.

### 25.3. Retry amplification test

Nếu decorator dự định tối đa 3 GET attempts:

1. MockWebServer trả 503, 503, 200.
2. Gửi **một logical GET**.
3. Assert đúng một final success.
4. Assert `getRequestCount() == 3` nếu wire policy không cho phép retries ẩn.
5. Assert request paths/methods/auth đúng.
6. Assert retry delay/deadline theo injected clock/scheduler.
7. Kiểm tra không có transparent transport retries riêng làm count lớn hơn.

Với POST, test failover/retry phải có idempotency contract và **không dùng production partner** để thử double side effects.

## 26. Quản lý đồng thời hai transport engines

Chạy legacy và candidate đồng thời có thể **tăng tổng tài nguyên**, ngay cả khi candidate chỉ 1%.

### 26.1. Capacity cần tính

- Legacy pool phải chịu được full traffic khi rollback.
- Candidate pool cần đủ resources cho cohort nhưng có cap rõ.
- Tổng max connections (old + new) không vượt quota partner.
- Số event loops/worker threads không vượt CPU/memory budget.
- TLS handshakes tăng khi candidate mới cold.
- Proxy max concurrent connections có thể bị chạm.
- Rate limiter có thể phải chia quota qua hai adapters và nhiều replicas.
- Shadow traffic phải tính vào upstream quota nếu có.

### 26.2. Tách pool theo downstream

Một pool mới dùng chung Orders, Payments, Catalog có thể khiến Catalog stream dài chiếm hết resources và làm Orders timeout. Nếu legacy đã cô lập pool theo downstream, candidate nên giữ isolation tương đương trừ khi có bằng chứng khác.

### 26.3. Rollback khi legacy pool đã idle

Nếu 100% traffic đã chuyển candidate lâu, legacy connections có thể bị evict/cold. Trước khi giữ khả năng rollback:

- Legacy bean vẫn tồn tại và configured trust/proxy hợp lệ.
- Có thể khởi tạo connection an toàn khi quay traffic.
- Pool acquire và TLS handshake headroom đủ.
- Không đặt legacy capacity về 0 trước khi kết thúc rollback window.
- Không dùng health checks với side-effect POST để giữ pool ấm.

## 27. Chuyển blocking sang reactive: rollout khác hẳn

RestTemplate/RestClient blocking → WebClient reactive có thể thay:

- Thread-per-call vs event-loop.
- Return value vs Mono/Flux.
- Cancellation semantics.
- Backpressure.
- Codec/DataBuffer memory.
- Pool/stream concurrency.
- Tracing context propagation.
- Retry subscription semantics.
- Error mapping.
- Response body lifetime.

Nếu application port vẫn blocking nhưng adapter mới gọi WebClient `.block()`, cần xác định thread nào đang block. **Không block Reactor Netty event-loop**, không tăng boundedElastic workers không giới hạn và không coi cancellation là rollback của remote POST.

### 27.1. Reactive migration gates bổ sung

- Event-loop utilization và blocked-thread detection.
- Pending connection/stream queue.
- Buffer allocation/discard/release.
- Codec max in-memory.
- Flux consumer backpressure.
- Cancel active request không leak.
- Time to first item và total stream completion.
- Exception vs reactive error channel parity.
- Context propagation qua scheduler switches.

### 27.2. Long-lived streams khi flag về 0

Cần xác định stream đang chạy theo client nào, drain policy, max stream duration và shutdown deadline. Không đóng candidate connector ngay khi flag đổi khiến stream bị cắt giữa chừng; nếu có security critical incident, dùng controlled termination và reconcile incomplete data.

## 28. Security và compliance khi progressive rollout

Feature flags và shadow có thể đưa dữ liệu tới code path mới, do đó cần kiểm tra:

- Cùng truststore/hostname verification/mTLS.
- Authorization token đúng audience/scope/tenant.
- Không forward token/cookies qua cross-origin redirect.
- Candidate không log raw request/response hoặc trace baggage nhạy cảm.
- Sample shadow chỉ đọc dữ liệu được phép, có retention.
- Candidate traffic không vượt egress allowlist.
- Same TLS/proxy security posture; không trust-all certificate để “fix canary”.
- Audit ai điều chỉnh percentage hoặc kill switch.
- Không dùng customer/order IDs làm telemetry labels.
- Cấu hình flag không thể bị thay bởi external user input.
- Test error-body redaction khi 401/403/5xx trả stack traces hoặc PII.
- Bảo vệ idempotency key và operation recovery records.

Một lỗi security được xác nhận cần dừng candidate ngay, không chờ một số liệu latency đủ đẹp.

## 29. Failure injection matrix

Để chuẩn bị rollback, mô phỏng lỗi trước rollout:

| Failure injection | Kỳ vọng |
| --- | --- |
| Candidate HTTP 503 GET | Bounded retry hoặc typed error |
| Candidate HTTP 429 Retry-After dài | Tôn trọng delay/deadline |
| Candidate connection refused | No infinite retry |
| Candidate TLS trust failure | Fail, không fallback unsafe |
| Candidate proxy authentication error | Error category rõ |
| Candidate malformed JSON 200 | Protocol error, không silent success |
| Candidate 404 mismatch | Contract test FAIL |
| Candidate duplicate POST response lost | UNKNOWN_OUTCOME + same-key recovery |
| Flag provider unavailable | Fail-safe route policy |
| Flag update propagation chậm | Metrics thấy mixed route decisions |
| Concurrent same operation ID | One persistent route assignment |
| Candidate pool pending tăng | Gate HOLD/ROLLBACK |
| Candidate missing metrics/traces | Gate HOLD |
| Runtime rollback giữa stream | Controlled drain/cancel |
| Legacy pool cold | Capacity/handshake test |
| Upstream outage ảnh hưởng cả hai | Không quy sai toàn lỗi cho candidate |
| Metrics backend outage | Không auto-promote khi blind |
| Token rotation giữa canary | Retry/auth semantics không rò credential |
| Config revision conflict | Audit + last-known-safe policy |

Các tests có thể dùng MockRestServiceServer cho RestClient request contract và MockWebServer/WireMock cho network behaviors. Production incident drill cần môi trường kiểm soát, tránh làm mất dữ liệu thật.

## 30. Một ví dụ đọc dashboard trong rollout

Giả sử một cửa sổ có **20.000 logical GET operations**, candidate đang phục vụ **5% traffic thực**, tương đương khoảng 1.000 calls. Số liệu giả định:

| Metric | Legacy (19.000) | Candidate (1.000) |
| --- | ---: | ---: |
| Final success rate | 99.7% | 99.6% |
| Timeout rate | 0.10% | 0.20% |
| Retry attempts per operation | 0.06 | 0.11 |
| p95 latency | 190 ms | 225 ms |
| p99 latency | 480 ms | 700 ms |
| Pool pending p95 | 2 ms | 27 ms |

Đây là **bộ số giả định**, không phải kết quả chạy thực.

Nhận xét hợp lý:

- Candidate p95 cao hơn khoảng **18.4%** so với legacy (225/190−1).
- Timeout tăng **0.1 điểm phần trăm**, tương ứng gấp đôi tương đối nhưng số events còn ít.
- Retry attempts per operation tăng, có thể do retry policy hoặc upstream cohort mix.
- Pool pending tăng đáng kể; cần kiểm tra pool config/connection reuse.
- Candidate p99 ở 1.000 samples có thể dao động mạnh; chưa nên kết luận chỉ từ một cửa sổ.
- Nếu gate p95 relative limit 15%, nên **HOLD** hoặc rollback tùy policy, điều tra pool trước khi promote.

**Không thể kết luận chắc rằng candidate chậm hơn vì HTTP engine** nếu cohort có requests lớn hơn hoặc proxy path khác. Cần kiểm tra payload size, regions, upstream statuses và time windows.

### 30.1. Nếu có confirmed duplicate order

Cho dù p95 candidate là 150 ms và error rate gần 0%, một lỗi duplicate-write được xác nhận yêu cầu **rollback write cohort và reconcile**. Correctness hard-stop không được gộp vào điểm tổng hợp hiệu năng.

## 31. Gỡ legacy sau khi full rollout: đừng xóa quá sớm

100% candidate traffic không đồng nghĩa có thể xóa legacy ngay.

### 31.1. Exit criteria cho rollback window

Trước khi retire:

- 100% candidate operations đủ lâu theo traffic/seasonality.
- Không còn unknown outcomes đang chờ từ legacy/candidate.
- Không còn scheduled jobs sẽ resume với persisted LEGACY route.
- Long-lived responses/uploads đã drain.
- Không còn trusted production fallback cần legacy.
- Dashboard/alerts về candidate đã thay thế coverage cũ.
- Capacity và resilience đã đo qua peak traffic.
- Security/audit records không phụ thuộc code cũ.
- Rollback dependency window đã đóng theo change policy.
- Old connection pool/threads/clients được đóng theo lifecycle.

### 31.2. Cleanup không làm mất bằng chứng

Xóa code legacy khác với xóa audit/recovery records. Giữ tài liệu decisions, rollout revision history, postmortem và sanitized contract evidence theo retention policy. Nếu operation record chứa route version, migration schema của nó phải được quản lý, không xóa field khi jobs còn có thể resume.

### 31.3. Reverse migration thực tế

Nếu sau khi xóa legacy mới phát hiện bug, rollback có thể phải là **redeploy** một version cũ, không còn kill switch. Vì vậy thời điểm retire legacy phải dựa trên rollback horizon và risk, không chỉ mong muốn giảm code duplication.

## 32. Template rollout plan có thể dùng trong change review

~~~yaml
migrationPlanExample:
  downstream: orders-partner
  businessOwner: orders-team
  operationalOwner: on-call-team
  operation: find-order
  legacyAdapter: legacy-orders
  candidateAdapter: restclient-orders
  rolloutMechanism:
    type: stable-tenant-cohort
    saltVersion: orders-migration-v1
    safeDefault: LEGACY
    killSwitch: orders-candidate-disable
    initialPercent: 0
  prerequisites:
    characterizationTests: PASS
    httpsProxyTlsTests: PASS
    codecAndErrorContractTests: PASS
    metricsTraceParity: PASS
    rollbackDrill: PASS
  stages:
    - {name: dark, candidatePercent: 0}
    - {name: allowlist, candidatePercent: 0}
    - {name: canary, candidatePercent: 1}
    - {name: rampA, candidatePercent: 5}
    - {name: rampB, candidatePercent: 25}
    - {name: rampC, candidatePercent: 100}
  gate:
    window: 30m
    minimumSamplePerCohort: 2000
    hardStop: [confirmed-data-corruption, credential-leak]
    metrics: [logical-error-rate, timeout-rate, p95, p99, retries-per-operation, pool-pending]
    actionWhenInsufficientData: HOLD
  rollback:
    setNewTrafficCandidatePercent: 0
    retainPersistedWriteDecisions: true
    reviewInFlightOperations: true
    confirmLegacyCapacity: true
    reconcileUnknownOutcomes: true
  evidence:
    dashboard: internal-link-placeholder
    contractTestRun: internal-link-placeholder
    rolloutRevision: pending
~~~

Đây là **template bài học**, không phải config schema thực của Spring/feature-flag provider. Thay placeholders bằng references được quản lý nội bộ nếu sử dụng, không ghi secret/token/PII. Tham số stages, thresholds và owners phải do dự án quyết định.

### 32.1. Một decision record nên có gì?

- Vì sao cần migration, version cũ/mới.
- Behavior differences đã chấp thuận.
- Tất cả guardrails và hard-stop conditions.
- Dữ liệu baseline và kết quả test.
- Rollout unit/cohort strategy.
- Timeline theo gates chứ không chỉ ngày giờ.
- Owners và quyền thay flag.
- Rollback plan và in-flight recovery.
- Known unknowns/risk acceptance.
- Evidence links và status.

## 33. Checklist production-ready

### Trước rollout

- [ ] Hai adapters triển khai cùng application port.
- [ ] Candidate không làm thay đổi contract mà thiếu decision rõ.
- [ ] Transport engine, pool, DNS, proxy, TLS, timeout được kiểm kê.
- [ ] JSON/codec/error mappings được kiểm thử bằng golden fixtures.
- [ ] Retry, Retry-After, idempotency, body replayability có tests.
- [ ] GET và POST có feature flags độc lập.
- [ ] Sticky routing theo tenant/operation được xác định rõ.
- [ ] Persist route cho restartable writes và giữ idempotency key.
- [ ] Flag safe default về legacy và có emergency disable.
- [ ] Không shadow side-effect POST production.
- [ ] Candidate có metrics/traces/logging/redaction parity.
- [ ] Dashboard hiển thị logical operations và HTTP attempts riêng.
- [ ] Có control/canary traffic mix visibility.
- [ ] Hard-stop và soft guardrails được duyệt trước.
- [ ] Có minimum sample/time windows phù hợp từng operation.
- [ ] Legacy còn capacity cho 100% traffic khi rollback.
- [ ] Có rollback drill và reconciliation procedure.
- [ ] On-call, incident owner và partner escalation rõ.

### Trong rollout

- [ ] Mỗi pha chỉ tăng traffic sau khi gates PASS.
- [ ] Đã xác minh actual routing percent, không chỉ configured percent.
- [ ] Không tự promote nếu mất metrics hoặc sample quá ít.
- [ ] Quan sát p95/p99, timeout/error category, retry amplification.
- [ ] Theo dõi pool pending, TLS/connect, CPU/GC, memory.
- [ ] Phân biệt upstream outage với candidate-specific regression.
- [ ] Không redirect credential sang host sai.
- [ ] Bất kỳ confirmed duplicate-write/data-leak đều hard-stop.
- [ ] Rollback revision và flag changes được audit.
- [ ] In-flight POST và streaming được xử lý có chủ đích.

### Sau rollout/rollback

- [ ] Sau rollback, new route decisions về legacy đã được quan sát.
- [ ] Operation UNKNOWN_OUTCOME được reconcile hoặc manual review.
- [ ] Có test regression cho root cause trước khi retry migration.
- [ ] Legacy không bị dỡ bỏ sớm trước khi kết thúc rollback window.
- [ ] Chỉ retire old pool/connector khi hết active/restartable operations.
- [ ] Artifact/report không chứa secrets hay PII.
- [ ] Baseline và decision records lưu theo retention policy.

## 34. Bài tập thực hành tổng hợp

Bạn đang chuyển từ RestTemplate + Apache HC5 sang RestClient + JDK HttpClient cho Orders Partner. Upstream có GET tra cứu order, POST tạo order với Idempotency-Key và quota 100 requests/second mỗi credential. Hệ thống có 4 replicas, mỗi replica có connection pool riêng.

1. Liệt kê những behaviors transport, converter, error mapping và observability phải giữ.
2. Tạo `OrdersGateway`, hai adapters và `RoutingOrdersGateway`.
3. Tách feature flag GET và POST, default 0% candidate.
4. Viết stable tenant bucket function; test 0/1/5/100%.
5. Chứng minh tăng 1% lên 5% không làm 1% cohort ban đầu đổi sang legacy.
6. Thêm global disable và emergency kill switch, test thứ tự ưu tiên.
7. Dùng decision store atomic/persistent để freeze route cho POST.
8. Thay flag trong lúc resume cùng logical operation, kiểm tra route không đổi.
9. Viết shared contract tests cho URL, method, JSON, headers và 200/201/404.
10. Viết tests cho 429 Retry-After, 503 retry count và POST timeout.
11. Dùng MockWebServer kiểm tra số physical HTTP requests; phát hiện transparent retry ngoài dự kiến.
12. Dùng local HTTPS/proxy test server xác minh TLS/hostname verification.
13. Kiểm tra candidate có cùng Authorization audience/tenant và không leak qua redirect.
14. Đặt metrics client_version/operation/downstream ở low cardinality.
15. Tạo dashboard traffic split, p50/p95/p99, errors, retries, pool pending.
16. Viết gate `HOLD/PROMOTE/ROLLBACK` có hard-stop correctness.
17. Tạo scenario metrics không đầy đủ → HOLD.
18. Tạo scenario candidate timeout rate tăng → ROLLBACK.
19. Tạo scenario candidate p95 tăng nhưng sample thấp → HOLD.
20. Viết read-only shadow GET và limit shadow QPS riêng; không dùng candidate result.
21. Giải thích vì sao không shadow POST tạo order trong production.
22. Canh total deadline để fallback GET không tạo hai full timeouts nối tiếp.
23. Mô phỏng POST đã commit nhưng mất response, thử rollback flag và reconcile.
24. Diễn tập kill switch có propagation delay và in-flight operations.
25. Tính tổng max connections old + new và quota 4 replicas khi 50% canary.
26. Viết runbook có owner, trigger, steps, verify, in-flight recovery và hậu kiểm.
27. Giả lập một upstream outage tác động cả legacy/candidate; so metrics theo cùng window.
28. Xác định exit criteria để gỡ legacy mà không làm hỏng scheduled resumes.

## 35. Câu hỏi tự kiểm tra

**1. Vì sao nên deploy dark trước canary?**  
Để xác minh boot/wiring, pool resource và metrics availability trong khi chưa chuyển business traffic sang candidate.

**2. Canary khác shadow thế nào?**  
Canary dùng kết quả candidate cho một phần requests thật; shadow chỉ đối chiếu candidate result và không thay authoritative result, nhưng vẫn có tải và rủi ro privacy.

**3. Tại sao random per retry không an toàn?**  
Một logical operation có thể đổi adapter giữa attempts, làm mất stickiness, tăng khó chẩn đoán và rủi ro duplicate POST.

**4. Rollback flag có hủy remote POST đã commit không?**  
Không. Rollback chỉ điều chỉnh routing mới; cần reconcile in-flight và unknown outcomes riêng.

**5. Khi candidate POST timeout, có nên gọi legacy ngay không?**  
Không mặc định. POST có thể đã commit. Chỉ replay khi partner có idempotency guarantee và giữ cùng key/body, hoặc đối soát trước.

**6. Vì sao cần tách logical operation và physical HTTP attempt metrics?**  
Retry, redirect, token refresh và transport behavior có thể làm nhiều wire requests xuất phát từ một operation.

**7. Vì sao không quyết định từ p99 của 20 canary requests?**  
Mẫu quá nhỏ, estimate rất bất ổn; cần đủ volume/time windows và đối chiếu cohort phù hợp.

**8. Tăng candidate từ 5% lên 10% khi metrics mất có phù hợp không?**  
Không. Thiếu telemetry thường là điều kiện HOLD vì không thể xác minh gates.

**9. Một confirmed data leak có cần chờ minimum sample không?**  
Không. Đó là hard-stop cần dừng candidate và kích hoạt quy trình incident ngay.

**10. Sau khi flag về 0, tại sao vẫn có candidate HTTP requests?**  
Có thể do in-flight operations, persisted route của retryable POST, config propagation delay hoặc long-lived stream. Cần phân loại trước khi kết luận rollback thất bại.

**11. Tại sao legacy pool vẫn cần capacity khi candidate đạt 100%?**  
Rollback có thể đẩy toàn bộ traffic mới về legacy; legacy pool cold hoặc quá nhỏ sẽ tạo sự cố thứ hai.

**12. Vì sao cohort theo tenant % có thể lệch actual request %?**  
Tenants có traffic không đều. Phải đo actual logical operations và rate per cohort.

**13. Khi nào có thể gỡ legacy adapter?**  
Khi rollback window hết theo policy, candidate đã được chứng minh ở peak traffic, không còn unresolved/in-flight/restartable legacy operations và đã có quyết định retire.

**14. Vì sao contract tests phải chạy trên cả adapters?**  
Để bảo đảm request/response/error semantics đồng nhất mà application sử dụng, không chỉ candidate happy path thành công.

**15. Vì sao migration reactive cần thêm gates?**  
Vì thay execution model, event loops, cancellation, backpressure, DataBuffer ownership và context propagation có thể tạo lỗi không xuất hiện ở blocking path.

## Kết luận

**Triển khai từng phần** chỉ an toàn khi phần trăm canary gắn với các ranh giới operation/cohort ổn định, application port giữ contract, retry và idempotency không đổi route trong một logical POST, và **mọi pha có bằng chứng số đo đủ mạnh**. Metrics cần phân biệt logical outcome, HTTP attempts, retry amplification, latency, resource pool và lỗi bảo mật/nghiệp vụ. **Rollback phải được diễn tập trước**, có kill switch, owner, audit, xác nhận hiệu lực và quy trình reconcile các operations đã gửi.

Một migration thành công không chỉ đạt 100% candidate traffic, mà còn chứng minh được **khả năng phát hiện regression, dừng ảnh hưởng, phục hồi vận hành và bảo vệ dữ liệu** khi điều kiện thực tế khác xa môi trường test.
