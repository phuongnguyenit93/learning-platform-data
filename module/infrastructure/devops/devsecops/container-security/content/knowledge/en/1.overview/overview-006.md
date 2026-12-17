# Responsibilities of Developers, Platform Teams, and Security Teams

> **Chapter:** Overview  
> **Module:** `DEVSECOPS_CONTAINER_SECURITY`

## Learning objectives

After this lesson, you will be able to:

1. Explain why container security responsibility must be shared across **build → distribution → deployment → operations → incident response**.
2. Distinguish the ownership and decision-making authority of **developers**, **platform teams (Platform/SRE/DevOps)**, and **security teams (AppSec/CloudSec/SOC)**.
3. Apply a **RACI** matrix to eliminate ownership gaps in vulnerability scanning, SBOM management, registry protection, Pod policy enforcement, and runtime monitoring.
4. Design a handoff workflow with clear evidence, accountable owners, and structured exception handling.

## 1. Why is container security a shared responsibility?

Containers package applications and required libraries into distributable images, yet **a runnable image is not automatically a secure image**. Risks can emerge at every step:

- **Source code and dependencies:** exploitable libraries, insecure application configs, secrets committed to source.
- **Dockerfile and build process:** bloated tools inside images, running as `root`, tokens leaked in layers or logs, untrusted base images.
- **Supply chain and registry:** tampered images, out-of-band tag updates, overly broad push/pull rights, missing provenance and SBOMs.
- **Kubernetes deployment:** Pods permitted to run `privileged`, mounting sensitive host paths, using unneeded service account tokens, lacking network segmentation.
- **Runtime and response:** anomalous processes, unauthorized data access, cryptomining malware, deployed images hitting newly disclosed CVEs with no owner assigned to remediate.

A control at one stage cannot substitute for a control at another. For instance, **a validly signed image can still contain vulnerabilities**; a scanned image can still run with excessive privileges; a Pod meeting `restricted` still needs identity, network, and secret controls.

This module builds a container security mindset from **image design, vulnerability scanning, SBOMs, and registries** to **Linux privileges, secrets, Pod/Kubernetes policies, runtime monitoring, and incident response**. Consequently, we must clarify who owns risk, who builds controls, and who proves controls work.

### Three assignment principles

1. **Whoever creates the change owns fixing what they control.** Developers typically fix application code, Dockerfiles, and service manifests; platform teams fix CI runners, registries, clusters, and guardrails; security teams establish standards, assess risk, and lead security incident response.
2. **Common controls must be automated into reusable platform capabilities.** A product team should not have to reinvent image signing, SBOM generation, CI identity federation, or admission rules per application.
3. **Every issue needs one final accountable owner.** Multiple teams may execute tasks, yet deciding risk acceptance, due dates, and closure criteria must be explicitly assigned.

> **Note:** Team names and org structures vary. In smaller companies, one person may wear multiple hats; responsibilities and execution evidence should still remain distinct.

## 2. Developers: building secure workloads from the source

Developers understand the application's functionality, libraries, data flows, and permission needs best. Thus, they are best positioned to **minimize the workload's own attack surface**.

### 2.1. Source code, dependencies, and Dockerfiles

Developers should:

- Select base images from organization-approved sources, verify provenance, and update regularly; favor minimal, `multi-stage` builds that exclude compilers and package managers from the runtime image when unneeded.
- Pin dependencies using lockfiles or equivalent mechanisms, track releases and patches; avoid ambiguous tags like `latest` for released images.
- Run applications under a non-`root` account, avoid requiring `privileged` mode, and never add Linux capabilities just to bypass startup failures.
- Never place passwords, API keys, SSH keys, `.env` files, or registry tokens in images, build arguments, source code, or logs. When builds require secrets, use the build system's ephemeral secret mechanism and verify secrets are not persisted in layers/artifacts.
- Emit application logs sufficient for investigation without exposing tokens, sensitive data, or authentication credentials.
- Request only the filesystem, network, Kubernetes API, and secret permissions genuinely needed for the application to function.

