# system-probe Prerequisites, eBPF, and OS-Specific Permissions

A host with a running Datadog Agent, steady CPU metrics, and successfully delivered logs can still lack network data. Cloud Network Monitoring requires additional components and prerequisites beyond an ordinary metric-collecting integration.

On Linux, the observation path may depend on eBPF along with kernel access permissions. On Windows, collection uses a corresponding driver. In containers, process privileges, namespaces, mounts, and deployment policies continue to affect observability.

This lesson belongs to the **Network and Dependencies** section of the Datadog curriculum. You will identify prerequisites for running `system-probe` by environment, classify failures, and verify network data using a known activity flow.

Product details are referenced as of **2026-11-29**. Before deployment, consult documentation matching your chosen Agent, OS, kernel, Helm chart, or Operator version.

## 1. Learning objectives

After this lesson, you can:

- Explain the role of `system-probe` in the network data collection path.
- Distinguish Cloud Network Monitoring prerequisites from other features that also use `system-probe`.
- Build an environment checklist for Linux, Windows, and containers.
- Understand the relationship between kernel, eBPF loader, BTF, headers, and compatibility mechanisms.
- Distinguish OS privileges, container capabilities, Kubernetes RBAC, and data-ingestion permissions.
- Isolate failures at admission, startup, probe attachment, internal IPC, or egress.
- Validate with a real connection and clearly document observation limits.

This lesson does not require opening up all host permissions just for quick testing. The goal is knowing which component needs which privileges and confirming evidence along the right collection path.

## 2. Where does system-probe sit in the data pipeline?

A conceptual model for network observation:

```mermaid
flowchart LR
    A[Workload network activity] --> K[Supported kernel or driver]
    K --> S[system-probe and related modules]
    S --> C[Agent component ingesting data]
    C --> T[Attach resource context and tags]
    T --> E[Delivery path to Datadog]
    E --> U[Network observability UI]
```

This is a model for layered investigation, not a fixed process diagram across all Agent versions.

Importantly, each arrow can fail independently:

- The workload has not generated traffic during the inspected interval.
- The kernel or platform does not support the required mechanism.
- The module is not enabled or the probe failed to load.
- The Agent component cannot read data from `system-probe`.
- Metadata failed to identify the endpoint.
- Data is not reaching the right Datadog site.
- The final query filters the wrong scope.

An overall healthy Agent status does not by itself prove every step succeeded.

### 2.1. Separating elevated-privilege components from others

