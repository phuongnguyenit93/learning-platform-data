# Using 5 Whys or Causal Diagrams with Awareness of Limitations

## Learning Outcomes

After completing this lesson, learners can:

1. Explain the purpose of 5 Whys and causal diagrams in post-incident analysis, recognizing them as tools for structuring reasoning rather than proof of root cause on their own.
2. Craft accurate problem statements with scope, timeframe, impact, and observable evidence before asking "Why?".
3. Conduct 5 Whys systematically based on evidence, avoiding personal blame or stopping at the nearest symptom.
4. Recognize the limits of linear causal chains: multiple branches, interacting causes, feedback loops, latent conditions, and factors increasing likelihood/impact.
5. Select diagrams fitting the analytical question: causal graph, fishbone, fault tree, event timeline, barrier analysis, or sequence diagram.
6. Distinguish chronology, correlation, and causation; verify every arrow in a diagram with evidence.
7. Triangulate hypotheses across multiple sources: telemetry, logs, traces, change records, runbooks, customer reports, interviews, and business data.
8. Clearly record facts, hypotheses, assumptions, unknowns, confidence, and observation limits; update conclusions when new evidence arrives.
9. Combine 5 Whys with causal diagrams to analyze complex issues without forcing a single "root cause."
10. Convert verified causal factors into remediations with owners, deadlines, acceptance criteria, and effectiveness verification.
11. Facilitate blameless analysis sessions ensuring participants can describe context, pressures, and information available at decision time.
12. Write honest postmortem conclusions separating confirmed causes from undetermined items and avoiding false certainty.

This lesson belongs to the **Post-Incident Analysis** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. The module builds service incident management capabilities from detection, impact classification, and Incident Command organization to investigation, mitigation, and recovery verification, while developing emergency communication, blameless postmortems, runbook improvement, and response drills. This lesson focuses on **using 5 Whys or causal diagrams with awareness of limitations** to understand conditions and mechanisms contributing to incidents, thereby improving the system.

> **Principle:** A neat diagram or a chain of five questions does not by itself prove causation. Every conclusion requires evidence, scope, and a confidence level. When multiple factors interact, branch out; when unknown, state it is unknown. The goal is learning and improving operational conditions, not finding someone to blame.

Incident IDs, services, timestamps, metrics, role names, and examples in this lesson are **hypothetical for training purposes**. Never treat them as facts from a real incident or default operational thresholds. Real analyses must follow organizational policies on evidence retention, access permissions, security, privacy, and postmortem processes.

---

## 1. What Does Post-Incident Causal Analysis Answer?

An incident may have been mitigated and service restored, yet the organization still needs to understand why the system entered that state, why impact occurred, why detection/response took the time it did, and which conditions need changing.

Post-incident analysis helps answer:
- Which events occurred and in what scope?
- How were users or business operations affected?
- Which conditions created or raised the likelihood of the incident?
- Why didn't controls prevent, detect, or contain the impact?
- Why were responses/mitigations effective or ineffective?
- What helped the team detect and recover?
- What evidence supports each conclusion?
- What remains unknown?
- Which system, process, or operational changes are needed?

### 1.1. Not Every Incident Has a Single Cause

A production failure usually results from multiple concurrent conditions:
- A change increased latency.
- Retry policies amplified load.
- Connection pools had inadequate limits.
- Alerts missed the actual user journey.
- Runbooks lacked guidance for dependency degradation.
- Cross-team ownership was unclear.
- Traffic patterns then differed from tests.

Picking only one factor risks omitting the mechanisms that made the incident severe.

### 1.2. Analysis Is Not a Blame-Finding Exercise

Useful questions:
- What options did systems and processes present?
- What information did on-call have at the time?
- What did tooling display?
- What did the runbook instruct?
- Why didn't controls detect it earlier?
- What conditions led a locally reasonable decision to produce a bad outcome?

Less useful questions:
- Who made the mistake?
- Who forgot to check?
- Why didn't they know?
- Who is at fault?

Operational accountability remains essential; blameless analysis does not ignore ownership or work standards. It finds ways to make systems safer even when humans err or face unexpected conditions.

### 1.3. Conclusions Must Connect to Improvement Actions

An analysis only creates value when it helps the organization change:
- Design and guardrails.
- Monitoring and alerting.
- Capacity and resilience.
- Runbooks and decision rights.
- Handoffs and incident coordination.
- Data validation and recovery.
- Training, exercises, and operational readiness.

Avoid concluding with "the cause was human carelessness" or "need to pay closer attention."

## 2. Concepts to Distinguish Before Using Tools

### 2.1. Symptom, Trigger, Mechanism, and Causal Factor

| Concept | Meaning | Hypothetical Example |
|---|---|---|
| **Symptom** | Observable manifestation | Checkout requests time out. |
| **Trigger** | Event close to incident onset | A dependency began responding slowly. |
| **Mechanism** | Technical mechanism linking conditions to symptom | Connection pool held too long and exhausted slots. |
| **Contributing factor** | Condition making incident likelier, wider, or longer | Retries lacked proper backoff. |
| **Latent condition** | Underlying condition existing prior to incident | Capacity model did not account for traffic bursts. |
| **Control gap** | Missing or ineffective control | No alert on end-to-end checkout success. |
| **Impact amplifier** | Factor increasing impact magnitude | Multiple tenants shared one pool. |
| **Recovery factor** | Condition aiding mitigation/recovery | Ability to shift traffic under control. |

Not every contributing factor is a root cause. An incident can have multiple causal factors and multiple control gaps.

### 2.2. Root Cause Is Not Always a Single Endpoint

The term "root cause" can mislead analysts into believing they must find one deepest, singular cause. In complex systems, outcomes typically emerge from a network of interacting conditions.

More accurate terms include:
- Causal factors.
- Contributing conditions.
- Triggering event.
- Failed or missing controls.
- Systemic conditions.
- Unresolved hypotheses.

If your organization still requires a "root cause" field, clearly note it as the primary confirmed mechanism within the analysis scope, without claiming other factors were unimportant.

### 2.3. Necessary Cause vs. Sufficient Cause

- **Necessary cause:** condition required for a given outcome in the modeled system.
- **Sufficient cause:** set of conditions enough to produce the outcome in the model.
- **Contributing cause:** factor that contributes, yet alone does not explain the outcome.

In real operations, proving necessary/sufficient causes can be hard. Do not use strong causal labels when evidence shows only correlation or contribution.

### 2.4. Fact, Inference, Hypothesis, and Assumption

