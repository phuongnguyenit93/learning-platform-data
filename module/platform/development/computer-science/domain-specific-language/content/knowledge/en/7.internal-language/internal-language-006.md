# Close Reading of Domain Language

When designing a Domain-Specific Language (DSL), the development team needs to understand how a community in a field actually names objects, describes work, distinguishes states, and explains rules. These meanings are often stored in internal documents, conversations, request tickets, runbooks, decision logs, and shorthand expressions that team members implicitly understand.

**Close reading of domain language** is the deliberate, slow, systematic reading of a statement or document from the domain to recognize the exact words, sentence structures, nuances, context, and assumptions that create meaning. Readers do not merely ask "what is the text about?"—they also ask "why did the author choose this word?", "what does this term mean in this specific situation?", "which condition is implicitly assumed?", and "what does this phrasing reveal about how the community organizes work?".

In DSL architecture, close reading helps uncover the **internal language** of the domain community. The outcome is an evidence-based understanding of terminology, classifications, relationships, actions, rules, exceptions, and semantic boundaries. This forms the foundation for building a vocabulary and domain model before deciding which DSL structures can express them clearly.

## 1. What Is Close Reading?

Close reading is a method of interpreting a text by paying attention to specific details within the text itself and the relationships among those details. Rather than simply summarizing content, the reader examines how words are used, sentence structures, phrasing choices, repetition, contrasts, conditions, tone, and unstated information.

When applied to domain discovery, the text under study may be a business workflow, a technical ticket, a support chat transcript, an internal standard, or a configuration example. The reader must preserve the context of the statement, identifying who is speaking, to whom, in what situation, and for what purpose.

Close reading is not guessing the author's intent. Every significant interpretation must be grounded in textual evidence, situated in context, and confirmed when necessary. If the text lacks sufficient evidence, the right result is to record an open question rather than inventing a rule.

### 1.1. Reading to Understand Meaning vs. Reading for Domain Discovery

Reading an ordinary document usually aims at grasping the main points. Close reading in DSL design also seeks the conceptual structure hidden behind phrasing.

For example, consider an internal statement:

> Once QA is green, push the patch to production; if the health check turns red, roll back immediately.

A summary might merely state "deploy the patch and revert if health checks fail." Close reading also notices:

- Is "QA is green" a formally confirmed status or shorthand for test results?
- Does "push" mean automated deployment, requiring approval, or manual execution?
- Does "production" refer to the live environment as a whole or a specific cluster group?
- Which metrics, thresholds, and time windows define "health check turns red"?
- Does "immediately" mean instantaneously, within an operational SLA window, or during the current on-call shift?
- Who is authorized to execute a rollback and who confirms the system has recovered?

These questions show that the statement contains many concepts and rules not stated in full. Translating the sentence verbatim into DSL syntax without clarifying them could freeze a misunderstanding into the new language.

### 1.2. Why Is It Called "Close" Reading?

"Close" here indicates the degree of attention paid to textual evidence. The reader examines each word and phrase in relation to the full sentence, paragraph, document, situation, and user community. A single word in isolation does not carry complete domain meaning; usage and context determine specific meaning.

Close reading does not mean analyzing individual words in isolation. One must move back and forth between details and the whole: a word is understood through its containing sentence, the sentence through the workflow, and the workflow verified across multiple documents and real cases.

## 2. Role of Internal Language in DSLs

An **internal language** is the set of names, abbreviations, expressions, conventions, and phrasings that a domain community uses in its work. It may include formal terminology, professional jargon, internal codes, system status names, and shorthand expressions understood only by team members.

Internal language is not necessarily standardized in a dictionary. Some meanings emerge only in spoken exchanges or recurring situations. For instance, operations might say "bring it to green," developers might say "merge into the release branch," and support might say "reopen the case." These phrases may denote distinct actions even when appearing in the same product release process.

A DSL must accurately reflect concepts and distinctions that matter to its users. If the language ignores how the community distinguishes "request," "incident," and "change," users may be forced into unnatural phrasing or misunderstand the scope of a command.

### 2.1. Internal Language Has Multiple Layers

Within a domain, the following language layers can be identified:

- **Formal terminology:** Names defined in approved policies, standards, or official documents.
- **Professional jargon:** Familiar terms used among practitioners sharing a specialty.
- **Tool-specific names:** Field names, statuses, button labels, error codes, or tags inside software.
- **Abbreviations and codes:** Short forms such as `SLA`, `PR`, `P0`, `RC`, or process codes.
- **Shorthand phrases:** Phrases omitting context because insiders already know the rest.
- **Metaphors and slang:** Figurative expressions such as "freeze the release," "clean the backlog," or "hot-push."
- **Role-based expressions:** The same object may be called by different names by engineering, operations, and business teams.

