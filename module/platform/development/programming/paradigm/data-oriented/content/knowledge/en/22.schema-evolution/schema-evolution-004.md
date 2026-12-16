# Default Values and Distinguishing Missing Fields From Empty Values

## Lesson Objectives

As a system grows, data schemas are often extended with new fields, changed in requiredness, or given default rules. A small decision such as "if the value is missing, use `false`" can alter the meaning of historical data, break partial-update contracts, or cause subtle bugs when multiple service versions run side by side.

In **Data Oriented Programming (DOP)**, data is represented with explicit contracts; operations receive and return explicit data, minimizing unintended state mutations. Therefore, **schema evolution** is more than adding a field to an `interface` or database table. We must clarify **which field is absent, which is intentionally set to `null`, which holds a valid yet "empty-looking" value, and at which boundary defaults are applied**.

This lesson **"Default Values and Distinguishing Missing Fields From Empty Values"** focuses on these distinctions across creation, reading old records, partial updates (PATCH), storage, and batch numeric processing. It uses TypeScript/JSON as the primary example, then compares with JSON Schema, SQL, Avro, Protocol Buffers, and columnar data representations.

After this lesson, you will be able to:

1. Accurately distinguish **missing field**, **`undefined`**, **`null`**, empty string, number `0`, `false`, and empty array.
2. Explain why **default values are a semantic decision**, not merely a technique to prevent read errors.
3. Choose appropriate policies for **CREATE**, **reading old records**, **PATCH**, **persisting data**, and **API responses**.
4. Write a runtime parser distinguishing field presence/absence via `Object.prototype.hasOwnProperty.call`, without losing data through misplaced `||` or `??`.
5. Design a v1-to-v2 schema migration that preserves the distinction between **unknown**, **cleared**, and **provided**.
6. Build a partial-update API with three explicit actions: **keep**, **clear**, and **set value**; verify version on write.
7. Understand the limitations of defaults in JSON Schema, SQL, Avro, and Protocol Buffers primitive fields.
8. Represent optional data in **SoA/TypedArray** without ambiguously using `0` or `NaN` as missing markers; measure cost and test compatibility.

> **Scope:** examples use TypeScript over runtime-checked data without framework dependencies. Default rules and the "cleared" state are an **illustrative contract** of the profile system in this lesson, not a universal law. For real business data, teams must confirm historical meaning before performing bulk migrations.

## 1. Six "Empty-Looking" Cases With Different Meanings

Consider these JSON payloads:

~~~json
{}
~~~

~~~json
{"phoneNumber": null}
~~~

~~~json
{"phoneNumber": ""}
~~~

~~~json
{"notificationsEnabled": false}
~~~

~~~json
{"retryLimit": 0}
~~~

~~~json
{"labels": []}
~~~

| Representation | What is known for certain | What **must not** be inferred automatically |
| --- | --- | --- |
| Key `phoneNumber` absent | Payload **did not supply** that field | User deleted their phone number |
| `"phoneNumber": null` | Key is present, JSON value is `null` | Phone number does not exist in the real world |
| `"phoneNumber": ""` | Key is present, value is a zero-length string | Empty string automatically equals `null` |
| `"notificationsEnabled": false` | Boolean `false` was supplied | Field was missing |
| `"retryLimit": 0` | Number `0` was supplied | Zero can be ignored because it is "falsy" |
| `"labels": []` | A list with **zero elements** was supplied | No information about labels |
| `"labels": null` | Key is present with value `null` | Can be replaced with an empty array without changing meaning |
| `"labels"` absent | Unknown whether a list was provided | Safe to clear an existing record's labels |

JavaScript also has `undefined`, which is **not a member of the JSON value set**. A JavaScript object can have a key whose value is `undefined`, whereas parsing valid JSON text never produces a field with value `undefined`.

**Key takeaway:** "not provided," "has no value," "valid empty value," and "set to default" are four states that **can differ in business meaning**. Contracts must define them before writing shorthand logic.

### Why a Field Name Alone Cannot Convey Meaning

Two systems can use `phoneNumber: null` differently:

- System A: `null` means **the user actively deleted** their phone number.
- System B: `null` means **the phone number was not collected**.
- System C: `null` is forbidden; an explicit state like `"unprovided"` must be used.

No single rule fits every domain. What matters is a **published and consistent meaning** across producers, consumers, storage, and versions.

## 2. Data Defaults Differ From "Picking a Convenient Value"

Suppose app v1 had no notifications feature. In v2, we add `notificationsEnabled`. A reasonable decision might be: **for v1 records lacking this field, set `false` on upgrade because v1 genuinely never sent notifications**.

Now consider `marketingConsent`. Having no data about marketing consent **does not mean** the user explicitly declined, much less consented. If the domain needs the distinction, use:

~~~ts
type MarketingConsent =
  | "unknown"
  | "not_granted"
  | "granted";
~~~

Applying a default of `"granted"` when no information exists is a severe semantic change. Even turning `unknown` into `"not_granted"` loses track of whether a decision was ever recorded, even though an operational policy might choose **not to send marketing** for both states.

### Five Questions a Default Must Answer

1. **In what context does it apply?** Creating a new record, reading an old record, partial update, or display?
2. **Can equivalent legacy behavior be proven?** If v1 always sorted newest first, `sortOrder = "newest"` in v2 accurately reflects legacy behavior.
3. **Is the default display-only or persisted?** A UI rendering fallback differs from a value written into the database.
4. **Does it erase information about absence?** Once `false` is written, you may no longer tell whether the user never chose or chose false.
5. **Who owns the policy?** Parser, migration, business layer, or database; multiple layers must not invent differing defaults.

Example policy table:

| New / changed field | Plausible default | Condition for validity |
| --- | --- | --- |
| `sortOrder` added in v2 | `"newest"` | v1 genuinely always sorted newest first |
| `labels` added in v2 | `[]` | v1 had no labels, no historical labels to preserve |
| Optional `notificationsEnabled` in v1 | `false` | v1 contract confirms missing field equals feature disabled |
| `phoneNumber` from optional to detailed state | Do not collapse to `null` | Need to preserve difference between missing, null, and value |
| `marketingConsent` missing | `"unknown"` | Do not assert consent or refusal never recorded |
| `timeZone` missing | Do not guess from IP/address | Need a reliable data source or explicit time policy |

**Defaults are not "observed real data."** If historical analytics are needed, consider keeping source/version metadata or inferred flags so backfilled values are not mistaken for user decisions.

## 3. One Field, Five Different Contexts

Handling an absent field should be determined by the **operation type**.

| Context | Absent field typically means | `null` can mean | Who decides? |
| --- | --- | --- | --- |
| **CREATE** | Apply published default, or reject if required | Set null if permitted; otherwise reject | Creation API and schema |
| **READ v1 record** | Historical data without field; migrate by version | An explicit value may carry specific meaning | Reader/migration |
| **Partial PATCH** | **Keep existing**, do not touch field | Delete/clear **if** API defines it so | PATCH contract |
| **DB INSERT** | May trigger column `DEFAULT` if column omitted per syntax | Usually stores SQL `NULL` if nullable, distinct from default | DB schema and query |
| **Response/API export** | Possibly omitted intentionally by projection, or unknown | Explicitly declared state | Output contract |

