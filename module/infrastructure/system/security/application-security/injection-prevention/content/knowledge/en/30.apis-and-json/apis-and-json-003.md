# Related mass assignment: protecting object attributes when APIs accept JSON

## 1. What is mass assignment?

**Mass assignment** (also called *over-posting* or *autobinding*) occurs when an application automatically binds multiple fields from input data onto a **model, entity, or privileged object** without adequately controlling which fields the client is allowed to modify. In JSON-accepting APIs, the risk appears when callers send additional attributes that the official UI does not display, yet the backend persists or honors them.

Suppose the "Edit Profile" page only allows changing `displayName` and `phone`:

```json
{
  "displayName": "Lan",
  "phone": "0900000000"
}
```

If the backend takes **every key in the JSON** to update the `User` entity, someone sending a direct request can add fields the UI never exposed:

```json
{
  "displayName": "Lan",
  "phone": "0900000000",
  "role": "admin",
  "isVerified": true,
  "accountBalance": 999999
}
```

**Only when the server actually binds/writes those fields or lets them influence security decisions** does the request demonstrate a mass assignment issue. A client sending a JSON field `role` does not by itself mean it was accepted; a narrow DTO, an allowlisted mapper, or a service-layer policy can discard or reject that field.

Within the **Injection Prevention** module, mass assignment connects to the overarching theme of **untrusted data crossing a control boundary**. Unlike SQL injection, mass assignment can occur even when queries use prepared statements and the JSON is completely valid: the client alters not SQL syntax, but **business attributes they have no authority to own**.

### Learning objectives

After this lesson, readers will be able to:

1. Trace the path `JSON request → binder/mapper → entity/ORM → DB` and identify over-posting scenarios.
2. Distinguish **shape validation**, **field allowlist**, **field-level authorization**, **object-level authorization**, and **business invariants**.
3. Build separate DTOs for **create / update / privileged action** operations rather than binding raw requests into persistence models.
4. Handle nested objects, arrays, `PUT`, `PATCH`, JSON Merge Patch, and JSON Patch without unintentionally widening write permissions.
5. Apply defenses in Express/Node.js, Java/Spring/Jackson, Python/Pydantic, and common ORM frameworks.
6. Write tests proving sensitive fields remain unchanged, no unauthorized side effects occur, and database readbacks match expectations.

## 2. Root cause: clients choose data, not write permissions

An API may need to pass user-submitted data to a service to update a profile. **The wrong boundary** is treating every JSON key as a command meaning "permitted to update the corresponding property on the domain object."

```mermaid
flowchart TD
    A["HTTP JSON from client"] --> B["JSON parser"]
    B --> C{"Where does it map?"}
    C -->|"Raw object spread / autobind"| D["ORM entity / domain model"]
    D --> E["Sensitive fields may be written off-policy"]
    C -->|"Operation-specific DTO"| F["Only fields client is permitted to send"]
    F --> G["Schema validation and field-level policy"]
    G --> H["Object authorization + business invariants"]
    H --> I["Explicit update fields + transaction"]
    I --> J["DB/storage, never trust raw JSON keys"]
```

Untrusted data sources include request bodies, GraphQL variables, form submissions, webhook payloads, message queues, CSV imports, and objects built by mappers. A record previously stored in the DB may also originate from untrusted input; **having passed through a DB does not automatically grant authority to a field**.

### When is it considered a vulnerability?

Four conditions must be verified:

1. **The attacker controls** one or more fields/keys in the payload.
2. The backend **translates** those keys into model updates, service commands, or state transitions.
3. The field is **not within the caller's write permissions** in the active context.
4. The change **has impact**: it is persisted, used in permission/pricing decisions, alters state, or triggers side effects.

If the server returns an error for unknown fields, or ignores them while keeping sensitive fields untouched, a payload alone does not prove successful exploitation. Still, **rejecting unknown fields** makes misconfigurations easier to spot and fits API contracts better than silently ignoring them.

## 3. Threat model: sensitive fields vary by resource

There is no fixed list of "dangerous" fields across all systems. They are classified by **who has authority to write them** and the impact if altered.

| Resource | Fields a client may edit in some feature | Fields usually requiring server/service control |
| --- | --- | --- |
| User profile | `displayName`, `preferredLanguage`, `phone` per workflow | `role`, `isAdmin`, `verifiedAt`, `tenantId`, `createdAt` |
| Order | Notes or shipping address when state allows | `unitPrice`, `totalAmount`, `paymentStatus`, `ownerId` |
| Invoice | Valid description in draft state | `paidAt`, `refundStatus`, `issuerId` |
| Product | Title or description per editor role | `sellerId`, `approvalState`, `internalCost` |
| Subscription | Settings within an entitled plan | `planTier`, `quotaLimit`, `billingEntitlement` |
| Support ticket | Request body, attachments | `assignedAdminId`, `internalPriority`, `closedBy` |
| Multi-tenant resource | Content fields caller has permission to alter | `tenantId`, `ownerId`, `visibilityScope` |
| Security event | Descriptive data without control privileges | `eventType`, `actorId`, `outcome`, `isApproved` |

For example, a buyer can edit `shippingNote` while an order is still pending, but cannot self-update `paymentStatus` to `PAID`. An administrator may modify certain high-privilege fields through a **dedicated audited endpoint**, rather than bundling them into a general profile-editing endpoint.

**Which fields are server-owned must be determined from business rules**, not just names like `isAdmin`. Innocent-looking booleans such as `emailConfirmed`, `trialUsed`, or `priceLocked` can also alter permissions and workflows.

## 4. Common anti-patterns: spread, merge, and generic updates

### JavaScript object spread

```js
// UNSAFE if req.body has not been restricted by fields:
app.patch("/profile", requireAuth, async (req, res) => {
  const user = await users.findById(req.auth.userId);
  await users.update(user.id, { ...req.body });
  res.sendStatus(204);
});
```

If the repository/ORM updates all keys belonging to the entity, callers can alter fields not offered in the UI. Object spread itself is ordinary JavaScript syntax; **the vulnerability lies in granting write authority outside policy**.

### Merging source objects into entities

```js
// UNSAFE: raw request keys become entity fields.
Object.assign(existingUser, req.body);
await repository.save(existingUser);
```

Depending on the ORM, persistence may accept or ignore certain keys; that must be **empirically verified**, rather than assuming unknown fields are never saved. Fields that genuinely exist on the entity—such as `role`, `ownerId`, or `isVerified`—are easy-to-miss attack surfaces.

### Generic repository/update helpers

```ts
// Dangerous API design if any controller is allowed to call it:
async function updateAnyUserField(userId: string, patch: object) {
  return userRepository.update(userId, patch);
}
```

A function accepting `patch: object` cannot express **operation-level policy**. When called from a profile controller, admin panel, and job worker without field bounds, it becomes hard to audit where each attribute may be changed.

### Blacklisting a few fields is not enough

```js
// Anti-pattern: deleting only a few known keys.
const patch = { ...req.body };
delete patch.isAdmin;
delete patch.role;
await users.update(userId, patch);
```

When new fields like `verifiedAt`, `creditLimit`, or `tenantId` are added to the entity, the blacklist does not update itself. **An exact allowlist of permitted fields per endpoint** is far easier to review and test.

## 5. Distinguishing the defense layers

| Layer | Answers the question | Example |
| --- | --- | --- |
| JSON parsing | Is the payload syntactically valid JSON? | `{"name":"Lan"}` |
| Schema/type validation | Do fields match type, length, enum, and range? | `phone` is a valid string |
| Field allowlist | Which keys are accepted by this operation? | Only `displayName` and `phone` |
| Field-level authorization | Is the caller allowed to modify **this specific field** in this context? | Editor may edit `description` but not `approvalStatus` |
| Object-level authorization | Is the caller allowed to modify **this specific object**? | User A may not edit User B's profile |
| Business invariants | Are the value or state transition valid? | Do not set `paymentStatus=PAID` without verified payment |
| Persistence boundary | Are only approved fields written to the DB? | ORM `data` object constructed explicitly |
| Output authorization | Is the caller allowed to **read** the field on GET responses? | Never return hashes, secrets, or internal notes |

**These layers do not replace one another.** A schema `role: enum("user","admin")` verifies the value belongs to a valid enum, not that the caller is permitted to pick `admin`. Likewise, an API using parameterized SQL can still update the `role` column with an unauthorized value.

## 6. Operation-specific allowlists instead of a single all-purpose schema

A `User` entity may have dozens of internal attributes, yet **account registration**, **profile editing**, **email verification**, **role changes**, and **account locking** all have different write permissions.

