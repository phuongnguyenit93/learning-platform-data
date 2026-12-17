# Limitations of Scanners and Default Configurations

> **Learning context:** Within **DEVSECOPS_CONTAINER_SECURITY**, container security must be evaluated across the entire lifecycle: *build → image distribution → deployment → operations → incident response*. This lesson focuses on two common sources of a false sense of security: **"zero findings" scan results** and **default settings mistakenly assumed to be safe**.

An image that passes vulnerability scanning can still run with excessive privileges, receive an unneeded Kubernetes token, or write sensitive data to logs. Conversely, an image flagged with a critical CVE does not automatically mean that flaw is exploitable in the running application. Scanners supply **bounded evidence**; sound security decisions also require deployment context, policy, and empirical verification.

## 1. Learning outcomes

After this lesson, you will be able to:

1. Distinguish source/Dockerfile scanning, image and SBOM scanning, Kubernetes/IaC configuration scanning, registry checks, and runtime monitoring; explain each approach's blind spots.
2. Recognize risks arising from defaults around users, Linux capabilities, seccomp, privilege escalation, filesystems, service accounts, networking, and admission policies.
3. Interpret CVE results in **real usage context** rather than merely counting HIGH/CRITICAL totals; verify false positives, false negatives, and backported patches.
4. Design a verifiable control chain: identify the exact scan target, reconcile against live runtime config, set policy gates, manage exceptions, and re-scan over time.

## 2. What do scanners actually see?

No single `scan` command fully answers "is this workload secure?" Each tool category inspects one data layer and usually runs at a single point in time.

| Inspection layer | Example targets / tools | Typical findings | What **cannot** be inferred from that result alone |
|---|---|---|---|
| Source, Dockerfile, and dependencies | SAST, Hadolint, secret scanners, SCA tools | Risky code patterns, outdated base images, unsafe build steps, secrets in repo, libraries with CVEs | What the final image actually contains, whether Pod config is safe, whether flawed code paths are executed |
| Image and SBOM | Trivy, Grype, Syft | Recognizable OS/language packages, disclosed CVEs, certain secrets or image misconfigurations | Undisclosed bugs without CVEs, unrecognized malware, Pod privileges, permitted network flows, runtime behavior |
| Kubernetes manifests and IaC | Trivy config, Checkov, Kubescape, kube-linter | `privileged: true`, missing `runAsNonRoot`, missing resource limits, broad privileges, certain NetworkPolicy issues | Effective values after Helm/Kustomize/admission mutation, effective RBAC, accurate node enforcement |
| Registry and supply chain | Registry policies, signature/attestation verification, provenance checks | Whether an image is signed/verified, tag immutability, push/pull rights, origin evidence | That signed software is bug-free; a valid signature does not replace content or signer evaluation |
| Runtime and infrastructure | Audit logs, eBPF/Falco, EDR/CNAPP, kernel policies, Kubernetes telemetry | Anomalous processes, file/network actions, indicators of privilege escalation and unauthorized access | Unobserved activity, guaranteed harmlessness of every process, permanent validity of a past snapshot |

**Report-reading rule:** Every result must record at least **the scanned target, tool and database versions, timestamp, architecture/OS, scanner scope, and check configuration**. A "0 findings" report lacking those details is insufficient for release decisions.

### An example of flawed reasoning

Suppose a pipeline scans `registry.example.org/team/api:1.4` and gets "0 CRITICAL." At deploy time, the Pod declares `privileged: true` and mounts the host's runtime socket. The library scan report says nothing about those privileges. Relying solely on the green pipeline uses **image-layer** evidence to draw conclusions about the **runtime layer**.

The reverse also calls for care: a HIGH alert on an OS package must be checked against the distribution, vendor patches, whether the app invokes the affected code path, and exposure. Not immediately seeing an exploit path does not justify dismissing an alert; it calls for **investigation and documentation** rather than guesswork.

## 3. Six critical limitations of image and vulnerability scanning

