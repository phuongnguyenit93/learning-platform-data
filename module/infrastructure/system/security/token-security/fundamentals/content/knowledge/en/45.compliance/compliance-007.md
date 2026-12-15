# Deleting Users and Revoking Tokens

## 1. Why Must User Deletion Include Token Handling?

When a user requests account deletion or an organization decides to terminate an account, deleting the user record from the database is not enough to end access. The user may still hold access tokens, refresh tokens, session cookies, or tokens already issued to another application. Some Resource Servers may continue accepting old JWTs because the signatures remain valid and `exp` has not yet elapsed.

The **Delete user and token** workflow must simultaneously fulfill two goals: terminate authentication/authorization capabilities within the deletion scope and process personal data under valid retention policies. All credentials and sessions associated with the user must be identified, revoked or invalidated, state must propagate across services, and only then should data be deleted or anonymized per regulations.

In OAuth 2.0/OIDC systems, different data types have distinct lifecycles:

| Component | Role | Handling on User Deletion |
| --- | --- | --- |
| User identity/account | Identity and account status | Block login immediately, then delete or anonymize per policy and retention obligations. |
| Access token | API access credential | Revoke or make Resource Servers reject; handling differs between JWTs and opaque tokens. |
| Refresh token | Credential to obtain new access tokens | Revoke token and related token family; block refreshing after deletion time. |
| Authorization grant/consent | Permissions granted by user to client | Revoke grants/consents within the affected account or client scope. |
| Login session/cookie | Maintains login session | Destroy server-side sessions and expire cookies/session handles if managed by the system. |
| ID token | Carries authentication assertions for OIDC clients | Never use as an access token; end sessions and handle data/claims per OIDC and client contracts. |
| Membership/role | User relationship to tenants and permissions | Delete or disable membership within the exact scope; preserve access in other tenants if the request targets only one tenant. |

This lesson focuses on the trust model and secure token lifecycle: issuance, storage, revocation, status verification, refresh, logout, and preventing token reuse after account deletion.

## 2. Distinguishing Account Deletion, Disablement, and Anonymization

Three actions are frequently conflated but serve different purposes:

- **Disable / deactivate:** prevents the user from signing in or performing new actions. Account data may remain stored for request processing, investigation, or recovery per policy.
- **Delete / erase:** removes personal data within the requested scope when no valid retention basis remains. Deletion may proceed in multiple stages across multiple systems.
- **Anonymize / pseudonymize:** anonymization must render data incapable of identifying an individual by reasonable means; pseudonymization only replaces direct identifiers while identity remains recoverable with auxiliary info, meaning data can still be personal data.

In practice, the first step is typically **locking the account and revoking credentials immediately**, followed by data processing under the deletion workflow. Do not wait for batch data deletion to finish before blocking logins. Conversely, never declare deletion complete simply because an account was flagged `DELETED` in a single table.

Deletion requests may be subject to exceptions under applicable law—such as retention obligations, legal requirements, establishment/defense of claims, or dispute handling. Therefore, engineering teams must obtain decisions on which data to delete, which data to retain, retention bases, and retention durations from authorized functions. Never assume every piece of data must be deleted immediately or that every audit record may be kept indefinitely.

## 3. Identifying the Exact Scope of User Deletion

A single person may hold multiple identities or belong to multiple tenants. Before acting, clarify whether the request is:

1. Global deletion of the entire account and all related relationships/sessions.
2. Deletion of membership in one tenant while preserving identity and access in other tenants.
3. Deletion of a specific login link or a specific client grant.
4. Logout or revocation of only one session/device.

Never use `sub` alone to mistakenly delete data across all tenants if a request targets only one membership. Conversely, for a global deletion request, deleting a single membership is insufficient to terminate access via other tenants.

A deletion scope should explicitly record:

| Attribute | Example | Purpose |
| --- | --- | --- |
| Subject reference | `user-42` | Verified internal user identifier. |
| Scope | `global` or `tenant-A` | Defines the deletion boundary. |
| Request reference | `deletion-2026-0184` | Tracks the workflow without putting PII into metrics. |
| Effective time | Access-block timestamp | Defines when tokens/sessions must start being rejected. |
| Legal hold/retention decision | `retain-minimal-audit-until-date` | Specifies what data is kept and why. |
| Completion criteria | Credentials revoked, data stores processed, processors notified | Defines conditions required to mark completion. |

