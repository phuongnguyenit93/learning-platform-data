# Designing Practice Labs and Bounding Fault Injection Blast Radius

In **DEVOPS_ALERTING_STRATEGY**, operations teams need to test alert rules, grouping, inhibition, routing, runbooks, and on-call workflows under failure conditions. A practice lab allows creating scenarios such as pod restarts, dependency timeouts, packet loss, or queue backlogs to verify how the system responds. However, fault injection is only valuable when the scope is isolated, the impact is bounded, and stop/recovery mechanisms are prepared in advance.

A safe lab is not a place where "anything can be broken." It is an environment with clear objectives, separated resources and identities, accurately selected test targets, bounded fault injection, independent telemetry, and an accountable owner with authority to stop immediately. Lab design must protect users, data, shared infrastructure, and teams not participating in the exercise.

## 1. Objectives of a practice lab

A lab exercise should start from the capability to verify, not from a chaos tool or a fault command. Example objectives:

- Verify that the `ServiceHighErrorRate` alert fires accurately when the error ratio exceeds the threshold.
- Verify that a dependency timeout increases retries while the retry budget prevents a retry storm.
- Verify that Alertmanager grouping and inhibition do not suppress pages reflecting user impact.
- Verify that notifications reach the right test receiver, with simulated ACK and escalation.
- Verify that the runbook guides the on-call responder to identify the correct failure domain.
- Verify that the service SLI recovers after the fault is removed.

Objectives must have measurable pass/fail criteria. For example: "During a latency test on one pod in the lab namespace, the service alert must fire within 3 minutes; only the sandbox receiver receives the notification; after removing the fault, the SLI returns to baseline and the alert resolves according to policy."

Do not use vague objectives such as "check if the system is fault-tolerant." Explicitly state the component, expected behavior, observed signals, blast radius limits, and required evidence.

## 2. Classifying lab environments

Choose the isolation level based on the type of fault you want to inject. A dedicated namespace may suffice for pod/application-level testing, but it is not enough to protect against node, network plugin, or control plane failures.

| Lab tier | Isolation method | Suitable tests | Limitations to understand |
|---|---|---|---|
| Local/dev container | Personal machine or dedicated container runtime | Unit tests, rule expressions, mock dependencies, retry logic | Does not fully represent production scheduler/network |
| Ephemeral Kubernetes cluster | Single-use cluster created specifically for the lab | Pod eviction, node drain, HPA, DNS/CNI within cluster scope | Still requires cloud account/quota and network egress limits |
| Dedicated sandbox account/project | Separate cloud account and network | Quota, IAM, managed database, load balancer, and cloud alerting | Must prevent peering, credentials, or resources shared with production |
| Isolated staging | Pre-production environment with synthetic data and dedicated capacity | End-to-end alert pipeline, deployment, synthetic traffic | Staging may share control plane, DNS, identity, or providers with production |
| Production canary/controlled experiment | One approved and strictly bounded workload/tenant/cell | Only verifying a hypothesis that cannot be reproduced in other environments | High risk; requires change approval, owner, abort authority, and user-impact guardrails |

Prefer local, ephemeral clusters, or independent sandboxes. Do not run fault injection directly in production simply because staging "is not like production." If a production canary is required, it is a controlled change activity with separate approval, small scope, and a clear stop/rollback plan.

## 3. Designing isolation boundaries

A lab needs multiple layers of boundaries. Simply naming a namespace `lab` does not guarantee complete isolation.

### Cluster and account

- Use a separate cluster, cloud account/project, or subscription for tests that can affect nodes, the control plane, networking, or managed services.
- Do not use production kubeconfig, production service accounts, or cloud credentials with write access to real environments.
- Do not share state stores, databases, queues, secrets, KMS keys, or object storage containing production data.
- Check VPC/VNet peering, VPNs, private endpoints, and routes before running network faults.
- Limit quotas at the account/project level so a single test cannot consume shared budget or quotas.

### Namespace and workload

For pod/application-level tests in a lab cluster:

- Use a dedicated namespace, such as `alerting-practice-lab`.
- Attach identifying labels such as `environment=lab`, `lab_id=alerting-001`, `owner=platform-training`.
- Only target workloads with allowlist labels that have been verified prior to injection.
- Use a dedicated service account with least privilege; do not grant `cluster-admin` to lab tools unless necessary.
- Set `ResourceQuota`, `LimitRange`, and replica limits to protect the node pool.
- Use `PodDisruptionBudget` where appropriate to maintain minimum availability; note that direct pod deletion operations may bypass PDB.

