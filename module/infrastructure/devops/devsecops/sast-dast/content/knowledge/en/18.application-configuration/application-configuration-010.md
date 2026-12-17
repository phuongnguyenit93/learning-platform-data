# Distinguishing Application Configuration from Container and Infrastructure Scanning Scope

## Objectives and Context

An API can return every HTTP security header yet run inside a container whose OS library carries known CVEs; conversely, a container image with zero scanner-reported CVEs can deploy an application exposing management endpoints to the public. A Kubernetes cluster enforcing strict `NetworkPolicy` rules also never replaces object-level authorization (BOLA) in application code. When teams plug multiple scanners into CI/CD without separating **asset layers, inputs, execution conditions, and evidence types**, they risk getting a "green" pass for the wrong question.

This lesson belongs to the **Application Configuration** chapter of the **DEVSECOPS_SAST_DAST** module. The overarching goal is distinguishing **SAST** (static security analysis such as **Semgrep** and **CodeQL**) from **DAST** (testing running applications such as **ZAP**), verifying and triaging false alerts, and embedding appropriate checks into pipelines. This lesson expands from application config to **container images, runtime/orchestration, infrastructure, and cloud**, focusing on **responsibility boundaries across scan types**.

After this lesson, you will be able to:

1. Classify which settings belong to the **application**, **image/build**, **container runtime**, **Kubernetes/orchestrator**, or **infrastructure/cloud**.
2. Explain what **SAST, DAST, SCA, image scans, secret scans, IaC scans, and runtime posture assessments** observe versus what they **cannot prove**.
3. Distinguish **repository-declared configurations** from **effective runtime configurations** in live deployments, including environment variables, profiles, secrets, gateways, and policies.
4. Read and correlate examples across **Spring Boot**, **Dockerfiles**, **Kubernetes manifests**, and **Terraform**, identifying who fixes bugs at each layer.
5. Build test matrices and evidence linking **commit → image digest → deployment → HTTP response**, managing TP/FP/FN and coverage gaps.
6. Structure CI/CD pipelines with per-layer quality gates, never treating `0 findings` from one scanner as proof that other layers are safe.

> **Practical principle:** Inspect only source, images, clusters, and resources authorized by the owner. Never scan out-of-scope networks, alter live firewalls/IAM, deploy sample manifests to production, or print secrets into logs. Hostnames, accounts, digests, cluster names, and outputs below are **illustrative samples**, not descriptions of any live system.

## 1. Application Configuration Does Not Equal Container or Infrastructure Configuration

### 1.1. Dividing Responsibilities by Asset Layer

| Layer | Example Configurations / Assets | Core Security Question | Typical Owner |
| --- | --- | --- | --- |
| **Application** | Spring Security filter chains, CORS, CSRF, authz, Actuator, logging, cookies, profiles | Are requests authenticated, authorized, and validated properly? | Application/backend team |
| **App dependencies** | Maven/Gradle dependencies, Java libraries, generated code | Which components have known advisories and how are they used? | App team + AppSec |
| **Build & container image** | Dockerfile, base image, JRE, OS packages, copied files/secrets | What built the image, default user, and risky packages present? | App/platform/build team |
| **Container runtime** | Live UID, mounts, capabilities, seccomp, env vars, limits | What actual privileges and resources does the running container hold? | Platform/SRE |
| **Orchestrator** | Kubernetes Deployments, Pod `securityContext`, ServiceAccounts, NetworkPolicies, Ingress | How are Pods privileged, isolated, and routed? | Platform/Kubernetes owner |
| **Host/node** | Kernel, container runtime, kubelet, OS patching | Are nodes and isolation layers patched and configured cleanly? | Infrastructure/SRE |
| **Cloud/IaC** | Terraform, IAM, security groups, subnets, managed DBs, load balancers | How are connectivity, service permissions, encryption, and exposure set? | Cloud/platform/security |
| **Edge & network** | WAF, CDN, TLS termination, reverse proxies, API gateways | How are entry points, rate limits, headers, and forwarded identities enforced? | Edge/network/platform |
| **Runtime & observability** | Logs, traces, admission controllers, policy audits | Which policies actually run, and is there drift or anomalous behavior? | SRE/AppSec/operations |

Layer boundaries do not always align neatly with team boundaries: apps may receive cookie flags from reverse proxies, TLS may terminate at load balancers, or Helm charts may mix Deployments with app settings. **Identify where a security decision takes effect**, not merely where a config line sits.

### 1.2. "From Code to Request" Diagram

~~~mermaid
flowchart TD
    A["Source code + app config + dependencies"] --> B["CI build / SAST / SCA / secret scan"]
    B --> C["Container build + OS/JRE layers"]
    C --> D["Registry image digest + image scan"]
    D --> E["IaC / Helm / Kustomize / Kubernetes admission"]
    E --> F["Running pod/container + node/cluster/cloud policies"]
    G["DNS / CDN / WAF / LB / Ingress / TLS"] --> F
    F --> H["Application runtime + auth / business handlers"]
    I["Browser / API client / ZAP"] --> G
    H --> J["DB / object storage / message queue"]
    K["Runtime policy/logs/observability"] -. "Observe" .-> F
    K -. "Correlate" .-> H
~~~

Findings at one layer can **affect** another yet never substitute for evidence at the other layer. For example:

- `server.ssl.enabled: true` in app config **does not verify** public TLS when TLS terminates at the load balancer.
- An image scanner reporting an OS library CVE **does not prove** DAST endpoints can exploit that CVE.
- Running a Kubernetes Pod as non-root **does not fix** an API lacking object-level authorization.
- ZAP observing `https://staging.example.test` with good headers **cannot tell** which kernel version the host node runs.
- SAST flagging `csrf.disable()` in a test branch **does not prove** that branch runs in production.

### 1.3. Three Facts Required for Every Finding

1. **Asset:** file/source, dependency, image digest, workload, host, cloud resource, or HTTP endpoint?
2. **Effective context:** which commit, profile, environment, namespace, policy, container image, and timestamp?
3. **Evidence and impact:** did a scanner match a static pattern, a package version, a runtime misconfiguration, or live request behavior?

Without these three facts, "critical" or "passed" summaries are easily over-interpreted.

## 2. Classifying Tools by What They Observe

### 2.1. Tool Scope Matrix

| Method | Typical Inputs | Appropriate Findings | Cannot Conclude Alone |
| --- | --- | --- | --- |
| **SAST** (Semgrep, CodeQL) | Source code, project models, supported config files | Code patterns, taint/dataflow, API misuse, in-repo config flaws | Active runtime profiles, OS CVEs, or live cloud policies |
| **SCA / dependency scan** | Maven/Gradle lockfiles, SBOMs, dependency trees | Library versions with advisories, licenses if supported | Whether flaws are reachable/exploitable in live deployments |
| **Secret scan** | Source, commit history, or designated artifacts | Accidental credentials/keys/tokens | Secrets outside scanned scope or whether keys remain active |
| **Container image scan** (Trivy, Grype, etc.) | Image layers/filesystems/SBOMs and vuln DBs | Known CVEs in OS packages/deps, basic image issues | Which image actually runs, runtime privileges, network/IAM, or exploitability |
| **Dockerfile/config lint** | Dockerfiles, build metadata | `USER root`, careless `ADD/COPY`, unpinned tags, best practices | Kubernetes runtime overrides or live filesystem contents |
| **IaC static scan** (Checkov, tfsec, or equivalents) | Terraform/CloudFormation/K8s manifests/rendered Helm | Public ingress, overly broad perms, missing declared controls | Live cloud drift or external policy overrides |
| **Kubernetes config/policy checks** | Pod/Deployment/NetworkPolicy/RBAC/admission configs | Privileged pods, capabilities, `runAs*`, ServiceAccounts, isolation | App logic, image CVEs (unless image scanned), or CNI enforcement |
| **Cloud posture/host/runtime scan** | Authorized cloud APIs or node/cluster runtime | Live IAM, exposed services, patch levels, runtime drift | App request authorization or source-level flaws |
| **DAST** (ZAP) | Running URLs/apps, HTTP traffic, authorized flows | Runtime/response issues: headers, auth/sessions, in-scope injections | Base OS image CVEs, internal IaC, or unvisited code paths |
| **Manual review / integration tests** | Policies, code, deployment manifests, fixtures/principals | Business rules, cross-layer behavior, false positives, gaps | Full coverage if test plans lack breadth |

**Semgrep** scans YAML and select configs when supported by rules/languages; **CodeQL** relies on language databases and program models. Never assume CodeQL scans every `application.yml`/Terraform file, or Semgrep resolves runtime environment variables, Helm templates, or live execution.

