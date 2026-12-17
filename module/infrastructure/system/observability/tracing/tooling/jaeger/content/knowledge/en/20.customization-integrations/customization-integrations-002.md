# Customizing Navigation, Links, and Trace Display Options

## Objectives

Jaeger UI is the interface for searching traces, viewing timelines, inspecting span details, and investigating dependencies. In internal environments, operators often need to add links to runbooks, log explorers, or deployment systems; limit Search time ranges and result counts; prioritize important tags; or embed the trace view into an operations portal. Jaeger v2 supports many of these options through the Query extension's UI configuration and query parameters for embedded mode.

Key customizations include:

- Adding menus and navigation links to documentation, runbooks, and internal systems.
- Creating links from process attributes, span tags, logs, and trace metadata.
- Enabling light/dark themes, Monitor, Dependencies, and archive controls.
- Limiting maximum lookback and Search result counts.
- Adjusting displayed Trace ID length, tag ordering, and critical path visualization.
- Hiding selected controls and embedding Search/Trace pages into other applications.

Jaeger v2 is built on the OpenTelemetry Collector framework. UI customizations are configured in the `jaeger_query` extension, not in the OTLP receiver or storage exporter. UI configuration alters presentation and navigation; it does not change collected spans, sampling policies, retention, or data access permissions in storage.

After this lesson, you will be able to:

- Load JSON or JavaScript UI config for Jaeger Query.
- Add navigation links and dropdown menus for operational documentation.
- Create template-based links from span metadata to log/search systems.
- Select tag prefixes, Trace ID display length, and critical path behavior.
- Restrict Search controls according to user requirements.
- Configure embedded mode for dashboards or portals.
- Deploy configuration safely, test links, and troubleshoot startup errors.

## Where Does UI Configuration Live in Jaeger v2?

The Jaeger Query extension serves HTTP/gRPC Query APIs and the UI frontend. The UI config file is specified at `extensions.jaeger_query.ui.config_file`. The file can be JSON (`.json`) or JavaScript (`.js`).

Example Query extension configuration:

```yaml
extensions:
  jaeger_query:
    storage:
      traces: primary
    ui:
      config_file: /etc/jaeger/config-ui.json
    http:
      endpoint: 0.0.0.0:16686

service:
  extensions: [jaeger_query]
```

This snippet is illustrative. In a real deployment, you must declare the `primary` storage extension, receivers/exporters, and other extensions per your architecture. Mount the UI config file at the exact path inside the container and ensure the user running Jaeger has read permissions.

### JSON or JavaScript?

| Format | When to Use | Notes |
|---|---|---|
| JSON | Menus, link patterns, themes, search limits, and static options | Easy to review, validate, and manage via ConfigMap |
| JavaScript | Custom analytics plugins or tracking plugin initialization logic | Must define a top-level `UIConfig()` function returning an object |

With JavaScript config, if the top-level `UIConfig()` function is missing, the Query service will fail to load the UI config at startup. Only use JavaScript when you genuinely need capabilities JSON cannot express.

## Customizing the Navigation Menu

The `menu` field adds links to the global navigation bar. Additional links are placed on the right side of the navigation bar. You can declare a standalone link or group multiple links in a dropdown.

JSON example:

```json
{
  "menu": [
    {
      "label": "Runbooks",
      "url": "https://runbooks.example.internal/observability",
      "anchorTarget": "_blank"
    },
    {
      "label": "Platform docs",
      "items": [
        {
          "label": "Tracing standards",
          "url": "https://docs.example.internal/tracing",
          "anchorTarget": "_blank"
        },
        {
          "label": "Incident process",
          "url": "https://docs.example.internal/incidents",
          "anchorTarget": "_blank"
        }
      ]
    }
  ]
}
```

Commonly used fields:

| Field | Meaning |
|---|---|
| `label` | Display label in the menu or dropdown |
| `url` | Navigation target; can be an external URL or a relative path inside the UI |
| `anchorTarget` | Link target: `_self`, `_blank`, `_parent`, or `_top` |
| `items` | List of child links inside a dropdown |

If a link points to an internal system, use a hostname and path reachable from the user's environment. Do not use localhost URLs unless the user's browser runs that service locally. For links opening in a new tab, set `_blank`; in embedded mode, you can enable `forbidNewPage` to force links to navigate within the current context.

### Enabling/Disabling Built-in Navigation Items

Several built-in menus can be toggled via the UI config:

```json
{
  "dependencies": {
    "menuEnabled": true,
    "dagMaxNumServices": 200
  },
  "monitor": {
    "menuEnabled": true
  },
  "archiveEnabled": true,
  "themes": {
    "enabled": true
  }
}
```

- `dependencies.menuEnabled`: shows or hides the Dependencies item; enabled by default.
- `dependencies.dagMaxNumServices`: maximum service count threshold before the dependency DAG view is disabled; defaults to 200.
- `monitor.menuEnabled`: shows or hides the Monitor tab; disabled by default.
- `archiveEnabled`: shows the archive trace button; disabled by default and requires the Query service to have archive storage configured.
- `themes.enabled`: shows the light/dark theme toggle button; disabled by default.

Archived traces are only accessible directly by ID and cannot be searched like traces in primary storage. Enabling the archive button without configuring archive storage does not create a new storage location.

Theme preference is stored in the browser's local storage. If no saved preference exists, the UI respects the operating system's `prefers-color-scheme`. Enabling the theme toggle does not change the theme of trace data.

## Creating Links from Span Metadata

`linkPatterns` creates links directly inside metadata sections of the Jaeger UI. This is a useful way to jump from a span to logs, release pages, deployment records, or other investigation systems without manually copying tag values.

A link pattern has the following fields:

| Field | Meaning |
|---|---|
| `type` | Metadata section: `process`, `tags`, `logs`, or `traces` |
| `key` | Name of the attribute/tag/process/log to turn into a link; optional for `type: traces` |
| `url` | Target URL; can be an external URL or relative path in Jaeger UI |
| `text` | Tooltip describing the link |

`url` and `text` support template interpolation using `#{field-name}`. The UI substitutes values from the currently displayed metadata into the template.

### Link from Tag to Log Explorer

Suppose a span has the tag `request.id` or `k8s.pod.name`. You can create a link to the log explorer using the `request.id` tag and append the current trace's Trace ID:

```json
{
  "linkPatterns": [
    {
      "type": "tags",
      "key": "request.id",
      "url": "https://logs.example.internal/search?request_id=#{request.id}&trace_id=#{trace.traceID}",
      "text": "Open logs for this request"
    }
  ]
}
```

`trace.traceID` is a trace field prefixed with `trace.` when used inside `process`, `logs`, or `tags` patterns. The `request.id` tag must actually exist on the span. If instrumentation does not record that tag, the link lacks data to substitute.

### Link from Process Metadata to Release Page

Process metadata can contain version or deployment attributes. For example:

```json
{
  "linkPatterns": [
    {
      "type": "process",
      "key": "service.version",
      "url": "https://releases.example.internal/services/#{service.version}",
      "text": "View service release"
    }
  ]
}
```

In practice, the key must match the process attribute name displayed by the UI. With OpenTelemetry resources, values such as `service.version`, `service.name`, or `deployment.environment.name` may be placed in resource attributes depending on instrumentation and SDK. Inspect actual span/process metadata before writing links.

### Time-Based Link from Trace to Logs

Patterns of type `traces` do not require `key`, because the template draws from trace-level fields:

```json
{
  "linkPatterns": [
    {
      "type": "traces",
      "url": "https://logs.example.internal/explore?from=#{startTime | add -60000000 | epoch_micros_to_date_iso}&to=#{endTime | add 60000000 | epoch_micros_to_date_iso}&trace_id=#{traceID}",
      "text": "Open logs around this trace"
    }
  ]
}
```

