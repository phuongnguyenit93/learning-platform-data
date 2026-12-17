# Lateral Movement and Workload Identity Theft Scenarios

> **Module:** `DEVSECOPS_CONTAINER_SECURITY` — Container security across image design, build, vulnerability scanning, SBOMs, registry distribution, Linux privilege restrictions, secrets management, Pod/Kubernetes policies, runtime monitoring, and incident response.  
> **Chapter:** Threat Modeling.  
> **Lesson focus:** Modeling attack paths from an initial workload to other workloads, services, or the management plane through identities, credentials, networking, and granted permissions. Evaluating control layers capable of breaking each step of the attack path.

## 1. Context: How Far Can a Compromised Container Go?

Consider an `invoice-api` application running inside a Pod in the `payments` namespace. The app receives Internet requests, holds a database account to read invoices, and runs under Kubernetes service account `invoice-api`. During testing, the security team discovers an input-handling flaw capable of allowing command execution inside the application process.

Two very different outcomes exist:

- **Possibility A:** The container runs with restricted privileges, does not auto-mount a Kubernetes API token, can reach only the required DB, holds a read-only DB credential scoped strictly to its data, nodes are patched, and anomalous behavior is monitored. The incident remains serious, yet multiple barriers contain the blast radius.
- **Possibility B:** The container holds a service account token with broad Secrets read permissions, network egress reaches many services, the app shares credentials with other workloads, and the node still allows unneeded privileged configs. An initial entry point can create opportunities to reuse identities, extract data, and reach other resources.

Container security does not stop at asking “was the Pod exploited?”; it also asks:

1. **Whose privileges** did the attacker capture, and in which environment?
2. Which **credentials can they see or use**?
3. Which services **accept that credential for authentication**, how long is it valid, and for which audience?
4. What **effective permissions** does the authenticated identity have in the target system?
5. Which network paths and policies allow or deny connectivity?
6. Which controls stop the incident from spreading from the app to other Pods, data, nodes, or the entire cluster?

This is the exact scope of **lateral movement** and **workload identity theft** in threat modeling.

### Learning Objectives

After completing this lesson, learners will be able to:

- Distinguish **entry point**, **process compromise**, **credential theft**, **lateral movement**, **privilege escalation**, **data exfiltration**, and **persistence**.
- Identify Kubernetes service accounts, tokens, cloud workload identities, mTLS/service mesh identities, API keys, DB credentials, and ways they can be abused.
- Draw a clearly conditioned **attack path** from the initial Pod to target resources; avoid concluding “compromising one Pod = compromising the whole cluster”.
- Evaluate RBAC, NetworkPolicy, admission policies, container configs, secrets, nodes, registries, and runtime telemetry as defensive layers.
- Select controls, detection evidence, and response steps corresponding to each step along the attack path.
- Perform a **read-only** configuration review and construct a risk table usable in security design reviews.

## 2. Concepts and Boundaries to Distinguish

### 2.1. What Is Lateral Movement?

**Lateral movement** occurs when an actor who has gained access in one location uses privileges, trust relationships, credentials, or network channels to reach other resources they did not initially control.

Defensive examples:

- From a compromised API process → calling an internal service with a token the application holds.
- From Pod A → using a shared DB credential to affect Pod B's data.
- From Pod A's service account → calling the Kubernetes API and reading a resource unnecessary for the app, **if RBAC permits**.
- From a workload with secret access → obtaining a broad-scope cloud credential and interacting with authorized cloud resources.
- From a container with overly broad host access → attempting to affect co-located workloads on the same node.

**Lateral movement does not equal privilege escalation.** An identity can move to another system while holding the same privilege level in a separate domain. Conversely, obtaining higher privileges on a target system is **privilege escalation**. A single attack path may involve both.

### 2.2. What Does “Workload Identity Theft” Mean?

A **workload identity** is an identity used by an application, Pod, or service to authenticate to other systems. It can be proven via **bearer tokens**, keys/certificates, platform-issued identity tokens, or identity *federation* mechanisms.

Common forms:

| Identity form | Typically used for | Risk when leaked/abused |
|---|---|---|
| Kubernetes service account + token | Calling Kubernetes API per RBAC and matching audience | API commands under Pod identity, bounded by token and API rights |
| Cloud workload identity (OIDC federation, role/managed identity) | Obtaining short-lived tokens/credentials to call cloud APIs | Abuse of matching cloud permissions when accepted by verifier |
| mTLS certificates / service mesh identity | Workload-to-workload authentication | Connections under service identity within cert/policy scope |
| DB username/password or DB token | Accessing databases | Read/write/delete data per DB role, independent of Kubernetes RBAC |
| API keys, OAuth client credentials | Calling internal/external services | API usage within credential scope and validity conditions |
| Registry credentials | Pulling or pushing images | Reading artifacts, swapping artifacts, or supply chain impact if push is granted |
| CI/CD runner identity | Building, signing, publishing, or deploying | Can impact many workloads via artifacts and pipelines |

Not every copied credential works in every context. The target service must **trust the issuer**, check audience, expiration, signature, and related attributes. After authentication comes an independent step: **authorization**.

### 2.3. Distinguishing Four Security States

| State | What is known | What must not be assumed automatically |
|---|---|---|
| App suffers RCE | Adversary can execute code in the affected process context | Does not prove tokens, Kubernetes rights, or node rights exist |
| Signs of credential leakage | Authentication material may have left its initial trust boundary | Does not prove the token is still valid or was actually used |
| API audit logs call under service account | That identity was used for an API request | Does not mean the operation succeeded; check response/authorization |
| Signs of node compromise | Host boundary may have been crossed | Does not imply control plane / cluster-wide privileges; investigate evidence |

A strong threat model report always separates **prerequisites**, **likelihood**, **actual observations**, and **consequences if controls fail**.

## 3. Reference Architecture for This Lesson

Consider an invoice-processing system:

- `public-gateway` receives external HTTP traffic.
- `invoice-api` runs in namespace `payments` and calls `invoice-db`.
- `report-worker` runs in namespace `analytics` and fetches aggregated data via an internal API.
- `notification-service` runs in namespace `communications`.
- The cluster includes the Kubernetes API server, worker nodes, a secret provisioning system, a registry, and CI/CD.
- Some workloads use cloud workload identity to call object storage; others use dedicated database credentials.

```mermaid
flowchart LR
    EXT["Internet Client"] --> GW["public-gateway"]
    GW --> API["Pod invoice-api<br/>SA: payments/invoice-api"]
    API --> DB[("invoice-db")]
    API -->|"Internal API if permitted"| RPT["Pod report-worker<br/>SA: analytics/report-worker"]
    RPT --> STORAGE[("Object storage / cloud API")]
    API -. "Token/K8s API if present" .-> KAPI["Kubernetes API<br/>Authentication + RBAC"]
    RPT -. "Cloud workload identity if present" .-> IAM["Cloud token / identity service"]
    IAM --> STORAGE
    CI["CI + image registry"] --> API
    CI --> RPT
```

**Boundaries to mark on the diagram:**