**Trivy** supports multiple modes—image, filesystem, IaC/config, SBOM, and others depending on version/settings. Saying "Trivy scanned it" requires stating **mode and target**: an `image` scan never covers live cloud runtime resources.

### 2.2. Same Word "Scan", Different Questions

~~~mermaid
flowchart TD
    A{"What do you want to verify?"} -->|Dangerous code patterns/taint?| B["SAST + code review"]
    A -->|Dependency CVEs/advisories?| C["SCA + SBOM / version evidence"]
    A -->|Vulnerable packages in image?| D["Image scanner on image digest"]
    A -->|Weak manifests/IaC?| E["IaC / K8s policy scanner"]
    A -->|Live host/cloud state?| F["Runtime/cloud posture + owner logs"]
    A -->|Live application HTTP behavior?| G["DAST + integration/browser tests"]
    B --> H["Triage impact + owner + remediation"]
    C --> H
    D --> H
    E --> H
    F --> H
    G --> H
~~~

### 2.3. Three Common Misconceptions

**Mistake 1 — "ZAP is green, so the Docker image has no CVEs."** ZAP inspects in-scope HTTP traffic. It does not inspect OS packages inside the image filesystem. Scan the exact running image digest and triage applicability.

**Mistake 2 — "Image scan found zero CVEs, so the API is safe."** A route `GET /orders/{id}` can leak another user's orders via BOLA completely invisible to image scanners. Use SAST/DAST/integration tests with users A/B.

**Mistake 3 — "IaC scan passed, so production matches the repo."** Live resources can suffer manual drift, runtime policy overrides, or lag behind scanned commits. Verify **plan/apply provenance and drift** within authorized scope.

## 3. Application Configuration: Properties Owned at the App Layer

### 3.1. Illustrative Spring Boot Example

~~~yaml
# application-staging.yml: training sample, do not deploy verbatim to prod.
server:
  forward-headers-strategy: framework
  servlet:
    session:
      cookie:
        secure: true
        http-only: true
        same-site: lax

management:
  endpoints:
    web:
      exposure:
        include: "health,info"
  endpoint:
    health:
      show-details: never

logging:
  level:
    root: INFO
~~~

This is **one config sample**; property support and effects depend on Spring Boot version, web stack, proxy topology, and profiles. Never assume safety from these lines alone. Verify:

- Does **Spring Security** enforce authentication/authorization on sensitive routes?
- Do cookie flags appear on **live HTTP responses**?
- Is HTTP→HTTPS handled properly at the ingress/LB?
- Should `/actuator/health` be public per policy, and does it omit internal details?
- Does the gateway overwrite response headers or cookies?
- Does CORS restrict origins/credentials strictly as needed?
- When production profiles run, do environment variables override anything?

### 3.2. Risks Found in Application Configuration

| Configuration / Control | Risk if Misconfigured | Where to Verify |
| --- | --- | --- |
| **Authentication/authorization** | Sensitive routes or objects unprotected | Spring Security/code review + DAST/integration |
| **CORS** | Untrusted origins read resources in credentialed contexts | Config review + browser preflight/responses |
| **CSRF** | State-changing browser calls abuse ambient cookies | Security config + authorized write tests |
| **Cookies/Sessions** | Missing `Secure`/`HttpOnly`, unrotated/uninvalidated sessions | App config + HTTP response/session tests |
| **Management endpoints** | Actuator/info/metrics/env or debug pages exposed | Config + scoped endpoint DAST |
| **Error handling** | Stack traces, secrets, internal paths leaked to clients | Code + response tests |
| **Logging/redaction** | Tokens/API keys/PII written to app logs | Source review + authorized log samples |
| **Outbound TLS** | Hostname/cert verification disabled; expands SSRF impact | Source/config + integration |
| **Secrets/data sources** | Hardcoded passwords or wrong secret sources | Secret scans + config review + runtime sources |
| **Business feature flags** | Debug/admin features accidentally active in deployment | Source config, effective runtime config, behavior |
| **Rate limiting** | Excessive abuse allowed or valid users blocked | Gateway/app policies + runtime metrics |

**Never disable CSRF mechanically** simply because an API returns JSON. Whether CSRF applies depends on browser auto-sent credentials (cookies/sessions), auth mechanisms, and threat models. Nor assume `SameSite` or CORS replaces CSRF controls.

### 3.3. Separating Declared Configuration from Effective Configuration

In the repository:

~~~yaml
security:
  admin-api-enabled: false
~~~

Yet in staging/production, a higher-precedence environment variable, profile, or secret/property source overrides it to **true**. A scanner reading only `application.yml` accurately reports **the file's state** yet gets the **effective state** wrong.

Sources to reconcile (framework-dependent):

1. Default properties bundled in the app artifact.
2. `application-<profile>.yml` and the active profile(s).
3. Environment variables, CLI args, ConfigMaps, or secret stores.
4. Gateway/service-mesh injected request context settings.
5. Dynamic flags in config services or databases.
6. Runtime server settings and observable HTTP responses.

**Exact precedence varies by framework/version**; never assert one precedence table holds across all projects. Inspect **authorized diagnostics or behavioral evidence** to verify effective config **without leaking secrets into reports**.

### 3.4. Headers and TLS Example: Fix at the Right Layer

Suppose ZAP observes an HTTP response missing `Strict-Transport-Security`. Possibilities include:

- The app does not emit HSTS.
- The reverse proxy/LB assigned to emit it is misconfigured.
- One API gateway branch skips the header-injection middleware.
- The response is a WAF block/error page rather than an app response.
- The target was queried over plain HTTP or a context where HSTS doesn't apply as expected.

**HSTS applies only when received by browsers over HTTPS**, and parameters (`max-age`, `includeSubDomains`, `preload`) require policy review. Never ask developers to edit `application.yml` when the defect resides in **ingress**, nor assume ingress protects everything without observing live paths.

### 3.5. DAST Tests Live Behavior Rather Than Guessing Source

An authorized browser/ZAP request:

~~~http
GET /api/me HTTP/1.1
Host: staging.example.test
Accept: application/json
Cookie: SESSION=<REDACTED_TEST_COOKIE>
~~~

Expected response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Strict-Transport-Security: max-age=31536000

{"id":"fixture-user-A","displayName":"Demo A"}
~~~

This is an **illustrative sample**. One response alone cannot reveal whether the app or edge injected HSTS, or how session revocation works. Assessing auth/sessions requires **positive/negative tests** with test accounts; assessing config origins requires checking with owners and authorized configs.

## 4. Container Image and Dockerfile Scope

### 4.1. An Image Is Not a Running Container

A **container image** is an immutable bundle of filesystem layers and default metadata. A **running container** adds real user/UID settings, environment variables, volume mounts, runtime security options, network namespaces, capabilities, and orchestrator-enforced limits.

| Image / File Input | Running Container / Runtime | Consequence |
| --- | --- | --- |
| Dockerfile `USER 10001` | Pod may override `runAsUser` | Verify **effective UID** |
| Image contains OS library vX | Runtime may mount files or pull a different image | Scan the **exact running digest** |
| Dockerfile copies zero secrets | Secrets injected via env/volumes at runtime | Image scans miss runtime-injected secrets |
| `EXPOSE 8080` | Pod Service/Ingress and cloud firewalls govern exposure | `EXPOSE` never publishes ports to the Internet |
| Image declares HTTPS port | LB may terminate TLS before the pod | Identify the TLS trust boundary |
| Image defines `HEALTHCHECK` | Kubernetes readiness/liveness probes govern pods | Does not replace functional/app health checks |
| Image scan flags a CVE | Runtime may or may not execute vulnerable path | Triage reachability and impact |

One image can run across multiple namespaces/clusters with **different operational risks**; never copy image scan conclusions blindly across deployments.

### 4.2. Illustrative Risky Dockerfile

~~~dockerfile
# INTENTIONALLY RISKY ILLUSTRATION — do not use in production.
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY . /app
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "app.jar"]
~~~

Items to review:

- `COPY .` risks copying **`.env`, private keys, caches, and unnecessary source** without strict build contexts and `.dockerignore`.
- Omitting `USER` means inheriting the base image's default user; **do not assume** every base image runs as root, yet flag it for verification.
- Mutable base image tags can **re-point to different digests** over time; pin digests and verify provenance per policy.
- Lacks evidence of package patch levels, SBOMs, or dependency provenance.
- Image scans know nothing of backend business policies even with zero CVEs.

`EXPOSE 8080` is purely Dockerfile metadata—**it does not open port 8080 externally**.

