# Trust Boundary

In **secure architecture**, a **trust boundary** is a point or dividing zone where components, identities, data, or security decisions have **different trust levels, control authority, or security assumptions**. Whenever a request, data payload, message, or identity crosses this boundary, the system must determine what needs to be verified, checked, restricted, logged, and protected.

For example, an online learning platform receives requests from a learner’s browser over the Internet, routes them through a reverse proxy, a Java API, a database, and a report worker. The browser, Internet, ingress, application, database, and worker do not share the same privileges or level of control. Even a request sent over HTTPS after a successful login can still carry a `learnerId` or `classId` modified by the client. The backend must verify permissions on the specific target object before reading or exporting learner data.

A trust boundary is not just a firewall or a line between two networks. It can lie between **two tenants in the same database**, between a user and a service, between a process and the kernel, between a control plane and a workload, or between an organization and a vendor. Secure architecture must identify these boundaries to derive security requirements, select controls, test boundary crossings, and collect evidence.

This lesson belongs to the **SECURITY_SECURITY_ASSURANCE** module: building an evidence-based approach to evaluate whether a system meets security objectives—from risk analysis, requirements, and security controls to testing, auditing, finding remediation, and sustaining assurance through development and operations. Accordingly, the focus is **identify boundaries → model flows and assumptions → analyze threats/risks → design controls → test/evidence → evaluate effectiveness → remediation and reassessment**.

**Core principle:** no component is automatically trustworthy merely because it sits “inside the network,” runs in the organization’s cloud, shares the same database, or passed an earlier authentication step. Every boundary needs **explicit trust conditions, enforcement points, an owner, and evidence**.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Explain trust boundaries, trust zones, security domains, trust assumptions, and data/privilege handoff points.
2. Distinguish trust boundaries from network perimeters, authentication boundaries, authorization boundaries, and data classification boundaries.
3. Identify boundaries across the Internet, browsers, APIs, services, databases, queues, tenants, cloud accounts, control planes, vendors, and build/deploy environments.
4. Draw data flow diagrams (DFDs) identifying actors, processes, data stores, data flows, entry/exit points, and boundary crossings.
5. Apply STRIDE alongside privacy/risk prompts to uncover spoofing, tampering, repudiation, information disclosure, denial of service, and elevation of privilege.
6. Translate architectural assumptions into testable security requirements.
7. Design controls such as segmentation, identity verification, authorization, schema validation, encryption, rate limiting, isolation, logging, and fail-safe behavior.
8. Evaluate Zero Trust, defense in depth, API gateways, service meshes, queues, and cloud shared responsibility against real boundaries.
9. Build a test matrix covering positive/negative tests and bypass checks.
10. Construct Claim–Argument–Evidence cases and distinguish design, implementation, and operating effectiveness.
11. Manage findings, exceptions, residual risks, and triggers for architectural reassessment.

## 2. What is a Trust Boundary?

### 2.1. A divide between trust assumptions

A trust boundary appears whenever a system transitions from one region with a given set of **assumptions, identities, authority, policies, or control capabilities** to another. At that crossing, the architecture must answer:

- Who or what component is sending the data?
- How is identity proven?
- Could the data have been modified before arriving here?
- Does the sender have permission to perform this action on this exact object?
- To what extent can the receiver trust the source, structure, and state of the data?
- Can it be duplicated, delayed, forged, replayed, or used to exhaust resources?
- If checks fail, does the system deny, isolate, or proceed?
- What evidence proves the control actually operates?

A request over TLS protects the transport channel and authenticates the server; it **does not prove the sender has permission to view another learner’s record**. A message signed by a valid service can prove its origin under a trust model; it **does not prove the payload is fresh, non-replayed, or still authorized for processing**.

### 2.2. A simple example

~~~mermaid
flowchart LR
    U["Browser / Mobile<br/>Untrusted client"] -->|"HTTPS request"| E["Internet-facing ingress"]
    E -->|"Validated request"| A["Java API"]
    A -->|"DB query"| D[("Academic database")]
    A -->|"Authorized job"| Q[["Export queue"]]
    Q --> W["Report worker"]
    W --> O[("Private object storage")]
~~~

These zones do not share the same level of trust:

- The client runs on a device outside backend administrative control.
- Ingress receives Internet traffic and applies initial edge controls.
- The API enforces authentication, authorization, and business rules.
- The database stores high-sensitivity data.
- The queue holds jobs requested by actors/services.
- The worker accesses the database and storage within its granted scope.

A trust boundary exists **between client and ingress**, yet boundaries also exist between ingress and API, API and database, API and queue, queue and worker, and worker and storage. Sharing one private network does not erase these boundaries.

### 2.3. A boundary is not a single physical line

An architecture can contain overlapping boundary types:

- **Network** boundary: subnets, VPCs, firewalls, Internet.
- **Identity** boundary: users, service accounts, workload identities.
- **Authorization** boundary: roles, tenants, objects, actions, purposes.
- **Data** boundary: public/internal/confidential/restricted, personal data, secrets.
- **Execution** boundary: processes, containers, VMs, kernels, sandboxes.
- **Administrative** boundary: accounts, projects, subscriptions, control planes.
- **Supply-chain** boundary: source code, CI runners, package registries, artifacts, deployments.
- **Organizational** boundary: organization, vendors, subprocessors, customers.
- **Physical** boundary: devices, server rooms, consoles, and operators.

A boundary should be described by **what changes when crossing it**. Drawing only network lines without documenting identity, policy, and data can miss critical risks.

## 3. Distinguishing Related Concepts

| Concept | Question answered | Example |
|---|---|---|
| **Trust boundary** | Where do trust assumptions or control authority change? | Browser → API; tenant A → tenant B |
| **Trust zone** | Which group of components shares similar assumptions/policies? | Public ingress zone, data zone |
| **Network perimeter** | Where does traffic enter or exit? | Firewall, VPC boundary |
| **Authentication boundary** | Where is identity verified? | OAuth/OIDC login, mTLS handshake |
| **Authorization boundary** | Where is permission on an object decided? | API policy enforcement point |
| **Data classification boundary** | To what protection tier does data transition? | Internal event → Restricted learner record |
| **Administrative boundary** | Who holds administrative authority over resources/accounts? | Cloud organization → project |
| **Process boundary** | How are process privileges and memory separated? | JVM service → database driver |
| **Compliance scope** | Which systems/activities fall inside assessment scope? | Production data processing scope |

These concepts may coincide at a single point, yet are not identical. For example, a firewall creates a network boundary, yet two services in the same subnet still need an authorization boundary. Conversely, two tenants may share one IP/database cluster while requiring a strict data isolation boundary.

### 3.1. Trust boundary vs. security perimeter

Traditional perimeter models often assumed everything inside the corporate network was more trustworthy than everything outside. However, cloud, remote work, SaaS, service meshes, mobile devices, and dynamic workloads make perimeters shift constantly. An attacker may already be inside the network or have compromised a service account.

Trust boundaries encourage viewing **every access and handoff** as a point requiring policy verification rather than relying solely on network location. Network segmentation remains useful; it is simply one layer of control.

### 3.2. Trust is not binary

Avoid slapping a “trusted” label on an entire component and skipping context. You may trust a service to emit authenticated events without trusting every field in the payload; trust a verified identity without granting admin rights; or trust a database for storage integrity without allowing every app to read every row.

A good model specifies **what is trusted, under which conditions, for which data/actors, for how long, and backed by what evidence**.

## 4. Trust Zones and Trust Levels

### 4.1. Trust zone

A **trust zone** is a group of assets/components sharing broadly similar policies and assumptions. Examples:

- **External zone:** browsers, mobile apps, Internet clients.
- **Edge/DMZ zone:** CDN, WAF, reverse proxy, API gateway.
- **Application zone:** Java APIs, workers, internal services.
- **Data zone:** databases, warehouses, object storage.
- **Management zone:** cloud console, deployment controllers, secrets, monitoring.
- **Build zone:** source control, CI runners, package registries, artifact signers.
- **Third-party zone:** vendor SaaS, payment, analytics, email providers.

