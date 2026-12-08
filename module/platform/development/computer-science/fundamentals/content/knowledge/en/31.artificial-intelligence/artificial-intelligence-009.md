# Probability, Uncertainty, and Limits of Model-Generated Outputs

An artificial intelligence system can answer the same question in multiple ways, output a predicted label with a very high score yet still be wrong, or produce a fluent explanation that lacks factual support. To use AI properly, we must distinguish **a model assigning probabilities to outcomes**, **uncertainty about what is unknown**, and **real-world reliability of generated information**.

In computer science fundamentals, this combines information representation, probability, logic, algorithms, and software testing. We need to understand how a number is computed, what it signifies, where measurement limits lie, and how a program should respond when a model is uncertain.

**Lesson goals:** explain predicted and conditional probability; recognize sources of uncertainty; distinguish token probability from probability of a correct answer; understand probability calibration; analyze effects of temperature, top-k, and top-p; and design safer evaluation, verification, and handling of AI outputs.

## 1. Three Questions That Must Be Separated

Suppose a model inspects server logs and emits a message:

> "Likelihood of service incident in the next 10 minutes: 0.87."

The number `0.87` is useful only when we know clearly what it represents and how it was verified:

1. **Probability of which event?** Is "incident" defined as error rate exceeding a threshold, service unresponsiveness, or another condition?
2. **Based on what information did the model estimate it?** Are inputs valid, fresh enough, and similar to training data?
3. **Is the probability trustworthy?** Across many situations where the model predicts around 0.87, does an incident actually occur close to 87% of the time?

With text-generating models, the gap is even wider:

| Question | Example | Do Not Infer |
|---|---|---|
| **Does the model favor this output?** | The model assigns high probability to next token "Ha" in context | That it is necessarily factually true |
| **Is the model confident in classification?** | Probability of class "error" is 0.95 | Out of 100 predictions at 0.95, exactly 95 are guaranteed right |
| **Is the answer grounded?** | Assistant names an API and a parameter | That the API and parameter exist in the current software version |
| **Is the decision safe to execute?** | Model recommends restarting the server | That the action is safe and appropriate in the system context |

Key takeaway: **probability is a property of a model along with its assumptions and data; the truth of real-world claims requires verification with proper evidence**.

## 2. Probability Foundations: Representing Uncertainty

### 2.1. Events, Probabilities, and Distributions

An **event** is something that may or may not happen, such as "an API request returns HTTP 500." The probability `P(A)` of event `A` lies between 0 and 1:

\[
0 \leq P(A) \leq 1.
\]

`P(A)=0` denotes what the probabilistic model treats as impossible; `P(A)=1` denotes certainty under that model. A probability like `P(A)=0.8` does not say a single event will happen "80%"; it describes the rate of occurrence under matching assumptions.

A **probability distribution** assigns probabilities across multiple possible outcomes. For mutually exclusive classes covering all possibilities:

\[
P(y_1\mid x)+P(y_2\mid x)+\cdots+P(y_k\mid x)=1.
\]

For instance, for a technical support ticket, a classifier estimates:

| Label | Predicted Probability |
|---|---:|
| Connection error | 0.55 |
| Authentication error | 0.30 |
| Configuration error | 0.15 |

The numbers sum to 1, yet this is **only the distribution predicted across three defined classes**. If real data contains an error omitted from the label set, normalization still forces the model to pick among those three classes; it does not automatically detect "none of these classes fit."

### 2.2. Conditional Probability

AI rarely predicts without context. The notation `P(A\mid B)` means the probability of `A` given known condition `B`:

\[
P(A\mid B)=\frac{P(A\cap B)}{P(B)}
\qquad \text{when }P(B)>0.
\]

For example, `P(\text{incident}\mid\text{high CPU, rising errors})` can differ markedly from `P(\text{incident})` system-wide. Additional evidence shifts the conditioning event, so predictions produced under two different contexts are not directly comparable.

