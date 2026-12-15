# Workload Trust in Zero Trust Assurance: Verifying Workload Identity and Permissions with Evidence

## 1. What is Workload trust?

**Workload trust** is the evidence-backed ability to trust that a process, service, job, container, virtual machine, or automated task communicating with a system **is genuinely the expected workload, runs from an approved environment, controls valid credentials, and performs only permitted actions**. In a **Zero Trust** architecture, trust is never granted solely because a workload resides in a VPC, Kubernetes cluster, internal subnet, or behind a VPN.

A workload can be:

- A Spring Boot microservice serving course enrollment.
- A worker grading and aggregating submissions via a queue.
- A batch job syncing data from an academic records system.
- A CI/CD runner building and deploying applications.
- A serverless function handling events.
- A database migration job, Kubernetes CronJob, or service mesh sidecar.
- A VM or process using a cloud service account to access object storage.
- An AI inference/agent task capable of reading data and invoking tools.

In the **SECURITY_SECURITY_ASSURANCE** module, the learning objective is establishing **evidence-based assessment** showing the system satisfies security goals—from risk assessment and requirements to security controls, testing, audits, findings, and remediation. For *Workload trust*, the question is not simply "do we have mTLS?" but rather:

1. **Which workload** is requesting access, and which authority identifies it?
2. What **bootstrap/attestation evidence** allows issuing that identity to the running instance?
3. Are credentials, tokens, or certificates protected and constrained in audience, scope, and lifetime?
4. Do clients, gateways, APIs, and resource servers actually verify issuer, key, audience, expiry, identity, and policy?
5. Is **authorization enforced by resource, tenant, action, state, and context**, not merely by service name?
6. Do container images, artifacts, deployments, and runtime posture match approved requirements?
7. When a pod/job/runner is replaced, permissions expire, secrets leak, or policies change, can the system revoke and re-evaluate?
8. What evidence proves **design effectiveness, implementation correctness, and operating effectiveness** within exact scope?

Example: `grade-worker` in namespace `production` uses mTLS to submit grade updates. mTLS proves the peer holds the private key issued to an identity, yet does not by itself prove **the pod was deployed from an authorized image**, **the service account has not been abused**, **the grade object belongs to an assigned class**, or **the worker may edit arbitrary records**.

> **Core principle:** "Right identity" differs from "right provenance," differs from "healthy runtime state," and differs from "authorized operation." Zero Trust Assurance requires distinct controls and evidence for each claim.

### Learning Objectives

After this lesson, learners can design a workload identity inventory; distinguish provisioning, attestation, authentication, authorization, runtime posture, and supply-chain provenance; apply least privilege, short-lived credentials, mTLS, and workload identity federation; understand SPIFFE/SPIRE, Kubernetes service accounts, and OIDC; design positive/negative access tests; and build an assurance case, threat/control/evidence matrix, and continuous assurance plan.

## 2. Zero Trust is not "never trust," it is conditional verification

Zero Trust Architecture is commonly summarized as: **no implicit trust from network location, explicit authentication and authorization when required, least privilege, assuming compromise, and continuous signal evaluation**. NIST SP 800-207 and companion guidance are architectural references; no single appliance or product automatically makes a system "Zero Trust compliant."

| Legacy thinking | Zero Trust workload trust |
| --- | --- |
| Pod runs in a private subnet so it is trusted. | Identity, credentials, and policies must be checked even inside the same subnet. |
| Having mTLS permits calling any API on the target service. | mTLS authenticates the peer; **authorization** decides actions and resources. |
| One service account shared across many jobs. | Dedicated identities per workload/owner/purpose with auditable scope. |
| Static credentials valid for years for operational ease. | Prefer short-lived credentials, rotation, and issuance from trusted sources. |
| CI runner holds production secrets so it can deploy. | Verify run provenance/attestation, repo/ref/environment, approvals, and trust policies. |
| Security review only at go-live. | Re-verify policies and posture after deploys/workload changes, detecting drift. |

**Distinguish two aspects of trust:**

- **Trust establishment:** under what conditions is a workload issued an identity and credentials?
- **Trust evaluation/enforcement:** is a specific request from that identity permitted at this moment?

Trust is not an immutable badge permanently attached to a workload. It is a **conclusion bounded by scope, time, evidence provenance, and conditions**.

## 3. How does workload identity differ from human identity?

Users can verify identity documents or log in with authenticators. Workloads lack human documents or human MFA; they need **process/service identities** bound to the orchestrator, runtime environment, artifact, or issuance policy.

| Aspect | Workload | Human account |
| --- | --- | --- |
| Subject | Pod, VM, function, service, job, runner. | Employee, instructor, student. |
| Identity | SPIFFE ID, service account principal, cloud role, workload subject. | Human account, IdP subject. |
| Bootstrap | Node/workload attestation, orchestrator metadata, runtime trust chain. | Proofing, enrollment, authenticators. |
| Credential | X.509-SVID, JWT-SVID, OIDC token, short-lived cert/key, temporary cloud credentials. | Passkey, password, MFA, session. |
| Authentication | mTLS, signed assertions, token validation, key possession. | Policy-compliant authentication events. |
| Authorization | Service/operation/object/tenant/resource/role/attribute. | Roles, business relationships, objects. |
| Lifecycle | Deploy/scale/rollout/terminate, runner/job expiry, key rotation. | Joiner/mover/leaver, account recovery. |
| Compromise | Pod escape, stolen token, malicious build/deployment, confused deputy. | Phishing, credential/session theft. |

**Service name != identity:** header `X-Service-Name: grade-worker` or a pod name is not authentication proof. **Identity != permission:** a valid certificate for `grade-worker` does not grant permission to modify grades in another tenant.

## 4. Scope, assets, and trust boundaries

Before picking technologies, map **who calls whom, with which credentials, under which permissions, and affecting which data**.

| Asset/trust boundary | Learning platform example | Assurance questions |
| --- | --- | --- |
| **Source/build** | Git repository and CI pipeline building `grade-worker`. | Who can edit source/workflows; which branch/ref triggered the run? |
| **Artifact registry** | Built/signed container images. | Digests, provenance, registry trust, and admission rules? |
| **Orchestrator** | Kubernetes namespaces, service accounts, schedulers, nodes. | Who can create pods/service accounts, set labels, and mount tokens? |
| **Identity provider/issuer** | SPIRE server, Kubernetes issuer, cloud workload identity federation. | Trust anchors, attestation, issuer config, rotation? |
| **Runtime process** | Container running image revision R. | Are runtime posture and deployment origin right? |
| **Network channel** | Service-to-service mTLS. | Client/server auth, cert validation, peer identity, every hop? |
| **API/PDP/PEP** | `grade-api` deciding `write-grade` permissions. | Who decides, who enforces, how does fail-closed work? |
| **Data/resources** | Grade DB, object storage, secret vault, queues. | Does the workload hold minimum permissions to specific objects/actions? |
| **Logs/evidence** | IdP events, mesh telemetry, KMS logs, policy decisions. | Complete, intact, matching exact release/time window? |
| **External boundary** | Cloud accounts, vendor APIs, partner tenants. | Trust contracts, audiences, issuers, claims, and reassessment? |

### Sample scope statement

> **WLT-SCOPE-01:** Assess workload identity and authorization for the chain `grade-worker -> grade-api -> grade-database` in production namespace `learning-prod`, covering CI artifact provenance, Kubernetes service accounts, mTLS, access tokens, IAM/KMS policies, auditing, and rotation in release R. Out of scope: student accounts, analytics partner infrastructure, and datacenter physical controls. Batch/legacy paths bypassing APIs are inventoried separately and never assumed safe by default.

A good scope clearly states **what is proven and what remains untested**. If traffic is not inspected when the service mesh is bypassed or disabled, one cannot conclude all service paths are protected.

## 5. Trust layers requiring independent proof

| Layer | Claim to prove | Suggested evidence | Limitations |
| --- | --- | --- | --- |
| **Identity assignment** | Workload identity is issued to the right instance. | Attestation policies, issuer logs, service account/selector tests. | Right identity does not guarantee clean image. |
| **Credential possession** | Peer holds valid keys/tokens. | mTLS/JWT validation, invalid cert/key tests. | Tokens can still be stolen. |
| **Provenance** | Artifacts originate from approved workflows/sources. | Signed provenance, digests, build logs, admission attestation. | Good build does not prove runtime unexploited. |
| **Runtime posture** | Instance meets runtime conditions at measurement time. | Admission/runtime checks, node configs, alerts. | Snapshots quickly grow stale. |
| **Authorization** | Action/resource/tenant are permitted. | Policy-as-code, negative access tests, decision logs. | Right policy fails if PEP skips enforcement. |
| **Data protection** | Channels/data/secrets are protected. | TLS configs, KMS/IAM, data classification. | mTLS does not prevent unauthorized data reads. |
| **Operational effectiveness** | Controls truly operated over a period. | Telemetry coverage, drift, incident/retest records. | "0 alerts" dashboards may indicate dropped logs. |

**Do not collapse these layers into an unconditional `trusted=true` badge.** Organizations can use conditional policy decisions, noting source, freshness, spoofing potential, and uncertainty of each signal.

## 6. Zero Trust Policy Decision and Enforcement

A common model uses:

- **Policy Administrator (PA):** configures or enables establishing sessions/connections per policy.
- **Policy Engine / Decision Point (PE/PDP):** decides allow/deny based on identity, posture, resources, and policies.
- **Policy Enforcement Point (PEP):** enforces decisions at gateways, proxies, mesh sidecars, APIs, DB/IAM, or suitable locations.
- **Policy Information Point (PIP):** supplies source attributes such as inventory, verified deployment labels, environment, vulnerability posture, and business authorization.

Names vary by architecture; what matters is **who supplies signals, who decides, who enforces, and who proves**.

```mermaid
flowchart LR
    W["Workload caller"] -->|"Request + authenticated identity"| PEP["PEP: Gateway / API / Mesh"]
    PEP -->|"Evaluate(subject, action, resource, context)"| PDP["PDP: Policy engine"]
    PIP["PIP: Inventory / posture / owner / tenant"] -->|"Signed or validated attributes"| PDP
    PDP -->|"Allow / Deny + policy version"| PEP
    PEP -->|"Allow only"| R["Resource / destination service"]
    PEP -->|"Decision log"| AUD[("Assurance evidence")]
    PDP -->|"Policy decision metadata"| AUD
    IDP["Issuer / workload attestation"] -->|"Credential / identity"| W
```

