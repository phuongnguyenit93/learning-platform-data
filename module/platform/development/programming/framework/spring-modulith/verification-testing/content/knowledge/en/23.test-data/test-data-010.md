# Hiding Sensitive Information in Fixtures

> **Chapter:** Test data  
> **Learning Module:** `SPRING_MODULITH_VERIFICATION_TESTING` — verify Spring Modulith architectural boundaries with `ApplicationModules` and module dependency rules, combined with `@ApplicationModuleTest`, event testing, database testing, integration testing, and CI quality gates to prevent illegal dependencies and regressions.

## 1. The Real Problem: A Fixture Safe Locally Yet Leaking Through CI

A developer needs to test order placement with a shipping address. To make it "more realistic", they copy an order row from production into `OrderFixture.java`, keeping the real email, phone number, and address while changing only `orderId`. When the test fails, the assertion prints the entire object; CI stores JUnit XML, HTML reports, and logs in artifacts. Information that once lived inside a protected internal database now sits in the repository, pull requests, local caches, build reports, and possibly log analytics systems.

This is a failure **in the test-data lifecycle**, not merely a bug in order placement. Adding `@Transactional` or running `ApplicationModules.verify()` will not prevent that data from entering fixture sources, logs, or artifacts.

This lesson answers the core question: **How do you hide and protect sensitive information in fixtures while keeping tests capable of catching bugs?**

By the end of this lesson, you will be able to:

1. Classify data that must **never appear in fixtures** versus synthetic data that is safe to use.
2. Choose intentionally among **synthetic generation, masking/redaction, pseudonymization, and encryption** rather than treating them as interchangeable.
3. Design fixture factories with synthetic emails/domains, synthetic addresses, and test-only identifiers while retaining the variety needed for testing.
4. Verify that sensitive data is **not written into published events, error messages, structured logs, snapshots, or CI reports**.
5. Use `@ApplicationModuleTest`/`PublishedEvents` to verify event payloads carry only necessary fields without crossing module boundaries.
6. Organize test databases, outboxes, files, secrets, and CI artifacts under scoped data-handling and access policies.

**Guiding principle:** Make fixtures as reproducible as possible, yet **never** achieve "realism" by copying real people's data or real credentials. When verifying privacy, assert explicitly what data is **forbidden from appearing** in outputs.

## 2. Tracing the Fixture's Path: Risk Does Not Stop at Source Code

Do not ask merely "did the fixture mask the email?". A single scenario can push data across:

```mermaid
flowchart LR
    G["Test data factory"] --> S["Service/aggregate"]
    S --> E["Domain event / outbox"]
    S --> D["Test database"]
    S --> L["Logs / exceptions"]
    E --> M["Message listener"]
    M --> L
    D --> R["Assertions / snapshots"]
    L --> A["JUnit XML / CI artifacts"]
    R --> A
    A --> H["Artifact viewers / retention"]
```

Common leakage surfaces:

| Surface | How information escapes | Primary safeguard |
| --- | --- | --- |
| `src/test/java` and `src/test/resources` | Committed fixtures/hardcoded tokens | Synthetic data; secret scanning; review |
| Test reports, assertion diffs | `toString()` on command/entity prints email/address | Assert safe fields; redacted error messages |
| Application/SQL logs | Logging request payloads, SQL parameters, exceptions | Minimal metadata logs; block raw bodies/PII |
| Domain events / outboxes | Event DTO exposes contact info or tokens to other modules | Data minimization and contract allowlists |
| Test databases and snapshots | Seeded from real dumps, table exports, failure attachments | Dedicated DB; synthetic data; cleanup/TTL checks |
| HTTP mocks / brokers | Bodies in request journals, dead-letter queues | Synthetic payloads; limit journal capture and viewer access |
| CI caches/artifacts | Uploading raw `target/`, `build/`, HARs, screenshots, or dumps | Sanitize before upload; access controls, retention |
| Manual debug output | `System.out.println(command)` or environment dumps | Structured diagnostics; never print secrets |

A test might process only **synthetic data**, yet still benefit from **anti-leak assertions**. Reason: tomorrow a developer could accidentally add `shippingAddress` to `OrderPlaced`, exposing real data in production. Synthetic data keeps tests safe; contract assertions catch **leaks in production code**.

## 3. Classify Data Fields Before Deciding How to "Hide" Them

No single `mask(...)` function fits every category of sensitive information.

| Category | Examples | Default in fixtures | Extra checks needed |
| --- | --- | --- | --- |
| **Contact info / PII** | Email, phone number, address, full name | Generate **fictional** format-valid values | Must not leak into logs/events that do not need them |
| **Authentication secrets** | Passwords, API keys, session tokens, JWTs, private keys | Never copy real ones; use unusable stubs/placeholders | Must stay out of source, exceptions, artifacts |
| **Payment data** | PAN/CVV, bank accounts, wallet details | Official sandbox test values if permitted; never real cards | Never log payment info; PCI/sandbox policies |
| **Personal linkable IDs** | Customer ID, device ID, IP, person-linked order ID | Synthetic/test IDs; never extract real records | Opaque IDs can still be personal data when linkable |
| **Health / location / relationships** | Medical records, exact GPS, personal history | Never place real personal data into fixtures | Verify contract data minimization |
| **Internal assets** | Private endpoints, tenant names, partner contracts, infra configs | Use synthetic addresses/tenants or test endpoints | Never log URLs with credentials/query secrets |
| **Ordinary business data** | Sample SKUs, quantities, order statuses | Synthetic constants are fine | Combine scenarios to catch edge cases |

**A random ID does not mean data is anonymized.** If a lookup table maps ID ↔ real person or logs allow linkage, that ID can still identify someone. Even a production `orderId` without an email should not be copied carelessly into public fixtures.

### 3.1. "No Real Data" Is the Preferred Option

Practical preference order:

1. **Synthetic fixtures:** generate fictional people, orders, and contact details with zero origin in production records.
2. **Official sandbox/test data:** values published by providers specifically for testing that do not work in production.
3. **Approved transformed data:** only when genuine distributions/compatibility cannot be modeled synthetically; audit anonymization processes, access, retention, and re-identification risk.
4. **Raw production dumps:** never a default fixture source, even on local developer machines.

Never assume dropping only the `email` column from a production dump makes it "safe": names, addresses, timestamps, order codes, and other quasi-identifiers can combine to re-identify individuals.

## 4. Masking, Redaction, Pseudonymization, and Encryption Differ

