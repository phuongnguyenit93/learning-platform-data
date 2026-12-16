# Designing Tests for Logical Expressions and Explaining Coverage Levels

## Objectives and Scope

Many business requirements are expressed as a logical expression combining multiple conditions with AND, OR, and NOT. For example, a user is allowed to read a record only if authenticated, the account is active, and the user is either the record owner or holds an administrative grant within the resource's scope. Testing only one allowed case and one denied case can miss bugs in individual conditions, parenthesis placement, negated logic, or untriggered branches.

Test design for logical expressions must clarify three things: what each atomic condition means, how the whole expression determines the outcome, and which coverage level is required. Truth tables reveal the outcome across condition combinations. Condition coverage checks that each condition takes both true and false values. Decision coverage checks that the overall decision evaluates to both true and false. Modified Condition/Decision Coverage (MC/DC) proves each condition can independently alter the decision outcome while other conditions are held appropriately.

Within **VALIDATION_TESTING_TEST_DESIGN**, this lesson guides turning business requirements into clear logical expressions, building test vectors, choosing coverage criteria, constructing test cases with inputs and expected results, and explaining evidence and suite limitations. The emphasis is intentional design: every test must prove a specific condition or risk; reports must state the exact coverage objective and denominator used.

After this lesson, learners can:

- Decompose a business rule into atomic conditions and a decision expression.
- Define the meaning, value domain, and dependencies among conditions.
- Use parentheses and truth tables to avoid misreading logical precedence.
- Distinguish condition, decision, condition/decision, MC/DC, and multiple-condition coverage.
- Select test vectors according to an agreed coverage criterion.
- Explain why each test was selected and which condition changes the outcome.
- Handle short-circuit evaluation, impossible conditions, and dependent data.
- Write expected results covering responses, state, side effects, and data security.
- Supplement minimal logic tests with risk-based tests.
- Distinguish design coverage from execution coverage.
- Report coverage with clear denominators, evidence, and limitations.

## 1. Logical Expressions in Requirements and Source Code

### 1.1. From Business Statement to Decision

A statement like "a user may read a record if logged in, the account is active, and the user is the record owner or granted admin permissions in scope" contains multiple conditions. Without explicit separation, two readers may interpret the scope of "or" differently.

Rewrite with parentheses:

~~~text
ALLOW = AUTHENTICATED
        AND ACCOUNT_ACTIVE
        AND (RESOURCE_OWNER OR ADMIN_GRANTED_IN_SCOPE)
~~~

Parentheses carry business meaning: ownership or admin permission are two alternative ways to satisfy resource access. Both alternatives require valid authentication and an active account status.

### 1.2. Identifying Atomic Conditions

An atomic condition is a proposition that evaluates to true or false in a single decision evaluation. For the example above:

| Symbol | Condition | TRUE When |
|---|---|---|
| A | AUTHENTICATED | Request carries a validly authenticated identity |
| B | ACCOUNT_ACTIVE | That identity's account is active |
| C | RESOURCE_OWNER | Identity is the owner of the requested record |
| D | ADMIN_GRANTED_IN_SCOPE | Identity holds an active admin grant whose scope covers this record |

The expression becomes:

~~~text
ALLOW = A AND B AND (C OR D)
~~~

Condition definitions must be concrete. For example, D does not merely mean "the user has role ADMIN"; it must also include grant validity and the resource falling within scope. Checking only role while omitting scope no longer reflects the security rule.

### 1.3. Condition and Decision

- **Condition:** a component proposition such as A, B, C, or D.
- **Decision:** the outcome of the entire expression, here ALLOW.
- **Decision outcome:** TRUE or FALSE.
- **Test vector:** a combination of values assigned to the conditions.
- **Expected result:** the expected outcome when applying the expression together with business postconditions.

A test vector can make the decision FALSE for many reasons. To prove a condition has an independent effect, select vectors such that changing that condition—while holding others fixed—flips the decision.

### 1.4. Standardizing Before Designing Tests

Before building a truth table, confirm:
- Name and meaning of each condition.
- Data types and value domains.
- Default values when data is missing.
- Handling of NULL, unknown, or query errors.
- Whether conditions depend on one another.
- Whether any conditions cannot both be TRUE simultaneously.
- Whether the expression uses short-circuit evaluation.
- Whether the rule is enforced at client, service, database, or multiple layers.

