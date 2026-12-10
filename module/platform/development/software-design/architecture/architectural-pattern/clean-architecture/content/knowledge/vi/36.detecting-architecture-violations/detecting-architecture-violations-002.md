# Use case phụ thuộc ORM repository, HTTP client hoặc security context cụ thể

## Mục tiêu

Sau bài học, người học có thể:

- Nhận diện dependency hướng ra framework trong constructor, import, annotation và lời gọi static.
- Giải thích vì sao use case phụ thuộc ORM repository, HTTP client hoặc security context vi phạm Dependency Rule.
- Thay dependency cụ thể bằng port do application sở hữu và adapter ở vòng ngoài.
- Truyền danh tính đã xác thực vào use case mà không đưa security framework vào lõi.
- Kiểm thử use case bằng fake và tự động phát hiện dependency sai bằng architecture test.

## 1. Dấu hiệu vi phạm trong use case

Use case mô tả một hành động nghiệp vụ. Nó có thể cần lưu đơn hàng, gọi dịch vụ tính thuế hoặc biết actor nào đang yêu cầu thao tác. Nhưng nếu use case trực tiếp phụ thuộc lớp của framework, chính sách nghiệp vụ bị gắn với chi tiết triển khai.

Ví dụ có các dấu hiệu cần điều tra:

~~~java
@Service
public class ApproveInvoiceUseCase {
    private final InvoiceJpaRepository invoices;
    private final RestTemplate http;

    public void execute(UUID invoiceId) {
        var invoice = invoices.findById(invoiceId).orElseThrow();
        var authentication =
            SecurityContextHolder.getContext().getAuthentication();
        var actor = (AppPrincipal) authentication.getPrincipal();

        if (!actor.hasAuthority("INVOICE_APPROVER")) {
            throw new AccessDeniedException("Forbidden");
        }
        http.postForEntity(
            "/tax/validate", invoice.toDto(), Void.class
        );
        invoice.approve();
        invoices.save(invoice);
    }
}
~~~

Các phụ thuộc cụ thể ở đây gồm:

- InvoiceJpaRepository: Spring Data/ORM API và mô hình persistence.
- RestTemplate: HTTP client của Spring.
- SecurityContextHolder, Authentication, AppPrincipal: mô hình bảo mật của framework.
- @Service, AccessDeniedException: annotation và exception thuộc framework.

Việc dùng framework không tự động là sai. Vấn đề là **lớp application/use case phải import hoặc gọi trực tiếp các chi tiết đó**. Khi đó:

1. Đổi ORM hoặc HTTP client có thể buộc sửa use case.
2. Test nghiệp vụ cần khởi tạo Spring context, security context hoặc mock framework.
3. Quy tắc quyền bị phụ thuộc vào cách HTTP request được xác thực; CLI/message consumer có thể bỏ qua hoặc triển khai khác.
4. Use case khó được gọi từ adapter mới vì nó yêu cầu đối tượng framework cụ thể.

## 2. Phân biệt port với adapter cụ thể

Dependency Rule yêu cầu mã nguồn hướng vào trong. Application định nghĩa những gì nó cần; adapter ở vòng ngoài triển khai các hợp đồng đó.

~~~mermaid
flowchart LR
    WEB["HTTP / CLI / Message adapter"] --> UC["Application use case"]
    UC --> RP["InvoiceRepository port"]
    UC --> TP["TaxValidation port"]
    ORM["JPA / ORM adapter"] -.implements.-> RP
    HTTP["HTTP client adapter"] -.implements.-> TP
    SEC["Security adapter"] --> WEB
~~~

Tên gọi “repository” chưa đủ để kết luận có vi phạm. Một interface InvoiceRepository do application định nghĩa là **port**; một interface Spring Data JpaRepository hoặc class InvoiceJpaRepository thuộc persistence adapter là chi tiết hạ tầng. Hãy xem package sở hữu abstraction và hướng import, không chỉ nhìn tên.

## 3. Đưa hợp đồng cần thiết vào application

