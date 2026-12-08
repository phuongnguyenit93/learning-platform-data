# Managing Quotas, Service Limits, and Limit Increase Requests on Alibaba Cloud

## 1. Why are quotas part of system operations?

An Alibaba Cloud application can pass every functional test yet still fail to scale during a peak event. Suppose an e-commerce platform deployed on **Container Service for Kubernetes (ACK)** runs dozens of **Elastic Compute Service (ECS)** instances. As traffic surges, the autoscaler requests additional nodes, but the ECS creation API rejects the call due to resource quota exhaustion. New Pods remain stuck in `Pending`, response times climb, and transactions fail.

In the **CLOUD_PROVIDERS_ALIBABA** module, learners build and operate applications spanning accounts, permissions, VPC, ECS, OSS, databases, containers, serverless, and event integration. Consequently, **managing quotas, service limits, and limit increase requests** belongs in initial architecture design, change management, and daily observability rather than being addressed only after deployments fail.

This lesson enables learners to:

1. Distinguish **service quota**, **technical limits**, **API throttling**, **capacity shortages**, and **budget limits**.
2. Build a quota inventory organized by **account, region, zone, service, and resource type**.
3. Forecast scaling demand from workload profiles, redundancy architecture, and growth rates.
4. Prepare quota increase requests through Alibaba Cloud-supported channels backed by quantitative evidence.
5. Control quota failures using preflight checks, rate limiting, proper retries, monitoring, and contingency plans.
6. Integrate quota increases into change management so requests can be reviewed, approved, and verified afterward.

**Key principle:** obtaining a higher quota does not guarantee you can purchase or provision resources in a specific zone. Quota is one prerequisite alongside instance-spec availability, supply capacity, RAM permissions, networking, and billing status.

## 2. Classifying quotas and limits

### 2.1. Service quota

A **service quota** is the limit on how many instances of a resource or operations an account or organization may consume within a defined scope. Limits may apply to ECS instances, vCPUs, EIPs, VPCs, OSS buckets, or other resources. Exact quota names and units are published per product; never assume a total vCPU quota replaces per-instance-count quotas.

Quotas can apply across one or more dimensions:

| Dimension | Conceptual example | Operational consequence |
| --- | --- | --- |
| Account or resource owner | Total resources allowed in an account | Multiple teams sharing one account compete for the same quota pool |
| Region | Resources within a specific region | Spare quota in Region A does not directly help Region B |
| Zone or deployment configuration | Limits scoped to a zone, instance family, or resource type | Must inspect the exact target where scaling occurs |
| Child resource | Rules per security group or sub-configuration items | Cannot be inferred from parent resource quotas |
| Product tier/edition | Feature or resource caps by package | May require upgrading edition rather than requesting a quota bump |
| Time window | API requests/second or operations/minute | Requires rate control rather than raising total resource count |

Some quotas are adjustable; others are hard technical limits or do not support direct increase requests. Never guess adjustability solely from a quota's name.

### 2.2. Distinguishing five types of limits

| Type | Primary question | Common symptom | Handling approach |
| --- | --- | --- | --- |
| **Resource quota** | How many more may the account create? | Creation request fails with quota-exceeded error | Check usage/quota, optimize consumption, or request increase |
| **Technical/product limit** | Is this configuration supported? | Parameter exceeds max size, invalid combination, or unsupported feature | Redesign, change class/edition, or adjust architecture |
| **API rate limit** | How many calls are sent per time window? | HTTP 429, throttling, or product-specific rate-limit error | Backoff, queuing, load spreading, pacing requests |
| **Capacity/stock** | Is physical inventory available in the chosen zone? | Requested instance type or capacity unavailable | Choose another class/zone, or reserve capacity where supported |
| **Budget/billing** | Do spend limits and billing status allow scaling? | Budget alerts, insufficient balance, commercial limits | Approve budget, optimize costs, verify billing status |

For example, failing to create an ECS instance in Zone X could stem from **ECS instance quota exhaustion**, **no capacity for that instance class**, **vCPU quota limit**, **no free IPs in the vSwitch**, **missing RAM permissions**, or **billing restrictions**. Read the **actual error code and API context** rather than responding to every error with a quota increase ticket.

### 2.3. Quotas are distinct from autoscaling

Autoscaling adjusts resource counts based on load signals, whereas quotas define the **upper ceiling** for creation requests. Auto Scaling or the Kubernetes Cluster Autoscaler does not automatically bypass account quotas.

~~~mermaid
flowchart LR
    T["Load rises"] --> H["HPA scales up Pods"]
    H --> P{"Enough resources on existing nodes?"}
    P -->|Yes| R["Pods scheduled"]
    P -->|No| C["Cluster Autoscaler requests new nodes"]
    C --> Q{"Quota, IPs, capacity, RAM, billing all sufficient?"}
    Q -->|Yes| N["Create ECS node and join cluster"]
    N --> R
    Q -->|No| X["Scale-out fails; Pods Pending"]
    X --> A["Alert and runbook"]
