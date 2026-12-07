# SDK Requirements, Sites, and Application-Level Integration Limits

An application running Datadog APM does not necessarily collect model calls as AI spans. A provider client supported in Python does not necessarily have matching coverage in Node.js or Java. A documented feature must also be verified against the site, permissions, and version actually deployed.

For reliable AI observability integration, verify the entire chain: the runtime can run the SDK, the library/method is instrumented, data reaches the right Datadog site/account, users have permission to view it, and the required feature has concrete evidence on that application.

Datadog documentation currently calls this capability Agent Observability, with SDK/doc identifiers such as `llmobs`. This lesson focuses on deployment requirements and limits; version numbers are cited to show how to verify compatibility, not as advice to pin outdated releases.

## 1. Check Multiple Layers of Support

```mermaid
flowchart LR
    R[Runtime and platform] --> S[SDK/tracer branch]
    S --> F[Frameworks/providers and methods]
    F --> C[Required AI features]
    C --> T[Transport and Datadog site]
    T --> A[Account, permissions, and visible data]
```

These layers can succeed or fail independently:

| Observation | What can be concluded | What cannot yet be concluded |
|---|---|---|
| Dependency installs cleanly | Package resolves in that environment | Every integration is active |
| APM HTTP spans appear | Part of infrastructure tracing works | Semantic LLM/retrieval/tool spans exist |
| One manual LLM span appears | Export path and that span kind worked in the trial | Framework auto tracing, prompt tracking, and streaming are complete |
| Data appears in one site | Delivery to that site has evidence | Other sites or all features are enabled |
| Admin can view traces | Data exists under that role | Application teams have needed permissions |
| One model call has usage | That call collected usage | All calls/providers have complete tokens/costs |

Every conclusion should accompany the app scope, SDK, site, and an execution example. Never mark "AI Observability supported" as a single status when only part of the chain was verified.

## 2. Inventory the Application Before Choosing Integration

A short inventory:

```text
Application/owner and AI functionality:
Language/runtime/OS/architecture:
SDK/tracer package, major/minor, and init method:
Actual framework/provider clients and versions:
Modules/startup: Python imports, Node CJS/ESM, Java agent, or other path:
API/methods called by app, sync/async/streaming:
Custom wrappers/gateways/tool/retrieval adapters:
Target Datadog site/account and permissions:
Agent/agentless/OTel/API transport:
ml_app, service, env, and release identity:
Required features and payload policy:
```

Keep actual resolved package versions in the deployment environment, not just manifest ranges. A single repository may contain an API server, background worker, and serverless function with different runtimes/startups; evaluate each component in its true context.

Separate goals:

- Collecting only latency/errors and model calls.
- Observing full workflows, tools, retrieval, and cross-service context.
- Linking prompt/versions or agent attribution.
- Tracking usage/cost, streaming timing, or evaluations.
- Governing data, sampling, and per-application permissions.

Each goal can carry distinct version requirements. Do not take one goal's minimum as the minimum for all.

## 3. Match SDK Against Runtime and Support Lifecycle

