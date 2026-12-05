# Estimating Costs from Usage with Versioned Price Tables

## 1. Why Must Price Tables Be Versioned?

Usage tells you how many resources the application consumed: input tokens, output tokens, cached tokens, number of embedding items, number of tool calls, read units, or GB of storage. Usage by itself does not tell you the monetary amount. To estimate cost, you must match usage against unit prices for the exact provider, model, region, service type, billing unit, and timestamp of occurrence.

A model's price can change over time. The same model name can have different prices by region, deployment, batch mode, priority tier, or token type. Providers can also change how cached input, reasoning tokens, image/audio units, or tiered pricing work. If you apply a single current number to recalculate all historical requests, reports will be distorted.

In the `SPRING_AI_EVALUATION_OBSERVABILITY` module, a versioned price table is the foundation for comparing prompts, models, and pipelines across multiple evaluation runs. The team needs to answer:

- What usage did the request consume?
- Which price was in effect at the time the usage occurred?
- Which price table version was used for the calculation?
- Is the result `actual`, `estimated`, `partial`, or `unknown`?
- When the invoice arrives, did the variance come from usage, price, rounding, FX, or out-of-application charges?

**Usage is measurement data; the price catalog is pricing data; a cost event is a reproducible calculation result.** The three data types must be stored separately and linked by ID/version.

### Learning Outcomes

After this lesson, learners can:

1. Design a price catalog with effective dates, currency, units, and immutable versions.
2. Normalize usage from multiple models/providers into a unified schema.
3. Resolve the right rate for each usage event at its time of occurrence.
4. Calculate token costs, cached-token costs, embedding costs, and non-token costs.
5. Handle batch pricing, tiered pricing, minimum charges, FX, and rounding.
6. Store a snapshot of the applied price/rate to reproduce historical results.
7. Distinguish estimated costs from actual invoices and perform reconciliation.
8. Test missing prices, overlapping effective periods, price changes, and anomalous usage.

## 2. Data Model: Usage, Price, and Cost Events

You should not store only a single `totalCost` field on the request. Separate three layers:

| Layer | Answers the question | Example |
|---|---|---|
| Usage event | How much was consumed? | 2,500 input tokens, 400 output tokens |
| Price record | How much is one unit charged during which period? | 2 USD / 1 million input tokens, effective from date X |
| Cost event | Which rate did this usage apply and what is the amount? | 0.0082 USD, `priceVersion` 2026-11-v2 |

Relationship:

~~~mermaid
flowchart LR
    U["Usage event"] --> R["Rate resolver"]
    P["Versioned price catalog"] --> R
    C["Currency / FX table"] --> R
    R --> CE["Cost event + price snapshot"]
    CE --> L["Cost ledger"]
    I["Provider invoice / billing export"] --> REC["Reconciliation"]
    L --> REC
    REC --> REP["Variance report"]
~~~

Usage events should be immutable once finalized. If a provider sends a usage correction, record an adjustment event or a new revision linked to the original event; do not silently overwrite measurements already used in reports.

Price records also need to be immutable per version. When a provider changes prices, create a new record/version with a new effective date. Cost events store a copy of the applied rate so calculations can be reproduced or audited even after the catalog is updated later.

## 3. Define Billing Units Before Entering Prices

The price unit must match the usage unit exactly. You cannot multiply a token count by a per-request price, or multiply GB-month by current GB without accounting for storage duration.

| Group | Common usage unit | Example unit price |
|---|---|---|
| Chat input/output | token | USD / 1 million tokens |
| Cached input | cached token | USD / 1 million cached tokens |
| Embedding | token, item, request | USD / 1 million tokens or USD / 1,000 items |
| Image | image, pixel bucket, resolution | USD / image or tier |
| Audio | second, minute, audio token | USD / minute or 1 million tokens |
| Reranking | query-document pair, request | USD / 1,000 pairs |
| Tool/API | request, transaction, record | USD / 1,000 calls |
| Vector database | read/write unit, operation | USD / 1 million units |
| Storage | GB-month, GiB-hour | USD / GB-month |
| Compute | vCPU-hour, GPU-hour, node-hour | USD / hour |
| Data transfer | GB transferred | USD / GB |

The catalog must store normalized units and conversion factors if a provider uses a different unit. For example, if a provider reports usage in bytes while pricing is in decimal GB or binary GiB, explicitly record the conversion rule.

### Distinguish Tokens from Requests

A `ChatModel` request can contain many tokens. An embedding request can contain many inputs. A batch API request can contain hundreds of items. If the provider bills by token/item, do not use the HTTP request count as the billable quantity.

Conversely, if an API charges a fixed fee per request plus a token fee, create two separate charge components so the request fee is not missed.

## 4. What Fields Should a Price Catalog Have?

A well-formed rate record should include:

| Field | Meaning |
|---|---|
| `priceVersion` | Catalog version or release batch |
| `provider` | Provider/partner |
| `product` | Service, e.g., `chat`, `embedding`, `rerank`, `vector DB` |
| `sku` | Service code or deployment SKU |
| `model` | Model/deployment alias if the rate depends on the model |
| `region` | Applicable region |
| `serviceTier` | `standard`, `batch`, `priority`, or contract tier |
| `usageType` | `input`, `output`, `cached input`, `image`, `audio`, `request`, etc. |
| `unit` | Billing unit |
| `unitSize` | Denominator of the rate, e.g., 1,000,000 tokens |
| `unitPrice` | Price for `unitSize` |
| `currency` | ISO 4217 code, e.g., `USD` |
| `effectiveFrom` | Start timestamp of validity |
| `effectiveTo` | End timestamp of validity, exclusive |
| `source` | Supporting URL/contract/billing document |
| `recordedAt` | Timestamp when the catalog recorded the rate |
| `status` | `draft`, `approved`, `active`, `retired` |

The fields `provider`, `product`, `sku`, `model`, `region`, `serviceTier`, `usageType`, `unit`, and the effective period define the scope of a rate. Do not look up rates by model name alone.

### Example Price Record

~~~yaml
priceVersion: provider-a-2026-11-v2
rateId: chat-model-x-input-usd
provider: provider-a
product: chat
sku: model-x
model: model-x
region: global
serviceTier: standard
usageType: input_token
unit: token
unitSize: 1000000
unitPrice: 2.00
currency: USD
effectiveFrom: 2026-11-01T00:00:00Z
effectiveTo: null
recordedAt: 2026-11-03T09:30:00Z
source: https://provider.example/pricing
status: approved
~~~

The URL in the example is just a placeholder illustrating the schema. A production catalog must point to the actual pricing page, contract, or billing documentation verified by an authorized owner.

## 5. Version and Effective Time Are Two Different Concepts

`priceVersion` identifies which catalog snapshot was published. `effectiveFrom`/`effectiveTo` specifies the time range of usage to which a rate applies. `recordedAt` records when the system learned about that rate.

For example:

| Price version | Effective period | Recorded at |
|---|---|---|
| `catalog-2026-10` | Oct 1 until before Nov 15 | Oct 1 |
| `catalog-2026-11-a` | Nov 15 until before Dec 1 | Nov 17 |
| `catalog-2026-11-b` | Dec 1 onward | Nov 28 |

If a rate takes effect on Nov 15 but the team only logs the announcement on Nov 17, usage from Nov 16 still needs the Nov 15 effective rate once the catalog is updated. `recordedAt` supports auditing "what the system knew at the time"; `effectiveFrom` selects the price for usage.

### Two Approaches to Historical Reporting

- **As-billed/as-known:** retain cost events as calculated under the catalog applied at processing time; do not automatically alter past results.
- **Restated:** recalculate history based on a rate correction or approved pricing policy; create a new report/revision and state the reason explicitly.

Do not silently modify historical costs when a provider updates prices or the catalog is amended. Past reports must remain reproducible.

## 6. Deterministic Rate Resolution Rules

When a usage event arrives, the resolver must find the exact rate:

1. Normalize `provider` and SKU/`model` aliases.
2. Identify the operation/product and usage type.
3. Identify `region`, `serviceTier`, `currency`, and billing unit.
4. Use the usage event's `occurredAt` to filter the effective period.
5. Select the rate with the most specific scope among valid candidates.
6. If multiple rates tie in specificity, report ambiguity; do not pick randomly.
7. Save `rateId`, `priceVersion`, unit price, and currency snapshot on the cost event.

### Specificity Example

Suppose the catalog contains:

- A general rate for model X across all regions.
- A specific rate for model X in region `eu`.
- A specific rate for model X, region `eu`, service tier `batch`.

A usage event for model X + `eu` + `batch` must select the rate with the fullest scope if the catalog policy defines specificity that way. Never rely on record ordering in a file or database query.

### When No Rate Is Found

If no valid rate exists:

- Record the complete usage event.
- Set the cost status to `unpriced` or `unknown`.
- Log exactly which dimension is missing or mismatched.
- Raise an alert to update the catalog.
- Never substitute a price of 0, because that turns "price unknown" into "free."

## 7. Handling Effective Periods and Overlapping Rates

Use half-open intervals: `effectiveFrom <= occurredAt < effectiveTo`. `effectiveTo = null` means no end date yet.

For the same scope (`provider`, `sku`, `region`, `tier`, `usageType`, `unit`), two active records must not have overlapping effective periods unless an explicit tier/contract rule defines it.

Invalid example:

| Rate | From | To |
|---|---|---|
| R1 | Nov 1 00:00Z | Nov 20 00:00Z |
| R2 | Nov 15 00:00Z | Dec 1 00:00Z |

Usage on Nov 17 could match both rates. The resolver must not pick by `updatedAt` or the newest record. Catalog validation must block overlaps before publishing.

### Mid-Month Price Changes

If a provider changes a rate on Nov 15:

- Usage with `occurredAt` before the effective timestamp uses the old rate.
- Usage from the effective timestamp onward uses the new rate.
- Late-arriving usage events still use their actual occurrence timestamp if that timestamp is trustworthy.
- If the invoice uses a different cutoff, reconciliation records the variance and its verification source.

## 8. Normalizing Usage Events Across Providers

Providers may use different field names. Normalize to an internal schema, while retaining the raw provider response reference for auditing when permitted.

Example:

~~~yaml
usageEvent:
  usageEventId: use-000123
  occurredAt: 2026-11-27T10:15:30Z
  receivedAt: 2026-11-27T10:15:31Z
  owner:
    requestId: req-000456
    runId: eval-run-2026-11-27-a
    caseId: rag-return-014
    attemptId: 1
  operation:
    type: chat_generation
    callId: model-call-02
  resource:
    provider: provider-a
    sku: model-x
    model: model-x
    region: global
    serviceTier: standard
  usage:
    inputTokens: 2500
    outputTokens: 500
    cachedInputTokens: 300
    unit: token
  source:
    kind: response_metadata
    providerRequestId: vendor-req-abc
~~~

This schema is illustrative. If a provider reports cached tokens as included within total input tokens, normalize `inputTokens` to uncached input or retain both `inputTokensTotal` and `cachedInputTokens` with explicit semantics. Do not guess semantics from field names.

### Attributes You Must Not Drop

- `occurredAt`: when the usage actually occurred.
- `receivedAt`: when the application received the usage.
- `providerRequestId`: for provider reconciliation if available.
- `operationType` and `callId`: to separate individual calls within a request.
- `usageUnit`: to avoid mixing tokens with items or requests.
- `usageSource`: response metadata, provider usage API, invoice, or estimate.
- `completeness`: `complete`, `partial`, `missing`, or `corrected`.

Do not record API keys, authorization headers, raw prompts, or tool payloads in usage events.

## 9. Normalizing Token Usage with Correct Semantics

Token fields should be clearly defined:

| Field | Meaning |
|---|---|
| `inputTokensTotal` | Total input tokens per provider definition |
| `cachedInputTokens` | Input portion billed at the cached rate |
| `uncachedInputTokens` | Input tokens billed at the standard input rate |
| `outputTokens` | Output tokens per provider definition |
| `reasoningTokens` | Reasoning tokens if reported and billed separately by the provider |
| `totalTokens` | Total per provider semantics; not necessarily the sum of billable buckets |

If `inputTokensTotal` includes cached input:

\[
T_{\mathrm{uncached}} =
\max(0, T_{\mathrm{input,total}} - T_{\mathrm{cached}})
\]

If the provider already reports `uncachedInputTokens` separately, use that value directly and verify total consistency. Do not subtract cached tokens twice.

Some providers include reasoning tokens inside output tokens, while others report them separately. Add a separate charge component only when the provider's price table actually bills it separately; if reasoning is already covered by the output rate, adding it separately will double-count.

### Validity Checks

- Usage must never be negative.
- Cached tokens must not exceed input total if semantics specify cached is a subset.
- Total tokens must match the provider's rule; do not force every provider into the same formula.
- Missing token usage must be `null`/`partial`, never defaulted to 0.
- A retry response with its own provider request ID requires its own usage event.

## 10. Pricing Input, Output, and Cached Tokens

Assume the price catalog quotes USD per one million tokens:

\[
C_{\mathrm{chat}} =
\frac{
T_{\mathrm{uncached}}P_{\mathrm{input}} +
T_{\mathrm{cached}}P_{\mathrm{cached}} +
T_{\mathrm{output}}P_{\mathrm{output}}
}{1{,}000{,}000}
\]

If a provider has no separate cached rate, follow the policy documented in the catalog (typically cached is billed as regular input or does not apply); do not guess.

Hypothetical example:

| Bucket | Usage | Rate / 1M tokens | Cost |
|---|---:|---:|---:|
| Uncached input | 2,200 | 2.00 USD | 0.004400 USD |
| Cached input | 300 | 0.50 USD | 0.000150 USD |
| Output | 500 | 8.00 USD | 0.004000 USD |
| **Total** | | | **0.008550 USD** |

The unit prices above are purely hypothetical for illustration. In practice, rates must come from an approved, sourced catalog.

## 11. Model Calls, Retries, and Streaming

Every model call requires a separate usage event. A single request may:

- Call a model for classification/routing.
- Call a model to generate a tool call.
- Call a model again after a tool result.
- Retry due to a timeout/rate limit.
- Call a fallback model after an error.

Total request cost is the sum of charge components across every provider call made, including failed calls if the provider charges for them. If the provider does not bill for requests rejected before inference, usage/invoice reconciliation will confirm it.

With streaming, usage may appear only in the terminal chunk or final response metadata. If the client disconnects before receiving usage, the event may stay in `partial` status even though the provider processed part or all of the request. When a provider usage endpoint or billing export is available, reconciliation can fill in the figures.

Do not generate the final usage event from a client-side token counter if the provider supplies official usage. Client-side estimation should only be recorded separately as an estimate and never overwrite provider usage.

## 12. Example Catalog with Multiple Price Types

A model can have multiple rate records under the same price version:

~~~yaml
priceVersion: provider-a-2026-11-v2
currency: USD
rates:
  - rateId: model-x-input-standard
    sku: model-x
    serviceTier: standard
    usageType: input_token
    unit: token
    unitSize: 1000000
    unitPrice: 2.00
    effectiveFrom: 2026-11-01T00:00:00Z
    effectiveTo: null
  - rateId: model-x-output-standard
    sku: model-x
    serviceTier: standard
    usageType: output_token
    unit: token
    unitSize: 1000000
    unitPrice: 8.00
    effectiveFrom: 2026-11-01T00:00:00Z
    effectiveTo: null
  - rateId: model-x-input-batch
    sku: model-x
    serviceTier: batch
    usageType: input_token
    unit: token
    unitSize: 1000000
    unitPrice: 1.00
    effectiveFrom: 2026-11-01T00:00:00Z
    effectiveTo: null
