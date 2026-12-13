# Partner identity — Partner identity in business integrations

## 1. Objectives and scope

In the **Partner Integrations** chapter, partner identity is how the system identifies which partner is actually behind a request and binds that identity to the permitted business scope. Partners may be shipping carriers, payment gateways, resellers, or store management software connecting via API.

This lesson belongs to the `SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY` module, focusing on protecting business rules against requests with valid authentication credentials that use the wrong permissions, the wrong object, or the wrong state. Identity must flow from the authentication layer through to business decisions, transactions, and audit, helping prevent approval bypasses, unauthorized price modifications, and duplicate side effects.

After this lesson, you should be able to:

- Distinguish between a partner organization, integration application, credential, tenant, and delegated user.
- Map authentication evidence to a trusted internal identity.
- Combine permissions by object, state, contract, and runtime environment.
- Keep identity consistent across retries, webhooks, transactions, and queues.
- Test scenarios that abuse valid partner identities.

The identifiers, endpoints, data tables, and policies below are illustrative designs for a sales platform; they are not mandatory formats for OAuth or any specific product.

## 2. Scenario: valid token, wrong order updated

The platform has two shipping partners:

| Component | Partner A | Partner B |
| --- | --- | --- |
| Internal organization | `P-A` | `P-B` |
| Production integration | `INT-A-PROD` | `INT-B-PROD` |
| Example tenant | `SHOP-01` | `SHOP-02` |
| Assigned order | `ORD-101` | `ORD-202` |
| Technical permission | `shipment:confirm` | `shipment:confirm` |

A holds a valid token but sends:

```http
POST /partner/v1/orders/ORD-202/shipment-confirmations
Authorization: Bearer <access-token-of-A>
Content-Type: application/json
Idempotency-Key: delivery-confirmation-001

{
  "partnerId": "P-B",
  "tenantId": "SHOP-02",
  "trackingCode": "TRACK-202"
}
```

A vulnerable implementation verifies the token, checks the scope, and then takes `partnerId` and `tenantId` from the request body to update the order. A has claimed to be B. Even if those two fields are removed, if any order can still be updated by `orderId`, the cross-object access flaw remains.

The design must ensure: the actor is derived from verified authentication evidence; the tenant belongs to an authorized relationship; the order is actually assigned to that actor; and the state permits delivery confirmation. Sale prices, payment status, and refund approvals lie outside the shipping carrier's responsibilities.

OWASP classifies modifying an ID to access or operate on an object beyond one's authorization as **Broken Object Level Authorization**. Decisions must evaluate the specific action on the specific object. [Source: OWASP API1:2023](https://api-security.owasp.org/editions/2023/en/0xa1-broken-object-level-authorization/).

## 3. Separating identity layers

### 3.1. Organization, application, and key are distinct entities

| Concept | Question | Example |
| --- | --- | --- |
| Partner organization | Which organization signed the contract? | `P-A`, with partnership status and scope |
| Integration identity | Which integration application? | `INT-A-PROD`, registered for a specific purpose and environment |
| Credential | What evidence is used? | API key, certificate, or client authentication key |
| Authorization server | Who issues access tokens? | Issuer accepted by the platform |
| Tenant or merchant | Which store's data? | `SHOP-01`, granted via an internal grant |
| Delegated subject | On whose behalf? | User or merchant with a delegation relationship |
| Resource assignment | Which object may be operated on? | A is assigned to ship `ORD-101` |

An organization can have multiple integrations; an integration can have multiple credentials during key rotation periods. Rotating keys does not change data ownership or the organization's identity.

In the main example, each integration is bound to one tenant. If an application serves multiple tenants, separate grants are required. A tenant proposed by a request becomes the operational context only after the server confirms that the grant is still valid.

### 3.2. Do not infer claim semantics