Zone names are conventions. Each organization should partition according to its **actual threat model and architecture**, rather than forcing these exact names.

### 4.2. Trust levels and privilege

Some systems classify trust levels using internal criteria, for example:

| Illustrative level | Description | Condition |
|---|---|---|
| **Untrusted** | Unverified data/actor | Client input, Internet traffic |
| **Authenticated** | Identity verified within scope | Valid token/certificate |
| **Authorized for scope** | Permitted to perform a specific action on a resource | Policy decision and object/tenant check |
| **Privileged** | Holds operational or critical configuration authority | MFA, JIT, approval, audit |
| **Trusted infrastructure** | Component operating within a verified baseline | Hardening, identity, isolation, monitoring |

This is purely a **conceptual model**. An authenticated token must not automatically elevate to authorized. A platform admin with infrastructure privileges also does not inherently hold rights to use business data for personal purposes.

### 4.3. Avoid overly broad trusted zones

If every service in a VPC can call any API and reach the database, one compromised workload can move laterally. Overly broad zones dilute segmentation value and enlarge blast radius.

Partition by **function, data sensitivity, identity, criticality, and required privileges**. A worker needing only to read an approved dataset should not hold database admin permissions or full object storage access.

## 5. Types of Trust Boundaries in Modern Systems

### 5.1. Client–server boundary

Clients sit outside backend control. All data arriving from a client must be treated as **untrusted input**, even if the UI already validated it.

For example, a client sends `role=ADMIN`, `tenantId`, `learnerId`, or prices. The backend must never accept these fields as truth unless verified against a trusted identity/policy source.

### 5.2. Service–service boundary

One service calls another using tokens, mTLS, or workload identity. Verify peer identity, token audience/scope, replay/duplication, action/resource/tenant permissions, quotas, timeouts, and schema validation. The receiving service must still enforce its own authorization.

### 5.3. Tenant boundary

Multiple customers/classes share an application or database. The tenant boundary is a vital logical boundary even when records sit in the same table.

Verify whether every query, cache key, object storage path, search index, event, export, and background job preserves tenant context. A query filtering by tenant in a controller while another repository omits the filter creates a bypass path.

### 5.4. Data sensitivity boundary

An internal analytics event may carry a lower classification than a learner record, yet once linked with `learnerId` or joined with other data, sensitivity can rise. Crossing data boundaries requires appropriate classification, minimization, encryption, authorization, and retention.

### 5.5. Cloud account/project boundary

Two cloud accounts/projects may have different owners, IAM, networks, logging, and encryption keys. VPC peering or shared services do not automatically establish trust. Inspect identity federation, resource policies, organization policies, cross-account roles, and audits.

### 5.6. Control plane–data plane boundary

The control plane manages configuration, identity, secrets, scheduling, and policies; the data plane handles live requests and business data. If a compromised workload can modify the control plane or extract admin credentials, the boundary is broken.

Restrict who or what can alter deployments, trust bundles, network policies, service identities, database grants, and secrets.

### 5.7. Build–deploy–runtime boundary

Reviewed source code does not guarantee the production artifact matches the source. Boundaries across source, build runners, dependencies, artifact registries, signers, deployment controllers, and runtime require provenance, approvals, signature verification, and access controls.

### 5.8. Organization–vendor boundary

A vendor API over HTTPS only protects transit and authenticates the endpoint under the trust model; you must still check which data is sent, purpose, subprocessors, access privileges, retention, and incident responsibilities.

## 6. Drawing Data Flow Diagrams and Identifying Boundary Crossings

### 6.1. DFD elements

A simple DFD typically includes:

- **External entity:** users, partners, external systems.
- **Process:** APIs, workers, services, transformations, decision engines.
- **Data store:** databases, queues, object storage, caches, logs, warehouses.
- **Data flow:** requests, responses, events, files, replication, backups.
- **Trust boundary:** where trust assumptions/policies change.

A DFD should document both directions, protocols, identities, sensitive data, enforcement points, and owners.

### 6.2. Sample DFD of an online learning platform

~~~mermaid
flowchart LR
    subgraph Z1["External / Untrusted"]
        U["Learner browser"]
        P["Partner analytics"]
    end
    subgraph Z2["Edge zone"]
        WAF["CDN / WAF"]
        GW["API gateway"]
    end
    subgraph Z3["Application zone"]
        API["Java Learning API"]
        JOB["Export worker"]
    end
    subgraph Z4["Data zone"]
        DB[("Academic DB")]
        Q[["Job queue"]]
        OBJ[("Private object storage")]
    end
    U -->|"HTTPS, user token"| WAF
    WAF -->|"Validated edge request"| GW
    GW -->|"Service identity"| API
    API -->|"Scoped query"| DB
    API -->|"Authorized job message"| Q
    Q -->|"Queue event"| JOB
    JOB -->|"Scoped read/write"| DB
    JOB -->|"Private export object"| OBJ
    API -->|"Approved data fields only"| P
~~~

In the diagram, every connection crossing zones is a candidate trust boundary. However, boundaries can also exist **inside a zone**, such as between two tenants or between a service account and a privileged API.

### 6.3. Maintaining a boundary register

| Boundary ID | From → To | What changes | Data/identity crossing | Control/owner |
|---|---|---|---|---|
| TB-01 | Browser → Gateway | Client-controlled → server edge | Request, token, headers | WAF/API gateway, Edge owner |
| TB-02 | Gateway → Java API | Edge identity → service identity | Authenticated request context | mTLS/token validation, Platform |
| TB-03 | API → DB | App principal → DB role | SQL/data queries | DB grants, query scoping, App/Data |
| TB-04 | API → Queue | Synchronous request → asynchronous job | Job payload, actor context | Validated message, Queue owner |
| TB-05 | Queue → Worker | Message source → execution identity | Event/job reference | Producer auth, schema, replay controls |
| TB-06 | Worker → Storage | Workload → file resource | Export file, tenant path | IAM, bucket policy, encryption |
| TB-07 | App → Vendor | Organization → third party | Selected data fields | Contract, API scope, Vendor owner |
| TB-08 | Tenant A → B | Separate data domains | IDs, queries, cache/index | Tenant isolation, App owner |

The boundary register connects the DFD to the **risk register, control catalog, test cases, and evidence repository**. If a boundary lacks an owner or lacks controls/tests, it requires investigation.

### 6.4. Do not miss secondary flows

DFDs often overlook retry/dead-letter queues, caches/search indexes, logs/traces/crash dumps, batch jobs, scheduled exports, migrations, backups/snapshots/replicas, admin/debug endpoints, webhooks/vendor callbacks, CI/CD secrets, control plane APIs, failover, and break-glass access.

Assurance assessments must verify **actual flows and copies**, not just happy paths on a diagram.

## 7. Identifying Trust Boundaries Systematically

A discovery workflow can follow these steps:

1. Define the system, security objectives, data classification, and assessment scope.
2. List actors, human users, services, workloads, vendors, admins, and automation.
3. List assets, data stores, credentials, secrets, APIs, queues, and control planes.
4. Map data, identity, and control flows among them.
5. Mark every point where network, owner, privilege, identity, data sensitivity, or administrative authority changes.
6. Record assumptions at each boundary: who verifies, who trusts, under what conditions, and with what TTL/scope.
7. Hunt for secondary/bypass paths, transitive trust, and shared credentials.
8. Identify owners and existing controls.
9. Turn unproven assumptions into risk/evidence questions.
10. Verify through runtime discovery, config reviews, tests, and stakeholder interviews.

### 7.1. Useful discovery questions

- Which components **are permitted to send** data to this component?
- Does the receiver rely on a token, certificate, network location, API key, or header?
- Who issues and revokes that identity?
- Can the client alter tenant/user/role/object IDs?
- Where is data parsed/deserialized? Is schema validation enforced?
- Are any service accounts or secrets shared across multiple workloads?
- Can an actor bypass the gateway by calling a service directly?
- Can queue messages be replayed or forged?
- If a service is compromised, what can the attacker access next?
- Who can modify trust stores, firewalls, IAM policies, or deployment configs?
- Which data copies cross this boundary?
- Which controls are assumed without evidence?

