# Sensitive field exclusion: excluding sensitive fields from mass binding flows

In the **Mass Assignment** chapter, sensitive field exclusion is the practice of preventing data from untrusted sources from being bound directly into attributes that the caller has no authority to control. Those attributes include not only passwords or secrets; they can also be tenant, personal identity, roles, verification evidence, business state, or permission versions.

In the business logic security module, an overly broad data copy can turn profile editing into administrative privilege, note-taking into approval authority, or draft creation into payment confirmation. Sensitive field exclusion must be enforced end-to-end across the input schema, mapping, domain service, and persistence step, alongside object-level permissions, transactions, and idempotency.

This lesson uses the example of a user updating their own account profile. The goal is to accept only permitted changes while security attributes continue to be managed by authoritative flows.

After this lesson, you will be able to:

- Identify write-sensitive fields, even when their values are not secrets.
- Design an allowed input field set instead of relying on an incomplete denylist.
- Separate read DTOs, write DTOs, and entities to reduce unintended assignment.
- Protect nested attributes, PATCH, aliases, and default values.
- Test sensitive data and before–after side effects of a request.

## 1. A profile edit request can become a privilege change

Suppose an endpoint lets users edit their display name and language:

```http
PUT /accounts/me/profile
Content-Type: application/json

{
  "displayName": "An",
  "locale": "vi-VN",
  "expectedVersion": 7,
  "roles": ["TENANT_ADMIN"],
  "tenantId": "tenant-other",
  "personId": "person-other",
  "emailVerified": true,
  "locked": false,
  "authzEpoch": 0
}
```

An unsafe implementation:

```text
account = load the currently logged-in user's account
copy all attributes from body into account
save account
```

Permission to edit the exact account was checked, yet attribute-level permissions were not. The caller can be properly authenticated and still modify fields beyond their authority.

`personId` is especially easy to overlook because its name does not resemble a permission. If it is used to check whether a person is self-approving or self-granting privileges, allowing it to be modified can break separation-of-duties constraints.

Mass assignment is an issue along the data path from input to effective attributes. It can appear via binders, mappers, merges, reflection, imports, or constructing an entity from a shared request object.

## 2. Write-sensitive differs from read-secret

A field may not be secret yet still must not be freely updated by the client.

| Field group | Examples | Risk if assigned from standard input |
| --- | --- | --- |
| Identity and scope | `id`, `tenantId`, `personId`, `ownerId` | Changes target object, organization, or authorization basis |
| Permissions and policy | `roles`, `permissions`, `riskOverride`, `mfaRequired` | Escalates privileges or disables protective conditions |
| Verification evidence | `emailVerified`, `verifiedBy`, `verifiedAt` | Self-declares that a verification flow completed |
| Business state | `status`, `approvedBy`, `paymentStatus` | Skips workflow steps and fabricates evidence |
| Derived values | `total`, `discountAmount`, `creditLimit` per model | Alters server-managed results or limits |
| Stored secrets and credentials | `passwordHash`, integration keys | Replaces credentials out-of-band or exposes secrets |
| Data lifecycle | `deletedAt`, lock flags, activation flags | Unauthorized restore, unlock, or deletion |
| Authoritative metadata | `createdBy`, `createdAt`, `authzEpoch`, stored version | Corrupts history, revocation mechanisms, or concurrency control |

Classification must be based on how the system uses the field, not merely on keywords in the name. A new field named `trustedSource` can open a check-bypass branch despite not appearing on an old denylist.

Read permissions and write permissions must be separated. A user may be allowed to view their current roles without being allowed to submit roles back for updates. Conversely, a password-change flow may accept a new password while never returning or directly accepting the stored hash value.

## 3. The boundary to protect runs from input to side effects

A processing path typically has multiple steps:

```mermaid
flowchart TD
    A["HTTP, import file, or message"] --> B["Parser and binder"]
    B --> C["DTO or intermediate object"]
    C --> D["Mapper, merge, or copy"]
    D --> E["Entity and nested relationships"]
    E --> F["Domain service, listeners, and rule checks"]
    F --> G["Database, outbox, and external systems"]
```

Excluding a field at one step is insufficient if it is reintroduced at another. For example, the main DTO lacks `roles`, yet the mapper also merges an `extraProperties` map into the entity; the caller still has a path to alter privileges.

Do not copy data first and restore forbidden fields afterward:

```text
oldRoles = account.roles
copyAll(body, account)
account.roles = oldRoles
```

