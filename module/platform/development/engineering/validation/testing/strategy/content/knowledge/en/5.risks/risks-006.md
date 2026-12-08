# Risks: Selecting Testing Depth Based on Risk Level and Defect Detectability

## 1. Why Must Testing Depth Be Risk-Based?

Not every feature carries the same consequences when a defect occurs. A bug displaying the wrong button color may cause minor inconvenience; a bug miscalculating money, granting wrong permissions, or losing data can cause major damage. At the same time, some bugs are easily caught by a single API assertion, while others emerge only when multiple services collaborate, under rising load, when networks drop, or when an event arrives late.

In VALIDATION_TESTING_STRATEGY, choosing testing depth is the decision of how to allocate effort to produce sufficient evidence of product quality. This decision must simultaneously consider:

- **Impact level:** if incorrect behavior occurs, what consequences do users, data, business operations, or the organization suffer?
- **Likelihood:** are the conditions causing the defect common, easy to trigger, or seen in the past?
- **Detectability:** can the current test suite reliably recognize that defect at the right boundary and before release?

Depth is not simply the count of test cases. It represents the thoroughness of examining paths, states, integration boundaries, failure conditions, and evidence to collect. A compact test suite with accurate oracles at high-risk boundaries can be more useful than hundreds of test cases repeating the same behavior.

The goal is to ensure critical risks have sufficiently reliable detection methods while keeping feedback time and testing costs at appropriate levels.

## 2. Distinguishing Product Risks and Project Risks

**Product risks** relate to the possibility that the product fails to meet needs or causes consequences when used: business logic errors, data loss, data leaks, service outages, unmet performance, or uncompletable experiences.

**Project risks** relate to the possibility that development and testing activities hit obstacles: missing environments, late data, unstable tools, specialist shortages, tight release windows, or unready dependencies.

The two groups are linked but require different handling. Product risks determine which behaviors need verification and what evidence is sufficient. Project risks affect the ability to gather evidence and require mitigations such as preparing environments, adding access rights, or adjusting plans.

In this lesson, the focus is on product risks and defect detection gaps. Project risks still need recording because they can reduce the reliability of test results.

## 3. Assessing Risk Level

### 3.1. Identifying Failure Scenarios Before Scoring

Risk assessment should start from a concrete scenario, not from an overall number for an entire module. Describe it using this structure:

1. **Conditions:** under what circumstances can the defect occur?
2. **Failure or deviation:** what can the system do wrong?
3. **Consequence:** who or what data is affected?
4. **Current detection:** how can testing, monitoring, or users notice the defect?
5. **Gap:** what allows the defect to slip past before release or go unnoticed in production?

Example: when two people book the same time slot simultaneously, concurrent transactions may cause both bookings to be confirmed. The consequence is double booking. If tests only send sequential requests and do not inspect final database state, the current test suite has a concurrency detection gap.

Concrete descriptions help the team choose appropriate test conditions and oracles rather than merely increasing test case counts.

### 3.2. Three Assessment Factors

A 1-to-5 scale can be used for relative ranking. Every team must agree on scale definitions before scoring to avoid the same number meaning different things to different members.

| Factor | Low score | High score |
| --- | --- | --- |
| Impact (I) | Minor inconvenience, easy recovery, few affected | Major financial loss, data loss or leak, breached obligations, safety impact, or severe disruption |
| Likelihood (L) | Rare conditions, hard to trigger, seldom seen in operations | Common conditions, frequently used paths, easy to reproduce, or defect history |
| Detection gap (G) | Reliable oracle, stable repeatable tests, and clear observability | Hard to observe, lacking suitable oracle, mock-only testing, or defect may be masked |

For factor G, a higher score means the defect is harder to detect with existing controls. Evaluate detection capability across all pre-release mechanisms, including automated tests, manual tests, reviews, pre-release environment monitoring, and evidence-generating controls. Do not score solely based on having a test case bearing a matching name.

### 3.3. Risk Priority Score

A simple ranking approach is:

\[
R = I \times L \times G
\]

Where:

- I is impact level.
- L is likelihood.
- G is defect detection gap.

On a 1–5 scale, R ranges from 1–125. Initial thresholds can be used for classification:

| Score R | Reference priority | Handling direction |
| --- | --- | --- |
| 1–19 | Low | Maintain appropriate baseline testing and monitor changes |
| 20–49 | Medium | Add tests at relevant boundaries and check key error cases |
| 50–79 | High | Increase depth, cover critical flows, integration failures, and adverse conditions |
| 80–125 | Very high | Prioritize multi-layer testing, independent verification, and require clear evidence before release decisions |

This is an internal ranking scale, not a statistical probability or universal standard. The team must tune thresholds to the product, regulations, and risk appetite. A scenario with severe impact such as data exposure or transaction discrepancy may need elevated priority even if the multiplied score is low due to a low likelihood rating.

Scores aid discussion and work ordering; they do not replace expert judgment, mandatory requirements, or decisions by the risk owner.

### 3.4. Scoring Example

Suppose the product has three scenarios:

| Failure scenario | I | L | G | R | Key rationale |
| --- | ---: | ---: | ---: | ---: | --- |
| Misaligned spacing on a rarely used screen | 1 | 2 | 1 | 2 | Minor impact and easily noticed during UI checks |
| Double-booked time slot under concurrent requests | 4 | 3 | 4 | 48 | Could affect many customers; sequential tests cannot detect it |
| Payment recorded twice when callback is resent | 5 | 3 | 5 | 75 | Financial impact; lacks duplicate testing and state reconciliation |

Scores in the table are illustrative examples. The team needs to rely on usage data, incident history, architecture, and real controls to score its own product.

## 4. Assessing Defect Detectability

Detectability is vital because two risks with the same impact and likelihood may still require different testing depths. If a defect is stably caught by fast component tests, the team can rely on that control across runs. If a defect appears only in an asynchronous interaction chain without observable traces, additional testing or improved observability is needed before concluding the risk is controlled.

### 4.1. Questions to Assess Detection Capability

- **Behavior coverage:** are happy paths, errors, boundaries, and relevant state transitions checked?
- **Oracle quality:** do pass/fail criteria detect business deviations or merely confirm the request returned without a technical error?
- **Observation point:** can state be inspected at the exact boundary where the defect arises?
- **Environment representativeness:** do the environment and dependencies reproduce conditions likely to trigger the defect?
- **Reproducibility:** do identical data and conditions yield stable outcomes to distinguish real bugs from noise?
- **Evidence independence:** are results confirmed from another source when needed, such as transaction reconciliation or final state inspection?
- **Detection timing:** is the defect caught before release or only after users hit an incident?

A test can pass while having low detection power if assertions are too weak. For example, checking that an API returns HTTP 200 does not suffice to confirm an order was paid properly, inventory updated, and notification sent once.

### 4.2. Oracles and Observability

An oracle defines what outcome is correct. For each risk, choose an oracle at the right level:

| Behavior type | Usable oracles |
| --- | --- |
| Calculation rules | Expected values, decision tables, invariants, or mathematical properties |
| API | Schema, response codes, payload, access permissions, and business state |
| Service interaction | Provider-consumer contracts, emitted events, and responses within deadlines |
| Data transactions | Invariants, uniqueness, referential integrity, and post-transaction state |
| Asynchronous processing | Eventual state conditions, correlation IDs, retries, and dead-letters |
| Performance | Latency percentiles, throughput, error rates, and resource limits under defined load |
| Recovery | Recovery time, preserved data, and ability to resume business operations |

Good observability raises detectability and shortens defect analysis time. Structured logs, metrics, distributed traces, correlation IDs, and business states should be designed alongside the testing strategy. Do not write tokens, secrets, or unnecessary personal data into evidence.

### 4.3. Distinguishing Defect Detection from Proving Absence of Defects

A passing test only provides evidence that the executed conditions did not reveal a deviation under the chosen oracle. It does not prove no defects remain under all other data, loads, environments, or times.

Confidence in the conclusion depends on input scope, data representativeness, defect-triggering capability, and oracle sensitivity. Therefore, reports should state tested conditions and remaining limitations rather than overgeneralizing from a single passing run.

## 5. Selecting Testing Depth by Risk Level

Depth is determined by combining risk level, detection gaps, component controllability, and cost of generating evidence. The table below is a reference guide, not a rigid rule.

