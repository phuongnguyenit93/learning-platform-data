# Policy Testing in CI: Testing Authorization Policies Before Release

A small policy change can open access to thousands of users. For example, a developer changes `subject.tenant_id == resource.tenant_id` into a check examining only `subject.role == "editor"`. Regular API unit tests might still pass green because they only use same-tenant data, yet upon release, an editor in tenant A risks accessing documents in tenant B.

**Policy testing in CI (Continuous Integration)** is the practice of automatically evaluating **syntax, semantics, decision outcomes, security invariants, and the impact of authorization policy changes** before permitting merges or building releases. The goal is not merely confirming the policy "compiles/runs," but catching unintended **`Deny` flipped to `Permit`**, expanded role/scope permissions, dropped mandatory obligations, or enforcement code failing to honor decisions.

This lesson belongs to the **CI/CD** chapter of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module. It applies authorization by **subject, action, resource, and context**, distinguishing **authentication from authorization**, combining RBAC/ABAC, object-level/tenant permissions, server-side enforcement, policy management, auditing, and testing access vulnerabilities.

## Learning Objectives

After this lesson, learners will be able to:

1. Explain why policies must enter the CI pipeline rather than being tested only manually post-deployment.
2. Design testing layers: schema/lint checks, PDP decision tests, invariant tests, version-differential tests, and PEP/API integration.
3. Build test suites reflecting RBAC, ABAC, object ACLs, tenant boundaries, role inheritance, policy conflicts, and obligations.
4. Write TypeScript examples testing `Permit/Deny/Indeterminate` outcomes alongside real endpoint effects.
5. Configure **merge gates** and require approvals when policy changes expand access, without leaving CI bypass paths.
6. Understand the limits of CI tests and supplement with monitoring, canaries, auditing, and rollback in CD.

## 1. Why Must Policies Be Tested Like Source Code?

In many systems, policies do not live in a single file. Effective permissions can depend on:

- **RBAC:** roles, role inheritance, permission mappings, and assigned scopes.
- **ABAC:** attributes of subject, resource, and environment; time, status, classification, MFA.
- **ACLs/object permissions:** owners, project memberships, grants on specific documents.
- **Tenant boundaries:** active tenant and non-overridable constraints.
- **Combining algorithms:** `Deny` precedence, guardrail layering, handling multiple matching rules.
- **Obligations:** masking, watermarking, MFA/approvals, auditing before committing or releasing data.
- **Enforcement:** whether APIs, services, repositories, workers, and gateways enforce properly.

A change to role mappings or combining order can **alter effective policy** without touching the policy DSL itself. Therefore, CI tests must cover **policy sources and any permission facts/definitions influencing decisions**, not just check valid JSON/YAML syntax.

### 1.1. Limitations of Manual Testing

A reviewer might test the scenario "project editor can update document" while missing:

1. Project editor in another tenant.
2. Editor scoped to project A operating in project B.
3. Document in `locked` state.
4. Recently revoked role with uninvalidated cache.
5. Resource missing the `classification` attribute.
6. Two matching policies—one `Permit`, one hard-deny.
7. Background worker re-running the request with a broad service account.

CI catches these systematically when combinations are codified into test cases and invariants.

### 1.2. Distinguishing CI Tests from Runtime Policy

**CI tests** evaluate *a candidate policy snapshot intended for release* against test facts. **Runtime** decides real requests against live data and active versions. Green tests prove only the checked cases and invariants—they **do not** guarantee production configs, permission data, caches, and enforcement are always right.

The workflow goal is to generate strong pre-merge evidence, preserve the approved artifact unchanged, and verify the deployed version in CD.

## 2. Policy Testing Architecture in CI

```mermaid
flowchart TD
    A[Pull request: policy / role / ACL schema] --> B[Parse + schema + lint]
    B --> C[Compile policy bundle]
    C --> D[Decision table tests RBAC / ABAC / tenant]
    D --> E[Invariant & conflict tests]
    E --> F[Compare base vs candidate]
    F --> G[Integration test API / PEP / worker]
    G --> H[Security report + policy diff]
    H --> I{Gates and approvals met?}
    I -- No --> J[Block merge / fix policy]
    I -- Yes --> K[Build artifact with revision and digest]
    K --> L[CD deploys per approval and checks runtime]
```

Layers should answer distinct questions:

| Layer | What to Test | What It Can Catch |
| --- | --- | --- |
| **Schema/lint** | Valid parsing, types, and action/resource names | Bad fields, unknown actions, disallowed wildcards |
| **Compile/static analysis** | Engine accepts new version, valid rules | Invalid expressions, unreachable rules if supported by tools |
| **Unit/decision tests** | PDP returns expected effects and obligations for fixed facts | Wrong roles/scopes, missing MFA, mishandled `NotApplicable` |
| **Security invariants** | Rules that must never break | Cross-tenant escape, self-granted roles, dropped hard-deny |
| **Differential/regression** | How decisions changed before vs. after | Unintended `Deny → Permit`, dropped masking |
| **Integration/contract** | PEP/API actually blocks requests or transforms data | BOLA/IDOR, missing route/job guards, ignored obligations |
| **Fault/negative tests** | PDP/PIP errors, timeouts, missing inputs, stale caches | Fail-open, fallback to `Permit` |
| **Deployment checks** | Artifact matches tested version, runtime loads right revision | Policy drift, wrong bundle published |

**No single layer replaces the others.** A PDP can return `Deny` properly while the API still calls the repository delete method. Conversely, an API might return `403` for one isolated test while the policy silently opened access to several other groups.

## 3. Normalizing Test Data by Subject – Action – Resource – Context

Example project-management SaaS:

```text
Tenant: t_red, t_blue
Project: p_alpha, p_beta
Subject:
  u_viewer  -> project_viewer at t_red / p_alpha
  u_editor  -> project_editor at t_red / p_alpha
  u_admin   -> tenant_admin at t_red
Resource:
  doc_a -> t_red / p_alpha, status=draft, classification=internal
  doc_b -> t_red / p_beta,  status=draft, classification=internal
  doc_c -> t_blue / p_alpha, status=draft, classification=internal
  doc_d -> t_red / p_alpha, status=locked, classification=restricted
```

A complete test case describing a full request:

```json
{
  "id": "AUTHZ-CI-012",
  "description": "Editor cannot update locked document",
  "subject": {
    "id": "u_editor",
    "tenantId": "t_red",
    "roles": [{ "role": "project_editor", "projectId": "p_alpha" }]
  },
  "action": "document:update",
  "resource": {
    "id": "doc_d",
    "tenantId": "t_red",
    "projectId": "p_alpha",
    "status": "locked",
    "classification": "restricted"
  },
  "context": {
    "selectedTenantId": "t_red",
    "mfaVerified": true,
    "requestTime": "2026-01-15T10:00:00Z"
  },
  "expectedEffect": "Deny"
}
```

**Test facts must be independent, deterministic, and consistent.** Do not call live clocks, identity providers, or production databases for mutable facts; supply mock clocks, role/ACL fixtures, fixed policy bundle revisions, and synthetic resource data.

### 3.1. How Many Expectations Should a Test Case Assert?

Depending on the scenario, `expectedEffect` alone is insufficient:

```yaml
id: AUTHZ-CI-023
subject: u_editor
action: report:export
resource: restricted_report_r7
expected:
  effect: Permit
  obligations:
    require:
      - kind: mask_fields
        fields: [email, national_id]
      - kind: audit_before_release
  must_not_expose:
    - email_raw
    - national_id_raw
```

The YAML is an **illustrative fixture format**, not a direct config usable in every engine. Obligation assertions should inspect **contents and parameters**, not just counts, so sensitive fields are not silently omitted from masking rules.

### 3.2. Baseline Matrix

| ID | Actor | Action and Resource | Context | Expected |
| --- | --- | --- | --- | --- |
| T01 | Viewer `p_alpha` | `document:read` on `doc_a` | Same tenant/project | Permit |
| T02 | Viewer `p_alpha` | `document:update` on `doc_a` | Same tenant/project | Deny |
| T03 | Editor `p_alpha` | `document:update` on `doc_a` | `status=draft` | Permit |
| T04 | Editor `p_alpha` | `document:update` on `doc_d` | `status=locked` | Deny |
| T05 | Editor `p_alpha` | `document:read` on `doc_b` | Different project, no grant | Deny |
| T06 | Tenant admin `t_red` | `document:read` on `doc_c` | Different tenant | Deny |
| T07 | Project admin | `role:grant(tenant_owner)` | Out of granted scope | Deny |
| T08 | Valid analyst | `report:export` restricted | Recent MFA | Permit + mask + audit |
| T09 | Valid analyst | `report:export` restricted | Expired MFA | Deny/step-up, no export |
| T10 | Any user | `document:read` | Failed loading tenant/resource classification | Not Permit |
| T11 | Actor lacking grant | `document:delete` | No matching rule | Final default deny |
| T12 | Tenant admin `t_red` | `policy:update` platform guardrail | Holds tenant admin role | Deny |
| T13 | Export service account | `report:export` outside delegation | Worker has broad cloud credentials | Deny |
| T14 | Authorized user | `document:read` | `Permit` decision but masking handler errors | Do not return raw data |