Never default an unknown value to TRUE. For authorization, permission lookup failures or incomplete data generally must deny by default, though exact expected results must come from security requirements and contracts.

## 2. Operator Precedence and Parentheses

### 2.1. AND, OR, and NOT

In many languages, NOT has higher precedence than AND, and AND has higher precedence than OR. However, never rely on memory of precedence when describing business rules. Use explicit parentheses to convey meaning.

The following expressions are not equivalent:

~~~text
A AND B OR C
(A AND B) OR C
A AND (B OR C)
~~~

Under standard precedence, the first expression is normally parsed as (A AND B) OR C. Yet if the business rule requires A to apply to both B and C, it must be written A AND (B OR C).

### 2.2. Example Bug from Missing Parentheses

Requirement: only authenticated and active users may access; additionally they must be the record owner or an in-scope admin.

Correct expression:

~~~text
A AND B AND (C OR D)
~~~

Bug-prone expression:

~~~text
A AND B AND C OR D
~~~

Depending on precedence, the buggy expression allows D to make the entire decision TRUE even when A or B is FALSE. This is an authorization defect that can permit unauthorized access. A test using only A=B=C=D=TRUE fails to catch this bug because both expressions return TRUE.

### 2.3. Tests for Precedence

Select vectors that distinguish the two parenthesizations:
- A=FALSE, B=TRUE, C=FALSE, D=TRUE.
- A=TRUE, B=FALSE, C=FALSE, D=TRUE.
- A=TRUE, B=TRUE, C=FALSE, D=TRUE.
- A=TRUE, B=TRUE, C=TRUE, D=FALSE.

These vectors determine whether condition D can bypass A or B. Expected results must come from the expression confirmed by the business/security owner.

## 3. Building a Truth Table

### 3.1. What Is a Truth Table?

A truth table lists TRUE/FALSE combinations of conditions and the corresponding decision outcome. With n independent conditions, there are up to 2^n combinations. The table helps:
- Verify logic matches requirements.
- Identify allowed and denied combinations.
- Spot conditions that may be masked by other conditions.
- Select test vectors per coverage criteria.
- Detect missing cases or conflicting rules.

A truth table alone does not prove real data can produce every combination. Check business constraints and system states.

### 3.2. Truth Table for the Sample Expression

Expression:

~~~text
ALLOW = A AND B AND (C OR D)
~~~

| A | B | C | D | ALLOW |
|---:|---:|---:|---:|---|
| F | F | F | F | F |
| F | F | F | T | F |
| F | F | T | F | F |
| F | F | T | T | F |
| F | T | F | F | F |
| F | T | F | T | F |
| F | T | T | F | F |
| F | T | T | T | F |
| T | F | F | F | F |
| T | F | F | T | F |
| T | F | T | F | F |
| T | F | T | T | F |
| T | T | F | F | F |
| T | T | F | T | T |
| T | T | T | F | T |
| T | T | T | T | T |

Only three combinations permit access: A and B are both TRUE, and at least one of C or D is TRUE. All other combinations must be denied per the stated rule.

### 3.3. Reading the Table by Partitions

Outcomes can be grouped:
- A=FALSE: always DENY, regardless of B, C, D.
- A=TRUE and B=FALSE: always DENY, regardless of C, D.
- A=TRUE, B=TRUE, C=FALSE, D=FALSE: DENY.
- A=TRUE, B=TRUE, C=FALSE, D=TRUE: ALLOW.
- A=TRUE, B=TRUE, C=TRUE: ALLOW whether D is TRUE or FALSE.

Reading by groups highlights mandatory conditions and alternative conditions. It also guides picking tests capable of distinguishing logic bugs.

### 3.4. A Truth Table Is Not Always the Test Suite

With 4 independent conditions, 16 rows are manageable. With 12 conditions, there are 4,096 combinations. If conditions have constraints or multiple values, combinations can be even larger. Not every combination needs to run at every test level.

Use the truth table to understand logic, then select tests by coverage criterion, risk, feasibility, and cost. Document untested combinations and their rationale.

## 4. Coverage Criteria for Logical Expressions

### 4.1. Condition Coverage

Condition coverage requires every atomic condition to evaluate to TRUE at least once and FALSE at least once in the test suite.

~~~text
Condition coverage =
  Number of conditions with both TRUE and FALSE
  / Total conditions in the expression
  x 100%
~~~