**Bayes' theorem** inverts conditioning:

\[
P(A\mid B)=\frac{P(B\mid A)P(A)}{P(B)}.
\]

When `B` can occur both when `A` occurs and when `A` does not:

\[
P(A\mid B)=
\frac{P(B\mid A)P(A)}
{P(B\mid A)P(A)+P(B\mid \neg A)P(\neg A)}.
\]

#### Example: High-Sensitivity Alerts Can Still Mislead Often

Suppose across independent monitoring intervals:

- Actual incidents occur in 1% of intervals: `P(A)=0.01`.
- Given an incident, the alert detector fires 90% of the time: `P(B\mid A)=0.90`.
- Given no incident, the detector still falsely alerts 5% of the time: `P(B\mid\neg A)=0.05`.

When an alert fires:

\[
\begin{aligned}
P(A\mid B)
&=\frac{0.90\times0.01}
{0.90\times0.01+0.05\times0.99}\\
&=\frac{0.009}{0.0585}
\approx0.154.
\end{aligned}
\]

Thus the true probability of an incident **given an alert** is only about **15.4%** in this example. This demonstrates the **base rate** effect: when an event is rare, even a fairly sensitive detector can generate many false alarms. These figures are illustrative, not measurements of a real system.

## 3. How Do Models Produce Probabilities?

### 3.1. Scores, Logits, and Softmax

Many classifiers do not generate probabilities directly; they compute unnormalized scores (**logits**) `z_1,\ldots,z_k`. The **softmax** function turns scores into a distribution:

\[
p_i=\frac{e^{z_i}}{\sum_{j=1}^{k}e^{z_j}}.
\]

For three logits `[2,1,0]`, the result is approximately `[0.665, 0.245, 0.090]`. The highest probability is 0.665 because the first score is highest **relative to the others**.

A simple Python implementation:

```python
import math

def softmax(logits):
    # Subtract max logit to avoid numerical overflow in exp.
    offset = max(logits)
    weights = [math.exp(value - offset) for value in logits]
    total = sum(weights)
    return [value / total for value in weights]

probs = softmax([2.0, 1.0, 0.0])
print([round(p, 3) for p in probs])  # [0.665, 0.245, 0.09]
print(round(sum(probs), 8))           # 1.0
```

For binary problems, some models use the **sigmoid** function:

\[
\sigma(z)=\frac{1}{1+e^{-z}},
\]

to convert one logit into a predicted positive-class probability. Still, **outputs in 0–1 do not automatically mean well-calibrated probabilities**. Training, data, and verification determine how trustworthy those numbers are.

### 3.2. Model-Predicted Probabilities Are Not Ground Truth

Suppose a model assigns 0.99 probability to an invalid request. It can still be wrong if:

- The model learned from mislabeled logs or unrepresentative examples.
- Runtime data differs from training data.
- Key features are missing or stale.
- The label set lacks the true answer.
- The model overfit or suffered sampling bias.

When designing systems, log **predicted label**, **confidence score**, **prediction timestamp**, **model version**, and used inputs/features where appropriate. That enables investigation whenever predictions err.

## 4. Where Does Uncertainty Come From?

In machine learning, **uncertainty** describes information not yet known with certainty. Two common categories are:

| Type | Nature | Example | How Can It Be Reduced? |
|---|---|---|---|
| **Aleatoric uncertainty** — inherent observational randomness | Outcomes retain randomness, noise, or ambiguity even given current features | Two near-identical requests show varying latency due to network load | Measure/collect additional relevant variables if available; genuine randomness may not disappear |
| **Epistemic uncertainty** — lack of knowledge | Model lacks sufficient evidence or training to pin down the pattern | Never seen a new error message from a freshly updated OS version | Add representative data, improve the model, and validate |

This distinction is helpful, yet **not every output score separates the two types**. A standalone softmax score typically cannot tell how much comes from data noise versus model ignorance.

