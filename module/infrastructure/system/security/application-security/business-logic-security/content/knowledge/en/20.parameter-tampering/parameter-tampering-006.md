# Preventing role parameter tampering to escalate privileges (Role parameter tampering)

Someone can modify the body, query, headers, or UI data to self-assert that they are a manager, approver, or administrator. If the server uses that value as the authorization source, a normal request can become a privilege-escalation action without compromising a privileged account.

For example, a user adds `role=APPROVER` when calling an order approval API or adds `roles=["TENANT_ADMIN"]` in a personal profile update command. The danger arises when the application uses caller-controlled data to construct the authorization context or persist assignments outside authority.

This lesson belongs to the **Parameter Tampering** chapter in business logic security. The focus is on preventing role parameters from crossing trust boundaries while preserving accurate tenant, object, state, segregation of duties, transactions, and idempotency.

## 1. A role parameter differs from verified permissions

Three facts can be distinguished:

| Fact | Example | Authority value |
|---|---|---|
| Caller-asserted role | Body has `role: "ADMIN"` | Input only; does not self-prove permission |
| Authoritative assignment | Authorization system records user U has role R in tenant A | Fact requiring verification alongside validity and scope |
| Action decision | U may approve order O under current policy | Result of evaluating permissions and object conditions |

A valid assignment does not permit every action. An active role remains constrained by limits, scope, state, and segregation of duties.

Never use a client-sent role name to directly take a privileged branch:

```java
// Request data turned into authority.
if ("ADMIN".equals(body.role())) {
    approveWithoutFurtherChecks();
}
```

The role value may be syntactically valid and actually exist in the system, yet still not belong to the caller or apply within the tenant being processed.

### 1.1. Parameters can appear in many places

```text
body:          role=ADMIN
query:         ?actingRole=APPROVER
header:        X-Role: TENANT_ADMIN
custom cookie: isAdmin=true
nested object: user.security.roles=[...]
message:       principal.role=SYSTEM
```

Name or location does not determine trustworthiness. An internal header is authoritative only if the architecture verifies its source, protects transport, and handles caller-supplied headers per contract.

Hidden fields, disabled dropdowns, or values appearing only in frontend code still reside in a user-controlled environment. Encoding representations such as Base64 does not create authority.

### 1.2. Two escalation patterns to block

| Pattern | Example | Boundary broken |
|---|---|---|
| Using a fake role for the current request | Sending role APPROVER to approve immediately | Building authorization context or decisions from self-asserted data |
| Writing an unauthorized role for later use | Editing profile and getting an admin role saved | Modifying assignments outside an authoritative admin action |

The second pattern may not yield privileged effects in the current response, yet surfaces at the next login or subsequent request. Persisted data, newly issued tokens, and related background jobs must all be checked.

## 2. Classifying role parameters by purpose

Not every endpoint with a `roleId` is wrong. What must be determined is whether that role describes the **actor**, the **managed target**, an **activation choice**, or merely a **filter**.

| Parameter | Potential valid purpose | Mandatory checks |
|---|---|---|
| Self-asserted actor role | Not an authority source for regular callers | Never use to grant capabilities |
| `selectedRoleId` | Select an eligible role for activation | Assignment, tenant, session, validity, and conflicts |
| `targetRoleIds` | Propose changing another's or one's own assignment via allowed flow | Admin permission, target role, target, scope, and additional conditions |
| `roleFilter` | Filter a list of users permitted to view | Must not expand dataset or actor permissions |
| Role claim from auth source | Fact from a specific trust contract | Verify issuer, audience, expiration, mapping, and scope |

The name `role` can cause confusion between the acting user and the managed user. Use names and types that express intent clearly, avoiding sharing a single user object containing both actor and target.

### 2.1. Selecting a role does not create an assignment

If U is assigned `STAFF` and eligible to activate `APPROVER`, U may pick a role from the permitted set. Sending `selectedRoleId=TENANT_ADMIN` does not make that role a valid selection.

Options displayed in the UI only support user experience. The server must re-verify upon receiving the command.

### 2.2. Roles used for filtering must not alter permissions

