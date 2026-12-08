# Combining Design Review, Analysis, and Threat-Model-Driven Testing

A report-download feature may pass every happy-path unit test, use injection-safe SQL queries, and contain zero hardcoded passwords yet still expose another customer's reports. Simply swapping a report ID in the request can let a user retrieve documents they do not own if **per-resource authorization checks** are omitted.

This problem is not solved by "running way more random tests." Teams must know **which assets need protection, who can influence inputs, where trust boundaries lie, and what happens when an assumption breaks**. Only then can they choose the right design reviews, analyses, and tests.

In the **CODE_QUALITY_FUNDAMENTALS** module, the goal is understanding what makes source code **reliable, understandable, and maintainable**. In the **Security** chapter, this lesson focuses on coordinating **threat modeling**, **design review**, **code and dependency analysis**, and **security testing** to produce meaningful evidence of protective behavior.

## Learning Objectives

After this lesson, you will be able to:

- Identify assets, principals, data flows, entry points, assumptions, and **trust boundaries** of a feature.
- Write concrete threat scenarios grounded in actor capabilities rather than vague notes like "security risk exists."
- Use STRIDE as a **question-prompting checklist** and prioritize fixes by impact, likelihood, and real system conditions.
- Distinguish flaws caught by **design review**, **SAST**, **SCA**, **dynamic testing**, **authorization testing**, and operational observability.
- Link **threats → controls → verification evidence → residual risks**, so "green tests" are never confused with "proven secure."

## 1. Why Threat-Model Before Choosing Tools?

Security is not merely having few syntax bugs or avoiding a handful of risky functions. Security is a property of a **running system in a concrete context**: who may read data, who may alter data, which components are trusted, what constraints must hold, and what happens when they fail.

For example, static analysis can warn about SQL string concatenation, yet struggles to deduce on its own that user A **must not download reports owned by user B**, if that ownership rule is never expressed in code or verified by tests.

Conversely, a single test confirming user A cannot download user B's report still does not prove other paths are safe—such as bulk-export endpoints, previews, temporary download URLs, or background jobs.

A useful **threat model** answers:

1. **What are we protecting?** Personal data, payment info, system secrets, business correctness, availability.
2. **Who can affect what?** Logged-in users, unauthenticated users, partner systems, operators, automated tasks.
3. **Through which components and boundaries does data flow?** Client devices, APIs, services, databases, object storage, queues.
4. **What could go wrong or be abused?** Identity spoofing, privilege escalation, data disclosure, tampering, resource exhaustion.
5. **Which controls prevent, detect, or limit harm?** Authn/authz checks, data constraints, resource bounds, event logging, isolation.
6. **How do we prove controls work in key scenarios?** Reviews, analyses, boundary tests, fault injection, and monitoring.

The goal is not predicting every actor's behavior at all times, but **bringing critical security assumptions into the open** so design and verification become targeted.

## 2. Identifying Assets, Data Flows, and Trust Boundaries

Suppose a system exposes a hypothetical API:

~~~http
GET /api/reports/{reportId}/download
Authorization: Bearer <access-token>
~~~

Business rules state: a user may only download reports they own; missing or unauthorized reports must never return content. Reports reside in object storage, while ownership metadata lives in a database.

This is an illustrative teaching scenario, **not a deployed production protocol**.

### Simplified Data Flow

~~~text
 [Browser / client app]
       |
       | reportId (untrusted), access token
       v
 +--------------------------+
 | API / auth layer         |
 | Verify identity          |
 +--------------------------+
       | authenticated principal
       | caller-chosen reportId
       v
 +--------------------------+
 | ReportService            |
 | Enforce resource-owner   |
 | permission check         |
 +--------------------------+
       |                      |
       v                      v
 [Metadata database]    [Object storage]
  ownerId, storageKey     report contents
       |                      |
       +-----------+----------+
                   |
                   v
             Download result
~~~

**Trust boundaries** are where data or authority gets interpreted differently. For example:

