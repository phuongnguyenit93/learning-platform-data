# Data, Features, Labels, Models, and Parameters

A traditional program typically takes input and executes rules written by a programmer. In many artificial intelligence (AI) problems, especially **machine learning**, we provide data and a learning procedure so the system adjusts its prediction rules. To understand such a system, we first need to distinguish **data**, **features**, **labels**, **models**, and **parameters** accurately.

These concepts build directly on computer science fundamentals: data must be **represented** with appropriate data types and structures; algorithms **process** data to uncover patterns; and programs **store** models and apply them to solve practical problems. These distinctions also explain why a model can be wrong even when the source code runs cleanly.

## Learning Objectives

After this lesson, you will be able to:

1. Identify a data record, an input feature, and a target label in a concrete problem.
2. Distinguish a **model** from a **training algorithm**, and **learned parameters** from **designer-chosen hyperparameters**.
3. Trace the path from raw data to prediction and explain the role of a loss function.
4. Recognize common risks: noisy labels, unavailable features, data leakage, skewed data, and unreliable evaluation.
5. Read a small Python example in which model parameters are updated from data.

## 1. Big Picture: From Examples to Predictions

Suppose we need to build an application that classifies messages as **normal** or **spam**. We have labeled messages to serve as examples. A machine learning method can learn the relationship between message characteristics and labels, then predict labels for new messages.

~~~mermaid
flowchart TD
    A["Collected messages"] --> B["Feature extraction"]
    B --> C["Features X"]
    D["True labels y"] --> E["Training"]
    C --> E
    E --> F["Model with learned parameters"]
    G["New message"] --> H["Extract features by same rule"]
    H --> I["New features x"]
    I --> J["Model prediction"]
    F --> J
    J --> K["Predicted label"]
~~~

There are **two distinct phases** here:

- **Training:** the system sees inputs and example answers (labels), and adjusts its parameters accordingly.
- **Inference or prediction:** the system receives a new input, applies the agreed-upon feature representation, and uses the learned parameters to produce an output. The true label of the new input is typically unknown at prediction time.

Not all AI learns this way. For example, expert systems may rely on pre-written rules; unsupervised learning can discover groups in unlabeled data. However, this vocabulary forms the foundation for understanding most modern machine learning systems.

## 2. Data: Observations a Program Can Process

**Data** is information recorded and represented so a computer can store, transmit, or compute with it. A **sample** or **observation** can be a message, transaction, image, audio clip, or sensor reading. A **dataset** is a collection of multiple samples.

Consider the self-constructed illustrative dataset below. The two input columns are encoded as **1 = present**, **0 = absent**. Label **1** denotes a spam message and **0** denotes a normal message.

| Sample | Shortened Content | Contains link? \(x_1\) | Contains phrase "free"? \(x_2\) | Label \(y\) |
|---|---|---:|---:|---:|
| T1 | "Team meeting at 9 o'clock" | 0 | 0 | 0 |
| T2 | "Claim free gift at this link" | 1 | 1 | 1 |
| T3 | "Sending the document via this link" | 1 | 0 | 0 |
| T4 | "Free offer today" | 0 | 1 | 1 |

Each row is **one sample**. The original text is **raw data**; columns \(x_1, x_2\) are one way of **representing data as features**; column \(y\) is the **target label**. In practice, a message's label must be based on classification rules and reliable evidence, not merely whether it contains the word "free."

For this small dataset, we can write:

\[
X=\begin{bmatrix}
0&0\\
1&1\\
1&0\\
0&1
\end{bmatrix},
\qquad
y=\begin{bmatrix}0\\1\\0\\1\end{bmatrix}.
\]

Where:

- \(X\) is the **feature matrix**: each row corresponds to a sample, and each column corresponds to a feature.
- \(y\) is the **label vector**: the \(i\)-th element is the answer to predict for the \(i\)-th sample.
- With \(n\) samples and \(d\) numeric features, \(X\) typically has shape \(n\times d\), while \(y\) holds \(n\) labels. This notation describes tabular data; images, sequences, or graphs may have more complex structures.

**Key point:** data is not synonymous with features. A raw photograph is data; pixel values, edges, shapes, or image embedding vectors are forms of features a model can use.

### Data Can Appear in Many Forms