### Network and dependencies

- Block unnecessary egress by default; only allow traffic to mock services, lab DNS, and designated telemetry endpoints.
- Use mocks/stubs for payments, identity, email/SMS, webhooks, and external SaaS.
- Do not send test traffic to production endpoints or third-party providers without approval and dedicated quotas.
- Do not inject faults into DNS, KMS, identity, or network backbones shared between staging and production.
- Set rate limits and concurrency limits on traffic generators.

### Data and secrets

- Use synthetic or anonymized data; do not copy customer data into the lab without an approved process.
- Use dedicated secrets with expiration and scope restricted to the lab.
- Do not write tokens, credentials, or sensitive payloads into logs, dashboards, traces, or notifications.
- Delete test data according to the retention policy after completion and verify no unintended copies remain.

## 4. Setting blast radius limits before injecting faults

Blast radius is the maximum scope that can be affected by an experiment. Limits must be defined before running, not after signs of an incident appear.

Common limit dimensions to record:

| Limit dimension | Example limit | Verification method |
|---|---|---|
| Workload | One deployment with label `lab_id=alerting-001` | Inspect selector and actual pod list |
| Replica | Maximum of one pod affected at a time | Check target count before and during the test |
| Namespace | `alerting-practice-lab` only | Verify namespace and cluster context |
| Region/zone | One sandbox region/zone | Check node labels and cloud resource location |
| Traffic | Maximum 20 requests/second from generator | Limit at the generator and lab gateway |
| Duration | Maximum 60 seconds per fault | Use TTL/auto-expiry in the injection tool |
| Concurrency | One active fault running | Experiment lock or run coordinator |
| Resource | CPU/memory/queue with quotas | ResourceQuota, LimitRange, and saturation metrics |
| Network | Only between two lab workloads | Network policies and flow logs |
| Notification | Sandbox receiver, do not page production | Verify routes, contact points, and test addresses |

These numbers are examples and must be adjusted to match actual capacity and lab objectives. Record both normal operating limits and emergency stop thresholds. If you cannot prove that the fault only touches allowlisted targets, do not start the experiment.

## 5. Mandatory safety rules

Before each test, verify the following conditions:

1. **Owner:** an accountable owner for the lab and someone with authority to abort the test.
2. **Scope:** target cluster, namespace, workload, region, and dependencies are defined.
3. **Isolation:** no unintended access path to production or real data.
4. **Permissions:** fault injection tools have only the permissions required within the lab scope.
5. **Time limit:** the fault has automatic expiration (TTL) and a manual removal method.
6. **Observability:** independent dashboards/metrics exist to observe impact and recovery status.
7. **Notification:** all pages are routed to a sandbox receiver or exercise participants.
8. **Abort criteria:** stop thresholds are agreed upon in advance and can be executed immediately.
9. **Recovery:** clear procedures exist to restore workloads, configs, traffic, and data.
10. **Communication:** relevant teams know the schedule, scope, and how to contact the coordinator.

Do not start if there is no owner, no kill switch, no way to observe impact, or no known recovery path.

## 6. Building guardrails in Kubernetes

The examples below illustrate resource limits for a lab namespace. Adjust them based on your actual cluster size and workloads.

```yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: alerting-lab-quota
  namespace: alerting-practice-lab
spec:
  hard:
    requests.cpu: "2"
    requests.memory: 4Gi
    limits.cpu: "4"
    limits.memory: 8Gi
    pods: "10"
    services: "5"
    persistentvolumeclaims: "2"
```

Default container limits can be set using a LimitRange:

```yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: alerting-lab-limits
  namespace: alerting-practice-lab
spec:
  limits:
  - type: Container
    defaultRequest:
      cpu: 100m
      memory: 128Mi
    default:
      cpu: 500m
      memory: 512Mi
```

These examples only limit declared resources within the namespace; they do not isolate the kernel, node, network plugin, or control plane. For tests that could affect nodes or cluster-wide resources, use a separate sandbox cluster.

### Default-deny NetworkPolicy

A default-deny policy can establish an initial boundary:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-all
  namespace: alerting-practice-lab
