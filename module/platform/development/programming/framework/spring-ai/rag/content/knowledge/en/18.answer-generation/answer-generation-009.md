# Post-Generation Output Verification While Preserving Evidence Meaning

In Retrieval-Augmented Generation (RAG), answers are generated from a question and retrieved document passages. Even when the context contains valid evidence, the model can still misphrase it, drop conditions, alter numbers, flip negations, or attach a citation to a statement that the source does not support. Therefore, post-generation output verification is a necessary step before answering users.

With **SPRING_AI_RAG**, output verification must ensure two things simultaneously: statements in the answer are supported by evidence, and paraphrasing does not alter the evidence's meaning. A fluent answer that drops the word "not", swaps "maximum" for "minimum", or applies an old version's rule is still a wrong answer.

This lesson presents how to check statement by statement, link statements to source passages, detect missing or conflicting evidence, handle failing outputs, and organize post-generation validators in a Spring AI application.

## 1. Why Is Post-Generation Verification Needed?

Retrieval and generation can introduce errors at different points. The retriever may locate the right documents, yet the generation model can still:

- Merge two passages referring to different target groups or different versions.
- Omit conditions, exceptions, or applicability scope.
- Turn an example into a universal rule.
- Paraphrase a possibility into an obligation or commitment.
- Alter numbers, units, effective dates, or subject names.
- Summarize multi-step procedures into an out-of-order sequence.
- Write a plausible assertion with no supporting evidence in context.
- Place citations near an answer when the citation does not actually support the statement.

For example, the source states:

~~~text
Permanent employees may work remotely up to 6 days per month,
with approval from their direct manager.
~~~

A seemingly close yet incorrect answer:

~~~text
Employees can work remotely at least 6 days per month without
needing approval.
~~~

The answer altered at least three components: target group, maximum limit, and approval condition. Checking only whether the answer mentions "work remotely" and "6 days" would miss this error.

Post-generation verification detects such distortions before content is displayed. It also helps the system distinguish sufficient evidence, partial evidence, conflicting sources, and insufficient basis to answer.

## 2. Checking Individual Statements Instead of Only the Whole Paragraph

An answer often contains multiple statements with varying levels of support. Example:

~~~text
Permanent employees may work remotely up to 6 days per month.
Requests require direct manager approval. The policy takes effect
from 01/01/2026.
~~~

Three statements may be supported by three different source passages. Feeding the entire answer into an evaluation model to ask "is this answer correct?" makes it hard to tell which part is accurate and which lacks basis.

Break the answer into verifiable claims and evaluate each claim:

| Claim | Content to Verify | Required Evidence |
|---|---|---|
| C1 | Target group is permanent employees | Clause defining the applicable group |
| C2 | Maximum limit is 6 days per month | Clause specifying the number, unit, and upper-bound direction |
| C3 | Direct manager must approve | Clause stating approval condition |
| C4 | Effective from 01/01/2026 | Metadata or clause stating effective date |

One claim can be backed by one or multiple passages. Conversely, one source passage can support multiple claims. Store this relationship explicitly so the system emits accurate citations and explains why a statement was accepted or dropped.

Not every sentence in an answer is a factual claim. Greetings, transition phrases, or follow-up invitations typically do not require verification. However, any information that could influence a user's decision—including advice or conclusions—must be verified according to its statement type.

## 3. Distinguishing Evidence, Claims, and Citations

These three elements are closely related but non-interchangeable:

- **Evidence:** a content passage in a document, paired with its exact source and location.
- **Claim:** a statement the answer asserts.
- **Citation:** a reference letting readers open or verify the source supporting the claim.

A syntactically valid citation does not automatically support the cited text. For example, an answer might link to the leave policy while making a claim about document retention periods. The source exists, yet the source–claim relationship is wrong.

Verify at least three conditions:

1. The citation points to a real source within the authorized retrieval set.
2. The cited location actually contains relevant content.
3. Content at that location supports the exact claim, including conditions, scope, and exceptions.

Attach citations to specific statements rather than merely listing sources at the end of the answer. If a sentence makes three assertions with a single trailing citation, readers cannot tell which source supports which part.

## 4. Data Model for Claims and Evidence

