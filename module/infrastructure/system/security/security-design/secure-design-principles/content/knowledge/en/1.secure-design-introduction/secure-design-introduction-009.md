# Relationship Between Secure Design and Security Requirements

In software engineering, **security requirements** describe **what a system must protect, against which risks, and which conditions it must satisfy**. **Secure design** turns those requirements into concrete component organization, authorization structures, data flows, and control mechanisms. The relationship works in both directions: requirements guide design, and while analyzing architecture and threats, teams often uncover missing requirements and add them.

This lesson belongs to the *Introduction to Secure Design* chapter, focusing on the relationship between security requirements and the principles of **least privilege, secure by default, defense in depth, fail-secure error handling, explicit trust boundaries**, and **attack surface reduction**.

## 1. Distinguishing Security Requirements from Design Decisions

| Perspective | Security Requirements | Secure Design |
| --- | --- | --- |
| Core Question | What assets must the system protect and what conditions must it meet? | How will the system be structured to satisfy those conditions? |
| Outputs | Requirement statements, acceptance criteria, priorities, and verification methods | Trust boundaries, architecture, processing flows, access policies, and control choices |
| Abstraction Level | Primarily describes the **security outcome to achieve** | Describes the **technical solution and coordination across layers** |
| Example | "Users may only read invoices belonging to organizations they are authorized to access." | "API authenticates identity; service checks per-invoice permissions; queries filter by organization; access denied by default." |
| Evidence | Acceptance tests, behavioral checks under normal and abnormal conditions | Architecture reviews, threat models, integration tests, and configuration checks |

A requirement stating "the system must be secure" is too vague to design or test against. Conversely, immediately writing "use product X" picks a solution before defining the risk. A solid requirement specifies **subject**, **access conditions**, **allowed/prohibited behavior**, and **how to verify**; design then selects the corresponding mechanisms.

Security requirements may include:

- **Functional security requirements:** user authentication, resource authorization checks, logging sensitive accesses, session management.
- **Security quality-attribute requirements:** protecting data in transit/at rest, guaranteeing integrity, minimizing information leakage on error, maintaining auditability and control.
- **Requirements from business context and applicable obligations:** customer data separation, retention limits, operator privilege separation, meeting policies or regulations that genuinely apply to the system.

One requirement can drive multiple design decisions. At the same time, one design measure—such as per-resource authorization—can satisfy several different requirements.

## 2. Bidirectional Relationship in the Development Lifecycle

```mermaid
flowchart LR
    A["Assets, business logic, and data flows"] --> B["Verifiable security requirements"]
    B --> C["Secure design: boundaries and controls"]
    C --> D["Implementation"]
    D --> E["Testing, reviews, and evidence"]
    E --> F{"Satisfied?\nAny new risks?"}
    F -- "No / yes" --> B
    F -- "Pass" --> G["Operate, monitor, and re-evaluate"]
```

### From Requirements to Design

1. **Identify assets to protect:** e.g., customer information, invoices, service access keys, and admin functions.
2. **Describe actors and trust boundaries:** external users, browsers, APIs, internal services, databases, third-party systems. Across which boundaries must data be authenticated and validated?
3. **Write verifiable requirements:** who can do what to which resource, under which conditions; what must happen when checks fail or dependencies go down?
4. **Select structure and controls:** where authentication/authorization is enforced, service permission scopes, data isolation strategies, error controls, logging, and monitoring.
5. **Prove compliance:** review the design and execute tests covering valid, invalid, unauthorized, disconnected, and misconfigured scenarios.

### From Design Back to Requirements

When drawing data flow diagrams, a team might spot a background service using an account able to read every organization, or an unauthenticated webhook accepting external data. These architectural findings reveal **new requirements**: narrowing service account privileges, verifying webhook origin, or controlling actions when verification fails. Update requirements along with rationale and test criteria before locking the design.

Threat modeling supports both directions: it helps spot plausible attack paths, assess impact, set priorities, and check whether the current design already has adequate protective layers.

## 3. Translating Secure Design Principles into Testable Requirements

