# How Are Artificial Intelligence, Machine Learning, and Data Science Related?

When we hear that an application "uses AI," we may encounter very different kinds of tasks: classifying spam emails, recommending lessons, answering questions, analyzing sales, or forecasting demand. Some tasks use models learned from data; some rely on knowledge and rules; and some only need statistics and visualization. Therefore, **artificial intelligence (AI)**, **machine learning (ML)**, and **data science (DS)** are closely related, yet not synonymous.

This lesson places these three fields within computer science fundamentals: how information is represented and processed, algorithm design, data organization, program testing, and building real-world systems.

## 1. Three Core Concepts

### Artificial Intelligence (AI)

**Artificial intelligence** is the field of researching and building systems that can perform tasks commonly associated with intelligent capabilities, such as perceiving information, reasoning, planning, decision-making, understanding language, or interacting with an environment.

AI is a **broad goal and research scope**. There are several approaches to building AI systems:

- **Knowledge representation and reasoning:** describing facts, relationships, and rules, then deriving conclusions.
- **Search and planning:** examining states and actions to find a path or sequence of operations that satisfies a goal.
- **Machine learning:** learning patterns or parameters from data to predict, classify, or select actions.
- **Combining multiple methods:** using machine learning models for perception, business rules to constrain actions, and search algorithms for planning.

For example, a scheduling system can use a search algorithm to arrange activities according to known constraints without needing to learn from millions of past schedules. In contrast, a modern image recognizer typically uses machine learning.

**Note:** not every `if` statement, calculation, or automated program is AI. The term AI has multiple definitions in research and practice; we need to examine what problem the system actually solves and what methods it uses.

### Machine Learning (ML)

**Machine learning** is a branch of AI focused on designing algorithms that can **learn a pattern or model from data and experience**, rather than being explicitly programmed with every rule to handle specific cases.

Consider a spam filter:

- **Rule-based approach:** a programmer writes "if the message contains the phrase 'claim prize', mark it as suspicious."
- **Machine learning approach:** provide many messages already labeled "spam" or "legitimate"; the algorithm learns how to combine features to predict the label of a new message.

A machine learning model does not have to be a neural network. Decision trees, logistic regression, Naive Bayes, k-means, and neural networks are all examples of different machine learning methods.

### Data Science (DS)

**Data science** is an interdisciplinary field that uses statistics, mathematics, programming, domain understanding, and data workflows to **ask questions, extract insights, and support decisions**.

A data scientist may:

- Measure the weekly order cancellation rate and identify trends.
- Check data quality, detecting missing values or duplicate records.
- Design an A/B test to evaluate the impact of a change.
- Build a sales forecasting model if forecasting is an appropriate goal.
- Interpret uncertainty and limitations of results so decision-makers understand them accurately.

Data science **can use ML, but does not require it**. A strong descriptive analysis using statistics and SQL queries is still data science work even without an AI model.

## 2. Relationships Between AI, ML, Deep Learning, and Data Science

The main relationships can be represented as follows:

```mermaid
flowchart TD
    CS["Computer science fundamentals"] --> AI["Artificial Intelligence (AI)"]
    AI --> SYM["Reasoning, search, planning"]
    AI --> ML["Machine Learning (ML)"]
    ML --> DL["Deep Learning"]
    DS["Data Science (DS)"] -. "uses ML when appropriate" .-> ML
    DS -. "based on" .-> ST["Statistics and mathematics"]
    DS -. "based on" .-> DE["Data processing and engineering"]
    DS -. "requires" .-> DOMAIN["Application domain understanding"]
```

The diagram shows that **ML lies within the scope of AI**, **deep learning is a subset of ML methods**, and data science **intersects with ML** as well as several other disciplines. The arrows from DS indicate a usage relationship; they do not mean every DS activity is a form of AI.

| Question | AI | ML | Data Science |
| --- | --- | --- | --- |
| Common goal | Systems that perform tasks requiring perception, reasoning, decision-making, or content generation | Learning patterns from data to infer or act | Understanding data, evaluating hypotheses, and providing evidence for decisions |
| Inputs | Knowledge, rules, states, data, goals | Datasets, features, labels, or feedback signals | Raw data, research questions, business context |
| Outputs | Decisions, plans, answers, content, actions | Learned models and predictions/representations | Analyses, charts, estimates, experiments, and sometimes models |
| Typical methods | Search, logical reasoning, ML, planning | Regression, classification, clustering, reinforcement learning, neural networks | Statistics, querying, visualization, hypothesis testing, experimentation, ML |
| How is success measured? | Task completion, safety, correctness, cost, and impact | Generalization on new data, prediction error, cost | Conclusion quality, reliability, and usefulness for decisions |

