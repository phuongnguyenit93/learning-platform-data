# Security testing: Evidence-based security testing in Secure Development

## 1. What is security testing?

**Security testing** is the deliberate application of inspection and testing techniques to detect deviations among **security requirements**, **actual behavior or configuration**, and **acceptable risk levels** of a system. Beyond hunting for technical flaws, it verifies that security controls are designed and operating properly across critical trust boundaries.

A security testing workflow routinely asks:

- Which assets, data, identities, and functions require protection?
- Which threat scenarios apply to an endpoint, library, configuration, or business flow?
- Which behaviors **must be permitted** and which **must be denied**?
- At which layer can tests produce valid evidence for that requirement?
- Where do actual results diverge from expectations, and what is the impact?
- Does evidence match the exact build, environment, policy, and version under review?
- After a fix, can we prove the flaw no longer reproduces and introduced no regressions?

Within the **SECURITY_SECURITY_ASSURANCE** module, the aim is not “running the most scanners,” but establishing a verification chain:

**Risk scenario → Security objective → Requirement → Control → Test case → Evidence → Assessment → Finding → Remediation → Retest.**

A “zero findings” report **never proves absolute security**. It only states that the executed methods detected no issues within their specific scope, configuration, version, and detection capability.

### 1.1. How does security testing differ from functional testing?

| Aspect | Functional testing | Security testing |
| --- | --- | --- |
| Primary question | Does the feature work as intended? | Does the system deny, constrain, or detect dangerous behavior as required? |
| Positive scenario | Valid user A successfully views order A | Authorized user A still views order A within proper scope |
| Negative scenario | Missing required field triggers validation error | User A submitting order B's ID is denied without leaking B's data |
| Inputs | Business requirements, acceptance criteria | Threat models, trust boundaries, security requirements, misuse cases |
| Outputs | Functional correctness evidence | Security control evidence, vulnerabilities, residual risks, limitations |
| Weakness if done alone | May miss bypasses or logic abuse | May cause over-blocking or misread business needs |

The two activities **complement each other**. An endpoint rejecting every request might “pass” several negative tests while failing functionally. Always combine **positive and negative assertions**.

### 1.2. Verification, validation, and assurance

- **Verification:** does the system implement the stated specifications and security requirements accurately?
- **Validation:** do those requirements and controls actually address real-world needs and risks?
- **Security testing:** produces observations and evidence for one or more verifications.
- **Security assurance:** assesses confidence across all evidence from design, code, testing, operations, and governance.

Example: a test proving the API requires MFA to change an email is verification. Yet if an attacker can hijack an account via helpdesk without MFA, the overall protection model remains flawed—a gap in **validation and assurance scope**.

### 1.3. One security control is not one test

The control “users only read data within their tenant” may require checking multiple points:

- HTTP GET/POST/DELETE APIs.
- Queries, database RLS, and caches.
- Batch exports and asynchronous workers.
- Search, reporting, and support tooling.
- Tokens, sessions, memberships, and delegated access.
- Error messages and audits.

Testing a single endpoint **does not represent every execution path**. Define the population and coverage before drawing conclusions.

## 2. Where does security testing fit in Secure SDLC?

Security testing is a **continuous** activity, not merely a penetration test right before release day.

| Development phase | Relevant security activities | Outputs/evidence |
| --- | --- | --- |
| **Planning** | Data classification, objectives, abuse cases, risk tiers | Security requirements and risk register |
| **Design** | Threat modeling, trust boundaries, security architecture review | Threat scenarios and test objectives |
| **Implementation** | Secure code review, SAST, secret scanning, unit/security tests | Findings, code reviews, and test results |
| **Build** | SCA, SBOM, artifact/image scans, provenance checks | Dependency evidence, build metadata |
| **Integration** | API tests, negative authorization, IaC tests, DAST/IAST where suitable | Integration test runs, config evidence |
| **Pre-release** | Risk-based pentest, abuse-case testing, manual verification, release gates | Assessed findings and decision records |
| **Deployment** | Runtime configuration verification, admission/policy checks | Deployment/config attestation and runtime validation |
| **Operations** | Continuous vulnerability management, log/detection checks, scheduled retests | Findings lifecycle, monitoring, incident/drill records |
| **Change/incident** | Re-test affected controls; verify remediation | Regression evidence and residual-risk updates |

**Shift-left** moves appropriate evaluations and tests earlier to cut remediation costs. **Shift-right** adds runtime configuration and behavioral verification. Never replace one with the other.

### 2.1. Different test types answer different questions

- **Unit security tests:** authorization logic, validation, state transitions, and crypto wrappers at unit scope.
- **Integration security tests:** interacting components such as auth providers, databases, caches, queues, and policy engines.
- **End-to-end security tests:** flows from client through APIs to downstream services; may require production-like environments.
- **Configuration/IaC tests:** security posture of cloud, Kubernetes, networking, IAM, and builds.
- **Manual security reviews:** uncovering logic abuse, design flaws, or exploit chains automated rules miss.
- **Penetration testing:** scoped, authorized assessments probing exploitable paths across boundaries.
- **Operational control tests:** verifying alerts, revocation, rotation, recovery, incident response, and effectiveness over time.

A strong security program picks **the right method for the claim** rather than forcing one tool to test every layer.

## 3. Principles of security testing design

### 3.1. Risk-based and threat-informed

Prioritize based on:

1. **Assets and impact:** customer data, money, identities, secrets, admin control planes.
2. **Trust boundaries:** Internet to backend, tenant A to tenant B, app to database, dev to prod.
3. **Attacker capabilities:** unauthenticated caller, authenticated user, compromised workload, malicious insider.
4. **Likelihood/exposure:** public endpoints, broad privileges, frequent changes, finding history.
5. **Business abuse:** redirecting payouts, unauthorized refunds, data exports, MFA swaps.
6. **Control dependencies:** shared policy engines or identity providers serving many services.

A few lines of code minting admin tokens deserve higher priority than a low-sensitivity content page.

### 3.2. Test both **allow** and **deny** behavior

For “only the owner can edit an order,” test at minimum:

- Owner edits valid order → succeeds.
- Non-owner sends same command → denied.
- Unauthenticated user → denied.
- User with another role → behaves per policy.
- Owner whose permission was revoked → denied per revocation semantics.
- Same action via bulk API, worker, or alternate API → consistent policy.

A test asserting only “403 for stranger” can pass because of a missing CSRF token, invalid schema, or bad mock, **proving nothing about the authorization boundary**. Verify the exact reason for denial and pair with positive tests.

### 3.3. Test at trusted decision points

