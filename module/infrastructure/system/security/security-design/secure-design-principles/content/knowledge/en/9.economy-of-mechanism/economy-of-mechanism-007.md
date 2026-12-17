# Simplifying Trust Flows

> **Chapter:** Economy of mechanism  
> **Module:** `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`  
> **Guidance:** Apply the principle of designing simple, understandable, and verifiable security mechanisms to clarify how identity, access permissions, and data traverse trust boundaries. Combine least privilege, secure defaults, defense in depth, fail securely, and attack surface reduction when reviewing architectures prior to deployment.

## 1. Why Do Complex Trust Flows Make Systems Less Secure?

A user opens a document through a web application. The request travels through a CDN, gateway, API service, aggregation service, document management service, and database. At each hop, the application may forward or mint information such as `userId`, `tenantId`, `roles`, access tokens, workload identities, or permission check results.

Problems arise when components start **trusting security conclusions made by another component without understanding the conditions that produced them**:

- The gateway validates a token, then forwards an `X-User-Id` header that clients can supply themselves.
- Service B receives `tenant_id` from A and assumes A checked permissions, while A assumes B will check.
- An access token is passed across many services even though it was issued for a single audience or carries broader scope than needed.
- An internal admin service can be called directly, bypassing the gateway and all authorization logic that existed only at the gateway.
- When the policy service fails, services apply different fallbacks: some deny, some allow, and some use unbounded caches.

Every opaque assumption is a spot that can be exploited or broken during architectural changes. **Economy of mechanism** encourages security mechanisms simple enough for designers, testers, and operators to grasp the full rule set, rather than building excessive intermediate hops and hard-to-control exceptions.

For trust flows, **simplification does not mean removing authentication or authorization steps**. The goal is reducing unnecessary identity transformations, overlapping authorities, unchecked call paths, and exception mechanisms—while keeping controls at the proper boundaries.

### Learning Objectives

After this lesson, learners will be able to:

1. Describe trust flows using components, identities, data, authorization decisions, and trust boundaries.
2. Spot places where **trust level is upgraded** without evidence, such as trusting client-sent headers or inferring user permissions solely from a service identity.
3. Design flows with clear authoritative sources, verified context, token scoping, and mandatory authorization checkpoints.
4. Reduce detours, shared credentials, conflicting permission representations, and unsafe fallbacks.
5. Compare architectural options across verifiability, fault tolerance, attack surface, and execution cost.

## 2. What Is a Trust Flow?

A **trust flow** is how a system **receives, verifies, propagates, and uses trust-relevant information** when executing an action. It covers both where data travels and **who holds authority to confirm an action is permitted**.

A trust flow model needs:

| Element to Describe | Question | Example |
| --- | --- | --- |
| **Subject** | Which user or workload initiates the operation? | User `u17`, job `invoice-worker` |
| **Asset and action** | What is accessed and what is done? | `document.read` on document `d42` |
| **Identity proof** | On what basis do we know who the subject is? | Verified session, signed access token with valid claims |
| **Decision source** | Who holds authority to permit the action? | API enforcing business policy against trusted permission data |
| **Enforcement point** | Where is the action's outcome controlled? | Document API, tenant-scoped query, storage policy |
| **Trust boundary** | Where do data/subjects cross from lower trust to higher privilege? | Client → gateway; API → DB; webhook → internal system |
| **Propagated information** | Which identity, scope, tenant, resource, and decision are forwarded? | Audience-matched token, authenticated request context |
| **Failure conditions** | What happens when data is missing, invalid, or policy source fails? | Never return document when permission is undetermined |

**Data flow** shows where data moves. **Trust flow** adds the steps where information or identity **is promoted from untrusted to usable for security decisions**, and how far that trust propagates. Both views must align: data passing merely through a proxy can still receive wrong permissions; conversely, a neat authorization diagram does not prove data cannot leak via another direct download path.

### 2.1. Three Context Types That Must Never Be Equated

1. **End-user identity:** the specific human or client requesting the action.
2. **Workload/service identity:** which process makes the network call and which credentials it holds.
3. **Permission for action/resource:** whether the user or workload may perform `action` on `resource` in `context`.