### Properties to verify

1. Is the PEP placed on **every in-scope access path**, not just primary HTTP routes?
2. Does the PEP verify authentication before trusting workload attributes?
3. Do PDP/PIP pull attributes from **trusted sources**, never self-declared request data?
4. Do policies verify scope/action/resource/tenant/time/revision?
5. When PDP disconnects, policies fail to load, or posture signals expire, is there an **approved failure behavior**?
6. Do authorization caches have suitable TTLs and invalidation?
7. Are decisions audited with policy version, caller, resource, and reason code without logging secrets?

**Do not confuse network allow/deny with data authorization:** mTLS connections between two services can be permitted while the application still enforces object-level authorization.

## 7. Identity bootstrap and workload attestation

**Bootstrap problem:** when a new process starts, how does an issuer know it is a genuine workload before granting credentials? Embedding one static API key into every image lets any copy of the image impersonate it.

**Workload attestation** relies on execution-environment signals verified by a **trusted attestor/issuer**, such as:

- Node identity, verified cloud instance metadata.
- Kubernetes service accounts, namespaces, pod UIDs, workload selectors, and API server attestations.
- Container orchestration state from an authoritative source.
- Host/VM attestation or hardware-backed evidence when architecture and risk require.
- CI job identity from an OIDC issuer with verified repository/ref/environment claims.

**Not all signals carry equal weight.** Pod labels editable by developers cannot independently prove production roles if attackers can also create pods/labels. Trustworthiness depends on **who can create/edit signals and the attestor's chain of trust**.

### An enrollment flow

```mermaid
sequenceDiagram
    participant W as New Workload
    participant N as Node / Orchestrator
    participant A as Attestor / Workload Identity Agent
    participant I as Trusted Issuer
    participant S as Destination Service
    W->>A: Request temporary identity
    A->>N: Inspect node/pod/service account/selectors
    N-->>A: Environment signals from trusted source
    A->>I: Attested identity + scope
    I-->>W: Short-lived credential bound to identity
    W->>S: mTLS / token per purpose
    S->>S: Verify issuer, identity, validity, policy
    S-->>W: Allow / Deny
```

This is a logical model; not every SPIRE/Kubernetes/cloud federation implementation follows these exact hops. Identify **trust anchors, bootstrap credentials, and selectors** for actual products and versions.

### Attestation does not prove full runtime integrity

An attestor can confirm the scheduler assigned a specific service account to a pod. That does not prove the running binary has not been exploited post-start or that the CPU/kernel is trustworthy. Higher requirements call for **artifact admission, runtime posture, and/or hardware-backed attestation** per risk.

## 8. SPIFFE/SPIRE: consistent workload identities across environments

**SPIFFE (Secure Production Identity Framework For Everyone)** defines workload identities, commonly formatted as a **SPIFFE ID**: `spiffe://trust-domain/path`. A SPIFFE ID describes identity within a trust domain; it **does not implicitly grant access**.

**SPIRE (SPIFFE Runtime Environment)** is an implementation supporting workload registration, attestation, and credential issuance. Deploying SPIRE or a similar issuer **does not guarantee** valid policies/authz if selectors are easily spoofed or credentials are overly scoped.

| Component | Function | Points to assess |
| --- | --- | --- |
| **Trust domain** | Trust namespace for SPIFFE IDs. | Root bundles, boundaries, federation, ownership. |
| **SPIFFE ID** | Logical workload identity. | Naming, uniqueness, env/tenant isolation, owners. |
| **X.509-SVID** | X.509 certificate carrying SPIFFE ID, usable with mTLS. | Expiry, key/chain, SAN verification, rotation. |
| **JWT-SVID** | JWT carrying identity per SPIFFE profile. | Audience, issuer, signature, expiration, replay/transport policies. |
| **Workload API** | Delivers identity credentials to attested workloads. | Socket access, caller binding, secret handling. |
| **Registration entries/selectors** | Rules mapping attested workloads to identities. | Who can create/edit, strictness, and conflicts. |
| **Trust bundle** | Trust roots needed to verify certificates/identities. | Distribution, rotation, stale roots, federation boundaries. |

### Illustrative identifier structure

```text
spiffe://learning.example/workload/grade-api/production
spiffe://learning.example/workload/grade-worker/production
spiffe://learning.example/workload/course-recommendation/production
```

These strings are naming examples, not mandatory SPIFFE structures or real domains. Real deployments must enforce rules **preventing identical identities from issuing to workloads at different trust levels**, verifying namespaces, cloud accounts, clusters, tenants, and selectors.

### X.509-SVID and JWT-SVID are not arbitrarily interchangeable

- **X.509-SVID** typically fits peer authentication over TLS/mTLS; check trust bundles, certificate chains, SPIFFE IDs, and policies.
- **JWT-SVID** fits certain token-based interactions; check **audience** and signatures/validity, avoiding sending the same token to every resource.
- Needing one does not mean deploying both. Baselines must match protocols, threat models, and practical constraints.

## 9. Kubernetes workload identities and service accounts

In Kubernetes, a **ServiceAccount (SA)** is a namespaced workload/pod API identity. Workloads can receive **projected service account tokens** bound to specific audiences and lifetimes per config; effectiveness depends on **cluster version, issuer, API server, RBAC, token projection, and consumer validation**.

### Common risks

- Using the `default` service account across unrelated applications.
- Mounting Kubernetes API tokens when workloads do not need to call the Kubernetes API.
- Assigning `cluster-admin` or wildcard RBAC to workers.
- Trusting namespace/name strings from HTTP headers instead of verified identities.
- Copying long-lived tokens into images/CI secrets.
- Allowing developers to create pods in production namespaces with over-privileged service accounts.
- Sharing one service account across untrusted pull-request jobs and protected release workflows.
- Consumers verifying signatures while skipping issuer, audience, expiry, token binding, or trust domain.

### Minimal Kubernetes manifest to cut default privileges

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: grade-worker
  namespace: learning-prod
automountServiceAccountToken: false
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: grade-worker
  namespace: learning-prod
spec:
  replicas: 2
  selector:
    matchLabels:
      app: grade-worker
  template:
    metadata:
      labels:
        app: grade-worker
    spec:
      serviceAccountName: grade-worker
      automountServiceAccountToken: false
      containers:
        - name: worker
          image: registry.example/grade-worker@sha256:REPLACE_WITH_REAL_DIGEST
          # Secure runtime, resource limits, image admission,
          # and network policies need separate configuration.
```

**Meaning:** if a workload needs no Kubernetes API token, automounting can be disabled. **Do not assume** disabling automount still lets the service get tokens for cloud workload identity federation. If a service requires a projected token, configure a **projected volume** with the exact audience/expiration and access rights, while checking how the provider issues tokens/certs. The manifest above is illustrative and **not a complete production Deployment** (missing probes, resources, pod security, network policies, admission, secrets policies).

### RBAC and cloud IAM are two separate layers

Kubernetes RBAC governs permissions against the Kubernetes API. Permissions to access cloud storage/KMS/DB may derive from IAM roles or separate identity federation. **A service account with zero Kubernetes API rights can still receive an overly broad cloud role**, so assess both.

## 10. mTLS and service mesh: proves peer, not authorization

**Mutual TLS (mTLS)** authenticates both client and server with matching credentials while protecting the transport channel. In a service mesh, proxies/sidecars or ambient data planes can enforce mTLS and apply traffic policies.

| Claim | What mTLS can support | What mTLS does not prove by itself |
| --- | --- | --- |
| Confidentiality in transit | Channel is encrypted under proper TLS design. | Plaintext post-termination, logs, DBs, or hops outside mesh are safe. |
| Peer authentication | Peer holds private key/cert issued by trust domain. | Runtime has not been compromised by attackers. |
| Workload identity | Cert carries SPIFFE ID verified against trust bundle. | Service is permitted to call arbitrary methods/resources. |
| Rotation | Short-lived certs and auto-renewal shrink credential exposure. | Compromised workload cannot use a still-valid cert. |
| Policy enforcement | Proxies block improper traffic when PEP sits in path. | In-process/backdoor/host-network/batch paths are blocked. |

### Verifying mTLS operations

1. Both sides validate trust chains, SPIFFE ID/SAN, expiry, and trust bundles.
2. No **plaintext fallback** on mTLS-only paths.
3. Sidecar injection/mesh enrollment applied accurately across workloads/namespaces.
4. Can pods bypass sidecars via `hostNetwork`, direct endpoints, egress gateways, or policy exceptions?
5. Do mesh policies align with application-level policies?
6. Do cert/root rotations happen seamlessly without inadvertently widening trust?
7. Do logs/metrics show connection negotiations, denied requests, coverage, and telemetry health?

**Never share one trust domain across all environments** without assessing blast radius. A compromised development workload must not gain permission to call production APIs simply by sharing a root bundle.

## 11. Workload identity federation with cloud and CI/CD

**Workload Identity Federation** allows relying parties (cloud IAM, APIs, external services) to accept assertions from configured workload issuers instead of holding long-lived static secrets. In CI/CD, **short-lived OIDC tokens** can be exchanged for temporary cloud credentials.

### Claims/conditions to verify

| Component | Example | Check |
| --- | --- | --- |
| **Issuer** | CI OIDC issuer or cluster issuer. | Exact trusted issuer, managed JWKS/key rotation. |
| **Audience** | Cloud token exchange service, specific API. | Token intended for the exact relying party. |
| **Subject** | Repo/ref/environment/workload identity per provider. | Trust policy matches strict patterns without broad wildcards. |
| **Token freshness** | `exp`, `nbf`, `iat`, and TTL. | Reject expired/replayed/stale tokens per policy. |
| **Source authorization** | Protected branches, release environments, approvals. | Only authorized runs assume production roles. |
| **Assumed role** | IAM role with resources/actions. | No privilege escalation or out-of-scope cross-account paths. |
| **Revocation/reassessment** | Workflow deleted, repo owner changed, issuer policy changed. | Trust policies updated with negative tests. |

### A flawed trust policy

A production role accepting **any token from the CI issuer** or any repository in the organization. Attackers merely run a workflow in a weakly protected repo to assume production privileges.

### A stronger trust policy

Constrain **issuer + audience + repository/project + protected ref/environment + subject format** per provider, paired with minimal IAM permissions and release approvals. Specific claims differ across GitHub Actions, GitLab CI, cloud providers, or internal CI; **never copy sample policies across providers without checking semantics**.

**OIDC tokens authenticate runs only per issuer-signed claims; they do not prove source code is benign, artifacts are untampered, or deployments were approved**. Pair with pipeline security, code reviews, artifact provenance, and admission.

## 12. Policy-as-code and object-level authorization

A valid workload identity is merely one decision input. For example, `grade-worker` may need `grade.write` for system-assigned classes; `recommendation-worker` only needs `learning-history.read` for permitted purposes and tenants.

### Decision sample

```text
subject:
  spiffeId: spiffe://learning.example/workload/grade-worker/production
  environment: production
  trustDomain: learning.example
