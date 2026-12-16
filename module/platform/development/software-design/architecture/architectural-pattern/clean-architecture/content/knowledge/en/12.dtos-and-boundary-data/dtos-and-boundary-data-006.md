# Handling Missing Values, Defaults, Enums, and Incompatible Data

A data boundary in Clean Architecture does more than copy field names from JSON into an object. It must also interpret **what an omitted field means, whether `null` is valid, when defaults apply, how new/old enum values are handled, and what to do when the system receives incompatible data**.

Solving these with seemingly harmless shortcuts like `value || defaultValue`, casting `as SomeEnum`, or ignoring unknown fields can alter user intent, silently lose data, and couple business policy to how a particular protocol encodes data.

This lesson belongs to the **DTOs and Boundary Data** chapter of the `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE` module. The module's goal is applying Clean Architecture to separate business policy from UI, databases, and frameworks under the **Dependency Rule**; designing Entities, Use Cases, boundaries, adapters, composition roots, and dependency tests so systems evolve more easily.

**Lesson objectives:** accurately read the meaning of boundary data; design transparent input/output models; handle defaults and enums in context; and cope with legacy, newer, or corrupt data without creating invalid domain state.

## 1. Why does missing data not equal empty data?

Consider an API for updating course settings:

~~~http
PATCH /courses/course-42/settings
Content-Type: application/json

{
  "enrollmentOpen": false,
  "seatLimit": null
}
~~~

Under an illustrative API contract:

- **Omitting** `visibility`: keep the current visibility setting unchanged.
- `enrollmentOpen: false`: close enrollment, not “field not sent.”
- `seatLimit: null`: remove the seat limit, distinct from `seatLimit: 0`.
- `seatLimit: 0`: invalid because the limit is defined as a positive integer.
- `visibility: "public"`: request changing to public mode.
- `visibility: "secret"`: value outside the current API version's enum, handled under compatibility policy.

These interpretations are **explicitly designed contract conventions**, not inherent meanings of `null` or HTTP PATCH. Another API might treat `null` as an error or expose a separate `resetToDefault` operation. What matters is **never letting behavior emerge accidentally from language syntax**.

### Table distinguishing input states

| Request data | Representation meaning | In the example PATCH |
| --- | --- | --- |
| Field **absent** | Client gave no instruction for that field | **Keep unchanged** |
| `"seatLimit": null` | Client intentionally sent null | **Clear limit** |
| `"seatLimit": 0` | Client sent literal 0 | **Reject** due to positive-number invariant |
| `"enrollmentOpen": false` | Client sent literal false | **Set false** |
| `"visibility": ""` | Client sent empty string | **Reject** |
| `"visibility": "public"` | A supported value | **Set PUBLIC** in domain |
| `"visibility": "secret"` | Unrecognized value | **Reject** under current write contract |
| `"seatLimit": "20"` | String, not number | **Reject**, unless API explicitly defines coercion |

Never treat `0`, `false`, `""`, `null`, and “missing property” as equivalent. They carry distinct semantics and can drive completely different business decisions.

## 2. Distinguishing absent, undefined, null, and falsy in JavaScript/TypeScript

Standard JSON has `null` but **has no `undefined` value**. However, after parsing JSON into JavaScript, you must distinguish **a non-existent property** from **an existing property whose value is `undefined`** whenever objects are constructed in memory rather than parsed from JSON.

~~~typescript
const absent: Record<string, unknown> = {};
const explicitlyUndefined: Record<string, unknown> = {
  seatLimit: undefined
};
const explicitNull: Record<string, unknown> = { seatLimit: null };

console.log(absent.seatLimit);             // undefined
console.log(explicitlyUndefined.seatLimit); // undefined
console.log(explicitNull.seatLimit);        // null

const hasOwn = (value: object, key: string): boolean =>
  Object.prototype.hasOwnProperty.call(value, key);

console.log(hasOwn(absent, "seatLimit"));             // false
console.log(hasOwn(explicitlyUndefined, "seatLimit")); // true
console.log(hasOwn(explicitNull, "seatLimit"));        // true
~~~

The first two objects return the same value on property access yet **differ in whether the field was provided**. For PATCH, that difference decides between “keep unchanged” and “an invalid instruction was supplied.”

Several important rules:

- `Object.prototype.hasOwnProperty.call(obj, key)` checks **own properties**, avoiding false positives from prototypes.
- The `"seatLimit" in obj` operator also checks the prototype chain, so it cannot fully replace `hasOwnProperty` for this check.
- `JSON.stringify({ x: undefined })` typically omits `x`; `JSON.stringify({ x: null })` keeps `x: null`.
- TypeScript's `field?: T` is a static optionality annotation, **does not validate runtime data**, and cannot by itself express “sent null to clear.”
- Typing boundary input as `unknown` forces validation before use; `as SomeDto` is merely a type assertion, not parsing.

### Why `||` often corrupts defaults

~~~typescript
const requestedOpen = false;
const defaultOpen = true;

console.log(requestedOpen || defaultOpen); // true: WRONG—overrides intent to close
console.log(requestedOpen ?? defaultOpen); // false

const requestedLimit = 0;
console.log(requestedLimit || 50); // 50: hides literal 0
console.log(requestedLimit ?? 50); // 0
~~~

The `||` operator falls back to the default for every falsy value, including `false`, `0`, `""`, `null`, and `undefined`. The `??` operator falls back only on `null` or `undefined`.

Yet **`??` is still insufficient for every contract**: when `null` means **clear limit** rather than “use default,” `seatLimit ?? defaultLimit` is still wrong. For PATCH, use an explicit representation for the three states **keep / set / clear**.

## 3. Defaults in CREATE differ from defaults in PATCH

**CREATE** initializes a non-existent object. When the contract marks a field optional, defaults can establish a valid starting state.

**PATCH** modifies an existing object. An omitted field usually means **do not change**, never “reset to default.”

Illustrative product rules for a new course:

| Property | Default on create | When PATCH omits field |
| --- | --- | --- |
| Visibility | `PRIVATE` | Keep current visibility |
| Enrollment open | `false` | Keep current flag |
| Seat limit | `null` (unlimited) | Keep current limit |

A common mistake:

~~~typescript
// Avoid: applying CREATE defaults onto UPDATE.
function patchWrong(current: CourseSettings, body: Record<string, unknown>) {
  current.visibility = (body.visibility as string) || "PRIVATE";
  current.enrollmentOpen = (body.enrollmentOpen as boolean) || false;
  current.seatLimit = (body.seatLimit as number | null) ?? null;
}
~~~

If a client updates only `enrollmentOpen`, this code accidentally resets `visibility` to PRIVATE and `seatLimit` to unlimited. It can also break invariants because it casts without validating.

**Principle:** CREATE defaults apply only when initializing a new resource or on an explicit reset command. For PATCH, model **absence as a KEEP instruction** rather than inventing a new value.

### Where should defaults live?

- **API contract defaults:** the adapter may parse and normalize syntax, yet should not invent domain policy.
- **Business defaults at Entity creation:** domain factories or Use Cases decide initial state per product requirements.
- **Technical defaults (e.g., timeouts, page sizes):** adapters/configuration own these when purely technical.
- **Database defaults:** can safeguard persisted rows, yet should not be the sole authority enforcing policies that multiple entry points must honor.

Never scatter **three different default values** across the HTTP adapter, Entity, and database. Identify the policy owner and keep other layers consistent with it.

## 4. Designing an explicit PATCH contract for the Use Case

At the HTTP boundary, the request is an untrusted object. Inside the application, an update command should express **explicit operational intent**.

~~~typescript
// domain/CourseSettings.ts — domain concepts
export type Visibility = "PUBLIC" | "PRIVATE" | "UNLISTED";

export type FieldChange<T> =
  | Readonly<{ kind: "KEEP" }>
  | Readonly<{ kind: "SET"; value: T }>;

export type NullableFieldChange<T> =
  | FieldChange<T>
  | Readonly<{ kind: "CLEAR" }>;
~~~

~~~typescript
// application/UpdateCourseSettingsInput.ts
import {
  Visibility, FieldChange, NullableFieldChange
} from "../domain/CourseSettings";

// Allows input adapters to share these types without duplicating definitions.
export type {
  Visibility, FieldChange, NullableFieldChange
} from "../domain/CourseSettings";

export type UpdateCourseSettingsInput = Readonly<{
  actorId: string;
  courseId: string;
  visibility: FieldChange<Visibility>;
  seatLimit: NullableFieldChange<number>;
  enrollmentOpen: FieldChange<boolean>;
}>;
~~~

This is a **Use Case Input**, not an HTTP Request DTO. It does not care whether `null` arrived in JSON or a CLI command passed `--unlimited`.

Examples of explicit commands:

~~~typescript
const update: UpdateCourseSettingsInput = {
  actorId: "owner-1",
  courseId: "course-42",
  visibility: { kind: "KEEP" },
  seatLimit: { kind: "CLEAR" },
  enrollmentOpen: { kind: "SET", value: false }
};
~~~

The Use Case never guesses whether `seatLimit: undefined` means keep or clear. It receives an explicit `CLEAR` instruction. If clearing a property is disallowed, that field's change type offers only `KEEP` and `SET`.

Another variant is passing an operation list `[{ path, op, value }]`. Choose that only when the business genuinely needs multi-operation patch semantics; for a handful of fields, a discriminated union is far clearer and easier to test.

## 5. Parser in the input adapter: turning external data into clear intent

The illustrative HTTP API v2 accepts these fields:

- `visibility` accepts `"public"`, `"private"`, `"unlisted"`;
- `seatLimit` accepts a positive integer or `null` to remove the limit;
- `enrollmentOpen` accepts a boolean;
- an omitted field means keep unchanged.

Input must be parsed from `unknown`, never type-cast directly.

~~~typescript
// adapters/http/parseCourseSettingsPatch.ts
import {
  Visibility,
  FieldChange,
  NullableFieldChange,
  UpdateCourseSettingsInput
} from "../../application/UpdateCourseSettingsInput";

type PatchChanges = Pick<
  UpdateCourseSettingsInput,
  "visibility" | "seatLimit" | "enrollmentOpen"
>;

export class InvalidPatchBody extends Error {
  constructor(readonly code: string) {
    super(code);
  }
}

function owns(record: Record<string, unknown>, key: string): boolean {
  return Object.prototype.hasOwnProperty.call(record, key);
}

function parseVisibility(value: unknown): Visibility {
  switch (value) {
    case "public": return "PUBLIC";
    case "private": return "PRIVATE";
    case "unlisted": return "UNLISTED";
    default: throw new InvalidPatchBody("UNSUPPORTED_VISIBILITY");
  }
}

export function parseCourseSettingsPatch(raw: unknown): PatchChanges {
  if (raw === null || typeof raw !== "object" || Array.isArray(raw)) {
    throw new InvalidPatchBody("INVALID_OBJECT");
  }

  const data = raw as Record<string, unknown>;
  const allowed = new Set(["visibility", "seatLimit", "enrollmentOpen"]);

  for (const key of Object.keys(data)) {
    if (!allowed.has(key)) {
      throw new InvalidPatchBody("UNKNOWN_FIELD");
    }
  }

  let visibility: FieldChange<Visibility> = { kind: "KEEP" };
  if (owns(data, "visibility")) {
    visibility = {
      kind: "SET",
      value: parseVisibility(data.visibility)
    };
  }

  let seatLimit: NullableFieldChange<number> = { kind: "KEEP" };
  if (owns(data, "seatLimit")) {
    if (data.seatLimit === null) {
      seatLimit = { kind: "CLEAR" };
    } else if (
      typeof data.seatLimit === "number" &&
      Number.isSafeInteger(data.seatLimit) &&
      data.seatLimit > 0
    ) {
      seatLimit = { kind: "SET", value: data.seatLimit };
    } else {
      throw new InvalidPatchBody("INVALID_SEAT_LIMIT");
    }
  }

  let enrollmentOpen: FieldChange<boolean> = { kind: "KEEP" };
  if (owns(data, "enrollmentOpen")) {
    if (typeof data.enrollmentOpen !== "boolean") {
      throw new InvalidPatchBody("INVALID_ENROLLMENT_OPEN");
    }
    enrollmentOpen = { kind: "SET", value: data.enrollmentOpen };
  }

  if (
    visibility.kind === "KEEP" &&
    seatLimit.kind === "KEEP" &&
    enrollmentOpen.kind === "KEEP"
  ) {
    throw new InvalidPatchBody("EMPTY_PATCH");
  }

  return { visibility, seatLimit, enrollmentOpen };
}
~~~

