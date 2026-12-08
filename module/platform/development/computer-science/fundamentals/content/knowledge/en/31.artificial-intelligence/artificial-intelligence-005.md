# Training, Inference, and Differences in Execution Cost

## 1. Two Distinct Tasks in an Artificial Intelligence System

An artificial intelligence (AI) system can learn from examples to create a model, then use that model to handle new requests. The two most important activities are:

- **Training:** finding or adjusting the model's **parameters** based on data and a learning objective.
- **Inference:** using a model with existing parameters to compute outputs for new data, such as predicting labels, scoring recommendations, or generating answers.

In the **Artificial Intelligence** chapter of **COMPUTER_SCIENCE_FUNDAMENTALS**, this distinction connects directly to familiar computer science concepts: algorithms, data structures, computational complexity, memory management, parallel processing, operating systems, networks, and databases.

**Learning-platform example:** To recognize whether an answer belongs to "data structures" or "computer networks," a system can train a classifier on many labeled answers. When a learner enters a new answer, the system runs inference to predict the topic. There is no need to retrain the model on every single request; however, after some time, the system may retrain using new data if warranted.

### Learning Objectives

After this lesson, learners will be able to:

1. Describe the inputs, computations, and outputs of training compared with inference.
2. Explain the roles of loss functions, backpropagation, optimization algorithms, and model parameters.
3. Estimate computational cost using sample count, iteration count, model size, and inference request volume.
4. Distinguish **computational cost**, **memory**, **latency**, **throughput**, and **total operating cost**.
5. Analyze how to choose models, hardware, and optimization techniques for a practical scenario.

## 2. A Model Is a Parameterized Function

Consider a model with input \(x\), output \(\hat{y}\), and parameter set \(\theta\):

\[
\hat{y}=f_{\theta}(x).
\]

For classification, \(\hat{y}\) can be class scores or probabilities; for regression, it can be a number; for language models, outputs are typically constructed by predicting the next token repeatedly.

- **During inference**, the program receives \(x\), reads parameters \(\theta\), computes \(f_{\theta}(x)\), and returns the result.
- **During training**, the program requires sample data \(D=\{(x_i,y_i)\}_{i=1}^{N}\), measures error, and updates \(\theta\) so the model produces outputs better aligned with the target.

Not every AI system learns this way. Rule-based systems may have no trainable parameters; some unsupervised, reinforcement learning, or search techniques use different learning signals and procedures. In this lesson, **supervised learning with gradient-based optimization** is used to illustrate computations and costs.

| Question | Training | Inference |
| --- | --- | --- |
| Purpose | Adjust the model to reduce error against an objective | Use the model to generate outputs |
| Typical inputs | Data, labels/learning signals, current parameters, optimizer configuration | New data, trained parameters, runtime configuration |
| Primary outputs | Updated parameter set, training statistics, saved model checkpoint | Predictions, scores, classifications, or generated content |
| Computation | Run model, compute loss, gradients, parameter updates | Primarily forward execution of the model |
| Frequency | Batch, scheduled intervals, or continuous depending on the system | On-demand or in batches |
| Operational traits | Often requires large data, memory, and iterative compute | Often prioritizes response time and serving many requests |
| Parameters modified? | Yes | Normally no |

## 3. How Does Training Work?

### 3.1. From Data to Loss Function

Given \(N\) training examples and a per-sample error function \(\ell\), one way to define the objective is:

\[
L(\theta)=\frac{1}{N}\sum_{i=1}^{N}\ell(f_\theta(x_i),y_i).
\]

The **loss** function indicates how far the current model deviates from the chosen target. An optimizer such as **stochastic gradient descent (SGD)** updates parameters in the direction that lowers loss:

\[
\theta_{t+1}=\theta_t-\eta\nabla_{\theta}L_B(\theta_t).
\]

Where:

- \(\eta\) is the **learning rate**.
- \(B\) is a **mini-batch**, the group of examples used for one update step.
- \(\nabla_{\theta}L_B\) is the **gradient**, showing how loss changes with respect to each parameter.

For neural networks, computing gradients normally uses **backpropagation** combined with the chain rule from calculus. Parameter updates may use SGD, Adam, or another optimizer.

### 3.2. Steps in a Training Loop

~~~mermaid
flowchart TD
    A["Training dataset"] --> B["Select mini-batch"]
    B --> C["Forward pass: compute predictions"]
    C --> D["Compute loss function"]
    D --> E["Backward pass: compute gradients"]
    E --> F["Optimizer updates parameters"]
    F --> G{"More training steps?"}
    G -- "Yes" --> B
    G -- "No" --> H["Evaluate and save model"]
    H --> I["Deploy for inference serving"]
~~~

An **epoch** is one pass through the entire training dataset under the chosen procedure. With \(N\) samples and mini-batch size \(B\), the number of update steps per epoch is typically around \(\lceil N/B\rceil\). Training for \(E\) epochs yields roughly \(E\lceil N/B\rceil\) update steps; the exact step count can differ with special sampling, dropping the final incomplete batch, or early stopping.

Training is not just arithmetic. Data must also be read from storage, decoded, cleaned, transformed, and transferred into compute device memory. In multi-machine setups, nodes must also exchange gradients or parameters over the network to coordinate.

### 3.3. Training, Validation, and Test Data

Three datasets serve three different roles:

| Dataset | Role | Used to Update Parameters Directly? |
| --- | --- | --- |
| **Training** | Compute loss and gradients to learn | Yes |
| **Validation** | Choose hyperparameters, monitor overfitting, decide early stopping | No, in standard splitting workflows |
| **Test** | Final evaluation on data unused during model selection | No |

If test set feedback is used repeatedly to tweak the model, evaluation becomes overly optimistic. For time-ordered data, splits should also reflect deployment timing to limit **data leakage**.

## 4. Hand-Calculated Example: How One Training Step Differs from One Inference Call

Consider a linear regression model:

\[
\hat{y}=wx+b.
\]

Suppose an example has \(x=2\), true value \(y=5\), and initial parameters \(w=1,\ b=0\). We use a per-sample loss:

\[
\ell=\tfrac12(\hat{y}-y)^2.
\]

**Step 1 – Forward pass:** \(\hat{y}=1\times2+0=2\).

**Step 2 – Measure error:** \(\ell=\tfrac12(2-5)^2=4.5\).

**Step 3 – Compute gradients:**

\[
\frac{\partial\ell}{\partial w}=(\hat{y}-y)x=(-3)\times2=-6,\quad
\frac{\partial\ell}{\partial b}=\hat{y}-y=-3.
\]

**Step 4 – Update with \(\eta=0.1\):**

\[
w_{\mathrm{new}}=1-0.1(-6)=1.6,\qquad
b_{\mathrm{new}}=0-0.1(-3)=0.3.
\]

On the next pass over this same input, the prediction is \(1.6\times2+0.3=3.5\), lowering the loss to \(1.125\). This illustrates **one update step**; it does not prove the model generalizes well to unseen data.

By contrast, a single **inference** call only computes \(wx+b\) with current parameters. No ground-truth \(y\) is needed, no gradients are computed, and \(w,b\) do not change.

### 4.1. Minimal Python Code

This snippet implements linear regression with pure-Python loops to highlight the difference. For large problems, machine learning frameworks use matrix operations and specialized hardware far more efficiently.

~~~python
# Illustrative data: target pattern y = 2*x + 1
train_data = [(0.0, 1.0), (1.0, 3.0), (2.0, 5.0), (3.0, 7.0)]
w, b = 0.0, 0.0
learning_rate = 0.1

def predict(x, weight, bias):
    # Inference: only compute output, do not update parameters
    return weight * x + bias