~~~

This catalog only illustrates the structure. A production catalog needs the remaining scope fields, price source, approvals, region, and overlap validation.

## 13. Tiered Pricing

Some services apply different rates based on total usage within a billing period:

| Monthly usage range | Hypothetical rate |
|---|---:|
| 0–1 million units | 1.00 USD / 1,000 units |
| Over 1–10 million units | 0.80 USD / 1,000 units |
| Over 10 million units | 0.60 USD / 1,000 units |

There are two common tier types:

- **Graduated/marginal:** each slice of usage falling inside a tier pays that tier's rate.
- **Volume:** all usage in the period pays the rate of the highest tier reached.

You cannot pick a formula without reading the pricing terms. The catalog must store `tierMode`, thresholds, reset period, scope (account/project/tenant), and timezone/cutoff.

Graduated example with 1.5 million units:

\[
C = 1{,}000{,}000 \times \frac{1.00}{1000}
+ 500{,}000 \times \frac{0.80}{1000}
= 1{,}400\ \mathrm{USD}
\]

With volume pricing, the calculation can differ completely. Do not guess from a multi-row price table; confirm the billing terms.

## 14. Batch Pricing, Commitments, and Discounts

Batch pricing can be lower than standard pricing, but it typically carries different SLA/processing-time guarantees. The catalog must distinguish service tiers and eligibility criteria.

Discounts/commitments can be applied at:

- Unit price before calculation.
- Invoice total after usage.
- Credit balances or committed spend.
- Periodic volume tiers.
- Contract-specific project discounts.

Do not subtract an overall discount from each individual request if the provider only applies it at the invoice level. Store:

- Gross usage cost.
- Discount/credit/commitment adjustment.
- Net billed cost.

This allows analyzing technical cost using the list rates and financial cost using actual amounts paid.

## 15. Embedding, Image, and Audio Pricing

Do not assume every model API bills by text token.

### Embedding

Embedding providers may bill by input tokens, number of items, or batch. Rates must specify the embedding model, dimensions if they affect billing, region, and service tier.

### Image

Image usage can depend on image count, resolution, patches/tiles, or provider-defined image tokens. Do not convert pixels to text tokens using an arbitrary factor.

### Audio

Audio can be billed by seconds/minutes, audio tokens, input/output modality, or transcription characters. Separate speech-to-text, audio understanding, and text-to-speech when rates differ.

### Video/Realtime

Realtime/video may involve multiple stream units and modality buckets. Use the provider's usage report and define dedicated rate types. If usage mapping is not ready yet, mark as `unpriced`/`partial` instead of assuming everything fits in chat tokens.

## 16. Pricing Tools, Vector Databases, and Compute

Not all usage is token-based. Infrastructure services typically bill by their own units and may have minimums, tiers, or capacity reservations.

| Service | Usage to collect | Common calculation |
|---|---|---|
| Tool/API | request count, records, transactions, billable operations | quantity × unit price |
| Vector DB query | read units, query units, compute time | units × rate or capacity-hour |
| Vector DB write | write units, vectors inserted/updated | units × rate |
| Vector storage | average GB/GiB over time | GB-month × rate |
| App compute | vCPU-hours, memory GB-hours | resource-hours × rate |
| GPU inference | GPU seconds/hours, accelerator type | GPU-hours × rate |
| Network | GB egress, inter-zone transfer | GB × route rate |
| Telemetry | spans/log GB ingested, retention GB-days | ingest/storage units × rate |

### Storage Must Account for Duration

If pricing is USD/GB-month and usage is measured in GB-hours, convert according to the provider's rule:

\[
C_{\mathrm{storage}} =
\frac{\mathrm{GB\ hours}}{\mathrm{hours\ in\ billing\ month}}
\times P_{\mathrm{GB-month}}
\]

Do not always assume 720 hours if the provider uses the actual days in the month or average daily storage. The catalog must document the official calculation method.

### Tool Subscriptions and Minimum Charges

If a tool/API has a monthly subscription or minimum spend, that portion is a fixed/shared cost. Do not allocate all of it onto individual requests as if the provider billed per call. Report separately:

- Fixed subscription/committed capacity.
- Variable usage cost.
- Overage cost.
- Credit/discount adjustment.

## 17. Currency, FX, and Conversion Timing

A system may receive invoices in USD, EUR, or VND, while management dashboards show a single reporting currency. Do not convert currencies at usage ingestion time and discard the original amount.

Store:

- Original amount.
- Original currency.
- FX rate.
- FX source/provider.
- FX effective timestamp or fixing date.
- Reporting currency.
- Converted amount.

Example:

| Field | Illustrative value |
|---|---|
| Original amount | 12.50 |
| Original currency | USD |
| FX rate | 25,000 VND / USD |
| FX date | 2026-11-27 |
| Reporting currency | VND |
| Converted amount | 312,500 VND |

The FX rate above is purely hypothetical. In financial reporting, use an FX source and conversion-date policy approved by the organization. You might use transaction date, invoice date, or month-end rate; the choice must be consistent and documented.

