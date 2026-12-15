# Drawing Trust Boundaries: Modeling Trust Boundaries in Systems

A **trust boundary** is a boundary where assumptions about identity, privileges, level of control, trustworthiness, or protection responsibilities change. When data, requests, identities, or commands cross a boundary, the system must re-verify the relevant assumptions rather than implicitly trusting the sending source.

Trust boundaries can appear between the Internet and an application, a browser and an API, one tenant and another, an application service and a database, a workload and the cloud control plane, a CI runner and a production environment, or an organization and a vendor. A boundary is not merely a firewall or subnet. Two services inside the same VPC can still belong to different security domains because they use different identities, owners, data classes, or administrative privileges.

Drawing trust boundaries helps engineering teams see where data crosses into a different trust zone, where authentication/authorization is needed, where input must be validated, and where a credential or misconfiguration could escalate privileges. A good diagram supports threat modeling, attack surface inventories, architecture reviews, and scoped testing. It documents trust assumptions and controls at each handoff point so others can verify them.

## What Is a Trust Boundary?

A trust boundary is where one component cannot rely on the same level of trust as a component on the other side. When a request crosses a boundary, the receiver must verify source, permissions, integrity, and data according to its own policy.

Examples:

- Browser sends a request to an API: the server must not trust client data merely because the user is authenticated.
- Service A calls Service B: B must verify the service identity and permissions for the specific action.
- Workload calls a cloud API: the cloud control plane must evaluate the workload identity and IAM policy.
- Tenant A submits a file to the system: the worker must not use a tenant ID in the payload as proof of ownership.
- CI pipeline publishes an artifact: production deployment must verify artifact provenance and approval.
- Application sends data to a vendor: destination, purpose, data class, and contract must be verified.

### Distinguishing Boundary, Zone, and Control

| Concept | Meaning | Example |
|---|---|---|
| Trust zone | Group of components sharing similar assumptions and policies | Public edge, application zone, data zone |
| Trust boundary | Boundary between two zones with different trust levels or responsibilities | Browser-to-API, app-to-database |
| Security control | Protection mechanism at or around a boundary | Authentication, authorization, mTLS, firewall |
| Network boundary | Boundary based on routing/segmentation | Public subnet and private subnet |
| Identity boundary | Boundary between principals, tenants, roles, or delegations | User identity and workload identity |
| Administrative boundary | Boundary of administrative privileges and operational accountability | Development account and production account |

A network boundary may coincide with a trust boundary, though not necessarily. Two workloads in the same subnet may not trust one another; two services across different networks may share a trust domain if identities and policies are equivalently controlled. Do not use network placement as sole evidence of trust.

## Why Draw Trust Boundaries?

Diagrams expose assumptions often hidden in code or configuration:

- Who is permitted to send data or commands into a component?
- How does the receiver verify identity and permissions?
- Which data is permitted to cross the boundary?
- Where is input validated?
- Are any tenants, accounts, regions, or environments mixed together?
- Which credentials are forwarded or used on the other side?
- Does the boundary enforce integrity, encryption, replay protection, and auditing?
- If one component is compromised, which boundaries can an attacker traverse next?
- Which data can external vendors or services access?
- Who owns the boundary and who is responsible for resolving findings?

Without clear trust boundaries, teams may mistakenly assume an internal service is always trustworthy, that an API gateway authenticating a request means every service action is authorized, or that a frontend tenant context suffices to isolate data.

## Common Types of Trust Boundaries

### Internet and Public Edge

The boundary between the Internet and systems managed by the organization. Public components may include DNS, CDN, WAF, load balancers, API gateways, and web applications.

Controls to examine:

- TLS and certificate validation.
- DDoS/rate limiting and request size limits.
- WAF/API gateway policies.
- Authentication and session management.
- Input validation and schema enforcement.
- Public endpoint inventory and exposure monitoring.
- Logging and correlation from edge to backend.

