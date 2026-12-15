# Machine Identity in IAM

When a person signs in to an application, the system can use a user account, password or security key, and MFA policy to verify them. But when one service calls another service's API, a CI/CD pipeline deploys software, or an automated task connects to a database, **who is signing in and who owns those permissions?**

The answer is **machine identity**: an identity used to authenticate and authorize a technical component rather than a human operating interactively. In modern systems, the number of services, containers, jobs, bots, and integrations can far exceed the number of employees. Managing only human identities while overlooking this group leaves an organization exposed to long-lived API keys, shared service accounts, expired certificates, or unowned access.

Within **Identity and Access Management (IAM)**, machine identities must also go through a lifecycle of **source verification → identity creation → authorization → usage and monitoring → modification → revocation**. Techniques such as IdP, OAuth/OIDC, PKI, mTLS, workload identity, RBAC/ABAC, and secrets management are commonly combined to implement that lifecycle.

## 1. What Is Machine Identity?

A **machine identity** is the logical or cryptographic identification of a **non-human entity** (non-human identity, NHI), enabling systems to recognize the technical principal requesting access and associate it with policies, an owner, activity history, and permitted entitlements.

Here, "machine" does not refer only to a physical server. The subject may be an application, process, containerized service, automated pipeline, device, bot, or ephemeral cloud workload.

Examples:

- The `order-api` service has its own identity to call `inventory-api`.
- The `nightly-report` job reads aggregated data from a data warehouse.
- The `deploy-staging` pipeline obtains a short-lived token to deploy specifically to the staging environment.
- An IoT device uses a device certificate to connect securely to an ingestion platform.
- An integration bot creates work tickets via API with restricted permissions.

These identities **should not be conflated with the employee account that created them**. An employee may leave while the service continues running; in that case, the service identity still needs a new owner and a re-evaluation of its permissions. Conversely, when a service is decommissioned, its permissions must be revoked even if its original creator is still employed.

### 1.1. Distinguishing Identity, Principal, Account, and Credential

| Component | Meaning | Example |
|---|---|---|
| **Machine identity** | Stable logical identity of a technical component within governance scope. | `svc-inventory-prod` representing the production Inventory service. |
| **Principal** | Subject recognized by the authentication/authorization system in a transaction. | Subject `spiffe://example.internal/ns/prod/sa/inventory` in a SPIFFE design. |
| **Service account** | A form of account dedicated to an application or service. | Service account for a data backup job. |
| **Credential** | Proof used to authenticate or request tokens; can change while the identity stays the same. | Private key, client secret, X.509 certificate, short-lived token. |
| **Workload** | Executing unit of work using the identity. | A Pod, container, serverless function, or job. |
| **Authorization grant/role** | Assigned permission or policy governing allowed operations. | Allow only `orders:read` in the staging environment. |

An identity can go through multiple **credential rotations** without changing its identifier. Likewise, dozens of container replicas of the same service may share the *logical service identity* by design, provided there is a mechanism proving which workload is genuinely authorized to carry that identity. A static key should not be casually shared across all replicas when short-lived workload identities or dynamically issued certificates can be used.

### 1.2. Are Machine Identity and Device Identity the Same?

**Device identity** refers specifically to identifying a particular device—such as a badge reader, server, or sensor. **Workload identity** is tied to a running application or process, which may move across multiple machines. **Service identity** is typically bound to a logical service, even across many instances.

In broad usage, all three fall under machine/non-human identities, but they have **different units of ownership and lifecycles**:

- A device can be enrolled, undergo hardware replacement, and be decommissioned.
- A workload can be created and destroyed within seconds by an orchestrator.
- A service may exist for years, while tokens or certificates for individual runs are very short-lived.

Choosing the right identity granularity must be based on **what needs to be authenticated and how permissions should be scoped**. Using only a host identity to represent every application on that host can allow one application to misuse another application's privileges.

## 2. Common Forms of Machine Identity

| Form | Common Purpose | Control Points |
|---|---|---|
| **Service account** | Applications accessing databases, directories, APIs, or cloud resources. | Least privilege, owner, authentication method, environment boundaries. |
| **OAuth/OIDC client** | Applications or workloads obtaining access tokens to call APIs. | Client registration, client authentication, audience, scopes, secret/key lifecycle. |
| **Workload identity** | Pods, VMs, functions, or jobs attested by the platform. | Workload-to-principal mapping, trust policy, short-lived tokens. |
| **X.509 certificate identity** | Devices or services proving identity via certificates. | Private key, issuer, SAN/subject, validity period, rotation, and revocation. |
| **API key identity** | Integrations using a key for identification and optionally authorization. | Owner, secure storage, scope, expiration, and revocation capability. |
| **Automation/bot account** | Running tasks, administrative automation, or workflow integrations. | Separation from human accounts, logging, action restrictions. |