~~~

A sound scaling design checks **quotas across dependent services together**: ECS, EIPs or NAT if used, available vSwitch IPs, disks, load balancers, ACK cluster limits, and downstream dependencies.

## 3. Determining current limits on Alibaba Cloud

### 3.1. Information sources

Depending on the product, console version, and account, Alibaba Cloud exposes quota management via **Quota Center**, product-specific quota/limits pages, OpenAPI queries, or **support tickets**. Not every product or quota offers an identical self-service increase button.

Practical lookup workflow:

1. Confirm the **account or resource owner**, **region**, and target service.
2. Open **Quota Center** or the product's quota page (e.g., ECS, VPC, OSS, RDS, ACK) and locate the exact quota name/ID.
3. Record **current usage**, **current quota**, unit, scope, and **adjustable/non-adjustable** status if displayed.
4. If a quota is absent, consult the product's limits documentation or supported APIs; escalate to support if unclear.
5. Record the **read timestamp**, since usage and limits can shift due to concurrent deployments in the same account.

Permissions to **view quotas**, **adjust quotas**, **create resources**, and **open tickets** may be separate. Use least-privilege RAM identities; do not grant full account administrator access simply so app teams can read quota numbers.

### 3.2. Building an inventory table with sources and owners

An inventory should include these columns:

| Field | Meaning |
| --- | --- |
| Account/project | Who owns the quota and who shares the pool |
| Service + quota name/ID | Distinguishes similarly named limits |
| Region/zone/scope | Where the quota applies |
| Unit | Instances, vCPUs, EIPs, buckets, requests/s, rule counts... |
| Current quota | Published limit at measurement time |
| Current usage | Consumption at the same timestamp |
| Reserved/planned | Capacity reserved or scheduled for upcoming rollouts |
| Peak forecast | Demand expected during peak load |
| Adjustable + channel | Whether increases are supported and through which channel |
| Owner/updated_at | Accountable tracker and last update timestamp |

Example with **hypothetical figures** (not Alibaba Cloud default quotas):

| Hypothetical service & scope | In use | Quota | Planned growth | Reserve | Projected need |
| --- | ---: | ---: | ---: | ---: | ---: |
| ECS instances, Region A | 80 | 100 | 35 | 10 | 125 |
| EIPs, Region A | 12 | 20 | 4 | 2 | 18 |
| OSS buckets, account A | 8 | 15 | 2 | 1 | 11 |
| DB instances, Region A | 6 | 10 | 3 | 1 | 10 |

In the ECS row, total required capacity is **80 + 35 + 10 = 125**, exceeding the illustrative quota of 100. For EIPs and OSS, projected demand fits within the assumed limits. The DB row hits 10 exactly, leaving zero margin for unplanned demand. Never treat 100, 20, 15, or 10 as real limits for any actual account.

## 4. Measuring usage and forecasting limit increases

### 4.1. Core formulas

For count-based resource quotas, use:

~~~text
remaining = max(current_quota - current_usage, 0)

utilization_ratio = current_usage / current_quota

required_capacity =
    current_usage + confirmed_growth + reserve

requested_new_limit >= required_capacity
~~~

If quota equals 0, skip utilization ratio calculation (avoid division by zero) and inspect permissions, scope, or feature enablement. For rate limits or composite limits, formulate calculations per **time unit** and actual workload pattern.

Another useful metric is **headroom**:

~~~text
headroom = (quota - usage) / quota × 100%
~~~

With an illustrative quota of 100 ECS instances and 80 in use, headroom is **20%**—yet if 35 additional nodes are already scheduled, that "20% remaining" is insufficient. Always evaluate current usage **alongside upcoming change schedules**.

### 4.2. Forecasting from application load

Do not request quota increases based on a vague hunch of "needing more resources". Tie requests to operational metrics:

- **Current traffic:** requests/second, active users, request payload sizes, batch/queue throughput.
- **Performance:** p50/p95/p99 latency, CPU/memory saturation, queue depth, error rate.
- **SLO targets:** latency, availability, required load absorption, and recovery targets after a zone outage.
- **Peak characteristics:** flash sales, data syncs, payroll runs, backup or migration windows.
- **Scale-out latency:** time from requesting capacity until a node/DB/instance becomes Ready.
- **Reserve requirements:** rolling deployments, single-zone failure absorption, blue-green/canary rollouts.

### 4.3. From traffic to concurrency

By Little's Law in steady state:

~~~text
average_in_flight_requests ≈ request_rate × average_response_time
~~~