A WAF or gateway does not replace authorization inside services. A valid request at the edge may still be unauthorized to access a specific object or tenant.

### Client and Backend

Browsers, mobile apps, desktop clients, or IoT devices lie outside the backend's direct control. Clients can be modified, spoofed, or run outdated versions.

Do not trust:

- User ID, role, tenant ID, or owner ID supplied by the client.
- Hidden fields, button states, or frontend route guards.
- Client timestamps or approval flags.
- Local storage and caches as sources of truth.
- Unverified device attributes.

The backend must verify sessions/tokens, audience, issuer, expiry, actions, and resource scopes. For device trust, evaluate posture using trusted sources and server-side policy.

### Service-to-Service

Two services may run in the same cluster yet have distinct identities, owners, and privileges. Network reachability only shows connectivity is possible, not that the caller is authorized to execute an action.

Controls:

- Workload identities or service certificates.
- mTLS where appropriate.
- Authorization by service principal, action, and resource.
- Narrow scopes and short-lived tokens.
- Schema validation and message integrity.
- Network policies and service mesh policies.
- Auditing by caller/callee and correlation ID.

### Tenant-to-Tenant

The boundary between data and permissions of different customers or organizations. This is a critical boundary in SaaS, multi-tenant databases, object storage, and message processing.

Controls:

- Tenant context derived from verified identity/membership.
- Row-level authorization and tenant-scoped queries.
- Database constraints or row-level security where appropriate.
- Tenant-scoped cache keys, queues, object paths, and idempotency keys.
- Never trusting self-declared tenant IDs from clients or message payloads.
- Testing cross-tenant access using simulated tenants.

### Application and Data Store

Databases, object storage, caches, search indexes, and backups typically store sensitive data. This boundary requires controlling identity, permissions, networking, and data protection together.

Controls:

- Dedicated service identities and least-privilege database roles.
- Encryption in transit and at rest.
- Secret/key management.
- Query authorization and tenant scoping.
- Auditing reads/writes/deletes.
- Backup access controls and retention.
- Network segmentation and private endpoints.

### Workload and Cloud Control Plane

Workloads may use instance profiles, service accounts, managed identities, or OIDC federation to call cloud APIs. This boundary must separate application execution rights from infrastructure administration rights.

Controls:

- IAM roles scoped by workload and resource.
- Trust policies restricting principal, audience, and context.
- Short-lived, revocable credentials.
- No broad administrative permissions attached to service accounts.
- Restricted metadata access.
- Control-plane API auditing.
- Separating production accounts/projects from administrative identities.

### CI/CD and Production

Build pipelines, source repositories, registries, signing services, and production deployments carry different trust levels. An untrusted pull request should not share privileges with a release workflow.

Controls:

- Branch protection and code review.
- Runner isolation and job permissions.
- Narrow OIDC trust conditions.
- Artifact digests, signatures, and provenance.
- Approvals for production environments.
- Registry ACLs and immutable artifact references.
- Deployment admission verification.

### Organization and Vendor

When data leaves the organization, trust boundaries change across ownership, legal terms, identity, retention, and controllability.

Controls:

- Vendor/processor identity and endpoint allowlists.
- Data minimization and classification.
- Encryption and key ownership.
- Contracts, DPAs, and subprocessor reviews.
- Retention/deletion evidence.
- Egress monitoring and audit receipts.
- Procedures to revoke integrations and credentials.

## Components of a Trust Boundary Diagram

A diagram can build on a data flow diagram by adding trust zones, boundaries, identities, data classes, and controls.

### Recommended Elements

- External actors and systems.
- Processes/services/workers.
- Data stores, queues, caches, and file storage.
- Directional data flows with protocols.
- Clearly named trust zones.
- Clearly marked, recognizable trust boundaries.
- Identities/principals on each connection.
- Data classification and purpose.
- Security controls at boundaries.
- Accountable owners or systems.