### Four Statements to Distinguish

1. **AI without ML:** a planning solver or an expert system based on knowledge and reasoning mechanisms.
2. **ML within AI:** a handwriting recognition model learned from labeled images.
3. **Data science without ML:** estimating error rates, analyzing trends, or testing a hypothesis.
4. **ML serving data science:** forecasting demand, segmenting customers, or identifying factors associated with service churn.

In practice, a project can belong to multiple categories at once. Labels are only useful when paired with the question: **is the team trying to understand data, learn patterns, or create a system capable of handling a task?**

## 3. How Does Machine Learning Differ from Rule-Based Programming?

In traditional programming, the author directly specifies the rules that transform inputs into outputs:

```text
DATA + PRE-WRITTEN RULES
          |
          v
        RESULT
```

In machine learning, there is a training phase to find model parameters or structure from examples:

```text
TRAINING DATA + LEARNING ALGORITHM
                |
                v
          LEARNED MODEL
                |
    NEW DATA    |
           \    v
          PREDICTION
```

A simple rule example:

```python
def filter_by_rule(message: str) -> str:
    text = message.lower()
    if "nhận quà" in text or "trúng thưởng" in text:
        return "nghi là thư rác"
    return "chưa phát hiện theo quy tắc"
```

This rule does not automatically change when encountering new message patterns. It can also misclassify legitimate messages containing the phrase "cảm ơn vì đã nhận quà" ("thank you for receiving the gift"). This is an **illustration of rule-based automation**; a single `if` rule is not enough to be called a knowledge-based AI system.

An ML algorithm can learn from many signals simultaneously, but it is not automatically better than rules. When data is scarce, answers can be explained by clear rules, and costs are low, a rule-based approach is sometimes more suitable. When data is abundant, patterns are complex, and conditions change frequently, ML can offer advantages.

Both approaches must use **algorithms**, **data structures**, and **program logic**. The primary distinction lies in how the processing rules are formed.

## 4. Common Problem Types in ML

| Learning Type | Information Used During Learning | Example Question | Typical Output |
| --- | --- | --- | --- |
| **Supervised** | Examples with inputs and labels/target values | Is this email spam? How many products will sell tomorrow? | Classification or regression |
| **Unsupervised** | Examples without target labels to predict | What behavioral groups exist in the data? | Clusters, structure, representations |
| **Self-supervised** | Learning signals constructed from the data itself | Learning language representations by predicting masked parts or the next token | Representations, foundation models |
| **Reinforcement** | State–action–reward interactions | What should an agent do to achieve a goal over time? | Action-selection policy |

**Classification** predicts a discrete label, such as "spam/legitimate." **Regression** predicts a numerical value, such as the number of orders. **Clustering** attempts to discover similarity structures without predefined target labels.

**Deep Learning** uses multi-layer neural networks to learn complex representations. Large language models typically use Transformer networks and are trained on large amounts of data. They belong to the ML family, specifically deep learning; generating fluent answers **does not automatically guarantee factual correctness**.

We should distinguish the **learning technique** from the **problem being solved**: neural networks can be used in both supervised and self-supervised learning, while a classification problem can use many different algorithms.

## 5. How Does Data Science View a Problem?

Suppose an online learning platform notices that many learners stop using the platform after the first week. Three different questions lead to three different lines of work:

| Question | Appropriate Work | Expected Outcome |
| --- | --- | --- |
| "What is the churn rate by learner segment?" | Querying, data cleaning, descriptive statistics, charts | Understanding the current state and segments needing attention |
| "Who is likely to stop learning next week?" | An ML model trained and evaluated on historical data | Probability or forecast score |
| "When should we recommend a lesson, send a notification, or escalate to an advisor?" | Designing a decision system with rules/AI, safety conditions, and monitoring | Controlled concrete actions |

These questions are related, but they do not replace one another. Accurately predicting who will churn **does not prove** that sending a notification will prevent them from churning. To know whether an intervention has an effect, one usually needs an experimental design or a causal inference method with verified assumptions.

A data science workflow may include:

1. **Defining the question:** do we need to reduce the churn rate, understand its causes, or forecast to allocate resources?
2. **Defining the unit of observation:** is each row a learner, a study session, or an exercise? Over what time window is "churn" defined?
3. **Collecting and inspecting data:** data from databases, system logs, and surveys; considering usage permissions, missing fields, and sample bias.
4. **Exploring:** computing distributions, trends, skewness, and groupings; visualizing figures.
5. **Choosing methods:** descriptive statistics, experiments, ML, or a combination; ML may not be necessary.
6. **Evaluating and interpreting:** stating uncertainty, data limitations, and applicability to other groups.
7. **Communicating and monitoring:** delivering findings to decision-makers, measuring post-deployment changes, and checking whether assumptions still hold.

