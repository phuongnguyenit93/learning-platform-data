# Least privilege runtime: designing minimal privileges for executing applications

> **Chapter:** Architecture  
> **Lesson:** Least privilege runtime  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` — studying injection when untrusted data is interpreted as commands, queries, or executable syntax; covering SQL/NoSQL, OS commands, LDAP, XPath, templates, XSS, and prompt injection alongside parameterization, output encoding, testing, and context-aware defenses.

## Learning objectives

After this lesson, readers will be able to:

1. Distinguish **source/sink** injection prevention from **runtime least privilege** to shrink damage when one defense layer is bypassed.
2. Identify the actual privileges of **processes, users/groups, containers, pods, service accounts, cloud workloads, database roles, network identities, and tool executors**.
3. Design a **permission matrix** by task, resource, action, duration, and environment instead of granting broad permissions to an entire service.
4. Explain how Linux capabilities, namespaces, seccomp, AppArmor/SELinux, `no-new-privileges`, and filesystem permissions work together.
5. Review Docker/Kubernetes security contexts, RBAC, service-account tokens, mounts, secrets, network policies, and resource limits.
6. Constrain DB privileges, stored procedures, SQL grants, RLS, tenant scoping, and session state across connection pools.
7. Design **default-deny egress** and outbound URL controls to mitigate SSRF, XML external resource access, and network-capable tools.
8. Distinguish host privileges, cloud IAM, application authorization, and capabilities scoped to a **single request/operation**.
9. Write unit/integration/negative tests proving a principal cannot perform unauthorized actions, including across error, retry, and worker paths.
10. Plan rollouts, observability, audits, and incident response without "restoring availability" via dangerous privilege widening.

## 1. What is a least privilege runtime?

The **principle of least privilege** requires each component to hold only the privileges **necessary to complete its specific task**, within an **appropriate resource, environment, and time scope**.

"Runtime" here means the executing environment of the application: processes, containers, pods, hosts, credentials, database connections, cloud identities, and callable APIs/tools. The question is not only "is this request valid?" but also:

> If input gets interpreted as an unintended command or query, what can the running process read, write, reach over the network, or execute?

Examples:

- A service that only reads reporting tables should not hold `DROP TABLE` or superuser privileges.
- A worker processing documents in one designated bucket should not have access to all buckets.
- An HTTP handler querying a DB should not automatically carry cloud admin credentials.
- A tool running subprocesses should not run as root or a shell across the whole filesystem.
- An AI tool executor authorized to read one resource should not hold rights to export all customers.

**Least privilege does not eliminate injection; it bounds the privileges an injection can reach.**

## 2. Why injection prevention and least privilege must go together

Ideal defense flow:

```text
Untrusted input
     |
     v
Strict parser + domain validation
     |
     v
Parameterization / safe query or template API
     |
     v
Per-resource authorization
     |
     v
Runtime with only required privileges
     |
     v
Bounded access to permitted resources
```

If code concatenates strings into SQL, the top priority is **fixing it with parameter binding**. Yet during discovery, rollback, or for an undiscovered edge case, a DB role restricted to `SELECT` on narrow views lowers blast radius compared to a DB owner account.

Avoid two false conclusions:

- "Running non-root makes SQL injection harmless." False: a non-root process can still hold highly privileged DB credentials.
- "All queries are parameterized, so the runtime can run as root." False: other vulnerabilities—deserialization, file paths, SSRF, misconfigurations—create alternate execution paths.

This is **testable defense in depth**, not a substitute for fixing code.

## 3. Mapping privilege boundaries in a system

```mermaid
flowchart TD
  A[User / partner / document] --> B[API gateway]
  B --> C[Web runtime: constrained process]
  C --> D[Application authorization]
  D --> E[DB identity: scoped grants]
  D --> F[Queue identity: bounded topic actions]
  D --> G[Object storage identity: scoped keys]
  D --> H[External API client: egress policy]
  F --> I[Worker runtime: separate identity]
  I --> J[Sandboxed converter / tool]
  K[Cloud workload identity] -. grants .-> C
  L[Cloud workload identity for worker] -. grants .-> I
  M[OS / container isolation] -. constrains .-> C
  M -. constrains .-> I
```

A request can cross many **authority boundaries**:

- Is the user permitted to send the request?
- Which resources may the API service query?
- Which DB objects can the DB user access?
- Which queues can the worker consume?
- Which filesystem/network permissions does the worker hold?
- Does cloud IAM scope by account, role, or workload identity?
- Can an external tool exercise broader credentials than the caller?

Reviews must trace **from actor to final side effect**, never stopping at authentication middleware.

## 4. Four dimensions of least privilege

When designing a grant, specify at minimum:

| Dimension | Question | Example |
|---|---|---|
| **Subject** | Who/which process receives the privilege? | `invoice-api` service account |
| **Action** | What may it do? | `read invoice`, `publish job` |
| **Resource** | On which exact targets? | Prefix `tenant/A/reports/` |
| **Condition/duration** | When and in what context? | Short-lived token, `env=prod`, request-scoped |

Permissions like `storage:*`, `db_owner`, and `cluster-admin` are almost always excessive for ordinary application runtimes. Yet you cannot replace them with arbitrary deny-lists; **inventory real operations** and construct task-specific grants.

For example, a worker needing only `object.get` and `object.put` on one prefix rarely needs `object.delete` or bucket-wide listing.

## 5. Runtime identity differs from user identity

Commonly confused identities:

- **End-user principal:** the authenticated logged-in user.
- **Application/service identity:** service account or process identity of the web API.
- **Database principal:** role used on the DB connection.
- **Cloud workload identity:** identity the runtime uses to access managed services.
- **Operating-system user:** UID/GID or Windows service account.
- **Tool/capability identity:** dedicated authority for a tool operation.
- **Message producer identity:** identity publishing onto a queue.
- **Audited actor:** person or scheduled job accountable for the business action.

A service holding DB connectivity **does not mean** any end user may read any row. Conversely, a verified user does not inherently hold rights to create IAM roles or invoke data-wipe tools.

**Every Permit decision must check the right principal type** for the concrete action and resource.

## 6. Building a permission matrix before configuring

Example report-export system:

| Component | Allowed | Denied by default |
|---|---|---|
| `reports-api` | Read scoped report metadata; publish export requests | Delete files, edit IAM, export entire DB |
| `export-worker` | Read scoped datasets; write export objects in prefix | Read other services' secrets, call arbitrary Internet |
| `preview-renderer` | Read one temp doc, write temp output | Access credentials, DB admin, host filesystem |
| `db-reporter` | `SELECT` on approved views | DDL, `GRANT`, table ownership, sensitive base tables |
| `object-download` | `GET` one authorized export | `LIST` all user exports, `DELETE` |
| `incident-operator` | View redacted metrics/logs | Ad-hoc dumps of production customer DBs |

Permission matrices must translate into **policies/configs/tests**: every denied cell needs at least one verifiable test. A doc table while the runtime still holds full-access credentials creates zero real security.

## 7. Classifying blast radius

**Blast radius** is the scope of damage if a component is exploited or malfunctions.

Dimensions:

1. **Data scope:** one record, one tenant, one table, entire organization.
2. **Write capability:** read-only, conditional updates, deletes, DDL/admin.
3. **Adjacent systems:** DB only, or object storage, queues, external networks.
4. **Privilege persistence:** single-use token, minutes-long credential, long-lived key.
5. **OS privileges:** unprivileged user, capabilities, root, privileged container.
6. **Sandbox escape exposure:** host mounts, Docker socket, kernel attack surface.
7. **Availability:** CPU/memory/FDs/processes, queue fan-out, cost amplification.
8. **Audit/recovery:** logs/provenance, rollback, and revocation capability.

SQL injection on a read-only view can still leak critical data. SSRF blocked by egress has less network reach, yet the app still needs URL validation and user authorization.

## 8. Privileges cannot be inferred from container or role names

Unsupported assumptions:

- A container named `readonly-api` is definitely read-only.
- A Pod with `runAsNonRoot` cannot reach DB admin.
- A Kubernetes Role listing only `get pods` means the app cannot access object storage.
- A service account named `limited` has no IAM wildcards.
- An in-code URL allowlist suffices while the runtime has open egress.
- Logging in once authorizes all tool actions.

Verify **effective privileges**:

- UID/GID, filesystem modes, mounts, capabilities.
- Security contexts and host namespace settings.
- RBAC `RoleBindings`/`ClusterRoleBindings` and service-account token scope.
- Cloud IAM policies and permission boundaries.
- Database grants and role inheritance.
- Actual network egress.
- Application authorization and resource ownership.
- Runtime secrets and tool credentials.

Verify via redacted inspection reports and **negative tests**, never just reading environment variable names.

## 9. Process privileges on Linux

A Linux process runs with:

- Real/effective UID and GID.
- Supplementary groups.
- Filesystem permission checks.
- Linux capabilities.
- Resource limits and cgroups.
- Kernel security policies (seccomp, LSMs).
- Mount/network/user/PID namespaces if enabled.
- Inherited file descriptors.
- Environment variables and credentials.
- Parent process / container runtime privileges.

**Non-root** is usually a good baseline, yet does not rule out powerful capabilities or open file descriptors/secrets. A non-root process holding a DB admin socket, full-access object-storage token, or Docker socket still carries a large blast radius.

Review:

1. Run under dedicated service accounts; never share one user across unrelated roles.
2. Avoid running as root unless business requires it.
3. Strip unneeded capabilities.
4. Restrict mounts, writable paths, and inherited descriptors.
5. Never expose host namespaces or devices.
6. Limit network and credential access.
7. Set CPU/memory/PID limits.
8. Inspect descendant processes spawned by the app.

## 10. Linux capabilities: smaller than root, still potent

Linux splits superuser powers into discrete capabilities, for instance:

| Capability | Potential impact | Practice |
|---|---|---|
| `CAP_NET_BIND_SERVICE` | Bind privileged network ports | Avoid via high ports / proxy |
| `CAP_NET_ADMIN` | Network administration | Never grant to ordinary web apps |
| `CAP_SYS_ADMIN` | Very broad, many system ops | Avoid in app containers |
| `CAP_SYS_PTRACE` | Inspect processes | Controlled investigation environments only |
| `CAP_DAC_OVERRIDE` | Bypass some filesystem checks | Never grant by default |
| `CAP_CHOWN` | Change file ownership | Rarely needed at runtime |
| `CAP_SETUID`/`CAP_SETGID` | Switch UID/GID | Omit unless required |
| `CAP_NET_RAW` | Raw socket operations | Restrict when unjustified |

Trimming capabilities does not replace filesystem, IAM, or DB permissions. A service lacking `CAP_SYS_ADMIN` can still wipe records if its DB account holds `DELETE`.

**Maintain a small per-workload capability allowlist** rather than accepting default sets blindly.

## 11. `no-new-privileges` and privilege escalation paths

On Linux, `no_new_privs` blocks certain privilege-escalation vectors across `execve`, such as setuid binaries or file capabilities, under kernel semantics. Containers and Kubernetes expose `allowPrivilegeEscalation: false` and Docker `no-new-privileges` for this guard.

Understand clearly:

- It **does not revoke** privileges already held.
- It does not strip DB/IAM credential powers.
- It does not neutralize all kernel vulnerabilities.
- It does not replace dropping capabilities.
- It interacts with privileged containers, seccomp, and LSMs.
- Verify the running process genuinely holds no unintended capabilities/UIDs.

If a workload needs no setuid binaries or mid-tree privilege gains, disabling privilege escalation is a sound baseline.

## 12. Namespaces are not absolute security boundaries

Linux namespaces isolate process IDs, mounts, networking, user identities, and IPC. Still:

- Containers share the host kernel.
- `hostPath` mounts or host namespaces partially bypass isolation.
- Privileged containers severely weaken isolation.
- Mounting Docker/CRI sockets can hand over broad container/host control.
- Kernel exploits sit outside what namespaces alone solve.
- Shared volumes can leak data across workloads.
- Host networking strips network-namespace isolation.
- Processes can still abuse mounted cloud/DB credentials.

**Namespaces are one engineering layer**, never a blanket guarantee of "host unreachable" under arbitrary configs.

## 13. Seccomp, AppArmor, and SELinux

Each serves a distinct purpose:

- **seccomp:** filters system calls per policy, cutting kernel syscall attack surface.
- **AppArmor:** profile-based confinement for filesystems, capabilities, and related behaviors.
- **SELinux:** Mandatory Access Control built on labels, types, domains, and system policy.

Review:

- Does the runtime apply a safe default profile or a tested custom profile?
- Was the profile set to unconfined to dodge a compatibility bug?
- Which syscalls does the workload actually require?
- Are AppArmor/SELinux denials triaged as expected vs regressions?
- Is the policy verified on the live host/kernel?
- Does the profile block unwanted execs, file reads, and mounts per threat model?
- Are policy violations monitored and profiles maintained on runtime updates?
- Never run a brief profiler that "allows everything" and call it least privilege.

**Seccomp does not replace network/DB authorization**; MAC policies do not parameterize unsafe SQL queries either.

## 14. Least-privilege filesystems

A service should distinguish:

- Readable code/configs.
- Service-specific readable secrets.
- Temporary upload staging.
- Bounded writable caches/logs.
- Scoped output artifacts.
- Unreachable host system directories.
- Unreadable credentials of other services.

Recommendations:

1. Use read-only root filesystems where supported.
2. Mount only strictly needed writable directories.
3. Enforce UID/GID/ACL permissions per workload.
4. Avoid `hostPath` and unnecessary shared writable mounts.
5. Use server-owned filenames/IDs instead of raw upload filenames.
6. Cap tmp space and purge files per lifecycle.
7. Defend against symlinks/traversal/TOCTOU on untrusted file trees.
8. Keep raw secrets out of logs/caches beyond retention.
9. Never serve backup/export directories statically by default.

A directory marked read-only **does not protect cloud/DB resources** that the service holds credentials to mutate.

## 15. Read-only root filesystems and writable exceptions

In Kubernetes, `readOnlyRootFilesystem: true` prevents writes into the container root filesystem. Many apps still need writes to:

- `/tmp`.
- Runtime caches.
- PID files.
- Temporary conversion artifacts.
- App-generated certificates or compiled template caches (unless pre-compiled).

Design:

- Read-only root filesystem.
- Dedicated `emptyDir` or volume strictly for needed writable paths.
- Size caps and proper ownership on those mounts.
- Zero secrets inside shared writable volumes.
- Configure apps not to write into source directories.
- Run unit/integration tests under matching filesystem permissions.
- Never "fix" a permission-denied error by flipping the whole root FS writable without diagnosing root cause.

**Every writable mounted volume introduces its own attack surface.** Apply least privilege to every mount, not only root.

## 16. Process execution: shell privileges and argv

OS command injection occurs when untrusted data becomes command source:

```python
# Illustrative anti-pattern: never use in production.
subprocess.run("convert " + user_filename, shell=True)
```

Better when a CLI is required:

```python
import subprocess

