# Membership Inference and Model Extraction: Assessing AI Model Privacy Risks

> **Chapter:** Privacy in Machine Learning and AI  
> **Module:** SECURITY_DATA_PROTECTION_PRIVACY — protecting privacy across the entire personal data lifecycle, from purpose specification, collection minimization, transparency notices, and data subject rights to Privacy by Design, sharing management, retention, deletion, and privacy impact assessments.

## 1. Learning Objectives

After this lesson, you can:

1. Explain **membership inference attacks (MIA)** and **model extraction attacks**; distinguish the targets, inputs, outcomes, and impacts of the two attack classes.
2. Analyze threat models across **black-box, gray-box, and white-box** access, covering APIs, prediction interfaces, logs, checkpoints, and deployment pipelines.
3. Understand why models can memorize or reveal signals linked to training data, and why overly distinctive prediction behavior can aid replicating model functionality.
4. Design controlled membership inference and extraction tests using suitable data, baselines, metrics, thresholds, and interpretation limits.
5. Select mitigations such as overfitting reduction, differential privacy, output restrictions, query management, checkpoint protection, and anomaly monitoring.
6. Evaluate trade-offs among privacy, model quality, fairness, usability, and operational cost; document risks, re-test, and handle incidents.
7. Connect technical results with processing purpose, data minimization, retention, vendor sharing, and data subject rights.

## 2. Two Attack Classes, Two Different Questions

Machine learning models can produce outputs bearing traces of their training process. Those traces can be exploited to infer information about training data or construct a substitute model.

**Membership inference** asks:

> "Was a specific record in the dataset used to train this model?"

**Model extraction** asks:

> "Can I use observed inputs and outputs to build a substitute model that behaves closely like the target model?"

| Aspect | Membership Inference (MIA) | Model Extraction |
|---|---|---|
| **Goal** | Infer presence of a record in the training set | Replicate model functionality or predictive behavior |
| **Affected party** | Individuals whose records are tested, especially sensitive data | Model owner; users and data subjects may suffer indirect impacts |
| **Targeted asset** | Information about the training dataset | Behavioral structure, decision boundaries, and model capability |
| **Attacker input** | Target record, model outputs, sometimes auxiliary data | Chosen queries, API outputs, labels, probabilities, or scores |
| **Outcome** | "Member" or "non-member" label/confidence score | Surrogate model, decision strategy, or functional clone |
| **Primary impact** | Reveals an individual's link to a dataset, potentially exposing sensitive context | Appropriates model capability, weakens access controls; may yield a surrogate also carrying data risks |
| **Core controls** | Reduce memorization, control leakage, evaluate via privacy attacks | API governance, query limits, artifact protection, systematic abuse detection |

Both attacks may arise in a single investigation, yet **results of one cannot substitute for the other**. A successful MIA does not prove the model was stolen; a high-fidelity surrogate does not automatically prove training data can be identified.

### 2.1. Why Is This a Privacy Issue?

Suppose a model is trained on medical records, financial data, or service usage logs. If an attacker infers that a person had a record in the training set, they can combine that fact with external data to deduce the person entered a treatment program, belonged to a customer group, or interacted with a specific service.

**Membership alone does not reveal the full contents of a record.** Impact depends on how sensitive "being in the dataset" is, what the attacker already knew, and which external sources they can join with the result.

### 2.2. Why Does Model Extraction Relate to Privacy?

Extraction is commonly grouped under model protection, intellectual property, or API security. Nonetheless, it carries privacy implications:

- A surrogate model can be used to scale inference on other data or run outside original access controls.
- Attackers can use detailed API responses to craft query sets or auxiliary models, then attempt MIA or attribute inference.
- A copied model can propagate memorized behaviors or sensitive outputs of the original model.
- If a surrogate is distributed, the organization loses control over execution environments, logs, query limits, and related data deletion workflows.

Do not overstate: **extraction does not equate to recovering training data**. Measure fidelity, inference risk, and data disclosure risk separately.

## 3. Threat Model: What Can the Attacker Observe?

Before testing, define the target model, access surface, capabilities, and attacker goals. Saying "the model could be attacked" is too vague to build tests.

### 3.1. Common Access Levels

| Level | Information the Adversary May Hold | Example |
|---|---|---|
| **Black-box** | Submits inputs and observes outputs only via API/UI | Prediction service user sending queries or data |
| **Gray-box** | Holds partial info like model family, schema, some auxiliary data, or output probabilities | Integration partner knowing classifier type and receiving confidence scores |
| **White-box** | Scoped access to weights, architecture, gradients, checkpoints, or internal states | Insider or party with model artifact access |
| **Training-data auxiliary access** | Holds reference dataset of similar distribution or background info | Researcher aware of similar public data sources |
| **Repeated-query access** | Can send high volumes of queries across time, accounts, or tenants | API lacking query caps or with weak quota isolation |

These labels describe **practical information and capabilities**, not formal security tiers. A black-box API returning full probabilities and permitting millions of queries can still pose substantial risk.

### 3.2. Defining Target and Assumptions

