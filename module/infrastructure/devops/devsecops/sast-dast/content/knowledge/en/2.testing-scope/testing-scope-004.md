# Translating Security Requirements into Verifiable Criteria

## 1. From “Secure Application” Wishes to Answerable Questions

In DevSecOps, requirements like “the API must be secure,” “no SQL Injection,” or “only authorized users may view orders” are starting points, not enough to build a test plan. Without specifying **target objects, behaviors, conditions, and expected outcomes**, developers and testers can interpret the same statement differently. In that case, both SAST (static application security testing) and DAST (dynamic application security testing) easily generate many alerts but little evidence to conclude whether the requirement is satisfied.

A **verifiable security criterion** is a statement concrete enough for someone else to reproduce the check, observe the result, and decide **pass, fail, or insufficient evidence**. Criteria can be verified via automated tests, code analysis, observing the running application, configuration checks, or manual review. Not every requirement can be fully verified by a single tool alone.

Example:

> Initial requirement: “Users must not view other users' orders.”
>
> Verifiable criterion: “In the staging environment, when customer account A sends `GET /api/orders/{id}` with an order ID belonging to customer B, the API must return `404` per the API contract, return no order B details, and mutate no data. When A requests A's own order, the API returns `200` with permitted display fields.”

Here we can create two accounts, two orders, and two HTTP requests, verifying **status codes, response bodies, and data state**. Returning `404` to avoid disclosing order existence is simply a decision in this **illustrative API contract**; another system might specify `403`, provided the policy is documented and tested consistently.

After this lesson, learners should be able to:

- Turn a broad security requirement into observable criteria with clear conditions and pass thresholds.
- Define testing boundaries, priorities, test data, and accounts to prepare.
- Select appropriate evidence from **Semgrep/CodeQL (SAST)**, **OWASP ZAP (DAST)**, API tests, and manual review.
- Design a traceability matrix linking risks to requirements, test cases, results, and defects to fix.
- Place high-value verifications into CI/CD and handle ambiguous results and false alerts without missing risks.

## 2. Distinguishing Requirements, Criteria, Test Cases, and Evidence

These concepts are related but not synonymous:

| Element | Question Answered | Example for the Order API |
|---|---|---|
| **Asset / risk** | What needs protection? What could go wrong? | Order data could be accessed by another user |
| **Security requirement** | Which property must the system guarantee? | Customers may only access orders they own |
| **Security acceptance criterion** | When can we say the requirement is met? | A accessing B's order is denied with no data leaked; A reading A's order succeeds |
| **Test case** | Which concrete actions produce evidence? | Send a request with A's token to B's order ID; inspect the response |
| **Evidence** | What shows the check was performed? | Test result, sanitized request/response, commit, environment, timestamp |
| **Decision** | Is the outcome accepted? | PASS, FAIL, BLOCKED, or NEEDS_REVIEW with justification |

A **matching SAST rule** or **DAST alert** is merely a finding to investigate. It is not automatically equivalent to a verified test case, nor does it prove an entire security requirement passed or failed. Conversely, having zero alerts does not mean every flow and access privilege has been covered.

### 2.1. Suggested Structure for a Criterion

You can write criteria following this template:

**In [environment/version], given [role, data, and initial state], when [action or input], the system must exhibit [observable behavior] within [threshold/measurement condition] and must store [evidence type].**

To make the criterion actionable, add these attributes:

| Attribute | Details to Clarify |
|---|---|
| **Identifier** | `SEC-AC-01`, `SEC-IN-02` to link with requirements, commits, and defects |
| **Scope** | Endpoint, screen, component, code branch, role, environment |
| **Threat / property** | E.g., unauthorized access, injection, data leakage; confidentiality/integrity/availability |
| **Preconditions** | Test data, accounts, session state, build, active dependencies |
| **Check method** | SAST, DAST, integration test, review, or a combination of techniques |
| **Oracle** | Concrete expected outcome: status, headers, payload, state, events, code path |
| **Pass/fail criteria** | Decision conditions, permitted exceptions, and approver |
| **Traceability** | Report file, case ID, timestamp, commit SHA, environment, and assignee |

An *oracle* is the basis for deciding whether a result is right or wrong. Without an oracle, saying “ZAP scan finished” only indicates scanning occurred—not whether the application satisfies security policy.

## 3. Process for Turning Requirements into Criteria

