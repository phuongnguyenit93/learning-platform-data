# Difference Between Principle, Control, and Requirement in Secure Design

## 1. Why Distinguish These Three Concepts?

When designing a secure system, development teams often hear statements like "apply least privilege," "the API must check access permissions," and "deploy a server-side authorization middleware." All three relate to security, yet they answer **three different questions**:

- **Security principle:** In what direction should we think and make design decisions?
- **Security requirement:** What **must the system guarantee** within a defined scope and set of conditions?
- **Security control:** Which **mechanism, process, or configuration** is used to enforce, prevent, detect, or reduce the impact of a risk?

In the *Secure Design Principles* module, distinguishing these three layers helps turn high-level guidance such as **least privilege**, **secure by default**, **defense in depth**, and **fail secure** into implementable and verifiable architectural decisions. This is especially important at **trust boundaries** between browsers, APIs, internal services, and databases.

## 2. Definitions and Comparison

| Criterion | Principle | Requirement | Control |
|---|---|---|---|
| Core Question | **Why / in which direction?** | **What must hold true?** | **By what means?** |
| Role | Guides architectural choices and trade-offs | Translates goals, risks, and policies into specific conditions | Implements or supports meeting a requirement |
| Level of Specificity | General, enduring across many systems | Specific to a system, asset, actor, and scenario | Specific to a technology, configuration, person, or process |
| Example | "Grant only the permissions needed." | "Users of tenant A must not read invoices of tenant B." | Server-side per-object access checks and queries filtered by `tenant_id` |
| How Evaluated | Review whether design decisions follow the guidance | Testing and checking against acceptance criteria | Inspecting configuration, code, logs, and operational effectiveness |
| Rate of Change | Relatively stable | Changes with business needs, data, and threat model | May change with technology or deployment design |

**A principle does not create protection by itself.** Requirements clarify the outcome to achieve; controls provide the mechanisms to achieve it. Likewise, having a control does not automatically prove a system is secure: if misconfigured, bypassed by another flow, or misaligned with the risk, the requirement can still be violated.

### 2.1. Principle: A Compass for Architectural Decisions

A principle expresses a design mindset to apply consistently across features. For example:

| Principle | Meaning in Design | Review Question |
|---|---|---|
| **Least privilege** | Users, services, and processes hold only the permissions needed for their tasks | Does a service account have write permission when it only needs read? |
| **Secure by default / fail-safe defaults** | Initial state denies actions that have not been explicitly allowed | If permissions are unconfigured, does the system allow or deny access by default? |
| **Defense in depth** | Do not rely on a single layer of protection | If an authentication or input-filtering layer is bypassed, what mechanism still limits damage? |
| **Complete mediation** | Every access to a sensitive resource must be checked against current context | Does any endpoint skip permission checks because it trusts a client-sent ID? |
| **Minimize attack surface** | Reduce unnecessary exposed interfaces, privileges, and components | Are there unused admin ports, debug endpoints, or network permissions? |
| **Fail securely** | Failures in authorization checks or security components must not automatically grant access | If the policy service is unresponsive, does the app deny or allow through? |

Principles can introduce **trade-offs**: checking permissions on every request adds processing overhead; multiple defense layers add operational complexity. The designer's job is to evaluate impact and choose ways to address real risks—not merely repeat principle names.

### 2.2. Requirement: A Mandatory, Verifiable Condition

A requirement describes a state or behavior the system must guarantee. A good requirement states **which subject**, **under which conditions**, **what outcome must occur**, and **how it can be verified**. For example:

> "For every request to view an invoice, the server must authenticate the caller and return only invoices belonging to the tenant the caller is authorized to access. Unauthorized requests must not return invoice contents."

This is a requirement because tests can be built for it: an account in tenant A reads A's invoices according to its permissions; attempting to read B's invoices is denied without leaking data. Still, it **does not mandate** a specific technology like an API gateway, RBAC, or a particular authentication library.

Requirements typically come from multiple sources: business needs, threat analysis, internal policies, contracts, regulations, and architectural constraints. They can include functional security requirements (authorization, session management), non-functional requirements (protecting data in transit, auditability), and operational requirements (key revocation, incident response).

