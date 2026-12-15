# Explicit identity context

## 1. What is explicit identity context?

**Explicit identity context** is an explicitly represented identity context so that a component knows who is requesting an action, where authentication evidence came from, what scope is being used, and which information remains trustworthy enough for the current decision.

In Zero Trust-oriented IAM, a request coming from the internal network, a VPN, or a familiar host does not by itself create access rights. Enforcement components need a concrete basis regarding identity and permissions for the resource under consideration.

For example, the reporting service receives a request to "export tenant An's data." Knowing only that the request came from the API Gateway does not answer:

- Which user initiated the request?
- Which service is directly calling?
- Is tenant An within the scope the user is permitted to operate in?
- How was the identity authenticated and at what time?
- Is the data export permission still in effect?
- Is the receiving service an authorized target for receiving this evidence or delegation?

Explicit identity context makes those questions explicit. It is not a single token type, a mandatory JSON standard, or an ALLOW decision carried across the entire system. It is a way of organizing and using identity evidence so every decision point understands the meaning, provenance, and limits of the evidence.

## 2. Separating authentication, context, and authorization

The following three layers are related yet serve distinct responsibilities:

| Layer | Core question | Illustrative result |
|---|---|---|
| Authentication | Which identity does this credential or session prove? | Internal subject `u-174` authenticated via an accepted source |
| Identity context | In what role, scope, and with what evidence is that identity participating in the request? | User `u-174`, caller `svc-reports`, tenant `tenant-an` |
| Authorization | For the specific resource and action, is it permitted? | Allow `document.read` for documents belonging to tenant An |

A valid context does not mean every action is permitted. A user may have authenticated strongly yet lack data export permissions; a workload may hold valid credentials yet not be permitted to operate in the requested tenant.

Conversely, a role assigned in a database does not replace authentication. The server must know which subject the role belongs to and whether that subject is genuinely the party making the request.

A decision can be represented conceptually:

```text
decision = policy(
    identity_context,
    requested_action,
    resource_context,
    current_authorization_state
)
```

`identity_context` supplies evidence about the principal and how the principal participates. `resource_context` describes the actual resource resolved by the server. `current_authorization_state` includes states that must be checked, such as membership, revoked permissions, or a locked tenant. Do not take all of these inputs from a JSON payload self-supplied by the client.

## 3. Components that need to be made explicit

There is no single list of fields applicable to every application. A context should be sufficient for the system's policy, have clear provenance, and avoid collecting unnecessary data.

| Component | Meaning | Example |
|---|---|---|
| Subject | The principal whose permissions are being evaluated | User `u-174` or workload `svc-importer` |
| Immediate caller | The party authenticated on the current connection or request | Service `svc-reports` |
| Principal type | Helps avoid mixing users, workloads, and anonymous callers | USER, WORKLOAD |
| Identity source | Trusted authentication domain or issuer | Configured identity connection |
| Tenant or organization | Organizational scope being requested and how thoroughly it has been verified | `tenant-an` |
| Authentication evidence | Method, timestamp, and authentication level meaningful within the system | Recent authentication via an accepted method |
| Target audience | Which component is permitted to accept the credential or delegation | `documents-api` |
| Delegation | On whose behalf the caller may act and within what limits | Reading the user's reports within one tenant |
| Relevant attributes | Policy inputs from accepted sources | Membership version, device state |
| Traceability info | Links requests and decisions for investigation | Request ID, decision ID |

A Request ID helps traceability, not authentication proof. A Tenant ID indicates scope, not membership proof. A field named `verified` also carries no value if the caller sets it themselves.

For federated logins, external identifiers must be understood within the scope of their issuer. Do not assume two identical subject values from two different sources refer to the same person. Email and display name suit many UI needs, yet they should not replace a stable identity key.

## 4. Subject, caller, and actor are not always the same

### 4.1. User calling directly

In a straightforward request, the client sends an access token representing the user and the API validates that token. The subject of the decision is the user. The client software identity, if provided and verified, is a separate component.

Do not infer the client application's identity from `User-Agent` or a self-declared header. They can aid diagnostics, yet they are insufficient as an authorization basis.

### 4.2. Service acting on behalf of a user

Suppose:

```text
Lan -> Reports API -> Documents API
```

At Documents API:

- Lan may be the subject whose document access permissions must be evaluated.
- Reports API is the immediate caller.
- The delegation relationship must explain why Reports API is allowed to perform actions on Lan's behalf.
- Target resource and tenant still need to be checked at Documents API.

If Documents API only knows "caller is Reports API" and then uses Reports API's full administrative permissions to fulfill every user request, the service can turn into an intermediary exercising broader permissions than the user actually holds. This problem is commonly described by the confused deputy concept.

