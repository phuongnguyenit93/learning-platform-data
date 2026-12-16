# Adoption Plan for Legacy Systems and Third-Party Services

An organization rarely begins contract testing on a completely greenfield system. Reality usually consists of a web of multi-year monoliths, batch jobs, shared databases, undocumented internal APIs, SaaS services, and external vendor APIs. Some providers allow code edits and CI tests; others offer only sandboxes, documentation, or production endpoints. Applying the exact same Pact or Spring Cloud Contract workflow to all of them leads teams to accumulate contracts without trustworthy compatibility evidence.

A sound plan starts from **integration boundaries, level of control, and collectable evidence**. For internal providers with accessible source code, you can run provider verification against real implementations. For legacy systems that are hard to modify, you can place an adapter or facade to establish a stable testing boundary. For third-party services, consumers control their own clients and adapters rather than provider implementations; therefore, combine consumer contracts, sandboxes/certification, schema checks, simulators, and production monitoring.

This lesson builds a roadmap for adopting contract testing with legacy systems and third-party services in Java/Spring. Its goal is to help teams choose the right scope, roll out in stages, classify evidence, handle API changes, and integrate compatibility checks into CI/CD without creating a false sense of security.

## 1. Start with an integration map

Do not begin by installing a Pact plugin in every repository. First, list interactions carrying risk of change or disruption.

| System/provider | Integration type | Level of control | Appropriate testing approach |
|---|---|---|---|
| Customer monolith | Internal REST | Source available, batched releases | Adapter tests and provider verification where feasible |
| Billing legacy | SOAP/XML, batch | Limited source, different owner | Characterization tests, adapter contracts, test environment |
| Inventory service | REST/JSON | Owned by internal team | Pact provider verification or SCC |
| Payment gateway | Third-party REST | No provider source | Consumer contracts, sandbox, and certification |
| Address validation SaaS | Third-party REST | Vendor-managed | Consumer contracts, adapter tests, sandbox/quota |
| Data warehouse feed | Scheduled file/CSV | Shared across teams | Schema/file contracts, sample validation, and reconciliation |

Each integration should capture at minimum:

- Consumer owner and provider/vendor owner.
- Protocol, endpoint/topic/file format, and authentication model.
- Call frequency, criticality, and impact of failure.
- Who can modify the provider implementation or schema.
- Availability of a sandbox/test environment, changelogs, and deprecation notices.
- Where synthetic test data can be created and isolated.
- Available logs, metrics, traces, or deployment inventories for runtime verification.

The inventory does not have to be exhaustive before starting. Pick a few boundaries with clear owners, testability, and high enough risk to prove value early.

## 2. Classify by provider control

Level of control dictates which kind of contract test and level of evidence you can achieve.

| Control level | Example | Primary approach |
|---|---|---|
| Full control | Provider service owned by your team | Consumer contracts + provider verification on real implementation |
| Coordinated control | Monolith or service owned by another internal team | Consumer contracts, provider verification via owner's CI |
| Control over an intermediary layer | Legacy/SOAP system accessed via adapter | Contract at adapter boundary, characterization tests for legacy behavior |
| No provider control | SaaS / third-party API | Consumer contracts, client adapter tests, sandbox/certification, and monitoring |
| Scheduled data ingestion only | Batch files, SFTP, event exports | Schema/file contracts, pre-import validation, reconciliation |

Never label every mock-based test as provider contract verification. If the provider implementation was not executed, the result proves only that the consumer or adapter handles defined examples. Record evidence sources clearly so readers do not confuse "consumer expectations passed" with "provider compatibility verified".

## 3. Pick starting points by risk

Legacy systems are not automatically the best first candidate. A newer API with multiple consumers and frequent changes often delivers higher value than a stable, low-traffic batch job.

Evaluate each integration by business impact, consumer count, rate of change, incident history, test data reproducibility, CI automation feasibility, and contract maintenance cost. For example:

| Integration | Impact | Change rate | Automation | Priority |
|---|---|---|---|---|
| Inventory REST | High | High | High | High |
| Billing SOAP | High | Medium | Medium | High, via adapter |
| Payment gateway | Very high | Vendor-controlled | Medium | High, consumer boundary |
| Address lookup | Medium | Low | High | Medium |
| Nightly CSV export | High | Low | High | Medium |

