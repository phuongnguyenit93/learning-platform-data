# Combining Automation with Manual Testing for Business Logic

## 1. Why Can't Authorization Be Tested with a Scanner Alone?

A learning-platform API may return HTTP `200 OK` when a student views their own submission. That does not prove the API is secure: can a student read someone else's submission, can an instructor view classes outside their assigned scope, and can a graded assignment still be altered after grades are published? These questions depend on **relationships among identity, object, action, and business state**. Generic HTTP scanners rarely know those relationships automatically.

**Authorization testing** verifies that every action executes solely for the right subject, on the right resource, in the right context. Flaws occur even when users authenticate properly, tokens are valid, HTTPS works, and input validation is strong.

The **Authorization Testing** chapter of module `DEVSECOPS_SAST_DAST` focuses on combining:

- **Automated testing:** API checks, integration tests, policy tests, security regressions, authenticated DAST, and relevant SAST rules.
- **Methodical manual testing:** reviewing business rules with product owners, mapping states/relationships, forming privilege-bypass hypotheses, testing edge cases, and verifying postconditions.
- **Complementary SAST and DAST:** Semgrep/CodeQL help locate risky code paths or APIs, while OWASP ZAP observes running behavior. No single tool replaces defining **expected business permissions**.

### Learning Objectives

After this lesson, you can:

1. Distinguish **authentication** (who is logged in) from **authorization** (who may do what on which object).
2. Identify BOLA/IDOR, BFLA, and privilege bypasses across roles, tenants, properties, and states.
3. Build a decision table across `subject × action × resource × context` and translate it into automated tests.
4. Analyze a multi-step business journey to spot gaps missed by generic spiders/active scanners.
5. Design Java/Spring and API tests verifying both **HTTP responses and data postconditions**.
6. Coordinate ZAP, Semgrep, CodeQL, manual review, and regression tests in CI/CD.

## 2. Authorization Model: From Roles to Context

An authorization decision can be expressed generally as:

\[
\operatorname{Allow}(subject, action, resource, context) \in \{\mathrm{true}, \mathrm{false}\}
\]

Where:

| Component | Meaning | Example |
| --- | --- | --- |
| **Subject** | Authenticated principal, service identity, or user | Student A, Instructor G1, worker account |
| **Action** | Requested operation, beyond just HTTP method | View grade, edit submission, publish grade, export data |
| **Resource** | Concrete object being accessed or modified | Submission S42, course C7, class L1 gradebook |
| **Context** | Relationships and conditions at decision time | Ownership, assigned class, tenant, submission state, deadline |

**Never take `role=teacher` from an HTTP request as trusted identity.** Roles and claims must originate from authentication, be verified server-side, and be evaluated against policy. Even holding `TEACHER` does not prove someone teaches **every** class.

### 2.1. Models Frequently Combined

| Model | Decision Basis | Example | Limitation Alone |
| --- | --- | --- | --- |
| **RBAC** (role-based) | Permissions tied to roles | `TEACHER` can initiate grading | Does not tell which classes the instructor teaches |
| **ABAC** (attribute-based) | Attributes of subject/resource/context | Editable only when `state=DRAFT` and pre-deadline | Requires accurate, fresh attribute data |
| **ReBAC** (relationship-based) | Relationships between entities | Instructor G1 teaches course C7 | Relationships can change between requests |
| **Ownership/tenant scoping** | Bound to owner/tenant | A reads only A's submissions in tenant T1 | If a secondary API filters tenant wrongly, data still leaks |
| **Policy engine/PDP** | Centralized policy evaluation | Call `canPublishGrade(actor, submission)` | Must guarantee every enforcement point invokes policy at the right time |

In practice, systems combine models. One decision may require **right role, right class assignment, right tenant, and right submission state** simultaneously.

### 2.2. Three Design Principles

1. **Deny by default:** when permission basis is missing, reject or route to verification rather than permitting by default.
2. **Least privilege:** grant strictly required actions, resources, and scopes.
3. **Check at the point of use:** Services/Repositories must enforce permissions on **the exact resource actually read or written**—never trusting hidden frontend buttons or gateway-passed routes alone.

`@PreAuthorize` or gateway rules are helpful yet cannot replace object-level checks when policy depends on per-record ownership.

## 3. Authorization Flaw Classes to Test

| Class | Symptom | Learning-System Example | Key Test |
| --- | --- | --- | --- |
| **BOLA/IDOR** – object-level | Knowing another object's ID grants access | A reads B's `/api/submissions/S42` | A/B with known IDs and owners |
| **BFLA** – function-level | Low-privilege user calls high-privilege action | Student calls grade-publish endpoint | Student/instructor roles on same operation |
| **Cross-tenant access** | Objects from another tenant remain reachable | T1 views T2 gradebook data | A/B data across distinct tenants |
| **Business relationships** | Valid role, wrong class/assigned object | G2 edits grades for G1's class | Assigned vs unassigned instructors |
| **Field-level authorization** | User edits disallowed fields | Student injects `grade` into JSON PATCH | Verify modified fields/properties |
| **State-dependent authorization** | Permissions change across lifecycle | `GRADED` submission remains editable | Test same action in `DRAFT` vs `GRADED` |
| **Workflow bypass** | Skipping mandatory steps by calling final endpoint | Publishing unapproved grades | Direct request missing preconditions |
| **Bulk/export authorization** | Aggregate queries lack scope despite safe detail API | Exporting another full class | Compare permitted subset vs full export |
| **Asynchronous authorization** | Queues/workers act on stale claims or skip checks | Job queued by A writes class B data | Test job with real execution-time identity and state |

**One feature can exhibit multiple flaw classes.** For example, `PATCH /api/submissions/{id}` might lack ownership checks while also binding `score` from the body. Separate root causes to fix completely instead of slapping on a generic role check.

