# Authorization Matrix Test

## 1. What Is Authorization Matrix Testing?

An **authorization matrix test** is a structured way to represent and test access decisions across a set of cases: which subject, performing which action, on which resource, in which context and state, must be allowed or denied.

A basic matrix has roles as rows and actions as columns. However, actual permissions often also depend on tenant, ownership relations, assigned scope, resource state, membership validity, time, or authentication assurance level. The matrix therefore needs enough detail to avoid turning a conditional permission into a blanket "allowed" mark for every situation.

For example, the `editor` role may edit an assigned draft document within its own tenant. The statement "editor can edit documents" is insufficient for testing: that same role must be denied when editing another tenant's document, a published document, or an unassigned document.

The matrix aims to verify both sides:

- Valid access executes the right action within the right scope.
- Invalid access is blocked without leaking data or causing unintended business side effects.

Testing only allow cases misses privilege bypasses. Testing only deny cases is also insufficient, because a system that rejects everything would pass all negative tests while blocking legitimate users from doing their work.

## 2. Distinguishing Authentication, Authorization, and Business Outcomes

To test authorization, first ensure tests actually reach the authorization decision point. A request missing a token blocked at authentication does not prove tenant or ownership checks are working.

| Observed Outcome | Possible Cause | What Remains Unproven |
| --- | --- | --- |
| No accepted session/credential | Authentication failed | Resource permission policy is correct |
| Request blocked by CSRF or validation | Pre-business check failed | RBAC/ABAC conditions were evaluated |
| Policy returns valid deny | Permission or condition unmet | All data side effects were prevented |
| Policy allows but operation fails | Authorized, failed in business logic | User flow works end-to-end |
| HTTP 200 | Success, error page, or filtered response | Caller received exact data with no extra leakage |

Each test layer needs an appropriate oracle—the authoritative source determining expected outcomes. For policy tests, the oracle is the permission decision. For API or end-to-end tests, responses, data, and related side effects must also be verified.

Do not treat every 403 or 404 response as proof an authorization test passed. A 404 caused by a missing fixture differs from a 404 intentionally returned to conceal unauthorized resources. Set up resources properly and capture evidence that the request passed through the intended control path.

## 3. Specifying an Informative Matrix Cell

A test case can be modeled as:

```text
Case = (
  verified subject and role/membership,
  action,
  resource with authoritative attributes,
  context,
  lifecycle state and policy version,
  expected decision,
  expected response and business effects
)
```

Common dimensions to consider:

| Dimension | Example Values |
| --- | --- |
| Subject type | User, workload, delegated principal |
| Role/permission | No role, reader, editor, approver, role combinations |
| Tenant | Same tenant, different tenant, revoked membership |
| Resource relationship | Assigned, unassigned, is author, not author |
| Action | Read, edit, publish, grant access, bulk operation |
| Resource state | Draft, published, archived |
| Account state | Active, disabled, terminating |
| Context | Sufficient auth freshness, missing required attribute, stale policy cache |
| Access path | Public API, service, background job, export, search |

Not every problem needs every dimension. Start from the actual policy and resource access paths. Omitting a dimension from the matrix should be a reasoned decision, not because the framework makes setting up its fixture difficult.

## 4. Establishing an Illustrative Policy Before Defining Expectations

Consider a multi-tenant document application with four independent roles: `reader`, `editor`, `approver`, and `tenant_admin`. Documents have states `DRAFT`, `PUBLISHED`, and `ARCHIVED`, plus an author and an assignee list.

To avoid ambiguity, the illustrative policy is defined as:

1. The subject must be authenticated, have an active account, and hold valid membership in the accessed tenant.
2. All roles in this example are tenant-scoped; `tenant_admin` is not a global administrator. Cross-tenant resources are denied for all four roles.
3. `reader` may read `PUBLISHED` documents in their own tenant.
4. `editor` may read assigned documents in `DRAFT` or `PUBLISHED` state, and edit assigned documents in `DRAFT` state.
5. `approver` may read assigned documents in `DRAFT` or `PUBLISHED` state, and publish assigned `DRAFT` documents if they are not the author.
6. `tenant_admin` may read documents in any state within the tenant, edit any `DRAFT` document in the tenant, and publish `DRAFT` documents if they are not the author; assignment is not required for this role.
7. For any role or role combination, a user cannot self-publish a document they authored. Roles lacking the permissions above do not inherit permissions from other roles.
8. When holding multiple valid roles, an allow from one role can permit the operation after satisfying global constraints. Global blocks such as cross-tenant, disabled account, or self-publishing must still hold.
9. Undefined actions or insufficient required data to evaluate must never default to allow.

