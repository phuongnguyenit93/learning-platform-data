# Supplying External Data to Domain Rules Through an Appropriate Dependency Point

This lesson belongs to the **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED** module — **Learning to organize software using layered architecture**, in the **Business Layer** chapter. The focus is on how to feed data owned by an external system into a business rule while preserving boundaries among domain, application, and infrastructure. The domain may need data about exchange rates, credit scores, taxes, shipping, or status from another system. How that data is retrieved should be placed at an intentional dependency point.

## 1. Why do domain rules need external data?

Business rules sometimes depend on an event or information the application does not own itself. Examples:

- An order can only be shipped when the carrier confirms the route is still available.
- A foreign-currency transaction needs the exchange rate effective at pricing time.
- A credit application needs to combine internal payment history with a risk tier provided by an external credit bureau.
- A tax amount needs to apply the tax rate published by a tax authority or tax service.

That information may come from an HTTP API, message broker, shared database, internal service, or periodically synced data source. Regardless of where the source lives, the domain rule must still be expressed in business language. For instance, the domain needs to know "credit risk tier," "applicable exchange rate," or "valid shipping quote"; the domain does not need to know endpoint URLs, JSON responses, table names, or vendor SDKs.

Before designing, distinguish three things:

1. **External data:** information fetched from a source outside the current domain's ownership.
2. **Business meaning of the data:** concepts and data types the domain rule needs to use, such as **RiskAssessment** or **ExchangeRate**.
3. **Retrieval mechanism:** HTTP client, SQL query, message consumer, cache, or specific SDK.

Only the second belongs in the domain model. The third belongs in infrastructure. Application or a domain service coordinates using the retrieval contract depending on who owns that responsibility.

## 2. Design principles for dependency points

When a domain rule needs external data, keep these principles in mind:

- **The domain expresses its need using business concepts.** For example, **RiskAssessmentReader** or **ExchangeRateSource** carries clearer meaning than a generic interface named **HttpClient**.
- **Source code dependency points toward the right abstraction.** Domain or application defines the contract it needs; an adapter in infrastructure implements that contract.
- **Keep vendor details out of the domain.** Never pass a vendor's DTO, **WebClient**, **RestTemplate**, JDBC connection, or vendor SDK into domain rules.
- **Do not turn entities into network clients.** An entity should protect its own state and behavior; never make API calls inside getters, constructors, or business methods.
- **External data needs timing and reliability context.** Values can expire, change, or be unreachable. Rules must know which data they are using and whether that data is still valid.

Two organizational approaches are common. In the first, application retrieves data beforehand and passes a normalized domain value into the domain rule. In the second, the domain owns a port expressing the capability to fetch information needed by a business policy. Which one to choose depends on who coordinates retrieval and which concepts truly belong to domain language.

## 3. Common approach: application fetches data and passes it to domain

Suppose a business evaluates a credit limit request. The decision depends on internal customer info, requested amount, and a risk tier supplied by an external credit scoring service.

The application service orchestrates the use case: loads the customer, requests risk data, converts external data into domain types, invokes the approval policy, and saves the outcome. The domain policy accepts required inputs as parameters and executes rules deterministically.

### Business data model

Example of normalized domain types:

~~~java
public enum RiskBand {
    LOW, MEDIUM, HIGH
}

public record RiskAssessment(
        RiskBand band,
        Instant assessedAt,
        Instant validUntil,
        String reference
) {
    public boolean isValidAt(Instant time) {
        return !time.isBefore(assessedAt)
                && time.isBefore(validUntil);
    }
}
~~~

**RiskAssessment** expresses only information the domain understands: risk tier, assessment timestamp, validity window, and reference ID for traceability. It contains no JSON field names or vendor-specific response types.

The domain policy can accept that data:

~~~java
public final class CreditApprovalPolicy {
    public CreditDecision evaluate(
            Customer customer,
            Money requestedAmount,
            RiskAssessment assessment,
            Instant evaluatedAt) {

        if (!assessment.isValidAt(evaluatedAt)) {
            throw new ExpiredRiskAssessmentException();
        }

        if (assessment.band() == RiskBand.HIGH) {
            return CreditDecision.rejected("RISK_TOO_HIGH");
        }

        if (requestedAmount.isGreaterThan(customer.availableCredit())) {
            return CreditDecision.rejected("CREDIT_LIMIT_EXCEEDED");
        }

        return CreditDecision.approved();
    }
}
~~~

This is an abbreviated example; **Money**, **Customer**, **CreditDecision**, and exceptions are assumed to be existing business types. The key point is that the policy receives only the values needed to make a decision. It has no knowledge of which service supplied the data.

### Retrieval port in application

If the use case is responsible for deciding when to fetch risk data, application can define a port:

~~~java
public interface RiskAssessmentReader {
    RiskAssessment readFor(CustomerId customerId);
}
~~~

An infrastructure adapter implements this port. For example, the adapter calls the credit scoring service over HTTP and converts the vendor's response into **RiskAssessment**:

~~~java
@Component
public class HttpRiskAssessmentAdapter implements RiskAssessmentReader {
    private final RiskProviderClient client;

    public HttpRiskAssessmentAdapter(RiskProviderClient client) {
        this.client = client;
    }

    @Override
    public RiskAssessment readFor(CustomerId customerId) {
        RiskProviderResponse response = client.fetch(customerId.value());

        return new RiskAssessment(
                mapRiskBand(response.riskCode()),
                response.assessedAt(),
                response.validUntil(),
                response.referenceId());
    }
}
~~~

**RiskProviderClient** and **RiskProviderResponse** are infrastructure details. The **mapRiskBand** function translates the vendor code into a domain concept; if an unsupported new code appears, the adapter must treat it as an unrecognized result instead of guessing a risk tier.

The application service orchestrates the steps:

~~~java
@Service
public class ReviewCreditApplicationService {
    private final CustomerRepository customers;
    private final RiskAssessmentReader riskReader;
    private final CreditApprovalPolicy policy;
    private final CreditDecisionRepository decisions;
    private final Clock clock;

    public ReviewCreditApplicationService(
            CustomerRepository customers,
            RiskAssessmentReader riskReader,
            CreditApprovalPolicy policy,
            CreditDecisionRepository decisions,
            Clock clock) {
        this.customers = customers;
        this.riskReader = riskReader;
        this.policy = policy;
        this.decisions = decisions;
        this.clock = clock;
    }

    public CreditDecision review(
            CustomerId customerId,
            Money requestedAmount) {
        Customer customer = customers.getRequired(customerId);
        RiskAssessment assessment = riskReader.readFor(customerId);

        CreditDecision decision = policy.evaluate(
                customer,
                requestedAmount,
                assessment,
                clock.instant());

        decisions.save(customerId, decision, assessment.reference());
        return decision;
    }
}
~~~

In this example, **Clock** is injected so the evaluation timestamp can be controlled in tests. Storing the decision alongside the reference ID enables tracing the data used. In real applications, transaction boundaries for reads/writes must be clearly defined, and database transactions should not be held open while waiting on a remote API unless necessary.

### Dependency flow and call flow

~~~mermaid
flowchart TD
    A[ReviewCreditApplicationService] -->|uses| P[RiskAssessmentReader]
    A -->|calls| D[CreditApprovalPolicy]
    I[HttpRiskAssessmentAdapter] -->|implements| P
    I --> V[RiskProviderClient]
    D --> M[RiskAssessment]
~~~

At runtime, application calls **RiskAssessmentReader**; Spring can inject **HttpRiskAssessmentAdapter** as the implementation. In source code, both the adapter and application depend on the interface. The domain policy receives **RiskAssessment** as a normalized value. HTTP calls live inside the adapter, while credit decisions live inside the domain.

The advantage of this approach is that domain rules are easy to test and perform no I/O. You can pass a sample **RiskAssessment** into **CreditApprovalPolicy** to test every decision branch without booting Spring or mocking the network.

## 4. When should the domain own the port?