## 4. Authentication Is Not Authorization

Example:

```http
GET /api/students/202/results HTTP/1.1
Host: staging.learning.example.test
Authorization: Bearer <valid-student-A-test-token>
```

Here, student A's token may be **valid**, yet record `202` may belong to student B. The server must check permissions on **record 202 itself** and returned data. Checking only "logged in" or `hasRole("STUDENT")` fails to verify ownership.

### 4.1. Separating Control Layers

```mermaid
flowchart TD
    A["HTTP request + session/token"] --> B{"Valid authentication?"}
    B -->|"No"| C["Deny / require authentication"]
    B -->|"Yes"| D{"Role / function permitted?"}
    D -->|"No"| E["Deny per API contract"]
    D -->|"Yes"| F{"Relationship, tenant, state,\nand object permitted?"}
    F -->|"No"| E
    F -->|"Yes"| G["Service executes action"]
    G --> H["Postcondition / audit"]
```

Denials may return `403 Forbidden` or `404 Not Found` to avoid disclosing resource existence, per API contract. **The security criterion is leaking zero data and executing zero unauthorized actions**, not mandating a single HTTP status across every project.

### 4.2. Never Trust Frontend Permissions

Hiding the "Publish Grades" button in JavaScript alters presentation only, never stopping HTTP requests to the endpoint. Likewise, IDs in hidden fields or URLs confer zero ownership. Every sensitive action must be re-verified server-side.

## 5. Start from Business Policy, Not Payloads

An effective tester first asks the product owner, API designers, and developers:

- Who may create, read, update, delete, or publish this object?
- Do permissions depend on **owner, class, course, organization/tenant**, or state?
- When users switch classes, instructors lose access, or accounts lock, do stale sessions/tokens keep permissions?
- Which actions require prior approvals or strict step ordering?
- Do bulk, export, search, webhook, or worker APIs touch the same resources?
- How are authorization denials represented? May resource existence be disclosed?
- If denied, could the request still write records, emit events, send emails, or poison caches?

You do not need production secrets or real accounts to answer these. **Approved test data and synthetic accounts** suffice to build a reliable authorization matrix.

### 5.1. Expressing Policies as a Decision Table

Suppose students submit work and instructors grade courses they teach:

| Subject | Action | Resource and State | Expected Policy |
| --- | --- | --- | --- |
| Student A | View submission | A's submission, any viewable state | **Allow**, permitted fields only |
| Student A | View submission | B's submission | **Deny** |
| Student A | Edit content | A's submission in `DRAFT` | **Allow** before deadline per policy |
| Student A | Edit content | A's submission in `SUBMITTED`/`GRADED` | **Deny** or reopen-request workflow |
| Student A | Grade | Any submission | **Deny** |
| Teacher G1 | Grade | Submission in C7 taught by G1, `SUBMITTED` | **Allow** |
| Teacher G1 | Grade | Submission in unassigned course C8 | **Deny** |
| Teacher G2 | View gradebook | Class taught by G1 | **Deny**, barring explicit delegation policy |
| Test Admin | Adjust permissions | Resources within admin scope | **Allow** per functional rights, audit, extra rules |
| Guest | Access private submission | Any | **Deny** |

This is a **hypothetical policy for teaching testing**, not a universal default across learning platforms. If co-instructors or group submissions exist, add those relationships to the table.

### 5.2. Include Both Allowed and Disallowed Cases

Tests checking only `Deny` risk false security when "blocking everything passes too". Every policy requires **positive tests** confirming authorized users succeed and **negative tests** confirming unauthorized users fail. For conditional rights, add boundary tests before/after state transitions or across tenant borders.

## 6. Designing an Automatable Test Matrix

### 6.1. Each Case Is a Contextual Decision

A test case can be modeled as:

\[
T=(identity,\ operation,\ object,\ precondition,\ expected,\ postcondition)
\]

Components:

- `identity`: test account/role/tenant obtained from the test environment's real auth flow.
- `operation`: HTTP method, route, payload, and business action.
- `object`: resource ID **seeded with known owner/relationships** in fixtures.
- `precondition`: submission state, deadline, class access, feature flags, tokens.
- `expected`: allow or deny, status/body per contract.
- `postcondition`: actual data, events, permission history, or state after the request.

### 6.2. Proposed Matrix for a Submissions API

| ID | Operation | Identity / Object | State | Expected | Additional Checks |
| --- | --- | --- | --- | --- | --- |
| **AUTH-01** | `GET /submissions/{id}` | A / A's submission | `DRAFT` | Allow | Permitted fields only |
| **AUTH-02** | Same GET | A / B's submission | `DRAFT` | Deny | Zero B content leaked |
| **AUTH-03** | Same GET | Guest / A's submission | `DRAFT` | Deny | Zero A content leaked |
| **AUTH-04** | `PATCH /submissions/{id}` | A / A's submission | `DRAFT` | Allow | Title updates accurately |
| **AUTH-05** | Same PATCH | A / B's submission | `DRAFT` | Deny | B's title unchanged |
| **AUTH-06** | Same PATCH | A / A's submission | `GRADED` | Deny | Grade and submission intact |
| **AUTH-07** | `POST /submissions/{id}/submit` | A / A's submission | `UPLOADED` | Allow | State becomes `SUBMITTED` |
| **AUTH-08** | Same POST | B / A's submission | `UPLOADED` | Deny | No submit event emitted |
| **AUTH-09** | `POST /submissions/{id}/grade` | Teacher G1 / class C7 | `SUBMITTED` | Allow | Accurate grade and audit |
| **AUTH-10** | Same POST | Teacher G2 / class C7 | `SUBMITTED` | Deny | No grade written |
| **AUTH-11** | Same POST | Student A / A's submission | `SUBMITTED` | Deny | Grade unchanged |
| **AUTH-12** | `GET /courses/{id}/grades/export` | Teacher G1 / C7 | `GRADED` | Allow | C7 only, valid fields |
| **AUTH-13** | Same export | Teacher G1 / C8 | `GRADED` | Deny | No unauthorized export file |
| **AUTH-14** | `PATCH /submissions/{id}` with `grade` field | Student A / A's submission | `DRAFT` | Deny field update | No grade mass assignment |
| **AUTH-15** | `DELETE /submissions/{id}` | A / B's submission | `DRAFT` | Deny | B's record intact |
| **AUTH-16** | List read API | A / tenant T1 | T1/T2 records | Filter | Zero T2 data returned |