```mermaid
flowchart LR
    A[Business requirements and assets] --> B[Analyze risks and trust boundaries]
    B --> C[State security requirement]
    C --> D[Write observable criteria]
    D --> E[Choose SAST, DAST, and supporting tests]
    E --> F[Prepare data, environment, oracle]
    F --> G[Run verification and collect evidence]
    G --> H{Results sufficiently reliable?}
    H -- Not yet --> I[Clarify scope or add tests]
    I --> D
    H -- Yes --> J[PASS, FAIL, or controlled exception]
```

### Step 1 — Identify Assets and Impactable Surfaces

List data, features, and components needing protection: account details, orders, tokens, payment APIs, admin tools, file uploads, and inter-service communications. Identify who is permitted access, from where, and under what conditions. Distinguish the **tested surface** from the **surface not yet testable**.

For instance, `/api/orders/{id}` serves logged-in customers; `/api/admin/orders` serves operations staff. The same `200` status may be valid for one role and a critical bug for another.

### Step 2 — Tie Requirements to Concrete Risks

From a goal like “secure order data,” ask specific questions: can another user read it; do expired tokens still work; does user input reach SQL statements through an unsafe path; can cookies leak over unencrypted connections?

Prioritize by **impact, likelihood, exposure, data sensitivity, and business criticality**. You can reference OWASP ASVS or OWASP Top 10 as sources of control categories, but select the version and content appropriate to your system; those lists do not replace actual product requirements.

### Step 3 — Write Criteria with Observable Outcomes

Replace unquantifiable terms such as *strong enough*, *good*, *secure*, or *unhackable* with testable behaviors. For rate-limiting or performance-related criteria, define units, time windows, counting start points, and data reset mechanisms.

| Hard-to-Verify Statement | Verifiable Criterion |
|---|---|
| “API has good security” | Every endpoint reading private data in the scope list must reject requests without a token per the API contract and return no private content |
| “No SQL Injection” | Paths from HTTP input to SQL calls in code scope must be reviewed for parameterization; API tests with malformed data must not expose SQL errors or return out-of-scope data |
| “Login session is secure” | Session cookies in HTTPS login responses must include `Secure`, `HttpOnly`, and `SameSite` settings per product policy |
| “Brute-force password protection” | Per example policy, starting from the sixth failed login within a 60-second window for the same test account, the system must apply the defined rate-limit response and log an event without the password |
| “No sensitive data leaked” | Authentication error responses and application logs in test cases must not contain raw tokens, passwords, or personal information listed in policy |

Values like **6 attempts / 60 seconds** are **assumptions of an illustrative product**, not universal security thresholds. Real thresholds must come from threat modeling, business needs, load tolerance, and denial-of-service risks to legitimate users.

### Step 4 — Choose Evidence-Generation Methods

A single criterion may require complementary checks. For example, SAST helps trace data paths to SQL, but only DAST or integration tests reveal how the running API actually responds. Authorization bugs require test cases across distinct roles and resources; running ZAP Baseline without test accounts is insufficient.

### Step 5 — Define Statuses and Exception Handling

Teams must agree on exact definitions:

- **PASS**: the test ran within the intended scope, all mandatory oracles succeeded, and valid evidence exists.
- **FAIL**: behavior violating the criterion was observed with reproducible evidence.
- **BLOCKED**: the check could not execute due to missing environment, accounts, data, permissions, or tools.
- **NEEDS_REVIEW**: alerts or conflicting results exist without enough information to conclude.
- **ACCEPTED_RISK**: an exception approved by an authorized party with rationale, limits, and a review date; **never record as PASS**.

## 4. Traceability Matrix: Linking Requirements to Tests

A **requirements traceability matrix** helps spot requirements without tests, tests unattached to concrete risks, or alerts mistaken for full criteria. Below is a template for a web application with an order API:

| ID | Requirement / Risk | Summarized Verifiable Criterion | Primary Technique | Required Evidence |
|---|---|---|---|---|
| `SEC-AC-01` | Unauthorized order access | A reading B's order is denied without data leak; A reading A's order succeeds | API integration test, session-aware DAST | Request/response, test result, data owned by A/B |
| `SEC-AUTH-02` | Using invalid tokens | Missing, tampered, or expired token → rejected per API contract | API test, DAST | Status, payload, sanitized logs |
| `SEC-INJ-03` | Untrusted data reaching SQL | Queries in sensitive flows use parameterization; malformed input causes no leaks | Semgrep/CodeQL, API test | Rule/result, source–sink, abnormal input tests |
| `SEC-SES-04` | Unprotected session cookies | HTTPS cookies carry attributes per session policy | DAST, config inspection | `Set-Cookie` header with session value masked |
| `SEC-ERR-05` | Info leakage in errors | `4xx`/`5xx` errors in defined cases return no stack trace, secret, or internal SQL | API test, DAST | Sanitized responses, matching log markers |
| `SEC-RATE-06` | Automated password guessing | After configured failed attempts, rate-limit policy activates and recovers properly | Dynamic integration test | Counter, timestamp, response, recovery state |
| `SEC-LOG-07` | Missing audit trail on denied access | Critical access denials carry correlation IDs without raw tokens | Integration test, log review | Event ID, redacted logs |
| `SEC-CFG-08` | Insecure HTTP configuration | In-scope HTTPS endpoints return required security headers | ZAP, config test | Actual headers, URL, deployment version |

Not every project needs exactly these eight requirements. Selection must reflect **architecture, data, risk level, and API contracts**. The matrix is a living document: whenever endpoints, roles, session mechanisms, or security requirements are added, update the relevant rows and test cases.

## 5. Complete Example: Authorization Criteria for an Order API

### 5.1. Defining Scope and Test Data

Suppose an e-commerce service exposes `GET /api/orders/{id}`. The tested scope is the **build deployed to staging** with synthetic data, involving two independent customers:

| Resource / Session | Owner | Illustrative Value |
|---|---|---|
| Token `customerA` | Customer A | Valid token for A, generated by fixture |
| Token `customerB` | Customer B | Valid token for B, generated by fixture |
| Order `orderA` | Customer A | Fixture-created ID, no hard-coded real data |
| Order `orderB` | Customer B | Fixture-created ID, no hard-coded real data |

Specify further: the endpoint requires authentication, customers cannot read other customers' orders, accounts A/B share the same privilege tier, and read requests must not alter order state. Admin endpoints get a **separate authorization matrix**; never infer admin permissions from customer test results.

### 5.2. Writing Criteria and Test Cases

`SEC-AC-01` can be expressed as Gherkin scenarios:

```gherkin
Feature: Customer order read permissions

  Background:
    Given staging has customers A and B
    And orderA exists owned by A
    And orderB exists owned by B

  Scenario: Customer reads their own order
    When A sends GET /api/orders/{orderA} with a valid token
    Then the API returns 200
    And the response contains only permitted details of orderA

  Scenario: Customer cannot read another customer's order
    When A sends GET /api/orders/{orderB} with a valid token
    Then the API returns 404 per API contract
    And the response contains no data of orderB
    And orderB is not modified

  Scenario: Unauthenticated user cannot read an order
    When GET /api/orders/{orderA} is sent without a token
    Then the API returns 401
    And the response contains no data of orderA
```

From these scenarios, you can write HTTP-level automated tests. The Python pseudocode below uses fixtures to reduce reliance on static data:

```python
def test_customer_cannot_read_other_customer_order(api, fixture):
    token_a = fixture.token_for("customerA")
    order_b = fixture.order_for("customerB")
    before = fixture.read_order_state(order_b.id)

    response = api.get(
        f"/api/orders/{order_b.id}",
        headers={"Authorization": f"Bearer {token_a}"},
    )

    assert response.status_code == 404  # Illustrative API contract
    assert order_b.private_marker not in response.text
    assert fixture.read_order_state(order_b.id) == before
```

This is **conceptual pseudocode**, not an immediately runnable test: `api` and `fixture` are interfaces implemented by your project. For stronger coverage, assert all sensitive fields listed in policy, not just a single marker string. You must also check **order listing, invoice downloading, updating, and deleting** if those APIs exist; one passing GET endpoint does not prove the entire authorization mechanism is secure.

### 5.3. Generating Decision-Grade Evidence

A passing result record might look like:

```yaml
criterion_id: SEC-AC-01
environment: staging
build_ref: "<commit-sha>"
test_case: customer_cannot_read_other_customer_order
test_data: "fixture-set-2026-12"
expected: "404; no orderB data; no state change"
observed: "404; no orderB data; no state change"
result: PASS
evidence: "<private-ci-artifact-reference>"
```

