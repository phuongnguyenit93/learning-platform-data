# Domain Decision Matrix

## 1. Role of the Matrix in Domain Discovery

When building a Domain-Specific Language (DSL), the development team often has to make many decisions right from the domain discovery stage: which group of tasks to focus on, which concepts belong in the language scope, which requirements to support first, and which cases should be left to the host language or other tools. These decisions directly affect the size of the DSL, how users learn and use it, as well as implementation and maintenance costs.

Domain discovery information usually comes from multiple sources: user interviews, process observation, documentation, existing source code, configurations, sample inputs, and actual outcomes. Relying on only a few prominent opinions makes it easy for the team to prioritize the wrong problems, overlook constraints, or expand scope according to the designer's personal preferences.

A **domain decision matrix** is a way of organizing options and criteria into a table so the team can compare them transparently. The matrix helps answer questions such as:

- Among the candidate domains or task groups under consideration, which domain is most suitable to start building a DSL?
- Which capabilities need to be in scope for the first version of the DSL?
- How do two alternative ways of modeling the same concept differ?
- Which decisions have supporting evidence, and which ones still rely on assumptions?

There is no single matrix template that fits every project. This is a technique to support discussion and decision-making, not an algorithm that automatically identifies the right domain. The quality of the result depends on the questions asked, the criteria chosen, the evidence used as a basis, and how the team explains its evaluations.

## 2. What Components Does a Decision Matrix Include?

A basic matrix has the following components:

| Component | Meaning | Example in a DSL Project |
|---|---|---|
| Decision question | Specific matter requiring a choice | Should we start with the data processing domain or the deployment configuration domain? |
| Options | Alternatives being compared | Data processing; deployment configuration; general workflow automation |
| Criteria | Aspects used for evaluation | Usage frequency, rule stability, concept clarity, testability |
| Weights | Relative importance of each criterion | Stability has higher weight than ease of implementation |
| Scores | How well each option satisfies the criterion | Scored from 1 to 5 on an agreed scale |
| Evidence and assumptions | Basis or unconfirmed items behind the scores | 12 sample pipelines exist; operations team not yet interviewed |
| Outcome and rationale | Preferred option along with trade-offs | Choose data processing because it has recurring rules and can be validated early |

In the matrix, each row typically represents a criterion or a decision, and each column represents an option, depending on presentation goals. The notes section should preserve evidence and assumptions so readers understand where the scores came from.

### 2.1. Distinguishing Options, Criteria, and Evidence

These three concepts are easily confused:

- **Options** answer the question "what alternatives can we pursue?" Example: the DSL handles only tabular data transformations, or the DSL also supports execution flow orchestration.
- **Criteria** answer the question "on what basis do we compare?" Examples: task frequency, rule stability, ability to bound scope.
- **Evidence** answers the question "why do we believe the option satisfies the criterion at that level?" Examples: number of actual configurations, interview results, error statistics, or source code samples.

Do not use a remark like "option A is more modern" as a criterion if the team cannot explain what it means for the DSL's goals. Similarly, do not assign scores simply because a team member prefers that option.

## 3. Two Ways to Use a Matrix During Domain Discovery

In DSL design, a matrix is usually helpful at at least two levels. The first level helps select the domain or task group to focus on. The second level helps define the boundaries and contents of the DSL once the domain has been selected.

### 3.1. Comparing Candidate Domains or Task Groups

At the outset, the team may have multiple candidate domains. For example, an organization wants to standardize technical configurations and is considering:

- Batch data processing domain.
- Service configuration and deployment domain.
- General workflow automation domain.

The matrix helps compare how well each domain aligns with project goals. Useful criteria commonly include:

| Criterion | Question to Ask | Sign of Suitability for a DSL |
|---|---|---|
| Frequency and repetition | How often does the work occur? Do many cases share a pattern? | Many similar descriptions need standardization |
| Domain stability | Do concepts and rules change constantly? | Core concepts are stable enough to define and maintain |
| Vocabulary clarity | Do domain practitioners understand and use terms consistently? | Entities, operations, and relationships can be named consistently |
| Cost of current approach | What difficulties does using a general-purpose language or current config cause? | A DSL can reduce boilerplate, errors, or coordination cost |
| Checkability | Can errors be caught via rules, data types, or constraints? | Descriptions can be validated before execution |
| Domain boundaries | Can what is in scope and out of scope be clearly defined? | Scope is narrow enough to design and broad enough to deliver value |
| User accessibility | Can the team work with domain experts and obtain real examples? | Users, experts, and representative scenarios are available for verification |
| Integrability | Can the DSL connect to existing systems and data? | Inputs, outputs, and execution environment can be defined |
| Risk and impact | How severe are the consequences of mistakes in descriptions? | Appropriate constraints, checks, and controls can be put in place |

