# Separating Credentials and Resources by Environment

> **Chapter:** Project Setup
>
> **Scope:** SPRING_AI_EVALUATION_OBSERVABILITY — evaluating relevance, fact checking, RAG/tool calling, and observing metrics, traces, token usage, cost, and latency to identify root causes of quality regressions across prompt, model, and pipeline versions.
> **Illustrative baseline:** Java 21, Spring Boot 4.2.0, Spring AI 2.1.0; configuration syntax references official documentation as of November 27, 2026.

## 1. Objectives and Real-World Scenario

After this lesson, you will be able to:

1. Distinguish **secrets**, regular configuration, test data, and infrastructure resources of a Spring AI application.
2. Design **local/dev, test, staging, and production** environments with isolated access permissions and resources.
3. Use Spring Boot **profiles**, **environment variables**, **externalized configuration**, and **configtree** to supply configuration without embedding API keys in the repository.
4. Provision separate credentials and quotas for the **answer-generation model**, **evaluator model**, embeddings, vector database, tools, and telemetry.
5. Verify that the application fails closed when secrets are missing or resources are misreferenced, while creating a comparable baseline for evaluation runs.

**Scenario:** a team is building a RAG assistant with Spring AI, complete with an answer-generation pipeline and a nightly LLM-as-a-Judge job scoring relevance/fact checking. Developers want to test new prompts and retrievers using internal documents. If laptops, CI, and staging all share **the same provider key, the same PGvector instance, and the same production observability account**, a single data-ingestion command or benchmark run could access real data, mutate the index, burn production budget, and pollute traces.

**Principle:** each environment has its own **identity, permissions, and allowed resources**. Use profiles to select configuration; use **IAM/RBAC, dedicated accounts/secrets, network controls, and resource-level authorization** to enforce isolation. Profiles alone are not enough to protect production.

## 2. What Needs to Be Separated?

| Group | Example in Spring AI | Purpose of Separation |
|---|---|---|
| **Model provider credentials** | API key, project ID, organization, model invocation permissions | Avoid shared quotas/billing and limit blast radius if a key leaks |
| **Data credentials** | JDBC user/password, vector DB token, object storage | Test/staging must not read/write the production corpus |
| **Tool credentials** | CRM, email, payment, ticketing, search API tokens | Tool-calling tests must not trigger unintended real-world actions |
| **Telemetry credentials** | OTLP tokens, trace/metrics backend API keys | Avoid mixing traces or sending sensitive data to the wrong tenant |
| **Model resources** | Provider project, model deployment, endpoint, quota | Measure cost, latency, and errors per environment |
| **RAG data store** | Postgres/PGvector, collection/index, embeddings, document corpus | Prevent index overwrites and data contamination between evaluations |
| **Evaluation dataset** | QA set, ground truth, rubric, judge version | Compare quality on a well-defined, authorized dataset |
| **Result storage** | Database, object store, artifact/trace storage | Separate experiment reports from production logs and real user data |

Consider both **resource identifiers** (project/tenant/namespace/cluster/database/schema/index) and credentials. Two different API keys that both have access to the same production database still fail the isolation requirement.

### Four Frequently Confused Information Types

- **Secrets:** API keys, private keys, passwords, client secrets, session tokens. Never appear in Git, Docker images, test fixtures, logs, or traces.
- **Non-secret configuration:** model names, regions, timeouts, public endpoint hostnames, evaluation thresholds, sampling rates. Can be managed via YAML/ConfigMap, though change control is still needed.
- **Sensitive data:** real prompts, retrieved text, answers, user metadata. These are not "config secrets," yet still require access protection and retention limits.
- **Experiment metadata:** prompt/model/dataset versions, commits, aggregated cost, quantitative metrics. Can be retained longer if free of private data or IDs linkable to individuals.

Do not commit an API key as "Base64-encoded" in Git and treat it as secret management. Base64 is merely a representation encoding and can be decoded directly.

## 3. Environment Matrix and Resource Boundaries

| Criterion | Local / dev | CI / test | Staging / preprod | Production |
|---|---|---|---|---|
| Goal | Development, debugging | Reproducible testing | Release validation close to real conditions | Serving end users |
| Model/provider | Local model or low-quota dev project | Mock/fake; integration uses test account | Dedicated staging project | Dedicated prod project |
| API key | Restricted personal/dev secret | Ephemeral CI secret or no key needed | Staging secret from secrets manager | Least-privilege prod secret |
| Vector DB | Local DB/container | Ephemeral DB/test schema | Staging cluster/DB/index | Prod cluster/DB/index |
| Data | Synthetic or anonymized | Labeled fixtures | Synthetic / approved data | Real data under business authorization |
| Tools | Sandbox or mock | Fake/stub | Sandbox endpoints, controlled write permissions | Only approved tools |
| Observability | Local collector/backend | Disabled export or isolated test tenant | Staging tenant | Prod tenant with dedicated retention |
| Evaluation | Exploration, error analysis | Deterministic assertions | Controlled regression/canary | Approved/permitted sample monitoring |
| Quota/cost | Low, fast alerts | Per-job limits | Staging budget | Dedicated budget with alerts/escalation |

**Staging must not default to cloning all of production.** When realistic evaluation is needed, select an approved subset of data, mask/pseudonymize it, and verify security requirements. A database copy with a few display columns wiped can still contain sensitive data in metadata, embeddings, backups, or logs.

### Reference Architecture

