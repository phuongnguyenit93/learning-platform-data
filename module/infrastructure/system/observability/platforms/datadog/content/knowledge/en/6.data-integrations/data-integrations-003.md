# Structure of init_config, instances, and Service Access Permissions

An integration may already have a configuration file without collecting data yet. The file might be valid YAML syntax yet have the wrong `instances` type; the Agent might connect to the port yet the account lacks permission to read the needed information; one source succeeds while another fails.

In Datadog Agent check integrations, two common sections are `init_config` and `instances`. Understanding the structure properly helps you know which settings apply at the integration level, which sources are checked, and which credentials must be granted.

This lesson focuses on configuring checks that read services and the related access layers. Cloud integrations, application SDKs, or log pipelines may follow different models; do not apply a single YAML schema to every Datadog integration type.

## 1. Learning objectives

After this lesson, you can:

- Distinguish integration-level configuration from the instance list.
- Write a YAML structure with the right types and source scope.
- Explain why supported parameters depend on the integration and version.
- Separate the Datadog API key from source service credentials.
- Inspect networking, TLS, authentication, and data-read permission layers.
- Manage secrets using an appropriate mechanism instead of putting them directly in source code.
- Confirm each instance collects and forwards data.

You should know that YAML uses indentation, mappings, and sequences. Database admin privileges are not required for the reasoning exercises.

## 2. Basic configuration model

An integration file typically has this shape:

```yaml
init_config: {}

instances:
  - # Configuration for the first source according to the integration's schema.
    # Specific fields are declared here.
```

The example above only illustrates structure and is not enough to configure a real source.

Visualized:

```mermaid
flowchart TD
    F[Integration file or config source] --> I[init_config: integration-level configuration]
    F --> L[instances: list of sources]
    L --> A[Instance A]
    L --> B[Instance B]
    A --> S1[Service or endpoint A]
    B --> S2[Service or endpoint B]
    A --> D[Individual data and status]
    B --> D
```

Each integration defines its own fields and behavior. Do not move a field from `instances` up into `init_config` just to reduce repetition if the integration does not support it that way.

## 3. init_config: integration-level configuration

`init_config` is usually a mapping containing integration-level options defined by the check. For many simple configurations, it can be left empty:

```yaml
init_config: {}
```

This does not mean the integration is disabled. It simply indicates no additional options are declared in that section.

### Not a place to put every shared value

The name `init_config` easily leads learners to think any parameter can be put there and inherited by every instance. That interpretation is not true for all integrations.

For example, if an integration requires `host`, `username`, or an option per instance, placing it in `init_config` will not necessarily work. The check may ignore it, raise an error, or apply different behavior per the schema.

Cross-check the sample configuration file and requirements of the exact integration and exact version. An option existing in integration A does not automatically exist in integration B.

### Initialization is not successful connection

The integration-level configuration section being read does not prove the source is reachable. Connection and collection still need to occur per instance and check conditions.

## 4. instances: list of source configurations

`instances` is usually a sequence. Each element describes a source that the integration should check.

Simple Redis configuration example:

```yaml
init_config: {}

instances:
  - host: cache-a.internal
    port: 6379
    tags:
      - env:staging
      - component:cache
      - cache_role:session

  - host: cache-b.internal
    port: 6379
    tags:
      - env:staging
      - component:cache
      - cache_role:catalog
```

This is a structural example with hypothetical sources. If the service requires authentication, TLS, or other settings, add the exact fields supported by the integration version.

Two items in the list create two distinct source configurations. They can have separate execution results, errors, and data.

### What can a source be?

Depending on the integration, an instance may describe:

- Host and port of a service.
- URL of an endpoint.
- A database or a query scope.
- A socket or local connection mechanism.
- A source object per the check design.

Do not assume every integration uses fields named `host` or `url`. Specific fields and data types must follow the corresponding schema.

### Empty lists must be understood per check

```yaml
instances: []
```

For checks requiring sources declared via this list, an empty list does not automatically create a source to collect from. Some integrations or discovery mechanisms supply configuration differently; you must know where actual instances come from.