### 3.1. Only components with recognizable traces are detected

Tools typically identify packages via package databases, lockfiles, metadata, manifests, and filesystem markers. This leaves gaps when:

- Applications bundle **vendored** libraries, statically compiled binaries, self-contained executables, or files copied without metadata.
- Dependencies are fetched at runtime, stored on mounted volumes, or provided externally.
- Minimal/`distroless` or `scratch` images lack package managers; missing metadata does not mean vulnerable components are absent.
- Polyglot apps, JavaScript bundles, plugins, or transitive dependencies are imperfectly supported by the chosen scanner.

An **SBOM (Software Bill of Materials)** is an inventory of observable components, not a certificate that every executable byte is identified. Generate SBOMs from the **built artifact** and cross-check against dependency lockfiles and build logs when needed. Store SBOMs bound to the **image digest**, since tags can be repointed.

### 3.2. CVE databases always carry lag and blind spots

Scanners match components against advisory feeds known at execution time. Undisclosed bugs, unsynced advisory updates, or uncovered ecosystems produce **false negatives**. Conversely, imprecise name/version matching creates **false positives**.

Many Linux distributions **backport security fixes** into package versions whose upstream version string still looks old. Comparing raw upstream version numbers leads reviewers to falsely think a CVE remains unpatched. Prioritize checking **distribution vendor advisories and patch statuses** rather than judging from bare version strings.

With offline databases, accuracy also depends on database sync freshness. A scan that passed last week may uncover new CVEs today even though the image digest never changed.

### 3.3. Severity differs from real-world environment risk

CVSS scores describe **intrinsic vulnerability severity**; they do not directly measure exploitation probability in your system. When triaging priorities, answer:

- Does the vulnerable component actually reside in the **deployed image** and an active execution path?
- Does the workload accept untrusted inputs, face the Internet, or allow access from low-trust networks?
- Is there evidence of **active exploitation in the wild** (e.g., CISA KEV), predictive scoring (e.g., EPSS), or reliable public exploits?
- If exploited, how severely are secrets, data, workload identity, and cluster privileges impacted?
- Are patched versions, temporary mitigations, and verification checks available?

**Reachability analysis** can help deprioritize alerts in uncalled code, yet static analysis may miss reflection, dynamic loading, and plugin call flows. "Unable to prove reachable" does not mean "guaranteed unreachable."

### 3.4. Pre-deploy scanning cannot see how the Pod will actually run

An image is only one piece of a workload. Kubernetes can grant extra Linux capabilities, mount `hostPath`, attach service account tokens, mount secret volumes, grant API access, and expose ports invisible to an image scanner. Admission controllers or operators may also **mutate or augment** Pods after manifests are committed.

Thus distinguish three artifacts: **manifest in Git**, **rendered/admitted manifest**, and **live running object**. Their effective configurations can differ.

### 3.5. Secret scanners cannot guarantee zero secret leaks

Secret scanners typically rely on regex patterns and entropy heuristics. They can raise false alarms on dummy test tokens while missing encrypted, split, runtime-generated, or externally injected secrets. A negative scan never substitutes for:

- Keeping secrets out of Dockerfile `ARG`/`ENV`, layers, build logs, and image history.
- Delivering secrets properly with bounded read permissions, lifetimes, and TTLs.
- Auditing logs, temp files, environment variables, crash dumps, and workload identity permissions.
- Revoking/rotating exposed secrets; merely deleting strings from the latest commit is insufficient.

### 3.6. A single scan cannot evaluate behavior or drift

A scanner captures a point-in-time artifact snapshot. It cannot prove a process won't mine cryptocurrency, call unauthorized domains, load malicious plugins, or undergo post-deploy reconfiguration. Runtime detection has blind spots too: telemetry feeds can drop events, lack coverage, or lack suitable detection rules.

Therefore, **re-scan** upon new advisories, base image/dependency updates, and periodically for deployed digests, while collecting runtime telemetry and maintaining an alert response process.

