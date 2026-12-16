# A Feature That Meets Specification Yet Fails User Needs

> **Chapter: Verification and Validation** — Module **VALIDATION_TESTING_FUNDAMENTALS**.  
> A feature can be coded strictly to specification, pass designed tests, and show no discovered technical bugs, yet users still cannot complete their work. This situation highlights the difference between **verification** and **validation**: checking whether a product meets its specification versus checking whether it serves real usage needs.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain why **conforming to specification** is important yet insufficient to conclude **meeting user needs**.
2. Distinguish the targets, questions, techniques, and limits of verification and validation; avoid mistakenly assuming they rigidly correspond to two separate test levels.
3. Analyze a concrete case: an order-lookup feature works accurately by order ID but fails to help support agents when customers only provide a phone number.
4. Build a traceability chain: **need → goal → requirement → acceptance criteria → testing → real-usage evidence**.
5. Design risk-based test cases, data, environments, manual/automated testing activities, and evaluation metrics.
6. Classify cases requiring a **defect** fix, cases requiring **requirement** clarification/addition, and cases requiring re-examining **user assumptions**.

## 2. Meeting the Spec and Meeting the Need Are Two Different Questions

In software development, teams typically move from real-world problems to requirements documents, designs, source code, and releases. Each step can introduce mismatches:

- **Real needs insufficiently understood:** documents describe a workflow users rarely follow.
- **Requirements inaccurately expressed:** authors omit conditions, user groups, contexts, or exceptions.
- **Implementation differs from requirements:** developers misunderstand or code contains defects.
- **Testing is too narrow:** tests only check a few happy paths unrepresentative of real work.
- **Context changes:** processes, regulations, tools, devices, and user behavior have evolved since the specification was agreed.

These two activities serve complementary purposes:

| Perspective | **Verification** | **Validation** |
| --- | --- | --- |
| Core question | **“Are we building the product right according to defined requirements and standards?”** | **“Are we building something fit for real needs and intended use?”** |
| Reference basis | Requirements, designs, API contracts, business rules, acceptance criteria, technical standards | User jobs/contexts, product goals, operational conditions, outcomes users must achieve |
| Target | Can be specifications, designs, source code, software components, systems, or documents | Product or solution under intended usage conditions; evaluable from prototypes to live builds |
| Typical activities | Requirements review, design review, static analysis, unit/integration/system tests against requirements | Interviews/task observation, prototype trials, usability testing, realistic UAT, pilots, usage analytics |
| Evidence | Acceptance conditions satisfied, tests with clear oracles, versioned logs/results | Users complete tasks, sufficient speed/accuracy/accessibility, needs and constraints satisfied |
| Limitation | Wrong or incomplete specs can still be implemented “correctly” | Users saying they like it does not prove safety, accuracy, or technical compliance |

These two questions are not two completely isolated phases. A **requirements review** can both verify document consistency and expose wrong assumptions about needs. A **system test** can provide verification evidence, while **UAT** can contribute to both if acceptance criteria derive from real work. The distinction lies in **what is being checked against and what conclusion is sought**, not in the testing tool's name.

### 2.1. Four Possible States

| Conforms to Spec? | Meets Real Needs? | Meaning |
| :---: | :---: | --- |
| **Yes** | **Yes** | Desired goal: implementation satisfies rules and serves real work within evaluated scope. |
| **Yes** | **No** | **Focus of this lesson:** the system does what was asked, yet that fails to solve the root problem. |
| **No** | **Yes, in one scenario** | Users may finish a task, yet the system still violates specs; risks failures elsewhere or compliance issues. |
| **No** | **No** | Both specification/implementation and user fit must be re-examined. |

You cannot conclude “fits needs” by a show of hands. You must state **who the users are**, **what job they do**, **which success criteria were agreed**, and **what evidence was collected**.

## 3. End-to-End Example: Order Lookup for Support Agents

### 3.1. Context and Initial Specification

A company has a customer support (CS) team helping check delivery status. The product team captures this requirement:

> **REQ-ORDER-01:** On the support page, authorized agents enter an **exact order code** and click “Search”. If the order with that code falls within the agent's permitted scope, the system displays the order code, delivery status, and last updated timestamp. If not found, display “Order not found”.

Technical acceptance criteria agreed by the team:

1. Entering existing code `DH-1001` within access scope → displays exact order `DH-1001` and status.
2. Entering a non-existent code → shows not-found message, reveals no other orders.
3. Results only include orders the agent is permitted to view.
4. Behavior above is checked against the specified build, data, and configuration.

The dev team builds lookup-by-code. All those checks pass in the test environment. Looking strictly at REQ-ORDER-01, the team has evidence that **the implementation conforms to the spec** within tested scope.

However, when observing a live support call, the team discovers customers typically say:

> “I want to know where my order is. I only remember the phone number I used to order; I don't have the order code.”

Agents must ask customers to dig up confirmation emails, reopen the app, or ask another department to find the code before using the feature. **Lookup-by-code does exactly what was written**, yet **does not help complete the job quickly in this common scenario**.

This is a **gap between the solution specification and real needs**, not necessarily a defect in the code-lookup algorithm.

### 3.2. Analyzing Both Perspectives on the Same Case

| Perspective | Question | Evidence in Example |
| --- | --- | --- |
| Verification | Does entering a valid code find the right order? | Test entering `DH-1001` and comparing returned code and status |
| Verification | Is a non-existent code handled properly? | Test returning not-found message per spec |
| Verification | Can an unauthorized agent view restricted orders? | Test permissions at API and UI layers |
| Validation | On real calls, do agents **have the order code** to start? | Job observation, analysis of authorized call logs |
| Validation | Given only info customers actually provide, can agents **find the right order** in acceptable time? | Task-based trials with representative users |
| Validation | Does the lookup comply with privacy rules and avoid wrong-order mix-ups? | Evaluate identity verification process, permissions, and usage results |

**Distinguishing the two “right” questions:** automated tests answer “is the order-code handler accurate?” very well, while business observation answers “do users have the inputs and feasible steps to actually use the feature?”.

### 3.3. Code and Tests Both Pass Within Specified Scope

The Python snippet below only illustrates **exact-code lookup** over orders already permission-filtered by the caller. This is a standalone example explaining a requirements gap, not code from a real system.

```python
# order_search.py
from typing import Optional


def find_order_by_code(
    visible_orders: list[dict[str, str]],
    order_code: str,
) -> Optional[dict[str, str]]:
    """Find an order matching exact code within an access-checked list."""
    for order in visible_orders:
        if order["code"] == order_code:
            return order
    return None
```

A corresponding unit test suite:

```python
# test_order_search.py
from order_search import find_order_by_code


def test_find_existing_order_by_exact_code():
    orders = [
        {"code": "DH-1001", "status": "In transit"},
        {"code": "DH-1002", "status": "Delivered"},
    ]
    assert find_order_by_code(orders, "DH-1001") == orders[0]


def test_unknown_code_returns_none():
    orders = [{"code": "DH-1001", "status": "In transit"}]
    assert find_order_by_code(orders, "DH-9999") is None


def test_empty_visible_list_returns_none():
    assert find_order_by_code([], "DH-1001") is None
```

These tests can pass against the illustrative implementation. However, **no test checks finding an order when the customer lacks the code**, because that scenario was never described in the specification. Nor does the function enforce authorization itself: in a real system, authorization must be enforced at appropriate layers and tested separately.

**Academic note:** Code and tests illustrate reasoning, not a claim that tests were executed or a real build was certified. A green unit test suite also does not prove no other defects remain.

### 3.4. Why Might a Project Team Miss This?

Product development might unfold as follows:

```mermaid
flowchart TD
    A["Goal: help customers check order status quickly"] --> B["Assumption: customer/agent always has order code"]
    B --> C["REQ-ORDER-01: search by exact order code"]
    C --> D["Code + tests checked against spec"]
    D --> E["Verification passes within test scope"]
    E --> F["Real users only have phone number"]
    F --> G["Lookup task still takes too long or fails"]
    G --> H["Validation: re-examine assumptions and needs"]
    H --> I["Update requirements, design, and test plan"]
    I --> C
```

The issue does not necessarily lie with developers or testers. An **unverified assumption “always has order code”** led to an overly narrow specification. Fixing the root cause requires revisiting the goal and usage context.

## 4. Complete Traceability: From Job-to-Be-Done to Evidence

A functional-level requirement like “search by order code” is a **concrete solution**. To evaluate its fitness, record additional layers of information:

| Layer | Question to Answer | Illustrative Example |
| --- | --- | --- |
| **Problem / Need** | What job is the user trying to finish and why? | On a call, agents must pinpoint the right order to give delivery status. |
| **Context** | Starting the task, what info, tools, and permissions do they usually have? | Customers may only share a phone number; agents use the desktop CS portal. |
| **Measurable Goal** | What counts as solving it well enough? | Rate of finding the **right order** within target time, under safe identity verification. |
| **Solution Requirement** | What behavior must the system support? | Search by code; potentially add search by other verified info after reviewing permissions and policies. |
| **Acceptance Criteria** | What are concrete inputs/outputs and boundaries? | Valid code → right result; unauthorized → no disclosure; multiple orders → way to disambiguate. |
| **Verification** | Has the implementation satisfied these criteria on which build? | Unit, API, integration, security, and UI tests with clear oracles. |
| **Validation** | Do users succeed in real/representative contexts? | Task observation, pilots, completion rate, duration, wrong-selection errors, user feedback. |

When these layers are linked, the team can trace **bidirectionally**:

- **From goal to code:** “Cut time to find right order” → scenarios to serve → requirements → implementation components → tests → post-release usage data.
- **From a failure report back:** “Agent could not find order” → which task step failed → which requirement lacked coverage → which user assumption was wrong.

A useful traceability matrix does not merely say “REQ-ORDER-01 has 10 tests.” It helps answer: **what do those 10 tests prove, and do they cover the highest-value scenarios?**

### 4.1. One Feature, Multiple User Groups

Never lump everyone together as “users” without segmentation. In an order system:

- **CS agents** need to locate the right order on a call, potentially seeing multiple orders per granted permissions.
- **Customers** want self-service status checks and usually have email, phone, or purchase history, yet privacy must be protected.
- **CS managers** want lower handling time and fewer call transfers.
- **Security / compliance / operations staff** care about legitimate access to order data and audit trails.

A lookup shortcut convenient for agents could create **personal data exposure risks** if exposed identically to unauthenticated customers. Validation must evaluate both **usefulness and safety/authorization constraints**; granting the user's first wish is not always a suitable solution.

## 5. Gathering Needs Evidence Before Changing the Feature

Before writing a requirement “search by phone number”, the team must check whether that is truly appropriate. A customer might have multiple orders on one phone number, agents might skip identity verification, or internal policy might forbid lookups by personal info without extra controls.

### 5.1. Stating Assumptions as Things to Verify

Example:

| Assumption | Evidence to Seek | What If the Assumption Is Wrong? |
| --- | --- | --- |
| Agents usually have order codes | Call observation, authorized task logs, user interviews | Code lookup alone cannot support most tasks |
| A phone number uniquely identifies one order | Check rate of multi-order numbers, mock/anonymized data | Need a selection/disambiguation step, never auto-open the first match |
| Lookup by phone is permitted | Review permissions, customer verification workflow, data protection rules | Must design a verification flow or alternative identifier |
| Adding a search box cuts handling time | Task study, prototype trial, pilot, and before/after comparison | Might need to redesign the whole support workflow rather than adding a field |

**Note:** observing one agent struggle is not enough to conclude the whole team shares the exact need. Select representative users and scenarios, document sampling, check exceptions, and watch for bias.

### 5.2. Validation Methods and Appropriate Questions

| Method | How to Use | Evidence and Limitations |
| --- | --- | --- |
| **Contextual interviews** | Ask agents about recent calls, available info, steps taken, and bottlenecks | Reveals motives and context; retrospective answers can be biased |
| **Observing real work** | Shadow valid calls per internal policy, note steps and exception handling | Sees real behavior and tools; requires protecting customer data |
| **Prototype testing** | Present options like code search, verified-phone search, or filtered lists; ask users to finish tasks | Catches hurdles early before full coding |
| **Task-based usability test** | Representative users perform tasks on test data; observe outcomes and friction | Measures completion and interactions; scripts must not be leading |
| **Business-workflow UAT** | Business reps check lookups and call-handling coordination | Demonstrates fit with agreed business criteria; does not replace technical testing |
| **Pilot / limited rollout** | Track a group in live usage with support/rollback plans | Evidence in near-real setting; must isolate workflow, traffic, and training effects |
| **Post-release analytics** | Track lookup success rates, repeat steps, duration, and errors per data policy | Detects trends over time; misused metrics easily mislead conclusions |

**Do not equate “users like the UI” with “the problem is solved”.** A sleek screen may score well yet return the wrong order; conversely, an accurate feature that is awkward to use may drive users back to manual workarounds.

