# Least Privilege — The Principle of Least Privilege

## 1. Why can a validly logged-in account still cause a major incident?

A support agent needs to view the status of a customer's invoice while handling a support case. For quick setup, the operations team assigns the agent the `billing-admin` role. That role also permits exporting all invoice data, issuing refunds, and granting permissions to others.

The agent can get to work immediately, yet the system has handed over far more capability than the job requires. When the account is compromised, when the agent makes a mistake, or when an automated tool misuses credentials, the consequences are no longer limited to viewing one invoice.

**Least privilege** requires that every identity holds only the permissions necessary to perform its assigned tasks. NIST's definition applies to both users and processes acting on behalf of users. Thus, this principle concerns employees, administrators, applications, CI/CD jobs, and workload identities. [NIST — Least privilege](https://csrc.nist.gov/glossary/term/least_privilege).

In the Authorization Fundamentals chapter, the lesson's central question is:

> Which operation does this identity need to perform, on which resource, under what conditions, and until when?

After this lesson, you can specify a permission concretely enough to implement, recognize excess privileges across system layers, and design permission granting, usage, and revocation tied to a business task.

## 2. Authentication verifies identity; authorization limits capability

Suppose Lan logs in with a password and MFA. The system can be more confident that the person using the session is Lan. That still does not answer whether Lan may refund invoice `INV-731`.

An access request must be examined across four components:

| Component | Question | Example in invoice system |
| --- | --- | --- |
| Subject | Who is requesting? | Lan, an active support agent |
| Action | What do they want to do? | View invoice summary information |
| Resource | Which object is targeted? | Invoice INV-731 of tenant acme |
| Context | Do current conditions fit? | Assigned to handle the support ticket, permission unexpired |

MFA addresses part of identity-spoofing risk. Authorization decides whether the operation may proceed. Least privilege guides the design of the permissions authorization checks.

For instance, a strongly authenticated session must still be denied when calling a data-export feature for another tenant. Conversely, the agent needs permission to view the exact invoice to do their job; denying every operation is not the design goal either.

Three common concepts can be distinguished further:

- **Permission** is the capability to perform an operation within a defined scope.
- **Role** is a way to package a group of permissions for management.
- **Credential or token** is a means of proving identity or carrying authorization information in a specific mechanism.

A role named `viewer` can still be overly broad if it reads all sensitive data. A short-lived token can still cause major damage if used to administer the entire system while it remains valid.

## 3. Minimal permissions must be defined across multiple dimensions

### 3.1. Right operations

Separate actions that have different consequences:

```text
invoice:read-summary
invoice:read-sensitive
invoice:export
invoice:refund
invoice:delete
invoice:grant-access
```

A task to view invoice status does not automatically need data-export or permission-granting rights. Using a generic permission like `invoice:manage` makes those distinctions hard to express and verify.

Splitting permissions must serve meaningful business boundaries. If every UI detail becomes an independent permission, the system easily creates thousands of unmanageable permissions. An appropriate starting point is the business operation and its security impact.

### 3.2. Right resource set

The `invoice:read-summary` permission could apply to:

- A specific invoice.
- Invoices belonging to an assigned customer.
- Invoices belonging to a single tenant.
- Every tenant in the system.

These four scopes carry vastly different consequences. Narrowing the action while keeping the resource system-wide can still expose broad data.

In multi-tenant applications, resolving `tenantId` must rely on verified identity and membership. A client-sent `tenantId` parameter is only input to verify, never proof of access rights.

### 3.3. Right data and operational scale

Two people allowed to view an invoice do not necessarily need the same set of fields. Support staff may need invoice ID, total amount, and status; dispute resolution staff may need additional fields per policy.

Similarly, viewing one invoice at a time to handle a support ticket differs from exporting millions of rows. For high-impact tasks, consider separate export permissions, volume limits, or corresponding approval flows.

Rate limiting helps control operation frequency. It complements authorization; an unauthorized resource access request must still be denied even if it has not hit the rate limit.

### 3.4. Right time window and environment

An engineer investigating a production bug for 45 minutes does not necessarily need permanent production log-read rights throughout their employment.

Limiting dimensions can include start time, expiration time, environment, project, and step-up authentication conditions. Numbers like 45 minutes in this lesson are illustrative assumptions; real lifetimes must fit the task and the system's revocation capabilities.

### 3.5. Right ability to grant further permissions

An identity might not directly read sensitive data yet hold permissions to:

