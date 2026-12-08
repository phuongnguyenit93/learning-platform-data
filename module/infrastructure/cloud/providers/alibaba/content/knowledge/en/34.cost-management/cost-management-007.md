# Comparing Usage Commitments Against Demand and Load Volatility

## 1. The Cost Management Problem in an Alibaba Cloud System

In the **CLOUD_PROVIDERS_ALIBABA** module, learners build and operate applications on Alibaba Cloud across accounts, RAM, VPC, ECS, OSS, databases, containers, serverless, events, monitoring, and cost control. A Java/Spring Boot system may run continuously on ECS or ACK, yet instance counts vary hourly due to Auto Scaling, campaigns, batch jobs, test environments, and maintenance windows.

If resources are always bought flexibly via **Pay-as-you-go**, operations typically pay higher unit prices than commitment options. Conversely, buying excessive **Subscriptions**, **Reserved Instances (RIs)**, or **Savings Plans** means paying for unused commitments anyway. Thus the real question is not *which plan advertises the steepest discount*, but **what demand level persists reliably over the commitment term, what demand needs flexibility, and how to respond when load surges or plunges**.

This lesson belongs to the **Cost Management** chapter and develops these capabilities:

1. Distinguish **prepaying for resources**, **hourly spend commitments**, **spec-based discount commitments**, **resource quota packages**, and **paying per actual use**.
2. Read workload profiles by **hour, day, week, seasonality, region, instance family, and billing item**, never deciding from average load alone.
3. Compare Pay-as-you-go, Subscription, Savings Plans, RIs, resource plans, and Spot across cost, adjustability, and risk.
4. Calculate **break-even, coverage, utilization, overage, and wasted commitment**, and simulate load swings.
5. Layer **steady baseline + growth + peaks + interruptible tasks** across matching purchasing tiers.
6. Verify plans using **Expenses and Costs, Cost Analysis, Savings Plan reports, Budget Management, and cost allocation tags**.
7. Write a commitment purchase proposal with assumptions, approval criteria, budget caps, and review schedules.

**Scope:** all monetary amounts in examples are **hypothetical rates for learning calculations**, not current Alibaba Cloud quotes. Verify actual prices, discount percentages, eligible resource types, regions, quotas, taxes, and payment methods against the live console/pricing pages before buying.

## 2. Separating Financial Commitments from Demand and Capacity

### 2.1. Commitment Carries at Least Three Meanings

| Concept | What Is Committed? | What Is Not Automatically Guaranteed |
| --- | --- | --- |
| **Subscription ECS** | Prepaid for a specific **instance/spec** and term | Does not automatically refund or lower spend if workloads stop mid-term; extra fees may remain |
| **Savings Plan** | Paying a fixed **hourly spend commitment** for discounts on eligible bills | **Does not provision instances, does not reserve capacity**, and does not shrink when workloads shrink |
| **Reserved Instance (RI)** | Purchasing discount rights for matching **ECS Pay-as-you-go** over a term | **Regional RI does not reserve capacity**; only **Zonal RI** includes capacity reservation |
| **Resource plan** | Prepaying a **usage quota/package** for a specific billing item | Does not span all services; may expire or forfeit unused quota |
| **Pay-as-you-go** | Paying upon consumption per billing rules | No default commitment discount or guaranteed lower unit rate |
| **Spot ECS** | Consuming spare capacity at fluctuating prices | No runtime continuity guarantee; instances can be reclaimed |

The name "Reserved Instance" can mislead: **regional RIs** are primarily billing discount instruments; **zonal RIs** add **capacity reservation**. A **Savings Plan** is neither an ECS VM nor a license "attached" to one machine; it is a discount layer applied across **eligible bills**.

### 2.2. Consumption Units Differ from Performance Units

To evaluate costs, separate:

- **Business demand:** requests/second, transactions/minute, jobs/hour, bytes transferred, object count, stored volume.
- **Technical demand:** ECS/ECI counts, instance types, vCPU/GB RAM, disk GiB, bandwidth, regions/zones.
- **Billing units:** instance-hours/seconds, GiB-months, requests, GB transferred, provisioned IOPS, or other billing items.
- **Commitment units:** USD/hour for Savings Plans, RI counts normalized to capacity, Subscription terms, GB/requests in resource plans.

You cannot directly jump from "40% average CPU" to cutting 60% of instances. Check **CPU peaks, RAM, throughput, latency, concurrency, availability zones, minimum replicas, quotas, and stateful architecture**.

## 3. Measuring Real Demand Instead of Relying on One Average

### 3.1. Building an Hourly Workload Profile

An inventory should capture:

| Data Dimension | Collection Source | Why Needed |
| --- | --- | --- |
| Account, region, zone, resource group | Resource inventory, ECS/ACK/ECI console | Check Savings Plan/RI scope and workload location |
| Instance ID, instance type/family, OS | ECS billing/instance details | Identify bills eligible for discounts |
| Billing method and item | Detailed bills in Expenses and Costs | Avoid mixing compute with ineligible disks/network |
| Usage hours / instance-hours | Detailed bills, Auto Scaling history | Measure actual hourly consumption |
| CPU, memory, p95 latency, connections | CloudMonitor/ARMS and app metrics | Check whether cutting resources breaches SLOs |
| Peaks, business events, batch schedules | 15-minute / hourly time series | Distinguish steady load from spikes |
| Tags like `env`, `team`, `service` | Enabled cost allocation tags | Assign accountability and inspect workload spend |
| Existing RIs/Savings Plans | Savings Plan/RI Overview & utilization reports | Avoid double-buying coverage for already-covered demand |

