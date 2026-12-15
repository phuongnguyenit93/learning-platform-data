# Policy Unit Testing: Unit Testing Authorization Rules

## 1. Goals of Policy Unit Testing

In the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, access decisions are based on **subject, action, resource, and context**. An application may successfully authenticate a token or session, yet still must deny an operation if the subject lacks sufficient permissions. Policies may combine **RBAC**, **ABAC**, object-level permissions, tenant boundaries, and business conditions.

**Policy unit testing** directly tests the **authorization decision logic** against a controlled set of inputs. It verifies that the policy returns the correct `ALLOW`, `DENY`, or error state when roles, attributes, ownership, tenant, action, resource state, and context change. Unit tests typically run fast, are repeatable, and do not depend on a server, HTTP, database, or real Identity Provider.

For example, a user with the `viewer` role can read an `INTERNAL` document belonging to their tenant, but **must not** read a `RESTRICTED` document without meeting the required MFA level. If a developer accidentally changes `&&` to `||`, a single happy-path test might miss the bug. Counterexample test cases are needed to prove that each condition is mandatory.

The goal of this lesson is to design a unit test suite capable of **detecting incorrect permission changes**, rather than merely executing code branches. The following sections build a sample policy, design a decision matrix, write automated tests, and discuss the boundary between unit testing and integration testing.

## 2. Testing at the Right Layer: Authentication, Policy, and Enforcement

Each stage in authorization processing has distinct responsibilities:

```mermaid
flowchart LR
  A[Credential / session] --> B[Authentication]
  B --> C[Trusted subject]
  C --> D[Policy Decision Point: evaluate]
  E[Action + resource + context] --> D
  D -->|ALLOW / DENY / ERROR| F[Policy Enforcement Point]
  F --> G[API / service / repository]
  D -.-> H[Unit tests for policy logic]
  F -.-> I[Integration tests for enforcement]
```

| Layer | Question to Verify | Appropriate Testing |
|---|---|---|
| Authentication | Is the token/session valid and the identity trustworthy? | Dedicated validator unit tests and authentication flow integration tests. |
| **Policy Decision Point (PDP)** | Given this `subject`, `action`, `resource`, and `context`, does the decision match the specification? | **Policy unit tests** with deterministic inputs, without needing HTTP/DB. |
| Policy Enforcement Point (PEP) | Do `DENY` and `ERROR` actually block the operation? | Adapter unit tests or middleware/service integration tests. |
| Repository / data access | Can data be leaked if a client alters an ID or tenant? | Integration/security tests against real data or a test database. |
| Audit and cache | Are the policy version and invalidation recorded properly when permissions change? | Integration tests for events/cache/collector and stale-data scenarios. |

**Important limitation:** a policy unit test returning `DENY` correctly **does not prove** that the endpoint called the policy or that the repository filtered by tenant. These are two different classes of bugs. Nevertheless, unit tests remain the first line of defense to prevent authorization logic regressions when modifying RBAC/ABAC rules.

## 3. Start from Behavior Specifications, Not Existing Functions

Before writing `expect(...)`, translate business requirements into **independently verifiable rules**.

Suppose a document system has the policy `documents.read@v3`:

1. Evaluate only authenticated subjects whose tenant and permissions have been verified by the server.
2. Allow only the `document:read` action on resources of type `document` with status `ACTIVE`.
3. `subject.tenantId` must equal `resource.tenantId`.
4. The subject must be active and be either the **owner or hold the `viewer` role in the current tenant**.
5. If the document has classification `RESTRICTED`, the subject must have `mfaLevel >= 2`.
6. If no valid allow rule matches, default to `DENY`. If required data is missing or the policy engine errors, return `ERROR` so the PEP **fails closed**; never grant access by default.

Rule 4 is an `OR` branch, whereas the tenant, status, and MFA conditions are mandatory `AND` branches. Do not test using the exact same expression string used in the implementation: if the implementation formula is wrong, expectations derived from that same formula will also be wrong.

### Independent Decision Table