The solution is not merely adding `X-User-Id`. The receiving service needs evidence or a delegation mechanism it genuinely trusts, bound to the subject, caller, intended recipient, and appropriate scope.

### 4.3. Autonomous workload

A periodic sync job may have no user present. The subject here is the workload with its own grants. There is no need to create a fake user or assign `user_id=admin` to pass through the verification flow.

If the job was created from a request by Lan, the fact that "Lan initiated it" may be needed for auditing, yet it does not automatically become permanent permissions for the job. The design must determine whether the job runs under Lan's delegation, the workload's own grant, or another approved model.

The terms subject, actor, and caller must be defined across the system. If one service uses `actor` to mean the initiator while another interprets it as the current workload, auditing and authorization can conflict despite using the same field name.

## 5. Establishing context at a clear trust boundary

A typical processing flow:

```text
Request and credentials
        |
        v
Verify credential/session and issuer
        |
        v
Map to internal identity
        |
        v
Resolve tenant, caller, and delegation
        |
        v
Enrich attributes from authoritative sources
        |
        v
Build internal identity context
        |
        v
Evaluate policy for action and resource
```

### 5.1. Verify evidence before using claims

Decoding a token's payload only reads its data. It does not verify the issuer, integrity, expiration, or intended recipient.

The authentication mechanism must perform checks appropriate to the credential type: for example, accepted issuer, signature against trusted configuration, expiration, target audience, and session state when required by the system. Do not pick algorithms or key sources arbitrarily from untrusted token data.

For server-side sessions, the application must verify the session is still valid before looking up the corresponding subject. Do not treat a cookie containing a user ID as evidence without proper protection and validation mechanisms.

Login credentials and API-calling credentials serve different purposes. Do not assume a token proving a login result can also be used as an access token for every API.

### 5.2. Resolving tenant from the request

A Tenant ID in a URL or header is a scope-selection request. The server must combine it with the verified identity and policy, rather than treating the client's declared tenant as proof the user belongs to that tenant.

If a credential is already bound to tenant A while the request targets tenant B, handle it per the defined contract—typically denying when no valid scope-switching mechanism exists. Do not silently swap the tenant in context and bypass the credential's binding.

### 5.3. Enriching attributes with provenance

Membership may come from an authorization store; device status may come from a device evaluation service; account state may come from an identity system.

Each attribute needs clear semantics, provenance, and an appropriate evaluation timestamp. Two sources reporting the same role name do not mean they share the same authority to grant that role.

Do not stuff all profile data into the context simply because it is readable. Large contexts increase sensitive data propagation, processing overhead, and the risk of services misinterpreting attributes.

## 6. Example of an internal context

This is an illustrative application-defined schema, not an access token template or a mandatory claim standard.

```json
{
  "subject": {
    "kind": "USER",
    "id": "u-174",
    "identity_domain": "company-login"
  },
  "caller": {
    "kind": "WORKLOAD",
    "id": "svc-reports"
  },
  "tenant_id": "tenant-an",
  "authentication": {
    "authenticated_at": "2026-05-10T08:20:00Z",
    "assurance_profile": "strong-user-auth",
    "evidence_source": "validated-user-session"
  },
  "delegation": {
    "recipient": "documents-api",
    "permitted_actions": ["document.read"],
    "expires_at": "2026-05-10T08:30:00Z"
  },
  "attributes": {
    "membership_id": "m-508",
    "membership_version": 12
  },
  "request_id": "req-728"
}
```

The timestamps and profile names are example data only. The system must have rules mapping evidence sources to these values, rather than letting clients pick `strong-user-auth` themselves.

Understand the context's limits:

- `subject.id` is meaningful only if produced after identity verification and mapping.
- `caller.id` must come from workload authentication mechanisms, not a service name self-declared by the caller.
- `tenant_id` must match permitted scope and resource.
- `permitted_actions` is the delegation boundary in the example; it does not bypass other authorization conditions.
- `membership_version` is reconciliation information; it does not prove membership has not been revoked unless checked.
- `request_id` serves only for observability correlation.

If this context is transmitted across the network as data, its integrity, sender, recipient, and validity must be protected by the communication contract. Do not send the JSON above and treat every service on the internal network as authorized to mint an equivalent copy.

## 7. Propagating context across multiple services

### 7.1. Do not trust headers simply for being inside the internal network

An error-prone design:

```http
X-User-Id: u-174
X-Tenant-Id: tenant-an
X-Role: ADMIN
```

