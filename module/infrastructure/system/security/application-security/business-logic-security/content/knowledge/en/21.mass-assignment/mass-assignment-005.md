# Role field protection: protecting role fields from mass assignment

## 1. A profile edit can become a privilege grant

An API lets members change their display name. The backend receives JSON, maps all attributes onto the member entity, and saves it. The caller adds a `roles` or `isAdmin` field, even though the UI does not display those fields.

If the mapping mechanism applies them, the user can escalate their own privileges through an endpoint meant solely for profile editing.

**Mass assignment** occurs when caller-controlled data is bound en masse into objects or storage structures without properly restricting modifiable attributes. **Role field protection** is the practice of preventing fields that alter authority from being written through paths lacking the corresponding administrative authorization.

Example out-of-contract payload:

```http
PATCH /tenants/tenant-A/members/member-17/profile
Content-Type: application/json

{
  "displayName": "An",
  "roles": ["FINANCE_APPROVER"],
  "isAdmin": true
}
```

Being validly authenticated or permitted to edit one's own profile does not grant the caller permission to assign roles. Permission to edit an object and permission to edit every field of that object are two different things.

In business logic security, this vulnerability can open paths to self-approval, special price overrides, owner transfers, tenant escapes, or issuing payouts. Therefore, role protection must be placed at the input boundary, application layer, and data write path, rather than only in the UI.

## 2. Identify all fields that alter permissions

It is not only a field named literally `role` that is sensitive.

| Attribute group | Examples | Risk |
|---|---|---|
| Direct role | `role`, `roles`, `roleIds` | Self-granting or replacing roles |
| Permission/authority | `permissions`, `authorities`, `capabilities` | Bypassing roles to grant permissions directly |
| Privilege flags | `isAdmin`, `isStaff`, `canImpersonate` | Triggering privileged branches |
| Inheritance sources | Group ID, membership, or role bundle | Acquiring roles indirectly |
| Administrative scope | Tenant, department, wildcard scope | Expanding where permissions apply |
| Restrictive conditions | Limits, expiration date, restrictions, or auth requirements | Relaxing constraints on existing permissions |
| Approval basis | `approvedBy`, `assignmentStatus`, `overrideApproved` | Fabricating a grant decision |

Exact names vary by model. You must trace which attributes policies use to make authorization decisions, rather than looking only for a list of common names.

### 2.1. Fields looking like profile data can still be permission sources

If a policy automatically grants roles based on `accountType`, `employeeClass`, or a value in `settings`, letting users freely edit those fields can be equivalent to assigning roles.

This does not mean all profile changes are forbidden. You must identify which fields truly serve as authoritative data for access control and route them through protected flows.

Never use a display name or self-declared label as the source for determining special roles.

### 2.2. Removing or lowering a value can also alter permissions

Protection is not just blocking adding `ADMIN`. Removing someone else's role is an administrative operation; clearing restrictions, dropping an expiration date, or setting a control requirement to `false` can widen permissions.

`null` values, empty lists, absent fields, and defaults must have clear semantics. Never let them become a way to wipe constraints or trigger a broad-privilege fallback mode.

## 3. Why surface-level measures are insufficient

### 3.1. Hiding fields in the UI does not protect the API

Users control their own client and can send fields outside the form. Hidden fields, disabled buttons, or JavaScript omitting role-change functionality do not make payloads trustworthy.

TLS protects transport; it does not prove the caller is permitted to modify the submitted attributes.

### 3.2. Checking only user-edit permission is too broad

A support agent may be allowed to edit another member's display name without being allowed to grant financial approval roles. If a single `user:write` permission governs every attribute, that boundary disappears.

Similarly, a tenant admin is not by default allowed to grant platform admin roles, edit memberships in another tenant, or self-approve a sensitive assignment.

### 3.3. Hiding fields in the response does not prevent writing

Omitting `roles` from response JSON is an output data decision. It does not prove the input parser, form binder, or mapping layer rejects that field.

Conversely, a response can display valid roles so the user knows their permissions while still disallowing role edits through the profile endpoint. Read models and write contracts must be designed separately.

### 3.4. Private fields or annotations do not replace a full write-path contract

Setters, constructors, builders, reflection, custom deserializers, and mappers may have different assignment paths depending on the technology. Never conclude safety merely because a field is `private` or annotated in one layer.

