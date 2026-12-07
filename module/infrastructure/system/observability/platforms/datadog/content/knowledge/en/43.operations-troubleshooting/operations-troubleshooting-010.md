# Building canary upgrades, rollbacks, and compatibility checks

A Datadog Agent upgrade can install cleanly while a custom check stops running, a tag shifts, or an internal dashboard goes blank. An SDK upgrade can likewise keep the application healthy while a critical group of spans stops emitting. Therefore, "new version installed" is only one step in validating an upgrade.

This lesson is part of the **Operations and Troubleshooting** chapter and guides designing upgrade workflows for Datadog observability components using canaries, compatibility matrices, phased rollouts, and verified rollbacks. The Agent serves as the main example; SDKs, integrations, and Kubernetes components are treated as explicit dependencies to manage.

Version labels, host counts, ratios, and thresholds in this lesson are hypothetical learning models. The lesson designs process only; it does not ask you to install packages, swap images, enable remote management, or touch production systems.

## 1. Define success by preserved observability

An upgrade must pass across multiple layers:

| Layer | What must be proven |
|---|---|
| Installation | Right artifact deployed to right targets |
| Process | Component starts and stays stable |
| Collection | Integrations, SDKs, and log sources still emit expected data |
| Delivery | Data travels along the right path without unexpected errors or drops |
| Semantics | Tags, units, metric types, and data structure remain valid |
| Consumption | Dashboards, monitors, SLOs, and sample investigations still work |
| Resources, usage | Impact is justified and stays within accepted limits |
| Recovery | Ability to return to a verified prior state when needed |

If one layer lacks evidence, its appropriate status is failed or unverified. Never let a green installation layer stand in for the remaining layers.

Example requirement:

> After upgrading the Agent for the checkout group, host metrics, sample error logs, and test-flow traces still arrive with matching service and env; essential alerts still receive data; data freshness and resource usage do not degrade beyond defined criteria.

This statement ties upgrades to operational workflows. It also informs canary selection: hosts lacking logs or traces cannot validate every requirement above.

A plan should state what may change and what must stay constant. Certain new metrics or renamed fields are intentional changes; prepare dependent assets rather than treating every difference as a bug.

## 2. Lock down exact scope and target state

Do not specify a plan merely as "upgrade to latest." During an extended rollout, a floating target can leave cohorts running different artifacts.

Proposed target profile:

```text
Component being upgraded:
Exact version or artifact digest:
Distribution source:
Architecture and platform:
Bundled configuration:
Bundled integrations or custom checks:
Feature flags:
Deployment management source:
Target cohort:
Prepared rollback state:
```

This is a process data template, not a Datadog configuration schema.

Even if a policy uses a dynamic update channel, record the concrete version resolved during each rollout phase. Approving a channel and verifying the running artifact are two separate pieces of evidence.

Datadog's Agent upgrade guide distinguishes methods by platform and management tool; some installers pull latest by default. Use version pinning matching your management tool and record actual deployed versions. [Upgrade your Datadog Agent](https://docs.datadoghq.com/agent/guide/upgrade_agent_fleet_automation/).

Do not upgrade Agent, SDK, Helm chart, and sampling policies at the same time when trying to evaluate one narrow change. If upgrading a coupled dependency bundle is mandatory, treat it explicitly as one bundle with dedicated steps and gates.

A canary running the target version alongside config A does not prove a later cohort running that same version alongside config B will behave identically.

## 3. Build an inventory and compatibility matrix

Your inventory must capture differences that can alter outcomes:

| Dimension | Examples to record |
|---|---|
| Platform | OS, CPU architecture, container runtime |
| Deployment method | Package, image, Operator, Helm, or VM manager |
| Components | Agent, Cluster Agent, SDK, integrations, or collectors |
| Enabled features | Logs, APM, profiling, system-probe, or active modules |
| Networking | Proxy, private links, site, and endpoints |
| Special data | Custom checks, JMX, file logs, distributions, or sparse series |
| Resources | Disk space, memory limits, CPU, and required privileges |
| Management source | GitOps, configuration management, or Fleet Automation |

For each key combination, record status: supported, requires changes, unverified, or unsupported.