You do not need to put every criterion into the same matrix. Select factors that genuinely influence the decision. If a criterion fails to differentiate options or is irrelevant to the goal, it may be unnecessary.

### 3.2. Deciding DSL Scope and Capabilities

After choosing a domain, the team still has to decide which concepts and operations to support. For instance, a data processing DSL might start with steps to read sources, filter, group, aggregate, and write results. Proposed extensions such as arbitrary loops, calling external services, or executing user code can complicate the scope.

A matrix can be built to decide on each capability:

| Proposed Capability | Value to Users | Frequency | Complexity and Risk | Initial Decision |
|---|---|---|---|---|
| Read tabular data sources | High | High | Low | Include in initial scope |
| Filter records by condition | High | High | Medium | Include in initial scope |
| Group and aggregate data | High | High | Medium | Include in initial scope |
| Write output to file | High | High | Low | Include in initial scope |
| Call arbitrary network services | Unclear | Low in initial samples | High | Defer, needs more evidence and control design |
| Execute arbitrary code | Unclear | Rare | Very high | Leave out of initial scope |

This matrix clarifies why a capability is included, deferred, or excluded from the current scope. A "defer" decision does not mean the feature will never be supported; it indicates there is not yet enough benefit or evidence to accept the cost and risk.

## 4. Building a Weighted Matrix

When multiple criteria carry different levels of importance, the team can use a weighted scoring matrix. This approach is helpful for prioritizing options, provided the rating scale and calculation method are agreed upon before scoring.

### 4.1. Choosing a Rating Scale

A simple 1-to-5 rating scale can be defined as follows:

| Score | General Interpretation |
|---:|---|
| 1 | Very poor: barely meets the criterion or faces major obstacles |
| 2 | Poor: meets a small part, many unresolved issues remain |
| 3 | Average: meets criterion acceptably but with limitations |
| 4 | Good: meets most requirements, remaining limitations are manageable |
| 5 | Very good: clearly meets criterion with supporting evidence and few significant obstacles |

This is an illustrative scale. For each criterion, write concrete guidelines so different people do not interpret a 3 or a 5 differently. For example, the frequency criterion might be based on the number of actual pipelines in a time period; the stability criterion might be based on how often core rules changed in recent releases.

### 4.2. Assigning Weights to Criteria

Weights express the importance of a criterion relative to the question under consideration. They can be distributed as percentages summing to 100%. Weights are not option scores.

For example, when selecting a domain for the first DSL, the team might assign weights as follows:

| Criterion | Weight |
|---|---:|
| Frequency and repetition | 15% |
| Rule stability | 15% |
| Clarity of domain concepts | 15% |
| Cost of current representation | 15% |
| Checkability and automation | 15% |
| Ability to bound scope | 10% |
| Level of risk control | 5% |
| Access to users and real examples | 10% |
| **Total** | **100%** |

These weights are only an example. A DSL used in a safety-critical system may need a higher weight on risk control. A small-scope pilot project might care more about speed of hypothesis validation.

### 4.3. Calculating Weighted Scores

If each option is scored from 1 to 5, the total score can be normalized to a 100-point scale using the formula:

\[
S = \sum_{i=1}^{n} w_i \times \frac{r_i}{5}
\]

Where:

- \(S\) is the total weighted score of the option.
- \(n\) is the number of criteria.
- \(w_i\) is the weight of the \(i\)-th criterion, expressed as a percentage.
- \(r_i\) is the score of the option on the \(i\)-th criterion, from 1 to 5.

For example, an option scoring 4 on a criterion with a 15% weight receives \(15 \times 4/5 = 12\) points. Summing the contributions across all criteria yields the total score.

## 5. Complete Example: Choosing a Domain for the First DSL