1. **Internet → gateway/API:** untrusted data enters business logic.
2. **API → Pod filesystem/credentials:** what can the process read inside the container?
3. **Pod → Kubernetes API:** does a token exist, is it valid, and what permissions does it carry?
4. **Pod → internal services/DB:** do network policies and target service permissions allow it?
5. **Pod → cloud identity endpoint/cloud API:** which identities do federation/metadata/token-exchange mechanisms trust?
6. **Container → node:** do mounts, capabilities, runtime sockets, host namespaces, or the kernel weaken isolation?
7. **CI/registry → workload:** a tampered image can introduce unwanted code into Pods upon deployment.

This lesson focuses on paths exploiting **identities and trust relationships**, as that is how incidents spread even when a container never escapes namespace/kernel isolation.

## 4. Attack Chain: From Initial Foothold to Other Targets

A useful defensive model breaks an attack path into **conditional steps**:

```mermaid
flowchart TB
    ENTRY["Entry point: app bug / forged image / misconfig"]
    EXEC["Execution in workload context"]
    DISC["Identify identities, credentials, and reachable targets"]
    ACCESS{"Valid credential, permission, and network path?"}
    LATERAL["Access other services/APIs/resources using that identity"]
    DENY["One or more control layers block the path"]
    IMPACT["Impact: data exposure, resource tampering, or expanded scope"]
    DETECT["Detect + isolate + revoke credentials + remediate"]
    ENTRY --> EXEC
    EXEC --> DISC
    DISC --> ACCESS
    ACCESS -->|"Yes"| LATERAL
    ACCESS -->|"No"| DENY
    LATERAL --> IMPACT
    EXEC -. "Telemetry" .-> DETECT
    LATERAL -. "Audit/network logs" .-> DETECT
```

### 4.1. Stage 1 — Entry Point

Common sources:

- Applications with RCE, injection, unsafe file/parser handling, SSRF, or broken access control.
- Images containing malicious dependencies or unwanted code due to a compromised supply chain.
- Developer/debug endpoints exposing unnecessary functionality in production.
- Inbound service credentials leaked or misprovisioned.

**Controls:** secure coding, authorization, reviews, testing, SAST/SCA, image checks, registry/digest/provenance verification, and release policies.

### 4.2. Stage 2 — Privileges Within the Process and Pod

Once a process is compromised, the actor can interact with **whatever the process is permitted to use**: files, environment variables, mounted volumes, sockets, networking, secrets, and API clients.

**Decision points:** does the container run non-root, drop capabilities, enforce seccomp/MAC, use a read-only rootfs, minimal mounts, and an appropriate service account?

Security at this stage limits both access to credentials and opportunities to affect the node.

### 4.3. Stage 3 — Using the Identity at Another Destination

Moving to another resource succeeds only when multiple conditions hold simultaneously:

- The credential is usable and neither expired nor revoked.
- The target service accepts the issuer/audience/certificate/token.
- The identity is **authorized** to perform the action.
- Network connectivity to the destination is permitted and session prerequisites are met.
- No policy or control at the target service rejects the request.

In Kubernetes, a valid service account bearer token authenticates the service account identity; **RBAC still governs** what it may do. A token does not turn a process into `cluster-admin` without matching authorization rules.

### 4.4. Stage 4 — Consequences and Detection

Impacts can include:

- Reading high-sensitivity data, issuing queries, or modifying data outside intended scope.
- Calling other service APIs under the abused identity.
- Reading/creating/modifying Kubernetes resources, strictly when policies allow.
- Abusing cloud APIs, storage, or queues within the cloud role's scope.
- Sabotaging operations, causing outages, or maintaining persistence via valid credentials.

Never draw a chain “has token → takes over entire cluster” without stating exact preconditions for **audience, RBAC, networking, admission, and target permissions**.

## 5. Scenario A: Stealing a Kubernetes Service Account Token

### 5.1. What Is a Service Account Token?

In Kubernetes, a **service account** is an identity a workload can use to call the Kubernetes API. Many Pods are configured to automatically mount tokens into the container filesystem. Modern Kubernetes versions typically use **projected service account tokens** carrying expiration, audience, and binding to objects like a Pod; kubelet handles rotating tokens when needed.

A service account token behaves as a **bearer token**: whoever holds a valid token can present it to an accepting service within the token's conditions and privileges. Being **bound to a Pod** typically validates lifecycle/object tie-in; it does not inherently enforce that the presenter actually executes from inside that exact Pod.

Therefore:

- Bounding lifetime, audience, and Pod binding **shrinks the abuse window and scope**.
- If a token is copied while valid and the target accepts it, the token can still be presented from an unexpected context.
- Deleting a Pod or swapping a service account can affect bound token validity, yet effective status depends on verification mechanics, caches, target services, and token state; during incident response, verify directly and **do not rely solely on deleting the Pod**.
- The Kubernetes API server always runs **authorization**; without matching permissions, requests are denied.

### 5.2. Hypothetical Attack Path

Suppose `invoice-api` suffers RCE. The Pod holds a service account token. An inappropriate RoleBinding grants `get`/`list` on Secrets in the namespace.

```mermaid
flowchart TB
    RCE["RCE in invoice-api"]
    TOK{"Is K8s API token present and valid?"}
    API{"Does API accept audience and identity?"}
    RBAC{"Does RBAC allow reading Secrets?"}
    SECRET["Risk of reading permitted Secrets"]
    BLOCK["Access path blocked at control layer"]
    USE["Other credentials may be found in Secret"]
    TARGET{"Is target credential valid and authorized?"}
    MOVE["Risk of accessing other services"]
    RCE --> TOK
    TOK -->|"No"| BLOCK
    TOK -->|"Yes"| API
    API -->|"No"| BLOCK
    API -->|"Yes"| RBAC
    RBAC -->|"No"| BLOCK
    RBAC -->|"Yes"| SECRET
    SECRET --> USE
    USE --> TARGET
    TARGET -->|"No"| BLOCK
    TARGET -->|"Yes"| MOVE
```

In the threat model, the path consists of **multiple independent stages**:

1. Application bug creates the entry point.
2. Token is accessible inside the process context.
3. Kubernetes API authenticates the identity and validates the token.
4. RBAC governs read access to each resource type.
5. If a Secret is read, its contents may hold credentials for another service.
6. If the second credential is valid and authorized, a lateral movement path emerges.

**How to break the path:** patch the RCE; disable token auto-mounting for apps not needing the Kubernetes API; tighten RBAC; narrow secret usage; restrict networking; monitor anomalies on the API and target services.

### 5.3. Kubernetes Permissions That Must Be Carefully Reviewed

| Permission or capability | Why it matters in threat modeling | Recommended controls |
|---|---|---|
| `get/list/watch secrets` | Can access sensitive credentials within scope | Grant only to controllers truly needing it; scope by namespace/resource where feasible |
| `create/update/patch deployments` | Can alter workload behavior, images, or configuration | Least-privilege RBAC, image/Pod admission policies, change audits |
| `create pods` | Can launch new workloads; impact depends on admission policies, mounts, service accounts, and scheduling | Control Pod creation rights and admission; restrict usable service accounts |
| `create pods/exec`, `pods/attach` | Can interact with processes inside other Pods in scope | Restrict debug/exec in production and audit usage |
| `create serviceaccounts/token` | Can request token issuance for target identities within scope | Grant only to strictly authorized subjects; audit TokenRequest |
| `bind`, `escalate`, `impersonate` | Can open RBAC privilege-abuse paths if overly broad | Tightly restrict these sensitive verbs |
| `create/update rolebindings` or `clusterrolebindings` | Can alter authorization relationships within current RBAC rules | Review bindings, admission/audits, separation of duties |
| `get pods/log` | Can read operational logs, sometimes containing accidentally logged secrets | Redact logs, restrict log readers, avoid logging secrets |