Compare two ways of writing:

| Vague Statement | Verifiable Statement |
|---|---|
| "The system must be well secured." | "The invoice download endpoint must deny requests when the caller lacks permission on that invoice, even when a valid ID is supplied." |
| "Data must be protected." | "Data transmitted from client apps to public APIs must use TLS with an approved configuration; unencrypted HTTP connections carrying sensitive data must be rejected." |
| "Errors must be handled safely." | "If permission verification fails due to an error or timeout, the sensitive operation must not execute and the response must not contain internal details." |

Requirements must have a **clear scope**. For instance, requiring TLS for a public API does not automatically prove that data between two internal services, backups, or data at rest is also protected.

### 2.3. Control: A Mechanism That Enforces and Reduces Risk

A control is a concrete measure designed to **prevent**, **detect**, **respond to**, or **mitigate** a threat. Controls are not limited to source code:

- **Technical:** server-side authorization checks, encryption, key management, rate limiting, audit logs, network segmentation.
- **Procedural / governance:** permission approval workflows, periodic account reviews, secure configuration baselines, incident response procedures.
- **Physical:** server room access controls, locked equipment racks, monitoring areas holding sensitive assets.

One control can serve **multiple** requirements; similarly, one requirement often needs **multiple** controls. For example, protecting invoice access might combine API permission checks, tenant-scoped queries, database policies, and alert logs. Logs detect abuse, but **do not replace** blocking unauthorized access.

## 3. Connecting the Three Layers from Risk to Evidence

In practice, do not pick a control just because it is popular. Identify assets, actors, data flows, and trust boundaries, then describe threats, use principles to guide choices, write requirements, and select proportional controls.

```mermaid
flowchart TD
    A["Assets, data flows, trust boundaries"] --> B["Threats and risk level"]
    B --> C["Principle: design guidance"]
    C --> D["Requirement: mandatory behavior"]
    D --> E["Control: enforcement mechanism"]
    E --> F["Evidence: tests, config, logs, reviews"]
    F --> G{"Requirement met?"}
    G -- No --> D
    G -- Yes --> H["Monitor and re-evaluate as the system changes"]
```

Separate two questions during evaluation: **"Does the control exist and run?"** and **"Is the requirement actually met across every relevant flow?"** Having an authorization middleware does not mean all endpoints, background workers, and data-access paths actually use it.

## 4. End-to-End Example: Invoice API in a Multi-Tenant System

Suppose a platform provides `GET /invoices/{invoiceId}` for multiple companies. Each company is a **tenant**. The client sends `invoiceId` over the network; the API fetches the invoice from the database. An attacker with a valid account in tenant A could try changing `invoiceId` to read tenant B's invoice. This is the risk of **Broken Object Level Authorization (BOLA)**.

### 4.1. Identifying Trust Boundaries

```text
Browser/mobile (untrusted)
           |
           | invoiceId, session/token, user-supplied data
           v
      Public API
      [Authenticate caller]
      [Check permission on individual invoice]
           |
           | tenant_id derived from verified identity
           v
    Invoice data store
```

The decision point sits where client-controlled data (`invoiceId`, or even a forged `tenantId` parameter) crosses the trust boundary. **Never trust** a client-supplied `tenantId` to make authorization decisions. The server must rely on verified identity and context, then check permissions against the actual resource.

### 4.2. From Principle to Requirement and Control

| Level | ID | Description |
|---|---|---|
| Principle | P1 | Least privilege: callers only access invoices they have permission to view |
| Principle | P2 | Complete mediation: check permissions on every object read |
| Principle | P3 | Fail securely: authorization system failures must result in denial |
| Principle | P4 | Defense in depth: controls at multiple independent points |
| Requirement | R1 | An invoice view request succeeds only when the session is valid and the caller is permitted to view that invoice |
| Requirement | R2 | Invoice contents belonging to another tenant must never be returned, even if `invoiceId` exists |
| Requirement | R3 | When permission checks fail or lack information, the request must be denied and no sensitive action performed |
| Requirement | R4 | Denied accesses must produce an appropriate audit event without logging tokens or sensitive data |
| Control | C1 | Server-side token/session validation, verifying required attributes before trusting identity |
| Control | C2 | Object-level authorization in the API; queries constrained by `invoice_id` **and** `tenant_id` |
| Control | C3 | Data-layer access policies such as row-level security, if appropriate and properly configured |
| Control | C4 | Deny-on-error handling when the policy decision engine fails; structured audit logging and monitoring |