These layers often coexist. Close reading must record them before selecting canonical names for the DSL.

### 2.2. Language Reflects How a Community Classifies the World

Words do not merely label preexisting objects; they also reveal how a community divides the world into categories. If a team consistently distinguishes a "release-blocking bug" from a "trackable bug," that distinction likely reflects an important decision rule.

Conversely, two groups may use the same word while classifying things differently. "Done" to engineering might mean code is merged; to operations, it might mean the change is deployed; to customers, it might mean the outcome is verified. Close reading helps uncover these conceptual boundaries.

### 2.3. Internal Language Evolves Over Time

Terminology can shift when an organization changes processes, tools, or structure. An old status name may still appear in tickets even after a new system replaced it. An abbreviation may take on a different meaning after a product expands.

Therefore, every finding should be anchored to its source and timestamp. Not every phrasing that ever appeared in documentation should be treated as current terminology.

## 3. Objects and Sources for Close Reading

Close reading applies to many kinds of artifacts. Each source type reveals a different facet of the domain.

| Source | What Can Be Discovered |
|---|---|
| Policies and standards | Formal definitions, obligations, conditions, and exceptions |
| Workflows and runbooks | Operation sequences, roles, handoff points, and states |
| Tickets and incident reports | Practical naming, edge cases, root causes, and priority levels |
| Internal conversations | Shorthand, tacit knowledge, disagreements, and explanations |
| Forms and checklists | Data fields, classifications, required conditions, and options |
| Existing configs and scripts | Technical vocabulary, repeated structures, and encoded conventions |
| Decision logs | Rationale for choosing an approach, rejected options, and assumptions |
| Training materials | How the organization intends newcomers to understand and use terms |

No single source automatically represents the entire domain. Policies show official rules but may omit practical exceptions. Tickets show real cases but may use nonstandard terms. Training materials reflect the taught model but may simplify details.

### 3.1. Selecting Passages Worth Analyzing

Prioritize passages that:

- Contain frequently used terms or terms that appear to carry specialized meaning.
- Describe decisions, conditions, exceptions, or state transitions.
- Exhibit differing interpretations.
- Use abbreviations or shorthand unclear to outsiders.
- Involve frequent operations or high-risk actions.
- Show a workflow spanning multiple roles or departments.
- Have previously caused errors, debates, or inconsistent handling.

Read the paragraphs before and after the selected sentence. A single sentence in isolation is often insufficient to resolve pronouns, condition scopes, or referenced objects.

### 3.2. Recording Source Context

For each excerpt, record at minimum:

- Source ID or name.
- Document type and version.
- Creation date or time of statement.
- Role of the writer or speaker if permitted to record.
- Related process or situation.
- Original target audience and communication purpose.
- Reliability status or formality level of the source.

This metadata helps distinguish a term from an approved document from an ad-hoc phrasing in chat.

## 4. Layers of Meaning to Watch For

Close reading should observe multiple layers of meaning simultaneously. A phrase may be an object name at the lexical layer, express an action at the business layer, and carry a degree of obligation at the rule layer.

### 4.1. Lexical Meaning in Context

Determine what a word or phrase refers to in the specific passage. Do not rely solely on general dictionary definitions.

For example, "đóng" (close/freeze) in the following statements does not share the same meaning:

- "Close the ticket after the reporter confirms."
- "Freeze the release branch."
- "Close the session when it times out."

In a DSL, these three meanings may require three separate concepts or operations: finalizing a ticket, blocking branch changes, and terminating a session.

### 4.2. Specialized Meaning and Community Usage

A term may be used by a community in a narrower or different sense than everyday usage. For example, "artifact" in a software build team may denote an output package produced by a pipeline; in another context, it could mean any product or document.

Record the community's definition, concrete examples, and non-examples. A good definition states both what counts as an instance and what does not.

### 4.3. Modality and Degree of Certainty

Words like "may," "usually," "should," "must," "only," "always," and "must not" express different levels of commitment.

Compare:

- "Tests should be run before merging." This may be a recommendation.
- "Tests must be run before merging." This is a mandatory requirement.
- "Merging is only allowed when tests pass." This is a gating condition on the action.
- "Usually merged after tests pass." This describes a habit, not necessarily a rule.

If all of these are normalized into a single phrase "test before merge," the DSL may turn a recommendation into a hard constraint or drop a mandatory condition.

### 4.4. Implications and Tacit Knowledge

Community members routinely omit things they consider obvious. The sentence "push the patch as per the standard process" may rely on a release procedure the writer does not restate.

Record omitted elements as questions: which standard process, who is authorized to trigger it, what approvals are needed, and what are the stop conditions? Do not convert an implication into an official rule without a confirming source.

### 4.5. Connotations and Evaluative Nuances