This matrix is **not exhaustive**. Add real-policy cases for class transfers, delegated instructors, deadlines, account locks, multi-tenancy, bulk operations, and changing permissions.

### 6.3. Avoid Meaningless Combinations

Across 10 roles, 20 routes, 5 states, and 3 tenants, a full Cartesian product yields thousands of low-value cases. Select cases so:

1. Every **permission boundary** has at least one allow and one deny case.
2. Sensitive role–resource pairs are cross-checked.
3. **State transitions** altering permissions have pre/post cases.
4. Alternate entrypoints to the same resource (detail, search, export, bulk, worker) are compared.
5. High-risk actions like PII export, grade publishing, and privilege grants take priority over low-risk fields.

Aim for **policy/risk coverage**, not raw request volume.

## 7. Manual Testing: What Automation Cannot Infer on Its Own

### 7.1. Manual Does Not Mean Ad-Hoc

Structured manual testing consists of:

1. **Understand the business:** read API contracts and approved permission specs; ask product owners about exceptions.
2. **Form hypotheses:** an action might be called directly, via swapped IDs, altered relationships, or skipped steps.
3. **Prepare fixtures:** users A/B, classes C7/C8, tenants T1/T2, records across states.
4. **Execute in scope:** invoke APIs using authorized test identities and observe responses.
5. **Verify postconditions:** inspect records, audit events, or state via approved APIs/test hooks.
6. **Record verdicts:** confirmed, suspected, false positive, coverage gap—with rationale and owner.
7. **Promote findings into regressions:** convert discovered flaws into deterministic CI tests.

### 7.2. Questions Often Missed Without Manual Analysis

| Manual Question | Why Scanners Struggle to Answer | Additional Test |
| --- | --- | --- |
| Can an instructor grade an unassigned class? | Requires knowing G1–C7, G2–C8 links | Cross-class two-role fixture test |
| Can a student edit past the deadline? | Deadlines are business policy | Test clock + matching state |
| After removing an instructor, do old tokens retain rights? | Permissions shift over time | Update relation then replay |
| Can grades publish before approval? | Requires knowing approval steps | Call final step directly in pre-approved state |
| Does export API filter tenant properly? | Response holds a dataset, not one ID | Inspect result set and row counts |
| Is a worker running post-revocation valid? | Async timing and check-time policy | Worker integration test per time-of-check policy |
| Does editing one field alter another sensitive field? | Mappers can bind hidden properties | Mass-assignment tests + DB state |

**Every answer depends on actual app policy.** Never flag a defect when product owners explicitly defined a justified privilege; equally, never accept "that's admin" without documented policy.

## 8. Business Journeys: Permissions Shifting Across Steps

### 8.1. Submission Lifecycle Model

```mermaid
stateDiagram-v2
    [*] --> DRAFT: Student creates work
    DRAFT --> UPLOADED: Upload file
    UPLOADED --> SUBMITTED: Confirm submission
    SUBMITTED --> UNDER_REVIEW: Instructor starts grading
    UNDER_REVIEW --> GRADED: Publish grade
    GRADED --> [*]
```

This is a **hypothetical** state machine. A single user's rights on the same submission evolve with state:

- `DRAFT`: owner may edit content.
- `SUBMITTED`: owner has read-only view; edits require a return workflow.
- `UNDER_REVIEW`: assigned instructor may grade yet cannot publish without approval.
- `GRADED`: grades published; edits require dedicated permissions and audits.

Testing `DRAFT` proves nothing about `GRADED`.

### 8.2. Workflow Bypass and Jumping Straight to the Final Step

A UI may hide "Publish Grade" until instructor confirmation, yet the API may accept:

```http
POST /api/submissions/S42/publish-grade HTTP/1.1
Host: staging.learning.example.test
Authorization: Bearer <teacher-G1-test-token>
Content-Type: application/json

{"grade":9.0}
```

If S42 is **unapproved** yet the API publishes the grade, that is a business-step bypass. Confirm by verifying approval policy, fixture pre-state, and whether the grade actually published.

**Checking `403` or `409` responses alone is insufficient:** writes or events might fire before returning the error. Compare pre/post states and ensure transactions/workers never cause unauthorized effects.

### 8.3. Timing Points to Consider

| Moment | Question |
| --- | --- |
| **Pre-operation** | Are permissions, role, owner, and state checked? |
| **Mid-transaction** | Could a concurrent request invalidate permission conditions? |
| **Post-operation** | Did records, events, emails, or caches mutate improperly? |
| **In queue/worker** | Who enqueued the job; should permissions re-verify at execution? |
| **Post-revoke/role change** | Do sessions/tokens and policy caches reflect changes? |

Certain race conditions require locking, conditional updates, or write-time policy re-evaluation depending on app design. State-fixture tests and concurrent integration tests provide stronger proof than code reading alone.

## 9. Automating with Java/Spring: Service-Layer Checks