# Train via gradient descent on the whole small dataset
for epoch in range(300):
    grad_w, grad_b = 0.0, 0.0

    for x, y in train_data:
        error = predict(x, w, b) - y
        grad_w += error * x
        grad_b += error

    n = len(train_data)
    w -= learning_rate * grad_w / n
    b -= learning_rate * grad_b / n

# After training: keep w, b fixed when serving predictions
new_x = 4.0
print(f"Learned parameters: w={w:.3f}, b={b:.3f}")
print(f"Prediction for x={new_x}: {predict(new_x, w, b):.3f}")
~~~

Notice: the <code>for epoch</code> loop and the <code>grad_w</code>, <code>grad_b</code> calculations serve training only; the final <code>predict</code> call is inference. A production system also adds saving/loading models, independent evaluation, and version control.

## 5. Why Is Training Usually More Expensive Than One Inference Call?

### 5.1. More Computation Per Example

A **forward pass** turns inputs into outputs. Training a neural network must also:

1. Store or recompute intermediate values needed for differentiation.
2. Run a **backward pass** to compute gradients.
3. Update many parameters using an optimizer.
4. Repeat these steps across many mini-batches over many epochs or training steps.

Meanwhile, inference normally executes only the forward pass; many frameworks disable gradient-graph tracking to cut compute and memory overhead.

For certain dense neural networks, a common rule of thumb is that forward + backward in a training step takes **several times** the cost of a single forward pass. However, no single constant factor fits all models: architecture, optimizer, batch size, sequence length, implementation, and hardware all shift the ratio.

### 5.2. Memory in Training vs. Inference

| Data Held in Memory | Training | Inference |
| --- | --- | --- |
| Model parameters (weights) | Required | Required |
| Intermediate activations | Usually retained for gradients or recomputed in backward | Mostly needed only for active operations; often freed earlier |
| Parameter gradients | Required for gradient-based learning | Usually not needed |
| Optimizer state, e.g., Adam moments | Can be substantial | Not needed for inference alone |
| Data batch | Yes | Possibly |
| Autoregressive Transformer KV cache | Depends on training setup | Often crucial during sequential token generation |

Hence, the same model generally demands more memory during training. Even so, language model inference with **very long contexts**, **large batches**, or high concurrency can still consume heavy memory due to the KV cache and temporary buffers.

### 5.3. Data, Hardware, and Network Communication

GPUs and AI accelerators suit massively parallel matrix operations. In distributed training, devices must transfer data or synchronize gradients; network bandwidth and latency can become bottlenecks. In inference, sending requests, loading models, and returning results can also dominate response time for small models.

Operating systems and runtimes schedule tasks, allocate memory, and access devices; storage systems and databases handle reading training datasets, loading checkpoints, saving outputs, and monitoring operations. **Actual computational cost** therefore depends on far more than arithmetic operation counts alone.

## 6. Estimating Cost with Algorithmic Complexity

### 6.1. Basic Cost Model

Let:

- \(N\): number of training samples;
- \(E\): number of epochs;
- \(c_{\mathrm{train}}\): average cost to process **one sample in one epoch**, including amortized forward/backward/update work;
- \(Q\): total number of inference requests;
- \(c_{\mathrm{infer}}\): average cost to process **one request**.

We have an approximate model:

\[
C_{\mathrm{training}}\approx E\,N\,c_{\mathrm{train}}+C_{\mathrm{prep}},
\]

\[
C_{\mathrm{inference,\ total}}\approx Q\,c_{\mathrm{infer}}+C_{\mathrm{serving}}.
\]

Here preparation cost can include data processing and evaluation; serving cost can include model loading, idle-ready servers, networking, storage, and monitoring. Quantities must share **the same unit** (such as GPU-seconds, operations, or currency) before adding and comparing.

For a fixed model and input size, if per-sample cost is roughly stable, increasing epochs or samples grows training work nearly linearly. However, total wall-clock time can scale nonlinearly due to batching, parallelization, I/O, and communication.

### 6.2. Model Size and Input Length