A setting affecting only JSON does not necessarily protect form binding, imports, or internal mappers. A `readOnly` attribute in schema documentation is likewise effective only if the processing path enforces that exact contract.

Framework mechanisms can help, yet you must know which paths they protect and test at those boundaries.

## 4. Input allowlists and per-action DTO separation

### 4.1. Never use entities or response DTOs as update requests

A member entity may contain profile, roles, status, and tenant relationships. A response may expose additional data for administration.

Reusing that entire structure as a request allows every newly added field to inadvertently become a client-writable attribute.

Instead, the profile-editing endpoint uses a narrow DTO, for instance:

```java
record UpdateMemberProfileCommand(
        String displayName,
        String notificationLocale,
        long expectedVersion) {}
```

This example selects tenant-scoped profile attributes, granting no permission to modify roles, global account status, or other memberships.

### 4.2. Allowlists are safer than incomplete denylists

With an allowlist, only contract-declared fields enter the command. A new privileged field in the entity does not automatically become a valid input.

With a denylist such as "exclude `roles` and `isAdmin`," a new field `permissionBundleId` can be missed. A denylist can serve as an extra layer, yet should never be the entire write-restriction mechanism.

Allowlists must apply structurally, not just at the outermost object. A free-form `settings` or `metadata` map remains dangerous if internal data is used as authority or merged into a sensitive entity.

### 4.3. Choosing behavior for out-of-contract fields

Two designs can be chosen:

- Reject requests containing disallowed fields, with a clear contract error and no business updates.
- Ignore out-of-contract fields under a controlled compatibility mechanism, ensuring no downstream layer applies them.

This lesson's main example chooses to reject privileged fields on the profile endpoint. When choosing to ignore, tests must prove roles stay unchanged and the response does not lead the client to believe the field was applied.

Never catch a binder error and proceed to save an entity that was already partially modified before the error occurred.

## 5. Mapping and persistence must preserve the boundary

### 5.1. Avoid copying all attributes from the payload

The dangerous pattern typically looks like:

```text
read JSON into a map or wide entity
→ copy every matching attribute name onto user/member
→ save the entire object graph
```

Having authenticated the actor or checked ownership does not make the copy step safe. Explicit mapping from a narrow command to permitted changes is required.

### 5.2. Separate profile from authorization data where appropriate

Member profiles and role assignments can be managed by separate aggregates/repositories. The profile-edit repository updates only profile columns, never accepting role lists or persisting role relationships via cascade.

This reduces the chance that a wide entity save accidentally writes permission data. However, splitting tables alone is insufficient if a service can still use a request to write both tables without passing policy.

### 5.3. Overwriting with a stale permission snapshot is also a risk

A bug can occur even without the client directly sending a new `roles` field. A profile edit might load the entity with old roles while an administrator simultaneously revokes a role. If a mapper/cascade or relationship-rewriting mechanism applies the old snapshot on save, the revoked role can be restored.

Exact behavior depends on the ORM and mapping. Use narrow write paths and test practically, never assuming every `save` touches only what the UI intended to edit.

### 5.4. Narrow data update example

```sql
UPDATE tenant_member_profile
SET display_name = :validated_display_name,
    notification_locale = :validated_locale,
    version = version + 1
WHERE tenant_id = :authorized_tenant_id
  AND member_id = :member_id
  AND version = :expected_version;
```

The statement neither accepts nor updates roles. You must still verify profile-edit permission, tenant, input values, and affected row count.

This path does not replace the role-management API. It intentionally represents strictly the capability of the profile-editing command.

## 6. Nested data, PATCH, and aliases

### 6.1. Protect nested relationships as well

Example structures needing control per the actual model:

```json
{
  "profile": {"displayName": "An"},
  "memberships": [
    {
      "tenantId": "tenant-B",
      "roles": [{"id": "platform-admin"}]
    }
  ]
}
```

A nominally safe outer DTO is insufficient if it still contains a membership entity or map used by the binder to update sensitive relationships.

An existing role ID does not mean the caller may assign that role, to that subject, or within that tenant. Having an ORM attach an entity by ID is not an authorization check.

### 6.2. JSON Patch and Merge Patch require path-level authorization

If supporting path-based patches, never let the client replace the root object, replace memberships wholesale, or reach roles via an unauthorized path.