| Type | Understanding | Example |
|---|---|---|
| **Fact** | Sourced, verifiable observation | Dashboards/logs recorded p95 latency rising in a defined window. |
| **Inference** | Interpretation grounded in facts | Rising latency likely caused requests to hold connections longer. |
| **Hypothesis** | Explanation needing further checks | Retry storm may have drained the pool faster. |
| **Assumption** | Provisional premise to continue analysis | All instances used the same retry configuration. |
| **Unknown** | Insufficient evidence | Exact count of affected transactions undetermined. |

Tag key claims by type so hypotheses do not quietly turn into "facts" through repetition.

## 3. What Is 5 Whys and When to Use It?

5 Whys is a technique of asking "Why did this happen?" iteratively to move from symptoms to contributing conditions and mechanisms. Each answer becomes the prompt for the next question.

It works well when:
- Problem scope is relatively clear.
- There is a mechanism chain to explore.
- Analysts can trace evidence for each answer.
- The goal is uncovering improvable system conditions.
- A simple discussion structure is needed during the postmortem.

### 3.1. Five Is Not a Rigid Rule

You might need three questions or eight. Stop when:
- You've identified an actionable, evidence-backed system condition.
- Further questions would produce pure speculation.
- An analytical branch needs to split.
- A different method is needed for verification.
- Scope leaves the incident and requires a separate investigation.

Do not force exactly five questions just to fill out a template.

### 3.2. 5 Whys Does Not Prove Root Cause

A question chain can construct a plausible yet false story. Each answer must be verified with evidence. Otherwise, 5 Whys merely organizes opinions.

### 3.3. When Is 5 Whys Insufficient?

Do not rely solely on a single linear chain when:
- Multiple components or dependencies interact.
- Multiple independent conditions contribute together.
- Feedback loops exist (e.g., retries raise load, load causes timeouts).
- The incident spans multiple phases and failure modes.
- Teams, tenants, or regions experience differing impacts.
- Barrier/control failures must be analyzed.
- Evidence is insufficient to isolate one causal path.

In these cases, pair 5 Whys with causal graphs, fault trees, timelines, or barrier analysis.

## 4. Writing a Problem Statement Before Asking "Why?"

A vague problem statement leads to vague answers. Describe the phenomenon and impact in observable terms.

### 4.1. Components of a Problem Statement

- **What:** which behavior or symptom occurred?
- **Where:** which service, component, region, or tenant?
- **When:** which time window?
- **Who/what was affected:** which user journey, request, transaction, or partner?
- **Magnitude:** verified severity/volume.
- **Evidence:** observation sources.
- **Boundary:** what is out of scope or still unclear?

### 4.2. Weak Problem Statement Example

"Checkout failed because the database was overloaded."

This mixes symptom, causal hypothesis, and conclusion. It omits scope, timeframe, and evidence.

### 4.3. Better Problem Statement Example

"Between 09:10 and 09:42 UTC, a subset of Mobile Checkout in APAC experienced sharply elevated timeout rates. Gateway logs and synthetic tests show failures at the confirmation step; some transactions have undetermined final states. Web Checkout did not fall within the same failure scope per current checks."

This describes what was observed. Causes remain questions to analyze.

### 4.4. Do Not Stuff Conclusions Into the Problem Statement

Avoid:
- "Bad deployment caused an outage."
- "Engineer misconfigured settings."
- "Vendor broke the system."
- "Database was the root cause."

State observable events, then test causal relationships.

## 5. Evidence-Based 5 Whys Workflow

### 5.1. Step 1: Lock Scope and Analytical Questions

One incident may need multiple 5 Whys chains:
- Why did the user journey time out?
- Why was detection delayed?
- Why did the first mitigation fail?
- Why weren't transaction states resolved quickly?
- Why did customer communications misstate scope?

Do not cram every question into one chain. Each chain should target a clear outcome.

### 5.2. Step 2: Gather Evidence Before Asking Questions

Sources may include:
- Metrics and dashboards.
- Logs and traces.
- Synthetic/user journey tests.
- Deployment/config/change records.
- Alert/paging history.
- Queue, database, and dependency telemetry.
- Transaction/audit records per permissions.
- Runbooks and service documentation.
- Incident channel/decision logs.
- Support tickets and customer reports.
- Participant interviews.

Record sources, timestamps, time zones, scope, and limitations for each source.

### 5.3. Step 3: Ask Neutral Questions

Ask "What conditions caused requests to time out?" instead of "Who made requests time out?". Questions should probe mechanisms, design, information, and controls.

### 5.4. Step 4: Record Answers and Evidence

Each row should include:
- The "Why" question.
- Current answer.
- Supporting evidence.
- Refuting or missing evidence.
- Confidence.
- Verification owner.
- Next question or branch to open.

### 5.5. Step 5: Branch Out When Multiple Causes Exist

If the answer is "pool exhausted because requests held connections long and retries rose," split into:
- Why did requests hold connections long?
- Why did retries rise?
- Why did the pool lack suitable guardrails or alerts?

Never pick just one branch merely because it is easiest to fix.

### 5.6. Step 6: Check Stopping Criteria

A chain can stop when it reaches an improvable system condition with strong evidence. If the next answer is "someone wasn't careful," ask what the system allowed, which info/guardrails were missing, and why.

### 5.7. Step 7: Test Causal Claims and Actions

For each answer, ask:
- What evidence proves this link?
- Are there alternative explanations?
- If this condition hadn't existed, would the outcome have changed?
- Can this be tested in staging or historical data?
- Which action reduces likelihood/impact?
- How will we verify action effectiveness?

## 6. Verifiable 5 Whys Table Template

| Level | Question | Current Answer | Evidence | Confidence | Next Step |
|---|---|---|---|---|---|
| Why 1 | Why did the user journey time out? | Requests exceeded timeout at confirmation step. | Traces and synthetic results. | Confirmed | Check dependency spans. |
| Why 2 | Why was confirmation slow? | Downstream response times increased. | Dependency metrics. | Supported | Check pool behavior. |
| Why 3 | Why were pool connections held long? | Connections stayed open while waiting on downstream. | Trace/pool telemetry. | Supported | Check concurrency/retries. |
| Why 4 | Why did connection-holding load rise? | Retries and concurrency increased together. | Gateway logs/config. | Under investigation | Analyze retry semantics. |
| Why 5 | Why didn't the system cap impact? | Pool saturation guardrails and alerts were insufficient. | Config/runbook/alert review. | Confirmed gap | Design controls and tests. |

This is a structural example. Do not treat answers as conclusions without evidence. Confidence labels need consistent definitions across the organization.

### 6.1. When an Answer Has Multiple Branches