For instance, an mTLS connection from service A to service B proves **A is calling B**, yet does not prove the end user asking A to act may read document `d42`. Similarly, a valid user token does not prove that user has access to every document in the same tenant.

A helpful design rule:

> **Every access decision must rest on evidence of the right subject, action, resource, and context—never merely on the request having passed through a "trusted" component.**

## 3. Mapping Trust Flows by Boundary Transitions

Consider a multi-tenant document management application:

```mermaid
flowchart LR
    U["Browser: client-controlled data"] -->|"Request + identity proof"| G["Gateway"]
    G -->|"Verified context"| API["Document API"]
    API -->|"Permission check request"| PDP["Policy / permission source"]
    API -->|"Scoped query"| DB[("Metadata DB")]
    API -->|"Read object via service rights"| OBJ["Private object storage"]
    API -->|"Permitted result"| U
```

Boundaries to annotate on the diagram:

| Boundary | Potentially Untrusted Input | Evidence Required Before Use |
| --- | --- | --- |
| Browser → gateway | Client-sent headers, cookies, document IDs, tenant | Authenticate source, validate token/session, bound inputs |
| Gateway → Document API | Authenticated identity, request context | API knows where context came from and by what mechanism; never trust spoofed client headers |
| API → PDP / permission source | Subject, action, document, tenant | Exact object identification, valid and active policy response |
| API → metadata DB | Record lookup and tenant filters | Data-scoping constraints, minimal DB rights, never take tenant from arbitrary sources |
| API → object storage | Object key and service credential | Private store, credential scoped strictly to needed access |
| API → user | Document content/metadata | Respond only after permission and data conditions are confirmed |

More arrows on a diagram do not automatically mean lower security. An independent authorization checkpoint can add a hop while clarifying policy. What must be avoided are **arrows carrying undocumented implied trust**, especially when a component accepts a client-controlled value and treats it as verified privilege.

### 3.1. Mark Points of "Trust Elevation"

Whenever a value transitions from raw input to data usable for security decisions, record the exact verification operation:

```text
Authorization header (client-supplied)
  --[verify signature, issuer, audience, expiry, policy]--> verified identity

document_id (client-supplied)
  --[lookup trusted metadata + check resource authorization]--> authorized document

tenant_id (client-supplied)
  --[not authoritative by itself]--> NO TRUST UPGRADE

X-User-Id (client-supplied)
  --[not authoritative by itself]--> NO TRUST UPGRADE
```

A client-sent `tenant_id` can serve as a **requested target** after verification, yet must never serve on its own as proof of permission. If an API takes `tenant_id` directly from a header as a DB filter, users can probe other organization IDs without passing a real authorization mechanism.

## 4. Signs a Trust Flow Is Overly Complex

Dangerous complexity comes less from service count than from **hard-to-verify assumptions and exceptions**.

| Sign | Risk | Simplification Direction |
| --- | --- | --- |
| Same user has different names at each service | Wrong subject mapping, hard to trace permissions | Standardize identifiers and auth sources; document needed mappings |
| Services A, B, and C each derive permissions from different role sets | Inconsistent decisions; accidental privilege widening | Define authoritative policy source and enforcement duties at each boundary |
| Every call passes an overly broad-scoped bearer token | Credential leaked in one place works everywhere | Scoped tokens/audiences, separate service identities, proper delegation |
| Identity headers forwarded through multiple proxies | Easy to mistakenly trust values set by clients or untrusted proxies | Strip untrusted headers at ingress; pass authenticated context |
| Internal endpoints skip checks because "already past gateway" | Direct calls or workers bypass controls | Enforce a single mandatory entry path or enforce permissions at authoritative points |
| Multiple bypass modes for debug, support, and emergencies | Multiplies detours, hard to revoke privileges | Limit exceptions, enforce expiration, independent audits, and unified workflow |
| When policy service fails, components pick different fallbacks | Some fail-open, some use expired permissions | One clear failure contract: `ALLOW`, `DENY`, `UNKNOWN`, `ERROR` |
| A service can modify the roles/policies it uses | One flaw escalates to broad admin rights | Separate policy governance privileges from business execution privileges |