Words such as "clean," "red," "hot," "heavy," "stable," and "light" can be evaluative labels or internal terms. They may carry useful information yet lack explicit measurable criteria.

For example, a "clean build" might mean zero compile errors, zero warnings, passing all tests, or no critical defects. Concrete criteria must be established before turning the term into a machine state.

### 4.6. Role-Based Meaning

Speakers and listeners may not use identical terminology. An engineer may say "rollback," whereas a manager says "restore the previous version," and a support agent says "return the service to a stable state." These phrasings may refer to the same action from different viewpoints or genuinely different operations.

Record the user's role and situation. The DSL may need one canonical term, while UI guides or documentation can explain corresponding synonyms.

## 5. Reading Sentence Structure to Uncover Domain Rules

Domain semantics often reside in how parts of a sentence relate to one another. Extracting keywords alone misses conditions, actors, scope, and ordering.

### 5.1. Subject and Actor

Identify who or which component performs the action. Active voice usually names the actor explicitly; passive voice can obscure responsibility.

Examples:

- "The manager approves the change." The actor is explicitly the manager.
- "The change is approved." It is unclear who approves.
- "The system automatically closes the ticket." The actor is the system, and the action is automated.

If permissions are part of the domain, identify both the actor and role rather than recording only the verb.

### 5.2. Target Object and Scope of Impact

Determine which object an action affects—one object or a collection. For example, "lock the suspected account" differs from "lock all accounts belonging to the suspected group." Quantifiers and scope phrases can substantially alter semantics.

### 5.3. Conditions and Exceptions

Words like "if," "when," "only if," "unless," "except," "provided that," and "in the event of" often introduce or constrain a rule.

Break the sentence down into:

1. Action or outcome.
2. Triggering condition.
3. Necessary or sufficient condition.
4. Exception.
5. Precedence if multiple rules apply simultaneously.

For example, "deploy when all required tests pass, except emergency patches approved by the on-call lead" contains a general rule and an exception with its own conditions. The DSL must be able to represent that relationship.

### 5.4. Sequence and Temporal Relations

Words such as "before," "after," "concurrently," "within," "until," and "immediately" suggest temporal relations.

For example, "after merging, run the pipeline before releasing" describes an event order. Yet one must ask whether the pipeline must finish *successfully* before releasing or merely start running. The word "after" does not automatically imply "after succeeding."

### 5.5. Negation and Quantifiers

Words like "not," "not yet," "all," "each," "some," "at least one," and "none" can change a rule's scope.

Examples:

- "Do not deploy when there are failing tests."
- "Only deploy when there are no failing tests."

These two sentences look similar yet can differ if the system has tests that have not run or are in an unknown state. Clarify how incomplete data is handled.

### 5.6. Necessary vs. Sufficient Conditions

"A only if B" typically states that B is a necessary condition for A. "If B then A" typically states that B is a sufficient condition to infer A within the statement's scope. Do not treat these two structures as equivalent.

Examples:

- "Release is allowed only when QA passes" does not claim QA passing is sufficient to release; approval may still be needed.
- "If QA passes, release automatically" describes QA passing as a trigger sufficient for release, unless another rule intervenes.

When reading sentences with logical relationships, rewrite them into explicit conditions and test them with counterexamples.

## 6. Reading Distinctive Signals of Internal Language

Internal language often contains expressions absent from formal documentation. They can reveal work organization, system history, or shared team knowledge.

### 6.1. Abbreviations

An abbreviation can expand differently across teams. Do not expand based on general knowledge if context is insufficient.

For example, `RC` might stand for release candidate, request change, or an internal process code. Check its first occurrence, document titles, related data fields, and ask users if it remains unclear.

### 6.2. Codes and Identifiers

Codes like `P0`, `SEV1`, `R42`, or `ENV-PROD` may encode priority, severity, version, or environment. Distinguish the identifier code from the concept it represents.

If the DSL supports codes, define their value domain, validation rules, and mutability. Do not force users to memorize obscure code lists when clearer domain names can be offered.

### 6.3. Historical Names

A term may originate from an old tool or replaced workflow. Users continue using the old name out of habit. Record both the historical name and the current concept to avoid confusion during transitions.

### 6.4. Metaphors and Slang

Phrases like "freeze the branch," "clean the backlog," "hot-push," or "open a window" may be established metaphors in the community. Identify the concrete action or state the metaphor denotes.

Do not put slang into official DSL syntax merely because it is popular in a small group. It can be listed as a synonym in documentation while the DSL uses confirmed canonical terms.

### 6.5. Loanwords and Code-Mixing

In technical teams, a sentence may mix Vietnamese and English: "rebase branch rồi resolve conflict trước khi merge" ("rebase the branch then resolve conflicts before merging"). Determine whether these words carry specialized technical meanings or are simply convenient phrasing.

