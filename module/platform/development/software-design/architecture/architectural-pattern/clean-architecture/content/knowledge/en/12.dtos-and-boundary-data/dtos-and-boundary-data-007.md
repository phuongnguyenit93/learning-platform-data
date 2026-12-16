# Preventing Sensitive Data Leaks and Stopping Clients from Editing Internal Fields

## 1. Why is data crossing a boundary a security issue?

A learning application may store account data consisting of display name, bio, email, admin role, verification status, organization ID, password hash, and internal support notes. Yet when learners update their profiles, they only need to edit **display name** and **bio**. When the application returns a result, it does not need to send the entire record back either.

Two common bugs appear whenever a system treats client JSON or ORM records as business objects ready for direct use:

1. **Mass assignment/overposting:** a client injects fields absent from the UI—such as `role`, `tenantId`, `emailVerified`, or `internalNotes`—and the backend updates them because it passes the whole request body into the model.
2. **Excessive data exposure:** the backend returns the raw database record in the response; the client receives `passwordHash`, tokens, private email, operational metadata, or another user's data.

In **Clean Architecture**, DTOs (Data Transfer Objects) and boundary data define the **contracts permitted to cross boundaries**, while Entities/Use Cases protect business policy. A solid boundary not only keeps code independent of HTTP, databases, and frameworks per the Dependency Rule, but also shrinks the surface of data exposed for unauthorized reading or modification.

**Learning objectives:**

- Spot channels that leak sensitive data or permit unauthorized updates to internal fields.
- Distinguish **input DTOs, output DTOs, Use Case input/output models, Domain Entities, and ORM records**.
- Design field **allowlists**, runtime validation, identity checks, and server-side authorization.
- Write explicit mappers in controllers/presenters and persistence adapters rather than passing raw data across layers.
- Test non-readable fields, non-editable fields, tenant isolation, and concurrent requests.

## 2. Types of data that must stay separated

| Data type | Purpose | Contract owner | Can it contain internal fields? |
| --- | --- | --- | --- |
| **HTTP input DTO** | Data a client is permitted to submit for a specific operation | Inbound adapter/API contract | Must reject or exclude fields outside the allowlist |
| **Use Case input model** | Normalized business request with trusted identity | Application | Only facts the Use Case genuinely needs |
| **Domain Entity/Value Object** | Business state and invariants | Domain | May hold private business state if truly needed; never serves as a raw response |
| **Persistence record/ORM model** | Storage layout, schema, metadata, and relations | Persistence adapter/database | May contain sensitive and technical columns |
| **Use Case output model** | Application outcome to publish | Application | Only data required for the use-case result |
| **HTTP output DTO** | Data actually published through the API | Presenter/output adapter | Scoped to recipient, permissions, and API contract |

**Crucial point:** declaring DTOs does not automatically create security. If an input DTO is declared in TypeScript while runtime still spreads the whole request body, or an output DTO is used only as a type annotation while the controller returns a raw ORM object, the vulnerability remains.

### 2.1. One account has multiple data projections

| Account record field | Learner self-editing profile | Own-profile response | Authorized staff | Notes |
| --- | --- | --- | --- | --- |
| `displayName` | Yes | Yes | Yes, as needed | Needs length limits and safe display rendering |
| `bio` | Yes | Yes | Policy-dependent | Never assume user text is safe HTML |
| `email` | No in this profile-edit flow | Only in dedicated APIs when needed | Permission-dependent | Email changes usually need a separate verification flow |
| `role` | No | No in public profile DTO | Only via admin use case | Never let requests set `role` arbitrarily |
| `tenantId` | No | Usually unnecessary | Only when business requires | Derive scope from trusted context |
| `emailVerified` | No | API- and permission-dependent | Permission-dependent | Only the verification workflow may change it |
| `passwordHash` / `resetToken` | No | **Never in profile APIs** | No | Even hashed, it remains sensitive |
| `internalNotes` | No | No | Authorized team only | Needs its own access boundary |
| `version` / `updatedAt` | Not freely editable | Selected metadata may be published | Permission-dependent | Used for concurrency control, not arbitrary edits |

**Data minimization:** every endpoint reads, processes, stores, and returns only the fields required for its confirmed goal. This applies equally to responses, logs, audit events, queue payloads, caches, analytics, and data sent to partners.

## 3. Short threat model for the profile-edit problem

Assume the actor is a logged-in learner authorized to edit **their own** profile, who must never escalate privileges, move their profile to another organization, or alter verification status.