Application khai báo các port theo nhu cầu nghiệp vụ, không mô phỏng toàn bộ API của ORM hay HTTP client:

~~~java
// application/InvoiceRepository.java
package example.application;

import example.domain.Invoice;
import java.util.Optional;

public interface InvoiceRepository {
    Optional<Invoice> findById(String tenantId, String invoiceId);
    void save(Invoice invoice);
}

// application/TaxValidation.java
package example.application;

public interface TaxValidation {
    boolean isValid(String invoiceId, long amountMinor, String currency);
}

// application/TaxValidationUnavailable.java
package example.application;

public class TaxValidationUnavailable extends RuntimeException {
    public TaxValidationUnavailable(Throwable cause) {
        super("TAX_VALIDATION_UNAVAILABLE", cause);
    }
}

// application/ActorContext.java
package example.application;

public record ActorContext(String actorId, String tenantId) {}
~~~

ActorContext là dữ liệu thuần cần cho quyết định nghiệp vụ, không phải Spring Security Authentication. Nó được tạo từ identity đã xác thực ở inbound adapter. Không lấy actorId hoặc tenantId từ request body do client tự khai.

Các kiểu đầu vào/kết quả và entity miền tối thiểu:

~~~java
// application/ApproveInvoiceInputPort.java
package example.application;

public interface ApproveInvoiceInputPort {
    ApproveInvoiceResult execute(
        ApproveInvoiceCommand command, ActorContext actor
    );
}

// application/ApproveInvoiceCommand.java
package example.application;

public record ApproveInvoiceCommand(String invoiceId) {}

// application/ApproveInvoiceResult.java
package example.application;

public sealed interface ApproveInvoiceResult
    permits ApproveInvoiceResult.Approved,
            ApproveInvoiceResult.NotFound,
            ApproveInvoiceResult.Forbidden,
            ApproveInvoiceResult.TaxValidationFailed {
    record Approved(String invoiceId) implements ApproveInvoiceResult {}
    record NotFound() implements ApproveInvoiceResult {}
    record Forbidden() implements ApproveInvoiceResult {}
    record TaxValidationFailed() implements ApproveInvoiceResult {}
}
~~~

~~~java
// domain/Invoice.java
package example.domain;

public final class Invoice {
    public enum Status { PENDING, APPROVED }

    private final String id;
    private final String tenantId;
    private final String approverId;
    private final long amountMinor;
    private final String currency;
    private Status status = Status.PENDING;

    public Invoice(
        String id, String tenantId, String approverId,
        long amountMinor, String currency
    ) {
        this.id = id;
        this.tenantId = tenantId;
        this.approverId = approverId;
        this.amountMinor = amountMinor;
        this.currency = currency;
    }

    public boolean canBeApprovedBy(String actorId) {
        return approverId.equals(actorId) && status == Status.PENDING;
    }

    public void approve() {
        if (status != Status.PENDING) {
            throw new IllegalStateException("INVOICE_NOT_PENDING");
        }
        status = Status.APPROVED;
    }

    public String id() { return id; }
    public String tenantId() { return tenantId; }
    public long amountMinor() { return amountMinor; }
    public String currency() { return currency; }
    public Status status() { return status; }
}
~~~

Use case phụ thuộc các port:

~~~java
// application/ApproveInvoiceUseCase.java
package example.application;

import example.domain.Invoice;
import java.util.Objects;

public final class ApproveInvoiceUseCase implements ApproveInvoiceInputPort {
    private final InvoiceRepository invoices;
    private final TaxValidation taxValidation;

    public ApproveInvoiceUseCase(
        InvoiceRepository invoices, TaxValidation taxValidation
    ) {
        this.invoices = Objects.requireNonNull(invoices);
        this.taxValidation = Objects.requireNonNull(taxValidation);
    }