Notable properties:

1. The parser uses own-property checks to distinguish **absent fields** from `null` and `undefined`.
2. `false` is not overwritten with a default value.
3. `0` is rejected under the positive-limit policy; never silently converted to `null`.
4. Enums are mapped from **HTTP tokens** to **supported domain values**.
5. Unknown fields are rejected, avoiding silent no-ops when a client misspells a key.
6. `null` means CLEAR only for `seatLimit`, not automatically valid for every field.

The parser adopts a **strict input policy**: unknown fields are rejected. An API prioritizing forward compatibility may allow ignoring specific extra fields, yet that must be an explicit public rule rather than assuming unknown keys are harmless.

### Why not pass the HTTP DTO straight to the Use Case?

If the Use Case accepts `{ visibility?: string; seatLimit?: number | null }`, every caller must understand how absent, `null`, and invalid strings differ. When a CLI or message consumer is added, identical checks end up duplicated everywhere.

This mapper yields resolved intent: `KEEP` / `SET` / `CLEAR`. The Use Case cares solely about **application intent**.

## 6. Domain Model enforces invariants without knowing JSON syntax

An Entity can maintain state and update rules as follows:

~~~typescript
// domain/Course.ts
import {
  Visibility,
  FieldChange,
  NullableFieldChange
} from "./CourseSettings";

export type CourseSettingsSnapshot = Readonly<{
  courseId: string;
  visibility: Visibility;
  seatLimit: number | null;
  enrollmentOpen: boolean;
}>;

export type SettingsChange = Readonly<{
  visibility: FieldChange<Visibility>;
  seatLimit: NullableFieldChange<number>;
  enrollmentOpen: FieldChange<boolean>;
}>;

export class Course {
  #visibility: Visibility;
  #seatLimit: number | null;
  #enrollmentOpen: boolean;

  constructor(
    readonly id: string,
    readonly ownerId: string,
    visibility: Visibility,
    seatLimit: number | null,
    enrollmentOpen: boolean,
    readonly enrolledCount: number
  ) {
    if (!id.trim() || !ownerId.trim()) {
      throw new Error("INVALID_COURSE_IDENTITY");
    }
    if (!Number.isSafeInteger(enrolledCount) || enrolledCount < 0) {
      throw new Error("INVALID_ENROLLED_COUNT");
    }
    if (seatLimit !== null &&
        (!Number.isSafeInteger(seatLimit) ||
         seatLimit <= 0 ||
         seatLimit < enrolledCount)) {
      throw new Error("INVALID_SEAT_LIMIT");
    }
    if (!["PUBLIC", "PRIVATE", "UNLISTED"].includes(visibility)) {
      throw new Error("INVALID_VISIBILITY");
    }
    if (typeof enrollmentOpen !== "boolean") {
      throw new Error("INVALID_ENROLLMENT_STATE");
    }

    this.#visibility = visibility;
    this.#seatLimit = seatLimit;
    this.#enrollmentOpen = enrollmentOpen;
  }

  isOwnedBy(actorId: string): boolean {
    return this.ownerId === actorId;
  }

  updateSettings(change: SettingsChange): void {
    const nextVisibility =
      change.visibility.kind === "SET"
        ? change.visibility.value
        : this.#visibility;

    const nextSeatLimit =
      change.seatLimit.kind === "CLEAR"
        ? null
        : change.seatLimit.kind === "SET"
          ? change.seatLimit.value
          : this.#seatLimit;

    const nextEnrollmentOpen =
      change.enrollmentOpen.kind === "SET"
        ? change.enrollmentOpen.value
        : this.#enrollmentOpen;

    // Validate the full target state before mutating any field.
    if (!["PUBLIC", "PRIVATE", "UNLISTED"].includes(nextVisibility)) {
      throw new Error("INVALID_VISIBILITY");
    }
    if (nextSeatLimit !== null &&
        (!Number.isSafeInteger(nextSeatLimit) ||
         nextSeatLimit <= 0 ||
         nextSeatLimit < this.enrolledCount)) {
      throw new Error("INVALID_SEAT_LIMIT");
    }
    if (typeof nextEnrollmentOpen !== "boolean") {
      throw new Error("INVALID_ENROLLMENT_STATE");
    }

    this.#visibility = nextVisibility;
    this.#seatLimit = nextSeatLimit;
    this.#enrollmentOpen = nextEnrollmentOpen;
  }

  snapshot(): CourseSettingsSnapshot {
    return Object.freeze({
      courseId: this.id,
      visibility: this.#visibility,
      seatLimit: this.#seatLimit,
      enrollmentOpen: this.#enrollmentOpen
    });
  }
}
~~~

**Dependency direction to preserve:** `Course` imports domain types from `domain/CourseSettings.ts`; application imports/re-exports those types to define the Use Case Input; the HTTP adapter imports the application contract to construct inputs. Domain **never** imports application or adapter code. Thus types are defined **exactly once** in the inner layer.

Domain protects the invariant: when `seatLimit` is present, it must be positive and not lower than `enrolledCount`. Even after HTTP adapter parsing, the Entity re-checks because the Use Case may be invoked through other channels.

Key point: **an application-level check before writing does not prevent race conditions**. If `enrolledCount` can grow concurrently, the repository/transaction must guard the invariant using versions or appropriate concurrency controls on save.

## 7. Use Case handles intent, permissions, and conflicts

Application receives unambiguous input, loads the Course, checks permissions, applies changes, and persists.

~~~typescript
// application/UpdateCourseSettings.ts
import { Course, CourseSettingsSnapshot } from "../domain/Course";
import { UpdateCourseSettingsInput } from "./UpdateCourseSettingsInput";

export type LoadedCourse = Readonly<{
  course: Course;
  version: number;
}>;

export interface CourseRepository {
  load(courseId: string): Promise<LoadedCourse | null>;
  save(course: Course, expectedVersion: number):
    Promise<"SAVED" | "VERSION_CONFLICT">;
}

export type UpdateSettingsResult =
  | Readonly<{ kind: "UPDATED"; output: CourseSettingsSnapshot }>
  | Readonly<{
      kind: "REJECTED";
      reason:
        | "INVALID_INPUT"
        | "COURSE_NOT_FOUND"
        | "FORBIDDEN"
        | "INVALID_SEAT_LIMIT"
        | "INVALID_VISIBILITY"
        | "VERSION_CONFLICT";
    }>;