| Attacker goal | Common attempt | Boundary that must defend |
| --- | --- | --- |
| Escalate to administrator | Send JSON with `role = ADMIN` | Input schema + Use Case + permission policy |
| Edit someone else's profile | Swap `profileId` in URL | Object-level authorization, not authentication alone |
| Cross organization boundary | Send a different `tenantId` or guess IDs | Trusted tenant scope in Application and DB queries |
| Mark email as verified | Send `emailVerified = true` | Exclude from DTO; handle in a dedicated verification use case |
| Read secrets or internal notes | Call API and inspect response/errors | Output DTO allowlist and mapper |
| Leak details via error handling | Trigger exceptions to expose raw DB rows or stacks | Error presenter and log redaction |
| Cause lost-update overwrites | Send two concurrent PATCHes to one profile | Conditional updates/optimistic concurrency |
| Inject dangerous markup | Submit HTML/script inside `bio` | Policy-based input validation and contextual output encoding on render |

**Important reminder:** clients are untrusted even when the user is logged in. Hiding fields on the frontend, disabling inputs, or omitting admin buttons **is not authorization**. Clients can craft HTTP requests, modify payloads, or call APIs directly.

## 4. Mass assignment/overposting: a write-boundary flaw

### 4.1. Bad example: using the raw request body as update data

~~~ts
// INTENTIONALLY INSECURE example
app.patch("/profiles/:id", async (req, res) => {
  const updated = await prisma.user.update({
    where: { id: req.params.id },
    data: { ...req.body },
  });
  res.json(updated);
});
~~~

A client can send JSON fields that never appeared in the UI:

~~~json
{
  "displayName": "New Learner",
  "bio": "Interested in software architecture",
  "role": "ADMIN",
  "tenantId": "another-tenant",
  "emailVerified": true,
  "internalNotes": "Approved"
}
~~~

If the ORM accepts matching columns, **overposting** turns a profile edit into privilege escalation or metadata tampering. Even if the ORM rejects certain fields, that is merely an accidental schema detail rather than proof the API is secure.

This flawed design also contains **two independent vulnerabilities**:

- It fails to verify whether the caller owns the URL's ID (**Broken Object Level Authorization / IDOR**).
- It returns the full database record in the response, exposing private data (**excessive data exposure**).

### 4.2. TypeScript annotations cannot protect runtime

~~~ts
type UpdateProfileDto = {
  displayName?: string;
  bio?: string | null;
};

// This type does not prove runtime data has only two fields.
const input = req.body as UpdateProfileDto;
await prisma.user.update({
  where: { id: req.params.id },
  data: { ...input },
});
~~~

Casting with **`as`**, interfaces, `Pick`/`Omit`, or TypeScript generics only runs at compile time (and casts can even silence checks). Once JSON is parsed at runtime, it can hold any number of extra keys. Spreading `{ ...input }` still forwards unexpected fields.

**Proper runtime defense:** validate schema, define an allowlist of fields, construct a fresh input object from those fields only, and enforce authorization. Choose **reject unknown fields** or **strip unknown fields** per API contract, ensuring disallowed fields never reach persistence updates. For sensitive operations, rejecting unknown keys catches broken clients or tampering attempts early.

## 5. Inbound boundary: accepting only public changes

In this example, HTTP PATCH permits only two fields:

- **displayName:** non-empty string after whitespace trimming, up to 80 characters per example rule.
- **bio:** string up to 280 characters, or `null` to clear the bio.

`role`, `tenantId`, `passwordHash`, `status`, and `emailVerified` do not appear in the DTO. Each belongs to its own use case and authorization rules if editable at all.

### 5.1. Runtime schema with strict unknown-field rejection

Illustrative example using **Zod** to validate the HTTP payload in the inbound adapter:

~~~ts
// src/adapters/http/update-profile-schema.ts
import { z } from "zod";

export const UpdateProfileBodySchema = z.object({
  displayName: z.string().trim().min(1).max(80).optional(),
  bio: z.string().trim().max(280).nullable().optional(),
})
  .strict()
  .refine((body) => Object.keys(body).length > 0, {
    message: "At least one field must be supplied",
  });

export type UpdateProfileBody = z.infer<
  typeof UpdateProfileBodySchema
>;
~~~

**Design rationale:**

- **strict():** rejects `role`, `tenantId`, `emailVerified`, and any key outside the contract.
- **optional():** supports PATCH; omitted fields mean **no change**.
- **nullable():** `bio` specifically allows `null` to **clear the value**.
- **trim(), min(), max():** format validation at the boundary. Domain continues guarding invariants so other call paths cannot bypass rules.
- **refine():** rejects an empty PATCH if product rules require at least one field per update.

For other APIs, JSON Schema/Ajv or equivalent runtime validators work just as well. The point is **enforcing** the schema before constructing Use Case input rather than using it solely for documentation.

### 5.2. Distinguishing PATCH states: absent, null, and value

| Request | Meaning in the example API |
| --- | --- |
| `{ "displayName": "Linh" }` | Update display name only, keep `bio` unchanged |
| `{ "bio": "Enjoys design" }` | Update `bio` only |
| `{ "bio": null }` | Clear `bio` |
| `{ "bio": "" }` | Set `bio` to empty string (if rules allow) |
| `{ "role": "ADMIN" }` | Rejected as outside DTO |
| `{ "tenantId": "t2" }` | Rejected; tenant cannot be chosen in body |
| `{}` | Rejected because no field is updated |

