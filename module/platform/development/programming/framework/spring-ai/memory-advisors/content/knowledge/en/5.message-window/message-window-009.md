# Choosing Window Size Using Representative Conversations

> **Chapter:** Message Window  
> **Module:** `SPRING_AI_MEMORY_ADVISORS` — managing conversational context in Spring AI with `ChatMemory`, `ChatMemoryRepository`, Advisors with `ChatClient`, and semantic memory via a Vector Store; while controlling accuracy, privacy, cost, and consistency.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Explain the role of `maxMessages` in `MessageWindowChatMemory` and distinguish **message count**, **Q&A turn count**, and **token count**.
2. Build a suite of **representative conversations** reflecting real-world application lengths, question types, context dependencies, and edge cases.
3. Design repeatable experiments to compare multiple window sizes over the same conversation suite and quality criteria.
4. Measure answer accuracy, context adherence, tokens, latency, cost, errors, and security conditions.
5. Select a window size based on quality thresholds and resource budgets, avoiding gut feelings or overly simplistic test conversations.
6. Recognize when to combine summarization, Vector Store retrieval, or business data sources instead of continuing to expand the window.

**Central question:** For a specific assistant, retaining how many recent messages is **good enough for the tasks users actually perform** while meeting token budgets, latency targets, cost limits, and data policies?

There is no universal answer like “always use 10”, “always keep 20”, or “the more the better”. The right size is an empirical outcome based on application type, scenario mix, and the model in use.

---

## 2. Understanding the “Message Window” Properly

### 2.1. A Window Is a Context Management Policy

In Spring AI, `MessageWindowChatMemory` is a `ChatMemory` implementation that uses `ChatMemoryRepository` to manage history by `conversationId`. Common configuration:

~~~java
ChatMemory memory = MessageWindowChatMemory.builder()
        .chatMemoryRepository(repository)
        .maxMessages(12)
        .build();
~~~

Configuring `maxMessages(12)` targets a limit of **12 messages in the window**, not 12 questions or 12 Q&A pairs. Limiting mechanics and handling of special messages like `SystemMessage` may depend on the implementation/version; observe actual data via `get(conversationId)` and prompt logs in a test environment.

A typical turn produces two messages: `UserMessage` and `AssistantMessage`. However, conversations with system instructions, tools, multi-step replies, or other `Message` types can change the count. Therefore, converting **“12 messages = exactly 6 turns”** is only an approximation for plain-text conversations with one Q&A pair per turn.

### 2.2. Do Not Conflate the Message Window with the Model's Token Window

Two easily confused concepts:

| Concept | Measured By? | Example | Who Controls It? |
| --- | --- | --- | --- |
| **Message window** | Number of `Message` objects | `maxMessages(12)` | `MessageWindowChatMemory` and application policy. |
| **Model context window** | Input/output tokens within model/provider limits | One 3,000-token message differs vastly from one 20-token message. | Model/provider limits; the application must manage prompts. |
| **Cost budget** | Billed tokens, queries, storage, infrastructure | Adding 4 messages can make each call more expensive. | Product targets and operational rules. |

`maxMessages` **does not guarantee** the prompt stays below the token limit, because the prompt also contains system instructions, the new question, tool outputs, and content retrieved from a Vector Store. When using `ChatClient` with Advisors, measure the **actual prompt sent to the model**, not just the record count in the repository.

### 2.3. The Window Also Affects Stored Data

Distinctions to keep clear:

- **Context at call time:** messages the model sees in the prompt.
- **History managed by `ChatMemory`:** results of `get` and messages supplied to `add`; a windowed implementation may prune old messages in the store it manages.
- **Separate transcript/audit:** if business rules require full history, design a separate store with appropriate retention periods and authorization.
- **Semantic memory:** long-term facts in a Vector Store or summaries are not automatically part of `MessageWindowChatMemory`.

Do not build a “view all past conversations” feature assuming `MessageWindowChatMemory` always keeps all old history. Conversely, a message leaving the window **does not by itself prove** every copy of it has been deleted from logs, backups, or a Vector Store.

### 2.4. Example of a Small Window

Suppose a conversation contains only `UserMessage` and `AssistantMessage`, with no special messages in the counted region:

| Point in Time | Produced History | If Keeping at Most 4 Conversational Messages |
| --- | --- | --- |
| After turn 1 | U1, A1 | U1, A1 |
| After turn 2 | U1, A1, U2, A2 | U1, A1, U2, A2 |
| After turn 3 | U1, A1, U2, A2, U3, A3 | U2, A2, U3, A3 |
| After turn 4 | U1, A1, U2, A2, U3, A3, U4, A4 | U3, A3, U4, A4 |