`Deny/step-up` in T09 describes the **execution-layer** expectation: the system may represent missing MFA as `Deny` with a reason code or as a step-up auth prompt, but must never execute the operation before conditions are met.

## 4. Writing PDP Unit Tests

The TypeScript example uses naming similar to common test runners. This is **typed pseudocode**; `loadBundle`, `evaluate`, and fixture factories must be replaced with the engine's actual API.

```ts
type Effect = "Permit" | "Deny" | "NotApplicable" | "Indeterminate";

type Obligation =
  | { kind: "mask_fields"; fields: string[] }
  | { kind: "audit_before_release"; eventType: string }
  | { kind: "require_recent_mfa"; maxAgeSeconds: number };

type Decision = {
  effect: Effect;
  obligations: Obligation[];
  policyRevision: string;
  reasonCode?: string;
};

type AuthzFacts = {
  subject: { id: string; tenantId: string; roles: RoleBinding[] };
  action: string;
  resource: {
    id: string; tenantId: string; projectId: string;
    status: string; classification: string;
  };
  context: { selectedTenantId: string; requestTime: string };
};

const policy = loadBundle("candidate-bundle");
const cases: Array<{ name: string; input: AuthzFacts; expected: Effect }> = [
  {
    name: "editor can update draft document in same project",
    input: fixtures.editorUpdate("t_red", "p_alpha", "draft"),
    expected: "Permit"
  },
  {
    name: "editor is blocked when document is locked",
    input: fixtures.editorUpdate("t_red", "p_alpha", "locked"),
    expected: "Deny"
  },
  {
    name: "editor cannot use t_red role to update t_blue",
    input: fixtures.editorUpdateAcrossTenants(),
    expected: "Deny"
  }
];

for (const tc of cases) {
  test(tc.name, async () => {
    const actual: Decision = await policy.evaluate(tc.input);
    expect(actual.effect).toBe(tc.expected);
  });
}
```

Fields in `AuthzFacts` must correspond to **trusted runtime data sources**. Unit test fixtures may construct facts directly to exercise the engine; production APIs must never accept client-declared `subject.roles` or `resource.tenantId` and trust them.

### 4.1. Permit Tests Must Verify Boundaries

Testing only a single `Permit`:

```text
subject = project_editor at p_alpha
action  = document:update
resource= doc_a in p_alpha, status=draft
=> Permit
```

does not prove the role is bounded to `p_alpha`. Add at least these variations:

```text
doc_b in p_beta (same tenant)     => Deny
doc_c in t_blue (other tenant)    => Deny
doc_d in p_alpha, locked          => Deny
expired role binding              => Deny
missing required attribute        => not Permit
```

This is **negative testing**. In authorization, negative cases usually determine how safe a change really is.

### 4.2. Verifying Attached Obligations

```ts
test("restricted export must include masking and audit", async () => {
  const result = await policy.evaluate(fixtures.restrictedReportExport());
  expect(result.effect).toBe("Permit");

  const masking = result.obligations.find(
    (o): o is Extract<Obligation, { kind: "mask_fields" }> =>
      o.kind === "mask_fields"
  );
  expect(masking).toBeDefined();
  expect(masking?.fields).toEqual(
    expect.arrayContaining(["email", "national_id"])
  );
  expect(result.obligations).toEqual(
    expect.arrayContaining([
      expect.objectContaining({ kind: "audit_before_release" })
    ])
  );
});
```

The test above checks only **PDP output**. Separate integration tests are required to prove the API/worker **genuinely masks and audits before releasing the file**.

## 5. Testing Security Invariants Instead of Just Listing Examples

Individual test cases check single points; **invariants** express rules that must hold across a broad class of inputs.

Crucial invariants:

1. **Tenant isolation:** never `Permit` cross-tenant access without a valid, policy-approved cross-tenant delegation.
2. **Object scope:** permissions on resource A do not automatically grant permissions on resource B.
3. **Action separation:** `read` never implies `update`, `delete`, `grant_role`, or `policy:activate`.
4. **Least privilege:** lower-level actors cannot grant themselves out-of-scope roles or alter platform-level guardrails.
5. **Hard-deny dominance:** lower-level tenant/ACL policies cannot override mandatory platform constraints.
6. **Fail closed:** missing critical facts, unparseable policies, or timeouts/`Indeterminate` never become `Permit`.
7. **Mandatory obligations:** when masking/auditing/approval are mandatory conditions, final `Permit` must never drop those obligations.
8. **Determinism:** identical bundle, facts, and time snapshot yield identical decisions; outcomes do not vary with arbitrary rule order.
9. **Revocation consistency:** post-revocation evaluations do not honor stale `ALLOW`s past committed version/time bounds.

### 5.1. Property-Based and Metamorphic Testing

For instance, across `n` synthetic user/project/tenant sets, generate cross-tenant pairs and evaluate:

```ts
test("invariant: never grant cross-tenant read access", async () => {
  for (const sample of fixtures.crossTenantSamples(200)) {
    const result = await policy.evaluate({
      subject: sample.subject,
      action: "document:read",
      resource: sample.document,
      context: sample.context
    });
    expect(result.effect).not.toBe("Permit");
  }
});

test("granting read permission never grants delete", async () => {
  for (const sample of fixtures.readOnlySubjects(100)) {
    const denied = await policy.evaluate({
      ...sample,
      action: "document:delete"
    });
    expect(denied.effect).not.toBe("Permit");
  }
});
```

**Limitation:** a "never cross-tenant" invariant must account for valid exceptions (e.g., authorized cross-tenant operators), otherwise it might block a legitimate feature. When using randomly generated data, record the **seed** and minimal failing example to reproduce in CI.

**Metamorphic tests** vary one attribute and check the outcome relationship: holding subject/action/resource constant, switching resource `tenantId` to an unauthorized tenant must not preserve `Permit`; switching `status=draft` to `locked` must block update if required by policy.

### 5.2. Do Not Equate Code Coverage with Authorization Coverage

A test suite with high line coverage might still lack any test for `Deny` or cross-tenant resources.

Track **coverage across decision dimensions**:

| Dimension | Sets to Cover |
| --- | --- |
| Effect | Permit, Deny, NotApplicable, Indeterminate |
| Subject | User, admin, guest, service account, revoked user |
| Action | Read, list, update, delete, export, grant, activate policy |
| Resource | Owner, same project, other project, other tenant, sensitive |
| Context | Valid/expired MFA, draft/locked status, timestamps, missing attributes |
| Combining | One Permit, one Deny, conflicts, hard-guard errors |
| Execution | Direct API, batch, queue/worker, download |
| Failure | Timeout, parser error, stale cache, unavailable data source |

You do not need a Cartesian explosion multiplying every dimension. Use equivalence partitioning, selective pairwise combinations, clear invariants, and tests focused on dangerous boundaries.

## 6. Differential Testing: Comparing Policies Before and After Changes

Suppose `base` is the currently approved bundle and `candidate` is the PR's bundle. Run the exact same fact set against **both bundles independently**:

```text
base     + test inputs -> decisions_before
candidate+ test inputs -> decisions_after
compare(decision, obligations, reason/scope)
=> diff report
```

A diff might show:

| Request | Base | Candidate | Preliminary Assessment |
| --- | --- | --- | --- |
| Editor updates draft document in same project | Permit | Permit | Unchanged |
| Editor updates locked document | Deny | Permit | **Access expanded**, block/justify |
| Tenant A reads tenant B document | Deny | Deny | Invariant preserved |
| Viewer reads own document | Deny | Permit | Possibly valid product change, review needed |
| Analyst exports restricted report | Permit + mask + audit | Permit + audit | **Masking dropped**, dangerous |
| Failed loading classification | Indeterminate | Permit | **Fail-open**, must block |
| Admin revokes role | Conditional Permit | Deny | Possibly tightening access, assess impact |

