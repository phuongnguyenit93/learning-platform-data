# Designing indexes, routing order, and retention periods

An error checkout log might match both a “production checkout logs” rule and a “production error logs” rule. If the broader index comes first, the record may be retained for a shorter period than error investigations require. A catch-all index placed at the top of the list can even capture nearly every record and render downstream rules ineffective.

Index design must start from query needs and evidence retention periods, then determine filters, routing order, and exclusion policies. In Datadog Logs, indexing is one part of the data lifecycle, not synonymous with all of ingestion or archiving.

This lesson uses a hypothetical organization to build a policy table and test routing. The day counts are illustrative targets for the exercise, not a current list of options, default values, or compliance recommendations. Verify the capabilities and terms of your actual organization before choosing a configuration.

## 1. Learning objectives

After this lesson, you can:

- Group logs by query needs and retention period.
- Explain how index order affects records matching multiple filters.
- Place specific and catch-all rules intentionally.
- Distinguish routing into an index from exclusions within an index.
- Identify cases where errors are kept long-term while related context is lost.
- Check impacts on permissions, usage, and historical data.
- Build a sample record matrix to validate policies.

You should know that pipelines can normalize timestamps, service, status, and attributes before the index routing step.

## 2. What needs does an index serve?

An index is a storage and search scope for logs governed by configured policies. It helps organize data with different retention, query, or governance requirements.

Before creating an index, answer:

```text
Who needs to search this log type?
How long after an event do they typically search it?
Which attributes identify the data group?
What context must be kept for investigations?
Are there data constraints or permissions that must be satisfied?
Who manages usage?
```

Do not create an index simply because a new service appears. If multiple services share the same policy, use tags to distinguish them within one suitable index group.

Conversely, lumping all data into a single index with one retention period may fail to meet differing requirements.

## 3. Group data by usage contract

Dimensions to use for design:

| Dimension | Question |
| --- | --- |
| Environment | Do production and lab have the same retention needs? |
| Event purpose | Incident investigation, activity tracking, or a type of business evidence? |
| Severity | Do certain errors need to be kept longer than routine logs? |
| Query frequency | Is the data searched daily or very rarely? |
| Owner | Which team understands the source and is accountable for usage? |
| Data constraints | Are there minimum, maximum, or permission conditions to verify? |

A record can belong to multiple needs. Do not resolve conflicts by automatically choosing the highest day count for everything. Confirm a policy that fits both retention needs and data limits.

### Severity does not replace every classification

An important business event may be logged at the info level. A debug record may contain information that should not be kept. Do not use severity as the sole criterion for all storage decisions.

## 4. Routing relies on post-processing records

Pipelines can change `service`, normalize `status`, or create attributes used by index filters.

For example:

```text
Input has app=checkout.
Pipeline normalizes service=checkout-api.
Index filter uses service:checkout-api.
```

Design must rely on values effective at the routing point. A filter using an old name may stop receiving new data after a pipeline change.

If `env` is only in a custom field rather than a tag, filter syntax and schema must be checked against actual data. Do not infer from a namespace or hostname that a record definitely has `env:production`.

## 5. Index order decides when multiple filters match

In the standard Datadog logs index routing model, a record is routed to the first index whose filter matches in configuration order.

```mermaid
flowchart TD
    A[Processed record] --> B{Matches index 1?}
    B -->|Yes| I1[Index 1 and corresponding policy]
    B -->|No| C{Matches index 2?}
    C -->|Yes| I2[Index 2 and corresponding policy]
    C -->|No| D[Continue in designed order]
```

A specific filter generally needs to be evaluated before broader filters if that is the policy priority. However, “specific” does not replace a business decision: when two groups have overlapping conditions, document which group takes precedence and why.

Do not assume a record is copied into every index whose filter matches. Other paths such as archives can have separate policies, but those are different configurations.

## 6. Illustrative policy table

Suppose the organization has confirmed the following internal targets. Retention periods are hypothetical planning requirements; compare them against actual options supported by the product.

| Order | Illustrative index | Intended filter | Hypothetical retention target | Purpose |
| --- | --- | --- | --- | --- |
| 1 | `business-audit` | `source:business-audit` | 30 days | An event group with separate investigation requirements |
| 2 | `prod-errors` | Production and error/critical | 14 days | Production error investigation |
| 3 | `checkout-prod` | Remaining production checkout | 7 days | Checkout activity lookup |
| 4 | `lab-events` | Lab | 2 days | Scoped testing |
| 5 | `unclassified` | Remainder per policy | 3 days | Identifying unclassified sources |

One way to write the filters for the middle rows is:

```text
env:production (status:error OR status:critical)

env:production service:checkout-api

env:lab
```

The final filter can be broad per configuration functionality. Only use a catch-all that retains data if policy allows; it should not become a dumping ground for every unreviewed source with no owner.

### Day counts must map to supported configurations

