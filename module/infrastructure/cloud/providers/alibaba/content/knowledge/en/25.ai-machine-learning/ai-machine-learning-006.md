# PAI for Training, Managing, and Deploying Models on Alibaba Cloud

## 1. Objectives and Context

In an application deployed on Alibaba Cloud, the AI component usually has a lifecycle longer than a single API call: data changes, training code evolves, multiple model versions must be compared, and the inference service must run reliably under live production traffic. **Platform for AI (PAI)** provides tools to organize that lifecycle on Alibaba Cloud infrastructure, from development to training, version tracking, and model deployment.

After completing this lesson, learners will be able to:

1. Explain the role of PAI in an AI/ML architecture and distinguish DSW, DLC, Designer, Model Gallery, Model Management, and EAS.
2. Design the end-to-end flow: data → experimentation → training → evaluation → version registration → deployment → monitoring.
3. Run an illustrative Python training script, prepare artifacts, and bring the model into PAI's management workflow.
4. Plan deploying the model to **Elastic Algorithm Service (EAS)** so a Java/Spring Boot application can call inference over HTTP.
5. Identify requirements for access control, reproducibility, model quality, latency, cost, and rollback procedures.

The running example is a binary classification model for an e-commerce application. The dataset and ML code are strictly for hands-on practice; simulated metrics **cannot be used to claim the model is suitable for real production data**.

## 2. PAI Components and When to Use Them

PAI is an end-to-end AI development platform, but not every project needs every module. Select components based on workload type and required automation.

| Component | Primary purpose | When to use |
| --- | --- | --- |
| **PAI Data Science Workshop (DSW)** | Cloud interactive development environment: Notebook, VS Code, terminal; run exploratory code | Data exploration, rapid algorithm prototyping, debugging, authoring training scripts |
| **PAI Deep Learning Containers (DLC)** | Run single-node or distributed training jobs with CPU/GPU resources and containerized environments | Reproducible training, large datasets/compute, or scheduled job execution |
| **PAI Machine Learning Designer** | Build visual pipelines with data processing and algorithm components | Low-code experimentation, workflows over large datasets using built-in components |
| **Model Gallery** | Explore, fine-tune, and deploy foundation/open-source models via guided workflows | Fine-tuning or serving ready-made models, especially LLMs |
| **AI Asset Management / Model Management** | Manage datasets, models, versions, metrics, and approval status | Artifact traceability, version comparison, and structured release workflows |
| **PAI Elastic Algorithm Service (EAS)** | Deploy models as online inference services with endpoints and scaling | Applications calling predictions via API with latency and availability requirements |
| **PAI-iTAG** | Data labeling support | Tasks requiring human-annotated data |

DSW is a **development environment**, DLC is a **training job runner**, and EAS is an **inference serving environment**. A Notebook running successfully in DSW does not automatically become a production service. Model Management tracks model identities and versions; actual weight files/artifacts are typically stored in a repository like **Object Storage Service (OSS)**.

Within the `CLOUD_PROVIDERS_ALIBABA` module, PAI integrates with previously covered Alibaba Cloud services: **RAM** for access control, **VPC** for network paths, **OSS** for datasets/artifacts, **Container Registry (ACR)** for custom container images, plus logging/monitoring for operations. **Model Studio/DashScope** focuses on consuming hosted models via API; PAI fits when you need control over development, training, model lifecycle, or self-managed serving.

## 3. Model Lifecycle Architecture

```mermaid
flowchart LR
    A[OSS / MaxCompute / application data] --> B[Data prep & labeling]
    B --> C[PAI-DSW or Designer]
    C --> D[PAI-DLC training job]
    D --> E[Model evaluation & testing]
    E --> F[Artifacts on OSS]
    F --> G[PAI Model Management: version/metrics]
    G --> H[Approval & version selection]
    H --> I[PAI-EAS: inference service]
    I --> J[Spring Boot / backend app]
    I --> K[Metrics / logs / traces]
    K --> L[Degradation detection & iteration]
    L --> B
```

In simple workflows, DSW can train directly or Designer can build a pipeline and export a model. For systems with operational requirements, separate interactive research from reproducible training: version code, run jobs in pinned images, store inputs and outputs durably, and attach clear evaluation records to every release.

### 3.1. Distinguishing Three Asset Types