**Illustrative Dockerfile example** for a Go application with entrypoint `./cmd/server`:

```dockerfile
# Build stage: compiler does not enter the runtime image.
FROM golang:1.25-alpine AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 go build -trimpath -o /out/server ./cmd/server

# Runtime stage: minimal image and non-root user.
FROM gcr.io/distroless/static-debian12:nonroot
COPY --from=build /out/server /server
USER 65532:65532
EXPOSE 8080
ENTRYPOINT ["/server"]
```

This is a **directional template**, not a universal default for all languages. In real pipelines, choose a supported version, **pin base images by verified digest**, test compatibility, and refresh digests when patches land. Distroless images also lack a shell for traditional debugging; operations teams must maintain controlled debugging workflows.

### 2.2. Handling vulnerability scan results and SBOMs

An **SBOM (Software Bill of Materials)** inventories software components, versions, and metadata for a build. It supports tracing the impact of newly disclosed CVEs; **an SBOM does not prove an image has no vulnerabilities**.

Developers should read and triage image/dependency scan findings for their service:

1. Confirm whether the affected component exists in the **actual released image digest**.
2. Distinguish flaws in **application code/dependencies** (usually fixed by the app team) from flaws in **platform-managed base images or build tools** (coordinate to update shared templates).
3. Assess exposure: is the component loaded/executed, is the attack path reachable, what process privileges and data are at stake?
4. Prioritize upgrading versions, swapping dependencies, or removing unneeded components; add tests ensuring patches do not break functionality.
5. Link tickets to the CVE, image digest, commit, and deployment; build a new image and re-scan to verify.

Do not mark findings as "false positive" merely because a CVE resides in a transitive library. Risk-acceptance decisions require **justification, approver, compensating controls, and an expiration date** per organizational policy.

### 2.3. Workload configuration and evidence in pull requests

Service developers should provide alongside a PR:

- Dockerfile and manifests/Helm charts meeting baselines; clear justification if needing filesystem writes, special ports, or system privileges.
- Secure secret creation and consumption paths; no broad permissions to read all Secrets or over-privileged Kubernetes accounts.
- Test results, image scans, SBOM details tied to the same digest, and tracking tickets for open findings.
- Declared service owner, runtime alert contact, and rollback procedure using verified artifacts.

**Key boundary:** Developers determine what the application *needs*; they do not arbitrarily bypass cluster policies to satisfy those needs.

## 3. Platform teams: providing secure-by-default deployment paths

Platform teams operate shared infrastructure: source-to-image pipelines, runners, artifact registries, deployment systems, clusters, nodes, and observability. Their role is turning security rules into **convenient, repeatable, and verifiable golden paths** for product teams.

### 3.1. CI/CD and build pipeline identity

Platform teams should:

- Provide pipeline templates to build, test, scan dependencies/images, emit SBOMs and build `provenance`, and sign artifacts prior to release.
- Isolate runners, restrict network access and write permissions; patch runners/build tools; govern CI plugins/actions.
- Use workload identities and short-lived credentials (such as OIDC where supported), reducing long-lived secrets in CI variables; strictly authorize which jobs may push to release registries.
- Bind release artifacts to commit, build job, and **digest**, preventing verifying one image while deploying another under the same tag.
- Manage signing keys or signing identities, rotation, revocation, and compromise recovery plans.

Merely **having a signature** is only step one. Verification workflows must check the exact image digest and **the expected trusted publisher identity**; certificates or signatures from unknown sources do not automatically qualify for production.

### 3.2. Registry and artifact lifecycle

Platform teams own registry configuration:

| Control | Practical objective |
|---|---|
| Push/pull permissions scoped by repository, environment, and identity | Reduces unauthorized image replacement or artifact reads |
| Short-lived tokens, credential rotation, robot/service account governance | Limits damage if credentials are exposed |
| Immutable tags where supported and digest-based deployment | Reduces risk of content swapping after scan/signing |
| Scan on push and re-scan against fresh CVE feeds | Detects risks emerging after the build date |
| Store images, SBOMs, signatures/attestations, and audit logs for required retention | Supports traceability, reconciliation, and recovery |
| Artifact deletion, backup, and recovery policies | Prevents garbage collection from deleting needed rollback artifacts |