If the DSL supports English names, Vietnamese names, or both, maintain consistent conventions for keywords, identifiers, and documentation. Avoid letting a single concept accumulate uncontrolled spelling variants.

### 6.6. Nominalizations and Condensed Phrasing

Users often turn actions into nouns such as "approval," "deployment," "reconciliation," or "rollback." Nominalization can hide actors and sequence.

For instance, "awaiting approval" does not specify who approves, what is approved, or the condition for moving to the next step. Close reading must recover the action structure from such noun phrases.

## 7. A Process for Close Reading a Domain Document

A practical process can be split into multiple reading passes. Each pass focuses on one set of questions to avoid missing details.

### 7.1. First Pass: Grasp Situation and Purpose

Read the entire document without rushing to standardize terminology. Identify:

- What problem was this document created to solve?
- Who is the author and who is the intended audience?
- Does the document describe a workflow, rules, an incident, or a decision?
- Which parts are mandatory instructions, and which are examples or explanations?
- What version and timeframe does the document belong to?

Write a short description of the context so later passes do not detach sentences from their original purpose.

### 7.2. Second Pass: Mark Terms and Variants

Mark nouns, noun phrases, abbreviations, codes, and repeated phrases. Record the exact original wording without immediately normalizing to a canonical name.

For each item, note where it occurs and the containing sentence. If a word appears multiple times with different nuances, keep the cases separate for comparison.

### 7.3. Third Pass: Mark Actions and Relationships

Find verbs, verb phrases, and relational words. Identify actor, target object, pre-state, post-state, and outcome.

For example, "the engineer moves the ticket to awaiting verification" contains actor `engineer`, action `transition state`, target `ticket`, and destination state `awaiting verification`.

### 7.4. Fourth Pass: Identify Rules, Conditions, and Exceptions

Mark words indicating obligation, permission, negation, condition, sequence, and deadline. Rewrite rules into an easily checkable structure while keeping the original statement alongside.

If a sentence lacks an actor or condition, log an open question. Do not fill in omitted parts yourself.

### 7.5. Fifth Pass: Find Ambiguities and Contradictions

Compare uses of the same term across sentences in the same document and across different sources. Record:

- Words with multiple meanings.
- Multiple words that might refer to the same concept.
- Two statements that appear to contradict each other.
- Undefined conditions or thresholds.
- Rules with unclear exceptions.
- Undefined states or actions.

Do not resolve contradictions by picking one statement without understanding why they differ. They may describe different process versions or different roles.

### 7.6. Sixth Pass: Interpret and Verify

Synthesize findings into hypotheses about concepts and rules. Review them with domain experts using concrete examples.

Ask participants whether the interpretation holds in normal cases, edge cases, and exceptions. If disagreements arise, record each interpretation, who proposed it, and the authoritative decision.

## 8. Text Annotation Techniques

Annotation turns individual reading into shareable, verifiable artifacts. You can use colors, tags, spreadsheets, or requirements-management tools, as long as conventions are consistent.

### 8.1. Suggested Tag Set

| Tag | Content Marked |
|---|---|
| TERM | Domain term or phrase |
| ENTITY | Tracked entity or object |
| VALUE | Value, unit, or value domain |
| ACTION | Action or operation |
| EVENT | Event that has occurred or will occur |
| STATE | State of an object or workflow |
| RELATION | Relationship between concepts |
| CONDITION | Condition or logical expression |
| RULE | Rule or constraint |
| EXCEPTION | Exception or exclusion condition |
| ROLE | Actor, role, or authorized subject |
| TIME | Timestamp, deadline, or order |
| AMBIGUOUS | Phrasing with multiple interpretations |
| ASSUMPTION | Unconfirmed assumption |
| QUESTION | Point to ask a domain expert |

A single phrase can receive multiple tags. For example, "only a manager is allowed to approve" contains role `manager`, action `approve`, and an authorization rule.

### 8.2. Preserve Original Text and Add Separate Interpretations

Do not edit an original sentence to make it "cleaner" and then treat the edited version as evidence. Keep the verbatim excerpt, then add interpretation, questions, and verification status.

Example annotation record:

| Field | Illustrative Content |
|---|---|
| Excerpt | "Once QA is green, push the patch to production." |
| Terms | QA is green; patch; production |
| Action | Push patch / deploy |
| Condition | QA is green |
| Working interpretation | Passing test results are a condition for deploying the patch |
| Unclear points | Which tests constitute "QA is green"? Who approves? |
| Source | Release Guide, Section 4.2 |
| Status | Needs expert confirmation |

### 8.3. Annotate by Phrase Rather Than Single Words Only

A phrase like "within two business days from receiving a complete application" carries a complete deadline meaning. Marking only "two days" loses the starting anchor and the condition "receiving a complete application."