### 4.3. Minimal Hardened Dockerfile Sample (Conditional)

~~~dockerfile
# Minimal example; base image/tag must be verified and
# pinned by digest from a trusted registry in real pipelines.
FROM eclipse-temurin:21-jre
WORKDIR /app

# Artifact built in an isolated stage, avoiding copying whole workspace.
COPY --chown=10001:10001 build/libs/service.jar /app/service.jar

USER 10001:10001
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/service.jar"]
~~~

This sample omits full build/signing/SBOM pipelines. Verify:

- Base images are actively maintained, from trusted registries, pinned by approved digests, and patched for vulnerabilities.
- Artifacts build deterministically from the target commit without copying workspace secrets.
- The non-root user can **actually read** the JAR and write to required temp/mount paths.
- Never rely on mutable tags to match running workloads.
- Read-only root filesystems, seccomp, capabilities, and resource limits are enforced at **runtime/orchestrator** layers where fitting.
- Process permissions and APIs continue functioning properly after Dockerfile edits.

`USER 10001:10001` is container hardening—**it does not stop SQL injection, XSS, or BOLA**.

### 4.4. What Do Image Scanners Detect?

An image scanner typically:

1. Reads image layers or metadata from registries/local stores.
2. Inventories OS packages, certain language dependencies, and SBOMs.
3. Matches versions against advisory/vulnerability databases at **scan time**.
4. Reports CVEs, packages, installed/fixed versions, severities, and fix availability.
5. Optionally runs config/secret checks **when corresponding modes are enabled**.

Never infer:

- **CVE present = externally exploitable** in the running application.
- **Zero CVEs = secure app**, since scanners miss logic flaws, authorization bugs, and zero-days.
- **Updated base image = clean app dependencies**.
- **Scanned local tag = scanned production image**, unless digests match identically.

### 4.5. CVEs and Misconfigurations Are Distinct Finding Types

| Example | Classification | Remediation Direction |
| --- | --- | --- |
| OS library in image has CVE | Image/component vulnerability | Check package/version, fix availability, runtime context |
| App adds `Access-Control-Allow-Origin: *` against policy | App/edge CORS config | Identify header emitter and credential interactions |
| Dockerfile/Pod runs with elevated privileges | Build/runtime security config | Drop privileges to least needed by workload |
| Cloud security group opens SSH to `0.0.0.0/0` | Cloud/IaC network exposure | Network/IAM owner restricts allowed sources |
| `GetOrder` API leaks another tenant's record | Application BOLA | Fix server-side authz and add regressions |
| Ingress TLS certificate untrusted | Edge/TLS runtime config | Fix chain/host/termination; never disable verification |

Never dump every image finding into a "SAST bug" ticket, nor label missing HTTP headers a container CVE.

## 5. Container Runtime and Kubernetes Configuration

### 5.1. Privileges Take Effect at Runtime

A Java image may default to a non-root user, yet a Kubernetes manifest can override attributes, mount extra volumes, attach ServiceAccounts, or open network paths. Distinguish:

- **Image config:** packaged defaults (entrypoint, env, user, workdir).
- **Pod/container runtime config:** `securityContext`, volumes, network namespaces, Linux capabilities, seccomp, resource limits.
- **Cluster policies:** Pod Security Admission, validating/mutating admission controllers, RBAC, NetworkPolicies, and external policy engines.
- **Effective runtime state:** configuration after admission/mutation, scheduled pod specs, actual image digests, and node states.

A flaw flagged in a raw manifest **might be blocked or mutated by admission controllers**; conversely, never assume admission fixes everything automatically. Inspect **effective configuration** to confirm.

### 5.2. Illustrative Hardened Deployment

~~~yaml
# Condensed for illustration; replace image with an approved reviewed digest.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-demo
  namespace: training
spec:
  replicas: 2
  selector:
    matchLabels:
      app: orders-demo
  template:
    metadata:
      labels:
        app: orders-demo
    spec:
      automountServiceAccountToken: false
      containers:
        - name: app
          image: registry.example.test/orders@sha256:<REVIEWED_DIGEST>
          ports:
            - containerPort: 8080
          securityContext:
            runAsNonRoot: true
            runAsUser: 10001
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
            seccompProfile:
              type: RuntimeDefault
          resources:
            requests:
              cpu: "100m"
              memory: "256Mi"
            limits:
              cpu: "500m"
              memory: "512Mi"
          volumeMounts:
            - name: temp
              mountPath: /tmp
      volumes:
        - name: temp
          emptyDir:
            sizeLimit: 64Mi
~~~

**Educational example—do not deploy directly:** `<REVIEWED_DIGEST>` must be replaced with a real verified digest; namespaces, ports, memory, file permissions, and write paths must be validated. Apps may need writable temp, cert, or truststore paths; `readOnlyRootFilesystem` without writable mounts will crash them. `emptyDir` does not replace quotas/retention and varies in backing storage.

Key attributes to verify:

| Attribute | What It Protects | What You Must Not Infer |
| --- | --- | --- |
| `runAsNonRoot`, `runAsUser` | Reduces risk of running as UID 0 | Does not fix app authorization bugs |
| `allowPrivilegeEscalation: false` | Blocks certain process privilege escalation paths | Does not guarantee kernel/node has zero CVEs |
| `capabilities.drop: ["ALL"]` | Drops default container Linux capabilities | Does not replace Kubernetes API/IAM access controls |
| `seccompProfile: RuntimeDefault` | Applies runtime default syscall filter | Does not prove app lacks command injection |
| `readOnlyRootFilesystem: true` | Prevents writes to container rootfs | Does not block writes to writable mounted volumes |
| `automountServiceAccountToken: false` | Prevents auto-mounting default ServiceAccount token | Does not tighten RBAC if workload holds other credentials |
| `resources.requests/limits` | Scheduler reservations and runtime resource caps | Does not replace app rate limiting or DoS testing |

### 5.3. ServiceAccounts, RBAC, and Workload Identity

Containers calling Kubernetes APIs or cloud services use **ServiceAccount tokens**, workload identities, or mounted secrets. These permissions are **completely separate** from end-user roles inside the application.

For example, end-user A can only view their own orders in the app, while the Pod's ServiceAccount holds `list secrets` across the namespace. **Over-broad runtime identity** increases blast radius upon container compromise, yet **does not automatically mean the HTTP API has BOLA**.

Review separately:

1. Does the workload genuinely need Kubernetes API access?
2. Do RBAC rules restrict verbs/resources/namespaces to least privilege?
3. Which ServiceAccount/identity is **bound to running Pods**?
4. Are tokens mounted into containers that never use them?
5. Do cloud IAM mappings grant unintended cross-project or cross-account access?
6. Do shared accounts widen blast radius across multiple workloads?

Scanning Docker images **cannot reveal** RBAC bindings or cloud roles attached to running pods. Combine IaC/Kubernetes policy scans with runtime evidence.

### 5.4. NetworkPolicy and Service Exposure

Pods should accept traffic strictly from architecturally valid sources. The example below **illustrates ingress restriction only**, not a complete cluster policy:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-ingress
  namespace: training
spec:
  podSelector:
    matchLabels:
      app: orders-demo
  policyTypes: ["Ingress"]
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: approved-client
      ports:
        - protocol: TCP
          port: 8080
~~~

`approved-client` Pods in the **same namespace** match the rule above; cross-namespace sources require explicit namespace selectors if permitted. Note:

- **NetworkPolicies take effect only if the CNI/network plugin supports and enforces them.**
- This policy **does not** restrict egress because only `Ingress` is declared.
- Never assume a `ClusterIP` Service is unreachable outside intended apps without checking network topology.
- Ingress controllers, service meshes, and cloud firewalls form separate layers to reconcile.
- Overly tight policies can break health checks, metrics scraping, or valid integrations.

Never apply sample NetworkPolicies straight to production to "see if they block traffic". Test in isolated environments, map required flows, and coordinate with owners.

### 5.5. Manifest Scanning vs. Runtime Inspection Are Two Different Points in Time

| Question | Static Manifest / IaC Scan | Runtime / Kubernetes Evidence |
| --- | --- | --- |
| Is `privileged: true` written in scanned YAML? | Detectable statically | Confirms whether live Pod runs privileged |
| Did admission mutate `securityContext`? | Cannot know reliably from raw YAML | Inspect effective `PodSpec` and admission events |
| Which image digest actually runs? | Manifest may specify mutable tag or digest | Live Pod `imageID`/digest and rollout status |
| Which kernel runs on nodes? | Invisible in Deployment manifests | Node inventory/runtime scan |
| Is `NetworkPolicy` enforced? | Checks syntax and rule structure | CNI capability, policy enforcement, authorized tests |
| What permissions does RBAC grant? | Reads manifests present in repo | Effective `Role`/`RoleBinding`/`ClusterRoleBinding` |
| Where do secrets inject from? | Shows refs/configs in manifests | CSI/SecretManager/Pod mounts and authorized RBAC checks |

