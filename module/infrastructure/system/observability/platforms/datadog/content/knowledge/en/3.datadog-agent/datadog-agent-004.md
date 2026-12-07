# Configuring API Key, DD_SITE, and Environment Variables

An Agent configuration may look right in a file while the running process uses different values. You set `DD_SITE` in PowerShell, yet the Agent is a Windows service that does not inherit that session's environment. You rotate a secret in the deployment system, yet an old container retains the value from when it was created. These discrepancies make Datadog connectivity confusing if you only inspect a single line of configuration.

This lesson focuses on three questions: **which API key does the Agent use, which site does it send to, and where does it receive those values from?** This is the foundation for collecting metrics, logs, and APM traces into the right organization before building dashboards, alerts, or investigating incidents.

All keys and secret names in examples are placeholders. Do not include real keys in repositories, documentation, logs, or shared commands.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish configuration values from configuration sources.
- Map common Agent fields to their corresponding environment variables.
- Configure API key and `DD_SITE` for their intended purpose.
- Explain the scope of environment variables in shells, services, and containers.
- Recognize cases where environment variables override configuration files.
- Verify effective configuration without exposing secrets.
- Rotate keys or change sites following a verifiable workflow.

You should know that environment variables are data supplied to a process and can be inherited by child processes. This lesson does not require running an Agent or sending real data.

## 2. Three Value Groups to Distinguish

| Group | Example | Role |
| --- | --- | --- |
| Authentication | API key | Authorizes the Agent to use the organization's corresponding data ingestion stream |
| Connection destination | Configured site or endpoint | Selects where data is routed |
| Data context | Designed environment, tags, host name | Describes and groups data after collection |

These three groups must be consistent but do not substitute for each other. `env:production` does not route data to a production organization. `DD_SITE` does not grant permission to use an organization. A valid API key will not fix an invalid endpoint or a proxy blocking connections.

### API Key vs. Application Key

An API key is tied to an organization and is typically used in Agent telemetry submission flows. An application key serves API operations requiring that key type; do not put an application key into `DD_API_KEY` just because both are secret strings.

Client tokens for supported client flows are also not Agent API keys.

## 3. Common Configuration Sources

The Agent can receive configuration from files, environment variables, and related deployment or configuration management mechanisms. For Agent options supporting environment variable mapping, environment variables override file values according to the corresponding configuration mechanism.

What you must check is **the effective configuration of the exact process**, not just the file you just edited.

```text
Intended value in design
        ↓
Configuration source: file / secret / deployment variable
        ↓
Provisioning mechanism for service or container
        ↓
Environment and file actually read by the process
        ↓
Effective configuration
        ↓
Actual data submission flow
```

### Example of Override

The file has:

```yaml
site: datadoghq.com
```

Yet the process receives:

```text
DD_SITE=datadoghq.eu
```

If the Agent process uses this environment variable per supported configuration, the effective site value will follow the environment variable, not the file line you are looking at.

This example only illustrates precedence, not a recommendation for conflicting configurations. In operations, maintain a clear primary configuration source and avoid redundant values that make it hard for operators to identify the target.

Do not assume every parameter in every component has an environment variable formed by mechanically renaming it. Verify the mapping for the exact parameter and component.

## 4. Mapping Some Common Settings

| Agent Config Field | Common Environment Variable | Meaning |
| --- | --- | --- |
| `api_key` | `DD_API_KEY` | Organization API key for Agent flows |
| `site` | `DD_SITE` | Target Datadog site |
| `env` | `DD_ENV` | Environment context per Agent configuration |
| `tags` | `DD_TAGS` | Global tags configured for the Agent |
| `apm_config.enabled` | `DD_APM_ENABLED` | Enable or disable APM per supported configuration |
| `logs_enabled` | `DD_LOGS_ENABLED` | Enable or disable the logs pipeline per supported configuration |

This is a sample set, not an exhaustive list. Configuring nested values, lists, or product options may vary; follow the format supported by that option.

Enabling APM does not automatically instrument applications. Enabling logs does not automatically identify all log sources. The variables above only address part of their respective configuration.