Sample at least **one sufficiently representative business cycle**—often several weeks/months plus recent campaigns—while explicitly noting what the dataset **excludes**. For example, 30 ordinary days miss year-end shopping peaks, whereas one promo week does not represent the other 11 months.

### 3.2. Inspect the Distribution, Not Just the Mean

Suppose a system needs identical ECS instances across the day:

| Time Window | Duration | Active ECS | Meaning |
| --- | ---: | ---: | --- |
| Off-peak | 8 hours | 6 | Daily demand floor |
| Normal | 12 hours | 10 | Steady business-hour/customer baseline |
| Peak | 4 hours | 20 | Covered via Auto Scaling burst |
| **Total** | **24 hours** | **10.33 average instances** | **248 instance-hours**, not 10.33 running every hour |

The average **10.33** hides when 20 instances are needed or when only 6 run. Committing to 12 instances around the clock leaves **8 hours every day using only 6 instances**, turning unused commitment into pure cost.

### 3.3. Useful Summary Statistics

| Statistic | Question Answered | How to Use |
| --- | --- | --- |
| **Minimum** | Lowest observed demand? | Reference point; do not treat outage lows as baseline |
| **P10** | Load threshold met or exceeded 90% of hours? | Conservative baseline candidate after filtering bad data |
| **P50** | Typical hourly consumption? | Useful for budgeting, not necessarily safe for full commitment |
| **P90/P95/P99** | Common and rare peaks? | Keep on Pay-as-you-go, autoscaling, and capacity checks |
| **Coefficient of variation** | How wide are swings relative to mean? | Compare relative stability across workloads |
| **Hourly eligible spend** | How much bill qualifies for Savings Plan offset? | Size financial commitments rather than counting raw VMs |
| **Coverage/utilization** | How much is discounted vs. wasted? | Post-purchase validation |

Baseline selection must respect **SLO minimum capacity**. An API needing 3 replicas across three zones for node fault tolerance cannot commit below 3 instances just because CPU is low.

## 4. Purchasing Options on Alibaba Cloud

### 4.1. Pay-as-you-go

ECS Pay-as-you-go fits **uncertain, fluctuating, staging, dev, batch, campaign, and temporary burst** needs. Simple single-item cost model:

~~~text
Cost_PAYG = sum across periods of [usage_in_period × PAYG_unit_price]
~~~

Real ECS billing involves **billing cycles, minimum release durations on certain types**, and separate rules for disks, images, EIPs, bandwidth, and snapshots. **Stopping an instance does not stop all fees**; ECS economical mode has eligibility rules and storage/EIP/snapshots can keep billing.

Pros: full flexibility to scale in/release when demand drops. Cons: higher unit compute price than well-matched commitments. Budgets must account for **sustained peaks**, not just brief bursts.

### 4.2. Subscription

**Subscription ECS** prepays for a fixed term and specification, fitting servers **running continuously with stable specs**. Changing types, billing methods, or canceling carries specific refund rules; **never assume prorated refunds are available in every scenario**.

When reading subscription bills, separate prepaid items from remaining Pay-as-you-go items like snapshots, EIP/NAT, pay-by-traffic bandwidth, or cloud disk performance bursts. An instance subscription **does not eliminate all system charges**.

### 4.3. Savings Plans: Spend Commitments Instead of Instance Locks

**Savings Plans** discount eligible Pay-as-you-go bills over a commitment term. Buyers pick an hourly **USD/hour** spend level and pay via **All Upfront / Partial Upfront / No Upfront** where supported:

- **All Upfront:** pay 100% upfront, typically giving the best rate at higher upfront capital outlay.
- **Partial Upfront:** pay part upfront and the rest hourly; total cost follows pricing tables.
- **No Upfront:** pay hourly over the term subject to account eligibility; still a **binding commitment**.

For **ECS compute Savings Plans**, current docs offer **1-year or 3-year** terms scoped to specific instance families and regions. **General-purpose Savings Plans** offer broader flexibility across regions and families and can cover additional billing items per the eligible list. Separate Savings Plans exist for Transit Router or AI models; **never assume an ECS Savings Plan discounts all Alibaba Cloud products**.

**Core mechanic:** if an hour lacks enough discounted eligible consumption to exhaust the commitment, **the unused remainder does not roll over** while full commitment still bills. Usage beyond scope or commitment capacity bills at Pay-as-you-go or other applicable discounts.

### 4.4. Reserved Instances (RIs)

RIs discount **vCPU/RAM compute for matching Pay-as-you-go ECS**, excluding Spot; most disks and networking are uncovered, with exceptions like Windows images on applicable RI types. Two main forms:

- **Regional RI:** matches within a chosen region, with cross-zone flexibility and instance-size normalization within supported families; **does not** reserve capacity.
- **Zonal RI:** bound to a **specific zone and instance type**, providing **capacity reservation**; less flexible if workloads move across zones/regions.

Teams needing **guaranteed capacity in one zone** with stable specs should evaluate zonal RIs. For workloads shifting regions, families, or accounts, examine **General-purpose Savings Plans** and cross-account sharing under enterprise finance settings. Alibaba Cloud currently recommends evaluating Savings Plans first due to greater flexibility in most cases.

### 4.5. Resource Plans and Spot

**Resource plans** prepay **usage quotas** such as OSS storage, CDN data transfer, or Storage Capacity Units (SCUs) for supported items. They expire and generally do not roll over unused quota; verify **billing item, region, deduction rules, term, and quota mechanics** before buying.

**Spot ECS** uses spare capacity with fluctuating prices and preemption risk. Per Spot docs, reclamation typically sends a **roughly 5-minute** notice for checkpointing/stopping; never rely solely on that window to protect critical stateful data. Spot suits **idempotent, checkpointable, retryable/movable** batches, not sole capacity for P0 systems.