## 6. Infrastructure and Cloud: Broader Than One App or Container

### 6.1. Sources That Alter Exposure

At the infrastructure layer, the exact same app becomes safer or riskier depending on:

- **Load balancers and ingresses:** public/private visibility, TLS termination, listeners, path routing, request limits.
- **Security groups/firewalls:** open ports, source allowlists, egress rules, internal service connectivity.
- **IAM:** service roles, policies bound to workloads/nodes, key rotation, cross-account trusts.
- **VPCs/subnets/routing:** public IPs, NATs, peering, private endpoints, network segmentation.
- **Managed databases/storage:** public access flags, auth/encryption, bucket policies, backup permissions.
- **DNS/certificates:** hostnames, trust chains, HTTPS/h2/mTLS hop configurations.
- **Nodes/hosts:** OS/kernel patches, container runtime configs, control plane and worker node health.
- **Audits/monitoring:** cloud API audit logs, alerting, policy enforcement, drift detection.

You cannot verify any of these simply by pointing ZAP at one HTTP URL.

### 6.2. Illustrative Terraform Exposure Misconfiguration

~~~hcl
# RISK ANALYSIS ILLUSTRATION ONLY — DO NOT APPLY.
# Suppose this security group attaches to a host running SSH.
resource "aws_security_group" "example_ssh" {
  name        = "example-ssh-review"
  description = "Training example"
  vpc_id      = var.vpc_id

  ingress {
    from_port   = 22
    to_port     = 22
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }
}
~~~

An IaC scanner flags inbound SSH from all IPv4 addresses. **Do not jump straight to "the internet can SSH into the host"**: actual reachability depends on attachments, route tables, NACLs, public IPs, and upstream controls. Still, such a permissive rule is a **high-likelihood network policy violation** under most threat models, warranting owner review and source tightening rather than waiting for DAST to exploit SSH.

Conversely, a tightly restricted security group never proves the app is free of RCE, SQL injection, or logic bugs reachable from **permitted clients**.

### 6.3. Declarative IaC Differs from Live Cloud State

~~~mermaid
flowchart LR
    A["Terraform / Helm / manifests in repo"] --> B["Static IaC scanner"]
    A --> C["Plan / render / deployment approval"]
    C --> D["Apply / Kubernetes admission / cloud APIs"]
    D --> E["Effective deployed resources"]
    F["Manual changes / defaults / managed policies"] --> E
    E --> G["Runtime/cloud posture & drift checks"]
    B --> H["Declared-state findings"]
    G --> I["Effective-state findings"]
    H --> J["Triage with resource identity + version"]
    I --> J
~~~

Key distinctions:

- **Raw Terraform source** contains variables, modules, and dynamic blocks scanners may not fully resolve.
- **Terraform plans** reveal intended resource changes yet do not guarantee apply succeeded.
- **Helm chart templates** must be rendered with target values/profiles before manifest scans make sense.
- **Live cloud state** can drift via console edits, provider defaults, or reconciliation delays.
- **External policies** outside the repo can tighten or weaken protections.

A "public security group ingress" finding must reference **resource ID, environment, plan/commit, timestamp, effective state, and owner**—never merely `network.tf`.

### 6.4. Cloud Misconfigurations Are Not Container Vulnerabilities

| Finding | Layer | Never Mislabel As |
| --- | --- | --- |
| Over-broad `*` IAM role permissions | Cloud identity/IaC | "CVE in container image" |
| Misconfigured public storage bucket | Cloud storage | "HTTP header issue" |
| Unpatched node kernel CVE | Host/node | "Every container image has this CVE" |
| Privileged Pod | Runtime/K8s | "API has broken authorization" |
| Missing bucket encryption | Cloud data at rest | "Application TLS is broken" |
| Reverse proxy missing HSTS | Edge/browser response | "Node needs a kernel update" |

Each weakens defense in depth along an attack chain, yet **root fixes and required evidence** differ completely.

## 7. Effective Deployed Configuration: Verifying Along the Deployment Chain

### 7.1. Four Easily Confused Concepts

| Concept | Question | Example |
| --- | --- | --- |
| **Declared state** | What does the repo intend? | `application-prod.yml` disables admin endpoint |
| **Built artifact** | What is inside the compiled JAR/image? | JAR from commit A, image digest D |
| **Deployed state** | What version/config actually runs? | Pod running digest D with env `ADMIN_ENABLED=true` |
| **Observed behavior** | What do live test requests see along real paths? | `GET /admin` from unprivileged account denied |

Never collapse all four into "configuration scanned". Source commits differing from running images, images differing from running pods, or URLs bypassing live proxies invalidate conclusions.

### 7.2. Minimal Provenance Chain

~~~text
Repository commit:       <commit-A>
Build job ID:            <build-123>
Application artifact:    <service.jar digest or signed reference>
Container image digest:  sha256:<verified-digest>
Registry repository:     <approved-registry>
Kubernetes namespace:    <authorized-staging-namespace>
Deployment revision:     <rollout-revision>
Pod imageID:             sha256:<running-image-digest>
Active application profile: <staging>
Ingress URL:             https://staging.example.test
DAST run ID:             <scan-456>
IaC plan/apply revision: <reviewed-revision>
~~~

All values here are **placeholders**. To validate a release safely:

1. **SAST** scans the exact target source tree and configs.
2. **SCA** inspects dependencies of that exact build/classpath where possible.
3. **Image scan** scans the exact deployed artifact digest.
4. **IaC scan** covers the manifests/plans/values applied to that environment.
5. **Runtime checks** verify live pod/node/cloud effective state.
6. **DAST** tests the live URL/service backed by that exact deployment/commit.

If any link is missing, log **PROVENANCE_GAP** instead of claiming full coverage.

### 7.3. Tags Are Not Digests

Image tags like `my-service:stable` or `my-service:latest` are **mutable references** that can be repointed. Digests (`sha256:...`) uniquely identify the immutable image manifest in the registry/format.

Two consequences follow:

- Scanning a tag prior to build/rollout **never proves** post-rollout pods run that identical image.
- Scanning by digest improves reproducibility, yet still requires recording the **vulnerability DB timestamp** and runtime deployment context.

Pinning digests and signing/attesting artifacts secures provenance, yet **does not eliminate** CVEs, secrets, injections, or misconfigurations.

### 7.4. Cross-Layer CORS and HSTS Example

Suppose:

~~~text
Spring app config:             CORS allowlist, session cookie flags
Kubernetes deployment:         PORT=8080, env + config mount
Ingress/gateway:               TLS termination, HSTS injection
WAF/CDN:                       challenge/block page for some clients
Browser/ZAP:                   sees one HTTP response at a URL
~~~

If ZAP flags a bad `Access-Control-Allow-Origin`:

1. Verify the request carried the right `Origin`, preflight, method, and headers.
2. Identify whether the response came from the **app, gateway, or WAF**.
3. Check effective CORS config at the responding layer.
4. If credentials are permitted, validate origins/`Allow-Credentials` against the threat model.
5. Confirm via browser/integration tests rather than string-matching headers alone.

Never edit Spring configs if the reverse proxy injected the faulty header; nor blindly tweak ingress if the app emitted it. **Ownership and evidence** dictate remediation.

## 8. Cross-Layer Scenario: Three Scanners, Three Distinct Defect Classes

### 8.1. Hypothetical Context

`orders-service` is a Spring Boot API packaged into a container image and deployed to Kubernetes staging. Two test customer roles (A/B) exist, accessed over HTTPS ingress.

Tools report three signals:

| Source | Illustrative Observation | Accurate Initial Classification | What to Verify Next |
| --- | --- | --- | --- |
| **ZAP DAST** | In-scope `GET /actuator/env` returns sensitive config data | **Application/edge exposure** likely real finding | Emitted by app or proxy? Which data leaked? Actuator & auth policies? |
| **Image scanner** | Image digest `D` contains OS package with advisory CVE-EXAMPLE | **Container image/component vulnerability** | Package version, advisory, fixed version, runtime impact |
| **IaC scanner** | Terraform declares `0.0.0.0/0` inbound SSH on a security group | **Cloud network misconfiguration** | Which host uses it, effective ingress/routing state? |

This is **synthetic sample data**—no real system was scanned.

