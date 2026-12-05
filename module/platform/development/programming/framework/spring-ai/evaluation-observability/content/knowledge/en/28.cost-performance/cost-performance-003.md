# Distinguishing Application Estimates from Provider Invoices

## 1. Two Numbers Answering Two Different Questions

A Spring AI application can calculate its own per-request cost using usage metadata and a price table. Later, the provider sends a usage export or invoice for the entire project/account over a billing period. Those two numbers rarely match down to the exact cent.

**Application estimate** answers: "Based on the usage observed by the application and the configured price table, how much is this request/case/run expected to cost?"

**Provider billed cost** answers: "Which services did the provider record and charge for in the billing period after contractual tiers, discounts, credits, fees, and taxes?"

Estimates are useful for cost per request, cost per successful task, prompt/model analysis, and near-real-time budget limits. Billing exports/invoices are useful for reconciliation and determining the actual amount payable. Invoices usually lack enough granularity to trace exactly which application request caused each charge.

In the `SPRING_AI_EVALUATION_OBSERVABILITY` module, keeping both perspectives is essential to explain cost regressions across prompt, model, RAG, tool, and evaluator versions. An estimate lower than the invoice does not automatically mean the cost engine is broken; an invoice higher than last month does not automatically mean each request got more expensive.

### Learning Outcomes

After this lesson, learners can:

1. Distinguish application estimates, provider usage exports, billing exports, and invoices.
2. Identify the scope and reliability of each data source.
3. Normalize invoice lines and provider usage into an internal schema.
4. Match billing data to requests/cases/tenants when sufficient evidence exists.
5. Separate usage variance, rate variance, discounts, credits, taxes, FX, and timing variance.
6. Handle unmapped activities and shared costs.
7. Build a reconciliation ledger with statuses, an audit trail, and an adjustment workflow.
8. Read variance reports and investigate root causes instead of forcing two totals to match.

## 2. Distinguishing Cost Data Sources

Not every file downloaded from a billing portal is an invoice. Providers can offer several export types with different levels of granularity and finality.

| Source | Typical contents | Used for |
|---|---|---|
| Application usage event | Tokens, model calls, tool calls, vector operations observed by the app | Attributing activities to requests/cases |
| Application cost estimate | Usage event × catalog rate | Fast estimation and internal analysis |
| Provider request/usage API | Per-request or per-model usage, depending on service | Checking usage close to the source |
| Provider billing export | SKU, project, region, quantity, rate/amount by billing dimension | Analyzing costs by service |
| Invoice | Gross charges, discounts, credits, taxes, fees, amount due | Reconciling the amount payable |
| Payment/credit statement | Payments, balances, credits, and adjustments | Reconciling payables/settled cash |

Provider usage APIs may exclude discounts or taxes. Billing exports may aggregate by SKU/day/project rather than by request. Invoices may show only service-level totals or large fee lines. Record the exact source type rather than labeling everything `actual`.

### An Invoice Is Not Always the Best Allocation Source

An invoice confirms the amount payable, but it typically lacks request IDs, case IDs, or trace IDs. Therefore:

- Use usage events to analyze per-request behavior.
- Use provider usage/billing exports to verify the resource quantities recorded by the provider.
- Use invoices to verify gross/net amounts and commercial adjustments.
- Use a reconciliation ledger to connect the sources and clearly mark what cannot yet be attributed.

Do not manufacture request-level actual costs by dividing the total invoice by request count when usage and cost mix vary across requests. Even division is merely an allocation rule and must be labeled as such.

## 3. Why Do Estimates and Invoices Differ?

The two sources can differ in usage, pricing, and billing scope.

| Cause category | Example |
|---|---|
| Unobserved usage | Request timed out or client disconnected after the provider already processed it |
| Usage semantics | Whether cached tokens are a subset of input or a separate bucket |
| Retry/async | Provider recorded an attempt whose response usage the app failed to persist |
| Billing unit | Token, request, image, audio minute, read unit, or GB-month |
| Rate | Different region, service tier, batch, model alias, or contract price |
| Tier/commitment | Volume tiers or committed spend applied at account/period level |
| Commercial adjustments | Discounts, credits, minimum spend, surcharges |
| Tax/FX | Different taxes, exchange rates, and conversion dates |
| Time boundary | Usage occurred near period end but provider recorded it in the next period |
| Shared resources | Shared clusters, storage, observability, or support plans |
| Rounding | Per-line, per-request, or invoice-total rounding |

Before modifying the cost engine, classify the variance. If usage quantities match but the invoice includes an account-level discount, altering the token cost formula will corrupt request-level data.

## 4. Reconciliation Map from Request to Invoice