In between, business logic or listeners may already have used the new value. For child objects or collections sharing references, keeping an old variable may also fail to produce an independent copy for restoration.

A more verifiable approach is never placing disallowed fields into the command and never binding them from input in the first place. Any remaining sensitive changes must be consequences deliberately established by the domain service.

## 4. The allowed field set is the primary contract

For the example profile endpoint, inputs consist only of:

```text
displayName
locale
expectedVersion
```

`expectedVersion` is a comparison condition for the version the user viewed. It is not a new version value to overwrite the record.

A denylist such as:

```text
do not copy roles, passwordHash, tenantId
```

can miss `personId`, `emailVerified`, a nested attribute, or a new field added later. If every other attribute is copied by default, each entity expansion can inadvertently expand API privileges.

An allowlist has the opposite semantics: only attributes defined for this command enter the mapping. Adding fields to an entity does not cause input to automatically gain additional capabilities.

Exclusion lists at binders or mappers can still serve as an additional layer. However, a single shared denylist should not serve as the entire policy for all endpoints and roles.

In the illustrative contract, unsupported fields are rejected before updating. A product may choose to ignore unknown fields in certain APIs for compatibility reasons, yet must ensure they take no effect and do not lead the client to believe sensitive changes were accepted. Whichever approach is chosen, the specific behavior must be tested.

## 5. Separate read DTOs, write commands, and storage models

Three models carry different responsibilities:

| Model | Purpose | What to avoid |
| --- | --- | --- |
| Response DTO | Returns data the caller is allowed to read | Using verbatim as the update contract |
| Input command | Expresses permitted proposed intent | Containing all columns of the entity |
| Entity or storage model | Holds business data and metadata | Being bound directly from the request |

For example, a response may display `emailVerified` so the user knows their status. That field should not appear in the name-and-language edit command simply because both models relate to accounts.

Creation and update paths may also need different commands. When creating an account, the server assigns the tenant, linked identity, initial state, and appropriate metadata. Do not let a single shared DTO accept all fields and expect default values to always remain safe.

A type named `SafeDto` provides no guarantee if it contains open maps, child entities, or mechanisms that automatically copy all same-named attributes. You must examine the actual set of data that can flow through it.

## 6. Java illustration: preparing a narrowly scoped profile change

The snippet uses Java 16+ records. `ActorContext` is built from verified authentication context and current policy; `AccountGuardSnapshot` is loaded from server data. The controller accepts only `UpdateProfileCommand` per the defined schema.

```java
import java.util.Objects;
import java.util.Set;
import java.util.UUID;

record UpdateProfileCommand(
        String displayName,
        String locale,
        long expectedVersion) {
}

record ActorContext(
        UUID tenantId,
        UUID accountId,
        boolean active,
        boolean mayEditOwnProfile) {
}

record AccountGuardSnapshot(
        UUID tenantId,
        UUID accountId,
        boolean locked,
        long version) {
}

record AuthorizedProfileChange(
        UUID tenantId,
        UUID accountId,
        long expectedVersion,
        String displayName,
        String locale) {
}

final class ProfileUpdatePolicy {
    private static final Set<String> SUPPORTED_LOCALES =
            Set.of("vi-VN", "en-US");

    private ProfileUpdatePolicy() {
    }

    static AuthorizedProfileChange prepare(
            ActorContext actor,
            AccountGuardSnapshot account,
            UpdateProfileCommand command) {
        Objects.requireNonNull(actor);
        Objects.requireNonNull(account);
        Objects.requireNonNull(command);

        require(actor.active() && actor.mayEditOwnProfile(),
                "PROFILE_UPDATE_NOT_ALLOWED");
        require(Objects.requireNonNull(actor.tenantId())
                .equals(account.tenantId()), "TENANT_MISMATCH");
        require(Objects.requireNonNull(actor.accountId())
                .equals(account.accountId()), "ACCOUNT_MISMATCH");
        require(!account.locked(), "ACCOUNT_LOCKED");
        require(command.expectedVersion() == account.version(),
                "VERSION_CONFLICT");

        String name = Objects.requireNonNull(command.displayName()).strip();
        require(!name.isEmpty() && name.length() <= 100,
                "INVALID_DISPLAY_NAME");
        require(command.locale() != null
                && SUPPORTED_LOCALES.contains(command.locale()),
                "UNSUPPORTED_LOCALE");

        return new AuthorizedProfileChange(account.tenantId(),
                account.accountId(), account.version(), name, command.locale());
    }

    private static void require(boolean valid, String code) {
        if (!valid) {
            throw new IllegalArgumentException(code);
        }
    }
}
```