Filing one vague ticket saying "app has three security bugs" fails to assign clear ownership. Instead:

- **Actuator ticket** → backend/ingress owners: tighten exposure, auth, allowed fields; verify via HTTP tests.
- **Package CVE ticket** → image/build owner: update base image/packages, verify digest, rescan.
- **Security group ticket** → cloud/network owner: restrict sources per architecture, check effective resource state, re-scan IaC.

All three affect one deployment yet **are not variants of the same vulnerability**.

### 8.2. One Defect Can Surface Across Multiple Scanners

Conversely, a single underlying flaw can appear across tools:

- Semgrep warns on `management.endpoints.web.exposure.include: "*"` in YAML.
- ZAP observes `/actuator/env` responding live in staging.
- IaC scan flags ingress/gateway allowing external `/actuator/**`.
- Runtime policy audit notes the app runs a broad Actuator exposure profile.

This forms a **linked causal chain**: app exposed the endpoint, edge routed it, and authz failed to block it. Fixing it may require **multiple edits** across **multiple owners**. When triaging:

1. Keep clear which findings were purely **candidates** from static patterns.
2. Record runtime evidence proving which clients could access leaked data.
3. Map root causes and fixes to each trust boundary.
4. Link or merge tickets if sharing one root cause/plan while preserving scanner records.
5. Add regressions for both **app behavior** and **gateway/IaC policies**.

Never let "merged duplicate" erase evidence that one defensive layer remains broken.

### 8.3. When One Scanner Stays Silent Yet Other Layers Are Vulnerable

Suppose ZAP runs with an unprivileged test account receiving HTTP `401` across every API. ZAP reports `0 alerts`. Meanwhile:

- Image scan still flags package CVEs.
- IaC scan still flags overly broad cloud IAM roles.
- Protected APIs were never actually exercised due to broken session setup.

The accurate summary is **DAST_AUTH_SETUP_FAILED**, **image findings need triage**, and **IAM policy findings need review**—never "all layers are safe". **Never use low alert counts in one layer to dismiss findings in another.**

## 9. Practical Workflow for Scoping Multi-Layer Scans

~~~mermaid
flowchart TD
    A["Receive request to assess deployed app security"] --> B["Finalize ROE, assets, owners, builds, environments"]
    B --> C["Map source → artifact → digest → workload → URL"]
    C --> D["Separate layers: app / deps / image / runtime / IaC / cloud / edge"]
    D --> E["Select matching scanners and targets per layer"]
    E --> F["Run baseline / authorized checks only"]
    F --> G["Collect findings + effective state + provenance"]
    G --> H{"Evidence matches right layer and build?"}
    H -->|No| I["Fix setup, gather missing evidence, or record coverage gap"]
    H -->|Yes| J["Triage TP / FP / FN / impact + owner"]
    J --> K["Fix root cause at responsible layer"]
    K --> L["Rescan exact target + run behavioral regressions"]
    L --> M["CI/CD gates + publish untested gaps"]
~~~

### Step 1 — Establish Rules of Engagement (ROE)

System owners and AppSec agree on:

- Permitted source code/config repositories and paths.
- Image registries/repositories, digests, SBOM/image scan access.
- Permitted clusters/namespaces/workloads, cloud accounts/projects, and resources.
- DAST URLs/hosts/ports/APIs, test accounts, schedules, and rate budgets.
- Forbidden endpoints/operations, fixtures, and rollback procedures.
- Logging/redaction rules, contacts, and finding access controls.

**Offline source/image scans** exert minimal runtime impact yet still require artifact permissions and risk exposing secrets in outputs. **DAST** sends live traffic and can cause side effects, demanding stricter ROE.

### Step 2 — Build an Asset Inventory and Deployment Map

Illustrative inventory:

~~~yaml
# Synthetic exercise record, not direct scanner input.
assessment_scope:
  service: "orders-service"
  commit: "abc1234"
  application: "Spring Boot"
  image_ref: "registry.example.test/orders@sha256:<reviewed-digest>"
  workload: "Deployment/orders-demo"
  namespace: "authorized-staging"
  ingress_url: "https://staging.example.test"
  terraform_revision: "plan-reviewed-123"
  app_profiles: ["staging"]
  owners:
    app: "orders-backend"
    image: "platform-build"
    kubernetes: "platform-sre"
    cloud: "cloud-infra"
  authorized_test_roles: ["fixture-user-A", "fixture-user-B"]
~~~

If live image digests or active profiles are unknown, record **UNVERIFIED** rather than guessing from tag names or filenames.

### Step 3 — Build Target → Tool → Evidence Matrix

| Objective | Tool / Method | Expected Artifact / Evidence |
| --- | --- | --- |
| Spring Security / Actuator config | Semgrep rules + code/config review | File, line, commit, profile conditions |
| Java dataflow | CodeQL + developer review | Source–sink path, build/extraction scope |
| Dependency vulnerabilities | SCA + SBOM | Package, version, advisory, usage |
| Image OS/JRE vulnerabilities | Image scan on exact digest | CVE, layer/package, digest, DB timestamp |
| Dockerfile/runtime privileges | Dockerfile/IaC policy + effective `PodSpec` | User, capabilities, mounts, policies |
| Kubernetes network/RBAC | Rendered manifests + cluster config review | Resource IDs, roles, NetworkPolicies |
| Cloud public ingress/IAM | IaC policies + effective cloud state | Resource ID, plan, live rule, owner |
| Live application behavior | ZAP + integration tests | URL, request/response, role, trace, coverage |
| Edge TLS & security headers | DAST + ingress/LB owner evidence | Effective endpoints/headers, config owner |

### Step 4 — Run Static Scans First, Preserving Provenance

Execute authorized SAST/SCA/image/IaC scans. Every report must capture:

- **Scanner name, version, and mode** (e.g., image vs. filesystem vs. IaC).
- **Source commit / artifact digest / IaC plan revision**.
- **Rule/query/advisory DB version or timestamp**.
- Excluded directories, modules, file types, or packages.
- Exit codes, scan errors, and parser/extractor warnings.

A scan **failing** due to missing registry permissions or broken language extractors must never silently record **0 vulnerabilities**.

### Step 5 — Inspect Effective Runtime State Where Authorized

With owner permission, reconcile:

1. Running image digest against scanned digest.
2. Effective `PodSpec` (user, env refs, mounts, capabilities, seccomp, probes).
3. Live NetworkPolicy/RBAC and cluster/CNI enforcement.
4. Cloud resource attachments, effective IAM grants, and routing.
5. Active app configs/profiles and effective flags **without exposing secrets**.
6. Edge/TLS/ingress configs matching DAST URLs.

Never run `kubectl get secrets -o yaml` or dump cloud credentials just to "inspect config". Request **filtered reports** or metrics/traces from owners instead.

### Step 6 — Validate DAST on a Clean Baseline

Prior to active scanning, send authorized **read-only/low-risk** requests:

- Public endpoints return policy-expected content.
- Test account A accesses A's resources successfully.
- Test account B is denied access to A's private resources when ROE permits checking.
- Headers/CORS/sessions observed over live HTTPS.
- Zero unexpected login redirects, WAF blocks, 429s, or timeouts.

If the baseline fails, **fix setup or log gaps** instead of evaluating DAST findings on those routes.

### Step 7 — Triage Findings by Evidence

For each finding, ask:

1. Did the scanner inspect a **file, image, manifest, cloud resource, or HTTP response**?
2. Does it match the exact commit/image digest/deployment under test?
3. Did the defect originate in **app, edge, gateway, admission, runtime, or OS packages**?
4. Could platform controls, build profiles, or dependency resolution make it a false positive?
5. Is the issue **reachable** or **impactful** in live context?
6. Who fixes it, who retests it, and who can approve risk exceptions?

**Reachability/exploitability** is often hard to prove statically. When evidence is missing, keep **NEEDS_INVESTIGATION** rather than guessing false positive or accepted risk.

### Step 8 — Fix at the Right Layer and Re-Verify Properly

| Issue | Primary Fix | Re-Verification |
| --- | --- | --- |
| Actuator info exposure | App/security config + edge rules if present | Config SAST + DAST endpoint check |
| Base image CVE | Update packages/base image, rebuild digest | Image scan/SBOM + app smoke tests |
| Privileged Pod | Deployment/Helm policy/`securityContext` | Rendered IaC + effective `PodSpec` |
| Public SSH ingress | Terraform/cloud firewall/security group | IaC scan + live cloud effective state |
| Bad HTTP security header | Identified app or ingress owner | DAST responses over authorized paths |
| API missing BOLA check | Service/repository/object policy | SAST review + A/B integration/DAST |