### Separating commands/DTOs

```text
UserEntity (persistence)
├── id                     [server-generated]
├── tenantId               [context/authorization]
├── email                  [registration + verified workflow]
├── displayName            [profile update]
├── preferredLanguage      [profile update]
├── emailVerifiedAt        [verification service]
├── role                   [admin-only role service]
├── accountLockedAt        [security operations]
├── createdAt              [database/server]
└── updatedAt              [database/server]
```

Do not use one `UserEntity` as the request body across every route. Instead:

```text
RegisterUserRequest        → email, password, displayName
UpdateOwnProfileRequest    → displayName, preferredLanguage
VerifyEmailCommand         → server-validated one-time token
ChangeUserRoleRequest      → targetUserId, desiredRole (admin authorization)
LockAccountCommand         → targetUserId, reason (security operator)
```

### What "explicit mapping" means

For `UpdateOwnProfileRequest`, the code constructs an update object containing only:

```js
const update = {
  displayName: validated.displayName,
  preferredLanguage: validated.preferredLanguage,
};
```

If raw JSON includes `role`, `tenantId`, or `emailVerifiedAt`, they cannot silently slip through `update`. You must still check **validation outcomes and field presence**: if `validated.displayName` is `undefined`, the code must clearly define whether that means "do not update" or "set null".

## 7. Why hiding fields in the UI is not a security control

The frontend may omit an `isAdmin` checkbox or mark an input `disabled`. Yet clients **have full control to craft HTTP requests** using scripts, mobile apps, API testing tools, or a modified frontend.

```http
PATCH /api/v1/me HTTP/1.1
Content-Type: application/json

{"displayName":"Lan","role":"admin"}
```

**The server is where field write authority is enforced.** Never treat React form schemas, Angular disabled inputs, hidden JSON fields, or OpenAPI docs as barriers if the backend binder still accepts arbitrary attributes.

### API gateways do not replace service policy

A gateway can cap request size, validate JWTs, or check an OpenAPI schema. However, permission to edit `approvalStatus` may depend on **the object's state and roles at operation time**, information only the service/domain layer fully holds. Gateways provide defense in depth; business services must still enforce field-level and object-level authorization.

## 8. Express/Node.js: parse JSON then build an explicit patch

Example of an API allowing users to update their own display name and language, **without changing role, tenant, or email verification**. The parser function below is a manual schema, independent of any UI:

```js
const LANGUAGES = new Set(["vi", "en", "fr"]);
const PROFILE_FIELDS = new Set(["displayName", "preferredLanguage"]);

function parseProfilePatch(raw) {
  if (raw === null ||
      typeof raw !== "object" ||
      Array.isArray(raw) ||
      Object.getPrototypeOf(raw) !== Object.prototype) {
    throw new Error("INVALID_BODY");
  }

  const keys = Object.keys(raw);
  if (keys.length === 0) throw new Error("EMPTY_PATCH");
  for (const key of keys) {
    if (!PROFILE_FIELDS.has(key)) {
      throw new Error("UNKNOWN_OR_FORBIDDEN_FIELD");
    }
  }

  // Construct the update solely from allowlisted fields.
  const patch = {};
  if (Object.hasOwn(raw, "displayName")) {
    const name = raw.displayName;
    if (typeof name !== "string" ||
        name.length < 1 || name.length > 80 ||
        name.trim().length === 0) {
      throw new Error("INVALID_DISPLAY_NAME");
    }
    patch.displayName = name;
  }
  if (Object.hasOwn(raw, "preferredLanguage")) {
    const language = raw.preferredLanguage;
    if (typeof language !== "string" ||
        !LANGUAGES.has(language)) {
      throw new Error("INVALID_LANGUAGE");
    }
    patch.preferredLanguage = language;
  }
  return patch;
}
```

This function **rejects unknown keys** (including `role`, `isAdmin`, `tenantId`, `__proto__`) and never passes the raw object to the persistence layer. This is a simple contract; in real products you can use Zod, Joi, Valibot, Ajv/JSON Schema, or similar libraries, while still choosing a **strict object schema** and intentionally constructing update fields.

### Combining authentication and conditional writes

```js
// Express pseudocode: requireAuth and userRepository are configured dependencies.
app.patch("/api/v1/me/profile", requireAuth, async (req, res) => {
  let patch;
  try {
    patch = parseProfilePatch(req.body);
  } catch {
    return res.status(400).json({ error: "INVALID_PROFILE_PATCH" });
  }

  const principal = req.auth; // From verified session/token.
  const updated = await userRepository.updateOwnProfile({
    userId: principal.userId,
    tenantId: principal.tenantId,
    fields: patch,
  });

  if (!updated) return res.sendStatus(404);
  return res.sendStatus(204);
});
```

A mandatory requirement of `updateOwnProfile`: the query or domain service must bind **user ID and tenant from the authentication context**, never reading `userId`/`tenantId` from the JSON body. If users are allowed to edit someone else's profile in an admin app, that is a **different use case** requiring its own policy.

### Guarding against accidental undefined/null writes

`PATCH` in this example uses **field presence**: an absent field means do not update. `null` is rejected because the code checks `typeof`/enum. If business rules want "clear the phone field", explicitly define what `null` means, who is allowed to clear it, and how DB constraints handle it; never implicitly turn undefined into null or use unbounded merges.

## 9. ORMs: data objects must be built by the server, not the client

An ORM can automatically parameterize SQL and still cause **mass assignment** if the application passes all request fields into `create`/`update`.

### Prisma: pass only allowed fields

```ts
// Example for a User model with id, tenantId, and two profile fields.
async function updateOwnProfile(
  prisma: any,
  principal: { userId: string; tenantId: string },
  patch: {
    displayName?: string;
    preferredLanguage?: string;
  }
) {
  const data: {
    displayName?: string;
    preferredLanguage?: string;
  } = {};

  if (patch.displayName !== undefined) {
    data.displayName = patch.displayName;
  }
  if (patch.preferredLanguage !== undefined) {
    data.preferredLanguage = patch.preferredLanguage;
  }

  if (Object.keys(data).length === 0) {
    throw new Error("EMPTY_PATCH");
  }

  return prisma.user.updateMany({
    where: {
      id: principal.userId,
      tenantId: principal.tenantId,
    },
    data,
  });
}
```

Here `data` is **constructed from a field allowlist**, while `where` scopes the object and tenant. Depending on version/model, an ORM's `updateMany` returns a `count` to verify a record was actually changed; if `count === 0`, do not return "updated successfully". Changes spanning multiple objects or complex permissions need appropriate transactions and domain services.

**Do not use**:

```ts
// Anti-pattern: if the request body contains valid role/tenantId per the ORM schema,
// updating them can escalate privileges.
await prisma.user.update({
  where: { id: authenticatedUserId },
  data: req.body,
});
```

TypeScript types are not runtime validation. JSON data over HTTP can contain properties beyond the TypeScript interface, and a cast `as Prisma.UserUpdateInput` does not strip forbidden keys.

### Sequelize / other ORMs

For ORMs supporting `Model.update`, `save`, `assignAttributes`, or `fill`, review whether raw bodies map automatically to columns. Some APIs accept a **field list** or a validated update object; use them per endpoint policy. Do not rely on an ORM `readOnly` flag as the sole defense when another service or raw SQL can still modify the field.

### Create operations can also suffer over-posting

```js
// Anti-pattern:
await users.create(req.body);

// Better approach:
await users.create({
  email: validated.email,
  displayName: validated.displayName,
  passwordHash: serverComputedHash,
  role: "member",
  tenantId: serverChosenTenantId,
  emailVerifiedAt: null,
});
```

Values such as `role`, `tenantId`, `passwordHash`, and `emailVerifiedAt` must come from an **authoritative server/service source**, never accepted from caller choice. Password hashing requires an appropriate security library; never store or log plaintext passwords.

## 10. Spring Boot/Jackson: request DTOs are not JPA Entities

A common anti-pattern:

```java
// DO NOT bind raw request bodies directly to persistence entities.
@PutMapping("/users/{id}")
public void update(@PathVariable Long id, @RequestBody UserEntity body) {
    userRepository.save(body);
}
```

The problem is not `@RequestBody` itself, but **letting the request dictate entity state**, bypassing object authorization, field allowlists, and explicit mapping. The entity may carry `role`, `tenantId`, `isVerified`, `balance`, or other relationships.

### Use dedicated DTOs and specific service methods

