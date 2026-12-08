# Identifying Work That Requires Human Judgment

Automation helps verify conditions with clear expected outcomes quickly, repeatedly, and consistently. However, many questions about product quality require someone who understands the context to observe, ask questions, interpret signals, and weigh consequences. For example, whether a flow is truly intuitive for a new user, whether a security alert is exploitable in the current architecture, or whether an unexpected behavior violates a business rule — these questions often require human judgment.

Identifying work that requires human judgment is an important decision when building a testing strategy. The goal is not to rigidly classify every activity as manual or automated. The team needs to determine which parts can be executed repeatedly by machines, which parts require humans to explore or evaluate, and at which points an authorized person must make a decision. An appropriate division of labor puts expertise in the right place, keeps feedback fast, and produces sufficiently reliable evidence for quality decisions.

## 1. Distinguishing manual execution from human judgment

An activity performed manually does not necessarily require much judgment. Conversely, an automated process may still require humans to interpret results or approve actions.

Three layers of work should be distinguished:

- **Execution:** operating or running a check to produce a result. This can be performed by a human or a tool.
- **Interpretation:** understanding results in context, determining meaning, confidence level, cause, and impact. This work often requires human expertise.
- **Decision:** choosing to fix, accept, investigate further, limit a release, or halt deployment. Decisions may require approval from a business, risk, or product owner.

For example, a tester may manually execute a login script following fixed steps. If the outcome can always be determined by an assertion, execution can be automated. However, when evaluating whether an error message helps users understand how to recover, the tester needs to observe and exercise judgment. If a defect is found that could affect transactions, an authorized person must decide what level of risk is acceptable.

Therefore, classify each part of the work rather than labeling an entire activity as “manual” or “automated”.

## 2. Recognizing signals that require human involvement

Work typically requires human judgment when it has one or more of the following characteristics:

- **Expected outcomes cannot yet be fully specified by rules:** requirements use words such as easy to understand, natural, appropriate, helpful, or trustworthy.
- **Context affects the conclusion:** the same behavior may be right in one situation and harmful in another.
- **Unknowns need to be explored:** the team does not know in advance every path, data value, or interaction that could produce a defect.
- **Multiple signals need to be synthesized:** logs, user behavior, business data, and responses from multiple components must be interpreted together.
- **Consequences require expert judgment:** a finding may be a false positive, a conditional risk, or a severe issue depending on the architecture.
- **Evaluation depends on target users:** usability, accessibility, language, content, and suitability must be assessed from a human perspective.
- **Conflicts or exceptions need resolution:** criteria are unclear, requirements conflict, or evidence is insufficient for an automated conclusion.
- **Decisions carry accountability and authority:** risk acceptance, waivers, sign-off, or release require an accountable person.

These signals do not mean everything must be done by hand. Tools can still collect data, run scripts, detect patterns, or organize results; humans focus on the parts requiring understanding and decision-making.

## 3. Using criteria to decide the level of automation

Work can be evaluated along several dimensions. There is no need to create complex scores for every task; a table of guiding questions helps the team hold grounded discussions.

| Evaluation dimension | Easier to automate when | More human judgment needed when |
|---|---|---|
| Expected outcome | Clear pass/fail conditions exist | Multiple acceptable outcomes exist or interpretation is needed |
| Repeatability | Data and execution steps are stable | Direction needs to change based on observations |
| Frequency | Run frequently on every change | Only needed per event or periodically |
| Context | Low dependence on users, business domain, or environment | Depends on role, goal, circumstance, or consequences |
| Exploration | Known and modeled cases | Need to discover new scenarios or unknown hypotheses |
| Input data | Can be generated and controlled by machine | Need to evaluate content, semantics, or realistic data |
| Diagnosis | Failures have clear symptoms and sources | Need to synthesize multiple sources and rule out hypotheses |
| Cost | Automation significantly reduces repetitive work | Cost of creating and maintaining automation outweighs benefit |
| Decision risk | Can be handled by predefined policy | Authorized person must weigh consequences and exceptions |

A task may score high for automation on execution but low on evaluation. For example, a tool can automatically scan accessibility and report contrast errors, but an expert still needs to determine impact in real flows and check issues the tool does not detect.

## 4. Judgment in exploratory testing

Exploratory testing is an activity in which learning, test design, and test execution happen simultaneously. The tester observes the product, forms hypotheses, chooses the next action, and adjusts direction based on results.

This approach is useful when:

- Requirements do not yet describe all behaviors.
- New features or major changes lack a defect history.
- Multiple components interact in ways that are hard to predict.
- The team needs to find defects beyond written test cases.
- User feedback or incidents suggest a scenario that has not yet been modeled.

Exploratory testing is not random interaction without a goal. The tester needs a goal, scope, timebox, and a way to record findings. A test charter may describe:

- **Goal:** the question or risk to explore.
- **Scope:** features, roles, environment, and data.
- **Boundaries:** conditions not to cross or actions that could cause side effects.
- **Exploration direction:** hypotheses or groups of scenarios to try.
- **Evidence:** notes, logs, screenshots, videos, data, and reproduction steps.
- **Results:** findings, new questions, and untested areas.

For example, with a file upload feature, a tester may explore renaming a file mid-upload, losing connection, resubmitting requests, uploading duplicate files, opening multiple tabs, and changing permissions partway through. A fixed script can check several known scenarios; the tester observes interactions and uncovers unexamined assumptions.

After an exploratory session, scenarios with repeatable value should be converted into test cases or appropriate automated checks. In this way, human judgment expands understanding, while automation protects already-verified behaviors.

## 5. Evaluating usability and user experience

Usability is more than an interface without visual bugs. You need to know whether target users understand information, find the right actions, complete tasks, and recover when they make mistakes.

Humans need to be involved when evaluating:

- Whether content and control labels are understandable to target users.
- Whether interaction flows fit real-world tasks.
- Whether error messages help users understand what happened and what the next step is.
- Whether loading, waiting, success, and failure states are communicated clearly.
- Whether users could be misled into wrong decisions by how information is presented.
- Whether the product supports diverse needs, experience levels, and usage contexts.

Automated checks can be combined with human evaluation. Tools can verify that elements have accessible names, links are valid, or pages have basic structure. Testers and representative users need to evaluate whether those names convey the intended purpose, whether the step sequence makes sense, and whether tasks can be completed in real contexts.

When organizing a usability test, define the tasks, participant group, environment, observation method, and analysis criteria beforehand. Avoid guiding participants step by step to the extent that design issues are masked. Record hesitation points, interaction errors, questions, completion times, and feedback, while protecting participant privacy.

## 6. Evaluating accessibility with both tools and experts

Accessibility testing needs to combine automated checks, manual checks, and evaluation with assistive technologies or users with relevant needs.

Automated tools can detect certain issues such as missing attributes, rule-based color contrast, heading structure, or invalid links. However, tools struggle to fully evaluate:

- Whether a screen reader conveys the right meaning and content order.
- Whether keyboard-only users can reach every function and know where focus is.
- Whether form errors are associated with fields and announced appropriately.
- Whether content, icons, and instructions are easy to understand.
- Whether interaction flows can be completed with assistive technology in realistic situations.

Accessibility experts need to determine applicable standards, severity levels, and testing methods. When appropriate, users of assistive technology should participate in evaluation to provide evidence from real experience. A clean automated scan report should not be treated as sufficient proof that a product is accessible.

## 7. Interpreting findings and anomalous results

Many tools generate alerts that require verification by someone with domain expertise. A security alert may not be exploitable in the actual configuration; a performance alert may be caused by the measurement environment; a data error may stem from an incorrect fixture rather than the product.

Humans need to be involved to:

1. Identify the conditions that triggered the alert.
2. Verify scope and reproducibility.
3. Cross-check against actual architecture, data flows, and permissions.
4. Distinguish product defects, environment issues, test data issues, and false positives.
5. Assess impact and priority.
6. Propose remediation or mitigation.
7. Define the evidence required to close the finding.

For example, a dependency scanner reports a vulnerable library. An expert needs to determine the actual packaged version, whether the component is used at runtime, whether the call path is reachable, what mitigations exist in configuration, and what update obligations apply. The tool provides a signal; the reviewer determines what that signal means in the system.

For performance results, an expert needs to analyze workload, warm-up, cache, noise, percentiles, and bottlenecks before drawing conclusions. A single high-latency run is not enough to conclude the system fails if the environment or measurement method is unsuitable.

## 8. Evaluating content, business rules, and context

Some defects lie not in data structure but in meaning. A machine can verify calculations against a given formula, but someone who understands the business domain must confirm whether the formula matches current policy and real-world cases.

Work requires human expertise when evaluating:

- Whether message copy, instructions, and translations fit the context.
- Whether business rules reflect current policy.
- Whether an exception is valid for a specific customer type or transaction.
- Whether the way data is presented could cause users to misinterpret it.
- Whether system-recommended results fit the situation and defined boundaries.
- Whether boundary or unusual data has valid meaning in the business domain.

For example, a system may calculate tax accurately according to the programmed formula, yet the formula or applicability conditions were misinterpreted from policy. Automated tests will confirm the program does what was written; a business specialist must confirm whether that matches the rule that should be implemented.

When using real data, evaluators must protect sensitive information and access only what is necessary. Any exception decision must be recorded with its rationale and authority.

## 9. Identifying points that require human approval