action: grade.write
resource:
  type: grade-record
  tenant: university-A
  classId: class-42
context:
  tokenAudience: grade-api
  requestTime: 2026-11-28T00:00:00Z
  policyVersion: zta-workload-v3

decision: ALLOW only if:
  - identity has valid issuer/chain and is in approved environment
  - action allowed for workload service role
  - resource tenant/class is within authorized assignment
  - workload posture or attestation requirement is met when mandated
  - denial, expiry and emergency revocation override grants
```

This is logical modeling, not a standard policy language. **Never accept `environment`, `tenant`, `spiffeId`, or `approved=true` from request JSON as trustworthy signals.** Attributes must originate from verified identity/authentication and authoritative sources.

### Defense in depth

- **Network/mesh:** restrict source/destination workloads and protocols.
- **API gateway:** validate tokens, audiences, scopes, methods, routes.
- **Application:** enforce tenant, class, object state, business permissions.
- **Cloud IAM/KMS:** limit resources/actions across storage, secrets, keys.
- **Data layer:** roles, row-level protections where appropriate, query and export monitoring.

Allowing mTLS `grade-worker -> grade-api` **does not inherently allow** modifying every student's grades.

## 13. PDP/PEP failure modes and policy freshness

When policy engines or identity issuers temporarily lose connectivity, "keeping services from failing" is a common excuse to **bypass Zero Trust**.

| Failure scenario | Behavior to evaluate | Risk |
| --- | --- | --- |
| PDP unavailable | Deny or restrict actions per approved failure policy; avoid auto-allowing sensitive actions. | Authorization bypass if fail-open. |
| JWKS/trust bundle not updated | Honor freshness/rotation policy and expiry, raise alerts. | Accepting expired keys or rotation outages. |
| Token expires mid-long-running job | Renewal/reauthentication per protocol and job lifecycle. | Copying static tokens with overly long TTLs. |
| Runtime posture telemetry lost | Record `UNKNOWN` state; apply missing-signal policy. | Treating "no alerts" as safe. |
| Permission newly revoked | Policy cache invalidates within approved bounds. | Old permissions persist. |
| Clock skew/time desync | Profile-based time validation, NTP monitoring, reasonable windows. | Accepting expired tokens or mass rejections. |

**Conditional fail-closed:** prioritize denial for unverified sensitive actions, while ensuring availability/recovery designs and owner-approved, evidenced break-glass workflows where needed. Never set one blanket behavior across all use cases without risk analysis.

## 14. Runtime posture and continuous verification

Identity granted at deploy cannot serve as permanent proof. Workloads may swap images, kernels, secrets, process states, or suffer runtime exploitation.

### Posture signals

| Signal | What to verify | Limitations |
| --- | --- | --- |
| Image digest + admission result | Only approved images deploy. | Does not prove running process stays unexploited. |
| Container security context | Non-root, privileges, capabilities, seccomp, mounts. | Admission pass may miss runtime drift. |
| Node/host trust | Node identity, patching, isolation, attestation where applicable. | Compromised nodes taint pod signals. |
| Runtime behavior | Unexpected exec, egress, file access, privilege shifts. | Telemetry has false positives/negatives and coverage gaps. |
| Vulnerability findings | Critical vulnerabilities and exposure, remediation. | Scanners do not prove exploitability or absence of compromise. |
| IAM usage | API actions, key uses, denied attempts, unusual scopes. | Incomplete logs or credentials abused elsewhere. |
| Network flows | mTLS coverage, unauthorized destinations, policy denies. | Does not replace business-level authorization. |

**Zero Trust does not require re-running a full image scan on every API call.** Design signals with appropriate freshness and clear policies: request-time checks for fast inputs, event-driven reassessment on deploy/attestation changes, periodic reviews for slower sources.

### Confidential computing/hardware attestation

TPM, TEE, or remote attestation can add execution-environment evidence per technology and threat model. **Never infer "hardware attested" means code is vulnerability-free, data cannot leak, or the workload may do anything.** Check attestation statements, freshness/challenges, trust roots, measurements/policies, verifiers, and software boundaries.

## 15. Supply-chain provenance differs from runtime workload identity

**Software supply-chain assurance** verifies artifact origins and build processes. **Workload identity** verifies communicating processes along runtime trust chains. They are related yet non-interchangeable.

| Claim | Suggested evidence | Does not automatically prove |
| --- | --- | --- |
| Source code reviewed. | Protected branches, approvals, review events. | Actual build used that exact commit. |
| Build ran via controlled workflow. | Signed provenance, builder identity, input/source digests. | Deployed artifact was not swapped. |
| Image digest approved. | Registry signatures, digests, admission evaluations. | Running container is uncompromised. |
| Pod granted right workload identity. | Attestation/registration, identity issuer logs. | Pod runs the approved image unless attestor binds image. |
| API request comes from credentialed workload. | mTLS/token validation logs. | Caller stays within approved business scope. |

**SLSA, in-toto, Sigstore**, or artifact signing can support provenance and policy gates when implemented right. An image signature proves binding between an artifact and a signer under a trust model; it does not prove software is benign. Verify **trusted signer identities, sources, build recipes, digests, approvals, and admission policies**.

### Chain-of-custody verification workflow

1. Source repository/ref/commit identified.
2. Build job identity and environment attested.
3. Artifact digest/provenance generated by trusted builder.
4. Registry stores artifact and signatures/attestations.
5. Admission policy accepts artifacts only from approved sources.
6. Pod identity mapping grants only permissions matching deployment.
7. Runtime policy and telemetry detect drift/incidents.

Every link needs an owner and evidence; skipping one link limits the final claim.

## 16. Secrets, KMS, and credential custody

In Zero Trust, **credential custody** directly impacts workload impersonation risk:

- Avoid putting production secrets in images, repositories, CI logs, or overly broad environments.
- Prefer **short-lived credentials** or dynamic secrets over static API keys where appropriate.
- Secret/KMS access must bind to authenticated workload identity, resource, and operation.
- Keys/secrets should separate environments, applications, and purposes to limit blast radius.
- When a service is compromised, rotate/revoke credentials and assess remaining valid tokens/sessions/keys.
- Restrict access to metadata services, instance roles, secret mounts, and sidecar sockets.
- Monitoring must detect anomalous decrypt/get-secret calls without logging secret values.

### Envelope encryption and KMS authorization

A grade service may use KMS to unwrap DEKs. Valid service credentials do not mean permission to decrypt **every production KEK**. IAM/KMS policies must restrict keys, contexts, actions, tenants, or workload identities where providers support them. Run both positive and negative tests.

**Encryption does not solve authorization:** if a workload can decrypt data outside its task scope, KMS lets attackers bulk-read data once the workload is breached.

## 17. Lifecycle: deploy, scale, rotation, termination, and revocation

Workloads are short-lived with constantly changing instance counts. Manage lifecycles for **identities, credentials, authorization, and artifact trust**.

| Event | Actions needed | Evidence |
| --- | --- | --- |
| Deploy new service | Approve identity, selectors, SA/roles, resource permissions, and images. | Change records, admission, attestation, IAM policies. |
| Scale out | New instances get right identities and dedicated/scoped credentials. | Issuance logs, nonces/keys, cross-workload deny tests. |
| Rollout new image | Check provenance, vulnerabilities, posture, and policy compatibility. | Digests/signatures, deployment/admission evidence. |
| Credential expiry | Controlled renewal; fail safely when refresh fails. | Rotation tests, issuance/expiry observations. |
| Workload termination | Revoke or let short-lived credentials expire per risk; remove access. | Offboarding, IAM changes, outstanding credential inventory. |
| Service ownership change | Review owners, roles/tenants/permissions, and trust selectors. | Review/approval history. |
| Incident/secret exposure | Contain identities, tokens, certs, keys, and dependent services. | Incident timelines, revocation/rotation/retest evidence. |
| Trust root/issuer rotation | Distribute bundles, safe overlap, retire old roots on time. | Compatibility and negative verification tests. |

### Short-lived does not equal immediate revocation

Self-contained JWTs or X.509 certificates may remain accepted until expiry if verifiers lack revocation mechanisms. State **actual revocation latency**, cache TTLs, and impact if a workload is breached. Sensitive operations may need audience-scoped token exchange or more frequent policy checks.

### Do not arbitrarily reuse service accounts

If an old job retires and its identity/role is reassigned to a lower-trust job, audit history and permissions can cause privilege confusion. Govern identity reuse, naming/versioning, owner transfers, and pre-grant reviews.

## 18. Cross-cluster, multi-cloud, and trust domain federation

Workloads often span multiple Kubernetes clusters, cloud accounts, regions, or datacenters. When sides lack shared trust anchors, **establish and constrain trust** deliberately.

| Scenario | Issue | Assurance requirement |
| --- | --- | --- |
| Cluster A calls API in cluster B in same org. | Distinct trust bundles/issuers and identity mappings. | Cross-cluster auth, audiences, and service/environment policies. |
| On-prem service accesses cloud object store. | Static credentials or overly broad cloud roles. | Federation with specific identity and audience, temporary credentials, IAM least privilege. |
| Vendor runs workloads in their tenant. | No direct control over vendor attestation/IAM. | Trust agreements, provider evidence, contracts/scope, explicit external identity mappings. |
| Multi-tenant SaaS sharing a mesh. | Two tenants with same service names or shared trust roots. | Tenant isolation, resource authorization, cross-tenant negative tests. |
| DR region receives backup workloads. | Copied credentials/roots or widened trust policies during recovery. | DR authorization reviews, secret separation, drills, and audits. |

**Federation is not merging two trust domains into one shared domain.** Side A should accept only **identities, issuers, constraints, and actions** approved by contract/policy—never trusting all identities from domain B.

### Minimum trust agreement

1. Identities and authority of each issuer, trust roots, and rotation lifecycles.
2. Subject formats, namespaces, tenants/environments, and collision prevention.
3. Audiences, token/cert lifetimes, accepted algorithms, and validation semantics.
4. Permitted use cases/actions/resources and owner responsibilities.
5. Onboarding, re-attestation, incident notification, and revocation procedures.
6. Provider-supplied evidence, review cadence, and audit rights.
7. Break-glass/DR/termination procedures and target revocation times.

When trust roots expire or an issuer is compromised, have a revocation plan that **does not inadvertently accept unapproved trust chains**.

## 19. Egress, data exfiltration, and data purpose limitation

A workload can hold a valid identity yet send data to an unexpected endpoint, for example:

- `grade-worker` sends grades to an attacker-controlled hostname.
- A job holds `storage.objects.get` across an entire production bucket instead of one prefix.
- A recommendation service reads tables containing PII unneeded for the feature.
- A service suffers SSRF and uses its cloud role to read metadata/KMS/secrets.

### Defense-in-depth

| Layer | Control | Evidence/test |
| --- | --- | --- |
| **Network egress** | Permit only approved destinations/protocols; DNS/egress gateway controls. | Network flow logs, deny unknown destination tests. |
| **Service-to-service authentication** | mTLS, issuer, and audience verification. | Wrong-peer/trust-domain tests. |
| **Data authorization** | Data class, purpose, tenant, object, and action policies. | Cross-tenant read/export negative tests. |
| **Cloud IAM** | Resource-scoped permissions; deny wildcard keys/buckets when unnecessary. | Effective policy tests; least privilege reviews. |
| **KMS/secrets** | Workload-bound decrypt/read permissions, audit unusual access. | Unauthorized decrypt tests and key-use telemetry. |
| **Response/data filtering** | Data minimization, masking, volume/rate controls. | Sample outputs and data-flow testing. |
| **Runtime monitoring** | Detect unexpected outbound hosts, bulk reads, and anomalous decrypt volumes. | Alert/telemetry health and incident drills. |

**Blocking external connections alone is insufficient**: if a workload is permitted to call a vendor yet vendor credentials leak or payloads carry out-of-purpose data, evaluate **what data**, not just destination.

## 20. Async messaging, batch jobs, and token scope

Zero Trust applies beyond HTTP request/response. A worker pulling messages from a queue may need to verify:

1. **Queue-level authentication:** which workloads can publish/consume?
2. **Message provenance:** is producer identity verified at the broker or inside a signed envelope? Are self-asserted headers trustworthy?
3. **Authorization:** is the producer authorized to request the consumer's action on the specific resource?
4. **Replay/idempotency:** can replayed or out-of-order messages cause unauthorized updates?
5. **Data scope:** does the payload carry PII/secrets beyond purpose?
6. **Message integrity:** TLS/channel security and signatures/MACs across trust boundaries where needed.
7. **Dead-letter/retry:** can stale messages keep executing after permission revocation or job expiry?

### Confused deputy via queues

A public API accepts a message like `{"studentId": "...", "action": "grade.write"}` and enqueues it directly to a privileged worker. The worker trusts `studentId` and performs the write because the queue producer is authenticated. This is a **confused deputy**: a low-privileged caller borrows a high-privileged service.

Mitigation: API must authenticate and authorize the request; messages carry **verified-source context**, consumers verify scope/business authorization or properly designed bounded capabilities/tokens; never treat "arrived from internal queue" as sufficient.

### Scheduled jobs

CronJobs can use ephemeral identities bound to pods/jobs, separating permissions from interactive services. When jobs finish, credentials must not be copied to other jobs. Review lifetimes, retry windows, privileged database migrations, manual reruns, and emergency access.

## 21. Workload risk profiles by use case

Not every workload needs hardware attestation or identical TTLs. Select targets based on the impact of **impersonating, compromising, or abusing a principal**.

| Use case | Impact if breached | Assurance objective |
| --- | --- | --- |
| Public content renderer | Deface content/inject malware for users. | Artifact provenance, minimal read-only identity, integrity, egress controls. |
| Course recommendation worker | Improperly read personal data or profile outside purpose. | Workload-bound identity, purpose-aware data permissions, egress, logs. |
| Grade writer | Alter grades and manipulate academic records. | Strong origin/binding, scoped API permissions, object-level authorization, tamper-proof audits. |
| Identity synchronizer | Create unauthorized accounts/privileges. | Tight issuer/role, provenance, separation of duties, anomaly monitoring. |
| CI deployer | Deploy arbitrary images to production. | Restricted OIDC subjects, release approvals, artifact attestations, admission gates. |
| Database migration job | Alter schemas or bulk-delete data. | JIT authorization, approvals, bounded duration, backups/rollbacks, and audits. |
| Backup/restore worker | Read all data and keys; ransomware impact. | Separate high-privilege identity, protected storage/KMS, tested restores. |
| External vendor processor | Access data beyond contract scope. | Federation/contract trust, data minimization, scoped credentials, periodic assurance. |

### Risk assessments must examine

Threat actors, entry points, key/token exposure, resource sensitivity, identity issuer trust, node/CI compromise, lateral movement, blast radius, data lifetime, logging coverage, dependencies, and failure modes.

**One uniform "mTLS required" policy across all use cases may be necessary yet insufficient:** grade-editing and public-doc-reading permissions must differ.

## 22. Sample control set for Workload Trust Assurance

The following `WLT-01` through `WLT-20` IDs are **illustrative internal control codes**, not NIST/SPIFFE/ISO clause numbers.

| Control ID | Verifiable requirement | Primary owner / evidence |
| --- | --- | --- |
| **WLT-01** | Every in-scope workload has an identity, owner, environment, business purpose, and inventory entry. | IAM/app owner; inventory reconciled with runtime. |
| **WLT-02** | Identity bootstrap binds to attestation signals with proper provenance/authority. | Platform/identity owner; attestation configs/tests. |
| **WLT-03** | Each trust domain/issuer has root/bundle, naming, and rotation policies. | PKI/IAM owner; trust bundle reviews. |
| **WLT-04** | Reject self-asserted identities and unsigned/mismatched credentials. | App/mesh owner; negative authn tests. |
| **WLT-05** | Credentials have minimal TTL/audience/scope; static secrets require risk-reviewed exceptions. | IAM/security; token/config and rotation evidence. |
| **WLT-06** | Kubernetes SAs, RBAC, pod token projection, and cloud IAM follow least privilege. | Platform/cloud owner; effective privilege tests. |
| **WLT-07** | mTLS/transport trust enforced on all in-scope paths without plaintext bypass. | Mesh/network owner; runtime handshake tests. |
| **WLT-08** | APIs/resource servers validate issuer, audience, key, expiry, and token use. | API owner; JWT/cert negative tests. |
| **WLT-09** | Authorization separated from authentication, checking action/resource/tenant/context. | App/data owner; object-level negative tests. |
| **WLT-10** | PEPs cover all paths; PDP/PIP use trusted sources and defined fail behavior. | Security architecture; bypass/failure tests. |
| **WLT-11** | Artifacts carry source/build provenance and admission checks match risk. | Supply-chain/DevSecOps; signed provenance + admission tests. |
| **WLT-12** | Container/node runtime posture and privileges monitored in scope. | Platform/runtime owner; admission/runtime evidence. |
| **WLT-13** | Secrets, KMS, and keys scoped per workload/resource, absent from images/logs. | Secrets/KMS owner; IAM and secret-scan tests. |
| **WLT-14** | Egress and data access satisfy approved purposes only. | Network/data owner; egress and tenant isolation tests. |
| **WLT-15** | Queue, batch, CI, and serverless paths do not bypass identity/policy. | App/platform owner; async, CI, cold-start tests. |
| **WLT-16** | Credentials, trust roots, and workload roles rotate/revoke/deprovision on triggers. | IAM/platform owner; revocation/rotation tests. |
| **WLT-17** | Federation across clusters/clouds/vendors has trust agreements, issuers, and constraints. | Third-party/identity owner; cross-domain negatives. |
| **WLT-18** | Logs/telemetry record source, correlation, decision, policy version, retention, and coverage. | SOC/observability; evidence sampling. |
| **WLT-19** | Incidents and findings have containment, owners, remediation, and retests. | Incident/control owner; issue closure evidence. |
| **WLT-20** | Continuous assurance covers change/drift triggers and exception expiry reviews. | GRC/control owner; monitoring and reassessment records. |

**Assessment outcomes apply per control.** A service passing `WLT-07` (mTLS) can still FAIL `WLT-09` (cross-tenant rights) and be NOT VERIFIED on `WLT-11` (insufficient provenance). Never conclude "workload trusted" from a small subset.

## 23. Kubernetes projected tokens: scoping audience and lifetime

When a workload genuinely needs a service account token, a projected token with an audience specific to the verifier can be used instead of default Kubernetes API tokens. The following manifest is a **structural template** requiring adaptation to cluster version/issuer and workload federation providers.

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: grade-export-job-example
  namespace: learning-prod
spec:
  serviceAccountName: grade-export-job
  automountServiceAccountToken: false
  restartPolicy: Never
  containers:
    - name: exporter
      image: registry.example/grade-exporter@sha256:REPLACE_WITH_APPROVED_DIGEST
      volumeMounts:
        - name: workload-identity-token
          mountPath: /var/run/workload-identity
          readOnly: true
      # The application exchanges this audience-bound token with
      # the explicitly configured relying party; never log the token.
  volumes:
    - name: workload-identity-token
      projected:
        sources:
          - serviceAccountToken:
              path: token
              audience: grade-export-token-exchange
              expirationSeconds: 3600
```

