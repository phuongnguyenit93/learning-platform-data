# Issues That Can Be Detected Before Running a Program

> **Learning Objectives:** After this lesson, learners can (1) explain static testing and distinguish it from dynamic testing; (2) identify the types of issues that can be found when examining requirements, designs, source code, configurations, and test documentation without executing the program; (3) distinguish manual reviews from automated static analysis and choose the appropriate approach; (4) organize review activities with clear objectives, roles, and criteria; (5) read static analysis results, evaluate false positives/false negatives, and prioritize resolution by risk; (6) integrate static testing into development workflows and CI; and (7) understand the limitations of static testing and know when dynamic testing is needed.

This lesson belongs to the **Static and Dynamic Testing** chapter of the **VALIDATION_TESTING_FUNDAMENTALS** module. The module builds software testing foundations from distinguishing *error – defect – failure* and *verification – validation*, testing levels and types, to test case design, data/environment preparation, choosing manual or automated testing, defect logging, and risk-based coverage evaluation. This lesson answers the question: **Before running the program, what issues can we detect in requirements, designs, source code, and other work products?**

## 1. What Is Static Testing?

**Static testing** is the activity of evaluating a work product without needing to execute the program under test. Subjects can be requirements, user stories, acceptance criteria, architectures, designs, source code, configurations, test scripts, operational documentation, or data models.

Static testing is commonly performed in two complementary ways:

- **Manual review:** humans read, analyze, ask questions, and discuss the work product.
- **Automated static analysis:** tools inspect structures, rules, data flows, or dangerous patterns in the work product without running the application along real usage flows.

For example, before running an ordering application, a reviewer can discover that the requirement "eligible orders receive a discount" does not define whether the minimum threshold includes values equal to the threshold. A code analysis tool can warn about unused variables, unreachable conditional branches, or input data used without validation.

**Not executing the program** is the core characteristic. Parsing, type checking, linting, scanning source code, or reviewing does not require running application behavior to observe outputs. Some steps such as building may generate artifacts, but if the activity only analyzes structure without executing the program under test, it still belongs to static checking according to its purpose.

### 1.1. How Do Static Testing and Dynamic Testing Differ?

| Aspect | Static Testing | Dynamic Testing |
|---|---|---|
| Is the target program executed? | No | Yes |
| Common objects | Requirements, designs, code, configurations, test scripts, documentation | Running application or component |
| How issues are found | Reviews, syntax/type/flow analysis, rules and patterns | Providing inputs, performing actions, observing outputs/states/side effects |
| Good at detecting | Ambiguity, inconsistency, standard violations, code smells, some flow issues and security patterns | Runtime behavioral errors, integration errors, timeouts, race conditions, performance and real UX issues |
| When it can be performed | As soon as a work product is created, even before code is complete | When executable software or components exist |
| Example | Reviewing acceptance criteria; analyzing code for dangerous dereferences | Running API tests with null data; measuring response time |

The two approaches do not replace each other. Requirements review can detect missing rules before coding; dynamic tests can confirm the real system handles inputs properly when conditions are met. Static analysis can warn of a risky flow, but only testing in a suitable environment reveals actual system behavior under concrete conditions.

### 1.2. Static Testing Is Not Only for Developers

Work products across many stages can be examined:

- **Requirements:** user stories, acceptance criteria, business rules, non-functional requirements.
- **Design:** architecture, flow diagrams, data models, API contracts, state machines.
- **Source code:** source code, migrations, scripts, configurations.
- **Testing artifacts:** test plans, test cases, test data, automation scripts, expected results.
- **Operations:** runbooks, deployment guides, rollback procedures, monitoring rules.
- **User documentation:** notification copy, user guides, help text, display policies.

If a team only reviews code without reviewing requirements and test cases, many issues may already have been introduced before programming began.

## 2. Why Is Static Testing Valuable?

A mistake in requirements can propagate into design, code, tests, and documentation. If caught during requirements review, the team can fix an example or wording. If caught only after release, fixing it can impact data, users, integrations, and operational procedures.

Static testing helps:

1. **Detect early:** find issues while work products are still easy to modify.
2. **Prevent defect propagation:** clarify requirements and designs before they become wrong code and tests.
3. **Improve maintainability:** spot hard-to-understand structures, duplication, and unnecessary dependencies.
4. **Improve testability:** detect missing observable states, hard-to-set-up data, or hard-to-replace dependencies.
5. **Increase consistency:** verify coding standards, contracts, naming, documentation, and security rules.
6. **Reduce investigation cost:** reviewers can pinpoint the location and reason of an issue before complex failures occur.
7. **Support compliance:** produce evidence that required reviews or controls were carried out.

The benefit is not just the count of defects found. A single review can prevent the whole team from building the wrong feature, or help testers write the right test oracle from the start.

### 2.1. Early Detection Does Not Mean Every Issue Is Cheap or Easy to Fix