**Never apply one "fill defaults for all missing keys" function across CREATE, READ, and PATCH.** In PATCH, a missing key usually means "do not change the current value"; filling `false` on an omitted key can accidentally disable a feature.

Processing flow diagram:

~~~mermaid
flowchart TD
    A["Payload / Stored document"] --> B{"Data source?"}
    B -->|"CREATE"| C["Validate + apply only permitted CREATE defaults"]
    B -->|"READ old version"| D["Migrate from old schema, preserve presence"]
    B -->|"PATCH"| E["Parse into keep / clear / set"]
    C --> F["Validated domain record"]
    D --> F
    E --> G["Apply changes onto current snapshot"]
    G --> H["Conditional write by revision"]
    F --> I["Business logic / projection / batch"]
    H --> I
~~~

A sound design funnels different entry paths into **explicit domain types**; never scatter inconsistent default rules across UI, ORM, migration scripts, and services.

## 4. In JavaScript: Check Key Presence Before Reading Value

Consider an object whose key holds `undefined`:

~~~ts
const a: Record<string, unknown> = {};
const b: Record<string, unknown> = { phoneNumber: undefined };
const c: Record<string, unknown> = { phoneNumber: null };

const own = (o: object, key: string): boolean =>
  Object.prototype.hasOwnProperty.call(o, key);

console.log(own(a, "phoneNumber")); // false
console.log(own(b, "phoneNumber")); // true
console.log(own(c, "phoneNumber")); // true

console.log(a.phoneNumber); // undefined
console.log(b.phoneNumber); // undefined
console.log(c.phoneNumber); // null

console.log(JSON.stringify(a)); // "{}"
console.log(JSON.stringify(b)); // "{}": undefined keys are omitted
console.log(JSON.stringify(c)); // '{"phoneNumber":null}'
~~~

This is why **merely comparing `object.field === undefined` is insufficient** when you need to distinguish an absent key from a key present with `undefined`. When data comes from JSON text, `undefined` is not a JSON value; however, at direct TypeScript call boundaries, objects can still contain it.

### Why Use `hasOwnProperty.call` Instead of `in`?

~~~ts
const original = { phoneNumber: "0123456789" };
const child = Object.create(original) as Record<string, unknown>;

console.log("phoneNumber" in child); // true: traverses prototype
console.log(
  Object.prototype.hasOwnProperty.call(child, "phoneNumber")
); // false: checks only the object's own keys
~~~

`in` checks the entire prototype chain. Even for plain objects from `JSON.parse`, use an **own-property check** when deciding presence, especially if code receives objects from multiple sources or faces prototype tampering. Do not call `obj.hasOwnProperty(...)` directly because an object might lack that method or have a field with the same name.

### `??` and `||` Do Not Replace a Presence Policy

~~~ts
const limit = 0;
const enabled = false;
const title = "";

console.log(limit || 10); // 10: wrong if 0 is valid
console.log(limit ?? 10); // 0

console.log(enabled || true); // true: loses false
console.log(enabled ?? true); // false

console.log(title || "Default"); // "Default": loses ""
console.log(title ?? "Default"); // ""
~~~

`??` falls back only when a value is `null` or `undefined`. It **still cannot distinguish** "key absent" from "key present and null." If `null` means "intentionally cleared" while absent means "keep unchanged," `??` is also insufficient. Check presence first and branch explicitly per contract.

## 5. An Explicit Data Type for Three Historical States

The example system stores user profiles. Schema **v1** has:

- `schemaVersion = 1`.
- `id` is the profile ID; `revision` controls concurrent writes.
- `displayName` is required and non-empty.
- `phoneNumber` is **optional**: **absent** means "never provided"; **null** means "explicitly cleared"; **non-empty string** is the saved number.
- `notificationsEnabled` is optional; in v1, absence behaved equivalently to **notifications disabled** (an illustrative contract assumption).

In **v2**, we add `labels` and `sortOrder`, and promote phone representation to a **discriminated union**:

~~~ts
type PhoneState =
  | Readonly<{ kind: "unprovided" }>
  | Readonly<{ kind: "cleared" }>
  | Readonly<{ kind: "number"; value: string }>;

type SortOrder = "newest" | "oldest";

type ProfileV2 = Readonly<{
  schemaVersion: 2;
  id: string;
  revision: number;
  displayName: string;
  phone: PhoneState;
  notificationsEnabled: boolean;
  labels: readonly string[];
  sortOrder: SortOrder;
}>;
~~~

**Why use a union instead of just `string | null`?** We want to query:

- `{kind: "unprovided"}`: v1 never had the `phoneNumber` key.
- `{kind: "cleared"}`: had `phoneNumber: null`, representing a clear action per v1 contract.
- `{kind: "number", value: "…"}`: has a number.

If both absent and null are collapsed into a single `null` during migration, historical information is lost and cannot be recovered from overwritten v2 records.

### Two Similar-Looking Records That Must Migrate Differently

~~~json
{
  "schemaVersion": 1,
  "id": "P-401",
  "revision": 8,
  "displayName": "Minh",
  "notificationsEnabled": false
}
~~~

~~~json
{
  "schemaVersion": 1,
  "id": "P-402",
  "revision": 3,
  "displayName": "Linh",
  "phoneNumber": null,
  "notificationsEnabled": false
}
~~~

Target:

| v1 Source | `phone` in v2 domain |
| --- | --- |
| Missing `phoneNumber` | `{kind: "unprovided"}` |
| `"phoneNumber": null` | `{kind: "cleared"}` |
| `"phoneNumber": "0901234567"` | `{kind: "number", value: "0901234567"}` |

**Example default policy:** `labels = []` because v1 had no labels; `sortOrder = "newest"` because v1 behaved newest-first; `notificationsEnabled = false` when absent in v1 because the v1 contract defined this behavior. A product without those guarantees **must not copy this exact policy**.

## 6. Runtime Parser and v1 → v2 Migration in TypeScript

This implementation can be combined directly with the sections below. All untrusted inputs from JSON/databases are handled as `unknown` before producing `ProfileV2`.

### Shared Validation Helpers

~~~ts
function isRecord(value: unknown): value is Record<string, unknown> {
  return value !== null &&
    typeof value === "object" &&
    !Array.isArray(value);
}

function requireRecord(
  value: unknown,
  field: string
): Record<string, unknown> {
  if (!isRecord(value)) {
    throw new Error(field + " must be an object");
  }
  return value;
}

function hasOwn(
  value: Record<string, unknown>,
  key: string
): boolean {
  return Object.prototype.hasOwnProperty.call(value, key);
}

function requireText(value: unknown, field: string): string {
  if (
    typeof value !== "string" ||
    value.length === 0 ||
    value.trim().length === 0
  ) {
    throw new Error(field + " must be a non-empty string");
  }
  return value;
}

function requireRevision(value: unknown): number {
  if (typeof value !== "number" ||
      !Number.isSafeInteger(value) || value <= 0) {
    throw new Error("revision must be a positive safe integer");
  }
  return value;
}