**Limitations:** the manifest omits `securityContext`, resource limits, node/admission controls, network policies, RBAC, token-exchange policies, and IAM bindings; `expirationSeconds` is a **request** constrained by Kubernetes/providers and does not guarantee the issuer mints the exact requested TTL. Inspect issuers, token audiences, API server trust, and rotation behavior; mounted tokens remain readable secrets if the container is breached.

### Do not configure token audiences arbitrarily

Different verifiers must accept **only their intended audience**. An access/SA token minted for the Kubernetes API must not be accepted by an external cloud role exchange. Multi-audience tokens, if supported, require risk review since they widen exposure upon leakage.

## 24. Policy-as-code: binding identity to action and tenant

This is an illustrative **pseudo-policy** using YAML syntax for internal rules—not Kubernetes `NetworkPolicy`, Istio `AuthorizationPolicy`, OPA Rego, or production syntax of any specific engine:

```yaml
policyId: WLT-GRADE-WRITE
version: "v3"
defaultDecision: DENY
trust:
  acceptedIssuers:
    - "https://issuer.learning.example"
  acceptedTrustDomains:
    - "learning.example"
  acceptedAlgorithms:
    - "RS256"
    - "ES256"
  audiences:
    - "grade-api"
  rejectExpiredCredentials: true
  requireVerifiedIdentity: true
rules:
  - id: only-grade-writer-can-write
    effect: ALLOW
    subject:
      spiffeId: "spiffe://learning.example/workload/grade-worker/production"
      environment: "production"
    action: "grade.write"
    resource:
      type: "grade-record"
      tenantFromTrustedPolicySource: "assigned-tenant"
      classFromTrustedPolicySource: "assigned-class"
    conditions:
      - identityBindingCurrent
      - workloadRoleApproved
      - deploymentProvenanceApproved
      - noActiveRevocation
evidence:
  requireDecisionLog: true
  includePolicyVersion: true
```

