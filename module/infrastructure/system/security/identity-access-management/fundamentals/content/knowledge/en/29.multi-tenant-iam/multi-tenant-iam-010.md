# Tenant onboarding: provisioning tenants and initial IAM setup

## 1. Tenant onboarding establishes a new trust boundary

**Tenant onboarding** is the process of bringing an organization or customer group into a multi-tenant system—from registration request until the tenant can operate with valid initial identities, permissions, and security configurations.

In IAM scope, this process does more than insert a row into a `tenant` table. It must answer:

- Who is permitted to request creating a tenant?
- What identifier and data boundary will the new tenant have?
- Who becomes the first administrator, and based on what evidence?
- Which roles, policies, and credentials are provisioned?
- When are users and workloads allowed to access the tenant's resources?
- If a step fails or is retried, how does the system maintain a safe state?

For example, Lan signs up for a contract management service on behalf of An Binh Company. A sound onboarding workflow does not automatically conclude that anyone with an `@an-binh.example` email may administer the company. Nor does it grant Lan platform administration privileges simply because Lan created the tenant.

The desired outcome is a stably identified tenant, an initial administrator properly bound to a verified identity, least-privilege initial permissions, and an audit trail covering the entire process.

## 2. Distinguishing tenant creation, account creation, and joining a tenant

These three operations are related but not equivalent:

| Operation | Object created or modified | Authority to prove |
| --- | --- | --- |
| User account creation | An individual's login identity | The person controls the login method per registration workflow |
| Tenant creation | A new customer scope | The principal is permitted to initialize a tenant under product model |
| Joining a tenant | Membership relationship between an identity and a tenant | Valid invitation, approval, or provisioning mechanism exists |

Lan may already hold an account used in another tenant before registering An Binh. In that case, onboarding An Binh creates an additional tenant and membership without necessarily creating another user account.

Conversely, verifying an email address only proves the email-verification step. It does not prove the person legitimately represents an enterprise already existing in the system.

The data model should represent these concepts clearly:

```text
User
  id
  authenticationIdentities

Tenant
  id
  displayName
  lifecycleState

Membership
  id
  tenantId
  userId
  state

RoleAssignment
  membershipId
  tenantId
  roleId
```

Tenant administration rights attach to the membership within a specific tenant. They must never become a global admin attribute on `User`.

## 3. Choosing an onboarding model and appropriate evidence level

### 3.1. Self-service signup

An authenticated user is allowed to create a new workspace. The creator may become the first administrator of that exact workspace per product policy.

This does not allow the creator to take over an existing tenant with the same name, nor does it establish them as a verified representative of a real-world organization.

The system must still enforce creation eligibility, quotas, and abuse controls. These checks are decided server-side, never via a client-supplied `approved=true` flag.

### 3.2. Platform-approved onboarding

Staff or an authorized workflow reviews the request before creating or activating the tenant. Approvals require the actor's identifier, decision scope, and an audit trail.

Support accounts that create tenants must not thereby gain standing access to all data inside the newly created tenant.

### 3.3. Invitation-based onboarding

The platform creates the tenant in a pending state and invites a specific person to claim initial administrative authority.

Invitations must bind to the exact tenant, purpose, and intended recipient via the defined identification mechanism. Anyone opening a link must still complete authentication and verification steps; never treat a forwarded link as sufficient proof for full admin rights.

### 3.4. Provisioning via an external management system

A tenant may be created by a partner system or automated workflow. In that case, authenticate the caller and verify the scope that caller is permitted to provision.

Permission to create tenants for one customer group must never be interpreted as authority to create or modify any tenant on the platform.

Models may be combined, provided acceptance criteria and accountability for each decision remain explicit.

## 4. Using an explicit stateful lifecycle

An illustrative lifecycle:

```text
REQUESTED
    |
    v
VERIFIED
    |
    v
PROVISIONING
    |
    v
PENDING_ACTIVATION
    |
    v
ACTIVE
```

State semantics must be clearly defined in the system:

| State | IAM meaning | Access capability |
| --- | --- | --- |
| `REQUESTED` | Request has been received | View or continue only the request per initiator permissions |
| `VERIFIED` | Sufficient evidence gathered for chosen onboarding model | Not yet open for normal business use |
| `PROVISIONING` | Creating initial components and permissions | Only controlled provisioning operations |
| `PENDING_ACTIVATION` | Awaiting remaining activation preconditions | Only separately granted onboarding-completion actions |
| `ACTIVE` | Mandatory conditions satisfied | Accessible per member permissions and policy |

`VERIFIED` here means product onboarding criteria were met; it does not automatically imply legal verification of a corporate entity.

States like `FAILED`, `CANCELLED`, or `EXPIRED` can be added per design. Crucially, a provisioning failure must never automatically move the tenant to `ACTIVE`.