**Economy of mechanism rule:** If the same security property is repeatedly inferred using incompatible formulas, check whether it can be reduced to **one clear semantic contract**. This does not mean collapsing every protection layer into one service; over-consolidation creates single points of failure and over-privileged accounts.

## 5. Flawed Scenario: Passing Permissions via Headers and Transitive Trust

Suppose a client sends:

```text
GET /api/documents/d42
Authorization: Bearer <user-token>
X-User-Id: admin
X-Tenant-Id: tenant-B
```

The gateway validates only the token and forwards all headers to Document API. The API trusts `X-User-Id` and `X-Tenant-Id`, calling storage with a service account allowed to read all tenants. The flaw lies in **misplaced trust elevation**: client-supplied values are treated as gateway assertions.

```mermaid
flowchart TD
    C["Client spoofs X-User-Id / X-Tenant-Id"] --> G["Gateway checks token yet forwards headers intact"]
    G --> A["API trusts headers as identity/permission"]
    A --> S["Broadly privileged service account"]
    S --> D["Multi-tenant data store"]
    D --> L["Out-of-scope document leak"]
```

Adding two more gateways that also forward headers unchanged **does not solve the risk**. The vulnerability is not too few proxy layers, but **lacking a clear context authentication boundary** and missing object-level authorization.

### 5.1. Verifiable Fix

Redesign the flow around these conditions:

1. **Ingress distrusts client identity headers:** the gateway strips/rejects reserved headers clients could self-assign; validates sessions/tokens per policy.
2. **Clear provenance for identity context:** the API accepts verified info only via protected channels, properly signed/scoped tokens, or authoritative internal context propagation. If direct API paths exist, they must perform proper authentication themselves or be unreachable.
3. **Separate workload and user identities:** when the API calls DB/storage using its own credentials, those credentials never prove the user may read `d42`.
4. **Object-level permission checks:** `canRead(subject, d42, context)` relies on authoritative policy sources and metadata.
5. **Scope data and auxiliary privileges:** tenant filters on queries, task-scoped DB/storage privileges, avoiding service credentials with global admin rights.
6. **Fail securely:** when identity or permissions cannot be verified, the API returns no document; emit alerts and maintain recovery mechanisms.

```text
function readDocument(request):
    identity = authenticateFromTrustedEvidence(request)
    if identity is not VERIFIED:
        return REJECT_WITHOUT_DATA

    resource = getTrustedDocumentMetadata(request.documentId)
    if resource is not VALID:
        return REJECT_WITHOUT_DATA

    decision = checkAuthorization(
        subject=identity,
        action="document.read",
        resource=resource,
        context=verifiedRequestContext()
    )
    if decision != VALID_ALLOW:
        return REJECT_WITHOUT_DATA

    return readViaScopedDataAccess(resource, identity)
```

The pseudocode highlights **decision semantics**. In real implementations, address permission or resource changes between check and use (TOCTOU)—for instance, checking at read time to guarantee consistency, version preconditions, or appropriate DB access policies.

## 6. Simplifying Identity Flows Without Creating Implicit Trust

A system can authenticate at the gateway and use the result in downstream services, yet must prove **who has authority to issue that context** and **which services may consume it**.

### 6.1. Weighing Gateway-Mediated Authentication Models

Two common models can be weighed:

| Model | Benefits | Assumptions and Risks to Control |
| --- | --- | --- |
| **Gateway authenticates; services receive protected context** | Avoids repeating heavy auth operations at every hop; centralizes external ingress policy | No bypass path can skip the gateway and forge context; gateway strips untrusted headers; assertion channel/origin is authenticated; services still authorize per object |
| **Services verify appropriately scoped tokens/credentials themselves** | Strengthens protection at service boundaries even with multiple call paths | Every service must configure issuer, audience, validity, and error handling properly; teams must not invent differing role interpretations |

No single model fits every architecture. Design work consists of specifying **allowed call paths**, **trusted evidence**, **mandatory authorization points**, and **behavior when controls fail**. Context control at the gateway is part of defense in depth; it never turns per-document authorization into "every service trusts every header."

### 6.2. Do Not Propagate Overly Scoped Credentials