If the frontend hides a “Delete” button, UI testing is insufficient. The backend must reject unauthorized actions. If a gateway blocks a request yet an internal worker skips checks, test the service boundary too.

Principles:

- Never trust client-supplied roles, tenants, statuses, or security flags.
- Define **security invariants** at the server or authoritative component.
- Test entry points bypassing the UI.
- Simulate faults, timeouts, retries, concurrency, and permission shifts.
- Verify final state and side effects, not just HTTP status.

### 3.4. Repeatable, transparent, and safe

Tests must record methods, fixtures, builds, and expected results so others can reproduce them. Security testing must never leak secrets, corrupt production data, or cause outages outside approved boundaries.

For pentests, fuzzing, load, SSRF, or broad scanning, require explicit **authorization, scope, and rules of engagement** before running. Never aim potentially disruptive techniques at unauthorized systems.

## 4. Planning and test strategy

### 4.1. Essential inputs

- System architecture, DFDs, and trust boundaries.
- Asset/data inventory, data classification, and business criticality.
- Security objectives, policies, standards, and applicable control frameworks.
- Threat models, risk assessments, past incidents, and findings.
- API specs, data models, deployment topologies, and dependencies.
- Identity/authorization models and user/service permissions.
- Release/change scope, tech stack, and runtime environments.
- Specific contractual or legal obligations on data and systems.
- Test infrastructure, test identities, synthetic fixtures, and approved probes.

Never start with a generic “scan everything” list before establishing scope and pass criteria.

### 4.2. Mapping from threat to test

| Threat ID | Security requirement | Control | Test objective | Evidence |
| --- | --- | --- | --- | --- |
| THR-API-01 | No reading other tenants' data | Tenant-scoped authorization | GET/EXPORT with wrong tenant denied | API test runs, audits, query reviews |
| THR-AUTH-02 | No MFA bypass on sensitive actions | Step-up policy | Without valid step-up, authenticators cannot change | Integration tests, policies/configs |
| THR-INPUT-03 | Inputs never execute as query code | Parameterized SQL and validation | Special inputs do not alter query structure | Code reviews, injection tests |
| THR-SUPPLY-04 | Risky dependencies governed | SCA and dependency policy | Build reports, exposure, and treatment accurate | SBOMs, SCA, approved decisions |
| THR-SECRET-05 | No secrets leaked in artifacts | Secret handling and scanners | Canary secrets absent from logs/images | Scans/config reviews, retests |
| THR-DEPLOY-06 | No unauthorized public sensitive storage | IaC policies and runtime configs | Out-of-policy public buckets blocked/detected | Policy tests, cloud configs |
| THR-OPER-07 | Incidents detected and handled | Detection + runbooks | Test signals trigger alerts and triage | SIEM events, drill evidence |

This table is a **test plan**; no execution results exist yet.

### 4.3. Security test case template

Each test case should document:

- **Test ID and security claim.**
- Requirement/control/threat ID.
- Versions of applicable policies, code, configs, or criteria.
- Subject, permissions, fixtures/data, and preconditions.
- Action and trust boundary tested.
- **Expected outcome**, including system state, data, and audit events.
- Actual outcome and evidence reference.
- Environment, build, timestamp, and tool/version.
- Reviewer and status: PASS/FAIL/NOT RUN/BLOCKED.
- Limitations; if not applicable, provide justification.

“Called API and got an error” is too vague without knowing precisely which error and why.

## 5. Common testing methods

### 5.1. Static Application Security Testing (SAST)

**SAST** analyzes source code, bytecode, or artifacts without running web scenarios to detect error-prone patterns and data flows.

SAST can find:

- Untrusted data paths reaching dangerous sinks.
- Unsafe concatenated query strings.
- Risky crypto APIs or deserialization calls.
- Potentially flawed configs and code patterns.
- Paths bypassing validation or output encoding.

**Strengths:** runs early, integrates into CI, pinpoints source locations.

**Limitations:** false positives, false negatives, lacks runtime context, lacks business awareness, weak at proving exploitability. Passing SAST does not prove authorization or business logic is right.

**Assurance evidence:** ruleset/version, scan scope, commit/build ID, findings, triage, suppressions, and code fixes.

### 5.2. Dynamic Application Security Testing (DAST)

**DAST** sends requests to a running application and inspects responses to detect issues such as injection, security header/cookie misconfigurations, exposed endpoints, or faulty behaviors.

**Strengths:** observes runtime behavior and integrated configurations.

**Limitations:** depends on test identities, crawl coverage, data, and discovered routes; struggles with deep authorization or business logic; may mutate state.

DAST requires clarifying:

- Are authorization and a safe environment secured?
- Are accounts across multiple roles/tenants provided?
- Is the API specification complete?
- How are state-changing endpoints handled?
- Do scans traverse WAFs, reverse proxies, and authentication like production?
- Are false positives and destructive side effects checked?

Never extrapolate “DAST found nothing” into “the API has no BOLA/IDOR.”

### 5.3. Interactive Application Security Testing (IAST)

**IAST** observes a running application via instrumentation/agents, correlating dataflow/runtime signals with incoming test traffic.

Strengths: ties inputs directly to live execution paths. Limitations: sees only executed paths and depends on agent/framework support, overhead, and config. IAST replaces neither business tests nor code reviews.

### 5.4. Software Composition Analysis (SCA)

**SCA** inspects direct and transitive dependencies, versions, advisories, licenses, or metadata depending on the tool.

Distinguish:

- **Dependency present:** package resides in the artifact or dependency graph.
- **Known vulnerability matched:** version/conditions match an advisory.
- **Exposure/reachability:** whether vulnerable code can be invoked in the system.
- **Exploitability:** whether it can be exploited under real conditions.
- **Risk decision:** upgrade, mitigate, remove, or conditionally accept.

A high-CVSS CVE does not automatically prove the app is exploitable; conversely, dismissing a dependency as “not reachable” using weak analysis is invalid. Record **rationale, version, scope, and review deadline**.

### 5.5. Secret scanning

Searches for credentials or secret patterns in repositories, Git history, container layers, CI logs, artifacts, and authorized documents.

- Use synthetic/canary secrets to verify detection capability.
- Confirm findings before concluding a string is a real secret.
- If a real secret may be exposed, prioritize **revocation/rotation and investigation**, not just deleting the code line.
- Keep raw secrets out of reports/tickets.
- Document scanner coverage, false positives/negatives, and unscannable locations.

### 5.6. IaC, cloud, and container configuration testing

Evaluates Terraform, CloudFormation or similar templates, Kubernetes manifests, Dockerfiles, and runtime configs.

Examples:

- Cloud storage with out-of-policy public read access.
- IAM roles with overly broad wildcard permissions.
- Security groups exposing database ports to the Internet.
- Privileged Kubernetes pods or unnecessary `hostPath` mounts.
- `NetworkPolicy` failing to enforce designed default-deny.
- Images lacking proper provenance/signature policies.
- Auditing and encryption disabled.

**Passing manifests do not prove passing runtimes.** Check deployment drift, effective policies, actual permissions, and network flows.

### 5.7. Fuzz testing and property-based testing

**Fuzzing** generates or mutates vast inputs to uncover crashes, parser bugs, memory corruption, or unexpected states. **Property-based testing** checks invariants across generated input spaces.

Useful properties:

- No input from tenant A ever returns a tenant B resource.
- Malformed JWTs are never authenticated.
- Duplicate replays never execute a transfer twice.
- Once consumed, a single-use token cannot be consumed again.
- Every state transition satisfies server-checked preconditions.

Fuzzing is insufficient proof for business rules if input generators fail to model domain semantics. Manage seeds, corpora, scopes, sanitizers, resource bounds, and crash triage.

### 5.8. Manual code review and penetration testing

**Manual review** excels at finding:

- Authorization and business logic flaws.
- Confused deputy, tenant context, privilege escalation.
- Session lifecycles, retries, races, workflow abuse.
- Trust assumptions, crypto misuse, and insecure designs.

**Pentesting** chains steps to test real-world exploitability within approved scope. It reveals exploit chains yet remains a **point-in-time assessment** bound by time, scope, and permitted techniques.

A system passing a pentest last month can still introduce flaws in today's API edit. **Continuous testing does not make pentests obsolete, and pentests do not replace continuous controls.**

## 6. Method matrix: matching tools to questions

| Question | Primary method | Complementary | Overclaims to avoid |
| --- | --- | --- | --- |
| Does code concatenate SQL unsafely? | SAST + code review | Injection integration tests | Zero SAST findings means zero SQLi |
| Can user A read resource B? | Authorization negative tests | Manual review, pentest | DAST crawling suffices for BOLA |
| Do dependencies have risky advisories? | SCA/SBOM | Reachability, upgrade tests | CVE match means exploitable |
| Are secrets in images/logs? | Secret scanning | Canary tests, runtime log reviews | Zero findings means zero leaks |
| Is a cloud bucket publicly accessible? | IaC policy + runtime checks | Cloud config reviews | Sound template means sound runtime |
| Can tokens be replayed? | Stateful integration/concurrency tests | Protocol review | One sequential test catches races |
| Can MFA be bypassed via helpdesk? | Workflow review + abuse-case tests | Scoped pentest | UI login tests cover recovery |
| Is a scanner alert real? | Manual reproduction and triage | Code/runtime evidence | Every alert is a real vulnerability |
| Do detection rules alert reliably? | Safe signal simulation/drills | SIEM config/log review | Having logs means IR works |

Not every service needs every method at maximum depth; apply **risk-based assurance coverage**.

## 7. Requirement domains needing security testing

### 7.1. Authentication

Test:

- Logins with valid/invalid credentials, disabled accounts, lockouts, and anti-automation.
- MFA/step-up on sensitive actions.
- Session fixation, token expiry, logout/revocation, and refresh token rotation.
- JWT issuer, signature, audience, expiry, and algorithm policies.
- Recovery/reset, authenticator binding, and fallback paths.
- Can brute-force protections be abused for denial of service?
- IdP/federation flows, account linking, and callbacks/redirects.

Never assume authentication is strong just because the website has an MFA page.

### 7.2. Authorization and tenant isolation

Test **subject – action – object – context**:

- BOLA/IDOR: swapping object IDs of another tenant or user.
- BFLA: invoking functions restricted to another role.
- Mass assignment: clients injecting `ownerId`, `isAdmin`, or unauthorized states.
- Authorization across bulk APIs, exports, search, webhooks, and workers.
- Delegated access/impersonation and support staff privileges.
- Permission revocations, caches, and long-lived sessions.
- Negative tests at API and data layers; positive tests to avoid false denials.

**Controller role checks alone do not guarantee data-level isolation** if internal paths invoke services or queries without preserving scope.

### 7.3. Input validation and injection

Layers to examine:

- SQL/NoSQL queries, ORMs, shell/process invocations.
- Templates/renderers, XPath/LDAP, or other interpreters in use.
- XSS and context-specific output encoding.
- Headers, URLs, and redirect validation.
- Deserialization, XML parsers, file parsers.
- Path traversal, archive extraction, uploads.
- SSRF and egress/metadata endpoints.

Defenses must fit the sink. **Parameterized SQL** separates data from commands; regexes blocking a few characters cannot substitute for parameterization. **Output encoding** must match HTML, attribute, JavaScript, URL, or template contexts.

### 7.4. Cryptography, transport, and secret handling

Test:

- TLS configuration and enforcement across required boundaries.
- Absence of algorithms/modes prohibited by applicable baselines.
- Keys/secrets kept out of code, logs, and artifacts.
- Passwords stored using dedicated password hashing.
- Randomness/token generation using cryptographic PRNGs.
- Certificate validation, hostname checking, and trust stores.
- Key rotation, revocation, and backup lifecycles.
- Signature/MAC verification error handling without skipping checks.

Never invent crypto primitives; use vetted libraries and verify integration.

### 7.5. Data protection and privacy

Test:

- Fields returned match permissions with masking/minimization.
- PII stays out of purpose-unrelated logs, telemetry, and test artifacts.
- Export/DLP rules align with classification and destination.
- Retention/deletion and backup restores do not re-expose deleted data.
- Third-party payloads carry only strictly necessary data.
- Privacy consent/purpose gates where applicable.
- Cross-tenant leakage through search, caches, and analytics.

Security testing supports privacy assurance, but does not by itself confirm all legal obligations or processing bases are fulfilled.

### 7.6. Configuration and deployment

Test:

- IAM/permissions, secret management, network policies.
- Security headers, cookies, CORS/CSRF per architecture.
- Debug endpoints, actuator/management APIs, and error verbosity.
- Cloud storage ACLs, database/public ingress.
- Container capabilities, pod admission, signed artifacts.
- Logging/monitoring, secure defaults, and drift detection.
- Does production run the exact tested artifact?

Specifically, a passing CI pipeline while production runs a different image or disables security filters is an **assurance gap**.

### 7.7. Availability and abuse resistance

Test:

- Rate limiting per actor/tenant/action.
- Resource quotas, connection pools, queue backlogs.
- Request sizes, upload limits, parser timeouts.
- Retries/idempotency, lockout abuse, replays.
- Graceful degradation and fail-safe behaviors.
- Concurrent operations violating invariants.

