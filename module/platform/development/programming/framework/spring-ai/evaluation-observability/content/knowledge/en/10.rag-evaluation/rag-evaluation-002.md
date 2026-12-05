# Recording the Exact Documents That Entered the Model Request in RAG

> **Chapter:** RAG Evaluation  
> **Module scope:** `SPRING_AI_EVALUATION_OBSERVABILITY` — evaluating Spring AI application quality using datasets, relevance/fact-checking criteria, RAG testing, and tool calling; combining metrics, traces, tokens, cost, and latency to detect regressions when changing prompts, models, or pipelines.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish between **retrieved documents**, **documents selected for context assembly**, and **content actually present in the request sent to the model**.
2. Design a traceable **context manifest** record: which document/chunk, in what order, which version, and what content was inserted into each model call.
3. Identify appropriate recording points when using Spring AI `VectorStore`, `ChatClient`, advisors, prompt templates, or tool calling.
4. Distinguish evidence placed into the prompt from evidence properly used by the model when answering; use recorded data for RAG evaluation and failure investigation.
5. Correlate evidence with `trace_id`, `request_id`, prompt/model versions, tokens, latency, and cost while keeping sensitive information controlled.

## 1. Why Must We Record the **Exact** Documents That Entered the Prompt?

In a Retrieval-Augmented Generation (RAG) application, at least three lists are easily conflated:

- **Retrieved candidates:** the results returned by the search engine, e.g., 20 chunks from a vector database.
- **Selected/context candidates:** the chunks remaining after access control filtering, deduplication, reranking, `topK` limits, compression, or token budget truncation.
- **Final model context:** the exact text segments that actually appear in the *messages/prompt* passed to the model invocation layer on each call.

If the system only logs the documents returned by `VectorStore.similaritySearch(...)`, you cannot conclude that those documents entered the LLM call. A chunk may be dropped during reranking, shortened, truncated due to token limits, or reformatted. When a prompt spans multiple steps, the model may receive different contexts on different calls.

```mermaid
flowchart TD
    Q["Question"] --> R["Retriever: find candidates"]
    R --> C1["Log candidates + rank"]
    R --> F["ACL/filter + rerank + dedup"]
    F --> B["Chunk selection + token budget"]
    B --> T["Template/advisor: build messages"]
    T --> P["Final request at ChatModel boundary"]
    P --> M["Provider/model"]
    M --> A["Answer"]
    B --> C2["Manifest of selected chunks"]
    P --> C3["Record actual context in messages"]
    A --> E["Evaluate answer and citations"]
    C3 --> E
```

**Principle:** The retrieval event tells you *what information the system had the opportunity to provide*; the context record at the model boundary tells you *what evidence the application actually provided*. When testing groundedness/faithfulness, you must use the **context at the model boundary** as the reference baseline.

### Example of Misleading Conclusions When Logging Only Retrieval

Suppose a company has three hypothetical documents:

| ID | Document Content |
| --- | --- |
| `D01#c2` | “Travel requests must be submitted **3 business days** in advance.” |
| `D02#c1` | “The **department head** is the person who approves the request.” |
| `D07#c4` | “Maximum lunch allowance is 150,000 VND.” |

A user asks: “How far in advance must a travel request be submitted, and who approves it?”

| Stage | Observed Documents / Content |
| --- | --- |
| Search candidates | `[D01#c2, D07#c4, D02#c1]` |
| After filtering and context limit | `[D01#c2, D02#c1]` |
| Actual sent prompt | `D01#c2` is complete; `D02#c1` is truncated after “The department head…” |
| Answer | “Submit 3 business days in advance; HR approves.” |

Simply recording the two IDs `D01` and `D02` can lead a tester to think the model received full evidence about the approver. To know whether the model had sufficient evidence, you need to record the **post-transformation text**, **order**, **position in the prompt**, and **truncation indicator**. When raw text cannot be stored due to security policies, you must keep verifiable traces, such as a digest of the final block, a version record, and an access-controlled evidence store.

## 2. What Does “Entered the Model Request” Mean Precisely?