An **API key is not always an independent identity**: many systems treat a key as a credential belonging to an existing principal or account. Similarly, an X.509 certificate does not automatically prove authorization to perform an action; the receiving system must verify the trust chain, identity attributes, certificate status, and applicable authorization policy.

No single standard forces every enterprise to use the same identity form. What matters is managing every form through an **inventory**, clear ownership, policies, and verifiable revocation processes.

## 3. Why Do Machine Identities Easily Become Security Blind Spots?

Machine identities have characteristics that differ from human users:

1. **Continuous, automated operation**: systems call APIs around the clock without interactive login or human-style MFA prompts.
2. **Multi-layer presence**: a single service may have an IdP principal, a cloud service account, an mTLS certificate in a service mesh, and a secret for a legacy system.
3. **Mismatched lifetimes**: workloads are ephemeral, yet issued accounts and keys may persist for years.
4. **Over-permissioning for convenience**: development teams sometimes grant admin rights to quickly bypass integration errors.
5. **Lack of natural offboarding triggers**: no HRIS record signals that a bot or cron job is no longer in use.

A typical risky setup places **long-lived client secrets or API keys** in source code or environment variables copied across many machines. If leaked, anyone can authenticate as the service without signing into an employee account. If the whole organization shares a single service account, logs also cannot trace which workload was responsible.

However, the risk is not simply that "machines lack strong passwords." The core issue is that **identity proof, permission scope, and credential lifecycle are not tightly bound to the active workload**.

## 4. How Machine Identity Participates in IAM

A model can be organized into four layers:

- **Identity source and inventory**: application catalog, deployment systems, devices, or service management configs; determines whether a workload is valid and who is accountable.
- **Trust/authentication mechanism**: IdP, token service, PKI, or workload identity platform verifying the subject.
- **Authorization enforcement point**: API gateway, resource server, cloud IAM, database, or service mesh checking permissions.
- **Governance and audit**: approvals, inventory, entitlement changes, rotation, periodic certification, and reconciliation.

```mermaid
flowchart LR
    D["Service catalog / Deploy pipeline<br/>Owner, workload, environment"] --> I["Identity registry / IdP / PKI<br/>Establish identity, trust"]
    W["Running workload"] --> A["Workload attestation<br/>OIDC token / certificate"]
    I --> A
    A --> T["Token service / STS<br/>Scoped credentials"]
    T --> R["API / Cloud / Database<br/>Check permissions"]
    D --> P["IAM / IGA policies<br/>RBAC, ABAC, approvals"]
    P --> R
    A --> L["Audit / Reconciliation"]
    R --> L
    P --> L
```

This diagram is a conceptual illustration. In specific implementations, the IdP and token service may be the same component; PKI and IdP may use different protocols. A machine identity also does not necessarily go through the user SSO system.

### 4.1. Authentication and Authorization Are Two Separate Steps

Suppose `billing-worker` holds a valid certificate:

1. The target system verifies the certificate against a trusted CA and inspects the identity bound to the certificate.
2. The system maps the certificate identity to the `billing-worker` principal.
3. The authorization policy decides this principal may only publish messages to the `billing-events` queue.
4. A request to delete customer data must be denied if the corresponding permission is absent.

**A valid certificate does not equal admin rights**. Likewise, a properly signed access token still requires validating issuer, audience, expiration, other conditions, and scopes/claims per the resource server's rules. A system can succeed at authentication and still **deny access**.

## 5. Methods for Authenticating Machine Identity

### 5.1. Static Secrets: Passwords, API Keys, and Client Secrets

The simplest approach stores a secret for an application, which the application presents when connecting. Many systems support this, but it incurs high operational overhead:

- Secrets must be issued, distributed, stored, and rotated securely.
- Copying secrets makes it hard to know how many copies exist.
- A leaked secret can be used from another environment unless additional constraints are enforced.
- When an owner leaves a project, it is difficult to determine which secrets they could read.

If static secrets must be used, store them in an appropriate secrets manager, restrict read access, never commit them to repositories or logs, set expiration/rotation dates, and maintain rapid revocation procedures. **Rotation** must be designed to accept two overlapping versions during a transition window if supported, preventing service outages during key replacement.