## 5. Comparison by Workload Characteristics

| Model | Cost Advantage | Constraint / Commitment | Flexibility | Typical Workloads |
| --- | --- | --- | --- | --- |
| Pay-as-you-go | Zero long-term commitment when released (per release/item rules) | No long-term lock-in | High | Campaigns, dev, spikes |
| Subscription | Lower unit price than PAYG for steady usage | Fixed spec/resource + prepaid term | Low to moderate | Static 24/7 servers |
| Savings Plan (ECS compute) | Discount on eligible PAYG | USD/hour + term; family/region scope | Moderate to high within scope | Steady total demand swapping types via Auto Scaling |
| Savings Plan (general-purpose) | Discount with broader scope | USD/hour + term; discount rate may differ | Higher across families/regions/items | Multi-family/region, ECS/ECI |
| Regional RI | Compute discount on matching PAYG | RI count/type/family/region/term | Flexible within region per matching rules | Stable ECS fleet in a region |
| Zonal RI | Discount + capacity reservation for matched specs | Zone/instance type/term | Lower | Critical fixed capacity in a zone |
| Resource plan | Discounts eligible usage quotas | Quota volume + term | Product-specific | Predictable OSS/CDN/SCU usage |
| Spot | Potentially steep compute discounts | Preemption, dynamic price/supply | Cost-flexible, low runtime guarantee | Checkpointed batch/workers |

No single choice wins across every region, family, and hour of the year. Multi-tier apps benefit from **blending** models rather than forcing one model everywhere.

## 6. Savings Plans: How Commitments Offset Bills

### 6.1. Hourly Offset and Eligible Scope

Assume a **C USD/hour** commitment and eligible Pay-as-you-go spend at Savings Plan rates equal to **D USD/hour**. Simplified single-plan model:

~~~text
DiscountedUsageCovered = min(D, C)
CommitmentBilled       = C          (even when D < C)
UnusedCommitment       = max(C - D, 0)
Overage                = PAYG cost of usage outside commitment
TotalHourlyCost        = C + Overage + ineligible charges
~~~

Across diverse instance types, discount percentages vary and offset priority rules apply. Therefore, **never apply one flat discount percentage across all ECS/ECI when forecasting real bills**. Real bills also reflect remaining discounts, invoice status, and upfront payment options.

### 6.2. Priority Order Alongside Existing RIs and Resource Plans

Per ECS Savings Plan eligibility and deduction rules, typical precedence is:

1. Matching **Reserved Instances and Storage Capacity Units (SCUs)**.
2. Matching **ECS compute Savings Plans**.
3. Matching **General-purpose Savings Plans**.
4. **Coupons/other discounts** per rules.

Therefore, **do not take gross PAYG already covered by RIs and size a Savings Plan against it**. Calculate **residual eligible spend** after higher-priority instruments apply.

When **multiple Savings Plans** exist, detailed offset rules prioritize by **expiration time and purchase time on ties**; do not sort them yourself by highest discount % or console display order. Different overview pages summarize rules differently; rely on **detailed billing rules and actual account deduction reports** in practice.

### 6.3. Never Size Savings Plans Against Ineligible Resources

| Billing Item | ECS Compute Savings Plan | General-Purpose Savings Plan |
| --- | --- | --- |
| Pay-as-you-go ECS instance type | Eligible within scope | Eligible within scope |
| ECS system disk and eligible image/license | Conditional per eligible list | Conditional per eligible list |
| ECS pay-by-bandwidth | Eligible | Eligible |
| ECI backed by a specific ECS instance type | Eligible | Eligible |
| Basic-mode ECI billed by vCPU & memory | No | Yes |
| Data disks and ESSD AutoPL provision/burst | No | Conditional |
| Immediate Capacity Reservation | Conditional | Conditional |
| ECS Spot | No | No |
| OSS storage, managed RDS, CDN transfer, NAT Gateway | **Excluded by default from ECS Savings Plans** | **Excluded by default from ECS General-purpose Savings Plans** |

This table summarizes **Savings Plan eligible items** docs; always verify **region, instance family, billing method, offset rules, and exact rates**. Just because a workload runs on ACK does not mean ACK cluster fees, RDS, or OSS are covered by an ECS Savings Plan. Only **genuinely eligible ECS/ECI and billing items** qualify.

## 7. Quantitative Exercise: How Much to Commit Under Fluctuating Load?

### 7.1. Single-Day Simulation Assumptions

For transparent math, assume:

- All instances are identical Pay-as-you-go compute at **USD 0.40/instance-hour**.
- Under a matching Savings Plan, hypothetical discounted rate is **USD 0.24/instance-hour**.
- No other RIs/SCUs, taxes, disks/network, financing costs, or price changes.
- Commitment is **USD/hour evaluated per hour**, with no rollover of unused hours.
- Daily shape: **6 instances for 8 hours**, **10 instances for 12 hours**, **20 instances for 4 hours**.

~~~mermaid
xychart-beta
    title "Single-day load profile (hypothetical example)"
    x-axis ["00-08", "08-20", "20-24"]
    y-axis "Concurrent ECS" 0 --> 22
    bar [6, 10, 20]
~~~

Here the x-axis shows **three unequal time blocks**; bars represent **load level per block**, not area proportional to duration. Total demand:

~~~text
InstanceHours = 6×8 + 10×12 + 20×4 = 248 instance-hours/day
Cost_PAYG     = 248 × 0.40 = 99.20 USD/day
~~~

### 7.2. Committing Equivalent to 10 Instances per Hour

Set commitment **C = 10 × 0.24 = USD 2.40/hour**, covering up to 10 instance-hours every hour under these assumptions.

