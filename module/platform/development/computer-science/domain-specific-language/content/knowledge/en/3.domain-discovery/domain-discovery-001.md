# Interviewing Domain Experts

When building a Domain-Specific Language (DSL), the development team needs to deeply understand the work the language will describe. Existing documentation can show the official process, while source code and databases show how the system currently operates. However, many practical decisions, exceptions, and ways of understanding terminology exist only in the experience of the people who directly perform that work.

**Interviewing domain experts** is a deliberate discovery method for gathering this knowledge. The interviewer learns how the work takes place, what concepts are used, what decisions must be made, the conditions and limits governing those decisions, as well as unusual cases. The result serves as input for defining the domain scope, building the conceptual model, and deciding what the DSL needs to express.

## 1. Objectives of the Interview

In a DSL project, an interview is not merely for collecting a list of feature requests. The goal is to understand the structure of the domain and the language that people in the domain use to think, communicate, and carry out their work.

The interviewer needs to clarify the following groups of information:

- **Work goals and scope:** what outcomes users want to achieve, where the work starts and ends, and which parts belong within the scope of the system.
- **Concepts and terminology:** the important objects, roles, states, events, and quantities; what each term means precisely.
- **Workflows:** the steps typically performed, their order, transition conditions, the person responsible, and the information produced at each step.
- **Rules and decisions:** which conditions lead to which actions, which rules take precedence, who has decision-making authority, and why.
- **Exceptions and edge cases:** what happens when data is missing, information conflicts, deadlines are missed, or two rules apply simultaneously.
- **Constraints:** legal, policy, safety, performance, access permission, data format limits, or audit requirements.
- **Volatility:** which parts are stable, which parts change frequently, who is allowed to make changes, and what the approval process is.

This information helps the team distinguish what constitutes a core domain concept, what is a changeable policy, and what is merely an implementation detail of a system currently in use.

## 2. Choosing the Right People to Interview

The person with the highest title is not always the one who understands every situation. An expert may grasp overall policy while rarely performing day-to-day operations; someone directly processing records may know exceptions very well without having the authority to explain the rationale behind a policy.

Before inviting participants, make a list of the perspectives needed:

| Participant Group | Knowledge Typically Provided |
|---|---|
| Day-to-day practitioners | Actual sequence, operations, input data, common errors, and how exceptions are handled |
| Business experts or decision-makers | Goals, policies, decision criteria, and exemption cases |
| Process managers | Roles, responsibilities, handoff points, approvals, and operational metrics |
| Compliance, legal, or safety experts | Mandatory obligations, limits, audit trails, and consequences of violations |
| Support or system operations staff | Incidents, non-standard data, rare situations, and recovery procedures |
| Downstream consumers of outcomes | Output format, acceptance criteria, and issues arising during handoff |

Selecting participants depends on the DSL scope. For a DSL describing approval rules, you need to understand the requester, the approver, and the control department. For a data-query DSL, you may need report authors, data owners, and data warehouse operators.

When there are multiple user groups, interview representatives from each group. Do not merge different viewpoints into an averaged answer. Differences between groups may represent authorization rules, regional variations, or the very conflicts that need to be resolved.

## 3. Preparing Before the Interview

### 3.1. Defining Research Questions

Before the meeting, the team should briefly write down what they need to understand. For example:

- How is a request created, reviewed, and approved?
- What conditions cause a request to be rejected or require additional information?
- Which roles have permission to perform which actions?
- Is a rule applied based on the request creation date, processing date, or effective date?
- When two rules both match, which rule has priority?

Research questions keep the discussion focused. They are not a rigid script forcing experts to answer in a single fixed order.

### 3.2. Reviewing Background Materials

If permitted, read forms, operating manuals, procedures, reports, glossaries, diagrams, sample data, or anonymized examples beforehand. Background materials help interviewers understand keywords and ask more specific questions.

However, official documentation may differ from actual practice. Treat it as an initial hypothesis to verify, not the final truth. If documentation says a step must always be approved, yet an expert mentions cases that pass automatically, investigate the conditions and authority for those cases.

### 3.3. Preparing Note-Taking Methods

You can use a note-taking template with fields: topic, question, answer, concrete example, new term, inferred rule, exception, verification source, and open points to clarify. If you want to record audio or video, notify participants in advance and ask for consent according to organizational policy.

Do not record only the interviewer's conclusions. Save both the examples and the context leading to the conclusion, because a statement like "this request is approved" does not tell you who approved it, under what criteria, or what the prior state was.

## 4. Structuring an Effective Interview

A semi-structured interview is usually more flexible than a closed questionnaire. The interviewer prepares main topics but can probe deeper when important terms, decisions, or exceptions emerge.