### 5.2. X.509 Certificates and mTLS

With **mutual TLS (mTLS)**, both caller and receiver can authenticate via certificates. Service identities can be embedded in certificate attributes following appropriate conventions or standards, and systems must verify the CA, key usage purposes, validity period, and related constraints.

Operational concerns to manage:

- Where is the private key generated and stored? Which user or process can access it?
- Who is authorized to issue certificates for which workload names?
- How long do certificates live, and how are they renewed before expiration?
- When a workload is revoked, how do receiving systems detect and reject the old certificate?
- Controls must account for update propagation latency in revocation lists/policies rather than assuming instant revocation everywhere.

mTLS is useful when services need mutual authentication at the transport layer. **Business-level authorization** still requires additional checks based on identity and action.

### 5.3. Workload Identity Federation and Short-Lived Tokens

A modern approach lets the workload runtime platform attest **which job, Pod, or service is executing**, then allows the workload to exchange short-lived proof for a token to access resources. For example, OIDC federation and a provider's Security Token Service (STS) may be used; details depend on the platform.

Conceptual example:

```mermaid
sequenceDiagram
    participant P as CI/CD Pipeline
    participant I as Trusted Issuer
    participant S as Token service / STS
    participant R as Artifact registry

    P->>I: Request workload proof
    I-->>P: Token with subject, audience, expiry
    P->>S: Exchange token per trust policy
    S->>S: Verify issuer, signature, audience, claims
    S-->>P: Short-lived, scoped credential
    P->>R: Pull artifact with credential
    R->>R: Check resource/action permissions
    R-->>P: Result
```

This allows the pipeline to perform its job without carrying a cloud key that lives for months. However, federation is only secure when the **trust policy is sufficiently strict**: it must constrain the exact issuer, audience, repository/project, environment, or workload subject based on trustworthy claims genuinely guaranteed by the issuer.

For instance, trusting every token from a CI/CD issuer without restricting which pipeline may represent production could allow an unintended workload to obtain production privileges.

### 5.4. SPIFFE/SPIRE and Service Identity

In some distributed architectures, **SPIFFE** defines a URI-based workload identity model (SPIFFE ID) and corresponding verifiable identity documents; **SPIRE** is an implementation that can issue and manage workload identities based on workload/agent attestation.

Illustrative identity example:

```text
spiffe://example.internal/ns/payments/sa/billing-worker
```

This format represents a workload with an identity independent of ephemeral IP addresses. However, receiving a SPIFFE ID must rely on attestation mechanisms and registration policies; self-asserting a URI does not create a trusted identity. Receiving systems must still enforce authorization policies against that identity.

## 6. Machine Identity Lifecycle: Mapping to Joiner–Mover–Leaver

The **Joiner–Mover–Leaver (JML)** model in IAM is typically introduced using HR events. For machine identities, the same thinking applies, except the **event triggers** come from the lifecycle of applications, workloads, devices, integration contracts, or infrastructure.

| Stage | Machine Identity Event | Key Tasks |
|---|---|---|
| **Joiner / Onboard** | Service registered, device placed into use, integration approved. | Verify workload/owner; create principal; issue credentials or configure federation; grant least privilege. |
| **Active / Operate** | Workload operates normally. | Monitor usage; renew tokens/certificates; rotate on schedule; log audits and review permissions. |
| **Mover / Change** | Service changes environment, migrates clusters, changes responsibilities, or integrates additional APIs. | Recompute permissions; update trust/attributes; grant needed new permissions and revoke old ones. |
| **Suspended / Incident** | Workload shows signs of compromise or lacks a verified owner. | Suspend access, revoke credentials/sessions where supported; assess impact. |
| **Leaver / Offboard** | Service decommissioned, job retired, device disposed, integration terminated. | Block authentication; revoke roles, tokens/keys/certificates; clean up dependencies and confirm access removal. |
| **Retained / Archived** | Only records remain for operations/audit. | Retain necessary records per policy; no remaining access rights. |

### 6.1. Joiner: Proving the Workload Exists and Has an Owner

When creating a machine identity, the following questions must be answered:

1. Which workload is requesting the identity? Is there a managed application code or deployment object?
2. Which team is accountable for the security and operation of the identity?
3. Is the identity used in `dev`, `staging`, or `prod`? Is cross-environment access genuinely needed?
4. What **specific actions** on which resources are required?
5. Which authentication method is used, and who can issue or retrieve credentials?
6. When must the identity be reviewed or automatically expire?