```text
edit policy → assign role → obtain role credentials → read data
```

In that case, the identity's effective privilege exceeds the directly assigned data-reading actions. Capabilities such as editing groups, changing role bindings, creating credentials, modifying pipelines, or changing programs running under privileged accounts must all be evaluated.

This explains why assessing least privilege requires tracing paths to other privileges rather than merely counting permissions in one policy.

## 4. Mental model of effective privileges

At a given point in time and context, let:

- `N` be the set of business operations the identity truly needs to perform.
- `E` be the set of operations the system actually lets the identity perform.
- `E − N` is the excess privilege.
- `N − E` is the missing privilege needed to do the work.

Each element here should be understood as a concrete request comprising action, resource, and context, not merely a permission name string.

The design goal is aligning `E` with verified needs within the considered scope. In practice, `N` is not always fully known upfront and shifts as duties change. Therefore, this is a continuous review process.

```text
Business need
        ↓
Intended granted permissions
        ↓
Roles, groups, policies, resource policies, delegations
        ↓
Effective privileges on the live system
        ↓
Observed behavior and review findings
        ↺
```

No single union or intersection formula fits every platform. Some platforms add permissions from multiple sources; others apply explicit denies, permission boundaries, resource policies, or custom combining rules.

During implementation, read the semantics of the platform used and verify effective privileges. Set notation in this lesson helps frame questions; it does not replace a product's policy-evaluation algorithm.

An easily missed case:

```text
Direct role:                read invoices only
Group finance-legacy:       allows issuing refunds
Active delegation:          allows exporting data

Conclusion: removing refund permission from the direct role is not enough.
```

If the user remains in `finance-legacy`, the refund capability can persist. Revocation must address the exact source granting the privilege.

## 5. From business tasks to a permission matrix

Consider a multi-tenant invoicing service. Start from four tasks rather than starting from pre-existing roles:

1. Customers view their own invoices.
2. Support staff view invoice summaries tied to assigned tickets.
3. Finance staff issue refunds within limits and business conditions.
4. Aggregation jobs generate reports from a defined dataset.

An illustrative matrix:

| Identity and task | Granted action | Resource scope | Key conditions | Excluded rights |
| --- | --- | --- | --- | --- |
| Customer viewing invoices | read-summary | Invoices belonging to customer in valid tenant | Account and ownership active | Other customers' invoices, refunds, tenant-wide export |
| Support agent handling ticket | read-summary | Invoices linked to assigned ticket | Assignment and access still valid | Reading sensitive payment data, granting permissions |
| Finance agent issuing refund | refund | Invoices within assigned scope | Within refundable amount, satisfies approval flow | Changing own limits, self-approving exceptions |
| Report aggregation job | read-report-input, write-report | Job's data sources and report storage | Workload identity in right environment | Editing source invoices, IAM admin, reading unrelated secrets |

This is a design for a hypothetical scenario, not a standard role set for every enterprise.

The matrix must clarify both allow conditions and deny boundaries. “Customer support” is too vague to translate straight into policy. “Read summaries of invoices linked to currently assigned tickets within the verified tenant” translates directly into checkable conditions.

### 5.1. How do RBAC and ABAC help implement the matrix?

With RBAC, the `support-agent` role can express a support agent's baseline capabilities. With ABAC, decisions also check attributes of the identity, resource, and environment. With relationship-based control, the system can check who is assigned the ticket and which invoice the ticket links to.

Example:

```text
Allow viewing summary when:
  user is active
  AND holds support function
  AND tenant matches
  AND assigned to the ticket linked to the invoice
  AND access permission has not expired
```

Least privilege is the design objective; RBAC, ABAC, or relationships are expressive tools. You cannot conclude a system achieves least privilege merely because it uses a particular authorization model.

### 5.2. Enforcement points must sit in trustworthy locations

Hiding an Export button on the UI helps users avoid inappropriate actions, yet the API must still check permissions upon receiving requests. OWASP recommends deny by default, verifying permissions on every request, and reviewing privilege accumulation over time. Checks must cover direct object access rather than checking only access to a screen. [OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).

For example, `GET /invoices/INV-731` must check permission on `INV-731`. Having accessed `GET /invoices` does not imply permission to read every invoice by swapping IDs.

Hard-to-guess identifiers can reduce enumeration, but do not replace object-level permission checks.

## 6. Java illustration: reading the right invoice, right tenant, right validity window

