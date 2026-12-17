# Identifying Assets to Protect and Sensitive Data

In container security, the first question of threat modeling is not “which technique will an attacker use?”, but rather **“what is of value, where is it located, who is allowed to use it, and what are the consequences if it is accessed, modified, or disrupted?”**. Answering these questions clearly helps DevSecOps teams allocate effort appropriately across image security, CI/CD pipelines, registries, Pods/Kubernetes, and the application runtime environment.

This lesson belongs to the **Threat Modeling** chapter of the **DEVSECOPS_CONTAINER_SECURITY** module. Its scope spans the container lifecycle from build and distribution to runtime, focusing on identifying **assets to protect**, **sensitive data**, **data paths**, **trust boundaries**, and **protection priorities**. Controls such as vulnerability scanning, SBOMs, privilege restrictions, secrets, and runtime observability are treated as sources of information or related controls; this step does not replace analyzing attack scenarios and designing detailed controls in subsequent lessons.

## Learning Objectives

After completing this lesson, learners will be able to:

1. Distinguish between an asset, sensitive data, an authentication secret, an identity, and a trust boundary.
2. Inventory assets across the stages: source → build → registry → deploy → runtime → backup/revocation.
3. Identify storage locations, transmission paths, authorized components, and the lifecycle of each data type.
4. Classify sensitivity levels and assess impact in terms of confidentiality, integrity, availability, and provenance verification.
5. Create an **asset register** with owners and evidence, sufficient to serve as input for threat analysis and control selection.

## 1. Foundation: Which Assets Actually Need Protection?

An **asset** is anything whose loss, unauthorized reading, modification, or unavailability would cause harm to the application, organization, or users. Assets can be data, source code, artifacts, identities, configurations, access permissions, infrastructure, as well as service recoverability.

**Sensitive data** is a subset of data requiring access control or special handling because disclosure, modification, or misuse would cause harm. A **secret** is a special type of sensitive data used for authentication or authorization, such as tokens, passwords, API keys, and private keys. Not every asset is sensitive data: a public image still requires **integrity** protection to prevent replacement; an ordering service still requires **availability** protection even if its input data contains no secrets.

Examples:

| Object | Is an asset? | Can it be sensitive data? | Primary concern |
| --- | --- | --- | --- |
| Application source code | Yes | Yes, if internal code or containing business information | Logic leakage, code tampering, backdoor insertion |
| Built image | Yes | Potentially, if internal files are packaged or structural information is exposed | Provenance, integrity, vulnerable components |
| Image or artifact signing key | Yes | **Yes, very high level** | Spoofing artifact provenance |
| Public registry | Yes | Metadata or private images may be sensitive | Pushing/deleting/overwriting artifacts, distribution disruption |
| Customer personal data | Yes | **Yes** | Disclosure, tampering, retention beyond expiration |
| Pod ServiceAccount | Yes | The token bound to the identity is sensitive | Privilege escalation if the token leaks or permissions are overly broad |
| Application logs | Yes | May contain IPs, emails, tokens, request payloads | Unauthorized access, retention, forensic investigation support |
| Workload execution capacity | Yes | Not necessarily | Service outage, resource exhaustion, loss of availability |

### 1.1. Setting Security Objectives for Each Asset

Do not assign a generic “critical” label to every asset. Record consequences according to these attributes:

- **Confidentiality:** who must not read it? For example, leaking a registry access token allows pulling private images.
- **Integrity:** who must not modify it? For example, an image replaced in the registry leads to deploying malicious code, even if the image contains no secret data.
- **Availability:** must the asset be present at the right time? For example, an unavailable registry or DNS causes autoscaling/image pulls to fail.
- **Authenticity/Provenance:** how do we know who created or approved an artifact? A digest helps verify content; signatures and provenance can add origin verification if checked against an appropriate trust policy.
- **Auditability/Recoverability:** are there sufficient logs, backups, and reconciliation capabilities to identify incidents and restore accurately?