An architectural issue may be detected early and still require major changes. A security warning may require expert confirmation. An ambiguous requirement may require multiple stakeholders to clarify. Static testing creates the opportunity for early resolution; it does not guarantee every issue is simple.

## 3. Types of Issues Detectable in Requirements and Specifications

Requirements review is one of the highest-impact forms of static testing because it helps the team establish the right thing to build and verify.

### 3.1. Ambiguous or Multi-Interpretable Requirements

Example:

> "The system must process payments quickly and securely."

The words "quickly" and "securely" lack measurable criteria. One developer might interpret response time as 2 seconds, another as 10 seconds; "securely" might be taken as using HTTPS only, whereas the requirement also needs authorization, data protection, and duplicate-submission prevention.

Review questions:

- Quickly under what load and for which operation types?
- Measured from which point in time to which point in time?
- Who is allowed to view or modify transactions?
- On timeout, how must the system notify and persist state?
- Are there requirements for auditing, retention, or sensitive data?

### 3.2. Missing Requirements or Omitted Boundary Cases

Example:

> "Coupon applies to orders from 500,000 VND."

Unclear points:
- Is an order of exactly 500,000 VND eligible?
- Is the order value calculated before or after shipping fees?
- Is a coupon expiring at the exact current timestamp accepted or rejected?
- What if the customer has used up their allowance?
- What if two requests apply the code nearly concurrently?

An experienced reviewer can propose decision tables and boundary examples before the team writes code.

### 3.3. Contradictory or Inconsistent Requirements

Examples:
- One section of documentation states cancelled orders cannot be paid.
- Another API contract allows a payment callback to transition a cancelled order to PAID.
- Business policy states only support staff can issue refunds, while acceptance criteria allow customers to self-refund in any state.

Reviews must uncover contradictions across documents, versions, user groups, and workflows. If no authorized person has resolved it, record a clear open question; do not pick one rule arbitrarily to proceed.

### 3.4. Unverifiable Requirements

Examples:
- "User-friendly interface."
- "Data is always accurate."
- "The system never fails."
- "Search must be very good."

These must be translated into observable criteria with scope and evaluation methods. Not every requirement reduces to a single number; a usability criterion can specify tasks, user groups, observation methods, and acceptance conditions.

### 3.5. Requirements Missing Sources and Approvers

An acceptance criterion may be clearly written yet lack business sign-off. In that case, tests may consistently verify an unapproved rule.

Reviews should ask:
- Which contract, policy, or decision does this rule come from?
- Who is the business owner?
- Have expected examples been confirmed?
- If two documents conflict, which source is authoritative?
- Which requirement version applies to the release?

### 3.6. Checklist-Based Requirements Review Example

| Criterion | Question | Problem Indicators |
|---|---|---|
| Completeness | Are main flows, exceptions, and error states covered? | Only happy path described. |
| Clarity | Do terms and conditions have a single interpretation? | "Fast," "valid," "success" undefined. |
| Consistency | Any conflicts with other requirements/APIs/policies? | Same state has two definitions. |
| Verifiability | Can pass/fail or an evaluation method be determined? | No expected result or observable criteria. |
| Feasibility | Any unconfirmed dependencies, data, or constraints? | Relies on a partner API without a contract. |
| Traceability | Are ID, source, and approver present? | Unknown who approved or which version applies. |
| Risk alignment | Are consequences of errors addressed? | Ignores data, money, permissions, or safety. |

## 4. Issues Detectable in Design and Architecture

Design reviews help detect logic gaps or integration risks before decisions become hard to change.

### 4.1. Incomplete Business Flows and States

For example, a payment state machine has only PENDING and PAID, failing to describe:
- FAILED,
- UNKNOWN/PENDING_REVIEW on timeout,
- duplicate callbacks,
- out-of-order callbacks,
- refunds,
- order cancellation while payment is in progress.

Reviewers can ask: if the provider has captured payment but the callback is delayed, what will the system do? If the callback arrives twice, does state transition twice? If an order is already cancelled, may a late callback mark it as paid?

These are design issues detectable before running the application.

### 4.2. Missing or Inconsistent Integration Contracts

Points to examine:
- Request/response schemas and versions.
- Authentication/authorization rules.
- Error codes and semantics of each status.
- Timeouts, retries, idempotency.
- Ordering and duplicate message delivery handling.
- Pagination, sorting, and filtering rules.
- Version compatibility and handling of new/missing fields.
- How sensitive data is transmitted or stored.

An API contract that does not clearly define timeouts and retries can cause client and server to handle the same situation in two different ways.

### 4.3. Data and Invariant Risks

Review data models for:
- Missing foreign keys or unique constraints.
- Status fields capable of accepting invalid values.
- Inappropriate monetary data types/precision.
- Data relationships failing to reflect business rules.
- Migrations incompatible with legacy data.
- Missing history or audit trail for required change tracking.