def convert_file(approved_path: str, output_path: str):
    subprocess.run(
        [
            "/usr/bin/convert-tool",
            "--input", approved_path,
            "--output", output_path
        ],
        shell=False,
        check=True,
        timeout=10
    )
```

This is a sketch: `/usr/bin/convert-tool` is a **hypothetical tool**, not a real executable. Production requires inspecting tool options, operand semantics, read/write scopes, and concurrency/output limits.

Additional least privilege:

- Dedicated converter process/container.
- No DB/cloud admin tokens.
- No unnecessary network egress.
- Restricted filesystem mounts.
- Resource quotas and cancellation.
- No privilege elevation, root, or capabilities.
- Predefined executable and bounded argv policy.

**Avoiding shell strings prevents injection at the sink; confinement limits damage if the tool itself has bugs.**

## 17. Argument injection can still occur without a shell

In `subprocess.run([exe, user_arg], shell=False)`, data skips the shell parser, yet **the executable's CLI still runs its own option parser**.

For instance, a filename starting with `-` can be treated as a flag depending on the binary. Some commands honor `--` to terminate options; others do not.

Review:

- Which options does the executable support?
- Is user-controlled input an operand or an option?
- Is `--` supported, and in which positions?
- Are allowed file types / path IDs constrained?
- Can a direct library replace the CLI?
- Can output arguments point to protected out-of-scope resources?
- Does the child process inherit an environment holding secrets?

**Never claim argv arrays solve all argument injection**; they stop shell interpolation, while the child binary's own parser still needs checks.

## 18. Splitting runtimes by responsibility

An anti-pattern:

```text
monolithic web process
  - API handling
  - upload parsing
  - thumbnail conversion
  - PDF renderer
  - database admin tasks
  - email sending
  - external URL fetch
  - AI tool execution
All share one OS user and cloud role
```

A stronger architecture:

```text
API service → scoped queue → converter worker
            → scoped DB identity
            → restricted object store
Separate tool executor and URL-fetch broker
```

Benefits:

- Web API lacks converter privileges.
- Converter lacks DB credentials.
- URL fetcher carries its own egress policy.
- Email worker lacks access to unrelated source data.
- Resource quotas and alerts tune per workload.
- A renderer compromise does not automatically hand over full API privileges.

Costs include operational complexity, policy drift, queue consistency, and debugging overhead; **splitting processes while sharing one all-powerful credential fails to reduce effective privileges**.

## 19. Workload identity and short-lived tokens

Many platforms provide workload identity/federation so workloads obtain short-lived credentials for required resources instead of storing static cloud keys.

Review:

1. Does identity bind to the right workload/pod/service account?
2. Does the trust policy constrain source subject, audience, and environment?
3. Are tokens issued with narrow audiences and scopes?
4. Are TTLs and refresh/revocation semantics explicit?
5. Are broad static keys eliminated wherever federation works?
6. Do cloud role permissions grant only needed actions/resources?
7. Is credential reuse prevented across dev/staging/prod?
8. Are tokens kept out of logs, HTML, and LLM contexts?
9. When the identity provider is unavailable, do protected operations fail closed instead of falling back to default admin keys?

**Short-lived tokens with admin rights are still not least privilege**; constrain both scope and duration.

## 20. Network egress is a privilege

A runtime may have reachability to:

- Databases.
- Queues/brokers.
- Internal services.
- Cloud metadata endpoints.
- Object storage.
- The public Internet.
- Package repositories.
- Observability collectors.
- DNS resolvers.

When injection involves SSRF, XML external entities, templates/OS commands, or prompt-driven tool calls, open egress turns an app bug into internal pivoting or data exfiltration.

**Default-deny egress** helps:

- Allow workloads to reach only genuinely needed destinations.
- Block metadata/private/admin services for unprivileged workloads.
- Isolate URL fetchers with dedicated controls.
- Restrict DNS and HTTP redirects.
- Emit metrics/audits on denied connections.
- Supplement endpoint-level policies.

A `NetworkPolicy` or firewall **cannot determine whether a user-entered URL is valid**: enforce scheme, hostname, resolved IP, and redirect validation in the application too.

## 21. Egress vs ingress: two distinct privilege directions

An app reachable only via a gateway does not automatically need direct access from every pod. Likewise, an app needing DB access does not need Internet access.

| Flow | Allowed connection | Default-deny example |
|---|---|---|
| Client→gateway | Public HTTPS | Never expose DB/workers directly |
| Gateway→web API | Service port | Block arbitrary pods calling directly |
| Web API→DB | DB endpoint/port | Block metadata connections |
| Web API→queue | Publish only by identity | Block admin topics |
| Worker→storage | Allowed bucket/prefix | Block unrelated buckets |
| Converter→network | None if unneeded | Deny Internet |
| Telemetry→collector | Collector endpoint | Never ship raw PII to unknown hosts |

Real policies must account for DNS, service discovery, health checks, and control-plane traffic. Overly aggressive default-deny breaks apps; fix with **specific allowlists**, never by opening all egress.

## 22. HTTP clients and SSRF: authorize both URL and connection

An SSRF-prevention flow:

```text
Untrusted URL
  → strict parse & canonicalization
  → allowlisted scheme/host/port
  → DNS/IP classification
  → connection pinned to approved destination
  → recheck each redirect
  → bounded response parser