Two assets that are both plain text files may have different objectives: a billing configuration file must prioritize **integrity**, whereas a customer database backup typically requires protecting **confidentiality, integrity, and recoverability** simultaneously.

## 2. Defining Scope and Boundaries Before Inventorying

Before listing assets, define the **system being modeled**: a containerized application, a namespace, a cluster, a release pipeline, or an entire platform. A narrow scope can be executed quickly, but external services the system depends on must be explicitly documented.

For an application deployed to Kubernetes, a practical scope typically includes:

| Stage / zone | Where assets may reside | Questions to ask |
| --- | --- | --- |
| Design and source | Developer workstations, Git repositories, package managers, IaC configs | Who can view/edit code? Are there secrets in commit history or sample files? |
| Build and testing | CI runners, build context, cache, intermediate artifacts, CI logs | What permissions does the runner have? Is data or a secret baked into layers or printed in logs? |
| Distribution | Container registry, tags, digests, signatures, SBOM, provenance | Who can push, pull, delete? What permission scope do robot accounts have? |
| Deployment declaration | GitOps repo, Helm values, manifests, admission, Kubernetes API | Who can change the image, ServiceAccount, volumes, and security context? |
| Runtime | Pods, container filesystem, memory, network, nodes, volumes, secrets | Which workload can access which data? Does it have access to the node or API? |
| Observability and recovery | Logs/traces/metrics, object storage, backups, snapshots, alerting systems | Are payloads or tokens exposed in telemetry? Who can download backups? |

A **trust boundary** is a point where administrative authority, identity, or trust assumptions change. Typical examples include developer to CI, CI to registry, registry to cluster, Internet to ingress, Pod to database, Pod to Kubernetes API, and application to a third-party logging system. Each time data crosses such a boundary is a point to document: who authenticates, whether it is encrypted in transit, whether integrity is verified, and whether it is logged or cached.

The following diagram is only an example; in a specific system, actual paths must be verified against configurations and accountable owners:

~~~mermaid
flowchart LR
    DEV["Developer / Git"] --> CI["CI runner / build"]
    CI --> REG["Container registry"]
    REG --> K8S["Cluster / admission"]
    K8S --> APP["Pod: shop-api"]
    USER["User"] --> IN["Ingress / API gateway"]
    IN --> APP
    APP --> DB["Database"]
    APP --> PAY["Payment API"]
    APP --> LOG["Log / trace backend"]
    K8S --> SEC["Kubernetes Secret / identity"]
    SEC --> APP
    classDef boundary stroke-dasharray: 5 5,stroke-width:2px
    class CI,REG,K8S,APP boundary
~~~

Note: the **image registry**, **customer data in the database**, **Kubernetes Secrets**, and **log backend** may be administered by different teams. Sharing the same cluster does not imply the same trust level or the same access permissions.

## 3. Asset Categories Across the Container Lifecycle

### 3.1. Software Supply Chain Assets

1. **Source code and dependencies:** code, Dockerfiles, build scripts, package lockfiles, base images, internal packages. Inventory repositories, release branches, dependency sources, and who has merge permissions.
2. **Build system:** CI runners, pipeline identities, caches, logs, intermediate artifacts, configuration variables, permissions to call the registry and deployment systems. A build runner can bridge multiple trust zones, so its permissions warrant particular attention.
3. **Images and metadata:** image layers, manifests, digests, tags, SBOMs, vulnerability reports, attestations/provenance, signatures. These artifacts support integrity control and origin traceability; some metadata also reveals internal package names, build paths, or system structure.
4. **Release credentials:** registry push tokens, CI credentials, signing keys, certificates, OIDC identities, and release permissions. Secret values require strict control; **principals and permission scopes** must also be modeled as assets.

Common pitfall: **image tags can be reassigned** depending on registry configuration. A **digest** identifies artifact content for verification, but a digest alone does not prove authorship or image safety. It is necessary to know who is permitted to publish that digest and what evidence the deployment system trusts.

### 3.2. Orchestration Platform and Runtime Assets