Never execute disruptive stress tests against production without explicit scope and authorization.

## 8. From threat model to executable test cases

### 8.1. An Orders API scenario

Suppose a **Java/Spring Boot** ordering system supports:

- Customers viewing order details.
- Support staff viewing orders within assigned tenants.
- Admins processing refunds under specific rules.
- Workers emitting events and generating reports.

**Threat THR-ORDERS-01:** user A holds a valid access token yet swaps the order ID in a request to view user B's data in another tenant.

**Security requirement SEC-REQ-ORDERS-01:**

> Every order retrieval must bind to the verified tenant/principal; arbitrary resource IDs must never escape scope whether invoked via controller, service, or batch API.

**Security claim:** “Order queries return only data belonging to the caller's trusted tenant; for cross-tenant orders, zero data is disclosed.”

Minimum cases:

| ID | Principal | Resource | Expected | Rationale |
| --- | --- | --- | --- | --- |
| SEC-T01 | User A tenant A | Order A | Allow | Positive baseline |
| SEC-T02 | User A tenant A | Order B tenant B | Deny/no disclosure | Cross-tenant BOLA |
| SEC-T03 | User A tenant A | Non-existent | Not found | Separate messaging from data |
| SEC-T04 | Unauthenticated | Order A | Unauthorized | Authentication boundary |
| SEC-T05 | User A sends tenant B header | Order B | Deny | Client tampering |
| SEC-T06 | User A calls bulk export including B | Mixed orders | B excluded/denied per policy | Alternate path |
| SEC-T07 | Event worker holds tenant A context, order B | Order B | Deny/quarantine | Async boundary |
| SEC-T08 | Cache holds tenant B's response | Order B | Cannot retrieve B's data | Cache isolation |
| SEC-T09 | Membership A just revoked | Order A | Denied per revocation policy | Stale identity/permissions |

A test plan with negative cases but no positive cases struggles to catch misconfigurations that reject all requests.

### 8.2. Distinguishing vulnerability tests from assurance tests

- **Vulnerability tests** ask “can a flaw or exploit be triggered?”
- **Control verification tests** ask “does the control enforce a specific invariant?”
- **Assurance assessments** examine whether evidence is sufficient to conclude on risk objectives and scope.

A negative authorization test can serve both aims, yet conclusions remain bounded by the covered test cases, build, and flows.

## 9. Java/Spring Boot: implementing authorization enforcement and unit tests

### 9.1. Anti-pattern: fetching by ID alone

An endpoint is vulnerable if it queries the repository by order ID alone and returns data **without checking tenant/owner**:

~~~java
// INSECURE EXAMPLE:
public OrderView getOrder(UUID orderId) {
    return orderRepository.findById(orderId)
        .map(OrderView::from)
        .orElseThrow(ResourceNotFoundException::new);
}
~~~

Clients may guess or obtain UUIDs of orders in another tenant. Hard-to-guess UUIDs are **not** an authorization control.

### 9.2. Tenant-scoped design in the service layer

Assume the service receives a `VerifiedCaller` constructed by a trusted authentication layer, never deserialized directly from the HTTP request.

~~~java
public record VerifiedCaller(
        String subjectId,
        UUID tenantId) {
}

public interface OrderRepository {
    Optional<Order> findByIdAndTenantId(UUID orderId, UUID tenantId);
}

public record Order(UUID id, UUID tenantId, String status) {
}

public record OrderView(UUID id, String status) {
    public static OrderView from(Order order) {
        return new OrderView(order.id(), order.status());
    }
}

public final class ResourceNotFoundException
        extends RuntimeException {
}

@Service
public class OrderQueryService {
    private final OrderRepository repository;

    public OrderQueryService(OrderRepository repository) {
        this.repository = repository;
    }

    public OrderView getOrder(
            UUID orderId,
            VerifiedCaller caller) {
        Order order = repository
            .findByIdAndTenantId(orderId, caller.tenantId())
            .orElseThrow(ResourceNotFoundException::new);

        return OrderView.from(order);
    }
}
~~~

This is a **condensed example** illustrating the invariant: the repository must genuinely apply the tenant predicate in its query. Merely passing `VerifiedCaller` into the service **does not guarantee** the principal is trustworthy; the HTTP/security layer must validate the JWT/session, membership, and tenant mapping accurately. If finer owner/role rules exist, the service must enforce them too.

### 9.3. Unit security tests with JUnit 5 and Mockito

~~~java
@ExtendWith(MockitoExtension.class)
class OrderQueryServiceSecurityTest {
    @Mock
    OrderRepository repository;

    @InjectMocks
    OrderQueryService service;

    private final UUID tenantA = UUID.randomUUID();
    private final UUID tenantB = UUID.randomUUID();
    private final UUID orderId = UUID.randomUUID();

    @Test
    void sameTenant_canReadOrder() {
        VerifiedCaller caller = new VerifiedCaller("user-a", tenantA);
        Order order = new Order(orderId, tenantA, "PAID");

        when(repository.findByIdAndTenantId(orderId, tenantA))
            .thenReturn(Optional.of(order));

        OrderView view = service.getOrder(orderId, caller);

        assertEquals(orderId, view.id());
        assertEquals("PAID", view.status());
        verify(repository)
            .findByIdAndTenantId(orderId, tenantA);
    }

    @Test
    void otherTenant_cannotReadOrder() {
        VerifiedCaller caller = new VerifiedCaller("user-a", tenantA);

        when(repository.findByIdAndTenantId(orderId, tenantA))
            .thenReturn(Optional.empty());

        assertThrows(
            ResourceNotFoundException.class,
            () -> service.getOrder(orderId, caller));

        verify(repository)
            .findByIdAndTenantId(orderId, tenantA);
        verifyNoMoreInteractions(repository);
    }
}
~~~

**Limitations of this test:** using a mocked repository proves the service calls the tenant-scoped method with `tenantA` under simulated conditions. It **does not prove** SQL/JPA queries run accurately against the database, that `caller` is verified from real tokens, or that other endpoints/workers invoke the service safely.

Stronger evidence requires integration tests, API authorization tests, DB data verification, and cache/async checks based on risk.

### 9.4. Integration tests must check real failures and data outcomes

An integration test can configure:

- Two tenants A/B and one order in each tenant.
- Realistic tokens/sessions validating context through the security layer.
- Real or policy-compatible databases.
- Invoking `GET /api/orders/{orderId}`, exports, and sibling routes.
- Asserting status codes and confirming response bodies contain zero tenant B fields.
- Asserting the DB suffers no out-of-scope mutations on write actions.
- If 404 returns, confirming the request passed authorization/data scoping rather than failing route config.

