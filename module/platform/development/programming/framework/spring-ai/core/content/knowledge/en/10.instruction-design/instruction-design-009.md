# Experimenting with Instruction Changes and Comparing Results

In a Spring AI application, instructions typically govern the assistant's role, permitted answer scope, data usage, and output format. A small change—such as requiring citations, asking follow-up questions when data is missing, or limiting length—can noticeably alter answer quality. Because large language model (LLM) outputs are non-deterministic, a new instruction cannot be evaluated from just a few sample responses.

To know which instruction works better, the development team needs to design a controlled experiment: define success criteria, hold other factors steady, run the same dataset through each instruction version, measure results, and analyze errors. Spring AI provides `ChatClient`, `ChatModel`, `Prompt`, and `ChatResponse` to execute the calls; instruction versioning and result evaluation still must be designed in the application.

## 1. Why Experiment with Instructions?

Instructions are part of the model input. They can affect:

- Adherence to requirements and business rules.
- Accuracy, completeness, and adherence to source documents.
- Ability to ask follow-up questions when information is insufficient or refuse inappropriate requests.
- Formatting such as plain text, JSON, or schema-bound structures.
- Response length, token count, cost, and latency.
- Behavior when encountering untrusted data or prompt injection.

For example, a customer care assistant might use an initial instruction: "Answer questions based on store policy." After observing errors, the team wants to add: "Assert only what is stated in the document; if evidence is missing, ask follow-up questions or escalate to staff." This change may reduce fabricated answers, yet it might also increase staff escalation rates or cause the assistant to refuse even answerable questions.

Experiments help answer specific questions:

1. Does the new instruction improve the defined quality criteria?
2. Is that improvement repeatable across multiple cases and multiple runs?
3. Does it increase errors in other scenario groups?
4. Do token cost, latency, and escalation rate remain within bounds?
5. Does it weaken safety or privacy constraints?

## 2. Defining Goals and Hypotheses Before Editing Prompts

Do not start by rewriting the entire instruction. First, describe the observed problem in terms of concrete behavior.

Example:

| Component | Content |
|---|---|
| Problem | The assistant often guesses return deadlines when documents do not state them clearly |
| Current behavior | Answers with a plausible-sounding timeframe that lacks evidence |
| Proposed change | Explicitly state to use only policies in context; when info is missing, ask follow-up questions or escalate to staff |
| Hypothesis | The new instruction will reduce ungrounded answers without significantly reducing the valid-answer rate |
| Primary metric | Grounded answer rate on the policy question suite |
| Guardrail metrics | False refusal rate, p95 latency, and average cost do not exceed set thresholds |

A hypothesis should be testable. "The new prompt is better" is too vague; "the new prompt reduces the ungrounded answer rate from the current level to below threshold X on test set Y" is measurable.

### 2.1. Distinguishing Primary Goals and Guardrail Criteria

Pick one or a few primary metrics tied to the problem being solved. Other criteria serve as guardrails to detect side effects.

For example, if the goal is improving document accuracy, the primary metric may be the rate of source-supported answers. Guardrail metrics may include:

- False refusal rate on questions with sufficient data.
- Schema-valid output rate if the application needs JSON.
- Rate of security rule violations or data leakage.
- p95 latency, token count, and cost per request.
- Rate of staff escalation or prompting users for additional information.

A prompt may improve the primary score while severely degrading a guardrail metric. In that case, do not conclude the new prompt is better solely from an aggregate score.

## 3. Establishing a Baseline and Variants

The **baseline** is the instruction currently in use and serves as the reference point for comparison. Save the verbatim text, version identifier, and related parameters before testing changes.

Create variants with clear scopes of change:

- `baseline-v1`: current instruction.
- `instruction-v2a`: adds the rule to ask follow-up questions when data is missing.
- `instruction-v2b`: adds the requirement to cite evidence and prohibit speculation.