- **Control plane:** Kubernetes API, etcd, admission webhooks, RBAC configurations, policies, and audit logs. These are control points capable of affecting many workloads.
- **Workload identity:** ServiceAccounts, tokens issued to Pods, workload identities federated with cloud IAM, operator/controller accounts. The ability to call the Kubernetes API or cloud services depends on actual granted permissions, not merely the ServiceAccount name.
- **Deployment configuration:** Deployments, Pod specs, StatefulSets, Jobs/CronJobs, Helm values, Kustomize patches, ConfigMaps, Secrets, network policies, volumes, and security contexts. Misconfigurations can expose both data and access permissions.
- **Node and runtime:** host machines, kubelet, container runtime, kernel, namespaces, cgroups, host filesystem, runtime sockets, local volumes. If a workload is granted excessive privileges, the blast radius can extend beyond the container.
- **Network paths:** Ingress/Gateway, Services, egress, DNS, service mesh, internal and external endpoints. Declaring where data is sent helps detect traffic toward unauthorized recipients.

**ConfigMaps are not designed to hold secrets.** Kubernetes Secrets are intended for storing sensitive data, but values in data fields are typically only base64-encoded when rendered as YAML; **base64 is not encryption**. Actual protection depends on RBAC, Secret encryption at rest in etcd, Pod/node access, backups, and logs.

### 3.3. Business Assets and Data During Application Execution

Do not stop at “we have protected the Pod”. A Pod is merely where business data is processed. You must identify:

- **Input data:** account details, orders, emails, addresses, identifiers, uploaded files, webhook payloads.
- **In-process data:** billing calculation results, user permissions, temporary records, caches, sessions, queues, data residing in memory.
- **Stored data:** databases, persistent volumes, object storage, snapshots, backups, analytical replicas.
- **Output data:** API responses, reports, logs, traces, events, email notifications, CSV exports.
- **Service delivery capability:** ability to place orders, confirm payments, recover from incidents, and maintain SLAs/SLOs.

Data can exist **at rest** (stored), **in transit** (being transmitted), or **in use** (processed in memory/processes). A piece of sensitive data often passes through multiple states: received at an API, decrypted in a process, written to a database, emitted to logs/traces, replicated into backups. Protecting only the database is insufficient.

## 4. Identifying and Classifying Sensitive Data

Classification determines **who may access data, where it may be copied, how long it must be retained, and the consequences of a breach**. Use your organization's classification scheme if one exists; below is a practical template, not a legal standard applicable to every entity.

| Reference level | Example in container systems | How to interpret during modeling |
| --- | --- | --- |
| **Public** | Published API documentation, publicly released images | Content need not be kept confidential, but integrity and provenance must still be protected |
| **Internal** | Namespace names, service diagrams, some telemetry, operational docs | Viewable only by authorized people/teams; when combined, may reveal topology |
| **Confidential** | Unpublished source code, customer profiles, order data, backups, internal security reports | Leakage or modification can impact customers and operations |
| **Strictly Restricted** | Private keys, high-privilege tokens, production credentials, highly sensitive identity data | Minimal scope of authorized people and workloads; requires strict lifecycle control |

Classification does not rely solely on **format** or **filename**. A random string could be a token; a **config.json** file could contain passwords; a seemingly “harmless” log could contain presigned URLs, Authorization headers, or IP addresses tied to users. Conversely, a public hostname may not need to be marked “confidential”, though it remains useful information for architecture inventory.

### 4.1. Data Categories to Review Deliberately

| Category | Common locations | Identification indicators / questions |
| --- | --- | --- |
| **Credentials and keys** | Secret stores, CI variables, env, volume mounts, config files, shell history | Does it grant access? Can it be revoked/rotated? |
| **Personal data** | Requests/responses, databases, logs, analytics, exports, backups | Is it directly or indirectly linked to an individual? |
| **Financial/business data** | Orders, billing, payment callbacks, queues, events | How would disclosure or tampering affect transactions? |
| **Internal system data** | SBOMs, manifests, internal endpoints, traces, error stacks | Does it reveal versions, structure, permissions, or exploitable weaknesses? |
| **Operational and investigative data** | Audit logs, alerts, snapshots, incident artifacts | Who can view, modify, or delete evidence? Does it contain user data? |

