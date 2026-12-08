# CloudMonitor and Alibaba Cloud Resource Monitoring

> **Chapter:** System Observability  
> **Scope:** Alibaba Cloud (CLOUD_PROVIDERS_ALIBABA) — monitoring resources, detecting anomalies, sending alerts, and investigating incidents in systems deployed on Alibaba Cloud.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain the role of **CloudMonitor (CMS)** in monitoring ECS, databases, networking, storage, and supported services on Alibaba Cloud.
2. Distinguish **cloud service monitoring**, **OS monitoring via the CloudMonitor agent**, **event monitoring**, **external availability checks**, and application monitoring.
3. Correctly read a time series by **metric, dimension, statistic, period**, and timestamp; recognize missing-data scenarios.
4. Create an alert rule with appropriate scope, threshold, consecutive periods, severity, and recipient group; verify the notification delivery path.
5. Use dashboards, application groups, event subscriptions, and data from related services to isolate faults.
6. Recognize when to combine Cloud Monitor 2.0, Simple Log Service (SLS), and Application Real-Time Monitoring Service (ARMS).

On the path to building and operating applications on Alibaba Cloud, CloudMonitor serves as the infrastructure observability layer helping operators answer three questions: **how are resources currently performing, when do we need to react, and which clues help investigate the root cause**. Infrastructure metrics are essential inputs, though not sufficient on their own to conclude whether user experience is healthy.

## 2. What Problem Does CloudMonitor Solve?

Suppose a retail application uses ECS running Spring Boot, ApsaraDB RDS for data storage, Object Storage Service (OSS) for images, and a load balancer serving web traffic. During peak hours, customers report slow checkout. If operators only SSH into individual servers to inspect CPU, they can easily miss database connection bottlenecks, network path errors, or rising HTTP 5xx rates.

CloudMonitor aggregates **time-series metrics** for supported services and provides charts, alert rules, and notification channels. It can also monitor the OS via an agent, manage resource groups, and process events. According to Alibaba Cloud documentation, cloud service monitoring can automatically discover resources under an account, though **available metrics vary by service type, region, and configuration**.

A typical processing flow:

~~~mermaid
flowchart LR
    A["ECS and CloudMonitor agent"] --> C["CloudMonitor / CMS"]
    B["RDS, SLB, OSS, and supported resources"] --> C
    C --> D["Charts / dashboards"]
    C --> E["Alert rules"]
    E --> F["Recipient groups / webhook / event subscription"]
    C --> G["Cloud Monitor 2.0"]
    H["SLS: logs"] --> G
    I["ARMS: APM / traces"] --> G
~~~

**Distinguishing observability layers:**

| Layer | Primary question | Examples |
| --- | --- | --- |
| Infrastructure metrics | Are resources overloaded or running out of capacity? | ECS CPU, RDS storage, connections, bandwidth |
| Events | Has a service recorded a change or incident? | Maintenance events, resource state changes |
| External checks | Can visitors from the Internet still reach the service? | HTTP/HTTPS site monitoring, latency, availability |
| Logs | What happened during an operation? | Application logs, access logs, SQL errors |
| Traces/APM | Which service or call slowed down a request? | API call chains, DB query duration |

CloudMonitor focuses heavily on resource monitoring and alerting; tracing request flows and deep log analysis typically require ARMS/SLS or the unified Cloud Monitor 2.0 experience.

## 3. Understanding Monitoring Data Correctly

### 3.1. Metric, Dimension, Statistic, and Period

- **Metric:** a quantitative measurement over time, such as CPU percentage, connection count, or network traffic.
- **Dimension:** a label identifying the measured entity, such as instance ID, region, or a port/device, depending on the metric. Two series with the same metric name but different dimensions represent different entities.
- **Statistic:** the aggregation method within a period, such as Average, Maximum, Minimum, or Sum if supported by the metric.
- **Period:** the aggregation interval for a data point, such as 60 seconds or 300 seconds when permitted by the metric.
- **Timestamp:** the time of the measurement point; verify timezone and time range when correlating with application incidents.