Avoid writing one long compound sentence. Create separate branches, e.g.:
- Requests held connections long due to downstream latency.
- Retries increased due to client timeout behavior.
- Pool headroom was low due to capacity config.
- Alerts missed early signs due to lacking user-journey signals.

Each branch gets its own evidence and actions.

### 6.2. When the Answer Is Unknown

Write "Unknown — needs verification..." with an owner and method. Never invent speculation just to complete five rows.

## 7. Limitations of 5 Whys

5 Whys is valuable when applied well, yet carries several limitations to keep in mind.

### 7.1. Assumes a Linear Chain

One symptom often has multiple causal paths. A single chain may miss:
- Concurrent factors.
- Impact amplifiers.
- Multi-layer control failures.
- Component interactions.
- Differences across segments.

**Mitigation:** Branch whenever multiple plausible answers emerge; use causal graphs or fault trees for complex systems.

### 7.2. Sensitive to Question Framing

Facilitators can inadvertently steer groups toward a pet hypothesis:
- "Why didn't the team check capacity?"
- "Why did the engineer deploy it wrong?"
- "Why didn't the vendor respond?"

These questions presume fault on a person or team.

**Mitigation:** Use neutral questions: "What capacity information was available before the change?", "Which controls were designed to catch this condition?", "What made that decision reasonable at the time?"

### 7.3. Hindsight Bias

Once outcomes are known, earlier signs appear clearer than they were. Analysts assume on-call "should have known."

**Mitigation:** Reconstruct context at decision time: dashboards, alerts, runbooks, info, and workload actually seen by on-call.

### 7.4. Stopping at Human Error

A chain may stop at "operator entered the wrong input." That fails to explain why the system let an error create major impact.

**Mitigation:** Ask about validation, reviews, blast radius, permissions, automation, feedback, and undo paths.

### 7.5. Forcing Answers Into a Single Cause

Facilitators may pick the branch matching initial opinions and drop conflicting evidence.

**Mitigation:** Record competing hypotheses, counter-evidence, and unchecked branches.

### 7.6. Creating False Certainty

A plausible-sounding answer is not necessarily causal. Asking five times does not turn correlation into causation.

**Mitigation:** Attach confidence levels, sources, limitations, and needed tests.

### 7.7. Cannot Express Feedback Loops or Interactions

Retries raise load; rising load causes timeouts; timeouts trigger more retries. A straight chain cannot capture loops well.

**Mitigation:** Use causal loop/graphs, timelines, and dependency models.

### 7.8. Unsuitable Alone for Every Problem Type

For incidents spanning multiple teams, regions, security, data correctness, or concurrent failure modes, 5 Whys is just one piece. Combine it with fault trees, barrier analysis, timelines, causal graphs, or specialist investigations.

### 7.9. Conclusions Are Not Always Eliminable "Root Causes"

Some factors are normal traits of distributed systems: network latency, dependency outages, partial failures. The goal is not eliminating all failures, but improving fault tolerance, detection, isolation, and recovery.

## 8. Causal Diagrams: Making Multiple Factors and Relationships Visible

Causal diagrams visualize events, conditions, and relationships. They help when a 5 Whys chain falls short or when teams need a holistic picture.

### 8.1. A Diagram Is Not Proof

Every arrow in a diagram is a claim about a relationship. It needs evidence just like a sentence in a postmortem. Never draw an arrow simply because two events occurred close together.

### 8.2. Common Diagram Types

| Diagram Type | Purpose | Limitations |
|---|---|---|
| **Causal graph** | Shows nodes and multi-branch causal links | Easy to mistake hypotheses for facts if unsourced. |
| **Fishbone/Ishikawa** | Brainstorms factor groups by category | Mostly organizes ideas; does not prove causal links. |
| **Fault tree** | Analyzes how a top event arises from combined faults | Requires clear AND/OR logic and scope. |
| **Event timeline** | Orders events chronologically | Sequence does not prove causation. |
| **Barrier analysis** | Examines how preventive/detective/mitigating layers failed | Requires identifying each barrier and control goal. |
| **Sequence diagram** | Shows service/actor interactions over time | Shows call flows, does not conclude root causes. |
| **Causal loop diagram** | Illustrates reinforcing or balancing feedback loops | Links and delays still require verification. |

### 8.3. Choosing a Diagram for the Question

- Brainstorming categories of factors? Fishbone.
- Understanding multiple causal branches? Causal graph.
- Knowing which fault combinations trigger a top event? Fault tree.
- Reconstructing sequence of events? Timeline.
- Understanding why controls didn't stop/contain/detect? Barrier analysis.
- Tracing request interactions across services? Sequence diagram.
- Understanding feedback loops? Causal loop diagram.

You do not need every diagram in one postmortem. Pick the tool answering the critical questions.

## 9. Fishbone: Grouping Ideas Without Rushing to Conclusions

Fishbone/Ishikawa places the problem statement at the "fish head," with major bones representing candidate contributing categories.

### 9.1. Reference Categories

- People/roles: skills, workload, handoffs, staffing, access.
- Process: approvals, change process, incident response, reviews.
- Technology: code, config, architecture, dependencies.
- Data: quality, consistency, migrations, transaction states.
- Observability: metrics, logs, traces, alert coverage.
- Environment: traffic, regions, network, vendors, external events.

Categories are brainstorming prompts, not a mandatory checklist—and not every incident has a "people cause."

### 9.2. How to Use

1. Put the problem statement at the head.
2. Invite teams to suggest candidate contributing factors.
3. Label each item as fact, hypothesis, or unknown.
4. Attach sources or evidence questions.
5. Prune unrelated or out-of-scope factors.
6. Convert important branches into testable causal claims.

### 9.3. Limitations

Fishbones easily bloat into lists of everything that could go wrong. They obscure ordering, mechanisms, and link strength. After brainstorming, select key branches and verify with evidence.

## 10. Causal Graph: Representing Multiple Branches and Links

A causal graph depicts factors as nodes and relationships as arrows. Nodes can be events, conditions, mechanisms, control gaps, or impacts.

### 10.1. Drawing Rules

- One node describes one concrete condition/event.
- Arrows indicate causal claims, not mere sequence.
- Attach evidence/sources to nodes and edges.
- Separate confirmed items from hypothesized ones.
- Include intermediate conditions where needed.
- Allow multiple nodes to converge on one outcome.
- Allow one node to influence multiple outcomes.
- Never cram multiple causal claims into one long node.

### 10.2. Causal Graph Example

Hypothetical scenario: Checkout timeouts when a dependency slows, retries surge, and connection pools exhaust.