The two locales and length limit are illustrative policies. Real applications must use actual contracts and appropriate error mapping; name validation does not replace context-aware output handling when rendering.

The types exclude `roles`, `personId`, `emailVerified`, `passwordHash`, or `authzEpoch`. The result expresses strictly the two edited profile fields, along with server-established scope and version precondition.

The example does not configure a JSON library. The HTTP layer must still enforce schema, unknown fields, duplicate keys, and size limits. Never bind client input into `ActorContext` or `AuthorizedProfileChange` just because those records exist.

## 7. The persistence step also updates only allowed columns

An SQL statement updating the profile might be:

```sql
UPDATE user_account
SET display_name = :validated_display_name,
    locale = :validated_locale,
    version = version + 1
WHERE tenant_id = :authorized_tenant_id
  AND id = :authenticated_account_id
  AND version = :expected_version
  AND locked = FALSE;
```

Role columns, identity mappings, and verification evidence have no place accepting values from this command. If metadata such as `updated_at` or `updated_by` exists, the server assigns it from authoritative context.

You must verify that exactly one row was updated. Zero affected rows could indicate a conflict, changed state, or object no longer in scope; do not treat that as success and return the client's body as saved data.

Overall flow:

```text
parse input against schema and supported field set
verify actor and tenant scope

BEGIN TRANSACTION
  load account within permitted scope
  verify object permission, state, and version
  prepare permitted changes and validate values
  conditionally update strictly the command's columns
  write audit and required related data
COMMIT

build response per read permissions, do not serialize entire entity
```

If using an ORM, verify that the actual mapping and save statement preserve the same semantics. A method named `updateProfile` guarantees no safety if internally it still copies a full entity received from the request.

## 8. Nested attributes and collections must not open a backdoor

An account class that does not accept `roles` directly can still be modified through another structure:

```json
{
  "preferences": {
    "locale": "vi-VN",
    "security": {
      "mfaRequired": false
    }
  },
  "membership": {
    "roleIds": ["TENANT_ADMIN"]
  }
}
```

If an endpoint supports preferences, use an input type containing only permitted preference fields. Do not reuse a configuration entity that also contains security sections or an arbitrary map and merge the whole object.

For collections, evaluate permissions to add, edit, and remove elements. Replacing an entire membership array can implicitly remove limits or add an administrative relationship even though the request lacks a single field named `isAdmin`.

Referenced IDs also require permission checks. Allowing edits to `addressId` does not mean attaching someone else's address; allowing selection of a workgroup does not mean adding oneself to a high-privilege group.

Protecting only top-level attributes with a name list will not cover nested paths supported by the binder. Clear schemas and mappings are needed for each nested structure, or separate business commands for sensitive changes.

## 9. PATCH, null, and default values can alter excluded fields

With partial updates, distinguish:

```text
field not sent
field sent with null
field sent with false, 0, or empty string
```

A mapper might turn unsent fields into default values and copy them onto the entity. For instance, roles get set to an empty set, a lock flag becomes false, or verification timestamp becomes null even though the user never requested changing them.

Sensitive field exclusion is not merely ignoring values present in the payload; it also means ensuring the update path does not accidentally write default values into out-of-scope attributes.

For a nested object, replacing the entire object from a DTO can lose metadata absent from the DTO. Update only the permitted attributes on a candidate state, or define a full-replacement action with explicit consequences.

If the API supports generic patching, inspect every operation and path, including remove, copy, move, or test. Do not allow copying from a secret field to a public field, and do not let removing a required attribute drop the system into a less-protected default branch.

The `PUT /accounts/me/profile` example in this lesson treats name and locale as the full content of the profile resource. To support PATCH modifying a single field, a model representing field presence and validating the resulting state under a separate contract is required.

## 10. Fields excluded from input can still be legitimately modified by the server

Sensitive field exclusion does not mean every sensitive field must be permanently immutable in all situations. It means the client must not directly dictate them through an unauthorized flow.

For example:

| Valid command | Client-proposed data | Server-established consequence |
| --- | --- | --- |
| Request email change | New email per contract | Initiates verification flow and does not auto-mark new email verified |
| Complete email verification | Valid proof matching account and purpose | Sets verified status per check result |
| Change password | New password and required proof per policy | Computes hash and updates security metadata |
| Approve proposal | Approval intent, version, and required data | Records approver, timestamp, and server-side snapshot |
| Change authorized role | Role and target within administrative scope | Increments permission version, logs audit, and emits revocation or grant events |