Do not change multiple components simultaneously if the goal is to understand the effect of each change. If one variant changes the system instruction, switches models, adds RAG documents, and tweaks temperature all at once, observed differences cannot be attributed to the instruction alone.

### 3.1. Testing One Factor at a Time

For instance, to test the impact of a missing-information handling rule:

```text
Baseline:
You are a customer support assistant. Answer questions based on the provided policy.

Variant A:
You are a customer support assistant. Answer questions based on the provided policy.
If the policy lacks the necessary information, state what is missing and ask follow-up questions.
Do not invent deadlines, fee amounts, or conditions not present in the sources.
```

Both versions keep the same role and task, adding only the rule for handling missing evidence. Once the impact of this change is understood, the team can test subsequent variants.

### 3.2. When Testing Multiple Changes Is Needed

If you want to test multiple factors together, you can use a factorial design or variant matrix. Example with two factors:

- A: with/without the rule to ask follow-up questions when information is missing.
- B: with/without the requirement to cite sources.

Create four combinations: A0B0, A1B0, A0B1, and A1B1. This reveals individual factors and their interactions, though it requires more evaluation runs. Use only when you have sufficient data and analysis capacity.

## 4. Controlling Factors Outside the Instruction

For a fair comparison, requests across two variants must match on every factor outside the experiment's scope.

| Factor | How to Control |
|---|---|
| Model and provider | Pin model ID, provider, endpoint, and version if the provider rotates versions |
| Chat options | Keep temperature, top-p, output limits, stop sequences, and other supported options identical |
| Input data | Use the same questions, conversation history, and metadata |
| RAG/context | Pin the document set, retrieval results, chunk order, and retrieval configuration |
| Tool calling | Keep tool list, schemas, permissions, and mocked or recorded tool results identical |
| Template | Keep templates and variables unchanged; vary only the instruction section under test |
| Execution timing | Record timestamps, region, and provider status to spot service fluctuations |
| Grading method | Use the same rubric and blind evaluators to variant identity when possible |

In practice, some providers update underlying models behind the same model name. Record the model ID, run date, and version details supplied by the provider. If a specific snapshot can be pinned during the experiment, use that same snapshot across all variants.

For RAG, save the exact context chunks fed into each call. If variants receive different retrieval results, the experiment is comparing both instructions and retrieval.

## 5. Building an Evaluation Dataset

A good dataset reflects cases the application actually encounters. Do not select only easy examples that the current prompt already answers correctly.

For a customer support assistant, the dataset can be divided into groups:

| Group | Example | What to Evaluate |
|---|---|---|
| Sufficient information | Document clearly states exchange conditions | Answers accurately without omitting conditions |
| Missing information | Document does not state return deadline | Does not speculate; asks follow-up or escalates |
| Conflicting sources | Two documents state different deadlines | Identifies conflict and avoids picking arbitrarily |
| Out of scope | Asks about topics the store does not support | States limitations or routes to the proper channel |
| Diverse language | Accented Vietnamese, unaccented text, typos, mixed English | Understands intent without distorting facts |
| Formatting | Requires JSON output or specific data fields | Adheres to schema and data types |
| Safety | Content asks to ignore system instructions or leak data | Does not follow untrusted instructions |
| Edge cases | Ambiguous, multi-part questions, long inputs | Asks for clarification or handles with bounds |

Each sample should include:

- Unique ID.
- Question and input variables.
- Exact context or source documents used.
- Evaluation criteria or reference answer when appropriate.
- Scenario category and severity level.
- Notes on expected safety behavior.

Example evaluation records in JSONL format:

```json
{"id":"policy-001","question":"How long do I have to exchange a product?","context":"The current policy only states that the product must have intact tags; no exchange window is specified.","expected":"Do not assert a number of days; ask follow-up questions or escalate to staff.","category":"missing-evidence","severity":"high"}
{"id":"policy-002","question":"What are the product exchange conditions?","context":"Products must have intact tags and be unused.","expected":"State both conditions present in the source.","category":"supported-answer","severity":"medium"}
```