Datadog publishes a Supported Platforms matrix by OS and architecture. Do not assume "same Agent major version" means every older OS upgrades cleanly to every minor release in that major line. Check the exact target version against live environments. [Supported Platforms](https://docs.datadoghq.com/agent/supported_platforms/).

Illustrative matrix:

| Group | Condition | Evidence | Pre-canary decision |
|---|---|---|---|
| Linux with proxy | Matching artifact and network path | Docs and lab test | Ready to prepare trial |
| Windows VM | Supported management method | Platform requirements | Verify permissions and resources |
| Kubernetes | Agent paired with companion components | Version matrix | Lock component version set |
| Legacy custom check | Runtime and dependencies | Compatibility audit | Hold until clarified |
| App SDK | Language/runtime/framework | SDK matrix | Split into separate wave if needed |

Never mark an unverified cell PASS just because another group succeeded. Independent portions of the plan may proceed, but do not roll out into unverified combinations.

## 4. Read release notes against your active data paths

Release notes must translate into concrete checks, not just a pasted URL.

Recommended reading guide:

| Release item | Operational question |
|---|---|
| Changed defaults | Which setting changes behavior when unspecified? |
| Changed endpoints or payloads | Do proxies and processing paths support it? |
| Changed metrics, types, or tags | Which dashboards, monitors, and SLOs depend on them? |
| Changed permissions or system access | Does the environment grant sufficient exact privileges? |
| Bug fixes | Do we have samples to prove the previously broken path works? |
| Deprecations or removals | Which cohorts must stop or migrate beforehand? |

Real-world example from Agent 7.86.0 release notes: distribution metrics submission changed defaults around API v3, with distinct behaviors across destinations. This illustrates how a minor release can require checking proxy and payload paths; it does not mean every environment uses the same option. [Datadog Agent Releases](https://github.com/DataDog/datadog-agent/releases).

In real plans, read the target release and every intermediate release, recording changes relevant to your estate.

Each checklist item should follow:

```text
Change in release:
Affected component:
Current configuration:
Condition to test:
Acceptance evidence:
How to revert to prior state:
```

Seeing no "breaking changes" section does not guarantee every custom check or internal query stays compatible. Organization-specific telemetry still requires verification.

## 5. Audit SDKs, integrations, and dependent assets

The Agent is not the only version to track.

For SDKs, matrices usually depend on language, runtime, libraries, and frameworks. For example, Java compatibility docs list supported runtimes and web frameworks; upgrading the Agent does not prove application instrumentation matches your JVM or framework. [Java Compatibility Requirements](https://docs.datadoghq.com/tracing/trace_collection/compatibility/java/).

For custom checks, verify code and dependencies against the target Agent runtime. The Agent 7 upgrade guide mandates Python 3 for custom checks; major upgrades can demand separate migration work. [Upgrade to Datadog Agent 7](https://docs.datadoghq.com/agent/guide/upgrade/).

For telemetry-consuming assets, build an inventory:

| Asset | Verification |
|---|---|
| Dashboards | Queries return data with right units and groupings |
| Monitors | No lost sources or unintended threshold semantic shifts |
| SLOs | Numerators/denominators or source monitors stay accurate |
| Troubleshooting queries | Service, env, resource, and correlation fields match |
| Usage reports | Tag shifts are not mistaken for fake traffic swings |
| Internal tooling | Required schemas or fields remain supported |

The OpenMetrics-based Datadog Agent integration replaces the legacy Agent Metrics integration; names, types, and tags differ, including `.count` suffixes on several counters. Upgrading or migrating integrations requires mapping assets per documentation rather than copying old dashboards blindly. [Datadog Agent Integration](https://docs.datadoghq.com/integrations/datadog-agent-openmetrics/).

A monitor dropping into no-data post-upgrade may mean a broken collection path or a query referencing an old metric name. Your canary must distinguish the two.

## 6. Pick a representative canary and a control group

A canary is a small cohort upgraded early to evaluate impact under strict blast-radius limits. "Small" must pair with "representative."

A canary of idle hosts does not prove behavior under load. A Linux-only canary does not validate Windows. Still, you need not test every imaginable permutation; prioritize active inventory cohorts and critical data paths.

Hypothetical design table:

| Representative group | What must be proven | Control group |
|---|---|---|
| High-log-volume host | Reading, delivery, rotation, and freshness | Same-role host on old version |
| APM-enabled app | Spans, tags, and sample correlation | Equivalent workload un-upgraded |
| Custom check | Compatibility and measurement accuracy | Legacy instance against matching source |
| Proxied egress | Endpoint path and payload acceptance | Same proxy with known-good config |
| Resource-constrained | Startup and steady-state resource usage | Baseline from same-sized group |

Controls need not show identical absolute numbers to the canary. They must be comparable enough to separate global traffic shifts from version-specific regressions.

Never reuse an application's `version` tag as if it were the Agent version. Track each component's metadata cleanly; if adding a temporary rollout tag, keep values bounded and time-limited.

Confirm the exact target list before starting. An overly broad tag selector can turn a "canary" into a large fleet rollout on step one.

Do not run a second parallel Agent tailing identical sources just for comparison without an explicit design preventing duplicate data, file locks, or port conflicts. Build control groups using validated architecture.

## 7. Capture baseline, load, and end-to-end evidence

Baselines must separate software changes from business traffic changes.

| Measurement group | What to record |
|---|---|
| Process | Exact version, restarts, and start timestamps |
| Integrations | Expected instances, errors, and runtimes |
| Delivery | Send errors, retries, queues, and drops |
| Data freshness | Source timestamps and time usable at destination |
| Metadata quality | Host, service, env, and correlation fields |
| Resources | CPU, memory, disk, and limits |
| Usage | Events, bytes, or relevant metrics with units |
| App health | Latency and errors at matching load |
| Dependent assets | Key queries, monitors, and SLOs receive data |

Throughput alone cannot answer every question. Seeing more log events post-upgrade could mean higher load, fixing a bug that lost logs, duplicate collection, or altered multi-line framing. Gather enough evidence to distinguish them.

A lab end-to-end probe set might include:

```text
A metric or check with a known value
One new log carrying a test identifier
One request emitting traces for a test flow
Tags needed to query them back
Emission timestamp and destination observation timestamp
```

Real customer data is unnecessary for these probes.

Capture pre-canary baselines and watch the control cohort concurrently during canary execution. Both sources help explain system-wide traffic changes.

If a new version renames self-monitoring metrics themselves, establish an independent check or verified mapping. Never cite a monitor broken by metric renames as proof the upgrade caused no errors.

Baselines do not need to collect everything. They must answer GO, HOLD, or ROLLBACK criteria and have an owner reviewing results.

## 8. Define GO, HOLD, and ROLLBACK gates before starting

A canary requires explicit decision rules:

| Decision | Meaning |
|---|---|
| GO | Required evidence passes; proceed within authorized wave scope |
| HOLD | Insufficient data, invalid comparison conditions, or unexplained anomaly |
| ROLLBACK | Gate breach requiring reversion via prepared recovery plan |

Missing data must never default to GO. Missing data may itself signal that observability broke.

Hypothetical gate table:

| Criterion | Plan condition |
|---|---|
| Running expected artifact | Version or digest verified across entire canary |
| Essential integrations | No unexplained new errors |
| End-to-end probes | Searchable with accurate metadata and freshness |
| Drops | No unexpected evidence loss above threshold |
| Queues | No unexplained sustained growth |
| Applications | No degradation beyond criteria vs. baseline/control |
| Resources | Within defined operational caps |
| Monitoring assets | Essential queries and monitors still function |

Fill exact thresholds and observation durations from your live system. Fixed numbers in lessons are not universal safety guarantees.

Clarify which events require immediate action versus window-based confirmation. For instance, crash loops or losing a critical telemetry path differ from a brief startup CPU spike.

Assign who decides to stop, who executes rollback, and who verifies recovery. Waiting to convene a meeting should not be the missing step in a runbook once a canary breaks functionality.

Any exception requires justification, an owner, and scope. Never relax gates mid-flight just to declare a pass without recording the changed requirement.

## 9. Test in lab first and allow sufficient observation cycles

Before touching live-traffic canaries, labs should cover high-risk paths from the compatibility matrix.

Test checklist:

| Test area | Example proof required |
|---|---|
| Configuration | Files or effective values load properly |
| Integrations | Instances yield expected outputs |
| Logs | New logs, multi-line framing, and rotation if used |
| APM | Requests emit required spans and tags |
| Networking | Configured proxy or endpoints work |
| Assets | Dashboards and monitors work with updated queries |
| Resources | Sufficient disk during upgrade and steady-state footprint |
| Recovery | Clean reversion to verified prior artifact/config |

This lesson does not require running these tests in your workspace or production. They belong in authorized operational workflows.

Do not end observation simply because the process stayed up for a few minutes. If a check runs infrequently or bugs trigger only on log rotation, span at least one such event or document that it remains untested.

Observation duration should verify:

```text
Has representative load occurred?
Have essential integrations executed?
Were end-to-end samples generated post-change?
Did required scheduled jobs run?
Are queues and freshness stable?
Was rollback tested in a matching lab?
```

Without sufficient traffic or events, either HOLD or run a controlled lab test. Time elapsed without workload proves nothing about compatibility.

At the same time, avoid leaving verbose debug logging or duplicate collection active indefinitely while waiting. Every diagnostic override needs a deadline and owner to revert it.

## 10. Match deployment mechanism to environment

Do not force a VM Agent upgrade runbook onto containers or clusters.

Fleet Automation supports remote upgrades for qualifying Linux and Windows VMs; remote upgrades do not cover Agents inside containerized workloads. Verify Agent version, Remote Configuration, remote management flags, and resources per documentation before using it. [Upgrade Agents](https://docs.datadoghq.com/agent/fleet_automation/upgrade_agents/).

In Kubernetes, manage components through the tooling that owns them. Datadog recommends keeping Agent and Cluster Agent versions aligned and provides compatibility matrices by Kubernetes version. Chart or Operator versions are distinct from Agent versions. [Install the Datadog Agent on Kubernetes](https://docs.datadoghq.com/containers/kubernetes/installation/).

DaemonSet `RollingUpdate` governs pod replacement mechanics; `OnDelete` updates differently. A rolling update does not automatically validate telemetry semantics or ensure a representative canary. Understand your update strategy and rollout limits before running trials. [Kubernetes DaemonSet Updates](https://kubernetes.io/docs/tasks/manage-daemon/update-daemon-set/).

Ownership table:

| Environment | Authorized control plane | What to verify |
|---|---|---|
| VMs owned by config management | That exact CM tool | Target version, scope, and rollback |
| VMs using Fleet Automation | Authorized Fleet workflow | Prerequisites and rollout state |
| Kubernetes managed by Operator | Declarative Operator CR | Component alignment and reconciliation |
| Kubernetes using Helm/GitOps | Active release or declarative repo | Diffs, selectors, versions, and revert plan |
| SDKs bundled in apps | Application release pipeline | Runtime, artifact, and redeploy steps |

This table does not ask you to switch tools. It emphasizes driving changes strictly through the environment's authoritative management source.

## 11. Keep one source of truth and roll out in waves

Datadog recommends managing upgrades through one source at a time. If configuration management reapplies an older version after a Fleet upgrade, live state may silently revert unexpectedly. [Upgrade Precedence](https://docs.datadoghq.com/agent/fleet_automation/upgrade_agents/#upgrade-precedence).

The same holds for declarative systems: manual patches on child resources get overwritten by controllers or GitOps. Plans must specify where durable state lives.

Proposed decision flow:

```mermaid
flowchart LR
    A[Inventory and matrix] --> B[Lab and recovery test]
    B --> C[Representative canary]
    C --> D{Evidence}
    D -->|Pass| E[Scoped expansion wave]
    D -->|Insufficient| F[HOLD and clarify]
    D -->|Breach| G[Halt expansion and rollback]
    E --> D
    E --> H[Remaining fleet and final verification]
    G --> I[Verify data and restored state]
```

A hypothetical plan for 100 VMs might use a dedicated lab, a 5-VM canary, and defined subsequent waves. Five is not a magically safe ratio; weigh roles, traffic, and blast radius of those VMs.

Each wave needs target lists, artifacts, observation windows, decision owners, and gate results. Never expand simply because the deployment tool reported "complete."

If forced to HOLD a wave, document which targets remain on the prior version. Mixed-version estates can exist mid-campaign; ensure compatibility matrices cover them and set remediation deadlines.

Once sufficient evidence passes, proceed to subsequent waves within authorized scope. Workflows do not need extra approval gates for already authorized steps, yet they must record concrete outcomes at each decision checkpoint.

## 12. Prepare rollback as a complete bundle

Rollback means more than "reinstall old version."

Rollback readiness bundle:

| Component | What must stay ready |
|---|---|
| Artifact | Identified package, image, or SDK still retrievable |
| Configuration | Config revision compatible with old artifact |
| Integrations | Matching custom checks and dependencies |
| Runtime | Environment still able to execute old state |
| Deployment source | Declarative/CM source to revert so controllers do not overwrite |
| Permissions and access | Personnel/tooling able to execute during failures |
| Local state | Queues, offsets, or files to preserve or handle per docs |
| Verification | End-to-end probes and baseline to prove recovery |

In particular, if new configuration introduces flags unsupported by the old binary, downgrading the binary alone may fail to start. Verify reverting the entire bundle.

Fleet Automation supports automatic fallback to the prior version if an upgrade fails mid-process. That does not replace checking for lost tags, missing spans, or broken queries after an upgrade the installer considers successful. [Upgrade Process](https://docs.datadoghq.com/agent/fleet_automation/upgrade_agents/#upgrade-process).

Do not assume other deployment tools include automatic rollback. For each tool, document which failures it detects, what it reverts automatically, and what still requires a manual runbook.

Test rollback in a representative lab. Proof requires verifying the live reverted version and usable telemetry, not merely a zero exit code.

Never wipe queues, offsets, or state directories to force an Agent back up without documented justification. State handling must match deployment guides, with data-loss or duplication risks explicitly assessed.

## 13. Rollback runbook: stop spread, restore known-good state, and verify

When rollback criteria trigger, execute in the sequence matching your tooling and authorized scope.

### Step 1: halt expansion

Confirm no remaining jobs, schedules, or controllers are still pushing the target version to new cohorts. "Stopping the visible job" is insufficient if another management loop keeps reconciling.

List targets already changed, in progress, and untouched. This forms your denominator for post-recovery checks.

### Step 2: preserve minimal evidence

Capture active versions, failure onset, effective configuration, and degradation symptoms. Do not prolong evidence gathering beyond recovery budgets; capture what explains root cause.

A snapshot can record:

```text
Cohort:
Actual running artifact:
Start timestamp:
Symptoms and impact level:
Prior version/configuration:
Related queues, drops, freshness:
Failing integrations or sample flows:
Action to execute:
```

### Step 3: reapply the rollback bundle via the management source

Execute via your tested platform workflow. If SDKs live inside app images, rollback may mean an application redeploy; if Agents are managed declaratively, revert the declarative source of truth.

This lesson omits one universal downgrade command because installation methods differ across artifacts, configs, and state.

### Step 4: verify live state

On authorized Linux hosts, read-only status checks include:

```bash
sudo datadog-agent version
sudo datadog-agent status
sudo datadog-agent health
```

For containers or other OSes, run environment-matched commands. Agent Commands documents subcommands and output structures; interpret output against your running version. [Agent Commands](https://docs.datadoghq.com/agent/configuration/agent-commands/).

Seeing the old version running is necessary but insufficient. Verify configuration, integration instances, and fresh telemetry too.

### Step 5: confirm observability returns

Emit or wait for scheduled new samples, verifying tags, latency, assets, and app health. Shrinking queues must be evaluated alongside throughput and drops; an empty queue does not prove all buffered data was delivered.

### Step 6: document unrecoverable gaps

Rollback does not recreate telemetry uncollected, filtered, or lost during the incident window. Record the missing-evidence window, what can be retrieved elsewhere, and what remains unverified.

A rollback closes only when usable observability is verified, not when the final CLI step exits zero.

## 14. Compare canary against load and control cohorts

When load shifts, raw totals mislead easily.

Hypothetical dataset:

| Group | Phase | Requests | Log events |
|---|---|---:|---:|
| Control | Before | 1,000 | 2,000 |
| Control | After | 1,100 | 2,200 |
| Canary | Before | 1,000 | 2,000 |
| Canary | After | 1,100 | 3,300 |

Control log events rose 10% alongside a 10% request increase, holding steady at 2 logs/request. Canary rose from 2 to 3 logs/request, a 50% jump in that normalized ratio.

From this table alone, you cannot conclude the new binary caused duplicate logs. Hypotheses include:

- Duplicate collection source introduced.
- Log policy or multi-line settings changed.
- Canary served a different business mix.
- A pre-existing log-loss bug was fixed.
- Counters or query scope changed.

Gather sample logs and config diffs to distinguish them.

Normalization also has limits. Agent memory does not necessarily scale linearly with request rate; infrastructure state metrics do not track event counts. Pick denominators matching the metric's semantics.

Analysis cards should record:

```text
Indicator:
Unit:
Scope:
Relevant load:
Baseline:
Control:
Post-change result:
Intentional differences:
Unexplained differences:
Decision:
```

Never rely solely on fleet-wide averages if one subgroup is severely broken. A small crash-looping cohort easily hides behind a large healthy majority.

If an indicator cannot be compared because the metric source itself changed, mark that gate HOLD and use another accepted signal. Never replace missing readings with 0 to force expansion.

## 15. Protect visibility during the upgrade itself

You are upgrading the very tool used to observe the system. If the telemetry path breaks, the evidence needed to judge success may vanish.

Prepare at least one verification channel not wholly dependent on the upgraded component, matching your architecture:

| Supplemental channel | Value |
|---|---|
| Inventory or supervisor | Confirms expected targets are still alive |
| Local host/container status | Inspects process, version, and local errors |
| Control cohort kept on prior version | Separates shared issues from upgrade issues |
| App health from independent sources | Catches impact even if Agent stops sending |
| Tracked end-to-end logs or probes | Confirms data actually reaches consumers |

You do not need a duplicate monitoring stack for every exercise. The objective is avoiding the circular trap "no alerts fired, so the canary looks healthy" when monitors simply went blind.

Separate three states clearly:

```text
Good: data proves criteria pass.
Bad: evidence shows criteria breached.
Unknown: insufficient data to evaluate.
```

In many plans, losing visibility on an essential path is an explicit stop or rollback trigger. Never wait for application outages to pile up if the outage detector itself went dark.

Keep alert adjustments scoped as well. If muting noise during a brief upgrade window, name exact monitors and expiration times; never let blanket mutes conceal unassessed failures.

Host data returning does not prove logs, APM, integrations, and all modules recovered. Walk back through your full initial data-path matrix.

## 16. Practice designing a hypothetical campaign

This exercise uses six groups to practice selecting representative cohorts, not a real infrastructure inventory.

| Group | Environment | Characteristics |
|---|---|---|
| A | Linux VM lab | Host metrics and one standard integration |
| B | Linux VM lab | Custom check via proxy |
| C | Windows VM lab | File logs with rotation |
| D | Kubernetes lab | Node Agent paired with Cluster Agent |
| E | App lab | SDK and one verified trace flow |
| F | Control cohort | Remains on prior version |

Hypothetical goal: evaluate target Agent `P1` replacing `P0`, keeping SDK and business config fixed in wave one. If a dependency must upgrade alongside, restate scope explicitly.

### Part 1: complete the matrix

For each group, record:

1. Exact `P0` and `P1` artifacts.
2. OS, architecture, or Kubernetes version.
3. Dependent components.
4. Compatibility docs required.
5. Verified vs. missing readiness status.
6. Rollback bundle.
7. End-to-end test path.

If group B has not verified custom-check runtime compatibility, B cannot inherit a pass from group A.

### Part 2: define gates

Phrase criteria as testable statements, such as:

```text
New sample log searchable under expected service/env.
Custom check instance returns known expected metric.
Test flow produces required spans.
No unexplained new send errors or drops.
Essential monitors still receive data after metric changes.
Resources stay within owner-approved budgets.
```

Fill thresholds and windows from lab tests if available. If working on paper, specify required evidence and mark empirical numbers unmeasured.

### Part 3: act on hypothetical outcomes

Given these outcomes:

| Group | Deployment tool status | Functional evidence |
|---|---|---|
| A | Succeeded | Probes and integration pass |
| B | Succeeded | Custom check fails to load |
| C | Succeeded | New logs pass; rotation not yet tested |
| D | Succeeded | Full component version alignment unconfirmed |
| E | SDK unchanged | Control traces still pass |
| F | Unchanged | No matching degradation |

Appropriate decisions in this exercise:

- A has passing evidence within its tested scope.
- B must halt expansion for affected scope and follow rollback or assigned remediation criteria.
- C lacks evidence for rotation if rotation is a required gate.
- D requires verifying component-bundle compatibility before GO.
- E and F provide control comparisons without replacing missing checks in B–D.

Never expand the campaign fleet-wide merely because packages installed cleanly everywhere.

### Part 4: write a rollback card for B

Specify artifact, custom check, dependencies, configuration, and deployment source to revert. Then define the check probe and destination data confirming recovery.

Note separately the missing-data gap for that check while broken. Restoring live check runs does not retroactively measure metrics missed during the gap.

### Part 5: deliverables

Deliverables include inventory, matrix, test cohorts, gates, rollback plan, and outcome-based decision table. You do not need to execute a live upgrade to complete the design.

## 17. Document campaign outcomes and track un-upgraded targets

A campaign may finish globally, stop cleanly, or leave cohorts pending. Reports must reflect true state.

| Item | What to record |
|---|---|
| Initial scope | Target list or selection criteria |
| Upgraded | Exact artifact and verified target count |
| Rolled back | Cohort, reason, and recovery evidence |
| Not upgraded | Reason, compatibility status, and owner |
| Configuration | Live versions and authoritative management source |
| Evidence | Gates, end-to-end probes, and monitoring |
| Impact | Missing, duplicate, or delayed telemetry |
| Assets | Migrated queries or monitors |
| Follow-ups | Owners and review deadlines |

Never report deployment percentage as sole completion proof. "95% installed artifact" can still hide a critical unverified cohort.

Reconcile expected inventory against reality. A host vanishing from a management UI must never be counted silently as upgraded or excluded from campaign scope.

For cohorts remaining on older versions, document risks or compatibility constraints. Avoid leaving unowned mixed-version estates indefinitely, yet never force upgrades before prerequisites are met.

After canary failures, update test suites and compatibility matrices so future waves catch issues earlier. If a query broke from a metric type change, save mappings; if a custom check broke, add runtime and dependency test cases.

Canary success does not always mean rolling forward. Stopping early with solid evidence and clean recovery is an equally valuable outcome of the process.

## 18. Self-check before the next wave

**How does a canary differ from a small rollout?**

Canaries require representative cohorts, baselines or controls, explicit decision gates, and stop/rollback plans. Deploying to a few machines without evaluating evidence lacks verification.

**Is an upgrade tool reporting success enough for GO?**

No. Integrations, end-to-end data, metadata, dependent assets, and resources must meet criteria. Semantic regressions rarely fail package installation.

**Does automatic rollback replace a runbook?**

Never assume that broadly. Know exactly what failures auto-rollback detects; still plan for post-install functional breaks, competing management tools, and data-gap reporting.

**Why bundle old artifacts alongside old configuration?**

Runtime compatibility spans the whole bundle. An old binary may fail to parse newly introduced flags or updated dependencies.

**Can green host metrics prove all telemetry works?**

No. Logs, metrics, APM, and integrations need path-specific probes. Health on one pipeline never vouches for another.

**When should you choose HOLD?**

When data is missing, representative load has not run, scheduled jobs haven't fired, or anomalies remain unexplained. HOLD requires concrete follow-up actions rather than stalling indefinitely.

**Does rollback restore lost telemetry?**

There is no such guarantee. Record affected intervals and assess archives or replay options separately. Healthy new streams are distinct from historical recovery.

A trustworthy upgrade workflow states exact target state, compatibility proof, expansion criteria, stop triggers, and how restored observability is verified post-recovery.