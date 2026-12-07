# Attributing Usage by Team, Service, and Environment

When Datadog usage rises, a total chart only shows the organization is consuming more. To locate the cause and assign the right responder, operations teams need to know which team, which service, and which environment generated the increase. This is also the foundation for teams to understand the impact of the metrics, logs, and APM policies they own.

Usage attribution is a data problem: choosing the right unit, assigning the right owner, handling shared portions, and reconciling totals. Having enough tags does not automatically mean having an accurate attribution report. A single host can serve multiple services; a tag can lack values; the same figure can be counted multiple times when aggregating across different dimensions.

This lesson belongs to the **Cost and Governance** chapter and guides designing and verifying usage attribution in Datadog by `team`, `service`, and `env`. Tables, numbers, and internal splitting rules in this lesson are hypothetical for learning, not account data, default configurations, or invoice formulas.

## 1. Lock down governance questions before building reports

The following questions require different outputs:

| Question | Required output |
|---|---|
| Which team generated the usage increase? | Breakdown by owner and time |
| Which service should tune collection? | Breakdown by service, telemetry type, and emitting source |
| How much are test environments consuming? | Breakdown by env with matching unit and scope |
| Who pays for shared platform costs? | Agreed internal allocation rule |
| Can figures reconcile against the billing period? | Data source, aggregation method, and reconciliation evidence |

A report meant for addressing rising usage must update quickly enough for action. An end-of-period cost allocation report must be stable and grounded for adjustments. Never use the same incomplete snapshot to serve every goal.

Write requirements using a template:

```text
Organization scope:
Product or billing dimension:
Period or time range:
Unit:
Granularity needed:
Decision the report supports:
Total source for reconciliation:
Responsible owner:
```

Hypothetical example:

> The platform team needs checkout's ingested log volume by environment during release week to determine whether staging debug logs caused the increase.

This question does not yet ask for monetary conversion. It needs environment separation, keeps exact ingested log units, and includes rollout timing. Jumping straight to splitting the total invoice can forfeit the ability to explain operational causes.

## 2. Distinguish usage, cost attribution, and internal splitting rules

Usage is consumption measured in a metric unit. Cost is monetary value per billing terms. An internal splitting rule is an organizational decision about who absorbs which share of responsibility or expense.

| Layer | Hypothetical example | What must be confirmed |
|---|---|---|
| Measured usage | A log group ingests 300 volume units in period | Unit, source, and aggregation method |
| Usage attribution | 180 units tagged to one team within same scope | Tags and supported data scope |
| Cost attribution | A share of period cost tied to a reporting dimension | Cost source, completeness, and scope |
| Internal rule | Splitting a shared pool by weights | Policy, denominator, and approver |

Do not directly add log bytes, spans, host usage, and custom metrics into a single "total usage." They use different units. They can sit side by side in a report, yet each row must keep its own type and unit.

Even within custom metrics, read the organization's exact model. Metric Name Pricing uses metric name counts and point volumes, differing from the cardinality model. Never take series counts from one model as a proxy for all usage items in the other. [Metric Name Pricing for Custom Metrics](https://docs.datadoghq.com/account_management/billing/metric_name_pricing/).

Converting usage into money also requires contract terms and corresponding calculation rules. Hence, a report reading "Team A accounts for 40% of log bytes" does not prove Team A accounts for 40% of the entire Datadog invoice.

Label clearly: **usage**, **cost from official source**, **internal estimate**, or **policy-allocated share**. Labels tell readers which decisions a figure supports.

## 3. Build a tag contract for team, service, and environment

Datadog's Unified Service Tagging uses three standard tags—`env`, `service`, and `version`—to correlate telemetry. `team` is an ownership dimension that the organization must define and inject into the right data paths; do not assume having a team listed in a service catalog automatically stamps that team tag onto all usage. [Unified Service Tagging Documentation](https://docs.datadoghq.com/getting_started/tagging/unified_service_tagging/).

A hypothetical contract:

| Tag | Meaning | Example rule |
|---|---|---|
| `team` | Team owning operations or budget | Stable team code with point of contact |
| `service` | Service identifier | Never use pod names or request IDs as service names |
| `env` | Deployment environment | Standardized list of values |
| `version` | Deployed version | Used for rollout investigations, not to replace team IDs |