### `DD_ENV`, `DD_SERVICE`, `DD_VERSION` Should Not Be Understood as Set-Once-Everywhere

The `env`, `service`, `version` context set is very useful when correlating signals. However, instrumented applications, the Agent, and client SDKs may receive configuration in separate processes.

Setting variables for the Agent does not automatically inject those variables into every application running on the machine. Relevant components must be configured via their supported mechanisms for consistent context.

## 5. Configuring the API Key

The API key must belong to the target organization. When multiple organizations exist, document the secret source and owner to avoid accidentally using a key that is valid yet belongs to a different scope.

A YAML snippet showing the field name:

```yaml
# Syntax illustration only; do not replace placeholder with a real key in source code.
api_key: '<api-key-of-target-organization>'
```

In deployment, the value must be supplied through an approved secrets management mechanism. `DD_API_KEY` can be used to pass the value to the process, or a secrets management mechanism supported by the Agent and deployment environment can be used.

### Do Not Assume YAML Automatically Interpolates Shell Variables

The following is not a universal YAML interpolation rule:

```yaml
api_key: '${DD_API_KEY}'
```

Without a deployment or configuration mechanism supporting substitution, the value may remain the literal string `${DD_API_KEY}`. Setting a variable in a shell does not automatically cause every YAML file to reference that variable.

Know which tool is responsible for interpolation and when interpolation occurs. Docker Compose interpolation, deployment templates, and how the Agent reads configuration are distinct steps.

### Identifying Secrets by Reference

Instead of copying keys into reports, record a reference name, such as:

```text
observability/staging/datadog/agent-api-key
```

This name helps identify the management source. It is not the key value and is insufficient to prove the process received the secret correctly; you still need to check the provisioning flow and usage results.

## 6. Configuring DD_SITE

`DD_SITE` takes a site name, not a full UI URL.

```text
US1 site example: datadoghq.com
EU site example:  datadoghq.eu
```

The examples above do not list all sites. Choose the value matching your actual organization's site and the instructions for your deployment.

Do not use the following formats as substitutes for a site name in an option requiring `DD_SITE`:

```text
https://app.datadoghq.eu
https://api.datadoghq.eu
production
```

UI URLs, API base URLs, and environment names all serve different purposes.

### Do Not Choose Site Based on Application Host Location

An application running in a given cloud region does not automatically determine which site the Datadog organization belongs to. Confirm the organization and site selected by your organization.

### Check Endpoint Overrides

Some streams have dedicated URL or endpoint options. If an endpoint has been directly overridden, changing `DD_SITE` might not change the destination of every stream.

When metrics go to the right place yet logs or traces do not, check per-pipeline configuration. Do not treat a valid `DD_SITE` in one file as sufficient proof for the entire deployment.

## 7. Example Configuration File Without Real Keys

The snippet below illustrates non-secret settings; it assumes the API key is supplied separately to the process via deployment mechanisms.

```yaml
# Illustrative snippet, not a complete deployment configuration.
site: datadoghq.eu
env: staging

tags:
  - team:commerce
  - application:store
```

If the process also receives `DD_SITE`, `DD_ENV`, or `DD_TAGS`, know whether they override the file configuration and what the final values are. Avoid managing the same setting in multiple places without a convention.

Tags should have stable values suited for grouping. Do not attach passwords, tokens, personal data, or per-request IDs to global Agent tags. Global tags can be applied broadly to data and increase tag combinations if chosen poorly.

## 8. Environment Variables in a Shell Session

### PowerShell

Example setting non-secret values for the current session:

```powershell
$env:DD_SITE = 'datadoghq.eu'
$env:DD_ENV = 'staging'
$env:DD_TAGS = 'team:commerce application:store'
```

Example checking only for API key presence without printing the value:

```powershell
[pscustomobject]@{
    ApiKeyProvided = -not [string]::IsNullOrWhiteSpace($env:DD_API_KEY)
    Site = $env:DD_SITE
    Environment = $env:DD_ENV
}
```

The output only describes the environment of the current PowerShell process. It does not prove a Windows service, container, or application elsewhere receives the same values.