R1–R4 describe **what must hold true**. C1–C4 describe **how it is implemented**. If you switch from RBAC to ABAC, the requirement "cannot read another tenant's invoice" stays the same even though the permission-checking mechanism changes.

### 4.3. Illustrative Pseudocode

```python
def get_invoice(request, invoice_id):
    # authenticate() has verified signature/session and validity conditions.
    principal = authenticate(request)
    if principal is None:
        return response(401)

    # tenant_id must come from the verified principal, not from the query.
    invoice = repository.find_one(
        invoice_id=invoice_id,
        tenant_id=principal.tenant_id,
    )
    if invoice is None:
        return response(404)

    # deny by default, even when the policy service is unavailable.
    try:
        permitted = policy.can(principal, "invoice:read", invoice)
    except PolicyServiceError:
        permitted = False

    if not permitted:
        audit.record_denied(principal.id, "invoice:read", invoice_id)
        return response(404)  # Example policy avoiding existence disclosure.

    return response(200, serialize_allowed_fields(invoice))
```

This is **pseudocode illustrating controls**, not a complete security library. In a real implementation, you must also handle data-access errors, input validation, permissions across other code paths, avoiding sensitive information leakage in errors and logs, and protecting the audit pipeline. Returning `403` instead of `404` can be chosen per the system's information-disclosure policy; the core of R2 is **never returning unauthorized data**.

### 4.4. Testing Against Requirements, Not Just Controls

| Test | Scenario | Expected Result | Requirement |
|---|---|---|---|
| T1 | User with valid session and permission views own invoice | Returns only allowed fields | R1 |
| T2 | User in tenant A requests invoice ID of tenant B | Denied, no content disclosed | R2 |
| T3 | Missing or invalid session | No invoice data returned | R1 |
| T4 | Authorization service times out or throws an error | Access is not granted automatically | R3 |
| T5 | A request is denied | Audit event recorded per policy; contains no tokens, secrets, or invoice content | R4 |
| T6 | Another API path, background job, or bulk export reads invoices | Equivalent tenant constraints and authorization checks still apply | R1, R2 |

T2 and T6 often catch flaws that a "middleware is enabled" test misses. Likewise, **having logs** is not enough to conclude R4 is met: you must inspect what the logs contain, when they are generated, and whether they can be retrieved when needed.

## 5. Another Example: Secure Defaults When Deploying a Service

Suppose there is an admin page intended only for operations staff. The team proposes three statements:

1. **Principle:** "Sensitive interfaces must have restricted access by default."
2. **Requirement:** "In all deployment environments, admin routes must only allow authenticated operations group members; anyone without an appropriate role must be denied, including immediately after installation."
3. **Control:** "Enforce role checks in the application, configure network access policies for the admin interface, and check configuration in the deployment pipeline."

If you only place a WAF in front of the admin page while the admin endpoint can still be called directly from another network, that control **does not fully cover the requirement**. Defense in depth encourages multiple layers, while minimizing attack surface asks whether the interface needs to be publicly reachable at all.

Similarly for secrets management:

| Layer | Example |
|---|---|
| Principle | Minimize privilege and lifetime of credentials |
| Requirement | Production applications must not contain database passwords in source code or build artifacts; service identity permissions are restricted to needed data |
| Control | Secret manager, workload identity, scoped permissions, CI secret scanning, and key rotation procedures |

A secret-scanning tool is a **detective control**; it cannot replace secure secret storage and issuance mechanisms.

## 6. Common Confusions

### Which Category Does "Use MFA" Belong To?

It depends on how it is phrased and the level of documentation:

- "Use authentication strong enough for the risk" is a guiding principle.
- "Administrators must complete a second authentication factor before modifying permissions" is a testable requirement.
- "Enable MFA policy in the identity provider and verify the claim in the application" is a technical control.