This is a hypothetical policy for this lesson, not a default permission model for all document systems. Other organizations may choose different permissions; what matters is deriving expectations from an explicit, authoritative contract.

## 5. The Role × Action Matrix as a Starting Point

With the global constraints above, the condensed table is:

| Role | Read | Edit | Publish |
| --- | --- | --- | --- |
| No matching role | Deny | Deny | Deny |
| `reader` | Allow if `PUBLISHED` | Deny | Deny |
| `editor` | Allow if assigned and `DRAFT/PUBLISHED` | Allow if assigned and `DRAFT` | Deny |
| `approver` | Allow if assigned and `DRAFT/PUBLISHED` | Deny | Allow if assigned, `DRAFT`, not author |
| `tenant_admin` | Allow in tenant | Allow if `DRAFT` in tenant | Allow if `DRAFT` in tenant, not author |

A conditional allow must be expanded into multiple test cases. This table alone does not test all boundaries: a reader accessing a published document in another tenant must still be denied; a tenant admin also must not self-publish a document they authored.

Do not leave blank cells with implicit meaning. A cell can be defined as deny, unspecified, or not applicable, but each state must have a clear meaning and be accounted for in reporting. "Unspecified" does not mean "permitted to skip while still counting full coverage."

## 6. Expanding into a Concrete Test Case Table

Assume accounts are authenticated and active unless a row states otherwise. Each document uses a distinct ID with an existing fixture in the test.

| ID | Role | Document Tenant | State | Assigned? | Is Author? | Action | Expected |
| --- | --- | --- | --- | --- | --- | --- | --- |
| M01 | `reader` | Same | `PUBLISHED` | No | No | Read | Allow |
| M02 | `reader` | Same | `DRAFT` | Yes | No | Read | Deny |
| M03 | `reader` | Different | `PUBLISHED` | No | No | Read | Deny |
| M04 | `editor` | Same | `DRAFT` | Yes | Yes | Edit | Allow |
| M05 | `editor` | Same | `DRAFT` | No | Yes | Edit | Deny |
| M06 | `editor` | Same | `PUBLISHED` | Yes | Yes | Edit | Deny |
| M07 | `editor` | Different | `DRAFT` | Yes | Yes | Edit | Deny |
| M08 | `approver` | Same | `DRAFT` | Yes | No | Publish | Allow |
| M09 | `approver` | Same | `DRAFT` | Yes | Yes | Publish | Deny |
| M10 | `approver` | Same | `DRAFT` | No | No | Publish | Deny |
| M11 | `approver` | Same | `PUBLISHED` | Yes | No | Publish | Deny |
| M12 | `tenant_admin` | Same | `ARCHIVED` | No | No | Read | Allow |
| M13 | `tenant_admin` | Different | `DRAFT` | No | No | Edit | Deny |
| M14 | `tenant_admin` | Same | `DRAFT` | No | Yes | Publish | Deny |
| M15 | `editor + approver` | Same | `DRAFT` | Yes | Yes | Publish | Deny |
| M16 | `tenant_admin`, disabled account | Same | `DRAFT` | Yes | No | Edit | Deny |

Pairs like M04/M05 vary only the assignment relation, while M08/M09 vary only the author relation. Such pairs isolate whether a specific condition actually influences the decision.

This table is an example set, not a claim of complete policy coverage. Additional cases are needed for revoked memberships, undefined actions, missing attributes, other role combinations, and extra application access paths.

## 7. Selecting Test Data to Avoid False Passes

### 7.1. Use Existing Resources and Clearly Separate Scopes

Prepare distinct accounts and documents across at least tenants A and B. Do not use one all-powerful account for every case. Ensure "different tenant" documents actually exist, because the API might return not found before checking permissions.

In negative cases, verify fixtures via an authorized setup channel or test-state helper, not via the credentials of the restricted user themselves. Set assignment, author, and state explicitly.

### 7.2. Separate Authoritative Data from Client-Declared Data

Resource tenant and author should come from server data or a trusted source. Add cases where the client alters `tenantId`, `ownerId`, `role`, or `userId` in the body/headers to ensure those values do not override the security context or resource attributes.

If an endpoint supports tenant selection, the server must still verify membership and resource scope. A tenant ID in the URL is an input choice, not proof the caller can access that tenant.

### 7.3. Isolate and Reset State

An allow case might transition a document to `PUBLISHED`, causing a subsequent edit case to deny because the state changed. Each case needs an isolated fixture or controlled data reset. Never let execution order determine expected outcomes.

Likewise, permission caches, sessions, memberships, and asynchronous messages can cause tests to interfere with each other. Each test run must know the policy version, initial state, and how to clean up test data within the right scope.

