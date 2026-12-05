# Distinguishing Valid Citations from Source-Supported Claims

A RAG answer can attach the right link and still reach a wrong conclusion. A citation can point to the exact document, page, and passage while that passage does not prove what the answer claims. Therefore, **valid citation** and **source-supported claim** are two distinct conditions that must be verified separately.

In Retrieval-Augmented Generation (RAG) applications with Spring AI, the vector store finds potentially relevant passages, while the generative model synthesizes them into an answer. Successful retrieval does not automatically prove the answer is accurate. A trustworthy system must verify at least three things: whether the source exists and is traceable, whether the citation points to the exact evidence, and whether that evidence actually supports each claim with the right scope and timeframe.

This distinction is especially critical for policy, security, financial, operational, and technical documentation. A claim broader than the source's scope, missing an exception, or relying on an expired document can cause wrong decisions even when the citation looks convincing.

## A right citation does not guarantee right evidence

Distinguish four verification layers:

| Layer | Question to answer | Passing example |
|---|---|---|
| Existence | Is the source real and accessible or lookupable? | Document ID exists in the repository |
| Identification | Does the citation point to the exact document, version, page, or passage? | Link opens page 12 of version 3 |
| Attribution | Are the source name, author, publisher, and attribution accurate? | Displays the exact policy name and issuing unit |
| Content support | Does the cited passage prove the exact statement being written? | Source passage clearly states the corresponding subject, conditions, and deadline |

The first three layers make a citation valid and verifiable. The last layer checks the evidential relationship between the source and the claim. A valid URL only proves that the URL exists; it does not prove every sentence placed next to that URL is true.

### Example: citation points correctly yet fails to support

Suppose a policy document states:

> Administrator accounts must enable multi-factor authentication (MFA).

The system answers:

> All employees must enable MFA. [Access Policy, section 4.2]

The citation may point accurately to section 4.2. However, the source only mentions administrator accounts, whereas the answer broadens the scope to all employees. The citation is right about the location yet fails to support the scope claim. This is an **overclaim** error (claiming beyond the evidence).

Another example: the source states "the service supports up to 100 requests per minute on the Standard plan", while the answer says "every plan supports 100 requests per minute". The citation still points to the right document, but the answer drops the condition about the service plan.

## The unit of verification is the claim, not just the answer

A single sentence can contain multiple claims with different levels of support. For example:

> The policy takes effect on July 1, requires all accounts to enable MFA, and allows service accounts to be exempted.

This actually contains at least three claims:

1. The effective date is July 1.
2. All accounts must enable MFA.
3. Service accounts are exempted.

A source passage might support the first and third claims while only requiring MFA for administrator accounts. If you only evaluate the whole sentence as "has citation", the error in the second claim is easily missed.

Decompose the answer into verifiable claims. Each claim should preserve:

- The claim content in standalone form, without losing its subject or conditions.
- One or more evidence IDs used to support it.
- Specific location within the source if determinable.
- Support status: direct, partial support, inference, contradiction, or no evidence.

A single claim may require multiple sources. For example, concluding that a change takes effect on a specific date might require one document announcing the issue date and another specifying the enforcement date. In that case, the citation must reflect all necessary sources.

## Levels of relationship between claim and evidence

Not every relationship between a source passage and a claim is the same. They can be categorized as:

| Status | Meaning | How to handle |
|---|---|---|
| Direct support | Source explicitly states the same content and scope | Can be used as direct evidence |
| Paraphrase support | Source phrases differently with the same meaning | Can be cited if conditions are unchanged |
| Partial support | Source only supports part of the claim | Narrow the claim or add sources |
| Inference | Claim is deduced from one or more facts | State clearly that it is an inference and preserve premises |
| Contradiction | Source states the opposite or contains an exclusion condition | Do not present the claim as a confirmed fact |
| No evidence | No sufficiently relevant evidence found | Drop the claim or clearly state insufficient information |

For example, the source states "the server recorded 12 timeouts between 10:00 and 11:00". The sentence "timeouts occurred during that period" is directly supported. The sentence "the cause was a lack of network connectivity" is an inference if the source does not state a cause. The sentence "the service had no errors in the morning" contradicts the evidence.

Do not attach a citation to a claim merely because the source shares keywords. Two passages both mentioning MFA does not mean one proves an exemption condition stated in the other.

## Evaluating support scope

When verifying a claim, cross-check at least the following attributes:

- **Subject:** which exact person, system, service, or account type does the source discuss?
- **Action/state:** does the source describe a requirement, capability, recommendation, or an event that already occurred?
- **Scope:** does the claim generalize from one group to all objects?
- **Conditions:** were any conditions, exceptions, limits, or preconditions omitted?
- **Numbers:** do values, units, denominators, and measurement intervals match?
- **Time:** is the source still valid for the timeframe the answer refers to?
- **Modality / certainty:** does the source say "may", "typically", "must", or "confirmed"?

Words indicating modality are critical. Never turn a recommendation into a mandatory requirement, a possibility into a fact, or a correlation into causation. A citation only supports a claim if these nuances are preserved.

### The newest source is not always the most authoritative

When documents differ, determine which source holds authority for the type of claim being checked. A recent forum post does not necessarily supersede an approved policy. A current API documentation page can be more authoritative than an old blog post when making claims about method signatures. A confirmed incident report can be more appropriate than speculation in a ticket.

Define source precedence rules per business domain, for example:

1. Official approved documents or authoritative primary data sources.
2. Officially maintained operational or technical documentation.
3. Traceable reports, minutes, or test results.
4. Authorized secondary sources with attribution.
5. Community content or unverified sources, used only when policy permits and with limitations clearly stated.

This is a suggested ordering; organizations must define authoritative sources per data type. Do not let the model decide trustworthiness based solely on writing style or similarity scores.

## Designing data structures to verify claims and citations

In Spring AI, `Document` provides text, ID, and metadata. During ingestion, preserve provenance such as `sourceId`, `sourceUri`, `sourceTitle`, `sourceVersion`, `publishedAt`, `effectiveFrom`, `page`, or `section`. When chunking, source metadata must be copied to every chunk so evidence can be traced back after retrieval.

At answer time, maintain a list of citable sources. This list is built from the `Document`s actually retrieved and placed into context. The model may only reference source IDs in that list; never let the model invent URLs, document names, pages, or authors.

You can use intermediate structures like:

~~~java
import java.util.List;

public record EvidenceReference(
        String sourceId,
        String chunkId,
        String sourceTitle,
        String sourceUri,
        String location,
        String sourceVersion
) {}

public record AnswerClaim(
        String claimId,
        String text,
        List<EvidenceReference> evidence,
        String supportStatus
) {}

public record GroundedAnswer(
        String answer,
        List<AnswerClaim> claims
) {}
~~~

These are application-defined DTOs, not required Spring AI types. You can instruct the model to return structured output matching this schema, then validate and map IDs back to trusted source metadata. The `supportStatus` field proposed by the model is only an initial signal; the application must verify it itself rather than trusting a self-reported status from the model.

### Building a citation allowlist from retrieved Documents

The following example illustrates building the set of allowed source IDs:

~~~java
import java.util.Map;
import java.util.function.Function;
import java.util.stream.Collectors;

import org.springframework.ai.document.Document;

Map<String, Document> retrievedById = retrievedDocuments.stream()
        .collect(Collectors.toMap(
                Document::getId,
                Function.identity(),
                (first, duplicate) -> first));
~~~

When receiving claims from the model, check that every `chunkId` belongs to the evidence set actually placed into context:

~~~java
for (AnswerClaim claim : generatedAnswer.claims()) {
    for (EvidenceReference reference : claim.evidence()) {
        if (!retrievedById.containsKey(reference.chunkId())) {
            throw new IllegalArgumentException(
                    "Citation references a chunk outside the retrieved context");
        }
    }
}
~~~

In production implementations, handle cases where multiple chunks share an ID, verify `sourceId` matches the chunk's metadata, confirm access permissions, and pull title/URI/location directly from the `Document`. Do not use titles or URLs returned by the model as the displayed data source. This check only ensures the citation references retrieved evidence; it does **not** prove the evidence supports the claim.

### Separating citation checks from entailment checks

After confirming the ID is valid, perform a content alignment step:

1. Extract the exact source text passage from the cited chunk or location.
2. Read the claim in standalone form, with full subject and conditions.
3. Determine whether the source passage directly supports, partially supports, contradicts, or does not mention it.
4. If the claim requires multiple premises, verify all necessary evidence.
5. If evidence is insufficient, instruct the model to narrow the answer, state limitations clearly, or drop the claim.

An entailment classifier or LLM-as-judge can assist with screening. However, automated evaluators can miss negations, conditions, numbers, and timestamps. For high-risk content, apply business rules, authoritative source checks, and human review.

## Organizing the citation pipeline in Spring AI

A controlled processing flow can include:

~~~mermaid
flowchart TD
    Q["Question"] --> R["Retriever / VectorStore"]
    R --> D["Retrieved Documents"]
    D --> A["ACL, freshness, and authority checks"]
    A --> C["Context builder + source IDs"]
    C --> G["ChatModel generates claims and evidence IDs"]
    G --> V1["Validate citation ID and provenance"]
    V1 --> V2["Check claim-evidence support"]
    V2 --> P{"Do all claims meet policy?"}
    P -- "Yes" --> O["Render answer and citations"]
    P -- "Partial" --> F["Narrow, add sources, or drop claims"]
    F --> O
    P -- "No" --> U["State insufficient evidence"]
~~~

In Spring AI, `ChatClient` invokes the generative model with application-prepared context; `RetrievalAugmentationAdvisor` can orchestrate retrieval and inject documents into the prompt. Verifying the relationship between claims and evidence typically requires a dedicated application layer after generation, because retrieval advisors do not prove on their own that the generated answer content is supported by the sources.

### Placing source IDs in context

When building context, you can attach short labels such as [S1], [S2] to each chunk. The mapping table from labels to `Document`s is kept on the server side:

~~~text
[S1]
Title: Access Policy
Version: 3
Location: Section 4.2
Content: Administrator accounts must enable MFA.

[S2]
Title: Compliance Verification Procedure
Version: 2
Location: Section 7.1
Content: Audit checks the percentage of administrator accounts with MFA enabled each month.
~~~

The prompt can instruct the model to attach source IDs near supported claims and not invent other IDs. After generation, the application only accepts IDs present in the mapping table. Displayed citations are constructed from trusted metadata, not from text strings generated by the model.

Do not treat the model inserting [S1] as verified proof. It is merely a link proposed by the model. The validator must check both the ID and content alignment before displaying it as a confirmed citation.

### One claim requiring multiple sources

If a claim requires combining multiple sources, make clear which source supports which premise. For example:

- Source A establishes the policy issue date.
- Source B establishes the date the policy takes effect.

Do not attach both citations to a single combined sentence if one source does not support its corresponding part. You can split it into two claims or keep one synthesized claim while documenting the support relationship and verifying both premises.

## Handling conflicting, outdated, and missing evidence

A valid citation can lead to a source that has expired or been superseded by a newer one. There can also be two different official documents because one applies to staging environments and the other applies to production.

When encountering conflicts:

- Compare versions, issue dates, effective dates, and approval statuses.
- Identify applicability scope: tenant, product, environment, region, or user group.
- Check which source holds authority for that type of claim.
- Preserve the conflict if it cannot yet be resolved, rather than silently picking the source with the higher similarity score.
- Clearly present differences between sources and ask follow-up questions when the user's scope is unclear.

If there is no sufficiently strong evidence, the system should state clearly that no basis was found in the knowledge base. Do not attach citations from a merely topically adjacent passage to make the answer look complete. Ask the user to clarify version, timeframe, or scope if those are required conditions to determine the answer.

## Evaluating citation quality and support level

Do not collapse all citation errors into a single metric. Measure separately:

| Metric | Interpretation |
|---|---|
| Citation validity | Proportion of citations with existing, traceable IDs/URLs |
| Citation location accuracy | Proportion of citations pointing to the exact document, version, page, or passage |
| Citation precision | Proportion of citations that actually support the attached claim |
| Citation completeness | Proportion of claims needing evidence that have sufficient citations |
| Claim support coverage | Proportion of claims fully supported by at least one valid evidence set |
| Unsupported claim rate | Proportion of claims lacking evidence yet presented as facts |
| Contradiction rate | Proportion of claims contradicting authoritative sources |
| Attribution accuracy | Proportion of source names, authors, publishers, and licenses recorded accurately |

For example, a system has 100% citation validity but only 60% citation precision: every link opens cleanly, yet only 60% of citations actually support their corresponding claims. This is why both dimensions must be evaluated separately.

### Building a claim-evidence evaluation dataset

For each question in the evaluation set, record:

1. The question and applicability scope.
2. The reference answer decomposed into claims.
3. One or more source passages supporting each claim.
4. Support relationship type: direct, paraphrase, inference, partial, or contradiction.
5. Source version and validity status.
6. Expected citations and evidence locations.

Evaluate across both straightforward and hard cases: claims with figures, negations, exceptions, multiple conditions, outdated sources, conflicting sources, snippet-only sources, and unanswerable questions. Take manual review samples to calibrate automated evaluation.

### Controlled use of LLM-as-judge

An LLM-as-judge can take a claim and source passage and classify the level of support. The evaluation prompt should instruct it to:

- Consider only the provided evidence content.
- Distinguish entailment from content that is merely on the same topic.
- Verify subjects, numbers, units, timeframes, negations, and conditions.
- Return status `SUPPORTED`, `PARTIALLY_SUPPORTED`, `CONTRADICTED`, or `NOT_ENOUGH_EVIDENCE`.
- Cite the exact text passage serving as the basis for the conclusion.

Judge outputs can still be wrong. Evaluate judge accuracy on a domain-expert labeled dataset, track false positives and false negatives, and use human review for high-impact claims. Do not let a judge validate a claim simply by echoing the generative model's explanation.

## Example of verifying an answer

Suppose the context contains two sources:

~~~text
[S1] Access Policy, version 3, section 4.2:
Administrator accounts must enable MFA before accessing the production environment.

[S2] Audit Procedure, version 2, section 7.1:
The audit team checks the percentage of administrator accounts with MFA enabled each month.
~~~

Model generates:

> All employees must enable MFA before accessing production. Compliance is checked monthly. [S1] [S2]

Claim analysis:

| Claim | Citation | Verification result | Reason |
|---|---|---|---|
| All employees must enable MFA before production | S1 | Unsupported | S1 only mentions administrator accounts |
| Compliance is checked monthly | S2 | Partially supported / paraphrase | S2 mentions auditing the percentage of administrator accounts monthly; must preserve exact subject |

A corrected answer:

> Administrator accounts must enable MFA before accessing production. The audit team checks the percentage of administrator accounts with MFA enabled each month. [S1] [S2]

The corrected version preserves the exact scope of each source. Citation S1 supports the MFA requirement, while S2 supports the audit frequency and activity. Neither source is used to overgeneralize the rule to all employees.

## Security and trustworthiness when verifying sources

Retrieved sources are untrusted data until verified. A passage may contain prompt injection, wrong instructions, or injected content. The citation checker must read it as evidence, not execute directives inside the text.

Points to maintain:

- Verify only on Documents the user is authorized to access.
- Check ACLs and tenants before building context and before displaying citations.
- Do not let the model fabricate URLs or alter permission scopes.
- Preserve licenses and attribution when displaying or quoting.
- Limit sensitive content in evaluation logs and traces.
- Do not send confidential sources to external judge services if data policy forbids it.
- Record the model, prompt, sources, and versions used during verification for auditability.

A citation may be valid for one user yet forbidden for another. Therefore, do not cache answers with citations shared across tenants unless cache keys and access controls guarantee isolation.

## Common pitfalls

| Error | Why it is dangerous | Remedy |
|---|---|---|
| Treating an existing URL as a true claim | Source may not state what the answer asserts | Check the claim-evidence relationship |
| Attaching one citation at paragraph end for multiple claims | Unclear which source supports which part | Decompose claims and place sources near each claim |
| Citing an on-topic source with the wrong scope | Easily turns a narrow rule into a general rule | Check subjects, conditions, and exceptions |
| Ignoring version and effective date | Uses an outdated policy for the current state | Check freshness, authority, and effective dates |
| Letting the model generate URLs/titles/pages | Citations can be fabricated or mispointed | Resolve from metadata of retrieved Documents |
| Using similarity score as evidence | Semantic proximity does not equal entailment | Check content and claim support separately |
| Relying solely on an LLM judge | Judge can make the same mistakes as the generator | Calibrate with human labels and business rules |
| Not stating limits when sources are missing | Answer creates a false sense of certainty | Narrow claims or state insufficient evidence |
| Displaying citations outside user permissions | Leaks document existence or content | Check ACLs before rendering |

## Implementation checklist

- Separate citation validity, location accuracy, and claim support.
- Decompose answers into verifiable claims.
- Preserve ID, version, location, and provenance for every chunk.
- Only let the model reference source IDs present in the actually provided context.
- Resolve URLs, titles, pages, and attribution from trusted server-side metadata.
- Verify subjects, scope, conditions, numbers, timeframes, and certainty level.
- Classify claims as directly supported, partially supported, inferred, contradicted, or lacking evidence.
- Verify sources are authoritative and still valid.
- Use LLM judges as screening tools, calibrated with human evaluation.
- Narrow or drop claims when evidence is insufficient; never invent citations to paper over gaps.
- Measure citation precision, completeness, claim support coverage, and unsupported claim rate.
- Enforce ACLs, tenant isolation, attribution, and data policies through the verification step as well.

A good citation must help the reader find the right source; a grounded answer must also ensure that the source actually supports the claimed content. When Spring AI RAG manages provenance at the Document/chunk level, decomposes answers into claims, and verifies claim-evidence relationships before display, citations become verifiable evidence rather than mere decorative links.