For example, during normal hours an API handles **120 requests/second** at **0.4 seconds** average response time, averaging **48 concurrent in-flight requests**. If traffic rises to **300 requests/second** and average response time doubles to **0.8 seconds**, concurrency reaches roughly **240**. With a 30% safety buffer, target concurrency approaches **312**.

This calculates application concurrency demand, **not ECS instance count**. Converting to nodes requires benchmarking how many requests/second or CPU/memory each instance sustains while meeting SLOs, plus accounting for system Pods and overhead.

### 4.4. Reserving for zone failures and rollouts

If an application spans three zones, surviving a single-zone loss may require the remaining two zones to absorb most of the load. When computing regional quotas, sum the cluster's failover reserve; if limits apply per zone or instance family, check each dimension separately.

During **blue-green** or **rolling deployments**, old and new resources coexist temporarily. Never request quotas based solely on steady-state node/replica counts; account for **maximum surge** and supporting quotas such as ENIs, IPs, disks, and load balancers.

## 5. Quotas across commonly used service groups

### 5.1. ECS and Auto Scaling

Common bottlenecks:

- Total ECS instances or vCPUs per region/account where product limits apply.
- Availability of **instance types**, zones, OS images, and disk types.
- **Elastic IP (EIP)**, disk snapshot, NIC/ENI, or related networking quotas.
- **Auto Scaling group** limits, max instance counts, or scaling configuration caps.
- Insufficient vSwitch IPs or routes to supporting management services.

Scale-out troubleshooting workflow:

1. Read the ECS creation API error or scaling activity log.
2. Check current usage and quota for the exact region and resource type.
3. Verify whether the target instance class has stock in the zone.
4. Inspect IP ranges and networking resources; check disk/ENI/EIP quotas if applicable.
5. Check RAM permissions, account status, and billing.
6. If quota is genuinely exhausted, file an increase request backed by quantified demand while preparing equivalent fallback instance classes/zones.

### 5.2. ACK, HPA, and Cluster Autoscaler

**HPA** scales Pod counts from metrics, while **Cluster Autoscaler** or node pool management scales compute nodes. Limits can reside at several layers:

- Kubernetes API: namespace resource limits via **ResourceQuota**, LimitRange, and Pod scheduling constraints.
- ACK: cluster/node pool caps, addons, and management-mode limits.
- ECS and VPC: node creation quotas, vSwitch IPs, ENIs, security groups, and networking.
- Application: database connections, thread pools, or downstream quotas that do not scale automatically with Pods.

Example Kubernetes **ResourceQuota** (an internal namespace policy, completely distinct from Alibaba Cloud service quotas):

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: shop-dev-quota
  namespace: shop-dev
spec:
  hard:
    requests.cpu: "8"
    requests.memory: 16Gi
    limits.cpu: "16"
    limits.memory: 32Gi
    pods: "50"
~~~

This YAML assumes an existing namespace. **ResourceQuota** does not raise Alibaba Cloud ECS or vCPU limits. If Pods stay Pending because the namespace hit its ResourceQuota, requesting a higher ECS service quota will not directly fix it; review ResourceQuota/LimitRange or tune resource requests instead.

Read-only Kubernetes diagnostic commands:

~~~bash
kubectl -n shop-dev get resourcequota
kubectl -n shop-dev describe resourcequota
kubectl -n shop-dev get pods
kubectl -n shop-dev describe pod <pending-pod-name>
kubectl get nodes -o wide
~~~

In real environments, substitute placeholders and select the right cluster kubeconfig context. Pod **Events** distinguish insufficient CPU/memory from taints, topology constraints, unbound PVCs, and namespace quotas.

### 5.3. VPC, vSwitch, NAT, EIP, and Load Balancer

Network planning checks:

| Resource | Typical risk | Mitigation |
| --- | --- | --- |
| VPC/vSwitch | Exceeding count limits or subnet IP exhaustion | Size subnets for nodes, Pods/ENIs, and supporting services |
| EIP | EIP count, bandwidth, or billing plan limits | Allocate EIPs only when needed; prefer NAT/SLB or private designs |
| NAT Gateway | Connection/SNAT limits or throughput caps by spec | Measure egress traffic and select appropriate specs |
| ALB/CLB/NLB | Listeners, rules, backends, QPS/bandwidth, or edition feature caps | Check quotas for the specific load balancer type and region |
| Security group | Rule, interface, or association limits | Keep rule sets concise; avoid unnecessary duplication |

Do not assume every limit here can be raised via ticket: several are **hard technical constraints** or tied to instance spec/edition. In particular, the number of addresses in a vSwitch CIDR block is a mathematical boundary of network design; a higher account quota cannot mint extra IPs inside a full subnet.

### 5.4. OSS

For **Object Storage Service (OSS)**, distinguish:

- Bucket count or resource configuration limits.
- API/service limits, call counts, and request handling capacity per workload.
- Object size policies, multipart upload part counts, and technical constraints.
- Billed storage volume and data growth (not necessarily a fixed hard cap).
- Bandwidth/capacity and cross-region or Internet transfer paths.