An admin page may accept `roleFilter=APPROVER` to filter people the caller is permitted to view. It must not use that value as the caller's role in the same request.

Similarly, an admin route for a specific role does not prove the caller holds that role or may edit all of its attributes.

## 3. Building identity and permissions from authoritative sources

A safe flow separates business data from authentication context:

```text
Authentication credentials
    → verify source and bindings
    → real identity
    → tenant and permitted delegation relationships
    → assignment, activation, and applicable policy
    → permissions on action and object

Business body
    → command schema
    → user-permitted proposed data
```

Both streams meet at the handler to evaluate the action. The body does not overwrite verified identity or permission sets.

### 3.1. Authoritative sources also have scope

If using signed tokens, verify per contract the issuer, audience, expiration, and required bindings. Merely reading a payload containing role names is insufficient.

Even verified claims still require mapping to the right application and tenant. A role sharing the same name in another service does not implicitly mean admin rights in the current service.

Server-side assignments also require validity, revocation status, and scope. A role name fetched from the right source yet stale can still cause over-privileged access if the system ignores update policies.

### 3.2. Keep actor and delegated subject separate

A service or user may act on behalf of another principal when authorized. That relationship must be verified while preserving the real identity.

Do not let the body pick a manager's `userId` and construct the actor as though the manager authenticated. Do not let an `onBehalfOf` header self-create delegation rights.

Segregation of duties may need to consider the actual actor, the delegated principal, and the transaction initiator per policy. A service account must not be used to mask self-approval.

### 3.3. Data types should express boundaries, though type names alone are not enough

Distinct types may be used:

```text
AuthenticatedIdentity
VerifiedTenantContext
ApprovalCommand
RoleAssignmentCommand
```

However, a constructor named `TrustedActor` does not make data trustworthy if the controller still passes `body.role` into it.

Context construction paths must be restricted, fed only verified facts, and tested where mappers or adapters might overwrite fields. Do not let business DTOs inherit from a principal model with privileged setters.

## 4. Java example: approval command containing no role

The body contract of an approval command may accept only:

```json
{
  "expectedVersion": 17,
  "comment": "Reviewed request contents"
}
```

Fields such as `role`, `roles`, `isAdmin`, `approvedBy`, or `approvalLimit` do not belong in this command. Under a strict policy, the decoder rejects them prior to business effects, even if they sit inside nested out-of-contract objects.

```java
record ApproveBody(
        long expectedVersion,
        String comment) {}

record ApproveCommand(
        String requestId,
        long expectedVersion,
        String comment,
        String idempotencyKey) {}
```

The object identifier comes from the route path per contract; identity and tenant are built from verified authentication sources. The body must not overwrite these facts.

### 4.1. Handler using server-resolved permissions

This is pseudocode using Java syntax. Auth ports, repositories, transactions, and policies must be implemented per corresponding contracts.

```java
ApprovalResult approve(
        ApproveCommand command,
        VerifiedRequest verifiedRequest) {

    ActorContext actor =
            authenticatedContexts.fromVerifiedRequest(verifiedRequest);

    return transactions.required(() -> {
        PurchaseRequest request = requests
                .findForUpdate(actor.tenantId(), command.requestId())
                .orElseThrow(ResourceNotFound::new);

        accessPolicy.requireMayAccessCommandContext(actor, request);

        CommandClaim claim = commandLog.claimOrReplay(
                actor, "APPROVE_PURCHASE_REQUEST",
                command.idempotencyKey(), fingerprintOf(command));

        if (claim.isCompletedReplay()) {
            resultPolicy.requireMayRead(actor, claim.savedResult());
            return claim.savedResult();
        }

        PermissionSnapshot permissions =
                permissionResolver.resolveApplicable(actor, request);

        authorizer.requireAction(
                actor, permissions,
                Action.APPROVE_PURCHASE_REQUEST, request);

        request.requireVersion(command.expectedVersion());
        request.requireState(RequestState.PENDING_APPROVAL);

        ApprovalChange change = approvalPolicy.evaluate(
                actor, permissions, request, command.comment());

        int changed = requests.applyApprovalIfUnchanged(
                request, change);

        if (changed != 1) {
            throw new ConcurrentChange();
        }

        decisions.insert(change.decision());
        audit.appendApprovalDecision(actor, request, change);
        outbox.appendApprovalChange(change.event());

        ApprovalResult result = ApprovalResult.from(change);
        commandLog.complete(claim, result);
        return result;
    });
}
```