In this lesson, **environment** for reporting is represented by the key `env`. Do not create `environment`, `stage`, and `env` simultaneously and assume tools treat them as one dimension.

Contract example:

```text
team:payments
service:checkout
env:prod
version:release-42
```

This is illustrative data, not a configuration command.

Decide upfront:

- Are `prod` and `production` two valid values or a normalization bug?
- How many teams may own one service within the same period?
- Does a team rename change the code used for attribution?
- Is shared data tagged to the platform team or placed in a separate shared group?
- When ownership is unknown, who resolves it and within what SLA?

Group names must stay stable enough for comparisons over time. Putting on-call engineers' names or deployment branch names into team tags makes ownership reports fluctuate with factors unrelated to long-term accountability.

## 4. Check tags on the exact object of each product

Seeing a tag in logs does not prove the same tag exists on host usage or custom metrics. Each collection path has its own objects, configurations, and metadata propagation.

Map paths before picking attribution sources:

| Hypothetical data path | Where to check |
|---|---|
| Checkout logs | Tags and attributes on actual logs plus related usage reports |
| Checkout APM | Metadata attached in tracing path and target usage dimension |
| Dedicated host | Tags on resource or appropriate collection config |
| Shared host | Billed usage object and relationship to multiple workloads |
| Custom metrics | Actually emitted tags, queryable config, and usage model |
| Collector-aggregated data | Metadata before/after aggregation and where usage accrues |

This table is a verification framework; it does not claim every dimension is supported by Datadog across every product.

Example: the payments team owns checkout, yet checkout runs on a shared cluster operated by the platform team. Checkout logs can carry `team:payments`, while a shared infrastructure metric needs another policy. Charging the entire cluster to payments solely because checkout runs there lacks justification.

Check each data path end to end:

```text
Source or resource
  -> where tags are attached
  -> collection and transformation steps
  -> usage object or dimension
  -> attribution record
  -> reporting group
```

For each arrow, note where tags can go missing, be renamed, or receive multiple values. If a segment is unknown, mark it unverified.

Do not inject every granular tag into every metric solely to boost attribution. `team`, `service`, and `env` dimensions should serve stable questions; per-request or ephemeral entity IDs must be evaluated separately for cardinality and usage value.

## 5. Use Usage Attribution within its supported scope