For systematic checking, an application can represent the answer as an intermediate structure before rendering final text.

A claim record can store:

| Field | Purpose |
|---|---|
| `claim_id` | Statement identifier |
| `text` | Statement text |
| `claim_type` | Numerical, temporal, rule, comparison, causal, or other category |
| `evidence_refs` | List of relevant source passage IDs |
| `evidence_spans` | Supporting sentence or passage offsets in the source |
| `validation_status` | `Supported`, `partial`, `contradicted`, or `unsupported` |
| `explanation` | Verification rationale, used for logs or review |
| `citation_refs` | Citations permitted to be displayed for the claim |

Evidence must retain document metadata such as document ID, chunk ID, version, URI, page or heading, effective date, authority source, and ACL. Never store raw text detached from source metadata.

Illustrative JSON format:

~~~json
{
  "claims": [
    {
      "claim_id": "C1",
      "text": "Permanent employees may work remotely up to 6 days per month.",
      "claim_type": "policy_limit",
      "evidence_refs": ["chunk-hr-018"],
      "validation_status": "supported",
      "citation_refs": ["source-hr-policy-v3"]
    }
  ]
}
~~~

This structure is an application-designed contract, not a mandatory default Spring AI schema. Use Java DTOs, JSON Schema, or another structured format compatible with your Spring AI version and model.

## 5. Verification Result Statuses

Do not force every claim into a binary true/false status. In RAG, evidence can partially support, contradict, or be insufficient to conclude.

| Status | Meaning | Suggested Action |
|---|---|---|
| `Supported` | Evidence fully supports the claim | Keep claim and citation |
| `Partially supported` | Evidence supports only part of it | Narrow or rewrite the claim, keeping only the supported part |
| `Contradicted` | Reliable evidence refutes the claim | Fix or drop the claim; verify version and source |
| `Unsupported` | No supporting evidence found | Drop the claim or explicitly state it lacks basis |
| `Unverifiable` | Cannot evaluate due to missing source, parser failure, or format error | Request re-check or fall back |
| `Conflicting evidence` | Valid sources produce differing conclusions | State the difference, apply precedence policy, or request clarification |

**Unsupported** is not equivalent to **Contradicted**. If the document store says nothing about record retention duration, you cannot conclude no retention limit exists. The system only knows no basis was found in the current evidence set.

Similarly, **Unverifiable** differs from **Unsupported**. If the verification service times out or cannot read the source page, the right status is unable to verify, not that the claim is false.

## 6. Preserving Evidence Meaning

When paraphrasing source content, preserve elements that change meaning. Even a shorter summary must preserve the logical relationships of the evidence.

Elements to verify:

| Semantic Element | Example in Source | Distortion to Catch |
|---|---|---|
| Subject | Permanent employees | Applying to all employees |
| Negation | Must not share data | Written as allowed to share |
| Quantity | Up to 6 days | Written as at least 6 days |
| Unit | 6 days per month | Changed to 6 days per year |
| Condition | If approved by manager | Dropping the approval condition |
| Exception | Except in emergencies | Deleting exception or over-broadening it |
| Time | Effective from 01/01/2026 | Applying to earlier dates |
| Scope | Vietnam office only | Expanding globally |
| Modality | May, should, must, must not | Turning permission into obligation |
| Relationship | A only if B | Writing A and B as independent |

Semantic checking must not rely solely on keyword overlap or embedding similarity. Two sentences can look very similar lexically while differing in negation, quantifiers, or conditions.

For high-impact content such as spending limits, access rights, HR policies, or legal rules, verify critical fields with deterministic rules: numbers, units, dates, identifiers, subjects, and negations.

## 7. Checking Entailment and Support Level

One evaluation method checks whether evidence logically entails the claim. Classify the source–statement relationship into:

- **Entailment:** if the evidence is true, the claim is also true within the same scope.
- **Contradiction:** the evidence and claim cannot both be true under the same conditions.
- **Neutral:** the evidence is insufficient to confirm or refute the claim.

Example:

~~~text
Evidence:
Permanent employees may work remotely up to 6 days per month
with direct manager approval.

Claim A:
Permanent employees may work remotely up to 6 days per month.
=> Entailment, assuming no omitted conditions in context.