~~~mermaid
flowchart TD
    A["Spring AI request / evaluation run"] --> B["Application usage events"]
    B --> C["Application cost estimate"]
    D["Provider usage API / billing export"] --> E["Normalize provider records"]
    F["Invoice lines / credit / tax"] --> E
    C --> G["Match and reconcile"]
    E --> G
    G --> H{"Attribution confidence"}
    H -->|Direct match| I["Request / call level"]
    H -->|Aggregate match| J["Project / SKU / time bucket"]
    H -->|No reliable match| K["Unattributed / shared cost"]
    I --> L["Variance classification"]
    J --> L
    K --> L
    L --> M["Adjustment events + audit"]
    M --> N["Reconciled cost report"]
~~~

Reconciliation has two layers:

1. **Usage reconciliation:** how much usage did the application observe versus how much usage did the provider record?
2. **Amount reconciliation:** given that usage/rate and commercial adjustments, how much does the estimated amount differ from the invoice?

If you only compare two dollar totals, you cannot tell whether the gap comes from missing usage, wrong rates, discounts, taxes, or non-request charges.

## 5. Align Scope Before Computing Variance

A valid comparison must align:

- Provider/account/project or billing profile.
- Billing period and timezone/cutoff.
- Service/SKU/model/region where available.
- Unit and usage type.
- Currency and gross/net basis.
- Scope of discounts, credits, taxes, and commitments.

Do not compare an application estimate containing only token usage against a net invoice containing compute, tax, and support fees and conclude that the model estimate is too low. Build a bridge to explain each cost layer.

### Three Totals to Report

| Total | Contents |
|---|---|
| Application estimated gross | Sum of app-observed usage × catalog rate, before invoice-level adjustments |
| Provider billed gross usage | Gross usage charges from billing export/invoice lines before discounts/taxes if supported by source |
| Provider invoice net | Final amount after discounts/credits/fees/taxes per invoice definition |

Column names must reflect the source accurately. If a billing export is already net of discounts or lacks a gross amount, document the semantics and do not back-calculate gross arbitrarily.

## 6. Normalizing Billing Exports and Invoice Lines

Every provider has a different schema. Retain the controlled raw source artifact, then map each line to an internal schema.

Example normalized billing line:

~~~yaml
providerBillingLine:
  lineId: bill-line-00091
  source:
    type: billing_export
    documentId: export-2026-11-project-a
    sourceRow: 91
  account:
    provider: provider-a
    accountId: account-a
    projectId: project-spring-ai
  period:
    start: 2026-11-01T00:00:00Z
    end: 2026-12-01T00:00:00Z
  resource:
    product: chat
    sku: model-x
    model: model-x
    region: global
    serviceTier: standard
  usage:
    quantity: 12300000
    unit: token
    usageType: input_token
  price:
    unitPrice: 2.00
    unitSize: 1000000
    currency: USD
  amount:
    gross: 24.60
    discount: 0.00
    credit: 0.00
    tax: 0.00
    net: 24.60
  billingCategory: usage
~~~

This schema is illustrative. Some exports omit unit price, model, request ID, or per-line discount/tax breakdowns. Allow those fields to be `null` and store completeness/source metadata; never fill them in by guessing.

### Preserve the Raw Source

Store the metadata needed to trace back to the original file:

- Provider, account/project, and document/export ID.
- Invoice number or billing period.
- Row/line reference.
- Import timestamp and file checksum.
- Parser/schema version.
- Original currency and timezone.

Raw billing exports can contain account identifiers and sensitive commercial terms. Restrict access, encrypt, and enforce retention according to organizational policy.

## 7. Normalizing Application Estimates for Comparison

Application estimates should retain comparable detail whenever possible:

| Dimension | Fields |
|---|---|
| Ownership | `requestId`, `taskId`, `caseId`, `attemptId`, `runId`, `tenant` |
| Operation | model call, embedding, vector query, tool, judge |
| Resource | provider, SKU/model, region, service tier |
| Usage | quantity, unit, usage type, `occurredAt` |
| Pricing | `priceVersion`, `rateId`, unit price, currency |
| Amount | gross estimate, precision, estimate status |
| Evidence | provider request ID, trace ID, usage source |

Do not collapse all model calls in a request into a single record without call IDs. One request can invoke multiple models, multiple tiers, or a fallback provider. Each billable operation should have its own usage event.

### Estimates Must Have a Status

| Status | Meaning |
|---|---|
| `complete` | Collected all required usage for supported operations |
| `partial` | Some operations/usage lack data or pricing |
| `estimated` | Some usage estimated client-side without provider confirmation |
| `unpriced` | Usage exists, no matching rate found |
| `unknown` | Usage semantics or amount cannot be determined |

Do not roll `partial` or `unknown` items into a complete estimate total without explicit labeling.

## 8. Determining Billing Periods and Timezones

Applications usually log request timestamps in UTC; invoices may use a specific billing timezone or cutoff. Two timestamps must be distinguished:

- `occurredAt`: when the activity happened in the application/provider.
- `billingPeriod`: the period into which the provider buckets usage and charges on the invoice.

Do not assume the billing period is always a calendar UTC month from the first to the last day. Providers may use account timezones, daily aggregation, invoice anniversary dates, or delayed settlement.

### Practical Rules

1. Keep UTC timestamps on application usage.
2. Preserve the billing period and timezone supplied by the provider.
3. Store `invoiceDate`, `servicePeriodStart`, and `servicePeriodEnd` separately.
4. Record late-arriving events and adjustment lines.
5. Do not force a usage event into a period by `receivedAt` when the provider uses `occurredAt` or another service period.

A request at 23:59 Vietnam time may fall on the previous UTC day. Apply the billing account timezone only when aggregating for invoice matching; never alter the original timestamp.

## 9. Cases Where Application-Side Usage Is Missing

Application usage capture can miss costs in scenarios such as:

- App timeout while the provider continues processing.
- Client closes the connection before streaming finishes.
- Process crashes before persisting usage metadata.
- Retries performed in the SDK, gateway, or provider that the app does not observe individually.
- Async batch jobs where usage results arrive later.
- Fallback or secondary models invoked at the proxy layer.
- Provider charges for input processing even when no final response is returned.
- Embeddings/re-indexing executed by another worker or pipeline.

### How to Reduce Capture Gaps

- Persist the provider request ID and operation start event before calling the provider.
- Record statuses: `started`, `completed`, `failed`, `timed_out`, `usage_pending`.
- Use outbox/event persistence to reduce the risk of losing usage on process crashes.
- Reconcile periodically against the provider usage/billing API.
- Cross-check total usage by SKU/project/time bucket.
- Keep incomplete estimates in `partial` status until data arrives.

Do not assume every timeout is billed or not billed. Provider usage/billing is the authoritative proof.

## 10. Matching Application Events with Provider Records

Attribution accuracy depends on available keys.

| Matching method | Typical confidence | Condition |
|---|---|---|
| Provider request ID | High | Same ID stored in app and provider export |
| Batch/job ID | High to medium | Provider export has batch ID, app keeps item mapping |
| Resource/project tag | Medium | Resources or requests carry stable tags |
| SKU + region + time bucket | Low to medium | May only match in aggregate, cannot identify individual requests |
| Total invoice / total app estimate | Low for attribution | Can only compare totals within the same scope |

Do not force an aggregate billing line onto a list of individual requests. If only project/SKU/day aggregates exist, the proper attribution level is project-level or day-level.

### Matching Confidence

Each match should record:

- `matchMethod`: `provider_request_id`, `batch_id`, `resource_tag`, `aggregate_bucket`, or `manual`.
- `confidence`: `direct`, `strong`, `aggregate`, `weak`, `unmatched`.
- `matchedDimensions`: provider, project, SKU, region, period, unit.
- `unmatchedReason`: missing request ID, unit mismatch, time window mismatch, etc.
- `reviewStatus`: `pending`, `accepted`, `rejected`.

Confidence reflects the strength of the matching evidence, not a statistical probability unless a dedicated calibrated model is used.

## 11. When Can an Invoice Not Be Attributed to Individual Requests?

An invoice line might aggregate 4 million tokens for model X over an entire month. If the provider does not supply request-level usage, the app might have 3.9 million observed tokens. The 100,000-token difference cannot be pinpointed to any specific request.

In this case:

1. Record the usage variance at the SKU/project/billing period scope.
2. Check whether app usage capture is missing provider calls.
3. If showback is needed, allocate the variance using a published policy.
4. Label the allocated portion `allocated`, not `direct actual`.
5. Keep the raw aggregate invoice line intact for auditing.

Allocation policies can be based on observed usage, token share, request count, tenant resource share, or workload units. Choose the policy matching the actual cost driver. Do not use request count for every service if costs depend primarily on tokens, compute, or storage.

## 12. Variance Table: Measuring Meaningful Differences

Within the same scope and currency:

\[
\Delta C = C_{\mathrm{provider}} - C_{\mathrm{application}}
\]

Relative variance:

\[
\mathrm{Variance\%} =
\frac{C_{\mathrm{provider}} - C_{\mathrm{application}}}
{C_{\mathrm{application}}} \times 100\%
\]

If the application estimate is 0, never divide by 0; display the absolute variance and a `not_applicable` status for the percentage.

Do not display only a single total variance. Break it down by:

- Provider/SKU/model/region.
- Usage type and unit.
- Project/tenant if attribution is sufficiently reliable.
- Billing period.
- Variance category.
- Match confidence.

### Quick Classification Examples