The example below uses Java 17 or later, framework-independent. It illustrates an invoice-summary read flow for staff granted per-invoice access.

Assumptions of the example:

- The authentication layer constructed `Principal` from a trusted source.
- `tenantId` and the principal's grant list were verified server-side.
- The client supplies only the invoice ID to read; the client cannot construct principals or grants.
- The repository executes tenant-scoped queries and fetches only fields needed for the summary.
- Grant retrieval, refresh, and revocation mechanisms sit outside this snippet.

```java
import java.math.BigDecimal;
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;
import java.util.Optional;
import java.util.Set;

enum Action {
    READ_SUMMARY,
    EXPORT,
    REFUND
}

record Grant(
        Action action,
        String tenantId,
        String invoiceId,
        Instant expiresAt
) {
    Grant {
        Objects.requireNonNull(action);
        Objects.requireNonNull(tenantId);
        Objects.requireNonNull(invoiceId);
        Objects.requireNonNull(expiresAt);
    }
}

record Principal(
        String subjectId,
        String tenantId,
        boolean active,
        Set<Grant> grants
) {
    Principal {
        Objects.requireNonNull(subjectId);
        Objects.requireNonNull(tenantId);
        grants = Set.copyOf(grants);
    }
}

record InvoiceFacts(
        String invoiceId,
        String tenantId,
        BigDecimal total,
        String status
) {}

record InvoiceSummary(
        String invoiceId,
        BigDecimal total,
        String status
) {}

interface InvoiceRepository {
    Optional<InvoiceFacts> findSummaryFactsByTenantAndId(
            String tenantId,
            String invoiceId
    );
}

final class AccessDeniedException extends RuntimeException {
    AccessDeniedException() {
        super("Access denied");
    }
}

final class InvoiceNotFoundException extends RuntimeException {
    InvoiceNotFoundException() {
        super("Invoice not found");
    }
}

final class InvoicePolicy {
    private final Clock clock;

    InvoicePolicy(Clock clock) {
        this.clock = Objects.requireNonNull(clock);
    }

    void requireReadSummary(Principal principal, InvoiceFacts invoice) {
        if (principal == null || !principal.active()) {
            throw new AccessDeniedException();
        }

        if (!principal.tenantId().equals(invoice.tenantId())) {
            throw new AccessDeniedException();
        }

        Instant now = clock.instant();

        boolean allowed = principal.grants().stream().anyMatch(grant ->
                grant.action() == Action.READ_SUMMARY
                && grant.tenantId().equals(invoice.tenantId())
                && grant.invoiceId().equals(invoice.invoiceId())
                && now.isBefore(grant.expiresAt())
        );

        if (!allowed) {
            throw new AccessDeniedException();
        }
    }
}

final class InvoiceReadService {
    private final InvoiceRepository repository;
    private final InvoicePolicy policy;

    InvoiceReadService(
            InvoiceRepository repository,
            InvoicePolicy policy
    ) {
        this.repository = Objects.requireNonNull(repository);
        this.policy = Objects.requireNonNull(policy);
    }

    InvoiceSummary readSummary(Principal principal, String invoiceId) {
        if (principal == null || !principal.active()) {
            throw new AccessDeniedException();
        }

        InvoiceFacts invoice = repository
                .findSummaryFactsByTenantAndId(
                        principal.tenantId(),
                        Objects.requireNonNull(invoiceId)
                )
                .orElseThrow(InvoiceNotFoundException::new);

        policy.requireReadSummary(principal, invoice);

        return new InvoiceSummary(
                invoice.invoiceId(),
                invoice.total(),
                invoice.status()
        );
    }
}
```

### 6.1. Boundaries demonstrated in the code

`Action.READ_SUMMARY` does not match `EXPORT` or `REFUND`. When no matching grant exists, the read flow throws an access error. New action names added to the enum do not automatically apply to the read flow either.

Grants must match both tenant and invoice ID simultaneously. If two tenants both have an invoice numbered `INV-731`, matching ID alone is insufficient.

The expiration time is an exclusive upper bound: when `now` equals `expiresAt`, `isBefore` returns false. Time-boundary handling must be defined clearly so enforcement points do not interpret it differently.

The repository fetches data within the principal's tenant. Policy re-checks the tenant of the result and the grant. These two boundaries help catch discrepancies between data queries and authorization decisions.