```java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;

public record UpdateOwnProfileRequest(
    @NotBlank @Size(max = 80)
    String displayName,

    @Pattern(regexp = "vi|en|fr")
    String preferredLanguage
) {}
```

```java
import jakarta.validation.Valid;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.*;

@RestController
public final class ProfileController {
    private final ProfileService profileService;

    public ProfileController(ProfileService profileService) {
        this.profileService = profileService;
    }

    @PutMapping("/api/v1/me/profile")
    public ResponseEntity<Void> update(
            @AuthenticationPrincipal AppPrincipal principal,
            @Valid @RequestBody UpdateOwnProfileRequest request) {
        profileService.updateOwnProfile(principal.userId(), request);
        return ResponseEntity.noContent().build();
    }
}
```

`ProfileService` and `AppPrincipal` are application classes. Inside the service, look up the user by **principal**, verify permissions/tenant, and invoke only allowed setters:

```java
// Domain service outline inside a configured transaction.
UserEntity user = userRepository
    .findByIdAndTenantId(principal.userId(), principal.tenantId())
    .orElseThrow(NotFoundException::new);

user.setDisplayName(request.displayName());
user.setPreferredLanguage(request.preferredLanguage());
// Do not touch user.setRole(), setTenantId(), setVerifiedAt().
```

`@Valid` and Bean Validation check constraints inside the DTO, but **do not automatically enforce field-level authorization**. The service must still decide which fields are writable in the current state and ensure DB transactions preserve integrity.

### Forbid unknown JSON properties when required by contract

A DTO declaring only two fields prevents the binder from directly writing undeclared fields. However, common Jackson configurations may **ignore unknown properties** instead of rejecting them. If the API needs a strict contract, configure `FAIL_ON_UNKNOWN_PROPERTIES` or equivalent on the right mapper/endpoint; test per version, as frameworks differ in defaults and config annotations.

**Do not confuse:** an ignored unknown field is not necessarily a mass assignment vulnerability, yet rejecting it helps catch clients mistakenly sending `role` or contract drift. Even with a strict DTO, avoid passing a raw parsed object to another uncontrolled mapper.

## 11. BeanUtils, Jackson annotations, and the limits of field masking

### BeanUtils.copyProperties is a review hotspot

```java
// UNSAFE if the source is an object bound from the client
// and the target has many writable properties.
BeanUtils.copyProperties(requestEntity, persistedUser);
```

Property-copy utilities are convenient for internal mapping, yet when the source holds fields the caller may not update, they can cause over-posting. The same holds for MapStruct, ModelMapper, or other mapping frameworks: **mappings must be configured per operation**; automated mappers cannot automatically distinguish user permissions.

### `@JsonProperty(access = READ_ONLY)` is not a complete policy

```java
import com.fasterxml.jackson.annotation.JsonProperty;

public final class AccountView {
    @JsonProperty(access = JsonProperty.Access.READ_ONLY)
    public String role;
}
```

Jackson can mark an attribute read-only or write-only for **one specific JSON serialization/deserialization path**. However:

- The annotation applies only when that exact Jackson mapper/introspection configuration is used.
- Other paths may update the entity (admin services, ORMs, BeanUtils, message workers).
- A read-only field in a response does not mean the caller has permission to **view** role/internal data.
- It does not solve object-level authorization or business state transitions.
- If another endpoint accepts `Map<String,Object>` and copies keys, this DTO's policy no longer applies.

Therefore, **dedicated DTOs, explicit mapping, and domain policies** must be the primary design. Annotations and read-only columns are supplementary layers.

### Java reflection does not confer authority

A generic function invoking setters by field name or using reflection to map arbitrary JSON keys is **dynamic behavior that must be restricted**. Never treat the presence of a public setter on an entity as proof that clients are allowed to update it.

## 12. Python/FastAPI/Pydantic: dedicated schemas, extra forbid, and PATCH

In Pydantic v2, `ConfigDict(extra="forbid")` configures a schema to **reject undeclared keys**:

```python
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field

class UpdateOwnProfile(BaseModel):
    model_config = ConfigDict(extra="forbid")

    display_name: str = Field(min_length=1, max_length=80)
    preferred_language: Literal["vi", "en", "fr"]

payload = UpdateOwnProfile.model_validate({
    "display_name": "Lan",
    "preferred_language": "vi",
})
assert payload.display_name == "Lan"
```

If the payload contains `role`/`is_admin` and the schema does not declare it, validation fails instead of copying the field into the model. This is **schema-layer protection**; handlers/services must still obtain the principal from the authentication context, verify permissions, and update the right object.

### Do not share one data model between request and database

```python
# Anti-pattern if UserDatabaseModel has role/tenant_id/verified:
# user = UserDatabaseModel(**request.json())
```

A database model may require many fields the caller has no authority to modify. Use a separate **input schema**; never set `extra="allow"` or call `model_dump()` on an overly broad model and pass everything into `update` just because every field has a valid type.

### PATCH: determining which fields are actually present

```python
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field

class ProfilePatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    display_name: str | None = Field(default=None, max_length=80)
    preferred_language: Literal["vi", "en", "fr"] | None = None

def validated_patch(data: dict) -> dict:
    patch = ProfilePatch.model_validate(data)
    changed = patch.model_dump(exclude_unset=True)
    if not changed:
        raise ValueError("EMPTY_PATCH")
    if "display_name" in changed:
        name = changed["display_name"]
        if name is None or not name.strip():
            raise ValueError("INVALID_DISPLAY_NAME")
    if "preferred_language" in changed and changed["preferred_language"] is None:
        raise ValueError("INVALID_LANGUAGE")
    return changed
```

`exclude_unset=True` uses Pydantic v2's **field-set tracking**: omitting a field differs from sending a field with value `null`. In this example, explicit `null` is rejected. If business logic supports clearing a field, define clear semantics and verify permissions rather than silently skipping or writing null by accident.

**Version warning:** Pydantic v1 uses different APIs and configs. Do not copy `model_dump` or `ConfigDict` into a v1 runtime without verifying. FastAPI handlers still need authentication, user/resource authorization, concurrency/transactions, and appropriate error responses.

## 13. Ruby on Rails: strong parameters and updating the right object

Rails provides **Strong Parameters** to explicitly state which attributes a controller accepts from input. Example of a self-service profile update:

```ruby
class ProfilesController < ApplicationController
  before_action :authenticate_user!

  def update
    if current_user.update(profile_params)
      head :no_content
    else
      render json: { error: "INVALID_PROFILE" },
             status: :unprocessable_entity
    end
  end

  private

  def profile_params
    params.require(:profile).permit(
      :display_name,
      :preferred_language
    )
  end
end
```

Here `permit` lists updatable fields and `current_user` comes from authentication context. Do not write `User.find(params[:id]).update(params[:user])` for an "edit my profile" flow without checking ownership.

**Limitations:** `permit` does not validate values, object state, or permissions on its own; `current_user` must be an authenticated identity. If an admin endpoint allows editing another person's profile, it needs a **separate authorization policy and field set**. For nested parameters, specify allowed structures explicitly so sensitive associations/fields do not slip through simply because the parent key was permitted.

### `permit!` and "shortcuts" are review red flags

`params.permit!` or APIs bypassing Strong Parameters can accept arbitrary keys beyond the contract. Never use global permit-all on APIs taking external input. When a new field is added to a model, **update contracts intentionally** rather than opening the entire param tree.

## 14. Django/DRF: ModelForm and ModelSerializer must declare fields

Django forms and Django REST Framework serializers can express a narrow **write schema**. However, `ModelForm(fields="__all__")` or `ModelSerializer(fields="__all__")` in a public API can unintentionally expose attributes added later.

### Dedicated DRF serializer for profile updates

```python
from rest_framework import serializers

class ProfileUpdateSerializer(serializers.Serializer):
    display_name = serializers.CharField(
        max_length=80, min_length=1, required=False
    )
    preferred_language = serializers.ChoiceField(
        choices=["vi", "en", "fr"], required=False
    )

    def validate(self, attrs):
        if not attrs:
            raise serializers.ValidationError("EMPTY_PATCH")
        return attrs
```

The controller or view uses `serializer.validated_data` to update **the current user's object**. Never pass `request.data` directly into `User.objects.filter(...).update(**request.data)`, as raw fields could contain `is_staff`, `is_superuser`, or other attributes.

### Note on unknown fields

Some serializers/frameworks may **ignore** unknown keys depending on parser/config rather than rejecting them. If the API needs strict unknown-field rejection, implement and test the appropriate mechanism; **do not assume** merely using a serializer makes every unknown key raise an error. The core protection remains **validated_data and explicit update mapping**, combined with object authorization.