| Outcome | Likely cause to check |
|---|---|
| Provider usage > app usage, same rate | Missing events, retries/async, usage semantics |
| Same usage, provider gross > estimate | Rate, tier, minimum fee, or SKU mapping |
| Gross nearly equal, invoice net lower | Discounts/credits |
| Invoice net higher than gross estimate | Taxes, fees, shared resources, or adjustments |
| Monthly total matches but daily totals differ | Timezones, late arrivals, billing cutoffs |
| One project over, another project under | Account/project/tenant mapping or cross-project resources |
## 13. Decomposing Variance into Usage and Rate

When the application and provider share the same unit, scope, and gross basis, the difference can be decomposed:

\[
C_{\mathrm{app}} = Q_{\mathrm{app}} \times P_{\mathrm{app}}
\]

\[
C_{\mathrm{provider}} = Q_{\mathrm{provider}} \times P_{\mathrm{provider}}
\]

One decomposition:

\[
\Delta C =
(Q_{\mathrm{provider}}-Q_{\mathrm{app}})P_{\mathrm{app}}
+Q_{\mathrm{provider}}(P_{\mathrm{provider}}-P_{\mathrm{app}})
\]

The first term is usage variance valued at the app rate; the second term is rate variance over provider quantity. This decomposition is order-dependent. Another ordering may be used, provided it is consistent and documented in the report.

If units, SKUs, or service tiers differ, do not apply the formula directly. Normalize to the same billable unit and scope first. If normalization is impossible, classify it as a mapping/unit variance.

### Example

The application records 10 million input tokens at 2 USD/1M, giving an estimate of 20 USD. The provider records 10.2 million tokens at the same rate:

- Usage variance: (10.2M - 10M) × 2 / 1M = 0.40 USD.
- Rate variance: 0 USD.
- Provider gross: 20.40 USD.

If provider quantity remains 10.2M while the actual rate is 2.10 USD/1M:

- Usage variance: 0.40 USD.
- Rate variance: 10.2M × (2.10 - 2.00) / 1M = 1.02 USD.
- Provider gross: 21.42 USD.

This decomposition clarifies whether to fix usage capture or update the price catalog.

## 14. Separating Gross Usage from Invoice Net

Invoice net typically includes multiple layers:

\[
C_{\mathrm{invoice\ net}} =
C_{\mathrm{gross\ usage}}
- D_{\mathrm{discount}}
- Cr_{\mathrm{credit}}
+ F_{\mathrm{fees}}
+ T_{\mathrm{tax}}
+ A_{\mathrm{adjustments}}
\]

Signs and component names must match the provider's semantics. Some invoices express discounts as negative numbers, while others list them as separate deduction items. Do not add or subtract them a second time if the line amount is already net.

### Invoice Bridge

| Step | Line item | Meaning |
|---|---|---|
| 1 | Application estimated gross | App usage × catalog rate |
| 2 | Usage/rate variance | Difference versus provider gross usage |
| 3 | Provider gross usage | Gross charges per provider |
| 4 | Discounts/credits | SKU/project/account-level reductions |
| 5 | Fees/commitments/minimums | Fixed or commercial charges |
| 6 | Tax/FX | Taxes and currency conversion per invoice |
| 7 | Invoice net | Final amount per invoice definition |

If the invoice includes support subscriptions, reserved capacity, or fixed fees, do not fold them into token rates. Keep them as fixed/shared charges with a separate allocation policy.

## 15. Complete Example: Estimate Differs from Invoice for Multiple Reasons

Suppose the application estimates for a billing period:

| Service | Application usage | Rate | Estimate |
|---|---:|---:|---:|
| Chat input | 12.0M tokens | 2.00 USD / 1M | 24.00 USD |
| Chat output | 1.5M tokens | 8.00 USD / 1M | 12.00 USD |
| Embedding | 2.0M tokens | 0.10 USD / 1M | 0.20 USD |
| Vector query | 80,000 operations | 0.0002 USD | 16.00 USD |
| Tool API | 5,000 calls | 0.001 USD | 5.00 USD |
| **Total** | | | **57.20 USD** |

The provider billing export records:

| Service | Provider usage | Rate | Provider gross |
|---|---:|---:|---:|
| Chat input | 12.3M tokens | 2.00 USD / 1M | 24.60 USD |
| Chat output | 1.55M tokens | 8.00 USD / 1M | 12.40 USD |
| Embedding | 2.0M tokens | 0.10 USD / 1M | 0.20 USD |
| Vector query | 82,000 operations | 0.0002 USD | 16.40 USD |
| Tool API | 5,100 calls | 0.001 USD | 5.10 USD |
| **Total** | | | **58.70 USD** |

The usage/rate variance is 1.50 USD:

- Chat input: +0.60 USD.
- Chat output: +0.40 USD.
- Embedding: 0 USD.
- Vector query: +0.40 USD.
- Tool API: +0.10 USD.

The invoice later states:

| Line item | Amount |
|---|---:|
| Provider gross usage | 58.70 USD |
| Account discount | -2.00 USD |
| Promotional credit | -0.50 USD |
| 10% tax on 56.20 USD | +5.62 USD |
| **Invoice net** | **61.82 USD** |