| Data Form | Example of One Sample | Representation for a Model |
|---|---|---|
| Tabular | A bank transaction | Amount, transaction hour, transaction type |
| Text | A message | Keywords, word frequencies, embedding vectors |
| Image | A product photo | Pixel values or image embeddings |
| Audio | A speech clip | Waveform sample sequence, spectrogram, or embeddings |
| Time series | Hourly electricity usage | Recent values, seasonality, trends |
| Graph | Relationships between accounts | Nodes, edges, and node/edge attributes |

Computers need concrete representations to compute, yet **which representation is suitable** depends on the problem, model, and compute resources. There is no single optimal feature set for all situations.

## 3. Features: Information Fed into the Model

A **feature** is a quantity or representation of an input that a model uses to make predictions. For message T2 above, the feature vector is:

\[
x=(x_1,x_2)=(1,1).
\]

**Feature engineering** is the process of selecting, creating, and transforming signals from raw data into useful forms. Examples:

- **Numeric:** device age, failed login count, house area.
- **Binary:** whether a message contains a link.
- **Categorical:** device type such as phone, tablet, or desktop.
- **Text:** converting character strings into word indices, word frequencies, or embedding vectors.
- **Date/time:** converting timestamps into hour of day, day of week, or elapsed duration.

For categorical features, one should not assign arbitrary numeric codes like "Android = 1, iOS = 2, other = 3" and assume distances between codes are meaningful. **One-hot encoding** or another suitable representation can be used. For numeric data spanning vastly different scales, **standardization** or **rescaling** may be needed.

In neural networks, some features are **learned by the model itself** from raw data; developers do not have to hand-craft every feature. Even so, one must determine precisely **which inputs are available** when the system operates.

### Three Questions Before Choosing Features

1. **Is it relevant to the objective?** Failed login counts may help detect anomalous logins; login page background color likely does not.
2. **Is it known at prediction time?** If predicting late delivery before a truck departs, "actual delivery timestamp" cannot be an input feature.
3. **Is it reliable and consistent?** A "price" column must use consistent units; missing values must be handled consistently.

A feature correlating with a label **does not mean** it causes the label. A spam filter might mistakenly learn spurious signals in training data and predict poorly when context shifts.

## 4. Labels: The Answers or Targets to Learn

A **label (or target)** is the target value a model is asked to predict in a **supervised learning** problem.

| Problem | Input Features \(x\) | Label or Target \(y\) | Problem Type |
|---|---|---|---|
| Spam filtering | Content, links, sender | Spam / normal | Binary classification |
| Document type recognition | Text content | Contract / invoice / dossier... | Multi-class classification |
| House price estimation | Area, location, condition | Actual sale price | Regression |
| Delivery time prediction | Distance, departure time, weather forecast | Actual delivery minutes | Regression |

**Classification** predicts one class from a predefined set; **regression** predicts a numeric value. Classification labels may be stored as numbers, but those numbers are typically **class codes**, not continuous quantities.

Labels are not automatically accurate. A message can be mislabeled as spam, two reviewers can disagree, or recorded sale prices may not reflect conditions at prediction time. Therefore we must specify:

- **Label source:** human annotators, measured outcomes, user feedback, business systems, etc.
- **Labeling criteria:** what constitutes "spam," "fraud," or "late delivery"?
- **When the label appears:** e.g., delivery duration only exists after delivery finishes.
- **Label quality:** rate of missing, erroneous, contradictory, or unverified labels.

### Does Every AI Problem Need Labels?

No. In **unsupervised learning**, input data has no target labels as above; algorithms can discover groups or latent structure. In **self-supervised learning**, learning targets can be generated directly from the data, such as predicting the next portion of a text sequence. When analyzing a problem, ask: **what target signal is the model taught with?**

## 5. Models: Functions Mapping Inputs to Predictions

A **model** is a mathematical or computational representation of the relationship between inputs and outputs. Written generally:

\[
\hat y=f_{\theta}(x).
\]

Where:

- \(x\): features of a new sample.
- \(f\): structure of operations the model performs.
- \(\theta\) (theta): the **parameters** of the model.
- \(\hat y\) (read "y-hat"): the **predicted** value, which may differ from the true label \(y\).

A very simple example is linear regression:

\[
\hat y = wx+b.
\]

For estimating house price from area, \(x\) is area, \(w\) is the coefficient on area, and \(b\) is the bias/offset. This model has only two parameters. Complex models, like neural networks, may contain vast numbers of weights and biases, yet the general idea remains **using learned parameters to compute outputs**.