### Step 1: Introduce Purpose and Scope

Briefly explain which domain the project is exploring, how the information will be used, who will review the results, and the expected duration. Make clear that the goal is to understand the work, not to evaluate individual performance or test for right or wrong answers.

### Step 2: Let Experts Describe the Work in Their Own Way

Start with an open-ended question, such as: "Could you walk me through a recent typical case from start to finish?" Let the expert choose the starting point and use familiar wording. Note unfamiliar terms to ask about later.

### Step 3: Dive Deep into a Real Case

Pick a concrete situation and trace it step by step: who acts, what information is used, what is decided, where the result is stored, and what the next step is. Also ask about conditions that cause the workflow to branch elsewhere.

### Step 4: Explore Exceptions and Rules

Once the normal flow is understood, ask about cases that are rejected, missing data, overdue, needing revision, exempted, or requiring escalation. Find out the priority order if multiple conditions hold true at the same time.

### Step 5: Verify Understanding

Restate in your own words: "I understand that the request only transitions to the approved state after both condition A and condition B are true. Are there any other cases?" Ask the expert to correct you if the interpretation is inaccurate.

### Step 6: Close with Open Points

Summarize terms, rules, and unanswered questions. Identify who can provide further confirmation, what documents can be shared, and when the team should send back the notes for the expert to review.

## 5. Asking Questions to Uncover Domain Knowledge

Good questions typically ask for an account of something that happened or an explanation of the reason behind a decision. Overly broad questions like "What features should the system have?" easily lead to wish lists lacking context.

| Purpose | Prompting Question |
|---|---|
| Understand the workflow | "Could you describe the last time this task was performed?" |
| Identify start and end points | "What event triggers the workflow? When can it be considered complete?" |
| Find required data | "Before making a decision, what information do you need to look at?" |
| Clarify terminology | "What does 'valid' mean precisely here? Are there any invalid examples?" |
| Discover conditions | "What must be true for the next step to be carried out?" |
| Find exceptions | "When was the last time the process did not go as usual? How did you handle it?" |
| Understand precedence | "If both of these conditions are true at the same time, what happens?" |
| Identify authority | "Who is allowed to change this decision? Does someone else need to confirm it?" |
| Understand consequences | "If this step is skipped, what are the risks or consequences?" |
| Verify stability | "Does this rule change over time, by customer type, or by region?" |

### 5.1. Using Follow-up Questions

When an expert makes a statement, the interviewer can follow up with:

- "Could you give a concrete example?"
- "What makes this case different from the normal case?"
- "Who decides that?"
- "What information is used to reach that conclusion?"
- "What if this value is missing or undefined?"
- "Does this rule apply to every type of request?"
- "Do you recall any occasion when this rule did not apply?"

Follow-up questions help turn general answers into conditional, testable rules.

### 5.2. Avoiding Leading Questions

Leading questions embed an assumption or suggest an answer. For example, "So the manager always has to approve the final step, right?" may lead participants to agree even when exceptions exist in practice.

Instead, ask: "Who has the authority to approve the final step? In what situations does that authority change?" Neutral questions help uncover rules the interviewer did not previously know.

Avoid asking multiple issues in a single question, using technical jargon before experts use it, or forcing experts to choose between two options that may not cover reality. When an answer is vague, ask for examples instead of interpreting on your own.

## 6. Eliciting Processes, Rules, and Exceptions

For a DSL, these three kinds of information are especially important because they can become constructs, conditions, and actions in the language.

### 6.1. Tracing a Process End to End

Draw or record the steps in sequence and ask at each step:

- Which actor performs it?
- What inputs does the step receive and what outputs does it produce?
- What conditions allow this step to occur?
- Can the step be skipped, repeated, or retried?
- Do any steps happen in parallel?
- How does the object's state change?
- On failure, does the process stop, roll back, or hand off to someone else?

Do not record only a linear list of steps if reality involves branches, loops, parallel processing, or rollback mechanisms.

### 6.2. Turning Explanations into Explicit Rules

A rule can be recorded in the structure:

```text
When <condition>
then <action or outcome>
within scope <object and context>
unless <exception or higher-priority rule>.
```

Illustrative example in the internal procurement domain:

```text
When purchase order value exceeds the team's limit
then the request must be routed to the authorized manager.
```

This is only a business-level rule record, not complete DSL syntax. During the interview, keep asking: is the value calculated before or after tax, which date determines the active limit, what is the currency unit, which team determines the management level, and what happens when no delegate approver is available.

### 6.3. Finding Valuable Edge Cases

Experts usually describe the normal flow first. The interviewer should proactively ask about:

- Values equal to, below, or above a threshold.
- Data that is missing, malformed, duplicated, or arrives late.
- Two rules applying simultaneously or no rule applying at all.
- An action being requested repeatedly.
- An object changing state while a step is in progress.
- The performer's permissions changing mid-process.
- A decision needing to be amended or revoked after completion.

Edge cases often determine which comparison operators the DSL needs, how undefined values are represented, how conflicts are resolved, and how errors are reported.

## 7. Gathering Domain Language and Concepts

The language experts use is a vital source for designing the DSL vocabulary. However, do not import every word that appears in conversation verbatim into the language. Each term's meaning, scope, and relationships must be determined.

You can build a glossary table like this:

| Term | Expert Definition | Example | Easily Confused Term |
|---|---|---|---|
| Purchase request | A procurement proposal awaiting processing under internal procedures | A request to buy equipment | Purchase order already sent to a vendor |
| Approval limit | The maximum value a role is permitted to approve within a defined scope | Team lead's approval limit | Remaining department budget |
| Approval | A decision allowing a request to proceed to the next step | Manager approves the request | Acknowledgment of record receipt |

The table above is only an illustrative example. In a real domain, definitions must be confirmed by authorized personnel and cross-checked across teams.

For each concept, clarify:

- Is it an object, role, attribute, state, event, action, or quantity?
- Does it have its own identity or is it just a value?
- What attributes does it have and which ones are mandatory?
- What other concepts does it relate to? Is the relationship one-to-one, one-to-many, or many-to-many?
- Do synonyms genuinely share the same meaning?
- Does a term mean different things across departments or contexts?

When a word has multiple meanings, do not rush to pick just one. Record the context clearly and ask whether the DSL needs distinct names to prevent confusion.

## 8. From Interview Notes to Domain Model and DSL

Interviews produce only raw data. The development team must transform that data into models that can be discussed and validated.

### 8.1. Organizing Evidence

Each important statement should be linked to its source: provider, role, interview date, illustrative example, related documents, and confidence level. Clearly distinguish:

- **Observed facts:** what actually happened in a concrete case.
- **Expert-stated rules:** how they describe a condition or policy.
- **Development team interpretations:** hypotheses about meaning or technical representation.
- **Unresolved disagreements:** places where sources give differing answers or lack confirmation.

Making this distinction avoids turning team assumptions into expert-confirmed requirements.

### 8.2. Creating a Conceptual Model

From the interviews, the team can identify:

- Domain concepts and attributes.
- Relationships between concepts.
- Roles and permissions.
- States and events that trigger state transitions.
- Conditions, actions, limits, and exceptions.

These can be represented with a glossary, relationship diagrams, state diagrams, process diagrams, or decision tables. Choose the representation that fits the kind of knowledge to clarify.

### 8.3. Identifying DSL Candidates

Not every collected detail needs to become syntax. Consider:

- Which concepts are used repeatedly and have stable meanings?
- Which rules do users need to read, write, or modify?
- Which conditions and actions can be expressed with a consistent construct?
- What data serves as input to expressions and what outputs need to be produced?
- Which parts should be static configuration and which parts need to be expressed as expressions?
- Which operations must be prohibited or restricted?

For example, if experts frequently describe decisions in condition-and-action form, the DSL might need a `WHEN ... THEN ...` construct. If the work mainly involves describing relationships between resources, a declarative model may fit better. This is a design hypothesis to test with users, not an automatic conclusion from a single interview.

## 9. Example Interview Excerpt and Analysis

Suppose the team is studying a purchase request approval workflow. A hypothetical excerpt:

**Interviewer:** Could you tell me about a recent purchase request that was approved?

**Expert:** An employee creates a request and enters the line items. The team lead reviews it first. If the total value exceeds the team lead's limit, it is escalated to the department director. If a quotation is missing, it is returned for completion.

**Interviewer:** How is the total value calculated? Does it include tax and shipping fees?

**Expert:** Under the current procedure, the total value used to compare against the limit already includes tax and shipping fees.

**Interviewer:** What if the value is exactly equal to the limit?

**Expert:** The team lead can still approve it. It is only escalated when it exceeds the limit.

**Interviewer:** If the team lead is absent, who handles it?

**Expert:** A designated delegate can approve while the delegation period is active.

From this exchange, the team can record the following information:

| Information Type | Captured Content | Follow-up Questions to Confirm |
|---|---|---|
| Roles | Employee, team lead, department director, delegate | Who grants and revokes delegation authority? |
| Process | Create request → team lead review → possible escalation | Which states are persisted at each step? |
| Rule | Escalate only when total value exceeds the limit | At what point in time is the limit determined? |
| Data | Total value includes tax and shipping fees | How are foreign currencies and rounding handled? |
| Exceptions | Missing quotation is returned; delegate may approve | Are any request types exempt from quotations? |

