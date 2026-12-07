# Version Management, Upgrades, and Fleet Automation

The Datadog Agent is a long-running component on hosts, containers, or deployment platforms. It needs updates to receive bug fixes, improve collection capabilities, and adapt to changes in operating systems, integrations, and network environments. However, upgrading the Agent is also a change on the observability path: data may be interrupted, configurations may no longer match, or resource usage may change.

Good version management must answer three questions: which version is running, why the target version was chosen, and what evidence proves the upgrade succeeded. Fleet Automation provides a centralized view of the Agent fleet in Datadog and assists management according to capabilities provided by the account and deployment. It must be used alongside deployment processes, permissions, data verification, and rollback plans.

## 1. Which Versions Need to Be Managed?

An observability system typically has multiple independently released components.

| Component | Scope Example | Why Distinguish? |
| --- | --- | --- |
| Datadog Agent | Host package or Agent image | Determines capabilities and behavior of Agent components in the deployment |
| Integration/check | Check or integration package used by Agent | May have separate versions and requirements; do not infer from integration name |
| Tracing library | Library loaded inside the application | Upgrading the Agent does not automatically change libraries packaged in applications |
| Profiler or instrumentation | Component per runtime and deployment method | Support depends on both runtime and actual component |
| Cluster Agent (if used) | Cluster-level component | Has a different role and deployment lifecycle than node-level Agents |
| Helm chart or packaging tool | Template generating deployment resources | Chart version is not the Agent image version itself |
| OS and runtime | OS, architecture, Java, Node.js, or other runtimes | Forms the compatibility base for observability components to run |

For example, updating a chart may change how workloads are created or default values even if the Agent image stays the same. Conversely, changing the Agent image in a fixed chart may update the process without changing other resources. Record the exact layer changed.

### 1.1. Desired Version vs. Observed Version

- **Desired version:** the version declared in the configuration source or deployment plan.
- **Observed version:** the version of the process actually running and verified.

A repository with a changed version does not prove the entire fleet has been updated. An installed package also needs comparison against the running process after applying changes. An image in a manifest may not have reached all pods if rollout has not finished.

Both states must be compared per resource group, not solely by one aggregate number.

### 1.2. Record the Management Source Too

An Agent may be managed by a package manager, machine configuration tool, container image, chart, operator, or another deployment mechanism. The management source determines where edits belong and how changes persist when resources are recreated.

Manually upgrading a machine controlled by a configuration management tool can be reverted to the old version. Similarly, changing an image directly on a workload may be restored by a GitOps system according to its current manifest.

## 2. Inventory the Fleet Before Planning

The fleet is the set of Agents a team is responsible for operating. Before upgrading, know not only the Agent count, but also the differences between groups.

A minimal inventory may include:

| Attribute | Purpose |
| --- | --- |
| Resource identifier | Tie the Agent to a host, node, container, or deployment scope |
| Organization and site | Identify where data is sent and where it is managed |
| `env`, region, cluster, owner | Group deployments and identify responsible owners |
| Running Agent version | Identify version drift and groups needing updates |
| OS and architecture | Check support and pick compatible packages/images |
| Enabled signals | Know whether to verify metrics, logs, traces, or other capabilities |
| Critical integrations | Build a compatibility and data checklist |
| Configuration management source | Identify where to make durable changes |
| Last seen data | Separate active Agents from stale records |
| Exception rationale | Explain why a group is not yet on the common version |

### 2.1. Do Not Look Only at the Most Common Version

A fleet with mostly new Agents yet a few old machines can still hold significant risk if those machines serve critical workloads. Check criticality, compatibility, and support status for each group.

A forgotten group may have stopped sending data and thus disappeared from recent views. Therefore, lists in the observability platform should be reconciled against resource inventories or deployment systems. Telemetry visibility does not automatically prove every managed machine is covered.

### 2.2. Directly Verify a Representative Sample

On common Linux Agent installations:

```bash
sudo datadog-agent version
sudo datadog-agent status
sudo datadog-agent configcheck
```