| Priority level | Suggested testing depth | Required evidence |
| --- | --- | --- |
| Low | Component tests or basic checks where behavior is created; review relevant changes | Stable test results, clear oracles, and links to requirements |
| Medium | Add contract or integration tests for relevant boundaries; verify common error cases | Request/response, data states, and interaction outcomes |
| High | Component, contract, integration, and critical system flow tests; cover errors, boundaries, concurrency, timeouts, or retries where relevant | Evidence across multiple boundaries, reproducibility, and residual risk report |
| Very high | Multi-layer testing in representative environments; appropriate negative, recovery, load, or security tests; independent review and pre-release confirmation | Independent oracles when needed, full traces, recovery results, and risk approval |

Do not add every test type to every risk. Pick methods capable of triggering and detecting the exact failure mode. For instance, load testing will not catch authorization flaws without security scenarios; UI testing is insufficient to prove callback idempotency.

### 5.1. Depth by Testing Layer

~~~mermaid
flowchart TD
    R["Describe failure scenario"] --> S["Assess impact, likelihood,<br/>and detection gap"]
    S --> D{"What level are risk<br/>and gap?"}
    D -->|"Low"| U["Component tests<br/>and basic checks"]
    D -->|"Medium"| C["Add contract tests<br/>and integration tests"]
    D -->|"High"| E["Add system flows<br/>and failure conditions"]
    D -->|"Very high"| H["Representative environment, recovery<br/>or load/security tests, independent review"]
    U --> V["Evaluate oracles and evidence"]
    C --> V
    E --> V
    H --> V
    V --> G{"Is residual risk<br/>accepted?"}
    G -->|"Not yet"| M["Add controls or<br/>adjust scope"]
    M --> S
    G -->|"Yes"| P["Record decision<br/>and monitoring conditions"]
~~~

### 5.2. When to Increase Depth?

Increase depth when one or more signs appear:

- Behavior carries major consequences such as financial transactions, access permissions, personal data, or irrecoverable data.
- The flow spans multiple services, multiple owning teams, or external vendors.
- Involves asynchronous processing, resource contention, retries, timeouts, or event ordering.
- Changes affect public contracts, data schemas, or authentication mechanisms.
- Past bugs slipped through testing or were discovered only in production.
- Current oracles do not inspect final states or evidence lacks independence.
- Test environments differ significantly from real environments.
- Architectural, technological, or vendor changes raise uncertainty.

Increasing depth can mean adding boundary data, concurrency tests, contract tests, fault injection, recovery checks, scripted manual verification, or adding traces. Select measures tied directly to identified gaps.

### 5.3. When Can Current Depth Be Maintained?

Current depth can be maintained when behavior has low impact, is well-controlled, has clear oracles, shows stable results, and has no significant changes at relevant boundaries. This decision still needs recording along with its evaluation basis and reassessment conditions.

Do not reduce depth solely because the release window is short. If resources are constrained, prioritize by risk, clearly note unverified areas, and escalate residual risk acceptance decisions to authorized stakeholders.

## 6. Applied Example: Payment and Scheduling Flow

Suppose a booking platform allows customers to select a time slot, pay, and receive confirmation. The following risks illustrate how to combine impact, likelihood, and detection gaps.

| Risk | How the defect can happen | Common detection gap | Appropriate depth |
| --- | --- | --- | --- |
| Double-booked time slot | Two concurrent requests both read available status before writing | Tested only sequentially, without confirming uniqueness in final state | Concurrency testing at integration layer, checking data constraints and booking flow |
| Payment recorded twice | Duplicate callbacks trigger repeated transaction updates | Simulated only a single successful callback | Contract tests, duplicate callbacks, idempotency checks, and transaction state reconciliation |
| Payment succeeded yet booking stays pending | Event or callback is delayed, lost, or errors out | Checked only immediate response from payment API | Asynchronous testing, retries, dead-letter, reconciliation, and final state checks |
| User sees another person's schedule | Permission checked only in UI | Did not attempt direct API access with another identity | API authorization tests, role-based negative tests, and data leakage checks |
| System slows down at peak times | Concurrent load exhausts connections or increases processing time | Functional suite ran only under low load | Load testing with representative usage profiles, measuring latency percentiles and error rates |

Detailed example for duplicate payment callback:

1. Create a booking in awaiting-payment state.
2. Send a valid callback with the same transaction ID and event ID twice.
3. Verify the system records only one payment transaction and does not execute two state transitions.
4. Check responses for duplicate callbacks against the defined contract.
5. Reconcile transaction and booking status via correlation ID.
6. Test a callback arriving after the reconciliation job has run to verify late-status handling.