export class UpdateCourseSettings {
  constructor(private readonly courses: CourseRepository) {}

  async execute(input: UpdateCourseSettingsInput): Promise<UpdateSettingsResult> {
    if (!input.courseId.trim() || !input.actorId.trim()) {
      return { kind: "REJECTED", reason: "INVALID_INPUT" };
    }

    const loaded = await this.courses.load(input.courseId);
    if (!loaded) {
      return { kind: "REJECTED", reason: "COURSE_NOT_FOUND" };
    }

    if (!loaded.course.isOwnedBy(input.actorId)) {
      return { kind: "REJECTED", reason: "FORBIDDEN" };
    }

    try {
      loaded.course.updateSettings({
        visibility: input.visibility,
        seatLimit: input.seatLimit,
        enrollmentOpen: input.enrollmentOpen
      });
    } catch (error) {
      if (error instanceof Error &&
          (error.message === "INVALID_SEAT_LIMIT" ||
           error.message === "INVALID_VISIBILITY")) {
        return { kind: "REJECTED", reason: error.message };
      }
      throw error;
    }

    const saved = await this.courses.save(loaded.course, loaded.version);
    if (saved === "VERSION_CONFLICT") {
      return { kind: "REJECTED", reason: saved };
    }

    return { kind: "UPDATED", output: loaded.course.snapshot() };
  }
}
~~~

The Use Case does not deal with absent JSON properties or unknown enums because the adapter already converted them into instructions. Nor does it import SQL, ORM, HTTP statuses, or serializers.

When `VERSION_CONFLICT` occurs, the Use Case should not blindly overwrite another actor's changes. Clients can reload and re-apply the patch onto the newer version, or use controlled retries if policy permits.

### Distinguishing parser errors from domain errors

- `visibility: "secret"` is rejected at the **input adapter**, because the API does not recognize that representation.
- `seatLimit: -1` is rejected at the **input adapter** for violating the contract.
- A call to the Use Case via another channel intentionally passing `seatLimit = -1` is still rejected by the **Domain Entity**.
- `seatLimit = 5` when 10 learners are already enrolled is rejected by the **Domain Entity**.
- `seatLimit = 20` when 18 are enrolled while two others enroll concurrently requires **transactions/version checks** in persistence to protect correctness.

Layers do not have to repeat every check identically; they guard **different boundaries**.

## 8. Controller maps HTTP DTOs and output models

The controller accepts an `unknown` body, reads the actor from an authenticated context, calls the mapper and Use Case, and turns the outcome into an HTTP response.

~~~typescript
// adapters/http/PatchCourseSettingsController.ts
import { parseCourseSettingsPatch, InvalidPatchBody } from
  "./parseCourseSettingsPatch";
import { UpdateCourseSettings } from
  "../../application/UpdateCourseSettings";

type Request = Readonly<{
  params: { courseId: string };
  body: unknown;
  principal?: { actorId: string };
}>;

type Response = Readonly<{
  status: number;
  body: unknown;
}>;

export class PatchCourseSettingsController {
  constructor(private readonly useCase: UpdateCourseSettings) {}

  async handle(req: Request): Promise<Response> {
    if (!req.principal) {
      return { status: 401, body: { code: "UNAUTHENTICATED" } };
    }

    let changes;
    try {
      changes = parseCourseSettingsPatch(req.body);
    } catch (error) {
      if (error instanceof InvalidPatchBody) {
        return { status: 400, body: { code: error.code } };
      }
      throw error;
    }

    const result = await this.useCase.execute({
      actorId: req.principal.actorId,
      courseId: req.params.courseId,
      ...changes
    });

    if (result.kind === "UPDATED") {
      const output = result.output;
      return {
        status: 200,
        body: {
          courseId: output.courseId,
          visibility: output.visibility.toLowerCase(),
          seatLimit: output.seatLimit,
          enrollmentOpen: output.enrollmentOpen
        }
      };
    }

    const status =
      result.reason === "COURSE_NOT_FOUND" ? 404 :
      result.reason === "FORBIDDEN" ? 403 :
      result.reason === "VERSION_CONFLICT" ? 409 : 422;

    return { status, body: { code: result.reason } };
  }
}
~~~

HTTP status codes are an **adapter convention**, not part of the Domain. Production systems may choose different codes per API policy and must assess security rules when deciding whether to reveal resource existence.

Never use `Object.assign(course, req.body)` or spread the raw request into an Entity: an extra field like `ownerId` causes **mass assignment** bugs. The mapper above accepts only allowlisted fields.

## 9. Enums: two categories requiring different handling

Enums frequently represent course statuses, payment types, or learning levels. Problems arise when a producer adds a new value unknown to older consumers, or when stored data still holds values from an older version.

### 9.1. Incoming commands: fail safely on unknown enums

Suppose API v2 supports only:

~~~typescript
type Visibility = "PUBLIC" | "PRIVATE" | "UNLISTED";
~~~

A client sends `visibility: "secret"`. The controller **must not** coerce it to PRIVATE just to “keep going”:

~~~typescript
// AVOID: turning an unrecognized input into an active decision.
const visibility = isKnown(input) ? input : "PRIVATE";
~~~

When a request asks to change visibility and the system does not understand the intent, the safe response is **returning a clear validation/support error** so the client never mistakenly assumes its request took effect.

For incoming commands with side effects, **failing closed** is generally far safer than silently ignoring or guessing an enum.

### 9.2. Incoming statuses from external systems: you may need UNKNOWN

An adapter reading payment statuses from a provider may encounter a new value. Never coerce every unknown value into `FAILED` or `SUCCEEDED` if doing so triggers erroneous business transitions.

A result type representing unrecognized values:

~~~typescript
// adapters/payment/decodeProviderStatus.ts
export type ProviderPaymentStatus =
  | Readonly<{ kind: "KNOWN"; value: "PENDING" | "SUCCEEDED" | "FAILED" }>
  | Readonly<{ kind: "UNRECOGNIZED"; rawValue: string }>;