Scores only guide discussion. Never use totals to overlook dependencies with regulatory, security, or operational mandates.

## 4. Establish shared contract principles

Before authoring many Pact or SCC contracts, align on conventions:

1. Every contract has stable consumer and provider identities.
2. Every interaction has an explicit owner and business purpose.
3. Contracts retain only fields, headers, and semantics the consumer needs.
4. Sample data is synthetic, never copied directly from production.
5. Matchers accurately express acceptable flexibility.
6. Application versions and contract revisions are traceable.
7. Provider verification is marked successful only when run against a defined implementation or provider environment.
8. Third-party providers are never marked provider-verified if your team cannot execute their implementation.
9. Contracts follow a lifecycle such as proposed, verified/accepted, released, and deprecated.
10. Procedures exist for breaking changes, older consumers, and in-flight messages/files.

These conventions let disparate projects produce comparable evidence, even when one uses Pact and another uses Spring Cloud Contract.

## 5. Introduce contract testing to legacy systems layer by layer

Legacy landscapes often feature multi-module monoliths with tangled dependencies, undocumented APIs, SOAP/WSDL, XML or custom protocols, database schemas accessed directly by multiple applications, scheduled batch file exchanges, slow test suites, or multi-team coordinated releases.

Do not attempt to migrate an entire legacy system onto Pact overnight. Identify a controllable boundary, typically an adapter or facade on the consumer side.

```mermaid
flowchart LR
    A[New Java/Spring consumer] --> B[Anti-corruption adapter]
    B --> C[Legacy API / SOAP / database]
    B --> D[Consumer contract tests]
    C --> E[Characterization tests]
    B --> F[Stable internal model]
```

The adapter normalizes legacy protocols into a clean internal interface. Consumer tests protect how the new application consumes the adapter; characterization tests capture real legacy system behavior; integration tests verify the adapter communicates properly with the legacy environment.

## 6. Use an anti-corruption layer to isolate legacy models

Suppose a legacy billing system returns XML:

```xml
<InvoiceReply>
  <ResultCode>00</ResultCode>
  <InvoiceNo>INV-TEST-801</InvoiceNo>
  <Amount>250000</Amount>
  <Currency>VND</Currency>
</InvoiceReply>
```

A new Spring application should not couple every business service directly to legacy node names, status codes, and representations. Introduce an adapter:

```java
public interface BillingGateway {
    InvoiceResult issueInvoice(IssueInvoiceCommand command);
}

public record InvoiceResult(
    String invoiceId,
    InvoiceStatus status,
    Money total
) {}
```

The adapter translates SOAP/XML responses into the internal model:

```java
@Component
final class LegacyBillingAdapter implements BillingGateway {

    private final LegacyBillingClient client;
    private final BillingResponseMapper mapper;

    @Override
    public InvoiceResult issueInvoice(IssueInvoiceCommand command) {
        LegacyInvoiceReply reply = client.issueInvoice(
            mapper.toLegacyRequest(command)
        );
        return mapper.toDomainResult(reply);
    }
}
```

This is an illustrative structure; real error handling, timeouts, retries, SOAP faults, and mappings depend on the legacy API. The adapter isolates legacy protocol details in one place. Consumer contract tests can describe the interface the new application relies on, while adapter integration tests protect mapping against the legacy endpoint.

**Adapter contracts do not prove the entire legacy provider works.** They protect the boundary controlled by the new consumer. Obtaining legacy provider evidence requires a test environment or verification workflow agreed upon with that system's owner.

## 7. Characterization tests for undocumented legacy behavior

When current behavior is unclear, do not write contracts based on what the team wishes the system did. First observe and document existing behavior.

Characterization tests typically:

1. Prepare representative inputs in a safe test environment.
2. Call the real legacy endpoint or adapter.
3. Capture responses, statuses, faults, and key side effects.
4. Turn observed outcomes into repeatable tests.
5. Distinguish intended behavior from legacy quirks that should change.
6. Promote behavior into committed contracts only after owner agreement.

For example, a legacy API may return HTTP `200` while embedding `resultCode=91` in the body on business failure. New consumers must understand that convention. If a contract checks only status `200` and field presence, it misses critical semantics.

Characterization tests should avoid locking down incidental details such as timestamps, generated IDs, or XML element ordering unless consumers depend on them. Retain only genuinely meaningful behavior.