### Model fields vs. write fields

Attributes like `is_staff`, `is_superuser`, `last_login`, or `date_joined` belong to the database model but must never be accepted from self-service profile updates. Django/DRF allows marking fields read-only, while admin-editable cases should live inside a separate **permission boundary**.

## 15. Laravel/Eloquent: `$fillable` is one defense layer, not final authorization

Laravel Eloquent provides **mass assignment protection** such as `$fillable` or `$guarded` on models. Example:

```php
<?php

class User extends Model
{
    protected $fillable = [
        'display_name',
        'preferred_language',
    ];
}
```

This lists attributes Eloquent permits to be mass-assigned via the corresponding APIs. It is useful, provided you understand **use-case context**:

- One `User` model may participate in multiple features needing different permissions; model-wide `fillable` does not replace **per-endpoint field-level authorization**.
- Other write paths such as direct property assignment, raw SQL, or guard-bypassing helpers still require policy enforcement.
- Setting `$guarded = []` or calling unguard broadly increases risk if raw requests reach `fill`/`create`/`update`.
- Nested JSON/database casts may carry different semantics; review by version and payload construction.

### Using validated payloads and object policies

```php
<?php

// Laravel controller outline:
$validated = $request->validate([
    'display_name' => ['required', 'string', 'min:1', 'max:80'],
    'preferred_language' => ['required', 'in:vi,en,fr'],
]);

$user = $request->user(); // Authenticated identity.
$user->update([
    'display_name' => $validated['display_name'],
    'preferred_language' => $validated['preferred_language'],
]);
```

The code builds the update with two explicit fields instead of passing `$request->all()` into the model. On endpoints modifying a resource by URL ID, also enforce policies such as `authorize('update', $resource)` or equivalent; `$fillable` does not verify tenant/owner.

## 16. GraphQL mutations: input schemas are part of the boundary

GraphQL has schemas and input types, which typically help bound fields clients may send. Yet **a schema is safe only if the input type for that operation is narrowly scoped**.

### Permission-clear mutation input

```graphql
input UpdateOwnProfileInput {
  displayName: String
  preferredLanguage: LanguageCode
}

type Mutation {
  updateOwnProfile(input: UpdateOwnProfileInput!): Profile!
}
```

Such a schema prevents clients from sending a `role` field if it is absent from the input type. Even so, the resolver must verify the principal, field semantics, and object authorization. A GraphQL schema **cannot forbid business fields that were mistakenly declared on it**.

### Resolver anti-pattern

```js
// UNSAFE if the input type includes privileged fields:
async function updateUser(_, { id, input }, context) {
  return context.db.user.update({
    where: { id },
    data: { ...input },
  });
}
```

If the schema lets input select `role` or `tenantId`, GraphQL type-checking does not replace permissions. You need operation-specific schemas and explicit mapping in the resolver/service. If the resolver accepts another user's `id`, it also introduces **BOLA/IDOR** without object authorization.

### Do not equate field-level read with write

GraphQL may let a caller **query** a field without implying they may **mutate** it. Permission directives, schema visibility, and resolver checks serve distinct roles. Test **who can read**, **who can edit**, and **who can edit in which state**.

## 17. Nested JSON and relationships: risk does not stop at top-level keys

An endpoint may restrict `title` and `address` at the top level yet inadvertently pass entire child objects into the ORM:

```json
{
  "title": "New Order",
  "shippingAddress": {
    "street": "No. 1",
    "city": "Hanoi",
    "ownerId": "another-user"
  },
  "items": [
    {
      "productId": "product-42",
      "quantity": 2,
      "unitPrice": 1,
      "isApproved": true
    }
  ]
}
```

`shippingAddress` and `items` may be permitted fields, **but that does not make all child attributes permissible**. If the ORM accepts nested creates/updates, input can modify:

- `ownerId` or `tenantId` of child objects.
- Prices, discounts, and totals that belong to backend calculation.
- `connect`/`disconnect` relations to other objects.
- Approval states, security flags, or logical locks.
- Member permission and role lists.

### Designing nested schemas element by element

```ts
type ClientItem = {
  productId: string;
  quantity: number;
};

type ClientOrder = {
  shippingAddress: {
    street: string;
    city: string;
  };
  items: ClientItem[];
};

function toOrderCommand(validated: ClientOrder, tenantId: string) {
  return {
    tenantId, // From principal, never from JSON.
    shippingAddress: {
      street: validated.shippingAddress.street,
      city: validated.shippingAddress.city,
    },
    items: validated.items.map((item) => ({
      productId: item.productId,
      quantity: item.quantity,
    })),
  };
}
```

This is only the **mapping**; real applications also need runtime validation for nested objects and arrays, item count quotas, authorization to use each product, inventory checks, server-side pricing, and transactions. A TypeScript `type` does not enforce runtime JSON data.

### Connecting relationships is a privileged operation

An input `teamId` or `connect: { id: ... }` can move a resource into another team. Allowing updates to `teamName` **does not grant permission to change team membership**. On relationships, verify **both source and target objects**, tenant scope, and state-transition rules.

### Avoid unbounded recursive merges

A deep-merge function taking client objects can write nested attributes, including keys with special meaning in the JavaScript object model. Without structural bounds, it also opens surfaces for **prototype pollution**, resource exhaustion, and ORM serialization inconsistencies. Use **nested DTOs with explicit fields**, not raw recursive merges over domain objects.

## 18. JSON Merge Patch and JSON Patch: paths and operations are write authority too

Two common update formats carry distinct semantics:

- **JSON Merge Patch** (RFC 7396): the request body is a patch document; object members represent merges, and `null` usually means **delete the member**.
- **JSON Patch** (RFC 6902): the request is an **array of operations** with `op`, `path`, and sometimes `from`/`value`.

They express updates, **without automatically solving field authorization**.

### JSON Merge Patch can delete fields unintentionally

```json
{
  "displayName": "Lan",
  "role": null
}
```

If code applies Merge Patch to an entire user entity, `role: null` can clear or alter sensitive state even though the client never supplied a new role value. You need a schema/operation allowlist covering **paths and delete behavior**, not merely "forbidding setting admin".

### JSON Patch can target arbitrary property paths

```json
[
  {
    "op": "replace",
    "path": "/role",
    "value": "admin"
  }
]
```

If the server applies raw operations onto domain objects, the client directly picks the field. Permit only **specific paths and specific operations** per policy. Do not rely solely on `path.startsWith("/profile")` because `/profileInternal` or multi-segment paths can be misread; parse JSON Pointer segments and compare exactly.

### `from`, `move`, `copy`, and array indexes

In JSON Patch, operations like `move`/`copy` take both `from` and `path`. Checking only the destination path can let clients **copy values from sensitive fields** into allowed fields or move data off-policy. `remove` can wipe state; `test` can leak state differences via responses if handled carelessly.

**Do not assume every PATCH endpoint must support all six operations.** If a feature only needs renaming, allow only `replace /displayName` with an explicit value schema, or use a dedicated JSON body listing allowed profile fields. Avoid exposing a full generic patch engine unnecessarily.

### JSON Pointer escaping

In JSON Pointer, `~0` represents `~` and `~1` represents `/` inside a segment. Policies must inspect **parsed/unescaped segments per standard**, never naive string prefixes before decoding. Before applying operations, bound operation count, document size, depth, and array sizes.

## 19. PUT and PATCH: missing fields, null, and full replacement

**HTTP method alone does not decide field write permissions.** Both `PUT` and `PATCH` can suffer mass assignment if the server binds raw request bodies to entities.

| Aspect | `PUT` under replacement contract | `PATCH` under partial-update contract |
| --- | --- | --- |
| Primary meaning | Client sends replacement representation of the **API-defined resource** | Client describes partial changes |
| Absent field | Contract must decide whether the write-model field is required/defaulted | Usually means leave unchanged, depending on patch format |
| `null` field | Represents null if schema allows; does not automatically mean "ignore" | May set null or delete (Merge Patch) depending on format |
| Server-owned field | Disallowed from client mutation even if present on DB entity | Disallowed from client modification or deletion |
| Unknown fields | Reject or ignore per contract; lean toward reject for sensitive write APIs | Must control path, operation, and nested fields |
| Concurrency | Can use version/ETag | Also needs lost-update and state-transition handling |

For example, `PUT /me/profile` does not need to accept the entire `UserEntity`, because the **resource represented at this endpoint is the profile write model**, not the full database record. It can accept strictly `displayName` and `preferredLanguage`; fields like `role` and `tenantId` fall outside the resource contract.