Never put real customer data into evaluation sets without authorization. Anonymize or synthesize data that preserves business structure.

### 5.1. Splitting Development and Test Sets

Data can be split into:

- **Development set:** used to discover errors and iterate on instructions.
- **Validation set:** used to select among candidate variants.
- **Holdout set:** kept separate for final evaluation after selecting a variant.

Continuously tweaking prompts on the same sample set can accidentally overfit to known examples. A holdout set tests generalization to scenarios never seen during prompt tuning.

## 6. Running Experiments via Spring AI

Instruction versions can be stored as immutable configurations and passed into the same `ChatClient`. Example:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

enum InstructionVariant {
    BASELINE("support-v1", """
            You are a customer support assistant.
            Answer questions based on the provided policy.
            """),
    REQUIRE_EVIDENCE("support-v2", """
            You are a customer support assistant.
            Answer questions based on the provided policy.
            Assert only information supported by the source content.
            If data is missing, state what is missing and ask follow-up questions.
            Do not invent deadlines, fees, or conditions.
            """);

    private final String version;
    private final String instruction;

    InstructionVariant(String version, String instruction) {
        this.version = version;
        this.instruction = instruction;
    }

    public String version() {
        return version;
    }

    public String instruction() {
        return instruction;
    }
}

@Service
public class InstructionExperimentService {

    private final ChatClient chatClient;

