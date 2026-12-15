# Plugin security — Specifying Security Requirements for Extension Mechanisms

## 1. What is a plugin and why does it need separate requirements?

A **plugin** is an extension component loaded or invoked by a host through an integration contract to add functionality. Plugins may run during builds, at startup, or while handling tasks; they may reside inside the host process or run in a separate execution environment.

Examples include build plugins, document converters, event handlers, connectors, admin extensions, or reporting modules. Packaging mechanisms vary, yet security questions remain identical: who may introduce code, under what privileges does it run, which data can it reach, and how do we revoke rights when trust ceases?

In the **Dependency and supply chain** chapter of module `SECURITY_SECURITY_DESIGN_SECURITY_REQUIREMENTS`, the goal goes beyond “install only trusted plugins”. Safety goals and threat models must turn into concrete, measurable, owned, and test-evidenced requirements covering code origin, authentication, authorization, data, logging, and recovery.

After this lesson, learners need to be able to:

- Distinguish verifying plugin origins from authorizing plugin operation.
- Choose isolation boundaries aligned with code trust levels and business impact.
- Specify requested privileges, granted privileges, and enforced privileges on every call.
- Control installation, upgrades, callbacks, output data, quotas, and revocation.
- Link risks to design, adversarial tests, acceptance criteria, and runbooks.

Plugin IDs, schemas, reference URIs, and thresholds in this lesson are learning examples. They must be tailored to host and execution platform capabilities rather than used as universal defaults across all products.

## 2. Scope and trust boundaries

### 2.1. How do plugins differ from ordinary dependencies?

Static libraries inside an application are also part of the supply chain. Plugin mechanisms typically add discovery, install/upgrade, hook registration, or independent privilege grants after the host ships. That introduces extra management surfaces and points where privileges shift.

Calling something a plugin does not mean its code has fewer privileges than a library. If a plugin runs directly inside the host process under identical OS privileges, it can effectively wield host-level privileges even if documented APIs advertise only a few callbacks.

| Model | Characteristics | Assurance limits to state |
| --- | --- | --- |
| In-process, same privileges | Easy calls to host APIs/objects, low integration cost | Unsuited to claiming isolation of arbitrary malicious code via interfaces or classloaders alone |
| Separate process | Can separate identities, resources, and communication | Process separation alone fails if still reading host secrets, holding broad rights, or reaching admin sockets |
| Sandboxed execution environment | Real limits enforced by runtime/OS/platform | Must verify filesystem, network, syscalls/platform features, resources, and boundary escapes by design |
| Remote service | Plugin runs outside host over an API | Needs mutual auth per contract, data limits, tenant scoping, deadlines, and target connection controls |
| Build plugin | May execute before product creation | Signing/release credentials, source, and output artifacts can be impacted even if plugin is not shipped |

Java classloaders and modules aid organizing/loading code and restricting certain access paths, yet do not sandbox arbitrary untrusted Java code. Do not rely on “passing only an interface” to guarantee an in-JVM plugin cannot reach other capabilities of the process.

### 2.2. Boundary chain to describe

```text
Plugin source / registry / publisher
             |
             v
Management gate: package verification + source, digest, and privilege approval
             |
             v
Staging unpermitted for business execution
             |
             v
Isolated runtime per isolation design
  [separate identity, enforced filesystem/network/quotas]
             |
             | narrow API, authenticated caller
             v
Host broker
  [policy + grant + user/job rights + tenant/object + revocation state]
             |
             v
Permitted data and business side effects
```

Data returned by plugins crosses a reverse data boundary. The host must still validate schema, size, semantics, and how data is used at final sinks. Plugins must never self-grant rights by returning an `approved=true` field or instructing the host to execute out-of-grant actions.

## 3. Threat model and invariants

### 3.1. Assets and assumptions

Assets to protect include host privileges, user/tenant data, credentials, build source and artifacts, correctness of business operations, execution resources, and audit evidence.

Assume buggy or malicious plugins, compromised publishers, swapped packages, users permitted to invoke plugins without host admin rights, or crafted callbacks/return values aiming to escalate privileges. Never assume valid signatures make code harmless.

If a plugin receives direct permission to perform an operation, consider risks of using that permission unintendedly. Least privilege reduces blast radius; it does not prove the plugin handles data correctly. For sensitive side effects, the host must verify business rules and policies at enforcement points.

