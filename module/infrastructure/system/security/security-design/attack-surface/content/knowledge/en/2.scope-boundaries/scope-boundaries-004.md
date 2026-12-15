# Trust boundary

## Lesson objectives

After this lesson, you will be able to explain a *trust boundary*, identify where data, identities, or permissions cross domains with differing trust levels, and model those transition points across applications, APIs, cloud, networking, and software supply chains. You will also learn how to place controls at boundaries, test their effectiveness, and update the model when architecture changes.

## 1. What is a trust boundary?

A **trust boundary** is a transition point or zone where a component must re-evaluate the level of trust placed in data, identities, requests, or permissions arriving from another domain. When crossing a boundary, the system must verify critical assumptions: who is making the request, where the data comes from, what the caller is allowed to do, whether the data is properly formatted, and what impact it can cause.

A trust boundary is not necessarily a network appliance, a firewall, or a physical perimeter. It can exist at:

- An API receiving requests from a browser or mobile application.
- A webhook receiving events from a partner.
- A service transferring data from one tenant to another.
- The point where a workload uses an identity to call a cloud service.
- An admin portal allowing a user to switch from standard privileges to elevated privileges.
- A pipeline receiving source code or dependencies and producing artifacts deployed to production.
- A component decrypting, parsing, or executing user-uploaded files.

A boundary emerges whenever the system can no longer rely on the trust assumptions of the previous domain. For example, data received from a contracted partner still requires signature verification, schema validation, and constrained processing permissions. A business relationship or network location does not by itself prove every request is valid.

Boundaries can protect multiple types of assets and properties:

- **Identity:** who or which workload is calling?
- **Permissions:** what is that principal allowed to read, modify, delete, or execute?
- **Data:** does the data have an appropriate origin, structure, integrity, and classification?
- **Executable code:** is the program, library, image, or artifact trusted to run?
- **Connectivity:** which components are permitted to communicate with which, over what protocol and scope?

The key point is identifying what is crossing the boundary. One flow might carry only public data, while another might carry an administrative token or a request to alter production configuration. Two flows should not receive identical control levels merely because they pass through the same gateway.

## 2. Trust zones and boundaries between domains

A **trust zone/domain** is a group of components sharing certain security assumptions and policies. An organization might divide its system into domains such as the Internet, user devices, application zone, data zone, administrative zone, build environment, and production environment. Trust boundaries lie where information or permissions pass from one domain to another.

For example, a simple web architecture might include:

```mermaid
flowchart LR
    U[Users and devices] -->|HTTPS request| E[Edge / API gateway]
    E -->|Authenticated request| A[Application domain]
    A -->|Queries with restricted permissions| D[Data domain]
    P[External partner] -->|Webhook| W[Webhook receiver]
    W -->|Verified event| Q[Internal queue]
    Q --> A
    O[Administrators] -->|MFA and elevated privileges| M[Admin domain]
    M --> A
```

In this diagram, there are multiple boundaries: user devices to gateway, gateway to application, application to data, partner to webhook receiver, receiver to queue, and administrator to admin domain. Each boundary involves different principal types, data, permissions, and consequences, thus requiring its own policies.

Do not assume every component within the same network or cloud account holds the same trust level. An application server can be compromised; a container can run untrusted code; a service account can be exposed. Therefore, restrict permissions and verify at the service, identity, and resource levels, even when traffic traverses an internal network.

### 2.1. Network boundaries

Network boundaries are commonly implemented through subnets, firewalls, security groups, network policies, VPNs, ingress/egress gateways, or private connections. They determine which sources can establish connections to which destinations. This is an important layer for reducing reachability and limiting lateral movement.

However, allowing network connectivity does not equate to permitting business operations. A service may be able to connect to a database yet still must authenticate its identity and check permissions before each query. Likewise, blocking Internet connections does not address a scenario where an internal workload is compromised and uses legitimate permissions to access data.

### 2.2. Identity and permission boundaries

Identity boundaries arise when users, services, or workloads request access to resources under a specific identity. Examples include logging in, federating identity via OAuth/OIDC, using a service account, receiving tokens from an identity provider, and transitioning from a regular role to a privileged role.

Controls here must verify identity, token expiration and audience, scopes or roles, access context, and permissions on the specific resource. A valid token only proves certain information about a session or principal; the application still needs to check authorization for the requested action and object.

### 2.3. Data boundaries

Data boundaries arise when data moves across different systems, tenants, classification levels, or controllers. Examples: personal data sent to an analytics provider, webhook data placed into an internal queue, or tenant data queried through a shared service.

Controls typically include data classification, schema checks, source validation, encryption in transit and at rest, limiting shared fields, tenant-scoped permission checks, and recording processing purpose. Also consider copies, caches, logs, exports, and data in test environments.