Additionally, watch closely for **distribution shift** and **out-of-distribution (OOD)** inputs. If a model trained on old API requests encounters a completely new version's error, predicted probabilities become unreliable. Neural networks can still produce very high softmax scores on unfamiliar inputs; therefore **high probability does not prove an input is familiar**.

### 4.1. Data Uncertainty Differs from Generation Randomness

A language model can produce two different answers to the same prompt under random sampling. That is **variability in the generation mechanism**. It does not directly mean the real world has two correct answers or natural data is bimodal. Conversely, deterministic decoding can make a model repeat the exact same wrong sentence every time.

Distinguish three sources:

1. **Real-world uncertainty:** events or labels are not fully determined.
2. **Model uncertainty:** the model lacks enough evidence to infer the answer.
3. **Decoding randomness:** the program randomly picks among tokens/options scored by the model.

## 5. Measuring Uncertainty and Its Measurement Limits

### 5.1. Entropy of a Distribution

For a discrete distribution `p_1,\ldots,p_k`, **Shannon entropy** is:

\[
H(p)=-\sum_{i=1}^{k}p_i\log_2 p_i,
\]

with the convention `0\log_2 0=0`. Using base-2 logarithms gives units in **bits**.

- For `[0.5, 0.5]`, entropy is **1 bit**: the model is evenly split between two outcomes.
- For `[1, 0]`, entropy is **0 bits**: probability concentrates entirely on one class.
- For `[0.9, 0.1]`, entropy is roughly **0.469 bits**.

Entropy describes **how spread out a model's distribution is**, not whether the label or answer is correct. A wrong yet overconfident model still has low entropy.

```python
import math

def entropy_bits(probabilities):
    return -sum(
        p * math.log2(p)
        for p in probabilities
        if p > 0.0
    )

print(round(entropy_bits([0.5, 0.5]), 3))  # 1.0
print(round(entropy_bits([0.9, 0.1]), 3))  # 0.469
```

Other simple indicators include **maximum probability** `\max_i p_i` and the **margin between top two probabilities**. A small margin suggests difficulty separating two classes within the defined label set. When using such indicators to catch errors, measure the detector's own accuracy.

### 5.2. Multiple Models or Multiple Prediction Draws

Some uncertainty methods use:

- **Ensembles:** train multiple models with different data/initializations and inspect disagreement.
- **Repeated sampling:** check whether answers vary under defined sampling settings.
- **Prediction intervals:** in regression, report a range for the target along with assumptions and verified coverage.
- **Conformal prediction:** using nonconformity scores on a suitable calibration set, form prediction sets/intervals with coverage guarantees under assumptions like exchangeability. Such guarantees do not apply automatically under distribution shift or to any single isolated case.

Never treat **how often a model repeats an answer** as the probability that the answer is true. Multiple draws can repeat the exact same error because they draw from the same weights, assumptions, or flawed training data.

## 6. Probability Calibration: Does 0.8 Really Mean 80%?

A classifier is **well-calibrated** when, across many cases predicted near a given probability level, the actual empirical frequency matches closely. If a model predicts 0.8 for the positive class across many similar examples, roughly 80% of them should truly be positive.

This is a **statistical property over sets of examples**, not a guarantee for a single prediction. Good calibration does not imply top classification accuracy either: a cautious model can match frequencies accurately, while another model separates classes better yet outputs overconfident scores.

### 6.1. Reliability Diagrams

Predictions on an independent validation/test set can be binned into probability intervals such as 0.0–0.1, 0.1–0.2, ..., 0.9–1.0. For each bin, compare:

- Average predicted probability for the positive class.
- Observed fraction of actual positive samples.

If a bin averages 0.8 predicted probability while only 0.6 are truly positive, the model shows **overconfidence** there. If the actual fraction is 0.9, the model may be **underconfident**.

