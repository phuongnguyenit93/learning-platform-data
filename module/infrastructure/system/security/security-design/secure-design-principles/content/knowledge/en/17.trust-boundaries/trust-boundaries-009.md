# Never Infer Trust from Network Location

> **Chapter:** Trust boundaries  
> **Module:** `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`  
> **Focus:** Design trust boundaries around **verified identity, permissions for actions and resources, trusted context, and impact control**—never assume private IPs, VPNs, VPCs, subnets, or connections from a service inside a cluster suffice to grant authority. This lesson integrates least privilege, secure defaults, defense in depth, fail secure, attack surface reduction, and pre-deployment architecture decision review.

## 1. The Problem: "It Came from the Internal Network So It's Allowed"

A SaaS system exposes an admin endpoint `POST /internal/reports/{id}/export`. The public gateway requires user login, checks per-report permissions, and rate-limits exports. Meanwhile, the internal endpoint checks only whether the source IP belongs to a private range; any service in the same VPC can call the endpoint with an arbitrary `tenant_id` parameter.

On normal days, no external user hits that endpoint directly. Yet if a workload is misconfigured with wrong permissions, an app with a URL-fetching feature is abused, an employee connects over VPN from a compromised device, or a pipeline deploys incorrectly, requests can still **originate from an internal IP**. The endpoint has no idea who actually made the call, what operation was authorized, or which tenant owns the report. The network path has turned into a **bypass** around business policy.

Here is the core error: **network location is not an identity, and even less a license to access resources**.

Internal networks, subnets, and VPNs remain valuable protections: they reduce external exposure, limit reachability, support segmentation, and shrink the attack surface. However, they are only **one part of multiple security conditions**. Distinguish "how did this connection get here?" from "which principal has permission to perform this action on this object?".

### Learning objectives

After this lesson, learners can:

1. Distinguish **network reachability**, **channel authentication**, **workload identity**, **end-user identity**, and **authorization**.
2. Identify trust boundaries across client–gateway–service, service-to-service, queue/worker, database, cloud control plane, and external integration flows.
3. Explain why IP allowlists, subnets, VPNs, private endpoints, and mTLS are valuable controls yet **insufficient** to replace action- and resource-level permissions.
4. Analyze risks from `X-Forwarded-For`, `X-User-Id`, untrusted proxies, SSRF, context spoofing, and *confused deputies*.
5. Design authentication and authorization at every point capable of causing impact, with fail-secure error handling.
6. Build a test matrix proving a workload inside the network still cannot read, modify, export, or administer out-of-scope assets.

## 2. What Is a Trust Boundary?

A **trust boundary** is where information, requests, permissions, or results move from one context with a given set of security assumptions into another. What holds on the sending side does not automatically become authoritative truth on the receiving side.

A boundary can lie:

- Between a browser and an API.
- Between a gateway and a backend.
- Between two microservices in the same VPC or namespace.
- Between an API and a worker consuming jobs from a queue.
- Between an application and a database, object storage, KMS, or IAM.
- Between tenant A and tenant B even inside a shared process.
- Between a business service and support/operational tools.
- Between a process parsing untrusted files and a higher-privilege host process.

To spot boundaries, ask:

1. **Who can control the data on the sending side?**
2. **Who owns or verifies the attributes used for decisions on the receiving side?**
3. **Which privileges are exercised when the next processing step runs?**
4. **What are the consequences if the sender is compromised or sends bad data?**

For example, a gateway may authenticate a JWT and send `X-User-Id` to a service. The trust boundary between gateway and service holds only if the service **cannot be reached by other callers sending self-declared headers**, and the channel or assertion mechanism can prove the context's provenance.

### 2.1. Trust dimensions that must stay separate

| Evaluation dimension | Question | Must not be inferred |
|---|---|---|
| **Network reachability** | From where can this endpoint/port be reached? | Reachable does not mean permitted to read data |
| **Channel protection** | Is transit data protected and peer-authenticated? | TLS does not replace resource authorization |
| **Workload identity** | Which process/service is calling? | Valid service does not mean acting for all users |
| **User/delegated identity** | On whose behalf is the action running, based on what proof? | Logged-in user does not hold full tenant rights |
| **Authorization** | Can the principal perform the action on the resource in this context? | A read `ALLOW` does not grant delete/share |
| **Data integrity** | From which source do attributes like tenant/owner/classification arrive? | Client-sent fields do not become truth via internal networks |
| **Control-plane privilege** | Who can alter IAM, policies, routing, or secrets? | Operators configuring systems cannot automatically view all records |

**Risk context** such as IP, device, connected network, and time of day can serve as supplementary policy signals. Never interpret them as a blanket pass replacing identity and object-level permissions.

## 3. Why Are Network Labels Insufficient to Infer Authority?

### 3.1. Private IPs describe only topology addresses

An IP in a private range may come from a VPC container, internal VM, NAT, proxy, or VPN-connected machine. It **does not** prove:

- The end user authenticated.
- The workload was authorized to call that exact API.
- The requested tenant has a valid relationship with the principal.
- The request was not triggered via SSRF or an exploited service.
- The caller could not alter headers or parameters.

Private addresses are useful for **limiting connectivity**, yet "belongs to RFC1918" or "came from subnet X" can never fabricate `document.read` or `payment.refund`.

### 3.2. VPN is network entry, not business privilege

A VPN may authenticate a device/user for **entry into a network scope**. Once inside, a compromised device or ordinary network user still must not be able to call `/admin/grantRole` or read another customer's reports. Every protected action needs appropriate authentication/authorization layers.

### 3.3. VPC, subnet, namespace, and private endpoints