For A, B, C, D, each condition must appear with both values. Condition coverage does not require the overall decision to flip outcomes when a condition changes.

### 4.2. Decision Coverage

Decision coverage requires the entire decision to evaluate to TRUE at least once and FALSE at least once.

~~~text
Decision coverage =
  Number of decisions with both TRUE and FALSE
  / Total decisions in scope
  x 100%
~~~

A decision containing multiple conditions is still a single decision. Achieving decision coverage does not mean every individual condition was tested at both TRUE and FALSE.

### 4.3. Condition/Decision Coverage

Condition/decision coverage combines both goals:
- Every condition takes both TRUE and FALSE.
- Every decision takes both TRUE and FALSE.

This criterion is stronger than condition coverage alone or decision coverage alone, yet still does not guarantee each condition independently flips the decision. One condition might change while another condition masks the overall result.

### 4.4. Modified Condition/Decision Coverage (MC/DC)

MC/DC requires proving each atomic condition can independently affect the decision outcome. For every condition:
- There exists a pair of tests where that condition's value changes.
- Other conditions are held at values appropriate under the chosen MC/DC variant.
- The decision outcome changes between the two tests.

MC/DC is commonly used in high-assurance systems. Agree on the specific variant, short-circuit handling, and relevant industry standards.

### 4.5. Multiple-Condition Coverage

Multiple-condition coverage requires testing all TRUE/FALSE combinations of conditions. For n independent conditions, up to 2^n combinations are required.

This is strong for logical combinations, but cost grows exponentially. It may be impractical for large expressions, and infeasible combinations must be handled with justification.

### 4.6. Comparing Criteria

| Criterion | Goal | Not Guaranteed |
|---|---|---|
| Condition coverage | Each condition TRUE and FALSE | Decision outcome changes |
| Decision coverage | Decision TRUE and FALSE | Each condition has both values |
| Condition/decision | Covers both conditions and decision | Independence of each condition |
| MC/DC | Each condition independently affects decision | All condition combinations |
| Multiple-condition | All condition combinations | Business feasibility if constraints unexamined |

Never say "100% logic coverage" without naming the criterion. The same test suite may achieve 100% decision coverage while failing MC/DC.

### 4.7. Branch Coverage and Path Coverage

Branch coverage typically checks control-flow branches exiting decisions in code. For a binary decision, it usually corresponds to taking both TRUE and FALSE branches, though tool calculations can depend on code structure.

Path coverage checks execution paths across multiple decisions or loops. Path counts can grow rapidly, especially with loops. Do not equate branch coverage, decision coverage, and path coverage; report according to the exact tool metric and test objective.

## 5. Selecting Test Vectors via MC/DC

### 5.1. Minimal Test Vector Set for the Sample Expression

Expression:

~~~text
ALLOW = A AND B AND (C OR D)
~~~

A set of five vectors can demonstrate unique-cause MC/DC on the logical model:

| Test | A | B | C | D | ALLOW | Condition Demonstrated |
|---|---:|---:|---:|---:|---|---|
| T1 | T | T | T | F | T | Baseline for A, B, C |
| T2 | F | T | T | F | F | A: T1 vs. T2 |
| T3 | T | F | T | F | F | B: T1 vs. T3 |
| T4 | T | T | F | F | F | C: T1 vs. T4 |
| T5 | T | T | F | T | T | D: T4 vs. T5 |

Pairwise explanation:
- **A:** T1 and T2 change only A; decision flips TRUE to FALSE.
- **B:** T1 and T3 change only B; decision flips TRUE to FALSE.
- **C:** T1 and T4 change only C; decision flips TRUE to FALSE.
- **D:** T4 and T5 change only D; decision flips FALSE to TRUE.

This set simultaneously achieves condition coverage and decision coverage. It uses five tests instead of all 16 combinations, though it satisfies only the stated logic criterion; it is not yet evidence for every failure mode in the authorization system.

### 5.2. Why Each Vector Was Selected

- T1 demonstrates a valid case through the resource owner branch.
- T2 isolates the authentication condition.
- T3 isolates the active account status condition.
- T4 proves denial when neither owner nor admin grant is present.
- T5 proves an in-scope admin grant can substitute for ownership.

Removing T4 makes it hard to prove D independently flips the decision, since a pair with C=FALSE is required. Removing T5 leaves no case where access is allowed via the admin branch.