Developers remain responsible for fixing application components when the registry flags CVEs. **A secure registry does not replace a secure image.**

### 3.3. Kubernetes, Linux privileges, and networking

Platform teams establish the **container execution baseline** and block non-compliant specs:

- Manage versions, patches, and security configurations of nodes, container runtimes, kubelet, and control plane according to the infrastructure's responsibility model.
- Restrict privileges by default via Pod Security Admission (PSA), security contexts, seccomp, and AppArmor/SELinux where supported; gate workloads requesting host namespaces, `hostPath`, or special privileges.
- Maintain least-privilege RBAC, separate namespaces and service accounts; avoid auto-mounting service account tokens for Pods not calling the Kubernetes API.
- Provide workload-identity-based secret delivery and authorization; enable Secret encryption at rest, protect keys, and audit access.
- Define network policies (`NetworkPolicy` or CNI equivalents), egress controls, CPU/RAM limits, observability, and audit logging.
- Deploy admission policies for requirements **beyond PSA**, such as trusted-registry allowlists, signature validation, or organization-specific rules.

PSA offers three levels—`privileged`, `baseline`, and `restricted`—and three modes—`warn`, `audit`, and `enforce`—serving different purposes. `warn` displays warnings, `audit` logs violations, and `enforce` rejects non-compliant Pods. Before enabling `enforce=restricted` on an active namespace, measure compatibility and plan workload remediation/migration.

**Key boundary:** Platform teams ensure the cluster has guardrails, yet they cannot independently decide which database tables or business endpoints a service needs to reach. Exact permissions require coordination with the service owner.

## 4. Security teams: setting standards, assessing risk, and coordinating response

Security teams translate technical risks into enforceable, monitorable rules while ensuring consistency across build, registry, Kubernetes, and runtime controls.

### 4.1. Policies and threat modeling

Security teams are responsible for:

- Identifying threats across build runners, registries, images, container privileges, secrets, the Kubernetes API, networks, and nodes; prioritizing by data and service criticality.
- Publishing versioned baselines: trusted image sources, signing/verification criteria, SBOM mandates, and standards for privileges, secrets, and logging.
- Defining gate criteria based on **risk context**—such as exploitability, exposure, patch availability, and asset criticality—rather than relying purely on CVSS scores.
- Specifying which violations block deployment versus which may receive temporary exceptions; codifying policies into tests/policy-as-code alongside platform teams.
- Evaluating coverage, policy drift, alert quality, and remediation effectiveness; periodically reviewing exceptions.

Standards must explain **why a control exists, how app teams comply, and how to request exceptions**. A rule lacking remediation guidance and clear ownership often drives teams to bypass controls to meet deadlines.

### 4.2. Scanning, runtime monitoring, and investigation

- Security defines quality/coverage expectations for vulnerability scanning, SCA, secret scanning, image signing, and runtime detection; platform integrates tools; application teams remediate service-specific findings.
- SOC or incident response teams author detection rules for anomalous activity: unexpected shells, unknown processes, sensitive file access, unusual egress connections, privilege abuse, and runtime tampering.
- Maintain tiered playbooks defining Pod/node isolation triggers, evidence to preserve, and escalation channels. Every isolation step must weigh service disruption against evidence loss.
- Lead investigations and reporting on suspected compromises; partner with developers to analyze app behavior and with platform teams to inspect nodes, clusters, logs, and credentials.

**Key boundary:** Security sets standards and evaluates compliance; they should not become the sole team fixing every Dockerfile, bumping every dependency, or operating every cluster.

## 5. RACI matrix: who executes, who is accountable?

RACI assigns accountability per activity:

- **R — Responsible:** directly performs the work; multiple R roles are possible.
- **A — Accountable:** holds final decision/outcome accountability; each row should have one A.
- **C — Consulted:** provides input before decisions are finalized.
- **I — Informed:** kept updated on status/outcomes.