## 4. Default configurations: a starting point, not a security policy

"Defaults" emerge from multiple layers: Dockerfile/base image, Docker/container runtime, kubelet, cluster configuration, namespace policies, admission, and charts/operators. Values vary across versions and platforms. The table below outlines **risks when security requirements are left implicit**, without claiming all systems share identical defaults.

| Setting | When omitted or defaults are blindly trusted | Expressing explicit security intent |
|---|---|---|
| `USER` in image | If base image omits `USER`, processes often run as UID 0 inside the container. UID 0 does not automatically equal host root, yet amplifies impact alongside weak configs. | Set an unprivileged UID/GID; verify file permissions, ports, and writable paths. |
| `allowPrivilegeEscalation` | Unless set to `false`, privilege escalation cannot be assumed blocked; certain privileged modes force it effectively `true`. | Set `allowPrivilegeEscalation: false` per container while checking privileged/capabilities and kernel. |
| `privileged` and Linux capabilities | `privileged` usually defaults `false`, yet processes may still receive a default capability set; not every capability is needed by the app. | Keep `privileged: false`, `capabilities.drop: ["ALL"]`, re-adding only proven-necessary capabilities. |
| `seccompProfile` | If omitted on a Pod, behavior depends on runtime and kubelet's `SeccompDefault` setting; `RuntimeDefault` cannot be assumed guaranteed. | Explicitly set `seccompProfile.type: RuntimeDefault` (or managed localhost profile); confirm node support. |
| `readOnlyRootFilesystem` | Root filesystem is typically writable unless set `true`; compromised code can modify files there. | Set `readOnlyRootFilesystem: true`; supply targeted writable mounts only where genuinely needed. |
| `runAsNonRoot` | When omitted, Kubernetes enforces no non-zero UID requirement from this field alone. | Set `runAsNonRoot: true` and matching UID/GID; verify the image actually starts. |
| Service account token | Pods may auto-mount service account tokens even when apps never call the Kubernetes API. | Set `automountServiceAccountToken: false` if unused; otherwise use least-privilege identity/RBAC. |
| NetworkPolicy | Without isolating policies, Pods can typically send/receive traffic per Kubernetes defaults; enforcement depends on the CNI. | Define ingress/egress rules matching needs and confirm CNI enforcement. |
| Pod Security Admission | Never assume namespaces automatically enforce `restricted`; actual posture depends on namespace labels and admission settings. | Configure, verify, and monitor appropriate `enforce`/`audit`/`warn` levels. |
| Image tags and registry | Tags can be repointed unless the registry blocks overwrites; "private" restricts access, not content trustworthiness. | Deploy by digest, verify provenance/signatures per policy, and restrict push rights. |

**Technical note:** Docker Engine commonly applies a **default seccomp profile** for normal container runs; that does not mean every Kubernetes Pod, runtime, or cluster automatically enforces the same profile. Assess the **exact target execution environment** rather than extrapolating from developer laptop behavior.

### 4.1. What does "running non-root" solve and leave unsolved?

Running as an unprivileged UID lowers permissions inside the container, yet does not restrict network egress, service account API permissions, added capabilities, or mounted volume data. A Pod running as UID 10001 can still cause severe damage if mounted with a token authorized to modify Secrets namespace-wide. Effective defense requires **multiple independent restriction layers**.

### 4.2. Does "read-only filesystem" mean nothing can ever be written?

No. `readOnlyRootFilesystem: true` makes the container's root filesystem immutable, yet the app can still write to permitted volumes or mounts such as an `emptyDir` at `/tmp`. Nor does it prevent network requests or memory-only malicious behavior. Design must explicitly define valid write directories, cap size/permissions, and avoid sensitive host mounts.

### 4.3. Is "seeing no dangerous flags in YAML" enough?

