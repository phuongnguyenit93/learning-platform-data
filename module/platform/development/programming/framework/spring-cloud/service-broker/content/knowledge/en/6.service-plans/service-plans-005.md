# Separating Pricing Metadata from the Actual Billing Mechanism

In a service broker following the Open Service Broker API (OSB API), a service plan describes a service variant that users can select, while pricing metadata helps the platform display cost information for the plan. These two parts are related but serve different purposes. Metadata such as `metadata.costs` is published informational data in the catalog; it does not measure usage, generate receivables, or replace a billing system.

With `SPRING_CLOUD_SERVICE_BROKER`, keep a clear boundary between the catalog, pricing policy, usage metering, and invoicing. The catalog shows which plans exist and how display pricing may look. The billing system must determine which customer is charged, under which rules, what usage data is accepted, which price is effective at the time usage occurs, and whether the charge has been recorded.

## 1. Three Concepts to Distinguish

### Service Plan

A plan defines a service offering tier, typically tied to a resource configuration or feature set. For example, a PostgreSQL `standard` plan might bound CPU, memory, storage capacity, connection count, or backup policy. The plan ID is sent back by the platform during provision and update operations so the broker knows which configuration to apply.

A plan answers the question: *what type of service and configuration does the customer receive?* A plan does not necessarily define the full manner in which the customer is billed. The same plan may have different prices depending on contract, region, time period, promotional program, or account.

### Pricing Metadata

Plan metadata can contain `costs` to describe reference pricing per unit. For example: 15 USD per instance per month or 0.02 USD per GB-hour. The platform can use this data to display pricing or help users compare plans.

Metadata answers the question: *how should users be informed of costs when browsing the catalog?* It is descriptive information published alongside the catalog, not a payment order or a billing calculation result.

### Actual Billing Mechanism

Billing is the process of determining and recording the amount a customer owes. This process may include usage metering, applying effective price tables, recurring or consumption-based charging, applying discounts and taxes, rounding, invoicing, and payment reconciliation.

Billing answers the question: *which account owes how much for a specific period or usage event?* This process requires its own data and rules, usually residing in a billing or metering service.

| Component | Purpose | Example |
|---|---|---|
| Plan | Describes the service tier and configuration | PostgreSQL Standard, 2 vCPU, 8 GB RAM |
| `metadata.costs` | Presents reference pricing in the catalog | 15 USD/instance/month |
| Price rule | Rule used to calculate charges | 15 USD/month plus 0.02 USD/GB-hour |
| Metering | Records usage quantities | Instance ran 720 hours, used 300 GB-hour |
| Rating | Converts usage into monetary charges | 15 + 6 = 21 USD before tax |
| Invoice | Aggregates payable charges | Tenant's monthly invoice |

Do not use a single data field to represent all of these concepts at once. Separating them allows changing how pricing is presented without corrupting billing history, while enabling billing policy updates without changing service IDs or plan IDs.

## 2. What Is `metadata.costs` in a Service Plan Used For?

In the OSB API catalog, a plan can have `metadata` containing supplementary details. Some platforms interpret the `costs` attribute to display costs. Each cost item typically describes an `amount` by currency and a `unit` indicating what unit the rate applies to.

Illustrative example:

```json
{
  "id": "plan-postgresql-standard-v1",
  "name": "standard",
  "description": "PostgreSQL for medium-load applications",
  "free": false,
  "metadata": {
    "displayName": "Standard",
    "bullets": [
      "2 vCPU and 8 GB RAM",
      "Daily backups",
      "Supports service binding"
    ],
    "costs": [
      {
        "amount": {
          "usd": 15.00
        },
        "unit": "service instance per month"
      },
      {
        "amount": {
          "usd": 0.02
        },
        "unit": "GB-hour of storage"
      }
    ]
  }
}
```

In this example, the catalog presents two cost components: a fixed monthly fee per instance and a reference rate per GB-hour of storage. Exact rendering depends on the platform consuming the catalog. One platform may render the cost items, while another may only show the plan name and description or ignore extended metadata.

Key points to remember:

- `costs` is descriptive metadata, not an OSB API billing endpoint.
- `amount` represents the monetary amount in the declared currency code; `unit` explains the pricing basis.
- `unit` should be clear to users, such as `per instance per month`, `GB-hour`, or `1 million requests`.
- If there are multiple cost components, each component needs its own unit to avoid accidentally summing incompatible quantities.
- Metadata can be cached together with the catalog. Therefore, do not treat it as a dynamic pricing source or account-personalized data.