Terms like **MFA**, **TLS**, **WAF**, or **RBAC** by themselves only name solutions. To classify a statement, check whether it specifies a **mandatory outcome** or describes an **implementation mechanism**.

### Is "Enable HTTPS" a Requirement?

In a requirements document, "all client-to-API connections must use HTTPS" can be an **implementation/design constraint requirement**. During deployment, configuring TLS on the ingress and rejecting HTTP is a **control**. Classify by the **statement's role in the document**, not rigidly by keywords. Technology-specific requirements should have a clear rationale because they narrow design options.

### Can a Principle Replace a Policy or Standard?

No. A **policy** establishes organizational governance intent and mandatory responsibilities; a **standard** defines baselines or configurations that must be followed; projects can derive requirements from them. Principles guide decision-making and often explain the **why** behind a policy or requirement. For example:

- Principle: minimize privilege and minimize attack surface.
- Policy: only approved personnel may administer production systems.
- Service A requirement: only the `ops-prod` group may call production configuration endpoints.
- Control: identity authentication, role checks, audit trail logging, and group membership reviews.

### Does Having a Control Mean the Requirement Is Met?

Not necessarily. A WAF does not reliably fix object-level authorization bugs; encryption in transit does not protect against overly privileged accounts; logs and alerts do not block unauthorized access commands. You must test **end-to-end security behavior**, including failure cases and alternate flows.

## 7. Applying This to Pre-Implementation Design Reviews

A design document can use a short traceability matrix to avoid dropping requirements:

| Risk / Asset | Principle | Requirement | Proposed Control | Acceptance Evidence |
|---|---|---|---|---|
| Cross-tenant invoice reading | Least privilege, complete mediation | Read only authorized objects | Per-object authorization check, queries with `tenant_id` | Tenant A/B tests, tests across all read paths |
| Authorization service fails | Fail securely | Do not grant access without a valid decision | Default deny, fail-safe timeout handling | Policy service error/timeout tests |
| Admin endpoint exposed | Minimize attack surface, defense in depth | Accessible only to operations group | Network route restrictions, authentication and authorization | Probes from untrusted networks and regular accounts |
| Credential exposure | Least privilege, secure by default | No secrets in artifacts, scoped permissions | Secret manager, workload identity, secret scanning | Artifact inspection, over-privileged access tests |

Before approving an architectural decision, answer in order:

1. **Where are the trust boundaries?** Which components accept data or commands from less-trusted sources?
2. **What are the assets and risks?** If abused, who or which data is impacted?
3. **Which principles guide the choice?** For example: default deny, least privilege, multi-layer protection.
4. **Which requirements must be tested?** Write observable conditions and behaviors, including denial cases.
5. **Which controls cover the requirements?** Note enforcement points, trusted data sources, scope, and behavior on error.
6. **Where does evidence come from?** Positive/negative tests, design reviews, deployment configs, logs, and monitoring.
7. **What changes when the system grows?** New endpoints, background jobs, third-party integrations, or IAM changes can create paths that bypass existing controls.

## 8. Self-Check on Classification

Classify each statement and explain why before checking the answers:

| Statement | Classification | Reason |
|---|---|---|
| "Grant only the minimum permissions necessary." | Principle | Broad design direction |
| "Accounts that view reports must not edit reports." | Requirement | Defines allowed and prohibited behavior, testable |
| "Middleware checks `report:write` permission before `PUT /reports/{id}`." | Control | Specifies a mechanism and enforcement point |
| "If permission verification fails, the update operation must not execute." | Requirement | States mandatory outcome on failure; derived from fail securely |
| "Configure the policy engine to return deny on timeout." | Control | Specifies a mechanism supporting the requirement above |
| "Every system must be 100% secure." | Not yet a useful requirement | Lacks scope, conditions, or practical verification criteria |

**Key takeaway:** principles establish **design direction**, requirements establish **outcomes the system must achieve**, and controls are **chosen and operated protective measures**. Effective secure design links all three to **risks, trust boundaries, and test evidence**, verifying that the system is secure by design rather than merely listing technology names in documentation.
