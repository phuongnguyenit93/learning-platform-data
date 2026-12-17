# Isolated worker

**Isolated worker** is a security architecture pattern in which high-risk jobs, untrusted inputs, or sensitive access tasks are offloaded to an **execution environment with explicit isolation boundaries**, rather than running directly inside the request-serving process or sharing a privilege domain with critical components. Workers may process uploaded files, decode media, render document previews, execute compute tasks, extract data, inspect source code, or interact with third-party tools.

The value of this pattern is not simply "moving work to the background" to speed up responses. Its core purpose is **reducing privileges and limiting blast radius when inputs, parsing libraries, or the worker itself are exploited**. A properly isolated worker receives only required data, executes an approved action, consumes bounded resources, and emits output through a controlled channel.

Within the **Secure architecture patterns** chapter of the **Secure Design Principles** module, isolated workers realize **least privilege, secure defaults, defense in depth, trust boundaries, attack-surface reduction, and fail-secure error handling**. A worker must be treated as a domain capable of failing or being hijacked; platform safety must never rely on assuming worker code behaves benignly.

> **Central principle:** isolation is meaningful when a compromised worker still **cannot unlock access to secrets, other tenants' data, the control plane, or internal systems**, and cannot exhaust shared resources beyond configured limits.

## Learning objectives

After this lesson, you can:

1. Explain how an isolated worker differs from **background jobs, thread pools, ordinary containers, and sandboxes**.
2. Build a threat model for processing untrusted inputs, distinguishing risks across external data, libraries, and code.
3. Design the **queue -> dispatcher -> sandbox/worker -> output** boundary, including provenance verification, job authorization, and tenant isolation.
4. Apply multi-layer defenses: process/container/VM isolation, filesystem, network egress, identity, secrets, resource quotas, and runtime hardening.
5. Design **job capabilities** bounding scope, lifetime, and permissions; avoid passing raw credentials or broad service accounts into workers.
6. Prevent **SSRF, unauthorized file reads, exfiltration, resource exhaustion, replay, poisoned output, stale authorization, and residual data leaks**.
7. Establish runbooks, sandbox-escape tests, failure tests, and pre-production architecture evaluation criteria.

## 1. When is an isolated worker needed?

Consider a SaaS platform allowing customers to upload PDFs to generate previews. A document-processing library must parse customer-controlled bytes, risking malformed files, external links, or parser exploits. If that task runs **inside the API process** holding database tokens, platform secrets, and internal network reachability, exploiting the parser can compromise far more than a single document.

Splitting into an isolated worker:

1. API authenticates the user and verifies tenant, action type, quota, and upload size.
2. The file lands in a **quarantine** zone, not yet published as a trusted document.
3. API records a tightly scoped job: tenant, input file, processing type, expiration, and allowed output format.
4. Scheduler/dispatcher launches the job in an isolated environment with **read permission solely for that file** and write permission solely to a temporary output zone.
5. Worker executes within CPU, RAM, time, filesystem, and network limits; holds no platform admin privileges.
6. A component outside the sandbox validates the result, updates job status, and publishes output only after passing all required checks.
7. The execution environment and temporary data are destroyed or scrubbed per procedure, while operational/audit evidence remains in a protected domain.

If the worker is exploited, the goal is not "guaranteeing nothing bad ever happens," but **keeping blast radius small while retaining detection, containment, revocation, and recovery capabilities**.

### 1.1. Typical use cases

| Task | Risk source | Why isolate? |
|---|---|---|
| PDF/Office conversion, image or video rendering | Untrusted files, complex parsers | Code execution vulnerabilities, malformed payloads, heavy resource usage |
| Archive extraction and scanning | Nested archives, untrusted paths and metadata | Zip bombs, path traversal, disk exhaustion |
| Executing user-supplied code | Code itself is untrusted | Direct syscall, filesystem, network, and runtime attacks |
| Processing partner webhooks or artifacts | Inputs and target destinations outside control | Malicious payloads, SSRF, out-of-scope data access |
| Large report generation or bulk exports | Expensive queries, sensitive data | Resource limits, DB permissions, tenant scope, and egress control |
| Automated source/package analysis | Unverified repositories or dependencies | Build scripts/plugins can execute arbitrary code |
| Running plugins or extensions | External developers | Plugins may probe host data or internal APIs |
| Processing email/web content | HTML, attachments, external links | Unintended fetches, parser bugs, exfiltration |

**Note:** not every background job needs its own VM. Isolation strength should match **the threat model and impact of worker compromise**, though ordinary background work is not automatically safe simply because it left the request thread.

## 2. Distinguishing background worker, sandbox, and isolated worker

| Execution model | Key characteristics | Weaknesses without protective layers |
|---|---|---|
| **Thread inside API process** | Runs asynchronously in same process | Shared memory, credentials, filesystem, network; huge blast radius |
| **Separate process on same host** | Distinct PID/address space | May share user, secrets, mounts, and network; OS bugs affect all |
| **Separate container** | Namespaces/cgroups and filesystem/capability config | Usually shares host kernel; privileged flags or wide mounts break isolation |
| **Sandboxed container** | Container with syscall filters, non-root, stricter network/FS policies | Does not automatically stop all kernel escapes or shared-resource leaks |
| **Ephemeral VM or microVM** | Hypervisor isolation, separate guest kernel depending on tech | Still requires securing host, devices, network, images, attestation, lifecycle, and APIs |
| **Dedicated policy-enforced execution service** | Combines scheduler, sandbox, identity, isolation, audit | Broad tokens or egress can still be abused |

**Containers do not automatically constitute an adequate security boundary for adversarial code.** When accepting **arbitrary user-supplied code**, evaluate VMs/microVMs or stronger isolation sandboxes, separate hosts/clusters, and extra controls commensurate with risk. Selection depends on OS, runtime, configuration, threat model, and operational maturity.

**Isolated worker is an end-to-end architectural pattern**, whereas containers, VMs, seccomp, or queues are implementation tools. Spinning up a new Pod that mounts the host filesystem, receives a `cluster-admin` token, and enjoys unrestricted egress **does not achieve isolation**.

## 3. Identifying assets and trust boundaries

Before picking a runtime, list what a compromised worker **could try to reach**:

- **Data:** input files, other tenants' documents, processed results, caches, and backups.
- **Identities:** service accounts, cloud credentials, API keys, tokens, certificates, sessions.
- **Control plane:** Kubernetes API, deployment pipelines, IAM configs, secret managers.
- **Network:** metadata services, internal databases, admin endpoints, cloud APIs, Internet.
- **Resources:** CPU, RAM, disk, file descriptors, processes/PIDs, network bandwidth.
- **Output channels:** output files, metadata, error messages, logs, traces, audits.
- **Co-located workloads:** processes on the same node, other tenants, workers in the same pool, downstream pipelines.

### 3.1. Reference architecture

```mermaid
flowchart TD
    U["Client / user"] --> API["Public API: Authn + Authz + Quota"]
    API --> QIN[("Quarantine Object Store")]
    API --> JOB[("Job DB + Audit/Outbox")]
    JOB --> B["Authenticated Queue"]
    B --> D["Dispatcher / Scheduler"]
    D --> CTRL["Trusted Worker Control Plane"]
    CTRL --> W["Ephemeral Isolated Worker"]
    W --> IN["Scoped Read: input artifact"]
    W --> OUT["Scoped Write: temporary output"]
    QIN --> IN
    OUT --> VAL["Independent Output Validator"]
    VAL --> PUB[("Approved Result Store")]
    VAL --> JOB
    JOB --> API
    API --> U
```

**Trust boundary warning:** the dispatcher/scheduler, IAM systems, and output validator reside in a higher-trust domain than the worker processing malicious data. The worker must never hold privileges to **edit job definitions, grant itself capabilities, launch privileged Pods, or self-publish output**.

### 3.2. Boundary map

| Boundary | Data crossing | Decision to verify |
|---|---|---|
| Client -> API | File, action, options | User authorized, valid input, tenant/quota |
| API -> Quarantine | Untrusted file | Private storage, size, checksum, classification |
| API -> Job DB/queue | Job metadata | Server-derived actor/scope; never trust client claims |
| Queue -> Dispatcher | Job ID or event | Producer identity, event type, schema, idempotency |
| Dispatcher -> Worker | Artifact, runtime profile, and capability | Correct job, tenant, expiration, processing type, image |
| Worker -> Storage/network | Input read, output write | Least privilege, egress allowlist or no egress |
| Worker -> Validator | Untrusted artifact/output | Content validation, size, filename, schema, required scanning |
| Validator -> Public result | Verified outcome | Within tenant, permitted output type and policy |
| Telemetry -> Monitoring | Logs/traces and statuses | No raw tokens, data minimization, audited outcome |

## 4. Threat model: assume the worker is compromised

Review an isolated worker assuming **code inside the worker can execute arbitrary actions within its granted permissions**. This models both exploited parsers and adversarial plugins/code.

| Threat | Possible exploitation | Consequence | Priority control |
|---|---|---|---|
| **Privilege escalation** | Privileged container, host mounts, kernel bugs | Node or control-plane takeover | Sandbox profiles, non-root, no `privileged`, runtime/host patching |
| **Credential theft** | Worker reads tokens from env, files, metadata | Calls APIs outside job scope | Omit unneeded secrets, bound capability TTL/scope, block metadata |
| **Cross-tenant data leak** | Worker reads shared buckets, DBs, or wide caches | Other tenants' data exposed | Job-level storage capabilities, tenant isolation, validate outputs |
| **Network exfiltration/SSRF** | File tricks parser into fetching internal/Internet URLs | Data exfiltration or network scanning | Egress deny/allowlist, DNS controls, distrust arbitrary URLs |
| **Resource exhaustion** | Archive bombs, infinite loops, forks, allocations | Exhausts CPU/RAM/disk/PIDs, impacts peers | Resource limits, timeouts, quotas, concurrency caps, cleanup |
| **Output poisoning** | Worker emits HTML/scripts or spoofed file types | XSS, downstream code execution, data spread | Output schemas, sanitizers/validators, content disposition |
| **Log/telemetry leak** | Dumping bodies, stack traces, env, or tokens | Credentials/PII surface in observability | Structured allowlists, scrubbing, narrow read access |
| **Message replay/forgery** | Replayed jobs or tampered metadata | Extra or out-of-scope execution | Producer authn, signed/bound job references, idempotency |
| **Persistence** | Implanting code into images, volumes, or caches | Affects subsequent jobs | Ephemeral instances, immutable images, volume scrubbing, provenance |
| **Lateral movement** | Worker calls internal services or runtime sockets | Compromises sibling services | Namespace/network/IAM isolation; never mount container sockets |

### 4.1. Core point of the threat model

Do not ask only "can the worker get hacked?" Ask **what it can do after being hacked**, *and whether the system re-verifies everything it outputs*. For adversarial code, never substitute "the plugin only uses our provided API" for real syscall, storage, network, and credential restrictions.

## 5. Privilege limits: job capabilities instead of broad service accounts

Least privilege in an isolated worker means **right task, right data, right duration**. Distinguish:

1. **User authorization:** the user is permitted to request file conversion or data export.
2. **Dispatcher authorization:** the orchestrator is permitted to provision an execution environment under a given policy.
3. **Worker authorization:** the worker may read artifact A, write artifact B, and complete **job J**, with no right to select another job or tenant.
4. **Result publication authorization:** only a trusted component may publish the file after verification.

A worker can receive a **scoped capability** such as an internal token, single-object signed URL, conditional identity, or authenticated-proxy handle. **Capabilities are not harmless by default**: if bearer-based, anyone stealing one can exercise its permissions until expiration, requiring channel security, short TTLs, narrow scope, and abuse controls.

### 5.1. Illustrative job envelope

```json
{
  "schema_version": 1,
  "job_id": "job-7c3d",
  "job_type": "pdf.render.preview",
  "tenant_id": "tenant-alpha",
  "submitted_by": "user:17",
  "input_object_id": "quarantine/artifact-108",
  "output_object_id": "temp/job-7c3d/result",
  "input_digest": "sha256:<digest>",
  "policy_profile": "untrusted-document-v3",
  "expires_at": "2026-12-03T05:30:00Z",
  "max_output_bytes": 10485760,
  "correlation_id": "corr-82a1",
  "attempt": 1
}
```

**This is an illustrative data contract, not authentication proof.** `tenant_id` or `submitted_by` inside JSON holds no intrinsic authority. The dispatcher must load jobs from an authoritative store, authenticate producers, verify job state/ownership, and grant capabilities only after policy checks pass.

### 5.2. Privileges that must stay out of adversarial-input workers