**Important note:** holding `create pods` **does not automatically** mean node takeover. Host impact still depends on admission policies, security context, host mounts, selectable service accounts, nodes, and other controls.

### 5.4. Namespaces Do Not Solve This Alone

Kubernetes namespaces group API resources and organize certain permissions/policies. A namespace is **not a separate kernel** and **does not automatically block network traffic between namespaces**.

- A **RoleBinding** inside a namespace grants permissions on resources in that namespace to a subject.
- A **ClusterRole** defines a permission set; when bound via a RoleBinding, permissions for namespaced resources remain scoped to the RoleBinding's namespace.
- A **ClusterRoleBinding** can grant cluster-wide permissions depending on the role and resource types.
- Placing Pods in different namespaces **does not eliminate** shared DB credentials, buckets, queues, or cluster-scoped privileges.

Reading only the namespace or service account name cannot reveal effective privileges; inspect actual Roles/ClusterRoles and bindings.

## 6. Scenario B: Abusing Cloud Workload Identity

In cloud environments, a Pod can receive rights to call object storage, secret managers, message queues, or databases via:

- Static credentials mounted as secrets.
- Temporary tokens or credentials provided by **cloud workload identity**.
- **OIDC federation** from a Kubernetes service account/token to a cloud identity.
- Platform-provided metadata/identity endpoints, depending on provider and configuration.

**Cloud workload identity is a separate trust relationship from Kubernetes RBAC.** A Pod lacking Kubernetes Secrets read rights can still access a cloud bucket if cloud IAM allows it.

### 6.1. Hypothetical Attack Path

```mermaid
flowchart LR
    P["Process inside Pod compromised"]
    ID["Cloud identity / credential used by Pod"]
    CHECK{"Issuer, audience, trust conditions, and TTL valid?"}
    IAM{"Does Cloud IAM permit the operation?"}
    DATA[("Object storage / queue / secret manager")]
    BLOCK["Path denied"]
    P --> ID
    ID --> CHECK
    CHECK -->|"No"| BLOCK
    CHECK -->|"Yes"| IAM
    IAM -->|"No"| BLOCK
    IAM -->|"Yes"| DATA
```

Impact depends on the **cloud role**, not solely Pod rights in the Kubernetes API. For example, if an app only needs to write to one bucket prefix yet its cloud role grants read access across the entire bucket, blast radius expands when the credential is abused.

### 6.2. Assumptions to Verify

1. Which cloud identity mechanism is active: federated tokens, metadata endpoints, or static credentials?
2. Which Kubernetes identity maps to which cloud role?
3. What do trust rules bind: issuer, audience, namespace/service account, subject, or attributes?
4. How tightly does cloud IAM constrain resources and actions?
5. What are the token/credential lifetimes and rotation/revocation mechanisms?
6. Can other workloads on the same node/namespace reach the identity endpoint or mounted material?
7. How do cloud audit logs record identity, source, action, and resource?

Answer these against the real platform. **Never assume all cloud providers, identity federations, or metadata services behave identically.**

### 6.3. Appropriate Defenses

- Prefer **short-lived, scoped** credentials where supported; avoid static cloud keys baked into images/manifests/logs.
- Define workload-specific trust policies; avoid letting unrelated service accounts assume broad cloud roles.
- Minimize cloud role resources/actions; separate read, write, and admin.
- Control access to metadata/identity endpoints using platform mechanisms and appropriate network segmentation.
- Protect projected tokens, volumes, processes, and file read rights; test token injection into workloads.
- Use cloud audit logs to spot anomalous activity and verify revocation effectiveness.
- When leakage is suspected, revoke/rotate the exact affected credential type and inspect active temporary sessions and accessed resources.

Disabling `automountServiceAccountToken` helps when a Pod **does not need** a Kubernetes API token, yet cloud-federated workload identity might **require a projected token targeting a cloud audience** depending on provider setup. Do not disable it blindly without understanding the actual authentication flow.

## 7. Scenario C: Lateral Movement via Application Credentials and Service Identities

Not every lateral movement path goes through the Kubernetes API.

For instance, `invoice-api` and `report-worker` share a single DB password for “convenience”. Both can reach the database on the same network. If `invoice-api`'s credential leaks, that identity can grant data access beyond the API's mandate.

### 7.1. Three Common Paths

| Path | Prerequisites | Potential consequences | How to reduce risk |
|---|---|---|---|
| Shared DB credentials | Credential leaked, DB reachable, broad DB role | Read/modify data belonging to other services | Separate DB users, schema/role least privilege, network controls, and audits |
| Shared API keys across microservices | Token trusted by target service, broad scope | Call APIs under a higher-privilege service identity | Dedicated identity per workload, tight scopes/audiences, rotation, and target authz |
| Leaked mTLS cert/key | Key usable; cert still valid; target trusts issuer | Establish connections under abused identity | Limit key exposure, dynamic issuance, rotate/revoke, identity-based policies |

### 7.2. What mTLS Does and Does Not Do

**Mutual TLS** lets both endpoints authenticate each other's certificates and protects data in transit. Within a service mesh, policies can bind workload identities to service calls.

However, mTLS **does not decide business authorization**. A connection with a valid cert still requires checking “which invoice types is this service allowed to read?”. If the key/cert or the environment hosting the identity is compromised, mTLS can authenticate **an entity an attacker is currently exploiting**.

Mitigations include:

- Distinct identity per workload/service; avoid sharing keys.
- Appropriate certificate lifetimes, automated rotation, and platform-supported revocation.
- Authorization policies matching source identity to allowed actions/targets.
- Never embed unneeded private keys in images or shared volumes.
- Log certificate identity changes, anomalous connections, and target service authorization decisions.

### 7.3. Secrets Are More Than Kubernetes `Secret` Objects

Credentials can appear via:

- Environment variables.
- Mounted files or CSI/secret stores.
- Responses from identity providers / metadata endpoints.
- In-process or sidecar caches.
- Logs, debug dumps, crash reports, CI artifacts, or misconfigured image layers.
- Shared volumes accessed by multiple containers/Pods.

When evaluating, trace **where credentials appear, effective read rights, lifecycles, and leak scenarios**. Kubernetes Secrets display data fields in base64 when serialized; **base64 is not security encryption**. Protecting Secrets also requires RBAC, encryption at rest where supported/configured, audit controls, and transport protection.

## 8. Scenario D: From Workload to Node or Runtime

Some lateral movement paths originate from **host privileges**, without stealing a Kubernetes API token.

Configurations demanding special scrutiny:

- Containers running `privileged`.
- Access to unneeded powerful Linux capabilities.
- Mounting critical host paths via `hostPath` or privileged runtime sockets.
- Using `hostPID`/`hostNetwork` without justification.
- Exploitable vulnerabilities in kubelet, container runtime, or kernel with matching preconditions.
- Exposed node credentials or host management interfaces.

### 8.1. Analyzing Blast Radius