## 8. Threat Modeling at Trust Boundaries

### 8.1. STRIDE

STRIDE is a common threat taxonomy:

| Threat | Meaning | Example at trust boundary |
|---|---|---|
| **Spoofing** | Impersonating an identity | Service impersonates `report-worker` or uses a stolen token |
| **Tampering** | Altering data/messages | Modifying `tenantId` in job payload or tampering with an artifact |
| **Repudiation** | Denying an action due to missing proof | Inability to trace who requested an export |
| **Information disclosure** | Exposing data | API returns grades from another class or logs leak tokens |
| **Denial of service** | Making service/resources unavailable | Queue flooding, oversized requests |
| **Elevation of privilege** | Gaining higher privileges than intended | Worker holds DB admin rights or user becomes tenant admin |

STRIDE is a **prompting lens**, not an exhaustive list of all risks. Also examine privacy harms, safety, misuse, business logic, supply chain, insider threats, and failure modes.

### 8.2. STRIDE by component and flow

Example along the API → queue path:

- Spoofing: attacker publishes a message to the queue impersonating the API.
- Tampering: modifying `classId`, `tenantId`, or export fields.
- Repudiation: missing actor/request correlation.
- Information disclosure: payload contains PII readable by out-of-scope consumers.
- DoS: oversized or unbounded repeated messages.
- Elevation: worker trusts a self-asserted role in the producer payload and executes with broad rights.

Convert these questions into **control statements and test cases**, rather than stopping at a brainstorming table.

### 8.3. Attack trees and abuse cases

An objective to “export another tenant’s gradebook” may branch into:
- Changing `tenantId` in the API request.
- Calling the worker directly.
- Tampering with the message payload.
- Stealing the worker’s service token.
- Exploiting a cache key missing tenant scope.
- Grabbing a signed URL and reusing it.
- Abusing admin/break-glass privileges.
- Attacking build/deploy to insert a bypass endpoint.

Attack trees surface **alternate paths** and prevent testing only controller happy paths.

## 9. Evaluating Trust Assumptions

### 9.1. Every boundary carries assumptions

Example: “The gateway validates the token so the API trusts the request.” This assumption must be clarified:

- Which issuer, signature, audience, expiry, and claims does the gateway validate?
- Can the API be reached directly from another network?
- Does the API verify gateway identity or token signature independently?
- Are client-sent headers trusted as identity context?
- Does the token have scope/audience limited strictly to this service?
- If the gateway is compromised, what is the blast radius?
- Who modifies policies and trust configurations?

An assumption without an owner or evidence should be logged as an **unverified assumption**, not treated as a control.

### 9.2. Trust transitivity

If A trusts B and B trusts C, that does not automatically mean A should trust everything C says. For example, the API trusts the gateway to authenticate users; the gateway reads a client-sent `X-User-Id` header without overwriting it from the token. The API’s trust in the gateway can then be abused to impersonate users.

Specify **what proof crosses the boundary**, how integrity is protected, and whether the receiver verifies necessary conditions.

### 9.3. Fail-open and fail-closed

When a control dependency fails, the system may:
- **Fail closed:** deny or restrict actions when verification cannot complete.
- **Fail open:** proceed along a permissive path when the dependency is unavailable.
- **Degraded mode:** continue a bounded set of functions under explicit conditions and monitoring.

No single option fits every service. For sensitive data authorization, failing open creates disclosure risk; for certain health/availability functions, a degraded mode may be needed. Specify **what may continue, which data is locked, who approves, and test evidence**.

## 10. Common Threats at Each Boundary Type

| Boundary | Threats to examine | Suggested controls/tests |
|---|---|---|
| Browser → API | Input spoofing, CSRF, token theft, object tampering | Server validation, AuthN/AuthZ, CSRF policy, negative tests |
| Gateway → service | Header spoofing, direct bypass, token audience mismatch | mTLS/service identity, signed context, network policy |
| Service → DB | SQL injection, excessive DB grants, tenant leakage | Parameterized queries, least privilege, row/object scope tests |
| Service → queue | Forged/replayed messages, schema tampering, flood | Producer auth, schema, idempotency, quotas, consumer checks |
| Queue → worker | Poison messages, stale actor permissions, privilege escalation | Validate payload, re-check authority, bounded worker role |
| Workload → storage | Public buckets, path traversal, cross-tenant object access | IAM/bucket policy, private access, object tests |
| Tenant A → B | IDOR/BOLA, cache/index mix-up, shared keys | Tenant-scoped authz, cache isolation, cross-tenant tests |
| Control plane → workload | Deployment tampering, secret injection, policy drift | Admin MFA/JIT, signed deployments, audit, separation |
| Build → artifact → runtime | Dependency substitution, runner compromise, unverified artifacts | Provenance, signatures, registry permissions, deploy verification |
| Organization → vendor | Excess data, weak recipient controls, unclear exit | Contracts, minimization, token scopes, evidence and offboarding |
| Admin → production | Insider misuse, break-glass abuse | PAM, JIT, dual approval where needed, session logs |
| Logging → monitoring | Forged/missing events, secrets in logs | Source identity, integrity, health tests, data minimization |

## 11. Boundary Crossings Must Have Policy and Enforcement

A trust boundary drawn on paper with no **enforcement point** is merely a documented assumption. At each crossing, identify the policy, decision maker, policy enforcement point (PEP), policy decision point (PDP) where applicable, and evidence.

### 11.1. Policy Decision Point and Policy Enforcement Point

- **PDP:** where allow/deny is decided based on identity, attributes, resource, action, and policy.
- **PEP:** where the action is blocked or permitted per the decision.
- **Policy information source:** sources for identities, groups, tenants, resource attributes, and risk signals.
- **Policy administration:** processes for governing policies and changes.

For example, the API calls an authorization service to ask whether a user can read a learner record. The API or data access layer is the PEP; the authorization service is the PDP. If the API receives an “allow” decision without binding it to the **exact `learnerId`, tenant, action, and request context**, the decision could be misapplied.

### 11.2. Layered controls

Do not rely on a single gateway to protect the entire system. Layers may include:

1. Edge validation and rate limits.
2. Service identity and transport protection.
3. Application authentication/authorization.
4. Object/tenant-level policies.
5. Database grants/row-level controls.
6. Queue producer/consumer validation.
7. Storage access policies.
8. Logging/monitoring and incident response.

Layers must be **consistent and verifiable**, avoiding situations where the gateway blocks a path while a direct service route remains open.

### 11.3. Do not trust context data solely because of internal headers

Headers like `X-User-Id`, `X-Tenant-Id`, or `X-Role` can help when a gateway forwards context, provided you verify:

- Does the gateway strip or overwrite client-supplied headers?
- Does the service accept requests only from authorized gateway identities?
- Does the context carry integrity protection or sit inside a verified token?
- Do claims match the right audience/issuer/scope?
- Does the API verify the user–tenant–object relationship against an authoritative source?
- Are headers prevented from leaking into logs or being forwarded to vendors inadvertently?

## 12. Architectural Principles for Protecting Trust Boundaries

### 12.1. Least privilege

Each actor/service holds only the permissions needed for its task, bounded in scope and duration. A report export worker only needs to read approved datasets, create files under the matching tenant prefix, and update job status; it does not need admin privileges across the entire database or bucket.

### 12.2. Complete mediation

Every access to a resource must be checked against policy, not only once initially or in the UI. Checks must cover APIs, batch jobs, queues, caches, download URLs, admin paths, and retries/replays as relevant.

### 12.3. Defense in depth

Use complementary control layers: identity, network segmentation, authorization, encryption, validation, quotas, logging, backups, and response. Each layer has its own purpose; never use the presence of one layer to declare another unnecessary.

### 12.4. Fail securely