| Window | Demand | Covered | PAYG Overage | Commitment Fee | Overage Fee |
| --- | ---: | ---: | ---: | ---: | ---: |
| Off-peak: 8h | 6 ECS | 6 ECS/h | 0 | 8×2.40 = **USD 19.20** | **USD 0** |
| Normal: 12h | 10 ECS | 10 ECS/h | 0 | 12×2.40 = **USD 28.80** | **USD 0** |
| Peak: 4h | 20 ECS | 10 ECS/h | 10 ECS/h | 4×2.40 = **USD 9.60** | 4×10×0.40 = **USD 16.00** |
| **Daily Total** | **248 instance-h** | | | **USD 57.60** | **USD 16.00** |

Simulated total: **USD 73.60/day**, vs. **USD 99.20/day** pure Pay-as-you-go—saving **USD 25.60/day (~25.8%)**. Yet during the 8 off-peak hours, only `6×0.24 = 1.44 USD` of the `2.40 USD/hour` commitment is used, leaving **USD 7.68 of unused commitment in one day**.

If the workload disappears for a month while the plan stays active, **USD 2.40/hour remains payable** for the remaining term per payment rules. Thus a single-day calculation **illustrates the mechanics** but is never sufficient to sign a 1- or 3-year contract.

### 7.3. Testing Other Commitment Levels

Holding assumptions fixed, simulate 4 options:

| Equivalent Committed Instances | Hourly Commitment (USD/h) | 24h Commitment Total | PAYG Overage | **Daily Total** |
| --- | ---: | ---: | ---: | ---: |
| **0 ECS** (100% PAYG) | 0.00 | 0.00 | 99.20 | **USD 99.20** |
| **6 ECS** | 1.44 | 34.56 | 41.60 | **USD 76.16** |
| **10 ECS** | 2.40 | 57.60 | 16.00 | **USD 73.60** |
| **12 ECS** | 2.88 | 69.12 | 12.80 | **USD 81.92** |

For this hypothetical profile, 10 ECS is the cheapest **among these four tested levels**—not guaranteed optimal once multiple instance types, price changes, or workload trends enter. At 12 ECS, total spend climbs because too many hours leave commitment unused.

### 7.4. General Hourly Simulation Formula

For each hour `h` and resource type `i`:

~~~text
PAYG_Hour_h  = Σ_i usage(h,i) × paygPrice(i)
DiscountedEligible_h = Σ_i usage(h,i) × savingsPrice(i)

CommitmentOffset_h = min(C, DiscountedEligible_h)
UnusedCommitment_h = max(C - DiscountedEligible_h, 0)

Total_SP = Σ_h [ C + PAYG_Equivalent_Of_Uncovered_Usage_h
                    + NonEligibleBill_h ]

Total_PAYG = Σ_h [ PAYG_Hour_h + NonEligibleBill_h ]
Saving     = Total_PAYG - Total_SP
~~~

`PAYG_Equivalent_Of_Uncovered_Usage_h` must follow real **matching, partial-coverage, and billing-discount priority rules**, not a crude single-ratio scaling across mixed families. When RIs/SCUs exist, deduct them **first** and evaluate **residual eligible usage**.

### 7.5. Educational Simulation Code (No Cloud Calls, No Transactions)

~~~python
from typing import Iterable

def compare_single_type(hourly_instances: Iterable[int],
                        payg_rate: float,
                        savings_rate: float,
                        committed_instances: int):
    """Simplified model: 1 instance type, fixed rates, no other discounts."""
    payg_total = 0.0
    committed_total = 0.0
    overage_total = 0.0
    unused_commitment = 0.0

    hourly_commitment = committed_instances * savings_rate
    for count in hourly_instances:
        if count < 0:
            raise ValueError("Instance count must be nonnegative")
        payg_total += count * payg_rate
        committed_total += hourly_commitment
        covered = min(count, committed_instances)
        unused_commitment += (committed_instances - covered) * savings_rate
        overage_total += max(count - committed_instances, 0) * payg_rate

    return {
        "payg": round(payg_total, 2),
        "with_plan": round(committed_total + overage_total, 2),
        "unused_commitment": round(unused_commitment, 2)
    }

daily = [6] * 8 + [10] * 12 + [20] * 4
for commitment in (0, 6, 10, 12):
    print(commitment, compare_single_type(daily, 0.40, 0.24, commitment))
~~~

This is an **educational math model**, not Alibaba Cloud's billing engine; never use it as purchase price evidence. Real planning requires multi-family/region support, varying discounts, fractional offsets, resource plans, RIs, billing items, and exact terms.

## 8. Subscription vs. Pay-as-you-go Break-Even

For **one fixed instance** over a period, let:

- `P` = PAYG rate for equivalent billing items, USD/hour.
- `S` = Subscription price for identical configuration and term, USD/period.
- `H` = hours the resource is actually needed during the period.

~~~text
PAYG_cost = H × P
Subscription_cost = S
BreakEvenHours = S / P

If H > BreakEvenHours, Subscription is cheaper than PAYG assuming
no spec changes, early cancellations, or other differing fees.
~~~

Hypothetical example in a **730-hour** month with PAYG compute **USD 0.40/hour** and equivalent Subscription **USD 190/month**:

~~~text
BreakEvenHours = 190 / 0.40 = 475 hours
BreakEvenUtilization = 475 / 730 = ~65.1%

Running 730 hours: PAYG = 292 USD; Subscription = 190 USD.
Running 240 hours: PAYG = 96 USD; Subscription = 190 USD.
~~~

The conclusion **holds only when both quotes include identical billing items**, entitlements, and sufficient capacity. In practice, Subscription may bundle disks/bandwidth/images while PAYG bills separately; normalize quotes **apples-to-apples**. Never switch billing methods from break-even math without reading refund policies and future flexibility needs.