Example: an ECS instance reports **Average CPU = 45%** over one minute while **Maximum = 96%**. These values do not contradict each other: the machine may have experienced a sudden burst followed by a drop. For capacity alerts, choosing Average versus Maximum significantly alters sensitivity and false-positive frequency.

**Do not equate "no data points" with "value equals 0."** A gap can be caused by a stopped agent, an unreachable host, missing permissions, an unsupported metric, or collection delay. Rules must handle missing data appropriately according to business risk.

### 3.2. Key Metric Groups to Monitor

| Component | Useful signals | Interpretation and limitations |
| --- | --- | --- |
| **ECS** | CPU, network in/out, instance status | Sustained high CPU may indicate capacity shortage; still check traffic and active tasks |
| **ECS OS** | Memory, disk partitions, load, processes | Usually requires the CloudMonitor agent; agent and infrastructure metrics can differ |
| **ApsaraDB RDS** | CPU, storage, connection count, I/O or latency if supported | Rising connections do not automatically prove a DB bug; correlate with slow queries and app load |
| **SLB (ALB/CLB/NLB per service)** | Traffic, connections, error rates, backend health if supported | Inspect the correct load balancer type and metric level; 5xx errors may originate from backends |
| **OSS** | Request counts, traffic, access errors, and latency per available metrics | Distinguish auth/permission errors from infrastructure bottlenecks |
| **Network/EIP** | Bandwidth, traffic volume, connection health | Compare against configured limits and traffic patterns before scaling |
| **ACK/containers or applications** | Pod CPU/memory, restarts, error rate, p95 latency | May require Prometheus/ARMS or integrated services; do not assume all metrics exist in CMS Basic |

These are **suggested metric groups**, not a fixed list of API/metric names. Select products and metrics that actually appear in the console or official metric catalog. Some metrics are measured from the host side and others from the managed service side, resulting in different latencies and units.

### 3.3. ECS Monitoring from Infrastructure vs. Agent

CloudMonitor provides infrastructure-level ECS measurements, whereas the **CloudMonitor agent** runs inside the OS to collect deeper details such as memory, disk, OS-level CPU, and processes. This matters because infrastructure CPU and guest-OS CPU can differ due to data sources and calculation methods.

When you need to monitor memory, partition usage, or inspect a process, check the agent. Per current guidance, the **C++ 3.x** agent is recommended; legacy Java/Go agents are no longer maintained. ECS/host monitoring docs advise verifying agent status before relying on metrics prefixed with **(Agent)**. If the agent stops, an alert claiming "CPU is not high" might simply mean metrics stopped updating.

A practical example: an ECS OS disk reaches 92% utilization while the disk I/O metric on the ECS page looks normal. This is not a paradox: **used capacity** and **read/write throughput** are distinct quantities, and OS-level disk usage relies on agent visibility.

## 4. Getting Started with Monitoring in the Console

The steps below follow the traditional CloudMonitor resource monitoring workflow. UI labels and navigation may differ between CloudMonitor 1.0 and Cloud Monitor 2.0.

1. **Prepare resources and permissions.** Have at least one running ECS instance and, for the full scenario, an RDS instance or load balancer. Use an appropriate RAM user/role. View-only roles can typically use the **AliyunCloudMonitorReadOnlyAccess** system policy; managing rules requires controlled write permissions.
2. **Open Cloud Monitor → Cloud Resource Monitoring → Cloud Service Monitoring** (or the equivalent path in the current UI). Select ECS, RDS, or the target service.
3. **Identify the exact resource.** Check region, instance ID, name, environment, and time range. Open "Monitoring Charts" and verify units before evaluating graphs.
4. **For ECS, open Host Monitoring.** Confirm the agent is running. If OS data is missing, check installation status, version, outbound network connectivity, and OS-specific installation instructions.
5. **Establish a baseline.** Compare normal load hours against peak hours; collect at least several data cycles before choosing thresholds. Document legitimate spikes from batch jobs or backups.
6. **Organize resources by application.** For multi-instance systems, use **Application Groups**, tags, and consistent naming conventions to manage alert scopes. Verify whether new resources are covered by group rules or "all resources."
7. **Create an operational dashboard.** Place key indicators side by side: compute resources, database, networking, endpoint availability, and active alerts. Assign an owner responsible for maintaining each dashboard.