A fully connected layer mapping a \(d\)-dimensional vector to an \(h\)-dimensional vector performs about \(O(dh)\) multiply-add operations per sample (ignoring constant factors and bias details). Across many layers, cost depends on total transform sizes and how often they run.

For a standard **self-attention** layer, attention cost over sequence length \(L\) and hidden width \(d\) is commonly approximated as \(O(L^2d)\); linear projections contribute roughly \(O(Ld^2)\). These proportions change with alternative architectures or attention techniques. As \(L\) grows, attention compute and memory can become substantial.

For **dense** language Transformers under common assumptions, people sometimes use the rough approximation:

\[
\text{Training FLOPs}\approx 6PT,
\qquad
\text{Forward FLOPs}\approx 2PT,
\]

where \(P\) is parameter count and \(T\) is tokens processed. This is strictly an **order-of-magnitude estimate**; it omits or simplifies attention details, embeddings, optimizers, and infrastructure overhead. In particular, one must never deduce that training time or dollars is always exactly three times inference: the two workloads typically differ greatly in token counts, batching, hardware utilization, and serving patterns.

### 6.3. Compute Cost Differs from Time and Money

| Metric | Example Unit | Question |
| --- | --- | --- |
| **Operation count** | FLOPs (floating-point operations) | How much arithmetic work does the algorithm require? |
| **Processing rate** | FLOP/s, tokens/s, requests/s | How much can the system process per second? |
| **Single-request time** | milliseconds, seconds | How long must a user wait? |
| **Peak memory** | GB RAM/VRAM | Is there enough memory to run this configuration? |
| **Device utilization** | GPU-seconds, GPU-hours | How long were total compute resources occupied? |
| **Financial cost** | cost/training run, cost/1,000 requests | How much must be paid for infrastructure and services? |
| **Energy** | kWh | How much electricity does the workload consume? |

Two programs with identical FLOP counts can take different times if one stalls on memory reads or network waits while the other saturates parallel compute. Hardware rental rates, idle ratios, memory, networking, storage, cooling, and billing models also affect monetary cost.

## 7. Language Model Inference Has Distinct Characteristics

Inference for a small classifier is typically a single forward pass. Autoregressive language model inference generating multiple tokens has two key stages:

1. **Prefill:** processes input tokens (the prompt), builds context representations, and usually populates the KV cache.
2. **Decode:** generates new tokens one by one; each new token depends on previous tokens, so the entire output sequence cannot be parallelized in the same way as prefill.

~~~mermaid
flowchart LR
    A["Prompt: L input tokens"] --> B["Prefill"]
    B --> C["State / KV cache"]
    C --> D["Generate token 1"]
    D --> E["Update cache"]
    E --> F["Generate token 2"]
    F --> G["... until stop"]
~~~

The KV cache avoids recomputing keys/values for prior tokens across many architectures, improving decode efficiency. In return, cache memory grows with retained token count and concurrent sequences served. Managing, sharing, or bounding the KV cache is therefore a major data-structure and memory-management challenge.

### 7.1. Why Long Prompts and Long Answers Cost Differently

A language model may serve two requests:

- **Request A:** short prompt, generating 800 tokens.
- **Request B:** very long prompt, generating 30 tokens.

Request A executes many sequential decode steps; Request B has heavy prefill work but few decode steps. Looking only at **total tokens** is therefore sometimes insufficient to predict latency. Serving systems often track:

- **Time to first token (TTFT):** time until the first output token arrives; influenced by queuing, prefill, and overhead.
- **Time per output token (TPOT):** average time per subsequently generated token under a specific measurement definition.
- **Total latency:** time from sending a request until receiving the complete response.
- **Throughput:** tokens or requests processed per unit time.

**Batching** processes multiple requests concurrently to utilize GPUs. Large batches can raise throughput yet add queuing delay or memory pressure. An interactive tutor may prioritize TTFT and latency; a batch job grading thousands of submissions may prioritize throughput and cost per submission.