function requireLabels(value: unknown): readonly string[] {
  if (!Array.isArray(value)) {
    throw new Error("labels must be an array of strings");
  }
  if (value.length > 100) {
    throw new Error("labels exceeds limit");
  }

  const result = value.map((item, index) =>
    requireText(item, "labels[" + index + "]")
  );

  if (new Set(result).size !== result.length) {
    throw new Error("labels must not contain duplicates");
  }
  return Object.freeze(result);
}

function requireSortOrder(value: unknown): SortOrder {
  if (value !== "newest" && value !== "oldest") {
    throw new Error("Invalid sortOrder");
  }
  return value;
}

function makePhone(kind: "unprovided" | "cleared"): PhoneState {
  // Return concrete branches so TypeScript preserves the discriminated union.
  return kind === "unprovided"
    ? Object.freeze({ kind: "unprovided" as const })
    : Object.freeze({ kind: "cleared" as const });
}

function makePhoneNumber(value: unknown): PhoneState {
  return Object.freeze({
    kind: "number" as const,
    value: requireText(value, "phoneNumber"),
  });
}
~~~

`requireText` in the example **does not silently trim values before storing**, because silent normalization can alter the meaning of supplied IDs or names. Real systems should define format contracts for phone numbers (e.g., E.164 if chosen), Unicode, length limits, and security; this snippet validates minimal shape only.

### Converting a v1 Record to the v2 Domain

~~~ts
function migrateV1(input: Record<string, unknown>): ProfileV2 {
  if (input.schemaVersion !== 1) {
    throw new Error("This is not a v1 profile");
  }

  let phone: PhoneState;

  if (!hasOwn(input, "phoneNumber")) {
    phone = makePhone("unprovided");
  } else if (input.phoneNumber === null) {
    phone = makePhone("cleared");
  } else {
    // Present undefined is not valid JSON under the v1 contract.
    phone = makePhoneNumber(input.phoneNumber);
  }

  let notificationsEnabled = false; // Historical v1 policy.
  if (hasOwn(input, "notificationsEnabled")) {
    if (typeof input.notificationsEnabled !== "boolean") {
      throw new Error("notificationsEnabled must be a boolean");
    }
    notificationsEnabled = input.notificationsEnabled;
  }

  return Object.freeze({
    schemaVersion: 2,
    id: requireText(input.id, "id"),
    revision: requireRevision(input.revision),
    displayName: requireText(input.displayName, "displayName"),
    phone,
    notificationsEnabled,
    labels: Object.freeze([] as string[]),
    sortOrder: "newest" as const,
  });
}
~~~

**Reading v1 produces one unified output.** We do not mutate `input`, do not insert `phoneNumber` into the old object, and do not write to the DB inside this function. Because migration here is a **pure value transformation**, it can be tested deterministically with fixed fixtures.

Note a design choice: `labels` and `sortOrder` **only exist in v2**, so v1 must not send them and expect them to be treated as v2 data. A production system may choose to reject new keys inside v1 payloads to catch producers using the wrong version; this example mainly validates v1-meaningful fields. With untrusted sources, use a **per-version allowlist** or strict schema validator before invoking migration.

### Reading Stored v2 Records

Never adopt a "fill defaults for anything missing" rule for v2 records, as doing so can mask **corrupted v2 records**. Required fields in v2 must be present with valid types.

~~~ts
function parsePhoneV2(value: unknown): PhoneState {
  const raw = requireRecord(value, "phone");
  if (raw.kind === "unprovided") {
    return makePhone("unprovided");
  }
  if (raw.kind === "cleared") {
    return makePhone("cleared");
  }
  if (raw.kind === "number") {
    return makePhoneNumber(raw.value);
  }
  throw new Error("Invalid phone state");
}

function parseV2(input: Record<string, unknown>): ProfileV2 {
  if (input.schemaVersion !== 2) {
    throw new Error("This is not a v2 profile");
  }

  if (typeof input.notificationsEnabled !== "boolean") {
    throw new Error("Missing or invalid notificationsEnabled");
  }

  return Object.freeze({
    schemaVersion: 2,
    id: requireText(input.id, "id"),
    revision: requireRevision(input.revision),
    displayName: requireText(input.displayName, "displayName"),
    phone: parsePhoneV2(input.phone),
    notificationsEnabled: input.notificationsEnabled,
    labels: requireLabels(input.labels),
    sortOrder: requireSortOrder(input.sortOrder),
  });
}

function readStoredProfile(input: unknown): ProfileV2 {
  const raw = requireRecord(input, "profile");

  if (raw.schemaVersion === 1) return migrateV1(raw);
  if (raw.schemaVersion === 2) return parseV2(raw);

  throw new Error("Unsupported profile version");
}
~~~

`readStoredProfile` **reads both old and new versions into a shared domain type**. When adding v3, do not arbitrarily alter the v1 branch's semantics; add a verified migration/parse path accompanied by historical sample data.

### Verifying the Three States With Concrete Data

~~~ts
const absentPhoneV1: unknown = {
  schemaVersion: 1,
  id: "P-401",
  revision: 8,
  displayName: "Minh",
  notificationsEnabled: false,
};

const clearedPhoneV1: unknown = {
  schemaVersion: 1,
  id: "P-402",
  revision: 3,
  displayName: "Linh",
  phoneNumber: null,
};

const givenPhoneV1: unknown = {
  schemaVersion: 1,
  id: "P-403",
  revision: 1,
  displayName: "Hoa",
  phoneNumber: "0901234567",
  notificationsEnabled: true,
};

const a = readStoredProfile(absentPhoneV1);
const b = readStoredProfile(clearedPhoneV1);
const c = readStoredProfile(givenPhoneV1);

console.log(a.phone); // { kind: "unprovided" }
console.log(b.phone); // { kind: "cleared" }
console.log(c.phone); // { kind: "number", value: "0901234567" }

console.log(a.notificationsEnabled); // false (present value)
console.log(b.notificationsEnabled); // false (v1 default)
console.log(a.sortOrder);             // "newest"
console.log(a.labels.length);         // 0
~~~

In terms of data type, both `a.notificationsEnabled` and `b.notificationsEnabled` are `false`. If the system requires reporting "which values were set by the user versus inferred by migration," **the current domain type is insufficient**: you must also store provenance metadata or a presence union for that field. **Omitting** provenance here is an intentional choice based on the assumption that v1 treats both cases equivalently.

## 7. On Creation: Only Apply Defaults Where the Contract Permits

A **CREATE** command creating a new profile usually has no existing record to "keep." Thus, omitting `labels` and getting `[]`, or omitting `sortOrder` and getting `"newest"`, can be valid.

~~~ts
type CreateProfile = Readonly<{
  id: string;
  displayName: string;
  phone: PhoneState;
  notificationsEnabled: boolean;
  labels: readonly string[];
  sortOrder: SortOrder;
}>;

