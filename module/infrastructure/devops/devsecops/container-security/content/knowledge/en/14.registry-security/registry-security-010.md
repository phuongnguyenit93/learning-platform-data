# Access Logging, Anomaly Detection, and Registry Recovery

> **Module:** `DEVSECOPS_CONTAINER_SECURITY`  
> **Chapter:** Protecting the Registry  
> **Scope:** Observing, detecting, responding to, and recovering OCI image storage/distribution systems across the DevSecOps chain, from CI/CD and image signing through Kubernetes deployment.

## 1. Objectives and Opening Scenario

After this lesson, learners will be able to:

1. Distinguish **access logs**, **audit logs**, **authentication/authorization logs**, **storage logs**, metrics, and CI/Kubernetes evidence.
2. Identify suspicious activities such as repeated login failures, unauthorized pushes/deletes, tag swaps, anomalous image pulls, permission edits, and backend storage operations.
3. Design log schemas correlating events by **timestamp, identity, repository, tag, digest, and request ID** without leaking tokens or passwords.
4. Write detection rules with thresholds, baselines, and false-positive filtering; prioritize response severity.
5. Execute runbooks for containment, permission revocation, evidence preservation, image verification, registry recovery, and Kubernetes workload reconciliation.
6. Build verifiable backup/recovery plans aligned with RPO/RTO and rehearse them using mock data.

**Scenario:** An internal registry hosts the signed image `payments/api:stable` deployed on Kubernetes. At 02:17, monitoring detects a pull-only service account executing `manifest_push`, pointing `stable` to a new digest. Pull requests soon follow from IP addresses outside registered runners or nodes. By 02:25, several Pods restart and pull the image by tag.

Operations must immediately answer: who logged in; which token held what permissions; which digests `stable` pointed to before and after; which manifests/layers were read; which workloads are running the suspect image; which backup is clean; and how to restore service without accidentally re-releasing the tampered image.

**Core principle:** The registry is a supply-chain control point. Logs provide evidence, yet deliver real value only when collected with proper scope, protected from tampering/deletion, linked to artifact identities, and validated via practical recovery procedures.

## 2. Assets, Trust Boundaries, and Threats

### 2.1. Components in a Registry Ecosystem

A registry system may comprise:

- **API/registry service:** Implements the OCI Distribution API, handles authentication, and processes manifest/blob pulls and pushes.
- **Identity provider/token service:** Issues tokens per principal, repository, and action such as `pull` or `push`.
- **UI/project management/audit service:** Manages projects, robot accounts, retention, immutable tags, replication, and webhooks (product-dependent).
- **Storage backend:** Filesystem, object storage, or image storage service, potentially paired with a metadata database.
- **CI/CD:** Builds, scans, signs, and pushes images using release identities.
- **Admission controller/cluster:** Verifies signatures/policies and lets kubelet pull images.
- **Mirrors/caches/replication:** Replicas that may maintain separate logging and security policies.
- **Logging/SIEM platform:** Ingests events, correlates signals, and preserves evidence.

Not every registry shares identical UI, database, or audit capabilities. The OCI Distribution API primarily standardizes artifact distribution behavior; **audit log schemas, permission granularity, retention, and backups vary by product/vendor**.

### 2.2. Observability Flow Diagram

```mermaid
flowchart LR
  DEV["Developer / CI release job"] --> IDP["IAM / token service"]
  K8S["Kubernetes kubelet"] --> IDP
  DEV --> REG["OCI registry API"]
  K8S --> REG
  IDP --> REG
  REG --> STORE["Blob/object storage"]
  REG --> META["Metadata / DB if any"]
  REG --> LOG["Access / audit / auth logs"]
  IDP --> LOG
  STORE --> LOG
  LOG --> SIEM["SIEM / alerting"]
  SIEM --> IR["Investigation, containment, recovery"]
  IR --> IDP
  IR --> REG
  IR --> K8S
```

**Boundaries requiring special attention:** manifest push/overwrite rights differ from pull rights; project admin differs from storage admin; backend blob deletion can bypass API manifest deletion; updating retention/replication configs can impact multiple repositories.

### 2.3. Threat Model

| Scenario | Potentially Affected Assets | Evidence to Look For |
|---|---|---|
| Leaked CI token | New images pushed under release bot identity | Token issuance events, push actions, commits/builds, digests |
| Pull account unexpectedly holds push rights | Image/tag integrity | Before/after RBAC, `manifest_push`, `tag_change`, logins |
| Bulk image downloads | Confidentiality of internal artifacts | Manifest/blob pulls, bytes transferred, source IPs, timestamps |
| Unauthorized image deletion/quarantine | Availability and traceability | `manifest_delete`, policy/retention changes, storage events |
| Replaced tag or signed artifact | Deployment supply chain | Tag history, digests, signatures/referrers, provenance, admission |
| Direct backend storage modification | Registry data and blob integrity | Cloud storage audits, checksums, backups, IAM events |
| Registry hit by ransomware or operational failure | Service availability, metadata, and history | Backups/snapshots, admin actions, metrics, service logs |

A previously pulled image copy **cannot be revoked simply by deleting a tag**. When credential exposure is suspected, remediate at the authorization issuer. When tag hijacking is suspected, verify **manifest digests, signatures, and live running workloads**.

## 3. Essential Log Types and Their Limitations

### 3.1. Classifying Data Sources

| Source Type | What It Records | Useful Scenarios | Limitations |
|---|---|---|---|
| **Registry HTTP access logs** | Request path/method, status, latency, size, IP, request ID | GET/HEAD rates, PUT/PATCH/DELETE, 5xx, 429 | Does not always map to users and business actions |
| **Registry audit/event logs** | Manifest pull/push/delete, tag updates, project/policy changes | Who changed an artifact, when, success or failure | Schema/coverage vary by product; may miss backend actions |
| **AuthN/AuthZ logs** | Token issuance/exchange, principal, scope, logins, denials | Tracing credentials, spotting wrong scopes/roles | Protocol challenge 401s can be normal |
| **IAM/admin audit logs** | Adding robot accounts, role edits, locking policies, retention changes | Investigating privilege escalation and persistence | Sometimes reside outside the registry |
| **Storage/object audit logs** | Object PUT/GET/DELETE, lifecycles, policies, key access | Detecting data edits/deletes bypassing registry APIs | Object keys do not always map directly to tags/digests |
| **CI/CD build/release logs** | Workflow ID, commit, actor, build, pushed digest | Reconciling pushes against approved releases | Logs can be truncated, purged early, or accidentally contain secrets |
| **Kubernetes audit/runtime logs** | Deployment edits, Pod `imageID`s, image pull failures | Identifying running images and who modified workloads | Pulls run mostly via kubelet/container runtime; not all pulls hit K8s API audit |
| **Metrics/traces** | Throughput, errors, latency, storage usage, request volume | Detecting DoS, outages, and bottlenecks | Metrics never replace identity-attributed evidence |