- `reportId` from the URL is caller-controlled: **never trust that the sender owns that ID**.
- The access token arrives from the client: only after verification by the auth mechanism does the system establish a **trusted principal** for the request.
- Even an internal service must check **resource-level permissions**, rather than assuming "passing the API layer means all report IDs are authorized."
- Object storage uses internal location keys; never let a client supply an unrestricted storage key without proper permission binding.

### Assets and Properties to Protect

| Asset / Activity | Property to Protect | Example Violation |
| --- | --- | --- |
| Report content | **Confidentiality** | User A downloads user B's report |
| Report ownership metadata | **Integrity** | Regular user alters ownership to themselves |
| Requester identity | **Authenticity** | API accepts `userId` from query string and treats it as logged-in user |
| Document download events | **Accountability** | Cannot trace which actions led to anomalous access |
| Report download service | **Availability** | Repeated or oversized downloads exhaust system resources |

Identifying assets clarifies **the cost of a failure**. A financial reporting system's priorities differ from a public document-sharing app; no single risk list fits every product.

## 3. Using STRIDE to Elicit Scenarios

**STRIDE** is a threat categorization method. It works well as a **checklist for asking questions**, not a security certification or automated bug finder.

| STRIDE Category | Question for Report Download API | Example Control to Consider |
| --- | --- | --- |
| **S — Spoofing** | Can someone send requests using another user's identity? | Token verification, session management, deriving principal solely from verified auth |
| **T — Tampering** | Can someone alter `reportId` or storage keys to swap downloaded files? | Resource-scoped permission checks, distrusting client parameters, protecting metadata |
| **R — Repudiation** | Are sensitive requests and allow/deny decisions traceable? | Contextual audit logs protected against unauthorized edits |
| **I — Information disclosure** | Can someone download or infer another user's data? | Per-object access control, minimal returned fields, non-leaking error messages |
| **D — Denial of service** | Can repeated or huge download requests exhaust resources? | Load limits, timeouts, connection caps, resource bounds |
| **E — Elevation of privilege** | Can a regular user gain admin rights or cross tenants? | Server-side authorization, least privilege, scoped data queries |

One threat often spans multiple STRIDE categories. For instance, **direct access to an unowned resource** (often called BOLA/IDOR in APIs) is both an **access-control** issue and an **information disclosure** path. There is no need to force each flaw into a single rigid label.

### Writing Testable Threat Scenarios

A vague description:

> "Risk of data leak."

A concrete scenario:

> **Actor:** Logged-in user A lacking permission on report B. **Entry point:** `GET /api/reports/{reportId}/download`. **Control:** A can change `reportId` in the path. **Failure condition:** Service fetches the report by ID without binding to the principal. **Impact:** Returns report B's bytes to A. **Expected control:** Report lookup must constrain ID to the authenticated owner; never read content without permission.

This scenario is concrete enough to drive **review criteria**, **defensive code**, and **negative tests**: attempt accessing report B as principal A and verify no content is returned.

## 4. Assessing Risk to Know What to Verify First

Not all scenarios share equal priority. Before ranking, confirm **assumptions and scope**. A practical evaluation weighs:

- **Impact:** harm if realized, e.g., sensitive data exposed, privileges hijacked, business halted.
- **Likelihood / exploitability:** attack-surface reachability, difficulty, and active mitigations.
- **Exposure:** public-facing vs. internal API, accessible user base, data present.
- **Detection and recovery:** monitoring, revocation, blast-radius limits, rollbacks.

**Illustrative** priority table (not a formal risk assessment):

| Scenario | Assumed Conditions | Relative Priority |
| --- | --- | --- |
| Regular user downloads others' sensitive reports | Internet-facing endpoint, private data | **High** |
| Single huge download exhausts memory | No size/concurrency caps yet | **High or medium**, depending on scale/impact |
| Logs missing correlation IDs | Other monitoring already exists | **Medium or low**, depending on traceability needs |
| Error message exposes internal class name | Contains no other sensitive data | **Needs assessment**, not automatically equivalent to user data leak |