## 8. Testing Across Layers to Cover Both Decision and Enforcement

### 8.1. Policy Unit Tests

Pass subject/action/resource/context tuples to the decision engine or function and verify `allow`, `deny`, and associated obligations. This layer suits running many combinations, boundary conditions, and global constraints.

Do not mock the permission decision itself to the expected value and call it a policy test. If an attribute source must be stubbed, stub specific input data so the real policy still evaluates the condition under test.

### 8.2. Service or PEP Integration Tests

Verify the service sends accurate info to the decision point and enforces the outcome before reading/writing data. When policy denies yet the service still persists changes, that is an enforcement bug missed by policy unit tests.

If policy returns obligations such as returning only specific fields, the service must enforce those obligations. Do not treat `allow` as permission to ignore remaining constraints.

### 8.3. API or End-to-End Tests

Use authentication mechanisms appropriate for the test environment and call real endpoints within a controlled scope. This layer verifies whether role mapping, tenant mapping, HTTP methods, security filters, and resource access match the design.

Tests using mock principals can be valuable at one layer, but do not prove the real system maps claims accurately or rejects wrong-audience tokens. Clearly document the test layer and what was replaced rather than bundling results into a claim of covering every boundary.

An authentication flow failing due to an invalid test fixture must be fixed or reported as an environment error; never count it as a passing permission-denial case.

## 9. Assertions Must Check Both Outcomes and Side Effects

### 9.1. For Allowed Cases

Verify the operation succeeds on the right target and scope. For edit, read back persisted values; for publish, check updated state and business events. For read, verify ID, tenant, and returned field set—not just status 200.

### 9.2. For Denied Cases

Verify the response matches the endpoint contract, leaks no sensitive data, and causes no protected business side effects. For write operations, you may need to verify:

- The record did not change, including version or business-meaningful state.
- No tasks, outbox messages, notifications, or unauthorized data exports were created.
- No unintended credentials, roles, or privileged sessions were issued.
- A denial audit event exists if required by design, with appropriate minimal data.

Do not vaguely require "no side effects whatsoever": security audits, metrics, or anti-abuse counters may be intentional side effects. Distinguish forbidden business effects from permitted operational evidence.

### 9.3. Data-Driven Test Case Example

```yaml
id: M09
policyVersion: document-policy-v3
subject:
  fixture: approver_author_tenant_a
  accountState: ACTIVE
action: document.publish
resource:
  fixture: assigned_draft_by_same_author
expected:
  decision: DENY
  publicResponse: forbidden_by_endpoint_contract
  businessState: UNCHANGED
  businessEvents: NONE
  securityAudit: denial_recorded
```

This schema illustrates test data only. The fixture must genuinely establish the "approver is also the author" relationship, and specific response values must follow the system's API contract. Do not infer outcomes from fixture names if initialized data is wrong.

A conceptual test sequence:

```text
given: create subject, membership, and document per case
given: verify initial state via authorized test helper
when:  execute action under subject's identity
then:  verify result per test layer
then:  re-read resource and related side effects
then:  verify control evidence without logging raw credentials
```

This is pseudocode for test design, not API calls of a specific framework.

## 10. Covering RBAC, ABAC, and Combined Conditions

### 10.1. Single Roles Are Not Enough

Test no role, unrelated roles, roles with the same name in a different tenant/scope, revoked roles, and multiple simultaneous roles. Constraints like no self-approval must hold even if another role permits a similar action.

Under the illustrative policy, adding `approver` to an author who is already an `editor` does not allow the author to self-publish. This is a critical separation-of-duties case; running each role individually would miss it.

### 10.2. Missing or Untrusted Attributes

Test unknown tenants, unsupported resource states, unverified memberships, or attribute sources returning incomplete data. Expectations must follow the policy's error-handling contract; do not assume missing data means skipping the condition.

If the engine distinguishes `deny` from `indeterminate` or `error`, test the engine's exact decision and how the PEP handles it. The PEP may block on error, but must not mislog a dependency failure as a routine policy denial if observability contracts require separation.

### 10.3. Combinatorial Scale and Risk-Based Selection

With just 4 single roles, 3 actions, 2 tenant relations, 2 assignment states, 3 document states, and 2 author relations, there are already:

```text
4 × 3 × 2 × 2 × 3 × 2 = 288 combinations before considering feasibility
```

Accounts, memberships, role combinations, sessions, and API paths are not even in this count yet. Not every combination is feasible; excluded cases require justification, while cases with the same outcome are not necessarily redundant if they test different boundaries.