If leaked, a bearer token can be used across all privileges it carries. Forwarding one broad token through every service multiplies exposure points. Consider:

- Tokens carrying exact target **audience**, minimal scopes, suited lifetimes, and trusted origin verification.
- Separate workload identities when service A calls B; when acting on behalf of a user, express **delegation** via approved mechanisms rather than spoofing via headers.
- Token exchange or downscoping where supported and warranted; avoid using one privileged token across all hops.
- Never log tokens or place credentials in query strings; restrict where credentials are stored, mounted, or forwarded.
- Design revocation, key rotation, and validity checks properly. Self-contained tokens do not automatically reflect instant revocation state.

**Note:** mTLS proves workload identity and protects transport; it does not grant business user permissions. Validly signed tokens must also verify issuer, audience, expiration, and usage context; a valid signature does not mean claims apply to every service.

## 7. Simplifying Authorization Flows with One Clear Semantics

Multi-service systems often involve multiple permission checkpoints. The issue is not checkpoint count, but **whether every checkpoint shares the same rule interpretation**.

### 7.1. Distinguish Decision Points and Enforcement Points

- **Policy Decision Point (PDP):** evaluates requests and returns `ALLOW`, `DENY`, `UNKNOWN`, or `ERROR` per contract.
- **Policy Enforcement Point (PEP):** blocks or allows protected actions to proceed, such as an API, data access layer, or appropriate gateway.
- **Policy Information Point (PIP) / attribute source:** provides authoritative facts about users, groups, resources, tenants, or states.

A policy can be deployed in several ways: a shared PDP called by PEPs; local logic sharing a unified contract; or data-layer controls for invariants expressible in the DB. What must be proven is correctness and that access paths cannot skip enforcement points.

```mermaid
flowchart LR
    REQ["Request: subject, action, resource"] --> PEP["PEP: mandatory check"]
    PEP --> PDP["PDP: unified policy semantics"]
    ATTR["Trusted attribute source"] --> PDP
    PDP -->|"Valid ALLOW"| PEP
    PDP -->|"DENY / UNKNOWN / ERROR"| PEP
    PEP -->|"Valid ALLOW only"| DATA["Scoped data access"]
    PEP -->|"Insufficient conditions"| BLOCK["No disclosure / no execution"]
```

### 7.2. Authorization Decisions Need Sufficiently Concrete Context

A generic `ALLOW` for "logged in" is unsuitable if later used to read any document. Inputs must capture **subject, action, resource, and relevant context**. When caching decisions, cache keys and TTL policies must cover every condition that alters outcomes.

```text
AuthorizationDecision(
    subject_id,
    action,
    resource_id,
    tenant_id,
    context_version,
    policy_version
) -> ALLOW | DENY | UNKNOWN | ERROR
```

This is conceptual notation, **not implying** six fields suffice for every policy: outcomes may depend on permission groups, classification labels, ownership, time, or resource status. Designs must identify decisive attributes and how entries are updated or invalidated when they change.

### 7.3. Reduce Conflicting "Sources of Truth"

If one service derives permissions from LDAP groups, another from token roles, and a third from a legacy table, outcomes can diverge. Simplify by:

1. Designating authoritative sources for each attribute/rule category.
2. Standardizing contracts for permission requests and decision states.
3. Restricting where privilege-granting attributes may be created or modified.
4. Separating **enforcing permissions at boundaries** from having each component invent its own policy.
5. Providing updates, revocation, and failure handling when attribute sources are unavailable.

A system can still retain multiple PEPs for defense in depth; **centralizing semantics** does not mean centralizing all enforcement power or dumping all services into one compromiseable point.

## 8. Simple Trust Flows Must Stay Fail-Secure

Trust flow diagrams must show behavior when the system malfunctions. If diagrams cover only "success" paths, failure exceptions often turn into new attack vectors.

