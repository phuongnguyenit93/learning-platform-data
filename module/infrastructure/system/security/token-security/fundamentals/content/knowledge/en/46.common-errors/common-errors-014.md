# Using User Tokens Indefinitely for Services

## 1. Problem and Context

A common anti-pattern in multi-service systems is capturing a user's access token or refresh token and storing it so a service can keep using it long-term. At first, this looks convenient: the user logs in once, the backend saves the token, and background workers can call APIs on the user's behalf without prompting for login again. Over time, tokens end up in databases, queues, environment variables, configuration files, or shared caches; services keep calling APIs even after the user has logged out, had permissions changed, or stopped performing that workflow.

**User tokens are not perpetual service credentials.** An access token represents an authorization context with a subject, audience, scope, and expiration. A refresh token can sustain a grant under policy, yet it remains a sensitive credential bound to a client/session and requires an explicit lifecycle, binding, storage, rotation, and revocation. Keeping a user's token for a service to use indefinitely blurs the boundary between user permissions and workload identity.

This lesson belongs to the **Common Errors** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. It connects to trust models and secure token lifecycles, distinguishing JWTs/opaque tokens, access/refresh tokens, OAuth 2.0/OIDC authentication and authorization, issuers, claims, scopes, audiences, storage, revocation, and preventing token theft or replay.

After this lesson, learners will be able to:

1. Recognize long-lived use of user tokens by services as an identity and authorization design flaw.
2. Distinguish user permissions, actor/service identities, and workload identities.
3. Explain the risks of extending access tokens or holding refresh tokens indefinitely.
4. Select appropriate client credentials/workload identity, token exchange, or delegated job authorization.
5. Design TTLs, audiences, scopes, tenants, revocation, auditing, and secret storage for services.
6. Migrate away from the legacy pattern and test to prove tokens are not used out of context.

## 2. Anti-Pattern: Turning a User's Token Into a Permanent Service Credential

Example: user Alice logs into the Portal, the backend receives her user access token and stores it in a `user_tokens` table. A nightly worker reads this token to call the Billing API, Export API, or CRM API. If the token expires, the worker uses the stored refresh token to obtain a new access token and keeps running.