Some decisions should not be fully automated because they involve accountability, risk appetite, or commitments to users.

Examples:

- Accepting open defects prior to release.
- Waiving an analysis rule or security control.
- Confirming a qualitative acceptance criterion.
- Deciding to halt or continue deployment when anomalous signals appear.
- Accepting a compatibility or accessibility limitation.
- Deciding how to handle a data issue or incident impacting customers.
- Approving the scope and results of specialized security testing.

Tools can aggregate data and propose a status based on rules. An authorized person still needs to review evidence, limitations, and consequences before deciding. Distinguish between the person executing tests, the risk owner, and the approver; in some cases, these roles should be independent.

## 10. Combining automation with human judgment

An effective organization typically divides activities into parts:

- Automatically collect data, run repeatable checks, and detect rule-based deviations.
- Humans review contextual findings, investigate anomalies, and explore new scenarios.
- Authorized owners make decisions on risks, exceptions, and acceptance.
- Valuable outcomes are converted into rules, test cases, or guidelines to reduce future repetitive work.

A coordination flow might look like:

1. Pipeline runs tests and analysis tools.
2. System groups results, deduplicates them, and tags the version.
3. Testers triage findings that require interpretation.
4. Appropriate specialists verify issues in their respective domains.
5. Product or risk owners decide when exceptions need to be accepted.
6. The team adds automated checks for confirmed stable behaviors.
7. Cases requiring exploration or qualitative evaluation continue to be scheduled manually.

The following diagram illustrates this division:

~~~mermaid
flowchart TD
    A["Requirement, change, or quality signal"] --> B["Automate checks with clear outcomes"]
    B --> C["Aggregate results and detect anomalies"]
    C --> D{"Context or judgment needed?"}
    D -->|No| E["Apply approved handling rules"]
    D -->|Yes| F["Tester / specialist reviews"]
    F --> G{"Authoritative decision needed?"}
    G -->|Yes| H["Risk / product owner decides"]
    G -->|No| I["Record conclusion and action"]
    H --> I
    E --> J["Save evidence and update controls"]
    I --> J
    J --> K["Convert repeatable cases into appropriate checks"]
~~~

## 11. Preparing judgment-based work for consistent results

Human judgment can vary across reviewers. Consistency can be improved by preparing criteria, guidelines, and evidence.

An evaluation activity should define:

- Goal and questions to be answered.
- Scope, target subjects, and conditions.
- Evaluation criteria or rubric.
- Expertise and roles of participants.
- Data, environment, and supporting tools.
- How observations and conclusions are recorded.
- How disagreements between reviewers are handled.
- Who has authority to confirm or approve.

For qualitative evaluations, a rubric should describe levels using concrete examples. For instance, rather than merely scoring “usability: 4/5”, record which task was performed, where users encountered obstacles, what level of assistance was needed, and the rationale for the rating.

For exploratory testing, use charters and session notes so others understand what was explored. For security triage, use a verification procedure so findings of the same type are evaluated consistently.

When two experts disagree, record the differing evidence and assumptions, identify the person authorized to arbitrate, or perform additional checks. Disagreements should not be resolved simply by averaging scores when the nature of the criteria requires a grounded conclusion.

## 12. Managing bias and limitations in judgment

Human judgment is valuable, but it can also be influenced by bias, prior experience, and observation conditions.

Common risks include:

- **Confirmation bias:** only looking for evidence that supports an initial hypothesis.
- **Familiarity bias:** evaluating a flow the way developers are used to using it rather than as a new user would.
- **Recency bias:** treating a newly encountered defect as more common than it actually is.
- **Specialization bias:** focusing too heavily on one discipline and overlooking cross-cutting impacts.
- **Observer effect:** participants changing their behavior when they know they are being evaluated.
- **Fatigue and time pressure:** reducing attention and causing signals to be missed.

Impact can be reduced by:

- Defining questions and hypotheses before testing.
- Using consistent evaluation criteria.
- Inviting people with different perspectives or target users to participate.
- Recording raw observations before drawing conclusions.
- Separating evidence from interpretation.
- Using a second reviewer for high-risk issues.
- Running testing sessions under suitable conditions with breaks.
- Reviewing historical data rather than relying on a single isolated experience.

Disagreements or uncertainty levels should not be hidden. Reports should show what was observed, what was inferred, and what still needs verification.

## 13. Recording evidence for judgment-based work

Evidence for activities requiring judgment is not necessarily pass/fail. It may include observations, notes, videos, logs, user feedback, expert review results, or decision records.

A record should capture:

| Item | What to record |
|---|---|
| Goal | Question or risk evaluated |
| Scope | Feature, version, role, environment, and boundaries |
| Participants | Role, expertise, or user group; store only necessary personal data |
| Method | Charter, tasks, rubric, tools, or procedure |
| Observations | Behavior, errors, obstacles, and actual data |
| Interpretation | Meaning, impact, assumptions, and confidence level |
| Conclusion | Pass, fail, needs investigation, or insufficient evidence |
| Actions | Owner, deadline, and verification method |
| Approval | Authorized person and decision when needed |

Do not record sensitive participant data if unnecessary. Videos or session recordings must have appropriate notice, access controls, retention periods, and deletion procedures.

When a finding is confirmed and repeatable, convert it into a test case, check rule, or acceptance criterion if appropriate. Keep a link to the original exploratory evidence so context is not lost.

## 14. Example: identifying work requiring judgment in a checkout flow

Suppose a team is developing a new checkout flow. The team has unit tests for formulas, integration tests for APIs, and end-to-end tests for the main journey. Even so, questions remain that require human evaluation.

| Task | Part that can be automated | Part requiring human judgment |
|---|---|---|
| Total price calculation | Verify defined formulas, boundary values, units, and rounding rules | Business specialist confirms fee policy and exception cases |
| Timeout handling | Simulate timeouts, retries, duplicate callbacks, and verify idempotency | Tester evaluates whether status messages cause risky resubmissions by users |
| Refund authorization | Check roles, APIs, and cross-tenant access | Security specialist evaluates permission model and impact of unusual access paths |
| Checkout experience | Verify elements, states, navigation, and rule-based errors | Representative users evaluate understandability, trust, and recovery after mistakes |
| Anomalous transaction detection | Alert based on defined thresholds and rules | Analyst verifies alerts, transaction context, and need for investigation |
| Release decision | Aggregate test results and agreed thresholds | Product and risk owners decide how to handle gaps or exceptions |

During an exploratory testing session, a tester may try starting checkout, switching to another app, returning after session expiration, refreshing the page, or changing the payment method. Upon seeing a “processing” message without knowing whether the transaction was submitted, the tester records a status comprehension issue and proposes additional checks.

The team can then automate transaction status verification and deduplication. However, whether the message is understandable to users still needs evaluation through appropriate tasks and feedback. Finally, the product owner reviews the evidence and decides whether experience criteria are met or need improvement.

## 15. Process for identifying and managing judgment-based work

The following process can be applied when building the strategy:

1. **List work to test:** start from requirements, risks, changes, and quality questions.
2. **Determine expected outcomes:** check whether outcomes can be described by clear rules or require interpretation.
3. **Separate execution, interpretation, and decision:** identify which parts can be automated and which require human involvement.
4. **Assign expertise:** select people with appropriate domain, security, performance, accessibility, or UX understanding.
5. **Prepare methods:** define charters, rubrics, environments, data, and evidence.
6. **Execute and record:** capture observations, results, assumptions, and limitations.
7. **Triage and decide:** verify findings, classify risk, and assign actions.
8. **Convert repeatable outcomes into appropriate checks:** add automated tests or standard guidelines once behavior is clear.
9. **Review effectiveness:** evaluate finding quality, consistency, cost, and remaining gaps.

## 16. Checklist for identifying work requiring human judgment

Before finalizing how testing is organized, check:

- Can expected outcomes be expressed as clear pass/fail rules?
- Does the work depend on context, meaning, user experience, or business consequences?
- Are there unknown scenarios that need to be explored?
- Which parts can tools execute repeatedly and what evidence do they produce?
- Who needs to interpret alerts, anomalous data, or qualitative results?
- Are there decisions requiring product owner, risk owner, or expert approval?
- Do participants have sufficient expertise and understand the scope?
- Do methods, rubrics, and charters help produce consistent results?
- Does evidence separate observations, interpretations, and decisions?
- Have biases, sample limitations, and uncertainty levels been recorded?
- Are repeatable findings converted into appropriate test cases or controls?
- Are participant privacy and data protected?

The diagram below summarizes how to decide which work requires judgment:

~~~mermaid
flowchart TD
    A["Testing task or quality signal"] --> B["Determine expected outcome"]
    B --> C{"Clear rules and repeatable?"}
    C -->|Yes| D["Automate execution and checks"]
    C -->|No| E["Identify needed context and expertise"]
    E --> F["Human explores or interprets"]
    D --> G["Review anomalies and limitations"]
    F --> G
    G --> H{"Authoritative decision needed?"}
    H -->|Yes| I["Owner / specialist decides"]
    H -->|No| J["Record conclusion and action"]
    I --> J
    J --> K["Save evidence and improve checks"]
~~~

Human judgment is most valuable where outcomes depend on context, unknowns must be explored, or consequences must be weighed. Automation should still handle repeatable execution and checks with clear rules. By properly separating execution, interpretation, and decision, the team maintains fast feedback while ensuring important conclusions have appropriate expertise, evidence, and accountability.