A file containing a configured `logs` section also does not automatically create metric instances. Pipelines can be declared and operate independently.

## 5. Valid YAML is not enough; it must match the schema

The following example may be parsed by a YAML parser as a mapping:

```yaml
instances:
  host: cache-a.internal
  port: 6379
```

However, if the integration requires `instances` to be a list, that structure is the wrong type. A `-` is needed for the element:

```yaml
instances:
  - host: cache-a.internal
    port: 6379
```

### Points to verify

| Point | Common error | How to check |
| --- | --- | --- |
| Indentation | `tags` accidentally placed outside the instance | Inspect mapping and sequence relationships |
| Data type | Passing a string when a boolean or list is required | Follow schema types; do not rely on implicit casting |
| Field name | Using options from a different integration | Cross-check the exact check and version |
| Field placement | Putting an instance parameter into `init_config` | Check the defined scope |
| Config source | Editing file on host while Agent container does not see it | Check mounts or distribution mechanism |
| Duplicate values | Same source declared both manually and via discovery | Check instances actually recognized by Agent |

Do not stop fixing just because the YAML parser stops throwing errors. Confirm the Agent recognizes the right instances and the check reads the source.

## 6. Access permission example with a database source

Part of a PostgreSQL configuration might look like:

```yaml
init_config: {}

instances:
  - host: postgres-staging.internal
    port: 5432
    dbname: appdb
    username: datadog_monitor
    password: ENC[postgres_monitor_password]
    tags:
      - env:staging
      - component:database
      - database_role:application
```

This example only illustrates structure and secret referencing; it is not a complete permission-granting guide. Additional observability features, PostgreSQL versions, and integrations may require different configurations or permissions.

`ENC[postgres_monitor_password]` is a reference format per the Agent's supported secret mechanism. It only works when a secret backend and related permissions have been properly configured. Writing that string into a file does not create a secret or a decryption mechanism.

### API key is not a database password

```text
Agent → database:
Uses credentials and permissions of the source service.

Agent → Datadog:
Uses corresponding Datadog credentials and endpoint.
```

If the check reports a PostgreSQL login error, inspect the source account. Do not rotate the Datadog API key to fix a database authentication error.

An Application key used for Datadog APIs requiring that key type also does not substitute for a source service password.

## 7. Access layers to inspect

Successful connection depends on multiple layers:

```text
Agent process
→ permission to read config and retrieve secrets
→ network path or socket
→ establish secure connection if applicable
→ authenticate to source
→ authorized to run collection operations
→ receive and interpret data
```

| Layer | Question to answer | Example failure |
| --- | --- | --- |
| Config and secret | Can the Agent account read config and retrieve the right secret? | Missing read permission or wrong secret reference |
| Network | Can the Agent reach the source address from its environment? | DNS, firewall, network policy, or wrong port |
| TLS | Do hostname, certificate, and trust configuration match? | Untrusted certificate or hostname mismatch |
| Authentication | Does the source accept the identity? | Wrong account, expired password, or auth mechanism mismatch |
| Authorization | Is the identity allowed to read the needed status? | Connected but query or command denied |
| Data | Does the source emit info matching integration conditions? | Source feature not enabled or data outside granted scope |

These are reasoning layers, not a deterministic mapping from one error code to one root cause. Read messages alongside check context and connection path.

## 8. Grant permissions according to actual integration operations

An observability account should have the permissions needed for the collection operations used. Do not grant full service admin privileges just because the first check reports missing permissions.

Appropriate workflow:

1. Identify the data and integration features to enable.
2. List the source operations those features require.
3. Use official requirements for the exact source and integration versions.
4. Grant permissions to the observability identity within the identified scope.
5. Verify results and supplement with justification if still missing.
6. Document the owner and credential rotation procedure.

### "Read-only" needs to be specific

A generic "read-only" label may be insufficient to read status views or observability-style admin commands. Conversely, broad read access might expose unnecessary business data.