## 6. Designing a Task-Based Validation Test

To clarify the difference from functional testing, consider a **hypothetical study scenario**:

> An agent is handling a customer call. The customer provides the phone number used at checkout, but cannot read an order code. The agent has completed the required identity verification step. Locate the **right recent order** the customer is asking about and report its delivery status.

### 6.1. Defining Outcomes Before Testing

| Attribute | Recommended Recording Method |
| --- | --- |
| **Task success** | Located **right order**, viewed **right status**, and completed verification workflow; did not pick another order |
| **Time on task** | Measured from when the agent receives customer info until confirming the right status |
| **Error rate** | Count of wrong-order selections, skipped verification steps, or asking customer for unnecessary steps |
| **Workaround** | Had to transfer teams, ask for code, check external spreadsheets, or ask a supervisor? |
| **User feedback** | Confusing points, missing info, time sinks, and confidence when answering customer |
| **Safety guardrail** | No showing other customers' data and no bypassing permissions to inflate completion rates |

An **illustrative trial target** agreed upfront by PO and business stakeholders might be: “At least 10 of 12 tasks locate the right order within 90 seconds, with zero verification-workflow violations.” These numbers are **examples to learn measurement design only**; they are not industry standards or automatically right for every product.

Suppose an initial trial of 12 phone-only tasks sees **2/12** completed accurately within 90 seconds, with most having to ask for the code. You can record:

- Completion rate under defined conditions: **2/12 = 16.7%**.
- Evidence that the “code-only lookup” solution **does not adequately serve the tested scenario group**.
- Cannot generalize to “all agents only have a 16.7% success rate”; sample size is small and task selection is limited.
- Cannot conclude “simply adding phone search will hit the goal”; the new option must also be tested.

### 6.2. Avoiding Common Study Design Errors

1. **Do not pre-instruct how to search:** if the goal is discovering natural workflows, give the task and typical info; do not say “click the search-by-code box”.
2. **Do not shift success definitions after seeing results:** if the goal was finding the right order in 90 seconds, do not downgrade it to “opened the search screen” to report better numbers.
3. **Do not use an overly clean dataset:** include customers with multiple orders, varied statuses, canceled orders, lookalike info, or partial info within valid scope.
4. **Do not misuse sensitive data:** prepare test fixtures or sanitize data per permissions and policies, avoiding observers viewing real customer data unnecessarily.
5. **Do not measure only speed:** finding the wrong order quickly or leaking data is a severe failure.
6. **Separate doable from non-doable scenarios:** if a user lacks verification info, the right result may be **denying access and guiding next steps**, not forcing an order open at all costs.

## 7. Turning Validation Evidence into New Verifiable Requirements

Study findings may show the need for a search flow matching info users actually hold. Teams should compare alternatives: searching by verified data, generating lookup codes from authenticated channels, logged-in order history, or integrating with existing CRM tools.

Suppose after evaluating workflows and data protection, the team agrees on an **illustrative** option for authorized agents:

> **REQ-ORDER-02:** After completing procedural customer verification, authorized CS agents can look up orders within permitted scope using a normalized phone number. If multiple matching orders exist, the system provides enough **permitted-to-display** details to distinguish them; it must not arbitrarily auto-select one order as the customer's target.

> **REQ-SEC-02:** Unauthorized users or sessions that have not passed mandatory verification cannot retrieve another customer's order details via this feature. Lookups are logged per applicable access and data-protection policies.

These two examples are **proposed requirements after assumptions were checked**, not a ruling that phone search is always permitted. Real designs require approval from business, security, and data owners.

### 7.1. Writing Acceptance Criteria in Testable Form

| Criterion ID | Condition | Expected Behavior |
| --- | --- | --- |
| AC-02-01 | Authorized agent, customer verified, normalized phone matches one order in scope | Displays the right order and viewable status |
| AC-02-02 | Authorized agent, phone matches multiple orders | Displays matching list; requires identifying the right order, does not auto-open an arbitrary result |
| AC-02-03 | No matching order in access scope | Not-found message per UI/API contract; reveals no out-of-scope orders |
| AC-SEC-01 | Unauthorized user or mandatory verification incomplete | Denies action and exposes no order data |
| AC-02-04 | Phone entered in allowed formats (e.g., spaces, country code) | Normalizes and matches consistently per defined rules |
| AC-02-05 | Customer provides insufficient info for verification | Guides next steps; does not bypass verification workflow |