The reference matrix below assumes the app team is the **service owner**, platform is the **tooling/infra owner**, and security is the **security-standards owner**. Organizations may adjust assignments, provided approvers and SLAs are explicitly published.

| Activity / control | Developers | Platform | Security | Output evidence |
|---|:---:|:---:|:---:|---|
| Design Dockerfile, update dependencies, build minimal images | **A/R** | C | C | PR, Dockerfile, tests |
| Choose app permissions and declare security context/manifest | **A/R** | C | C | Reviewed manifest/Helm chart |
| Design, patch, and isolate CI runners/templates | C | **A/R** | C | Pipeline templates, runner configs |
| Integrate image scans, emit SBOM/provenance, sign artifacts | C | **A/R** | C | Job logs, SBOM, attestations, signatures |
| Triage and fix CVEs in application code/libraries | **A/R** | C | C | Tickets, patch PRs, re-scan results |
| Govern registry, push/pull permissions, and image lifecycle | I | **A/R** | C | IAM, registry audits, retention |
| Publish standards for CVEs, secrets, signing, and privileges | C | C | **A/R** | Versioned policies |
| Operate admission policies, RBAC, nodes, and network segmentation | C | **A/R** | C | Policies, audits, block tests |
| Maintain runtime telemetry/log pipelines and detection infra | I | **A/R** | C | Log pipelines, health checks, retention |
| Author detection rules and triage security alerts | C | R | **A** | Rules, runbooks, incidents/tickets |
| Coordinate container security incident response | R | R | **A** | Incident logs, timeline, postmortem |

**Clarifying a common mix-up:** A CI tool flags a critical CVE in an application dependency. Platform is accountable for the scanner running properly and enforcing blocks per policy; security establishes priority and advises on exploitability; **the application team is accountable for fixing it**, since only they have the context to pick replacement versions and run tests.

A RACI matrix does not automatically grant business-risk acceptance authority. For exception requests, the **service/risk owner** owns accountability while **security** assesses/approves per delegated authority; platform enforces expiration dates and conditions. If those roles sit in other departments, add them to the official RACI.

## 6. Collaboration workflow from commit to production

```mermaid
flowchart LR
  A["Developers: code, Dockerfile, manifest"] --> B["Platform CI: build, test, scan"]
  B --> C["SBOM + provenance + image signing"]
  C --> D["Registry: store by digest, authz"]
  D --> E["Admission: verify signatures, policy, Pod rights"]
  E --> F["Runtime: logs, telemetry, detection"]
  F --> G["Triage CVEs/incidents, fix and rebuild"]
  G --> A
  S["Security: baselines, risk thresholds, exceptions, runbooks"] -.-> B
  S -.-> E
  S -.-> F
```

To avoid "everyone assumed someone else did it," every gate needs **inputs, outputs, an owner, and failure criteria**:

| Stage | Primary owner | Observable completion criteria |
|---|---|---|
| Pre-merge | Developers | Code/Dockerfile/manifest reviewed; secret scan, tests, and dependency scan complete; privilege requests justified |
| Build and release | Platform | Traceable build origin; resolved image digest; scanned and SBOM generated; signed by authorized identity; evidence stored with artifact |
| Artifact storage | Platform | Registry enforces sensible access control; image referenced by digest; auditing and retention policies active |
| Run authorization | Platform implementing Security-defined policies | Admission validates image/policy/namespace; failed deploys report clear errors for app teams to fix |
| Operations | Platform collects, Security monitors, Developers own service | Logs/audits/telemetry available, on-call receives alerts, mapping exists from image digest → workload → owner |
| New CVE or incident | Service owner coordinating with Platform and Security | Ticket/incident logged with priority, decision-maker, deadline, patch or time-bound exception |

A minimum **release manifest** should answer: "which commit built the running digest?", "where are that digest's SBOM and scan results?", "who signed/approved it?", "which namespace/node runs the service?", and "who handles alerts if they fire?"

