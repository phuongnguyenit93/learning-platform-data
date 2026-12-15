# Mass assignment

## 1. Mass assignment is a property-level write authorization flaw

Mass assignment occurs when an application accepts client-supplied properties and automatically assigns them to internal objects without adequately controlling which properties the caller is allowed to modify. The issue is not that a request contains many fields; the issue is that input data dictates changes exceeding business authorization.

Suppose a learner may edit their display name and timezone. The account entity simultaneously holds `role`, `tenantId`, `emailVerified`, and `accountLocked`. If the API binds the request directly to the entity or copies all matching-named properties, the learner can send extra fields absent from the UI. A completely type-valid value, such as `emailVerified: true`, is still an unauthorized change.

OWASP recommends input DTOs containing only modifiable fields or explicit allowlists during binding; these controls must still pair with object-level and operation-level authorization. [OWASP: Mass Assignment Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Mass_Assignment_Cheat_Sheet.html).

In the security requirements module, the question to specify is not merely "who is this endpoint for?" but also: for that exact object, state, and operation, which properties is the caller allowed to read, set, clear, or modify?

After this lesson, learners need to build field-level write permission matrices, select appropriate DTO boundaries, and write criteria proving sensitive fields remain intact under out-of-contract requests.

## 2. A valid JSON request can still exceed permissions

Request intended by the profile edit screen:

```http
PUT /api/v1/me/profile
Content-Type: application/json

{
  "displayName": "Lan Nguyễn",
  "timezone": "Asia/Ho_Chi_Minh",
  "emailNotifications": true
}
```

A custom client can add the following fields even though the UI lacks corresponding inputs:

```json
{
  "displayName": "Lan Nguyễn",
  "timezone": "Asia/Ho_Chi_Minh",
  "emailNotifications": true,
  "role": "TENANT_ADMIN",
  "emailVerified": true,
  "tenantId": "another-tenant",
  "accountLocked": false
}
```

This is a test example for systems authorized for assessment, not a change to make inside the learning module. What must be observed is storage state and business effect: did the role change, was the verification flag set, or did the data move to another tenant?

An API might return an error yet have already persisted partial changes beforehand. Conversely, an API ignoring out-of-schema fields might return success without altering sensitive fields. Thus, an HTTP status code alone does not prove the presence or absence of mass assignment; you must verify both the contract and post-processing state.

### 2.1. Things that are not write-permission barriers

Hiding fields from a form only limits the standard UI. Checking that a user is logged in only establishes identity. `@Valid` can verify data meets constraints, yet a valid role value still may not be allowed for that user to set. Output escaping also does not prevent the server from saving an unauthorized property.

These controls are useful for their respective duties. Field write permissions must be expressed through input contracts and server-side business logic.

## 3. Distinguish three authorization levels

| Level | Question | Violation example |
| --- | --- | --- |
| Action or function | Is the caller allowed to perform this action? | Learner invokes an admin role-granting operation |
| Object | Is the caller allowed to act on this exact account or course? | Editing someone else's profile by changing the ID |
| Property | Within an allowed object, which fields may change? | Editing one's own profile while setting `emailVerified=true` |

Mass assignment usually relates to the property level, yet can break object scope if `ownerId` or `tenantId` is read from the body. A DTO lacking `role` is still insufficient if the endpoint permits editing any account without object-level authorization checks.