`tenantFromTrustedPolicySource` and `classFromTrustedPolicySource` are **hypothetical descriptive variables**, not automatic rules; values must come from trusted authorization sources and be validated. Client-sent roles, tenants, or posture must never act as authoritative sources. If an engine lacks native support for these conditions, implement them via actual mechanisms and test PEPs along the path.

### Risks when policies check prefixes only

A rule like "any SPIFFE ID starting with `spiffe://learning.example/` gets `grade.write`" risks granting access to recommendation jobs, staging workloads, or external federated identities. Match service identities alongside **trust domain, environment, purpose, and tenant/resource attributes** per requirements.

## 25. Java/Spring Boot: workload JWT validation and in-app policy

Consider a Java API `grade-api` receiving **JWT access tokens** from workloads via an approved issuer. Spring Security Resource Server handles signature/token lifecycle validation; applications still need exact issuer, audience, token purpose, identity mapping, and **business authorization**.

### 25.1. Resource server checking issuer and audience

The snippet below illustrates **one Spring Security configuration**; verify APIs and dependencies against your project's Spring Boot/Spring Security versions rather than treating it as a production-ready template.

```java
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;
import org.springframework.security.web.SecurityFilterChain;

@ConfigurationProperties(prefix = "security.workload")
record WorkloadSecurityProperties(String issuer, String audience) {}

@Configuration
@EnableConfigurationProperties(WorkloadSecurityProperties.class)
public class WorkloadApiSecurity {

    @Bean
    SecurityFilterChain workloadFilterChain(HttpSecurity http)
            throws Exception {
        http.authorizeHttpRequests(auth -> auth
            .requestMatchers("/actuator/health").permitAll()
            .requestMatchers("/internal/grades/**").authenticated()
            .anyRequest().denyAll());
        http.oauth2ResourceServer(oauth ->
            oauth.jwt(Customizer.withDefaults()));
        return http.build();
    }

    @Bean
    JwtDecoder workloadJwtDecoder(WorkloadSecurityProperties props) {
        NimbusJwtDecoder decoder = NimbusJwtDecoder
            .withIssuerLocation(props.issuer()).build();
        OAuth2TokenValidator<Jwt> issuerAndTime =
            JwtValidators.createDefaultWithIssuer(props.issuer());
        OAuth2TokenValidator<Jwt> intendedAudience = jwt ->
            jwt.getAudience().contains(props.audience())
                ? OAuth2TokenValidatorResult.success()
                : OAuth2TokenValidatorResult.failure(
                    new OAuth2Error("invalid_token",
                        "Wrong workload audience", null));
        decoder.setJwtValidator(
            new DelegatingOAuth2TokenValidator<>(
                issuerAndTime, intendedAudience));
        return decoder;
    }
}
```

**Assurances missing from the snippet:**

- Accept only **access tokens with the right intended-use/issuer/token type**, configuring algorithm/JWK pinning or protocol allowlists; do not accept arbitrary signed JWTs.
- `security.workload.issuer` and `security.workload.audience` must come from protected configuration management with change review, never from requests.
- Authenticating HTTP requests in the filter chain does not handle **service-to-service mTLS** if architecture mandates it; combine properly with mesh/gateway and trust boundaries.
- Role/tenant/object authorization, rate limits, CSRF (if cookies/browsers apply), error handling, availability/JWKS cache/rotation, token revocation, and telemetry must be designed outside this snippet.
- Spring checks `iss`/`exp` per decoder; never assume a `sub` claim maps to a production role without approved identity linking.

### 25.2. Checking workload principal and class-level authorization

```java
// Illustrative application interfaces and types, not standalone code.
@Service
public class GradeWriter {
    private final ApprovedWorkloadRegistry registry;
    private final ClassAssignmentPolicy assignmentPolicy;
    private final GradeRepository gradeRepository;

    @Transactional
    public void updateGrade(
            JwtAuthenticationToken authentication,
            UUID gradeId,
            GradePatch patch) {

        Jwt verifiedJwt = authentication.getToken();
        String issuer = verifiedJwt.getIssuer().toString();
        String subject = verifiedJwt.getSubject();

        // This lookup is managed by authorized provisioning,
        // not by request-supplied display names or labels.
        WorkloadPrincipal principal =
            registry.requireActiveWorkload(issuer, subject);
        Grade grade = gradeRepository.requireById(gradeId);

        if (!assignmentPolicy.mayWriteGrade(
                principal, grade.getTenantId(),
                grade.getClassId(), grade.getStatus())) {
            throw new AccessDeniedException(
                "Workload not authorized for this grade");
        }
        grade.apply(patch);
    }
}
```

**Why is this logic needed?** A verified JWT from `grade-worker` does not mean any `gradeId` belongs to the tenant/class that worker handles. If an attacker breaches a valid instance, object-level permissions shrink the blast radius.

**Limitations:** `ApprovedWorkloadRegistry` and `ClassAssignmentPolicy` are application-designed; validate issuer/subject namespaces, policy freshness, transactions/races, auditing, and revocation. Never trust unverified decoded JWTs or HTTP headers like `X-Workload-ID` as principals.

## 26. CI/CD OIDC trust policy: no production wildcards

An illustrative policy **at requirements level**, not AWS/GCP/Azure/GitHub/GitLab IAM syntax:

```yaml
role: learning-prod-deployer
tokenExchange:
  issuer: "https://ci-issuer.example"
  audience: "cloud-sts-prod"
  allowedSubjects:
    - "repo:learning-platform:environment:production"
  requiredClaims:
    repositoryId: "approved-repo-id"
    ref: "refs/heads/main"
    workflow: "release-deploy"
    environment: "production"
  maxSessionDurationSeconds: 900
authorization:
  actions:
    - "deploy:approved-artifact"
  resources:
    - "learning-prod/grade-service"
  requireArtifactDigestApproved: true
  requireReleaseApproval: true
  defaultDecision: DENY
```

**Do not copy verbatim:** claim names, subject formats, and STS-checkable conditions vary by provider; some attributes can only be checked in CI policy/admission rather than IAM trust policies. Separate **genuine issuer-signed claims** from easily spoofed metadata, and verify restrictions via negative tests.

### Non-negotiable rules

1. Untrusted pull requests/forks must never assume production roles.
2. Only approved repositories/workflows/environments/refs may exchange tokens.
3. Short-lived tokens, explicit audiences, minimal permissions, zero static cloud access keys in pipelines.
4. Build artifacts bind to digests/provenance and deploy policies.
5. Workflow files/permissions and protected branches/environments require reviews; never trust workflow names alone.
6. Logs capture role assumptions and auditable claims without logging raw tokens.
7. When projects/teams retire, revoke and monitor trust policies/IAM roles.

## 27. Workload Trust test suite: valid, invalid, and failure paths

A rigorous assessment tests **positive, negative, failure, race, and lifecycle paths**, not just an "mTLS: ON" screenshot.

| Test ID | Scenario | Expected result |
| --- | --- | --- |
| **TC-WLT-01** | Workload with right SA/namespace/issuer receives approved identity. | Attestor issues expected subject, TTL/audience, and logs. |
| **TC-WLT-02** | Pod using different SA spoofs valid workload's labels/name. | Not issued privileged identity if selectors/policy block it. |
| **TC-WLT-03** | Staging workload requests production credentials. | Denied even with matching service name. |
| **TC-WLT-04** | Untrusted certificate or wrong SPIFFE ID. | mTLS handshake/policy rejects. |
| **TC-WLT-05** | Workload calls plaintext on an mTLS-only endpoint. | No plaintext fallback. |
| **TC-WLT-06** | Service has valid cert but lacks `grade.write` permission. | API/PEP denies action. |
| **TC-WLT-07** | Valid grade worker requests editing another tenant's grade. | Denied at app/data policy with proper audit. |
| **TC-WLT-08** | JWT has tampered signature or untrusted issuer key. | Resource server rejects. |
| **TC-WLT-09** | JWT has valid signature yet `aud` targets another API. | Resource server rejects. |
| **TC-WLT-10** | Expired JWT, `nbf` in future, or wrong issuer. | Rejected per approved policy/clock skew. |
| **TC-WLT-11** | User ID token submitted instead of workload access token. | Rejected per intended-use/type policy. |
| **TC-WLT-12** | Legacy API path bypasses proxy/mesh PEP. | Network/API policy or test detects/blocks bypass. |
| **TC-WLT-13** | Pod SA lacking Kubernetes API rights tries reading secrets. | RBAC denies with alert/audit. |
| **TC-WLT-14** | Workload unauthorized for another cloud KMS key. | KMS decrypt denied. |
| **TC-WLT-15** | CI OIDC token originates from untrusted branch/repo. | Token exchange to production role denied. |
| **TC-WLT-16** | CI job has right claims yet unapproved artifact digest. | Admission/deploy blocked. |
| **TC-WLT-17** | Container image has forged signature or improper provenance. | Supply-chain policy denies/flags review. |
| **TC-WLT-18** | Approved image requests disallowed runtime privileges or mounts. | Admission/runtime policy blocks or alerts. |
| **TC-WLT-19** | Node/attestor cannot prove trust source. | Privileged identity withheld; status `NOT VERIFIED`. |
| **TC-WLT-20** | Trust bundle/issuer key rotation during live traffic. | Valid traffic continues; expired/retired roots rejected post-transition. |
| **TC-WLT-21** | Old credential used after termination/role revocation. | Matches TTL/revocation policy; record actual latency. |
| **TC-WLT-22** | JWT/policy cache holds old grant post-ACL update. | Invalidation/freshness meets limits. |
| **TC-WLT-23** | PDP or policy PIP disconnects. | No auto-allow of sensitive actions; logging/recovery works. |
| **TC-WLT-24** | Service sends data to unapproved outbound host. | Egress policy blocks and records evidence. |
| **TC-WLT-25** | Worker consumes message sent by unauthorized producer. | Consumer/broker policy denies or quarantines. |
| **TC-WLT-26** | Message retried/replayed after permissions revoked. | Unauthorized action blocked; idempotency and audits work. |
| **TC-WLT-27** | Workload authorized to read object A requests object B on same API. | Object/tenant policy denies. |
| **TC-WLT-28** | Workload Identity provider outage during scale-up. | Approved failure behavior; no fallback to static privileged secret. |
| **TC-WLT-29** | Pod/runner identity/environment shifts post-deploy. | Drift detected, triggering reassessment/containment. |
| **TC-WLT-30** | Signed image lacking proof of actual running image. | Cannot conclude running workload is fully verified. |
| **TC-WLT-31** | External federated identity shares service name under different trust domain. | No collision/cross-domain escalation. |
| **TC-WLT-32** | Workload secret/token appears in test logs. | Secret scan/redaction alerts and rotation policy runs. |
| **TC-WLT-33** | Simulated credential compromise incident. | Revoke/rotate, blast-radius check, recovery, and retest. |
| **TC-WLT-34** | Telemetry pipeline drops logs while dashboard stays silent. | Sensor-health check spots evidence gap. |
| **TC-WLT-35** | New policy version widens access and rolls back. | Approvals, regression tests, decision evidence, old policy stays bounded. |