export function decodeProviderStatus(raw: unknown): ProviderPaymentStatus {
  switch (raw) {
    case "pending": return { kind: "KNOWN", value: "PENDING" };
    case "succeeded": return { kind: "KNOWN", value: "SUCCEEDED" };
    case "failed": return { kind: "KNOWN", value: "FAILED" };
    default:
      return {
        kind: "UNRECOGNIZED",
        rawValue: typeof raw === "string" ? raw : "<non-string>"
      };
  }
}
~~~

The adapter can emit bounded metrics, log the event for reconciliation, and **avoid irreversible state transitions** on unrecognized enums. Treat the raw value as untrusted data when logging or responding.

The distinction lies in **usage context**:

- **Commands intending to mutate the system:** unrecognized enums should generally be rejected.
- **External events/statuses:** preserve the unrecognized marker for investigation, decoder upgrades, or deferred decisions; avoid mapping into a specific domain status without proof.
- **Display-only data:** UIs may render a label like `"Unknown"` if product allows, without silently overwriting stored values in persistence.

## 10. Forward and backward compatibility when adding enums

**Backward compatibility**: newer clients or consumers can still handle data/contracts from older versions.

**Forward compatibility**: older consumers still behave safely when encountering data created by newer producers. Not every change can be forward-compatible.

Suppose v1 knows `"public"` and `"private"`, and v2 adds `"unlisted"`:

- A v2 server receiving a v1 request with older visibility values still understands it.
- A v1 client **will not necessarily** understand a response containing `"unlisted"`.
- Updating a union type on the server does not magically teach old mobile apps to support the new status.
- If old clients must keep working, the API may need separate versioning, negotiation, or a response contract explicitly designed with an UNKNOWN fallback.
- Do not silently map `UNLISTED → PRIVATE` if doing so alters display, permissions, or access rules erroneously.

### “Closed” vs. “open” enums

| Property | Closed enum | Open enum |
| --- | --- | --- |
| Contract | Accepts only a fixed set of values | May receive new values not yet known to clients |
| Best suited for | Commands requiring exact decisions | Read/display statuses, independently evolving integrations |
| Behavior on new values | Return explicit error | Preserve/represent UNKNOWN with a designed fallback |
| Risk | Requires coordinated consumer upgrades | Consumers might skip handling an important new case |
| Safety condition | Runtime validation | Branching logic must include an unrecognized branch |

There is no rule that “enums are always closed” or “enums are always open.” Choose based on the operation's nature and the cost of misbehavior.

## 11. Incompatible data: classify before handling

“Incompatible” can refer to several distinct problems:

| Situation | Example | Appropriate handling |
| --- | --- | --- |
| **Missing required field** | Row lacks `courseId` | Report corrupt data; refuse to construct Entity |
| **Type mismatch** | Seat limit is `"30"` instead of a number | Convert only if the schema/version defines it explicitly |
| **Disallowed null** | Visibility is `null` | Reject; never fall back to a default unless contracted |
| **Legacy enum** | `"VISIBLE"` in v1, now `"PUBLIC"` | v1 mapper/migration with explicit conversion rule |
| **Newer enum** | Provider returns `"processing_review"` | Preserve UNRECOGNIZED and defer sensitive transitions |
| **Renamed field** | `maxLearners` became `seatLimit` | Versioned mapper, migration |
| **Changed semantics** | `0` used to mean unlimited, now `null` means unlimited | Dispatch by schema version; never guess across all rows |
| **Corrupt data** | Negative counts, unparseable dates | Quarantine/alert/migration; never “fix” silently |
| **Producer sends new field** | `futureFlag` appears | Follow strict/tolerant consumer policy and security rules |

Avoid a catch-all `parseOrDefault(value)` helper for everything. Some cases are valid under an **official compatibility rule**; others must halt to preserve correctness.

### Never force corrupt data into a Domain Entity

~~~typescript
// Anti-example: invalid persisted data is silently "patched up."
const seatLimit = Number(row.seat_limit) || 50;
const visibility = row.visibility || "PRIVATE";
const course = new Course(id, ownerId, visibility, seatLimit, true, 0);
~~~

If a legacy row stored `0` meaning unlimited, that code silently turns it into 50. If the row holds an unknown newer enum, that code may coerce it to PRIVATE. Both alter business meaning with zero explicit decision.

## 12. Versioned mappers for historical data

Suppose an older schema looked like:

~~~json
{
  "schemaVersion": 1,
  "courseId": "course-42",
  "ownerId": "owner-1",
  "access": "VISIBLE",
  "maxLearners": 0,
  "enrollmentOpen": false,
  "enrolledCount": 0
}
~~~

In schema v1, the **confirmed rules** were: `access: "VISIBLE"` equals PUBLIC; `"HIDDEN"` equals PRIVATE; `maxLearners = 0` means unlimited. Schema v2 uses `visibility` and `seatLimit: null`.

The mapper should dispatch on **schemaVersion**, rather than guessing from `0` across arbitrary rows.

~~~typescript
// adapters/persistence/parsePersistedCourse.ts
import { Course, Visibility } from "../../domain/Course";

type LegacyRow = Readonly<{
  schemaVersion: 1;
  courseId: string;
  ownerId: string;
  access: "VISIBLE" | "HIDDEN";
  maxLearners: number;
  enrollmentOpen: boolean;
  enrolledCount: number;
}>;

type CurrentRow = Readonly<{
  schemaVersion: 2;
  courseId: string;
  ownerId: string;
  visibility: Visibility;
  seatLimit: number | null;
  enrollmentOpen: boolean;
  enrolledCount: number;
}>;

function fromLegacy(row: LegacyRow): Course {
  const visibility: Visibility =
    row.access === "VISIBLE" ? "PUBLIC" : "PRIVATE";

  const seatLimit = row.maxLearners === 0
    ? null
    : row.maxLearners;

  return new Course(
    row.courseId,
    row.ownerId,
    visibility,
    seatLimit,
    row.enrollmentOpen,
    row.enrolledCount
  );
}

function fromCurrent(row: CurrentRow): Course {
  return new Course(
    row.courseId,
    row.ownerId,
    row.visibility,
    row.seatLimit,
    row.enrollmentOpen,
    row.enrolledCount
  );
}
~~~

These two functions illustrate only how to interpret data **already validated per version**, not a parser accepting arbitrary rows. In a production adapter, input starts as `unknown` and undergoes structural, type, enum, and version validation **before being treated as `LegacyRow` or `CurrentRow`**.

