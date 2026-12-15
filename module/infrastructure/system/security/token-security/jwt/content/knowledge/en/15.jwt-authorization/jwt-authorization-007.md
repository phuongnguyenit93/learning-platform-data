# Trust Boundaries for Claims Forwarded by Intermediary Services

## 1. A Forwarded Claim Does Not Automatically Become a Trusted Fact

In architectures with multiple APIs or microservices, requests often traverse one or more intermediaries before reaching the service handling the resource. For example, a user calls an API Gateway, the Gateway forwards the request to the Billing API, and the Billing API calls the Document API to retrieve an attachment.

Along the path, services may forward an access token, selected claims, principal metadata, or a new token issued for a downstream service. Without clearly defining the issuing authority and trust boundaries, the receiving service may confuse client-spoofed data with verified assertions.

Example initial request:

~~~http
GET /invoices/INV-100 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
~~~

The Gateway verifies the token and forwards the request to the Billing API. The Billing API then calls the Document API to fetch the attachment. The Document API needs to know who the end user is, which service is directly calling it, whether the request runs on behalf of the user or under the service's own authority, who issued the token and which API it targets, which claims were verified, which claims were merely inferred by an intermediary, and what privileges are delegated for this downstream call.

You cannot answer those questions merely by accepting a header like X-User-Id or assuming everything coming from the Gateway is authentic.

> **When claims cross service boundaries, the recipient must verify the issuer, integrity, audience, semantics, and delegation scope. Having an intermediary service forward data does not by itself make that data trustworthy.**

This article falls under general Security for JSON Web Tokens (JWT), applying to API Gateways, resource servers, distributed services, and delegation systems. The content is independent of any specific programming language or framework.

## 2. Four Kinds of Data Commonly Lumped Together as Forwarded Claims

Before designing trust boundaries, distinguish how data is passed between services.

| Forwarding Pattern | Example | What Should the Recipient Trust? |
| --- | --- | --- |
| **Forwarding the original JWT (bearer token relay)** | Gateway passes through the raw access token issued by the Identity Provider. | Can verify signature and claims from the original issuer; must still verify audience and token purpose. |
| **Forwarding info via headers** | Gateway sends X-Authenticated-User or X-Tenant-Id. | Trust only if the request comes from an authenticated intermediary and the header was protected against client spoofing. |
| **Issuing a new token/assertion** | Billing API signs an internal JWT or exchanges tokens to call Document API. | The new token is an assertion of the new issuer; must verify signature, issuer, audience, and the new contract. |
| **Forwarding context in a message/job** | Service puts subject, tenant, actor, and action on a message queue. | Must verify message origin, integrity, delegation rights, and when permissions are re-checked. |

These mechanisms offer different assurance levels. Headers, message payloads, and signed JWTs must not be treated as equivalent evidence.

## 3. Trust Boundaries Across a Service Call Chain

Illustrative architecture:

~~~mermaid
flowchart LR
    U["User / Client"] --> G["API Gateway"]
    G --> A["Billing API"]
    A --> D["Document API"]
    I["Identity Provider / Authorization Server"] -. "issues access token" .-> U
    I -. "signs token exchange" .-> A
~~~

Every arrow represents a handoff of data over a connection and across a trust boundary. Each service must know what kind of evidence it is receiving.

### 3.1. Client to Gateway

A client can send a bearer access token, custom headers like X-User-Id, X-Roles, X-Tenant-Id, or tenant/resource ID parameters in the URL and body.

At the Internet boundary, client-supplied identity headers are untrusted input. A client can trivially craft X-User-Id: admin or X-Roles: ["administrator"]. The Gateway must verify the token and never use such headers as the source of identity.

### 3.2. Gateway to API

The Gateway may forward the original token verbatim, forward internal headers after verifying the token, or ask the Authorization Server for a token targeting the destination API.

The API must know exactly which pattern is in use. If an API accepts both tokens and headers without defining precedence, a single request can carry two conflicting identities.

### 3.3. API to Downstream API

The Billing API may use its own privileges to read attachments or call the Document API on behalf of the user. These two cases must be separated:

- **Service-to-service:** Billing API calls using its own service principal.
- **On-behalf-of/delegation:** Billing API calls on behalf of user-514 with a specific delegated scope.

Never use the Billing API's broad privileges to infer that the end user also holds equivalent privileges.

## 4. Relaying the Original JWT: The Signature Still Holds, Yet Audience Decides

