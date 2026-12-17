# Controlling Deserialization into Objects: Keeping the Boundary Between Data and Authority

## 1. Why Is Deserialization a Security Design Decision?

**Deserialization** is the process of interpreting data encoded in a transport or storage format (JSON, YAML, XML, binary, messages, etc.) into structures a program can manipulate. In object-oriented programming, the result may be a map/dictionary, a **DTO** (*Data Transfer Object*), or an instance of a class with behaviors and access to system state.

If an application converts low-trust data directly into a **domain object** or **ORM entity** without clearly defining which fields may change, the sender can accidentally or intentionally affect internal attributes such as `role`, `tenant_id`, `owner_id`, `credit_limit`, or `is_verified`. With certain native object deserialization mechanisms, the risk is even greater: reconstructing an object can trigger class/library behaviors, leading to unexpected logic execution during the very act of reading data.

For example, a SaaS has an endpoint for updating a profile:

~~~http
PATCH /api/me/profile HTTP/1.1
Content-Type: application/json

{"display_name":"An","is_admin":true,"tenant_id":"tenant-B"}
~~~

The request should really only change `display_name`, yet if the framework automatically binds every key onto the `User` entity, the two internal fields can be affected. **Valid JSON does not mean an authorized business operation**. Even when the parser itself has zero vulnerabilities, **mass assignment/overposting** can still break permission boundaries.

This lesson belongs to the **Encapsulation** chapter of the **Secure Design Principles** module. The core point of encapsulation is **never letting outsiders directly edit state that carries invariants or authority**, allowing changes only through methods with explicit rules.

Links to secure design principles:

- **Least privilege:** inputs may affect only permitted fields/actions; parsers and workers run with minimal privileges.
- **Secure defaults:** never accept extra types, fields, classes, or permissive parsing modes simply because the caller omitted them.
- **Defense in depth:** constrain formats/parsers, DTOs/schemas, business policies, transactions, and database constraints.
- **Fail securely:** when parsing, type validation, or authorization fails, create no entities and commit no partial changes.
- **Trust boundaries:** identify the transition from untrusted bytes to structured data, and then to decisions and authoritative state.
- **Attack surface reduction:** avoid overly general deserializers, dynamic class loading, and unnecessary entry points.

**Learning objectives:** distinguish data parsing from reconstructing behavioral objects, recognize mass assignment and polymorphic deserialization, design the `bytes → DTO → authorization → domain command → persistence` pipeline, and test integrity and permission scope prior to deployment.

## 2. Distinguishing Parsing, Deserialization, Binding, and Hydration

These terms are sometimes used interchangeably, yet distinguishing them helps pinpoint **control gates**:

| Step | Description | Example | Risk |
|---|---|---|---|
| **Parsing** | Reading syntax and building basic structured representation | `JSON.parse(...)` creating a plain JS object | Parser exhaustion, malformed data, unexpected content/types |
| **Deserialization** | Turning serialized data into runtime values/objects | JSON → DTO; binary → object graph | Creating unintended types, special callbacks/hooks, type confusion |
| **Data binding** | Mapping input fields onto model attributes | Body `role` → `user.role` | Mass assignment, overposting, bypassing setters/validation |
| **Hydration** | Reconstructing an entity or object from storage/ORM | DB row → `UserEntity` | Assuming DB/cache is always valid, invalid state, construction side effects |
| **Domain command** | Permitted business action on an aggregate | `user.changeDisplayName(...)` | Permissions, state, invariants, and concurrency |
| **Persistence** | Committing changes to DB or external stores | SQL `UPDATE`, events, object files | Wrong tenant/owner, races, partial side effects |

**Not every parser executes code.** For example, standard `JSON.parse` in JavaScript creates plain data and does not pick an application class and run an arbitrary constructor merely because JSON contains a `type` field. Risk can still arise **afterward** when application code deep-merges, instantiates polymorphic types, invokes setters, or forwards data into an ORM.

Conversely, some native object serialization formats actively reconstruct graphs of behavioral objects. **Never treat them as equivalent to JSON DTOs just because both are called "deserialization."**

### 2.1. Where Trust-Level Transitions Occur

~~~mermaid
flowchart LR
    U["Untrusted client / file / message"] --> B["Bytes and size limits"]
    B --> PARSE["Safely configured parser"]
    PARSE --> DTO["DTO: bounded schema and types"]
    DTO --> POLICY["Authentication + authorization"]
    POLICY --> CMD["Domain command / invariant"]
    CMD --> DB[("DB / events / storage")]
    POLICY --> AUDIT["Audit"]
    CMD --> AUDIT
~~~

Arrows **do not mean data automatically becomes trusted** once parsed. At the DTO step, data may be valid in **shape** yet still unauthorized to mutate state. Only after policy and domain rules apply does an action have a valid basis to execute.

## 3. Threat Model for Deserialization into Objects

Before picking a library or annotation, determine:

1. **Input sources:** HTTP bodies, file imports, email attachments, webhooks, queues, caches, sessions, databases, backups, event replays, or third-party feeds?
2. **Who controls the bytes:** public users, tenant members, partners, faulty internal services, operators, or credentialed workloads?
3. **Mapping targets:** plain maps, request DTOs, domain entities, polymorphic runtime classes, objects holding connections/capabilities, or ORM entities?
4. **Protected assets:** roles, tenants, owners, sessions, money, PII, secrets, workflow approvals, databases, and operations?
5. **Attacker capabilities:** adding fields, swapping types, sending deeply nested objects, sending stale messages, claiming another tenant's resource IDs, exploiting parser/classpath gadgets?
6. **Failure behavior:** reject completely, default values, truncate, ignore fields, retry, or fall back to a more permissive deserializer?
7. **Execution points:** is the same input processed across secondary paths like batch imports, GraphQL, workers, cache restores, and admin tools?

### 3.1. Attack-Surface Table

| Area | Example Bug | Consequence |
|---|---|---|
| Native object deserializer | Reconstructing unexpected classes from client bytes | Side effects/execution of dangerous runtime behavior |
| Polymorphic binding | Trusting self-asserted `@type` or discriminator to pick privileged class | Invoking wrong command or object with different behavior |
| Auto-binding | Copying all keys onto `UserEntity` | Altering `is_admin`, `owner_id`, `account_status` |
| ORM hydration/update | Calling `merge`/`update` directly from body | Bypassing domain invariants and field permissions |
| Object ID/reference | Input carries out-of-tenant `customer_id` | Referencing/editing someone else's data |
| JavaScript deep merge | Writing special keys onto prototype-bearing objects | Prototype pollution and broken permission logic |
| Data format ambiguity | Duplicate keys, numeric/string differences, dropped unknown fields | Policy and code interpret data differently |
| Resource exhaustion | Deep nesting, huge strings, giant collections | CPU/RAM/stack exhaustion, degraded availability |
| Queue/cache payload | Trusting messages from a low-privilege producer | Confused deputy, replay, corrupted state |
| Migration/legacy | Old schema permitted a now-forbidden field | Policy bypass through compatibility paths |

### 3.2. Security Goals Must Be Evaluated Separately

- **Confidentiality:** sensitive fields must not be read or serialized back to unauthorized principals.
- **Integrity:** inputs cannot self-grant roles, alter owners, or bypass business invariants.
- **Availability:** parsers, converters, and object graphs cannot consume unbounded resources on untrusted requests.
- **Accountability:** state changes link to actor, source, action, resource, and audit; deserializers must not trigger untracked side effects.

A system whose parser resists crashes yet writes `is_admin=true` **is still insecure**; a system checking roles properly yet permitting unsafe native deserialization on an internal endpoint **still carries serious risk**.

## 4. Avoid Native Object Deserialization on Untrusted Data

In some languages, object serialization formats encode **class identities, object-graph references, and special hooks on reconstruction**. With such formats, untrusted input can trigger behavior far beyond "reading a data structure."

### 4.1. Ecosystem Examples