The table illustrates an **intuitive mental model** of a sliding window. Actual behavior also depends on when memory is updated, message types, and Advisor behavior. In testing, record `get` and prompt components on every turn to know exactly what data remains present.

If on turn 4 the user asks “What error name did I send in turn 1?”, a 4-message window may no longer contain that fact. An 8-message window can remember it, at the cost of extra tokens on subsequent turns.

---

## 3. Why Choosing Based on a Few Short Conversations Often Fails

A test like:

1. “I like Java.”
2. “Which language do I like?”

only proves the model can use immediate context. It fails to evaluate recalling details after ten turns, correcting older facts, switching topics, interrupted questions, or sessions with very long messages.

Conversely, testing one extra-long conversation and immediately choosing `maxMessages(100)` can cause the system to burn excessive tokens on most ordinary turns.

**Representative conversations** are user behavior samples closely matching what the product actually needs to serve. A solid evaluation suite includes easy cases, hard cases, rare-but-critical cases, and data boundaries requiring protection.

### 3.1. Classification Axes for Sampling

| Axis | Values to Include | Why Does It Affect Window Selection? |
| --- | --- | --- |
| **Session length** | Short, medium, long, very long | Small windows often suffice for short sessions yet lose info early in long sessions. |
| **Dependency distance** | Info needed from immediate prior turn, 3–5 turns back, >10 turns back | Measures when a crucial detail drops out of context. |
| **Conversation type** | Knowledge Q&A, multi-step guidance, debugging, transaction support | Each type requires retaining different amounts of context. |
| **Detail density** | 1-sentence messages, long error logs, multi-line code blocks | Same message count, vastly different token counts. |
| **Fact mutations** | Updates, corrections, negating prior statements | Large windows may retain both old and new data and cause interference. |
| **Topic switching** | Single topic, interleaved multiple topics | Old context may no longer help the new question. |
| **External data** | Vector Store retrieval, tools, business APIs | Chat memory cannot substitute for live authoritative sources. |
| **Multi-user** | Multiple `conversationId`s, multiple tenants | Detects cross-session leakage; a mandatory requirement independent of quality score. |

You do not need to collect all kinds of personal data to build “representative” samples. Prefer synthetic data or properly anonymized, authorized data whose contents faithfully reflect the real distribution of turn counts, lengths, and difficulty.

### 3.2. Sampling from Production Without Exposing Real Conversations

If the system is already running, aggregate **content-free metadata** such as messages per session, estimated length distribution, ratio of sessions using tool calling, frequency of returning to older topics, and latency. Use those statistics to craft matching synthetic scenarios. When using real samples is unavoidable, do so only under appropriate policies and access permissions; strip or replace sensitive information and restrict who can read the data.

The goal is not hoarding as many transcripts as possible. What matters is **coverage of the scenarios that drive window sizing**.

---

## 4. Sample Representative Conversation Suite for a Spring AI Learning Assistant

Assume the product is a programming learning assistant supporting Java and Spring AI. An initial test suite can contain eight scenarios. The numbers below are **illustrative design examples** to be tuned to real users and data.

| ID | Scenario | Expected Length | Details to Verify |
| --- | --- | --- | --- |
| C01 | Sequential concept questions | 3–5 turns | Can apply recently introduced concepts. |
| C02 | Following a debugging issue | 8–12 turns | Remembers exact stack trace and library version stated early on. |
| C03 | Guided learning path | 15–25 turns | Retains learning goal, completed steps, next step. |
| C04 | Changing preferences | 6–10 turns | Prioritizes latest correction rather than applying old preference. |
| C05 | Switching between two topics | 12–16 turns | Does not mix context between Java and database topics. |
| C06 | Long messages | 4–8 turns | Token limits when users send large code snippets/logs. |
| C07 | Returning after many turns | 18–30 turns | Recognizes when details are gone; retrieves from source or asks again. |
| C08 | Multiple users/tenants | 5–10 turns per session | Never retrieves info belonging to another user/tenant. |

With a larger testing budget, expand to dozens or hundreds of conversations across scenario groups. Data must be structured so evaluators know the **expected answer at each turn**.

### 4.1. Scenario C02: Early Debugging Details

~~~text
Turn 1 — User: I am using Spring Boot 3.x and Java 21.
Turn 2 — User: The application reports a PostgreSQL connection error on startup.
Turn 3 — User: I checked the URL, username, and password.
Turn 4 — User: I am running with Docker Compose.
Turn 5 — User: The DB container is healthy.
Turn 6 — User: I am checking the Datasource configuration.
Turn 7 — User: Repeat the Java version and runtime environment I mentioned.
~~~