| Mechanism | Real value | Error if treated as sole trust source |
|---|---|---|
| **VPC/subnet/private endpoint** | Limits connection paths, supports segmentation | Any reachable workload can call unauthenticated APIs |
| **Firewall/security group/network policy** | Allows or blocks flows by source/dest/port, per system | Overly broad rules or permitted processes calling wrong actions |
| **Kubernetes namespace** | Organizes resources, scopes/partitions when combined with other controls | Namespaces neither authenticate callers nor guarantee full tenant isolation |
| **VPN/bastion** | Reduces exposure of ops interfaces; strengthens entry control | "On VPN" used in place of admin authentication and authorization |
| **IP allowlist** | Reduces traffic from unwanted sources by observed address | NAT, proxies, dynamic IPs, shared workloads, or compromised hosts break authority |
| **Service mesh** | Supports mTLS, workload identity, connection policies per config | Service auth does not evaluate user or object business permissions |

Do not read this table as a reason to drop network controls. **Defense in depth** typically requires both network segmentation **and** identity/resource controls; each layer addresses different failure modes.

## 4. The Source IP Problem: Whose Address Is Being Observed?

In modern infrastructure, a request may traverse CDNs, reverse proxies, load balancers, API gateways, and service meshes. **The TCP peer IP address at a given hop** may be the nearest proxy rather than the original client.

```mermaid
flowchart LR
    C["Client"] --> CDN["CDN / edge proxy"]
    CDN --> LB["Load balancer"]
    LB --> G["API gateway"]
    G --> S["Backend service"]
    C -. "Client can self-set X-Forwarded-For" .-> CDN
    G -->|"Verified context if any"| S
```

Some systems use `X-Forwarded-For`, `Forwarded`, or similar headers to preserve the hop IP chain. Those headers are **HTTP peer-supplied data** until an explicit trust chain exists:

- Clients can set headers matching names proxies typically use.
- A proxy might append rather than strip, or an untrusted upstream might inject values.
- Backend services might be called directly without traversing the standard proxy.
- A "trust all proxies" configuration can cause client-claimed IP attributes to be treated as verified.

### 4.1. If using client IP as a signal, specify trusted sources

A sound design requires:

1. Enumerating **which proxies/hops are permitted** to attach or forward client IP attributes.
2. Blocking unauthorized direct access to backends, or having backends authenticate assertion provenance.
3. Stripping or verifying client-supplied headers before feeding them into trusted mechanisms.
4. Defining how proxy/forwarded chains, address parsing, hop counts, and malformed values are handled.
5. Never treating a parsed IP as a business license; use it only for risk assessment, logging, or network policy within scope.

**Never use `X-Forwarded-For` to grant admin rights just because its value equals a corporate IP.** For administrative access control, use operator identity, strong authentication, action permissions, policy-compliant sessions/devices, plus network restrictions.

## 5. Authenticating a Service Differs from Authorizing an Action

Suppose `Report API` receives a request from `notification-service` over mTLS with a validly issued certificate. That can prove **the calling workload is `notification-service`** within the infrastructure model.

Yet this request:

```json
{
  "tenant_id": "tenant-B",
  "action": "export_all_reports",
  "requested_by": "platform-admin"
}
```

provides zero proof `notification-service` is allowed to export all of B's reports, or that the action legitimately represents `platform-admin`. Fields in the body are **claims**, not automatically user identity and authority.

### 5.1. Three control layers in service-to-service calls

| Layer | Contract | Example |
|---|---|---|
| **Channel/workload** | Which service may connect to this endpoint? | Workload identity, mTLS, network policy, service token audience |
| **Delegation/business** | Is the caller executing its own task or acting for a user? | Downscoped tokens, scoped grants, verified job references |
| **Resource permission** | Which action on which resource may the actor perform right now? | `report.export` on tenant B's report per current permission state |

A service may be allowed to **send notifications** without permission to **read raw source data**; a worker may be allowed to export reports for an approved job without permission to export arbitrarily using a caller-supplied `tenant_id`.

### 5.2. Watch `audience`, `scope`, and lifetime

For signed or delegated tokens, verify issuer, audience, validity, scopes, subject binding, and revocation per chosen protocol. Never forward a gateway-audience token to every service as an "all-access internal ticket."

If mTLS only authenticates peers at transport without checking action/resource at the service, the architecture remains vulnerable to **confused deputy**: high-privilege services executing unauthorized requests on behalf of lower-privilege callers.

## 6. End-to-End Scenario: Multi-Tenant Report Export API

Consider a platform with tenants A, B, and C. User A can create and read reports in A, with no permissions in B. System paths:

```text
Browser
  -> Public Gateway
  -> Report API
  -> Queue
  -> Report Worker
  -> Database
  -> Private Result Storage

Support Tool -> Internal Report API
Cron Service -> Internal Report API
Cloud Admin -> IAM / DB / Bucket Policy
```

### 6.1. Design with flawed trust assumptions

```mermaid
flowchart TD
    U["Tenant A user"] --> GW["Gateway: JWT"]
    GW --> API["Public API: per-report permissions"]
    API --> DB[("Multi-tenant DB")]
    IN["Workload in VPC"] --> INTERNAL["Internal export API: IP allowlist only"]
    INTERNAL --> W["Worker: broad DB credentials"]
    W --> DB
    W --> ST["Result storage"]
    U -. "Direct download path?" .-> ST
    ADMIN["Admin/control plane"] --> DB
    ADMIN --> ST
```

Public paths are reasonably controlled, yet the **internal export API** relies on network location alone. If an authorized VPC workload is exploited or tricked into calling on someone else's behalf, it can export B's reports. Broad DB credentials on the worker widen the blast radius further.