Similarly, "must not deploy unless emergency approval is granted" must be kept as one unified logical structure rather than split into independent words.

### 8.4. Distinguish Evidence from Conclusions

Establish a convention to distinguish:

- **Quote:** Verbatim text from the source.
- **Observation:** Something directly visible in the text.
- **Interpretation:** Meaning inferred by the analyst from observations.
- **Hypothesis:** Tentative understanding awaiting verification.
- **Decision:** Understanding confirmed by an authoritative stakeholder.

This distinction lets later readers see what is evidence, what is inference, and what has been agreed upon.

## 9. Distinguishing Terms, Variants, and Concepts

An important part of close reading is determining relationships among names. Never assume identical words always share a meaning or different words always denote different concepts.

### 9.1. Domain Synonyms

Two phrases may be used interchangeably by a community in a given context. For example, "yêu cầu thay đổi" and "change request" may be two names for the same type of record.

To confirm synonymy, check whether they share the same attributes, lifecycle, owner, and processing rules. If they match only in certain cases, mark them as near-synonyms or related rather than merging them completely.

### 9.2. Polysemous Words

One word can refer to multiple concepts. For example, "release" can mean a release package, the act of releasing, or a milestone in a workflow. Use grammatical role and context to determine the specific sense.

### 9.3. Near-Synonyms with Different Boundaries

"Bug," "incident," and "alert" may appear together in a report yet not be the same kind of object. A bug may be a software defect; an incident is a service disruption; an alert is a signal needing attention. A bug can cause an incident, while an alert can fire without a bug.

If the DSL needs to represent these concepts, preserve the boundaries the domain actually uses.

### 9.4. Canonical Names and Aliases

After verifying variants, the team can choose one canonical name for the model and DSL while storing aliases to support lookup or migrating older documents.

Example:

| Canonical Name | Aliases or Alternate Names | Notes |
|---|---|---|
| Production environment | prod, live environment | Only the environment serving real users |
| Change request | change request, CR | Controlled change proposal record |
| Version restore | rollback, revert | Must distinguish from data recovery |

Canonical names must be accepted by the community. Designers should not pick terminology merely because it is convenient for source code.

## 10. Close Reading Rules and Normative Statements

Internal documents frequently contain statements specifying what is allowed, required, or prohibited. These sentences directly shape the semantics of the DSL.

### 10.1. Words Expressing Obligation and Permission

Distinguish:

- **Mandatory:** "must," "required," "cannot be skipped."
- **Permitted:** "may," "allowed," "authorized to."
- **Recommended:** "should," "encouraged."
- **Descriptive practice:** "usually," "sometimes," "in most cases."
- **Prohibited:** "must not," "strictly forbidden."

A policy DSL may need to express different levels of obligation rather than just a boolean condition.

### 10.2. Scope of Applicability

A rule may apply to all objects, a subset of objects, a role, an environment, or a time window. Phrases such as "for new projects," "in production," and "only for admin accounts" define the rule's scope.

Omitting scope may cause the DSL to apply a rule too broadly. Identify the target objects, roles, environments, and effective dates.

### 10.3. Precedence

Two rules may apply simultaneously while prescribing different actions. Documents may use phrases like "takes priority," "exception," "unless," or "at manager's discretion" to specify resolution.

Close reading should check whether precedence is stated explicitly or only implied. If unclear, log a question rather than picking whichever rule seems sensible.

### 10.4. Effective Dates and Versions

The statement "starting from the July release, all changes require approval" contains an effective milestone. Identify the start date, timezone, system scope, and how requests created before that milestone are handled.

Older internal documents may still explain history while no longer representing current rules. Version and effective date are part of context, not optional metadata.

## 11. Example: Close Reading an Internal Language Excerpt

Consider a hypothetical exchange within a development team:

> Once a P1 ticket has an owner and clear reproduction, move it to In Progress. If it cannot be reproduced on staging, keep it in Needs Info. Fixes must pass regression tests; only merge when CI is green. For production hotfixes, the on-call engineer may skip waiting for review, but must attach an incident link and report back once stable.

This passage looks clear to team members, yet contains numerous concepts, states, conditions, and exceptions. Close reading separates them out.

### 11.1. Identifying Internal Terminology

| Phrase | Candidate Category | Questions to Clarify |
|---|---|---|
| P1 ticket | Record and priority level | Is P1 defined by impact or SLA timeframe? |
| Owner | Responsible role | Does a ticket have exactly one owner? |
| Clear reproduction | Bug-report quality condition | Which steps, data, or environments are required? |
| In Progress | State | Who is permitted to transition state? |
| Staging | Environment | Which staging environment is used for reproduction? |
| Needs Info | Waiting-for-info state | Who must provide info and is there a deadline? |
| Regression tests | Test category | Which mandatory test suite applies? |
| CI is green | Pipeline condition | Which jobs must succeed? |
| Production hotfix | Emergency change type | What criteria define a hotfix? |
| On-call engineer | Role | Where are the on-call schedule and authority scope defined? |
| Incident link | Reference | Which incident types are accepted? |