~~~mermaid
flowchart TD
    U[User Alice logs in] --> P[Portal receives access token and refresh token]
    P --> DB[(Database stores Alice's tokens)]
    DB --> W[Scheduled background worker]
    W --> AS[Authorization Server]
    AS -->|Alice's refresh token| W
    W --> API[Billing / Export / CRM API]
    API --> D[Actions performed under Alice's permissions]
~~~

This model creates several hard-to-answer questions:

- If Alice logs out or her account is disabled, does the worker keep running?
- If Alice's consent is revoked or she loses tenant access, are token caches updated?
- Does the worker need all of Alice's permissions, or just a narrow permission to complete the job?
- If the database or logs leak, how long can an attacker act as Alice with those stolen tokens?
- Audits show Alice as the performer, yet which actual worker workload ran?
- When Alice leaves the organization, who tracks down and revokes every token saved across services?

Without clear answers, the system is using a human user's identity as a long-lived credential for a workload.

### 2.1. Forms of the Anti-Pattern

| Symptom | Why It Is Dangerous |
| --- | --- |
| Setting a very long access token TTL so workers rarely refresh | Expands the replay window if stolen; slow to reflect permission changes. |
| Storing user refresh tokens in a shared database | Refresh tokens can continue sustaining grants and minting new access tokens. |
| Sharing one user token across multiple services | Every service shares the permissions and makes identifying the actual actor difficult. |
| Using an admin/service owner's token for cron jobs | A personal credential can grant overly broad access and depends on staff lifecycle. |
| Copying tokens into queues, dead-letter queues, or backups | Credentials persist outside controlled boundaries and can be replayed. |
| Not revoking tokens when users log out or change permissions | Services continue operating under stale authorization contexts. |
| Using refresh tokens to auto-renew endlessly | No clear limit on delegation lifetime and no re-evaluation of business need. |
| Logging tokens to debug workers | Logs/APM become repositories of bearer credentials. |

## 3. Distinguishing Subject, Actor, and Workload Identity

To fix this anti-pattern, first clarify who is being represented and who is actually performing the work.

- **Subject:** the user or principal whose permissions are being represented, e.g., `alice`.
- **Actor:** the service/workload performing the action, e.g., `monthly-export-worker`.
- **OAuth client:** the client authenticated with the authorization server to request tokens.
- **Resource server:** the API receiving access tokens and deciding whether to allow actions.
- **Workload identity:** the identity of an application running in a trusted environment, such as a service account, managed identity, or SPIFFE identity.

In a synchronous request, a service may need to act on behalf of a user. In that case, a short-lived token can retain the user's subject while expressing the actor per policy. In an independent nightly job, the subject may be the system itself or a dedicated authorization grant issued for the job. These two scenarios should not share the same mechanism simply because both call an API.

| Need | Appropriate Identity | Common Token / Flow |
| --- | --- | --- |
| Service reads its own operational data | Workload/service identity | OAuth client credentials or workload federation |
| Service handles an active user request | User subject + service actor | Short-lived token exchange/OBO or delegation token |
| Job scheduled by a user to run later | Bounded job identity/grant; store requester as metadata | Dedicated job authorization, workload identity, and policy re-check |
| System administration tasks | Privileged workload identity with approval and dedicated scope | Client credentials/workload identity with controlled privileged permissions |
| Service calling public/internal APIs per tenant rights | Workload identity bound to tenant authorization | Client credentials with tenant policy, or token exchange per profile |

Never infer the actor from caller-supplied headers like `X-User` or `X-Service-Name`, or from IP addresses. Workload identity must be authenticated via client authentication, mTLS, platform identity, or an equivalent trusted mechanism.

## 4. Why Is Using User Tokens Indefinitely Wrong?

### 4.1. Violating Token Lifecycle Boundaries

An access token is issued for a specific purpose, audience, scope, and duration. When a service holds a token beyond the original request/session, the token is used outside its intended context. An unexpired token does not automatically mean the user still wants or is still allowed to perform that action.

Refresh tokens normally outlive access tokens, but that does not mean infinite life. Authorization servers may enforce absolute lifetimes, idle timeouts, rotation, reuse detection, client bindings, consent revocation, and session policies. Treating a refresh token as a permanent key defeats all of those controls.

### 4.2. Losing Visibility Into Permission Changes

User permissions can change:

- The user is locked or leaves the organization.
- The user loses membership in a tenant/project.
- An admin revokes a role or consent.
- Data access rights are reduced.
- The session is logged out or revoked after an incident.
- Security policies change, requiring MFA or re-authentication.

If a service keeps using old tokens, actions may keep succeeding until tokens expire or revocation mechanisms take effect. For offline-verified JWTs, resource servers may not know revocation status immediately.

### 4.3. Expanding Blast Radius When Stolen

Bearer tokens are credentials: anyone possessing the token and meeting usage requirements can make requests within the token's scope. When user tokens sit in databases, backups, queues, or logs, every copy multiplies theft surfaces. Long-TTL tokens or refresh tokens can keep generating fresh access tokens, prolonging abuse windows.

If a single user token is shared across services, investigations struggle to pinpoint which service issued a request. Attackers can also use the token to call APIs directly from another environment if tokens are not sender-constrained and resource servers do not check actor/workload claims.

### 4.4. Inaccurate Audit Attribution

If audits record only `sub=alice`, reports can mislead readers into thinking Alice acted directly. In reality, a cron job or worker made the call. During an incident, organizations must distinguish:

- Which user requested or approved the action?
- Which service/workload executed it?
- Which job, run, and code version ran?
- Which authorization policy permitted the action?
- When was the action performed?

A solid audit record captures the subject reference, actor/workload identity, job/correlation ID, and policy decision.

### 4.5. Creating Unnecessary Availability Dependencies

A service might fail if a user is disabled, a refresh token expires, consent is revoked, or a client session changes—even when the service's work should continue under business contracts. Conversely, clinging to old tokens to prevent outages lets services continue accessing resources after user rights were revoked.

This indicates a design conflating **user delegation** with **workload operational authority**.

## 5. Long-Lived Access Tokens and Endless Refresh Tokens Are Not the Fix

### 5.1. Increasing Access Token TTL

Increasing `exp` so workers run longer merely extends the window a stolen credential can be exploited. With offline JWTs, early revocation requires adding denylists, grant/session state, or other mechanisms. With opaque tokens, introspection reflects active status, though caches still introduce lag.

Access tokens should have lifetimes matched to resource sensitivity, refresh capability, latency, and revocation requirements. Never pick long TTLs simply so workers avoid handling refresh errors.

### 5.2. Keeping Refresh Tokens Forever

A refresh token is not a credential for resource servers. It is sent strictly to the authorization server/token endpoint under a grant and client binding. Storing refresh tokens inside a service demands an explicit authorization decision, a permitted client, secure storage, rotation/reuse detection, expiry, and revocation.

Even if an application holds an approved delegated refresh token by design, that does not make it a perpetual workload credential. You must define user consent, session lifetime, tenant, scope, client, storage location, and behavior when the user is disabled or revokes the grant.

### 5.3. Behavior Comparison

| Design | After User Logout / Consent Revocation | Primary Risk |
| --- | --- | --- |
| Short-lived access token, no refresh | Old token expires at `exp` or per revocation mechanism | Must handle expired job authorization and retries/re-authorization. |
| Very long access token | Can remain usable for a long time, especially offline JWTs | Large replay window and slow reflection of permission changes. |
| Long-stored refresh token, continuous refresh | Can keep requesting access tokens while the grant stays active | Refresh token leak grants persistent access; hard to bound sessions. |
| Workload identity + narrow scope | Independent of user sessions for service tasks | Requires dedicated policy and workload auditing. |
| Short-lived delegation token per job/request | Preserves subject/actor and limits duration/permissions | Requires STS/policy support and re-validating authorization. |

## 6. Choosing the Right Alternative Model

No single flow fits every service. Choose based on the question: **under whose authority is the work being done, and who is accountable for executing it?**

### 6.1. Client Credentials or Workload Identity for Service-Owned Work

If a service performs work it owns, use workload identity. OAuth 2.0 client credentials fit confidential clients permitted to use that grant. Platforms can issue short-lived identities or federated credentials to reduce reliance on static client secrets.

~~~mermaid
sequenceDiagram
    autonumber
    participant W as Background Worker
    participant AS as Authorization Server
    participant API as Resource Server

    W->>AS: Authenticate workload/client
    AS->>AS: Validate client policy, scope, and resource
    AS-->>W: Short-lived service access token
    W->>API: Request + service access token
    API->>API: Validate issuer, audience, scope, and workload policy
    API-->>W: Response
~~~

Example scopes might be `reports:generate` or `inventory:read`, with the target API as audience. The token represents the service rather than impersonating a specific user. The resource server must still check tenant/resource-level authorization for the job context.

### 6.2. Token Exchange/OBO for Synchronous Work on Behalf of a User

If a service handles a user request and must call downstream APIs in the same context, use token exchange or On-Behalf-Of (OBO) as supported by the platform:

1. The resource server verifies the incoming user access token.
2. The service authenticates its own workload with the authorization server/STS.
3. The service requests a new token for the downstream audience with minimal scopes.
4. The STS verifies subject, actor/client, grant, and policy.
5. Downstream verifies the new token and checks business permissions.

The new token can retain the user's subject and express the actor/service per profile. It should have a short TTL, a specific audience, and be used strictly within the issued flow. Do not forward the raw user token unchanged to every downstream service if the audience does not match.

~~~mermaid
sequenceDiagram
    autonumber
    participant U as User
    participant O as Orders API
    participant STS as Token Exchange / STS
    participant I as Inventory API

    U->>O: Request + user access token
    O->>O: Verify issuer, audience, scope, user permission
    O->>STS: Subject token + workload authentication
    STS->>STS: Evaluate delegation policy
    STS-->>O: Short-lived token for Inventory
    O->>I: Request + exchanged token
    I->>I: Verify subject, actor, audience, and scope
    I-->>O: Result
    O-->>U: Response
~~~

OBO is a term used by some platforms; follow the specific authorization server's profile and contract. RFC 8693 defines OAuth 2.0 Token Exchange, though it does not automatically grant delegation rights to every client.

### 6.3. Jobs Running After the User Leaves the Session

This is the easiest case to misdesign. Suppose a user requests a report export, and the job is queued to run 30 minutes later. Never assume the initial user access token will still be valid or hold a refresh token indefinitely just so the job finishes.

Separate the **business request** from the **execution credential**:

- When creating the job, store `requested_by`/subject reference, tenant, target resource, action, business scope, timestamp, correlation ID, and approval status.
- Define policy on whether jobs may run after the user logs out.
- When the worker executes, authenticate using workload identity.
- An authorization service or domain policy checks whether the job grant is still valid, the tenant is still active, the user/approver still has sufficient rights per policy, and the action has not been canceled.
- Issue a short-lived service token or delegation token with the right audience/scope for that run.
- Audit both the requester and the executing workload.

If business rules require user permissions to remain valid at execution time, the worker must re-verify authorization. If business rules record an approval valid at submission time, store a bounded approval record with expiry/scope and let policy decide whether the job may proceed. Never use a long-lived bearer token as a substitute for that business decision.

### 6.4. Periodic Scheduled Jobs

Recurring jobs such as inventory synchronization, system report aggregation, or data cleanup are usually service-owned operations. Use workload identity with dedicated scopes. If operating per tenant, attach tenant context to the job and enforce tenant authorization in the domain/API; there is no need to borrow an admin user's token as a credential.

## 7. Designing Permissions for Service Tokens

Whether using client credentials or token exchange, tokens must have clear boundaries:

1. **Issuer:** accept only trusted authorization servers.
2. **Audience/resource:** only the target API receiving the token.
3. **Scope:** only actions needed for the job/request.
4. **Actor/client:** the exact authenticated workload.
5. **Tenant/resource context:** only data within permitted scope.
6. **Lifetime:** short enough for the request/job or bounded run.
7. **Sender constraint:** consider mTLS/DPoP when dictated by threat model.

For example, a token for Inventory might contain:

~~~json
{
  "iss": "https://auth.example.com",
  "sub": "inventory-sync-worker",
  "aud": ["inventory-api"],
  "scope": "inventory:read inventory:sync",
  "iat": 1893452400,
  "exp": 1893452700
}
~~~

The payload above illustrates a service identity. For delegation tokens, `sub` may be the user while `act` represents the service; never assume `sub` is always a user or always a workload. Follow the issuer's token profile. The resource server must verify signature/introspection, issuer, audience, timestamps, scope, and data permissions.

Never grant `aud=*`, `scope=admin`, or cross-all-tenant access just to simplify workers. If a job needs multiple APIs, prefer separate tokens per audience or separate exchanges per downstream service.

## 8. Securing Token Storage and Job Data

### 8.1. Do Not Put Tokens in Queues or Business Databases

Queues should carry minimal business metadata:

~~~json
{
  "job_id": "job-91c2",
  "job_type": "monthly-report",
  "requested_by": "user-ref-42",
  "tenant_id": "tenant-17",
  "resource_id": "report-scope-2026-11",
  "requested_action": "report:generate",
  "approval_ref": "approval-71a8",
  "correlation_id": "trace-a190"
}
~~~

Messages do not need `access_token`, `refresh_token`, `Authorization` headers, or client secrets. Workers use workload identity to obtain fresh tokens when needed. Subject/tenant fields must still be validated and bound to job records; never trust queue payloads solely because they arrive from an internal broker.

### 8.2. If Storing Delegated Credentials Is Unavoidable

Some products genuinely need to maintain connections to third-party services under user consent. That requires a dedicated design:

- Store credentials in a secret vault/encrypted token store separated from business data.
- Encrypt using keys managed via KMS/HSM; restrict access permissions per workload.
- Bind to user, client, tenant, provider, scope, and consent record.
- Use refresh token rotation/reuse detection if supported by the provider.
- Enforce idle/absolute expiry and re-consent mechanisms.
- Revoke when users disconnect, revoke consent, accounts lock, or incidents occur.
- Never share credentials across tenants/users.
- Audit reads, refreshes, revocations, and errors; never log raw tokens.
- Maintain deletion procedures for credentials and copies per retention policy.

This is a user-authorized delegated integration credential for a specific product feature, not a way to make user tokens the default identity for services.

## 9. Revocation, Logout, and Permission Changes

The design must specify what happens when:

| Event | Expected Behavior |
| --- | --- |
| User logout | Sessions/tokens revoked per policy; running jobs handled per published semantics. |
| User disabled | No new delegation tokens issued; jobs re-check policy and stop if no longer authorized. |
| User leaves tenant | Deny operations on that tenant; never rely on stale claims to bypass domain membership. |
| Consent revoked | Stop refreshes/delegated access for the affected provider/resource. |
| Job canceled | Workers check cancellation state before irreversible steps. |
| Service compromised | Revoke workload credentials, related tokens/grants, and investigate executed actions. |
| Scope narrowed | New tokens receive only remaining granted scopes; resource servers enforce new policy per design. |

Offline-verified JWTs can remain valid until `exp` unless a denylist, session/grant check, or other revocation mechanism exists. Opaque tokens via introspection can reflect `active=false`, though cache TTL and propagation must be accounted for. Hence, short-lived access tokens and re-checking policies at job execution time are essential controls.

## 10. Java/Spring Example: Worker Obtaining a Service Token

The example below is Spring-style pseudocode. The worker authenticates using externally configured workload identity/client authentication, obtains a short-lived access token, and calls the API with a dedicated scope.

~~~java
public class InventoryWorker {
    private final OAuthServiceTokenProvider tokenProvider;
    private final WebClient inventoryClient;
    private final JobAuthorizationService jobAuthorization;

    public Mono<Void> run(Job job) {
        return jobAuthorization.authorizeExecution(
                job.requestedBy(),
                job.tenantId(),
                job.requestedAction(),
                job.approvalRef())
            .flatMap(authorization -> tokenProvider
                .getToken("inventory-api", "inventory:sync"))
            .flatMap(token -> inventoryClient.post()
                .uri("/tenants/{tenantId}/sync", job.tenantId())
                .headers(headers -> headers.setBearerAuth(token.value()))
                .bodyValue(new SyncRequest(job.resourceId(), job.jobId()))
                .retrieve()
                .bodyToMono(Void.class));
    }
}
~~~

`OAuthServiceTokenProvider` must authenticate the workload with the authorization server using a supported mechanism (e.g., client credentials, `private_key_jwt`, mTLS, or federation), cache tokens keyed by client/audience/scope/binding context, and never log tokens. `JobAuthorizationService` represents domain policy: it validates the job, tenant, approval, and execution status. These are illustrative helpers, not built-in Spring APIs.

### 10.1. Example Calling Downstream via User Delegation

For synchronous requests currently serving a user, a service can exchange tokens after verifying the inbound token:

~~~java
public Mono<OrderInventory> getInventory(
        JwtAuthenticationToken authentication,
        String sku) {

    Jwt userJwt = authentication.getToken(); // Already validated by Resource Server

    return delegationTokenClient.exchange(
            userJwt.getTokenValue(),
            "inventory-api",
            "inventory:read")
        .flatMap(delegatedToken -> inventoryClient.get()
            .uri("/items/{sku}", sku)
            .headers(h -> h.setBearerAuth(delegatedToken.value()))
            .retrieve()
            .bodyToMono(OrderInventory.class));
}
~~~

This example assumes the STS supports token exchange/OBO and policy permits the actor. Validate audience/scope of the inbound user token, user permissions on the order, service client authentication, target audience, granted scope, and actor context. Never persist `userJwt.getTokenValue()` for future background jobs.

## 11. Migrating Away From Long-Lived User Tokens

Do not just delete tokens from the database and hope workers keep running. Migrate in verifiable stages:

### Step 1: Inventory Where Tokens Are Stored and Used

Search for access tokens/refresh tokens in:

- Databases, caches, object storage, configuration files, and secret vaults.
- Queues, retry topics, dead-letter queues, and event snapshots.
- Environment variables, container images, deployment manifests, and backups.
- Logs, traces, APM, crash dumps, and CI artifacts.
- Code paths using tokens in crons, scheduled tasks, workers, and service-to-service calls.

Never print raw token values in search outputs or tickets. Record locations, owners, token types, subject/client/tenant references, scopes, expirations, and consumers.

### Step 2: Classify Workflows

For each flow, determine:

- Is the work owned by the service or performed on behalf of a user?
- Is user consent required?
- Are user permissions needed at runtime or only approval at submission time?
- Does the job run synchronously or asynchronously?
- Which downstream audiences/scopes are required?
- What is the expected behavior if the user is disabled or the job is canceled?

### Step 3: Select the Identity Model

- Service-owned operation: workload identity/client credentials.
- Synchronous user delegation: short-lived token exchange/OBO.
- Delayed job: job authorization record + workload identity, or a delegated job grant with explicit TTL/consent/policy.
- Third-party user integration: secure delegated credential store, rotation/revocation, and re-consent.

### Step 4: Roll Out and Test in Parallel

Introduce the new identity model in staging/canary. Compare scopes, audiences, tenants, actors, latency, and business results. Never run two credentials in parallel without safeguarding against duplicate business mutations; use idempotency keys or read-only shadow mode where appropriate.

### Step 5: Decommission the Old Model

Once all consumers have migrated:

- Stop persisting new tokens under the old pattern.
- Revoke old refresh tokens/grants per policy.
- Purge token copies from queues, caches, databases, and backups per retention/incident policy.
- Handle logs/artifacts containing exposed tokens under security procedures.
- Revoke old client/service account permissions if no longer needed.
- Run negative tests proving old tokens cannot be reused.

### Step 6: Post-Migration Monitoring

Monitor `invalid_grant`, `invalid_client`, 401/403 errors, policy-rejected jobs, token exchange failures, and workload token issuance. Verify audits reflect accurate actors, subjects/tenants, and non-expanded scopes.

## 12. Test Matrix

| ID | Scenario | Check | Expected Result |
| --- | --- | --- | --- |
| UT-001 | User token used for synchronous request | Token has valid issuer/audience/scope | Request processed in verified user context. |
| UT-002 | Expired user token | Send expired token | Service rejects; does not use old token or refresh outside policy. |
| UT-003 | User logout | Revoke session/grant and try creating delegation token | No new delegation token issued per policy. |
| UT-004 | User disabled | Worker runs job for disabled user | Job blocked if policy requires active user. |
| UT-005 | Tenant membership revoked | Job uses old tenant | Domain authorization rejects. |
| UT-006 | Valid workload identity | Worker obtains service token | Token has exact workload identity, audience, and scope. |
| UT-007 | Wrong workload identity | Use another service's credentials | Authorization server rejects. |
| UT-008 | Service token with wrong audience | Token for Orders sent to Inventory | Inventory rejects. |
| UT-009 | Excessive scope | Worker requests `admin` scope | STS rejects or grants only policy-permitted subset. |
| UT-010 | Disallowed delegation actor | Service exchanges user token when actor lacks policy permission | STS rejects. |
| UT-011 | Proper token exchange | Valid subject token, permitted actor, valid target | Short-lived token has subject/actor context per profile. |
| UT-012 | Forwarding raw user token | Send token with different audience downstream | Downstream rejects; service must exchange per policy. |
| UT-013 | Queue message containing credentials | Inspect job/event schema | No access/refresh tokens or Authorization headers present. |
| UT-014 | Job runs after logout | Verify published policy | Job continues or aborts per job authorization, independent of retained user tokens. |
| UT-015 | Canceled job | Worker receives cancellation before data-write step | No irreversible steps executed after confirmed cancellation. |
| UT-016 | Refresh token reuse | Resubmit rotated refresh token | Rejected / reuse detection triggers per policy. |
| UT-017 | Consent revoked | Worker attempts delegated refresh | No new token issued; integration stops per policy. |
| UT-018 | Token leaked in logs | Scan logs/APM/traces/test artifacts | No raw tokens or credentials appear. |
| UT-019 | Wrong cache key | Same subject with different actor/tenant/audience | Never reuses token from another context. |
| UT-020 | JWT revocation propagation | Revoke grant then send old JWT | Behavior matches designed offline/denylist/session check mechanism. |
| UT-021 | Opaque introspection inactive | Token revoked | Resource server rejects once introspection returns inactive, accounting for cache TTL. |
| UT-022 | Worker scale-out | New replica starts | Obtains fresh workload identity/token per policy; does not read shared user token. |
| UT-023 | Audit attribution | Worker runs job on Alice's behalf | Audit records both requester/subject and actor/job identity. |
| UT-024 | Secret rotation | Workload credential rotated | New replica uses new credential; old credential rejected after revocation. |
| UT-025 | Job retry | Worker retries same job | Idempotency and authorization verified; no unintended duplicate actions. |
| UT-026 | Token provider unavailable | Authorization server temporarily unreachable | Fails per policy with bounded retries; never falls back to indefinite old user tokens. |

## 13. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using an admin token as a service credential | Overly broad permissions, inaccurate audit attribution | Provision dedicated workload identity and minimal scopes. |
| Keeping user refresh tokens in a database | Sustains user permissions beyond intended session | Switch to workload identity or bounded delegated grants with explicit TTL/consent. |
| Increasing access token TTL so workers skip refreshing | Expands replay window and revocation latency | Use short-lived access tokens and refresh under workload policy. |
| Using the same user token across multiple downstreams | Wrong audience and hard-to-trace actors | Exchange tokens per resource server. |
| Using client credentials for user-scoped actions without domain checks | Service can access data exceeding user permissions | Combine tenant/resource authorization or proper delegation. |
| Revoking tokens but forgetting queued jobs | Jobs may continue using stored credentials | Job authorization and cancellation state must be independent of tokens. |
| Storing tokens in queues/DLQs | Tokens are copied and persist long-term | Pass only job references; workers acquire tokens at runtime. |
| Auditing only subject | Cannot identify which service executed | Record subject, actor, workload, job ID, and correlation ID. |
| Caching tokens keyed only by user ID | Mixes up tenant, actor, scope, and audience | Key caches by full authorization context or avoid caching. |
| Revoking refresh tokens and assuming old JWTs immediately die | Offline resource servers may still accept until `exp` | Check access token revocation mechanisms and propagation separately. |

## 14. Checklist for Proper Design

- [ ] Clearly distinguish service-owned work from work performed on behalf of a user.
- [ ] Separate subject, actor, OAuth client, and workload identity.
- [ ] Never use user access tokens or refresh tokens as permanent service credentials.
- [ ] Use workload identity/client credentials for service-owned operations.
- [ ] Use short-lived token exchange/OBO for requests genuinely requiring user delegation.
- [ ] For asynchronous jobs, store job authorization/approval references instead of bearer tokens.
- [ ] Verify tenant, resource, scope, and permission state at execution time per policy.
- [ ] Bound audience, scope, TTL, and actor for each downstream service.
- [ ] Protect delegated credentials if the product truly requires storing them; enforce rotation, revocation, re-consent, and retention.
- [ ] Never put tokens in queues, logs, traces, business databases, or container images.
- [ ] Audit both requester/subject and actor/workload/job.
- [ ] Test logout, user disable, tenant change, consent revocation, replay, and token leakage.
- [ ] Maintain a migration plan, cleanup steps, and negative tests for old tokens.

## 15. Conclusion and References

Using user tokens indefinitely for services is a design flaw because it turns an individual user's permissions into a long-lived operational credential for a workload. Access tokens have audiences, scopes, and expirations; refresh tokens have client bindings, rotation, expirations, and revocation. Retaining them beyond their original context increases replay risk, preserves stale permissions after user state changes, and prevents audits from identifying the true actor.

Select identity according to the type of work: workload identity/client credentials for service operations; short-lived token exchange/OBO for requests acting on behalf of a user; dedicated job authorization for asynchronous tasks. That way, the user remains the requester or represented subject while the workload is authenticated and audited as the executing actor.

Relevant standards:

- **RFC 6749 — OAuth 2.0 Authorization Framework:** access tokens, refresh tokens, client authentication, and client credentials grant.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** bearer access token usage and token leakage risks.
- **RFC 7009 — OAuth 2.0 Token Revocation:** token revocation and limitations of revocation behavior.
- **RFC 7662 — OAuth 2.0 Token Introspection:** checking opaque token status.
- **RFC 8693 — OAuth 2.0 Token Exchange:** token exchange, subject, and actor in delegation.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** workload authentication via mTLS and token binding.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** recommendations for securing access tokens, refresh tokens, and authorization flows.
- **OpenID Connect Core:** ID tokens, sessions, and user authentication context.