Further clarification is needed on **phone normalization rules, shared-number behavior, agent scope, rate limits, log retention, and permitted display fields** before implementation. If undefined, a test cannot unilaterally decide what is right for these cases.

### 7.2. Updated Traceability Matrix

| Goal / Need | Requirement | Planned Verification | Planned Validation |
| --- | --- | --- | --- |
| Lookup when customer knows code | REQ-ORDER-01 | Unit/API tests for exact match, not-found, permissions | Task test with agents holding code |
| Lookup when customer only has verified phone | REQ-ORDER-02 | Unit tests for normalization; integration/API tests for single/multiple orders | Task test for no-code scenario; observe rate of finding **right order** |
| Prevent unauthorized order disclosure | REQ-SEC-02 | Permission, API, security tests; logging review | Check verification workflow and actions with representative roles |
| Reduce call handling time | Business goal tied to REQ-ORDER-01/02 | Check behavior and performance per technical specs | Completion time, transfer rate, step count, pilot impact |

**Meaning of traceability:** if all REQ-ORDER-02 tests turn green yet the rate of finding the right order remains low, re-examine the **usage flow, data quality, verification process, goals, and assumptions**, rather than merely writing more tests for the same input action.

## 8. Testing the Improved Feature from Both Perspectives

With new requirements, the team needs both **verification** for the new spec and **validation** for the original task. Each contributes different evidence:

### 8.1. Test Cases to Verify Implementation

| Test ID | Level | Condition / Data | Expected Result |
| --- | --- | --- | --- |
| VT-01 | Unit | Code `DH-1001` exists in permission-filtered list | Returns exact order `DH-1001` |
| VT-02 | Unit | Code does not exist | Returns no other order |
| VT-03 | Unit | Phone formatted across supported variations | Normalizes consistently without colliding distinct numbers |
| VT-04 | Integration/API | Authorized agent, customer verified, one matching order | Returns right data within allowed scope |
| VT-05 | Integration/API | Same phone linked to two different orders | Returns matching list; does not wrongly pick one |
| VT-06 | Security/API | Unauthorized agent / missing verification | Rejects per contract; leaks no info |
| VT-07 | Integration | Order just changed status, system uses caching | Status meets agreed freshness/consistency rules |
| VT-08 | System/E2E | Customer has multiple orders; agent performs lookup steps | UI/API allows picking right order and displays confirmed status |
| VT-09 | Non-functional | Large dataset and traffic defined in performance specs | Response time within acceptable limits, no info leak |

**Test data** should cover valid/invalid codes, new/delivered/canceled orders, single customers with multiple orders, numbers differing by only a few digits, country-code formats, authorized and unauthorized users, cached environments, and updated records.

For personal data, use **synthetic/anonymized fixtures**; never copy real customer lists into test suites. Authorization checks must verify API or data-layer behavior, not merely rely on hidden UI buttons.

### 8.2. Scenarios to Validate Fitness

| User Scenario | Job to Complete | Validation Evidence |
| --- | --- | --- |
| Customer has order code | Look up status and answer customer | Right order, right status, time, real steps |
| Customer only has phone after verification | Find the exact order customer asks about | Completion rate, duration, transfers or workarounds |
| One phone linked to multiple orders | Identify right order without guessing | Wrong-order errors, distinguishability, and confidence |
| Cannot verify identity | Protect info and guide safe next steps | No data exposed; agent understands follow-up workflow |
| New agent using system | Complete task independently with existing guidance/design | Need for help, interaction errors, accessibility |
| Peak hours with high volume | Maintain workflow and helpful response | Task completion under representative load, interruptions, or emerging manual steps |

Neither table replaces the other. **VT-05 passing** proves the software returns a list per rules; **users picking the wrong order during trials** may indicate displayed info lacks sufficient differentiation. That calls for analyzing display design and requirements, even when the API has no defects.

### 8.3. How Should Manual and Automated Testing Divide Roles?

- **Automate** repeatable, deterministic checks: code lookup, data normalization, permissions, single/multiple match handling, API states, post-fix regressions, and testable security constraints.
- **Targeted manual testing** for behavioral observation: do agents understand messages, can they tell two orders apart, is verification clear and feasible, do multi-request calls cause confusion?
- **Combine at system level:** use automation for test-data setup and technical checks; use representative users to observe task completion. Timing can be measured automatically, provided metrics remain meaningful and do not incentivize skipping security steps.