### Vulnerability gates should not check only once

A practical control chain includes:

1. **Pre-merge:** catch weak dependencies and committed secrets.
2. **Post-build:** scan the final image, link results to the digest, and generate an SBOM.
3. **At registry push:** evaluate signatures, provenance, access rights, and release policies.
4. **Pre-deployment:** reconcile digest, signature/identity, and runtime constraints.
5. **Post-deployment:** re-scan against new CVE disclosures, identify affected workloads via SBOMs and inventories, and monitor runtime behavior continuously.

For instance, an image passing checks yesterday can be impacted by a CVE published today. Workflows must route tickets to the **exact application owner**, not dump summary reports into a shared inbox.

## 7. Practical example: standardizing a Kubernetes Deployment

Suppose `inventory-api` only serves HTTP on port 8080, does not call the Kubernetes API, and does not write to the root filesystem. Developers can place these constraints in the manifest:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: inventory-api
spec:
  replicas: 2
  selector:
    matchLabels:
      app: inventory-api
  template:
    metadata:
      labels:
        app: inventory-api
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 65532
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: api
          # Replace placeholder with the actual SHA-256 digest of the released image.
          image: registry.example.com/apps/inventory-api@sha256:REPLACE_WITH_DIGEST
          ports:
            - containerPort: 8080
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              cpu: 500m
              memory: 256Mi
```

**Meaning and limits of the example:**

- `runAsNonRoot` and `runAsUser` require the process to run under an unprivileged UID; the application itself must support this.
- `allowPrivilegeEscalation: false` and dropping all Linux capabilities reduce escalation paths; if a real capability is needed, the app team must state why and pass review.
- `seccompProfile: RuntimeDefault` applies the container runtime's default syscall profile; the exact profile depends on runtime/node.
- `readOnlyRootFilesystem` restricts writes to the image filesystem. If the app needs to write temp caches, design a dedicated narrow-scoped volume rather than disabling the entire policy.
- `automountServiceAccountToken: false` fits apps not calling the Kubernetes API; apps with legitimate needs must use least-privilege service accounts and RBAC.
- `requests`/`limits` support resource isolation but do not confer DoS immunity; tune values against realistic load.
- This manifest **does not implement NetworkPolicy, secret delivery, image signature verification, or runtime detection**. Add those controls at their respective layers.

For platform teams, a phased PSA rollout for namespace `team-a` looks like:

```bash
# Observation phase: warn and audit Pods failing restricted.
kubectl label --overwrite namespace team-a pod-security.kubernetes.io/warn=restricted pod-security.kubernetes.io/audit=restricted

# Assess impact before enabling enforcement mode.
kubectl label --dry-run=server --overwrite namespace team-a pod-security.kubernetes.io/enforce=restricted