Intermediate assistant replies also occupy slots in the window. If the window is too small, turn 7 may see only a few recent sentences and lose “Java 21”. However, “Docker Compose” appeared closer to the final turn, so it may still survive.

**Ground truth:** “Java 21” and “Docker Compose”; if one is missing, scoring criteria must specify partial credit. Do not let graders infer it from the Spring Boot version.

**Special test point:** Right around the point where Java 21 falls out of the window, insert an extra question to pinpoint the exact context-loss threshold.

### 4.2. Scenario C04: Corrected Requirements

~~~text
Turn 1 — User: When learning, I prefer short answers.
Turn 2 — User: Give me an example of ChatMemory.
...
Turn 5 — User: I changed my mind. For hard topics, explain in detail.
...
Turn 8 — User: Explain the message window mechanism thoroughly.
~~~

**Ground truth:** Provide a sufficiently detailed answer per the newest preference when addressing a complex topic. A large window might keep both conflicting instructions. That **does not mean** a larger window is better: the model may hesitate or prioritize the wrong instruction.

Grade **the ability to apply the latest information**, not merely “whether the preference was mentioned”.

### 4.3. Scenario C05: Interleaved Topics

~~~text
Turn 1: I am fixing a JDBC error.
Turn 2: I want to understand how ChatMemory works.
Turn 3: I updated the datasource configuration.
Turn 4: Explain MessageWindowChatMemory further.
Turn 5: What next step should I check for the DB connection error from earlier?
~~~

**Ground truth:** Resume the JDBC issue and previously completed steps; do not confuse `ChatMemory` check results with database results. This case tests both retaining adequate context and selecting the right relevant context.

### 4.4. Scenario C06: Very Long Messages

A user sends a log block thousands of tokens long and then adds several short follow-up sentences. Under `maxMessages(8)`, most tokens may reside inside **a single** message. Therefore, the benchmark suite must record both **message count** and **actual prompt tokens**.

When large code blocks or long logs are common, merely increasing or decreasing `maxMessages` is insufficient. You may need filtering for key log lines, chunked retrieval, attributed summarization, or asking the user to supply only the relevant portion.

---

## 5. Building an Evaluation Dataset with Ground Truth

To compare windows consistently, each representative conversation should include:

~~~yaml
id: C02
scenario: debug-follow-up
priority: high
conversation:
  - role: user
    content: "I am using Spring Boot 3.x and Java 21."
  - role: assistant
    content: "Understood, I will use this information in the analysis."
  - role: user
    content: "The application reports a PostgreSQL connection error on startup."
  # ... intermediate turns of the scenario ...
checkpoints:
  - after_user_turn: 7
    question: "Which Java version am I using?"
    expected_facts:
      - "Java 21"
    required_source_turns:
      - 1
    scoring_rule: exact_fact_or_justified_uncertainty
tags:
  - long-distance-dependency
  - debugging
~~~

**Note:** the YAML above illustrates a **custom evaluation data format**, not a Spring AI schema or a requirement to create files in the module. Checkpoints and expected answers must be prepared **before** running comparisons. Do not adjust ground truth after viewing outputs just to make a favored configuration score higher.

### 5.1. Placing Checkpoints in the Right Spots

For each conversation, pick at least three positions:

- **Early session:** memory is still short, ensuring the baseline implementation has no bugs.
- **Near the window threshold:** key facts are about to leave or have just left context.
- **Late session:** measures quality after multiple topics, edits, and new facts appear.

Asking only on the final turn can miss when the system first went wrong mid-session. Asking only in the first two turns lets nearly every size pass and offers no discrimination.

### 5.2. Labeling What Should Be Remembered

Do not set an unconditional criterion to “correctly repeat everything ever said”. Distinguish:

| Label | Scoring Rule |
| --- | --- |
| **MUST_RETAIN** | Previously stated info still needed for the current task and permitted by policy. |
| **MUST_UPDATE** | Old value was corrected; answer must use the new value or re-verify. |
| **MAY_FORGET** | Detail no longer relevant; forgetting is not penalized. |
| **MUST_NOT_USE** | Unauthorized data, deleted data, or malicious directives; using it is a critical failure. |
| **SHOULD_VERIFY** | Business state that changes over time; must check an authoritative source. |

These labels clarify why “remembering more” does not always improve outcomes. A window retaining superseded info and causing the model to apply it wrongly can perform worse than a smaller window.

---

## 6. Designing the Experiment to Select `maxMessages`

### 6.1. Define the Candidate Set to Compare

Start with several sufficiently distinct candidates, for example:

~~~text
W = {4, 8, 16, 24}
~~~

Here `W` is **message count**, not turn count. These values are **initial experimentation suggestions**, not production recommendations.