When a Gateway relays the original access token unmodified, the JWT signature remains verifiable by downstream services if they trust the issuer and hold the corresponding key.

This does **not** mean the token can be used at every service.

Example token:

~~~json
{
  "iss": "https://identity.example.test",
  "sub": "user-514",
  "aud": "https://api.example.test/billing",
  "scope": "invoice:read",
  "exp": 1900003600
}
~~~

The Billing API can accept this token because the audience matches. If the Billing API forwards the same token to the Document API, the Document API must reject it if the audience does not include or target the Document API under its contract.

### 4.1. Why Not Use One Token for Every Service?

A token with an overly broad audience can be replayed across multiple resource servers:

- A token leaked at one service can be replayed against another.
- A scope for one API can be misinterpreted as a privilege at another.
- Different APIs may interpret roles/permissions differently.
- Blast radius and accountability become unclear when one service is compromised.

Prefer tokens with an explicit audience for the target resource server. If a system permits multi-audience tokens, explicitly define which claims and privileges each recipient may exercise.

### 4.2. Relaying a Token Is Not Delegating Authority

A Gateway forwarding a token does not mint new privileges. Nor can the Gateway alter a signed JWT's payload while keeping the old signature intact; modifying any claim invalidates the signature.

If a service needs to issue a new token, that token must be signed by an authorized issuer and explicitly indicate which service vouches for its assertions.

### 4.3. Bearer Tokens Are Reusable Credentials

Anyone possessing a bearer token accepted by a resource server can use it. Therefore:

- Transmit tokens only over protected channels such as TLS.
- Never log raw tokens in logs, URLs, messages, or telemetry.
- Do not forward tokens to services that do not need them.
- Bound token lifetime and audience according to risk.
- Consider sender-constrained tokens when mitigating token theft and replay.

## 5. Claims in Headers Are Not Self-Authenticating

Some systems use a reverse proxy or API Gateway to verify a token and inject headers:

~~~http
X-Authenticated-User: user-514
X-Authenticated-Issuer: https://identity.example.test
X-Tenant-Id: company-a
X-Granted-Scope: invoice:read
~~~

These headers are plain HTTP metadata. They carry no independent signature and do not prove who created them.

### 5.1. Header Spoofing Risks

If the Gateway leaves client-sent headers intact and the backend API trusts them, a client can send:

~~~http
X-Authenticated-User: admin
X-Tenant-Id: company-b
X-Granted-Scope: invoice:approve
~~~

The backend API may mistake spoofed client input for Gateway authentication output.

### 5.2. Rules for Protecting Internal Headers

If an architecture uses headers to forward identity:

1. The Gateway must strip or overwrite all same-named identity headers sent by the client.
2. Backend APIs must only accept those headers from authenticated Gateways or proxies.
3. Internal connections must authenticate peers, e.g., via mTLS or equivalent service identity mechanisms.
4. Block direct network access to backend APIs from unauthorized sources.
5. Define schema, data types, origin, and semantics for every header.
6. Never use Gateway-added headers as evidence for claims the Gateway did not actually verify.
7. When multiple proxies participate, specify which component adds, strips, and trusts each field.

Relying solely on an internal network or private IP address does not establish a strong trust boundary. An attacker can pivot from another compromised service on the same network or exploit a misconfigured route.

### 5.3. Do Not Mix Headers and Tokens Ambiguously

Suppose a request carries:

~~~http
Authorization: Bearer <token-for-user-A>
X-Authenticated-User: user-B
~~~

The API must enforce an unambiguous contract:

- If verifying the JWT directly, derive the principal from the verified claims.
- If trusting Gateway-authenticated headers, accept requests solely from the trusted Gateway and guarantee clients cannot inject headers.
- Never pick whichever header appears higher-privileged or whichever token appears more convenient.
- If identities from two sources disagree, reject the request and log the event per policy.

## 6. When an Intermediary Issues a New Token

A Gateway or service may mint an internal JWT so downstream services never receive the original bearer token. In that case, distinguish:

- **New issuer:** which service signed the new token?
- **Subject:** which user or entity does the token represent?
- **Actor:** which service or agent is acting on the subject's behalf?
- **Audience:** which downstream API is allowed to accept the token?
- **Scope/permission:** which privileges are delegated for this call?
- **Provenance:** where did the assertions about subject and privileges originate?

