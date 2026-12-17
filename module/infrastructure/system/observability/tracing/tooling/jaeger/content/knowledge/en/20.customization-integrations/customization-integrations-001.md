# Configuring the UI with a Separate File and Referencing It in jaeger_query

Jaeger v2 allows customizing the Jaeger UI using a separate configuration file. This file controls items such as the navigation menu, search limits, light/dark themes, the Dependencies and Monitor tabs, links from spans to log systems, trace ID display formatting, and several components used when embedding the UI into another application.

The UI file is frontend configuration, separate from Jaeger's pipeline configuration YAML. The Query process YAML only declares the path to the UI file via `extensions.jaeger_query.ui.config_file`. This organization allows operations teams to manage backend configuration and UI experience separately while mounting the same file across multiple Query replicas.

## 1. Two Different Configuration Layers

Jaeger v2 uses YAML following the OpenTelemetry Collector model to declare receivers, processors, exporters, connectors, and extensions. Within it, the `jaeger_query` extension runs the HTTP/gRPC Query API and serves the Jaeger UI.

The UI has a separate file in JSON or JavaScript format:

~~~text
Jaeger YAML config
  |
  +-- extensions.jaeger_query
          |
          +-- storage.traces
          |
          +-- ui.config_file ----------------------+
                                                   |
                                                   v
                                      config-ui.json or
                                      config-ui.js
                                                   |
                                                   v
                                            Jaeger UI
~~~

Example declaration in the Jaeger configuration:

~~~yaml
extensions:
  jaeger_query:
    storage:
      traces: primary
    ui:
      config_file: /etc/jaeger/ui/config-ui.json

service:
  extensions: [jaeger_storage, jaeger_query]
~~~

`config_file` is the path seen by the Jaeger Query process inside its runtime environment. If Jaeger runs in a container, the file must be mounted at that exact path inside the container. Placing the file in a host directory without mounting it into the container prevents Query from reading it.

The UI file does not replace the main YAML. It does not declare OTLP receivers, storage backends, pipelines, or authentication settings. Those configurations still belong in the Jaeger v2 YAML.

## 2. Choosing JSON or JavaScript

Jaeger UI accepts two formats:

| Format | Content | When to Use |
| --- | --- | --- |
| `.json` | A JSON object containing UI options directly | Default choice for most deployments |
| `.js` | A file defining a top-level `UIConfig()` function that returns the configuration object | When JavaScript functions are needed, e.g., a custom analytics plugin |

With JSON, the file starts with the configuration object directly, without wrapping it in a `ui` or `config` key. For example:

~~~json
{
  "themes": {
    "enabled": true
  },
  "dependencies": {
    "menuEnabled": true,
    "dagMaxNumServices": 150
  },
  "monitor": {
    "menuEnabled": false
  },
  "traceIdDisplayLength": 16
}
~~~

With JavaScript, the file must declare a top-level `UIConfig()` function that returns an object:

~~~javascript
function UIConfig() {
  return {
    themes: {
      enabled: true,
    },
    traceIdDisplayLength: 16,
    tracking: {
      customWebAnalytics: function (config, versionShort, versionLong) {
        return {
          init: function () {},
          isEnabled: function () {
            return true;
          },
          context: true,
          trackPageView: function (pathname, search) {},
          trackError: function (description) {},
          trackEvent: function (category, action, labelOrValue, value) {},
        };
      },
    },
  };
}
~~~

If a `.js` file lacks the `UIConfig()` function, the Query service cannot load the configuration. If JSON has invalid syntax or an unreadable path, the UI configuration also fails to load properly. Use JSON if you only need to change values; JavaScript is only necessary when callbacks or custom functions are genuinely needed.

## 3. Creating a JSON File and Referencing It from the Query Extension

A sample configuration can be saved at `config-ui.json`:

~~~json
{
  "themes": {
    "enabled": true
  },
  "dependencies": {
    "menuEnabled": true,
    "dagMaxNumServices": 150
  },
  "monitor": {
    "menuEnabled": false
  },
  "search": {
    "maxLookback": {
      "label": "7 days",
      "value": "7d"
    },
    "maxLimit": 1000
  },
  "menu": [
    {
      "label": "Runbooks",
      "items": [
        {
          "label": "Tracing operations guide",
          "url": "https://docs.example.internal/tracing",
          "anchorTarget": "_blank"
        },
        {
          "label": "Incident dashboard",
          "url": "https://grafana.example.internal/d/tracing",
          "anchorTarget": "_blank"
        }
      ]
    }
  ],
  "linkPatterns": [
    {
      "type": "tags",
      "key": "uniqueId",
      "url": "https://logs.example.internal/search?id=#{uniqueId}&traceId=#{trace.traceID}",
      "text": "Open related logs"
    },
    {
      "type": "traces",
      "url": "https://logs.example.internal/search?traceId=#{traceID}&from=#{startTime | add -60000000 | epoch_micros_to_date_iso}&to=#{endTime | add 60000000 | epoch_micros_to_date_iso}",
      "text": "Open logs for this trace"
    }
  ],
  "traceIdDisplayLength": 16,
  "criticalPathEnabled": true,
  "topTagPrefixes": ["http.", "db.", "rpc."],
  "disableFileUploadControl": true,
  "disableJsonView": false,
  "forbidNewPage": false
}
~~~