### 5.3. Unique-Cause and Masking MC/DC

In unique-cause MC/DC, a test pair changes exactly one condition, keeps all others constant, and flips the decision. For some expressions or constraints, constructing such pairs may be impossible.

Masking MC/DC allows another condition to be logically masked according to the rules of the applied method. This is a technique to understand and document explicitly, not an excuse to change multiple conditions arbitrarily in a test pair.

If a standard or tool mandates a specific MC/DC variant, apply that exact definition and archive evidence for each condition pair.

### 5.4. Short-Circuit Evaluation

In A AND B AND (C OR D), a language may stop evaluating when A=FALSE or B=FALSE. Consequently:
- Test data assigned to B, C, D may exist without the code actually evaluating those conditions.
- Condition coverage measured via source instrumentation may differ from simply listing truth-table values.
- MC/DC tools may need to track which conditions were actually evaluated versus short-circuited.
- Clarify whether the coverage objective is logic-level or source-code-level.

Never claim source-level MC/DC solely by inspecting a vector table. Check instrumentation reports and the organization's accepted methodology.

## 6. Turning Test Vectors into Executable Test Cases

### 6.1. Preparing Data per Condition

Each condition requires an explicit fixture or setup:
- A: valid token or request without a token.
- B: active or inactive account.
- C: record owned by user or owned by another user.
- D: valid admin grant covering the resource or no grant/out-of-scope.

Do not merely flip a Boolean in a mock if the objective is to verify behavior across real boundaries. Unit tests may use stubs to test logic; integration/security tests must verify data, grants, and scopes are genuinely read by the system.

### 6.2. Test Case T1 — Valid Owner

| Field | Content |
|---|---|
| Test ID | TC-AUTH-LOGIC-001 |
| Vector | A=T, B=T, C=T, D=F |
| Precondition | User authenticated, account active, record owned by user |
| Action | Send request to read record |
| Expected decision | ALLOW |
| Expected response | Success response per API contract |
| Expected state | No change to permissions or record state |
| Negative assertion | Does not return data outside requested record scope |
| Evidence | Request/response, user ID, resource owner, and appropriate audit/trace |

### 6.3. Test Case T2 — Unauthenticated

| Field | Content |
|---|---|
| Test ID | TC-AUTH-LOGIC-002 |
| Vector | A=F, B=T, C=T, D=F |
| Precondition | Valid user and resource fixtures; request lacks valid credentials |
| Action | Send request to read record |
| Expected decision | DENY |
| Expected response | Unauthorized or error per contract |
| Expected state | No session or access grant created |
| Negative assertion | Response body contains no record data |
| Evidence | Response, access log, and data-leak check |

### 6.4. Test Case T3 — Inactive Account

| Field | Content |
|---|---|
| Test ID | TC-AUTH-LOGIC-003 |
| Vector | A=T, B=F, C=T, D=F |
| Precondition | Credential/session issued before account deactivation; account currently inactive |
| Action | Use that credential to send request to read record |
| Expected decision | DENY |
| Expected response | Forbidden or error per contract |
| Expected state | No new access permissions created |
| Negative assertion | Record ownership cannot bypass inactive status |
| Evidence | Account state, response, and audit event |

This precondition matters: if the system cannot issue a session for an inactive account, use a token issued prior to deactivation to verify whether the server checks current status.

### 6.5. Test Case T4 — Non-Owner Without Admin Grant

| Field | Content |
|---|---|
| Test ID | TC-AUTH-LOGIC-004 |
| Vector | A=T, B=T, C=F, D=F |
| Precondition | Active user; record owned by another user; no admin grant |
| Action | Send request to read record |
| Expected decision | DENY |
| Expected response | Forbidden or error per contract |
| Expected state | No read access or side effect created |
| Negative assertion | No data leaked via response, cache, or caller-visible logs |
| Evidence | Response, ownership fixture, permission lookup, and audit |

### 6.6. Test Case T5 — In-Scope Admin Grant

| Field | Content |
|---|---|
| Test ID | TC-AUTH-LOGIC-005 |
| Vector | A=T, B=T, C=F, D=T |
| Precondition | Active user; not owner; active admin grant whose scope covers record |
| Action | Send request to read record |
| Expected decision | ALLOW |
| Expected response | Success response per API contract |
| Expected state | No change to permissions or ownership |
| Negative assertion | Only data within granted scope is returned |
| Evidence | Grant ID, scope, resource ID, response, and audit event |