### 11.2. Extracting Rule Structure

Main points can be rewritten into an intermediate analysis table:

| Rule | Condition | Action or Outcome |
|---|---|---|
| R1 | Ticket has priority P1, an owner, and clear reproduction | Transition to `In Progress` |
| R2 | Cannot be reproduced on staging | Keep or move to `Needs Info` |
| R3 | Fix needs regression verification | Run regression tests before merging |
| R4 | CI is not green | Disallow merging under standard workflow |
| R5 | Is a production hotfix and actor is on-call engineer | May skip waiting for review as an exception |
| R6 | Hotfix exception was used | Must attach incident link and report back once stable |

This is a tentative interpretation. Confirm whether R2 means staying in place or transitioning state, whether R3 requires tests to pass or merely run, and whether R5 requires post-hoc approval.

### 11.3. Detecting Logical Structure

In "only merge when CI is green," CI being green is a necessary condition. The sentence does not say green CI is sufficient to merge; review or other conditions may still be required.

In "the on-call engineer may skip waiting for review," the word "may" expresses permission or an allowed exception. It does not mean the on-call engineer must always skip review. Clarify when the exception should be used and whether subsequent approval is required.

In "must attach an incident link and report back once stable," two obligations are triggered by invoking the exception. Determine when "once stable" is reached and who is responsible for reporting back.

### 11.4. Annotation Record

A detailed record for the phrase "CI is green" might look like:

```text
Term: CI is green
Context: Pre-condition before merging a fix
Literal evidence: "only merge when CI is green"
Working interpretation: All required CI checks pass
Unknowns:
  - Which jobs are considered mandatory?
  - Is a skipped job counted as green?
  - How is an in-progress status handled?
  - Are there exceptions for hotfixes?
Validation: Needs confirmation with pipeline maintainers
```

### 11.5. From Analysis to DSL Representation

Once definitions are confirmed, the team can design an illustrative DSL structure:

```text
workflow ticket_handling {
    when ticket.priority == P1
         and ticket.owner != null
         and ticket.reproduction == CLEAR {
        transition ticket to IN_PROGRESS
    }

    allow_merge only_when {
        regression_test == PASSED
        and ci_status == GREEN
    }

    exception hotfix_production {
        when actor.role == ON_CALL
        allow skip_review_wait
        require incident_link
        require report_after_stabilized
    }
}
```

This is a draft illustrating the link between statements, the domain model, and language constructs. Final syntax must rest on agreed definitions, especially permissions, pipeline states, and exception handling.

## 12. From Close-Reading Findings to a Domain Language Model

Close reading produces many notes and hypotheses. To use them in DSL design, organize them into more stable artifacts.

### 12.1. Contextualized Glossary

Each term entry should include:

- Verbatim original name and proposed canonical name.
- Domain definition.
- Role or group using it.
- Context and example occurrences.
- Synonyms, aliases, and easily confused terms.
- Related attributes or relationships.
- Evidence source and version.
- Verification status.

### 12.2. Concept Map

Group terms into entities, values, states, actions, events, roles, and rules. Connect them using verified relationships.

For example, a ticket workflow may include `Ticket`, `Owner`, `Priority`, `Environment`, `Build`, `PipelineRun`, `Review`, and `Incident`. However, determine whether `Build` and `PipelineRun` are separate objects or merely ticket attributes within the DSL's scope.

### 12.3. Rule Catalog

Each rule should be stored in a structured format:

| Field | Content |
|---|---|
| ID | Stable rule identifier |
| Description | Brief paraphrase |
| Condition | Identified necessary and sufficient conditions |
| Action | Action or outcome |
| Exception | Cases where the rule does not apply or behaves differently |
| Priority | Relationship to other rules |
| Source | Supporting excerpts and documents |
| Owner | Confirming person or role |
| Effective scope | Version and effective date |
| Status | Proposed, needs clarification, or confirmed |

### 12.4. Open Questions List

Unresolved items should be collected into an actionable list. Each question should identify the related term or rule, why the answer affects the DSL, and who can confirm it.

Do not leave critical questions scattered across personal notes or ad-hoc comments.

### 12.5. Traceability Matrix

A traceability matrix links language sources to the model and DSL constructs:

```text
Text source
    -> Excerpt
        -> Term / Rule
            -> Domain concept
                -> DSL construct
                    -> Semantic test
```

When terminology changes or documents are updated, the team can identify affected DSL components and tests.

## 13. Validating Interpretations

Close reading is not complete when the analyst finishes taking notes. Interpretations must be checked with the domain community and relevant sources.