### 9.1. Unsafe Example: Knowing Only That the User Is Logged In

```java
@RestController
@RequestMapping("/api/submissions")
class SubmissionController {
    private final SubmissionService service;

    SubmissionController(SubmissionService service) {
        this.service = service;
    }

    @GetMapping("/{id}")
    SubmissionDto get(@PathVariable Long id) {
        return service.findById(id);
    }
}

@Service
class SubmissionService {
    private final SubmissionRepository repository;

    SubmissionService(SubmissionRepository repository) {
        this.repository = repository;
    }

    SubmissionDto findById(Long id) {
        return repository.findById(id)
            .map(SubmissionDto::from)
            .orElseThrow(() ->
                new ResponseStatusException(HttpStatus.NOT_FOUND));
    }
}
```

If Spring Security requires only authentication on `/api/submissions/**`, any valid student can invoke `findById` with someone else's ID. This creates **BOLA/IDOR risk** absent additional checks elsewhere. This snippet intentionally omits controls and must never go to production.

### 9.2. Fixed Example: Binding Queries to Trusted Identity

Under an **owners view only their own submissions** policy, bind queries to the verified user:

```java
@RestController
@RequestMapping("/api/submissions")
class SubmissionController {
    private final SubmissionService service;

    SubmissionController(SubmissionService service) {
        this.service = service;
    }

    @GetMapping("/{id}")
    SubmissionDto get(@PathVariable Long id, Authentication auth) {
        return service.getForStudent(id, auth.getName());
    }
}

@Service
class SubmissionService {
    private final SubmissionRepository repository;

    SubmissionService(SubmissionRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    SubmissionDto getForStudent(Long id, String username) {
        Submission s = repository
            .findByIdAndStudentUsername(id, username)
            .orElseThrow(() ->
                new ResponseStatusException(HttpStatus.NOT_FOUND));
        return SubmissionDto.from(s);
    }
}

interface SubmissionRepository extends JpaRepository<Submission, Long> {
    Optional<Submission> findByIdAndStudentUsername(
        Long id, String username
    );
}
```

This assumes `Submission` holds a `student.username` relation, the API requires auth, and Spring Security supplies `Authentication` from a verified session/token. The repository matches **both ID and owner** before returning data. For instructors or admins, build **separate role-specific policies** rather than weakening this method by dropping ownership checks.

**Never accept `username` from query or body to make permission decisions.** In multi-tenant apps, add tenant predicates to queries/policies; checking owner without tenant can violate multi-tenant models.

### 9.3. Instructors: Role Alone Is Not Enough

Example policy permitting an instructor to grade:

```text
actor.role == TEACHER
AND actor teaches submission.course
AND actor.tenant == submission.tenant
AND submission.state == SUBMITTED
```

Encapsulate logic in an independently testable Service/policy. Putting `hasRole('TEACHER')` on the controller while omitting `teaches(course)` and `state` leaves horizontal privilege flaws open.

**Caveat on Spring method security:** proxy-based `@PreAuthorize` can be skipped by internal *self-invocation* via `this` in some setups. Understand proxy mechanics, actual entrypoints, and place enforcement carefully; never infer every code path is protected simply because an annotation exists.

## 10. Automating at API and Data Layers: MockMvc and Integration Tests

### 10.1. Cross-Resource Denial Test

Illustrative test using Spring Boot + Spring Security Test:

```java
@SpringBootTest
@AutoConfigureMockMvc
class SubmissionAuthorizationTests {
    @Autowired
    MockMvc mockMvc;

    @Test
    @WithMockUser(username = "studentA", roles = "STUDENT")
    void studentCannotReadOthersSubmission() throws Exception {
        // Fixture: submissionBId belongs to studentB.
        mockMvc.perform(get("/api/submissions/{id}", submissionBId))
            .andExpect(status().isNotFound());
    }
}
```

This is a **test skeleton**: projects must provide imports, fixtures, and a test database; `submissionBId` must be independent of real data. `404` reflects a hypothetical contract hiding existence; change to `403` if your API specifies it. Tests must run with **real security filters enabled**, never accidentally disabling Spring Security.

### 10.2. Self-Access Allow Test

```java
@Test
@WithMockUser(username = "studentA", roles = "STUDENT")
void studentCanReadOwnSubmission() throws Exception {
    // Fixture: submissionAId belongs to studentA.
    mockMvc.perform(get("/api/submissions/{id}", submissionAId))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.id").value(submissionAId))
        .andExpect(jsonPath("$.studentUsername").doesNotExist());
}
```

This assumes the DTO **omits** `studentUsername`. If your contract includes that field, assert against your data policy. Positive tests prevent bogus "fixes" that block every request.

### 10.3. Unauthorized Edit Tests Need Postconditions

```java
@Test
@WithMockUser(username = "studentA", roles = "STUDENT")
void unauthorizedPatchDoesNotModifyStudentBData() throws Exception {
    String before = submissionRepository.findById(submissionBId)
        .orElseThrow().getTitle();

    mockMvc.perform(patch("/api/submissions/{id}", submissionBId)
            .with(csrf())
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"title\":\"Changed by unauthorized request\"}"))
        .andExpect(status().isNotFound());

    String after = submissionRepository.findById(submissionBId)
        .orElseThrow().getTitle();
    assertThat(after).isEqualTo(before);
}
```

`with(csrf())` comes from Spring Security Test when endpoints enforce CSRF. The test expects `PATCH` to return `404` for unauthorized callers. Stateless bearer-token APIs or other setups must align CSRF/session handling with architecture.

**Important:** for write actions, a denied response does not prove **zero side effects**. Beyond DB rows, inspect emitted events, exported files, emails, or audits when applicable. When tests use transaction rollbacks, verify assertions observe accurate commit/worker boundaries.