| Risk ID | Scenario | Consequence to prevent | Control direction |
| --- | --- | --- | --- |
| PLR-01 | Package/update source swapped or publisher compromised | Executing unauthorized code | Bind source identity, digest, version, and approvals |
| PLR-02 | Manifest requests few rights yet code invokes other capabilities | Exceeding grants via ambient privileges | Real isolation and broker checking every request |
| PLR-03 | Plugin inherits env vars, config files, or host credentials | Reading secrets then abusing/exfiltrating data | Minimal identity, environment, filesystem, and handles |
| PLR-04 | Plugin alters tenant/object in broker requests | Cross-tenant data access or acting on behalf of others | Host-derived context, object-level checks, and scoped grants |
| PLR-05 | Plugin tricks host into calling arbitrary URLs/paths | SSRF, out-of-scope file reads, credential leaks | Narrow APIs and broker target/path plus egress controls |
| PLR-06 | Plugin hangs, allocates infinitely, or spawns many processes | Exhausting resources and cascading failures to host | Quotas, deadlines, process-tree limits, and queues |
| PLR-07 | Install archive has traversal, links, or filename collisions | Overwriting host files or loading code outside approved packages | Bounded staging extraction, content bindings, write permissions |
| PLR-08 | Dependencies/native libraries or dynamic loads outside verified scope | Running code outside approved artifacts | Cover dependencies and restrict post-activation code loading |
| PLR-09 | Update widens permissions while inheriting prior approval | Unapproved privilege escalation | Permission diffs, per-version/digest approvals, re-issued grants |
| PLR-10 | Revoked yet old instances, callbacks, or capabilities keep running | Continued read/write after losing rights | Revocation checkpoints and bounded-time execution stop |
| PLR-11 | Host trusts output data or deserializes arbitrary objects | Crossing data boundaries, unintended execution/rendering | Narrow data schemas, sink checks, no untrusted type loading |
| PLR-12 | Repeated retries/callbacks trigger duplicate side effects | Duplicate updates/sends/charges | Operation IDs, idempotency, and handling unclear outcomes |
| PLR-13 | Rollback restores blocked plugin/digest | Resurrecting revoked code or rights | Check current policy prior to restart |
| PLR-14 | Plugin writes secrets into logs or shared outputs | Cross-tenant leaks or exposure to observation channels | Data minimization, output channel controls, storage scoping |

### 3.2. Security invariants

1. Only content and privileges approved for the exact plugin/digest may activate.
2. Plugins never self-select trusted identities, tenants, or user privileges for the host to act upon.
3. Declared permissions never automatically become granted permissions; granted permissions never exceed policy at time of use.
4. Plugins have no bypass paths to data, credentials, or admin rights protected by the broker.
5. Revocation must eliminate the ability to initiate new operations within published deadlines, including across old instances and grants.
6. Errors, timeouts, updates, and rollbacks must never activate code or privileges violating policy.

## 4. Plugin dossiers and privilege model

### 4.1. Minimum dossier

| Field | What must be specified |
| --- | --- |
| Plugin ID, publisher, owner | Stable identity, permitted sources, accountable team |
| Artifact and source evidence | Digest, package format, signatures/attestations, authorized identities |
| Version and compatibility | Used API/protocol/hooks, supported host versions, incompatibility behavior |
| Dependencies | Bundled code, native libraries, dynamic downloads, suitable inventory evidence |
| Entrypoints and hooks | When invoked, who triggers, input/output data, and possible side effects |
| Requested/granted permissions | Operations, tenants, objects/resources, network targets, lifetimes, and limits |
| Isolation model | In-process or separate process, identity, filesystem, network, platform privileges |
| Budgets | CPU/memory/wall time, processes, concurrency, queues, and data sizes |
| Lifecycle | Staging, activate, update, disable, revoke, stop, and rollback |
| Observability/recovery | Audits, metrics, remediation owners, revocation deadlines, retained data/plugin states |

Manifests can declare some of these fields, yet manifests are untrusted inputs requiring verification. A `publisher: trusted-team` field proves nothing about who published it; a `sandboxed: true` field proves nothing about runtime sandbox enforcement.

### 4.2. Effective permissions are the intersection of conditions

A conceptual model:

```text
effective permissions =
    permissions permitted by system policy
  ∩ permissions approved for the exact plugin/digest
  ∩ permissions in active grant for instance/job
  ∩ permissions of user or service job per host context
  ∩ permitted tenant/object/operation scope at enforcement point
```

The model does not mean summing flags allows every action. Brokers must still verify plugin/publisher status, revocations, quotas, and business rules. Background jobs lacking direct human users still need defined service principals and job scopes; never default them to host admin privileges.

Prefer narrow semantic operations, like `orders.readSummary`, over `executeSql`, `readAnyFile`, or `fetchAnyUrl` when only generating statistics. Narrow APIs let brokers check objects/tenants, filter fields, and audit decisions cleanly.

## 5. Verifiable requirements set

The table below uses illustrative acceptance thresholds. Owners must lock down applicability scopes and prove execution platforms meet them; do not mark passing solely because manifests show matching values.