### 13.1. Ask Back with Concrete Examples

Instead of asking "is this definition right?", ask what happens in a concrete scenario. For example, if "CI is green" is a merge condition, present a case where an optional job fails while all mandatory jobs pass. Do users still call that green?

### 13.2. Use Boundary Cases

Check values just below, equal to, and just above thresholds; running, failed, and skipped states; authorized and unauthorized roles; and missing-information cases.

Boundary cases expose definitions that hold only in ordinary situations.

### 13.3. Compare Across Multiple Users

Present the same statement to different roles. If engineers, managers, and operations staff interpret it differently, determine whether that reflects genuine disagreement, differing perspectives, or differences in authority.

### 13.4. Cross-Check Against Official Documents

When spoken remarks and written rules conflict, record both. Actual practice may have evolved while documentation lagged behind, or the speaker may be describing an exception. An authoritative owner must designate the canonical rule source for the DSL.

### 13.5. Record Decisions and Disagreements

Do not erase traces of rejected interpretations if they explain why a design decision was made. Recording decisions, rationale, approvers, and effective dates prevents re-litigating debates when context shifts.

## 14. Collaborative Close Reading in a Team

Close reading involves interpretation, so different readers may notice different details. Collaboration reduces reliance on a single person's understanding.

### 14.1. Independent Reading Before Alignment

For key passages, have two people annotate independently, then compare tags, definitions, and questions. Discrepancies often reveal ambiguous terms or unspoken tacit knowledge.

### 14.2. Standardize Annotation Conventions

The team needs brief guidelines on tagging, quoting, and marking assumptions. If everyone classifies differently, results are difficult to synthesize.

### 14.3. Involve Domain Experts

Analysts can uncover linguistic structures but should not unilaterally decide business meaning. Domain experts must confirm definitions, thresholds, permissions, and exceptions.

### 14.4. Manage Disagreements with Evidence

When two people propose different interpretations, place the supporting excerpts, context, and consequences of each option side by side. Avoid settling wording by vote when the real issue is a difference in process or authority.

## 15. Close Reading and Other Analytical Methods

Close reading can be combined with interviews, content analysis, discourse analysis, and natural language processing. However, each method focuses on a different aspect.

| Method | Focus | Value for DSLs |
|---|---|---|
| Close reading | Word choice, structure, context, and implications of a text | Clarifies term meanings and rules |
| Interviews | Participants' experiences, goals, and explanations | Surfaces tacit knowledge and confirms meaning |
| Content analysis | Thematic patterns and frequencies across a corpus | Spots common topics and concept clusters |
| Discourse analysis | How language ties to roles, power, and social practices | Explains why groups use different names |
| NLP | Automated processing, tagging, and text extraction | Assists search and scales analysis |

Close reading can catch a rare exception sentence with major impact that frequency analysis would miss. Conversely, analyzing a large corpus can reveal a term used across multiple contexts that reading a single document would overlook.

### 15.1. Combining with NLP

NLP can suggest candidate phrases, entities, verbs, and relations for analysts to inspect. Automated output should be treated as a search aid, not a final conclusion.

For example, a tool may flag "production" across many tickets. Close reading each context helps distinguish whether it refers to the deployment environment, production data, or a user-facing release.

### 15.2. Combining with Interviews

When encountering a puzzling phrase, analysts can bring the excerpt into an interview and ask users to explain it. Keep the original wording intact so the analyst's phrasing does not steer the participant toward a preconceived interpretation.

## 16. Turning Findings into DSL Design Decisions

Not every word appearing in documentation needs to become a keyword. Close reading provides evidence for deciding which concepts deserve representation and at what level of abstraction.

### 16.1. Choose Canonical Terminology

Select names with stable meaning in the community, understood consistently, and appropriate for target users. Store aliases for lookup, but avoid having multiple synonymous keywords if they make the language harder to learn or increase parser complexity.

### 16.2. Preserve Meaningful Distinctions

If the community distinguishes `incident` from `bug`, the DSL should consider keeping both concepts. If variants are merely different phrasings for the exact same object, a single canonical name may suffice.

Decisions should be based on differences in attributes, lifecycle, permissions, or rules—not merely word surface forms.

### 16.3. Turn Vague Phrasing into Explicit Structures

Terms like "fast," "early," "red," "complete," or "urgent" need criteria if they drive behavior. They can be represented via thresholds, enums, states, or defined domain functions.

Do not turn qualitative phrasing into concrete numbers without domain expert confirmation.

### 16.4. Express Exceptions and Levels of Obligation

If the domain distinguishes mandatory, permitted, recommended, and exceptional rules, the DSL needs suitable constructs. Not every policy is just a boolean condition.

### 16.5. Keep Syntax Aligned with Domain Thinking