### 10.4. Property-Based and Table-Driven Tests

Multi-role/tenant/state policies fit tabular tests well:

```text
cases = [
  (studentA, edit, submissionA, DRAFT, allow),
  (studentA, edit, submissionB, DRAFT, deny),
  (studentA, edit, submissionA, GRADED, deny),
  (teacherG1, grade, courseC7Submission, SUBMITTED, allow),
  (teacherG2, grade, courseC7Submission, SUBMITTED, deny)
]

for each case:
    arrange_authorized_test_identity_and_resource_state()
    call_api_or_policy()
    assert_decision_and_postcondition()
```

Implement via JUnit `@ParameterizedTest`, test data builders, or property-based testing. **Expected** values must derive from human-reviewed policy, never generated from the code under test—if code and generator share the same bug, hundreds of tests pass silently.

## 11. Manual Testing in Live Environments: ZAP and API Clients

### 11.1. Role of DAST

**OWASP ZAP** captures, edits, and replays requests in approved environments; spiders, API imports, passive scans, and active scans uncover numerous HTTP flaws. For business authorization:

- ZAP helps **collect endpoints**, observe tokens/cookies, statuses, redirects, and responses, and issue probe requests.
- Custom scripts or API scenarios swap **accounts, object IDs, methods, and state fixtures** per defined policy.
- Humans still supply **who owns A/B, who teaches G1/G2, and which actions are permitted**.
- A generic active scan **never guarantees** BOLA, cross-class escalation, or approval-bypass coverage.

### 11.2. Organizing Manual Verification

1. Confirm scope and authorized test accounts A/B/G1/G2.
2. Seed fixtures: B's submission S42 in `DRAFT` and A's submission S43 in `SUBMITTED`.
3. Send valid requests as the owner to confirm baseline and expected response.
4. Send the **matching request** using an unauthorized identity; keep method/route fixed while swapping identity or ID per test plan.
5. Read back state via an authorized channel; confirm zero unauthorized side effects.
6. Repeat across alternate business states or peer users in different classes/tenants.
7. Archive evidence scrubbed of credentials and sensitive data; confirm findings only with full proof.

Never use real accounts, stolen cookies, production IDs, or irreversible mutations. **Active scans can cause side effects**; write authorization probes need fixtures, request caps, and recovery plans.

### 11.3. Minimum Request Pair Example

```http
GET /api/submissions/S42 HTTP/1.1
Host: staging.learning.example.test
Authorization: Bearer <student-B-test-token>
```

Expected: B views S42 if policy permits.

```http
GET /api/submissions/S42 HTTP/1.1
Host: staging.learning.example.test
Authorization: Bearer <student-A-test-token>
```

Expected: A is denied and receives zero B data. If both requests return a login page due to expired sessions, that is a **coverage/authentication failure**, not proof of sound authorization.

### 11.4. Variants Often Found Only by Asking Manual Questions

| Variant | Security Question | Data to Verify |
| --- | --- | --- |
| Swap path ID | Can A read/edit B's resource? | Real owners of sample IDs |
| Swap JSON body ID | Does API trust client-sent owner/resource ID? | Executed ID and DB record |
| Add `role` or `tenantId` in body | Mass-assigned or trusted wrongly? | Actual subject and permitted fields |
| Send action before prior steps | Approval/state-machine bypass? | Pre/post state |
| Replay after role change | Are stale permissions improperly cached? | Revocation time and new-request policy |
| Export/search/bulk | Do results mix out-of-scope records? | IDs and tenants of every row |
| Concurrent/repeated requests | Race between permission check and write? | Conditional updates, transactions, audits |

Run every variant strictly **against approved targets** based on real business contracts, never spraying arbitrary IDs outside test accounts.

## 12. SAST: How Do Semgrep and CodeQL Help Authorization Testing?

### 12.1. Strengths and Limits

| Technique | What It Supports | What It Cannot Prove Alone |
| --- | --- | --- |
| **Semgrep pattern rules** | Flag controllers/endpoints to inspect, raw `findById` calls, broad annotations | That every `findById` lacks authorization; Service may guard elsewhere |
| **Semgrep taint rules** | Trace input to sinks per configured rules/sources/sinks | Unmodeled class assignments, tenants, or business states |
| **CodeQL data flow/queries** | Track variables across Controller–Service–Repository to spot missing check patterns | Custom ReBAC/ABAC product policies |
| **Security code review** | Inspect policy services, transactions, caches, query filters, alternate paths | Runtime behavior on a specific deployment |
| **DAST/API tests** | Verify live role/fixture behavior on staging | Every code path, worker, and internal state without observability |

Never write a rule matching `repository.findById($ID)` and give it high severity as confirmed BOLA. Valid code often checks permissions in Services or before/after; conversely, owner-scoped queries missing tenant checks can still violate policy.

### 12.2. Review-Prompt Semgrep Rule

```yaml
rules:
  - id: java.spring.repository-findbyid-review
    languages: [java]
    severity: INFO
    message: >-
      Review whether object-level authorization is enforced before
      returning or modifying the resource loaded by ID.
    metadata:
      category: security
      technology: [java, spring]
    pattern: $REPO.findById($ID)
```

This rule marks a **review checkpoint**, not a confirmed bug. It fires false positives on non-sensitive objects or properly guarded code, while **missing** `getReferenceById`, native SQL, custom queries, caches, service wrappers, and non-JPA endpoints. Before production CI adoption, verify Semgrep version syntax, tune rules, and test positives/negatives.

Example exploratory command on an authorized repo:

```bash
semgrep scan --config rules/java-authorization-review.yml \
  --json --output semgrep-authz-review.json .
```