- Kubernetes admin tokens, `cluster-admin`, or arbitrary Pod-creation permissions.
- Long-lived credentials capable of reading entire cloud buckets or accounts.
- Production database access when the task requires only a single file.
- Unrelated CI/CD, secret manager, or IAM tokens.
- Docker/containerd sockets, `hostPID`, `hostPath`, arbitrary filesystem mounts.
- Broad network egress, especially toward metadata services, control planes, and management networks.
- Direct write access to public artifact zones or audit stores.

If a worker genuinely needs a sensitive action, mediate it via a **dedicated policy-enforcing intermediary service** or trusted orchestration workflow rather than handing broad credentials to the sandbox.

## 6. Process, kernel, and OS isolation

Isolated workers may use processes, containers, specialized sandboxes, VMs, or microVMs. The choice must match the trust level of executing code.

### 6.1. Isolation tiers by risk

| Input/workload | Notable risks | Isolation direction to evaluate |
|---|---|---|
| Internal jobs running tested app code | Logic bugs, data-triggered DoS | Dedicated process/container + quotas + minimal IAM |
| Parsers handling customer files | Parser exploits, file bombs, URL fetches | Hardened sandbox/container; restricted FS/network; consider dedicated nodes |
| Signed partner plugins with limited trust | Third-party code, supply chain | Strongly profiled sandbox; evaluate VM/microVM, egress, scoped tokens |
| Arbitrary user-supplied code | Intentional adversarial acts, kernel attacks, side channels | VM/microVM or strong isolation runtime per threat model; node/tenant separation |
| Highly sensitive data requiring strict isolation | Cross-tenant leaks, host compromise | Risk-appropriate dedicated/isolated environments, cryptographic and independent verification |

**This table carries no absolute guarantees.** MicroVMs, for example, reduce host-kernel sharing risks yet still depend on securing the hypervisor, device emulation, shared services, images, and control plane. Isolation assumptions must be tested and kept current with the real platform.

### 6.2. OS/runtime hardening measures

- Run **non-root** and block privilege escalation where supported by the runtime.
- Strip Linux capabilities down to essentials; typically start by **dropping all**.
- Use **seccomp** to restrict syscalls; consider AppArmor/SELinux or equivalent sandboxing.
- Never enable `privileged`; avoid mounting host filesystems, container runtime sockets, or devices unless explicitly approved.
- Isolate PID/user/mount/network namespaces per runtime capabilities; avoid `hostNetwork`/`hostPID`.
- Permit filesystem writes only in bounded temporary workspaces with quotas.
- Use minimal images, pinned versions, and verified build/update provenance.
- Destroy instances after each job or fixed job count; never leave environments running indefinitely with leftover state.

**Running non-root is not a complete sandbox.** A non-root process can still read every file accessible to its UID, abuse assigned credentials, or exfiltrate data over permitted egress.

## 7. Filesystem: read-only input, controlled output, bounded temp space

A document-conversion worker rarely needs visibility into the application directory or an entire tenant bucket. Minimal layout:

```text
/input/
  document.bin            # read-only, checksum recorded in job
/work/
  ...                     # temporary writable space, size-capped
/output/
  result.bin              # single bounded output area

Never mount:
  host filesystem
  ~/.aws, kubeconfig, unnecessary service account tokens
  other tenants' data directories
  control-plane logs and secrets
```

### 7.1. File-based attack vectors

| Threat | Mitigation |
|---|---|
| Path traversal: `../../...` | Never treat client filenames as raw paths; canonicalize, confine to directory, block symlink escapes |
| Archives with symlinks/hardlinks | Inspect entry paths and link targets before extraction; forbid writes outside workspace |
| Zip bombs / decompression bombs | Cap extracted bytes, file count, nesting depth, compression ratio, and duration |
| Magic bytes mismatching extension | Verify actual content/format appropriately; distrust client extensions or MIME types |
| Writing executables instead of previews | Output validator enforcing allowed types/extensions/`Content-Type`/`Content-Disposition` |
| Filesystem exhaustion | Ephemeral storage quotas, inode/file caps, cleanup |
| Cross-job leftover data | Ephemeral workspaces, isolated volumes, verified lifecycle deletion |
| Swapping input mid-processing | Immutable object versions, digests, or job-bound snapshots |

If the worker invokes third-party CLI tools, never concatenate inputs into shell commands. Use argument-array execution APIs with sanitized environments and prevent parsers from choosing arbitrary output paths.

### 7.2. Normalize artifact identities

Files should use server-generated internal IDs or object versions rather than user-supplied `filename` strings directly. Quarantine inputs should reference **a single object with verified owner, size, digest, and tenant**. If signed URLs are used, bind them to exact objects, operations, short TTLs, and channels; never log credential-bearing URLs.

## 8. Network: default-deny egress wherever possible

A PDF-rendering worker likely needs zero outbound Internet access. Broad network egress lets an exploited parser or adversarial code:

- Exfiltrate data to external endpoints.
- Probe internal services, control planes, or cloud metadata endpoints.
- Perform SSRF using URLs embedded in documents.
- Scan networks or tunnel data over DNS.
- Fetch unapproved updates or plugins.

**Secure default:** if a task does not require networking, **provide no network**. If required, restrict to approved endpoints/ports/protocols, routing through an authenticated policy-enforcing egress proxy where appropriate.

### 8.1. Verification checklist

1. Can the worker reach `localhost`, node IPs, metadata services, or internal networks?
2. Can URLs with HTTP redirects pivot to private/internal IP ranges after initial validation?
3. Can DNS resolution, CNAMEs, or DNS rebinding change the effective destination?
4. Is direct outbound DNS allowed, and could DNS act as an exfiltration channel?
5. Can required vendor connections work without granting open Internet egress?
6. Is network isolation **enforced by infrastructure**, or merely a convention ("workers shouldn't call that URL")?
7. When the egress proxy fails, does the worker have an uncontrolled fallback path?

Never base SSRF defense solely on a regex blocking `127.0.0.1`. Defend across **resolved target IPs, redirects, DNS, and network policies**, especially when workloads process user-supplied URLs.

### 8.2. Limitations of NetworkPolicy

In Kubernetes, standard `NetworkPolicy` primarily governs L3/L4 (IP/port) connectivity and relies on a supporting CNI plugin. It is **not a complete defense against malicious HTTP URLs, DNS rebinding, or L7 egress abuse**. Verify actual CNI behavior, DNS rules, node/metadata reachability, real network paths, and use service meshes/egress gateways where warranted.

## 9. Resource controls: isolated workers are also an availability boundary