| Technique | Primary goal | Caveats |
| --- | --- | --- |
| **Redaction** | Remove unnecessary values completely: `[REDACTED]` | Preferred for logs/reports/debugging |
| **Masking** | Partially obscure, e.g., displaying email as `a***@...` | Remaining characters may still identify; unsuitable for all logs |
| **Synthetic generation** | Produce data **not derived from real people** | Best for most committable fixtures |
| **Pseudonymization/tokenization** | Replace real values with internally linkable IDs/tokens | Re-identification risk remains; protect mapping tables and keys |
| **Hashing/HMAC** | Deterministic transform for matching/reconciliation per policy | Unkeyed email hashes are guessable; HMAC requires protecting secret keys |
| **Encryption** | Protect data at rest/in transit, decryptable by authorized parties | Does not replace data minimization or prevent plaintext logging |
| **True anonymization** | Render re-identification impossible or unreasonable in context | Hard to achieve in richly linked datasets; requires risk assessment |

### 4.1. A Clear Example

Suppose a real person has email address `REAL_USER_ADDRESS` (placeholder symbol — **never put a real email in examples**):

```text
Raw:
  REAL_USER_ADDRESS                   <- never put into fixtures

Redacted:
  [REDACTED_EMAIL]                    <- suitable for logs

Synthetic:
  fixture.001@example.test            <- suitable for email-format tests

Pseudonymized:
  customer-token-xyz                  <- still linkable if mapping exists

Encrypted:
  ciphertext...                       <- original value recoverable on decryption
```

Here `example.test` is a domain reserved for examples/testing, not a real inbox. Never send real emails/SMS from tests just because addresses look fake: use a fake mail transport, mock provider, or controlled sandbox.

### 4.2. Why `SHA-256(email)` Is Not Enough

Emails and phone numbers come from guessable domains. An unkeyed hash of a normalized value can be dictionary-attacked. Hashes also preserve linkability: two datasets using the same value yield the same digest. Never claim a `sha256(email)` column in a fixture is **anonymous**.

When a test only checks "two identical emails yield the same lookup key", **generate a deterministic synthetic email** and hash it inside the test. If production uses keyed HMAC for pseudonymization, test that logic with a **dedicated test key**, never hardcoding the production key. Pseudonymized data can still fall under data-protection rules.

### 4.3. Hiding Data Does Not Erase Operational Safeguards

Even if a fixture says `[REDACTED]`, a test connecting to a production service with real credentials creates another breach vector. You need **both**: fixtures free of real data **and** isolated test infrastructure that cannot read from or write to live systems.

## 5. Rules for Synthetic Fixtures That Still Catch Real Bugs

Replacing every field with `"xxx"` is neither safe nor useful. A fixture needs realistic enough structure and values to pass validation without belonging to real individuals.

| Field | Fixture to use | Fixture to avoid |
| --- | --- | --- |
| Valid email | `fixture.001@example.test` | Email copied from employee/customer accounts |
| Invalid email | `missing-at-symbol` | Tweaking a real email to create a negative case |
| Recipient | `"Test Customer 01"` | Real full names from tickets/CRM |
| Address | `"1 Example Lane, Fictional City"` | Real street addresses, even with altered names |
| Phone number | Validator placeholder or official provider test numbers | Real mobile numbers or "random numbers" that could belong to someone |
| Order ID | UUID minted inside tests | UUID pulled from production logs |
| Tenant ID | Dedicated test tenant | Production tenant the test happens to reach |
| Token/secret | Stub marker `"TEST_ONLY_NOT_A_CREDENTIAL"` | Real access tokens, private keys, session cookies |
| Payment | Sandbox test values documented by provider | Real card numbers/CVVs/bank details |

**Random phone numbers can collide with real people's numbers.** When validators enforce E.164, use fictional ranges designated for testing by carriers/providers or stub the validator/transport in test scope; never assume any random `+84...` number is safe to call or SMS.

### 5.1. Test Both Surfaces: Synthetic Data and No External Transmission

A test using `fixture.001@example.test` can pass while still accidentally hitting a real SMTP server. Verify that:

- Services invoke the email gateway contract **without** real network communication.
- Necessary payloads reach only a controlled mock/sandbox.
- Logs/exceptions never print addresses, tokens, or private message bodies.

For real external endpoints, block unnecessary CI network egress and use test configurations and credentials **scoped strictly to sandbox environments**.

## 6. End-to-End Example: Orders Receive Contact Info, Events Exclude It

Suppose `com.example.shop` has `orders` and `billing`. Customers submit email/address for delivery, yet `billing` only needs `orderId`, `sku`, and `quantity`. If `orders` publishes the entire `PlaceOrderCommand` as an event, `billing` receives **unnecessary** contact data that can leak into outboxes and logs.

Design under test:

```text
src/main/java/com/example/shop/
├── ShopApplication.java
├── orders/
│   ├── PlaceOrderCommand.java
│   ├── OrderPlaced.java
│   ├── OrderStore.java
│   └── OrderService.java
└── billing/
    └── BillingOrderConsumer.java

src/test/java/com/example/shop/
├── ModuleArchitectureTest.java
└── orders/
    ├── SafeOrderFixtures.java
    ├── OrderPrivacyUnitTest.java
    ├── OrderEventPrivacyModuleTest.java
    └── OrderPrivacyDbIT.java
```

This is a teaching model, not a mandatory package layout. Under default Spring Modulith rules, `orders` and `billing` are application modules; `billing` uses the published `orders.OrderPlaced` API rather than importing repositories or contact entities from `orders.internal`.

### 6.1. Command Carries Sensitive Contact Info **at the Intake Boundary**

`src/main/java/com/example/shop/orders/PlaceOrderCommand.java`:

```java
package com.example.shop.orders;

import java.util.UUID;

public record PlaceOrderCommand(
        UUID orderId,
        String contactEmail,
        String shippingAddress,
        String sku,
        int quantity
) {}
```

The command exists because the service must accept delivery details. Never assume every downstream event or consumer needs a copy of the entire command.

### 6.2. Domain Event Carries Only What Consumers Need

`src/main/java/com/example/shop/orders/OrderPlaced.java`:

```java
package com.example.shop.orders;

import java.util.UUID;

public record OrderPlaced(
        UUID orderId,
        String sku,
        int quantity
) {}
```

This event contains **no** `contactEmail` or `shippingAddress`. `orderId` is an opaque identifier here, yet can still link back to a customer where mapping access exists; never assume it is "completely anonymous". Evaluate `orderId` sharing needs and event retention policies accordingly.

### 6.3. Persistence Port Owned Strictly by `orders`

`src/main/java/com/example/shop/orders/OrderStore.java`:

```java
package com.example.shop.orders;

import java.util.UUID;

interface OrderStore {
    void save(StoredOrder order);
}

record StoredOrder(
        UUID id,
        String contactEmail,
        String shippingAddress,
        String sku,
        int quantity
) {}
```

Both package-private types belong to `orders`. They illustrate that contact data lives in module-owned storage. Never let `billing` import `StoredOrder` or touch `orders`'s internal database/tables directly.

### 6.4. Service Publishes a **Minimal** Event

`src/main/java/com/example/shop/orders/OrderService.java`:

```java
package com.example.shop.orders;

import java.util.Objects;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private final OrderStore store;
    private final ApplicationEventPublisher publisher;

    public OrderService(
            OrderStore store, ApplicationEventPublisher publisher) {
        this.store = store;
        this.publisher = publisher;
    }

    public void place(PlaceOrderCommand command) {
        Objects.requireNonNull(command, "command");

        if (command.orderId() == null
                || command.contactEmail() == null
                || command.contactEmail().isBlank()
                || command.shippingAddress() == null
                || command.shippingAddress().isBlank()
                || command.sku() == null
                || command.sku().isBlank()
                || command.quantity() <= 0) {
            // Never concatenate raw input into exception messages.
            throw new IllegalArgumentException("ORDER_INPUT_INVALID");
        }

        store.save(new StoredOrder(
            command.orderId(),
            command.contactEmail(),
            command.shippingAddress(),
            command.sku(),
            command.quantity()
        ));

        // Do not publish PlaceOrderCommand verbatim.
        publisher.publishEvent(new OrderPlaced(
            command.orderId(), command.sku(), command.quantity()
        ));
    }
}
```

**Limitations:** this service omits transactions/outboxes/reliable delivery, email format validation, and at-rest encryption. Those belong to production contracts, not this fixture lesson alone. The example focuses strictly on **contact in → minimal event out**.

### 6.5. Synthetic Fixtures That Still Discriminate Bugs

`src/test/java/com/example/shop/orders/SafeOrderFixtures.java`:

```java
package com.example.shop.orders;

import java.util.UUID;

final class SafeOrderFixtures {

    static final String SYNTHETIC_EMAIL = "fixture.001@example.test";
    static final String SYNTHETIC_ADDRESS =
            "1 Example Lane, Fictional City";
    static final String SKU = "SKU-TEST-001";

    private SafeOrderFixtures() {}

    static PlaceOrderCommand validCommand() {
        return validCommand(UUID.fromString(
            "11111111-1111-1111-1111-111111111111"));
    }

    static PlaceOrderCommand validCommand(UUID orderId) {
        return new PlaceOrderCommand(
            orderId,
            SYNTHETIC_EMAIL,
            SYNTHETIC_ADDRESS,
            SKU,
            2
        );
    }

    static PlaceOrderCommand invalidEmail(UUID orderId) {
        return new PlaceOrderCommand(
            orderId,
            "",  // Not a modified real email.
            SYNTHETIC_ADDRESS,
            SKU,
            2
        );
    }
}
```

`validCommand()` provides deterministic fixtures convenient for in-memory unit tests. `validCommand(UUID)` lets integration tests supply distinct IDs on shared databases. The email and address are **synthetic**, yet structured enough so if someone accidentally leaks them into events or logs, tests can detect **specific sentinel values**.

**Never use a command's `toString()` as a diagnostic:** Java's default `record` `toString()` prints `contactEmail` and `shippingAddress`, even when synthetic in tests. In production, that same log statement prints real customer data.

## 7. Unit Tests Verifying "Contact Stored Where Owned, Never Published"

A solid privacy test does more than verify `OrderPlaced` was created. It catches regressions when a developer changes the event from:

```java
new OrderPlaced(command.orderId(), command.sku(), command.quantity())
```

to an event type that accidentally adds `contactEmail` or `shippingAddress`.

### 7.1. Assertions Checking Actual Payload and Allowed Field List

`src/test/java/com/example/shop/orders/OrderPrivacyUnitTest.java`:

```java
package com.example.shop.orders;

import static org.junit.jupiter.api.Assertions.*;

import java.lang.reflect.RecordComponent;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import org.junit.jupiter.api.Test;
import org.springframework.context.ApplicationEventPublisher;

class OrderPrivacyUnitTest {

    @Test
    void retainsContactInOwnedStoreButPublishesMinimalEvent() {
        List<StoredOrder> saved = new ArrayList<>();
        List<Object> emitted = new ArrayList<>();
        OrderStore store = saved::add;
        ApplicationEventPublisher events = emitted::add;
        OrderService service = new OrderService(store, events);
        PlaceOrderCommand command = SafeOrderFixtures.validCommand();

        service.place(command);

        assertEquals(1, saved.size());
        assertEquals(command.contactEmail(), saved.get(0).contactEmail());
        assertEquals(command.shippingAddress(),
                saved.get(0).shippingAddress());

        assertEquals(1, emitted.size());
        OrderPlaced event = assertInstanceOf(
                OrderPlaced.class, emitted.get(0));
        assertEquals(command.orderId(), event.orderId());
        assertEquals(command.sku(), event.sku());
        assertEquals(command.quantity(), event.quantity());

        // Schema contract: only minimal fields are published.
        Set<String> allowedFields = Set.of(
                "orderId", "sku", "quantity");
        Set<String> actualFields = new HashSet<>(
                Arrays.stream(OrderPlaced.class.getRecordComponents())
                    .map(RecordComponent::getName)
                    .toList()
        );
        assertEquals(allowedFields, actualFields);

        // Canary: if contact data leaks into event.toString,
        // test FAILS with clearly identifiable synthetic values.
        String eventRepresentation = event.toString();
        assertFalse(eventRepresentation.contains(command.contactEmail()));
        assertFalse(eventRepresentation.contains(command.shippingAddress()));
    }

    @Test
    void validationErrorDoesNotEchoContactOrAddress() {
        PlaceOrderCommand valid = SafeOrderFixtures.validCommand();
        PlaceOrderCommand invalidAddress = new PlaceOrderCommand(
                valid.orderId(),
                valid.contactEmail(),
                "", // Only address field is invalid.
                valid.sku(),
                valid.quantity()
        );
        OrderService service = new OrderService(
                saved -> fail("Invalid input must not be saved"),
                event -> fail("Invalid input must not publish an event")
        );

        IllegalArgumentException failure = assertThrows(
                IllegalArgumentException.class,
                () -> service.place(invalidAddress)
        );

        assertEquals("ORDER_INPUT_INVALID", failure.getMessage());
        assertFalse(failure.getMessage().contains(valid.contactEmail()));
        assertFalse(failure.getMessage().contains(
                SafeOrderFixtures.SYNTHETIC_ADDRESS));
    }
}
```

The first test **does not claim emails may never be stored anywhere**. When shipping genuinely needs email and address, the owning module stores them with proper access, retention, and protection controls. What is guarded here is **not copying contact data into events published to other modules just because it arrived in the command**.

The second test verifies validation errors return an **error code** without interpolating raw inputs into `getMessage()`. It does not prove all logging middleware is safe; test real logger/HTTP layers on their actual paths.

### 7.2. Limits of `event.toString()`

`event.toString()` is **one observation point**, not a JSON serialization test. When production serializes events via Jackson, Avro, or broker serializers, add a serializer-specific contract test:

```java
// When the project uses Jackson ObjectMapper:
String serialized = objectMapper.writeValueAsString(event);

assertThat(serialized)
        .doesNotContain(command.contactEmail())
        .doesNotContain(command.shippingAddress());
```

This snippet is an **illustrative extension inside a test that already has `objectMapper`, `event`, and `command`**, not a standalone class. With Jackson, an even stronger check parses JSON into a tree and asserts the **allowlist of permitted fields**: `orderId`, `sku`, `quantity`. Searching solely for a sentinel string misses encoded or transformed copies of an email leaking out.

Avoid writing `assertFalse(json.contains("@"))` across every payload: it can trigger false positives on benign non-sensitive data. Verify **schema contracts**, forbidden sensitive values, and the exact serialized surfaces your system actually emits.

### 7.3. Running a Negative Probe to Prove What the Test Protects

On a test branch, add `contactEmail` to the event and update the producer to populate it. A test asserting only `orderId`/`sku`/`quantity` may still PASS; the **record-component allowlist** test above must FAIL or force an intentional review. Never keep a contact-exposing change on a production branch.

Restore the minimal event and run both module and integration tests. This is a **negative privacy probe**, not a negative architectural probe: `ApplicationModules.verify()` may still PASS even after a published event gains a PII field.

## 8. Test Diagnostics: Never Let Assertions/Logs Break Safe Data

Many leaks happen when tests fail, not on the happy path.

### 8.1. Logging Patterns That Leak Data

Avoid these patterns whenever objects carry PII/tokens:

```java
// Anti-pattern: record.toString can print raw contact info.
log.info("Incoming order: {}", command);

// Anti-pattern: exception message embeds raw input.
throw new IllegalArgumentException(
    "Invalid email: " + command.contactEmail());

// Anti-pattern: assertion diff prints the entire request.
assertEquals(expectedCommand, actualCommand);

// Anti-pattern: dumping raw env variables for CI debugging.
System.out.println(System.getenv());
```

Some logging frameworks and SQL proxies also print HTTP headers, raw request bodies, or bound SQL parameters. Even when test fixtures are synthetic, production runs the exact same code with real emails and tokens. Never rationalize raw dumps by saying "logs only live in CI".

### 8.2. Replace with Allowlisted Diagnostics

A safe diagnostic class following data minimization:

```java
package com.example.shop.orders;

import java.util.UUID;

public record OrderDiagnostic(
        String eventCode,
        UUID orderId,
        String reasonCode
) {}
```

Usage:

```java
OrderDiagnostic diagnostic = new OrderDiagnostic(
        "ORDER_REJECTED",
        command.orderId(),
        "INVALID_ADDRESS"
);
log.warn("{}", diagnostic);
```

This illustrative snippet assumes `log` and `command` are in scope. Because `orderId` can still link back to a real person via other systems, log access, retention, and masking policies still apply. In some systems, logging an unlinkable request ID or short-lived correlation ID is even safer than a persistent business ID.

### 8.3. A Test Verifying Diagnostic Content

```java
package com.example.shop.orders;

import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;

class OrderDiagnosticTest {

    @Test
    void diagnosticContainsOnlyApprovedMetadata() {
        PlaceOrderCommand input = SafeOrderFixtures.validCommand();
        OrderDiagnostic diagnostic = new OrderDiagnostic(
                "ORDER_REJECTED", input.orderId(), "INVALID_ADDRESS");

        String rendered = diagnostic.toString();

        assertTrue(rendered.contains("ORDER_REJECTED"));
        assertTrue(rendered.contains("INVALID_ADDRESS"));
        assertFalse(rendered.contains(input.contactEmail()));
        assertFalse(rendered.contains(input.shippingAddress()));
    }
}
```

In this unit test, we inspect the **diagnostic object passed to the logger**. To prove real logs do not leak, add an integration test capturing output at the real appender/provider, including filters, exception formatting, and HTTP access logs. Likewise, log-privacy tests should use intentional synthetic canaries rather than real PII.

### 8.4. Logs and Metrics Serve Different Roles

A metric counter like `orders.validation.rejected=1` rarely needs an email or customer ID. Avoid attaching emails, tokens, or high-cardinality order IDs to metric labels; doing so increases privacy risk and bloats metric cardinality.

When request tracing is strictly required, use a request/correlation ID with governed lifetime, access control, and retention — never put raw addresses or phone numbers into default span attributes or exception breadcrumbs.

## 9. Tests with Tokens/Credentials: Goal Is **Zero Real Secrets in Fixtures**

A unit test calling a payment adapter needs neither a real account nor a real API key. The safest pattern injects a **stub gateway** using an unauthenticatable marker:

```java
interface PaymentGateway {
    boolean authorize(String requestId, int amountMinorUnits);
}

PaymentGateway fake = (requestId, amount) -> true;
// No PAYMENT_API_KEY needed in fixtures or test methods.
```

This illustrates an interface/test double wired to the project's adapter. Both `requestId` and amount are synthetic data; unit tests need only distinguish success/failure and side effects.

### 9.1. When Integration Tests Must Call an Authenticated Sandbox

How to organize it:

1. **CI secret manager** supplies short-lived, least-privilege sandbox credentials exclusively for test environments.
2. Never put keys inside `application-test.yml`, Java constants, test snapshots, or Dockerfiles.
3. Test infrastructure reads secrets through standard providers at runtime; never print values or append them to URL query strings.
4. Distinguish **missing configuration** from a test pass: required jobs must fail loudly on missing config rather than auto-disabling with `@Disabled` for a fake green build.
5. Restrict network egress to sandbox endpoints so misconfiguration can never hit production APIs.
6. Rotate/revoke test credentials if ever exposed; deleting from Git HEAD **does not** scrub Git history.

**Clear distinction:** marker `TEST_ONLY_NOT_A_CREDENTIAL` is a committable dummy string, never a real bearer token. A "fake token" shaped like a production secret triggers false positives in scanners or risks accidental use in live environments; stubs needing no token are usually better.

### 9.2. Verify Secrets Never Appear When Tests FAIL

If a sandbox test fails, HTTP clients/servers must never dump `Authorization` headers or token-bearing responses into JUnit XML or stack traces. Configure redaction across:

- HTTP client interceptors.
- Request/response logging.
- Exception handlers and retry wrappers.
- Tracing spans and mock-server request journals.
- CI console output and artifacts.

An effective test injects a **synthetic sentinel** posing as a token in a fake request to confirm the log sanitizer redacts the right field. Never place real secrets inside assertions, because failed assertions print expected/actual values.

## 10. Database and Event Tests: Guard **Leakage Paths** Rather Than Banning Storage

For orders, `orders` may have a legitimate business basis to store delivery emails and addresses. What is improper is copying that contact info into an outbox event broadcast to other modules that do not need it.