This example extends the log window by 60 seconds before and after the trace. `startTime` and `endTime` are measured in microseconds since epoch; the formatting function converts them to ISO date-time strings suitable for the log explorer. Adjust padding based on log ingestion latency and system clock accuracy.

### Trace Template Fields

For `type: traces`, supported fields include:

- `duration`
- `endTime`
- `startTime`
- `traceName`
- `traceID`

These trace fields can also be used in `process`, `logs`, or `tags` patterns by prepending `trace.`, such as `trace.traceID` and `trace.startTime`.

### Formatting Functions

Templates can invoke formatting functions with the syntax `#{field | function}` and chain multiple functions:

| Function | Effect | Example |
|---|---|---|
| `epoch_micros_to_date_iso` | Converts epoch microseconds to ISO date-time | `#{endTime \| epoch_micros_to_date_iso}` |
| `add` | Adds an integer to a numeric value | `#{startTime \| add 60000000}` |
| `pad_start` | Prepends characters to the start of a string up to the requested length | `#{traceID \| pad_start 32 0}` |

Functions can be chained, e.g., `#{startTime | add 60000000 | epoch_micros_to_date_iso}`. Verify units before adding an offset; 60,000,000 microseconds equals 60 seconds, not 60 milliseconds.

Link patterns only generate navigation links. They do not authenticate users against the target system, do not guarantee that a tag was recorded, and do not forward Jaeger permissions to the log platform. The target system must still enforce its own authentication and authorization.

## Customizing Trace Display

Jaeger UI provides options to make trace details easier to read and help operators quickly spot critical metadata.

### Displayed Trace ID Length

`traceIdDisplayLength` controls how many Trace ID characters are displayed in lists or headers. The default is 7. For example:

```json
{
  "traceIdDisplayLength": 16
}
```

This option only changes the displayed portion of the ID. It does not truncate the Trace ID in storage, URLs, or APIs. When you need to copy the full ID, use the copy button or view the full ID as supported by your running UI/version.

### Prioritizing Important Tags

`topTagPrefixes` moves tags with matching prefixes higher up in the span tags list:

```json
{
  "topTagPrefixes": ["http.", "db.", "rpc.", "messaging."]
}
```

For example, tags like `http.response.status_code`, `db.system.name`, or `rpc.method` are prioritized over tags outside the configured prefixes. This option only changes display order; it does not add tags, modify values, or alter span data.

### Critical Path Visualization

`criticalPathEnabled` enables or disables critical path highlighting in the trace view. The default is `true`.

```json
{
  "criticalPathEnabled": true
}
```

The critical path helps identify operations contributing to the trace's total duration. It aids latency analysis, but does not replace inspecting span timing, parent-child relationships, links, and dependencies. If a trace has parallel branches, do not sum all span durations to infer total request time.

### Trace Graph Memory

If the trace graph encounters GraphViz memory errors such as `Cannot enlarge memory arrays`, you can adjust `traceGraph.layoutManagerMemory`. The value should be a power of 2; the default 16 MB is usually sufficient for most traces.

```json
{
  "traceGraph": {
    "layoutManagerMemory": 33554432
  }
}
```

This example sets 32 MiB. Only increase it when there is evidence of layout module memory errors; increasing the value does not reduce span count or simplify the trace. Oversized traces still need to be addressed by improving instrumentation or narrowing the investigation scope.

## Restricting Search Controls

UI config allows administrators to cap selections on the Search form:

```json
{
  "search": {
    "maxLookback": {
      "label": "2 Days",
      "value": "2d"
    },
    "maxLimit": 1500
  }
}
```

- `search.maxLookback`: limits the maximum duration in the Lookback dropdown; options larger than this value are hidden.
- `search.maxLimit`: limits the maximum number of results a user can request from the Search input.