    @Override
    public ApproveInvoiceResult execute(
        ApproveInvoiceCommand command, ActorContext actor
    ) {
        var found = invoices.findById(actor.tenantId(), command.invoiceId());
        if (found.isEmpty()) return new ApproveInvoiceResult.NotFound();

        Invoice invoice = found.orElseThrow();
        if (!invoice.tenantId().equals(actor.tenantId())) {
            return new ApproveInvoiceResult.NotFound();
        }
        if (!invoice.canBeApprovedBy(actor.actorId())) {
            return new ApproveInvoiceResult.Forbidden();
        }
        if (!taxValidation.isValid(
                invoice.id(), invoice.amountMinor(), invoice.currency())) {
            return new ApproveInvoiceResult.TaxValidationFailed();
        }

        invoice.approve();
        invoices.save(invoice);
        return new ApproveInvoiceResult.Approved(invoice.id());
    }
}
~~~

ApproveInvoiceCommand, ApproveInvoiceResult và Invoice là kiểu application/domain thuần trong ví dụ. Quy tắc “ai được duyệt hóa đơn” được kiểm tra trong lõi; việc xác thực token/session vẫn thuộc inbound security adapter. Nếu quyền cần truy vấn ACL bên ngoài, khai báo thêm một authorization port thay vì gọi SecurityContextHolder từ use case.

## 4. Adapter triển khai port bằng công nghệ cụ thể

Persistence adapter chuyển đổi giữa domain object và ORM model:

~~~java
// adapter/persistence/JpaInvoiceRepositoryAdapter.java
package example.adapter.persistence;

import example.application.InvoiceRepository;
import example.domain.Invoice;
import java.util.Optional;

// SpringDataInvoiceJpaRepository, InvoiceRow và InvoiceMapper
// là các kiểu chỉ thuộc adapter/persistence.
public final class JpaInvoiceRepositoryAdapter
        implements InvoiceRepository {
    private final SpringDataInvoiceJpaRepository rows;

    public JpaInvoiceRepositoryAdapter(
        SpringDataInvoiceJpaRepository rows
    ) {
        this.rows = rows;
    }

    @Override
    public Optional<Invoice> findById(String tenantId, String invoiceId) {
        return rows.findByTenantIdAndId(tenantId, invoiceId)
            .map(InvoiceMapper::toDomain);
    }

    @Override
    public void save(Invoice invoice) {
        rows.save(InvoiceMapper.toRow(invoice));
    }
}
~~~

SpringDataInvoiceJpaRepository là interface hạ tầng, có thể extends JpaRepository<InvoiceRow, ...>. Chỉ adapter biết interface đó và InvoiceRow; application chỉ biết InvoiceRepository.

HTTP adapter triển khai TaxValidation bằng client được chọn:

~~~java
// adapter/http/HttpTaxValidationAdapter.java
package example.adapter.http;

import example.application.TaxValidation;
import example.application.TaxValidationUnavailable;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientException;

record TaxValidationRequest(
    String invoiceId, long amountMinor, String currency
) {}

record TaxValidationResponse(boolean valid) {}

public final class HttpTaxValidationAdapter implements TaxValidation {
    private final RestClient client;

    public HttpTaxValidationAdapter(RestClient client) {
        this.client = client;
    }

    @Override
    public boolean isValid(
        String invoiceId, long amountMinor, String currency
    ) {
        try {
            var response = client.post()
                .uri("/tax/validate")
                .body(new TaxValidationRequest(
                    invoiceId, amountMinor, currency
                ))
                .retrieve()
                .body(TaxValidationResponse.class);
            return response != null && response.valid();
        } catch (RestClientException ex) {
            throw new TaxValidationUnavailable(ex);
        }
    }
}
~~~

Adapter chịu trách nhiệm URL, JSON, timeout, status code và chuyển lỗi provider thành lỗi mà application contract quy định. Không trả RestClientResponseException hoặc DTO của provider xuyên vào use case.

Đoạn catch trên rút gọn việc dịch lỗi transport thành một lỗi application. Trong adapter production, phân loại status cụ thể trước khi dịch: ví dụ 429 thành lỗi rate-limited, 4xx do request/configuration thành lỗi phù hợp, 5xx và lỗi kết nối thành unavailable. Không biến mọi lỗi provider thành một lỗi “tạm thời” nếu retry có thể gây lặp hoặc che lỗi cấu hình.