### Step 9 — Report Coverage, Untested Gaps, and Clean Up

Report results separately per layer. Revoke temporary tokens/fixtures and purge sensitive logs/reports per retention rules. Scanners lacking cloud credentials, registry access, or passing DAST auth baselines must report **NOT_EVALUATED/SCAN_FAILED**, never completion.

## 10. SAST Semgrep/CodeQL for App Config: Utility and Limits

### 10.1. Example Semgrep YAML Rule for Actuator Exposure

~~~yaml
# Illustrative review-prioritization rule; does not prove production exposure.
rules:
  - id: spring-actuator-wildcard-exposure-review
    languages: [yaml]
    severity: WARNING
    message: >-
      Actuator configuration may expose all endpoints.
      Verify active profiles, auth, ingress, and returned data.
    pattern: |
      management:
        endpoints:
          web:
            exposure:
              include: "*"
~~~

This matches nested YAML such as:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: "*"
~~~

**This signal alone cannot prove public exposure:**

- It may sit in `application-test.yml`, unused in production.
- Spring Security or ingress may enforce proper restrictions.
- Property overrides may narrow effective exposure.
- Actuator may bind to a separate management port/private network.
- Specific endpoints may not even exist in that build/version.

This rule also **misses** dotted keys, `.properties` files, Helm templates, environment variables, and custom wrappers. Test rules on proper fixtures and inspect coverage in your Semgrep version; this **is not a production-tuned rule**.

### 10.2. Positive, Negative, and Edge Fixtures

| Fixture | Config / Context | Rule Check Label | Runtime Behavior Still Needing Checks |
| --- | --- | --- | --- |
| P-01 | Nested YAML `include: "*"` in active profile | Match candidate | Auth + ingress + live endpoint response |
| P-02 | `management.endpoints.web.exposure.include=*` in `.properties` | Extended positive target | Simple YAML rule may FN; add separate rule |
| N-01 | `include: "health,info"` matching policy | No match | Are health/info legitimately public? |
| N-02 | `include: "*"` in undeployed fixture | Rule matches, yet runtime finding inapplicable | Check active profile/deployment sources |
| E-01 | Helm values populate Actuator config | Unknown until rendered | Render values and scan effective manifest |
| E-02 | App uses private management port + auth | Needs review | Live network paths and server policy |

**Rule false positives** differ from **valid app findings mitigated by another layer**. Owners may still demand tightening broad app configs even when ingress blocks external access.

### 10.3. CodeQL Fits Java Logic Better Than All YAML/Cloud Configs

CodeQL for Java excels at checking:

- Dataflows from untrusted inputs to SQL/command/file/HTTP clients.
- Disabled hostname verification or weak cryptographic APIs.
- Controllers/handlers and service/repository flows where modeled.
- Auth, token, or logging patterns in source code.

However:

- CodeQL **does not natively understand** Terraform IAM policies, live Cloud Security Groups, or Pod runtime rights.
- Not every YAML/properties file enters CodeQL DB program models.
- If builds/extractors omit a module, **0 findings** does not mean that module was scanned.
- Custom libraries, annotations, policy engines, or generated code may need extra modeling.
- Evaluating object-level authorization depends on business policy and fixtures, not dataflow queries alone.

**Static config scans** and **runtime deployment verification** must therefore operate together.

### 10.4. General Guidelines for Writing Configuration Detections

1. Define the **exact deviation**: "Actuator exposes all endpoints", "TLS hostname validation disabled", or "production debug flag on".
2. Pick **filetypes/AST/regex/patterns** matching the engine and version.
3. Build at least one **positive**, one **negative**, and one **edge** fixture.
4. Account for overrides/active profiles and mitigating outer layers.
5. Never equate `match` with exploitation; classify as a **review candidate** absent runtime evidence.
6. If a rule misses an in-scope syntax, log **false negative/model gap** rather than hiding it.
7. When enabling rules in CI, track precision, scan duration, coverage, and owner assignment.

Do not force one tool to do everything: Dockerfiles, Kubernetes YAML, and Terraform already have specialized IaC scanners for **infrastructure config**, while Semgrep/CodeQL shine on **application logic and dataflow**.

## 11. CI/CD: Multiple Quality Gates Across Multiple Layers

### 11.1. Artifact-Chain Pipeline Design

~~~mermaid
flowchart TD
    A["PR / source commit"] --> B["SAST + secret scan + dependency SCA"]
    B --> C["Unit / integration tests"]
    C --> D["Build JAR and container image + SBOM"]
    D --> E["Image vulnerability scan by digest"]
    E --> F["IaC / Helm rendered manifest scan"]
    F --> G["Deploy to authorized staging"]
    G --> H["Verify digest + effective app/K8s/cloud state"]
    H --> I["DAST ZAP + authenticated baseline"]
    I --> J["Triage findings, scan errors, scope gaps"]
    J --> K["Per-layer gates + owner sign-off"]
~~~

Many static scans can run in parallel. The key is **consistent artifact identifiers** and never letting one green job hide failures in another.

### 11.2. Illustrative Pipeline Policy

~~~yaml
# Pseudoconfig for discussing quality gates.
# NOT GitHub Actions/GitLab/ZAP/Trivy syntax.
security_assessment:
  target_environment: "authorized-staging"
  artifacts:
    require_source_commit: true
    require_image_digest: true
    require_running_digest_match: true
    require_iac_revision: true
  source:
    require_sast_completed: true
    require_sca_completed: true
    require_secret_scan_completed: true
  image:
    require_scan_for_deployed_digest: true
    require_owner_review_for_unfixed_critical_findings: true
  infrastructure:
    require_rendered_manifest_or_plan_review: true
    require_effective_state_check_for_critical_resources: true
  application:
    require_valid_dast_authentication_baseline: true
    require_authorized_security_case_coverage: true
    prohibit_out_of_scope_active_scan: true
  reporting:
    separate_findings_from_scan_failures: true
    require_owners_and_expiry_for_risk_exceptions: true
    redact_secrets: true
~~~

These are **policy concepts**, not universal tool flags. Implement them with your organization's real tools and permissions. Whenever a stage cannot complete, emit **SCAN_FAILED/INCOMPLETE** instead of `0 findings`.

### 11.3. Gating by Outcome Class

| Outcome | Confirmed Security Defect? | CI/CD Handling |
| --- | --- | --- |
| SAST confirms dangerous dataflow | Possibly, per triage/ground truth | Assess severity and add regressions |
| SAST flags config pattern with unknown profile | Uncertain | Candidate / needs review |
| Image shows package CVE | Advisory match; exploitability unclear | Assess component usage, fix availability, SLA |
| IaC shows policy-violating public ingress | Misconfiguration candidate or confirmed | Cloud owner verifies plan/effective state |
| DAST confirms BOLA via fixtures | Clear app finding | Fix server-side authz, add regression |
| DAST reports 0 findings yet hits only login | **Inconclusive** | `DAST_AUTH_SETUP_FAILED` |
| Image scan denied registry access | **Inconclusive** | `IMAGE_SCAN_FAILED` |
| Cloud scan lacks IAM read perms | **Inconclusive** | `CLOUD_SCOPE_INCOMPLETE` |
| Scanned unrendered Helm templates | **Insufficient evidence** | `RENDERED_CONFIG_GAP` |

**Exit code 0** often means only that the CLI finished without crashing—not that security criteria passed. Inspect **coverage, scan diagnostics, and target builds** per tool.

### 11.4. Reporting Coverage per Unit Independently

Suppose a security test cycle covers:

| Layer | Planned Units | Valid Units | Coverage |
| --- | ---: | ---: | ---: |
| SAST | 5 Java modules | 4 extracted and scanned | 80% |
| Dependency SCA | 3 build artifacts | 3 with SBOM/scan | 100% |
| Container image | 3 deployed digests | 2 scanned | 66.7% |
| IaC | 12 critical resources | 11 reviewed | 91.7% |
| DAST | 60 authorized testcases | 50 with valid verdicts | 83.3% |
| Runtime posture | 2 clusters | 1 verified | 50% |

Numbers are **illustrative only**. Never sum numerators/denominators across layers to publish a single "overall security score": **modules**, **artifacts**, **image digests**, **resources**, **testcases**, and **clusters** are incompatible units. Even 100% of planned scope does not guarantee 100% attack surface coverage if inventories omit assets.

### 11.5. Severity and Remediation Differ Across Layers

A `HIGH` package CVE, a `HIGH` IaC misconfiguration, and a `HIGH` BOLA differ in reachability, exploitation paths, exposed data, fix availability, and mitigations. Retain **severity/advisory sources, confidence, and business context** rather than counting raw totals.