The allowlist must understand parsed path structures and supported operations. Overly broad prefix string matching can allow editing deep fields the endpoint never intended to expose.

For operations with a source like `copy` or `move`, check all involved paths per contract, not just the final target. Never use patch as an uncontrolled generic entity-update engine.

Merge Patch must also distinguish absent, `null`, empty objects, and empty arrays. Never allow replacing a role collection or clearing restrictions to be treated as ordinary profile editing.

### 6.3. Aliases and field names must share one consistent interpretation

Frameworks may support naming strategies or aliases for the same property. If the processing path accepts alternate names, protection must apply to the actual resolved property per contract.

Do not check only the string `isAdmin` at an outer layer while a downstream binder still accepts another alias. At the same time, do not assume arbitrary similar-looking strings are aliases: test against the configuration actually supported.

Duplicate JSON keys, repeated form parameters, or discrepancies between query and body must be rejected or governed by a unified rule. Never let the validator read one value while the mapper applies another.

### 6.4. Form binding and bulk APIs

If a form binder supports nested property paths or collections, restrict them accordingly. A field absent from the HTML form can still be submitted directly.

Batches must enforce the same write contract and per-object authorization. Never protect a single-item API and then let a bulk update accept arbitrary fields inside a map.

## 7. Java illustration for a safe profile-editing path

### 7.1. Adapter accepts a narrow command

The example assumes `profileInput.decodeStrict` enforces a schema with only `displayName`, `notificationLocale`, and `expectedVersion`, checks sizes, and handles ambiguous representations per contract.

```java
UpdateMemberProfileCommand command = profileInput.decodeStrict(rawBody);
ProfileReceipt result = profileService.update(
        routeTenantId, routeMemberId, command);
```

This is an illustrative contract, not a built-in parser API. Do not accept a command containing roles and merely hope the service ignores them.

Other entry points can construct the same command after validating their inputs. The critical invariant remains that this command and service lack the capability to alter permission data.

### 7.2. Service updates strictly within capability

```java
ProfileReceipt update(
        UUID tenantId,
        UUID memberId,
        UpdateMemberProfileCommand command) {

    ActorContext actor = identity.requireTenantActor(tenantId);
    DisplayName name = profileRules.requireDisplayName(command.displayName());
    LocalePreference locale = profileRules.requireLocale(
            command.notificationLocale());

    return transactions.required(() -> {
        MemberProfile profile = profiles
                .lockByTenantAndMemberId(actor.tenantId(), memberId)
                .orElseThrow(NotFound::new);

        profilePolicy.requireCanEdit(actor, profile);
        profile.requireVersion(command.expectedVersion());

        int changed = profiles.updatePresentationFields(
                actor.tenantId(), memberId, profile.version(), name, locale);

        if (changed != 1) {
            throw new Conflict("CONCURRENT_MODIFICATION");
        }

        ProfileReceipt result = new ProfileReceipt(
                memberId, profile.version() + 1, name.value(), locale.value());

        audit.appendProfileUpdated(actor, profile, result);
        return result;
    });
}
```

Dependencies are application components. Conditions that must be genuinely implemented:

- Actor and tenant come from verified context, not from roles or actor IDs in the body.
- `profilePolicy` checks permission to edit the exact profile in the tenant; self-edit permission does not open editing others.
- `MemberProfile` and the repository do not use request data to cascade role assignments or security state.
- Profile values are validated by the domain; never use display name or locale to infer privileges.
- Updates are conditional and check affected row count.
- Success audit and changes participate in the transaction per atomicity requirements; errors are never swallowed as success.
- Responses are constructed from authoritative results, never echoing request-declared role fields.

Changing a presentation attribute does not inherently alter permissions. If a system actually uses an attribute as an authorization source, that attribute is no longer suitable for editing via this narrow profile path.

### 7.3. Do not append a generic mapper at the end of the flow

A narrow DTO can be negated if the service retains the raw body and merges it back into the entity after processing the command. Likewise, custom field hooks or plugins must not apply out-of-contract properties.

The boundary must exist from parser to persistence, not solely in the method signature.

## 8. Legitimate role management flows must be separated

### 8.1. Roles can change, but must use the proper action

Protecting role fields does not mean roles are permanently immutable. The system can have dedicated commands:

```text
requestRoleAssignment
approveRoleAssignment
activateRoleAssignment
changeAssignmentScope
extendRoleAssignment
revokeRoleAssignment
```

These commands have explicit administrative DTOs and policies, never sharing `UpdateMemberProfileCommand`.

### 8.2. Administrative DTOs are still untrusted input

An admin submitting a role ID, subject ID, scope, or expiration date must still be checked:

- Are they authorized to administer this assignment type?
- Is the role in the catalog permitted for granting?
- Do the recipient and scope belong to the administered tenant/domain?
- Are limits, duration, and delegation capabilities valid?
- Is independent approval or a conflicting-role combination check required?

Having a DTO named `AdminUpdateUserRequest` does not automatically grant permission for every field. Holding a business role also does not by default grant permission to assign that role.

### 8.3. Protect indirect permission sources too

If editing `roles` is blocked yet users can arbitrarily add themselves to a privileged group, escalation remains possible. The same applies to editing role definitions, permission bundles, or inheritance relationships.

Apply the same governance model across all paths that alter effective permissions. Do not restrict reviews to a single `role` column.

### 8.4. Do not allow self-confirming approvals via fields

`assignmentStatus = ACTIVE`, `approvedBy`, or `overrideApproved = true` from a request cannot replace stored approval decisions.

If maker–checker is required, verify proposer/approver by policy identity and scope, including secondary accounts and delegations. Input data must never self-assert that independence conditions were met.

## 9. Account registration, tokens, imports, and internal services

### 9.1. Initial roles must be determined by server workflows

Registration APIs should not accept a full entity and apply arbitrary `role` values. The server selects initial state and roles per registration policy.

A tenant-creation flow may intentionally grant admin rights on the new tenant to an eligible founder. That is the outcome of a designed workflow, not the ability to pick any platform role in the body.

### 9.2. Token issuers must not sign self-declared privileges

If the server mints tokens from unverified roles in a request, callers can receive validly signed tokens carrying false authority.

Permission claims must be generated from authoritative sources within the right tenant/context. Verifying signatures on subsequent requests does not fix the server having signed unauthorized roles.

Conversely, tampering with token JSON grants no privileges if verification works properly. Do not confuse token protection with protecting the data paths used to issue tokens.

### 9.3. Imports or syncs are not permitted to write every field by default

CSVs, provisioning jobs, or service APIs need dedicated contracts for manageable data. A source that only updates profiles must not arbitrarily assign roles simply because the file includes that column.

For sources authorized to sync groups/roles, mappings and scopes must be verified. Never map an arbitrary external name into a privileged role without authoritative configuration.

### 9.4. Broad service credentials do not replace initiator permissions

A service with multi-tenant write rights must not be used to execute arbitrary role changes indirectly submitted by a client. Preserve verified initiator source, command type, tenant, and delegation basis.

Never fall back to "internal service is allowed everything" when a valid role request is missing. Missing mandatory data must block or route to an explicit handling flow.

## 10. Rejection, transactions, caches, and audit

### 10.1. Error contracts must not hide partial updates

Under the strict design in the example, a profile payload containing forbidden role fields must be rejected per contract without modifying profile or permissions as a silent partial success.

Applications can return `400` for out-of-contract fields. For a structurally valid role command lacking authorization, `403` or `404` may be used per disclosure policy. Never return stack traces or private role details of another tenant.

If using the ignore-unknown-fields approach, responses must accurately reflect what was applied; never echo client-declared roles as saved data.

### 10.2. Transactions do not replace allowlists

A transaction can atomically commit an unauthorized privilege escalation if the mapper already accepted the data. Prevent assignment at the command boundary and verify policy before writing.

Conversely, when a violation is detected after an earlier processing step inside a transaction, errors must roll back writes requiring atomicity. Never catch an exception and still commit a mutated entity.

### 10.3. Valid permission changes must update related replicas

Permitted role flows must manage authority versions, cache invalidation, and token validity as committed. The profile endpoint should have no path altering roles while bypassing those steps.

If prior unauthorized permission tampering is discovered, blocking future mass assignment is insufficient. Investigate existing assignments, tokens/caches, and related impacts through authorized procedures.

### 10.4. Audit distinguishes profile edits from permission changes