For example, if a payment intent must be unique, the design needs a mechanism protecting that invariant in the right place. Relying solely on the client "promising not to send duplicates" is a weak assumption.

### 4.4. Hard-to-Test or Hard-to-Observe Designs

Warning signs:
- No way to inspect final state without direct internal access.
- System clock read directly, making expiration date tests hard to reproduce.
- External services lacking sandboxes or adapters for test substitution.
- No correlation ID to link requests, events, and callbacks.
- Business logic mixed with I/O, hard to test independently.
- Shared data causing parallel tests to collide.

Reviews can recommend dependency injection, clock abstraction, clear contracts, test seams, and appropriate telemetry. Testability should be treated as a design attribute.

### 4.5. Example: Reviewing a Payment Flow Diagram

~~~mermaid
flowchart TD
  A["Client sends payment request"] --> B["Order service creates PaymentRequest"]
  B --> C["Payment provider processes"]
  C --> D{"Response received?"}
  D -- "Success" --> E["Update status to Paid"]
  D -- "Failure" --> F["Update to Failed"]
  D -- "Timeout" --> G["No handling state defined"]
~~~

The reviewer notices the timeout branch has no lookup/reconciliation step and leaves unclear whether the order is held or cancelled. Questions to ask:
- Can the system query the provider by transaction ID?
- Is the client allowed to retry immediately?
- Is there a risk of creating a new transaction while the old one is still processing?
- Who is responsible for handling the indeterminate state?
- Is any notification sent to the customer while waiting?

A review can clarify these questions before coding, after which the team adds dynamic tests for the agreed states.

## 5. Issues Detectable in Source Code

Code reviews and static analysis can detect many types of defects or risk indicators.

### 5.1. Syntax, Data Type, and Structural Errors

Some issues are caught by parsers, compilers, or type checkers:
- Missing brackets or invalid syntax.
- Calling functions with wrong argument counts/types.
- Using undeclared variables.
- Returning incompatible types.
- Failing to handle an enum branch or nullable type in languages with type checking.

These errors are typically caught early, before running functional tests.

### 5.2. Unused Variables, Branches, and Redundant Code

Static analyzers/linters can warn about:
- Unused variables or imports.
- Unreachable code.
- Conditional branches that are always true or always false.
- Expressions with no effect.
- Overly complex functions or duplicated logic.
- Variables overwritten before being read.
- Deprecated APIs or libraries.

Not every warning is a defect. For instance, an unused variable might be work in progress or a missed bug; context and project conventions must be checked.

### 5.3. Null, State, and Exception Handling Errors

Pseudocode example:

~~~ts
function getCustomerEmail(order: Order): string {
  return order.customer.email.toLowerCase();
}
~~~

If customer or email can be null/undefined in real data, the code risks dereferencing a nonexistent value. A review can require:
- Defining data invariants.
- Validating before use.
- Returning an appropriate domain error.
- Handling legacy data if permitted by contract.

A flow analysis tool can warn about paths with potential null dereferences. However, conclusions depend on analysis capability and data assumptions; dynamic tests are still needed to verify relevant input cases.

### 5.4. Logic Conditions and Boundary Bugs

Example:

~~~ts
if (subtotal > minimumAmount) {
  applyCoupon();
}
~~~

If the requirement states "at or above the threshold," the condition likely needs to be >=. Requirements review and code review can spot the mismatch without running the application if the reviewer knows the business rule.

Other logic issues:
- Using AND instead of OR.
- Comparing with wrong units or precision.
- Reversing condition order.
- Branches failing to cover a state.
- String comparisons violating locale/case rules.
- Using wrong default values when fields are missing.

### 5.5. Resource and Error-Handling Bugs

Detectable indicators:
- Files/streams/connections not closed on certain paths.
- Exceptions swallowed or logged only generically.
- Unbounded retries.
- Missing timeouts on dependency calls.
- Cleanup skipped when exceptions occur.
- Sensitive data written to logs.
- Operations with side effects executed before validation completes.

Some resource errors only occur at runtime or depend on frameworks; static analysis can spot suspicious patterns but does not prove full behavior.

### 5.6. Security Risks in Code

Tools and reviewers can find:
- Hard-coded secrets/tokens/credentials.
- SQL queries concatenating untrusted input.
- Outputs not contextually encoded.
- Missing authorization checks on a call path.
- Inappropriate cryptographic algorithms or APIs.
- Overly permissive debug or CORS configurations.
- Dependent libraries with known vulnerabilities.

Dangerous query example:

~~~ts
const sql = "SELECT * FROM users WHERE email = '" + inputEmail + "'";
db.query(sql);
~~~

A review can spot that direct input concatenation into SQL creates an injection risk. The fix is using parameterized queries or the platform's equivalent safe mechanism. After fixing, appropriate dynamic testing is needed to verify behavior and actual controls.

### 5.7. Code Smells and Maintainability Issues