Minimum inventory metadata can be represented as follows (illustrative YAML for governance data, **not a universal IAM schema**):

```yaml
identityId: svc-inventory-sync-prod
kind: workload
application: inventory-sync
environment: production
ownerTeam: supply-platform
technicalContact: platform-oncall
purpose: "Sync inventory to reporting service"
authentication:
  method: workload-federation
authorization:
  resource: inventory-events
  actions:
    - events.publish
reviewAfter: "2027-02-01"
lifecycle:
  state: ACTIVE
```

The owner field must reflect current accountability. If a team is dissolved or a system changes hands, ownership must be formally transferred. Personal email addresses should not serve as the sole owner record for long-lived identities.

### 6.2. Mover: Reducing Privileges When Systems Evolve

Suppose a job previously read sensitive data directly, and the architecture later shifts to consuming sanitized data via a new API. A proper Mover update means:

- Granting permission to call the new API per policy.
- Revoking old direct read permissions on the database.
- Deleting unused legacy credentials or cloud permissions.
- Updating trust policies when the workload moves to a different platform/cluster.
- Reconciling to confirm the old resource genuinely denies requests from that identity.

Simply adding new permissions without reviewing old ones causes machine accounts to accumulate **residual access**, just like employee accounts.

In **RBAC**, the change might involve removing the `db-reader` role and granting `api-publisher`. In **ABAC**, access also depends on environment labels, namespace, workload type, owner, or resource sensitivity. Attributes must come from a trusted source rather than allowing a workload to arbitrarily self-declare labels used for authorization.

### 6.3. Leaver: Stopping a Service Does Not Mean the Identity Is Revoked

When a service is deleted from a cluster, its service account or API key may still exist in external service providers. Conversely, a principal may be deleted while previously copied keys continue working in systems without synchronized state.

A reliable Leaver flow should:

1. Receive the decommission event from the service/workload governance source or owner decision.
2. Block issuance of **new credentials** for that identity, disabling trust bindings or accounts as needed.
3. Revoke permissions in each target application; revoke/expire existing credentials as supported.
4. Check access paths via API keys, refresh tokens, certificates, secrets, or local accounts.
5. Record outcomes per system; create remediation tasks for failures.
6. Archive evidence and clean up unused resources per policy.

For certificates/tokens that **cannot be revoked immediately**, account for remaining expiration time and blocking capabilities at the resource server/gateway. Short lifetimes reduce the window of exposure, but do not replace explicit access denial at the target system during urgent incidents.

## 7. Permission Management: Least Privilege, RBAC, ABAC, and Privileged Access

In machine identity management, **least privilege** does not mean "grant the fewest roles by count"; it means allowing only the **actions, resources, environments, and durations** genuinely required.

A simple illustrative policy:

```json
{
  "subject": "svc-inventory-sync-prod",
  "resource": "inventory-events",
  "actions": ["events.publish"],
  "conditions": {
    "environment": "production"
  }
}
```

This is **conceptual policy JSON**, not universal configuration syntax for AWS, Azure, Google Cloud, or any specific API gateway. In production systems, each component must map to the policy language and enforcement mechanisms of the target platform.

### 7.1. RBAC

**Role-Based Access Control (RBAC)** works well when multiple workloads share the same responsibilities. For example, a `report-writer` role grants permission only to generate reports in an assigned area. Roles can be assigned to individual job or service principals.

Avoid granting system-wide administrative roles just to perform a single data operation; also avoid sharing an overly broad role across both production and test workloads.

### 7.2. ABAC

**Attribute-Based Access Control (ABAC)** adds conditions from subject and resource attributes: `environment=prod`, `namespace=payments`, `dataClassification=internal`, or allowed region. For example, a staging pipeline must not deploy a production release even if both hold a "deployer" role.

Because attributes directly affect access decisions, the system must establish **who is authorized to attach and verify them**, especially when attributes originate from tokens or deployment platform metadata.

### 7.3. JIT and Privileged Access

Special tasks such as running production migrations, restoring data, or administering clusters should use **Just-in-Time (JIT)** access: time-bound grants with appropriate approvals/constraints that expire automatically. If long-lived privileged accounts are unavoidable, strengthen controls around credentials, scope, access sessions, and auditing.

A machine identity should hold only the permissions needed for its own workload; it must not be "borrowed" to bypass user access controls or approval workflows.

## 8. Practical Example: CI/CD Pipeline Deploying to Staging

Suppose a repository has an automated pipeline deploying a test application. The goal is to let the pipeline push releases to staging without storing long-lived cloud admin keys in environment variables.