The output DTO contains only invoice ID, total, and status. The repository in this design also queries only the fields serving summary reads, avoiding loading extra sensitive data and relying on serializers to strip it.

### 6.2. Scope the example does not yet implement

An in-memory grant list reflects only data at creation time. If a permission is later revoked, a refresh strategy or grant-status check is needed to meet revocation requirements.

The snippet does not implement HTTP, token verification, logging, anti-enumeration, or approval workflows. When wired to an API, the HTTP layer must map errors per the application's resource-disclosure policy. Some systems return 404 for resources the user is not allowed to know exist; policy must be consistent and avoid leaking data via error messages.

Reading data after checking is not the only concern. For write operations like refunds, if invoice state, permissions, or limits can change between check and update, design transactions, concurrency controls, and re-checks at the appropriate execution boundary.

### 6.3. Scenarios to prove during integration

| Scenario | Expected outcome |
| --- | --- |
| Active principal, right tenant, valid READ_SUMMARY grant on right invoice | Returns InvoiceSummary |
| Principal holds only REFUND grant | Denies summary read flow |
| Grant has right action but different invoiceId | Denied |
| Grant has right invoiceId but different tenant | Denied |
| Grant expired at current timestamp | Denied |
| Principal disabled | Denied |
| Invoice belongs to another tenant | Tenant-scoped query does not return that resource |
| Internal record adds sensitive fields | Summary response does not automatically expose extra fields |

This table describes the behavior the design must satisfy. A test proving only that valid users can read invoices misses most least-privilege boundaries.

## 7. Application and workload permissions must also be narrowed

An application with a sound authorization layer can still use overly powerful database credentials. If the invoicing service's DB account can read every table and alter schemas, a bug in the application can expand impact far beyond invoicing features.

Analyze each machine identity's capabilities separately:

| Identity | Illustrative need | Scope to consider | Signs of overly broad rights |
| --- | --- | --- | --- |
| Invoice-reading service | Read invoice projections | Required database/schema/views | Holds DB admin rights or reads HR data |
| Report export job | Read report sources, write output | Report data and target storage area | Can modify source invoices or change IAM policies |
| Build pipeline | Pull source code, produce artifacts | Build repositories and artifact stores | Holds production credentials in every build step |
| Deploy pipeline | Deploy approved artifacts to environment | Exact service, exact environment | Can alter all runtime identities itself |
| Migration task | Change schema per plan | Database and migration phase | Migration credentials used permanently by the app |

Not every platform expresses permissions down to application rows or objects. When a runtime credential needs broader table access than individual users, the application layer must still enforce tenant and object conditions. Views or row-level controls can be added where supported and appropriate.

Note the remaining boundary explicitly: API restrictions do not automatically protect data if the application's database credentials are leaked. Conversely, narrow DB privileges do not automatically understand business relationships such as “employee assigned to this ticket.”

### 7.1. Separate identities by task

One credential shared across API, migrations, and reporting jobs yields the combined privileges of all those tasks. Separating identities lets each component receive exact rights and distinct usage trails.

Examples:

```text
billing-api-prod      → read/write business data needed for API
billing-report-prod   → read report data, write report outputs
billing-migrate-prod  → change schema during authorized deployments
billing-api-staging   → staging resources
```

Identity names only aid recognition. Policies, trust relationships, and credential issuance actually determine whether a staging identity is blocked from production.