function parseCreateProfile(input: unknown): CreateProfile {
  const raw = requireRecord(input, "createProfile");

  let phone: PhoneState = makePhone("unprovided");
  if (hasOwn(raw, "phoneNumber")) {
    // CREATE has no prior value to "clear"; null is rejected.
    if (raw.phoneNumber === null) {
      throw new Error("CREATE does not accept phoneNumber: null");
    }
    phone = makePhoneNumber(raw.phoneNumber);
  }

  if (
    hasOwn(raw, "notificationsEnabled") &&
    typeof raw.notificationsEnabled !== "boolean"
  ) {
    throw new Error("notificationsEnabled must be a boolean");
  }

  return Object.freeze({
    id: requireText(raw.id, "id"),
    displayName: requireText(raw.displayName, "displayName"),
    phone,
    notificationsEnabled: hasOwn(raw, "notificationsEnabled")
      ? raw.notificationsEnabled as boolean
      : false,
    labels: hasOwn(raw, "labels")
      ? requireLabels(raw.labels)
      : Object.freeze([] as string[]),
    sortOrder: hasOwn(raw, "sortOrder")
      ? requireSortOrder(raw.sortOrder)
      : "newest" as const,
  });
}

console.log(parseCreateProfile({
  id: "P-404",
  displayName: "Trang",
  notificationsEnabled: false,
  labels: [],
}).labels); // []
~~~

`parseCreateProfile` returns a **creation value** rather than generating revisions or writing to storage itself. In the illustrative CREATE contract, **omitting `phoneNumber`** means unprovided; **`phoneNumber: null` is rejected** because creating a new record has no old phone number to "clear." This is context-dependent: in PATCH, `null` is a defined clear action. The write layer can assign `schemaVersion: 2` and `revision: 1` within the system's transaction/port. In real production systems, system-managed fields like `id`, `revision`, or permission states should not be client-supplied if the contract reserves them for the server.

**A create API does not have to share the same defaults as a migration.** They should match only when the business rationale genuinely matches. For example, a system might change creation defaults in v3 while still preserving historical behavior for v1/v2 records.

## 8. PATCH: Missing Means Unchanged, Null Can Mean Clear

In partial updates (*partial update*), a missing field usually means **no change requested**. To avoid confusion, never directly use a "default-filled" payload object as the replacement record.

The example's PATCH contract:

| PATCH Field | Missing | `null` | Valid value |
| --- | --- | --- | --- |
| `displayName` | Keep unchanged | **Reject** | Non-empty string: set new name |
| `phoneNumber` | Keep previous state | **Clear** to `{kind:"cleared"}` | Non-empty string: set number |
| `notificationsEnabled` | Keep unchanged | **Reject** | `true` or `false`: write exact value |
| `labels` | Keep unchanged | **Reject** | `[]` or string array: replace list |
| `sortOrder` | Keep unchanged | **Reject** | `"newest"` / `"oldest"` |
| `expectedRevision` | **Reject** | **Reject** | Positive integer; protects concurrent writes |

There are three basic action types:

~~~ts
type Keep = Readonly<{ kind: "keep" }>;
type Clear = Readonly<{ kind: "clear" }>;
type SetValue<T> = Readonly<{ kind: "set"; value: T }>;

type Change<T> = Keep | SetValue<T>;
type NullableChange<T> = Keep | Clear | SetValue<T>;

const KEEP: Keep = Object.freeze({ kind: "keep" });

type ProfilePatch = Readonly<{
  expectedRevision: number;
  displayName: Change<string>;
  phoneNumber: NullableChange<string>;
  notificationsEnabled: Change<boolean>;
  labels: Change<readonly string[]>;
  sortOrder: Change<SortOrder>;
}>;
~~~

`Keep` represents **no change requested**, `Clear` is reserved for clearable fields, and `SetValue<T>` preserves the exact value type (including `false`, `0`, or `[]` when permitted by the schema). This is a form of **command data**: processing logic never guesses intent from default values.

### PATCH Parser Checking Explicit Presence

~~~ts
function parseProfilePatch(input: unknown): ProfilePatch {
  const raw = requireRecord(input, "patch");

  const allowed = new Set([
    "expectedRevision",
    "displayName",
    "phoneNumber",
    "notificationsEnabled",
    "labels",
    "sortOrder",
  ]);

  // Do not silently ignore unknown update fields or
  // server-only fields like schemaVersion, revision, id.
  for (const key of Object.keys(raw)) {
    if (!allowed.has(key)) {
      throw new Error("Unsupported PATCH field: " + key);
    }
  }

  const displayName: Change<string> =
    !hasOwn(raw, "displayName")
      ? KEEP
      : Object.freeze({
          kind: "set" as const,
          value: requireText(raw.displayName, "displayName"),
        });

  const phoneNumber: NullableChange<string> =
    !hasOwn(raw, "phoneNumber")
      ? KEEP
      : raw.phoneNumber === null
        ? Object.freeze({ kind: "clear" as const })
        : Object.freeze({
            kind: "set" as const,
            value: requireText(raw.phoneNumber, "phoneNumber"),
          });

  let notificationsEnabled: Change<boolean> = KEEP;
  if (hasOwn(raw, "notificationsEnabled")) {
    if (typeof raw.notificationsEnabled !== "boolean") {
      throw new Error("notificationsEnabled must be a boolean");
    }
    notificationsEnabled = Object.freeze({
      kind: "set",
      value: raw.notificationsEnabled,
    });
  }

  const labels: Change<readonly string[]> =
    !hasOwn(raw, "labels")
      ? KEEP
      : Object.freeze({
          kind: "set" as const,
          value: requireLabels(raw.labels),
        });

  const sortOrder: Change<SortOrder> =
    !hasOwn(raw, "sortOrder")
      ? KEEP
      : Object.freeze({
          kind: "set" as const,
          value: requireSortOrder(raw.sortOrder),
        });

  if (
    [
      displayName, phoneNumber,
      notificationsEnabled, labels, sortOrder,
    ].every((change) => change.kind === "keep")
  ) {
    throw new Error("PATCH contains no changes");
  }

  return Object.freeze({
    expectedRevision: requireRevision(raw.expectedRevision),
    displayName,
    phoneNumber,
    notificationsEnabled,
    labels,
    sortOrder,
  });
}
~~~

Points to note:

- `notificationsEnabled: false` **is not skipped** as falsy; it becomes `{kind:"set", value:false}`.
- `labels: []` is treated as **setting an empty list**, not "no list sent."
- `phoneNumber: null` is a **clear request**, distinct from an absent field.
- `phoneNumber: undefined` in a JavaScript object is not a valid PATCH; the parser calls `requireText(undefined)` and rejects.
- `displayName: null` is rejected rather than silently turned into a default string.
- Any update key outside the allowlist is rejected; this catches client typos like `notificationsEnable` or unsupported fields.

### Valid and Invalid PATCH Examples

~~~ts
const p1 = parseProfilePatch({
  expectedRevision: 8,
  phoneNumber: null,
  notificationsEnabled: false,
  labels: [],
});

console.log(p1.phoneNumber.kind);         // "clear"
console.log(p1.notificationsEnabled);     // { kind: "set", value: false }
console.log(p1.labels);                   // { kind: "set", value: [] }