### 6.7. Test Vectors Need Actual Results

The vector table is a design baseline. When executing, each test must record:
- Build and commit.
- Test case revision.
- Fixture/data version.
- Environment.
- Actual response and state.
- Verdict.
- Logs, traces, or artifacts.
- Timestamp and execution ID.

Never mark PASS merely because a vector evaluates right on paper. PASS requires evidence that the real implementation satisfies expected results.

## 7. Supplementing Tests Beyond the Minimal MC/DC Set

### 7.1. MC/DC Does Not Cover All Risks

The five sample vectors focus on proving independent influence of four conditions. They do not yet cover:
- Expired tokens or invalid signatures.
- Account locked between two requests.
- Expired or revoked admin grants.
- Resource moved to another tenant.
- Wildcard or hierarchical scopes.
- Stale permission caches.
- Permission service timeouts.
- Nonexistent resources.
- NULL owner or grant fields.
- Race condition between revoke and read.
- Missing audit events.
- Differing API versions or role mappings.

These cases require tests driven by requirements, threat models, and risks.

### 7.2. Negative Tests for Admin Scope

D itself may consist of multiple internal conditions, for example:

~~~text
D = ADMIN_ROLE
    AND GRANT_ACTIVE
    AND RESOURCE_IN_SCOPE
~~~

If D is evaluated as a single composite condition in the outer expression, outer MC/DC does not prove each sub-condition of D. Expand the expression or design dedicated tests for:
- Missing admin role.
- Revoked grant.
- Expired grant.
- Out-of-scope resource.
- Empty or cross-tenant scope.
- Read-only versus modify permissions.

Distinguish coverage of the high-level expression from coverage of the logic computing each condition.

### 7.3. Default Deny and Dependency Failures

If permission lookup fails or returns unknown data, the system needs clear expected behavior. For authorization, access typically must not be granted merely because a dependency errored. Tests should cover:
- Timeout.
- Connection reset.
- Schema-invalid response.
- Missing grant record.
- Cache miss.
- Stale cache.
- Retries or circuit breakers.
- Audit and alerts.

Never coerce an unknown state into TRUE just to prevent request failures.

### 7.4. State and Concurrency

Logic can pass when requests run in isolation yet fail when state changes concurrently. Examples:
- Admin grant revoked right as a read request starts.
- Account locked after token issuance.
- Ownership transferred to another user.
- Permission cache not invalidated.
- Time-of-check versus time-of-use gaps across two requests.

Identify whether the authorization check is consistent with resource usage. Design tests around timing, event ordering, and consistency requirements if this risk is in scope.

## 8. Constraints and Impossible Combinations

### 8.1. Not Every Combination Is Feasible

Examples:
- If A=FALSE because the request carries no identity, B and C may be undefined.
- If an account does not exist, valid ownership cannot exist.
- Admin grants may only be creatable for active accounts.
- A resource may belong to only one tenant at a time.

A logical truth table can still list all Boolean combinations, but practical testing must distinguish:
- Valid, creatable combinations.
- Data-invalid combinations.
- Invariant-impossible combinations.
- System-unknown combinations.

### 8.2. Document Constraints Explicitly

Each constraint needs:
- Description.
- Requirement or data-model source.
- Scope of applicability.
- Layer where it can be enforced.
- Eliminated combinations.
- Handling if data violates the constraint.

Never exclude a combination merely because fixture setup is inconvenient. If a combination could arise from data corruption or integration bugs, it can be a valuable negative test.

### 8.3. Unreachable Combinations and Coverage Reports

If a test vector cannot be constructed:
- Record the reason and evidence.
- Specify which denominator excludes it.
- Assess whether to test via fault injection or lower-level fixtures.
- Never automatically count it as covered.

An assumed-unreachable condition without evidence may conceal an integration defect.

## 9. Multi-Valued Expressions Beyond Boolean

### 9.1. Three-Valued Logic: TRUE, FALSE, UNKNOWN

In SQL or systems with nullable data, conditions can evaluate to UNKNOWN. For example, an unsynchronized account status or a permission lookup returning NULL. Two-valued Boolean truth tables are then insufficient.

Clarify:
- Is UNKNOWN treated as FALSE?
- Is a technical error returned?
- Is there a retry or fallback?
- Are audits/metrics recorded?
- Can access ever be granted in this state?