In the Jaeger YAML, reference the file:

~~~yaml
extensions:
  jaeger_query:
    storage:
      traces: primary
    ui:
      config_file: /etc/jaeger/ui/config-ui.json
~~~

The filename and path must match exactly. A single UI configuration file can be used across multiple Query replicas if they all mount the same content at the same path.

## 4. Mounting the File in Docker and Kubernetes

With Docker, mount the configuration file in read-only mode:

~~~bash
docker run --rm --name jaeger \
  -p 16686:16686 \
  -v ./config.yaml:/jaeger/config.yaml:ro \
  -v ./config-ui.json:/etc/jaeger/ui/config-ui.json:ro \
  jaegertracing/jaeger:2.23.0 \
  --config /jaeger/config.yaml
~~~

The path in `ui.config_file` must be `/etc/jaeger/ui/config-ui.json`, because that is the file location inside the container. The `--config` flag still points to the main Jaeger YAML.

In Kubernetes, the UI config can be stored in a ConfigMap:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: jaeger-ui-config
data:
  config-ui.json: |
    {
      "themes": {
        "enabled": true
      },
      "search": {
        "maxLookback": {
          "label": "7 days",
          "value": "7d"
        },
        "maxLimit": 1000
      },
      "traceIdDisplayLength": 16,
      "topTagPrefixes": ["http.", "db."]
    }
~~~

Mount the ConfigMap into the Query container:

~~~yaml
spec:
  template:
    spec:
      containers:
        - name: jaeger-query
          volumeMounts:
            - name: ui-config
              mountPath: /etc/jaeger/ui
              readOnly: true
      volumes:
        - name: ui-config
          configMap:
            name: jaeger-ui-config
~~~

In that container's Jaeger YAML configuration, use:

~~~yaml
extensions:
  jaeger_query:
    ui:
      config_file: /etc/jaeger/ui/config-ui.json
~~~

A ConfigMap is suitable for non-secret UI configuration managed alongside deployment manifests. If you modify the ConfigMap, follow your cluster's rollout/restart procedure for the Query service and verify that the UI picks up the new configuration. Do not assume a file updated on the node is automatically applied if the process has not reloaded the configuration.

## 5. Navigation Menu and Links

The `menu` field creates custom links in the global navigation area at the top right of the UI. You can declare single links or dropdown link groups.

A menu item has the following fields:

| Field | Meaning |
| --- | --- |
| `label` | Display text |
| `url` | Target URL; optional |
| `anchorTarget` | Target for opening the link: `_self`, `_blank`, `_parent`, or `_top` |

A menu group uses `label` and an `items` array. For example:

~~~json
{
  "menu": [
    {
      "label": "Observability",
      "items": [
        {
          "label": "Runbook",
          "url": "https://docs.example.internal/observability",
          "anchorTarget": "_blank"
        },
        {
          "label": "Grafana",
          "url": "https://grafana.example.internal",
          "anchorTarget": "_blank"
        }
      ]
    },
    {
      "label": "Status page",
      "url": "https://status.example.internal",
      "anchorTarget": "_blank"
    }
  ]
}
~~~

The menu helps operators jump from Jaeger to runbooks, dashboards, or relevant internal systems. Use stable HTTPS URLs and only include destinations that Jaeger users are permitted to access. Do not put tokens, passwords, or credentials in URLs because menu values are sent to the browser.

## 6. Search Limits in the UI

The `search` section controls several limits on the Search page:

- `maxLookback` limits the maximum time range selectable in the Lookback dropdown. Values greater than this limit are not displayed.
- `maxLookback.label` is the displayed time label; the UI automatically prepends the word “Last”.
- `maxLookback.value` is the value sent in the query, for example `6h`, `2d`, or `7d`.
- `maxLimit` limits the maximum search depth a user can request from the form.

Example:

~~~json
{
  "search": {
    "maxLookback": {
      "label": "2 days",
      "value": "2d"
    },
    "maxLimit": 1500
  }
}
~~~