**Key distinction:** Access logs capture API and transport activity; audit logs capture **who did what to which asset**. Investigations should correlate both alongside IAM, CI, Kubernetes, and storage rather than relying on a single source.

### 3.2. OCI Distribution Operations Worth Monitoring

| API / Action | Approximate Business Meaning | Risk |
|---|---|---|
| `GET/HEAD /v2/<name>/manifests/<reference>` | Read/check manifest by tag or digest | Pull bursts, reading unauthorized repos |
| `GET/HEAD /v2/<name>/blobs/<digest>` | Read/check layer/config blob | Data exfiltration, abnormal bandwidth |
| `POST /v2/<name>/blobs/uploads/` | Initiate blob upload | Can be part of a legitimate push |
| `PATCH/PUT .../blobs/uploads/...` | Stream/complete upload | Large transfers, anomalous failures |
| `PUT /v2/<name>/manifests/<reference>` | Push manifest and possibly update tag reference | Mutating tags, injecting unwanted images |
| `DELETE /v2/<name>/manifests/<digest>` | Request manifest deletion via API if enabled | Lost artifacts, retention impact |
| Product-specific admin APIs | Modify projects, roles, policies, replication, retention | Privilege escalation or sabotage |

These reflect API semantics; audit event names like `manifest_push` or `tag_change` are **illustrative normalized event names**, not fixed strings across every registry. Furthermore, API manifest deletion, untagging, and garbage collection behave differently; outcomes depend on the registry and policy.

### 3.3. Which HTTP Statuses Are Truly Alarming?

| Code / Status | Typical Interpretation | What to Check |
|---|---|---|
| **200/206** | Successful fetch, possibly partial range download | Anomalous actor, volume, repo, or location? |
| **201/202** | Content created or operation accepted | Push/delete outside approved releases? |
| **301/302/307** | Redirect or handoff to storage/CDN per config | Points to trusted endpoint? Are logs correlated? |
| **401** | Unauthenticated or Bearer challenge, sometimes normal | Do not alert on a single 401; analyze sequences and real auth failures |
| **403** | Insufficient permissions | Forbidden repo/role probing, frequency, and actor |
| **404** | Manifest/blob missing or hidden by policy | Continuous enumeration scans or client pulling wrong tag? |
| **409/412** | Conflict/precondition unmet, backend-dependent | Concurrent writes or policy violation? |
| **429** | Rate limiting | Client retry loop or abnormal traffic spike? |
| **5xx** | Registry/storage/auth dependency failure | Availability outage, backend failure, DoS, or bad deploy |

A normal pull may send `GET /v2/`, receive `401 Unauthorized` to obtain a challenge, then supply a token and succeed. Thus **a standalone 401 does not prove brute forcing**. Similarly, numerous `HEAD` checks on blobs during builds/pulls are routine existence checks.

## 4. Designing Correlatable Logs Without Leaking Secrets

### 4.1. Minimum Event Fields

| Field | Mock Example | Purpose |
|---|---|---|
| `ts` (UTC) | `2026-12-14T02:17:00Z` | Cross-system chronological ordering |
| `request_id` / `trace_id` | `req-53af` | Join access, auth, and audit logs |
| `source` | `registry-audit` | Identify evidence source and trustworthiness |
| `actor` | `release-bot` | Authenticated identity, not IP alone |
| `principal_type` | `robot-account` | Distinguish humans, CI, and nodes |
| `src_ip` | `198.51.100.24` | Investigate source network and location |
| `client_id` / `user_agent` | `ci-release/1.0` | Identify workflow/client |
| `action` | `manifest_push` | Normalized business operation |
| `repo` | `payments/api` | Affected asset |
| `tag` | `stable` | Mutable identifier |
| `digest` | `sha256:...` | Immutable artifact subject |
| `status` / `outcome` | `201` / `success` | Succeeded or denied |
| `bytes` / `latency_ms` | `1048576` / `220` | Data volume and performance |
| `auth_scope` | `repository:payments/api:push` | Granted or requested permissions |
| `build_id` / `deployment_id` | `release-417` | Correlate against release intent |

**Every request need not populate every field.** For instance, `digest` may be absent during authentication or upload initiation. Distinguish "absent" from "redacted sensitive field"; never fabricate an identity for unauthenticated requests.

### 4.2. Secret-Free Normalized Event Example

```json
{
  "ts": "2026-12-14T02:17:00Z",
  "request_id": "req-53af",
  "source": "registry-audit",
  "actor": "release-bot",
  "principal_type": "robot-account",
  "src_ip": "198.51.100.24",
  "action": "manifest_push",
  "repo": "payments/api",
  "tag": "stable",
  "digest": "sha256:EXAMPLE_NOT_A_REAL_DIGEST",
  "status": 201,
  "outcome": "success",
  "build_id": "release-417"
}
```

This is an **illustrative internal schema** for analysis; specific registries may not emit these exact fields natively. Build collector/normalization pipelines from raw logs while monitoring drop/missing-field rates. Never call live APIs with the dummy digest string above.

### 4.3. Data That Must Never Enter Logs

- `Authorization` headers, Bearer tokens, session cookies, refresh tokens, API keys.
- Passwords, private keys, `.docker/config.json` files, credentials in URL query strings.
- Login request payloads, secret-bearing paths, raw layer/blob contents, or large request bodies.
- Verbatim `kubectl describe secret`/`kubectl get secret -o yaml` outputs or app environments.
- Unnecessary PII irrelevant to detection/investigation.

