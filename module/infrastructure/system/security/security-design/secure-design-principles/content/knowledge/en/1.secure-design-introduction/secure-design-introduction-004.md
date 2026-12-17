# Security as an Architectural Quality Attribute

## Learning Objectives

After this lesson, you will be able to:

1. Explain why security is a **quality attribute of system architecture** and must be considered right from design.
2. Turn security goals into **verifiable scenarios**, rather than merely listing technologies or features.
3. Identify assets, data flows, trust boundaries, and policy enforcement points in an architecture.
4. Apply least privilege, secure by default, defense in depth, attack surface reduction, and failing securely to evaluate design decisions.
5. Document architectural trade-offs and produce test evidence before implementation.

## 1. Security Belongs to Architecture, Not Just Source Code

In software design, a *quality attribute* describes **how well** a system must behave under specific conditions. Performance, scalability, availability, maintainability, and security are all such attributes.

For security, architectural questions do not stop at "do we have login?"—they also include:

- Who can access which assets, in what context, and through which paths?
- Which components are responsible for authenticating identity, deciding access rights, and recording actions?
- What happens if a service, credential, or protective boundary is compromised?
- If the authentication service, key store, or database fails, which operations continue and which are denied?
- How do we prove these guarantees still hold as the system grows?

An application can use HTTPS, database encryption, and proper authentication libraries yet **still be insecure at the architectural level** if all internal services are implicitly trusted, access rights are checked only in the UI, or multi-customer data is queried without scope constraints.

Fixing a code-level bug typically resolves one specific case. Fixing an architectural flaw may require changing service boundaries, the identity model, data ownership, communication protocols, or deployment mechanisms. The later those decisions are made, the harder they are to adjust. Security must therefore be present in requirements, architecture diagrams, technical decisions, testing, and operations.

> **Guiding principle:** Design the system so that secure behavior is the default; when a component fails or is compromised, the blast radius is contained and the incident can still be detected and recovered from.

## 2. From Security Goals to Architectural Requirements

### 2.1. Attributes to Protect

| Attribute | Design Question | Example Architectural Decision |
| --- | --- | --- |
| **Confidentiality** | Who can view the data, including via logs, backups, and integrated systems? | Data classification, per-resource access control, encryption in transit and at rest |
| **Integrity** | Who can modify data and how are unauthorized modifications detected? | Write permission checks, data constraints, transactions, audit trails |
| **Availability** | Can the system serve legitimate users under overload, attack, or dependency failure? | Resource isolation, rate limiting, queues, redundancy, recovery |
| **Accountability** | Can we identify who performed critical actions and what the outcome was? | Audit logs with access controls and retention policies |
| **Privacy** | Are we collecting and sharing excessive personal data? | Data minimization, retention limits, restricted access and data export |

Attributes interact with one another. For instance, when an identity provider is temporarily down, denying a sensitive operation preserves confidentiality at the cost of availability. The architecture must specify **which operations to deny**, how to report errors, how to recover, and how to monitor incidents—never resolving the trade-off by silently skipping authorization checks.

### 2.2. Writing Requirements as Verifiable Scenarios

A statement like "the system must be secure" is insufficient to guide design or testing. Write scenarios using the structure:

**Actor/stimulus → context → affected asset or function → expected response → verification criteria.**

Example for a *multi-tenant* document management platform:

| Component | Scenario |
| --- | --- |
| Actor | Authenticated user belonging to organization A |
| Stimulus | Sends a request to read a document with an ID belonging to organization B |
| Context | API is operating normally; the user can guess or know the document ID |
| Response | Service denies the request, returns no content or sensitive metadata; records an event per policy |
| Verification Criteria | All cross-organization access cases in the test suite are denied, including direct API calls |

This is a requirement about **data isolation boundaries**, not a UI requirement to "add a hide-document button." It shapes how identity is obtained, how data is queried, how policies are enforced, and how integration tests are written.

Other scenarios to establish before implementation:

- When credentials are expired or signatures are invalid, every API requiring authentication must reject the request.
- When the access-control decision service cannot reach a decision, sensitive operations must deny according to a predefined policy.
- When a service account is compromised, its permissions allow access only to necessary data and operations.
- When a request-handling component is compromised, an attacker must not automatically gain access to the entire data store or secret keys.
- When critical administrative events occur, the system must produce an audit trail sufficient for investigation without logging passwords, tokens, or unnecessary sensitive content.

## 3. Viewing Architecture Through Assets, Data Flows, and Trust Boundaries

Before choosing defensive controls, answer three questions: **what are we protecting**, **how does data move**, and **where does trust level change**.

For a document management service, assets may include document content, sharing permissions, user identities, encryption keys, organization metadata, backups, and audit events. The exposed surface includes not only HTTP APIs, but also webhooks, background jobs, queues, service accounts, admin tools, and recovery workflows.