Sometimes fetching data is part of the domain policy's own language. For instance, a currency conversion policy may be defined as "convert using the exchange rate effective at transaction time." If callers should not independently choose the rate source or selection logic, the domain can own an interface expressing that need:

~~~java
public interface ExchangeRateSource {
    ExchangeRate rateFor(
            CurrencyPair pair,
            Instant effectiveAt);
}
~~~

A domain service can use the port:

~~~java
public final class CurrencyConversionService {
    private final ExchangeRateSource rateSource;

    public CurrencyConversionService(ExchangeRateSource rateSource) {
        this.rateSource = rateSource;
    }

    public Money convert(Money amount, Currency target, Instant at) {
        CurrencyPair pair = new CurrencyPair(
                amount.currency(), target);
        ExchangeRate rate = rateSource.rateFor(pair, at);
        return rate.convert(amount);
    }
}
~~~

An infrastructure adapter implements **ExchangeRateSource** by calling a rate service, reading synced data, or querying a managed source. The domain knows only the contract and the **ExchangeRate** type.

This approach works well when selecting the rate is part of business policy and every caller must adhere to the same definition. Still, having a port in the domain does not mean entities should make network calls themselves. When I/O is needed, perform it through a replaceable, testable domain service or coordinating component. Consider latency, timeouts, and transactions since the call may be a remote operation.

Whether to place the interface in domain or application has no single fixed answer:

| Question | Port in Application | Port in Domain |
|---|---|---|
| Who decides when to fetch data? | Use case / application service | Policy or domain service owning the need |
| What does the contract describe? | An orchestration step of the use case | A capability or concept in business language |
| What does the domain receive? | Already fetched and normalized values | Can call the port via a domain service to retrieve values |
| Suitable when | Application proactively gathers data before calling rules | Retrieval is an inseparable part of the domain policy |

Do not place ports in the domain just because you want all interfaces in the innermost layer. Nor should you push every contract out to application if it truly describes a concept owned by the domain. Place the abstraction where the responsibility and language best fit defining the contract.

## 5. How should external data be controlled?

External data is not always accurate, fresh, or available. A domain rule must know the conditions for using that data.

### Timestamp and validity window

An exchange rate, shipping quote, or credit assessment usually has a creation timestamp and a validity period. Do not store just a bare number while ignoring its context. Consider representing:

- When the data source produced the value.
- When the application received or used the data.
- Validity duration or expiration policy.
- Reference ID, version, or source if auditability is needed.

The rule must decide which timestamp to use when checking validity. For example, a transaction may have to use the exchange rate at settlement time rather than when the system sent the request. This must be specified in business policy.

### Missing data and retrieval failures

The following scenarios should not be lumped together:

| Scenario | Meaning | Possible Handling |
|---|---|---|
| Data not found | Source responded validly, but no matching record exists | Reject, request supplementary info, or route to manual review |
| Expired data | Data exists but is no longer eligible for use | Refresh or return pending status |
| Timeout / connection lost | Unknown whether source can return a result | Bounded retry, use valid cache, or transition to pending status |
| Unrecognized data | Schema or status code changed unexpectedly | Log integration error and do not guess |
| Business rejection outcome | Source explicitly replied that criteria were not met | Apply corresponding rejection rule |

In particular, a credit scoring service timeout does not mean the customer is high risk. Those are two distinct events and can lead to two different business outcomes—such as "unable to decide yet" instead of "rejected."

### Caching and stale data

Caching can reduce latency and load on external systems, yet caching changes the semantics of the data rules consume. Clear policies are needed for TTL, versioning, invalidation, and when stale data may be used. Never silently use expired values merely to keep the system running.

For auditable transactions, store a snapshot or reference ID of the data used to reach a decision. Storing only the final decision may leave you unable to explain later why the decision was made once source data changes.

## 6. Keeping boundaries among domain, application, and infrastructure

A practical division of responsibilities:

- **Domain:** defines the business meaning of data, value objects, invariants, and decision policies.
- **Application:** determines which data the use case needs, when to fetch it, coordination order, pending states, and persisting outcomes.
- **Infrastructure:** calls APIs, queries data sources, converts vendor schemas, handles caching, technical retries, and connection settings.
- **Presentation:** receives data from input protocols and translates business outcomes into appropriate responses.