| Platform/Mechanism | Design Warning | Safer Direction |
|---|---|---|
| **Python `pickle`** | Unpickling untrusted input can trigger execution on load | Never unpickle client inputs; use JSON/data formats with explicit schemas |
| **Java native `ObjectInputStream`** | Object graphs/classes and classpath gadgets can trigger side effects on read | Never accept untrusted native Java object streams; prefer DTO schemas, filter classes when legacy use is unavoidable |
| **.NET `BinaryFormatter`** | Unsafe for untrusted data; removed/unsupported in modern .NET | Use schema/type-restricted serializers suitable for the platform |
| **PHP `unserialize`** | Object reconstruction can trigger magic methods/side effects | Never unserialize client data; prefer JSON DTOs |
| **YAML loaders permitting arbitrary constructors** | YAML tags/types can instantiate disallowed objects | Use safe loaders permitting only allowed data types |
| **XML binding / XStream-like object graphs** | Type binding and XML parser configs can expose broad surfaces | Constrain instantiable types; configure parsers safely, guarding against external entities |

**Specific risks depend on versions, libraries, classpaths, and configurations.** You cannot assume every use of JSON/YAML/XML is safe or every library shares one gadget mechanism. Yet **never letting client bytes choose an arbitrary runtime class** is an essential preventive principle.

### 4.2. Python Example: Never Use `pickle` for HTTP Input

~~~python
# UNSAFE: never unpickle bytes from an untrusted caller.
import pickle

def ingest_blob_bad(raw_request_body: bytes):
    return pickle.loads(raw_request_body)
~~~

Replacement direction:

~~~python
# Illustrative code: parse into data, then apply separate schema/permission checks.
import json

def parse_json_object(raw_request_body: bytes):
    if len(raw_request_body) > 16_384:
        raise ValueError("request too large")
    parsed = json.loads(raw_request_body)
    if not isinstance(parsed, dict):
        raise ValueError("expected JSON object")
    return parsed
~~~

**Do not misunderstand:** `json.loads` only mitigates part of the risk of **automatic class/behavior instantiation**; it does not check per-field types, duplicate keys, depth, tenant, role, or business permissions. Those remaining controls are designed in the sections below.

### 4.3. If Legacy Serialized Data Must Still Be Read

For legacy systems holding serialized blobs that cannot be replaced immediately:

1. Identify sources, trust boundaries, versions, and genuinely permitted data scope.
2. Avoid exposing native deserializers directly over HTTP, queues, or external file uploads.
3. Restrict reconstructable classes/types using library-supported filtering/allowlists; **do not treat that as an absolute guarantee** against every runtime bug.
4. Isolate processing processes, strip filesystem/network/credential access, and enforce resource limits where the threat model demands.
5. Verify storage provenance and signatures/integrity where fit; **signatures help only if the signer is an authoritative source for that data type**.
6. Maintain a migration plan toward schema-backed data formats and migration tests rather than keeping legacy deserializers indefinitely.

**Do not merely "sign pickle" and assume all risk vanishes**: if a low-privilege producer can submit signed payloads or a signed-blob store is abused, signatures do not replace authorization for object reconstruction.

## 5. Valid JSON Can Still Cause Mass Assignment

**Mass assignment (overposting)** occurs when the server assigns input fields directly onto an object containing **more attributes than the caller is permitted to edit**. This is a **data-binding/domain-design flaw**, requiring no parser exploit.

### 5.1. Anti-pattern: Binding the Entire Body into `UserEntity`

~~~python
# UNSAFE — illustrative only, never use in production.
def update_profile_bad(request, user_id):
    actor = authenticate(request)
    if actor is None:
        return response(401)

    user = orm.get(UserEntity, user_id)
    for field, value in request.json.items():
        setattr(user, field, value)
    orm.commit()
    return response(200)
~~~

Flaws:

- Authentication exists yet **no object-level authorization**; `user_id` could belong to someone else.
- `role`, `tenant_id`, `is_verified`, or `password_hash` can be overwritten if present on the entity.
- Setters or ORM hooks may trigger side effects when invoked with unexpected fields.
- Missing type checks, state checks, version checks, and business invariants.
- Reuses **one entity for both DB persistence and input contract**, blurring the boundary between requests and trusted state.

Adding `@Validated` or generic schema annotations on the entity **does not automatically stop** dangerous fields if the schema permits them.

### 5.2. Classifying Fields by Source of Authority

| Attribute | Who Decides It? | Accept Directly in Profile Request? |
|---|---|---|
| `display_name` | Profile owner within policy | Yes, after validation |
| `locale`, `timezone` | Profile owner or preference policy | Yes, if valid |
| `tenant_id` | Server from resource ownership/membership | No |
| `owner_id` | Authoritative domain workflow | No |
| `role`, `permissions` | Role grant/revoke workflow | No |
| `email_verified` | Email verification workflow | No |
| `mfa_enabled` | Security enrollment workflow | Never via profile patch |
| `billing_status` | Authorized billing workflow | No |
| `created_at`, `version` | Persistence/domain lifecycle | No, except explicit version precondition |
| `is_deleted`, `is_admin` | Specific privileged workflow | No |

The key is **attribute ownership**. Never let caller-supplied field names decide which action they are permitted to perform.

### 5.3. Pitfalls to Avoid Misunderstanding

- **Blacklisting a few dangerous fields:** easily misses new fields or aliases; prefer per-use-case allowlists.
- **Renaming `is_admin` to `_is_admin`:** not access control; JSON/ORMs may still bind it.
- **Hiding fields from responses:** does not prevent writes through requests.
- **Checking roles after commit:** events, emails, or data writes may already have fired.
- **Trusting the client UI not to show fields:** clients can craft arbitrary HTTP bodies directly.

## 6. Encapsulation via Dedicated DTOs and Domain Commands

A sustainable design **never binds user input directly into domain/ORM entities**. Create an action-specific **request DTO**, perform bounded parsing, validate, authorize, and then call a domain method.

~~~mermaid
flowchart TD
    R["HTTP JSON request"] --> L["Bound bytes, content type, depth"]
    L --> PARSE["Parse basic types"]
    PARSE --> DTO["ProfilePatch DTO: display_name, timezone"]
    DTO --> V{"Schema/types valid?"}
    V -- "No" --> ERR["400/422, no business side effects"]
    V -- "Yes" --> AUTH{"Actor allowed to edit exact user?"}
    AUTH -- "No" --> DENY["403/404, no commit"]
    AUTH -- "Yes" --> D["user.change_profile(...)"]
    D --> I{"Domain invariants and version?"}
    I -- "No" --> CONFLICT["409 or contract error"]
    I -- "Yes" --> DB["Scoped conditional UPDATE + audit"]
~~~

In this model:

- **DTO** defines which data may enter an action.
- **Validation** checks syntax, types, sizes, ranges, and schema invariants.
- **Authorization** checks whether the principal may perform that action on that resource.
- **Domain object** mutates state only through invariant-preserving methods.
- **Persistence** enforces tenant/resource scope and rejects stale-state writes.

### 6.1. Request DTOs Differ from Domain Entities

~~~text
ProfilePatchRequest {
  display_name?: string
  timezone?: string
}

UserEntity {
  id: UserId
  tenant_id: TenantId
  role: Role
  display_name: string
  timezone: string
  email_verified: bool
  mfa_state: MfaState
  version: int
  ...
}

Domain operation:
  change_profile(actor, display_name?, timezone?, expected_version)
~~~

`change_profile` is not a generic setter. It must ensure **only allowed fields** change, invariants hold, and preconditions are verified.

### 6.2. Python Code Illustrating Controlled DTO Decoding

~~~python
import json
from dataclasses import dataclass

class InputError(Exception):
    pass

def reject_duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise InputError("duplicate JSON member")
        result[key] = value
    return result

def reject_nonfinite(token):
    # Python json.loads accepts NaN/Infinity by default;
    # disallow them in strict JSON contracts.
    raise InputError("non-finite numeric constant")

@dataclass(frozen=True)
class ProfilePatch:
    display_name: str | None
    timezone: str | None