## 8. One-Time vs. Recurring Cost: The Break-Even Problem

Training usually incurs a **large upfront cost**, whereas inference incurs a **per-use recurring cost**. Over millions of requests, total inference cost can far exceed initial training cost.

Consider two options for the same classification task, with **hypothetical figures strictly for practicing the calculation**:

| Assumption | Option A: Train a Task-Optimized Model | Option B: Use an Off-the-Shelf Model |
| --- | ---: | ---: |
| Additional initial training resource | 500 GPU-hours | 0 GPU-hours |
| Average inference resource per request | 0.6 GPU-seconds | 1.5 GPU-seconds |
| Output quality | Assumed to meet requirements | Assumed equivalent |

Assume the same GPU type, identical time accounting, no other infrastructure differences, and ignore data preparation time, licensing fees, or queuing delays.

For \(Q\) requests:

\[
C_A(Q)=500+\frac{0.6Q}{3600}\quad\text{(GPU-hours)},
\]

\[
C_B(Q)=\frac{1.5Q}{3600}\quad\text{(GPU-hours)}.
\]

Break-even satisfies \(C_A(Q)=C_B(Q)\):

\[
500=\frac{(1.5-0.6)Q}{3600}
\quad\Rightarrow\quad Q=2\,000\,000\ \text{requests}.
\]

| Total Requests | Option A (GPU-hours, approx.) | Option B (GPU-hours, approx.) | Lower GPU-Hour Option |
| --- | ---: | ---: | --- |
| 100,000 | 516.7 | 41.7 | B |
| 2,000,000 | 833.3 | 833.3 | Tied |
| 5,000,000 | 1,333.3 | 2,083.3 | A |

This break-even point is **not a real price forecast**. Hardware differences, batchability, API pricing, storage, retraining needs, and accuracy requirements can alter the conclusion. If model A falls below acceptable accuracy, saving GPU-hours does not make it the right choice.

### 8.1. Choosing Across the Full Lifecycle

A broader view:

\[
\begin{aligned}
C_{\mathrm{lifecycle}}
=&\ C_{\mathrm{data}}+C_{\mathrm{training}}+C_{\mathrm{evaluation}}\\
 &+C_{\mathrm{inference}}+C_{\mathrm{operations}}+C_{\mathrm{updates}}.
\end{aligned}
\]

Always specify the **time horizon**: total cost over one month, one year, or the product's lifetime. For services with bursty traffic, keeping servers provisioned during idle periods still incurs cost. With pay-per-request APIs, the cost structure differs again.

## 9. When to Retrain, Fine-Tune, or Run Inference Only?

Common options:

| Approach | Additional Work | When Suitable? | Key Considerations |
| --- | --- | --- | --- |
| **Use an existing model** | Mainly inference and evaluation on your data | Common tasks, little labeled data, fast deployment | Fit, per-request cost, privacy |
| **Fine-tuning** | Further training starting from an existing model | Need to adapt behavior/format or boost accuracy on a specific task | Data quality, overfitting risk, version maintenance |
| **Train from scratch** | Build and train a new model | Highly specialized requirements with matching data and resources | High development, compute, and evaluation cost |
| **Retrieval-augmented generation (RAG)** | Index documents, retrieve context, feed to model | Need answers grounded in up-to-date documents | Embedding/index/retrieval cost, prompt length, source quality |
| **Simpler model** | Train or configure a compact algorithm | Classification/regression with good features needing clarity or speed | May lack capacity for complex problems |

**RAG does not mean retraining a generative model.** It typically adds a retrieval step from a database or index before inference. Search, embedding, and context-token costs must still be included in total system cost.

In many systems, the lifecycle looks like this:

~~~mermaid
flowchart TD
    A["Collect and inspect data"] --> B["Train / fine-tune"]
    B --> C["Evaluate on held-out set"]
    C --> D{"Meets requirements?"}
    D -- "No" --> A
    D -- "Yes" --> E["Version and deploy"]
    E --> F["Serve inference for new requests"]
    F --> G["Monitor quality, latency, cost"]
    G --> H{"Signs update needed?"}
    H -- "Yes" --> A
    H -- "No" --> F
~~~

Evaluation criteria must be defined before deciding to update. New data is not automatically good training data; it may contain wrong labels, noise, private information, or unrepresentative feedback.

## 10. Reducing Cost: Optimizing the Right Phase

### 10.1. For Training

| Measure | Savings Mechanism | Trade-offs or Risks |
| --- | --- | --- |
| Pick a smaller, task-appropriate model | Cuts compute and memory | May reduce quality on hard tasks |
| Fine-tune instead of training from scratch | Reuses learned parameters | Still needs suitable data and testing |
| Parameter-efficient fine-tuning (e.g., LoRA) | Updates only a small set of added parameters | Not every task reaches target quality; forward/backward still cost resources |
| Mixed precision | Uses memory-saving/faster numeric formats on supporting hardware | Requires numerical stability checks |
| Sensible batch size and gradient accumulation | Balances GPU utilization and memory limits | Increases accumulation steps, affecting runtime |
| Activation checkpointing | Recomputes selected activations instead of storing all | Saves memory at the expense of extra compute |
| Early stopping | Stops when validation stops improving meaningfully | Requires reliable criteria and validation data |
| Clean and curate high-value data | Reduces wasted training on bad/duplicate samples | Risks losing diversity if filtered improperly |

### 10.2. For Inference

| Measure | Mechanism | Trade-offs or Risks |
| --- | --- | --- |
| **Quantization** | Store and compute with fewer-bit numeric representations | Can reduce accuracy; hardware-dependent |
| **Batching / continuous batching** | Group requests to utilize hardware | Requires coordinating queues, latency, and memory |
| **Caching** | Reuse intermediate results or outputs under matching conditions | Requires validity, version, and access-control management |
| **Cap context / output tokens** | Reduces prefill/decode compute | May omit information or truncate answers |
| **Route by task difficulty** | Simple tasks use compact models; hard tasks use stronger models | Needs a reliable router and clear criteria |
| **Optimize KV cache** | Cuts recomputation and organizes token-generation memory | Complex cache management; memory pressure under high load |
| **Distillation** | Train a small model from a large one for cheaper serving | Adds training cost and risk of quality loss |

Optimizing one stage can **increase cost in another**. For example, distillation adds a training run to lower repeated inference costs; activation checkpointing reduces training memory yet increases compute; batching cuts per-request average cost yet can raise wait time.

## 11. Evaluating Performance and Cost Fairly

When comparing two models or two deployments, standardize:

1. **Task and output quality:** identical evaluation dataset and pass criteria (e.g., accuracy, F1, acceptable error).
2. **Hardware and environment:** record CPU/GPU type, memory, resource allocation, software versions, and concurrency level.
3. **Workload:** identical batch size, input/output lengths, or realistic request distributions.
4. **Metrics:** training time, GPU-hours, peak memory, TTFT, p50/p95 latency, and throughput; state clearly whether network/queuing time is included.
5. **Measurement conditions:** warm-up, repetitions, variance; distinguish single-machine benchmarks from multi-user service results.

**p95 latency** is the value not exceeded by roughly 95% of observations; it reveals the tail of slow requests. Even when average latency is low, high p95 makes many users experience sluggish responses. Conversely, batch pipelines may tolerate long waits to maximize throughput.

### 11.1. Metric Recording Template

| Metric | Design A | Design B |
| --- | --- | --- |
| Quality on the same test set | ... | ... |
| Training / fine-tuning duration | ... | ... |
| GPU-hours for training | ... | ... |
| Peak memory | ... | ... |
| p50 / p95 latency | ... | ... |
| Requests per second | ... | ... |
| Cost per 1,000 requests | ... | ... |
| Total cost at expected traffic | ... | ... |