**Remediation:** redact at both producer and collector, restrict SIEM read access, limit retention, encrypt in transit and at rest, classify sensitivity, and audit log reads. Never rely solely on regexes to strip tokens: formats vary and exceptions can bypass filters. If real credentials ever land in logs, treat it as a **secret exposure incident**, not mere text cleanup.

### 4.4. Integrity, Time Synchronization, and Retention

- Synchronize clocks (NTP or trusted time sources) across registries, IdPs, CI, proxies, storage, and clusters.
- Record explicit UTC timestamps and account for forwarding lag when sequencing events.
- Ship logs to a separate security-managed domain that registry accounts cannot freely delete.
- Enforce encryption at rest, access controls, log-access auditing, and environment-aligned retention/legal rules.
- Store critical audit logs in immutable/tamper-evident storage where suitable, recognizing WORM alone fails if storage keys or admins are compromised.
- Separate **short-term operational metrics** from **long-term forensic audit evidence**.

## 5. Designing Context-Aware Anomaly Detection

No universal static thresholds fit every registry. Kubelet pulls, CI caches, huge images, mirroring, backups, and customer traffic produce vastly different traffic profiles. Establish baselines per repository, actor, environment, and time window; combine signals to minimize false positives.

### 5.1. Detection Use-Case Catalog

| ID | Signal | Suggested Detection Logic | What to Rule Out / Verify |
|---|---|---|---|
| D01 | Repeated auth failures | Genuine auth failures per principal/IP in short window; distinct from 401 challenges | Misconfigured kubelet/token service, expired token |
| D02 | Push by pull-only identity | Successful `manifest_push` by an actor absent from publisher allowlist | Was a role change recently approved? |
| D03 | Critical tag digest change | `stable`/`production` points to new digest outside change window | Emergency release, approved rollback |
| D04 | Manifest deletion / retention edit | `manifest_delete`, policy change, or purge by unfamiliar actor | Legitimate retention/cleanup job |
| D05 | Anomalous pull/download | Spike in byte volume, repository breadth, or manifest/blob count | Mirror sync, large-scale Kubernetes rollout |
| D06 | Unfamiliar network/location | Robot account appears outside runner/node IPs, VPCs, or expected geo | New runner, NAT, VPN, cloud egress shift |
| D07 | Role/robot account change | Granting push/admin, minting new tokens, policy edits at odd hours | Ticketed IAM change |
| D08 | Signature verification failure | New digest lacks valid signature/attestation or admission denies it | Test branch, approved signer migration |
| D09 | Registry outage/downtime | Surge in 5xx, 429, latency, disk/object errors, auth failures | Announced maintenance, deploy/restart |
| D10 | Log/audit pipeline drop | Zero registry logs arriving while traffic/metrics continue | Collector outage, schema change |
| D11 | Direct backend storage mutation | Object DELETE/PUT or ACL/IAM edits bypassing the registry | Valid lifecycle task, backup/restore |

**High priority:** confirmed successful write/delete lacking an approved release; privileged role edits; production tag swaps; mismatched signatures; audit pipeline dropping mid-incident.

### 5.2. Example Rule for Sensitive Tags

Pseudocode (not specific SIEM syntax):

```text
IF audit.action == "manifest_push"
AND audit.outcome == "success"
AND audit.repo IN protected_repositories
AND audit.tag IN ["stable", "production", "release"]
AND NOT is_approved_release(
      audit.actor, audit.build_id, audit.digest, audit.ts
    )
THEN alert("Critical: unexpected protected tag mutation")
```

Evaluating `is_approved_release` requires trusted sources for workflows, approvals, commits, build IDs, signer identities, and publisher allowlists; never trust a client-supplied `build_id` in logs unless verified by the issuing platform.

### 5.3. Detecting Exfiltration Despite Deduplication

Do not count requests alone: image layers get deduplicated, node-cached, fetched via HTTP range/redirects, or probed with multiple `HEAD`s. Exfiltration might look like few `GET`s with huge byte counts, or pulls across many repositories an actor normally never touches.

Correlate:

- Total data transfer volume, distinct repos/tags/digests, and successful downloads.
- New IPs/ASNs/VPCs per robot account.
- Event chains: broadened permissions → broad multi-repo pulls → role/token edits.
- Transition from bursty kubelet pull patterns to sustained multi-hour downloads.
- Pod rollouts, CI jobs, sync/mirror runs, and disaster recovery exercises.

**Accuracy note:** when blobs redirect to a CDN/object store, registry access logs may miss total bytes served. Incorporate storage/CDN metrics before concluding downloaded volume.

### 5.4. An Alert Is Not a Proof of Compromise

A good alert includes severity, actor, repository, digest, action, timestamp, log source, investigation query links, baseline deviation rationale, and verification steps. Never assume an "unfamiliar" IP automatically proves an attack—cloud IPs and NAT gateways shift. Conversely, an allowlisted actor can still operate under stolen credentials.

## 6. Investigation Workflow: From Alert to Evidence

### 6.1. Mandatory Investigation Questions

1. **Is the event real?** Verify source, timestamp, request ID, outcome, ingest lag, and deduplication.
2. **Who did it?** Authenticated identity, scope, token issuance path, principal type, and active roles at that time.
3. **Which asset?** Repository, tag, before/after digests, manifest index, and platforms if multi-arch.
4. **Was it approved?** CI run, commit, protected branch/tag, approval event, and signer.
5. **Who consumed the artifact?** Registry pull logs, mirrors/CDNs, Kubernetes nodes, clusters, clients, timestamps.
6. **Any related actions?** Role edits, manifest deletions, retention edits, disabled auditing, storage edits.
7. **Impact?** Integrity/availability/confidentiality, downstream data, potential credential reuse.
8. **Safe containment and recovery?** Revoke tokens, block suspect digests, deploy trusted digests, verify post-recovery.

### 6.2. Linking Digests to Deployment Events