Do not use today's exchange rate to recalculate all historical transactions if the goal is actual historical spend. If you need a normalized comparison at current FX, create a separate view and preserve the original amount.

## 18. Rounding, Precision, and Minimum Charges

Token costs can be tiny. If you round every call to two decimal places, thousands of small calls can all round down to 0.

Recommendations:

- Store usage as exact integers or decimals matching the provider.
- Store unit prices as decimals; never use binary floating point for money calculations.
- Compute costs at sufficiently high precision (e.g., 8–12 decimal places depending on currency/scale).
- Round only at reporting/invoice boundaries according to policy.
- Keep unrounded and rounded amounts separately when needed for reconciliation.
- Record the rounding mode and currency scale.

### Example

A single call costs 0.000004 USD. If each call is rounded to cents, the result is 0.00 USD. A thousand calls would sum to 0.00 USD if adding rounded values, whereas the exact sum is 0.004 USD.

Therefore:

1. Compute each cost event at high precision.
2. Sum events by period/cost owner.
3. Round the aggregate according to reporting policy.
4. Reconcile against the invoice, where the provider may apply different rounding or minimums.

If a provider imposes a minimum charge, fixed request fee, or minimum billable unit, encode it as a separate charge component. Do not artificially clamp minimum usage to one token if the contract bills per request.

## 19. Taxes, Credits, and Invoice Adjustments

List prices do not always equal the amount payable. An invoice can include:

- Tax/VAT/GST.
- Credits or promotional balances.
- Contractual discounts.
- Commitments/annual reservations.
- Overages.
- Currency conversion fees.
- Minimum spend or support plans.
- Post-period usage adjustments.

Keep three layers separate:

| Layer | Meaning |
|---|---|
| Gross usage cost | Usage × list/contract rate |
| Commercial adjustments | Discounts, credits, commitments, minimums, surcharges |
| Invoice total | Net amount + taxes/fees per invoice |

Do not allocate taxes or discounts per request without an accounting policy. You can allocate them proportionally by gross usage share for showback, provided it is clearly labeled as allocated financial cost.

## 20. Designing an Immutable Price Catalog with an Approval Workflow

The price catalog is operational data that directly impacts financial reporting. Manage it as a versioned artifact:

1. Collect the official pricing source or contract.
2. Normalize `provider`, `SKU`, `unit`, `currency`, and scope.
3. Record the effective period and recorded timestamp.
4. Validate schema, overlaps, missing dimensions, and tier rules.
5. Have technical/finance owners review.
6. Publish an immutable version.
7. Ensure the resolver reads only catalog versions in `approved`/`active` status.
8. Record `priceVersion`/`rateId` on every cost event.

### Recommended Lifecycle

~~~mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Validated
    Validated --> Approved
    Validated --> Draft: Validation failed
    Approved --> Active: Effective date reached
    Active --> Retired: Replaced by new version
    Retired --> [*]
~~~

Never edit an already published version directly. If an error is discovered, create a correction version or an adjustment event linked to the original version.

### Permissions

- The person entering prices should not necessarily have permission to publish.
- Approvers verify the source, unit, currency, and effective dates.
- The resolver reads only approved versions.
- Every change must record the audit actor, timestamp, reason, and source.
- Exported reports must record the catalog version used.

## 21. Ensuring the Resolver Selects the Right Rate

The resolver must not be a SQL query picking the first row. It needs to verify scope, effective time, unit, and status.

Pseudocode:

~~~text
resolve(usageEvent):
  validate usageEvent dimensions and unit
  candidates = catalog rates where:
    status is approved or active
    provider/product/sku match
    usageType and unit match
    region/tier match exact or allowed wildcard
    effectiveFrom <= occurredAt
    effectiveTo is null or occurredAt < effectiveTo

  if candidates is empty:
    return UNPRICED

  sort candidates by explicit specificity policy

  if top candidates have equal specificity:
    return AMBIGUOUS_RATE

  return selected rate with catalog version snapshot
~~~

### Wildcards Must Be Explicitly Defined

The catalog may allow `region = global` or `tier = any`. However, a wildcard does not automatically always carry the lowest priority if a contract specifies an override. Define precedence in policy—for example, exact region before `global`; exact tier before `standard` fallback; contract SKU before public SKU.

If two records share equal specificity, the resolver must fail with an ambiguity error. Do not pick the record with a larger ID or newer `createdAt` just to "keep it running."

## 22. Computing Costs with Decimal Arithmetic and Storing Rate Snapshots

In Java, use `BigDecimal` for monetary calculations. Avoid `double`/`float` because decimal fractions like `0.1` cannot always be represented accurately in binary floating point.

Example:

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;

record TokenUsage(
        long uncachedInput,
        long cachedInput,
        long output) {}

record TokenRates(
        BigDecimal inputPerMillion,
        BigDecimal cachedPerMillion,
        BigDecimal outputPerMillion) {}

BigDecimal tokenCost(TokenUsage usage, TokenRates rates) {
    BigDecimal million = new BigDecimal("1000000");

    BigDecimal input = BigDecimal.valueOf(usage.uncachedInput())
            .multiply(rates.inputPerMillion());
    BigDecimal cached = BigDecimal.valueOf(usage.cachedInput())
            .multiply(rates.cachedPerMillion());
    BigDecimal output = BigDecimal.valueOf(usage.output())
            .multiply(rates.outputPerMillion());

    return input.add(cached).add(output).divide(million, 12, RoundingMode.HALF_EVEN);
}
~~~