These are UI-level Search restrictions. Do not treat them as a substitute for query limits, rate limits, authentication, or resource controls at the backend/proxy. Clients calling the Query API directly may not be bound by the same UI limits; backend protections must be configured at the appropriate layer.

Choose `maxLookback` based on retention and investigation needs. If storage keeps traces for only 7 days, letting the UI search 90 days yields no data. Conversely, setting it too short can hinder incident investigation. Pick a `maxLimit` sufficient for normal workflows while preventing users from requesting massive responses that strain Query and storage.

## Configuring Monitor, Dependencies, and Archive

### Monitor Tab

The Monitor tab displays Service Performance Monitoring when a metrics backend and SPM pipeline are configured. You can enable the menu and customize the empty state:

```json
{
  "monitor": {
    "menuEnabled": true,
    "docsLink": "https://docs.example.internal/observability/spm",
    "emptyState": {
      "mainTitle": "Service metrics are not ready",
      "subTitle": "No RED data yet",
      "description": "Check the Span Metrics connector and metrics backend.",
      "info": "Contact the Observability team if the configuration is already correct.",
      "alert": {
        "message": "Monitor requires a metrics storage backend",
        "type": "info"
      }
    }
  }
}
```

`docsLink` adds a help link inside Monitor. `emptyState` lets you customize messages when monitoring data is unavailable. It does not create a metrics backend or automatically fix pipelines.

### Dependencies View

`dependencies.menuEnabled` controls the Dependencies menu. `dagMaxNumServices` sets the maximum service count threshold before the DAG view is disabled. If the graph has too many nodes, consider narrowing the query scope or raising the threshold after verifying browser and Query performance.

### Archive Traces

`archiveEnabled: true` displays the archive trace button. The Query service must have archive storage configured. Archived traces can only be opened directly by Trace ID and cannot be found via standard Search. The UI button does not replace archive storage or retention policies.

## Embedded Mode for Dashboards and Portals

Jaeger UI provides an embedded mode to integrate the Search page or Trace page into another application. Add the required query parameter `uiEmbed=v0` to the URL.

Search page:

```text
https://jaeger.example.internal/search?service=checkout-service&uiEmbed=v0
```

Trace page:

```text
https://jaeger.example.internal/trace/4bf92f3577b34da6a3ce929d0e0e4736?uiEmbed=v0
```

Embedded mode removes certain navigation elements so the UI fits in constrained spaces. You can combine the following query parameters:

| Parameter | Effect |
|---|---|
| `uiEmbed=v0` | Enables embedded layout; required |
| `uiSearchHideGraph=1` | Hides the scatter plot above Search results |
| `uiTimelineCollapseTitle=1` | Collapses the trace header by default, hiding summary and minimap initially |
| `uiTimelineHideMinimap=1` | Completely hides the minimap |
| `uiTimelineHideSummary=1` | Hides the trace summary such as service count |

Example embedding trace details with minimal secondary elements:

```text
https://jaeger.example.internal/trace/{trace-id}?uiEmbed=v0&uiTimelineHideMinimap=1&uiTimelineHideSummary=1
```

If UI config sets `forbidNewPage: true`, link targets are adjusted so they do not open new tabs or windows. Embedded mode only changes layout; users still need access permissions to Jaeger and trace storage. Portals must not treat hiding navigation as a security mechanism.

## Customizing Analytics

Jaeger UI supports configurable analytics tracking:

- `tracking.gaID`: enables Google Analytics when a non-null tracking ID is set.
- `tracking.trackErrors`: enables/disables sending error events when a valid analytics tracker exists; defaults to true.
- `tracking.customWebAnalytics`: factory function for a custom analytics plugin, usable only in JavaScript config.

Minimal JavaScript config example:

```javascript
function UIConfig() {
  return {
    themes: {
      enabled: true,
    },
    menu: [
      {
        label: "Runbooks",
        url: "https://runbooks.example.internal/observability",
        anchorTarget: "_blank",
      },
    ],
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
```