These commands help verify version, status, and recognized configuration. Invocation may differ on Windows or in containers. Use the tool matching your actual deployment.

You can also cross-check package or image versions via the deployment system. If discrepancies appear between management records and running processes, explain them before expanding the change.

Diagnostic output can contain configuration and infrastructure context. In reports, keep only necessary details and review content before sharing.

## 3. Choosing a Target Version with Rationale

### 3.1. Inputs to Review

A target version should be chosen based on:

- Release notes and relevant behavioral changes.
- Support status for OS, architecture, and deployment environment.
- Active integrations and observability capabilities.
- Bug fixes needed by your system.
- Changes in configuration, defaults, metrics, or tags that may affect operations.
- Compatibility requirements with related components.
- Supported upgrade and rollback methods.

Do not pick a version merely because the number is higher or because another machine upgraded cleanly. A fleet with diverse OSes, runtimes, and integrations requires corresponding evaluation scope.

### 3.2. Major, Minor, and Patch Changes

Version numbers typically reflect release tiers, yet tier labels should not replace reading changes. A patch release can still affect configuration or collection paths critical to a specific system.

For major changes or large version jumps, check migration guides and required intermediate versions if specified. Do not assume every old version can jump directly to every new version using the exact same procedure.

### 3.3. Pin a Clear Target Version per Rollout

An upgrade wave should target a specific version or artifact, rather than letting each resource pull a different build whenever it starts.

For containers, manage version tags and digests per your organization's release mechanism. For packages, record exact package versions and repository details used. For charts, record both chart version and actual Agent image.

Pinning aids reproducibility and investigation, yet also requires a review process so you do not stay pinned indefinitely on a problematic or outdated build.

## 4. Preparing Before the Upgrade

### 4.1. Capture a Meaningful Baseline

A baseline is the pre-change condition used for comparison. Useful data groups include:

| Group | Examples to Record |
| --- | --- |
| Agent health | Failing checks, restarts, submission errors, and component states |
| Agent resources | CPU, memory, queues, or related observable resources |
| Data continuity | Critical sources still emitting fresh data, intake latency |
| Context quality | Host, service, env, version, and tags used in queries |
| Volume | Log volume, series count, or representative data metrics |
| Observed applications | Traffic, errors, latency to spot impacts beyond the Agent |

Baselines need matching scope and a time window with representative activity. A system without traffic during inspection will not reveal whether APM or business log paths still work after upgrading.

### 4.2. Check Configuration and Secrets

Save recoverable configuration sources: `datadog.yaml`, integration configs, deployment parameters, and management-generated pieces. Use version control or appropriate snapshots instead of creating extra YAML copies inside directories the Agent can load.

Record secret references rather than putting key values in upgrade reports. Confirm the new version still receives required secrets via the deployment path.

### 4.3. Check Network and Artifacts

The upgrade process may need to download packages or images from a different source than telemetry submission endpoints. An Agent currently sending data well does not prove the machine can pull new artifacts.

Confirm:

- Package source or registry used.
- Permissions and connectivity to that source.
- Integrity or provenance verification method per active mechanisms.
- Disk space and resources needed for the change.
- Whether proxies, CAs, and network policies affect downloading or post-restart behavior.

### 4.4. Identify Interruption Impact

Upgrading can restart processes or replace containers. Meanwhile, local collection or ingestion may be interrupted depending on architecture.

Do not assume all libraries, Agents, and collectors durably buffer all pending data. Understand buffer limits, retries, and stop behavior. For critical workloads, plans should account for potential gaps or delayed data.

## 5. Rolling Out in Stages

```mermaid
flowchart LR
    L[Lab and test environment] --> C[Representative canary group]
    C --> W[Limited expansion waves]
    W --> F[Rest of fleet]
    C --> E[Evaluate criteria]
    W --> E
    E -->|Pass| W
    E -->|Fail| S[Halt expansion and investigate]
```