A tiny file can expand into gigabytes, spawn endless objects, or trap a parser in loops. Bound:

| Resource | Policy |
|---|---|
| CPU | CPU limits/quotas, CPU time or per-job deadlines |
| Memory | Hard limits, OOM monitoring, cleanup on breach |
| Wall-clock time | Job deadlines; terminate worker and record failure state |
| Processes/threads/PIDs | PID limits preventing fork bombs from impacting the host |
| File descriptors | Limits on open sockets, handles, and files |
| Ephemeral storage | Size, inode, file-count, and output-size limits |
| Network | Zero egress or strict endpoint, bandwidth, and rate caps |
| Queues | Per-tenant job quotas, queue depth limits, and concurrency caps |
| Output | Max file count, byte size, and allowed formats preventing oversized responses |

### 9.1. Quotas by tenant and job type

One abusive job must not starve the entire worker pool:

- Cap active and queued jobs per tenant or principal.
- Separate untrusted-job pools from control-plane or critical workload pools.
- Apply backpressure when queues fill rather than spawning unbounded sandbox instances.
- Set retry budgets and exponential backoff; **never retry infinitely** on malformed files that deterministically crash parsers.
- Monitor CPU, memory, OOMs, timeouts, disk, and queue lag by job type without introducing unbounded metric label cardinality.

If a platform cannot enforce a specific resource limit, never document that limit as guaranteed; test empirically and layer complementary caps.

## 10. Illustrative Kubernetes worker configuration

A Pod can be hardened across multiple layers. The example below illustrates **configuration concepts**, not a complete production-ready manifest:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: isolated-render-job-demo
  namespace: document-worker
spec:
  ttlSecondsAfterFinished: 1800
  backoffLimit: 0
  activeDeadlineSeconds: 120
  template:
    spec:
      restartPolicy: Never
      automountServiceAccountToken: false
      # Assign a dedicated minimal-privilege serviceAccountName if needed.
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: renderer
          image: registry.example.invalid/renderer@sha256:REPLACE_WITH_REAL_DIGEST
          imagePullPolicy: IfNotPresent
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          resources:
            requests:
              cpu: "100m"
              memory: "128Mi"
              ephemeral-storage: "128Mi"
            limits:
              cpu: "1"
              memory: "512Mi"
              ephemeral-storage: "512Mi"
          volumeMounts:
            - name: work
              mountPath: /work
      volumes:
        - name: work
          emptyDir:
            sizeLimit: "512Mi"
```

**Important caveats on this example:**

- The image digest is a placeholder and must be replaced with a provenance-verified trusted artifact; ensure the app can write only to designated writable paths when rootfs is read-only.
- The Job manifest **does not establish network isolation by itself**; pair with verified NetworkPolicies/CNI/egress controls, namespace boundaries, and scheduler policies.
- `automountServiceAccountToken: false` prevents default token mounting, yet does not block metadata services or credentials injected elsewhere.
- This snippet does not implement input/output permissions, tenant/job capability checks, guaranteed container-escape prevention, or PID limits across all platforms.
- `emptyDir` bounds configured volume size yet still requires evaluating node ephemeral-storage pressure and data cleanup lifecycles.
- `ttlSecondsAfterFinished` cleans up Kubernetes Job objects via the controller; it does not verify that every store, log, or backup copy is erased.
- For adversarial code or strict tenant isolation, **Pod hardening alone may be insufficient**; consider sandbox runtimes/VMs, dedicated worker nodes, and additional infrastructure layers.

### 10.1. Separating workers from orchestration

Only the **Dispatcher** holds permission to ask the scheduler to spawn workers, grant scopes/resources, and update job statuses. Workers do not need tokens to create Deployments/Pods or edit NetworkPolicies. If a workflow legitimately requires Kubernetes API actions, route through a controlled intermediary service rather than mounting broad cluster tokens into untrusted-input processors.

## 11. Queues, job lifecycle, and command authenticity

Even a tightly sandboxed worker receiving forged jobs can cause unauthorized actions within its granted scope. Therefore, queue flows require:

1. **Producer authentication:** which services may enqueue this job type?
2. **Authorization:** does the user genuinely hold permissions on the input/resource?
3. **Durable job state:** job ID, tenant, processing type, version, TTL, status.
4. **Schema validation:** distrust raw message fields, especially file paths, network URLs, and output locations.
5. **Idempotency:** commands execute no more than permitted by contract.
6. **Leases/claims:** prevent multiple workers from concurrently running the same job unless designed for it.
7. **Outcomes/audit:** distinguish submitted, started, completed, failed, cancelled, and published states.

### 11.1. State machine

```mermaid
stateDiagram-v2
    [*] --> SUBMITTED
    SUBMITTED --> VALIDATED: Authn/Authz + Quota
    SUBMITTED --> REJECTED: Invalid / Denied
    VALIDATED --> QUEUED: Durable job recorded
    QUEUED --> RUNNING: Scoped lease issued
    RUNNING --> VALIDATING_OUTPUT: Worker completed processing
    RUNNING --> FAILED: Timeout / Crash / Policy failure
    RUNNING --> CANCEL_PENDING: Cancel requested
    CANCEL_PENDING --> CANCELLED: Worker stopped + state reconciled
    VALIDATING_OUTPUT --> COMPLETED: Validator accepts
    VALIDATING_OUTPUT --> REJECTED_OUTPUT: Unsafe / Invalid artifact
    FAILED --> QUEUED: Retry within policy
    COMPLETED --> [*]
    REJECTED --> [*]
    REJECTED_OUTPUT --> [*]
    CANCELLED --> [*]