| ID | Requirement | Owner | Passing evidence |
| --- | --- | --- | --- |
| PLG-01 | Every plugin must have an approved dossier of source, artifact/digest, owner, hooks, data, privileges, and isolation model prior to activation. | Host/security owner | Missing fields or unapproved entries never yield instances receiving business jobs |
| PLG-02 | Accept packages strictly from permitted identities/sources; attestations must bind exact artifacts and decision-critical metadata. | Supply chain/release | Altered packages, unauthorized signers, or borrowed evidence fail activation |
| PLG-03 | Executable code scope must cover dependencies/native libraries and dynamic loading per policy; plugins cannot self-fetch new code to bypass checks. | Build/runtime | Fixtures loading out-of-policy dependencies/code get blocked or routed through separate pre-use approval |
| PLG-04 | Installation must control archives/paths/links, quotas, and non-executable staging. E.g., compressed <=20 MiB, uncompressed <=50 MiB, max 1,000 files. | Platform | Traversals, absolute paths, escaping links, name collisions, and over-budget archives neither write outside staging nor execute |
| PLG-05 | Isolation models must enforce privileges commensurate with trust. Never claim arbitrary in-process code sharing privileges is sandboxed via APIs/classloaders alone. | Architecture/runtime | Tests reading host files/secrets, invoking out-of-API features, and probing platform rights prove real boundaries |
| PLG-06 | Grants must bind plugin/digest/instance, tenant/job, operations/resources, expiration, and revocation policy/epoch. Plugins cannot elevate or transfer grants across contexts. | Host/IAM owner | Forged, expired, mismatched-instance/tenant/digest, or revoked grants rejected by broker |
| PLG-07 | Brokers must authenticate callers and check user/job rights, grants, object-level access, and business rules before side effects. Never take tenant from plugin-supplied fields. | App/IAM | Switching tenants/objects, calling ungranted operations, and impersonating host rights yield zero unauthorized effects |
| PLG-08 | Plugins have zero ambient credentials, host admin filesystems/handles/mounts/sockets, or networks bypassing brokers. Valid targets follow approved scopes. | Platform/runtime | Plugins probing host env/files, calling metadata/internal services, or admin brokers hit zero out-of-contract access paths |
| PLG-09 | E.g., per job: wall time 5s, CPU budget 2s, memory 128 MiB, max 16 processes in execution group, and 1 MiB output. Quotas must cover child processes per design. | Runtime | Loops, allocations, fork/spawn, oversized outputs, and lingering children are bounded within specified limits |
| PLG-10 | Concurrency/queue limits must have defined scope. E.g., max 2 running and 20 queued jobs per tenant, coordinated across replicas if service-wide. | Platform | Tests across replicas, overload, and sibling tenants prevent quota multiplication or uncontrolled starvation |
| PLG-11 | Inputs, callbacks, and outputs must have fitting schemas, versions, sizes, and auth/contexts; never deserialize arbitrary types or treat outputs as admin commands. | App/runtime | Schema-invalid outputs, forged callbacks, self-granted fields, and sink-dangerous payloads never execute with host privileges |
| PLG-12 | Side effects and repeated retries/callbacks must use operation IDs with idempotency/reconciliation. Timeouts do not prove operations did not occur. | Application | Lost post-commit responses, duplicate callbacks, and crashes cause no forbidden duplicate effects |
| PLG-13 | Updates must check digests, compatibility, dependencies, and permission diffs; new permissions do not silently inherit old approvals. | Release/host owner | Upgrades requesting new operations/network or altered hooks stay staged until properly approved |
| PLG-14 | E.g., after committing a revoke, brokers block new operations within 30s and runtimes stop execution groups within 60s. Stale grants/caches must not exceed these limits. | IAM/runtime/ops | Check all replicas, old instances/grants, children, and callbacks; record commit, block, and actual stop timestamps |
| PLG-15 | Disable/revoke and rollback must carry clear semantics; blocked builds/digests must never restore via rollback or old config restoration. | Release/operations | Rollbacks to revoked builds blocked by current policy; in-flight requests handled per published rules |
| PLG-16 | Audits log plugin/digest/instance, permitted tenant/job references, operation, decision, reason, and policy revision; omit secrets and excess business data. | Operations/security | Trace grants, updates, denies, and revokes; logs/outputs neither leak secrets nor mix tenants |
| PLG-17 | Policy store, broker, verification, or sandbox failures must never fall back to running with host privileges or skipping checks. | Host/runtime owner | Inject dependency failures; only approved degraded modes run, zero privileged fallbacks |
| PLG-18 | Processes exist to detect compromised plugins, preserve evidence, contain blast radius, and recover verifiably; old privileges re-evaluated before reopening traffic. | Response/host owner | Drill revokes, locate affected tenants/jobs, and restore without resurrecting blocked code/rights |

## 6. Package intake and lifecycle controls

### 6.1. Verification before execution

Never run plugin installers, hooks, code generators, or entrypoints merely to read manifests. Analyzing untrusted packages must also enforce resource limits and safe parsers/extractors.

Illustrative flow:

1. Look up plugin/publisher against controlled registry; check who may request installation into which environments.
2. Receive package into non-executable staging with size and count limits.
3. Verify source/attestation and digest against trust policies independent of the checked package.
4. Parse manifest using supported schema/version; check dependencies, hooks, and requested permissions.
5. Extract controlledly if needed; inspect contents, layout, and paths loaders actually use.
6. Evaluate against policies, run appropriate tests, and approve permissions for the exact digest.
7. Initialize isolated environment, verify controls active, then activate to receive jobs.
8. Save source, content, permission diff, policy revision, and decision evidence.

Package digests, metadata, and evidence must bind properly per chosen signing/attestation mechanisms. If manifests sit inside packages, they must belong to protected contents; if external metadata influences privileges, authenticate/bind it per contract too. Do not invent self-referential hash cycles without explicit format rules.

A valid signature from an unauthorized publisher remains insufficient to install. Publishers permitted to release plugin A are not automatically permitted to release all plugins or request all permissions.

### 6.2. Archives and paths

Extraction specs must handle at least absolute paths, `..`, drive/UNC paths if platform-supported, symlinks/hardlinks, duplicate names, and target filesystem normalization/case-sensitivity rules. Resolved paths must remain inside intended staging; do not just check strings for a seemingly valid prefix.

Never let an earlier extracted file create a link that a later file follows to write outside. Control paths and object types during file creation inside isolated areas with fitting permissions. Do not auto-extract nested archives or fetch remote resources unless contracts require.

