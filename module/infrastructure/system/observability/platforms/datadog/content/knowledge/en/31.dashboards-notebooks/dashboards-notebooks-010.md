# Managing Dashboard JSON, Versioning, and Reuse

When a Datadog dashboard becomes an on-call tool, changing one filter, formula, or unit can change how operators read data. Managing dashboards via JSON and versions lets teams see which configuration changed, why it changed, and how to restore it when needed.

This lesson belongs to the **Dashboards and Notebooks** chapter and walks through bringing dashboard definitions into a reviewable, reusable workflow. It covers JSON, version history, cloning, template variables, Powerpacks, and options for Terraform/API management. Metrics, resource names, directory trees, and lab configs are fabricated; this article does not create project files, run Terraform, call APIs, or edit live dashboards.

## 1. Dashboard Definitions Differ from Displayed Dashboard Data

JSON describes how data is structured and queried: titles, widgets, filters, formulas, layout, variables, and schema-supported options. An exported configuration is not a copy of all telemetry ever plotted on its graphs.

| Artifact to store or manage | Purpose | What does not come along automatically |
|---|---|---|
| Dashboard JSON definition | Reproduce supported configuration | Historical metrics/logs/traces queried |
| Running dashboard ID and URL | Identify deployed resource | Contents of every referenced dependency |
| Git commit of config | Version definitions in a repository | Proof that version was applied successfully |
| Lab verification results | Record observed behavior | Guarantee other orgs share identical data/permissions |
| Point-in-time image/PDF | Preserve visual view or exported report | Interactive querying and full underlying data |

For instance, a widget referencing a monitor ID does not automatically create that monitor when you copy the JSON. Manage monitors and their links as separate dependencies. The same applies to Powerpacks, SLO resources, or external app links.

Separate three versions often conflated under one name:

- **Template design** version maintained by the team.
- **Deployed definition** version for a specific org/environment.
- **Application or data** version observed by the dashboard.

An application's `version` tag is not automatically the dashboard's version. A Git commit alone does not tell you metrics are running that same application version.

## 2. Three States to Compare When Changing Configurations

A straightforward workflow distinguishes:

```mermaid
flowchart LR
    A[Recorded baseline] --> B[Proposed change]
    B --> C[Review diff and check dependencies]
    C --> D[Test on lab or candidate dashboard]
    D --> E[Apply within assigned scope]
    E --> F[Read back config and verify data]
    F --> G[Record running version]
    G --> A
```

A baseline is the reference state used for comparison, not guaranteed perfection in all cases. Proposed changes must state their purpose; running states must be read back rather than inferred from a save succeeding without error.

For example, an on-call engineer edits a query directly in the UI to isolate an incident while the repository still holds the old query. If the next deploy pushes the full old config, the shift adjustment is overwritten. That is a configuration drift case requiring intentional handling.

Designate a primary source of truth for the resource and a process for absorbing emergency edits. You can test in the UI and keep stable configs in a repository, as long as the team knows when UI changes must be folded back into the source.

## 3. Copy, Export, Import, and Clone Have Different Effects