Field names and structure must adhere to the OSB API version published by the broker. Additional keys in `metadata` may be custom conventions; do not assume every platform interprets them identically.

## 3. Why Metadata Cannot Replace Billing

A price entry in the catalog lacks enough information to compute the final charge. For instance, a rate of `0.02 USD/GB-hour` does not tell you how many GB-hours the customer used, which tenant owns the usage, which time window applies, whether a free tier covers part of it, or which price schedule was effective at the time of usage.

Metadata also fails to capture operational scenarios:

- Customers may have custom contracts or tenant-specific discounts.
- Pricing may vary by deployment region, resource type, or peak hours.
- A service may charge a one-time setup fee, a recurring maintenance fee, and a usage-based fee.
- Usage may fall within a free allowance before billing begins.
- Tiered rates may change once total consumption crosses a threshold.
- Taxes, settlement currency, exchange rates, and rounding rules may depend on billing address or contract.
- An instance may be created or deleted mid-cycle, requiring a prorating policy.
- Usage events may arrive late, be retried, or require post-reconciliation adjustments.

The catalog is not the place to store these decisions. Relying on `metadata.costs` as the sole source for invoicing leaves the system without price history, usage records, or handling for edge cases.

## 4. Architecture Separating Catalog, Pricing, Metering, and Billing

An architecture can be divided into the following components:

```mermaid
flowchart TD
    U[User / OSB Platform] -->|Read catalog| C[Service Broker Catalog]
    C -->|ServiceDefinition, Plan, metadata.costs| U
    U -->|Provision / Update / Deprovision| B[Broker API and business logic]
    B --> I[(Instances and broker state)]
    B --> P[Provider Adapter]
    P --> R[Service Resources]
    R --> M[Metering Collector]
    B --> M
    M --> E[(Usage Events)]
    PR[Pricing Service / Price Rules] --> RT[Rating Engine]
    E --> RT
    RT --> L[(Rated Charges)]
    L --> INV[Invoice Service]
    INV --> PAY[Payment / Receivables]
    PR -->|Selected published pricing| C
```

The catalog and pricing service can share a plan definition source, but they have distinct responsibilities. The catalog produces the public description for the platform. The pricing service holds effective rules and can select prices by tenant, contract, region, or time. The metering collector gathers usage. The rating engine applies price rules to usage. The invoice service aggregates charges into invoices.

A small deployment may keep these components within the same application or the same database. Even so, preserve clear data boundaries and interfaces so services can be extracted later without rewriting business logic.

## 5. Designing a Separate Pricing Data Source

Instead of reading prices directly from the catalog to calculate bills, the broker or billing system should maintain a separate pricing model. For example, a price rule may include:

| Attribute | Meaning |
|---|---|
| `priceRuleId` | Unique identifier of the price rule |
| `serviceId`, `planId` | Plan or service to which the rule applies |
| `billingMetric` | Chargeable quantity such as instance-hour, GB-hour, or request count |
| `amount` | Unit price for one unit |
| `currency` | Currency code |
| `billingPeriod` | Billing cycle if recurring |
| `effectiveFrom`, `effectiveTo` | Time window during which the rule is effective |
| `tenantScope` / `contractId` | Customer or contract scope if applicable |
| `tierPolicy` | Tier calculation rule if pricing depends on consumption level |
| `roundingPolicy` | Precision and rounding rules |

A simple Java type can represent a basic price rule as follows:

```java
import java.math.BigDecimal;
import java.time.Instant;

public record PriceRule(
        String id,
        String serviceId,
        String planId,
        String metric,
        BigDecimal unitPrice,
        String currency,
        Instant effectiveFrom,
        Instant effectiveTo) {
}
```

This is an illustrative model. Real systems may also require tenant, contract, tier, tax, period, version, and approval status. Use `BigDecimal` for money instead of `float` or `double` to avoid binary floating-point rounding errors in decimal arithmetic. Standardize scale and rounding mode at the rating or invoice boundary.

Price rules should be managed by version and effective window. When prices change, create a new rule with `effectiveFrom` instead of overwriting the old unit price. That way, the system can recalculate or audit prior-period invoices using the exact price in effect when the usage occurred.