| Failure Scenario | Ways Trust Gets Elevated Wrongly | Appropriate Response |
| --- | --- | --- |
| Token unverifiable | Trust claims because request came from gateway or internal network | Reject identity; deny protected operation |
| User/tenant header of unclear origin | Treat as internal header and use as permission | Reject as evidence; accept context only from verified sources |
| PDP timeout or incomplete result | Interpret absence of `DENY` as `ALLOW` | Block permissioned action; emit proper error and alerts |
| Cached `ALLOW` expired | Keep using indefinitely "to preserve uptime" | Query authoritative source or deny per freshness policy |
| DB returns metadata from another tenant | Return data anyway because DB link is a trusted service | Block due to object/context mismatch; keep data filters |
| Missing service-to-service credential | Switch to a shared admin API key | Refuse call; recover properly scoped credential |
| Direct gateway unavailable | Expose internal endpoint publicly to bypass gateway | Keep network isolation and identity checks; use vetted contingency |
| Background task receives job missing subject | Assign an admin account by default "to finish the job" | Reject or dead-letter job; require valid context |
| Mandatory audit fails to write | Report success and drop trail | Halt or use durable buffering designed per policy |

**Good simplification** makes error representations fewer and more consistent. For example, `ALLOW` is returned only when authentication/authorization conditions hold; `DENY`, `UNKNOWN`, and `ERROR` never open an access path. Still, **distinguish them in monitoring and operational responses** to troubleshoot incidents and avoid confusing infrastructure outages with policy denials.

## 9. Architectural Scenario: From Ambiguous Delegation Chains to Clear Trust Flows

Suppose a SaaS platform provides per-organization report downloads:

**Option A — Complex flow:**

```text
Client -> Frontend/BFF -> Gateway -> Aggregator -> Report API -> Report Worker
  -> Shared Cache -> Database

Context: userId + tenantId + roles copied/mutated across multiple headers.
Credential: same broadly privileged service token reused across many hops.
Authorization: gateway, aggregator, and worker each assume another checked.
Fallback: when cache or PDP fails, worker uses permissions from an old request.
```

**Option B — Clear-authority flow:**

```text
Client
  -> Gateway: authenticate external requests, strip spoofed identity headers
  -> Report API: check permission by report + tenant + action
  -> Trusted Job Queue: job carries ID, scope, and verified context reference
  -> Report Worker: authenticate workload, verify job and active permissions
  -> Scoped Data Access: pull only authorized data to build report
  -> Private Result Store: private output; downloads require permission checks
```

In B, verification count might **not decrease**; the worker still inspects the job because execution is asynchronous and permissions may be revoked before the worker runs. Simplicity comes from **clear rules on who decides what and where**: clients cannot mint permissions via headers; jobs are not perpetual access licenses; outputs do not become public merely by existing.

### 9.1. Comparing Options by Security Criteria

| Criterion | A — Implicit and Broadly Forwarded | B — Clear Authority and Scope |
| --- | --- | --- |
| User identity | Multiple header copies lacking origin verification | Context with verified origin; per-hop usage documented |
| Workload privileges | Shared token, broad rights | Separate identities, needed rights per API/worker |
| Permission checks | Everyone assumes "somewhere else checked" | Explicit decision and enforcement points by resource, action, time |
| Job state | Raw data/roles can be replayed | Job ID, scope, state; verified on consumption |
| Report output | Risk of unintended public storage or release | Private store; download permissions and expiry controlled |
| Dependency failure | Fallback allows using stale data | `UNKNOWN/ERROR` never becomes `ALLOW`; controlled pending state |
| Testing | Hard to list all header variants, exceptions, bypasses | Each boundary has distinct invariants and test cases |

Never conclude B is always faster or cheaper before measuring. Simplifying trust flows can add a worker permission check while eliminating hidden assumptions and stale-access risks.

### 9.2. Evaluation Metrics (Illustrative Examples)

When reviewing an architecture, teams can use metrics **to guide investigation**, not as absolute security scores:

- Number of **sources producing permission conclusions** for the same operation, and whether they share a unified contract.
- Number of places **accepting identity context** whose origin is unverified.
- Number of real paths to data, including secondary APIs, workers, CDNs, consoles, and backups.
- Number of places broad-privilege credentials exist or are forwarded.
- Number of `allow on error` exceptions, bypasses, and unbounded recovery configs.
- Share of boundary tests with clear outcomes; count of paths lacking accountable owners.
- p95/p99 latency, policy call count, and availability impact under representative load.