For authorization, safe handling usually denies when permissions cannot be verified, though this must appear in requirements and test oracles.

### 9.2. Value Comparisons, Thresholds, and Enums

Conditions are not always pre-stored Booleans. Examples:
- balance >= amount.
- retryCount < maxRetries.
- status IN (ACTIVE, PENDING).
- timestamp <= effectiveAt.
- region matches policyRegion.

Analyze each condition using equivalence partitioning and boundary value analysis before composing the logical expression. For balance >= amount, test amount less than, equal to, and greater than balance, plus null, precision, and rounding if applicable.

### 9.3. Checking NOT and Double Negation

Expressions with NOT are prone to inverted meaning:
- NOT ACCOUNT_LOCKED.
- ACCOUNT_STATUS != DISABLED.
- NOT (A OR B) equals NOT A AND NOT B by De Morgan's laws.
- NOT (A AND B) equals NOT A OR NOT B.

When refactoring expressions, verify logical equivalence and retain tests distinguishing critical cases. Do not assume shorter code preserves semantics.

## 10. Simplifying Expressions While Preserving Semantics

### 10.1. Refactoring Must Not Alter Behavior Unintentionally

Expressions can be simplified via Boolean algebra. Example:

~~~text
A AND (B OR C)
==
(A AND B) OR (A AND C)
~~~

Both expressions are equivalent in two-valued Boolean logic. However, if B or C has side effects, exceptions, database queries, or UNKNOWN values, runtime behavior can differ. Languages and runtimes may short-circuit in different orders.

### 10.2. Checking Equivalence

When refactoring:
1. Record both old and new expressions.
2. Compare truth tables over the Boolean domain.
3. Check constraints and nullable semantics.
4. Check evaluation side effects or exceptions.
5. Run regression tests per coverage objective.
6. Save rationale and logic revision.

SAT/SMT solvers or property-based tests can search for counterexamples between two expressions. Tools help spot mismatches, while designers must still confirm correct domain and semantics.

### 10.3. Mutation Testing for Logical Expressions

Mutation testing introduces intentional fault variants, such as:
- Changing AND to OR.
- Removing a condition.
- Negating a condition.
- Removing or shifting parentheses.
- Changing >= to >.
- Removing scope checks.

If the test suite fails to detect a meaningful mutant, the tests may lack sensitivity to that defect. Mutation score does not replace coverage criteria and does not prove overall quality on its own; inspect which mutants are equivalent or infeasible.

## 11. Reporting Coverage for Logical Expressions

### 11.1. State the Scope Explicitly

Reports should document:
- Expression and revision.
- List of conditions.
- Required coverage level.
- Test vectors and test IDs.
- Constraints or excluded combinations.
- Source instrumentation/tool version if measuring code coverage.
- Build and environment.
- Execution results.
- Remaining gaps.

### 11.2. Example Report

For A AND B AND (C OR D), vectors T1-T5 can be reported at the logic design level as follows:

| Metric | Result | Explanation |
|---|---:|---|
| Condition count | 4 | A, B, C, D |
| Designed vector count | 5 | T1 to T5 |
| Vector condition coverage | 100% | Each condition has T and F |
| Vector decision coverage | 100% | ALLOW has T and F |
| Vector unique-cause MC/DC | 100% | Independent pairs exist for A, B, C, D |
| Multiple-condition coverage | Incomplete | Tested 5/16 combinations |
| Execution coverage | Undetermined | Requires execution records |
| Pass rate | Undetermined | Requires PASS/FAIL verdicts |

These percentages describe only logic vector design. They are neither source-code instrumentation coverage nor executed test ratios.

### 11.3. Formulas and Denominators

You can use:

~~~text
Condition coverage =
  Conditions with both TRUE and FALSE / Total conditions

Decision coverage =
  Decisions with both TRUE and FALSE / Total decisions

MC/DC coverage =
  Conditions with test pairs proving independent effect
  / Total conditions in decision

Multiple-condition coverage =
  Combinations tested / Feasible combinations in scope
~~~

When measuring against code, use the chosen tool and standard's definitions. When measuring against design, use the pre-agreed coverage objective. Never mix test case counts, vector counts, condition counts, and execution instances into a single denominator.

### 11.4. Design Coverage vs. Execution Coverage