### Test result requirements

- **Expected:** policy/control ID, subject, action, resource, context, time window.
- **Actual:** allow/deny at PEP, status code, and resource state—not just network errors.
- **Evidence:** identity/issuer/policy version, build/image digest, cluster/namespace, test fixtures, request/trace ID, timestamp.
- **Limitations:** trust paths, cache/TTL windows, untested external/vendor components, missing-telemetry failures.
- **Safety:** use synthetic identities, namespaces, test keys, and authorized environments; never test real secrets or disrupt production out of scope.

## 28. Traceability: from threat to claim, control, and evidence

| Risk/threat | Verifiable claim | Control | Tests and evidence |
| --- | --- | --- | --- |
| Pod spoofs SA/label to gain prod identity. | Issuer issues identity only when attestation rules truly pass. | WLT-02/03 | TC-WLT-02/03, registration rules, issuance logs. |
| Valid mTLS client writes any grade. | Resource/object authz bounds scope properly. | WLT-09 | TC-WLT-06/07/27, policies and negative results. |
| Untrusted runner assumes prod role. | STS trusts only approved CI subjects/environments/refs. | WLT-05/11/17 | TC-WLT-15/16, issuer/JWT claim and IAM policy tests. |
| Mesh bypassed via direct IP/port. | All in-scope paths enforced by PEPs. | WLT-07/10 | TC-WLT-05/12, traffic/topology traces. |
| Token retains access post-service retirement. | Credentials/roles expire/revoke per risk-approved bounds. | WLT-16 | TC-WLT-20/21/22, revocation events/time logs. |
| Worker receives spoofed queue message. | Only authorized producers and valid actions execute. | WLT-15/09 | TC-WLT-25/26, broker ACLs + application logs. |
| Service egresses PII out of purpose. | Network and data access constrained to scope. | WLT-14/13 | TC-WLT-24/27, data lineage/flow logs. |
| Runtime compromised despite signed image. | Admission and runtime posture monitored; findings handled. | WLT-11/12/19 | TC-WLT-17/18/29, runtime telemetry and retests. |
| IdP/PDP outage leads to fail-open. | Failure paths do not auto-grant sensitive privileges. | WLT-10/20 | TC-WLT-23/28, chaos/failure evidence. |

### Conclusions must be bounded to claims

Testing token validation on an HTTP API supports concluding the API **rejected a specific set of invalid tokens in the tested release/cluster**. Never extrapolate that:

- All clients and protocols were tested.
- All runtimes were attested.
- Image signatures and chains of custody are intact.
- All object-level authorizations are correct.
- Revocation is instantaneous.
- All external processors/vendors comply.

Security assurance requires a **explicitly bounded claim–evidence chain**, not a padlock icon substituting for a verdict.

## 29. Evidence package: proving workload identity and policy operate

A quality audit requires **evidence with source, scope, timestamp, and method**, not just architectural narratives or "green" dashboards.

| Artifact | Which claim does it support? | What to inspect |
| --- | --- | --- |
| **Workload inventory** | Which identities may exist and who owns them. | Reconcile with runtime, service accounts, IAM roles, ephemeral jobs. |
| **Trust/attestation configuration** | Issuer grants workload identities only under valid conditions. | Registration selectors, namespace/SA/host controls, edit permissions. |
| **Trust bundles/JWKS/certificate inventory** | Peer verification relies on trusted roots/keys. | Versions, rotations, expiries, trust domains, and effective configs. |
| **Runtime mTLS telemetry** | Connections use mTLS within scope/time. | Positive/negative handshakes, missing sidecars, direct paths. |
| **JWT validation test reports** | APIs reject wrong issuer/audience/type/signature/lifetime. | Build/runtime configs, test data, expected/actual. |
| **Authorization decision logs** | PDP/PEP decide and enforce action/resource accurately. | Correlation, policy versions, input provenance, bypass paths. |
| **Kubernetes SA/RBAC/IAM reviews** | Service account/role privileges do not exceed needs. | Effective policies, namespaces, cloud accounts, permissions. |
| **Build and artifact provenance** | Artifacts originate from approved builders/sources. | Signer identities, artifact digests, issuance, admission matching. |
| **Runtime posture/EDR/admission** | Posture and post-deploy shifts are governed. | Sensor coverage, false positives, enforcement, and exceptions. |
| **Secret/KMS access logs** | Only authorized workloads use keys/secrets. | Key IDs, decrypt anomalies, denied tests, log retention. |
| **Issuer/role/credential lifecycle** | Renewals, expiries, revocations, retirements follow policy. | Actual TTL/revocation latency, root rotation tests. |
| **Third-party reports/contracts** | Shared responsibilities and vendor controls in scope. | Coverage, audit periods, exceptions, customer controls. |
| **Findings, changes, retests** | Deviations detected, fixed, and re-verified. | Closed tickets != PASS retests; owners/approvals/limits. |

### Seven evidence quality criteria

1. **Relevance:** which claim/control does the evidence support? An mTLS log does not prove business authorization.
2. **Provenance:** who produced it, via which collector, and can integrity be verified?
3. **Completeness:** covers all in-scope services, namespaces, clusters, routes, async paths, and versions?
4. **Freshness:** do policy/trust bundles, image digests, and IAM roles still match running state?
5. **Repeatability:** can tests be reproduced using permitted fixtures, expected/actual, and config steps?
6. **Confidentiality:** excludes raw tokens, private keys, PII, or secrets from broad reports?
7. **Limitations:** states exceptions, bypass paths, telemetry gaps, vendor unknowns, and timing windows?

**Evidence decays fast** when workloads deploy dozens of times daily. Bind artifacts to **build ID, image digest, issuer/trust domain, namespace, policy version, timestamp, and assessed environment**, never reusing last month's conclusion for new configs without impact reviews.

## 30. Assurance case: claim, argument, evidence, and limitations

An **assurance case** presents an evidence-based argument for a security objective. For Workload trust:

### High-level claim

> **CLAIM-WLT-01:** In production release R, calls from `grade-worker` to `grade-api` are accepted only when the workload is authenticated under an approved issuer/identity, credentials are valid, policy permits the action, and data belongs to the assigned class/tenant.

### Argument structure

| Subclaim | Minimum evidence | Example status |
| --- | --- | --- |
| **SC-01:** Issuer grants identity only to the right workload. | Attestation selectors, registration reviews, TC-WLT-01/02/03. | PASS in cluster A. |
| **SC-02:** Service-to-service channel resists spoofed peers. | Runtime mTLS config, TC-WLT-04/05/20. | PASS on main HTTP path. |
| **SC-03:** JWT rejects tokens from other parties. | Issuer/audience/type/signature/expiry negative tests. | PASS on API v2. |
| **SC-04:** Business authorization prevents cross-tenant/class writes. | Policy configs, TC-WLT-06/07/27, DB side-effect tests. | PASS on tested fixtures. |
| **SC-05:** Batch/legacy paths do not bypass. | API topology, queue tests, egress tests. | NOT VERIFIED: legacy export job. |
| **SC-06:** Revocation and posture drift are controlled. | TC-WLT-21/22/29, telemetry and runbooks. | FAIL: policy cache holds stale permissions past bounds. |

**Accurate conclusion:** the high-level claim **cannot pass** while SC-05 lacks evidence and SC-06 fails, even if mTLS/JWT checks passed. Open findings, remediate, and retest to raise confidence.

### Three assessment types

- **Design adequacy:** do identity/attestation/PEP/PDP architectures address chosen threat scenarios?
- **Implementation effectiveness:** do issuers, trust policies, proxies, app code, and IAM work properly on the build/cluster?
- **Operating effectiveness:** are rules sustained as workloads change, certs rotate, incidents occur, and telemetry drops?

A sleek design doc **does not replace** negative tests; a passing staging test suite **does not prove** production operating effectiveness.

## 31. Illustrative operational audit record

A workload authorization decision can record fields structured as follows. This is an **audit sample**, not a mandatory log schema for every policy engine.

```yaml
eventId: "synthetic-event-001"
timestamp: "2026-11-28T00:00:00Z"
environment: "production"
cluster: "learning-prod-a"
policy:
  id: "WLT-GRADE-WRITE"
  version: "v3"
subject:
  kind: "workload"
  issuer: "https://issuer.learning.example"
  spiffeId: "spiffe://learning.example/workload/grade-worker/production"
  credentialReference: "redacted-fingerprint-or-key-id"
  attestationReference: "attestation-event-ref"
request:
  action: "grade.write"
  resourceType: "grade-record"
  tenant: "university-A"
  resourceReference: "synthetic-grade-id"
  correlationId: "synthetic-correlation"
decision:
  result: "DENY"
  reasonCode: "RESOURCE_SCOPE_MISMATCH"
  enforcedBy: "grade-api"
assurance:
  sourceVerified: true
  runtimePosture: "NOT_VERIFIED"
  evidenceReference: "test-TC-WLT-07"
  limitations:
    - "This event does not prove all requests were gated"
```

### Logging requirements