## 8. Consumer-driven contracts for legacy providers

When a legacy provider does not directly support contract testing, consumers can still formalize what they need.

With Pact, the consumer writes interactions driven by its real client/adapter, uses synthetic requests/responses, runs consumer tests, and publishes Pacts to record expectations. Provider verification runs only if the legacy owner can execute a verifier or suitable provider harness.

If the provider team cannot verify the Pact, the Broker can still store the contract, though compatibility evidence remains incomplete. Explicitly record that provider verification did not run instead of fabricating a passing result.

With Spring Cloud Contract, contract sources can reside in the provider repo or a separate repository if the provider owner agrees. If the legacy system cannot run the SCC plugin, a new facade can own contracts for the facade boundary. Never author an SCC contract and claim it proves compatibility of the legacy SOAP server if that server was never tested.

## 9. Choosing Pact vs. Spring Cloud Contract per boundary

| Situation | Typical fit | Reason |
|---|---|---|
| Multiple independent consumers describing expectations | Pact | Consumer-driven contracts and Broker version/verification tracking |
| Java/Spring provider owning API and generating tests/stubs from DSL | Spring Cloud Contract | Provider-owned sources, generated tests, and stub mappings |
| Legacy SOAP accessed only via a Spring adapter | Pact or SCC at the adapter boundary | Tests the boundary your team controls |
| Third-party REST API | Pact consumer contract + sandbox | Consumer controls client, vendor controls provider |
| Batch CSV/SFTP | Schema/file contracts and validators | Data exchange uses scheduled files |
| Event streams | Pact messages or schema registry plus integration tests | Protects message shape and semantics |

If using both tools, specify which contract is the primary source of truth, how synchronization works, and what evidence each generates. Pact Broker does not automatically act as a registry for all SCC DSLs; a Maven repository holding stub JARs does not replace the Broker.

## 10. Third-party services: control what you own

For vendor APIs, consumers typically lack provider source code, cannot install verifiers in the vendor's pipeline, and cannot dictate release schedules. Strategy centers on the client adapter you own, request/response contracts your application depends on, sandboxes/certification, schemas/documentation, simulators, controlled integration tests, and runtime monitoring.

For example, Payment Gateway returns:

```json
{
  "paymentReference": "pay-test-801",
  "status": "AUTHORIZED",
  "amount": 125000,
  "currency": "VND"
}
```

Order Service should depend only on an internal interface such as `PaymentGateway`. The adapter handles vendor-specific headers, signatures, status mapping, and error codes. Pact consumer contracts protect responses Order Service expects from the adapter boundary or describe HTTP interactions with the vendor per consumer expectations.

Because your team does not run vendor provider code, a passing provider verification cannot be inferred from consumer tests. Vendor-side evidence must come from sandboxes/certification, confirmed changelogs/docs, or vendor-supplied test suites.

## 11. Building an adapter for third-party clients

Do not call vendor APIs directly from scattered business services. Place an adapter with a stable interface:

```java
public interface PaymentGateway {
    PaymentResult authorize(AuthorizePayment command);
    PaymentResult refund(RefundPayment command);
}

public record PaymentResult(
    String reference,
    PaymentStatus status,
    Money amount
) {}
```

The adapter handles mapping internal commands to vendor requests, authentication/signatures, timeouts, retries, idempotency keys, translating vendor error codes to domain errors, pagination/rate limits, version-specific payloads, and log redaction.

Consumer/service tests use the internal interface. Adapter contract/integration tests verify how the adapter communicates with the vendor protocol. When the vendor alters its API, changes remain isolated instead of spilling across all business logic.

If the vendor introduces status `REVIEW_REQUIRED`, do not blindly map it to `AUTHORIZED` just to keep old tests green. Define the right domain behavior: pending, declined, or manual review. Unknown statuses require an explicit policy.

## 12. Distinguishing contract tests, sandbox tests, and certification

| Layer | What is proven | What remains unproven |
|---|---|---|
| Consumer contract test with Pact/mock | Consumer/client handles described interactions | Live vendor runtime meets them |
| Adapter unit test | Mapping, validation, and error translation work on fixtures | Network, auth, and real vendor behavior |
| Sandbox integration test | Client communicates with vendor sandbox at test time | Production config and all data edge cases |
| Vendor certification | Scenarios in the certification suite passed | Changes outside scope or live runtime conditions |
| Production monitoring | Observed live behavior | Compatibility for scenarios not yet seen |