No. The YAML might be an unrendered Helm template, an unmerged Kustomize overlay, or a Deployment mutated by an operator at runtime. Omitted fields can also receive defaults from the API, admission, or runtime. Inspect **the actually applied manifest**, namespace policies, and created Pod, as well as node/cluster settings when relevant.

## 5. Evidence evaluation workflow across layers

~~~mermaid
flowchart LR
    A["Source + Dockerfile"] --> B["Build image"]
    B --> C["Digest + SBOM"]
    C --> D["CVE / secret scan"]
    D --> E["Registry + provenance"]
    E --> F["Render config + policies"]
    F --> G["Admission / deploy"]
    G --> H["Verify running Pod"]
    H --> I["Runtime telemetry"]
    I --> J["Triage / patch / re-scan"]
    J -. "Update" .-> A
~~~

This diagram represents an **evidence chain**, not a promise that every stage produces a separate artifact. At each checkpoint, confirm:

1. **Right artifact:** Does the scanned image match the exact digest running? For multi-arch images, was the node's actual manifest/platform checked?
2. **Right scope:** Were the required scanners (vulnerability, secret, misconfiguration...) enabled? Does the scanner support the OS/language/format in use?
3. **Fresh enough:** Are tools, policies, and advisory feeds current? When was the scan generated?
4. **Reproducible:** Retain digest, SBOM, tool versions, commands/config, and raw reports; avoid saving only bare finding counts.
5. **Runtime reconciliation:** Do the final rendered spec, Pod `securityContext`, RBAC, admission policies, node runtime, and network flows match security assumptions?
6. **Accountable ownership:** Do findings have assigned owners, remediation deadlines, risk-acceptance criteria, and re-scan triggers?

### Recording scan scope instead of just PASS/FAIL

Example minimal metadata for one scan run:

~~~yaml
artifact: registry.example.org/team/api@sha256:<digest-thuc-te>
platform: linux/amd64
scanner: trivy
scanner_version: "<phien-ban-da-chay>"
database_updated_at: "<thoi-diem-thuc-te>"
scanners_enabled: [vuln, secret]
scanned_at: "<thoi-diem-thuc-te>"
policy_version: "<ma-commit-hoac-version>"
result: "<duong-dan-bao-cao-json>"
~~~

This is an **example of trace metadata fields**, not an official required Trivy output schema. Populate timestamps, versions, and digests from real executions; never fill them in by guessing.

## 6. Lab: same workload, different scans answering different questions

Suppose a team has a simple Python HTTP app with `app.py`, `requirements.txt`, and a Kubernetes manifest ready. The example below shows how to separate evidence; prerequisites are Docker, Trivy, Syft, and Grype installed for the corresponding commands. CLI flags can change across releases, so check `--help` for your installed versions.

### Step 1 — Inspect a Dockerfile with common flaws

~~~dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY . .
RUN pip install -r requirements.txt
EXPOSE 8080
CMD ["python", "app.py"]
~~~

You cannot confirm this image **has** CVEs just by reading the Dockerfile. However, you can spot issues needing review:

- Base image references a mutable **tag**, not pinned by digest.
- No `USER` instruction; unless the base image sets a non-root user, the app runs as UID 0.
- `COPY . .` can pull sensitive files or build artifacts into the image if `.dockerignore` is too loose.
- `pip install` relies on dependency file contents; lacking version/hash locks hurts build reproducibility.
- `EXPOSE 8080` is informational metadata; it **does not** force the app to listen on that port or create network policies.

An improved sample:

~~~dockerfile
FROM python:3.12-slim

WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN groupadd --gid 10001 app \
    && useradd --uid 10001 --gid 10001 --create-home app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY --chown=10001:10001 app.py ./

USER 10001:10001
EXPOSE 8080
CMD ["python", "app.py"]
~~~

This sample addresses **some** build-stage and runtime-privilege risks. In real use, apply proper dependency locking (potentially with hashes), pick trusted base images, and **pin verified digests**. Switching tags to digests does not auto-apply patches; maintain a tracking workflow to proactively rotate digests when needed.