There is no universal rule that every `sub` is a partner ID. Depending on the flow and profile, it may identify a user or an application. The integration contract must specify the source of client identity and how it is mapped. An RFC 9068 JWT access token has a `client_id` claim; do not automatically apply that profile to every JWT. [Source: RFC 9068, Section 2.2](https://www.rfc-editor.org/rfc/rfc9068.html#section-2.2).

Two issuers may issue the same client ID string. The registry must use a defined tuple, for example:

```text
(deployment_environment, trusted_authority_id, external_client_id)
    -> integration_id
    -> partner_id + tenant_binding + policy
```

`deployment_environment` comes from deployment configuration; `trusted_authority_id` comes from the issuer verified against trust configuration. Do not take them from partner-supplied body fields or headers.

## 4. Write business invariants before writing endpoints

A business invariant is a condition that must hold true after every successful operation, whether the request arrives via REST, webhook, batch, or queue.

| Code | Invariant | Scenario to block |
| --- | --- | --- |
| I1 | Accepted credentials map to the right integration in that environment | Sandbox key calling production |
| I2 | Request permissions do not exceed current integration and grant permissions | Token retaining old scope after privilege reduction |
| I3 | Object belongs to the permitted tenant and assignment relationship | A updating B's order |
| I4 | Partner, integration, and grant are valid at the defined decision point | New command from a suspended partner |
| I5 | Command only modifies fields within the partner's responsibility | Shipping carrier modifying `totalAmount` |
| I6 | State transitions follow the workflow and preconditions | Confirming delivery before dispatch |
| I7 | Retries do not repeat side effects within the idempotency contract | Two concurrent requests both confirming the same delivery |
| I8 | History preserves the actor and identity relationships at decision time | Key rotation losing track of the previous partner |

For the shipment confirmation command:

```text
allow = evidence_is_valid
    AND deployment_matches
    AND partner_is_active
    AND integration_is_active
    AND tenant_grant_is_active
    AND operation_is_allowed
    AND resource_is_assigned_to_partner
    AND transition_is_allowed
    AND command_fields_are_allowed
```

A valid signature does not prove the order is assigned to the partner. A correct scope does not prove the state is right. Idempotency does not automatically authorize the caller.

## 5. Building trusted identity from authentication evidence

### 5.1. Choose mechanisms and understand their limits

| Mechanism | Evidence | Additional design requirements |
| --- | --- | --- |
| API key | Request holds a registered secret | Scope limits, revocation, avoid exposure in URLs/logs |
| OAuth client credentials | Application obtains token via authorization server | Target API, issuer, client, and token permissions |
| mTLS | Connecting party holds the certificate's private key | Certificate mapping, proxy termination boundary |
| Signed webhook | Message conforms to signing contract | Key binding to sender, replay protection, object checks |

The OAuth Security BCP recommends limiting token privileges, validating audience at the resource server, and preferring asymmetric cryptography for client authentication where appropriate. [Source: RFC 9700, Sections 2.3 and 2.5](https://www.rfc-editor.org/rfc/rfc9700.html#section-2.3).

`private_key_jwt` authenticates the client at the token endpoint; that assertion is not implicitly an access token for business APIs. mTLS at the token endpoint and certificate-bound access tokens are two separate features. For RFC 8705 certificate-bound tokens, the resource server must verify that the connection certificate matches the token binding. [Source: RFC 8705, Sections 2 and 3](https://www.rfc-editor.org/rfc/rfc8705.html#section-3).

### 5.2. Decoding is not a substitute for validation

Use a validation library configured according to the profile. When using RFC 9068, validate token type, issuer, audience, signature, and expiration according to the profile; login ID tokens must not substitute for API access tokens. [Source: RFC 9068, Section 4](https://www.rfc-editor.org/rfc/rfc9068.html#section-4).

Restrict accepted algorithms and bind keys to trusted issuers. Do not fetch keys from arbitrary `jku` or `x5u` headers supplied by the token. `kid` only helps locate a key within an already trusted source. [Source: RFC 8725, Sections 3.1, 3.8, and 3.10](https://www.rfc-editor.org/rfc/rfc8725.html#section-3).

For opaque tokens, use the inspection mechanism supported by the authorization server rather than attempting to parse them as JWTs. Regardless of mechanism, the output must be an authenticated identity before business mapping occurs.

### 5.3. Processing flow and trust boundaries

```mermaid
flowchart TD
    A[Request from partner] --> B[Authenticate against trust config]
    B --> C[Map to integration]
    C --> D[Check partner and tenant grant]
    D --> E[Build internal principal]
    E --> F[Check action on object]
    F --> G[Check state and write in transaction]
    G --> H[Persist result, audit, and outbox]
    B -->|Invalid| X[Reject]
    C -->|No mapping| X
    D -->|Unauthorized| X
    F -->|Out of scope| X
    G -->|Business conflict| X
```

If a gateway injects internal identity headers, the backend must trust them only when it can verify the gateway source. The edge must strip headers of the same name arriving from outside and regenerate them from authentication results. The backend should have no direct access path that bypasses the gateway; internal connections must also be protected. The name `X-Internal-Partner` alone does not create a trust boundary.

## 6. Registry and principal in Java

### 6.1. Registry data

The illustrative model separates these tables:

```text
partner(
    partner_id, legal_name, status
)

integration(
    integration_id, partner_id, environment,
    purpose, status, policy_version
)

identity_binding(
    binding_id, environment, authority_id,
    external_client_id, integration_id, status
)

credential_registration(
    credential_id, integration_id, credential_type,
    public_fingerprint_or_secret_verifier,
    valid_from, valid_until, status
)

tenant_grant(
    grant_id, integration_id, tenant_id,
    allowed_operations, valid_until, status, version
)
```

The uniqueness constraint for client mapping is `(environment, authority_id, external_client_id)`. Foreign keys must ensure the binding points to an integration in the same environment. Grants need constraints preventing conflicting active records for the same relationship.

For platform-issued API keys, a public ID portion can be used to look up the registration and a protected verifier to check the secret portion. If hashes are stored, keys must be machine-generated with high entropy; comparisons must avoid timing leaks. HMAC secrets used to verify webhooks typically need to be retrieved as protected secrets via KMS/secret manager; they cannot be replaced with a hash and still compute the same HMAC. With asymmetric signatures, the verifier only needs the public key.

Do not store tokens or private keys in audit records. A credential belonging to A must not automatically transfer to B merely because of a colliding `kid` value.

### 6.2. Server-constructed principal

The following Java example illustrates the model without implementing specific cryptography or framework APIs:

```java
public record PartnerPrincipal(
    String partnerId,
    String integrationId,
    String tenantId,
    String deploymentEnvironment,
    String authenticationEvidenceId,
    String tenantGrantId,
    long policyVersion,
    Set<String> effectiveOperations
) {
    public PartnerPrincipal {
        effectiveOperations = Set.copyOf(effectiveOperations);
    }
}
```

For an integration serving a single tenant, the resolver can handle resolution as follows:

```java
// Pseudocode: verified is created only by the trusted authentication layer.
PartnerPrincipal resolve(VerifiedClientIdentity verified) {
    var env = deployment.environment();
    var binding = registry.requireActiveBinding(
        env,
        verified.trustedAuthorityId(),
        verified.externalClientId()
    );
    var integration = registry.requireActiveIntegration(
        binding.integrationId(), env
    );
    registry.requireActivePartner(integration.partnerId());
    var grant = registry.requireSingleActiveTenantGrant(
        integration.id()
    );
    var effective = intersection(
        verified.allowedOperations(),
        integration.allowedOperations(),
        grant.allowedOperations()
    );
    return new PartnerPrincipal(
        integration.partnerId(), integration.id(), grant.tenantId(),
        env, verified.auditEvidenceId(), grant.id(),
        integration.policyVersion(), effective
    );
}
```

`allowedOperations()` at the authentication layer is translated according to contract from token scopes or credential policy. If the authentication mechanism carries no permissions, an explicit rule must derive limits from internal registration; missing information must not imply full permissions.

The principal must be constructed only in the trusted processing path and passed to services via security context or internal parameters. Do not bind JSON directly into this record. `Set.copyOf` makes the permission set immutable, but the record itself does not prevent other code from forging a principal; module boundaries and service invocation paths must still be controlled.

If an integration serves multiple tenants, the resolver treats the proposed tenant as untrusted input, looks up the grant for that exact integration, and only upon success constructs the corresponding principal. Do not pick the first tenant found or trust an unverified header.

## 7. From identity to object-level authorization

### 7.1. Scope queries by business relationship

```sql
SELECT id, status, version
FROM orders
WHERE id = :orderId
  AND tenant_id = :tenantIdFromPrincipal
  AND shipping_partner_id = :partnerIdFromPrincipal
FOR UPDATE;
```

The two principal parameters come from the verified context. This is the example's policy: shipping permissions belong to the assigned partner. If the contract restricts access to a single integration or warehouse, add the corresponding constraints; comparing `partner_id` alone is insufficient.

`FOR UPDATE` illustrates row locking in databases that support this syntax; exact behavior depends on the database and isolation level. Optimistic locking with `version` may be used instead. State checks and state transitions must reside within the chosen concurrency control mechanism.

When no row is found within scope, the API may return the same error type for nonexistent and out-of-scope objects to limit enumeration. Internally, still record the reason according to audit policy; never return the actual owning tenant or partner.

### 7.2. DTOs express field-level write permissions

```java
public record ConfirmShipmentCommand(
    String trackingCode,
    Instant deliveredAt
) {}
```

The path provides `orderId`; headers provide the idempotency key per contract. The body contains only partner-proposed data. Do not use the `Order` entity as the request body and allow mass assignment of fields such as `totalAmount`, `paid`, `approvedBy`, or `shippingPartnerId`.

The boundary must explicitly reject unsupported fields. The service further validates tracking code length, relationship to the shipment, and valid range for `deliveredAt`. A partner-supplied timestamp does not replace the system receipt timestamp or audit timestamp.

### 7.3. State machines constrain partner capabilities

```text
READY_TO_SHIP -> SHIPPED -> DELIVERED
       |
       +------> CANCELLED
```

In this model, `shipment:confirm` only permits `SHIPPED -> DELIVERED`. A `READY_TO_SHIP` order must complete dispatch first; a `CANCELLED` order must not be resurrected by a delivery webhook. Settlement and refunds use separate commands, permissions, and policies.

If a delivery event arrives before a dispatch event, it may wait for preconditions or enter controlled reconciliation. Do not skip steps merely because the sender is authenticated.

## 8. Transactions and idempotency must carry identity

### 8.1. Namespaces remain stable across key rotation

An illustrative idempotency namespace:

```text
(environment, partner_id, integration_id, tenant_id,
 operation_name, idempotency_key)
```

The namespace stays stable when an integration rotates credentials. Using a credential fingerprint as the unique subject would cause retries with a new key to create a new namespace and duplicate side effects. If multiple integrations can submit the same business operation, add a domain constraint, such as at most one delivery confirmation per shipment.

The command fingerprint must include the target of the operation and all values affecting the outcome: operation, order ID, tracking code, and delivery time normalized per published rules. Same key with a different fingerprint returns a conflict; never return the result of a previous payload for a different payload.

### 8.2. Single-database workflow

For a new command:

1. Authenticate and build the principal from trusted sources.
2. Open a transaction; verify partner, integration, and grant under the chosen concurrency rules.
3. Lock and verify the order within the principal's scope, action permission, and state.
4. Claim the idempotency record using a unique constraint; handle concurrent conflicts according to database capabilities.
5. Write the state transition, idempotency result, audit record, and outbox in the same transaction.
6. Commit; workers execute external tasks based on the outbox.

Idempotency may be claimed before locking the object, but all flows must follow a consistent lock ordering to reduce deadlocks. Do not use a check-then-insert pattern lacking a unique constraint or equivalent mechanism.

For retries with an existing result, still authenticate and check current permissions before returning the stored result. Do not require the initial `SHIPPED` state to still hold, since the first attempt already transitioned it to `DELIVERED`. If the grant was revoked or the order moved out of scope, do not leak sensitive data from cache. Returning a minimal result or rejecting after revocation must be defined in the contract.

A request with a different key targeting the same already-`DELIVERED` order must be blocked by the state machine and domain constraints from repeating side effects. When idempotency records expire, domain constraints must still hold. A single idempotency table does not guarantee system-wide distributed exactly-once execution.

### 8.3. Revocation racing with commands

An `ACTIVE` check at the gateway can become stale before commit. For sensitive operations, define the decision point and behavior when suspension runs concurrently.

Within a single database, commands and suspension operations can lock the same rows in a fixed order. Outcome follows transaction lock acquisition order: a command decided earlier can complete; a command ordered after suspension is blocked. Compatible shared locks for commands and exclusive locks for suspension can be used if supported by the database and design.

If the registry lives in another service, the order transaction does not automatically span the registry. Online checks, cache bounds, policy versions, or appropriate coordination are required. A multi-minute cache implies a corresponding window accepting stale permissions; it must not be claimed as immediate revocation.

## 9. Webhooks and asynchronous processing

### 9.1. Bind signatures to channel registrations

A `partnerId` field does not prove webhook identity. An endpoint ID or path containing a partner ID only helps locate candidate configurations; signatures or mTLS must bind evidence to the corresponding registration.

Illustrative flow:

1. Select candidate registration from endpoint and registered key identifier.
2. Verify signature per protocol, using raw body bytes if required by the contract.
3. If a timestamp is present, verify it is covered by the signature and within the acceptance window.
4. Map the verified registration to integration, partner, and environment; check status.
5. Resolve provider merchant account and external resource ID to the properly scoped tenant and object.
6. Record in an inbox to prevent duplicate processing, then process the command under that channel's business permissions.

The inbox key may be `(provider_registration_id, provider_account_id, event_id)`, but it must match the uniqueness scope guaranteed by the provider. If multiple endpoints receive the same event, choose namespaces and domain constraints so two side effects cannot occur.

Timestamps do not replace deduplication: multiple duplicates can arrive within the valid window. Conversely, too short a TTL can block legitimate retries. Acceptance windows, retry schedules, and stale-event reconciliation flows must be designed together.

### 9.2. Valid signatures still require business checks

A validly signs a webhook claiming `ORD-202` was delivered. The system must still resolve the shipment belonging to A's account and verify tenant, assignment, event type, and state machine. Do not take `orderId` from the body and update arbitrary orders.

Similarly, an amount in a payment webhook is not the order's new price. The system must reconcile currency, expected amount, transaction, and payee before changing payment state.

### 9.3. Workers must not become confused deputies

A confused deputy occurs when a high-privilege component executes a request exceeding the initiator's authority. A worker with broad database privileges is a prime example if it blindly trusts payloads read from a queue.

Internal messages should carry the original actor, integration, tenant, correlation ID, command type, and decision reference. Queues must authenticate producers and restrict publish permissions. A `trusted=true` field is not evidence; the worker's service account does not replace the original actor's permissions.

For uncommitted new tasks, workers apply current effective policies at execution time per contract. For outbox entries of already committed commands, publishing the event completes an already accepted effect; a separate policy is needed if the partner is suspended mid-flight. For example, external data exports may halt while internal records are still retained for reconciliation.

## 10. Delegation: acting on behalf of users or merchants

Client identity in machine-to-machine flows does not by itself prove a specific user authorized an operation. When a partner acts on behalf of a merchant, keep separate:

```text
actor: partner application
subject: represented user or merchant
grant: authorization relationship, scope, expiration, and status
resource: affected object
```

Effective permissions are the intersection of application permissions, delegation permissions, and current business conditions. `actingUserId` in the body does not create delegation. Staff having permissions in `SHOP-01` does not automatically grant the application permissions over all stores in the organization.

A sales management partner may be permitted to create a price-change request but not approve that request. Application identity and approver identity must be distinguished to preserve separation of duties. Do not create a shared `partner-admin` account and log every action under that name.

If multi-hop delegation chains exist, restrict chain types and lengths, preserve the grant source, and prevent any hop from expanding permissions. The contract must explicitly describe the model rather than inferring it from claim names.

## 11. Identity and credential lifecycle

### 11.1. Onboarding is a privileged business step

Before activating production, establish the organization, administrative contacts, tenant, purpose, credentials or trusted issuers, and authorized approvers. Knowing a code or display name is insufficient to claim an existing organization's `partner_id`.

Separate sensitive changes: adding credentials, granting a new tenant, elevating permissions, and activating production. If the contract requires independent approval, both administrative APIs and automated jobs must enforce it. Client-sent `approved=true` does not replace server-stored decisions.

### 11.2. Key rotation preserves the business actor

During transition, old and new keys can map to the same integration with a controlled overlap period. History records which credential was used if the authentication layer supplies it, while partner and integration remain unchanged.

A resource server typically knows token ID, issuer, and client; it does not inherently know which credential the client used at the token endpoint. Tracing back to the token-issuing credential requires authorization server data or contract-defined claims, not guesses from the access token.

Revoking a credential can block authentication or new token issuance but does not automatically invalidate already issued tokens. Coordinate token lifetimes, integration status, introspection, or actual revocation mechanisms. Suspected compromised keys must follow incident response paths; do not keep accepting them merely to allow normal rotation periods.

### 11.3. Offboarding and history

When terminating a partnership, disable integrations, grants, and credentials; handle pending tasks, webhook retries, and reconciliation data according to policy. Retain necessary history or tombstones, avoiding reusing old IDs for new partners and misinterpreting audit logs.

Secrets in credential registrations may be deleted while retaining minimal metadata on subject, status, and timestamps per data retention policy.

## 12. Audit and abuse detection

Each decision needs enough information to answer who requested, on whose behalf, what was affected, and why it was allowed or denied:

```json
{
  "actorType": "PARTNER_INTEGRATION",
  "partnerId": "P-A",
  "integrationId": "INT-A-PROD",
  "tenantId": "SHOP-01",
  "environment": "production",
  "authenticationEvidenceId": "token-reference-opaque",
  "operation": "SHIPMENT_CONFIRM",
  "resourceType": "ORDER",
  "resourceId": "ORD-101",
  "decision": "ALLOW",
  "reasonCode": "ASSIGNED_PARTNER_AND_VALID_TRANSITION",
  "policyVersion": 7,
  "stateBefore": "SHIPPED",
  "stateAfter": "DELIVERED",
  "correlationId": "request-reference-opaque"
}
```

The evidence ID in the example is an opaque reference, not a raw token. If a token lacks a suitable ID, generate a safe reference per logging policy. Consider masking or HMACing idempotency keys if they may contain sensitive data. Do not log `Authorization` headers, API keys, HMAC secrets, or full customer payloads merely for investigative convenience.

Success audits must be consistent with commits, such as written in the same transaction or via outbox. Rejection events may use a separate channel so business rollbacks do not erase attack traces. Logs require appropriate access controls and retention periods.

Useful signals include: one integration probing many out-of-scope orders; sandbox identities calling production; unusual spikes in idempotency conflicts; bursts of out-of-workflow delivery confirmations; and requests continuing after suspension. Tracking both partner and integration helps scope incidents.

## 13. Logic attack testing matrix

Verify both responses and persisted data. An error response is still a failure if state changed or notifications were sent.

| Scenario | Expected outcome | Evidence |
| --- | --- | --- |
| Token A, body declares `partnerId=P-B` | Reject field per contract; actor unchanged | B's order unmodified |
| Token A, targets `ORD-202` | Blocked by object authorization | No data changes or success outbox created |
| Two issuers with same client ID | Use only matching issuer's mapping | No misattributed integration |
| Sandbox credential calling production | Reject | No production data created |
| Valid token, suspended integration | Block per policy effectiveness guarantee | Measure cache window explicitly |
| Valid scope, expired tenant grant | Reject | Do not substitute scope for grant |
| Body adds `totalAmount` | Reject out-of-contract field | Price and payment remain intact |
| Unshipped order receives delivery confirmation | Reject or controlled reconciliation | State machine step not skipped |
| Two concurrent requests, same key and command | Single effect | One state transition, one logical external task |
| Same key, different order or content | Conflict | Previous result not erroneously returned |
| Rotate credential then retry | Same idempotency namespace | No duplicate effect due to key change |
| Two integrations confirm same shipment | Domain constraint blocks duplicate | No double confirmation |
| Validly signed webhook A targeting B's resource | Block or quarantine per policy | Account and resource mapping checked |
| Webhook replayed within timestamp window | Retry per contract, no duplicate work | Inbox and domain do not duplicate |
| Suspension runs concurrently with command | Follows published decision order | No check-then-write gap |
| Job executes after grant revocation | Follows pending-task policy | No privilege escalation via worker |
| Retry reads cache after losing object access | No out-of-scope result leaked | Permissions rechecked before returning data |
| Failure after update, before commit | Consistent rollback | No half-written state or idempotency |

Concurrency tests need barriers so tasks actually overlap; sequential calls do not prove race conditions are handled. For webhooks, fixtures should pass through real signature verification in test environments rather than always mocking authentication to succeed.

## 14. Applied exercises

### Exercise 1: Identify the source of truth

A request contains `partnerId`, `tenantId`, `orderId`, `trackingCode`, and `approvedBy`. Classify them into actor identity, proposed scope, target object, and business data. Which fields come from the registry, which look up grants, and which must the delivery confirmation endpoint reject?

Hint: Caller-chosen `orderId` still requires authorization checks. `trackingCode` must also belong to an in-scope shipment; not using it as identity does not mean all values can be trusted blindly.

### Exercise 2: One integration serving multiple tenants

Design grants for a partner serving 30 stores: tenant selection, order queries, and idempotency namespace. Explain how one store revoking access affects that store while other stores continue operating.

The solution needs per-integration–tenant grants; overall partner status does not replace per-store authorization.

### Exercise 3: Key rotation and offboarding

An old key is suspected compromised while a delivery batch is pending. Propose how to suspend, check issued tokens, handle the batch, receive webhook retries, and preserve audit trails. Distinguish unaccepted tasks from outbox entries of already committed commands.

### Exercise 4: Turn invariants into assertions

Choose three conditions verifiable against persisted data. For example: successful delivery confirmations have an actor matching the assigned partner at decision time; each shipment has at most one confirmation effect; every accepted command has a corresponding actor and policy version.

## 15. Key takeaways

Partner identity begins with authentication evidence and ends in an auditable business scope. The registry binds external clients to integration, partner, environment, and tenant; requests must never rewrite those relationships.

Allow decisions must combine current permissions, object relationships, modifiable fields, and the state machine. Transactions, idempotency, webhooks, and workers must preserve those constraints end-to-end. Key rotation or offboarding must still preserve business identity and audit history.