AWS IAM guidance recommends temporary credentials for workloads, permissions fitting needs, restricting conditions, and reviewing unused identities, privileges, and credentials. Specific mechanisms must follow AWS semantics when running on that platform. [AWS — Security best practices in IAM](https://docs.aws.amazon.com/IAM/latest/UserGuide/best-practices.html).

### 7.2. Separating identities works only when usage paths are also restricted

Suppose two roles exist:

```text
report-reader: read report data
billing-admin: administer invoices and access rights
```

If `report-reader` can freely switch to `billing-admin`, separating them on a role list creates no real boundary.

When assessing a workload, identify which credentials it can obtain, which services it can call, which configurations it can edit, and under which identities it runs programs. Control over a workload can matter as much as direct calls to data APIs.

## 8. Indirect privileges and privilege escalation paths

Consider a pipeline holding permission only to update application deployment configuration. Reading direct policies may show no `read-secret` right. Yet the hypothetical environment lets the pipeline swap the image to an arbitrary program, and that program runs under a runtime identity holding secret-read rights.

The path becomes:

```text
Compromised pipeline
       ↓
Swap workload image or command
       ↓
New program runs under runtime identity
       ↓
Uses runtime identity's credentials
       ↓
Reads resources the runtime identity may read
```

This is why permission to deploy code to production must be evaluated as a sensitive capability. Measures such as binding approved artifacts, controlling runtime identity configuration, and deployment approvals must be designed for the concrete path.

Kubernetes documentation notes that permission to create workloads in a namespace can indirectly grant access to mountable resources and API rights of the ServiceAccount the workload runs with. This depends further on cluster constraints; never treat a narrow RoleBinding as sole proof of bounded impact. [Kubernetes — RBAC Good Practices, Workload creation](https://kubernetes.io/docs/concepts/security/rbac-good-practices/#workload-creation).

Useful questions when reviewing privilege paths:

- Which groups can the identity add itself to?
- Can it create, sign, issue, or obtain another identity's credentials?
- Can it modify policies on which its own privileges depend?
- Can it modify programs running under stronger accounts?
- Can it read backups, logs, or artifacts containing data the API restricts?

A seemingly harmless log-read permission can expose tokens if the application logs tokens. Both log contents and log-reader scope must then be addressed. Least privilege and data protection must align across real access paths.

## 9. Task- and time-bounded privilege granting

### 9.1. Standing privileges create prolonged exposure windows

An administrator might need to change production configuration only a few times a month. If admin rights remain permanently active, an account or session compromised on an ordinary day can still perform privileged operations.

A temporary privilege-granting flow can be designed:

```mermaid
flowchart TD
    A["Request permission for a specific task"] --> B["Verify scope, identity, and conditions"]
    B --> C{"Eligible and approved?"}
    C -- "No" --> D["Deny and record reason"]
    C -- "Yes" --> E["Activate privilege within approved scope and window"]
    E --> F["Perform operation and log"]
    F --> G["Window expires or task ends"]
    G --> H["Revoke and verify access path closed"]
```

Common terms:

- **Just enough access**: narrowing actions and resources to the minimum required for the task.
- **Just in time access**: activating privileges only when needed for a defined duration.

The two mechanisms can combine. System-wide admin rights granted temporarily are still overly broad if the task only requires reading one log group.

### 9.2. Grant records need sufficient detail to enforce and revoke

An illustrative record:

```yaml
subject: user-lan
purpose: Investigate billing incident INC-731
action: logs:read
resource: production/billing-api/logs
validUntil: 2026-11-26T05:45:00Z
approvalReference: APR-731
owner: billing-operations
```

This is an illustrative data model, not configuration for an IAM product. Times use UTC and are hypothetical for the scenario.

Reason and approval details support decision traceability. They become real controls only when the system enforces the required conditions. A `validUntil` field with nothing enforcing it will not make permissions expire on their own.

### 9.3. Permission expiration and token expiration are related concerns

Suppose log-read permission is revoked at 12:00. A previously issued access token may still be accepted by the service until 12:20 if the service checks only token signature and expiration.

Therefore, distinguish:

1. The authoritative source recorded the revocation.
2. What existing sessions or tokens still carry.
3. Whether enforcement points re-check the live source or rely on caches.
4. When all relevant access paths actually reject the request.

Strategies can combine short-lived tokens, online status checks, session invalidation, permission versioning, or platform-appropriate revocation mechanisms. Each mechanism carries distinct trade-offs and operational costs.

Permission caches need update rules. If a cache retains a stale allow decision, changing policy at the source may not take effect immediately. For operations requiring strict revocation, define maximum acceptable latency and design matching checks.

### 9.4. OAuth scopes help bound access but must align with business resources

RFC 6749 defines scopes as strings defined by the authorization server; the server decides the actual granted range. Thus, a string like `invoices.read` has concrete meaning only under the contract of the token-issuing and token-consuming systems. [RFC 6749 — Section 3.3, Access Token Scope](https://www.rfc-editor.org/rfc/rfc6749.html#section-3.3).

In this lesson's example, the API must still check which tenant the invoice belongs to and whether the caller holds permission on that invoice. Holding an invoice-read scope does not automatically grant access to read every invoice across every tenant.

Token checks such as issuer, integrity, expiration, and proper audience must follow the chosen token mechanism. A technically valid token still must go through business authorization decisions.

## 10. Revoking privileges across the identity lifecycle

Permissions commonly accumulate as users switch groups, join temporary projects, or receive incident-handling access. This accumulation is commonly called **privilege creep**.

Consider an employee's journey:

```text
Joins company
  → granted permissions for initial role
Joins temporary project
  → receives extra project permissions
Transfers departments
  → receives permissions for new role
Project ends
  → must remove temporary and obsolete permissions
Leaves company
  → disable identity, sessions, credentials, and related delegations
```

If new rights are granted without reviewing old ones, actual effective rights drift ever further from job requirements.

A lifecycle process must address at least:

| Event | What to determine |
| --- | --- |
| Onboarding | Which permissions belong to approved duties, who is the owner |
| Role change | Which old-role rights must be removed, which still have valid grounds |
| Project end | Which temporary groups, grants, or delegations must close |
| Account lock | Where old sessions, tokens, keys, or caches are still accepted |
| Workload retired | Which roles, service accounts, trust policies, and secrets remain |
| Service owner change | Who is responsible for reviewing and approving future privileges |

Permissions absent from recent logs are a signal to investigate, not sufficient to delete immediately. A quarterly reconciliation job or disaster-recovery procedure may run rarely yet remain essential.

Conversely, past usage of a permission does not prove it is still needed today. Usage data must be reconciled against current duties and accountable owners.

## 11. Emergency privileges and authorization system outages

### 11.1. Emergency access must be designed in advance

During outages of normal systems, operations teams may need an emergency access path, often called break-glass. Design must specify who may use it, how credentials are protected, privilege scope, logging, and post-incident review procedures.

An illustrative flow:

```text
Confirm incident and accountable responder
  → activate emergency privilege via prepared mechanism
  → execute necessary operations
  → end session, revoke or rotate related credentials
  → review operations and root cause requiring emergency path
```

Usability of the emergency path should be tested periodically within an appropriate scope. If it fails when needed, operations teams tend to retain standing administrative rights to ensure they can handle incidents.

### 11.2. Policy system errors should not default to allow

A sensitive operation must not be permitted merely because the permission-checking service timed out. Distinguish a policy deny from an inability to evaluate policy, then handle per feature design.

For example, a refund feature might halt and return a temporary error when permissions cannot be verified. Another service might use signed policies and still-valid caches within an approved window. The latter must be explicitly designed, including cache conditions, lifetimes, and consequences if permissions were revoked.

Availability is a requirement to balance via architecture and operations. Defaulting to open access when control components fail alters the security boundary at the very moment the system is hardest to observe.

## 12. Logging and metrics to verify permissions behave as designed

An access decision can record essential details for investigation:

```json
{
  "event": "authorization_decision",
  "subject": "user-lan",
  "action": "invoice:read-summary",
  "resource": "invoice/INV-731",
  "tenant": "acme",
  "decision": "DENY",
  "reason": "GRANT_EXPIRED",
  "policyVersion": "billing-policy-v7",
  "requestId": "req-731"
}
```

This is an illustrative log example. Subject, resource, and tenant fields may contain sensitive information about user activity; restrict log readers and apply appropriate retention policies. Never log access tokens, passwords, or secrets.

Useful signal groups include:

- Count of standing privileges versus time-bounded privileges.
- Expired grants with still-accepted access paths.
- Time from revocation request until enforcement points actually deny.
- Identities or roles lacking an accountable owner.
- Denials affecting legitimate business tasks.
- Grant paths leading to stronger roles than expected.

No fixed threshold of role count or deny rate proves a system achieves least privilege. Few roles might mean a clean design or overly bundled rights. Rising denials could stem from scanning, buggy policies, or shifting business needs.

Metrics must be interpreted alongside context and concrete evidence.

## 13. Applying to systems with already broad permissions

For live systems, narrowing permissions should produce verifiable changes:

1. **Pick one concrete flow.** For example, support agents reading invoice summaries, rather than rewriting all of IAM at once.
2. **Confirm the task.** Clarify who needs it, which resources are accessed, and which actions have distinct consequences.
3. **Map existing rights.** Inspect direct roles, groups, resource permissions, delegations, and transitions to other identities.
4. **Design target permissions.** Define actions, resources, conditions, lifetimes, and accountable owners.
5. **Prove the boundaries.** Cover valid tasks, cross-tenant attempts, out-of-scope objects, expired grants, and alternative API paths.
6. **Deploy with observability.** Watch denials, disrupted workflows, and actual revocation behavior.
7. **Remove old grant sources.** Verify users no longer inherit broad rights from another group or credential.
8. **Maintain reviews.** Tie checks to role changes, projects, application features, and workload identities.

If the system supports evaluating new policies in observe-only mode, use the results to catch discrepancies before enforcement. That mode yields predictive evidence only; broad rights remain active until the new policy is enforced and old grant paths are closed.

Rollback plans must match incident scope. If a new policy misses a required action, identify and add that action through change control rather than creating a system-wide admin exception and leaving it around long-term.

## 14. Applied scenario: narrowing permissions for the support team

### 14.1. Initial state

A company provides a multi-tenant invoicing service. Every support agent belongs to the `billing-admin` group. This group permits:

```text
Read all invoices
Read sensitive payment data
Issue refunds
Export all data
Assign roles to others
```

The support team's daily duty is solely confirming invoice ID, status, and total amount while handling tickets.

### 14.2. Task-aligned permission design

Proposed design for this scenario:

- A support functional role permits participating in the summary-read flow.
- Assigned-ticket relationships identify the set of invoices an agent may request access to.
- Access grants are scoped by tenant and invoice; they end upon expiration or unassignment per system mechanics.
- The API returns a summary DTO, omitting sensitive payment details.
- Refunds and exports go through separate actions, granted objects, and workflows.
- Role-assignment permissions belong to identity administration flows with distinct accountable subjects.

Grant-management mechanisms must specify how fast assignment changes reach sessions, tokens, and caches. If terminating access immediately upon ticket unassignment is required, waiting for grant expiration alone will fall short of that requirement.

### 14.3. Evidence required before concluding permissions are narrowed

Support agents must still be able to read summaries of invoices they are handling. The same account must be blocked when changing the ID to an unrelated invoice, changing tenant, calling the export API, or calling permission-management functions.

Simultaneously, verify `billing-admin` was removed from all related grant sources. If the new role works properly while the old group remains attached, effective privileges have not been reduced.

After testing revocation of an assignment, observe fresh requests at the enforcement point. A “revoked” record in an admin UI proves only a change at the source, not that APIs have stopped accepting old rights.

This design bounds blast radius if a support account is compromised. It still must pair with login protection, monitoring, credential protection, and incident response.

## 15. Misconceptions that easily lead to overly broad privileges

| Misconception | What to check |
| --- | --- |
| MFA is enabled so granting admin is fine for convenience | MFA does not restrict post-login operation scope |
| Named viewer so it must be safe | Viewers might read all sensitive data or all tenants |
| Read-only rights carry minor impact | Reading and exporting data can still cause severe loss |
| Invoice-read scope permits reading every invoice | API must still verify tenant, object, and business conditions |
| Short-lived tokens equal small privileges | Lifetime and operation scope are two dimensions to bound |
| Removing one permission finishes revocation | Rights may come from other groups, policies, or delegations |
| Internal service accounts need no review | Workloads also have credentials, owners, and compromise risk |
| Any permission unused for 30 days can be deleted | Check business cycles and rarely run recovery tasks |
| Can always allow when policy service errors | Error handling must preserve designed boundaries |
| One audit means we are done | Needs, staff, apps, and grant paths all evolve |

## 16. Key takeaways

Least privilege ties permissions to specific tasks while evaluating action, resource, data, conditions, time, and onward-granting capabilities together. Login strength and role names are insufficient to infer permission scope.

When looking at an access request, be able to state caller, operation, resource, and allow rationale. When looking at an identity, identify every grant source and any paths to stronger identities. When looking at a revocation, verify enforcement points have stopped accepting old rights.

A good design must both enable completing verified tasks and establish clear deny boundaries. Those boundaries must be enforced inside the application, match workload privileges, and be maintained across the identity lifecycle.

## References

- [NIST CSRC — Least privilege](https://csrc.nist.gov/glossary/term/least_privilege): foundational definition of privileges necessary for tasks.
- [OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): guidance on designing and enforcing access control in applications.
- [AWS IAM — Security best practices](https://docs.aws.amazon.com/IAM/latest/UserGuide/best-practices.html): guidance on identities, credentials, and permission management on AWS.
- [Kubernetes — RBAC Good Practices](https://kubernetes.io/docs/concepts/security/rbac-good-practices/): risks to consider when granting cluster permissions, including indirect rights via workloads.
- [RFC 6749 — Access Token Scope](https://www.rfc-editor.org/rfc/rfc6749.html#section-3.3): definition of scope in OAuth 2.0.