Datadog provides SDKs for Python, Node.js, Java, and Go; Go is currently described as experimental and manual instrumentation only. Coverage varies across languages. [Agent Observability SDKs](https://docs.datadoghq.com/llm_observability/instrument/sdk/).

| Stack | Conditions to verify |
|---|---|
| Python | Python runtime, `ddtrace` branch, OS/architecture, and startup/import order |
| Node.js | Node runtime, `dd-trace` branch, CJS/ESM/bundler, and loader/init |
| Java | JVM, `dd-trace-java`/Java agent, and matching integrations |
| Go | Go toolchain, `dd-trace-go/v2`, experimental APIs, and manual scope |

### Feature Minimums and Current Runtime Requirements Differ

For example, the Python compatibility table currently lists the `ddtrace >=4,<5` branch for CPython 3.9+ and minimum Datadog Agent 7.63.0 for that branch. A feature page might cite an older tracer milestone; always verify the branch compatibility matrix when choosing deployment versions. [Python tracer compatibility](https://docs.datadoghq.com/tracing/trace_collection/compatibility/python/).

Do not interpret a "Python 3.7+" line in an old guide or example as "the latest SDK always installs on Python 3.7". Verify package/release requirements and the exact branch support matrix.

For Go, SDK docs distinguish toolchains by module branch: support milestones cannot be inferred from the Go language compiling an app in general. For Java, distinguish the Java agent used for instrumentation from API libraries imported in code. Pick exact artifacts and versions per platform docs.

### Maintain a Supported Branch

A minimum version only shows where a capability first appeared, not that it is a suitable pin for new systems. Evaluate supported branches, dependency compatibility, and instrumentation changes on upgrade.

Record app and SDK versions in operational records. If a span kind disappears after a deploy, this separates code/framework edits from tracer updates without guessing from deploy dates.

## 4. Framework Support Must Be Read Down to Methods and Execution Modes

Automatic instrumentation maintains per-language tables of library and tracer versions. Current examples:

| Case | Illustrative milestone in integration matrix |
|---|---|
| Python LangGraph | Library from `0.2.23`, tracer from `3.10.1` |
| Node.js LangChain CJS | Library from `0.1.0`, tracer from `5.32.0` |
| Node.js LangChain ESM | Library from `0.1.0`, tracer from `5.38.0` |

These are examples of reading the matrix, not complete application requirements. Check the latest table for your exact integration and tracer branch. [Automatic instrumentation matrix](https://docs.datadoghq.com/llm_observability/instrument/auto_instrumentation/#supported-frameworks-and-libraries).

### Framework Name Alone Is Not Enough

Read the list of traced methods: inference, chat, stream, tools, graph nodes, and vector-store operations can have different coverage. Requests passing through custom wrappers or newly added methods not yet in the integration may fail to emit expected spans.

For example, an app uses LangChain in some steps while making direct HTTP calls to a model gateway in others. You may see chain spans while missing semantic model spans on the custom HTTP path. Payload compatibility on a gateway does not prove the tracer covers all streaming/tool-calling behaviors on that path.

Map actual operations:

```text
Operation → library/method → auto/manual/OTel → required fields → lab evidence
```

Distinguish operations absent from the app from operations executed by the app without instrumentation. If the flow performs no retrieval, do not add a synthetic retrieval span just to fill out dashboards.

### Initialize at the Right Time

Python requires setup per instructions before imports needing instrumentation. Node CJS and ESM use different init/loader paths; a `require()` snippet does not cover ESM apps or bundled outputs. Java agents must attach at JVM startup per instructions. [Language setup](https://docs.datadoghq.com/llm_observability/instrument/auto_instrumentation/).

If the app uses specialized frameworks/server runtimes, follow instructions for that runtime. Do not spot "JavaScript" and apply the backend Node SDK across browsers or edge runtimes.

## 5. Check Minimums for the Exact Features Needed

Two apps both sending LLM spans can still differ on prompt tracking, agent attribution, sampling, or payload support.

| Capability | Example version conditions per current docs |
|---|---|
| Structured Prompt Tracking | Python `ddtrace` from 3.16.0; Node.js `dd-trace` from 5.83.0 |
| Agent attribution | Python from 4.13.0; Node.js from 5.121.0 or 6.10.0; Java from 1.66.0 |
| Agent Observability trace sampling | Python from 4.12.0; Node.js from 5.110.0; Java from 1.66.0; Go SDK currently unsupported |

These milestones illustrate feature gating. Runtime, framework, site, and branch support must still be met separately. [Prompt Tracking requirements](https://docs.datadoghq.com/llm_observability/instrument/prompt_tracking/), [Agent attribution requirements](https://docs.datadoghq.com/llm_observability/instrument/agent_tracking/), [Trace sampling requirements](https://docs.datadoghq.com/llm_observability/instrument/sdk/#trace-sampling).

Do not merely write "sampling enabled" if running an SDK that lacks that option. Do not attach an agent tag and assume full Agent Tracking attribution/manifests/versions exist. Verify actual data and semantics of each capability.

### A Capability Can Have Multiple Parts

For example, Agent Tracking spans attribution, agent version, and manifests, with varying auto/manual coverage by stack/framework. Prompt Tracking likewise needs a real LLM span, prompt metadata, and proper linking scope; merely fetching a template is not tracing.

Similarly, token metrics may appear automatically for a supported provider yet require manual annotations for custom providers. Missing cost may stem from identity/usage/pricing coverage rather than total SDK failure.

Record each feature as one of: verified, supported but unverified, requires manual addition, unsupported, or unknown. Keep evidence and check dates/versions rather than a single app-wide checkmark.

## 6. Select the Right Datadog Site and Account

Site is where Datadog data is sent and accessed. It differs from `env=prod`, model provider regions, or where the app runs.

Illustrative mappings:

| Site | Illustrative UI URL | Site parameter |
|---|---|---|
| US1 | `https://app.datadoghq.com` | `datadoghq.com` |
| EU1 | `https://app.datadoghq.eu` | `datadoghq.eu` |
| AP1 | `https://ap1.datadoghq.com` | `ap1.datadoghq.com` |

Pass the site parameter expected by the SDK; do not copy the full UI URL into `DD_SITE`. Datadog docs include a site selector because functionality can vary by site. [Datadog sites](https://docs.datadoghq.com/getting_started/site/).

### Check Availability per Feature

Before deploying, select the target site in the capability's docs: tracing, evaluations, prompt management, or preview features may carry separate requirements. Then check permissions and product enablement in the real organization.

A site list at the top of an API reference or an endpoint URL does not confirm all Agent Observability capabilities are available to that account. Pages displaying an unsupported-site banner must be read in context; never point SDK destinations at another site to bypass account conditions.

If a needed feature is unavailable in the target site/account, document the limitation and choose an achievable scope. Do not present missing dashboard data as an instrumentation bug when the capability or permission is missing.

### Confirm Same Organization on Both Send and View Paths

Document the target account/site, runtime keys/secrets per deployment path, and viewer permissions for teams using the data. With multiple organizations, sending successfully to another org does not help operators find traces in the org they have open.

Make site selection deliberate. Do not probe multiple destinations sequentially with sensitive payloads to see which accepts them; first verify the exact account and endpoint from managed configuration.

## 7. Choose Transport: Via Agent or Agentless

```mermaid
flowchart LR
    A[App with SDK] -->|Via Agent| G[Compatible Datadog Agent]
    G --> D[Datadog site/account]
    A -->|Capability agentless mode| D
    O[OTel or HTTP API per guide] --> D
```

Routing via Agent requires checking SDK–Agent compatibility, connection addresses, network/container topology, and Agent configuration. Agentless requires enabling the mode, credentials, and egress to the site. Both paths have distinct requirements; having an Agent process on the host does not guarantee an app container can reach it.

SDK reference specifies `DD_LLMOBS_AGENTLESS_ENABLED` for bypassing the Agent and requires an API key in that case. Check instructions for your exact language rather than copying a similarly named option from another library. [SDK transport configuration](https://docs.datadoghq.com/llm_observability/instrument/sdk/#setup).

An agentless lab configuration can be described with these values:

```text
DD_SITE=datadoghq.eu
DD_LLMOBS_ENABLED=1
DD_LLMOBS_ML_APP=assistant-lab
DD_LLMOBS_AGENTLESS_ENABLED=1
DD_API_KEY=<runtime-provided secret>
DD_ENV=lab
DD_SERVICE=assistant-api
DD_VERSION=lab-1
```

This is an illustrative value listing, not an executed command or file to copy verbatim into every shell. EU1 is only an example; adjust for your selected account. Secrets must come from environment mechanisms and never be committed literally to repositories.

### Distinguish Credentials

| Credential | Purpose |
|---|---|
| Datadog API key per export path | Authenticates telemetry/Agent with Datadog per deployment mechanism |
| Model-provider credentials | Lets the app or authorized component invoke the model provider |
| Datadog application key where API/features require | API operation permissions; never substitutes for other key types |

Never put a model API key into a Datadog exporter. Never embed a backend Datadog API key into browser/mobile clients to enable Agent Observability. Client-side RUM follows a different SDK and credential model than backend instrumentation.

### AI Span Transport Is Not Full APM

Choosing agentless for Agent Observability does not prove APM/logs/metrics are delivered on the same path. If your goal is linking AI traces with backend APM, verify both data types and matching context/correlation.

Similarly, connecting a provider account in the UI for evaluations/Playground differs from instrumenting model calls executed by your backend. Clarify whether you are provisioning tracing, inference, or evaluation rather than configuring unrelated integrations just because spans are missing.

## 8. Options When Auto-Integration Does Not Cover Everything

| Integration approach | Fits when | Limits you own directly |
|---|---|---|
| Native auto-instrumentation | Client/framework/method is within coverage | Startup/versions and real behavior must align |
| Manual SDK | Custom orchestration, tools, retrieval, or providers | Span boundaries, I/O, errors, usage, and context |
| OpenTelemetry | App/framework already emits spans using supported conventions | Semantic mapping, exporter, attributes, and context |
| HTTP API | Runtime/language must submit spans directly | Schema, timestamps/IDs/links, batching, and send errors |

OpenTelemetry requires GenAI/OpenInference conventions or matching mappings, not just a span named `model_call`. The HTTP API also requires valid structured payloads; receiving an intake response alone does not prove every span displays as expected. [OpenTelemetry instrumentation](https://docs.datadoghq.com/llm_observability/instrument/otel_instrumentation/), [Agent Observability HTTP API](https://docs.datadoghq.com/llm_observability/instrument/api/).

Do not instrument the same inference twice across two layers and sum tokens/cost as two calls. Yet a workflow span, LLM span, and HTTP span can represent three valid observability layers of one journey; separate semantic duplication from multi-layer observability.

### Check Runtime Lifecycles

Short-lived serverless/jobs can exit before telemetry finishes exporting unless lifecycle flushing is handled. Use your exact SDK/runtime's flush/shutdown mechanism where needed; never add arbitrary sleeps claiming delivery is guaranteed.

Streaming must close spans after the response/stream lifecycle completes, including errors and cancellations. Async workers require context propagation and activation before starting child spans. An integration covering sync calls does not prove async/streaming/custom adapters are covered.

Behind proxies or restricted egress, check the actual SDK–Agent or SDK–Datadog path used. Exporter DNS/TLS/auth errors form a separate investigation branch from model provider inference errors.

## 9. Design Identity and Scope per Application

`ml_app`, service, environment, and version serve different classification layers:

| Identity | Typical scope |
|---|---|
| `ml_app` | Deliberately managed AI application or AI feature group |
| `service` | Executing service in the system |
| `env` | Environment such as lab, staging, production |
| `version` | Application release following service conventions |
| Prompt/agent version | Revision of the corresponding AI component |
| Session/request context | Turn or session needing correlation |

Application names should be stable, follow SDK naming rules, and identify owners clearly. For example, `policy-assistant` beats names embedding timestamps or request IDs. Never stuff full user inputs or unbounded tenant values into application names just for filtering.

### Multiple Applications in One Service

One backend may serve both a policy assistant and an operations assistant. The SDK can specify application per appropriate scope/span; check override and inheritance behavior in your language. Keep identity consistent across the execution tree and verify async branches. [Multiple applications and naming](https://docs.datadoghq.com/llm_observability/instrument/sdk/#tracing-multiple-applications).

Never mutate process-wide environment variables per request. Concurrent requests can pick up the wrong application/site/config. Use SDK-supported context mechanisms or split runtime/exporter architectures when required.

If two apps must send to two different Datadog sites/accounts, that is a transport/credentials architecture requirement, not simply adding two `ml_app` values. Design supported SDK export paths and data policies explicitly; never assume changing a tag reroutes destinations.

### Tags Do Not Enforce Permissions

Varying `ml_app` organizes data, yet does not stop team A from reading team B's data. Check Agent Observability Data Access Control and permissions on other telemetry that may carry identical payloads.

Someone unable to see an application may be hitting permissions or restrictions rather than a broken exporter. If AI data also flows into APM, review APM access controls along that path as well. [Agent Observability access control](https://docs.datadoghq.com/llm_observability/data_governance/access_control/).

## 10. Limits to Document at the Application Level

### Payloads, Model Metadata, and Usage

An integration capturing text calls does not prove it captures images/audio, tool definitions, structured outputs, or every streaming path. Test the exact methods and payload shapes used by the app, then inspect fields on resulting spans.

Usage may only be returned by providers upon response completion. Custom adapters or cancelled streams may omit full token counts; preserve missing data accurately. Estimated cost also relies on model/provider identity and pricing coverage, so missing cost does not prove the SDK is broken.

Never fabricate token counts or fake model names just to populate UI charts. For mocks, label lab environment/data clearly and never treat them as real cost evidence.

### Sampling, Spans, and Metrics Do Not Share the Same Scope

Distinguish APM sampling, Agent Observability trace sampling, and platform metric generation. Per current SDK reference, Agent Observability trace sampling follows its own mechanism and does not reduce the operational/token/cost metrics described there. That still applies only to instrumented traffic and never covers uncaptured calls. [Agent Observability trace sampling](https://docs.datadoghq.com/llm_observability/instrument/sdk/#trace-sampling).

Complete metrics do not mean every raw trace is retained. Conversely, seeing a batch of traces does not justify taking span counts as total system call volume. State actual policies and coverage when reporting.

Custom tags on spans do not automatically become dimensions on every metric. When breaking down by prompt/agent/customer tier, check metric schemas and supported tag rules while controlling cardinality. [Agent Observability metrics](https://docs.datadoghq.com/llm_observability/investigate/metrics/).

### I/O Policy Is a Deployment Prerequisite

Automatic integrations can capture prompts, completions, and metadata. Before production, decide which payloads may be recorded, what must be redacted, or whether only identifiers should remain. Check errors, tool results, and retrieved documents—not just model output.

Span processors can edit/filter data before sending per SDK support. Redaction and permitted visibility must be tested on the actual app, covering both auto and manual paths. [Data governance](https://docs.datadoghq.com/llm_observability/data_governance/).

Do not treat a tag `sensitive=false` or omitting API keys from source code as protecting all payloads. Design data limits per operation and test with lab sentinels containing no real secrets.

## 11. Reading Compatibility Scenarios

The scenarios below are hypothetical exercises for checking requirements, not executed test results.

| Hypothetical application | Requirement | Initial assessment |
|---|---|---|
| Python 3.7 with older tracer emitting some LLM spans | Wants new Agent attribution | Cannot conclude by flipping a feature flag; check runtime–branch–feature together |
| Node ESM, LangChain, tracer 5.32 | Wants auto-instrumentation like CJS examples | CJS milestone does not satisfy ESM; check ESM setup and matching branch/version |
| Go using manual SDK | Expects providers to auto-emit spans like Python | Go SDK is currently manual only; choose matching instrumentation rather than expecting auto behavior |
| Java with SDK 1.51 | Wants Agent attribution | Base SDK minimum does not satisfy capability requiring 1.66+ |

The next step is never copying a version number from a table and upgrading production immediately. Review runtime/framework dependencies, test startup/instrumentation in the lab, and keep config rollback plans per app workflow.

### Separate "Unsupported" From "Unverified"

- Language tab or capability absent in SDK docs: confirm real SDK limitation.
- Supported, yet app calls a different method: manual instrumentation may be needed.
- Supported and code correct, yet nothing arrives: inspect transport/site/auth/network.
- Data arrived, yet team cannot see it: inspect account, identity, permissions, and filters.
- Traces appear, yet fields are missing: inspect payload/response, versions, and integration coverage.

Identical symptoms can arise at multiple layers. Record what is known and the next verification step to avoid trial-and-error SDK bumps or site swaps.

## 12. Verification Workflow on a Lab Application

Use synthetic data, a lab account, and a scoped model/tool adapter. These steps form an implementation plan for a prepared environment; they do not claim any app was modified or executed.

### A. Build a Requirements Matrix

Pick an application and record runtime, SDK/tracer, framework/provider versions, startup mode, site/account, transport, and required capabilities. Cross-check each capability against official sources and list unknowns.

A sample record might look like:

```text
Application: assistant-lab
Runtime/OS/architecture: <actual value>
Tracer/SDK: <package and resolved version>
Framework/provider/methods: <actual call paths>
Startup: <CJS/ESM/import/java-agent or other method>
Datadog site/account: <selected destination>
Transport/credentials owner: <export path and owner>
Capabilities: <supported / manual needed / not verified / unsupported>
Payload policy: <permitted capture scope>
```

This is a record template, not a config file parsed by Datadog. Never paste secret values into the record.

### B. Verify Minimal Export Path

Create a manual lab operation or use a supported auto path to emit one trace with clear identity. If the app lacks a live provider client, mocks verify transport/shape without proving real provider coverage.

Locate data in the right site/account/application/time range. Check root/span kind, environment/service/version, outcome, and payload per policy. Save trace/result evidence rather than trusting console "initialized" messages.

If data is missing, inspect in order: SDK enable/init, actual instrumented operation, export errors/network, site/account, sampling/retention, and permissions/filters. Never change everything at once.

### C. Verify Real Application Call Paths

For each key method, execute a controlled turn and record:

```text
Does a matching span exist?
Are name/kind and parent relationships accurate?
Are inputs/outputs captured within permitted scope?
Are model/provider and usage accurately sourced?
How are errors/cancels/stream completions reflected?
Is there duplicate semantic inference?
```

Tie each finding to method/version and test case. Passing a sync call does not mark async/streaming paths verified.

### D. Test One Advanced Capability

Choose prompt tracking or agent attribution if supported by app/SDK/site. Confirm actual fields/relationships appear on the right spans rather than merely checking an environment variable is set.

If requirements are not met, record the capability as a current limit and choose manual handling or a planned upgrade. Never synthesize fake metadata to simulate an unavailable capability.

### E. Test Application Boundaries and Permissions

If running multiple `ml_app` identities, run two lab turns with distinct identities and verify data never crosses, especially concurrently or across background workers. Verify target users/teams hold required permissions.

Use synthetic sentinels to verify I/O policy across error paths and automatic spans. If raw payloads appear outside expected bounds, fix before widening traffic.

### F. Complete the Evidence Record

```text
Verified capabilities:
Reference trace/span or result:
Runtime/SDK/framework/site of trial:
Actual init method and transport used:
Model/tool/retrieval methods tested:
Confirmed viewer permissions:
Present fields/metrics and missing data:
Payload policy and sentinel results:
Unsupported or untested capabilities:
Owner and next action items:
```

## 13. Maintain Compatibility Across Changes

Revisit the matrix when upgrading SDKs/runtimes, switching provider APIs, adding frameworks, migrating CJS to ESM, changing bundlers/serverless platforms, or changing transport/site. Also review when expanding capabilities like prompt tracking, sampling, or multimodal I/O.

Maintain a lab baseline and log before/after versions so you know which change dropped spans or altered shapes/usage. Expand to production only after critical app paths have solid evidence; unverified items must stay documented.

This exercise succeeds when you can determine a valid runtime–SDK–integration–site combination for an application, know each capability's limits, and hold evidence for the deployed scope. This connects AI observability data cleanly with APM, logs, and metrics without setting expectations beyond actual coverage.