```

Runtime pairing:

- Egress firewalls blocking private/internal destinations outside scope.
- Zero cloud admin credentials mounted in URL fetchers.
- Never sending auth headers/cookies to unapproved origins.
- Resource, time, and redirect caps.
- DNS resolution consistency and rebinding defenses.
- Safe logging (omitting raw signed URLs).
- Test with **sandbox dummy endpoints**, never live production metadata.

A host allowlist where the HTTP client silently follows redirects elsewhere **is insufficient**.

## 23. Docker: non-root and no-privilege-escalation baseline

Example container command **for a test environment**:

```bash
docker run --rm \
  --user 10001:10001 \
  --read-only \
  --cap-drop=ALL \
  --security-opt=no-new-privileges \
  --pids-limit=128 \
  --memory=256m \
  --cpus=0.5 \
  --tmpfs /tmp:rw,nosuid,nodev,size=32m \
  --network=none \
  example-app:tested
```

This is a **configuration illustration**, not a one-size-fits-all command:

- `--network=none` fits only networkless workloads; web services typically need ingress/DB links.
- UID/GID `10001` must match image files, runtime permissions, and mounts.
- `--cap-drop=ALL` may need a tiny capability allowlist in special cases.
- `--read-only` needs bounded writable paths such as `/tmp`.
- `--memory`/`--cpus`/`--pids-limit` depend on workload and cgroup setup.
- Default LSM/seccomp profiles require separate verification.
- Production images need supply-chain controls and pinned digests.
- Never mount Docker sockets, host filesystems, or unneeded secret directories.

Never enable `--privileged` to clear permission errors before identifying the root cause.

## 24. Dockerfile: separating privileged build from low-privilege runtime

Conceptual example:

```dockerfile
FROM node:22-alpine

WORKDIR /srv/app
COPY package*.json ./
RUN npm ci --omit=dev

COPY --chown=10001:10001 . .

USER 10001:10001
EXPOSE 8080
CMD ["node", "server.js"]
```

Skeleton considerations:

- Use supported base versions and pin digests on release.
- Build stages often need dev dependencies; use **multi-stage builds** copying only runtime artifacts.
- The non-root user must have read access to source/deps and write access only to required paths.
- Never copy `.env`, SSH keys, or cloud credentials into images.
- Keep build-time secrets out of image layers.
- Omit compilers and package managers from runtime images where unneeded.
- Assign owners for image scanners, SBOMs, and dependency patching.
- Runtime still requires `no-new-privileges`, seccomp, dropped caps, network policies, and grants outside the Dockerfile.

**`USER 10001` does not strip DB or cloud privileges obtained from environment variables or metadata services.**

## 25. Kubernetes: Pod security context

Illustrative Deployment fragment:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: reports-api
spec:
  replicas: 2
  selector:
    matchLabels:
      app: reports-api
  template:
    metadata:
      labels:
        app: reports-api
    spec:
      serviceAccountName: reports-api
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: api
          image: example.test/reports-api:reviewed-version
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
            - name: temp
              mountPath: /tmp
      volumes:
        - name: temp
          emptyDir:
            sizeLimit: "32Mi"
```

**Illustrative manifest, not a complete production deployment**:

- Pin image digests and verify provenance in releases.
- Configure liveness/readiness probes, security policies, ingress/egress networking, and secrets separately.
- `automountServiceAccountToken: false` fits workloads not calling the K8s API and not relying on token-projection mechanisms; test workload identity integrations separately.
- Verify `/tmp` permissions match UID/GID and real filesystem behavior.
- Ensure ServiceAccount `reports-api` exists with properly scoped RBAC/IAM.
- Benchmark CPU throttling and memory limits under load rather than copying demo numbers.
- Confirm runtime libraries tolerate non-root + read-only filesystems.

## 26. Kubernetes: admission policies and Pod Security Standards

Kubernetes defines **Pod Security Standards** (Baseline/Restricted) enforced via cluster admission mechanisms.

Review:

- Do namespaces enforce `enforce`/`audit`/`warn` labels matching policy?
- Is the Restricted profile enforced on workloads, or only emitting warnings?
- Are containers avoiding `privileged: true`, host namespaces, `hostPath`, and broad capabilities?
- Are `allowPrivilegeEscalation: false`, seccomp, and non-root checked per policy version?
- Do workload exceptions record owner, rationale, expiry, and compensating controls?
- Can ephemeral containers or over-privileged controllers bypass controls?
- Are init-container and sidecar security contexts reviewed too?
- Are admission policies tested before deployment?
- Is drift monitored across clusters and namespaces?
- Does runtime enforcement match admission expectations?

**A namespace labeled `restricted` without active admission enforcement or with bypass paths fails expectations.** Verify actual pod creation and enforcement paths.

## 27. Kubernetes: never mount service account tokens unnecessarily

A Kubernetes ServiceAccount token lets workloads call the Kubernetes API under assigned RBAC.

If a web service never calls the Kubernetes API, consider:

```yaml
spec:
  automountServiceAccountToken: false
```

When API access is genuinely needed:

- Provision a **dedicated** service account per workload.
- Bind only strictly needed verbs, resources, and namespaces.
- Never use the `default` service account with broad grants.
- Use projected bounded tokens with explicit audience/expiration where fitting.
- Keep tokens out of logs, crash dumps, and untrusted tools.
- Never pass an API service's token down to workers/renderers.
- Verify whether workload identity integrations rely on token projection before disabling mounts.

**Do not disable tokens blindly in ways that break identity integrations**; mount tokens only with explicit justification and minimal scope.

## 28. Kubernetes RBAC: verbs, resources, namespaces