Record the actual actor, tenant, target object, action type, and modified fields. For roles, capture before–after role/scope/duration along with the basis for granting, modifying, or revoking.

For blocked payloads, privileged field names/paths and reason codes can be recorded within appropriate bounds without storing full tokens, credentials, or sensitive payloads.

Rejection audits need mechanisms that are not lost when business transactions roll back. Logging failures must never become a reason to let role fields pass through.

## 11. Testing role field protection

### 11.1. Scenario matrix

| Scenario | Expectation |
|---|---|
| Add `role`, `roles`, or role ID to profile update | Permission data unchanged; outcome matches contract |
| Add privilege flags or direct permissions | Does not bypass blocking of `roles` field |
| Send roles inside nested membership/object | No unauthorized cascading changes |
| Use aliases actually supported by binder | Protects the same property, not just one string name |
| JSON Patch replacing root, role path, or membership collection | Does not exceed allowlist by operation/path |
| Null, empty array, or omitting expiration/restriction | Does not clear protective constraints outside authority |
| Non-ADMIN role that is still sensitive | Does not block only one specific role value |
| Support staff edits someone else's profile with roles | Profile-edit permission does not open role administration |
| Tenant admin requests platform role or another tenant's scope | Blocked per administrative authority |
| Body declares approver or status ACTIVE | Does not alter authoritative decision |
| Registration includes privileged role | Initial role follows server policy, not body |
| Response DTO with roles sent back as request | Does not turn read fields into writable fields |
| Import/profile sync has out-of-contract role column | Does not grant rights just because source included data |
| Change group/role bundle via another endpoint | Not an unprotected indirect privilege-granting path |
| Role revoked concurrently with profile edit | Profile save does not restore stale permission snapshot |
| Duplicate JSON keys/parameters | Validator and mapper do not apply two differing values |
| Valid payload editing only allowed profile fields | Succeeds; permissions remain unchanged |
| Valid role command from properly scoped admin | Dedicated administrative flow still works |

### 11.2. Inspect actual permission sources, not just responses

After the request, inspect role assignment tables/aggregates, direct permissions, groups, and related security attributes. A response omitting roles does not prove roles were not modified.

Privileged actions can be tested using an appropriate authentication context. Do not rely solely on an old token to conclude permissions did not change, because roles in the DB may have escalated while the old token does not yet reflect it. Inspect both current permission sources and new sessions as designed, without forging tokens yourself to replace that check.

### 11.3. Test combinations of valid and privileged fields

Submit both a valid `displayName` and a forbidden `roles` field. Under a strict contract, the entire command must be rejected as designed, with no partial updates. Under an ignore contract, only allowed fields may change and permissions must stay intact.

Expectations must be specific to the chosen API, never accepting any status as long as the test throws no error.

### 11.4. Regression when entities change

When adding a new field affecting authorization, verify it does not automatically become an input on existing endpoints. This is why narrow commands and explicit mappings beat copying entire entities while maintaining denylists.

Test APIs through the application's actual parser/binder to catch aliases and nested structures. For cascades, transactions, and profile–role races, integration tests against the deployed mapping/database are more meaningful than unit testing DTOs alone.

Do not assert merely that a validator was invoked. What must be proven is that effective permissions cannot be altered through a path meant only for regular data edits.

## 12. Role field protection self-review

Before finalizing a user/member update endpoint, answer:

1. Which fields does the endpoint allow editing, for whom, and in which tenant?
2. Does the request DTO contain entities, response models, or maps capable of carrying permission data?
3. Beyond direct roles, which fields alter permissions, scope, limits, or protective conditions?
4. Does the allowlist cover nested structures, PATCH, and actually supported aliases?
5. Can mappers, hooks, and persistence rewrite out-of-command fields or stale role snapshots?
6. Do registration, import, token issuer, and internal service flows uphold the same trust boundaries?
7. Does role administration have separate commands, policies, approvals, and audits?
8. Do groups, role definitions, and inheritance open an uncontrolled indirect privilege-granting path?
9. Does rejection genuinely leave permissions unchanged without partial commits out of contract?
10. Do tests inspect actual permission sources as well as valid profile/role flows?

Role field protection means every authority change flows strictly through an authorized action validated with exact semantics. A profile-edit request must stay within its capability, even when callers supply extra fields, nested structures, or data that automatic mapping mechanisms could interpret.