Never apply careless defaults that erase the difference between **omitted** and **intent to clear**. Writing `bio = req.body.bio || null` turns empty strings into `null` and causes unintended data loss.

### 5.3. Identity and scope must come from a trusted context

A client may send:

~~~json
{
  "actorId": "someone-else",
  "tenantId": "admin-tenant",
  "displayName": "New Account"
}
~~~

The backend **must never** use client-declared `actorId`/`tenantId` as proof of authority. Obtain **subject ID, tenant ID, and permissions** from an authentication context **verified** by middleware or an auth boundary: token signatures, issuer, audience, expiry, sessions, and revocation checks where appropriate.

Even a JWT holding subject/tenant claims is trustworthy only after valid verification; **decoding without verifying** is insufficient. With sessions, consider CSRF, cookies, and session validation at the HTTP boundary.

## 6. Domain model: holding only data needed for profile logic

For the use case of editing **public profile info**, one risk-reduction technique is keeping the Domain model for this task limited to `id`, `tenantId`, `version`, `displayName`, and `bio`. This layer **does not need to know** how `passwordHash` or `internalNotes` are stored.

That does not mean `passwordHash` or `role` never appear anywhere in the system's Domain. They can live in an **Auth/Identity domain** or separate administrative use cases. What matters is that **each boundary receives only the data it owns and needs**.

~~~ts
// src/domain/learner-profile.ts
export type ProfileData = Readonly<{
  id: string;
  tenantId: string;
  version: number;
  displayName: string;
  bio: string | null;
}>;

export type PublicProfilePatch = Readonly<{
  displayName?: string;
  bio?: string | null;
}>;

export class ProfileDomainError extends Error {
  constructor() {
    super("INVALID_PUBLIC_PROFILE");
  }
}

export class LearnerProfile {
  private constructor(private readonly data: ProfileData) {}

  static restore(data: ProfileData): LearnerProfile {
    if (
      typeof data.id !== "string" || !data.id.trim() ||
      typeof data.tenantId !== "string" || !data.tenantId.trim() ||
      !Number.isSafeInteger(data.version) || data.version < 0 ||
      typeof data.displayName !== "string" ||
      !data.displayName.trim() || data.displayName.length > 80 ||
      (data.bio !== null && (
        typeof data.bio !== "string" || data.bio.length > 280
      ))
    ) {
      throw new ProfileDomainError();
    }
    return new LearnerProfile({ ...data });
  }

  changePublicInfo(patch: PublicProfilePatch): LearnerProfile {
    // Domain guards invariants even when invoked outside the HTTP adapter.
    if (
      (patch.displayName !== undefined &&
        typeof patch.displayName !== "string") ||
      (patch.bio !== undefined && patch.bio !== null &&
        typeof patch.bio !== "string")
    ) {
      throw new ProfileDomainError();
    }

    const displayName = patch.displayName === undefined
      ? this.data.displayName
      : patch.displayName.trim();

    const bio = patch.bio === undefined
      ? this.data.bio
      : patch.bio === null
        ? null
        : patch.bio.trim();

    return LearnerProfile.restore({
      ...this.data,
      displayName,
      bio,
    });
  }

  get id(): string { return this.data.id; }
  get tenantId(): string { return this.data.tenantId; }
  get version(): number { return this.data.version; }
  get displayName(): string { return this.data.displayName; }
  get bio(): string | null { return this.data.bio; }
}
~~~

**Separation of responsibilities:** inbound adapter validates request shape; Domain checks profile invariants; Application checks **who** can edit **which profile**; persistence adapter reads/writes matching columns and enforces concurrency.

In practice, align Unicode character counting if product rules count user-perceived graphemes rather than UTF-16 code units. The example uses JavaScript string length; enforce and test the same rule consistently across layers.

## 7. Application Use Case: edit permissions are never decided by DTOs

The Use Case holds authorization at the application boundary, preventing a forgotten check in one controller from leaving repositories exposed. Storage ports are inner-layer abstractions; concrete adapters talk to the database.

### 7.1. Ports and input/output models

~~~ts
// src/application/profile-ports.ts
import type { LearnerProfile, PublicProfilePatch } from "../domain/learner-profile";

export type AuthenticatedActor = Readonly<{
  subjectId: string;
  tenantId: string;
}>;

export type UpdateOwnProfileInput = Readonly<{
  actor: AuthenticatedActor; // From verified auth boundary.
  profileId: string;
  patch: PublicProfilePatch;
}>;

export type UpdateOwnProfileOutput = Readonly<{
  id: string;
  displayName: string;
  bio: string | null;
}>;

export interface LearnerProfileRepository {
  findForTenant(id: string, tenantId: string): Promise<LearnerProfile | null>;