Separate:
- **Designed:** vector or objective has a test case.
- **Approved:** test design has been reviewed.
- **Ready:** data and environment are prepared.
- **Executed:** an execution attempt occurred.
- **Verdict:** PASS or FAIL.
- **Blocked/Skipped/Not run:** incomplete verification evidence.

A test suite with 100% designed MC/DC that has executed only 60% of tests does not yet provide full execution evidence. A suite that has run 100% of tests without meeting MC/DC criteria also lacks design coverage for that goal.

## 12. Common Mistakes When Designing Tests for Logical Expressions

| Mistake | Consequence | How to Fix |
|---|---|---|
| Not defining atomic conditions | Authors interpret conditions differently | Write explicit predicates and value domains |
| Omitting parentheses in business rules | Can alter precedence and access rights | Use explicit parentheses |
| Testing only one TRUE and one FALSE case | Many conditions go untested | Choose an explicit coverage criterion |
| Calling decision coverage MC/DC | Overstates evidence | Report exact criterion and independent pairs |
| Counting assigned values without checking short-circuit | Conditions may never be evaluated | Check instrumentation |
| Using truth tables while ignoring constraints | Vectors are uncreatable or meaningless | Record feasibility and invariants |
| Ignoring NULL/UNKNOWN | Behavior on missing data is unclear | Define three-valued semantics |
| Mocking all dependencies | Fails to test integration and data mapping | Add boundary/integration tests |
| Checking only response codes | May leak data or create side effects | Inspect body, state, and audit |
| Treating MC/DC as sufficient for security | Misses token, scope, cache, race, and audit bugs | Add risk/threat-based tests |
| Accepting mutation score as sole proof | Equivalent mutants or non-logic gaps remain | Review mutants and other coverage metrics |
| Editing expressions without saving revisions | Unknown which logic version tests ran against | Version expressions and executions |
| Merging design coverage with execution coverage | Misstates verification level | Separate lifecycle and metrics |
| Not checking precedence when refactoring | Alters behavior unintentionally | Truth tables and regression tests |

## 13. Workflow for Designing Tests for Logical Expressions

1. **Gather sources:** identify requirements, business rules, security policies, or code decisions.
2. **Rewrite in clear language:** state who may do what under which conditions.
3. **Extract conditions:** assign IDs and define TRUE/FALSE for each condition.
4. **Normalize expression:** use AND, OR, NOT, and explicit parentheses.
5. **Define domains:** values, nullability, boundaries, and data sources per condition.
6. **Document constraints:** identify valid, invalid, and impossible combinations.
7. **Build truth table:** compute decisions for necessary combinations.
8. **Select coverage criterion:** condition, decision, condition/decision, MC/DC, or multiple-condition.
9. **Select test vectors:** explain which condition, decision, or MC/DC pair each vector covers.
10. **Create test cases:** preconditions, inputs, actions, expected response, state, and side effects.
11. **Add risk cases:** null, stale permissions, timeout, expiry, race, tenant, and scope.
12. **Review oracles:** confirm expected results independently against requirements.
13. **Execute:** record build, environment, data, actual results, and evidence.
14. **Read coverage reports:** verify instrumentation and which conditions were evaluated.
15. **Analyze gaps:** state unrun combinations, constraints, blockers, and residual risks.
16. **Maintain traceability:** link requirement revision, expression, test vectors, test cases, and runs.

## 14. Practical Templates

### 14.1. Condition Definition Template

| Field | Content |
|---|---|
| Condition ID | COND-AUTH-01 |
| Symbol | A |
| Name | AUTHENTICATED |
| Definition | Request carries an authenticated identity |
| True when | Token is valid per policy |
| False when | No token or invalid token |
| Unknown/error | Handling rule when identity provider fails |
| Source | Requirement/security rule |
| Data setup | Fixture or request header |
| Related tests | Test ID |

### 14.2. Decision Expression Template

| Field | Content |
|---|---|
| Decision ID | DEC-AUTH-01 |
| Business statement | Conditions allowing record read |
| Expression | A AND B AND (C OR D) |
| Condition IDs | A, B, C, D |
| Decision TRUE | Allow read within scope |
| Decision FALSE | Deny access |
| Null/unknown policy | Deny or error per requirement |
| Constraints | Infeasible combinations |
| Requirement revision | Source revision |
| Reviewer | Person confirming semantics |

### 14.3. Test Vector Template