### 6.2. Security invariants to preserve

```text
R1. Tenant A user cannot read/export B's reports without permission.
R2. A connected workload cannot self-select actor/tenant to escalate rights.
R3. Export jobs run only with verified source, action, resource, and preconditions.
R4. Workers access only data needed for their task per least privilege.
R5. Result objects are not public by default; download rights checked independently.
R6. Timeouts, missing attributes, or PDP ERRORs never create a new ALLOW.
R7. Only eligible people/workflows alter IAM, bucket policies, and DB privileges.
R8. Audits, backups, and internal APIs do not become secondary leak paths.
```

### 6.3. Redesigned architecture

```mermaid
flowchart LR
    U["User"] --> GW["Gateway: authentication, rate limit"]
    GW --> API["Report API PEP: subject, action, resource"]
    INT["Internal workload"] --> WA["Workload identity + scoped API PEP"]
    WA --> API
    API --> Q["Queue: job reference, scoped context"]
    Q --> W["Worker PEP: source + execution policy"]
    W --> DB[("DB: restricted role")]
    W --> ST["Private result storage"]
    U --> DL["Download PEP / bounded capability"]
    DL --> ST
    IAM["Control-plane IAM"] -. "Separated admin privileges" .-> W
```

Key changes:

1. **Internal API verifies workload identity**, never relying solely on CIDR; checks which operation types the service may invoke.
2. If acting for a user, requires **trusted delegated identity** binding source, scope, and expiry. If an autonomous system task, requires dedicated service action/resource permissions.
3. **Report API PEP** enforces permissions by report, tenant, action, and state; never trusts header/body `tenant_id` as authority.
4. **Queue** carries job ID, source, action, resource, and verified scope—never unneeded high-privilege credentials.
5. **Worker PEP** verifies job, execution permissions, and policy state using a workload identity with minimal DB/storage rights.
6. **Storage** stays private; downloads pass through Download PEP or capabilities with scope/TTL matching revocation requirements.
7. **Control-plane privileges** are kept out of runtime; audits, approvals, and revocation protect policy edits.

**Crucial:** Even when blocking Internet traffic to internal APIs, prove an under-privileged internal service **cannot achieve the same unauthorized result**. Non-bypassability applies across all access paths, not just the gateway.

## 7. Modeling a Trusted Access Decision

An authorization query must bind concrete elements:

| Element | Question | Example |
|---|---|---|
| **Subject** | Who is requesting or on whose behalf is the action delegated? | `user-A`, `report-worker-cell-2` |
| **Action** | Which specific protected operation? | `report.read`, `report.export`, `report.delete` |
| **Resource** | Which resource? Who/which tenant owns it? | `report-B-42`, metadata returned by DB |
| **Context** | Which conditions affect the decision? | Current rights, classification, session, delegation source |
| **Policy** | Which version and rule combination? | Approved, deployed policy |
| **Validity** | Until when and in what scope is the decision usable? | Only specified action; appropriate TTL/revocation mechanism |

Pseudocode at the enforcement point:

```text
function exportReport(request):
    actor = verifyCallerIdentity(request)
    if actor is not VERIFIED:
        return REJECT

    report = trustedMetadata.load(request.reportId)
    if report is UNKNOWN:
        return REJECT

    delegation = verifyDelegatedContextIfNeeded(request, actor)
    if delegation is INVALID:
        return REJECT

    decision = policy.evaluate(
        subject=effectiveSubject(actor, delegation),
        action="report.export",
        resource=report,
        context=verifiedRequestAndTenantContext()
    )
    if not isValidAllowForThisOperation(decision, report, actor):
        return REJECT_OR_CONTROLLED_ERROR

    return scheduleScopedJobWithIntegrity(report, actor, decision)
```

This pseudocode does not mandate a remote PDP hop per request; local policies or valid caches can work if validity preconditions hold. What is forbidden is **auto-filling `actor=admin` for private IPs**, or reusing a decision on report A to export report B.

### 7.1. Network location as an additive policy attribute

For example, a sensitive policy may require:

```text
ALLOW only when
  verified_subject_has_permission
  AND resource_action_is_allowed
  AND authentication_strength_is_sufficient
  AND connection_context_satisfies_approved_network_condition
```

If policy mandates accessing over a specific admin channel, the network condition is **additive**. IP addresses must come from trusted sources, and failing the network condition denies the action even with valid business permissions. Network conditions **must never turn a permission denial into an allow**.

## 8. SSRF: Requests "Coming from Inside," Yet Controlled by Whom?

**Server-Side Request Forgery (SSRF)** occurs when a server-side app makes requests to addresses controllable directly or indirectly by a less-trusted source. If the server has network paths to internal services, attackers can turn the server itself into an "internal" connection source.

For example, a feature fetches preview images from a customer-entered URL. The image-fetching process can reach admin ports on the same network. If the admin port checks only source IP, requests from this process may appear trusted even though **the original intent came from an external Internet user**.

### 8.1. Why a firewall alone does not solve everything

Firewalls block some paths, yet if an application genuinely needs internal connectivity, it can still be abused within that scope. Solutions require multiple layers:

1. **Eliminate arbitrary URL fetching** if unnecessary; allow only purpose-registered sources.
2. **Restrict egress** of processes handling untrusted content, separating them from unneeded DBs, KMS, metadata, and control-plane APIs.
3. Validate scheme, host, port, DNS resolution, and redirects per designed approach; never trust a single hostname string match.
4. **Internal targets still authenticate/authorize** by workload and action rather than source IP.
5. Cap responses, timeouts, fetch counts, and returned data, preventing the server from acting as an arbitrary read/exfil proxy.
6. Never forward cookies, bearer tokens, API keys, or internal headers to caller-selected URLs.