What matters is not labeling everything "high," but documenting **reasoning, accountable owners, and required evidence** before accepting residual risk.

## 5. Design Review: Checking Decisions Tools Struggle to Understand

**Design review** examines how components collaborate, who holds authority, and which boundaries protect assets. In the report-download API example, essential questions include:

1. Is `principalId` produced by trusted authentication or taken from request parameters?
2. Do all report-retrieval paths (download, preview, batch export, email delivery) enforce the same ownership rule?
3. Does the repository enforce **ID + owner/tenant**, or load the object first and hope callers check?
4. Do object storage keys come from a trusted database or client selection?
5. Does any direct URL fetch files while bypassing the permission-checking service?
6. If permissions change between check and read, how is the consistency contract handled?
7. Are limits set on size, duration, connections, download counts, and failure handling?
8. Do logs preserve enough investigation context without recording tokens or private content?

These questions catch **missing business constraints** that syntax-scanning tools often cannot infer.

### A Design Choice That Makes Permissions Visible in the Contract

Instead of a repository exposing only:

~~~java
Optional<ReportMetadata> findById(ReportId id);
~~~

design a query tailored to ownership-required operations:

~~~java
Optional<ReportMetadata> findOwnedById(
    ReportId id,
    UserId authenticatedUser
);
~~~

The second method's contract means **return a result only if the report belongs to the authenticated principal**. Both name and signature clarify intent right at the call site. Still, **naming it well does not guarantee the implementation is right**. The real adapter must enforce owner/tenant filters in the query and be verified by multi-user integration tests.

## 6. Java Example: Enforcing Permission Checks in the Report Download Path

Suppose the system defines the following types and interfaces in Java 17. In a real project, place `public` declarations in their matching `.java` files.

~~~java
public record UserId(String value) {
    public UserId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("userId is required");
        }
    }
}

public record ReportId(String value) {
    public ReportId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("reportId is required");
        }
    }
}
~~~

~~~java
import java.util.Objects;

public record ReportMetadata(
    ReportId id,
    UserId ownerId,
    String storageKey
) {
    public ReportMetadata {
        Objects.requireNonNull(id, "id");
        Objects.requireNonNull(ownerId, "ownerId");
        if (storageKey == null || storageKey.isBlank()) {
            throw new IllegalArgumentException(
                "storageKey is required"
            );
        }
    }
}
~~~

~~~java
import java.util.Optional;

public interface ReportRepository {
    Optional<ReportMetadata> findOwnedById(
        ReportId reportId,
        UserId authenticatedUser
    );
}

public interface ReportStorage {
    byte[] read(String storageKey);
}
~~~

The service reads file bytes only after the repository returns authorized metadata:

~~~java
import java.util.Objects;

public final class ReportService {
    private final ReportRepository repository;
    private final ReportStorage storage;

    public ReportService(
        ReportRepository repository,
        ReportStorage storage
    ) {
        this.repository = Objects.requireNonNull(repository);
        this.storage = Objects.requireNonNull(storage);
    }

    public byte[] download(UserId principalId, ReportId reportId) {
        Objects.requireNonNull(principalId, "principalId");
        Objects.requireNonNull(reportId, "reportId");

        ReportMetadata report = repository
            .findOwnedById(reportId, principalId)
            .orElseThrow(ReportNotFoundException::new);

        return storage.read(report.storageKey());
    }
}

final class ReportNotFoundException extends RuntimeException {
}
~~~

### Security Assumptions That Must Be Understood