If a service merely reads these three headers and grants permissions, any party able to send requests to the service can self-declare an identity or privileges.

A trusted gateway can serve as the initial authentication point, provided these conditions are enforced:

- Strip or overwrite untrusted identity headers from clients.
- Authenticate the sender on connections to target services.
- Ensure no shortcut paths bypass protection mechanisms.
- Maintain a contract on context provenance, semantics, and scope.
- Prevent an unauthorized service from minting contexts for others.
- Check authorization where actions execute or at an unbypassable enforcement point.

You cannot simply configure a gateway to inject headers and conclude the entire system has a trustworthy context.

### 7.2. Choosing mechanisms suited to the boundary

Several propagation approaches can be applied depending on architecture:

| Propagation approach | What must be guaranteed |
|---|---|
| Target service verifies a credential valid for it | Credential matches target, scope, and usage type |
| Context protected by an authoritative intermediary | Accepted signing key or sender, recipient, validity, and authority to mint context |
| Delegation credential aimed at the next service | Subject, caller, tenant, and scope are not expanded beyond permission |
| Reference to server-side state | Caller is authenticated and cannot use references to read another request's context |

An mTLS connection can authenticate the workload presenting a credential on that connection per trust configuration. It does not by itself prove the original user's identity or grant the caller authority to act on behalf of every user.

Similarly, a signed context does not automatically guarantee the data is still fresh or the action is permitted. The receiving service must still understand which attributes the signer is authorized to assert and verify required constraints.

### 7.3. Narrowing when crossing a new boundary

A credential valid for Reports API should not by default be forwarded to Documents API. The recipient should receive evidence or delegation tailored to itself.

Across multiple service tiers, do not automatically expand permissions:

```text
User is allowed to read documents in tenant An
        |
        v
Reports API is asked to read to generate a report
        |
        v
Documents API receives only the read scope needed within tenant An
```

Do not turn a read request into delete permissions, do not switch tenants, and do not use a platform-wide operational identity to substitute for a delegation lacking conditions.

## 8. Freshness, revocation, and step-up authentication

Context is a snapshot of certain evidence at a point in time, not an immutable truth.

Changes that can occur after context is created:

- User is locked or leaves the tenant.
- Role is removed.
- Device no longer meets conditions.
- Session is revoked.
- Tenant becomes inactive.
- Workload credential expires.
- Action policy is updated.

The design must choose which data can come from a snapshot, which must be looked up again, and the maximum acceptable latency. An unexpired access token does not guarantee current permissions have not changed.

For sensitive actions, a policy may require recent authentication or an appropriate assurance level. Distinguish token issuance time from when the user actually authenticated. Refreshing a token does not prove the user just re-authenticated.

Method labels or authentication levels must be interpreted according to accepted sources and configurations. Do not infer "strong enough" solely from a client-supplied string.

Additional authentication only satisfies conditions it can prove. Someone who no longer has membership cannot regain access by completing MFA. Policy can require step-up for someone already meeting baseline conditions; it does not use step-up to bypass revoked permissions.

For streams or long-running tasks, define re-evaluation points rather than assuming start-of-session results stay true until the end. Consistency levels must match the action and data impact.

## 9. Enforcing context in the application

One way to structure this is to build an internal context after authentication, pass it explicitly into the authorization flow, and forbid business layers from reading identities directly from headers.

Illustrative pseudocode:

```text
handleReadDocument(request):
    credential = extractCredential(request)
    verifiedIdentity = authenticate(credential)

    targetTenant = resolveRequestedTenant(request)
    caller = authenticateImmediateCaller(request)
    delegation = validateDelegationIfRequired(
        verifiedIdentity, caller, targetTenant, recipient="documents-api"
    )

    identityContext = buildContextFromVerifiedEvidence(
        verifiedIdentity, caller, targetTenant, delegation
    )

    resource = loadDocumentWithinTenant(
        targetTenant.id, request.documentId
    )

    currentState = loadAuthorizationState(identityContext, resource)
    decision = evaluate(
        identityContext, action="document.read", resource, currentState
    )

    if decision is not ALLOW:
        rejectUsingApiPolicy(decision)

    return renderPermittedFields(resource, decision)
```

This is pseudocode about responsibilities; it does not dictate that every application authenticate users and workloads with two identical credentials. For direct user flows, caller can be represented differently; for userless jobs, subject is the workload without faking a user session.

Implementation principles:

**Use an immutable context per evaluation.** Do not let code mutate `tenant_id` or `subject_id` and reuse an old ALLOW result. If scope changes, create a new evaluation request.

**Restrict context creation rights.** Only the authentication component or a trusted adapter constructs verified objects. A function receiving a client DTO must never cast that DTO directly into a security context.

