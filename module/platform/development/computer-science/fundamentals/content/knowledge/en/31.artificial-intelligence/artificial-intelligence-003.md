# Supervised, Unsupervised, and Reinforcement Learning

In artificial intelligence (AI), many systems improve their behavior by learning from data or from the results of interacting with an environment. Three foundational ways to formulate a machine learning problem are **supervised learning**, **unsupervised learning**, and **reinforcement learning (RL)**. They differ first and foremost in the **learning signal the system receives** and the **objective to be optimized**, rather than merely in algorithms or programming languages.

This lesson places these three learning paradigms within computer science foundations: how information is represented as features, how algorithms process data, computational cost, evaluation methods, and integrating models with programs, databases, networks, and real-world systems.

## 1. Big Picture: What Does the System Learn From?

Consider an online learning platform:

- **Supervised learning:** From practice history and known exam outcomes, predict whether a learner is likely to complete the next assessment.
- **Unsupervised learning:** From activity attributes, discover groups of similar learning behaviors when no predefined group labels exist.
- **Reinforcement learning:** An agent tries selecting the next exercise, observes feedback from the learning environment, and adjusts its selection strategy to optimize long-term learning outcomes.

Core differences:

| Criterion | Supervised Learning | Unsupervised Learning | Reinforcement Learning |
|---|---|---|---|
| Data / signal | Input and ground-truth label pairs `(x, y)` | Inputs `x`, without target labels for the learning task | Interactions `(s, a, r, s')`: state, action, reward, next state |
| Main question | "Given this input, what outcome is reasonable?" | "What structure or regularities exist in the data?" | "How should I act to achieve good results over the long run?" |
| Common output | Classifiers, value predictors | Data clusters, compact representations, latent structure | Action-selection policy |
| Learning feedback | Comparing predictions against labels | Designed structural criteria, such as within-cluster distance | Rewards that may arrive after many actions |
| Evaluation | On a separate labeled dataset | Structural quality and utility for the intended goal | Total reward, safety, efficiency across interaction episodes |

```mermaid
flowchart TB
    A["AI Problem"] --> B{"Source of learning signal?"}
    B -->|"Correct output available per example"| C["Supervised learning"]
    B -->|"Data without target labels"| D["Unsupervised learning"]
    B -->|"Action → environment → reward"| E["Reinforcement learning"]
    C --> F["Predict label or value"]
    D --> G["Discover data structure"]
    E --> H["Learn action policy"]
```

This is a **categorization of problem formulations**, not three completely separate kinds of software. One system may use clustering to explore data, a supervised model to forecast, and those forecasts inside a decision-making system.

## 2. Supervised Learning: Learning from Labeled Examples

### 2.1. Inputs, Labels, and Prediction Functions

A supervised training set typically has the form:

\[
D = \{(x_1,y_1),(x_2,y_2),\ldots,(x_n,y_n)\}.
\]

Here, `x_i` is the **feature vector** describing an item, and `y_i` is the observed **target label**. The model learns a function `f_\theta(x)` whose parameters `\theta` are adjusted to make predictions as close as possible to the labels under a loss function.

For example, to predict weekend test completion, `x` could contain the number of exercises practiced and accuracy rate in the **days before the test**; `y` is the known completion outcome from past weeks. Information that only becomes available after the prediction point must not be included in `x`.

Two common forms:

- **Classification:** `y` is a category, such as "spam/not spam" or "bug/no bug." For multiple classes, a model can output probabilities for each class and select an appropriate one.
- **Regression:** `y` is a continuous numeric value, such as task completion time or server resource demand in the coming hour.

Training usually searches for parameters that minimize average loss:

\[
\min_{\theta}\ \frac{1}{n}\sum_{i=1}^{n}
\ell(f_\theta(x_i),y_i).
\]

The loss function `\ell` depends on the task: squared error is common in regression; classification loss functions suited to predicted probabilities are common in classification. Some models also add **regularization** to limit fitting too closely to seen examples.

### 2.2. Workflow

1. **Define the objective:** Predict what, at what point in time, to support which decision?
2. **Prepare labels:** Collect or assign sufficiently reliable labels; check for missing, erroneous, and biased labels.
3. **Represent data:** Convert text, numbers, and events into features. Quantitative attributes on very different scales may need normalization.
4. **Split the dataset:** Training set learns the model; validation set selects configurations; an independent test set estimates final performance.
5. **Train and compare:** Start from a simple model as a baseline; tune configurations using the validation set.
6. **Evaluate and deploy:** Inspect errors across key groups or scenarios, then monitor quality as real-world data shifts.

