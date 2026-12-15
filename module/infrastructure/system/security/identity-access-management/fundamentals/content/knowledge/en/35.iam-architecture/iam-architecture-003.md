# Identity plane — The identity functional layer in IAM architecture

## 1. What architectural questions does the identity plane answer?

A multi-application system needs a consistent way to identify subjects, verify authentication evidence, manage account lifecycles, and supply trusted context for access decisions. Subjects can be users, administrators, applications, or running workloads.

In this article, **identity plane** is used as an architectural perspective on the set of functions and trust flows related to identity. It clarifies where identities originate, who may issue identity evidence, which parties trust that evidence, and how lifecycle changes propagate to enforcement points.

This is a logical boundary for analyzing systems—not the name of a protocol, a mandatory subnet, or a component diagram with identical definitions across every product. When reading vendor documentation, match how the vendor uses the word "plane" against actual capabilities.

An IdP is usually a core component, but simply having an SSO sign-in page does not constitute a complete identity management capability. The system also needs authoritative account sources, authenticator management, provisioning and revocation, evidence verification at applications, administrative privilege management, and auditability.

## 2. Distinguishing identity plane from control plane and data plane

### 2.1. Perspectives looking at the system along different axes

| Perspective | Core question | Examples |
|---|---|---|
| Identity plane | Who is the subject, by what are they recognized, and how is identity managed? | Directory, IdP, workload identity issuance service, account revocation flow |
| Control plane | Who and what mechanisms change configuration, policy, or control state? | Changing trust configuration, managing signing keys, configuring roles and mappings |
| Data plane | Which operations lie on the runtime access or data processing path? | Verifying credentials, applying authorization decisions, handling resource requests |

These perspectives can overlap. Identity capabilities involve both configuration administration operations and runtime authentication operations. Therefore, one should not assume the entire identity plane sits outside the request path or cannot affect application availability.