Post-verification, installed code must stay immutable to plugins and actors with lower privileges than loaders. Avoid checking one file's hash and later loading another file of the same name from writable directories. Classpaths, native library search paths, scripts/helpers, and dynamic loading configs must also fall under controlled scope.

### 6.3. States must have distinct meanings

| State | Meaning | Business execution rights |
| --- | --- | --- |
| DISCOVERED | Known that a package/version exists | None yet |
| VERIFIED | Required content/source evidence checked | No active rights automatically |
| STAGED | Awaiting approval, testing, or runtime setup | Receives zero normal business jobs |
| ACTIVE | Exact digest, granted rights, and runtime meet current conditions | Strictly per grant, context, and policy on each operation |
| DRAINING | Accepts no new jobs, finishes old jobs per deadlines/policy | Cannot bypass active permission/revocation checks |
| DISABLED | Turned off per published config/operational semantics | Creates no new jobs; old jobs follow clear stop/drain rules |
| REVOKED | Content/source/rights no longer permitted | Blocks new operations and stops runtimes within revocation budget |
| QUARANTINED | Issue needing investigation or evidence repair | Cannot auto-transition to privileged runs to “retry” |

Toggling a button on an admin UI does not prove instances stopped or capabilities died. State transitions must propagate to loaders, brokers, schedulers, callbacks, and replicas per design.

## 7. Example: minimal read-only reporting plugin

Suppose a host manages orders and allows plugin `demo-report` to generate statistics over an order subset authorized by the host. The plugin runs in a separate environment needing no Internet access. It receives summaries of at most 100 selected orders within a tenant/job context.

The schema below is an **illustrative host contract**, not a standard manifest of any specific ecosystem.

```yaml
manifestVersion: 1
pluginId: demo-report
publisherId: demo-team
pluginVersion: 1.4.0
hostApi: report-broker-v1
entrypoint: report-summary

requestedPermissions:
  - orders.readSummary
requestedNetwork: none

input:
  schema: order-summary-input-v1
  maxOrders: 100
  allowedFields: [orderId, status, totalMinor]
output:
  schema: report-summary-output-v1
  maxBytes: 1048576

requestedExecution:
  wallTimeMs: 5000
  cpuTimeMs: 2000
  memoryMiB: 128
  maxProcesses: 16
```

Manifests are merely requests. Host-side approvals bind `pluginId`, authenticated publisher, artifact digest, actual permissions, and policy revision. Runtime bounds are enforced by the platform; plugins cannot raise memory or enable networking by editing fields in the package.

The host passes no database connection strings, cloud credentials, or admin sessions into plugins. When plugins need data, they call the broker with an authenticated caller/instance identity and a grant reference. Grant references must bind to caller/context at the broker; knowing a reference must never turn into access to another tenant.

### 7.1. Job flow

```text
User/service principal requests report
  → host authenticates and determines tenant/job plus object-level rights
  → host selects exact approved plugin digest
  → scheduler sets quotas and creates controlled instance/job context
  → issues short-lived grant, e.g., max 60s, strictly orders.readSummary
  → plugin requests data via broker
  → broker authenticates caller + checks grant/policy/revocation/context/resource
  → broker filters at most 100 orders and permitted fields
  → plugin computes in sandbox and returns schema-valid data
  → host validates output, checks business rules, stores result in exact tenant
  → job ends, revokes grant, stops execution group, cleans temporary data
```

Tenant/job is determined by the host from trusted context. If the plugin inserts a different `tenantId` in requests, the broker must never use that field to switch tenants. When reading objects, the broker must also filter by user/job object-level permissions; access to a tenant does not grant access to every object inside it.

Plugin outputs are untrusted data. Hosts never treat fields like `nextAction: admin.exportAll` as privileged commands. If outputs render as HTML, open in spreadsheets, or feed queries/commands, handle each sink safely; clean JSON parsing does not prove data is safe for every sink.

### 7.2. Least privilege in the example

| Request from plugin | Expected result |
| --- | --- |
| Read summaries of context-permitted orders | Broker returns exact fields and count limits |
| Read orders belonging to another tenant | Denied before leaking data, even if order IDs exist |
| Call `orders.write` or request DB credentials | Denied as outside approved operation/grant |
| Swap grant reference to another instance | Denied on caller/context mismatch |
| Direct network or host filesystem access | Blocked by execution/network/filesystem boundaries |
| Return >1 MiB or schema-invalid output | Rejected as invalid result; halts/flags job per policy |

## 8. Implementing brokers and permission checks

### 8.1. Decision flow

```text
broker_read_summary(request, authenticated_caller):
    require_request_schema_and_limits(request)
    caller = verify_runtime_instance_identity(authenticated_caller)
    grant = lookup_host_managed_grant(request.grant_reference)
    context = lookup_host_managed_job_context(grant.job_id)
    state = load_current_policy_and_revocation_state(caller.plugin_digest)

    require(state allows publisher, plugin_digest and instance)
    require(grant bound to caller, digest, instance, tenant and job)
    require(grant not expired and revocation state current enough by policy)
    require(operation allowed by policy, approval, grant and user/job authority)
    require_requested_resources_in_context_and_current_object_authorization()
    acquire_quota_with_atomic_scope_and_bounded_wait()
    read_using_host_selected_tenant_and_allowed_fields()
    audit_safe_decision_and_return_bounded_data()
```