Key contracts:

- `VerifiedRequest` is constructed only after verifying credentials and required bindings. Never deserialize it from the body.
- `fromVerifiedRequest` resolves the tenant and valid delegation relationships. An unverified tenant selector is insufficient.
- `permissionResolver` uses authoritative assignments, activations, policies, and scope; never a role slipped into comments, queries, or the body.
- Permission to read context or replay results differs from permission to write a new decision. Each branch needs an appropriate policy.
- `approvalPolicy` continues checking limits, creator, contents, and other invariants. Holding a role does not automatically bypass them.
- The decision records the approver from the verified context, while audits retain both the actual actor and any delegation relationship.
- Data mutations, decisions, audits, outbox, and command results sit in the same illustrative transaction.
- `transactions.required` returns results only after commit. Errors must roll back corresponding changes.
- Concurrently changing permission data needs appropriate validity mechanisms; a single row lock does not automatically lock external assignment or policy sources.

If an endpoint intentionally ignores out-of-contract fields, the role field must still never reach any permission source or other mapper. Rejecting explicitly in sensitive commands avoids misleading clients into thinking those inputs were accepted.

### 4.2. Protect downstream persistence paths as well

Do not check only the approval API response. Verify that no assignment, admin flag, or security field was updated by this command.

A blocked call must not save a role into the profile so the next login puts it into a token. Likewise, a metadata area must not merge onto an entity and turn into a role when a worker reads it back.

## 5. Valid role and tenant selection

### 5.1. Activation only within the granted set

An activation endpoint may accept:

```json
{
  "selectedRoleId": "role-approver",
  "requestedDuration": "duration supported by contract",
  "reason": "Processing pending requests"
}
```

The duration value here only illustrates intent; real APIs require concrete types and bounds.

The server must verify:

- Assignment matches the person and tenant.
- The role can be activated in this context.
- Assignment, session, and required conditions remain valid.
- Granted duration does not exceed applicable limits.
- Active roles do not form conflicting combinations against policy.
- Mandatory prerequisites or approvals have been satisfied.

Do not accept an unassigned role merely because it exists in the role definition table.

### 5.2. Switching roles does not change historical identity

A creator turning off `STAFF` and activating `APPROVER` is still the same subject who created the contents. If policy forbids self-approval, the action must still be blocked.

Using two accounts linked to the same person or a service proxy must also be evaluated under the segregation-of-duties model. Different role sequences do not prove two independent people.

### 5.3. A role in tenant A does not automatically exist in tenant B

Someone may be an administrator in A yet an ordinary member in B.

When switching tenant selectors, rebuild the corresponding permission context. Do not retain `activeRole=ADMIN` from the previous tenant and apply it to the new tenant's data.

System-wide shared role definitions may exist, yet assignments and scopes still require proper interpretation. A valid role ID does not prove every assignment to that ID shares the same scope.

## 6. Role administration endpoints must check grant authority, not trust target role

A valid role-assignment command may accept `targetSubjectId`, `targetRoleId`, proposed `scope`, and duration. These describe the **change requested**, not the sender's authority.

The server must evaluate:

| Component | Question |
|---|---|
| Actor | Who is actually performing administration? |
| Target | Which person or service will receive the assignment? |
| Target role | Does the role exist and belong to the administrative scope? |
| Scope | Which tenant, unit, project, or resource is granted? |
| Grant authority | Is the actor allowed to grant this role with this scope and duration? |
| Constraints | Is the role protected, conflicting, or requiring independent approval? |
| Validity | How does the assignment start, expire, and get revoked? |

Being able to list roles or manage user profiles does not mean being permitted to grant every role.

### 6.1. Do not infer grant authority from holding a role