# Apply only after workloads/exceptions are addressed.
kubectl label --overwrite namespace team-a pod-security.kubernetes.io/enforce=restricted
```

This illustrates a cluster with **Pod Security Admission** and an existing namespace. Consider **pinning the Pod Security Standards version compatible with your cluster's Kubernetes version** in production; defaulting to `latest` can shift enforcement behavior after upgrades. PSA does not verify image signatures, replace NetworkPolicy, or replace custom registry rules.

**Role split when `enforce` rejects a Pod:**

1. **Developers:** read the violation message, update the chart/manifest or app to run with fewer privileges, and test in staging.
2. **Platform:** identify the blocking rule/version, surface clear diagnostics, confirm no admission bug, and advise cluster-compatible solutions.
3. **Security:** review privilege requests if truly unavoidable and decide whether they qualify under policy/exception criteria.

## 8. Handling three common scenarios

### Scenario A — Critical CVE in a running image

The registry re-scans and flags a new CVE in a library packaged inside a `payment-api` image.

| Step | Action | Lead team |
|---|---|---|
| Scope impact | Use digest/SBOM to look up running services, namespaces, and versions; correlate CVE details | Platform supplies inventory; Security sets severity |
| Triage | Check exploit paths, processed data, exposure, and existing mitigations | Security alongside Developers |
| Remediate | Upgrade dependency/base image, fix code if needed, test, and rebuild | Developers; Platform assists with shared base images |
| Verify | Re-scan new digest, generate new SBOM, sign, and release through pipeline | Platform enforces gate; Developers confirm app health |
| Close loop | Verify production no longer runs affected digests or record approved exception | Service owner and Security |

There is no single universal patching SLA across all organizations. Deadlines and blocking behavior must reflect internal policy, impact, and real exploitability. When no patch exists yet, restrict ingress/egress, disable features, or swap components while still documenting residual risk.

### Scenario B — Pod demands `privileged` just "to make it work"

A new chart enables `privileged: true` and mounts `/var/run/docker.sock` from the host. This request dramatically increases container-escape and host-control risk and must not be treated as a routine deployment glitch.

- **Developers** verify the real requirement, drop privileged config, move build/daemon tasks onto platform-supported mechanisms, or split out a specialized workload.
- **Platform** blocks non-compliant manifests at admission, offers suitable alternatives, and isolates namespaces/nodes if a genuinely approved special task exists.
- **Security** analyzes attack scenarios, approves or denies exceptions per policy, and mandates compensating restrictions and review expirations.

Never resolve this by disabling cluster-wide admission policies to unblock one service.

### Scenario C — Registry token leaked in CI logs

A job prints a token with image-push privileges into pipeline logs readable by many staff members.

1. **Platform** urgently revokes/rotates the token, audits push/pull logs, narrows permissions, and scrubs logs/artifacts holding secrets per system capabilities.
2. **Security** assesses potential token abuse, scopes impact, coordinates investigation, and handles required notifications.
3. **Developers** fix the leaking job/script, strip sensitive output, inspect produced images, and rebuild/re-release if image tampering or embedded secrets are possible.

Simply deleting the log line does not make the old token safe again; exposed credentials must be rotated and artifact trustworthiness verified.

## 9. Handoff, exceptions, and incident response mechanisms

### 9.1. What must a well-formed ticket answer?

For a CVE, policy violation, or runtime alert, a ticket should include:

| Field | Example / meaning |
|---|---|
| Asset and owner | `payment-api`, owning app team contact / on-call |
| Scope | Cluster/namespace, image digest, deployed version, detection timestamp |
| Evidence | CVE, SBOM entry, violated rule, or event/alert ID; avoid attaching secrets |
| Risk level | Exploitability, exposure scope, affected data/privileges |
| Assignee and decision-maker | Who builds the fix; who approves residual risk |
| Deadline and closure criteria | Due date; evidence of new image, policy pass, production verification |
| Exception if applicable | Narrow scope, reason, compensating controls, approver, and expiration date |

When a finding affects a shared base image, platform must notify **all services running affected digests**. When a bug stems from application code, do not route the ticket to the SOC solely because a security tool surfaced it.

### 9.2. Governable security exceptions

An exception requires at minimum: policy ID, specific workload/digest/namespace, reason for non-compliance, expected impact, compensating controls, risk owner, approver, expiration timestamp, and review cadence. Expiration must automatically trigger alerts or revert to blocking enforcement per workflow.

**Never accept permanent exceptions reading only "business required."** For example, a workload genuinely needing a custom capability must explain the related syscalls/operations, restrict nodes/namespaces, and prove no safer alternative exists.

### 9.3. Container incident response workflow

Teams should rehearse ahead of time, agreeing on operational authorities and communication channels:

1. **Detect and verify:** SOC/security receives alert, platform validates runtime/cluster logs, app team confirms expected business behavior.
2. **Scope and contain:** record timestamps, Pod, namespace, node, digest, processes, network connections, accounts, and secrets involved; prioritize preserving essential evidence.
3. **Prevent spread:** restrict networking, revoke credentials, block deployment of suspect digests, or isolate workloads/nodes per runbook and urgency.
4. **Eradicate cause:** patch CVEs/misconfigurations, inspect CI/registry and signing pipelines, rotate credentials, and build fresh images from trusted build origins.
5. **Monitored recovery:** deploy only verified artifacts into runtime; heighten monitoring and confirm data integrity and service stability.
6. **Lessons learned:** improve detection rules, policies, templates, and tests; assign action items to prevent recurrence.

Never assume deleting a Pod suffices: the scheduler can recreate the Pod from the same exploitable image, and hasty deletion can destroy investigative evidence. Incident responders must decide the sequence of evidence capture and isolation based on live conditions.

## 10. Measuring accountability by outcomes

Metrics should measure **coverage and time-to-risk-reduction**, avoiding turning security into an alert-counting contest:

| Metric | Meaning | Primary tracker |
|---|---|---|
| % of production images with traceable owner, digest, SBOM, and build origin | Ability to pinpoint impacted components | Platform, Security |
| % of production artifacts passing signature/identity verification | Supply-chain control adoption | Platform |
| Time from confirmed CVE impact to workload running patched image | Real remediation velocity | Service owner |
| Count of workloads running `privileged`/excessive rights and expired exceptions | Runtime configuration drift | Platform, Security |
| % of namespaces enforcing target observe/block policies | Guardrail coverage | Platform |
| Mean time to detect, contain, resolve incidents and true-positive alert ratio | Monitoring and investigation effectiveness | Security, SRE |

Metrics require **clear denominators**: e.g., 95 images with SBOMs out of 100 digests *actively running in production*, rather than out of all images built that month. Never lower alert counts by disabling scanners or weakening policy levels.

### Suggested Definition of Done

**For developers:** images and dependencies have update paths; no secrets packaged; app runs with least privilege; manifests and scan results reviewed; service owner clearly assigned.

**For platform:** CI/CD templates and image signing/verification exist; registries, runners, and clusters are governed; policies surface actionable errors; digest → workload → owner mapping exists; logs/audits/telemetry are queryable.

**For security:** baselines and decision thresholds published; triage workflow defined; exceptions time-bound; runbooks and response contacts rehearsed; periodic effectiveness reviews conducted.

## 11. Self-check case exercise

**Context:** A development team wants to release a new version of `orders-api`. The pipeline reports a CVE in an app library; the image is signed, yet the chart requests mounting the host socket; the registry uses a long-lived push token. Meanwhile, a runtime alert shows an older Pod connecting to an unfamiliar domain.

Build a table mapping **issue → Responsible (R) → Accountable (A) → evidence to collect → condition to proceed**. Compare with the guidance:

| Issue | Sensible role split and handling |
|---|---|
| CVE in app library | Dev patches and tests; Security advises on risk; Platform scans/records new digest |
| Host socket mount | Dev removes requirement or redesigns; Platform blocks at admission; Security reviews exceptional cases |
| Long-lived registry token | Platform migrates to short-lived credentials and narrows permissions; Security checks risk/controls |
| Anomalous runtime egress | Security coordinates triage; Platform supplies logs, network controls, and isolation; Dev verifies app behavior |

**Reflection questions:** Why shouldn't fixing all CVEs be handed entirely to the security team? Why can't Pod admission rely solely on image signatures? If an expired exception is still active, which team detects it and which team decides whether to extend risk acceptance?

## References

- [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/): levels and `enforce`/`audit`/`warn` modes.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): requirements for `baseline` and `restricted`.
- [Kubernetes — Good practices for Secrets](https://kubernetes.io/docs/concepts/security/secrets-good-practices/): encryption at rest and Secret authorization.
- [Sigstore — Verifying Signatures](https://docs.sigstore.dev/cosign/verifying/verify/): verifying artifact/image signatures and identities.
- [SLSA — Supply-chain Levels for Software Artifacts](https://slsa.dev/): build provenance concepts and software supply-chain assurance.

**Core message:** Developers are accountable for making *their workloads* secure; platform teams build controlled *distribution and runtime infrastructure*; security teams define *acceptable risk levels* and coordinate when controls fail. Only when every stage has a clear owner, evidence trail, and remediation path does container security become an operational reality.