**Important rule:** classify by **context and combinability**. A standalone request ID may carry low sensitivity; combining a request ID with a trace containing email and payload can re-identify a user. Examine the data flow and final recipients, not just isolated fields.

### 4.2. Distinguishing Secrets, Secret References, and Identity Permissions

In a Pod spec, declaring the **name** of a Kubernetes Secret or a **key** name within a Secret does not automatically disclose the secret value. However, that name can still reveal internal structure and should be treated as metadata. Permission to read Secrets or create Pods using Secrets in the same namespace, depending on RBAC and enforced policies, is also a risk that must be evaluated.

A ServiceAccount may not contain a visible “password” in a configuration file, yet when its token or associated permissions are abused, the impact can exceed that of leaking an ordinary configuration. Inventory separately: **(1) identity, (2) credentials, (3) granted permissions, (4) where those permissions can be used**.

## 5. Seven-Step Process for Building an Asset Inventory

### Step 1 — Define Scope and Confirm Accountable Owners

Record the application/namespace name, cluster/environment, pipeline, registry, database, external systems, and administrative parties. Identify the **asset owner** (business/security accountability) and **technical custodian** (operational management of controls); these two roles may differ. If an owner cannot yet be confirmed, record “unconfirmed” along with a follow-up item rather than guessing.

### Step 2 — Enumerate Assets Using Multiple Evidence Sources

Selectively inspect source/Dockerfiles, CI configurations, registries, manifests/IaC, RBAC, secret managers, database catalogs, API diagrams, and telemetry configurations. Cross-check with operators to uncover “out-of-sight” assets such as backups, test environments, log exports, self-hosted runners, or expired-retention artifacts.

Prioritize **metadata over actual secret values**. For example, you need to know which secret name an application references, who owns it, and how it is rotated; there is no need to copy real passwords into the inventory table.

### Step 3 — Map Data Flows and Copies

For each flow, record **source → processing → destination**, data type, protocol/channel, executing identity, temporary storage locations, receiving environment, and trust boundaries. Do not overlook secondary flows: retry queues, dead-letter queues, caches, logs, traces, reports, backups, and customer support tools.

Every copy expands the exposure surface. If an API masks personal data in responses while logs record the raw request body, the data still has another leakage path.

### Step 4 — Classify Sensitivity and Security Objectives

Determine the classification level; record separate consequences for confidentiality, integrity, availability, and provenance. State explicit control requirements such as “only workload X may read”, “only the release pipeline may push”, “must recover within the defined timeframe”. Avoid vague descriptions like “high security”.

### Step 5 — Record Identities, Permissions, and Trust Boundaries

For each asset, identify the **principals** (users, robot accounts, ServiceAccounts, controllers, or external services) authorized to read/write/delete/deploy. Document boundaries between tenants, namespaces, clusters, cloud accounts, providers, and production/staging environments. A namespace is a useful organizational and authorization unit, **not an absolute security barrier** when cluster/node permissions are misconfigured.

### Step 6 — Assess Impact, Priorities, and Gaps

Ask: how many users/workloads are affected if this asset leaks? Does it grant access to pivot into other clusters or environments? Can it be detected, revoked, recovered, or rotated? Does it contain data subject to internal policy or applicable regulations? Flag areas lacking evidence rather than assuming they are safe.

### Step 7 — Verify and Maintain the Inventory

Reconcile the inventory against deployed manifests, pipelines, effective permissions, and owners; sign off on unresolved items. Update whenever new data, secrets, image sources, workload identities, vendors, or log export paths are added; also integrate reviews into architecture change and incident response processes.

## 6. Ready-to-Use Asset Register Template