Requests must be verified through an appropriate process so attackers cannot impersonate an account owner to delete someone else's account. However, verification must never ask the user to send passwords, access tokens, or refresh tokens via email or chat.

## 4. Revoking Credentials Before Deleting Data

The workflow should include a synchronous—or immediately effective—access-blocking step at a central control point. A `DELETION_PENDING`/`DISABLED` status and an incremented security version can ensure subsequent checks recognize the account is locked.

High-level flow:

```mermaid
sequenceDiagram
    participant U as User / Privacy Request
    participant D as Deletion Orchestrator
    participant IAM as Identity & Authorization Store
    participant AS as Authorization Server
    participant RS as Resource Servers
    participant P as Data Processors / Other Stores
    U->>D: Account deletion request
    D->>D: Verify request and scope
    D->>IAM: Mark disabled, increment security version
    IAM-->>D: Commit access-blocking state
    D->>AS: Revoke refresh tokens, grants, and sessions
    AS-->>D: Revocation outcome
    D->>RS: Emit account/token invalidated event
    RS-->>D: Acknowledge processing or retry status
    D->>P: Delete/anonymize data per retention decision
    P-->>D: Per-system processing result
    D->>D: Reconcile and write minimal audit
```

Subsequent steps can run asynchronously once the account is locked. Use a transactional outbox or equivalent mechanism so a committed user lock never loses its revocation events. Consumers must be idempotent to handle duplicate events and have retries/dead-letter queues for transient failures.

The critical point is defining the exact moment **access is blocked**. Never let the system report a user as deleted while the refresh endpoint or Resource Servers still issue or accept old tokens.

## 5. Handling JWT and Opaque Access Tokens

### 5.1. JWT Access Tokens

Resource Servers often verify JWTs locally using public keys. Without additional state checks, already-issued JWTs can continue to be accepted until `exp`, even after the user is deleted. A valid signature only proves the issuer signed the token and its contents were unaltered; it does not prove the user is still active.

Common revocation strategies include:

- **Short-lived access tokens:** set short TTLs to bound the window where old tokens remain usable. This is a time limit, not immediate revocation.
- **Denylist by `jti`:** Resource Servers look up specific token statuses. Entries must be retained until tokens expire, and status must propagate quickly enough.
- **Subject/account version:** tokens carry the security version at issuance; verifiers compare against the current version or receive cache invalidations when accounts are deleted.
- **Introspection or authorization state lookup:** check online status for sensitive endpoints or when rapid revocation is required.
- **Event-driven invalidation:** emit account-disabled/token-revoked events to gateways and Resource Servers; requires retries, ordering, and consumer acknowledgements.

Do not rotate system-wide signing keys merely to delete one user. Changing signing keys impacts every token signed by the old key and is generally not a per-user revocation mechanism.

### 5.2. Opaque Access Tokens

Resource Servers typically validate opaque tokens via introspection or a trusted state store. Upon user deletion, the Authorization Server marks tokens inactive; Resource Servers reject them once subsequent introspection returns `active=false`.

If introspection responses are cached, cache TTL creates a lag window. For example, caching `active=true` for 2 minutes can allow a revoked token to remain accepted for nearly 2 minutes without invalidation. For sensitive operations, use shorter TTLs or active event-based cache eviction.

### 5.3. Comparing Options

| Mechanism | Advantages | Limitations to Know |
| --- | --- | --- |
| Short-lived JWT | Low dependency on online state lookups | Old tokens remain usable until `exp`. |
| JWT + `jti` denylist | Revokes specific tokens | Requires distributed lookup/cache and proper denylist retention. |
| JWT + account version | Can block all account tokens within scope | Verifiers need current state or reliable invalidation. |
| Opaque + introspection | Issuer can centrally return active/inactive | Depends on network, availability, and introspection cache policy. |
| Event invalidation | Reduces per-request lookups | Lag window before events reach consumers; propagation must be measured. |