Claim B:
Permanent employees may work remotely at least 6 days per month.
=> Contradiction on the bound.

Claim C:
Permanent employees may work remotely 8 days in some months.
=> Unsupported; check whether a separate exception exists.
~~~

A Natural Language Inference (NLI) model can assist in classifying this relationship. An LLM can also evaluate claims against evidence using a structured prompt. However, both have error rates. Never treat an entailment score or a "supported" verdict from one LLM as final proof without supplemental checks.

Supply the verifier with the exact source passage and necessary surrounding context. Truncating passages too narrowly can drop conditions or exceptions in adjacent sentences and produce false verdicts. Include headings, adjacent paragraphs, and version metadata while keeping payload sizes bounded.

## 8. Verifying Citations per Claim

Citation validation can proceed step by step:

1. Verify the citation ID belongs to the valid retrieval source set.
2. Load the exact source passage by document ID and chunk ID.
3. Confirm the cited location has not drifted after re-chunking or document updates.
4. Verify the source content supports the claim.
5. Verify the claim does not exceed the scope of the cited passage.
6. Verify the current user is permitted to view the source.
7. Only after passing all checks create display links or citations.

If the answer says "direct manager approves within two days" while the source only says "direct manager approves", the two-day deadline is an unsupported claim. The citation still points to the right document, yet fails to support the full sentence.

One pattern is attaching multiple citations to a single claim when combining evidence. For instance, one passage defines the target group and another sets the deadline. The validator must verify those passages belong to the same version and scope rather than splicing incompatible rules.

## 9. Detecting Conflicts Across Multiple Sources

RAG can retrieve heterogeneous documents: old and new revisions, drafts and approved policies, general policies and unit-specific guides.

Never let the model pick a source merely because one passage ranked higher. Apply a source policy before or during verification:

- Approval and active status.
- Issue date and expiration date.
- Document version.
- Organization or tenant scope.
- Issuing authority.
- Specificity of the rule to the queried case.

For example, general policy sets a maximum of 6 remote workdays per month, while an appendix for on-call support teams sets a maximum of 4 days. If the requester belongs to on-call support, the specific rule may govern. If metadata does not reveal the requester's team, ask for clarification or present the scope of both rules.

When no clear precedence rule exists, never silently choose one source. The answer should state that available documents give two different rules, along with their sources and scopes if the user is authorized to view them.

## 10. Verifying Version and Effective Time

A claim may be backed by a source yet hold only during a specific timeframe. Therefore, verification must examine both content and document lifecycle.

Useful metadata:

- `document_version` or `source_revision`.
- `effective_from` and `effective_to`.
- `published_at` and `updated_at`.
- `approval_status`.
- `supersedes_document_id`.
- `tenant`, business unit, and applicability scope.

Do not equate ingestion time with effective time. A policy ingested today may have taken effect last month; a document updated today might only take effect next cycle.

If the user asks "currently", the system must identify the currently active version via metadata and source policy. If asking "under rules as of 01/03/2025", locate the version effective on that date. Never pick the most recently uploaded document while ignoring effective dates.

## 11. Verifying Different Claim Types

Each claim type carries distinct verification criteria. Classify claims prior to validation to select the right checks.

| Claim Type | What to Verify |
|---|---|
| Fact or definition | Subject, action, relationship, and scope |
| Numerical figure | Value, unit, arithmetic, time period, and conditions |
| Temporal | Start date, end date, deadline, and timezone if applicable |
| Rule or policy | Target group, conditions, obligations, exceptions, and effective status |
| Comparison | Same criteria, same period, and matching pair of subjects |
| Procedure | Step sequence, transition conditions, and executing roles |
| Causal | Whether the source actually states causation rather than mere correlation |
| Recommendation | Basis, assumptions, and boundary between facts and suggestions |

For figures, extract values and units into structured fields for comparison. For procedures, verify ordering and transition conditions. For recommendations, clearly distinguish document facts from system inference or suggestions.

Do not force an inferred claim to match source wording verbatim. However, if a claim goes beyond what the source entails, narrow it or label it as inference instead of presenting it as a confirmed fact.

## 12. Post-Generation Validation Workflow

An output verification pipeline can include these steps:

~~~text
Retrieved and authorized context
             |
             v
       LLM generation
             |
             v
        Answer draft
             |
             v
     Extract into claims
             |
             v
   Map claims to evidence
             |
             v
  Check entailment / conflict
             |
             v
 Check figures, conditions, dates,
 citations, version, and ACLs
             |
             v
       Validation report
             |
       +-----+------+
       |            |
     PASS        NOT PASS
       |            |
       v            v
  Render answer    Controlled repair,
  and citations    clarify, or abstain
~~~

Retain the raw answer draft for internal policy auditing while producing a separate verified result for display. Never let a post-validation style pass introduce new claims. Whenever content is edited, re-validate modified claims.

A helpful rule: any post-verification transformation capable of altering factual meaning must re-run relevant checks. Fixing punctuation usually does not require full re-verification; shortening sentences, swapping subjects, or merging two statements does.

## 13. Integrating Validators in a Spring AI Application

Spring AI provides **ChatClient** to execute chat model calls and integrate application components. One structure separates generation and validation into two services with distinct contracts:

- Answer generation takes the question and controlled context, returning a draft.
- Answer validation takes the draft plus evidence, returning a verification report.
- Answer renderer displays only accepted claims or claims adjusted per the report.

Basic `ChatClient` invocation example:

~~~java
String answerDraft = chatClient.prompt()
    .system("""
        Answer the question solely based on the provided context.
        Preserve figures, conditions, exceptions, and scope.
        If context is insufficient, state clearly what lacks basis.
        Attach source IDs to each verifiable statement.
        """)
    .user(userQuestion + "\n\nCONTEXT:\n" + context)
    .call()
    .content();
~~~

This illustrates the generation flow; `ChatClient` configuration, system prompt management, and context passing must fit your real application. Prompts improve quality but do not replace an independent validator.

### Application-Defined Validator Contract

Define an interface to validate drafts against evidence:

~~~java
public interface AnswerValidator {
    ValidationReport validate(
        String question,
        String answerDraft,
        List<EvidenceDocument> evidence
    );
}

public record ClaimCheck(
    String claimId,
    String claimText,
    ValidationStatus status,
    List<String> evidenceIds,
    String reason
) {}

public record ValidationReport(
    List<ClaimCheck> claims,
    boolean safeToRender
) {}
~~~

**EvidenceDocument**, **ValidationStatus**, **ClaimCheck**, and **ValidationReport** are application types, not standard Spring AI classes. The validator can use deterministic rules, NLI models, LLM-as-judge, or a combination.

Orchestration example:

~~~java
AnswerResult answer(
        String question,
        List<EvidenceDocument> evidence) {

    String draft = answerGenerator.generate(question, evidence);

    ValidationReport report =
        answerValidator.validate(question, draft, evidence);

    if (report.safeToRender()) {
        return answerRenderer.renderVerified(draft, report, evidence);
    }

    return answerRenderer.renderWithLimitations(report, evidence);
}
~~~

Service and method names here represent application contracts. The invariant to preserve is that the rendering step receives the validation report and never unilaterally restores rejected claims.

## 14. Combining Deterministic Rules and Evaluation Models

Do not delegate all validation to a single LLM. Combine multiple verification layers to improve fault detection:

**Deterministic rule layer**

- Do citation IDs exist?
- Do documents match tenant and permissions?
- Are versions currently effective?
- Do numbers, units, dates, and codes match?
- Does the claim contain critical negations or quantifiers?
- Do all sources share the same applicability scope?

**Semantic check layer**

- Does the evidence support the claim?
- Is the claim broader than the source?
- Does it contradict another passage?
- Did summarization lose conditional or causal relationships?
- Does each citation support the exact attached statement?

**Policy and safety layer**

- Does the answer disclose unauthorized data?
- Does it draw conclusions beyond document scope?
- Does it turn untrusted source content into system instructions?
- Should the user be asked to confirm or clarify?

Deterministic rules excel on structured fields and explicit conditions. Semantic models help on natural-language phrasing. Combining them reduces reliance on a single aggregate score.

## 15. Fixing Answers Without Introducing Unsupported Content

When a failing claim is detected, never tell the model "rewrite this correctly" without providing the reason and evidence. The model may invent a new plausible-sounding sentence that remains unsupported.