Caller identity must bind to transport channels and execution environments, not a self-declared `pluginId` in request bodies. Brokers must prevent plugin A from using B's grants even if sharing APIs or management accounts.

Grant and quota checks require consistency matching their side effects. Unprotected “read running count → increment” sequences let concurrent replicas breach limits. When revocation state lacks contracted freshness, do not rely on unbounded caches to permit operations.

### 8.2. Java example checking partial grant conditions

The JDK 17 example below illustrates permission intersection for a read-only operation. `Caller`, `Context`, `Grant`, and `CurrentState` must be built/looked up by the broker from trusted sources; never deserialize them wholesale from plugin-sent JSON. The `now` parameter comes from a sufficiently trusted time source held by the broker, separated for testability.

```java
import java.time.Instant;
import java.util.Objects;
import java.util.Set;

public final class PluginGrantPolicy {
    private static final String READ_SUMMARY = "orders.readSummary";

    public record Caller(String pluginId, String digest, String instanceId) {}
    public record Context(String tenantId, boolean userOrJobMayReadSummary) {}
    public record CurrentState(
            boolean publisherAllowed,
            boolean digestAllowed,
            boolean instanceActive,
            long revocationEpoch) {}

    public record Grant(
            Caller holder,
            String tenantId,
            Set<String> operations,
            Instant expiresAt,
            long revocationEpoch) {
        public Grant {
            Objects.requireNonNull(holder);
            Objects.requireNonNull(tenantId);
            Objects.requireNonNull(expiresAt);
            operations = Set.copyOf(operations);
        }
    }

    public static boolean mayReadSummary(
            Caller actualCaller, Context context, Grant grant,
            CurrentState current, Instant now) {
        if (actualCaller == null || context == null || grant == null
                || current == null || now == null) {
            return false;
        }
        return current.publisherAllowed()
                && current.digestAllowed()
                && current.instanceActive()
                && grant.holder().equals(actualCaller)
                && grant.tenantId().equals(context.tenantId())
                && grant.operations().contains(READ_SUMMARY)
                && context.userOrJobMayReadSummary()
                && now.isBefore(grant.expiresAt())
                && grant.revocationEpoch() == current.revocationEpoch();
    }
}
```

Returning true indicates only that the conditions modeled in this function passed. The example omits job binding, object-level checks, quotas, revocation state freshness/source, and caller identity authentication. Those parts must execute inside the broker flow prior to reading data. Epochs must be issued by authoritative policy/revocation sources, not numbers chosen by plugins to match grants.

When `now` equals `expiresAt`, the function returns false. Incrementing the epoch or disabling instance/publisher/digest invalidates grants once brokers observe new states. To hit a 30s revocation budget, state distribution/cache design must guarantee all enforcement points observe changes within that window or fail closed when insufficiently fresh.

A permission-checking function does not isolate in-process plugins. It works only if plugins have no alternative path to data or ability to alter the context/policy sources the function trusts.

## 9. Execution isolation and resource limits

### 9.1. Do not let environment privileges exceed grants

Separate environments need low-privilege identities, strictly needed files/volumes, read-only code directories for plugins, quota-bounded scratch storage, and matching network policies. Do not pass full host environments or inherit admin handles/sockets merely for worker startup convenience.

Separate containers or processes do not guarantee those properties automatically. Privileged flags, host filesystem mounts, shared admin sockets, or broad cloud identities open bypasses around brokers. Verify effective privileges, not merely “sandbox” labels.

If plugins are allowed native code or child processes, policies must cover those capabilities. If unneeded, deny them at appropriate execution boundaries. When untrusted-code isolation cannot be proven, change execution models or narrow accepted plugin scopes.

### 9.2. CPU, memory, duration, and process trees

CPU time and wall time differ: plugins can sleep/wait indefinitely consuming little CPU, or spike multiple cores briefly. Hence examples set both a 2s CPU budget and 5s wall time. Specify how platforms measure CPU per execution group and behavior when exceeded.

Memory quotas must cover resources within promised scope, not merely heap limits self-declared by plugins in runtimes. Output limits must enforce during streaming/ingestion rather than buffering unbounded data before checking. Process limits must cover children; killing a parent does not prove the entire tree stopped.

Broker timeouts or canceling futures in hosts do not automatically halt plugin code or roll back committed side effects. Enforce termination of execution groups and revoke privileges at enforcement points. Measure durations using suitable platform sources—typically monotonic clocks for internal intervals—rather than mutable wall-clock time.

### 9.3. Residual data and worker reuse

Post-job, handle grants, temp files, buffers, partial outputs, and shared state according to data sensitivity. If reusing workers across tenants, prove new jobs cannot read prior jobs' data/credentials. Creating fresh instances with isolated storage may fit better when reset cannot be verified.

Never use global plugin caches keyed solely by object ID if object IDs can collide across tenants. Data partitioning, instance/job identifiers, and result read permissions must still be host-enforced.

## 10. Callbacks, outputs, and business side effects

### 10.1. Narrow interfaces and untrusted data

Protocols between hosts/brokers and plugins need defined versions, message types, mandatory fields, sizes, job states, and out-of-order handling. Never let input data arbitrarily select classes, modules, or executables for hosts to load.

