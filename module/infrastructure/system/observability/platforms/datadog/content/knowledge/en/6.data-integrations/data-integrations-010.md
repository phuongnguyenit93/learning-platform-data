# Evaluating Community Integrations, Versions, and Operational Ownership

A community integration can fill a data-source gap that your observability system lacks. However, having source code and a sample config is not enough to decide on long-term deployment. The adopting team needs to understand who maintains the integration, which versions are compatible, how data is measured, and who responds when the collection path fails.

This lesson builds an evaluation workflow from need to operations. The goal is making evidence-backed decisions while separating the integration developer's responsibilities from the internal operations team's responsibilities.

## 1. Distinguish integration sources and support scopes

Datadog has integrations bundled with the Agent and integrations added separately. Community integrations can be found in `integrations-extras` and installed via methods suited to the environment. [Use Community and Marketplace Integrations](https://docs.datadoghq.com/agent/guide/use-community-integrations/)

| Concept | What to confirm |
|---|---|
| Agent-bundled integration | Which Agent versions include it and how is it updated? |
| Community integration | What are the repository, maintainer, package, and compatibility scope? |
| Partner- or publisher-provided integration | Who develops it, who distributes it, and who handles issues? |
| Self-built integration | Which internal team owns code, releases, and operational on-call? |

The distribution channel name does not substitute for identifying the actual owner and support scope of a specific integration.

The `integrations-extras` repository explicitly states integrations are community-maintained, maintainers are listed in `manifest.json`, and Datadog provides best-effort support. [Integrations Extras — Community Maintenance](https://github.com/DataDog/integrations-extras)

Do not turn that description into an incident-response SLA commitment that the project does not offer.

## 2. Start from the operational question

Before comparing packages, write the need as a concrete sentence.

Example:

```text
Need to know whether an internal queue service is building up backlog,
whether processing time is increasing, and whether the data source is still collected steadily.
```

Then identify the minimum data:

- Waiting job count or a suitable backlog measure.
- Processing throughput.
- Source errors.
- Collection status.
- Tags to distinguish environment and instance.

An integration with many metrics that lacks the required signals still fails to meet the goal.

### 2.1. Review existing alternatives

There may already be another supported integration in the environment, an OpenMetrics endpoint, or a log source answering the question. Do not add a new component if existing sources already suffice with clear operational ownership.

Conversely, do not reject a community integration merely because it is not bundled with the Agent. Decisions should rest on data gaps and evidence of usability.

## 3. Minimum evaluation dossier

For the chosen integration, record:

| Info group | Required content |
|---|---|
| Source | Official repository or distribution page |
| Ownership | Maintainer and internal point of contact |
| Version | Package, commit, or release evaluated |
| Goal | Operational question and data to receive |
| Compatibility | Agent, OS, architecture, and source version |
| Installation | Method on host or container image |
| Permissions | Resources and APIs the integration must access |
| Data | Metrics, service checks, logs, or events produced |
| Verification | Acceptance scenarios and evidence |
| Maintenance | Upgrades, secret rotation, rollback, and retirement |

The dossier must tie to a specific version. Evaluating a development branch today yet deploying a different artifact without re-testing breaks reproducibility.

## 4. Evaluating maintainers and project health

Useful questions:

1. Who is the published maintainer?
2. Are installation and configuration guides clear?
3. Is there a changelog or description of changes?
4. Are there tests covering integration behavior?
5. Do open issues affect the version you plan to use?
6. Are there responses or workarounds for critical bugs?
7. Is the project marked unmaintained or moved elsewhere?

### 4.1. Do not use a single indicator to decide

A project with few commits may be stable, or it may be abandoned. A project updating frequently may be actively developed, or it may have many unstable changes.

Inspect the contents of changes alongside source requirements. Star counts or downloads do not prove metric accuracy or incident resilience in your environment.

### 4.2. Define options when upstream is slow

If an operations-blocking bug appears, the internal team needs to know whether it can:

- Switch to a verified version.
- Temporarily disable one collection feature.
- Maintain an owned internal patch.
- Switch to another data source.
- Submit an issue with sanitized evidence per workflow.

Do not place an integration on a critical alerting path without knowing who handles issues when the maintainer cannot respond yet.

## 5. Version compatibility matrix

An integration does not exist in isolation. It runs alongside the Agent and other dependencies.

| Component | Must specify |
|---|---|
| Agent | Version and deployment method |
| Integration package | Exact version |
| Runtime or dependencies | Requirements needed by that integration version |
| Operating system | Release and platform family |
| CPU architecture | Actual host or image architecture |
| Source service | Version and deployment mode |
| Auth mechanism | Account type, TLS, or connection method |
| Container image | Selected tag and artifact digest/identifier when available |

### 5.1. Successful install does not prove semantic compatibility

A package may install yet:

- The source endpoint changed schema.
- A metric changed meaning.
- A new status name is unhandled.
- An option is silently ignored.
- Required permissions differ from the previous source version.

Therefore, compatibility checks cover installability, runnability, and data accuracy.

### 5.2. Pin versions for reproducibility

Record the verified integration version and Agent version. Pinning prevents the same install process from pulling two different artifacts unexpectedly.

However, pinning does not guarantee compatibility with every future Agent version. When upgrading the Agent, review the version pair and related dependencies.

Integration Management provides `show` and `freeze` to inspect packages, versions, and Python dependencies in the Agent environment; docs also note constraints when upgrading individual integrations. [Integration Management](https://docs.datadoghq.com/agent/guide/integration-management/)

Example reading info on Linux:

```bash
sudo -u dd-agent -- datadog-agent integration freeze
```

For a specific package:

```text
sudo -u dd-agent -- datadog-agent integration show datadog-<PACKAGE_NAME>
```

Replace placeholders per the actual package and use an identity matching the installation.

## 6. Reviewing permissions, dependencies, and data paths

An integration is executable code inside the observability environment. Understand what it does to sources and data, not just its sample configuration.

### 6.1. Source permissions

Identify:

- APIs, ports, files, or sockets accessed.
- Required accounts and permissions.
- Whether operations are read-only or capable of mutating state.
- Whether observed resources can be scoped down.
- Whether heavy queries or many endpoints are called.

Do not use broad admin privileges to compensate for not knowing which permissions the integration needs.

### 6.2. Dependencies

Review declared dependencies and installation sources. If native libraries or extra runtimes are needed, include them in build and operations plans.

A build running on x86-64 does not automatically prove it runs on ARM64. A base image change can also affect dependencies even when the integration version is unchanged.

### 6.3. Data content

Inspect what gets sent:

- Metrics and units.
- Tags and value counts.
- Log contents or error messages.
- Internal addresses or account identifiers.
- Risk of leaking secrets from auth errors into output.

The goal is knowing telemetry scope so data serves defined questions under appropriate usage rights.

### 6.4. Distribution terms

Confirm usage and distribution terms per organizational procedures, especially if packaging an internal image or maintaining a patch.

Do not assume every repository with public code carries identical usage terms.

## 7. Checking data quality

A good integration must produce meaningful data, not just many lines of output.

| Aspect | Verification question |
|---|---|
| Correct source | Do metrics belong to the right instance? |
| Unit | Bytes, seconds, milliseconds, or ratio? |
| Metric type | Does gauge, count, or rate fit the quantity? |
| Scope | One instance, one sub-resource, or the whole cluster? |
| Error state | How is lost connectivity represented? |
| Missing data | Is it erroneously turned into `0`? |
| Tags | Are required `env`, source identity, and owner present? |
| Volume | Does series count grow unboundedly by ID? |

### Example of a semantic error

The source returns a cumulative counter, yet the integration treats it as an instantaneous rate. The chart may climb smoothly and look plausible without answering throughput per second.

Another case is when the source times out and the integration emits backlog `0`. Monitors may then think the queue drained even though no measurement actually occurred.

These bugs do not necessarily crash the package. Semantics must be tested against a known source state.

## 8. Designing verification before wide rollout

A targeted test plan should cover:

| Scenario | Result to observe |
|---|---|
| Healthy source | Accurate data and appropriate status |
| Idle source | `0` value or idle status has accurate meaning |
| Bad credentials in test env | Clear error, no leaked secrets |
| Controlled temporary source outage | Distinguishes missing data from healthy values |
| Connectivity recovery | Collection resumes and status updates |
| Source with multiple sub-resources | Correct scope and tags; no unintended combinatorial explosion |
| Collector restart | Configuration and package remain intact |
| Upgrade or rollback to chosen version | Expected data is reproducible |

Trigger failure scenarios only in authorized test sources and scopes. There is no need to disrupt production to evaluate a new integration.

### 8.1. Compare with canonical source

Cross-check a few key metrics against the source's own tools or endpoints.

Compare at the same timestamps and understand aggregation. Do not demand instantaneous readings match a chart sampled over a different interval down to the exact digit.

### 8.2. Check impact on source

Measure resources and behavior while the integration runs:

- Connection counts.
- Query duration.
- API call frequency.
- Collector CPU and memory.
- Bandwidth and data volume.

An integration collecting accurate data while imposing unacceptable load still needs tuning before scaling out.

## 9. Host installation and container packaging

Community integration docs provide the command shape for installing a specific version on a host:

```text
sudo -u dd-agent -- datadog-agent integration install -t datadog-<INTEGRATION_NAME>==<VERSION>
```

For containers, build an Agent image containing the integration so the component persists across container recreations. Example Dockerfile structure:

```dockerfile
FROM registry.datadoghq.com/agent:<CHOSEN_AGENT_VERSION>
RUN agent integration install -r -t datadog-<INTEGRATION_NAME>==<INTEGRATION_VERSION>
```

Placeholders must be replaced with evaluated versions; this is not an as-is runnable Dockerfile. [Use Community and Marketplace Integrations](https://docs.datadoghq.com/agent/guide/use-community-integrations/)

### 9.1. Separate build and runtime configuration

The image defines the software that runs. Runtime configuration defines sources, tags, secrets, and operational options.

Do not bake production passwords into an image merely because the integration needs credentials.

### 9.2. Do not rely on modifying a running container

Manually installing inside a running container may only fix the current instance. Recreating from the base image will lose that change.

Verify the deployment artifact and a fresh recreation per your actual model, not just the container you manually edited.

### 9.3. Upgrade behavior must be verified

Whether extra packages survive Agent upgrades depends on version and install method. Read docs for the version pair in use and verify post-upgrade; do not assume every upgrade keeps or deletes integrations identically. [Integration Management](https://docs.datadoghq.com/agent/guide/integration-management/)

## 10. Internal operational responsibilities

A suggested assignment:

| Responsibility | Point of contact to identify |
|---|---|
| Selecting data and operational thresholds | Service owner |
| Evaluating code and compatibility | Integration or platform team |
| Building and deploying artifacts | Platform team or assigned pipeline |
| Granting source permissions | Resource owner and access admin |
| Secrets management | Organizational mechanism and owner |
| Handling collector failures | On-call team or collection-path owner |
| Working with upstream | Internal maintainer or designated contact |
| Upgrade, rollback, retirement decisions | Accountable owner |

One person may hold multiple roles, but leave no row unassigned.

### 10.1. Runbook essentials

A short runbook should answer:

1. What does the integration serve?
2. Where is it running and at which version?
3. Where are configuration sources and secrets?
4. How are status and errors inspected?
5. What fresh data proves it is working?
6. When the source is lost, what happens to monitors?
7. How do you roll back to a verified artifact?
8. Whom do you contact if the fault lies at the source or upstream?

Do not record secret values in the runbook.

## 11. Change management and rollback

### Before upgrading

- Read changelogs and related configuration changes.
- Compare metrics, tags, units, and error behavior.
- Check compatibility with Agent and source.
- Keep the known-working artifact and configuration.
- Identify affected dashboards and monitors.

### During testing

Deploy to an assigned representative scope. Compare old and new data without creating two unintended duplicate collection sources.

### After upgrading

Confirm actual package, effective configuration, fresh data, and alert behavior.

### On rollback

Return to the verified pair of artifact and configuration. Do not downgrade the package alone while keeping an incompatible new configuration.

Note clearly that historical data may still carry old names or semantics. Rolling back software does not retroactively alter already-sent data.

## 12. Making decisions with clear conditions

Do not use a single total score to mask a deployment blocker.

| Evaluation result | Meaning |
|---|---|
| Accept | Meets goal, sufficient evidence, operational ownership in place |
| Accept within trial scope | Open unknowns remain, with bounded scope and verification plan |
| Needs fix before use | Has bugs affecting the goal or deployment requirements |
| Not suitable yet | Lacks needed data source, incompatible, or unmaintainable |

For instance, polished documentation and many metrics cannot compensate for a backlog metric with the wrong unit. A project with an active maintainer also cannot compensate for the organization lacking permission to access the source.

Decisions must state conditions, accountable owners, and remaining missing evidence.

## 13. Illustrative evaluation scenario

A community integration for an internal queue service has:

- Backlog and throughput metrics.
- A clearly versioned package.
- Documentation noting tests only on an older source version.
- No tests for when the API returns missing fields.
- An active maintainer.
- A platform team able to build images and maintain patches.

A reasonable initial conclusion may be accepting within a trial scope, with conditions:

1. Verify the API schema of the real source.
2. Reconcile two key metrics.
3. Test missing data and recovery.
4. Assess tag counts and resource usage.
5. Finalize ownership alongside the rollback artifact.

This is a hypothetical scenario to practice reasoning, not commentary on any specific integration.

## 14. Exercise evaluating an assigned integration

1. Identify the need and minimum signals.
2. Locate the official source of the integration.
3. Record the maintainer and evaluated version.
4. Build the compatibility matrix.
5. Review permissions, dependencies, and emitted data.
6. Design semantic and failure-behavior verification.
7. Pick a reproducible install or build method.
8. Record operational contacts, runbook, and rollback plan.
9. Run a pilot within assigned scope if an environment is available.
10. Deliver a conclusion with evidence and limits.

If tests have not been executed yet, state clearly that the evaluation rests on documentation or source code rather than reporting verified live operation.

Report template:

```text
Integration and goal:
Source, maintainer:
Version or artifact:
Compatibility matrix:
Permissions and dependencies:
Key data:
Verification results:
Resource impact:
Owner and runbook:
Upgrade, rollback:
Decision and remaining conditions:
```

## 15. Self-check questions

1. How do distribution source and support responsibility differ?
2. Why are star counts or recent commit dates insufficient to decide?
3. How does installation compatibility differ from data semantic compatibility?
4. Does pinning an integration guarantee running with every future Agent?
5. Why inspect metrics when the source is idle and when connectivity drops?
6. What false conclusions can a cumulative counter interpreted as a rate cause?
7. How should container images and runtime configuration be managed differently?
8. What responsibilities does the internal team still carry even when upstream has a maintainer?
9. Why must rollback consider both artifact and configuration?
10. When should you accept within a trial scope instead of declaring full operational readiness?

Community integrations can deliver substantial value when evaluated as operational software components. A trustworthy adoption decision ties data goals, versions, verification evidence, and maintenance ownership into one dossier.