Never call a sandbox test "provider verification" if it simply sends consumer requests to a vendor endpoint. Record it as third-party sandbox integration evidence. Distinguishing evidence types prevents release gates from overestimating confidence.

## 13. Managing vendor sandboxes and test credentials

Sandboxes commonly impose quotas, synthetic data, test accounts, and simulated behavior. Before automating:

- Confirm the sandbox is permitted from CI and check its SLA/maintenance windows.
- Use dedicated test accounts, never production credentials.
- Store secrets in the CI secret manager, never in Pacts or test fixtures.
- Identify quotas, rate limits, and concurrency caps.
- Use idempotency keys to avoid duplicate test transactions.
- Check whether test data resets or expires automatically.
- Verify callbacks/webhooks and how test events arrive.
- Never send real PII or live payment data unless explicitly required and approved for the sandbox.
- Distinguish sandbox/vendor outages from contract mismatches.

Never let every pull request hit a vendor sandbox unboundedly. Run internal contract tests on every PR, while scheduling sandbox integration tests periodically, prior to release, or when the adapter changes significantly.

## 14. When vendors lack a sandbox or have unreliable sandboxes

Some services offer only a production API, or their sandbox lacks features or representative data. In those cases:

1. Use consumer contract tests with mocks/stubs to protect client behavior.
2. Validate request/response shapes against vendor OpenAPI/JSON Schema or versioned docs.
3. Build a simulator grounded in vendor documentation and confirmed scenarios.
4. Run vendor-provided certification suites or test endpoints if available.
5. Perform production smoke tests solely with safe, approved, strictly bounded transactions.
6. Monitor protocol, status, and new-field errors at runtime.
7. Maintain feature flags, fallbacks, or manual handling when vendor behavior diverges from contracts.

A simulator is a behavioral model built by your team, not the real provider. Record provenance including simulator version, vendor doc/schema revision, and confirmation date. Update simulators and contract fixtures whenever the vendor updates its API.

Never automate tests with financial side effects in production merely for extra confidence. If production checks are unavoidable, follow vendor- and organization-approved procedures with reversible test transactions, small caps, and clear accountability.

## 15. Designing contracts for frequently changing vendor APIs

Vendors may add fields, change error codes, version endpoints, or deprecate APIs on schedule. Contracts should distinguish required consumer fields, optional fields, enums/statuses, error codes, header/version negotiation, rate-limit/retry semantics, idempotency, pagination/cursors, and signature/timestamp rules.

For example, a consumer needs only the payment reference and status:

```java
@Pact(consumer = "OrderService", provider = "PaymentGateway")
RequestResponsePact authorizePayment(PactDslWithProvider builder) {
    return builder
        .given("a test payment can be authorized")
        .uponReceiving("an authorization request")
        .path("/v1/payments/authorize")
        .method("POST")
        .willRespondWith()
        .status(201)
        .body(new PactDslJsonBody()
            .stringType("paymentReference", "pay-test-801")
            .stringValue("status", "AUTHORIZED")
            .integerType("amount", 125000)
            .stringValue("currency", "VND"))
        .toPact();
}
```

This illustrates Pact JVM DSL; imports and APIs must match your version. Keep only fields the consumer genuinely needs. If the vendor returns additional unrelated metadata, matching rules can allow extra fields provided your client/deserializer tolerates them.

When `status` admits multiple values, do not match arbitrary strings and ignore semantics. The consumer must explicitly handle known statuses and have a safe fallback for new ones.

## 16. Versioning and deprecation for third-party services

When a vendor announces v1/v2 APIs or sunset dates, manage transitions through a lifecycle:

1. Record API version, SDK version, and deprecation date.
2. Audit which endpoints and fields the consumer adapter currently uses.
3. Author new contracts targeting the new version.
4. Run consumer tests against both old and new fixtures if transition support is needed.
5. Run sandbox/certification tests for the new adapter.
6. Deploy an adapter supporting the new version before shifting traffic.
7. Monitor response/error rates and fallbacks.
8. Shift traffic gradually via feature flags or canaries if supported by the vendor.
9. Retire the old version once zero requests remain.
10. Archive evidence and retirement date.