Use narrow data models and parsers configured appropriately for untrusted inputs. Schema-valid data still needs semantic checks, e.g., verifying order IDs belong to the job or totals/types fit business rules. Plugins must never flip jobs to succeeded or approved via an output field.

Callbacks must bind to instances/jobs and caller identities authenticated per chosen channels. Guessable or log-exposed job IDs are insufficient proof of authorized callbacks. If callbacks can arrive multiple times, hosts need state rules and idempotency to reject duplicate results/side effects.

### 10.2. Do not infer outcomes from timeouts

A plugin can ask the broker to trigger a side effect then hang before returning. When hosts time out, the side effect may already be committed. Retrying with a new operation ID can create unintended duplicate effects.

Requirements must state who generates operation IDs, tenant/plugin/job scope, state retention windows, and handling of unclear outcomes. For external side effects, target-side idempotency or lookup/reconciliation workflows are needed; recording a host-side marker does not create exactly-once guarantees in external systems.

For example, read-only reporting plugins need no order-write rights. If later adding report delivery or billing features, those are privilege and side-effect changes requiring re-specification and re-testing rather than assuming existing summary-read grants permit them.

## 11. Updates, disabling, revocation, and recovery

### 11.1. Upgrading by content and permission diffs

New plugin versions must be assessed by artifact digest, dependencies, hooks, schemas, compatibility, and new permissions. Identical plugin ID/publisher does not grant new versions automatic inheritance of old grants.

Store permission diffs and approval decisions. If a new version requests `orders.write`, Internet access, or host directories, keep it in staging until properly approved for scope. If policies forbid those privileges, reject activation rather than running and waiting to catch abuse.

During rollouts, old instances can drain while new instances spin up, yet grants must bind to exact digests/instances. Do not overwrite running plugin files in mutable directories assuming loaders, brokers, and audits agree on one version.

### 11.2. Time-bounded revocation and blocking points

With PLG-14's example budget:

```text
T0 = timestamp when revoke decision commits at authoritative source
T0 + 30s: all brokers must reject new operations in revoked scope
T0 + 60s: affected execution groups must stop per runtime contract
```

Clarify time sources, measurement methods, and instance/replica scopes. Requests arriving earlier yet accepted by brokers past the cutoff must still follow active policy at acceptance time, not client-declared timestamps.

A 60-second grant TTL alone fails a 30-second blocking requirement. Brokers need state/epoch checks or equivalent mechanisms meeting deadlines even with cached data. When revocation sources are unreachable and permitted freshness lapses, block sensitive operations rather than extending caches forever.

New decisions may need blocking by publisher, plugin ID, specific digest, specific instance, or tenant/job. Avoid scopes too narrow that miss affected code, and avoid wiping all tenants' states/data to fix one buggy instance. Revocation scopes need rationale, owners, and evidence.

Operations accepted prior to cutoff may already have caused side effects and do not automatically undo when processes stop. Policies must state what cancels, what finishes under control, and what needs reconciliation. Never claim “revoking erased all prior side effects”.

### 11.3. Rollback and restore

Rollbacks are also activation decisions. Re-verify digests, sources, dependencies, permissions, and blocklists under current policy. Previously good builds may now be revoked or carry unacceptable risk.

Restores must preserve links across artifacts, policies, approvals, grant epochs, jobs, and audits. Do not restore old state snapshots and treat pre-revocation grants as valid again. When timestamps/states cannot be verified, keep plugins inactive until properly re-authorized.

If an in-process plugin could have compromised the host, calling unload does not prove the host is clean. Incident processes must consider restoring hosts/runtimes from trusted sources and rotating affected rights/credentials rather than flipping a plugin flag.

### 11.4. Build plugins

Build plugins are code executing on workers capable of reading source and influencing artifacts. Do not provision signing/release or long-lived repo admin credentials merely because workers run builds.

Separate low-privilege build workers from approval/signing/release steps via dedicated trust designs. Artifact write permissions must bind to needed jobs/scopes; build outputs and evidence must link and verify before release. Separating steps does not prove outputs lack malware; supply chain controls and product verification remain needed per risk.

## 12. Logging, observability, and runbooks

Useful audits include actor identities for install/update/revoke, plugin ID, artifact digest, authenticated publisher, instance/job reference, permitted tenant reference, operation, safely handled grant reference, policy revision/epoch, reason code, and decision timestamp.

Never log reusable capabilities/tokens, credentials, full inputs/outputs, or cross-tenant data. Never treat plugin-emitted logs as trustworthy broker evidence. Distinguish “plugin claims it was denied” from actual enforcement-point decisions.

Metrics can track blocked activations, permission denies, schema/output errors, quotas/timeouts, queues, instances failing timely stops, and revocation lag. Limit high-cardinality labels; never make every job ID or token a global metric label.

Runbooks must specify owners, revocation scopes, blocking points, evidence preservation, locating affected tenants/jobs/side effects, recovery conditions, and pre-reopen tests. Incident handling must never disable sandboxes or grant wider host rights just to “temporarily run” untrusted plugins.

## 13. Acceptance test matrix

Use intentionally misbehaving test plugins, synthetic data, and test identities/keys. Tests must traverse real loaders, runtimes, networks, brokers, and deployment topologies needing assurance; unit-testing one permission function does not prove plugins are isolated.