In Spring AI, a pipeline may use `VectorStore` to retrieve `Document`s, `ChatClient` or `ChatModel` to invoke the LLM, advisors to inject context, memory to add conversation history, and tool calling to execute tools. There is no single logging point that fits every architecture.

You must specify the **observation boundary** of each record:

| Measurement Point | What Can Be Recorded? | What Cannot Be Proven? |
| --- | --- | --- |
| **After retrieval** | Hits, IDs, ranks, search scores, metadata | Whether hits made it into the prompt |
| **After selection/context step** | Chunks intended for insertion, order, length, truncated chunks | Whether downstream advisors or templates altered/dropped content |
| **Immediately before `ChatModel.call`** | `Prompt`/messages the application hands to the model layer | Whether the provider SDK reshaped the payload or the server processed it internally |
| **Payload sent from the provider adapter** (if an authorized recording hook exists) | Messages/content actually sent over the network by the adapter | How the provider processed or attended to all tokens during inference |
| **Response from the model** | Answer content, usage, latency, errors | Which sources the model relied on during reasoning |

Therefore, operational documentation should state precisely: “**appeared in the prompt passed to `ChatModel`**” or “**was present in the payload sent to the provider**,” depending on where instrumentation is placed. Never claim “the model definitely read and used document D01” based solely on prompt logs.

A system may call the model multiple times for the same question, for example: (1) rewrite the query, (2) generate the answer, (3) verify the answer. **Each model call must have its own `call_id` and its own context list.** Do not combine a single aggregated document set for the entire request, as this obscures the evidence each individual call actually received.

## 3. Context Manifest: What Information Must Be Recorded?

A manifest is a structured record describing the provenance, order, and state of the segments inserted into a request. At a minimum, it should contain:

| Field | Meaning |
| --- | --- |
| `request_id`, `trace_id`, `call_id` | Links the user question, execution trace, and exact model call |
| `pipeline_version`, `prompt_version`, `model_id` | Reproduces the configuration during re-evaluation |
| `corpus_version`, `index_version` | Confirms the data source and retrieval index |
| `source_document_id`, `chunk_id` | Stable identifiers of the source document and the chunk used |
| `source_revision` | Document-specific revision, avoiding confusion between old and new versions |
| `position`, `message_role`, `citation_marker` | Appearance order, message containing the evidence, and source marker shown in the prompt |
| `inserted_text_digest`, `inserted_char_count` | Fingerprint and length of the **final inserted block**, after all truncation/editing |
| `truncated`, `transformation` | Whether it was truncated/summarized/normalized and what transformations occurred |
| `prompt_digest`, `input_token_count` | Fingerprint of the logical prompt and token usage, if provided |
| `recording_boundary`, `recording_state` | Instrumentation point and state: attempted/sent/completed/failed |

Points requiring special attention:

1. **IDs do not substitute for content.** Even with the same `chunk_id`, if the corpus changed or a filter stripped an important sentence, the two prompts are materially different.
2. **Digests must be computed on the *post-transformation* content.** A digest of the raw `Document.getText()` does not prove the inserted segment matched that raw text.
3. **Order matters.** Two prompts containing the same documents in different orders can produce different results.
4. **Non-vector-search context must also be recorded.** For example, context from SQL, documents returned by tools, conversation history, or data added by an advisor after retrieval.
5. **A digest does not replace a snapshot when content auditing is required.** Hashes verify equality or difference; reproducing content requires a protected snapshot or an immutable data store capable of fetching the exact revision.

Example manifest for an answer-generation call:

```json
{
  "request_id": "req-208",
  "trace_id": "trace-example-208",
  "call_id": "call-208-answer-1",
  "call_purpose": "answer_generation",
  "pipeline_version": "rag-v5",
  "prompt_version": "answer-v3",
  "model_id": "model-a",
  "corpus_version": "travel-policy-v3",
  "recording_boundary": "application_chatmodel_input",
  "recording_state": "attempted",
  "candidate_ids": ["D01#c2", "D07#c4", "D02#c1"],
  "included_context": [
    {
      "position": 1,
      "message_role": "user",
      "source_document_id": "D01",
      "chunk_id": "D01#c2",
      "source_revision": "3",
      "citation_marker": "1",
      "inserted_text_digest": "sha256:<hex-digest-of-final-block>",
      "inserted_char_count": 91,
      "truncated": false
    },
    {
      "position": 2,
      "message_role": "user",
      "source_document_id": "D02",
      "chunk_id": "D02#c1",
      "source_revision": "3",
      "citation_marker": "2",
      "inserted_text_digest": "sha256:<hex-digest-of-final-block>",
      "inserted_char_count": 56,
      "truncated": true
    }
  ],
  "prompt_digest": "sha256:<hex-digest-of-logical-prompt>"
}
```

The IDs, versions, character counts, and digests in the JSON above **only illustrate structure**. In a real program, digests must be computed from the UTF-8 bytes of the final block/prompt; placeholders must not be stored. `recording_state = attempted` only means the application prepared to send the prompt—it **does not confirm the provider received it**.

## 4. Recording Workflow at Each Pipeline Boundary

### Step 1 — Generate IDs for the Request and Each Model Call

As soon as a question arrives, create a `request_id` and propagate it through retrieval, context assembly, and generation. Each model call adds a `call_id` and `call_purpose`, such as `rewrite_query`, `answer_generation`, or `answer_verification`. When distributed tracing is active, attach them to the corresponding span/trace.

### Step 2 — Record Candidates Before Transformation

Immediately after retrieval, record the list of `chunk_id`, `source_document_id`, rank, version metadata, source type, and result count. Similarity scores are only meaningful within the context of the corresponding search method and scale; do not treat these scores as probabilities of correctness.

In systems with per-user or per-organization access control, enforce permissions before sending context to the model. Logs and traces must obey separate access controls and must not expose metadata from unauthorized documents in a shared observability system.

### Step 3 — Record Transformations

For each operation such as reranking, filtering, deduplication, chunk merging, compression, or truncation, add a record showing inputs, outputs, and reasons for keeping or dropping items. For example:

```text
retrieval          D01#c2, D07#c4, D02#c1, D08#c1
access_filter      D01#c2, D07#c4, D02#c1
rerank             D01#c2, D02#c1, D07#c4
context_selection  D01#c2, D02#c1
token_budget       D01#c2(full), D02#c1(truncated)
prompt_insertion   [1]=D01#c2, [2]=D02#c1
```

If multiple chunks are merged into a summary block, the manifest must record **the provenance of the synthesized block**, plus the digest of the inserted summary. You cannot treat the digest of the original documents as the digest of the summarized text.

### Step 4 — Record *Last* at the Model Boundary

Only after building the final **system/user/assistant/tool messages** (in pipelines that use those message types) can you confirm the context actually passed into the call. Record:

- Final evidence content, order, and position (which may be an encrypted/access-controlled snapshot).
- Digest of each block and of the entire prompt/messages using a consistent serialization rule.
- Template, advisor, and model versions; timestamp; list of tool messages if present.

When using `ChatClient` with advisors that automatically inject retrieval/context, logging at the `prompt().user(...)` call site is usually **too early**. You must instrument **after the last advisor and before `ChatModel`**, or at the provider adapter if you genuinely need the network payload. Extension points, API names, and advisor ordering depend on the Spring AI version.

### Step 5 — Record Call State and Outcome

Distinguish between:

| State | Meaning |
| --- | --- |
| `attempted` | The application built the prompt and initiated the send workflow |
| `sent` | The adapter confirmed dispatching the request (if instrumented) |
| `completed` | A successful response was received; log usage/latency if available |
| `failed` | Timeout, network error, provider error, or policy block |
| `retried` | An additional attempt occurred: each attempt needs its own ID or sequence number |

This allows you to distinguish **model call failures** from **quality evaluation failures** when you see a non-empty manifest with no answer. On retries, do not assume every attempt uses the exact same payload, especially when timestamps or tool data are updated.

## 5. Java Example with Spring AI: Controlling Context Inserted into the Prompt

