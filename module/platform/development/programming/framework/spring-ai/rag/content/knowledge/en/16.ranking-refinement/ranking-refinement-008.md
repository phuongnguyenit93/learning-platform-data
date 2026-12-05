# Document Ordering and the Lost-in-the-Middle Phenomenon

In a **SPRING_AI_RAG** application, retrieval can find the right document passages yet the answer still misses a critical detail. One cause is how passages are ordered inside the context sent to the chat model. When the context is long, some models tend to utilize information at the beginning or end better than information buried deep in the middle. This phenomenon is commonly called **lost in the middle**.

Therefore, RAG quality depends not only on which evidence is found, but also on where evidence is placed, in what order, and within what total context volume. A result set with high relevance can still yield an incomplete answer if the decisive evidence sits buried among many other passages.

This lesson distinguishes ranking from context ordering, explains position bias, presents strategies for organizing evidence, and shows how to evaluate them in a Spring AI pipeline. The goal is to help the model use critical information properly while preserving relationships between passages and citation traceability.

## 1. Ranking and Context Ordering Are Two Different Decisions

After retrieval, the system typically holds a list of chunks ranked by similarity, keyword score, or reranker score. The rank indicates which chunk is judged more suitable for the question. When inserting chunks into the prompt, the application must also decide their order of appearance.

The two decisions are related but not identical:

- **Ranking:** selecting and prioritizing candidates based on suitability, source quality, scope, and evidence.
- **Ordering:** arranging the selected chunks in context by token position as the model will read them.

For example, retrieval returns 5 chunks in descending relevance order: A, B, C, D, E. If placed straight into the prompt in this order, A sits at the start and E sits at the end; C sits in the middle. If the decisive evidence resides in C, the model may not use it as effectively as passages at the start or end, depending on the model and context length.

Do not assume the highest-ranked chunk must always sit at the start of the prompt or that every chunk must stay strictly in score order. Choose an ordering strategy based on question type, context length, document structure, and evaluation results on the actual model.

## 2. The Lost-in-the-Middle Phenomenon

Lost in the middle describes the tendency of some models handling long contexts to utilize information near the start or end of the context better than information in the middle region. This phenomenon has been observed in tasks requiring finding and using information from multiple positions in the input.

Consider a context composed of multiple passages:

```text
Start of context  : Evidence A
                    Evidence B
Middle of context : Evidence C  <-- critical detail may be missed
                    Evidence D
End of context    : Evidence E
Question/request  : ...
```

If the answer depends on Evidence C, the model may focus more on A or E and skip C. The result may omit a condition, confuse a version, or use only part of the evidence.

### 2.1. Why Does It Happen?

Several factors can contribute:

- **Position bias:** the position of information within the token sequence affects the model's ability to attend to and use that information.
- **Overly long context:** the more content there is, the more the model must spread processing capacity across many passages.
- **Noise and repetition:** near-similar passages can compete for attention against essential details.
- **Weak structure:** missing headings, source labels, or passage boundaries make it harder for the model to tell which passage answers which facet.
- **Interdependent information:** one passage holds a general rule and another holds an exception; if either is missed, the conclusion becomes wrong.
- **Distance between question and evidence:** the model must connect a requirement in one location with information buried deep in the context.

Not all models or tasks exhibit this phenomenon equally. Context length, architecture, training, prompt, data formatting, and the question can all alter the degree of position bias. Treat this as a risk to measure on your actual configuration rather than a fixed rule that every model always ignores the middle.

### 2.2. Context Capacity Does Not Equal Context Utilization

A chat model may support a huge context window, yet that does not guarantee it exploits every position with equal quality. The context window is a technical input limit; effective context is the amount of information the model can reliably use for a specific task.

Sending more chunks does not automatically improve answers. A long context can:

- Increase input tokens and cost.
- Increase latency.
- Introduce duplicate or conflicting documents.
- Push decisive evidence into the middle region.
- Make it harder for the model to track relationships across conditions.

Select enough context to support the answer instead of filling the entire token limit merely because the model allows it.

## 3. Example: Middle Evidence Being Missed

Suppose a user asks:

"How long does the production log retention policy specify, and are there any exceptions for data containing transaction IDs?"

Retrieval finds these passages:

| Chunk | Content | Role |
|---|---|---|
| A | Overview of the data retention policy | General background |
| B | Production application logs are retained for 45 days | Evidence on retention period |
| C | Logs containing transaction IDs must strip identifier fields before storage | Critical condition |
| D | Backup and recovery procedure | Indirectly related content |
| E | Definition of application logs | Supplementary context |

If context is sorted by relevance and C sits in the middle among long passages, the model may answer "45 days" correctly while missing the condition for handling transaction IDs. This incomplete answer can still sound plausible.

This is not necessarily a retrieval failure: chunk C was found. The problem may lie in context packing or generation. Log the raw retrieval list, actual context order, and answer to pinpoint where the information was dropped.

Another way to organize this is grouping B and C into an evidence cluster for retention period and exceptions, placing this cluster in an easily utilized position while retaining source labels and locations. However, measure whether that ordering improves results on the model in use.

## 4. Context Ordering Strategies

There is no single ordering best for every question. Common strategies can be tested as follows.

### 4.1. Descending Relevance

Put the highest-ranked chunk at the start, then descend.

```text
C1 (highest relevance)
C2
C3
C4
C5 (lower relevance)
```

Advantages:

- The evidence judged most suitable appears early.
- Easy to implement and explain.
- Fits well when context is short and top results directly support the question.

Limitations:

- Important lower-ranked chunks may land in the middle.
- If context is long, trailing positions may hold weaker results.
- Does not prevent multiple chunks from one source from dominating the top.

This is a good baseline for comparison, not a universally optimal default strategy.

### 4.2. Ascending Relevance

Put less suitable chunks first and the highest-ranked chunk at the end.

```text
C5 (lower relevance)
C4
C3
C2
C1 (highest relevance)
```

This can leverage end-position recency in some models, yet puts weaker evidence upfront where it may distract. If the prompt places the question immediately after the context, the last chunk may benefit from proximity to the question; verify this rather than assuming it.

Do not reverse order merely assuming "the end always gets the most attention". Results depend on the model, template, and how instructions are laid out.

### 4.3. Placing Key Evidence at the Start and End

You can place critical pieces of evidence in more accessible positions while grouping supplementary evidence in the middle. For example:

```text
Start:  Most important direct evidence
Middle: Conditions, explanations, and supplementary sources
End:    Confirming evidence or critical exceptions
```

This helps when the answer requires synthesizing multiple facets. However, never duplicate the exact same passage at both the start and end merely for emphasis. Repetition inflates tokens, confuses citations, and can make the model treat one piece of evidence as multiple independent confirmations.

If key evidence is needed at the end, use another genuinely complementary chunk or a faithful summary pointing back to original sources.

### 4.4. Grouping by Question Facet

For multi-part questions, divide evidence into groups by facet:

- General rules.
- Applicability conditions.
- Exceptions.
- Deadlines or figures.
- Versions and scope.
- Confirming evidence.

Within each group, preserve meaningful order and add clear labels. This helps the model recognize relationships between passages and reduces the risk of omitting a facet.

Do not group solely by source name if the question requires topic-based synthesis. One document can address multiple facets, and one facet can be supported by multiple sources.

### 4.5. Preserving Original Document Order for Structure-Dependent Context

Some content needs its natural sequence preserved:

- Steps in a procedure.
- Clauses and their accompanying exceptions.
- Definitions before terms are used.
- Tables with footnotes and units.
- Chronological events.
- Consecutive chunks of the same section.

In these cases, sorting purely by independent scores can break relationships. Group related chunks, preserve document order within the group, and place the group at an appropriate position in context.

### 4.6. Interleaving Relevant Sources

If multiple independent sources support the answer, results can be interleaved instead of placing all chunks from one source consecutively. This prevents one source from occupying a long stretch of context.

However, source diversity is not an end in itself. If a question asks for deep analysis of an authoritative specification, interleaving less authoritative references can degrade accuracy. Preserve priority for authoritative sources and interleave only when sources genuinely contribute complementary evidence.

## 5. Rank Evidence First, Order Context Second

A pipeline should separate these steps:

1. **Retrieval:** find a sufficiently broad candidate set.
2. **Reranking:** re-evaluate each chunk's fit.
3. **Evidence validation:** check permissions, source, version, and supporting capability.
4. **Deduplication/diversification:** remove duplicates and cap dominance by a single source when needed.
5. **Context packing:** select and order chunks according to an appropriate strategy.
6. **Generation:** send the organized context to the chat model.