Permissions must be defined on the specific views, commands, or endpoints per integration. Deeper collection features may need a different scope than basic metrics.

Do not assume every query-like operation has zero impact. Observability queries or commands still consume resources and can have source-specific characteristics.

### Observability account differs from application account

Using an appropriate identity for observability helps manage accountability and secret rotation with minimal dependency on business accounts. Exact design should align with organizational policies and service capabilities.

Do not rely on personal accounts as long-term dependencies without an ownership, permission-change, or handover plan.

## 9. Network must be tested from where the Agent actually runs

A personal laptop reaching a source does not prove an Agent container can reach it. The two environments may differ in DNS, network policies, proxies, and accounts.

Especially with `localhost`:

```text
Agent running on host:
localhost usually points to the host in that network namespace.

Agent in a separate container:
localhost points to the container's network namespace,
not automatically to a service in another container.
```

If the source and Agent are in the same container network, you can use the service name per the deployment model. If the source is on the host or another network, use an address and access path appropriate to the platform.

Do not solve every connectivity error by exposing services to the Internet. Only grant the access path needed for collection while keeping authentication and connection protection intact.

### TLS is a separate layer

An open port does not prove TLS is configured properly. If there are certificate errors, inspect the trust store, hostname, system clock, and TLS configuration per the source.

Do not disable certificate verification just to make the check stop erroring. Fix the root cause and preserve destination verification.

## 10. Secrets in configuration need a clear mechanism

Secret management options depend on the Agent and deployment environment. Whichever mechanism is used, you must know:

- Where is the secret stored?
- Which component is allowed to retrieve it?
- When is it retrieved and how is it updated?
- Does it appear in rendered files, logs, or diagnostic output?
- When rotating a secret, which process needs to reload configuration?

Do not assume a YAML file automatically interpolates shell variables:

```yaml
password: '${DATABASE_PASSWORD}'
```

Without a supporting substitution mechanism, this can remain a literal string. Distinguish deployment-tool interpolation, process environment variables, and the Agent's secret backend mechanism.

### When rotating a source password

You must coordinate updating the value at the source and where the Agent retrieves the secret per an appropriate procedure. A mismatched window can cause the check to fail and create data gaps.

After the change, verify a fresh execution and fresh success of that exact instance. Do not stop at confirming the secret store holds the new value.

When sharing output, use secret reference names and redacted error categories. Never print passwords, API keys, or the entire environment.

## 11. Checking configuration, execution, and end-to-end results

### Step 1: Does the Agent recognize the configuration?

On an appropriate Linux deployment, you can check:

```bash
sudo datadog-agent configcheck
```

Check whether the integration and instances were recognized properly. Command invocation and where to inspect configuration vary by environment.

If an instance is missing, inspect file path, mounts, syntax, schema, or discovery mechanism. A file existing in a repository does not prove the Agent is reading it.

### Step 2: Do instances execute successfully?

```bash
sudo datadog-agent status
```

Read per instance:

- Most recent run.
- Most recent success.
- Related errors or warnings.
- Actual data types produced.

If there are two sources, check both. One healthy source does not negate an error on the other source.

### Step 3: Use a manual run when appropriate

For example, with the Redis integration supported in the deployment:

```bash
sudo datadog-agent check redisdb
```

The `check` command executes collection activity; it may send commands or queries to the source. Use only within an appropriate testing scope and do not repeat continuously without purpose.

Manual results help isolate issues but do not prove the scheduled runs and forwarding pipeline of the running Agent have completed.

### Step 4: Confirm data in Datadog

Select the right organization, site, time range, and instance tags. Look for fresh data from the source, not just a chart still showing old values.

If the check collects successfully yet data does not appear, you may need to check forwarding, view permissions, filters, or latency. Continue hop by hop instead of granting extra source permissions without evidence.

## 12. Load on the source service

An integration may execute multiple operations per cycle. Increasing the number of instances or shortening the collection interval can increase observability load on the source.