**Never treat MockMvc with mocked services as proof of database RLS**, because actual queries never execute.

### 9.5. Security regressions after a fix

When fixing a BOLA defect:

1. Preserve the test reproducing the original bug.
2. Add negative tests for sibling endpoints.
3. Inspect bulk, export, worker, cache, and search paths.
4. Confirm positive paths are not falsely blocked.
5. Re-run against the fixed build and accurate configuration.
6. Record evidence ID, commit, test run, and reviewer.
7. If runtime-related, confirm production rollout or target environment within scope.

A merged pull request without redeployment and retesting **is insufficient to close a finding**.

## 10. Security testing complex business flows

Many severe vulnerabilities live not in parsers or CVEs, but in **state machines and business logic**.

### 10.1. Refund example

Suppose support staff can refund an order when:

- The order is paid.
- Refund amount does not exceed remaining refundable amount.
- Actor holds permission on the tenant and scope.
- Large refunds require separate approval.
- Replaying the same request never refunds twice.
- Audits record decisions and transactions.

Tests to run:

| Scenario | Expected |
| --- | --- |
| Authorized actor refunds within limit | Succeeds |
| Cross-tenant actor | Denied |
| Refund exceeding remaining balance | Denied |
| Refund on unpaid order | Denied |
| Missing approval for requested amount | Denied |
| Repeated request with same idempotency key | Does not refund twice |
| Two concurrent requests against low remaining balance | Total refunded never exceeds remaining balance |
| Amount altered post-approval | Old approval invalidated |
| Worker retries after timeout | No duplicate transaction |
| Admin role revoked prior to processing | Follows revocation policy |

A test asserting “refund API returns 200” fails to verify business invariants if the ledger debits twice under a race condition.

### 10.2. TOCTOU and race conditions

**Time-of-check to time-of-use (TOCTOU)** occurs when a condition checked at T1 changes before the action executes at T2.

Example: two refund requests both read `remaining=100` and each refunds 80; lacking proper transactions, locking, or constraints, both succeed for a total refund of 160.

Check:

- Atomic state transitions, transaction isolation, and optimistic/pessimistic locking.
- Idempotency and unique constraints.
- Consistency across database, payment provider, and event bus.
- Retry/rollback/compensation behavior.
- Audits and alerts when invariants are breached.

Use controlled repeated concurrency tests; **failing to trigger a race in a single run does not prove races are absent**.

### 10.3. Replay and consumed state

Single-use tokens—such as recovery tokens, coupon/transaction tokens, or password reset challenges—must be tested for:

- Single valid use.
- Sequential reuse.
- Concurrent reuse.
- Use after TTL expiration.
- Use on another account/purpose.
- Use across server restarts or retries.
- Whether rollbacks restore consumed state.

Persist single-use state on the **server** and enforce atomically. “Random-looking” tokens do not replace one-time enforcement.

## 11. Security testing in CI/CD

### 11.1. Multi-layer gate design

A pipeline may look like:

~~~mermaid
flowchart TD
    A["Pull Request"] --> B["Code review + unit security tests"]
    B --> C["SAST + secret scanning"]
    C --> D["SCA + IaC/image policy"]
    D --> E{"Fast gate passed?"}
    E -- "No" --> F["Triage / fix / documented exception"]
    F --> B
    E -- "Yes" --> G["Build immutable artifact"]
    G --> H["Integration/API security tests"]
    H --> I["Threat-based DAST / manual review as needed"]
    I --> J["Evidence collection + risk review"]
    J --> K{"Release criteria met?"}
    K -- "No" --> L["Block release or authorized approval"]
    K -- "Yes" --> M["Deploy + runtime verification"]
    M --> N["Continuous monitoring / retest"]
~~~

Actual stages vary by team and stack. Not every PR needs a full penetration test; run fast, high-value checks frequently and heavy tests based on changes and risk.

### 11.2. Example YAML pipeline plan (illustrative, runner-agnostic)

~~~yaml
pipeline: "secure-development-checks"
scope: "orders-api"
triggers:
  - "pull-request"
  - "main-merge"
  - "pre-release"
stages:
  - name: "security-unit-tests"
    required: true
    evidence: "junit-test-results"
  - name: "static-analysis"
    checks:
      - "sast"
      - "secret-scan"
    required: true
    evidence: "scanner-reports"
  - name: "composition-and-config"
    checks:
      - "sca"
      - "sbom"
      - "iac-policy"
    required: true
  - name: "integration-security"
    checks:
      - "object-level-authorization"
      - "session-and-token"
      - "critical-abuse-cases"
    required_for: "pre-release"
  - name: "runtime-validation"
    checks:
      - "deployed-policy"
      - "artifact-identity"
    required_for: "production"
release_policy:
  critical_unresolved_findings: "block-or-explicit-risk-decision"
  exceptions_require:
    - "risk-owner"
    - "justification"
    - "expiry"
    - "compensating-controls"
evidence:
  metadata:
    - "commit-id"
    - "artifact-digest"
    - "test-environment"
    - "tool-and-rule-versions"
    - "timestamp"
    - "reviewer"
~~~

This template expresses **control intent**, not copy-paste syntax for GitHub Actions, GitLab CI, Jenkins, or other engines. Where certain finding types are strictly non-releasable, policy must define concrete conditions rather than a generic “block-or-decision” rule.

### 11.3. Release gates must consider severity and policy, not counts alone

A gate can evaluate:

- Severity/impact and exploitability.
- Asset/tenant class and exposure.
- Valid evidence of false positives or non-applicability.
- Whether fixes exist and passed retest on the target artifact.
- Whether compensating controls and authorized residual-risk decisions exist.
- Whether scanners/tests errored or remained incomplete.
- Whether aging findings are overdue or recurring.
- Whether the deployed artifact matches the tested artifact.

**Failed or skipped test jobs must never default to PASS.** Maintain distinct **INCOMPLETE/BLOCKED** states.

### 11.4. Test reports are sensitive data requiring protection

Scanner reports and test artifacts can expose:

- Source paths, query strings, credentials, stack traces.
- Usernames or customer data.
- Internal API endpoints and network topology.
- Unremediated vulnerability details.
- Authorization tokens and HTTP request dumps.

Apply masking/redaction, RBAC, retention, and audits. Never publish raw reports containing secrets as public artifacts just to prove a pipeline ran.

## 12. Safe test environments and test data

### 12.1. Environments must be representative

A passing staging security test does not represent production if:

- The identity provider uses different policies.
- WAF, proxies, gateways, or TLS differ.
- Environment variables toggle security filters off.
- Database roles/RLS differ.
- `NetworkPolicy` is not enforced.
- Build images differ from the tested artifact.
- CORS/cookie/session configs differ.
- Production adds workers, queues, or integrations.
- SAST/DAST rules exclude critical directories or endpoints.