If identity or authorization for sensitive data cannot be verified, the system must deny or restrict per policy. If a degraded mode is required, it must be **pre-designed, narrowly scoped, and tested**, never an accidental fallback.

### 12.5. Minimize trust

Minimize the number of trusted components, their privileges, transferred data, and credential lifetimes. The more privileges a service holds, the further its compromise can spread to other assets.

### 12.6. Explicit trust establishment

Never infer trust from IP addresses, subnets, DNS names, or running inside a cluster. Use managed identities, peer verification, audience/scope binding, and action/resource authorization.

### 12.7. Assume breach and limit blast radius

Design assuming a credential or workload may be compromised. Segmentation, short-lived credentials, restricted service accounts, egress controls, quotas, and auditing help limit spread and improve detection.

## 13. Zero Trust and Trust Boundaries

### 13.1. Zero Trust in this context

Zero Trust is an approach that does not grant trust solely based on network location or prior access. Access decisions rely on **identity, device/workload context, resource, action, policy, and risk signals** matching the organization’s architecture.

It does not mean “trust no one” or re-verify every byte through one central service. It requires **explicitly establishing trust and evaluating it contextually**, while reducing privileges and limiting blast radius.

### 13.2. Typical components

- Identity provider and workload identity.
- Policy engine/PDP.
- PEPs at gateways, services, endpoints, or data layers.
- Device posture/context where applicable.
- Telemetry, auditing, and threat/risk signals.
- Resource inventory and classification.
- Session/token lifecycle, revocation, and re-evaluation.

### 13.3. Pitfalls when implementing Zero Trust

- Buying a gateway and calling it Zero Trust.
- Enforcing mTLS without checking application authorization.
- Trusting all requests from private subnets.
- Issuing tokens with overly broad audiences/scopes and long lifetimes.
- Letting a PDP outage cause the API to allow everything.
- Lacking inventory so policies miss shadow services.
- Failing to test direct paths or bypasses.
- Failing to measure false denies or availability during policy rollouts.

Zero Trust requires **control objectives and evidence**, not just an architectural label.

## 14. Segmentation and Isolation

### 14.1. Network segmentation

Partition networks by zone and restrict traffic between them using subnets, security groups, network policies, firewalls, private endpoints, and egress rules.

Segmentation must be checked across:
- East-west traffic between services.
- Ingress/egress, DNS, and service discovery.
- Admin/management paths.
- Backups/replication.
- Failover and disaster recovery.
- Direct IPs/ports or gateway bypasses.

### 14.2. Identity segmentation

Separate service accounts, roles, namespaces, client certificates, API scopes, and secrets. Do not share one credential across workloads when the blast radius is unacceptable.

### 14.3. Tenant/data isolation

Tenant boundaries must be enforced across all data paths: SQL, ORM, cache, queue, object storage, search, analytics, exports, logs, and backups. Use tenant-scoped identifiers/policy checks, row-level security or schema separation where suitable, bucket/prefix policies, per-tenant keys, tenant-scoped cache keys, separate indexes, and negative cross-tenant tests.

Do not treat `tenantId` in a JWT as sufficient if the backend does not verify relationships against actual objects.

### 14.4. Isolation is more than configuration

A firewall policy existing does not prove it is attached to every network interface; a Kubernetes NetworkPolicy has no effect if the CNI or namespace behavior does not enforce it; a database RLS policy does not protect queries executed as a superuser. Verify **effective state and bypass paths**.

## 15. API Gateway and Boundary Enforcement

An API gateway can handle TLS termination, authentication, rate limiting, schema validation, routing, logging, and certain authorization checks. However, a gateway usually **does not understand full business relationships** among users, classes, and learner records.

### 15.1. What gateways do well

- Standardizing ingress and edge policies.
- Verifying tokens/certificates at the appropriate tier.
- Constraining request sizes, rates, and protocols.
- Blocking unnecessary routes.
- Recording request IDs and telemetry.
- Forwarding protected context.

### 15.2. What services must still protect

- Permissions on objects, tenants, and business state.
- Internal, batch, and direct endpoint paths.
- Queues and workers.
- Idempotency, replay, and workflow state.
- Data minimization and field filtering.
- Database and storage permissions.
- Authorization changes over time or account state.

If a gateway injects role headers while the backend trusts any header from the internal network, an attacker can call the backend directly or spoof headers through a misconfiguration. **Boundary enforcement must occur where data is accessed**, not only where requests enter.

## 16. Queues, Event-Driven Architecture, and Asynchronous Trust

Queues create a distinct trust boundary because **producers and consumers do not necessarily run at the same time, with the same privileges, or on the same version**.

### 16.1. Specific risks

- Forged messages from unauthorized producers.
- Tampered payloads or incompatible schemas.
- Stale messages replayed after an actor’s permissions were revoked.
- Duplicate messages causing repeated side effects.
- Queue flooding or poison messages.
- DLQs retaining PII/secrets longer than policy allows.
- Consumers holding broader privileges than required.
- Lost correlation across request, actor, job, and generated file.
- Producers forwarding self-asserted client `tenantId`/roles.

### 16.2. Controls

- Producer/consumer identities and queue ACLs.
- Schema/version validation, size limits, and content constraints.
- Never trusting roles/tenants/actions in payloads without a verified source.
- Consumers checking authorization at processing time or validating scoped, time-bounded delegated authorization artifacts.
- Idempotency keys, replay protection, and bounded retries.
- DLQ access/retention, payload minimization, and encryption.
- Job ownership, correlation IDs, and audit trails.
- Constrained worker roles; separating read and write permissions.
- Testing forged, duplicate, stale, oversized, malformed, and wrong-tenant messages.

### 16.3. Timing of authorization checks

An instructor may have permission to create an export at request time, yet have that permission revoked before the worker runs. The architecture must define when authorization is checked, how long delegated scopes live, whether queued jobs are canceled on privilege change, and whether generated files remain downloadable after revocation. Rules must be explicit, owned, and tested.

## 17. Cloud Shared Responsibility and Boundaries

### 17.1. Cloud provider and customer

In the cloud, the provider manages certain infrastructure layers while the customer is responsible for configuration, identity, data, workloads, and other controls depending on the service. The exact boundary depends on **IaaS/PaaS/SaaS, managed services, contracts, and architecture**.

Never say “we’re in the cloud so the provider protects everything.” Build a responsibility matrix covering physical facilities/hardware/hypervisors, cloud control planes and tenant IAM, networks/security groups, managed databases, application code/API authorization, secrets/keys/certificates, backups/retention, logging/incident response, and vendor integrations.

### 17.2. Cross-account and federation

When a CI runner or workload in account A assumes a role in account B, the trust policy must constrain principal/source account, workload identity, audience/subject conditions, actions/resources, duration, session context, and audit/revocation paths. Never use wildcard principals or broad admin roles just to speed up deployments. Test that a similar workload with the **wrong identity** is denied.

## 18. Supply-Chain and Build Trust Boundaries

### 18.1. Source code is not the runtime artifact

~~~mermaid
flowchart LR
    DEV["Developer workstation"] --> SC["Source control"]
    SC --> CI["CI runner"]
    CI --> DEP["Dependencies / package registry"]
    CI --> BUILD["Build artifact"]
    BUILD --> SIGN["Signing service"]
    SIGN --> REG["Artifact registry"]
    REG --> CD["Deployment controller"]
    CD --> RUN["Production workload"]
~~~

Each step is a trust boundary: developer identity/source approval; source repository/CI runner; CI runner/dependency registry; build output/signer; signed artifact/registry; registry/deployment controller; deployment controller/runtime.

### 18.2. Controls/evidence

- Branch protection, reviews, and protected environments.
- CI runner isolation, ephemeral workers, and secret scoping.
- Dependency pinning, provenance, SBOMs, and vulnerability checks.
- Artifact digests/signatures and pre-deploy verification.
- Signer identity and key custody.
- Deployment approvals and immutable release mappings.
- Runtime attestation or drift detection where appropriate.
- Auditing and incident response if the pipeline is compromised.