Controlled repair workflow:

1. Identify which claims are `partial`, `contradicted`, or `unsupported`.
2. Identify which part of each claim is backed by evidence.
3. Keep verified claims untouched.
4. Narrow unsupported claims to fit the exact scope of the evidence.
5. Remove unsupported portions if they cannot be narrowed.
6. If sources conflict, state the differences or ask for missing conditions.
7. Re-run validation across all modified claims.
8. Render only when citations and access policies pass.

Example:

~~~text
Draft:
Employees may work remotely 8 days per month without approval.

Evidence:
Permanent employees may work remotely up to 6 days per month,
with direct manager approval.

After verification:
Permanent employees may work remotely up to 6 days per month
with direct manager approval.
~~~

If the source applies only to permanent employees, do not broaden it to "employees" in general. If the question does not state which group the user belongs to and that affects the rule, state the scope clearly or ask a follow-up.

Never fix a contradicted claim by guessing the nearest figure. Determine the active, authoritative source before repairing.

## 16. When to Abstain or Ask for Clarification?

A trustworthy RAG system knows when not to conclude. Ask for clarification or refuse to answer when:

- No evidence supports the core claim.
- Active sources conflict without a precedence rule.
- Subject, tenant, timeframe, or applicability conditions are missing.
- Citations cannot be verified or sources cannot be read.
- Answering requires inference beyond document scope.
- Evidence is insufficient to confirm a figure or obligation.
- Access permission checks did not complete.

Distinguish two response types:

- **Missing user input:** ask follow-up questions to identify the exact scenario.
- **Missing knowledge-base evidence:** state clearly that the system found no basis in authorized retrieved documents.

Never turn "not found" into "does not exist". Also avoid generic filler answers that hide insufficient evidence.

## 17. Evaluating Answer Validation Quality

To evaluate a validator, prepare a dataset containing questions, evidence, answer drafts, and claim-level verification labels. Do not evaluate only at the whole-answer true/false level.

Required test categories:

- Claims fully supported by evidence.
- Claims only partially supported.
- Claims contradicted by evidence.
- Claims with no evidence.
- Claims with wrong or missing citations.
- Claims altering numbers, dates, units, or negations.
- Claims merging two sources from different versions.
- Plausible inferred claims not directly supported by sources.
- Multi-statement answers where only some statements are wrong.

Metrics to track:

| Metric | Meaning |
|---|---|
| Claim support precision | Fraction of claims marked `supported` that evidence actually supports |
| Claim support recall | Fraction of truly supported claims correctly recognized by the validator |
| Unsupported claim detection | Ability to catch ungrounded claims |
| Contradiction detection | Ability to catch claims opposing evidence |
| Citation precision | Fraction of citations that actually support their claims |
| Citation coverage | Fraction of claims needing citations that carry valid ones |
| Semantic preservation | Preservation of subjects, conditions, numbers, and logical relations |
| False acceptance rate | Fraction of wrong claims wrongly accepted |
| False rejection rate | Fraction of valid claims wrongly rejected |
| Latency and cost | Time and cost added by validation |

In high-stakes decision support systems, false acceptance must be tightly controlled because wrong claims could be presented as facts. Still, overly high false rejection causes the system to frequently refuse valid answers. Calibrate thresholds based on risk and claim type.

## 18. Testing Meaning Preservation Cases

Test suites should include near-duplicate sentence pairs with different meanings to ensure validators do not rely purely on surface text similarity.

| Evidence | Output Claim | Expected Outcome |
|---|---|---|
| Up to 6 days/month | Up to 6 days/month | `Supported` |
| Up to 6 days/month | At least 6 days/month | `Contradicted` |
| Must not share externally | Allowed to share externally | `Contradicted` |
| Applies only to permanent employees | Applies to all employees | `Unsupported` or `contradicted` depending on context |
| If approved by manager | Without approval | `Contradicted` |
| Effective from 01/01/2026 | Effective from 01/01/2025 | `Contradicted` |
| 5 million VND per month | 5 million VND per year | `Contradicted` |
| Source mentions no retention period | Retention period is 3 years | `Unsupported` |
| Two sources state two different limits | States one limit without scope | `Conflicting evidence` / incomplete |