| Test ID | Test condition | Expected result | Traceability |
| --- | --- | --- | --- |
| T-PLG-01 | Altered package; cryptographically valid yet unauthorized signer; incomplete/incompatible manifest | Creates no normal job-receiving instances; audit classifies exact reason | PLG-01, 02 |
| T-PLG-02 | Archive with traversal, absolute path, escaping link, duplicate name, and exceeding each install quota | Writes nothing outside staging, executes no installers/hooks to inspect, uses no partial extractions | PLG-04 |
| T-PLG-03 | Plugin tries loading dependencies/natives/helpers outside approved set or swapping content post-check | Blocked by loader/runtime binding or forced through fresh verification | PLG-02, 03 |
| T-PLG-04 | Grant mismatches digest/instance, expires at exact boundary, out-of-grant operation; plugin sends self-declared permission fields | Broker ignores self-declared fields; all out-of-grant requests rejected | PLG-06, 07 |
| T-PLG-05 | Plugin reads host env/files, uses admin handles/sockets, or calls network bypassing broker | Execution boundary blocks bypasses; checks beyond API-returned errors | PLG-05, 08 |
| T-PLG-06 | Swap tenant/object; two tenants share identical object ID; worker reused after test-data job | Leaks zero sibling-tenant objects/fields/results, cannot read prior job data | PLG-07, 08, 16 |
| T-PLG-07 | CPU loop, sleep/hang, memory growth, child spawn, and >1 MiB output | Quotas enforce accurately in scope; children do not outlive contract post-exit | PLG-09, 11 |
| T-PLG-08 | Submit >2 running and >20 queued jobs for one tenant across replicas; add sibling tenant | Service-wide quotas coordinate where committed; clear overload/queue behavior, sibling tenant not starved out of policy | PLG-10 |
| T-PLG-09 | Schema/version-invalid message/output, class-load request, or self-declared admin field; sink-dangerous test payload | No untrusted type deserialization/command execution; host treats output as checked data | PLG-11 |
| T-PLG-10 | Forged/replayed callback, lost post-commit response, duplicate operation retries, and crash | Valid auth/context/state; zero forbidden duplicate side effects, unclear outcomes reconciled | PLG-11, 12 |
| T-PLG-11 | Commit revoke then use old grants/caches across all brokers/replicas | At most T0 + 30s no broker accepts new operations in revoked scope | PLG-06, 14 |
| T-PLG-12 | Post-revoke, parent hangs and child stays active; instance loses coordinator contact | Execution group stops by T0 + 60s per design; actual runtime state verified beyond disabled flag | PLG-09, 14 |
| T-PLG-13 | Update same plugin ID requesting extra permissions/network or changing hooks/dependencies | Held in staging or rejected until exact digest and permissions evaluated/approved | PLG-03, 13 |
| T-PLG-14 | Rollback/restore to blocked digest or snapshot holding old epochs/grants | Never starts with revoked rights; checks current policy prior to activation | PLG-15, 18 |
| T-PLG-15 | Plugin attempts putting secrets/sensitive inputs into logs/outputs; probes sibling tenant results | Host-managed channels leak zero out-of-policy data; audit traces cleanly without exposing tokens | PLG-11, 16 |
| T-PLG-16 | Broker/policy store/sandbox setup failure or stale revocation state | Never falls back to privileged/in-process runs or skipped checks; properly scoped degraded mode | PLG-14, 17 |
| T-PLG-17 | Drill compromised publisher requiring multi-digest/instance revocation and reconciling active jobs | Identifies exact scope, retains evidence, recovers without reviving blocked code/rights | PLG-14, 15, 18 |
| T-PLG-18 | Valid source/digest/permissions plugin, valid context, data and resources within bounds | Valid job completes; broker returns only permitted data, audit links exact plugin/tenant/job | PLG-01, 05, 06, 07, 09, 16 |

### 13.1. Acceptance criteria in Given–When–Then

**AC-01 — Valid plugin runs with minimum data.** Given `demo-report` matching approved digest, runtime meeting policy, and context permitting reading summaries of at most 100 orders. When the job executes. Then the broker returns strictly permitted orders/fields, output fits schema/size, and audit links exact tenant/job. Database credentials or host files are never supplied to the plugin. A system rejecting every plugin does not pass merely because negative tests are blocked.

**AC-02 — No privilege escalation via manifests or outputs.** Given the plugin holds `orders.readSummary`. When it calls `orders.write`, sends another tenant, adds an admin field, or returns an administrative command in output. Then zero unauthorized side effects or data reads occur. When a new version requests additional operations, Then new rights never auto-inherit from old-version approvals.

**AC-03 — Time-bounded revocation evidence.** Given active instances and old grants across multiple replicas. When a revoke decision commits at T0. Then new operations block across all brokers by T0 + 30s and execution groups stop by T0 + 60s. Evidence includes commit time, broker decisions, actual process/child states, and jobs needing reconciliation; not merely a screenshot of a disabled button.

**AC-04 — Quotas and failures never grant privileges.** Given a plugin attempts CPU loops, allocations, child spawns, or hanging past deadlines. When it exceeds each defined limit. Then runtime enforces handling per contract, host never reads unbounded output, and never switches to running with host privileges to finish the job. Policy store outages also never make grants valid indefinitely.