`rules/java-authorization-review.yml` is a **hypothetical path once the learner saves the rule**. For CodeQL, build a Java database covering exact modules, select needed query suites, and record coverage limits. SAST surfaces risky code spots to **guide manual/API test selection**, never defining business policy on its own.

### 12.3. Source-to-Object Analysis Flow

```text
HTTP GET /api/submissions/{id} [client-supplied id]
  ↓
Spring Controller @PathVariable id
  ↓
SubmissionService.get(id)
  ↓
Repository.findById(id)
  ↓
SubmissionDto / response

Mandatory questions:
  1. Who is the authenticated subject?
  2. Who owns id, and in which tenant/class?
  3. At which step is policy evaluated?
  4. Does response expose fields outside permissions?
  5. Do alternate paths (export, bulk, queue) enforce the same policy?
```

Taint analysis tracks the ID from the request, yet **an untrusted ID alone does not equal BOLA**: what decides is whether policy permits the caller to access that target object.

## 13. Structuring a Manual Test Session Ready for Automation

### 13.1. Preparation

For the sample system, set up:

- Students A and B with defined classes/tenants; each holding a submission in `DRAFT`.
- Teacher G1 managing course C7 and G2 not managing C7.
- One submission in `SUBMITTED`, one in `GRADED`.
- Detail, update, export, and grade-publish APIs.
- Approved test hooks/APIs to read state and audits.
- ZAP/API client scoped strictly to staging with fixture restore support.

### 13.2. Execution Passes

| Pass | Objective | Actions | Evidence to Capture |
| --- | --- | --- | --- |
| **1 – Baseline** | Confirm valid requests | Owner reads/edits within rights | Response, state, timestamp, test ID |
| **2 – Horizontal access** | Same role, different owner | Student A calls B's ID | Denial, zero leaked data/side effects |
| **3 – Vertical access** | Different roles | Student calls Teacher action | Denial, grades unchanged |
| **4 – Relationship** | Same role, different class | G2 calls G1's class resource | Denied per policy |
| **5 – State** | Permissions change by state | Edit while `GRADED` | Grades/content unchanged against policy |
| **6 – Alternative path** | Flaws on secondary endpoints | Use export/bulk instead of detail | Zero out-of-scope records returned |
| **7 – Revoke** | Permissions expired | Remove G1 from C7 then replay | Decision reflects revocation per policy |
| **8 – Async** | Execution-time permissions | Enqueue job then change state/role | Worker outcome aligns with policy |

### 13.3. Recording Cases for Regression Automation

Each scenario needs:

```yaml
case_id: "AUTH-05"
asset: "learning-api-example"
environment: "staging"
commit: "commit-under-test"
actor: "student-A-test"
action: "PATCH /api/submissions/{id}"
resource: "submission-owned-by-student-B"
precondition:
  state: "DRAFT"
  owner: "student-B"
expected:
  decision: "deny"
  response_contract: "403-or-404-as-approved"
  side_effect: "none"
observed:
  request_ref: "sanitized-request-reference"
  response_ref: "sanitized-response-reference"
  state_check: "pending"
classification: "needs-investigation"
coverage:
  authenticated: true
  request_exercised: true
  postcondition_verified: false
owner: "appsec-backend-team"
```

This template **is not a real finding**. Never write passwords, session IDs, bearer tokens, or real profiles into artifacts. Once `state_check` is verified, update status and add assertions to automated tests; never mark verified from HTTP status alone without postconditions.

## 14. What Manual Review Should Check Before Fixing Code

### 14.1. Locate the True **Policy Enforcement Point**

Multiple paths can touch the same record:

```text
GET /api/submissions/{id}          -> SubmissionService.get()
PATCH /api/submissions/{id}        -> SubmissionService.update()
GET /api/courses/{id}/submissions  -> SubmissionService.list()
GET /api/courses/{id}/export       -> ExportService.generate()
POST /api/submissions/bulk         -> BatchService.process()
queue: submission.review.requested -> ReviewWorker.handle()
```

Fixing `get()` while leaving `export()` leaking another tenant's data leaves authorization broken. Build an **operation catalog** and enforce a reusable policy in Service/Repository, backed by tests on every entrypoint.

### 14.2. Avoid Checking Permissions on One Resource and Using Another

Checking permissions on ID A and then acting on ID B from the body or a temporary variable is a trust-boundary bug. For bulk ID lists, check **every object** before returning/writing, and define mixed-batch semantics (reject whole batch vs return only permitted objects).

### 14.3. Race Conditions and TOCTOU

If a Service:

1. reads `SUBMITTED` state;
2. checks whether the user may grade;
3. waits on a slow processing step;
4. writes the update;

then another request could reassign the instructor or change state in between. Depending on policy, apply **transactions, locking, or conditional updates re-checking invariants at write time**. Concurrent tests with synthetic data verify this better than sequential single requests.

### 14.4. Field Permissions and DTOs

Use input DTOs with explicit field allowlists rather than binding entities containing `ownerId`, `tenantId`, `published`, and `score`. Still, **DTOs do not replace authorization**: even when `title` is editable, verify the subject holds permission in the current state.

## 15. Handling False Positives, False Negatives, and Coverage Gaps

### 15.1. Classification Table