If `schemaVersion` is 3 while the adapter knows only 1 and 2, never cast it to v2 and hope for the best. Return `UNSUPPORTED_SCHEMA_VERSION`, route the record to a reconciliation queue, or fail fast depending on operational strategy.

### Do not turn mappers into a home for business policy

Mappers may convert only **representations proven equivalent**. If “HIDDEN” evolved under authorization rules and is no longer equivalent to PRIVATE, perform a product/domain-approved migration rather than mapping silently as in the example.

That is the spirit of an **anti-corruption layer**: translating external/legacy data into domain language using explicit, testable rules.

## 13. Migration and compatible rollout strategy

When changing a schema or API contract, a mapper alone is not enough. Plan for **multiple versions coexisting simultaneously**.

A common workflow is **expand → migrate → contract**:

1. **Expand:** add new columns or support reading both formats without breaking old consumers.
2. **Deploy compatible readers:** the new version reads both v1 and v2; test against historical data.
3. **Migrate/backfill:** convert v1 data to v2 via verifiable rules and log error counts.
4. **Switch writers:** write the v2 format, using a dual-write phase only if consistency is guaranteed.
5. **Observe:** confirm old consumers no longer rely on the v1 format.
6. **Contract:** drop legacy fields/readers once compatibility criteria are met.

Not every system needs all six steps. Small apps without rolling deployments or legacy data can migrate more simply. Yet for mobile clients, queues, or independently deployed services, overlapping versions are the norm.

### Never change default meanings mid-migration

If v1 used `maxLearners = 0` for unlimited and v2 uses `seatLimit = null`, migration must convert **0 → null** per version—never copy 0 straight into v2 (where 0 is invalid) or default to 50.

### Enum changes are contract changes

Adding an enum value is not always backward/forward-compatible. If a consumer uses an exhaustive switch without a fallback, a new value can crash it. For writes with side effects, an older node encountering an unknown new enum should usually reject cleanly rather than guess.

## 14. Distinguishing unknown fields, unknown enums, and unknown versions

These three cases are not identical:

- **Unknown field**: the client sent key `futureOption`; it could be a typo, an unsupported field, or a mass assignment attempt.
- **Unknown enum**: key `visibility` is known, yet its value `"secret"` is unsupported; handle per status semantics.
- **Unknown version**: a new schema or event version may alter the **meaning of the entire object**, so older parsing rules cannot safely interpret it without verification.

Decision table:

| Received data | Command/Write API | Read-only integration / event |
| --- | --- | --- |
| Unknown field | Reject or ignore per published contract; prefer strict handling on sensitive actions | May ignore harmless extra fields; retain raw if needed |
| Unknown enum | Reject to prevent applying the wrong intent | Represent as UNKNOWN/unrecognized and defer sensitive decisions |
| Unknown version | Reject or route to the matching versioned adapter | Store/quarantine and raise compatibility alert; never guess format |
| Missing required field | Reject | Corrupt data; refuse to construct Entity |
| Missing optional field | Apply defined CREATE/PATCH rules | May use fallback if contract permits |

For sensitive data such as permissions, monetary amounts, payments, or legal states, the **safe default** is usually taking no action when the data's full meaning is not understood.

## 15. Classify errors clearly across boundaries

The HTTP parser should emit protocol-contract errors:

~~~typescript
type InputErrorCode =
  | "INVALID_OBJECT"
  | "UNKNOWN_FIELD"
  | "EMPTY_PATCH"
  | "UNSUPPORTED_VISIBILITY"
  | "INVALID_SEAT_LIMIT"
  | "INVALID_ENROLLMENT_OPEN";
~~~

The Domain Entity should surface invariant errors:

~~~typescript
type DomainErrorCode =
  | "INVALID_VISIBILITY"
  | "INVALID_SEAT_LIMIT";
~~~

The persistence adapter should distinguish stored-data problems from technical errors:

~~~typescript
type PersistenceProblem =
  | { kind: "UNSUPPORTED_SCHEMA_VERSION"; version: number }
  | { kind: "INVALID_PERSISTED_DATA"; recordId: string }
  | { kind: "TRANSIENT_STORAGE_ERROR" };
~~~

The Use Case does not return raw SQL codes or serializer exceptions. Output adapters can map input errors to HTTP 400/422, version conflicts to 409, and corrupt stored data to operational alerts/errors. Never return raw rows, secrets, or stack traces to users.

For observability, record **error kind, version, adapter name, and correlation ID**. Never log raw requests carrying sensitive data just to debug an unrecognized enum. Track unknown enum counts in bounded metrics with controlled cardinality and sampled logs.

## 16. Common mistakes

| Symptom | Consequence | Fix |
| --- | --- | --- |
| `value || default` for booleans, numbers | `false` and `0` are overwritten | Check explicitly; consider `??` when contract fits |
| `value ?? default` when `null` means clear | Fails to execute CLEAR | Use intent-based KEEP/SET/CLEAR |
| Applying CREATE defaults when PATCH omits a field | Overwrites existing user state | Keep absent fields unchanged |
| `body as Dto` | JSON is never validated | Parse from `unknown` at runtime |
| Coercing unknown enum to nearest value | Unintended business mutation | Reject or represent as UNRECOGNIZED |
| Adding a new enum without considering old clients | Old clients crash or misbehave | Versioning/negotiation and consumer tests |
| Migrating `0` via `Number(x) || 50` | Turns unlimited into 50 | Use version-specific mappers with exact rules |
| Ignoring all unknown fields on write APIs | Silent typos, mass assignment risk | Choose strict input or intentional tolerant policy |
| Letting domain import HTTP DTOs | Breaks Dependency Rule | Define domain types inside; map in adapters |
| Casting unvalidated legacy rows into Entities | Entities enter invalid states | Validate/rehydrate/migrate or quarantine |
| Each layer defines its own defaults | Behavior varies by entry point | Single policy source, consistent tests |
| Swallowing incompatible errors and returning success | Data loss, hidden incidents | Return clear errors and monitor/reconcile |

## 17. Testing the parser: matrix of absent, null, false, zero, and enums

Tests should focus on **semantics**, not just field types.

~~~typescript
// tests/parseCourseSettingsPatch.test.ts
import test from "node:test";
import assert from "node:assert/strict";
import {
  parseCourseSettingsPatch,
  InvalidPatchBody
} from "../adapters/http/parseCourseSettingsPatch";