Strings inside `<...>` are **placeholders for pipeline-supplied values**. Never put real tokens, PII, or full sensitive responses into public reports. A `PASS` here applies only to the **recorded test case, build, and scope**—it does not affirm that every order access path is secure.

## 6. Example Combining SAST and DAST for SQL Injection Prevention

The initial requirement “No SQL Injection” is too broad to verify with a single scan. Split it into two criterion layers:

1. **Code criterion (`SEC-INJ-03A`):** SQL call sites within the order API scope must use parameterization for request-derived values, or an equivalent verified mechanism; no new paths exist from HTTP data sources to unsafe query execution points under the chosen rule set and scope.
2. **Behavioral criterion (`SEC-INJ-03B`):** against defined valid, invalid, and anomalous inputs on staging, the endpoint must reject malformed data per the API contract, return no unauthorized data, and expose no SQL, stack traces, or secrets in responses.

Example of a risky code pattern:

```js
// Unsafe example: userId is interpolated directly into SQL syntax.
const result = await db.query(
  `SELECT id FROM users WHERE id = ${req.query.userId}`
);
```

An appropriate fix using a PostgreSQL driver supporting placeholders:

```js
// Separate request values from query syntax.
const result = await db.query(
  'SELECT id FROM users WHERE id = $1',
  [req.query.userId]
);
```

The software still needs to validate **types, value ranges, and access permissions** per API design. Parameterizing queries addresses a major risk but does not replace other controls.

### 6.1. What Evidence Does SAST Produce?

With **Semgrep** or **CodeQL**, record the repository, commit, code paths, analysis rules or queries, tool version, and language scope. A result may trace a flow from `req.query.userId` to `db.query()` or match a suspicious string-concatenation pattern. However, actual detection capability depends on **rule sets, configuration, and how well the tool models libraries**.

Illustrative command when Semgrep CLI is installed:

```bash
semgrep scan --config auto --json --output semgrep-report.json .
```

In CI, manage rule sets and config changes deliberately so results are reproducible. **Do not make “0 findings across the whole project” the sole evidence**: legacy unfixed alerts, uncovered rules, or false alerts may exist. Criteria must clarify which finding groups require review and the blocking conditions for new findings.

### 6.2. What Evidence Do DAST and API Testing Produce?

On staging, run tests with **approved wrong-type inputs, missing fields, boundary values, and malformed data**; observe HTTP codes, payloads, sanitized logs, data state, and application behavior. OWASP ZAP aids in discovering many web/API issues, but requires proper scope declarations and endpoint discovery; authenticated endpoints need contexts, tokens, and test data configured.

A dynamic result of “no issues found” is valid only within the requests and states actually exercised. If internal SQL errors appear in responses, file a defect and verify the root cause; if requests return `400` as expected, that is evidence for **those specific cases**, not proof that SQL Injection is impossible across the entire app.

### 6.3. Correlating Evidence Before Deciding

| Observation | Proper Interpretation | Action |
|---|---|---|
| SAST flags HTTP → SQL string concatenation flow | Potential dangerous path exists in code | Inspect source–sink, trace path, fix or prove non-applicable |
| DAST observes SQL error messages from API | Runtime symptom worth investigating | Save sanitized request/response, verify and fix root cause |
| SAST has no alerts, yet API has a security flaw | Possible false negative or missing rule coverage | Add needed tests, rules, or code review |
| SAST alerts, yet the path is properly controlled | Potential false positive; cannot conclude from label alone | Prove control across all relevant branches; record rationale if suppressed |
| Neither reports alerts | No error evidence within **tested scope** | Maintain regression tests and evaluate uncovered areas |

## 7. Designing a Strong Test Case Suite

A valuable test suite includes more than happy-path cases. To clarify scope, build **test dimensions** aligned with risk:

| Dimension | Cases to Consider | Outcome to Verify |
|---|---|---|
| **Role** | Unauthenticated, customer A, customer B, admin staff | Proper authorization per action |
| **Ownership** | Own resource, someone else's, nonexistent, different tenant | No data or existence leaked beyond policy |
| **Session state** | Valid token, missing, expired, revoked | Rejected per API contract; no private data returned |
| **Data format** | Valid type, wrong type, missing, empty, oversized, boundary values | Consistent validation, no internal errors exposed |
| **Workflow state** | New order, processing, canceled, completed | Only valid state transitions allowed |
| **Execution conditions** | HTTPS via proxy, cookie flags, rapid sequential requests | Session attributes and rate limits match policy |
| **Event logging** | Denied access, login failures, rate-limit violations | Required logs emitted, no raw tokens/secrets logged |