- **Dataset:** inputs, labels, and metadata; must record data cutoff time, schema, usage permissions, and version.
- **Training run/job:** a concrete execution with code, image, hyperparameters, seed, resources, logs, metrics, and outputs.
- **Model version:** a registered model artifact paired with evaluation results and inference configuration; this version is selected for EAS deployment.

A single training run can produce multiple checkpoints. A logical model can have many versions, and an EAS service can be updated to serve a new version. Avoid relying on a bare filename like `model.pkl` as the sole version identifier.

## 4. Preparing Workspace, Permissions, and Resources

### 4.1. Activation and Setup

Before practicing:

1. Log in to Alibaba Cloud, choose a **region** supporting the required modules/resources, activate PAI, and select or create a **workspace**.
2. Configure users/groups with **Resource Access Management (RAM)** and workspace member roles following least privilege.
3. Choose public pay-as-you-go compute or dedicated resource group quotas; select CPU/GPU based on the workload.
4. Prepare OSS buckets/prefixes for datasets, checkpoints, and model artifacts; verify read/write permissions and storage region.
5. If using custom images, prepare ACR with immutable tags or digests to know the exact execution environment.
6. Set budgets, resource tags, logging, and alerts so experimental resources do not run unattended.

Activating PAI and creating a default workspace may not incur PAI platform fees, **but DSW instances, DLC jobs, EAS services, and associated storage/networking can incur charges**. Pricing, instance types, and availability vary by region; verify current rates before running.

### 4.2. Recommended Project Layout

Example logical artifact layout in OSS (a team convention, **not** mandatory PAI directory names):

```text
oss://my-ml-bucket/ml/customer-conversion/
  datasets/
    v2026-11-01/
      train.parquet
      validation.parquet
      test.parquet
      schema.json
  runs/
    run-001/
      metrics.json
      config.json
      logs/
  models/
    conversion-classifier/
      v1/
        model.joblib
        metrics.json
        manifest.json
```

Bucket names above are illustrative. Real runs must use an account-owned bucket with proper access controls and lifecycle retention rules. Isolate sensitive production data from lab environments; encrypt data at rest and in transit.

## 5. Data Preparation and Pre-Training Evaluation

Pipeline quality depends on more than GPU speed. Define **what the model predicts** (target), **the prediction timestamp**, and **features valid at that timestamp**. For example, when predicting whether a customer will transact in the next 7 days, never include transactions occurring during those future 7 days as input features; that is *data leakage*.

Recommended workflow:

1. Inspect schema, missing values, outliers, duplicates, and label distribution; record provenance and data usage consent.
2. Split `train`, `validation`, and `test` before any step that learns statistics from the data. For time-ordered data, prefer time-based splits; for grouped customer data, prevent the same user from appearing across multiple splits.
3. Fit scalers/encoders/feature selectors **only on train**, and apply the exact same transformations to validation, test, and online inference.
4. Pick business-aligned metrics: `precision`, `recall`, `F1`, `ROC-AUC`, `PR-AUC`, probability calibration, or regression metrics; never assume accuracy alone suffices, especially with class imbalance.
5. Store dataset version, seed, feature definitions, train/test data, and baseline results. Never tune hyperparameters repeatedly against the test set.

Data in DSW can come from mounted OSS files, NAS, or systems like MaxCompute. For big data flows, DataWorks can prepare data and Designer can assemble visual pipelines; enforce access controls on both PAI and upstream data services.

## 6. Illustrative Python Training Example

We train a simple classifier with `scikit-learn` and produce a reloadable artifact for serving. Synthetic data from `make_classification` keeps the example independent of real data; evaluation metrics **are meaningful only for this synthetic dataset**.

### 6.1. `train.py` Code

```python
import argparse
import json
from pathlib import Path

import joblib
from sklearn.datasets import make_classification
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", default="./artifacts")
    args = parser.parse_args()

    # Synthetic data: 12 features, ~10% positive class.
    X, y = make_classification(
        n_samples=5000,
        n_features=12,
        n_informative=6,
        n_redundant=2,
        weights=[0.90, 0.10],
        random_state=42,
    )

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.20, stratify=y, random_state=42
    )

    model = Pipeline([
        ("scale", StandardScaler()),
        ("classifier", LogisticRegression(max_iter=1000, random_state=42)),
    ])
    model.fit(X_train, y_train)

    scores = model.predict_proba(X_test)[:, 1]
    metrics = {
        "roc_auc": float(roc_auc_score(y_test, scores)),
        "average_precision": float(average_precision_score(y_test, scores)),
        "samples_test": int(len(y_test)),
        "seed": 42,
        "feature_count": 12,
    }

    out = Path(args.output_dir)
    out.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, out / "model.joblib")
    (out / "metrics.json").write_text(
        json.dumps(metrics, indent=2), encoding="utf-8"
    )
    print(json.dumps(metrics))


if __name__ == "__main__":
    main()
```