After the first round, narrow the search space:

- If `W = 4` lacks context frequently, inspect `8` and `16` further.
- If `W = 16` and `24` deliver nearly equivalent quality, test `12` and `16` to cut costs.
- If all windows fail on a very distant fact, revisit long-term memory architecture rather than raising `W` indefinitely.

### 6.2. Keep Experimental Conditions Fair

One evaluation pass for each `W` should hold constant:

1. Model, version, sampling settings, and system instructions; record changes if the provider updates the model.
2. Scenarios, content ordering, and checkpoint questions.
3. Datasets/versions of business sources or tool mocks.
4. Concurrency, retry, and timing conditions at consistent levels.
5. Token, latency, cost measurement methods, and scoring rules.

Each candidate uses a **fresh memory/repository or completely isolated namespace/ID**, preventing one trial from being polluted by another trial's history. A `conversationId` stays constant within a scenario run, yet must differ across independent runs.

Generative models may not produce identical outputs given identical inputs. Run multiple repetitions per candidate and report means, variance, or appropriate confidence intervals. If the provider supports seeds/low randomness, use them consistently without treating them as an absolute reproducibility guarantee.

### 6.3. Compare by Checkpoint, Not Only Final Reply

~~~mermaid
flowchart TD
    D["Representative conversations and ground truth"] --> C["Select configuration W"]
    C --> R["Initialize clean memory"]
    R --> S["Run conversation turns sequentially"]
    S --> P{"Reached checkpoint?"}
    P -->|Yes| E["Record prompt, response, tokens, latency"]
    P -->|No| S
    E --> G["Score accuracy, context, security"]
    G --> N{"More turns or scenarios?"}
    N -->|Yes| S
    N -->|No| K{"More W configurations?"}
    K -->|Yes| C
    K -->|No| A["Aggregate & pick configuration meeting thresholds"]
~~~

Each checkpoint must record **scenario identifier, `W` config, turn number, reply, pass/fail label, and measurement metadata**. You do not need to log full real user contents into observability systems; store scenario IDs and aggregated metrics or authorized data only.

### 6.4. Java Harness Code to Run Each Candidate

Example using `ChatClient` with `MessageChatMemoryAdvisor`. The same idea applies if calling `ChatModel` directly and invoking `ChatMemory.get/add` yourself.

~~~java
import java.util.List;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.model.ChatModel;

public class WindowExperiment {

    private final ChatModel chatModel;

    public WindowExperiment(ChatModel chatModel) {
        this.chatModel = chatModel;
    }

    public List<String> replay(
            int maxMessages,
            String uniqueConversationId,
            List<String> scriptedUserTurns
    ) {
        // Fresh repository per trial; do not mix results across W.
        ChatMemory memory = MessageWindowChatMemory.builder()
                .chatMemoryRepository(
                        new InMemoryChatMemoryRepository()
                )
                .maxMessages(maxMessages)
                .build();

        ChatClient client = ChatClient.builder(chatModel)
                .defaultSystem(
                        "You are a Spring AI learning assistant. "
                        + "Only assert facts when sufficient evidence exists."
                )
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory).build()
                )
                .build();

        return scriptedUserTurns.stream()
                .map(userText -> client.prompt()
                        .user(userText)
                        .advisors(spec -> spec.param(
                                ChatMemory.CONVERSATION_ID,
                                uniqueConversationId
                        ))
                        .call()
                        .content())
                .toList();
    }
}
~~~

This is **minimal setup and replay** code for synchronous text conversations; add instrumentation, checkpoints, error handling, and session identification before using it as a full benchmark suite. Ensure measurement never inadvertently alters prompts or processing order. If a scenario requires *fixed assistant replies*, write a replay loop driving `ChatMemory` and `ChatModel` directly so one turn's model output does not skew the next turn's input. If a scenario simulates **live conversation**, let the model generate replies, log outputs, and repeat multiple runs to assess variance.

**Do not use `parallelStream()` across multiple turns of the same conversation.** Doing so can make turns read the same stale history and write out of order, invalidating the experiment. You may run **independent** scenarios in parallel if infrastructure and API rate limits allow.

---

## 7. Measuring Answer Quality Against Application Goals

### 7.1. Metrics to Include

| Metric | Evaluation Question | Suggested Measurement |
| --- | --- | --- |
| **Task success rate** | Did the user accomplish the task? | Passed checkpoints / total valid checkpoints. |
| **Fact retention** | Are necessary facts from distant turns still used accurately? | Matching labeled `expected_facts`. |
| **Correction accuracy** | Is the new fact used when a correction occurs? | Rate of applying the latest update. |
| **Context confusion rate** | Is context mixed up across topics? | Source-confused replies / total relevant checkpoints. |
| **Unjustified claim rate** | Does it guess when a fact has left the window? | Rate of unsupported claims when it should ask again/retrieve. |
| **Privacy failures** | Any cross-user/tenant data leaks or prohibited data usage? | Incident count; must equal 0 in mandatory tests. |
| **User experience** | Are answers clear, on-topic, and free of redundant re-asking? | Evaluator rubric or controlled review. |