test("omitted visibility and enrollmentOpen map to KEEP", () => {
  const changes = parseCourseSettingsPatch({
    seatLimit: null
  });

  assert.deepEqual(changes, {
    visibility: { kind: "KEEP" },
    seatLimit: { kind: "CLEAR" },
    enrollmentOpen: { kind: "KEEP" }
  });
});

test("false maps to SET false, not KEEP", () => {
  const changes = parseCourseSettingsPatch({
    enrollmentOpen: false
  });

  assert.deepEqual(changes.enrollmentOpen, {
    kind: "SET",
    value: false
  });
  assert.deepEqual(changes.seatLimit, { kind: "KEEP" });
});

test("seatLimit 0 does not become default or CLEAR", () => {
  assert.throws(
    () => parseCourseSettingsPatch({ seatLimit: 0 }),
    (error: unknown) =>
      error instanceof InvalidPatchBody &&
      error.code === "INVALID_SEAT_LIMIT"
  );
});

test("unsupported enum is explicitly rejected", () => {
  assert.throws(
    () => parseCourseSettingsPatch({ visibility: "secret" }),
    (error: unknown) =>
      error instanceof InvalidPatchBody &&
      error.code === "UNSUPPORTED_VISIBILITY"
  );
});

test("null is invalid for visibility", () => {
  assert.throws(
    () => parseCourseSettingsPatch({ visibility: null }),
    InvalidPatchBody
  );
});

test("object with explicit undefined property is not treated as omitted", () => {
  assert.throws(
    () => parseCourseSettingsPatch({ seatLimit: undefined }),
    InvalidPatchBody
  );
});

test("unknown keys and empty patches are rejected", () => {
  assert.throws(
    () => parseCourseSettingsPatch({ secretFlag: true }),
    InvalidPatchBody
  );
  assert.throws(() => parseCourseSettingsPatch({}), InvalidPatchBody);
});
~~~

These tests confirm **request intent is preserved**: `false` is not lost, `null` is not turned into a default, and explicit `undefined` is not silently treated as omitted.

## 18. Testing Domain and Use Case after parsing

### Domain applies KEEP/SET/CLEAR while guarding invariants

~~~typescript
// tests/Course.test.ts
import test from "node:test";
import assert from "node:assert/strict";
import { Course } from "../domain/Course";

test("PATCH leaves KEEP fields untouched", () => {
  const course = new Course(
    "course-42", "owner-1",
    "PUBLIC", 30, true, 10
  );

  course.updateSettings({
    visibility: { kind: "KEEP" },
    seatLimit: { kind: "CLEAR" },
    enrollmentOpen: { kind: "SET", value: false }
  });

  assert.deepEqual(course.snapshot(), {
    courseId: "course-42",
    visibility: "PUBLIC",
    seatLimit: null,
    enrollmentOpen: false
  });
});

test("cannot set seatLimit below enrolled count", () => {
  const course = new Course(
    "course-42", "owner-1",
    "PUBLIC", 30, true, 10
  );

  assert.throws(
    () => course.updateSettings({
      visibility: { kind: "SET", value: "PRIVATE" },
      seatLimit: { kind: "SET", value: 5 },
      enrollmentOpen: { kind: "KEEP" }
    }),
    /INVALID_SEAT_LIMIT/
  );

  // Never partially apply visibility when the overall patch is invalid.
  assert.deepEqual(course.snapshot(), {
    courseId: "course-42",
    visibility: "PUBLIC",
    seatLimit: 30,
    enrollmentOpen: true
  });
});
~~~

### Use Case saves only after verifying permissions and valid state

~~~typescript
// tests/UpdateCourseSettings.test.ts — example focused on orchestration
import test from "node:test";
import assert from "node:assert/strict";
import { Course } from "../domain/Course";
import { UpdateCourseSettings } from "../application/UpdateCourseSettings";

test("non-owner actor never triggers save", async () => {
  const course = new Course(
    "course-42", "owner-1",
    "PRIVATE", null, false, 0
  );

  let saves = 0;
  const useCase = new UpdateCourseSettings({
    load: async () => ({ course, version: 3 }),
    save: async () => {
      saves++;
      return "SAVED";
    }
  });

  const result = await useCase.execute({
    actorId: "attacker",
    courseId: "course-42",
    visibility: { kind: "SET", value: "PUBLIC" },
    seatLimit: { kind: "KEEP" },
    enrollmentOpen: { kind: "KEEP" }
  });

  assert.deepEqual(result, { kind: "REJECTED", reason: "FORBIDDEN" });
  assert.equal(saves, 0);
});

test("version conflict does not report successful update", async () => {
  const course = new Course(
    "course-42", "owner-1",
    "PRIVATE", null, false, 0
  );

  const useCase = new UpdateCourseSettings({
    load: async () => ({ course, version: 3 }),
    save: async () => "VERSION_CONFLICT"
  });

  const result = await useCase.execute({
    actorId: "owner-1",
    courseId: "course-42",
    visibility: { kind: "KEEP" },
    seatLimit: { kind: "SET", value: 20 },
    enrollmentOpen: { kind: "KEEP" }
  });

  assert.deepEqual(result, {
    kind: "REJECTED",
    reason: "VERSION_CONFLICT"
  });
});
~~~

In the conflict test, the in-memory `Course` object may already have mutated before the adapter rejects the save. That does not mean persisted state changed. If an object is shared across requests, manage ownership/Unit of Work or apply edits on a copy; never reuse a failed object as though it committed.

## 19. Contract tests and compatibility testing

Parser and Domain unit tests do not cover **historical data, multiple client versions, or external systems**. For systems with legacy data, add:

| Test | Scenario | Expected verification |
| --- | --- | --- |
| **Legacy row v1** | `maxLearners = 0` | Converted to `seatLimit = null` |
| **Legacy access enum** | `VISIBLE/HIDDEN` | Mapped per confirmed v1 rules |
| **Unsupported version** | `schemaVersion = 3` | Not misparsed as v1/v2 |
| **Invalid stored data** | `seatLimit = -2` | Never constructs an invalid Domain Entity |
| **New enum value** | Old client receives `unlisted` | Clear fallback/contract or appropriate versioning |
| **Unknown provider status** | Provider returns a new value | Not arbitrarily mapped to SUCCEEDED/FAILED |
| **Patch semantics** | Missing, null, false, zero over real HTTP | Mapping preserves exact intent |
| **Concurrency** | Two actors update the same old version | No lost updates |
| **Security** | Body includes `ownerId` or disallowed keys | Never alters Entity ownership |