| Vector ID | A | B | C | D | Expected Decision | Coverage Purpose |
|---|---:|---:|---:|---:|---|---|
| V1 | T | T | T | F | T | Baseline |
| V2 | F | T | T | F | F | A independent effect |
| V3 | T | F | T | F | F | B independent effect |
| V4 | T | T | F | F | F | C independent effect |
| V5 | T | T | F | T | T | D independent effect |

### 14.4. Test Case Template

| Field | Content |
|---|---|
| Test ID | TC-AUTH-LOGIC-001 |
| Decision ID | DEC-AUTH-01 |
| Vector ID | V1 |
| Requirement ID | REQ-AUTH-01 |
| Preconditions | Active, authenticated user; resource owned |
| Input | Request and fixtures |
| Action | Send request to read record |
| Expected decision | TRUE |
| Expected response | Per API contract |
| Expected state | No side effects outside policy |
| Negative assertions | No out-of-scope data disclosure |
| Evidence | Response, state, audit/trace |
| Design status | DRAFT/APPROVED/READY |
| Execution status | NOT RUN/PASS/FAIL/... |

### 14.5. Coverage Summary Template

| Coverage Item | Numerator | Denominator | Result |
|---|---:|---:|---:|
| Conditions with both TRUE/FALSE | 4 | 4 | 100% |
| Decision with TRUE/FALSE | 1 | 1 | 100% |
| Conditions with MC/DC pair | 4 | 4 | 100% |
| Boolean combinations tested | 5 | 16 | 31.25% |
| Test cases executed | Per run | Selected tests | Calculated separately |
| Test verdicts PASS | Per run | PASS + FAIL | Pass rate |

State clearly that this is a logic-design example. If constraints eliminate combinations, the multiple-condition denominator must be the number of feasible combinations in scope, and excluded combinations must have documented rationale.

## 15. Pre-Handoff Checklist

### Logic and Requirements

- [ ] Business rule has a source and revision.
- [ ] Atomic conditions have unambiguous definitions.
- [ ] TRUE/FALSE are described in terms of observable data.
- [ ] Expression has explicit parentheses and precedence.
- [ ] NOT and OR/AND branches are tested.
- [ ] NULL/UNKNOWN/error semantics are defined.
- [ ] Constraints and infeasible combinations have justification.
- [ ] Composite conditions are decomposed when they carry distinct risks.

### Test Design and Coverage

- [ ] Truth table or equivalent analysis is documented.
- [ ] Coverage criterion is chosen and named accurately.
- [ ] Condition coverage covers both TRUE/FALSE for every condition.
- [ ] Decision coverage covers both TRUE/FALSE.
- [ ] MC/DC has independent test pairs for every condition.
- [ ] Short-circuiting is considered alongside instrumentation.
- [ ] Each test vector has a clear coverage purpose.
- [ ] Test cases include preconditions, inputs, actions, and expected results.
- [ ] Expected results check responses, state, and side effects as appropriate.
- [ ] Additional risk tests beyond the minimal set have been considered.
- [ ] Security, tenant, scope, expiry, and failure paths are considered.

### Execution and Reporting

- [ ] Each run records build, environment, data, and test revision.
- [ ] Actual results and evidence are saved.
- [ ] PASS/FAIL reflects assertion outcomes.
- [ ] BLOCKED/SKIPPED/NOT RUN are reported separately.
- [ ] Design coverage is separated from execution coverage.
- [ ] Formulas and denominators are published.
- [ ] Tool/source instrumentation versions are recorded when applicable.
- [ ] Coverage claims do not exceed the criteria genuinely achieved.
- [ ] Gaps and residual risks have owners or handling decisions.

## Conclusion

Designing tests for logical expressions begins by defining each condition accurately and writing expressions with explicit parentheses. Truth tables show the decision for each combination; condition and decision coverage verify that values and outcomes have been observed; MC/DC shows each condition can independently alter the decision. These criteria answer different questions and should never be collapsed into one generic coverage label.

A small test suite can satisfy a strong logic criterion when every vector is chosen for a clear reason. Yet a minimal vector set never replaces risk-based tests for data, dependencies, timing, tenants, caching, concurrency, and security. Document constraints, short-circuiting, NULL/UNKNOWN handling, expression versions, and execution evidence. Reports must distinguish what was designed, what was executed, and what was genuinely verified so conclusions remain auditable.