Suppose an engineering team wants to build a DSL to standardize some internal tasks. After a preliminary survey, the team selects three options to compare:

- **A — Batch data processing:** read tabular data, filter, group, aggregate, and export results.
- **B — Service deployment configuration:** describe services, resources, config variables, dependencies, and desired state.
- **C — General workflow automation:** combine multiple work steps, conditions, integrations, and actions across different systems.

The team uses the criteria and weights from the previous section. After reviewing sample configs, current processes, and talking to users, the team assigns illustrative scores:

| Criterion | Weight | A: Data Processing | B: Service Deployment | C: General Workflows |
|---|---:|---:|---:|---:|
| Frequency and repetition | 15% | 5 | 4 | 5 |
| Rule stability | 15% | 4 | 4 | 2 |
| Concept clarity | 15% | 5 | 4 | 3 |
| Cost of current representation | 15% | 4 | 4 | 5 |
| Checkability and automation | 15% | 5 | 5 | 3 |
| Ability to bound scope | 10% | 4 | 3 | 1 |
| Level of risk control | 5% | 4 | 2 | 2 |
| Access to users and examples | 10% | 5 | 4 | 3 |
| **Total weighted score** | **100%** | **91** | **79** | **64** |

The score for option A is calculated as follows:

\[
\begin{aligned}
S_A ={}& 15\times\frac{5}{5} + 15\times\frac{4}{5} + 15\times\frac{5}{5} \\
&+ 15\times\frac{4}{5} + 15\times\frac{5}{5} + 10\times\frac{4}{5} \\
&+ 5\times\frac{4}{5} + 10\times\frac{5}{5} = 91
\end{aligned}
\]

Under the current assumptions and weights, option A is prioritized for the initial prototype. The reason is that the team identified a stable set of operations, many recurring cases, available users to supply examples, and the ability to validate many rules before execution.

The scores do not mean option B is not worth doing. Deployment configuration still scores high and can be the next candidate. Option C scored lower primarily because its scope is very broad, rules vary by integrated system, and it is difficult to bound a sufficiently clear set of expressions for a first version.

### 5.1. Recording the Basis for Scores

For the matrix to be reviewable, the team must record the basis for key scores. For example:

| Claim | Evidence Needed | Status in Example |
|---|---|---|
| Data processing tasks recur frequently | List of reports, schedules, number of pipelines | Several sample pipelines already exist |
| Data processing rules are relatively stable | Change history, requests, and config versions | Needs further confirmation with operations team |
| Field names and data types can be checked | Data source schemas and aggregation rules | Can be tested on sample datasets |
| Data processing scope has clear boundaries | List of required operations and exceptions | Initial scope defined |

If a score lacks evidence, note explicitly that it is an assumption or mark it as needing verification. Do not present scores as objective measurements when in reality they are preliminary team assessments.

## 6. Scope Decision Matrix: Which Capabilities Go into the DSL?

Choosing a domain does not mean putting every requirement in that domain into the DSL. The team must still decide which capabilities belong in the first version, which are deferred, and which are out of scope.

Criteria such as the following can be used:

- Necessity for core usage scenarios.
- Frequency of appearance in real data or workflows.
- Degree of sharing across user groups.
- Ability to express clearly via a DSL concept or construct.
- Ability to validate prior to execution.
- Implementation, maintenance, and user support cost.
- Execution risk or risk of user misinterpretation.
- Dependency on external systems.

For example, in a batch data processing DSL, the team can construct the following matrix:

| Capability | Frequency | Core Value | Checkability | Cost/Risk | Recommendation |
|---|---|---|---|---|---|
| Declare data sources | High | High | High | Low | Include |
| Filter by conditional expression | High | High | High | Medium | Include |
| Group and aggregate | High | High | High | Medium | Include |
| Sort and limit results | Medium | Medium | High | Low | Consider per use case |
| Call external API in a step | Low | Unclear | Medium | High | Defer for further discovery |
| Execute arbitrary code snippets from config | Low | Low in current scope | Low | Very high | Leave out of initial scope |

The result should be documented as a reasoned decision. For example: "Version 1 supports tabular data sources, filtering, grouping, aggregation, and file export because this sequence of operations appears in most surveyed workflows. Network calls and arbitrary code execution are deferred due to unclear need and the requirement for separate control mechanisms."