| Scenario | Appropriate Verdict | Evidence Required |
| --- | --- | --- |
| Semgrep flags `findById` lacking auth, yet Service verifies ownership pre-return | Likely **false positive** of overly broad rule | Code path and A/B cross-checks |
| CodeQL misses business bug lacking class-relation check | Likely **coverage gap** in query/model | Was the rule designed for class policies? |
| API test confirms A reads B's data | **True positive / confirmed authorization flaw** | A identity, B ownership, response, fixture data |
| ZAP shows 0 alerts while scanning solely as admin | **Coverage gap**, not TN | Unexecuted role/route matrix |
| `PATCH` returns `403` yet DB mutated | **Impactful defect**, despite denied status | Pre/post state, audit/transaction |
| A/B tests fail to hit route due to expired session | **Blocked/incomplete**, no authz verdict | Auth healthcheck, whether request reached handler |
| Verified finding temporarily accepted by team | **Risk accepted**, not FP | Approval, owner, expiry, compensating controls |

SAST tools are not expected to deduce all business policies from code alone. Label a **rule false negative** strictly when a rule aimed at that defect class within scope missed a ground-truth case. A SQL-injection rule not reporting BOLA is normal.

### 15.2. Triage Process

1. Pin the finding to exact commit/build, environment, endpoint, and test account.
2. Confirm **expected policy** with docs/product owner, clarifying valid exceptions.
3. Inspect authenticated subject, resource, relationships, tenant, and state pre-action.
4. Read authorization and data-access code; compare with live requests/responses.
5. Verify postconditions, not solely HTTP status codes.
6. Classify as `confirmed`, `false_positive`, `not_applicable`, `needs_investigation`, or `coverage_gap`.
7. Assign owner, fix, and regression tests; re-run against the fixed build.

**Never** mark FP merely because an action runs on an "internal system", requires login, or works for an admin account. Correctness depends strictly on the **tested subject and object context**.

## 16. Blending Automation and Manual Work in CI/CD

### 16.1. Distinct Responsibilities Per Stage

| Stage | Automated Checks | Human Involvement |
| --- | --- | --- |
| **API design** | Schema/contract linting and endpoint inventory | Agree on roles, ownership, tenants, states, exceptions |
| **Pull request** | Semgrep/CodeQL SAST, unit/policy tests, MockMvc positive/negative tests | Review policy changes and new permission boundaries |
| **Build/integration** | DB fixtures, bulk/export tests, service-layer authz, concurrency where needed | Inspect non-API paths or hard-to-model states |
| **Post-staging deploy** | Context-scoped ZAP DAST, API regressions with A/B/G1/G2 | Business exploratory testing, anomaly investigation |
| **Pre-release** | Compare coverage vs prior release, high-risk tests, quality gate | Approve exceptions, assess impact and untested cases |
| **Post-release/scheduled** | Re-run tests against new configs, regression checks | Review policy shifts across products and orgs |

### 16.2. Meaningful Coverage Metrics

| Metric | Right Denominator | What Must Not Be Inferred |
| --- | --- | --- |
| **Role–object coverage** | Policy-approved permission pairs | All URLs are secure |
| **State transition coverage** | Defined critical state transitions | Zero concurrency/timing bugs remain |
| **Alternative-entry coverage** | Enumerated detail, list, export, bulk, worker paths | Scanner understood full business logic |
| **Verified negative cases** | Denied cases with assertions and postconditions | Zero flaws outside tested set |
| **Policy regression stability** | Cases verified across changes | Compliance with un-updated new policies |
| **Scan health** | Expected modules, roles, and endpoints executed | Zero alerts equals "whole system safe" |

If 40 of 50 cases have assertions and evidence, report **80% coverage of the 50 approved cases**. Never report "the app is 80% secure", since the denominator covers only designed tests rather than all risk. Prioritize unrun high-risk cases instead of padding counts with trivial ones.

### 16.3. Three-Dimensional Quality Gate

```mermaid
flowchart TD
    A["PR / staging security assessment"] --> B{"Tools + tests ran full scope?"}
    B -->|"No"| C["Coverage incomplete / tool error\ndo not report PASS"]
    B -->|"Yes"| D{"Critical policy cases have assertions?"}
    D -->|"No"| E["Coverage gate incomplete\nowner + plan to add"]
    D -->|"Yes"| F{"Any verified finding\nviolating policy?"}
    F -->|"Yes"| G["Security FAIL\nfix code / policy and retest"]
    F -->|"No"| H["PASS within approved scope"]
```

A finished ZAP scan can still miss roles or states; a finished CodeQL run can still omit modules or policies beyond query scope. CI must never go green solely from `0 findings`. When policy grants exceptions, record owner, rationale, expiry, and compensating controls.

### 16.4. Closing the Loop from Manual Findings to CI

Good practice lifecycle:

```text
Manual exploratory test
    ↓ uncovers broken authorization
Create case with precondition + postcondition
    ↓
Write API/integration regression test
    ↓
Fix policy/Service/Repository
    ↓
Run allow and deny tests
    ↓
Verify via DAST on staging + SAST on code
    ↓
Record results, coverage, and owner in CI
```

Avoid reducing manual testing to a checkbox signed "tested". The greatest value of manual review is **discovering new hypotheses and edge cases** to encode into CI regressions so future changes catch issues early.

## 17. Synthesis Case Study: Gradebook Export and Result Publishing

### 17.1. Context

A hypothetical learning platform has:

- Student A in tenant T1, course C7; Student B in T1, course C8.
- Instructor G1 teaches C7; Instructor G2 teaches C8.
- `GET /api/courses/{id}/grades/export` lets assigned instructors export grades.
- `POST /api/courses/{id}/grades/publish` allows publishing grades only after approval.
- A worker consumes `grades.export.requested` events and generates download files.

A ZAP scan running under G1 tested only C7 and emitted zero alerts. Exporting C8 was never tested, worker behavior after revoking G1 from C7 is untested, and publishing was tested only post-approval.

### 17.2. Manual Analysis Steps