This testing goes deeper than a single successful API test case because it actively creates failure conditions and verifies business invariants in the final state. If the system lacks necessary observability or reconciliation data, that gap must be addressed before declaring the risk controlled.

## 7. Prioritizing Under Resource Constraints

When unable to test everything at the same depth, order work by priority:

1. Risks with severe consequences or mandatory requirements in safety, security, legal, and data.
2. Core business journeys and changes directly affecting them.
3. Integration boundaries with defect history, external dependencies, or low detectability.
4. Defects that previously escaped to production and areas with large changes.
5. Features with low impact, easy detection, and recoverability.

Risk-based prioritization does not mean skipping baseline testing. Every change still needs an appropriate minimum level of verification, such as compilation, static analysis, relevant component tests, and basic regression checks. Extra effort is reserved for higher-risk scenarios.

A scope-reduction plan should state:

- Risks tested at full depth.
- Risks with partial evidence only.
- Untested scenarios and reasons.
- Mitigation measures or supplementary monitoring.
- Owner accepting residual risk and reassessment timing.

## 8. Tracking and Adjusting Depth Based on Evidence

Testing depth should not stay fixed forever. After each run, incident, architectural change, or user feedback, the team must update its assessment.

Useful signals include:

| Signal | What it indicates | Potential action needed |
| --- | --- | --- |
| Defects escaping to production | Likely missing scenarios, oracles, or representative environments | Analyze root cause and add tests where early detection is possible |
| High flaky rate | Unstable test signals | Fix shared data, synchronization, timeouts, or dependencies |
| Many integration defects | Issues with contracts or cross-team coordination | Increase contract tests, integration tests, and version management |
| Slow defect triage | Insufficient evidence and observability | Add structured logs, traces, and correlation IDs |
| Small changes causing recurring defects | Regression suite may not cover root cause | Add regression scenarios tied to confirmed defects |
| Risk lowered after new controls | Likelihood or detection gap has shifted | Re-score risk and consider optimizing depth |

When a defect is found, add a reproducing test before or alongside fixing it if possible. New tests must check the root cause and triggering conditions, not merely repeat surface symptoms.

Metrics must be read alongside scope and oracle quality. Rising pass rates may stem from trimming hard scenarios; rising test counts may only create duplication. Track risk coverage, escaped defects, stability, and detection time together.

## 9. Template for Recording Testing Depth Decisions

The following template can be used for each critical risk:

~~~text
Risk ID / name:
Related journey and components:
Description of conditions and potential defect:
Consequences to users / data / operations:

Impact (I, 1-5):
Likelihood (L, 1-5):
Detection gap (G, 1-5):
Priority score R = I x L x G:
Assumptions and supporting assessment data:

Existing tests:
Existing oracles and evidence:
Gaps to address:
Selected testing depth:
Pass criteria / quality gate:
Residual risk:
Risk acceptor:
Reassessment conditions and timing:
~~~

This template helps explain why a risk needs more testing or why current depth is considered sufficient. It also creates a decision trail when scope, resources, or release conditions change.

## 10. Testing Depth Selection Checklist

- [ ] Describe potential defects with concrete conditions, deviations, and consequences.
- [ ] Assess impact on users, data, finance, safety, and operations.
- [ ] Estimate likelihood based on usage frequency, complexity, and defect history.
- [ ] Assess detectability using existing oracles, coverage, environments, and observability.
- [ ] Explicitly record assumptions and limitations of the risk scoring scale.
- [ ] Select test layers and failure conditions matching the failure mode to detect.
- [ ] For high risks, gather evidence at relevant boundaries and verify final states.
- [ ] Verify timeouts, retries, concurrency, recovery, or load when those conditions apply.
- [ ] Define quality gates and authorized persons to accept residual risk.
- [ ] Store results, versions, data, environments, and evidence for reproducibility.
- [ ] Update depth when escaped defects, architectural changes, or new operational signals appear.

Choosing testing depth by risk helps the team focus on deviations carrying major consequences and low detectability. When each testing investment ties to a failure scenario, an oracle, and concrete evidence, the strategy becomes explainable, adaptable, and supports release decisions responsibly.