A clear way to verify context is to explicitly construct the final prompt and write the manifest **from the exact strings concatenated into the prompt**, rather than logging `Document` objects before truncation. The example below uses `VectorStore`, `ChatModel`, `SearchRequest`, `Prompt`, `SystemMessage`, and `UserMessage` following common Spring AI API patterns. Imports and constructors may need adjustment depending on your actual version.

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.ArrayList;
import java.util.HexFormat;
import java.util.List;
import java.util.function.Consumer;

import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

public final class AuditedRagService {
    public record Evidence(
            int position, String chunkId,
            String finalBlockSha256, int finalBlockChars, boolean truncated) {}

    public record PromptManifest(
            String requestId, String callId, String boundary,
            String logicalPromptSha256, List<Evidence> evidence) {}

    private final VectorStore vectorStore;
    private final ChatModel chatModel;
    private final Consumer<PromptManifest> auditSink;

    public AuditedRagService(
            VectorStore vectorStore,
            ChatModel chatModel,
            Consumer<PromptManifest> auditSink) {
        this.vectorStore = vectorStore;
        this.chatModel = chatModel;
        this.auditSink = auditSink;
    }

    public String answer(String requestId, String question) {
        List<Document> candidates = vectorStore.similaritySearch(
                SearchRequest.builder().query(question).topK(5).build());

        // Pipeline illustration: keep at most 3 chunks, max 800 characters per chunk.
        // In practice: apply authorization, reranking, deduplication, and token budget before this step.
        List<String> finalBlocks = new ArrayList<>();
        List<Evidence> included = new ArrayList<>();
        int position = 1;

        for (Document candidate : candidates) {
            if (position > 3) break;
            String original = candidate.getText();
            if (original == null || original.isBlank()) continue;

            String normalized = original.strip();
            boolean truncated = normalized.length() > 800;
            String inserted = truncated ? normalized.substring(0, 800) : normalized;
            String block = "[" + position + ": " + candidate.getId()
                    + "]\n" + inserted;

            finalBlocks.add(block);
            included.add(new Evidence(position, candidate.getId(),
                    sha256(block), block.length(), truncated));
            position++;
        }

        String system = "Answer only based on the provided context. "
                + "State clearly if evidence is missing. Cite [number] when stating facts.";
        String user = "Context:\n"
                + String.join("\n\n", finalBlocks)
                + "\n\nQuestion:\n" + question;

        // Exactly these two messages are passed to ChatModel in this example.
        Prompt outgoingPrompt = new Prompt(List.of(
                new SystemMessage(system), new UserMessage(user)));

        // Fingerprint computed after concatenating blocks into the user message.
        // This is the manifest of the LOGICAL INPUT at the ChatModel boundary,
        // not proof that the provider received it.
        String logicalPrompt = "SYSTEM\n" + system + "\nUSER\n" + user;
        PromptManifest manifest = new PromptManifest(
                requestId, requestId + "-answer-1",
                "application_chatmodel_input",
                sha256(logicalPrompt), List.copyOf(included));
        auditSink.accept(manifest);

        return chatModel.call(outgoingPrompt)
                .getResult().getOutput().getText();
    }