### Notation Conventions

| Symbol | Meaning |
|---|---|
| Rectangle | Actor, service, or process |
| Cylinder | Database or data store |
| Arrow | Data/request/control flow |
| Grouping box | Trust zone or security domain |
| Labeled divider | Trust boundary |
| Label on flow | Protocol, identity, data class, or action |
| Note next to boundary | Authentication, authorization, validation, encryption, audit |

Keep notation consistent within the module. When using Mermaid, use subgraphs to represent zones and mark boundaries with distinct labels or dividers. Never leave readers guessing which lines represent trust boundaries.

## Workflow for Drawing Trust Boundaries

### 1. Define Objective and Scope

State the question to answer: evaluating an API, a data flow, a workload, a tenant boundary, or an entire system. Define in-scope services, environments, regions, accounts, and data types.

### 2. List Actors and Components

List users, partners, services, workers, gateways, databases, queues, storage, identity providers, admin planes, and external systems. Record owners and roles.

### 3. Classify Trust Zones

Group components by identity, ownership, administrative control, network exposure, data sensitivity, and policy. Do not group purely by subnet if components differ in privileges or accountability.

### 4. Mark Trust Boundaries

Place boundaries wherever changes occur in:

- Identity issuer or principal.
- Tenant/account/organization.
- Network exposure or egress control.
- Data classification or processing purpose.
- Administrative ownership.
- Execution privilege or process isolation.
- External vendor or third-party responsibility.

### 5. Draw Data Flows and Control Flows

Draw directed flows for data, requests, events, credential references, and administrative commands. Record protocols, ports, schemas, identities, and data classes where meaningful.

### 6. Document Controls at Boundaries

For each crossing, identify authentication, authorization, input validation, encryption, integrity, rate limiting, auditing, egress, and data minimization. Clearly mark whether controls live on the sender, receiver, or network layer.

### 7. Verify Against Configuration and Runtime

Cross-check the diagram with API gateways, IAM, firewalls, routes, service meshes, database policies, deployment manifests, queue ACLs, and telemetry. Do not treat a design diagram as runtime evidence.

### 8. Review, Record Owners, and Update

Review with owners on both sides of each boundary. Record assumptions, evidence, gaps, risks, decisions, and verification dates. Update when adding services, vendors, tenants, data flows, or new permissions.

## Case Study: Multi-Tenant Document Processing Platform

A SaaS receives invoices and contracts from customers, runs OCR, stores results, and lets users search them. Some documents are sent to an external OCR vendor. The system includes a public API, application services, queues, workers, object storage, databases, analytics, and an admin console.

### Defining Trust Zones

- **Zone A – External:** customer browsers/clients and external OCR vendor.
- **Zone B – Public edge:** CDN, WAF, API gateway.
- **Zone C – Application:** API services and business services.
- **Zone D – Processing:** document queues and processing workers.
- **Zone E – Data:** object storage, database, and search index.
- **Zone F – Administration:** control plane, admin console, CI/CD, and identity management.

### Trust Boundary Diagram

~~~mermaid
flowchart TB
    subgraph EXT["Zone A - External"]
        USER[Customer browser]
        OCR[External OCR vendor]
    end
    subgraph EDGE["Zone B - Public edge"]
        WAF[WAF / API gateway]
    end
    subgraph APP["Zone C - Application"]
        API[Document API]
        AUTH[Identity and tenant policy]
    end
    subgraph PROC["Zone D - Processing"]
        Q[Document queue]
        WORKER[OCR worker]
    end
    subgraph DATA["Zone E - Data"]
        OBJ[(Private object storage)]
        DB[(Tenant-scoped database)]
        IDX[(Search index)]
    end
    subgraph ADMIN["Zone F - Administration"]
        CI[CI / release]
        CONTROL[Admin control plane]
    end
    USER -->|TB-1 HTTPS + user token| WAF
    WAF -->|TB-2 authenticated API request| API
    API --> AUTH
    API -->|TB-3 scoped job message| Q
    API -->|TB-4 tenant-scoped metadata| DB
    Q -->|TB-5 worker identity| WORKER
    WORKER -->|TB-6 object access| OBJ
    WORKER -->|TB-7 OCR request / minimized data| OCR
    OCR -->|TB-8 result callback| WORKER
    WORKER -->|TB-9 validated result| DB
    WORKER --> IDX
    CI -->|TB-10 signed artifact deployment| CONTROL
    CONTROL --> API
    CONTROL --> WORKER
