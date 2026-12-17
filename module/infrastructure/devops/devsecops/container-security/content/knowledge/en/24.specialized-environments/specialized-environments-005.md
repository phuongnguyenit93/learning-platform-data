# Serverless Container Services and User Responsibilities

> **Module:** DEVSECOPS_CONTAINER_SECURITY  
> **Chapter:** Specialized Environments  
> **Topic:** Protecting workloads on container platforms that do not require users to directly manage servers, clarifying **shared responsibility**, and applying DevSecOps controls across image → deployment → identity/network/storage → runtime/monitoring → recovery.

## 1. Learning Objectives and Opening Scenario

After this lesson, learners can:

1. Explain that **serverless containers** are a service delivery model, not an absence of servers, kernels, or attack surfaces, nor automatic security.
2. Distinguish container platforms managed at the **HTTP/event application**, **task/job/compute**, and **Kubernetes Pod on node-less infrastructure** levels, avoiding applying the same checklist mechanically.
3. Build a responsibility matrix across **provider – Platform/SRE – App/Release – Security/IAM – Data owner** *per layer* instead of relying on "fully managed" marketing.
4. Control image origin, vulnerabilities/SBOM, provenance, release digests, and rollbacks **even when the cloud provider patches the kernel/nodes**.
5. Design inbound authentication, workload identity, secrets, egress restrictions, internal services, and temporary/durable data following least privilege.
6. Understand the security and reliability impact of **scale-to-zero, concurrency, cold starts, retries, idempotency, quotas, and cost**.
7. Know which parts can still be verified through the application/API/logs, and which parts lack host access and require **provider assurance/evidence**.
8. Execute safe Docker/Kubernetes labs and **read-only cloud inventories**; produce PASS/FAIL/UNKNOWN evidence without probing metadata endpoints or altering production.
9. Build release gates, checklists, runbooks for leaked credentials/accidental public ingress, and incident response workflows in ephemeral environments.

**Scenario:** A development team migrates an invoice-processing API from self-managed Kubernetes to a serverless container platform. Platform says "no more node patching," so developers assume "no need to scan images"; an operator enables public ingress for easier testing; the runtime uses an identity with read permissions over all object storage; logs contain temporary tokens; a temporary export file is written to the instance filesystem and vanishes when the instance is replaced.

Here the **compute provisioning model** changed, yet **image, cloud API permission, service exposure, data, and operational risks** remain driven by user/configuration choices. This lesson connects to DevSecOps container security: source/build, SBOM, registry, secrets, Linux privileges, Pod/Kubernetes policies, runtime visibility, and IR.

**Principle:** "Serverless" typically means **users do not directly operate certain server layers**, not that **users have zero security responsibility**. Read the shared-responsibility model and capabilities of the **exact service, deployment mode, version, and cloud account** before assigning owners.

## 2. Three Models Commonly Called Serverless Containers

### 2.1. Classify Before Choosing Configuration

| Model | Representative examples | What users typically deploy | Who defines network/IAM/scaling? |
|---|---|---|---|
| **Managed application container service** | Google Cloud Run services/jobs; Azure Container Apps/Jobs | Image + service/job revision, env, ingress, identity, resources | Users set app policies within service API bounds; provider operates the execution platform |
| **Serverless container compute for tasks** | Amazon ECS tasks/services running on AWS Fargate | Task definition, container image, IAM task/execution roles, VPC network, ECS service | Users configure ECS/VPC/IAM/tasks; AWS operates Fargate compute |
| **Kubernetes on serverless compute** | Amazon EKS Pods running via Fargate profiles; equivalent serverless Kubernetes services where provider-supported | PodSpec/Deployment, ServiceAccount, Kubernetes RBAC, selectors, network/storage | Kubernetes admission/RBAC/CNI/CSI still matter; node/compute management handled by provider per product scope |

**Do not conflate the models:** `apiVersion: apps/v1, kind: Deployment` is a Kubernetes resource, **not** a direct manifest to create a Cloud Run service or Azure Container App. Likewise, `gcloud run services describe` is not equivalent to `kubectl describe pod`. ECS Fargate still uses **task definitions** and VPC networking, unlike how Cloud Run receives a container image to serve requests.

Some function services supporting **container image packaging** do not automatically become a "generic Kubernetes Pod": their execution model, event triggers, filesystem, networking, and isolation belong to that specific function service. Never copy Kubernetes `securityContext`/`hostPath` rules straight onto a function API lacking those fields.

### 2.2. When Is a Component "Provider-Managed"?

Never conclude solely from the product name. Answer:

- **Compute host:** who patches the kernel, hypervisor, daemon, and handles host lifecycle?
- **Control plane/service API:** who operates it, and who grants IAM to create/update services?
- **Workload config:** who configures ingress, env, image, runtime identity, CPU/memory, and concurrency?
- **Container build:** who picks base images, fixes dependencies, signs artifacts, and responds to CVEs?
- **Network:** who manages VPC/subnets/firewalls/NAT/private endpoints; what egress options exist?
- **Data:** who sets bucket/database IAM, encryption keys, backups, retention, and RPO/RTO?
- **Telemetry/IR:** which host logs can users inspect? What audit/assurance does the provider supply?
- **Exceptions:** if root devices/kernel modules/privileged access are needed, does the product support them, and do workarounds break isolation?

### 2.3. "Scale-to-Zero" Is Not a Universal Guarantee

A request-driven service can scale instances automatically and, when configured, scale to zero. However:

- Min instances/min replicas may prevent the service from scaling to **0**.
- Jobs/tasks require separate triggers/schedulers; they do not necessarily share request concurrency semantics.
- Platforms impose varying limits on instances, requests, CPUs, memory, networking, and execution duration.
- Instances can be replaced for maintenance/scaling; **never treat the instance filesystem or process memory as a durable store**.
- "Scale-to-zero" is not authentication, encryption, network isolation, or a guarantee that sensitive data is wiped across all layers.

**Check current product/version documentation** when determining timeouts, default concurrency, CPU allocation, storage quotas, and hardware limits. This lesson does not assign a single fixed number across all cloud plans.

## 3. Shared Responsibility: Managing Less Infrastructure Does Not Eliminate App Responsibility

### 3.1. Boundary Diagram

```mermaid
flowchart TD
    SOURCE["Source code, dependencies, build, SBOM, signing"] --> IMAGE["Container image + provenance"]
    IMAGE --> CONFIG["Service/task/Pod deployment config"]
    CONFIG --> IAM["Ingress/egress, workload identity, secrets, quotas"]
    IAM --> RUN["Provider-managed service runtime / compute"]
    RUN --> DATA["Databases, object storage, messaging, user data"]
    RUN --> OBS["App logs + cloud audit + provider telemetry"]
    PLATFORM["Platform/security team guardrails"] --> CONFIG
    PROVIDER["Cloud provider patching and platform operation"] --> RUN
    DATAOWNER["Data owner RPO/RTO, encryption and classification"] --> DATA
```

Arrows in the diagram indicate **control dependencies**, not physical API call flows. "Provider-managed runtime" still contains customer-configured elements such as VPC, task networking, rollouts, resource limits, or service feature toggles.

### 3.2. Practical Responsibility Matrix

| Control layer | What does the provider typically cover? | What must the user/organization still perform? |
|---|---|---|
| Datacenter/hardware | Physical facilities, server fleet per contract | Region/compliance selection, data residency assessment |
| Host kernel/runtime infrastructure | Patching and operating managed compute hosts per service scope | Selecting runtime/platform versions where exposed, tracking CVE advisories/service limits; never assume image CVEs are patched |
| Control plane availability | Managed API/control plane | IAM for deploy/update, account/org guardrails, API auditing |
| Image/base image/packages | Provider supplies images only if you **opt to use them** per separate terms | Dockerfile, base image, app dependencies, scanning, SBOM, signatures, rebuild/deploy |
| Artifact registry | Operating managed registry when used | Push/pull IAM, repository policies, signature verification, retention, preventing tag mutation |
| Deployment definitions | Product API/schema/scheduler | Image reference, env, identity, ingress, egress, limits, rollouts, revisions, jobs |
| Kubernetes admission/Pod policies | May supply partial primitives on managed Kubernetes | PodSpec/RBAC/NetworkPolicy, custom policies, who may create workloads |
| Network isolation | Underlying network implementation | Public/private exposure, VPC/subnets, security rules, egress destinations, DNS |
| Workload IAM | Identity service and token/STS infrastructure | Service/task role permissions, federation, destination allowlists, rotation/revocation |
| Secrets | Secret manager API/encryption primitives per product | Access control, secret lifecycle, versions/rotation, preventing log/env leaks |
| Data security | Managed storage primitives, encryption services per contract | Data ACLs, backup/restore, KMS key policies, retention, legal/regulatory duties |
| Application resilience | Scaling control surface, health infrastructure | Timeouts, retries, idempotency, DLQs, schema migrations, graceful termination |
| Detection and response | Provider infrastructure alerts/support and audit feeds | App/cloud logs, incident triage, IAM/network containment, evidence, notification |
| Supply-chain incidents | May provide managed build/registry tools | Identifying affected artifacts, revoking releases/signers, rebuilding, redeploying |

**Internal owners:** App/Release owns images, code, API auth, and business semantics; Platform/SRE owns cloud deployment guardrails, networking, rollouts/observability; Security/IAM defines permissions/trust/incident policy; Data owner decides data classification, encryption, and RPO/RTO; the provider operates **its committed share**. Never write "Provider" in a single blanket row for all cloud compliance requirements.

### 3.3. Boundary Between Platform Model and Node Patching

- Application-oriented Cloud Run/Container Apps: users typically lack shell/root access to underlying hosts to patch kernels or run DaemonSets; the provider manages infrastructure runtimes.
- ECS Fargate: users do not manage the Fargate host fleet like ECS on EC2, yet **still own the task definition, image, VPC security, and task IAM**.
- EKS on Fargate: does not remove all of Kubernetes; PodSpec, Kubernetes RBAC, ServiceAccounts, and EKS/Fargate feature limits still require review.
- Occasionally users choose a platform/runtime execution version and must watch deprecation/CVE/compatibility notices.
- If an app is compromised via an image library or unintended public endpoint, **you cannot blame the provider because nodes are managed**.

## 4. Threat Model for Serverless Containers

### 4.1. Key Attack Paths

| Threat | Origin | Why managed hosts do not solve it |
|---|---|---|
| Image with critical CVEs | Base OS packages/app dependencies | Provider does not automatically rebuild customer images |
| Swapped image/mutable tag | Registry/build pipeline | Attestation/digests and release IAM are customer-controlled |
| Unauthenticated public API | Ingress/route policy | Infrastructure serves requests exactly as configured |
| SSRF via URL-fetching API | Application request handler | Can reach internal/cloud endpoints allowed by network and IAM |
| Over-privileged task/service IAM role | Workload identity | Instance needs no host root to call cloud APIs with granted role |
| Secrets in logs/env | Startup/config/exception handlers | Managed Secret Manager does not stop apps from printing secrets |
| Data exfiltration | Egress policy/service integrations | Public endpoints can return workload responses |
| Uploads filling temp memory/disk | Container request processing | Autoscaling increases capacity, yet can amplify cost/DoS |
| Retry storms/duplicate charges | Events, queues, HTTP retries | Scaling/at-least-once delivery does not guarantee idempotency |
| Cross-tenant host exploitation | Runtime isolation boundary | Provider handles host hardening, yet users must track advisories/assurance |
| Observability gap | Ephemeral instances, no host agent | Must rely on app/cloud logs, cloud audits, tracing, and control-plane evidence |