Reranker scores help decide which chunks are selected, but should not be treated as an indicator of optimal position in context. A high-relevance chunk may need to sit next to the passage containing its exception or definition to preserve exact meaning.

### 5.1. Do Not Rank Solely by Similarity

A similarity score reflects embedding proximity under a metric, not correctness, completeness, or authority. When selecting evidence, also consider:

- Matching entity, product, and environment.
- Currently effective version.
- Authoritative source.
- Whether the passage directly supports the claim.
- Whether related conditions or exceptions exist.
- Whether neighboring chunks are needed for full comprehension.

If multiple retrievers produce scores on different scales, combine ranks using an appropriate method such as rank fusion before deciding placement. Never compare cosine scores directly with BM25 or reranker scores without a verified normalization method.

### 5.2. Keeping Evidence Bundles Together

An answer often requires multiple interrelated chunks. Instead of treating every chunk as an independent unit, form evidence groups:

- Chunk containing the rule.
- Chunk containing the exception.
- Chunk containing definitions or conditions.
- Chunk containing the confirming source.

Keep chunks in the same group adjacent in context so the model links them easily. A group should also carry its own list of citation IDs so every claim maps back to the right source.

If two chunks conflict, do not place them side-by-side and let the model pick arbitrarily without rules. Check effective dates, authority, and scope; if unresolvable, state the conflict clearly.

## 6. Context Packing by Token Budget

After selecting evidence, the application must decide how much content fits into the prompt. The context budget must reserve space for system instructions, the question, conversation history, source metadata, and the reply.

A general calculation:

```text
context_budget =
    model_context_limit
    - system_and_developer_tokens
    - conversation_tokens
    - question_tokens
    - reserved_output_tokens
    - safety_margin
```

These components should be estimated using the model's tokenizer or an equivalent mechanism. Do not use character count as an exact proxy for token count.

### 6.1. Selecting by Value per Token

If a chunk is long yet supports only a minor detail, a shorter passage with the same evidence can be preferred. However, compressing or trimming passages must preserve conditions and exceptions.

A chunk can be weighed by factors such as:

- Relevance to the question.
- Degree of direct support.
- Independence or complementarity relative to already selected chunks.
- Source authority and validity.
- Required token count.
- Role in an evidence bundle.

Do not rely on an arbitrary scoring formula as the final decision without evaluation. The goal is maximizing evidence coverage within budget, not merely maximizing chunk count or raw scores.

### 6.2. Avoid Splitting Chunks Where Meaning Is Lost

If a chunk exceeds the budget, never cut arbitrarily mid-sentence, mid-table, or mid-condition. You can:

- Select sub-passages along sentence or section boundaries.
- Keep headings and table headers.
- Keep conditional clauses together with the statements they constrain.
- Retain original source and location for the shortened passage.
- Omit irrelevant parts while recording what was omitted if auditing is needed.

Model-generated summaries must also be checked because they can drop negations or exceptions. For decisive evidence, keeping verbatim excerpts is usually easier to verify.

## 7. Preserving Relationships and Citations When Reordering

Reordering context must never lose provenance or alter semantic relationships.

Each passage should carry a stable citation ID, such as `[E1]`, along with metadata:

- `document_id` and `chunk_id`.
- Source name, version, and effective status.
- Original page, section, or location.
- Evidence group ID when multiple passages relate.
- Retrieval rank and post-packing context position.

Context example:

```text
[E1] Group: Retention period
Source: Retention Policy, version 4, section 3.2
Content: Production application logs are retained for 45 days.

[E2] Group: Exception
Source: Retention Policy, version 4, section 3.3
Content: Logs containing transaction IDs must have identifier fields stripped before storage.

[E3] Group: Scope
Source: Deployment Guide, version 2, section 5
Content: The rule applies to centrally managed production clusters.
```

The model can cite `[E1]` for the retention period, `[E2]` for the exception, and `[E3]` for the scope. The application maps these IDs back to original documents after generation.

Never let the model invent page numbers, URLs, or source names. A citation ID is valid only if it belongs to the evidence set actually injected into the prompt. If context compression creates a new passage, keep a mapping from the compressed passage back to the original chunks.

## 8. Applying Ordering in a Spring AI Pipeline

Spring AI provides `Document` to represent content and metadata, `VectorStore` for retrieval, and `ChatClient` to invoke chat models. An application can organize a dedicated context-packing step after retrieval or use version-appropriate retrieval augmentation components.