If the organization does not have an option matching the exact target, select a product option or architecture that satisfies the confirmed requirement. Do not alter the requirement just to match a convenient value, nor claim every number in the table is available.

## 7. Trace sample records through the routing table

| Sample record | Potentially matching groups | Expected index by order |
| --- | --- | --- |
| Business audit in production, status error | Audit, production errors, catch-all | `business-audit` |
| Production checkout, status error | Production errors, checkout, catch-all | `prod-errors` |
| Production checkout, status info | Checkout, catch-all | `checkout-prod` |
| Production payment, status critical | Production errors, catch-all | `prod-errors` |
| Lab workload, status info | Lab, catch-all | `lab-events` |
| Source without matching env | Possibly only catch-all | `unclassified` per design |

The table helps surface conflicts before rollout. If a record needs a different policy, adjust conditions or priority based on the contract rather than waiting until data expires to discover it.

### Two common ordering mistakes

If `checkout-prod` is placed before `prod-errors`, checkout errors may enter the checkout retention group instead of the targeted error group.

If a catch-all is placed first, specific indexes below it may receive no records within that scope.

A list of individually valid filters can still produce the wrong policy when ordered incorrectly.

## 8. Exclusions within an index are not fallback routing

After a record is routed to an index, an exclusion can prevent that record from being retained in that index per policy.

For example, `checkout-prod` excludes certain health-check info logs with:

```text
@http.route:"/health"
```

The actual condition must be tightly designed, such as a specific log type the operations team confirmed does not need to be retained in that index.

Do not assume an excluded record continues down to `unclassified` below. Index routing and index exclusion are two decisions that must be verified separately.

### Exclusions do not undo ingestion that already happened

The record may already have been collected, ingested, and processed before being excluded from the index. Other paths may still use the record if configured.

If the goal is to reduce data sent from the source, evaluate another option at the source or collector and assess the lost evidence. Excluding from an index does not mean it was never ingested or generated no usage of any kind.

## 9. Retention must preserve sufficient context, not only error records

Keeping errors for 14 days while related info logs last only 2 days can leave a delayed investigation seeing only the failure result without the preceding sequence of operations.

Context that may be needed includes:

- Job start and completion.
- Retry or fallback decisions.
- Version and deployment markers.
- Relevant business state.
- Appropriate request or trace context.

This does not mean keeping every info log for the same duration as errors. Identify the truly important context set, how to retain it, and how long investigators need to use it.

### Test a hypothetical investigation

Ask: “If a bug is discovered after one week, what data remains to understand the behavior?” Use a sample record and its dependencies to validate the policy.

If traces or dependent data have different availability periods than logs, document the correlation limits. Sharing an ID does not automatically keep all signals available over the same window.

## 10. Index retention differs from archiving

An index serves a searchable dataset according to its mechanism and retention period. An archive is a separate destination or policy that must be configured independently.

Before relying on an archive for older data, confirm:

- Which logs are included in the archive?
- Does it include types excluded from indexing per configuration?
- What processing has the data undergone?
- What are the storage destination, permissions, and data lifecycle?
- Does the mechanism to restore searchability fit the needed timeline?
- What are the associated usage and operational work?

Do not assume an archive is a raw backup of every log. Records dropped at the source or never reaching the archive path cannot be restored from an archive that does not have them.

A saved view also does not store a copy of data just because it holds a query for an older range.

## 11. Late data and timestamps must be factored into design

A newly ingested log can carry an old timestamp. If designing for search needs by data age, understand how the product determines time and handles late-arriving data.

Do not take “sent today” as a guarantee that a record will be found within a corresponding date range. A date remapper or source clock can place the record at a different timestamp.

Test with fixtures:

- Current timestamp in the right timezone.
- Timestamp with an offset.
- Late-arriving record within supported limits.
- Invalid time value.

Compare actual behavior against your version and product. Do not use a retention day count to infer all timestamp limits or processing behavior.

## 12. Read permissions and changing indexes

A routing change can place a record under a different permission scope. Someone who previously saw the log may no longer see it if new data goes to another index.

When designing, check:

- Which teams need to read which data?
- Does the product's permission mechanism apply at the desired scope?
- Which datasets do views, dashboards, and monitors query?
- Are index management roles and log read permissions appropriate?

An index is not automatically a complete isolation boundary for every requirement. If a requirement has strict access conditions, use supported permission models and architectures and verify the scope.

Do not grant broad permissions just to make an old query non-empty again. First determine whether the record moved indexes or the viewer is in a different scope.

## 13. Usage must be estimated from actual data

Factors to estimate:

```text
Daily record count and volume per group.
Match ratio for each index in order.
Exclusion ratio per policy.
Retention and product options.
Peak traffic, temporary debug, and replica counts.
Archive or historical lookup activity if used.
```

Factors can affect usage in different ways. Do not treat multiplying volume by days as the Datadog bill for every case.

For example, 2% of records being errors does not mean retaining errors longer creates exactly 2% of total cost. Ingestion, data types, indexes, retention, and other usage paths all play a role.