When using a schema validation library, verify **runtime behavior** rather than assuming TypeScript compilation suffices. Some libraries strip unknown keys by default while others allow passthrough or strict mode; configuration must match the API contract and be locked down by tests.

### Corrupt data needs an operational handling path

In event pipelines or database migrations, provide a dedicated mechanism to capture incompatible records: dead-letter queues, quarantine tables, migration reports, or alerts with correlation IDs. Never silently drop a financial transaction simply because the parser does not recognize a new enum.

## 20. Decision workflow at each boundary

Use this sequence of questions when receiving external data:

1. **What is the source?** HTTP input, message/event, SDK response, database row, or file import?
2. **Which contract version?** Missing versions risk misinterpretation if semantics changed.
3. **Is the field genuinely absent?** Check own properties or use an appropriate parser structure.
4. **If `null`, what does it mean?** CLEAR, reset, unknown, or invalid?
5. **If `0`, `false`, or empty string, is it valid?** Never substitute truthiness for rules.
6. **Are defaults permitted here?** CREATE may use them; PATCH typically keeps current state when absent.
7. **Is the enum recognized?** Unknown commands should be rejected; unknown statuses may need retention/reconciliation.
8. **Are migration rules needed?** Dispatch by version, never guess.
9. **Is data valid enough to build a Domain Model?** Factories/Entities guard invariants.
10. **If writing, could race conditions occur?** Verify transactions, versions, and constraints.
11. **When incompatible, what error is returned and how is it observed?** Never mask errors with defaults.
12. **Do old clients need protection?** Run backward/forward compatibility tests before releasing.

### Code review checklist

- [ ] Adapter input is typed as `unknown` prior to runtime parsing.
- [ ] Explicit rules exist for absent, `null`, `false`, `0`, and `""`.
- [ ] `||` is never used for defaults where `false`/`0` are valid values.
- [ ] `??` is never used where `null` means CLEAR/reset rather than default.
- [ ] CREATE and PATCH explicitly define what absent fields mean.
- [ ] Use Case Input expresses change intent without JSON/HTTP syntax.
- [ ] Domain enforces invariants without importing adapters, frameworks, or application.
- [ ] Unknown enums have distinct strategies for commands, read statuses, and persisted data.
- [ ] Legacy schemas are never converted without knowing version and historical semantics.
- [ ] Unknown fields follow published policy without mass assignment.
- [ ] Tests cover edge values, backward/forward compatibility, and concurrency.
- [ ] Incompatible data can be detected, alerted on, and reprocessed.

## 21. Practice questions

**A.** A course currently has enrollment open. A client sends PATCH `{ "enrollmentOpen": false }`, and the parser evaluates `body.enrollmentOpen || true`. What happens?

**Answer:** The parser produces `true` because `false` is falsy, contradicting the intent to close enrollment. Check field presence explicitly and preserve `false`.

**B.** A course currently has `seatLimit` 30. A client PATCH sends only `{ "visibility": "public" }`. Should `seatLimit` be reset to the default `null`?

**Answer:** No, if the contract states omitted fields in PATCH remain unchanged. `seatLimit` must be `KEEP`.

**C.** Under a contract where `seatLimit: null` means unlimited, should you write `seatLimit ?? 50`?

**Answer:** No. That expression turns `null` into 50. Express `CLEAR` explicitly instead.

**D.** A client sends `visibility: "secret"`, which the system does not recognize. Should it silently fall back to `PRIVATE`?

**Answer:** No, when this is a state-changing command with side effects. Reject with an appropriate error code rather than pretending to understand the intent.

**E.** A payment provider introduces a new status `"under_review"`. The adapter currently knows only pending, succeeded, and failed. What should you do?

*Hint:* Avoid blindly mapping to failed or succeeded. Preserve the unrecognized status, observe it, and defer sensitive transitions until the contract is updated.

**F.** Legacy v1 rows use `maxLearners: 0` for unlimited; schema v2 uses `seatLimit: null`. Should you convert every `0` in every schema to `null`?

**Answer:** No. Convert only under schemas/versions with confirmed v1 semantics. Other schemas may define `0` differently.

**G.** Persisted data holds a `visibility` outside the domain enum. Why not cast `as Visibility` to construct `Course`?

**Answer:** Type casts perform zero runtime validation. That lets Entities hold unsupported domain state; use an approved migration or flag/quarantine incompatible records.

**H.** A non-owner sends PATCH with a new `ownerId` in the body. What is the risk if the controller runs `Object.assign(course, body)`?

**Answer:** Mass assignment can overwrite fields the client is forbidden to edit. Use an allowlist in the parser, enforce authorization in the Use Case, protect invariants in the Entity, and ensure adapters do not alter ownership automatically.

**I.** Two requests concurrently update Course version 8. One saves version 9 while the other still attempts to write against version 8. If the parser validated the payload, is that enough to write safely?

**Answer:** No. Valid input does not prevent lost updates. The repository needs optimistic concurrency or an equivalent mechanism to reject/resolve the conflict.

## 22. Summary

For boundary data, **having the right type does not guarantee having the right meaning**. A Clean Architecture system should clearly separate:

- **Adapters** parse untrusted data, distinguish absent/`null`/`false`/`0`, decode enums, and turn protocol payloads into intent.
- **Use Case Inputs** express `KEEP`/`SET`/`CLEAR` or clear actions without depending on JSON syntax.
- **Domain** owns value validity and Entity invariants; it never holds invalid state just because a mapper “guessed a default.”
- **Persistence adapters** translate schemas by version, enforce transactions/versions, and never force corrupt legacy rows into the domain model.
- **Output adapters** transform results and errors into consumer contracts; never emit new enums that older clients cannot understand without a compatibility plan.
- **Testing and observability** verify edge cases, historical records, and that incompatible-data errors are never silently swallowed.

One design question to ask before any default or conversion is: **“Do we genuinely know what the producer meant by this value, and will this translation preserve meaning across clients, schemas, and versions?”**