## 9. Matching Commitment Structure to Load Profiles

### 9.1. Steady, Low-Change Workloads

**Example:** a production API running 4 ECS 24/7, some pinned by AZ, staying on the same family for 12–24 months. Consider:

- Subscription for ECS instances that **truly stay fixed**, after checking costs and cancellation terms.
- RIs when keeping PAYG ECS with matching discounts; zonal RIs only when zone capacity reservation is required.
- Scoped Savings Plans offering strong discounts when swapping instances within the same family.

Do not commit to VM counts if migrating from ECS to ECI, changing regions, or overhauling specs within months. Re-evaluate discounts **after reviewing the architectural roadmap**.

### 9.2. Business-Hour and Nightly Workloads

If an environment runs only **10 hours/day, 5 days/week**, Pay-as-you-go often suits the scheduled portion. A Savings Plan bills **24 hours/day, 7 days/week**, creating **unused commitment** off-hours. Commit only to continuous 24/7 baselines, never daily peaks.

If scheduled Pay-as-you-go instances leave **disks/EIPs billing**, optimize storage/network separately; stopping compute does not zero total resource spend.

### 9.3. Seasonal, Campaign, and Unpredictable Traffic

Layered strategy:

~~~mermaid
flowchart TB
  ALL["Total compute demand over time"]
  BASE["Tier A: 24/7 baseline<br/>subscription or matching discount commitment"]
  FLEX["Tier B: predictable variable demand<br/>Pay-as-you-go + Auto Scaling"]
  PEAK["Tier C: event peaks<br/>Pay-as-you-go + quota/capacity checks"]
  BATCH["Tier D: interruptible batch<br/>Spot / queues / checkpointing"]
  ALL --> BASE
  ALL --> FLEX
  ALL --> PEAK
  ALL --> BATCH
~~~

Buy commitments for the **high-probability baseline**, not rare spikes. Handle variable traffic with Auto Scaling bounded by budgets/quotas. Use Spot strictly for interruption-tolerant, checkpointed workloads without unique local state.

### 9.4. Workloads Changing Families/Regions or Re-Architecting

Suppose a team plans to move from `ecs.g` to `ecs.c`, open a new region, and shift part of the load to ECI:

- Evaluate a **General-purpose Savings Plan** if total eligible spend stays steady **across the supported scope** despite shifting instance mixes.
- Avoid buying RIs locked to current types/zones that will break matching rules.
- Avoid buying long-term Subscriptions for servers slated for replacement.
- Budget **overlap costs** during migration: running old and new fleets simultaneously, snapshots, cross-region data transfers, and traffic spikes can temporarily exceed steady state.

## 10. Discounts Never Replace Reliability Engineering

A commitment purchase is valid only if it preserves SLOs, RTO/RPO, and application safety.

| Cost Choice | Operational Risk | Guardrail |
| --- | --- | --- |
| Put entire fleet on Subscription and disable Autoscaling | Outage/capacity shortage on spikes | Keep elastic capacity on PAYG and load-test peaks |
| Run all transactional APIs on Spot | Reclaimed during peak load | Keep core replicas on reliable capacity; use Spot for elastic/batch |
| Buy zonal RIs solely for the word "reserved" | Over-concentrated in one zone; hard to rebalance AZs | Spread multi-AZ per HA design and evaluate exact reservation needs |
| Overbuy Savings Plans for a high % discount | Wasted commitment if demand drops | Size from hourly p10/p50 eligible spend and stress scenarios |
| Cut disk/network capacity to "stay within commitment" | Worse latency, backups, availability | Size to benchmarks/SLOs; never burn money on useless resources |
| Use out-of-scope cloud disks/ECI | Bills still climb despite plans | Verify eligible billing items and offset rules |
| Over-minimize ACK nodes | Pending Pods during drains/upgrades | Minimum replicas, PDBs, cluster autoscaler, and quotas |
| Leave zero budget headroom for incidents | Failovers/restores stall waiting for budget approval | Reserve contingency for DR/cross-region and emergency bursts |

**Savings Plans are discount contracts, not capacity reservations.** During peak seasons, still check **ECS quotas, stock availability, autoscaling, load tests, and overage costs**. Conversely, zonal RI reservations do not replace multi-zone architecture or backup/DR.

## 11. Measuring Post-Purchase Effectiveness: Utilization, Coverage, and Savings

### 11.1. Two Ratios Frequently Confused

Per Alibaba Cloud Savings Plans reporting:

~~~text
Savings Plan utilization
  = Actual Savings Plan spend used to offset bills
    / Total Savings Plan commitment in the period

Savings Plan coverage
  = Spend offset by Savings Plans
    / Total Savings Plan-eligible spend per report definition
~~~

**Utilization** asks *is our commitment being used or wasted?* **Coverage** asks *what share of eligible spend is covered by the plan?*

Docs clarify that the coverage denominator includes **plan-covered spend plus PAYG overage** under the report's methodology. Because report valuation may differ from **list PAYG** comparisons, never mix a discounted numerator with an undiscounted list-price denominator and compare against the UI. Use the **official Utilization/Coverage report** as the consistent account benchmark.

### 11.2. Interpreting Four Quadrants

| Utilization | Coverage | Interpretation | Next Action |
| --- | --- | --- | --- |
| High | High | Commitment aligns well with eligible demand | Track growth and expiration dates |
| High | Low | Plan fully used, yet large eligible spend remains uncovered | Inspect bill types, regions/families, and consider adding commitment if steady |
| Low | High | Little uncovered spend, yet commitment is going unused | Stop buying; check demand shifts, reallocation, or wait for expiry |
| Low | Low | Mis-scoped commitment, dropped load, or offset rule mismatch | Check billing items, plan type, account, effective dates, and policies |