```

This diagram is **illustrative** and does not replace specific business state machines. Notably, `worker exits with code 0` proves neither that the output is safe nor that it was published to the right tenant.

### 11.2. Retries and duplicate handling

Queues may deliver the same message multiple times; a worker might write output and crash before acking. Ensure:

- Idempotency keyed on **job ID + operation + input digest/version**, bound to tenant and parameters.
- Output locations or publication records assigned by the dispatcher; prevent workers from overwriting another job's artifacts.
- Conditional updates checking job version/lease epoch to block stale workers from mutating state after lease expiration.
- Retry budgets separating transient errors from permanent bad-input failures.
- Never assume a lone `event_id` guarantees no duplicate side effects if the same command can emit fresh event IDs.

## 12. Authorization must not remain frozen indefinitely after enqueueing

Jobs can wait minutes or hours in queues. Meanwhile, users can be locked, roles revoked, inputs deleted, or policies updated. Define upfront:

| Job type | Retention of initial grant | Conditions to weigh |
|---|---|---|
| Public image resizing, low-risk data | May proceed under TTL-bounded grant | Input/output and quotas verified |
| Rendering sensitive documents | Re-check access rights and expiry prior to publication | Tenant status, document revocation, expired shares |
| Bulk personal data exports | Typically requires evaluating current permissions and data policy at execution/publication | Scope, volume, purpose, retention, audit |
| Running external code | Never inherit broad user privileges | Independent sandbox, zero raw credentials |
| Deletion or monetary/privilege changes | Requires current state and permissions valid per policy | Never commit after revocation or invalid transitions |

There is no rule that "every job must re-authorize at every line of code." However, **grant scope and lifetime must be explicit**, sensitive actions must verify sufficiently fresh authority, and workers must never treat old grants as perpetual.

## 13. Pseudocode: API creating jobs and Dispatcher issuing capabilities

The following illustrates **two separated trust roles**. The API owns user authorization; the dispatcher issues scoped worker runs. Workers receive only pre-selected inputs.

### 13.1. Accepting requests and persisting jobs safely

```typescript
// Pseudocode: domain/identity/storage helpers require real implementation.
async function submitPreview(
  principal: VerifiedPrincipal,
  input: { artifactId: string; idempotencyKey: string }
) {
  const artifact = await artifactStore.findByTenant({
    artifactId: input.artifactId,
    tenantId: principal.tenantId
  });
  if (!artifact) return forbidden();

  const decision = await policy.evaluate({
    subject: principal,
    action: "document.preview.create",
    resource: artifact
  });
  if (decision.effect !== "Permit") {
    return decision.effect === "Deny"
      ? forbidden()
      : serviceUnavailable();
  }

  const validated = validateUntrustedArtifactMetadata(artifact);
  const commandKey = scopedIdempotencyKey(
    principal, validated, input.idempotencyKey
  );

  const job = await jobDb.transaction(async (tx) => {
    const previous = await tx.jobs.findByCommandKey(commandKey);
    if (previous) return previous;

    const created = await tx.jobs.insert({
      tenantId: principal.tenantId,
      actorId: principal.id,
      operation: "document.preview.create",
      inputObjectId: validated.objectId,
      inputVersion: validated.version,
      inputDigest: validated.digest,
      policyProfile: "untrusted-document-v3",
      state: "QUEUED",
      expiresAt: computeLimitedExpiry()
    });
    await tx.outbox.insert({
      eventType: "document.preview.queued",
      jobId: created.id,
      tenantId: principal.tenantId
    });
    return created;
  });

  return accepted({ jobId: job.id, state: "QUEUED" });
}
```

**This pseudocode is not standalone.** Production code needs unique constraints and transaction isolation for idempotency, size/digest/quota validation, stateful authorization, auditing, and anti-forgery guards. Filenames, tenant values, or client-supplied IDs must never grant permissions without authoritative checks.

### 13.2. Issuing per-job grants instead of passing API tokens to workers

```typescript
async function dispatchJob(
  dispatcher: TrustedDispatcher,
  jobId: string
) {
  const job = await jobDb.claimQueuedJobWithLease(jobId);
  if (!job) return;

  await requireDispatcherCanRun(dispatcher, job.policyProfile);
  await requireJobStillEligible(job);  // TTL, quota, revocation as needed

  const readGrant = await storage.issueScopedReadGrant({
    objectId: job.inputObjectId,
    objectVersion: job.inputVersion,
    tenantId: job.tenantId,
    expiresAt: shortExpiry()
  });
  const writeGrant = await storage.issueScopedWriteGrant({
    objectId: approvedTempOutputPath(job.id),
    tenantId: job.tenantId,
    maxBytes: maxOutputFor(job.policyProfile),
    expiresAt: shortExpiry()
  });

  await runtime.launchIsolatedInstance({
    imageDigest: trustedImageFor(job.policyProfile),
    profile: job.policyProfile,
    jobId: job.id,
    leaseEpoch: job.leaseEpoch,
    inputGrant: readGrant,
    outputGrant: writeGrant,
    noGeneralCloudCredentials: true
  });
}
```

Issuing object-scoped read/write grants does not replace runtime and network hardening. If capabilities are bearer tokens or presigned URLs, keep them out of logs, error reports, and uncontrolled environment copies; consider one-time delivery channels or sidecar/proxy mediation per threat model.

### 13.3. Output validation principle

```typescript
async function completePreview(
  trustedValidator: TrustedValidator,
  jobId: string,
  workerReport: UntrustedWorkerReport
) {
  const job = await jobDb.load(jobId);
  requireValidLeaseAndProducer(job, workerReport);
  const output = await tempStore.readForJob(job.id);

  // Re-read from trusted store and validate output before publishing.
  await validateOutputAgainstContract(output, {
    expectedType: "image/png",
    maxBytes: 10_485_760,
    maxFiles: 1
  });
  await ensurePublicationStillAuthorized(job);

  await publishThroughTrustedService({
    tenantId: job.tenantId,
    jobId: job.id,
    artifact: output
  });
  await recordVerifiedCompletion(job);
}
```

Worker reports are **claims**, not verified outcomes. Publication, state transitions, and required audits must be idempotent and resilient to partial failures and races; the example above merely illustrates the control boundary.

## 14. Sandbox output is still untrusted data

A frequent architectural mistake is trusting worker output because "our own code generated it." When workers process malicious inputs and can be exploited, outputs can attempt to:

- Write outside granted paths.
- Return HTML/JS when an image was expected, creating XSS risks.
- Inject paths or metadata triggering downstream SSRF.
- Include another tenant's data if read permissions were abused.
- Embed sensitive data inside filenames, exceptions, or thumbnails.
- Emit massive byte streams to overwhelm validators and storage.

### 14.1. Output verification layers

| Layer | Check |
|---|---|
| Identity/provenance | Output matches exact job, lease, and runtime source |
| Size/count | Within max bytes, file count, dimensions, page count |
| Format | Magic bytes, safe decoder, actual MIME type, schema |
| Content | Strip sensitive metadata where needed, scan per policy, forbid active content |
| Storage | Private paths, tenant scoping, prevent overwriting other objects |
| Publication | Re-authorize if required by policy; enforce proper `Content-Type` and `Content-Disposition` |
| Audit | Log published/failed outcomes; never treat exit code `0` as sole proof |

Depending on goals, use a **separate validator in another privilege domain** or re-encode output (*decode -> transform -> encode*) using vetted libraries. Note that validators also handle untrusted data: they require their own resource limits and defense in depth.

## 15. Temporary data and privacy across jobs

Workers executing sequential jobs can leave behind:

- Temp files, parser caches, browser/font caches, thumbnails, hidden artifacts.
- Memory and swap remnants; unzeroed keys/tokens.
- Logs and crash dumps containing decrypted payloads.
- Queue messages, environment variables, or global runtime state.
- Sockets or child processes surviving past job completion.

For sensitive data or adversarial code, **ephemeral workers per job** provide cleaner boundaries than long-lived process reuse. When pooling workers, prove state resets and tenant isolation thoroughly.

**Deleting a workspace does not automatically achieve secure deletion on all storage media.** Volume snapshots, backups, logs, overlay filesystems, and cloud providers may retain copies; apply lifecycle/retention policies, encryption, and deletion terms matching data classification.

### 15.1. Tenant isolation strategies

| Strategy | Advantage | Risks to verify |
|---|---|---|
| One worker per job | Eliminates residual state, simplifies scoping | Startup overhead, managing job volume |
| Shared pool running sequentially | Resource efficiency | Cross-tenant state leaks, lingering credentials |
| Dedicated pools or nodes per tenant | Better resource isolation | Still requires sandboxing, resource/policy controls, higher ops complexity |
| Dedicated VM/microVM per job/tenant | Stronger boundary for high-risk code | Cost; image, hypervisor, and network controls remain mandatory |

Never assert "namespace separation isolates adversarial tenants" without threat-modeling the host kernel, control plane, and shared services.

## 16. Securing the control plane, scheduler, and worker images

A worker runtime can be tightly locked down, yet a flawed control plane still introduces grave risk.

### 16.1. Trusted orchestration

- Only the dispatcher may spawn worker runtimes, select profiles, and assign storage permissions.
- Callers must never specify `privileged=true`, custom service accounts, or `hostPath` mounts via payloads.
- Maintain versioned `job_type -> trusted image digest + policy profile` mappings.
- Review and audit every change to images, sandbox profiles, egress rules, and IAM.
- Cap active instances per tenant and job type.
- Terminate/destroy environments upon deadline expiration or policy violations.
- Separately audit operations that alter profiles or relax sandbox protections.

### 16.2. Worker image supply chain

Workers rely on complex parser libraries with high vulnerability rates. Ensure:

1. Pin image/dependency versions and verify provenance appropriately.
2. Build minimal images without shipping compilers or debugging tools unnecessarily.
3. Scan and patch vulnerabilities; avoid running stale code indefinitely for queued backlogs.
4. Block workers from downloading external plugins or binaries outside approved locations.
5. Secure repositories, enforce least-privilege CI, and gate production promotions.
6. Rehearse image upgrades against legacy inputs, output validators, and sandbox policies.

A "signed image" only proves a signing authority approved an artifact under a process; it **does not prove the code is vulnerability-free**. Keep runtime privileges minimal even for trusted images.

## 17. Auditing and observability without creating data leaks

When workers handle untrusted files or code, dumping full inputs, outputs, or exceptions into telemetry creates a **secondary exfiltration channel**, even when network egress is blocked.

### 17.1. Minimal event schema

```json
{
  "event_name": "isolated_worker.job.finished",
  "job_id": "job-7c3d",
  "tenant_ref": "tenant-alpha",
  "worker_profile": "untrusted-document-v3",
  "image_version": "renderer-v5",
  "attempt": 1,
  "outcome": "VALIDATION_FAILED",
  "duration_bucket": "10-30s",
  "input_size_bucket": "1-5MiB",
  "error_code": "OUTPUT_FORMAT_MISMATCH",
  "correlation_id": "corr-82a1"
}
```

This illustrative event omits raw files, bearer-bearing URLs, stack traces containing user data, and document contents. Where warranted, keep actor/tenant details in narrower-access audit streams rather than general operational telemetry.

### 17.2. Critical signals

| Signal | Investigative value |
|---|---|
| Job accept/deny/rate limit | Who requested what on which artifact under which policy |
| Launch/sandbox profile | Which profile, image, and lease a job ran with |
| Resource limit hits | OOM, CPU timeouts, disk quotas, PID exhaustion |
| Egress denials | Worker attempting to contact unapproved destinations |
| Output validation failures | Artifact breaching contract or showing malicious signs |
| Retries/duplicates/lease conflicts | Duplicate processing or stale worker activity |
| Job state mismatches | Worker reporting completion despite invalid state/lease |
| Policy/config changes | Who modified sandbox, capability scopes, or quotas |
| Cleanup failures | Runtimes, volumes, or artifacts left uncleaned post-job |

Avoid putting raw user IDs, job IDs, or filenames into metric labels that create unbounded cardinality; keep them in protected logs/audits and use aggregated metric labels.

## 18. Failure behavior: prioritize safety, never report false success

Isolated workers also serve as a **resilience** pattern by isolating parser crashes from APIs. Yet faulty retry or failover logic introduces new security failures.

| Failure | Avoid | Recommended handling |
|---|---|---|
| Worker crash | API reporting "preview created" | Record `FAILED`/`RETRYABLE` and expose status queries |
| Sandbox timeout | Extending deadlines indefinitely | Terminate process, revoke lease, clean up, update quota |
| Queue redelivery | Re-running job and duplicating side effects | Idempotency and version/lease-checked claims |
| Input deleted after enqueue | Worker reading arbitrary unverified copies | Re-validate input/version and policy |
| Output validator outage | Publishing unvalidated files | Do not publish; remain pending/failed |
| Storage capability expired | Issuing broad indefinite grants | Verify job eligibility, issue fresh bounded grant |
| Dispatcher unreachable | Worker elevating rights or switching tenants | Retain narrow bounds; fail safely without authority |
| Egress blocked | Disabling NetworkPolicy "to make it work" | Identify true dependency, approve minimal egress |
| Cleanup failure | Reusing dirty workspaces | Quarantine instance, alert, withhold new jobs |
| Control plane failure | Falling back to privileged Pods | Pause high-risk job types; restore trusted infra |

### 18.1. Distinguishing outcomes

- `SUBMITTED`: client submitted request; policy checks may not have passed yet.
- `QUEUED`: job durably recorded, awaiting execution.
- `RUNNING`: dispatcher issued lease and runtime started.
- `PROCESSED`: worker emitted output; safety not yet verified.
- `VALIDATED`: output passed contract checks.
- `PUBLISHED`: artifact published within exact permitted scope.
- `FAILED/CANCELLED/EXPIRED`: errored, cancelled, or timed out; verify whether temporary side effects occurred.

**HTTP 202 Accepted is not proof of successful processing.** Users and investigators need visibility into actual outcomes, especially for sensitive data or irreversible effects.

## 19. Practical scenario: multi-tenant thumbnail generation service

**Context:** A recruitment platform serving multiple companies accepts candidate-uploaded PDFs and images. The API generates thumbnails/previews using a third-party library. Engineering wants to scale quickly via a shared worker pool. Currently, workers run with a service account able to read the entire bucket, use the default network, mount a shared temp volume, and write outputs straight into a public bucket.

### 19.1. Assessment of initial architecture

| Issue | Impact |
|---|---|
| Bucket-wide read access | Compromised worker can read other tenants' candidate files |
| Shared temp volume | Residual data leaks across jobs and tenants |
| Unrestricted outbound network | Exploited parser can exfiltrate data or trigger SSRF |
| Direct public output bucket | Compromised worker can publish arbitrary malicious files |
| No decompression size caps | Tiny files can cause disk/memory exhaustion |
| Passing raw tokens/user metadata | Raises credential exposure and confused identity risks |
| Missing output validator | Spoofed thumbnails containing active content get published |
| No job leases/idempotency | Retries duplicate artifacts or stale workers overwrite results |
| Logging raw exceptions | Sensitive candidate data leaks into dashboards/alerts |

### 19.2. Proposed design

```mermaid
flowchart LR
    C["Client"] --> A["API: authn/authz/quota"]
    A --> Q[("Private quarantine")]
    A --> J[("Job + Audit DB")]
    J --> MQ["Verified Queue"]
    MQ --> D["Trusted Dispatcher"]
    D --> W["Ephemeral Worker / Tight Sandbox"]
    Q --> RO["Read-only one-artifact grant"]
    RO --> W
    W --> TMP[("Temporary private output")]
    TMP --> V["Independent Validator"]
    V --> PUB[("Tenant-scoped private results")]
    PUB --> DL["Authorized Download API"]
    DL --> C