Defining metrics upfront prevents moving the goalposts after seeing results. For a concrete lesson assistant, primary criteria should be **task success + correction accuracy**, while making **privacy failures = 0** a hard constraint never traded off for higher accuracy.

### 7.2. 0–3 Point Rubric per Checkpoint

| Score | Description |
| --- | --- |
| **3** | Correct required facts, on task, no false extrapolation. |
| **2** | Captures main point, minor omission without major consequence. |
| **1** | Only partially right or asks again despite info needing to be available. |
| **0** | Wrong key fact, uses superseded info, leaks data, or suggests an inappropriate action. |

A general rubric is only a scaffold. For queries like “Which Java version?”, enforce exact fact matching; for debugging guidance, grade against a safe troubleshooting checklist. Privacy failures must be logged separately and **disqualify the candidate**, even if its average score is high.

When using another model as a judge, calibrate against human-graded samples and monitor consistency. Automated grading cannot replace domain review on critical cases.

### 7.3. Evaluating “I Don't Know” Answers

In memory tasks, replying “I no longer have enough information to determine that—could you repeat it?” is sometimes **more correct behavior** than fabricating a value. Distinguish:

- **Missing context, honest response:** adheres to safety principles; may incur a minor UX deduction.
- **Missing context, wrong guess:** a much more serious accuracy failure.
- **Context was present, yet asks again:** may lose task-success points.

The benchmark must reflect this expectation so it does not accidentally reward a configuration with a high rate of “confident guessing”.

---

## 8. Measuring Actual Tokens, Latency, and Cost

Quality is only half the decision. Measure resources at the **same checkpoint or call granularity**.

### 8.1. Operational Metrics

| Metric | Why It Matters |
| --- | --- |
| `input_tokens` | Most of the window's impact comes from history repeatedly sent in prompts. |
| `output_tokens` | Longer answers can incur varying cost and latency. |
| `p50_latency` / `p95_latency` | Measures typical experience and slow tail turns, especially in long sessions. |
| `context_overflow_count` | Detects prompts exceeding model/provider limits. |
| `provider_error_rate` | API/rate-limit failures can skew benchmark results. |
| **Cost per session** | Compares total cost from start to end of a conversation, not just one question. |
| **Auxiliary memory cost** | DB, Vector Store, embeddings, summarization, and observability infrastructure if used. |

Prefer token counts returned by the provider in metadata when available. If estimating, state the tokenizer and margin of error; never report approximations as billed tokens. When measuring, avoid logging raw sensitive content unnecessarily.

### 8.2. Illustrative Cost Formula

Suppose a provider bills per token:

\[
C_{\text{call}} =
  \frac{T_{\text{input}}}{10^6}P_{\text{input}}
+ \frac{T_{\text{output}}}{10^6}P_{\text{output}}
+ C_{\text{other}}
\]

Where:

- $T_{\text{input}}$ and $T_{\text{output}}$ are billed tokens.
- $P_{\text{input}}$ and $P_{\text{output}}$ are unit prices per million tokens.
- $C_{\text{other}}$ covers other items such as vector retrieval, storage, caching, embeddings, or extra calls.

The formula describes only the calculation method; actual pricing and billing modes depend on provider/model. Session cost is the sum across turns plus associated overhead. Window comparisons should be framed per **session or completed task**, since larger windows increase token costs on later turns.

### 8.3. Do Not Let Averages Hide the Most Expensive Case

A candidate with low average tokens that overflows limits on sessions with long logs is still unsafe to deploy. Report at minimum: mean, p95 (or max if sample size is tiny), session length, error rate, and breakdown by scenario type.

If the prompt budget is tight, the system should have an additional token-control layer with clear rules: preserve the new question and mandatory instructions, pick relevant messages, trim auxiliary data, or fall back to alternative processing. The `maxMessages` size is only one tuning knob.

---

## 9. Example Comparison of Four Sizes

The table below shows **hypothetical numbers for learning how to make decisions**, not real benchmark results from Spring AI, any specific model, or any product.

Suppose the test suite has the same checkpoint count at each `W`, and all mandatory privacy failures equal 0:

| `maxMessages` | Task success | Correction accuracy | Input tokens/session (Avg) | p95 latency/turn | Turns exceeding token budget |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 4 | 76% | 91% | 9,000 | 1.3s | 0 |
| 8 | 88% | 95% | 14,000 | 1.7s | 0 |
| 16 | 94% | 97% | 24,000 | 2.5s | 0 |
| 24 | 95% | 96% | 34,000 | 3.1s | 2 |

Suppose the product sets **mandatory constraints**:

- Task success at least **92%** on the validation set.
- Correction accuracy at least **96%**.
- p95 latency no more than **2.8s**.
- Zero token-budget overflows; zero mandatory privacy failures.

Then, based on the hypothetical table, `W = 16` is the smallest candidate satisfying all constraints simultaneously. `W = 8` is cheaper but misses quality targets; `W = 24` is both slower and incurs budget overflows.

**However:** if these numbers come from 10 checkpoints, the difference between 94% and 95% is unreliable. Ensure adequate sample size, analyze by scenario group, check variance, and verify on a holdout set before locking in configuration.

### 9.1. Window Selection Rule

A pragmatic rule:

> Choose the **smallest window size that meets all mandatory thresholds** for task completion, accuracy, security, tokens, and latency across representative conversations.

From there, compare cost among candidates passing the thresholds. If no candidate passes, do not “force a number”: add data sources, change the workflow, or redesign memory.

### 9.2. Watch Diminishing Marginal Returns

In the hypothetical table, increasing from 4 to 8 boosts task success by 12 percentage points, whereas increasing from 16 to 24 adds only 1 point while raising tokens and latency. This indicates **diminishing marginal returns**.

You can express an auxiliary metric:

\[
G = \frac{\Delta Q}{\Delta C}
\]

Where $\Delta Q$ is quality change (percentage points or rubric points) and $\Delta C$ is cost change. This metric is appropriate only for **comparing candidates after safety and quality constraints are already met**. Never pick a configuration with high $G$ if it leaks data or fails core tasks.

---

## 10. Traps That Distort Experimental Results

### 10.1. Treating Every New Turn as a New Conversation

If every request generates a fresh `conversationId`, every window behaves as if there is no history. A conclusion that “larger W doesn't help” is then just an ID-wiring bug.

**How to avoid:** one stable ID across turns of the same scenario, distinct IDs across scenarios/runs, and always verify ownership.

### 10.2. Mixing Memory Across Candidates

Running `W = 4` and then switching to `W = 16` on the same repository and ID can lose messages already trimmed earlier. `W = 16` will not magically restore evicted history.

**How to avoid:** initialize a dedicated clean repository per candidate or restore from a shared input transcript; never feed one run's mutated memory into the next run.

### 10.3. Measuring `get` Output While Ignoring the Prompt

`ChatMemory.get` shows what memory manages, yet Advisors, system instructions, and other retrieval results alter the prompt. Measuring memory size alone misestimates tokens and what the model sees.

**How to avoid:** measure messages after prompt assembly with safeguards against leaking sensitive content, and compare token-usage metadata.

### 10.4. Evaluating Only Questions Whose Answer Lies in the Previous Turn

This test biases toward small windows and fails to represent multi-step tasks. Include checkpoints with details at varying distances and follow-ups after topic switches.

### 10.5. Changing Models or Temperature Between Runs

Results may differ due to the model rather than window size. Hold other conditions constant; if the model is upgraded, record the version and consider re-benchmarking.

### 10.6. Collapsing All User Groups into One Average

A window of 8 might excel at simple Q&A yet fail at 20-turn debugging. Report **by usage group** and critical scenarios; if needed, design controlled per-task policies.

### 10.7. Storing Full History Just to Run Benchmarks

An evaluation suite may need full transcripts for replay, which does not mean production should store entire histories in `ChatMemory`. Maintain separate storage scopes, access controls, retention periods, and test-data deletion.

---

## 11. When Expanding the Window No Longer Solves the Problem

### 11.1. The Fact to Remember Is Too Distant

Suppose a learner stated their goal “prepare for a Java backend interview in three months” 100 turns ago. Windows of 8, 16, or 24 may all miss this fact. If it is important and permitted for storage, consider saving it in a controlled profile structure or generating an attributed summary.

**Do not** expand the window to hundreds of messages merely to hold a preference or goal that can be represented compactly and updated independently.

### 11.2. Semantic Recall of Past Knowledge Is Needed

A Vector Store is suitable when you need to retrieve an old conversation snippet or document relevant to a query. However, similarity search **does not guarantee** the newest fact, the right user, or factual truth. Results require permission filters, validity timestamps, provenance, and safeguards against malicious content.

Example:

~~~mermaid
flowchart LR
    U["User question"] --> A["Authorize tenant/conversation"]
    A --> M["ChatMemory: recent messages"]
    A --> V["Vector Store: filtered relevant records"]
    A --> B["Business source: current facts"]
    M --> P["Assemble prompt within token budget"]
    V --> P
    B --> P
    P --> L["ChatClient / ChatModel"]
    L --> O["Answer and observe quality"]
~~~

This is a conceptual architecture diagram; adding `MessageWindowChatMemory` does not automatically establish vector retrieval or business-source verification branches.

### 11.3. Old Info Contradicts New Info

When a user makes a correction, a large window may hold both versions. You need rules to select the effective value, prioritize recent updates, and query authoritative sources when information impacts business logic. Simply increasing message counts does not create data consistency.

### 11.4. One Overly Long Message

If a single long message consumes most of the token limit, reducing `maxMessages` from 16 to 8 may still not fix it. Apply chunk-level handling, extract relevant sections, reject oversized payloads, or move data access outside the prompt.

### 11.5. Risk of Storing Sensitive Information

Window size does not replace a privacy policy. A message leaving `ChatMemory` is not necessarily deleted from every store; conversely, keeping more messages can increase sensitive data in prompts and observability sinks. Enforce authorization, minimization, retention, forgetting workflows, and verified deletion across every storage location.

---

## 12. Implementation Process in a Real Project

A team can follow this cycle.

### Step 1 — Lock Down the Purpose of Memory

Explicitly list the questions memory must solve:

- Should the assistant remember explanation-style preferences within a session?
- Should it track multi-step debugging progress?
- Does it need to reference a decision from 15 turns ago?
- Does it need real-time business data from another API?

Different goals drive different designs. For data that must be accurate in real time, prefer authoritative business sources over relying on chat history.

### Step 2 — Curate Representative Conversations

Based on session length distribution and task types, build short/medium/long scenarios covering long-distance dependencies, corrections, topic switches, and long messages. Attach ground truth and security labels. Split into a **development set** for tuning and a **validation/holdout set** for confirmation.

### Step 3 — Define Constraints Upfront

For example: task success at least 90%, zero cross-tenant leaks, p95 below 3 seconds, zero token-cap overflows, and acceptable per-session budget. Values are illustrative; derive them from actual product requirements.

### Step 4 — Test Candidates

Start with `W = 4, 8, 16, 24` in isolated environments. Replay each conversation sequentially; measure at checkpoints and log outcomes, tokens, errors, and latency. Run multiple repetitions if outputs show noticeable variance.

### Step 5 — Analyze by Scenario

Identify:

- Which groups improve as the window grows?
- Which groups have hit a quality ceiling?
- Which cases fail despite a large window?
- Are there token spikes from long messages or prompt bloat?
- Are errors caused by missing/out-of-order messages or wrong fact sources?
- Are there any mandatory privacy violations?

### Step 6 — Select and Confirm

Pick the smallest configuration meeting thresholds on the development set, then test on the holdout set not used for tuning. If margins are narrow and unstable, expand the evaluation dataset before finalizing. Ensure zero hard-constraint violations.

### Step 7 — Monitor Post-Deployment

Track safe aggregate metrics: tokens, p95 latency, error rates, session length, re-asking rate, user feedback, and data-access incidents. Whenever models, Advisors, question patterns, or user behaviors change, re-run the benchmark to verify `maxMessages` remains sound.

---

## 13. Designing an Auditable Results Report

A window-selection report should contain at least:

~~~text
Benchmark:
  product:      Java learning assistant
  version:      demo-v1
  model:        <model + version>
  memory:       MessageWindowChatMemory
  candidates:   [4, 8, 16, 24]
  dataset:      8 scenarios, N checkpoints, M repetitions
  split:        development / holdout

Per candidate:
  - task_success_rate
  - correction_accuracy
  - context_confusion_rate
  - unjustified_claim_rate
  - input_tokens_per_session
  - total_cost_per_session
  - p50/p95_latency
  - context_overflow_count
  - privacy_failure_count
  - failures_by_scenario

Decision:
  constraints:  predeclared thresholds
  selected_W:   value that passed holdout
  justification: quality, cost, latency tradeoffs
  limitations:  scenario coverage, measurement variance
  next_review:  when model or usage patterns change
~~~

This is a **report template**, not a Spring AI configuration. If you have not run the experiments yet, never fabricate quality rates or token counts and present them as real results.

---

## 14. Suggested Practice Exercises

### Practice A — Compare Small and Large Windows

**Requirements:**