Define **high/low** via internal thresholds; alerts like utilization <80% or coverage <60% are **illustrative examples**, not Alibaba Cloud standards.

### 11.3. Real Savings Require a Counterfactual

Never measure "savings" by subtracting last month's invoice from this month's when traffic changed. Use:

~~~text
Counterfactual_PAYG_Cost = what the exact same actual usage would cost
                           under PAYG without commitments

Observed_Full_Cost = valid amortized/committed cost
                   + actual overage + ineligible costs

Estimated_Savings = Counterfactual_PAYG_Cost - Observed_Full_Cost
~~~

State explicitly whether taxes, promotions, amortized upfronts, FX rates, and ancillary resources are included. Separate **usage-reduction savings** from **rate/payment-model savings**.

## 12. Alibaba Cloud Data and Tools to Use

### 12.1. Expenses and Costs and Cost Analysis

In **Expenses and Costs**, leverage:

- **Bill Details/Cost Analysis:** filter by account, product, region, instance, billing item, resource group, tag, and time range; inspect pre/post-discount charges.
- **Savings Plan Recommendation and Calculator:** get recommendations from historical usage or planned specs, then validate manually.
- **Savings Plan Overview:** monitor committed spend, expiration, utilization, coverage, usage details, and actual savings.
- **Reserved Instances console:** inspect matching/deductible instances, RI utilization/coverage, and zonal/regional scope.
- **Budget Management:** set spend budgets and usage/coverage budgets with under-utilization alerts for Savings Plans/RIs.
- **Cost allocation tags / Cost Centers:** attribute spend by team, env, service, and owner.

Per 2026 Cost Analysis docs, reports draw from **finalized bills with latency**; current Cost Analysis views may not match real-time balances. Never use **a day-delayed dashboard to stop a multi-minute runaway overrun**. Combine quotas, scaling limits, alarms, and latest bill details.

### 12.2. Tags and Billing Dimensions

Illustrative tag standard:

| Tag | Example | Purpose |
| --- | --- | --- |
| `environment` | `production`, `staging` | Prevent lab bills from skewing prod commitments |
| `service` | `order-api`, `recommendation` | Separate core vs. auxiliary services |
| `team` | `platform`, `checkout` | Accountability and budget caps |
| `cost-center` | `commerce` | Showback/chargeback |
| `lifecycle` | `steady`, `temporary` | Distinguish baseline from experiments |
| `commitment-owner` | `finops-core` | Accountability for reviewing discount plans |

To surface tags in Expenses and Costs, **enable cost allocation tags** and verify product/item support. Resource tags alone **do not prove** all related charges allocate cleanly, especially shared network fees or financial commitments; define shared-cost allocation rules.

### 12.3. Periodic Review Cadence

| Cadence | Tasks | Evidence |
| --- | --- | --- |
| Daily | Spot cost anomalies, ECS/ECI spikes, overages, newly active plans | CloudMonitor/Expenses alerts, recent bills |
| Weekly | Check utilization/coverage, new workloads, orphaned resources | Saved cost report + action items |
| Monthly | Compare actual vs. forecast, team chargebacks, baseline shifts | Cost Analysis, instance inventory, forecasts |
| Pre-purchase/renewal | Full-term simulations, stress scenarios, finance + architecture review | Commitment decision record |
| Pre-expiration | Check PAYG reversion cost and whether to renew/replace | Expiry report + fresh quote |

When a Savings Plan expires, **Pay-as-you-go instances are not deleted**, yet **discounts end**, raising bills unless renewed/replaced. Conversely, buying more plans solely to "wipe out overage" while demand is shrinking locks in future waste.

## 13. Controlled Commitment Purchasing Process

~~~mermaid
flowchart TD
    S["Inventory + hourly billing data"]
    E["Exclude ineligible fees and deduct existing discounts"]
    A{"Steady baseline long enough?"}
    NO["Keep PAYG / Auto Scaling / Spot for suitable batches"]
    YES["Compare Subscription / RI / Savings Plans"]
    MODEL["Simulate 12-36 months and stress scenarios"]
    R{"Net benefit after risk and capital cost?"}
    HOLD["Hold purchase; continue measuring and rightsizing"]
    OK["Approve scope, commitment level, term, payment"]
    MON["Monitor coverage, utilization, cost, expiry"]
    S --> E --> A
    A -->|"No"| NO
    A -->|"Yes"| YES --> MODEL --> R
    R -->|"No"| HOLD
    R -->|"Yes"| OK --> MON
~~~

Recommended workflow:

1. **Verify identity and scope:** account IDs, regions, owners, billing/financial links, resource groups, and tags.
2. **Gather complete hourly data:** normal cycles, peaks, weekends, seasonality, and planned architecture shifts.
3. **Strip ineligible spend:** out-of-scope OSS/RDS/network/snapshots/licenses, Spot resources, and prior discounts.
4. **Build 3–5 scenarios:** flat growth, +20% growth, -30% drop, cross-family/region migration, extended campaigns.
5. **Simulate hourly across the full term:** test plan types/discounts/payment options, unused spend, and overage—never just monthly averages.
6. **Compare total cost and cash flow:** All Upfront vs. Partial/No Upfront, cost of capital, non-refund risk, 1- vs. 3-year terms.
7. **Verify reliability:** capacity/quotas, availability zones, Autoscaling, failovers, SLAs, and DR needs.
8. **Approve purchase:** finance + platform + service owner sign-off, archiving quote/timestamp/version, assumptions, and owner.
9. **Post-purchase tracking:** watch both utilization and coverage reports, cost budgets, expiry, offset scope, and future adjustments.