Evaluate using representative figures and your organization's model. Read cost alongside coverage; a lower number caused by lost collection is not an optimization success.

## 14. Avoid splitting indexes along constantly changing dimensions

Do not design one index per request, pod, or dynamic ID. Those dimensions belong in managed data attributes, if truly needed and permitted.

Signs a design needs review:

- The index list grows with every rollout.
- Multiple indexes share the same retention and permissions but differ by a minor tag.
- Nobody knows which sources land in the catch-all.
- Duplicate or overlapping filters with no documented priority order.
- Dashboards must select an ever-changing list of indexes.

Choose stable policy groups, and use tags and fields for detailed investigation. Index limits and organizational capabilities must be verified against the actual product.

## 15. Pre-rollout verification workflow

### Step 1: establish the contract

Document purpose, filter, order, retention, exclusions, owner, and required context.

### Step 2: inspect post-pipeline data

Pick representative records and confirm `service`, `env`, `status`, `source`, and actual routing fields.

### Step 3: build a match matrix

For each record, list every filter it could match and select the first index in order. Test intersections across audit, error, service, and lab.

### Step 4: check in-index policies

Determine whether the record hits exclusions or relevant limits. Do not assume the catch-all picks up excluded records.

### Step 5: test new data at small scale

Use an authorized probe per policy. Verify target index, searchability, permissions, and actual queries.

### Step 6: check downstream consumers

Open critical views, dashboards, and monitors. Verify they find the new data, not only historical records in an old index.

Do not change multiple collector, parser, and routing layers at once if doing so prevents isolating the cause of differences.

## 16. Changing retention or order requires a data plan

Before making changes, determine the impact on new data and existing data according to product behavior. Do not assume every change affects only the future.

### Reducing retention

Can remove older data from the searchable range earlier depending on enforcement behavior. Check specific behavior and open investigation needs before changing.

### Increasing retention

Does not automatically restore expired or never-indexed records. If another source still holds the data, retrieving it requires an appropriate mechanism, not just editing a number.

### Changing routing order

Can change the index for new data, affecting retention, permissions, and dependent queries. Historical data does not automatically migrate to the new group just because the current order changed.

Record the rollout timestamp and scope. When comparing before/after, know which policy each side belongs to.

## 17. Post-rollout monitoring

Monitor:

- Ratio and volume of records entering each index vs. expectations.
- New sources or records missing fields falling into the catch-all.
- Whether exclusions drop the intended subset.
- Whether users can find expected records.
- Whether monitors and dashboards continue receiving appropriate data.
- Usage and peak volume under the same measurement scope.

The catch-all needs an owner and a process for handling unclassified data. If it receives many production errors, routing or schema may have drifted.

An index receiving less data is not necessarily good news. Check inputs, normalized fields, and coverage to avoid mistaking dropped logs for optimization.

## 18. Index policy template

```text
Index name and purpose:
Responsible person or team:
Query needs:
Retention target and internal rationale:
Confirmed product option:

Filter on post-pipeline data:
Position in order:
Overlapping filters and priority rationale:
Exclusions if any:
Behavior for unclassified records:

Read and management permissions:
Context to preserve for investigation:
Configured archive or other paths:
Usage estimate:

Sample records and expected index:
New data evidence:
Views / monitors to update:
Change timestamp and review trigger:
```

The template is a design document, not an API schema. Do not include secrets or sensitive payloads in sample records.

## 19. Thinking exercise

A configuration places an `all-logs` index first with a broad filter. Below it are `prod-errors` and `checkout-prod`. The operations team wants to keep errors longer but sees most logs still following the general policy. Inside `checkout-prod`, an exclusion is assumed to send health-check logs down to the final index.

Answer:

1. Why might the specific indexes fail to receive expected data?
2. How should the order and filter intersections be redesigned?
3. Why is an exclusion not fallback routing?
4. Which sample records should be tested to verify the policy?
5. What context might be lost by keeping errors long-term while keeping info logs short-term?
6. If the order is changed today, does old data automatically move indexes?
7. How should views, permissions, and monitors be checked?
8. Why can't cost be inferred solely from the percentage of error records?

An answer is satisfactory when it identifies the first-matching index, separates exclusions, and verifies both new and historical data within the proper scope.

## 20. Self-check

1. Which requirements should guide grouping data into indexes?
2. Why must filters rely on post-processing records?
3. How is a record matching multiple indexes handled in order under the standard model?
4. What are the benefits and risks of a misplaced catch-all?
5. How do routing, exclusion, and retention differ?
6. Why keep related context rather than only error records?
7. Under what usage conditions does index retention differ from archiving?
8. How can reducing or increasing retention affect history?
9. What evidence confirms a new policy satisfies both queries and usage?

Answer with specific filters, order, a sample record, and a concrete retention need. Index design is valuable when operators know where data goes, how long it stays, and whether enough remains to answer investigation questions when needed.