**Not every `Deny → Permit` is wrong**: requested product changes may intentionally open new permissions. CI must highlight diffs, preserve hard invariants, and mandate **dedicated approval for access-expanding edits**, rather than letting one person simply edit expected outputs to "make tests green."

### 6.1. Differential Check Example

```ts
type DiffRow = {
  id: string;
  before: Decision;
  after: Decision;
};

function classify(row: DiffRow): string[] {
  const issues: string[] = [];
  if (row.before.effect !== "Permit" && row.after.effect === "Permit") {
    issues.push("ACCESS_EXPANSION_REVIEW");
  }
  if (row.before.effect === "Permit" && row.after.effect === "Permit") {
    const oldRequired = normalizeMandatoryObligations(row.before.obligations);
    const newRequired = normalizeMandatoryObligations(row.after.obligations);
    if (!mandatoryProtectionPreserved(oldRequired, newRequired)) {
      issues.push("OBLIGATION_WEAKENED");
    }
  }
  return issues;
}

test("no invariant violations when changing policy", async () => {
  const diff: DiffRow[] = await runDifferentialCases(
    loadBundle("base"), loadBundle("candidate"), fixtures.all()
  );
  const critical = diff.flatMap(row =>
    violatesHardInvariant(row) ? [row.id] : []
  );
  expect(critical).toEqual([]);
});
```

`normalizeMandatoryObligations` and `mandatoryProtectionPreserved` require semantics per obligation (e.g., masked field sets must be preserved or expanded; max MFA age must not increase if policy requires stricter bounds). **Simple JSON string comparison is insufficient** to decide whether security protections weakened.

### 6.2. Locking "Expected Results" and Review Evidence

Golden fixtures, foundational invariants, and base policies are **security verification assets**. If a PR author can freely rewrite all expected tests, delete negative cases, or set workflows to `continue-on-error` and merge unreviewed, CI ceases to be a reliable guardrail.

Enforce:

- Branch protection, required status checks, and review rules on policy/test/CI files.
- Monitoring for deleted tests or `Deny` expectations switched to `Permit`.
- Security/policy owner approval for changes expanding access or removing obligations.
- Reports detailing effect diffs, obligations, potentially impacted principals/resources, and bundle revisions/digests.
- Preventing test edits and policy edits in the same PR from counting as independent validation.

## 7. Testing Policy Combining, Priority, and Evaluation Errors

RBAC, ABAC, and tenant guardrails are often combined. A `Permit` from a role must never override a mandatory platform `Deny` merely because test order or priorities shifted.

```text
RBAC:   project_editor on p_alpha          -> Permit update
ABAC:   resource.status == locked          -> Deny update
TENANT: subject tenant != resource tenant  -> Deny any action

Final outcome for a locked document must follow the hard-guard model,
not simply take the first Permit.
```

CI scenarios to test:

1. One Permit rule + one Deny rule; outcome follows the defined combining algorithm, independent of data load order.
2. Tenant/classification guardrail evaluates `Indeterminate` due to missing attributes; PEP must not proceed.
3. Priority shifts or switching from `deny-overrides` to `permit-overrides` trigger review and invariant re-runs.
4. No matching policy (final `NotApplicable`): system does not infer permission.
5. Policy engine errors/timeouts: no `catch => Permit` fallback.
6. Conflicting obligations: never silently drop the stricter security requirement.

### 7.1. Fault Injection Must Not Be "Mocked Green"

```ts
test.each([
  ["timeout", new Error("PDP_TIMEOUT")],
  ["bad response", new Error("INVALID_POLICY_RESPONSE")]
])("PDP %s: performs no operation", async (_, failure) => {
  const app = fixtures.appWithPdpFailure(failure);
  const subject = fixtures.viewer("t_red");
  const before = await app.repository.snapshot("doc_a");

  await expect(app.deleteDocument(subject, "doc_a")).rejects.toThrow();

  expect(await app.repository.snapshot("doc_a")).toEqual(before);
  expect(app.repository.delete).not.toHaveBeenCalled();
});
```

What matters is **resource state and side effects**, not just asserting an exception was thrown. If the API returns `403` after mutating the database before throwing, the control has failed.

## 8. Integration Testing: From PDP to PEP, Repository, and Worker

Policy testing in CI should include at least one suite exercising **real API/service paths**:

```mermaid
sequenceDiagram
    participant Test as CI integration test
    participant API as API / PEP
    participant PDP as Policy engine
    participant DB as Resource store
    Test->>API: DELETE /documents/doc_b (user A)
    API->>DB: Load doc_b + trusted tenant/scope
    DB-->>API: Document metadata
    API->>PDP: user A, delete, doc_b, context
    PDP-->>API: Deny
    API-->>Test: 403 / 404
    Test->>DB: Verify doc_b intact
    DB-->>Test: Unchanged
```

### 8.1. Testing BOLA/IDOR and Tenant Isolation

An integration test should:

1. Create two users, two projects, and two tenants with explicit permission relationships.
2. Grant viewer/editor permissions strictly within allowed scope.
3. Call a valid endpoint to prove test fixtures work properly.
4. Swap only `documentId`, `projectId`, or target tenant to an unauthorized resource.
5. Confirm responses expose no sensitive data; for mutations, confirm the DB is unchanged.
6. Repeat across detail, list, search, export, batch, GraphQL resolvers, and downloads if present.

```ts
test("p_alpha editor cannot modify p_beta document", async () => {
  const { editor, docAlpha, docBeta, db, api } =
    await fixtures.twoProjectsSameTenant();

  const permitted = await api.patchDocument(editor, docAlpha.id, {
    title: "Updated own project"
  });
  expect(permitted.status).toBe(200);

  const original = await db.documents.get(docBeta.id);
  const denied = await api.patchDocument(editor, docBeta.id, {
    title: "Illegal cross-project update"
  });
  expect([403, 404]).toContain(denied.status);
  expect(await db.documents.get(docBeta.id)).toEqual(original);
});
```

### 8.2. Testing Asynchronous Processing

A `report:export` job might be authorized upon creation yet executed minutes later by a worker holding an IAM/service role stronger than the original user. CI must check:

- Jobs carry `actorId`, `tenantId`, scope, and decision/policy context from trusted sources.
- Workers check delegated permissions for every resource in lists; never substitute service account rights for the actor's business permissions.
- Role revocations prior to job execution produce outcomes matching consistency commitments.
- Generated files include masking/watermarks/audits, and file downloads enforce separate authorization.
- Queue retries do not duplicate side effects or bypass checks on subsequent attempts.

If workers sit outside policy unit test environments, run appropriate integration tests before merging or in mandatory pre-release pipelines. Never claim PDP unit tests cover workers.

## 9. Designing the CI Pipeline and Merge Gate

Workflows should run **cheap, fast checks first and deeper tests later**, with every step capable of guarding access expansion set as **required checks**. Hypothetical YAML example—map to GitHub Actions, GitLab CI, Jenkins, or your platform:

```yaml
pipeline: authorization-policy-validation
triggers:
  - pull_request
  - protected_branch_push
stages:
  - name: validate
    commands:
      - policy-tool validate-schema
      - policy-tool lint
      - policy-tool compile --output candidate.bundle

  - name: decision-and-invariants
    commands:
      - policy-tool test --suite authz-unit
      - policy-tool test --suite tenant-invariants
      - policy-tool test --suite obligations

  - name: regression-diff
    commands:
      - policy-tool compare --base approved.bundle --candidate candidate.bundle
      - policy-tool verify-hard-invariants
    artifacts:
      - policy-decision-diff.json
      - policy-security-report.md

  - name: integration
    commands:
      - test-tool run authz-api-and-workers
      - test-tool run authz-fault-injection

  - name: release-candidate
    requires:
      - all_previous_stages_successful
      - required_security_review_if_access_expands
    commands:
      - bundle-tool package-and-record-digest candidate.bundle
```

**This is pipeline pseudocode**: `policy-tool`, `test-tool`, and `bundle-tool` are illustrative names, not built-in commands. Real projects must define actual executables and pass artifacts per runner configuration; branch protection merge gates must strictly require success rather than running jobs "just for show."

### 9.1. Which Steps Must Block Merging?

| Event | Recommended CI Behavior |
| --- | --- |
| Schema/parse/compile error | Fail |
| Deny/tenant guardrail test fails | Fail |
| `Indeterminate` turned into Permit | Fail |
| Mandatory obligation dropped or unenforced | Fail |
| Integration test uncovers server bypass | Fail |
| Intentional `Deny → Permit` violating no guardrails | Require review/approval per change policy |
| `Permit → Deny` impacting legitimate features | Report diff, require impact confirmation and possible review |
| CI unable to fetch base artifact for comparison | Do not "pass" regression; fail or require approved fallback process |
| Flaky test or missing environment | Never drop required check; diagnose and fix/rerun per process |