The new token is an assertion of the new issuer. If the Gateway signs the token, downstream trusts the Gateway for the claims placed inside it; downstream no longer receives direct cryptographic assurance from the original Identity Provider.

### 6.1. Never Impersonate the Original Issuer

Suppose the Billing API mints a new JWT and sets:

~~~json
{
  "iss": "https://identity.example.test",
  "sub": "user-514",
  "aud": "https://api.example.test/documents"
}
~~~

while signing it with the Billing API's own private key. This misrepresents provenance: iss claims the Identity Provider issued the token, whereas the signature belongs to the Billing API. The Document API will reject it because the key does not belong to that issuer—or worse, a misconfigured trust store could misattribute the issuer.

If the Billing API issues an internal token, iss must identify the Billing API or an authorized internal issuer. Separate claims/context must represent the original subject and actor per contract.

Never copy the original issuer's iss into a new token signed with an intermediary's key as if the original issuer minted it.

### 6.2. Distinguishing Subject and Actor

In delegation flows:

- **sub** typically identifies the subject the token represents.
- **act** per RFC 8693 can describe the actor operating on the subject's behalf.

Illustrative payload:

~~~json
{
  "iss": "https://authorization.example.test",
  "sub": "user-514",
  "aud": "https://api.example.test/documents",
  "act": {
    "sub": "billing-service"
  },
  "scope": "document:read",
  "exp": 1900001200
}
~~~

In this example, the subject is user-514 and the actor is billing-service. Exact semantics depend on the token exchange and contract implemented by the parties.

Do not confuse:

- **sub:** the represented subject.
- **act:** the actor operating on behalf of the subject in the delegation context.
- **client_id:** the client application associated with the token per profile/contract.
- **iss:** the issuer of the current token.
- **aud:** the intended resource server for the token.

An actor does not gain authority merely by appearing in a claim. The Authorization Server must verify that the actor is permitted to represent the subject; the resource server must still validate the token and its own policies.

## 7. OAuth Token Exchange and Downstream Delegation

OAuth 2.0 Token Exchange (RFC 8693) specifies a mechanism where a party exchanges an input token for a new token suited to another context. It standardizes minting downstream tokens rather than forwarding wrong-audience tokens verbatim.

General flow:

1. Client obtains an initial access token targeting the first API.
2. Billing API verifies the token and determines the subject and required privileges.
3. Billing API asks the Authorization Server for a token targeting the Document API.
4. Authorization Server verifies subject, actor, grant, resource/audience, and delegation permissions.
5. A new token is issued with audience and privileges tailored for the Document API.
6. Document API verifies the new token and still enforces object-level authorization on the target resource.

### 7.1. Illustrating Input and Output Tokens

Input token:

~~~text
iss = Identity Provider
sub = user-514
aud = Billing API
scope = invoice:read
~~~

Downstream token:

~~~text
iss = Authorization Server
sub = user-514
act.sub = billing-service
aud = Document API
scope = document:read
~~~

The output token should not inherit the entire scope of the input token. It should contain only the permissions needed and approved by the Authorization Server for the downstream call.

### 7.2. Subject Token and Actor Token

RFC 8693 defines token exchange parameters such as **subject_token**, **subject_token_type**, and optionally **actor_token** with its corresponding type. The subject token represents the subject; the actor token can provide evidence of the party acting on behalf of the subject.

The Authorization Server must determine:

- Is the subject token valid and appropriate?
- Is the actor token valid, and is the actor allowed to act on behalf of the subject?
- Is the target resource/audience permitted?
- Are the requested privileges within the subject's and actor's authorized delegation scope?
- Are there tenant, client, lifetime, or action-type constraints?

Presenting subject_token or actor_token does not compel the Authorization Server to issue a token. They are inputs to a fresh authorization decision.

### 7.3. The act and may_act Claims

RFC 8693 describes the **act** claim to represent the actor in an exchanged token and the **may_act** claim to express which actors are authorized to act on behalf of a subject in an appropriate context.

Do not invent arbitrary semantics for these two claims:

- **act** describes the actor in the token; it is not a blanket permission.
- **may_act** is a fact evaluated by the Authorization Server during delegation; resource servers must still enforce policies.
- Nested actor chains must follow the profile and contract; never drop intermediate actors if doing so loses delegation traceability.

## 8. Never Escalate Privileges Across a Service Chain

A fundamental principle is that downstream privileges must never automatically exceed what both the subject and actor are permitted to exercise in the current context.