Some projects place ports in application, while others place them in domain. Either way, adapter implementations live in infrastructure and depend on abstractions. The domain should not import Spring Web packages, vendor SDKs, or OpenAPI-generated DTOs from external systems.

Do not pass a massive vendor response object across multiple layers. Translate it at the adapter boundary into a small, strongly typed model containing only what is needed. This reduces impact when the vendor renames fields, changes date formats, or restructures responses.

## 7. Testing domain rules and integration points

Separating external data from domain rules enables testing at multiple levels:

1. **Domain policy unit tests:** pass valid data, expired data, high-risk tiers, and boundary thresholds to verify decisions.
2. **Application service unit tests:** use fakes or mocks for ports to verify application invokes the right steps, handles missing data, and does not save decisions when conditions are unmet.
3. **Adapter contract tests:** verify the adapter maps realistic vendor responses to internal types properly, including unrecognized codes and protocol errors.
4. **Integration tests:** check HTTP client configuration, authentication, timeouts, serialization, and real connectivity in a suitable test environment.

Example policy unit test focused on the decision:

~~~java
@Test
void rejectsHighRiskAssessment() {
    CreditApprovalPolicy policy = new CreditApprovalPolicy();
    Customer customer = customerWithAvailableCredit(Money.of("5000"));
    RiskAssessment assessment = new RiskAssessment(
            RiskBand.HIGH,
            Instant.parse("2026-10-01T10:00:00Z"),
            Instant.parse("2026-10-02T10:00:00Z"),
            "RISK-123");

    CreditDecision decision = policy.evaluate(
            customer,
            Money.of("1000"),
            assessment,
            Instant.parse("2026-10-01T11:00:00Z"));

    assertFalse(decision.approved());
    assertEquals("RISK_TOO_HIGH", decision.reasonCode());
}
~~~

This unit test needs no mocked HTTP client because the domain simply receives a ready-made **RiskAssessment**. A separate contract test verifies that **HttpRiskAssessmentAdapter** converts vendor data into the value above properly.

## 8. Practices that easily create coupling

- **Entities making API calls:** an entity invokes **WebClient** or an SDK to fetch an exchange rate while pricing. This mixes domain behavior with I/O and makes testing and reuse difficult.
- **Domain importing vendor DTOs:** external schema changes ripple into business rules. Adapters should map DTOs into internal types.
- **Application passing raw data:** passing arbitrary maps or JSON forces the domain to know structures without business meaning. Use typed value objects.
- **Placing interfaces where the contract is not owned:** generic technical interfaces fail to express the real needs of the domain or use case. Place ports according to the responsibility and language of the caller that needs them.
- **Treating integration errors as business outcomes:** a timeout is not a rejection, and missing data does not mean zero.
- **Holding transactions open while waiting on external services:** network calls can be slow or hang. Define transaction boundaries and processing states carefully.
- **Caching without validity rules:** stale data can produce wrong decisions that cannot be explained.

## 9. Checklist when bringing external data into domain rules

Before finalizing the design, check:

- What data does the business rule actually need, and to decide what?
- Is the data concept represented by a meaningful domain type?
- Is application or domain the right place to own the retrieval contract?
- Does the adapter isolate vendor protocols, SDKs, and schemas?
- Does the data carry creation timestamps, validity windows, and reference sources where needed?
- Does the system distinguish missing data, expired data, connection errors, and business rejections?
- Do caching, retries, timeouts, and fallbacks adhere to business policy?
- Can domain rules be tested independently using sample data?
- Can decisions be traced back to the data used when auditing is required?

When the domain needs external data, supply the exact business meaning the rule requires through an intentionally placed dependency point. Application can retrieve data first and pass normalized inputs to the domain; or the domain can own a port when that capability is part of a domain policy. In both cases, adapters handle communicating with the outside world while domain rules continue to be expressed in business language and tested independently.