Never buy based on the maximum advertised % discount if **usage cannot consume the commitment**. Commit **in tranches**, starting from a solid baseline rather than committing 100% of a risky forecast.

### 13.1. Sample Decision Record

~~~yaml
# EDUCATIONAL TEMPLATE, not an API config to buy Alibaba Cloud plans.
decisionId: COMMIT-2026-Q4-001
module: CLOUD_PROVIDERS_ALIBABA
environment: production
owner: team-platform
accountScope: "Verified account list"
regions: ["ap-southeast-1"]
observedPeriod: "2026-08 to 2026-10, includes campaign data"
scope:
  service: shop-api
  billingItems: ["ECS eligible compute"]
  existingDiscountsRemoved: true
options:
  - "PAYG only"
  - "Subscription for fixed baseline"
  - "Savings Plan for residual eligible spend"
  - "RI if matching/capacity required"
assumptions:
  baselineInstances: "Derived from hourly usage, not a single snapshot"
  peakPlan: "PAYG Auto Scaling"
  architectureChanges: "Reviewed 12-36 month roadmap"
  priceSource: "Alibaba Cloud quote as of purchase date"
scenarios: ["base", "growth_20pct", "decline_30pct", "family_migration"]
approval:
  finance: PENDING
  platform: PENDING
  serviceOwner: PENDING
monitoring:
  utilizationAlert: "80% illustrative threshold only"
  coverageAlert: "60% illustrative threshold only"
  reviewCadence: monthly
  expiryOwner: finops-core
~~~

This template holds no real account info, executes no orders, and is not Terraform/ROS config. It records **who approved which commitment under which assumptions** for future re-evaluation.

## 14. Lab Exercise: Blending Commitments and Variable Load for a Java App

**Context:** a Spring Boot app runs on **ACK with ECS worker nodes**, using RDS MySQL, OSS, ALB, and Redis. ECS nodes are Pay-as-you-go, with campaign traffic peaks. FinOps proposes a 1-year Savings Plan, while operations wants freedom to swap instance types and scale nodes during incidents.

### Task 1 — Inventory and Workload Profile

Using Section 7's hypothetical figures, build a **24-hour** table (6 ECS × 8h, 10 ECS × 12h, 20 ECS × 4h). List per hour: ECS count, instance type, region, PAYG unit rate, hypothetical discounted rate, and out-of-scope fees. Explain why a 10.33 average does not mean committing to 10.33 ECS around the clock.

### Task 2 — Calculate Four Options

Compute daily totals for `C=0`, `C=1.44`, `C=2.40`, and `C=2.88` USD/hour. For each, show:

- Total commitment fee.
- PAYG overage fee.
- Unused commitment during off-peak hours.
- Total cost and savings vs. uncommitted PAYG.
- Limitations when scaling these calculations to 1 or 3 years.

### Task 3 — Add Three Future Scenarios

1. **Demand drop:** over the next 6 months load drops to 4–6 ECS before recovering later. Is a 10-ECS commitment still sound?
2. **Demand growth:** baseline climbs to 15 ECS and peak to 30 ECS with an added AZ. What stays PAYG, and should more commitment be added?
3. **Architecture shift:** part of the workload moves to ECI/another region and switches instance families. Which offers better fit—ECS compute Savings Plan or general-purpose—based on the eligibility matrix?

Present a **best/base/worst-case cost** table covering demand-drop risk, instance release, and migration plans.

### Task 4 — Reconcile Commitments with Reliability

Determine the minimum worker nodes ACK needs to survive one node failure and still drain nodes. Design peak burst via Autoscaling, watching Pending Pods/quotas/capacity. If proposing Spot for 25% of batch workers, detail checkpointing, retries, queues, idempotency, and preemption handling.

### Task 5 — Propose Purchase and Monitoring Plan

Select a data-backed commitment plan and explain why other options were rejected. Design post-purchase reports: tagged Cost Analysis, Savings Plan utilization/coverage, PAYG overage, Spot interruptions, budget alerts, and pre-expiry review dates.

### Task 6 — Present Evidence

| Deliverable | Contents |
| --- | --- |
| `hourly-demand-profile.md` | Hourly data, region/family/billing items, and data quality |
| `commitment-scenarios.md` | Simulated cost, overage, unused commitment, and sensitivity tables |
| `eligibility-matrix.md` | RI/SCU/Savings Plan/Spot/Subscription scope and deduction priority |
| `decision-record.md` | Selection, term, payment option, risks, and approvers |
| `finops-monitoring.md` | KPIs/alerts, owners, and periodic review plan |

These are **illustrative exercise deliverable names**, not instructions to generate extra files in the module.

## 15. Design Mistakes to Avoid

| Mistake | Why It Fails | How to Fix |
| --- | --- | --- |
| **Sizing Savings Plans from monthly averages** | Ignores off-peak hours, wasting commitment | Model hourly and across future scenarios |
| **Committing to a single day's peak traffic** | Peaks don't run 24/7 over 1–3 years | Commit baseline; keep peaks on PAYG/scaling |
| **Confusing Savings Plans with Capacity Reservations** | Discounts do not guarantee instance stock | Check quotas/capacity or zonal RIs if needed |
| **Confusing regional RIs with zonal RIs** | Only zonal RIs reserve capacity per rules | Verify zone/family/instance matching and flexibility |
| **Assuming ECS Savings Plans cover RDS/OSS/NAT** | Scope is strictly eligible billing items | Separate bills by service and offset rules |
| **Ignoring existing RIs/SCUs** | Double-commits and drops Savings Plan utilization | Deduct higher-priority plans before sizing residual spend |
| **Assuming Spot uses Savings Plans** | Spot is ineligible and reclaimable | Isolate for fault-tolerant batches and budget separately |
| **Stopping ECS = zero bills** | Disks, EIPs, snapshots, and billing rules keep charging | Inspect billable items and economical/release states |
| **Treating advertised % discount as total bill reduction** | Excludes ineligible fees, overages, and unused commitments | Measure full allocated cost vs. counterfactual |
| **Buying 3-year plans right before region/family moves** | Commitment stops matching new resources | Align with roadmap and stress scenarios |
| **Skipping utilization/coverage monitoring** | Prolonged waste or missed coverage on growth | Monthly reviews, budget alerts, and expiry owners |
| **Treating Cost Analysis as real-time** | Reports lag; cannot replace operational alarms | Pair quotas, bill details, CloudMonitor, and budgets |
| **Optimizing price alone while neglecting capacity/HA** | Weakens reliability and raises outage costs | Verify SLOs, AZ spread, DR, and scaling |