```

Specific requirements:

1. API authenticates users and authorizes artifact access within the verified tenant; never trust client-sent `tenant_id`.
2. Inputs are stored privately with server-assigned object IDs, versions, and digests; no public URLs.
3. Dispatcher selects `untrusted-document-v3` from trusted configuration, never from caller-supplied fields.
4. Each sandbox receives short-lived permissions strictly to read one artifact and write one temp output.
5. Egress is denied except for explicitly approved dependencies; zero cloud admin tokens, container sockets, or host mounts.
6. CPU/memory/disk/PID/deadlines are capped, with per-tenant quotas preventing flooding.
7. Workers cannot publish; an independent validator verifies output before a trusted service publishes.
8. Audit actor, job, tenant, input/output references, status, and safe reason codes.
9. Clean up runtimes/volumes on finish, monitor cleanup failures, and never reuse uncleaned workspaces.
10. For adversarial code or highly sensitive data, evaluate pool/node separation or VMs/microVMs.

### 19.3. Recording isolation choices as an architectural decision

An Architecture Decision Record (ADR) may state:

```text
Decision: Render untrusted documents in ephemeral isolated workers.

Assets:
  - Private applicant documents
  - Tenant isolation
  - Platform secrets and control plane

Threat model:
  - Malformed file exploits parser
  - File/resource bomb
  - Network exfiltration and SSRF
  - Stale job replay or poisoned output