These limits govern the UI form, not the retention policy or storage access permissions. If storage retains traces for only 24 hours, setting Lookback to 7 days will not make old data reappear. Conversely, if query load must be restricted at the system level, additional configuration is required at the backend, gateway, or storage layer.

## 7. Enabling/Disabling Dependencies, Monitor, and Themes

Major UI sections can be enabled or disabled using configuration blocks:

| Option | Default per Jaeger UI Docs | Effect |
| --- | --- | --- |
| `dependencies.menuEnabled` | `true` | Shows the Dependencies/System Architecture button |
| `dependencies.dagMaxNumServices` | `200` | Service count threshold before the dependency DAG is disabled |
| `monitor.menuEnabled` | `false` | Shows the Monitor tab |
| `themes.enabled` | `false` | Shows the light/dark theme toggle button |

Example:

~~~json
{
  "dependencies": {
    "menuEnabled": true,
    "dagMaxNumServices": 120
  },
  "monitor": {
    "menuEnabled": true,
    "docsLink": "https://docs.example.internal/spm",
    "emptyState": {
      "mainTitle": "Service monitoring is not ready",
      "subTitle": "No metrics available",
      "description": "Configure a metrics storage backend and emit RED metrics.",
      "alert": {
        "message": "Monitor requires a metrics storage backend",
        "type": "info"
      }
    }
  },
  "themes": {
    "enabled": true
  }
}
~~~

`dagMaxNumServices` limits the graph size the browser must render. When the number of services exceeds the threshold, Jaeger disables the DAG view to prevent the UI from becoming unresponsive. Choose the threshold based on browser capability and the actual number of services.

Enabling `monitor.menuEnabled` only makes the Monitor tab appear. It does not generate RED metrics or configure metrics storage on its own. The Query service still requires a metrics backend and an appropriate SPM pipeline. `monitor.docsLink` provides a help link; `emptyState` lets you customize the title, description, and alert when no data is available yet.

The theme toggle lets users switch between light and dark mode. When `themes.enabled` is disabled, the UI always uses the light theme. When enabled, the user's choice is stored in the browser's local storage; if no preference is saved yet, the UI uses the operating system's color preference.

## 8. Archiving Traces and Storage Prerequisites

`archiveEnabled` enables or disables the Archive Trace button on the trace detail page. The default is `false`.

~~~json
{
  "archiveEnabled": true
}
~~~

Only enable this option when the Query service is already configured with archive storage. The UI option only exposes the action; it does not create an archive backend or retention policy.

Archived traces can only be retrieved directly by ID and do not appear in normal search results. In operations, distinguish traces residing in primary storage from archived traces to avoid mistaking this behavior for a broken search index.

## 9. Creating Links from Spans to Logs or External Systems

`linkPatterns` creates links from data displayed in the Jaeger UI to external systems such as Kibana, Grafana, or internal pages. Each pattern has:

| Field | Meaning |
| --- | --- |
| `type` | Applicable metadata area: `process`, `tags`, `logs`, or `traces` |
| `key` | Name of the attribute/tag/process/log to turn into a link; not needed for `traces` |
| `url` | Target URL; supports templates |
| `text` | Link tooltip; also supports templates |

For example, if a span has the tag `uniqueId`, users can open the corresponding log page:

~~~json
{
  "linkPatterns": [
    {
      "type": "tags",
      "key": "uniqueId",
      "url": "https://logs.example.internal/search?id=#{uniqueId}&traceId=#{trace.traceID}",
      "text": "Open logs for this request"
    }
  ]
}
~~~

With `type: "traces"`, the link applies to the entire trace and does not require `key`:

~~~json
{
  "linkPatterns": [
    {
      "type": "traces",
      "url": "https://logs.example.internal/search?traceId=#{traceID}",
      "text": "Open logs for this trace"
    }
  ]
}
~~~

Templates use the `#{field-name}` syntax. Jaeger substitutes fields with the currently displayed data. Trace-level fields available in `traces` patterns include:

- `duration`
- `endTime`
- `startTime`
- `traceName`
- `traceID`

For `process`, `tags`, or `logs` patterns, trace-level fields can be referenced with the `trace.` prefix, such as `trace.traceID` and `trace.startTime`.

## 10. Formatting Values in Link Templates

Jaeger supports formatting functions in templates using the syntax `#{field | function}`. Multiple functions can be chained to transform a value before building the URL.