In DSW, select a Python image with compatible `scikit-learn` and `joblib`, create `train.py`, and run:

```bash
python train.py --output-dir ./artifacts
```

After execution, `model.joblib` and `metrics.json` are generated. Record the **exact versions** of Python, scikit-learn, joblib, and dependencies in a manifest/lockfile; serialization formats such as pickle/joblib are version-sensitive and **unsafe to load from untrusted sources**.

For simplicity, the example uses a single test split. Real projects must maintain an independent validation split for algorithm/hyperparameter selection, evaluating the held-out test set only when finalizing a release candidate.

### 6.2. Moving the Same Code to PAI-DLC

Once validated in DSW, promote training to **DLC** to run independently of the Notebook and retain job history:

1. Place `train.py` in Git/OSS or a code source accessible to DLC; pin the commit or code version.
2. Choose an image with the exact Python version and libraries; use a compatible built-in image or an approved custom image from your registry.
3. Create a training job in the workspace **DLC** section. Select the resource source, worker count, CPU/RAM/GPU, network, and required permissions.
4. Configure the code source and an **output path mounted to durable storage**. For example, if an admin mounted OSS output at `/mnt/model-output`, the startup command is:

   ```bash
   python train.py --output-dir /mnt/model-output
   ```

5. Submit the job and monitor status, stdout/stderr logs, container startup events, CPU/GPU usage, and results. Verify `model.joblib` and `metrics.json` actually exist in OSS after the job finishes.

`/mnt/model-output` is an **illustrative user-configured mount path**, not a universal default for every DLC job. When using the PAI SDK/Estimator with SDK output channels, specific paths and environment variables may apply; follow the chosen submission contract. Never assume files on ephemeral container local disks persist after job completion.

**Single node or multi-node?** This example needs only one CPU worker. Add GPUs and workers only when the algorithm supports distributed training and data/batch sizes justify communication overhead. Allocating multiple GPUs does not automatically parallelize sequential scikit-learn code.

### 6.3. Low-Code Path with Designer

If you prefer not to write code for the entire pipeline, open **Machine Learning Designer** and build a workflow: read data → preprocess → split → train → evaluate. Run the components, inspect metrics, and save the pipeline. Passing models can be exported/registered per the chosen component's capabilities. Designer offers many built-in components, but artifact formats and deployment paths vary by algorithm; verify a component's deployment support rather than assuming every model shares the same interface.

## 7. Model Version Management in PAI

After training, register the artifact under **AI Asset Management → Models** in your workspace (exact menu labels may vary with PAI UI updates). Model Management lets you create a new model or add a version to an existing model, linking the OSS artifact URI, evaluation metrics, inference configuration, and approval status.

Example team-defined registry record:

| Field | Example | Meaning |
| --- | --- | --- |
| Model | `conversion-classifier` | Logical identity of the model |
| Version | `v1` | Immutable artifact version |
| Artifact URI | `oss://my-ml-bucket/ml/customer-conversion/models/conversion-classifier/v1/` | Location of model for inference |
| Code revision | `git:<commit-hash>` | Link back to training code |
| Data revision | `v2026-11-01` | Dataset used for training/evaluation |
| Metrics | `roc_auc`, `average_precision`, cohort test results | Comparison baseline |
| Approval | `Pending` / `Approved` / `Rejected` | Release readiness gate |
| Runtime | Python + library versions + serving image digest | Reproducibility conditions for deployment |

**Approval status note:** PAI docs describe version statuses `Pending`, `Approved`, and `Rejected`; when approval workflows are configured, status transitions can trigger notifications or EAS updates via event rules. **Approved status does not replace quality, security, and load testing**, and event rules are not enabled by default in every workspace. Automate production updates only after putting proper controls in place.

### Auditable Promotion Workflow

