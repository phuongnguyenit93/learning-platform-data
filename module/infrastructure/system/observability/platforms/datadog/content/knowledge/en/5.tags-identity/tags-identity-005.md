# Host Name, Host Alias, and Avoiding Duplicate Host Identification

In Datadog, a machine can be observed by the Agent, cloud integrations, and other sources. If the sources do not identify the machine consistently, a single resource can appear under multiple identities. Conversely, if multiple machines share a fixed identity, data risks being merged into the same scope and skewing investigations.

This lesson distinguishes hostname, host alias, and related names, then builds a verification workflow to avoid both failure modes: **one machine split into multiple identities** and **multiple machines identified as one machine**.

## 1. Distinguishing name types

| Concept | Role | Example |
|---|---|---|
| Operating system hostname | Name configured or detected in the OS | node-01 |
| FQDN | Fully qualified name in DNS space | node-01.prod.example.internal |
| Cloud resource identity | Provider-assigned identifier for the instance | An instance's ID |
| Hostname used by the Agent | Name the Agent reports to identify the host | Value from the Agent hostname command |
| Host alias in Datadog | Additional name describing the same host | Another identifier for the same instance |
| Service | Identity of an application running on the resource | learning-api |

All the strings above do not need to be identical. What matters is that they accurately describe the relationship among resources, and that sources have appropriate context to associate with the same host.

A service running across multiple machines cannot use the service name as the unique identifier for each machine.

## 2. How does the Agent choose a hostname?

The Agent can receive multiple names from configuration, the operating system, and the cloud environment, then pick one primary name to report to Datadog. Other names can serve as alias candidates. You can inspect this information from the Agent's status. [How Datadog Determines the Agent Hostname](https://docs.datadoghq.com/agent/faq/how-datadog-agent-determines-the-hostname/)

Do not memorize a rigid detection order for all platforms and versions. When handling a specific host, verify the actual result.

On Linux:

```bash
sudo datadog-agent hostname
sudo datadog-agent status
```

On Windows with the default installation path:

```powershell
$agentBinary = Join-Path $env:ProgramFiles 'Datadog\Datadog Agent\bin\agent.exe'
& $agentBinary hostname
& $agentBinary status
```