### 4.2. Blast Radius Reduction Example

An `invoice-thumbnail` service only needs to read input files from one bucket/prefix and write output images to another prefix. If the runtime identity holds `storage.admin` or equivalent across the entire project/account, an RCE/SSRF flaw in the app can be exploited to manipulate data **without ever escaping the kernel**.

Better design:

1. Dedicated workload identity, never reusing a CI/deploy admin account.
2. Grant read solely on the input prefix and write solely on the output prefix per cloud/storage capabilities.
3. Restrict public ingress or require caller identity, authenticating requests at the application layer.
4. Restrict outbound destinations and validate client-supplied URLs.
5. Enforce request size, concurrency, and timeout limits; use DLQs/idempotency for events.
6. Enable cloud auditing by identity and resource; alert on anomalous requests or out-of-scope access.
7. The provider still handles host virtualization/kernel per product, **which does not replace the controls above**.

## 5. Whose Job Are Build, Registry, SBOM, and Image Provenance?

### 5.1. Release Pipeline Should Remain Intact Even When Compute Is Managed

```mermaid
flowchart LR
    SRC["Git commit"] --> BUILD["Hermetic/controlled build"]
    BUILD --> SCAN["Secret scan + dependency/SBOM + CVE"]
    SCAN --> SIGN["Sign artifact/attestation by digest"]
    SIGN --> REG["Approved OCI registry"]
    REG --> DEP["Deploy immutable digest/revision"]
    DEP --> OBS["Verify live revision/image and runtime identity"]
    OBS --> PATCH["Rebuild/redeploy on vulnerability"]
```

A policy permitting images only from an internal registry **does not prove** an image was signed by the right pipeline, has zero CVEs, or lacks embedded credentials. Separate **origin allowlist**, **digest pinning**, and **signature/provenance validation**. Depending on the platform, admission signature checks may run in CI, a deploy gate, a policy service, or integrated cloud controls; never assume every serverless product comes with Gatekeeper/Kyverno built in.

### 5.2. Practical Image Checklist

- Base image has clear ownership and updates; avoid unmaintained/unknown sources.
- Image runs a least-privilege user if supported by the platform; never copy secrets/SSH keys into image layers.
- Builds produce build provenance, SBOMs, periodic scanning, CVE SLAs, and expiring exceptions.
- Publish by digest, restrict write/push IAM, and prevent unapproved artifact overwrite/deletion.
- Correlate the registry artifact digest with the running service image/deployed revision.
- Trigger rebuilt-image release alerts when upstream base images are patched.
- Roll back to **an approved revision/digest**, never re-pulling a mutable tag.
- Inspect in-image runtime components (language/framework) independently from host runtime patches.

### 5.3. Sample Dockerfile for a Small Serverless App

```dockerfile
# ILLUSTRATIVE SAMPLE — pin a real base image digest per organizational policy.
FROM python:3.12-alpine

# Fixed non-root identity, avoiding full-host chown.
RUN addgroup -S appgrp && adduser -S -G appgrp -u 10001 app
WORKDIR /app

# In real projects: copy lockfiles, install hashed dependencies, and verify SBOM.
COPY --chown=app:app app.py /app/app.py

USER 10001:10001

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

# Image does not hardcode runtime PORT; app reads platform environment variable.
CMD ["python", "/app/app.py"]
```

This is a **conceptual sample**, not a production Dockerfile with a real `app.py`. For production, pin the base digest, manage dependency locks, use multi-stage/minimal final images where suitable, scan images, and verify file permissions. If the app needs a port, bind `0.0.0.0` and read `PORT`/config per **documentation for the exact service in use**; never assume every serverless platform injects the exact same variable.

## 6. IAM and Identity: The Caller Differs from the Identity the Container Uses

### 6.1. Four Identities That Must Never Be Mixed

| Identity | Example | Purpose |
|---|---|---|
| **Deployer/CI identity** | CI role to publish images, update services | Create/update services and route traffic |
| **Registry pull identity** | Execution role/pull auth | Fetch images/registry artifacts |
| **Workload runtime identity** | Service account, managed identity, or task role | App calls storage, queues, DB/cloud APIs |
| **Caller identity** | User/peer service JWT/mTLS/token | Determines whether a request may enter the service |

On AWS ECS Fargate, the **execution role** and **task role** serve different purposes; the platform's permissions to pull images/send logs should not be merged with the app's business-data permissions. On Cloud Run/Container Apps, runtime identity and caller authentication are similarly independent, though APIs and binding mechanisms differ.

### 6.2. Separate Request Authorization from Workload Authorization

```text
Client ──(OIDC/JWT/service-to-service auth)──> Container API
                                             │
                                             ├─ Verify caller, scopes, object access
                                             │
                                             └─(Workload identity, least privilege)──> Storage/Queue/DB
```

**Fallacy:** "The service has a runtime service account so Internet users must log in." Runtime identity grants permissions for **the service to call the cloud**, not **who can call the service**. Conversely, enabling require-auth on ingress does not stop an SSRF-compromised app from abusing its internal role to call unneeded cloud APIs.

### 6.3. Least Privilege and Permission Changes

- Use a **dedicated runtime identity per workload or risk tier**, never default or project-level Editor/Admin.
- Minimize IAM resource/verb scope; distinguish read/write/delete/admin and prefix/bucket/database where supported.
- Never link the runtime identity with the deployer identity or long-lived credentials in env.
- Short-lived tokens/managed identities typically reduce the need for static access keys, yet still carry misuse risk if the app is compromised.
- Govern service-to-service caller identity at ingress; review `allUsers/anonymous` or platform equivalents.
- Configure cloud IAM trust/federation without granting broad access across all namespaces/service accounts.
- Validate permissions via **read-only policy inspection/authorization simulation** provided by the cloud; never perform real writes/deletes just to "prove deny."
- When roles/keys leak, keep a revoke/disable/rotate runbook; already-issued sessions may persist until expiration per provider semantics.

## 7. Ingress: Is the Service Publicly or Internally Reachable?

### 7.1. Layers That Must Be Distinguished

- **Network reachability:** does the service have a public endpoint, internal/private ingress, or VPC/service-mesh-only exposure?
- **Platform invocation authorization:** who is permitted to invoke the service per provider IAM/identity?
- **Application authentication/authorization:** how does the app check users, scopes, tenants, and object-level access?
- **TLS and transport:** is traffic encrypted, and where does certificate/TLS termination occur?
- **Abuse controls:** WAF/rate limits, request sizes, body validation, and tenant quotas.

Ingress allowing only internal network requests **is not automatically equivalent** to user authentication. A public endpoint with proper invoker authentication can fit many cases, provided anonymous permissions, IAM policies, and the real threat model are verified.

### 7.2. Common Points of Confusion in Cloud Services

| Control | What to check | What cannot be assumed |
|---|---|---|
| Public/internal ingress | Service config and gateway/API entrypoints | No alternate path exists via private link or proxy |
| Auth required | IAM invoker/caller rules and app auth | All tenants/resources are properly authorized |
| TLS termination | Provider/custom domain/cert policy | End-to-end encryption to downstream backends |
| CORS | Browser cross-origin behavior | CORS is not server-side authorization |
| Rate limiting | Gateway/WAF/app middleware and quotas | Autoscale automatically blocks brute force or cost abuse |
| Revision traffic | Route/weights across revisions | Release is current or free of CVEs |

Never use `curl` from the Internet to fuzz/scan production endpoints or probe cloud metadata URLs. Practice labs use **localhost mock HTTP** and **read-only configuration inventories**.

## 8. Egress, VPC, and SSRF: Risks Do Not Vanish Because It Is Serverless

### 8.1. Two Separate Paths

```mermaid
flowchart TD
    USER["Caller"] --> IN["Ingress + caller auth"]
    IN --> APP["Serverless container"]
    APP --> IAM["Workload identity / cloud APIs"]
    APP --> NET["Outbound routing / egress"]
    NET --> PRIVATE["Private DB or storage"]
    NET --> INTERNET["Internet destinations"]
    APP --> SEC["Secrets / config references"]
```

Depending on cloud/service, outbound traffic may use direct VPC egress, connectors, NAT, private endpoints, or managed networking. Each choice affects firewalls, DNS, routing, latency, cost, and **which addresses the app can call**. Do not assume a Cloud Run egress setup applies verbatim to ECS Fargate or Azure Container Apps.

### 8.2. Multi-Layer SSRF Defense

- For any "fetch user URL" feature, validate scheme/hostname/redirects and block link-local, metadata, and private ranges per threat model; account for DNS rebinding.
- Prefer business destination allowlists or fetching through a controlled proxy.
- Block unpermitted destinations at **network egress** within service capabilities (VPC/firewall/gateway/private-only).
- Limit runtime identity privileges, since network denies may not block all managed API paths if routing differs.
- Log outbound destinations/results while minimizing PII/secret leakage; alert on anomalies.
- **Never probe real metadata endpoints** to prove SSRF; use loopback/lab mock endpoints and policy/config review.

### 8.3. Default Egress Must Be Verified

By default, a platform may allow outbound Internet access, require a VPC connector, or route egress under various modes. **Never claim "serverless containers are isolated from the Internet by default"** without inspecting configuration and network flow evidence. CNI `NetworkPolicy` resources only apply on **supported Kubernetes clusters/CNIs**, not directly to managed application container products lacking a Kubernetes Pod API.

## 9. Secrets: The Platform Supplies Tools; The App Still Owns Usage Lifecycle

### 9.1. Three Ways Configuration Is Supplied

| Injection method | Advantages | Risks to manage |
|---|---|---|
| Literal environment variable | Easy to configure | Easy exposure in API/console/config/logs; rotation often needs rollout |
| Secret Manager / Key Vault reference | Keeps credentials out of Git; IAM controllable per secret | Runtime identity/secret permissions/rotation, config exposure |
| Secret volume/mount | Supported runtimes expose files with separate lifecycle | Mode/owner, sync/caching, app reload, file logging |

**Never place real secrets in lab examples.** Reading a secret from a provider-managed secret store does not guarantee it **cannot be printed in exception stacktraces**, read from RAM by a compromised process, or leaked through diagnostic endpoints.

### 9.2. Lifecycle Management and Error Handling

- Every secret needs an owner, purpose, storage location, access policy, TTL/rotation, and revocation plan.
- Govern both the **deployer** allowed to create secret references and the **runtime identity** allowed to read secrets.
- When a secret version changes, verify **when revisions/instances reload it**; env injection, mounted secrets, and SDK fetches do not share identical refresh semantics.
- Logs must never contain secret values, `Authorization` headers, cookies, or database DSNs with passwords.
- Avoid all-in-one secret access for sidecars/jobs that do not need them.
- If an old revision still receives traffic, it may keep using old credentials; check traffic splits and instance lifecycles before concluding rotation is complete.
- If compromise is suspected, rotate/disable per provider semantics, inspect cloud audits, and check surviving sessions/refresh tokens.

## 10. Temporary Filesystem, Memory, and Durable Data: Do Not Rely on Instance Lifecycle

### 10.1. An Instance Is Not a Business Storage Disk

Many serverless container products provide **temporary storage tied to an instance/task**, yet implementations vary widely:

- **Cloud Run:** offers a writable filesystem in the execution environment; writes stored in memory can substantially consume the instance's memory limit. Never treat temporary writes as durable storage.
- **ECS Fargate:** tasks get local ephemeral storage per configuration/platform version, lost with the task lifecycle. Persistent data must go to supported service storage, such as object storage or appropriate managed filesystems.
- **Azure Container Apps:** replica/job executions have a temporary filesystem and optional volume/storage integrations depending on app type, revision, and environment; consult feature-specific docs.
- **Kubernetes Pods on Fargate:** volume semantics and supported CSI/storage types depend on provider/compute mode; do not assume self-managed Kubernetes `hostPath`, device plugins, DaemonSets, or local storage apply.