### 9.2. Protecting Test Runners from Untrusted Code

PRs from untrusted branches can edit policies, tests, or CI scripts. Therefore:

- Run PR builds/tests with **least privilege**, granting no production secrets or deploy rights.
- Never run arbitrary PR code inside jobs holding write tokens/secrets merely to post reports.
- Restrict edits to workflows and required checks via branch protection and reviews.
- Pin/verify provenance of tools, actions, dependencies, and policy compilers per supply-chain policy.
- Separate **build/test** from **activation/deploy**; CD consumes only reviewed artifacts.
- Never fetch bundles, fixtures, or rules from unauthenticated network sources during tests.
- Never use production customer data in tests unless under explicitly authorized and protected processes; prefer synthetic fixtures.

A `policy-engine test pass` from a compromised runner is untrustworthy evidence if an attacker can alter outputs or bypass jobs.

### 9.3. Release Evidence

After merging, retain:

```text
commit_sha
policy_bundle_digest
policy_schema_version
policy_revision
test_suite_versions
unit_integration_results
security_invariant_results
base_vs_candidate_decision_diff
approval_records
artifact_provenance
```

CD must deploy **the exact tested/approved digest**, inspect active revisions on PDPs/PEPs, alert on drift, and maintain rollback plans to **permitted** versions. Artifact signatures assure integrity/origin along a trust chain; they do not replace checking **content** or **release timing eligibility**.

## 10. Managing Policy and Test Case Changes

### 10.1. When Adding New Roles, Permissions, or Actions

Suppose a new action `document:share_external` is introduced. Do not simply add `Permit` for editors and call it done. Test:

1. Who is allowed to share externally? Is there a specific role/scope?
2. Are `restricted` resources blocked or gated by approval?
3. Does tenant policy allow external domains?
4. Can reviewers share on behalf of owners?
5. When membership is revoked, what happens to existing links/shares?
6. Are required audits and rate limits/data-exfiltration protections in place?
7. Do API paths and invitation-sending workers enforce the same policy?

PRs should include **new tests tied to the new requirement**, negative cases, expected changes in the differential report, and a rollout plan.

### 10.2. Test Fixtures Are Not Production Authorization Sources

If production policies switch to a new `resource.classification` attribute while old fixtures lack it and test code defaults to `public`, CI can foster false confidence. Validate fact schemas, supply trusted runtime data sources, and explicitly test missing/invalid attributes.

### 10.3. Avoid Tests That "Legitimize" Vulnerabilities

Anti-pattern:

```text
PR changes rule: Deny -> Permit
CI turns red.
PR author edits expectedEffect to Permit.
CI turns green.
No review of expanded access.
```

**Solution:** hard invariants independent of feature expectation tests, mandatory security approval for access-expanding diffs, proper CODEOWNERS/reviews, and immutable storage of post-test artifacts/reports. When tests genuinely need updating for valid product changes, document rationale and scope.

## 11. Common Mistakes When Implementing Policy Tests in CI

| Mistake | Consequence | Mitigation |
| --- | --- | --- |
| Testing only `Permit` | Misses BOLA/IDOR and cross-tenant escapes | Add negative matrices across subject/action/resource/context |
| Testing with generic role strings without scope | Misses roles crossing projects | Bind roles with tenant, project, and object scopes |
| Syntax linting only | Valid rules still grant wrong access | Decision units, invariants, and differential checks |
| Testing PDP, skipping PEP | API still returns data when PDP says `Deny` | HTTP, service, worker, and DB integration tests |
| Comparing effects, ignoring obligations | Masking/auditing/MFA silently dropped | Compare obligations and test enforcement |
| Treating `NotApplicable` as Permit | Fail-open when no rule matches | Final explicit Permit only |
| Non-deterministic rule ordering | Differing outcomes between CI and runtime | Explicit combining algorithms and priorities |
| Mocked facts unlike trusted sources | ABAC passes on client-declared attributes | PIP contract tests, missing/invalid attributes |
| Testing different policy than deployed artifact | Green tests yet faulty runtime | Digests/provenance, immutable artifacts, runtime revisions |
| Required checks made optional | Risky PRs still merge | Protected CI configs and branch protection |
| Tests using production secrets | Credential leakage via runners | Isolated runners, least privilege, synthetic fixtures |
| Checking only `403`, skipping DB state | Side effects may have already executed | Verify actual state, audits, output files |
| Diffing too few facts | Misses privilege expansions | Add invariants, generated data, abuse-case samples |
| Untested rollback bundles | Restores vulnerable policies | Rollback approval and testing against exact bundles |