```mermaid
flowchart TD
  A["Alert: tag stable changed digest"] --> B["Registry audit: actor + old/new digest"]
  B --> C["CI release: build ID, commit, approval"]
  C --> D["Registry: signature, SBOM, provenance"]
  D --> E["Kubernetes: Deployment tag + Pod imageID"]
  E --> F{"Is actually running digest approved?"}
  F -- "No" --> G["Contain / controlled rollback"]
  F -- "Yes" --> H["Monitor, archive evidence, close finding"]
```

For multi-architecture images, a tag can point to an **OCI index digest**, while runtimes report a **platform-specific manifest/image digest**. Never compare those two hashes blindly at face value; resolve the image index and platform relationship before concluding mismatch.

### 6.3. Read-Only Commands in Authorized Environments

In Kubernetes:

```bash
# Read Pod specs only; never read Secret contents.
kubectl get pods -A \
  -o custom-columns='NS:.metadata.namespace,POD:.metadata.name,IMAGES:.spec.containers[*].image'

# Target the specific namespace under investigation.
ns="payments"
kubectl -n "$ns" get pods \
  -o jsonpath='{range .items[*]}{.metadata.name}{" "}{.status.containerStatuses[*].imageID}{"\n"}{end}'
```

Where `crane` or `skopeo` is configured for your registry, use **read-only** commands to resolve tags/manifests to digests. Never print raw `Authorization` headers or Docker credential files; if running `curl -v` against auth services, guard against logging tokens. On authenticated registries, use an investigative account with minimal read-only permissions.

## 7. Response Runbook: Unauthorized Push/Delete or Altered Image

### 7.1. Phases

| Phase | Actions | Completion Evidence |
|---|---|---|
| **Detect / Assess** | Confirm event, actor, repo/tag/digest, impact scope | Incident ID, timeline, evidence index |
| **Contain** | Lock or downgrade suspect principal/token, pause publisher, block digest/tag | IAM audit, policy/admission updates, workload list |
| **Preserve Evidence** | Export redacted logs, manifest metadata, history, CI runs, IAM and storage audits to restricted vault | Evidence checksums/signatures, custodian |
| **Restore Trust** | Select clean digest with valid signature/provenance or rebuild cleanly | Approved digest, scan/SBOM, policy results |
| **Recover Workloads** | Deploy by digest, verify Pod `imageID`s, health, and traffic paths | Rollout pass, exact `imageID`s, SLO restored |
| **Fix Root Cause** | Revoke credentials, fix RBAC/CI, enable tag immutability, harden audit/storage policies | Reviews and passing/failing permission tests |
| **Post-Incident Review** | Audit all pulls during exposure window, exfil connections, admin edits | Impact and residual-risk report |

### 7.2. Handling a Compromised CI Account

1. Identify credential type and real permissions: pull, push, delete, project admin, registry admin, or backend storage admin.
2. When exploitation is suspected, **revoke/disable the credential at the issuer** without waiting to delete images; pause release pipelines or restrict privileges.
3. Audit push/delete/role-change events since potential leak time across every repository in scope.
4. Block suspect digests in admission/GitOps and halt using compromised tags.
5. Select a trusted digest with provenance, signatures, and SBOMs per policy; if needed, rebuild on a fresh runner with fresh credentials.
6. Deploy the clean image by digest; verify all related workloads, clusters, and mirrors.
7. Hunt for secondary tokens, newly created robot accounts, modified policies, storage API calls, and log tampering; restore least privilege.

**Do not confuse:** TLS encryption and successful login do not prove image content is trustworthy. An attacker holding valid credentials can push malicious images.

### 7.3. Accidental Deletion or Sabotage

When manifests/tags are deleted:

- Identify deletion mechanism: untagging, API manifest delete, garbage collection, retention cleanup, direct object delete, or lifecycle policy.
- Pause GC/retention jobs that could compound damage via approved procedures.
- Identify surviving copies (mirrors, object versioning, verified backups, OCI exports) and verify integrity.
- Never run registry garbage collection on an active backend just to "tidy up"; GC can destroy recoverability of blobs.
- Restore manifests/blobs and metadata consistently, then verify pulls by digest plus referrers like SBOMs/signatures where supported.

Never restore over an unisolated, unverified production environment. Restoring from an unclean backup can reintroduce malicious tags, compromised accounts, or dangerous policies.

## 8. Recoverability: RPO, RTO, and Dependencies

### 8.1. What Do RPO and RTO Mean?

- **RPO (Recovery Point Objective):** maximum acceptable data loss measured in time during an outage. E.g., a 15-minute RPO demands clean restore points no older than the threshold.
- **RTO (Recovery Time Objective):** target duration to restore service post-incident. E.g., a 2-hour RTO requires tooling, permissions, capacity, and rehearsed procedures meeting that window.
- **Integrity recovery goal:** fast RPO/RTO fails if restored artifacts were tampered with or compromised admin tokens regain access.

**Example:** A registry's latest clean backup is at 09:45; an integrity incident starts at 10:00. Potential data loss since the backup point is **15 minutes**, missing a 10-minute RPO target. If service fails at 10:00 and resumes at 11:25, recovery time is **85 minutes**, meeting a 2-hour RTO. These calculations assume verified timestamps and do not imply every transaction after 09:45 is necessarily lost.

### 8.2. Data Categories Requiring Backup

| Component | Why Needed | Restoration Notes |
|---|---|---|
| **Manifests, indexes, blobs** | Image/OCI artifact contents | Ensure intact references and bytes; verify digests |
| **Registry product metadata DB** | Projects/repos, tags, policies, retention, replication, user mappings | Snapshots must align with app version and object storage |
| **Registry configuration** | Endpoints, TLS, storage drivers, auth settings, quotas | Avoid restoring wrong env configs or secret references |
| **IAM/role/robot account configs** | Access control and release paths | Post-compromise, invalidate old credentials; never restore hijacked roles |
| **Signing keys/trust metadata** | Image/attestation verification | Store in KMS/HSM per policy; avoid scattering raw private keys |
| **Audit logs** | Investigation, compliance, timeline proof | Store in an isolated domain resistant to registry compromise |
| **SBOMs/referrers/attestations** | Component and origin traceability | Ensure mirrors/restores preserve linked artifacts |
| **Encryption/KMS access** | Decrypting backups/storage | Maintain separated-duty recovery plans for key access |
| **DNS/TLS/network configs** | Client reachability post-restore | Check hostnames, chains, routing, and rotate certs if needed |