**Do not state a fixed `/tmp` quota for all platforms** because sizes, configurability, backing stores, and pressure behavior change across products/versions.

### 10.2. Classify Data by Lifecycle

| Data | Required lifecycle | Recommended location | Where not to put |
|---|---|---|---|
| Temp extracted files | Single request/execution only | Temp path with quota/cleanup | Permanent object store if unneeded |
| Regenerable cache | Across some requests if beneficial | External cache or best-effort local cache | Assuming local cache always survives |
| Pending user uploads | Must survive retries/instance loss | Object storage with access/TTL | Replica `/tmp` |
| Invoice results | Durable business data | Database/object storage with RPO/RTO | Container rootfs |
| Auth sessions | Shared across multiple replicas | Signed stateless tokens or protected session store | Local RAM only |
| Queue offset/processing state | Must prevent duplicate processing | Durable queue + idempotency store | Global variables in process |
| Tokens/secrets | Short-lived, sensitive | Secret manager/managed identity + safe memory per threat model | Image layers or logs |
| Forensic events | Must survive scale-to-zero | Centralized logs/audit with retention | Local files that vanish |

### 10.3. Behaviors to Verify When Instances Are Replaced

1. Does the application depend on leftover caches/files from previous runs?
2. Can multiple instances concurrently read/write the same durable resource? Are there races/conflicts/locking issues?
3. If an in-flight request is cut off during scale-down/revision migration, is the operation idempotent on retry?
4. Do memory pressure errors occur when writing large files into `tmpfs`?
5. Do sensitive data remnants linger in temp paths or error dumps beyond retention?
6. When persistent storage/DB fails, does the app return proper error codes/re-queue instead of saving "temporarily" on the instance?
7. When using managed volumes, who manages permissions/IAM/encryption/backups?

### 10.4. Temporary Data Limits Are Security Limits

A "render PDF from user upload" API can exhaust temp space via oversized compressed files or concurrent requests, even when the provider autoscales. Therefore:

- Limit actual input size (including post-decompression), file count, and timeouts.
- Use streaming rather than buffering entire payloads into RAM when supported.
- Bound concurrent requests/instances and configure service quotas.
- Create temp files safely (random names/permissions), cleaning up in `finally` and on shutdown signals.
- Never write logs/PII to broad-permission temp files; write redacted stdout/stderr with log retention.
- Track memory, local ephemeral usage, queue backlog, and product-specific OOM/eviction/termination errors.
- Losing a local file is **not** proof that data was securely wiped across all provider storage layers; privacy/retention requirements must be governed at the data layer.

## 11. Autoscaling, Concurrency, and Cost Are Attack Surfaces

### 11.1. Four Concepts to Measure Independently

| Concept | Meaning | Risk |
|---|---|---|
| Concurrency per instance | Concurrent requests/tasks on a single instance | Race conditions, memory exhaustion, token/session mix-ups |
| Min/max instances/replicas/tasks | Number of entities allowed to launch per policy | Runaway cost, quota exhaustion, insufficient capacity |
| Cold start | Latency to create a new instance or initialize the app | Timeouts, retry storms, startup secret/network failures |
| Scale-to-zero | Zero active instances when idle where supported | Lost local state/cache, startup latency, telemetry lifecycle gaps |

Autoscaling is a load-response tool. It is **not** a WAF, authz layer, idempotency mechanism, or guarantee against denial-of-wallet. Someone can hammer a public endpoint without ingress/auth/rate limits and drive up costs even if the platform never overloads.

### 11.2. Check Concurrency for Accidentally Stateful Apps

Consider a Python/Node/Java API that accidentally stores the current user in a global variable:

```python
# ANTI-PATTERN EXAMPLE — DO NOT use in real applications:
current_user = None

def handle_request(user_id):
    global current_user
    current_user = user_id
    # Another concurrent request can overwrite current_user.
    return {"processed_for": current_user}
```

In a multi-concurrency environment, this can mix tenant data. The fix is passing request context via parameters or runtime-appropriate context isolation; never assume "each container serves one user." If serial execution is strictly needed, configure concurrency deliberately and measure cost/latency; this does not replace proper code.

### 11.3. Retries and Event Delivery

- Queue/event delivery can be **at-least-once**, so duplicate processing must be treated as normal.
- HTTP retries after timeouts can fire even when the previous operation already committed data.
- Use business-operation idempotency keys, unique constraints/transactions, deduplication windows, and durable state.
- Distinguish retryable errors from permanent errors; configure DLQs and jittered backoff where supported.
- Never let persistently failing tasks generate infinite invocations or dump sensitive data into DLQ payloads/logs.
- For long jobs, enforce timeouts/deadlines and checkpoint to durable storage; never assume a process lives to completion.
- Verify webhook/event signatures from triggers per provider; never treat "event reached endpoint" as a trusted event.

### 11.4. Denial-of-Wallet Defense Model

```text
Public request / event flood
        ↓
Ingress auth, WAF, payload/rate limits
        ↓
Queue admission, per-tenant quotas, duplicate detection
        ↓
Instance/task concurrency & max scale
        ↓
CPU/memory/timeouts + durable state
        ↓
Billing alarms, anomaly detection, emergency containment
```

No single layer is sufficient on its own. Too low a `max instances` cap can cause legitimate outages; too high a cap can incur huge costs under abuse. Organizations must balance SLOs, peak traffic, business risk, and budgets; billing budget alerts **do not** equal hard spend caps.

## 12. "Node-less" for Users: How Do You Observe Security?

### 12.1. Telemetry Sources Still Required

| Source | Visibility | Limitations |
|---|---|---|
| Application structured logs | Request ID, auth result, user/tenant context, errors | App may under-log or print PII/secrets |
| Distributed traces | Dependency calls, latency, call graphs | Sampling may drop requests; spans can hold sensitive data |
| Cloud service deployment audits | Who changed images, ingress, identity, env, revisions | Does not show in-container syscalls/processes |
| Cloud IAM/resource audits | Runtime identity exercising storage/queue/secret rights | Not all verbs/paths share equal log coverage |
| Managed ingress/WAF logs | HTTP requests, rate limits, denials | Does not replace app-level object authorization |
| Runtime/platform metrics | CPU, memory, instance count, concurrency, errors | May lack host eBPF/syscall events |
| VPC/flow/network logs | Traffic metadata per networking mode | Does not inspect encrypted payloads or every internal hop |
| Registry/scanner/signer evidence | Image digest/CVE/supply chain | Does not prove workload itself is configured securely |
| Provider assurance/support | Host patching, isolation controls per product | Does not grant host-root forensics like self-managed nodes |

**You cannot by default SSH into worker nodes, install kernel eBPF agents, or read container runtime sockets** in serverless PaaS. If compliance demands syscall-level/host telemetry, verify whether the product supports suitable telemetry or choose a different compute model; never claim coverage simply because Falco DaemonSets ran on self-managed Kubernetes previously.

### 12.2. Log Schema Supporting Incident Investigation

```json
{
  "timestampUtc": "2026-12-14T08:00:00Z",
  "service": "invoice-thumbnail",
  "deploymentRevision": "revision-placeholder",
  "imageDigest": "sha256:<approved-digest>",
  "requestId": "LAB-REQ-001",
  "tenantRef": "opaque-tenant-id",
  "runtimeIdentityRef": "approved-workload-identity",
  "event": "request_completed",
  "authResult": "allowed",
  "dependency": "object-storage",
  "outcome": "success",
  "durationMs": 25
}
```

This is a **synthetic log**, not real tokens/credentials. On real systems, never log `Authorization` headers, session cookies, full URLs carrying query tokens, user documents, or raw request bodies. If attaching personally identifiable user/tenant IDs, apply masking/hashing per data policy.

### 12.3. Collecting Logs in Scale-to-Zero Environments

- Write standard stdout/stderr or use provider SDKs, configuring buffering/flushing to reduce log loss upon termination.
- Ship logs/audits to a central store with retention, access control, integrity, and an alert owner.
- Correlate **request ID → revision/digest → runtime identity → cloud resource call**.
- Retain deployment change events; multiple revisions can serve traffic concurrently during splits.
- Record UTC timestamps, clock sync, event sampling, and dropped logs if reported by tooling.
- Distinguish "missing logs" caused by idle workloads, misconfigured logging, log drops, or unsupported log sources.
- Collect forensic data strictly within organizational authority; engage provider support when host-side evidence unavailable to customers is required.

## 13. Platform Control Differences: Never Copy YAML Between Services

### 13.1. Google Cloud Run

Objects to review per service/version:

- Service/job and post-deploy **revision/config**; image reference/digest.
- Public/internal **ingress** modes and **invoker permissions**/service-to-service authentication.
- Runtime **service identity** and IAM to buckets, databases, queues, secrets, KMS.
- Secret references, environment variables, startup/CPU/memory/concurrency/timeouts, and scaling.
- Egress/VPC connectivity, private routing, cloud DNS/network firewall for the right environment.
- Cloud audits/metrics/logging/traces and revision traffic splits.

**Do not use `kubectl describe pod` or PodSecurityAdmission to review a Cloud Run service** as though you own its underlying Kubernetes control plane. When running jobs, separately review task retries/deadlines and identity.

### 13.2. Azure Container Apps

Layers to correlate:

- Managed environment, Container App or Job, **revisions**, active traffic/ingress.
- Managed identity and RBAC/roles for Key Vault, Storage, Registry, and Azure services.
- Registry authentication, image digest, env/secret references.
- Network/environment topology, internal vs. external ingress, egress/firewall, and service discovery.
- Scaling rules (HTTP/event/KEDA per feature), min/max replicas, and concurrency handling.
- Workload profiles/compute, storage integrations, logs, and diagnostics.

**Do not confuse Azure Container Apps with AKS**: kubelet access, DaemonSets, NetworkPolicy, or Pod admission are not identical merely because Kubernetes sits beneath the managed platform. Align with the official product API.

### 13.3. Amazon ECS on AWS Fargate

Review at least:

- ECS **service/task definition revision** and image of **every container**.
- App **task role** and **execution role** used by ECS/Fargate for platform tasks like pulling images/logs per configuration.
- VPC subnets, security groups, route tables, NAT/public IP, load balancer, and listener auth.
- `awsvpc` networking mode as required by Fargate, plus private resource access.
- Secret references, ECS task/container logs, memory/CPU/ephemeral storage, task health/restart behavior.
- Task platform version/compute mode per service capabilities, ECS service deployments/rollbacks.
- EFS/managed storage when durability is needed, encryption/access controls, and resource IAM.

Never assume "Fargate automatically creates least-privilege IAM." AWS manages the compute layer, while task roles, security groups, and task definitions remain the customer's responsibility.

### 13.4. Amazon EKS on AWS Fargate

- PodSpec/Deployment, namespace, and **Fargate profile selector/scheduling** per product.
- K8s ServiceAccounts, RBAC, admission policies, Pod Security Standards, and Fargate feature constraints.
- Pod execution role differs from workload IAM identity; never substitute the infrastructure/pull role for the app runtime role.
- CNI/network mode, storage/CSI, logging, DaemonSet/privileged feature support per version documentation.
- Pod image digests, resource requests/limits, revisions/rollouts, namespace controls, and provider-supplied node evidence.