A DSL should let users express intent using familiar concepts. However, readable syntax alone does not guarantee sound semantics. Every construct needs a clear definition, typing rules, behavior, and error messages.

## 17. Common Mistakes When Reading Domain Language

### 17.1. Reading Only Titles or Summaries

Titles indicate topics but usually omit conditions and exceptions. Read the body, examples, notes, and referenced context.

### 17.2. Detaching Words from Sentences and Situations

A term lacks stable meaning in isolation. Preserve the sentence, paragraph, role, and communicative purpose.

### 17.3. Treating Shorthand as a Complete Definition

Team members may say "CI is green" because they already know which jobs must pass. The DSL must explicitly define which jobs, which states, and how unexecuted jobs are handled.

### 17.4. Confusing Habit with Rule

"Usually done this way" does not equal "must be done this way." Separate descriptions, recommendations, and obligations.

### 17.5. Equating Terminology Across Departments

A word can mean different things by role. Record usage context before picking a canonical name.

### 17.6. Erasing Ambiguity Through Guesswork

If "immediately," "sufficient," "green," or "urgent" is unclear, log a question. A DSL should not turn guesswork into machine behavior.

### 17.7. Standardizing Too Early

Normalizing every variant to one term upfront can erase clues about distinct roles, history, or processes. Preserve original usage before deciding to merge.

### 17.8. Treating Outdated Documents as Current

Always check version, effective date, and confirming source. Historical names remain useful for understanding legacy data, yet do not necessarily belong in the current DSL.

### 17.9. Relying on a Single Reader

Individual interpretation can miss another group's knowledge or usage. For key terms and rules, use cross-reading and expert confirmation.

## 18. Privacy and Handling Internal Documents

Internal language can contain sensitive information such as customer names, incident details, security info, infrastructure configs, or personnel evaluations. Close reading must respect organizational access rights and usage boundaries.

Key practices to follow:

- Use only sources the team is authorized to access and analyze.
- Retain identifying information only when genuinely required for domain goals.
- Anonymize personal data in examples and shared documentation.
- Do not place secrets, tokens, passwords, or access credentials in glossaries or DSL examples.
- Specify which documents are permitted for use in automated analysis tools.
- Restrict access to annotation logs if they contain sensitive excerpts.
- Comply with organizational retention, deletion, and versioning policies.

The goal is understanding language structure and domain rules. In most cases, identities or operational secrets do not need to be stored in the DSL model.

## 19. Practical Question Checklist for Close Reading

When reading a document excerpt, you can use these questions as guidance. They are a thinking aid, not a mandatory form for every paragraph.

**Source and Context:**

- Who produced the statement and for whom?
- Which workflow, version, and timeframe does it belong to?
- Is this a rule, description, example, assumption, or opinion?

**Terminology:**

- Which words carry specialized meaning?
- Are there abbreviations, aliases, or historical names?
- Is the same word used in multiple senses?
- Do two different words actually refer to two distinct concepts?

**Structure:**

- Who performs which action on which target object?
- What are the pre-state and post-state?
- Where are the conditions, exceptions, negations, and quantifiers?
- Are there timestamps, ordering, or scope constraints?

**Semantics:**

- Which words indicate obligation, permission, or recommendation?
- Is there tacit knowledge or omitted information?
- Could boundary cases alter the interpretation?
- Which parts lack sufficient evidence for a conclusion?

**DSL Design:**

- Which concepts belong in the domain model?
- Which distinctions must be preserved in syntax or data types?
- Which rules can be checked automatically?
- Whom should we consult before adding a construct to the language?

## 20. Key Terms to Remember

| Term | Meaning |
|---|---|
| Close Reading | Method of carefully examining wording, structure, and context to produce evidence-based interpretations |
| Internal Language | Naming conventions, phrasing, and expressions used by a domain community |
| Domain Vocabulary | Set of terms used to talk about domain concepts |
| Jargon | Specialized words or familiar phrasing within a group |
| Register | Way of using language tied to role, situation, and communicative purpose |
| Annotation | Tagging and recording interpretations for a text passage |
| Ambiguity | Condition where a statement has multiple plausible interpretations |
| Connotation | Nuance or associations accompanying word choice |
| Normative Statement | Statement specifying what is mandatory, permitted, or prohibited |
| Alias | Alternate name used to refer to the same concept |
| Traceability | Ability to link a concept or rule back to its supporting evidence |
| Domain Model | Model representing domain concepts, relationships, and rules |

Close reading of domain language helps a DSL design team understand not only the words a community uses, but how those words assemble into concepts, actions, and rules in daily work. By preserving evidence, analyzing context, flagging unknowns, and confirming with domain experts, a team can build a consistent vocabulary and a sufficiently accurate model. From that foundation, DSL syntax can reflect how users think and express the rules the system must enforce.