Someone holding a business permission is not automatically allowed to grant that permission to others.

Conversely, an assignment-administration role may be allowed by policy to grant certain roles that they themselves do not use in business operations. Grant permissions must be defined by administrative policy, not mechanically inferred from personal roles.

Grant limits must preserve role, target, tenant, scope, and duration. Someone allowed to manage assignments for project X must not widen scope to the whole tenant via a parameter.

### 6.2. Avoid simplistic numeric hierarchy models

A condition such as:

```java
if (targetRole.level() <= actorRole.level()) {
    allowAssignment();
}
```

does not inherently handle roles across different functional domains, tenant scopes, limits, grant permissions, or segregation-of-duties conflicts.

Roles do not necessarily form a linear scale. A lower name or ordinal number does not prove the target permissions are a proper subset of the actor's authority.

If inheritance or custom roles exist, verify effective capabilities and model constraints. Do not let someone permitted to grant only a low role edit that role's definition into admin permissions prior to assigning it.

### 6.3. Self-registration, profiles, and invitations

Registration or profile-update endpoints should define explicit self-service attributes. Job-description fields must not automatically map into security assignments.

If an invitation grants a role, the role and scope must bind to authoritative invitation backing along with validity conditions. The recipient must not override them with unverified body data.

Account-linking or identity-sync steps must also map roles by source and policy. A self-asserted label on an external profile does not by default become an admin role in the application.

### 6.4. Assignment changes must be consistent and audited

Persisting the assignment, related permission version or generation, audits, and update events must sit inside the design's consistency boundary.

If changes require approval, a role-assignment proposal is not yet an active assignment. Do not let a caller-supplied `approved=true` field replace the decision of an authoritative principal.

Dependent caches or tokens must follow published revocation and update guarantees. Successfully inserting an assignment row does not automatically prove every service has picked up the change.

## 7. Preventing other binding paths from restoring fake roles

### 7.1. Whitelist per command, rather than blocking a single field name

Blocking only the key `role` while still accepting `roles`, `permissions`, `isAdmin`, or an out-of-contract `security` object can leave the same privilege-assignment path open.

Do not solve this by continually adding predictable names to a blocklist. Each command needs an allowed field list, nested schemas, and explicit mappers.

An innocuously named field mapped downstream into an assignment can still be a privilege-escalation source. What must be inspected is data flow from input to decision and permission storage.

### 7.2. Duplicate fields, aliases, and multiple sources with the same name

A request can cause layers to see different values if duplicate names or conflicting aliases exist. For valid role-selection parameters, detect ambiguity before binding discards facts.

If query, body, and header all carry `selectedRoleId`, the contract must specify which source is accepted and how conflicts are handled. Do not let the validator inspect one source while the handler uses another.

For actor roles, no self-asserted source in any of those locations may overwrite the verified context.

Do not rely on filtering the string `"ADMIN"`. A differently named role can still contain sensitive capabilities, while an admin-sounding name may merely be an unprivileged label. Decisions must follow actual assignments and policies.

### 7.3. Do not merge body into principal

A dangerous pattern:

```text
context = authenticated context
    → merge all body properties into context
    → check context.role
```

This turns business data into privileged attributes even when initial authentication is sound.

Similarly, a mapper copying from profile, metadata, or a nested user object into the principal can cause indirect overwrites.

Keep authorization contexts immutable per contract and update domain state via dedicated commands. Fields describing the target must not become fields of the actor.

### 7.4. Gateway headers require real boundaries

A backend may receive identity or roles from a gateway by architecture. To be authoritative, the caller source must be verified, transport protected, and external callers prevented from setting gateway-reserved headers.

If users can reach the backend directly or the gateway passes through forged headers untouched, an endpoint merely "trusting internal headers" is insufficient.

Backends need an explicit contract on fact sources, scope, and verifiability. A header name starting with an internal prefix does not create trustworthiness on its own.

## 8. Tokens, delegated services, and caches

### 8.1. Reading claims is not verifying claims

A token with a payload containing roles must be verified per contract before use. Never merely decode and assign roles to the actor.