### Step 2 — Build and scan the image

~~~bash
docker build -t demo-api:lab .
mkdir -p reports

trivy image --scanners vuln,secret \
  --format json --output reports/image.json demo-api:lab

syft demo-api:lab -o cyclonedx-json=reports/sbom.cdx.json
grype sbom:reports/sbom.cdx.json
~~~

Two vulnerability scanners can report different finding counts due to advisory sources, package identification, and matching logic. **Do not** add their numbers into a "confirmed total vulnerability count"; reconcile by package, CVE/advisory, distro, version, and evidence.

Once pushed to a registry, scan the **exact digest to be deployed** rather than only a local tag; for multi-platform images, inspect the variant actually running on target nodes. The SBOM produced here reflects components Syft could identify in the image, not proof that every component was recognized.

### Step 3 — Scanning config does not equal verifying effective config

A Pod snippet **solely for static scanning, not for deployment**:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: scan-only
spec:
  containers:
    - name: test
      image: busybox:1.36
      command: ["sleep", "3600"]
      securityContext:
        privileged: true
~~~

Scanning this snippet with a config scanner catches `privileged: true` even when the image has few or zero CVE alerts. Save as `k8s/scan-only.yaml` and run:

~~~bash
trivy config --format json \
  --output reports/config.json k8s/scan-only.yaml
~~~

Never apply this high-privilege test file to a shared cluster. The goal is observing the difference between **checking software packages** and **checking configuration-granted privileges**.

### Step 4 — Reading a Pod with privilege-reducing policies declared

The example below is a template for discussion/customization; replace `<digest-thuc-te>` with a valid digest prior to deployment:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: demo-api
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: api
      image: registry.example.org/team/demo-api@sha256:<digest-thuc-te>
      ports:
        - containerPort: 8080
      securityContext:
        privileged: false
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
        - name: temp
          mountPath: /tmp
  volumes:
    - name: temp
      emptyDir:
        sizeLimit: 64Mi
~~~

**What this template achieves:**

- UID/GID 10001 and `runAsNonRoot` block normal execution as UID 0, assuming image and runtime compatibility.
- `allowPrivilegeEscalation: false`, `privileged: false`, and dropping all default capabilities create clearer boundaries.
- `RuntimeDefault` requests the runtime-supplied seccomp profile; it is not automatically equivalent to an audited custom syscall allowlist.
- Root filesystem is read-only, while `/tmp` is a writable `emptyDir`; if the app needs writes elsewhere, design dedicated mounts instead of dropping all restrictions.
- Disables automatic service account token mounting since the sample does not call the Kubernetes API; for apps that do, substitute a minimal identity and RBAC.
- Resource requests/limits regulate resource use; they **do not** replace privilege policies or vulnerability controls.

**What the template leaves unaddressed:** NetworkPolicy, registry access controls, image signatures/provenance, admission policies, secret management, logging, and runtime monitoring. You must also verify the app actually runs under these permissions and filesystem rules, even when every scanner reports green.

### Step 5 — Reconciling live running configuration (when using a test cluster)

After substituting a valid digest, checking permissions, and deploying to a test environment, inspect the resource persisted by the API server:

~~~bash
kubectl get pod demo-api -o yaml
kubectl describe pod demo-api
~~~

Carefully review `spec.securityContext`, `spec.containers[].securityContext`, `serviceAccountName`, image/digest details, and admission/runtime events. Note: the API object does not necessarily capture **every** kernel, CNI, or live process detail. Cross-check node/runtime configurations and telemetry where needed. If the Pod fails to start due to file permissions, fix the permission/mount design rather than flipping on `privileged`.

## 7. Auditable finding triage and handling

Never prioritize fixes solely by "HIGH/CRITICAL" labels. A practical triage workflow follows these steps:

1. **Verify identity:** Which CVE/advisory, which package, which OS/distro and version, which image/digest, and where did the scanner gather evidence?
2. **Verify patch status:** Did the distro vendor backport a fix? Is a patch available in a newer base image/dependency? Is there a credible "not affected" statement or VEX document?
3. **Estimate exploitation risk:** Is the workload exposed, is the code path reachable, what sensitive rights, critical data, or indirect access exist? Do KEV/EPSS signals alter priority?
4. **Choose action:** Update image/dependency, remove unneeded packages, tighten network/RBAC/capabilities, apply verifiable temporary mitigations, or isolate the workload.
5. **Post-fix verification:** Rebuild, obtain new digest, re-scan, reconcile manifests, and run functional tests ensuring security fixes do not break the app.
6. **Record decisions:** Owner, due date, rationale, evidence, compensating controls, and review date. Exceptions must have explicit expirations and narrow scope.

| Scenario | Rushed conclusion often made | Evidence-based handling |
|---|---|---|
| Image scan flags HIGH in OS library | "Definitely exploitable" or "just a false positive" | Cross-check distro advisory, backported patches, impact scope, and usage path |
| Report shows 0 CVEs yet Pod has `privileged: true` | "Compliant because CVE count is 0" | Inspect manifest/admission; drop privileges and verify app still works |
| Secret scanner finds no tokens | "Secrets are completely safe" | Audit build logs/layers, runtime secret injection, RBAC, token TTLs, and rotation |
| Tag `:latest` scanned once | "Deployment always runs fresh, scanned images" | Record and verify deployed digest; re-scan whenever digest or advisories change |
| Different scanners report different counts | "Pick whichever tool reports fewest alerts" | Reconcile evidence and advisory feeds; identify coverage gaps |
| Workload sets `runAsNonRoot` yet holds strong API rights | "Cannot escalate privileges" | Audit service account, RBAC, and paths to read secrets or control other workloads |

### False positives, false negatives, and exceptions

- **False positive:** Scanner attributes a vulnerability to an unaffected component, or an IaC check misreads context. Require technical evidence before suppressing alerts.
- **False negative:** Real vulnerable component or risky behavior missed by tooling. Switching scanners or re-scanning cannot guarantee catching every flaw; combine config reviews, testing, monitoring, and threat modeling.
- **Risk-acceptance exception:** Not equivalent to a false positive. The vulnerability may be real yet currently unpatchable; require an owner, impact analysis, compensating controls, and an expiration date.
- **VEX (Vulnerability Exploitability eXchange):** Expresses affected/not-affected status and rationale for a specific product. Useful for triage when sourced reliably with clear scope; never treat every "not affected" claim as true by default.

## 8. Integrating scan results into CI/CD without creating a false sense of security

Policy gates should evaluate **measurable conditions paired with clear actions**. Example:

~~~bash
trivy image --scanners vuln \
  --severity HIGH,CRITICAL --exit-code 1 demo-api:lab
~~~

Here, a non-zero exit code can fail a pipeline step when findings match the chosen severities; this is just **one policy check**, not a declaration that the image is secure if it exits 0. Also verify the scanner actually ran cleanly: DB download failures, timeouts, or registry auth failures **must never turn into a PASS**.

A layered gate design:

| Stage | Suggested gate / evidence | Design mistakes to avoid |
|---|---|---|
| Pull request | Dockerfile lint, secret scan, SCA, and IaC policies | Running only on main branch, skipping generated configs |
| Build | SBOM and artifact scan by digest, dependency lock checks | Scanning an old tag while deploying a different digest |
| Registry push | Verify pusher identity, signatures/attestations, retention policies | Treating private or signed images as unconditionally safe |
| Deploy/admission | Policy blocking privileged Pods, enforcing least privilege and allowed sources | Scanning only raw YAML while ignoring rendered manifests and admission mutations |
| Operations | Re-scan running digests, monitor processes/networks, alert and respond | Assuming a build-time PASS remains valid months later |