Indicators:
- Overly long functions with multiple responsibilities.
- Classes coupled to too many components.
- Duplicated business logic across multiple places.
- Unclear variable/function names.
- Unexplained magic numbers.
- Multiple boolean flags making flows hard to follow.
- Unnecessary or overly complex abstractions.
- Comments outdated relative to code.

Code smells are not automatically defects. They are signals about readability, changeability, testability, and maintainability; evaluate them in context rather than refactoring every warning blindly.

## 6. Issues in Test Artifacts and Test Data Can Also Be Detected Statically

Static testing does not only evaluate the product. Test plans and test cases themselves are work products needing review.

### 6.1. Test Plans Missing Scope or Criteria

Reviews can find:
- Objectives disconnected from decisions.
- Unclear in-scope/out-of-scope boundaries.
- Missing major risks.
- No entry/exit criteria.
- No time budgeted for triage, retesting, and regression.
- Unclear responsibility for preparing data/environments.
- Unrecorded areas that cannot be tested.

### 6.2. Test Cases with Wrong or Untestable Expected Results

Examples:
- Test says "order placed successfully," but expected is only HTTP 200.
- Prior state is not described.
- Data fails to satisfy preconditions.
- Expected result is computed by the very function under test.
- No check for prohibited side effects.
- Test steps depend on execution order or another test's data.
- No way to capture evidence on failure.

Reviews can catch these issues before execution, reducing false positives and false negatives.

### 6.3. Risky Data and Scripts

Detectable issues:
- Hard-coded IDs prone to collision.
- Fixtures containing personal data or secrets.
- Seeds incompatible with new schemas.
- Missing cleanup.
- Scripts capable of accidentally running against production.
- Test automation using fixed waits, brittle selectors, or weak assertions.
- Scripts corrupting shared data when run in parallel.

Reviewing scripts and environment configs is especially vital because a test can cause unintended impact if pointed at a real endpoint or account.

## 7. Common Static Testing Techniques

### 7.1. Informal Review

An author asks a colleague to quickly read a requirement, design, or code snippet. Formal processes or templates are not strictly required.

Suitable for:
- Early discussion of an assumption.
- Clarifying a small piece of code.
- Getting a specialist perspective.
- Catching issues quickly during daily work.

Limitations:
- Easy to miss issues without clear objectives.
- Does not guarantee traceability or coverage.
- Depends heavily on reviewer availability and skill.

### 7.2. Walkthrough – Author Walks Reviewers Through the Product

The author presents requirements, designs, code, or test cases following a flow; participants ask questions and raise issues.

Suitable for:
- Sharing business understanding.
- Checking complex flows.
- Reviewing test scenarios or runbooks.
- Gathering feedback across multiple roles.

The author should explain intent and assumptions; participants should prepare questions. A walkthrough should not turn into a one-way presentation where everyone stays silent.

### 7.3. Technical Review

Subject-matter experts evaluate the work product against technical criteria. Focus areas can include:
- Architecture and component boundaries.
- API contracts and data models.
- Performance and scalability.
- Security, permissions, and data protection.
- Testability, operability, and resilience.

Reviewers with appropriate expertise and clear evaluation criteria must be selected.

### 7.4. Inspection

Inspection is a highly structured review with explicit roles, preparation rules, defect logging, and fix tracking. A reference process:

1. **Planning:** select product, objectives, scope, participants.
2. **Overview:** author introduces context and criteria.
3. **Preparation:** each reviewer reads independently and logs issues.
4. **Review meeting:** group classifies issues without debating solutions prematurely.
5. **Rework:** author fixes the work product.
6. **Follow-up:** verify issues are resolved and record results.

Common roles:
- **Author:** creator of the work product.
- **Moderator/Facilitator:** coordinates process, keeps the meeting on track.
- **Reviewer:** finds issues based on expertise.
- **Recorder/Scribe:** logs defects and decisions.
- **Manager/owner:** ensures resources and tracks actions when needed.

Not every review needs full inspection roles or ceremony. Use formality commensurate with risk, size, and traceability needs.

### 7.5. Automated Static Analysis

Tools can check:
- Syntax, types, lint, and code style rules.
- Control flow, data flow, and certain risky paths.
- Security patterns in source code (SAST).
- Dependencies and known vulnerabilities (SCA).
- Exposed secrets in repositories.
- Infrastructure-as-code (IaC) configurations.
- Schemas, API contracts, and document consistency where tool-supported.

Each tool has different scope, rules, and limits. Do not say "static analysis ran" as if every problem category was checked. State the tools/check groups, versions, configurations, scope, and exceptions.

## 8. How Does Static Analysis Work?

A static analysis tool may process a work product in several steps:

1. Read files and parse syntax into a processable structure.
2. Build representations such as an abstract syntax tree (AST), control-flow graph, or data-flow graph depending on the tool.
3. Apply rules: data types, variable flows, dangerous patterns, complexity, or policies.
4. Generate warnings containing location, issue type, severity, and explanation.
5. Developers/reviewers examine, verify, and resolve them.