### Example: A Message Classification Model

Suppose a model computes a **score** from the two features in our table:

\[
z=b+w_1x_1+w_2x_2.
\]

To turn the score into a value between 0 and 1, logistic regression applies:

\[
p=\sigma(z)=\frac{1}{1+e^{-z}}.
\]

With an **assumed learned parameter set** \(b=-1.5\), \(w_1=0.8\), \(w_2=1.8\), a message with both a link and the phrase "free" yields:

\[
z=-1.5+0.8(1)+1.8(1)=1.1,
\qquad
p\approx0.75.
\]

If the decision rule uses threshold \(0.5\), the model predicts class **spam**. The value \(p\) serves as an estimated probability in a logistic model, though one should not assume every predicted probability is well **calibrated** on real data. This is purely a calculation example; four illustrative messages are nowhere near enough to claim a production-ready model.

In another application, the same output value could be used for **ranking** or trigger actions at a different threshold. Model structure, parameters, and decision rules are distinct components to separate.

## 6. How Are Parameters Learned?

**Model parameters** are values adjusted by the training procedure based on data. In the two examples above, they are \(w,b\) or \(w_1,w_2,b\). In neural networks, they are typically **weights** and **biases**.

To learn parameters, we need a measure of discrepancy between predicted \(\hat y\) and true label \(y\), called a **loss function**. For regression, a common choice is **mean squared error**:

\[
L(w,b)=\frac{1}{n}\sum_{i=1}^{n}\big(wx_i+b-y_i\big)^2.
\]

An optimization algorithm searches for parameters that make the loss smaller on the training set. For instance, **gradient descent** updates parameters opposite the gradient of the loss:

\[
\theta_{\text{new}}=\theta_{\text{old}}-\eta\nabla_{\theta}L.
\]

Here \(\eta\) is the **learning rate**. It is set or tuned by the designer of the training procedure; it is **not** a predictive parameter of the linear regression model.

### Runnable Pure-Python Example: Learning House Price from Area

Suppose we have the following synthetic data, with price measured in **billion VND** and area in **m²**. These values were created to illustrate an ideal linear relationship; real house prices depend on many other factors.

| Area (m²) | Actual Price \(y\) (billion VND) |
|---:|---:|
| 40 | 1.7 |
| 50 | 2.0 |
| 60 | 2.3 |
| 70 | 2.6 |
| 80 | 2.9 |

We simply scale area by dividing by 100, i.e. \(x=\text{area}/100\). Then the model is \(\hat y=wx+b\). The code below uses gradient descent to learn **exactly those two parameters \(w,b\)**, with no machine learning library:

~~~python
# Synthetic data: (area m2, price billion VND)
du_lieu = [
    (40, 1.7),
    (50, 2.0),
    (60, 2.3),
    (70, 2.6),
    (80, 2.9),
]

x_train = [dien_tich / 100 for dien_tich, _ in du_lieu]
y_train = [gia for _, gia in du_lieu]

# Initial model parameters
w, b = 0.0, 0.0

# Hyperparameters of the learning process
toc_do_hoc = 0.1
so_vong_lap = 12000
n = len(x_train)

for _ in range(so_vong_lap):
    dao_ham_w = 0.0
    dao_ham_b = 0.0

    for x, y in zip(x_train, y_train):
        y_du_doan = w * x + b
        sai_so = y_du_doan - y
        dao_ham_w += 2 * sai_so * x / n
        dao_ham_b += 2 * sai_so / n

    w -= toc_do_hoc * dao_ham_w
    b -= toc_do_hoc * dao_ham_b

dien_tich_moi = 75
x_moi = dien_tich_moi / 100  # Same transformation as during training
gia_du_doan = w * x_moi + b

print(f"Learned parameters: w={w:.3f}, b={b:.3f}")
print(f"Estimated price: {gia_du_doan:.3f} billion VND")
~~~

With this synthetic dataset, the parameters approach \(w=3\) and \(b=0.5\), so a 75 m² house is estimated at roughly \(3\times0.75+0.5=2.75\) billion VND. Notice:

1. **Area and price** in the training data play the roles of **feature \(x\)** and **label \(y\)**, respectively.
2. **Function form** \(\hat y=wx+b\) is chosen upfront; **\(w,b\)** are initially unknown and adjusted across iterations.
3. **Learning rate** (`toc_do_hoc`) and **iteration count** (`so_vong_lap`) are choices of the implementer, not two parameters used by the model as house features.
4. For a new house, we **do not know the true price beforehand**. Only the transformed area and learned parameters are used to predict.

The example intentionally trains on the entire synthetic dataset to make the update mechanism clear. In real systems, **error on the training set itself must never be treated as sufficient evidence of prediction quality**.

## 7. Distinguishing Parameters, Hyperparameters, and Data

Related terms answer different questions:

| Component | Question It Answers | Example | How Is It Determined? |
|---|---|---|---|
| Input data | What do we observe? | Area 75 m² | Collected from a concrete case |
| Feature | What representation does the model receive? | Area / 100 = 0.75 | Engineered or learned through architecture |
| Label | What is the target answer? | Actual sale price 2.8 billion | Measured or annotated |
| Model | What form does the computational relation have? | \(\hat y=wx+b\) | Choice of structure / architecture |
| Parameter | What coefficients does that relation use? | \(w\approx3,\ b\approx0.5\) | Learned from data by training algorithm |
| Hyperparameter | How are training/decisions configured? | Learning rate, iteration count, tree depth, classification threshold | Chosen by designer or tuned via validation set |
| Prediction | What does the model answer for a new sample? | Estimated price 2.75 billion | Computed from input and learned parameters |

A quick self-check: **if you change the training dataset, which values can be re-learned?** Those are typically parameters. **If you must choose beforehand how learning proceeds or how complex the model can be**, you are typically choosing hyperparameters. In some automated methods, hyperparameters are also searched algorithmically, yet their role remains distinct from parameters used directly in prediction.

## 8. Data Workflow in a Machine Learning System

A model that fits seen data well may still predict poorly on new data. Therefore, the workflow usually includes:

1. **Define the problem and prediction time.** E.g., predict spam right when an email arrives, before the recipient opens it.
2. **Collect and define labels.** Ensure data represents operational conditions and labels follow clear rules.
3. **Split data for evaluation.** **Train** learns parameters; **validation** selects models and hyperparameters; **test** provides final evaluation on data never used for training or selection decisions.
4. **Learn preprocessing transforms from train**, such as statistics to impute missing values, means/standard deviations for scaling, or encoding vocabularies. Then apply **the exact transforms learned from train** to validation, test, and new inputs.
5. **Train and choose configurations** according to the goal, monitoring validation error.
6. **Evaluate on test**, analyzing error groups and conditions of applicability.
7. **Deploy inference**, monitoring quality as real-world data shifts and updating when necessary.

Split ratios are not fixed for all problems. Splits must respect data structure: near-duplicate records from the same person or document must be handled to prevent information leaking across sets; time-series forecasting tasks usually require **chronological evaluation** instead of randomly shuffling past and future data.

### Evaluation Varies by Objective

For regression, we can measure **MAE** (mean absolute error) or **RMSE** (root mean squared error), in the same units as the predicted quantity. For classification, key concepts are:

- **TP (true positive):** spam message predicted as spam.
- **FP (false positive):** normal message mistakenly predicted as spam.
- **FN (false negative):** spam message missed.
- **TN (true negative):** normal message correctly predicted.

Common metrics:

\[
\text{Precision}=\frac{TP}{TP+FP},\qquad
\text{Recall}=\frac{TP}{TP+FN}.
\]

**Precision** answers: among messages flagged as spam, how many are actually spam? **Recall** answers: among actual spam messages, how many did the model detect? They can create a trade-off as the classification threshold changes.

For instance, with \(TP=18\), \(FP=2\), \(FN=7\), \(TN=73\), precision is \(18/(18+2)=90\%\), recall is \(18/(18+7)=72\%\), and accuracy is \((18+73)/100=91\%\). No single metric suffices for all product needs. If 99% of messages are normal, a model that always predicts "normal" still achieves 99% accuracy while **detecting zero spam messages**.

## 9. Common Mistakes When Turning Data into Models

### 9.1. Data Leakage

Leakage occurs when information disallowed at prediction time, or information from validation/test, enters feature creation, training, or model selection. Examples:

- Using **post-delivery complaint outcomes** to predict whether an order will arrive late **before shipping**.
- Computing mean and standard deviation for normalization using **the entire dataset including test**, rather than train only.
- Putting the same text or near-duplicate copies in both train and test, yielding overly optimistic scores.

When that happens, a model may achieve high test scores yet fail in production. Practical rule: **all data and transforms used at prediction time must actually be available at prediction time**, and model selection must never peek at the test set.

### 9.2. Noisy Labels, Missing Data, or Unrepresentative Samples

If spam emails are mislabeled or the training set only contains one language, the model struggles to learn desired behavior on other types of messages. For missing data, one must decide when to impute values, when to report missingness, and whether to add a missingness-indicator feature.

If data spans different customer groups, devices, regions, or time periods, performance should be evaluated **across relevant subgroups** to uncover bias. Data collection must also respect privacy and authorized scope of use.

### 9.3. Memorizing Instead of Generalizing

**Overfitting** occurs when a model fits the training set too closely, including noise or random patterns, resulting in poor predictions on new samples. Conversely, **underfitting** occurs when a model is too simple or insufficiently trained to capture necessary regularities. Looking at training loss alone cannot distinguish real-world quality; comparison on held-out data is essential.

### 9.4. Data Distribution Changes (Data Drift)

Vocabulary in spam, transaction habits, or market conditions can evolve over time. A once-good model can gradually degrade. Inputs, prediction quality, error rates, and update mechanisms on new data should be monitored as appropriate.

## 10. Connection to Generative AI and Language Models

"Labels" should not be understood solely as manual human annotations. When training a language model on the **next-token prediction** objective, a single text sequence can generate many **input–target** pairs. For example, from "Today the weather is nice," the prefix "Today the weather is" serves as context and "nice" can serve as the target at one prediction step (in real systems, tokens do not necessarily align one-to-one with whole words).

A language model uses token representations and **learned parameters** to compute a distribution over the next token. Text generation repeats token selection based on that distribution. Generative AI systems may also undergo additional training stages with different target signals.

Thus, the same conceptual chain—**data → input representation → learning target → model → parameters → prediction**—remains useful, even when data and model architectures are vastly more complex than linear regression.

## 11. Practice Scenarios

**Scenario 1 — Predicting late delivery.** You have planned departure time, distance, weather forecast, and actual delivery timestamp. Identify features and label if predicting right before the vehicle departs.

<details>
<summary>Suggested solution</summary>

Features can include departure time, distance, and weather forecast known at departure time. The label can be "late/on-time" determined by comparing actual delivery timestamp against the commitment. Actual delivery timestamp is used only to create the label after the event and must not be included as a pre-trip prediction feature.

</details>

**Scenario 2 — Customer segments.** You have purchase frequency and total spend data, with no pre-labeled groups. Does the task "find customer groups with similar behavior" require supervised labels?

<details>
<summary>Suggested solution</summary>

Not necessarily. This is an example of clustering in unsupervised learning: behavioral values serve as inputs, while groups can be discovered by the algorithm. Analysts must evaluate whether the resulting clusters are meaningful and useful.

</details>

**Scenario 3 — Two kinds of values.** When training \(\hat y=wx+b\), you pick learning rate \(0.1\) and the model finds \(w=3\), \(b=0.5\). Which values are parameters, and which is a hyperparameter?

<details>
<summary>Suggested solution</summary>

\(w,b\) are learned parameters. The learning rate \(0.1\) is a hyperparameter controlling the update step during training. At prediction time, the linear model uses \(w,b\) and does not take the learning rate as an input feature.

</details>

**Scenario 4 — Evaluating anomalies.** A system reports 99% accuracy on a dataset where 99% of samples are "normal." Can we conclude the model detects anomalies well?

<details>
<summary>Suggested solution</summary>

Not yet. A model predicting every sample as "normal" also gets 99% accuracy while achieving 0 recall on the anomaly class. We must inspect the confusion matrix, precision, recall, and the impact of each error type.

</details>

## 12. Self-Check Before Building an AI Problem

Try filling out this complete statement: **"At [what time], I use [which features from which data] to predict [which label or target]; a [what kind of] model learns [which parameters] from [which training set], and quality is verified using [which metric on which data]."**

If any part is missing, the problem is not yet specified clearly enough to evaluate. A reliable AI application does not just need code that runs without crashing; it needs suitable data, available features, trustworthy labels, properly learned parameters, and verification on samples not used during learning.