const p2 = parseProfilePatch({
  expectedRevision: 8,
  displayName: "Minh Anh",
});

console.log(p2.phoneNumber.kind);         // "keep"
console.log(p2.notificationsEnabled.kind); // "keep"
~~~

In a standard like JSON Merge Patch (RFC 7396), `null` means **delete the member from the target document object**, not necessarily "set field to null." The parser above describes **this lesson's defined PATCH contract**, where `phoneNumber: null` means **clear** and the v2 domain keeps a `"cleared"` marker. If a system claims to follow a specific PATCH standard, it must adhere strictly to that standard; never mix rules and call them equivalent.

## 9. Applying PATCH to an Immutable Snapshot and Conditional Writes

A good parser is only the first step. Once you have `ProfilePatch`, the business function applies it to a **validated snapshot**, mutating neither input objects nor calling the database directly.

~~~ts
type PatchDecision =
  | Readonly<{
      ok: true;
      next: ProfileV2;
    }>
  | Readonly<{
      ok: false;
      code: "VERSION_CONFLICT" | "REVISION_OVERFLOW";
    }>;

function applyProfilePatch(
  current: ProfileV2,
  patch: ProfilePatch
): PatchDecision {
  if (current.revision !== patch.expectedRevision) {
    return { ok: false, code: "VERSION_CONFLICT" };
  }

  const nextRevision = current.revision + 1;
  if (!Number.isSafeInteger(nextRevision)) {
    return { ok: false, code: "REVISION_OVERFLOW" };
  }

  let phone = current.phone;

  if (patch.phoneNumber.kind === "clear") {
    phone = makePhone("cleared");
  } else if (patch.phoneNumber.kind === "set") {
    phone = makePhoneNumber(patch.phoneNumber.value);
  }

  const next: ProfileV2 = Object.freeze({
    ...current,
    revision: nextRevision,
    displayName: patch.displayName.kind === "set"
      ? patch.displayName.value
      : current.displayName,
    phone,
    notificationsEnabled:
      patch.notificationsEnabled.kind === "set"
        ? patch.notificationsEnabled.value
        : current.notificationsEnabled,
    labels: patch.labels.kind === "set"
      ? patch.labels.value
      : current.labels,
    sortOrder: patch.sortOrder.kind === "set"
      ? patch.sortOrder.value
      : current.sortOrder,
  });

  return { ok: true, next };
}

const current = readStoredProfile(absentPhoneV1);
const patch = parseProfilePatch({
  expectedRevision: 8,
  phoneNumber: null,
  notificationsEnabled: false,
  labels: [],
});

const result = applyProfilePatch(current, patch);
if (!result.ok) throw new Error(result.code);

console.log(result.next.revision);             // 9
console.log(result.next.phone);                // { kind: "cleared" }
console.log(result.next.notificationsEnabled); // false
console.log(result.next.labels.length);        // 0
console.log(current.phone);                    // { kind: "unprovided" }
console.log(current.revision);                 // 8
~~~

The core `applyProfilePatch` produces a new snapshot, leaving the old one intact. Because parsers freeze `labels`/`phone` and never return raw mutable arrays, sharing unchanged fields between old and new snapshots is valid within **this example's scope**. TypeScript's `Readonly` alone does not prevent mutable aliasing; real APIs must protect data at storage boundaries and across workers.

**Revision rule:** the example increments `revision` on every accepted PATCH, even if a `set` value equals the old value. Another system may choose to treat no-op updates differently, but it must define that explicitly and verify event, cache, and idempotency handling.

### Writing by Revision: Pure Cores Do Not Prevent Lost Updates

Suppose A and B both read `revision = 8` and both construct `next` at version 9. If the repository blindly overwrites without checking, the second write can erase the first update.

The repository contract must be:

~~~text
loadProfile(id) -> snapshot with revision

parseProfilePatch(payload)
applyProfilePatch(snapshot, patch) -> next if valid

commitIfRevision(
  id = snapshot.id,
  expectedRevision = snapshot.revision,
  next = result.next
)

If zero rows updated:
  return VERSION_CONFLICT or re-read and handle per policy.
~~~

In SQL, use `UPDATE ... WHERE id = ? AND revision = ?` checking the updated row count, or a transaction providing equivalent concurrency guarantees. **Pre-checking in a pure function never replaces atomic conditional writes.**

If a request is retried after the server commits but the response was lost, a command carrying the old `expectedRevision` may get a conflict. If the business requires an idempotent API, use an **idempotency key** and transactional result store. Never assume "both PATCHes carry the same values" makes blind duplicate writes harmless.

## 10. A Presence Semantics Test Matrix

The following cases distinguish what must be tested at the **parser**, **migration**, **apply function**, and **repository**.

| Scenario | Expected result |
| --- | --- |
| v1 missing `phoneNumber` | V2 `phone.kind = "unprovided"` |
| v1 with `phoneNumber: null` | V2 `phone.kind = "cleared"` |
| v1 with `phoneNumber: "090..."` | V2 `phone.kind = "number"` with exact string |
| v1 missing `notificationsEnabled` | Receives `false` per historical policy |
| v1 with `notificationsEnabled: false` | Keeps `false`, does not turn into `true` |
| v2 missing `notificationsEnabled` | **Reject** due to corrupted v2 contract |
| PATCH missing `phoneNumber` | Keeps `current.phone` |
| PATCH with `phoneNumber: null` | Transitions to `cleared` |
| PATCH with `notificationsEnabled: false` | Sets exact `false` |
| PATCH with `labels: []` | Sets empty list |
| PATCH missing `labels` | Keeps current list |
| PATCH with `labels: null` | Reject |
| PATCH with `phoneNumber: ""` | Reject per non-empty phone contract |
| PATCH with no changed fields | Reject |
| PATCH missing/wrong `expectedRevision` | Reject |
| Two commands writing from revision 8 | Only one commit succeeds with CAS |
| PATCH retried after commit | Handled per idempotency/revision policy, no blind double-write |
| Reading unknown schema version | Reject and alert/quarantine, do not guess |

You can turn the table into unit tests using `mustReject`:

~~~ts
function mustReject(action: () => unknown): void {
  let rejected = false;
  try {
    action();
  } catch {
    rejected = true;
  }
  if (!rejected) throw new Error("Expected rejection");
}

mustReject(() => parseProfilePatch({
  expectedRevision: 8,
  labels: null,
}));

mustReject(() => parseProfilePatch({
  expectedRevision: 8,
  notificationsEnabled: null,
}));

mustReject(() => parseProfilePatch({
  expectedRevision: 8,
  phoneNumber: "",
}));

mustReject(() => readStoredProfile({
  schemaVersion: 2,
  id: "P-401",
  revision: 8,
  displayName: "Minh",
  phone: { kind: "unprovided" },
  labels: [],
  sortOrder: "newest",
  // Missing notificationsEnabled: v2 must reject.
}));
~~~

These tests prove the system **does not apply defaults in the wrong places**. Alongside unit tests, test serialization/deserialization round-trips and anonymized real historical data when permitted, since many missing/empty edge cases appear only in legacy records.