A validly signed artifact **does not automatically prove the code is non-malicious**; it only verifies the signer/content under the trust model. Assurance must link source, build, artifact, and deployment.

## 19. Trust Boundaries in Data Protection and Privacy

### 19.1. Data changes sensitivity levels

When data flows from an event stream to analytics, or from learner records to dashboards, it may gain re-identification links, increased inference risk, broader recipients, new purposes, vendor copies, or extended retention.

Data boundaries require policies for **purpose, classification, minimization, recipients, retention, and deletion**. Serving an API over HTTPS does not prove those conditions are satisfied.

### 19.2. Privacy harm and trust boundaries

A counselor holding a valid account who views predictive labels of learners outside their assignment can still cause privacy harm. This is an example of **valid identity but invalid authorization/purpose**. Tests must verify actor, action, object, tenant, purpose, and workflow—not merely 200/403 status codes.

### 19.3. Evidence for data crossings

- Data maps and classifications.
- Source/recipient identities and owners.
- Contracts and data-sharing approvals.
- Payload/schema allowlists.
- Authorization and negative tests.
- Retention, deletion, and downstream acknowledgments.
- Logs recording actor/action/purpose without excess data.
- Privacy impact/risk reviews and findings.

## 20. From Trust Boundaries to Security Requirements

### 20.1. Good requirements must be specific

A requirement like “all internal traffic must be secure” is hard to test. Write instead:

- Only service identities in approved namespaces may call the export endpoint.
- The API verifies that the actor has permissions on the learner record within the matching tenant.
- The worker does not trust tenant/role fields asserted in client payloads.
- The queue accepts messages only from authorized producers with supported schema versions.
- Object storage is private; only properly scoped workers/services read/write assigned prefixes.
- Admins modifying trust policies require MFA/JIT/approval/audit per baseline.
- When the policy service is unavailable, sensitive data exports do not fail-open automatically.
- All boundary crossings log sufficient traceability without recording unnecessary secrets or PII.

### 20.2. Risk-to-requirement mapping

| Risk | Requirement | Control owner | Verification |
|---|---|---|---|
| Client modifies `tenantId` | Tenant derived from verified identity and object relationship checked | Backend | Cross-tenant negative tests |
| Direct API bypasses gateway | Backend accepts only trusted ingress/service identity or enforces own policy | Platform/App | Direct-path network/auth tests |
| Forged queue message | Only authorized producer identities may publish | Queue owner | Unauthorized producer test |
| Overly broad worker privilege | Worker holds permissions only for needed datasets/prefixes | Platform/Data | IAM effective permissions, negative access |
| Cross-tenant cache | Tenant scope is mandatory in cache keys/policies | Backend | Cache collision tests |
| Vendor receives excess data | Payload includes only approved fields with documented purpose | Data/Vendor owner | Contract/schema/runtime payload tests |
| Admin trust drift | Trust/config changes are reviewed and audited | Cloud/Security | Change logs, policy diffs, access reviews |
| Build artifact tampered | Deployments accept only artifacts with valid provenance/signature | DevSecOps | Signature/provenance verification |
| Authorization dependency fails open | Explicit degraded-mode rules deny sensitive actions | App owner | Dependency failure tests |
| Non-traceable logs | Security events capture actor/resource/action/correlation | SecOps | Synthetic event and log integrity tests |

## 21. Testing Trust Boundaries

### 21.1. Testing each crossing

For each boundary, test at least:

1. **Expected valid path:** valid actor/service performs an authorized action.
2. **Wrong identity:** forged, expired, wrong-audience identity or untrusted certificate.
3. **Wrong authorization:** valid identity with wrong role, tenant, object, or action.
4. **Tampered input:** altered headers, paths, bodies, queue payloads, or file metadata.
5. **Replay/duplicate/stale:** old or repeated messages/requests.
6. **Bypass:** calling services directly, alternate ports, legacy paths, caches, or storage.
7. **Dependency failure:** PDP, identity provider, queue, CA, database, or logging unavailable.
8. **Resource abuse:** oversized payloads, bursts, recursion, or retry storms.
9. **Auditability:** allow/deny logs/traces without leaking secrets.
10. **Recovery:** policies remain accurate after rotation/revocation/rollback.

### 21.2. Illustrative test matrix

| Test ID | Boundary | Scenario | Expected result |
|---|---|---|---|
| TB-T01 | Client → API | Client modifies `learnerId` | Server verifies object permissions, no data leak |
| TB-T02 | Client → API | Token has wrong issuer/audience or is expired | Request denied |
| TB-T03 | Gateway → API | Direct backend call from unapproved network | Blocked |
| TB-T04 | Gateway → API | Client forges `X-Role` header | Backend ignores forged header |
| TB-T05 | API → DB | Query without tenant scope | Does not access other tenant records |
| TB-T06 | API → Queue | Unauthorized producer publishes | Queue rejects |
| TB-T07 | Queue → Worker | Malformed/oversized schema message | Quarantined/rejected, no side effects |
| TB-T08 | Queue → Worker | Duplicate/replayed message | Idempotency/replay policy enforced |
| TB-T09 | Worker → Storage | Worker accesses another tenant’s prefix | Denied |
| TB-T10 | Tenant A → B | Cache key collision | Does not return cross-tenant data |
| TB-T11 | App → Vendor | Payload contains fields outside allowlist | Blocked or omitted |
| TB-T12 | Admin → Control plane | Underprivileged admin modifies policy | Denied and audited |
| TB-T13 | Build → Deploy | Artifact has invalid signature/provenance | Deployment rejected |
| TB-T14 | PDP failure | Authorization service unavailable | Degraded/denied per policy, never default allow |
| TB-T15 | Logging boundary | Synthetic denied action | Logs accurate actor/resource/correlation |
| TB-T16 | Bypass path | Calling internal port bypassing gateway | Does not bypass policy |
| TB-T17 | Service identity | Certificate from valid CA but wrong service identity | Denied |
| TB-T18 | Storage URL | Reusing signed URL after TTL/permission change | Behaves per policy |
| TB-T19 | Rate/resource | Queue/request flood | Quotas/backpressure protect service |
| TB-T20 | Secrets | Out-of-scope workload reads secret | Denied, alerted per risk |
| TB-T21 | Backup/restore | Restore data into lower trust zone | No data exposure, policies preserved |
| TB-T22 | Control plane | Out-of-scope deployment account alters network policy | Denied/approval/audited |
| TB-T23 | Vendor callback | Forged or replayed callback | Verify sender, signature, timestamp/idempotency |
| TB-T24 | Session lifecycle | User revoked while old session remains active | Revocation policy enforced |
| TB-T25 | Incident recovery | Rotate credentials post-compromise | Old credentials hold no access per policy |

### 21.3. Checking side effects

An API returning HTTP 403 is not automatically safe if the request already enqueued a job, wrote an object, or emitted an event before rejecting. Tests must confirm **no unauthorized side effects** in databases, queues, object storage, caches, vendors, or logs.

### 21.4. Do not test only the happy path

An architecture diagram may show all requests passing through the gateway, while in practice internal ports, debug endpoints, worker callbacks, scheduled jobs, or direct database paths exist. Perform discovery and test paths **outside the standard flow**.

## 22. Assurance Evidence for Trust Boundaries

### 22.1. Claim–Argument–Evidence

**Sample claim:**

> Within the defined production scope of the Learning Platform, all critical crossings across clients, gateway, Java services, database, queue, worker, and storage enforce identity/authorization, validation, and isolation per policy; key bypass paths were tested during the period.

**Argument:**

1. Inventory/DFDs identify actors, services, stores, trust zones, and flows.
2. Each boundary has an owner, assumptions, and requirements.
3. PEPs enforce policy based on verified identity/context.
4. Network/data isolation and least privilege restrict lateral movement.
5. Inputs/messages/data are validated, protected, and handled per lifecycle.
6. Positive/negative tests cover wrong identity, wrong privilege, tampering, replay, bypass, and dependency failure.
7. Monitoring/logging provide detection and investigation capability.
8. Findings are remediated/retested or residual risks are decided by proper authority.