For example, **purely to illustrate goal-setting**, a team might eliminate 3 unnecessary header-forwarding paths, 2 shared credentials, and 1 bypass endpoint while preserving all mandatory permission checks. Never treat counts of removed components as a direct measure of reduced attack probability.

## 10. Do Not Confuse Simplification with Removing Defense in Depth

Secure design principles must work together:

| Principle | Role in a Simple Trust Flow |
| --- | --- |
| **Economy of mechanism** | Keep rules, contracts, and trust flows lean enough to understand, verify, and maintain. |
| **Least privilege** | Every user, service, and token holds only needed rights; never replace permission checks with one broad credential. |
| **Secure defaults** | New context, permissions, and data are not trusted/permitted automatically; deny until sufficient evidence exists. |
| **Defense in depth** | Retain complementary control layers at boundaries, such as API authorization and storage isolation. |
| **Fail secure** | `UNKNOWN`, `ERROR`, timeouts, or expired caches never become automatic access paths. |
| **Attack surface reduction** | Remove unneeded endpoints, privileges, headers, secrets, and integration paths; fewer places to defend. |

### 10.1. Dangerous Optimizations

- **Dropping API authorization because the gateway authenticated:** identity authentication does not prove per-resource permissions.
- **Dropping storage policies because data only flows via API:** a leaked link, credential, or internal endpoint can bypass the API.
- **Using one super-privileged service account to avoid managing roles:** cuts credential count while magnifying breach blast radius.
- **Putting all controls into one middleware without covering all execution paths:** workers, admin consoles, or jobs can still route around it.
- **Caching all permission decisions indefinitely:** lowers latency while breaking revocation and context-change controls.
- **Defaulting open on PDP failure to reduce dependencies:** turns outages into vulnerabilities.

Economy of mechanism is not *security by removing checks*. A sound design has fewer mechanism variants yet keeps **multiple meaningful independent layers**. Watch closely for **common-mode failure**: multiple layers trusting the same spoofed header, sharing a leaked credential, or sharing a flawed fallback policy will fail simultaneously.

## 11. Practical Techniques to Reduce Complexity

### 11.1. Standardize Decision Objects

Instead of each service using different permission strings, define a clear contract for sensitive actions: `subject`, `action`, `resource`, `context`, outcome, and expiration conditions. Forward only verified, genuinely needed data. Avoid `isTrusted` or `isAdmin` flags that any caller can toggle without an authoritative source model.

### 11.2. Reduce Path Variants

Inventory paths to the same asset. When public APIs, debug endpoints, direct DB jobs, and storage URLs coexist, pick properly controlled paths, close unnecessary ones, and verify remaining paths enforce identical invariants. Where admin paths must exist, give them dedicated permissions and audits rather than quietly treating them as general fallbacks.

### 11.3. Place Controls at the Right Decision Point

Never force a gateway to guess business permissions from a document ID when it lacks trusted metadata. Gateways fit authentication, rate limiting, and external perimeter protection; Document APIs or data-control layers fit object-level authorization depending on architecture. When using a separate PDP, ensure inputs come from trusted sources and decisions enforce where actions can actually be blocked.

### 11.4. Limit Tokens, Claims, and Secrets Across Hops

Scope each credential by audience, action, resource, and required lifetime; avoid forwarding raw credentials unnecessarily to every downstream service. Strip sensitive data from logs, message queues, and error messages. Avoiding creating another secret copy eliminates an exposure point.

### 11.5. Keep Error Mechanisms Low-Branch Yet Informative

Error contracts should distinguish `DENY` from `UNKNOWN/ERROR`, yet anything short of a valid `ALLOW` must not enter protected operations. Limit bespoke fallbacks; if caching or exception access is permitted, define explicit policies and verify residual risks.

### 11.6. Write Testable Invariants

Examples:

```text
I1: Client-supplied X-User-Id cannot establish an authenticated identity.
I2: Tenant A users cannot read Tenant B reports.
I3: Service tokens issued for Report API are rejected at services with other audiences.
I4: Never generate/download reports when permission is UNKNOWN or ERROR.
I5: No internal endpoint returns reports while bypassing corresponding permission checks.
I6: A compromised worker cannot read all stores or modify IAM policies.
```