If a process inside a container is compromised **with no evidence of escaping the container**, focus initial investigation on that Pod, its identities, volumes, and networking.

If **signs of successful node resource access** or kernel/runtime exploitation appear, expand scope to:

1. Pods currently running or previously scheduled on the node during the relevant window.
2. Volumes, secrets, and credentials available on the node.
3. Kubelet, runtime, host process, filesystem, and network activity.
4. Control plane calls made under the node identity or other potentially exposed identities.
5. Node integrity and replacing/rebuilding the node from a trusted baseline.

**Node compromise does not automatically mean cluster compromise**, yet it enlarges the investigation scope. Evidence is needed to determine whether the control plane, other workloads, or broad credentials were affected.

### 8.2. Layered Defenses

- Constrain container privileges: non-root, drop capabilities, block privilege escalation, apply seccomp and MAC where supported.
- Never mount runtime sockets, devices, or sensitive `hostPath` directories into ordinary workloads.
- Keep node kernel, kubelet, runtime, and networking/storage components patched.
- Segregate node pools or use sandboxed runtimes for lower-trust workloads per the threat model.
- Restrict node permissions and IAM; avoid long-lived credentials where unnecessary.
- Monitor node events/processes/networking, Pod spec changes, and signs of host resource access.

## 9. Building the Threat Model Step by Step

A good threat model must drive concrete decisions on **permissions, configurations, and observability**, rather than listing attack buzzwords.

### Step 1 — Select Scope and Assets

For the `invoice-api` example, assets to protect include:

- Invoice data, user auth keys, DB credentials.
- Pod service account token and RBAC.
- Cloud roles/buckets if used.
- Namespace secrets, logs, and volumes.
- Nodes and co-located workloads.
- Integrity of images, build/pipeline, and registry.

Specify **which assets are most sensitive** and **who is accountable**.

### Step 2 — Draw Data Flows and Trust Boundaries

Every arrow on the diagram should specify:

- Who calls whom?
- Over which protocol/port?
- Authenticated with which credential/identity?
- What permissions does that identity hold at the destination?
- Do network or admission policies apply?
- Does it carry sensitive data or transmit tokens?

Never assume “same namespace means trusted” or “different namespace means blocked”.

### Step 3 — Select Realistic Entry Points

Include plausible inputs and preconditions:

- Public endpoints, upload parsers, or external system integrations.
- Unverified dependencies/images.
- Exposed debug interfaces / leaked CI credentials.
- Overly permissive container runtime configurations.
- Internal services trusting shared credentials.

Entry points are **assumptions for evaluation**, not conclusions that real bugs exist.

### Step 4 — Enumerate Abusable Privileges

Build a **Principal → Credential → Destination → Permitted action → Exposure path** table:

| Principal | Credential / identity | Destination | Actual required permission | Exposure location |
|---|---|---|---|---|
| `payments/invoice-api` | K8s SA projected token if mounted | Kubernetes API | Example: read one named ConfigMap | Mounted token / process |
| `invoice-api` | DB credential | `invoice-db` | Read/write specific business tables | Secret volume / app memory |
| `analytics/report-worker` | Cloud workload identity | Object storage | Read-only on reports prefix | Identity binding/token |
| `notifications/sender` | API key | Notification provider | Send notifications within scope | Secret manager / app |
| CI publisher | Registry token | Registry | Push to specific repository | Pipeline credential |

If two services share a credential, that is a **trust link requiring justification**. Ask whether separating identities can shrink incident blast radius.

### Step 5 — Model Conditional Attack Paths

An attack path table should explicitly state:

| Step | Condition that must hold | Evidence to check | Control breaking the path |
|---|---|---|---|
| Execute inside Pod A | App flaw or compromised artifact | Logs, code, image provenance, telemetry | Fix code, pipeline integrity, runtime restrictions |
| Access credential | Credential present/readable in compromised context | Pod spec, mounts, runtime config, secret inventory | Avoid unnecessary mounts, split secrets, restrict rights |
| Present credential to target | Token valid, matching audience/issuer; network reachable | Token policy metadata, API/network telemetry | Short TTL, audience binding, egress restrictions |
| Authorized at target | RBAC/IAM/DB/API authorization permits | RBAC bindings, IAM policies, DB roles | Least privilege, resource-level authz |
| Affect other resources | Service permits operation and lacks independent guardrails | API audits, DB logs, cloud audits | Admission, resource constraints, service controls |
| Persist / re-enter | Credential/trust link stays usable or risky artifact redeployed | CI/registry audits, deployments, token lifecycle | Revoke, rotate, rebuild, release controls |

If a condition is unverified, mark **UNKNOWN** and assign a verification owner. Never mark “PASS” merely because no incident has been seen.

### Step 6 — Choose Mitigations and Detections

For each priority attack path, select:

- **Prevention:** fix root flaw, tighten permissions, remove unneeded credentials, isolate networks, enforce policies.
- **Blast radius reduction:** resource-scoping, identity-scoping, node isolation, token expiry, quotas.
- **Detection:** API audits, cloud audits, DB audits, process/network telemetry, baseline comparison.
- **Response:** how to disable identities/credentials, isolate workloads, preserve evidence, and recover.

### Step 7 — Verify Assumptions

A threat model is only useful when paired with verification:

- Do manifests actually set `automountServiceAccountToken`?
- Do RBAC roles inherit unintended rights via ClusterRoleBindings?
- Does the CNI actually enforce NetworkPolicy, or do objects merely sit in the API?
- Does cloud trust mapping restrict to the exact service account/audience?
- Do token/credential expiration and rotation work as expected?
- Do audit logs capture enough detail to attribute actions to workloads?

## 10. Using STRIDE to Clarify Risk Types

STRIDE supports systematic questioning at each boundary:

| STRIDE Category | Questions for workload identity and lateral movement | Control examples |
|---|---|---|
| **S — Spoofing** | Can a process present another workload's credentials? | One identity per workload, protect tokens/keys, audience and trust policies |
| **T — Tampering** | Can an abused identity alter Deployments, ConfigMaps, DB records, or artifacts? | RBAC/IAM/DB ACLs, admission, artifact signing, audits |
| **R — Repudiation** | Can we attribute which user, token, Pod, or node performed an action? | Kubernetes/cloud/DB audits, synced clocks, workload metadata |
| **I — Information disclosure** | Can stolen credentials read Secrets, object storage, or other services' data? | Secret scoping, read restrictions, encryption, redaction |
| **D — Denial of service** | Can an identity delete/scale workloads, flood queues, or exhaust resources? | RBAC, quotas, rate limits, resource limits, API policies |
| **E — Elevation of privilege** | Do RoleBindings, cloud trusts, or node rights allow privilege expansion? | Restrict bind/escalate/impersonate, admission, patching |

STRIDE does not replace attack-path analysis. STRIDE ensures **no threat category is missed**; attack paths show **how conditions connect into a chain**.

## 11. Kubernetes Configuration: Disabling Tokens When API Is Unneeded

For an app serving HTTP and accessing a DB via dedicated credentials without calling the Kubernetes API, default to disabling automatic token mounting.

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: invoice-api
  namespace: payments
automountServiceAccountToken: false
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: invoice-api
  namespace: payments