Upload failures can stem from **signatures/permissions**, request size, rate limits, network paths, multipart config, or capacity/service policies. Avoid lumping all failures under "OSS out of quota".

### 5.5. ApsaraDB RDS and other databases

Databases enforce multi-dimensional limits:

- Instance counts per account/region where applicable.
- Engine, version, instance class, storage type, and zone availability.
- Storage size, `max_connections`, QPS, IOPS, and throughput tied to instance class or edition.
- Backup storage, snapshots, read replicas, and scaling features carrying separate limits.

When connection pools exhaust **max_connections**, raising the RDS instance-count quota will not help. Tune pool sizes, introduce connection proxies where appropriate, upgrade instance class, or optimize queries. Conversely, if you need additional instances and hit the **service quota**, use RDS's quota management channel.

### 5.6. Serverless and AI services

For **Function Compute**, distinguish concurrency, instance, and invocation limits alongside CPU/memory/duration caps per configuration or product. For AI models accessed via API, watch **requests/minute**, **tokens/minute**, concurrency, and feature limits per model and region; never assume all models share identical quotas.

For spiky traffic, combine client-side rate limiting, queuing, backpressure, and bounded retries; when requesting increases, attach traffic history, peak windows, architecture details, and error impact. Never hammer retries to force past API rate limits.

## 6. Quota increase request workflow

### 6.1. When should you submit a request?

Initiate early when:

- Forecasts exceed quotas within the **upcoming deployment cycle**, especially ahead of campaign capacity.
- Utilization stays above internal warning thresholds or headroom shrinks rapidly.
- A migration, replication, or concurrent rollout will temporarily elevate resource counts.
- Redundancy requires surviving a zone failure or seasonal traffic surge.
- API throttling persists despite client-side backoff, queuing, and request optimization.

**Do not wait for production errors** before applying. Conversely, huge requests lacking usage history or clear justification risk rejection. Approvals depend on service policies and available capacity.

### 6.2. Supported channels

General process:

1. Confirm the exact quota name/ID and **scope**: account, region, zone, or resource type.
2. In **Quota Center** or the product console, check for self-service **Apply/Adjust Quota** options.
3. If self-service is unavailable, follow guidelines to open a **support ticket** or contact account support per plan.
4. Provide current limit, desired limit, workload description, region, target date, usage history, forecast, and architecture.
5. Track request status, supply requested clarifications, and log the outcome in the change record.
6. **Once approved, verify the live quota value via console/API** before marking the quota prerequisite complete.

Button labels and self-service eligibility vary across services, regions, and console versions. Requests may be denied or approved at a lower value. Never promise fixed approval SLAs; submit requests well ahead of planned scale-out dates.

### 6.3. Sample quota increase request record

Illustrative internal dossier:

~~~yaml
change_id: "CHG-2026-EXAMPLE"
environment: "production"
owner: "platform-team"
service: "ECS"
quota_name: "<quota-name-or-id-from-console>"
account_scope: "<authorized-account-reference>"
region: "<target-region>"
unit: "instances"
current_limit: 100   # Assumed
current_usage: 80    # Assumed
planned_growth: 35   # Assumed
reserve: 10          # Assumed
requested_limit: 130 # Assumed, above 125 required
need_by: "<required-date>"
business_reason: "Expected traffic surge during product launch campaign"
evidence:
  - "Daily resource forecast table"
  - "Load test results and SLO targets"
  - "Rollout and rollback plan"
status: "draft"
~~~

This is an **internal change record**, not an API payload sent directly to Alibaba Cloud. All figures and identifiers are hypothetical. Store real evidence in access-controlled systems, avoiding public exposure of account identifiers, internal architecture details, or sensitive logs.

### 6.4. How much increase should you request?

A practical formula:

~~~text
desired_limit = current_usage
              + expected_additional_peak
              + failover_or_deployment_reserve
              + operational_margin
~~~

In the ECS example: 80 in use, 35 planned growth, and 10 reserve yields a **125 minimum target**. Requesting **130** adds a modest operational buffer if reviewable. Avoid applying a single fixed buffer multiplier across all services; RDS, EIP, ECS, and API rate limits behave differently.

When requesting an increase, explain **why 130 is justified**: node count required, per-node SLO capacity, deployment/failover buffer, and target rollout date. Confirm budget approval at the same time.

## 7. When a request is denied or still pending

A quota increase is a change request carrying external dependency risk. Prepare fallback options upfront:

| Option | When appropriate | Limitations |
| --- | --- | --- |
| Reclaim wasted resources | Idle ECS/disks/EIPs or temporary environments exist | Never delete another team's resources without agreement |
| Optimize workload | Low CPU/memory utilization, oversized specs | Requires benchmarking and SLO verification |
| Adjust rollout schedule | Phased migrations or staggered blue-green possible | Extends total deployment duration |
| Switch instance class | Target class out of stock, workload portable | Requires checking performance, pricing, and compatibility |
| Shift zone/region | Architecture supports it and data/latency constraints allow | Network transfer costs, data consistency, compliance |
| Queue/backpressure | API or serverless rate limits hit | Raises latency; requires expiry/idempotency logic |
| Resubmit with evidence | Quota is adjustable and demand is proven | Approval still not guaranteed |

**Never split workloads across multiple accounts purely to evade quota policies** without organizational and provider authorization; doing so introduces IAM, billing, and data risks. Multi-account topologies must be intentional designs with centralized governance.

## 8. Handling API throttling properly

### 8.1. Throttling differs from resource quota exhaustion

APIs can return **throttling**, HTTP 429, or product-specific rate-limit error codes when requests arrive too rapidly. This is a **rate constraint**, not proof that resource creation quotas are exhausted. Conversely, when an API reports resource quota exhaustion, waiting and retrying repeatedly will not succeed until usage drops or the quota increases.

Triage flow:

~~~mermaid
flowchart TD
    E["Resource create/update API fails"] --> C{"Inspect HTTP status,\nerror code, request ID"}
    C -->|Rate limit / 429| T["Backoff, jitter, queue,\nreduce concurrency"]
    C -->|Resource quota exceeded| Q["Check quota and usage\nrequest increase or trim usage"]
    C -->|Capacity unavailable| A["Switch class/zone and\ncheck availability"]
    C -->|Unauthorized/Forbidden| P["Check RAM and identity"]
    C -->|Invalid parameter| V["Fix configuration and schema"]
    C -->|Unknown| L["Inspect logs, request ID,\ndocs, or support"]
~~~

For requests with side effects such as **CreateInstance**, verify server state before retrying: timeouts can happen **after the API already committed the action**. Use API-supported idempotency/client tokens where provided; otherwise, query resource state or reconcile before creating duplicates.

### 8.2. Exponential backoff with jitter

Illustrative formula:

~~~text
max_delay = min(max_backoff, base_delay × 2^attempt)
actual_delay = random(0, max_delay)
~~~

Where:

- **base_delay**: initial wait interval, e.g., 0.5 seconds.
- **max_backoff**: ceiling wait interval, e.g., 30 seconds.
- **attempt**: retry counter (starting at 0).
- **jitter**: randomizing delays so multiple clients do not retry in lockstep.

Client-side API implementation **pseudocode**:

~~~text
for attempt in 0..max_retries:
    response = send_request_with_timeout_and_idempotency_key()

    if response.success:
        return response

    if response.is_resource_quota_exceeded:
        stop_and_open_quota_workflow()

    if response.is_invalid_parameter_or_auth_failure:
        fail_fast()

    if response.is_rate_limited_or_transient_server_error:
        if attempt == max_retries:
            fail_and_alert()
        delay = parse_retry_after_if_valid(response)
        if delay is absent:
            delay = random_between(0, min(30s, 0.5s * 2^attempt))
        sleep_within_global_deadline(delay)
        continue

    escalate_unknown_error()
~~~

**Note:** this pseudocode illustrates the algorithm, not exact SDK syntax. Real implementations must enforce idempotency, total deadlines, max retries, circuit breakers, and live quotas. When a product returns a valid **Retry-After** header, honor it within the client deadline and policy.

### 8.3. Backpressure and shared quotas

When multiple teams share APIs in one account, uncoordinated client retries create a **thundering herd**. Countermeasures:

- Use a **queue** or rate-limited scheduler rather than firing thousands of concurrent operations.
- Apply **token bucket/leaky bucket** or semaphore controls to bound request rates and concurrency.
- Spread retries with jitter and enforce finite retry caps.
- Treat quota errors as a signal to **halt and replan**, not a transient network glitch.
- Bound queued job counts, enforce deadlines, and alert on backlog growth.
- Track per-team quota consumption in shared accounts so reserves stay clearly allocated.

## 9. Integrating quotas into IaC, CI/CD, and change management

### 9.1. Preflight before Terraform apply

Terraform manages infrastructure declarations, yet **`terraform plan` does not guarantee sufficient quota or capacity during `apply`**. A plan creating 20 ECS instances will still fail if only 10 quota slots remain or the zone lacks stock.

Recommended workflow:

1. After **`terraform validate/plan`**, calculate the resource types and net counts being added.
2. Query live quota/usage via API or console for the target account and region.
3. Validate **planned peak** and reserves, not merely the immediate creation delta.
4. Check zone/instance class availability, vSwitch IPs, and downstream dependencies.
5. If quota is short, block `apply` or secure an increase before the deployment window.
6. Review plans involving replacements or deletions and require explicit approval.
7. After `apply`, reconcile live resources and update the inventory.