**Mini lab:** Select an ECS instance, inspect its 1-hour and 24-hour CPU charts, note Average/Maximum, identify the peak timestamp, and compare with the network chart. If memory data is absent, verify agent status before assuming the host uses no RAM.

## 5. Designing Actionable Alerts

### 5.1. Components to Decide On

A good alert rule answers:

| Component | Configuration question | Recommendation |
| --- | --- | --- |
| Resource scope | One instance, all instances, or an application group? | Use application groups for systems with dynamic resources |
| Metric and statistic | What is measured and how is it aggregated? | Read metric definition, unit, and dimensions |
| Period | How long does each data point represent? | Choose shorter periods when fast detection is needed and supported |
| Condition/threshold | When does the state require action? | Base thresholds on baselines and load capacity |
| Consecutive periods | How many violations before firing? | Reduces noise from brief spikes |
| Severity | Warning or Critical? | Tie to impact and response procedures |
| No data | What if data stops arriving? | Check no-data handling options and separate agent alerts |
| Notification | Who receives it, via which channel, and when? | On-call group, email/webhook, duty schedule |
| Mute/effective period | When to remind; when is the rule active? | Avoid useless repeats without hiding prolonged incidents |
| Recovery/test | When does the alert close, and who confirms? | Test both trigger and recovery paths |

Example for a production-like ECS host: **Warning when Maximum CPU ≥ 85% for 3 consecutive periods**, each 60 seconds if supported by the metric. Illustrative observation points:

~~~text
10:01  CPU Maximum = 87%  -> violation 1
10:02  CPU Maximum = 91%  -> violation 2
10:03  CPU Maximum = 89%  -> violation 3 -> eligible to trigger alert
10:04  CPU Maximum = 62%  -> threshold no longer violated
~~~

The 10:04 data point **does not necessarily** mean the system immediately sends a recovery notification. Evaluation timing, recovery rules, and delivery latency depend on configuration and the service. The 85% threshold in this example is **hypothetical for learning**, not a universal standard for all ECS instances.

### 5.2. Creating an Alert in CloudMonitor

1. In Cloud Monitor, go to **Alert Service/Alerts → Alert Rules → Create Alert Rule**; some screens allow creation directly from a service page or Application Group.
2. Choose the corresponding **Product** and appropriate **Resource Range**. Check whether the scope covers newly created instances or only currently selected ones.
3. Choose the actual metric in the console, statistic, condition, period, and consecutive periods.
4. Assign severity and an actionable description. Names like `prod-checkout-ecs-cpu-high` help on-call responders identify the environment and component immediately.
5. Select an **Alert Contact Group** after verifying members, delivery methods, and webhooks if used. Configure mute period, effective period, and no-data handling as needed.
6. Save, then reopen the rule to verify scope, **enabled** state, and recipient details. Test the notification path using a safe testing mechanism supported by the service.

You can document configuration decisions as follows. **This is a policy specification document, not YAML to import directly into an Alibaba Cloud API or console.**

~~~yaml
policy_name: prod-checkout-ecs-cpu-high
service: ECS
resource_scope: application_group_shop_prod
metric: "CPU from CloudMonitor agent (select exact metric in console)"
statistic: Maximum
period: "60 seconds, if supported"
condition: ">= 85%"
consecutive_periods: 3
severity: Warning
recipients: shop-production-oncall
action: "Check traffic, processes, capacity and recent deployment"
~~~

If all ECS instances in a group hit high CPU at the same time, a generic rule may fire multiple alerts. Consider **grouping, noise reduction, and escalation policies** rather than sending duplicate notifications to every member.

### 5.3. Avoiding Alerts That "Have Numbers but No Owner"

An alert description should include three parts: **impact**, **owner**, and **first check**. Example:

> Checkout production: sustained high host CPU. Check HTTP 5xx rate/p95 latency, request volume, CPU-consuming processes, and the most recent deployment change. If users are affected, coordinate on-call responders and execute the appropriate ECS scaling runbook.

Use **Critical** when there is clear service impact or a dangerous threshold breach; use **Warning** for capacity risks that need monitoring. A brief standalone CPU spike is generally less informative than **CPU rising together with p95 latency or error rate**. Combine signals when supported by the platform and available data; do not configure cross-metric conditions without verifying the metric sources first.

## 6. Events, Event Subscriptions, and External Checks

A **metric** is a continuous series of values; an **event** describes something that happened, such as a service emitting a status or maintenance notification. When an application slows down after a specific timestamp, check **Event Center → System Event** by service, severity, event name, and time window for correlation.

Alibaba Cloud recommends **event subscriptions** for subscribing to and routing notifications based on system events or metric conditions. This feature supports routing, filtering/merging, and alert escalation depending on configuration. Documentation notes that **legacy event alert rules** are being phased out, so new workflows should evaluate event subscriptions.

**Site monitoring** checks external availability using probes such as HTTP/HTTPS, TCP, or DNS. It answers "can the service be reached?" even when internal CPU/RAM look normal. A good production web dashboard typically places **HTTP availability**, **external latency**, **backend errors**, **ECS CPU**, and **RDS health** next to each other.

Note that CloudMonitor events do not fully replace API change audit logs. If you need to know **who** changed a configuration and **which command** was called, cross-check an audit service such as ActionTrail or appropriate log sources.

## 7. How Does Cloud Monitor 2.0 Relate?

Cloud Monitor 2.0 is a unified observability experience integrating data and capabilities from **CloudMonitor/CMS**, **Simple Log Service (SLS)**, and **Application Real-Time Monitoring Service (ARMS)**. Its goal is to correlate **metrics, logs, traces, events**, and component relationships to shorten investigation time.

| Need | Approach |
| --- | --- |
| Monitor ECS CPU, RDS connections, create threshold alerts | CloudMonitor cloud service monitoring |
| Find failed checkout requests, exception messages, trace spans | SLS logs and ARMS APM/tracing |
| Correlate ECS alerts with app errors and DB call flows | Cloud Monitor 2.0 when data sources are integrated |
| Create business metrics such as payment success rate | Choose a currently supported custom metric/Prometheus/Hybrid Cloud Monitoring solution; check product docs before deploying |

**Important note when reading older docs:** The legacy *Custom Monitoring* documentation states that the feature was discontinued on **14/09/2024** and recommends using custom monitoring in **Hybrid Cloud Monitoring**. Some newer doc pages still describe custom metrics menus and APIs for specific product scopes. Therefore, do not treat legacy **PutCustomMetric** as the default for new projects; verify the service and version in use, as well as integration availability on your account and region.

Having Cloud Monitor 2.0 does not automatically make application tracing appear: you must enable data sources, assign permissions, configure collection/instrumentation, and review associated costs.

## 8. Real-World Scenario: Slow Payment Application

**Example architecture:** Application Load Balancer → two ECS instances running the app → ApsaraDB RDS; images and files on OSS. For 10 minutes, customers experience 6-second checkouts instead of around 500 ms.

What the on-call team discovers:

1. The dashboard shows **p95 latency** and request count rising since the start of the window. This is evidence of application impact.
2. CPU on both ECS instances hits 90% with an active alert, while RAM remains stable. Processes, GC logs, app errors, and recent deployments must be inspected.
3. RDS shows a sharp spike in connections, with no storage capacity alerts. Operators check additional RDS metrics, slow SQL, and connection pools.
4. ALB shows rising 5xx errors. The team inspects backend health and aligns timestamps across CPU, RDS, and deployments.
5. System events show no abnormal maintenance. This finding **does not rule out** application or configuration bugs.

If logs show the connection pool waiting for long periods right after a release, the top priority to investigate is data-access changes; merely adding ECS CPU may not resolve the issue. If request volume genuinely increased with no code bugs and resources hit capacity limits, consider scaling capacity or optimizing queries based on measurements.

**Recommended response workflow:**