The diagram below illustrates notable boundaries. Block placement represents operational domains only; **being inside an internal network does not automatically mean being trusted**.

```mermaid
flowchart LR
    U["User / browser"]
    subgraph EDGE["Internet → system boundary"]
        G["API Gateway"]
    end
    subgraph APP["Application services domain"]
        I["Identity verifier"]
        S["Document Service"]
        P["Authorization policy"]
    end
    subgraph DATA["Service → data boundary"]
        D[("Document database")]
        A[("Audit log store")]
    end
    U -->|"HTTPS; untrusted request"| G
    G -->|"Routed request"| S
    S -->|"Verify identity context"| I
    S -->|"Check action + resource"| P
    S -->|"Organization-scoped query"| D
    S -->|"Minimal security events"| A
```

For each arrow, the architect must determine:

1. **Identity:** How is the caller identified? Are user identities and service identities distinguished?
2. **Authorization:** Who decides whether an action on a specific resource is permitted? Which data backs the decision, and where is it enforced?
3. **Data protection:** What information crosses this flow? Does it require encryption, stripping sensitive fields, organization scoping, or retention limits?
4. **Failure risk:** What happens if the request is forged, replayed, delayed, altered, or the target component fails to respond?
5. **Observability:** Is there enough data to detect unauthorized access without creating a new data leak source?

A **trust boundary** is the point where data or actions cross from a zone with one set of security assumptions to another. Examples: browser → API, API → service, service → database, system → partner, or administrator → operations tool. Each boundary requires explicit assumptions and corresponding verification controls.

## 4. Security Principles That Must Become Architectural Decisions

### 4.1. Least Privilege

Every user, service, background job, and integrated system receives only the permissions required to perform its task.

**Architectural implications:** Use distinct identities per service; separate read, write, and admin permissions; limit database account privileges; avoid granting system-wide keys to every component. Permissions should be evaluated on **action + resource + context**, not broad roles alone.

For example, a service generating document preview thumbnails may need short-lived read access to a designated document. It does not need permission to list documents across all organizations or edit access policies. If compromised, a narrow permission set limits the blast radius.

### 4.2. Secure by Default

A new resource should be created in a private state; public sharing and administrative privileges must be enabled via explicit actions. Default configurations must not expose admin APIs to the Internet or enable debug modes that could leak data.

**Architectural implications:** Design authorization toward *deny by default*, embed default policies directly in services and data models, and ensure newly deployed environments inherit those configurations.

### 4.3. Defense in Depth

No single defensive layer provides absolute assurance. Systems should combine independent layers—for example: identity verification, service-level authorization, organization-level data filtering, restricted database account privileges, encryption, and event monitoring.

**Architectural implications:** A gateway misconfiguration does not automatically permit unauthorized access if the service still checks resource permissions. However, multiple layers sharing the same mistake or the same administrative secret do not provide true independence.

### 4.4. Attack Surface Reduction

Every API, network port, administrative right, stored dataset, dependency, or integration channel can become an attack path.

**Architectural implications:** Do not expose unnecessary services; disable experimental endpoints; segregate administrative channels; minimize returned fields; shorten lifetimes of tokens, temporary keys, or sensitive copies; remove unused permissions and features.

### 4.5. Fail Securely

When signature verification, authentication, or authorization fails, the system must not infer "allow" to preserve user experience. Error responses must be clear, consistent, and avoid disclosing internal information.

**Architectural implications:** Define policies for when a security dependency loses connectivity; classify errors returned to callers; avoid writing secrets to logs; design recovery procedures that do not require relaxing permissions. Some public services may continue serving non-sensitive content when a dependency fails, but this must be evaluated per operation.

### 4.6. Separation of Duties and Auditability

Permissions to modify policies, export data, and delete audit trails should not reside by default in the same account or function. Logs must be protected from unauthorized modification or deletion, with appropriate retention periods and access controls.

**Architectural implications:** Separate operations accounts, admin rights, and log-reading rights; record permission changes, sensitive data accesses, and critical admin actions to support incident investigation.

## 5. End-to-End Example: Protecting Documents Across Organizations

Suppose a SaaS system allows multiple organizations to manage private documents. Each document has `id`, `tenantId`, `ownerId`, a classification level, and a sharing policy.

### 5.1. An Error-Prone Design Decision

An API `GET /documents/{id}` authenticates the caller and reads the document by `id`. The UI hides the button to open a document when the user lacks permission, yet an attacker can call the API directly with another document's ID. This is **broken object-level authorization**.

The core mistake is not whether document IDs are easy or hard to guess, but that the service fails to verify **whether the caller has permission on the requested document itself**.