There is no basis to claim “validation is always manual” or “verification is always automated.” Purpose, oracle, and real-use representativeness matter more than tool type.

## 9. Preparing Environments and Data for Valid Conclusions

“Right spec, wrong need” checks are heavily influenced by how data and context are prepared:

1. **Version identification:** record commit/build, API version, feature flag states, and environment. Results from old builds do not automatically apply to new ones.
2. **Representative data:** prepare orders in varied states, customers with single/multiple orders, lookalike orders, and not-found cases; keep data consistent across trials.
3. **Roles and permissions:** create authorized and unauthorized agents, verified/unverified states, and teams/orgs with distinct data scopes.
4. **Realistic paths:** test via the screens and tools agents actually use, with representative call flows and interruptions.
5. **Dependencies:** connect to order services, status updates, caches, and data sync; when mocking, document what remains untested against real dependencies.
6. **Operational conditions:** slow networks, high load, browsers and devices matching real work; add accessibility testing when user groups require it.
7. **Data protection:** create test fixtures lawfully, restrict log/research-tool collection, and avoid leaking real info in screenshots or reports.

For example, a usability session giving agents **only one order per phone number** may look great, yet fails to prove the product handles “one customer with multiple orders”. If multi-order cases are frequent, deliberately include them in task sets.

## 10. Identifying the Right Issue Type: Defect or Need Gap?

When users say “the feature doesn't work”, do not hastily label every complaint a **bug**; nor dismiss it because “it follows the docs”.

| Situation | Initial Working Classification | Appropriate Action |
| --- | --- | --- |
| REQ-ORDER-01 specifies code lookup; entering valid code shows wrong order | **Defect / failure against specification** | Reproduce, log defect, fix, and regression test |
| REQ-ORDER-01 works right; customer only has phone so agent cannot find order | **Need gap / missing requirement scope** | Research need, propose new capability, assess permissions and product priority |
| Spec says “fast search” without defining data, context, or time threshold | **Insufficiently verifiable requirement** | Clarify criteria before concluding pass/fail |
| System finds right order yet exposes another customer's order to unauthorized agent | **Security defect or requirement/constraint breach**, even if convenient | Investigate urgently by impact; never trade security for completion rate |
| After adding phone search, agents still pick the wrong order from multi-order lists | **Possible design gap, requirement gap, or defect** | Check acceptance criteria, observe behavior and root cause before classifying |
| Needs shift due to a new support workflow | **Context / requirement change** | Update goals, specs, tests, and docs |

**One real-world problem can spawn multiple work items:** fixing an existing defect, adding a user story, refining design, adjusting support workflows, changing data, or training. What must stay consistent is **evidence and rationale for the decision**.

### 10.1. Writing Actionable Reports

For the “customer lacks order code” issue, a research/proposal report should cover:

- **User problem:** during calls, customers often lack order codes; agents switch steps and prolong lookup time.
- **Observation scope:** number of recorded cases, agent groups, support channels, timeframe, and study conditions.
- **Impact:** incomplete tasks, increased duration, call transfers, risk of wrong-order selection.
- **Evidence:** scenarios, task-trial results, permitted user quotes, and metrics with clear methodology.
- **Options and risks:** lookup alternatives, identity verification conditions, permissions, and data; what needs further study.
- **Success acceptance criteria:** both verification and validation, plus decision owner.

Never write “Code-search implementation has a bug because it fails when entering only a phone number” if **phone search is not in the functional contract**. That phrasing leads to modifying software that already meets its specified goal without clarifying the new goal.

## 11. Assessing Coverage by Risk, Not Just Test Count

For order lookup, risks can be analyzed by **impact if it happens** and **likelihood in usage context**. Below is a qualitative example that must be calibrated with real project data.

| Risk | Consequence | Priority Activity |
| --- | --- | --- |
| Valid code displays **wrong order** | Giving wrong info, mishandling order | Unit/API/integration tests on similar data; strict postconditions |
| Cannot find order when customer lacks code | Longer calls, transfers, unsupported customer | Task-based validation; measure completion rate and duration |
| Phone lookup opens another customer's order | Data breach, customer harm | Evaluate permissions, identity verification, unauthorized-access tests |
| One phone links to many orders | Picking wrong order or reporting wrong status | Test multi-result lists; usability test differentiation design |
| Stale order status from cache | Giving outdated info on calls | Integration tests for data freshness per spec; check notification flow |
| Slow service at peak hours | Unable to finish task on time | Performance test under representative load; task test under realistic conditions |