## 5. Security context dừng ở inbound adapter

HTTP adapter lấy principal từ security middleware đã xác thực và ánh xạ thành ActorContext:

~~~java
// adapter/web/InvoiceController.java
package example.adapter.web;

import example.application.*;
import example.adapter.security.ActorContextMapper;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;
import org.springframework.http.ResponseEntity;

@RestController
public class InvoiceController {
    private final ApproveInvoiceInputPort approveInvoice;
    private final ActorContextMapper actors;

    public InvoiceController(
        ApproveInvoiceInputPort approveInvoice, ActorContextMapper actors
    ) {
        this.approveInvoice = approveInvoice;
        this.actors = actors;
    }

    @PostMapping("/invoices/{id}/approve")
    public ResponseEntity<?> approve(
        @PathVariable String id, Authentication authentication
    ) {
        ActorContext actor = actors.fromVerified(authentication);
        var result = approveInvoice.execute(
            new ApproveInvoiceCommand(id), actor
        );
        if (result instanceof ApproveInvoiceResult.Approved) {
            return ResponseEntity.noContent().build();
        }
        if (result instanceof ApproveInvoiceResult.NotFound) {
            return ResponseEntity.notFound().build();
        }
        if (result instanceof ApproveInvoiceResult.Forbidden) {
            return ResponseEntity.status(403).build();
        }
        return ResponseEntity.unprocessableEntity().build();
    }
}
~~~

ActorContextMapper là adapter chuyển Authentication đã được security middleware xác minh thành dữ liệu application:

~~~java
// adapter/security/ActorContextMapper.java
package example.adapter.security;

import example.application.ActorContext;
import org.springframework.security.core.Authentication;

public interface ActorContextMapper {
    ActorContext fromVerified(Authentication authentication);
}
~~~

Controller là nơi biết Spring Security; use case chỉ nhận ActorContext. CLI hoặc message adapter có thể tạo cùng kiểu context từ cơ chế xác thực riêng rồi gọi cùng use case. Không giả lập actor bằng ID cố định để vượt qua authorization.

Authentication trả lời “ai đã được xác minh”; authorization trả lời “actor này có được duyệt hóa đơn cụ thể không”. Đừng chuyển toàn bộ policy vào controller chỉ vì controller đang có Authentication.

## 6. Kiểm thử use case bằng fake thay vì framework

Unit test tạo các implementation nhỏ cho port. Test không cần Spring, ORM, HTTP server hoặc SecurityContext:

~~~java
import example.application.*;
import example.domain.Invoice;
import java.util.Optional;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class ApproveInvoiceUseCaseTest {
    static final class FakeInvoices implements InvoiceRepository {
        Invoice stored;
        int saves;

        @Override
        public Optional<Invoice> findById(String tenant, String id) {
            if (stored == null || !stored.tenantId().equals(tenant)
                    || !stored.id().equals(id)) {
                return Optional.empty();
            }
            return Optional.of(stored);
        }

        @Override
        public void save(Invoice invoice) {
            saves++;
            stored = invoice;
        }
    }

    private static Invoice invoiceOwnedBy(String tenantId, String approverId) {
        return new Invoice(
            "inv-1", tenantId, approverId, 250_000, "VND"
        );
    }

    @Test
    void authorizedActorApprovesInvoice() {
        var invoices = new FakeInvoices();
        invoices.stored = invoiceOwnedBy("tenant-1", "approver-1");
        TaxValidation tax = (id, amount, currency) -> true;
        var useCase = new ApproveInvoiceUseCase(invoices, tax);

        var result = useCase.execute(
            new ApproveInvoiceCommand("inv-1"),
            new ActorContext("approver-1", "tenant-1")
        );

        assertInstanceOf(ApproveInvoiceResult.Approved.class, result);
        assertEquals(1, invoices.saves);
        assertEquals(Invoice.Status.APPROVED, invoices.stored.status());
    }

    @Test
    void forbiddenActorDoesNotSaveInvoice() {
        var invoices = new FakeInvoices();
        invoices.stored = invoiceOwnedBy("tenant-1", "owner-1");
        TaxValidation tax = (id, amount, currency) -> true;
        var useCase = new ApproveInvoiceUseCase(invoices, tax);

        var result = useCase.execute(
            new ApproveInvoiceCommand("inv-1"),
            new ActorContext("other-user", "tenant-1")
        );

        assertInstanceOf(ApproveInvoiceResult.Forbidden.class, result);
        assertEquals(0, invoices.saves);
    }

    @Test
    void failedTaxValidationDoesNotApproveInvoice() {
        var invoices = new FakeInvoices();
        invoices.stored = invoiceOwnedBy("tenant-1", "approver-1");
        TaxValidation tax = (id, amount, currency) -> false;
        var useCase = new ApproveInvoiceUseCase(invoices, tax);

        var result = useCase.execute(
            new ApproveInvoiceCommand("inv-1"),
            new ActorContext("approver-1", "tenant-1")
        );

        assertInstanceOf(
            ApproveInvoiceResult.TaxValidationFailed.class, result
        );
        assertEquals(0, invoices.saves);
        assertEquals(Invoice.Status.PENDING, invoices.stored.status());
    }
}
~~~