This snippet is a simplified example. Production code also needs to validate usage, null rates, currency consistency, effective periods, provider semantics, pricing tiers, and minimum charges. Never replace a missing rate with `BigDecimal.ZERO`.

### What Should a Cost Event Snapshot Contain?

~~~yaml
costEvent:
  costEventId: cost-000123
  usageEventId: use-000123
  calculationVersion: cost-engine-2.1.0
  priceVersion: provider-a-2026-11-v2
  rateSnapshots:
    - rateId: model-x-input-standard
      usageType: input_token
      quantity: 2200
      unit: token
      unitSize: 1000000
      unitPrice: 2.00
      currency: USD
      amountUnrounded: 0.004400000000
  total:
    amountUnrounded: 0.008550000000
    currency: USD
    amountRounded: 0.00855
  status: estimated
~~~

Snapshots make costs reproducible without guessing the catalog version from the current time. You can store `rateId` alongside the applied fields for independent auditing.

## 23. Storing the Price Catalog and Data Constraints

In a relational database, a simple model might include:

| Table | Contents |
|---|---|
| `price_catalog_version` | version, status, `createdAt`, `approvedAt`, source batch |
| `price_rate` | scope, unit, rate, currency, `effectiveFrom`/`to` |
| `usage_event` | owner, operation, provider resource, usage dimensions |
| `cost_event` | calculation status, total, currency, engine version |
| `cost_component` | rate snapshot, quantity, unit price, amount |
| `fx_rate` | base/quote currency, rate, source, effective date |
| `invoice_line` | provider invoice reference, SKU, quantity, amount |
| `reconciliation_item` | linked usage/cost/invoice, variance, reason |

Recommended constraints:

- Unique key for `rateId` within a catalog version.
- Foreign keys from `cost_component` to `usage_event` and the rate/catalog snapshot.
- Check constraints for `usage >= 0` and `unitSize > 0`.
- Currency conforming to ISO 4217 codes.
- Valid effective interval: `from < to` when `to` is non-null.
- No overlapping rates for the same scope per policy.
- No publishing versions that are not validated/approved.

A simple unique index is not always sufficient to prevent temporal overlaps. You may need an exclusion constraint if the database supports range types, or a validation transaction before publishing to ensure two concurrent writers cannot introduce an overlap.

## 24. Estimate Status and Cost Confidence

Not every cost event has complete usage and pricing. Express completeness explicitly:

| Status | Meaning | Included in official total? |
|---|---|---|
| `actual` | Reconciled against invoice/provider billing | Yes, per reporting policy |
| `estimated` | Complete usage and sourced rate, not yet invoiced | Optional, must be labeled estimate |
| `partial` | Only some components could be calculated | Must not be presented as a complete total |
| `unpriced` | Usage exists, no matching rate found | No; display missing amount |
| `unknown` | Missing usage or undetermined semantics | No |
| `corrected` | Adjustment/revision supersedes prior event | Depends on selected revision |

### Coverage Matters More Than a Pretty Total

For example, an estimated cost is 0.10 USD, but only 70% of components are priced. The report must show:

- Priced coverage: 70% by event count, usage, or defined spend basis.
- Unpriced components: vector DB, tool API.
- Estimated components: chat usage.
- Actual components: reconciled invoice usage.

Do not cite a coverage percentage without defining the denominator. Coverage by event count differs from coverage by usage or expected spend.

## 25. Reconciliation with Provider Billing

The cost engine produces per-request estimates; the provider invoice is usually the authoritative source for billed amounts. Reconciliation surfaces discrepancies.

Process:

1. Import billing export/invoice lines into staging.
2. Normalize provider SKU, project, region, service tier, unit, period, and currency.
3. Match the usage ledger by provider request ID if supplied by the provider.
4. Without a request ID, match by SKU/region/time bucket/project.
5. Compare usage quantities and gross amounts.
6. Classify variances.
7. Record adjustment events; do not alter original usage events.
8. Publish a reconciliation report per invoice period.

### Variance Categories

| Variance | Possible causes |
|---|---|
| Usage variance | Missing streaming usage, retries, async calls, provider-side processing |
| Rate variance | Different effective rate, contract discount, tier |
| Unit variance | Token vs item, GB vs GiB, request fee |
| FX variance | Different date/exchange rate |
| Rounding variance | Per-line or per-invoice precision/rounding |
| Tax/fee variance | VAT, surcharges, support plans |
| Timing variance | End-of-period usage billed in a different invoice period |
| Unattributed variance | Usage without request mapping or unrecognized SKU |

### Reconciliation Example

| Item | Cost engine | Invoice | Variance |
|---|---:|---:|---:|
| Model usage | 120.00 USD | 121.20 USD | +1.20 USD |
| Embedding | 10.00 USD | 10.00 USD | 0 |
| Tool API | 5.00 USD | 5.50 USD | +0.50 USD |
| **Total** | **135.00 USD** | **136.70 USD** | **+1.70 USD** |