Explicitly document **environment parity** and divergences. When performing production validation, execute only assessed, approved checks with bounded impact.

### 12.2. Synthetic fixtures and data permissions

Prefer:

- Synthetic data matching schemas without real personal data.
- User A/B, tenant A/B, regular/admin roles with deliberate permission bounds.
- Canary values to detect log/data leakage.
- Test secrets/credentials unusable in production.
- Automated post-test cleanup per policy.
- Never using real customer accounts without explicit approved conditions.

A failed test must never leave behind lingering test admin accounts, public buckets, or active secrets.

### 12.3. Active testing that may cause disruption

Techniques such as broad fuzzing, aggressive scanning, overload payloads, account lockout tests, load/race tests, or parser stress checks require:

1. Explicit scope and authorization.
2. Bounds on rate, data, run windows, and duration.
3. Isolated environments or sandboxes.
4. Rollback plans and stop conditions.
5. Resource and impact monitoring.
6. Notifying owners/incident response when needed.
7. Transparent reporting of paths excluded due to operational risk.

**You do not need to trigger real outages** to verify controls. Use safe simulations, test doubles, bounded fault injection, and non-production environments.

## 13. Finding triage and treatment

### 13.1. Distinguishing alerts, findings, and confirmed vulnerabilities

- **Tool alert:** scanner signal flagging a suspicious condition.
- **Finding:** evaluated result with sufficient evidence, scope, and severity to record an issue or gap.
- **Confirmed vulnerability:** sufficient basis establishing a security defect and its impact/conditions.
- **False positive:** alert that does not represent a flaw under verified criteria.
- **Insufficient evidence:** lacking data to reach a conclusion.
- **Accepted risk/exception:** authorized risk-treatment decision that does not erase the underlying finding.

Triage should weigh not only CVSS or tool names, but also **assets, exposure, exploit preconditions, compensating controls, business impact, privileges, and evidence**.

### 13.2. Sample finding lifecycle

~~~mermaid
stateDiagram-v2
    [*] --> DETECTED
    DETECTED --> TRIAGE
    TRIAGE --> FALSE_POSITIVE: Sufficient evidence
    TRIAGE --> NEEDS_EVIDENCE: Insufficient info
    NEEDS_EVIDENCE --> TRIAGE: New evidence arrives
    TRIAGE --> CONFIRMED: Flaw verified
    CONFIRMED --> ASSIGNED
    ASSIGNED --> FIX_IN_PROGRESS
    FIX_IN_PROGRESS --> RETEST_PENDING
    RETEST_PENDING --> VERIFIED_FIXED: Retest passed
    RETEST_PENDING --> FIX_IN_PROGRESS: Retest failed
    CONFIRMED --> RISK_DECISION: Cannot fix immediately
    RISK_DECISION --> TIME_BOUND_EXCEPTION: Approved
    TIME_BOUND_EXCEPTION --> RETEST_PENDING: Fix available
    VERIFIED_FIXED --> CLOSED
    FALSE_POSITIVE --> CLOSED
~~~

If a finding reveals an active compromise or ongoing data exposure, trigger **incident response/containment** per risk level rather than waiting through standard lifecycle steps.

### 13.3. What belongs in a finding record?

| Field | Content |
| --- | --- |
| Finding ID | Durable identifier |
| Source | Tool/test/manual review and version |
| Requirement/control | Related security claim ID |
| Affected asset | Service, endpoint, environment, tenant/data class |
| Evidence | Steps, expected/actual, test run, and protected traces |
| Impact | What an attacker can achieve and preconditions |
| Severity/risk | Classification rules and rationale |
| Root cause | Design/code/config/process/evidence flaw |
| Owner | Accountable team or person |
| Target/remediation | Fix approach and due date |
| Retest criteria | Original failure scenario and regressions |
| Residual risk/exception | Approver, expiry, conditions |
| Closure | Build, deployment, reviewer, and verification results |

Never copy real secrets or full personal records into tickets. Use synthetic data and protected evidence references.

### 13.4. Root cause matters more than “adding one rule”

Example for BOLA:

- Do not just block one specific UUID.
- Fix the authorization model at service/data access layers.
- Sweep sibling endpoints, batches, and async paths.
- Build shared regression suites.
- Examine why design review, code review, and existing tests missed it.
- Update shared standards, checklists, or frameworks where needed.

Fixing a flaw in one spot while the pattern recurs across services signals a **systemic assurance gap**.

## 14. Security testing and evaluating assurance evidence

### 14.1. Three layers of effectiveness

| Layer | Question | Typical evidence |
| --- | --- | --- |
| **Design effectiveness** | Do controls and test objectives cover material threats? | Threat models, security requirements, architecture reviews, test strategies |
| **Implementation effectiveness** | Do code/configs enforce invariants accurately? | SAST, code reviews, unit/integration/DAST tests, IaC checks |
| **Operating effectiveness** | Do controls keep working across real builds/configs and over time? | Runtime validation, detection drills, incident/access reviews, periodic retests |

A unit test can prove a method handles test input properly, yet cannot prove production security filters are enabled or audit pipelines actually receive events.

### 14.2. Evidence quality requirements

Good evidence must be:

- **Relevant:** aligned to the security claim and trust boundary.
- **Accurate:** expected/actual outcomes and test statuses are undistorted.
- **Complete within scope:** population and untested paths are explicit.
- **Fresh:** tied to current build, artifact digest, ruleset, and environment.
- **Traceable:** links tests to requirements, findings, owners, and fixes.
- **Reproducible:** enough fixtures/methods to re-run in authorized environments.
- **Independent:** reviewer independence commensurate with risk.
- **Integrity-protected:** reports guarded against unauthorized edits.
- **Confidential:** avoids exposing secrets, PII, or unnecessary exploit details.

**Scanner versions and rulesets** matter: if two scans used different rules, a lower finding count does not prove safer code.

### 14.3. Sample assurance YAML record

Below is an **illustrative data template**, with no execution results yet:

~~~yaml
assessment_id: "SECURITY-TESTING-DEMO-007"
service: "orders-api"
module: "SECURITY_SECURITY_ASSURANCE"
control_owner: "Orders API Engineering"
risk_owner: "Orders Product Owner"
scope:
  environment: "integration"
  build: "demo-build-not-verified"
  apis:
    - "GET /api/orders/{id}"
    - "POST /api/orders/{id}/refund"
  excluded:
    - "production-runtime"
    - "third-party-payment-provider"
