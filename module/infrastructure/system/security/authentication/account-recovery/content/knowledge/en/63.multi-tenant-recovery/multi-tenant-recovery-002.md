# Tenant isolation in account recovery

## 1. Why do recovery flows easily breach tenant boundaries?

In a multi-tenant system, each organization or workspace has its own data, administrative, and policy boundaries. Normal sign-in flows typically have an existing user session to establish context, whereas account recovery happens when the user is not signed in or has lost their authentication method. Therefore, if the design relies only on a `tenantId` field sent by the browser, the system can process the wrong organization from the very first step.

**Tenant isolation** in account recovery means ensuring a request only reads data, evaluates policies, issues permissions, and mutates state within the determined and authorized tenant scope. This boundary must be enforced across every component, not just at the UI or the initial endpoint.

For `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY`, isolation must cover recovery of passwords, MFA, passkeys, and authentication devices; while also protecting identity evidence, administrative decisions, one-time tokens, sessions, and anti-abuse controls.

### Opening example

Two tenants `tenant-red` and `tenant-blue` both have a profile using `user@example.test`. A user initiates recovery in `tenant-red`'s portal, but a query searches only by email and takes the first result. If the result belongs to `tenant-blue`, the recovery link can affect the wrong organization's account.

Even if the account lookup step is right, flaws can still appear later: tokens not bound to a tenant, workers losing context, caches using email-only keys, or a reviewer authorized in red approving a request belonging to blue.

## 2. Identify the identity model before setting boundaries

Not every multi-tenant system stores accounts the same way. The following entities must be distinguished:

| Entity | Meaning | Questions to clarify |
|---|---|---|
| Global identity | A shared subject across the platform | Does the password or authentication factor affect all tenants? |
| Tenant-owned account | An account owned within a specific tenant | Are credentials independent from other tenants? |
| Membership | Association of the subject with a tenant and permissions within it | Does restoring access modify membership? |
| Recovery request | A workflow with purpose, basis, and expiration | Which entity is it permitted to modify? |

### Tenant-independent account model

In this model, the red and blue accounts may share the same email but have separate credentials, policies, and lifecycles. A recovery operation for red must not change the MFA or password of blue.

### Global identity, multiple memberships model

In this model, changing a global identity's password can affect sign-in across multiple tenants. A global operation cannot be turned into a local operation merely by adding `tenantId` to the URL.

An administrator of red should not automatically have permission to reset a user's global credential and thereby indirectly affect blue. The system needs a global recovery flow with corresponding authority and policy, or a truly local action limited strictly to red's membership.

Decision scope must reflect actual impact. If the credential is global, recovery must not be described as changing only one tenant. At the same time, a global workflow must not automatically restore revoked memberships or roles inside tenants.

## 3. Invariants to maintain end to end

In the tenant-owned account model, an illustrative set of invariants is:

```text
request.tenantId == account.tenantId
challenge.tenantId == request.tenantId
grant.tenantId == request.tenantId
approval.tenantId == request.tenantId
evidence.tenantId == request.tenantId
operation.tenantId == request.tenantId
```

Comparisons must accompany the request identifier, account, and purpose. Being in the same tenant does not mean every request or every account in the tenant shares recovery authority.

Other invariants include:

- An administrator acts only on the tenant and actions for which they have authority.
- A token for one tenant cannot be exchanged for permissions in another tenant.
- Policies, templates, and notification destinations are fetched from the authoritative configuration of the active scope.
- Missing tenant or conflicting context must never turn into a system-wide query.
- A background job must never inherit tenant context from a previous job.
- Outputs such as logs, evidence, notifications, and exports must not leak data from other tenants.

If global flows or authorized cross-tenant workflows exist, that scope must be modeled explicitly. Never use a default tenant or check-bypass permission as an implicit exception for hard-to-classify operations.

## 4. Resolving a tenant is not authenticating the requester

A public request may identify a tenant via a registered domain, organization portal path, or organization code. This is a routing step to the right context; it does not prove the sender is a member or account owner.

The system should map external inputs into a canonical tenant identifier via controlled configuration. Do not directly trust a header, domain, or query value merely because it is well-formed.

For example:

```text
Routing info sent by client
    → match against accepted tenant configuration
    → build canonical tenant context
    → look up account and apply policy within that scope
    → perform identity verification per recovery flow
```