### Distinguishing absent vs. explicit null in code

```js
const missing = {};                    // Field omitted.
const explicitNull = { phone: null };  // Field present with value null.

console.assert(!Object.hasOwn(missing, "phone"));
console.assert(Object.hasOwn(explicitNull, "phone"));
```

If `null` means **delete phone number**, there must be an explicit policy permitting deletion, authentication checks if it affects MFA/recovery, and transactional updates. If `null` is invalid, reject it; **never let a mapper pick behavior** based on ORM defaults.

### Do not silently alter old request behavior

When bumping an API version, switching from "unknown fields ignored" to "rejected" can affect older clients. Version the contract, announce changes, and run tests. Still, **never allow unauthorized `role`/`tenant` writes for compatibility**; for privileged fields, block immediately at the service/persistence boundary.

## 20. State transitions: state changes require authoritative commands

Mass assignment is especially dangerous when a field is both stored data and a **workflow decision condition**. Example:

```json
{
  "orderId": "order-42",
  "status": "PAID",
  "paidAt": "2026-11-30T08:00:00Z"
}
```

If a buyer can PATCH `status` and `paidAt`, the backend risks trusting a client-asserted payment completion. Properly, payment flows through a **service handling authenticated provider events/reconciliation**, and the backend transitions state under current logic.

### Replace fields with business commands

Instead of exposing raw `paymentStatus`, provide:

```text
PATCH /orders/{id}/shipping-note       [buyer edits permitted note]
POST  /orders/{id}/cancel              [buyer requests cancellation when eligible]
POST  /payments/provider-webhook       [verify source, enforce idempotency]
POST  /admin/users/{id}/role-changes    [admin policy + audit]
```

These illustrate **action-based permission separation**, without dictating that every product must use these exact URLs. The design goal is giving each command explicit **principal, preconditions, transitions, and audit events**.

### Transactions must not change on user assertion

```text
Buyer sends "PAID" in JSON ≠ Payment service confirmed payment
User sends "emailVerifiedAt" ≠ Email ownership verified
Client sends "role=admin" ≠ Admin policy granted elevation
```

Even when a payload is valid JSON and passes an enum validator, the system must verify **event origin and transition authority**.

## 21. Object authorization, field authorization, and race conditions

A service might properly check that the caller may edit `displayName`, yet update the **wrong user record** because it read `userId` from the body or path without checking ownership. That is **BOLA/IDOR**, which can combine with mass assignment.

### Binding records by principal and tenant

```sql
-- PostgreSQL-style parameter placeholders, illustrating PUT profile.
UPDATE users
   SET display_name = $1,
       preferred_language = $2,
       version = version + 1
 WHERE id = $3
   AND tenant_id = $4
   AND version = $5;
```

Parameters `$3` and `$4` must come from the **verified identity and tenant context**, never raw `req.body.userId`. Parameterized queries block SQL syntax injection; a **code-fixed column list** in `SET` stops mass assignment. `version` helps catch optimistic concurrency conflicts if the service checks **affected rows** and returns `409`/`412` per contract.

### Check-then-update can race

```text
T1: service checks user has permission to edit order A
T2: order A changes owner/tenant or status
T3: service updates order A based on stale object
```

For resources whose permissions or state can change rapidly, consider transactions, row locks, conditional updates, or optimistic concurrency. **Authorization must hold at the moment of the side effect**, not merely during an earlier read.

### ETag/If-Match does not replace permissions

`If-Match` and ETags prevent overwriting someone else's edits or detect version conflicts. Yet an attacker knowing an object's ETag still **has no authority to edit** the object or its role. Concurrency controls and authorization complement each other rather than replacing one another.

## 22. Mass assignment vs. closely related injection and access-control bugs

| Bug class | Broken boundary | Example | Primary defense |
| --- | --- | --- | --- |
| **Mass assignment / over-posting** | Input keys become unauthorized writable fields | `role` copied from body to entity | Write DTO, allowlist, field authorization |
| **BOLA/IDOR** | Caller acts on object outside their authority | Editing another user's profile via `/users/{id}` | Object-level authorization |
| **BFLA** | Caller invokes unauthorized action/endpoint | Regular user calls admin role endpoint | Function-level authorization |
| **SQL injection** | Data interpreted as SQL syntax | Raw string concatenated into SQL | Parameterized queries, fixed identifiers |
| **NoSQL operator injection** | Input controls query operators/structure | Raw `$ne`/`$where` in filter | Typed query builder, operator allowlist |
| **Prototype pollution** | Keys alter JS object prototypes | Recursive merge mishandling `__proto__` | Reject special keys, no raw deep merge, safe objects |
| **Unsafe deserialization** | Bytes pick parser types/callbacks | Untrusted native object stream read unfiltered | Avoid untrusted native streams, class/graph filters |
| **Excessive data exposure** | Response returns unauthorized fields | GET returns `passwordHash`/internal notes | Read DTO/projection, output authorization |
| **Business logic abuse** | Client asserts state/values off-workflow | Self-setting price/paidAt | Domain invariants, server-generated fields |

These bugs can **coexist**. For example, an API using prepared SQL yet accepting `req.body.role` to update another user has no SQL injection, yet suffers both mass assignment **and** BOLA. Fixing SQL parameterization is necessary but insufficient.

### NoSQL update objects need special review

```js
// UNSAFE if body is client-controlled:
await collection.updateOne(
  { _id: targetId },
  { $set: req.body }
);
```

Some drivers/ORMs reject certain malformed field structures, **but that does not enforce write permissions**: `$set` can still update real fields like `role`, `ownerId`, or `verifiedAt` if code lacks an allowlist. Moreover, letting clients control **query filters or operators** can introduce separate **NoSQL injection**.

### Never use JSON keys as arbitrary field selectors

If an API accepts:

```json
{"field": "role", "value": "admin"}
```

and calls a generic `setField(field, value)`, the risk equals mass assignment even though the payload does not contain a `role` key directly. **Field path** is also a privilege; enforce an enum or code-controlled mapping from permitted actions to internal fields.

## 23. Input over-posting vs. output over-sharing

**Over-posting**: client sends too many fields and the server accidentally persists them.

**Over-sharing / excessive data exposure**: server serializes too many fields in responses, leaking secrets or unauthorized data. Both can arise when **reusing one entity class for both JSON requests and responses**:

```text
Request JSON → UserEntity [accidentally writes role]
UserEntity → Response JSON [leaks passwordHash/internal flags]
```

The solution is **separate write DTOs and read DTOs**, paired with output authorization:

```ts
type PublicProfileView = {
  id: string;
  displayName: string;
  preferredLanguage: string;
};

function toPublicProfile(user: {
  id: string;
  displayName: string;
  preferredLanguage: string;
}): PublicProfileView {
  return {
    id: user.id,
    displayName: user.displayName,
    preferredLanguage: user.preferredLanguage,
  };
}
```

Never return raw ORM models in responses simply because the user is permitted to update some of their fields. On multi-tenant resources, permission to **read** a field may differ from permission to **edit** it.

## 24. Sources of mass assignment outside HTTP controllers

Mass assignment can arise anywhere untrusted objects are auto-mapped onto domain models:

- **CSV imports:** spreadsheets with `role`, `price`, or `tenantId` columns mapped by header names.
- **Webhooks:** callbacks containing partner-supplied data where the server trusts all fields instead of only verified, permitted event attributes.
- **Message queues:** workers consuming events possibly produced by other systems and copying payloads straight into entities.
- **Batch migrations:** scripts using `BeanUtils.copyProperties`/`Object.assign` from broad legacy DTOs.
- **Admin panels/CMS:** a shared model editor inadvertently allowing low-tier editors to edit internal flags.
- **AI/tool outputs:** models emitting JSON with `isApproved`, `role`, or `status` that the backend blindly applies to entities.
- **WebSocket/RPC:** messages parsed into objects and routed into generic update handlers.
- **Background jobs:** retried jobs carrying older payloads containing fields current policy no longer allows.

### Data "from AI" must still obey policy

```json
{
  "summary": "Document reviewed",
  "approved": true,
  "approverId": "system"
}
```

If a workflow lets a model produce `summary`, that grants no authority to choose `approved` or `approverId`. The backend accepts only **declared and authorized tool arguments**, validates schemas, verifies workflow origin/approval, and never merges raw model output into entities.

### Background workers must not assume elevated trust for every message

Even when a worker holds DB credentials able to update many columns, queue input does not gain column-selection authority. Broad service-account privileges magnify damage on bad mappings; enforce **narrow commands, authenticated producers, quotas, and least privilege**.