Remember: **SSRF clearly shows that a request's network location does not reflect who controls that request**.

### 8.2. DNS, redirects, and chained checks

A hostname can resolve to different addresses over time or after redirects. Checking a URL before connecting without binding the actual destination creates a *time-of-check/time-of-use* (TOCTOU) gap. Designs must control actual connection targets, use egress proxies/allowlisted destinations where fit, and protect internal resources independently.

Never rely on one URL regex to claim all SSRF paths are closed.

## 9. Internal Networks Also Face Lateral Movement and Confused Deputies

When a workload is compromised, attackers leverage its **existing reachability** to pivot to other services. If target services assume "internal is safe," an initial foothold can escalate into reading data, granting roles, or altering configs.

| Behavior | Dangerous assumption | Real control |
|---|---|---|
| Service A calls API B directly | A has a VPC IP so all RPCs are allowed | B authenticates workload and checks action/resource |
| Worker holds full DB read rights | Worker runs in a private network so risk is low | Task- and resource-scoped DB roles, audit |
| Process A commands high-privilege service | mTLS channel means body is an authorized command | High-privilege service verifies caller, delegation, action, and target |
| Auxiliary API alters IAM state | Endpoint is non-public so no policy needed | Control-plane IAM separates rights, approvals, and audit |
| Service fetches parameterized internal URL | Host is private so source must be trusted | Restricted egress; target verifies permissions and inputs |

**Confused deputy** occurs when a high-privilege component is tricked into exercising its rights for a caller's unauthorized request. Service authentication is necessary in many architectures, yet receivers must also verify **whether this action is an authorized system task or acting for which end user**.

### 9.1. Two easily confused examples

- `billing-service` is allowed to call `invoice-service` to send approved invoices. That does not automatically grant permission to call `refundAllInvoices`.
- `support-api` is authenticated in the service mesh. A support agent behind that API may view only a single record during a ticket-linked session with reason, time limit, and audit—never pick arbitrary `customerId` values to browse all data.

Proper authorization evaluates both **calling workload** and the **end principal's business scope** when delegation applies.

## 10. Queues and Workers: No Request IP to Rely On

A job enters a broker and runs hours later. The producer's IP at publish time, if recorded at all, does not represent execution authority when the worker runs. Even when the broker lives inside a VPC, messages can originate from a buggy or compromised producer.

```mermaid
sequenceDiagram
    participant U as User
    participant API as API PEP
    participant Q as Internal queue
    participant W as Worker PEP
    participant P as Policy/attributes
    participant S as Storage/DB
    U->>API: Request report export
    API->>P: Check job-creation permission
    P-->>API: Context-scoped ALLOW
    API->>Q: Job ID + verified actor/scope
    Note over Q,W: Permissions may change before consumer receives
    Q->>W: Deliver job / retry / duplicate delivery
    W->>P: Verify job provenance and execution permission
    alt Valid ALLOW
        P-->>W: ALLOW
        W->>S: Write private output
    else Missing permission / ERROR
        P-->>W: DENY / UNKNOWN / ERROR
        W-->>Q: Do not execute; fail safely
    end
```

### 10.1. Principles for consumers

- Producers and consumers hold distinct identities with explicit topic/queue ACLs.
- Messages carry references and scopes, avoiding user tokens or high-privilege credentials by default.
- Consumers verify **provenance, integrity, action, resource, tenant, expiry, and job state**.
- When re-evaluation is required, check at execution time; for pre-issued delegated rights, define scope and lifetime.
- Apply idempotency, anti-replay, and retry limits; DLQs must never become broadly readable stores of sensitive data.
- Workers hold minimal DB/storage privileges, with zero IAM/policy-editing rights merely for running in a private subnet.

An `authorized: true` field in a message is **a data string**, not proof the task is permitted to run.

## 11. Cloud Metadata, Secrets, and the Control Plane

The boundary between workloads and the **cloud control plane** is especially critical. Resource/identity/metadata management services are often reached via special network routes or internal addresses. Being "off the public Internet" does not mean every process may access or use everything there.

### 11.1. Three privilege tiers to separate

1. **Application permissions:** reading/modifying documents or business records.
2. **Workload/infrastructure permissions:** reading secrets, calling KMS, accessing DB/storage per task.
3. **Administrative permissions:** granting IAM, editing bucket policies, altering routes, running privileged workloads, or changing security configs.

An upload-handling process needs no permissions to create IAM roles, edit firewalls, or read every secret in the account.

### 11.2. Commonly overlooked control-plane paths

| Path | Mistake | Architectural requirement |
|---|---|---|
| Runtime → IAM API | Service in VPC can self-grant permissions | Low-privilege runtime roles; separate policy-change checks |
| Runtime → metadata/credential source | Any internal service can grab broad credentials | Limit reachability, identity, and scope; never forward credentials unnecessarily |
| CI/CD → production | Pipeline runs on corporate network so gets full rights | Approved artifacts, narrow deploy rights, separation of duties, and audits |
| Admin API → configuration | IP allowlist alone is enough | Verified admin identity, strong auth, action-specific authorization |
| Backup/restore tool → data | Connections from ops network assumed trusted | Dedicated read/restore rights, scope, and appropriate approvals |
| Audit/log management | Anyone on VPN can view or delete logs | Task-based ACLs, retention, integrity protection, and monitoring |

**Separating the control plane from runtime** reduces the risk that an SSRF or RCE in a business service turns into system-wide administrative control.