### 10.1. Storage and Event Ownership Matrix

| Data | Where it may legitimately appear | Where it must be forbidden or restricted |
| --- | --- | --- |
| `contactEmail` | `orders`/shipping contact tables per contract | `OrderPlaced` broadcast to `billing` needs no email |
| `shippingAddress` | Controlled fulfillment storage | Structured logs, JUnit snapshots, billing events |
| `orderId` | Order storage and events referencing the order | Avoid unbounded exposure in unnecessary telemetry |
| Payment credentials | Provider secret store or gateway runtime | Source/test fixtures, outboxes, query strings, CI reports |
| `sku`/`quantity` | Events when consumers need them | Never assume universally non-sensitive across every domain |

**Data minimization is a contract property.** Do not merely "mask the email string when printing" — strip unneeded fields from events right at the producer.

### 10.2. Illustrative SQL Schema with Owned Storage and Minimal Outbox

```sql
CREATE TABLE customer_orders (
    id UUID PRIMARY KEY,
    contact_email VARCHAR(320) NOT NULL,
    shipping_address TEXT NOT NULL,
    sku VARCHAR(64) NOT NULL,
    quantity INTEGER NOT NULL
);

CREATE TABLE order_outbox (
    event_id UUID PRIMARY KEY,
    order_id UUID NOT NULL REFERENCES customer_orders(id),
    event_type VARCHAR(80) NOT NULL,
    payload JSONB NOT NULL
);
```

This is an example schema, not a requirement imposed by Spring Modulith. `customer_orders` holds contact info because the illustrative domain handles shipping; `order_outbox.payload` for `OrderPlaced` needs **none** of those contact fields. If your project uses the Event Publication Registry or a custom outbox, test your project's real event storage.

### 10.3. Integration Test Inspecting Outbox Payloads

When a **real production implementation** has transactions/outboxes, add a test checking:

```java
// Pseudocode inside an integration test with applicationService and jdbc.
var command = SafeOrderFixtures.validCommand(UUID.randomUUID());
applicationService.place(command);

String payloadJson = jdbc.queryForObject(
    "SELECT payload::text FROM order_outbox "
        + "WHERE order_id = ? AND event_type = ?",
    String.class,
    command.orderId(),
    "OrderPlaced"
);

assertThat(payloadJson).isNotNull();
assertThat(payloadJson).doesNotContain(command.contactEmail());
assertThat(payloadJson).doesNotContain(command.shippingAddress());
```

This is **pseudocode referencing undeclared variables/infrastructure**, not runnable verbatim because `OrderService` in Section 6 calls only `ApplicationEventPublisher` and `OrderStore` without writing to an outbox. In a real project, use your actual service/serializer/outbox, assert the **payload field allowlist**, and verify transaction state.

**Important:** never use this test to claim "at-rest encryption" or "full personal-data compliance". It verifies one specific contract: **contact info does not leak into outbox payloads**.

### 10.4. Snapshots and DB Dumps Do Not Automatically Become Safe Because of Rollback

`@Transactional` rollback at test end deletes DB rows, yet never erases information already written into:

- SQL parameter logs.
- Testcontainers startup/driver logs.
- Stack traces and JUnit XML.
- Snapshot files generated during tests.
- HTTP/broker artifacts.

If diagnostic DB dumps are ever captured during tests, capture them solely with **synthetic data**, under strict access/retention limits; never commit or upload raw dumps by default.

## 11. `@ApplicationModuleTest` Verifying Event Contracts Never Leak Contact Info

In Spring Modulith, `orders` module tests can invoke the real `OrderService` through the Spring container and observe published `OrderPlaced` events. This catches service edits that leak contact fields from commands into events.

### 11.1. Test-Only Configuration Holding No Sensitive Data

`src/test/java/com/example/shop/orders/OrderPrivacyModuleConfig.java`:

```java
package com.example.shop.orders;

import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Primary;

@TestConfiguration(proxyBeanMethods = false)
class OrderPrivacyModuleConfig {

    @Bean
    @Primary
    OrderStore noOpOrderStore() {
        // This module test checks only event contracts, not DB persistence.
        return order -> {};
    }
}
```

The stub stores no contact data in singleton beans or static lists. When DB/persistence checks are needed, use a dedicated integration test with proper isolation. `@Primary` selects the bean in simple setups; when projects have colliding bean names, custom configurations, or bean replacement rules, adapt for your Spring Boot version.

### 11.2. Module Test Invoking Service and Using `PublishedEvents`

`src/test/java/com/example/shop/orders/OrderEventPrivacyModuleTest.java`:

```java
package com.example.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;

import java.lang.reflect.RecordComponent;
import java.util.Arrays;
import java.util.Set;
import java.util.stream.Collectors;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.annotation.Import;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
@Import(OrderPrivacyModuleConfig.class)
class OrderEventPrivacyModuleTest {

    @Autowired
    OrderService service;

    @Test
    void publishesOnlyApprovedFields(PublishedEvents published) {
        PlaceOrderCommand input = SafeOrderFixtures.validCommand();

        service.place(input);

        // An event collected by Spring, not a manually constructed assertion object.
        assertThat(published.ofType(OrderPlaced.class))
                .anySatisfy(event -> {
                    assertThat(event.orderId()).isEqualTo(input.orderId());
                    assertThat(event.sku()).isEqualTo(input.sku());
                    assertThat(event.quantity()).isEqualTo(input.quantity());

                    assertThat(event.toString())
                            .doesNotContain(input.contactEmail())
                            .doesNotContain(input.shippingAddress());
                });

        // Schema allowlist protects even if a new PII field is introduced.
        Set<String> actualFields = Arrays.stream(
                OrderPlaced.class.getRecordComponents())
            .map(RecordComponent::getName)
            .collect(Collectors.toSet());

        assertThat(actualFields)
                .containsExactlyInAnyOrder(
                        "orderId", "sku", "quantity");
    }
}
```

**Two assertions with distinct jobs:** `PublishedEvents` proves the service actually published an event matching the contract. Reflection/allowlist verifies the event type exposes only approved fields. Asserting solely on `event.toString()` does not replace testing the real JSON/Protobuf serializer if events cross a broker.

`anySatisfy` proves only **at least one matching event**, not that exactly one event occurred or that every other event in the module is safe. When the contract requires exactly one event, add a count assertion matching your Spring Modulith API/version; inspect other events

### 11.3. Separating Privacy from Module Dependency Verification