A “**100% test pass**” report can still miss the entire no-code scenario. Similarly, **high code coverage** does not prove agents find the right order or avoid picking wrong results. Look across multiple dimensions:

| Metric | What Info It Gives | Limitations |
| --- | --- | --- |
| **Requirement coverage** | Which requirements have linked test activities | If requirements omit core needs, 100% coverage still lacks value |
| **Code/branch coverage** | Which code regions or branches executed | Does not prove oracles are right or business scenarios complete |
| **Test pass rate** | Outcome of executed tests on a specific version/environment | Does not evaluate undesigned scenarios |
| **Task success rate** | Rate of completing the **right task** in defined trials | Depends on sample representativeness, task design, and success definition |
| **Completion time** | Interaction efficiency in measured context | Can be “improved” by skipping safety controls |
| **Risk coverage** | Degree of evidence generated for high-impact scenarios | Cannot guarantee no unknown risks exist |

Good teams document **which scenarios remain untested**, **which assumptions remain unconfirmed**, **which defects remain open**, and **who accepts residual risk**. Test rates are decision-support data, not an absolute certificate that a product is useful.

## 12. From Design to Handover Decisions

A practical workflow can use these checkpoints:

| Stage | What to Verify? | What to Validate? |
| --- | --- | --- |
| **Before locking solution** | Are requirements consistent, terminology clear, acceptance conditions sufficient? | Do problem, user groups, and assumptions have fitting evidence? |
| **When prototype exists** | Do steps, info, and basic flows match design? | Do representative users understand and complete tasks? |
| **When code is complete** | Do unit, API, integration, security, and system tests prove the spec? | Do realistic scenarios stay viable with the emerging solution? |
| **Before release** | Do critical requirements pass on the exact build/artifact? What severity are open defects? | Do high-risk tasks have enough study/UAT/pilot results? Are fallback steps ready when info is missing? |
| **Post-release** | Does the system meet contracts and defined SLOs? | Are tasks completed steadily? Does feedback signal changing needs? |

Handover decisions must explicitly state **the scope the product actually satisfies**. For instance: a team may deliberately ship v1 **supporting only code-based lookup**, if that scope is approved by the product owner and users are guided on handling other cases. Yet it must not report that v1 “reduced lookup time across all support calls” without evidence.

### 12.1. A Feature-Level “Release Readiness” Checklist

- [ ] Clearly identified **target users**, **jobs to be done**, and **context**.
- [ ] Key requirements and acceptance criteria have IDs and are verifiable.
- [ ] Appropriate functional, exception, permission, and performance tests ran on the exact build intended for handover.
- [ ] Tested at least high-risk user scenarios; completion rates and study limits are known.
- [ ] Multi-order, missing-info, and unauthorized-access cases have agreed safe behavior.
- [ ] Evidence exists for test pass/fail, defects, environment limits, and residual risks.
- [ ] Release notes, agent guides, and user support steps accurately reflect product capabilities.
- [ ] Mechanisms exist to collect feedback and measure post-release impact per data policy.

## 13. An Immediately Applicable Combined V&V Process

You can follow this cycle for each feature:

```mermaid
flowchart LR
    A["Understand user tasks and context"] --> B["State assumptions, goals, risks"]
    B --> C["Design solution & acceptance criteria"]
    C --> D["Review, code, test per spec (verification)"]
    D --> E["Evaluate tasks with users (validation)"]
    E --> F{"Both evidence sets sufficient for scope?"}
    F -->|"No"| G["Analyze defects, requirement gaps, or assumptions"]
    G --> B
    F -->|"Sufficient, risk accepted"| H["Deliver specific build and monitor"]
    H --> I["Usage feedback, shifting context"]
    I --> A
```

Actionable breakdown:

1. **Describe problem before solution:** “Agents need to find the right order during calls” is clearer than “build a search button”.
2. **Identify who and when:** know what data agents usually have, their permissions, and failure modes.
3. **Set hypotheses and success criteria:** e.g., reduce time to locate the right order without weakening identity verification.
4. **Design verifiable requirements:** behavior, inputs, outputs, boundaries, errors, permissions, and performance.
5. **Run verification continuously:** reviews, unit/integration/system testing, security, regression, logging evidence per build.
6. **Run validation with representative work:** prototype trials, task tests, UAT/pilots; measure metrics while observing why tasks fail.
7. **Handle findings by type:** fix defects in implementation; revise requirements/solutions for need gaps; run extra research for unproven assumptions.
8. **Deliver and keep learning:** publish scope limits, track risks and feedback; re-evaluate if context shifts.