### Shell on Linux

Similar example:

```bash
export DD_SITE='datadoghq.eu'
export DD_ENV='staging'
export DD_TAGS='team:commerce application:store'
```

A process spawned from this shell may inherit the environment according to OS and launch mechanisms. Privilege escalation or service management tools may handle environments differently. Do not assume running a command with `sudo` preserves all variables, nor broadly pass the entire environment just to avoid finding the right configuration source.

### What to Avoid When Debugging

Do not share full environment variable listings if they contain secrets. Commands that print the entire environment or container config can expose API keys.

Prefer checking specific fields safely, verifying whether a value is present, and referencing secret sources. Knowing a variable exists still does not confirm it holds the right key.

## 9. Services Do Not Inherit Variables from Arbitrary Shells

An Agent running as a service is typically managed by a service manager. It does not pick up environment changes from an arbitrary shell window after starting.

### On Linux

If the Agent is started by a service manager, variables must be supplied through the appropriate service or deployment configuration mechanism. After changing configuration, reloading and restarting steps per the service management mechanism may be required.

Do not simply `export DD_API_KEY` in a terminal and conclude the service is using that key. Inspect the configuration source the service manager actually supplies to the process.

### On Windows

Setting `$env:DD_SITE` in PowerShell does not update the environment of a running Windows service. Restarting the service also does not mean the service picks up variables private to that PowerShell window.

Configure through mechanisms supported by the service deployment, then verify the process after changes. Do not default to placing secrets in machine-wide environment scope without evaluating read permissions and proper management mechanisms.

### Verify Changes After Applying

A process may continue using configuration read at startup. When changing API key or site, clearly identify whether reload, restart, or redeployment is needed. That operation may cause a collection gap, so manage it per operational procedures.

## 10. Passing Variables to Containers

Containers receive environment configuration at creation time per the deployment method. The host environment does not automatically become the container environment.

A Docker Compose snippet illustrating how variables are provided:

```yaml
services:
  datadog-agent:
    image: '${DATADOG_AGENT_IMAGE:?Must_select_approved_image}'
    environment:
      DD_API_KEY: '${DD_API_KEY:?Must_provide_API_key_via_secret_mechanism}'
      DD_SITE: 'datadoghq.eu'
      DD_ENV: 'staging'
      DD_TAGS: 'team:commerce application:store'
```

This is only an example of passing configuration, not a complete host collection deployment. Aspects like permissions, volumes, networking, and needed features must be designed for your environment.

In this example, Docker Compose resolves `${...}` expressions before creating the container. That differs from the Agent interpolating an arbitrary YAML file on its own.

### Old Containers Can Retain Old Values

Editing variables in the host shell or configuration source does not automatically update a running container's environment. A container restart operation may also keep using the environment configuration bound to the old container.

Use the appropriate workload update or recreation procedure, then verify the new configuration and data output. Do not look only at the edited Compose file.

### Kubernetes Fragment Example

```yaml
env:
  - name: DD_API_KEY
    valueFrom:
      secretKeyRef:
        name: datadog-agent-credentials
        key: api-key
  - name: DD_SITE
    value: datadoghq.eu
  - name: DD_ENV
    value: staging
```

This is an illustrative fragment for a container's environment section, not a complete Agent manifest. The Secret must exist and have proper access governance; referencing a Secret does not prove the entire secret lifecycle is secure.

When a Secret value changes, environment variables of a running process do not update automatically. Understand how the workload receives changes and redeploy when required by the mechanism in use.

## 11. Verifying Effective Configuration

A thorough check spans three layers:

| Layer | Question | Evidence |
| --- | --- | --- |
| Source | Are the file, secret, or deployment variables right? | Configuration references, non-secret values, and change history |
| Process | Did the running Agent receive that configuration? | Status, effective configuration, and secret-redacted logs |
| Outcome | Does data arrive in the right place? | Sample data matching organization, site, timestamp, and tags |

Some Linux deployments support commands to view status and integration configurations such as:

```bash
sudo datadog-agent status
sudo datadog-agent configcheck
```