    private static String sha256(String input) {
        try {
            byte[] digest = MessageDigest.getInstance("SHA-256")
                    .digest(input.getBytes(StandardCharsets.UTF_8));
            return HexFormat.of().formatHex(digest);
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException("SHA-256 is not available", e);
        }
    }
}
```

**Intentional limitations of this example:**

- This is a **direct** pipeline calling `ChatModel`, with no advisors injecting content after prompt construction. If another advisor or agent transforms the prompt, move the recording point **after** the final transformation.
- `substring(0, 800)` only illustrates truncation; production applications must use a model-appropriate tokenizer/token counter, avoid splitting Unicode characters, and preserve essential evidence units.
- `candidate.getId()` is only useful if mapped to a stable `source_document_id`, `chunk_id`, and revision; IDs regenerated on every re-index will break regression comparisons.
- `logicalPromptSha256` is computed by logically serializing the two messages under a custom convention. It is **not a byte-for-byte digest of the JSON request sent to the provider**.
- `auditSink` illustrates a persistence interface without durable storage, encryption, access control, retries, or error reporting. In systems with mandatory auditing, define explicitly whether model calls may proceed if recording fails.
- The example records `attempted` implicitly; in production, track sent/completed/failed states around the `ChatModel` call.

### If Using Advisors for RAG

In Spring AI architectures that use retrieval advisors (e.g., an advisor querying a vector store and injecting snippets into the user message), logging right after `similaritySearch` outside the advisor **does not cover** the data the advisor actually adds. Conceptual approach:

1. Capture the document list at the retrieval layer if you want to measure retrieval.
2. Track context reduction/synthesis steps inside the pipeline.
3. Observe the **prompt/messages object immediately before the model call** after the advisor chain.
4. Write the manifest by linking source-tagged segments into the final content; verify in practice that citation markers remain in the message.

For each Spring AI version, check the API, execution order, and interception capabilities of the corresponding advisors/callbacks. Never assume an arbitrary logging advisor always runs last or sees the same payload as the provider request.

## 6. Linking Sources to Each Claim in the Answer

The goal of a manifest is not merely logging. It provides baseline data for two distinct kinds of scoring:

| Check | Input Used | Question Answered |
| --- | --- | --- |
| **Retrieval recall/precision** | Golden relevant IDs + retrieval candidates list | Did the retriever find the right and complete evidence? |
| **Context coverage** | Golden relevant IDs + IDs/evidence actually present in prompt | Was the model supplied with all necessary information? |
| **Groundedness / faithfulness** | Actual sent context content + each claim in the answer | Are there any claims unsupported by the context? |
| **Citation accuracy** | Mapping citation marker → final context block + cited sentence | Does the citation actually prove the claim? |
| **Factual correctness** | Answer + independent ground-truth source/verified answer | Is the content factually accurate / using the required revision? |

Suppose the model answers:

> “Employees submit **3 business days** in advance [1]; the **department head** approves [2].”

The manifest shows `[1]` maps to `D01#c2` and `[2]` maps to `D02#c1`. You must inspect the **actual inserted text** in each block:

- If block `[2]` retains the full sentence about the department head: the answer is grounded.
- If block `[2]` was truncated to only “The department head…” without the verb “approves”: that citation **is insufficient to prove** the claim; you cannot rely on the original document's ID to score groundedness.
- If the answer cites `[3]` when there is no block `[3]` in the outgoing prompt: that is a citation error, even if the answer content happens to be correct.

**Note:** Context coverage and retrieval recall do not necessarily match. The retriever may find full evidence while prompt assembly drops part of it, lowering context coverage. Conversely, the context may include facts from SQL or another tool that the vector search list never recorded; in that case, declare the source and scoring rules explicitly.

### A Record Linking Evidence and Answer

```json
{
  "call_id": "call-208-answer-1",
  "answer_id": "answer-208",
  "claims": [
    {
      "text": "Submit 3 business days in advance",
      "citation_markers": ["1"],
      "supported_by_final_context": true
    },
    {
      "text": "Department head approves",
      "citation_markers": ["2"],
      "supported_by_final_context": false,
      "reason": "Block [2] in the prompt was truncated and lacked the approval detail"
    }
  ]
}
```

The `supported_by_final_context` flag is the outcome of **evaluating against the final evidence**, not a property inferred automatically from the presence of a citation marker.

## 7. Complex Cases: Multi-Turn Conversations and Tool Calling

A Spring AI application with memory and tools may go through a sequence like:

```text
call-1: Model receives question + history → decides to call tool searchPolicies
tool-1: searchPolicies returns D01, D02, D07
call-2: Model receives tool result + history → drafts answer
tool-2: fetchPolicyRevision returns an updated revision of D02
call-3: Model receives additional tool result → updates final answer
```

Each call has a different message snapshot:

- `call-1` cannot be evaluated as “having seen D02” if the search result only appeared in `tool-1` **afterward**.
- `call-2` may receive the content of `tool-1` as a **tool message** rather than context from a vector advisor; tool responses must also carry provenance.
- `call-3` may use a new revision, so the two calls must not be merged into one shared manifest.