A CI preflight gate expressed as **configuration pseudocode**, not a runnable workflow:

~~~yaml
pipeline:
  stages:
    - validate_iac
    - create_plan
    - quota_preflight
    - human_approval
    - apply
    - verify
  quota_preflight:
    inputs:
      - account
      - region
      - planned_resources_from_reviewed_plan
      - reserve_policy
    on_insufficient_quota: block_and_create_change_request
    on_quota_data_unavailable: block_or_require_manual_approval
~~~

Never let scripts guess quotas when APIs lack metrics or adjustability is undisclosed. Protect infrastructure state with **remote state, locking**, and scoped RAM permissions; obtaining higher quotas never justifies skipping IaC review.

### 9.2. What should a quota change plan contain?

A change request should document:

- Business purpose and impacted systems.
- Account, region, service, quota name/ID, current limit, and target limit.
- Load/architecture rationale and planned resource creation schedule.
- Post-change cost forecast and budget approver.
- Dependencies: ECS, vSwitch IPs, EIP, DB, ALB, API quotas, IAM.
- Pre- and post-change test scenarios and SLOs to preserve.
- Contingencies if approval is delayed, quota rises without zone capacity, or `apply` fails.
- Owner, ticket link, review window, and verification evidence.

**Raising a quota rarely provisions resources by itself**: it adjusts account entitlement. Once the higher quota takes effect, provisioning live resources remains a separate change with its own cost, risk, and testing review.

### 9.3. Idempotency and safe configuration

Automation creating ECS instances repeatedly must verify whether resources already exist, especially after timeouts. Use API-provided **ClientToken** or equivalent idempotency mechanisms per product guidelines. Where unavailable, apply state reconciliation, tagging, and resource ID lookups before retrying.

Never crank up CI concurrency simply because a resource quota increased if backend APIs enforce separate per-second rate limits. Raising a count quota does not lift API rate limits.

## 10. Observability and alerting near quota thresholds

### 10.1. Metrics to build

When APIs/Quota Center expose usage and limits, build a dashboard tracking:

| Conceptual metric | Unit | Usage |
| --- | --- | --- |
| `quota_limit` | Resource count or rate | Current limit |
| `quota_usage` | Same unit as `quota_limit` | Consumed amount |
| `quota_headroom` | % or remaining units | Safety margin assessment |
| `planned_resource_delta` | Projected resources | Catch over-limit deployments early |
| `quota_request_status` | Ticket/adjustment status | Track deployment dependencies |
| `api_throttle_errors` | Errors/s or total count | Detect API rate throttling |
| `scaling_failures` | Failures per node pool/ASG | Catch blocked autoscaling |
| `subnet_available_ips` | Free IP addresses | Predict IP exhaustion bottlenecks |

**Metric names in this table are team-defined conceptual names**, not claims that Alibaba Cloud exports them verbatim. Poll APIs/Quota Center at sensible intervals and export to **CloudMonitor**, Managed Service for Prometheus, or the organization's observability platform, respecting read-API rate limits.

### 10.2. Sample alert thresholds

Thresholds below are **examples**, not Alibaba Cloud standards:

| Condition | Alert level | Action |
| --- | --- | --- |
| Usage ≥ 70% quota | Watch | Review growth trend and deployment calendar |
| Usage ≥ 85% quota | Proactive warning | Reconcile against forecast and prepare increase request |
| Usage ≥ 95% quota | High priority | Freeze non-essential expansion and verify plans |
| Planned peak > quota | Preflight block | Secure increase first or reduce rollout scope |
| Sustained API throttle errors | Check client behavior | Enforce rate limits/backoff and inspect product caps |
| Scale-out failed during peak | Operational incident | Execute runbook; inspect API errors/zone/IPs/quotas |

For small quotas (such as bucket counts), utilization percentages are less informative than **remaining unit count**. For API rate limits, monitor short windows aligned with token buckets or service rules rather than daily averages.

### 10.3. Operations dashboard

A practical quota dashboard should quickly answer:

1. **Which service/region is nearing exhaustion?** Show quota, usage, free capacity, and trend.
2. **Which upcoming changes add resources?** Overlay rollout calendars, Terraform plans, and growth forecasts.
3. **Are increase requests already open?** Show ticket owner, target limit, status, and need-by date.
4. **Are failures happening now?** Show API error codes, request IDs, scaling activities, and Pending Pods.
5. **What if the increase is delayed?** Show fallback classes/zones, optimizations, or phased rollouts.

Apply consistent **account/project, region, service, quota ID** labels. Keep account IDs, tokens, and full request payloads out of metric labels; store sensitive details inside access-controlled logs or tickets.

## 11. Runbooks when quotas disrupt deployments