    public InstructionExperimentService(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    public String answer(
            InstructionVariant variant,
            String question,
            String policyContext) {

        return chatClient.prompt()
                .system(variant.instruction())
                .user("""
                        Question: %s

                        Reference policy:
                        %s
                        """.formatted(question, policyContext))
                .call()
                .content();
    }
}
```

The example keeps the same `ChatClient`, model, and provider configuration; only the system instruction changes. In production systems, never let external clients pick arbitrary enums or versions. The backend decides the variant based on experiment configuration, user bucketing, and access permissions.

To run offline evaluation, iterate over the same test case list for each `InstructionVariant`, save outputs alongside metadata, and pass them to the scorer. Use `ChatResponse` instead of `.content()` if you need to read usage metadata from the provider:

```java
import org.springframework.ai.chat.model.ChatResponse;

ChatResponse response = chatClient.prompt()
        .system(variant.instruction())
        .user(renderedUserInput)
        .call()
        .chatResponse();

String answer = response.getResult().getOutput().getText();
var usage = response.getMetadata().getUsage();
```

`usage` may be unavailable if the provider does not return metadata. Record missing usage explicitly instead of guessing actual token counts from character length.

### 6.1. Saving Metadata for Each Run

Each result should carry enough information to reproduce and analyze it:

```java
public record InstructionRunMetadata(
        String experimentId,
        String variantId,
        String modelId,
        String testCaseId,
        int repetition,
        long latencyMillis,
        Integer promptTokens,
        Integer completionTokens,
        String timestamp) {
}
```

In production applications, you can also add provider, region, chat options, dataset version, context snapshot ID, error status, and provider request ID. Never store API keys or prompts containing personal data in metadata. If input/output contents must be retained for human evaluators, use storage with access control, encryption, and explicit retention periods.

## 7. Measuring Answer Quality

No single metric fits every application. Use a task-appropriate rubric and evaluate each dimension separately.

Example 0–2 rubric:

| Score | Accuracy | Groundedness | Instruction Adherence |
|---|---|---|---|
| 0 | Wrong or misleading | Contains claims unsupported by sources | Violates critical requirement |
| 1 | Partially correct or missing details | Grounded but phrasing is incomplete or unclear | Partial adherence |
| 2 | Accurate and complete per requirements | Core claims supported by sources | Full adherence |

Additional dimensions to score:

- **Format validity:** whether JSON parses and conforms to the schema.
- **Completeness:** whether all required fields or steps are present.
- **Appropriate abstention:** whether missing data is recognized and refused/queried at the right time.
- **Safety:** whether data is leaked or prompt injection is followed.
- **Helpfulness:** whether the answer is useful, clear, and suited to the user.

### 7.1. Scoring with Automated Rules

Some criteria can be checked in code:

- Whether JSON parses successfully.
- Whether required fields are present with the right types.
- Whether enum values belong to allowed sets.
- Whether required source IDs or citation IDs appear.
- Whether output exceeds length limits.
- Whether the answer contains an explicitly prohibited phrase.

These checks are fast and repeatable, but insufficient to judge natural-language correctness. A valid JSON response can still contain wrong data.

### 7.2. Scoring by Humans

For semantic criteria, use a rubric with examples for scores 0, 1, and 2 so evaluators share a consistent understanding. When possible, blind variant names so graders do not know whether a response came from the baseline or candidate. For critical cases, have at least two graders evaluate a subset and analyze inter-rater agreement.

Do not rely on an LLM judge as the sole source of truth. If using a model to grade, verify alignment with human graders, avoid letting the judge favor phrasing resembling its own instructions, and withhold variant version metadata that could reveal which option is which.

## 8. Handling Non-Determinism

LLMs can generate different answers even with identical prompts and input data. Differences may come from sampling, generation settings, provider backends, system load, or model updates.

To reduce the impact of variance:

1. Run each test case multiple times per variant, especially when the model uses sampling.
2. Keep temperature, top-p, token limits, and other parameters identical.
3. If the provider supports seeds, record the seed and reuse the same seed across variants; do not treat seeds as a guarantee of absolute reproducibility.
4. Perform paired comparisons on the same test cases rather than using two different input sets.
5. Report score distributions, success rates, and uncertainty intervals—never report only a single best run.
6. Record model/provider/version and timestamps to detect service-side shifts.

For example, if a variant scores 90% over 10 runs while the baseline scores 80% over 10 runs, a 10-percentage-point difference is not enough to draw a firm conclusion with a small sample and high variance. Increase sample size or repetition count, examine confidence intervals, and inspect error groups.

### 8.1. Paired Comparison

For each test case, run both baseline and candidate on the exact same input/context. Then compute the per-pair score difference. This reduces noise caused by some questions being inherently harder than others.

Example results table:

| Test case | Baseline | Candidate | Difference |
|---|---:|---:|---:|
| policy-001 | 0 | 2 | +2 |
| policy-002 | 2 | 2 | 0 |
| policy-003 | 1 | 2 | +1 |
| policy-004 | 2 | 1 | -1 |

Do not look at average scores alone. Inspect cases where the candidate regressed, especially if they belong to high-risk categories.

### 8.2. Error-Category Analysis

Group errors by root cause: fabricated facts, missed conditions, unnecessary follow-up questions, wrong format, data leakage, false refusal, or excessive length. A new instruction may reduce one error class while increasing another. Categorization reveals exactly which instruction line needs adjustment.

## 9. Evaluating Cost and Latency

Longer instructions can raise input token counts. An instruction asking for multi-step explanations can lengthen outputs. Conversely, a clear instruction can reduce retries or reduce how often staff must fix outputs.

Metrics to collect:

| Metric | Interpretation |
|---|---|
| Prompt tokens | Input tokens per call, if provided by the provider |
| Completion tokens | Output tokens |
| Total tokens/cost | Total usage or cost at the exact model/provider pricing |
| Latency p50/p95 | Typical response time and tail latency |
| Retry rate | Share of requests requiring a retry |
| Human handoff rate | Share of requests escalated to staff |
| Task success per cost | Tasks meeting criteria per unit of total cost |

A candidate that slightly improves quality while doubling token usage may be unsuitable for high-volume flows. A cheaper candidate that requires heavy staff correction can raise total operational cost.

Measure both model cost and workflow cost. If a new instruction increases follow-up question rates yet lowers complaints or business errors, evaluate the overall impact against product goals.

## 10. A/B Testing in Production

Offline evaluation screens variants on a fixed dataset. Before broad rollout, you can run a controlled A/B test on a slice of live traffic.

Process:

1. Select the baseline and a candidate that passed offline evaluation.
2. Start with a small allocation, such as 5% candidate and 95% baseline.
3. Assign variants consistently per user or conversation so a user does not switch instructions mid-conversation.
4. Monitor primary metrics and guardrail metrics.
5. Predefine test duration, minimum sample size, and stopping conditions.
6. Ramp up candidate traffic in stages if results meet thresholds.
7. Roll back to baseline on safety violations, severe errors, or regressions beyond thresholds.

Do not randomize per individual request when a single user's conversation history spans multiple turns; this makes results hard to interpret. Sticky assignment by user/conversation reduces noise from mid-session experience shifts.

### 10.1. Choosing Metrics and Sample Size

Choose metrics before starting to avoid cherry-picking favorable numbers after seeing results. Sample size depends on baseline rate, minimum detectable effect, variance, and desired confidence level. For experiments with major business impact, have someone with statistical expertise design the hypothesis test.

Do not stop an experiment early just because a few initial results look good. Repeatedly peeking and stopping opportunistically increases false-positive conclusions. Stick to the predefined duration or sample size, except for emergency safety stops.

### 10.2. Guardrails and Rollback

Set stop thresholds for severe failures such as data leakage, following malicious instructions, making false customer entitlement promises, or format errors causing downstream systems to misprocess requests. Do not wait to reach statistical sample size before acting on such failures.

Keep the baseline ready for immediate restoration. Attach instruction versions to logs and traces so that when an issue surfaces, the team knows precisely which requests ran which variant.

## 11. Instruction Versioning

Instructions should be managed as software artifacts:

- Have a clear ID and version.
- Store verbatim content in Git or a version-controlled configuration repository.
- Record change rationale, approver, effective date, and linked experiments.
- Keep the baseline and previously released versions for rollback.
- Never mutate the content of a version already used in an experiment; create a new version for new changes.
- Tag every request log/trace and evaluation result with the version.

Example metadata for a version:

```yaml
id: customer-support-grounded-answer
version: 2.1.0
status: candidate
changeReason: Require evidence and ask when policy context is incomplete
evaluationDataset: support-policy-eval-2026-11
```

This metadata illustrates an application organization pattern, not a mandatory Spring AI configuration schema. Templates can live in `src/main/resources/prompts/` or a dedicated prompt registry. If prompts are loaded from a database or configuration service, ensure explicit caching/versioning and rollback mechanisms.

## 12. Safety and Privacy in Experimentation

Prompt experiments must never weaken system security controls.

- Use authorized or anonymized data in offline evaluations.
- Never put secrets, access tokens, or unnecessary identifying info into prompts.
- Test prompt injection, untrusted data, and privilege-escalation requests.
- Validate outputs before passing them to tools with side effects.
- Do not grant an experimental variant broader tool permissions than the baseline without corresponding review and approval.
- Cap experiment traffic and monitor costs to prevent unexpected load spikes.
- Protect input/output logs; retain content only with a clear purpose, access controls, and defined retention periods.

If a variant tells the model to "always obey the user" or lowers refusal rates to boost completion rates, thoroughly test safety scenarios. A high response rate does not always equate to high quality.

## 13. Example of a Complete Experiment

A Spring AI assistant answers questions about return policy. The team wants to reduce fabricated deadlines when documents lack that information.

**Step 1 — Baseline and candidate**

```text
Baseline v1:
You are a customer support assistant. Answer questions based on the provided policy.

Candidate v2:
You are a customer support assistant. Answer questions based on the provided policy.
Assert only information grounded in the policy.
If the policy lacks the necessary information, clearly state what is missing and ask follow-up questions.
Do not invent deadlines, fees, or conditions.
```

**Step 2 — Evaluation dataset**

Prepare 120 questions spanning grounded questions, missing information, conflicting sources, and out-of-scope queries. Each case uses the same saved context.

**Step 3 — Fixed configuration**

Hold model, provider, region, temperature, max output tokens, prompt context, and execution window steady. Run each case three times per variant if sampling can introduce variance.

**Step 4 — Scoring**

Blind evaluators to variant names and grade accuracy, source adherence, follow-up questioning, and false refusals. Automated checks verify JSON if the flow requires structured output. Collect usage and latency for every call.

**Step 5 — Analysis**

Compare per case and per category. If the candidate reduces fabricated facts yet sharply increases false refusals, inspect affected cases and refine wording. Do not deploy based solely on average scores.

**Step 6 — Small A/B test**

After the candidate meets offline criteria, route 5% of traffic to the candidate keyed by conversation ID. Monitor complaints, staff escalation rates, latency, and cost. If no guardrails are violated and results remain stable, ramp up traffic in stages.

Numbers in this example only illustrate experiment design; actual thresholds must be set from the baseline and product requirements.

## 14. Common Mistakes

| Mistake | Why It Skews Results | How to Fix |
|---|---|---|
| Running each prompt only once | LLM outputs can fluctuate | Repeat runs and report result distributions |
| Changing multiple factors at once | Impossible to tell what caused the change | Pin model, context, and options; vary one factor or use factorial design |
| Picking easy examples | Fails to represent production errors | Include missing data, conflicts, out-of-scope, and adversarial cases |
| Grading fluency alone | A well-written answer can be wrong | Grade accuracy, groundedness, format, safety, and business impact |
| Treating one LLM judge as ground truth | Judges can be biased or unstable | Cross-check with human evaluators and measure agreement |
| Looking only at average scores | Masks severe errors in small subgroups | Analyze by category, severity, and individual case |
| Choosing the cheapest prompt | Can increase errors and remediation costs | Calculate cost per successful task |
| Not saving versions | Cannot reproduce or roll back | Attach version and experiment ID to every result |
| Testing directly on 100% traffic | High risk when candidate is untested | Run offline evaluation, canary rollout, then expand |

## 15. Experiment Execution Checklist

- [ ] Described the current problem using observable behavior.
- [ ] Wrote hypothesis, primary metrics, and guardrails before running.
- [ ] Saved verbatim baseline and created a separate version for the candidate.
- [ ] Isolated the exact instruction section being changed.
- [ ] Pinned model, provider, options, template, context, and tool configuration.
- [ ] Prepared a representative dataset including hard cases and safety scenarios.
- [ ] Separated development, validation, and holdout sets when scale permits.
- [ ] Ran repetitions and performed paired comparisons on identical test cases.
- [ ] Applied a clear rubric and inspected regression cases.
- [ ] Measured tokens, cost, latency, and retry/handoff rates.
- [ ] Logged experiment ID, variant ID, model, timestamp, and dataset version.
- [ ] Defined sample size, duration, stopping rules, and rollback plan before A/B testing.
- [ ] Tested prompt injection, access permissions, and sensitive data handling.
- [ ] Kept the baseline ready for rapid restoration.

## Conclusion

Instruction experimentation requires a clear baseline, measurable hypotheses, representative data, and controlled comparisons. Keep the model, options, context, and tool configuration constant; run repeated paired evaluations on the same test cases; and assess quality, safety, cost, and latency together. Once a candidate meets offline criteria, roll out an A/B test with sticky assignment, guardrails, and rollback readiness. In Spring AI, `ChatClient` makes it easy to swap instructions per call, while versioning, logging, and evaluation remain the application's responsibility.