Business endpoints must verify tenant state where appropriate. An existing but unactivated tenant record must not be usable merely because a user knows its ID.

While pending, the system may allow the initiator to configure SSO or enroll MFA. Those capabilities require a dedicated onboarding scope rather than skipping all permission checks because the tenant lacks complete setup.

## 5. Creating tenant identifiers and handling duplicates

### 5.1. Stable internal ID

The server issues a stable tenant ID and uses it as the key for memberships, policies, configurations, and resources.

Display names, domains, and URL slugs can change. They should not serve as the sole proof for determining tenant ownership.

Example:

```text
tenantId: tenant-8f31
displayName: An Binh Company
slug: an-binh
state: PROVISIONING
```

Clients may propose a display name or slug within product rules. They must never pick an ID belonging to another tenant and ask the system to overwrite or attach admin privileges.

### 5.2. Name collisions do not imply shared ownership

Two organizations can have similar names. A signup request bearing the same name or domain as an existing tenant must never automatically attach to that tenant.

When a potential collision is detected, route to an appropriate verification or tenant-joining workflow. Avoid returning sensitive details about existing tenants merely to support name availability checks.

### 5.3. Preventing duplicate creation on retries

Clients may retry requests after network drops while the server has already created the tenant. An idempotency key enables the system to recognize the same creation attempt.

Idempotency records need scope—such as initiator and operation type—a way to validate matching request content, and safe handling when two requests run concurrently.

```text
(actorId, operation, idempotencyKey)
    -> requestFingerprint
    -> onboardingRequestId
    -> tenantId
    -> resultState
```

Same key and matching content may return the prior request's result. Same key with mismatched content must be rejected per API contract.

Never allow one user to reuse another user's key to retrieve tenant details or continue that user's workflow.

## 6. Bootstrapping the first administrator without creating a backdoor

This is the unique bootstrapping challenge of onboarding: a new tenant does not yet have an administrator to grant rights to the first administrator.

The solution is a **bounded bootstrap entitlement**, issued by an authorized onboarding workflow—not a "first-come, first-served admin" rule.

### 6.1. Binding the recipient

The workflow must identify the recipient based on the chosen model:

- In self-service: the authenticated initiator meeting tenant creation rules.
- In invitation model: an authenticated identity matching approved invitation criteria.
- In approval model: the recipient explicitly named in the valid approval decision.

Never rely solely on client-supplied `ownerUserId`, `role=admin`, or `tenantId`.

When using federated identities, verify both the issuer and the subject identifier at that issuer. A matching email claim alone is insufficient to arbitrarily merge with an existing privileged account.

### 6.2. Constraining the bootstrap entitlement

A bootstrap entitlement can be constrained by:

```text
purpose = BOOTSTRAP_TENANT_OWNER
tenantId = tenant-8f31
onboardingRequestId = onboarding-251
intendedActor = user-73
expiresAt = ...
consumedAt = null
```

If implemented via an invitation or claim token, protect confidentiality, bound lifetime, verify purpose, and prevent reuse. With random secret tokens, storing a verification hash instead of the raw token reduces risk.

A token valid only to claim initial ownership must never serve as an access token for business APIs or platform admin APIs.

### 6.3. Preventing claim race conditions

Two concurrent requests could both observe "tenant has no owner yet." If both self-assign permissions, the tenant can end up with unintended administrators.

Checking state, creating membership, assigning the bootstrap role, and marking the entitlement consumed require appropriate consistency controls, such as transactions with constraints or conditional updates.

If policy allows only one initial claim, ensure at most one attempt succeeds. That does not restrict the tenant to a single administrator forever; additional administrators are added later through regular administration workflows.

## 7. Provisioning IAM under least privilege

Initial artifacts may include:

1. Tenant record and default security configuration.
2. Membership of the first administrator.
3. Required tenant roles.
4. Baseline authorization policies.
5. Storage scope or configuration for tenant data.
6. Workload or integration identities if genuinely required.
7. Auditing configuration and notification hooks.

Not every tenant needs every component immediately. An unused integration should not be pre-provisioned with broad credentials "just in case for later."

### 7.1. Separating tenant roles from platform roles

Illustrative role set:

| Role | Scope | Initial capabilities |
| --- | --- | --- |
| `tenant_owner` | One tenant | Manage tenant settings and admins per policy |
| `tenant_admin` | One tenant | Manage permitted members or resources |
| `member` | One tenant | Use business capabilities per assigned permissions |
| `platform_operator` | Granted platform scope | Operate platform via dedicated mechanism |

Never copy platform permissions into `tenant_owner`. Also never auto-assign everyone on the same domain to administrator roles.

### 7.2. New resources must have scoped ownership

Custom roles, groups, API clients, and configuration records created during onboarding must carry the exact tenant ID.