A conceptual-level rule representation might look like:

```text
WHEN request.total_with_tax_and_shipping > approver.limit
THEN route_to(department_director)

WHEN request.quotation_is_missing
THEN return_for_completion
```

This pseudocode is not a complete DSL. It shows how interview findings can suggest condition-and-action structures. Before incorporating them into the DSL, the team must further verify the meaning of "total value", approver selection rules, delegation handling, and other exception cases.

## 10. Validating Results with Experts

Never treat a single interview as the final confirmation of the domain model. After synthesizing the findings, send back a brief summary or hold a walkthrough session for experts to review.

You can present a workflow, decision table, or DSL example and ask:

- Does this model accurately reflect how the work takes place?
- Are any steps, roles, or conditions missing?
- Are the terms used with their exact intended meanings?
- What cases would cause this rule to produce the wrong result?
- Could two teams interpret this expression in two different ways?
- Who has the authority to decide when experts disagree?

In particular, use real examples and edge cases for validation. A model may match typical cases yet still fail when data is missing or delegation is involved.

When experts revise the model, record what changed and why. If two experts disagree, record both viewpoints, their applicable scope, and who has authority over the policy. Do not resolve disagreements on your own by picking the answer that is easiest to implement.

## 11. Common Interviewing Mistakes

| Mistake | Consequence | How to Improve |
|---|---|---|
| Interviewing only managers | Missing operational details and real-world exceptions | Include frontline practitioners and downstream consumers |
| Asking immediately about software features | Getting a list of solutions instead of understanding the problem | Ask about work, decisions, and pain points first |
| Asking only about the ideal process | Missing how the system is actually used in practice | Ask for a walkthrough of a recent case, including failures |
| Accepting vague terminology | Different teams interpret the same word differently | Ask for definitions, examples, and counterexamples |
| Ignoring exceptions | The DSL cannot express critical situations | Ask about thresholds, missing data, conflicts, and substitution authority |
| Leading the answers | Experts may agree with incorrect assumptions | Use neutral and open-ended questions |
| Recording inferences as facts | The domain model contains unverified assumptions | Attach source and confirmation status to every statement |
| Treating one person as representative of everyone | Missing differences across roles or units | Cross-check multiple viewpoints and clarify scope of application |
| Not sending results back for confirmation | Discrepancies are discovered only after the DSL is implemented | Hold walkthroughs using real examples and edge cases |

## 12. Ethics, Privacy, and Information Quality

Experts may share customer data, business information, or sensitive cases. Collect only data necessary for the research goals; prefer anonymized examples; store notes according to organizational policy; restrict access; and do not put real data into DSL examples or training materials without authorization.

Explain how notes and recordings will be used, ask permission before recording, and give participants the opportunity to correct misquoted or misinterpreted statements. Do not include personal names in broadly shared documents when identity is unnecessary for understanding the rules.

Information quality also requires scrutiny. An expert may misremember a rare case, describe the process as prescribed rather than as practiced, or use terms differently from another team. Cross-check accounts against documentation, authorized data, process observation, and follow-up interviews. Every important conclusion should have clear evidence and a defined scope of application.

## 13. Deliverables After Interviewing Activities

The output is not just audio recordings or lengthy transcripts. A useful deliverable set for domain discovery and DSL design typically includes:

1. **Stakeholder map:** roles, responsibilities, perspectives, and verification authorities.
2. **Glossary:** concept names, definitions, examples, synonyms, and easily confused terms.
3. **Process descriptions:** steps, branches, events, states, handoff points, and actors.
4. **Rule catalog:** conditions, actions, scope, precedence, exceptions, and confirmation sources.
5. **Constraint list:** permissions, limits, regulatory, data, and operational requirements.
6. **Scenario set:** typical examples, exceptions, and edge cases to validate the model.
7. **Open questions:** unclear points, conflicts between sources, and who needs to make a decision.
8. **DSL candidates:** concepts, expressions, input data, and actions likely to require language support.

These deliverables help the team move from fragmented understanding to a discussable domain model. They also establish the foundation for designing the DSL's vocabulary, syntax, semantics, and test suite.

## 14. Conclusion

Interviewing domain experts helps the development team uncover how work actually happens, understand terminology accurately, find rules and exceptions, and recognize differences across roles. For reliable results, interviewers must prepare questions, select the right perspectives, elicit real examples, record evidence, and re-confirm interpretations.

In building a DSL, interviewing is part of an iterative cycle of discovery and validation. What experts say must be turned into explicit models, tested against real situations, and verified again. A DSL should express only concepts and rules that are sufficiently well understood, have a well-defined scope of application, and carry consistent semantics.