For example, a data-flow analyzer can trace input from an HTTP request to an SQL query and warn if the data is not parameterized or properly validated. A simple linter might only check naming, unused variables, or formatting.

### 8.1. Tool Categories and Focus Areas

| Check Group | Focus | Example Issues |
|---|---|---|
| **Compiler/type checker** | Syntax, types, language-level contracts | Calling function with wrong type, nonexistent variable |
| **Linter** | Code rules, structures, and suspicious patterns | Unused imports, redundant branches, style violations |
| **Static application security testing (SAST)** | Security-risk code patterns | Injection, secret handling, dangerous data flows |
| **Software composition analysis (SCA)** | Libraries and dependencies | Dependency with disclosed vulnerabilities or review-needed licenses |
| **Secret scanning** | Credential traces in repository | Committed API keys or tokens |
| **IaC/config scanning** | Deployment and infrastructure configurations | Public storage, overly broad permissions, missing encryption |
| **Complexity/maintainability analysis** | Readability and modifiability | Overly complex functions, high duplication |
| **Contract/schema validation** | Communication structure and compatibility | Missing required fields, mismatched types or versions |

An SCA or secret scanner warning is not always inside application source code, yet it is still a static check of a work product or dependency. Handle it according to policy and risk level.

### 8.2. Example Warnings and Evaluation

Suppose a tool reports:
- Possible null dereference on the customer-processing line.
- Hard-coded credential in a config file.
- High complexity in the fee calculation function.
- Dependency vulnerability in a library.

The assignee should ask:
1. Which version and code path does the warning apply to?
2. Are there data or conditions that trigger it?
3. Can it be confirmed by review or test?
4. Does the severity match the usage context?
5. Is there a fix or mitigation?
6. If left unaddressed, who has authority to accept the risk and document the rationale?

Do not automatically dismiss all warnings due to high volume; nor treat every warning as a critical defect.

## 9. False Positives and False Negatives in Static Testing

### 9.1. False Positive

A tool or reviewer reports an issue, but upon inspection, the behavior/code path does not have the bug described by the warning in that context.

Examples:
- Tool flags a variable as potentially null, but an invariant is enforced at an earlier layer and the tool does not understand the contract.
- Linter flags code as unused, but it is referenced via reflection or framework convention.
- Scanner warns on a vulnerable dependency, but the vulnerable component is not used in the specific deployment configuration.

Verify and possibly:
- Refactor code for greater clarity.
- Add annotations/contracts the tool understands.
- Tune rules or apply controlled suppression.
- Record rationale, owner, scope, and review date if risk changes.

### 9.2. False Negative

A tool or review fails to detect an actual existing defect.

Examples:
- Tool does not understand the business rule "orders meeting the threshold get discounted."
- Review misses duplicate callbacks.
- SAST misses an authorization bug because a check is missing on a complex branch.
- Reviewer fails to notice test expected results are calculated using the implementation itself.

Reduce false negatives by:
- Choosing rules/tools suited to the language and architecture.
- Reviewing with checklists and risk focus.
- Inviting reviewers with business domain expertise.
- Dynamically testing behaviors, states, and environmental conditions.
- Analyzing production defects to update rules, checklists, and tests.

### 9.3. Managing Suppressions/Waivers

If a team needs to ignore a warning:
- Record rule ID, file/scope, and rationale.
- Justify why the warning does not apply or which compensating controls exist.
- Record the approver per policy.
- Set an expiration date or re-review condition when appropriate.
- Do not create broad suppressions that hide future warnings.

An exception without an owner and rationale is untraceable control debt.

## 10. Effective Review Workflow

### 10.1. Preparation

- Choose the objective: find defects, clarify requirements, evaluate architecture, or check compliance?
- Choose a manageable scope: document, commit, module, test cases, or configuration.
- Split products into reviewable chunks.
- Send test basis, criteria, and context to reviewers.
- Select participants with relevant expertise.
- Allocate independent reading time before meetings for formal reviews.

### 10.2. During the Review

- Focus on the work product and criteria, not judging the author.
- State the location, condition, and rationale of the issue.
- Distinguish defects, questions, improvement suggestions, and personal preferences.
- Log reproducible or verifiable issues.
- Avoid resolving all design debates while compiling the defect list.
- Ask neutral questions when information is insufficient.

### 10.3. After the Review

- Author addresses defects and open questions.
- Reviewer or owner verifies critical fixes.
- Record status, assignee, and exceptions.
- Update test basis/test cases if rules changed.
- Feed lessons into checklists or processes when recurring patterns appear.

### 10.4. Risk-Based Reviewing

Not every line of code or document needs the same review rigor. Prioritize:
- Logic involving money, permissions, personal data, and transaction states.
- API contract or schema changes.
- Migrations and legacy data handling.
- Code handling retries, concurrency, callbacks, and dependency failures.
- Production configurations, secrets, permissions, and network exposure.
- Components with high defect history or complexity.