  /**
   * Updates only public profile columns, provided:
   * id, tenantId, and version match expectedVersion.
   * Returns false if not updated due to version/scope mismatch.
   */
  savePublicFields(
    profile: LearnerProfile,
    expectedVersion: number,
  ): Promise<boolean>;
}
~~~

### 7.2. Use Case verifies the exact actor and scope

~~~ts
// src/application/update-own-profile.ts
import type {
  LearnerProfileRepository,
  UpdateOwnProfileInput,
  UpdateOwnProfileOutput,
} from "./profile-ports";

export type ProfileApplicationErrorCode =
  | "FORBIDDEN"
  | "PROFILE_NOT_FOUND"
  | "PROFILE_CONFLICT";

export class ProfileApplicationError extends Error {
  constructor(public readonly code: ProfileApplicationErrorCode) {
    super(code);
  }
}

export class UpdateOwnProfile {
  constructor(private readonly profiles: LearnerProfileRepository) {}

  async execute(
    input: UpdateOwnProfileInput,
  ): Promise<UpdateOwnProfileOutput> {
    // Example rule: learners may only edit profiles matching their own subjectId.
    if (input.actor.subjectId !== input.profileId) {
      throw new ProfileApplicationError("FORBIDDEN");
    }

    // Never read tenantId from request body; queries are tenant-scoped.
    const current = await this.profiles.findForTenant(
      input.profileId,
      input.actor.tenantId,
    );
    if (!current) {
      throw new ProfileApplicationError("PROFILE_NOT_FOUND");
    }

    const changed = current.changePublicInfo(input.patch);
    const saved = await this.profiles.savePublicFields(
      changed,
      current.version,
    );
    if (!saved) {
      throw new ProfileApplicationError("PROFILE_CONFLICT");
    }

    // Output model: explicitly list fields permitted for disclosure.
    return {
      id: changed.id,
      displayName: changed.displayName,
      bio: changed.bio,
    };
  }
}
~~~

The Use Case never accepts `role`, `tenantId`, `ownerId`, or `emailVerified` from user payloads for updates. Authenticated actor details arrive from a trusted source; Application still verifies whether the actor can edit the target object. The repository also applies `tenantId` on both reads and updates, providing defense in depth.

This example enforces **self-edit only**. If support staff must edit on a learner's behalf, create a dedicated use case like `AdminUpdateLearnerProfile` with explicit delegation rules, organization scope, auditing, and field allowlists. Never weaken `UpdateOwnProfile` by accepting a `role` flag from the client.

**Note on errors:** for sensitive resources, an API may return a uniform 404 for both missing and out-of-scope targets to prevent existence enumeration. That is a security/API policy choice in the presentation layer; never leak query details or tenant names in responses.

## 8. Persistence adapter: select specific columns and update only allowed columns

Suppose the database `user` table contains many columns beyond the public profile:

~~~text
user
├─ id, tenantId, displayName, bio, version
├─ email, emailVerified, role
├─ passwordHash, resetTokenHash
└─ internalNotes, securityFlags
~~~

A proper adapter does not `SELECT *` for editing display name and bio. It **projects minimal columns**, builds a pure Domain model, and **explicitly writes** the two permitted columns with optimistic concurrency conditions.

~~~ts
// src/adapters/db/prisma-learner-profile-repository.ts
import type { PrismaClient } from "@prisma/client";
import { LearnerProfile } from "../../domain/learner-profile";
import type { LearnerProfileRepository } from "../../application/profile-ports";

export class PrismaLearnerProfileRepository
  implements LearnerProfileRepository {
  constructor(private readonly db: PrismaClient) {}

  async findForTenant(id: string, tenantId: string) {
    const row = await this.db.user.findFirst({
      where: { id, tenantId },
      select: {
        id: true,
        tenantId: true,
        version: true,
        displayName: true,
        bio: true,
      },
    });
    if (!row) return null;
    return LearnerProfile.restore(row);
  }

  async savePublicFields(
    profile: LearnerProfile,
    expectedVersion: number,
  ): Promise<boolean> {
    const result = await this.db.user.updateMany({
      where: {
        id: profile.id,
        tenantId: profile.tenantId,
        version: expectedVersion,
      },
      data: {
        displayName: profile.displayName,
        bio: profile.bio,
        version: { increment: 1 },
      },
    });
    return result.count === 1;
  }
}
~~~

This example assumes a Prisma `user` schema with matching column types, unique `id`, properly assigned `tenantId` on every row, and initialized `version` on existing records. Different databases or ORM versions vary in API semantics; always verify against the real schema and run integration tests.

**Two layers of defense inside the adapter:**

1. **Read projection:** never selects `passwordHash`, `email`, `role`, or `internalNotes`; therefore the Use Case cannot accidentally serialize fields it never received.
2. **Write allowlist:** updates only `displayName`, `bio`, and system `version`; even if runtime objects hold unexpected fields, the statement ignores them.

To prevent lost updates when two PATCH requests both read version 7, both attempt a conditional update requiring version 7. Only one succeeds and increments version; the second receives `count = 0`, which Application turns into a conflict. The client can re-read the profile and resubmit.