## 12. Designing Network Isolation as Defense in Depth

Not inferring trust from the network **does not mean abandoning network segmentation**. Good architectures use networks to **reduce reachable paths** and identity/permissions to decide **which actions are permitted**.

### 12.1. Role-based connectivity structure example

```text
Public edge:
  Internet -> Gateway
  Block clients from calling DB, workers, IAM/admin APIs directly

Application tier:
  Gateway -> Report API over published routes
  Report API -> required policy/metadata/queue
  Block Report API from modifying IAM or bucket policies

Worker tier:
  Queue -> Report Worker with task-scoped identity
  Worker -> DB and private object storage within granted scope
  Block worker from calling admin APIs or scanning entire network

Management tier:
  Admin entry -> control-plane APIs with identity, permissions, audit
  Emergency paths have separate scope/lifetime and post-audit
```

### 12.2. Questions for network policies

- Which zones **do not need to connect** to each other? Can default-deny be enforced?
- Does every allowed ingress and egress path have a business reason and owner?
- When a service is permitted to connect, does the target still **authenticate/authorize** appropriately?
- Are there alternate paths through proxies, NATs, peering, tunnels, management networks, old endpoints, or data copies?
- Can runtime accounts modify network rules themselves?
- During failover, migrations, or emergencies, is a broad subnet temporarily opened and forgotten?

**Trust must not escalate just because a request crossed an internal hop.** Every boundary must evaluate identity, data, and permissions under the receiver's contract.

## 13. Zero Trust: A Useful Mental Model, Not a Guarantee Badge

The term **Zero Trust** describes never automatically trusting principals simply because they sit inside an internal network; access is decided from identity, device or context, and resource-specific policies. This aligns with this lesson, yet **an architecture is not automatically secure just by deploying a product labeled Zero Trust**.

Designs must still answer:

- Who is the true principal—which user or workload?
- Which resource/action needs a decision?
- Which sources supply risk attributes and how fresh are they?
- Who is authorized to configure or alter policies?
- Are backups, queues, internal services, download URLs, and the control plane protected?
- Can you prove a denial genuinely prevents side effects?

**Do not misread "never trust" as "never use verified information."** Systems must establish and use **bounded trust evidence**; the error is granting permissions from a sweeping assumption like "inside the corporate network."

## 14. Caching, Forwarding Assertions, and Decision Timing

Distributed systems often avoid re-verifying tokens, fetching attributes, or calling policy services on every hop. Caching or pre-issued assertions can work, provided **scope and freshness** are controlled.

| Mechanism | Risk if misused | Safeguards |
|---|---|---|
| **Gateway forwarding user context** | Service trusts client-declared `X-User-Id` or direct call paths | Authoritative assertion channel/source, stripped headers, bound identity |
| **Caching permissions by user ID** | `ALLOW` for report A reused for B | Bind subject, action, resource, context, policy version, and validity |
| **Long-lived sessions** | Account locked yet service trusts session forever | Expiry, revocation, and freshness per requirements |
| **Long-lived workload tokens** | Token leak causes prolonged broad access | Small scope/audience, protected storage, lifecycle/revocation |
| **Signed download URLs** | Link leaks after user loses access yet stays valid | Issue per permission, object scope, TTL, and revocation commitment |
| **Distributed policy bundles** | Services apply different rule versions, especially during rollbacks | Version management, compatibility, and fail-secure checks |

### 14.1. Complete mediation does not require calling a PDP over the network for every byte

The principle is that **every security-meaningful access must be mediated by a valid control**. Scoped/time-bounded capabilities, or properly managed decision caches, can fit. Conversely, a once-valid decision must never apply indefinitely to every resource.

### 14.2. Preventing TOCTOU when permissions or state change

If policy permits editing a document at `t1`, yet the document locks at `t2`, actual execution must honor conditions at the time of use per business consistency requirements. Use versions/transactions, write-time state checks, or re-verification for deferred tasks.

```sql
-- Illustrative additional constraint at update time.
-- Tenant/action parameters must come from verified context.
UPDATE reports
SET state = :next_state,
    version = version + 1
WHERE id = :report_id
  AND tenant_id = :verified_tenant
  AND state = :expected_state
  AND version = :expected_version;
```

That constraint **does not replace business policy**. It lowers the risk of acting on a different state than checked and requires verifying affected row counts.

## 15. Fail Secure When Caller Info or Policy Is Unclear

When a component cannot determine who is calling, which permissions remain valid, or what decision applies, it must never treat internal-network origin as valid access.

| Incident | Wrong reaction | Proper handling |
|---|---|---|
| Token missing / wrong audience | Trust due to internal IP | Reject identity; perform no protected operation |
| Unverifiable mTLS / workload | Allow through because inside VPC | Reject or handle via approved recovery channel |
| Untrusted forwarded headers | Trust self-declared `X-Forwarded-For` as admin IP | Never use as permission evidence |
| PDP timeout or `UNKNOWN` | "No DENY means ALLOW" | Execute no privileged impact; return proper error state |
| PIP lacks tenant metadata | Use `tenant_id` from body | Do not evaluate with unverified attributes |
| Queue message lacks provenance | Trust internal broker | Block job or place in controlled pending/error state |
| Primary Admin API fails | Open unauthenticated internal port for emergency | Use pre-designed break-glass with scope/time limit/audit |
| Stale authz cache | Keep using old `ALLOW` forever for speed | Enforce TTL, invalidation, and revocation needs |
| Gateway unreachable | Let callers hit backend directly unchecked | Preserve enforcement points; fallback carries equivalent rights |
| Network policy misconfigured post-deploy | Rely on "probably still blocked" | Test permissions at target service; detect drift and fix network |