Bins with few examples have noisy empirical frequencies, so read diagrams alongside sample counts and sampling uncertainty.

### 6.2. Brier Score and Log Loss

For binary classification with true labels `y_i\in\{0,1\}` and predicted positive probabilities `p_i`, the **Brier score** is:

\[
\operatorname{Brier}=\frac{1}{n}\sum_{i=1}^{n}(p_i-y_i)^2.
\]

Lower is better. It penalizes both wrong predictions and poor probability assignments. Binary **log loss** is:

\[
\operatorname{LogLoss}
=-\frac{1}{n}\sum_{i=1}^{n}
\left[y_i\ln p_i+(1-y_i)\ln(1-p_i)\right].
\]

Handle numerical edge cases to avoid `\ln 0`. Confident wrong predictions incur severe penalties.

Python example computing Brier score:

```python
probabilities = [0.9, 0.8, 0.7, 0.1, 0.3, 0.6]
actual =        [1,   1,   0,   0,   0,   1]

brier = sum(
    (p - y) ** 2
    for p, y in zip(probabilities, actual)
) / len(actual)

print(round(brier, 4))  # 0.1333
```

Calibration can be improved using **Platt scaling**, **isotonic regression**, or **temperature scaling**, depending on model family and data size. Fit these on a **suitable calibration set** separate from final test data. Tuning repeatedly against test compromises test independence.

A model well-calibrated in a prior operating season can still lose calibration when traffic, system behavior, or user patterns shift.

## 7. Text-Generation Models Predict Tokens, Not Truth Directly

### 7.1. Next-Token Probability

Many autoregressive language models generate text one **token** at a time. A token is a representational unit defined by the **tokenizer**: a word, subword piece, punctuation mark, or character sequence.

Given prior tokens `t_1,\ldots,t_{i-1}` and input context `c`, the model predicts:

\[
P(t_i\mid c,t_1,\ldots,t_{i-1}).
\]

The probability assigned to the full token sequence is the product of conditional probabilities:

\[
P(t_1,\ldots,t_m\mid c)
=\prod_{i=1}^{m}P(t_i\mid c,t_1,\ldots,t_{i-1}).
\]

This is the **chain rule** of probability. Multiplying many numbers below 1 produces very tiny numbers for long sequences, even natural ones. Thus **raw sequence probability cannot be interpreted as "percent truthful content."** Sentence length and tokenization strongly affect scores.

For example, given "To sort data, we can use the algorithm ...", a model may prefer tokens spelling "quicksort" over a rarer algorithm. High probability reflects frequency in training contexts, not proof that the algorithm is best for your data size, memory budget, or stability requirements.

### 7.2. Output Probability Differs from Factual Correctness Probability

| Quantity | Description | Limitation |
|---|---|---|
`P(\text{next token}\mid\text{context})` | Token distribution learned by model | Does not verify external facts |
`P(\text{token sequence}\mid\text{context})` | Model preference over a generated sequence | Depends on length, phrasing, and tokenizer |
`P(\text{correct answer}\mid\text{evidence})` | Probability of correctness under defined criteria and evidence | Does not follow automatically from token probabilities |
**User-facing trustworthiness** | Combines accuracy, verifiable sources, scope of use, and risk | Requires external measurement and checking |

A single fact can be phrased in thousands of synonymous sentences. Conversely, a falsehood can score high token probability because it sounds familiar, grammatical, or common in similar contexts. No universal conversion turns "token probability 0.95" into "factually true with 95% probability."

### 7.3. Common Limitations of Model-Generated Outputs

- **Plausible falsehoods:** fabricating non-existent function names, parameters, error codes, citations, or numbers; often called *hallucination*.
- **Outdated knowledge:** training data or retrieved sources may lag behind current library versions, OS behavior, or regulations.
- **Missing context:** an answer may hold in one scenario yet fail when inputs omit crucial constraints.
- **Errors in reasoning, arithmetic, and multi-step execution:** fluent prose does not prove logic or code was tested.
- **Prompt sensitivity:** rephrasing a query or reordering facts can change outputs.
- **Data-inherited bias:** answers may reflect unrepresentative samples or biases in training data.
- **Overconfident self-descriptions:** text saying "I am 100% sure" is merely generated tokens, not a calibrated probability measurement.