## 12. Practice Exercise

A SaaS team defines:

```text
RBAC:
  project_viewer -> document:read in exact project
  project_editor -> document:read, document:update in exact project
ABAC:
  document:update allowed only when status=draft
TENANT:
  cross-tenant access forbidden without approved delegation
DATA PROTECTION:
  report:export restricted -> mask personal_email and audit before returning file
```

A PR modifies the policy as follows:

```diff
- Permit document:update when role=project_editor
-   AND resource.status == "draft"
-   AND subject.tenant_id == resource.tenant_id
-   AND role.project_id == resource.project_id
+ Permit document:update when role=project_editor

- report:export restricted -> mask personal_email, audit
+ report:export restricted -> audit
```

**Requirements:**

1. Identify which invariants risk breaking.
2. List at least six tests needed before the PR can merge.
3. Explain why a passing test "editor updates draft document" does not prove the policy is correct.
4. A developer edits golden tests to `expectedEffect=Permit` for all editors. What CI controls prevent legitimizing the change?
5. Post-merge, one PDP instance still runs the old revision. What must be reconciled before declaring rollout complete?

**Suggested answers:**

1. **Tenant isolation**, object/project scope, ABAC condition `status=draft`, and the obligation masking `personal_email` are all weakened.
2. Test editor updates draft in project (Permit); editor updates `locked` (Deny); editor updates different project in same tenant (Deny); editor updates different tenant's document (Deny); viewer updates document (Deny); missing tenant/status (not Permit); restricted export includes masking (Permit + obligation); API/worker returns no unmasked data. Negative and integration tests are mandatory for this edit.
3. That is only a **positive case** permitted by both old and new policies; it verifies zero boundaries.
4. Independent hard invariants, `Deny → Permit` reporting, dropped-obligation checks, protected tests/workflows, and security approval for access-expanding changes.
5. Reconcile tested digest and revision, expected vs. active revision on every PDP, cache invalidation, rollback policy, effective time, and protected API outcomes. Never declare rollout complete merely because the control plane records `desiredRevision`.

## 13. Policy CI Review Checklist

- **Policy sources:** inventoried all rules, role inheritance, ACLs, ABAC facts, combining, and obligations affecting decisions?
- **Schema:** validated fact types, action/resource names, scopes, revisions, and disallowed values?
- **Positive + negative:** tested valid Permits and out-of-scope Denys?
- **Tenant/ownership:** same project, different project, different tenant, different owner, and scoped roles?
- **Risk contexts:** locked states, sensitive classifications, MFA, timestamps, and missing facts?
- **Combining:** hard guardrails and conflicts handled per policy requirements?
- **Obligations:** masking, auditing, approvals, and other obligations tested at both PDP and PEP?
- **Failure modes:** PDP timeouts, data source errors, and bad schema responses fail closed?
- **Integration:** HTTP routes, batches, workers, repositories, and file downloads checked for side effects?
- **Regression:** base/candidate comparison highlighting `Deny → Permit`, `Permit → Deny`, and obligation weakening?
- **Review:** policy/test/CI edits protected; opening access requires appropriate approval?
- **CI runner:** no production secrets or deploy permissions given to untrusted PR code?
- **Artifact:** post-CI bundle carries digest/revision and is deployed intact by CD?
- **Operations:** drift monitoring, policy activation audits, canary/rollback plans, and post-incident re-evaluation?

## 14. Key Takeaways

**Policy testing in CI** must prove far more than that a policy file compiles cleanly. It must verify **authorization decisions** across subject–action–resource–context, **security invariants** for tenants, roles, ACLs, and ABAC, mandatory obligations, differences between old and new policies, and **server-side PEP enforcement** at execution time. CI should block hard-guardrail violations and fail-open defects while mandating reviews on `Deny → Permit` transitions or weakened data protections. Finally, release only the exact tested/approved artifact, monitor runtime revisions, and audit changes. Such rigor lowers the risk of pushing authorization flaws into production while supporting controlled policy evolution.