Hypothetical figures. Investigate model variance for cached tokens, retries, tier/region, price effective dates, and rounding. Tool variance may stem from timed-out requests that the provider still billed or from minimum billing charges.

## 26. Updating Prices Without Breaking History

When a provider announces new prices:

1. Create a new price catalog version.
2. Leave the old version and its effective period untouched.
3. Enter the new rates with their source and effective date.
4. Check for overlaps and gaps.
5. Review before/after differences.
6. Approve and then publish.
7. Route usage with `occurredAt` inside the new effective period to the new version.
8. Do not modify finalized cost events; if restatement is required, create a new revision.

### Reporting Before and After a Price Change

A dashboard can display:

- Actual/estimated cost at the rate active when usage occurred.
- Normalized cost if all usage were priced using the latest catalog.
- Delta caused by usage changes.
- Delta caused by price changes.

These two views answer different questions. Actual historical cost serves finance; normalized cost helps compare technical efficiency across rate changes.

## 27. Preventing Common Pricing Mistakes

| Mistake | Consequence | Control |
|---|---|---|
| Applying current rate to historical usage | Wrong periodic costs | Effective periods and price snapshots |
| Looking up by model name only | Wrong region/tier/deployment | Full scope matching |
| Double-counting cached tokens | Overestimation | Normalize subset semantics |
| Adding reasoning tokens to output when already included | Double-counting | Follow billing semantics |
| Turning missing rates into 0 | Underestimation | `unpriced` status and alerts |
| Rounding each call too early | Understated total cost | High precision, round at reporting boundary |
| Using `float`/`double` | Decimal precision errors | `BigDecimal`/decimal arithmetic |
| Wrong tiered pricing mode | Wrong invoice total | Store `graduated`/`volume` terms |
| Arbitrarily allocating invoice discounts | Inaccurate chargeback | Separate gross, adjustment, and net |
| Using current FX for historical transactions | Wrong reporting | Store FX source/date/rate |
| Silently repricing history | Unauditable reports | Immutable versions and restatements |
| Defaulting missing usage to 0 | Masks missing data | Explicit completeness/status |

## 28. Testing the Price Catalog and Cost Resolver

Do not test only the happy-path formula. Monetary errors most commonly arise in rate selection, effective time bounds, units, tiers, and rounding.

### Test Matrix

| Case | Input | Expected result |
|---|---|---|
| Exact scope | Matching model/region/tier | Selects exact specific rate |
| Global fallback | No region-specific rate | Selects `global` if policy permits |
| Effective boundary | `occurredAt` equals `effectiveFrom` | New rate takes effect |
| Exclusive end | `occurredAt` equals `effectiveTo` | Old rate is no longer used |
| Overlap | Two active rates for same scope | Publish fails or resolver flags ambiguity |
| Gap | No rate at usage timestamp | `unpriced` |
| Unknown model | Uncataloged SKU | `unpriced`, never cost 0 |
| Cached subset | Cached is part of input total | Subtracted exactly once |
| Negative usage | Negative token count | Validation fails |
| Tiered graduated | Usage crosses multiple tiers | Each slice priced at its tier rate |
| Tiered volume | Reaches a tier threshold | Applies exact volume policy |
| Currency | USD usage, VND reporting | FX source/date persisted |
| Rounding | Many tiny events | Summed at high precision before rounding |
| Retry | Multiple provider request IDs | Each attempt is a separate usage event |
| Correction | Provider sends revised usage | Adjustment/revision linked to original event |

### Unit Test for BigDecimal Formula

~~~java
@Test
void calculatesTokenBucketsWithoutRoundingEachCall() {
    TokenUsage usage = new TokenUsage(2200, 300, 500);
    TokenRates rates = new TokenRates(
            new BigDecimal("2.00"),
            new BigDecimal("0.50"),
            new BigDecimal("8.00"));

    BigDecimal cost = tokenCost(usage, rates);

    assertThat(cost).isEqualByComparingTo("0.008550000000");
}
~~~

This test illustrates the formula for three buckets. Production tests must also cover provider usage adapters, price resolvers, tier calculations, FX, and invoice reconciliation.

## 29. Complete Example: Pricing a Multi-Operation Request

Suppose a request in an evaluation run executes:

1. Query embedding: 40 tokens.
2. Vector query: 1 operation.
3. Initial `ChatModel` call: 1,800 uncached input, 200 cached input, 120 output tokens.
4. Read-only tool: 1 billable API call.
5. Follow-up `ChatModel` call: 2,200 uncached input, 300 output tokens.
6. Judge call: 1,500 input, 200 output tokens.

Assume an illustrative price catalog:

| Rate | Hypothetical unit price |
|---|---:|
| Chat uncached input | 2.00 USD / 1M tokens |
| Chat cached input | 0.50 USD / 1M tokens |
| Chat output | 8.00 USD / 1M tokens |
| Query embedding | 0.10 USD / 1M tokens |
| Judge input | 1.00 USD / 1M tokens |
| Judge output | 4.00 USD / 1M tokens |
| Vector query | 0.0002 USD / operation |
| Tool API | 0.001 USD / call |

Chat generation:

\[
C_{\mathrm{chat}} =
\frac{(1800+2200)\times2 + 200\times0.5 + (120+300)\times8}
{1{,}000{,}000}
= 0.01146\ \mathrm{USD}
\]