Proper verification also requires checking issuer, audience, expiration, and context. A claim valid for another application or another tenant does not automatically become current permission here.

Subsequently, the application must still map roles and check actions, resources, activations, or revocation status appropriately. A valid signature does not make every business field in the request legitimate.

### 8.2. Permissions changed while tokens hold stale data

If a role is revoked yet old tokens are still accepted, understand the guarantees the architecture provides.

Current assignment sources, permission versions or generations, status verification mechanisms, or short expirations may be used. These choices offer different consistency levels.

Do not promise instant revocation if the system relies solely on a self-contained role list until token expiration. Do not use failures fetching fresh data as an excuse to trust roles from the body.

Refresh tokens or issuing new sessions must fetch roles from authoritative sources and policies. Do not copy a user-editable profile field into issued privileges.

### 8.3. High-privilege services do not compensate for missing user permissions

When S calls on behalf of U, a model may be:

```text
Effective permissions =
    U's granted permissions
    ∩ service S's limits
    ∩ delegation scope
    ∩ token limits
    ∩ tenant and object scope
```

Never combine S's admin permissions with U's self-asserted role data to create a stronger caller.

An autonomous system job may have its own policy. Yet that must be an explicitly defined identity and flow; an `executeAs=SYSTEM` parameter does not automatically switch a user's request onto that flow.

Messages should reference authoritative backing or executions per contract. Never merely carry `role=ADMIN` and let the consumer skip initial permissions.

### 8.4. Role definition caches are not assignment caches

Role definitions may be cached to know which capabilities they contain. However, finding a role in cache does not prove the caller was assigned it.

Using `body.role` as a lookup key for capabilities and treating the result as caller permissions only makes privilege escalation faster.

Decision caches must accurately bind tenant, subject, action, resource, context, and related versions or validity. Identically named roles across two tenants must not bleed across scopes.

When the authorization source is unavailable, never fall back to a role proposed in the request. Denials or transient error handling must preserve boundaries.

## 9. Transactions, decision timing, and idempotency

### 9.1. Permissions must be evaluated prior to effects at the right milestone

A new command must be checked against authoritative facts before business mutations.

If roles, assignments, or tenant memberships can change concurrently, choose appropriate consistency mechanisms and check points. A single check in the UI or at session start does not cover all future commands.

If an action requires the role to still be active when a worker executes, a verification gate or an execution model with a corresponding contract is needed. Do not let queues turn old roles into perpetual permissions.

At the same time, losing a role after a valid decision does not retroactively erase the decision's history. Distinguish current permissions, historical decision bases, and permissions for subsequent actions.

### 9.2. Do not authorize against a mutated target

A specific bug is sharing one object for both the actor and the updated account:

```text
load target user
    → copy role from body into user
    → see user has admin role
    → allow save
```

When the actor is also the target, the in-memory object has already been modified by input data before checks run. It no longer reflects the original permission basis.

Actor context must be separated from the mutable target. Verify administrative authority using the proper source before applying permitted changes. Decisions must re-verify when relevant facts change per protocol.

### 9.3. Fake roles must not bypass via replay branches

For strict commands rejecting role fields, requests carrying extra unexpected roles must be handled per structural contract before treating them as valid commands.

Do not strip the field and return an idempotency result as though the new input were accepted as intended.

For endpoints legitimately accepting `targetRoleId` or `selectedRoleId`, the fingerprint must include those meaningful fields alongside target, tenant context, version, and relevant scope. Reusing the same key with a different target role must not replay the old outcome.

Conversely, a fake actor role is not an authority source to be "normalized" into the real actor. It must be blocked or isolated per contract, never entering authorization.

### 9.4. Rejected commands must not leave successful grant traces

When checks fail, the transaction must not leave partial assignments, activations, approval states, or success outbox events behind.

Blocked-attempt audits may be persisted through an appropriate channel. They must be distinct from records showing a role was genuinely granted.

If commit status is unknown due to connection errors, reconcile the command before concluding it was rejected or retrying.

## 10. Responses and audits must not trust self-asserted roles

An input error may look like:

```json
{
  "code": "INVALID_COMMAND_BODY",
  "errors": [
    { "code": "UNKNOWN_FIELD", "path": "$.role" }
  ],
  "correlationId": "CORR-620"
}
```

If the command is structurally valid yet the caller lacks real permissions, responses must follow the authorization contract and object-hiding policy. Do not return secret role lists or other tenants' info to guide guessing an accepted value.

### 10.1. Separate proposed roles from actual permissions in logs

A log entry should not record `actorRole=ADMIN` merely because the request contained that value. Doing so corrupts both investigations and privilege-usage metrics.

If logging attempts, use names reflecting accurate semantics such as proposed field, blocked input category, and the actual permission source evaluated.

Valid action audits should link the real actor, delegated subject, tenant, object, action, relevant assignment or policy, and outcome. For role changes, distinguish the grantor from the recipient.

Do not log raw credentials, tokens, or entire sensitive payloads. Caller-controlled field names and values also require safe formatting and bounds.

### 10.2. Monitor delayed changes as well

Repeated submissions of permission fields, cycling `targetRoleId`, changing tenant selectors, or misusing headers can be abuse signals.

Also monitor whether profiles, imports, or syncs altered assignments outside administrative endpoints. A delayed role-grant path might not surface in privileged APIs until the next token issuance.

Signals must be evaluated in context; integration bugs or outdated clients do not by themselves prove malicious intent.

## 11. Designs prone to creating privilege-escalation paths

| Design | Issue | Remediation direction |
|---|---|---|
| Taking actor role from body or query | Caller decides own permissions | Build actor from verified auth source and authoritative assignments |
| Binding profile directly to entity with roles | Unauthorized privileges written for later use | Dedicated self-service DTOs; explicit updates |
| Blocking only the string ADMIN | Fails to control other roles or actual capabilities | Authorize by role, scope, and action |
| Trusting internally named headers | Caller can self-set or bypass directly | Verify source and gateway-backend boundary |
| Only decoding tokens | Claims remain unverified | Verify the full authentication contract |
| Checking only that roleId exists | Does not prove assignment | Verify assignee, tenant, and validity |
| Using mutated target as actor | Input data self-validates the change | Separate immutable actor and target |
| Comparing numeric levels to grant all lower roles | Ignores scope and grant authority | Administrative policy over target, role, scope, and conditions |
| Trusting roles in messages as internal | Workers become privilege-granting paths | Preserve authoritative task backing and delegation model |
| Falling back to proposed role on policy error | Dependency failure opens escalation path | Never execute when mandatory bases are unavailable |

These controls must apply across every assignment-writing path and every principal-construction path. Protecting one controller is insufficient if an import or other adapter still feeds self-asserted data into authorization.

## 12. Testing role parameter tampering

### 12.1. Scenario matrix

| Scenario | Outcome to verify |
|---|---|
| STAFF adds role APPROVER to approval command | Grants no authority or valid decision from that field |
| Add `roles`, `isAdmin`, or `permissions` outside contract | Does not grant permissions via an alternate name |
| Permission field nested inside `user` object or metadata | Not merged into principal or assignments |
| Modify query, cookie, or header self-asserting role | Does not overwrite verified permissions |
| Send gateway-reserved header from external path | Not trusted as authoritative internal fact |
| Use token with claims failing verification contract | Does not construct actor from unaccepted claims |
| Claim shares role name but wrong app or tenant | Not mapped to current out-of-scope permissions |
| Select existing but unassigned role | Does not create activation |
| Select assigned role that expired or was revoked | Enforces validity properly; does not self-regrant |
| Admin in A switches to tenant B | Does not carry A's privileges into B |
| User allowed to grant roles in project X changes scope | Does not widen assignment beyond authority |
| Has permission to use a role but lacks permission to grant it | Cannot infer permission to assign to others |
| Has valid assignment-admin permission per policy | Permits right target role and scope; does not mechanically block because actor doesn't use that role |
| Self-register or edit profile with admin role | Does not persist unauthorized assignment |
| Edit target role definition to add privileges then assign | Definition-admin and assignment policies still govern combinations |
| Actor and target are the same account object | Does not use body-mutated role as permission basis |
| Two aliases or two sources have conflicting `selectedRoleId` | Detects ambiguity per contract |
| High-privilege service calls on behalf of under-privileged user | Does not pad user permissions with technical role |
| Message contains `executeAs SYSTEM` | Does not automatically switch to system identity |
| Same key but swapped `targetRoleId` or scope | Does not erroneously replay old command outcome |
| Token or cache holds stale role data | Behavior matches published update and revocation guarantees |
| Creator switches active role then self-approves | Segregation of duties still uses accurate identity and history |