For time-dependent data, pay attention to temporal order: training on the past and testing on a later period usually reflects production conditions better than random splitting.

### 2.3. Programming Example: k-Nearest Neighbors Classifier

The **k-nearest neighbors (k-NN)** algorithm predicts a label based on the `k` closest labeled points. The Python example below uses two features normalized to 0–1 and illustrative 0/1 labels:

```python
from collections import Counter

# Each record: ([feature_1, feature_2], label)
training_data = [
    ([0.10, 0.20], 0),
    ([0.20, 0.30], 0),
    ([0.80, 0.70], 1),
    ([0.90, 0.80], 1),
]

def predict_knn(features, k=3):
    def squared_distance(record):
        known_features, _ = record
        return sum(
            (a - b) ** 2
            for a, b in zip(features, known_features)
        )

    nearest = sorted(training_data, key=squared_distance)[:k]
    votes = Counter(label for _, label in nearest)
    return votes.most_common(1)[0][0]

print(predict_knn([0.75, 0.65]))  # 1
```

k-NN directly illustrates the intuition "inputs similar to known examples may yield similar outputs." It essentially stores examples during "training," then computes distances at prediction time. The feature values and labels in the snippet are simulated data; practical use requires selecting appropriate features and evaluating the model on unseen data.

### 2.4. Evaluating Supervised Models

For classification, we can examine a **confusion matrix** showing positive/negative predictions versus actual positive/negative outcomes:

| Metric | Meaning | When Useful? |
|---|---|---|
| Accuracy | Proportion of correct predictions overall | Classes are relatively balanced and error costs are similar |
| Precision | Among positively predicted samples, how many are truly positive? | When false alarms are costly |
| Recall | Among truly positive samples, how many were detected? | When missing positives is the main risk |
| F1 | Harmonic mean of precision and recall | When balancing those two metrics is needed |

For regression, **MAE** (mean absolute error) is easy to interpret in target units; **RMSE** (root mean squared error) penalizes large errors more heavily. High training accuracy alone is not enough: a model may **overfit**, memorizing noise instead of generalizing to new data. Conversely, an overly simple model may **underfit**.

For example, if 98% of messages are not spam, a model that always predicts "not spam" achieves 98% accuracy yet detects zero spam. Metrics must therefore be chosen according to business goals and class distribution.

## 3. Unsupervised Learning: Discovering Structure Without Target Labels

### 3.1. What Does the System Try to Find?

In unsupervised learning, the dataset consists primarily of:

\[
D = \{x_1,x_2,\ldots,x_n\}.
\]

There are no target labels `y_i` for the learning task under consideration. The algorithm seeks a **useful structure** defined by its criterion. "Unlabeled" does not mean the algorithm automatically understands the social or business meaning of every group it creates.

Typical tasks:

- **Clustering:** Grouping similar points, such as grouping servers by CPU and memory usage patterns or grouping study styles by behavior.
- **Dimensionality reduction:** Creating representations with fewer variables to assist exploration, compression, or preprocessing. PCA finds directions retaining high variance in suitably transformed data.
- **Anomaly detection:** Finding observations that differ markedly from modeled normal structure. This is a common approach, though some anomaly problems can also be learned supervised when labels exist.

### 3.2. k-Means Example: Distance-Based Clustering

**k-means** represents each cluster by a centroid, then repeats two steps:

1. Assign each point to its nearest centroid.
2. Update each centroid to the mean of its assigned points.

With `k` centroids `\mu_1,\ldots,\mu_k` and cluster assignment `c(i)`, the objective is often written as:

\[
\min_{\mu_1,\ldots,\mu_k,c}\ 
\sum_{i=1}^{n}\|x_i-\mu_{c(i)}\|_2^2.
\]

One-dimensional example: data `[1,2,3,8,9,10]`, choosing `k=2` and initial centroids `1`, `8`. After one assignment and update, we get two groups `[1,2,3]` and `[8,9,10]`, with new centroids `2` and `9`. The algorithm discovers that nearby values form two regions, though it does not know beforehand what names those regions carry.