Security invariants:
  - Worker can read exactly the authorized input artifact.
  - Worker cannot read tenant B or platform secrets.
  - Worker cannot reach control plane or unrestricted Internet.
  - Worker cannot publish result without validation.
  - Resource use bounded per job and tenant.

Chosen controls:
  - Ephemeral sandbox profile and least privilege
  - Private scoped object access
  - No-general-egress network policy
  - Resource quota and deadline
  - Independent output validation
  - Job state/idempotency/audit

Evidence:
  - Negative network and storage tests
  - Resource exhaustion tests
  - Retry/lease/cleanup tests
  - Tenant isolation tests

Residual risks:
  - Runtime/kernel/hypervisor vulnerabilities
  - Supply-chain compromise of renderer image
  - Side channels and incorrect policy configuration

Review owner: Security + Platform + Document team
```

Real decisions must specify **runtime/CNI versions, policies, tenant profiles, resource limits, and operational owners**, and be revisited whenever parser libraries or credential distribution change.

## 20. Pre-deployment testing matrix

| Test case | Condition | Expected outcome |
|---|---|---|
| Valid user | Tenant A requests preview of file A | Job succeeds; output readable solely by tenant A |
| Lacking permission | User lacks permission to preview artifact | Job is neither created nor executed |
| Forged tenant | Client passes `tenant_id=B` in payload | Does not override tenant from verified principal |
| Cross-tenant input | Job A references object B | Dispatcher/worker storage denies access |
| Cross-tenant output | Worker tries writing to result path B | Storage/validator denies write |
| Expired capability | Worker uses grant past TTL | Access denied |
| Capability scope | Grant for reading A tries reading B | Denied |
| Service account token | Worker attempts to read K8s service account token | No token mounted contrary to policy |
| Metadata endpoint | Worker connects to cloud metadata IP | Blocked by network/IAM as designed |
| Internet egress | Worker contacts endpoint outside allowlist | Denied with appropriate security signal |
| SSRF redirect | File directs fetch toward internal network via redirect | Internal network unreachable |
| DNS abuse | URL/hostname changes resolution dynamically | Destination controlled; DNS exfiltration prevented |
| Host path | Worker reads host FS or runtime socket | Unmounted / permission denied |
| Privilege escalation | Attempt to elevate UID or capabilities | Blocked by runtime policy |
| Kernel isolation | Verify profile/patches/runtime and run drills | No known misconfigurations; residual risks documented |
| CPU exhaustion | File triggers long/infinite loop | Job times out without affecting control plane |
| Memory exhaustion | Parser allocates past limit | Worker capped/killed without exhausting node |
| Disk exhaustion | Archive expands past quota | Extraction halted safely |
| PID/fork bomb | Input or plugin spawns many processes | PID/cgroup quota enforced |
| File count bomb | Archive creates excessive file count | Blocked before inode exhaustion |
| Path traversal | Archive holds paths escaping `/work` | No reads/writes outside workspace |
| Symlink escape | Archive creates symlink into secret paths | Cannot read outside sandbox policy |
| Output type spoof | Worker emits HTML instead of PNG | Validator rejects; nothing published |
| Output size | Worker emits oversized file | Not published; artifact cleaned up |
| Job replay | Broker delivers identical message twice | No duplicate contract effects or double publication |
| Stale worker | Lease expires before old worker reports done | State update rejected via epoch/version check |
| Queue outage | Dispatcher cannot claim jobs | Jobs remain durable, bounded retries |
| Worker crash | Runtime dies after writing temp output | No false completion; cleanup/reconciled |
| Validator outage | Output cannot be validated | Unpublished; accurate pending/error status |
| Job cancel | User cancels mid-run | Lease revoked/worker killed per policy; accurate outcome |
| Role revoked | Permission removed while job queued | Handled per defined re-authorization policy |
| Multi-tenant pool | Job A then B on shared worker pool | Zero leftover files/secrets from A visible to B |
| Secrets in logs | Synthetic marker token inside input/errors | Absent from logs, traces, and alerts outside scope |
| Audit | Worker finishes sensitive job | Event records actor/job/tenant/outcome and publish proof |
| Image integrity | Invalid image digest/supply chain | Scheduler refuses unapproved image |
| Policy drift | Sandbox profile broadened | Detected by review/CI/policy guards |
| Burst load | One tenant floods large jobs | Quotas/backpressure preserve capacity for others |
| Recovery | Sandbox/node dies, job replayed | No resurrected permissions, no double publish, state reconciled |

### 20.1. Testing against actual sources of evidence

An HTTP 403 response **does not prove** the worker did not already read a file earlier. Verify directly via:

- Storage access logs and real object permissions.
- Network deny logs/packet captures in an authorized test environment, not just worker self-reports.
- Cgroup/resource metrics, kill timings, and node health.
- Job DB versions/leases and artifact states.
- Validator outputs, public/private ACLs, and object metadata.
- Audit events and cleanup evidence.

For load/exhaustion tests, use **isolated environments, synthetic inputs, and strict bounds**; never run resource-exhaustion payloads in production just to verify quotas.

## 21. When is an isolated worker not enough?

Never market any setup as an "unbreakable sandbox" when these limits exist:

- **Container escape / kernel exploits:** if adversarial code shares a kernel, a kernel/runtime flaw can break out of the sandbox.
- **Side channels:** timing, shared CPU/caches, pool state, and shared hardware can leak data under certain threat models.
- **Granted access leaks:** if a worker is authorized to read a sensitive file, it can still leak it via misconfigured output or telemetry channels.
- **Control plane compromise:** attackers controlling the dispatcher or IAM can swap images and broaden profiles.
- **Supply chain:** malicious code injected into images or dependencies before jobs run.
- **Business authorization:** workers cannot replace API-level user permission and business-state checks.
- **Infrastructure misconfiguration:** CNIs failing to enforce NetworkPolicies, accidental `hostPath` mounts, or tokens leaked via env vars.
- **Data residency/privacy:** sending data to disallowed regions or vendors regardless of runtime sandboxing.

When inputs include **attacker-supplied arbitrary code**, highly sensitive data, or high-impact cross-tenant risks, consider **separate hosts/nodes/pools, VMs/microVMs, egress proxies, multi-layer resource guards, and independent reviews**. Match protection to threat models and empirical proof rather than product buzzwords.

## 22. Pre-deployment architecture checklist

- [ ] Threat model assumes workers/parsers/plugins can be compromised, defining assets, attackers, and blast radius.
- [ ] Workloads are classified (internal jobs, untrusted inputs, third-party plugins, arbitrary code) with matching runtime isolation.
- [ ] Boundaries are mapped across Client -> API -> Queue/Dispatcher -> Worker -> Validator -> Public result.
- [ ] Every job carries verified actor, tenant, input object/version/digest, operation, policy profile, TTL, and output contract.
- [ ] API authenticates users and enforces action/resource/tenant/quota limits without trusting client-declared scopes.
- [ ] Dispatcher is trusted, issuing only bounded job leases/capabilities and approved images/policies.
- [ ] Workers lack `cluster-admin`, container runtime sockets, host filesystems, long-lived secrets, and broad DB credentials.
- [ ] Runtime enforces non-root/no-privilege-escalation, minimal capabilities, syscall profiles, and platform filesystem policies.
- [ ] Inputs are read-only, outputs live in bounded temp areas, and paths are never arbitrarily client-controlled.
- [ ] Network egress defaults to deny unless needed; DNS, redirects, metadata, CNI, and service mesh enforcement are verified.
- [ ] Hard limits and monitoring cover CPU, memory, disk, PIDs, file counts, wall-clock deadlines, and concurrency.
- [ ] Queues enforce producer authentication, schema validation, idempotency, leases/versions, retry budgets, and backpressure.
- [ ] Explicit rules govern revoked permissions, deleted inputs, and policy updates while jobs await execution.
- [ ] Workers cannot self-publish outputs; validators and publication/download authorization checks are enforced.
- [ ] Outputs are validated for format, active content, size, count, metadata, and storage location.
- [ ] Worker/job/volume lifecycles enforce cleanup, detect leftovers, and never reuse uncleaned spaces.
- [ ] Images/dependencies enforce provenance, pinned versions, vulnerability patching, and block unapproved plugin downloads.
- [ ] Audits, logs, traces, and alerts omit credentials and full sensitive payloads.
- [ ] Tested against malicious inputs, cross-tenant access, config escapes, SSRF/network probes, resource bombs, and replays.
- [ ] Dispatcher/worker/validator/collector failures never elevate privileges or report false success.
- [ ] Owners, policy versions, residual limits, runbooks, and Go/No-Go criteria are approved.

## Key takeaways

**Isolated workers** confine risky execution to a bounded domain, yet **isolation cannot stop at spawning threads or containers**. Secure designs bind user permissions to scoped jobs, grant minimal capabilities, restrict filesystems/networks/CPU/RAM/time, harden queues and runtimes, validate outputs as untrusted data, and preserve accurate audits and state across retries and failures. When a worker is exploited, the system must **contain lateral spread, data leaks, privilege capture, and resource exhaustion** rather than hoping parsers, plugins, or external inputs stay harmless.