A useful table must answer: **“where is the asset, who is accountable, who has access, which boundaries does it cross, which risks take priority, and where is the evidence?”**

| Field | Meaning |
| --- | --- |
| ID / Name | Stable identifier for cross-referencing across threat models, backlogs, and incidents |
| Owner / Custodian | Business owner and technical point of contact |
| Stage / Location | Build, registry, deployment, runtime, storage, telemetry, backup; specify environment |
| Type & Classification | Image, secret, identity, business data, log, etc., and sensitivity level |
| Security Impact | Consequences of losing confidentiality, integrity, availability, or provenance |
| Flows & Boundaries | Source, destination, protocol, where data is copied / administrative authority changes |
| Authorized Principals | User groups, ServiceAccounts, pipelines, vendors, and read/write/delete permissions |
| Controls / Gaps | Existing mechanisms and unverified items |
| Lifecycle | When created, used, rotated, retained, revoked, and deleted |
| Evidence / Verification Date | Manifests, redacted configurations, architecture docs, review outcomes |

**Condensed example for a hypothetical system:**

| ID | Asset | Sensitivity | Owner | Location & Boundaries | Primary Consequence |
| --- | --- | --- | --- | --- | --- |
| A-01 | Registry push identity | Strictly Restricted | Platform team | CI → registry | Unauthorized party pushes forged images or disrupts releases |
| A-02 | `shop-api` image and approved digest | Internal | App/Release team | Registry → cluster | Running wrong or unapproved code |
| A-03 | DB credential for `shop-api` | Strictly Restricted | Data/Platform team | Secret store → Pod → database | Data access exceeding application permissions |
| A-04 | Customer profiles and orders | Confidential | Product/Data team | API → Pod → DB → backup | Leakage/tampering of business data |
| A-05 | `shop-api` ServiceAccount | Internal; token is confidential | Platform team | Pod → Kubernetes API (if used) | API privilege abuse if token leaks or RBAC is overly broad |
| A-06 | `shop-api` logs/traces | Confidential if containing user data | SRE/App team | Pod → telemetry backend | Exposure of requests, personal data, or authentication artifacts |

Classification levels and owners in this table are **illustrative assumptions**, not verified assessments of a real system. The inventory table should not contain actual passwords, tokens, or private keys; store only **safe references** and necessary metadata.

## 7. Places Where Sensitive Data Is Easily Overlooked in Containers

### 7.1. Build Context and Image Layers

An overly broad copy instruction in a Dockerfile can pull internal configuration files or secrets into the build context, image, or cache. If a secret is written into one layer and deleted in a subsequent layer, the old layer's contents may still persist in the artifact. A **.dockerignore** file helps limit the build context but does not replace secret management. **Build ARGs** are also unsuitable for holding credentials: values may appear in metadata or logs depending on how the build runs.

**Assets to record:** build context paths, images/layers/caches, accounts with cache access, base image sources, files eligible to be copied, CI-provided secrets, and artifact export permissions. When secrets are needed during build, use the build system's proper secret mount mechanism, avoid writing to layers, and verify whether scripts print secrets to logs.

### 7.2. Registry, SBOM, and Publishing Metadata

Registries may store private images, mutable tags, artifact details, or detailed metadata. SBOMs are useful for package inventory and vulnerability analysis, yet can reveal internal component names, dependency structures, or paths. Provenance can record build details, repositories, or runners. **Classify and restrict viewing permissions based on actual content**, rather than assuming every SBOM is secret or every SBOM is safe to publish publicly.

**Assets to record:** image repositories, pull/push/delete permissions, digests and image pinning policies, signatures, signing keys/identities, SBOMs, provenance, retention, replication copies, and audit logs.

### 7.3. Manifests, Environment, and Volumes

Hardcoding plaintext passwords in manifests, Helm values, or environment variables easily causes secrets to be stored in Git, deployment histories, tool outputs, or logs. Referencing via **secretKeyRef** avoids putting plaintext values in manifests, yet **the secret is still injected into the process environment** when the Pod runs and can leak through application errors, debug dumps, or improper read permissions. Mounting Secrets as volumes also requires controlling readers and lifecycle.