**Never rely on TypeScript `private` or underscore-prefixed field names for data security.** Security comes from runtime projections, authorization checks, and constrained update statements.

## 9. HTTP controller and explicitly mapped output DTO

The inbound HTTP adapter reads identity from middleware-verified auth context, validates the body against a runtime schema, and calls the Use Case. The output adapter builds a small DTO from the fields Application authorized for disclosure.

### 9.1. Returned DTO contains only permitted fields

~~~ts
// src/adapters/http/public-profile-dto.ts
import type { UpdateOwnProfileOutput } from "../../application/profile-ports";

export type PublicProfileDto = Readonly<{
  profileId: string;
  displayName: string;
  bio: string | null;
}>;

export function toPublicProfileDto(
  result: UpdateOwnProfileOutput,
): PublicProfileDto {
  return {
    profileId: result.id,
    displayName: result.displayName,
    bio: result.bio,
  };
}
~~~

No spreading from Entities, database records, or SDK responses. The published field list is **explicit**, easy to review, and straightforward to test.

A DTO for a public profile page can differ from a self-view DTO, and differ completely from an authorized admin DTO. Never share a single `UserDto` across all endpoints and rely on the frontend to hide fields.

### 9.2. Inbound adapter authenticates context and validates payload

~~~ts
// src/adapters/http/update-own-profile-handler.ts
import type { Request, Response, NextFunction } from "express";
import type { UpdateOwnProfile } from "../../application/update-own-profile";
import { UpdateProfileBodySchema } from "./update-profile-schema";
import { toPublicProfileDto } from "./public-profile-dto";

type VerifiedIdentity = Readonly<{
  subjectId: string;
  tenantId: string;
}>;

export function updateOwnProfileHandler(useCase: UpdateOwnProfile) {
  return async (req: Request, res: Response, next: NextFunction) => {
    // Assumes preceding middleware AUTHENTICATED and populated identity.
    const identity = res.locals.identity as VerifiedIdentity | undefined;
    if (!identity) {
      res.status(401).json({ code: "UNAUTHENTICATED" });
      return;
    }

    const parsed = UpdateProfileBodySchema.safeParse(req.body);
    if (!parsed.success) {
      res.status(400).json({ code: "INVALID_INPUT" });
      return;
    }

    try {
      const result = await useCase.execute({
        actor: {
          subjectId: identity.subjectId,
          tenantId: identity.tenantId,
        },
        profileId: req.params.profileId,
        patch: {
          displayName: parsed.data.displayName,
          bio: parsed.data.bio,
        },
      });

      res.status(200).json(toPublicProfileDto(result));
    } catch (error) {
      next(error); // Error middleware maps error codes safely.
    }
  };
}
~~~

**Prerequisite:** route-protecting middleware must genuinely verify tokens/sessions and access permissions rather than copying client-supplied headers into `res.locals`. The TypeScript assertion above **does not replace runtime authentication**. Application still checks subject and tenant so security does not depend solely on one controller.

Example success response:

~~~json
{
  "profileId": "learner-42",
  "displayName": "New Learner",
  "bio": "Interested in Clean Architecture"
}
~~~

The response discloses no `email`, `role`, `passwordHash`, `tenantId`, `securityFlags`, `internalNotes`, or ORM metadata. Omitting restricted fields is enforced by **contract and target audience**, not conditional UI hiding.

### 9.3. Error handling without exposing internal data

Never return raw exception messages, stack traces, table names, SQL statements, or SDK details to clients:

~~~ts
// INTENTIONALLY INSECURE example
catch (error) {
  res.status(500).json({ error });
}
~~~

Instead, an error presenter maps predictable error codes to minimal responses, for example:

| Internal error | Illustrative API outcome | What must not be disclosed |
| --- | --- | --- |
| Invalid payload | `400 INVALID_INPUT` | Raw request containing sensitive fields |
| Unauthenticated | `401 UNAUTHENTICATED` | Token/session internals |
| Not permitted to edit | `403 FORBIDDEN` or `404` per policy | Identity of real owner |
| Profile missing / out of scope | `404 NOT_FOUND` | Tenant name or query details |
| Invalid domain data | `400/422` per API contract | Internal structural details |
| Version conflict | `409 PROFILE_CONFLICT` | Another user's newer record |
| Database/SDK failure | `500/503` generic error code | SQL, connection strings, stacks, secrets |

Technical failures still must be recorded for operations, yet logs must **filter/redact** sensitive fields and capture only what is needed. Avoid logging middleware that dumps full bodies or headers before data policies apply.

## 10. Security boundaries do not end at the HTTP response

### 10.1. Logging, audit trails, tracing, and analytics

Often overlooked leak channels:

- Logging the full **`req.body`** for debugging; payloads may carry emails, tokens, private answers, or misentered secrets.
- Logging full **`Authorization` headers**, cookies, sessions, access tokens, or signed checkout URLs.
- Recording raw ORM objects into tracing spans, error trackers, analytics, or queue messages.
- Storing responses with private data in a shared cache without per-user/permission partitioning.
- Exporting CSVs, reports, or backups generated from queries fetching more columns than needed.

**Safe approach:** audit events record **who, which action, which target, timestamp, outcome, and correlation ID**, without cloning all sensitive before/after payloads. Identifiers or private fields may require encryption/tokenization or strict log access controls per policy. Access tokens and `passwordHash` must never appear in logs for “easier debugging.”

### 10.2. Output encoding vs. input validation

A bio can contain special characters, HTML angle brackets, or script-like strings. **Length limits** and storing as plain strings do not protect HTML rendering.

- At HTTP input, validate structure, length, and business content rules.
- At display time, use **contextual output encoding** or safe framework rendering, avoiding dangerous raw HTML/JS injection APIs.
- If rich text is genuinely allowed, apply an allowlist sanitizer with dedicated safeguards.

Do not try to “sanitize all HTML” inside Domain when Domain does not know whether data will render in HTML, email, or plain text. Each presentation boundary protects its own output context.

### 10.3. Object-level and field-level authorization

**Authentication** answers “who is calling”; **authorization** answers “what are they allowed to do to this resource.” Neither replaces the other.

In a multi-tenant system:

1. Auth boundary verifies subject and tenant scope.
2. Application verifies the actor may edit `profileId` per policy.
3. Repository reads and updates conditioned on **`id + tenantId`**, not `id` alone.
4. Input schema allows only fields belonging to **UpdateOwnProfile**.
5. Output DTO publishes only fields the recipient is permitted to see.

An admin API may legitimately update `role`, yet that capability belongs in a **dedicated admin use case** with role checks, hierarchy validation, tenant scope, and auditing. Accepting an `isAdmin` flag from the client never secures an operation.

### 10.4. Never auto-serialize Domain/ORM objects

Even after passing through a Use Case, code like this remains dangerous:

~~~ts
// INTENTIONALLY INSECURE example
const account = await repository.findById(id);
res.json(account); // Can expose internal fields on the object.
~~~

Class serializers, `@Exclude` decorators, or TypeScript `private` fields can help, yet **never rely on them as the sole defense**. When schemas or serializers change, new fields can appear unexpectedly. An explicit **output DTO allowlist** and tests asserting prohibited fields are far more reliable.

## 11. Concurrency, partial updates, and schema evolution

### 11.1. Distinguishing edit permissions from consistency

A request containing only `displayName` and `bio` **can still** overwrite another user's edits if two requests read the same stale version and overwrite the whole profile. That is why the example uses **optimistic concurrency** with `version`:

~~~text
Request A reads version = 7
Request B reads version = 7

A UPDATE ... WHERE id = X AND tenantId = T AND version = 7
  -> count = 1; version becomes 8

B UPDATE ... WHERE id = X AND tenantId = T AND version = 7
  -> count = 0; Application returns PROFILE_CONFLICT
~~~