## 6. Measuring Consumption with Metering

In a usage-based model, billing needs to know the actual amount of resources consumed. The metering collector can gather data from providers, monitoring systems, resource controllers, or broker lifecycle events.

A usage event typically requires fields such as:

- `eventId`: unique identifier to prevent duplicate recording.
- `tenantId` or `accountId`: the chargeable party, sourced from an authoritative identity provider.
- `serviceInstanceId`: the instance generating usage.
- `metric`: the type of quantity measured, e.g., `storage_gb_hour` or `request_count`.
- `quantity`: usage amount and corresponding unit.
- `measuredAt` or measurement interval: the timestamp or period the usage belongs to.
- `source` and `sourceVersion`: origin and data schema version to support reconciliation.

Example JSON event:

```json
{
  "eventId": "usage-2026-11-27-000184",
  "tenantId": "tenant-42",
  "serviceInstanceId": "instance-9a21",
  "serviceId": "managed-postgresql",
  "planId": "plan-postgresql-standard-v1",
  "metric": "storage_gb_hour",
  "quantity": 300.0,
  "unit": "GB-hour",
  "measuredAt": "2026-11-27T10:00:00Z",
  "source": "provider-metering"
}
```

Usage events should not contain credentials or user data unnecessary for billing. Before recording, verify that the tenant and instance exist, the instance belongs to that tenant, and the metric is valid for the corresponding service/plan.

### Preventing Duplicates and Handling Late Data

Metering systems frequently receive duplicate events due to retries or at-least-once delivery. `eventId` needs a unique constraint or equivalent idempotency mechanism so an event is recorded only once. If a source sends the same event ID with a different payload, detect the conflict and route it to an inspection workflow.

Usage may arrive late or be adjusted after reconciliation. Store the measurement timestamp separately from the ingestion timestamp. Period-closing policies must specify the data wait window, how adjustments are recorded, and how credits/debits are issued when discrepancies occur.

## 7. Rating: Converting Usage into Charges

The rating engine takes validated usage, selects the price rule effective at the usage timestamp, and computes a rated charge. For a simple pricing model:

\[
\text{Charge} = \text{Quantity} \times \text{Unit Price}
\]

For example, if a customer uses 300 GB-hour and the applicable rate is 0.02 USD/GB-hour:

\[
300 \times 0.02 = 6.00\text{ USD}
\]

If the plan also has a fixed fee of 15 USD/instance/month, the pre-tax charge for the month can be 21 USD. This result holds only when the instance runs for the full period with no free allowance, discounts, prorating, or other adjustments.

Illustrative code for a basic calculation:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;

public class RatingCalculator {