Remediation tickets require **owner, root-cause layer, artifact, SLA, regressions, and closure criteria**. Patching base images requires **rebuild + rescanning exact digest + smoke tests**; fixing Spring Security requires **SAST/integration/DAST on that exact build**; fixing cloud security groups requires **IaC + effective-state checks**.

### 11.6. Sample Redacted Pipeline Record

~~~yaml
# Hypothetical scan summary containing zero real system data.
scan_record:
  service: "orders-service"
  environment: "authorized-staging"
  source_commit: "abc1234"
  image_digest_ref: "sha256:<verified-digest>"
  deployment_revision: "<rollout-id>"
  iac_revision: "<reviewed-plan-id>"
  results:
    sast:
      status: "COMPLETED_WITH_MODULE_GAP"
      scope: "4/5 Java modules"
    image:
      status: "COMPLETED"
      target: "deployed image digest"
      findings: "separate advisory records"
    iac:
      status: "NEEDS_REVIEW"
      resource: "reviewed security group"
    dast:
      status: "COMPLETED_WITH_GAPS"
      valid_cases: 50
      planned_cases: 60
  outstanding:
    - "Java module not extracted"
    - "10 DAST cases not evaluated"
  secret_values_stored: false
  owners: ["AppSec", "backend", "platform", "cloud"]
~~~

Never cite placeholder digests as real evidence: read live digests from authorized images/deployments and match them. Preserve artifact and timestamp links so findings from distinct builds never mix.

## 12. Triaging TP, FP, FN, and Gaps by Layer

### 12.1. Classification Matrix

| Label | Definition | Example |
| --- | --- | --- |
| **TP (true positive)** | Valid finding backed by policy/ground truth and evidence | Live Pod runs privileged against policy; API leaks cross-tenant data |
| **FP (false positive)** | Scanner alerts yet triggering conditions lack evidence | Misidentified package version; test config mistaken for production |
| **FN (false negative)** | Real flaw inside scanned scope missed by the tool | Rule misses alternate config syntax; DAST misses bug in evaluated case |
| **Needs investigation** | Insufficient proof of runtime applicability or impact | Unknown whether scanned image actually runs in prod |
| **Scan failed** | Tool failed against target | Registry auth failure, CodeQL extraction crash, ZAP login broken |
| **Coverage incomplete** | Target area never validly scanned/tested | Cluster B omitted or key API methods untested |
| **Risk accepted** | Real risk granted time-bound exception by authorized owner | Unpatched package with compensating controls and review date |
| **Duplicate/related** | Multiple records sharing one root cause or causal chain | Semgrep + ZAP both flag Actuator exposure |

**FP does not mean "already mitigated".** Real flaws partially shielded by a WAF or NetworkPolicy still require remediation or formal **risk acceptance**.

### 12.2. Scanner Right About the File, Wrong About Deployment

Semgrep flags `debug: true` in `application-test.yml`. The rule **matched accurately**, yet does not prove production activates that profile. Separate three levels:

1. **Pattern match:** source contains a value worth reviewing.
2. **Deployment relevance:** does the target environment actually load that property?
3. **Security impact:** when enabled, does debug expose sensitive data or features?

When a scanner promises pattern detection, a match works as intended yet is **not yet a runtime vulnerability TP**. Label `REQUIRES_DEPLOYMENT_VERIFICATION` rather than over-claiming.

### 12.3. Image CVEs Require Package, Version, and Impact Checks

Ask:

- Does the package actually reside in the **deployed digest**?
- Could distro backports or package metadata cause false advisory matching?
- Is the vulnerable binary/library invoked at runtime in the described way?
- Are fixed versions/base images available with matching regression tests?
- Do **verified** runtime privileges/trust boundaries mitigate it?
- If unpatchable now, who approves exceptions, mitigations, and expiry?

**Never dismiss a CVE because ZAP failed to reproduce it**: DAST rarely proves package advisories unexploitable. Nor dismiss CVEs as "unused" without credible reachability analysis.

### 12.4. IaC False Alerts from Unrendered Templates or Undeployed Branches

Suppose a raw Helm template contains `privileged: true` inside a branch unused in staging. Static scanners may flag it as a candidate. Steps:

1. Identify **live rendered values/environment**.
2. Reconcile which resources actually apply/admit.
3. Inspect effective `PodSpec` and cluster policies.
4. Keep the rule active for genuine risks rather than disabling globally.
5. If live configs violate policy, fix charts/values or admission rules.

Many teams scan **both source templates and rendered manifests** while reporting their distinct meanings clearly.

### 12.5. DAST Hitting WAF, CSRF, Rate Limits, or Infra Errors

WAF `403`s, gateway `429`s, upstream `502/503/504`s, login redirects, or fallback pages can stop DAST from **reaching real handlers**:

- Requests must reach the intended function with valid sessions/preconditions.
- A generic WAF block page does not prove the app enforces object authorization.
- Suspicious error text might come from a proxy rather than the reported API handler.
- HTTP 200 login HTML is not a successful API test.
- Timeouts never prove zero backend side effects.

Log `BLOCKED_BY_WAF`, `RATE_LIMITED`, `INFRA_FAILED`, or `AUTH_SETUP_FAILED` with evidence. These are **never true negatives**.

### 12.6. Minimum Record for a Security Ticket

~~~text
Finding ID: <unique-review-id>
Layer: app-config | image-CVE | runtime | IaC | cloud | DAST
Asset: <file/resource/image digest/URL pattern>
Environment: <authorized environment>
Version: <commit/digest/plan/rollout>
Detector: <scanner + mode + rule/advisory database version>
Observed condition: <redacted evidence>
Expected security policy: <specific condition>
Applicability: confirmed | suspected | not-applicable | unknown
Triage: TP | FP | needs-investigation | accepted-risk
Owner: <responsible team>
Remediation: <change at correct layer>
Verification: <same scope + regression + effective state>
Coverage gaps: <explicit unknowns>
~~~

Never paste raw secrets, tokens, private keys, PII, or sensitive payloads into tickets even as "proof". Reference ACL-protected, retention-governed evidence stores instead.

## 13. Scenario Exercises

Exercises below use **synthetic assets and illustrative results**, requiring no live connections.

### Exercise A — ZAP Finds Nothing, Image Scanner Reports CVE

An `orders-service` image carries an OS package CVE. ZAP over `/api/orders` raises zero new alerts.

**Task:** can the CVE be closed? What evidence is needed?

**Guidance:** no. ZAP tests HTTP behavior on probed routes and cannot prove OS package CVEs harmless. Gather package/advisory info, running image digest, fix availability, and runtime impact triage.

### Exercise B — Clean Spring Config Yet Ingress Lacks HTTPS

`application-prod.yml` sets `server.servlet.session.cookie.secure: true`. Yet the owner confirms public ingress leaves an HTTP listener open without policy redirects/locks, allowing plain HTTP access to some features.

**Task:** which layer needs fixing and verification?

**Guidance:** app cookie flags and edge TLS/HSTS/redirects are separate responsibilities. Never treat a Spring property as proof public HTTPS is secure; fix the edge and verify browser/HTTP behavior per ROE.

### Exercise C — Non-Root Dockerfile, Privileged Pod

Image uses `USER 10001` while the Kubernetes workload sets `privileged: true`. Image scan flags no image misconfiguration.

**Task:** can we declare runtime fully hardened?

**Guidance:** no. Container UID differs from `privileged` rights and Linux capabilities/namespaces. Inspect effective `PodSpec`, admission policies, and workload requirements; fix Kubernetes config if violating policy.

### Exercise D — Internet-Open SSH Security Group

Terraform allows inbound port 22 from `0.0.0.0/0`. DAST scanned only the app HTTPS URL and reported 0 findings.

**Task:** which scanner fits and who owns remediation?

**Guidance:** IaC/cloud network scans + effective-state checks, owned by cloud/network teams. ZAP is not meant to audit security groups; inspect attachments/routing and tighten exposure per policy.

### Exercise E — Staging vs. Production Helm Values

The repo has `values-staging.yaml` enabling debug and `values-prod.yaml` disabling it. A scanner inspects raw templates and alerts that production enables debug.

**Task:** TP or FP?

**Guidance:** inspect rendered manifests/plans/active values for each environment. The pattern holds in staging while production runtime status remains unproven. Mark candidate/needs verification rather than guessing ground truth.

### Exercise F — Container Scan Hits Wrong Artifact

The pipeline scanned `orders:stable` in the morning. By afternoon the registry tag moved to a new digest, which Kubernetes deployed without rescanning.