Reviews can be lighter for minor text edits with narrow scope and low risk, while still adhering to organizational governance requirements.

## 11. Integrating Static Testing into SDLC and CI

### 11.1. From Requirements to Operations

~~~mermaid
flowchart TD
  A["Requirements / User stories"] --> B["Review requirements and acceptance criteria"]
  B --> C["Design / API / data model"]
  C --> D["Design review"]
  D --> E["Source code / config / test scripts"]
  E --> F["Code review + static analysis"]
  F --> G["Dynamic testing: unit / integration / system"]
  G --> H["UAT / release readiness"]
  H --> I["Operations / incidents / feedback"]
  I --> B
~~~

Static testing can happen repeatedly as work products evolve. If a review spots ambiguous requirements, update the test basis; if static analysis finds risks in code, fix them before or alongside dynamic testing.

### 11.2. Reference Pipeline

~~~mermaid
flowchart LR
  A["Commit / Pull request"] --> B["Format / Lint / Type check"]
  B --> C["SAST / Secret / Dependency scan"]
  C --> D["Code review"]
  D --> E["Build"]
  E --> F["Unit tests"]
  F --> G["Integration / Contract tests"]
  G --> H["Review results and merge"]
~~~

Actual ordering may vary. Some checks run locally pre-commit; some run in CI; some require specialist reviewers. Do not let pipelines block every change over unrelated warnings or untriaged false positives.

### 11.3. Quality Gates

**Quality gate** is a set of criteria that must pass before advancing, for example:
- Zero syntax/type-check errors.
- Zero newly detected secrets.
- Zero unresolved or unapproved critical security warnings.
- Mandatory code review completed.
- Relevant unit tests passing.
- Test reports and artifacts archived.

Gates must:
- Align with risk and policy.
- Have an owner when failing.
- Have a transparent exception process.
- Be monitored for false positives and turnaround time.
- Not rely on raw warning count as the sole target.

### 11.4. Avoiding Unnecessary Pipeline Slowdowns or Noise

- Run fast checks on pull requests; run full scans periodically or pre-release if suitable.
- Use caching and incremental analysis when results remain trustworthy.
- Separate new warnings from legacy baselines, without forgetting a plan to pay down the baseline.
- Tie warnings to file, rule, severity, and remediation guidance.
- Maintain a process for updating rules and tool versions.
- Measure queue time, execution time, and triage time.
- Retain logs and results sufficient for reproduction.

## 12. Choosing Reviews or Static Analysis?

Both approaches have distinct strengths.

| Situation | Manual Review | Automated Static Analysis |
|---|---|---|
| Ambiguous business requirements | Very suitable | Cannot replace business discussions |
| Contradictions between documents | Suitable, requires context understanding | Can assist link/schema checks if structured |
| Syntax/type errors | Compilers/tools are usually faster and more consistent | Very suitable |
| Code smells/complexity | Can assess semantics and architecture | Can measure and flag patterns |
| Dangerous data flows | Reviewers can spot within context | SAST/data-flow tools can find patterns at scale |
| Domain-specific business logic | Business/QA/developer reviewers must collaborate | Generic tools struggle to grasp rule intent |
| Operability/rollback | Review with SRE/operations | Can scan configs, but humans must assess procedures |
| Large code changes | Targeted review, split into smaller chunks | Automation scans consistently across broad scope |

An effective approach is typically **tools find patterns and humans evaluate context**. Tools handle repetitive rules well; humans understand goals, exceptions, risks, and trade-offs.

## 13. Practical Example: Reviewing Before Running the Program

### 13.1. Requirements

A coupon has rules:
- 10% discount for eligible orders from 500,000 VND.
- Only usable while the coupon is unexpired.
- Maximum one use per customer.
- When ineligible, do not modify total amount and do not record a usage.

### 13.2. Code Snippet to Review

~~~ts
type Coupon = {
  minimumVnd: number;
  rate: number;
  expiresAt: string;
  maxUsesPerCustomer: number;
};

function applyCoupon(
  subtotalVnd: number,
  coupon: Coupon,
  customerUsageCount: number,
  now: string
) {
  if (subtotalVnd > coupon.minimumVnd) {
    if (customerUsageCount <= coupon.maxUsesPerCustomer) {
      if (now <= coupon.expiresAt) {
        return {
          accepted: true,
          discount: subtotalVnd * coupon.rate
        };
      }
    }
  }

  return { accepted: false, discount: 0 };
}
~~~

### 13.3. Issues Identifiable via Static Review