~~~

Labels TB-1 through TB-10 are boundary identifiers linking to the control table. This diagram is an illustrative model; when applying it, verify actual connections, identities, and destinations.

### Analyzing Each Boundary

| Boundary | What Changes | Controls Required | Evidence |
|---|---|---|---|
| TB-1 Client → Edge | External client enters public service | TLS, WAF, request size, rate limiting | Gateway/WAF logs, certificate config |
| TB-2 Edge → API | Gateway forwards request to application | Service identity, route policy, auth context | Gateway config, service auth logs |
| TB-3 API → Queue | Synchronous request becomes asynchronous job | Producer identity, schema validation, message integrity, tenant scope | Queue ACLs, message audit |
| TB-4 API → Database | Application accesses tenant data | DB role, row-level authorization, encryption, audit | IAM/DB policies, query audit |
| TB-5 Queue → Worker | Message is executed by worker | Consumer identity, message validation, replay/idempotency | Queue consumer logs, worker traces |
| TB-6 Worker → Storage | Worker reads/writes documents | Bucket ACLs, object path scope, encryption, retention | Storage access logs, policies |
| TB-7 Worker → Vendor | Data leaves the organization | Egress allowlist, data minimization, TLS, contract | Proxy logs, vendor config, DPA |
| TB-8 Vendor → Worker | External callback | Signature/authentication, replay protection, schema validation | Callback audit, signature results |
| TB-9 Worker → Database | OCR results update data | Tenant binding, field validation, service role | DB audit, worker identity |
| TB-10 CI → Admin plane | Release artifact into production | Branch protection, provenance, approval, deployment identity | CI audit, attestations, deployment logs |

### Threats to Consider

- Client modifies tenant ID to access another tenant's documents.
- Message queue receives spoofed or replayed payloads.
- Worker holds permissions to read the entire bucket rather than the required prefix/tenant.
- Vendor receives data beyond OCR needs or retains it longer than policy allows.
- Spoofed callback alters processing state.
- Compromised worker gains database access or broad egress.
- Admin identity is shared with workload identities.
- Artifact lacking verified provenance is deployed to production.

### Improving the Diagram After Review

If the review reveals the worker shares a role with the API and can read every tenant, separate identities by workload and restrict resource scopes. If the OCR vendor has permission to call back directly into internal APIs, replace that with a dedicated callback endpoint enforcing signature verification and allowlisting. If the queue omits tenant binding, extend the message schema with a tenant reference generated from server-side context.

## STRIDE at Trust Boundaries

STRIDE helps review threats at each boundary. Not every boundary triggers all six categories, yet systematic evaluation is needed.

| STRIDE | Question at Boundary | Example |
|---|---|---|
| Spoofing | Can an attacker spoof an identity or sender? | Spoofing a service callback or producer |
| Tampering | Can data/messages be altered? | Altering tenant ID or file reference |
| Repudiation | Can an action be denied due to missing audit? | Missing actor/job ID |
| Information disclosure | Can data cross scope or leak via responses/logs? | Cross-tenant query or vendor telemetry |
| Denial of service | Can the boundary be abused to exhaust resources? | Large uploads, queue flood, expensive parser |
| Elevation of privilege | Can crossing expand privileges? | Overly broad workload role or confused deputy |