- `principalId` **must be created by the authentication layer after verifying identity**, never taken straight from `?userId=...` or client JSON. Here `ReportService` trusts calls from a trusted adapter; the `UserId` type itself proves nothing about authentication.
- `findOwnedById` must **genuinely constrain the resource to authorized users/tenants**. If the adapter returns arbitrary metadata by `reportId` alone, the service will still leak data.
- `storageKey` must come from permission-checked metadata, never an arbitrary request key. Object storage itself also needs properly scoped access rights.
- `ReportNotFoundException` may map to HTTP `404` for both "missing" and "unauthorized" to limit information disclosure. Even so, sharing a status code **does not guarantee** side channels like timing or logs won't reveal existence.
- Reading an entire file into `byte[]` suits only **suitably bounded sizes**. Larger reports require streaming, timeouts, and resource quotas—availability protections not fully shown in this snippet.
- If ownership can change concurrently with downloads, define **permission validity points**, transactions, or consistency mechanisms. A single check prior to reading does not solve every revocation scenario on its own.

This example mainly demonstrates **the permission-decision path** and dependency boundaries. It is not a full server, nor does it replace real authentication, TLS, session management, storage hardening, or multi-tenant rules.

## 7. Testing Driven by Threats, Not Only Happy Paths

For the threat where user A tries downloading B's report, tests should verify **not just the exception**, but also **zero content reads from storage**.

A minimal test suite can use an in-memory repository enforcing the ownership contract and a storage stub counting reads:

~~~java
import java.nio.charset.StandardCharsets;

final class RecordingReportStorage implements ReportStorage {
    private int reads;

    @Override
    public byte[] read(String storageKey) {
        reads++;
        return "REPORT CONTENT".getBytes(StandardCharsets.UTF_8);
    }

    int reads() {
        return reads;
    }
}
~~~

~~~java
import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.Optional;
import org.junit.jupiter.api.Test;

class ReportServiceTest {
    private static final UserId ALICE = new UserId("alice");
    private static final UserId BOB = new UserId("bob");
    private static final ReportId REPORT_B = new ReportId("report-b");

    private ReportRepository repository() {
        Map<ReportId, ReportMetadata> reports = Map.of(
            REPORT_B,
            new ReportMetadata(REPORT_B, BOB, "internal/report-b")
        );

        return (id, principal) -> Optional.ofNullable(reports.get(id))
            .filter(report -> report.ownerId().equals(principal));
    }

    @Test
    void ownerCanDownloadReport() {
        RecordingReportStorage storage = new RecordingReportStorage();
        ReportService service = new ReportService(repository(), storage);

        byte[] result = service.download(BOB, REPORT_B);

        assertArrayEquals(
            "REPORT CONTENT".getBytes(StandardCharsets.UTF_8),
            result
        );
        assertEquals(1, storage.reads());
    }

    @Test
    void anotherUserCannotReadReportContents() {
        RecordingReportStorage storage = new RecordingReportStorage();
        ReportService service = new ReportService(repository(), storage);

        assertThrows(
            ReportNotFoundException.class,
            () -> service.download(ALICE, REPORT_B)
        );
        assertEquals(0, storage.reads());
    }

    @Test
    void missingReportDoesNotAccessStorage() {
        RecordingReportStorage storage = new RecordingReportStorage();
        ReportService service = new ReportService(repository(), storage);

        assertThrows(
            ReportNotFoundException.class,
            () -> service.download(
                BOB, new ReportId("missing-report")
            )
        );
        assertEquals(0, storage.reads());
    }
}
~~~

These tests prove **how the service handles outcomes from `ReportRepository`'s contract**, covering both authorized and unauthorized paths. Yet they **do not prove the real repository honors the contract**: the test fake implements ownership filtering itself, whereas a real database adapter could accidentally omit `ownerId`.

Therefore, add **integration tests** running through the real adapter with at least two users and multiple records owned by different principals. Also test tenant isolation if multi-tenant. HTTP-level tests must verify principals derive from verified tokens/sessions, never from caller-supplied `userId` parameters.

### From Scenarios to Test Cases