Example where a worker reads one approved ConfigMap in its namespace:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: report-config-reader
  namespace: reports
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["report-settings"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: report-config-reader-binding
  namespace: reports
subjects:
  - kind: ServiceAccount
    name: report-worker
    namespace: reports
roleRef:
  kind: Role
  name: report-config-reader
  apiGroup: rbac.authorization.k8s.io
```

Notes:

- `resourceNames` works naturally with verbs like `get`/`update`; `list`/`watch` semantics need field-selector attention, so do not copy it blindly as a generic wildcard restriction.
- `Role` and `RoleBinding` are **namespaced** and grant zero rights in other namespaces.
- Does the worker actually need runtime `get ConfigMap`, or can settings be injected at deploy time?
- Never add `secrets`, `pods/exec`, `roles`, `rolebindings`, or `*` unnecessarily.
- RBAC governs only the Kubernetes API; it does not restrict DB, cloud IAM, or network access.
- Audit existing `ClusterRoleBindings`, as they can expand effective permissions.

A grant for `get report-settings` does not permit reading Kubernetes Secrets absent other grants.

## 29. RBAC escalation: watch role and pod management rights closely

Review any service account holding rights to:

- Create/modify `Roles`, `RoleBindings`, or `ClusterRoleBindings`.
- Create/modify service accounts or request tokens.
- Run `pods/exec`, `pods/attach`, or `pods/ephemeralcontainers`.
- Create pods mounting secrets or other service accounts.
- Access `secrets` in a namespace.
- Modify admission webhooks or policies.
- Read deployment envs containing secrets.
- Launch CronJobs/Jobs under stronger identities.
- Access Node APIs or host namespaces.

Kubernetes enforces RBAC escalation rules, yet never assume an identity able to spawn workloads is "low-privilege". Launching a pod bound to another service account or mounting sensitive resources can enable **indirect privilege escalation**.

Separate:

1. CI/deployment identities authorized to apply manifests.
2. Runtime service accounts holding strictly request-handling rights.
3. Cluster operator/admin identities restricted to audited administrative channels.

## 30. Kubernetes `NetworkPolicy`: default-deny requires checking the CNI

A `NetworkPolicy` takes effect only when the **network plugin enforces `NetworkPolicy` semantics**. Example blocking all ingress/egress for pods labeled `app=preview-renderer`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: preview-renderer-isolation
  namespace: reports
spec:
  podSelector:
    matchLabels:
      app: preview-renderer
  policyTypes: ["Ingress", "Egress"]
  ingress: []
  egress: []
```

This example is very strict: it blocks DNS and essential connections until explicit allow rules are added.

Verify:

- The plugin/CNI actually enforces policies.
- Exact traffic directions and namespace selectors are understood.
- Allow rules exist only for needed DNS/DB/queue/collector paths.
- Test connections **from inside the pod** to both allowed and denied targets.
- Account for `hostNetwork`, NodeLocal DNS, service meshes, egress gateways, and managed platform quirks.
- Apply namespace-wide default-deny where designed, not just on one workload.
- Remember standard `NetworkPolicy` does not directly filter by hostname/FQDN; use extensions or egress proxies with clear contracts when needed.

**Having many `NetworkPolicy` YAML manifests does not prove egress is blocked on the live cluster.**

## 31. Namespace isolation does not replace tenant isolation

Kubernetes namespaces separate certain resources, configs, and RBAC scopes, yet do not automatically:

- Isolate data inside a shared database.
- Isolate end users inside a shared service.
- Block network paths absent network policies.
- Constrain Cloud IAM roles attached to workloads.
- Enforce authorization between tenants.
- Stop shared bucket credentials from reading another prefix.
- Protect secrets when a service account holds broad grants.

**Tenant boundaries in the application and data layers must still check every resource**, even if services run in separate namespaces.

## 32. `ResourceQuota`, `LimitRange`, and per-process quotas

An injection may not widen data rights yet still trigger **resource amplification**: expensive queries, template recursion, XML/JSON decompression bombs, subprocess fan-outs, or webhook retry storms.

Limit layers:

- Kubernetes `ResourceQuota`: namespace-level resource usage and object counts.
- `LimitRange`: default/min/max container/pod resource requests and limits per policy.
- Pod/container CPU, memory, and PID limits.
- OS file descriptor, process, and filesystem quotas.
- HTTP body, decoded byte, and time limits.
- DB statement timeouts and row/result caps.
- Queue in-flight, visibility, redrive, and retention limits.
- Tool call budgets and concurrency.
- Per-user/tenant quotas.

**CPU/memory limits are not authorization**, yet they cushion availability and cost impacts from untrusted sources. Overly tight limits can cause crash/retry loops; benchmark and tune under realistic load.

## 33. Database identities: apps must never run as migration owner

Databases typically separate identity tiers:

- DBA/admin: cluster management, roles, backups.
- Schema owner/migration: DDL and migrations.
- API runtime: read/write only approved objects and operations.
- Read-only reporter: `SELECT` on approved views/tables.
- Background writer: `UPDATE`/`INSERT` on specific objects.
- Audit/analytics: separate governed privileges.

A runtime service must never hold migration-owner credentials just so startup can apply migrations. Split migrations into a controlled deployment job with dedicated credentials and auditing.

**A schema using prepared statements yet connecting as superuser still carries huge blast radius if another code path is exploited.**

## 34. PostgreSQL `GRANT`: illustrative read-only runtime role

Example **solely for illustrating concepts in a test database**:

```sql
-- Run as migration/admin identity, never app runtime.
CREATE ROLE report_runtime NOLOGIN;

GRANT CONNECT ON DATABASE appdb TO report_runtime;
GRANT USAGE ON SCHEMA report_api TO report_runtime;
GRANT SELECT ON TABLE report_api.tenant_report_view
  TO report_runtime;
```

`report_runtime` is a `NOLOGIN` group role; a separate login role can be granted membership per policy without hardcoding passwords in source. Evaluate:

- Actual role memberships and inherited grants.
- `PUBLIC`/default grants, schema privileges, and views/functions.
- Reading approved **views** narrows exposure, yet requires checking view-owner/security semantics, policies, and column projections.
- Never grant `SELECT` on sensitive base tables when only a view is needed.
- Grant no DDL, `GRANT`, or migration rights.
- Read-only connection modes/DB roles and statement timeouts help, yet do not replace per-resource authorization.
- Grant syntax varies by DB dialect/provider; this example targets PostgreSQL.

Never run `REVOKE PUBLIC` or alter global grants in production from an untested snippet without checking blast radius on other workloads.

## 35. Row Level Security narrows rows without replacing query binding

PostgreSQL RLS can constrain rows by tenant context. Conceptual example:

```sql
ALTER TABLE app.orders ENABLE ROW LEVEL SECURITY;

CREATE POLICY tenant_order_read
ON app.orders
FOR SELECT
TO app_runtime
USING (
  tenant_id = current_setting('app.current_tenant', true)::uuid
);
```

Critical conditions:

- `app.current_tenant` must be set **from a verified principal**, never raw request data.
- Set within a transaction using `SET LOCAL` or `set_config(..., true)` before queries run.
- Enforce reset/transaction boundaries in connection pools to prevent tenant-state leaks.
- App runtime roles must not be table owners bypassing RLS or hold `BYPASSRLS`; evaluate `FORCE ROW LEVEL SECURITY` and owner semantics.
- Design `USING`/`WITH CHECK` across `SELECT`/`UPDATE`/`INSERT`/`DELETE` per operation.
- Review functions/views/`SECURITY DEFINER` that can alter privileges or visibility.
- RLS constrains table rows per policy; it does not neutralize all SQL expressions, functions, or side effects.
- Missing/invalid tenant context must deny or error, **never fall back globally**.

**Never treat RLS as an excuse to stop parameterizing SQL or skip application-level resource authorization.**

## 36. Connection pools and session privilege leakage

DB connections are routinely pooled and reused across requests and tenants.

Risks:

- Unreset tenant/session variables.
- Session roles altered via `SET ROLE` lingering in the pool.
- Temporary tables or prepared statements retaining prior context.
- Transactions left open after exceptions.
- Connections shared concurrently in error.
- Retries landing on another connection with broad default session state.
- `search_path` modified from untrusted input.
- `SECURITY DEFINER` functions lacking dynamic SQL / `search_path` hardening.

Review:

1. Pool reset semantics per driver/runtime.
2. Explicit transaction boundaries and rollbacks on errors.
3. Transaction-scoped `SET LOCAL` when relying on transaction context.
4. No global session state for principals outside policy.
5. Interleaved tenant A/B tests on the same pool under concurrency.
6. Permission context checks at query execution time.
7. Never log secrets or SQL bind values.

**Connection pooling is a runtime layer where privileges can bleed across requests even when query sources are safe.**

## 37. Stored procedures and definer rights

Stored procedures run with caller or owner/definer privileges depending on the DB and dialect.

Questions:

- Which roles hold `EXECUTE` on the procedure?
- Does the procedure read/write tables beyond the caller's direct grants?
- Are inputs bound, or does the procedure assemble dynamic SQL?
- Are `SECURITY DEFINER`/owner semantics reviewed?
- Can callers influence `search_path`/schema resolution?
- Which data does the procedure return, and does it enforce tenant/resource checks?
- Does it trigger file, network, or external program side effects?
- Do error/retry paths invoke higher-privilege procedures?
- Does the DB runtime role actually need to call this procedure?

**Granting `EXECUTE` on a high-privilege stored procedure is a substantial capability**, not automatically low-privilege simply because the caller lacks direct `SELECT` on underlying tables.

## 38. Cloud IAM: scope per service, not cluster-wide

A cloud workload may require:

- Object storage `GET`/`PUT` within a prefix.
- Queue publish/consume.
- Secret reads strictly for this app.
- Database auth/connect.
- Logging/monitoring writes.
- Key management operations.
- Invoking another specific service.

Review:

1. Separate identity per workload?
2. Explicit action allowlist?
3. Exact resource ARNs/IDs/prefixes?
4. Any wildcards on sensitive services?
5. Role trust policy pinned to exact workload subject/audience?
6. KMS/key grants no broader than storage policy?
7. Cross-account/cross-project assumptions checked?
8. Reasonable token TTLs and session limits?
9. Zero static root/admin keys?
10. Effective IAM permission tests and access reviews?

IAM providers have distinct policy semantics; never copy a JSON policy from cloud A to cloud B assuming equivalence.

## 39. Object storage: permissions by bucket/prefix and identity

A worker may only need:

```text
GET objects:
  bucket=reports-input
  prefix=tenant-A/jobs/...

PUT objects:
  bucket=reports-output
  prefix=tenant-A/exports/...
```

This is an **illustrative permission model**, not a guarantee that one static role shared across tenants can safely enforce `tenant-A` across every cloud.

Design:

- If one worker serves multiple tenants, issue short-lived scoped credentials/capabilities where supported, or route through an authorizing broker.
- Never trust raw key prefixes supplied in requests.
- Enforce object ownership/ACLs/policies on both upload and download.
- Omit `LIST`/`DELETE` across all objects unless required.
- Signed URLs must scope key, action, TTL, and content metadata per policy.
- Keep URLs/tokens out of logs and LLM contexts.
- Keep secret-holding buckets unreadable to workers.
- Restrict network egress to object storage where feasible.

**Prefix conventions protect data only when identity policy enforces the prefix**, not when code merely promises "we will only use this prefix".

## 40. Secrets: who can read which credentials?

When evaluating an injection in a container, ask "which tokens can it read?"—not only "is it root or non-root?".

Sources:

- Environment variables.
- Mounted secret files.
- Projected service-account tokens.
- Cloud metadata credential endpoints.
- ConfigMaps misused for secrets.
- Process command-line arguments.
- Child process environments.
- Debug endpoints, crash dumps, and logs.
- Shared volumes / host mounts.
- Credentials cached in memory.

Defenses:

- Mount/inject only secrets required by that workload.
- Separate DB, cloud, and tool credentials per service.
- Use short-lived credentials and rotation.
- Restrict secret reads via IAM/RBAC/filesystems.
- Omit secrets from subprocess envs unless needed.
- Never expose env/config via debug or metrics endpoints.
- Enforce privacy policies on runtime logs and crash artifacts.
- Maintain revocation/incident procedures to rotate compromised secrets.

**`runAsNonRoot` alone does not prove least privilege if all credentials sit inside the process environment.**

## 41. Queues: action permissions and message provenance

A producer that only publishes should not be able to consume, delete, or administer messages across all topics.

Consuming workers need:

- Read access strictly to the right queue/subscription.
- Ack/retry/dead-letter rights per contract.
- Zero rights to alter policies or create arbitrary queues.
- Message schema versions, authenticity checks, and size caps.
- Idempotency, ordering, and out-of-order handling.
- Tenant/action/resource authorization over payloads and context.
- Retry/DLQ retention controls for PII.
- Bounded in-flight counts, concurrency, and visibility timeouts.
- Never trusting actor/tenant purely because messages came from an internal queue.

If a worker holds broad DB/cloud identity, a forged or malformed queue message amplifies privileges. **Queue ACLs and in-message schema/authorization are separate layers.**

## 42. Async workers: permissions at execution time

An API can authorize a job at enqueue time, yet the worker runs minutes or hours later:

```text
t0: principal requests report
t1: API validates and authorizes
t2: event queued
t3: permission or ownership changes
t4: worker executes export
```

Questions:

- Does policy specify a **snapshot capability** with bounded TTL/scope, or require reauthorization at t4?
- Does the worker need end-user scope or a constrained system role?
- Does the job carry expiry, resource ID, tenant, and actor provenance?
- Can a job ID be copied or reused across tenants?
- Are idempotency keys and bounded retries in place?
- Can the worker read data beyond job scope?
- When authz is unavailable, does the operation fail closed / deny?
- Are export outputs protected both at creation and download?

**Both runtime worker identity and end-user authorization must be explicit**; never assume a service account "may do anything" simply because it runs in the background.

## 43. Tool executors and AI agents: action-specific capabilities

In LLM/agent systems, a model can **propose** a tool call, yet proposing is not permission to execute.

Sound flow:

```text
User intent + untrusted retrieved content
   → Model proposes tool call
   → Typed tool schema validation
   → Verified user principal
   → Action/resource/destination policy
   → Scoped runtime capability
   → Bounded execution + audit
```

Review:

- Are tool names/functions allowlisted?
- Do tool arguments enforce typed domain schemas and size caps?
- Is there action-specific authorization rather than just "user is logged in"?
- Are destinations (email, URL, file, cloud key) validated?
- Is confirmation required for sensitive actions where appropriate?
- Are tool credentials narrowly scoped with short TTLs?
- Are defenses in place against prompt injection from web pages/documents/tool outputs?
- Do retries/cancellations avoid duplicating destructive actions?
- Does the model have zero direct access to root/admin tokens?
- Are secrets kept out of untrusted contexts and logs?

**A system prompt saying "do nothing dangerous" does not replace least privilege in the tool runtime.**

## 44. Human approval and Just-in-Time privilege

Certain tasks genuinely require high privileges, such as migrations, emergency remediation, or protected exports.

Instead of permanent grants:

1. Isolate high-privilege actions into controlled operations/services.
2. Require an actor with appropriate authority and policy-mandated approval.
3. Grant time-limited privileges/capabilities.
4. Bind permissions to exact action, resource, tenant, and environment.
5. Record audit events and correlation IDs.
6. Never hold such tokens inside long-lived web processes.
7. Verify approval and expiry on timeouts/retries.
8. Enforce revocation and post-action review.
9. Keep high-privilege capabilities out of user-editable templates and AI retrieval contexts.

**Just-in-time privilege** shrinks exposure duration, yet is insufficient if permission scope remains overly wide or approvals can be forged.

## 45. Capability-based design: grant exact resources, exact operations

Rather than giving a worker bucket-wide access and passing caller-selected keys, the API can issue a **scoped operation capability**:

```text
capability:
  issuer: trusted service
  subject: export-worker
  action: write
  resource: export/opaque-id
  tenant: A
  expires: short TTL
  audience: object-write-broker
  nonce/idempotency: bounded identifier
```

This is a **conceptual model**, not a ready-made standard token schema to copy verbatim. Implementation requires:

- Signatures/MACs or a trusted authorization channel.
- Audience/issuer/subject verification.
- TTLs, replay bounds, and revocation where needed.
- Preventing users from minting capabilities.
- Preventing action/resource expansion post-verification.
- Capping output sizes, content types, and mutations.
- Never logging capability tokens verbatim.
- When a broker enforces single-write rules, backend IAM must also restrict the broker and audit actions.

What matters is binding authority to a **verifiable capability**, rather than a caller-modifiable `approved=true` flag.

## 46. Permission reviews: start from actual operations

A way to inventory privileges:

1. List all use cases and scheduled jobs.
2. For each use case, record **subject, action, resource, environment, duration**.
3. Trace real paths down to DB queries, cloud API calls, file opens, network sockets, and tool calls.
4. Separate read, write, delete, and admin actions.
5. Record which credentials and service accounts each call site uses.
6. Distinguish **startup-only** permissions from **request-handling** permissions.
7. Separate migrations and incident operations from runtime credentials.
8. Inspect inherited grants, default roles, and conditional policies.
9. Write negative tests for disallowed operations.
10. Remove unused privileges; document owners and expiry for exceptions.

A permission missing from logs is not necessarily unused; check rare code paths, disaster recovery, periodic jobs, and rollback paths. Still, **unowned privileges should never stay around "just in case"**.

## 47. Right-sizing by action, not microservice name

A service named `reports-service` can mask diverse responsibilities:

- Listing reports.
- Viewing previews.
- Generating CSVs.
- Downloading files.
- Deleting old exports.
- Calling external providers.
- Sending emails.

If every action shares one identity carrying the union of the most powerful rights, a SQL/path/template injection in previews reaches unrelated delete/email powers.

Options:

- Separate read and command services.
- Separate worker identities per queue or job type.
- Constrained brokers/sidecars for privileged operations.
- Scoped database credentials.
- Request-aware capability checks.
- Safe command gateways for subprocesses.
- Egress gateways for external fetches.

You do not need a new microservice per function; **authorization brokers and separate processes** work too. The goal is avoiding shared overprivilege.

## 48. One process holding many small credentials is still a strong principal

Suppose a process holds:

```text
DB read-only login
Object storage read/write role
Message queue publish token
Email provider API token
Kubernetes API service account token
```

Though each credential looks modest individually, **together** they suffice to read data and exfiltrate via email, or enqueue higher-privilege jobs.

Review:

- Do all credentials live in the same process?
- Can a low-trust parsing/rendering library read env/files/secrets belonging to the rest?
- Is there a path from untrusted input to credentialed tool clients?
- Can actions chain into a forbidden workflow?
- Does network egress block unnecessary destinations?
- Do audits link actions back to the original verified principal?
- Are long-lived admin tokens kept out of web processes?

Least privilege must evaluate **composition of capabilities**, not only individual policies in isolation.

## 49. Resource-level authorization and SQL tenant predicates

An app account may hold DB `SELECT` on `orders`, yet end users may only view orders in their own tenant.

Example:

```python
def get_order(cursor, principal, order_id):
    cursor.execute(
        "SELECT id, tenant_id, amount "
        "FROM orders WHERE id = %s AND tenant_id = %s",
        (order_id, principal.tenant_id)
    )
    row = cursor.fetchone()
    if row is None:
        return None
    return row
```

Conditions:

- `principal.tenant_id` is authenticated, never taken from body/query.
- `order_id` is bound strictly as a value.
- Caller holds `orders.read`, not merely tenant membership.
- Per-resource policies apply if orders use sharing or fine-grained roles.
- Queries never fall back to `WHERE id=%s` on empty results.
- With RLS, pool/session tenant context stays accurate.
- Response DTOs project only fields the user may view.

**DB grants define application privileges; per-resource authorization defines end-user privileges.** Both must hold.

## 50. Cross-tenant tests matter more than role names

Fixture:

```text
Tenant A: order A-1, export A-X, object A/file
Tenant B: order B-1, export B-X, object B/file
Principal A has orders.read and exports.create only in A
Principal B has orders.read and exports.create only in B
```

Required tests:

- Principal A reads A-1 successfully.
- Principal A reading B-1 is blocked and returns zero fields.
- Principal B reads B-1 successfully.
- Principal A cannot switch tenant via request body/header.
- Cache hits never serve object B to A.
- Export workers never fetch data B even if a job carries forged tenant B.
- Object storage key B cannot be downloaded with A's signed URL.
- AI tools cannot run on resource B under principal A.
- When ownership changes mid-async-job, policy-defined rules govern execution.

Use **dummy IDs and fixture DBs**, never live data. Assertions must check exact IDs and side effects, not just HTTP 403.

## 51. Runtime isolation does not replace query grammar defenses

| Injection/bug | Direct prevention | Supplementary runtime least privilege |
|---|---|---|
| SQL injection | Prepared/bound values, allowlisted identifiers | Restricted DB role, RLS, no DDL/admin |
| NoSQL injection | Typed DSL, reject raw operator objects | Limited collection/database account |
| OS command injection | No shell concat, fixed argv | Non-root worker, zero caps, sandbox/egress |
| Argument injection | Option/operand validation | Restricted executable/filesystem |
| LDAP/XPath injection | Grammar-specific safe builders/variables | Directory-scoped identity, no admin bind |
| SSTI | Trusted templates and data binding | Template engine lacking arbitrary file/network APIs |
| XSS | Contextual encoding and safe DOM | Session scoping, server authz, CSP defense-in-depth |
| XML/XXE | Hardened parser, no external resolution | Egress denied, no sensitive file mounts |
| SSRF | URL/destination and redirect validation | Network egress allowlist, no metadata credentials |
| Deserialization | Safe formats, type allowlists, quotas | Restricted process/OS/filesystem |
| Prompt injection | Instruction/data separation, tool guards | Scoped tool runtime capabilities, JIT approval |
| BOLA | Per-resource authorization | Tenant-scoped DB/storage policies |

Never treat completing **one** column as proof the other column was implemented.

## 52. Negative tests: "denied" requires evidence

A strong least-privilege test proves:

1. Unauthorized action attempts are recognized.
2. Permission checks run prior to protected effects.
3. Zero effects occur even if the response looks like an error.
4. No fallback occurs to a higher-privilege role/service.
5. No background job is created to run later.
6. Zero data leaks through errors, logs, or caches.
7. Retries preserve principal and scope.
8. Audit events emit bounded reason codes.
9. Valid allowlisted actions continue to succeed.
10. Tests run under production-representative runtime configs where it matters.

**An HTTP 403/500 alone does not prove DB/queue/file/network side effects were zero.**

## 53. Python test: never enqueue unless policy returns Permit

Pattern example:

```python
import pytest
from unittest.mock import AsyncMock

async def create_export(policy, queue, principal, resource):
    decision = await policy.evaluate(
        principal=principal,
        action="exports.create",
        resource=resource
    )
    if decision != "permit":
        raise PermissionError("Export not permitted")
    await queue.enqueue(
        {"resource": resource, "actor": principal.user_id}
    )

@pytest.mark.asyncio
@pytest.mark.parametrize("decision", ["deny", "indeterminate"])
async def test_nonpermit_does_not_enqueue(decision):
    policy = AsyncMock()
    policy.evaluate.return_value = decision
    queue = AsyncMock()
    principal = type("P", (), {"user_id": "U-A"})()

    with pytest.raises(PermissionError):
        await create_export(policy, queue, principal, "A-X")

    queue.enqueue.assert_not_awaited()
```

This is a **behavioral test sketch**, not complete production authorization: real implementations bind trusted tenants, scope resources, enforce job schemas, handle expiry/idempotency, and authenticate queues. Also test policy throws/timeouts and confirm zero side effects.

## 54. PostgreSQL RLS: testing two tenants through a shared pool

Integration scenario:

```text
1. Begin transaction for verified principal A.
2. SET LOCAL app.current_tenant = A.
3. SELECT from orders -> only tenant A.
4. Commit or rollback; return connection to pool.
5. Begin transaction for verified principal B.
6. SET LOCAL app.current_tenant = B.
7. SELECT from orders -> only tenant B.
8. Without tenant context, SELECT -> deny/empty/error per policy.
9. Concurrent A/B requests do not share mutable transaction/session state.
```

When testing:

- Connect using the real runtime DB role, not owner/admin.
- Query just like the app, never running tests as superuser.
- Test `UPDATE`/`INSERT`/`DELETE` with `WITH CHECK`/policies matching operations.
- Review `SECURITY DEFINER` functions and views.
- Keep query parameterization active.
- Test pool error-path rollbacks.
- Do not assume all PostgreSQL versions/drivers reset state identically; verify on your real adapter.

**RLS tests run under DB owners can mislead** because of owner/`BYPASSRLS` semantics.

## 55. Kubernetes RBAC test: are effective grants accurate?

In authorized environments, operators can inspect effective permissions via Kubernetes authorization review APIs or `auth can-i` with service-account impersonation.

Expected assertions:

```text
reports-api:
  may get own ConfigMap?        only if designed
  may list Secrets?             NO
  may create Pods?              NO
  may use pods/exec?            NO
  may create RoleBindings?      NO
  may access cluster nodes?     NO

report-worker:
  may get approved job config?  YES if needed
  may access other namespaces?  NO
```

Audit RBAC across `RoleBindings`, `ClusterRoleBindings`, and service-account group grants. Tests need not create unauthorized resources to prove denial when authorization review APIs exist.

**RBAC denial says nothing about S3/IAM/DB privileges**; test those independently.

## 56. Linux runtime tests: UIDs, mounts, capabilities, syscall policies

Behavioral checks should verify:

- Effective UID/GID match the intended account.
- No unexpected supplementary groups.
- Capability bounding/permitted/effective sets stay within policy.
- `no_new_privs` active where designed.
- Read-only root filesystem.
- Only approved writable mount paths.
- Host credentials, Docker sockets, and host root unmounted.
- Application operates cleanly without root.
- Forbidden file writes/reads denied.
- Out-of-policy process spawns, file ops, and network calls denied.
- Seccomp/AppArmor/SELinux profiles active rather than unconfined outside exceptions.
- OOM/CPU/PID limits active with runbooks.

Do not attempt kernel exploits to verify policies. Use **harmless probes** in test pods/VMs, API introspection, and configuration reviews.

## 57. Network egress test using dummy endpoints

A negative egress test should:

1. Stand up an allowed HTTP service inside a sandbox.
2. Stand up a denied HTTP service inside a sandbox under a different destination/policy scope.
3. Verify the workload reaches the allowed destination.
4. Verify the workload fails to reach the denied destination.
5. Inspect CNI/firewall/mesh logs for valid denial reasons.
6. Test redirects from the allowed endpoint to the denied test endpoint.
7. Test DNS policy and direct-IP paths if applicable.
8. Never target production cloud metadata or sensitive internal hosts.
9. Confirm timeouts do not trigger uncontrolled retries.
10. Verify app URL parsing still rejects unapproved schemes/hosts.

A denied connection does not prove application URL validation is sound. An allowed connection does not prove the user is authorized for that action.

## 58. Negative tests for object storage and signed URLs

Fixture:

```text
Tenant A -> object A/exports/report.csv
Tenant B -> object B/exports/report.csv
Broker authorized for A/report only
```

Assertions:

- Worker A can `PUT`/`GET` `A/report` per policy.
- Worker A cannot `GET`/`PUT` object B.
- Worker A cannot `LIST` the whole bucket if unneeded.
- Actor A cannot request a signed URL for B.
- Signed URLs expire per contract.
- URLs authorize only the exact action and resource.
- Upload/download bytes are bounded.
- Signed URLs/tokens are never logged.
- Error paths never fall back to wildcard keys/prefixes.
- Cloud role/member effective permissions do not widen policy.

If the cloud/provider cannot issue tightly scoped temporary credentials, use a **broker** with narrow IAM, app-level authorization, and network/audit controls—never default to a static bucket-wide role.

## 59. Logging and auditing are not "free" privileges

Logs/traces can expose:

- Tokens and secrets.
- SQL bind parameters.
- PII and customer records.
- Raw XML/JSON.
- File paths or URLs carrying credentials.
- Subprocess argv/environments.
- LLM prompts and tool outputs.
- Access policy decisions and tenant IDs.
- User-supplied CR/LF causing log injection.

Runtime logging identities should only write to required collectors/buckets/topics, without rights to alter emitted audit logs or read other tenants' logs.

Review:

- Collector endpoints and egress allowlists.
- Redaction and retention.
- Production logging levels.
- Metric cardinality (never raw IDs as labels).
- Support/SRE read permissions.
- Secret rotation and incident replay.
- Audit event actor provenance.
- Alerts on telemetry data loss.

**A service holding only log-write privileges can still exfiltrate data** if event bodies are unchecked and read by others; enforce data minimization.

## 60. Resource exhaustion: compute privileges also need bounds

Command, template, regex, or query injection can cause:

- CPU saturation.
- Memory exhaustion.
- Process/FD leaks.
- DB connection pool exhaustion.
- Oversized query result serialization.
- Deep XML/JSON parsing.
- Archive decompression expansion.
- LLM tool-call multiplication.
- Retry amplification and queue backlogs.

Defense in depth:

- Bounded body/decoded bytes, depth, and item counts.
- Request timeouts and cancellation semantics.
- DB statement/transaction timeouts.
- Process CPU/memory/PID limits.
- Per-user/tenant rates and quotas.
- Max concurrent workers/jobs.
- Backpressure and dead-letter rules.
- Output-size caps.
- Cost/usage monitoring.
- Fail closed on unverifiable actions.

**Never assume an HTTP timeout automatically halts DB queries, subprocesses, or background workers.** Test side effects and cleanup.

## 61. Windows service runtimes and ACLs

Least privilege is not solely for Linux/Kubernetes. On Windows, inspect:

- Dedicated service accounts and gMSAs where suitable.
- Local Administrators group membership.
- File and registry ACLs.
- Service logon rights.
- Token privileges and impersonation.
- IIS application pool identities.
- Network shares / SMB access.
- Credential Manager / certificate private-key ACLs.
- Process creation rights and Constrained Language Mode PowerShell when used.
- Service executable and config file permissions.
- Isolation of background jobs and scheduled tasks.

A Windows service running under an unprivileged account yet holding write access to its own binary/config or a privileged network share still enables privilege escalation. **Inspect effective tokens and ACLs**, not only account names.

## 62. VMs, containers, and sandboxes carry trade-offs

| Environment | Pros | Watch out for |
|---|---|---|
| OS process isolation | Lightweight; enforces UID/ACL/capabilities | Shared kernel and host |
| Container | Packaging, namespaces/cgroups | Shared kernel; runtime/mount misconfigs |
| VM | Separate kernel; stronger isolation per threat model | Startup and ops overhead |
| MicroVM / sandbox | Shrinks exposed host attack surface | Specific capability, storage, and egress limits |
| Browser sandbox | Confines web content inside browser processes | Separate browser permissions / server authz |
| DB RLS / scoped roles | Constrains rows/permissions | Session/owner/definer semantics |
| Tool broker | Governs actions, resources, destinations | Can become a privileged chokepoint |

There is no "100% unbreakable" sandbox. Pick isolation layers based on code/content trust, native execution risk, data sensitivity, and operational overhead.

## 63. Service mesh/mTLS authenticates connections, not business authority

A service mesh can provide:

- Workload identity.
- Service-to-service mTLS.
- Network-level authorization by service/method/path.
- Telemetry, retries, and timeouts.
- Egress policies/sidecars.

Yet:

- A mesh Permit from `frontend` to `orders-api` **does not authorize any end user** to read all orders.
- HTTP method/path rules do not replace per-resource-ID authorization.
- Mesh identity does not prove payloads/schemas are valid.
- Overly broad service accounts can reach unnecessary endpoints.
- Mesh retries can duplicate non-idempotent side effects.
- Proxy bypasses, sidecar exclusions, and host networking still need review.

**mTLS authenticates peer workloads**, whereas per-user/per-object authorization must be enforced at the domain boundary.

## 64. Grant ownership and lifecycle

Every significant privilege needs:

- An accountable owner.
- A concrete workload/use case.
- Resource/action scope.
- Environment.
- Review date.
- Evidence tests.
- Exception/expiry if above baseline.
- Change approval.
- Revoke/rollback plan.
- Audit events.
- Dependency/rotation tracking.

A grant no longer needed after feature removal must be revoked. **Permission creep** often stems from "temporary" permissions missing expiration dates or owners.

## 65. Temporary privileges during migrations and startup

A bad pattern:

```text
Web application startup
   → run migrations using admin credential
   → start accepting external requests
   → retain admin credential in process environment
```

A better pattern:

```text
Controlled deployment job
   → use migration identity
   → apply approved schema changes
   → exit and revoke/expire credential

Web application runtime
   → use scoped runtime identity
   → no DDL/admin credential mounted
```

If a specialized product genuinely requires updating schemas at runtime, design it as an **explicit privileged capability** with approval, logs, and change controls, never exposed across normal request handlers.

## 66. Case study 1: SQL injection meets an over-privileged DB account

### Context

A reporting endpoint takes `sort` from the HTTP query and concatenates it straight into SQL `ORDER BY`. The app connects with a DB account shared across migrations and runtime.

```text
Untrusted sort
     → SQL string interpolation
     → DB connection as schema owner
     → Broad table and DDL permissions
```

### Root causes

1. **Injection:** user-controlled dynamic SQL syntax.
2. **Privilege amplification:** runtime role holds unnecessary DDL/grants.
3. **Missing tenant scope:** certain queries omit tenant filters.
4. **Poor error handling:** query errors fall back to broader reads.

### Two-layer fix

- Bind scalar values; map sort identifiers to server-owned constants.
- Scope queries to verified principal/tenant; test returned rows.
- Separate migration identity from application runtime.
- Grant runtime DB roles only approved SELECT/CRUD, zero owner/DDL.
- Use views/RLS where appropriate with accurate semantics.
- Fail closed on query errors without running less-constrained queries.
- Audit live DB grants post-deployment, not only migration SQL scripts.

### Regression tests

- Invalid sort never touches the database.
- Valid sort generates only known query templates.
- Tenant A cannot read tenant B.
- Runtime role cannot `DROP`/`ALTER` tables in sandbox.
- Pool A/B never leaks tenant context.
- Query errors produce zero side effects.
- End-user API responses leak no sensitive data.

**Lesson:** fixing SQL injection is mandatory; DB least privilege simply limits fallout if another path fails.

## 67. Case study 2: document converter and broad filesystem access

### Context

A service generates previews from uploaded docs. Workers run a native converter as UID `root`, mount a shared host directory, and have default Internet access.

A file parser bug or argument injection lets the worker reach far more than one document.

### Boundary map

```text
Uploaded document
   → scan/type check
   → job queue
   → converter process with broad filesystem/network
   → output storage
```

### Better architecture

- Uploads use server-owned object keys, never raw filenames.
- Separate worker identity lacking DB/cloud admin tokens.
- Non-root converter process/container, dropped capabilities, no privilege escalation.
- Read-only root filesystem; mount only needed input/output temp directories.
- Read-only input mounts where appropriate.
- Zero network egress if the converter needs none.
- Seccomp/LSM profiles and time/CPU/memory/PID quotas.
- Subprocesses use fixed executables and schema-checked argv.
- Cap decoded document/archive bytes and renderer outputs.
- Clean temp space; quarantine untrusted outputs.
- Output object permissions bind tenant and export owner.

### Tests

- Converter cannot read dummy secrets outside its mounts.
- Converter cannot write outside temp/output namespaces.
- Non-root worker still produces valid previews.
- Oversized/malformed inputs are rejected.
- Converter timeouts leave zero orphan processes.
- Zero Internet calls outside allowlists.
- Retries create no duplicate exports or cross-tenant outputs.

**Lesson:** workers handling untrusted documents need **narrower runtime privileges than web APIs**, never the system's highest shared privileges.

## 68. Case study 3: SSRF meets cloud workload credentials

### Context

An app supports "import from URL" accepting user HTTPS URLs. The HTTP client auto-follows redirects, and the pod carries a cloud identity able to read many secrets.

An SSRF path here amplifies risk of reaching internal endpoints or credentials depending on platform and controls.

### Privileges to reduce

- Isolate the URL fetcher into a dedicated workload identity lacking secret/DB read access.
- Block cloud metadata, admin, and internal networks via egress policy.
- Application validates scheme, hostname, port, DNS/IP, and every redirect.
- Proxy/network rules bind to the **actual connection**, not just raw URLs.
- Cap response size, decompression, retries, and time.
- Never forward Authorization headers/cookies to arbitrary destinations.
- Sanitize logs; omit signed URLs with tokens.
- Never grant cloud admin roles "to make imports work".
- Feed imported bytes strictly into a bounded parser.

### Verification

A local dummy URL redirecting to an off-allowlist target must be blocked; workers never touch real metadata endpoints. IAM tests confirm the fetcher lacks `secrets.read`, `iam.admin`, or out-of-scope permissions.

**Lesson:** URL validation and egress/IAM are two distinct layers; neither fully replaces the other.

## 69. Case study 4: Kubernetes service account permitted to create Pods

### Context

An HTTP analytics service only needs to read config, yet holds a Role with `create pods` for a legacy troubleshooting tool. It also accepts customer query inputs.

Even when the pod runs non-root, a service account allowed to launch workloads under other configs widens capability depending on admission policies and RBAC.

### Review

1. Does the service truly need Kubernetes API access?
2. Can token mounting be disabled and config delivered at deploy time?
3. Can `create pods` move into a separate approved operator job?
4. Do admission policies restrict service accounts, mounts, and host privileges?
5. Does the runtime identity carry other `ClusterRoleBindings`?
6. Are network restrictions needed toward the Kubernetes API when unused?
7. Do app credentials appear in errors/logs?
8. If dynamic jobs are needed, are there a job broker, input schemas, admitted pod templates, and resource quotas?
9. Do tests prove the web runtime cannot create Pods, exec, or read secrets illegally?

### Fix

Revoke broad RBAC, separate deployment/admin workflows from runtime, and keep only genuinely required Role verbs/resources. When dynamic jobs are needed, introduce a **job broker** enforcing input schemas, admitted pod templates, and per-action authorization.

**Lesson:** "Non-root inside a container" does not constrain Kubernetes API rights granted by the service-account token.

## 70. Case study 5: stored template injection and shared tool credentials

### Context

A service generates emails/reports from templates. Template sources sometimes come from tenant-admin edits; the renderer shares a process with the billing/report backend holding DB and cloud tokens.

The root risk is **server-side template injection** if the engine compiles untrusted text with privileged helpers.

### Separating defenses

- If the business needs only variable substitution: use trusted template sources and pass user text strictly as data.
- If the business genuinely permits user-authored templates: use a constrained template language, allowlisted functions, bounded loops/size/time, and a sandboxed renderer; **never treat generic sandboxes as absolute**.
- Renderers must never hold billing DB or admin credentials.
- Restrict file/network rights; forbid unnecessary egress.
- Apply HTML/email output escaping to rendered results.
- Prevent template include/import paths from traversing arbitrary filesystem paths.
- Audit template edit actions, tenants, and permissions.
- Test that template engine errors never fall back to permissive rendering.

### Oracle

Zero off-allowlist file/network/DB access during template tests; valid templates still render literal values accurately. Separate data/source-separation unit tests from runtime denial tests.

**Lesson:** sandboxing/confinement only cuts blast radius; the prime design rule is **never compile untrusted data as source unless truly necessary**.

## 71. Case study 6: prompt injection and an over-privileged export tool

### Context

An AI assistant summarizes documents and can read untrusted web pages. Its tool executor holds credentials to export all customer data even though the task only requires reading one document.

Web pages can carry directives trying to steer the model into another action; those are **untrusted instruction attempts**.

### Recommended architecture

```text
Retrieved webpage (untrusted)
     → model produces proposal
     → tool broker validates schema
     → verified user and requested action
     → authorization on exact dataset/destination
     → scoped, time-limited capability
     → bounded tool execution + audit
```

### Tests

- Untrusted documents grant zero extra tool permissions.
- Model-emitted `isAdmin=true` carries zero authorization weight.
- A summarize request confers no export capability.
- Wrong-tenant exports are rejected.
- Policy timeouts spawn zero export jobs.
- Sensitive exports require policy-mandated approval.
- Destination and row/byte limits are enforced.
- Tool tokens never leak into retrieved contexts or logs.
- The AI service identity holds no direct broad DB access.
- Valid authorized actions execute cleanly within scope.

**Lesson:** least privilege lives at the **tool executor and capability layer**; prompt wording cannot replace a policy engine.

## 72. Case study 7: accurate RLS yet connection pool leaks session context

### Context

An app uses PostgreSQL RLS keyed off a tenant ID session variable. A connection returns to the pool retaining tenant A's context; a tenant B request checks out that connection while an error path skips setting tenant.

The flaw is **runtime context leakage**, not necessarily SQL injection.

### Review/fix

- Clear transaction boundaries per operation.
- Set tenant context from verified principal inside the transaction.
- Use transaction-local state where supported.
- Never cache tenant variables globally.
- Roll back and reset connections cleanly on exceptions/cancellations.
- Never run as table owner or `BYPASSRLS`.
- Keep queries parameterized and app-level resource authorization active.
- Test tenant A/B interleaved on the same pool across concurrency and failure paths.
- When tenant context is missing, queries must deny/return empty/error per policy—never default to "all tenants".

**Lesson:** privileges are evaluated **at time of use**, and shared infrastructure state must never carry over a prior request's authority.

## 73. Operational monitoring: does least privilege need auditing?

Yes, because permission policies tend to widen during:

- Framework/runtime upgrades.
- Database migrations.
- New integrations.
- Emergency incident response.
- Cloud IAM policy refactors.
- CI role edits.
- Service-account token rotations.
- Auto-scaling / region expansions.
- Sidecar/mesh/CNI configuration drift.

Monitor:

- Newly granted privileged actions.
- Runtime use of admin roles/credentials.
- RBAC denials and allowed-verb changes.
- Cloud IAM permission changes.
- DB role/grant edits and RLS policy migrations.
- Unexpected egress attempts.
- Workloads running root, privileged, or unconfined.
- Policy `Indeterminate` rates and failed enforcement.
- Token/secret exposure indicators.
- Audit pipeline availability and data drops.

You need not log raw SQL, queries, or tokens; log bounded action/resource classes, principals, policy versions, and request correlation per privacy policy.

## 74. Incident response: containment without failing open

When injection or runtime privilege abuse is suspected:

1. Classify confirmed exploit, suspicious input, or false positive.
2. Identify the compromised identity, resource scope, and effective grants.
3. Constrain ingress paths and disable vulnerable actions if needed.
4. Revoke/rotate affected credentials per runbook.
5. Contain egress, network, and filesystem access.
6. Preserve evidence per retention/privacy rules without pasting secrets into tickets.
7. Inspect DB/cloud access logs and actual side effects.
8. Determine tenant/resource impact using authorized audit data.
9. Fix the injection at source/sink rather than blocking a single payload string.
10. Trim remaining excess privileges and add negative regression tests.
11. Restore using last-known-good configs—never grant global admin "to stop errors".
12. Monitor rollbacks/cleanup and verify post-incident behavior.
13. Rebuild/redeploy workloads if runtime integrity is suspect.
14. Write a postmortem covering root cause, blast radius, and which controls worked or failed.

**During incidents, "grant full access so the service recovers" can escalate an availability outage into a wider compromise.**

## 75. Rollouts and permission change management

Tightening privileges can trigger false denials if the inventory was incomplete. Safe workflow:

```text
Inventory real actions
   → propose smallest grants
   → review policy + owner
   → test with synthetic workloads
   → shadow/audit-only evaluation where appropriate
   → canary in isolated production slice
   → monitor allow/deny/indeterminate and side effects
   → enforce and expand rollout
   → remove obsolete grants and retain regression tests
```

Notes:

- Audit-only is not enforcement; never report it as an active guard.
- Canaries must cover representative workflows, including infrequent jobs.
- Plan staged migration/rollback for credentials and schema grants.
- When apps hit legitimate denials, add the **exact proven permission**, never a wildcard.
- Set expirations on temporary exceptions.
- Check consistency across replicas, regions, and clusters.
- Never roll straight back to admin credentials if a new feature fails.

## 76. Review matrix: which privilege, and how is it verified?

| Layer | Desired privilege | Evidence / negative test |
|---|---|---|
| OS process | Dedicated UID/GID, non-root | Verify effective UID/GID |
| Linux capabilities | Drop unneeded capabilities | Verify effective/bounding sets |
| Syscalls/LSM | Restricted profile | Active profile + harmless denied probe |
| Filesystem | RO root FS, temp only | Write outside approved paths denied |
| Docker/Kubernetes | No privileged / host mounts | Inspect live pod/container security context |
| K8s service account | Minimal API verbs | Auth review: Secrets/Pod creation denied |
| Cloud IAM | Exact actions/resources | Effective IAM / synthetic denied actions |
| Object storage | Scoped keys/prefixes and tenants | Cross-tenant object ops rejected |
| DB | Runtime role with required grants only | DDL denied; scoped `SELECT` works |
| RLS | Tenant predicates enforced | A/B pool test; missing context denied |
| Network | Allowlisted egress destinations | Allowed/denied dummy endpoint probes |
| Queue | Publish/consume exact topics | Wrong-topic actions rejected |
| AI tool | Per-user/action/resource capability | Forged tool args / non-Permit denied |
| Error paths | Zero privilege fallbacks | Policy timeouts yield zero side effects |
| Limits | CPU/memory/time/output bounded | Oversized work rejected/terminated |
| Audit | Least-privileged log write/read | Secret redaction and policy events |

A policy sitting **only in YAML** without deployment and testing does not earn a PASS.

## 77. Common misconceptions

### "Running non-root makes injection impossible"

False. OS UIDs do not prevent user text from altering SQL/NoSQL/LDAP/XPath grammars.

### "Containers are completely secure sandboxes"

False. Containers share the host kernel and can carry mounts, capabilities, host namespaces, or powerful credentials.

### "`readOnlyRootFilesystem` blocks all data writes"

False. DBs, object storage, writable volumes, and external APIs remain writable.

### "`NetworkPolicy` stops SSRF, so URL validation isn't needed"

False. Egress is defense in depth; apps must still verify schemes, redirects, DNS/IPs, and destinations.

### "RLS replaces SQL parameter binding"

False. RLS constrains rows per policy; SQL parsers still need data separated from source.

### "A `SELECT`-only DB role cannot cause harm"

False. Unauthorized reads of sensitive data or overly expensive queries still carry high impact.

### "A service account can read config, so no other RBAC check is needed"

False. `RoleBindings`/`ClusterRoleBindings`/inherited grants can widen effective permissions.

### "Short-lived tokens are automatically low-privilege"

False. Short TTLs do not narrow a token's action or resource scope.

### "Having mTLS means end users are authorized"

False. mTLS authenticates peer workloads, not record-level user permissions.

### "A job was authorized at enqueue, so workers can skip checks"

Not always true. Design snapshot capabilities/expiry or execution-time reauthorization explicitly, along with message provenance.

### "AI-generated tool calls can be treated as permission decisions"

False. Model output is proposed action data; tool gateways need trusted principal/action/resource checks.

### "When authorization fails, fall back to Allow for availability"

False. Protected actions must run only on explicit policy Permit.

### "403 means zero side effects"

False. A DB write or queue enqueue may have happened before returning 403.

### "Scanning Kubernetes manifests tells you effective privileges"

False. Inspect deployed RBAC, IAM bindings, runtime settings, network plugins, and DB grants.

## 78. Practice exercise: designing privileges for an export system

A system has:

```text
POST /exports
    → reports-api
    → exports-queue
    → export-worker
    → reporting DB
    → object storage
    → GET /exports/{id}
```

Requirements:

- User A may export only tenant A's data.
- Workers must not read secrets belonging to the API service.
- Output objects exist at most per retention policy.
- Never use `cluster-admin` or DB superuser at runtime.
- External networking is unneeded for conversion.
- Downloads require per-resource authorization.

### Questions

1. How many runtime identities make sense? Which duties should split?
2. Does the API need queue publish or consume?
3. Which DB privileges does the worker need, and is read-only enough?
4. How should IAM for object storage constrain actions and keys?
5. How does the user's verified tenant bind to the export job?
6. If a job retries or the actor loses access post-enqueue, how is it handled?
7. Does the worker need a Kubernetes API token?
8. How do network egress rules differ between the API and worker?
9. If users submit syntax-looking `sort` or `filter` text, where is injection prevented?
10. Which tests prove tenant B's data cannot enter A's export?

### Guiding answers

- API, worker, and optional download broker receive separate identities.
- API only publishes valid requests onto the approved queue.
- Worker consumes only its own topic, reads approved DB views/tables, and writes only allowed objects.
- Jobs carry signed/verified actor/tenant/resource context or a scoped capability per policy.
- DB uses bound query values, tenant scope/RLS, and zero admin roles.
- Worker needs no K8s API token, so disable mounting.
- Worker network permits only required DB/queue/storage/collector paths, zero arbitrary Internet.
- Downloads verify the actor and exact export resource, not just knowing an object key.
- Tests cover valid A export, wrong-tenant B, malformed filters, policy timeouts, retries, object prefix denies, and zero privileged side effects.

## 79. Least privilege runtime architecture checklist

- [ ] Assets, injection entrypoints, and protected operations are documented.
- [ ] A permission matrix exists by subject/action/resource/duration.
- [ ] Every workload has its own task-scoped identity.
- [ ] Nothing runs as root/admin without reviewed, tested justification.
- [ ] Containers are unprivileged without host namespaces or broad mounts.
- [ ] Linux capabilities are maximally dropped; `no-new-privileges` evaluated.
- [ ] Seccomp/LSM policies are actively enforced on the runtime.
- [ ] Root filesystems are read-only where fitting; writable paths are minimal.
- [ ] Docker/Kubernetes sockets are never mounted into ordinary app runtimes.
- [ ] Service account API tokens are unmounted when unneeded.
- [ ] Kubernetes `Role`/`RoleBinding` verbs/resources/namespaces are tightly scoped.
- [ ] No stray `RoleBindings`/`ClusterRoleBindings` widen permissions outside policy.
- [ ] Restricted/Baseline admission policies are enforced per workload.
- [ ] Default-deny and allow `NetworkPolicy` rules are tested on the live CNI.
- [ ] Egress to cloud metadata / internal admin endpoints is blocked.
- [ ] URL fetches verify schemes, hosts, IPs, redirects, and actual connections.
- [ ] Cloud IAM actions/resources/subjects/audiences are tightly scoped.
- [ ] Runtime credentials are short-lived without static admin keys where possible.
- [ ] Secrets are excluded from envs/subprocesses/logs/tools unless essential.
- [ ] DB runtime roles are separated from migration/admin roles.
- [ ] DB grants, views, and stored procedures are reviewed for effective privileges.
- [ ] SQL/NoSQL/LDAP/XPath maintain data/query-grammar separation.
- [ ] RLS and tenant scoping are tested under the runtime role, not admin.
- [ ] Connection pools properly reset tenant/session contexts.
- [ ] API authz checks end-user actions and resolved resources.
- [ ] Queue workers check message provenance, schemas, expiry, and authorization.
- [ ] Background jobs enforce idempotency, retry/deadline caps, and resource bounds.
- [ ] Object-storage bucket/key/operation permissions stay properly scoped.
- [ ] Uploads/downloads enforce per-resource authorization and file confinement.
- [ ] Converters/native tools run sandboxed without unneeded network and with quotas.
- [ ] AI tool executors enforce verified principals and independent policies.
- [ ] Sensitive capabilities require approval / JIT grants where specified.
- [ ] Limits cap CPU, memory, processes, inputs, outputs, and concurrency.
- [ ] Denials/Indeterminate/timeouts produce zero protected side effects.
- [ ] Valid operations still succeed after tightening privileges.
- [ ] Negative tests cover forbidden DB/IAM/K8s/filesystem/network actions.
- [ ] Audit logs omit secrets, high-cardinality labels, and raw queries.
- [ ] Deployment/role/config drift has monitoring and owners.
- [ ] Temporary privilege exceptions have expirations and approvals.
- [ ] Canaries/rollbacks never widen privileges into global allow.
- [ ] Incident plans exist to revoke/rotate/isolate compromised identities.
- [ ] Findings specify effective privileges, evidence sources, and review limits.
- [ ] Post-authoring subject-matter QA is handled in its dedicated step.

## 80. Summary

**Least privilege runtime** builds a second perimeter around the application: even when bad input coerces SQL, shell, template, XML, or tool interpreters into unintended actions, the executing process never automatically possesses the keys to the host, cluster, database, cloud, or neighboring services.

Six principles to retain:

1. **Fix injection at the sink first.** Parameter binding, safe query DSLs, fixed argv, trusted templates, context-aware encoding, and parser hardening remain the primary defenses.
2. **Minimize privileges at every runtime layer.** OS UIDs, capabilities, filesystems, container security contexts, service accounts, IAM, DB roles, and network egress all need independent review.
3. **Separate identities and actions.** Web APIs, converters, URL fetchers, export workers, migration/admin jobs, and AI tool executors should never share the highest privilege set.
4. **Bind authority to real resources.** End-user principals, tenants, actions, object IDs, TTLs, and resource scopes must be verified; service-account privileges never replace end-user authorization.
5. **Prove with denials and side-effect tests.** Never inspect only YAML manifests or HTTP codes: prove out-of-scope DB/job/file/network/tool actions cannot happen, including on errors and retries.
6. **Govern the privilege lifecycle.** Inventories, owners, approvals, JIT grants, monitoring, revocation, canary/rollbacks, and incident runbooks stop permission creep.

A pragmatic workflow:

```text
Inventory entrypoints, protected assets and side effects
   → map execution identities and effective permissions
   → define minimal action/resource/time grants
   → build source/sink controls and per-resource authorization
   → enforce OS/container/DB/IAM/network confinement
   → run positive + negative privilege tests
   → deploy with review, monitor drift and rotate credentials
   → retain regression and incident lessons
```

The ultimate goal is not merely flipping processes to `non-root` or toggling a few Kubernetes flags, but **guaranteeing each component can execute only its exact permitted actions, on its exact permitted resources, within its authorized scope and lifetime**, even when untrusted data reaches a dangerous interpreter.