This diagram illustrates staged rollout principles. Avoid letting a rollout proceed simply because an installation task returned success.

### 5.1. Test in Non-Production Environments

Check representative data paths and integrations. If the test environment lacks the same workload patterns, document the limitation: that test validates part of the behavior yet does not represent all production characteristics.

A test can generate requests, write synthetic logs, and run critical checks to observe fresh data. You do not need massive load just to populate charts; you need the right behavioral patterns that the change could affect.

### 5.2. Choose Representative Canaries

A canary is a small group upgraded early to detect issues with limited blast radius. This group should represent key variations such as OS, architecture, deployment type, or integration.

A low-priority machine with no traffic and no checks is not a good fleet-wide test. Multiple small canary groups may be needed for distinct environment types.

### 5.3. Set Observation Windows Based on Activity

No single minute count fits every system. The observation window must be long enough for:

- The Agent to start and stabilize.
- Scheduled checks to run.
- Critical data to arrive and become queryable.
- Representative traffic or work to occur.
- Relevant periodic tasks to have a chance to execute.

If a critical check runs infrequently, verify it explicitly rather than concluding after a brief error-free period.

### 5.4. Define Stop Criteria in Advance

Example criteria to tailor per system:

| Criterion | Meaning |
| --- | --- |
| Agent fails to start stably | Halt expansion to check package, permissions, config, or compatibility |
| Critical check enters new failure | Investigate root cause and impact on observability |
| Critical data source drops beyond expected gap | Investigate collection, sending, and query paths |
| Agent CPU/memory spikes abnormally for equivalent load | Check behavioral changes and host impact |
| Service/env/host changes unexpectedly | Prevent spreading data with wrong identity |
| Unexplained volume or cardinality increase | Check configuration, defaults, and duplicate collection |
| Application is impacted | Prioritize reducing impact and assess relation to change |

Specific thresholds must derive from the baseline and operational requirements. A small percentage increase over a tiny value may be negligible, whereas losing data from a single critical source warrants halting immediately.

## 6. Post-Upgrade Verification

### 6.1. Check Deployment Layer

- Package or image matches the approved build.
- Processes/containers are running stably.
- Actual configuration and secrets are provisioned properly.
- No resource groups remain stuck in an unplanned failed deployment state.

### 6.2. Check Agent Layer

- Process version matches target.
- Required components are enabled.
- Critical checks run with no unexplained new errors.
- Log collector can read sources.
- Sending pipelines show no persistent errors or unexpected growing backlogs.

### 6.3. Check Data Layer

- Fresh metrics have proper units, tags, and scope.
- Fresh logs have expected timestamps, service, environment, and content.
- Fresh traces appear per active collection/retention policies.
- Profiles or other capabilities work if included in upgrade scope.
- Critical dashboards and monitors still query cleanly.

Old data in a long window can hide that a fresh source stopped. When verifying, pick a post-change window and an identifiable test.

### 6.4. Check Volume and Semantics

A chart rising after an upgrade can stem from higher system load, fuller data, or changed collection behavior. Do not conclude from a single metric line.

Compare under matching traffic, matching resource groups, and matching aggregations. If metric names or tags changed, update dependent objects per plan rather than leaving monitors blind to the source.

## 7. Fleet Automation in the Management Workflow

### 7.1. Centralized View of the Agent Fleet

Fleet Automation provides a place in Datadog to work with the Agent fleet and deployment information observed by the platform. It assists tasks like inspecting version distribution, spotting divergent groups, and viewing Agent or integration health based on available data and capabilities.

Visibility and management actions depend on Agent version, OS, deployment method, user permissions, account settings, and supported features. Check actual prerequisites before designing a workflow around a specific action.

### 7.2. Three Levels of Action to Distinguish

| Level | Question |
| --- | --- |
| Observation | Do I see the Agent, version, health, and sufficiently fresh info? |
| Scope selection | Did I target the exact set of Agents to change? |
| Management execution | Do those Agents support remote actions and does the operator have permission? |