For authenticated endpoints, the selected tenant must also align with the caller's permissions or an issued operation grant. A user with memberships in multiple tenants must not automatically use one tenant's permissions in another.

For unauthenticated recovery-initiation endpoints, the system may allow submitting requests within the resolved tenant under public policy. That does not grant permission to read profiles, discover memberships in other tenants, or change authentication factors before completing required conditions.

If tenant sources from the URL, session, and token conflict, do not silently prioritize one source differently across endpoints. A clear contract is needed for the authoritative source and how mismatches are rejected.

## 5. Account lookup and protecting user identity

A dangerous query in the local account model is:

```sql
SELECT account_id
FROM account
WHERE normalized_email = :normalized_email;
```

If emails are not globally unique, the query may return multiple accounts. Even if emails are enforced globally unique, finding an account still does not prove authority to perform a tenant-scoped action.

In the local model, the query needs the appropriate scope:

```sql
SELECT account_id, tenant_id, status
FROM account
WHERE tenant_id = :trusted_tenant_id
  AND normalized_email = :normalized_email;
```

`:trusted_tenant_id` is the canonical tenant resolved by the backend for the operation. It is not a parameter the client is allowed to swap to broaden the query after obtaining recovery authority for another tenant.

Email normalization must follow the system's identity rules. Do not automatically infer two accounts are the same merely because email strings look similar or share the same display name.

Public responses should avoid revealing which tenant an account exists in, whether it has memberships in other organizations, or what MFA type it uses. An appropriate acknowledgment message can be used even when no account is found, though processing paths, rate limits, and notifications must also be designed to reduce unintended inference.

Do not send the list of tenants an email belongs to to an unverified person just so they can pick where to recover. If portal discovery assistance is needed, it must be a dedicated flow with its own disclosure policy.

## 6. Binding challenges, tokens, and recovery grants

A local recovery grant record may contain:

```text
grantId
tenantId
accountId
recoveryRequestId
requestVersion
purpose
allowedAction
issuedAt
expiresAt
consumedAt
revokedAt
```

The token handed to the user may be an opaque value referencing a server-side record or carry integrity-protected data by design. Either way, the token-redemption path must verify the exact tenant, account, request, purpose, and current state.

A token with a valid signature is insufficient if the handler allows it to be used at another tenant's endpoint. Token integrity does not replace action scope verification.

For example, a link initiated in red whose path is altered to blue must be rejected if the token still represents red's grant. The backend must not look up the token globally and then take the tenant from the URL to modify a different account sharing the same email.

### One-time use within the right scope

At the final operation, grant consumption and authentication factor mutation must be coordinated by an appropriate consistency mechanism. An illustrative conditional update:

```sql
UPDATE recovery_grant
SET consumed_at = :decision_time,
    consumed_by_operation_id = :operation_id
WHERE grant_id = :grant_id
  AND tenant_id = :trusted_tenant_id
  AND account_id = :account_id
  AND recovery_request_id = :request_id
  AND purpose = :expected_purpose
  AND consumed_at IS NULL
  AND revoked_at IS NULL
  AND expires_at > :decision_time;
```

Parameters must be bound from the verified grant and request, not taken independently from the client. The SQL only illustrates conditions on the grant; password or MFA updates must also affect the exact account in the exact tenant and be coordinated atomically or via an appropriate protocol.

If the update fails, do not proceed with credential changes based on a stale check result. Retries must look up the operation within the bound scope, without issuing a new grant or switching to another tenant.

## 7. Isolation in data models and storage

Every tenant-scoped resource must be explicitly modeled: account, request, evidence, decision, challenge, grant, operation, and related logs.

With a shared database, one measure is using keys or relational constraints that include the tenant. For example, the relationship from request to account should ensure the `(tenant_id, account_id)` pair references the exact account in that tenant, rather than only checking `account_id` in another table.

This helps catch cross-scope assignment bugs, though it does not replace application-layer authorization checks. Someone permitted to read all rows can still query the wrong data if the call path is not constrained.

Separated-schema or separated-database models add operational boundaries but still require selecting the right connection target. Having a separate database per tenant does not help if the router picks the wrong database or a service account is used arbitrarily across all databases.

If row-level filtering policies or connection contexts are used to aid isolation, the context lifecycle must be managed properly. Reused connections must not carry the previous request's tenant into the next request. Special read paths, background jobs, and admin tools must also be included in the design, not just standard APIs.