Command invocation and where to view output vary by platform or container model. Do not share raw output before checking for sensitive information.

These commands are not automated checks for every configuration aspect. Read output according to the question asked: is the Agent using the expected destination, are checks running, are pipeline sends failing, and does data appear in the target organization?

### Successful Authentication Is Not Enough

A valid key belonging to a different organization may still fail project goals. An HTTP test from a shell also does not prove the Agent service shares the same network, proxy, or environment.

Final evidence must tie directly to the running component itself and data from the target source.

## 12. Workflow for Rotating API Keys or Changing Sites

### When Rotating an API Key

1. Identify the secret source and components using the old key.
2. Prepare a replacement key in the right organization per assigned permissions.
3. Update the secret provisioning mechanism and apply to relevant workloads.
4. Confirm processes pick up the new configuration, send data, and cause no abnormal gaps.
5. Revoke the old key per transition conditions or incident response procedures if leaked.
6. Update governance records and clean up any remaining old references.

Do not print old or new keys into logs to compare them. For identification, use safe management references and provisioning source evidence.

### When Changing Sites

Changing sites may mean changing the target organization and related conditions, not just editing a string. Check API key, endpoint overrides, logs/traces streams, access permissions, and destination settings.

Historical data does not automatically migrate just because the Agent sends new data to another site. Dashboards, monitors, and automations must also be evaluated as part of the migration plan.

Do not change sites to try fixing an unisolated error. First, confirm where the organization intends data to go.

## 13. Troubleshooting Isolation Table

| Symptom | Causes to Consider | Next Check |
| --- | --- | --- |
| Edited file yet destination unchanged | Environment variable or dedicated endpoint overriding | Configuration sources and effective values |
| Shell has `DD_API_KEY` yet service reports missing | Service does not receive shell environment | Variable provisioning mechanism for the service |
| Secret rotated yet Agent still failing | Process has not received change or wrong secret referenced | Whether workload updated, reference, and actual config |
| Site value contains `https://app...` | Confused UI URL with site name | `DD_SITE` value matching organization's site |
| Metrics arrive yet logs are missing | Logs pipeline has separate config or not properly enabled | Log source, read permissions, endpoint, and filters |
| Key accepted yet data missing in expected org | Wrong secret for another organization | Key provisioning source and where data actually appears |
| Container still uses old values after restart | Container retains environment from creation time | Workload update or recreation method |
| Network errors despite valid key config | Proxy, DNS, TLS, firewall, or endpoint | Connection path of the Agent process itself |

Preserve TLS validation and avoid sending secrets to unverified hostnames. Do not resolve configuration errors by dumping the entire environment or trying keys across arbitrary sites.

## 14. Conceptual Practice Exercise

An Agent running in a container has a configuration file specifying the US1 site. The container configuration passes `DD_SITE=datadoghq.eu`. An operator changes the variable in PowerShell on the host to US1 and then restarts the old container. Data still does not appear in the US1 organization being viewed.

Answer:

1. Before the change, which site was likely the effective value and why?
2. Does a variable in PowerShell automatically enter the old container?
3. Why might restarting the container not pick up the new value from the host?
4. Beyond site, what must be checked regarding the API key and organization?
5. Where should the configuration be updated to have one clear source?
6. What evidence will you collect without printing the API key?
7. After deploying the fix, what signs confirm data is going to the right place?

The exercise is complete when you separate the file, host environment, container environment, and process configuration, while also confirming the key's organization rather than changing `DD_SITE` alone.

## 15. Self-Check

1. What three distinct problems do API key, site, and environment tags solve?
2. When can environment variables prevent a file edit from having the expected effect?
3. Why does `${DD_API_KEY}` in a YAML file not automatically guarantee interpolation?
4. Does `DD_SITE` expect a site name or a UI URL?
5. What is the difference between setting a variable in a shell and configuring a variable for a service?
6. Does rotating a secret automatically update every running process or container?
7. Why verify the source, process, and actual received data?
8. What information can be used for debugging without exposing keys?

Describe the effective configuration of a specific process. This reasoning helps find the exact place to fix and keeps Datadog collection paths consistent across environments.