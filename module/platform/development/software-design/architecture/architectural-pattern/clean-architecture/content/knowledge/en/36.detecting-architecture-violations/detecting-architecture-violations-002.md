# Use Cases Depending on Concrete ORM Repositories, HTTP Clients, or Security Contexts

## Objectives

After this lesson, learners will be able to:

- Identify dependencies pointing outward to frameworks in constructors, imports, annotations, and static calls.
- Explain why a use case depending on an ORM repository, HTTP client, or security context violates the Dependency Rule.
- Replace concrete dependencies with ports owned by the application layer and adapters in the outer ring.
- Pass authenticated identity into a use case without bringing the security framework into the core.
- Test use cases with fakes and automatically detect improper dependencies using architecture tests.

## 1. Signs of Violations in a Use Case

A use case describes a business action. It may need to save an order, call a tax calculation service, or know which actor is requesting the operation. However, if the use case directly depends on framework classes, business policies become coupled to implementation details.

An example with signs worth investigating:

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

The concrete dependencies here include:

- `InvoiceJpaRepository`: Spring Data/ORM API and persistence model.
- `RestTemplate`: Spring's HTTP client.
- `SecurityContextHolder`, `Authentication`, `AppPrincipal`: the framework's security model.
- `@Service`, `AccessDeniedException`: framework annotation and exception.

Using a framework is not automatically wrong. The problem is that **the application/use case layer directly imports or calls those details**. When that happens:

1. Switching the ORM or HTTP client can force changes to the use case.
2. Business tests require starting a Spring context, setting up a security context, or mocking the framework.
3. Permission rules become tied to how HTTP requests are authenticated; a CLI/message consumer might bypass them or implement them differently.
4. The use case is hard to invoke from a new adapter because it requires concrete framework objects.

## 2. Distinguishing Ports from Concrete Adapters

The Dependency Rule requires source code dependencies to point inward. The application defines what it needs; adapters in the outer ring implement those contracts.

~~~mermaid
flowchart LR
    WEB["HTTP / CLI / Message adapter"] --> UC["Application use case"]
    UC --> RP["InvoiceRepository port"]
    UC --> TP["TaxValidation port"]
    ORM["JPA / ORM adapter"] -.implements.-> RP
    HTTP["HTTP client adapter"] -.implements.-> TP
    SEC["Security adapter"] --> WEB
~~~

The name "repository" alone is not enough to conclude there is a violation. An `InvoiceRepository` interface defined by the application layer is a **port**; a Spring Data `JpaRepository` interface or `InvoiceJpaRepository` class in the persistence adapter is an infrastructure detail. Inspect the package that owns the abstraction and the import direction, not just the name.

## 3. Moving Required Contracts into the Application Layer

The application declares ports based on business needs, rather than mirroring the entire API of an ORM or HTTP client:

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

`ActorContext` is pure data required for business decisions, not Spring Security `Authentication`. It is constructed from the verified identity in the inbound adapter. Never take `actorId` or `tenantId` from a client-supplied request body.

Input/result types and minimal domain entity:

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

The use case depends on the ports:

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

`ApproveInvoiceCommand`, `ApproveInvoiceResult`, and `Invoice` are pure application/domain types in this example. The rule "who is allowed to approve an invoice" is checked inside the core; token/session authentication remains in the inbound security adapter. If authorization needs to query an external ACL, declare an authorization port instead of calling `SecurityContextHolder` from the use case.

## 4. Adapters Implement Ports Using Concrete Technologies

The persistence adapter translates between domain objects and ORM models:

~~~java
// adapter/persistence/JpaInvoiceRepositoryAdapter.java
package example.adapter.persistence;

import example.application.InvoiceRepository;
import example.domain.Invoice;
import java.util.Optional;

// SpringDataInvoiceJpaRepository, InvoiceRow, and InvoiceMapper
// are types belonging only to adapter/persistence.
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

`SpringDataInvoiceJpaRepository` is an infrastructure interface, which may extend `JpaRepository<InvoiceRow, ...>`. Only the adapter knows that interface and `InvoiceRow`; the application layer only knows `InvoiceRepository`.

The HTTP adapter implements `TaxValidation` with the chosen client:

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

The adapter is responsible for URLs, JSON, timeouts, status codes, and translating provider errors into errors defined by the application contract. Never let `RestClientResponseException` or provider DTOs leak into the use case.

The `catch` block above simplifies translating transport errors into a single application error. In a production adapter, classify specific status codes before translating: for example, `429` into a rate-limited error, `4xx` due to request/configuration into an appropriate error, and `5xx` and connection errors into unavailable. Do not turn every provider error into a "transient" error if retries could cause loops or mask configuration mistakes.

## 5. Security Context Stops at the Inbound Adapter

The HTTP adapter extracts the principal from authenticated security middleware and maps it to `ActorContext`:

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

`ActorContextMapper` is an adapter that converts an `Authentication` verified by security middleware into application data:

~~~java
// adapter/security/ActorContextMapper.java
package example.adapter.security;

import example.application.ActorContext;
import org.springframework.security.core.Authentication;

public interface ActorContextMapper {
    ActorContext fromVerified(Authentication authentication);
}
~~~

The controller is the place that knows about Spring Security; the use case only receives `ActorContext`. A CLI or message adapter can build the same context type from its own authentication mechanism and invoke the same use case. Never spoof an actor using a hardcoded ID to bypass authorization.

Authentication answers "who has been verified"; authorization answers "is this actor allowed to approve this specific invoice." Do not move all policies into the controller simply because the controller has access to `Authentication`.

## 6. Testing Use Cases with Fakes Instead of Frameworks

Unit tests create small implementations for the ports. Tests do not need Spring, an ORM, an HTTP server, or `SecurityContext`:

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

The `invoiceOwnedBy` helper and domain/result types are kept concise to focus on dependency boundaries. The tests prove that the use case calls the ports and applies policy; separate adapter tests verify JPA/HTTP/Spring Security mapping.

## 7. Automatically Detecting Improper Dependencies

Architecture tests prevent violations from returning after refactoring. For example, with ArchUnit, enforce that the `application` package does not depend on Spring, JPA/Hibernate, HTTP clients, or Spring Security:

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

If a project intentionally allows a small library in `application`, whitelist only the exact required package/type and document the reason. Never whitelist an entire framework just to make the test pass.

## 8. Quick Review Checklist

- [ ] The use case does not import `JpaRepository`, `EntityManager`, ORM entities, or repository adapters.
- [ ] The use case does not instantiate or call concrete `RestTemplate`, `RestClient`, `WebClient`, or `HttpClient`.
- [ ] The use case does not call `SecurityContextHolder`, `Authentication`, or framework `Principal` types.
- [ ] Ports are defined in `application` according to business needs.
- [ ] Adapters implement ports and handle protocol/persistence mapping.
- [ ] `ActorContext` is pure data from a verified identity; policies are still enforced in the core.
- [ ] Unit tests run with fakes; adapter tests verify framework integration separately.
- [ ] Architecture tests prevent outward dependencies from reappearing.

## Remember

**A use case should not know which ORM persists its data, which client makes HTTP calls, or how the security framework represents principals.** It defines ports for the data/services it needs and accepts a pure actor context. Adapters in the outer ring implement ports and map framework objects and protocols.

Whenever you see concrete dependencies in a use case's constructor, imports, annotations, or static calls, check whether they are infrastructure details. Refactor toward ports, adapters, and dependency-direction tests to protect boundaries long term.