```mermaid
flowchart TD
    A["Dependency latency increases"] --> B["Requests hold connections longer"]
    B --> C["Connection pool headroom decreases"]
    D["Client retry rate increases"] --> E["Concurrent request volume increases"]
    E --> C
    C --> F["Checkout requests time out"]
    F --> G["User journey completion falls"]
    H["No alert on end-to-end success"] --> I["Detection is delayed"]
    I --> J["Impact window becomes longer"]
    G --> J
```

This diagram is a training model for branching. In real incidents, every edge needs evidence—for instance proving latency held connections longer, retries raised concurrency, and missing alerts actually prolonged detection.

### 10.3. Distinguishing Causal Graphs from Timelines

A timeline may show:
1. Release deployed.
2. Dependency latency rose.
3. Timeouts increased.

That order does not prove the release caused dependency latency. A causal graph demands evidence of mechanism, change diffs, traces, or reproduction tests.

### 10.4. Recording Edge Confidence

Labels to use:
- Confirmed by direct evidence.
- Strongly supported by multiple sources.
- Plausible but not yet verified.
- Disproved.
- Unknown.

Never use colors or solid/dashed lines without an explicit legend.

## 11. Fault Tree: Analyzing Combinations Leading to a Top Event

A fault tree starts with a top event and decomposes necessary conditions for that top event to happen.

### 11.1. AND and OR Logic

- **OR gate:** any single child branch suffices for the parent condition to occur.
- **AND gate:** all child branches must occur together.

Semantics must be clear. Misusing AND/OR gates yields false conclusions about sufficiency.

### 11.2. Simple Example

Top event: Checkout cannot complete.

Hypothetical decomposition:
- Gateway cannot process requests **OR** downstream does not respond within timeout.
- Downstream non-response may come from dependency unavailable **OR** connection pool exhausted.
- Pool exhaustion may require requests holding connections long **AND** concurrency exceeding headroom.

```mermaid
flowchart TD
    T["Top event: Checkout cannot complete"]
    T --> O1["OR: gateway path fails"]
    T --> O2["OR: downstream response unavailable"]
    O2 --> A1["AND: connections held for long"]
    O2 --> A2["AND: concurrency exceeds available pool"]
    O2 --> O3["OR: dependency unavailable"]
```

This illustrates logic only. A rigorous fault tree requires formal event definitions, gates, dependencies, and assumptions. Never base real engineering decisions solely on a simplified sketch.

### 11.3. Fault Tree Limitations

- Requires clear logical assumptions.
- Struggles to model feedback loops or time-dependent dynamics.
- Events may not be independent.
- Probability data may be absent.
- Static models may miss operational behavior shifting over time.

Use it to clarify fault combinations; never fabricate probabilities without data.

## 12. Timelines and Sequence Diagrams: Knowing What Happened, Not Why

### 12.1. Timeline

Timelines order:
- Changes/deployments.
- Alerts.
- Customer reports.
- Mitigations.
- Recovery.
- Handoffs.

They reveal gaps, lags, and investigation points.

### 12.2. Sequence Diagrams

Sequence diagrams map requests/responses across clients, gateways, services, databases, queues, or partners. They expose timeouts, retries, dependencies, and ambiguous states.

### 12.3. Shared Limitations

Timelines and sequence diagrams primarily depict sequence. They do not automatically prove one event caused the next. Supplement them with:
- Trace/span evidence.
- Config/change history.
- Failure reproduction.
- Control behavior.
- Counterfactual reasoning.
- Evidence from multiple independent sources.

## 13. Barrier Analysis: Checking Control Layers

Barrier analysis asks how controls designed to prevent, detect, isolate, or recover behaved.

### 13.1. Barrier Layers

| Barrier Type | Purpose | Examples |
|---|---|---|
| Prevention | Prevent errors from occurring or reaching production | Validation, staged rollouts, schema compatibility checks. |
| Detection | Recognize abnormal conditions | End-to-end success alerts, saturation signals. |
| Containment | Limit blast radius | Rate limits, circuit breakers, isolation. |
| Mitigation | Reduce impact | Traffic shifts, feature degradation. |
| Recovery | Restore service/data | Failover, restore, reconciliation. |
| Learning | Reduce recurrence likelihood | Postmortem actions, exercises, runbook updates. |

### 13.2. Barrier Questions

- What was the barrier designed to do?
- Who owns it?
- Was it enabled and running?
- What evidence shows it succeeded or failed?
- Could it be bypassed or misconfigured?
- Did the barrier create unintended side effects?
- Was there a backup layer?
- How will effectiveness be tested post-improvement?

### 13.3. Do Not Declare a Barrier Failed Simply Because an Incident Happened

A control might work as designed yet lack scope to prevent every failure. For instance, a rate limiter reduced load yet did not completely prevent an outage. Evaluate against the barrier's design objective and expected outcome.

## 14. Verifying Causal Relationships

This is the crucial step: diagrams and 5 Whys chains are only models. Test each claim.

### 14.1. Types of Evidence

- **Temporal evidence:** timestamps showing ordering and lag.
- **Mechanistic evidence:** traces, logs, or code paths demonstrating mechanisms.
- **Configuration evidence:** config/change records proving active state.
- **Reproduction evidence:** safe-environment reproduction.
- **Comparative evidence:** before/after or unaffected/affected segment comparisons.
- **Operational testimony:** participants describing what they saw and did.
- **Business evidence:** transaction/audit records and customer impact.
- **Control evidence:** alerts, runbooks, approvals, guardrails, and execution history.

No single source always suffices. Combine appropriate sources.

### 14.2. Counterfactual Checks

Ask:
- If condition A had not occurred, would the incident still have happened?
- If control B had worked, would impact have been smaller?
- If retries had been bounded, would the pool still have exhausted?
- If alert C had fired on time, would duration have been shorter?

Counterfactuals test a factor's significance, yet answers remain hypothetical. State conditions and evidence; never treat "probably" as proof.

### 14.3. Checking Alternative Explanations

If your hypothesis says a deployment raised latency, check:
- Did dependency latency rise before the deployment?
- Did another region receive the same change without failing?
- Was there a traffic spike or vendor event at the same time?
- Did rollback move the metrics?
- Was another config change deployed concurrently?

A strong explanation considers both supporting and refuting evidence.

### 14.4. Reproduction and Experiments

If reproduction is needed:
- Prefer staging/test environments.
- Use sanitized or synthetic data.
- Enforce scope and rollback guards.
- Never arbitrarily replay production traffic containing PII/secrets.
- Never alter customer state.
- Obtain Security/Data owner approval where needed.
- Document reproduction limits.

Not every incident is reproducible. Inability to reproduce does not automatically disprove a causal hypothesis.

### 14.5. Causal Claim Checklist