```python
points = [1.0, 2.0, 3.0, 8.0, 9.0, 10.0]
centers = [1.0, 8.0]  # k = 2, illustrative initialization

for _ in range(10):
    groups = [[], []]
    for value in points:
        cluster = min(
            range(2),
            key=lambda i: abs(value - centers[i])
        )
        groups[cluster].append(value)

    updated = [
        sum(group) / len(group) if group else centers[i]
        for i, group in enumerate(groups)
    ]
    if updated == centers:
        break
    centers = updated

print(groups)   # [[1.0, 2.0, 3.0], [8.0, 9.0, 10.0]]
print(centers)  # [2.0, 9.0]
```

In multidimensional data, each point is a vector; Euclidean distance is commonly used. **Feature scaling** matters: if "duration" spans 0–10,000 while "accuracy rate" spans 0–1, raw distance is easily dominated by duration. k-means is also sensitive to initialization and outliers, and works better for clusters that are relatively compact under the chosen distance; it does not guarantee finding arbitrary cluster shapes.

### 3.3. Evaluating Without Ground-Truth Answers

Having no target labels does not mean results cannot be evaluated. There are at least three perspectives:

1. **Internal criteria:** Are points within the same cluster close together, and are clusters well separated? The silhouette score is one example, though it depends on the chosen distance notion and cluster shape.
2. **Stability:** Does the structure remain similar under reasonable changes to data samples, initialization, or configuration?
3. **Value for the goal:** Do these clusters help explain data, support analysis, or improve downstream processing? Domain expert review or an independent labeled set can be used **strictly for validation**, if available.

One should not assume two clusters mean "strong learners" and "weak learners" merely because the algorithm split the data into two groups. Group names and meanings are **hypotheses requiring verification**, whereas the algorithm merely optimizes its programmed criterion.

## 4. Reinforcement Learning: Learning Action Sequences via Rewards

### 4.1. Fundamental Differences from Supervised Learning

In reinforcement learning, an **agent** takes actions in an **environment**, then receives a new state observation and a reward. Actions can alter the data and subsequent situations the agent encounters.

```mermaid
flowchart LR
    A["Agent"] -->|"Action aₜ"| E["Environment"]
    E -->|"Next state sₜ₊₁ and reward rₜ₊₁"| A
```

Key concepts:

| Notation | Meaning |
|---|---|
| `s_t` | State at time `t`; describes the current situation |
| `a_t` | Action chosen by the agent |
| `r_{t+1}` | Reward returned by the environment after the action |
| `s_{t+1}` | Next state |
| `\pi(a\mid s)` | Policy: rule or distribution for choosing actions given a state |
| `\gamma` | Discount factor, typically between 0 and 1, weighting future rewards |

A common foundational model is the **Markov Decision Process (MDP)**. Under the Markov assumption, the current state contains sufficient relevant information to describe the distribution of next states and rewards given an action. In real applications, constructing a state that satisfies this assumption is challenging, especially when the agent only partially observes the environment.

The agent typically seeks to maximize **expected discounted total reward**:

\[
\mathbb{E}_\pi\left[\sum_{t=0}^{T}\gamma^t r_{t+1}\right].
\]

Rewards are **not ground-truth labels for each action**. For example, an action may reduce immediate payoff yet open the path to a much better outcome many steps later. Hence, reinforcement learning must solve the **credit assignment** problem over time.

### 4.2. Exploration and Exploitation

- **Exploitation:** Choosing the action that currently appears to yield the highest reward.
- **Exploration:** Trying uncertain actions to learn whether they are better.

If an agent only exploits, it easily gets stuck on a decent but suboptimal choice. If it only explores, the system keeps experimenting without leveraging learned knowledge. A simple strategy is **ε-greedy**: choose randomly with probability `\varepsilon`, and otherwise pick the action with the highest estimated value.

In systems affecting real people or hardware, exploration must be bounded by safety rules; an agent should not arbitrarily try every action simply because rewards are unknown.

### 4.3. Q-Learning and a Step-by-Step Example

With small state and action spaces, **Q-learning** can use a table `Q(s,a)` to estimate total future reward when taking action `a` in state `s`. A basic update is:

\[
Q(s,a)\leftarrow Q(s,a)+\alpha\Big[
r+\gamma\max_{a'}Q(s',a')-Q(s,a)
\Big].
\]

Here `\alpha` is the learning rate; `r+\gamma\max_{a'}Q(s',a')` is the **update target**. When `s'` is a terminal state, the future value term is set to 0.

Numeric example: `Q(s,a)=0.30`, `r=0`, `\gamma=0.9`, `\max Q(s',a')=0.80`, and `\alpha=0.5`. The target is `0+0.9\times0.80=0.72`; the updated value is `0.30+0.5(0.72-0.30)=0.51`.

A small Python simulation: an agent starts at cell 0 and needs to reach cell 3 on a line. Each regular step receives `-0.05`, reaching the goal gives `+1` and ends the episode:

```python
import random

random.seed(7)
actions = (-1, 1)                # move left or right
q = {(s, a): 0.0 for s in range(3) for a in actions}
alpha, gamma, epsilon = 0.2, 0.9, 0.2

for episode in range(600):
    state = 0
    for step in range(20):
        if random.random() < epsilon:
            action = random.choice(actions)             # explore
        else:
            action = max(actions, key=lambda a: q[state, a])

        next_state = max(0, min(3, state + action))
        terminal = (next_state == 3)
        reward = 1.0 if terminal else -0.05
        future = (
            0.0 if terminal
            else max(q[next_state, a] for a in actions)
        )

        target = reward + gamma * future
        q[state, action] += alpha * (target - q[state, action])
        state = next_state
        if terminal:
            break

# Run the learned policy without exploration.
state, route = 0, [0]
for _ in range(10):
    action = max(actions, key=lambda a: q[state, a])
    state = max(0, min(3, state + action))
    route.append(state)
    if state == 3:
        break

print(route)  # Typically [0, 1, 2, 3] with this configuration
```

The code uses a simple environment, programmer-defined rewards/penalties, and a small Q-table. In large problems, states may be images, interaction histories, or sensor readings; a Q-table becomes far too large, so many methods use function approximation models. Moreover, poorly designed rewards can cause an agent to game high scores while diverging from the true objective (reward hacking).

### 4.4. Evaluating Reinforcement Learning

Test the learned policy across multiple runs under appropriate conditions and track **total reward**, goal success rate, steps required, outcome variance, and safety limit violations. Compare against baseline policies and evaluate across diverse scenarios rather than only the training environment. For decisions affecting real people, evaluation in simulators or on historical logs has distinct limitations; data collected under an old policy does not automatically prove a new policy will perform well once deployed.

## 5. Framing the Same Problem Under All Three Paradigms

Suppose a program aims to help learners review algorithms:

| Product Need | Usable Data | Suitable Learning Paradigm and Output |
|---|---|---|
| Estimate likelihood of completing next week's test | Pre-test features and outcomes from previous terms | **Supervised:** model predicting completion probability |
| Discover platform usage patterns | Session duration, exercise types chosen, study cadence; no ground-truth group labels | **Unsupervised:** behavioral clusters for experts to analyze |
| Select the next exercise to improve mastery over time | Estimated proficiency state, assigned exercise, post-study feedback | **Reinforcement:** exercise-selection policy based on long-term reward |

These problems are not interchangeable simply because they all involve learner data. If each question has a "correct/incorrect" label, predicting whether an answer is correct is supervised learning. If the system **actively selects questions** and that selection shapes the learner's understanding in later steps, the sequential decision problem may call for reinforcement learning. Even then, RL is unnecessary if a simple rule or predictive model already meets the requirement.

## 6. Choosing a Method from Requirements and Data

Decisions can follow a sequence:

1. **Define the required output.** If predicting a historically recorded value, consider supervised learning. If uncovering latent structure, consider unsupervised learning. If optimizing a sequence of choices affecting an environment, consider reinforcement learning.
2. **Inspect the learning signal.** Are labels sufficient and trustworthy? Which features are legally and practically available at prediction time? For RL, does the reward accurately reflect the goal and appear after actions?
3. **Weigh data, cost, and risk.** Supervised training may need extensive labeling; clustering depends on distance representation; RL often requires many interactions or a simulator.
4. **Establish a baseline.** Compared with manual rules, simple forecasts, interpretable clustering outputs, or fixed policies, does a complex technique truly improve the objective?
5. **Select appropriate validation.** Supervised metrics, unsupervised structural checks, and RL total rewards measure different things.

Hybrid approaches also exist in practice. **Semi-supervised learning** combines a small amount of labeled data with abundant unlabeled data. **Self-supervised learning** derives training signals from the data itself (such as predicting masked parts of text). They explain why the "labeled/unlabeled" boundary in modern systems is not always rigid; nonetheless, the three core paradigms above remain foundational for identifying a problem's feedback structure.

## 7. Connections to Data Structures, Complexity, and System Architecture

### 7.1. Information Representation Determines What Algorithms Can Learn

Computers do not perceive concepts like "diligent studying" or "difficulty level" as abstract meanings. Programs must represent them as numbers, categories, encoded text, vectors, or states. Feature design can impact outcomes just as much as algorithm choice:

- Turn duration, attempt counts, and accuracy rate into well-defined features; handle missing and anomalous values.
- Apply the same scaling rules during training and prediction; never compute scaling parameters from the test set and leak them back into training.
- When clustering, pick distances suited to data types; numeric category codes do not naturally imply meaningful distances.
- In reinforcement learning, define states informative enough for the agent to anticipate action consequences.

### 7.2. Algorithmic Computational Cost

Let `n` be the number of records, `d` the feature dimensionality, `k` the number of clusters/neighbors depending on context, and `I` the number of iterations:

| Algorithm Example | Illustrative Cost / Limit |
|---|---|
| k-NN via full dataset scan | Distance computation takes roughly `O(nd)` per query; storing data takes roughly `O(nd)` |
| Standard k-means | One assignment iteration takes roughly `O(nkd)`; `I` iterations roughly `O(Inkd)` |
| Tabular Q-learning | Storing `Q(s,a)` takes `O(\lvert S\rvert\lvert A\rvert)`; large state/action counts make tables impractical |

These are examples for reasoning about complexity, not a speed ranking of the three paradigms. Actual cost also depends on indexing structures, interaction counts, hardware, specific algorithms, and data collection overhead.

### 7.3. Models Are Components of a Software System

In a real product, algorithms sit inside a pipeline:

```text
Application / sensors
       ↓ events
Queue / API / database
       ↓ data extraction and validation
Preprocessing → Training → Evaluation → Model versioning
                                              ↓
Users ← Application ← Inference / decision service
                                              ↓
                                  Feedback logging and monitoring
```

The operating system allocates CPU/GPU, memory, and processes; the network transports data and inference requests; databases store histories, features, and model versions; algorithms turn data into predictions or actions. If one link fails—such as high network latency, delayed data, inconsistent events, or mismatched feature definitions between training and serving—a model can perform poorly despite strong initial test results.

## 8. Common Conceptual Pitfalls and How to Prevent Them

| Misconception | More Accurate Understanding |
|---|---|
| "Having lots of data is enough for supervised learning." | Target labels, label quality, properly timed features, and suitable evaluation are also required. |
| "High training accuracy proves a model is good." | Generalization must be checked on independent data and compared against a baseline. |
| "Unsupervised learning discovers the right meaningful groups." | Algorithms find structure according to a chosen criterion; business meaning must be verified. |
| "Without labels, results cannot be checked." | Internal criteria, stability, and practical utility can still be assessed. |
| "Rewards are ground-truth answers like labels in supervised learning." | Rewards evaluate action consequences; impacts may appear many steps later. |
| "High reward equals a good outcome for people." | Agents optimize the programmed reward; goals, safety bounds, and unintended side effects must be checked. |
| "A good model lasts forever." | Data distributions, behaviors, and systems change; data and output drift must be monitored. |

Across all learning paradigms, user-collected data must be processed strictly for intended purposes, with restricted access and reduced exposure risk. When a model influences opportunities or important decisions, errors should be evaluated across relevant groups and scenarios, quality metrics should be explainable, and human intervention mechanisms should be designed in.

## 9. Remembering the Essence

**Supervised learning** learns a mapping from inputs to known labels; its central task is **prediction and generalization**. **Unsupervised learning** analyzes inputs without target labels; its central task is **discovering and representing structure**. **Reinforcement learning** learns how to choose actions from rewards over interactions; its central task is **sequential decision making and optimizing long-term outcomes**.

When facing a new AI problem, answer three questions before picking a library or model: **What is the desired output? What signal can the system learn from? By what criteria will results be verified?** From there, choose suitable data representations, algorithms, deployment architecture, and compute budgets.