| ID | Input Condition | Expected Behavior | Boundaries to Test |
| --- | --- | --- | --- |
| AUTH-01 | No valid identity | No content accessed; auth error per contract | HTTP/authentication integration |
| AUTH-02 | B owns report B | Successfully downloads report B | Service + storage integration |
| AUTH-03 | A requests B's report ID | No content returned; no unauthorized storage read | Service, repository, HTTP |
| AUTH-04 | Report does not exist | No content returned; error reveals no excess info | Service + HTTP |
| AUTH-05 | Client sends `userId=B` while logged in as A | Parameter ignored for principal resolution | HTTP/authentication integration |
| AUTH-06 | User requests many concurrent downloads | Stays within committed resource bounds | Controlled load/abuse tests + observability |
| AUTH-07 | Permission revoked mid-processing | Matches confirmed permission-validity policy | Integration/concurrency tests |

Tests must stem from **threat models and protective contracts**, not solely from branches seen inside code.

## 8. Coordinating Analysis and Testing Techniques

No single tool sees every dimension. Together they complement one another when asked the right questions.

| Activity | Strengths | Typical Limitations | Role in Example |
| --- | --- | --- | --- |
| **Design review** | Spots missing permission boundaries, flawed flows, bad assumptions | Depends on model quality and reviewer expertise | Confirm every download path binds principal–report |
| **Security-focused code review** | Inspects concrete rule enforcement in code | Hard to cover all combinations in large systems | Review `findOwnedById` adapter and principal construction |
| **SAST** (Static Application Security Testing) | Finds dangerous patterns, data flows, risky API calls | Has false positives/negatives; misses business ownership rules | Trace untrusted inputs reaching queries/file reads |
| **SCA** (Software Composition Analysis) | Identifies libraries, versions, known supply-chain risks | Does not catch logic bugs; requires impact evaluation | Inspect auth, parser, and HTTP client dependencies |
| **Security-driven unit tests** | Fast, reproducible checks on modeled conditions | Fakes do not prove real adapters behave right | Verify A cannot read B's report through service |
| **Integration/contract tests** | Verifies real wiring across layers and adapter contracts | Higher setup cost, environment-dependent | Confirm DB query filters by owner/tenant |
| **Dynamic security testing / DAST** | Observes running app behavior from external interfaces | Lacks internal visibility; needs seeded states | Verify authn/authz and actual HTTP responses |
| **Fuzzing / property-based testing** | Discovers edge cases, malformed inputs, unexpected interactions | Needs clear oracles/invariants; does not replace policies | Generate invalid IDs, verify no leaks or hangs |
| **Focused manual testing** | Explores multi-step flows and subtle assumptions | Depends on scope, skill, and point in time | Probe permission revocation, alternate download paths |
| **Operational monitoring** | Detects runtime anomalies and aids investigation | Post-facto observation, not prevention | Watch spikes in denied requests or abnormal download volume |

### Key Reminders on SAST and SCA

SAST can flag SQL string concatenation or input-derived file paths, yet a `repository.findById(id)` call **cannot prove unauthorized access** if the tool has no knowledge of ownership rules. Business scenarios still need review and testing.

SCA flags dependencies with security advisories or discontinued support in available databases, yet findings need **impact evaluation against real configs and execution paths**. Zero alerts at scan time does not prove a dependency is bug-free.

Likewise, DAST finds real issues against running interfaces, yet "no issues found" applies only to **tested scope and cases**, never certifying the whole system.

## 9. Traceability Matrix: From Threats to Evidence

To prevent deploying controls without verifying them, track them in a simple matrix:

| Threat ID | Scenario | Planned Control | Required Evidence | Risks to Monitor |
| --- | --- | --- | --- | --- |
| TH-01 | Client spoofs another principal | Principal derived from verified auth | Adapter review + HTTP test with spoofed `userId` | Auth misconfiguration, token misuse |
| TH-02 | A downloads B's report | Query filters by owner/tenant | Unit test, repository integration, multi-user HTTP test | Alternate download path bypassing checks |
| TH-03 | Client manipulates storage key | Internal keys taken strictly from authorized metadata | Data-flow review + negative tests | Direct storage URLs or overly broad storage rights |
| TH-04 | Logs leak tokens/private data | Restricted logging and sensitive-data scrubbing | Log review + tests with fake canary data | Uncovered error paths |
| TH-05 | Large/repeated download requests | Size caps, concurrency caps, timeouts | Safe bounded load/abuse tests | Real traffic patterns differing, infra limits |
| TH-06 | Permissions revoked during download | Clear validity point and consistency constraints | Transaction review + concurrency tests | Drift between DB, cache, and storage |

**A traceability matrix need not list only automated tests.** Confirmed design decisions, verified protective configs, dependency release controls, and runtime monitoring are also evidence. However, evidence records must include **scope, verifier, outcome, and date**. A bare "checked" cell helps almost nobody in later audits.

### Positive and Negative Evidence

For report downloads:

- **Positive evidence:** legitimate owner successfully downloads the right report.
- **Negative evidence:** unauthorized user **cannot download**, and zero unauthorized content reads occur.
- **Integration evidence:** principal resolution, repository, HTTP adapter, and storage interact consistently per contract.
- **Resilience/availability evidence:** when backends fail or overload, the system never falls back to skipping permission checks and fails per policy.

Passing positive tests does not prove negative invariants. In security, **what the system must refuse** is often as critical as what it allows.

## 10. Reviewing Changes and Preventing Regressions

Threat models should not be written once at project kickoff and forgotten. Changes like these can open **new access paths** or invalidate prior assumptions:

| Change | Threat-Model Question to Revisit |
| --- | --- |
| Adding a bulk-report export endpoint | Are permissions verified for **each** exported report? |
| Adding metadata caching | Does cache separate users/tenants and invalidate properly on revocation? |
| Switching storage to presigned temporary URLs | Who receives URLs, what are time/scope bounds, and can they be reshared? |
| Adding async workers/queues | Do workers carry verified principals or authorized context properly? |
| Adding customer-support admin accounts | Are privileges bounded, access reasons required, and actions audited? |
| Changing login mechanisms | How are principals and permissions propagated across boundaries? |
| Changing ORMs, frameworks, or dependencies | Have query, tenant filtering, serialization, or default permissions shifted? |

Small UI-only tweaks may need only local review. Changes affecting authentication, authorization, or sensitive data require revisiting the broader threat model and adding tests at newly introduced boundaries.

**Re-running security tests on every refactor** protects previously tested invariants, yet cannot catch brand-new threats introduced by architectural or scope changes. Keep threat models living alongside code and releases.

## 11. Practical Workflow for Development Teams

A practical loop needs little bureaucracy, just clear sequence and outputs:

**Step 1 — Pick scope and assets.** Identify the feature, sensitive data, involved users, and confirmed security requirements. Avoid modeling "the entire company" without bounded scope.

**Step 2 — Map flows and trust boundaries.** Trace where data travels, where authn/authz happen, config sources, storage, queues, and external systems. Mark caller-controlled inputs.

**Step 3 — List threat-driven scenarios.** Use STRIDE to ask questions, then write scenarios detailing actor, entry point, control, failure condition, and impact—not just attack buzzwords.

**Step 4 — Prioritize by risk.** Weigh impact and exploitability in real context, assign owners, and choose responses: mitigate, redesign, avoid, or justify acceptance.

**Step 5 — Review design before writing tests.** Place controls at the right boundaries and verify **every path** reaching the asset. Design hard-to-misuse APIs: trusted principals, resource-scoped lookups, bounded side effects.

**Step 6 — Select verification techniques.** Use code review/SAST for data flows and risky patterns; SCA for dependencies; unit tests for logic; integration/contract tests for adapters; dynamic tests for live behavior; load/race tests when threatened.

**Step 7 — Record evidence and residual risk.** Document test conditions, outcomes, tool limits, exceptions, and risk acceptors—not just screenshots of green dashboards.

