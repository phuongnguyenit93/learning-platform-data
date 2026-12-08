# Choosing Approaches and Allocating Objectives Across Test Levels

## 1. Practice Objective

When building a testing strategy for a feature or change, teams often have to decide what to verify at the unit, component, integration, contract, end-to-end, and acceptance levels. If every objective is pushed up to UI or end-to-end testing, the suite becomes slow, hard to diagnose, and heavily dependent on environments. If a team relies solely on unit testing, it may miss configuration errors, inter-service communication bugs, data issues, and real user journeys.

This practice guides how to choose test levels based on objectives, risks, and feedback cost. The expected output is an explainable allocation plan: where each objective is tested, why that level is suitable, what evidence is produced, and which risks still require control.

Allocating across levels is not about dividing test counts evenly. One level may hold many tests if it is the cheapest and most reliable place to confirm behavior. The goal is placing each check where it has strong defect-detection capability at reasonable maintenance cost, while keeping a few end-to-end checks to confirm critical boundaries.

## 2. Understanding Test Levels and the Evidence They Produce

Names vary across organizations. What matters is agreeing on the scope and responsibility of each level within the system you are working on.

| Test level | Scope typically verified | Defects suited to detect | Characteristics to consider |
|---|---|---|---|
| Unit | A function, class, or small logic unit with isolated dependencies | Business rules, calculations, boundary conditions, local error handling | Runs fast, clear feedback; does not prove real integration |
| Component | A component with controlled configuration and dependencies | Internal component behavior, data mapping, state handling | Broader scope than unit; requires defining component boundaries |
| Integration | Interactions between components or with databases, queues, services | Wrong queries, configuration, serialization, communication, transactions | Environments and data can make tests slow or unstable |
| Contract | Communication agreements between provider and consumer | Schema changes, required fields, data types, API/message semantics | Detects incompatibilities without running full journeys |
| End-to-end (E2E) | A business journey spanning multiple layers or services | End-to-end flow defects, configuration, and cross-part interactions | Close to reality, but often slow, dependency-heavy, and hard to localize |
| UI | Display and interaction behavior at the user layer | Navigation, input handling, status display, usability | Needed for real interface behavior where APIs cannot represent it |
| Acceptance | Business conditions or stakeholder acceptance criteria | Misunderstood requirements, missing business rules, results failing needs | Can execute across multiple levels; focus is on acceptance criteria |

These levels are not mutually exclusive. "Acceptance" describes a confirmation goal rather than a fixed technical layer: an acceptance criterion can be verified with a unit test, an API test, or an E2E scenario depending on its nature. Similarly, UI testing can be part of E2E, yet not every UI check needs to traverse the entire system.

## 3. Using the Pyramid Model as a Starting Point

The testing pyramid typically suggests placing many fast, focused tests at the base; fewer integration checks in the middle; and a small set of broad journey tests at the top.

```text
                 /\
                /  \
               / E2E\        Fewer, broad scope
              /------\
             / Integ- \
            /  ration  \      Moderate, boundary checks
           / & Contract \
          /--------------\
         / Unit &        \
        / Component       \    More, fast feedback
       /___________________\
```

This is a guiding principle, not a mandatory ratio. Never set a target like "80% unit, 15% integration, 5% E2E" for every product without data on architecture, risks, and cost. A data-processing system may need many integration tests at storage boundaries; a library application can confirm most rules via unit tests; a browser-heavy product may need selective additional UI checks.

Use the pyramid to ask questions: are we using an expensive layer to confirm a rule that can be checked more cheaply; are there too few checks at error-prone boundaries; and do E2E journeys truly represent critical risks? If the answers indicate a different shape fits better than the traditional pyramid, adjust it and document why.

## 4. Start from Objectives and Risks, Not Tools

Before choosing a level, express the testing objective as observable behavior. A good objective describes condition, action, and result to verify. For example: "When a user submits a payment request twice with the same transaction ID, the system records only one transaction" is clearer than "test payment API."

For each objective, determine:

1. **Impact if broken:** effect on users, data, money, safety, security, or service commitments.
2. **Where defects can appear:** local logic, configuration, communication, data, UI, or the overall journey.
3. **Required evidence:** return values, data states, messages, events, display behavior, or business confirmation.
4. **Execution conditions:** which real dependencies are needed, what data must be prepared, and what environment can reproduce it.
5. **Feedback and maintenance cost:** run time, stability, diagnostic effort, and data/script maintenance.