security_claims:
  - id: "SEC-REQ-ORDERS-01"
    description: "Cross-tenant order access is denied"
  - id: "SEC-REQ-REFUND-02"
    description: "Refund cannot exceed authorized remaining amount"
test_plan:
  - id: "SEC-T01"
    category: "positive-authorization"
    status: "NOT_RUN"
  - id: "SEC-T02"
    category: "negative-authorization"
    status: "NOT_RUN"
  - id: "SEC-T03"
    category: "concurrent-business-logic"
    status: "NOT_RUN"
  - id: "SEC-T04"
    category: "dependency-and-config"
    status: "NOT_RUN"
scanners:
  sast_version: "NOT_VERIFIED"
  sca_version: "NOT_VERIFIED"
  rule_set: "NOT_VERIFIED"
evidence_refs: []
design_review: "PENDING"
implementation_review: "NOT_VERIFIED"
operating_review: "NOT_VERIFIED"
findings: []
assessment_conclusion: "INSUFFICIENT_EVIDENCE"
confidence: "LOW"
next_action: "Execute tests and review evidence"
exception:
  approved: false
  approver: null
~~~

Never populate PASS with only a test plan. Real projects must record actual results, commits/digests, timestamps, runner details, environments, reviewers, and protected references.

### 14.4. Assurance conclusions must be bounded

Suggested states:

- **Effective in assessed scope:** sufficient evidence supports tested claims and execution paths.
- **Partially effective:** some controls or flows pass, yet gaps remain.
- **Ineffective:** evidence demonstrates behavior violating requirements.
- **Insufficient evidence:** coverage or evidence quality is lacking.
- **Exception approved:** residual risk accepted under authority; not an effective control.
- **Not applicable:** confirmed justification that it does not apply.

Avoid unqualified claims like “application is secure.” State: “Cross-tenant GET/EXPORT scenarios tested on build X in integration passed per test plan Y; backup/analytics and production operating evidence are not yet assessed.”

## 15. Metrics and proper interpretation

| Metric | Usage | Limitations |
| --- | --- | --- |
| **Security requirement test coverage** | % claims backed by relevant tests | Having tests does not mean tests are rigorous |
| **Risk-weighted coverage** | High-risk paths prioritized over low-sensitivity ones | Requires transparent weighting methodology |
| **Negative authorization test coverage** | Routes/actions tested for out-of-scope access | Missing alternate paths can hide bypasses |
| **High-severity open findings** | Supports release decisions and fix ordering | Severity requires weighing real exposure and risk |
| **Verified fix rate** | Findings passing retest | Ticket closed is insufficient |
| **Time to remediate/retest** | Risk reduction latency | Measure from consistent baselines |
| **Recurring vulnerability patterns** | Systemic or training gaps | Needs root-cause categorization |
| **SAST/DAST signal quality** | False positives/true positives in scope | Varies by ruleset and test coverage |
| **SCA inventory/SBOM coverage** | Visibility into active artifacts/dependencies | SBOM alone does not prove zero vulnerabilities |
| **Pipeline security gate reliability** | % gates completing and failing per policy | PASS via skips creates illusions |
| **Production drift** | Divergence between tested artifact/config and runtime | Requires runtime validation |
| **Evidence freshness** | Whether test results still match current builds | One stale report cannot replace fresh tests |

**Hypothetical example:** 50 security requirements apply to a release; 38 have reviewed tests, 7 remain untested, and 5 have failing evidence. **Verified test coverage = 38/50 = 76%** if the numerator counts requirements with test evidence. That number **does not mean the system is 76% secure**; those 5 failures could be the most severe requirements.

### 15.1. Avoid gaming the wrong metrics

A team can shrink finding counts by disabling scanner rules, lowering severities, or skipping integration tests. Dashboards look greener while assurance weakens. Monitor **coverage, detection quality, remaining risk, retest rates, and exception status** together.

### 15.2. Never mix denominators

Passing test counts, scanned endpoints, vulnerability counts, and verified requirements **do not share a common denominator**. When aggregating, define the metric, scope, period, data source, and deduplication method.

## 16. RACI and testing governance

| Role | Responsibility | Never assume |
| --- | --- | --- |
| **Security architect** | Defines threats, control objectives, and test strategy | Designed means implemented |
| **Product/risk owner** | Risk levels and release decisions within authority | Can waive mandatory obligations |
| **Engineering/app owner** | Implements controls, unit/integration tests, fixes findings | Merged PR means verified fix |
| **Security testing/AppSec** | Test methods, scanners, manual reviews, triage | Scanners are the sole source of truth |
| **QA/test engineering** | Test infra, functional/security regressions | Only QA owns security |
| **Platform/SRE** | Pipelines, IaC, runtime configs, and observability | CI PASS represents production |
| **Identity/data owner** | Access policies, secrets, and data rules | Technical permissions automatically match business policy |
| **Assurance/auditor** | Reviews sufficiency, independence, and evidence limits | Automatically owns bug fixing |
| **Incident response** | Contains, investigates, and runs post-mortems on incidents | Wait for next release cycle before acting |

Illustrative RACI:

| Activity | App owner | AppSec | Platform/SRE | Risk owner | Assurance |
| --- | --- | --- | --- | --- | --- |
| Define security tests from requirements | R | **A/R** | C | C | C |
| Write authorization tests | **A/R** | C | I | I | C |
| Run SAST/SCA/secret scans in CI | R | **A** | R | I | C |
| Test network/IaC/runtime configs | C | C | **A/R** | I | C |
| Fix vulnerabilities | **A/R** | C | R when relevant | I | C |
| Independently review findings and evidence | C | C | C | I | **A/R** |
| Decide residual risk | C | C | C | **A/R** | I |
| Retest and verify deployment | **A/R** | R | R | I | C |

Actual responsibilities must reflect the organization. For critical findings, enforce independence and separation of duties when the same group detects, fixes, and approves closure.

## 17. Common mistakes in security testing

### 17.1. Running a scanner and declaring done

**Wrong:** tool reports “0 critical” so the release is safe.

**Right:** define control claims, test trust boundaries, business logic, and coverage; review findings and gaps.

### 17.2. Testing only happy paths

**Wrong:** only test that customers can view their own orders.

**Right:** add wrong tenant, wrong role, missing identity, revoked membership, and alternate endpoints.

### 17.3. Negative tests failing for the wrong reason

**Wrong:** request returns 403 due to a missing CSRF token, yet authorization is marked PASS.

**Right:** verify authentication/authorization execution paths and pair with positive controls.

### 17.4. Over-mocking in integration tests

**Wrong:** treating MockMvc with a mocked repository as evidence for database RLS.

**Right:** unit tests verify services, integration tests verify DB policies, API tests verify security chains and appropriate runtimes.