Beyond Secrets, inventory PersistentVolumeClaims, hostPath mounts, runtime sockets, projected ServiceAccount tokens, and temporary files. In particular, access to container runtime sockets or the host filesystem can expand impact beyond the Pod scope.

### 7.4. Runtime, Network, and Telemetry

Sensitive data can appear in HTTP headers, request bodies, memory dumps, `/tmp`, queues, caches, stdout/stderr logs, trace attributes, APM systems, and exports. Telemetry may be sent to a different account or provider; that constitutes a **new trust boundary**.

Ask: does the application log raw Authorization headers; does it put PII into metric labels causing wide replication; who reads production logs; how long is data retained; do alerts and incident tickets attach real payloads?

### 7.5. Backups, Test Environments, and Residual Data

Database copies, volume snapshots, incident exports, and data reused in staging environments often have different permission scopes than production. A rotated secret may not have disappeared from logs, old images, CI caches, or backups. Inventorying must include **retention, copying, restore testing, and deletion/revocation**.

## 8. End-to-End Scenario: `shop-api` Application on Kubernetes

**Assumptions:** a development team has a pipeline that builds an image from Git and pushes it to a registry; a Kubernetes cluster runs the **shop-api** Deployment in the **demo** namespace. The application receives orders via Ingress, reads/writes PostgreSQL, calls an external payment gateway, and ships logs to a centralized system. All names and values below are illustrative examples.

Sample simplified manifest for **reading and identifying assets**, not representing a complete production configuration:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: shop-api
  namespace: demo
spec:
  replicas: 2
  selector:
    matchLabels:
      app: shop-api
  template:
    metadata:
      labels:
        app: shop-api
    spec:
      serviceAccountName: shop-api
      containers:
        - name: api
          image: registry.example.test/shop/api:v1.4.2
          env:
            - name: DB_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: shop-db
                  key: password
            - name: PAYMENT_API_ENDPOINT
              value: https://payments.example.test/api
          ports:
            - containerPort: 8080
~~~

From this sample, **at least** the following objects can be identified: registry and image reference; Deployment/Pod; ServiceAccount **shop-api**; Secret **shop-db** (reference only, value unknown); database connection details; external payment endpoint; HTTP traffic on port 8080. The manifest **does not yet reveal** who owns each asset, what RBAC permissions the ServiceAccount holds, whether the Pod emits logs containing PII, where the DB resides, or where backups go. These gaps must be verified with other evidence.

| Flow | Moving assets | Trust boundary | Questions to verify |
| --- | --- | --- | --- |
| Git → CI → registry | Source, artifacts, build identity, push credential | Developer/CI/registry permissions | Who authorizes releases and modifies image references? |
| Registry → cluster | Image, digest, provenance info | Distribution infra → runtime environment | Are digest pinning / artifact verification policies enforced? |
| Ingress → `shop-api` | Login sessions, order requests, PII | External network → workload | Which data is authenticated, processed, and logged? |
| `shop-api` → PostgreSQL | Database credential, profiles, orders | Pod → datastore | Does the application identity have least-privilege permissions? |
| `shop-api` → Payment API | Connection token, transaction data | Workload → external provider | Which fields are sent, are they necessary, and are they protected in transit? |
| `shop-api` → logging/backup | Events, traces, copied data | Runtime → operational/storage systems | Is sensitive data filtered, access restricted, and retention bounded? |

### Turning Inventory Results into Testable Risk Statements

You do not need to guess a specific exploit technique to see which assets matter. For each asset, use the structure: **“If [an unauthorized person/process] can [read/modify/delete/use] [asset] at [boundary], then [consequence].”**