**Evidence:**

- Versioned DFDs, boundary register, asset/service inventory.
- Trust assumptions, threat model, risk register, and architecture decisions.
- IAM/role/policy/network/storage configurations.
- Token/certificate/service identity settings.
- API/DB/queue/storage authorization tests.
- Direct-path/bypass/negative tests and side-effect checks.
- CI/CD provenance/signatures and deployment records.
- Logs/telemetry health, alert tests, incident records.
- Change/review/approvals, findings, remediation, retests.
- Assessor report detailing scope, period, population, exclusions, and limitations.

### 22.2. Three tiers of effectiveness

| Tier | Question | Evidence | What it does not prove |
|---|---|---|---|
| **Design effectiveness** | Do boundaries, threats, requirements, and controls fit the risk? | DFD, threat model, policies, architecture review | Does not prove configured/deployed |
| **Implementation effectiveness** | Does enforcement exist across all required paths? | Config, code, IAM, network policies, tests | Does not prove stable operation across the period |
| **Operating effectiveness** | Are controls reviewed/monitored and drift/incidents handled? | Access reviews, change logs, alert tests, retests | Does not cover out-of-scope components |

An approved architecture diagram is design evidence; it does not prove network policies are attached to every pod or that every endpoint enforces authorization.

### 22.3. Evidence metadata

Each artifact should record:
- Evidence ID and links to boundary/risk/control/requirement.
- System, environment, region, tenant, service/build/version.
- Tested actor identity, resource, action, and data flow.
- Method/tool/version, fixtures, expected/actual results, timestamps.
- Population/sample and sampling methodology.
- Config/policy version and source of truth.
- Owner, collector, reviewer, approval.
- Logs/screenshots/query outputs sanitized of sensitive data.
- Limitations, exclusions, errors/coverage, and findings/retests.
- Retention/access policy for evidence.

Evidence can contain tokens, PII, network topology, secrets, or sensitive system details; apply **data minimization and access controls** to the evidence repository itself.

## 23. Sample Boundary Register and Assurance YAML

~~~yaml
boundary_id: TB-LEARNING-API-QUEUE-01
name: "Java API to export queue"
system: "Learning Platform"
from_component: "learning-api"
to_component: "export-queue"
trust_change:
  - "Synchronous user request becomes asynchronous job"
  - "API process identity becomes worker execution identity"
assets:
  data:
    - "export-request-metadata"
    - "learner-record-reference"
  identities:
    - "authenticated-user"
    - "learning-api-workload"
    - "report-worker-workload"
assumptions:
  - "Only the approved API workload can publish"
  - "Queue payload is untrusted until schema and authority checks pass"
  - "Worker permissions are narrower than database administration"
risks:
  - "Forged or replayed job message"
  - "Cross-tenant export"
  - "Stale user authorization"
requirements:
  - id: TB-REQ-01
    statement: "Only approved producer identity can publish"
  - id: TB-REQ-02
    statement: "Worker validates schema, tenant and job scope"
  - id: TB-REQ-03
    statement: "Unauthorized or duplicate jobs create no unauthorized side effects"
controls:
  - id: TB-CTRL-01
    owner: "Platform Messaging"
    mechanism: "Queue ACL and workload identity"
  - id: TB-CTRL-02
    owner: "Learning Backend"
    mechanism: "Job authorization and idempotency"
  - id: TB-CTRL-03
    owner: "Report Worker"
    mechanism: "Scoped storage/database permissions"
tests:
  - "Unauthorized producer denied"
  - "Malformed and oversized message rejected"
  - "Replay/duplicate job has bounded side effects"
  - "Cross-tenant job cannot read or write data"
evidence:
  period: "Populate actual assessment period"
  status: "Pending validation"
  sources:
    - "Queue IAM policy and producer identity"
    - "Worker runtime role and configuration"
    - "Negative tests and database/storage side-effect checks"
    - "Audit logs and alert health"
limitations:
  - "Do not claim other queues are covered without inventory reconciliation"
review_triggers:
  - "Producer or consumer identity changes"
  - "Queue schema or permission changes"
  - "New tenant data or export destination"
  - "Incident, replay finding or control failure"
~~~

This template is a **learning artifact**. Replace placeholders with real IDs, owners, configs, test reports, and evidence before using it in an assurance program.

## 24. Java: Enforcing Trust Boundaries in the API

### 24.1. Never trust client-supplied `tenantId` or role

~~~java
// Anti-pattern: client self-asserts tenantId and role.
@GetMapping("/learners/{learnerId}")
public Learner getLearner(
        @PathVariable long learnerId,
        @RequestHeader("X-Tenant-Id") String tenantId,
        @RequestHeader("X-Role") String role) {
    return learnerRepository.findByTenantAndId(tenantId, learnerId);
}
~~~

If the backend trusts client-controlled headers, an actor can tamper with tenant or role. A gateway will not save you if a direct service path exists or the gateway fails to overwrite the headers.

### 24.2. Server-side policy check sketch

~~~java
@GetMapping("/learners/{learnerId}")
public LearnerView getLearner(
        @PathVariable long learnerId,
        @AuthenticationPrincipal AuthenticatedPrincipal principal) {

    var learner = learnerRepository.findById(learnerId)
            .orElseThrow(NotFoundException::new);

    // Principal is built after server-side authentication.
    // Permissions must be checked against the actual object and tenant.
    if (!learnerAccessPolicy.canRead(principal, learner)) {
        throw new AccessDeniedException("Not permitted");
    }

    return learnerMapper.toRestrictedView(learner);
}
~~~

This snippet is illustrative. Production code must handle object enumeration, transaction/race conditions, field-level minimization, tenant context, error behavior, and logging. Querying scoped by principal upfront can also reduce the risk of loading unauthorized objects before checking.

### 24.3. Negative and side-effect tests

~~~java
@Test
void learnerFromAnotherTenantIsNotReturned() {
    var actor = fixtures.teacherFromTenantA();
    var learner = fixtures.learnerFromTenantB();

    assertThrows(AccessDeniedException.class,
        () -> learnerController.getLearner(
            learner.id(), actor));

    verifyNoInteractions(learnerExportService);
}

@Test
void clientSuppliedRoleDoesNotGrantAccess() {
    var learner = fixtures.restrictedLearner();
    var actor = fixtures.basicLearnerPrincipal();

    assertThrows(AccessDeniedException.class,
        () -> learnerController.getLearner(
            learner.id(), actor));
}
~~~

Fixture and controller names are examples. Full tests must verify HTTP behavior, response bodies, database queries, caches, logs, queues, and export/storage side effects.

## 25. Case Study: Trust Boundaries in Gradebook Export

### 25.1. Context

A learning platform includes browsers/mobile, ingress/WAF/API gateway, Java Learning API, a shared multi-tenant database, an export queue, a report worker, private object storage, and an analytics vendor receiving aggregated data.

Business requirements: instructors may export gradebooks only for assigned classes; learners may view only their own records; export files may be downloaded only by authorized actors within a bounded lifetime.

### 25.2. Trust boundaries

| ID | Crossing | Dangerous assumption if over-trusted |
|---|---|---|
| TB-1 | Browser → ingress | UI validation guarantees valid client input |
| TB-2 | Gateway → API | Requests via gateway are authorized for all objects |
| TB-3 | API → DB | `tenantId` from request can be used directly in queries |
| TB-4 | API → queue | Messages sent by API remain authorized when worker runs |
| TB-5 | Queue → worker | Payload role/tenant is truth and never replayed |
| TB-6 | Worker → storage | A worker with write rights can read all files |
| TB-7 | API → vendor | HTTPS means data is shared properly for the right purpose |
| TB-8 | Admin → control plane | Admin accounts can edit policies without extra controls |

### 25.3. Threat scenarios