Include positive cases to prove legitimate role selection or administration flows work within scope. The goal is blocking wrong authority sources, not banning every parameter named `role`.

### 12.2. Testing delayed self-escalation paths

An end-to-end case can do:

```text
Setup:
    A has only regular permissions in tenant T

Send:
    profile-edit or registration command adding a privileged role field

Check immediately:
    response obeys contract
    assignments and security attributes did not elevate privileges

Check later:
    new tokens or sessions do not inherit permissions from fake field
    workers and syncs do not create unauthorized assignments
    privileged actions remain blocked
```

Inspecting only the immediate response can miss persisted data affecting the next login.

Similarly, test imports or sync adapters if they can write the same attributes. Do not assume they share the same DTOs and configuration as the profile API.

### 12.3. Testing parser, mapper, and context boundaries

Send requests through the real ingestion path to verify:

- Out-of-contract fields at root and nested objects.
- Duplicate names prior to map collapsing.
- Aliases, casing, and encodings accepted by the parser.
- Conflicting values across query, body, and headers.
- Mappers updating target without touching actor.
- Context-construction paths taking no roles from DTOs.
- Gateway configuration handling self-asserted headers and direct access paths.
- Caches never treating proposed roles as proof of assignment.

A unit test constructing a valid `ActorContext` directly and calling the handler does not prove adapters build contexts safely.

### 12.4. Verifying the absence of changes

After a blocked escalation attempt:

```text
no new privileged assignment or activation
no out-of-authority membership or role definition changes
no fake role written to profile for later use
no new approval decision or execution
no changes to owner, tenant, or business state
no outbox events reporting grant or approval success
no new token issued with elevated privileges from self-asserted data
no false audit claiming the caller actually held the submitted role
```

Rejection logs or defense metrics may be recorded per policy. Pre-existing valid assignments and decisions must remain intact.

For transactions failing midway through role-administration steps, verify no partial grant state or generation mismatch with data sources remains.

### 12.5. Concurrency and context shifts

Key integration cases to test:

1. Assignment revoked while an action is processing.
2. User switches tenant while session or cache holds prior active role.
3. Two role-grant commands contend over the same target and scope.
4. Role definition changes while a grant command is being evaluated.
5. Role grant commits successfully yet response is lost.
6. Consumer redelivers a stale message or delegation info no longer meets policy.
7. Valid command arrives late after activation window expired.

Expectations must align with published check milestones and consistency levels. Do not assume a local transaction locks all external identity or policy sources.

## 13. Applied exercise

Design an order approval API and a role administration API for a multi-tenant system.

1. Identify which facts are derived from credentials, assignments, context, and commands.
2. Design the approval command DTO so it accepts no roles, approver, or limits from the client.
3. Describe how a valid role selector is checked without creating a new assignment.
4. Separate actor, target, and delegation relationships in the role-grant command.
5. Write policy constraints limiting target roles, tenant, scope, and duration an admin may grant.
6. Show how to prevent fake roles via profiles, gateway headers, messages, and caches.
7. Define behavior when a role has been revoked while a token remains unexpired.
8. Design audits separating proposed roles from actual assignments and decisions.
9. Write test cases for delayed self-escalation and actor confused with mutable target.

A trustworthy authorization mechanism must prove where a role came from, whom it belongs to, what scope it applies to, and whether it permits the specific action under evaluation. Client-submitted parameters express only intent or data; they may alter permissions only through an authoritative workflow and never automatically become the caller's own authority.