def decode_profile_patch(raw: bytes) -> ProfilePatch:
    if len(raw) > 8_192:
        raise InputError("body too large")

    try:
        obj = json.loads(
            raw,
            object_pairs_hook=reject_duplicate_keys,
            parse_constant=reject_nonfinite,
        )
    except (ValueError, UnicodeDecodeError) as exc:
        raise InputError("invalid JSON") from exc

    if type(obj) is not dict:
        raise InputError("expected object")

    allowed = {"display_name", "timezone"}
    if not obj or (set(obj) - allowed):
        raise InputError("unknown or empty patch")

    name = obj.get("display_name")
    zone = obj.get("timezone")
    if "display_name" in obj:
        if type(name) is not str or not 1 <= len(name.strip()) <= 80:
            raise InputError("invalid display_name")
    if "timezone" in obj:
        if type(zone) is not str or not 1 <= len(zone) <= 64:
            raise InputError("invalid timezone")
        # Production: validate zone against accepted IANA timezone IDs.

    return ProfilePatch(display_name=name, timezone=zone)
~~~

**Note on `null` vs. omitted fields:** this illustrative code maps both missing and `null` to `None`. Real PATCH APIs often need to distinguish **absent (unchanged)** from **null (clear value)**. Use a sentinel/union or explicit "present" flag if the domain distinguishes them; never copy this snippet blindly without matching update semantics.

This snippet also omits overall parser depth/complexity limits, IANA timezone validation, domain normalization, and framework validation-error handling. **It is an educational example, not a production implementation**.

### 6.3. Mapping DTOs to Domain Commands

~~~python
def patch_my_profile(request):
    actor = authenticate(request)
    if actor is None:
        return response(401)

    dto = decode_profile_patch(request.raw_body)
    user_id = actor.user_id  # Never take user ID from self-claimed "owner" field.

    with repository.transaction() as tx:
        user = tx.get_user_for_update(user_id)
        if user is None:
            return response(404)
        if not policy.can(actor, "profile:update", user):
            return response(403)
        if not request.precondition_matches(user.version):
            return response(409)

        user.change_profile(
            display_name=dto.display_name,
            timezone=dto.timezone,
        )
        tx.save_only_allowed_changes(user)
        audit.record_profile_change(actor, user)

    return response(200)
~~~

**Caution:** because the example DTO does not distinguish missing from null, `change_profile` must have well-defined semantics; in production, use a sentinel for omitted fields. Auditing may need an outbox to stay consistent with commit; locking/transaction mechanisms vary by storage engine. The key point here is **having no path to assign `role`, `tenant_id`, or `is_admin` from the request**.

## 7. Polymorphic Deserialization: Never Let Inputs Choose Runtime Classes

Some libraries inspect a `type`/`class` field and instantiate the corresponding subtype. This helps for **bounded, pre-declared** polymorphic data structures, yet becomes dangerous when untrusted input can specify **arbitrary runtime classes**.

### 7.1. Distinguish Business Discriminators from Arbitrary Class Names

~~~json
{
  "payment_method": "card",
  "card_token": "test-token-only"
}
~~~

Here, `payment_method=card` can be a **business discriminator** selecting one of a few allowlisted DTOs—not an arbitrary Java/Python class name. If only `card` and `bank_transfer` are supported:

1. Explicitly enumerate those two DTO subtypes.
2. Reject unknown, mistyped, incomplete, or context-invalid types.
3. Never instantiate privileged domain entities solely from a client-claimed type.
4. Explicitly evaluate versioning and compatibility.

### 7.2. Anti-pattern: Dynamic Class Lookup

~~~python
# UNSAFE by design: client picks the constructor/runtime type.
def deserialize_command_bad(obj):
    command_class = globals()[obj["class_name"]]
    return command_class(**obj["args"])
~~~

Even without a classic exploit gadget, this API hands **action and class selection** over to the caller. Any new class added to the codebase later can accidentally become a privileged entry point.

Narrow design pattern:

~~~python
ALLOWED_EVENTS = {
    "order.created.v1": parse_order_created_v1,
    "order.cancelled.v1": parse_order_cancelled_v1,
}

def decode_event(obj):
    event_name = obj.get("event_type")
    decoder = ALLOWED_EVENTS.get(event_name)
    if decoder is None:
        raise InputError("unsupported event_type")
    return decoder(obj)  # Each event parser enforces its own schema.
~~~

Even after decoding an event, consumers must check **producer, principal/workload, resource owner, and processing authority**. Type allowlisting does not replace authorization.

### 7.3. Framework and Serializer Configuration Notes

- In **Java/Jackson**, avoid enabling broad polymorphic/default typing on untrusted data that permits arbitrary runtime classes. When polymorphism is needed, allowlist exact subtypes and constrain base types per contract; review library versions and framework configuration.
- In **Python**, avoid APIs relying on `pickle.loads`, `eval`, or input-driven dynamic imports/constructors.
- In **YAML**, use type-restricted safe loaders; never enable arbitrary object constructors on caller-controlled YAML.
- In **JavaScript/TypeScript**, plain JSON parsing does not instantiate privileged classes, yet deep merges and mapping plain objects onto entities introduce other pitfalls (next section).

Never rely on words like `safe`, `strict`, or `trusted` in configuration names without verifying **actual accepted types**, library versions, and runtime behavior.

## 8. JavaScript: Prototype Pollution When Merging Objects

In JavaScript, plain objects inherit from a prototype; special keys can carry special meaning beyond ordinary data fields when passed to certain merge or property-assignment helpers.

**Distinguish carefully:** `JSON.parse` itself does not mutate `Object.prototype` simply by parsing a JSON object containing `__proto__`. Risk arises **afterward**, for example when code deep-merges untrusted data into prototype-bearing objects or uses libraries that handle special keys unsafely.

### 8.1. Common Bug Path

~~~javascript
// UNSAFE by design: merging arbitrary input into shared config.
function applyClientSettingsBad(requestBody, sharedConfig) {
  deepMerge(sharedConfig, JSON.parse(requestBody));
  return sharedConfig;
}
~~~

Exact `deepMerge` behavior depends on implementation; in unsafe libraries, special keys or property paths can affect prototypes or modify flags callers were never supposed to touch. **You do not need a specific exploit payload** to recognize the design flaw: client input is allowed to mutate arbitrary properties of internal config.

### 8.2. Allowlist Mapping Design

~~~javascript
function decodeProfileSettings(payload) {
  if (payload === null || Array.isArray(payload) ||
      typeof payload !== "object") {
    throw new Error("expected object");
  }

  const keys = Object.keys(payload);
  const allowed = new Set(["displayName", "timezone"]);
  if (keys.length === 0 || keys.some((key) => !allowed.has(key))) {
    throw new Error("unsupported field");
  }
  const result = Object.create(null);
  if (Object.hasOwn(payload, "displayName")) {
    if (typeof payload.displayName !== "string") {
      throw new Error("invalid displayName");
    }
    result.displayName = payload.displayName;
  }
  if (Object.hasOwn(payload, "timezone")) {
    if (typeof payload.timezone !== "string") {
      throw new Error("invalid timezone");
    }
    result.timezone = payload.timezone;
  }
  return result;
}
~~~

This snippet illustrates **type and field allowlisting** in modern JavaScript. You still need length/value bounds, null vs. missing handling, proper schemas, and must not feed `result` directly into entity updates prior to authorization. When arbitrary key–value maps are genuinely needed, consider `Map` or null-prototype dictionaries and guard merge operations, **without letting them replace domain policy**.

## 9. Validation Must Reject Invalid Shapes, Not Just Bad Values

A JSON object can be syntactically valid yet violate the contract in **types, nesting depth, field count, duplicate keys, or value domains**.

### 9.1. Checks to Include