Query embedding:

\[
C_{\mathrm{embedding}} = 40 \times 0.10 / 1{,}000{,}000
= 0.000004\ \mathrm{USD}
\]

Judge:

\[
C_{\mathrm{judge}} =
(1500\times1 + 200\times4)/1{,}000{,}000
= 0.0023\ \mathrm{USD}
\]

Vector query + tool:

\[
C_{\mathrm{non-token}} = 0.0002 + 0.001 = 0.0012\ \mathrm{USD}
\]

Total priced portion:

\[
C_{\mathrm{priced}} = 0.01146 + 0.000004 + 0.0023 + 0.0012
= 0.014964\ \mathrm{USD}
\]

The total above may still be `estimated` until reconciled with an invoice. Document-ingest allocation, infrastructure, observability, and taxes are excluded from this example; clearly indicate what is uncalculated.

## 30. Practice Exercise: Building a Versioned Price Catalog

Build a small catalog for a Spring AI pipeline consisting of a chat model, an embedding model, a vector store, and a tool API.

1. Create an initial version with official pricing/contract sources and effective dates.
2. Create separate rate records for input, output, cached input, and embedding.
3. Create request/unit rates for vector queries and the tool API.
4. Normalize usage events from response metadata/providers.
5. Implement a resolver supporting exact scope, global fallback, and effective periods.
6. Generate cost events containing rate snapshots and calculation versions.
7. Aggregate costs by request, case, and evaluation run.
8. Create a new catalog version with a mid-period rate change.
9. Replay usage events before and after the price change timestamp and verify the right rates are chosen.
10. Introduce an overlapping rate and verify catalog validation rejects it.
11. Introduce an unpriced SKU and verify status is `unpriced`, not zero.
12. Import a simulated invoice and record reconciliation variances.
13. Export an actual/estimated/partial report with coverage.

### Self-Check Questions

**Question 1:** A usage event occurred on Nov 14, while the new price was entered into the catalog on Nov 17 with an effective date of Nov 15. Which rate should be chosen?

If the notice and effective date are verified as valid, usage on Nov 14 still uses the old rate. Usage from Nov 15 onward uses the new rate, even though the catalog entry was only recorded on Nov 17.

**Question 2:** No rate is found for an SKU. Should we record a cost of 0 so dashboards are not blank?

No. Record `unpriced`/`unknown` and report coverage; zero means confirmed free.

**Question 3:** Cached input tokens are already included in total input. What must be done before calculating?

Isolate uncached input by subtracting cached exactly once, or use the separately reported bucket semantics from the provider.

**Question 4:** A provider applies a volume tier across the entire month's usage. Can each request be priced using graduated marginal rates?

No. Calculate according to volume pricing terms, and allocate adjustments after the billing period closes if needed.

**Question 5:** Why must a cost event store `priceVersion` and a rate snapshot?

To reproduce monetary amounts, audit the applied rate, and protect historical reports when the catalog changes.

## 31. Pre-Publish Checklist for a Price Table

- [ ] Has an official pricing source/contract and a verifier.
- [ ] Provider, product, SKU/model, region, and service tier are normalized.
- [ ] Usage type, unit, and unit size match usage data.
- [ ] Currency is stored in ISO 4217 format.
- [ ] Effective periods use explicit timezones and unambiguous intervals.
- [ ] No overlapping rates exist within the same scope unless defined by tier/contract policy.
- [ ] Graduated and volume pricing are distinguished.
- [ ] Cached/reasoning/image/audio token semantics are confirmed.
- [ ] Minimum charges, request fees, discounts, commitments, and taxes are separated into the proper layers.
- [ ] Resolver implements deterministic specificity/wildcard precedence rules.
- [ ] Missing rates resolve to `unpriced`, never zero.
- [ ] Cost engine uses decimal arithmetic and a documented rounding policy.
- [ ] FX includes source, effective date, and original amount.
- [ ] Cost events snapshot `priceVersion`, `rateId`, and `calculationVersion`.
- [ ] Catalog versions are validated, reviewed, and approved before becoming active.
- [ ] History is never overwritten when a provider changes prices.
- [ ] Unit tests cover boundaries, overlaps, gaps, tiers, cached usage, and retries.
- [ ] Reconciliation exists against provider billing/invoices.
- [ ] Reports distinguish `actual`, `estimated`, `partial`, `unpriced`, and `unknown`.

### Official Documentation for Reference

- Spring AI Chat Models: https://docs.spring.io/spring-ai/reference/api/chatmodel.html
- Spring AI Embeddings: https://docs.spring.io/spring-ai/reference/api/embeddings.html
- Spring AI Observability: https://docs.spring.io/spring-ai/reference/observability/
- OpenTelemetry GenAI semantic conventions: https://opentelemetry.io/docs/specs/gen-ai/
- Java BigDecimal API: https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/math/BigDecimal.html

**Conclusion:** a cost estimate is only trustworthy when usage semantics, rate scope, effective time, currency, and rounding rules are all explicit. Keep the catalog immutable per version, snapshot rates on every cost event, and reconcile against invoices. That way, the team can explain why a request or evaluation run incurred a given cost, compare history fairly, and update prices without losing auditability.