    public BigDecimal calculate(
            BigDecimal quantity,
            BigDecimal unitPrice) {
        return quantity.multiply(unitPrice)
                .setScale(2, RoundingMode.HALF_UP);
    }
}
```

In a real system, never let a simple unit-price multiplication function determine the entire receivable amount. Rating must pick the right price rule by tenant, plan, metric, region, timestamp, and contract; apply tiers, free allowances, discounts, taxes, or prorating according to policy; and persist the result alongside source references for auditability.

A rated charge should reference the usage event or usage interval, price rule ID and version, unit, quantity, unit price, currency, calculated amount, and billing period. This data explains why a charge appears on an invoice.

## 8. Common Pricing Models and How to Present Them in the Catalog

| Pricing Model | Example | How to Represent in Metadata |
|---|---|---|
| Fixed recurring fee | 15 USD per instance per month | One cost item with a clear unit |
| One-time fee | 5 USD on instance creation | State clearly in unit that it is a one-time setup fee |
| Usage-based | 0.02 USD per GB-hour | One cost item for the corresponding metric and unit |
| Request-based | 0.10 USD per million requests | Clearly state the unit and multiplier |
| Hybrid | Instance fee plus storage and request fees | Multiple cost items, each with its own unit |
| Tiered | 0.02 USD for first 100 GB-hour, another rate above | Metadata can show starting rate; explain tiers in separate pricing docs |
| Contract-based | Rates vary by tenant or commitment | Publish appropriate general info; pull personalized pricing from pricing service |

Metadata works best for pricing details that can be stated concisely and remain relatively stable. If pricing depends on many conditions, do not try to cram the entire formula into `unit` or custom metadata keys. You can publish a base rate or direct users to pricing documentation while letting the pricing service determine the actual amount.

If the platform does not support displaying `costs`, users still need pricing information through an admin UI, documentation, or an appropriate sales flow. You cannot assume every OSB platform interprets metadata the same way.

## 9. Relationship Between `free`, Cost Metadata, and Billing Policy

A plan can have a `free` field to declare a free plan under the catalog contract. This field and `metadata.costs` must stay consistent with actual pricing policy. However, `free` does not replace authorization, quota, or billing checks.

Examples:

- Free trial plan: `free` may be `true`; pricing policy must clearly define free limits and overage terms.
- Fixed-fee plan: `free` is `false`; metadata can show the recurring fee and billing records periodic charges.
- Plan with free base allocation and overage charges: catalog must clearly describe the free terms; metering and rating must apply the free threshold.
- Contract-priced plan: catalog may omit a universal price; the pricing service pulls the tenant's contract to compute charges.

Specifically, do not set `free: true` simply because the catalog lacks `costs`. Missing price metadata does not prove a service is free. Conversely, if a plan is advertised as free while billing still levies a base fee, the UI and invoices will contradict each other. Define the pricing policy first before deciding how to publish it.

## 10. Price Changes and Plan Lifecycle Management

Plan IDs are typically stored by the platform alongside the service instance. When changing prices, decide whether the new price applies to new instances, existing instances, or both. Do not edit a unit price in shared configuration and accidentally alter billing calculations for prior periods.

A controlled strategy includes:

1. Create a new versioned price rule with a clear effective start timestamp.
2. Keep the old price rule intact to rate usage from prior periods.
3. Define the policy for existing customers: grandfathering (keeping old prices), migrating after notice, or requiring customer acceptance.
4. Update `metadata.costs` if published pricing changes, while synchronizing effective dates and explanatory documentation.
5. If changing plan configuration rather than only pricing, evaluate creating a new plan ID or versioning mechanism to avoid misinterpreting existing instances.
6. Reconcile open invoices and late-arriving usage across the price-change boundary.

For example, storage pricing rises from 0.02 to 0.025 USD/GB-hour starting on the first of next month. Usage prior to the effective timestamp must be rated at the old price; usage after that timestamp at the new price. If an event arrives late, rating must rely on `measuredAt` and the effective-time policy, rather than blindly using the current price at ingestion time.

The catalog may be cached by the platform. Therefore, updating metadata does not guarantee every UI displays new prices immediately. Billing must still use the effective price rules in its own system rather than relying on whatever catalog copy the platform has cached.

## 11. Integrating with a Spring Service Broker

In a Spring application, keep `CatalogService` focused on returning the catalog. Pricing and invoicing logic should live in separate business services with clear interfaces.

```java
public interface CatalogPricingView {
    List<PlanCostView> costsFor(String serviceId, String planId);
}

public interface PricingService {
    PriceRule findApplicableRule(
            String tenantId,
            String serviceId,
            String planId,
            String metric,
            Instant measuredAt);
}

public interface MeteringService {
    void recordUsage(UsageEvent event);
}