This is an API skeleton; you must implement actual analytics calls inside the plugin. Before enabling tracking, determine what data is transmitted externally, privacy policies, consent, retention, and legal requirements. Trace URLs, search queries, or error descriptions may contain sensitive information; never send raw trace payloads or tag values to third-party analytics.

## Disabling Controls in Embedding Scenarios

Several UI controls can be disabled via config:

```json
{
  "disableFileUploadControl": true,
  "disableJsonView": true,
  "forbidNewPage": true
}
```

- `disableFileUploadControl`: hides/disables the trace JSON upload control; defaults to false.
- `disableJsonView`: hides the JSON view option on the trace page; defaults to false.
- `forbidNewPage`: prevents links from opening new tabs/windows; defaults to false.

These options declutter the UI or restrict certain actions inside embedded layouts. They do not replace authentication, authorization, CORS policies, network policies, or backend data controls.

## Combined UI Config Example

The example below combines menus, link patterns, Search limits, and trace display options in one JSON file:

```json
{
  "themes": {
    "enabled": true
  },
  "dependencies": {
    "menuEnabled": true,
    "dagMaxNumServices": 200
  },
  "monitor": {
    "menuEnabled": true,
    "docsLink": "https://docs.example.internal/observability/spm"
  },
  "archiveEnabled": false,
  "menu": [
    {
      "label": "Observability",
      "items": [
        {
          "label": "Runbooks",
          "url": "https://runbooks.example.internal/tracing",
          "anchorTarget": "_blank"
        },
        {
          "label": "Service catalog",
          "url": "https://catalog.example.internal/services",
          "anchorTarget": "_blank"
        }
      ]
    }
  ],
  "search": {
    "maxLookback": {
      "label": "7 Days",
      "value": "7d"
    },
    "maxLimit": 500
  },
  "linkPatterns": [
    {
      "type": "tags",
      "key": "request.id",
      "url": "https://logs.example.internal/search?request_id=#{request.id}&trace_id=#{trace.traceID}",
      "text": "Open related logs"
    },
    {
      "type": "traces",
      "url": "https://logs.example.internal/explore?from=#{startTime | add -60000000 | epoch_micros_to_date_iso}&to=#{endTime | add 60000000 | epoch_micros_to_date_iso}",
      "text": "Open logs around this trace"
    }
  ],
  "traceIdDisplayLength": 16,
  "criticalPathEnabled": true,
  "topTagPrefixes": ["http.", "db.", "rpc."],
  "disableFileUploadControl": true,
  "disableJsonView": false,
  "forbidNewPage": false
}
```

Before deploying, replace all example domains with actual endpoints, confirm the `request.id` tag exists in spans, and tune `maxLookback`/`maxLimit` to match retention and capacity. If enabling archive, configure separate archive storage. If enabling Monitor, ensure the metrics backend is operational.

## Deploying with Containers or Kubernetes

### Container

Mount the JSON file into the container and reference it from the Query extension:

```bash
docker run --rm \
  -p 16686:16686 \
  -v ./config-ui.json:/etc/jaeger/config-ui.json:ro \
  -v ./jaeger.yaml:/etc/jaeger/jaeger.yaml:ro \
  cr.jaegertracing.io/jaegertracing/jaeger:2.23.0 \
  --config /etc/jaeger/jaeger.yaml
```

This example requires a complete `jaeger.yaml` with appropriate storage and pipelines. Use a read-only mount so the UI config cannot be modified by the Jaeger process.

### Kubernetes ConfigMap

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: jaeger-ui-config
  namespace: observability
data:
  config-ui.json: |
    {
      "themes": { "enabled": true },
      "menu": [
        {
          "label": "Runbooks",
          "url": "https://runbooks.example.internal/tracing",
          "anchorTarget": "_blank"
        }
      ],
      "traceIdDisplayLength": 16,
      "topTagPrefixes": ["http.", "db."]
    }