OWASP API3:2023 Broken Object Property Level Authorization covers both exposing unauthorized properties and allowing unauthorized modification of sensitive properties; mass assignment sits on the write side of this issue. [OWASP API Security: API3:2023](https://api-security.owasp.org/editions/2023/en/0xa3-broken-object-property-level-authorization/).

In learning portal design, check all three levels in a clear order: is the operation granted, which object is in scope, and is the set of field mutations permitted. Do not infer permission to edit all properties simply because an entity was loaded.

## 4. Build a write-permission matrix before choosing annotations

For a profile feature, a sample matrix might look like:

| Field | Learner editing own profile | Organization admin | Finalized change source |
| --- | --- | --- | --- |
| `displayName` | Yes, within content limits | Yes via separately authorized operation | Operation-specific DTO |
| `timezone` | Yes, supported zone | Yes if business permits | DTO and domain validation |
| `emailNotifications` | Yes, explicit choice required | Not automatically inferred from admin rights | Account owner's preference |
| `role` | No | Only dedicated role-granting operation, within organization scope | Authorization service |
| `emailVerified` | No | Not via profile edit | Email verification flow |
| `accountLocked` | No | Only dedicated lock/unlock operation | Account admin service |
| `tenantId` | No | Not via profile edit | Server-established organization context |
| `createdAt` | No | No | Server and storage |
| `version` | Not written directly | Not written directly | Concurrency control mechanism |

This is an illustrative policy, not a mandatory matrix for every platform. For instance, permission to edit another person's notification settings might differ by product; if granted, it must have justification and a dedicated operation, rather than emerging implicitly from an overly broad DTO.

Each "yes" cell needs attached conditions. Can a locked user still edit their profile? Can an admin edit accounts in another tenant? Does changing a role require step-up authentication or self-escalation prevention? Those conditions belong to the business contract, not the binder mechanism.

## 5. Separate request DTO, domain model, and response DTO

A verifiable design uses three purpose-built models:

```text
UpdateMyProfileRequest
  displayName
  timezone
  emailNotifications

UserAccount (domain and storage)
  userId, tenantId, displayName, timezone, emailNotifications,
  role, emailVerified, accountLocked, createdAt, version

MyProfileResponse
  displayName
  timezone
  emailNotifications
```

The request DTO omits `role` because profile editing is not a permission-granting operation. Response DTOs must not be mechanically reused as request DTOs: a field a user may view, such as email verification status, is not necessarily one they may set.

Similarly, do not share one common DTO for registration, self-profile editing, and account administration simply because all three touch `UserAccount`. When permissions change, the input contract changes too.

Mapping from DTO to domain must explicitly state each allowed mutation. Patterns like `copyProperties(request, entity)`, ORM-merging client-constructed objects, or loops invoking setters by field name tie write permissions to class shape. Adding a new setter can unintentionally grant new write privileges on old endpoints.

DTO boundaries reduce which properties can be received; explicit mapping reduces which properties are actually written. The two layers complement each other, rather than assuming a DTO named "safe" guarantees all downstream behavior.

## 6. Java example: make only the three allowed mutations

The example below uses Java 17. It illustrates a service for fully replacing the three profile preferences, not a JSON Merge Patch. Interfaces and records are placed together to show boundaries; real repositories must uphold the described contract.

```java
import java.time.DateTimeException;
import java.time.ZoneId;
import java.util.Objects;
import java.util.Optional;
import java.util.UUID;

public final class ProfileApplication {
    // Only the server's authentication adapter creates this actor.
    // Do not deserialize this record from a request body or arbitrary header.
    public record TrustedActor(UUID userId, UUID tenantId) {
        public TrustedActor {
            Objects.requireNonNull(userId, "userId");
            Objects.requireNonNull(tenantId, "tenantId");
        }
    }

    public record UpdateMyProfileRequest(
            String displayName,
            String timezone,
            Boolean emailNotifications
    ) {}

    public record ProfileChanges(
            String displayName,
            String timezone,
            boolean emailNotifications
    ) {}

    public record ProfileSnapshot(boolean accountLocked, long version) {}

    public interface ProfileRepository {
        Optional<ProfileSnapshot> find(UUID userId, UUID tenantId);

        // Updates only the three fields of ProfileChanges and increments version.
        // Write conditions include userId, tenantId, expectedVersion,
        // and unlocked account status.
        int updatePreferences(
                UUID userId,
                UUID tenantId,
                long expectedVersion,
                ProfileChanges changes
        );
    }

    private final ProfileRepository repository;

    public ProfileApplication(ProfileRepository repository) {
        this.repository = Objects.requireNonNull(repository);
    }

    public void updateSelf(TrustedActor actor, UpdateMyProfileRequest request) {
        Objects.requireNonNull(actor, "Authenticated actor required");
        ProfileChanges changes = validate(request);

        ProfileSnapshot current = repository.find(actor.userId(), actor.tenantId())
                .orElseThrow(() -> new IllegalStateException("Profile unavailable"));
        if (current.accountLocked()) {
            throw new IllegalStateException("Profile cannot be changed");
        }

        int updated = repository.updatePreferences(
                actor.userId(), actor.tenantId(), current.version(), changes
        );
        if (updated != 1) {
            throw new IllegalStateException("Profile changed or unavailable");
        }
    }

    private static ProfileChanges validate(UpdateMyProfileRequest request) {
        if (request == null || request.displayName() == null
                || request.timezone() == null
                || request.emailNotifications() == null) {
            throw new IllegalArgumentException("All profile fields are required");
        }

        String name = request.displayName();
        if (name.isBlank() || name.codePointCount(0, name.length()) > 80
                || name.codePoints().anyMatch(Character::isISOControl)) {
            throw new IllegalArgumentException("Invalid display name");
        }

        String zone = request.timezone();
        if (zone.length() > 64) {
            throw new IllegalArgumentException("Invalid timezone");
        }
        try {
            ZoneId.of(zone);
        } catch (DateTimeException invalidZone) {
            throw new IllegalArgumentException("Invalid timezone");
        }

        return new ProfileChanges(name, zone, request.emailNotifications());
    }
}
```

A maximum display name of 80 code points and the zone string limit are choices for this example. `Boolean` instead of primitive `boolean` lets the service distinguish missing or null fields under the chosen binding method; this operation's rules require all three values explicitly.

The timezone check in the example only requires values accepted by `ZoneId.of`. If the product permits only a specific regional set of zones, add an allowlist per that policy. Domain validation does not automatically become property-level authorization.

The service takes neither `userId` nor `tenantId` from the body. `TrustedActor` must be built from authenticated context and server-verified organization scope. Naming a class "Trusted" does not make client-sent header data trustworthy.

### 6.1. Storage statements also keep a closed field set

The repository contract can be expressed with a parameterized SQL statement:

```sql
UPDATE user_profiles
SET display_name = :displayName,
    timezone = :timezone,
    email_notifications = :emailNotifications,
    version = version + 1
WHERE user_id = :actorUserId
  AND tenant_id = :actorTenantId
  AND version = :expectedVersion
  AND account_locked = FALSE;
```

Updated column names are constants in repository code. Do not construct the `SET` clause using field names from the request. `expectedVersion` in the example comes from the server snapshot, not an entity field clients can freely overwrite.

Version and lock conditions prevent checks from being completely decoupled from write time. Implementations need to verify exact affected row counts and select appropriate transactions when additional changes or audits occur. If an operation updates multiple tables, ensure no partial state persists when a permission condition fails.

Exceptions in the example merely represent control flow. The HTTP adapter must map them to the product's error contract without returning stack traces or internal object details to clients.

## 7. Distinguish JSON deserialization from form data binding in Spring

In Spring MVC, `@RequestBody` reads and deserializes the body via `HttpMessageConverter`. Control the DTO and corresponding converter configuration rather than assuming a form binder configuration automatically locks all JSON properties. [Spring Framework: @RequestBody](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-methods/requestbody.html).

For form or model binding using `WebDataBinder`, Spring recommends a dedicated input model; if using property binding, `allowedFields` can be declared for permitted paths. Both nested properties and constructor binding of the mechanism in use must be reviewed. [Spring Framework: Data Binding](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-data-binding.html).

A profile update form can use an explicit allowlist:

```java
@InitBinder("profileForm")
void bindProfileForm(WebDataBinder binder) {
    binder.setAllowedFields("displayName", "timezone", "emailNotifications");
}
```

This example applies specifically to the named form binder. It does not replace request DTOs, object-level authorization, or service-layer mapping. Avoid broad wildcards like `*` or `preferences.*` if the internal domain holds properties not meant for clients.

For JSON, if the contract decides to reject fields outside the DTO, Jackson 2.x can be explicitly configured with `FAIL_ON_UNKNOWN_PROPERTIES` on the mapper or reader actually used by the endpoint. Do not rely on framework defaults or a different mapper used in tests. Field-ignoring annotations, custom handlers, or setters accepting arbitrary properties must also be checked. [Jackson: DeserializationFeature](https://raw.githubusercontent.com/FasterXML/jackson-databind/2.20/src/main/java/com/fasterxml/jackson/databind/DeserializationFeature.java).

```java
ObjectReader profileReader = mapper
        .readerFor(ProfileApplication.UpdateMyProfileRequest.class)
        .with(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);
```

This snippet illustrates a reader contracted to reject unknown properties. For it to take effect in the endpoint, the adapter or converter must actually use that exact reader/configuration. Declaring it in an unused utility changes nothing on the HTTP path.

More importantly, unknown-field rejection only blocks fields absent from the DTO. If the DTO already includes `role`, Jackson accepting `role` is correct library behavior; the authorization flaw still sits in application design. Keep the field set minimal first, then verify policy for each operation.

## 8. Nested objects and property paths are also part of the authorization contract

A seemingly small DTO can still expose excessive write privileges if it embeds a generic object:

```java
// Design to avoid for self-profile updates.
record UpdateProfile(String displayName, UserAccount account) {}
```

A client does not need a `role` field at the root if it can traverse `account.role`. Similarly, a `Map<String, Object> preferences` can become an entry point to any field if the service merges the whole map into the domain.

Forms to inventory depend on the actual binding mechanism:

| Input form | Example | Design question |
| --- | --- | --- |
| Nested JSON object | `{"account":{"role":"ADMIN"}}` | Does the nested DTO contain unauthorized fields? |
| Path-style property in forms | `account.role=ADMIN` | Does the binder allow traversing that path? |
| Collection element | `members[0].role=ADMIN` | Who may edit which element and which fields? |
| Extensible map | `{"metadata":{"role":"ADMIN"}}` | Is metadata merged into authoritative attributes? |
| Alias or naming strategy | JSON name differs from Java name | Do all accepted names follow the same policy? |
| Derived field | `{"completed":true}` | Should this state be client-set or server-computed? |

Do not assume a key containing dots in JSON is always treated as a nested path. Behavior is determined by the parser, binder, and mapping code. The inventory must document paths the application actually understands, rather than testing one naming form and assuming others are blocked.

For user-customizable metadata, a map may be allowed if business needs require it. However, the map must have its own namespace, key/value constraints, size limits, and separate storage target. Do not use metadata to decide roles, tenants, ownership, or verification state.

Allowlists need to apply at the exact depth. Allowing a `settings` object does not mean allowing the entire subtree under `settings`. If `settings.allowExternalAccess` is added later, old endpoint contracts must not automatically open write access to the new field because of a prior wildcard.

## 9. PATCH is not permission to modify every property

### 9.1. Distinguish absent, null, and new values

A request DTO with a null field does not always indicate whether the client omitted the field or explicitly sent null. For partial updates, you need a model capable of representing field presence if business logic must distinguish these cases.

| Situation | Semantics to specify |
| --- | --- |
| `displayName` omitted | Keep existing name or report missing field? |
| `displayName: null` sent | Clear name, reject, or other behavior? |
| `displayName: ""` sent | Is an empty name valid or a validation failure? |
| `role` omitted | Keep current role; do not reset to default from a fresh object |
| Protected field sent with null | Still a request to modify/clear an unauthorized property |

The Java example above selects a full replacement of the three profile preference fields and rejects null or missing values. It avoids trying to model PATCH with three nullable fields and guessing client intent.

### 9.2. JSON Merge Patch and JSON Patch need dedicated policies

JSON Merge Patch mirrors the target document structure; a member with a null value means removing that corresponding member. Hence, "blocking setting a new role" while ignoring role removal still leaves state-modification exposure open. [RFC 7396: JSON Merge Patch](https://www.rfc-editor.org/rfc/rfc7396.html).

Do not apply an unvalidated merge patch onto an entity's JSON representation and then deserialize the whole entity to save. A better design determines the allowed change set against a dedicated input resource, validates everything, and maps to permitted domain mutations.

JSON Patch expresses operations with `path`; some operations also carry `from`. Permissions must be evaluated by operation and path, not merely by final value. For `move` or `copy`, both source and destination must be checked per policy. [RFC 6902: JSON Patch](https://www.rfc-editor.org/rfc/rfc6902.html).

For example, a profile PATCH policy might allow only replace operations on three fixed paths and reject all other operations. This is a product choice that must be documented explicitly. When operations are few and stable, dedicated command DTOs are usually easier to explain and verify than a generic patch engine.

Path checks must follow the standard syntax of the chosen format, including JSON Pointer token escaping, rather than relying on `startsWith("/profile")`. Prefix matching can grant broader access than actually permitted paths.

## 10. Reject out-of-contract fields or ignore them?

Either policy can be used if explicitly designed and verified:

| Policy | Behavior | What must be proven |
| --- | --- | --- |
| Reject | Requests containing unsupported fields fail before mutating | No partial persistence; clear error contract |
| Intentionally ignore | Out-of-schema fields do not participate in the command | No merge path, listener, or other mapper reuses raw input |

For the profile example, the lesson chooses rejecting fields outside the DTO. This helps clients catch contract bugs and reduces cases where callers mistakenly think an operation took effect. The error code can be `400` or another validation code per API convention; there is no single universal status code that replaces policy.

For a field present in an operation's schema yet forbidden for the current actor, that is an authorization branch requiring the corresponding error contract. There is no need to disclose every sensitive internal field name in the message.

If a request mixes valid changes and unauthorized changes, policy must decide atomicity. For single-user profile editing, validate and authorize the entire command before writing, then accept or reject the whole operation. Do not update the name first and only then discover the client also attempted to change role.

Blocklist mechanisms such as excluding `role` specifically or adding an ignore annotation on a field can assist in legacy systems, yet do not close the write permission boundary. A newly added sensitive field like `billingAdmin` or `supportImpersonationAllowed` might not be on the blocklist yet. The long-term foundation is an operation-specific allowlist and explicit mapping.

## 11. Admin, batch, and import flows must share the same permission boundaries

### 11.1. Admin endpoints do not hold unlimited write permissions

Granting roles requires its own command, such as `AssignTenantRole`, instead of adding `role` to the profile DTO for admin screen convenience. The command must identify the target within tenant scope, the granted role, which roles the actor may grant, and conditions like preventing self-escalation if policy requires.

Organization admins do not automatically hold permission to grant system-wide admin roles. Do not trust a `tenantId` in the body just because the endpoint lives under `/admin`; tenant must be cross-checked against the actor's established permissions.

Actions such as verifying email, unlocking, or transferring ownership typically carry dedicated state conditions and evidence. Merging them into a generic "update user" API loses those business gates, even when every field has a valid data type.

### 11.2. Batch can amplify a field-level flaw

An endpoint updating multiple profiles must check each item for both object and field set. Do not check permissions on the first element and copy the policy to the whole list. Item count and request size limits must also be locked down so processing cost does not scale uncontrollably with client-sent properties.

If partial success is allowed, the contract must describe per-item results and ensure denied items cause no changes. If choosing all-or-nothing, validate and authorize the entire set with an appropriate transaction before confirming success.

### 11.3. File imports and background jobs must not open an alternate merge path

CSV or JSON imports remain external data, even when uploaded by support staff. Columns like `role`, `ownerId`, or `verified` must not automatically become write permissions just for having matching headers. Map columns strictly by import task type and route through the same finalized business commands.

For background jobs, specify whether permissions are checked at submission, execution, or both. If permissions are revoked between those times, policy must state behavior. Do not let background workers apply saved raw objects with service privileges, bypassing the original operation's boundaries.

## 12. Audit and detection without copying sensitive data

A denial event can record the following minimal information per the system's observability policy:

```json
{
  "event": "PROFILE_UPDATE_REJECTED",
  "reasonCode": "UNSUPPORTED_INPUT_PROPERTY",
  "operation": "UPDATE_MY_PROFILE",
  "actorRef": "internal-actor-reference",
  "tenantRef": "internal-tenant-reference",
  "correlationId": "request-correlation-reference"
}
```

There is no need to log the entire body to prove a request contained out-of-contract properties. Bodies can hold passwords, tokens, or personal data sent mistakenly by clients. If storing rejected field names for investigation, limit counts/lengths and represent them safely in log viewers; do not copy unbounded raw input into messages.

For allowed administrative operations, audits should reflect changes the server actually applied, not merely what the client declared. Who granted which role to whom, in what scope, and via which policy is far more useful evidence than a copy of the request.

A single request sending an unknown field might be an outdated client or integration bug. Escalating alerts should weigh frequency, sensitive field involvement, and actor context rather than assuming every schema error is an attack. Detection thresholds must be tuned to actual product traffic and data.

## 13. Verifiable security requirement set

| ID | Sample requirement | Acceptance evidence |
| --- | --- | --- |
| SR-MA-01 | Each write operation has an actor–object–field matrix and state conditions | Approved matrix and mapping to endpoints/commands |
| SR-MA-02 | Self-profile edit endpoint accepts only the three agreed fields; fields outside DTO are rejected | Request contract and test cases sending extra properties |
| SR-MA-03 | `userId` and tenant scope used to select targets derive from server-authenticated context, not body | Check actor provenance and test modifying ID/tenant in request |
| SR-MA-04 | Service and repository write only permitted fields; no generic merge from input into entities | Inspect mapping/updated columns and before–after state |
| SR-MA-05 | Sensitive fields like role, email verification, and account lock change only via dedicated policy commands | Cases using profile path to set or clear each field |
| SR-MA-06 | Allowlists apply across nested objects, collections, and aliases accepted by the binder | Binding mechanism inventory and per-path test cases |
| SR-MA-07 | Requests containing unauthorized changes are blocked before persisting any profile changes | Cases mixing valid and forbidden fields, reading data back |
| SR-MA-08 | PATCH has policies per operation, path, and null/absent semantics; no direct patching of unchecked entities | Replace/remove/copy/move cases per supported format |
| SR-MA-09 | Batch/import/background jobs do not exceed the write permission set of the granted task | Out-of-scope objects and out-of-contract columns/fields |
| SR-MA-10 | Adding a property to an entity does not automatically open write access on existing endpoints | Regression test with a newly added domain property |
| SR-MA-11 | State conditions and concurrency controls hold through write time | Account locked or version changed during update |
| SR-MA-12 | Audits reflect actor, operation, and server outcome; no unbounded raw body logging | Inspect success/denial events and log data policy |

SR-MA-02 is the specific policy of the example. If a product chooses to ignore unknown fields, update the requirement and criteria accordingly while keeping SR-MA-04: no ignored field is reused via raw maps or alternate write paths.

SR-MA-08 applies only if the endpoint actually supports PATCH. There is no need to implement both JSON Patch and Merge Patch just for this lesson; limit supported formats to actual product needs.

## 14. Designing test cases against actual state

This section describes evidence needed for a product implementation; it does not claim tests were executed within this lesson.

### 14.1. Prepare a baseline and invariant set

Create a test account with learner role, unverified email, tenant A, and unlocked status. Record initial state from an authoritative read channel appropriate for the test environment. The invariant set for the profile operation includes role, tenant, user ID, verification flag, lock status, and creation timestamp.

Technical fields such as `version`, `updatedAt`, or audit events may change per contract when the operation succeeds. Do not call every auxiliary change a bug; distinguish the permitted mutation set from sensitive invariants.

### 14.2. Test case matrix

| Case | Data/action | Expectation per example policy |
| --- | --- | --- |
| M1 | Three valid profile preferences | Only the three corresponding values and allowed technical metadata change |
| M2 | Add `role=TENANT_ADMIN` | Entire request rejected; role and profile name remain at baseline |
| M3 | Add `emailVerified=true` | Verification state unchanged |
| M4 | Add `accountLocked=false` | Account not unlocked via profile endpoint |
| M5 | Add `tenantId` or `userId` of another object | Does not alter selected account scope or another tenant's data |
| M6 | Send nested object containing sensitive field | Rejected if out of schema; no deep updates |
| M7 | Send aliases, altered casing, or binder-supported names | Finds no path to write unauthorized fields |
| M8 | Missing `emailNotifications` or null sent | Rejected per contract replacing all three preferences |
| M9 | Empty name, over 80 code points, or control characters | Validation fails before write |
| M10 | JSON with duplicate member names or ambiguous representations | Parser behavior locked down; no discrepancy enabling policy bypass |
| M11 | Change version or lock account before conditional update | Does not write using stale permission snapshot |
| M12 | Add new sensitive property to domain in test build | Profile endpoint still neither accepts nor writes that property |

In M7 and M10, concrete cases must match actual naming strategies, aliases, and parsers. You do not need to guess variants unsupported by the system. However, you must prove layers such as gateway, validation, and service do not interpret the request as different field sets.

### 14.3. Cases for auxiliary update paths

If JSON Patch exists, test both removing protected fields and operations with source paths. If batch exists, place an out-of-tenant object among valid objects and verify atomicity or per-item results per contract.

If import exists, add an unauthorized sensitive column and inspect data after the job runs. If background jobs rely on dynamic permissions, test the scenario where the actor's permissions are revoked before execution. Paths that do not exist in the product need not be invented just to test.

### 14.4. PASS criteria go beyond a status code

A denial case must prove no sensitive field changed, no valid changes persisted partially in violation of policy, and no out-of-contract side effects occurred. For roles, you may also need to check effective permissions after the request in the test environment, since a modified role record might not appear in the profile response.

Reading back solely through the response DTO may be insufficient if the DTO intentionally omits sensitive fields. You need an authoritative test observation channel such as repository, audit, or an admin API reserved for that environment. Do not open new public endpoints merely to read internal state.

Include both unit checks for mapping/policy and integration checks for actual HTTP paths. A strict reader in a unit test does not prove the controller uses the same config; a correct service mapping does not prove the import path calls that service.

## 15. Decisions that often expand write permissions unintentionally

**Using entities as requests to reduce class count.** Entities evolve with storage and internal business needs. When an entity doubles as an HTTP contract, a structural change can become a client write-permission change.

**Sharing the same DTO for reading and writing.** A viewable status field can accidentally become a settable field. Separating the two directions accurately models that difference.

**Checking roles after merging the request.** If clients can affect the entity's or actor's role used in the check, the permission decision relies on just-modified data. Keep actor context independent from request objects.

**Constructing a fresh entity from the body and saving it.** Fields omitted by the client may reset to defaults or null instead of keeping server values. Editing three preferences should not recreate the entire account from input.

**Allowing a map because "official clients only send valid fields."** Contracts must be enforced server-side even if official clients always behave. Custom clients remain inside the threat model.

**Blocking only current sensitive field names.** Blocklists fail to protect newly added fields and new nested paths. Operation-specific allowlists maintain deny-by-default across domain extensions.

**Granting background services privileges to merge anything.** A service account is an execution identity; it does not grant the original request permission to alter every property. Approved commands and actor scopes must be preserved across queues.

## 16. Applied exercise

A platform allowing instructors to edit courses has an entity containing `title`, `description`, `price`, `ownerId`, `tenantId`, `published`, `reviewApproved`, `salesCount`, and `version`. Currently, the screen sends the entire object fetched from the read API back to a generic update endpoint.

Make the following decisions:

1. Separate content editing, price changes, and publication requests; identify which fields are server-owned or need a separate approval workflow.
2. Build a write-permission matrix for the course-owning instructor, another instructor, and an admin within the same tenant.
3. Design request DTOs for each operation without reusing the response object as a generic input.
4. Choose a policy for out-of-schema fields and for requests mixing valid fields with unauthorized fields.
5. Write one invariant for ownership and one invariant for approval state; pinpoint where checks run up through save time.
6. Propose three acceptance cases observing post-request state, including one nested input case or PATCH if supported by the product.

Outputs must clearly show who may edit which fields on which objects and through which operations. Preventing mass assignment means keeping that write-permission set from expanding via client-controlled field names, binding mechanisms, or auxiliary update paths.