spec:
  replicas: 2
  selector:
    matchLabels:
      app: invoice-api
  template:
    metadata:
      labels:
        app: invoice-api
    spec:
      serviceAccountName: invoice-api
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 65532
        runAsGroup: 65532
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: api
          # Example: replace the value below with a real, verified digest.
          image: registry.example.com/payments/invoice-api@sha256:<verified-digest>
          ports:
            - containerPort: 8080
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          resources:
            requests:
              cpu: "100m"
              memory: "128Mi"
            limits:
              cpu: "500m"
              memory: "256Mi"
          volumeMounts:
            - name: tmp
              mountPath: /tmp
      volumes:
        - name: tmp
          emptyDir:
            sizeLimit: 64Mi
```

**Explanation of constraints:**

- `automountServiceAccountToken: false` on the Pod avoids injecting the service account's Kubernetes API token when unneeded.
- Setting the same flag on the ServiceAccount documents the intended default; Pod-level settings can override depending on context.
- `runAsNonRoot` and a dedicated UID constrain process privileges.
- `capabilities.drop: ["ALL"]`, `allowPrivilegeEscalation: false`, and `seccompProfile: RuntimeDefault` reduce privileges and kernel interaction surface.
- `readOnlyRootFilesystem` restricts tampering with root filesystem contents; `/tmp` is provisioned as a dedicated ephemeral writable volume.
- Requests/limits bound resource usage without directly addressing credential theft.

**Do not apply verbatim:** namespace `payments` must exist, the digest is a placeholder, and the image must support the UID, filesystem permissions, networking, health checks, and secret delivery. If the workload genuinely uses cloud federation or the Kubernetes API, redesign token/audience and RBAC explicitly; disabling automount cannot substitute for understanding identity needs.

## 12. Kubernetes Configuration: When a Workload Genuinely Needs API Calls

A small controller named `config-observer` needs to **read solely the `public-settings` ConfigMap in namespace `payments`**. Instead of granting `list secrets` or `cluster-admin`, scope a Role to that single resource.

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: config-observer
  namespace: payments
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: config-observer-read
  namespace: payments
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["public-settings"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: config-observer-read-binding
  namespace: payments
subjects:
  - kind: ServiceAccount
    name: config-observer
    namespace: payments
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: config-observer-read
```

Any Pod needing this identity must specify `serviceAccountName: config-observer` and receive a **token appropriate for the Kubernetes API** per cluster mechanics, typically a projected token with bounded audience and lifetime. Creating a ServiceAccount + RoleBinding does not by itself force any Pod to mount a token.

**Security implications:**

- This identity holds `get` on **one ConfigMap**, with zero Kubernetes Secrets read rights from this Role.
- Effective rights can still come from **other existing bindings**; review all bindings attached to the identity before concluding.
- `get` on a named resource can be tighter than namespace-wide `list/watch`. Note that Kubernetes imposes field-selector constraints on `list/watch` with `resourceNames`, so do not apply that pattern as a generic listing filter.
- If the app stops needing the Kubernetes API, revoke the binding and stop mounting tokens; avoid keeping privileged identities “just in case”.

### 12.1. Authentication and Authorization Are Two Independent Steps

Suppose a Pod presents a token:

1. **Authentication:** the API server validates the token and resolves identity `system:serviceaccount:payments:config-observer`.
2. **Authorization:** RBAC (and other configured authorizers) determines whether the verb/resource/namespace is permitted.
3. **Admission:** for create/update operations, admission policies can inspect or reject the object even after authorization passes.

Never mistake a valid token for cluster-admin rights. Equally, never assume a narrow RoleBinding is enough if Cloud IAM or DB credentials tied to the same workload remain overly broad.

## 13. NetworkPolicy: Reducing Reachability to Destinations

Network segmentation restricts lateral movement paths over TCP/UDP. However, it **does not replace authorization at the destination**. If the DB still uses an admin account, allowing only the API to call the DB does not turn the DB role into least privilege.

### 13.1. Default-Isolate Sensitive Pods

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: invoice-api-default-deny
  namespace: payments
spec:
  podSelector:
    matchLabels:
      app: invoice-api
  policyTypes:
    - Ingress
    - Egress
```

This policy selects Pods labeled `app: invoice-api` and, if the CNI properly enforces NetworkPolicy, isolates both ingress and egress by default. Only flows explicitly permitted by separate **allow policies** pass through.

### 13.2. Allow Only Required Connections to Same-Namespace DB

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: invoice-api-allow-db
  namespace: payments
spec:
  podSelector:
    matchLabels:
      app: invoice-api
  policyTypes:
    - Egress
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: invoice-db
      ports:
        - protocol: TCP
          port: 5432
```

This example allows the API Pod to connect over TCP 5432 to matching DB Pods **in the same namespace**; a matching ingress rule on the DB side is also needed if the DB has ingress isolation.

**Preconditions to verify before deployment:**

- NetworkPolicy requires a CNI/network dataplane that supports and enforces it.
- Allow policies are **additive (union)**; another policy can open unintended flows, as standard NetworkPolicy has no “deny overrides allow” precedence.
- These rules do not permit DNS, gateways, metrics, or other valid traffic. Inventory real flows and add explicit rules.
- The example uses a same-namespace Pod selector; if the DB is a cloud service or in another namespace, design appropriate selectors/CIDRs.
- Standard NetworkPolicy does not inspect API/DB auth or HTTP URLs/paths; CNI extensions may add features but should not be assumed.
- Cloud metadata/identity endpoints, node-local traffic, and proxy paths may undergo different enforcement; verify on actual infrastructure.

In threat modeling, **“no network path” is one barrier**, and **“no permission at the target” is an independent barrier**. Combining both reduces reliance on a single control.

## 14. Secrets and Credential Lifecycle: Critical Control at Handoff Points

Risk matrix when credentials reside in workloads:

| Stage | Questions to answer | Priority controls |
|---|---|---|
| **Issuance** | Who can request tokens? Based on which identity and trust rules? | Issuance authorization, narrow trust policy, matching issuer/audience |
| **Delivery** | Do tokens enter Pods via volumes, env vars, identity endpoints, or sidecars? | Mount only when needed, restrict file permissions, avoid shared volumes |
| **Usage** | Which APIs accept the token? How do services validate audience/scope? | Least privilege, workload authz, network policy, audit |
| **Exposure traces** | Are tokens printed to logs/debug, images, build artifacts, or traces? | Redaction, secret scanning, safe logging, artifact checks |
| **Renewal** | Are tokens short-lived/rotated or long-lived static secrets? | Short TTLs, automated rotation, anomaly alerts |
| **Revocation** | When leakage is suspected, how are identities/credentials disabled? | Rotate/revoke runbooks, check caches and active sessions |
| **Workload termination** | After Pod deletion/replacement, do credentials or sessions survive elsewhere? | Check token binding, cloud sessions, DB/API keys, and logs |

### 14.1. “Short-Lived Token” Is Not “Unstealable Token”

Short lifetimes shrink the window for credential abuse, yet **do not stop token theft if a compromised process can read the authentication material**. A valid bearer token can still be presented from elsewhere if the verifier accepts it.

Sound design combines:

- Not issuing tokens when unneeded.
- Separating identities by application/namespace and role.
- Target-specific scope and audience.
- Appropriate lifetimes and rotation.
- Least-privilege RBAC/IAM/service authorization.
- Network segmentation.
- Anomaly audits and revocation playbooks.

