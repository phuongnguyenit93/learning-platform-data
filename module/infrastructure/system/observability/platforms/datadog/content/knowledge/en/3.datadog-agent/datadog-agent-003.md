# Organizing datadog.yaml, conf.d, and Integration Configurations

The Datadog Agent can collect data from the operating system, applications, logs, and integrated services. To keep configuration understandable, distinguish two scopes: Agent-wide operational settings and configuration for individual sources or integrations.

`datadog.yaml` typically holds global settings. The `conf.d` directory holds configuration by integration or data source. This organization helps clarify whether a change affects the entire Agent or just one source, inspect the right place when data is missing, and manage configurations as the number of integrations grows.

In this lesson, examples use a learning environment with `env:lab`, a test HTTP endpoint, and a JSON log file. Paths are examples for a host-installed Agent; cross-check against your actual packaging, OS, and deployment configuration.

## 1. Two-Layer Configuration Model

```text
Agent global configuration
└─ datadog.yaml
   ├─ Datadog destination and general settings
   ├─ Environment context and shared tags
   └─ Enable or configure relevant collection capabilities

Source- or integration-specific configuration
└─ conf.d/
   ├─ http_check.d/conf.yaml
   ├─ postgres.d/conf.yaml
   └─ learning_app.d/conf.yaml
```

The name `learning_app.d` here is a custom log source configuration group. It does not automatically create an integration check named `learning_app` just because the directory exists. To run a check, the Agent must have the corresponding supported check or integration properly installed.

An easy way to divide responsibilities:

| Configuration Question | Typically Relevant Scope |
| --- | --- |
| Which site does the Agent send to? | Global configuration or corresponding environment variable |
| How is the API key provided? | Secret mechanism alongside Agent startup configuration |
| Which environment does the Agent belong to? | Global context or appropriate workload configuration |
| Is log collection enabled? | Global logs setting |
| Which log file to read, what service to tag? | Log source configuration |
| Which HTTP endpoint to check? | HTTP Check instance |
| Which database to observe and with what permissions? | Database integration instance |
| What source-specific tags apply? | Source or instance configuration supporting tags |

The exact scope of each option is defined by the integration and Agent. Do not move a key to another file just because the key name looks fitting.

## 2. Identifying the Active Configuration Directory

In common Linux Agent installations, the typical structure is:

```text
/etc/datadog-agent/
├─ datadog.yaml
└─ conf.d/
   ├─ http_check.d/
   │  └─ conf.yaml
   └─ learning_app.d/
      └─ conf.yaml
```

On Windows, the configuration directory typically resides under `%ProgramData%\Datadog`. In containers, Kubernetes, or other packaging models, configuration may be generated from environment variables, volumes, ConfigMaps, chart values, or deployment management tools.

What you must verify is **where the running Agent reads configuration from**. A file with valid contents placed outside the path used by the process will have no effect.

### 2.1. Distinguishing Source Files from Generated Files

In systems with configuration management, multiple copies may exist:

```text
Repository or configuration template
  → deployment tool
  → file on machine or volume
  → configuration actually loaded by the Agent
```

Editing a generated file directly may take effect temporarily but get overwritten on the next deployment. Editing a template in a repository without deploying does not change the running Agent either.

When troubleshooting, state clearly which layer was inspected: the configuration source, the file present on the machine, or the effective loaded configuration.

### 2.2. Sample Files Do Not Mean a Source Is Enabled

Integrations often ship sample files for reference. The presence of a file like `conf.yaml.example` does not prove an active instance exists.

Some integrations also have default configurations or separate autodiscovery mechanisms. Therefore, do not infer status solely from a filename. Use config check output and Agent status to confirm which sources are actually loaded.

Do not create multiple copies with YAML extensions in the configuration directory as “backups” without knowing how the Agent discovers files. A backup copy might be parsed as an additional configuration. Backups should be managed outside the configuration discovery scope, following environment procedures.

## 3. Organizing datadog.yaml

### 3.1. Keep Global Settings Clear

