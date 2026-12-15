# Policy Enforcement Point

## 1. The PEP Is Where Permission Decisions Become Real Behavior

A Policy Enforcement Point (PEP) is the component that controls the resource access path and enforces authorization decisions. When a user requests to view an invoice, the PEP must hold the request, obtain the appropriate decision, and let data pass only if granting conditions are met. NIST describes the PEP in the context of ABAC as where decisions made by a policy decision point are enforced. See [NIST's definition of PEP](https://csrc.nist.gov/glossary/term/policy_enforcement_point).

A check returning "permitted" is insufficient to protect a resource. If the application still reads and returns data when denied, accesses the wrong resource, or has an alternate path bypassing checks, the system still has an authorization vulnerability. The value of the PEP lies in binding decisions to the exact action executed.

In the IAM fundamentals module, the PEP connects verified identity to concrete access permissions. Login sessions, MFA, roles, organizational attributes, and account status are input facts; the PEP uses the authorization decision to govern an operation like reading a profile, editing permissions, or exporting reports.

After this lesson, learners should be able to:

- Locate the PEP along a request's path.
- Distinguish PEP responsibilities from PDP and attribute sources.
- Choose enforcement placement suited to resource granularity.
- Handle deny decisions, evaluation errors, and decision-attached obligations.
- Identify PEP-bypass paths, expired decisions, and permission changes between check and use.

## 2. Relationships Among PEP, PDP, PIP, and PAP

ABAC evaluates permissions based on attributes of the subject, resource, action, and environmental conditions. This is the foundational description in [NIST SP 800-162](https://csrc.nist.gov/pubs/sp/800/162/upd2/final). For a specific application, responsibilities can be divided as follows:

| Component | Primary question or task | Example in invoicing service |
|---|---|---|
| PEP — Policy Enforcement Point | Should the operation actually proceed? | Block returning the invoice until read permission exists |
| PDP — Policy Decision Point | Given this context, what does the policy decide? | Evaluate whether employee shares tenant and department with invoice |
| PIP — Policy Information Point | Where do attributes needed for evaluation come from? | Employee status source, invoice metadata, session assurance |
| PAP — Policy Administration Point | Who manages and publishes policies? | Workflow to approve, test, and deploy policy bundles |

The table above is a role breakdown for designing this lesson's example. Four roles do not have to be four separate processes or products. A library in the same JVM can house the policy evaluator and be called by the PEP layer. A remote service can also serve a PDP to multiple applications.

Separating roles helps pinpoint failures:

- Policy is right, yet the API fails to block denied requests: inspect enforcement.
- API blocks per outcomes, yet employees from wrong departments get allowed: inspect policies and evaluation facts.
- Results fluctuate unexpectedly because tenant comes from the request body: inspect sources and context assembly.
- New policies do not appear across services: inspect release and version-sync workflows.

The PEP should not duplicate all PDP business logic into a second set of if/else branches. Still, the PEP must understand the decision contract, supported obligations, and how to deny when contracts are unmet.

## 3. End-to-End Example: Viewing Invoices in a Multi-Tenant System

Suppose an application manages invoices for multiple enterprises. Each invoice has attributes:

~~~text
id               = inv-2048
tenantId         = tenant-a
department       = finance
classification   = confidential
securityVersion  = 17
~~~

User Lan has an authenticated identity:

~~~text
subjectId        = user-lan
tenantId         = tenant-a
department       = finance
accountStatus    = active
attributeVersion = 42
sessionAssurance = mfa
~~~

Illustrative rule for action invoice:read:

~~~text
Permit when:
  account is active
  AND subject's tenant equals invoice's tenant
  AND subject's department equals invoice's department
  AND session meets assurance level required for document classification.

If allowed to read yet lacking permission to view tax ID:
  attach obligation MASK_TAX_ID.
~~~

This is an application's illustrative policy, not a mandatory standard policy. Another organization might use project relationships, contract scopes, or time-limited delegations.

The PEP in the example must do more than verify Lan is logged in:

1. Identify Lan from a trustworthy authentication context.
2. Fetch current attributes and metadata for the exact invoice.
3. Request evaluation for the exact invoice:read action.
4. Block all outcomes not qualifying for permission.
5. If an obligation to mask tax ID exists, transform data before outputting externally.
6. Ensure returned data still corresponds to the checked resource and security version.

If the user changes the URL from inv-2048 to inv-9000, the PEP must construct a new request for inv-9000. Permission to view one invoice does not translate into permission to view every invoice on the same endpoint.

## 4. Request Flow Through the PEP

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as Authentication layer
    participant E as PEP at service
    participant I as Attribute sources
    participant D as PDP
    participant R as Resource store

    C->>A: Request to read invoice
    A->>E: Verified identity and invoiceId
    E->>I: Fetch required attributes and metadata
    I-->>E: Trusted context and versions
    E->>D: Subject, resource, action, environment
    D-->>E: Decision and obligations
    alt Valid Permit and obligations can be fulfilled
        E->>R: Read exact resource, bound to version
        R-->>E: Data
        E->>E: Mask fields and check before output
        E-->>C: Results permitted for disclosure
    else Deny, error, or obligations unfulfillable
        E-->>C: Do not provide data
    end
~~~

Attribute sources in the diagram represent a logical role. The application may fetch resource metadata before querying the PDP, or the PDP may call its own attribute sources. Define clearly who owns freshness, trustworthiness, and handling missing facts.

Reading metadata to make permission decisions differs from disclosing all data to clients. A service may need a record's tenant and classification before authorizing. Fetch only necessary metadata, keep it inside the trust boundary, and apply handling that avoids leaking resource existence unexpectedly.

For data-mutating operations, ordering must ensure writes do not occur before authorization. Writing first, checking afterward, and trying to roll back is not equivalent to pre-operation access control: notifications, events, payments, or external side effects may already have happened.

## 5. Where Should the PEP Sit?

Suitable placement depends on which facts that point can see and which resources it truly controls.

| Placement | Can control well | Limits to recognize |
|---|---|---|
| Frontend | UI state and feature visibility | Client can be modified or bypassed |
| API gateway | API routes, methods, ingress identity, coarse access limits | May not know owner or current state of individual records |
| Backend filter or middleware | Requests passing the same processing pipeline | Internal calls or background jobs might skip middleware |
| Business service layer | Business actions and specific resource metadata | Must ensure callers cannot access data store directly |
| Database or object store | Data rows, objects, or storage-level operations | Must configure appropriate identities, connection permissions, and privileges |

Hiding a "View invoice" button provides a consistent UX yet creates zero server-side barrier. The backend must still verify requests sent directly.

A gateway can require a valid token before letting traffic enter InvoiceService. The service proceeds to check permission to read the exact invoice. Two checks have different scopes: crossing the service door versus accessing a business object.

Also inspect the path to data after the first check. If an API returns a permanent public file download URL, API-level controls no longer govern subsequent downloads. For time-limited signed URLs, define exact resource, method, lifetime, and revocation capability; possessing that URL can become access capability during its validity window.

When using multiple PEPs, document clearly which layer owns which checks. In this illustrative design, every mandatory layer along the access path must permit; one layer permitting must not override another layer's denial.

## 6. Building Trusted Context Before Asking Permissions

A PDP cannot turn fake attributes into truth. If the PEP sends a client-declared tenantId as if it were verified, even a properly written tenant-comparison policy can yield wrong results.

| Fact | Appropriate source in example | Do not use directly as permission proof |
|---|---|---|
| subjectId | Principal produced by authentication layer | subjectId in request JSON |
| Account status | Identity service or synced replica | Client-sent active flag |
| Permitted active tenant | Verified identity and membership | X-Tenant-Id header alone |
| Invoice tenant and owner | Backend-controlled metadata | Resource attributes in request body |
| Session assurance | Verified authentication outcome | X-MFA: true header |
| Source IP, device posture | Established trusted proxy chain and management sources | Arbitrary header from the Internet |

Clients can still select which tenant they want to work in, yet the PEP must verify that selection sits inside granted memberships. Selected value and permission proof are two distinct facts.

Signature-verified JWTs also do not solve every freshness issue. Claims inside a token may reflect issuance time, while an account has since been locked or membership revoked. Applications need policies on token age, supplementary status data, and acceptable sync-lag bounds.

An attribute contract should specify:

- Name and data type, e.g., tenantId as a normalized string, not an arbitrary list.
- Issuing source and verification point.
- Retrieval time, version, or usage expiration.
- Behavior when missing, wrong type, or conflicting multi-values exist.
- Which data goes to the PDP versus stays inside the service.

Never turn "missing department attribute" into "all departments," or turn a membership lookup failure into a default tenant. When a policy needs an attribute the system lacks, that must be an explicitly handled state.

## 7. Contract Between PEP and PDP

A boolean call like isAllowed(user, resource) often cannot express enough when systems have multiple tenants, actions, and data-handling obligations.

Here is an illustrative JSON request defined by the application; it is not an XACML standard request:

~~~json
{
  "requestId": "authz-8f42",
  "subject": {
    "id": "user-lan",
    "tenantId": "tenant-a",
    "attributeVersion": 42,
    "sessionAssurance": "mfa"
  },
  "resource": {
    "type": "invoice",
    "id": "inv-2048",
    "tenantId": "tenant-a",
    "securityVersion": 17
  },
  "action": "invoice:read",
  "environment": {
    "purpose": "interactive-view",
    "deviceAssessmentVersion": 9
  }
}
~~~

Illustrative response:

~~~json
{
  "requestId": "authz-8f42",
  "decision": "Permit",
  "policyVersion": "invoice-policy-r7",
  "contextFingerprint": "fingerprint-of-canonical-authorization-input",
  "validUntil": "2026-11-26T04:00:30Z",
  "obligations": [
    {
      "id": "MASK_TAX_ID",
      "parameters": {}
    }
  ]
}
~~~

Fields requestId, contextFingerprint, and validUntil are design choices of the example. Never assume every PDP returns these fields or enforces the same expiration format.

The PEP must verify the response belongs to the exact request, right contract version, and a trusted PDP. Fingerprints help only when both sides agree on input canonicalization and include all permission-affecting facts. A hash does not authenticate the sender or replace protected transport channels.

Do not reuse a Permit when action changes from invoice:read to invoice:export, when resourceId changes, or when authorization context shifts. Carrying a single requestId is insufficient if used only for logging without real correlation checks.

If the PDP sits out-of-process, the PEP adapter must also validate data types, response size bounds, obligation counts, and enum values. HTTP 200 only means the transport call succeeded; it does not mean the user received permission.

## 8. Turning Evaluation Results into Behavior

XACML 3.0 has four decision outcomes: Permit, Deny, NotApplicable, and Indeterminate. The standard also distinguishes PEP handling biases; a deny-biased PEP grants access only when Permit exists and attached obligations can be fulfilled. Advice is supplementary info that may be ignored. See [OASIS XACML 3.0, Sections 7.2 and 5.48](https://docs.oasis-open.org/xacml/3.0/xacml-3.0-core-spec-os-en.html).

In this lesson's invoicing service, we choose a default-deny enforcement contract:

| Outcome or scenario | PEP behavior in example |
|---|---|
| Permit, unexpired, right context binding, obligations satisfied | Proceed with specified operation |
| Deny | Block operation |
| NotApplicable | Block because no grant basis exists for this request |
| Indeterminate | Block; record evaluation error for investigation |
| Timeout, connection error, malformed response | Block; classify dependency failure |
| Permit yet mandatory obligation unsupported | Block |
| Permit yet wrong request or expired | Block |

This table is a convention of the illustrative application, not a claim that every PEP or standard shares identical error strategies.

Do not lump everything into "user lacks permission" in operational telemetry. Policy Deny and PDP errors may both withhold data, yet remediation differs. The API might map lacking permission to 403 and dependency failures to 503, per API contracts and non-disclosure requirements. When unauthenticated, the application handles it at the authentication layer per its own contract.

Client-side, do not return overly detailed internal policy info. Operations-side, keep reason codes sufficient to separate wrong permissions, missing attributes, and system failures.

## 9. Enforcing Obligations Is Part of Granted Permission

In the invoice example, Permit with MASK_TAX_ID means the application may disclose the masked version of the invoice. If the PEP returns raw data intact, actual behavior no longer matches the evaluated permission.

Enforcement work in the application can be split into phases:

| Phase | Example | Condition to guarantee |
|---|---|---|
| Before operation | Verify MFA evidence is sufficiently fresh | Do not execute if requirements are unmet |
| During retrieval or transform | Limit data rows, mask fields, add watermarks | Do not let raw data escape via side branches |
| Upon completion | Record execution outcome, emit audit events | Have durability and post-action failure contracts |

This breakdown is an implementation model of the lesson, not mandatory XACML obligation category names.

If policy requires stronger authentication, the PEP can return a signal to trigger a step-up flow. The original request remains held or denied. Once new authentication evidence arrives, the system must re-evaluate with the new context; do not switch to Permit just because the client claims MFA finished.

If an obligation mandates writing durable evidence before exporting data, placing an event only in memory before returning results fails that contract. Choose a durable audit store, an approved durable queue, or a suitable transactional design. Conversely, ordinary debug logs for general observability do not automatically have to block every request.

Supported obligations should be versioned and have parameters validated. Recognizing MASK_TAX_ID while ignoring a new required parameter can distort meaning. Unrecognized obligations must never be downgraded to advice to keep granting permission.

## 10. Java Example: PEP at the Invoice Read Boundary

The snippet below illustrates control placement in the service layer. This is condensed code to explain design; repository, audit, and PDP adapter types are application contracts described below, not a standalone runnable app.

~~~java
public final class InvoiceReadBoundary {

    private final InvoiceRepository invoices;
    private final PolicyClient policies;
    private final RequiredAudit audit;
    private final java.time.Clock clock;

    public InvoiceReadBoundary(
            InvoiceRepository invoices,
            PolicyClient policies,
            RequiredAudit audit,
            java.time.Clock clock) {
        this.invoices = invoices;
        this.policies = policies;
        this.audit = audit;
        this.clock = clock;
    }

    public InvoiceView read(
            VerifiedSubject subject,
            String invoiceId,
            TrustedEnvironment environment) {

        // Internal metadata only, no data returned to client yet.
        InvoiceFacts facts =
                invoices.loadFacts(subject.tenantId(), invoiceId);

        AuthorizationInput input = new AuthorizationInput(
                subject,
                facts,
                "invoice:read",
                environment
        );

        final PolicyDecision decision;
        try {
            // Adapter validates structure, source, and response correlation.
            decision = policies.evaluate(input);
        } catch (PolicyServiceUnavailable ex) {
            throw new AuthorizationUnavailable(
                    "Cannot evaluate invoice access", ex);
        }

        if (decision.effect() != Effect.PERMIT) {
            throw new AccessRejected("Invoice access not granted");
        }

        // equals means full comparison of the example's immutable snapshot.
        if (!input.equals(decision.boundInput())) {
            throw new AuthorizationUnavailable(
                    "Decision does not match authorization input");
        }

        if (!clock.instant().isBefore(decision.validUntil())) {
            throw new AuthorizationUnavailable("Decision expired");
        }

        java.util.Set<String> supported =
                java.util.Set.of("MASK_TAX_ID");

        for (String obligation : decision.obligations()) {
            if (!supported.contains(obligation)) {
                throw new AuthorizationUnavailable(
                        "Unsupported mandatory obligation");
            }
        }

        // Must ensure payload and metadata share the same securityVersion.
        // When unmet, repository signals conflict without returning payload.
        InvoicePayload payload = invoices.loadAtSecurityVersion(
                facts.tenantId(),
                facts.invoiceId(),
                facts.securityVersion()
        );

        InvoiceView view = InvoiceView.from(payload);

        for (String obligation : decision.obligations()) {
            if ("MASK_TAX_ID".equals(obligation)) {
                view = view.withMaskedTaxId();
            }
        }

        // Reading and transforming can take time: re-check before output.
        if (!clock.instant().isBefore(decision.validUntil())) {
            throw new AuthorizationUnavailable("Decision expired");
        }

        // Illustrative app mandates durable recording before disclosure.
        audit.recordDisclosureReady(
                input,
                decision.policyVersion()
        );

        // Auditing can also introduce latency.
        if (!clock.instant().isBefore(decision.validUntil())) {
            throw new AuthorizationUnavailable("Decision expired");
        }

        return view;
    }
}
~~~

Contracts to understand so the code is not misread:

- VerifiedSubject is constructed by authentication and trusted context-assembly layers. Naming the type VerifiedSubject does not verify data by itself; constructors and creation paths must be controlled.
- InvoiceFacts contains invoiceId, tenantId, security attributes, and securityVersion. It does not hold the full disclosable payload.
- AuthorizationInput and its inner components are immutable value-comparable snapshots. Every attribute truly used by policies must appear in the snapshot or be bound via data source versions.
- PolicyDecision contains effect, boundInput, policyVersion, validUntil, and obligation list. Adapters reject responses missing fields, wrongly typed, or uncorrelated with the request. boundInput illustrates binding, not a mandatory wire format.
- In the condensed example, MASK_TAX_ID takes no parameters. If a product adds parameters, adapters and PEPs must validate their schemas and meanings.
- InvoiceView is an output object separate from internal entities. withMaskedTaxId produces masked output; do not let serializers still expose another raw field.
- RequiredAudit durably records a "disclosure-ready" event without claiming the client actually received data. If recording fails, the method does not return the view.
- Exceptions must terminate execution paths. No upper layer may catch AccessRejected and call the repository directly to "retry."

The code uses a dedicated mandatory audit policy for the illustrative flow. That does not mean every system log entry must be written synchronously.

loadAtSecurityVersion is a consistency requirement, not just a method name. Implementations may read records with version conditions or use transactions with appropriate mechanisms. If metadata read at version 17 while payload already carries version 18's security classification, the repository must signal conflict for re-evaluation.

This example illustrates a finite-output read operation and does not fully address immediate revocation requirements or protecting long-lived streams. The final check in the service is only the handoff point to the HTTP layer; if security requirements extend to writing response chunks, the PEP must coordinate with the response-writing layer.

## 11. The Gap Between Permission Check and Resource Use

Time of check to time of use (TOCTOU) occurs when facts forming the permission basis change before the action runs.

Example:

~~~text
T0: Invoice in finance department, securityVersion = 17.
T1: PDP grants Permit to Lan based on version 17.
T2: Invoice moves to restricted group, securityVersion = 18.
T3: Backend reads new version and returns it to Lan based on old Permit.
~~~

The PEP asked for permission, yet actual behavior no longer corresponds to evaluated facts.

For write operations, one design binds operations to the checked version:

~~~sql
UPDATE invoice
SET status = :new_status,
    security_version = security_version + 1
WHERE id = :invoice_id
  AND tenant_id = :tenant_id
  AND security_version = :authorized_security_version;
~~~

The SQL illustrates optimistic locking; it does not evaluate full ABAC policies. If affected rows equal 0, do not treat the update as successful. The application must determine whether the resource is absent, changed version, or left scope; it can re-read and re-evaluate within designed retry bounds.

securityVersion is useful only when every permission-related change increments it. Changing owner or classification while keeping version unchanged prevents the comparison from detecting needed changes.

Besides resource attributes, the subject's account and membership can also change. If subject.attributeVersion is read only at the start, it does not prove membership still holds at commit time. Required strictness depends on requirements:

- Tolerating a bounded change window: explicitly define attribute freshness and decision expiration.
- Requiring permission updates to take effect before critical writes: re-check versions or use tighter coordination near execution time.
- Depending on multiple out-of-transaction sources: design appropriate consistency protocols; never claim one database transaction covers all sources.

For streams or long interactive sessions, permission granted at connection start does not grant endless data transmission. Re-evaluation may be needed on timers, permission-change events, or per data unit; also determine how much data might be sent before revocation arrives.

## 12. Covering Every Access Path: Complete Mediation Principle

A solid PEP can still be defeated if another path reaches the same resource.

In the InvoiceService example, inventory the access paths:

~~~text
Web UI -> REST API -> invoice read boundary
Mobile -> REST API -> invoice read boundary
GraphQL resolver -> invoice read boundary
Scheduled export -> export authorization boundary
Queue consumer -> command authorization boundary
Admin endpoint -> privileged authorization boundary
Direct database connection -> database permissions and controls
~~~

This list is an access-path inventory, not a demand that every place call the exact same function. Each action may need its own policy. What must be ensured is that every path has appropriate controls before resources are read, modified, or exported.

Common mistakes:

- REST controller has a PEP while a GraphQL resolver calls the repository directly.
- Report-export job uses a service account's privileges while ignoring the requester's data scope.
- Admin API assumes anyone reaching the internal network holds administrative permissions.
- Message consumer treats subjectId and tenantId inside messages as delegation proof without verifying source.
- New API copies old logic yet forgets authorization middleware.
- Application database account holds overly broad storage privileges, letting developers accidentally bypass service boundaries.

In Java architectures, repository access can be constrained via package structure, internal APIs, and component visibility. These mechanisms reduce bypasses, yet actual runtime execution paths still require inspection.

Evaluate PEPs by where resources are controlled, not merely by counts of security annotations. An annotation can have zero effect on call paths bypassing its interceptor.

## 13. Workload Identity, Delegation, and Confused Deputy Risks

A backend request often involves at least two identities:

- Workload identity of the calling service.
- Identity of the user or requester on whose behalf the workload acts.

For example, ReportService may call InvoiceService using its workload credential. That only proves ReportService is a recognized caller. If ReportService is generating a report for Lan, InvoiceService still needs to know data scope and appropriate delegation for that job.

Using all of ReportService's privileges to return arbitrary data to Lan turns the service into a confused deputy executing over-privileged actions at the user's request.

Authorization context for this scenario may include:

~~~text
actorWorkload       = report-service
effectiveSubject    = user-lan
delegatedAction     = invoice:export
delegatedTenant     = tenant-a
delegationExpiresAt = expiration of delegated authority
jobId               = export-job-519
~~~

This is an illustrative contract. Values must be passed via authenticated and verified mechanisms, not an "on-behalf-of" header any client can set.

The PEP must verify the workload is permitted to use that delegation mechanism, the user is allowed the action, scope matches the tenant, and delegation remains valid. Historical permission to create a job does not substitute for permission to download results later.

For background jobs acting on no user's behalf, effectiveSubject can be the workload identity with separately granted permissions. Define this explicitly to avoid inventing fake users or silently elevating all background tasks to admin privileges.

## 14. Decision Caching and Handling PDP Unavailability

Caching lowers latency, yet a cached Permit remains valid only within the context and time in which it was evaluated.

A cache key holding only subjectId is insufficient. Lan may read inv-2048 yet not export inv-9000. An illustrative cache key must reflect at least relevant facts:

~~~text
subjectId
subjectAttributeVersion
tenantId
resourceType + resourceId + resourceSecurityVersion
action
relevantEnvironmentFingerprint
policyVersion
~~~

If policies also use attributes absent from keys or versioned data, caches risk returning stale or wrong decisions. Disable caching for sensitive operation groups or whenever full dependencies are unknown.

Cache expiration must also account for limits of attribute sources, decisions, and authentication sessions. If a policy allows access only until shift end, a fixed TTL extending past that time is wrong even with zero revocation events.

Stale Deny caches can block newly authorized users. Stale Permit caches can prolong access after revocation. Therefore, choosing TTL is a decision about freshness and business impact, not merely performance tuning.

When the PDP fails, the illustrative application does not open permissions by default. To improve availability while preserving authorization basis, designs can use:

- Local evaluators running verified policies and data within freshness bounds.
- Valid cached decisions bound to exact context and permitted by contract.
- Timeouts, circuit breakers, and bounded queues protecting system resources.

Never treat reusing an expired Permit as valid caching. An open circuit breaker also does not mean substituting Permit as the result.

If the organization has an emergency access procedure, that must be a separate permission flow with an accountable owner, scope, expiration, and auditing. Do not hide it inside a PDP network-error catch block.

## 15. Lists, Bulk APIs, and Data Exports

Permission to reach a list endpoint does not automatically grant permission to view every item the endpoint queries.

For GET /invoices, clarify what the policy grants:

- Permission to invoke search functionality.
- Scope of visible invoices.
- Which fields may be disclosed.
- Permission to view total result counts or aggregates.

One design translates permission scope into server-controlled query predicates. Another evaluates resources in batches. Either way, preserve policy semantics and map each result back to the exact resource.

For example, filtering data after pagination can produce short pages and totals containing counts from other tenants. Counting before filtering can also leak data existence. Design permissions for results, pagination metadata, and aggregated metrics.

For bulk APIs, a decision for inv-2048 must not apply to the whole invoiceIds array. Contracts must specify partial versus all-or-nothing batch handling, result ordering, and behavior when one record changes version.

For background exports, examine at least three milestones:

1. User requests job creation.
2. Job reads and builds dataset.
3. User downloads generated results.

Permission at milestone 1 does not automatically cover milestones 2 and 3. Use scoped job delegation, re-check permissions at execution time, and protect the output file itself. Define behavior if the user's permission is revoked while the job sits queued.

## 16. Observing Behavior Without Leaking Sensitive Data

The PEP is a natural place to record enforcement behavior because it knows which decision was used and which operation actually proceeded.

An illustrative audit event:

~~~json
{
  "event": "authorization_enforced",
  "requestId": "authz-8f42",
  "subjectId": "user-lan",
  "actorWorkload": "invoice-api",
  "resourceType": "invoice",
  "resourceId": "inv-2048",
  "action": "invoice:read",
  "effect": "Permit",
  "enforcementResult": "disclosure_ready",
  "policyVersion": "invoice-policy-r7",
  "resourceSecurityVersion": 17,
  "obligationIds": ["MASK_TAX_ID"]
}
~~~

Do not log access tokens, session cookies, or full invoice payloads just to explain an authorization grant. Audit logs themselves can contain identities and resource relationships, so restrict readers and retention periods.

Separate these operational states:

| State | Meaning |
|---|---|
| Policy evaluated Permit | PDP saw context satisfying policy |
| PEP blocked due to unsupported obligation | No safe permission to execute per contract |
| Operation started | Execution path opened |
| Transaction committed | Data mutation succeeded within transaction scope |
| Response written | Transport layer emitted data as far as observable |

Do not log "user downloaded successfully" solely because the PDP returned Permit. A network error might occur after PEP authorization; conversely, part of a stream might be sent before connection failure.

Useful metrics include authorization evaluation latency, attribute-source error rate, PDP error rate, obligation failure counts, version-conflict counts, and permission-update lag. Avoid attaching unbounded subjectId or resourceId values directly as metric labels.

## 17. Scenarios Needing Testing

PEP tests must observe whether resources are actually accessed or mutated. Merely asserting that evaluate was called does not prove the decision was enforced.

| Scenario | Outcome to verify in example design |
|---|---|
| Same tenant, sufficient attributes, valid Permit | Only specified resource is returned |
| Different tenant | No data of other tenants disclosed |
| SubjectId in body differs from principal | Body does not replace verified identity |
| PDP returns Deny | Write or data export operations are not called |
| PDP timeout | No unconditional fallback grant branch |
| NotApplicable or Indeterminate | No payload returned per default-deny contract |
| Response belongs to a different request | PEP refuses to use decision |
| Permit for invoice:read used to export | Denied due to different action |
| Unsupported obligation | Data not disclosed |
| Tax ID masking succeeds | Response contains no raw field or side leak |
| Resource changes securityVersion | Conflict detected, unevaluated version not returned |
| Decision expires during processing | Disclosure does not proceed past defined validity window |
| Membership just revoked | Behavior fits committed revocation window and freshness mechanism |
| Called via GraphQL, consumer, or background job | Every execution path has corresponding controls |
| Bulk request includes one unauthorized resource | Output follows partial or all-or-nothing convention |
| Mandatory audit fails | Do not disclose if obligation goes unmet |

For update operations, verify zero database changes and zero business events emitted when denied. For reads, internal minimal metadata reads may be allowed per design, yet protected contents must never reach clients, logs, or unintended events.

These tests clarify PEP implementation requirements. They do not replace separate testing for policy correctness, identity-source trustworthiness, and data-store protection configuration.

## 18. Analyzing a Real Bug with PEP Thinking

Suppose a system exhibits: Lan may view only finance invoices yet can download legal invoices via CSV export.

Do not ask only "is the policy wrong?" Trace the actual operation:

1. Verify whether the CSV export path passes a PEP or only single-invoice viewing checks permissions.
2. Check the action sent to the PDP: invoice:read or invoice:export.
3. Check the evaluated resource: each individual invoice, a scoped dataset, or just an endpoint name.
4. Check which sources supply tenant and department.
5. Check to whom the decision was granted: Lan or a broad-privilege export-job account.
6. Check whether field-masking obligations apply to CSV just like JSON.
7. Check whether caches distinguish action, data scope, and attribute versions.
8. Check whether the output file is protected after generation.

For instance, if the job uses report-service's full privileges and checks only "Lan may create export jobs," fixing department conditions in the single-record read policy may not touch the buggy path. Delegation scope and enforcement points must be brought into the exact export path.

One fix might create a dedicated policy for invoice:export, build data scope from verified membership, bind jobs to delegated permissions, and control output-file download access. Exact fixes depend on product contracts, yet completion evidence must tie to the previously missed access path.

## 19. Self-Check Knowledge Review

**Question 1: Does PDP returning Permit mean the operation is unconditionally allowed to execute?**

No. The PEP must still verify the decision binds to the right context, remains within validity window, and mandatory obligations can be executed. Execution must match the exact evaluated resource and action.

**Question 2: Why might placing a PEP at the gateway be insufficient to control individual invoices?**

Gateways may lack current per-invoice metadata or fail to see all internal call paths. Controls must sit where sufficient context exists and business operations are actually protected, while clarifying what the gateway still handles.

**Question 3: Can tenantId be accepted from the client?**

It can be accepted as a selection value. The PEP must still verify the subject is allowed to operate in that tenant and the resource actually belongs to that scope.

**Question 4: Why do short TTLs not solve all authorization caching bugs?**

A key missing action or resourceId can return wrong decisions in the very first millisecond. TTL limits only data age; it does not fix missing context.

**Question 5: Does comparing securityVersion completely solve TOCTOU?**

Not yet. The version must update whenever security attributes change, be checked at use time, and cover protected facts. Sources like external account status still require dedicated freshness or coordination mechanisms.

**Question 6: If an internal service call uses mTLS, can user authorization be skipped?**

That cannot be inferred. Workload identity and authority to act on behalf of a user must be established in the call path's authorization contract.

## 20. Key Design Takeaways

The PEP must sit along the actual path where operations reach resources. Placing a check somewhere convenient while leaving another path open will not adequately protect resources.

Context used to authorize must come from trustworthy sources, at the right granularity, with suitable freshness. Decisions must bind to the exact evaluated subject, action, resource, and facts.

Permit with obligations is meaningful only when obligations are properly executed. Evaluation errors, invalid responses, and expired decisions need explicit behavior; they never automatically establish grounds for permission.

For multi-tenant systems, workloads, background jobs, and external exports, trace permissions all the way to where data is read, mutated, or disclosed. The PEP is the enforcement responsibility across all of those boundaries.

## References

- [NIST CSRC — Policy enforcement point](https://csrc.nist.gov/glossary/term/policy_enforcement_point): definition of the role enforcing access decisions.
- [NIST SP 800-162 — Guide to Attribute Based Access Control](https://csrc.nist.gov/pubs/sp/800/162/upd2/final): ABAC conceptual foundations.
- [OASIS — XACML Version 3.0](https://docs.oasis-open.org/xacml/3.0/xacml-3.0-core-spec-os-en.html): reference for outcome types, PEP bias, obligations, and advice; especially Sections 5.48 and 7.2.