| Function | Effect | Example |
| --- | --- | --- |
| `epoch_micros_to_date_iso` | Converts a microsecond timestamp since Unix epoch to ISO date/time | `#{startTime | epoch_micros_to_date_iso}` |
| `add` | Adds an integer to a numeric value | `#{startTime | add 60000000}` |
| `pad_start` | Prepends characters to a string until it reaches the required length | `#{traceID | pad_start 32 0}` |

Example opening logs in a window of one minute before and after the trace:

~~~json
{
  "linkPatterns": [
    {
      "type": "traces",
      "url": "https://logs.example.internal/search?from=#{startTime | add -60000000 | epoch_micros_to_date_iso}&to=#{endTime | add 60000000 | epoch_micros_to_date_iso}&traceId=#{traceID}",
      "text": "Open logs around this trace"
    }
  ]
}
~~~

`startTime` and `endTime` in trace templates are represented in microseconds since Unix epoch; `add` takes an integer offset in the same unit. For example, 60,000,000 microseconds equals 60 seconds. Use formatting functions to produce human-readable timestamps instead of converting them manually in the log system.

When building links from tags, select only attributes with stable values suitable for URLs. Do not assume arbitrary tag values are already safely URL-encoded; avoid using user-controlled content, strings with control characters, or sensitive data directly in URL templates.

## 11. Adjusting Trace and Span Display

Several options help align the UI with operational conventions:

| Option | Effect |
| --- | --- |
| `traceIdDisplayLength` | Number of trace ID characters displayed in lists and trace pages; default `7` |
| `criticalPathEnabled` | Enables/disables critical path highlighting; default `true` |
| `topTagPrefixes` | Promotes tags matching the selected prefixes to the top of the span tag list |
| `traceGraph.layoutManagerMemory` | Memory allocation for GraphViz when rendering the trace graph; defaults to 16 MiB and should be a power of two |

Example:

~~~json
{
  "traceIdDisplayLength": 20,
  "criticalPathEnabled": true,
  "topTagPrefixes": [
    "http.",
    "db.",
    "rpc.",
    "messaging."
  ],
  "traceGraph": {
    "layoutManagerMemory": 16777216
  }
}
~~~

Shorter trace IDs make lists easier to read, though users may find it harder to distinguish IDs sharing a prefix. Choose a length sufficient for operational workflows while keeping the full trace ID in logs and APIs.

`topTagPrefixes` only changes tag display order; it does not alter span data or storage indexes. For instance, placing `http.` and `db.` first helps investigators see status codes, routes, and database attributes more quickly.

`criticalPathEnabled` controls critical path highlighting in the trace view. If large traces cause GraphViz to report errors expanding memory, `traceGraph.layoutManagerMemory` can be increased in powers of two, but only increase it when evidence shows it is necessary because it raises browser memory usage.

## 12. Disabling Controls in Embedded Mode

Jaeger UI supports embedded mode via the `uiEmbed=v0` URL query parameter. Both the Search page and Trace page can be embedded in dashboards or internal applications.

Several UI configuration options are useful for embedding:

- `disableFileUploadControl: true`: hides the button for uploading trace JSON from a file.
- `disableJsonView: true`: hides the JSON view option on the trace page.
- `forbidNewPage: true`: restricts links from opening in a new tab/window.

Example:

~~~json
{
  "disableFileUploadControl": true,
  "disableJsonView": true,
  "forbidNewPage": true
}
~~~

The trace page can be opened in embedded mode:

~~~text
https://jaeger.example.internal/trace/<trace-id>?uiEmbed=v0
~~~

The Search page also supports embedded mode with `uiEmbed=v0` and query parameters such as service, time range, limit, and lookback. You can use `uiSearchHideGraph=1` to hide the scatter plot on the search page. On the trace page, `uiTimelineCollapseTitle=1`, `uiTimelineHideMinimap=1`, and `uiTimelineHideSummary=1` help compact the interface inside narrow panels.

Embedded mode only adjusts presentation. It does not replace authentication, authorization, or Query API protection. The embedding application must still control who can access Jaeger and trace data.

## 13. Analytics and Privacy

The `tracking` section controls UI analytics:

- `gaID`: Google Analytics tracking ID; any non-`null` value enables Google Analytics tracking.
- `trackErrors`: enables/disables sending error information when a valid analytics tracker is configured; default is `true`.
- `customWebAnalytics`: factory function for a custom analytics plugin, usable only in a JavaScript file.

Do not enable analytics merely for testing without determining what data is sent externally, who manages the tracker, and your organization's consent/privacy policies. Do not map cookies containing sessions or tokens into analytics dimensions. The UI file is delivered to the browser and therefore must not contain secrets, API keys, or credentials.

If analytics is not needed, omit `gaID` and custom trackers. The `trackErrors` option only has an effect when a valid tracker is present.