Example illustrating part of a global configuration:

```yaml
# Replace with the site matching the organization in use.
site: "<DATADOG_SITE>"

env: lab

tags:
  - team:learning
  - purpose:training

logs_enabled: true
```

`<DATADOG_SITE>` is a placeholder and must be replaced with a valid value for your environment. Do not use a placeholder as-is in an active configuration.

The example omits the API key from the file. A deployment can provide the API key via the `DD_API_KEY` variable using a secrets management system. Other Agent-supported mechanisms can also be used according to your organization's design.

`logs_enabled: true` enables log collection capability in the corresponding scope. To collect a specific file, source configuration and read permissions are still required. Enabling the global capability does not automatically make the Agent read every application file.

### 3.2. Put Only Truly Shared Context in Global Configuration

A host can run multiple services. Operational team or machine purpose tags may be shared; the `service` for each source may differ.

For instance, a host has `team:platform` yet runs both `checkout-api` and `inventory-api`. Assigning all data to the same service just to shorten configuration can make queries and correlations incorrect.

A global `env` fits when the Agent's scope represents one consistent environment. If the Agent observes workloads across multiple scopes, design context injection using per-source and platform capabilities to avoid conflicting environment values.

### 3.3. Organize Content by Purpose

As the file grows, you can group settings with comments:

```yaml
# Destination
site: "<DATADOG_SITE>"

# Context
 env_placeholder: "DO_NOT_USE_THIS_LINE"
```

The snippet above intentionally demonstrates a common mistake: indentation on a top-level key and a key not belonging to the schema. Do not use it as a configuration. In active files, top-level keys must have proper indentation and every key must be a genuinely supported option.

A version usable as an organizational template is:

```yaml
# Destination
site: "<DATADOG_SITE>"

# Context
env: lab
tags:
  - team:learning

# Logs
logs_enabled: true
```

Comments should explain rationale or ownership, such as who manages the destination and which source provides the API key. Avoid comments containing secret values or descriptions that are out of sync with the configuration.

## 4. Organizing conf.d by Integration

The common structure for an integration is:

```text
conf.d/
└─ <integration_name>.d/
   └─ conf.yaml
```

An integration check file typically contains sections such as:

```yaml
init_config: {}

instances:
  - # First instance configuration
  - # Second instance configuration if needed
```

This is only a general shape; items inside `instances` must be valid configurations for the specific check. Do not use a list item containing only a comment as a complete instance.

| Section | Common Role |
| --- | --- |
| `init_config` | Check-level initialization settings, per the integration's schema |
| `instances` | List of targets or per-instance check configurations |
| `logs` | List of log sources, if that configuration includes log collection |

Not all integrations use the same keys or attach the same meaning to `init_config`. Fields like `host`, `port`, `username`, `url`, or `timeout` must follow the specific integration's schema.

### 4.1. One Integration, Multiple Instances

For example, HTTP Check can monitor two different endpoints. Each endpoint is an instance with its own parameters. This differs from installing two separate Agents just to observe two addresses.

However, multiple instances accidentally pointing to the same source can cause duplicate collection or increased load on the source. When adding configuration, check the effective list of instances, especially when static configurations coexist with autodiscovery.

### 4.2. Configuration Does Not Replace Integration Code

Creating a `postgres.d` or `http_check.d` directory is only part of configuring. The Agent must include the corresponding check and its required dependencies. An integration missing from the installation or having unmet extra requirements will not work solely because the folder name is right.

Similarly, a custom log file can be collected using logs capability without having a custom check. These two functions must be distinguished when reading Agent status.

## 5. Example: Configuring HTTP Check for a Learning Endpoint

Suppose a test application listens on the same host as the Agent:

```text
http://127.0.0.1:8080/health
```

Illustrative configuration in `conf.d/http_check.d/conf.yaml`:

```yaml
init_config: {}

instances:
  - name: learning-checkout-health
    url: http://127.0.0.1:8080/health
    timeout: 2
    tags:
      - service:learning-checkout-api
      - component:health-probe
```