Bridge:

\[
57.20 + 1.50 - 2.00 - 0.50 + 5.62 = 61.82\ \mathrm{USD}
\]

The application estimate is 4.62 USD lower than the invoice net. Yet only 1.50 USD is usage/rate variance; the remaining 3.12 USD comes from the discount/credit/tax bridge relative to the gross estimate. Do not tweak token pricing to absorb account-level taxes or discounts.

The numbers and unit prices in this example are purely hypothetical to illustrate variance classification; they are not provider pricing.

## 16. Recognizing Invoice Line Categories

Billing exports can contain multiple categories. Normalize categories before calculating:

| Category | Example | Handling |
|---|---|---|
| Usage | Tokens, embeddings, vector queries, API calls | Compare against usage events |
| Fixed subscription | Support plans, reserved capacity, base fees | Shared/fixed cost |
| Discount | Volume discounts, contract discounts | Reduction adjustment |
| Credit | Promotional/committed credits | Credit balance/adjustment |
| Tax | VAT/GST/sales tax | Financial layer |
| Refund/credit memo | Refunds or prior-period adjustments | Referenced adjustment |
| Overage | Quota/commitment overages | Usage or surcharge per contract |
| Unclassified | Unrecognized SKU | Quarantine for review |

Never drop an unfamiliar line simply because it does not map to a model. Any unrecognized charge must appear in reports as `unclassified`/`unattributed` with an assigned owner.

## 17. Safe and Rerunnable Billing Export Ingestion

Billing exports are typically downloaded periodically or received from object storage/APIs. Ingestion must be idempotent so re-importing a file never duplicates costs.

### Ingestion Steps

1. Save the raw file/response into controlled staging.
2. Compute the checksum and record the source document ID.
3. Identify the schema/version of the provider export.
4. Parse and validate currency, period, SKU, unit, quantity, and amount.
5. Normalize to provider billing lines.
6. Deduplicate by provider line ID or a defined composite key.
7. Write new lines and revisions/corrections separately.
8. Send invalid records to quarantine.
9. Write an import report: `rowsRead`, `accepted`, `rejected`, `duplicates`, `corrected`.

### Idempotency Key

Prefer a stable provider line ID. If unavailable, construct a composite key from source document, row identity, account, SKU, period, quantity, and amount according to schema. Never use `amount` alone as a key, since many lines can share the same value.

If a provider sends a revised file replacing an earlier file, detect the document revision and apply replace/correction rules. Do not sum both the old file and the replacement file as two new charges.

### Import Report

~~~yaml
billingImport:
  importId: import-2026-11-a
  provider: provider-a
  documentId: export-2026-11-project-a
  schemaVersion: provider-export-v3
  checksum: sha256:example-checksum
  importedAt: 2026-12-02T03:00:00Z
  counts:
    rowsRead: 1250
    accepted: 1238
    rejected: 4
    duplicates: 8
    corrected: 0
  status: partial
~~~

The checksum and numbers in this example only illustrate the structure. If any rows are rejected, the import status must reflect `partial` instead of reporting `complete`.

## 18. Managing Late-Arriving Usage and Invoice Adjustments

Providers may update usage after a request completes or issue a credit memo in the following period. Therefore, reconciliation needs open states and revisions.

### Suggested Statuses

| Status | Meaning |
|---|---|
| `pending` | Insufficient provider data or invoice |
| `matched` | Usage/amount matches within tolerance |
| `variance_open` | Unclassified variance exists |
| `explained` | Variance has an identified cause and evidence |
| `adjusted` | Adjustment/revision recorded |
| `closed` | Period closed per policy |

Never erase variances once a period is closed. If a provider issues a subsequent adjustment, open a new reconciliation revision linked to the original period.

### Cutoffs and Grace Periods

Set a grace period to wait for usage exports/invoices to settle before closing. For example:

- Daily usage reports: provisionally closed after 48 hours.
- Monthly invoices: closed after the invoice and adjustment window have completed.

These timeframes are only example policies. Choose them based on actual provider latency. Reports generated before the cutoff must carry a `provisional` label.

## 19. Reconciliation Ledger and Audit Trail

A reconciliation item should maintain links to both the estimate and the provider line:

~~~yaml
reconciliationItem:
  reconciliationId: rec-2026-11-model-x
  scope:
    provider: provider-a
    projectId: project-spring-ai
    sku: model-x
    region: global
    period: 2026-11
    usageType: input_token
  application:
    quantity: 12000000
    amountGross: 24.00
    currency: USD
    priceVersion: catalog-2026-11-v1
  provider:
    quantity: 12300000
    amountGross: 24.60
    currency: USD
    sourceLineIds:
      - bill-line-00091
  variance:
    quantity: 300000
    amount: 0.60
    category: usage_variance
  match:
    method: aggregate_bucket
    confidence: aggregate
  status: explained
  explanation: Provider recorded additional usage without request mapping.
  reviewedBy: finance-ops
  reviewedAt: 2026-12-03T09:00:00Z