If changing contact information invalidates a prior verification, the domain service can actively reset the verification evidence per policy. That differs from letting the client send `emailVerified=true` to pick the outcome itself.

Consequently, tests must distinguish "not directly assigned from input" from "never modified." Valid derived changes must have clear causes and rules, never appearing due to a default mapper.

## 11. Administrative functions require separate commands and permissions

An administrator may be allowed to change roles, yet that does not make every account field arbitrarily editable.

Instead of one giant DTO used by both users and admins, separate:

```text
UpdateOwnProfile
RequestEmailChange
ChangePassword
AssignRole
LockAccount
LinkPersonIdentity
```

Each command has its own field set, object permissions, scope, guards, and audit. For instance, someone granted role management in tenant A must not manage accounts in tenant B or self-assign a role outside their delegated catalog.

Changing personal identity mappings can affect self-approval rules. Disabling strong authentication requirements can affect privileged operations. These are changes requiring proportionate policy, not side fields of a profile form.

If there is a special import or recovery path, isolate it behind a clearly authorized boundary. Never use `isAdmin` or `trusted=true` supplied by the request itself to toggle full-entity copying mode.

## 12. Serialization and deserialization settings must be understood per direction

An attribute absent from response JSON does not prove it is not accepted on write. Depending on the binder and configuration, rules for hiding output, read-only, write-only, or ignoring input can carry different meanings.

Verify separately:

- Whether the field is read from the body.
- Whether it has supported aliases or nested paths.
- Whether forms, query strings, and JSON pass through the same mechanism.
- Whether global configurations, mixins, or custom mappers alter behavior.
- Whether another endpoint reuses the entity under a different configuration.

Do not treat the absence of a public setter as sole proof. Some object-construction mechanisms can use constructors, reflection, or configured field access. What matters is which changes the actual input paths can produce.

Annotations or binder settings can support defense, yet narrow command contracts and explicit mappings are generally easier to review than a web of hidden exclusions.

For duplicate parameters or names with multiple representations, parser and binder must share the same interpretation. Do not let a check layer strip `roles` while an alias or alternate path still gets mapped onto the same security attribute.

## 13. Secondary APIs, imports, and workers need the same principles

Mass assignment can return through another path after the primary API is fixed:

| Channel | Common risk |
| --- | --- |
| Bulk API | An entity DTO is reused across multiple accounts |
| CSV or spreadsheet import | Columns matching attribute names are auto-assigned |
| Mobile API | Broader contract than web and accepts internal flags |
| Support tools | Allows direct editing of all fields for quick handling |
| Worker or consumer | Trusts payload simply because it came from a queue |
| External system sync | Authenticated source yet lacks authority to decide all attributes |

A source authoritative for one field is not necessarily authoritative for another. A service updating display names does not automatically gain authority to change roles or tenant mappings.

Workers must verify the source, job type, and scope, then invoke the appropriate business command. A service's technical write permission does not replace authority to dictate payload values.

For bulk operations, check every object and every field. One valid account in a batch does not grant permission to modify other accounts; clearly define all-or-nothing vs. per-item results without letting forbidden items change silently.

## 14. Versions, revocation, and idempotency must still be preserved

Excluding sensitive fields from input does not solve all concurrency conflicts. After checking that an account is unlocked, an administrative request may lock it before the profile is saved.

Appropriate locks, versions, or conditional updates are required so stale decisions outside the contract are not used. Saving a stale full entity can also overwrite security changes just committed in another thread, even when the client sent none of those fields.

Client `expectedVersion` is a comparison condition. New version, permission epoch, and revocation metadata are established by the server. Never bind old or lower values directly and break change detection.

If a command has side effects requiring idempotency, the fingerprint must accurately reflect the allowed fields and true intent. A payload containing unsupported fields must be handled per schema before taking effect.

Retrying a completed command must not emit extra grant events or verification flows outside policy. Conversely, an idempotency key does not grant permission to modify a sensitive field simply because the key was once validly used for another command.

Replaying an old result must still enforce current read permissions; do not return a full entity containing secret data merely because it was stored in the idempotency record.

## 15. Sensitive field exclusion test matrix

First, include a control case for a valid profile update. Then add each field group to the same otherwise-valid request to verify the exact boundary.