When using configuration templates, separate reusable defaults from tenant-private data. Never copy API keys, SSO secrets, member lists, or support accounts from a template tenant.

### 7.3. Privileges of the provisioning service

An onboarding service typically holds authority to create multiple object types. That makes it a privileged workload identity whose actions and usage scope must be constrained.

The service must validate that the request is approved before provisioning. Never expose a public endpoint that arbitrarily triggers all capabilities held by the service's technical account.

## 8. Completing initial authentication: MFA, SSO, and recovery

### 8.1. Enrolling MFA for privileged accounts

If policy mandates MFA for administrators, enrollment must complete before allowing the corresponding privileged operations.

The flow must bind authenticator registration to the exact verified account. When enabling MFA, provide appropriately protected recovery options so losing a device does not cause permanent administrative lockout.

Never send a shared default password across tenants. If an account-activation step exists, activation credentials must have bounded purpose, lifetime, and reuse prevention.

### 8.2. Per-tenant SSO setup

When An Binh uses its own identity provider, federation settings must be bound to An Binh and modifiable only by authorized principals.

Verify connection parameters according to the protocol and design in use—such as accepted issuer, receiving client application, and subject mapping. Avoid trusting an arbitrary configuration URL sent by any client and treating every identity from that source as a tenant admin.

Before enforcing SSO across the entire tenant, confirm the connection works with the intended admin identity and ensure a controlled recovery path exists. Enforcing too early with a misconfiguration can lock out the administrator themselves.

Successful SSO login also does not automatically create full membership rights. If just-in-time provisioning on first login is enabled, policy must define who may join and which least-privilege default role scope applies.

### 8.3. Domain verification has limited meaning

Proof of domain control can assist login discovery or joining policies. It does not verify individual user identities, transfer ownership of an old tenant, or replace role-assignment decisions.

If users sharing a domain are allowed to self-join, define the target tenant, eligibility criteria, least-privilege role, and revocation rules. Never use a vague "same domain equals admin" rule.

## 9. Handling transactions, partial failures, and resumability

Onboarding can touch multiple systems: application databases, identity stores, storage services, and email providers. Do not assume everything executes inside one atomic transaction.

### 9.1. Recording completed steps

A progress record may track:

```text
onboardingRequestId = onboarding-251
tenantId = tenant-8f31
state = PROVISIONING

steps:
  tenant_record = DONE
  default_roles = DONE
  owner_membership = DONE
  storage_namespace = RETRYABLE_FAILURE
  activation = NOT_STARTED
```

When resuming, the system uses the same tenant ID and recognizes already completed steps. Do not create a new tenant, owner, or API client on each retry.

Each step should verify that an existing object actually belongs to this request and matches expected configuration. "An object with the same name already exists" is insufficient to mark a step succeeded.

### 9.2. Keep the tenant inactive until preconditions are met

If mandatory security configurations have not been created, the tenant must stay out of normal operational use.

A welcome email must never serve as proof that the whole workflow succeeded. Failed notifications can be retried separately; activation decisions must rest on the workflow's authoritative state.

### 9.3. Compensation and revoking partially provisioned resources

If completion is impossible, the workflow may need to revoke bootstrap entitlements, disable credentials, or clean up created resources.

Compensate only objects confirmed to have been created by this onboarding request and still within handling scope. Never delete a global user account solely because creating one tenant failed; that account may belong to other tenants.

Audit records must be retained per policy even when partial resources are cleaned up. Failure states must distinguish retryable errors from failures requiring manual intervention.

## 10. Illustrative server-side processing flow

The pseudocode below highlights control points, not a drop-in API:

```text
function requestTenantOnboarding(credential, input, idempotencyKey):
    actor = authenticate(credential)
    requireCanRequestNewTenant(actor)

    request = reserveOrLoadRequest(
        actorId = actor.id,
        operation = "create-tenant",
        idempotencyKey = idempotencyKey,
        fingerprint = fingerprintOfAllowedInput(input)
    )

    requireSameRequesterAndCompatibleInput(request, actor, input)

    if request.completed:
        return safeResultForRequester(request, actor)

    verifyRequiredEvidence(request, actor)
    tenantId = reserveStableTenantId(request)

    provisionRequiredComponentsIdempotently(request, tenantId)
    return statusForRequester(request, actor)

function acceptInitialOwner(credential, bootstrapProof):
    actor = authenticate(credential)
    proof = validateBootstrapProof(bootstrapProof)

    requireProofPurpose(proof, "BOOTSTRAP_TENANT_OWNER")
    requireIntendedRecipient(proof, actor)
    requireAuthenticationConditions(actor, proof.tenantId)

    completeOwnerBootstrapConsistently(
        requestId = proof.onboardingRequestId,
        tenantId = proof.tenantId,
        actorId = actor.id,
        proofId = proof.id
    )

    return activationStatusVisibleTo(actor, proof.tenantId)

function activateTenant(requestId):
    request = loadTrustedOnboardingRequest(requestId)
    requireAllMandatoryProvisioningStepsSucceeded(request)
    requireInitialOwnerBindingCompleted(request)
    requireSecurityActivationConditionsSatisfied(request)

    changeStateConditionally(
        tenantId = request.tenantId,
        expectedState = "PENDING_ACTIVATION",
        newState = "ACTIVE"
    )

    recordActivationAndScheduleNotification(request)
```