## 11. Schema Evolution: Compatibility Is More Than "No Parse Errors"

When upgrading from v1 to v2, consider:

- **New reader reading old writer** (*backward compatibility*): reader v2 can read v1 if a migration branch exists.
- **Old reader reading new writer** (*forward compatibility*): reader v1 likely cannot understand the new `phone.kind`, `labels`, or `sortOrder`.
- **Both directions** (*full compatibility*): both directions are supported under the defined contract.

For **reader v1** to read v2 records, you may need a **v1 projection** or keep writing the v1 format during transition. You cannot assume "v2 just adds fields" is automatically compatible if v1 used a `phoneNumber` string while v2 switched to a `phone` union.

### When Is Adding a Field With a Default Compatible?

Only when **old readers** permit unknown fields and **new readers** know how to handle missing fields in old data without distorting semantics. For binary protocols, also consider field numbers/positions, types, wire encodings, and presence rules.

**Risky example:** v1 used `retryLimit = 0` to mean "no retries." v2 changes the default to 3 and new code uses `obj.retryLimit || 3`. When reading a v1 record with explicit `0`, v2 turns it into `3`—not just a coding bug, but an **unintended operational policy change**.

### Distinguishing Missing Data From Old Schemas vs. Corruption

A v1 record **cannot** have v2's `sortOrder` field if schema v1 never defined it. Its absence is **expected**. However, a v2 record required to have `sortOrder` that lacks it is a **contract violation**.

If readers blindly fill `"newest"` for both, corrupted v2 data looks repaired, hiding write bugs from operations. A sound policy must **branch on source version**, not merely check whether a field is absent.

## 12. Technologies Interpret "Default" and "Presence" Differently

You cannot copy a rule directly from JSON to SQL or a binary codec without checking the specification.

### 12.1. JSON and JSON Schema

JSON distinguishes **absent key**, `null`, empty string, number `0`, boolean `false`, and empty array. JSON has no `undefined`.

In JSON Schema:

- `required` states that a key **must be present**; if its value is `null`, validity depends on the value's schema.
- `type: "null"` or a union like `type: ["string","null"]` permits explicit null.
- `default` is an **annotation**. Validating against JSON Schema alone **does not guarantee** a tool inserts defaults into the instance.
- Some validation libraries offer a separate mutate/fill-default mode; if used, verify docs, version behavior, and the difference between **absent** and **null**.

Abbreviated structural schema example:

~~~json
{
  "type": "object",
  "required": ["id", "displayName"],
  "properties": {
    "id": { "type": "string", "minLength": 1 },
    "displayName": { "type": "string", "minLength": 1 },
    "phoneNumber": { "type": ["string", "null"] },
    "notificationsEnabled": {
      "type": "boolean",
      "default": false
    },
    "labels": {
      "type": "array",
      "items": { "type": "string" },
      "default": []
    }
  }
}
~~~

**Note:** a payload with `notificationsEnabled: null` is **invalid** against the `boolean` type above, even though the schema defines `default: false`. A default does not tell a validator to coerce explicit null to false.

### 12.2. SQL DEFAULT and SQL NULL

In many SQL DBMSs, a column's `DEFAULT` is used when an `INSERT` **omits the column** or uses the `DEFAULT` keyword per system syntax. Supplying an **explicit SQL NULL** normally does not trigger the default; the outcome depends on `NOT NULL` and specific DB behavior.

~~~sql
CREATE TABLE preferences (
    profile_id VARCHAR(64) PRIMARY KEY,
    notifications_enabled BOOLEAN NOT NULL DEFAULT FALSE,
    phone_number VARCHAR(32) NULL
);

-- Omitting notifications_enabled: DB applies DEFAULT FALSE.
INSERT INTO preferences (profile_id)
VALUES ('P-401');

-- Explicit NULL on phone_number: stores NULL per schema.
INSERT INTO preferences (profile_id, phone_number)
VALUES ('P-402', NULL);

-- Supplying explicit NULL to a NOT NULL column is usually rejected;
-- never assume it becomes FALSE.
-- INSERT INTO preferences (profile_id, notifications_enabled)
-- VALUES ('P-403', NULL);
~~~

**Omitting a JSON key is not automatically equivalent to SQL DEFAULT.** If an ORM always generates `INSERT` with `notifications_enabled = NULL`, the outcome differs from omitting the column. Similarly, an `UPDATE` setting `NULL` does not mean "ignore this field"—unless the application builds custom SQL logic.

A nullable SQL column only holds two value states: NULL or non-NULL. If you need to preserve both **unprovided** and **cleared**, store an extra status/flag or different representation; a single SQL NULL cannot recover both historical states.

### 12.3. Avro: Reader Defaults Do Not Mean Writers Added the Field

In Avro, writer and reader schemas can differ. When a reader schema defines a field **absent from the writer schema**, the reader's default can be applied during schema resolution per Avro rules. This **does not mean** the writer retrofitted that value into previously written messages.

Things to check:

- Which writer schema was used for existing data?
- Does the new reader schema define a valid default matching the field type?
- Can the field accept `null`, and how are union branches ordered?
- Do renames, type changes, or semantic changes comply with compatibility rules?

If bytes written under v1 **lack information** to distinguish "uncollected" from "cleared," an Avro default cannot invent history the system never stored.

### 12.4. Protocol Buffers: Default Values and Presence

In many proto3 **scalar** fields with *implicit presence*, reading an unset field returns the type's default value such as `0`, `false`, or `""`. Reading the value alone therefore cannot tell whether **the field was omitted** or **explicitly sent with the default value**.

Mechanisms like **`optional` with explicit presence**, `oneof`, or wrapper messages can preserve presence when appropriate. Check the exact schema/runtime version and JSON mapping rules; never assume all generated APIs expose identical presence methods.

If the domain must distinguish "not sent" from "explicitly sent `0`," **do not rely on an implicit-presence scalar without additional rules**. Field numbers/tags and evolution policies must also remain stable across the protocol.

### 12.5. Self-Describing Formats Cannot Rescue Collapsed Semantics

JSON, CBOR, or MessagePack can encode structures and value kinds more explicitly than raw buffers. Yet if a producer writes the exact same `null` for two distinct states, **a self-describing format cannot recover collapsed information**.

Schemas, validation, versioning, default policies, and provenance are **complementary layers of responsibility**, not substitutes for one another.

## 13. Upgrade Roadmap: Expand → Read → Write → Backfill → Contract

When multiple services deploy asynchronously, a schema cannot be upgraded atomically in one code change.

A cautious roadmap:

~~~mermaid
flowchart LR
    A["1. Declare v2 contract"] --> B["2. New readers read v1 and v2"]
    B --> C["3. New writers emit v2 on schedule"]
    C --> D["4. Verified v1 backfill"]
    D --> E["5. Measure and reconcile"]
    E --> F["6. Retire v1 support when criteria are met"]
~~~

### Step 1 — Document Policies Before Editing Schemas

For each field, document:

- Name, type, range, unit, required/optional/nullable.
- Meaning of **absent** and **null** in each version.
- Default values on CREATE, reading legacy data, and PATCH.
- Whether a default represents **equivalent legacy behavior** or inferred data.
- Cross-field constraints, security/authorization, and freshness requirements.