spec:
  podSelector: {}
  policyTypes:
  - Ingress
  - Egress
```

This policy can also block DNS and telemetry unless appropriate allow rules are added. Test it with your CNI because NetworkPolicy requires plugin support. Only allow egress to lab DNS, mock dependencies, and designated monitoring endpoints; do not add a broad `0.0.0.0/0` rule just to make a test pass.

## 7. Access permissions and fault injection tools

Fault injection tools can hold elevated privileges, especially when manipulating nodes, networking, or the cluster. Design permissions according to these principles:

- One dedicated service account per test type.
- Grant permissions only on the lab namespace for workload-level tests.
- Do not grant permissions to modify namespaces, CRDs, admission policies, or cluster networking unless needed.
- If a tool requires cluster-scoped permissions, deploy it in a separate sandbox cluster.
- Do not use personal user credentials as long-lived automated credentials.
- Retain audit logs of who created, who approved, target selectors, start/end timestamps, and results.
- Revoke temporary permissions after the test or upon expiration.

Before using Chaos Mesh, Litmus, or similar tools, verify the version, RBAC permissions, selector semantics, TTL, behavior during controller restarts, and cleanup mechanisms. Do not assume every tool handles PDBs or resource cleanup the same way.

## 8. Classifying faults by risk level

Choose the smallest fault sufficient to validate the hypothesis.

| Fault type | Test example | Primary risk | Recommended lab scope |
|---|---|---|---|
| Application error | Mock API returns 5xx briefly | Creates synthetic errors at the service | One mock endpoint or one lab workload |
| Latency | Add 100–300 ms to a simulated dependency | Timeouts and retries increase | One route between two lab services |
| Packet loss | Drop a small percentage of packets on lab network | Connection resets, retransmits, latency | One pair of pods in a dedicated cluster |
| Pod termination | Terminate one lab replica | Reduced capacity, rescheduling | One pod, with spare replicas and appropriate PDB |
| CPU pressure | Bounded CPU stress | Node saturation, noisy neighbor | Container with CPU limit in a dedicated cluster |
| Memory pressure | Capped memory increase | OOMKill, eviction | One lab container with a low memory limit |
| Queue delay | Pause simulated consumer | Backlog and message age increase | Dedicated queue, synthetic data, and bounded quota |
| DNS failure | Return NXDOMAIN/timeout from mock DNS | Service discovery failure | Lab-dedicated DNS zone |
| Node failure | Drain or simulate node loss | Many workloads rescheduled | Ephemeral cluster or sandbox node pool |
| Control-plane failure | Simulate API server/etcd degradation | Cluster-wide coordination loss | Single-use cluster only, following a dedicated runbook |

Do not use a cluster-level fault to test a pod-level alert if a pod fault is enough to prove the rule works. Do not attempt to break shared DNS, identity, KMS, etcd, storage backends, or shared networks on a cluster running non-lab workloads.

## 9. Planning an experiment before running

Each experiment needs a short, reviewable, and reproducible specification:

| Field | Content to record |
|---|---|
| Experiment ID | Unique identifier for the test |
| Hypothesis | What is predicted when the fault is injected? |
| Objective | Capability or alert behavior to verify |
| Target | Exact cluster, namespace, workload, dependency, and selector |
| Fault | Fault type, intensity, duration, and max target count |
| Expected signals | Expected metrics, alert states, notifications, and user SLI |
| Guardrails | Traffic, latency, error ratio, resource, and blast radius limits |
| Abort criteria | Automated or operator-triggered stop conditions |
| Recovery | How to remove the fault and verify recovery state |
| Owner/approver | Runner, observer, and approver |
| Time window | Start time, end time, and buffer time |
| Evidence | Dashboards, events, alert notifications, logs, and results |

The hypothesis should be falsifiable, for example: "When one pod of `demo-api` in the lab namespace receives 200 ms added latency for 60 seconds, service p95 latency will rise, the warning alert will fire within 3 minutes, and no notification will reach production receivers."

## 10. Defining blast radius and stop thresholds

Set stop thresholds prior to injection. They may include:

- Lab service error ratio exceeds the defined limit.
- p95/p99 latency exceeds the maximum threshold for consecutive evaluation windows.
- Ready replica count drops below the minimum floor.
- CPU, memory, disk, or connection pools approach protective limits.
- Queue age/backlog exceeds safe processing capacity.
- Traffic exceeds rate/concurrency limits.
- Fault appears on a target outside the allowlist.
- Telemetry/monitoring loss prevents assessing impact.
- Any production notification is sent or real users are affected.
- Maximum duration expires or the owner requests a stop.

Thresholds must be sensitive enough to stop before the lab causes harm. If a stop condition occurs, prioritize removing the fault and recovering before continuing to collect evidence. Do not extend a fault to "get more data" after a guardrail has been breached.

### Kill switch

Prepare at least two ways to stop:

1. **Automatic expiry:** the fault automatically expires after a short TTL, even if the operator loses connection.
2. **Manual abort:** the coordinator can disable the experiment or remove the fault immediately.

For controller-based tools, know how to handle cases where the controller stops working while the fault remains active in the data plane. You may need to delete the experiment resource, restore network rules, or restart workloads per the runbook. Test the kill switch before the real exercise.

## 11. Preflight checks before fault injection

Perform these checks in order:

1. Verify the kube context/cloud account is the approved sandbox.
2. Verify the target namespace, cluster, and region.
3. List targets using the selector; verify every target has the correct `lab_id`.
4. Verify no production pod/service appears in the target list.
5. Verify ResourceQuota, LimitRange, NetworkPolicy, and RBAC.
6. Verify PDBs, replica counts, readiness, and node capacity.
7. Confirm the traffic generator only calls mock endpoints.
8. Verify dashboards, scrape coverage, alert evaluator, and sandbox receiver.
9. Verify TTL, manual abort, and on-duty observer.
10. Record the pre-test baseline and notify participants.

If any step cannot be confirmed, stop at preflight. Do not rely on "looks right" as proof for cluster context or target selectors.

## 12. Example of safe Kubernetes target verification

Before applying a fault to a workload, verify context and namespace with read-only commands:

```bash
kubectl config current-context
kubectl get namespace alerting-practice-lab --show-labels
kubectl get pods -n alerting-practice-lab -l lab_id=alerting-001 -o wide
kubectl get resourcequota,limitrange,networkpolicy -n alerting-practice-lab
kubectl get pdb,deployments -n alerting-practice-lab
```

Manually verify that the context is the sandbox cluster, the namespace has the right lab labels, the listed pods are simulated workloads, and policies are active. Do not proceed if the first command returns a production context or the target list contains workloads outside the exercise.

Do not use broad selectors like `app!=something` or select all pods in the cluster. Use explicit allowlist labels, such as `lab_id=alerting-001,app=demo-api`, and limit to one target at a time.

## 13. Progressive fault escalation order

Start with the lowest-risk test and only increase intensity once previous results are verified:

1. **Dry run:** verify selectors, policies, and plan; inject no fault.
2. **Synthetic signal:** emit synthetic metrics/logs to test rules and notifications without disrupting workloads.
3. **Application-level fault:** mock returns errors or latency for a lab request path.
4. **Single replica fault:** affect one pod briefly and observe readiness/service SLI.
5. **Dependency fault:** slow down or fail only a mock dependency in the lab network.
6. **Resource pressure:** apply CPU/memory stress to a single container with quotas and TTL.
7. **Node/cluster experiment:** only on an ephemeral cluster, with a recovery plan and administrative authority.

Pause after each level to check evidence, alert states, notifications, and recovery. Do not run multiple fault types concurrently when the goal is to establish cause-and-effect relationships.

## 14. Lab example: testing alerts when a dependency is slow

### Objective

Verify that a service detects increased dependency latency, sends notifications to the sandbox receiver, and retries do not generate uncontrolled load.

### Scope

- Cluster: ephemeral Kubernetes sandbox.
- Namespace: `alerting-practice-lab`.
- Workloads: `demo-api` and `mock-payment` labeled `lab_id=alerting-001`.
- Traffic: generator capped at 10 requests/second.
- Fault: inject 200 ms latency on the call path to `mock-payment`.
- Duration: maximum 60 seconds, one fault at a time.
- Notification: `alerting-lab-receiver`, no production pager.

### Expected signals

- Dependency p95 latency rises above baseline.
- `demo-api` timeouts/retries increase, but the retry budget keeps attempts within limits.
- Service p95 may rise; error ratio only increases if deadlines are exceeded.
- Dependency latency alert transitions to pending/firing per the configured rule.
- Notification includes runbook and labels `environment=lab`, `lab_id=alerting-001`.

### Stop conditions

- Traffic generator exceeds 10 requests/second.
- Retry ratio exceeds the pre-set limit.
- Ready replicas drop below the minimum floor.
- Fault leaks to endpoints outside `mock-payment`.
- Reliable telemetry data is lost.
- 60-second TTL expires or observer requests a stop.

### Recovery

1. Remove latency injection or let the TTL expire.
2. Verify `mock-payment` returns to baseline latency.
3. Verify retries and timeouts return to normal levels.
4. Verify service SLI, resolved alert, and resolved notification at the sandbox receiver if configured.
5. Save dashboard snapshots, event timeline, and comparison results.

## 15. Lab example: testing a single pod restart

The objective is to verify that the service alert does not mistake a valid single pod restart for a full service outage.

Before testing, verify that the deployment has sufficient Ready replicas, an appropriate PDB, no other rollout in progress, and normal service SLIs. Select only one pod on the lab allowlist. Prefer a fault injector that supports explicit selectors, `maxTargets=1`, short TTL, and honors disruption policies.

If manual action in a dedicated cluster is necessary, first list and confirm the exact pod name:

```bash
kubectl get pods -n alerting-practice-lab -l lab_id=alerting-001,app=demo-api -o wide
```

Only an operator who has verified context and target may execute termination on that exact single lab pod. Do not run broad selector deletions on shared clusters. Note that direct `kubectl delete pod` commands can bypass PodDisruptionBudgets; therefore, do not use this method to test PDBs. On shared clusters, do not perform manual pod deletion without an approved disruption procedure.

Observations to check:

- The affected pod changes state and is replaced by the controller.
- Remaining replicas continue serving requests.
- Service-level success rate and latency stay within defined limits.
- Node/workload alerts may record the event, but service pages only fire if user impact breaches policy.
- After the new pod is Ready, replica count and metric series stabilize.

## 16. Lab example: testing the alert pipeline without breaking the service

Not every test requires fault injection. To verify alert rules, grouping, inhibition, and routing, you can emit synthetic alerts or test metrics in the lab environment.

Procedure:

1. Create a test metric with labels `environment=lab` and a dedicated `lab_id`.
2. Create an alert rule matching only the lab allowlist labels.
3. Trigger the firing condition briefly.
4. Verify the alert evaluator evaluates the rule and creates the alert instance.
5. Verify grouping/inhibition works according to the defined scenario.
6. Verify the notification reaches the sandbox receiver with the right summary, labels, and runbook.
7. Remove the test metric or let the test series expire; verify the alert resolves.
8. Verify no notification reaches production receivers.

This method tests most of the alerting pipeline without degrading service availability. Only use real fault injection when you need to validate application, dependency, or infrastructure behavior under failure.

## 17. Risk modeling for an experiment

Risk can be scored by likelihood of impact and severity of consequences. A simple matrix:

| Likelihood | Low impact | Medium impact | High impact |
|---|---|---|---|
| Low | Can execute in lab per checklist | Requires owner review | Requires separate approval and narrow scope |
| Medium | Requires duration/target limits | Requires observer and clear abort criteria | Do not run without dedicated sandbox and tested recovery |
| High | Reduce intensity or replace with synthetic test | Replace with a smaller fault if possible | Do not execute in environments with non-lab workloads |

Risk assessment must account for indirect impacts: shared cloud quotas, egress costs, provider rate limits, noisy neighbors, alert fatigue, test data, and recovery time. Do not evaluate solely based on the number of affected pods.

## 18. Emergency stop conditions

The coordinator must stop immediately if any of the following occur:

- Actual targets do not match the allowlist or the fault hits the wrong namespace/cluster.
- Signs of impact on production, real tenants, or external services.
- Service SLI breaches the agreed stop threshold.
- Ready replicas, node capacity, or queue headroom drops below protective floors.
- The fault does not expire when the TTL ends.
- The injector tool loses state or it is unclear where faults are currently applied.
- Telemetry loss makes it impossible to verify blast radius.
- A production receiver receives an unplanned page.
- Any participant or relevant owner requests an abort.

When aborting: stop the traffic generator, remove the fault, restore configurations, verify service and dependencies are healthy, then communicate status. Do not continue the test to complete the script once a stop condition is triggered.

## 19. Recovery and rollback

Recovery is part of lab design, not an afterthought once the experiment ends.

Before running, define:

- How to disable the fault injector and delete the experiment resource.
- How to restore replicas, deployments, configs, network rules, and quotas.
- How to stop/throttle the traffic generator.
- How to confirm mock dependencies have returned to normal state.
- How to handle queue backlogs and retried messages.
- How to reset test data or recreate the ephemeral environment.
- Who is responsible for verifying recovery.

Recovery sequence:

1. Stop load generation and fault injection.
2. Verify no fault rules, stress processes, or network manipulations remain active.
3. Restore deployments/replicas/configs to the recorded baseline.
4. Wait for readiness and health checks to stabilize.
5. Check service SLI, dependency metrics, queue age, and resource saturation.
6. Check alert states and notification delivery.
7. Confirm test data causes no lingering side effects.
8. Owner signs off that the environment is clean for the next exercise.

Do not rely solely on pods being Ready to conclude recovery. Check end-to-end transactions and independent telemetry.

## 20. Post-lab cleanup

After recovery is verified:

- Delete experiment resources, temporary NetworkPolicies, and test-only configurations.
- Revoke temporary service accounts, tokens, and permissions.
- Delete or expire secrets, test data, and queue backlogs per plan.
- Stop traffic generators, mock services, and background jobs.
- Remove temporary alert rules, test receivers, and related silences.
- Verify no stray billable cloud resources, load balancers, volumes, or IPs remain.
- Store required evidence per retention policy without storing sensitive data.
- Update inventory if the lab created or modified alert rules.

Do not delete logs/audit evidence required for investigation or compliance. Cleanup is only complete once the owner confirms no active faults or unexpected test resources remain.

## 21. Observations and evidence to collect

A lab should retain enough evidence to answer the hypothesis:

- Pre-injection baseline: service SLI, latency, error ratio, replica count, and resource usage.
- Experiment ID, owner, approver, target selector, and timestamps.
- Fault type, intensity, TTL, and actual start/end times.
- Metrics/logs/traces throughout the test.
- Alert state transitions: Normal, Pending, Firing, Resolved, or Error/No Data.
- Notification payload, receiver, delivery time, and ACK.
- Actual impact versus expected blast radius.
- Recovery duration and recovery steps taken.
- Deviations, unknowns, and action items.

Attach consistent timestamps (UTC or a specified timezone) to align timelines across the injector, application, monitoring, and notification provider.

## 22. Evaluating results and updating the alert strategy

After each exercise, answer:

1. Was the initial hypothesis confirmed?
2. Which alerts fired, which did not, and did that match expectations?
3. Were there duplicate notifications, misroutes, or overly broad inhibitions?
4. Did the on-call responder have enough context and runbook guidance to act?
5. Were any metrics or telemetry missing that prevented determining the blast radius?
6. Did the fault leak beyond the target or cause greater impact than expected?
7. What were the detection, ACK, mitigation, and recovery times?
8. Which rules, thresholds, labels, routes, runbooks, or lab guardrails need adjustment?

Each improvement needs an owner and a due date. Do not change thresholds just to make the lab "pass"; base changes on SLOs, user impact, and real evidence.

## 23. Practice lab design checklist

### Before running

- [ ] Measurable objective and hypothesis.
- [ ] Environment/cluster/account confirmed as an approved lab or sandbox.
- [ ] No unauthorized production credentials, data, or dependencies in scope.
- [ ] Namespace, workload, region, and selector allowlist are explicit.
- [ ] Least-privilege RBAC and service account.
- [ ] ResourceQuota, LimitRange, NetworkPolicy, and cloud quotas checked.
- [ ] Replica floor, PDB, and node capacity verified.
- [ ] Traffic generator and dependency mocks have rate/concurrency limits.
- [ ] Fault has TTL, manual abort, and tested kill switch.
- [ ] Dashboards, telemetry, and sandbox receiver are operational.
- [ ] Blast radius, stop conditions, owner, and approver agreed upon.
- [ ] Recovery/rollback documented and understood by the executor.

### During execution

- [ ] Only one fault applied at a time unless otherwise planned.
- [ ] Actual targets remain within the allowlist.
- [ ] Impact, SLI/SLO, resources, and notifications monitored continuously.
- [ ] Traffic, duration, concurrency, and resource limits not exceeded.
- [ ] Abort immediately if stop criteria are met or telemetry becomes unreliable.
- [ ] Timestamps, states, and all intervention decisions recorded.

### After execution

- [ ] Fault and traffic generator stopped.
- [ ] Workloads/configs/network/dependencies recovered.
- [ ] End-to-end SLI and alert states verified.
- [ ] Notifications reached only intended receivers.
- [ ] Temporary credentials/resources/test data handled.
- [ ] Evidence and timeline saved per retention policy.
- [ ] Action items have owners and due dates.
- [ ] Lab confirmed clean and ready for the next exercise.

## 24. Sample lab plan template

```yaml
experiment:
  id: alerting-lab-dependency-latency-001
  objective: Verify dependency latency alert and sandbox routing
  environment: isolated-kubernetes-sandbox
  owner: platform-training
  approver: sre-lab-lead
  target:
    namespace: alerting-practice-lab
    labels:
      lab_id: alerting-001
      app: demo-api
    max_targets: 1
  fault:
    type: dependency_latency
    dependency: mock-payment
    added_latency: 200ms
    max_duration: 60s
  limits:
    traffic_rps: 10
    concurrent_faults: 1
    min_ready_replicas: 2
    notification_receiver: alerting-lab-receiver
  abort_if:
    - target_outside_allowlist
    - telemetry_unavailable
    - production_notification_sent
    - ready_replicas_below_minimum
    - fault_exceeds_ttl
  recovery:
    - disable_fault
    - stop_traffic_generator
    - verify_dependency_baseline
    - verify_service_sli
    - verify_alert_resolved