| Case | Subject | Action | Resource/context | Expected |
|---|---|---|---|---|
| D1 | `viewer`, tenant A, active | `document:read` | Tenant A document, `ACTIVE`, `INTERNAL` | `ALLOW` |
| D2 | `owner`, without `viewer`, tenant A | `document:read` | User's own document, A, `ACTIVE` | `ALLOW` |
| D3 | `viewer`, tenant A | `document:read` | Tenant B document | `DENY: TENANT_MISMATCH` |
| D4 | Not owner, no `viewer` role | `document:read` | Tenant A document, `ACTIVE` | `DENY: PERMISSION_MISSING` |
| D5 | `viewer`, tenant A, MFA level 1 | `document:read` | `RESTRICTED` document | `DENY: MFA_REQUIRED` |
| D6 | `viewer`, tenant A, MFA level 2 | `document:read` | `RESTRICTED` document | `ALLOW` |
| D7 | `owner`, tenant A | `document:delete` | Tenant A document, `ACTIVE` | `DENY: ACTION_NOT_ALLOWED` |
| D8 | `viewer`, tenant A | `document:read` | `ARCHIVED` document | `DENY: RESOURCE_INACTIVE` |
| D9 | Suspended/locked subject | `document:read` | Valid tenant A document | `DENY: SUBJECT_INACTIVE` |
| D10 | Unable to retrieve trusted roles/entitlements | `document:read` | Valid tenant A document | `ERROR: ENTITLEMENT_UNAVAILABLE` |
| D11 | Resource metadata unavailable | `document:read` | `resource = null` | `ERROR: RESOURCE_METADATA_UNAVAILABLE` per example contract |

**Note:** `resource = null` may be mapped by a real application to `404` without invoking the PDP, rather than returning `ERROR`. Here, `ERROR` is simply the **contract of the example evaluation function** when required inputs are unavailable. Define and test against the actual contract; do not force a single result code across all systems.

## 4. Define Inputs and Outputs for Pure Testing

A PDP is easy to test when the `evaluate` function behaves like a **pure function**: given the same inputs and the same policy version, it produces the same output without calling the system clock, DB, network, or cache during evaluation. Role/group, resource, and context data are prepared by resolvers from trusted sources beforehand.

The illustration below uses TypeScript; the `reasonCode` values are conventions of this lesson, not fixed codes across all policy engines.

```ts
// document-read-policy.ts
export type Subject = {
  id: string;
  tenantId: string;
  roles: readonly string[];
  active: boolean;
  mfaLevel: number;
};

export type DocumentResource = {
  id: string;
  type: "document";
  tenantId: string;
  ownerId: string;
  status: "ACTIVE" | "ARCHIVED";
  classification: "INTERNAL" | "RESTRICTED";
};

export type EvaluationInput = {
  subject: Subject | null;
  action: string;
  resource: DocumentResource | null;
  entitlementsKnown: boolean;
};

export type Decision = {
  effect: "ALLOW" | "DENY" | "ERROR";
  reasonCode: string;
  policyId: "documents.read";
  policyVersion: "v3";
};

function decision(
  effect: Decision["effect"],
  reasonCode: string
): Decision {
  return {
    effect,
    reasonCode,
    policyId: "documents.read",
    policyVersion: "v3"
  };
}

export function evaluateDocumentRead(input: EvaluationInput): Decision {
  if (!input.subject) return decision("ERROR", "SUBJECT_UNAVAILABLE");
  if (!input.resource) return decision("ERROR", "RESOURCE_METADATA_UNAVAILABLE");
  if (!input.entitlementsKnown) {
    return decision("ERROR", "ENTITLEMENT_UNAVAILABLE");
  }

  const { subject, action, resource } = input;
  if (action !== "document:read") return decision("DENY", "ACTION_NOT_ALLOWED");
  if (!subject.active) return decision("DENY", "SUBJECT_INACTIVE");
  if (resource.status !== "ACTIVE") return decision("DENY", "RESOURCE_INACTIVE");
  if (subject.tenantId !== resource.tenantId) {
    return decision("DENY", "TENANT_MISMATCH");
  }

  const isOwner = subject.id === resource.ownerId;
  const isViewer = subject.roles.includes("viewer");
  if (!isOwner && !isViewer) return decision("DENY", "PERMISSION_MISSING");

  if (resource.classification === "RESTRICTED" && subject.mfaLevel < 2) {
    return decision("DENY", "MFA_REQUIRED");
  }

  return decision("ALLOW", "POLICY_SATISFIED");
}
```

This is a **minimal policy for learning how to write tests**. In production, you must validate inputs at runtime (types, tenant, ID, `mfaLevel`, classification), verify entitlements against the corresponding tenant, control data versions, and handle resolver errors. A well-typed TypeScript `Subject` **does not guarantee** that an untrusted JSON object at runtime is actually valid. Policies for service accounts, break-glass admins, delegated access, or ACL permissions may require different rules.