Never bump a vendor SDK version and assume the wire contract stayed unchanged. SDKs can alter serializers, retries, default headers, or error mappings. Test real HTTP requests and responses at the adapter boundary.

## 17. Spring Cloud Contract with internal legacy systems

If a legacy provider can run in a test environment without modern build tooling, you can add a standalone provider verification harness hitting real endpoints, place contract/stub generation in a dedicated Spring module, place a facade in front of the legacy backend, or wire generated tests into the provider owner's pipeline.

Example contract source for a facade:

```groovy
Contract.make {
    description "Return a normalized invoice"

    request {
        method GET()
        url("/internal/invoices/INV-TEST-801")
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            invoiceId: "INV-TEST-801",
            status: "ISSUED",
            currency: "VND"
        )
    }
}
```

Generated provider tests must invoke the real facade implementation, and facade integration tests must verify mapping against the legacy backend. Running generated tests against mocked facade responses provides no evidence that adapter/legacy integration works.

## 18. Use stubs for independent development, never as provider evidence

Stubs let consumer teams progress while providers are unfinished or vendor sandboxes are unstable. With Spring Cloud Contract, providers publish stub JARs for consumer Stub Runner tests. Pact similarly provides a mock server driven by consumer contracts.

Stubs excel at decoupling consumer development from provider schedules, deterministic isolated tests, client mapping regressions, error handling, and boundary cases. Yet stubs reflect declared contracts, not whether the current provider implementation satisfies them. You still need provider verification, sandbox/certification, or appropriate runtime evidence.

**A green stub test proves the consumer interacts properly with the stub; a green provider verification proves the provider implementation meets selected contracts.** Store and present both pieces of evidence separately.

## 19. Contracts for file and batch integrations

Not every integration uses REST or a message broker. Legacy systems often exchange CSV, fixed-width files, XML, or SFTP drops.

File contracts should define file naming conventions and versions, character encoding, delimiters, quote/escape rules, headers/footers and checksums, column names/types/required fields, null/blank/default semantics, date/time formats and timezones, decimal precision/currency/units, maximum file size, duplicate handling, idempotency, partial files, retries, late arrivals, replay, and error-file behavior.

Summary CSV example:

```csv
invoice_id,amount,currency,issued_at
INV-TEST-801,250000,VND,2026-12-12T10:30:00Z
```

Use JSON Schema, CSV schema validators, or custom validators to check files prior to import. HTTP Pact does not replace file contracts. If files upload over an API, Pact can protect request metadata and responses while file contents still require schema validation.

### 19.1. Shared database integrations

Some legacy systems communicate through a shared database instead of an API. Here the contract consists of table/view schemas and semantics, transaction boundaries, column ownership, and migration rules.

Never consider a consumer query fully contracted merely because it passes in a test. Clarify schema ownership, control migrations, apply backward-compatible expand–contract steps, and test against representative database versions. Over time, migrate toward API or event boundaries to reduce direct coupling.

## 20. Multi-phase rollout plan

A realistic adoption program can span six phases:

```mermaid
flowchart TD
    A[1. Discover integration boundaries] --> B[2. Select pilot and owners]
    B --> C[3. Create consumer contracts and fixtures]
    C --> D[4. Add provider or adapter verification]
    D --> E[5. Connect Broker and CI gates]
    E --> F[6. Expand, measure and govern]
```

**Phase 1 — Discover:** build the integration inventory, ownership, protocols, risks, and testability. Select critical boundaries rather than trying to cover the whole landscape.

**Phase 2 — Pilot:** pick one internal provider with an owner and one consumer. Create Pact or SCC contracts, synthetic data, provider states, and a lightweight test pipeline. Measure contract authoring/maintenance time, mismatches caught, and feedback latency.

**Phase 3 — Legacy boundary:** place an adapter/facade in front of a legacy system. Write characterization tests for existing behavior, then define stable contracts for the new interface. Avoid changing legacy semantics in the same migration step unless separately planned.

**Phase 4 — Third-party boundary:** create consumer contracts for vendor APIs, adapter tests, and sandbox/certification suites. Distinguish clearly between team-run evidence and vendor-provided evidence.