1. If the pipeline identity is misused to **push an image** to the production repository, an attacker could cause the cluster to receive an unapproved artifact. Verify push permission scopes and how workloads select/verify artifacts.
2. If another Pod or identity can read the **DB credential**, order data could be accessed beyond application privileges. Verify where the secret is stored, who can read it, database permissions, and rotation procedures.
3. If the log backend records raw **request bodies** and many teams have read access, PII could leak via observability channels rather than the database. Check logging policies, redaction, and retention.
4. If the `shop-api` **ServiceAccount token** is mounted even though the application does not need the Kubernetes API, a process compromise could open an additional API access path depending on RBAC. Verify API usage requirements, token mount settings, and effective permissions.

These are **conditional hypotheses** for prioritizing investigation; conclude that a vulnerability exists only after verifying against actual configuration and behavior.

## 9. Lab Exercise: Inventorying Without Copying Real Secrets

**Context:** use the sample manifest in section 8 or an authorized lab namespace. The goal is to collect **resource names, references, and permissions**, without dumping Secret values, dumping process environments, or copying customer data.

### Part A — List Assets from the Manifest

Read the manifest and fill in at least seven items: source/pipeline (if no data is available yet, record “to be verified”); image/registry; Deployment; ServiceAccount; Secret reference; database; Payment API; log backend. Tag which items are **data**, which are **identities/permissions**, and which are **artifacts/infrastructure**.

Record unanswered questions, such as: “Does the registry lock tags?”, “What Secret read permissions does the ServiceAccount have?”, “Does PII enter logs?”. Do not assume answers.

### Part B — Safely Inspect Metadata in an Authorized Environment

The following commands only retrieve resource names, image references, and Secret types; run them only when authorized for the corresponding namespace. They **do not print Secret values**:

~~~bash
# View workload names and declared images.
kubectl -n demo get deployments \
  -o custom-columns=NAME:.metadata.name,IMAGE:.spec.template.spec.containers[*].image

# View existing ServiceAccount names.
kubectl -n demo get serviceaccounts

# View Secret names and types without fetching the data field.
kubectl -n demo get secrets \
  -o custom-columns=NAME:.metadata.name,TYPE:.type

# View the ServiceAccount referenced in the Deployment template.
kubectl -n demo get deployment shop-api \
  -o jsonpath='{.spec.template.spec.serviceAccountName}'
~~~

Listing commands provide **partial evidence**; they do not prove Secrets are secure or RBAC is least-privilege. Inventory outputs can still be sensitive metadata; store them in an authorized location and share only on a need-to-know basis. If your organization does not grant access to real resources, perform this on the sample manifest.

### Part C — Complete the Asset Register

Copy the template table below into your own lab document following your class/team workflow, **without placing real secrets in your submission**:

| ID | Asset | Type / Sensitivity | Owner | Where It Exists | Flows & Authorized Access | Primary Consequence | Evidence / Missing Information |
| --- | --- | --- | --- | --- | --- | --- | --- |
| LAB-01 | `shop-api` image | Artifact / Internal | To be verified | Registry → cluster | CI push; cluster pull (to be verified) | Artifact tampered with | Manifest has image tag; digest/signature unclear |
| LAB-02 | `shop-db` reference | Secret / Strictly Restricted | To be verified | Kubernetes Secret → Pod | `shop-api` reads password | DB access exposed | Has secretKeyRef; RBAC/rotation unclear |
| LAB-03 | ... | ... | ... | ... | ... | ... | ... |

**Deliverable requirements:** at least 7 assets, 4 data flows, 3 trust boundaries, 3 “to be verified” items, and 2 consequence statements following the “If… then…” template. A neat table lacking owners, flows, and evidence is still insufficient for threat modeling.

## 10. Prioritizing Assets to Prepare for Threat Analysis

The most sensitive asset is not necessarily the one to address first: consider **reachability**, **privilege level**, **blast radius**, and **recoverability**. Below is a qualitative framework for ordering verification items, not a formal risk-scoring formula:

| Priority | Typical situation | Why attention is needed |
| --- | --- | --- |
| **Critical** | Production signing keys, broad registry push permissions, cluster-privileged tokens, broadly downloadable PII backups | Can cause loss of supply chain control or large-scale data exposure |
| **High** | Shared DB credentials, logs containing PII with too many viewers, privileged workloads | Impacts data or enables lateral movement to other resources |
| **Medium** | Internal metadata exposing topology, uninventoried staging artifacts, missing owners | Aids chained attacks or hinders detection/response |
| **Monitor** | Verified public documentation, non-sensitive data with small blast radius | Still requires integrity protection and change monitoring |

Priority **must adjust by environment**. A read-only token for a sandbox namespace differs vastly from a token able to modify cluster resources. A log with only a request ID differs from a log recording access tokens and account numbers. When permissions or readers are unknown, explicitly note **“unverified — priority may change”**.

Once assets are identified, the team can map them to follow-on controls: Dockerfile hardening and build secrets for build sources; vulnerability scanning/SBOM/provenance for artifacts; access control and signing/verification for registries; RBAC, admission, Pod security, Linux capabilities, and seccomp for runtime; egress control, data protection, and monitoring/anomaly detection for network paths and runtime activity. **Do not pick controls merely because a tool is available**; first determine which asset and security failure is being mitigated.

## 11. Common Mistakes and Self-Check

| Mistake | How to fix during threat modeling |
| --- | --- |
| “Data only lives in the database.” | Trace paths from input, memory, queues, and logs through to backups and exports. |
| “Putting a password in a Kubernetes Secret encrypts it securely.” | Distinguish base64 from encryption; verify RBAC, encryption at rest, Pod permissions, and backups. |
| “The image contains no PII so it needs no protection.” | Protect image integrity, provenance, and release permissions. |
| “Tags with the same name always point to the same content.” | Record digests and artifact verification workflows; tags can change. |
| “Namespaces are enough to isolate all assets.” | Consider cluster/node permissions, shared volumes, network, and cross-namespace principals. |
| “If a secret isn't in Git, it isn't leaked.” | Inspect CI logs, build layers/caches, runtime env, telemetry, and snapshots. |
| “Asset ownership is obvious.” | Record owner/custodian and require confirmation; missing ownership is a governance gap. |
| “Having an inventory means the threat model is complete.” | Inventory is only an input; continue analyzing actors, attack paths, exploit conditions, and controls. |

**Self-check questions:**

1. Why is a public image still a security asset?  
   **Hint:** impacts on integrity, provenance, and deployment availability.
2. Is a Secret name in a manifest equivalent to the secret value?  
   **Answer:** no; however, the name is metadata and permissions to retrieve the value must still be inventoried.
3. If an application masks PII in API responses, what other leakage paths need checking?  
   **Hint:** logs, traces, caches, databases, backups, exports, investigation tickets.
4. Why must ServiceAccount, token, and RBAC be recorded separately?  
   **Answer:** identity, credentials, and granted permissions are distinct factors; consequences depend on effective permission scope.
5. What is missing if an inventory table only lists asset names and sensitivity?  
   **Answer:** at minimum owner, location, flows, authorized principals, impact, boundaries, and evidence.

## 12. Completion Criteria and Handover to the Next Analysis Step

Asset identification can be considered sufficient to **begin** threat analysis when it meets these criteria:

- System scope is agreed upon and out-of-scope dependencies are explicitly listed.
- An inventory exists covering images, pipelines, registries, identities, configurations, business data, runtime, telemetry, and backups matching the actual architecture.
- Each critical asset has an owner, location, classification, security objectives, and authorized users/workloads.
- Flows carrying secrets or personal data are tagged with source, destination, storage state, and trust boundaries.
- Assumptions lacking evidence are clearly marked; no real secret values are stored in the threat model document.
- Priority asset groups for verification or protection are identified based on consequences and effective permissions.
- The inventory includes a review date and a mechanism to update when architecture, images, pipelines, or permissions change.

**Outputs to retain:** data flow diagrams, asset register, owner list, and verification gaps. These outputs enable the next threat modeling step to ask grounded questions: **who can affect which asset, across which boundary, and with what specific consequence?**