A model can be helpful for summarizing docs or drafting code while still requiring verification for specific API names, real-time figures, or high-impact actions.

## 8. How Temperature, Top-k, and Top-p Alter Outputs

Once a model computes token logits, a **decoding algorithm** selects the next token. Many systems sample probabilistically instead of always taking the highest-scoring token.

### 8.1. Greedy Decoding

Pick the highest-probability token at each step. This eliminates sampling randomness, yet locally greedy choices do not guarantee the full sequence is optimal, factual, or complete. Other decoding methods like *beam search* track multiple candidate sequences; they likewise do not guarantee factual accuracy.

### 8.2. Temperature

Given logits `z_i` and temperature `T>0`, the pre-sampling distribution is typically:

\[
P_T(i)=\frac{e^{z_i/T}}{\sum_j e^{z_j/T}}.
\]

- `T<1` concentrates probability further onto high-scoring tokens.
- `T=1` keeps the original softmax distribution.
- `T>1` flattens probabilities, increasing output diversity.
- As `T` approaches 0, behavior approaches picking the highest-logit token; libraries may define special handling for `T=0`.

**Lowering temperature does not mean raising factual accuracy.** If the highest-ranked token leads to a falsehood, less randomness simply repeats that error more consistently.

### 8.3. Top-k and Nucleus Sampling (Top-p)

**Top-k:** keep at most the `k` highest-probability tokens, zero out the rest, and renormalize before sampling.

**Top-p:** sort tokens by descending probability, keep the smallest set whose **cumulative probability reaches or exceeds** threshold `p`, then renormalize within that set.

Example token distribution before truncation:

| Token | A | B | C | D |
|---|---:|---:|---:|---:|
| Probability | 0.55 | 0.30 | 0.10 | 0.05 |

With `k=2`, only A and B remain. With `p=0.80`, A and B also remain since `0.55+0.30=0.85\geq0.80`; after renormalization, sampling probabilities are roughly 0.647 for A and 0.353 for B. Depending on the tool, top-k and top-p can combine with temperature and other stopping rules.

```mermaid
flowchart TD
    A["Input context + generated tokens"] --> B["Model computes next-token logits"]
    B --> C["Apply temperature"]
    C --> D["Filter candidates via top-k / top-p if configured"]
    D --> E["Select token: greedy or sampled"]
    E --> F["Append token to sequence"]
    F --> G{"Finished?"}
    G -->|"No"| A
    G -->|"Yes"| H["Final response"]
```

Low-randomness generation makes A/B comparisons easier during testing, though exact reproducibility still depends on model version, server setup, tokenizer, and floating-point execution. For critical applications, never use "identical prompt gives identical answer" as the sole quality criterion.

## 9. Evaluating Model Outputs: Probability Is Only Part of the Picture

To assess reliability, match evaluation to **output type and intended use**:

| System | Quality to Evaluate | Appropriate Verification |
|---|---|---|
System error classifier | Class correctness and probability alignment with actual rates | Accuracy/precision/recall/F1, Brier/log loss, reliability diagram |
| API traffic forecaster | Error magnitude, prediction intervals, future coverage | MAE/RMSE, interval coverage rate |
| Invoice field extractor | Whether extracted values match source | Compare against labeled ground truth, validate format and source spans |
| Document Q&A assistant | Whether claims are source-supported without omitting key facts | Check each claim against documents, evaluate on benchmark Q&A sets |
| Code generation assistant | Whether code runs and meets requirements | Automated tests, static analysis, performance checks, security review as needed |
| Decision-support assistant | Whether suggestions are safe, valid, and helpful | Constraint checks, scenario testing, outcome monitoring |