| Test case | Guarantee to hold |
| --- | --- |
| Send only valid name, locale, and version | Only allowed profile fields and server metadata change |
| Additionally send `roles` or `permissions` | Permissions unchanged; response follows chosen schema |
| Send `tenantId`, `personId`, or `id` | Scope or identity basis unchanged |
| Send `emailVerified=true` or verifier info | No forged verification evidence created |
| Send `locked=false`, `deletedAt=null` | No unlock or restore outside specialized commands |
| Send `authzEpoch`, stored version, or creation history | Authoritative metadata not overwritten |
| Send `passwordHash` | Credentials not altered through profile flow |
| Send nested membership or security structures | Not modified via an alternate path |
| Send aliases, duplicate names, or multiple parameter sources | No discrepancy between check layer and assignment layer |
| Omit disallowed fields where mapper has default values | Sensitive attributes not accidentally overwritten |
| Caller has permission on another account but lacks field permission | Does not infer full-entity edit permission |
| Out-of-scope account or tenant | No data altered despite valid field set |

Do not inspect only the HTTP status code. Independently query security attributes before and after in the test environment, check effective permissions, and monitor relevant operations or outbox records.

For secret values in fixtures, compare in ways that do not expose them in reports or logs. A test printing the entire entity to prove it stayed unchanged can itself create a data-leakage issue.

## 16. Regression testing when entities and configurations change

One danger of denylists is that new fields automatically become bindable inputs. When adding an attribute like `riskOverride`, verify:

- The profile API does not automatically accept or apply the new attribute.
- Changing response DTOs does not drag write capabilities along.
- Mappers, imports, and secondary endpoints do not automatically open copy paths.
- Nested types, aliases, or child structures do not let the field pass under another name.

Concurrency and failure cases to include:

| Scenario | What to verify |
| --- | --- |
| Profile update concurrent with account lock | Does not overwrite lock flag or bypass guards out-of-contract |
| Update from stale snapshot after role change | Does not restore old roles or epoch |
| Error after mapping preparation but before commit | Leaves no partial data or unauthorized side effects |
| Two updates at the same version | Conflict detected as designed, never silently overwritten |
| Retry or batch send with sensitive payload | Creates no bypass path via another parser or service |
| Serialization settings changed | Secret attributes stay hidden and read-only attributes do not become writable |

Oracles should check the actual change set against the command's permitted set. Account for valid server-managed metadata; do not require every byte of the record to stay immutable when a valid command must increment version or update timestamp.

Cases relying on transactions or ORMs require integration tests with the appropriate storage mechanism. Mocking a mapper that copies only two fields does not prove the real endpoint uses that mapper or that no other copy path exists.

## 17. Errors, audit, and observing out-of-contract assignment attempts

Responses can use a stable code like `UNSUPPORTED_FIELD` or an appropriate permission error. There is no need to list every protected attribute name unknown to the caller or return the entity to explain why it cannot be edited.

Audit should capture:

```text
verified actor and tenant
target object, command type, and relevant version
names of allowed fields modified
server-established metadata and business consequences if any
committed result or rejection reason category
appropriate operation and correlation ID
```

Distinguish a blocked attempt to submit `roles` from an authorized administrative role change. Both may mention the same attribute, yet only the latter creates a valid change.

Do not log full inputs by default. A blocked payload might contain passwords, tokens, or secrets accidentally sent by the caller. Prioritize offending field groups, identifiers, and minimal information needed for investigation.

Monitor submissions of server-managed attributes, unusual nested paths, or requests from older clients. These signals help detect integration bugs or abuse; assignment prevention must still execute right before data takes effect.

## 18. How to apply sensitive field exclusion to an endpoint

1. List all entity attributes and assess the impact of a caller setting each value directly.
2. Define the input field set per command, separated from read DTOs and storage models.
3. Choose how to handle unsupported fields, aliases, duplicate parameters, and nested structures under a clear contract.
4. Explicitly map only allowed fields; never copy all and then restore forbidden fields.
5. Keep identity, tenant, permissions, evidence, state, and metadata from authoritative sources.
6. Let domain services actively produce valid sensitive consequences instead of accepting client-supplied results.
7. Save exact columns alongside object, state, and version guards within a consistency boundary.
8. Cover imports, workers, mobile, bulk, and administrative tools under the same principles.
9. Test before–after change sets and add regression tests whenever entities or binding configurations change.

Sensitive field exclusion works when unauthorized data can never automatically become an effective attribute. Narrow command contracts, explicit mapping, and controlled persistence preserve that boundary even as account models grow with more security data.