**Phase 5 — CI/CD integration:** publish Pacts and verification results to the Broker, or publish stub artifacts to a Maven repository. Enforce pre-deploy compatibility gates according to version/environment policies. Record actual deployments after rollout verification.

**Phase 6 — Expand and govern:** expand to the next highest-risk integrations. Standardize naming, ownership, retention, deprecation, dashboards, and breaking-change workflows.

## 21. CI/CD for internal, legacy, and third-party boundaries

Do not force every integration into an identical pipeline.

| Pipeline | Trigger | Main steps | Gate |
|---|---|---|---|
| Internal provider | Provider PR/build | Generate tests, verify implementation, publish results/stubs | Provider contract tests pass |
| Consumer | Consumer PR | Pact consumer tests, publish Pact on trusted branch | Consumer tests pass |
| Legacy adapter | Adapter PR/nightly | Unit, characterization, adapter integration, contract tests | Mapping and legacy behavior pass |
| Third-party adapter | Adapter PR/release | Consumer contracts, simulator, sandbox/certification where appropriate | Client behavior passes; vendor evidence current |
| File/batch | Schema/producer change | Schema validation, sample files, import/export tests | File contract passes |
| Deployment | Release | Compatibility check, environment approval, rollout, record deployment | Evidence meets policy |

Pact Broker supports checking compatibility across published application versions. `can-i-deploy` does not inspect vendor quotas, schema registries, file transfers, or sandbox availability unless those checks are wired into your pipeline.

For third-party services, a gate may require a passing consumer contract plus valid sandbox certification within a recency window. When a vendor sandbox goes down, pipelines should classify it clearly as "external dependency unavailable" rather than misreporting a contract mismatch or silently skipping all checks.

## 22. Managing evidence and confidence levels

Maintain an evidence record per integration and version:

| Evidence | Example status | Meaning |
|---|---|---|
| Consumer contract | Passed | Consumer tests passed and contract artifact generated |
| Provider verification | Passed / Not available | Provider implementation was or was not executed |
| Adapter integration | Passed | Adapter communicated with test endpoint/legacy environment |
| Sandbox certification | Passed on date/version | Scenarios accepted by vendor sandbox at that time |
| Schema validation | Passed | Payload/file/schema satisfies configured rules |
| Runtime monitoring | Healthy / Unknown | Live production observations show or lack anomalies |
| Deployment compatibility | Allowed / Blocked / Unknown | Compatibility evidence per version and environment |

Never collapse everything into one "contract verified" badge if layers did not run. Record source, timestamp, version, environment, and limitations for each piece of evidence. For vendors, a sandbox pass last month does not guarantee today's behavior if the vendor deployed unannounced changes.

## 23. Managing test data and access controls

Legacy and third-party integrations often involve customer data, transactions, tokens, or test accounts. Contract artifacts are frequently published, cached, and shared across teams, so:

- Use synthetic data or approved minimized data.
- Never put real PII into Pacts, SCC contracts, stub JARs, or committed fixtures.
- Never embed API keys, passwords, OAuth tokens, session cookies, or private keys in contracts.
- Provision dedicated sandbox credentials with least privilege.
- Isolate local, CI, staging, and production secrets.
- Redact `Authorization`, `Cookie`, and sensitive bodies in logs.
- Restrict read/write permissions on the Pact Broker and artifact repository.
- Use short-lived tokens or workload identities where supported.
- Inspect generated Pacts/stubs and test reports before publishing.
- Maintain a revocation/rotation procedure for exposed credentials.

Never use production tokens to verify a vendor sandbox works. Never dispatch live transactions from contract tests unless following an explicitly approved production testing procedure.

## 24. Governance: who owns contract failures?

| Situation | Primary owner | Collaborators |
|---|---|---|
| Consumer Pact changes | Consumer team | Provider owner if expectations changed |
| Internal provider verification fails | Provider team | Consumer owner / contract owner |
| Legacy adapter mapping fails | Adapter owner | Legacy system owner |
| Vendor sandbox behavior shifts | Third-party integration owner | Vendor support / account owner |
| Unexpected vendor production change | Service owner / on-call | Vendor support, incident team |
| Stub artifact version mismatch | Provider build owner | Artifact repository owner |
| Deployment gate missing evidence | Release owner | Consumer and provider owners |