The advantage of this design is that tests do not need to mock token validators, HTTP responses, or databases. When unit tests use pure inputs, any discrepancy directly reflects either the authorization logic or the test specification.

## 5. Writing Unit Tests with Vitest: Verifying Both ALLOW and DENY

The code below demonstrates organizing tests according to the established matrix. Fixture objects are created fresh for each test case to avoid accidentally mutating data across tests.

```ts
// document-read-policy.test.ts
import { describe, it, expect } from "vitest";
import { evaluateDocumentRead } from "./document-read-policy";
import type { EvaluationInput } from "./document-read-policy";

function validInput(): EvaluationInput {
  return {
    subject: {
      id: "user-1",
      tenantId: "tenant-A",
      roles: ["viewer"],
      active: true,
      mfaLevel: 2
    },
    action: "document:read",
    resource: {
      id: "doc-42",
      type: "document",
      tenantId: "tenant-A",
      ownerId: "user-2", // viewer can read even without being the owner
      status: "ACTIVE",
      classification: "INTERNAL"
    },
    entitlementsKnown: true
  };
}

describe("documents.read@v3", () => {
  it("allows viewer in the same tenant to read INTERNAL document", () => {
    const result = evaluateDocumentRead(validInput());
    expect(result).toMatchObject({
      effect: "ALLOW",
      reasonCode: "POLICY_SATISFIED",
      policyVersion: "v3"
    });
  });

  it("allows owner to read even without viewer role", () => {
    const input = validInput();
    input.subject!.roles = [];
    input.resource!.ownerId = "user-1";
    expect(evaluateDocumentRead(input).effect).toBe("ALLOW");
  });

  it("denies cross-tenant access even for viewer", () => {
    const input = validInput();
    input.resource!.tenantId = "tenant-B";
    expect(evaluateDocumentRead(input)).toMatchObject({
      effect: "DENY", reasonCode: "TENANT_MISMATCH"
    });
  });

  it("denies when neither owner nor role holder", () => {
    const input = validInput();
    input.subject!.roles = [];
    expect(evaluateDocumentRead(input)).toMatchObject({
      effect: "DENY", reasonCode: "PERMISSION_MISSING"
    });
  });

  it("RESTRICTED requires MFA level 2, even for owner", () => {
    const input = validInput();
    input.resource!.classification = "RESTRICTED";
    input.resource!.ownerId = "user-1";
    input.subject!.mfaLevel = 1;
    expect(evaluateDocumentRead(input)).toMatchObject({
      effect: "DENY", reasonCode: "MFA_REQUIRED"
    });
    input.subject!.mfaLevel = 2;
    expect(evaluateDocumentRead(input).effect).toBe("ALLOW");
  });

  it.each(["document:delete", "document:update", "report:export"])(
    "denies action %s under the read policy",
    action => {
      const input = validInput();
      input.action = action;
      expect(evaluateDocumentRead(input).reasonCode).toBe("ACTION_NOT_ALLOWED");
    }
  );

  it("denies ARCHIVED document", () => {
    const input = validInput();
    input.resource!.status = "ARCHIVED";
    expect(evaluateDocumentRead(input).effect).toBe("DENY");
  });

  it("denies inactive subject", () => {
    const input = validInput();
    input.subject!.active = false;
    expect(evaluateDocumentRead(input).reasonCode).toBe("SUBJECT_INACTIVE");
  });

  it("returns ERROR when entitlements are unknown, without granting access", () => {
    const input = validInput();
    input.entitlementsKnown = false;
    expect(evaluateDocumentRead(input)).toMatchObject({
      effect: "ERROR", reasonCode: "ENTITLEMENT_UNAVAILABLE"
    });
  });

  it("returns ERROR if required metadata is unavailable", () => {
    const input = validInput();
    input.resource = null;
    expect(evaluateDocumentRead(input).effect).toBe("ERROR");
  });
});
```

**Notes when reading the code:** `roles` in the type is declared as `readonly string[]`, so tests replace **the entire array** (`roles = []`) rather than mutating elements on an immutable array. The `!` operator in tests tells TypeScript that the fixture definitely contains `subject`/`resource`; in production, you must check values before using them.

It is not necessary to assert every field of the decision object in every test. Verify **behavior and key reason codes** to avoid coupling tests too tightly to implementation details, while still validating `policyVersion`/`policyId` when they are part of the audit or cache contract.

## 6. Categorizing Test Cases to Avoid Missing Conditions