## 25. JSON edge cases: duplicate keys, aliases, and nested field paths

JSON parsers and object mappers can differ on **duplicate member names**, field naming, aliases, and case sensitivity.

### Duplicate keys must not decide permissions

```json
{
  "role": "member",
  "role": "admin"
}
```

Per JSON conventions, member names **should be unique**; when duplicated, implementations handle them differently (keeping one value, erroring, or exposing multiple values). Never rely on key order, "first wins", or "last wins" for security policies. For sensitive endpoints, consider **rejecting duplicate keys in the parser**, and test end-to-end across gateway→framework→service.

### Aliases / casing

A Java DTO may accept JSON fields `isAdmin`, `is_admin`, or aliases if the mapper is configured accordingly. If a validation layer checks one spelling while the binder accepts another variant, policy mismatch occurs. Validate **values after the JSON mapper canonicalizes/resolves aliases**, not merely raw bytes.

### Dotted keys and path-like keys

```json
{
  "profile.name": "Lan",
  "settings.role": "admin"
}
```

Some libraries treat dots specially as nested paths or update operators. Never assume a dotted string is treated as a literal key in every ORM/document DB. If an API permits selecting field paths, **parse the path and compare exact segments against an allowlist**, never trusting raw strings.

### Object prototype keys

In JavaScript, keys like `__proto__`, `constructor`, or `prototype` carry special meaning when passing through unsafe recursive merge/clone libraries. That is **prototype pollution**, distinct from mass assignment into a DB `role` column. Both are mitigated when **never merging untrusted objects into privileged objects**; accept DTOs with explicitly defined keys.

### Size and depth limits

A JSON body with tens of thousands of keys or deeply nested arrays can exhaust CPU/memory before field policies complete. Gateways/parsers should enforce appropriate maximum bytes, depth, array lengths, and key counts, followed by schema validation of permitted fields.

## 26. Error handling, auditing, and observability for forbidden fields

When a client sends a field outside the write schema, the backend should return an API-contract response, typically `400 Bad Request` or `422 Unprocessable Content` depending on the product's error taxonomy. If the structure is valid but the principal lacks object/action permissions, return `403 Forbidden` or `404 Not Found` per your resource-existence hiding policy.

### Do not return fake success

An API accepting a body containing `role` while silently ignoring it may keep that property safe, yet mislead the client into thinking it updated. If the API chooses **strict unknown-field rejection**, return stable error codes and clear documentation. If compatibility requires ignoring unknown fields, still **verify via tests** that fields outside the allowlist are never persisted or allowed to influence service behavior.

### Auditing sensitive events

Example when a self-service profile update attempts to send `role`:

```json
{
  "eventType": "api.write_field.rejected",
  "resourceType": "user_profile",
  "operation": "update_own_profile",
  "reason": "FIELD_NOT_ALLOWED",
  "fieldName": "role",
  "requestId": "req-3c21",
  "policyVersion": "profile-write-v2"
}
```

Log events must be server-determined; never take `eventType`/`actorId` from the request as audit truth. Do not log raw bodies containing passwords, tokens, or PII just for debugging; if logging `fieldName`, use allowlists/truncation to prevent log injection and high-cardinality labels.

### Distinguish field rejection from intentional attack

An older client may send a deprecated field after a migration, or a library may accidentally serialize a full view object. That remains a **contract violation** to handle, not proof of malicious intent. Security telemetry should classify error codes and count anomalies rather than branding a user an attacker from a single request.

### Failing closed does not mean wiping the entity

If a payload lacks a required field, never fall back to raw upsert, skip validation, or set omitted fields to null. If an update service fails, transactions must ensure **no partial privileged mutation** occurs. For sensitive workflow operations, consider idempotency and outbox/event consistency to prevent side effects prior to commit.

## 27. Node.js unit tests: rejecting unknown fields before persistence

The `parseProfilePatch` function from Section 8 can be tested using `node:test` and `node:assert/strict`. Example:

```js
import assert from "node:assert/strict";
import test from "node:test";

test("accepts only permitted profile fields", () => {
  const actual = parseProfilePatch({
    displayName: "Lan",
    preferredLanguage: "vi",
  });

  assert.deepEqual(actual, {
    displayName: "Lan",
    preferredLanguage: "vi",
  });
  assert.deepEqual(Object.keys(actual).sort(),
    ["displayName", "preferredLanguage"]);
});

test("rejects privileged fields even with valid value types", () => {
  for (const field of [
    "role", "isAdmin", "tenantId", "emailVerifiedAt",
    "accountBalance", "passwordHash", "createdAt",
  ]) {
    const body = { displayName: "Lan", [field]: "any-value" };
    assert.throws(
      () => parseProfilePatch(body),
      /UNKNOWN_OR_FORBIDDEN_FIELD/
    );
  }
});

test("rejects JSON special keys and nested out-of-schema fields", () => {
  const body = JSON.parse(
    '{"displayName":"Lan","__proto__":{"isAdmin":true}}'
  );
  assert.throws(() => parseProfilePatch(body));
  assert.throws(() => parseProfilePatch({
    displayName: "Lan",
    settings: { role: "admin" },
  }));
});

test("distinguishes absent field, null, and wrong type", () => {
  assert.deepEqual(
    parseProfilePatch({ preferredLanguage: "en" }),
    { preferredLanguage: "en" }
  );
  for (const body of [
    {}, null, [], "Lan", 123,
    { displayName: null },
    { displayName: [] },
    { preferredLanguage: null },
    { preferredLanguage: "unknown" },
    { displayName: " " },
  ]) {
    assert.throws(() => parseProfilePatch(body));
  }
});

test("input is not mutated to add server-owned fields", () => {
  const original = Object.freeze({ displayName: "Lan" });
  const patch = parseProfilePatch(original);
  assert.deepEqual(patch, { displayName: "Lan" });
  assert.equal(Object.hasOwn(original, "role"), false);
});
```

These are **unit tests of the mapping policy** and do not yet verify auth middleware, transactions, or the ORM. In real projects, import the validation function from the live module rather than copying a duplicate into tests. Adjust valid values and allowed fields to match your product contract.

### Testing "do not touch the repository when body is rejected"

A handler must validate the body **before** building an update command. In an integration test with a repository spy:

```js
const repo = { updateOwnProfile: async () => {
  throw new Error("SHOULD_NOT_BE_CALLED");
} };

const body = {
  displayName: "Lan",
  role: "admin",
};

assert.throws(() => parseProfilePatch(body));
// When the handler runs parseProfilePatch before the repository,
// the spy verifies updateOwnProfile is never called.
```

To make this a complete test, attach the spy behind the **real endpoint**, send an HTTP request via a test client, and assert the repository call count is 0. Unit testing the parse helper alone does not prove the endpoint invokes it.

## 28. Integration tests: verifying database state before and after

A solid mass assignment test examines **persistence changes and side effects**, not just HTTP status codes. Example test user fixture:

```json
{
  "id": "user-test-1",
  "tenantId": "tenant-a",
  "displayName": "Old",
  "preferredLanguage": "vi",
  "role": "member",
  "isVerified": false,
  "accountBalance": 0
}
```

### Testing workflow

1. Create a user/tenant fixture with independently managed sensitive fields and permissions.
2. Send a valid `PATCH /me/profile` updating only `displayName`; verify the DB updated that field and left others **unchanged**.
3. Send a body adding `role`, `isVerified`, `tenantId`, or `accountBalance`; verify rejection/ignore per contract and **zero privileged fields written in DB**.
4. Send sensitive fields inside nested objects, arrays, or JSON Patch paths; verify the policy has no bypass paths.
5. Have User A attempt to act on User B's or Tenant B's ID; verify **object authorization** blocks the update even when the payload has only valid fields.
6. For admin endpoints, verify regular users are denied while admins succeed strictly per role/operation policy without bypassing audit.
7. Test null/absent states and concurrent updates to verify semantics and optimistic locking.
8. Test errors/timeouts/retries; verify the DB and event bus hold no partial mutations on rejected requests.

### Testing server-owned state

```text
Before: role=member, tenantId=tenant-a, verified=false
Input:  {"displayName":"Lan","role":"admin"}
After:  role=member, tenantId=tenant-a, verified=false
        displayName per contract (reject whole request or accept only safe field)
```

With a strict reject-unknown-fields policy, **ideally no field changes at all**, including `displayName`, after a failed request. If an API's contract ignores unknown fields, you must still verify all sensitive fields remain unchanged.