A failing contract does not automatically mean the provider has a bug. The consumer might have changed expectations, fixtures/provider states might be wrong, the contract might be stale, or the test environment might be unstable. Classify the root cause before altering contracts to turn tests green.

Never edit or delete an old Pact merely to unblock a deployment while older supported consumer versions remain deployed. If an exception is required, document the owner, scope, expiration, and mitigations.

## 25. Breaking-change handling plan

When an internal provider or vendor announces a breaking change:

1. Identify affected integrations, endpoints/events/files, and versions.
2. Identify consumer owners and deployed/released application versions.
3. Review changelogs/schema diffs and confirm semantics with the provider or vendor.
4. Author new contract versions/interactions; keep legacy expectations during transition where needed.
5. Update adapters to support both versions or create a new adapter.
6. Run consumer contract tests and whatever provider/sandbox verification is feasible.
7. Deploy compatible consumers prior to shifting traffic when intermediate states are safe.
8. Shift traffic gradually using canaries, feature flags, or routing.
9. Monitor error rates, latency, status distributions, and fallbacks.
10. Retire old versions once confirmed no consumers or requests rely on them.
11. Archive evidence and update deprecation/retirement records.

For vendors, add steps confirming deprecation schedules, quotas/certification, and support channels. For legacy systems, add checks for database/file migrations and batch schedules.

## 26. Anti-patterns when adopting with legacy and third-party systems

- **Forcing every provider to run a Pact verifier:** vendors do not provide source code or execution rights; use consumer contracts and sandbox evidence instead.
- **Calling mocks "provider verification":** mocks simulate contracts; they do not prove provider runtimes.
- **Generating contracts from unsanitized production traffic:** risks leaking PII, credentials, or accidental semantics.
- **Writing contracts before understanding legacy behavior:** contracts may reflect wishful thinking rather than reality; write characterization tests first.
- **Letting consumers call SOAP/vendor APIs directly in many places:** spreads protocol, auth, and error mapping everywhere; establish an adapter boundary.
- **Treating one stub as evidence across all environments:** stubs do not capture quotas, TLS, networking, vendor deployments, or production configs.
- **Ignoring older versions because consumer `main` moved on:** older consumers or batch jobs may still run in production.
- **Running sandbox tests on every PR unboundedly:** exhausts quotas and couples pipelines to external uptime; tier triggers appropriately.
- **Not versioning simulators:** stale simulators keep testing against outdated vendor behavior.
- **Merging all evidence into one PASS badge:** hides missing provider verification or missing sandbox certification from releasers.
- **Using contracts in place of security tests:** example headers do not prove signatures, scopes, or authorization safety.
- **Scaling out too quickly without ownership:** unowned contracts go stale and increase overhead instead of reducing risk.

## 27. Hands-on exercise: applying to legacy Billing and Payment Gateway

Suppose your system has a SOAP-based Billing monolith and a third-party Payment Gateway. A Spring Boot Order Service calls both.

**Step 1 — Build the inventory.** Document endpoints/WSDL, owners, consumer versions, test environments, required data, and risks.

**Step 2 — Establish adapter boundaries.** Create `BillingGateway` and `PaymentGateway`; Order Service depends solely on domain interfaces, unaware of XML or vendor responses.

**Step 3 — Characterize Billing.** Invoke the monolith test instance with synthetic data; capture SOAP faults, result codes, and mappings. Confirm behaviors with the owner before treating them as contracts.

**Step 4 — Consumer contracts.** Write Pacts for how Order Service uses billing and payment outcomes. Keep synthetic IDs, amounts, and statuses. Contract tests invoke real clients/adapters.

**Step 5 — Billing verification.** If the test instance and owner support it, run adapter/provider integration or a harness against the real SOAP endpoint. Otherwise, explicitly record that only adapter contract and characterization evidence exist.

**Step 6 — Payment sandbox.** Use dedicated test credentials, controlled quotas, and vendor certification scenarios. Separate sandbox integration tests from unit/contract tests that run on every PR.

**Step 7 — Broker and CI.** Publish Pacts from trusted consumer builds; providers/internal owners verify what they control; apply compatibility gates to application versions with appropriate evidence.

**Step 8 — Runtime protection.** Monitor vendor error codes, timeouts, rate limits, and legacy SOAP faults. Implement business-appropriate fallbacks and manual handling.