Beyond per-claim tests, test the entire flow:

1. Generation produces an answer with claims and citations.
2. Claim extractor cleanly splits statements.
3. Evidence mapper locates the right source passages.
4. Validator classifies support and contradictions.
5. Renderer displays only accepted content.
6. Citations open the exact source and location.
7. Logs record verification status without leaking sensitive data.

Add regression tests whenever changing models, prompts, chunking, rerankers, or source selection rules, since these alter evidence distributions and validation behavior.

## 19. Observability and Auditing in Production

A verification report should carry enough details to reconstruct decisions without logging full sensitive contents.

Fields to log:

- Request correlation ID.
- Chat model, prompt, and validator versions.
- Extracted claim count.
- Counts of `supported`, `partial`, `contradicted`, `unsupported`, and `unverifiable` claims.
- Counts of valid citations, missing citations, or citations failing to support claims.
- Verification checks executed: rule-based, NLI, or LLM judge.
- Duration and token usage per step.
- Final action: render, repair, clarify, or abstain.
- Document, chunk, version, and source IDs within logging policy limits.

Never log API keys, access tokens, or full sensitive contexts by default. If answer drafts or evidence must be stored for audits, restrict read access, retention, and purpose. Stored audit records must stay bound to the source's access policies.

Alerts should focus on:

- Sudden spikes in unsupported claim rate.
- Invalid citations or citations pointing to wrong locations.
- Rising contradiction rate after a model change.
- Validator timeouts or unreadable evidence.
- Unusual spikes in abstained answers.
- Validation cost exceeding budget.
- Frequent alterations in numerical or policy claims.

## 20. Common Mistakes in Post-Generation Verification

| Mistake | Consequence | Fix |
|---|---|---|
| Evaluating only whole paragraphs | Cannot tell which claim is wrong | Split and verify by claim |
| Treating citation existence as sufficient | Sources fail to support statements | Verify claim–evidence relationships |
| Using embedding similarity alone | Sentences differing only in negation pass | Use entailment and verify key fields |
| Ignoring conditions and exceptions | Answer is broader than policy | Verify subject, conditions, and scope |
| Picking newest source by ingestion time | May use wrong effective version | Rely on version and effective date |
| Treating `unsupported` as `contradicted` | Overstates conclusions when repo lacks data | Distinguish missing evidence from refuting evidence |
| Letting an LLM self-correct without evidence | Generates new ungrounded claims | Apply controlled repair and re-validate |
| Rewriting freely after validation | Final text no longer matches verified draft | Re-verify any modified content |
| Skipping ACLs when verifying citations | Leaks unauthorized sources | Verify permissions before using and displaying sources |
| Not measuring false acceptance | False claims slip into production | Monitor precision and false acceptance rate |

## 21. Pre-Release Checklist

- Answers are decomposed into verifiable claims.
- Every critical claim carries specific evidence references.
- Citations point to sources and locations supporting the exact claim.
- The validator distinguishes `supported`, `partial`, `contradicted`, `unsupported`, and `unverifiable`.
- Subjects, negations, figures, units, conditions, exceptions, and timeframes are preserved.
- Conflicting sources are handled by version, authority, and effective scope.
- Ingestion time is never substituted for effective date.
- Inferred claims are distinguished from direct document facts.
- Deterministic rules check IDs, figures, dates, and metadata.
- Semantic checks are calibrated on real data.
- Dropped or repaired claims are re-verified before rendering.
- No post-processing step introduces unverified claims.
- ACLs are enforced when fetching evidence, verifying, and displaying citations.
- Clarification or abstention flows handle missing or conflicting evidence.
- Test suites cover negations, bounds, units, timeframes, and versions.
- Citation correctness, false acceptance, latency, and cost are monitored.
- Logs and audit data comply with data protection policies.

Post-generation output verification ensures RAG answers do not merely sound plausible, but accurately preserve the meaning of retrieved evidence. In Spring AI, this can be structured as a dedicated post-generation validation service combining deterministic rules and claim-level semantic evaluators. When citations are verified against source, conditions, and versions, discrepancies are repaired under control, and gaps are stated explicitly, the system delivers verifiable answers without turning model interpretations into fabricated evidence.