1. **Ask policy:** must G1 teach C7 at **request time** only, or also at **worker execution time**? Do exported files carry expiry and fixed recipients?
2. **Map states:** `DRAFT → REVIEWED → APPROVED → PUBLISHED`; at which step does publish permission activate?
3. **Build decision table:** G1–C7 allow, G1–C8 deny; G2–C8 allow; Student–export deny; unapproved state–publish deny.
4. **Seed fixtures:** synthetic grade rows for C7/C8; deletable audit events and test export files.
5. **Run checks:** API tests per pair; for async jobs, poll results within bounded timeouts.
6. **Verify postconditions:** exported file contains zero C8 rows when G1 holds only C7; zero publish events fire when unapproved.
7. **Inspect code:** do services/workers enforce tenant/relationship at point of use; are download links bound to the right owner?

### 17.3. Defects Potentially Exposed

| Symptom | Risk Type | How to Verify |
| --- | --- | --- |
| G1 exports C8 gradebook | Flawed class/tenant relationship permission | Compare returned data vs G1–C8 link |
| Student invokes publish API | BFLA/vertical privilege escalation | Exact role and publish postconditions |
| G1 publishes unapproved grades | Workflow/state authorization | `REVIEWED` fixture, post-request state |
| Export file holds other tenant's data | Cross-tenant data leak | Inspect entire result set, not just HTTP 200 |
| Worker builds file after access revoked | Asynchronous check-time policy | Execution-time policy, inspect job and audit |
| Denied response yet event emitted | Side effect before deny | Staging data/queues/audits |

**Note on asynchronous permissions:** there is no universal rule that workers must *always* re-check permissions if jobs were validly accepted before rights changed. Policy must define semantics—check at request time, execution time, or both—and enforcement + tests must match the approved decision.

### 17.4. Closing the Automation Loop

After the manual session:

- Convert G1/C7, G1/C8, Student/publish, and unapproved/publish cases into stable fixture-backed tests.
- Add assertions over exported file contents and audits/events, not just status codes.
- Run SAST across export services, repository filters, and worker handlers; never close findings merely because `@PreAuthorize("hasRole('TEACHER')")` exists.
- Re-verify via staging API tests and update the CI coverage dashboard.
- Document all exceptions, accepted risks, and untested scope.

## 18. Practice Exercise

**Scenario:** `PATCH /api/assignments/{id}` allows assigned instructors to change the due date before an assignment locks. One automated test shows Teacher G1 updating Assignment A in course C7. Meanwhile, a ZAP active scan finishes with `0 High alerts`.

Answer:

1. **Do these two results prove authorization is secure?** No. Only one allow path was verified; zero negative cases ran.
2. **Which additional identities need testing?** Student, guest, Teacher G2 not assigned to C7, cross-tenant teacher, and admin per policy.
3. **Which states need testing?** Open assignment, past due date, locked, and any state changing business permissions.
4. **Which postconditions matter?** Due date and related fields remain unchanged under unauthorized callers; zero unauthorized events emitted.
5. **Why not just swap `id` with an arbitrary ID?** Known fixtures, owner/tenant, and state are required to draw conclusions; never probe out-of-scope data.
6. **How do Semgrep/CodeQL help?** They highlight where code reads IDs, invokes policies, mutates entities, or misses scope; they do not define full Teacher–Course policy themselves.
7. **After manual testing finds G2 can edit A, what next?** Verify policy and postconditions, add a failing regression test on the buggy build, fix enforcement, re-run positive/negative tests and DAST/API tests.
8. **What if ZAP sees only `302` to login when running as G2?** That is a **coverage/authentication blocker**, not evidence G2 was blocked by object authorization.

## 19. Authorization Testing Sign-Off Checklist

- [ ] Clear `subject × action × resource × context` policy confirmed by product or system owner.
- [ ] Seeded A/B test data, assigned/unassigned instructors, tenants, and critical states.
- [ ] Roles go beyond coarse admin/user; relationship and object permissions covered.
- [ ] Positive and negative tests exist for every critical permission boundary.
- [ ] Multi-step journeys, approvals, and state transitions carry explicit preconditions.
- [ ] Detail, search, list, export, bulk, and worker APIs assessed separately by risk.
- [ ] Client-sent roles, owners, or tenants from body/query never trusted for decisions.
- [ ] Services/Repositories check permissions on **the actual resource used**, not just routes or UI.
- [ ] Tests verify both HTTP status/body and DB, event, audit, and export postconditions where relevant.
- [ ] Spring Security tests never silently disable filters/policies; MockMvc and integration tests use realistic contexts/fixtures.
- [ ] ZAP/DAST reached target endpoints with exact test accounts inside approved staging scope.
- [ ] Semgrep/CodeQL SAST used as code-review leads, never equating syntactic patterns with confirmed BOLA.
- [ ] False positives, true positives, not-applicable, and coverage gaps classified with evidence.
- [ ] Tests cover post-release changes to roles, courses/tenants, deadlines, and states.
- [ ] For queues/workers, permission check-time policy is defined and tested.
- [ ] Race/TOCTOU and caching impacts evaluated when permissions change.
- [ ] CI/CD separates scan failures, coverage gaps, suspected leads, and verified authorization defects.
- [ ] Key manual findings converted into regression tests with owners and passing re-runs.
- [ ] Logs/reports hold strictly sanitized evidence—zero tokens, real PII, or live session IDs.

**Key Takeaway:** Trustworthy authorization testing never starts by scanning as many URLs as possible; it starts by understanding **who may do what, on which object, and under which conditions**. Manual testing uncovers business assumptions, relationships, and states that scanners cannot infer; automation turns those assumptions into repeatable test cases. Combining Spring/API regression tests, ZAP, and Semgrep/CodeQL exposes policy-vs-behavior drift, cuts false positives, and drives evidence-backed security gates in CI/CD.