For each threat, record attacker capability, prerequisites, affected assets, existing controls, evidence, and owner. Do not list bare STRIDE category names without tying them to concrete flows.

## Verifying Boundaries Are Actually Enforced

Drawing a boundary on a diagram does not mean it is enforced. Verify:

- By what mechanism does the receiver authenticate its peer?
- Can identities be spoofed or replayed?
- Does authorization check specific actions and resources?
- Can a sender transmit data exceeding schemas or data classes?
- Are secrets/tokens passed across boundaries unnecessarily?
- Do network rules allow bypasses or alternate routes?
- Does TLS/mTLS properly validate peer identities?
- Do logs record caller, resource, outcome, and correlation?
- Are controls tested during errors, retries, and failovers?
- Who holds permissions to change boundary policies?

### Boundary Control Matrix

Each boundary should have a control table:

| Attribute | Verification Question |
|---|---|
| Identity | Who sends, and how does the receiver verify? |
| Authorization | Which actions/resources are permitted? |
| Input validation | What are the schema, size, type, and canonicalization rules? |
| Confidentiality | Is data encrypted and minimized? |
| Integrity | Are messages, artifacts, or callbacks verified? |
| Replay | Are nonces, timestamps, idempotency, or expiry enforced? |
| Network | Are routes, egress, ports, and destinations restricted? |
| Audit | Are events and correlation available for investigation? |
| Availability | Are rates, timeouts, quotas, and backpressure enforced? |
| Ownership | Who operates, reviews, and handles exceptions? |

## Common Mistakes When Drawing Trust Boundaries

- **Drawing only subnets or firewalls.** Identity, tenant, admin, data, and vendor boundaries can matter more than network boundaries.
- **Assuming all internal services are trusted.** Internal services still require authentication and authorization.
- **Assuming gateway auth means backends need no checks.** Backends must still enforce object/action permissions.
- **Treating tenant as a request field.** Tenant context must be verified from server-side sources.
- **Drawing only happy-path data flows.** You must examine retries, dead-letter queues, error paths, callbacks, and failovers.
- **Omitting identities on flows.** Readers cannot tell which principal is used.
- **Omitting data classes.** It becomes impossible to tell what data is allowed across the boundary.
- **One diagram covering every detail level.** Overly large diagrams are hard to review; split into linked context and detail diagrams.
- **Assuming a drawn boundary is an enforced boundary.** Configurations, runtime, and evidence must be checked.
- **Failing to update after changes.** Outdated diagrams can hide new trust paths.

## Designing a Trust Boundary Inventory

| Field | Content |
|---|---|
| Boundary ID | Stable identifier |
| Boundary name | Clear human-readable name |
| From zone / To zone | The two trust zones |
| Components | Actors, services, stores, and platforms |
| Owner | Teams on both sides and coordinating owner |
| Flow | Crossing data/request/control flows |
| Data class | Data types and sensitivity |
| Identity | Principal, issuer, audience, and credentials |
| Authorization | Action/resource/scope policies |
| Network | Protocol, port, route, egress, and peer |
| Protection | TLS, integrity, validation, rate limits, and audit |
| Assumptions | Trust assumptions requiring verification |
| Threats | Related STRIDE/threat scenarios |
| Evidence | Config, log, test, and policy references |
| Status | Verified, partial, gap, or unknown |
| Review | Last verified, trigger, and next review |

Do not store secrets or sensitive payloads in the inventory. Use references to policies, identity records, evidence stores, and versioned diagrams.

## Discovery and Assessment Workflow for Trust Boundaries

### 1. Define Scope and Objectives

Select systems, flows, assets, environments, and data classes. State the questions to answer and the diagram's audience.

### 2. List Actors, Processes, and Data Stores

Gather clients, partners, gateways, services, workers, queues, databases, storage, control planes, and admin interfaces.

### 3. Classify Trust Zones