According to the default model Datadog describes, the Linux Agent typically runs as user `dd-agent`, while `system-probe` runs as `root`. On Windows, `system-probe` uses `LOCAL_SYSTEM`. Components have different roles and privileges; do not default to switching the entire Agent to a higher-privileged account to resolve a single module failure. [Agent Data Security](https://docs.datadoghq.com/data_security/agent/).

When deploying via containers, verify how the actual chart or manifest separates components. Do not assume that granting privileges to one container automatically grants them to another.

## 3. Sharing system-probe does not mean sharing support requirements

Features may share the system observation component yet carry different requirements:

| Capability | Question to verify |
|---|---|
| Cloud Network Monitoring, CNM | Are connections and network data collected on this platform? |
| Universal Service Monitoring, USM | Are the runtime, protocol, and collection method supported? |
| TCP Queue Length | Are there separate requirements for the check and its eBPF portion? |
| Security features | What are the mechanism and permissions for that product? |
| Network Path | Are there active tests or other configs to consider? |

USM has its own requirements page covering Agent, platform, protocols, and limits. Therefore, CNM running is not proof that all USM capabilities run in the same environment. [Universal Service Monitoring Setup](https://docs.datadoghq.com/universal_service_monitoring/setup/).

Declarations should be recorded precisely:

```text
Current scope goal:
  Cloud Network Monitoring for test workload group

Do not extrapolate:
  CNM works -> all system-probe modules work
```

This keeps validation scoped. If you later enable another module, evaluate that module's prerequisites and results separately.

### 3.1. eBPF does not replace all application signals

Network connection data can reveal endpoints, traffic volume, or supported attributes, yet it does not automatically replace full APM traces.

Knowing a service calls a database does not mean you have spans for every query, per-request context, or internal application error messages.

Choose signals by the question:

- CNM to investigate observed communications and dependencies.
- APM to place operations within a request journey via instrumentation.
- Logs to read error details.
- Metrics to view trends and resources.

## 4. Environment decision matrix

At the reference date, CNM documentation describes Linux using eBPF, with minimum kernel requirements and backport exceptions; Windows using a network kernel driver and supporting hosts rather than Windows containers; and macOS not being a supported CNM platform. [Cloud Network Monitoring Setup](https://docs.datadoghq.com/network_monitoring/cloud_network_monitoring/setup/).

| Environment | Starting checkpoint |
|---|---|
| Linux host or VM | Distribution, actual running kernel, Agent, and module |
| Linux container on self-managed node | Node kernel, runtime, capabilities, mounts, and profiles |
| Kubernetes on Linux nodes | Node image, chart/Operator, rendered pod, and admission policy |
| Windows host | Supported OS/Agent, driver component, and services |
| Windows container | Do not infer CNM support from Windows host support |
| Managed/serverless | Look for platform-specific supported options; do not assume eBPF host access |
| macOS development | Can prepare configurations, but do not use as proof Linux CNM works |

### 4.1. Record both product and topology

A result saying "PASS on Linux" is not detailed enough. Record:

```text
Product/module:
Agent version:
OS distribution:
Kernel release and architecture:
Host/VM/container/Kubernetes/managed:
Runtime and node image:
Chart/Operator version if applicable:
Agent placement:
Workload and verified network flow:
```

If node groups use different images or kernels, treat them as separate groups to check. One successful node does not prove the entire cluster shares the same conditions.

## 5. Linux: actual kernel matters more than application image name

### 5.1. Containers use the execution environment's kernel

An image named Ubuntu does not dictate the kernel a process uses. When a container runs on a node, kernel capabilities depend on the node or execution layer provided by the platform.

Thus, before modifying the Agent image, find out which kernel is actually running and where.

Read commands in a standard Linux environment:

```bash
uname -r
uname -m
cat /etc/os-release
```

Interpretation:

- `uname -r`: kernel release seen from the environment.
- `uname -m`: CPU architecture.
- `/etc/os-release`: userspace distribution where the command ran.

Inside a container, the OS release file may describe the container image, not the node OS. Cross-check against the platform's node inventory.

### 5.2. Kernel version is an indicator, not the entire requirement

Newer kernels generally add capabilities, yet a version string alone does not prove every required configuration, hook, and permission is ready.

Distributions may backport features. Custom kernels or managed environments may also differ from common upstream builds.

A checklist should examine:

1. Is the OS/kernel within the feature's support scope?
2. Do the Agent and artifacts match the architecture?
3. Does that version's loader mechanism have the required compatibility data?
4. Do permissions and security profiles allow the operation?
5. Did the probe actually load and attach successfully?

Do not upgrade a kernel simply because you saw a permission error. Nor should you grant broader privileges when logs show the probe is incompatible.

## 6. Understanding eBPF, BTF, and probe loading methods

### 6.1. eBPF requires a real sequence of steps

Conceptually:

```text
Prepare program
  -> create required resources
  -> kernel verifies and loads
  -> attach to observation point
  -> receive events or data
  -> pass to consuming component
```

The `libbpf` library describes stages such as open, load, and attach; loading successfully does not equate to the program being attached and observing the intended activity. [Linux Kernel: libbpf Overview](https://docs.kernel.org/bpf/libbpf/libbpf_overview.html).

Therefore, a log line merely saying "starting system-probe" is not proof of network collection.

### 6.2. Which compatibility problem do BTF and CO-RE solve?

BTF provides type metadata and related BPF information. CO-RE is a mechanism enabling compiled BPF programs to adapt across different kernels within a supported range.

They are not credentials and do not replace permissions to load/attach probes. [Linux Kernel: BTF](https://docs.kernel.org/bpf/btf.html), [libbpf and CO-RE](https://docs.kernel.org/bpf/libbpf/libbpf_overview.html).

A simple read check on Linux can be:

```bash
ls -l /sys/kernel/btf/vmlinux
```

If the file exists, you have only confirmed one environmental fact. It does not prove the full feature is working.

If the file is absent, you also cannot conclude "all eBPF will not run." You must inspect the loader and compatibility paths supported by that Agent/module.

### 6.3. Kernel headers are not identical requirements across modules

Some runtime compilation paths require headers matching the running kernel. Other paths use prebuilt artifacts or compatibility info through separate mechanisms.

For example, TCP Queue Length documentation notes its runtime-compiled eBPF portion needs appropriate kernel headers. Do not assume this requirement applies identically to every `system-probe` feature. [TCP Queue Length](https://docs.datadoghq.com/integrations/tcp-queue-length/).

When errors occur, classify them:

| Sign in logs | Investigation direction |
|---|---|
| Missing headers or compilation data | Loader mechanism, packages, and corresponding mount paths |
| Cannot read type data | BTF or metadata source used by that version |
| Verifier or attach failure | Program, hook, and kernel compatibility |
| Permission denied | Privileges, capabilities, or policy |
| Component starts but no traffic appears | Module, observation point, and actual activity |

Do not install full development toolchains on every host just because one environment once lacked headers. First identify the module and loading path being used.

## 7. Linux privileges have multiple layers

### 7.1. Users and capabilities

A user with UID 0 inside a container does not necessarily hold all administrative capabilities on the host. Capabilities and runtime environments further restrict allowed operations.

Conversely, adding one capability does not make all other policies disappear.

Permission groups to inspect in official artifacts include:

| Operation group | What to verify |
|---|---|
| Load and attach observation programs | Privileges needed per kernel and module |
| Read process context | PID scope, proc, and read permissions |
| Access container metadata | Runtime integration and corresponding mounts |
| Work with network resources | Network permissions per documentation |
| Create sockets or state files | User, ownership, and volumes |
| Kernel/module resources | Limits and paths required by the deployment |

This is a checklist for reading configurations, not a sufficient capability list for every case.

### 7.2. Do not copy a single capability into a universal recipe

You may encounter names like `SYS_ADMIN`, `NET_ADMIN`, `SYS_PTRACE`, or BPF-related capabilities across different guides.

The right approach is checking official artifacts for:

- Enabled product.
- Agent version.
- Kernel and OS.
- Deployment model.
- Co-selected modules.

Do not conclude "only `CAP_BPF` is needed" or "just use `privileged`" from an example belonging to another feature.

If narrowing privileges relative to the supported config, verify full functional coverage after the change. A container staying `Running` does not prove all required probes still work.

### 7.3. Seccomp, AppArmor, and SELinux are distinct layers

| Layer | Question |
|---|---|
| Seccomp | Are required system calls being filtered? |
| AppArmor | Does the profile allow access to required resources/operations? |
| SELinux | Do domain, labels, and policy permit it? |
| Filesystem permissions | Can the process read/write the right files or sockets? |
| Capabilities | Does the process hold the required OS capabilities? |

In Kubernetes, `privileged` mode can disable or bypass many constraints of the layers above and grant broad capabilities. Thus, it changes far more than a specific error; do not use it in place of identifying the root cause. [Kubernetes: Linux Kernel Security Constraints](https://kubernetes.io/docs/concepts/security/linux-kernel-security-constraints/).

When an official profile for an approach requires special settings, note which container it affects and why. Do not apply the same change to all application pods.

## 8. Mounts and namespaces: having permission yet looking in the wrong place still misses data

In containers, two questions must go together:

1. Is the process permitted to read?
2. Which resources is the process actually seeing?

A container's `/proc` mount does not automatically expose all host processes in the way the module needs.

Artifact checklist:

| Component | What to check |
|---|---|
| Proc/process view | Are the read path and PID namespace suitable? |
| Cgroups | Is there metadata matching the node and cgroup version? |
| Tracefs/debugfs | Does the mount path exist and match the node OS? |
| Runtime socket | Is it needed for metadata and mounted properly? |
| Internal `system-probe` socket | Do related components share the same access path? |
| Shared auth or state | Are volumes and file permissions consistent? |

Do not create an empty host directory just so a container starts and consider the requirement satisfied. A path with the right name yet lacking the needed filesystem or content still fails observation.

### 8.1. Read-only mount does not make socket operations read-only

When inspecting a config with a runtime socket, distinguish filesystem permissions from the API exposed by the socket.

A `:ro` label on a bind mount is not proof that every API call over that socket is read-only. Understand what resources are exposed into the container and restrict per supported architecture.

The purpose of this check is accurately describing deployment privileges, not adding mounts merely because another example has them.

### 8.2. Immutable node OSes may use different layouts

For example, Datadog documentation for Talos notes host paths do not exist, `tracefs` resides at a separate path, and runtime compilation is unsupported. Appropriate charts/Operators handle many of these differences; a mount copied from a standard Linux example can stop the Agent from starting or prevent probes from attaching. [Datadog: Kubernetes Distributions](https://docs.datadoghq.com/containers/kubernetes/distributions/#Talos).

The takeaway is to record node image/distribution in the manifest declaration. The name "Kubernetes" alone is not enough to pick mounts.

Do not copy Talos-specific changes onto Ubuntu, COS, or Bottlerocket. Each distribution has its own guidance.

## 9. Kubernetes: separate RBAC from node-level privileges

Kubernetes RBAC governs permissions against API resources. It does not grant Linux privileges to load eBPF.

Conversely, a container with OS capabilities may still fail to read metadata via the Kubernetes API if its service account lacks appropriate permissions.

| Permission type | Example effect |
|---|---|
| Kubernetes RBAC | Reading pod/node metadata per role |
| Pod admission policy | Is the pod allowed to be created with that security context/mounts? |
| Container security context | User, capabilities, and profiles when the process runs |
| Node OS policy | SELinux, AppArmor, or actual kernel environment |
| Filesystem/mounts | Resources visible from inside the container |

An API `Forbidden` error and a permission error when attaching a probe require two different troubleshooting directions.

### 9.1. Feature flag is not the whole manifest

With Helm, CNM config takes the form:

```yaml
datadog:
  networkMonitoring:
    enabled: true
```

With the Datadog Operator, the corresponding feature can be selected under:

```yaml
spec:
  features:
    npm:
      enabled: true
```

These are configuration snippets for two different deployment methods, not two files to apply together. Check the chart/CRD version and complete the overall deployment configuration.

The name `npm` in configs may be retained for historical product-naming reasons while UI docs refer to CNM. Read the actual schema rather than renaming fields after marketing names.

### 9.2. Inspect the actual deployed artifacts

Before rollout, examine the rendered resources from your tool:

- Is the `system-probe` container generated?
- Is the module enabled in the right configuration?
- Are capabilities and profiles placed at the right level/container?
- Do volumes and mounts share matching names and paths?
- Are the service account and RBAC appropriate?
- Do node selectors/tolerations schedule the Agent onto the target node group?
- Do resource requests/limits allow the observation component to run?

After rollout, read the live pod. Admission or mutation webhooks can yield a result differing from the initial values file.

### 9.3. Pod Running differs from module working

A `Running` or `Ready` pod may only reflect configured liveness/readiness probes.

To validate CNM, you need module logs/status and verified flow data. Do not treat pod status as the final step.

Pod Security Standards can restrict `hostPath`, capabilities, and privileged settings. If deployment is rejected, inspect the policy and affected scope instead of editing Kubernetes API RBAC of application service accounts. [Kubernetes Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/).

If special settings are needed for observability infrastructure, scope them appropriately to that deployment. Do not alter every workload namespace just to get one Agent admitted.

## 10. Windows: drivers and services follow a separate mechanism

Windows CNM uses a supported network driver; do not apply Linux kernel headers, BTF, or capabilities as though it were Linux.

A Windows declaration needs:

```text
Windows edition/version/build:
Agent version and architecture:
Installation method:
Selected driver component:
Service status:
Active configuration file:
Policies that may affect drivers:
Verified traffic flow:
```

Per CNM documentation, install the Agent with the appropriate network driver component and enable the module. Old installer flags may be deprecated; pull commands from the version-matching installation flow rather than reusing an MSI string from years ago. [CNM Setup for Windows](https://docs.datadoghq.com/network_monitoring/cloud_network_monitoring/setup/#setup).

### 10.1. Module-enabling configuration snippet

In a host Agent setup, module content looks like:

```yaml
network_config:
  enabled: true
```

The typical config location on Windows is:

```text
C:\ProgramData\Datadog\system-probe.yaml
```

On a standard Linux host, the corresponding file is typically at:

```text
/etc/datadog-agent/system-probe.yaml
```

This is a module file/snippet, not a replacement for the entire `datadog.yaml`.

Preserve other needed settings in the same file. Do not overwrite a file containing other modules with a two-line example.

### 10.2. Read commands for building an inventory

PowerShell example:

```powershell
Get-CimInstance Win32_OperatingSystem |
    Select-Object Caption, Version, BuildNumber, OSArchitecture

Get-Service |
    Where-Object { $_.Name -like '*datadog*' } |
    Select-Object Name, Status, StartType

Get-CimInstance Win32_SystemDriver |
    Where-Object { $_.DisplayName -match 'Datadog' } |
    Select-Object Name, DisplayName, State, StartMode
```

Searching by display name is an inventory step, not an exhaustive check of all drivers. If nothing returns, check component names from the installer and actual logs before concluding.

Datadog provides dedicated Windows installation and operations guides. Settings, service accounts, and binary paths may differ when custom locations are chosen. [Datadog Agent on Windows](https://docs.datadoghq.com/agent/supported_platforms/windows/).

### 10.3. When the service runs yet no data arrives

Check in order:

1. Was the right driver component installed?
2. Is the driver loaded according to status and logs?
3. Is the module actually enabled in the effective configuration?
4. Are there permission, policy, or OS/Agent compatibility errors?
5. Was there known traffic after the module became ready?
6. Is the Agent-to-Datadog path working?
7. Does the UI query filter the right host and time range?

Do not disable system-wide driver enforcement controls from a generic symptom. Identify the error message and supported installation method.

## 11. SELinux, AppArmor, and OS updates

On systems with mandatory access control, user privileges or capabilities are not the whole story.

When seeing permission denied, record:

- Denied operation.
- Related process/container.
- Resource or hook being accessed.
- Active profile/domain.
- When the error began.
- Most recent OS/Agent change.

A label change after an OS upgrade differs from a missing capability. Changing capabilities will not necessarily fix a wrong label.

### 11.1. Avoid extrapolating from a host with policies disabled

If a test environment runs with policies differing from production, note that in the results. "PASS in test" does not prove the deployment works under enforcing mode.

A more valuable verification method:

1. Prepare a test node/host with a representative policy.
2. Use version-matched artifacts.
3. Capture denial logs if any occur.
4. Adjust the specific component per guidance and policy management workflow.
5. Re-test the module with a traffic flow.

Do not use "turn off SELinux/AppArmor" as a completion criterion.

### 11.2. Upgrading kernel or Agent requires re-verification

After an upgrade, check more than just version numbers:

- Module reloads cleanly.
- Probe attaches cleanly per available evidence.
- Sample traffic flow produces fresh data.
- Metadata/tag mapping remains accurate.
- Resource overhead stays within expectations.
- Distinct node groups are not overlooked.

A reboot can switch the actually running kernel, whereas previously the new package was installed without taking effect yet.

## 12. Managed environments: choose a dedicated supported path

Not every platform labeled Linux/container grants node-level observation privileges.

For example, ECS Fargate has a dedicated CNM path described with an `eBPF-less` mode and Preview status at the reference date. That is not a standard host eBPF configuration. [CNM on ECS Fargate](https://docs.datadoghq.com/network_monitoring/cloud_network_monitoring/setup/#setup).

Decisions to make:

| Question | Design outcome |
|---|---|
| Can a collector be deployed on the node? | Choose host/node path if supported |
| Only have privileges inside task or workload? | Check platform-specific option |
| Feature in Preview? | Record enrollment prerequisites and validation limits |
| No suitable option? | Choose other signals and document the gap |

Do not turn an "eBPF-less" option name in product A into a guarantee that product B can run. Alternative mechanisms may differ in scope and data.

Similarly, a cloud integration pulling metrics does not create kernel access inside workloads. Both paths must be evaluated independently.

### 12.1. Supplementary options without kernel privileges

Depending on goals, consider:

- Cloud metrics for the service.
- Runtime-supported APM instrumentation.
- Application or proxy logs.
- Platform-provided flow logs.
- Supported network path checks.

Each signal has its own limits. Document which questions it answers and which lack sufficient data, rather than treating these as fully equivalent replacements.

## 13. Separating local collection errors from egress delivery errors

A layered flow:

```text
Deployment admitted?
  |
  v
system-probe started?
  |
  v
module enabled?
  |
  v
probe/driver collecting data?
  |
  v
Agent component reading it?
  |
  v
data sent to the right site?
  |
  v
UI using the right scope?
```

### 13.1. Internal socket errors differ from Internet connectivity errors

If the Agent cannot access the `system-probe` socket, inspect the socket path, mounts, ownership, and running components.

Opening broader Internet egress will not fix a wrong socket path.

Conversely, when data is collected locally yet fails to ship, changing eBPF capabilities is usually not the right step.

### 13.2. An API key is not a kernel privilege

The Datadog API key authenticates on the data pipeline that requires it. A valid API key does not grant `system-probe` privileges to load programs on Linux.

Similarly, host root does not guarantee valid credentials or the right destination site.

Track separately in design notes:

- Local collection privileges and configuration.
- Credentials and connectivity to Datadog.
- User permissions to view data in the UI.

### 13.3. Egress by product and site

Datadog documents outbound Agent traffic to destinations by product/site. CNM and other capabilities have corresponding shipping endpoints; do not assume one HTTPS check to an arbitrary domain validates every intake. [Agent Network Traffic](https://docs.datadoghq.com/agent/configuration/network/).

Identify proxies, DNS, and firewalls on the Agent's actual path. Do not ask to open inbound access from the Internet to `system-probe` to solve Agent data shipping.

## 14. Gathering evidence in the right environment

### 14.1. Linux host with systemd

Example read commands:

```bash
sudo datadog-agent status

sudo systemctl status datadog-agent-sysprobe

sudo journalctl -u datadog-agent-sysprobe   --since "15 minutes ago" --no-pager
```

Service and binary names must be verified against the current installation method. In containers or OSes without `systemd`, use deployment-appropriate commands/status rather than concluding an error simply because this unit does not exist.

Datadog documents Agent commands by platform. [Agent Commands](https://docs.datadoghq.com/agent/configuration/agent-commands/).

### 14.2. Kubernetes

Illustrative read commands:

```bash
kubectl get pods -n observability -o wide

kubectl describe pod AGENT_POD -n observability

kubectl logs AGENT_POD -n observability -c system-probe --since=15m
```

Replace namespace, pod, and container with actual names. A chart may split containers differently from the example.

When a pod is not created, check events and admission errors first. When a container is restarting, check both termination status and previous instance logs if still available.

### 14.3. Host logs

Datadog lists `system-probe.log` alongside other Agent logs. Default directories are `/var/log/datadog/` on Linux and `C:\ProgramData\Datadog\logs` on Windows. [Agent Log Files](https://docs.datadoghq.com/agent/configuration/agent-log-files/).

When sharing evidence, excerpt relevant errors and timestamps. There is no need to attach full configurations containing secrets just to prove a module is running.

### 14.4. Status output must be read per module

A line saying "Agent running" is a fact about the process/service. Look further for the status or errors of the capability under validation.

If logs state the module is disabled, troubleshoot config. If logs state attach failed, troubleshoot the probe layer. If the module is collecting yet the UI is blank, continue checking shipping and queries.

Do not jump immediately to "kernel unsupported" before knowing which step failed.

## 15. Validating with a known network flow

### 15.1. Choose a test flow with clear identity

Example:

```text
Source:
  workload checkout-staging-A

Destination:
  internal service test-api-B

Operation:
  one verification read request

Time:
  record start and end timestamps

Expectation:
  observe exact source/destination communication per CNM capability
```

You should have two endpoints you can verify. Do not use a traffic burst from an unknown process as sole proof.

Heavy load generation is unnecessary. The first objective is proving the observation pipeline with a known activity.

### 15.2. Separate three levels of success

| Level | Evidence |
|---|---|
| Component running | Service/container starts stably |
| Local collection working | Module has no critical errors and produces appropriate data |
| Usable data | Datadog receives the right flow, time, and context |

If only the first level is achieved, record accurately as "started successfully," not "CNM fully operational."

### 15.3. Metadata and collection are two separate parts

An IP/port may be visible without yet mapping to the desired service. This can be an identification or metadata issue, not a failure to collect connections.

Conversely, seeing a service name in the catalog does not prove the test flow was observed by CNM.

In the report, record:

- What was actually observed.
- What was expected yet missing.
- Which layer needs further investigation.
- Limits due to collector placement or platform.

### 15.4. Re-check after scaling or node changes

A new workload may be scheduled onto a node with a different kernel or Agent config. Repeat a verification flow on the new node group.

This is why an inventory per node group is needed instead of a single cluster-wide PASS result.

## 16. Quick diagnosis table

| Symptom | First layer to inspect |
|---|---|
| Pod rejected | Admission, security context, and namespace/deployment policy |
| Container fails to start | Image/architecture, mounts, command, and filesystem |
| Agent running yet module disabled | Effective configuration, feature flags, and correct file |
| Permission denied on kernel operation | Capabilities, user, and kernel security policy |
| Missing headers/BTF or load error | Loader path and module compatibility data |
| Windows driver not working | Installed component, OS/Agent, driver/service, and policy |
| Local collection works yet UI blank | Shipping path, site, credentials, and time filter |
| IP shown without service name | Metadata and endpoint identification method |
| Only some nodes report data | Kernel/node image, deployment coverage, and version |
| Data lost after upgrade | Actual kernel, artifacts, labels/profiles, and module logs |
| Logs and host metrics still fine | Has not ruled out `system-probe`-specific error |
| No traffic visible in test sample | Verify workload activity occurred at the observation point |

Change one layer at a time based on an evidence-backed hypothesis. If you upgrade the Agent, change the kernel, add `privileged`, and edit tags simultaneously, it becomes hard to tell what produced the result.

## 17. Scenario: node Agents healthy yet network view empty

Suppose a Kubernetes cluster has two node groups:

- Group A uses a standard Linux image.
- Group B uses an immutable OS with a different filesystem layout.

After rollout, all Agent pods report healthy under health checks. The network view only shows data from Group A.

### Investigation

1. The team runs a test flow on each node group.
2. Checks module status and `system-probe` logs.
3. Sees Group B cannot attach the required observation component.
4. Compares mounts against the node OS.
5. Selects the supported provider configuration and tool version.
6. Reviews rendered resources, then rolls out within a test scope.
7. Repeats the test flow on both groups.

The conclusion is not "Kubernetes does not support eBPF." It is more specific: the initial deployment did not yet satisfy node Group B's requirements.

### Findings to retain

| Item | Content |
|---|---|
| Scope | Node groups A and B |
| Differing condition | OS/kernel and filesystem |
| Error evidence | Module logs and related mount paths |
| Change | Appropriately scoped artifact/provider configuration |
| Verification | Test flow produces data on each group |
| Limitation | Other modules not yet validated |

Keep that record so the next node image change can re-run the same verification.

## 18. Practice exercise and completion criteria

### Task

Select an observable Linux or Windows environment.

1. Record the feature/module to enable.
2. Inventory OS, kernel or Windows build, architecture, and Agent.
3. Identify host/container/Kubernetes/managed deployment model.
4. Check version-matching support documentation.
5. List permissions, policies, and mounts required for the chosen approach.
6. Distinguish OS privileges, Kubernetes RBAC, and Datadog credentials.
7. Inspect effective artifacts or configurations.
8. Read module status/logs.
9. Generate an appropriate verification read flow.
10. Reconcile data in Datadog.
11. Check another node group or instance if the environment has multiple groups.
12. Document limitations and next steps.

If you lack deployment permissions, complete the inventory and design plan. Mark steps lacking actual evidence as "unverified."

### Report template

```text
Target product/module:
Environment and scope:
Agent/chart/Operator:
OS and kernel or Windows build:
Architecture:
Runtime/node image:
Collection mechanism:
User/service account:
Capabilities or driver:
Seccomp/AppArmor/SELinux:
Mounts and namespaces:
RBAC if applicable:
Internal IPC path:
Site/egress:
Module status:
Verified traffic flow:
Datadog result:
Missing metadata details:
Limitations:
Owner:
Conditions requiring re-verification:
```

### Completion criteria

The exercise meets requirements when you:

- Document a concrete environment config instead of merely writing "Linux."
- Do not use healthy Agent status as sole proof.
- Do not apply Linux eBPF requirements to Windows drivers.
- Distinguish capabilities from RBAC and from API keys.
- Know which files, modules, and containers are actually in effect.
- Isolate errors by layer rather than broadening all privileges.
- Have a verified network flow from source activity to usable data.
- Accurately record unsupported or unvalidated portions.

The result is a network observation pipeline with explicit prerequisites: knowing where the collector runs, which mechanism it uses, what permissions and resources it requires, along with proof that operationally needed data actually arrived.