| Principle | Example Security Requirement | Design Implementation Direction |
| --- | --- | --- |
| **Least privilege** | "The invoice-processing service account may only read/write data required for its tasks." | Separate service identities, grant task-scoped permissions, drop unnecessary admin rights. |
| **Secure by default** | "New resources must not be externally accessible until the owner explicitly grants access." | Default permission is deny; deployment configs do not expose ports or admin APIs automatically. |
| **Defense in depth** | "Unauthorized access to another organization's data must be blocked even if one checking layer is missed." | Check permissions in business layer, constrain queries by organization, apply data-layer protections where appropriate. |
| **Fail securely** | "When identity or permissions cannot be verified, the system must not allow sensitive operations." | Reject the operation; return a controlled error; record internal cause without exposing secrets to callers. |
| **Trust boundaries** | "Data from browsers and external webhooks must be verified before being used for access control decisions." | Never trust client-sent IDs, roles, or tenants; verify signatures/sessions and bind to authenticated context. |
| **Minimize attack surface** | "Admin interfaces must not be publicly exposed to unauthorized parties." | Restrict ports, API routes, HTTP methods, and access environments; disable unused features. |

**Note:** a principle name by itself is not an acceptance criterion. It must be translated into observable behavior. For example, "apply least privilege" must be concretized into lists of granted permissions, denied permissions, and corresponding test scenarios.

## 4. End-to-End Example: Multi-Organization Invoice Viewing API

### 4.1. Context and Trust Boundaries

Suppose a SaaS app serves multiple organizations (*tenants*). A user sends `GET /invoices/{id}` from a browser. The application service queries the invoice database. An attacker logged into organization A could change `id` to read organization B's invoice; this flaw commonly arises when a system **authenticates callers without checking object-level permissions**.

```mermaid
flowchart LR
    U["Browser (untrusted)"] -->|"HTTPS + session"| API["API / application service"]
    API -->|"Query constrained by tenant"| DB[("Invoice store")]
    ID["Verified identity source"] -->|"Trusted identity / permissions"| API
```

Key boundaries lie between the browser and the service, between system-verified identity and user-supplied data, and between the app's read privileges and multi-organization data in the database.

### 4.2. Requirements, Design Decisions, and Evidence

| ID | Security Requirement | Design Decision | Verification |
| --- | --- | --- | --- |
| SR-01 | Only users authorized to view invoices of the **correct organization** receive invoice content. | Derive identity/tenant from verified session; check per-resource permissions; scope queries to tenant. | User A cannot read B's invoice even knowing the ID; authorized users read their own invoices. |
| SR-02 | When session is missing, invalid, or permissions cannot be verified, the API must not return invoice data. | **Deny by default**; halt flow on auth/authz failure; never grant access during verification outages. | Test expired session, missing session, and auth service outage; none leak data. |
| SR-03 | The service's database account holds only necessary privileges. | Dedicated service account with operations and scope limited to architectural needs. | Audit granted permissions; out-of-scope operations fail. |
| SR-04 | Denied access events support investigation without leaking secrets or invoice contents. | Logs include request ID, verified identity (if any), decision, and appropriate reason; filter sensitive data. | Verify events are queryable and contain no tokens, keys, or invoice contents. |

SR codes here only illustrate traceability; in real projects, IDs and criteria must align with the project's requirement suite.

### 4.3. Illustrating Business-Layer Controls

```ts
// TypeScript pseudocode illustrating decision flow, not a complete library.
async function viewInvoice(request: Request, invoiceId: string) {
  const principal = await requireVerifiedIdentity(request);
  // tenantId must come from verified identity, not from self-asserted headers.
  const invoice = await invoices.findWithinTenant(
    invoiceId,
    principal.tenantId
  );

  if (!invoice) {
    throw notFound();
  }

  if (!canReadInvoice(principal, invoice)) {
    throw accessDenied();
  }

  return toAllowedInvoiceFields(invoice);
}
```

In this example, **authentication** answers "who is calling?", while **authorization** answers "is this caller allowed to view this specific invoice?". Hiding a "View" button in the UI only helps usability and never replaces server-side checks. Querying by tenant adds a data-filtering layer, yet role and per-object permissions still need full evaluation. Returning `403` or `404` for unauthorized objects depends on resource-existence disclosure policy; either way, invoice contents must stay protected.

### 4.4. Key Test Cases

| Scenario | Expected Outcome |
| --- | --- |
| Authorized user views own organization's invoice | Returns only permitted data fields. |
| User in organization A swaps ID to B's invoice | Returns no data or sensitive info belonging to B. |
| Missing session, expired session, or invalid identity | Denied; never queries and returns data under untrusted identity. |
| Authorization service encounters an error | Does not treat failure as "allow"; returns controlled error and logs for handling. |
| Service account attempts out-of-scope operation | Denied at the corresponding enforcement layer. |