**Summary:** EKS Fargate remains a **Kubernetes workload**; Cloud Run/ACA do not share the same API surface. For all of them, check provider documentation for your specific runtime type rather than asserting features like `hostPath`, seccomp, read-only rootfs, or GPUs are always present or absent.

## 14. What Must Operations Commit To Without Host Access?

### 14.1. Questions to Ask the Provider/Platform

1. Who handles security patches for the host kernel/runtime/hypervisor, and when are they rolled out across the managed fleet?
2. Are public advisories/CVE communications, security bulletins, and deprecation notices available?
3. Within what scope is customer/tenant data isolation documented?
4. Can users select execution environments/platform versions, update policies, or CPU architectures?
5. Which logs/metrics/audits can users view; how can host forensics be requested?
6. If an incident suspects host-boundary crossing, what are the support/escalation process and SLA?
7. Do region/data residency, encryption, backups, BCP/DR, and shared responsibility meet organizational compliance?
8. How are network egress, identity tokens, secret mounts, temporary filesystems, and shutdown semantics documented?
9. What are the specific limits for sidecars, filesystems, devices, process privileges, and job types?
10. What valid audit/assurance evidence is the organization entitled to use without direct host access?

**Never deploy non-compliant host-level workloads to "compensate" for evidence**: e.g., deploying privileged containers or attaching host roots/runtime sockets just to observe the kernel on a service lacking APIs for that purpose.

### 14.2. Internal Responsibility Agreement (Simple RACI)

| Activity | Responsible | Accountable | Consulted |
|---|---|---|---|
| Rebuild image on app CVE | App/Release | App owner | Security/Base-image owner |
| Review signer/trust/CI gate | Security/Release | Security lead | Platform |
| Create service/task revision | Platform/Release | Service owner | App/Security |
| VPC/ingress/egress controls | Cloud Platform/Network | Platform owner | Security/App |
| Runtime IAM and secrets | IAM/App/Platform | Identity/data owner | Security |
| Data, backup/restore | Data/App owner | Data owner | Storage/SRE |
| Provider host patching | Cloud provider | Provider per contract | Cloud Platform/Security |
| App logs, alerts, SLO | App/SRE | Service owner | SOC/Platform |
| Security incident response | IR/SOC with App/Platform | Incident commander | Provider Support |
| Rollback/BCP testing | SRE/App | Service owner | Data/Security |

This table is only a model; organizations may divide roles differently. The key point is that **every control has a Responsible actor authorized to act and an Accountable owner authorized to accept risk**, never writing "Provider handles everything."

## 15. ECS Task Definition Security Configuration — Illustrative Example

This example targets **ECS Fargate**, not Cloud Run or Kubernetes Deployment. ARNs, image digests, secret references, and resource values are placeholders; never deploy verbatim.

```json
{
  "family": "invoice-api",
  "networkMode": "awsvpc",
  "requiresCompatibilities": ["FARGATE"],
  "cpu": "256",
  "memory": "512",
  "executionRoleArn": "arn:aws:iam::<account-id>:role/ecs-task-execution-limited",
  "taskRoleArn": "arn:aws:iam::<account-id>:role/invoice-api-runtime-limited",
  "containerDefinitions": [
    {
      "name": "api",
      "image": "<account-id>.dkr.ecr.<region>.amazonaws.com/invoice-api@sha256:<approved-digest>",
      "essential": true,
      "readonlyRootFilesystem": true,
      "user": "10001:10001",
      "portMappings": [
        {"containerPort": 8080, "protocol": "tcp"}
      ],
      "environment": [
        {"name": "APP_ENV", "value": "production"}
      ],
      "secrets": [
        {
          "name": "DB_PASSWORD",
          "valueFrom": "arn:aws:secretsmanager:<region>:<account-id>:secret:<approved-secret-ref>"
        }
      ],
      "logConfiguration": {
        "logDriver": "awslogs",
        "options": {
          "awslogs-group": "/ecs/invoice-api",
          "awslogs-region": "<region>",
          "awslogs-stream-prefix": "app"
        }
      },
      "linuxParameters": {
        "initProcessEnabled": true
      }
    }
  ]
}
```

**Interpret within proper scope:**

- `readonlyRootFilesystem` belongs to ECS container definitions; it is not Kubernetes PodSpec's `readOnlyRootFilesystem`.
- `user`/`readonlyRootFilesystem` and `linuxParameters` support must be verified against the exact Fargate platform/OS version.
- If the app needs temp writes, design a **supported mount/writable location**; do not force RO onto an incompatible workload without handling writes.
- ECS execution role and task role are separated; real credentials are absent from the JSON.
- A task definition excludes **security groups, subnets, public IPs, and load balancers**: those sit at the run-task/ECS service/network layer. Reviewing the task definition alone **is insufficient** to review all ingress/egress.
- No real CloudWatch log group or Secrets Manager resources exist in the sample; before deploying, create them under least privilege and verify log-write/secret-pull permissions.
- Health checks, task-level ephemeral storage, log retention, and ECS service deployment settings must be added per product needs.
- Depending on SDK/platform, not all fields and options share identical support across Windows/Linux; validate schema against API version and pick the right OS family.

## 16. Kubernetes on Serverless Compute: PodSpec Remains the Customer's Responsibility

Below is an **illustrative manifest for a Kubernetes cluster with provider-managed compute**, not a direct Cloud Run/Azure Container Apps config. Namespace/image/ServiceAccount/CSI must exist in the lab cluster and be permitted by policy before applying.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: invoice-api
  namespace: serverless-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: invoice-api
  template:
    metadata:
      labels:
        app: invoice-api
        security-tier: restricted
    spec:
      serviceAccountName: invoice-app
      automountServiceAccountToken: false
      securityContext:
        runAsUser: 10001
        runAsGroup: 10001
        runAsNonRoot: true
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: app
          image: registry.example.invalid/invoice-api@sha256:<approved-digest>
          ports:
            - name: http
              containerPort: 8080
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
              ephemeral-storage: 64Mi
            limits:
              cpu: 500m
              memory: 384Mi
              ephemeral-storage: 256Mi
          volumeMounts:
            - name: scratch
              mountPath: /tmp
              readOnly: false
      volumes:
        - name: scratch
          emptyDir:
            sizeLimit: 32Mi
```

### 16.1. Preconditions Before Use

- This workload **does not select Fargate compute on its own**; scheduler/profile/namespace-label/node selection must be configured per EKS/Fargate or equivalent product by Platform.
- `invoice-app` must be created in the namespace with proper workload IAM/RBAC; `automountServiceAccountToken: false` only stops auto-mounting the Kubernetes API token and does not disable all cloud workload identities.
- `seccompProfile`, `readOnlyRootFilesystem`, `emptyDir`, and filesystem ownership must be checked against **support levels** of the serverless compute provider/version.
- The Deployment omits NetworkPolicy, ingress, Service, resource autoscaling, probes, rollout budgets, and backups; those remain required tasks.
- Never attach `hostPath`/runtime sockets or privileged mode to "work around" managed compute restrictions.
- An admission policy passing at the Kubernetes API does not automatically verify cloud IAM, CNI egress, or image signers.

## 17. Managing Releases, Revisions, and Rollbacks

### 17.1. A Release Is a Configuration Set, Not Just an Image

A complete release record needs:

```text
Service: invoice-api
Environment / region: <env + region>
Platform: <Cloud Run | Container Apps | ECS Fargate | EKS Fargate>
Artifact: registry/path@sha256:<approved digest>
Supply chain: SBOM + scanner + signer evidence
Runtime identity: <service/task role>
Invocation policy: <internal/public/authn/authz requirements>
Egress: <VPC/routing/allowlist>
Secrets: <references, not values>
Resources: <CPU, memory, concurrency, timeout, max scale>
Persistent data: <storage, backups, encryption, RPO/RTO>
Revision/TaskDefinition/Deployment ID: <id>
Monitoring: <log sink, alert, SLO, owner>
Rollback: <approved prior revision and exact digest>
Exceptions: <scope, approver, expiry>
Decision: APPROVE | BLOCK | CONDITIONAL
```

### 17.2. Avoid Leaving Old Revisions With Active Permissions

Services supporting revisions or traffic splitting may let multiple versions serve requests simultaneously during transitions. When swapping images or rotating secrets, verify:

- Which revisions currently receive traffic?
- Have the runtime identity and secret permissions of **every revision** been audited?
- Are old asynchronous jobs/tasks still running with old credentials/permissions?
- Could a rollback reintroduce image CVEs or a public ingress config?
- Can traffic to a suspected compromised revision be disabled before deletion to preserve audits/evidence?
- Are registry retention and artifact digests available for rollback without relying on a new tag?
- If database migrations ran, is the rolled-back image still schema/data compatible?

**Never define rollback simply as "redeploy tag `latest`."** It must be an approved **artifact + config + data compatibility bundle**.

## 18. CI/CD Security Gates and Policy-as-Code

### 18.1. Recommended Control Chain

```mermaid
flowchart TD
    PR["Git commit, Dockerfile, application config"] --> BUILD["Build + SBOM + secret/CVE scan"]
    BUILD --> SIGN["Sign digest, provenance"]
    SIGN --> RENDER["Render environment-specific service/task/Pod config"]
    RENDER --> STATIC["Policy as Code: image, IAM, ingress, egress, secrets, limits"]
    STATIC --> DYN["Read-only/dry-run / canary lab tests"]
    DYN --> APPROVE{"Security + owner approval?"}
    APPROVE -- "No" --> BLOCK["BLOCK / remediation / scoped exception"]
    APPROVE -- "Yes" --> DEPLOY["Deploy revision / task / Pod"]
    DEPLOY --> VERIFY["Readback effective config and live digest"]
    VERIFY --> MONITOR["Audit + app logs + metrics + drift + incident readiness"]
```

Policy engines differ by platform:

- For **Kubernetes**, use PSA, Kyverno/Gatekeeper/CEL per API/version, CI manifest tests, and namespace/RBAC policies.
- For **Cloud Run/Azure Container Apps/ECS**, use cloud policies, IAM restrictions, IaC policy scanning, service admission/deployment gates, and supported org guardrails.
- **Never apply Kyverno `ClusterPolicy` directly** to Cloud Run/ACA/ECS services as if they were Pods on a Kubernetes cluster you own.
- For products offering preview/dry-run/deployment validation, read the exact API contract. A read-only `describe` command **does not** enforce failure conditions in CI.

### 18.2. Automatable Rules

| Rule | Expected violation | Evidence gate |
|---|---|---|
| Image must come from approved registry | Different registry | Image reference and policy result |
| Digest/provenance must be valid | Mutable tag/unsigned artifact | Signer/attestation record |
| Service must not be anonymous for private data | Unpermitted public invoker/ingress | IAM + ingress readback |
| Runtime identity must not use admin | Wildcard/admin rights | IAM simulation/policy analyzer |
| Egress must have policy | Outbound-all lacking risk acceptance | VPC/connector/firewall config |
| No literal secrets | Token/plaintext env | Secret scan, references-only check |
| CPU/memory/concurrency bounded | Missing/unbounded values | Service/task config diff |
| No images exceeding CVE threshold | Scan FAIL, expired exception | Scanner/SBOM and risk record |
| Rollback revision must be approved | Mutable tag/unknown config | Signed release record |
| Logs and alerts mandatory | Missing sink/retention/on-call | Monitoring config and smoke test |

**Warning:** CI lint/Pulumi/Terraform/schema validation can PASS while post-deploy config is mutated via console hotfixes or out-of-band policies. Perform **effective config readback** and drift detection.

## 19. Exercise A — Minimal HTTP Container on Localhost Simulating Serverless Constraints

**Goal:** run a **non-privileged** container listening on a configured port, logging to stdout, bounded in memory/CPU/processes, and independent of persistent storage. Run the lab on a **private Docker/Linux machine**; never deploy to cloud or expose ports to the Internet.

**Prerequisites:** Working Docker Engine on a lab machine you own with permission to pull the sample Python image; if registry policy allows only signed images, substitute an approved digest. Two terminal shells to run the container and call localhost.

### 19.1. Start the Safe HTTP Endpoint

The command below publishes the port **strictly on `127.0.0.1` of the lab Docker machine**. Verify first that `serverless-http-lab` is not already taken by another container.

```bash
docker run --rm -d \
  --name serverless-http-lab \
  -p 127.0.0.1:18080:8080 \
  --read-only \
  --user 10001:10001 \
  --cap-drop=ALL \
  --security-opt no-new-privileges \
  --tmpfs /tmp:rw,nosuid,nodev,size=16m,mode=1777 \
  --memory 128m \
  --cpus 0.5 \
  --pids-limit 64 \
  -e PORT=8080 \
  python:3.12-alpine \
  python -c '