**Note:** With managed registries, vendors handle many backup layers with varying access/restore capabilities. Verify SLAs, retention, replication, deleted-digest recovery, and service limits rather than assuming uniform restore support across cloud registries.

### 8.3. 3-2-1 Rule and Backup Permissions

For self-hosted deployments, consider 3-2-1: multiple copies, multiple storage media, at least one off-site outside the primary failure domain. This is a design guideline, not an absolute guarantee.

- Encrypt backups and separate backup permissions from CI publishers and registry admins.
- Maintain offline/immutable backups against ransomware risks; test decryption key recovery.
- With object versioning/snapshots, ensure consistency between metadata DBs and blobs at the same restore point.
- Never allow one CI robot account to push images, delete backups, and alter retention.
- Maintain a backup catalog: timestamp, registry version, storage snapshot, checksum, location, custodian, and restore-test results.
- Never store real credentials inside checklists, logs, or config exports; store secret manager references and secure bootstrap workflows.

### 8.4. State Skew Risk During Backups

A manifest might commit while blobs are still uploading or metadata DB updates are mid-flight. If DB snapshots and object stores diverge, restoring can produce tags pointing to missing blobs. Use vendor-supported snapshot/backup mechanisms, quiesce writes if required, and always **verify pulls post-restore**.

Replicating to a second region improves availability yet is not inherently a backup: malicious edits or deletes can replicate too. Account for replication lag, consistency errors, and historical retention policies.

## 9. Safe Registry Recovery Workflow

### 9.1. Decision Flowchart

```mermaid
flowchart TD
    A["Registry outage / corruption / compromise"] --> B["Classify: availability or integrity?"]
    B --> C["Isolate fault source and risky permissions"]
    C --> D["Select clean restore point + verified backup"]
    D --> E["Stand up isolated restore environment"]
    E --> F["Restore DB / blob store / config consistently"]
    F --> G["Verify auth, TLS, repos, digests, layers, referrers"]
    G --> H{"Evidence passes?"}
    H -- "No" --> D
    H -- "Yes" --> I["Restore traffic gradually"]
    I --> J["Reconcile CI, Kubernetes, and mirrors"]
    J --> K["Monitor, postmortem, and address residual risks"]
```

### 9.2. Detailed Recovery Runbook

**Step 1 — Classify the incident:** unresponsive service, auth failure, storage loss, unauthorized tag change, or full compromise? A 5xx from object storage interruption requires different handling from a backup containing poisoned manifests.

**Step 2 — Freeze risky mutations:** disable push/delete/retention/GC, revoke suspect exposed credentials, and preserve logs/evidence snapshots per procedure. If keeping pulls online reduces disruption, switch to read-only mode where supported after risk assessment.

**Step 3 — Select a restore point:** correlate backup times, time of unauthorized activity, and integrity checks. The newest backup is not always the cleanest.

**Step 4 — Stand up an isolated environment:** test-restore to an isolated endpoint/namespace/storage before switching production DNS; ensure registry version and DB schema match the backup.

**Step 5 — Restore dependencies:** secure configs, key/cert/secret references, metadata, manifests/blobs, IAM roles, and policies. After a compromise, **never blindly restore compromised tokens, accounts, or roles**.

**Step 6 — Verify in practice:** check AuthN/AuthZ, TLS, repository listings if authorized, pull representative images by digest, verify layers, multi-platform indexes, signatures/SBOMs/referrers where present, and test reading via a minimal pull-only principal.

**Step 7 — Re-enable traffic:** update DNS/load balancers, admit clients gradually, and watch 401/403/429/5xx rates, latency, pull failures, and replication lag.

**Step 8 — Reconcile the ecosystem:** confirm release pipelines, CI tokens, mirrors, caches, Kubernetes `imageID`s, and admission policies all point to approved digests. Never treat a tampered `stable` tag as a trusted source.

**Step 9 — Post-incident review:** confirm RPO/RTO metrics, document any data loss or unverified gaps, file root-cause remediation tickets, and update controls, restore runbooks, and drill schedules.

### 9.3. Restore Acceptance Checklist

| Check | PASS When | Why |
|---|---|---|
| Registry health | Health/API responds properly per config | Prerequisite for further checks |
| AuthN/AuthZ | Pull robots succeed; unauthorized pushes fail | Prevents restoring broken ACLs |
| TLS | Valid hostname, certificate chain, and dates | Prevents leaking credentials over untrusted channels |
| Manifest/digest | Pulls by approved digest succeed | Never rely solely on tags |
| Blobs/layers | Referenced blobs are intact and pass digest checks | Catches partial/corrupted restores |
| Referrers/signatures/SBOMs | Linked artifacts exist and pass verifier policies | Preserves supply-chain evidence |
| Metadata/tags/retention | Matches clean restore point and policies | Blocks malicious tags or accidental GC |
| Mirroring | Exact digests without syncing bad data | Prevents re-propagating the incident |
| Kubernetes | Pod `imageID`s match trusted digests with no persistent pull errors | End-to-end verification |
| Audit/log forwarding | Fresh events reach SIEM promptly with all fields | Maintains post-recovery visibility |
| RPO/RTO | Actuals measured against targets; residual risk accepted | Evaluates resilience |

## 10. Exercise A — Analyzing Audit Logs Using Mock Data

**Objective:** detect unauthorized manifest pushes/deletes and authentication failure bursts. Uses **simulated JSONL** only—no real registry access and no real tokens.

**Prerequisites:** Linux, macOS, or WSL with Bash and `jq`. Create files solely inside a learner-owned temporary lab directory.

### 10.1. Generate Simulated Data