Group by identity, ownership, privilege, data classification, network exposure, and operational responsibility.

### 4. Draw Flows and Boundaries

Draw directional data/control flows; mark boundaries where trust assumptions change. Attach protocols, identities, data classes, and flow IDs.

### 5. Document Controls and Threats

For each crossing, document authentication, authorization, validation, encryption, integrity, egress, auditing, and STRIDE scenarios.

### 6. Verify Configuration and Runtime

Cross-check network/IAM/API/queue/storage/CI policies, telemetry, and test evidence. Explicitly note missing or unverified controls.

### 7. Review with Owners on Both Sides

Confirm assumptions, responsibilities, exceptions, and controls. Prioritize boundaries leading to high-impact data or privileges.

### 8. Update Inventory and Maintain

Store version, owner, evidence, gaps, remediation, and review triggers. Update when adding flows, services, tenants, vendors, or identities.

## Testing and Post-Remediation Verification

Testing must prove boundaries are enforced:

- Actors outside a zone cannot call unauthorized endpoints or actions.
- Service identities are verified at the receiver.
- Tenant context cannot be altered via untrusted payloads.
- Messages/callbacks cannot be replayed or modified outside policy.
- Data stores permit only required principals and scopes.
- Vendors receive only approved data classes and destinations.
- Egress rules block unintended routes.
- CI artifacts are verified before crossing the production boundary.
- Admin identities are separated from workload identities.
- Audits record caller, callee, action, resource, result, and correlation.
- Failures, retries, failovers, and dead-letter flows do not bypass policies.
- The boundary inventory reflects current configuration and runtime.

Use test identities, test tenants, and synthetic data in sandboxes. Do not attempt to cross production boundaries or access other tenants' data outside approved scope.

## Maintaining Trust Boundaries Across the Lifecycle

Re-review when:

- Adding APIs, services, queues, workers, databases, or storage.
- Adding tenants, accounts, regions, or environments.
- Changing identity providers, workload identities, roles, or trust policies.
- Changing network routes, egress, service mesh, or gateways.
- Adding vendors, subprocessors, or integrations.
- Changing data classes, schemas, transformations, or retention.
- Changing CI/CD, registries, signing, or deployment flows.
- Changing admin planes, break-glass procedures, or operational ownership.
- Experiencing an incident, pentest finding, or control bypass.

Useful metrics:

- Percentage of critical boundaries with owners and versioned diagrams.
- Percentage of boundaries with identity and authorization evidence.
- Count of unverified boundaries or boundaries with control gaps.
- Count of cross-tenant/cross-account findings.
- Percentage of external flows with destination and data class inventories.
- Time to update diagrams after architectural changes.
- Count of overdue exceptions.
- Percentage of boundaries with recent test evidence.

Do not treat the number of drawn boundaries as a success metric. Value comes from critical boundaries being verified, owned, and protected by effective controls.

## Self-Check

1. What is a trust boundary and how does it differ from a network boundary?
2. Why can two services in the same VPC still belong to different trust zones?
3. What factors change trust assumptions?
4. What elements and metadata should a trust boundary diagram show?
5. Why record identity, data class, and owner on flows?
6. How does STRIDE support boundary analysis?
7. How do you verify a boundary is enforced rather than existing only on a diagram?
8. In the SaaS case study, which boundaries must protect tenant and vendor data?
9. When must a trust boundary diagram be updated?
10. What evidence proves controls at a boundary are working?

## Conclusion

A trust boundary is where assumptions about identity, privilege, data, network, or protection responsibility change. Drawing boundaries pinpoints where authentication, authorization, validation, encryption, integrity, egress, and auditing are required. A useful diagram includes actors, services, stores, flows, trust zones, boundaries, identities, data classes, controls, and owners, and is cross-checked against configuration and runtime evidence. Maintaining the inventory and reviewing on changes helps organizations spot trust boundary crossings early and design controls right at transition points.