Short-lived access tokens, refresh token revocation, account versions, and event invalidation can be combined. Selection must align with revocation SLAs and API sensitivity.

## 6. Revoking Refresh Tokens, Token Families, and Grants

Refresh tokens can mint new access tokens, making them priority credentials during user deletion. Blocking only the current access token while leaving refresh tokens active lets clients obtain fresh tokens.

The workflow must:

1. Reject all refresh requests belonging to the locked user or deletion scope.
2. Revoke active refresh tokens and their entire token families under rotation models.
3. Revoke authorization grants/consents or client-user links per policy.
4. Handle refresh token reuse detection if a rotated token is re-presented.
5. Record revocation outcomes using internal identifiers; never log raw tokens.

RFC 7009 defines the OAuth 2.0 Token Revocation Endpoint. When a client submits a token for revocation, the Authorization Server processes it and responds per the spec; clients should not infer from the response whether the original token existed. After revoking refresh tokens, handle already-issued access tokens per issuer and Resource Server policy; never assume refresh token revocation automatically invalidates all JWT access tokens immediately.

If the system uses refresh token rotation, store token family relationships so the entire chain can be invalidated. When reuse is detected, revoke the family and evaluate related sessions/accounts. During user deletion, revocation scope is typically broader than a single rotation: every family, client grant, and session within the deletion scope must be processed.

## 7. Logout, Sessions, and OIDC

User deletion must also terminate existing login sessions. Clearing a cookie in one browser does not end other sessions or tokens issued to mobile apps, services, or other devices.

Verify that:

- Server-side sessions and session handles are invalidated.
- Login cookies or session cookies are expired with matching domain/path if still managed by the system.
- Related refresh token families and grants are revoked.
- OIDC RPs/clients receive logout signals if the system implements RP-Initiated Logout, Front-Channel Logout, or Back-Channel Logout.
- Resource Servers receive invalidation or check account status before permitting sensitive requests.

ID tokens carry authentication assertions for OIDC clients; they are not access tokens for calling Resource Servers. Nevertheless, ID token claims may contain personal data retained by clients under contract. Deletion workflows must define data handling obligations at clients/Relying Parties and relevant processors, not solely revoke API access tokens.

## 8. Deleting Data Across Systems and Retention Policies

Once access is blocked and token revocation starts, the orchestrator must inventory data stores and processors holding data within the user's scope:

| Data Category | Actions Typically Considered |
| --- | --- |
| Identity/profile database | Delete PII or replace with unlinkable identifiers where permitted. |
| Membership/role/tenant mapping | Delete memberships in scope; preserve other relationships if deletion is not global. |
| Session/refresh token store | Delete or mark revoked; keep minimal state to block reuse for the required period. |
| Consent/authorization grants | Revoke or delete per policy and legal requirements. |
| Application databases | Delete, anonymize, or retain transactional data per retention basis. |
| Search indexes/caches | Delete documents/caches or mark invalid; verify propagation. |
| Analytics/data warehouses | Delete or anonymize per linkability and retention schedule. |
| Logs/security audits | Minimize personal data; retain minimal required elements with clear basis and duration. |
| Backups/archives | Apply expiration schedules, crypto-erasure, or restore workflows reapplying deletion tombstones. |
| Third-party processors | Send deletion/anonymization requests per contract and track confirmation. |

### Minimal Audit Records

Evidence proving the request was processed may need to be kept, yet retaining the full user profile to prove deletion is improper. Audit records should be limited to necessary fields such as request reference, processing scope, timestamps, per-system statuses, policy/retention decisions, and executing actor/service.

If an audit must correlate to a user, consider a protected pseudonymous reference with restricted access and a defined retention period. Pseudonymization is not anonymization. Never store access tokens, refresh tokens, authorization codes, passwords, or private keys in audits.

### Backups and Recovery Data