Các helper invoiceOwnedBy và kiểu domain/result được lược bớt để tập trung vào ranh giới phụ thuộc. Test chứng minh use case gọi port và áp dụng policy; adapter test riêng mới kiểm tra mapping JPA/HTTP/Spring Security.

## 7. Phát hiện dependency sai tự động

Architecture test giúp ngăn vi phạm quay lại sau refactor. Ví dụ với ArchUnit, quy định package application không phụ thuộc Spring, JPA/Hibernate, HTTP client hoặc Spring Security:

~~~java
import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

@AnalyzeClasses(packages = "example")
class DependencyDirectionTest {
    @ArchTest
    static final com.tngtech.archunit.lang.ArchRule applicationIsFrameworkIndependent =
        noClasses()
            .that().resideInAPackage("..application..")
            .should().dependOnClassesThat()
            .resideInAnyPackage(
                "org.springframework..",
                "org.hibernate..",
                "jakarta.persistence..",
                "javax.persistence..",
                "java.net.http.."
            );
}
~~~

Nếu dự án chủ ý cho phép một thư viện nhỏ trong application, hãy whitelist đúng package/type cần thiết và ghi rõ lý do. Không whitelist toàn bộ framework chỉ để làm test xanh.

## 8. Checklist rà soát nhanh

- [ ] Use case không import JpaRepository, EntityManager, ORM entity hoặc repository adapter.
- [ ] Use case không tạo/gọi RestTemplate, RestClient, WebClient hoặc HttpClient cụ thể.
- [ ] Use case không gọi SecurityContextHolder, Authentication hoặc Principal framework.
- [ ] Port được định nghĩa ở application theo nhu cầu nghiệp vụ.
- [ ] Adapter triển khai port và chịu trách nhiệm mapping giao thức/persistence.
- [ ] ActorContext là dữ liệu thuần từ identity đã xác thực; policy vẫn được kiểm tra trong lõi.
- [ ] Unit test chạy với fake; adapter test kiểm tra tích hợp framework riêng.
- [ ] Architecture test ngăn dependency hướng ra ngoài tái xuất hiện.

## Ghi nhớ

**Một use case không nên biết nó đang lưu bằng ORM nào, gọi HTTP bằng client nào hoặc security framework biểu diễn principal ra sao.** Nó định nghĩa port cho dữ liệu/dịch vụ cần dùng và nhận actor context thuần. Adapter ở vòng ngoài triển khai port, ánh xạ framework object và giao thức.

Khi thấy dependency cụ thể trong constructor, import, annotation hoặc lời gọi static của use case, hãy kiểm tra xem đó có phải chi tiết hạ tầng. Refactor sang port, adapter và test hướng phụ thuộc để bảo vệ ranh giới lâu dài.