Pick meaningful combinations by risk; you do not need the full Cartesian product of all dimensions. Use **equivalence partitioning**, **boundary values**, and **authorization matrices** to reduce duplication without missing sensitive cases. For instance, with two roles and three token states, only a few key combinations per endpoint are needed—yet **customer A using customer B's ID** must never be skipped just because “valid tokens were already tested.”

### 7.1. Measuring Meaningful Coverage

Coverage must be measured within the **declared scope**. Helpful questions include:

- How many endpoints handle private data, and how many have authorization test cases?
- How many high-risk requirements have criteria, owners, test cases, and valid results for the current build?
- Which repositories/languages, rule sets, and commits did SAST analyze?
- How many endpoints did DAST discover, how many authenticated flows ran, and are any endpoints unreachable?
- How many test cases are **BLOCKED** or **NEEDS_REVIEW**, and who is resolving them?

Example metric with an explicit denominator:

\[
\text{Coverage}_{\text{authorization}}
= \frac{\text{Sensitive endpoints with passing authorization test cases}}
{\text{Total sensitive endpoints listed in scope}}\times100\%.
\]

This metric measures **coverage of defined authorization test cases**, not the probability that the system is “100% secure.” Record the endpoint list update date and never count BLOCKED cases as passing.

## 8. Embedding Verifiable Criteria into CI/CD

Criteria can serve as **quality gates** when backed by clear run conditions, oracles, and decision policies. Fast-feedback checks on pull requests can be separated from slower DAST runs on staging.

```mermaid
flowchart TD
    A[Pull request] --> B[Semgrep or CodeQL on changed code]
    B --> C[Unit and integration tests for security criteria]
    C --> D{PR gate passes?}
    D -- No --> E[Fix bug / triage / update evidence]
    E --> A
    D -- Yes --> F[Build and deploy staging]
    F --> G[Verify readiness, accounts, and test data]
    G --> H[ZAP Baseline / authenticated API tests]
    H --> I[Reconcile criteria and exceptions]
    I --> J{Release gate passes?}
    J -- No --> E
    J -- Yes --> K[Approve release per workflow]
```

### 8.1. Pipeline Job Contracts

| Job | Required Inputs | Exit Criteria | If Unable to Run |
|---|---|---|---|
| `sast-pr` | Commit, languages, defined rule set | **New blocking-policy** findings triaged; report linked to commit | `BLOCKED`, do not interpret as “0 errors” |
| `security-api-tests` | Staging/preview or test env, fixtures, test roles/tokens | Mandatory cases per requirement ID pass | `BLOCKED` if fixtures, auth, or env fail |
| `dast-staging` | Authorized URLs, health check, context, request limits | DAST report and alerts classified per policy | `BLOCKED` if URLs or required flows cannot be scanned |
| `release-gate` | Outputs of the 3 jobs above, exceptions, mandatory requirement list | Clear decision per criterion and build | Do not auto-mark PASS when evidence is missing |

Example illustrative policy for **one project**: a pull request is blocked if a new verified high-severity vulnerability matching a blocking rule exists; a release is blocked if any critical authorization criterion is FAIL or BLOCKED; exceptions are valid only when approved by an authorized person and unexpired. This is a **project risk governance decision**, not a universal default of Semgrep, CodeQL, or ZAP.

### 8.2. Protecting Measurement Integrity

To reduce “false green pipelines”:

1. **Tie every report to the exact build**: store commit SHA, tool version, config, environment, and scan timestamp.
2. **Ensure prerequisites before scanning**: app is healthy, fixtures exist, test accounts work, DNS/TLS are valid. Empty scan jobs must not count as passing.
3. **Store artifacts with appropriate protection**: mask tokens, restrict access to requests/responses, and set report retention limits.
4. **Never supply production secrets to untrusted PR code**: use least-privilege credentials, separate environments, and network restrictions.
5. **Bound active DAST**: scan only approved hosts; enforce load/time limits and exclude state-mutating/destructive operations when needed.
6. **Manage exceptions with a lifecycle**: rationale, criterion ID, owner, approver, expiration date, and re-test schedule.