**Step 9 — Version migration.** When Billing or the vendor changes contracts, update adapters first, test both old and new behavior, and shift traffic under control.

The expected outcome is an Order Service with stable boundaries, isolated legacy/vendor changes, automated checks for consumer expectations, and honest reporting of verification coverage per provider.

## 28. 30-60-90 day roadmap

| Timeframe | Goal | Deliverables |
|---|---|---|
| 0–30 days | Discover and pilot | Integration inventory, owner map, one Pact consumer flow, one provider verification or adapter test |
| 31–60 days | Legacy and third-party boundaries | One adapter with characterization/contract tests, one vendor sandbox/simulator flow, secret/data policy |
| 61–90 days | CI/CD and governance | Broker/artifact integration, tailored deployment gates, evidence dashboard, deprecation/ownership process |

These are planning milestones, not fixed time guarantees. A legacy system whose test environment is hard to stand up or a vendor with a lengthy certification process can take longer. Measure progress by boundaries backed by solid evidence, not by sheer count of Pact files created.

## 29. Metrics for evaluating adoption

Track metrics reflecting risk reduction and feedback quality:

- Percentage of critical integrations with explicit owners.
- Percentage of consumer/provider versions published to the Broker.
- Number of breaking changes caught before deployment.
- Percentage of provider verifications actually executed against real implementations.
- Percentage of legacy boundaries covered by characterization/adapter tests.
- Percentage of vendor integrations with current sandbox/certification or simulator evidence.
- Time from contract mismatch to identifying the owner and root cause.
- Number of incidents caused by schema/protocol drift.
- Percentage of stub artifacts with provenance and immutable versions.
- Number of stale contracts or contracts with zero remaining consumers.
- Percentage of deployment gates backed by complete policy-compliant evidence.

Do not optimize for contract volume alone. A small set of well-scoped, reliably verified consumer contracts outperforms hundreds of unowned Pacts.

## 30. Checklist before scaling contract testing

- [ ] Integration inventory established for internal, legacy, and third-party systems.
- [ ] Every boundary has a consumer owner and appropriate provider/vendor owner.
- [ ] Provider control levels and achievable evidence types are classified.
- [ ] Pilot has clear scope, synthetic data, and short feedback loops.
- [ ] Unclear legacy behavior is characterized before committing contracts.
- [ ] Adapters/facades isolate legacy protocols and vendor-specific semantics.
- [ ] Pact vs. SCC is chosen by ownership and workflow, not applied mechanically.
- [ ] Contract sources have owners, versions, and deprecation policies.
- [ ] Consumer tests execute through real clients/handlers.
- [ ] Provider verification records PASS only when run against the corresponding implementation.
- [ ] Third-party sandbox/certification is distinguished from provider verification.
- [ ] Simulators carry versions, provenance, and confirmation dates.
- [ ] File/batch/database integrations have appropriate schema/format contracts.
- [ ] Deployed/released consumer versions are reviewed prior to breaking changes.
- [ ] Test data and credentials are isolated and excluded from Pact/stub artifacts.
- [ ] CI secrets use least privilege; fork PRs do not receive trusted access.
- [ ] Broker and artifact repositories enforce proper read/write permissions.
- [ ] Stub artifacts are immutable and traceable to provider builds and contract revisions.
- [ ] Compatibility gates operate strictly within evidence the Broker actually knows.
- [ ] Sandbox quotas, rate limits, and external outages are handled separately.
- [ ] Runtime monitoring supplements providers that cannot be verified directly.
- [ ] Breaking changes include rollout, fallback, and rollback plans.
- [ ] Ownership exists for stale contracts, vendor deprecations, and legacy retirement.
- [ ] Adoption is measured by evidence quality and incident reduction, not contract count alone.

**Conclusion:** adopting contract testing for legacy systems and third-party services must start from boundaries your team truly controls. For internal providers, combine consumer contracts with provider verification on real implementations. For legacy systems, use characterization tests and adapters/facades to build stable boundaries before expanding. For vendors, protect clients with Pacts, simulators, and sandboxes/certification where feasible while explicitly documenting limits of provider-side evidence. Combining these layers with synthetic data, versioning, Pact Broker, artifact provenance, CI/CD gates, and runtime monitoring creates a practical roadmap without mistaking stub tests for real-system compatibility.