Suppose each instance executes 4 operations in a 15-second cycle. With 3 instances and assuming comparable cycles:

```text
Average operations per second = 4 × 3 / 15 = 0.8
```

This is only a simple estimate. It does not reflect per-operation cost, bursty runs, retries, or additional queries. One expensive query can matter more than many cheap queries.

Before scaling up, confirm which metrics are needed, which interval meets freshness requirements, and whether the source can handle the load. Do not enable every extra feature just because it is in the sample file.

Instance tags should also be selective. Use values describing stable source properties; do not add user IDs or request IDs to every integration metric.

## 13. Scenario: Connected successfully but cannot read enough data

A database instance logs in successfully, yet part of the collection operations is denied. The operator wants to grant full admin privileges on the source for a quick fix.

Evidence-based inspection method:

1. Identify which operation or information was denied.
2. Check whether that capability is needed for the observability goal.
3. Cross-check permission requirements per source and integration versions.
4. Grant only the needed scope via the responsible owner, or disable unused features via the supported mechanism.
5. Re-verify the instance and fresh data.
6. Document the granted permissions along with the rationale.

If permissions are missing on a status view, there is no basis to automatically open all business data. If the source does not support a capability, increasing permissions will not create that capability.

## 14. Scenario: Two instances but only one source is visible

Configuration has `cache-a` and `cache-b`. `cache-a` has data; `cache-b` does not.

Inspect separately:

| Question | Purpose |
| --- | --- |
| Is `cache-b` recognized as an instance by the Agent? | Distinguish config-load failure from execution failure |
| Can the Agent connect from the current environment? | Check networking and address |
| Are credentials right for the source? | Avoid mistakenly using `cache-a`'s secret |
| Are permissions sufficient for needed operations? | Distinguish authentication from authorization |
| Do source tags make the two datasets hard to separate? | Check queries and identification |
| Is fresh data being forwarded? | Verify the final hop |

Do not use the integration name at an aggregate level or data from `cache-a` as evidence that `cache-b` is healthy.

## 15. Template for recording an instance

```text
Integration and version:
Configuration source:
Instance / target source:
Environment and tags:

Address and connection path:
TLS mechanism:
Source identity:
Secret reference:
Operations requiring permissions:

Cycle and expected load:
Config check timestamp:
Successful execution timestamp:
Fresh data confirmed:
Owner and secret rotation method:
```

This template is an operational note, not a YAML schema. Do not put secret values into the report.

A good note helps others distinguish source errors, config errors, and Datadog delivery errors without having to hunt down accounts or re-ask the whole context.

## 16. Reasoning practice exercise

You receive a file where `init_config` contains `host` and `password`, while `instances` is a mapping instead of a list. The Agent container does not mount the new config directory. The operator successfully tests connectivity from their laptop and concludes the integration has a bug.

Propose the troubleshooting order:

1. What needs to be checked regarding the integration's schema?
2. Why can YAML be readable yet still structurally invalid?
3. How do you determine which file the Agent actually picks up?
4. Why is connectivity from a laptop insufficient?
5. Which permission layers of the Agent itself must be checked?
6. How would you protect and reference the password?
7. What evidence confirms the instance collects and sends data successfully?

Your solution meets requirements when it fixes the structure per schema, checks the runtime environment, and does not use full service admin privileges as the default workaround.

## 17. Self-check

1. In what scope do `init_config` and `instances` differ?
2. Why can't you arbitrarily move shared parameters up to `init_config`?
3. How should an integration with multiple instances be inspected?
4. How does a Datadog API key differ from source credentials?
5. How are connectivity, authentication, and authorization three distinct layers?
6. Why does a `${...}` or `ENC[...]` string only work with a proper supporting mechanism?
7. What evidence distinguishes config not picked up from an execution error?
8. What does running a manual check prove and what does it not prove?
9. How do instance count and collection interval affect source load?

Answer using a concrete source and verification chain from configuration to fresh data. This approach ensures the integration provides sufficient data for operations while keeping access permissions and collection load within appropriate bounds.