1. Register the version with complete artifact URI, manifest, runtime, and metrics.
2. Run offline evaluation against the held-out test set, baseline, and key cohorts; check for data leakage, degradation, and subgroup disparities.
3. Deploy to staging with the exact input schema; test authentication, error paths, and endpoint performance.
4. Approve the version under assigned permissions and deploy to EAS.
5. After rollout, record which version EAS is serving, timestamp, resource config, and operator. Keep the previous version ready for rollback.

A model registry provides traceability; **reproducing** a model also requires the dataset snapshot, code, environment, seed, hyperparameters, and runtime. Even on GPUs, some operations remain non-deterministic, so document acceptable variance tolerances.

## 8. Deploying Models as APIs with PAI-EAS

### 8.1. Choosing a Deployment Method

EAS takes a model and serving config to stand up an inference service. Two common approaches exist:

- **Built-in runtime/processor:** fits model formats natively supported by EAS; avoids building an HTTP server.
- **Custom image:** packages your own inference server when custom feature engineering, post-processing, or unsupported frameworks are needed.

To deploy, select the registered model/version, click **Deploy in EAS**, review inference settings, and configure resource type, instance type/CPU/GPU, instance count, networking, authentication, and artifact location. GPUs benefit deep learning/LLMs, while small logistic regression models generally run more cost-effectively on CPU.

The `joblib` model in our example needs a matching Python runtime. **Do not treat `model.joblib` as a ready-to-serve API**: with a custom image, you must provide an HTTP inference server and configure the model path, port, and request/response contract. Example in-container server:

```python
# server.py — illustrative inference interface for a custom image
import os
import joblib
import numpy as np
from fastapi import FastAPI
from pydantic import BaseModel, Field

app = FastAPI()
model = joblib.load(os.environ.get("MODEL_PATH", "/mnt/models/model.joblib"))


class PredictRequest(BaseModel):
    features: list[float] = Field(min_length=12, max_length=12)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/predict")
def predict(payload: PredictRequest):
    scores = np.asarray([payload.features], dtype=float)
    probability = float(model.predict_proba(scores)[0, 1])
    return {"score": probability, "label": int(probability >= 0.5)}
```

A matching container definition:

```dockerfile
FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY server.py ./
ENV MODEL_PATH=/mnt/models/model.joblib
EXPOSE 8080
CMD ["uvicorn", "server:app", "--host", "0.0.0.0", "--port", "8080"]
```

`requirements.txt` must pin compatible versions of `fastapi`, `uvicorn`, `numpy`, `scikit-learn`, and `joblib`; for production, pin versions/digests and scan images for vulnerabilities. Build and push the image to a registry accessible by EAS, and configure EAS to download/mount the model artifact at `/mnt/models/model.joblib`. **Port, health check, and route must match your custom deployment settings.** The snippet above is a training-lab server skeleton and will not become a working service with one click unless image, mounts, permissions, and networking are configured.

### 8.2. Calling the Inference Endpoint

Once EAS reaches `Running`, open service details to retrieve the **endpoint and token**. EAS can expose Internet or VPC access depending on configuration. With custom images, the API path must match the path exposed by your server and EAS routing rules.

```bash
# EAS_INVOCATION_URL: full URL to the configured predict route
# EAS_TOKEN: access token from service details, stored in a secret manager
curl -X POST "$EAS_INVOCATION_URL" \
  -H "Authorization: $EAS_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"features":[0.1,1.2,-0.5,0.3,0,1.7,0.8,-0.9,0.2,1.0,-0.1,0.4]}'
```

Sample response from the **custom server above**:

```json
{"score": 0.317, "label": 0}
```

The score value illustrates **response format only**, not a real prediction from a specific model. For Model Gallery/LLMs, request schemas and inference paths may differ completely (e.g., an OpenAI-compatible API). Always use the exact invocation template shown by EAS for your chosen model/runtime; never apply one payload blindly to every model.

### 8.3. Integrating with Spring Boot

The Java application should treat EAS as an independent HTTP dependency:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Spring Boot API
    participant E as PAI-EAS
    C->>S: POST /score
    S->>S: Validate input + build features
    S->>E: POST predict (token, timeout)
    E-->>S: score + label
    S->>S: Apply business rules
    S-->>C: Business result