Datadog provides Copy dashboard JSON, Export dashboard JSON, and Import dashboard JSON. Importing overwrites the entire target dashboard; cloning creates a new dashboard. See [Configure — Copy, import, or export dashboard JSON](https://docs.datadoghq.com/dashboards/configure/#copy-import-or-export-dashboard-json).

| Action | Use when | What to check first |
|---|---|---|
| Copy JSON | Grabbing definition to clipboard to inspect/transfer | Does clipboard hold the exact dashboard intended? |
| Export JSON | Saving a config file for tracking or comparison | Which org, ID, and timestamp did the export come from? |
| Import JSON | Replacing target dashboard with prepared definition | Is the target meant to be overwritten completely? |
| Clone dashboard | Starting an independent copy from an existing config | Do any dependencies/filters still point to the old source? |
| Copy widget | Reusing one chart/query | Do variables, units, and scope fit the destination? |

Before overwriting anything in a lab, preserve a baseline and verify the target resource ID. Dashboard titles can look similar or be renamed; use unambiguous references to avoid hitting the wrong object.

After exporting, read the definition before committing. Titles, notes, queries, URLs, or tags may hold internal details unsuitable for broad repositories. Never embed credentials inside JSON to make queries "easier to run."

This article describes saving a definition inside a lab project; no live account exports or clipboards were accessed while writing.

## 4. Read JSON Structure at the Right Level

Datadog lets you edit widget JSON; the editor schema corresponds to the Dashboard API schema. See [Graphing with JSON](https://docs.datadoghq.com/dashboards/guide/graphing_json/).

Distinguish the levels:

```text
Dashboard
  title / description / layout_type
  template_variables
  widgets[]
    definition
      type / title
      requests[]
        queries[]
        formulas[]
        response_format / display_type when widget supports it
      axis or formatting options by widget type
    layout if required by that layout mode
```

This outline shows common structure for learning to read JSON, not a full schema for every widget. Query value, table, heatmap, and group widgets have distinct fields; do not copy timeseries axis options into every definition.

In the Dashboard API, `title`, `layout_type`, and `widgets` are core create-request fields. With ordered layouts, `reflow_type` governs reflow behavior; check [Create a new dashboard](https://docs.datadoghq.com/api/latest/dashboards/create-a-new-dashboard/) before assembling payloads.

A widget `definition` object is not a create-dashboard request. Conversely, pasting a full dashboard object into an editor expecting only a widget definition breaks structural hierarchy even when JSON syntax is valid.

Also distinguish API responses from accepted request payloads. Responses may include IDs, authors, URLs, and modified timestamps. Select fields matching the target operation's schema instead of blindly forwarding every field returned by a read.

## 5. A Minimal Lab Definition with Env and Service Variables

The example below uses a fabricated COUNT metric `lab.checkout.requests`, representing requests per submission interval with `env` and `service` tags. The query displays requests/sec via `as_rate()`. Data and tags must exist in the lab for the graph to return results.

```json
{
  "title": "Checkout lab — traffic",
  "description": "JSON learning sample; cross-check data and permissions where applied.",
  "layout_type": "ordered",
  "reflow_type": "auto",
  "template_variables": [
    {
      "name": "env",
      "prefix": "env",
      "default": "lab"
    },
    {
      "name": "service",
      "prefix": "service",
      "default": "checkout"
    }
  ],
  "widgets": [
    {
      "definition": {
        "type": "timeseries",
        "title": "Requests/sec — by env and service filters",
        "requests": [
          {
            "queries": [
              {
                "data_source": "metrics",
                "name": "requests",
                "query": "sum:lab.checkout.requests{$env,$service}.as_rate()"
              }
            ],
            "formulas": [
              {
                "formula": "requests"
              }
            ],
            "response_format": "timeseries",
            "display_type": "line"
          }
        ],
        "yaxis": {
          "scale": "linear",
          "min": "auto",
          "max": "auto",
          "include_zero": true
        }
      }
    }
  ]
}
```

This is a reference configuration for reading schema and variable/query relationships. It has not been sent to an API or imported into an org. The example chooses ordered/auto and omits per-widget layouts per that layout mode.

Key details to read from this sample:

- `env` and `service` are filter variables, not arbitrary JSON placeholders.
- `requests` inside `queries` is the name referenced by the formula.
- The title states requests/sec, matching the rate query on the assumed count data.
- No monitor IDs, credentials, or external dependencies need creating for this sample.
- Having one widget keeps focus on structure; it is not a complete operations dashboard yet.

If replacing `as_rate()` with a total count calculation, revisit the widget's meaning and title. Reusing JSON does not excuse checking units and aggregations.

## 6. Template Variables Provide View-Time Flexibility

Template variables dynamically filter or group widgets; only widgets referencing a variable change scope when it changes. Saved views store variable selections for quick reopening. See [Template Variables](https://docs.datadoghq.com/dashboards/template_variables/).

One parameterized dashboard can serve multiple services if data schemas, metrics, and operational questions match. Viewers switch variables instead of maintaining dozens of copies differing only by `service`.

Yet a `service` variable does not magically make every metric support a `service` tag. A CPU widget may require scoping by host or infrastructure group; a log widget uses different syntax. Audit variable bindings per source rather than running global string replacement across JSON.

Distinguish two mechanisms:

| Mechanism | When it takes effect | Example |
|---|---|---|
| Datadog template variable | At view time when user selects on dashboard | Switching env from lab to permitted staging |
| JSON generator parameter | At build time before deployment | Injecting target org's monitor ID mapping |

Team-chosen tokens like `{{ENV}}` or `__MONITOR_ID__` are not substituted automatically by Datadog. If using generation-time placeholders, run an explicit render step and verify no unresolved placeholders remain in the final payload.

Variables select scope for reading data. Resource permissions, data permissions, and shared views still need their own controls; never treat a variable's default value as proof viewers are restricted.

## 7. Keep JSON in Git to Read Meaningful Changes

Definitions stored in Git can carry purpose statements, diffs, and reviewers. Pick a simple convention so others find the right resource and know which version is live.

Suggested structure for a dedicated lab project (not files created during authoring of this lesson):

```text
observability/
  dashboards/
    checkout-traffic.json
  environments/
    lab-mapping.json
  notes/
    dashboard-deployment-record.md
```

Folder names and file splits are team conventions. Datadog does not automatically recognize an `environments` folder or load `lab-mapping.json` just because they exist.

Each change should state the problem and expected outcome:

```text
Purpose:
  Keep checkout requests/sec while splitting by region to investigate load skew.

Change:
  Add region grouping to the traffic query and update title/legend.

Scope:
  Only the lab dashboard mapped in this deployment.

Evidence:
  Record verified checks and unexecuted parts separately.
```

Never write just "update dashboard." Reviewers reading a diff need to know whether the new query keeps the same dataset and unit, increases series count, and changes how operators read the graph.

For template release markers, teams can use Git tags or labels like `dashboard-template-v2`. This is a project governance label, not a schema field Datadog natively tracks. If embedding a version string in the description, use a consistent convention and never treat that string as proof deployment succeeded.

## 8. Normalize JSON to Reduce Noise While Preserving Meaning

Consistent formatting improves diff readability: indentation, newlines, and object key ordering per convention. However, there is no safe "sort everything" rule across an entire definition.

| Component | How to handle |
|---|---|
| Whitespace/indentation | Safe to standardize for readability |
| Object key ordering | Can standardize when tools preserve values |
| Widget order in array | Can affect visual order/layout; do not auto-sort |
| Query names and formula references | Must stay synchronized when renaming |
| Layouts, IDs, and dependency refs | Review by schema and intent; never bulk-strip |
| Response-only fields | Check target payload schema before keeping or dropping |

A widget ID, a monitor ID, and a dashboard ID play different roles. A rule stripping every field named `id` can break required references or produce noisy diffs. Conversely, forwarding every response field when creating a new resource is sloppy management either way.

Never sort the `widgets` array alphabetically just to shorten diffs. In ordered layouts, on-call engineers would see panels jump to unfamiliar positions. Nor rename/reorder underlying queries while forgetting referencing formulas.

When import/API/provider tools normalize fields, inspect the output and diff meaningful parts. Whitespace differences rarely indicate operational drift; a single-line change in filters, formulas, grouping, timeframe, units, or markers can alter operations.

## 9. Read Diffs Through Operational Questions

A small diff can cause a major scope shift:

```diff
- "query": "sum:lab.checkout.requests{env:lab,service:checkout}.as_rate()"
+ "query": "sum:lab.checkout.requests{env:lab}.as_rate()"
```

This edit drops the service filter in the example. If multiple services emit that metric, results no longer isolate checkout. The old title becomes misleading.

Unit diffs also demand numeric checking:

```diff
- "formula": "duration_ns"
+ "formula": "duration_ns / 1000000"
```

If `duration_ns` actually returns nanoseconds and the goal is converting to milliseconds, matching unit settings, markers, and conditional thresholds must be updated together. Keeping old numeric thresholds against new scaled numbers changes what colors and markers mean.

For every diff, reviewers can ask:

- Did the dataset narrow or widen?
- Did aggregation or grouping change meaning or inflate series count?
- Do formula references stay valid, and are missing/zero denominators handled?
- Do units, axes, thresholds, and titles still match?
- Did any dependency IDs, URLs, or sources change?
- Does a new widget/source expose new data to viewers?

This guides the dashboard governance workflow learners design. It does not assert that a dedicated Content QA pass or live dashboard run was performed for this lesson.

## 10. Version History in Datadog Complements Repository History

Version History automatically records dashboard edits, allowing preview, restore, or cloning a prior version. Current docs state 30 days by default, extending to 90 days with Audit Trail; see conditions at [Version History for Dashboards](https://docs.datadoghq.com/dashboards/guide/version_history/).

Previewing does not affect what others see. Restoring updates the live dashboard and appends a history entry; cloning a version creates a new dashboard. These three actions have distinct scopes.

Use both histories to answer different questions:

| Question | Helpful evidence source |
|---|---|
| Who edited the dashboard in Datadog and when? | Version History and available change audit data |
| What problem was the change meant to solve? | Change rationale in repository/team workflow |
| Which configuration is governed as source of truth? | Repository or designated team mechanism |
| Which build was applied to which dashboard ID? | Deployment records and readback |
| Need to revert an emergency UI edit? | Preview/restore within available history window |

Do not treat finite-retention Version History as the sole archive for long-lived definitions. Conversely, a clean Git commit log does not prove every hotfix made in the UI was captured back into Git.

When inspecting an older version without disturbing an active on-call dashboard, cloning that version is an option under documented mechanics. Cloned copies still need valid data, dependencies, and permissions to function.

## 11. Pick One Primary Source of Truth to Prevent Overwrites

Three common models:

| Approach | Fits when | What must be managed |
|---|---|---|
| UI as primary editor, periodic/milestone exports | Small teams or exploratory dashboards | Record export dates, history, and restore owners |
| JSON/API as primary deployment path | Tooling builds/validates payloads | Target IDs, schemas, readback, avoiding stale pushes |
| Terraform as primary manager | Dashboards live within stateful infra lifecycle | Resource ownership, ID mappings, plans, out-of-band UI edits |

None of these approaches makes queries right on their own. Pick based on how the team maintains resources and tests changes, not just how fast a tool generates dashboards.

Example team-defined operational rules:

```text
Lab copies are edited in UI when exploring new questions.
Stable definitions are committed to the chosen source of truth.
Every apply must identify the target dashboard ID.
Emergency UI edits must be logged and reconciled before the next apply.
```

If both UI edits and automation write to the same resource uncoordinated, later writes overwrite earlier changes. Before updating/importing, read back current live state and reconcile diffs instead of relying on days-old baselines.

Never assume update mechanisms include optimistic locking or safe merges unless explicitly documented by the tool/endpoint used. Coordination and diff reviews are essential to avoid overwrites.

## 12. Terraform: Manage Definitions and State as Linked Pieces

The Datadog provider offers `datadog_dashboard_json`, accepting a JSON string definition and supporting importing existing resources by ID. See [datadog_dashboard_json](https://registry.terraform.io/providers/DataDog/datadog/latest/docs/resources/dashboard_json).

Reference HCL example for a lab project with an appropriately configured provider:

```hcl
resource "datadog_dashboard_json" "checkout_lab" {
  dashboard = file("${path.module}/checkout-traffic.json")
}
```

This example was not executed and creates no real HCL/JSON files during authoring. `checkout-traffic.json` is a hypothetical source file in the deployment project; it must hold a valid definition and be managed in that project.

For existing resources, the provider docs show import syntax like:

```text
terraform import datadog_dashboard_json.checkout_lab DASHBOARD_ID
```

`DASHBOARD_ID` is a placeholder to replace where executed, not a usable ID. Importing pulls the resource into state; it does not automatically reconcile differences between written code and live config. Read plans and adjust deliberately before subsequent applies.

Manage together:

- JSON file as desired definition per project convention.
- State binding the Terraform resource address to the deployed resource.
- Provider and project lock/version governing schema handling.
- Plan output and readback confirming real impact and state.

Each resource needs a clear managing owner. Never manage the same dashboard across multiple independent state files expecting them to coordinate automatically. Likewise, a committed JSON file does not replace state or ID mappings.

Stick to the project's pinned provider version and upgrade intentionally; do not treat `latest` in documentation links as a mandate to upgrade tooling immediately. If a project uses declarative dashboard resources instead, compare schemas and migration paths before switching to the JSON resource.

## 13. API: Distinguish Create, Update, and Readback

The Dashboards API provides separate operations for managing dashboards and shared dashboards; see [Dashboards API](https://docs.datadoghq.com/api/latest/dashboards/). Any tool generating definitions must establish operation intent before sending payloads.

| Intent | What must be known |
|---|---|
| Create a new dashboard | Valid create-schema payload and where to store returned ID |
| Update an existing dashboard | Target ID, latest live state, and exact content changes |
| Read/export for comparison | Exact org/site, identity, and resource |
| Manage shared views | Separate sharing config and lifecycle; not implied by dashboard creation |

Running "create" every time spawns duplicate copies if tooling fails to track ID mappings. Updating a hardcoded ID can overwrite the wrong resource if mappings drift. Never use title as a unique key when multiple dashboards can share names.

Team-designed automation workflows should log:

```text
Definition source:
Source version:
Target org/site:
Logical address in tooling:
Actual Dashboard ID:
Intended action: create or update
Pre-operation version/readback:
API outcome and post-operation readback:
```

Store credentials in project-approved secret mechanisms; never put tokens in dashboard JSON, URL notes, or deployment logs. This lesson provides no HTTP commands carrying credentials and calls no live endpoints.

A 2xx API response confirms the API accepted the payload; it does not prove queries return accurate data or every widget is readable by target users. Verify rendered config and data scope afterward.

Nor use the legacy `is_read_only` field for new permission designs: the create schema marks it deprecated in favor of restriction mechanisms. Check [Create a new dashboard](https://docs.datadoghq.com/api/latest/dashboards/create-a-new-dashboard/) when managing permissions via tooling. Permissions and sharing settings must be governed explicitly instead of inferred from titles or file paths.

## 14. Clone, Copy Widget, Templates, and Powerpacks Serve Different Reuse Levels

Cloning creates an independent copy with no update link to the origin. Datadog covers cloning and widget copying in [Getting Started with Dashboards](https://docs.datadoghq.com/getting_started/dashboards/).

Powerpacks are packaged widget groups for reuse. Edits to custom Powerpacks sync to active instances; see [Powerpack Widget](https://docs.datadoghq.com/dashboards/widgets/powerpack/).

| Need | Option to consider | Lifecycle to manage |
|---|---|---|
| Explore a new angle from an existing dashboard | Independent clone | New copy evolves on its own; does not inherit source fixes |
| Grab one graph for another investigation | Copy widget | Destination scope, variables, and dependencies |
| One dashboard serving many similar services | Template variables | Shared query/metric/tag contract |
| Many dashboards sharing a standard block updated centrally | Powerpack | Sync blast radius and shared-block ownership |
| Deploy multiple variants with environment differences | Source template plus mapping/rendering | Template version, dependencies, and instance inventory |

You do not need a single mechanism for everything. One dashboard can use a standard Powerpack for infrastructure metrics alongside custom widgets for checkout business flows.

If maintaining multiple clones, plan how critical bug fixes reach active copies. They do not receive updates just because their names share a template prefix.

If choosing Powerpacks, every edit to a shared block requires reviewing consuming dashboards and their configured filters. Central sync cuts duplication while widening the blast radius of each edit.

For any shared block, document inputs, purpose, and reading guide: required metrics, queryable tags, units, and marker meanings. [Powerpack best practices](https://docs.datadoghq.com/dashboards/guide/powerpacks-best-practices/) describes making shared blocks self-explanatory with proper filter setup.

## 15. Reusing Across Environments Requires a Dependency Inventory

Valid JSON can produce blank charts or wrong numbers when moved to another org. Maintain an inventory of what the destination must provide.

| Component | Example checks when promoting from lab to target |
|---|---|
| Metric names and types | Do COUNT metrics share identical meaning, units, and tags? |
| Logs/APM sources | Do indexes/sources and query fields exist and allow reads? |
| Template variables | Do prefixes, defaults, and consuming queries fit? |
| Monitor/SLO/app IDs | Are mappings pointed to matching target resources? |
| Powerpack references | Is the shared block available there with the expected content? |
| Custom links, notes, iframes, images | Are internal URLs, hostnames, or text adjusted? |
| Units, axes, and markers | Do they still match destination data? |
| Permissions and sharing | Who views/edits, and are separate shares governed? |

Never blindly find-and-replace every `lab` string with `prod` and call migration done. That string might sit inside titles, URLs, prose, or metric names that should not change. Structured mappings clarify which fields vary and why.

Example fabricated mapping plan:

```text
Template: checkout-overview-v2

Target A:
  env tag: lab
  service tag: checkout
  "availability" monitor logic: mapping supplied by Target A

Target B:
  env tag: staging
  service tag: checkout-api
  "availability" monitor logic: different mapping supplied by Target B
```

This states configuration intent, not a schema file Datadog reads natively. If a renderer consumes this plan, inspect the final output for leftover placeholders, stray source IDs, and accurate destination filters.

A portable definition also depends on a stable metric contract. Reusing identical query syntax does not ensure two systems emit data the same way—especially for counts/rates, duration units, and pre-aggregated percentiles.

## 16. Configuration Verification Should Use Multiple Layers of Evidence

For real dashboard deployments, distinguish these levels:

1. **Valid JSON syntax:** parses cleanly with no stray wrapper objects.
2. **Valid operation schema:** right dashboard/widget level, supported fields and types.
3. **Valid dependencies:** metrics, tags, and resource references exist at target.
4. **Right question:** filters, aggregations, formulas, units, axes, markers, and titles align.
5. **Right viewing behavior:** target users see intended data and variables actually scope relevant widgets.
6. **Sound deployment control:** target ID and applied/readback version are recorded.

Never let one layer substitute for all others. Passing JSON parsing does not prove queries return data; having lines on a graph does not prove it reads the right service; looking fine in an owner account does not prove all viewers share permissions.

Scale verification to the change. Adding region grouping calls for checking preserved filters, expected groups appearing, and unchanged units. You do not need a massive test suite to fix a typo in a note, yet altering a ratio formula demands known-denominator verification.

Use fabricated data or authorized lab sources when validating templates. Never emit synthetic telemetry into production just to put a line on a demo widget.

These verification layers guide learners practicing dashboard governance. Authoring this article saves Markdown and status per workflow; it did not deploy dashboards or run formal Content QA.

## 17. Drift and Rollback Must Address Both Source and Running Resources

Drift is an unintended divergence between the managed source definition and the running state. It can come from emergency UI edits, deploying from stale commits, or multiple tools managing one ID.

When spotting a difference:

1. Identify the resource, managing source, and versions compared.
2. Inspect diffs, authors, and timestamps where audit evidence exists.
3. Decide whether to accept the live edit into the source or restore the resource to the source.
4. Apply through the designated management path and read back results.
5. Document why so the next deploy does not repeat the clash.

Rollbacks also need clear scope: reverting a query, unit, whole content, or a changed dependency. Restoring an entire dashboard can wipe out newer unrelated improvements.

Rolling back via UI Version History while leaving the buggy change in Git lets the next deploy reintroduce the bug. Rolling back in Git without applying to the live ID leaves on-call teams looking at the broken version.

For shared Powerpacks, determine whether the change lives in the dashboard definition or the synced block. Restoring a dashboard definition must not be assumed to restore every referenced external resource.

Old definitions can also point to renamed metrics or deleted IDs. Restoring configuration does not recover expired telemetry, deleted dependency resources, or separately altered permissions.

Remember copies and shares too: fixing a query does not retract screenshots or reports already sent from prior outputs. If an edit impacts shared views, manage that distribution channel within the same change scope.

## 18. Scenario: Promoting a Traffic Edit from UI into a Shared Template

Suppose the checkout team runs a lab dashboard from template v1. During a load-skew investigation, an on-call engineer adds region grouping in the UI. Afterward, the team wants to keep that view for multiple services sharing the metric contract.

**Establish current state.** Record the dashboard ID and export/read the latest live definition via permitted tooling. Diff against template v1 to inspect changes in grouping, titles, legends, and any incidental edits. Never pull an old export file merely because its filename matches the dashboard.

**Decide what gets shared.** If services need identical query patterns and central updates, consider a Powerpack. If each service customizes heavily, a source template with mappings or independent clones may fit better.

**Bring the change into source.** Write the diff and rationale: preserve count/rate semantics, add region, retain service filter, and update labels. Document required metrics/tags for adopters.

**Test on a representative lab target.** Verify service/env variables, region groups, and requests/sec units. If a service lacks region tags, record the contract gap; never interpret blank widgets as zero traffic.

**Record deployment and recovery.** Link template version to target IDs in deployment logs. Keep the baseline needed to revert the query while keeping the source of truth aligned for future applies.

The desired outcome is a meaningful, lifecycle-tracked change. Spawning dozens of look-alike dashboards does not prove a template is maintainable.

## 19. Hands-On Exercise with a Lab JSON Template

This exercise targets assigned environments and resources. Commands and configs here were not executed during lesson authoring.

**Step 1 — Pick question and data.** Use the traffic query from Section 5 or a lab metric with a clear contract. Record unit, type, tags, and viewer scope.

**Step 2 — Prepare the definition.** Match dashboard and widget levels cleanly. Pick matching layout settings, keep query names and formula refs aligned, and document each variable.

**Step 3 — Establish baseline/version.** In your own lab project, choose storage and versioning conventions. Specify which source file is primary and whether target IDs exist or will be created.

**Step 4 — Make one purposeful change.** For example, add region grouping. Inspect the diff alongside titles/units; note expected shifts in dataset and group count.

**Step 5 — Choose a reuse mechanism.** Explain why you picked parameterized dashboards, clones, rendered templates, or Powerpacks. State whether source updates propagate automatically to consumers.

**Step 6 — Execute permitted steps.** If limited to reading/design, stop there. If authorized to deploy to a lab, verify target ID, baseline, dependencies, and tooling before creating/updating. Never import full JSON onto an active operational dashboard just to test syntax.

**Step 7 — Record evidence and limits.** Distinguish prepared JSON, verified schemas, applied operations, and verified live data. Never report "deployed" when you only wrote a local file.

**Step 8 — Plan recovery.** State the target version to revert to, execution path, and how to re-sync the source of truth. Do not execute a real rollback if the lab asks for design only.

A sufficiently concrete outcome looks like: "Prepared JSON template v2 adding region grouping; not yet imported or applied via API. Contract requires env/service/region and interval COUNT metric. Clones are independent copies; Powerpack option is proposed only for shared blocks."

## 20. Handoff Template for Definitions and Versioning

```text
Dashboard purpose / operator audience:
Owner:
Primary source of truth: UI, JSON/API, or Terraform

Template version / source commit:
Source definition and formatting conventions:
Metric/data-source contract:
Template variables and where used:
Per-environment dependency mappings:
Shared Powerpacks or resources:

Target org/site and environment:
Dashboard ID / resource address in tooling:
Pre-change version/baseline:
Diff and rationale:

Status: prepared / applied / read back
Schema, dependency, and query-behavior evidence:
Viewer permissions and shares requiring separate management:
Unverified limitations:

How emergency UI edits are absorbed:
How drift is detected and resolved:
Rollback version and path:
How source of truth is re-synced post-rollback:
```

Managing JSON and versions gives dashboards clear origins, intent, and recovery paths. Match reuse mechanisms to desired lifecycles, keep dependencies explicitly tracked, and read back live state after changes. That way, scaling dashboards to other services preserves signal meaning and team operability.