1. **Wrong threshold condition:** requirement says "from 500,000 upward," yet code uses greater-than, excluding exactly 500,000.
2. **Wrong usage limit:** if max one use, a customer who has already used it once is still accepted because code uses less-than-or-equal; counting logic and rule must be confirmed before changing the operator.
3. **Expiration boundary:** `now <= expiresAt` may accept at the exact expiration timestamp; effective timestamp and timezone must be agreed upon.
4. **Money representation:** `number` and floating-point multiplication can introduce precision errors; currency representation and rounding must be defined.
5. **Missing validation:** no checks that `rate` is within valid range, `subtotal` is non-negative, or `coupon` has valid structure.
6. **Time representation:** string comparison is only reliable with standardized formats, clear timezones, and matching lexicographical order; parsed/normalized time types should be used.
7. **Missing side-effect contract:** function returns `accepted`, without specifying when usage is recorded, concurrent contention protection, or ensuring no recording on rejection.
8. **Missing test evidence:** no boundary example table and independent expected results yet.

Review can detect these points without running the program. Some are definite defects against rules; others are questions needing business clarification before concluding.

### 13.4. Turning Review Findings into Test Conditions

| Finding / Question | Test Condition After Clarification |
|---|---|
| Exact threshold value | 499,999 rejected; 500,000 and 500,001 accepted if other conditions hold. |
| Usage limit reached | Customer with 0 prior uses accepted; customer with 1 prior use rejected. |
| Expired coupon | Before expiration accepted; at/after expiration rejected per finalized rule. |
| Money and rounding | Discount result matches approved unit and rounding rules. |
| Two concurrent requests | Does not exceed one-use limit for the same customer. |
| Rejection | Does not alter total amount, increment usage count, or emit coupon-applied event. |

After review, the team still needs dynamic testing to verify the implementation and actual runtime effects.

## 14. Limitations of Static Testing

Static testing is very useful but cannot prove the entire quality of a system.

### 14.1. Does Not Directly Observe Runtime Behavior

Static analysis cannot independently confirm:
- Actual response times under load.
- Whether the system times out on slow networks.
- Whether callbacks actually arrive in the right order.
- Whether the UI is usable for real users.
- Whether production configuration matches assumptions.
- Whether inter-service interactions yield consistent state during failures.

Dynamic tests, UAT, performance/reliability tests, and operational observability are still required.

### 14.2. Dependent on Rule and Tool Quality

- Rule sets do not cover every defect category.
- Tools may not understand custom frameworks or patterns.
- Dynamic languages or reflection make analysis harder.
- Flow analysis can produce false positives.
- Business logic usually requires human confirmation.
- Misconfigured scans can skip critical files or dependencies.

### 14.3. Reviews Can Miss Issues Due to Human Factors

Reviewers can get tired, lack context, anchor on the first opinion, or focus solely on style while missing logic bugs. Overly long reviews or too many files at once reduce attention quality.

Improve by:
- Keeping change sets small.
- Providing clear context and objectives.
- Using risk-oriented checklists.
- Capping review session duration sensibly.
- Inviting the right specialists for sensitive areas.
- Not treating comment count as a measure of review quality.

### 14.4. Cannot Conclude "No Defects" Just Because There Are No Warnings

Zero warnings can mean:
- No issues within the rule set's scope.
- Tool could not parse the file.
- Rules were not enabled.
- Baselines/suppressions hid warnings.
- Defect lies in business logic the tool does not understand.

A more accurate conclusion is: **"Configured static checks completed on the stated scope and version, with zero unresolved warnings above the defined threshold."** This does not mean zero defects remain.

## 15. Practice Exercise: Finding Issues Before Running the Program

### Scenario

A team is preparing to implement an API to update customer profiles. Documentation and code are submitted for review:

**Requirements:**
- Users can update their own display name and phone number.
- Support staff can update profiles when authorized.
- The system must record change history.
- "Updates must be fast and secure."

**Illustrative code:**

~~~ts
function updateProfile(user, targetUserId, input) {
  const profile = db.findProfile(targetUserId);

  if (profile) {
    profile.displayName = input.displayName;
    profile.phone = input.phone;
    db.save(profile);
    logger.info("Updated profile", {
      userId: targetUserId,
      phone: input.phone
    });
    return { status: "success" };
  }

  return { status: "not_found" };
}
~~~

### 15.1. Tasks

1. Identify at least five issues detectable when reviewing requirements.
2. Identify at least six risks in the code without running the program.
3. Classify each finding as a clear defect or a clarification question.
4. Propose test conditions once requirements are clarified.
5. State which issues still need dynamic testing to confirm.
6. Write one finding using the structure: location, condition, issue, impact, recommendation.
7. Propose a suitable static quality gate before merging.

### 15.2. Analysis Hints

**Requirements issues:**
- "Fast" lacks thresholds, load, and measurement definitions.
- "Secure" does not define policies, roles, audits, or sensitive data.
- Unclear which permissions support staff need and whether tenant/unit restrictions apply.
- Partial updates when sending only one field are undefined.
- Unclear whether phone numbers require format validation or verification.
- Undefined which fields change history stores and who can read it.
- No expected result when `targetUser` does not exist or caller lacks permission.