A minimal threat model must answer:

- What is the model used for, and what types of data trained it?
- What data category do target records belong to? Are sensitive or children's data involved?
- What prior knowledge must the attacker hold about individuals or data distribution?
- Do they access probabilities, logits, embeddings, top-k, scores, or labels only?
- Can they create multiple accounts or distribute queries across IPs/tokens?
- Is shadow/auxiliary data available to train an attack model?
- By what criteria is an attack considered successful, and what is the impact on individuals?
- Are prior controls in place such as DP training, output restrictions, quotas, and logging?

Do not assume every attacker knows the training distribution, nor that they always hold perfect auxiliary data. Evaluate multiple realistic and reasonably conservative scenarios.

## 4. How Does Membership Inference Work?

### 4.1. Signals from Memorization

A model overfitted to training data (*overfitting*) may predict previously seen records more accurately or confidently than similar unseen records. Attackers exploit this difference to guess membership.

For classifiers, a simple approach observes:

- Loss on the target record.
- Predicted probability for the true label.
- Confidence or entropy.
- Differences across shadow models trained with/without the record.
- Other output features like margin between the top two classes.

These signals **are not always reliable**. A model can be confident on unseen records; a training record can be misclassified or have low confidence. MIA must be evaluated on properly constructed member and non-member sets.

### 4.2. Intuitive Example

An image classifier outputs probability scores:

~~~text
Record A:
P(correct label) = 0.99
Loss = 0.01

Record B:
P(correct label) = 0.57
Loss = 0.56
~~~

If A belongs to train and B does not, the gap may suggest membership. Yet attackers generally **do not know the target record's membership label**. They must learn a decision rule from reference data, shadow models, or statistical assumptions.

One cannot conclude "0.99 means member". High confidence may stem from an easy record, skewed distribution, or an overconfident model.

### 4.3. Shadow Models and Attack Models

A commonly studied technique:

1. Assemble one or more auxiliary datasets whose distribution approximates target data.
2. Train **shadow models** with similar architecture or training workflows.
3. Record outputs on records inside shadow train (*members*) and outside shadow train (*non-members*).
4. Use those output features to train an **attack model** distinguishing the two groups.
5. Evaluate the attack model on an independent test set with known membership.

~~~mermaid
flowchart TD
    A["Approved auxiliary data"] --> B["Create shadow train / shadow holdout"]
    B --> C["Train shadow models"]
    C --> D["Collect outputs for members and non-members"]
    D --> E["Extract features: loss, confidence, entropy"]
    E --> F["Train attack model"]
    G["Target model and target records"] --> H["Collect outputs per threat model"]
    F --> I["Attack model scores membership"]
    H --> I
    I --> J["Evaluate by threshold, FPR, precision, and subgroups"]
~~~

This diagram describes an evaluation workflow inside an **approved research environment**. Auxiliary data must be vetted for usage rights and real-data presence; never arbitrarily take real customer records as attack data.

### 4.4. MIA Attack Variants

- **Threshold/loss-based:** classifies membership using loss or confidence thresholds.
- **Shadow-model-based:** learns differences between members and non-members across multiple shadow models.
- **Likelihood-ratio:** compares output fit across reference models or distributions.
- **Embedding/representation-based:** exploits hidden features or representations when corresponding access exists.
- **Label-only:** uses only predicted labels, sometimes probing label stability under input perturbations.
- **Generative-model membership inference:** attempts to infer whether a text/image sample or passage appeared in training via likelihood, loss, perplexity, or output comparisons.

Not every technique applies to every architecture. Attack success depends on access rights, data distribution, model design, and evaluation methodology.

## 5. Evaluating MIA: Which Metrics Matter?

Reporting only "90% accuracy" can mislead if data is artificially balanced, real base rates are very low, or thresholds were tuned after seeing the test set.

| Metric | Meaning | Limitations |
|---|---|---|
| **Attack accuracy** | Fraction of members/non-members correctly predicted | Sensitive to class ratio; easily inflated with artificial base rates |
| **AUC ROC** | Ability to rank members above non-members across thresholds | Does not directly show precision at very low FPR |
| **TPR at low FPR** | Member detection rate when false alarms are tightly bounded | Requires sufficient samples for stable estimation |
| **Precision** | Among predicted members, fraction truly in train | Depends heavily on real-world membership base rate |
| **Advantage** | Difference between TPR and FPR at a threshold | Describes only one threshold; cannot replace full evaluation |
| **Calibration** | Whether attack scores match empirical probabilities | Needs checking per subgroup and deployment distribution |
| **Subgroup gap** | Inference disparity across data subgroups | Small groups cause uncertainty; avoid re-identification in reports |

A commonly studied metric is:

\[
\text{Advantage} = \text{TPR} - \text{FPR}
\]

Where:

- **TPR** (true positive rate) is the fraction of true members detected by the attack.
- **FPR** (false positive rate) is the fraction of non-members falsely flagged as members.

An advantage of 0 at one threshold means the attack fails to separate the two groups under that criterion; it does not prove the model is safe against all MIAs, all datasets, and all threat models.