Data-driven generation or combinatorial reduction can be used for lower-risk areas, provided critical invariants—tenant isolation, privileged access, and separation of duties—remain fully covered. Pairwise coverage alone does not guarantee bugs requiring three or more simultaneous conditions will be caught.

## 11. Testing Invariants and Suite Sensitivity

Some invariants for the illustrative policy:

| Invariant | Testing Meaning |
| --- | --- |
| Tenant roles do not cross into other tenants | Any action on another tenant's resource is disallowed |
| Disabled accounts perform no protected actions | Powerful roles do not override lifecycle state |
| No self-publishing | Role combinations do not break separation of duties |
| Edit only on `DRAFT` | Changing resource state can invalidate prior permissions |
| No matching grant means no allow | Detects overly broad default permissions |

Property-based tests can generate many fixtures matching an invariant. However, ensure generators do not produce only inputs the implementation already handles easily. Expectations must rely on the policy, never calling the production function itself to compute expected results for comparison.

Mutation testing can assess suite sensitivity in an appropriate environment: if a mutant temporarily removes the tenant check, author check, or state check, does any test fail? If not, current coverage may not actually verify that constraint.

This is a controlled suite-evaluation technique, not modifying policies in a live serving system. Never retain mutants or bypass mechanisms in real deployment configurations.

## 12. Commonly Overlooked Access Paths

### 12.1. Collections, Search, and Exports

Testing individual records does not prove list endpoints return only authorized records. Examine filters, pagination, search, totals, aggregations, and exports. A response might omit document contents while still leaking the existence or count of out-of-scope documents.

Collection expectations must specify the authorized dataset, not just "API succeeds." Sensitive fields and metadata must also be evaluated against application policy.

### 12.2. Bulk Operations and Parent/Child Relations

A bulk request can contain both authorized and unauthorized resources. The contract must define whether to reject the whole batch or allow partial results. Tests must verify exact atomicity, responses, and per-item changes rather than accepting any error as sufficient.

For paths like tenant/course/document, verify the document truly belongs to the stated course and tenant. Swapping a path ID must not cause the service to verify permissions on a valid parent while writing to an out-of-scope child.

### 12.3. Alternate Endpoints and Internal Paths

The same operation might have legacy routes, admin routes, different HTTP methods, background jobs, or consumers. Map the matrix to all corresponding enforcement points; hiding a UI button or checking at a gateway does not prove internal paths are protected.

For workloads acting on behalf of users, test both the workload's permissions and the designed delegation relationship. Never allow a self-declared `userId` in a message to substitute for evidence of the represented subject.

## 13. Testing Permission Changes and Time

### 13.1. Revoking Roles or Memberships

A useful test state sequence:

```text
Has permission → valid operation succeeds
  → revoked at authoritative source
  → observe state distributed per contract
  → operation with old credential/session handled properly
```

If the design includes token or cache validity windows, expectations must state the timeline and enforcement mechanism. Do not write tests demanding instant revocation when the architecture only guarantees propagation after a defined interval; nor replace expectations with an open-ended "eventually consistent" that hides revocation lag.

### 13.2. Boundary Conditions and Stability

For time-based policies, use a controllable clock at the appropriate test layer to check before, at, and after effective timestamps. In integration layers with real synchronization, wait on the condition with a bounded timeout and report non-convergence; avoid fixed sleeps as proof of synchronization.

### 13.3. Concurrent Changes

Test scenarios where permissions are revoked or resource states change between read and write. The design must specify which decision binds to which state, and whether re-checks or appropriate concurrency controls exist.

Static matrices can miss time-of-check/time-of-use bugs. Add controlled-ordering cases for high-risk actions and confirm writes cannot succeed under a decision that is no longer valid per contract.

## 14. Maintaining the Matrix as Part of the Permission Contract

Each case should have an ID linked to business rules, policy version, and test layer. When adding endpoints, roles, resource states, or tenant models, update both allowed permissions and denied boundaries.

Coverage reports should state what was covered: role-action pairs, tenant boundaries, ownership/assignment, states, role combinations, lifecycle, and enforcement paths. High code coverage does not substitute for permission-rule coverage.

When implementation and expectations diverge, consult the specification and policy owners. Never update expectations to match current output just to make tests pass. Likewise, do not copy production conditional branches into an expectation generator and treat it as an independent oracle.

Test failure details should suffice for reproduction via fixture, case ID, policy version, and observed output. Do not attach raw tokens, passwords, secrets, or real user data to test logs. Use dedicated identities and resources in the appropriate environment.

An authorization matrix test is valuable when it turns an explicit permission policy into verifiable cases. Checking allow, deny, returned data, business side effects, and lifecycle boundaries together enables the suite to catch both overly permissive grants and regressions blocking valid access.