For ZAP, a **Baseline Scan** is suitable for starting discovery/passive analysis within authorized scope; it does not automatically prove authorization correctness. Testing privilege flows requires dedicated accounts, data, and oracles. Active scanning can generate load or alter state and must be restricted to authorized environments and scopes.

## 9. Handling False Alerts and Insufficient Evidence

Turning requirements into verifiable criteria does not stop at running tools. When SAST flags an error or DAST raises an alert, teams need a uniform triage workflow:

1. **Link finding to criterion**: which requirement ID, endpoint/code, and risk does this alert relate to? If no criterion exists, consider adding an appropriate requirement or test.
2. **Check applicability**: does the rule match the framework, data path, and configuration? Does the alert target the right build and environment?
3. **Reproduce safely**: verify with defined inputs, accounts, and test data; trace source–sink in code or runtime requests/responses.
4. **Classify**: confirmed vulnerability; false alert; insufficient evidence; fixed but pending re-test; or time-bound accepted risk.
5. **Close the loop**: file a defect with an owner, add a regression test, re-scan, and retain traceability. Suppressions must be narrow and justified—never disable an entire rule pack just to report “pass.”

For example, a SAST SQL Injection alert may be a **false positive** when data is parameterized through a wrapper the tool does not understand; conclude this only after inspecting all relevant flows. Conversely, DAST reporting no authorization errors because it never logged into the app is a **coverage gap**, not evidence that the system protects resources.

Do not equate **tool severity** with **business risk**. Prioritization decisions must consider exploitability, required privileges, data sensitivity, blast radius, and actual safeguards. An authorization flaw on a rarely called payment endpoint can still outweigh a common low-impact configuration warning.

## 10. Hands-On Exercise: Writing Acceptance Criteria for Login

The product team provides three vague requirements:

1. “Users must log in securely.”
2. “The API must not leak sensitive information.”
3. “The system must prevent continuous password guessing.”

Convert each requirement into at least **one criterion** following the pattern: ID → conditions → action → expected result → check → evidence. A reference answer for an application using session cookies:

| ID | Sample Criterion | Check and Evidence |
|---|---|---|
| `SEC-LOGIN-01` | When submitting a wrong password for a test account on staging, the API rejects login, issues no authenticated session, and does not return the password in the response | API test checking status, cookies/session, payload |
| `SEC-LOGIN-02` | After successful HTTPS login, the session cookie carries `Secure`, `HttpOnly`, and `SameSite` per published policy; logout prevents that session from accessing private resources | DAST/HTTP test checking headers and post-logout requests |
| `SEC-LOGIN-03` | When failed attempts exceed the project-approved threshold, the system enforces throttling and recovery per specification, while logging an event containing no raw password/token | Integration test with controlled account and timing; redacted logs |

This answer still needs **real threshold values, contract HTTP status codes, list of non-disclosable data, counting start/end rules, session lifetime, and recovery policy** before becoming a CI test. Never hard-code one threshold or handler for every system.

### Self-Evaluation Checklist for a Criterion

- Can someone else recreate the preconditions without asking the author?
- Does it specify exactly **what to send, where, under which role**, and on which version?
- Can expected results be compared automatically or via a predefined review procedure?
- If the test cannot run, is the status recorded as `BLOCKED` instead of `PASS`?
- Does it indicate which technique produces evidence and which risks remain **uncovered**?
- Is there an ID linking requirement to test, alert, bug, fix commit, and release report?

## 11. Conclusion

Within the security testing scope of **DEVSECOPS_SAST_DAST**, quality lies not in the number of scan commands run, but in the ability to answer with evidence: **which requirements were tested, under what conditions, what was observed, and what gaps remain**. SAST such as Semgrep/CodeQL surfaces risky code paths early; DAST such as ZAP observes deployed application behavior; API and authorization tests with explicit oracles expose flaws generic scanners overlook.

When each critical requirement is turned into a criterion with an ID, boundary, test data, check, evidence, and exception process, teams can introduce measurable checks into CI/CD. This builds a feedback loop—**detect → verify → fix → regression test → update scope**—while avoiding both unsubstantiated conclusions: “an alert means a vulnerability” and “no alerts means secure.”