Evidence files and exports must be protected similarly. A filename prefix containing the tenant is only organization; read permissions must still verify the tenant and caller. Temporary URLs must be issued with the proper scope and never appear in logs or notifications of another tenant.

## 8. Strongly typed APIs, repositories, and context

Internal interfaces can require the tenant as a mandatory part of operations, rather than allowing an optional parameter and falling back to a global query when missing.

Java illustration:

```java
record TenantId(String value) {
}

record RecoveryRequestId(String value) {
}

record ScopedRecoveryRequestId(
        TenantId tenantId,
        RecoveryRequestId requestId) {
}

interface RecoveryRequestRepository {
    RecoveryRequest load(ScopedRecoveryRequestId id);
}
```

`RecoveryRequest` in the example is an application-defined domain type. Wrapper types help express scope in calls; they do not automatically validate the inner string or grant permissions to the caller.

The tenant must still come from a proper resolution and verification step. Wrapping a client-sent value in `TenantId` does not make it trusted context.

Local APIs should be clearly separated from global administrative APIs. A global function requiring special authority should not be used as a fallback when a local query returns no results.

## 9. Caches, abuse limits, and transient state

Tenant boundaries are easily lost outside the primary database. Keys like `recovery:user@example.test` or `request:123` can mix data if identifiers are unique only within each tenant.

Illustrative cache keys must carry appropriate scope:

```text
recovery-request:{tenantId}:{requestId}:{requestVersion}
recovery-policy:{tenantId}:{policyVersion}
recovery-challenge:{tenantId}:{challengeId}
```

Do not put raw tokens into keys that may be logged or observed outside the scope. Key naming conventions also do not replace cache access controls.

Abuse limits must consider multiple dimensions: tenant, account within tenant, request origin, action type, and platform-wide level. Limiting solely by tenant may allow distributed abuse across multiple tenants; limiting solely by global email may allow one tenant to disrupt recovery for another tenant.

Shared limits must be designed deliberately for anti-abuse goals without accidentally mixing profiles or exposing memberships. A malicious request in blue should not automatically lock sign-in for red's account merely because they share the same email string, unless there is a genuine global identity protection policy matching the system model.

## 10. Queues, workers, and callbacks

Background tasks have no browser session from which to infer the tenant. Jobs need explicit scope references and must be created by an authoritative source.

An illustrative payload:

```text
jobId
operationId
tenantId
recoveryRequestId
requestVersion
expectedAction
```

The worker verifies the validity of the job source, reads the request in the exact tenant, and cross-checks attributes before executing. The presence of `tenantId` in JSON is not proof of a trusted payload.

If the request has been canceled, changed version, or the tenant no longer permits that operation, an old job must not proceed based on a previously saved state snapshot. Retries must preserve the granted operation scope and not automatically look for a similar account in another tenant when the resource no longer exists.

Multi-tenant workers must initialize and clear context per job. Do not rely on global variables or leftover thread context. Even if a framework provides context propagation, ensure it crosses asynchronous boundaries properly and is cleared upon completion.

Callbacks from verification providers must be bound to the previously created verification session and request. Do not accept a result solely because its self-reported email and tenant match. Callback origin, integrity, and redelivery must all be handled according to the integration contract.

## 11. Tenant policies, notifications, and recovery links

Each tenant may have rules for backup factor types, lifetimes, approver counts, or notification channels. Configuration must be looked up using the canonical tenant and appropriate policy version.

Do not grab another tenant's default configuration when configuration is missing and proceed to issue grants. A platform-wide default, if one exists, must be explicitly defined and must not weaken the tenant's mandatory requirements.

For recovery emails or notifications:

- Content must reference the right organization and request, without exposing another tenant's data.
- Recipient addresses must originate from verified data or policy-compliant channel-change workflows.
- Link domains and redirect targets must come from controlled configuration.
- Do not build security links from a host header or arbitrary target URL that the sender can manipulate.
- Tokens in links still require scope verification on the backend, even if the UI displays the right tenant logo.

Branding helps users recognize context, but it is not a security boundary. A page bearing red's logo can still mistakenly call blue's API if the backend does not enforce scope binding.

## 12. Administrators, support staff, and platform-wide permissions

Administrative permissions must specify the tenant and action type. A person can administer red and only be a regular member in blue; the system must not merge those roles into global administrative power.