**Step 1 — Registration:** The platform team registers identity `ci-release-staging`, its application, owner, valid repository/workflow, and the staging environment.

**Step 2 — Trust Setup:** The token service accepts OIDC proof only from the verified CI/CD issuer; the trust policy restricts to the exact repository, workflow, and staging environment using trustworthy claims.

**Step 3 — Authorization:** The principal receives a role allowing only artifact uploads and updates to necessary staging resources, with zero access to production.

**Step 4 — Execution:** On each run, the pipeline fetches a token from the issuer, exchanges it for short-lived credentials, and executes the deployment. All actions are attributed to the principal along with appropriate run context.

**Step 5 — Mover:** When migrating to another CI/CD tool or changing workflows, the platform team updates trust rules and revokes permissions for the old path.

**Step 6 — Leaver:** When the pipeline is retired, the old trust and associated roles are disabled; verification ensures no tokens or credentials remain in unauthorized use.

Unlike storing a static API key, **every run is attested by workload context** and credentials are short-lived. However, security still depends on issuer policy, trust configuration, operational permissions, and verification of actual transactions.

## 9. Coordinating IdP, SSO, SCIM, and Machine Identity Systems

In the IAM lifecycle, user-oriented mechanisms may intersect with machine identities but do not automatically manage every workload.

| Mechanism | Relevance to Machine Identity | Limitations to Understand |
|---|---|---|
| **IdP** | Can store application/client principals, issue tokens, or establish identity links. | Must specify which IdP is authorized to issue workload tokens and which principal applies at targets. |
| **SSO** | Primarily supports interactive user logins via SAML/OIDC; sometimes shares IdP infrastructure with apps. | Employee SSO does not inherently solve pipeline or service-to-service authentication. |
| **SCIM** | Can manage account/group lifecycle objects in applications where both sides support the flows. | SCIM is not a universal protocol for issuing workload identities, rotating secrets, or revoking active tokens. |
| **RBAC/ABAC** | Applies permissions and access conditions to machine principals. | Requires trusted attribute sources and readback of effective permissions. |
| **PKI/mTLS** | Authenticates devices/services via certificates and private keys. | Certificate, key, trust, expiration, and revocation management form a separate lifecycle track. |
| **IGA / Governance** | Manages owners, approvals, reviews, SoD, exceptions, and evidence. | Tools are only effective when the machine identity inventory is kept current. |

An application may use SSO for employees while using OAuth client credentials or workload federation for APIs. Both identity types must be authorized and audited distinctly so a service account cannot arbitrarily impersonate a human user.

## 10. Inventory, Monitoring, and Auditing of Machine Identities

To revoke a machine identity, you must first **know it exists**. Inventory should aggregate from service catalogs, cloud accounts, secrets managers, certificate authorities, IdPs, CI/CD, API gateways, clusters, and application systems. Each record should include:

- Identifier/principal and all associated accounts or credentials.
- Workload type, application, environment, and accountable owner.
- Business purpose, granted permissions, target resources, and enforcement points.
- Authentication method, credential management location, issuer, and validity period.
- Issuance date, last used timestamp (if measurable), review/rotation dates, and expiration.
- Lifecycle state, requests/approvals, revocation events, and reconciliation results.

**Never place actual secret values into inventory records or audit logs.** Store only metadata references to the vault or certificate manager, appropriate fingerprints/IDs, and traceability details.

### 10.1. Key Audit Questions

1. Who is accountable for identity `svc-x`, and why is it still active?
2. Do effective permissions exceed the target policy?
3. Are there service accounts unused for a long time that still retain sensitive permissions?
4. Which credentials are overdue for rotation, expired, or issued from an unapproved source?
5. Are any identities tied to decommissioned projects, services, or contractors?
6. Did a Leaver event actually block access across all targets, or merely create a request?
7. Are there access events using a service credential from an unusual environment or scope?

### 10.2. Operational Metrics

| Metric | Interpretation |
|---|---|
| **Owned identity coverage** | Percentage of machine identities with a valid owner and business purpose. |
| **Credential age / expiry exposure** | Count of long-lived, expiring, or overdue-for-rotation credentials. |
| **Overprivileged principal count** | Count of identities identified with permissions exceeding current need. |
| **Orphan machine identity count** | Count of identities no longer linked to a valid workload or owner. |
| **Offboarding latency** | Time from service retirement until access is actually blocked. |
| **Reconciliation coverage** | Percentage of target systems where actual permissions and state can be reconciled. |
| **Failed revocation tasks** | Count of revocation tasks that failed or lack completion evidence. |