**Code risks:**
- No check that `user` is valid.
- No ownership or support-role authorization check before updating.
- No validation on input or required fields.
- No phone number format validation.
- Logging phone number could expose personal data.
- No audit history recording despite mandatory requirement.
- Returns success immediately after `save` without showing persistence error handling.
- Could overwrite fields with `undefined` when input fields are omitted.
- No concurrency/version check if two updates happen simultaneously.
- No tenant-level data isolation control shown.

Some findings are **risks based on the provided snippet**, not assertions that the whole system definitely lacks controls. Checks might live in middleware or repositories; reviewers must check boundaries and contracts before concluding.

**Test conditions after clarification:**
- User updates their own profile.
- User A attempts to update User B's profile.
- Authorized vs. unauthorized support staff.
- Nonexistent target.
- Missing/malformed inputs.
- Partial updates and concurrent updates.
- Audit history logs accurate actor/field/timestamp.
- Logs do not contain disallowed sensitive data.
- On persistence failure, output/state does not report false success.

**Requires dynamic testing:** API authorization, database state, save failure handling, concurrency, logging/audit, performance, and verifying real data in a test environment.

**Sample finding:**

~~~text
ID: STATIC-SEC-01
Location: updateProfile(), before db.save(profile)
Type: Missing access control (needs middleware/guard verification)
Condition: User A submits targetUserId of User B
Issue: Code snippet shows no ownership or support-permission check
Impact: Risk of modifying another user's profile if no control exists in an upstream layer
Evidence: Reviewed code snippet and API contract
Recommendation: Identify authorization boundary; ensure policy enforcement and add allow/deny tests
Status: Open – pending guard/middleware verification
~~~

**Sample static quality gate:**
- Type/lint and baseline code rules pass.
- No committed secrets.
- Zero critical security warnings unresolved/unapproved.
- Pull request reviewed per policy.
- Findings on authorization, sensitive data logging, and audit have owners/decisions.
- Scan report archived with commit/build and scope.

### Self-Check Questions

1. What is the core characteristic distinguishing static testing from dynamic testing?
2. Why can requirements reviews prevent defects before code is written?
3. Name four types of design issues detectable statically.
4. What issues can static analysis detect in source code?
5. Distinguish false positives and false negatives in static analysis.
6. When should walkthroughs, technical reviews, or inspections be used?
7. Why can you not conclude zero defects just because a scanner reports zero warnings?
8. Why is reviewing test cases also part of static testing?
9. Is an SAST warning always an exploitable vulnerability?
10. Which issues still require dynamic testing even after reviews and scans?

**Answer guidance:** (1) Static does not execute the target program; dynamic executes and observes behavior. (2) Clarifies expected results, exceptions, and contradictions before they spread to code/tests. (3) Missing states, contradictory contracts, flawed data/invariants, hard-to-observe or hard-to-test designs. (4) Syntax/types, nulls, dead code, logic patterns, resource handling, and some security risks. (5) False positive is an inapplicable warning; false negative is a missed real issue. (6) Choose based on objective, risk, size, and formality. (7) Tools only check configured rules and files; logic/runtime issues may lie outside scope. (8) Test cases are work products that can contain wrong expected results, missing preconditions, or weak assertions. (9) No; conditions, exploit paths, and context must be verified. (10) Runtime, integration, concurrency, performance, UX, configuration, and side effects.

## 16. Static Testing Checklist Before Moving to Execution

- [ ] Are requirements clear, complete, consistent, and verifiable?
- [ ] Do acceptance criteria include key examples, boundaries, and exceptions?
- [ ] Does design describe state transitions, dependencies, timeouts, and retries?
- [ ] Do API/data contracts clearly define versions, error semantics, and permissions?
- [ ] Have data invariants and migrations been reviewed?
- [ ] Has code been reviewed by risk, not just formatting?
- [ ] Did static analysis run on the right scope/commit and configuration?
- [ ] Are findings classified, verified, and assigned owners?
- [ ] Do false positives/suppressions have rationale, approvers, and narrow scope?
- [ ] Have test plans, test cases, and test oracles been reviewed?
- [ ] Can test data/scripts run safely, isolated, and clean up properly?
- [ ] Have risks needing dynamic testing been turned into test conditions?
- [ ] Are review/tool limitations clearly documented?
- [ ] Is evidence linked to work product versions?

---

**Key takeaway:** Static testing helps detect issues before program execution by reviewing requirements, designs, source code, configurations, and test artifacts; automated analysis adds the ability to check rules and bug patterns at scale. It is especially effective for ambiguity, contradictions, missing cases, structural bugs, certain flow bugs, and security risks. However, warnings must be verified, tools have limits, and reviews can miss issues. **Combining static testing with risk-based dynamic testing** builds reliable evidence across both work products and runtime system behavior.