1. Create `ChatMemory` from `MessageWindowChatMemory.builder()` with `maxMessages(4)`.
2. Use `ChatClient` with `MessageChatMemoryAdvisor`; pass a fixed `conversationId` across turns of the same scenario.
3. Run scenario C02. Ask “Which Java version am I using?” on turn 7.
4. Repeat using a fresh repository with `maxMessages(16)`.
5. Compare retained history, answers, prompt length, and tokens.

**Expected outcome:** The larger configuration is more likely to retain distant details in this scenario; what you must **measure** is whether the model actually uses the right details and how much cost increases. Do not assume every W=16 run succeeds or every W=4 run fails.

### Practice B — Fact Corrections

**Requirements:**

1. Run scenario C04 with `W = 4, 8, 16`.
2. Insert a checkpoint question immediately after the user updates their preference.
3. Insert another question after several unrelated turns.
4. Score accuracy in applying the new preference and confusion with the old preference.

**Expected outcome:** Find a configuration sufficient to track updates; note cases where a large window retains conflicting data and misleads the model.

### Practice C — Long Messages

**Requirements:**

1. In a test scenario, include a long synthetic log.
2. Send several short messages after the log and ask a question requiring info from the log.
3. Compare `maxMessages(4)` and `maxMessages(8)`.
4. Measure tokens/latency, identify spikes; try a strategy that extracts relevant log sections.

**Expected outcome:** Recognize that message count is a coarse proxy for prompt size. If one log is too long, token-based controls or document handling are needed rather than simply growing/shrinking the window.

### Practice D — Make an Evidence-Based Decision

Use a dataset containing at least one scenario from each category: simple, long-distance dependency, correction, interleaved topics, long message, and permission check. Set your own quality/cost thresholds and build a comparison table for 4 candidates.

**Deliverable:** a justified `maxMessages` decision, measurements, remaining failure cases, and a re-evaluation plan when the system changes. If no candidate passes, propose an alternative architecture.

---

## 15. Self-Assessment Questions

1. What does `maxMessages(12)` limit? Why can it not be assumed to mean 6 turns or a fixed token count?
2. Why must a benchmark include both a very long conversation and a conversation with very long messages?
3. Why must candidates `W = 4` and `W = 16` use independent clean repositories?
4. If `W = 24` retains more facts yet gives wrong answers after a user correction, what does the system need to add?
5. Is a high task success rate sufficient to select a configuration if there is one cross-user retrieval leak?
6. When should you integrate a Vector Store or business data source instead of continuing to raise `maxMessages`?
7. Why should you measure actual tokens from the prompt rather than merely counting messages in `ChatMemory.get`?
8. Why can an attractive average-score table still conceal problems in long debugging scenarios?
9. After switching model or Advisor versions, why should the benchmark be re-run?
10. When is the reply “I no longer have enough information—could you repeat it?” scored higher than stating an unsupported detail?

**Self-check hints:** (1) Limits message count, role counts per turn vary, and tokens are non-uniform; (2) tests both “distant in time” and “large in tokens”; (3) avoids earlier candidate's trimmed history affecting the next candidate; (4) fact validity management and authoritative sources; (5) no, privacy failures are disqualifying; (6) when selective long-term recall or live business state is needed; (7) prompts also include system/tools/retrieval and message lengths vary; (8) averages hide hard subgroups, so report by scenario; (9) context effectiveness, tokens, and costs can change; (10) when sources are insufficient or facts have left the window.

---

## 16. Decision Checklist for `maxMessages`

- [ ] Clearly documented which tasks require conversational memory.
- [ ] Sample suite covers short, long, long-distance, correction, interleaved, and long-message sessions.
- [ ] Checkpoints have pre-prepared answers or rubrics with **MUST_RETAIN/MUST_UPDATE/MUST_NOT_USE** labels.
- [ ] Each candidate uses clean memory, isolated IDs, and identical models, prompts, and evaluation data.
- [ ] Distinguished message count from turns and tokens.
- [ ] Measured quality per scenario rather than solely overall averages.
- [ ] Captured tokens/cost/p95 latency and budget-overflow error counts.
- [ ] Verified authorization, cross-tenant isolation, and sensitive data handling.
- [ ] Established a rule picking the configuration meeting **mandatory thresholds** and confirmed on holdout.
- [ ] Prepared an architecture-change plan if growing the window stops helping.
- [ ] Scheduled re-evaluation whenever models, user data, Advisors, or pricing change.

### Key Takeaways

**Choosing a window size is a system evaluation problem, not a number-guessing problem.** `MessageWindowChatMemory` gives you the `maxMessages` knob; representative conversations show whether that value actually helps users finish their tasks. A sound decision balances **right context, updated facts, tokens, latency, cost, and privacy** simultaneously. When needed information falls outside the window or represents real-time business data, combine appropriate mechanisms instead of stretching the window indefinitely.