Structural test:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTest {

    @Test
    void verifiesModuleDependencies() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ApplicationModules.verify()` checks dependencies/module APIs recognized by Spring Modulith — for example, `billing` does not illegally import `orders.internal`. Yet if public `OrderPlaced` adds `contactEmail`, dependencies remain valid and structural verification **PASSES**. Privacy violations require dedicated contract/serializer/logging/DB tests.

**Never "fix" a privacy leak by widening `@NamedInterface` or `allowedDependencies`.** That only grants more modules access to sensitive data, defeating containment. Fix the event schema/producer and data ownership inside the right module.

### 11.4. A Safe Event Workflow

```mermaid
flowchart TD
    IN["Command: orderId + synthetic contact + SKU"] --> O["orders service"]
    O --> DB["orders-owned storage: contact only if truly needed"]
    O --> EV["OrderPlaced: orderId + SKU + quantity"]
    EV --> PUB["PublishedEvents assertion / event bus"]
    PUB --> B["billing consumer: minimal data"]
    EV --> CHECK{"PII field in event?"}
    CHECK -->|"Yes"| FAIL["Privacy contract test FAIL"]
    CHECK -->|"No"| PASS["Privacy contract PASS"]
```

If `billing` genuinely needs contact info for a legitimate use case, never "sneak" full contact fields onto a broadcast event. Review the data-sharing contract: use a purpose-scoped API, time-limited token/capability, or a dedicated event restricted to authorized subscribers with access controls. Tests must still prove only authorized parties receive the data.

## 12. Using Sentinels in Fixtures to Catch Potential Leaks

A fixture value like `"x"` is hard to spot inside logs or payloads. A **synthetic sentinel** should be distinctive enough to search accurately while worthless outside tests:

```text
contactEmail:     fixture.001@example.test
shippingAddress:  1 Example Lane, Fictional City
secretMarker:     TEST_ONLY_NOT_A_CREDENTIAL
```

**Never use a real token as a sentinel.** A failing test can print the exact value it detects. Using a fictional marker lets scanners catch leaks without exposing real sensitive data in reports.

### 12.1. Contract Testing Across Multiple "Sinks"

| Sink | How tests observe it | Key assertion |
| --- | --- | --- |
| Public event object | `PublishedEvents` | Event has no contact fields |
| Serialized event JSON | Production serializer | Field allowlist; no raw synthetic contact |
| Structured audit | Fake audit sink or test appender | Only approved reason codes/IDs |
| Validation exceptions | `assertThrows` and message | No contact/tokens interpolated in message |
| Outbox payload | DB query by event/order ID | Payload has no contact fields/values |
| HTTP error responses | Web test against real controller | Never returns raw request body/PII |
| Broker/dead-letter | Adapter test with sandbox/test broker | Never emits sensitive fields outside policy |
| CI test reports | Post-build artifact scan | No sentinel contact/secret in reports |

Never rely on a single "email-looking string" regex to claim every leak is blocked. Data can be URL-encoded, Base64-encoded, JSON-escaped, hashed/tokenized, or embedded in binary artifacts. A strong privacy gate combines **schema allowlists**, **tests on each real emission sink**, and **CI-level scanning**.

### 12.2. Negative Leak Tests Must Prove They Turn Red

On an experimental branch, temporarily introduce a leak along one path:

```java
// Intentional anti-pattern on test branch:
log.info("Placing order {}", command);
```

Because `command` holds contact data, the appender/test output containing the sentinel must be caught by the gate. If it still PASSES, check logging levels, whether the appender captures the right logger/thread, and whether the CI scanner inspects the right reports/artifacts.

**Never merge sensitive log lines.** Restore diagnostics to approved codes/IDs only. The goal is not generating real data to "stress-test the scanner harder", but proving the scanner catches reproducible leaks using **synthetic fixtures**.

### 12.3. Additional Cases Worth Testing

- Exception handlers logging stack traces alongside `request.toString()`.
- JDBC proxies configured to log bound SQL parameters.
- Retry wrappers logging raw requests on every failed attempt.
- Broker adapters writing payloads into dead-letter records.
- Mock HTTP servers retaining full request journals.
- Snapshot matchers printing entire expected/actual objects in diffs.

Testing only happy-path events misses all of the **failure-only** leakage paths above.

## 13. CI: Block Sensitive Data at Both Source and Artifacts

Three complementary layers of defense do not replace one another:

1. **Pre-commit:** inspect fixtures, resource files, and credentials so real data never enters Git.
2. **During test execution:** enforce log/event/DB/exception contracts; block tests from contacting production services.
3. **Before sharing artifacts:** restrict uploads, scan/sanitize formats, and enforce access/retention controls.

### 13.1. Do Not Scan Source Code Alone

Source scanning catches hardcoded keys, private keys, or credential-shaped strings, yet misses a service **printing a secret loaded from the environment at runtime**. Runtime artifact scanning catches synthetic contact sentinels appearing in JUnit XML, yet may miss encodings or unprinted sinks. You need **both static secret scanning and runtime privacy assertions**.

### 13.2. Purpose-Driven CI Flow Pattern

```text
Pull request:
  (1) Scan tracked source + test resources for leaked secrets
  (2) Verify test environment cannot reach production endpoints
  (3) Run structural test: ApplicationModules.verify()
  (4) Run privacy-focused unit & @ApplicationModuleTest tests
  (5) Run event/DB/HTTP integration tests in isolated environment
  (6) Scan/sanitize generated logs & reports using safe canaries/policies
  (7) Upload only approved artifacts with access controls + retention
  (8) Required checks must FAIL on any violated privacy gate
```

Dedicated secret/DLP scanners can be configured per organization — scanning token patterns, private keys, high-entropy strings, repository policies, and narrow allowlists for reviewed **synthetic fixtures**. Never "allowlist all of `src/test`" merely because test data lives there. Allowlists must be narrow, justified, and never mask real secrets.

### 13.3. Example Synthetic Canary Check on JUnit Reports

Suppose Linux CI runs Maven and produces `target/surefire-reports`. An **illustrative check** (not a full DLP scanner):

```bash
./mvnw -B verify

# FAIL if the contact sentinel string appears inside test reports,
# e.g., from an assertion diff or log dump printing the raw fixture.
if grep -R -F -q 'fixture.001@example.test' target/surefire-reports; then
  echo 'Privacy gate failed: contact fixture leaked into test reports.'
  exit 1
fi
```

This illustrative command assumes the reports directory exists; projects may use Gradle, Failsafe, or custom report paths. On multi-module Maven builds, scan **every module's reports**; on Gradle, scan matching `build/test-results`/report paths. `grep` over XML/HTML is only a canary check; it misses binary artifacts, encoded variants, and other log streams. Scanners must also account for **synthetic values intentionally printed inside logging unit tests**: separate internal logger-test output from public uploads and assert redaction directly in tests.

**Never upload raw reports before scanning.** If a scanner detects real sensitive data, CI must halt artifact publication and trigger leak-response procedures — printing only the message and file path needed, never echoing the discovered secret itself.

### 13.4. Required Checks Must Never "Fake Green"

Avoid:

```bash
# Never use in a quality gate:
./mvnw verify || true
./gradlew check --continue   # Not a substitute for checking exit codes.
```

Gradle's `--continue` still exits non-zero when a task fails, yet **never** treat it as an error-ignoring mechanism or flakiness workaround. Options that actually swallow failures — `ignoreFailures`, shell `|| true`, CI `continue-on-error: true`, or skipping tests — strip quality gates of meaning.

Maven/Gradle:

```bash
# Maven build lifecycle:
./mvnw -B verify

# Or Gradle with JUnit Platform and custom tasks wired into check:
./gradlew --no-daemon check
```

Maven `verify` runs `*IT` integration tests only if Failsafe/lifecycle is configured. Gradle `check` runs custom `integrationTest` tasks only when wired into the task graph. In multi-project builds, target the subprojects containing structural/privacy tests and inspect JUnit reports so critical tests are never silently missed.

### 13.5. Access Control and Retention Are Part of Test Quality

Even with synthetic data, artifacts can include stack traces exposing internal infrastructure configuration. CI should:

- Restrict who can view/download logs and artifacts.
- Never auto-attach everything under `target/` or `build/` to public issues.
- Enforce bounded retention; avoid "keep forever" defaults.
- Never leak secrets into workflow outputs, cache keys, or command-line arguments visible in logs.
- Maintain a revoke/rotate procedure if any real secret is ever exposed.

**Goal:** a failing test must never become a new disclosure channel for sensitive data.

## 14. Decision Matrix: Where to Hide, What to Keep So Tests Still Catch Bugs?

A frequent mistake is "hiding everything" by setting fields to `null` or `"***"` right inside input fixtures. Tests then stop exercising real validation/behavior or miss bugs that occur only on format-valid inputs.

| Testing goal | Given to use | What NOT to do | Key assertion |
| --- | --- | --- | --- |
| Email validation | `fixture.001@example.test` and one malformed string | Real emails or always faking `"x"` | Valid passes; invalid rejected |
| Billing event contract | Command with synthetic email/address | Stripping contact before calling service | Event has **no** contact even though command did |
| PII-free exceptions | Synthetic email with clear marker triggering invalid input | Using real email "to test logging" | Error code excludes sentinel |
| Structured logs | Synthetic email/address + dedicated audit appender | Printing full command for easy debugging | Only approved metadata logged |
| Serialized events | Event emitted by production service | Manually serializing a "clean" object outside service | JSON/Avro fields match allowlist |
| Outbox privacy | Synthetic contact in DB + scoped event ID | Using production dumps | Outbox payload excludes contact |
| Redacted failure artifacts | Test forced to FAIL on a controlled sink | Putting raw tokens into tests | CI emits no sentinels into artifacts |
| Retry/duplicate events | Event with stable ID/payload, no extra contact info | Generating fresh contact/tokens per redelivery | Retries leak no extra data |
| Secret injection | Stub provider or sandbox key from secret manager | Committing secrets into resource files | Secrets stay out of logs/reports |

In "no leak" tests, **the synthetic email is an intentional canary**, not something to strip from fixtures before invoking the service. Stripping it upfront stops the test from proving the service protects contact info when receiving real production inputs.

### 14.1. Masking vs. Redaction by Purpose

If a product requirement displays a masked email on an authorized screen, test the **masking function** with synthetic inputs and exact expected output. If the requirement is **internal logs containing no emails**, favor full redaction over partial masking.

Example redaction helper:

```java
final class SafeRedaction {

    private SafeRedaction() {}

    static String contactForLogs(String rawEmail) {
        return rawEmail == null ? "[CONTACT_MISSING]" : "[REDACTED_EMAIL]";
    }
}
```

Test:

```java
@Test
void redactionNeverIncludesRawEmail() {
    String synthetic = "fixture.001@example.test";
    String redacted = SafeRedaction.contactForLogs(synthetic);

    assertEquals("[REDACTED_EMAIL]", redacted);
    assertFalse(redacted.contains(synthetic));
}
```

These two snippets illustrate code placed in same-package test-support classes with JUnit assertion imports. In systems with many sensitive fields, **log approved fields explicitly from the start** rather than calling `toString()` on whole objects and hoping a regex catches every secret.

### 14.2. Pseudonymization Must Govern Linkability

For analytics tests needing multiple events for the **same fictional person**, use a consistent synthetic customer ID across related events. There is no need to copy and hash a real customer ID. Whenever transformed production data is mandated under an approved process, verify:

- Which quasi-identifiers survive transformation?
- Does a reversal mapping table exist, and who controls it?
- Can emails/phones be brute-forced from digests?
- How are HMAC/encryption keys managed outside Git?
- Can the transformed dataset combine with logs/CRM to re-identify individuals?
- Who approved the purpose, scope, retention, and access?

Never treat a deterministic transformation as proof of "absolute anonymization".

## 15. Anti-Patterns and Remedies

| Anti-pattern | Specific risk | Fix |
| --- | --- | --- |
| Copying production customer row into test fixtures | PII enters Git/PRs | Build synthetic rows from factories |
| Changing only email while keeping real address/orders | Re-identification via quasi-identifiers | Generate independent synthetic contact/IDs |
| Using a production `UUID` assuming it is anonymous | ID remains linkable across systems | Mint IDs inside tests |
| Logging `PlaceOrderCommand` directly | `record` `toString()` prints contact info | Approved structured diagnostics |
| Exception `"Invalid: " + input` | Error/CI reports expose data | Error codes and safe context |
| Snapshotting whole HTTP requests | Raw bodies/headers enter artifacts | Allowlist snapshots; strip secrets |
| Publishing entire command as an event | Unrelated modules receive PII | Minimal event DTOs |
| Unit tests using only `"***"` in email fields | Fails to test valid email path | Format-valid synthetic canary email |
| Committing SHA-256 of real emails | Hash brute-forcing/matching | Synthetic emails or governed schemes |
| Hardcoding sandbox keys in `application-test.yml` | Secrets leak into Git | CI secret manager, least privilege |
| Putting secrets in assertion expected/actual | JUnit diffs print secrets on FAIL | Assert metadata/codes without raw secrets |
| Disabling SQL logs locally while CI logs full bindings | PII hits CI console | Audit CI logging configs |
| Enabling raw HTTP logging on test errors | `Authorization` headers saved | Sanitized logging; test error paths |
| Assuming `@Transactional` erases logs/dumps | DB rollback never scrubs artifacts | Check each sink and retention |
| Using `@DirtiesContext` to "clear a privacy leak" | Resets context only, not Git/reports | Fix fixtures and leakage paths |
| Scanner allowlists entire test folder | Real secrets slip through | Narrow, reviewed allowlists |
| CI uploads raw `build/` before scanning | Reports contain leaked data | Scan/sanitize prior to upload |
| Running only `ApplicationModules.verify()` | Misses payload/log leaks | Add privacy unit/module/integration gates |

### 15.1. If a Real Secret Was Ever Committed

Never simply overwrite the secret in a new commit and consider it resolved. Depending on organizational incident procedures, **revoke/rotate the secret**, audit access logs, inspect published artifacts/logs, address Git history, and document the incident. Rewriting Git history does not erase clones or already-uploaded CI artifacts.

Never paste the real secret itself into incident tickets or chat messages. Share **secret type, blast radius, path/commit, and revocation status** instead of plaintext.

## 16. Focused Exercise: Building a Privacy Regression Gate

**Context:** `ShopApplication` where `orders` accepts contact info and publishes `OrderPlaced` to `billing`. Never use production dumps, real emails, real phone numbers, or real credentials.

### Part A — Identify Data That Must Be Hidden

1. List fields of `PlaceOrderCommand` and mark `contactEmail` and `shippingAddress` as contact data.
2. Explain why `billing` does not need those two fields to process `OrderPlaced` in this example.
3. Write the event allowlist: only `orderId`, `sku`, and `quantity`.
4. Specify where `orders` may retain contact info by purpose, access, and retention, and where it is **forbidden** to appear.

**Submission evidence:** Source → sink → allow/deny policy table.

### Part B — Write Synthetic Fixtures with Sentinels

1. Create `SafeOrderFixtures` with email `fixture.001@example.test` and address `1 Example Lane, Fictional City`.
2. Include one valid case and one invalid address/email case.
3. Ensure fixtures never read PII from production environments or dumps.
4. Allocate distinct order IDs for integration scenarios sharing a DB.
5. Explain why fixed synthetic emails can be reused in unit tests while raw production customer IDs cannot.

**Submission evidence:** Fixture class and a brief note explaining synthetic fields.

### Part C — Protect Services and Events

1. Implement `OrderService` accepting contact commands yet publishing only `OrderPlaced(orderId, sku, quantity)`.
2. Write `OrderPrivacyUnitTest` verifying contact data stays in the owned store stub and never enters the event.
3. Use reflection or a serializer contract test to assert the **event allowlist**.
4. Verify invalid inputs never interpolate email/address into exception messages.
5. On a test branch, intentionally add a contact field to the event; confirm the privacy test turns red, then revert.

**Submission evidence:** Unit test PASSING on clean code and FAILING when the event leaks contact info.

### Part D — Verify Spring Modulith and Runtime Sinks

1. Write an `@ApplicationModuleTest` invoking the real service and asserting with `PublishedEvents`.
2. If production uses an outbox, query serialized payloads and assert no contact data or non-allowlisted fields appear.
3. If the app writes real audit/logs, capture output via an appender/test harness and verify no raw sentinels appear.
4. If calling payment/email providers, use fakes/sandboxes and guarantee zero production traffic.
5. Run `ApplicationModules.of(ShopApplication.class).verify()`, explaining why architectural tests do not replace privacy tests.

**Submission evidence:** Module event contract test and at least one meaningful runtime-sink test.

### Part E — Verify CI Artifacts

1. Add static secret scanning/fixture review to the pull-request workflow.
2. Run the full suite including privacy unit/module/integration tests.
3. Check JUnit reports/logs to confirm no raw synthetic contact sentinels leaked.
4. Run a negative leak probe on a test branch (logging the command) and prove the gate FAILS.
5. Upload only reviewed/sanitized artifacts with explicit viewer permissions and retention.
6. Verify required checks execute without skipping tests or swallowing exit codes.

**Submission evidence:** Test report/required-check evidence with file paths and executed test counts, without putting raw secrets into screenshots or reports.

### Acceptance Checklist

- [ ] Zero real PII or secrets in Java fixtures, YAML, SQL seeds, JSON, or snapshots.
- [ ] Test emails/addresses/IDs are synthetic, with positive/negative cases able to catch validation bugs.
- [ ] No random phone numbers that could belong to real people are used for SMS/calls.
- [ ] Redaction, masking, pseudonymization, and encryption are applied appropriately for their purposes.
- [ ] Real-email hashes or production UUIDs are never treated as anonymized data.
- [ ] Public events contain only allowlisted fields, never publishing entire commands or aggregates.
- [ ] Unit tests confirm canary values never leak into events or exceptions.
- [ ] `@ApplicationModuleTest` verifies events really published by Spring.
- [ ] When serializers/outboxes exist, tests inspect real payloads rather than `toString()` alone.
- [ ] Logging/error paths never dump raw requests, headers, SQL bindings, or secrets.
- [ ] DB/test infrastructure never targets production; test data has proper isolation/retention.
- [ ] CI secret scanning and runtime artifact checks are deliberately configured.
- [ ] Raw artifacts containing protected info are never uploaded.
- [ ] Both `ApplicationModules.verify()` and privacy/integration tests run in the quality gate.
- [ ] Negative probes confirm the privacy gate turns red when events/logs leak contact info.

## 17. Self-Check Questions

1. Why does replacing a real email with a UUID while keeping real address and transaction timestamps still pose re-identification risks?
2. What is the difference between synthetic fixtures and pseudonymized production data?
3. Why is `sha256(email)` insufficient to declare a record anonymous?
4. Why should tests use `fixture.001@example.test` instead of real emails or simply `"***"`?
5. With `PlaceOrderCommand` carrying contact info, why shouldn't the entire command be published as `OrderPlaced`?
6. Is asserting that `event.toString()` omits the email sufficient to verify JSON serialization?
7. Why can structural `ApplicationModules.verify()` still PASS after `OrderPlaced` adds a `contactEmail` field?
8. Through which paths can secrets leak even when a DB test rolls back?
9. Is it acceptable to hardcode a sandbox API key in `application-test.yml` because it is "not a production key"? Why or why not?
10. When CI uploads JUnit XML, what data can end up inside assertion diffs or exception messages?
11. Is a privacy test using synthetic emails considered safe if it still sends real outbound SMTP messages?
12. Why does `grep` on test reports not replace schema allowlists and secret scanning?
13. If `OrderStore` legitimately stores contact info while published events exclude it, which data-minimization boundary is being verified?
14. When a real secret is found in repository history, why is deleting the secret line in a new commit insufficient?
15. What negative probe would you build to prove the event privacy gate FAILS when a developer adds an email field to a DTO?

**Key Takeaway:** "Hiding sensitive information in fixtures" begins with **keeping real data out of tests**, followed by **preventing contact/credential data from leaking into sinks that do not need them**. Use synthetic fixtures with clear canaries, redaction for logs, event schema allowlists, and dedicated tests across serializers, outboxes, exceptions, and CI artifacts. In Spring Modulith, `@ApplicationModuleTest` with `PublishedEvents` protects event contracts while `ApplicationModules.verify()` protects module boundaries; together with runtime privacy tests and CI required checks, they form an effective defense against regressions.