Suppose:

~~~text
User permission:       invoice.read
Billing service grant: document.read
Requested downstream:  document.read
Document API policy:   document.read on DOC-100 only
~~~

The Document API should only allow the operation if every necessary condition holds. Even if the Billing service holds document.delete, when a user only requests reading an attachment, the service must not exercise delete privileges on the user's behalf.

A conservative mental model:

~~~text
Effective delegated authority
    = subject authority
    INTERSECT actor delegation grant
    INTERSECT downstream token scope
    INTERSECT resource policy
    INTERSECT current business constraints
~~~

This illustrates narrowing authority via the intersection of constraints, not a mandatory formula across all protocols. Systems may grant independent service permissions for internal jobs, but must clearly distinguish those jobs from actions performed on a user's behalf.

### 8.1. Confused Deputy

A confused deputy occurs when a broadly privileged service is abused to perform actions the caller is unauthorized to perform.

Example:

1. User A only has permission to read company-a invoices.
2. Billing API holds a service credential capable of reading all documents.
3. User A submits a document ID belonging to company-b.
4. Billing API fails to check User A's permissions on that document.
5. Billing API calls Document API using its own broad service credential.
6. Document API accepts the service principal and returns company-b's document.

To prevent this flaw:

- Billing API checks User A's permissions on the resource before calling downstream.
- Downstream tokens grant only the necessary action and resource.
- Document API checks tenant/object policy on the request.
- Actor and subject are explicitly represented when using delegation.
- Service privileges are never implicitly treated as user privileges.

### 8.2. Do Not Trust Service-Inferred Privilege Claims Without Authority

A business service may know a user signed in, yet lack authority to decide admin roles or payment privileges. If that service signs:

~~~json
{
  "sub": "user-514",
  "roles": ["super_admin"],
  "permissions": ["payment.refund"]
}
~~~

downstream should only trust those claims if the service is authorized by contract to assert them. Having the ability to sign a JWT does not grant identity or permission authority.

## 9. Preserving Claim Provenance and Semantics

When an intermediary transforms claims, it must preserve the answer to: **who asserted this claim and how was it verified?**

### 9.1. Distinguishing Original and Derived Claims

| Claim/Context | Possible Origin | What the Recipient Must Understand |
| --- | --- | --- |
| **sub** in original token | Identity Provider | Subject identified by original issuer. |
| **iss** in original token | Identity Provider | Original token issuer. |
| **aud** in new token | Authorization Server | API intended to receive the new token. |
| **act** | Authorization Server / token exchange | Actor represented in the delegation flow. |
| **tenant context** | Identity Provider or membership system | Must follow contract and may require live status checks. |
| **resource classification** | Resource management system | Object attribute; never take from client. |
| **risk score** | Risk evaluation service | Assertion by that service; must define issuer, freshness, and usage. |

If a service infers tenant, role, or risk level itself, it must hold authority over that data or mark it explicitly as its own assessment.

### 9.2. Do Not Erase Provenance Through Arbitrary Claim Renaming

For example, Service A extracts sub from the original issuer and creates a header:

~~~http
X-User: user-514
~~~

Downstream, this header no longer indicates which original issuer identified user-514, whether Service A verified the token or merely decoded the payload, whether the client injected the header from the start, whether Service A is authorized to vouch for user-514, or whether the original token targeted downstream.

When forwarding context, use an explicit contract covering origin, authenticated connections, and semantics. For cross-service delegation, token exchange typically conveys subject/actor/audience far more clearly than ad-hoc unsigned headers.

### 9.3. Allowlisting Claims

Never copy the entire payload of an incoming token into a new token. Include only claims needed downstream:

- Subject/actor appropriate for the call's purpose.
- Downstream audience.
- Minimum required scope/permission.
- Necessary tenant or resource context.
- Appropriate lifetime.
- Contract version claim if needed.

Avoid forwarding sensitive data or unrelated claims. Data minimization also reduces the risk of downstream misinterpreting claims defined by another issuer.

## 10. Trust Boundaries and Service-to-Service Connection Authentication

A JWT verifies the token issuer; it does not verify that the connecting service is the workload the architecture expects. Conversely, mTLS authenticates the peer/connection, yet does not decide which objects an end user may access.

The two layers complement each other:

- **Workload/service identity:** which service is connecting?
- **User/delegated identity:** which subject does the request represent?
- **Authorization:** which actions may that service or subject perform on which resources?