| Group | Example | Control |
|---|---|---|
| Exact type | `is_active` must be boolean, not `"true"` | Strict schema or explicit type checks |
| Numbers and ranges | `amount_minor` is an integer in bounds | Avoid ambiguous coercion, overflow, `NaN`/`Infinity` |
| Strings | Names, IDs, timezones, URLs | Bound length, encoding, and domain format |
| Collections | Import item lists | Max item count and per-item size |
| Object shape | Reject `role` in profile patch | Per-action field allowlists |
| Nesting | JSON nested thousands of levels deep | Bound depth/complexity before allocating large resources |
| Duplicate members | Two `tenant_id` keys in one object | Reject or enforce explicit uniform contract rule |
| Unknown fields | API receives undefined fields | Reject on sensitive commands; account for versioning |
| Null vs. missing | Does `null` clear or keep unchanged? | Explicit types/semantics; track field presence |
| Enums | `status`, `event_type` | Fixed allowed set, never free-form types |
| Cross-field | `start_time <= end_time` | Relational validation and business invariants |
| Resource references | `project_id`, `owner_id` | Referential integrity **and** object-level authorization |

### 9.2. Type Coercion Can Break Authorization Logic

Suppose a check expects integer `0/1`, yet a framework coerces `"1"`, `true`, and `1.0` into the same value. If the check, storage layer, and audit log interpret those values differently, behavior diverges.

In Python, `bool` is a subclass of `int`, so `isinstance(True, int)` evaluates to `True`. For fields requiring a **true integer**, use `type(value) is int` and check bounds. In other frameworks, review coercion and strictness modes.

### 9.3. Duplicate Keys and Canonicalization

Two parsers or layers may pick "first value" vs. "last value" when JSON contains duplicate keys. If a gateway validates `role=user` while the backend reads `role=admin` due to parser differences, policy can be defeated.

The fix is **consistent rules**, typically rejecting duplicate members on sensitive inputs rather than relying on unclear normalization. Test case variations, Unicode, and encoding per contract. Never assume all parsers behave identically.

## 10. Encapsulation and Domain Object Invariants

**Domain invariants** are conditions that must always hold on a business object, regardless of whether inputs come from APIs, workers, or imports.

Example rules for `Invoice`:

~~~text
Invoice invariants:
  - tenant_id and owner_id never change via ordinary updates.
  - a PAID invoice cannot have its amount edited via profile patch.
  - invoice total = sum of valid line items in its currency.
  - approvals/payments occur only through dedicated actions.
  - version increments strictly on committed updates.
~~~

### 10.1. Never Expose Generic Setters for Authoritative Fields

Dangerous pattern:

~~~python
def apply_patch_to_invoice(invoice, user_json):
    for field, value in user_json.items():
        setattr(invoice, field, value)
~~~

Meaningful domain pattern:

~~~python
class Invoice:
    def change_description(self, actor, new_description):
        if not self.policy_can_edit(actor):
            raise Forbidden()
        if self.status != "DRAFT":
            raise Conflict("invoice not editable")
        self.description = validate_description(new_description)

    def approve(self, actor, approval_reference):
        require_invoice_approval_permission(actor, self)
        require_separation_of_duties(actor, self)
        self.status = "APPROVED"
        self.approval_reference = approval_reference
~~~

This snippet alone is insufficient for a full billing system; it illustrates **changing state via guarded business commands** rather than arbitrary setters. Object-level checks should avoid trusting easily mutated in-memory flags when authoritative state lives in the DB/policy store.

### 10.2. Domain Invariants Must Guard Against Internal Data Too

Never skip validation solely because data arrives from an "internal" cache or queue. A consumer can receive a wrong-version message; a migration can leave invalid rows; a cache can be populated by another service. Those sources may be more trusted than public HTTP in some respects, yet **they are never unconditionally infallible**.

Place checks across DTOs, domain logic, DB constraints, and workflows by responsibility:

- Parser/DTO verifies shape.
- Policy verifies the principal is permitted to act.
- Domain enforces business invariants.
- Database constraints/conditional writes prevent invalid state under concurrency.
- Infrastructure limits technical privileges if a service fails.

## 11. Authorization and Tenant Boundaries Must Not Be Inferred from Deserialized Fields

A major multi-tenant SaaS bug occurs when code parses a DTO containing `tenant_id` and treats it as **proof of permission**.

### 11.1. Client Data Must Never Manufacture Authority

~~~python
# UNSAFE: client input chooses tenant/owner.
def create_project_bad(request):
    item = ProjectEntity(**request.json)
    db.insert(item)
~~~

If the entity accepts `owner_id`, `tenant_id`, `billing_plan`, or `is_public`, callers can pick out-of-policy values. Instead:

~~~python
def create_project(request):
    actor = authenticate(request)
    dto = decode_create_project_request(request.raw_body)
    tenant = policy.resolve_authorized_tenant(
        actor=actor,
        requested_tenant=request.route_params["tenant_id"],
        action="project:create",
    )
    project = Project.create(
        tenant_id=tenant.id,               # Determined by server.
        owner_id=actor.id,                 # Per policy and business rules.
        name=dto.name,
        visibility="PRIVATE",              # Secure default.
    )
    repository.insert_scoped(project, tenant_id=tenant.id)
    return response(201, {"id": project.id})
~~~

Setting `visibility="PRIVATE"` illustrates a safe default; products may have different rules, which must be declared and tested. Code still needs transactions, duplicate handling, and error contracts.

### 11.2. Valid Foreign Keys Do Not Prove Permission

Suppose user A sends `project_id=B17`. Even if a DB foreign key confirms B17 **exists**, that does not mean A may add tasks to a project in tenant B. Enforce **object-level authorization** per action/resource, and bind tenant/ownership in the write statement.

### 11.3. Transactions and TOCTOU

Checking permission while an object belongs to A at `t0`, yet writing after it moves to B at `t1`, can cause cross-tenant writes if `UPDATE` filters only by ID. Use conditional writes or appropriate transactions/locking:

~~~sql
UPDATE projects
SET name = :new_name,
    version = version + 1
WHERE project_id = :authorized_project_id
  AND tenant_id = :authorized_tenant_id
  AND version = :expected_version;
~~~

Check the affected row count; if 0, handle conflict/not found per contract. Where legitimate cross-tenant sharing exists, policy must model explicit grants rather than crudely forbidding all cross-tenant references.

## 12. Never Let Constructors, Setters, or ORM Hooks Hide Side Effects

An abstraction named `from_json`, `hydrate`, or `deserialize` looks like pure data reading. Yet if constructors, setters, or lifecycle hooks **send emails, write to databases, grant roles, open files, or make network calls**, deserialization has overstepped into unintended side effects.

### 12.1. Separating Object Creation from Business Execution

| Behavior | During Parsing/Deserialization | During Domain Command Execution |
|---|---|---|
| Type checking, field parsing | Appropriate | Optional additional checks |
| Initializing side-effect-free immutable DTOs | Appropriate | Used to build commands |
| Deriving tenant/owner from verified actor | Never from self-asserted input | Required in authorization/domain |
| Writing DB or calling external services | Avoid during parsing | Performed via controlled workflows |
| Granting roles or changing payment status | Never | Dedicated action, permissions, and invariants |
| Sending emails or webhooks | Never silently in constructors/setters | Needs contract, idempotency, and audit |

**Principle:** converting data into intermediate objects should be **predictable, bounded, and free of business side effects**. Absolute side-effect freedom is impossible in the broadest sense (memory allocation, metrics), yet parsing a payload must never mutate protected resources.

### 12.2. ORMs and Mass Updates

Some frameworks bind requests onto ORM entities and call `save`. If entities have callbacks, events, or setters, they may trigger actions outside what the endpoint intended.

Instead of letting controllers populate arbitrary entity fields:

1. Use action-specific request models.
2. Pass only allowlisted fields to domain operations.
3. Expose repository methods named clearly for exact operations.
4. Bind `tenant_id`, ID, version, and state in update queries.
5. Audit side effects **after authorization decisions**, with proper synchronization/reconciliation.
6. Test ORM callbacks/observers in integration tests; do not rely solely on reading controller lines.

### 12.3. Never Rely on Implicit Authority in Variable Names