For each arrow or answer:
- Which source backs it?
- Is there an explainable mechanism?
- Is there counter-evidence?
- Are there confounding factors?
- Is there an alternative explanation?
- Does the claim apply to the whole scope or one segment?
- What is the confidence?
- What follow-up tests/investigations are needed?

## 15. Cognitive Biases and Limits to Avoid

### 15.1. Hindsight Bias

Knowing the outcome makes earlier signals seem obvious.

Mitigation:
- Reconstruct dashboards/runbooks/alerts as they appeared then.
- Separate actually available info from post-incident knowledge.
- Never judge decisions using data the decision-maker lacked.

### 15.2. Confirmation Bias

Teams seek only evidence supporting the initial hypothesis.

Mitigation:
- Record competing hypotheses.
- Demand counter-evidence.
- Invite independent reviewers.
- Inspect unaffected segments.

### 15.3. Availability Bias

Recent or memorable incidents get blamed for every new incident.

Mitigation:
- Rely on evidence from the current incident.
- Never copy root causes from old postmortems unverified.
- Compare specific mechanisms.

### 15.4. Fundamental Attribution Error

Attributing behavior to personal traits while ignoring system conditions.

Mitigation:
- Examine workload, permissions, tooling, training, alerts, and runbooks.
- Ask participants what they saw then.
- Focus on options and constraints.

### 15.5. Outcome Bias

Judging decisions solely by final outcomes without inspecting info available at decision time.

Mitigation:
- Record decision context.
- Separate reasonable decisions with bad luck from uncontrolled decisions.
- Review processes and guardrails.

### 15.6. Single-Cause Bias

Assuming there must be one singular cause.

Mitigation:
- Open multiple branches.
- Separate triggers, mechanisms, contributing factors, and control gaps.
- Use causal diagrams.

### 15.7. Narrative Fallacy

Crafting a neat post-event story despite insufficient data.

Mitigation:
- Record unknowns.
- Retain counter-evidence.
- Never fill gaps with speculation.
- State limitations in the report.

### 15.8. Blame Bias

Focusing on the person who took the last action.

Mitigation:
- Analyze design, reviews, automation, permissions, and feedback.
- Ask why that action was possible.
- Inspect control layers.

## 16. Combining 5 Whys with Causal Diagrams

The methods complement one another:
- 5 Whys drills deep into a specific branch or mechanism.
- Causal graphs keep multiple branches in one picture.
- Fishbones aid brainstorming before making causal claims.
- Fault trees analyze combinations of conditions.
- Barrier analysis transitions smoothly to controls and remediation.

### 16.1. Combined Workflow

1. Write the problem statement.
2. Use a timeline to establish progression.
3. Use fishbone/brainstorming to generate candidate factors.
4. Pick important branches and run 5 Whys.
5. Convert verified answers into nodes.
6. Use a causal graph to depict branches and links.
7. Use barrier analysis to evaluate controls.
8. Record unknowns and competing hypotheses.
9. Select remediations tied to causal factors.
10. Conduct independent review before finalizing the report.

### 16.2. Do Not Force One Tool to Do Everything

A fishbone does not replace a timeline. A timeline does not replace a causal graph. A 5 Whys does not replace technical investigation. Pick the tool matching the question.

### 16.3. Example Combined Flow

```mermaid
flowchart TD
    A["Define observable problem"] --> B["Build evidence-backed timeline"]
    B --> C["Brainstorm candidate factors"]
    C --> D["Use 5 Whys on selected branches"]
    D --> E["Build causal graph"]
    E --> F["Check controls and barriers"]
    F --> G["Test causal claims and alternatives"]
    G --> H["Record confidence and unknowns"]
    H --> I["Map verified factors to actions"]
    I --> J["Review and publish appropriate findings"]
```

## 17. Facilitation: Running a Blameless Analysis Session

Analysis quality hinges on facilitation. Participants must feel able to discuss decisions, constraints, and information without fear of attack.

### 17.1. Preparation

- Evidence-backed problem statement.
- Timeline and source references.
- Appropriate participants: engineering, operations, product/business, Support, security/data if relevant.
- Moderator/facilitator.
- Scribe.
- Ground rules.
- Analytical questions.
- Appropriate data access permissions.

### 17.2. Ground Rules

- Focus on events and system conditions.
- Do not impute motives or personal traits.
- Do not turn interviews into disciplinary probes.
- Allow saying "I don't know."
- Separate facts from hypotheses.
- Record conflicting evidence.
- Do not share restricted details outside the approved audience.
- Improvements need owners, not punishments.

### 17.3. Useful Interview Questions

- What signal did you receive first?
- What did dashboards/runbooks show then?
- How did you understand the situation?
- Which options were available?
- What led you to choose that action?
- What did you expect to happen?
- Were there constraints or dependencies?
- When did you realize results differed from expectations?
- What tooling or information would help next time?
- Did anything in the process make stopping/escalating hard?

### 17.4. Never Use "5 Whys" as an Interrogation

Ask about the system, not repeatedly "why did you do that?". To understand an action, ask about context, goals, information, and limits at that moment.

### 17.5. Managing Disagreements

When two people offer different explanations:
- Record both hypotheses.
- Identify evidence that differentiates them.
- Assign an owner to check.
- Never vote to decide truth.
- If inconclusive, record as unknown with follow-up.

## 18. From Causal Factors to Effective Remediation

Analysis must produce actions changing mechanisms or controls, not telling humans to be careful.

### 18.1. Mapping Causal Factors to Controls

| Causal Factor / Control Gap | Candidate Actions | How to Verify |
|---|---|---|
| Retries amplified load | Backoff, jitter, retry budgets, circuit breakers | Load tests and retry telemetry. |
| Pool saturation undetected | Saturation and end-to-end success alerts | Alert exercises and incident simulations. |
| Rollout too wide | Canary/staged rollouts and auto-stop | Test rollout with safe failure injection. |
| Runbook lacked stop conditions | Add triggers, owners, and rollback steps | Tabletop exercises and on-call reviews. |
| Tenant impact unclear | Segmented telemetry | Check coverage and dashboards. |
| Transaction state unclear | Idempotency/reconciliation workflow | Test duplicate/unknown outcome scenarios. |
| Unclear handoffs | Named owners, backups, and ACKs | Shift-handoff exercises. |

### 18.2. Avoid Weak Actions

Weak actions:
- Remind people to be more careful.
- Raise awareness.
- Check more thoroughly.
- Improve monitoring.
- Update documentation.

They can be components, yet must specify:
- Who executes?
- What changes?
- By when?
- Acceptance criteria?
- Acceptance evidence?
- Who verifies?
- Is there a follow-up effectiveness check?