When setting release-blocking criteria, classify by **exposure, fixability, and real risk** rather than a lone CVSS cutoff. Exceptions must bind to **CVE/advisory + package + digest/workload + expiration**, be approved, and be reviewed. Avoid globally ignoring all HIGHs, disabling scanners by default, or letting pipelines pass whenever a scanner errors out.

## 9. Three common reasoning scenarios

**Scenario A — "Clean scan, wide-open config":** An image reports 0 CVEs, yet the Deployment uses host networking, sensitive `hostPath` mounts, and a service account able to edit Deployments. The proper action is **reviewing runtime/RBAC/host access settings**, tightening privileges, adding admission policies, and re-verifying; running another CVE scanner misses the main issue.

**Scenario B — "CRITICAL with no patch yet":** An advisory has a high CVSS score with no fixed version for the current distro. The team must identify the affected component and path, check for active wild exploitation, shrink exposed surface, tighten network and secret access, and open a tracked ticket with an owner and review deadline. "No fix available" is never grounds to delete a finding.

**Scenario C — "Green manifest, unexpected Pod":** Scanning Helm templates in the repo finds no issues, yet production chart values turn on `privileged`. The right step is rendering charts with **actual deployment values**, scanning rendered artifacts, comparing against API objects, and using admission policies to block controllable drift.

All three scenarios highlight the question: **"What does this evidence actually prove, and under which assumptions?"**

## 10. Checklist before accepting a report as "passing"

- [ ] Identify the image **by digest**, platform/architecture, and the exact workloads running it.
- [ ] Record scanner version, advisory sources, scan timestamp, config flags, DB freshness, and **successful scanner execution**.
- [ ] Check scan coverage (OS packages, language dependencies, files, secrets, configs); explicitly note unsupported areas.
- [ ] Cross-check results against SBOM/lockfiles, considering static/vendored libraries, transitive dependencies, or runtime-added components.
- [ ] Reconcile CVE alerts with vendor advisories, backported patches, reachability, KEV/EPSS where relevant, and workload privileges.
- [ ] Inspect Dockerfile/base image, runtime user, privileges, capabilities, seccomp, filesystem, mounts, and service account.
- [ ] Scan **rendered** manifests and verify admission, namespace policies, RBAC, NetworkPolicy/CNI, and live running Pods.
- [ ] Verify registry protection rules, artifact provenance, and push/pull rights; never rely on mutable tags.
- [ ] Store reports and triage decisions; every exception has an owner, mitigations, and a review expiration date.
- [ ] Maintain plans for updates, re-scanning deployed images, runtime anomaly detection, and incident response.

## 11. Takeaways

**"No findings" does not mean "nothing exists."** A scanner only inspects the targets, formats, and data it supports at one moment in time. Default configurations are likewise merely starting states that vary across dev environments, clusters, and runtimes. In container security, a scan report is only meaningful when tied to **an exact digest, rendered manifests, effective privileges, operational telemetry, and accountable remediation decisions**.

This provides the foundation for deeper lessons in image hardening, SBOMs, registry defense, Pod/Kubernetes policies, secret management, runtime monitoring, and incident response throughout the module.

## References for hands-on comparison

- [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): container threat models and security guidance.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): `privileged`, `baseline`, and `restricted` levels.
- [Kubernetes — Seccomp](https://kubernetes.io/docs/tutorials/security/seccomp/): declaring and verifying seccomp on workloads.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): network isolation model and CNI requirements.
- [Docker Engine Security](https://docs.docker.com/engine/security/): foundational knowledge on container privileges and isolation.
- [Trivy Documentation](https://trivy.dev/latest/docs/), [Syft](https://github.com/anchore/syft), [Grype](https://github.com/anchore/grype): scanner scopes and version-specific CLI syntax.
- [CISA Known Exploited Vulnerabilities](https://www.cisa.gov/known-exploited-vulnerabilities-catalog) and [FIRST EPSS](https://www.first.org/epss/): supplemental signals for CVE prioritization.