The example uses HTTP Check options to identify the target, URL, timeout, and instance tags. Cross-check the check's supported capabilities in your deployed version if extending options further.

### 5.1. Conditions for the Check to Work

- The application is running and the endpoint actually exists.
- The Agent can reach that address from the Agent's own network environment.
- HTTP Check is present in the Agent environment.
- The file is loaded properly and YAML is valid.
- Timeout is appropriate for the check's purpose.
- There is no conflicting configuration for the same target causing confusion.

`127.0.0.1` is the loopback of the environment where the check runs. If the Agent is in one container and the application in another, this address may point to the Agent container itself. In that case, use an address or discovery mechanism matching the network design.

### 5.2. What Does This Check Prove?

The result helps show that the Agent can reach the endpoint and the endpoint responds under the check's conditions. It does not fully describe end-user experience from the Internet, the complete business flow, or every application dependency.

A simple `/health` endpoint returning 200 even when the database is failing behaves differently from an endpoint that checks dependencies. Understand the endpoint's contract before using its results for alerting.

Service checks and metrics emitted by HTTP Check must be read according to the integration's definition. Do not use the instance name as proof that it is measuring real checkout transaction success.

## 6. Example: Configuring a File Log Source

Suppose the application writes JSON logs at:

```text
/var/log/learning-checkout-api/app.log
```

Source configuration can be organized in `conf.d/learning_app.d/conf.yaml`:

```yaml
logs:
  - type: file
    path: /var/log/learning-checkout-api/app.log
    service: learning-checkout-api
    source: nodejs
    tags:
      - component:application
```

In this example:

- `type: file` selects a file source.
- `path` specifies the file the Agent must be able to read.
- `service` attaches service context to the source.
- `source` provides the source type according to collection and processing design.
- `tags` add source-specific context when needed.

Assigning `source` must fit the data and desired pipeline. Do not assume an arbitrary `source` value will automatically parse every log format properly.

### 6.1. Three Layers to Check for a Log File

1. **Is the application writing?** The file exists and contains new data per your test.
2. **Can the Agent read it?** The account running the Agent has permissions on the file and parent directories; log rotation does not unexpectedly break readability.
3. **Does Datadog interpret it properly?** Timestamp, severity, service, and attributes are recognized according to processing configuration.

Do not solve file read errors by opening permissions broadly to everyone without knowing the required permissions. Identify the account running the Agent and grant permissions per system procedures.

### 6.2. Collecting Logs and Running Checks Are Two Different Things

A file containing only a `logs` section will not necessarily appear as an integration check with an instance under the Collector section. You must inspect the status of the logs collector and corresponding source.

Conversely, a running HTTP Check does not prove the application's log file is being collected. Both pipelines must be verified separately before combining them into a unified observability view.

## 7. When an Integration Has Both Check and Logs

Some integrations can be configured for both metrics/check collection and log collection. The shape may look like:

```yaml
init_config: {}

instances:
  - # Valid keys for the specific check

logs:
  - # Valid keys for the specific log source
```

This is a structural outline, not a runnable configuration as-is. Both lists must be populated according to the actual schema.

When one part works and the other fails, prioritize inspecting the corresponding pipeline:

| Symptom | Area to Inspect |
| --- | --- |
| Metrics present but no logs | Logs enablement, source config, read permissions, logs transport path |
| Logs present but no check metrics | Check availability, instance validity, permissions, and connectivity to target |
| Both have data but mismatched service/env | Tagging sources, per-pipeline config, and processing pipelines |
| Duplicate data | Multiple instances, multiple log sources, or discovery overlapping static config |

## 8. Environment Variables and Effective Configuration

Many Agent settings have corresponding environment variables, such as `DD_API_KEY`, `DD_SITE`, `DD_ENV`, or `DD_LOGS_ENABLED`. Deployment methods can supply them directly or generate them via another tool.

You must understand the effective value across all configuration sources. A file specifying `env:lab` while the deployment layer provides another value may yield unexpected results, depending on the option and loading mechanism.