A defect may be detectable at several levels. Prefer the earliest level that can fully verify the relevant conditions. However, if the bug lies in the interaction between two components, unit tests with mocks may not suffice; at least one integration or contract check is needed to verify behavior at the real boundary.

## 5. Process for Allocating Objectives Across Levels

### Step 1: List flows and criteria to verify

Use requirements, acceptance criteria, impact analysis, and defect history as inputs. Break large requirements into concrete behaviors. For a purchase flow, behaviors might include calculating totals, applying discount codes, checking inventory, creating an order, sending a payment request, handling the payment result, and displaying status.

### Step 2: Identify risky boundaries

Mark where data or control crosses boundaries: between functions and classes, between components and databases, between services and external APIs, between message producers and consumers, and between backend and UI. These boundaries often need integration or contract testing because mocking one side can hide real discrepancies.

### Step 3: Select the right level for each objective

- Choose **unit** when the objective is pure rules, calculations, conditions, or isolatable state transitions.
- Choose **component** when you need to confirm multiple internal layers of a component while still controlling external dependencies.
- Choose **integration** when results depend on real interactions across components, storage, queues, or configurations.
- Choose **contract** when you must ensure two sides share the same interface or schema understanding.
- Choose **E2E** when risk lies in multiple parts combining into a business journey and cannot be fully inferred from narrower checks.
- Choose **UI** when layout, navigation, browser interaction, or display visibility is part of the requirement.
- Choose **acceptance** based on criteria users or business stakeholders must confirm; implement at the level matching the nature of each criterion.

### Step 4: Check overlaps and gaps

One objective can be tested at two levels if each level answers a different question. For instance, a unit test confirms fee calculation rules; an integration test confirms fees are saved correctly; E2E confirms the user sees consistent totals across the journey. Avoid duplicating the exact same assertion across multiple levels without adding new evidence.

### Step 5: Prioritize by risk and cost

When not everything can be done yet, prioritize objectives with high impact, significant defect probability, hard post-deploy detection, or difficult recovery. Also consider detection capability at cheaper levels. If a high-risk objective is only checked manually once, document the gap and a plan to close it.

### Step 6: Define execution conditions and owners

Record run timing (per change, scheduled, pre-release, or post-deploy), environment, data, accountable owner, and failure handling. A test without a maintainer or reproducible data quickly loses value.

## 6. Level Selection Support Matrix

The table below provides initial guidance. It is not a rigid rule; if choosing another level, document the reason.

| Objective type | Common primary level | Additional level when needed |
|---|---|---|
| Calculation rules, boundary conditions | Unit | Component if dependent on config or coordinating multiple objects |
| State transitions within a business domain | Unit or component | Integration to confirm state persistence and transactions |
| Queries, constraints, and data integrity | Integration | Selective E2E if affecting critical journeys |
| API compatibility between two services | Contract | Integration to check real deployment and config |
| Sending/receiving messages, retries, duplicates | Integration or component | Contract for schema; E2E for critical cross-service journeys |
| Authorization and resource access | Unit for permission decisions | Integration/API to confirm enforcement; E2E for sensitive flows |
| UI navigation and rendering | UI | E2E if a multi-system journey needs confirmation |
| Customer business criteria | Acceptance | Unit, integration, or E2E depending on how results are observed |
| Installation, configuration, and startup | Integration or deployed-environment smoke | E2E for selected post-deploy flows |

Not every objective needs every level. Choose levels based on the specific question the evidence must answer.

## 7. Practical Example: Allocating Objectives for an Ordering Flow

Suppose a sales service has an ordering flow covering pricing, stock check, order creation, calling a payment service, and displaying results. The team wants to verify the following objectives:

| ID | Objective to verify | Primary level | Rationale and evidence |
|---|---|---|---|
| T-01 | Total equals sum of line items, taxes, and fees per approved rules | Unit | Checks many input combinations and boundary values; evidence is expected vs. actual totals |
| T-02 | Expired or ineligible discount codes are rejected per rules | Unit | Isolatable business rule; checks expiration dates and eligibility conditions |
| T-03 | Inventory count updates safely when two concurrent requests order the last item | Integration | Needs real database and concurrency mechanisms; confirms no overselling |
| T-04 | Order service and payment service agree on schema and transaction code semantics | Contract | Checks compatibility between caller and provider; stores contract version |
| T-05 | When payment gateway times out, order stays reconcilable and is not marked paid | Integration | Must verify error handling, persistence state, and retries at service boundary |
| T-06 | User can complete a valid order and see confirmation status | E2E/UI | A representative journey confirming parts coordinate and UI displays properly |
| T-07 | Users cannot view orders of another account | Unit and API integration | Unit confirms permission policy; API test confirms enforcement at the boundary |

This allocation is deliberate: calculations and business conditions run fast in unit tests; data and communication risks are verified at boundaries; only select critical journeys go through E2E/UI. If the team only had E2E, bugs in T-01 would be hard to pinpoint and value combinations difficult to cover thoroughly. If the team only had unit tests, T-03 and T-05 would remain unproven because they rely on real storage and communication behavior.

### 7.1. Example allocation diagram

```mermaid
flowchart TD
    A[Order request] --> B[Pricing and discount rules]
    B --> C[Inventory check]
    C --> D[Create order and pay]
    D --> E[Display result]
    B -. Unit .-> U[Unit tests]
    C -. Integration .-> I[Database concurrency tests]
    D -. Contract .-> K[Payment contract]
    D -. Integration .-> G[Timeout and retry tests]
    A -. E2E / UI .-> H[Critical purchase journey]
```

The diagram illustrates how testing objectives map onto the flow. In a real plan, each test links to specific requirements, data, environments, and run results.

## 8. Allocating When Architecture or Capacity Is Limited

Not every team can build every test type immediately. Record constraints and choose a practical approach:

- If an integration environment cannot be provisioned yet, prioritize unit tests for isolatable logic while planning boundary checks in a shared environment or structured manual checks.
- If the system is a monolith hard to separate into layers, use component or integration tests at the application boundary against a test database; extract logic gradually as changes allow.
- If E2E is unstable, narrow scope to representative journeys, remove unnecessary dependencies, and improve test data and waiting mechanisms. Never use infinite retries to mask flaky failures.
- If an external API lacks a test environment, use contract tests and controlled simulation for most cases; still plan a permitted real-connection check.
- If short on time, prioritize high-risk objectives and explicitly record unverified objectives, risk acceptors, and re-evaluation dates.

Mocks or stubs are useful for isolating behavior, yet they do not prove the real service obeys the same contract. For every mocked dependency, note what is verified via contract or integration to avoid false confidence in coverage.

## 9. Metrics for Evaluating Allocation Quality

Do not judge a plan solely by test counts at each level. A good plan must generate useful evidence at reasonable cost. You can track:

- **Feedback time:** time from when a change is tested until the team receives reliable results.
- **Stability:** rate of runs producing consistent results under identical conditions; count of flaky tests and remediation time.
- **Diagnosability:** ease of identifying the failing component and cause when a test fails.
- **Escaped defects:** defects found after the intended test level or post-release, analyzing whether an objective was missing or the wrong level was chosen.
- **Maintenance cost:** effort to update data, environments, tests, and contracts as the product changes.
- **Requirement-to-evidence traceability:** percentage of critical objectives with corresponding tests or controls and traceable results.

Metrics must be read in context. More defects detected can reflect better detection rather than declining product quality. Shorter runtimes mean little if crucial checks were dropped. The goal is improving feedback and reducing risk, not optimizing a single isolated number.

## 10. Test Level Allocation Plan Template

Use the table below when planning a feature. Each row is a specific testing objective, not a generic test name.

| Field | Content to fill |
|---|---|
| Objective ID | Unique identifier for referencing |
| Requirement / behavior | Condition, action, and result to verify |
| Risk | Impact, likelihood, detectability, and recoverability |
| Primary level | Unit, component, integration, contract, E2E, UI, or acceptance |
| Secondary level | Other needed level and the distinct question it answers |
| Data and environment | Prepared data, real/simulated dependencies, config, and environment |
| Run condition | Per change, scheduled, pre-release, or post-deploy |
| Evidence | Results, logs, data states, screenshots, or related reports |
| Owner | Person or team maintaining the objective and handling failures |
| Gaps | What remains unverified and how residual risk is handled |

Example filled row:

| Field | Example |
|---|---|
| Objective ID | PAY-RETRY-01 |
| Requirement / behavior | When the same payment request is resent, the system does not create a duplicate transaction |
| Risk | Double-recording payment and reconciliation discrepancies |
| Primary level | Integration |
| Secondary level | Unit for idempotency rules; contract for transaction ID format |
| Data and environment | Test database, simulated payment gateway returning the same transaction ID |
| Run condition | Pre-release pipeline and whenever payment handling changes |
| Evidence | Transaction count, order status, request logs, and reconciliation results |
| Owner | Payments team |
| Gaps | Live provider timeout behavior unconfirmed; must verify in a permitted integration environment |

## 11. Practical Exercises

### Exercise A: Allocating objectives for a login feature

A system has password login, account lockout after multiple failed attempts, token issuance, and user profile display. List at least six test objectives, choose primary levels, and explain why.

Self-check hints:

- Account lockout rules and lockout duration checks can sit at unit if logic is isolated.
- Saving lockout state and authenticating against a data store requires integration.
- Token contract between the auth service and token-consuming services may need contract tests.
- One successful login journey and one rejected journey may need E2E/UI.
- Verifying a user cannot access another account's data requires permission checks at the API or service boundary.

### Exercise B: Finding misplaced tests

A team has a long E2E scenario checking dozens of discount-code combinations. When it fails, the team spends considerable time figuring out whether the bug is in the UI, pricing service, or data. Propose how to reallocate.

Solution approach: move discount rule combinations, expiration dates, minimum conditions, and usage limits down to unit/component tests; keep integration tests for applying codes with persisted data and transactions; keep a few representative E2Es to confirm users can apply a code and see the updated total. Each level should answer a distinct question.

### Exercise C: Recording gaps

An API calls a partner system, yet the partner provides no sandbox environment. The team already has unit tests with mocks. Clearly state what is proven, what is unproven, and supplementary measures.

Solution approach: unit tests prove caller logic against mocked responses; they do not prove the partner's live endpoint, authentication, schema, or behavior. Add contract tests based on agreed specifications, verify configurations, confirm live connectivity in a permitted environment, and monitor integration errors post-deploy.

## 12. Common Mistakes When Allocating Levels

- **Pushing everything to E2E:** run times and diagnostic difficulty increase; rules verifiable faster are duplicated at an expensive level.
- **Writing only unit tests:** misses contracts, configuration, data, and real interactions between components.
- **Mocking every dependency:** tests stay green even when real contracts changed. Add contract or integration tests at key boundaries.
- **Confusing acceptance goals with the E2E level:** business criteria can be confirmed at other levels if evidence fits and stakeholders agree.
- **Making level ratios hard quotas:** ratios fail to reflect risks and product structure. Use execution data and real defects to calibrate.
- **Repeating identical assertions across levels:** increases cost without adding evidence. Keep multi-level checks only when each level verifies a different aspect.
- **Not documenting gaps:** readers mistakenly assume all risks were tested. Clearly state unverified items and how they are managed.
- **Not maintaining tests:** outdated tests, irreproducible data, or unstable environments erode trust in results.

## 13. Pre-Finalization Checklist

1. Each test objective describes an observable behavior or condition.
2. Risks and failure consequences have been considered.
3. The primary level is chosen because it directly confirms the objective at suitable cost.
4. Critical boundaries have appropriate integration or contract tests.
5. E2E/UI focuses on journeys and behaviors that narrower levels cannot fully prove.
6. Checks repeated across levels produce distinct evidence with clear reasons.
7. Data, environments, run conditions, and owners are defined.
8. Gaps, simulated dependencies, and residual risks are recorded.
9. Feedback time, stability, diagnosability, and escaped defects are tracked to adjust allocation.

## 14. Conclusion

Allocating objectives across test levels is a decision about where to generate the best-fitting evidence for each risk. Start from behavior and failure consequences, identify relevant boundaries, and choose the level that can verify thoroughly at appropriate cost and reliability. Unit and component usually suit local rules; integration and contract confirm boundaries; E2E and UI protect a select set of critical journeys; acceptance ensures outcomes meet business needs.

After implementing the plan, use feedback time, stability, escaped defects, and maintenance cost to re-evaluate. When the system or risks change, adjust test levels and scope accordingly. A good plan does not follow a fixed ratio; it explains why each objective sits at that level and shows which risks remain to manage.