### 5.1. Why Does Precision Depend on Base Rate?

Suppose in a scenario 1% of records are training members. An attack has 80% TPR and 5% FPR. Out of 10,000 cases:

- True members: 100; roughly 80 detected.
- Non-members: 9,900; roughly 495 falsely flagged.
- Precision is approximately \(80/(80+495) \approx 13.9\%\).

The attack achieves relatively high TPR yet most alerts remain false. This matters when interpreting impact, notifications, or making claims about an individual.

These numbers only illustrate Bayes' rule, not a benchmark of any real model.

### 5.2. Pre-Selecting Thresholds and Reporting Multiple Operating Points

- Split train/validation/test for the attack model.
- Select thresholds on validation based on stated objectives.
- Keep the test set independent for final reporting.
- Report AUC alongside TPR at several appropriate low FPRs.
- State sample sizes, confidence intervals, or uncertainty.
- Never pick thresholds after inspecting the test set and report them as independent results.
- Assess precision under realistic base rates where substantiated.

### 5.3. Evaluating by Subgroup While Protecting Small Samples

A model may leak membership more strongly for certain groups—such as small cohorts, rare records, or sensitive data. Measure subgroup attack disparities **when authorized and sample sizes suffice**; aggregate or suppress overly small groups so reports cannot re-identify individuals.

## 6. Model Extraction: Replicating Model Behavior

### 6.1. Principle

In extraction, an adversary sends many inputs to the target model, collects outputs, and uses them to train a **surrogate model**. Goals may include copying classification functionality, approximating decision boundaries, reproducing ranking behavior, or mimicking model replies.

General process:

1. Select query space and input types.
2. Send queries to the target model API/UI.
3. Store outputs returned by the API.
4. Train the surrogate model on input/output pairs.
5. Compare surrogate behavior against the target model on an evaluation set.
6. Iterate query selection to boost fidelity or input-space coverage.

### 6.2. Richer Outputs Can Make Extraction Easier

| Output | Exposed Information | Consequence |
|---|---|---|
| **Top-1 label** | Predicted class | Less granular yet still useful signal |
| **Top-k labels** | Multiple ranked classes | Reveals additional decision structure |
| **Confidence/probability vector** | Scores across multiple classes | Helps surrogates learn closer decision boundaries |
| **Logits** | Pre-softmax scores | Reveals more about margins and output structure |
| **Embeddings/hidden representations** | Internal representations | Creates new inference and cloning surfaces |
| **Gradients/checkpoints** | Internal model information | White-box access aids extraction and other attacks |

Restricting outputs reduces information available to adversaries, yet **top-1 does not guarantee extraction immunity** if attackers have enough queries and models can learn from labels. Assess quotas, response content, inputs, and alternate access paths together.

### 6.3. Fidelity Has Multiple Definitions

- **Agreement rate:** fraction of inputs where surrogate and target predict the same label.
- **Output similarity:** similarity of score/logit distributions when observation access applies.
- **Task performance:** surrogate quality against independent ground truth.
- **Decision-boundary similarity:** closeness of decision boundaries in critical input regions.
- **Coverage:** surrogate performance across diverse domains/groups beyond queried samples.

A surrogate with high agreement with the target model may still have low real-world quality if both err on ground truth. Therefore report both **agreement and independent utility**.

## 7. Controlled Extraction Evaluation

Tests require a lawful, representative input set, avoiding querying real personal data beyond purpose. Design elements:

1. **Target model:** record version, checkpoint, API config, output policy.
2. **Test account:** dedicated token/quota, permitted scope, and time window.
3. **Query set:** synthetic data, authorized data, or suitable public benchmarks.
4. **Surrogate baseline:** pick reference architecture, document architecture and query counts.
5. **Query budget:** volume, rate, account and tenant caps.
6. **Measure fidelity:** agreement, task performance, output similarity, and subgroups.
7. **Measure cost:** request counts, latency, serving cost, and data received.
8. **Iterate:** compare multiple budgets and sampling strategies while holding out an independent test set.
9. **Assess risk:** determine how well functionality is cloned and whether it facilitates MIA or personal data inference.

~~~mermaid
flowchart TD
    A["Target model and API in test environment"] --> B["Approved query budget and test account"]
    B --> C["Usage-rights-verified query set"]
    C --> D["Collect outputs per policy"]
    D --> E["Train surrogate"]
    E --> F["Evaluate on independent test set"]
    F --> G["Agreement / utility / coverage / cost"]
    G --> H["Assess cloning level and privacy risk"]
    H --> I["Adjust outputs, quotas, monitoring, and controls"]
~~~

### 7.1. Beware of Adaptive Querying

An extraction strategy may choose the next query based on previous outputs rather than sampling randomly. Testing only a fixed query set can underestimate adversary capability. Build diverse query scenarios in authorized environments and document goals/threat models.

### 7.2. Avoid Unnecessary Real-Data "Bait"