```

This is an illustrative plan schema, not a manifest for a specific chaos framework. The execution tooling must translate these fields into the proper configuration format, validate selectors before running, and ensure TTL/abort are enforced independently of the operator's session.

## 25. Common lab design mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Only creating a dedicated namespace inside a production cluster | Faults can affect shared nodes, CNI, or control plane | Use an ephemeral cluster for infrastructure faults |
| Using broad selectors | Accidentally impacts non-lab workloads | Allowlist labels and verify target list before running |
| Missing TTL | Fault persists after operator disconnects | Auto-expiry and manual kill switch |
| No independent telemetry | Cannot tell how far the fault spread | Dashboards/monitoring external to the tested target |
| Using real providers for dependency failure tests | Unintended traffic, cost, or side effects | Mocks/stubs and isolated accounts |
| Routing pages to production pagers | Causes alert fatigue or pages wrong on-call | Sandbox receivers and mandatory lab labels |
| Running multiple faults simultaneously | Cannot isolate root cause or blast radius | One hypothesis/fault per run |
| No recovery plan | Lab ends while environment stays broken | Document and rehearse rollback beforehand |
| Using real data | Leaks or corrupts user data | Synthetic data and lab credentials |
| Cleaning up before verifying recovery | Loses evidence or leaves stray faults | Recovery check before cleanup |

## 26. Repeatable operating workflow

A repeatable and auditable practice cycle:

1. **Design:** write objective, hypothesis, target, fault, and expected signals.
2. **Isolate:** create dedicated lab environment, permissions, network, and data.
3. **Bound:** set blast radius, resource, traffic, duration, and concurrency limits.
4. **Prepare:** verify telemetry, receiver, stop conditions, kill switch, and recovery.
5. **Approve:** owner and authority confirm the scope.
6. **Inject:** start with minimum intensity and a single fault.
7. **Observe:** track SLI/SLO, resources, alert states, and notifications.
8. **Abort or recover:** stop immediately if a guardrail is hit; otherwise end on TTL and recover.
9. **Verify:** confirm service, dependency, alert pipeline, and data return to expected states.
10. **Review:** save evidence, update runbooks/alert rules, and create action items.
11. **Clean:** revoke permissions, delete test resources, and verify a clean environment.

A practice lab is valuable when it produces evidence that the system detects, notifies, and recovers as designed. Good isolation, bounded blast radius, TTL-limited faults, clear stop conditions, and prepared recovery enable operations teams to learn from simulated incidents without turning a practice exercise into an unintended outage.
