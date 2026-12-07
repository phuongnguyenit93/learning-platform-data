# Activating an Integration and Verifying Data Is Actually Received

An integration may already be added to an organization without collecting any data yet. Accompanying dashboards can also appear before the source is properly configured. Therefore, you must distinguish installation or connection status from evidence that fresh telemetry has arrived in Datadog.

This lesson builds a general workflow, then applies it to HTTP Check: the Agent calls an assigned endpoint, generates availability and response time signals, and you verify the exact data in Datadog.

## 1. Identify the integration type before activating

Datadog has different connection types, including Agent-based integrations, integrations using authentication with external services, and integrations via libraries. Installation and configuration depend on the connection type. [Introduction to Integrations](https://docs.datadoghq.com/getting_started/integrations/)

| Collection path type | Where to pay attention | Example question |
|---|---|---|
| Via Agent | Check package, instance config, source accessed by Agent | Can the Agent read the service status? |
| Via provider account or API | Connection, permissions, account and resource scope | Does the integration have permission to read the right resources? |
| Via application library | Library install, initialization, config, and export path | Is the process actually emitting telemetry? |

Do not apply the `conf.d` file-editing workflow to every integration. Conversely, clicking an item in the UI does not automatically configure a private endpoint reachable only by an Agent on an internal network.

## 2. "Enabled" may be only one stage

A useful verification chain:

```mermaid
flowchart LR
    A[Select integration] --> B[Install or connect required components]
    B --> C[Configure the right source]
    C --> D[Access and collect signals]
    D --> E[Export data]
    E --> F[Query fresh data in Datadog]
```

Each stage has a type of evidence:

| Stage | Evidence |
|---|---|
| Component present | Appropriate package, library, or connection is confirmed |
| Configuration recognized | Instance or source scope appears correctly |
| Collection succeeded | Execution result and source status |
| Sending succeeded | No blocking errors in the relevant export path |
| Received properly | Fresh data present in the right site, organization, and query scope |

A UI resource being created does not by itself prove subsequent stages have completed.

## 3. Read the integration page with a goal

Before configuring, determine from the official documentation:

1. **Installation:** Is the component bundled with the Agent or does it need separate installation?
2. **Configuration:** Which source must be declared and which permissions are required?
3. **Data Collected:** Which metrics, events, or service checks are produced?
4. **Validation:** How to verify at the collector?
5. **Troubleshooting:** Where do common errors lie?

Record the check name and expected signal names. The product name displayed in the catalog may differ from the name used in the CLI.

Do not guess metric names from the integration name. If the integration produces a service check, searching for a non-existent metric will lead your investigation in the wrong direction.

## 4. Hands-on scenario: HTTP Check

HTTP Check tests local or remote HTTP endpoints and can submit response times. This check comes bundled with the Agent package; instance configuration is placed in `http_check.d/conf.yaml`, then `http_check` is verified in Agent status. [HTTP Check](https://docs.datadoghq.com/integrations/http_check/)

### 4.1. Input prerequisites

Prepare:

- An Agent already sending baseline data.
- A test endpoint permitted to be accessed periodically.
- An address reachable from the Agent's environment.
- Permission to edit integrations on the host or corresponding management source.
- Permission to view data in the destination organization.
- A dedicated name and tag for the test instance.

Example used:

```text
http://127.0.0.1:8080/health
```

This address is only appropriate when the endpoint truly resides in the network namespace that the Agent understands as `localhost`. If the Agent is in a container or on another machine, substitute the appropriate address from where the Agent actually runs.

### 4.2. Choose an endpoint that causes no business state changes

A health endpoint should be a status-reading path suited to the test goal. Do not pick a URL that creates orders, deletes data, or sends notifications and call it repeatedly to verify an integration.

You also need to understand what the endpoint is checking. A healthy process response does not necessarily confirm the entire course enrollment journey or all dependent services.

## 5. Declare configuration with a clear scope

On Linux, example file:

```text
/etc/datadog-agent/conf.d/http_check.d/conf.yaml
```

Illustrative content:

```yaml
init_config:

instances:
  - name: learning-api-health-lab
    url: http://127.0.0.1:8080/health
    timeout: 3
    http_response_status_code: 200
    collect_response_time: true
    tags:
      - env:staging
      - service:learning-api
      - probe:learning-api-health-lab
```

Options for timeout, expected status code, response time collection, and tags are described in the official configuration example. Options must match the integration version in use. [HTTP Check Configuration Example](https://github.com/DataDog/integrations-core/blob/master/http_check/datadog_checks/http_check/data/conf.yaml.example)

This is configuration for a practice endpoint; replace the URL with your assigned source. Do not add a duplicate if an instance checking the same source already exists.

### 5.1. Meaning of the decisions

| Field | Purpose |
|---|---|
| `name` | Identifies the configured instance |
| `url` | Actual source called by the Agent |
| `timeout` | Wait limit for the check attempt |
| `http_response_status_code` | Expected response criterion for the test |
| `collect_response_time` | Collects the response time signal |
| `env` and `service` | Places results in operational context |
| `probe` | Distinguishes the practice check source |

`probe` is a tag defined by this lesson to query a clear scope, not a mandatory field of HTTP Check.

If checking a remote service, the metric's host may be the machine running the checking Agent. Do not infer that the machine submitting the measurement is the machine providing the endpoint; use the `probe` and source context to read the meaning accurately.

### 5.2. Credentials and TLS

If the endpoint uses authentication or HTTPS, configure according to documentation and environment requirements. Do not put secrets into instance names, widely visible URLs, or tags.

A TLS error should be investigated across certificate, hostname, and trust chain. Do not default to disabling TLS verification as a way to complete an integration.

## 6. Apply and verify at the Agent

On Linux using systemd:

```bash
sudo systemctl restart datadog-agent
sudo datadog-agent status
```

To view configuration and test the check, with the Agent account confirmed as `dd-agent`:

```bash
sudo -u dd-agent -- datadog-agent configcheck
sudo -u dd-agent -- datadog-agent check http_check
```

Use service management commands and identities suited to the actual platform.

`status`, `configcheck`, and `check` serve different purposes: viewing status, viewing loaded configuration, and executing the specified check. [Agent Commands](https://docs.datadoghq.com/agent/configuration/agent-commands/)

### 6.1. Was the configuration picked up?

In the relevant output, confirm:

- `http_check` is present.
- Correct instance.
- Correct URL.
- Correct tags.
- No unintended duplicate instances.
- No blocking configuration errors.

If the configuration has not been picked up, do not investigate metrics in dashboards yet. Fix the configuration source and how it is applied.

### 6.2. Can the check execute?

Read results per instance.

There are two types of conclusions to separate:

- The collector ran and produced a result reporting that the endpoint did not meet requirements.
- The collector could not run due to a configuration or component error.

A service check reporting a bad status can be accurate data about the source, not proof that the integration is not working.

### 6.3. What are the limits of a manual test?

A manual check run does not prove the service runs properly on schedule. The test process may differ in permission context or timing from the service.

After testing, return to the running Agent's `status` and confirm fresh data in Datadog.

Do not run a check that has many instances outside your assigned scope just to see what happens. Execution can send requests to all declared sources.

## 7. Verify fresh data in Datadog

### 7.1. Choose the right scope

Open the right site and organization. Select a time range around when the configuration was applied, with a clear timezone.

Start from the signal name identified in Data Collected, not from a general dashboard with unclear filters.

### 7.2. View response time

HTTP Check provides the metric `network.http.response_time` in seconds. When no response is received, you should not assume the response time metric still has a fresh value to view. [HTTP Check](https://docs.datadoghq.com/integrations/http_check/)

Illustrative query:

```text
avg:network.http.response_time{env:staging,service:learning-api,probe:learning-api-health-lab}
```

If multiple Agents perform the check, you may need to group or filter by `host` to distinguish measurement locations.

Check:

1. There are data points after the deployment timestamp.
2. The `probe` tag is correct.
3. Values have the expected unit.
4. Data continues updating as designed.
5. You did not accidentally mix in an old probe with a similar name.

### 7.3. View the service check

HTTP Check has the service check `http.can_connect`. Find it in the appropriate viewer or alert configuration, then scope it by the tag of the practice instance.

Do not confuse:

```text
http.can_connect           -> service check
network.http.response_time -> time metric
```

Similar names do not mean the same data type. Querying and usage in monitors must match each type.

### 7.4. Bad data can still mean successful data reception

Suppose the endpoint returns a status code outside the configured criterion. The service check may reflect a failing state.

In that case, the right conclusions may be:

- The integration received and sent the result.
- The endpoint has not met the check condition.
- You need to address the cause at the source or fix the criterion if the criterion does not match the goal.

Do not fix the status by widening accepted response codes to everything without understanding endpoint behavior.

## 8. Confirm continuity and freshness

A metric appearing in the autocomplete list does not prove the current deployment is working. That could be data from an old configuration.

Recommended workflow:

1. Record the time of application.
2. Identify fresh points within that scope.
3. Observe at a subsequent point in time.
4. Confirm data progresses forward.
5. Cross-check Agent and source tags.

Do not require a number to change visibly to count as fresh data. A lightweight endpoint may have relatively stable response times.

Conversely, do not treat a still-rendered chart line as proof the source is still active; understand data point timestamps and gap rendering.

## 9. If the integration uses a cloud API instead of an Agent

The verification workflow follows the same logic, though the evidence moves location.

| For Agent-based integration | For account or API integration |
|---|---|
| Inspect instance configuration | Inspect account, project, and source scope |
| Check Agent access permissions | Check provider connection permissions |
| Run a targeted check | Check sync status or provided error messages |
| Check collector status | Check connection and data collection status |
| Query fresh data | Query the right resource, region, and signal type |

Do not automatically expand permissions to the entire cloud account just because one signal is missing. Know what permission the data requires, which source is missing, and product limitations.

A resource appearing in inventory does not guarantee it has every expected metric. Read the integration's actual data scope.

## 10. Out-of-the-box dashboards are a supporting tool

A dashboard bundled with an integration helps explore data quickly, but often contains assumptions about metrics, tags, and sources.

If a dashboard is empty:

1. Verify data using a minimal query.
2. Cross-check environment, instance, and host filters.
3. Check whether that metric is within the enabled scope.
4. Check the time range.
5. Check viewer permissions.

Do not alter the collection source just because a widget has an unsuitable filter. Also do not treat being able to open the dashboard as proof the integration has received data.

Once the baseline path is verified, you can save an appropriate view and create monitors with specific operational goals.

## 11. Diagnostic table

| Symptom | Layer to inspect |
|---|---|
| Check not visible in Agent | Installed component, check name, loaded configuration |
| Configuration present but wrong endpoint | Management source and deployed values |
| Connection refused | Address, port, source state, and network namespace |
| Timeout | Connectivity, slow source, proxy, and timeout limit |
| Authentication error | Secrets and source-side permissions |
| Check result reports failing source | Criterion and actual endpoint status |
| Check healthy but metric missing | Sending path, metric name, tags, time, and permissions |
| Metric present but service check missing | Signal type, filters, and search location |
| Data present but in wrong environment | Tag configuration across layers |
| Two identical sources present | Duplicate instances or multiple Agents measuring |

Follow specific evidence. An error on the source endpoint differs from a connectivity error from the Agent to Datadog.

## 12. Avoid duplicate collection and mismeasuring semantics

If multiple Agents check the same URL, results may validly reflect multiple measurement locations. However, without knowing that, an average can blend different network conditions.

Before scaling out, determine:

- Are one or multiple check locations needed?
- Which tag distinguishes locations?
- Who owns the instances?
- How should dashboards aggregate?
- Should monitors react to one location or all?

Do not remove a source just because you see the same URL if two sources are designed to observe two different network paths. Conversely, do not keep unintended duplicates without operational ownership.

For an integration with many metrics, enable only options serving the questions you need to answer. Expanding data must go hand in hand with managing permissions, resources, and scope.

## 13. Acceptance criteria for an integration

| Criterion | Required evidence |
|---|---|
| Right goal | Source and operational question are described |
| Right connection method | Appropriate Agent, API, or library |
| Effective configuration | Instance or source account is confirmed |
| Sufficient permissions | Data collected using the actual identity |
| Fresh data | Data points or events exist after deployment timestamp |
| Right context | Host, resource, environment, and ownership match |
| Accurate meaning | Source status distinguished from collector status |
| Maintainable | Has management source, owner, and secret rotation method |
| Clear limits | States data types or features not yet deployed |

An "integration installed" status is insufficient for this table.

## 14. Practice exercise

1. Choose HTTP Check or an assigned integration.
2. Read installation, configuration, data collected, and validation steps.
3. Record the source, collector location, and expected signal names.
4. Set up an instance with a dedicated tag.
5. Apply the configuration.
6. Check configuration and execution at the collector.
7. Query fresh data in Datadog.
8. Cross-check at least two timestamps.
9. Record source status and conclusion limits.
10. Hand over configuration and ownership.

If asked to test a failure state, only use an authorized test source and assigned method. Do not disrupt a business endpoint to prove an integration can report errors.

Suggested report:

```text
Integration and connection type:
Source or instance:
Collection location:
Non-secret configuration details:
Time applied:
Configuration evidence:
Execution evidence:
Signals and verification queries:
Fresh data:
Source status:
Owner and limits:
```

## 15. Self-check questions

1. Why is adding an integration in the UI not enough to prove data exists?
2. Where do the three common collection path types differ in configuration location?
3. What investigation mistake does Data Collected help avoid?
4. Why must `localhost` be understood from where the Agent runs?
5. Is a check executing successfully but reporting an unhealthy endpoint an integration installation error?
6. How does a service check differ from a response time metric?
7. Why are fresh data points after the deployment timestamp required?
8. What steps should be used to inspect an empty dashboard?
9. When is having multiple Agents check the same URL valid?
10. What evidence is sufficient to accept an integration?

Activating an integration starts a data pipeline. Only when you have verified configuration, execution, context, and fresh data at the destination does that path have a solid basis for dashboards, investigations, and alerts.