### 18.3. Distinguishing Corrective vs. Preventive

- **Corrective:** fixes the mechanism or control that contributed to the incident.
- **Preventive:** lowers likelihood or impact of similar failures.
- **Detective:** detects earlier.
- **Mitigative:** bounds blast radius.
- **Recovery:** restores services/data quickly and safely.

One action can span multiple categories.

### 18.4. Post-Implementation Action Evaluation

Do not just close tickets. Check:
- Does the control work?
- Did it create side effects?
- Did likelihood/impact drop?
- Were runbooks/monitoring updated?
- Do on-call responders understand and use it?
- Did exercises confirm capability?
- Are additional actions needed?

## 19. Complete Example: Checkout APAC Timeouts

**Simulated** scenario: A subset of Checkout Mobile APAC timed out for 32 minutes. Gateway logs show request timeouts; downstream dependency latency increased; connection pool saturation occurred; retry traffic surged. Some transactions ended in unknown states. Web Checkout fell outside the same scope per current evidence.

### 19.1. Problem Statement

"Between 09:10 and 09:42 UTC, a subset of Checkout Mobile APAC experienced elevated timeout rates. Trace/gateway evidence shows errors concentrated in the confirmation dependency call. Some transactions need reconciliation; Web Checkout did not show the same pattern in current checks."

### 19.2. 5 Whys for User Journey Timeouts

| Why | Hypothetical Answer | Evidence to Check |
|---|---|---|
| Why did Checkout Mobile time out? | Confirmation step received no response within timeout window. | Trace spans, gateway timeout logs. |
| Why were responses slow? | Downstream dependency latency increased. | Dependency metrics/traces. |
| Why did latency hold resources long? | Connections remained occupied waiting on downstream. | Pool telemetry, code path. |
| Why did the pool exhaust? | Concurrency and retries surged while connection headroom was low. | Retry metrics, pool config, traffic. |
| Why did impact spread? | Retry controls and pool saturation guardrails failed to bound load. | Retry config, alert coverage, load tests. |

This table represents training hypotheses. Only lines backed by evidence become conclusions.

### 19.3. Branching Out Instead of a Single Chain

Branch A: Dependency latency increased.
- Why was the dependency slow?
- Resource saturation, network issue, or vendor event?
- Evidence from dependency owner?

Branch B: Retries increased.
- Triggered by client or gateway?
- Backoff/jitter present?
- Idempotency present?
- Did retries surge after timeouts?

Branch C: Low pool headroom.
- Which workload was capacity sized for?
- Connection leaks or long holds?
- Alerts/limits present?

Branch D: Detection/response.
- Which alert fired first?
- Any user-journey alerts?
- Did runbooks guide unknown transactions?
- Was Support briefed promptly?

### 19.4. Illustrative Causal Graph

```mermaid
flowchart TD
    A["Downstream latency rises"] --> B["Request duration increases"]
    B --> C["Connections remain occupied"]
    D["Retry behavior increases concurrency"] --> C
    E["Limited pool headroom"] --> F["Pool saturation"]
    C --> F
    F --> G["Mobile Checkout timeout"]
    G --> H["Transaction outcome becomes uncertain"]
    I["Missing journey-level alert"] --> J["Detection delay"]
    J --> K["Impact window extends"]
```

Each edge requires evidence. Specifically verify whether retries actually drove concurrency up, whether pool headroom was the limiting factor, and whether alert gaps prolonged impact.

### 19.5. Candidate Remediations

- Review retry budgets, backoff, and idempotency.
- Add saturation guardrails and alerts.
- Expand synthetic coverage by client/region.
- Update runbooks for unknown transactions.
- Validate capacity models against burst traffic.
- Build reconciliation workflows and owners.
- Drill mitigation/rollback with target-region capacity.

### 19.6. What Cannot Yet Be Concluded

Without dependency evidence, do not declare vendor latency the final root cause. Until transaction reconciliation finishes, do not claim all transactions succeeded or failed. Record unknowns and investigation owners.

## 20. Second Example: Ineffective Mitigation Due to Interacting Factors

**Simulated** scenario: Team scaled up queue consumers to drain a backlog. Throughput rose, yet database saturation and API latency worsened.

### 20.1. Problem Statement

"After increasing consumer concurrency, the queue backlog drained slower than expected while database saturation climbed, degrading user-facing API latency."

### 20.2. Analysis Branches

- Higher consumer concurrency increased write load.
- Database connection pool had limited headroom.
- Batch sizes or query patterns drove lock/IO pressure.
- Queue retries reprocessed identical work items multiple times.
- No guardrail coupled queue draining to database health.
- Dashboards tracked queue throughput without end-to-end customer impact.

### 20.3. Causal Loop

```mermaid
flowchart TD
    A["Queue backlog increases"] --> B["Operators increase consumer concurrency"]
    B --> C["Database write pressure increases"]
    C --> D["Database latency rises"]
    D --> E["Consumer processing slows"]
    E --> A
    D --> F["User-facing API latency rises"]
    F --> G["Customer impact increases"]
```

This diagram illustrates a feedback loop: raising concurrency slows the database, which slows consumers further, perpetuating the backlog. In practice verify each link, including whether queries/locks were the primary bottleneck.

### 20.4. Lessons

- Do not optimize one local metric in isolation.
- Guardrails must cover dependencies and user journeys.
- A mitigation can trigger an adverse feedback loop.
- Reassessment must inspect the whole system, not just the queue.

## 21. Third Example: Analyzing an Alert That Missed an Incident

**Simulated** scenario: Customer reports arrived before alerts. The team assumed "monitoring is broken."

### 21.1. Applying 5 Whys

- Why did customers spot it before monitoring? Alerts did not fire beforehand.
- Why didn't alerts fire? CPU/5xx alerts did not cross thresholds.
- Why did user journeys still fail? Errors centered on business response codes / partial failures.
- Why were there no journey alerts? Monitoring was designed around infrastructure health.
- Why wasn't coverage updated? Ownership between product and service reliability was unclear.

Each answer requires checking alert definitions, telemetry, service SLOs, and ownership records.

### 21.2. Do Not Conclude Monitoring Was "Useless"

Monitoring may have tracked infrastructure health accurately while missing business outcomes. The accurate conclusion is that coverage omitted this failure mode.

### 21.3. Remediation

- Add synthetic/business-level checks.
- Assign owners for each critical journey.
- Check alert routing and on-call actionability.
- Drill alerts on partial failures.
- Measure time-to-detect in the next exercise.

## 22. Writing Postmortem Conclusions with Clear Limitations