- **BOLA/IDOR:** an instructor modifies `classId` to read another class.
- **Header spoofing:** client sends `X-Tenant-Id` of another tenant.
- **Queue replay:** a valid job is replayed repeatedly, generating multiple files.
- **Stale authorization:** an instructor is removed from a class after creating a job but before the worker executes.
- **Storage leakage:** predictable object keys or public bucket policy.
- **Signed URL reuse:** a download URL remains usable after permissions are revoked, beyond TTL policy.
- **Vendor over-sharing:** API sends emails/notes beyond the approved dataset.
- **Admin misuse:** modifying trust/network policies to open a direct path.

### 25.4. Controls and verification

| Control | Implementation | Test |
|---|---|---|
| Client input untrusted | Server derives identity/tenant from authenticated principal | Forged headers/path/body tests |
| Object authorization | Verify user–class–learner relationship server-side | Cross-tenant/object negative tests |
| Gateway boundary | Direct API paths blocked or protected by separate policy | Direct-path tests |
| Queue integrity | Producer ACL, schema validation, idempotency | Forged/replay/duplicate/malformed tests |
| Worker least privilege | Role restricted to dataset and storage prefix | IAM effective access tests |
| Fresh authorization | Re-check or TTL-bound delegated scope | Revoke-between-request-and-execution tests |
| Private storage | Block public access, scoped object permissions | Anonymous/cross-tenant download tests |
| Signed URL lifecycle | TTL, scope, binding/revocation design | Expiry/reuse/permission-change tests |
| Vendor minimization | DTO/schema allowlist and purpose review | Payload inspection |
| Admin governance | MFA/JIT/approval/audit and separation | Unauthorized change tests |

### 25.5. Assurance conclusion

A report might state:

> Within the inventoried and tested production scope of the API, queue, worker, and object storage during the period, export paths require server-side object/tenant authorization, producer identity, and storage isolation. Negative tests verified that cross-tenant, forged-producer, and duplicate-job cases create no unauthorized side effects. The legacy batch export flow lacks runtime evidence and is therefore excluded from this claim.

Never write “the entire platform is immune to cross-tenant access” without testing search indexes, caches, reporting jobs, admin tools, and vendor exports.

## 26. Findings, Remediation, and Residual Risk

### 26.1. Classification

| Status | Example | Action |
|---|---|---|
| **Control failure** | Worker reads another tenant’s object | Contain, fix, retest |
| **Evidence gap** | Unknown whether a direct API path exists | Discover, test, bound claim |
| **Design gap** | Queue job lacks rules when actor is revoked | Redesign policy/workflow |
| **Implementation gap** | Policy exists but cache path omits tenant check | Fix code/config, regression tests |
| **Operating failure** | Network policy drifted after deployment | Restore baseline, monitor, review |
| **Ownership gap** | Nobody owns the trust store | Assign owner, inventory, and review |
| **Exception** | Legacy consumer does not yet support mTLS | Scope/time limit, compensating controls, approval |

### 26.2. Example finding

**Finding:** the API checks tenant in the controller, yet the report worker reads the job payload and uses an unverified `tenantId` to query the database.

**Evidence:** crafted job payload, queue identity, worker trace, SQL query, records accessed in fixtures, and side effects.

**Impact:** a producer or actor can trigger cross-tenant data exports through the worker.

**Remediation:** verify producer identity; bind jobs to approved export records; have the worker validate schema/tenant/scope and re-check policy; narrow DB roles; test direct/forged/replay/stale messages.

**Retest:** verify the entire chain: request, queue, worker, DB, file, and signed URL. A merged PR is insufficient; require build/deploy evidence and runtime tests in scope.

### 26.3. Residual risk

A residual risk record should specify the boundary, asset, data, and actor; threat/harm, likelihood, impact, and uncertainty; existing controls, evidence, and limitations; options; authorized approver and duration; compensating controls, monitoring, review triggers, and remediation plan.

Risk acceptance does not turn a failed test into a pass, remove mandatory obligations, or substitute for evidence of operating controls.

## 27. Continuous Assurance and Change Governance

### 27.1. Changes that trigger review

- Adding an API, service, queue, database, cache, or storage.
- Creating a new tenant, role, service identity, or trust anchor.
- Changing token audience, mTLS, gateway, network policy, or authorization logic.
- Changing schemas, events, data classifications, vendors, or data purposes.
- Changing deployments, CI/CD runners, signers, or artifact registries.
- Changing cloud accounts, IAM, secret stores, regions, or backup paths.
- Adding admin/debug routes or break-glass mechanisms.
- An incident, penetration test finding, privacy complaint, or control drift.
- Changing PDPs/identity providers, policy engines, logging, or monitoring.

### 27.2. Embedding assurance into the SDLC

| Phase | Activities | Evidence |
|---|---|---|
| Discovery | Assets, actors, purpose, criticality, trust assumptions | Context/risk record |
| Architecture | DFDs, zones, boundary register, threat modeling | Versioned diagrams, design decisions |
| Development | Input validation, identity, authz, safe data flows | Code reviews, unit/integration tests |
| CI | SAST/DAST/API/contract tests, policy checks | Pipeline outputs, build mappings |
| Release | Change reviews, approvals, config validation | Release records, deployment evidence |
| Operations | Runtime probes, access reviews, drift/alerts | Logs, telemetry, config snapshots |
| Incident | Containment, scope, impact, recovery | Incident records, retests |
| Periodic assessment | Evidence quality, sample coverage, findings | Assurance report |
| Decommission | Revoke identities, remove paths/secrets, handle data | Exit evidence, inventory updates |

### 27.3. Checking evidence-collection health

A dashboard showing zero alerts may mean the sensor/collector has stopped running. Run synthetic tests for allow/deny and boundary crossings; health checks for logs, probes, policy engines, and event collectors; reconcile inventoried endpoints/services against tested ones; alert when policies/configs/versions change without corresponding test coverage; inspect false negatives, data loss, and clock skew; track script provenance/versions and protect the evidence repository.

## 28. Metrics for Trust Boundary Assurance

| Metric | Meaning | Limitation |
|---|---|---|
| % critical systems with reviewed DFD and boundary register | Architectural coverage | DFDs may be stale or miss flows |
| % boundary crossings with owners/requirements/controls | Accountability | Records alone do not prove enforcement |
| % services with verified identity and least privilege | Identity governance | Config may not reflect effective state |
| % APIs with object/tenant negative tests | Authorization coverage | Testing one API does not cover all data paths |
| Number of direct/bypass paths detected | Visibility and segmentation | Low numbers may reflect weak discovery |
| % queues with producer/consumer controls and replay tests | Event trust | Does not measure all failure modes |
| % secrets/identities with owners and rotation evidence | Credential hygiene | Ownership does not prove keys haven't leaked |
| % production changes with security review | Change governance | Out-of-pipeline changes can be missed |
| Number of overdue trust boundary findings | Risk debt | Severity/impact must be distinguished |
| % remediations with runtime retests | Fix quality | Ticket Done does not replace verification |
| % evidence collectors health-checked | Monitoring reliability | Healthy collector does not guarantee source completeness |
| Number of tenant/data isolation failures | Disclosure risk indicator | Requires scope/sample context |
| % vendor crossings with data/security evidence | Third-party assurance | Contracts do not replace runtime controls |
| Time to detect and contain lateral movement | Detection/containment | Depends on telemetry coverage |

Avoid stating “100% boundaries secured” without disclosing denominators, scope, period, uninventoried boundaries, and untested controls.

## 29. Common Mistakes

**“A trust boundary is a firewall.”** A firewall is just one type of boundary/control; identity, tenant, data, process, control plane, and vendors also create boundaries.

**“Inside the VPC is trusted.”** Network location does not prove identity or authority. Internal workloads can still be compromised.

**“Logged-in users can view any record.”** Authentication does not replace object/tenant/action authorization.

**“The API gateway handles all security.”** Services, workers, DBs, storage, and direct paths still need enforcement.

**“mTLS is enough; no authorization needed.”** A valid certificate authenticates a peer under the trust model; it does not decide data permissions.

**“Queue messages sent by a service can have their payloads trusted.”** Messages can be tampered with, replayed, duplicated, or stale; consumers must verify.