An alert like "certificate expires in 7 days" is a useful operational signal; a finding like "production principal has no owner" is a governance issue. Both belong to the machine identity lifecycle, but require different handling.

## 11. Credential Rotation and Incident Response

**Rotation** replaces an existing credential with a new one. **Revocation** renders a credential or permission no longer acceptable. **Deprovisioning** removes accounts/entitlements when an identity is no longer authorized to operate. These three operations are related but not synonymous.

Example when an API key is suspected of compromise:

1. Identify the identity, owner, target systems, and permission scope the key represents.
2. Assess ongoing risk; when immediate blocking is required, revoke the key or restrict permissions directly at the target system.
3. Issue a replacement credential to the legitimate workload over a secure channel.
4. Update the application to use the new credential, verify functionality, and inspect logs for unauthorized usage.
5. Locate all copies of the old key; update policies to reduce recurrence risk.
6. Document the timeline and verification results per incident response procedures.

If the old key was shared across multiple services, revoking it can cause widespread outages. This is why **identities and credentials must be separated per workload/application** instead of grouping many systems under one shared key.

With short-lived credentials, exposure from a single leak is bounded by lifetime, though a token can still be abused until expiry if the target system lacks early revocation. Therefore, combine **reasonable TTLs, permission controls, anomaly detection, and revocation plans**.

## 12. Common Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Using an employee account for automation. | When the employee transfers or leaves, jobs break or retain personal privileges. | Use dedicated technical principals with team-based ownership. |
| Sharing one service account system-wide. | Hard to attribute actions and large blast radius. | Separate identities by application, environment, and purpose. |
| Storing client secrets/API keys in repositories. | Secrets get copied and remain leaked long-term. | Use a vault; prefer federation/short-lived credentials where feasible. |
| Granting admin roles "to make sure it works." | A compromised workload can act far beyond its duties. | Define specific actions/resources and enforce least privilege. |
| Rotating secrets without reviewing permissions. | Identity retains residual privileges. | Review authorization policies alongside rotation schedules. |
| Only deleting Pods/servers on decommissioning. | Principals, certs, tokens, and accounts in other systems persist. | Run Leaver workflows across targets and verify via readback. |
| Relying solely on the IdP account list. | Misses cloud principals, certificates, local accounts, and API keys. | Inventory from multiple sources and reconcile periodically. |
| Not checking audience/issuer/trust claims. | Out-of-scope workloads may obtain unintended tokens. | Strictly constrain trust policies. |
| Lacking an owner or review date. | Identity is forgotten and becomes residual access. | Require owner, purpose, status, and review/expiry dates. |

## 13. Case Study Exercise

A team runs a nightly `invoice-exporter` service. The service uses a non-expiring API key to read all invoice data across both staging and production. The key is stored in an environment variable on a shared server. The engineer who built the integration transferred to another department. After migrating to a new architecture, the old job is no longer used, yet the API key still works.

Try answering:

1. What are the **machine identity**, **credential**, **workload**, and **owner** in this scenario? Which information is unclear?
2. Which events correspond to **Mover** and **Leaver**?
3. Why does deleting only the source code/job fail to fully resolve the risk?
4. What must be verified at the target API to conclude that access has been revoked?
5. If re-implementing the job, how would you reduce privileges and avoid relying on long-lived static keys?

**Suggested solution:** The team must verify which account/principal the API key represents, assign a new owner to make decisions, reconcile actual usage, revoke permissions and the key for the old job, and confirm the API rejects requests using the old credential. If building a new version, separate staging/production, grant read-only access strictly to the required dataset, prefer short-lived credentials or federation where supported, and set a review date.

## Conclusion

A **machine identity** is used to identify and authorize a service, workload, device, or automated task. It may correspond to a service account, OAuth client, workload identity, certificate, or API key, but **the identity itself** must be distinguished from the **credentials used to prove it** and the **permissions granted to it**.

In the IAM lifecycle, machine identity management must span from **registration, provenance verification, owner assignment, and least-privilege grants**, through **rotation, role/attribute updates, and periodic reviews**, to **deactivation, credential/permission revocation, and outcome reconciliation**. Joiner–Mover–Leaver thinking remains valuable, with triggers driven by the workload lifecycle rather than HR records alone.

A well-governed system can clearly answer: *which workload does this technical identity belong to, who is accountable, why does it hold its current permissions, when do its credentials expire, and how do we prove access was revoked when no longer needed?*