### 10.1. mTLS for Service-to-Service

Mutual TLS lets two services authenticate each other and protect the transport channel. For instance, the Document API accepts connections only from the Billing API presenting a valid certificate/workload identity.

Yet authenticating the Billing API via mTLS only proves the caller is the Billing API under the trust configuration. It does not prove user-514 is permitted to read DOC-100. The Document API still needs token/delegation context or appropriate policy checks.

### 10.2. Sender-Constrained Tokens

Bearer tokens can be replayed if stolen. Certain OAuth mechanisms bind access tokens to a client's key or certificate:

- **Mutual-TLS Certificate-Bound Access Tokens** (RFC 8705) bind tokens to a client certificate per profile.
- **Demonstrating Proof of Possession (DPoP)** (RFC 9449) uses request proofs signed with the client's key.

These mechanisms reduce the risk that merely possessing a token string allows using it. They do not replace audience, actor/subject, tenant, or resource checks.

### 10.3. Blocking Gateway Bypass Paths

If backend APIs assume every request passed through the Gateway:

- Prevent direct network access to backend APIs from the Internet or untrusted sources.
- Authenticate connections from the Gateway.
- Reject forwarded headers arriving over unauthenticated connections.
- Maintain explicit policies for health checks, batch jobs, and service-to-service traffic.
- Define clearly whether backend APIs verify tokens themselves or accept Gateway assertions.

Never rely solely on placing an API inside a private subnet to skip identity and authorization checks.

## 11. Forwarded Claims in Messages and Background Jobs

Not all flows are synchronous HTTP requests. A service may enqueue a message for another service to process asynchronously.

Example message:

~~~json
{
  "event_id": "evt-8102",
  "requested_by": "user-514",
  "actor_service": "billing-service",
  "tenant_id": "company-a",
  "action": "invoice.export",
  "resource_ids": ["INV-100", "INV-101"]
}
~~~

The payload above is illustrative business context, not standalone authentication evidence. Consumers must verify message origin and job policy.

### 11.1. Do Not Put Bearer Tokens Into Queues Carelessly

Bearer tokens inside messages can outlive intended windows, linger in dead-letter queues, logs, or backups, be misused by unintended consumers, or get processed after user privileges have been revoked.

Instead, messages can carry a job ID and minimal context. Workers retrieve authorization details from trusted sources, re-check permissions at execution time per policy, and verify authorization when users download results.

### 11.2. Verifying Message Origin

Consumers need to know:

- Which producer sent the message?
- Is that producer authorized to request this job type?
- Was the payload tampered with?
- Is the event replayed or duplicated?
- Are subject, actor, tenant, and resource context verified?
- Must permissions be re-checked at execution time?

Message signatures or broker authentication protect origin and integrity, yet do not automatically grant business authorization.

## 12. Designing a Claim-Forwarding Contract

An internal contract for the Billing API calling the Document API might define:

~~~yaml
contract_id: billing-to-documents/v1
caller_service:
  identity: billing-service
  authentication: mutual_tls

incoming_token:
  trusted_issuer: https://identity.example.test
  expected_audience: https://api.example.test/billing
  token_purpose: access_token

downstream_token:
  issuer: https://authorization.example.test
  expected_audience: https://api.example.test/documents
  subject_source: verified_incoming_subject
  actor: billing-service
  allowed_scope:
    - document:read
  tenant_source: verified_membership_context
  maximum_lifetime_seconds: 300

authorization:
  subject_must_be_allowed_for_resource: true
  actor_must_be_authorized_to_delegate: true
  downstream_scope_must_be_narrowed: true
  missing_or_invalid_context: deny
~~~

This is an illustrative application specification, not a mandatory JWT or OAuth standard schema. It helps teams agree on who authenticates the incoming request, which service calls downstream, who the represented subject is, who the actor is, which issuer mints downstream tokens, which audience receives them, which scopes are permitted, where tenant context originates, and what causes denial.

### 12.1. Claim Provenance Rules

| Field | Trusted Source | Verification Method |
| --- | --- | --- |
| Subject | Incoming token issuer | Verify JWT, issuer, and subject mapping. |
| Actor service | Caller workload identity | mTLS or configured service authentication. |
| Downstream audience | Authorization Server | New token must carry matching audience. |
| Downstream scope | Authorization Server per grant/policy | Check granted scopes, not merely requested scopes. |
| Tenant | Authoritative membership source | Cross-check token context with live membership as required. |
| Resource ID/owner/state | Data-owning service | Load object from data store and check relationships. |
| Delegation | Authorization Server or delegation store | Verify actor is permitted to represent subject within exact scope. |