### 14.2. Avoid Sharing Credentials to “Simplify” Management

Sharing one DB password across `invoice-api`, `report-worker`, and `notification-service` seems convenient, yet **expands blast radius**: if one workload is compromised, the credential grants access across systems that workload had no business touching.

Use separate identities or credentials per function; if system constraints force sharing, document the rationale, minimize scope, and enforce consistent detection/rotation.

## 15. Detection Matrix: Knowing When an Identity Is Being Abused

A leaked token often triggers no protocol errors if an attacker sends syntactically valid requests. You must **compare observed behavior against designed functionality**.

| Observation source | Signals of interest | Cautious interpretation |
|---|---|---|
| **Kubernetes API audit** | App service account calling unusual APIs, e.g., listing Secrets or patching Deployments | Could be an app/config bug or malicious act; inspect verb, user, response, object, timestamp |
| **RBAC authorization events** | Repeated HTTP 403s on sensitive resources | Indicates denied attempts; does not prove successful access |
| **Container runtime/process events** | Unexpected shells/processes in app image, odd reads of token paths | Needs valid process baseline; debug processes can create false positives |
| **Network flows/DNS** | Egress to cloud APIs/endpoints or sibling services absent from data flow diagrams | Verify destination, identity, rollout changes, and policies |
| **Cloud IAM/API audit** | Workload identity reading buckets, Secrets, or resources outside normal patterns | Reconcile cloud role, resource, source, hours, and session |
| **Database audit** | App DB principal querying unusual tables or high row volumes | Check against business logic, service owner, query patterns, and DB grants |
| **Service mesh telemetry** | Service identity hitting new targets or repeated rejections | Check topology/policy updates, releases, and legitimacy |
| **Registry/CI audit** | Image digest or deployment changing outside approved releases | Verify provenance, push rights, and deploy changes |
| **Node telemetry** | Host socket access, kubelet/runtime anomalies, unexpected node processes | Escalate investigation scope if signs cross Pod boundaries |

### 15.1. Minimum Data Needed to Correlate Events

To determine whether multiple events form one attack path, retain:

- Synchronized timestamps and time zones.
- Cluster, namespace, Pod name and **Pod UID**, container ID, image digest, node.
- Service account, user/subject, and mapped cloud identity.
- API verb, resource/subresource, namespace, response code, and audit ID when available.
- Network destination, protocol, flow metadata, app trace/request ID where helpful.
- Deployment version and recent RBAC/policy changes around the event.

Systems do not always capture all fields; assess **observability gaps** in the threat model. Logs containing tokens/secrets must be handled as sensitive data, and **never place raw credentials inside alerts or tickets**.

### 15.2. Detection Signals and Thresholds

Example detection idea:

> “A service account belonging strictly to an HTTP-serving app unexpectedly performs `list secrets` on the Kubernetes API or accesses unapproved cloud resources.”

To operationalize reliably, distinguish:

1. Does the workload actually require Kubernetes API / cloud API access?
2. Was a new release or feature recently approved?
3. Did requests return 200/201 or 403/404?
4. Was the identity/token used from the expected region and timeframe?
5. Are there matching process/network anomalies in the source Pod?

A 403 alert can signify a **blocked attempt**; never report it as exposed data without supporting evidence.

## 16. Incident Response Procedure for Suspected Workload Identity Theft

Incidents may surface from audit alerts or an anomalous Pod process. Response should be driven by **evidence, urgency, and recovery readiness**.

### Step 1 — Record and Triage

- Identify the suspect identity: Kubernetes service account, cloud role, DB user, mTLS identity, or API key.
- Record cluster/namespace/Pod UID/node/image digest, timestamps, and alert source.
- Distinguish **potentially exposed token**, **presented token**, **accepted request**, and **impacted resource**.
- Prioritize by data sensitivity, identity privileges, and signs of active exploitation.

### Step 2 — Limit Further Spread

Depending on production constraints and runbooks:

- Isolate unauthorized connections or stop the suspect workload from issuing further requests.
- Temporarily narrow/revoke affected RBAC, IAM, DB, or API permissions.
- Disable or rotate confirmed or potentially exposed credentials and check active sessions.
- Consider pausing related rollouts if artifacts or configs are suspect.
- If node compromise is indicated, consider isolating/rotating the node and co-located Pods.

Avoid wiping evidence before capturing appropriate artifacts. Mitigation must weigh availability and business dependencies, yet never unduly delay urgent containment during active threats.

### Step 3 — Preserve Evidence

Collect per internal policy:

- Kubernetes audits for the identity and accessed verbs/resources.
- Pod specs, service accounts, bindings, projected-token configs, volume mounts.
- Runtime process/network/file events, app logs, image digests, node placements.
- Cloud/DB audit trails for the corresponding principal.
- CI/registry/provenance if artifact tampering is suspected.
- History of policy, privilege, deployment, and secret rotation changes.

Never print bearer tokens or private keys into reports. Store evidence with proper access control, retention, and integrity protections.

### Step 4 — Determine Scope

Compile a factual table:

| Question | Required evidence |
|---|---|
| What was the initial entry point? | App flaws, image/provenance, process events, request logs |
| Which credentials were accessible? | Secret inventory, mounts, token config, access telemetry |
| Which credentials were presented and accepted? | Kubernetes/cloud/DB/service audits with timestamps and outcomes |
| Which privileges were exercised? | RBAC, IAM policies, DB grants, response records |
| Which resources were read or modified? | Object audits, DB logs, cloud object access, data diffs |
| Were other nodes or Pods affected? | Node/process telemetry, network flows, Pod placement, shared volumes |
| Are paths still usable after isolation? | Token expiry/revocation, sessions, deploy configs, secondary credentials |

Where telemetry is lacking, mark **UNCERTAIN** and determine conservative containment. Never declare “completely safe” just because one log source shows no events.

### Step 5 — Fix Root Cause and Recover

- Patch app/CI bugs if they formed the entry point.
- Strip excess permissions, split identities, and tighten service-to-service/network paths.
- Rotate/revoke credentials and adjust trust policies as needed.
- Rebuild/redeploy fresh images from trusted sources, verifying digests/provenance.
- If a node was affected, replace/rebuild it cleanly and verify kernel/runtime.
- Re-test RBAC, admission, cloud IAM, DB roles, and alerts; replay the modeled attack path.

**Deleting a Pod or restarting a workload alone is insufficient** if credentials were exfiltrated, policies remain over-broad, or a bad artifact still drives Kubernetes Pod recreation.

## 17. Safe Lab Exercise: Auditing Permissions Without Retrieving Tokens

Practice on an **authorized cluster** using a read-only account. The objective is **inspecting configuration and RBAC scope**, without printing tokens or Secrets to the screen.

### 17.1. Identify Which Service Account a Pod Uses

```bash
kubectl get pods -n payments -o wide
kubectl get serviceaccounts -n payments

# Replace with an actual Pod name from the output above.
kubectl get pod <pod-name> -n payments -o yaml
```

Inside the Pod manifest, inspect:

- `spec.serviceAccountName`.
- `spec.automountServiceAccountToken`.
- `spec.volumes` and `containers[*].volumeMounts`.
- `securityContext`, `hostNetwork`, `hostPID`, `hostPath`.
- Image and container/runtime identity if present in status.

**Note:** if `automountServiceAccountToken` is absent on the Pod, also inspect the ServiceAccount config and cluster admission/runtime behavior. Never assume a Pod lacks a token merely because the field is omitted.

### 17.2. Inspect Roles and Bindings

```bash
kubectl get role,rolebinding -n payments
kubectl get clusterrole,clusterrolebinding

# Inspect a specific RoleBinding when granted read access:
kubectl describe rolebinding <binding-name> -n payments
```

Listing names alone does not show a principal's combined permissions; inspect all bindings (including cluster-scoped ones) and their resources/verbs.

### 17.3. Ask “Does This Identity Have This Permission?”

```bash
# Check permissions of the currently logged-in identity itself:
kubectl auth can-i list secrets -n payments

# Use only if your account holds appropriate impersonate permissions:
kubectl auth can-i list secrets -n payments \
  --as=system:serviceaccount:payments:invoice-api

kubectl auth can-i get configmaps -n payments \
  --resource-name=public-settings \
  --as=system:serviceaccount:payments:config-observer
```

**Interpreting results:**

- `kubectl auth can-i --as` relies on impersonation rights. If the caller lacks `impersonate`, the check fails due to **caller permissions**, which does not prove the target workload lacks the permission.
- `yes` reflects authorization in the queried context; **it does not prove a token is mounted/usable inside the Pod** or that the network reaches the API.
- `no` for one verb/resource does not prove the app lacks other privileges in DBs, cloud, or internal services.

### 17.4. Inspect Configured NetworkPolicies

```bash
kubectl get networkpolicy -n payments
kubectl describe networkpolicy <policy-name> -n payments
```

Confirming real effectiveness requires knowing **whether the CNI enforces NetworkPolicy**, how rules combine, and testing live traffic paths. Seeing a NetworkPolicy object returned by the API does not guarantee packets are dropped.

### 17.5. Findings Recording Table

| Item | Observed value | Follow-up question |
|---|---|---|
| Namespace / Pod / node | … | Do workloads of differing trust share the node? |
| Service account | … | Does the Pod truly need the Kubernetes API? |
| Token mount | … | What are audience, lifetime, and permission bounds? |
| Role/ClusterRole + bindings | … | Are unneeded secrets, exec, pod creation, or binding rights granted? |
| Image digest and provenance | … | Is the running artifact verified against scanned builds? |
| NetworkPolicy | … | Which egress/ingress paths are strictly required? |
| Cloud/DB identity | … | Are credentials shared or overly broad? |
| Runtime telemetry | … | Are audits sufficient to spot identity abuse? |

Completing this table turns learning outputs into **real inputs for threat models and remediation backlogs**.

## 18. Assessing and Prioritizing Attack Paths

An attack path can be serious even with low likelihood if the consequence involves reading highly sensitive data or altering cluster privileges. Still, avoid marking every alert “critical”.

### 18.1. Evidence-Grounded Scoring

Use an illustrative qualitative scale:

- **Likelihood (L):** 1 = low, 2 = medium, 3 = high.
- **Impact (I):** 1 = limited, 2 = significant, 3 = severe.
- **Preliminary priority score:** `L × I` (1–9).

This is a **simple internal prioritization aid**, not CVSS or rigorous probability measurement. Always accompany scores with evidence and assumptions.

Hypothetical examples:

| Attack path | L | I | Score | Rationale and action |
|---|---:|---:|---:|---|
| RCE → mounted token → service account holds namespace-wide `list secrets` | 3 | 3 | 9 | Multiple conditions confirmed; fix RCE, RBAC, token mount, and audit secrets |
| Pod holds DB credential able to read another service's data | 2 | 3 | 6 | Inspect DB access; split DB identities and scopes |
| Pod lacks token but defaults to broad egress toward many services | 2 | 2 | 4 | Broad network alone does not complete pivot; check remaining credentials |
| Cloud role tightly bound to workload, read-only on one prefix, short TTL | 1 | 2 | 2 | Still maintain audits and test trust conditions |

Scores **illustrate reasoning**, not actual risk on any real cluster.

### 18.2. Threat Record Template for Backlog Tracking

```text
THREAT-ID: TM-WI-007
Asset: Secrets in namespace payments; DB credentials
Assumed entry point: RCE in invoice-api
Source identity: payments/invoice-api
Path: RCE -> readable token -> Kubernetes API ->
      RBAC permits Secret read -> target credential valid
Unverified conditions: network reachability to Kubernetes API,
                       all existing RoleBindings/ClusterRoleBindings
Impact: potential reading of credentials beyond API needs
Existing controls: image scanning, non-root
Gaps: unnecessary token auto-mount, overly broad RBAC
Actions: disable automount, narrow RBAC, check audits, patch RCE
Owners: application owner + platform owner + security owner
Completion evidence: updated manifest, RBAC review, authorized can-i tests,
                     verified telemetry
Status: OPEN / IN_PROGRESS / VERIFIED
```

This template forces reviewers to specify **unknown conditions**, preventing exaggerated claims such as “stealing a token guarantees cluster compromise”.

## 19. Case-Based Exercises with Guided Solutions

### Case 1 — Service Account Token Valid Yet Denied by RBAC

The security team observes service account `payments/invoice-api` generating repeated `list secrets` requests returning HTTP 403. The API never needs to call the Kubernetes API.

**Questions:**

1. Can we conclude Secrets were exposed?
2. Which control blocked the operation?
3. What should be investigated and fixed?

**Answer hint:**

1. No. HTTP 403 typically indicates the request was denied; that log alone does not prove data was returned.
2. If audit confirms denial at authorization, RBAC/authorizer blocked that specific operation.
3. Inspect app behavior, process events, Pod metadata, where tokens are mounted, and API needs. Disable automount if unneeded, patch the anomalous entry point, tighten networking/audits, and check whether other accounts or credentials were abused.

### Case 2 — Over-Broad Cloud Role Despite Minimal Kubernetes RBAC

Pod `analytics/report-worker` lacks Kubernetes Secrets read access and runs non-root. It uses cloud workload identity to read object storage. However, the cloud role allows reading many unrelated buckets.

**Question:** Where does the lateral movement path exist?

**Answer hint:** Through **cloud IAM**, without needing Kubernetes Secrets rights. If the process is compromised and uses the valid cloud identity, access can occur within the cloud role's scope. Tighten trust mappings, role resources/actions, identity endpoint controls, cloud audits, and bucket/prefix separation. Kubernetes RBAC still matters, yet does not govern cloud permissions independently.

### Case 3 — Two Pods in Different Namespaces Sharing Credentials

`invoice-api` in `payments` and `report-worker` in `analytics` share one DB user permitted to read/write the entire schema.

**Question:** Do Kubernetes namespaces isolate the two applications sufficiently?

**Answer hint:** No. Both applications present the same DB identity. If credentials leak on one side, the DB sees the same principal; blast radius depends on DB grants and networking. Separate DB users/schema permissions, restrict networking, audit, rotate credentials, and eliminate shared identities.

### Case 4 — Losing a Token Does Not Mean Losing Long-Term Access