### 2.4. Execution and supply chain boundaries

Execution boundaries occur when a system shifts from receiving data to interpreting or executing that data as code or commands. Examples: extracting uploaded files, running scripts, installing dependencies, building container images, or deploying artifacts. Input sources may be untrusted even when fetched from a familiar repository.

Verify provenance and integrity of dependencies, build process permissions, secret management, write access to artifact registries, and conditions required to promote an artifact to production. Isolating runners, limiting deployment permissions, and verifying artifacts reduce impact if a supply chain step is compromised.

## 3. Analyzing a trust boundary

To describe a boundary usefully, answer the following questions:

| Element to determine | Question to answer |
|---|---|
| Source domain | Which user, device, service, tenant, or vendor does the request or data come from? |
| Destination domain | Which component receives and processes it? What assets can it access? |
| Principal | Who or which workload performs the action? How is identity proven? |
| Data | Which data fields cross? Are there secrets, personal data, tokens, or executable directives? |
| Permissions | To what extent can the request read, modify, delete, publish, or grant further permissions? |
| Controls | Where are authentication, authorization, input validation, encryption, rate limits, and logging applied? |
| Failure | If controls are bypassed or the source component is compromised, what is the maximum impact? |
| Owner | Who is responsible for designing, operating, and reviewing the boundary? |

Analysis must go deeper than marking a line on a diagram. For example, "the API gateway is the boundary" is insufficient. You need to know how the gateway authenticates, whether it validates token audience, whether identity information is securely propagated to the backend, whether the backend independently checks authorization, and whether logs can correlate requests to principals.

A concise way to document each boundary is:

```text
Boundary ID: B-API-01
Source: Internet / client application
Destination: Orders API
Principal: authenticated customer
Data: order ID, request parameters, session token
Allowed action: read orders belonging to the caller
Controls: TLS, token validation, object-level authorization,
          schema validation, rate limit, audit log
Failure impact: cross-customer data disclosure or service abuse
Owner: Orders service team
```

The example above is an illustration. In real systems, use verified asset names, identities, policies, and owners. Do not put real tokens, secrets, or personal data into modeling documents.

## 4. Identifying boundaries in data flows

A data flow typically crosses multiple components and multiple trust domains. Draw the flow from source to destination, record operations at each step, and mark where assumptions regarding origin, identity, permissions, or trust change.

Example of a partner sending a payment event:

```mermaid
flowchart TD
    P[Partner system] -->|1. HTTPS webhook| R[Webhook receiver]
    R -->|2. Verify signature, timestamp, event ID| V{Valid?}
    V -->|No| X[Reject and log securely]
    V -->|Yes| Q[Event queue]
    Q -->|3. Least-privilege worker identity| W[Payment worker]
    W -->|4. Check state and idempotency| O[Order service]
    O -->|5. Order-scoped access permission| D[Order database]
```

The first boundary is from the partner system into the webhook receiver. The receiver must verify the signature using the agreed mechanism, check timestamp or event ID to prevent replay, enforce size limits, and validate data structure. Checking only the source IP is generally insufficient to verify individual events.

The next boundary is from the receiver to the queue. Events should enter internal flows only after passing required verification checks. The queue must restrict send and receive permissions while protecting sensitive data inside messages.

The worker processing events uses a separate identity. It needs least-privilege permissions to perform payment duties and should not inherit full permissions from the receiver or database admin rights. When calling the Order service, the worker must continue to be authenticated and permitted only to perform designated operations.

Finally, the Order service must check business state, prevent duplicate processing, and restrict access permissions per order. Even if an earlier boundary is bypassed, downstream control layers still help prevent spoofed events from causing unauthorized changes.

## 5. Placing appropriate controls at boundaries

No single set of controls fits every boundary. Choose controls based on data type, identity, permissions, and consequences if the boundary is breached.

### 5.1. Identity and origin authentication

Authentication answers "Who or which component is sending the request?" Depending on architecture, login sessions, tokens, certificates, digital signatures, or workload identities may be used. Verify signature, issuer, audience, expiration, and relevant attributes; do not accept a token merely because it is well-formed.

For external data, verify origin using an appropriate protocol. Webhooks can use HMAC or asymmetric signatures; artifacts can use signatures and provenance metadata; internal messages can use workload identities. Signatures verify origin and integrity, but do not replace business authorization checks.

### 5.2. Action- and resource-level authorization

Authorization answers "What is this principal allowed to do on which resource?" Apply least privilege, narrow scopes, time-bound permissions, and separation of duties. Enforce server-side authorization where the operation executes, especially for APIs accepting caller-supplied resource IDs.

For multi-tenant systems, every query and operation must be bound to the authenticated principal's tenant. Do not trust a client-supplied tenant ID without checking it against identity and policy. Test cases including changing IDs, using another tenant's token, and calling endpoints hidden in the UI directly.