Record `tool_name`, `tool_call_id`, success/error status, returned source data, which tool output segments actually remain in the message, and their order. If the model retries a tool due to a timeout, a log saying “the tool returned data” does not prove the model received that result; inspect the outgoing prompt of the **next model call**.

For conversation history, record a reference for the memory content injected into each call. If stale data appears in memory after being deleted from the corpus, the system can still generate an answer from outdated information; looking only at current retrieval would miss this source of error.

## 8. Combining Manifests with Metrics and Traces

Manifests let you investigate **exact context content**, while metrics and traces show **how execution unfolded**. Both need shared correlation IDs.

Example trace structure:

```text
trace_id = trace-example-208
  request: POST /ask
    retrieval.search       (candidates=12, latency=85ms)
    retrieval.rerank       (selected=5, latency=39ms)
    context.assemble       (included=3, truncated=1)
    model.answer           (call_id=call-208-answer-1)
      prompt_manifest_ref  (audit://manifest/call-208-answer-1)
      usage                (input_tokens=1800, output_tokens=140)
      model_latency        (920ms)
    evaluation.answer      (groundedness=partial, citation_errors=1)
```

The span names and numbers above are **illustrative design examples only**, not guaranteed default Spring AI span names. Spring AI can integrate with Micrometer Observation/Tracing and exporters such as OpenTelemetry depending on version and configuration; verify the actual emitted telemetry.

Useful signals:

| Signal | Meaning When Combined with Evidence |
| --- | --- |
| `retrieved_count` vs `included_count` | How many sources were dropped between search and prompt |
| `context_truncated_count` | How many sources risk losing mandatory content |
| `context_token_estimate` and `input_tokens` | Whether the context budget grew and caused overspending/latency |
| `retrieval_latency_ms`, `model_latency_ms` | Which step increased total latency |
| `groundedness_rate`, `citation_error_rate` | Whether adding more context actually improved quality |
| `cost_per_request` | Cost trade-offs when changing `topK`, prompts, or models |

When comparing two prompt/model/pipeline versions, save **manifests for the same test cases**. That lets you state specifically “version B lost `D02#c1` after token trimming,” instead of guessing from a rising error rate.

Do not attach verbatim questions, internal documents, or API keys to widely propagated **span attributes**. Traces typically hold only IDs, counts, states, and fingerprints; full content, if permitted to be stored, belongs in a separate audit store with appropriate read permissions.

## 9. Data Risks and Reproducibility

Logging raw prompts may be necessary to investigate certain incidents, but carries risks of exposing secrets, personal data, or customer data. A practical strategy uses tiered levels:

| Recording Level | Data Stored | Best Fit For |
| --- | --- | --- |
| **Metadata** | IDs, revisions, order, counts, lengths, truncation flags | Routine operational metrics/traces |
| **Fingerprint** | Metadata + digest/hash of each block and prompt | Regression comparison, detecting content changes |
| **Controlled snapshot** | Encrypted final content, restricted access/retention, linked to manifest | Deep investigation, verifying exact evidence when authorized |

Implementation notes:

- **Minimize sensitive data:** avoid storing raw content where possible; when mandatory, encrypt it, enforce access control, limit retention, and implement policy-based deletion. Hashes of short or predictable data can be dictionary-attacked; consider HMAC with securely managed keys when preventing unintended correlation.
- **Ensure source stability:** record `corpus_version`, `source_revision`, and the chunk → source document mapping. If a document is later edited, logs with only current IDs cannot reconstruct past calls.
- **Specify algorithms and serialization:** UTF-8, line endings, whitespace, roles, and message ordering. Two systems hashing strings differently will produce different fingerprints even when the meaning is nearly identical.
- **Handle races and async execution:** bind manifests to the exact call/attempt rather than shared mutable variables across requests. If writing audit logs asynchronously, manage ordering, dropped events, and correlation.
- **Be transparent about unobservable boundaries:** providers may apply internal processing; the application cannot prove the model actually attended to or reasoned from a source solely from the recorded payload.

## 10. Testing the Accuracy of Context Recording

Do not test merely that “a log appeared.” A good test compares logs against the **actual prompt passed to a test ChatModel** and verifies edge-case changes:

| Test Case | Setup | Expected in Manifest |
| --- | --- | --- |
| Drop a hit after rerank | Search returns `[D01,D07,D02]`, select `[D01,D02]` | Final context does not contain `D07` |
| Truncate second chunk | `D02` exceeds token budget | `truncated=true`; digest matches truncated block, not raw original |
| Change order | Swap `D01,D02` | `position` and prompt digest change |
| Change doc with same ID | Update `D01` revision | `source_revision`/digest change even though `chunk_id` may match |
| Advisor adds message | Inject context after retrieval | Final manifest includes the new source |
| Tool returns more evidence | Tool response contains `D08` for next call | `D08` belongs to the next call's manifest, not the previous call |
| Model call timeout | Input built but no response | Record attempted/failed; do not mark completed |
| No evidence | Retriever returns empty | Context list empty; model instructed to report missing basis |

### Verifying with a Model Test Double

In Java, you can build a fake/spy `ChatModel` that records the received `Prompt` and returns a sample response. The test compares every message in the prompt received by the fake against the manifest:

1. Every chunk ID in the manifest must appear in the specified context section.
2. Each `inserted_text_digest` must match the exact block actually present in the message.
3. Ordering and citation markers must match; the manifest must not include uninserted retrieved candidates.
4. Manifests for two model calls within a single request must remain separate.

If using advisors or a provider adapter, the test must place the spy **after the exact transformation being observed**, and state clearly which boundary was verified. A test checking only the output of a context-building helper will miss prompt modifications made by downstream advisors.

## 11. Practice Exercise: Why Logging IDs Alone Is Not Enough

A pipeline has the following source set:

- `D10#c1`: “Warranty is 12 months from the date of purchase.”
- `D11#c2`: “Condition: present a valid invoice.”
- `D12#c3`: “Response time for warranty claims is 48 hours.”

Question: **“How long is the product warranty, and what documents are required?”**

The retriever returns `[D10#c1, D12#c3, D11#c2]`. The reranker selects `[D10#c1, D11#c2]`. Due to the context budget, `D11#c2` is truncated to “Condition: present…”. The LLM answers: “12-month warranty; no invoice required.”

**Tasks:**

1. Explain why `Recall@K` at the retrieval layer can be 1, yet the answer is still wrong.
2. List the minimum fields needed to prove document `D11#c2` **was inserted but truncated**.
3. Explain whether you can assert the model “hallucinated the answer” from retrieved IDs alone.
4. Propose where to instrument if the application uses an advisor that injects extra data after `ChatClient` receives the user prompt.

### Suggested Answers

1. The retriever found both documents containing the answer, but the final context lacked the “valid invoice” part. The issue may lie in the **context limit**, followed by the model generating an incorrect/ungrounded conclusion. Both steps need inspection.
2. Record `call_id`, `chunk_id`, `source_revision`, `position`, `message_role`, `truncated=true`, the length and digest of the **final block**, and the prompt fingerprint; to reproduce the verbatim text, a snapshot or immutable revision capable of exact reconstruction is needed.
3. No, not from retrieved IDs alone; the retrieval list only shows which hits were found. To determine whether the claim “no invoice required” is grounded, you must compare against the **actual sent context**.
4. Instrument at the boundary **after the final advisor, before `ChatModel`**, or at the adapter if the goal is to verify the payload sent to the provider. Keep separate retrieval logs as well to measure search quality.

## Key Takeaways

- **Logging retrieval differs from logging final context:** finding a document does not prove its full content was inserted into the prompt.
- **Record after the final transformation:** retain ID/revision, order, marker, length, truncation status, and digest of the **exact inserted block**, tied to a specific `call_id`.
- **Name the boundary accurately:** the prompt passed to `ChatModel`, the payload the adapter sends to the provider, and the data the model actually attends to are three different assertions.
- **Evaluate against actual context:** use manifests/snapshots to check completeness, groundedness, and citation accuracy; combine with retrieval metrics to isolate root causes.
- **Operate with control:** correlate with traces/metrics/cost/latency, track revisions, and protect sensitive content.