Do not construct a universal precedence rule across all keys and platforms from a single test. Verify how that specific option is supported, then inspect the loaded configuration.

### 8.1. Shell Environment Is Not Service Environment

Setting a variable in a terminal only changes the environment of that terminal and child processes started from it. An Agent running under a service manager may not receive that variable.

For containers, environment variables belong to the container definition; for Kubernetes, they may come from manifests, Secrets, or deployment tools. When editing a configuration source, ensure the Agent workload is actually updated according to its operational mechanism.

### 8.2. Avoid Relying on Unsupported Interpolation

A string like `${DATABASE_PASSWORD}` in YAML does not automatically guarantee the Agent will substitute it with an environment variable. Each templating or secret resolution mechanism has its own syntax and conditions.

Use mechanisms supported by the integration, Agent, or deployment tool. If there is a template rendering step, verify both the template and the rendered output delivered to the Agent without exposing secret values.

### 8.3. Keep Secrets in Places Designed for Secrets

Configuring an integration may require credentials to read a database or service. Do not put real values in examples, debug logs, or source control history.

If using the Agent's or deployment platform's secrets management mechanism, understand when secrets are resolved, which account has read access, and failure behavior. Syntactically valid YAML can still fail to work if secret retrieval fails.

## 9. Multi-Layer Configuration Verification

For Agents installed on Linux in standard ways, these commands are commonly used during verification:

```bash
sudo datadog-agent version
sudo datadog-agent configcheck
sudo datadog-agent status
```

Command names, permissions, and invocation methods may differ on Windows or in containers. Use the invocation suitable for your running installation.

### 9.1. Checking Loaded Configuration

`configcheck` helps inspect integration configurations recognized by the Agent. It is useful for spotting missing instances, duplicate configs, or configuration sources differing from expectations.

Do not treat appearance in the output as proof that the target is reachable. Configuration may be recognized while the check fails due to network, permissions, or credentials.

Diagnostic output can contain configuration and system context. Share only within appropriate scope, reviewing content before posting in discussions or public documentation.

### 9.2. Running a Specific Check for Diagnosis

Example with HTTP Check:

```bash
sudo datadog-agent check http_check
```

The output lets you observe check execution and the data it emits or errors encountered. This command can actually access the target, so use it only against authorized endpoints and understand the impact of running the integration.

A successful manual run does not prove scheduled execution, service configuration, and final sending path are all correct. Continue verifying with Agent status and new data in Datadog.

### 9.3. Checking Status After Applying Changes

`status` helps inspect relevant components, check runs, collection or sending errors, and log source status in supported sections.

Focus on the integration being changed and the timestamp after the change. Overall Agent status showing as running is not enough to conclude all sources are healthy.

### 9.4. Confirming at the Destination

Finally, query new data in the right organization, time window, and filters. For HTTP Check, verify data emitted by the check. For logs, generate a non-sensitive test line and locate the exact record.

End-to-end verification path:

```text
Configuration file or source is valid
  → Agent loads it properly
  → source is read or check executes
  → data is sent
  → Datadog receives it with right context
  → query returns expected results
```

Each arrow is a boundary requiring evidence. When something fails, find the last proven boundary and inspect the next step.

## 10. Applying Changes and Rollback

Not every change takes effect immediately in the same way. The Agent or platform may support reloading some parts, while others require restarting or recreating the workload. Follow the procedure matching your deployment method.

Example with a Linux service using systemd:

```bash
sudo systemctl restart datadog-agent
sudo systemctl status datadog-agent
```

Use only when this is how the Agent is managed on the machine. Restarting can cause a brief collection gap and does not replace checking the source configuration.

A change workflow may include:

1. Identify the canonical configuration file or source and scope of impact.
2. Record pre-change configuration via configuration management.
3. Make one purposeful change.
4. Validate YAML and relevant schema before deploying when appropriate tools are available.
5. Apply according to the deployment method.
6. Check loaded configuration and source status.
7. Generate controlled test data and confirm in Datadog.
8. If errors occur, revert to the canonical configuration source and re-verify.