### Step 2 — Deploy New Readers First

Reader v2 reads both v1 and v2 via `readStoredProfile`. Real v1 records must be verified using historical samples (*golden fixtures*) and validated contracts.

If legacy clients cannot read v2, provide a compatible projection API or delay Writer v2. **Never treat a rollout as safe solely because internal services build cleanly.**

### Step 3 — Begin Writing v2 Conditionally

Emit new fields only after required readers understand them; in multi-version systems or retrying queues, consider:

- Late-arriving events produced by old instances.
- Updates overwriting new records with previously read v1 objects.
- Old PATCH handlers that might ignore or strip new fields if doing full-record replacement.
- Rollback of a new writer reverting to v1 output.

A **full-document read–modify–write** by an old client can unintentionally wipe out v2 fields. Protect against this via optimistic concurrency, field-level updates, or conversion/version guards.

### Step 4 — Backfill With Checkpoints and Provenance

Backfill transforms stored records from v1 to v2. Require:

1. Identify target records by explicit `schemaVersion`.
2. Produce v2 via the tested migration function.
3. Write conditionally by ID/revision or proper transactions so newer updates are not overwritten.
4. Record counts of **upgraded / rejected / needing review**, along with reasons.
5. Support safe reruns without duplicate writes: **idempotent migration** or reliable checkpoints.
6. Store source version/provenance if historical analytics need to distinguish inferred values.
7. Ensure backups or verified recovery plans exist.

**Do not blindly run `UPDATE ... SET field = DEFAULT WHERE field IS NULL`** if both explicit NULL and legacy missing were stored as SQL NULL. At that point, the distinguishing bit may already be lost or only exist in audit logs/other versions; base the migration on real evidence.

### Step 5 — Contract Only With Evidence

Retire the v1 branch once legacy sources, queues, historical archives, replicas, and clients are all addressed per policy. Avoid removing the v1 parser while messages remain "in flight" or users hold old backups needing import.

## 14. Missing Values in Columnar Data: Do Not Use 0 as Empty

In DOP, systems may convert objects/records into **Structure of Arrays (SoA)** for batch scanning. However, a `Float64Array` stores only numbers; it has no `null` or "absent key" equivalent to a JSON object.

Suppose each sensor has an alert threshold `limitC`. The v2 contract:

- **Absent:** no threshold info → `state = 0`.
- **Explicit `null`:** device cleared its threshold → `state = 1`.
- **Finite real number**, including `0`: threshold is set → `state = 2` and `valuesC[i]` holds the number.

We pair a **presence/state column with the value column**:

~~~ts
type OptionalLimit =
  | Readonly<{ kind: "unprovided" }>
  | Readonly<{ kind: "cleared" }>
  | Readonly<{ kind: "number"; valueC: number }>;

type LimitColumns = Readonly<{
  states: Uint8Array;    // 0=unprovided, 1=cleared, 2=number
  valuesC: Float64Array;
}>;

function toLimitColumns(
  items: readonly OptionalLimit[]
): LimitColumns {
  const states = new Uint8Array(items.length);
  const valuesC = new Float64Array(items.length);

  for (let i = 0; i < items.length; i++) {
    const item = items[i]!;

    if (item.kind === "unprovided") {
      states[i] = 0;
    } else if (item.kind === "cleared") {
      states[i] = 1;
    } else {
      if (!Number.isFinite(item.valueC)) {
        throw new Error("Limit value is not finite");
      }
      states[i] = 2;
      valuesC[i] = item.valueC;
    }
  }

  return { states, valuesC };
}

function sumProvidedLimits(columns: LimitColumns): number {
  if (columns.states.length !== columns.valuesC.length) {
    throw new Error("Columns are misaligned");
  }

  let result = 0;
  for (let i = 0; i < columns.states.length; i++) {
    const state = columns.states[i];

    if (state !== 0 && state !== 1 && state !== 2) {
      throw new Error("Invalid state code");
    }
    if (state !== 2) continue;

    result += columns.valuesC[i]!;
    if (!Number.isFinite(result)) {
      throw new Error("Sum is no longer finite");
    }
  }
  return result;
}

const limits: readonly OptionalLimit[] = [
  { kind: "unprovided" },
  { kind: "cleared" },
  { kind: "number", valueC: 0 },
  { kind: "number", valueC: 2.5 },
];

const limitColumns = toLimitColumns(limits);
console.log(Array.from(limitColumns.states)); // [0, 1, 2, 2]
console.log(sumProvidedLimits(limitColumns));  // 2.5
~~~

The `valuesC[i] = 0` entries for non-numeric elements are meaningless payload placeholders; always inspect `states[i]` first. Conversely, `0` when `state = 2` is a **valid value** and must be included. This separates **presence** from **value** without ambiguous sentinels.

### Why Not Pick `NaN` for "Missing"?

Some workloads adopt `NaN` as a missing-data sentinel, but it brings problems:

- `NaN` can also arise from arithmetic errors, conflating "missing" with "invalid calculation."
- Arithmetic and comparisons with `NaN` have special semantics.
- JSON has no valid `NaN` literal.
- If the domain distinguishes **absent** from **cleared**, a single `NaN` sentinel is still insufficient.

A **bitmap/state array** preserves semantics while keeping numeric values contiguous. Measure the cost of the state column and branches; it does not automatically make every algorithm faster or SIMD-friendly.

## 15. Batching, ECS, and Ownership During Schema Changes

From the same v2 schema, different systems may need different representations:

- API reading one profile: readable record with `PhoneState`.
- Reporting over millions of profiles: `Uint8Array` presence columns alongside numeric statistic columns.
- ECS or multi-entity pipelines: component data stored in chunks where each system reads only needed columns.
- Migration jobs: read versioned snapshots, build new outputs, validate, and write conditionally.

Whether using AoS, SoA, ECS, batching, or SIMD, maintain these invariants:

1. **Same version and same order** across all columns belonging to one record set.
2. **Do not confuse unknown states with `0`/`false`**, especially in averages, sums, or classifications.
3. **Do not mutate old data through a mutable alias** while another pipeline reads it.
4. **Do not publish new data before validation/migration completes**.
5. **Do not parallelize writes** across chunks sharing memory without clear ownership/synchronization.
6. **Measure projection, migration, presence checks, and GC costs**, not just a summation loop.

A safe implementation pattern is **mutable inside owner scope, immutable snapshot by external contract**. For example, a worker can populate its own chunk's `Uint8Array` and `Float64Array` and transfer them upon completion. When publishing to readers, manage buffer lifetimes, protect against aliasing, and avoid premature reuse.

## 16. Observability, Auditing, and Testing Evolution

Schema evolution correctness is not proven by a few clean examples. Measure what a silent wrong default could hide.

### Metrics to Monitor