**Preserve integrity during asynchronous execution.** Do not rely on global variables shared across requests. If using thread-bound context, carefully manage propagation and cleanup lifecycles; thread pools or async tasks can leak identities if misused.

**Handle missing evidence per policy.** Missing mandatory attributes must not turn into default privilege. Still, not every public endpoint needs the same device data as an admin endpoint; requirements depend on defined actions.

**Bind queries to the verified scope.** A correct context still cannot rescue a query that omits tenant scope or swaps in another resource ID after authorization.

## 10. Context in caches, queues, and audits

### 10.1. Access decision caches

Caching solely by user ID can cause a result for tenant A to be used for tenant B or another action.

Cache keys must reflect inputs that affect the decision, such as:

```text
subject
caller or delegation if used by policy
tenant
action
resource or resource scope
relevant permission/policy version
```

It is not mandatory to pack every attribute into one key string. Versioning or appropriate invalidation mechanisms can be used, yet reused results must remain valid for current inputs and defined lifetimes.

### 10.2. Queues and jobs

Messages in a queue may carry subject, tenant, and request ID to continue work. Those fields must be protected under the producer–consumer contract and permissions checked at execution time per the chosen model.

Do not treat the fact that a message was once queued as indefinite execution permission. Distinguish initiator trace data from the job's current grants.

If using time-bound delegation, expired jobs must be handled per policy: stop, request fresh delegation, or route to a separately authorized flow. Do not auto-extend permissions by modifying timestamps in the payload.

### 10.3. Audit and data minimization

Audits are useful when they capture:

- Verified subject and caller.
- Tenant, action, and resource.
- Evidence source or type needed for explanation.
- Decision, reason, and policy version.
- Request correlation ID and evaluation timestamp.

Do not log access tokens, session cookies, passwords, or full user profiles. Many contexts contain data capable of linking an individual's activities; propagation and retention must be restricted by purpose and defined access controls.

An audit is evidence of the decision that occurred. Having a log line reading "user=admin" does not make that decision correct if the input identity was never verified.

## 11. Decision examples with the same user

Suppose Lan belongs to tenant An, has document read permission, and uses Reports API to generate reports.

| Scenario | Appropriate decision |
|---|---|
| Valid context, authorized caller, document belongs to tenant An | May ALLOW if other policy conditions pass |
| Client sends `X-Role: ADMIN` on its own | Do not use self-asserted values to grant permissions |
| Credential for Reports API presented to another API not accepting that target | Reject credential for this flow |
| Authenticated caller lacks delegation to read on Lan's behalf | Reject on-behalf-of-user flow |
| Tenant in request mismatches credential scope | Reject or require valid scope selection per contract |
| Lan loses membership after token issuance | Apply current verification and revocation mechanisms; do not trust snapshots forever |
| Lan has permission, but export requires fresher authentication | Require additional authentication per policy |
| Missing mandatory attribute for evaluating a sensitive action | Do not allow by default |
| Userless job uses valid workload grant | Evaluate workload as its own principal |

The key point is that every piece of evidence only applies within the semantics and scope the system accepts. Having the same username does not give two requests the same trust level, tenant, or permissions.

## 12. Mistakes to avoid

| Mistake | Consequence | Design direction |
|---|---|---|
| Trusting callers due to internal IP | A compromised workload can impersonate another party | Authenticate callers and apply permissions per request |
| Using email as a unique identity across all sources | Mistaking or wrongly merging principals | Use stable identifiers scoped to their source |
| Decoding a token and trusting claims | Unverified data becomes permissions | Verify credentials before building context |
| Having only user ID without tenant | Cross-organization permission bleed | Represent and verify tenant scope |
| Having only service ID in user-delegated flows | Workload permissions can mask user permissions | Separate subject, caller, and delegation |
| Forwarding one credential to every service | Credential misused across audiences and over-exposed | Use evidence with right recipient and scope |
| Trusting role snapshots forever | Revoked permissions stay usable | Enforce freshness, validity, and invalidation |
| Allowing clients to override internal context | Impersonation or tenant switching | Build context solely from verified sources |
| Sharing identity variables across requests | Context leaks and actions under wrong principal | Manage context lifecycle per request/task |
| Logging full context with secrets | Opens extra leaks of credentials and PII | Log minimal, controlled evidence |

Explicit identity context helps IAM turn vague assumptions into evaluable inputs: which principal, which caller, which tenant, which evidence, and up to what validity. Its value comes from trusted sources, binding context to actions and resources, and consistent enforcement wherever data is actually accessed.