The CLI supports viewing the hostname and status; use the invocation matching your platform and actual path. [Agent Commands](https://docs.datadoghq.com/agent/configuration/agent-commands/)

### 2.1. A name visible in the cloud is not necessarily the final hostname

An instance may have a user-assigned friendly name, a DNS name, and a resource ID. The Agent and cloud integrations may start from different identifiers.

Therefore, searching by a name an operator is accustomed to and seeing no results is not enough to conclude the host has not sent data.

### 2.2. Inspecting from the running Agent

Run commands on the exact host or Agent container being investigated. A terminal inside an application container does not automatically return the node Agent's identification result.

Record the timestamp, version, reported hostname, and related resource identifiers. This forms the basis for subsequent cross-checks.

## 3. What does a host alias mean?

One host can have multiple names yet still be the same resource.

```mermaid
flowchart LR
    A[Machine DNS name] --> H[One physical/actual host]
    B[Cloud resource ID] --> H
    C[Internal management name] --> H
    H --> D[Recognized host identity in Datadog]
```

Host aliases help describe additional identifiers of the same host. They are not a way to lump all machines in the same group into one host.

Agent configuration includes the host_aliases option to declare additional aliases alongside those collected automatically. [Agent Configuration Example](https://github.com/DataDog/datadog-agent/blob/main/pkg/config/example/datadog-agent_linux.yaml.example)

Example for a single verified host:

```yaml
hostname: node-01.prod.example.internal
host_aliases:
  - asset-learning-001
```

This is only the identity configuration snippet. Do not reuse this verbatim template across multiple machines.

### 3.1. Aliases must refer to the same resource

Before adding an alias, you need evidence that it belongs to the same host:

- Same instance ID or managed asset ID.
- Same host confirmed from the platform.
- Verified naming relationship.
- Defined configuration source and owner.

A matching IP at two different times or a common short name is not necessarily sufficient proof. IPs can be reassigned, and short names can repeat across different domains.

### 3.2. Aliases are not grouping tags

If three hosts all run learning-api, use service or appropriate tags to group them. Do not add learning-api as a shared alias on all three just to make them easy to find.

| Need | Semantically appropriate mechanism |
|---|---|
| Link multiple names of the same machine | Host alias via supported configuration and source |
| View multiple machines of the same team | team tag or ownership attribute |
| View multiple machines in the same environment | env tag |
| View multiple replicas of the same application | Service and workload context |
| Distinguish individual resources | Unique host or instance identity |

## 4. Two identification errors to keep separate

### 4.1. One machine, multiple identities

```text
One physical/actual instance
  -> Agent reports node-01
  -> Cloud integration reports instance-id-A
  -> UI may show two objects not yet properly linked
```

Consequences can include split metrics, hard-to-correlate metadata, and operators thinking extra resources exist.

### 4.2. Multiple machines, one identity

```text
First machine  -> fixed hostname learning-host
Second machine -> fixed hostname learning-host
Third machine  -> fixed hostname learning-host
```

This is typically an error in a template or image. Data from different sources can no longer be accurately distinguished by host as intended.

The consequences can be worse than seeing two rows: a chart or monitor tied to the shared name no longer clearly represents a specific machine.

### 4.3. Different fixes

| Error type | Remediation goal |
|---|---|
| One resource split apart | Restore shared identity evidence and metadata collection path |
| Multiple resources merged | Remove duplicate identity config, establish proper per-resource identification |
| Old and new host appear together after change | Distinguish history from the source emitting new data |
| Two genuinely independent sources | Keep separate, do not add aliases merely for similar names |

Do not apply the same "add alias" action to every case.

## 5. Common causes

### 5.1. Baking a fixed hostname into a shared image

An image or template might contain:

```yaml
hostname: learning-node
```

If every cloned machine keeps that value, they will all unintentionally report the same name.

Unique identity information must be derived from the actual resource or generated by a unique rule at deployment time. Shared configuration should hold conventions, not a fixed identity applied to the whole fleet.

### 5.2. Switching between short name and FQDN

node-01 and node-01.prod.example.internal may refer to the same machine, yet the short name node-01 could also exist in multiple domains.

Before normalizing, determine uniqueness scope and naming relationships. Do not strip suffixes across all machines just to make chart names shorter.

### 5.3. Agent cannot reach cloud metadata

In Kubernetes on AWS, the Agent may report one hostname while the AWS integration identifies the instance by ID. The Agent fetches the instance ID from metadata and reports aliases so Datadog correlates the sources; when metadata is unreachable, duplicate hosts can appear. [Duplicate Hosts with Kubernetes on AWS](https://docs.datadoghq.com/containers/troubleshooting/duplicate_hosts/)

Investigation should focus on the metadata retrieval path, deployment configuration, and actually needed permissions or connectivity. Do not simply rename the entire fleet to a shared name.

### 5.4. Containerized Agent picks up container name

Container or pod names typically have a different lifecycle from the host. If the Agent needs to describe the node yet only sees its own container runtime name, the identity may miss the target.

Container hostname troubleshooting documentation guides inspecting Kubelet, cloud metadata, and runtime APIs by environment; in some cases it can be configured via node name. [Hostname Detection in Containers](https://docs.datadoghq.com/agent/troubleshooting/hostname_containers/)

Do not enable every privilege or disable all network checks just to bypass an identification error. Choose a mechanism appropriate for the deployment model.

### 5.5. Changing hostname without updating operational resources

Dashboards or monitors filtering the old host may not see new data. Meanwhile, history under the old name may still remain visible within the data retention scope.

Manage identity changes as changes that affect queries, rather than treating them as merely editing a display label.

## 6. Distinguishing easily confused options

| Name or mechanism | Meaning to distinguish |
|---|---|
| hostname in Agent configuration | Sets the Agent's hostname identity by configuration |
| DD_HOSTNAME | Environment variable form of the corresponding Agent setting |
| host_aliases | List of additional identifiers for the same host |
| DD_AGENT_HOST in tracer configuration | Address for the tracer to connect to the Agent |
| DNS alias or CNAME | Network name resolution mechanism |
| hostAliases in Kubernetes Pod | Declares host entries for the Pod's hosts mechanism, not Datadog's host_aliases option |

Agent environment variables can map from configuration names, such as hostname to DD_HOSTNAME. For systemd services, variables exported in a shell do not reach the service process by default. [Agent Environment Variables](https://docs.datadoghq.com/agent/guide/environment-variables/)

Therefore, setting DD_AGENT_HOST is not a way to change the observed machine's hostname. It primarily changes where the application sends traces per the corresponding tracer configuration.

## 7. Workflow for diagnosing duplicate hosts

### Step 1: Determine whether two entries are truly the same resource

Build a comparison table:

| Indicator | Entry A | Entry B |
|---|---|---|
| Displayed name | Record | Record |
| Data source | Agent, cloud, or other source | Record |
| Instance or asset ID | Record | Record |
| Operating system | Record | Record |
| Address and region | Record | Record |
| Timestamp of recent data | Record | Record |
| Hostname from Agent | Record | Record |
| Reported aliases | Record | Record |

Do not use similar names as sole evidence. Two machines can be named according to the same pattern.

### Step 2: Read the effective configuration

Check the configuration management source and relevant values:

- Is there a hardcoded hostname?
- Is an environment variable overriding it?
- Are there manual aliases?
- Does a template emit the same value to multiple machines?
- Can the Agent see the required metadata?

Do not inspect only a file on disk while ignoring process variables or deployment configuration.

### Step 3: Distinguish old data from new data

Two entries appearing together in the UI may reflect a transition period. Check which entry is still emitting fresh telemetry and when the divergence started.

AWS documentation notes cases where hosts temporarily appear duplicated after installing the Agent with a manually configured hostname. Not every temporary duplication should be treated as the same persistent fault. [AWS Integration Troubleshooting](https://docs.datadoghq.com/integrations/guide/aws-integration-troubleshooting/)

### Step 4: Select the cause backed by evidence

For example:

- Same instance ID but missing link between Agent and cloud: check metadata and aliases.
- Two different instance IDs using the same hostname: check duplicate template.
- Old host stopped sending right at rename time: check identity change plan.
- Metadata shows two independent resources: do not merge.

### Step 5: Fix at the authoritative management source

Apply changes in the template, configuration tool, or actual deployment configuration in use. A manual fix may be overwritten on the next deployment.

If a restart is required, record the timestamp and verify the hostname after the Agent comes back up.

### Step 6: Verify in Datadog

Confirm:

1. The new hostname from the Agent matches design.
2. Aliases describe only the same resource.
3. Each resource has fresh data in the right scope.
4. No other source continues using the wrong identity.
5. Critical dashboards and monitors still query properly.
6. History and the transition window are clearly explained.

Do not delete or merge entries just to shrink the visible count before understanding resource relationships.

## 8. Querying to verify scope

With a verified hostname:

```text
avg:system.cpu.user{host:node-01.prod.example.internal}
```

To view multiple hosts in the same environment while keeping sources separate:

```text
avg:system.cpu.user{env:staging} by {host}
```

Use a metric appropriate for the platform and inspect recent data points. Choose host filters based on the actual identity on the data; do not assume every alias works identically to the hostname across every view.

If two entries show the same CPU value, that is not proof they are the same machine. Two machines can both be idle, and graphs may have aggregated over an interval.

Identification evidence must come from resource relationships and source details, not just chart shapes.

## 9. Designing to prevent duplicates from the start

### 9.1. One rule per resource model

- For manually managed machines, maintain a unique naming convention or asset ID.
- For cloud machines, preserve instance identification via the appropriate deployment mechanism.
- For Kubernetes nodes, use node identity matching the observation target.
- For short-lived workloads, separate workload identity from the underlying host.
- For shared images, avoid baking in values specific to a single machine.

A single naming string does not have to apply everywhere, but there must be an explainable, verifiable rule.

### 9.2. Separate human-readable names from resource identifiers

Friendly names for humans can change by role. Resource identifiers need to pinpoint the right object across its lifecycle.

When an instance is replaced, the new resource may have the same role yet remain a different resource. Keep observation history by service or role tag instead of trying to turn every replacement instance into the same machine.

### 9.3. Do not reuse aliases without control

An alias that once described host A should not be moved to host B merely because A stopped, without reviewing historical relationships and identification mechanisms.

Aliases are identity information, so they need lifecycle and ownership just like other operational configurations.

## 10. Impact on logs, traces, and alerts

Host identity places telemetry into infrastructure context. Misidentification can cause:

- Logs to associate with the wrong host.
- Investigations from application to resource to drift.
- Monitors grouped by host to miss or mix sources.
- Dashboards to count or display resources inaccurately.
- Host-based routing or assignment to become inaccurate.

However, service identity remains a separate layer. Fixing hostname does not automatically standardize env, service, and version for SDKs or logs.

If a JSON log emits a host field on its own, check how the processing pipeline uses that field. Payload data can affect final context and must be reconciled with the Agent.

## 11. Two-scenario reconciliation exercise

### Scenario A: one instance has two entries

You see one entry by node name and one entry by instance ID.

Tasks:

1. Gather information from the Agent and the cloud.
2. Prove whether they are the same or different resources.
3. Inspect the metadata retrieval path.
4. Describe the appropriate change if a missing link is confirmed.
5. Specify new-data evidence after the fix.

Do not start by adding a manual alias before confirming the relationship.

### Scenario B: three machines share one hostname

A template sets the same hostname across all machines.

Tasks:

1. Identify the template source.
2. Choose a unique identification method suited to the deployment model.
3. Plan rollout and verification for each machine.
4. Review monitors and dashboards filtering the old name.
5. Explain historical data and limitations during comparison.

Do not change one machine and conclude the entire fleet is fixed.

### Lab report

```text
Actual resource:
Identity before change:
Resource confirmation source:
Agent-reported hostname:
Verified aliases:
Root cause:
Fixed configuration source:
Applied timestamp:
New-data evidence:
Checked dashboards or monitors:
Remaining limitations:
```

Keep credentials and sensitive data out of the report.

## 12. Knowledge self-check

1. How do OS hostname, Agent hostname, and instance ID differ?
2. What relationship should a host alias represent?
3. Why is a service name unsuitable as a shared alias for all replicas?
4. What two different approaches are needed for one host split apart versus multiple hosts merged together?
5. What risk does a template with a hardcoded hostname introduce?
6. What role does cloud metadata play in linking Agent and cloud integration sources?
7. How does DD_HOSTNAME differ in purpose from DD_AGENT_HOST?
8. Why are matching graphs insufficient to prove two entries are the same resource?
9. How can changing a hostname affect queries and alerts?
10. What evidence is needed before and after fixing an identification issue?

Reliable host identity must accurately describe the resource and its lifecycle. When hostname, aliases, and metadata are reconciled with evidence, you can connect infrastructure data while preserving clear boundaries between individual machines and individual services.