~~~

This schema is illustrative. Do not include personal data or credentials in `explanation`. Use owner/team aliases and links to an access-controlled document system.

### What the Audit Trail Must Answer

- Who imported and who reviewed?
- Which source data was used?
- Which parser and matching rule versions ran?
- Which rate/calculation version computed the estimate?
- What was the initial variance?
- Which adjustments were added, who approved them, and why?
- Which period was closed, and were there any post-close revisions?

## 20. Tolerances and Variance Thresholds

Not every tiny discrepancy warrants manual investigation. However, tolerances must reflect units, dollar amounts, and risk.

You can define:

- Absolute tolerance: maximum monetary difference.
- Relative tolerance: percentage difference relative to the estimate/provider amount.
- Quantity tolerance: maximum usage delta by unit.
- Timing tolerance: accepting late usage within the grace period.
- Attribution tolerance: minimum match strength required before allocating.

Example policy:

~~~yaml
reconciliationPolicy:
  modelUsage:
    absoluteToleranceUsd: 0.05
    relativeTolerancePercent: 1.0
    quantityTolerancePercent: 0.5
  billingPeriod:
    gracePeriodHours: 48
  attribution:
    allowRequestLevelOnlyWhen:
      - provider_request_id
      - batch_item_mapping
~~~

This policy is illustrative. Do not apply a single small monetary threshold to every tenant/service when volumes and risks differ. For taxes, credits, or fixed fees, use category-specific rules.

### Do Not Use Tolerances to Hide Systemic Bugs

If 5% of provider usage is consistently missing due to unrecorded SDK retries, per-line variances below a small threshold can still accumulate into a large sum. Track daily/periodic trends and unmatched event counts rather than blindly closing every line below tolerance.

## 21. Allocating Shared Costs After Reconciliation

Invoices may include fixed fees, storage, support plans, cluster capacity, or shared observability platforms. These charges are not caused by a single specific request.

Some drivers:

| Shared cost | Appropriate allocation driver |
|---|---|
| Vector storage | GB-month or vectors/tenant |
| Dedicated compute | CPU/GPU hours or reserved capacity share |
| Shared cluster | Query/read/write units or workload share |
| Observability ingest | Span/log bytes or service share |
| Support plan | By project/contract or fixed split |
| Network egress | GB transferred by tenant/service |

Allocations must record the policy version, period, denominator, and source. When a new tenant is added or historical data changes, never silently alter closed periods; create a restatement if policy allows.

### Direct, Matched Aggregate, and Allocated

Keep three attribution types separate:

- `direct`: provider line matched to a request/provider request ID.
- `aggregate`: matched at project/SKU/period level without request-level mapping.
- `allocated`: shared costs distributed by policy.

Do not sum them into one column without labels. A report can show total cost per tenant, provided readers can see how much is direct versus allocated.
## 22. Period-by-Period Reconciliation Workflow

A workflow can run daily as provisional and rerun once the invoice is issued:

1. Select provider account/project and billing period.
2. Wait for provider exports up to the defined cutoff/grace period.
3. Import application usage/cost events and provider billing lines.
4. Normalize dimensions, units, timestamps, and currencies.
5. Match directly by provider request ID/batch ID when present.
6. Match in aggregate by SKU, project, region, usage type, and period.
7. Compare usage quantities first, amounts second.
8. Classify usage/rate/unit/timing/discount/credit/tax/FX/shared variances.
9. Record adjustments and review items exceeding tolerance.
10. Publish provisional or closed reports with source/version metadata.

### Do Not Start with the Invoice Total

Reconcile from the details up to the total:

- Usage quantity by SKU/unit.
- Gross usage amount.
- Commercial adjustments.
- Invoice net and taxes.

If totals disagree, drill down by category. This reduces the risk of a large credit masking missing usage events on a model.

## 23. Pseudocode for Matching and Reconciliation

General workflow example:

~~~text
for each providerBillingLine:
  validate source and normalize dimensions

  directMatches = find application events by providerRequestId

  if directMatches are complete and unique:
    match with confidence DIRECT
  else:
    aggregateMatches = aggregate application events by:
      account, project, sku, region, usageType, unit, billingPeriod

    if dimensions and period are compatible:
      match aggregate with confidence AGGREGATE
    else:
      mark UNMATCHED and record reason

  compare provider quantity with application quantity
  compare gross amount only after unit/rate scope is aligned
  classify variance
  persist reconciliation item and source references
~~~

This is pseudocode. A real system must handle partial matches, a single provider line spanning multiple app events, a single app event split across multiple provider lines, late events, corrections, and duplicate source documents.