## 7. Matrix for Choosing Between Design Alternatives

A matrix can also be used after requirements are identified, when the team needs to choose among multiple ways of expressing a concept. For instance, a filter condition could be represented by operator expressions, function calls, or declarative structures.

| Option | Illustrative Example | Readability for Domain Users | Ease of Parsing | Extensibility | Considerations |
|---|---|---|---|---|---|
| Operator expression | `amount >= 100` | High for simple expressions | Requires precedence and operand type rules | Good if grammar is cleanly designed | Complex expressions may need parentheses |
| Function call | `greaterOrEqual(amount, 100)` | Can be clear but verbose | Usually simpler | Easy to add new functions | Easily becomes verbose and API-heavy |
| Declarative structure | `field: amount, operator: ">=", value: 100` | Fits structured configs | Can reuse data-format parsers | Flexible for config-generating tools | Verbose and awkward for nested expressions |

The evaluation must be grounded in actual users and context. If the DSL is mainly hand-written by data specialists, expressions may be convenient. If configurations are generated and exchanged across multiple tools, a declarative structure may fit better. Do not pick a syntax solely because it is easiest for the development team to implement.

## 8. Process for Building and Using a Matrix

A practical process can be carried out in the following steps:

1. **State the decision question.** Write a clear question, such as "Which domain is suitable for the first DSL prototype?" or "Which capabilities are needed in the first version?"
2. **List realistic options.** Base them on collected situations and data. Avoid overly vague options or intentionally handicapping one alternative.
3. **Select relevant criteria.** Each criterion should help differentiate options or reflect an important goal. Define criteria so everyone shares the same understanding.
4. **Identify mandatory constraints.** Some conditions are disqualifying thresholds that cannot be offset by high scores on other criteria. For example, if there is no way to enforce minimal execution permissions, an option may be disqualified despite a high total score.
5. **Assign weights if needed.** Discuss relative importance and check that weights sum properly. Weights are unnecessary when a qualitative comparison suffices.
6. **Evaluate each option.** Use the same scale, recording reasons and evidence sources. Multiple people can score independently before reconciling.
7. **Compute scores and review trade-offs.** Examine total scores, per-criterion scores, constraints, and unresolved risks.
8. **Run sensitivity checks.** Adjust weights or scores on uncertain criteria to see whether the outcome flips.
9. **Verify with domain users.** Present results alongside real examples and ask whether assumptions and priorities reflect the actual work.
10. **Record the decision and review triggers.** Save the chosen option, rationale, participants, evidence, open issues, and the time or event requiring re-evaluation.

Not every decision requires a weighted matrix. For small, low-risk choices, a qualitative comparison table may suffice. Choose a level of formality proportional to the impact and cost of the decision.

## 9. Sensitivity Analysis and Handling Uncertainty

Total scores can create an illusion of greater precision than actually exists. If slightly changing a weight flips the ranking, the decision depends heavily on subjective judgment. In that case, gather more evidence or run a small experiment before locking down scope.

Useful checks include:

- **Vary weights:** increase or decrease weights of major criteria to see whether the top-ranked option changes.
- **Vary uncertain scores:** if an option's score is based only on guesswork, recalculate with lower and higher values.
- **Inspect individual criteria:** an option with a high total score but very weak performance on a mandatory criterion may be unsuitable.
- **Record confidence levels:** mark scores backed by direct evidence, indirect evidence, or pure assumption.
- **Separate facts from opinions:** pipeline counts, error rates, and change histories are facts; remarks like "hard to use" should be tied to specific users, situations, and observations.

If options score closely, do not force a winner by arbitrarily tweaking weights. Identify missing information, build a small prototype, or collect more examples to resolve the most significant uncertainty.

## 10. Recording Decisions for Traceability

A matrix is only useful long-term when others can understand how the team reached the outcome. A decision record should contain:

| Field | Content to Store |
|---|---|
| Decision ID and title | Unique ID and short title |
| Question | Question to be answered |
| Context | DSL goals and situation leading to the decision |
| Options | Alternatives considered |
| Criteria and weights | Definitions, rating scale, and relative importance |
| Evidence | Examples, data, interviews, and related sources |
| Outcome | Chosen option and scores, if applicable |
| Rationale and trade-offs | Benefits, limitations, and accepted risks |
| Participants | Evidence providers and decision-makers |
| Open assumptions | Items not yet verified |
| Review conditions | Events, changes, or milestones triggering re-evaluation |