### 5.3. Data validation and handling

Validate data by schema and usage context: type, length, value range, encoding, size, and nested structure. Use parameterized queries, safe APIs, and appropriate libraries to prevent data from turning into unintended commands. When displaying data, apply context-aware output encoding.

Do not treat simple format checks as proof that data is trustworthy. A schema-compliant string can still contain malicious payloads or reference a resource the caller is unauthorized to access. Check both business semantics and authorization.

### 5.4. Protecting connections and data

Encryption in transit protects confidentiality and integrity over the wire; encryption at rest reduces risk if storage media or backups are accessed without authorization. Key management must separate usage rights from administrative rights, with rotation and revocation processes.

Firewalls, network policies, private endpoints, and egress filtering constrain connectivity. Open only necessary flows and document purpose, owner, protocol, and destination. For service-to-service connections, service-level authentication reduces reliance on network location.

### 5.5. Limiting impact and handling failures

Limiting size, time, rate, retries, and resource consumption helps prevent an entry point from being abused to exhaust the service. Isolate processes handling untrusted files, use sandboxes where suitable, and avoid granting unnecessary network or filesystem access.

When authentication, authorization, or origin verification fails, the system should deny sensitive actions by default (*fail closed*). User-facing error messages should be helpful without exposing secrets, internal details, or information that aids attackers. Logs should capture causes and necessary context without storing plaintext tokens or sensitive data.

### 5.6. Monitoring and traceability

Record who called, which resource was called, what action occurred, what outcome resulted, and which boundary was crossed. Use request IDs or correlation IDs to link events across gateways, services, queues, and data stores. Synchronize clocks, restrict log read access, and protect logs against unauthorized tampering.

Monitor indicators such as wrong-audience tokens, cross-tenant access, anomalous role changes, replayed webhooks, workloads calling unexpected destinations, and artifacts of unknown provenance. Alerts should be tied to specific responders and response procedures.

## 6. Trust boundaries in cloud and multi-service environments

Cloud environments typically have multiple coexisting boundary layers: organization, account or subscription, project, virtual network, subnet, workload, service identity, secret store, and data. Tight network rules do not automatically restrict IAM permissions; narrow IAM roles also do not prevent data exposure via public endpoints if storage policies are misconfigured.

When designing for cloud, examine:

- Which account, project, or subscription owns the resources and who has administrative rights over them?
- Which identity does the workload use, and what are the token lifetime and scope?
- Which destinations can the service call, including metadata services and the control plane?
- Which workloads receive secrets, who can read or modify them, and how are they rotated?
- Which permissions, accounts, and processes enforce boundaries between development, testing, and production?
- Do logs and backups receive the same protection level as the primary system?

In microservices architectures, avoid sharing one credential across multiple services. Each service should have its own identity, clearly defined permissions to call other services, and responses containing only required fields. If using a service mesh or mutual TLS, understand clearly where identity is verified and where authorization policies are enforced; encrypted connections do not automatically decide business permissions.

## 7. Boundaries in multi-tenant applications

In SaaS applications, the tenant boundary is one of the most critical data and permission boundaries. A flaw at this boundary can allow a customer to read or modify another customer's data even though both are validly authenticated.

Suppose an API exposes `GET /tenants/{tenantId}/invoices/{invoiceId}`. When handling the request, the backend must determine the tenant from the authenticated identity, verify the caller has permissions in that tenant, and confirm the invoice belongs to the right tenant. Simply matching `tenantId` against a URL parameter or hiding UI links is insufficient.

Useful design principles:

- Bind the tenant to the server-side identity context.
- Check permissions per resource and per action.
- Include tenant predicates in data queries or the appropriate data access layer.
- Isolate caches, files, queues, search indexes, and exports by tenant.
- Avoid putting other tenants' data or sensitive identifiers into logs and error messages.
- Use automated tests across multiple tenants and roles to detect cross-tenant access.

Tenant boundaries must also be evaluated in background jobs, reports, customer support workflows, admin tools, and data-sharing flows. A primary API may check permissions properly while an export job or internal support page can still cross boundaries if given overly broad permissions.

## 8. Trust boundary modeling process

The following process can be applied when designing a new feature or assessing an operating system.

### Step 1: Identify assets and protection goals

List critical data, functions, identities, executable code, and infrastructure. Record confidentiality, integrity, availability, and tenant isolation requirements. Determine the consequences if each asset is read, modified, deleted, or misused.

### Step 2: Draw components, domains, and flows

Place users, devices, services, vendors, pipelines, and data stores onto a diagram. Draw data and permission flows between them. Mark domains with different owners or policies, not just those separated by networks.

### Step 3: Mark every transition point