public interface RatingService {
    RatedCharge rate(UsageEvent event);
}
```

`CatalogPricingView` only provides curated data for display in the catalog. `PricingService` locates billing rules. `MeteringService` ingests usage. `RatingService` computes charges. The interfaces above are illustrative application design, not APIs provided out of the box by Spring Cloud Open Service Broker.

A `CatalogService` implementation may pull pricing presentation info from `CatalogPricingView`, but should not invoke rating on every catalog request. The catalog must respond quickly, reliably, and without side effects. Reading the catalog must never record usage or generate charges.

When provisioning succeeds, the broker can emit a lifecycle event so the metering system knows the instance has started running. Upon deprovisioning, the system records the end timestamp to stop billing according to policy. Lifecycle events and usage measurements should be persisted with identifiers, timestamps, and safe retry handling.

## 12. Security and Integrity of Billing Data

Billing is financial data and requires strict controls:

- Accept usage only from authenticated sources; do not trust client-submitted quantities if the client is not authorized to report measurements.
- Bind usage to tenants and instances using authoritative ownership data.
- Store unique event IDs to prevent duplicate recording and keep original payloads for reconciliation when needed.
- Restrict permissions to edit price rules; write audit logs for price creation, approval, activation, and retirement.
- Do not overwrite finalized rated charges or closed invoices. Represent adjustments using credits/debits or linked adjustment records.
- Protect contract data and tenant-specific pricing; do not expose personalized prices in the public catalog.
- Use transactions or the outbox pattern when coordinating instance state changes with billing event emission.
- Maintain reconciliation mechanisms comparing broker-recorded usage against provider figures.

In particular, deprovisioning and billing may run in two separate systems. If the broker has deleted an instance but the termination event fails to reach metering, the system may continue charging. Conversely, if billing stops before resources are actually reclaimed, customers may consume unbilled resources outside policy. Define billing start and stop timestamps consistently.

## 13. Testing Metadata and Billing Independently

Maintain separate test suites for published catalog information and billing mechanics.

**Catalog metadata tests:**

- `costs` has clear `amount` and `unit`.
- Currency codes are supported and amount formats are valid.
- Each cost item describes a consistent unit.
- `free` matches published policy.
- Metadata contains no credentials or private pricing of another tenant.
- Catalog returns the valid OSB API structure and triggers no billing side effects.

**Pricing and rating tests:**

- Selects the right price rule by service, plan, tenant, metric, and timestamp.
- Duplicate event IDs do not create a second rated charge.
- Late-arriving usage is rated using measurement time and effective price rules.
- Fixed fees, usage-based fees, free thresholds, and tiers compute accurately.
- Currency, scale, and rounding are consistent.
- Price changes do not alter closed invoices or usage from prior periods.
- Usage from one tenant cannot be attributed to another tenant's instance.

Unit test example for basic price calculation:

```java
class RatingCalculatorTest {

    private final RatingCalculator calculator = new RatingCalculator();

    @Test
    void multipliesUsageByUnitPrice() {
        BigDecimal charge = calculator.calculate(
                new BigDecimal("300"),
                new BigDecimal("0.02"));

        assertThat(charge).isEqualByComparingTo("6.00");
    }
}
```

The test above only verifies multiplication and basic rounding rules. Production systems require additional integration tests covering usage persistence, transactions, retries, price rule selection, rated charge creation, and invoice aggregation.

## 14. Common Mistakes

**Using `metadata.costs` as the billing source:** the catalog may be cached, lacks usage data, and ignores tenant contracts. Use a pricing service and metering data as inputs to rating.

**Treating a plan without `costs` as free:** missing display info does not mean zero cost. Free policy must be defined explicitly in price rules and the `free` field.

**Publishing prices without units:** an amount of `0.02` is meaningless if users do not know whether it is per GB, GB-hour, or million requests. Every cost item must state its unit clearly.

**Overwriting old prices:** destroys the ability to recalculate or explain historical invoices. Version price rules and manage effective windows.

**Publishing personalized prices in the shared catalog:** can leak tenant contract terms. Publish only general rates; fetch custom prices from the pricing service after account authentication.

**Failing to deduplicate usage events:** retries can double-charge customers. Use unique event IDs, constraints, and idempotent processing.

**Assuming the platform UI displays all metadata:** platforms handle metadata differently. Provide dedicated pricing documentation and UIs when detailed explanations are needed.

## 15. Implementation Sequence for a Service Broker

When implementing pricing for a broker, follow this sequence:

1. Define which resource configurations and features a plan describes; do not mix billing rules into plan identifiers.
2. Select pricing info stable enough to publish in `metadata.costs`, including amount, currency, and unit.
3. Design separate price rules with tenant/contract scopes and effective windows.
4. Establish metering sources for each metric, event ID, timestamp, and unit of measure.
5. Build rating to pick price rules and produce auditable charges.
6. Build invoicing or integrate with receivables/payment systems according to the product's financial workflow.
7. Synchronize provision/deprovision events with billing start/end timestamps.
8. Test consistency across `free`, published metadata, price rules, usage, and invoices.
9. Manage price changes via versions and effective dates; retain history for reconciliation.

By cleanly separating pricing metadata from metering, rating, and billing, the catalog can present clear information to the platform while the financial system bills accurately based on usage, contracts, and effective price schedules. This organization lets the broker evolve catalog presentation without distorting accrued charges or customer invoices.