### 17.5. Ignoring dependency exposure

**Wrong:** treating every CVE match as exploitable or every suppressed CVE as risk-free.

**Right:** verify artifact, version, reachability, exploit preconditions, and time-bound risk decisions.

### 17.6. Careless use of production data

**Wrong:** copying customer records onto laptops for pentesting.

**Right:** synthetic fixtures, approvals, isolated environments, and protected evidence.

### 17.7. Forgetting workers, caches, and secondary APIs

**Wrong:** securing the main GET endpoint while bulk exports, search, or async workers bypass authorization.

**Right:** map full data flows and test across boundaries.

### 17.8. Fixing without retesting

**Wrong:** treating merged PRs or Done tickets as effective controls.

**Right:** verify the original bug no longer reproduces on the fixed artifact, regressions pass, and production rollout occurred if in scope.

### 17.9. Skipped CI jobs showing green

**Wrong:** counting dependency failures or test timeouts as PASS.

**Right:** enforce distinct BLOCKED/INCOMPLETE states and release-gate handling.

### 17.10. Reusing old test results after config changes

**Wrong:** changing the identity provider, feature flags, or policies while citing pre-change reports.

**Right:** trigger retests and runtime validation across modified trust boundaries.

### 17.11. Mishandling false positives and false negatives

**Wrong:** dismissing all alerts as false positives without evidence, or trusting scanners to catch everything.

**Right:** evidence-based triage, rule tuning, checking detection coverage and blind spots.

### 17.12. Equating security testing with pentesting

**Wrong:** annual pentesting only, lacking unit/integration security tests and CI gates.

**Right:** continuous testing and periodic risk-based manual assessments reinforcing each other.

### 17.13. Counting bugs while ignoring exposure time

**Wrong:** celebrating fewer findings while a critical flaw sits open indefinitely.

**Right:** track impact, age, exposure, mitigations, closure evidence, and residual risk.

### 17.14. Concluding beyond evidence scope

**Wrong:** 10 passing API tests → the whole system is “secure.”

**Right:** specify tested routes, user roles, build, environment, exclusions, and confidence.

## 18. Security testing practical checklist

- [ ] Assets, risk tiers, data classifications, and threat scenarios are defined.
- [ ] Architecture/DFDs, trust boundaries, and security requirements exist.
- [ ] Each critical requirement has a test objective, security claim, and owner.
- [ ] Test plans distinguish positive, negative, boundary, bypass, and failure modes.
- [ ] Authentication, sessions, and MFA/recovery tests exist where in scope.
- [ ] Object-level and function-level authorization tests exist.
- [ ] Cross-tenant, cross-user, bulk/export, and delegated access are tested.
- [ ] Input validation, injection, output encoding, uploads, SSRF, and redirects are covered appropriately.
- [ ] SAST and code reviews cover critical code areas.
- [ ] SCA/dependency inventories, SBOMs if needed, and vulnerability triage are active.
- [ ] Secret scanning covers repos, history, images, artifacts, and logs per scope.
- [ ] IaC/cloud/container/security configuration tests exist.
- [ ] DAST/IAST/fuzz/manual pentests are selected per threat, scope, and authorization.
- [ ] Tests cover business logic, replay, state transitions, retries, and concurrency.
- [ ] Fail-safe behavior is tested when identity/policy/secret services are unavailable.
- [ ] Test fixtures expose no personal data or production secrets.
- [ ] CI gates distinguish PASS, FAIL, NOT RUN, and BLOCKED.
- [ ] Skipped checks or tool errors never auto-convert to PASS.
- [ ] Findings specify requirement, impact, evidence, owner, due date, and severity/risk.
- [ ] Exceptions/risk acceptances carry approver, conditions, expiry, and compensating controls.
- [ ] Retests verify fixes on the appropriate build/deployment.
- [ ] Evidence records tool/rule versions, commits, artifact digests, and environments.
- [ ] Runtime configuration verification and drift monitoring exist where applicable.
- [ ] Logs/test reports are protected without storing raw PII or unnecessary tokens.
- [ ] Metrics track coverage, open risks, retests, and evidence freshness.
- [ ] Retest triggers exist on identity, authorization, API, dependency, data flow, and config changes.
- [ ] Assurance conclusions state scope, limitations, confidence, and residual risk.

Checklists help govern the process. Ticking every item **never replaces test execution and evidence evaluation**.

## 19. Self-check questions

1. How does security testing differ from security assurance?
2. Why does a functional test returning 200 fail to prove safe authorization?
3. When should you select SAST, DAST, IAST, or manual review?
4. Why is an SCA CVE match insufficient to confirm exploitability?
5. Which data sources beyond source code must secret scanning check?
6. Does a negative test returning 403 always prove the policy is right?
7. Which metadata must a security test case record for auditability?
8. Why must positive tests accompany negative authorization tests?
9. In a multi-tenant Orders API, which test verifies BOLA?
10. Are Mockito unit tests sufficient to verify database RLS? Why?
11. How can a worker holding broad service-account permissions create a confused deputy flaw?
12. Why might a race condition fail to appear on the first test run?
13. When must idempotency and replay protection be tested?
14. Why does a passing CI scan not automatically prove production runtime safety?
15. If a scanner fails to run due to timeout, how should the release gate treat its status?
16. How should threat models prioritize testing?
17. When a secret is found in Git history, why is deleting the code line insufficient?
18. When can pentesting pose availability risks, and what preconditions apply before running?
19. Which evidence closes a BOLA finding after remediation?
20. Which factors determine severity/risk beyond the CVE identifier alone?
21. Why does an approved exception not mean a security control passes?
22. If test coverage is 76%, can you conclude the system is 76% secure? Why?
23. Which changes in Secure SDLC should trigger retesting?
24. How do you distinguish an evidence gap, a design gap, and an implementation gap?
25. Design three security claims and one negative test for each in a refund flow.

## 20. Summary

**Security testing** intentionally verifies whether a system enforces its **security requirements and controls** against relevant threat scenarios. A strong program combines **unit, integration, API, and runtime security tests with SAST, SCA, secret scanning, DAST/IAST, IaC/container checks, fuzzing, and manual reviews** scaled by risk—covering **authentication, authorization, business logic, crypto, secrets, data protection, configuration, dependencies, and supply chains**. Real testing value stems from **measurable security claims, positive/negative and bypass cases, provenance-backed evidence, triaged findings, remediation, and retesting on actual artifacts**. Within **SECURITY_SECURITY_ASSURANCE**, never claim “secure” merely from green tools; conclusions must explicitly specify **scope, timeframe, build, environment, coverage, limitations, and residual risk**, continuously updated as systems evolve.