A concrete example is AWS IAM: AWS documentation describes the control plane as managing IAM resource configuration and the data plane as performing authentication and authorization for requests. This example shows IAM is not merely control-plane configuration; it is not a mandatory deployment blueprint for all other platforms. [AWS IAM — Resilience in AWS Identity and Access Management](https://docs.aws.amazon.com/IAM/latest/UserGuide/disaster-recovery-resiliency.html).

### 2.2. Authentication does not replace authorization

The identity plane provides information so the system recognizes the subject and the confidence level of the evidence. The decision "may this subject edit this invoice?" also requires the action, resource, tenant, policy, and business context.

An IdP may issue a role or scope, yet the API must still interpret that permission within the scope of a specific resource. Proving a request came from the billing service does not mean that service may read all customer data.

In the zero trust model, NIST SP 800-207 distinguishes policy decision, policy administration, and access enforcement components. This distinction is useful when identifying where identity is consumed and where authorization decisions are actually applied. [NIST SP 800-207 — Zero Trust Architecture](https://nvlpubs.nist.gov/nistpubs/specialpublications/NIST.SP.800-207.pdf).

## 3. Capabilities commonly required

### 3.1. Identity sources and lifecycle management

Authoritative sources supply information so the system knows which accounts should exist and which attributes are trustworthy. For employees, the source may be an HR system. For customers, it may be the service's registration and verification workflow. For workloads, information sources may relate to the deployment environment, platform accounts, or attestation mechanisms.

The authoritative source does not necessarily authenticate every request. The HR system can determine employee status without sitting on the API call path. IAM ingests those changes, reconciles them, provisions accounts, and propagates necessary state to consuming systems.

Lifecycle management includes creating, modifying, suspending, revoking, and handling accounts no longer needed. It is critical to define the end outcome: disabled in the directory, permissions removed in the application, or active sessions also handled. Those outcomes are not automatically identical.

### 3.2. Identifiers, directory, and attributes

A directory stores or supplies identifiers, statuses, and attributes for IAM. Namespaces, tenants, linking keys, and the source of each attribute must be defined. Email or display name should not be assumed to be the sole immutable key for all integrations.

An attribute such as `department` can be an ABAC input, but is only reliable when its issuing source, edit permissions, and freshness are known. If users can edit an attribute that drives authorization themselves, a syntactically valid policy can still grant unintended access.

With federation, subjects must be viewed within the scope of a trusted issuer. Two different issuers can emit the same subject string without referring to the same account. Merging identities across sources requires clear rules and linking evidence.

### 3.3. Authentication, authenticators, and sessions

These functions verify evidence presented by users or workloads, manage authenticators, and establish verified context. For humans, this can include passwords, MFA, passkeys, federated sign-in, and account recovery. For workloads, this can include short-lived credentials, certificates, or evidence from the runtime platform.

Session management must be distinguished from account management. A status change at the IdP does not automatically guarantee all local sessions across every application have ended. The architecture must state where sessions live, how status is checked, and the time window for accepting stale data.

### 3.4. Issuing and distributing trusted evidence

The IdP, authorization server, or certificate authority issues protocol-appropriate artifacts: tokens, assertions, or certificates. Receiving parties use trust configuration and protocol checks to verify artifacts and construct subject context.

Do not call every artifact a "login token" and mix them across all purposes. ID tokens, access tokens, and workload certificates have different audiences, verification methods, and scopes of use. Evidence for application A is not automatically accepted at API B.

### 3.5. Policy integration, enforcement, and auditing

Identity is consumed at authorization enforcement points, such as a gateway, API middleware, or business service. A system can decide permissions locally, call a policy decision service, or combine both. Responsibilities must be clear so no access path is treated as checked just because an upstream component has a login page.

Administrative changes and runtime operations need trails to trace decisions: who changed trust, who granted a role, which issuer's evidence was accepted, which policy was used, and what the outcome was. Auditing does not need to store raw tokens, passwords, or full personal profiles.

## 4. A logical reference diagram

The diagram below illustrates functional relationships. It does not require each box to be a separate product or every request to traverse every box.

```mermaid
flowchart LR
    Source["Authoritative identity source"] --> Lifecycle["Lifecycle management and provisioning"]
    subgraph Identity["Identity functions"]
        Lifecycle --> Directory["Directory and attributes"]
        Directory --> Issuer["Authentication and evidence issuance"]
    end
    Subject["User or workload"] -->|"Presents authentication evidence"| Issuer
    Issuer -->|"Appropriate token or certificate"| Subject
    Subject -->|"Request and access evidence"| PEP["Policy enforcement point"]
    Policy["Policy and resource context"] -.-> PEP
    PEP --> Resource["Business services and data"]
    Issuer -.-> Audit["Audit and monitoring"]
    Lifecycle -.-> Audit
    PEP -.-> Audit
```

Solid arrows illustrate provisioning or evidence usage flows; dashed lines indicate policy or observability information. This is not a complete description of exchanges in OIDC, SAML, or a specific certificate-issuance protocol.

The enforcement point must trust the right key sources and issuers. It must not merely read JSON sent by a client and treat it as a verified identity. For workloads, certificate issuance also needs a process to identify which workload is requesting credentials, rather than simply reading a self-declared service name.

## 5. Two flows using the identity plane

### 5.1. User accessing an application via SSO

A conceptual flow may include:

1. The user initiates sign-in at the application and is redirected to the IdP per configured protocol.
2. The IdP authenticates the user and applies MFA or conditional requirements matching session and policy.
3. The application receives and verifies the authentication result per protocol, then binds it to a local account using a trusted identifier.
4. When calling APIs, the client presents an access token or access mechanism matching the architecture.
5. The API verifies the evidence, builds subject context, and evaluates permissions for the exact action, resource, and tenant.
6. The system records required events for auditing and anomaly detection.

Applications should not use ID tokens instead of access tokens across all APIs. If a gateway performs authentication, downstream services still need a clear contract for receiving and trusting context from the gateway, while ensuring no bypass path allows clients to send identity headers themselves.

An illustrative internal context could be:

```json
{
  "principal_type": "human",
  "issuer": "https://idp.example.test",
  "subject": "subject-demo-42",
  "tenant_ref": "tenant-demo",
  "authentication_context": "verified-context-reference",
  "granted_scopes": ["invoices:read"]
}
```

This is not a complete token or standard schema. The data must be created from verified results, transmitted over protected channels, and used according to contract. The API must still verify whether a specific invoice falls within the scope the subject is permitted to read.

### 5.2. Workload calling another workload

For workloads, the architecture must solve how to bootstrap identity, bind identity to the running entity, and issue credentials with appropriate lifecycles. A pod name, hostname, or IP self-declared by the caller is not authentication evidence.

One approach is a platform that verifies workloads, issues short-lived credentials, and distributes trust material so parties mutually authenticate. For instance, SPIFFE provides a workload identity model and SVIDs; recognizing a workload still needs to be paired with the consuming system's authorization policies. SPIRE documentation also distinguishes SPIFFE/SPIRE authentication capabilities from implementing business authorization policies. [SPIFFE/SPIRE — Comparisons](https://spiffe.io/docs/latest/spire-about/comparisons/).

When service A calls service B on behalf of a user, distinguish service A's identity from the represented user's identity. Do not merely forward an arbitrary `user_id` header or collapse both subjects into one shared all-powerful account. Delegation flows must specify who is the actor, who is the represented subject, and what scope is allowed to be forwarded.

## 6. Designing trust boundaries and administrative privileges

### 6.1. Who may assert what about a subject?

A trust relationship is not just "trust this IdP." It is necessary to specify which issuers are accepted, which artifacts are used, which audiences are valid, which claims are trusted, and which mappings convert claims into internal roles or attributes.

For example, a partner IdP may be allowed to authenticate partner users, but must not automatically assign enterprise system administrator roles. If an application maps every `role=admin` string from any issuer into internal privileges, trust has been expanded beyond its intended purpose.

Similarly, a workload holding a valid certificate does not automatically gain access to every resource on the same network. Specific identities and resource policies must be checked, rather than merely checking that a certificate belongs to a trusted CA.

### 6.2. Protecting operations capable of creating privileges

Identity plane administrative APIs can change how the entire system recognizes and trusts subjects. Rotating signing keys, configuring federation, creating service principals, editing role mappings, or resetting MFA all carry major impact.

Administrative privileges must be separated by duty, use appropriate authentication methods, be time-bounded where appropriate, and record change trails. Someone authorized to assist with account unlocks should not inherently be able to configure a new issuer or grant themselves administrative roles.

Recovery paths must also be considered. If every IdP recovery operation requires signing into the very IdP experiencing an outage, the organization may have no way to recover. Emergency access mechanisms must be prepared, controlled, monitored, and tested in advance—not an ad-hoc bypass opened when failure strikes.

## 7. Availability, caching, and consistency

### 7.1. Distinguishing failure types

| Failure | Possible impact | Design question to answer |
|---|---|---|
| Cannot create new sessions or tokens | New user sign-ins or workloads needing fresh credentials are disrupted | How are existing sessions and still-valid credentials handled? |
| Cannot read verification key source | Recipients cannot verify tokens using keys not yet in cache | Which cache remains valid, and when must requests be denied? |
| Authorization decision service unresponsive | No decision available for operations requiring online checks | Is there a defined fallback policy for that action? |
| Provisioning slow or failing | New permissions missing or old permissions not removed at targets | What are the deadline, job age, and risk mitigation measures? |
| Policy changes not propagated everywhere | Enforcement points use different versions | What is the acceptable lag and how is drift detected? |
| Issuing key compromised | Forged evidence could be created within the affected scope | What are the trust scope, revocation, and recipient update plan? |

The possibilities in the table depend on the specific architecture. One should neither conclude "if the IdP fails, every API stops" nor "JWTs self-verify so the IdP never affects runtime." Each actual dependency path must be inspected.

### 7.2. Caching reduces dependencies but creates stale data

Resource servers can verify certain self-contained tokens using cached keys, within configuration and protocol limits. That capability does not permit accepting expired tokens, untrusted keys, or invalid issuers.

When encountering an unknown key ID, do not skip signature checks to keep the service running. Key refresh mechanisms must be bounded and fetch from trusted configured sources, avoiding letting an arbitrary request control the key-providing endpoint.

Caches of authorization results, attributes, and trust material need corresponding scope, lifetime, and refresh mechanisms. Increasing cache lifetimes can help during central component disruptions, but also prolongs the window before changes or revocations take effect. Acceptance thresholds must be decided by operation impact, not an infinite default.

For requests lacking valid authentication evidence or a valid authorization decision, the system needs clear deny behavior. If a bounded fallback mode exists, it must be pre-designed and pre-approved by action type; do not automatically permit all requests just because a dependency is unresponsive.

### 7.3. Revocation is a flow measured up to the enforcement point

Suppose an account is disabled at 10:00. APIs might still accept previously issued tokens, or applications might hold separate sessions. Thus, the time the source changes state and the time permissions cease to have effect can differ.

The architecture should define revocation targets for each system group, track state propagation steps, and verify results at targets. Privileged accounts, sensitive operations, or workloads suspected of credential compromise may need different measures from low-risk accounts. One cannot rely solely on an "event emitted" status to assert permissions have been removed everywhere.

## 8. Ownership, monitoring, and privacy

### 8.1. Assigning responsibilities by contract

| Scope | Responsibilities to define |
|---|---|
| Identity source | Quality, freshness, and authority of input data |
| IAM platform | Authentication, credentials, trust, mappings, and provided lifecycle |
| Workload platform | How running entities are identified and issued credentials protected |
| Application owner | Account linking, business permission checks, and state in target systems |
| Data or business owner | Rules for who accesses which resources and approval conditions |
| Operations and security | Monitoring, response, recovery testing, and change traceability |

Ownership requires clear handoffs. "The IAM team issued a token" does not prove the application applied the right permissions; "the application uses SSO" does not prove the offboarding flow removed accounts at the target.

### 8.2. Functional observability

Track authentication successes and failures, credential issuance latency, verification errors by cause, key and policy freshness, provisioning backlogs, and revocation latency. Administrative audit trails must correlate configuration changes with runtime fluctuations.

Do not use full tokens or complete personal data as default log material. An event can hold a correlation ID, subject reference, issuer, outcome, and policy version suitable for investigation. References still require protection because they can correlate behavior.

The identity plane often has visibility across many applications, so overly broad logging or export configurations can concentrate sensitive data in one place. Minimizing claims per recipient, limiting shared data, and separating administrative privileges from investigation-data read access are architectural decisions to consider early.

## 9. Check your understanding

**Are an IdP and an SSO login page enough to manage the permission lifecycle?**

Not yet. You also need authoritative identity sources, provisioning and revocation flows, account linking in applications, handling of remaining valid sessions or credentials, and result verification in consuming systems.

**Is a valid token enough to permit every API operation?**

No. The system must also check permissions for the corresponding action, resource, tenant, and context. Authentication supplies only part of the input for that decision.

**Must the identity plane always be a physically isolated separate network?**

No. In this article, it is a functional and trust-flow perspective. Physical deployment must be decided per system; one component can provide multiple functions, or one function can span multiple components.

**Why must revocation latency be tracked up to the enforcement point?**

Because a state change at the source does not immediately invalidate every token, session, cache, or permission at targets. Security goals must be evaluated by actual access outcomes.

**What should a useful identity plane design show?**

Authoritative sources of identity, parties issuing and consuming evidence, where permissions are decided and enforced, lifecycle flows, and behavior when dependencies fail. Once those contracts and owners are clear, the IAM architecture can be operated, audited, and recovered on solid grounds.