**Data engineering** supports these steps by designing pipelines to collect, store, clean, and deliver reliable data. This is the practical link to databases, operating systems, networks, and large-scale data processing.

## 6. End-to-End Example: An Email Spam Handling System

Suppose an email service wants to reduce unwanted promotional emails. Looking at the same issue from three perspectives:

### Data Science Perspective

An analyst defines the question: "What is the weekly spam rate? Does it vary by day or sender source?" They collect data under privacy policies, verify labels, remove corrupted records, compute rates, and produce a report.

If there are 1,000 labeled emails and 120 are spam, the rate in **that labeled set** is `120 / 1000 = 12%`. One cannot automatically infer an exact 12% rate across all emails if the observed sample was biased or labels were inaccurate.

### Machine Learning Perspective

An ML engineer needs to predict labels for new emails. They choose how to represent text, select a classification algorithm, and prepare labeled training data. They evaluate the model on held-out data not used for learning, checking how often it misses spam or mistakenly blocks legitimate mail.

The model only produces **predictions**. Rules for handling high risk scores, how users recover blocked emails, and appeal management still need to be designed at the system level.

### Applied AI Perspective

An AI system can coordinate an ML classifier, safety rules, and user interface to route emails into the inbox, spam folder, or a confirmation prompt. It also has to consider latency, privacy, stability, decision explainability, and error-correction mechanisms.

The entire service relies on **computer science**: data structures to store emails, algorithms to search and process them, databases to manage state, networks to send and receive email, authentication mechanisms, and software testing.

## 7. Python Example: From Labeled Data to a Small Classifier

The following example illustrates part of **supervised learning**, using simulated Vietnamese phrases and the `scikit-learn` library. It is not a production spam filter and is not intended to achieve high accuracy.

First, in the project's dedicated Python environment, the library can be installed with:

```bash
python -m pip install scikit-learn
```

Program:

```python
from collections import Counter

from sklearn.feature_extraction.text import CountVectorizer
from sklearn.metrics import accuracy_score, precision_score, recall_score
from sklearn.model_selection import train_test_split
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import Pipeline

# Each sample consists of (content, label). This is simulated, very small data.
examples = [
    ("trúng thưởng nhận quà ngay", "spam"),
    ("nhận tiền thưởng miễn phí", "spam"),
    ("ưu đãi chỉ hôm nay", "spam"),
    ("mở liên kết để nhận quà", "spam"),
    ("xác nhận phần thưởng của bạn", "spam"),
    ("khuyến mãi rất lớn", "spam"),
    ("cơ hội nhận quà đặc biệt", "spam"),
    ("đăng ký trúng thưởng", "spam"),
    ("nhận ưu đãi đặc biệt", "spam"),
    ("nhận tiền ngay hôm nay", "spam"),
    ("họp nhóm chiều nay", "normal"),
    ("tài liệu buổi học đã gửi", "normal"),
    ("báo cáo tiến độ tuần này", "normal"),
    ("mời xem lịch học", "normal"),
    ("xác nhận lịch họp ngày mai", "normal"),
    ("chỉnh sửa bài tập môn học", "normal"),
    ("kiểm tra nội dung tài liệu", "normal"),
    ("bản cập nhật dự án mới", "normal"),
    ("gửi kết quả kiểm thử", "normal"),
    ("nhắc nộp bài đúng hạn", "normal"),
]

texts = [message for message, label in examples]
labels = [label for message, label in examples]

# Descriptive statistics: part of data science work.
print("Samples per label:", Counter(labels))

# Split data before learning the vocabulary and training the model.
X_train, X_test, y_train, y_test = train_test_split(
    texts,
    labels,
    test_size=0.30,
    random_state=42,
    stratify=labels,
)

# The Pipeline learns the vocabulary only on X_train, then trains the classifier.
model = Pipeline(
    [
        ("words", CountVectorizer()),
        ("classifier", MultinomialNB()),
    ]
)
model.fit(X_train, y_train)

predicted = model.predict(X_test)
print("Accuracy:", accuracy_score(y_test, predicted))
print(
    "Precision (spam):",
    precision_score(y_test, predicted, pos_label="spam", zero_division=0),
)
print(
    "Recall (spam):",
    recall_score(y_test, predicted, pos_label="spam", zero_division=0),
)

new_message = ["nhận phần thưởng hôm nay"]
print("Prediction for new message:", model.predict(new_message)[0])
```