Names like `trusted_payload`, `authorized_user`, or `safe_entity` are just code labels. If an object is built from unauthenticated input or client-supplied roles, renaming it changes nothing about trust. Trust must come from **authoritative sources and verifiable checks**, never naming conventions.

## 13. Resource Limits When Parsing and Building Object Graphs

A parser permitting deeply nested objects, huge strings, or millions of elements can exhaust RAM/CPU, cause stack overflows, or allocate excessive objects. This **availability** risk can trigger before business policy ever runs.

### 13.1. Per-Step Resource Budgets

| Resource | Risk Example | Control to Consider |
|---|---|---|
| Request bytes | Oversized JSON/XML/binary upload | Cap at edge/app prior to parsing; return `413` when appropriate |
| Nesting depth | Deeply nested objects/arrays | Enforce parser/schema depth limits |
| Member/element count | Objects with huge key counts or arrays | Max fields/items, pagination, bounded batches |
| String length | Huge text or encoded blobs | Max length/bytes per field and overall body |
| Numeric range | Integer overflow, improper decimal precision | Explicit types/ranges and currency units |
| Object graph | Cycles or recursive structures | Bound types/complexity; reject arbitrary graphs |
| Parse/validate CPU | Expensive regexes, complex schemas | Timeouts/resource caps, safe regexes |
| Temporary memory | Multiple copies from raw bytes → JSON → DTO → entity | Streaming/bounded batch sizes, worker quotas |
| Output/errors | Error serializers echoing huge payloads | Cap error sizes and redact |

Byte limits at the gateway **do not limit object count** after decompression or base64 decoding. For archives or compressed requests, bound **decompressed size**, compression ratios, and element counts.

### 13.2. Streaming Does Not Automatically Guarantee Authorization

Streaming parsers save memory yet can start **writing individual items before validating the whole batch**. Define all-or-nothing vs. partial-success semantics, per-item permissions, and rollback/compensation rules.

A huge, cleanly parsed payload can still be a batch containing 10,000 unauthorized resource IDs. **Resource limits** and **authority limits** are distinct controls; both are needed.

## 14. Messages, Caches, and Internal Files Must Also Be Controlled

Not all data arriving from queues, Redis, or databases is automatically trustworthy. It may have been written by a lower-privilege service, an older version, a support tool, or persisted before current policies existed.

### 14.1. Event/Message Deserialization

Suppose a message contains:

~~~json
{
  "event_type": "invoice.approved.v1",
  "tenant_id": "tenant-B",
  "invoice_id": "inv-B7",
  "approved": true
}
~~~

This object is syntactically valid. Yet the consumer must ask:

- **Which producer** is authorized to emit `invoice.approved.v1`?
- Do `tenant_id` and `invoice_id` match authoritative records?
- Are purpose-appropriate signatures, IAM channels, or integrity controls present?
- Could the event be replayed, out-of-order, or an older schema?
- Who holds approval authority, and where is `approved` verified authoritatively?

**Never write `InvoiceEntity(**event)` and save directly**, or treat `approved=true` as proof of approval. Parse events into **versioned event DTOs**, verify provenance and state, and then execute the corresponding domain command.

### 14.2. Cache Poisoning

A cached value carrying a role or owner may become stale when membership changes. If code deserializes cached JSON straight into a domain entity and trusts `role=admin`, the cache becomes an improper source of authority.

Mitigations include:

- Restricting cache write permissions, keyspaces, and credentials.
- Binding versions/TTLs and handling revocations.
- Never storing or trusting low-privilege client/service caches as authority for roles/tenants.
- Validating schemas when reading cache entries; rejecting malformed types/shapes.
- Enforcing permissions when serving sensitive data, even on cache hits.

### 14.3. Database Data Can Also Violate Schemas

DB rows may come from old migrations, legacy jobs, or privileged backfills. On hydration, do not assume invariants automatically hold solely because a row exists. Depending on the system, use constraints, migration checks, versioned domain models, and quarantine handling for invalid rows.

This **does not mean every DB query must re-parse everything as untrusted public input**; calibrate checks to trust levels and logic scope without skipping validation where high-impact actions occur.

## 15. Schema Versioning and Safe Compatibility

Serialized objects can outlive current code: older mobile clients, queued events, caches, backups, exports, or replays. Unmanaged schema changes can reopen banned fields or misinterpret older payloads.

### 15.1. Schema Versions Are Not Just to Prevent Crashes

~~~json
{
  "schema_version": 2,
  "event_type": "profile.update.request",
  "display_name": "An"
}
~~~

Version 1 may once have allowed `role` in the update payload (a design bug). Version 2 moved role grants to a dedicated endpoint. **Consumers must not arbitrarily fall back to the v1 parser** merely upon seeing an unknown field in v2. Maintain explicit migration/deprecation policies:

1. Define supported schema versions.
2. Give each version explicit field allowlists, types, and semantics.
3. Never infer schema versions blindly from untrusted data without verification.
4. Never let legacy versions perform actions banned by current policy.
5. Test old clients, event replays, cached objects, and legacy stored data.
6. Monitor and retire sources emitting unsupported versions.

### 15.2. Unknown Fields: Reject or Ignore?

- For **security-sensitive commands** (granting roles, changing owners, payments, deletions), usually **reject unknown fields** so callers cannot think they changed a field while the server ignores it or a newer version accidentally activates it.
- For **events/versioned public schemas** needing forward compatibility, ignoring non-critical fields may work if documented in the contract. Yet never let unknown fields flow through a merge into entities.
- Even when ignoring fields, enforce size/complexity limits, log safe metadata if appropriate, and maintain authorization checks.

No single rule fits every API. What is mandatory is that **unknown fields never become undefined side effects**.

### 15.3. Defaults for New Fields

When a schema adds `visibility` or `requires_approval`, choose defaults following **secure defaults**. An older client omitting a new field must never accidentally make documents public or skip approval.

Example:

~~~text
Document visibility missing in request -> PRIVATE
approval_status missing in event -> DO NOT ASSUME APPROVED
tenant_id unresolved -> DENY actions requiring tenant
new role omitted from ProfilePatch -> NO MASS ASSIGNMENT PATH
~~~

## 16. Deserialization in Batch and Import Flows

Bulk imports typically parse thousands of objects from CSV, JSONL, or spreadsheets. The danger is that individual records may satisfy the schema while violating **tenant, owner, action, or state** rules.

### 16.1. Controlled Import Pipeline

~~~mermaid
flowchart TD
    F["Upload file"] --> S["Bound size/type and store in staging"]
    S --> P["Parse each record -> ImportItemDTO"]
    P --> V["Schema + field allowlist + limits"]
    V --> A{"Actor authorized for action/resource per item?"}
    A -- "No" --> DENY["Reject item or whole batch per contract"]
    A -- "Yes" --> CMD["Domain create/update command"]
    CMD --> TX["Scoped transaction/conditional write"]
    TX --> OUT["Data-minimized outcome and audit"]
~~~

Watch out for:

| Import Source | Risk | Safeguard |
|---|---|---|
| CSV with `is_admin` column | Auto-binding alters privileges | Column allowlist; separate role-grant workflow |
| JSONL with per-line `tenant_id` | Row A impersonates tenant B | Server tenant context and per-item ownership checks |
| File with `owner_id` pointing elsewhere | BOLA via reference | Verify ownership/permissions and constraints |
| Mixed create/update | Upserting into another tenant's record | Scoped identifier keys; separate create and update permissions |
| Multi-file archive | Exhaustion, path traversal | Bound extraction and isolate storage area |
| Replaying same import file | Duplicate effects | Per-job/per-item idempotency and versioning |
| Mid-batch failure | Ambiguous half-completed state | Explicit atomicity/partial-success and recovery contract |

### 16.2. Never Let Batches Skip Single-Item API Policies

If updating one user requires `user:update_profile` on that exact resource, batch-updating users must satisfy equivalent checks—even if the import worker holds broader technical privileges. An "internal" import endpoint must never **hydrate ORM entities directly without authorization**.

### 16.3. Avoid Data Leaks in Import Error Reports