## 16. Self-Check Questions

1. Why can sizing a Savings Plan from daily average load lead to overcommitment?
2. What are the fundamental differences among **Subscription ECS**, **Savings Plans**, **regional RIs**, and **zonal RIs**?
3. A Savings Plan commits USD 2/hour, yet offsets only USD 0.50/hour across 8 hours. Does the unused portion roll over to tomorrow? What is the commitment charge over those 8 hours?
4. In the 248 instance-hour example, why does a 12-ECS commitment cost more than a 10-ECS commitment?
5. Why don't Savings Plans discount Spot ECS, and why shouldn't Spot be the sole capacity for a payment API?
6. When RIs and SCUs already exist, should Savings Plans be modeled against **gross usage** or **residual eligible usage**?
7. What risk does high coverage with low utilization signal? Should you buy more commitments to fix savings?
8. Why must an ACK workload on ECI check **ECI mode/type** instead of assuming all bills fall under an ECS compute Savings Plan?
9. Distinguish upfront cash outlay from **amortized cost** when comparing payment options.
10. If a Savings Plan expires at month-end while ECS instances keep running, what happens to discounts and invoices?
11. When purchasing zonal RIs, what must be checked regarding multi-AZ design and incident failover?
12. What evidence is required before signing a 3-year commitment while a region migration is planned?

## 17. Alibaba Cloud Reference Documentation

Use the official docs below to verify **service scope, discount rules, terms, pricing, and UI** at decision time; never use hypothetical lesson prices as real quotes:

1. [Savings Plans — What is a savings plan?](https://www.alibabacloud.com/help/en/user-center/what-is-the-saving-plan) — hourly commitments, overage, scope, and terms.
2. [Savings Plans — Purchase a savings plan](https://www.alibabacloud.com/help/en/user-center/how-to-buy-a-savings-plan) — terms, payment options, and discount factors.
3. [ECS — Purchase a savings plan](https://www.alibabacloud.com/help/en/ecs/purchase-savings-plan) — compute/general-purpose plans and commitment sizing.
4. [ECS — Eligible resources and deduction rules](https://www.alibabacloud.com/help/en/ecs/savings-plan-credit-rules) — eligible billing items and offset priority.
5. [ECS — Query and optimize Savings Plan usage](https://www.alibabacloud.com/help/en/ecs/analysis-and-optimization-of-saving-plan-effect) — utilization/coverage and optimization.
6. [Savings Plan FAQ](https://www.alibabacloud.com/help/en/user-center/support/savings-plan-faq) — no capacity reservation, Spot, expiration, and refunds.
7. [ECS — What is a reserved instance?](https://www.alibabacloud.com/help/en/ecs/reserved-instances) — regional/zonal RIs, capacity reservation.
8. [ECS — Reserved instance matching rules](https://www.alibabacloud.com/help/en/ecs/match-between-reserved-instances-and-pay-as-you-go-instances) — family, zone, normalization.
9. [ECS — View reserved instance usage](https://www.alibabacloud.com/help/en/ecs/view-reserved-instances) — deductible instances, utilization, coverage.
10. [ECS — Overview of billing methods](https://www.alibabacloud.com/help/en/ecs/overview-of-billing-methods) — Subscription, PAYG, Spot, and Savings Plans.
11. [ECS — Subscription billing method](https://www.alibabacloud.com/help/en/ecs/subscription) — terms, prepaid items, refunds.
12. [ECS — Instance type billing](https://www.alibabacloud.com/help/en/ecs/instance-types) — pricing by instance type and minimum billing duration.
13. [ECS — Spot instance billing](https://www.alibabacloud.com/help/en/ecs/spot-instance) — dynamic pricing, preemption rules.
14. [Expenses and Costs — Understand billing methods](https://www.alibabacloud.com/help/en/user-center/product-overview/quickly-understand-the-billing-modes-of-alibaba-cloud-products) — resource plans and commitments.
15. [Expenses and Costs — Cost Analysis](https://www.alibabacloud.com/help/en/user-center/cost-analysis/) — reporting, data latency, and dimensional analysis.
16. [Expenses and Costs — Cost allocation tags](https://www.alibabacloud.com/help/en/user-center/cost-label) — tagging and cost allocation.
17. [Expenses and Costs — Budget Management](https://www.alibabacloud.com/help/en/user-center/how-to-manage-a-budget) — cost budgets and utilization/coverage budgets.

**Core principle:** commitment choices on Alibaba Cloud must start from **real hourly demand, predictable baseline load, eligible billing item boundaries, and future architecture plans**. Well-sized commitments cut unit prices while leaving volatile demand elastic; overcommitment turns discounts into wasted fixed costs. Sound decisions are simulated, approved, and validated post-purchase via utilization, coverage, invoices, and operational metrics.