These invariants speed up evaluating optimization proposals: whenever someone wants to add caching, forward permissions, or drop a network hop, check whether it breaks I1–I6.

## 12. Pre-Deployment Trust Flow Review Process

Reviews can follow this sequence:

1. **Identify assets and actors:** who requests what, which data needs protection, and who could be compromised?
2. **Diagram standard and side paths:** Gateway, API, worker, DB, storage, webhooks, consoles, backups, partner systems.
3. **Mark boundaries:** where does client/partner data turn into authoritative context? What evidence supports it?
4. **Document identity/permission sources:** token/credential issuers, audiences, scopes, lifetimes; responsible PDP/PEP.
5. **Hunt implicit assumptions:** trusting headers, trusting internal networks, assuming another service checked, stale rights, shared credentials.
6. **Propose simpler alternatives:** cut redundant variants, standardize contracts, narrow privileges, remove bypasses while keeping useful independent layers.
7. **Analyze failures and drift:** timeouts, mismatched policy versions, revoked rights, tenant changes, delayed queues, wrong-audience tokens.
8. **Verify valid and unauthorized paths:** test normal flows, direct service calls, header tampering, wrong objects, and dependency failures.
9. **Record trade-offs:** implementation complexity, performance, availability, residual risks, and accountable owners.

### Practical Review Matrix

| Step | Trusted Source | Acceptance Criteria | On Failure | Tests |
| --- | --- | --- | --- | --- |
| Client → gateway | Valid IdP/session/token | All required properties verified | Reject identity | Bad signature, wrong audience, expired token |
| Gateway → API | Authenticated-origin context | No header spoofing or bypass path | Block sensitive operations | Spoof `X-User-Id`, call API directly |
| API → permission source | Authoritative metadata and policy | `ALLOW` for exact subject/resource/action | Return no data | Same-tenant wrong-permission user, PDP timeout |
| API → worker | Authenticated job with scope/expiry | Permission still active at execution | Pause/reject job | Tamper tenant in message, replay, revoked access |
| Worker → DB/storage | Workload identity, least privilege | Exact approved resource/task only | Block out-of-scope access | Worker credential reads other table/bucket |
| API → client download | Permission on exact report | Valid result state, active permission | Release no content | Leaked link, download after revocation, expired URL |

For an approach to pass, every row needs **an owner, failure path, and test evidence**, not merely an "auth enabled" checkbox.

## 13. ADR Example: Choosing a Verifiable Trust Flow

**Context:** Report API passes identity headers through three proxy layers, the worker uses a broad DB credential, several internal endpoints accept direct calls, and authorization results are cached indefinitely for performance.

| Field | Content |
| --- | --- |
| **Problem** | Unclear identity/authorization provenance; too many call paths and exceptions make proving zero cross-tenant reads difficult |
| **Invariant** | Only subjects with current permission on the exact report may generate/download; `UNKNOWN/ERROR` emits no data |
| **Option A** | Keep header chains and broad cache; add another token-checking proxy |
| **Option B** | Verify identity provenance at boundaries, bind context, unify per-resource authorization, narrow worker rights, privatize outputs, close bypasses |
| **Decision** | Prefer B for eliminating implicit assumptions, overly broad privileges, and detours |
| **Evidence** | Tests for header spoofing, wrong audience, cross-tenant access, policy timeout, post-revocation jobs, direct endpoints, and worker credentials |
| **Trade-offs** | Requires standardizing contracts, managing workload identities, and adding worker checks; may affect latency/dependency load |
| **Residual Risk** | Business policy bugs, shared config mistakes, or leaked credentials can still cause harm; requires monitoring and least privilege |
| **Monitoring** | p95/p99 latency, authorization errors, bypass counts, credential privilege levels, cross-tenant events, and revocation times |

Never pick an option just because its diagram has fewer rectangles. The evaluation yardstick is **whether critical security rules are clear, consistent, and verifiable across every real execution path**.

## 14. Applied Exercise: Simplifying a Report-Sharing Flow