A Pod is suspected of leaking a projected service account token. Operations deletes the Pod and considers the incident closed. The system also mounts a long-lived API key in a Secret, and audits show unusual cloud requests.

**Question:** What else must be done?

**Answer hint:** Verify token validity/binding conditions and audits; check whether the token was used. For the API key and other credentials, assess leak exposure, rotate/revoke at each respective service, identify accessed resources and live sessions. Also investigate the entry point, policies, networking, image, and node. Deleting the Pod does not automatically revoke other credentials.

### Case 5 — Anomalous Process Observed on the Node

A runtime sensor alerts that a compromised container attempted to access host resources. Shortly afterward, an unexpected process appears on the node.

**Question:** How does the investigation scope change?

**Answer hint:** Escalate suspicion from Pod to **node**; investigate co-located workloads, kubelet/runtime logs, node credentials, and connections to the control plane/cloud. Do not declare cluster compromise without evidence; isolate and rebuild the host per playbook while collecting evidence.

### Case 6 — New Release Introduces Unusual API Calls

After a release, `config-observer`'s service account begins executing `get configmaps` on `public-settings` as intended and authorized. However, a detector alerts because the workload previously never called the Kubernetes API.

**Question:** Is this an attack?

**Answer hint:** Inconclusive from the alert alone. Reconcile against change records, Roles and RoleBindings, source/digest, endpoints, timestamps, and other anomalies. Update detector baselines when legitimate behavior changes; never auto-ignore new behaviors without review.

## 20. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| “Compromising one Pod compromises the whole cluster.” | Depends on identity rights, shared resources, network, node, and policies; verify step by step. |
| “A valid K8s service account token equals `cluster-admin`.” | Tokens authenticate identity; authorization governs that identity's rights. |
| “Bound/short-lived tokens cannot be copied and used elsewhere.” | Bearer tokens can be presented from other contexts while valid and accepted; binding/TTL reduce risk. |
| “Using separate namespaces stops lateral movement.” | Kubernetes namespaces do not block networking, shared credentials, or cloud rights automatically. |
| “No Kubernetes RBAC means cloud data cannot be read.” | Cloud IAM, DB roles, and API permissions are separate authorization systems. |
| “With mTLS, authorization isn't needed.” | mTLS authenticates and protects the channel; business permissions must still be enforced at the target. |
| “NetworkPolicy blocks all identity abuse.” | It controls only network paths within dataplane scope; target permissions must still be constrained. |
| “An image with zero CVEs is safe from credential theft.” | Logic bugs, runtime rights, secret exposure, and CI/identity misconfigs still pose risks. |
| “Deleting a compromised Pod revokes all credentials.” | Depends on token lifecycle, DB/API keys, cloud sessions, IdPs, and source artifacts. |
| “403 means data was leaked.” | Normally indicates denial; verify status codes and other evidence before claiming success. |
| “Running non-root eliminates token theft risks.” | Unprivileged processes can still read credentials provisioned to themselves. |

## 21. Workload Identity Threat Modeling Checklist

Use as a review checklist for new workloads or permission changes:

- [ ] Probable entry points and target data/assets are documented.
- [ ] All identities used by the workload are known: Kubernetes, cloud, DB, mTLS, API keys, CI/registry.
- [ ] A Principal → Credential → Destination → Action map with owners exists.
- [ ] Credentials are not shared across workloads without clear justification and compensating controls.
- [ ] Kubernetes API tokens are not auto-mounted when the app does not call the API.
- [ ] Service accounts hold least-privilege RBAC, reviewed across both RoleBindings and ClusterRoleBindings.
- [ ] Sensitive permissions are audited: Secrets, Pod/Deployment creation, exec/attach, TokenRequest, and RBAC escalation.
- [ ] Cloud trust policies bind exact workload/subject/audience; cloud roles scope resources/actions.
- [ ] Projected/temporary tokens have bounded lifetimes, rotation, and leakage response plans.
- [ ] Secrets are absent from images, build logs, debug logs, and unnecessary shared volumes.
- [ ] NetworkPolicy/egress policies reflect true communication flows and are enforced by CNI.
- [ ] Permissions at target DBs/APIs are scoped, not relying on networking alone.
- [ ] Containers restrict Linux privileges, and nodes/kernel/runtime remain patched.
- [ ] API/cloud/DB audits and runtime telemetry trace identities to Pod UID/node/image digest.
- [ ] Runbooks exist for isolation, revoke/rotate, evidence preservation, and recovery verification.
- [ ] Each attack path lists preconditions, priority, owner, and closure evidence.

## 22. Key Terminology

- **Lateral movement:** expanding from an accessed context to other resources or systems via privileges, credentials, or trust relationships.
- **Initial foothold:** the first position where an unauthorized actor gains access or control.
- **Workload identity:** an identity assigned to an application, container, Pod, or service to authenticate to other systems.
- **Bearer token:** a credential accepted based on possession and presentation of a valid token; must be protected against copying.
- **Audience:** the intended target service or service group for which a token is issued.
- **Issuer:** the entity issuing identities/tokens that verifiers must trust.
- **Kubernetes service account:** a Kubernetes identity used by workloads and corresponding API requests.
- **Projected service account token:** a token mounted into a Pod via a projected volume, typically carrying bounded lifetime, audience, and object binding.
- **RBAC:** Kubernetes authorization mechanism based on Roles/ClusterRoles and bindings.
- **Workload identity federation:** a trust relationship enabling workload identity authentication/exchange between an issuer and another provider under defined conditions.
- **mTLS:** Mutual TLS authenticating both ends of a connection via certificates while protecting data in transit.
- **NetworkPolicy:** a policy selecting Pods and specifying allowed ingress/egress flows, requiring CNI/dataplane support.
- **Blast radius:** the potential scope of impact when an identity or component is compromised.
- **Attack path:** a chain of steps and preconditions allowing an actor to progress from an entry point to an objective.
- **STRIDE:** a mnemonic prompting threat categories: spoofing, tampering, repudiation, information disclosure, denial of service, elevation of privilege.
- **Defense in depth:** multiple control layers jointly reducing likelihood and consequences if one layer is bypassed.

## 23. Connecting to the DevSecOps Container Lifecycle

Lateral movement is not solely a running-Pod problem. It can stem from unverified artifacts, overly broad CI/registry permissions, secrets baked into layers, misconfigured service accounts, or over-provisioned cloud IAM roles.

Keep four questions across the entire lifecycle:

1. **Build and supply chain:** are artifacts, SBOMs, dependencies, digests, and provenance verified? Are CI/registry identities rightly scoped?
2. **Deploy:** can service accounts, admission policies, token mounts, RBAC, secrets, networking, or node placement create abuse paths?
3. **Runtime:** if an app process is compromised, which credentials remain usable, what do target services permit, and does telemetry catch anomalous calls?
4. **Incident response:** which identities must be revoked, which resources were affected, did impact cross Pod/node/namespace bounds, and how do we recover from trusted artifacts?

**Key takeaway:** lateral movement viability is governed by a **chain of preconditions across execution rights, credentials, trust, authorization, and networking**. Threat modeling must explicitly document each condition, evidence, and matching defensive layer. By doing so, DevSecOps teams shrink the **blast radius** of a compromised workload and respond using hard facts instead of guessing from an isolated alert.