~~~text
Alert -> Confirm user impact -> Select time window
      -> Compare related metrics -> Check events / logs / traces
      -> Form hypothesis -> Controlled mitigation
      -> Verify recovery -> Document root cause and tune rules
~~~

After resolution, record start/end times, failing component, remediation steps, responder, and preventive actions. Dashboards and alerts only add value when they lead to concrete operational action.

## 9. Verifiable Hands-On Lab

**Objective:** Set up monitoring for an ECS instance in a lab environment and design an alert that an on-call responder can receive.

**Prerequisites:** An Alibaba Cloud account with CloudMonitor read permissions; alert rule/contact group edit permissions if performing the alerting part; one running ECS instance; use a **dev/test** environment for any load-impacting tests.

1. **Explore:** Open Cloud Service Monitoring, select ECS and the right region. Record the instance ID, 2 available metrics, units, statistical periods, and collection timestamps.
2. **Distinguish measurement sources:** Open Host Monitoring and inspect the agent. Compare ECS-side CPU metrics with OS-side CPU (if available); explain why the values can differ. If OS memory does not appear, record the observation and inspect the agent.
3. **Design a rule:** Pick an appropriate CPU metric and define the policy "≥ 85% for three consecutive periods." Select a period supported by the metric, recipient group, and actionable instructions. Before saving, note that this threshold is illustrative.
4. **Configure notifications:** Create/verify an alert contact group; create the rule in a learning environment or lab application group. Confirm the rule is enabled and covers the intended ECS instance. Never set "all resources" if the scope could accidentally include production systems.
5. **Test:** Use the notification test feature if available. If testing real triggers with synthetic load, do so only in dev/test with a time limit and load control, then observe recovery. Do not overload shared environments.
6. **Observe events:** Open Event Center and filter events for the lab time range; distinguish "no events" from "no problems."
7. **Report:** Capture screenshots or export allowed metrics, describe the alert condition, notification status, one measurement limitation, and one improvement recommendation.

**Acceptance criteria:** The learner clearly identifies ECS metrics and dimensions, distinguishes agent metrics from infrastructure metrics, provides a verifiable alert rule specification, knows where to verify notification delivery, and names at least two sources to investigate when an alert fires.

## 10. Safe, Effective, and Cost-Controlled Operations

- **Least privilege:** Use RAM roles/users and read-only policies for viewers. Grant edit rights for rules, contact groups, and webhooks only to those who need them; avoid using the root/primary account.
- **Data in alerts:** Webhook payloads and metadata must not contain passwords, access keys, tokens, personal data, or connection strings. Secure webhook endpoints and manage secrets properly.
- **Coverage:** Assign ownership to each resource group, and review new ECS/RDS instances as well as resources in other regions. Rules pinned to a static instance easily miss replacement instances after autoscaling.
- **Cardinality:** Do not invent dimensions like request ID or user ID on metric series without justification and budgeting; high label diversity increases data volume and cost.
- **Notifications:** Test end-to-end delivery to real on-call responders, escalation conditions, mute periods, and review schedules. Track the actionable alert ratio to improve alert quality.
- **Retention and pricing:** Metric retention, site probe counts, custom metrics, Prometheus/SLS/ARMS integrations, and notification channels may use different billing models. Check pricing tables and limits per product/region before scaling. Never assume metrics are retained indefinitely.
- **Latency:** Metrics and alerts are never strictly instantaneous; measurement periods, aggregation, transport, and notification routing all introduce latency. Account for realistic timeouts/SLOs when evaluating detection speed.

For systems with Service Level Objectives (SLOs), monitor **availability, error rate, latency, and traffic** alongside resource indicators. A "CPU 90%" signal aids investigation; a "checkout failures burning error budget" signal determines urgency.