Example short decision record:

```text
DEC-DSL-001: Choose domain for DSL prototype

Question:
  Which domain should the first prototype be built for?

Selected option:
  Batch data processing

Rationale:
  - Many workflows share read, filter, group, and aggregate steps.
  - Tabular data concepts are already familiar to users.
  - Field names and data types can be validated before execution.

Trade-offs:
  - General workflow orchestration is not yet supported.
  - Network service calls and arbitrary code execution are not yet supported.

Assumptions to verify:
  - Core processing rules are stable across teams.

Review conditions:
  - New user groups or new data source types emerge that change scope.
```

## 11. Common Mistakes

### 11.1. Choosing Criteria to Favor a Preferred Option

If the team already prefers an option beforehand, they may unconsciously invent criteria favoring that option. State the question and criteria before scoring, and invite domain-knowledgeable stakeholders to review their fairness.

### 11.2. Using Too Many or Overlapping Criteria

A matrix with dozens of near-identical criteria increases effort without improving decision quality. For example, "easy to learn", "easy to understand", and "easy to use" may measure the same characteristic. Merge them or define clear boundaries.

### 11.3. Scoring Without a Defined Scale

Without explaining what 1 and 5 mean, results easily reflect personal impressions. Each criterion should have a description or observable indicators.

### 11.4. Treating the Total Score as the Final Answer

Scores cannot make decisions on the team's behalf. A mandatory constraint, severe risk, or lack of users for verification can outweigh a difference of a few total points.

### 11.5. Ignoring Assumptions and Confidence Levels

A score backed by real data does not carry the same confidence as one estimated in a meeting. Record the source, timestamp, and certainty level of each assessment.

### 11.6. Failing to Revisit Decisions

A domain can shift as processes, technology, regulations, or user needs change. A matrix should be revisited when substantial new evidence arrives; do not keep a choice just because it once scored high.

## 12. Reusable Matrix Template

The template below can be copied to kick off an evaluation session. Cells for scores and weights should be defined by the team according to project context.

| Decision Question | Entry |
|---|---|
| Decision to make | [Describe the question] |
| Related DSL goal | [Goals and target users] |
| Options A / B / C | [Describe each option] |
| Rating scale | [Example: 1 to 5, with definitions] |
| Mandatory constraints | [Disqualifying conditions or minimum requirements] |
| Evidence sources | [Interviews, processes, data, source code, documentation] |

| Criterion | Definition | Weight | A | B | C | Evidence / Notes |
|---|---|---:|---:|---:|---:|---|
| [Criterion 1] | [How to evaluate] | [%] | [1–5] | [1–5] | [1–5] | [Source and assumptions] |
| [Criterion 2] | [How to evaluate] | [%] | [1–5] | [1–5] | [1–5] | [Source and assumptions] |
| [Criterion 3] | [How to evaluate] | [%] | [1–5] | [1–5] | [1–5] | [Source and assumptions] |
| **Total** |  | **100%** | [Score] | [Score] | [Score] |  |

**Decision outcome:** [Chosen option or conclusion that evidence is insufficient]

**Rationale:** [Most influential criteria and supporting evidence]

**Trade-offs and risks:** [Accepted weaknesses or items needing mitigation]

**Items to verify:** [Missing data, users, or experiments]

**Review conditions:** [Events or changes that could invalidate the decision]

## 13. Self-Check Questions

1. What kinds of questions does a domain decision matrix help the team resolve during DSL discovery and design?
2. Distinguish option, criterion, and evidence. Why should you not score an option based solely on personal preference?
3. When should a weighted matrix be used? How do weights and evaluation scores differ in meaning?
4. Why can an option with a high total score still be eliminated for failing a mandatory constraint?
5. Using the batch data processing DSL example, name two pieces of evidence that could verify scores for stability and usage frequency.
6. If changing a weight flips the top-ranked option, what should the team do before finalizing the decision?
7. Build a small matrix to decide three capabilities to include in the first version of a DSL in a domain you care about. Specify criteria, evidence, outcome, and one review condition.