In environments with multiple Agents, test in a small scope before expanding. Changing a global tag or enabling a collection type can affect far more data than a single instance.

## 11. Managing Configurations as Integrations Grow

### 11.1. Every Source Needs an Owner

You can maintain a short inventory:

| Configuration | Target | Owner | Data Type | Verification Method |
| --- | --- | --- | --- | --- |
| HTTP Check | Health endpoint of learning service | Application team | Service checks and related metrics | Check runs, new data has right tags |
| File log source | Application JSON logs | Application/platform team | Logs | Test line appears and parses properly |
| Database integration | Test database | Database team | Integration metrics/checks | Instance healthy and permissions valid |

An inventory helps explain why a source exists and who decides when to modify, disable, or change policy.

### 11.2. Avoid Duplicate Collection Between Static Config and Discovery

Containers or Kubernetes may use Autodiscovery and platform-generated configurations. Having a static file pointing to the same target at the same time can make it difficult for operators to tell which instance is generating data.

When switching configuration methods, confirm the effective configuration source and plan removal of the old copy. Do not simply delete one file and assume all related configurations are gone.

### 11.3. Keep Tags Within an Appropriate Value Set

Integration tags help create data groupings for querying. Choose stable dimensions like environment, service, region, or component.

Request IDs, paths containing unique IDs, or a random value per run can create high cardinality if placed in metric tags. A field suitable for detailed logs is not necessarily suitable for all integration metrics.

### 11.4. Have Criteria for Disabling Sources

An unowned configuration or one pointing to a decommissioned target can create repeated errors, noisy status, and unnecessary data. When retiring a workload, update collection configs, monitors, and related documentation along that lifecycle.

## 12. Common Errors

| Error | Observable Symptom | How to Check |
| --- | --- | --- |
| Edited wrong config directory | No change after deployment | Path used by Agent and loaded configuration |
| Edited only sample file | No active instance as expected | Active file and `configcheck` output |
| Bad indentation or tabs | Agent fails to parse YAML or misinterprets structure | Source YAML and error messages |
| Duplicate YAML keys | Value overwritten or rejected depending on parser | Remove duplicate keys, verify effective value |
| Key not belonging to integration | Check fails or option has no effect | Integration schema and correct examples |
| Logs enabled but no sources | Application logs not visible | `logs` section, path, and source status |
| Log source exists without permissions | Read error or no new data | Agent service account and directory/file permissions |
| Wrong loopback for network environment | Check cannot connect | Agent location, container, and target address |
| Variable in shell not reaching service | Runtime value differs from expectation | Actual startup environment of the Agent |
| Multiple configs for one source | Duplicate data or hard-to-explain tags | Static config, discovery, and instance list |
| Check healthy but looking in wrong place | Datadog shows no results for current query | Site, organization, timestamp, and filters |

## 13. Practice Exercise: Organizing and Verifying Configuration

In an authorized learning environment, prepare an HTTP endpoint and a non-sensitive log source. Then:

1. Identify the actual Agent configuration path and its management source.
2. Classify global settings to place in `datadog.yaml` or the corresponding source.
3. Create an HTTP Check instance with a clear name, target, timeout, and tags.
4. Create a file log source with appropriate `service`/`source` and verify read permissions.
5. Inspect loaded configuration; record how many instances exist and where they come from.
6. Apply changes according to your Agent deployment method.
7. Verify the check and log source separately; do not use results from one pipeline to conclude about the other.
8. Generate new data and confirm in Datadog with the right environment, service, and time.
9. Explain one hypothetical error such as wrong loopback, environment variable not reaching the service, or unreadable log file.
10. Record the owner and how to roll back to pre-change configuration.

The exercise is complete when you can point to where each setting is managed, prove the Agent loaded it properly, and link that result to data in Datadog. Clear configuration organization allows infrastructure, log, and application observability to scale while keeping the source of each collection behavior traceable.