**Task:** why is claiming "the running image was scanned" wrong?

**Guidance:** tags are mutable, whereas scans bind to point-in-time image contents. Reconcile **scanned digest ↔ running image digest**, DB timestamps, and build provenance. Upon mismatch, flag `IMAGE_PROVENANCE_GAP` and rescan the exact digest.

### Exercise G — Exposed Actuator with Shared Three-Layer Responsibility

Semgrep flags `management.endpoints.web.exposure.include: "*"`, IaC lets ingress route `/actuator/**`, and ZAP under an unprivileged account reads sensitive environment data.

**Task:** divide root causes and remediations.

**Guidance:** app exposed the endpoints, ingress exposed the route, and authz failed across app/edge. This is a cross-layer incident; assign owners for both app and edge, retain per-scanner evidence, fix policies/authorization, and add regressions for both source config and live responses.

### Exercise H — Pod Has NetworkPolicy, API Still Has BOLA

A Kubernetes NetworkPolicy permits only the gateway to call `orders-service`. User A logging in via the gateway still reads User B's orders because the API queries solely by `orderId`.

**Task:** what did NetworkPolicy accomplish, and where does the bug live?

**Guidance:** NetworkPolicy restricts **network sources reaching Pods**, unaware of end-user order permissions. BOLA lives in **application object-level authorization**; fix server policies/repositories and test with A/B fixtures.

### Exercise I — CodeQL Misses Bug Because Java Module Was Skipped

The CodeQL job exits green, yet extractor logs show `payment-service` failed to build/extract. The team reports "zero SAST findings in payment".

**Task:** what must the report state?

**Guidance:** record `SAST_COVERAGE_INCOMPLETE`, the missing module scope, and rationale. Never treat zero findings from other modules as proof payment is safe; fix build extraction, re-run, and link artifacts.

### Exercise J — Safe Terraform Plan Yet Cloud State Modified Manually

IaC restricts inbound traffic to private CIDRs. The owner's runtime posture report shows a manual public rule added directly to the live resource.

**Task:** which result governs current risk assessment?

**Guidance:** runtime effective state reflects **current reality**; source/plans reflect intended state. Verify resource IDs/timestamps, resolve drift, and enforce change controls. Passing IaC scans never overrides live cloud findings.

### Exercise K — Image Scan Lacked Registry Auth

The pipeline runs an image scan, receives a registry authorization error, yet `continue-on-error` outputs `0 critical CVEs`.

**Task:** how must the quality gate be fixed?

**Guidance:** separate `SCAN_FAILED` from `COMPLETED_WITH_NO_MATCHES`, check scanner exit codes/diagnostics, supply authorized credentials, and scan the right digest. Never fabricate zero counts.

### Exercise L — Cookie Flags Valid, Logout Still Leaves Session Active

ZAP confirms `Secure` and `HttpOnly` cookie flags. Integration tests using test accounts show old sessions post-logout still access protected resources.

**Task:** what bug is this, and does it relate to container image scans?

**Guidance:** an **application session lifecycle flaw**. Cookie flags never replace server-side session invalidation. Fix logout/session stores and add regressions; image scans cannot verify session revocation.

## 14. Pre-Finalization Scan Scoping Checklist

### 14.1. Assets and Assessment Conditions

- [ ] Defined ROE across source, image registries, clusters, cloud accounts, and DAST URLs.
- [ ] Identified owners and evidence-reading rights per layer without expanding scope unilaterally.
- [ ] Mapped **client → edge → app → DB** paths alongside build/deploy pipelines.
- [ ] Linked exact commits, artifacts, image digests, deployment revisions, and IaC revisions.
- [ ] Verified active profiles and property sources rather than guessing from filenames.
- [ ] Separated production vs. staging, public vs. private URLs, and out-of-scope targets.

### 14.2. Application Configuration

- [ ] Reviewed Spring Security/authn/authz, object policies, and sessions/CSRF per threat model.
- [ ] Reviewed CORS, HTTP security headers, error handling, Actuator, and debug flags.
- [ ] Inspected secret sources and log redaction without capturing raw secrets as evidence.
- [ ] Distinguished in-source configs from effective runtime configs and edge overrides.
- [ ] Verified DAST baseline hits real handlers with proper roles, sessions, and fixtures.
- [ ] Distinguished application responses from WAF/gateway/login/error pages.

### 14.3. Images and Dependencies

- [ ] Verified Dockerfiles/build contexts never accidentally copy secrets or unwanted files.
- [ ] Maintained SBOMs/dependency scans distinct from OS/package image scans.
- [ ] Scanned **exact deployed image digests**, recording scanner DB timestamps/versions.
- [ ] Assessed base image maintenance, CVE applicability/fixed versions, and triage owners.
- [ ] Never treated `USER` or `EXPOSE` in Dockerfiles as runtime guarantees.
- [ ] Never equated zero scanned CVEs with an app free of logic vulnerabilities.

### 14.4. Container Runtime / Kubernetes

- [ ] Verified effective `PodSpec` user, privileges, capabilities, seccomp, filesystems, and mounts.
- [ ] Enforced least privilege on ServiceAccounts, RBAC, and workload identities.
- [ ] Evaluated NetworkPolicies and CNI enforcement alongside service meshes and ingresses.
- [ ] Enforced resource limits/requests while assessing availability impacts.
- [ ] Reconciled admission rules, Helm values, and live state instead of scanning raw YAML alone.
- [ ] Reported node/cluster runtime posture separately from image/package findings.

### 14.5. Cloud / IaC and Edge

- [ ] Reviewed/rendered Terraform/CloudFormation/Helm for exact target environments.
- [ ] Inspected live IAM, security groups, load balancers, storage policies, and routing where needed.
- [ ] Detected drift against declarations, capturing resource IDs and owners.
- [ ] Checked TLS termination, certificates, and HSTS at the layers actually emitting them.
- [ ] Never treated HTTPS-enabled ingresses as proof internal hops lack defects.
- [ ] Never altered production networking/IAM solely to verify candidate findings.

### 14.6. Results and Pipelines

- [ ] Reported SAST, SCA, secret, image, IaC, runtime, and DAST findings with **exact target/mode**.
- [ ] Never converted scanner failures, parser/extractor warnings, or missing permissions into zero findings.
- [ ] Measured coverage in proper units: modules, digests, resources, testcases, or clusters.
- [ ] Separated TP/FP/FN, needs investigation, coverage gaps, and risk acceptances.
- [ ] Tagged every finding with layer, owner, commit/digest, evidence, and retest steps.
- [ ] Required matching artifacts and preconditions in quality gates, not exit codes alone.
- [ ] Triaged findings under proper ACLs with secrets/PII redacted from logs.
- [ ] Included fixtures, cleanup, and rollback plans for live tests.

## 15. Further Reading

When applying in practice, consult documentation matching your exact tool and framework versions:

1. [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — testing app behavior, authentication, configuration, and APIs.
2. [OWASP Docker Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Docker_Security_Cheat_Sheet.html) — container hardening and runtime risk separation.
3. [Docker — Building best practices](https://docs.docker.com/build/building/best-practices/) — build contexts, images, layers, and build workflows.
4. [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — Pod protection tiers and privilege controls.
5. [Kubernetes — NetworkPolicy](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — ingress/egress policies and enforcement prerequisites.
6. [ZAP — Documentation](https://www.zaproxy.org/docs/) — scope, authentication, passive/active scans, and reporting.
7. [Semgrep — Documentation](https://semgrep.dev/docs/) — source/config rules and rule testing.
8. [CodeQL — Documentation](https://codeql.github.com/docs/) — extraction, queries, and source–sink dataflow.

These are methodological references, **not proof that examples in this lesson were executed**. Flags, sample manifests, and tools evolve across versions and deployments.

## Key Takeaways

**Application configuration**, **container images**, **Kubernetes runtimes**, and **infrastructure/cloud** are distinct layers, so **scans and conclusions must bind to the exact layer**. SAST tools like Semgrep/CodeQL inspect source/config they actually analyze; SCA and image scans evaluate dependencies/packages against advisories; IaC/cluster/cloud assessments audit declarations alongside live effective permissions and resources; DAST tools like ZAP verify **live** HTTP behavior within authorized scope. One scanner reporting `0 findings` **never proves** other layers or untested targets are safe. Link **commit → artifact → image digest → deployment/IaC revision → URL/runtime evidence**, triage TP/FP/FN and coverage gaps with clear owners, fix at the right layer, and retest properly. In CI/CD, **layered quality gates, strict provenance, and valid coverage** matter far more than a single generic green badge.