```

Mount the ConfigMap at the path declared in `jaeger_query.ui.config_file`. When updating the ConfigMap, check whether the Query service reloads the config automatically or requires a restart/rollout; do not assume every version hot-reloads automatically. Use controlled rollouts and verify the new UI once pods are ready.

If a JavaScript config file contains custom analytics logic, manage it as application code: review, version, and test before rollout. Do not embed secrets into UI config because its contents are delivered to the browser.

## Testing Customizations

Before releasing config to all users:

1. Start Jaeger Query with the config file in a staging environment.
2. Check startup logs to confirm the UI config loaded.
3. Verify menu links and dropdowns render properly.
4. Open a trace with matching tag/process metadata to test `linkPatterns`.
5. Verify URL templates substitute values accurately and timestamps convert with the right units.
6. Test Search with lookback and limit values above the configured thresholds to confirm the UI restricts inputs.
7. Verify theme toggle, Monitor, Dependencies, and Archive match the configuration.
8. Open embedded Search/Trace URLs inside a portal and inspect the layout.
9. Confirm external links do not leak sensitive data in query strings.
10. Perform the rollout and re-verify after restart/pod replacement.

Certain options affect the UI only. For example, `traceIdDisplayLength` does not alter IDs in the API; `topTagPrefixes` does not modify spans; `search.maxLimit` does not replace backend query limits; `disableJsonView` does not protect data from users who already have permission to call the API directly.

## Troubleshooting

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Query service fails to start | JavaScript config missing `UIConfig()` or invalid JSON syntax | Check startup logs and validate the file |
| UI lacks custom menus | Wrong `config_file` path, mount error, or Query failed to load config | Check container filesystem and extension config |
| Link pattern does not appear | `type`/`key` does not match displayed metadata | Open span details and confirm actual attribute key |
| Link opens wrong URL | Wrong template field or formatting function using wrong unit | Check fields, Trace ID, and microsecond timestamps |
| Link to logs finds no records | Logs lack matching request ID or time window is too narrow | Check propagation, log labels, and time offsets |
| Short Trace ID causes confusion | `traceIdDisplayLength` only truncates display | Retrieve full Trace ID from trace detail/API |
| Important tags do not appear first | Prefix does not match tag names or config not loaded | Compare `topTagPrefixes` with tag keys |
| Critical path does not show | `criticalPathEnabled` is off or trace lacks required timing/context | Check UI config and trace spans |
| Monitor tab missing | `monitor.menuEnabled` is false or stale UI config | Check config and Query rollout |
| Monitor tab visible but empty | Metrics backend/SPM pipeline not working | Check Span Metrics connector and metrics storage |
| Archive button does not work | Archive storage not configured in Query | Check Query archive storage backend |
| Search inputs not limited as expected | UI config not loaded or client cache | Check config path, restart/rollout, and hard refresh |
| Embedded page still has new navigation buttons | Missing `uiEmbed=v0` or `forbidNewPage` not enabled | Check URL and UI controls config |
| Graph view memory error | GraphViz memory limit too low for large trace/graph | Check error and consider `traceGraph.layoutManagerMemory` |

Isolation workflow:

1. Confirm the Query extension is reading the right `ui.config_file`.
2. Check JSON/JavaScript syntax and file read permissions.
3. Inspect Query service logs after startup or rollout.
4. Confirm actual span metadata before editing link patterns.
5. Verify URL templates, field prefixes, and formatting functions.
6. Check separate dependent backends such as metrics or archive storage.
7. Check embedded mode query parameters and proxy base path.
8. Test on a trace with known data before broadening rollout.

## Guided Exercises

### Exercise 1: Add a Runbook Menu

1. Create a JSON file with a Runbooks link and a Platform Docs dropdown.
2. Load the file via `extensions.jaeger_query.ui.config_file`.
3. Start Jaeger in a test environment.
4. Confirm the menu appears in global navigation and links open the right targets.
5. Test `_blank` and `_self` `anchorTarget` values.

### Exercise 2: Link Spans to Log Explorer

1. Instrument a service to record the `request.id` tag.
2. Create a `type: tags` link pattern for that key.
3. Open a trace and select a span carrying the tag.
4. Click the link and confirm the request ID and Trace ID are substituted into the URL.
5. Test a trace without the tag to understand behavior when metadata is missing.

### Exercise 3: Tune Trace Details

1. Set `traceIdDisplayLength` to 16.
2. Set `topTagPrefixes` for `http.` and `db.`.
3. Enable critical path.
4. Open a trace containing HTTP and database spans.
5. Confirm tag ordering and highlighting change while span data remains unchanged.

### Exercise 4: Embed a Trace into a Portal

1. Build the URL `/trace/{trace-id}?uiEmbed=v0`.
2. Test `uiTimelineHideMinimap=1` and `uiTimelineHideSummary=1`.
3. Build a Search URL with `uiEmbed=v0&uiSearchHideGraph=1`.
4. Embed the URLs into a dashboard/portal in a test environment.
5. Enable `forbidNewPage` if the portal requires preventing new tabs from opening.
6. Confirm authentication and access permissions remain enforced.

**Expected outcome:** users can jump from traces to runbooks/logs faster, spot key tags immediately, and open traces in a portal with an appropriate layout.

## Pre-Deployment Checklist

- [ ] UI config is referenced from the exact `extensions.jaeger_query.ui.config_file` path.
- [ ] JSON or JavaScript config is valid; JavaScript defines `UIConfig()`.
- [ ] Menu links use URLs reachable by users' browsers.
- [ ] Dropdowns have at least one item and clear labels.
- [ ] Link patterns use matching `type` and metadata `key`.
- [ ] Template fields and `trace.` prefixes have been tested on real traces.
- [ ] Timestamp templates are processed in microseconds.
- [ ] External links do not expose tokens or sensitive data.
- [ ] `traceIdDisplayLength` is not confused with the full ID in storage/APIs.
- [ ] `topTagPrefixes` matches the instrumented semantic attributes.
- [ ] Search `maxLookback`/`maxLimit` align with retention and capacity.
- [ ] Monitor/Dependencies/Archive are enabled only when corresponding backends are ready.
- [ ] Embedded URLs include `uiEmbed=v0` and proper query parameters.
- [ ] Hidden UI controls are not treated as a security mechanism.
- [ ] ConfigMap/file mount has read permissions and rollout is controlled.
- [ ] Menus, links, Search, and trace view have been tested after restart.

## Key Takeaways

Jaeger v2 customizes its interface via `extensions.jaeger_query.ui.config_file`. Use `menu` to add navigation, `linkPatterns` to turn process/tags/logs/trace metadata into dynamic links, and fields like `traceIdDisplayLength`, `topTagPrefixes`, and `criticalPathEnabled` to adjust the trace view. `search.maxLookback` and `search.maxLimit` restrict choices in the Search UI. Embedded mode uses `uiEmbed=v0` along with query parameters to hide unnecessary elements. These changes affect the UI only; authentication, access permissions, storage, sampling, and retention must still be configured separately.

## References

- [Jaeger v2 Frontend/UI Configuration](https://www.jaegertracing.io/docs/2.23/deployment/frontend-ui/) — JSON/JavaScript UI config, menus, linkPatterns, themes, search limits, trace display, and embedded mode.
- [Jaeger v2 Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/) — configuring the `jaeger_query` extension and `ui.config_file`.
- [Jaeger v2 Features](https://www.jaegertracing.io/docs/2.23/features/) — trace view, service graphs, and embedded UI.
- [OpenTelemetry Trace Data Model](https://opentelemetry.io/docs/specs/otel/trace/data-model/) — span attributes, events, resource metadata, and trace identifiers.