### Matching Cardinality

Do not assume the relationship is always one-to-one:

- One app request can produce multiple provider calls.
- One provider batch line can represent multiple items.
- One invoice line can aggregate multiple days or multiple projects.
- One app event can have multiple adjustment lines.

Design a many-to-many matching table when the data sources require it. Store allocated quantities/amounts and allocation rules; the sum of allocations must equal the parent line's quantity/amount within tolerance.

## 24. Data Completeness and Quality Checks

Before finalizing a report, verify:

| Check | Detects |
|---|---|
| Source coverage | Missing files or billing accounts |
| Period coverage | Missing days/hours within the period |
| SKU coverage | New unmapped SKUs |
| Unit consistency | Confused tokens/items/GB/GiB |
| Currency consistency | Summing multiple currencies without conversion |
| Duplicate lines | Repeated imports or revision files double-counted |
| Negative quantities | Credits/refunds misinterpreted as negative usage |
| Missing price | Missing unit rate or amount |
| Unmatched usage | Unpaired app/provider records |
| Unexplained variance | Unclassified deltas |
| Invoice completeness | Missing tax/credit/final invoice lines |

### Negative Amounts Are Not Necessarily Errors

Credit memos, refunds, and adjustments can carry negative amounts. Do not enforce `quantity/amount >= 0` validation across every invoice category. Validate according to billing category and provider semantics.

## 25. Reconciling When Providers Do Not Supply Request-Level Usage

Many services provide only aggregate usage. In that case, the goal is to prove total usage/cost at the right scope rather than fabricating mappings.

For example, the provider supplies only:

- Model X, project A, region global, November: 12.3M input tokens.
- Model X, project A, region global, November: 1.55M output tokens.

The application can aggregate usage over the same dimensions:

- 12.0M input tokens.
- 1.50M output tokens.

You can conclude that app capture missed 0.3M input and 0.05M output tokens in that monthly scope, provided units, semantics, and time windows align. You cannot conclude which specific requests lacked usage.

### Investigating Aggregate Variance

1. Break down by day to pinpoint when divergence started.
2. Break down by model/SKU/region/service tier.
3. Check retries, streaming disconnects, and SDK-level retries.
4. Check worker/background jobs outside HTTP requests.
5. Check provider proxies/gateways or deployment aliases.
6. Check app event persistence and late arrivals.
7. Mark any remainder as `unattributed` if evidence is insufficient.

If request-level chargeback is required, allocate the aggregate variance by policy. The report must state that it is an allocation, not a direct provider match.

## 26. Handling Account-Level Discounts and Commitments

Discounts might not tie to a specific SKU. For example, a provider may apply an account-wide committed-spend discount or issue end-of-month credits.

Separate:

- Public/list rate estimates.
- Contract rates per SKU/service.
- Account-level discounts.
- Commitment fees or unused commitments.
- Credit balances/credit memos.
- Net invoice.

If the contract already provides discounted unit rates, use contract rates in the provider gross estimate and do not subtract the discount again. If the discount appears only on the invoice total, keep it as an account-level adjustment and allocate it separately if the business needs showback.

### Unused Commitments

Committed spend can create a fixed cost even when usage falls below the commitment. Unused commitment is not token usage for any request. Record it as a fixed commercial cost, then allocate it according to project/tenant policy if needed.

## 27. Technical and Financial Reports

The two teams need different views but must rely on the same ledger and source references.

| Technical report | Finance/FinOps report |
|---|---|
| Observed usage vs. provider usage | Invoice gross/net |
| Cost per request/case/run | Actual spend by account/project |
| Cost by model/operation | Cost by SKU/service/region |
| Missing usage events | Unattributed invoice lines |
| Retry/streaming/tool variance | Discounts, credits, taxes, fees |
| Cost per successful task | Budget, commitment, variance to forecast |
| Estimate confidence | Reconciliation status and approval |

### Metrics to Monitor

- Application estimate / provider gross ratio.
- Usage capture coverage by provider/SKU/unit.
- Unmatched billing amount.
- Unpriced usage amount.
- Absolute and relative variance.
- Variance by category.
- Late-arriving usage volume.
- Duplicate/rejected billing rows.
- Ratio of direct / aggregate / allocated costs.
- Days from billing period end to close.

Do not monitor only total variance %. A small percentage on a large account can represent substantial money; a high percentage on a tiny service might simply be rounding or a minimum fee.

## 28. Data Protection and Access Control in Reconciliation

Billing exports can contain account IDs, projects, contract SKUs, negotiated rates, invoice numbers, and sensitive commercial terms.

Principles:

- Only users with FinOps/Finance permissions may read invoices and negotiated rates.
- Engineers can view normalized usage/variances scoped to their projects.
- Do not store API keys, payment credentials, or raw request payloads in the billing ledger.
- Store raw invoices/exports in storage with encryption, access logging, and appropriate retention.
- Separate PII/customer identities from billing identifiers when unnecessary.
- Audit all report exports, adjustments, and period approvals.