### 11.1. Scenario: ACK fails to scale nodes

**Symptoms:** HPA raises replicas, Pods stay `Pending`, node pool fails to provision ECS instances, and application error rate/latency climbs.

**Step 1 — Protect the service:** identify impacted SLOs, prioritize critical endpoints, and pause non-essential deploys/rollouts per process.

**Step 2 — Gather evidence:** pull Kubernetes events, node pool/Auto Scaling activities, request IDs, and Alibaba Cloud API error codes. Record timestamp, account/region/zone, instance class, and active node count.

**Step 3 — Classify cause:** check ECS/vCPU quotas, zone capacity, vSwitch IPs, ENIs/disks/EIPs, RAM, billing, and cluster ResourceQuota in sequence. Never assume every Pending Pod stems from ECS quota.

**Step 4 — Immediate relief:** tune Pod requests or non-critical workloads, stagger rollout timing, or switch to an approved benchmarked instance class/zone.

**Step 5 — Resolve quota:** if error codes confirm quota exhaustion, submit an increase request with load projections, target date, and evidence. If zone capacity is missing, pivot to available capacity/zones rather than just requesting higher quota.

**Step 6 — Verify recovery:** once resolved, confirm nodes are Ready, Pods schedule and turn Ready, error rates drop, and p95 returns to target; monitor across at least one representative traffic cycle.

**Step 7 — Post-incident:** update quota inventory, alerts, thresholds, and reserve calculations to prevent recurrence.

### 11.2. Scenario: CI/CD throttled by OpenAPI

1. Inspect API error code, HTTP status, request ID, and retry counts.
2. Lower job concurrency and introduce queues or rate limiters matching API caps.
3. Apply exponential backoff with jitter and bounded deadlines for transient errors.
4. Verify idempotency so retries do not create duplicate resources.
5. If throttling occurs under reasonable load, check whether the API supports rate-limit adjustments and supply concrete metrics.
6. Never disable pass/fail checks just to make pipelines appear green.

### 11.3. Scenario: Unable to create new RDS instance

Before requesting higher DB instance-count quota, verify engine/version/class/storage support in the target region/zone. If the error reports instance quota exhaustion, submit a request for that exact quota. If stock or disk class compatibility fails, adjust the spec combination or topology to meet operational goals. Never delete a production database to "free quota" without a data plan and explicit approval.

## 12. Hands-on exercise: planning a quota increase for a sales campaign

### 12.1. Prompt

A Spring Boot application runs on ACK over ECS nodes, using OSS for images and RDS MySQL for transactions. A traffic-boosting campaign launches next month. Currently ECS uses **80 out of a 100-instance quota in Region A** (assumed numbers). Load testing indicates **35 extra instances** are needed to hold SLOs, plus **10 instances** reserved for rollouts or node failures.

Tasks:

- Calculate total demand and proposed quota target.
- Identify dependent quotas to verify.
- Draft the increase request dossier and a fallback plan if approval is delayed.
- Configure alerts providing sufficient lead time ahead of the event.
- Prove that once approved, deployment can actually create nodes and operate stably.

### 12.2. Step 1 — Calculate target capacity

~~~text
Current ECS in use               = 80 instances
Peak expansion                   = 35 instances
Rollout/failover reserve         = 10 instances
Minimum total demand             = 125 instances
Current quota                    = 100 instances
Shortfall against demand         = 25 instances
Illustrative proposed quota      = 130 instances
~~~

Proposing a bump from **100 to 130** is not an "absolute guarantee"; confirm the 35-instance estimate via benchmarks, peak concurrent node counts, vCPU/disk limits, and instance-class stock across target zones.

### 12.3. Step 2 — Check dependencies

| Component | Verification question |
| --- | --- |
| ECS | Will instance/vCPU quotas suffice after the increase? Is the right class available? |
| Zone capacity | Can 35 additional nodes be provisioned across the planned zone distribution? |
| vSwitch | Are enough IPs free for ECS/Pods/ENIs and networking plugins? |
| Disk | Are disk quotas and provisioning capacity adequate for the chosen class? |
| ACK | Do node pool max bounds, Cluster Autoscaler settings, and ResourceQuotas align? |
| ALB/Ingress | Can backend slots, connections, QPS, and health checks sustain peak load? |
| RDS | Are connections, throughput, storage, and backups sized for higher traffic? |
| OSS | Will request rates and data transfer costs spike? |
| Billing | Is the spend for 35 extra nodes and supporting resources approved? |

### 12.4. Step 3 — Submit and track the request

Record **quota ID, account, region, current limit, target 130, need-by date, estimation evidence**, and owner. Submit via the supported channel, logging the ticket and status check schedule. If approved only up to 120, revise the deployment strategy; never report "quota sufficient" while minimum demand remains 125.

### 12.5. Step 4 — Build fallback plans