```

In Spring Boot, use `RestClient` or `WebClient` appropriate for your framework version, store endpoint/token in secure config, and configure explicit timeouts, connection pooling, bounded retries, and circuit breakers where appropriate. Crucially, **feature ordering** must match all 12 training values and preprocessing steps. Never log tokens, personal data, or sensitive payloads. For internal workloads, prefer VPC endpoints and proper authorization; disable public access unless needed.

## 9. Inference Monitoring and Model Operations

Reaching `Running` in EAS only proves the infrastructure started; a service meets requirements only when responses are accurate, fast enough, and maintain data/model quality over time.

| Metric group | What to observe | Decisions supported |
| --- | --- | --- |
| EAS service | RPS/QPS, concurrency, p50/p95/p99 latency, 4xx/5xx errors, timeouts | Need to scale or fix request/runtime errors? |
| Resources | CPU/GPU utilization, GPU memory, RAM, OOM/restarts, queue | Instance undersized, memory leak, or resource bottleneck? |
| Accuracy | Metrics on ground-truth labels arriving post-inference | Has model quality degraded compared to baseline? |
| Drift | Feature distributions, missing values, score distributions, schema mismatches | Has live input shifted from training data? |
| Cost | DSW/EAS runtime hours, DLC job duration, storage, network | Can instances be stopped, downsized, or optimized? |
| Version | Active model version, serving image digest, rollout timestamp | On failure, can we pinpoint the version and roll back? |

**Distinguish two degradation modes:** rising inference p99 is a serving performance issue; falling prediction quality while p99 looks healthy is a data/model issue. They require different metrics and remediation playbooks. Predictions do not arrive with ground truth: tracking live accuracy requires designing a delayed ground-truth feedback loop (e.g., transaction outcomes arriving days later) joined securely to predictions by ID.

Before adding replicas, locate the bottleneck: CPU/GPU, batch size, model load time, I/O, queues, or downstream dependencies. For large models, warm-up time, GPU memory, and model size affect cold starts and autoscaling. Never estimate capacity by benchmarking a single fixed payload if production traffic varies widely in input length.

### Release, Canary, and Rollback

A typical rollout path is staging → smoke test → latency/load test → controlled release → error/latency/quality monitoring → traffic expansion. Traffic splitting/canary capabilities depend on EAS features and configuration in your region; if unavailable, implement them at the gateway or application layer. Retain old version artifacts and images, and verify the rollback path before releasing. When rolling back, check feature schema and response schema compatibility rather than simply swapping the model file.

## 10. Security, Governance, and Cost Control

### 10.1. Security

- **Least privilege:** separate model authors, approvers, and execution identities; scope RAM roles and OSS/ACR permissions to the task.
- **Data stores:** partition and encrypt OSS, restrict public access, minimize sensitive data, and enforce retention.
- **Network access:** prefer VPC/internal endpoints for backend flows; enforce TLS, secret-store tokens, rotation, and auditing where supported.
- **Supply chain:** pin image digests, scan dependencies, control who can overwrite artifacts; never load `pickle`/`joblib` from untrusted sources.
- **Inference payloads:** validate schemas, payload sizes, timeouts, and rate limits; scrub private data from logs; for LLMs add prompt-injection controls and business output checks.

### 10.2. Cost

Evaluate costs across the **full lifecycle**: DSW exploratory compute, DLC CPU/GPU job hours, continuous EAS serving resources, OSS/NAS storage, bandwidth, logs, and monitoring. Set budget alerts; stop idle DSW instances, avoid leaving test EAS services running overnight, and right-size quotas and instances to the model footprint. Stopping compute does not stop remaining storage charges; audit all associated services before assuming billing has stopped.

| Issue | Practical recommendation |
| --- | --- |
| Idle GPU Notebook | Stop the DSW instance after research sessions; save code/artifacts to durable storage |
| Repeated DLC jobs failing on bad data | Run small smoke tests, validate schemas and OSS permissions before large runs |
| Over-provisioned always-on EAS | Benchmark inference and pick replica count, CPU/GPU, and autoscaling per SLO |
| Storing excessive unnecessary checkpoints | Apply OSS lifecycle rules matching audit needs; keep release models and recovery checkpoints |
| Cannot attribute costs by project | Apply consistent tags across workspaces, jobs, and supported resources |

## 11. Real-World Scenarios and Troubleshooting

**Scenario A — DLC job cannot read OSS:** check region, bucket/prefix, RAM/service-linked role, mount config, and networking. Do not scale up CPU/GPU before fixing data source or permission failures.

**Scenario B — Model performs well in Notebook but poorly on EAS:** compare artifact version, feature order, scaler/encoder, dtypes, missing-value handling, runtime dependencies, and live request samples. Specifically, embed preprocessing inside the pipeline or share the exact versioned feature transformation code.

**Scenario C — EAS is slow despite low CPU:** inspect queues, batching, network, external dependencies, tokenization/preprocessing time, and concurrency caps; GPUs can also bottleneck on memory or memory bandwidth while host CPU looks idle.

**Scenario D — Replacing v1 with model v2:** register v2 separately, evaluate offline and online metrics, approve, update deployment, and log versions. Never overwrite v1 artifacts at the same URI, which breaks rollback and auditability.

**Scenario E — DSW is closed but the bill keeps rising:** check running DLC jobs, active EAS instances, persistent OSS/NAS/log charges, and purchased resource pools. Each component bills independently.

## 12. Integrated Lab and Acceptance Criteria

**Task:** build a proof-of-concept binary classification model and deploy inference for a Spring Boot API on Alibaba Cloud.

1. Activate PAI and create a workspace with scoped RAM permissions; prepare OSS, classify CPU/GPU resources, and estimate costs.
2. Open DSW and run `train.py` to generate `model.joblib` and `metrics.json`; record runtime versions and seed.
3. Re-run equivalent training as a DLC job saving outputs durably; capture job ID, logs, metrics, and verify artifacts in OSS.
4. Register `conversion-classifier` version `v1` in Model Management with model URI and metrics; keep pending review until team criteria pass.
5. Build a custom serving image or pick a supported processor, deploy to EAS staging; verify health check, valid requests, invalid schema inputs, and bad tokens.
6. Call the endpoint from Spring Boot with timeouts and properly managed secrets; measure p95 latency, error rate, and inference service footprint.
7. Simulate a controlled v2 change, document comparison metrics, test promotion and rollback; clean up billable lab resources afterward.

**Minimum deliverables:** documentation stating workspace/region, code and commit, image/runtime, data source, job ID, dataset/model version, artifact URI, metrics, EAS config, sample endpoint calls, latency/errors, permissions, and lab cost. Passing requires every step to be verifiable, consistent schema serving, and a tested rollback plan to the prior version.

### Self-Check Questions

1. Why shouldn't an always-on DSW Notebook serve as a production inference endpoint, and which component fits better?
2. What is the difference between a **DLC training job** and a **Model Management version**?
3. Model v2 has higher offline ROC-AUC but 3x higher p99 inference latency than v1. What data do you need to decide on rollout?
4. A model runs cleanly in DSW but EAS throws `ModuleNotFoundError`. What components will you compare?
5. Why can changing only the feature schema cause a rollback to an older model to fail?
6. What costs can continue accruing after a training job finishes?

## 13. Official References

- [Alibaba Cloud — What is Platform for AI (PAI)?](https://www.alibabacloud.com/help/en/pai/product-overview/what-is-machine-learning-platform-for-ai/): overview of PAI modules.
- [Alibaba Cloud — Get started with PAI](https://www.alibabacloud.com/help/en/pai/product-overview/getting-started-pai): activation, workspaces, and common workflows.
- [Alibaba Cloud — Key concepts](https://www.alibabacloud.com/help/en/pai/product-overview/terms): workspaces, resources, datasets, models, and governance entities.
- [Alibaba Cloud — Create a training job](https://www.alibabacloud.com/help/en/pai/create-a-training-task): DLC configuration, compute resources, data sources, and startup commands.
- [Alibaba Cloud — Register and manage models](https://www.alibabacloud.com/help/en/pai/register-and-manage-models): model registration, versioning, metrics, and EAS deployment.
- [Alibaba Cloud — Version approval and event triggers](https://www.alibabacloud.com/help/en/pai/model-version-approval-status-and-events): version approval states and status-driven events.
- [Alibaba Cloud — EAS quick start](https://www.alibabacloud.com/help/en/pai/product-overview/eas-quick-start): deployment, endpoints, and tokens for inference services.
- [Alibaba Cloud — Billing FAQ for PAI](https://www.alibabacloud.com/help/en/pai/faq-about-billing): billable items and conditions to stop charges.

**Key takeaway:** PAI provides tools to cleanly separate research (DSW/Designer), training execution (DLC), model governance (Model Management), and inference operations (EAS). The value of a cloud ML pipeline lies in **traceable data and artifacts, verified versions, operable endpoints, and quality/cost observability**, not merely finishing a training script.