Deleting a record from the primary database does not necessarily remove it from backups. Backups follow retention schedules and may not support per-record edits. One control stores minimal deletion tombstones, then reapplies active deletion requests upon backup restore before exposing the system to traffic. Tombstones must also have expiration dates and retention bases rather than becoming a second PII store.

## 9. Distinguishing Global Deletion from Tenant Membership Deletion

In multi-tenant systems, a user may belong to tenants A and B. If a request only removes them from tenant A, revoke tenant A tokens/context and remove membership A; tenant B tokens are affected only if global policy requires it. If the request deletes the entire user, process all tenant memberships, sessions, and grants.

Example tenant-bound token:

```json
{
  "iss": "https://auth.example.test",
  "sub": "user-42",
  "aud": "https://orders.api.example.test",
  "tenant_id": "tenant-A",
  "membership_version": 18,
  "scope": "orders.read",
  "exp": 1900000300
}
```

`tenant_id` and `membership_version` in this example are application-convention claims. When membership A is deleted, increment the version or mark the `(user-42, tenant-A)` relationship inactive so old tokens are rejected by verifiers. Never take `tenant_id` from the request body as the basis for determining deletion scope.

## 10. Testing After User Deletion

Tests must prove old credentials cannot continue creating sessions or calling APIs beyond revocation SLAs. Run tests across all critical token types and clients.

| Scenario | Expected Result |
| --- | --- |
| User locked as deletion starts | New logins are rejected. |
| Old refresh token submitted after user lock | Refresh endpoint rejects and issues no new tokens. |
| Refresh token family revoked | All tokens in the family are rejected per policy. |
| Opaque access token revoked | Introspection returns inactive; Resource Server rejects. |
| Unexpired JWT access token after account version changes | Verifier rejects via version/denylist/event state, or token expires within committed bounds. |
| JWT access token with local signature-only verifier | Tests verify revocation latency bounds; never claim instant revocation without status checks. |
| Old session cookie reused | Server-side session is no longer valid. |
| Globally deleted user holding another tenant membership | Cannot access the other tenant after global deletion scope executes. |
| User deleted only from tenant A | Tenant A tokens/membership rejected; tenant B operates per active policy. |
| Duplicate or out-of-order invalidation events | Idempotent consumer; versions never roll backward. |
| A data processor times out | Workflow remains pending, retries, and does not report early completion. |
| Backup restored | Deletion tombstones/policies reapplied before serving traffic. |
| Audit log inspected | Contains no tokens/secrets/PII beyond approved retention scope. |

### Pseudocode Integration Test Example

```java
@Test
void deletedUserCannotRefreshOrAccessProtectedApi() {
    TestUser user = fixtures.createUserWithTenant("tenant-A");
    TokenPair tokens = oauthClient.obtainTokens(user);

    deletionService.requestGlobalDeletion(user.id());
    deletionService.awaitAccessBlock(user.id());

    OAuthError refreshError = oauthClient.refreshAndCaptureError(
        tokens.refreshToken());
    assertEquals("invalid_grant", refreshError.code());

    ApiResponse response = resourceApi.getWithBearer(tokens.accessToken());
    assertTrue(response.isUnauthorizedOrForbidden());
}
```

This is pseudocode; helpers depend on the test harness. Tests must verify `awaitAccessBlock` based on real system state and defined SLAs rather than sleeping arbitrarily. If a JWT architecture uses only short TTLs without revocation lookups, assertions must accurately reflect the approved acceptance window for old tokens.

## 11. Monitoring Deletion Workflows and Alerting

User deletion workflows can span multiple services and take longer than locking an account. Monitor overall progress without putting user or token identifiers into metric labels.

Illustrative metrics:

| Metric | Meaning |
| --- | --- |
| `account_deletion_requests_total` | Count of deletion requests by outcome and request class. |
| `account_deletion_duration_seconds` | Time from request acceptance to completion per workflow definition. |
| `account_access_block_latency_seconds` | Time from verified request until account is blocked at access points. |
| `token_revocation_operations_total` | Count of revocation operations by token kind and outcome. |
| `token_revocation_propagation_seconds` | Time from revocation commit until consumers confirm invalidation. |
| `deletion_processor_failures_total` | Failure count at data stores/processors by service group. |
| `deletion_pending_items` | Count of items still pending or retrying. |