Usage Attribution in Plan & Usage lets you select up to three tag keys; viewers need appropriate permissions such as Usage Read. Reports can export CSVs month-to-date or hourly. Initial data takes time to generate after configuration; changing tags does not retroactively rewrite tags on older reports. Products that cannot be tagged in instrumentation are not supported by this feature. [Usage Attribution Documentation](https://docs.datadoghq.com/account_management/billing/usage_attribution/).

The three dimensions `team`, `service`, and `env` are thus a viable design, provided they exist in the right places, hold stable meanings, and target products support attribution as intended.

Recommended sequence:

1. Confirm organization, site, permissions, and available features.
2. Pick one product or usage dimension to analyze.
3. Verify tags are normalized.
4. Inspect or propose an appropriate set of up to three keys.
5. Record configuration timestamp and report effective start period.
6. Read outputs, missing-tag portions, and same-scope totals.
7. Use the report only for verified tasks.

This is a learning and design guide. No real account edits are required to complete the lesson.

If required features or dimensions are absent from the account, do not substitute a telemetry chart and label it official usage attribution. You may build supplementary operational reports, provided you state their source and limitations.

Nor continually swap reporting tag sets to answer minor ad-hoc questions. Changing schemas makes period-over-period comparisons harder; maintain a plan and owner governing changes.

## 6. Measure attribution quality by explained usage volume

Tag coverage measured by row count can mislead. One unowned row can carry the bulk of usage while thousands of remaining rows are tiny.

Hypothetical example for the same usage type:

| Row group | Row count | Usage amount |
|---|---:|---:|
| Complete tags and valid owner | 990 | 600 |
| Missing owner | 10 | 400 |
| Total | 1,000 | 1,000 |

Row-level tag coverage is 99%, yet only 60% of usage is explained by owner. For attribution purposes, 40% unknown remains a major gap.

An internal indicator can be defined as:

```text
Usage coverage =
  usage with valid classification in scope
  / total usage of the same scope
```

Apply this formula to a metric that is summable per confirmed rules. Do not use it to mix different units or sum averages improperly.

Report portions separately:

- Directly identified.
- Shared per policy.
- Missing required tags.
- Tagged with invalid or conflicting values.
- Outside tool or available data scope.

Do not exclude unknowns from the denominator just to make percentages look better. They represent an actionable backlog item with an assigned owner.

A usable report does not immediately require 100% attribution. It must show what is grounded, what is missing, and a verifiable improvement plan.

## 7. Preserve missing, empty, and multi-value states when reading raw data

In Usage Attribution reports, `<empty>` indicates the key is present with no value; blank cells can indicate the key is absent. Values separated by `|` indicate the key was assigned multiple times. Read the exact state before normalizing. [Interpreting Usage Attribution Documentation](https://docs.datadoghq.com/account_management/billing/usage_attribution/#interpreting-the-data).

An internal reporting layer can use statuses:

| Observed data | Proposed internal status | Action |
|---|---|---|
| Valid `team:payments` | direct | Assign to confirmed owner |
| No team | unassigned | Locate emitter or map ownership |
| Team key present but empty | invalid | Fix where value is generated |
| Two teams with unclear meaning | ambiguous | Verify shared use vs. misconfiguration |
| Platform team on shared resource | shared | Apply approved sharing policy |
| Legacy renamed value | needs_mapping | Use time-bounded mapping table |

Status names are lesson designs, not default Datadog API fields.

Do not automatically expand one multi-team value into two rows each receiving 100% of usage. That doubles the total. Preserve the raw record and investigate intent: is it genuinely shared, did two tag sources collide, or is it a config bug?

Hypothetical example: a 100-unit usage row carries both payments and platform. Temporarily classify it as 100 units `ambiguous`. Once policy approves a 60/40 split, the two parts become 60 and 40. The split is a separately justified internal decision, never inferred solely from seeing two tag values.

Keep unknowns in the reconciliation report. Dropping rows makes reports look cleaner while destroying full usage explainability.

## 8. Define record granularity to avoid double-counting

Before grouping or pivoting, know what each row represents. An internal key set might include:

```text
organization_id
Datadog site or region
product or billing dimension
period_start and period_end
granularity
unit and aggregation_method
tag_configuration_version
team, service, env
source_snapshot
```

This is a design schema for learning reports. Actual APIs have their own field names and must be read from documentation.

Without `organization_id`, two organizations both running a `checkout` service can merge unintentionally. Without `product`, Logs figures can mix with APM. Without tag version, pre- and post-change data can be compared as if sharing one schema.

Distinguish three common errors:

| Error | Example | Consequence |
|---|---|---|
| Loading the same export twice | Two downloads of the same period concatenated | Totals doubled |
| One-to-many ownership table join | One service matches two owner rows | Usage duplicated after join |
| Summing totals with breakdowns | Having an "all teams" row alongside per-team rows | Same usage summed multiple times |

A join needs time bounds when ownership changes. A service-owner table can hold multiple historical rows, yet at any applicable timestamp only one row or one confirmed shared rule must match.

Keep two layers: unmodified raw data and classified data. In the latter layer, attach status, rule, and mapping version so every figure traces back to its origin.

Control keys should not rely solely on downloaded filenames. Filenames can change, or a new file can contain updated figures for the same period. Distinguish snapshot, data period, and replacement semantics in reporting.

## 9. Do not sum every hourly figure into a monthly total

Some measurements can be summed over time; others require averages, maximums, or distinct counts per specific rules. Know the semantics before aggregating.

Hypothetical math examples:

| Quantity type | Two observed hours | Potentially valid interpretation |
|---|---|---|
| Events in two disjoint windows | 100 and 200 | Sum 300 if same definition and complete |
| Entities present each hour | 10 and 10 | Could be the same 10 entities, not 20 monthly entities |
| Hourly average values | 10 and 30 | Needs weighting if sample counts differ between hours |
| Period-to-date cumulative count | 100 and 150 | Later point already includes earlier portion; do not sum to 250 |

This table illustrates aggregation semantics only, not assigning formulas to specific SKUs.

For monthly Datadog data, the Monthly Usage Attribution API supplies metadata on aggregates and identifies tag config in `tag_config_source`. Read them alongside usage instead of blindly applying a generic SUM to every field. [Get Monthly Usage Attribution Documentation](https://docs.datadoghq.com/api/latest/usage-metering/get-monthly-usage-attribution/).

When reconciling by team, use the same method as the total source. If the organization-level total is an average or uses custom calculation rules, summing raw hourly counts may mismatch even when tags are exact.

A sufficiently clear note should state:

```text
Metric:
Unit:
Source granularity:
Time aggregation method:
Group aggregation method:
Reconciliation total source:
Observed variance:
Unexplained portion:
```

Never "fix" discrepancies by multiplying every group by a scaling factor to force alignment without knowing the cause. That hides missing pages, duplicate joins, or mismatched period definitions.

## 10. Reconcile each organization before aggregating across organizations

Usage percentages in Usage Attribution CSVs are computed per organization. Therefore, when combining multiple organizations, check denominators—never sum or mechanically average percentages. [Usage Attribution Documentation](https://docs.datadoghq.com/account_management/billing/usage_attribution/).

Example with the same summable usage type and period:

| Organization | Total usage | Payments | Payments share |
|---|---:|---:|---:|
| org-a | 100 | 80 | 80% |
| org-b | 900 | 90 | 10% |
| Full scope | 1,000 | 170 | 17% |

A simple average of 80% and 10% is 45%, whereas the full-scope share in this exercise is 170/1,000 = 17%.

The difference comes from denominator weights, not a tag bug.

To aggregate properly:

1. Confirm each organization uses the same usage type and unit.
2. Check periods and scopes align.
3. Retain unassigned and shared portions for each organization.
4. Reconcile each total first.
5. Aggregate summable quantities per confirmed semantics.
6. Recompute percentages on the new denominator.

If a parent account provides a multi-org total, know whether that total already includes child organizations loaded separately. Loading both without excluding overlaps double-counts.

In the Hourly Usage Attribution API, `include_descendants` controls whether child organization usage appears in responses; `tag_breakdown_keys` sets tag groups, and `tag_config_source` reveals available config. Record these parameters alongside the data source. [Get Hourly Usage Attribution Documentation](https://docs.datadoghq.com/api/latest/usage-metering/get-hourly-usage-attribution/).

Final reports should let readers drill from multi-org totals down to individual organizations and then to grounded attribution groups.

## 11. Separate direct usage from shared usage

Shared resources require an explainable rule. Tagging the team operating the platform and splitting benefits across consuming teams are two separate steps.

Example: the platform team runs a shared collector. They may be the technical owner while associated usage serves multiple services. Reports should preserve both the measured source info and the internal splitting rule.

Internal options to consider:

| Handling method | When it can make sense | Limitations to state |
|---|---|---|
| Keep on platform/shared | Want centralized visibility of platform service costs | Does not reflect each team's benefit share |
| Split evenly among eligible teams | Simple agreed policy | Does not reflect consumption differences |
| Split by usage weights | A suitable metric exists as weight | Requires reliable data and denominator |
| Split by reserved capacity | Responsibility ties to dedicated capacity | Can differ from instantaneous usage |

These are governance options illustrated by the lesson, not default Datadog attribution behavior.

Internal formula for a shared pool P:

```text
Group i share = P × w_i / sum of w across eligible groups
```

You must define `w_i`, the period, and eligible groups. If total weights equal 0, use a holding status or approved fallback rule instead of performing an undefined division.

Hypothetical example: P = 100 internal units, payments has weight 3, and catalog has weight 2. The two shares are 60 and 40. The total remains 100.

After allocation, do not add the original 100 shared row back onto the teams receiving 60 and 40 and report 200. Keep the source row in an audit table marked as the funding pool, not an extra allocated item.

## 12. Reconcile quantities before using reports to split money

For a summable metric within a defined scope, establish a control identity:

```text
Reconciled total =
  directly identified portion
  + retained shared portion
  + unresolved or conflicting portion
  + other explained portion
```

If a shared pool is split, the post-split total must conserve the exact same amount; shares shift responsibility without creating extra usage.

Hypothetical example:

| Component | Amount |
|---|---:|
| Payments direct | 400 |
| Catalog direct | 300 |
| Shared | 200 |
| Unassigned | 100 |
| Total | 1,000 |

Splitting the 200 shared pool 60/40 adds 120 responsibility to payments and 80 to catalog:

| Group after internal allocation | Amount |
|---|---:|
| Payments | 520 |
| Catalog | 380 |
| Unassigned | 100 |
| Total | 1,000 |

Initial direct coverage is 700/1,000 = 70%. After grounded pool allocation, explained responsibility is 900/1,000 = 90%. Name the two indicators separately so 70% direct attribution is not obscured.

When actual costs by tag are needed, Datadog provides a separate Monthly Cost Attribution API with monetary fields and corresponding shares; availability depends on organization, permissions, and site. Never replace that source by multiplying a usage share against the whole invoice without an explicit policy. [Get Monthly Cost Attribution Documentation](https://docs.datadoghq.com/api/latest/usage-metering/get-monthly-cost-attribution/).

An internal monetary pool can still be split by policy as in the example, provided it is clearly labeled as an organizational allocation. That distinction helps finance and engineering teams agree on the report's basis.

## 13. Build team, service, and env views from the same raw dataset

These three dimensions are three ways of reading the same usage, not three parts to sum.

Example of a single 100-unit record belonging to payments / checkout / prod:

```text
In team table: payments has 100
In service table: checkout has 100
In env table: prod has 100

Source total stays 100, not 300.
```

A dashboard or report can organize:

| View | Purpose |
|---|---|
| Totals by product and unit | Track scale and reconciliation baseline |
| By team | Assign accountability and assess trends |
| By service within team | Locate actionable growth sources |
| By env of service | Separate production, staging, and lab |
| Shared, unassigned, ambiguous | Monitor attribution quality |
| Recent changes table | Correlate rollouts, debug sessions, and policy edits |

Every chart must record period, source, and completeness status. An early usage dashboard and a period-locked attribution table can coexist as long as readers do not confuse them.

Estimated usage helps spot near real-time shifts; finalized usage reflects processed data used for billing. Pick sources based on the decision needed and note freshness rather than treating all pipelines as synchronous. [Usage Metrics Documentation](https://docs.datadoghq.com/account_management/billing/usage_metrics/).

When a team's usage jumps, drill down to service and env before deciding to cut collection. For instance, staging surging after a rollout points to checking debug settings; production growing alongside transaction counts may reflect legitimate business growth.

You can add an internal "usage per 1,000 transactions" indicator if both sources share scope and period. Document the denominator, calculation, and zero-denominator handling. It aids efficiency explanations without replacing official usage or costs.

## 14. Manage team renames and ownership transfers over time

Service ownership can change mid-period. Teams must decide whether to view history under the owner at emission time or assign accountability under current structure.

Both views can be valuable:

| Internal view | Question answered |
|---|---|
| Owner at time of occurrence | Which team was accountable during the recorded period? |
| Current owner | Which team needs to act and plan for the service now? |

Do not overwrite raw data just to keep one view. Add a time-effective mapping table:

```text
service: checkout
owner_team: payments
valid_from: effective start timestamp
valid_to: effective end timestamp, if any
mapping_reason: basis for change
mapping_version: rule version
```

This is an internal design, not a Datadog configuration schema.

When joining, a record dated before handover should match the corresponding rule if reporting point-in-time owners. A record matching zero rules or matching two validity intervals must go to an exception list.

Distinguish renames from ownership transfers:

- Renaming a team's display label can keep the same owner code.
- Moving a service to another team needs an effective timestamp.
- Splitting one team into several needs rules per service or shared portion.
- Changing tag keys is a source schema change requiring a compatibility plan.

If a period spans multiple tag configuration phases, retain phase metadata when aggregating. Do not treat an absent key early in the period as zero usage for the new team.

Before locking reports, data owners should confirm high-impact mappings. This prevents a rename from manufacturing "savings" for an old team and a "spike" for a new team while totals stay flat.

## 15. Design a traceable data extraction pipeline

Reports can be retrieved via authorized UI or appropriate APIs. For the Monthly Usage Attribution API, each request currently returns data for `start_month`; spanning multiple months requires iterating month by month. The API paginates using `next_record_id`, and all pages must be read for a complete dataset. [Get Monthly Usage Attribution Documentation](https://docs.datadoghq.com/api/latest/usage-metering/get-monthly-usage-attribution/).

A conceptual workflow, not executable code:

```text
Select scope and period
  -> fetch all pages or exports
  -> record source, timestamp, and schema
  -> preserve raw data layer
  -> check keys and completeness
  -> normalize names via versioned rules
  -> classify direct / shared / unresolved
  -> apply internal policy
  -> reconcile totals
  -> publish report within assigned scope
```

This lesson only describes the data pipeline; it does not require sending API requests, exporting live data, or publishing reports externally.

An internal manifest can record:

| Field | Purpose |
|---|---|
| Source | UI or endpoint used |
| Organization and site | Define scope |
| Product or dimension | Identify metric |
| Period and timezone | Prevent window drift |
| Tag keys and source config | Explain schema |
| Extracted at | Capture timestamp |
| Completeness | All pages retrieved, pending, or failed |
| Mapping version | Trace normalization |
| Allocation policy version | Trace splitting logic |
| Reconciliation result | Show how completely totals are explained |

Never append an updated export of the same period as if it were a new period. Establish snapshot replacement or versioned storage rules to prevent double-counting.

If errors or missing pages occur, report status must reflect it. A successful HTTP response on one page does not prove the entire period is complete.

For tasks automated later, manage read permissions and credentials through appropriate mechanisms while preserving metadata to trace every figure's origin. Secrets never belong inside attribution data or report contents.

## 16. Practice: attribute a hypothetical usage set while conserving totals

This exercise can be done on paper. No real account lookups or spreadsheets are required. All rows below belong to the same organization, same period, and same summable metric, with hypothetical units in GB of ingested logs.

### Raw data

| Row | Observed team | Service | Env | Usage |
|---|---|---|---|---:|
| 1 | payments | checkout | prod | 300 |
| 2 | payments | checkout | staging | 100 |
| 3 | catalog | catalog-api | prod | 200 |
| 4 | catalog | catalog-api | staging | 50 |
| 5 | platform | shared-collector | prod | 150 |
| 6 | No team tag | billing-worker | prod | 120 |
| 7 | payments and catalog | reconciliation | prod | 80 |
| Total | | | | 1,000 |

Assume row 5 is confirmed as a shared pool under internal policy; row 7 has an unknown reason for carrying two teams. Do not split row 7 immediately from tag data alone.

### Step 1: classify before mapping

| Status | Usage |
|---|---:|
| Payments direct | 400 |
| Catalog direct | 250 |
| Shared | 150 |
| Unassigned | 120 |
| Ambiguous | 80 |
| Total | 1,000 |

Direct coverage equals 650/1,000 = 65%. The two unresolved items sum to 200, or 20%.

Dropping the two missing/conflicting rows leaves the report at 800, failing to reconcile with the 1,000 total. Never report dropped items as savings.

### Step 2: verify owners using evidence

The exercise adds two hypothetical pieces of evidence:

- The owner confirms `billing-worker` belonged to payments for the entire period.
- `reconciliation`'s configuration attached an extra team; the owner confirms catalog is the accountable team for the entire period.

After applying justified mappings:

| Group | Direct usage |
|---|---:|
| Payments | 520 |
| Catalog | 330 |
| Direct total | 850 |
| Unsplit shared | 150 |
| Total | 1,000 |

Fixing tag emitters still needs to happen through system workflows; report mapping does not fix instrumentation by itself.

### Step 3: split the shared pool per policy

Assume the organization chose internal weights of 3 for payments and 2 for catalog during this period. The shared pool is 150:

```text
Payments shared portion: 150 × 3 / 5 = 90
Catalog shared portion:  150 × 2 / 5 = 60
```

Internal usage accountability results:

| Receiving team | Direct | Shared received | Total |
|---|---:|---:|---:|
| Payments | 520 | 90 | 610 |
| Catalog | 330 | 60 | 390 |
| Total | 850 | 150 | 1,000 |

Do not add the 150 shared row back into the final total. Keep that source record in an audit table as the pool origin.

Nor rename the service of those 150 units to checkout or catalog-api just because teams were split. Add `allocated_team` while keeping `source_service:shared-collector` so origin stays traceable.

### Step 4: verify environment view

From raw data:

```text
Prod = 300 + 200 + 150 + 120 + 80 = 850
Staging = 100 + 50 = 150
Total = 1,000
```

Both team and env views reconcile to 1,000. Do not sum them into 2,000.

If wanting a post-allocation team × env matrix, keep the pool's source env or define another justified rule. In this exercise, `shared-collector` belongs to prod, so shared portions retain prod origin when split across teams.

### Step 5: write a bounded conclusion

An appropriate conclusion:

> In the sample set, 85% of usage is directly attributed after verification and 15% is split per shared-pool policy. Total attributed usage equals 1,000 hypothetical GB; payments accounts for 610 and catalog accounts for 390. Results reflect internal usage attribution and are not converted to actual Datadog costs.

Submit alongside pre-mapping status, mapping evidence, and splitting rules so readers can verify the arithmetic.

## 17. Tie reports to action and accountability

Usage attribution aims to help teams make data-driven decisions. A leaderboard of highest-spending teams alone is not enough to identify where to optimize.

Examples of actions that may arise:

| Observation | Investigation direction |
|---|---|
| Staging of a service surges in log bytes | Check debug flags, rollouts, or looping emitters |
| Custom metrics surge after a release | Check tags, combination counts, and usage model |
| APM usage rises alongside traffic | Compare load and collection policies |
| Shared rises while direct stays flat | Inspect shared sources and weighting rules |
| Unassigned grows | Fix tag injection or update mappings |
| Team usage drops abruptly | Check if emitters stopped or renamed |

This table suggests investigation paths rather than asserting a single cause from one sign.

Every action should have an owner, scope, evidence, and review date. When tuning collection, preserve critical operational questions and assigned investigation paths.

Never create incentives for teams to strip tags so usage falls into unattributed buckets. Reports must surface data-quality gaps within appropriate governance scopes while assigning accountability to fix missing tags.

Nor treat the highest-usage team as the least efficient team. A team serving heavy traffic or running shared components can legitimately generate high usage. Weigh business value, observability needs, and opportunities to trim low-value data.

Periodic reviews can focus on unexplained growth, shared rules needing updates, and unassigned portions with action owners. Outcomes must be concrete decisions, not just another chart.

## 18. Verification questions before using a report

**Why are complete tags on a log insufficient to attribute all of a service's usage?**

Because tags must exist on the target usage object and path under review. Check each product, collection source, and supported scope; metadata on one telemetry type does not prove other paths match.

**Why can 99% of rows having a team tag still be unsatisfactory?**

Because untagged rows can carry large usage volume. Attribution quality must be evaluated by usage volume within the same scope, not row counts alone.

**Should a row tagged with two teams be split 50/50?**

Not from tags alone. Verify whether it is shared usage or misconfiguration, then apply an owned rule while conserving totals. If unclear, keep it unresolved rather than duplicating or guessing a split.

**Why not sum percentages across multiple organizations?**

Shares can use different denominators. Reconcile matching quantities, aggregate appropriately, and recompute percentages on the new scope.

**Why don't team, service, and env create three separate usage totals to add?**

They are dimensions of the same data. Each view reconciles back to one total; adding those totals counts the same usage repeatedly.

**Can a usage report split the entire invoice by a single percentage?**

Only as an explicitly defined internal policy with accepted caveats. Different usage types have different units and billing terms; cost attribution or official billing data must be distinguished from internal splits.

**What does a verifiable report require?**

It requires source, period, unit, organization scope, tag configuration, completeness, mappings, shared policies, and reconciliation results. Readers must know what was measured directly, what was allocated by rule, and what remains unexplained.

Usage attribution is useful when every piece is grounded: knowing which source created usage, which team owns it, which rule splits shared portions, and how final totals reconcile.