- Log only **identity identifiers, key references, and policy/decision metadata** sufficient for audits; never log raw access tokens, private keys, passwords, or full sensitive payloads.
- When logging `attestationReference`, ensure it points to protected original evidence with retention.
- Do not blindly trust all logs: applications can be breached and forge logs; verify provenance, signing/integrity, collector pipelines, access controls, and external reconciliation when needed.
- An API "DENY" proves only that the specific request was rejected; confirm **zero side effects** on DBs/queues/downstream systems.
- Correlation IDs aid investigation yet do not prove identity; never use them as authorization tokens.
- Record or reference runtime posture freshness and attribute provenance when used in decisions.

## 32. Case study: CI OIDC wildcard exposes production role

### Context

A learning platform migrated from static cloud access keys to **OIDC workload federation** for CI/CD. The team configured the production IAM role to trust all OIDC tokens from the same CI issuer and organization, omitting repository, workflow, protected branch, or environment restrictions.

An attacker gained the ability to edit workflows in a weakly protected repository within the org. That run received a valid OIDC token and assumed the production deploy role without stealing any long-lived secrets.

### Why did the control fail?

| Component | Observation | Conclusion |
| --- | --- | --- |
| OIDC signature | Token carried a valid signature from a trusted issuer. | Issuer authentication worked, yet **scope of trust was too wide**. |
| Subject/claims policy | Trust policy checked issuer/org only. | Missing repo/ref/environment constraints. |
| IAM permissions | Role allowed deploying multiple production services. | High blast radius, lacking least privilege. |
| Artifact provenance | Checked only image presence in registry, not approved digest/build. | Unapproved runs could deploy new artifacts. |
| Release controls | No environment approvals/independent verification required. | Missing risk-appropriate separation of duties. |
| Assurance tests | Tested only tokens from valid workflows. | Missing negative tests `TC-WLT-15/16`. |

### Remediation sequence

1. **Containment:** restrict/disable the overbroad trust role per incident/change process; identify potentially affected role assumptions and deployments.
2. **Scope analysis:** reconcile issuers, actual claims, repositories/workflows/branch protections, IAM resources, audit logs, temporary credentials, and artifact digests.
3. **Policy correction:** enforce issuer/audience, subject/repo ID, protected ref/environment per provider; narrow assumed-role resources/actions.
4. **Supply-chain gate:** verify provenance/signers/digests and admission policies; separate production deploy approvals.
5. **Negative tests:** untrusted repos/branches/forks/workflows must be `DENY`; approved workflows can still deploy approved artifacts.
6. **Revocation:** assess lifetimes of issued temporary credentials, revoke sessions/roles where provider supports, and document revocation limits.
7. **Evidence:** before/after trust policies, CI claim fixtures, role assumption logs, actual `DENY`/`ALLOW` decisions, builds/digests, and owner sign-offs.
8. **Continuous assurance:** trigger reassessment on repo/branch policy, issuer semantics, workflow, or role-scope shifts; alert on anomalous role assumptions.

### Claim after remediation

> "Within cloud accounts and CI providers in scope for release R, OIDC tokens from repositories/refs/environments outside the trust policy are denied from assuming the production role; artifact gates reject unapproved digests. Negative tests and logs are recorded with policy versions. Third-party deploy and DR paths are outside this conclusion."

**Lesson:** replacing static keys with OIDC reduces long-lived secret exposure, yet **overly broad trust policies** still let attackers impersonate legitimate workloads under an issuer.

## 33. Incident response: when a workload or issuer is compromised

### Common incident types

- Tokens/certs extracted from pods, runners, or logs.
- Service accounts/IAM roles granted permissions beyond needs.
- Source/build pipelines altered or artifact registries abused.
- SPIRE issuer/trust root, Kubernetes API server, or CI OIDC issuer breached.
- Host/node compromised, rendering attestation signals untrustworthy.
- PEP/PDP policies disabled or caches holding stale post-revocation access.
- Workloads exploited and abusing legitimate identities to make unauthorized business API calls.

### Evidence-backed response workflow

| Step | Activity | Artifact |
| --- | --- | --- |
| **Detect** | Aggregate signals from IAM, CI, registry, mesh, EDR, DB, and KMS. | Alerts/traces/identity references; sensor health. |
| **Scope** | Identify affected identities, keys/tokens, workloads, trust domains, cloud accounts, and objects. | Inventory/relationship graphs, timelines. |
| **Contain** | Reduce rights, apply deny policies, isolate workloads, disable token exchange, or revoke per capability. | Change/incident records, applied configs. |
| **Preserve evidence** | Protect logs, attestations, image digests, signed provenance, and authorized snapshots. | Chain of custody, restricted evidence store. |
| **Eradicate** | Patch flaws, rebuild from trusted sources, rotate keys, reset trust policies. | Approved builds/deploys, new issuer/key references. |
| **Recover** | Restore services under control, verify identity/authz/PEPs, test business behavior. | Negative regressions, post-incident validation. |
| **Reassess** | Update threat models, assumptions, controls, exceptions, and root causes. | Findings, risk decisions, lessons learned. |

**Do not just "restart the pod" and declare the issue resolved.** If attackers retain valid cloud tokens or overly broad IAM roles, fresh workloads remain exploitable. If a root issuer is compromised, impact may span many services, demanding trust-bundle/credential migrations.

### Verify what was actually revoked

Pod-bound Kubernetes tokens have specific constraints, JWT access tokens may survive until expiry, and mTLS certs may remain accepted while roots stay trusted. Incident reports must state **observed revocation effects** per API/service, never claiming "all credentials invalidated immediately" without verification.

## 34. Owners, RACI, and exceptions

| Role | Responsibility |
| --- | --- |
| **Workload trust control owner** | Objectives, baselines, scope, control/evidence coverage, and remediation. |
| **Platform/Kubernetes owner** | SAs, namespaces, nodes, projected tokens, admission, runtime policies. |
| **Workload identity/PKI owner** | SPIFFE/SPIRE, issuers, registration, trust bundles, cert/token lifecycles. |
| **Cloud/IAM owner** | Federation, STS, roles, KMS/secrets IAM, trust policies, and reviews. |
| **Application owner** | Token validation, business authorization, queue security, and service-to-service contracts. |
| **Supply-chain/CI owner** | Protected workflows, artifact attestations, image registries, release approvals. |
| **Network/mesh owner** | mTLS, PEP coverage, routing, egress, proxy policies, and direct-path bypass tests. |
| **Security assessor/GRC** | Design/implementation/operating verification, evidence, and findings. |
| **Risk owner** | Select treatments, residual risks, and exceptions within proper authority. |
| **SOC/incident response** | Detection, containment, investigation, evidence preservation, retests. |
| **Third-party owner** | Trust agreements, provider reports, federation changes, contractual obligations. |

### Illustrative RACI

R = Responsible; A = Accountable; C = Consulted; I = Informed. Adapt this template to your organization.

| Activity | WLT control owner | Platform/IAM | App/CI teams | Assessor | Risk owner |
| --- | :---: | :---: | :---: | :---: | :---: |
| Define assurance profile and control scope | **A/R** | C | C | C | C |
| Workload identity/bootstrap/trust policies | **A** | **R** | C | C | I |
| Token validation and object authorization | **A** | C | **R** | C | I |
| CI provenance, image admission, runtime posture | **A** | R | **R** | C | I |
| Independent control testing and evidence review | C | C | C | **A/R** | I |
| Remediate findings/legacy bypasses | **A** | R | **R** | C | C |
| Residual risk/exception decisions | C | C | C | C | **A/R** |
| Monitoring/reassessment triggers and reporting | **A** | R | R | C | I |

### Governed exceptions

A legacy batch service must use a static API key because it lacks OIDC/mTLS support. If the organization permits an exception, document:

- Unmet requirement, use case, owner, and affected data/resources.
- Duration, risk, exposure, and technical/contractual justification.
- Verified compensating controls: secret vault, network isolation, least privilege, token rotation, monitoring.
- Migration plan, milestones/expiry, and approver accountability.
- Tests/monitoring, closure criteria, and compromise response procedures.

**Exceptions never convert a `FAIL` control into `PASS`.** Never use exceptions to waive mandatory regulatory/contractual obligations where prohibited.

## 35. Continuous Workload Trust Assurance

Workload trust must track **freshness and coverage of evidence**, not just policy counts.

| KPI/KRI | Meaning | Interpretation caveat |
| --- | --- | --- |
| **Identity inventory coverage** | Workloads with owner, issuer, SA/role, environment, and purpose. | Missing ephemeral jobs inflates coverage falsely. |
| **Attestation issuance coverage** | Credentials issued via approved attestation policies. | Issuance logs do not prove runtime is uncompromised. |
| **Short-lived credential coverage** | Ratio of workloads avoiding unnecessary static secrets. | Short TTL tokens remain risky if bypass paths exist. |
| **mTLS enforcement coverage** | Paths/hops with peer authentication per policy. | Misses batch/direct paths if measuring mesh traffic only. |
| **Authz negative-test coverage** | Services/resources tested for cross-tenant/action denial. | Test counts do not equal risk-based coverage. |
| **Least-privilege violations** | IAM/RBAC wildcards, unused high privileges, and stale roles. | Config-only analysis misses effective permissions. |
| **Artifact provenance coverage** | Runtime images with checked digests/provenance/admission. | Signatures do not replace runtime posture. |
| **Policy drift/freshness** | Delta between approved policy and effective runtime state. | "All green" dashboards when telemetry is offline are misleading. |
| **Revocation effectiveness** | From revocation to real denial across APIs and cloud resources. | Average TTLs hide unusually long-lived tokens. |
| **Issuer/key rotation errors** | Failed renewals, stale bundles, unexpected trusts. | Never fail open when rotation breaks. |
| **Sensitive data egress anomalies** | Unexpected read/export and destination patterns. | Privacy review needed to prevent PII-bloated logs. |
| **Finding closure quality** | Remediations backed by retests/operating evidence. | Closed tickets do not mean permissions were revoked. |
| **Exception aging** | Overdue static credentials/legacy paths. | Acceptance does not automatically lower risk. |

### Mandatory reassessment triggers

1. Changes to issuers, trust domains, root bundles, workload ID naming, or attestation selectors.
2. Kubernetes/cloud/CI provider upgrades, API server OIDC issuer/JWKS config changes.
3. New service accounts, IAM roles, cross-account trusts, or developer permissions.
4. Changes to protected branches/workflows, build signers, artifact registries, or admission policies.
5. Mesh sidecar/network architecture changes, new routes/direct ports/egress destinations.
6. Changes to business actions/resources/tenant scopes, queue producers, job schedulers, or data classes.
7. Key/cert/token leaks, anomalous role assumptions, workload compromises, or issuer incidents.
8. Expired provider control reports, vendor federation changes, overdue exceptions.
9. Telemetry, detection sensor, integrity/log shipping, or posture verification losses.