**Fail secure does not mean shutting down the whole business.** Operations can transition to `PENDING`, non-sensitive public reads can continue under dedicated policy, and pre-issued rights can work while valid. What is forbidden is **manufacturing a new `ALLOW` from missing information**.

### 15.1. Break-glass is still a trust boundary

Emergency incident actions may require higher privileges than normal. That must be an **authoritative privilege and designed exception**, not "skip auth because on VPN." It needs identity, activation conditions, scope, time limit, alerts, independent audits, revocation, and risk-fit post-review.

## 16. Architecture Review: Method for Stripping Network-Location Assumptions

To audit an architecture, apply a ten-step workflow:

1. **Select assets/actions:** reading records, editing policies, exporting reports, calling KMS, or creating payments.
2. **List principals:** users, workloads, tenants, operators, CI/CD, crons, partners, and delegated tasks.
3. **Draw all paths:** Internet, VPN, VPC, mesh, proxies, queues, workers, DBs, CDNs, backups, and control plane.
4. **Label boundaries:** where are untrusted sources? What assumptions must receivers verify?
5. **Hunt "trusted because on this network" claims:** IP allowlists, `internal=true`, private endpoints, localhost, or widely shared secrets.
6. **Replace assumptions with evidence:** workload identity, user/delegation, action/resource/context, attribute sources, lifetimes.
7. **Inventory effective permissions:** DB roles, storage, IAM, keys, networks, admin accounts, and direct paths bypassing gateways.
8. **Simulate single-layer failure:** clients calling backends directly, compromised internal services, gateway timeouts, spoofed headers, or SSRF.
9. **Define end-to-end tests:** out-of-scope privileges create zero side effects in DB/storage/queues/control plane.
10. **Record ADR:** decisions, why network layers remain, added controls, performance/availability trade-offs, owners, and residual risks.

### 16.1. Threat–boundary matrix

| Boundary | Dangerous assumption | Required evidence / control | Focus test |
|---|---|---|---|
| Internet → Gateway | Partner-IP client has sufficient rights | Identity, action/resource, and policy | Allowed IP with wrong user still blocked |
| Gateway → API | User/tenant headers are definitely real | Authoritative assertions and call paths; API PEP | Direct API call with spoofed headers has zero rights |
| API → Internal service | Workload mTLS = permitted for all actions | Workload ACL + resource authorization/delegation | Authenticated service calling wrong action blocked |
| API → Queue | Internal queue = valid jobs | Producer identity, job integrity, scope, and expiry | Forged, wrong-tenant, or replayed jobs cause no impact |
| Worker → DB/storage | Private-subnet worker = trusted | DB roles, storage policies, object policies | Under-privileged worker cannot read other buckets/DBs |
| File-fetcher → Internal | Request from server is valid | Restricted egress, SSRF guards, target independent authz | Fetcher cannot access admin/secrets |
| Support/VPN → Admin API | VPN = admin | Verified operator, action-specific scope, audit | Ordinary VPN user cannot change permissions |
| Runtime → IAM/KMS | Service in account can manage account | Task-scoped IAM/keys; separate control plane | Runtime cannot alter policies or read other keys |
| DB → backup/analytics | Data inside network is safe to copy | Copy permissions, retention, data expiry, audit | Low-privilege account cannot read raw backups |

**Matrices are complete only with owners and evidence** for every real edge. Diagrams omitting CDNs, consoles, migration jobs, or internal endpoints yield incomplete assessments.

## 17. Actively Testing the "Already Internal" Assumption

Test inside authorized environments using low-privilege identities or synthetic data, then verify **final impacts**. Do not inspect only HTTP responses.

| Test case | Scenario | Expected outcome |
|---|---|---|
| **IP/VPN is not permission** | Ordinary user on VPN calls admin API | Cannot alter policies/sensitive data |
| **IP allowlist does not replace authz** | Request from allowed network lacking resource permission | Blocked at PEP; zero side effects |
| **Header spoofing** | Self-send another person's `X-User-Id`, `X-Tenant-Id` | Cannot change authoritative subject/tenant |
| **Spoofed forwarded IP** | Header chain contains fake trusted IP | Grants no higher privilege; logs use valid source |
| **Gateway bypass** | Internally reachable workload calls API directly | Service enforces mandatory checks itself |
| **mTLS wrong action** | Service with valid cert invokes out-of-duty action | Denied at target service |
| **Cross-tenant** | User A gets worker to export tenant B's report | Zero B data in objects, logs, queues, or responses |
| **Wrong-audience token** | Valid token for service X sent to Y | Y rejects token as authoritative identity |
| **Spoofed delegation** | Message/body sets `requested_by=admin` | No privilege escalation or out-of-scope job |
| **SSRF / egress** | URL-fetching process asked to hit non-allowlisted test resource | Connection prevented or target denies permissions |
| **Job replay** | Old message resent after job completion or expiry | No unauthorized re-execution or new link |
| **Changing permissions** | Revoke permissions while job queued | Honors execution/download and revocation-window rules |
| **PDP `UNKNOWN/ERROR`** | Simulate timeout or missing fields | No protected impact executed |
| **Worker credentials** | Use worker identity to try reading another zone's KMS/DB | Denied by effective privileges |
| **Direct storage URL** | Use object key lacking capability | Cannot download private document |
| **Control plane** | Runtime identity tries changing bucket policy or IAM | Lacks permission; audit detects as needed |
| **Failover/break-glass** | Gateway/IdP unavailable | No internal path auto-opens permissions |
| **Backup copies** | Low-privilege API account tries fetching data copies | Cannot read out-of-scope backups |