### 5.2. A More Secure Architectural Decision

- The gateway or middleware checks credentials and builds a **verified** identity context. Services do not take `tenantId` or roles directly from client-supplied parameters.
- Document Service is the enforcement point for document access policies, even when requests come from APIs, webhooks, or background jobs.
- Data queries filter immediately by the appropriate `tenantId`; policy checks further verify ownership, sharing permissions, and classification level.
- The service's database account is restricted to necessary operations; where appropriate, data-layer isolation mechanisms can be added.
- Denials and critical permission changes are recorded with minimal metadata, without logging entire documents or tokens.

The TypeScript snippet below is **illustrative pseudocode for the decision flow**, not an out-of-the-box integration for every framework:

```ts
type Principal = {
  userId: string;
  tenantId: string; // Obtained from server-verified identity
  permissions: string[];
};

async function readDocument(principal: Principal, documentId: string) {
  if (!principal.userId || !principal.tenantId) {
    throw new UnauthorizedError();
  }

  // Query is already scoped to the caller's organization.
  const document = await db.documents.findFirst({
    where: {
      id: documentId,
      tenantId: principal.tenantId,
      deletedAt: null
    },
    select: {
      id: true,
      tenantId: true,
      ownerId: true,
      classification: true,
      title: true,
      body: true
    }
  });

  // Policy checks permission on the specific resource being accessed.
  if (!document || !canReadDocument(principal, document)) {
    throw new NotFoundError(); // Do not confirm existence of unauthorized documents
  }

  return { id: document.id, title: document.title, body: document.body };
}
```

In a real system, `canReadDocument` requires a deterministic, tested policy (e.g., ownership, sharing, document classification). The system must also verify token signature, expiration, audience, and issuer before constructing `Principal`; and enforce access controls across writes, search, exports, previews, caches, and background queries. Checking at a single endpoint is not enough.

### 5.3. Verification Table for the Example

| Scenario | Expected Outcome | Protection Layer Tested |
| --- | --- | --- |
| User A reads an authorized document in organization A | Returns only permitted fields | Identity, resource policy |
| User A requests a document ID belonging to organization B | Denied; no organization B data disclosed | Organization constraint, authorization |
| User A guesses a non-existent document ID | Reveals no useful information to distinguish another organization's documents | Error response behavior |
| Client modifies `tenantId` in request | Does not expand permissions | Server-trusted identity context |
| Policy service fails or cannot reach a decision | Sensitive operation is not permitted | Fail-secure error handling |
| Background worker processes preview | Accesses only the designated document, within valid time and scope | Service identity, least privilege |

## 6. Evaluating Architecture with Threat Modeling

**Threat modeling** is the systematic practice of asking what can go wrong at the architectural level. It should start from data flow diagrams and be updated when adding integrations, changing permissions, or changing data storage.

A practical review cycle includes:

1. **Inventory assets:** Which data is sensitive, which operations hold value, which secrets exist?
2. **Map flows and boundaries:** Who calls whom, over which channel, using which identity, and where does data remain?
3. **List threats:** Identity spoofing, data tampering, privilege escalation, information disclosure, denial of service, missing audit trails, etc. STRIDE can serve as a prompt, though filling out a form should never be the end goal.
4. **Assess risk:** Likelihood, impact, affected assets, and related assumptions; prioritize according to system context.
5. **Select mitigations:** Adjust boundaries, permissions, data flows, configurations, recovery procedures, or detection capabilities.
6. **Produce evidence:** Tests, configuration review results, design evaluations, and owners for residual risks.

| Threat | Architectural Assumption to Revisit | Mitigation Direction |
| --- | --- | --- |
| Cross-organization reading | "Once logged in, reading by ID is fine" | Per-resource authorization and data-layer tenant constraints |
| Background worker compromised | "All internal services are trustworthy" | Separate identity, narrow permissions, restricted network and data access |
| Backup or log leakage | "Data only lives in the primary database" | Access controls, encryption, data minimization, and retention limits across all copies |
| Authorization system outage | "If we cannot check, let it pass" | Deny sensitive operations; monitoring and recovery mechanisms |
| Resource exhaustion attack | "Every caller has the same consumption rights" | Per-actor limits, quotas, resource isolation, and load handling |

The crucial part is **evaluating the impact when one layer is bypassed**. If the gateway is misconfigured, does the service still enforce authorization? If a service account is leaked, can it read every customer's data? If logs are accessed, do they contain secrets enabling further attacks? These questions test defense in depth at the design level.

## 7. Security Must Be Balanced Against Other Architectural Attributes

A secure design examines trade-offs transparently:

| Decision | Security Benefit | Cost / Trade-off | How to Manage |
| --- | --- | --- | --- |
| Check permissions on every sensitive operation | Reduces privilege-escalation risk when tokens or permissions change | Adds latency and dependency | Time-bounded caching with appropriate revocation; measure latency |
| Split services and data permissions | Limits blast radius on compromise | Increases operational complexity | Service identity conventions, contract testing, policy management |
| Encryption and dedicated key management | Reduces risk if data or backups are exposed | Depends on key lifecycle, governance cost | Key rotation, access separation, and key recovery plans |
| Detailed audit logging | Improves investigation capability | Increases storage and risk of data exposure in logs | Log only necessary fields, restrict access, enforce retention limits |
| Deny when permissions cannot be verified | Preserves confidentiality and integrity | Can affect availability | Redundancy design, clear error responses, incident tracking |

No single choice fits every system. An internal app with minimal sensitive data and a large-scale payment platform have different risk profiles. What is mandatory is **stating assumptions, affected parties, residual risks, and acceptance evidence**.

## 8. Recording Decisions with an Architecture Decision Record (ADR)

A short ADR helps development teams understand the rationale behind boundaries and protections, especially when performance requirements or delivery timelines create pressure to alter the design.

Example:

```text
ADR-007: Enforce Document Authorization in Document Service

Status: Accepted
Context: The system serves multiple organizations. The gateway authenticates users,
but document APIs have multiple callers (web, mobile, background jobs).

Decision:
- All document operations pass through Document Service.
- The service checks permissions per action and per resource.
- Queries constrain tenantId from the verified identity context.
- Unable to verify permissions => deny sensitive operation.

Considered Alternative: Check permissions only at the gateway.
Reason Not Chosen: The gateway lacks full resource context;
internal flows could bypass that check.

Consequences: Additional query/policy cost; requires multi-tenant tests,
permission-change tests, and response-time measurement.

Acceptance Evidence: Cross-tenant access, unauthorized read/write,
and authorization-dependency failure test suites all pass.
```

An ADR does not replace implementation or testing. It preserves the **rationale behind the decision**, its scope, and the conditions that require the team to revisit it.

## 9. Embedding Security Attributes into the Development Lifecycle

| Stage | Mandatory Question | Verifiable Output |
| --- | --- | --- |
| Requirements | Which assets and abuse scenarios matter? | Security scenarios with acceptance criteria |
| Architecture Design | Where are trust boundaries, control responsibilities, and enforcement points? | Data flow diagrams, threat model, ADRs |
| Implementation | Are protective layers applied consistently across all call paths? | Code, configuration, authorization rules, and reviews |
| Testing | What happens on direct API calls, tenant changes, dependency outages, or least-privilege accounts? | Integration, authorization, failure, and configuration tests |
| Operations | Can we detect abuse, revoke permissions, rotate secrets, and recover safely? | Monitoring, alerting, drills, and response procedures |

Beyond unit tests, include integration or end-to-end tests reflecting the **actual request path**: identity verified, service enforcing authorization, query scoped, and responses free of leaked data. Re-evaluate the architecture whenever adding user types, APIs, background channels, third-party services, or changing the storage model.

### Checklist Before Approving a Design

- [ ] Critical assets, users, service actors, and data sensitivity levels are identified.
- [ ] Diagrams show data flows, dependencies, and trust boundaries.
- [ ] Security requirements are written as scenarios with verifiable criteria.
- [ ] Identity is verified and authorization is enforced at points with sufficient resource context.
- [ ] Permissions for services, users, databases, and admin tools follow least privilege.
- [ ] Default permissions are restricted; admin routes, experimental features, and unnecessary data are minimized.
- [ ] Multiple independent protective layers exist; failure of one layer has been analyzed.
- [ ] Failures in authentication, authorization, and sensitive dependencies have predefined safe behaviors.
- [ ] Tests cover unauthorized access, failure cases, and non-UI call paths.
- [ ] Trade-offs, residual risks, and owners are documented.

## 10. Self-Assessment Questions

1. Why are adding HTTPS and a login screen insufficient to conclude an architecture is secure?
2. If the gateway already validates tokens, why does Document Service still need per-document authorization?
3. Can a trust boundary exist between two microservices even when both run inside the same private network? Why?
4. When the authorization system fails, how does your design handle reading sensitive documents? How does that impact availability?
5. If a service account is compromised, which decisions help limit the blast radius?
6. Write a security scenario with actor, stimulus, response, and verification criteria for a **document sharing** feature.

**Key takeaway:** Security becomes an architectural attribute when protective requirements are expressed as **boundaries, responsibilities, policies, data paths, failure behaviors, and verification evidence**. Least privilege, secure by default, defense in depth, and attack surface reduction then become concrete design choices that can be evaluated before the system enters production.