Conclusions should synthesize:
- Problem statement.
- Confirmed causal factors.
- Branches with supporting evidence.
- Open hypotheses.
- Control gaps.
- Impact and recovery.
- Remediations and owners.
- Analysis scope/limitations.

### 22.1. Conclusion Template

```text
Current analysis confirms that <mechanism/factor> contributed to
<observed impact> within <service/region/time>.
Supporting evidence includes <sources/evidence>. <Factor A/B>
were identified as contributing conditions or amplifiers;
evidence is currently insufficient to conclude <open hypothesis>.
Improvement actions focus on <controls/actions>, with
owners and acceptance criteria recorded in the action register.
This conclusion applies to the described scope and will be updated
if further investigation yields new evidence.
```

### 22.2. Avoid Absolute Conclusions

Never write:
- "The sole root cause was..."
- "This incident can never recur."
- "No customers were affected" if scope is incomplete.
- "Due to human carelessness."
- "Monitoring completely failed" if it was one coverage gap.
- "Permanently fixed" before actions are verified.

### 22.3. When Multiple Confidence Levels Exist

Separate:
- Confirmed causal factors.
- Strongly supported contributing factors.
- Plausible hypotheses.
- Disproved hypotheses.
- Unknowns.

This shows readers which findings are solid and which remain open.

## 23. Analysis Session Worksheet Template

```yaml
postmortem_analysis:
  incident_id: "<incident-id>"
  problem_statement: "<observable impact, scope, time window>"
  analysis_scope:
    services:
      - "<service/component>"
    regions:
      - "<region>"
    user_journeys:
      - "<journey>"
  evidence_sources:
    - id: E1
      type: "trace"
      description: "<what it supports>"
      as_of: "<timestamp/timezone>"
      limitations: "<coverage or gaps>"
  hypotheses:
    - id: H1
      claim: "<causal hypothesis>"
      state: "SUPPORTED"
      evidence:
        - E1
      counter_evidence: []
      confidence: "MEDIUM"
      owner: "<reviewer>"
  why_chains:
    - id: W1
      question: "<why did the observed impact occur?>"
      branches:
        - question: "<why?>"
          answer: "<evidence-backed answer or unknown>"
          evidence:
            - E1
          confidence: "MEDIUM"
  causal_factors:
    - id: CF1
      description: "<verified condition>"
      type: "CONTRIBUTING_FACTOR"
      evidence:
        - E1
      scope: "<where/when>"
      limitation: "<what remains unknown>"
  control_gaps:
    - id: CG1
      control: "<intended control>"
      observed_behavior: "<what happened>"
      evidence:
        - E1
  actions:
    - id: ACT1
      linked_factor: CF1
      action: "<specific system change>"
      owner: "<role>"
      due_date: "<date>"
      acceptance_criteria: "<verifiable outcome>"
      status: "PLANNED"
```

This template is a learning worksheet, not a universal production schema. Never store PII, secrets, or raw restricted evidence in an unpermissioned worksheet.

## 24. Evidence Documentation and Traceability

Conclusions must be traceable to evidence without forcing readers to comb through all raw logs.

### 24.1. Evidence Register

| ID | Source | Question Supported | Time / Scope | Limitations |
|---|---|---|---|---|
| E1 | Gateway logs | Where did timeouts occur? | APAC, 09:10–09:42 UTC | Does not fully reflect client state. |
| E2 | Distributed traces | Which dependency spans slowed? | Sampled requests | Sampling can miss cases. |
| E3 | Pool metrics | When did pool saturate? | Instance group A | Does not cover all regions. |
| E4 | Retry metrics | How did retry volume shift? | Client version v5.x | Client telemetry incomplete. |
| E5 | Support tickets | What symptoms did users report? | Reported cases | Not representative of full population. |

### 24.2. Preserve Evidence per Policy

- Record source links/references; never copy secrets into reports.
- Respect retention and access rules.
- Protect PII and customer data.
- Never alter raw evidence.
- Note time zones and data freshness.
- Document limitations like sampling, missing telemetry, or clock skew.

### 24.3. Do Not Make Screenshots the Sole Source

Screenshots illustrate well yet often lack context, queries, filters, or timestamps. Save references to controlled dashboards/queries or evidence systems where policy permits.

## 25. Common Anti-Patterns

| Anti-Pattern | Limitation / Risk | Better Practice |
|---|---|---|
| Asking exactly five times then stopping | Question count does not prove causation | Stop on evidence/actionability, not count. |
| Single chain for the entire incident | Misses multiple branches | Split questions and use causal graphs. |
| "Because engineer was careless" | Stops at human action | Examine context, controls, tooling, and permissions. |
| Using timeline as causal proof | Sequence confused with causation | Verify mechanisms and alternative explanations. |
| Treating fishbone as conclusion | Brainstorm unverified | Attach evidence and test each branch. |
| Causal graph without a legend | Unclear facts vs. hypotheses | Label states, confidence, and evidence on nodes/edges. |
| Seeking only supporting evidence | Confirmation bias | Record counter-evidence and competing hypotheses. |
| Omitting unknowns | Creates false certainty | Record unknowns, owners, and follow-ups. |
| Fixing only symptoms | Causes/controls remain broken | Map actions to causal factors and barriers. |
| Focusing only on technical code | Ignores process/coordination/customer impact | Analyze detection, response, and recovery. |
| "Retrain" as the sole action | Leaves system conditions intact | Prioritize guardrails, automation, and verifiable controls. |
| Unowned actions | No accountability for execution | Owners, due dates, acceptance criteria. |
| Treating absence of evidence as evidence of absence | Missing logs misread as zero events | Document coverage and telemetry limits. |
| Ignoring success conditions | Focuses solely on failures | Identify recovery factors and controls that worked. |

## 26. Checklist for Using 5 Whys and Causal Diagrams

**Before the analysis session:**

- [ ] Problem statement describes symptoms, scope, time, and impact.
- [ ] Timeline and evidence register are ready.
- [ ] Facts, hypotheses, and unknowns are separated.
- [ ] Participants, facilitator, and scribe are assigned.
- [ ] Access/Privacy/Security boundaries are clear.
- [ ] Blameless ground rules are agreed upon.

**When using 5 Whys:**

- [ ] Questions are neutral and non-leading.
- [ ] Every answer has evidence or an unknown label.
- [ ] Not forced to stop at exactly five questions.
- [ ] Branches opened when multiple causal paths appear.
- [ ] Does not stop at human error.
- [ ] Counter-evidence and alternative explanations are included.
- [ ] Confidence and scope are recorded.

**When using diagrams:**