## 13. Pseudocode: Calling Downstream with Properly Scoped Delegation

The example below illustrates the Billing API receiving a user request and calling the Document API. Token verification must validate signature, issuer, audience, timestamps, profile, and required claims.

~~~text
function getInvoiceDocument(request):
    incoming = validateAccessToken(
        extractBearerToken(request.headers),
        trustedIssuer = "https://identity.example.test",
        expectedAudience = "https://api.example.test/billing"
    )
    if incoming.failed:
        return HTTP 401

    subject = resolvePrincipal(incoming.claims.iss, incoming.claims.sub)
    if subject is null:
        return HTTP 403

    invoice = loadInvoice(request.invoiceId)
    if invoice is null:
        return HTTP 404

    if not billingPolicy.canReadInvoice(subject, invoice):
        return HTTP 404

    if not billingPolicy.canReadAttachedDocument(subject, invoice):
        return HTTP 403

    downstreamToken = authorizationServer.exchange(
        subjectToken = incoming.originalToken,
        actor = authenticatedServiceIdentity("billing-service"),
        audience = "https://api.example.test/documents",
        requestedScope = ["document:read"],
        resourceContext = invoice.documentId
    )
    if downstreamToken.failed:
        return HTTP 403

    response = documentApi.getDocument(
        documentId = invoice.documentId,
        bearerToken = downstreamToken
    )
    return response
~~~

This pseudocode illustrates intent, not complete RFC 8693 request syntax. The Authorization Server must independently validate the subject token, actor/service identity, delegation, resource, audience, and permitted privileges. The Document API must still verify the downstream token and check permissions on the actual document.

Never treat resourceContext submitted by the Billing API as truth solely because the Billing API can call the Authorization Server. The Authorization Server needs policies verifying or bounding caller rights over that context.

## 14. Common Mistakes When Forwarding Claims

| Mistake | Risk | Prevention |
| --- | --- | --- |
| Trusting client-sent X-User-Id | User impersonation. | Gateway strips/overwrites headers and authenticates forwarder. |
| Trusting every header from the internal network | Compromised services can spoof identities. | Authenticate workloads, restrict origins, and enforce contracts. |
| Relaying tokens with wrong audience | Downstream accepts tokens not meant for it if aud checks are skipped. | Every resource server validates audience. |
| Using one broad token for all APIs | Token compromise at one service widens blast radius. | Issue tokens with minimal audience and scope. |
| Minting new JWTs keeping original iss | Issuer spoofing or broken trust configuration. | Use the actual signing service's issuer; represent subject/actor separately. |
| Copying all claims into new tokens | Unrelated or differently scoped claims get misinterpreted downstream. | Allowlist necessary claims and document provenance. |
| Treating service identity as user identity | Service's technical rights get exercised in place of user's rights. | Separate actor, subject, and independent service rights. |
| Treating actor as permission | Actor appears in token yet may lack delegation authorization. | Authorization Server verifies delegation; downstream enforces policy. |
| Downstream scope wider than needed | Confused deputy and privilege amplification. | Downscope to exact required actions and resources. |
| Putting bearer tokens in queues/logs | Tokens persist and can be replayed later. | Pass minimal context; avoid storing bearer tokens. |
| Trusting message payloads solely due to internal broker | Misconfigured producers/consumers spoof context. | Authenticate producers, enforce integrity, replay protection, and authorization. |
| Skipping authorization downstream | Intermediaries bypass policies of resource-owning APIs. | Downstream verifies tokens and object-level policies itself. |
| Failing to distinguish original vs. derived claims | Cannot trace authority behind authorization decisions. | Record provenance and contract versions. |

## 15. Testing Trust Boundaries Across Services

Testing must cover tokens, headers, delegation, and service identities.

### 15.1. Bearer Token Relay Tests

~~~text
Token with aud = Billing API, sent to Billing API
    -> may proceed to authorization checks

Token with aud = Billing API, sent to Document API
    -> reject if Document API is not an allowed audience

Expired token or untrusted issuer
    -> reject

Token with modified payload and old signature
    -> signature verification fails

Token with array audience
    -> handle per published multi-audience policy
~~~

### 15.2. Header Forwarding Tests