This is a template for recording measurements; never fill in results without measuring. For rough electricity estimates, one can multiply **average power (kW) × duration (hours)** to get kWh, while specifying whether CPUs, memory, networking gear, and data-center cooling are included.

## 12. Common Misconceptions

**"Once training finishes, there are no more costs."** False. Serving inference, model loading, storage, networking, monitoring, and maintenance all cost resources; at high request volumes, inference often dominates.

**"Inference is always fast and cheap."** Not necessarily. Very large models, long prompts, many generated tokens, or high concurrency can make inference resource-heavy and slow. One training run on small data can cost less than one massive inference workload.

**"More FLOPs means proportionally higher latency."** Incomplete. Parallelism, memory bandwidth, data-loading throughput, networking, and queuing often govern wall-clock time.

**"More epochs always improve the model."** False. The model can overfit the training set; rely on validation and out-of-sample quality.

**"Quantization always preserves model quality."** Not guaranteed. Quality, stability, and speed must be re-evaluated on the actual serving hardware.

**"Every query to a model triggers training."** Normally false. Inference does not automatically update weights. A system may log history or update a database, which does not mean model parameters were retrained.

## 13. Practice Exercises

### Exercise 1: Computing Training Steps

A dataset has 48,000 samples, batch size is 128, and training runs for 5 epochs. Assume each epoch uses every sample once without dropping the last batch. Calculate the batches/update steps per epoch and total update steps.

**Hint:** \(\lceil48{,}000/128\rceil=375\); total is \(375\times5=1{,}875\) steps.

### Exercise 2: Lifecycle Comparison

Option X takes 120 GPU-hours to fine-tune and then uses 0.2 GPU-seconds per request. Option Y requires no fine-tuning and uses 0.8 GPU-seconds per request. Both achieve equivalent quality and run on the same GPU type.

Compute the GPU-hour break-even point; explain two additional factors that could change the conclusion in real deployment.

**Reference answer:** \(120\times3600/(0.8-0.2)=720{,}000\) requests. Outcomes also depend on data/maintenance costs, concurrency, memory, batchability, and billing models.

### Exercise 3: Designing an AI Tutor

An online learning platform needs to answer questions based on a curriculum updated weekly. Analyze three directions:

- Using an existing language model with a fixed prompt.
- Using RAG to retrieve updated documents from a database.
- Fine-tuning a model on Q&A examples.

For each direction, describe what data must be prepared, which steps are training versus inference, prominent cost drivers, quality risks, and how to evaluate quantitatively. Explain why **constantly changing documents** make retrieval useful, while still requiring source accuracy and access-permission checks.

## 14. Summary

Training optimizes **parameters** across repeated passes over data; inference uses **existing parameters** to produce outputs for new requests. Training typically involves forward passes, backward passes, updates, and optimizer state memory, whereas inference prioritizes efficient serving for latency and throughput. For language models, prefill, sequential decode, and KV cache management are distinct factors to consider.

Proper cost analysis examines the **entire lifecycle**: data, training, evaluation, inference, hardware, storage, networking, and updates. Choose models by balancing **quality requirements**, **resources**, **latency**, and **expected request volume**, rather than relying solely on parameter counts or single-run prices.

### Further Reading

- [Google – Machine Learning Crash Course](https://developers.google.com/machine-learning/crash-course): concepts of models, data, loss functions, and optimization.
- [PyTorch – Automatic Differentiation with torch.autograd](https://docs.pytorch.org/tutorials/beginner/basics/autogradqs_tutorial.html): how frameworks compute gradients for training.
- [PyTorch – Optimization Loop](https://docs.pytorch.org/tutorials/beginner/basics/optimization_tutorial.html): example of training loop, loss, and optimizer.
- [Hugging Face – LLM Inference Optimization](https://huggingface.co/docs/transformers/llm_optims): concepts and techniques for optimizing language model inference.