## 11. Common Pitfalls

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| ECS exists but has no memory chart | Agent inactive or unable to collect OS metrics | Check Host Monitoring, agent version, and status |
| Infrastructure CPU and CPU (Agent) differ | Different measurement sources/aggregation methods | Read metric definition, statistic, period, and timestamp |
| Rule exists but no email arrives | Wrong recipient group, rule disabled, effective period, condition not met, or delivery failure | Inspect rule, contact group, and notification history |
| Frequent CPU alerts despite stable system | Threshold too low, Maximum too sensitive, or no consecutive-period requirement | Review baseline and configure noise dampening |
| No incident visible in events | Incident did not generate a supported system event | Use metrics, logs, traces, and site probes together |
| Empty chart interpreted as "0% errors" | Missing data or wrong region/dimension selected | Check time range, data source, permissions, and no-data handling |
| Monitoring only VMs and missing app issues | Infrastructure monitoring does not reflect user experience | Add availability, latency, error rate, and APM |

## 12. Self-Check Questions

1. An ECS instance has 20% CPU and a 98% full OS disk. Is CPU alone enough to declare the host healthy? Which additional data source is needed?
2. Why is "CPU ≥ 85% for three consecutive periods" less noisy than a single period? How can switching from Average to Maximum change the outcome?
3. When a rule fails to send notifications, which components should you check before artificially generating load to retest?
4. How do CloudMonitor, SLS, and ARMS answer different questions when users report a slow API?
5. Why must you verify region, dimension, and timestamps when comparing ECS charts with RDS charts?
6. In a system that automatically replaces ECS instances, why is hardcoding a single instance ID in a rule risky? Suggest a better scope management approach.

**Answer hints:** (1) No; OS-level disk metrics are needed, usually via the agent. (2) Filters out brief spikes; Maximum is more sensitive to short peaks. (3) Enabled state, scope, metric, threshold, period, effective period, contact group, delivery history, and missing data. (4) Resources/alerts, technical event logs, and traces/APM. (5) Avoid comparing different entities or mismatched times. (6) New instances may go unmonitored; use application groups or appropriate dynamic scopes.

## 13. Official References

The links below belong to the **Alibaba Cloud Documentation Center**; verify the applicable version/UI before configuring production.

- [What is CloudMonitor](https://www.alibabacloud.com/help/en/cms/cloudmonitor-1-0/product-overview/what-is-cloudmonitor) — scope, features, and resource monitoring workflows.
- [Cloud service monitoring](https://www.alibabacloud.com/help/en/cms/cloudmonitor-1-0/user-guide/cloud-service-monitoring) — viewing charts and creating per-service rules.
- [Host monitoring overview](https://www.alibabacloud.com/help/en/cms/cloudmonitor-1-0/user-guide/host-monitoring/) and [CloudMonitor agent overview](https://www.alibabacloud.com/help/en/cms/cloudmonitor-1-0/user-guide/cloudmonitor-agent/) — OS data and the agent.
- [Create an alert rule](https://www.alibabacloud.com/help/en/cms/cloudmonitor-1-0/user-guide/create-an-alert-rule) — scope, thresholds, and notifications.
- [Manage event subscriptions](https://www.alibabacloud.com/help/en/cms/cloudmonitor-1-0/user-guide/manage-notification-policies) — events, filtering/merging, and notification routing.
- [What is Cloud Monitor 2.0](https://www.alibabacloud.com/help/en/cms/cloudmonitor-2-0/what-is-cloud-monitor-2-0) — unified observability for metrics/logs/traces/events.
- [Grant permissions to a RAM user](https://www.alibabacloud.com/help/en/cms/cloudmonitor-1-0/user-guide/grant-permissions-to-a-ram-user) — CloudMonitor access control.
- [Custom monitoring: legacy notice](https://www.alibabacloud.com/help/en/cms/cloudmonitor-1-0/overview) — notice regarding legacy custom monitoring.
- [CloudMonitor limits](https://www.alibabacloud.com/help/en/cms/cloudmonitor-1-0/product-overview/restrictions-on-use) — feature limits and data retention by collection type.

---

**Key takeaway:** CloudMonitor provides resource visibility and routes alerts to the right responders; sound operational decisions also require placing metrics in the context of application behavior, time, events, logs, and traces. A complete monitoring setup must be able to **detect**, **drive actionable remediation**, and be **verified periodically**.