For each flow, identify where data is received, identity is authenticated, permissions are granted, data is transformed, decrypted, code is executed, or data moves to another tenant/party. Each point where trust assumptions change is a candidate boundary to analyze.

### Step 4: Explicitly document assumptions and permissions

State specifically what is trusted and why. For example: "Webhooks are accepted only when the signature is valid and the event has not yet been processed," or "The worker may update payment status only for orders linked to verified events." Avoid vague statements such as "internal is trusted."

### Step 5: Select controls by risk

Combine authentication, authorization, origin verification, data validation, segmentation, encryption, resource limits, and monitoring. Place controls where sufficient context exists to make decisions; re-verify at the target service for high-impact operations.

### Step 6: Analyze failure scenarios

Assume an identity is stolen, a service is compromised, a message is forged, or a dependency is replaced. Determine which boundaries an attacker could cross, what permissions they would gain, and which controls could still block or detect the activity.

### Step 7: Validate and update

Reconcile diagrams against actual configurations, policies, logs, and runtime behavior. Record owners, evidence sources, review dates, and unverified assumptions. Update whenever adding services, APIs, tenants, vendors, data flows, permissions, or deployment paths.

## 9. Testing boundary effectiveness

A boundary drawn on a diagram is not guaranteed to be enforced in the system. Testing must verify that controls operate at the right points, cover the intended cases, and cannot be bypassed via an alternate call path.

Representative test scenarios:

| Scenario | What to verify |
|---|---|
| Call API without token or with expired token | Request is rejected before executing sensitive operations |
| Token with wrong issuer or audience | Service rejects tokens intended for another system |
| User swaps resource ID in URL | Backend still checks authorization and does not return another user's data |
| Tenant A user accesses Tenant B resource | Cannot read, modify, or infer data outside permitted tenant |
| Webhook with invalid signature or old event | Event is rejected or safely handled per anti-replay policy |
| Workload calls unlisted network destination | Connection is restricted and behavior is logged |
| Dependency or artifact with unverified provenance | Pipeline does not promote that artifact to sensitive environments |
| Regular user attempts admin operation | Elevated privileges are required and checked independently |

Perform active testing only on assets, environments, and techniques within approved scope. Use test data, throttle intensity, and record sufficient evidence to reproduce results without exposing secrets or real data.

Test results should document boundary, hypothesis, conditions, evidence, expected result, actual result, impact, owner, and remediation actions. After fixing, retest both primary paths and alternate paths that could bypass controls.

## 10. Common design mistakes

- **Equating internal networks with trusted domains:** internal devices, accounts, or workloads can still be compromised. Authenticate and authorize at the target service.
- **Authenticating only at the gateway:** backends may be called via internal paths or other endpoints. Services performing sensitive operations must verify appropriate identity and permissions.
- **Trusting data because the sender is familiar:** partners or services within the same organization can send malformed data, be spoofed, or be compromised. Always verify origin, schema, and processing permissions.
- **Using one identity or secret for multiple services:** when a credential is exposed, blast radius widens. Separate identities and restrict permissions by task.
- **Checking permissions only in the UI:** APIs can be called directly. Authorization checks must reside server-side and bind to specific resources.
- **Ignoring background tasks and secondary flows:** exports, reports, webhooks, customer support, caches, and pipelines also cross trust boundaries.
- **Not controlling egress:** a compromised workload can exfiltrate data or call unnecessary services. Restrict destinations and monitor outbound traffic.
- **Logging excessive sensitive data:** logs can become a new leakage channel. Record necessary context while masking or omitting tokens and sensitive data.
- **Failing to update the model:** services, permissions, and integrations evolve continuously. Boundaries must be reviewed alongside architecture and deployment changes.

## 11. Quick review checklist

- [ ] Are trust domains, owners, and critical assets identified?
- [ ] Are all transition points for data, identities, permissions, and executable code marked?
- [ ] Are source, destination, principal, data, and allowed actions clearly specified at each boundary?
- [ ] Are identity and origin verified using appropriate mechanisms?
- [ ] Are permissions checked at the action, resource, and tenant levels?
- [ ] Are schema, size, encoding, and data usage context validated?
- [ ] Are network connections, egress rights, secrets, and workload permissions constrained?
- [ ] Is failure behavior defined and impact bounded when controls fail?
- [ ] Do logs provide sufficient traceability without storing plaintext secrets or sensitive data?
- [ ] Have primary paths, alternate call paths, and unauthorized access cases been tested?
- [ ] Are owners, evidence, and update schedules assigned for each boundary?

## Conclusion

A trust boundary is where a system must re-verify identity, permissions, origin, and data as they cross between domains with differing trust assumptions. When boundaries are modeled alongside data flows and attack paths, teams can place controls accurately, constrain privileges and blast radius, protect data across tenants, verify effectiveness within clear scope, and detect changes that shift the system's boundaries.