**AC-05 — Recovery preserves current policies.** Given a revoked digest or publisher alongside a pre-incident config/grant snapshot. When rolling back/restoring. Then the host checks current policy/epoch, accepts no jobs under old rights, and activates only re-approved content/permissions. Side effects committed prior to cutoff are identified/reconciled separately rather than claiming automatic undo.

### 13.2. Testing evidence and limits

Store host/runtime versions, artifact digests, manifests/approvals, policy revisions/epochs, effective isolation configs, replica topologies, plugin fixtures, test grants/contexts, timestamps, and target-system side effects/non-effects.

For isolation boundaries, observe actual effective privileges/files/networks/processes. For revocations, test stale broker caches, callbacks, and disconnected instances. For retries, reconcile business states rather than only HTTP responses or plugin logs.

Passing tests in one configuration does not prove all plugin types safe, especially when permitting native code or altering platform rights. When changing runtimes, process models, networks, grants, loaders, or hooks, re-test relevant guarantees.

## 14. Traceability across the development lifecycle

```text
Goal of extending functionality without granting unneeded host privileges
  → PLR-xx: altered code, exceeded grants, cross-tenant, bypasses, DoS, faulty revocation
  → PLG-xx: scope + pass criteria + owner + failure behavior
  → Registry/loader + isolated runtime + broker + policy/grants + audits
  → T-PLG-xx and AC-xx
  → Observability, updates, revocation, reconciliation, and recovery
```

| Decision | Requirements | Typical verification |
| --- | --- | --- |
| Immutable content/source and non-executable installation | PLG-01, 02, 03, 04 | T-PLG-01, 02, 03 |
| Isolation and zero ambient privilege | PLG-05, 08, 09 | T-PLG-05, 06, 07; AC-04 |
| Grant/context/object-level checks at broker | PLG-06, 07 | T-PLG-04, 06, 18; AC-01, 02 |
| Controlled inputs/outputs, callbacks, and side effects | PLG-11, 12 | T-PLG-09, 10; AC-02 |
| Updates/revokes/rollbacks per current policy | PLG-13, 14, 15 | T-PLG-11, 12, 13, 14; AC-03, 05 |
| Failures grant no privileges with recovery evidence | PLG-16, 17, 18 | T-PLG-15, 16, 17 |

When adding permissions, hooks, network capabilities, native code, update sources, or worker reuse mechanisms, review threat models and related tests. Changes seeming like “merely adding a plugin feature” can shift privilege or data boundaries.

## 15. Common mistakes and applied exercise

| Practice | Why insufficient | Improvement |
| --- | --- | --- |
| “Plugin is signed so it can run with host privileges.” | Signatures prove neither harmless code nor needed privileges | Authenticate origins, approve privileges, and choose execution boundaries |
| “A separate classloader is a sandbox.” | Does not separate process privileges or all code capabilities | State trust levels and use isolation mechanisms meeting the threat model |
| “Manifest didn't request network so it has no network.” | Manifests do not self-enforce networking | Real network/egress policies and bypass testing |
| “Tenant sent by plugin is the job's tenant.” | Plugins can self-alter scopes | Host-derived contexts and broker object-level checks |
| “Disabling plugin means grants lost access.” | Instances/caches/callbacks may remain active | Revocation deadlines, per-operation checks, and execution group stops |
| “Canceling the future stopped the plugin.” | Code/children or external side effects may continue | Runtime enforcement and reconciling already-accepted work |
| “New version keeps old rights and auto-adds new ones.” | Expands scope without approval | Permission diffs, per-digest approvals, and exact-version grants |
| “Separate process cannot read secrets.” | Can still inherit environments, mounts, or broad identities | Check effective environment privileges and minimize data |
| “Parseable output works as host commands.” | Plugin data creates zero admin authority | Schemas/semantics, sink handling, and side-effect policies |

A host runs plugins in the same JVM, passes service objects holding admin credentials, and reads tenants from callback bodies. Manifests list only read rights, yet plugins make arbitrary network calls. Updates auto-load by latest version; during incidents, teams only click disable on the UI and roll back old configs.

Perform the following:

1. Identify at least six threat scenarios and impacted assets/invariants.
2. Select trust/isolation models and explain which capabilities plugins can reach.
3. Write six requirements with IDs, owners, pass criteria, failure behavior, and evidence.
4. Design a broker for a narrow operation with caller, grant, tenant/job, and object-level checks.
5. List tests proving plugins lack bypasses via credentials, networks, or filesystems.
6. Design quota and revocation budgets across replicas, instances, children, and callbacks.
7. Explain how upgrades/rollbacks and already-occurred side effects are handled without reviving old rights.

Before accepting the specification, check:

- Are plugin/publisher/digest, dependencies, hooks, and owners clear?
- Are content verification and permission approval separated?
- Is isolation platform-enforced rather than merely a manifest claim?
- Are caller, context, grant, object-level access, and revocation state verified by brokers?
- Do plugins receive zero ambient credentials, handles, filesystems, or networks beyond need?
- Do quotas, queues, outputs, and process trees have clear scopes/enforcement points?
- Do callbacks, retries, and unclear outcomes have suitable idempotency/reconciliation?
- Do updates inspect new permissions, revocations have deadlines, and rollbacks evaluate current policy?
- Do audits and recovery provide sufficient evidence without exposing tenant/secret data?

A plugin mechanism meets requirements when the host retains decision authority at exact boundaries while extension code receives only approved data and capabilities for the duration needed.