For example, if approval is delayed:

1. Audit idle ECS resources in the same quota pool; release only after review.
2. Stagger rollouts to lower peak concurrent node counts.
3. Optimize Pod resource requests/limits to safely raise workload density under testing.
4. Evaluate fallback instance classes/zones, stock, and cost impact.
5. If projected SLOs cannot be met, scale back campaign scope or postpone risky changes per owner decision.

### 12.6. Step 5 — Post-change verification

| Completion criterion | Evidence |
| --- | --- |
| Scoped inventory | Account/region/quota ID/usage/quota documented |
| Forecast | Calculation `80 + 35 + 10 = 125` recorded |
| Increase request | Ticket with desired limit 130, rationale, and need-by date |
| Approval & verification | Live quota read back after approval |
| Dependencies | Zone capacity, IPs, disks, ACK, and RDS verified |
| Scale test | Cluster provisions nodes cleanly and Pods turn Ready |
| Service quality | Error rate/p95 stay within lesson SLO thresholds |
| Cost | Pre-event estimate and post-event actual spend recorded |
| Recovery | Scale-down and data protection plans documented |

## 13. Common pitfalls

1. **Equating quota with capacity:** higher ECS quota does not guarantee stock of a given instance type in a zone.
2. **Checking only regional totals:** overlooking child resource caps, vSwitch IPs, ECS classes, or DB classes.
3. **Treating documentation examples as real account quotas:** limits vary by account, region, and edition.
4. **Requesting increases after an outage begins:** approval lead times may miss the traffic surge.
5. **Sizing only for steady state:** forgetting rollout surges, failovers, and parallel batch jobs.
6. **Ignoring API error codes:** mistaking RAM permissions, `InvalidParameter`, or `RateLimit` for resource quota exhaustion.
7. **Infinite retries:** amplifying load, costs, and duplicate resources.
8. **Treating quota approval as completed deployment:** higher quota does not automatically create ECS, RDS, or IPs.
9. **Forgetting cost impact:** scaling up can breach budgets even when quotas allow it.
10. **Ungoverned shared pools:** one team exhausting account quota breaks other co-hosted systems.
11. **Skipping post-approval verification:** a ticket notification does not replace reading back the updated live quota value.
12. **Lacking fallback plans on denial:** leaving launches wholly dependent on external quota approval.

## 14. Operational checklist for quotas and service limits

- [ ] Quota inventory maintained by account, region, and zone/resource type where applicable, with owner and measurement timestamp.
- [ ] Resource quotas, technical limits, API rate limits, capacity, and budgets clearly separated.
- [ ] Headroom and alert thresholds defined per resource type.
- [ ] Peak load, rollout surge, failover, and reserves forecasted from load evidence.
- [ ] Dependent quotas across ECS, ACK, VPC, IPs, EIPs, ALB, RDS, and OSS checked against architecture.
- [ ] Adjustable quotas and submission channels identified per service and region.
- [ ] Increase requests document target, business justification, need-by date, usage history, owner, and budget sign-off.
- [ ] Fallback plans ready if requests are denied or zones lack stock.
- [ ] API clients enforce rate limiting, backoff/jitter, timeouts, idempotency, and finite retries.
- [ ] IaC/CI pipelines validate quotas pre-apply and flag replacement/deletion risks.
- [ ] Post-approval checks verify live quotas via API/console and test resource creation.
- [ ] Dashboards/alerts separate approaching quotas from API throttling and scaling failures.
- [ ] Post-event reviews audit costs, reclaim unused capacity, and update forecasts.

**Conclusion:** Quota management on Alibaba Cloud is an ongoing **capacity planning and change management** discipline. Operators must track active account limits, forecast true demand from traffic and SLOs, submit increase requests early, verify approved limits, and maintain fallback plans. Combining these practices with IAM, IaC, monitoring, and cost control allows systems to scale predictably without turning quotas into surprise bottlenecks.

## Reference links

- [Alibaba Cloud Quota Center](https://www.alibabacloud.com/help/en/quota-center/)
- [Alibaba Cloud ECS documentation](https://www.alibabacloud.com/help/en/ecs/)
- [Alibaba Cloud VPC documentation](https://www.alibabacloud.com/help/en/vpc/)
- [Alibaba Cloud ACK documentation](https://www.alibabacloud.com/help/en/ack/)
- [Alibaba Cloud Object Storage Service](https://www.alibabacloud.com/help/en/oss/)
- [Alibaba Cloud ApsaraDB RDS](https://www.alibabacloud.com/help/en/rds/)
- [Alibaba Cloud Function Compute](https://www.alibabacloud.com/help/en/functioncompute/)

These links serve as reference points for verifying **current limits, permissions, request channels, and service terms**. Never treat illustrative numbers in this lesson as Alibaba Cloud default quotas or support commitments.