| Metric | Question |
| --- | --- |
| Records by `schemaVersion` | What v1/v2 ratio still remains? |
| Missing / null / value rates | Has the presence distribution shifted abnormally? |
| Fields defaulted by migration | Was there a spike after a deployment? |
| Rejected payloads | Version errors, invalid nulls, unsupported fields? |
| Write failures from revision conflicts | Are old clients overwriting or contending? |
| Backfill successes/failures | Is the upgrade progressing, are records unmigratable? |
| Data unreadable by old readers | Did a new writer ship before required readers? |
| Aggregate report discrepancies | Did null/0/false semantics shift in reports? |
| Migration / decode / projection time | Did the new schema increase latency/GC? |
| Fallback audit | Was a value explicit, inferred, or system-assigned? |

Do not log raw phone numbers or user payloads to debug presence issues; log **states**, versions, error codes, and privacy-protected identifiers.

### Multi-Layer Testing

- **Parser unit tests:** every missing/null/false/0/[]/empty-string case.
- **Golden fixtures:** real or faithful v1 samples; business-approved migration outputs.
- **Property-based tests:** generate varied field presence permutations and verify invariants hold.
- **Round-trip tests:** serialize and deserialize preserving presence semantics if the format/contract promises it.
- **Producer/consumer contract tests:** v1/v2 services working across skewed rollout versions.
- **DB integration tests:** SQL defaults, NULLs, ORM inserts/UPDATEs, CAS/revisions, and retries.
- **Fault injection:** interrupted migration, old client writing during backfill, late events.
- **SoA correctness tests:** sums/filters over records and over columns yield equivalent results on the same snapshot.

## 17. Common Anti-Patterns

1. **`value || default` across all field types.** Erases valid `0`, `false`, and `""`.
2. **`value ?? default` when null has distinct meaning.** Collapses absent fields and explicit nulls into one branch.
3. **One "fill defaults" parser shared by CREATE and PATCH.** Omitted PATCH keys accidentally overwrite values.
4. **Treating `null` as garbage to "clean up."** May erase records of intentional clear actions.
5. **Picking defaults that look nicer rather than matching historical behavior.** Reports and features silently change when reading old data.
6. **Adding fields without checking version.** Corrupted v2 records pass as valid v1 records, hiding errors.
7. **Trusting TypeScript optional fields for runtime safety.** `as` casts and compile-time types do not inspect actual JSON.
8. **Using SQL NULL for both unknown and cleared.** When distinction is needed, one bit of information is lost.
9. **Assuming JSON Schema `default` mutates instances.** Behavior depends on validator libraries/modes, not a universal guarantee.
10. **Assuming proto3 scalar `0` proves the producer sent `0`.** Under implicit presence, that distinction may be lost.
11. **Blindly overwriting all v1 records with v2 in one sweep.** Risks losing concurrent writes or blocking recovery.
12. **Skipping extra-field validation in PATCH.** Client typos succeed silently while changing nothing.
13. **Mixing UI display defaults with persisted values.** A rendering fallback becomes a stored user choice on the next save.
14. **Using `0` in a TypedArray as "missing."** Corrupts statistics when `0` is valid.
15. **Testing only on one clean schema version.** Fails to uncover historical missing/null edge cases.

## 18. Practice Exercises

**Exercise 1 — Seven distinct states.** Explain the difference between an absent key, a JS property present with `undefined`, JSON `null`, empty string, `0`, boolean `false`, and empty array. Which can appear in standard JSON text, and which exist only in JavaScript objects?

**Exercise 2 — Reading wrong with `||`.** Given `retryLimit = 0`, `notificationsEnabled = false`, and `displayName = ""`, compute `x || fallback` and `x ?? fallback`. Design proper presence checking when explicit `null` must be rejected.

**Exercise 3 — Designing defaults on version bump.** System v1 lacked `sortOrder` and always showed newest first. V2 adds `sortOrder`. Propose defaults for migrated v1 records and newly created profiles. What changes if v1 allowed users to toggle sort order without saving their choice?

**Exercise 4 — State-preserving migration.** Use the three v1 records in Section 6 to verify `phone.kind`. If an earlier migration turned both absent and null into SQL NULL, can all three states be reconstructed? Which data sources would be needed?

**Exercise 5 — Exact PATCH.** For a v2 profile with `notificationsEnabled = true`, `labels = ["important"]`, and `phone.kind = "number"`, apply a PATCH containing `{expectedRevision:8, notificationsEnabled:false, labels:[]}`. What is `phone` afterward? How does the result change if PATCH includes `phoneNumber:null`?

**Exercise 6 — Runtime parser.** Write tests rejecting PATCHes missing `expectedRevision`, or sending `displayName:null`, `notificationsEnabled:null`, `labels:null`, `phoneNumber:""`, or `notificationsEnable:false`. Why is an API that succeeds while silently dropping unknown keys dangerous?

**Exercise 7 — Reading corrupted v2.** Construct an object with `schemaVersion:2` missing `sortOrder`. Explain why `parseV2` rejects it and why v1 historical defaults must not be applied to this record.

**Exercise 8 — JSON Schema and databases.** Compare `default: false` in JSON Schema with `BOOLEAN NOT NULL DEFAULT FALSE` in SQL. What happens when the field is absent? When explicit `null` is sent? Why can an ORM sending `NULL` differ from omitting the column in `INSERT`?

**Exercise 9 — Avro and Protobuf.** Contrast Avro reader defaults when the writer omits a field against proto3 scalar implicit presence. If you must distinguish "not sent" from "explicitly sent `0`," which schema mechanism should you choose instead of reading the numeric value alone?

**Exercise 10 — Multi-version deployment.** Diagram the rollout order for upgrading readers, writers, backfill, and contract when v1 and v2 clients run concurrently. What bug can a v1 client cause via full-document read–modify–write? Propose safeguards.

**Exercise 11 — SoA and missing data.** Given `limitC` for four sensors—absent, null, `0`, and `2.5`—design `states: Uint8Array` and `valuesC: Float64Array`. Sum only "provided" entries and explain why checking `valuesC[i] === 0` for missing is wrong.

**Exercise 12 — Migration observability.** Design a dashboard tracking version counts, absent/null/value counts, materialized defaults, errors, revision conflicts, and report discrepancies. Propose at least three failure-injection tests before letting v2 writers emit data.

**Exercise 13 — Performance cost.** Measure read+validate+migrate time for 100,000 v1 records; compare against normalized v2 records and presence-column projection. Why is benchmarking only the `Float64Array` loop while ignoring conversion/migration insufficient?

## Key Takeaways

**"Missing field" is not "empty value," and "default value" is not an event that actually occurred in data.** `null`, `false`, `0`, `""`, `[]`, and an absent key can carry distinct meanings depending on schema, version, and operation. When evolving schemas, decide explicitly when defaults apply, when values stay unchanged, when inputs are rejected, and when extra state must be stored to prevent data loss.

A durable workflow is: **declare versioned contracts → check presence via runtime parsers → migrate old data intentionally → express PATCH commands as keep/clear/set → write conditionally by revision → test compatibility and outcomes**. When moving to SoA, ECS, batching, or SIMD, maintain **presence/state columns** alongside numeric values; locality optimizations must never trade away data correctness. Measure validation, migration, projection, synchronization, and memory costs rather than benchmarking one processing loop in isolation.