- Client sends spoofed X-Authenticated-User; Gateway must strip/overwrite it.
- Client sends a different X-Tenant-Id; Gateway/API must not trust it unverified.
- Direct requests to backend APIs without valid service identity must be rejected.
- Duplicate or multi-valued headers must follow contract handling, never arbitrary selection.
- Headers from untrusted proxies must be rejected.

### 15.3. New Token and Provenance Tests

- Tokens signed by Billing API must be identified with Billing API's or the actual internal signing issuer.
- Reject forged tokens claiming the original issuer while signed by another key.
- Subject and actor must remain distinct.
- An actor cannot represent a user unless Authorization Server approved delegation.
- Downstream tokens must carry proper audience and scope.
- Tenant/resource claims must originate from contract-permitted sources.

### 15.4. Privilege Escalation and Confused Deputy Tests

- A user with only invoice.read cannot make Billing API call document.delete on their behalf.
- A broadly privileged service cannot exercise those rights for an under-privileged user request.
- Downstream rejects objects belonging to another tenant.
- Token exchange never grants scopes exceeding subject/actor policy.
- Downstream tokens fail at other APIs.

### 15.5. Message and Background Job Tests

- Messages from spoofed producers are rejected.
- Replayed events do not trigger duplicate execution beyond idempotency policy.
- Jobs running after privileges are revoked enforce current policy.
- Export results cannot be downloaded by another principal knowing only the job ID.
- No bearer tokens appear in logs, dead-letter queues, or telemetry.

## 16. Trust Boundary Design Checklist

Before allowing a service to forward identities or claims, answer:

1. **Evidence type:** relaying original JWT, forwarding headers, minting new tokens, or passing message context?
2. **Issuer:** which issuer signs the current token; which claims does an intermediary have authority to assert?
3. **Audience:** which API is the token for; does downstream verify its own audience?
4. **Subject and actor:** who is represented, which service is acting, and is the actor authorized to delegate?
5. **Client/service identity:** are client_id, service principal, and user principal kept distinct?
6. **Claim provenance:** does each claim originate from issuer, membership service, resource service, or intermediary inference?
7. **Header security:** are client headers stripped/overwritten; are internal connections peer-authenticated?
8. **Downscoping:** are downstream privileges bounded by action, resource, tenant, and lifetime?
9. **Resource policy:** does downstream independently check permissions on the actual object?
10. **Token lifecycle:** do tokens have appropriate lifetimes, sender constraints, or revocation support?
11. **Message context:** how are producer auth, integrity, replay, idempotency, and execution-time permissions controlled?
12. **Audit:** can you trace subject, actor, issuer, audience, service hops, action, resource, and decision?
13. **Failure handling:** how are missing claims, wrong issuers, invalid actors, or unavailable verification services denied?
14. **Testing:** have you tested header spoofing, wrong audience, token substitution, confused deputy, and overly broad downstream scope?

## 17. Key Takeaways

- Forwarded claims do not become trustworthy merely by passing through an internal service.
- Original JWTs preserve cryptographic integrity when relayed unmodified, yet downstream must still verify issuer, audience, profile, timestamps, and permissions.
- Identity headers carry no signatures; trust headers only from authenticated proxies after client-supplied headers are stripped or overwritten.
- If a service mints a new JWT, the new token is an assertion of the new issuer; never impersonate the original issuer.
- Distinguish **sub** (subject), **act** (actor), **client_id**, **iss**, and **aud**.
- Token exchange can mint downstream tokens with narrow audience and privileges; the Authorization Server must still verify subject, actor, and delegation.
- Service privileges are not user privileges. Prevent confused deputy and privilege amplification.
- Downstream services must verify tokens independently and check permissions on actual resources.
- Protect HTTP headers, message queues, background jobs, caches, and audit logs; never let bearer tokens spread unnecessarily.

**Technical references:** RFC 7519 (JSON Web Token); RFC 8725 (JWT Best Current Practices); RFC 9068 (JWT Profile for OAuth 2.0 Access Tokens); RFC 8693 (OAuth 2.0 Token Exchange, including actor and delegation claims); RFC 8705 (OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens); RFC 9449 (OAuth 2.0 Demonstrating Proof of Possession); RFC 9700 (Best Current Practice for OAuth 2.0 Security). Standards define tokens and delegation mechanisms; trust boundaries and claim authority must still be agreed upon by services under an application contract.