**Part-by-part explanation:**

- `Counter` simply counts the number of samples per label to describe the dataset. This is a data operation; by itself, it is not ML.
- `train_test_split` separates data used for learning from evaluation data; `stratify` keeps label proportions close between the two splits for this dataset.
- `CountVectorizer` turns text into word-count features; this is the **information representation** step so the algorithm can work with numbers.
- `MultinomialNB` learns conditional probabilities from features and labels. That is the ML part.
- `Pipeline` ensures the vocabulary-learning step runs on the training set during `fit`, preventing test set information from leaking into this step.
- The final metrics evaluate predictions on the held-out samples and do not directly measure the quality of an entire real-world email system.

With only 20 simulated sentences and 6 in the test set, metrics can fluctuate wildly. Vietnamese sentences generally require better word/semantic processing than counting space-separated tokens. A real project requires diverse and legally obtained data, a sufficiently large evaluation set, temporal testing, operational conditions, and error analysis before making automated decisions.

## 8. Models Must Be Evaluated Against the Right Question

Suppose a test set has 990 legitimate emails and 10 spam emails. A model that predicts **every email is legitimate** will have an overall accuracy of:

```text
Accuracy = number of correct predictions / total samples
         = 990 / 1000 = 99%
```

However, that model fails to detect **any spam emails at all**. Therefore, looking at `accuracy` alone is insufficient when classes are imbalanced.

With "spam" as the positive class, we have:

| Quantity | Meaning |
| --- | --- |
| `TP` — true positive | Spam email identified as spam |
| `FP` — false positive | Legitimate email mistakenly flagged as spam |
| `FN` — false negative | Spam email missed |
| `TN` — true negative | Legitimate email correctly identified |

Common metrics:

- **Precision:** `TP / (TP + FP)`. Among emails flagged as spam, what fraction are actually spam?
- **Recall:** `TP / (TP + FN)`. Among actual spam emails, what fraction were found?
- **Accuracy:** `(TP + TN) / (TP + FP + FN + TN)`. Overall proportion of correct predictions across the entire set.

When a denominator is 0, we must specify how to handle it rather than performing an undefined division. In the `scikit-learn` example, `zero_division=0` chooses to return 0 for that case.

Depending on the impact of errors, a system may prioritize precision or recall differently. Blocking an important email by mistake can cause major damage; missing a spam email also causes annoyance or security risks. The **decision threshold** should be chosen according to actual goals and costs, not just a single number.

### Training, Validation, and Test Sets

- **Training set:** used by the model to learn parameters.
- **Validation set or cross-validation:** used to choose algorithms, features, hyperparameters, or thresholds.
- **Test set:** reserved for final evaluation of the chosen configuration.

If we tune a model repeatedly based on test set scores, that set gradually loses its role as an independent measurement. For time-ordered data, splits usually must respect time order matching the problem rather than randomly shuffling all rows.

**Data leakage** occurs when training or model selection uses information that would not exist at real prediction time—for example, a future outcome column or a preprocessing step that "learns" from the entire dataset before splitting. It can yield overly optimistic evaluation scores yet fail upon deployment.

## 9. From Model to Operating System

Finishing model training is a milestone, not the entire product. A system applying ML typically goes through a cycle:

```mermaid
flowchart LR
    Q["Define the problem"] --> D["Collect and inspect data"]
    D --> T["Train and select model"]
    T --> E["Independent evaluation"]
    E --> P["Deploy in application"]
    P --> M["Monitor quality and drift"]
    M -. "data/needs change" .-> Q
```

Several important technical aspects:

**Data sources and privacy.** Data may be missing, mislabeled, duplicated, contain personal information, or represent only one group of people. Data collection requires proper purpose limitation and appropriate safeguards.

**Bias and fairness.** If training data does not represent real users, a model may perform well on one group but poorly on another. Check results across relevant groups when appropriate and permitted, with mechanisms for feedback and remediation.

**Explainability and accountability.** When a system affects people's rights or opportunities, it is necessary to determine who is accountable, how users are informed and can appeal decisions, and the degree of human involvement.

**Performance and resources.** A model must meet memory, processing time, bandwidth, and cost constraints. A larger model is not always the best solution.

**Post-deployment changes.** Input data or the relationship between data and labels can change over time (data drift, concept drift). Quality on new data should be monitored and re-evaluated when needed.

**Reproducibility.** Data versions, preprocessing configurations, source code, models, and evaluation protocols should be tracked. When a bug is found, the team can reproduce the result to fix it.