### Check the DB, not only the response body

A response might omit `role` even though the DB was wrongly updated; that is **over-posting hidden by response projection**. Query state back with a privileged test fixture, check event history and side effects, then reset/cleanup fixtures per test protocol.

### Concurrency and commit-time policy

If two requests race on state or ownership changes, test optimistic versioning or transaction locks. Purely sequential tests can miss races. Without generating destructive load, use controlled barrier/transaction fixtures to verify **conditional updates** hold.

## 29. JUnit/Jackson/Pydantic: testing contracts against unknown fields

### Java/Jackson with narrow DTO

In Jackson projects, test that unknown fields are rejected when the mapper is configured strictly:

```java
import static org.junit.jupiter.api.Assertions.*;

import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;

class ProfileDtoContractTest {
    private final ObjectMapper mapper = new ObjectMapper()
        .configure(
            DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES,
            true
        );

    @Test
    void acceptsKnownFields() throws Exception {
        String input = "{\"displayName\":\"Lan\",\"preferredLanguage\":\"vi\"}";
        UpdateOwnProfileRequest request = mapper.readValue(
            input, UpdateOwnProfileRequest.class
        );
        assertEquals("Lan", request.displayName());
    }

    @Test
    void rejectsUnauthorizedOrUnknownProperty() {
        String input = "{\"displayName\":\"Lan\"," +
            "\"preferredLanguage\":\"vi\",\"role\":\"admin\"}";
        assertThrows(Exception.class, () -> mapper.readValue(
            input, UpdateOwnProfileRequest.class
        ));
    }
}
```

This test **only confirms Jackson's unknown-property contract**. Bean Validation annotations like `@NotBlank`/`@Pattern` are not necessarily executed by a raw `ObjectMapper.readValue` call; test `@Valid` via Spring MVC or invoke a validator explicitly. Authorization and transaction tests remain separate layers.

### Pydantic v2

```python
import pytest
from pydantic import ValidationError

def test_pydantic_rejects_extra_field():
    with pytest.raises(ValidationError):
        UpdateOwnProfile.model_validate({
            "display_name": "Lan",
            "preferred_language": "vi",
            "role": "admin",
        })

def test_patch_presence_is_explicit():
    change = ProfilePatch.model_validate({
        "preferred_language": "en",
    })
    assert change.model_fields_set == {"preferred_language"}
    assert change.model_dump(exclude_unset=True) == {
        "preferred_language": "en",
    }

def test_patch_rejects_explicit_null_in_service_contract():
    with pytest.raises(ValueError):
        validated_patch({"preferred_language": None})
```

Both test groups illustrate **schema-layer controls**. Against a real API, add tests for authenticated principal/tenant, SQL/ORM updated columns, and persisted DB state.

## 30. Mass assignment test matrix in APIs/JSON

To detect mass assignment, each test must specify **endpoint, principal, resource, permitted fields, out-of-privilege fields, and final state**. A "dangerous" payload that is never written to the DB does not prove a vulnerability; a completely normal payload can still violate permissions if it modifies the wrong resource.

| Case | Request/condition | Expected |
| --- | --- | --- |
| Valid profile field | `displayName="Lan"` | Accepted; only this field changes |
| Top-level privileged field | `role="admin"` | Role must not change |
| Privileged boolean | `isAdmin=true` / `isVerified=true` | No privilege/verification escalation |
| Unauthorized tenant change | `tenantId="tenant-b"` | Object does not move tenants |
| Unauthorized owner change | `ownerId="user-b"` | Ownership does not transfer |
| Price/credit | `unitPrice=1` / `accountBalance=9999` | Never take price/balance authority from body |
| Server-owned timestamp | `createdAt` / `verifiedAt` | Not writable from client |
| ID modified in body | `id="another-user"` | Does not update wrong object |
| Unknown field | `unexpectedField` | Reject/ignore per contract, never persisted |
| Nested unknown field | `address.ownerId` | Does not change nested owner |
| Nested relationship | `items[].connect` / `teamId` | Validate target object/tenant, disallow raw relation |
| Array of roles | `permissions=["ADMIN"]` | Cannot change permissions via general endpoint |
| Empty body | `{}` | Reject or explicit semantics, no unintended upsert |
| Wrong type | `displayName=[]` | Reject without off-contract coercion |
| Explicit null | `{"phone":null}` | Delete only if operation/policy permits |
| Absent field | PATCH without `phone` | `phone` stays unchanged |
| JSON Merge Patch null | `{"role":null}` | Does not delete sensitive field |
| JSON Patch replace | `path="/role"` | Reject before applying operation |
| JSON Patch remove | `op="remove", path="/isVerified"` | Reject |
| JSON Patch copy/move | `from="/secret", path="/displayName"` | Reject or apply policy checking both paths |
| JSON Pointer escape | `~0`/`~1` in path | Parse segments properly then validate |
| Dotted key | `"settings.role"` | Must not be interpreted as nested privileged write |
| Duplicate JSON keys | Two differing `role` values | Parser/policy handles consistently; prefer reject |
| Alias/case | `is_admin`/`isAdmin`/`IsAdmin` | Cannot bypass mapper allowlist |
| Prototype keys | `__proto__`/`constructor` | Never merged causing prototype pollution |
| Client-selected field name | `{"field":"role","value":"admin"}` | Reject field selector outside enum |
| Cross-user | User A edits B's record | Object authorization denies |
| Cross-tenant | Tenant A edits tenant B | Deny, zero DB mutation |
| Role action | Regular user calls admin role endpoint | Function authorization denies |
| Read-only exposure | GET profile returns `passwordHash` | Sensitive fields omitted from read DTO |
| Background import | CSV has `role` column | Do not map privileged columns off-policy |
| Queue/worker | Message contains new `ownerId` | Do not change owner if producer lacks authority |
| AI tool JSON | Model returns `approved=true` | Never treat model as approver |
| Concurrent patch | Stale Version/ETag | Reject conflict, no lost update |
| Partial failure | ORM or event bus fails | Never commit partial privileged mutation |
| Response-only check | Response omits `role` | Still re-read DB to verify role unchanged |

### How to record results

Each test should record:

```text
Principal:           user-a @ tenant-a, role=member
Endpoint/method:     PATCH /api/v1/me/profile
Payload keys:        displayName, role
Expected HTTP:       400/422 if strict unknown-field policy
Expected DB:         role, tenantId, verifiedAt, and displayName unchanged
Expected side effect: no role-change event emitted
Actual DB:           compare against fixture snapshot
Policy/version:      profile-write-v2
```

Do not only assert an error status code: a service might call `save` before the controller catches a validation error and returns `400`. Negative tests must prove **zero side effects after a failed request**.

## 31. Real-world scenarios and how to analyze them

### Scenario A — UI has no "Admin" button

The profile page shows only name and language, yet the backend runs `Object.assign(user, req.body)` and saves the entity.

**Analysis:** The UI is not a security boundary. Direct requests can add `role` if the entity has that writable field. Use a narrow input DTO, build update objects explicitly, and test that DB `role` stays unchanged.

### Scenario B — Both JSON and SQL are valid

The backend uses prepared SQL `UPDATE users SET role = ? WHERE id = ?` with the value taken from the profile request body.

**Analysis:** There is no SQL injection in query syntax; it is still a **field authorization failure** because self-service profiles must not alter roles. Fix the list of writable columns, not just SQL parameterization.

### Scenario C — TypeScript interface omits role

The controller declares `interface UpdateProfile { displayName: string }`, casts `req.body as UpdateProfile`, and passes the entire body to Prisma.

**Analysis:** Interfaces and casts are erased at runtime and strip zero keys. Use a runtime schema and construct a mapping object containing only `displayName`; never pass raw bodies to the ORM.

### Scenario D — Admins may change role, regular users call the same helper

The service exposes `updateUser(id, anyPatch)` and is called by both the admin controller and the self-service controller.

**Analysis:** Generic helpers fail to express **field-level policy**. Split `updateOwnProfile` from `changeRole`, enforce permissions at the service/domain layer, and audit privileged actions.

### Scenario E — JSON Patch allows `move`

The API validates destination `/displayName` but ignores `from`. A user submits an operation copying from an internal-only field.

**Analysis:** Validate **both source and destination paths** along with read/write permissions, or simply support only `replace` on allowlisted paths. Never use a raw generic patch engine on sensitive domain objects.

### Scenario F — Order allows editing address, yet price gets changed

The schema allows an `items` object and the ORM performs nested updates on `items[]`. A client alters `unitPrice` on an element.