A solid test suite usually has multiple independent categories of test cases rather than one long test covering every state:

| Category | How to Construct Cases | Defects It Can Catch |
|---|---|---|
| **Positive path** | Valid owner, valid viewer, MFA meeting threshold | Overly restrictive policy denying legitimate operations. |
| **Negative path** | Missing role, different tenant, wrong action, locked resource | Overly permissive policy or forgotten mandatory conditions. |
| **Boundary values** | MFA `1` and `2`, empty roles, different object owner | Incorrect `>`/`>=` comparison, `OR`/`AND` logic mistakes. |
| **Cross-tenant** | User in tenant A, resource in B; role only exists in another tenant | BOLA/IDOR or mis-scoped role reuse. |
| **Missing/unknown** | Unreadable entitlements, missing metadata, policy error | Granting access by default when data is uncertain. |
| **Policy composition** | Explicit `DENY` and `ALLOW` rules matching simultaneously | Wrong rule-combining algorithm or bypassed deny-overrides. |
| **Change regression** | Old/new policy evaluated on the same independent test set | Unintended permission expansion during policy updates. |

### 6.1. One Change, One Expectation

When testing `TENANT_MISMATCH`, keep all other conditions valid and change only the resource tenant. If you simultaneously remove the role and change the action, a `DENY` result could be caused by any reason: the test does not prove that the tenant check actually exists. Similarly, when testing MFA, the subject must be valid with respect to role/owner, status, and tenant.

This technique resembles equivalence partitioning and boundary value testing, but requires paying attention to **condition combinations** because another `ALLOW` branch can mask a bug.

### 6.2. Object-Level Permissions

A `viewer` role might grant read access to a set of documents, while another policy allows access only when the subject is the owner or has an object share. Create fixtures for **two resources of the same type with different owners/ACLs** while keeping the subject and action unchanged. If the results are identical when they should differ, that indicates a missing object-level check.

Do not take `ownerId` or `tenantId` from the request body to construct "matching" fixtures for both the policy and expected results. In a real environment, metadata must come from a trusted repository/authorization resolver; policy unit tests assume the resolver works correctly, while integration tests verify the wiring between components.

### 6.3. Missing Data and Error States

Distinguish three situations:

- **Known condition is not met** → `DENY` with a clear reason code.
- **No matching allow rule** → `DENY` via default deny.
- **Undeterminable due to data/evaluation error** → `ERROR` or `INDETERMINATE` per contract; PEP blocks access and logs technical errors separately.

Do not write tests expecting `ALLOW` when role lookup times out and the service must **fail closed**. Nor should you lump system errors into `ROLE_MISSING` if auditing needs to distinguish permission denials from entitlement lookup failures.

## 7. Testing Multi-Rule Policies and Precedence

When a policy contains multiple rules, verifying each matcher individually is not enough. You must test the **decision-combining algorithm**: deny-overrides, permit-overrides, first-applicable, or custom mechanisms depending on the policy language. Do not assume all engines behave identically.

Suppose the document system specifies that **account suspension (explicit deny) always takes precedence over owner permissions**. We need a test case:

```text
Rule A: ALLOW if subject is the owner of the document
Rule B: DENY if subject is suspended
Combining algorithm: DENY_OVERRIDES

subject = owner AND suspended
expected final decision = DENY
```

If unit tests check only individual rules, both A and B pass, yet the aggregator might still erroneously pick `ALLOW`. Tests must invoke the **combining entrypoint** with both rules applicable and assert `DENY` per business requirements. A rule returning `NOT_APPLICABLE` must not be misinterpreted as `ALLOW`; parse/lookup errors must have clear semantics.

**Specifications must be consistent:** if the system states that an explicit deny applies only to specific actions/resources, tests must cover that exact scope. "Deny always wins" is an example policy here, not an automatic rule across every policy engine.

## 8. Table-Driven, Property-Based, and Mutation Testing

### Table-Driven Tests

When a policy has dozens of cases, table-driven tests make coverage easy to verify. Keep **expectations** defined by the policy designer separate from the function under test:

```ts
import { it, expect } from "vitest";
import { evaluateDocumentRead } from "./document-read-policy";

const cases = [
  { name: "valid viewer", role: "viewer", sameTenant: true, expected: "ALLOW" },
  { name: "missing role", role: "none", sameTenant: true, expected: "DENY" },
  { name: "different tenant", role: "viewer", sameTenant: false, expected: "DENY" }
] as const;

it.each(cases)("$name", ({ role, sameTenant, expected }) => {
  const result = evaluateDocumentRead({
    subject: {
      id: "user-a",
      tenantId: "tenant-A",
      roles: role === "viewer" ? ["viewer"] : [],
      active: true,
      mfaLevel: 2
    },
    action: "document:read",
    resource: {
      id: "doc-b",
      type: "document",
      tenantId: sameTenant ? "tenant-A" : "tenant-B",
      ownerId: "user-b",
      status: "ACTIVE",
      classification: "INTERNAL"
    },
    entitlementsKnown: true
  });
  expect(result.effect).toBe(expected);
});
```

### Property-Based Tests

Beyond fixed examples, tools like `fast-check` can generate many valid inputs to verify **security invariants**: when a resource belongs to another tenant, regardless of what roles the user holds, the decision must never be `ALLOW`; when the action is not `document:read`, the decision must never be `ALLOW`. Do not generate the entire expected result by copying expressions from `evaluate`, as both would then share the same bug.

Invariant examples in pseudocode:

```text
for each valid subject, valid resource, allowed role combination:
    resource.tenantId := anIdentifierDifferentFrom(subject.tenantId)
    assert evaluate(subject, "document:read", resource).effect != ALLOW

for each valid subject and resource:
    action := a valid action other than "document:read"
    assert evaluate(subject, action, resource).effect != ALLOW
```

### Mutation Testing

Mutation testing intentionally introduces small logic changes such as turning `&&` into `||`, `>= 2` into `> 2`, removing the tenant check, or deleting the default deny. If tests remain green, the suite lacks detection capability for a faulty variant. This is a useful tool when policies are complex or govern sensitive permissions, though meaningful mutations must be chosen and equivalent mutations that do not alter behavior must be evaluated.

## 9. Fixing Time, Context, and Versions for Repeatable Tests

ABAC conditions frequently depend on time (`businessHours`, `sessionAge`), MFA level, IP, region, or device posture. If a policy calls `Date.now()` or queries the network internally, unit tests easily become flaky. Instead, pass `now`, `mfaVerifiedAt`, `sessionAssuranceLevel`, or verified attributes into `context`.

```ts
type Context = {
  nowEpochMs: number;
  mfaVerifiedAtEpochMs: number | null;
};

function hasRecentMfa(context: Context): boolean {
  if (context.mfaVerifiedAtEpochMs === null) return false;
  const age = context.nowEpochMs - context.mfaVerifiedAtEpochMs;
  return age >= 0 && age <= 5 * 60_000;
}
```

For a 5-minute MFA freshness requirement, include at least cases at **exactly 5 minutes** (allowed per `<=`), **5 minutes 1 ms** (disallowed), an anomalous future verification timestamp, and a missing value. The `age >= 0` rule prevents accidentally treating a future timestamp as "recently verified" due to an invalid clock. If the system permits clock skew, clearly define the tolerance and test against those bounds.

**Policy versions:** when `documents.read@v4` adds new conditions, preserve **golden cases** representative of `v3`, add the decision matrix for `v4`, and compare the `ALLOW -> DENY` and `DENY -> ALLOW` diffs. Any differences must have a business justification. A test named `works with v4` that only asserts no exception was thrown will not protect permissions.

## 10. Common Testing Mistakes That Leave Vulnerabilities Open

| Testing Mistake | Why It Is Dangerous | How to Fix |
|---|---|---|
| Testing only that an `admin` user gets `ALLOW` | Misses deny paths, over-privilege, and cross-tenant access. | Include multiple independent `DENY` cases for action, tenant, object, status, MFA. |
| Using the same algorithm to compute expected results | Both test and production share the same bug in a condition. | Derive expectations from specifications and reviewer-approved matrices. |
| Changing multiple conditions in one `DENY` case | Test stays green even if a check is deleted. | Change one condition per case; assert `reasonCode` when part of the contract. |
| Always mocking `canAccess = true` | Fails to test actual authorization logic. | Call the policy evaluator directly with meaningful fixtures. |
| Asserting only HTTP `403` | Unclear if `DENY` came from policy or another error; lacks logic unit tests. | Test PDP separately and HTTP/enforcement integration separately. |
| Asserting only that `policy.evaluate()` returns `DENY` | Endpoint might still skip the PEP or return data before checking. | Add integration/security tests for APIs, background jobs, and repositories. |
| Mixing roles from all tenants together | Unit tests may accidentally validate cross-tenant access. | Scope role/entitlement data clearly; test tenant A permissions on resource B. |
| Tests depending on real DB/clock/network | Prone to flakiness and hard to reproduce root causes. | Separate resolvers from evaluators; pass snapshots/context and a fake clock. |
| Converting resolver errors into a user lacking roles | Masks outages and hides `ERROR` signals. | Distinguish `DENY` from `ERROR`; test fail-closed behavior at the PEP. |
| Ignoring cached decisions in tests | Stale `ALLOW` persists after owner/role changes. | Test invalidation/versioning and cache integration per revocation contract. |