```bash
set -euo pipefail
umask 077
lab_dir="$(mktemp -d)"
echo "Lab directory: $lab_dir"

cat > "$lab_dir/registry-events.jsonl" <<'EOF'
{"ts":"2026-12-14T02:00:00Z","source":"audit","actor":"release-bot","action":"manifest_push","repo":"payments/api","tag":"stable","digest":"sha256:GOOD_A","status":201,"src_ip":"198.51.100.10"}
{"ts":"2026-12-14T02:01:00Z","source":"audit","actor":"kubelet-node-a","action":"manifest_pull","repo":"payments/api","tag":"stable","digest":"sha256:GOOD_A","status":200,"src_ip":"198.51.100.20"}
{"ts":"2026-12-14T02:02:00Z","source":"audit","actor":"kubelet-node-a","action":"blob_pull","repo":"payments/api","digest":"sha256:LAYER_A","status":206,"bytes":1048576,"src_ip":"198.51.100.20"}
{"ts":"2026-12-14T02:17:00Z","source":"audit","actor":"developer7","action":"manifest_push","repo":"payments/api","tag":"stable","digest":"sha256:UNAPPROVED_B","status":201,"src_ip":"203.0.113.20"}
{"ts":"2026-12-14T02:18:00Z","source":"audit","actor":"developer7","action":"manifest_delete","repo":"payments/api","tag":"stable","digest":"sha256:GOOD_A","status":202,"src_ip":"203.0.113.20"}
{"ts":"2026-12-14T02:19:00Z","source":"auth","actor":"unknown","action":"auth_failed","repo":"payments/api","status":401,"src_ip":"203.0.113.45"}
{"ts":"2026-12-14T02:19:05Z","source":"auth","actor":"unknown","action":"auth_failed","repo":"payments/api","status":401,"src_ip":"203.0.113.45"}
{"ts":"2026-12-14T02:19:09Z","source":"auth","actor":"unknown","action":"auth_failed","repo":"payments/api","status":401,"src_ip":"203.0.113.45"}
{"ts":"2026-12-14T02:19:14Z","source":"auth","actor":"unknown","action":"auth_failed","repo":"payments/api","status":401,"src_ip":"203.0.113.45"}
{"ts":"2026-12-14T02:21:00Z","source":"audit","actor":"kubelet-node-b","action":"manifest_pull","repo":"payments/api","tag":"stable","digest":"sha256:UNAPPROVED_B","status":200,"src_ip":"198.51.100.21"}
EOF

wc -l "$lab_dir/registry-events.jsonl"
```

Expected: **10 events**, including 2 manifest mutations by `developer7`, 4 `auth_failed` events from one IP, and an unapproved digest pull. `sha256:GOOD_A`/`sha256:UNAPPROVED_B` are **mock labels**, not valid digests, used strictly for lab readability.

### 10.2. Validate JSONL Schema

```bash
jq -e '
  .ts != null
  and .actor != null
  and .action != null
  and .source != null
  and .status != null
' "$lab_dir/registry-events.jsonl" >/dev/null
echo "PASS: required fields present in JSON lines"
```

This is a minimal check; real systems also validate timestamps, digest syntax, cross-source consistency, and anti-spoofing guarantees.

### 10.3. Find Write/Delete Actions Outside the Allowlist

Suppose only `release-bot` may push/delete manifests in `payments/api`:

```bash
jq -r '
  select(.repo == "payments/api")
  | select(.action == "manifest_push" or .action == "manifest_delete")
  | select(.actor != "release-bot")
  | [.ts, .actor, .action, (.tag // "-"), (.digest // "-")]
  | @tsv
' "$lab_dir/registry-events.jsonl"
```

Expected: **2 rows**, both from `developer7` at 02:17 and 02:18.

**Lesson:** even an authenticated actor can violate policy. In production, allowlists must check workflow/approval/digest context as well, not just account names.

### 10.4. Group Auth Failures by IP

```bash
jq -sr '
  map(select(.source == "auth" and .action == "auth_failed"))
  | group_by(.src_ip)
  | .[]
  | select(length >= 3)
  | "\(.[0].src_ip)  failures=\(length)"
' "$lab_dir/registry-events.jsonl"
```

Expected:

```text
203.0.113.45  failures=4
```

This groups across the **entire file** for demonstration. Production rules must bucket by time window (e.g., 5 minutes) and distinguish identity-provider `auth_failed` events from routine `401 challenges`.

### 10.5. Track Pulled Digests

```bash
jq -r '
  select(.action == "manifest_pull" and .status == 200)
  | [.ts, .actor, .repo, (.tag // "-"), (.digest // "-")]
  | @tsv
' "$lab_dir/registry-events.jsonl"
```

Expected: node A pulled `GOOD_A`; node B pulled `UNAPPROVED_B`. Investigators must follow up by reconciling Kubernetes Pod `imageID`s and admission policies rather than merely removing the tag.

### 10.6. Clean Up Lab

```bash
test -n "$lab_dir" && test -d "$lab_dir"
rm -r -- "$lab_dir"
```

Never point `lab_dir` to a shared path or system directory. Never use real production credentials, registries, or logs in labs.

### 10.7. Passing Criteria

| Step | Passing Result | Pitfalls to Avoid |
|---|---|---|
| Create JSONL | 10 valid events | Mixing real logs/secrets |
| Field validation | `jq -e` PASS | Assuming field presence proves evidence integrity |
| Anomalous push/delete | Found both `developer7` events | Alerting only on 401 while missing successful pushes |
| Authentication burst | One IP with 4 failures | Treating all 401s as brute forcing |
| Unfamiliar digest pull | Spotted node B pulling `UNAPPROVED_B` | Assuming tag `stable` always equals a clean image |
| IR actions | Proposed revoking access, preserving logs, checking Pods | Deleting logs or tags before capturing forensic traces |

## 11. Exercise B — Tabletop Drill: Hijacked Tag Incident

**Objective:** solve a role-based tabletop scenario without running delete/push/restore commands against a production registry.

### 11.1. Scenario Data

At 09:10, `release-bot` publishes signed digest A. At 10:00, an actor outside the release branch pushes digest B under tag `stable`; at 10:05, two Kubernetes nodes pull the new image while one node still runs digest A. At 10:12, the team observes a role modification event on a robot account; it is unknown whether B is signed. The registry tag is mutable. A secondary-region mirror syncs every 10 minutes.

### 11.2. Role Assignment