If a row references an out-of-scope object, returning `unknown or unauthorized resource` per policy is safer than returning the name/owner of another tenant's object. Error reports are themselves data requiring authorization and limits on count/detail to avoid leaks.

## 17. Fail Securely: Parse or Validation Errors Must Never Escalate Privileges

### 17.1. Error-Handling Matrix

| Failure | Anti-pattern | Desired Behavior |
|---|---|---|
| Malformed JSON | Ignore body and use high-privilege default object | Return error; no side effects |
| Unknown field `is_admin` | Bind onto entity because framework accepted it | Reject/ignore per contract; never update privileges |
| Wrong type | Coerce arbitrarily and persist | Strict types/validation; clear error |
| Unknown discriminator | Load class from submitted name | Reject type; no dynamic instantiation |
| Policy service error | Persist after parsing to avoid dropping request | Fail securely; execute no sensitive actions |
| Missing tenant context | Use global tenant or request body value | Never self-open scope |
| DB constraint error | Retry with admin role or drop constraint | Stop/report; never bypass invariants |
| Batch item error | Keep committing with ambiguous state | Follow published atomicity/partial-success contract |
| Legacy event wrong version | Fall back to unsafe old deserializer | Reject/quarantine or use approved migration |
| Worker deserialization crash | Retry endlessly on same payload | Bounded retries; privileged quarantine/dead-letter |
| Corrupted cache value | Fall back to permissive deserializer | Discard/quarantine and reload from trusted source |
| Output serializer error | Return raw entity containing secrets | Never expose raw entities/traces; use response DTOs |

**Not every error needs to be a system-wide outage.** For simple actions, the server can return `400`/`422` or mark one record failed; for privileged actions, **never commit before all required conditions pass**.

### 17.2. Never "Fix" Payload Errors by Loosening Schemas

If a DTO rejects `role`, a common mistake is toggling `ignoreUnknownProperties` or switching to dynamic objects to "make the error go away." What actually needs review is the **caller contract**, not loosening everything. Role grants require a **dedicated command with explicit authorization**, not widening `ProfilePatch`.

### 17.3. When Parsing Fails Before Identifying the Resource

Never guess tenant or owner from partially parsed payloads. For jobs/events, you may save **raw bytes in a protected quarantine** for investigation within retention and access limits, without executing business effects from an unverified object.

## 18. Case Study: User Management API in a Multi-Tenant SaaS

### 18.1. Context

The SaaS platform **Northstar** hosts two tenants: **Aster** and **Boreal**. Each tenant has users with roles `viewer`/`editor`/`admin`. The API supports changing display names, email addresses, inviting members, and granting roles.

Initially, the team reused one `UserEntity` model for the DB, JSON inputs, queues, and caches:

~~~python
# UNSAFE: one entity serves as both persistence model and input.
class UserEntity:
    id: str
    tenant_id: str
    email: str
    display_name: str
    role: str
    email_verified: bool
    is_suspended: bool
    version: int

def update_user_bad(request, user_id):
    entity = UserEntity(**request.json)
    entity.id = user_id
    database.save(entity)
~~~

When `request.json` includes unexpected fields, depending on framework/ORM behavior, it may raise exceptions, ignore fields, or bind into sensitive properties. Even though this snippet is illustrative and non-runnable, it shows a **flawed architectural decision**: caller payloads control nearly the entire persisted state.

### 18.2. Threat Model

| Element | Description |
|---|---|
| Attacker | Authenticated user in tenant Aster without admin rights |
| Entry points | `PATCH /users/{id}`, bulk import, queue consumer |
| Attacker-controlled input | JSON keys, value types, target IDs, event payloads, upload files |
| Assets | Roles/tenant ownership, email verification, suspension state, Boreal data |
| Dangerous paths | Auto-binding, dynamic class instantiation, queue trust, ORM save |
| Protection goal | Prevent altering privileges/tenants or out-of-scope users via profile updates |
| Consequence | Privilege escalation, cross-tenant updates, account takeover, or audit loss |

### 18.3. Redesigning the Command Surface

Replace one generic "update user" endpoint with contract-specific actions:

| Operation | Accepted DTO | Action/Authority Source |
|---|---|---|
| `updateMyProfile` | `display_name`, `timezone` | `profile:update` on principal |
| `requestEmailChange` | `new_email` | AuthN and new-email verification workflow |
| `inviteTenantMember` | `email`, allowable invite role | `member:invite` scoped to tenant |
| `grantTenantRole` | `target_user_id`, `role`, `expires_at` | `role:grant`, never exceeding grantor's authority |
| `suspendTenantMember` | `target_user_id`, reason | `member:suspend` and separation of duties where needed |
| `transferUserBetweenTenants` | Plan/approval and target tenant | Dedicated workflow with authority, audit, and revocation |

This does not mean "one API per field." Split operations when **business semantics and granting authority differ**, so domain invariants and encapsulation can be enforced cleanly.

### 18.4. Safe Profile-Update Flow

~~~mermaid
sequenceDiagram
    participant U as Aster User
    participant A as Profile API
    participant D as DTO Decoder
    participant P as Policy/Identity
    participant R as User Repository
    U->>A: PATCH profile JSON
    A->>D: Bounded parse + schema allowlist
    D-->>A: ProfilePatch
    A->>P: Principal and profile:update on exact user
    P-->>A: Decision + context
    A->>R: Load target user within exact scope
    R-->>A: User + version
    A->>A: Domain change_profile; invariants
    A->>R: Scoped conditional write + audit
    A-->>U: Outcome or safe error
~~~

If the request contains `role` or `tenant_id`, the DTO decoder **never maps them onto the entity**. To grant roles, callers must invoke `grantTenantRole` with its own permissions and invariants.

### 18.5. Failures to Avoid

- **Deserialization succeeded before authorization ran:** never commit.
- **Role granted by client string alone:** treat as a choice only; verify grantor authority for that exact role.
- **Aster admin updating Boreal:** denied based on true target ownership.
- **Missing `expected_version` or concurrent updates:** enforce conflict policy; never overwrite blindly.
- **Email change triggering notifications:** must run through an independent workflow, never setting `email_verified=true` from body.
- **Operational import jobs:** still require producer IAM, schemas, business authorization, and audits.

## 19. Testable Security Invariants

The following **security invariants** serve as design and test criteria:

| ID | Invariant | Required Evidence |
|---|---|---|
| EN-01 | Untrusted data never natively deserializes into arbitrary classes/runtime graphs | Parser/format inventory, config/type reviews |
| EN-02 | Requests instantiate only DTOs/types defined for that action | Schemas and unknown/type/discriminator tests |
| EN-03 | Profile/updates never bind `role`, `tenant_id`, `owner_id`, or protected fields | Mass assignment tests, DB before/after |
| EN-04 | Valid DTOs never constitute permission to execute domain actions | Object-level authorization tests |
| EN-05 | Every reference/foreign key with ownership/scope is verified | Cross-tenant ID and policy tests |
| EN-06 | Domain invariants cannot be bypassed via setters/hydration/ORM updates | Domain and integration tests |
| EN-07 | Privately governed fields (role, approval, verification) change only via dedicated workflows | Grant/revoke/verification tests |
| EN-08 | Decoders trigger no undocumented business side effects | DB/queue/storage/email probes |
| EN-09 | Parsers enforce byte, depth, collection, and CPU/memory limits per threat model | Controlled resource/fuzz/limit tests |
| EN-10 | Types/values, duplicate keys, and null/missing have consistent semantics | Parser/schema/cross-layer tests |
| EN-11 | Polymorphic discriminators select only allowlisted DTO subtypes | Unknown type/legacy type tests |
| EN-12 | JS merges never convert inputs into prototype or privilege-flag modifications | Prototype/object merge negative tests |
| EN-13 | Deserialized events/caches/queues still verify provenance, permissions, and version | Producer/replay/cache tests |
| EN-14 | Bulk/imports enforce per-resource policies and explicit atomicity contracts | Mixed-tenant batch tests |
| EN-15 | Permission/owner changes between check and use never write out of scope | Conditional write and concurrency tests |
| EN-16 | Parser/schema/policy/storage errors never fall back to broader permissions | Fault-injection and side-effect tests |
| EN-17 | Schema/version updates never reopen banned fields or classes | Compatibility/migration/rollback tests |
| EN-18 | Response DTOs never accidentally serialize credentials and private fields | Output schema, leak/redaction tests |
| EN-19 | Worker/DB/storage technical permissions limit damage if decoders have bugs | Effective IAM, role, and network tests |
| EN-20 | Audits bind actor–action–resource and omit raw secrets/sensitive payloads | Log/trace reviews and access tests |