In this example, `completeOwnerBootstrapConsistently` checks that the bootstrap entitlement is unused, tenant state is appropriate, and membership and role assignment belong to the right tenant. When operations span multiple systems, use a durable completion protocol rather than assuming atomicity.

The final state transition must also remain compatible with prior steps. A late-running process must not activate a cancelled tenant merely because it previously read a pending state.

Post-activation notifications or events should be emitted via mechanisms recoverable after process interruption. Event consumers must tolerate duplicate deliveries without granting permissions a second time.

## 11. Auditing and observing the workflow

Onboarding logs must answer who initiated the request, what evidence was accepted, who received permissions, and when the tenant became active.

Illustrative event example:

```json
{
  "eventType": "TENANT_INITIAL_OWNER_ASSIGNED",
  "onboardingRequestId": "onboarding-251",
  "tenantId": "tenant-8f31",
  "actorId": "user-73",
  "targetUserId": "user-73",
  "assignedRole": "tenant_owner",
  "result": "SUCCESS",
  "correlationId": "corr-92"
}
```

For staff-assisted actions on behalf of a customer, `actorId` is the actual staff actor and `targetUserId` is the recipient. Never collapse both into one identity and obscure accountability.

Events worth monitoring include request creation, approval, component provisioning, bootstrap claim, authentication config changes, and tenant activation or cancellation.

Never log invitation tokens, client secrets, passwords, or recovery codes. Log only reference identifiers and information needed for investigation.

Useful operational signals include stuck requests, high retry counts, rejected bootstrap claims, or multiple requests targeting one domain. Operational metrics must carry appropriate viewing permissions so dashboards do not leak customer information.

## 12. Testing preconditions and post-activation behavior

| Scenario | Expected behavior |
| --- | --- |
| Unauthorized user calls tenant creation API | Neither tenant nor admin rights created |
| Same request retried with the same idempotency key | Does not create an extra tenant or grant extra permissions |
| Same key with mismatched content | Rejected per contract |
| Two requests attempt to claim the same bootstrap entitlement concurrently | Only the workflow-permitted outcome is established |
| Another person uses an invitation not intended for them | Does not receive admin privileges |
| Expired or revoked bootstrap token | Does not create or elevate membership |
| Client submits a platform admin role in payload | Out-of-policy privileges not granted |
| A mandatory provisioning step fails | Tenant is not placed into active operation |
| Process interrupted and retried | Resumes the same request and reserved tenant |
| User belonging to another tenant encounters failed onboarding | Identity and permissions in other tenants remain intact |
| Pending tenant accessed via business APIs | Normal business operations disallowed |
| Unverified SSO config when mandatory SSO is requested | Defined activation conditions not bypassed |
| Stale process tries to activate a cancelled tenant | Does not transition tenant to active |
| Notification or event re-delivered | Does not create duplicate memberships or permissions |

Beyond response status codes, verify the actual objects created, roles assigned, secrets issued, and audit state. A request returning an error while leaving behind an unintended administrator is still an onboarding vulnerability.

## 13. Applied scenario: An Binh opens a new tenant

Suppose the product supports self-service but requires administrator MFA prior to activation:

1. Lan logs in using an account verified per product workflow.
2. Server confirms Lan may create a tenant and accepts the request with an idempotency key.
3. Server reserves `tenant-8f31`, creates default configuration, and provisions tenant-scoped roles.
4. Workflow binds the initial admin claim entitlement to Lan and this onboarding request.
5. Lan completes MFA and claims the `tenant_owner` role in `tenant-8f31`.
6. Workflow confirms all mandatory components are ready, transitions the tenant to `ACTIVE`, and logs the audit event.
7. Lan invites other users or configures SSO using standard tenant admin permissions.

If Lan loses connectivity after the claim step, a retry recognizes the completed outcome per valid retry semantics without creating a new owner or reopening the consumed bootstrap entitlement.

If An Binh later decides to enforce SSO, that is a separate configuration change requiring its own verification; creating the tenant successfully does not prove a new SSO connection works.

A tenant is ready for use once identity boundaries, the first administrator, least-privilege permissions, and authentication conditions are consistently established. Active status must reflect that evidence rather than merely indicating that a tenant-row insert finished.