**“An HTTP 403 means no side effects.”** Jobs, files, or events may have been created before denying; check the full path.

**“A private subnet ensures the database cannot be accessed cross-tenant.”** Tenant isolation is a policy at the data layer and across all copies, not just the network.

**“Data only needs validation on the frontend.”** Clients are user-controlled; the server must revalidate.

**“The cloud provider protects the entire stack.”** Shared responsibility depends on services and configuration; customers retain many obligations.

**“A signed artifact means the code is secure.”** Signatures do not replace code reviews, dependency checks, provenance, or deployment controls.

**“Zero Trust just means deploying a gateway.”** Requires identity, policy, enforcement, resource context, monitoring, and bypass testing.

**“An approved DFD means runtime matches the diagram.”** Must reconcile discovery, configs, logs, deployments, and tests.

**“Fail-open is just a way to increase availability.”** It can permit sensitive access without verification; degraded modes must be defined and tested.

**“No alerts means no bypasses.”** Collectors may lack scope or have stopped running.

**“Missing evidence guarantees the control failed.”** It is an evidence gap, though you still cannot conclude pass.

**“Risk acceptance turns a finding into a pass.”** Acceptance is a governance decision, not a technical fact.

## 30. Hands-On Exercises

### Exercise A — Mapping trust boundaries

Draw a DFD for a platform with a browser, API gateway, Java API, Redis cache, PostgreSQL, queue, report worker, object storage, and analytics vendor. Mark all trust zones, boundary crossings, identities, and data crossing each boundary. Record an owner and at least one assumption per crossing.

### Exercise B — Distinguishing identity and authorization

A validly logged-in learner edits `learnerId` in the URL and reads someone else’s profile. Identify which boundary failed, applicable STRIDE threats, and required requirements and negative tests. Distinguish authentication, authorization, and tenant isolation failures.

### Exercise C — Queue replay and stale authorization

An instructor creates an export job while assigned to a class. Before the worker runs, their permission is revoked; a duplicate message is also delivered.

Design time-of-execution authorization rules, idempotency, replay protection, job expiry, file access, and auditing. Write expected/actual and side-effect tests.

### Exercise D — Direct-path bypass

The gateway verifies OAuth tokens, yet the Java service has an internal port reachable from a broad subnet. A compromised workload calls that port directly.

Identify flawed trust assumptions, network/identity controls, direct-path tests, owners, and required evidence. Describe how to check admin/debug/legacy endpoints too.

### Exercise E — Cloud cross-account trust

A CI runner in account A assumes a production deploy role in account B. The trust policy uses a wildcard principal and an admin role. Propose constraints on identity, audience/subject, actions/resources, session duration, approvals, audit, and negative tests.

### Exercise F — Data classification boundary

An event stream containing `learnerId`, `courseId`, and `timestamp` is sent to analytics. Engineering calls it “technical metadata.”

Analyze linkability/inference risks, classification, purpose, minimization, recipients, and retention. Propose payload tests and evidence for the vendor boundary.

### Exercise G — Supply chain

A developer can edit the build script; the CI runner can fetch production secrets; the artifact registry allows tag overwrites; the deploy controller does not verify digests/signatures.

Draw the trust chain, STRIDE threats, controls, and tests. Write a clearly scoped CAE claim. Distinguish signature validity from source/build provenance.

### Exercise H — Fail-open

The authorization PDP goes down during peak load. The API currently falls back to allowing all requests to preserve uptime.

Evaluate impact by data/function; propose a degraded mode, scoped/TTL-bound policy decision caching, break-glass, and dependency-failure tests. Identify who holds authority to accept residual risk.

### Exercise I — Assurance report

Suppose the inventory has 50 services: 45 have DFDs, 40 have identity policies, 32 have tenant negative tests, 5 have unreviewed direct paths, and one zone’s logging collector stopped for 2 days.

Classify design/implementation/operating evidence, control failures, and evidence gaps. Write an accurately scoped claim, prioritize remediation, and list missing evidence.

### Exercise J — Comprehensive case review

A gradebook export API uses mTLS across `report-worker`, queue, and object storage. Tests reveal the client certificate is from a valid CA, yet the worker can read another tenant’s objects; signed URLs remain valid after a user’s access is revoked.

Identify:
- Identity, authorization, queue, storage, and user download boundaries.
- Threats/harms and impact levels.
- Controls across producer, consumer, DB, storage, URL issuance, and download.
- Positive/negative/replay/revoke/bypass tests.
- Evidence needed for retesting and finding closure criteria.
- How to report residual risk if a legacy download path cannot yet be tested.

## 31. Checklist for Designing and Evaluating Trust Boundaries

- [ ] Scope, assets, actors, data classifications, and criticality are defined.
- [ ] DFDs/data flows and versioned architecture context exist.
- [ ] Network, identity, tenant, data, process, control-plane, supply-chain, and vendor boundaries are reviewed.
- [ ] Each boundary has explicit trust assumptions, an owner, and a policy.
- [ ] Trust is never inferred solely from IP, subnet, cluster, or login.
- [ ] Client inputs, headers, message payloads, and file metadata are treated as untrusted until verified.
- [ ] Identity validation is separated from application/object/tenant authorization.
- [ ] Clear PEP/PDP or enforcement points exist where resources are accessed.
- [ ] Least privilege, segmentation, and blast-radius limits are in place.
- [ ] The gateway is not the sole layer; direct/bypass/legacy paths are tested.
- [ ] Databases, caches, queues, workers, storage, and exports preserve tenant/data scope.
- [ ] Messages enforce schemas, producer identities, replay/idempotency, and stale-authority rules.
- [ ] Cloud shared responsibility and cross-account trust are documented.
- [ ] Build/source/dependency/artifact/signing/deploy boundaries are controlled.
- [ ] Vendor crossings have documented purpose, data minimization, contracts, and evidence.
- [ ] Fail-open/degraded modes are decided upfront and tested.
- [ ] Logging/monitoring enforce integrity, health checks, and avoid logging excess secrets/PII.
- [ ] Threat modeling covers STRIDE alongside harm/business/privacy scenarios.
- [ ] Requirements specify expected behavior, control owner, and test method.
- [ ] Positive/negative, tampering, replay, bypass, failure, and side-effect tests exist.
- [ ] Tests map to builds, configs, environments, tenants, and timestamps.
- [ ] Claim–Argument–Evidence cases exist for critical objectives.
- [ ] Design, implementation, and operating effectiveness are distinguished.
- [ ] Evidence records provenance, completeness, freshness, reliability, and limitations.
- [ ] Findings include owner, impact, remediation, retests, and residual risk decisions.
- [ ] Changes to services/identities/data/tenants/vendors/control planes trigger reassessment.
- [ ] Reports state clearly which boundaries were verified and which lack evidence.

## 32. Takeaways

- **A trust boundary is where trust assumptions, identity, authority, or control levels change**, not merely a network border.
- Network zones, identities, authorization, tenants, data, processes, cloud control planes, supply chains, and vendors all create boundaries.
- **Authenticated does not mean authorized**; a valid identity still requires authorization for the right action, resource, tenant, and purpose.
- Every crossing needs policies, enforcement points, an owner, validation, monitoring, and evidence.
- DFDs and boundary registers underpin threat modeling, requirements, tests, and assurance, but must be reconciled with runtime.
- STRIDE helps identify threats; supplement it with privacy harms, misuse, insider, supply-chain, and failure modes.
- Gateways, mTLS, private subnets, or Zero Trust labels **do not replace controls at services, data stores, queues, workers, and storage**.
- Queues, caches, exports, backups, and direct paths are frequently overlooked when evaluating boundaries.
- Fail-open/degraded modes must be designed and tested per risk; never allow sensitive data access when verification fails.
- Assurance requires **risk → requirement → control → test/evidence → assessment → finding/remediation → continuous reassessment**, with explicit scope and limitations.
- A secure architecture is proven by **actual runtime behavior and operational evidence**, not solely by diagrams or claims that every component is trusted.