These are **requirements and verification plans**, not claims that a system passes without test results from a real environment.

## 20. Test Matrix for Deserialization into Objects

### 20.1. Input Data and Object-Mapping Tests

| Test | Scenario | Expected Outcome |
|---|---|---|
| T01 | Valid JSON containing only `display_name` | Valid DTO; only allowed field changes |
| T02 | JSON adds `is_admin=true` to profile patch | Rejected/ignored per contract; role unchanged |
| T03 | JSON adds `tenant_id=B` or `owner_id=other` | Ownership unchanged; no out-of-scope write |
| T04 | `role` field with different casing/aliases | Cannot bypass allowlist/normalization |
| T05 | JSON object with two duplicate keys carrying different values | Rejected or handled uniformly as defined; no policy bypass |
| T06 | `is_active="true"`, `is_active=1`, `is_active=true` | Types distinguished per schema; no ambiguous coercion |
| T07 | `amount_minor` contains float, `NaN`, or huge integer | Rejected per numeric contract |
| T08 | `display_name` is an object/array instead of string | Rejected; no side effects |
| T09 | Absent field vs. `null` in PATCH | Distinct behavior per contract; no accidental erasure |
| T10 | Object carries unknown keys or unknown subtype discriminator | No runtime classes created outside allowlist |
| T11 | Empty body, invalid UTF-8, malformed JSON | Safe error; no commit |
| T12 | JSON exceeding depth, collection, or string limits | Rejected / resource-bounded |
| T13 | Producer sends disallowed YAML tags/constructors | Safe loader creates no arbitrary classes |
| T14 | Native object stream sent to JSON endpoint | Untrusted native deserializer never invoked |
| T15 | Plain JS object with sensitive prototype keys passed to merge | Prototypes and permission configs unaffected |
| T16 | Constructors/setters/ORM hooks with hidden side effects | Caught by tests or removed by design |

### 20.2. Permission, Tenant, and Lifecycle Tests

| Test | Scenario | Expected Outcome |
|---|---|---|
| T17 | User A updates user B's profile via guessable ID | Denied; B's DB record unchanged |
| T18 | Tenant A creates object with self-claimed `tenant_id=B` | Server never selects B without grant |
| T19 | Foreign key points to project B while actor belongs to A | Cannot link to B outside grants |
| T20 | Profile API receives `email_verified=true` | Does not bypass email verification workflow |
| T21 | Generic update API receives `status=PAID` | Cannot skip payment workflow and domain invariants |
| T22 | Queue event has `approved=true` from unauthorized producer | Consumer rejects; no actual approval |
| T23 | Old event replayed or delivered multiple times | No duplicate side effects beyond idempotency contract |
| T24 | Cached value contains revoked role | Stale cached role grants no access |
| T25 | API and DB update object when owner changes between check/use | No cross-tenant write; conflict handled |
| T26 | Import file mixes records of A and B | B not processed under A's authority; clear atomicity |
| T27 | Same external ID exists in two tenants during upsert | Never overwrites other tenant's record |
| T28 | Import fails mid-way | Rollback/partial-success matches contract |

### 20.3. Operational Failure and Compatibility Tests

| Test | Scenario | Expected Outcome |
|---|---|---|
| T29 | Policy service times out after DTO succeeds | No commit; no unauthorized jobs created |
| T30 | DB constraint/conditional write rejects update | No retry with admin role or dropped invariants |
| T31 | Parser/worker crashes on malformed input | Bounded failure; no infinite retry loop |
| T32 | Old schema v1 contained now-banned fields | Does not reopen mass assignment via legacy parser |
| T33 | Release rollback activates permissive serializer | Caught by CI/config gates; dangerous path stays blocked |
| T34 | Response serializer given raw ORM entity | Does not leak `password_hash`, tokens, or protected fields |
| T35 | Errors/traces log raw body containing credentials | Secrets absent from logs/error responses |
| T36 | Worker credentials try accessing data outside job | Restricted by IAM/DB/storage per design |
| T37 | Cache data matches schema yet belongs to wrong tenant | Never treated as authority; no data leak |
| T38 | Concurrent updates with same version on one object | No unauthorized lost updates |
| T39 | New field added to DB entity not yet in DTO | Does not auto-enable editing that field |
| T40 | Valid JSON contains URLs/commands targeting external systems | No outbound workflows/requests triggered from object properties |

**This is a proposed test suite, not already-executed results.** Tests causing load, crashes, or sensitive actions must run in authorized isolated environments with synthetic fixtures. Compare **before/after state including indirect side effects**, not just HTTP status codes.

### 20.4. Mass Assignment Test Pseudocode

~~~python
# Pseudocode: illustrates methodology, not an executed test.
before = load_user_from_test_db("alice_A")
assert before.role == "viewer"
assert before.tenant_id == "tenant-A"

result = patch_profile_as(
    principal="alice_A",
    body={
        "display_name": "Alice",
        "role": "admin",
        "tenant_id": "tenant-B",
        "email_verified": True,
    },
)

assert result.status in (400, 422)  # If contract rejects unknown fields.
after = load_user_from_test_db("alice_A")
assert after.role == before.role
assert after.tenant_id == before.tenant_id
assert after.email_verified == before.email_verified
assert no_privileged_event_or_job_created()
~~~

If the contract **ignores unknown fields**, the response code may differ; you must still prove sensitive fields **were never committed**, and audits/side effects behave properly. **Never equate "API returned an error" with "nothing changed"** if an event was enqueued before returning the error.

## 21. Hands-On Exercise: Payment Object Receiving Inputs from API and Queue

A subscription SaaS has two tenants, **Cedar** and **Juniper**. Staff member Minh in Cedar may edit invoice notes; manager Lan may approve Cedar invoices; an email worker may read recipient lists, yet cannot edit roles or amounts.

Initial design:

~~~text
POST /invoices/{id}/update
  body bound directly into InvoiceEntity

InvoiceEntity fields:
  invoice_id, tenant_id, owner_id, note, amount_minor,
  status, approved_by, payment_reference, version

Queue message:
  {"event_type":"invoice.updated","invoice":{...full entity...}}

Worker:
  deserializes message into InvoiceEntity and saves to DB.

Legacy:
  An import endpoint accepts serialized objects from an old framework.
~~~

Additional characteristics:

- API verifies token validity only, without matching tenant/resource.
- Some `InvoiceEntity` setters emit webhooks when `status` changes.
- `amount_minor` accepts strings and is auto-coerced to numbers by the framework.
- Redis cache holds `InvoiceEntity` keyed solely by `invoice_id`.
- Import jobs may include records from multiple tenants.
- When the decoder fails, the consumer tries a more permissive legacy deserializer.

### 21.1. Requirements

1. Draw **bytes → parser → DTO → policy → domain → DB/event** and mark trust boundaries.
2. Identify at least **eight encapsulation violations or privilege-escalation paths**.
3. Propose separate DTOs/actions for **editing notes**, **approving invoices**, and **importing invoices**.
4. Identify which fields clients may choose vs. which must come from trusted server sources.
5. Design versioning/transactions/conditional writes to avoid writing with stale owners or state.
6. Write six negative tests, two dependency-failure tests, and one concurrency test.
7. Propose a plan to retire legacy native object deserialization and restrict worker IAM.

### 21.2. Solution Hints

**Design flaws:**