import os
from http.server import BaseHTTPRequestHandler, HTTPServer

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/healthz":
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/plain")
        self.end_headers()
        self.wfile.write(b"OK\n")

    def log_message(self, fmt, *args):
        print(fmt % args, flush=True)

port = int(os.getenv("PORT", "8080"))
HTTPServer(("0.0.0.0", port), Handler).serve_forever()
'
```

**Safety highlights:**

- Requires no privileged mode, host networking, node socket, or `hostPath`.
- The listener inside the container binds `0.0.0.0`; Docker publishes strictly to the **host loopback**, not the Internet.
- `--read-only` prevents runtime modifications to the image filesystem, while `/tmp` gets a dedicated `tmpfs` for temporary files.
- Memory, CPU, and PID limits are for practice only; production requires sizing to load and infrastructure.
- This is a **plain HTTP lab on localhost**, not an Internet TLS/identity template. Production requires gateway TLS/caller auth and never running a dev HTTP server.
- Creates no secrets, stores no personal data, and never uses a production Docker daemon.

### 19.2. Positive Endpoint and Resource Verification

```bash
curl --fail --silent --show-error --max-time 5 \
  http://127.0.0.1:18080/healthz

docker logs serverless-http-lab

docker inspect serverless-http-lab \
  --format 'ReadonlyRootfs={{.HostConfig.ReadonlyRootfs}} User={{.Config.User}} Memory={{.HostConfig.Memory}}'

docker exec serverless-http-lab sh -c '
  id
  printf "TEMP_OK\n" > /tmp/serverless-test
  cat /tmp/serverless-test
'
```

Expected: endpoint returns `OK`, process runs as UID 10001, `docker inspect` shows `ReadonlyRootfs=true`, and `/tmp` is writable. A working endpoint proves only the app baseline, **not cloud provider IAM, autoscaling, or encryption**.

### 19.3. Negative Test: Read-Only Rootfs Without `tmpfs`

On the same lab machine, using a **separate** container without `tmpfs`:

```bash
docker run --rm \
  --read-only \
  --user 10001:10001 \
  --cap-drop=ALL \
  --security-opt no-new-privileges \
  python:3.12-alpine \
  sh -ec '
    ls -ld /tmp
    if touch /tmp/should-not-write; then
      echo "FAIL: /tmp is unexpectedly writable"
      exit 1
    else
      echo "PASS: read-only rootfs prevents /tmp write"
    fi
  '
```

Verify `/tmp` exists as a directory with appropriate permissions in the image. If the path is absent or lacks POSIX write bits even on an RW rootfs, do not attribute failure solely to the RO flag; inspect `docker inspect`/mountinfo against the `tmpfs` run. Never switch to `--privileged` to run the lab.

### 19.4. Clean Up the Exact Lab Container

```bash
# Delete only the practice container you created.
docker rm -f serverless-http-lab
```

**PASS:** localhost endpoint responds; non-root/non-privileged; RO rootfs; scoped RW `/tmp`; stdout logs; no durable business data written to instance filesystem.

## 20. Exercise B — Read-Only Inventory of a Cloud Run Service Without Modifying Configuration

**Goal:** determine service/region/revision, ingress, and invocation permissions from cloud configuration **without deploying, modifying IAM, or calling the endpoint**.

**Prerequisites:** Authorized lab cloud account or project, `gcloud` authenticated with an appropriate **read-only** identity. Never run on another account using copied credentials. Replace placeholders with values from your authorized environment.

### 20.1. Verify the Correct Project/Region

```bash
gcloud config get-value project

# List services only in an authorized region.
gcloud run services list \
  --region REGION \
  --format="table(metadata.name,status.url)"
```

When the service uses another API/CLI version, displayed fields may vary; consult docs for your current `gcloud` version. Seeing a URL **does not prove the endpoint is anonymous/public**; verify ingress + invoker IAM/app auth.

### 20.2. Read Metadata Without Secret Values

```bash
gcloud run services describe SERVICE_NAME \
  --region REGION \
  --format="yaml(metadata.name,metadata.labels,metadata.annotations,status.url)"

gcloud run revisions list \
  --service SERVICE_NAME \
  --region REGION \
  --format="table(metadata.name,status.conditions[0].status)"
```

The format flag selects specific metadata fields; output may still hold internal domain names or sensitive labels, so **redact before sharing**. Cloud Run schema/CLI may vary between v1/v2 APIs; if filters return empty, read matching docs or use reviewer-approved output — **never dump raw secrets/env into CI logs**.

### 20.3. Correlate Against Other Configuration

| Question | Suggested evidence |
|---|---|
| Is the service called publicly or internally? | Ingress config and invoker IAM policy |
| Who is the runtime identity? | Runtime service account/config |
| Which image digest is running? | Revision/template image plus deploy artifact |
| Does egress go through VPC or public? | Service networking config/VPC routing/firewall |
| Which secrets are referenced? | Reference names, identity access; **never extract values** |
| Max autoscale/concurrency? | Service revision config and quotas |
| Do old revisions still receive traffic? | Current traffic allocation |
| Do logs/audits have owners? | Log sink, metric alerts, retention |

**PASS:** produces a complete picture of service/revisions/identity/ingress/egress using **references**, with `UNKNOWN` gaps explicitly listed. Do not call the public URL, alter `allUsers`/IAM, or query metadata endpoints.

## 21. Exercise C — Read-Only Azure Container Apps Inventory

**Goal:** understand public ingress, managed identity, revisions/scaling, and keeping secret references safe in ACA. Use only `az containerapp show/list` on authorized resources.

### 21.1. Discover Resources by Resource Group

```bash
az account show \
  --query '{subscription:id,tenant:tenantId}' \
  -o json

az containerapp list \
  --resource-group RG_NAME \
  --query '[].{name:name,location:location}' \
  -o table
```

Returned IDs may be organizationally sensitive account metadata. Never post raw output into public repos/tickets without authorization. **Do not use a write-privileged account** when read-only suffices.

### 21.2. Project Only Review-Relevant Fields

```bash
az containerapp show \
  --name APP_NAME \
  --resource-group RG_NAME \
  --query '{
    name:name,
    location:location,
    identityType:identity.type,
    ingress:properties.configuration.ingress,
    scale:properties.template.scale
  }' \
  -o json

az containerapp revision list \
  --name APP_NAME \
  --resource-group RG_NAME \
  -o table
```

`ingress` output can include exposure and transport fields needed by reviewers; it does not mean every endpoint shares the same IAM protection. Revision list/scale semantics depend on ACA modes. **Never run `az containerapp secret list/show` or print raw environment configs that could inadvertently expose credential values to learners.**

### 21.3. Table to Complete

| Control | Conclusion must rely on |
|---|---|
| External/internal exposure | `properties.configuration.ingress` and environment/network |
| Who can invoke? | Platform/app authentication and ingress access rules |
| Managed identity | `identity.type` plus role assignments/scope |
| Scale | `properties.template.scale`, min/max replicas/triggers |
| Image release | Container references/revisions after redaction |
| Secrets | References and read permissions only, never extract values |
| Egress | Managed environment routing/NSG/firewall/private endpoints |
| Storage | Volume/reference, permissions, backup/restore owner |

**PASS:** knows where to check public ingress and identity in ACA without confusing it with AKS/`PodSecurityAdmission`.

## 22. Exercise D — AWS ECS Fargate: Separating Execution Role and Task Role

**Goal:** read the exact task/service definition **without running tasks, editing security groups, or exposing environment/secret values**.

### 22.1. Inspect the ECS Service and Referenced Task Definition

```bash
aws sts get-caller-identity \
  --query '{Account:Account,Arn:Arn}' --output json

aws ecs describe-services \
  --cluster CLUSTER_NAME \
  --services SERVICE_NAME \
  --query 'services[].{
    name:serviceName,
    taskDefinition:taskDefinition,
    desiredCount:desiredCount,
    launchType:launchType,
    capacityProviderStrategy:capacityProviderStrategy
  }' \
  --output json
```

Use only a read-only AWS profile/role; never export credential files/secret access keys. An ECS service may specify a **capacity provider strategy** instead of `launchType` directly; do not misinterpret an empty `launchType` field.

### 22.2. Inspect Security Fields in the Task Definition

```bash
aws ecs describe-task-definition \
  --task-definition TASKDEF_ARN_OR_FAMILY_REVISION \
  --query 'taskDefinition.{
    family:family,
    networkMode:networkMode,
    compatibility:requiresCompatibilities,
    executionRole:executionRoleArn,
    taskRole:taskRoleArn,
    containers:containerDefinitions[].{
      name:name,
      image:image,
      readonlyRootFilesystem:readonlyRootFilesystem,
      privileged:privileged
    }
  }' \
  --output json