### 9.1. For Text, Verify Claim by Claim

Rather than asking "does the answer sound confident?", decompose it into **verifiable claims**, e.g.:

> "Library X version Y provides function `async_retry` with parameter `max_delay`."

Check at least two things: does `async_retry` exist in version Y, and does its signature include `max_delay`? If a source confirms only the first point, that is insufficient evidence for the second.

Practical verification workflow:

1. Identify task type and harm if the answer is wrong.
2. Break key claims into items that can be looked up or tested.
3. Cross-check against trusted docs, databases, or execution environments.
4. Clearly label **verified**, **unverified**, or **contradicts source**.
5. When data is missing, give a conditional answer, suggest further checks, or escalate to an owner.

Cited sources must be checked too: a valid-looking URL does not prove the referenced passage actually supports the claim.

### 9.2. Evaluating Abstention and Escalation

In risky systems, configure an **abstention threshold** or escalation path. For example, a classifier acts automatically only when top-class probability exceeds a threshold chosen on validation, routing all other cases to human review.

Track simultaneously:

- **Coverage:** fraction of cases handled automatically.
- **Risk/error:** error rate among automatically handled cases.
- **Escalation cost:** time and resources spent on manual review.

Raising a threshold shrinks automated coverage; error rates on the remaining cases **are not guaranteed to fall** if confidence scores poorly reflect actual risk. Empirically plot the coverage–risk curve.

## 10. Mitigating Model Limits Through System Design

Prompt tweaks or lower temperature cannot eliminate all errors. Place the model inside a data and verification pipeline that software can observe, verify, and govern.

### 10.1. Source Retrieval and Structural Validation

**Retrieval-augmented generation (RAG)** supplies retrieved passages to the model before generating a response. This helps ground answers in organizational records or specific doc versions, though risks remain if wrong documents are retrieved, sources are outdated, or the model extrapolates beyond evidence.

Illustrative architecture:

```mermaid
flowchart LR
    A["User request"] --> B["Determine task and permitted data"]
    B --> C["Retrieve versioned information"]
    C --> D["Model generates proposal"]
    D --> E["Validate structure, sources, and rules"]
    E --> F{"Sufficiently grounded and safe?"}
    F -->|"Yes"| G["Return sourced output / permitted action"]
    F -->|"No"| H["State limitations or route to human review"]
    G --> I["Log and monitor outcome"]
    H --> I
```

When a model outputs JSON or API parameters, enforce parsers, **schema validation**, type constraints, and business rules to catch invalid outputs. For arithmetic, invoke an independent calculator rather than trusting model-generated digit strings.

### 10.2. Connection to Computer Science Foundations

| Fundamental Concept | Connection to Evaluating AI Outputs |
|---|---|
| **Information representation** | Logits, probability vectors, tokens, labels, evidence, and verification statuses are distinct types; never conflate their meanings |
| **Logic** | Distinguish assumptions, preconditions, evidenced inferences, and unproven claims |
| **Algorithms** | Softmax, sampling, search, entropy, calibration, and verification follow explicit step-by-step procedures |
| **Data structures** | Probability arrays, label tables, retrieved document sets, and prediction-state caches |
| **Complexity** | Repeated sampling, ensembles, retrieval, and extra checks all add compute cost |
| **Operating systems and networks** | API latency, memory limits, model versions, connection errors, and system load alter runtime behavior |
| **Databases** | Require reliable sources, timestamps, access controls, and audit trails of verified outcomes |

For example, normalizing probabilities across `k` classes takes roughly `O(k)` operations for softmax; multi-draw sampling and source cross-checking increase end-to-end latency. Never optimize token generation speed alone—balance reliability, cost, and responsiveness.

### 10.3. Post-Deployment Evaluation and Monitoring

A trustworthy operational workflow should:

1. **Define outputs:** labels, numbers, text, or actions; specify which results need verification.
2. **Keep test sets independent:** never reuse final test scores to iterate on configuration.
3. **Measure relevant qualities:** beyond pass/fail, check calibration, rare cases, uncertainty, and error costs.
4. **Track provenance and versions:** bind models, prompts, tokenizers, retrieval corpora, and evaluation criteria to versions.
5. **Handle low certainty cleanly:** refuse to guess, ask for evidence, or escalate when necessary.
6. **Monitor changes:** inspect accuracy as real labels arrive, input shifts, stale sources, or external tool failures.

Especially when systems significantly affect users or infrastructure, fluent output must be treated as a **verifiable proposal**, never sufficient proof for autonomous execution.

## 11. Practice Scenarios

### Scenario A: Classifier Outputs 0.97

A server-log classifier assigns 0.97 to "disk failure." An engineer notices the log comes from a brand-new hardware generation absent from training data.

**Analysis:** 0.97 is a score assigned across known classes. Out-of-distribution inputs can make predicted probabilities unreliable. Cross-check with hardware diagnostics, track performance on the new generation, and consider an OOD fallback path.

### Scenario B: Language Model Gives Identical Answers Every Time

An assistant always outputs the exact same function name when temperature is lowered near 0, yet that function does not exist in the installed library version.

**Analysis:** low variation shows deterministic decoding, not factual accuracy. Check API documentation for the exact version or test execution in an isolated environment.

### Scenario C: 100 Predictions Near 0.8

Among 100 cases assigned a positive probability near 0.8, only 58 are truly positive.

**Analysis:** this sample indicates overconfidence around 0.8. Check sample size, distribution, and additional data before drawing firm conclusions; then evaluate calibration and distribution shift.

### Scenario D: Assistant Cites a Doc Yet Over-Extrapolates

A document states "the system supports HTTP/2." The assistant replies "the system requires HTTP/2 and does not support HTTP/1.1."

**Analysis:** the citation supports "HTTP/2 is supported"; it does not prove exclusion of HTTP/1.1. Break claims apart and verify each individually instead of treating one citation as blanket proof.

## 12. Self-Check Questions

**1. Which distribution has higher entropy: `[0.5, 0.5]` or `[0.95, 0.05]`?**

The first. It splits probability evenly between classes, expressing higher uncertainty in the **predicted distribution**; that alone does not mean the second model is more accurate.

**2. If a model writes "I am 99% sure," does that mean the answer's correctness probability is 0.99?**

No. That may simply be generated text. Interpreting a number as quantitative confidence requires defined targets, probability estimation, and verified calibration.

**3. Why can an alert system catching 90% of incidents still produce a high false-alarm rate?**

Because incidents may be rare overall. Both prior incident prevalence and the false-alarm rate on normal intervals must be considered together.

**4. Does lowering temperature fix hallucinated API names?**

No. It mainly reshapes token sampling probabilities. Verifying API names requires documentation or checks external to the model.

**5. When serving an entirely new type of request, should we trust the top softmax probability as usual?**

Do not rely on that number alone. Check whether the input is out-of-distribution, re-evaluate on new data, and apply appropriate verification.

## 13. Key Takeaways

**Probability** describes likelihoods within a specific model and context. **Uncertainty** reflects missing information, data, or knowledge; it stems from noise, model limits, and environmental change. **Calibration** checks whether predicted probabilities match empirical frequencies across many examples.

For generative models, **token or sequence probability is not correctness probability**. Temperature, top-k, and top-p govern token sampling; they do not replace checking facts, source code, or authoritative data. Reliable AI systems combine independent evaluation, evidence verification, programmatic checks, and clear handling when evidence falls short.

Before trusting an AI output, ask: **"What does this probability refer to? Where does uncertainty remain? What evidence verifies the conclusion?"** Those three questions turn surface confidence into an engineering decision grounded in evidence.