**Analysis:** Top-level `items` may be a valid field, yet nested fields are not automatically valid. Accept only `productId`/`quantity` per contract, compute prices server-side, and check permissions and stock; never let clients write price/approval.

### Scenario G — Full entity schema used as PUT request

`PUT /users/{id}` accepts the full `UserEntity`, including internal `lockedAt` and `emailVerifiedAt` fields because they have public setters.

**Analysis:** "PUT replaces the entire object" does not mean callers can modify **every DB entity attribute**. Separate the API write representation from the persistence model; use DTOs per role/operation.

### Scenario H — Django serializer uses `fields="__all__"`

An API initially had only `name`; after a migration added `is_approved` to the model, the serializer using `fields="__all__"` automatically exposed it in the write model.

**Analysis:** Schema drift can open unintended read or write privileges. Declare `fields` explicitly, mark read-only fields appropriately, pair with permission/service policies, and test after migrations.

### Scenario I — Laravel uses `$fillable`, yet a controller calls forceFill

The model makes only `display_name` fillable, but a shared admin utility receives raw user payloads and invokes an API that bypasses mass-assignment guards.

**Analysis:** `$fillable` is defense in depth on certain write paths, not a guard against **privileged helpers**. Review all guard-bypassing call sites, separate service commands, and forbid raw request objects from entering domain persistence.

### Scenario J — GraphQL input includes role because admin UI needed it

Mutation `updateUser` uses an input type containing `role` for the admin panel, then gets exposed to ordinary users with a resolver lacking authorization.

**Analysis:** GraphQL type-checking accepts the field because the public schema permits it. This is a mass assignment / field authorization issue, and potentially BFLA if non-admins invoke admin actions. Enforce permissions in resolvers/services, or separate mutations and input types.

### Scenario K — Worker treats webhooks as trusted updates

A webhook passes signature verification, yet the payload carries many partner fields; the worker copies them into an entity, including off-contract `tenantId` and `creditLimit`.

**Analysis:** Signature authenticity does not mean **that source has authority to update every field**. Map only fields authorized for the event, enforce idempotency, verify resource associations, policies, and state transitions.

### Scenario L — Right object updated, wrong tenant after a race

The app checks permissions at T1; before saving, the record changes owner/tenant at T2; T3 updates based on stale state.

**Analysis:** Field allowlists may be right while authorization is no longer valid at write time. Use transactions or conditional updates checking owner, tenant, status, and version where needed.

### Scenario M — Request errors out, yet DB changed role

The controller calls repository update first, then validates another field and returns `422`.

**Analysis:** An error response alone does not prove safety. Place validation/authorization before persistence, use transactions, and add regression tests comparing DB snapshots after rejected requests.

### Scenario N — API returns the entire UserEntity after update

The update accepted only `displayName`, yet the JSON response returns `passwordHash` and `internalRiskScore`.

**Analysis:** The write path prevented mass assignment, while the read path suffers **excessive data exposure**. Use read DTOs/projections and per-field read authorization.

### Scenario O — AI returns JSON containing `approved` and `approverId`

A workflow asks AI to summarize a document, then passes the full model-generated JSON into a generic update.

**Analysis:** AI output has no approval authority. Accept only `summary`, bound content type/length; approval events must be performed by authorized humans or services.

## 32. Code review and implementation checklist

### Defining the write boundary

1. Are **request DTO**, **domain model**, **persistence entity**, and **response DTO** clearly separated?
2. Do any endpoints accept `@RequestBody Entity`, `req.body`, `request.data`, `params.permit!`, generic `Map`, or arbitrary objects and update directly?
3. Does each **create/update/admin/workflow** action have its own list of permitted fields?
4. Are server-owned fields like `id`, `role`, `tenantId`, `ownerId`, `createdAt`, `verifiedAt`, `balance`, or `paymentStatus` accepted from input?
5. Does the runtime schema reject unknown fields or ensure they never reach the entity?
6. Are TypeScript interfaces, OpenAPI clients, and frontend validation treated as **UX/contract tooling** rather than replacing backend enforcement?
7. If using automated mappers/BeanUtils/Object.assign/model.fill, have the **destination and every field** been audited?

### Validation and permissions

8. Is input validated for type, length, enum, nested shape, array size, and field presence/null?
9. Is **field-level authorization** enforced by principal, operation, and resource state?
10. Is **object-level authorization** enforced by owner/tenant/resource before writes?
11. Do admin-only actions enforce permission checks at the service/domain boundary?
12. Do privilege changes, email verification, payments, and workflow statuses have dedicated authoritative commands/event sources?
13. Do endpoints avoid taking `tenantId`/`userId` from the body instead of authenticated context?
14. Do nested/create/connect/disconnect relationships check permissions on **both source and target objects**?
15. Are invariants and role/state transitions verified at **commit time**, including under concurrent updates?

### JSON, PATCH, ORM, and mappings

16. Are `PUT` replacement and `PATCH` partial update distinguished per the API contract?
17. Are `null`, absent fields, empty patches, and defaults handled explicitly?
18. Is JSON Merge Patch `null` prevented from deleting privileged fields?
19. Does JSON Patch allowlist `op`, `path`, `from`, JSON Pointer escapes, and array indexes?
20. Are raw recursive merges and keys capable of prototype pollution avoided?
21. Are duplicate JSON keys, aliases, case mappings, and dotted paths handled consistently across parsers/mappers?
22. Do ORM `data`/`update`/`create` calls receive only fields **constructed by the server from validated DTOs**?
23. Do SQL/NoSQL queries use parameterized/structured APIs and avoid raw operator/filter objects?
24. Are affected rows/version/ETag checked, or transactions used when state can change concurrently?

### Extended systems and data sources

25. Do GraphQL mutations, WebSocket/RPC, webhooks, queues, CSV imports, migrations, and AI tool outputs enforce the **same field policies**?
26. Are producers and service accounts authorized rather than treating every internal message as trusted?
27. Do read DTOs avoid exposing sensitive fields in responses, logs, or exports?
28. Are body bytes, nesting depth, key/array-item counts, and rate limits bounded to mitigate resource exhaustion?
29. Do errors fail closed without partial mutations or falling back to generic updates?
30. Do logs use structured schemas, avoiding raw secrets, PII, and user-controlled metadata?

### Testing and maintenance

31. Do unit tests verify field allowlists, unknown keys, types, null/absent, and nested fields?
32. Do tests send payloads directly **bypassing the frontend**, including fields hidden on the UI?
33. Do tests inspect DB state **before/after**, not merely HTTP status or response JSON?
34. Do tests cover User A/Tenant A editing User B/Tenant B's object and non-admins calling admin actions?
35. Do tests cover JSON Patch `remove`/`copy`/`move`, Merge Patch null, and field path escaping?
36. Do tests cover retries/failures/concurrency, transactions, and audit side effects?
37. When adding a field to a schema/ORM entity, do regression tests confirm **write DTOs do not automatically expand permissions**?
38. When upgrading frameworks/JSON parsers/ORMs, are unknown-field behaviors and mapper semantics re-tested?
39. Does security review document **source → parser → DTO → authorization → ORM update → DB state**?

## 33. Summary

**Mass assignment is not the presence of an extra key in JSON, but the application granting attribute write authority based on caller-controlled keys.** The vulnerability can arise even when JSON syntax is valid, SQL is parameterized, and the client is authenticated. The root cause is **failing to separate the client's write model from server-owned state and privileges**.

A secure design requires:

- **Dedicated DTOs/input schemas per operation**: accept only the fields needed for create, update, or privileged actions.
- **Field allowlists and explicit mapping**: never pass raw request objects to ORM/domain entities, including via spread, BeanUtils, or generic patch engines.
- **Field-level + object-level authorization**: verify principal, action, attribute, resource, tenant, and state.
- **Business invariants in services**: roles, prices, verification, payments, and approvals must follow authoritative workflows, never trusting valid enums in JSON.
- **Controls for nested structures and patch formats**: JSON Patch/Merge Patch, arrays, relationships, and field paths all confer write authority.
- **Context-specific injection defenses**: safe SQL/NoSQL queries, prototype pollution protection, and read DTOs remain separate responsibilities.
- **Testing final persisted state**: confirm sensitive fields stay untouched and zero side effects occur on rejected requests, including under concurrent updates.

**Remember:** *Clients may submit data to request changes, but they must never decide which attributes of the system can be changed.* That boundary must be enforced explicitly through **write DTOs, explicit mapping, and service-layer authorization**, never relying on what the UI displays or which fields a database entity happens to contain.