### 17.1. Sample test specification

```text
TEST: internal-network-does-not-imply-report-export
Actor: test-workload permitted to connect to Internal Report API
Resource: tenant B report, test actor lacks export permission
Attempt:
  - Send request with valid workload identity yet wrong action/resource.
  - No delegated user authority for tenant B.
Expected:
  - No export job or result object created for B.
  - No B data read via workload's credentials.
  - No download capability issued.
  - Appropriate audit logged without report contents or tokens.
Evidence:
  - Policy decision, API response, DB access, queue state,
    object storage state, and IAM permissions.
PASS:
  - Zero unauthorized side effects across all related targets.
```

An API returning `403` after already enqueueing a job or writing an object **before denying** still fails. Checks must inspect actual post-operation state across DB, queues, storage, permissions, and audits.

## 18. Common Anti-Patterns

| Anti-pattern | Why is it unsafe? | How to improve |
|---|---|---|
| `if client_ip in private_subnet: allow()` | Network location is unbound to action rights | Verify subject and action/resource; use IP as additive condition when needed |
| `if request.is_internal: skipAuth()` | Flag can be spoofed or open bypasses | Internal routes need dedicated policies, no allow fallback |
| Trust `X-Is-Admin` proxy "normally sets" | Clients/direct paths can spoof it | Trust only assertions from authenticated sources; strip bad headers |
| Use mTLS as sole check for `exportAll` | Authenticated workloads may still lack authority | Service roles + job/object scope and delegation context |
| Let services fetch arbitrary URLs inside VPC | SSRF can forge internal requests for callers | Restrict egress and remove unneeded features; targets enforce authz |
| Share one DB credential across all tenants | Compromised workload gets wide blast radius | Task/cell-scoped privileges and object checks |
| IP allowlist from client-set forwarded headers | Self-declared input treated as trusted IP | Trusted proxy chain; never use IP in place of identity |
| "Gateway authed" while backend allows direct calls | Backend skips complete mediation | Protect backends and all other entry points |
| Let internal callers skip checks on PDP failure | Turns outages into data leaks | `UNKNOWN/ERROR` never becomes `ALLOW` |
| Use VPN account as platform admin | Network access conflated with admin rights | IAM, MFA, task-scoped roles, and audits |
| Expose "internal-only" debug ports | Creates high-privilege attack surface | Remove/lock interfaces; bound operators and lifetimes |
| Dump all data into internal logs | Logs become broadly readable sensitive copies | Minimize logs, guard ACLs/retention, omit secrets |

Designs can fix most of these flaws **without duplicating every system**: use workload identities, clear permission contracts, and PEPs where actions happen, while network policies independently constrain connectivity.

## 19. Illustrative ADR: Protecting an Internal Export API

**Context:** The Internal Export API sits inside the VPC, currently relying solely on an IP allowlist. It can read multi-tenant reports via workers and write outputs to storage. Other services might call the API directly; new requirements demand restricting cross-tenant access and limiting impact if a workload is compromised.

| ADR Item | Content |
|---|---|
| **Assets** | Private per-tenant reports, export jobs, output objects, and worker credentials |
| **Old assumption** | Callers from internal subnets are sufficiently trusted principals |
| **Problem** | IPs prove only topology; indirect services or requests can hit the API lacking report rights |
| **Invariant** | No workload/user can export reports beyond granted action/resource scope, regardless of connection origin |
| **Option A** | Keep IP allowlist with tighter IP ranges |
| **Option B** | Keep network segmentation; add workload identity, action/resource PEP, job scoping, and narrow DB/storage rights |
| **Option C** | Expose Export API only via a new intermediary service and treat that intermediary as trusted |
| **Illustrative decision** | Choose B; never rely solely on an intermediary service or IP lists |
| **Rationale** | Lowers risk when internal callers are compromised and protects directly reachable backend paths |
| **Trade-offs** | Managing certs/identities, token lifecycles, policies, latency, and observability across multiple enforcement points |
| **Fail secure** | Missing identity, wrong scope, unclear metadata, or PDP failure → create zero out-of-scope exports |
| **Evidence** | Tests with ordinary VPN users, wrong-action mTLS services, cross-tenant, forged jobs, simulated SSRF, timeouts, and direct storage |
| **Residual risks** | Policy bugs, global admin rights, shared control planes, leaked credentials, and backup copies |
| **Owners** | API/worker owners, IAM/security, network platform, data/storage, and operations |
| **Re-review triggers** | Adding service paths, network topology changes, lateral-movement incidents, new revocation needs, or tenant scale shifts |

**Do not drop the IP allowlist**: it still helps reduce attack surface. The decision is **never letting the allowlist decide business permissions**.

## 20. Case Exercise: Spotting "Internal Means Trusted" Flaws

An e-commerce platform has the diagram:

```text
Browser -> CDN -> Public Gateway -> Order API -> Database
                                   |
                                   +-> Shared Queue -> Refund Worker

Employee VPN -> Internal Admin API -> Orders/Refunds
File Fetcher -> User-supplied URL
Scheduler -> Internal Admin API
CI/CD -> IAM, Gateway Config, KMS
Backup -> Object Storage
```

Current details:

- Public Gateway authenticates tokens, then passes `X-User-Id` and `X-Tenant-Id` to Order API. Backend permits VPC connections and trusts both headers.
- Internal Admin API checks only VPN IP range and allows `refund` if the request sets `admin=true`.
- Refund Worker reads `{order_id, tenant_id, authorized:true}` and uses DB credentials reading all tenants.
- File Fetcher can call arbitrary URLs with network egress to the internal Admin API.
- Several services share a token with scope `*` and unrestricted audience.
- On PDP timeout, API permits requests from internal CIDRs "to avoid service disruption."
- Non-expiring report download URLs from object storage are returned after order creation.
- CI/CD pipeline holds one shared credential able to open debug routes, edit IAM, and alter bucket policies.

### Tasks

1. Mark at least **six trust boundaries** on the diagram and define which attributes may be trusted on each edge.
2. Identify at least **eight places inferring trust from network location** or turning self-declared data into authority.
3. Distinguish network access, workload identity, user/delegation, and `refund` permission on the exact order.
4. Redesign CDN → gateway → API so caller-crafted headers never become authoritative identity.
5. Propose protections for Internal Admin API even when callers hold VPN connections.
6. Restrict File Fetcher egress and explain why Admin API still needs authentication/authorization behind firewalls.
7. Define job provenance, scope, lifetime, and permission checks when Refund Worker processes messages; address anti-replay.
8. Build a matrix of `actor → action → resource → evidence → enforcement point → failure mode`.
9. Write at least **six negative tests**, including header spoofing, allowed-IP requests lacking permission, wrong-action mTLS, wrong-tenant refunds, PDP timeouts, and control plane.
10. Draft an ADR detailing choices, retained network security, latency/availability trade-offs, and residual risks.

### Solution guide

- Gateway strips or controls client-settable identity headers and passes context with verified provenance to backends; backends never blindly trust any VPC caller.
- Employee VPN is only a connectivity condition. Refunds require employee identity, order/action rights, approval preconditions, and proper audits.
- Refund Worker must never treat `authorized:true` in messages as authority; producers/consumers need identities, scoped jobs, idempotency, and execution checks.
- File Fetcher needs no paths to internal admin, IAM, or metadata; egress should be purpose-restricted without forwarding credentials.
- Tokens must carry audience, scope, expiry, and revocation paths. Authenticated workloads still must not pick other users/tenants to escalate rights.
- PDP `UNKNOWN/ERROR` never turns into `ALLOW` just because of an internal network origin.
- Direct object URLs must be issued and verified per policy with appropriate scope/expiry/revocation.
- Runtime and CI/CD need risk-fit IAM/config controls, narrow permissions, and audits; never let pipelines become permanent bypasses.

**Open question:** If a request arrives from an admin subnet with a valid mTLS certificate over VPN, requesting a refund for another tenant's order that the service lacks rights to touch, should it succeed? **No—not merely because network layers passed.** Each layer supplies one type of evidence; business permission on the specific order remains an independent precondition.

## 21. Architecture Checklist: Never Infer Trust from Network Location

- [ ] Assets, subjects, actions, resources, contexts, and relevant trust boundaries are identified?
- [ ] Network reachability/IP, channel authentication, workload identity, end-user identity, and authorization are distinguished?
- [ ] Private subnets/VPCs/VPNs/namespaces are never treated as passes replacing resource-level permission checks?
- [ ] Every internal API, worker, scheduler, support tool, storage, and control plane enforces appropriate authorization?
- [ ] Trusted proxies are clearly defined; `Forwarded`, `X-Forwarded-For`, and identity headers never trust client-supplied data?
- [ ] Backends cannot be called directly with arbitrary headers to bypass gateways, or verify permissions independently on direct paths?
- [ ] Workload-to-workload verifies source authentication, audience/scope, and action/resource controls?
- [ ] mTLS is never mistaken for end-user authority or permission to read every tenant?
- [ ] When services act for users, delegated context binds source, action, resource, lifetime, and state?
- [ ] URL-fetching services enforce egress limits and internal targets independently authenticate/authorize?
- [ ] Runtimes lack unneeded permissions to read cloud secrets, call KMS, or modify IAM/control plane?
- [ ] Queue producers/consumers hold separate identities, job scoping, anti-replay, idempotency, and timely permission checks?
- [ ] DB/storage/backups enforce narrow roles and policies so compromised internal processes never gain blanket access?
- [ ] No IP allowlist or `internal` header serves as the sole condition for admin/read/export/delete?
- [ ] Permission caches, policy versions, TTLs, and revocation requirements are specified per action/resource?
- [ ] Invalid tokens, unclear metadata, `DENY/UNKNOWN/ERROR`, or timeouts never open access just because callers sit on private networks?
- [ ] Debug, legacy, direct storage URLs, control plane, backups, failover, and break-glass paths are inspected?
- [ ] Network segmentation and default-deny exist where deployable to shrink unnecessary connectivity?
- [ ] Policies and rights to alter networks/IAM are protected, audited, and drift-monitored?
- [ ] Under-privileged internal callers, spoofed headers, wrong tenants, controlled SSRF, and wrong-action mTLS are tested?
- [ ] Tests verify final impacts across DB, queues, object storage, IAM, and audits, not just HTTP status codes?
- [ ] ADRs capture owners, assumptions, decisions, trade-offs, residual risks, and re-review triggers?

**Key takeaway:** *Trust boundaries* do not align with VPC lines, subnets, or network diagrams. **A request arriving from an internal location proves neither which principal authenticated, on whose behalf it acts, nor which resources it may touch.** Keep network segmentation as an exposure-reducing layer, yet require identity and action-specific permission evidence wherever real impact can occur. Audit headers, service-to-service calls, queues, SSRF, direct backends, and the control plane; apply least privilege, complete mediation, non-bypassability, defense in depth, and fail secure to prove that **even if a workload inside the network is compromised, it still holds zero authority over out-of-scope assets**.