## 14. Self-Assessment Exercises and Suggested Answers

### Exercise 1 — Choosing the Right Test Question

A team builds an “Export CSV Report” feature. Tests confirm every row has all columns, encoding, and delimiters matching the specification. Yet accountants cannot import the file into their current reconciliation process without manual editing.

**Question:** Which part is verification? Which part is validation? Is there necessarily a defect in the CSV generator function?

**Hint:** Testing file structure against the spec is verification. Checking whether accountants can complete reconciliation with that file is validation. If the function outputs the requested format, there may be **no defect in the function**; integration needs, output specs, and real data should be reviewed. If the spec already required the accounting system's accepted format and code violated it, then it is a defect to fix.

### Exercise 2 — Upgrading Acceptance Criteria

Current requirement: “Agents must search orders quickly and easily.”

**Question:** Write two functional acceptance criteria, one security criterion, and one validation criterion.

**Reference Answer:**

- Functional: “When entering an existing order code, an authorized agent can view the matching code and status.”
- Functional: “When a verified phone number matches multiple orders, display the matching list and let the agent choose; never auto-open an arbitrary order.”
- Security: “Unauthorized roles or sessions lacking completed verification must not receive out-of-scope order data.”
- Validation: “In trials with no-code customer tasks, the rate of agents finding the right order meets the threshold agreed by the PO before testing, with zero verification-workflow violations.”

Exact timing metrics and thresholds must be defined from context and risk, never picked arbitrarily as universal standards.

### Exercise 3 — Reading Test Results

Version A has 100% test pass and 93% branch coverage. Across 12 phone-lookup tasks during observation, only 2 tasks succeeded; agents regularly had to find the code via another tool.

**Question:** What can be concluded, what cannot yet be concluded, and what should happen next?

**Hint:** There is evidence that executed tests passed on the specific build/environment, yet most **tasks in the study sample** remain unsolved. You cannot conclude the overall user success rate is 16.7%, nor conclude the code-search algorithm is buggy when the spec never asked for phone lookup. Review the assumption that users have codes, evaluate alternatives and data safety, add acceptance criteria, then run both verification and validation for the improved version.

### Exercise 4 — Resolving Conflict Between Convenience and Security

A proposal suggests letting **anyone** enter a phone number to view all orders for that number because it is easier to find.

**Question:** Why is this not an appropriate solution even if it raises task success? Outline next evaluation steps.

**Hint:** Open lookups can expose customer data to unauthorized parties; speed gains do not offset that risk. Evaluate permission models, verification workflows, multi-order handling, alternative identifiers, and related data requirements. The chosen solution must **enable valid task completion** while **preserving data protection constraints**.

### Exercise 5 — Classifying Incoming Information

Mark each case as a **defect**, **need gap**, or **insufficient information**:

| Observation | Suggested Classification | Reason |
| --- | --- | --- |
| Entering `DH-1001` displays `DH-1002`, violating REQ-ORDER-01 | Defect | Implementation fails to meet specification |
| Entering `DH-1001` returns the right order, yet users lack the code | Need gap | Existing feature does not cover the real task |
| Agents say “it's slow” with no threshold, metrics, or context | Insufficient information | Need to define performance requirements and suitable measurements |
| API test passes, yet returned data might belong to another customer | Insufficient info to conclude cause; investigate security risk | Must verify permission rules, test data, and actual behavior before formal classification |

---

## Key Takeaways

**Verification** generates evidence that an artifact/product fulfills defined requirements, criteria, and standards. **Validation** generates evidence that the solution **fits user needs and intended use in the expected context**. The two complement each other: if a spec omits an important scenario, code and tests can be completely “right” per spec while the product still fails to help users achieve their goal.

When facing that situation, do not ask only **“Did the tests pass?”**. Also ask **“Which need was the test designed from?”**, **“What do users actually have when starting the job?”**, **“Did they finish accurately and safely?”**, and **“Which version, environment, and user group does the evidence apply to?”**. That chain of questions transforms testing from mere technical discrepancy detection into part of building a genuinely useful product.