For APIs that must also detect changes occurring **before** the client submits PATCH (not only between the server's read and write), issue an **ETag/`If-Match`** or server-generated revision token. Clients may **submit a precondition**, never mutate the database's `version` column directly.

### 11.2. JSON Patch and nested object updates

Some APIs allow clients to send operation lists such as “replace `/role`” or “set `/settings/admin`.” When using JSON Patch, dynamic update paths, or deep merges, blocking `role` at the top level is **insufficient**. You must:

- Allowlist **exact paths**, including nested properties.
- Validate the data type of the **resulting value after patching**.
- Forbid modifying system-owned properties via any alias or nested path.
- Avoid unchecked merges into objects containing prototypes, metadata, or ORM relations.

When editing only two public fields, an explicit two-field DTO is far safer and clearer than a generic patch engine.

### 11.3. Adding a DB column does not automatically add an API field

Suppose the database adds `scholarshipTier`, `riskFlag`, or `accountLockedAt`. New columns **must never appear automatically** in responses or become client-editable simply because the ORM model gained new properties. Require an explicit review covering:

1. Do the goal and actor actually require the new field?
2. Who may view it, who may edit it, and which source is authoritative?
3. Are there audit, encryption, retention, or privacy requirements?
4. Must input/output DTOs, ports, mappers, tests, and API docs be updated?

Separating DTOs from storage schemas lets database technology and tables evolve without unintentionally expanding client privileges.

## 12. Security testing at the boundaries

### 12.1. Contract tests for the input DTO

Test both valid payloads and payloads injecting internal fields:

~~~ts
// Vitest example: test runtime schema directly
import { describe, it, expect } from "vitest";
import { UpdateProfileBodySchema } from
  "../src/adapters/http/update-profile-schema";

describe("UpdateProfileBodySchema", () => {
  it("accepts only profile-editing fields", () => {
    const parsed = UpdateProfileBodySchema.safeParse({
      displayName: " New Learner ",
      bio: null,
    });
    expect(parsed.success).toBe(true);
    if (parsed.success) {
      expect(parsed.data.displayName).toBe("New Learner");
    }
  });

  it("rejects role, tenantId, and unknown fields", () => {
    for (const payload of [
      { displayName: "Linh", role: "ADMIN" },
      { bio: null, tenantId: "other-tenant" },
      { emailVerified: true },
      { internalNotes: "approved" },
    ]) {
      expect(UpdateProfileBodySchema.safeParse(payload).success)
        .toBe(false);
    }
  });

  it("distinguishes omitted field from clearing bio", () => {
    const unchanged = UpdateProfileBodySchema.parse({
      displayName: "Linh",
    });
    expect(unchanged.bio).toBeUndefined();

    const cleared = UpdateProfileBodySchema.parse({
      bio: null,
    });
    expect(cleared.bio).toBeNull();
  });
});
~~~

### 12.2. Use Case unit tests: never edit someone else's profile

~~~ts
import { it, expect } from "vitest";
import { LearnerProfile } from "../src/domain/learner-profile";
import { UpdateOwnProfile } from "../src/application/update-own-profile";

it("does not read or write if subject differs from profileId", async () => {
  let reads = 0;
  let writes = 0;
  const useCase = new UpdateOwnProfile({
    findForTenant: async () => {
      reads += 1;
      return null;
    },
    savePublicFields: async () => {
      writes += 1;
      return true;
    },
  });

  await expect(useCase.execute({
    actor: { subjectId: "learner-1", tenantId: "school-1" },
    profileId: "learner-2",
    patch: { displayName: "Other" },
  })).rejects.toThrow("FORBIDDEN");

  expect(reads).toBe(0);
  expect(writes).toBe(0);
});

it("passes only public fields to the save port", async () => {
  const saves: Array<{ tenantId: string; version: number }> = [];
  const original = LearnerProfile.restore({
    id: "learner-1",
    tenantId: "school-1",
    version: 3,
    displayName: "Initial",
    bio: "Old bio",
  });
  const useCase = new UpdateOwnProfile({
    findForTenant: async () => original,
    savePublicFields: async (value, version) => {
      saves.push({ tenantId: value.tenantId, version });
      return true;
    },
  });

  const result = await useCase.execute({
    actor: { subjectId: "learner-1", tenantId: "school-1" },
    profileId: "learner-1",
    patch: { displayName: "New Name", bio: null },
  });

  expect(result).toEqual({
    id: "learner-1",
    displayName: "New Name",
    bio: null,
  });
  expect(saves).toEqual([{ tenantId: "school-1", version: 3 }]);
});
~~~

These unit tests verify **application policy**: no editing another user's profile, no switching tenant during save, and output contains only public fields. Since the repository is fake, these tests **do not yet prove** that real SQL queries and tenant scoping execute accurately.

### 12.3. Testing output DTOs do not leak forbidden fields

~~~ts
import { it, expect } from "vitest";
import { toPublicProfileDto } from
  "../src/adapters/http/public-profile-dto";

it("does not expose secrets or administrative fields", () => {
  const dto = toPublicProfileDto({
    id: "learner-1",
    displayName: "Learner",
    bio: null,
  });

  expect(Object.keys(dto).sort()).toEqual([
    "bio", "displayName", "profileId",
  ]);
  expect(dto).not.toHaveProperty("role");
  expect(dto).not.toHaveProperty("passwordHash");
  expect(dto).not.toHaveProperty("internalNotes");
  expect(dto).not.toHaveProperty("tenantId");
});
~~~

**Testing the exact key list** is more protective than asserting against only one or two known sensitive fields, because when new columns are added to the domain or ORM, the response must still strictly match the published contract.

### 12.4. Necessary integration tests for adapters and APIs

Scenarios to run against a real database and API test client in a controlled environment:

| Scenario | Expectation |
| --- | --- |
| Client sends `role = ADMIN` alongside display name | 400 or stripped per contract; `role` unchanged |
| Client sends another organization's `tenantId` | Cannot move record to another tenant |
| Learner A PATCHes Learner B's ID | Rejected, zero data modified |
| Actor has matching ID yet token belongs to another tenant | Cannot read/write out-of-scope record |
| Client sends `passwordHash`, `emailVerified`, or `internalNotes` | None of these fields are written |
| Valid display name update | Only `displayName`/`bio` and system metadata change |
| Two requests with same version | One succeeds, one receives conflict |
| API returns response after update | No `role`, `email`, `passwordHash`, `internalNotes`, `tenantId` |
| ORM throws exception | Generic response; zero SQL, stack, or connection string |
| Client attempts nested/dynamic patch path | Internal fields cannot be altered via alternate paths |

When testing logging and error reporting, use **synthetic test data** with markers to confirm tokens, cookies, private fields, and sensitive request bodies never enter logs unexpectedly. Never place real passwords or secrets in tests.

## 13. Common design mistakes and how to avoid them

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Hiding role-edit buttons on frontend and treating that as sufficient | API still accepts crafted payloads | Runtime allowlist + server-side authorization |
| Defining an input DTO interface yet spreading `req.body` | TypeScript does not strip fields at runtime | Parse at runtime and build fresh objects from allowed fields |
| Returning raw ORM rows or Entities | Internal fields leak when schemas change | Output DTO allowlist and projection |
| Using one DTO for public, self, and admin views | Hard to enforce per-actor data visibility | Separate DTOs per use case/audience |
| Reading `tenantId`/`actorId` from JSON | Client can spoof scope | Server-side auth and tenant-scoped lookups |
| Checking only that the user is logged in | Users can still modify others' objects | Check authorization on both object and action |
| Updating arbitrary fields with a generic patch | Can alter nested fields and metadata | Allowlist explicit paths/fields only |
| Ignoring concurrency | Last write silently overwrites earlier changes | Version/ETag and conditional updates |
| Logging full requests/responses | Leaks tokens and private information | Minimal logging, redaction, and log access controls |
| Treating encryption as a substitute for authorization | Decrypted data can still leak in output | Encryption and authorization are distinct defensive layers |

## 14. Checklist for reviewing a data boundary

Before shipping a new endpoint, verify:

- [ ] Business goal, actor, recipient audience, and permission level are explicitly documented.
- [ ] Input DTO lists only client-editable fields; validation **runs at runtime**.
- [ ] No spreading, deep merging, or dynamic assignment of client data into ORM/Domain Entities.
- [ ] Subject, tenant, and permissions come from an **authenticated** session/token, never self-declared JSON.
- [ ] Use Case checks authorization on **object and action**, not merely login status.
- [ ] Repository enforces tenant scope on both reads and updates.
- [ ] Domain enforces invariants; Application enforces orchestration permissions; adapters enforce mapping/side effects.
- [ ] Persistence queries use minimal projections; update statements use allowlists.
- [ ] Output DTO includes only fields the recipient needs and is authorized to view; raw ORM rows are never serialized.
- [ ] HTTP errors never expose SQL, stacks, internal paths, raw objects, or secrets.
- [ ] Logs, audits, queues, and analytics carry no sensitive payloads beyond necessity.
- [ ] PATCH distinguishes absent fields, `null`, and values; concurrency/ETags are addressed.
- [ ] Tests verify rejection of `role`/`tenantId`/secrets and assert exact output field lists.
- [ ] Integration tests cover BOLA/IDOR, cross-tenant access, and concurrent updates.

## 15. Practice exercise

An existing system exposes `PATCH /profiles/:id` using an update statement built directly from the request body and returns the raw ORM object. The `user` table has columns `displayName`, `bio`, `email`, `role`, `tenantId`, `passwordHash`, `emailVerified`, `internalNotes`, and `version`.

**Tasks:**

1. Identify **mass assignment**, **excessive data exposure**, and **Broken Object Level Authorization** risks.
2. Design an input DTO allowing edits only to `displayName` and `bio`; specify how PATCH absence and `null` differ.
3. Write runtime validation rejecting `role`, `tenantId`, `passwordHash`, and uncontracted fields.
4. Write the `UpdateOwnProfile` Use Case taking the actor from authenticated context and verifying ownership and tenant scope.
5. Write a persistence adapter that `SELECT`s only required columns and `UPDATE`s only `displayName`/`bio`/`version` under optimistic concurrency.
6. Design an output DTO for public profiles and a separate DTO for authorized administrators; explain why reusing one “complete” DTO is unsafe.
7. Design tests proving clients cannot escalate `role`, change `tenantId`, verify `email`, or read `internalNotes`.
8. List data that must be excluded from access logs, tracing, error reporting, and queues.
9. Suppose an email-change workflow with verification is required later: propose a separate Use Case and DTO instead of opening `email` on the existing profile-edit operation.

**Self-assessment hint:** A sound design never relies on frontend hiding for permissions, never relies on type casts to filter JSON, never returns raw ORM objects, and never assumes any authenticated request may edit any ID. Storage schema changes must never automatically change which fields an API allows reading or writing.

## 16. Summary

At Clean Architecture's data boundaries, **inputs are an authorized allowlist of fields**, never an arbitrary mirror of client JSON; **outputs are an authorized list of disclosable fields**, never raw database records. Input DTOs, Use Case inputs/outputs, and output DTOs each fulfill distinct responsibilities; mappers carry data across boundaries intentionally.

To prevent sensitive data leaks and block clients from altering internal fields, combine **runtime schema validation, allowlists, authentication, object-level authorization, tenant scoping, Domain invariants, explicit persistence updates, output projections, safe logging, and security tests**. The Dependency Rule keeps Use Cases and Domain independent of frameworks and ORMs, while adapter controls guard every point where data enters or leaves the system.