| Role | Immediate Actions | Closure Evidence |
|---|---|---|
| Incident commander | Declare incident, prioritize by impact, coordinate containment/recovery | Timeline, decisions, owners |
| Registry administrator | Verify A/B, lock unauthorized push/delete, check mirror/retention | Audits, tag mappings, policies |
| IAM owner | Investigate altered roles/tokens, revoke and re-issue least-privilege access | IAM audits, old tokens invalidated |
| CI/release owner | Check whether B matches any approved release; verify signatures/provenance | Build ID, commit, signer, digest |
| Kubernetes/SRE | Inventory Pod `imageID`s and plan clean rollout | Cluster inventory, rollout, health |
| Security analyst | Audit pulls/egress, storage logs, signs of follow-on activity | Correlated events and impact scope |

### 11.3. Recommended Sequence

1. Verify actor, permissions, and tag states A/B; preserve logs and metadata safely.
2. Prevent further tampering: lock suspect tokens/robots, block B via admission/GitOps/registry policies per infrastructure capabilities.
3. Inspect signatures and provenance for A and B. Until B is proven trustworthy, never deploy B just because it holds `stable`.
4. Map Pods and nodes running A vs. B by `imageID`; mitigate B exposure and deploy digest A **if A is verified clean and compliant** or build a fresh trusted digest C.
5. Check whether the mirror synced B; if so, isolate/remediate mirror contents per procedure.
6. Audit all pushes/deletes/role edits, secondary credentials, storage logs, and potential external pulls of the image.
7. Confirm workloads, registry, IAM, and audit pipelines conform to policy; report timeline and residual risks.

**Counterargument check:** even a valid signature on B isn't trustworthy if the signer identity was also compromised. Verify signer, release policy, build provenance, and how the artifact entered the registry.

## 12. Exercise C — Recovery Drill with RPO/RTO

**Objective:** design a recovery test plan without touching production backends. The team has an isolated lab registry, prepared backups, and restricted restore privileges.

### 12.1. Problem Statement

- Target RPO: **10 minutes**.
- Target RTO: **2 hours**.
- Latest confirmed clean backup: **09:45**.
- Incident start: **10:00**.
- Restored service serving pulls stably: **11:25**.
- Between 09:45 and 10:00 a legitimate release image was published; restoring to 09:45 requires reconciling and re-publishing it if appropriate.
- A regional mirror exists, not yet verified free of tampered tags.

### 12.2. Questions

1. Were RPO and RTO met?
2. Should all traffic immediately fail over to the unverified mirror?
3. Does an object storage backup alone suffice to restore all roles, tags, and retention policies?
4. If restore succeeds yet OCI referrers (signatures/SBOMs) are missing, can the incident close?
5. Why must suspected compromised robot tokens never be restored verbatim?

**Answers:**

1. The 09:45 restore point lags 10:00 by **15 minutes**, missing the **10-minute RPO**. Recovery from 10:00 to 11:25 took **85 minutes**, meeting the 120-minute RTO if readiness matched SLO criteria. Passing RTO alone does not guarantee all valid transactions were recovered.
2. **Not yet.** Verify mirror digests, tags, manifests, and origin first; replication can propagate malicious actions.
3. **Not automatically.** Metadata databases, IAM/roles, registry configs, blobs, and linked artifacts may require coordinated restoration depending on the product.
4. Supply-chain recovery is incomplete if policy mandates signatures/provenance/SBOMs; restore and verify all mandatory artifacts.
5. Restoring hijacked permissions can re-enable the attacker. Disable them and provision fresh least-privilege identities.

### 12.3. Drill Report Template

```text
Drill ID: DR-REGISTRY-LAB
Registry: <lab-only-endpoint>
Started/ended UTC: <timestamps>
Restore point: <timestamp>
RPO target / measured: <minutes>
RTO target / measured: <minutes>
Backup verified: <checksum / storage reference>
Metadata restored: yes/no + evidence
Images verified by digest: <set of approved digests>
Referrers / signatures / SBOM: verified/not applicable/failed
IAM and credentials: new credentials tested; stale roles removed
Read-only pull tests: PASS/FAIL
Unauthorized push test: DENIED/NOT TESTED
Kubernetes pull/imageID reconciliation: PASS/FAIL
Audit forwarding after restore: PASS/FAIL
Residual risks and actions: <owner + due date>
```

Angle-bracket fields are placeholders. Never put passwords, tokens, or private keys in drill reports; keep only secret references and protected evidence.

## 13. Designing Dashboards, Alerts, and SLOs for the Registry

### 13.1. What Should Dashboards Include?

| Metric Group | Examples |
|---|---|
| **Availability** | API success rate, 5xx error rate, p95/p99 latency, dependency health |
| **Traffic** | Manifest pulls/pushes, blob download/upload bytes, request volume, 429s |
| **Security** | Context-aware auth failures, 403s, role edits, out-of-window pushes/deletes |
| **Integrity** | Protected tag mutations, signature verification failures, missing referrers |
| **Storage** | Capacity, object errors, failed writes, GC/retention activity |
| **Replication** | Queue/lag, missing digests, abnormal delays |
| **Audit health** | Log ingest rate, dropped sources, events missing actor/repo/digest, lag |
| **Recovery readiness** | Age of latest clean backup, restore drill outcomes, measured RPO/RTO |

When building on Prometheus, OpenTelemetry, or SIEMs, avoid putting ultra-high-cardinality tags/digests/request IDs into metric labels; keep those in logs/traces. Use bounded-cardinality labels such as project, status class, action, region, and outcome, sizing buckets/retention to system capacity.

### 13.2. Example Alerting Tiers

- **Critical:** any successful out-of-policy manifest push/delete on production repositories, anomalous admin role edits, unapproved release tag mutations.
- **High:** sudden blob download spikes from new principals, sustained real auth failures, audit pipeline silent while traffic continues.
- **Medium:** 429/5xx spikes over baseline, replication lag, missing scan/vulnerability metadata, repeated pull failures on a node.
- **Low/Informational:** single 401 challenge, new image tag in test environments, or a `HEAD` blob miss.

These are **illustrative priorities**, not rigid thresholds. Prioritize by production impact, effective privileges, exploitation likelihood, and detection latency. Avoid alert fatigue via correlation/deduplication and clear on-call ownership.