## 14. Verifying Configuration After Deployment

After mounting the UI file and updating `config_file`, verify in order:

1. Confirm the file exists in the Query container's filesystem at the exact path.
2. Confirm the user running Jaeger has read permission on the file.
3. Check that the `jaeger_query` extension is declared under `service.extensions`.
4. Check that the YAML has `extensions.jaeger_query.ui.config_file` pointing to the right file.
5. Confirm the `.json` or `.js` extension matches the file contents.
6. For JSON, parse the file with a JSON validator before deploying.
7. For JavaScript, confirm there is a top-level `UIConfig()` function returning an object.
8. Start/roll out the Query service and check logs if the file cannot be read or parsed.
9. Open the UI and verify menus, themes, search limits, and link patterns.
10. Verify that generated links contain the right trace/tags and point to the target system.

When running multiple Query replicas, all replicas must use the same configuration version or the same ConfigMap revision. If one replica mounts an older file, users may see inconsistent UI behavior depending on which replica the load balancer routes requests to.

## 15. Troubleshooting

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| UI does not apply customizations | `config_file` has wrong path or is not mounted | Check the path inside the Query container |
| Logs report UI config cannot be read | File does not exist or user lacks read permission | Fix volume mount, filename, and permissions |
| Logs report JSON parse failure | Missing comma, brace, or invalid JSON value | Validate JSON before deploying |
| `.js` file does not load | Missing top-level `UIConfig()` function | Declare the function and return an object |
| Menu does not display links | Invalid `menu` structure, missing `label` or URL | Check items and `items` groups |
| Tag link opens wrong page | `type`, `key`, or tag name does not match span data | Open a trace and compare against actual tags |
| Time link is skewed | Milliseconds used instead of microseconds or wrong offset | Check units and formatting chain |
| Monitor appears but has no data | Only UI menu enabled, metrics storage/SPM not configured | Check metrics backend and RED pipeline |
| Dependencies is empty | No dependency aggregation or storage lacks graph data | Check dependency data and aggregation job |
| Archive button fails | UI enables archive but Query lacks archive storage | Configure archive backend or disable `archiveEnabled` |
| Replicas display differently | Replicas mount different ConfigMap revisions | Synchronize rollout and configuration across all replicas |

Do not use UI options to hide backend errors. For example, hiding the Monitor tab does not fix metrics storage; enabling the Monitor tab does not generate metrics either. Similarly, menu links only navigate users and do not verify access permissions on the target system.

## 16. Hands-on Lab

Deploy Jaeger v2 with the Query service and a separate `config-ui.json` file.

Perform the following steps:

1. Create a JSON config enabling the theme toggle, keeping Dependencies enabled, and limiting Search lookback to 2 days.
2. Add a dropdown menu with links to runbooks and Grafana.
3. Configure `jaeger_query.ui.config_file` to point to the created file.
4. Mount the file into a container or Kubernetes ConfigMap in read-only mode.
5. Start the Query service and verify the options appear in the UI.
6. Add a link pattern from the `uniqueId` tag to a log system.
7. Add a trace-level link using `traceID`, `startTime`, `endTime`, and `epoch_micros_to_date_iso`.
8. Enable `traceIdDisplayLength` and `topTagPrefixes` to adjust trace presentation.
9. Try enabling Monitor before configuring metrics storage; observe the UI state and explain why the tab has no data.
10. Configure archive storage in the lab environment, then enable `archiveEnabled`; verify archived traces can only be retrieved directly by ID.
11. Create a malformed JSON file and a JS file missing `UIConfig()` to inspect error logs.
12. Test embedded mode with `uiEmbed=v0` and component-hiding options.

Learners complete the lab when they can distinguish Jaeger configuration YAML from the UI config file, reference `config_file` properly, choose between JSON and JavaScript, configure menus/link patterns/search limits, and explain which UI options require backend support.

## 17. References

- [Jaeger v2.23 – Frontend/UI Configuration](https://www.jaegertracing.io/docs/2.23/deployment/frontend-ui/): UI config schema, JSON/JavaScript, themes, Dependencies, Monitor, menu, search limits, link patterns, and embedded mode.
- [Jaeger v2.23 – Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/): YAML configuration, `jaeger_query` extension, and `ui.config_file`.
- [Jaeger v2.23 – Deployment](https://www.jaegertracing.io/docs/2.23/deployment/): running Jaeger with configuration files and mounting files in containers.
- [Jaeger UI – Configuration Types](https://github.com/jaegertracing/jaeger-ui/blob/main/packages/jaeger-ui/src/types/config.ts): configuration types for menus, link patterns, tracking, search, monitor, and UI controls.