At approval or execution time, check:

```text
actor has the required role in the target scope
AND actor may perform the requested recovery action
AND approval references the same request and version
AND separation-of-duty conditions are satisfied
AND current account and risk state permit the action
```

Platform-wide support authority, if needed, must be a distinct authority type with appropriate scope, purpose, expiration, and logging. Never provide a tenant-bypass path merely because an internal API is named "support."

Global operations on shared identities must be separated from tenant administrative permissions. For example, a red administrator may disable a user's membership in red within their authority, but does not thereby gain permission to change global passkeys or restore permissions in blue.

After recovery, do not automatically re-grant lost tenant roles merely because a backup or prior profile recorded the user holding that role. Successful sign-in and resource authorization are two separate decisions.

## 13. Evidence, logs, and per-tenant observability

Verification evidence must link to the exact tenant, request, and version. If a verification provider is shared, returned results must still attach to the verification session created for that scope—not look up profiles globally by email and update all matching requests.

Logs should clearly record the affected tenant, account subject, actor, operation, and action type. Shared service accounts must not erase information about the original scope or the approver.

Read access to logs and dashboards must also be isolated. A red administrator may need to view recovery progress in red, but must not see blue's emails, evidence, or decisions just because observability tools are shared.

Do not log OTPs, raw tokens, recovery codes, or session secrets for tracing. Use stable identifiers and appropriate result codes. Rejections due to scope mismatches can be useful monitoring signals, but details of another tenant's resources should not be returned to the caller.

A platform-wide analytics job may have separate authority to aggregate data. Its output must still suit the recipient; do not place identifying data from another tenant into a local report merely because the analytics process holds broad read access.

## 14. End-to-end walkthrough of an MFA recovery flow

Suppose red and blue have independent accounts using the same contact email. The user wants to re-enroll MFA for red:

1. The red portal is resolved to `tenant-red` from controlled configuration.
2. The backend looks up the account by tenant and identifier in the local model.
3. The request, challenge, and verification result all link to the red account.
4. An authorized reviewer in red inspects the exact evidence set and request version.
5. A grant permitting only re-enrollment of the red account's MFA is issued with an appropriate lifetime.
6. The notification job carries the red request reference, and the worker re-verifies source state.
7. Upon token redemption, the backend checks tenant, account, purpose, expiration, and one-time use.
8. The final operation modifies red's exact MFA, applies the corresponding session policy, and records the result.

If the path is changed to blue at step 7, the operation must be rejected due to scope mismatch. Do not look up a blue account with the same email to "help proceed."

If the user also needs to recover blue, that is a separate request with blue's basis and policy. In a global identity model, the flow must be redesigned with global scope from the start, rather than copying the local example above and ignoring impacts on other tenants.

## 15. Design scenarios to clarify

The following scenarios describe expected behavior, not reports of executed system tests:

| Scenario | Appropriate behavior |
|---|---|
| Same email appears in two independent tenant accounts | Look up and process by exact tenant, do not pick the first global match |
| Red token sent to blue endpoint | Reject due to scope mismatch |
| Reviewer authorized only in red | Cannot approve blue requests or global credential operations outside authority |
| Worker processes red then receives blue job | Initialize fresh context, do not use data or connections carrying the old scope |
| Missing tenant in local query or job | Do not fall back to an unscoped operation |
| Cache has identical request IDs across two tenants | Cache keys and objects preserve scope, never returning cross-tenant data |
| Callback reports right email but wrong verification session | Do not attach result to a different request |
| User alters host or redirect in request | Do not generate recovery links to arbitrary targets |
| One tenant experiences recovery channel abuse | Apply appropriate limits without accidentally mixing identities or permissions of other tenants |
| Platform-wide shared credential | Reflect actual impact and use a global flow with corresponding authority |
| User recovers login after membership revocation | Do not automatically re-grant lost tenant permissions |

Core bugs usually begin with treating `tenantId` as a UI label, treating email as a global identity key across all models, or checking the tenant only at the first endpoint. Boundaries must be carried through and re-verified wherever data is read, permissions are issued, and changes are executed.

Effective tenant isolation requires an explicit identity model, mandatory scoping on resources, and consistent verification across components. When recovering passwords, MFA, or passkeys, the system must know exactly which grant is being issued, which account is affected, and whether that impact is local or global before allowing execution.