## 14. Controls and Operations Checklist

Use this checklist when designing a new registry or auditing an operational one.

- [ ] Documented registry product/version, topology, storage backend, mirrors, replication, and trust domains.
- [ ] Collected access logs, audits/events, IAM, CI, storage, and Kubernetes logs with synchronized timestamps.
- [ ] Push, delete, tag mutation, policy, role, and GC/retention events record actor, outcome, and target asset where supported.
- [ ] Actions correlate with image digests, platforms, CI build IDs, and release approvals where available.
- [ ] Zero tokens, passwords, `Authorization` headers, private keys, or secret payloads appear in logs.
- [ ] Audit/SIEM read access and log deletion rights are separated from CI/publisher accounts.
- [ ] Alerts detect out-of-policy pushes/deletes, role escalation, abnormal exfil volume, dropped audit ingestion, and registry 5xx errors.
- [ ] Alerts use baselines/context and separate 401 Bearer challenges from genuine auth failures.
- [ ] Protected release tags use immutability/approval policies where supported; deployments prefer pinned digests.
- [ ] Registry credentials use least privilege separating read/pull from push/admin, preferring short-lived credentials.
- [ ] OCI artifact verification covers signatures, provenance, and SBOMs aligned with release workflows.
- [ ] Runbooks cover credential revocation, blocking suspect digests, and auditing Kubernetes workloads.
- [ ] Backups cover blobs/manifests, metadata/configs, required permissions, and referrers/signatures/SBOMs per product.
- [ ] Backups are encrypted with off-domain copies, integrity checks, and restricted restore privileges.
- [ ] RPO/RTO targets are defined, backups and mirrors verified, and restores drilled regularly.
- [ ] Post-restore checks test digest pulls, manifests/layers, TLS/AuthZ, and audit forwarding.
- [ ] Inability to revoke previously pulled copies or unmanaged mirrors is explicitly documented as residual risk.
- [ ] Audit evidence retention and post-incident playbook owners/reviewers are assigned.

## 15. Common Pitfalls

**"All 401s mean we're under attack."** False. OCI registries legitimately use Bearer challenge flows. Separate protocol challenges from login/token verification failures and examine actor/event chains.

**"Deleting a tag revokes the image."** False. Digests may persist, pulled copies and mirrors still hold data, and leaked credentials stay valid until revoked.

**"A registry with HTTPS means its images are trustworthy."** HTTPS secures transport/endpoint identity, not who built the image. Protect publisher identities, digests, signatures/provenance, and admission policies.

**"Backing up storage restores the whole registry."** Not guaranteed. Metadata DBs, IAM, configs, referrers, signing keys, object versioning, and consistent ordering all matter.

**"Having a mirror stops ransomware."** Replication can propagate deletions or malicious edits too. Domain-isolated backups and clean restore points remain essential.

**"Checking the `stable` tag on a Deployment tells us what's running."** Insufficient. Pod `imageID`s reflect actual runtime artifacts; tags can shift without updating running Pods. Reconcile digests at the exact index/platform level.

**"If the log shows a trusted actor, the action is valid."** Authorized accounts can have leaked tokens or escalated privileges. Cross-check release approvals, commits, signing identities, and permission boundaries.

## 16. Self-Check Questions

1. How do access logs and audit logs differ, and what extra sources clarify identity?
2. Why isn't `401 Unauthorized` always brute forcing?
3. What must be cross-checked on a successful `manifest_push` outside a change window?
4. Why can't `HEAD` counts and download bytes alone conclusively prove exfiltration?
5. Tag `stable` points to B while Pods run A; which sources confirm reality?
6. What is the difference between RPO and RTO in registry recovery?
7. Why doesn't object storage replication replace backups?
8. Why is restoring to production dangerous if compromised IAM tokens weren't revoked first?
9. Why doesn't a restored API returning 200 prove stored images are trustworthy?
10. When should an out-of-policy push alert be classified as Critical?

**Suggested answers:** (1) Access logs track requests while audit logs track asset actions; pair with IdP/IAM/CI; (2) Bearer challenges are normal auth steps; (3) actor, scope, approval, build, digest, signatures, CI, and IAM; (4) deduplication, caches, redirects, and rollouts affect counts/bytes; (5) Pod status `imageID` and registry manifest/index; (6) RPO bounds data loss window while RTO bounds recovery duration; (7) bad changes replicate; (8) restores attacker access; (9) must check digests, blobs, signatures, SBOMs, provenance, and policies; (10) successful unapproved mutation of production images or evidence of compromise.

## 17. References

- [OCI Distribution Specification](https://github.com/opencontainers/distribution-spec) — image and artifact distribution API, manifests/blobs, auth challenges.
- [OCI Image Specification](https://github.com/opencontainers/image-spec) — manifests, indexes, layers, and content digests.
- [Docker — Registry authentication](https://docs.docker.com/reference/api/registry/auth/) — Bearer token challenges and access scopes.
- [Docker Distribution](https://distribution.github.io/distribution/) — configuring and operating self-hosted registries.
- [Harbor Documentation](https://goharbor.io/docs/) — projects, robot accounts, auditing, replication, and governance features (version-dependent).
- [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/) — image tags, digests, pulling, and referencing images.
- [Kubernetes — Audit](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/) — Kubernetes API audit events, distinct from registry access logs.
- [NIST SP 800-61 Rev. 3](https://csrc.nist.gov/pubs/sp/800/61/r3/final) — incident handling and response.
- [NIST SP 800-34 Rev. 1](https://csrc.nist.gov/pubs/sp/800/34/r1/upd1/final) — contingency planning and recovery for information systems.
- [OpenTelemetry](https://opentelemetry.io/docs/) — telemetry, traces, metrics, and log correlation.
- [SLSA](https://slsa.dev/spec/) — provenance evidence and supply-chain assurance.

**Takeaway:** A secure registry is more than a registry "with logins". It requires **traceable logs, behavior- and boundary-aware detection, response to unauthorized digest/tag mutations, clean-point backups, and tested restore drills**. Only by reconciling actor, timestamp, digest, signatures, and workload `imageID`s can a DevSecOps team truthfully declare a trusted state restored.