The example below illustrates a ranked result type and an ordering function before prompt construction. The record and packing algorithm are application-defined logic:

```java
public record RankedEvidence(
        Document document,
        double relevance,
        String evidenceGroup,
        int originalRank,
        int tokenEstimate) {
}

public List<RankedEvidence> orderEvidence(
        List<RankedEvidence> ranked,
        int maxTokens) {

    List<RankedEvidence> ordered = new ArrayList<>(ranked);

    // Baseline example: group evidence by facet,
    // then preserve initial rank within each group.
    ordered.sort(
            Comparator.comparing(RankedEvidence::evidenceGroup)
                    .thenComparingInt(RankedEvidence::originalRank));

    List<RankedEvidence> selected = new ArrayList<>();
    int usedTokens = 0;

    for (RankedEvidence evidence : ordered) {
        if (usedTokens + evidence.tokenEstimate() > maxTokens) {
            continue;
        }

        selected.add(evidence);
        usedTokens += evidence.tokenEstimate();
    }

    return List.copyOf(selected);
}
```

The example only illustrates grouping and budget capping. In a real application, do not sort by group name alphabetically as a final quality policy. Determine group ordering from the question, keep dependent passages close together, and avoid skipping a conditional chunk simply because of budget overflow. You can use an evidence-bundle-aware greedy strategy or select by facet coverage.

After producing the final list, build the prompt with source labels:

```java
String evidenceContext = selected.stream()
        .map(item -> formatWithCitation(item.document()))
        .collect(Collectors.joining("\n\n"));

String answer = chatClient.prompt()
        .system("""
            Answer based on the provided evidence.
            Cite the citation ID for each important claim.
            State clearly when evidence is missing or conflicts exist.
            """)
        .user("""
            Question:
            %s

            Reference documents:
            %s
            """.formatted(question, evidenceContext))
        .call()
        .content();
```

`formatWithCitation` is an application component. Ensure citation metadata is preserved when building context. Exact `ChatClient` calls and retrieval APIs must be verified against the Spring AI version in use.

With the default `QuestionAnswerAdvisor`, the advisor may retrieve and inject documents into the prompt directly. When exact control over ordering, source caps, evidence grouping, or token packing is needed, place the logic in a custom retriever or post-retrieval pipeline before context reaches the model. Do not apply ordering after the advisor has already built the prompt, as input order is already fixed at that point.

## 9. Evaluating Position Bias Experimentally

Do not choose an ordering by intuition alone. Build a benchmark to test the same evidence set at different positions.

### 9.1. Position Permutation Experiments

For each question, fix the selected chunk set and vary only the order. Compare:

- A: descending relevance.
- B: ascending relevance.
- C: key evidence at the start and confirmation at the end.
- D: grouped by question facet.
- E: preserved document or chronological order.
- F: ordering chosen by the context packer.

Keep the chat model, prompt, token budget, chunk content, and generation parameters identical across branches. If the model is stochastic, repeat runs sufficiently and record configurations.

### 9.2. Measuring Effectiveness by Position

You can build test variants where the same piece of evidence is placed at the start, middle, and end of context, then measure:

- **Evidence utilization:** did the model use the evidence in its answer?
- **Answer correctness:** does the answer match the reference answer?
- **Citation coverage:** do required claims carry citations?
- **Citation accuracy:** does each citation actually support its claim?
- **Facet coverage:** are all facets of the question answered completely?
- **Position sensitivity:** how much does the outcome change when only evidence position changes?
- **Latency/cost:** does ordering alter token counts or cost?

One way to measure position sensitivity is taking the spread between the best and worst scores when the same evidence is placed across test positions. Measure separately by model, context length, and question type. Do not collapse results across different models into a single conclusion when position and context distributions differ.

### 9.3. Dividing Context into Regions

For analysis, chunk positions can be split into three relative regions:

| Region | How to define | What to check |
|---|---|---|
| Start | Leading portion of the evidence sequence | Does the model favor early-appearing information? |
| Middle | Central region by token count | Is evidence utilized less often? |
| End | Trailing portion before the question or next instruction | Does the model leverage information near the end? |

Use actual token counts to determine position rather than just counting chunks. A 1,000-token chunk and a 100-token chunk affect the position of subsequent evidence very differently.

### 9.4. Evaluating by Question Type

Include these groups:

- Single-fact lookup questions.
- Multi-passage synthesis questions.
- Questions with conditions and exceptions.
- Multi-source comparison questions.
- Chronological sequence questions.
- Questions with conflicting evidence.
- Questions lacking sufficient evidence.

Relevance-based ordering may work well for simple lookups yet fail for questions requiring procedural order. Benchmark results should be analyzed per category instead of relying solely on an overall average.

## 10. Mistakes to Avoid

| Mistake | Consequence | Fix |
|---|---|---|
| Assuming top-scored chunk must always come first | Can push conditional evidence into the middle or end | Evaluate ordering per task and model |
| Reversing all results without measuring | Can put weak content upfront | Compare multiple strategies on the same benchmark |
| Repeating verbatim evidence at start and end | Inflates tokens, causes confusion over independent sources | Use evidence groups and clear citations; never duplicate arbitrarily |
| Ordering chunks independently and breaking links | Conditions or exceptions get separated from rules | Keep evidence bundles and structural order |
| Filling the entire context window | Noise, cost, and position bias increase | Select context by evidence and token budget |
| Over-compressing | Loses negations, numbers, or exceptions | Verify compressed text and preserve originals |
| Counting multiple chunks from one document as independent confirmations | Overestimates consensus | Count independent content sources |
| Reordering while dropping citation mappings | Unable to verify answers | Preserve citation IDs and metadata end-to-end |
| Measuring only retrieval scores | Misses the model dropping evidence from the middle of context | Evaluate answers and citations end-to-end |

## 11. Observing Context in Operations

To investigate answers that omit details, log the context structure actually sent to the model. Saving only retrieval top-k is insufficient because packing can change order or drop chunks.

Fields to observe:

- Question ID and correlation ID.
- Chunk ID, source, and initial retrieval rank.
- Retrieval/reranker score and metric name.
- Start/end token position after context packing.
- Evidence group and ordering rationale.
- Chunks dropped due to token budget or caps.
- Total context tokens and conversation history length.
- Model version, prompt, and ordering strategy.
- Generated citations and validation outcomes.

Metrics to track:

- Rate of answers missing a facet even though the chunk was present in context.
- Citation coverage by chunk position.
- Proportion of critical evidence landing in the middle region.
- Context utilization by number of chunks cited or confirmed as used.
- Answer correctness by context length and ordering strategy.
- Latency and token cost per strategy.

Do not log full sensitive content unless necessary. Use chunk IDs, token positions, minimal metadata, or redacted records; restrict access and log retention per application policy.

## 12. Controlled Ordering Implementation Workflow

Ordering refinement can be structured in these steps:

1. Retain the raw retrieval list and original ranks.
2. Rerank and verify source, scope, version, and access permissions.
3. Identify question facets and required evidence per facet.
4. Group dependent chunks into evidence bundles.
5. Deduplicate while preserving conditions and exceptions.
6. Select an evidence set within the token budget.
7. Order according to a benchmarked strategy.
8. Format context with clear headings, citation IDs, and boundaries.
9. Invoke the chat model and validate citations/answers.
10. Record token positions and outcomes to refine the strategy.

For simple questions, descending relevance ordering can serve as a baseline. For synthesis questions, group evidence by facet and keep supporting passages adjacent. For procedural or event documents, preserve structural or chronological order. For long contexts, test position sensitivity and avoid including passages that do not contribute to the answer.

## 13. Pre-Send Context Checklist for Chat Model

- [ ] Distinguished ranking from ordering.
- [ ] Chunks checked for source, version, scope, and access permissions.
- [ ] Direct evidence, conditions, and exceptions identified.
- [ ] Dependent chunks kept together or in proper structural order.
- [ ] No duplicate sources or redundant chunks wasting budget.
- [ ] Context fits token budget accounting for prompt and output.
- [ ] Ordering strategy evaluated on the target model and real tasks.
- [ ] Citation IDs and source metadata preserved after ordering.
- [ ] Exact order and token positions sent to the model are reproducible.
- [ ] Answers evaluated for correctness, completeness, and citation accuracy.

Document ordering is part of RAG quality. Retrieval may find the right evidence yet context packing can still cause the model to miss information in the middle, especially with long contexts and repetitive passages. By separating ranking, evidence grouping, and ordering, keeping inter-chunk relationships intact, controlling the token budget, and measuring position sensitivity, a Spring AI application can supply more usable context and reduce the risk of answers omitting critical conditions or exceptions.