These concerns connect AI/ML to software engineering knowledge in testing, reliability, databases, networking, security, and version control.

## 10. What Role Does Computer Science Play Across the Three Fields?

| Computer Science Foundation | Connection to AI, ML, and DS |
| --- | --- |
| **Information representation** | Converting text, images, audio, or events into numbers, features, tensors, and suitable structures |
| **Logic and algorithms** | Rule-based reasoning; search; selecting learning algorithms and evaluation procedures |
| **Data structures** | Managing training samples, indexes, trees, graphs, sparse matrices, and model structures |
| **Complexity and optimization** | Analyzing training, inference, and storage costs, and trade-offs between speed and quality |
| **Operating systems and hardware** | Using memory, CPU/GPU, processes, and compute resources |
| **Networks and distributed systems** | Collecting data, calling inference services, training or processing data across multiple machines |
| **Databases** | Storing, querying, and controlling data quality and history |
| **Testing, security, reliability** | Preventing data leakage, checking errors, monitoring drift, and protecting systems in production |

For example, to train a text model, we must first decide how to **represent words and sentences**. In the Python program, `CountVectorizer` converts strings into numeric vectors; the classification algorithm operates on those vectors. This is a direct example showing how information representation determines how an algorithm can process data.

As sample counts grow from dozens to millions, questions of **time and memory complexity** become practical. One must select suitable data structures, sampling methods, batch processing, and infrastructure, while evaluating whether additional computation meaningfully improves results.

## 11. Common Misconceptions

**"AI is always machine learning."** False. AI also includes logical reasoning, search, planning, and hybrid approaches.

**"Every data science problem needs neural networks."** False. Many questions are well solved with descriptive statistics, hypothesis testing, queries, or simple models.

**"More complex machine learning models are always more accurate."** Not guaranteed. Data quality, evaluation design, problem fit, and the risk of memorizing training data all matter.

**"A good predictive system means we know the cause."** False. Predictive models typically learn associations; establishing causality requires research design and additional assumptions.

**"Text-generating chatbots are all of AI."** False. Generative AI is one prominent application group of ML/deep learning, whereas AI has many other branches.

**"A model that runs on a personal laptop is ready for deployment."** False. Testing, data protection, evaluation under real conditions, monitoring, error handling, and operational costs are all required.

## 12. Choosing an Approach for a Practical Problem

Before choosing AI or ML, answer in order:

1. **What do we need to know or what should the system do?** Describe the current state, test a hypothesis, forecast, or automate a decision?
2. **Is suitable data available?** Is the data reliable, sufficiently representative, permitted for use, and tied to the objective?
3. **Can simple rules solve it?** Compare against manual workflows or a baseline first.
4. **What are the success criteria?** Identify which errors cause harm, how to measure on new data, and processing costs.
5. **How will results be used?** Reports for viewers, predictions supporting decisions, or bounded automated actions?
6. **Who controls and monitors it?** Define data update mechanisms, monitoring, and user correction paths.

A problem can start with simple data analysis, then add an ML model when it brings real value, and finally integrate the model into an AI application or automated system. Some problems also end at the analysis step because the answer is already good enough.

## 13. Self-Check Questions

**Question 1.** A reporting page uses SQL and charts to find the month with the highest error rate. Is this ML?

*Hint:* if it only aggregates and compares data, that is data analysis; there is no predictive model learning step.

**Question 2.** A system uses knowledge of piece movement rules to find legal chess moves without training on past games. Why can this still relate to AI?

*Hint:* AI includes knowledge representation, search, and planning, not only machine learning.

**Question 3.** A model is trained to predict next week's course sign-ups. Why is a separate test set needed?

*Hint:* scores on data already learned from do not prove predictive ability on unseen data.

**Question 4.** A learner churn prediction model achieves good metrics. Can we conclude that sending notifications will keep them studying?

*Hint:* prediction and causal impact inference are two different questions.

**Practice exercise.** Choose a familiar application such as a library, store, or learning platform. Write down one data science question, one ML task to try, and one action an AI system or automated application could perform. State the types of data needed, the risks if predictions are wrong, and how to verify results. If data is too scarce, propose a non-ML approach as a baseline comparison.

## Conclusion

**AI** is the broad field aimed at systems performing tasks requiring perception, reasoning, or decision-making; **ML** is the branch of AI that learns patterns from data; **data science** is the interdisciplinary field turning data into insights and evidence for decisions, sometimes using ML. The three fields meet when we build products involving data, models, and actions, yet each keeps distinct goals and evaluation criteria. Understanding those boundaries helps select the right tools, avoid over-expectations of AI, and apply computer science fundamentals properly in practical problems.