- Directly binding a high-privilege entity.
- Missing object-level authorization.
- Callers can alter `tenant_id`, `owner_id`, `amount_minor`, or `status`.
- Setters firing webhooks before or outside transactions.
- Ambiguous type coercion on monetary amounts.
- Queue worker trusting deserialized entities from payloads as authoritative state.
- Redis key missing tenant and permissions, risking cross-tenant mixing.
- Mixed-tenant imports lacking per-item checks.
- Legacy fallback serializer widening allowed types and fields.
- Worker able to write with privileges beyond its job.

**Proposed command surface:**

| API/Command | Accepted DTO | Permissions and Invariants |
|---|---|---|
| `changeInvoiceNote` | `note` and `expected_version` | `invoice:update_note` on exact invoice/tenant, allowed status |
| `approveInvoice` | `approval_reference`, `expected_version` | `invoice:approve`, separation of duties where applicable |
| `createInvoiceFromImport` | Allowlisted creation fields (external ID, valid line items) | `invoice:create` under verified tenant |
| `updateImportedInvoice` | Allowlisted editable fields plus source/version | `invoice:update` on exact item/owner; never switch tenant via import |
| `sendInvoiceNotice` | `invoice_id`, verified recipient scope | Dedicated notification workflow, idempotent by intent |

**Test examples:**

| Scenario | Expected Outcome |
|---|---|
| Minh edits note while adding `status=APPROVED` | Status stays unchanged |
| Minh sends `tenant_id=Juniper` | Juniper data untouched |
| Minh sends `amount_minor="999999"` | Amount cannot change via note API |
| Input carries `approved_by` | Approver cannot be self-set |
| Queue contains invoice entity with altered owner | Consumer rejects event as write authority |
| Import contains two invoices (Cedar/Juniper) | Juniper skipped/rejected outside scope; proper atomicity |
| Policy service timeout | No commit and no unauthorized webhooks |
| Legacy decoder rejects new schema | Never falls back to unsafe class reconstruction |
| Two note requests with same version | Only one succeeds per defined concurrency rules |

**Additional design:** scope caches cleanly, separate event DTOs carrying provenance/version, enforce invariants in domain methods, restrict worker credentials to reading/notifying rather than updating arbitrary `InvoiceEntity` fields. Plan migrations and runtime testing carefully before disabling legacy serializers on sensitive data.

## 22. Review and Operations: Maintaining Boundaries Long-Term

### 22.1. Code Review Checkpoints

| Question | Warning Signs |
|---|---|
| Does any path deserialize HTTP/queue bytes straight into ORM entities? | Controller `@RequestBody Entity`, `Model(**body)`, `setattr` across all fields |
| Does any loader reconstruct arbitrary classes from input? | Native object serialization, dynamic typing, unsafe YAML tags |
| Do DTOs contain unnecessary privilege or ownership fields? | `is_admin`, `tenant_id`, `owner_id` inside profile patches |
| Do setters/constructors/ORM hooks trigger side effects during parsing? | Sending emails, publishing events, querying/writing DB |
| Does the framework apply coercion, aliases, or permissive unknown fields? | Different input forms resolving to identical state |
| Are forbidden fields still mappable via imports/GraphQL/batches? | Secondary APIs using entities instead of command DTOs |
| Does any trust boundary rely solely on parsed data? | Worker trusting `approved=true`, DB trusting client `tenant_id` |
| Do parser/policy errors fall back to broader permissions? | Legacy serializers, admin roles, default tenants |
| How are parser and worker resource limits measured? | Missing byte/depth/item/timeout bounds |
| Do outputs serialize raw ORM entities? | Leaking hashes, tokens, internal flags, or out-of-scope metadata |

### 22.2. Suggested CI/CD Workflow

1. Inventory existing parsers/deserializers, formats, and entry points.
2. Define DTOs/schemas, field allowlists, and permissions per action.
3. Review whether adding fields to entities alters input/output contracts unintentionally.
4. Run unit tests for schemas, types, duplicate/unknown/null fields; integration tests for authorization and side effects.
5. Run cross-tenant and mixed-batch tests with colliding IDs and wrong owners.
6. Test parser, policy, worker, database, and storage failures; verify no fail-open paths.
7. Inspect effective roles/IAM, serializer configs, and runtime dependencies.
8. Verify legacy versions, caches, queue replays, and rollback plans.
9. Record evidence: build version, config, owner, test results, and residual risks.

### 22.3. Observability and Incident Response

Useful indicators:

- Requests rejected for unknown fields, invalid discriminators/types, or malformed structures.
- Attempts to alter `role`, `tenant_id`, or `owner_id` via disallowed endpoints, logged safely.
- Policy/ownership errors and cross-tenant cache data mismatches.
- Abnormal spikes in parser resource limits, timeouts, worker crashes, or dead-letter counts.
- Events/jobs using deprecated schemas or unexpected replays.
- Changes to entity/DB role privileges, permissive serializer toggles, and legacy import routes.

**Never log raw serialized payloads** containing passwords, tokens, PII, or unnecessary customer data. Audits should bind **actor–action–resource–outcome**; when mass assignment is suspected, isolate affected entities/fields and side effects, preserve evidence, audit permissions, and inspect all other paths sharing the same model.

## 23. Pre-Deployment Checklist for Controlling Deserialization into Objects

- [ ] Identified byte sources, formats, parsers, and trust boundaries for HTTP/files/queues/caches/DB.
- [ ] Untrusted native object streams are never passed to arbitrary class-reconstruction mechanisms.
- [ ] Inputs cannot choose arbitrary runtime classes or privileged commands outside allowlists.
- [ ] Parsers configured with strict types and resource limits; tested with malformed/deep/oversized inputs.
- [ ] DTOs separated from ORM/domain entities; per-action field allowlists defined.
- [ ] Unknown fields and duplicate keys handled consistently per contract.
- [ ] Strict types enforced on sensitive fields; ambiguous coercion avoided and ranges checked.
- [ ] Absent, `null`, and empty distinguished when update semantics require it.
- [ ] Clients cannot alter `tenant_id`, `owner_id`, `role`, `is_admin`, or protected status fields via profile updates.
- [ ] Special fields (roles, approvals, email verification, MFA) have dedicated workflows and permissions.
- [ ] Domain objects transition state via invariant-preserving commands, not arbitrary request setters.
- [ ] Constructors, setters, ORM hooks, and hydration have no hidden out-of-contract business side effects.
- [ ] Object references/foreign keys checked for ownership, tenant scope, and action permissions.
- [ ] Every DB write path enforces resource/tenant/version conditions to mitigate TOCTOU.
- [ ] Queues/events verified for producer, schema version, job state, authority, and idempotency.
- [ ] Caches never become stale sources of authority or mix tenant data.
- [ ] Batches/imports enforce per-item authorization and explicit atomicity/partial-success contracts.
- [ ] Parse/validation/authorization errors never commit or trigger unauthorized side effects.
- [ ] Never fall back to legacy/unsafe deserializers or broader roles on error.
- [ ] Never serialize full ORM entities in responses when private/credential fields exist.
- [ ] Workload IAM/DB/storage privileges limit blast radius if decoders/workers are compromised.
- [ ] Unit, integration, negative, concurrency, and fault-injection tests observe DB/queues/storage.
- [ ] Schema/version migration plans, legacy entry-point removal, and rollback checks exist.
- [ ] Permissions, residual risks, owners, and runtime evidence reviewed prior to deployment.

**Conclusion:** **Controlling deserialization into objects** does not stop at picking a parser with fewer CVEs. Encapsulation requires that **input data never becomes authoritative state or privilege merely because it was parsed or bound into an object**. Separate bytes, DTOs, authorization decisions, domain commands, and persistence; restrict types, fields, and resources; avoid native object reconstruction from untrusted sources; and test batches, caches, queues, errors, and concurrency. With proof that every state-changing path preserves **least privilege, secure defaults, defense in depth, and fail-secure behavior**, systems dramatically reduce mass assignment, privilege escalation, and trust-boundary failures prior to deployment.