Prompts/completions do not belong in reconciliation. Provider request ID, SKU, quantity, time bucket, and cost owner are usually enough to match usage.

## 29. Practice Exercise: Reconciling One Month of Spring AI Usage

Prepare synthetic data:

- Application usage events for chat input/output, embeddings, vector queries, and tool calls.
- Application estimates using a versioned price catalog.
- Provider billing export by project/SKU/region/period.
- An invoice with discounts, credits, taxes, and a fixed fee.
- Several events that timed out, retried, or arrived late.

Steps:

1. Import the raw billing export with checksum and idempotency key.
2. Normalize application usage and provider lines.
3. Match at the request level using provider request ID where available.
4. Match in aggregate by project/SKU/region/unit/period when request IDs are absent.
5. Verify usage quantities before comparing amounts.
6. Calculate gross usage variance and classify usage/rate/unit variances.
7. Build an invoice bridge for discounts, credits, fixed fees, and taxes.
8. Flag unpriced/unmatched/allocated lines.
9. Run the import a second time and verify no duplicates are created.
10. Enter a correction/credit memo and create a reconciliation revision.
11. Close the report provisionally, then close it after the grace period.
12. Export two views: technical (cost per task/model) and financial (invoice by account/SKU).

### Self-Check Questions

**Question 1:** Application estimate is 100 USD, invoice net is 95 USD. Can we conclude the app overestimated by 5 USD?

Not yet. Invoice net may already deduct discounts/credits or exclude an allocated item. Compare application gross to provider gross first, then bridge commercial adjustments.

**Question 2:** The provider billing export only provides usage by SKU/month. Can it be attributed accurately to individual requests?

No. You can only reconcile at aggregate scope; request-level allocation requires a policy and must be labeled `allocated`.

**Question 3:** A request timed out before receiving usage metadata. Can we exclude the request from cost reporting?

No. Record the operation and provider request ID/status, mark usage as `pending`/`partial`, and reconcile against provider usage/billing.

**Question 4:** The invoice has an account-level discount line. Should we subtract the discount evenly from every model call?

Only if the organization defines an allocation policy. The original discount remains an account-level adjustment; the per-request share is `allocated`.

**Question 5:** Should re-importing the same billing export add the amounts again?

No. Ingestion must be idempotent by provider line/document revision; re-importing the same source must never create duplicate charges.

## 30. Pre-Close Reconciliation Checklist

- [ ] Distinguishes application estimates, provider usage exports, billing exports, and invoices.
- [ ] Compares matching account/project, billing period, SKU, region, unit, currency, and gross/net basis.
- [ ] Retains raw source reference, checksum, parser version, and import timestamp.
- [ ] Ingestion is idempotent; duplicates/revisions are detected.
- [ ] Application usage captures provider request ID/call ID when supplied by the source.
- [ ] Late/timeout/streaming/batch usage events have explicit statuses.
- [ ] Provider lines are normalized; missing fields stay `null` rather than guessed.
- [ ] Usage variance is calculated before amount variance.
- [ ] Rate variance is calculated only after unit/scope alignment.
- [ ] Discounts, credits, commitments, fixed fees, taxes, and FX are separated.
- [ ] Shared costs have a defined allocation policy/version/denominator.
- [ ] `direct`, `aggregate`, `allocated`, and `unmatched` are distinguished.
- [ ] Matching confidence reflects evidence quality.
- [ ] Tolerances by amount, quantity, timing, and category are defined.
- [ ] Unpriced/unmatched variances are surfaced, never turned into zero.
- [ ] Corrections/credit memos create revisions without overwriting history.
- [ ] Invoice net is reconciled against the invoice document and period.
- [ ] Provisional and closed reports are distinguished.
- [ ] Audit trail includes actor, source, rule version, explanation, and approval.
- [ ] Technical and financial reports share the same reconciliation source.

### Implementation Reference Resources

- OpenCost Specification: https://opencost.io/docs/specification/
- FinOps Framework: https://www.finops.org/framework/
- FinOps FOCUS Specification: https://focus.finops.org/
- OpenTelemetry GenAI semantic conventions: https://opentelemetry.io/docs/specs/semconv/gen-ai/
- Spring AI Observability: https://docs.spring.io/spring-ai/reference/observability/

**Conclusion:** application estimates help explain costs at the request and pipeline levels; provider billing/invoices confirm usage and monetary amounts at the granularity the provider supports. Reconcile usage first and amounts second; separate gross usage from discounts, credits, taxes, and fixed fees; and match to individual requests only when evidence supports it. For aggregate or shared data, explicitly mark allocations and confidence. This makes cost reports both actionable for engineering and auditable for finance.