**Step 8 — Monitor post-deploy and update on change.** Watch anomalies, track dependency advisories, and refresh scenarios when new routes, permissions, or components appear.

A verification cycle pays off when the team can answer: **"Which key threats are mitigated by which controls, and what evidence proves those controls hold in the examined cases?"**

## 12. Common Misconceptions

| Misconception | Why Inaccurate | Better Approach |
| --- | --- | --- |
| "Adding login makes the API secure." | Login proves identity, not per-resource permissions | Enforce object- and action-level authorization |
| "Green SAST means zero vulnerabilities." | Tools miss business rules and have analysis limits | Pair design review with threat-scenario tests |
| "Lots of tests means high security." | Tests may omit what the system **must refuse** | Trace threats and test negative paths |
| "Unit tests with fakes prove DB permission filtering." | Fakes may pass while real queries omit filters | Multi-user/tenant database integration tests |
| "Returning 404 guarantees zero information leaks." | Differences may remain in bodies, timing, logs, or sibling endpoints | Review all relevant observable channels |
| "Checking permissions once is enough forever." | Permissions and state can change mid-flow | Define validity points and enforce at consistent boundaries |
| "No library CVEs means dependencies are safe." | Advisories may not exist yet or cover logic flaws | Manage versions, review code, and assess blast radius |
| "Threat models never need updates." | Endpoints, data flows, and actors evolve with the product | Revisit the model with every meaningful change |

## 13. Case Study Exercise

A team adds an **email report** feature:

~~~text
POST /api/reports/{reportId}/email
Body: { "recipientEmail": "..." }
~~~

The caller is logged in. The system fetches the report from object storage and emails it as an attachment to the provided address.

Assume confirmed policy: **only the report owner may request delivery**, and owners may send to any email address they enter (no address-book restriction required). The system must keep delivery requests traceable and avoid duplicate sends on retries.

**Question A.** Name at least four threats to add to the model beyond the original download API.

**Question B.** For each threat, propose one control and one matching piece of evidence. Do not merely write "add unit test."

**Question C.** Why is a passing test where an owner sends a report to their own email **insufficient** to prove the feature is secure?

### Solution Hints

**A.** Consider: user A sends B's report; recipient email modified or abused to distribute sensitive content unintendedly; queue/retry glitches causing duplicate sends; attachment contents or emails leaked into logs; excessive email counts/sizes exhausting resources; background job sending after permissions were revoked if policy requires re-checking.

**B.** Example matrix:

| Threat | Control | Evidence |
| --- | --- | --- |
| A sends B's report | Check `reportId` + `principal` before enqueueing job | Multi-user HTTP integration test; queue receives no unauthorized job |
| Duplicate sends on retry | Idempotency keys and consistent state tracking | Integration test replaying identical requests |
| Contents or tokens logged | Logging rules keeping only needed metadata | Code review + log tests with fake canary data |
| Resource exhaustion | Limits on file size, send counts, and queues | Safe bounded load test in isolation observing metrics |
| Permissions change while queued | Explicit policy on authorization validity time | Queue flow review + test revoking access before worker sends |

**C.** The happy path only shows an owner can request delivery under one condition. Teams must verify **denied paths, error paths, duplicate-send prevention, real environments, and newly introduced boundaries**. Emailing extends the trust boundary to recipients and mail providers; ensure data leaves the system only under confirmed policy.

## Key Takeaways

**Security requires coordinating threat-guided design, analysis, and testing.** Threat modeling identifies **assets, actors, boundaries, and failure scenarios**; design review checks **controls sit at the right places**; analysis flags dangerous patterns and supply-chain risks; testing verifies **allowed and denied behaviors** under meaningful conditions.

No single coverage metric, scanner report, or green test suite proves total security. The strongest evidence is a clear chain linking **threat → control → verification → residual risk**, maintained as code, architecture, and business requirements evolve.