- [ ] Diagram type matches the question.
- [ ] Nodes and edges are clearly defined.
- [ ] Timelines are not treated as causal proof.
- [ ] Fishbones are treated as brainstorming.
- [ ] AND/OR gates have clear logic if using fault trees.
- [ ] Feedback loops and dependencies are depicted where needed.
- [ ] Legends, evidence, and uncertainty are explicit.

**Before locking conclusions:**

- [ ] Causal claims have been tested.
- [ ] Counterfactuals and alternative explanations examined.
- [ ] Biases and hindsight discussed.
- [ ] Remaining unknowns have owners.
- [ ] Remediations map to causal factors/control gaps.
- [ ] Actions have owners, due dates, and acceptance criteria.
- [ ] Conclusions do not outrun evidence.
- [ ] Restricted evidence is stored with proper permissions.

## 27. Practice Exercises and Guided Answers

### Exercise A — Problem Statement

Checkout saw elevated timeouts for 20 minutes. The team says "database overloaded due to new release."

**Task:** Rewrite the problem statement without causal conclusions.

*Guided answer:* State user journey, region/client, time window, symptom, and current evidence. Note database overload/release as hypotheses to test.

### Exercise B — Evidence-Based 5 Whys

Checkout timed out; traces show dependency latency rose; pool saturation occurred; retry volume climbed.

**Task:** Create at least four Why questions, with evidence to check and an alternate branch.

*Guided answer:* Each question must link a testable mechanism; separate retries, pool headroom, and dependency latency into branches. Never label any branch the root cause without evidence.

### Exercise C — Spotting Leading Questions

Facilitator asks: "Why didn't the engineer check config before deploying?"

**Task:** Rewrite into two neutral questions.

*Guided answer:* "Which config checks does the deployment process require?" and "What information/guardrails were available to the deployer at that moment?"

### Exercise D — Timeline Does Not Prove Causality

A deployment occurred 5 minutes before latency rose.

**Task:** Name three pieces of evidence to find before concluding the deploy caused errors.

*Guided answer:* Change diff/config, before/after trace/error signatures, comparison with instances/regions without the change, rollback/reproduction evidence, dependency telemetry.

### Exercise E — Overly Broad Fishbone

Team listed 25 factors on a fishbone without evidence.

**Task:** Turn it into next investigation steps.

*Guided answer:* Tag fact/hypothesis/unknown; select branches tied to impact; identify sources to verify; drop out-of-scope items; build causal claims with confidence.

### Exercise F — Fault Tree AND/OR

Top event is database saturation. Two conditions needed together: high connection occupancy and concurrency exceeding pool headroom. A dependency outage can saturate via a separate path.

**Task:** Sketch AND/OR logic.

*Guided answer:* Top event has OR between dependency outage path and pool exhaustion path; pool exhaustion path uses AND between high occupancy and concurrency exceeding headroom. Verify assumptions and alternative paths.

### Exercise G — Hindsight Bias

Post-incident, the team says "the red alert was obvious; on-call should have known." Yet the alert fired after impact started and dashboards lacked segment breakdowns then.

**Task:** Rewrite the analysis anchored in context at the time.

*Guided answer:* Record when the alert actually fired, what dashboards displayed, coverage/latency, and what permissions on-call held. Assess detection design instead of second-guessing awareness.

### Exercise H — Causal Graph and Remediation

A queue backlog was handled by raising consumer concurrency; database saturation rose; API latency worsened.

**Task:** Build a graph, identify two causal claims to test, and propose two actions.

*Guided answer:* Graph captures concurrency → DB load → latency → consumer slowdown/backlog; check query/connection/lock evidence and retry behavior. Actions can include concurrency guardrails and end-to-end dependency alerts with acceptance criteria.

### Exercise I — Blameless Postmortem Simulation

Divide into Facilitator, Scribe, Service Owner, SRE, Database Owner, Product/Business Owner, Support, and Security/Data Reviewer. Facilitator delivers turns:

1. Checkout Mobile APAC timeouts.
2. A deployment occurred before the incident.
3. Dependency latency rose.
4. Retry volume surged after timeouts.
5. Connection pool saturation occurred.
6. Alerts tracked infrastructure health only, not journeys.
7. Traffic-shift mitigation cut gateway errors yet didn't restore Mobile.
8. Queue backlog grew and transaction outcomes became unclear.
9. Two teams proposed differing hypotheses.
10. New evidence disproved an initial hypothesis.
11. One action item only said "train engineers."
12. Participants worried about being blamed for incident decisions.

Team must:
- Write a problem statement.
- Reconstruct a timeline.
- Run 5 Whys with evidence and branches.
- Build a causal graph or barrier analysis.
- Record hypotheses, counter-evidence, and unknowns.
- Check for biases.
- Turn causal factors into verifiable actions.
- Write a bounded postmortem conclusion.

**Evaluation criteria:** Do not infer causality from chronology; do not force one root cause; every causal claim has evidence or a hypothesis tag; participants are heard in a blameless space; actions modify controls/systems with owners and criteria.

## 28. Review Questions

1. What does 5 Whys aim to support in post-incident analysis?
2. Why do five questions alone not prove root cause?
3. What components does a good problem statement need?
4. How do symptom, trigger, mechanism, contributing factor, and control gap differ?
5. How do fact, inference, hypothesis, assumption, and unknown differ?
6. When should a 5 Whys chain split into multiple branches?
7. What are the primary limitations of 5 Whys?
8. Why is stopping at "human error" usually insufficient?
9. How do fishbones differ from causal graphs and fault trees?
10. Why does a timeline not prove causation?
11. What do AND gates and OR gates represent in fault trees?
12. What does barrier analysis help uncover?
13. How do you verify a causal edge?
14. What are the limits of counterfactual reasoning?
15. How do confirmation bias and hindsight bias distort analysis?
16. Why must you seek evidence refuting a hypothesis?
17. How do you analyze feedback loops in distributed systems?
18. Why must confidence and scope be recorded?
19. Which ground rules support blameless facilitation?
20. How do you map a causal factor to verifiable remediation?
21. How does Done differ from Verified in action tracking?
22. When should multiple methods be combined?
23. How do you protect evidence and sensitive data in postmortems?
24. How should a good conclusion present unknowns and limitations?

**Expected outcome:** Learners can **use 5 Whys or causal diagrams with awareness of limitations** by properly defining problems, gathering evidence, branching when needed, verifying causal claims, and explicitly stating uncertainty. Analysis avoids hindsight and blame, resists forcing a single cause, and turns causal factors and control gaps into remediations with owners, acceptance criteria, and verification evidence—producing real improvements in incident detection, coordination, mitigation, and recovery.