## 11. Boundary Between Policy Unit Tests and Real Security Testing

**BOLA/IDOR** (swapping object IDs to view another user's data) and **BFLA** (invoking privileged functions hidden in the UI) vulnerabilities can occur even when every evaluator unit test passes. Typical causes are endpoints not calling the PEP, incomplete middleware registration, or repositories failing to filter by tenant.

Therefore, after unit tests verify policy logic, an independent **integration** suite is needed:

1. Call APIs with two real accounts in different tenants; try resource IDs in the same tenant owned by another user and resources in another tenant.
2. Directly invoke `delete`, `approve`, `export`, `bulk`, background job, or WebSocket handler endpoints without going through the UI.
3. Verify HTTP status, **response payload**, and DB state: a `403` returned after data has already been modified is a failure.
4. Test permission/ACL/role changes between decision and update (TOCTOU), confirming queries/transactions still enforce conditions at data-use time.
5. Check audit events for subject/action/resource/tenant, reason code, and policy version; verify stale cached decisions are not used once permissions are revoked.

These tests have higher latency than unit tests and typically require a database/test environment, so they complement unit tests rather than pulling network/DB dependencies into every pure-function test. In production execution paths, **the server-side PEP must block both `DENY` and `ERROR`**, even when the frontend controls UI visibility.

## 12. Hands-On Exercise: Detecting Missing Test Cases

A policy allows editing a document under these conditions:

```text
subject.active
AND subject.tenant == resource.tenant
AND (subject.id == resource.owner_id OR role = editor)
AND action == "document:update"
AND resource.status == "DRAFT"
```

The development team only has two tests:

```text
T1: owner + editor, matching tenant, DRAFT document  => ALLOW
T2: unknown user, wrong tenant, ARCHIVED document   => DENY
```

**Question:** What are these two tests missing? If an `OR` bug replaced `AND` on the tenant check, which test would catch it?

**Solution hint:** T1 satisfies both owner and editor simultaneously, so it does not prove that each OR branch works independently. T2 violates multiple conditions at once, so it does not prove that the tenant or status check is actually enforced. You must add: owner without the `editor` role still gets `ALLOW`; `editor` who is not the owner still gets `ALLOW`; user in the wrong tenant who is the owner or editor of a simulated object still gets `DENY`; user in the right tenant with permissions on an `ARCHIVED` resource still gets `DENY`; user in the right tenant on a `DRAFT` resource with an action other than `document:update` still gets `DENY`; suspended subject still gets `DENY`; failure to load roles/metadata must fail closed. A case with **wrong tenant while all other conditions are valid** will catch an erroneous `OR` at the tenant boundary.

## 13. Pre-Merge Policy Unit Test Checklist

1. Have a **subject/action/resource/context specification** and a decision matrix independent of the implementation.
2. Test both allowed branches (owner, role) and denied branches (tenant, action, status, MFA, object permissions).
3. Use minimal fixtures with isolated per-test data; verify each mandatory condition and boundary value.
4. Test default deny, missing/unknown inputs, and policy errors; `ERROR` must never turn into `ALLOW`.
5. If multiple rules exist, test the combining semantics of `ALLOW`, `DENY`, `NOT_APPLICABLE`, and `ERROR` according to the actual policy language.
6. For time/context-dependent ABAC, freeze `now` and inputs; test boundary values and permission freshness.
7. When the policy version changes, diff `ALLOW <-> DENY` transitions against approved intent; consider property-based/mutation testing for critical invariants.
8. Add integration tests to ensure APIs/repositories enforce decisions and do not leak data via IDOR, tenant boundaries, or alternate entry points.

**Policy unit testing** catches RBAC, ABAC, object-level permission, and tenant-boundary regressions right where decisions are evaluated. Test suite quality lies in accurately expressing the conditions that **must never be bypassed** and verifying them with independent cases; end-to-end security additionally requires server-side enforcement, trusted data sources, auditing, and integration testing.