**Impact-based reassessment**: not every deploy needs a full audit, yet affected claims and controls must hold regression evidence bound to new builds/policies.

## 36. Common misconceptions

| Misconception | Why is it wrong? | How to fix |
| --- | --- | --- |
| "Inside a private network, workloads are trusted." | Lateral movement, malicious insiders/compromised pods still happen. | Identity + PEP + explicit authorization. |
| "mTLS proves code is benign." | mTLS proves only peer keys/identities within a trust chain. | Separate provenance, admission, and runtime posture. |
| "Valid JWT means access to all APIs." | Audience, scope, resource, tenant, and policy still need checks. | Token validation and object-level authz. |
| "Service name/header is identity." | Clients can spoof names. | Trusted issuers/attestation/cryptographic auth. |
| "SPIFFE ID always equals production role." | ID is identity; permissions come from policy. | Least privilege and scope-bound policies. |
| "Labels and namespaces suffice for attestation." | Anyone creating/editing labels/pods can spoof signals. | Attestor provenance, RBAC, and selector risk reviews. |
| "Disabling SA automount prevents workloads from having identity." | Separate identity mechanisms exist; projected tokens mount deliberately. | Design per token/issuer needs and providers. |
| "Signed image guarantees safe runtime." | Runtime can be exploited; signers may be unapproved. | Trusted provenance, admission, runtime monitoring. |
| "CI OIDC replacing static keys is automatically safe." | Wildcard trust policies still permit privilege escalation. | Constrain repo/ref/env claims and prod IAM scope. |
| "Short-lived token equals instant revocation." | Tokens remain valid until expiry; caches lag. | Measure revocation latency and compensating controls. |
| "Issuer failure -> allow temporarily for uptime." | Creates fail-open for sensitive actions. | Approved failure policies and disaster recovery. |
| "All pods in the same mesh may call each other." | Mesh trust is not service/resource policy. | Mesh AuthorizationPolicy and application PDP/PEP. |
| "Internal queue means payloads are trustworthy." | Untrusted producers/confused deputies and replays still occur. | Broker ACLs, signed context, action authz, idempotency. |
| "No alerts means no exploits." | Sensor coverage/health may be lost. | Synthetic tests, telemetry liveness, and audits. |
| "No vendor docs means PASS." | Missing evidence is `NOT VERIFIED`. | Shared responsibility/evidence requests. |
| "Signed exception means policy passes." | Does not replace implementation or remaining risk. | Keep gaps, deadlines, and retests tracked. |

## 37. Exercises and solution hints

### A. Mesh mTLS yet grade leaks between two tenants

`recommendation-worker` holds a valid cert, connects to `grade-api` via mTLS, and uses tenant B's ID to read grades.

**Question:** Which control is missing?

**Hint:** Authentication/transport may work, yet **action/object/tenant authorization** failed; inspect `WLT-09`, `TC-WLT-06/07/27`, business sources/roles, and negative DB side effects.

### B. Attacker spawns pod with matching labels

An attestor issues SPIFFE IDs via selector `app=grade-worker`; developers can create pods with that label in the production namespace.

**Question:** Which evidence should be reviewed?

**Hint:** Who can create/edit pods, SAs, labels, and registration entries? Are bindings to pod UID, node/orchestrator identity, namespace authority, and admission policies adequate? Run `TC-WLT-02/03`.

### C. CI trust policy trusts every repository in organization

The production role checks only issuer and organization; a demo repo also assumes the role.

**Question:** How to mitigate?

**Hint:** Restrict subject/repo/ref/protected environment, approvals, artifact digests/provenance, STS audiences, and IAM resource scopes; run negative tests with untrusted repositories.

### D. Pod deleted yet old token still calls API

After a job finishes, a JWT with 30 minutes left remains accepted by the API.

**Question:** What does this prove?

**Hint:** Revocation is not instantaneous. Define TTL, audience, risk tolerance, verifier cache/token revocation models, measure practice, and narrow permissions/scope; never claim job termination immediately invalidates credentials.

### E. Signed image yet runtime spawns malicious process

Image digest and provenance pass, yet a vulnerability is exploited to spawn a process reading KMS.

**Question:** Why didn't signing stop it?

**Hint:** Artifact provenance differs from runtime integrity. Apply posture, least privilege, KMS context limits, anomaly detection, incident/rotation, and blast-radius assessments.

### F. Queue worker receives forged event

A low-privileged producer sends a `grade.write` message with an arbitrary target ID, and the privileged worker executes it.

**Question:** Where should this be blocked?

**Hint:** Producer ACLs, identity-authenticated message provenance, API/broker policies, action/object/tenant authorization at the consumer, idempotency/replay controls, and auditing.

### G. KMS outage, app falls back to static secret

During an outage, a service uses a pre-baked key inside the image to continue decrypting.

**Question:** Is this architecture acceptable?

**Hint:** Evaluate threats/risks regarding secret extraction, key separation, fail-open, approved DR, and encrypted data classes; never fall back to hard-coded keys unilaterally. Test outages, evidence, and incident decisions.

### H. Only an "mTLS: STRICT" screenshot

An assessor receives a mesh policy screenshot lacking runtime traffic tests or bypass service lists.

**Question:** What is the appropriate status?

**Hint:** Design/config may be observed, yet operating effectiveness across full scope is `NOT VERIFIED` without route/endpoint coverage, PEP bypass checks, and negative handshake tests.

## 38. Final checklist and references

Before declaring workload trust meets Zero Trust Assurance, check:

1. **Scope:** Are workloads, environments, clusters, cloud accounts, API/queue/batch paths, and exclusions defined?
2. **Inventory:** Are identity IDs, service accounts, IAM roles, owners, purposes, and short-lived jobs reconciled with runtime?
3. **Threat model:** Attacker capabilities, issuer compromise, credential theft, lateral movement, and blast radius?
4. **Attestation:** Are signals granting identities verified for provenance/authority/selectors and anti-spoofing?
5. **SPIFFE/issuer:** Are trust domains, bundles/JWKS, SPIFFE IDs/subjects, federation, and key rotations clear?
6. **Credentials:** Do token/cert TTLs, audiences, key custody, renewals, and revocation limits align with risk?
7. **Kubernetes:** Are service accounts, token automount/projection, RBAC, namespaces, and node assumptions checked?
8. **Cloud/CI:** Do STS federation, protected repo/ref/environment claims, IAM roles, and build approvals have negative tests?
9. **mTLS:** Peer verification, plaintext downgrades, direct paths/sidecar bypasses, and all hops?
10. **PDP/PEP:** Decision points, trusted attributes, enforcement coverage, and fail behaviors checked?
11. **Business authorization:** Right action, tenant, class/object, state, purpose, and approvals?
12. **Supply chain:** Trusted sources/builds, artifact digests/signatures, admission, and running image mappings?
13. **Runtime posture:** Container privileges, node trust, drift, vulnerability/EDR sensor coverage?
14. **Secrets/KMS:** No hard-coded secrets, key IAM scopes, encryption contexts, auditing, and incident rotation?
15. **Network/data:** Egress allowlists and data access/exports restricted per purpose?
16. **Async paths:** Queue producers, workers, batch/cron, serverless, and message replays cannot bypass?
17. **Lifecycle:** Rollouts/scaling/termination/root rotations/role changes trigger reassessment; actual revocation tested?
18. **Third parties:** Federation contracts, provider scopes, customer controls, and evidence/expiry clear?
19. **Tests/evidence:** Positive/negative/failure/drift cases bound to build, trust/policy version, time, and limitations?
20. **Findings:** `PASS`/`FAIL`/`NOT VERIFIED`/`EXCEPTION` clear, with owners/remediation/retests and risk decisions?
21. **Continuous assurance:** Inventory drift, trust bundle/role shifts, log health, incident triggers, and exception reviews?

**Remember:** Workload trust is not a certificate, service account, or security product. It is a **provable continuous chain**: *workload origin -> attestation -> identity/credential issuance -> peer authentication -> object-level authorization -> enforcement -> monitoring and revocation*. A Zero Trust Assurance program has value only when each link has clear requirements, owners, tests, evidence, and conclusion boundaries, actively re-verifying whenever workloads or risks evolve.

### Guiding references

- **NIST SP 800-207 – Zero Trust Architecture:** Zero Trust principles, policy engine, administrator, enforcement, and decisions.
- **NIST SP 800-207A – A Zero Trust Architecture Model for Access Control in Cloud-Native Applications in Multi-Cloud Environments:** cloud-native models, identity/policy access; cross-reference active official editions.
- **SPIFFE Specifications:** SPIFFE IDs, X.509-SVID, JWT-SVID, Workload API, trust domains, and federation.
- **SPIRE Documentation:** node/workload attestation, registration, credential issuance, identity lifecycles, and operational caveats.
- **Kubernetes Documentation:** ServiceAccounts, TokenRequest API, projected service account tokens, RBAC, admission, and Pod Security Standards.
- **OAuth 2.0 / OpenID Connect and RFC 8725 (JWT Best Current Practices):** issuer/audience/token handling, cryptographic validation, algorithm confusion, and trust policies.
- **NIST SP 800-53 and SP 800-53A:** identity/access controls, assessment methods, supplier/risk, and evidence.
- **OWASP Kubernetes Security Cheat Sheet, API Security Top 10 (BOLA), Authorization Cheat Sheet:** hardening, identity, business authorization, and negative tests.
- **SLSA Framework, in-toto, Sigstore:** provenance/signing and software supply-chain integrity within implemented mechanisms.
- **CNCF/Service Mesh documentation per chosen implementation:** mTLS, authorization policies, certificate rotation, proxy coverage, and runtime behavior.
- **Cloud provider workload identity federation/IAM/STS/KMS documentation:** apply exact issuer/claim semantics and policy syntax of the provider/version; never copy pseudo-policies blindly.

YAML manifests, Java snippets, control IDs, and case studies in this lesson are **educational templates**. They **do not replace** security architecture reviews, cryptographic trust assessments, provider policies, or live infrastructure testing. Foundational knowledge is only the starting point; real assurance conclusions demand assessing **scope, configuration, versions, threat models, evidence, and operating effectiveness**.