An application provides per-tenant revenue reports. Current flow:

```text
Browser
  -> Public Gateway (checks JWT without stripping X-Tenant-Id)
  -> BFF (reads roles from another cookie and mutates X-User-Id)
  -> Report API (trusts X-User-Id and X-Tenant-Id)
  -> Worker Queue (writes raw JWT and roles)
  -> Report Worker (uses DB superuser to read all tenants)
  -> Public Bucket (returns non-expiring download URLs)
```

The system also exposes `/internal/reports/{id}` callable by any service on the internal network. When the authorization service fails, Report API uses an unbounded-TTL stale `ALLOW`.

**Design Tasks:**

1. Identify at least **six flawed assumptions or trust elevations** in the flow above.
2. Draw a new trust flow specifying identity provenance, permission enforcement points, minimal queue context, DB rights, and report download controls.
3. Distinguish layers to **keep**, layers whose **context propagation should change**, and paths to **close or re-govern**.
4. Decide behavior on PDP timeout, JWT expiration while a job waits, and user permission revocation prior to report download.
5. Write at least five testable invariants and propose verification evidence for each.

**Analysis Guidance:**

- Never trust `X-Tenant-Id` or `X-User-Id` mutable by clients/BFF without authoritative provenance proof. Distinguish user identity, workload identity, and per-object permissions.
- Never push raw JWTs, roles, or broad tokens onto queues just because "the worker might need them." Jobs should hold IDs, scope, and protected context; workers use separate workload identities and verify needed conditions at execution time.
- DB superusers and public buckets magnify failure impact. Require narrow DB rights, tenant-scoped data predicates, private output storage, and download-time permission checks.
- Unauthenticated or unauthorized internal endpoints must be removed or placed under explicit controls. "Internal" is not proof of trust.
- PDP timeouts or expired caches must never synthesize `ALLOW`. Delayed jobs must handle permission state properly; when users lose permissions, do not keep download paths open by default.
- Verification criteria must include header spoofing, wrong-audience tokens, cross-tenant queries, direct endpoint calls, compromised worker rights, and post-revocation downloads.

## 15. Checklist: Is the Trust Flow Simple and Secure Enough?

- [ ] Are all request, job, callback, data, admin paths, and trust boundaries mapped?
- [ ] Are user identity, workload identity, and per-resource permission decisions clearly separated?
- [ ] Does every identity/permission context have an authoritative source, verification condition, and usage scope?
- [ ] Are client-controlled headers excluded as proof of verified identity or authorized tenant?
- [ ] Are credentials, tokens, and claims passed only to components that genuinely need them, with exact audience, scope, and lifetime?
- [ ] Are decision points, enforcement points, and attribute sources specified without vague "other service checked" assumptions?
- [ ] Are object-level and tenant permissions verified where appropriate rather than stopping at "logged in"?
- [ ] Is there a clear policy source, update/revocation mechanism, and consistent `ALLOW/DENY/UNKNOWN/ERROR` handling?
- [ ] When identity, PDP, cache, or dependencies fail, are there zero fallback paths granting out-of-policy access?
- [ ] Do internal APIs, workers, CDNs, object storage, consoles, and recovery endpoints avoid creating unchecked bypasses?
- [ ] Do processes, service accounts, DBs, and storage hold only needed privileges without shared admin credentials?
- [ ] Are independent defense layers with real protective value preserved rather than dropped solely to cut component count?
- [ ] Have shared failure modes from shared headers, policies, credentials, or config sources been identified?
- [ ] Are per-boundary invariants clear, with tests for valid paths, wrong contexts, spoofing, failures, and revocation?
- [ ] Have performance, availability, operational cost, and documented decisions/trade-offs been weighed before deployment?

**Key Point:** *Economy of mechanism* in trust flows is not collapsing all controls into one step. Make **identity sources, permission decisions, credential scopes, and enforcement points** simple enough to explain and verify; remove detours, implicit context mutations, and hard-to-manage exceptions. Keep genuine complementary protection layers, default safely when evidence is missing, and bound privileges at each boundary. That shrinks the attack surface while letting architectural decisions be evaluated clearly before entering production.