Avoid using user photos, medical records, prompts with secrets, or internal documents as queries merely to see how the model responds. Use synthetic data or approved benchmarks; if real data must be tested, establish legal basis, limits, permissions, and deletion plans.

## 8. Distinguishing Membership Inference from Model Extraction in Investigations

| Investigation Question | MIA | Model Extraction |
|---|---|---|
| Testing if a specific record was in train? | Yes | Not the direct goal |
| Requiring thousands/millions of queries? | Attack-dependent; may require | Usually beneficial for surrogates, though budget varies by model |
| Requiring an attack model? | Common in shadow-model methods | Requires surrogate/student model |
| Key metrics | TPR/FPR, precision, advantage, AUC | Agreement, fidelity, task performance, query cost |
| Direct privacy impact | Infers presence of data | Indirect; may facilitate follow-on attacks |
| Core controls | Differential privacy, curbing memorization, leakage checks | Access/query management, output reduction, rate limits, watermarking/monitoring |

If an API returns high-precision confidence scores and an attacker extracts a close surrogate, the organization may need to **further assess MIA on the surrogate**. However, high surrogate accuracy does not prove it can accurately infer membership.

## 9. Differential Privacy: A Key Protection Mechanism for Training Data

**Differential privacy (DP)** is a mathematical framework bounding how much one individual can influence an algorithm's output, comparing output distributions across two datasets differing by the presence of one data unit (under a chosen adjacency definition).

With DP-SGD, the workflow typically:

1. Computes per-sample or per-unit gradients.
2. Clips gradients to bound one sample's influence.
3. Adds calibrated noise.
4. Accumulates privacy loss budget across training steps.
5. Reports \(\epsilon\), \(\delta\), sampling, step counts, and protection unit definition.

### 9.1. Meaning of Epsilon and Delta

Commonly, a mechanism is \((\epsilon,\delta)\)-DP if for any two adjacent datasets and any output set \(S\):