Seeing an Agent does not mean having permission or capability to upgrade it from the UI. An Agent may be visible yet still require updating via the package manager, chart, or configuration tool managing it.

### 7.3. Check Prerequisites for Remote Management

For environments supporting remote management actions in Fleet Automation, confirm:

- Version and deployment type fall within supported scope.
- Required remote management or configuration settings are enabled per applicable guidance.
- Agents can receive or check control info over required network paths.
- User permissions and execution identities are appropriate.
- Tasks have trackable scope, status, and results.
- Other configuration management tools do not revert the Agent away from the change.

Remote Configuration, fleet visibility, and remote upgrade actions relate in some deployments yet should not be treated as one single switch. Enabling one capability does not automatically prove all remaining actions are supported or authorized.

### 7.4. Target Selection Is Part of the Change

Before executing an action, verify filters, resource counts, environments, and owners. Overbroad filters or missing tags can make the selected set differ from expectations.

Record scope using stable attributes, such as `env:lab`, a specific cluster, or an agreed canary group. Cross-check the actual list rather than relying solely on the task name.

If some Agents lack required tags, address that inventory gap; do not skip them and treat the fleet upgrade as complete.

### 7.5. Task Status and Data Health Are Two Separate Outcomes

A remote task may report pending, running, succeeded, or failed per supported mechanisms. Execution results must be cross-checked against running process versions and telemetry quality.

A task reporting success does not replace checking integrations, logs, traces, resources, and data semantics. Likewise, partially failed tasks must be classified per Agent to know which resources changed and which did not.

If halting task expansion, do not assume every already-started action is rolled back. Understand supported cancellation/stop mechanics and verify resource state afterward.

## 8. Managing Upgrades Across Deployment Types

| Deployment Type | Where to Manage Version | Things to Watch |
| --- | --- | --- |
| Package-installed host | Machine config source and package manager | Package version, service restart, config, and package repo |
| Standalone container | Container/image definition | Tag or digest, config volumes, secrets, and recreation process |
| Kubernetes | Chart/operator/manifest or GitOps source | Node Agents, Cluster Agent (if any), rollout strategy, and actual image version |
| Golden machine image | Image build and machine deployment pipeline | Whether old machines are replaced or keep old Agents |
| Supported remote management | Management task alongside canonical config source | Support conditions, permissions, scope, and avoiding controller conflicts |

Do not use a direct update mechanism as a temporary change if another system maintains the old version as desired state. Establish a single canonical source or clear coordination among tools.

## 9. Designing a Rollback Plan

Rollback can mean returning the Agent to a previously verified build, fixing configuration to continue on the new build, or replacing resources with an appropriate artifact. The choice depends on root cause and supported capabilities.

### 9.1. Prepare Before the Change

Save or identify:

- Pre-change version and artifact.
- Corresponding configuration source.
- Reinstallation or redeployment procedure.
- Compatibility conditions and downgrade limitations, if any.
- Decision-maker for halting or rolling back.
- Signals proving rollback succeeded.

Do not assume every downgrade is supported or that state created by a new build is always readable by an old build. Check guidance for your specific version range and deployment method.

### 9.2. Preserve Collection State Semantics

The Agent may persist collection state, such as log file read positions or per-component internal state. Deleting or replacing state arbitrarily can cause data to be re-read, skipped, or behave unexpectedly.

Rollbacks should follow state-aware procedures. Do not treat deleting the Agent data directory as a default cure for every upgrade failure.

### 9.3. Verify After Rollback

Repeat verification of version, checks, log sources, and fresh data. A process back on the prior version number yet using different configuration has not returned to its original state.

Record time windows that may have missing or duplicated data, along with impacts on dashboards and monitors. This helps subsequent investigators read history accurately.

## 10. A Sample Upgrade Plan to Consider

The example below is a process document, not a Fleet Automation schema or directly runnable configuration:

```yaml
change:
  owner: observability-team
  target_agent_version: "<APPROVED_VERSION>"
  configuration_revision: "<CONFIG_REVISION>"
  scope:
    env: lab
    rollout_group: canary

validation:
  - observed_version_matches_target
  - required_integrations_healthy
  - new_logs_visible
  - new_traces_visible_when_enabled
  - resource_usage_within_agreed_range
  - required_tags_unchanged

stop_conditions:
  - critical_telemetry_missing
  - repeated_agent_crash
  - unexplained_resource_or_volume_increase

recovery:
  artifact_reference: "<VERIFIED_ARTIFACT>"
  configuration_reference: "<RECOVERABLE_CONFIG>"
  owner: observability-team
```

In production, add resource groups, rollout order, checkpoints, and actual contact paths. Criteria should have measurable evidence, not vague statements like “everything looks fine.”

## 11. Example: Upgrading a Fleet with Two Workload Types

Suppose a group of hosts runs Java applications and a group of nodes serves containers. Both use Datadog yet have different integrations and configurations.

### Before Upgrade

The team inventories Agents, versions, OSes, owners, and critical signals. Fleet Automation helps find version distribution and groups needing attention using available data. The list is reconciled against deployment systems to spot unobserved resources.

### Choosing Canaries

One canary is chosen for the Java application with representative test traffic; another canary belongs to the container group. The Java test plan covers JVM/related integrations, logs, and traces; the container group checks workload discovery, logs, and resource metrics.

### Rollout and Observation

The team updates the proper management source for each type. If using Fleet Automation actions on a supported group, task outcomes are still aligned with canonical configuration to prevent reversion.

After changes, check process version, Agent status, fresh data, and tags. A group showing metrics yet losing logs is held back for investigation rather than expanded solely because the version number matches.

### Completion

Once criteria pass, expand group by group. The final report records compliant Agents, remaining exceptions, resolved errors, and potential data-gap timestamps. Exceptions must have owners and concrete next steps.

## 12. Common Mistakes in Version Management

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Using unpinned latest version on every startup | Fleet hard to reproduce and compare | Pin target version/artifact per wave |
| Checking only that install task succeeded | Misses collection and data failures | Verify process, sources, and fresh data |
| Canary lacks representative workload | Failures appear only during expansion | Choose canaries covering technical variations with real activity |
| Upgrading everything at once | Expands blast radius before having evidence | Split waves and set stop criteria |
| Editing outside canonical management source | Changes get overwritten | Update the exact package/image/chart or config system |
| Confusing chart version with Agent or tracer version | Misjudges running versions | Manage versions per component |
| Assuming seeing an Agent in fleet means remote-manageable | Tasks unavailable or fail to execute | Check support conditions, permissions, and setup |
| Trusting stale data status | Assumes source remains healthy post-upgrade | Generate and find data after the change timestamp |
| Skipping rollback preparation | Wastes time when failures occur | Prepare artifacts, configs, and criteria beforehand |
| Leaving exceptions unmanaged | Fleet stays fragmented long-term | Record rationale, owner, and resolution plan |

## 13. Practice Exercise: Controlled Planning and Upgrade

In an authorized environment, choose a small group of Agents or use a design scenario if execution permissions are unavailable.

1. List observed versions, OSes, deployment types, and configuration sources.
2. Identify integrations, logs, traces, or other capabilities requiring verification.
3. Select a target version based on release notes and actual compatibility.
4. Identify target artifacts, canonical configurations, and rollback methods.
5. Record a baseline and meaningful stop criteria for the workload.
6. Select a representative canary and describe how to generate non-sensitive test data.
7. If using Fleet Automation, verify visibility, scope selection, and remote permissions/execution separately.
8. Execute or simulate rollout by wave, recording results against each criterion.
9. Verify process versions and fresh data after changes.
10. Report completions, exceptions, data impacts, and next steps.

The outcome is satisfactory when you can explain which Agents changed, via which management source, what data proves they still work, and how to handle a failing group. Fleet Automation delivers value inside a workflow with a clear inventory, verified scope, and outcomes judged by actual observability path health.