Labels should be bounded enums such as `token_kind`, `outcome`, `processor_class`, and `scope_class`. Never use email, username, subject, tenant ID, deletion request ID, or raw `jti` as labels. When a specific request must be investigated, use access-controlled logs with protected request references.

Alert when access block latency exceeds SLA, refresh tokens are still accepted after user lock, revocation events stall, processor retries exceed limits, or workflows stay pending past deadlines. Completion reports must rely on checklists and per-system confirmations, not solely on the orchestrator having emitted an event.

## 12. Common Implementation Mistakes

1. **Deleting the user row before locking sessions:** relational links are lost, preventing the system from finding tokens/sessions to revoke.
2. **Revoking only refresh tokens:** issued access tokens remain usable until `exp` if Resource Servers do not check state.
3. **Assuming JWTs self-invalidate on user deletion:** JWTs do not automatically know an account was deleted.
4. **Clearing cookies on only one device:** other sessions, mobile tokens, or refresh tokens remain active.
5. **Not revoking grants/consents:** clients may still obtain tokens under an active authorization grant.
6. **Performing global deletion on a tenant-scoped request:** destroys permissions or data in out-of-scope tenants.
7. **Retaining PII indefinitely in audits:** adds risk and can conflict with retention policies.
8. **Deleting logs/backups without planning:** loses required evidence or resurrects deleted data after restores.
9. **Ignoring event failures:** some Resource Servers never receive invalidations while the workflow reports complete.
10. **Logging tokens for debugging:** turns logs, traces, or tickets into stores of reusable credentials.

## 13. Implementation Checklist

- [ ] Verify requests and explicitly distinguish global deletion, tenant membership deletion, and session revocation.
- [ ] Lock logins and block new token issuance before deleting data.
- [ ] Revoke related refresh token families, grants/consents, and sessions.
- [ ] Maintain access token revocation strategies for JWTs and opaque tokens with clear propagation SLAs.
- [ ] Resource Servers reject old tokens after the committed revocation deadline.
- [ ] Events/outbox, retries, idempotency, and reconciliation ensure every consumer receives changes.
- [ ] Delete/anonymize data across each store and processor under retention/legal-hold decisions.
- [ ] Backup restores reapply active deletion tombstones.
- [ ] Audits store minimal data, contain no tokens/secrets, and have valid retention limits.
- [ ] Test all sessions, refreshes, JWTs, opaque tokens, multi-tenancy, and data processor failures.
- [ ] Mark complete only after completion criteria are verified.

**Core Takeaway:** User deletion must begin by blocking access and handling every credential capable of creating or maintaining a session. Refresh tokens, access tokens, sessions, and grants must be revoked via their respective mechanisms; unexpired JWTs do not automatically become invalid simply because a user record is deleted. Data is then deleted or anonymized within the defined scope, retention period, and legal obligations, backed by minimal and secure completion evidence.

## References

- IETF, **RFC 7009 — OAuth 2.0 Token Revocation**: revoking access tokens and refresh tokens. <https://www.rfc-editor.org/rfc/rfc7009>
- IETF, **RFC 6749 — The OAuth 2.0 Authorization Framework**: access tokens, refresh tokens, authorization grants, and token endpoint. <https://www.rfc-editor.org/rfc/rfc6749>
- IETF, **RFC 7662 — OAuth 2.0 Token Introspection**: checking token status at Resource Servers. <https://www.rfc-editor.org/rfc/rfc7662>
- IETF, **RFC 7519 — JSON Web Token (JWT)**: JWT structure and registered claims. <https://www.rfc-editor.org/rfc/rfc7519>
- IETF, **RFC 9700 — Best Current Practice for OAuth 2.0 Security**: current best practices for OAuth 2.0 security. <https://www.rfc-editor.org/rfc/rfc9700>
- European Union, **Regulation (EU) 2016/679 (General Data Protection Regulation), Article 17**: right to erasure and exceptions. <https://eur-lex.europa.eu/eli/reg/2016/679/oj>