\[
P[M(D)\in S] \le e^\epsilon P[M(D')\in S] + \delta
\]

- **\(\epsilon\)**: smaller values generally yield stronger privacy guarantees under the same definition and conditions.
- **\(\delta\)**: permissible failure/residual probability in the guarantee; must not be chosen arbitrarily.
- **Adjacency**: defines whether one unit change is a record, a person, or all records of one person.

If a student has thousands of rows, record-level DP is not equivalent to **user-level DP**. For individual privacy, choose adjacency reflecting the **subject unit requiring protection**.

### 9.2. DP Is Not an "Absolute Safety" Label

DP does not erase previously collected data, replace access controls, block all system attacks, or resolve processing purpose, notices, or retention. It provides a guarantee regarding data influence under the disclosed mechanism, parameters, and assumptions.

### 9.3. Accounting and Composition

Repeated training runs, fine-tuning, releases, or queries accumulate privacy loss depending on mechanisms and accounting models. A DP report should describe:

- Adjacency definition and individual unit.
- \(\epsilon\), \(\delta\), and accountant method.
- Sampling rate, clipping norm, noise multiplier, steps/epochs.
- Runs, checkpoints, releases, and composition mechanics.
- Whether validation data, prompts, logs, or human reviews fall inside protection scope.

Never write "uses DP-SGD" while leaving the privacy budget blank and declaring MIA solved.

## 10. MIA Mitigation Controls and Their Limits

| Control | Risk-Reduction Mechanism | Limitations to Measure |
|---|---|---|
| **Reduce overfitting** | Early stopping, regularization, augmentation, proper validation | Does not guarantee privacy; effects vary across groups |
| **Reduce duplicates & excess data** | Dedupe, filter records, limit occurrences per individual | Needs accurate entity matching; do not discard lawful data arbitrarily |
| **Differential privacy** | Bounds one training unit's influence on outputs | Utility cost; must disclose adjacency and accounting |
| **Reduce output detail** | Omit logits/confidence when unneeded | Label-only MIA may still succeed |
| **Access control** | Restrict who can call APIs/checkpoints and for what purpose | Authorized callers may still abuse or query across channels |
| **Anomaly monitoring** | Detect systematic query patterns or repetition | Attackers may distribute traffic or mimic normal users |
| **Limit training data** | Minimize and filter sensitive data types | Assess purpose, quality, and bias impacts |
| **Post-training remediation** | Delete data or retrain/unlearn upon valid requests | Deleting sources does not automatically remove influence from model weights |

### 10.1. Reducing Overfitting Is Not a Privacy Guarantee

A well-generalized model exhibits smaller train/test gaps, potentially weakening some MIA signals. Yet MIA can exploit other signals, outliers, rare groups, or overly rich outputs. Test attacks directly rather than assuming "close train/test accuracy means safe".

### 10.2. DP-SGD and Utility

Noise can lower utility, especially with small data, skewed distributions, or small subgroups. Experiments should compare:

- Overall and subgroup quality.
- MIA metrics under the defined threat model.
- Privacy budget and sensitivity analysis.
- Impacts on calibration and critical error rates.
- Compute cost, reproducibility, and stability.

Never silently weaken privacy guarantees merely to boost accuracy. Changes must pass review by data owners, ML, privacy, and designated roles.

## 11. Model Extraction Mitigation Controls

### 11.1. Governing Model Invocation Rights

- Expose APIs only for approved applications and purposes.
- Authenticate client identities and authorize by tenant, feature, and data class.
- Enforce quotas, rate limits, and cumulative query caps across legitimately linkable identifiers.
- Protect credentials; avoid embedding API keys in public client apps.
- Restrict access to embeddings, logits, gradients, checkpoints, and model artifacts.
- Use temporary/JIT access for model administration when appropriate.
- Separate testing, research, and production environments.

### 11.2. Suppress Unneeded Output Detail

Before returning scores, ask whether the product truly needs:

- Full class probabilities?
- High-precision confidence scores?
- Logits or embeddings?
- Internal explanations or intermediate outputs?
- Repeated calls on the same record with slightly varied parameters?

Return only the minimum information required for the task. Still, **output reduction is defense-in-depth**, not extraction elimination. Attackers can still learn from top-1 labels across many queries.

### 11.3. Rate Limiting and Query Budgets

- Set quotas per user, API key, tenant, app, and organizational account.
- Enforce aggregate multi-layer quotas to prevent splitting across credentials.
- Monitor query distributions, input diversity, repetition patterns, and anomalous spikes.
- Maintain alerting, investigation, and revocation workflows upon abuse detection.
- Ensure caps do not unduly hinder legitimate users or discriminate across customer groups.

IP-only rate limits are easily bypassed via proxies or shared networks; quotas must suit architecture without falsely grouping unrelated legitimate users.

### 11.4. Model Watermarking and Fingerprinting

Some techniques embed markers or distinctive behaviors to help detect stolen models. Effectiveness depends on algorithms, transformations/retraining resilience, and adversaries. Watermarks are never sole proof of infringement and do not replace access or query controls.

## 12. Controls That Can Create Trade-Offs or Backfire

- **Top-1 only:** trims information yet does not halt learning from labels.
- **Arbitrary output noise:** can degrade utility, widen subgroup error gaps, and lacks DP guarantees.
- **Overly tight rate limits:** can break legitimate workflows and penalize heavy legitimate services.
- **Monitoring all inputs:** can create new sensitive prompt/data repositories and retention risks.
- **Retaining all checkpoints for forensics:** enlarges data surface and risk of old models remaining accessible.
- **Hiding confidence while returning embeddings:** may still expose useful structural information.
- **Blocking single IPs:** can disrupt schools, enterprises, or home networks sharing IPs.

Each control needs a **clear goal, metric, impact limit, and re-evaluation plan**. Anti-extraction must never become an excuse for unbounded telemetry collection.

## 13. Joint Privacy and Utility Evaluation

A change that lowers MIA while causing higher error rates for a small group can create other rights and fairness harms. Evaluate both concurrently.

| Measurement Group | Example Metrics | Questions |
|---|---|---|
| **Privacy leakage** | AUC, TPR@low FPR, advantage, base-rate precision | How strongly does the attack separate members from non-members? |
| **Model utility** | Accuracy, F1, AUROC, calibration, task error | How much does task quality drop? |
| **Fairness/subgroups** | Error and MIA gaps across sufficiently sized groups | Does the control disproportionately burden a group? |
| **Extraction resistance** | Agreement/fidelity per query budget, query cost | How closely can surrogates clone behavior? |
| **Operational security** | Query rates, quota violations, anomaly detection | Are API controls working in practice? |
| **Data governance** | Data inventory, retention, access, provenance | Are data and checkpoints properly lifecycle-managed? |

No single scalar score adequately combines everything. Reports must clearly show **trade-offs** and decision rationales, particularly when training data is sensitive or involves vulnerable groups.

### 13.1. Before/After Comparison Table

| Model | MIA AUC | TPR at 1% FPR | Utility Accuracy | Query/API Policy |
|---|---:|---:|---:|---|
| Baseline | 0.72 | 18% | 94% | Full confidence |
| Regularization | 0.64 | 11% | 93% | Full confidence |
| DP-SGD (test config) | 0.55 | 4% | 89% | Full confidence |
| DP-SGD + restricted output | 0.54 | 3.5% | 89% | Top-1 label |

All values are **purely fictitious illustrations**. They are neither benchmarks nor guarantees; interpreting real results requires sample sizes, confidence intervals, attack suites, DP epsilon/delta configs, and deployment scenarios.

## 14. Organizational MIA and Extraction Evaluation Workflow

~~~mermaid
flowchart TD
    A["Define training data and processing purpose"] --> B["Build threat model and access surface"]
    B --> C["Classify data, subjects, and sensitivity"]
    C --> D["Design approved benchmark/attack tests"]
    D --> E["Choose baselines and independent test sets"]
    E --> F["Measure MIA leakage and extraction fidelity"]
    F --> G["Measure utility, subgroups, and uncertainty"]
    G --> H{"Risk exceeds internal threshold?"}
    H -->|Yes| I["Minimize data, adjust train/output/access policy"]
    I --> D
    H -->|No| J["Document decision, scope, and conditions"]
    J --> K["Deploy monitoring and periodic testing"]
    K --> L["Re-open when data, model, API, or purpose changes"]
~~~

### 14.1. Required Gates

1. **Pre-training:** define purpose, legal basis, sources, and data types; strip unneeded data; assess sensitivity.
2. **Training:** monitor overfitting, duplicates, checkpoints, and DP configs if used.
3. **Pre-release:** run attack suites, evaluate API outputs, verify model artifact access controls.
4. **Deployment:** monitor queries, quotas, users, and new access paths.
5. **Post-release:** check drift, incidents, vendor/model changes, and data deletion requests.
6. **Retirement:** revoke APIs/credentials, purge checkpoints and artifacts per policy, handle copies and logs.

### 14.2. Acceptance Thresholds Must Be Pre-Defined

MIA or extraction thresholds are internal governance criteria tailored to data type, threat model, and impact; no universal number fits every model. A model trained on public data needs different evaluation from one trained on health records. Document who approved the threshold, why it fits, uncertainty bounds, and actions upon failure.

## 15. Privacy in Prompts, Embeddings, and Language Models

MIA and extraction do not apply solely to traditional classifiers. In language models and embedding systems, leakage paths include:

- User prompts retained in logs or used for unintended fine-tuning.
- Embeddings of private documents stored and queryable by unauthorized users.
- Models memorizing rare passages or sensitive strings from training data.
- API outputs revealing excessive probabilities or internal structure.
- Surrogates learning to mimic responses across repeated queries.
- Caches, evaluation datasets, or checkpoints carrying content users asked to delete.

### 15.1. Distinguishing RAG from Training

In Retrieval-Augmented Generation (RAG), data is fetched from a knowledge store at inference time; that data **need not reside in model weights**. An answer containing private document text may result from misconfigured RAG access controls rather than training membership MIA.

When investigating, separate:
- Training data that shaped weights.
- Data retrieved from vector/search indexes.
- Prompts/context sent to the model.
- Output caches and logs.
- Documents fed into fine-tuning or prompt tuning.

Do not label every "model remembers data" case as MIA; trace the exact data path.

### 15.2. Embeddings Are Not Anonymous by Default

Embeddings are generally unreadable as raw text, yet can link to documents or aid inference under certain threat models. Manage mappings, access controls, retention, deletion, and re-identifiability assessments. Converting PII into vectors is not anonymization.

## 16. Deleting Personal Data and Trained Models

A subject deletion request can span multiple components:

1. Source data in business systems.
2. Preprocessed copies, dataset snapshots, and feature stores.
3. Prompt/evaluation/log data if relevant data appears there.
4. Checkpoints, fine-tuned models, adapters, or derived artifacts.
5. Embeddings/indexes if data entered RAG.
6. Copies managed by vendors or testing environments.

**Deleting a source record does not automatically remove its influence from model weights.** Depending on context and obligations, organizations must evaluate deletion, retraining, machine unlearning, processing restriction, or other suitable solutions. Never assume every deletion request forces full model retraining, nor assume source deletion satisfies every obligation.

### 16.1. Machine Unlearning and Verification Limits

Unlearning attempts to strip the influence of specific data or groups from a trained model. Methods and guarantee strengths vary; unchanged utility alone **does not prove** data was forgotten in privacy terms.

Actions may include:
- Identifying affected data entities and checkpoints.
- Selecting appropriate retrain-from-scratch baselines or unlearning methods.
- Testing membership before/after on suitable test data.
- Evaluating utility and subgroup impacts.
- Governing optimizer states, caches, adapters, and artifact copies.
- Documenting limitations and unverified scope.

### 16.2. Checkpoint Retention

Checkpoints may store weights, optimizer states, embeddings, or other artifacts. Inventories need owners, purposes, retention limits, storage locations, read permissions, and copies. Do not retain all checkpoints indefinitely "for research" without valid purpose and basis.

## 17. Testing Evidence and Reporting

A good report lets another reviewer reproduce conclusions without viewing real personal data.

Illustrative YAML template:

~~~yaml
assessment_id: "AI-PRIV-DEMO-008"
model_reference: "model-family-v3"
model_version: "checkpoint-2026-11-test"
assessment_date: "2026-11-30"
scope:
  training_data_class: "synthetic-and-approved-reference"
  access_model: "black-box-api"
  output_detail: "top-k-and-confidence"
attacks:
  membership_inference:
    methods: ["loss-threshold", "shadow-model"]
    metrics:
      auc: 0.56
      tpr_at_fpr_1_percent: 0.04
      precision_at_assumed_base_rate: null
    limitations:
      - "Auxiliary data is not fully representative"
      - "Small subgroup results suppressed"
  model_extraction:
    query_budget: 10000
    agreement_rate: 0.82
    task_performance_reference: 0.76
    limitations:
      - "Evaluation uses an approved synthetic query set"
controls:
  - "Output precision restricted"
  - "Per-tenant quotas enabled"
  - "DP accounting reviewed"
result: "needs_review"
evidence_refs:
  - "restricted://ai-privacy/assessment-run-008"
owner_role: "Model privacy lead"
review_due: "2026-12-15"
~~~

Numeric values and reference names in the YAML are **purely hypothetical**. Never copy customer data, prompts, emails, tokens, full logits, or member lists into broadly accessible audit files. Point only to access-controlled evidence repositories.

### 17.1. Reports Must State Limitations

Include:
- Attack suite and code version.
- Dataset, split strategy, and adjacency if DP applies.
- Threat model and assumed attacker knowledge.
- Metrics, thresholds, base rates, and confidence intervals.
- Sample counts, excluded/suppressed subgroups, and reasons.
- Model/checkpoint/API versions.
- Query budgets, output policies, and rate-limit settings.
- Untested scenarios, missing evidence, and remediation plans.

Do not claim "the model leaks no data" based on a small attack suite. Scope conclusions accurately: **"no leakage exceeding criteria was observed across the tested scenarios"**.

## 18. Practical Scenario: Health Risk Prediction Model

**Hypothetical context:** an organization builds a readmission risk prediction model from medical records. An internal API returns probabilities across three risk tiers; the model was trained on pseudonymized patient data. An integration partner requests full logits to optimize UI rendering.

### 18.1. Risks to Identify

- MIA could help infer whether an individual appeared in the treatment dataset.
- Small cohorts or rare records may suffer higher leakage than average.
- Detailed logits could widen the extraction surface compared to returning only needed recommendation tiers.
- Partner APIs might permit repeated querying or credential sharing.
- Old snapshots and checkpoints could remain downloadable by personnel who rotated off the task.
- Pseudonymized source data remains linkable to individuals via mapping tables.

### 18.2. Assessment Plan

1. Establish data lineage, define adjacency (patient vs. record), and check duplicates.
2. Build MIA benchmarks with suitable members/non-members, split by time and sufficiently sized groups.
3. Measure AUC, TPR at low FPR, precision at realistic base rates, and uncertainty.
4. Train surrogates under trial query budgets; compare agreement and task performance.
5. Compare top-1/risk-tier outputs against full logits for utility and leakage/extraction.
6. Evaluate DP-SGD with a suitable privacy accountant; report epsilon/delta, adjacency, utility, and affected groups.
7. Verify tenant quotas, credentials, audits, and partner access revocation.
8. Define workflows for data deletion requests and checkpoint/model artifact handling.
9. Route findings to privacy, legal, security, and model owners to decide release scope.

### 18.3. Decision Criteria

Do not expose full logits to partners merely to "optimize UI rendering". Substantiate why detailed outputs are needed and verify residual leakage/extraction stays within approved criteria. Consider phased release with minimal outputs, quotas, and monitoring, expanding only with supporting evidence.

**Do not extrapolate from this example to derive a universal MIA/epsilon threshold for health data.** Required protection depends on data, affected groups, threat model, and applicable obligations.

## 19. Pre-Release Model Testing Matrix

| Test ID | Scenario | Expected Result |
|---|---|---|
| AI-PRIV-01 | MIA on identically distributed members/non-members | Full report of baseline, AUC, TPR/FPR, and precision |
| AI-PRIV-02 | Rare records or outliers | Assess leakage without publishing re-identifiable small-group metrics |
| AI-PRIV-03 | Time-ordered members/non-members | No distribution mixing that skews attack metrics |
| AI-PRIV-04 | Threshold picked on test set | Flag invalid methodology; mandate separate validation |
| AI-PRIV-05 | Replace confidence output with top-1 | Re-measure MIA and utility; do not assume safety |
| AI-PRIV-06 | Extraction across rising query budgets | Report agreement, task performance, and cost per budget |
| AI-PRIV-07 | Querying across multiple accounts/tenants | Verify aggregate quotas and distributed-abuse detection |
| AI-PRIV-08 | API exposes unneeded logits/embeddings | Access restricted; outputs minimized |
| AI-PRIV-09 | Unauthorized role accesses checkpoint | Server/storage denies and logs controlled audit event |
| AI-PRIV-10 | DP accounting across multiple releases | Composition, adjacency, epsilon/delta reviewed |
| AI-PRIV-11 | Deletion of training data/embeddings | Workflow handles source, index, artifacts with documented limits |
| AI-PRIV-12 | Vendor fine-tuning or prompt logging | Purpose, retention, deletion rights, and data flows verified |
| AI-PRIV-13 | Subgroup reporting | Sufficient sample sizes; small groups protected in reports |
| AI-PRIV-14 | Utility drop from privacy controls | Fairness, calibration, and business impact evaluated |
| AI-PRIV-15 | Checkpoint/model/API version update | Attack suite re-run scoped to changes |
| AI-PRIV-16 | Post-deployment query anomalies | Alerts, owners, investigation, and revocation workflows operate |

## 20. Common Misconceptions

- **"MIA proves the model memorized data verbatim."** False: MIA infers membership; it does not inherently reconstruct record content.
- **"99% confidence means the record was in train."** False: confidence reflects difficulty, calibration, and distribution.
- **"High MIA accuracy always means high risk to individuals."** Incomplete: check base rates, precision, consequences, auxiliary data, and threat model.
- **"Extraction means recovering training data."** False: extraction primarily clones behavior; data leakage requires separate assessment.
- **"Top-1 only makes extraction impossible."** False: sufficient label queries can still train surrogates.
- **"Using DP-SGD means the model is completely protected."** False: evaluate adjacency, epsilon/delta, accounting, composition, and other data paths.
- **"Close train/test accuracy means MIA fails."** False: test attacks directly.
- **"Embeddings are not PII so they can be shared freely."** False: embeddings can link or assist inference in certain contexts.
- **"IP rate limits suffice against extraction."** False: adversaries can rotate credentials, tenants, or networks.
- **"Deleting records from the DB removes influence from the model."** False: assess checkpoints, embeddings, caches, vendors, and appropriate unlearning/retraining.
- **"Passing one test suffices for all versions."** False: changes in data, models, APIs, and output policies alter leakage.

## 21. Governance and Release Checklist

- [ ] Model purpose, training data, subject groups, and data sensitivity are defined.
- [ ] Inventory covers datasets, copies, checkpoints, adapters, embeddings, prompt logs, and vendors.
- [ ] Threat model specifies black-box/gray-box/white-box access, auxiliary data, and query budgets.
- [ ] MIA and extraction are assessed as distinct attack types with suitable metrics.
- [ ] Members/non-members and train/validation/test are split properly; thresholds never picked on test.
- [ ] MIA reports include AUC, TPR@FPR, precision/base rate, uncertainty, and limitations.
- [ ] Extraction is measured via agreement/fidelity, task performance, coverage, and query cost.
- [ ] Subgroups, rare groups, and report re-identification risks have been reviewed.
- [ ] DP (if used) specifies adjacency, epsilon/delta, accountant, sampling, composition, and utility.
- [ ] Outputs/APIs return only needed info, with quotas and tenant-scoped authorization.
- [ ] Checkpoints, gradients, embeddings, artifacts, and training data have owners and access controls.
- [ ] Anomalous query monitoring avoids storing excessive sensitive telemetry.
- [ ] Deletion/retention covers sources, copies, embeddings, checkpoints, vendors, and unlearning limits.
- [ ] Residual risks and utility/fairness trade-offs are documented and approved by authorized roles.
- [ ] Periodic testing and re-assessment triggers exist when data, models, APIs, or purposes change.
- [ ] QA reports affirm results only within tested scope rather than claiming "unleakable".

## 22. Key Takeaways

**Membership inference seeks to guess whether an individual was in training data; model extraction seeks to replicate model behavior.** The two attacks can relate yet have distinct objectives and metrics. MIA requires evaluation via TPR/FPR, precision, and base rates; extraction requires evaluation via fidelity, utility, and query budgets.

Effective defense demands layered controls: data minimization, controlling overfitting and memorization, applying differential privacy where suitable, restricting output detail, securing APIs/checkpoints, monitoring queries, and managing data/model lifecycles. Every control must be tested alongside utility, fairness, and consequences for individuals. This embodies Privacy by Design, sharing governance, retention, deletion, and privacy impact assessment within the SECURITY_DATA_PROTECTION_PRIVACY module.

### Further Reading

- **Shokri et al. (2017), Membership Inference Attacks Against Machine Learning Models:** foundational work on shadow models and membership inference. https://doi.org/10.1109/SP.2017.41
- **Carlini et al. (2022), Membership Inference Attacks From First Principles:** analysis of MIA evaluation, notably attack metrics and interpretation. https://doi.org/10.1109/SP46214.2022.9833649
- **Tramèr et al. (2016), Stealing Machine Learning Models via Prediction APIs:** foundational work on model extraction through prediction APIs. https://doi.org/10.1109/SEC.2016.41
- **Abadi et al. (2016), Deep Learning with Differential Privacy:** DP-SGD technique and privacy accounting analysis. https://doi.org/10.1145/2976749.2978318
- **Dwork & Roth (2014), The Algorithmic Foundations of Differential Privacy:** mathematical foundations of differential privacy. https://doi.org/10.1561/0400000042
- **NIST AI Risk Management Framework (AI RMF 1.0):** AI risk governance across design, development, deployment, and evaluation. https://www.nist.gov/itl/ai-risk-management-framework
- **NIST Privacy Framework:** lifecycle privacy risk management across data processing. https://www.nist.gov/privacy-framework
- **GDPR — Regulation (EU) 2016/679:** processing principles, data subject rights, data protection by design, and processing security within scope. https://eur-lex.europa.eu/eli/reg/2016/679/oj

These references support study and research. Attack outcomes depend on data, architecture, threat model, access permissions, and evaluation methods; no single metric threshold or DP setting fits all systems. Personal data obligations must always be verified against applicable laws, contracts, and active deployment policies.