```

**Interpretation:**

- `executionRoleArn` serves platform tasks per task config (pulling images/logs/secrets integration); `taskRoleArn` holds permissions used by the app to call cloud APIs.
- An IAM role ARN **does not** show full permissions; review IAM policies/permission boundaries/trust policies for granted rights.
- Absence of `privileged: true` removes only one privilege vector; it does not prove the image is safe or the task role is least-privilege.
- The task definition **does not fully specify** VPC subnets/security groups/ALB listeners; inspect the ECS service/run-task/network config and VPC policies.
- `readonlyRootFilesystem` may be omitted; check defaults/feature support for the exact Fargate platform version rather than assuming true.
- Do not infer from `desiredCount=0` that no other tasks/jobs or traffic sources exist.

### 22.3. From Finding to Owner

| Finding | Owner | Verification |
|---|---|---|
| Image uses mutable tag | Release | Rebuild/pin digest and revision readback |
| Task role has wildcard permissions | IAM/App | IAM policy analyzer and scope review |
| Execution role holds business permissions | Platform/IAM | Separate execution vs. task roles |
| ECS service public exposure | Network/Platform | ALB/VPC/security group/route review |
| Missing logs/retention | SRE | CloudWatch/central logging config |
| Ephemeral business data | App/Data | Storage migration + restore drill |

## 23. Exercise E — Kubernetes Pod Templates on Provider-Managed Compute

**Goal:** re-verify the Kubernetes layer when using EKS Fargate or similar platforms, without assuming provider-managed nodes remove customer PodSpec/RBAC responsibilities.

### 23.1. Inspect All Container Types and Privileges

```bash
# Read-only inside an authorized lab namespace.
kubectl -n serverless-lab get deploy,job,cronjob,pod -o json |
jq -r '
  .items[] as $o
  | (if $o.kind == "CronJob" then
       $o.spec.jobTemplate.spec.template.spec
     elif $o.kind == "Pod" then
       $o.spec
     else
       $o.spec.template.spec
     end) as $s
  | (
      ($s.containers // [])
      + ($s.initContainers // [])
      + ($s.ephemeralContainers // [])
    )[] as $c
  | [
      $o.kind,
      $o.metadata.name,
      $c.name,
      $c.image,
      (if ($c.securityContext // {}) | has("privileged")
       then ($c.securityContext.privileged | tostring)
       else "UNSET" end),
      (if ($c.securityContext // {}) | has("readOnlyRootFilesystem")
       then ($c.securityContext.readOnlyRootFilesystem | tostring)
       else "UNSET" end)
    ] | @tsv
'
```

`UNSET` differs from `false` in reporting; if organizational policy demands explicit `readOnlyRootFilesystem: true`, both `UNSET` and `false` require remediation. Operator/CRD templates use separate PodSpec paths outside this `jq` query's scope. On EKS Fargate, also inspect namespace/profile selectors and provider-specific identities.

### 23.2. Review ServiceAccounts and Volumes

```bash
kubectl -n serverless-lab get pods -o json | jq '
  .items[]
  | {
      name: .metadata.name,
      uid: .metadata.uid,
      serviceAccountName: .spec.serviceAccountName,
      automountServiceAccountToken: .spec.automountServiceAccountToken,
      volumes: [
        (.spec.volumes // [])[]
        | {name, hostPath, emptyDir, persistentVolumeClaim}
      ]
    }
'
```

Output may reveal paths/volume names or IAM associations; share only within authorized channels. Never print Secret values. PodSpec fields prove intent/API data, **not storage encryption or CNI enforcement**.

### 23.3. Dry-Run Manifest in Lab Cluster

Once the namespace/resources/service account from Section 16 exist validly:

```bash
# Creates no object; checks lab cluster API/admission.
kubectl apply --dry-run=server -f deployment-lab.yaml
```

**Warning:** `deployment-lab.yaml` is a learner-created file based on the lab manifest, not a file stored in the lesson repository. A server-side dry-run on a Deployment does not guarantee subsequently spawned Pods pass admission; to test Pod Security Admission, test **Pod admission** directly in the lab environment. Never create privileged/`hostPath` Pods in production to "test Fargate limits."

## 24. Exercise F — Testing Requests, Quotas, and Failures via Localhost HTTP

**Goal:** safely measure HTTP responses and simulate idempotency/retry principles **strictly on the lab machine**, never load-testing cloud endpoints.

### 24.1. Send at Most Three Small Requests to the Section 19 Docker Container

While `serverless-http-lab` is running:

```bash
for i in 1 2 3; do
  curl --fail --silent --show-error --max-time 3 \
    http://127.0.0.1:18080/healthz
done
```

Expected: three lines of `OK`. From this you **cannot** infer cold start, autoscaling, or retry semantics of Cloud Run/ACA/Fargate; those require dedicated tests in an authorized lab account with approved budgets/cost quotas.

### 24.2. Designing Negative Tests Without Unexpected Cost

| Test | Safe execution method | Criterion |
|---|---|---|
| Oversized request payload | Offline unit test with small synthetic payload and configured limit | App returns proper rejection code |
| Unauthorized caller | Mock/SDK auth verifier with fake token; never scan public endpoints | Unauthorized → deny |
| Duplicate event delivery | Local unit test of state machine/idempotency store | No duplicate business side effect |
| Temp quota exhausted | Unit test file-size checks/streaming logic | No uncontrolled crash |
| Provider throttling | Mock HTTP 429/503 with backoff/jitter | Bounded retries, no spam |
| Secret rotated | Mock secret provider/version change | App uses valid version, prints no tokens |
| Scale-to-zero | Execute only in budget-approved lab account, observe revisions/instances | No durable state lost |
| Egress denied | Test mock target/egress config in authorized lab | Never touch real metadata/private endpoints |

**Never fire hundreds or thousands of requests to prove autoscaling**, probe metadata/instance endpoints, or trigger retry storms against production storage/queues.

## 25. Exercise G — Classifying Responsibility with Synthetic Findings

**Goal:** evaluate findings by owner and separate **"Provider managed"** from **"Customer must configure."** All facts are synthetic and can be completed on paper or in a personal Markdown file.

### 25.1. Scenarios to Classify

| Finding ID | Observation | Suggested primary owner | Why |
|---|---|---|---|
| F01 | App image contains library with critical CVE | App/Release | Provider host patching does not rebuild images |
| F02 | Cloud Run service permits unintended anonymous invoke | Platform/App/IAM | Ingress/caller auth is service configuration |
| F03 | ECS task role can delete every bucket | IAM/App | Customer task role grants are overly broad |
| F04 | Provider host patch delayed per advisory | Provider + Cloud Platform escalation | Host fleet operated by provider per contract |
| F05 | Logs contain bearer tokens | App/SRE | App logging policy/secret hygiene |
| F06 | Upload result only in local `/tmp`, lost on scale-down | App/Data | Flawed durability design |
| F07 | Egress open beyond required destinations | Platform/Network/App | Network architecture and SSRF review required |
| F08 | CronJob/K8s batch uses overly broad service account | App/IAM/K8s Platform | Managed compute does not replace RBAC |
| F09 | Old Container Apps revision still receives traffic | Release/SRE | Traffic rollout/rollback configured by customer |
| F10 | Host sensor lacks raw syscalls for users | Platform/SOC + provider review | Product visibility limit requiring compensating telemetry |
| F11 | Queue retry processes transaction twice | App/Data | Idempotency and state machine |
| F12 | Registry image tag overwritten by CI role | Release/Registry/IAM | Artifact integrity and IAM permissions |

### 25.2. Response Template

```text
Finding ID: F03
Environment: ecs-fargate-prod (example)
Evidence: taskRoleArn + IAM policy scope (references only)
Asset at risk: production object storage
Responsible: App + IAM
Accountable: Service/data owner
Provider-managed layer: underlying Fargate host compute
Action: limit task role to required read/write resources
Verification: IAM analyzer/read-only policy review, negative mocked tests
Residual risk: ...
Decision: FAIL until scope and evidence approved
```

### 25.3. Scoring Rules

- **PASS:** layered ownership assigned accurately, with evidence and actionable steps.
- **FAIL:** everything blamed on the provider despite app/IAM/deployment mistakes.
- **UNKNOWN:** documentation/config insufficient to conclude; exact source requested.
- **EXCEPTION:** risk owner approved with scope/expiry/compensating controls.
- Never use a "fully managed" marketing phrase in place of real responsibility assignment.

## 26. Exercise H — Post-Deployment Security Readback and Drift Detection

**Goal:** establish a post-rollout evidence process per product rather than merely reporting "deploy succeeded."

### 26.1. Evidence Checklist for a Revision/Task/Pod

1. **Artifact:** does the deployed image digest match the release artifact/signature?
2. **Caller auth:** actual anonymous/public/internal status and app authorization.
3. **Runtime identity:** is the workload service account/task role the exact approved one?
4. **Network:** are ingress/egress/VPC/security groups/NSGs/firewalls properly scoped?
5. **Secrets:** references only, least-privilege reads; secret version/rotation plan verified.
6. **Resources:** memory/CPU/timeouts/concurrency/max scale/cost protections.
7. **Storage:** local temp vs. persistent output, encryption, backup/restore.
8. **Logs/alerts:** request ID/revision/audit correlation active, logging no secrets.
9. **Old revisions:** any residual traffic or unfinished tasks remaining?
10. **Rollback:** exact previous digest + config/DB schema compatibility and approver confirmed?

### 26.2. Drift Is a Security Failure, Not Merely an Operational Issue

| Drift example | Impact | Action |
|---|---|---|
| Console flips internal ingress to external | Unintended public reachability | Contain and revert per change control |
| Wildcard added to runtime IAM | Expands blast radius on app bug | Narrow role, audit cloud access |
| Registry tag retargeted | Deployed artifact diverges from CI expectation | Pin digest, verify signature |
| Old revision keeps receiving requests | Vulnerable code/config stays exposed | Inspect traffic allocation, disable safely |
| Concurrency/max instances raised sharply | Data race / cost abuse risk | Sizing/rate-limits/approval |
| Network egress reverts to default | SSRF/exfil paths widen | Validate routes/firewalls |
| Logs or audit sink disabled | Incident blind spot | Restore logs and audit gap |
| Plaintext secret added to env | Credential exposure via config | Rotate/revoke, remove, and audit |
| Kubernetes namespace/profile selector altered | Pod lands in wrong compute tier | RBAC/profiles/admission check |

**PASS:** every drift item has an owner, expected/actual values, change reference, business impact, and remediation outcome. Do not equate `describe` returning valid JSON with meeting security requirements.

## 27. Incident Drill A — Serverless Container Unintentionally Exposed Publicly

### 27.1. Hypothetical Context

An `internal-ledger-api` service is intended to be called only by another backend. During a release, someone switches ingress/access policy to public for quick testing and omits caller identity checks on the service. The app still requires a business token, yet certain health/diagnostic endpoints skip auth and return internal configuration in responses. Monitoring detects HTTP 200 responses from unapproved sources.

**Do not immediately conclude data leaked** before inspecting response contents and access logs; however, this is **an exposure requiring containment**. The provider has no basis to guess a service should be private if the user enabled public access via the API.

### 27.2. Ordered Triage and Actions

| Phase | Action | Evidence |
|---|---|---|
| Confirm | Compare effective ingress, invoker/IAM policy, and app auth on live traffic revisions | Service description, policy change audit, revision ID |
| Scope | Identify affected endpoints, request sources, and exposure window | Gateway/WAF logs + structured app logs |
| Containment | Restore internal/private ingress or require-invoker per approved runbook | Change ID and readback config |
| Secrets/data | Check which endpoints exposed tokens/PII; rotate if exposure is plausible | Redacted sample, owner review |
| Investigation | Correlate deployer identity with config change, app release, and HTTP requests | Cloud audit events, GitOps diff |
| Recovery | Roll back revision/config if needed; test authorized and unauthorized callers via **mocks/lab** | Canary result, readback |
| Monitoring | Alert on anonymous invoke/public ingress changes and unusual sources | Alert rule and owner |
| Postmortem | Fix policy-as-code/review approvals, add regression tests | PR/CI result |

**Avoid:** firing request bursts/fuzzing at the production service to "see if it is still public," deleting all revisions needed for auditing, or pasting full responses with sensitive data into tickets. Use config readback, controlled test accounts, and cloud audits.

### 27.3. Review Questions

- Are *network public* and *anonymous invoker* the same concept? **No**: a service can have a public address yet reject unauthenticated callers depending on configuration.
- Does app auth replace service invocation policy? **No**: defense in depth is recommended.
- Is the load-balancer-managing provider liable when a customer enables public access? **Normally no**, unless a provider bug violated contract; exposure choice belongs to the customer.
- Is closing a finding complete once ingress is reverted? **Not yet**: still need impact window, unauthorized requests, leaked data assessment, monitoring, and CI gates preventing recurrence.

## 28. Incident Drill B — SSRF or RCE Abusing Runtime Identity

### 28.1. Hypothetical Context

An endpoint accepts a user URL, downloads a file, and generates a thumbnail. An attacker submits an off-allowlist URL; the app has an SSRF flaw. Logs show anomalous outbound traffic after the request, and IAM audits show read calls to buckets outside thumbnail functionality. The runtime identity currently has read permission across all object storage in the account. There is no evidence the attacker escaped the container sandbox or host kernel.

**Lesson:** no host escape is needed to cause damage. A runtime identity can be abused using the exact cloud API permissions the user granted.

### 28.2. Analysis by Boundary

| Layer | What to inspect | Responsible |
|---|---|---|
| Application URL parser/fetcher | Allowlist, redirects, DNS/IP validation, timeouts | App |
| Network egress | VPC routing, private/metadata ranges, proxy/firewall | Platform/Network |
| Workload identity | Roles/policies, data scope, session lifetime | IAM/App |
| Cloud resource authorization | Bucket ACL/IAM, KMS, data segmentation | IAM/Data |
| Secrets | Were static keys leaked or tokens logged? | Security/App |
| Runtime host/kernel | Any signs of host compromise? | Provider + Platform/IR escalation |
| Evidence | Request ID → revision → runtime role → cloud API events | SOC/SRE |

### 28.3. Runbook

1. **Triage:** record incident ID, request IDs, revision/image digest, runtime identity, timestamps, and potentially affected data zones.
2. **Containment:** restrict ingress/egress or disable the risky fetch feature per procedure; immediately narrow role/secret permissions per risk owner.
3. **Preserve evidence:** collect redacted app logs/cloud audits/network activity, IAM policy snapshots, and configuration diffs.
4. **Impact:** correlate actual cloud API calls, accessed objects, KMS/key events, response volumes, and exfil signs; never assume data was taken merely because the role allowed it.
5. **Fix:** validate URLs against allowlists/destinations, restrict redirects, harden egress, narrow workload role, and patch code.
6. **Credential response:** rotate/revoke static secrets if evidence or suspicion of exposure exists; check token session validity per provider, never assuming deleting env invalidates active sessions.
7. **Recovery:** deploy scanned/signed image digest, shift traffic under control; verify behavior against mock endpoints.
8. **Verification:** IAM policy readback, denied-to-unapproved-resource test via policy analyzer/mocks, egress review, logs/alerts, and post-incident data owner approval.

**Never probe real metadata endpoints** or try retrieving access tokens to reproduce SSRF in production. Use a mock server/offline config and IAM analyzer. If platform isolation failure is suspected, coordinate with provider support via secure channels rather than seeking host-root access.

## 29. Incident Drill C — Autoscaling Abuse and Duplicate Job Processing

### 29.1. Hypothetical Context

A public API accepts small document uploads and enqueues PDF processing messages. A malicious client sends many HTTP-valid requests; the autoscaler spins up instances, memory/temp usage climbs, and billing spikes. When the backend times out, queue retries generate the same invoice twice due to a missing idempotency key.

This scenario involves **two distinct failures**: resource/cost abuse and data correctness. Simply raising `max instances` or lowering concurrency fixes neither.

### 29.2. Decomposition

```mermaid
flowchart TD
    R["Request burst / duplicate events"] --> AUTH["Caller auth, per-user quotas, payload limits"]
    AUTH --> QUEUE["Durable queue + dedup/idempotency"]
    QUEUE --> SCALE["Bounded concurrency, autoscaling, timeout"]
    SCALE --> DB["Transactional business operation"]
    DB --> AUD["Cloud billing + app metrics + audit"]
    AUD --> IR["Rate-limit, contain, rollback, recover"]
```

### 29.3. Actions and Criteria

| Risk | Control | Acceptance method |
|---|---|---|
| Request flood | Auth, per-tenant rate limits, gateway/WAF | Mock traffic test stays within thresholds |
| Huge payload/decompression bomb | Max body/file size, recursion limits, streaming | Unit tests reject invalid files |
| Unlimited scale | Max instances/tasks, queue backpressure, quotas | Capacity/budget design review |
| Retry storm | Exponential backoff/jitter, retry budget, DLQ | Offline fault injection |
| Double charge/write | Idempotency key, DB uniqueness/transaction | Same event twice → single business effect |
| Timeout partial commit | Consistent transactional state and retry semantics | Unit/integration tests |
| Cost anomalies | Budget alerts, usage metrics, on-call | Alert drill, never treat budget as hard cap |
| Temp/memory blowup | Limits, cleanup, temp quotas | Controlled local resource tests |

**Live triage:** throttle ingress/triggers per runbook, inspect logs/metrics/cloud billing, preserve affected event IDs, identify which tasks actually committed, reconcile business state, and avoid mass retries while the DB is unstable.

## 30. Compliance, Data Residency, and Infrastructure Audit Rights

### 30.1. Which Evidence Belongs to the Provider vs. Customer?

| Requirement type | Provider evidence | Customer evidence |
|---|---|---|
| Physical access/datacenter | Assurance reports, datacenter controls per contract | Region selection, vendor risk assessment |
| Host patching/hypervisor | Managed service security posture/bulletins | Tracking advisories, version limits, incident escalation |
| Data residency | Region availability and product support | Proper region choice, backup/log/export routes, residency policy |
| Encryption at rest | Managed storage/KMS features | Key policy, access, chosen storage class, rotation |
| Encryption in transit | Managed endpoint/TLS capabilities | Client/server TLS settings, private endpoints, app-to-dependency |
| IAM access review | Identity platform audit primitives | Role bindings, least privilege, periodic review |
| Secrets protection | Secret manager capabilities | Runtime identity grants, rotation, app logging hygiene |
| Business data recovery | Managed DB/storage recovery primitives | RPO/RTO, backup restore drills, data integrity tests |
| Incident notification | Provider contract/support | Detection, impact assessment, reporting duties |

Never assume selecting a region keeps all logs, backups, metrics, or third-party processing inside that region; check service data residency contracts, log sinks, and cross-region replication.

### 30.2. Shared Fate and Responsibilities During Platform Outages

A cloud/provider outage may prevent customers from accessing hosts to fix things, yet customers still need:

- Multi-zone/region architecture when required by RTO/RPO and supported by the product.
- Blast radius isolation by project/account/subscription, IAM, and release units.
- Retry/queue/data correctness when provider APIs return 429/503 or delayed events.
- Ability to redeploy from signed artifacts and IaC into a standby environment.
- Provider support contact procedures, status pages, and escalation paths.
- Separating **provider data recovery capabilities** from **business recovery obligations**.

**Never call "managed backup = tested restore."** Test restoring application data/configurations and verify business integrity.

### 30.3. When Does the Serverless Model Fail to Meet Requirements?

If an application demands full kernel eBPF/syscall-level forensics, host device passthrough, kernel modules, custom privileged daemons, or node-root controls the product does not offer, do not try to bypass it. Select an approved alternative compute model and weigh trade-offs:

- Self-managed Kubernetes/VMs or managed node pools allow host-level control yet add patching and operational duties.
- Specialized sandbox runtimes if high isolation with suitable guest/host telemetry is needed.
- Managed application services with specific limits if minimal host operations are prioritized.
- Platform security review, budget, SLOs, incident readiness, and compliance must jointly approve.

## 31. Pre-Deployment Checklist for Serverless Containers

### 31.1. Responsibility Separation and Platform

- [ ] Exact service identified: Cloud Run, Azure Container Apps, ECS Fargate, EKS Fargate, or other product; never lump under "serverless Kubernetes."
- [ ] Shared responsibility documentation reviewed for the active product/plan/version, with internal owners assigned.
- [ ] Confirmed whether host/node kernel/runtime patching belongs to provider or customer in this deployment.
- [ ] Customer configuration surfaces inventoried: service/task/Pod, IAM, network, storage, CI, logs, scaling.
- [ ] Product limits understood for RuntimeClass, seccomp, rootfs, device passthrough, host access, and monitoring.
- [ ] Plan exists to request host-level evidence via provider support during incidents without promising nonexistent SSH access.
- [ ] Region/data residency/backup routes and logging selected per policy.
- [ ] Owners assigned across App/Release, Platform, Security/IAM, Data, and provider; no unowned controls.
- [ ] Alerts configured for vendor advisories, runtime deprecations, or platform behavior changes.

### 31.2. Image, Supply Chain, and Deployment Configuration

- [ ] Every container image has an owner, verified base image/version, and rebuild policy.
- [ ] SBOM, CVE scan, provenance, and signer trust pass; exceptions have expiration dates.
- [ ] Artifact digest/release ID pinned and effective image verified on revision/task/Pod.
- [ ] Registry push/pull IAM, retention, and auditing designed.
- [ ] No secrets in Dockerfiles, image layers, literal env vars in IaC, or logs.
- [ ] Runtime user/container permissions minimized where supported by product/OS; no unneeded privileged/host paths.
- [ ] CI policy gates check the exact service/task/Pod kind; never implicitly apply Kubernetes policies to PaaS lacking Kubernetes APIs.
- [ ] All revisions/traffic allocations audited; no old vulnerable revisions receiving unintended traffic.
- [ ] Rollback plan verified for exact artifact + configuration + DB schema compatibility.
- [ ] Console/manual changes audited with drift detection against IaC/GitOps.

### 31.3. Identity, Ingress, Egress, and Secrets

- [ ] Deployer, registry pull, runtime identity, and caller identity separated.
- [ ] Runtime identity is not Editor/Admin/cluster-admin by default; object/database/queue permissions minimized.
- [ ] ECS execution role not used as business task role; EKS Pod execution role distinct from workload IAM.
- [ ] Anonymous invoker/public ingress permitted only for approved use cases.
- [ ] App authentication/authorization, object-level access, and tenant isolation tested.
- [ ] TLS/HTTPS/custom domain, gateway/WAF, request validation, and rate limits in place.
- [ ] Egress/VPC routing, firewalls/NSGs/security groups, private endpoints, and DNS reviewed.
- [ ] URL-fetch features enforce SSRF validation and appropriate egress allowlists/proxies; never probe real metadata.
- [ ] Secret manager references, IAM, rotation, expiration, and active versions verified.
- [ ] App does not print `Authorization` headers/cookies/secret values in logs/traces.
- [ ] Runbook ready for issuing new keys/tokens, disabling/revoking, and checking cloud audits.

### 31.4. Data, Resources, and Abuse Protection

- [ ] Temporary filesystem holds no durable business data; persistent output uses suitable storage.
- [ ] App handles instance replacement, retries, crashes, scale-to-zero, cold starts, and graceful shutdown.
- [ ] Idempotency/deduplication implemented for queues/events/HTTP retries with side effects.
- [ ] CPU/memory/concurrency/min/max instances/tasks, timeouts, and quotas sized.
- [ ] Protections against oversized uploads/decompression bombs/temp exhaustion/denial-of-wallet.
- [ ] Cost/billing alerts and incident plan exist for workload abuse.
- [ ] Persistent data has owners, encryption, ACLs, retention, backup/restore, and tested RPO/RTO.
- [ ] Logs, backups, artifacts, and Secret references comply with data residency/privacy.
- [ ] Database transactions/schema migrations do not create destructive rollbacks.
- [ ] Never treat billing alerts as hard cost caps or autoscale as bot defense.

### 31.5. Monitoring, Admission, and Response

- [ ] App structured logs include request ID, revision/digest, runtime identity, and UTC timestamp; no excess PII/secrets.
- [ ] Cloud control-plane IAM/ingress/deploy changes audited with on-call alerts.
- [ ] Metrics track network/service/registry errors, 4xx/5xx, latency, retries, queue backlog, and costs.
- [ ] Limited cloud runtime visibility recorded as `UNKNOWN` or backed by provider assurance; never claim host syscall coverage when absent.
- [ ] Staged/canary rollouts, dry-run/policy checks, and effective config readback active.
- [ ] Negative tests cover anonymous invoke, IAM overprivilege, egress, secret leakage, and duplicate events via lab/mocks.
- [ ] Runbooks ready for accidental public ingress exposure and runtime IAM/SSRF compromise.
- [ ] Procedure preserves evidence before deleting revisions/tasks, prioritizing containment when necessary.
- [ ] Policy exceptions have owners, scope, compensating controls, and deadlines.
- [ ] Security, App, Platform, and Data owners jointly accept documented residual risks.

## 32. Common Misconceptions

**"Managing no servers means there are no servers or kernels."** False. Infrastructure exists and is operated by the provider under contract.

**"The provider automatically patches every CVE in images I build."** False. Container base images, app dependencies, and SBOMs still require rebuild/redeploy by the image owner.

**"Cloud Run, Azure Container Apps, and ECS/EKS Fargate share the same Pod API."** False. Each product has its own control surface and network/identity/runtime semantics.

**"Cloud Run is Kubernetes, so I use `kubectl apply Deployment`."** Not directly; use the product API/CLI provided by the service.

**"ECS Fargate needs no VPC/security group configuration."** False. Networking configuration belongs to the customer within ECS/VPC bounds.

**"EKS Fargate needs no PodSpec or Kubernetes RBAC review."** False. Managed compute does not remove K8s workload configuration responsibilities.

**"Serverless runtime identity automatically authenticates HTTP callers."** False. Caller authorization and runtime cloud API permissions are distinct layers.

**"A service with a public URL means anyone can call it."** Not necessarily; invoker auth, ingress, and app auth still apply. Conversely, a private endpoint does not guarantee object-level authorization.

**"Scale-to-zero means secrets are wiped everywhere."** No; secret stores, logs, request data, and backend storage have separate lifecycles.

**"An instance lives long enough to store user files."** No; instances/tasks can be replaced at any moment per service semantics.

**"Autoscaling always defends better against DDoS."** No. It can inflate costs or exhaust quotas; rate limits and auth are needed.

**"Serverless never runs requests concurrently."** False. Concurrency varies by product/config; apps must be thread-safe and tenant-safe.

**"Queue events are delivered strictly once."** Never assume so; idempotency is the application's responsibility.

**"A revision rollback is always safe."** Not necessarily; it may reintroduce CVEs or break database schema compatibility.

**"Managed Secret Manager guarantees tokens will not appear in logs."** No. An app can print tokens or secret-laden stacktraces itself.

**"No host eBPF logs means no runtime attacks."** No. Many services lack host visibility; app/cloud audits and vendor assurance are needed.

**"Image scanning done means least-privilege IAM is unnecessary."** False. Clean images can still suffer logic bugs/SSRF and abuse broad roles.

**"A billing budget is a hard cost stop."** Not by default; alerts and hard caps are separate features/semantics.

**"No `hostPath` in an ECS task means no path to sensitive data."** No. IAM and networking can still grant access to object storage/DBs.

**"Provider-managed backups mean no restore drills are needed."** No. Business RPO/RTO and data correctness must still be tested.

## 33. Self-Check Questions and Answers

1. Does serverless containers mean no host kernel exists?  
   **No.** Infrastructure still exists, though certain layers are operated by the provider.
2. Why must you identify the exact product before choosing policies?  
   **Because** APIs, IAM, networking, filesystems, runtimes, and inspectable permissions differ.
3. Is a Cloud Run service a customer-managed Kubernetes Deployment?  
   **No.** It is a managed service with its own API.
4. How do ECS Fargate and EKS Fargate differ?  
   **ECS** uses task/service definitions; **EKS** uses Kubernetes Pods/controllers on Fargate compute.
5. When the provider patches the host, who patches a Python dependency with a CVE inside the image?  
   **App/Release** or the image owner.
6. Does a registry allowlist replace signature verification?  
   **No.** The registry is a source; signatures verify artifact identity/trust.
7. How do runtime task role and execution role differ in ECS?  
   **Task role** grants cloud API permissions to the app; **execution role** supports platform task operations.
8. Does a container's managed identity force HTTP callers to log in?  
   **No.** Invocation auth is a separate control.
9. Can a public network endpoint always be invoked anonymously?  
   **No**, check invoker/service auth and app authorization.
10. Does internal-only ingress automatically protect object-level authorization?  
    **No.** Apps must still check tenant/user permissions.
11. Can an EKS Fargate Pod skip ServiceAccount/RBAC review?  
    **No.** Kubernetes workload identity and cloud IAM remain essential.
12. Why should important outputs not be kept in `/tmp`?  
    **Because** temporary filesystems lack durability across instance/task loss.
13. Is Cloud Run's writable filesystem always a durable disk?  
    **No.** It can be memory-backed/ephemeral; consult service docs.
14. Does scale-to-zero erase state in external databases?  
    **No.** Data outside the instance has its own lifecycle.
15. Why can autoscaling increase cost risk?  
    **Because** request floods can trigger launching more instances/tasks.
16. What types of bugs does concurrency cause?  
    **Races**, shared mutable state, tenant data mix-ups, and memory pressure.
17. Why do retries need an idempotency key?  
    **Because** the same operation can be delivered/processed multiple times.
18. How do you distinguish CI image PASS from service config security PASS?  
    **Two separate gates:** artifact vs. runtime configuration, IAM, network, and secrets.
19. If app logs contain tokens, who leads remediation?  
    **App/SRE** together with Security/IAM coordinating rotation/revocation.
20. Does SSRF require host escape to call cloud APIs?  
    **No**, if workload identity/network permits the call.
21. What happens if an old service revision still receives traffic after patching?  
    **Old risks persist** and it may continue using old configs/credentials.
22. Why is `kubectl describe pod` not the default tool for Cloud Run/ACA?  
    **Because** you do not directly manage a Kubernetes Pod API for those products.
23. Why should you not assume installing a host eBPF daemon on a managed app service?  
    **Because** host-root/DaemonSet access is usually unavailable; alternative telemetry is needed.
24. Can cloud audit logs completely replace app logs?  
    **No.** Audits show API/config calls, not full business auth/process behavior.
25. Does an egress policy stop every SSRF against managed APIs?  
    **Not necessarily**, depending on routing, identity, and application validation.
26. When a cloud provider publishes a host advisory, what remains for the customer?  
    **Assessing product impact, config/versions, compliance, incident communications**, and app-level risk.
27. Who owns compliance host audits vs. business data restores?  
    **Provider** supplies host assurance; **data/app owner** manages business-required restores.
28. Should you stress-test a Cloud Run public URL just to observe autoscaling?  
    **No**, use a quota/budget-approved lab or offline mocks.
29. When an IAM role is overly broad, who decides risk acceptance?  
    **IAM/Security together with the service/data owner** per process; the provider does not choose permissions.
30. When is a release considered security-ready?  
    **When** supply chain, identity, ingress/egress, secrets, data, quotas, telemetry, rollout, and recovery all have evidence.

## 34. References and Conclusion

The following pages are **official reference points**; before deploying to production, verify against the exact **platform, edition, region, OS, and documentation version**. Product documentation may rename API fields/flags and defaults over time.

### 34.1. Google Cloud Run and Shared Responsibility

- [Google Cloud Run — Documentation](https://cloud.google.com/run/docs) — Services, jobs, containers, and scaling.
- [Cloud Run — Security Overview](https://cloud.google.com/run/docs/securing/security) — Security controls and product scope.
- [Cloud Run — Service Identity](https://cloud.google.com/run/docs/securing/service-identity) — Runtime identity used to call APIs.
- [Cloud Run — Authentication](https://cloud.google.com/run/docs/authenticating/overview) — Caller and service-to-service authentication.
- [Cloud Run — Container Runtime Contract](https://cloud.google.com/run/docs/container-contract) — Port, lifecycle, filesystem, and execution semantics.
- [Google Cloud — Shared Responsibility and Shared Fate](https://cloud.google.com/architecture/framework/security/shared-responsibility-shared-fate) — Customer/provider responsibilities.

### 34.2. Microsoft Azure Container Apps

- [Azure Container Apps — Overview](https://learn.microsoft.com/en-us/azure/container-apps/overview) — Managed environments, apps, and jobs.
- [Azure Container Apps — Security](https://learn.microsoft.com/en-us/azure/container-apps/security) — ACA security concepts.
- [Azure Container Apps — Networking](https://learn.microsoft.com/en-us/azure/container-apps/networking) — Ingress/egress, virtual network integration.
- [Azure Container Apps — Authentication](https://learn.microsoft.com/en-us/azure/container-apps/authentication) — Platform auth and caller controls.
- [Azure — Shared Responsibility](https://learn.microsoft.com/en-us/azure/security/fundamentals/shared-responsibility) — Provider/customer responsibility foundation.

### 34.3. Amazon ECS/EKS Fargate

- [AWS Fargate — Introduction](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/AWS_Fargate.html) — Managed compute for containers.
- [Amazon ECS — Task Definitions](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/task_definitions.html) — Task identity/containers/resources/volumes.
- [Amazon ECS — Task IAM Role](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/task-iam-roles.html) — App runtime permissions.
- [Amazon ECS — Task Execution IAM Role](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/task_execution_IAM_role.html) — Permissions supporting ECS task lifecycle.
- [Amazon EKS — AWS Fargate](https://docs.aws.amazon.com/eks/latest/userguide/fargate.html) — Kubernetes Pods with Fargate compute.
- [AWS — Shared Responsibility Model](https://aws.amazon.com/compliance/shared-responsibility-model/) — Cloud responsibility boundaries.

### 34.4. General Standards and Kubernetes Controls

- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — Privileged/Baseline/Restricted for Kubernetes APIs.
- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/) — Kubernetes identity separate from cloud IAM.
- [Kubernetes — NetworkPolicy](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — Applies only when the product provides supported Kubernetes/CNI.
- [OCI Image Specification](https://github.com/opencontainers/image-spec) — Image digests and OCI artifacts.
- [Sigstore Documentation](https://docs.sigstore.dev/) — Signing/provenance verification.
- [NIST SP 800-190](https://csrc.nist.gov/pubs/sp/800/190/final) — Application Container Security Guide.
- [OWASP Kubernetes Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Kubernetes_Security_Cheat_Sheet.html) — Defense in depth for Kubernetes workloads.

### 34.5. Post-Course Practical Exercise

Choose **one simulated service** among Cloud Run, Azure Container Apps, ECS Fargate, or EKS Fargate and complete this form:

```text
Service / platform / region: ...
Owner / reviewer: ...
Image digest, SBOM, signature gate: ...
Deploy/runtime/pull/caller identities: ...
Ingress and app authorization: ...
Egress/SSRF and network architecture: ...
Secrets references and rotation: ...
Persistent data and RPO/RTO: ...
CPU, memory, concurrency, timeouts, max scale: ...
Logging, audit, on-call and cost alerts: ...
Provider-managed responsibilities: ...
Customer-managed responsibilities: ...
Unverified controls / exceptions: ...
Safe test evidence (local, dry-run, read-only cloud): ...
Release decision: APPROVE / BLOCK / CONDITIONAL
```

**Passing criterion:** the form identifies **who controls each surface**, cites evidence/config in the product's exact API, never guesses "serverless guarantees it," never demands unsupported host access, and includes no real credentials/data in the lab exercise.

**Remember:** Serverless container providers reduce host/compute management overhead, **without transferring responsibility for source code, images/SBOMs, IAM, public ingress, egress, secrets, data, concurrency, cost, and recovery**. A service is safely accepted when **shared responsibility is defined per real product, artifacts carry provenance, permissions are scoped, deployments are verified, logs and runbooks are ready, and every UNKNOWN gap has an assigned owner**.