~~~mermaid
flowchart TB
  subgraph D["DEV / CI"]
    DK["Dev/test credentials"]
    DV["Isolated Vector DB / fixtures"]
    DJ["Judge sandbox"]
    DT["Dev/test telemetry"]
  end
  subgraph S["STAGING"]
    SK["Staging credentials"]
    SV["Staging vector index"]
    SJ["Staging evaluation dataset"]
    ST["Staging telemetry"]
  end
  subgraph P["PRODUCTION"]
    PK["Prod credentials"]
    PV["Production corpus / vector DB"]
    PT["Production telemetry"]
    PJ["Prod inference endpoint"]
  end
  DK --> DV
  DK --> DJ
  DV --> DT
  SK --> SV
  SV --> SJ
  SJ --> ST
  PK --> PJ
  PJ --> PV
  PV --> PT
~~~

The diagram illustrates the goal of **zero cross-environment access paths**. Actual boundaries must be enforced via identity permissions, firewall/network policies, endpoints, namespaces, and resource grants—not merely by using different names.

## 4. Credential Design Principles

### 4.1. One Dedicated Identity and Secret per Environment

Suppose a team uses the same provider for generator and judge:

| Workload | Intended Credential | Permissions |
|---|---|---|
| Dev generator | `ai-dev-generator` | Dev model/project only, low quota |
| Staging generator | `ai-staging-generator` | Staging model/project only |
| Staging evaluation worker | `ai-staging-judge` | Staging judge model/dataset only, no prod write tools |
| Production generator | `ai-prod-generator` | Prod model/project only, required tools |
| Production evaluation worker (if any) | `ai-prod-judge` | Approved sample data only, read-only; separate cost |

These are **illustrative identity names**, not real provider secret names. If a provider does not support per-role keys, use **separate accounts/projects, a gateway enforcing permissions and quotas**, or run generator and judge in two workloads with distinct identities.

**Specific Spring AI warning:** Two `ChatClient` beans sharing one **auto-configured `OpenAiChatModel`** with different `defaultOptions.model` values can select **two model IDs**, yet still share **the same connection and API key** from the default `ChatModel`. To get genuinely independent API keys, you must:

1. Split into a **generator API** and an **evaluation worker** in two processes/deployments, each receiving its own credentials; or
2. Define **two explicit ChatModel/connection beans** via manual configuration and bind each `ChatClient` to its bean (verify API versions and observability); or
3. Use a gateway/provider project with controlled routing and access policies.

In this lesson, infrastructure examples prefer **two deployments of the same artifact** because it simplifies auditing boundaries, rotating secrets/restarting, and attributing cost. Both services can share a codebase without **sharing secrets**.

### 4.2. Credentials Are Not the Only Resource Selector

Providers may use:

- **project/organization ID** to route billing and quotas;
- **base URL** to select region/gateway/endpoint;
- **model/deployment ID** to select model type;
- **API key** or workload identity for authentication.

With Spring AI 2.1's OpenAI starter, available properties include **spring.ai.openai.api-key**, **spring.ai.openai.base-url**, **spring.ai.openai.organization-id**, and **spring.ai.openai.project-id**. Two specialized overrides—**spring.ai.openai.chat.api-key** and **spring.ai.openai.embedding.api-key**—can override the shared key for chat/embedding. They **do not automatically create separate generator/judge accounts** when both are chat models; that case requires the two-workload or two-bean design above.

**Do not** grant resource access based on an `APP_ENV=prod` string arbitrarily passed by a caller. The target system must verify identity permissions and policies outside the application.

### 4.3. Distinguishing "Secrets" from "Version Parameters"

Never record credentials in experiment artifacts, but do record **safe references** and resource versions. For instance, a benchmark result can record:

~~~yaml
run_id: "staging-rag-20261127-01"
environment: "staging"
provider_project_alias: "ai-staging"
generator_model: "provider-generator-model"
judge_model: "provider-judge-model"
dataset_revision: "rag-fixtures-v4"
index_revision: "staging-index-v9"
prompt_revision: "prompt-v12"
pipeline_revision: "pipeline-v5"
credential_version_ref: "secret-version-42" # ID/version only, NO secret value
~~~

Do not log the entire `Environment`, request headers, datasource URLs containing credentials, or a `Map<String,String>` holding tokens.

## 5. Spring Boot Externalized Configuration and Profiles

Spring Boot resolves properties in precedence order across multiple **PropertySources** (files, environment variables, system properties, command-line arguments, config imports, etc.). A **profile** selects a configuration set, while higher-precedence sources can override values. This is convenient, but creates risk when overrides go unchecked.

Recommended configuration layout example:

~~~text
src/main/resources/
  application.yml            # shared defaults, no secrets
  application-dev.yml        # dev-only endpoints, low quota
  application-test.yml       # offline test / fixtures
  application-staging.yml    # staging resources, secret volume
  application-prod.yml       # production resources, secret volume
~~~

These files are an **illustrative lesson structure**, not instructions to create extra files in the current repository. In real projects, you can use multi-document YAML with `spring.config.activate.on-profile`, but **never declare `spring.profiles.active` inside a profile-specific document**.

### 5.1. application.yml — Safe Defaults

~~~yaml
spring:
  application:
    name: spring-ai-quality-lab
  profiles:
    default: none
  ai:
    chat:
      client:
        observations:
          log-prompt: false
          log-completion: false
      observations:
        log-prompt: false
        log-completion: false

management:
  endpoints:
    web:
      exposure:
        include: "health,info"

app:
  evaluation:
    enabled: false            # CUSTOM PROPERTY: code must enforce it
~~~

Explanation:

- **Do not** store `spring.ai.openai.api-key` or `spring.datasource.password` in the shared file.
- **spring.profiles.default: none** changes the default profile name when no active profile is set, but **does not refuse startup on its own**. The project should validate active profiles during startup/CI and ensure the app cannot touch resources if config is missing.
- The two `log-prompt: false`, `log-completion: false` flags apply to **ChatClient** and **ChatModel observations**. By default Spring AI does not emit full prompts/completions; keep them off outside controlled lab environments.
- **app.evaluation.enabled** is an application property, **not a built-in Spring AI feature flag**. Without code gating the evaluation job, this value does nothing by itself.
- Actuator exposes only **health,info** in shared defaults; metrics/prometheus endpoints, if needed, are enabled per environment with network access controls.

### 5.2. application-dev.yml — Development Resources

~~~yaml
spring:
  ai:
    openai:
      api-key: ${DEV_AI_API_KEY}
      project-id: ${DEV_AI_PROJECT_ID}
      chat:
        model: ${DEV_GENERATOR_MODEL}
  datasource:
    url: ${DEV_PGVECTOR_JDBC_URL}
    username: ${DEV_PGVECTOR_USERNAME}
    password: ${DEV_PGVECTOR_PASSWORD}

management:
  endpoints:
    web:
      exposure:
        include: "health,info,metrics,prometheus"
  tracing:
    sampling:
      probability: 1.0       # Use only with low lab traffic
  opentelemetry:
    tracing:
      export:
        otlp:
          endpoint: ${DEV_OTLP_TRACES_ENDPOINT:http://localhost:4318/v1/traces}

app:
  isolation:
    environment: dev
    vector-resource-id: ${DEV_VECTOR_RESOURCE_ID}
    dataset-id: ${DEV_DATASET_ID:synthetic-qa-v1}
  evaluation:
    enabled: true
    mode: local
~~~

Here, **DEV_* are environment variable names** supplied by the actual process, not standard Spring AI variable names. Only `spring.ai.openai.api-key`, `spring.datasource.*`, and the OTLP endpoint are framework-handled properties.

**`app.isolation.*` and `app.evaluation.*` are custom properties.** Code must read them to select the right index, dataset, and job execution conditions. Adding YAML lines alone does not create isolation.

Never write fallbacks like `${DEV_AI_API_KEY:prod-key}`. If a key is missing, the system must fail due to incomplete configuration. The `localhost:4318` endpoint is purely a dev default; if no collector is running, no traces will be exported.

### 5.3. application-test.yml — Running Tests Without Calling Real Providers

~~~yaml
spring:
  ai:
    model:
      chat: none
      embedding: none

app:
  isolation:
    environment: test
    vector-resource-id: isolated-fixture
    dataset-id: qa-offline-fixture-v1
  evaluation:
    enabled: false
    mode: fixture
~~~

This is the **offline test** profile. Setting `spring.ai.model.chat: none` and `spring.ai.model.embedding: none` disables auto-configuration of the corresponding model providers per Spring AI docs; **if production beans require injecting ChatModel/ChatClient**, tests still need fakes, mocks, or test configuration. Disabling model auto-configuration does not satisfy dependency injection by itself.

Integration tests that **actually call a provider** should run in a separate group using **test credentials**, with approved quotas/time/cost, rather than running alongside unit tests on every commit.

### 5.4. application-staging.yml — Using a Secret Volume

~~~yaml
spring:
  config:
    import: "configtree:/run/secrets/ai/"
  ai:
    openai:
      project-id: ${STAGING_AI_PROJECT_ID}
      chat:
        model: ${STAGING_GENERATOR_MODEL}
  datasource:
    url: ${STAGING_PGVECTOR_JDBC_URL}
    username: ${STAGING_PGVECTOR_USERNAME}
    # spring.datasource.password loaded from configtree

management:
  opentelemetry:
    tracing:
      export:
        otlp:
          endpoint: ${STAGING_OTLP_TRACES_ENDPOINT}
  tracing:
    sampling:
      probability: 0.25

app:
  isolation:
    environment: staging
    vector-resource-id: ${STAGING_VECTOR_RESOURCE_ID}
    dataset-id: ${STAGING_EVAL_DATASET_ID}
  evaluation:
    enabled: true
    mode: scheduled
~~~

`configtree:/run/secrets/ai/` is a **mandatory path**: when running with the staging profile and the import directory does not exist, Spring Boot throws an error instead of ignoring it. Provision the volume before startup. Do not add an `optional:` prefix to a required secret where you want **fail-early** behavior.

Assume the mounted files are:

~~~text
/run/secrets/ai/
  spring.ai.openai.api-key       # contains staging key
  spring.datasource.password    # contains staging password
~~~

Spring Boot reads files in a **config tree** as properties named after the filenames; dotted filenames are supported. These two files inside the secret volume **do not belong in Git or the container image**. Kubernetes Secrets themselves also require RBAC, encryption at rest when configured, access control, and operational permission boundaries.

### 5.5. application-prod.yml — Isolated Production

~~~yaml
spring:
  config:
    import: "configtree:/run/secrets/ai/"
  ai:
    openai:
      project-id: ${PROD_AI_PROJECT_ID}
      chat:
        model: ${PROD_GENERATOR_MODEL}
  datasource:
    url: ${PROD_PGVECTOR_JDBC_URL}
    username: ${PROD_PGVECTOR_USERNAME}

management:
  endpoints:
    web:
      exposure:
        include: "health,info"
  tracing:
    sampling:
      probability: 0.05
  opentelemetry:
    tracing:
      export:
        otlp:
          endpoint: ${PROD_OTLP_TRACES_ENDPOINT}

app:
  isolation:
    environment: prod
    vector-resource-id: ${PROD_VECTOR_RESOURCE_ID}
    dataset-id: disabled-for-runtime
  evaluation:
    enabled: false
    mode: disabled
~~~

In production, metrics/prometheus can be collected through a dedicated mechanism restricted to monitoring access; this example keeps exposure minimal to avoid widening the attack surface. **Sampling 0.05** is an illustrative value and should be tuned to traffic, incident-investigation needs, and storage budgets. You also need suitable sampling for errors or high latency if you want to observe rare events.

**Do not** set `spring.profiles.active: prod` inside `application-prod.yml`; the deployment layer selects the profile via `SPRING_PROFILES_ACTIVE` or startup flags. The property `app.evaluation.enabled: false` only prevents the job if application code actually checks that flag.

## 6. Activating Profiles Properly and Controlling Precedence

Spring Boot example:

~~~bash
# Illustrative command; DEV_* variables must be provided separately
SPRING_PROFILES_ACTIVE=dev ./mvnw spring-boot:run

# Or using explicit argument
java -jar ai-quality-lab.jar --spring.profiles.active=staging
~~~

On Windows PowerShell:

~~~powershell
$env:SPRING_PROFILES_ACTIVE = "dev"
# DEV_* secrets and endpoints must be provided via the process environment
.\mvnw.cmd spring-boot:run
~~~

For **a single environment profile**, prefer `dev`, `test`, `staging`, or `prod` and ensure **only one** profile from this group is active. If the app needs another technical profile (e.g., `cloud`, `observability`), do not treat it as a second primary environment.

Higher-precedence sources can **override** the same key from a profile file, such as:

~~~text
SPRING_AI_OPENAI_API_KEY
SPRING_DATASOURCE_URL
SPRING_PROFILES_ACTIVE
SPRING_CONFIG_IMPORT
~~~

Do not leave uncontrolled variables in CI runners or shared charts as production defaults. Lock down **configuration policy** in the deployment environment: who is allowed to change profiles, secret refs, config imports, and resource endpoints.

### Does Spring Boot Automatically Read a ".env" File?

**Spring Boot has no built-in mechanism to automatically search for and load arbitrary `.env` files** just because one sits next to the source. Docker Compose, IDE run configurations, or shell helpers may load variables from a file before starting the JVM. If using `.env` locally:

- add files containing real values to ignore rules and restrict permissions on the machine;
- only commit `.env.example` with **variable names/dummy values**, never credentials;
- understand **which tool** loads `.env`, avoiding confusion between Compose interpolation and the process environment.

Once using Kubernetes Secret volumes or a secrets manager in staging/prod, **avoid keeping secret copies** inside YAML files in images or release artifacts.

## 7. Supplying Secrets via Kubernetes Without Embedding in Images

Partial **container/pod spec** example for a staging deployment (excerpt; must be placed inside a valid Deployment manifest with selector and metadata):

~~~yaml
spec:
  serviceAccountName: ai-generator-staging
  containers:
    - name: ai-generator
      image: registry.example/ai-quality-lab:1.0.0
      env:
        - name: SPRING_PROFILES_ACTIVE
          value: "staging"
        - name: STAGING_AI_PROJECT_ID
          valueFrom:
            configMapKeyRef:
              name: ai-staging-settings
              key: provider-project-id
        - name: STAGING_PGVECTOR_JDBC_URL
          valueFrom:
            configMapKeyRef:
              name: ai-staging-settings
              key: pgvector-jdbc-url
        - name: STAGING_PGVECTOR_USERNAME
          valueFrom:
            configMapKeyRef:
              name: ai-staging-settings
              key: pgvector-username
        - name: STAGING_GENERATOR_MODEL
          valueFrom:
            configMapKeyRef:
              name: ai-staging-settings
              key: generator-model
        - name: STAGING_OTLP_TRACES_ENDPOINT
          valueFrom:
            configMapKeyRef:
              name: ai-staging-settings
              key: traces-endpoint
        - name: STAGING_VECTOR_RESOURCE_ID
          value: "staging-rag-index"
        - name: STAGING_EVAL_DATASET_ID
          value: "synthetic-qa-v4"
      volumeMounts:
        - name: ai-secrets
          mountPath: /run/secrets/ai
          readOnly: true
  volumes:
    - name: ai-secrets
      secret:
        secretName: ai-staging-generator-credentials
        items:
          - key: openai-api-key
            path: spring.ai.openai.api-key
          - key: pgvector-password
            path: spring.datasource.password
~~~

Conditions for this example to run:

1. ConfigMap `ai-staging-settings` and Secret `ai-staging-generator-credentials` already exist **in the staging namespace**.
2. The Secret holds **two keys**, `openai-api-key` and `pgvector-password`, provisioned by a secrets manager/operator or proper governance workflow.
3. Identity `ai-generator-staging` is only permitted to access services and resources needed in staging, with no grants to production secrets or data.
4. The container image and startup command are valid, and the database, provider, and OTLP backend are actually reachable.

**Never demonstrate secret values or `kubectl create secret --from-literal=...` with real values** in shared docs: values can leak into shell history, process lists, or log pipelines. Provision from a secrets management system with access controls and auditing.

### Service Account and Security Boundary

Kubernetes **namespaces** are convenient for organization, but a differently named namespace **does not automatically block** network access. Combine **RBAC**, **NetworkPolicy/egress controls**, workload identity, IAM on the secrets manager, database grants, TLS, and provider/telemetry permissions.

Kubernetes Secrets are stored in Base64 representation in some manifests/APIs; this is **not content encryption**. Protect cluster storage, audit logs, `get/list/watch` secret permissions, backups, and snapshots.

## 8. Generator, Judge, and Embedding: Separating Identity by Role

For evaluation, there are **two separation axes**:

1. **By environment:** dev/staging/prod do not share sensitive identities or resources.
2. **By role:** generator, evaluator/judge, embeddings, and tools may need different permissions and budgets **within the same environment**.

Suppose a team runs two workloads in staging:

~~~text
Deployment: ai-generator-staging
  SPRING_PROFILES_ACTIVE=staging
  SecretRef=ai-staging-generator-credentials
  Rights=read staging corpus; call generator model; invoke sandbox tools

CronJob: ai-evaluator-staging
  SPRING_PROFILES_ACTIVE=staging
  SecretRef=ai-staging-judge-credentials
  Rights=read approved staging evaluation dataset; call judge model
  Deny=production vector DB; mutating production tools
~~~

Using the **same artifact** is possible if the code is role-aware and enables the right job/beans via configuration. However, two separate processes make it easier to isolate identities, permissions, and accounting than running generator and judge in one process with two keys.

If using the same OpenAI provider but needing separate keys for chat and embedding, Spring AI supports:

~~~yaml
spring:
  ai:
    openai:
      chat:
        api-key: ${STAGING_CHAT_API_KEY}
      embedding:
        api-key: ${STAGING_EMBEDDING_API_KEY}
~~~

This snippet is for **separating chat from embedding**. Do not assume it separates **generator chat** from **judge chat**: both remain chat calls if they share the auto-configured model.

In production, avoid giving the evaluator tool tokens authorized to send real emails, modify orders, or write data; test cases for mutating tool calling should use **stubs/sandboxes**. If evaluating tool behavior in production is necessary, enforce an explicit allow policy, resource limits, idempotency, and full event observability.

## 9. Separating Vector Database, Corpus, and Evaluation Dataset

A RAG pipeline has at least two data resources: the **corpus/index used to answer** and the **dataset/ground truth used to evaluate**. Track versions for both.

| Resource | Dev / test | Staging | Production |
|---|---|---|---|
| PostgreSQL/PGvector | Docker container/ephemeral DB | Staging cluster or DB | Prod cluster or DB |
| DB principal | `rag_dev`, `rag_test` | `rag_staging` | `rag_prod` |
| Index/table/vector namespace | `rag_dev_*` | `rag_staging_*` | `rag_prod_*` |
| Corpus | Synthetic, anonymized docs | Approved snapshot | Authorized real corpus |
| Embedding model | May be smaller for fast iteration | Same as prod when comparing | Model locked for the index |
| Ground-truth dataset | Small fixtures | Versioned regression set | Permitted monitoring set |

With Spring Boot, `spring.datasource.url`, `username`, and `password` specify the **database connection**; the index/table/collection name and retrieval policy also depend on the VectorStore adapter in use. The `app.isolation.vector-resource-id` field is only custom metadata/config and must be mapped into real vector store settings or queries. Adding a custom-named property **creates no security enforcement by itself**.

### Three Isolation Levels

- **Best for high-risk workloads:** separate database/cluster/account and separate network/credentials.
- **Potentially sufficient for low-risk labs:** same server, but separate database/schema, user permissions, and index, verified with cross-access denial tests.
- **Different names in the same schema under the same admin privileges:** should not be treated as reliable isolation.

Tests must never run **schema initialization, re-indexing, or cleanup** with credentials capable of touching the production database. Use migration tools and verify the target DB before running any data-mutating operations.

### Saving Exact Context for Fact Checking

An evaluation run must preserve:

~~~yaml
case_id: "faq-042"
environment: "staging"
question: "What is the monthly report submission deadline?"
retrieved_document_ids:
  - "policy-monthly-v3-chunk-07"
corpus_revision: "policy-v3"
index_revision: "staging-pgvector-v9"
generator_model: "generator-model-revision"
judge_model: "judge-model-revision"
rubric_revision: "fact-check-v2"
~~~

This metadata example contains no full prompts or document text. If you store **retrieved context** for reproducibility, use a store with proper access controls, encryption, and retention; do not ship sensitive context to public tracing backends.

**The judge must evaluate against the exact evidence provided to the generator.** Never let the evaluator query a different environment/vector index and declare an answer ungrounded or grounded based on mismatched sources.

## 10. Isolating Observability, Cost, and Tokens

Parameters to separate per environment:

- **OTLP collector/backend/tenant** so dev/staging/prod traces never mix.
- **Service identity and bounded-cardinality labels**: `environment`, `service`, `role`, `model` (when the model set is finite), `pipeline_version` (bounded versions).
- **Sampling, retention, and log/trace viewing permissions**; production typically uses different collection rates than a lab.
- **Provider project/billing/quota** and **cost attribution** across generator, evaluator, and embeddings.

With Spring Boot 4.2, you can configure a dedicated OTLP HTTP endpoint:

~~~yaml
management:
  opentelemetry:
    tracing:
      export:
        otlp:
          endpoint: ${OTLP_TRACES_ENDPOINT}
~~~

`OTLP_TRACES_ENDPOINT` in the example is the **full traces ingestion URL**, typically ending in `/v1/traces` for OTLP/HTTP. You can also use the shared setting `management.opentelemetry.otlp.endpoint` (collector root): Spring Boot 4.2 appends `/v1/traces` automatically when using the common HTTP fallback, but **does not append the path again** when the trace-specific endpoint is set. Do not mix the two URL styles and end up posting to `/v1/traces/v1/traces`.

If the collector requires a bearer token or API key, supply the OTLP token via a secrets manager or volume, never commit URLs containing `user:password@host`, and never log authorization headers. Having an exporter and endpoint configured **does not guarantee the backend is receiving data**: check service health, permissions, TLS, sampling, and actual spans.

### Spring AI Metrics and Traces

Spring AI provides observability for `ChatClient`, `ChatModel`, embeddings, tools, and VectorStore. Representative signals:

| Signal | Meaning | Notes |
|---|---|---|
| `spring.ai.chat.client` | Time traversing ChatClient/advisors | Only emitted when the client is actually invoked |
| `gen_ai.client.operation` | Provider/model invocation | Name may be normalized when exported to Prometheus |
| `gen_ai.client.token.usage` | Input/output tokens | Depends on usage returned by the model/provider |
| `spring.ai.tool` | Tool execution | Absent if the pipeline invokes no tools |
| `db.vector.client.operation` | Vector operation | Absent if the request performs no vector retrieval |

Metrics should be **aggregated numerical data**. Do not attach API keys, questions, document text, user IDs, order IDs, or full request IDs to **metric labels**. Detailed attributes allowed on traces must also have access control and retention limits.

### Measuring Cost by Generator and Judge

Do not treat an evaluation job's cost as the cost of serving a single user request. Example:

| Workload | Model Calls/Sample | Data to Measure | Where to Attribute Budget |
|---|---:|---|---|
| Generator | Usually 1, may rise with tools/retries | tokens, latency, errors, model ID | Environment's generator project |
| Relevance judge | Usually 1 | verdict, usage, latency | Judge project |
| Fact-check judge | Usually 1 | verdict, usage, latency | Judge project |
| Embedding/retrieval | Depends on workflow | embedding tokens, vector query time | Corresponding project/index |

Cost calculation requires **unit pricing per model and timestamp**, plus caching/retries/token-type details if reported by the provider. The Spring AI BOM does not contain model pricing tables.

Enforce quotas and alerts by **environment + role**—for example, capping sample count, token budget, and retries on a staging evaluation job. When a job enters a bad loop, separate quotas reduce the risk of impacting production.

## 11. Configuration Checks to Fail Closed

**Fail closed** means that when a secret is missing, a profile is wrong, or a resource is misconfigured, the system **refuses to run the risky path** instead of silently falling back to another credential or endpoint.

### Startup Checks to Perform

1. Exactly one primary environment profile is active and the workload role is specified.
2. No required secret value is empty, an unresolved placeholder, or a dummy token.
3. Resource IDs/endpoints belong to the matching environment; **IAM/network policies** actually block cross-environment access.
4. When running evaluation, the dataset and result store belong to the permitted environment.
5. State-changing tools are disabled or switched to sandboxes outside production.
6. Full prompt/response logging is off in production.
7. Quotas and sampling/retention settings comply with the environment's policy.

Example **guard logic** using an application-defined property:

~~~java
package com.example.qualitylab;

import java.util.Arrays;
import java.util.List;

import org.springframework.core.env.Environment;
import org.springframework.stereotype.Component;

@Component
public class EnvironmentIsolationGuard {

    public EnvironmentIsolationGuard(Environment environment) {
        List<String> activeProfiles = Arrays.asList(environment.getActiveProfiles());
        List<String> valid = List.of("dev", "test", "staging", "prod");

        long count = activeProfiles.stream().filter(valid::contains).count();
        if (count != 1) {
            throw new IllegalStateException(
                "Exactly one profile must be active: dev/test/staging/prod");
        }

        String selected = activeProfiles.stream().filter(valid::contains)
                .findFirst().orElseThrow();
        String declared = environment.getRequiredProperty("app.isolation.environment");
        if (!selected.equals(declared)) {
            throw new IllegalStateException(
                "Active profile and app.isolation.environment do not match");
        }
    }
}
~~~

This is an **application-level consistency check**; it does not prove a hostname or database belongs to the intended environment. Cross-access prevention must also be verified with **actual credential denial tests**, network policies, and database grants; never replace infrastructure security with env string matching.

### Mandatory Negative Tests

| Test Case | Expected Outcome |
|---|---|
 Missing `SPRING_PROFILES_ACTIVE` | Startup/guard blocks entering normal execution |
 Both `dev,prod` active at once | Guard reports invalid configuration |
 Missing staging/prod secret volume | App fails to start with mandatory configtree |
 Secret volume exists but key is empty/invalid | Startup validation or health/connection check detects it; never silently falls back to prod |
 Staging uses credentials to reach prod PGvector | IAM/network/DB rejects connection; test confirms |
 Tests run with chat model disabled | Offline tests use fakes/mocks with zero network calls |
 Evaluation worker attempts production tool write | Rejected due to lack of authorization |
 Staging OTLP points to prod tenant | Isolated policy/credentials reject it, raising a config alert |

Note: `spring.config.import: configtree:` only ensures the **mount path exists**. It does not verify that every **key file** is valid; add explicit validation or connection tests. A missing `OPENAI_API_KEY` might not fail startup if no bean reads the property until request time; verify exact startup behavior.

## 12. Secret Management and Rotation

A production-ready secret lifecycle includes:

1. **Provisioning:** a least-privilege identity creates/issues a secret version into the right environment.
2. **Distribution:** workloads receive read access individually via a secrets manager/CSI volume/mounted secret; avoid baking into images or Git.
3. **Usage:** processes read only the secrets they need; never forward them to unrelated tools, judges, or trace exporters.
4. **Monitoring:** audit provisioning/changes/reads, 401/403 errors, rate limits, spend, and anomalies.
5. **Rotation:** issue a new key, supply it to workloads, roll out/reload as supported by the app, verify connectivity, then revoke the old key.
6. **Revocation:** upon offboarding or key exposure, immediately disable affected credentials, inspect logs/billing, and replace related resources if needed.

### Recommended Rotation Workflow

~~~mermaid
flowchart LR
    A["Create new secret version"] --> B["Update secrets manager"]
    B --> C["Rollout/reload workloads"]
    C --> D["Smoke test + 401/403 metrics"]
    D --> E{"All healthy?"}
    E -->|Yes| F["Revoke old secret"]
    E -->|No| G["Rollback to allowed version"]
    G --> C
~~~

**Operational detail:** a Spring Boot app may read secrets at startup and **does not automatically refresh beans/provider clients** when a mounted file's contents change. Without a verified refresh mechanism, perform a rolling restart. Never revoke the old key before all instances using the new key are ready, unless responding to an active leak requiring emergency revocation.

If a key is suspected of leaking into Git, **deleting it in a new commit is not enough**: revoke/rotate the key, scrub repository history, and check for unauthorized usage.

## 13. Evaluating RAG/Tool Calling in a Sandbox

Environment-based resource isolation also determines the **trustworthiness of evaluation results**:

- Relevance or fact-checking can be wrong if the judge accesses a **different corpus/index** than the generator.
- Tool-calling tests can "pass" against mocks yet fail due to differing contracts or rate limits in staging/prod; authorized integration tests are needed.
- A labeled dataset derived from production may contain PII. Obtain usage approval, enforce retention limits, and mask data before moving it to staging.
- Evaluation traces containing questions, contexts, or answers can violate environment isolation even if model keys are separated.

**Test scenario:** the question "Has order ABC been delivered?" in staging must invoke the **order-status sandbox** with a synthetic ID; the outcome is checked with deterministic assertions (tool name and arguments) plus a judge scoring the answer. Never grant the evaluation service permission to modify real orders or send customer notifications.

Example report:

~~~json
{
  "experiment_id": "rag-staging-20261127",
  "environment": "staging",
  "generator_version": "model-gen-v1",
  "judge_version": "model-judge-v1",
  "dataset_revision": "synthetic-orders-v3",
  "retrieval_index_revision": "staging-index-v9",
  "tool_fixture_revision": "sandbox-tool-v2",
  "metrics": {
    "answer_relevance_pass_rate": 0.91,
    "fact_check_pass_rate": 0.88,
    "tool_argument_success_rate": 0.96
  }
}
~~~

The numbers in the JSON are **illustrative examples**, not empirical benchmark results. Real experiments must record total sample counts, evaluation errors, confidence/stability, and calculation methodology; pass rates are meaningless if the sample size is too small or the judge is uncalibrated.

## 14. Runbook for Misconfigured Environments

### Incident A — Staging Accidentally Connects to Production Vector Database

**Symptoms:** database audit logs record the staging service principal, the index is updated, and retrieval quality shifts abruptly after a test job.

**Resolution:**

1. Stop the offending job and disable the over-privileged credential or access path.
2. Verify the **connection identity and target database** at the infrastructure layer; avoid printing passwords/tokens to logs.
3. Compare index version, document counts, migrations, and audit trails before/after.
4. Restore data if overwritten, then add IAM/network rules and negative integration tests.
5. Mark affected evaluation results as **invalid** if the corpus changed.

### Incident B — Prod Traces Exported to Staging Tenant

**Symptoms:** production request IDs appear on the staging dashboard; evaluation data or prompt metadata lands in the wrong tenant.

**Resolution:** isolate the exporter, fix the OTLP endpoint/credentials, review access permissions and data retention/deletion per policy, then verify the new route with a test trace containing **no real user data**.

### Incident C — Judge Shares Credentials and Quotas with Generator

**Symptoms:** batch evaluation triggers 429 spikes on the production generator, costs share a billing project, and users experience high latency.

**Resolution:** move the judge to its own workload/project/credentials, enforce concurrency and token budgets, schedule batch runs appropriately, and add metrics tagged by `role` and environment to detect recurrence.

### Incident D — Tests Fall Back to Production Key

**Symptoms:** CI still calls real models even though the test profile is active.

**Resolution:** locate fallback settings, custom beans/provider clients, and global secret injection in CI; remove fallbacks, disable models in favor of test fakes, and revoke any credentials used out of policy.

## 15. Hands-On Lab and Completion Criteria

### Exercise 1 — Design a Permissions Matrix

Create a table for **dev, test, staging, prod** covering: provider project, generator key ref, judge key ref, vector DB/schema, dataset, tool endpoints, OTLP tenant, and quota. Mark boundaries **requiring network/IAM enforcement**, rather than relying solely on resource names.

**Expected output:** no non-production workload has production write access, and each environment has isolated telemetry and cost attribution.

### Exercise 2 — Run Locally Without Production Secrets

1. Use **application-dev.yml** and provide `DEV_*` variables via a local secrets store or IDE environment.
2. Verify `SPRING_PROFILES_ACTIVE=dev`, the dev database, and the dev provider project.
3. Use a synthetic dataset and run a sample question; verify requests, token usage, and traces on the dev collector if enabled.
4. Remove/change one secret to verify failure behavior; never configure a fallback to production.

**Expected output:** operations never touch production resources; secrets never leak in logs; config values are verified via safe metadata.

### Exercise 3 — Run Offline Tests and a Budgeted Judge Job

1. Run the **test** profile with chat/embedding auto-configuration disabled and fake models where code requires model injection.
2. Configure a **separate** integration job using test/staging judge keys.
3. Set sample caps, token budgets, concurrency, timeouts, and retries for the job.
4. Verify evaluation requests use the **exact retrieved context** from the same run.
5. Save a manifest containing environment, model, judge, dataset/index/prompt revisions, and telemetry tenant.

**Expected output:** unit tests make zero real provider calls; the integration job only touches authorized resources and reports costs separately.

### Exercise 4 — Environment Protection Negative Tests

Test in an authorized environment using a test identity that lacks production permissions:

| Check | Passing Result |
|---|---|
 Start with two environment profiles | App fails with error |
 Start staging without mandatory configtree mount | App fails with error |
 Access prod vector DB with staging identity | Access denied |
 Hit prod tool endpoint with staging judge | Access denied |
 Send staging traces to prod collector tenant | Access denied |
 Rotate judge key in staging | Prod generator unaffected |

### Self-Check Questions

1. Why is **spring.profiles.active=staging** not a security mechanism?
2. What is the difference between a secret value, a secret version reference, and a non-secret provider project ID?
3. Why do two `ChatClient` beans with two model IDs not necessarily have two API keys?
4. What problem does **configtree** solve? Does it validate that secret keys are complete and properly scoped?
5. If an evaluation job shares production PGvector, what are the risks to factuality and reproducibility?
6. Why should OTLP tenant, sampling, and retention be separated per environment?
7. When a key leaks or needs rotation, why is workload rollout/reload a distinct step?
8. What conditions allow running evaluations against a copy of real data in staging?

**Reference hints:** (1) profiles select config, whereas permissions are enforced by IAM/network/database/provider controls; (2) secret values must be protected, version refs can be logged for audit, and project IDs are resource selectors; (3) they may share one auto-configured ChatModel; (4) imports secrets from mounted files, still requiring validation and separate access control; (5) may touch real data, mutate the index, and taint benchmarks; (6) avoids leaking/mixing traces, costs, and retention policies; (7) clients usually read secrets at initialization; (8) formal approval, restricted access, masking, retention limits, and proper data governance.

## 16. Handoff Checklist

- [ ] Classified **secrets, non-secret config, sensitive data, and metadata**.
- [ ] Each environment has its own identity and permissions; non-prod has zero prod permissions.
- [ ] Keys/provider projects, vector DBs/indexes, tool endpoints, evaluation datasets, and OTLP tenants are separated.
- [ ] Generator/judge have independent budgets and permissions where required; model ID is not confused with API key.
- [ ] Zero API keys/passwords in Git, images, build logs, traces, or dataset artifacts.
- [ ] Spring profiles only select configuration; **IAM/RBAC/network policies/database grants** enforce boundaries.
- [ ] Staging/prod use managed secret injection; missing required secrets never fall back to prod.
- [ ] CI unit tests use fakes/mocks; integration tests have dedicated quotas and test credentials.
- [ ] Prompt/completion logging is disabled per policy; metric labels contain no PII or raw content.
- [ ] Startup validation, smoke/negative tests, and cross-access denial checks are in place.
- [ ] Secret rotation/revocation, audit, and incident response procedures exist.
- [ ] Each evaluation run records model/prompt/index/dataset/rubric versions and safe resource versions for reproducibility.

## Official References

1. [Spring Boot 4.2 — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): property sources, environment variables, config imports, and `configtree:` from mounted volumes.
2. [Spring Boot 4.2 — Profiles](https://docs.spring.io/spring-boot/reference/features/profiles.html): profile-specific files, `spring.profiles.active`, and restrictions on profile-specific documents.
3. [Spring AI 2.1 — OpenAI Chat](https://docs.spring.io/spring-ai/reference/api/chat/openai-chat.html): `spring.ai.openai.api-key`, project ID, chat overrides, auto-configuration, and connection details.
4. [Spring AI 2.1 — OpenAI Embeddings](https://docs.spring.io/spring-ai/reference/api/embeddings/openai-embeddings.html): `spring.ai.openai.embedding.api-key` and resource/model options for embeddings.
5. [Spring AI 2.1 — Observability](https://docs.spring.io/spring-ai/reference/observability/): metrics/traces, token usage, and prompt/completion logging policy.
6. [Spring Boot 4.2 — Observability/OTLP](https://docs.spring.io/spring-boot/reference/actuator/observability.html): common OTLP endpoint, signal-specific endpoints, and exporter settings.
7. [Spring Boot 4.2 — Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html): exposure, access, and rules against exposing sensitive endpoints.
8. [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/) and [RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): permissions and secret distribution to workloads.
9. [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): restricting network traffic between namespaces/workloads when supported by the network plugin.
10. [OWASP — Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): secret creation, storage, rotation, auditing, and revocation.

> **Remember:** For Spring AI Evaluation & Observability, separating environment config is only step one. You must **isolate actual permissions, RAG data, judge/generator credentials, tools, telemetry, and budgets**; then verify no cross-access paths exist and save an accurate baseline so changes in relevance, fact checking, latency, or cost can be reliably attributed.