Happy-path testing is necessary, yet **authorization-bypass and dependency-failure tests** prove whether "default deny" truly holds under abnormal conditions.

## 5. Writing Requirements So They Lead to Right Architectural Decisions

A useful statement clarifies:

1. **Who** is the subject: user, administrator, service account, or third party?
2. **Which asset and action** are protected: read, modify, delete, approve, or export data?
3. **Which conditions** allow it: identity, organization, role, object permissions, transaction state?
4. **Denial and error conditions**: missing permissions, invalid data, unavailable dependencies?
5. **Acceptance evidence** proving compliance: test scenarios, reviewed configurations, appropriate logs?

Example:

> **Unclear:** "Secure the invoice API."  
> **Verifiable:** "For every invoice read request, the service returns data only when identity is verified and the caller has permission to read invoices belonging to the authorized organization. Any request missing either condition—including when the verification service errors—must not return invoice contents."

The second statement directly guides where checks sit, how errors are handled, which data must be protected, and which test cases are needed.

## 6. Tracing Requirements Through Design and Testing

In real projects, build a **traceability matrix** to avoid having requirements without implementation mechanisms, or complex security mechanisms without clear risks they mitigate.

| Requirement | Risk Mitigated | Component / Control | Evidence | Owner |
| --- | --- | --- | --- | --- |
| SR-01 | Cross-organization data reads | Per-invoice permission policy; tenant-scoped queries | Cross-tenant tests, API review | Backend team |
| SR-02 | Data leaks when auth/authz fails | Default deny and controlled error handling | Bad-session tests, dependency-failure tests | Backend + QA |
| SR-03 | Over-scoped service account access | Restricted service account permissions | Permission reviews and privilege tests | Platform team |
| SR-04 | Missing trails or sensitive data in logs | Security event logging standard and redaction | Log sample checks, integration tests | Backend + Ops |

Keep this matrix updated whenever changing APIs, data models, roles, business rules, or architecture. A requirement lacking design and evidence marks an **implementation gap**; an architectural change introducing new assets or boundaries signals a need to **re-evaluate requirements**.

When two requirements conflict—such as minimizing logged data versus incident investigation needs—state the trade-off clearly: log enough metadata about access decisions while excluding tokens and content payloads. Any risk that cannot be mitigated by the current design must be documented, assessed, and escalated to an authorized risk owner per project governance.

## 7. Common Confusions

- **Equating login with security:** successful authentication does not grant permission over every resource. Authorization must check the object and context.
- **Treating network or UI as the sole protection layer:** APIs must still check permissions even when a gateway authenticates callers or the UI hides features.
- **Trusting client-supplied assertions:** organization IDs, roles, or an `isAdmin` flag in a request are not proof of authorization.
- **Allowing access on error:** failures reading policies, permission caches, or identity services must never convert into an "allow" decision.
- **Writing unmeasurable requirements:** "well protected" or "use strong encryption" must be specified by asset, circumstance, and verification method.
- **Having requirements without traceability:** without knowing where controls sit, reviewing, regression testing, and assessing change impact become difficult.

## 8. Practice Exercise

**Scenario:** A system lets employees upload files to their department's document store. Each department has private documents; some files are shared in a controlled manner with other departments.

Complete three tasks:

1. Write two verifiable security requirements: one for **reading/downloading files**, and one for **processing uploaded files**.
2. Identify at least two trust boundaries and matching design decisions for each requirement.
3. Propose at least one **denied** test case and one **error-handling** test case for each requirement.

**Reference guidance:**

- For downloads, require that only department members or explicitly shared recipients can read a file. Design must check **per-file** permissions in the service, restrict storage access rights, and avoid relying on users knowing the path.
- For uploads, require write-permission checks, policy-driven file type and size limits, and storing files in a non-public area until inspections finish. Files that fail or encounter inspection errors must never auto-transition to public state.
- Test accessing paths from another department, spoofing permissions in requests, oversized files, invalid files, and outages of the file-inspection service.

## Key Takeaways

**Security requirements** define the security outcomes and acceptance criteria; **secure design** translates them into verifiable architecture and controls. Traceability must hold end to end—from analyzing assets, trust boundaries, and threats through implementation, testing, and operations. A secure design is well-founded when it answers three questions: **which requirement drove this decision, which risk is mitigated, and what evidence proves it works?**
