# Desired State, Actual State, and the Reconciliation Loop

In application deployment, declaring which version needs to run only describes what the system should achieve. At that moment, servers or container clusters may still be running the old version, missing instances, yet to pull the image, or not yet ready to receive traffic. Therefore, a deployment platform needs to continuously observe the current state, compare it against the requested state, and execute the necessary changes. This mechanism is commonly called the **reconciliation loop**.

In DEVOPS_DEPLOYMENT_FUNDAMENTALS, understanding the relationship between desired state and actual state explains how a deployment is maintained after the initial command, how the system handles drift, and why "deployment request submitted" does not mean "application ready."

## 1. Two Perspectives on System State

**Desired state** describes the outcome that an operator or pipeline asks the platform to maintain. It is typically expressed in declarative configuration, a deployment record, or a resource specification. For instance, a service needs to run three replicas, use the image `orders-api:2.3.1`, expose port 8080, and receive traffic only when readiness checks succeed.

**Actual state** is what the platform observes at the present moment. Only two of the three replicas might be running, one instance might still run the old image, a new process might not have passed its readiness check yet, or a node might be disconnected. Actual state is collected from resources, processes, schedulers, health checks, and related components.

The two states are related, but they do not necessarily match immediately after a change request:

| Aspect | Desired State | Actual State |
|---|---|---|
| Replica count | 3 instances | Currently only 2 instances are ready |
| Version | `orders-api:2.3.1` | One instance is still running `2.3.0` |
| Health | Instances must pass readiness | One instance is starting up and not yet receiving traffic |
| Traffic | Send requests only to ready instances | Load balancer currently has 2 valid endpoints |
| Configuration | Use declared production configuration | One instance still holds the old configuration |

Desired state represents authoritative intent; actual state provides evidence of what is happening. The platform needs both to decide the next action and to let operators know where deployment progress stands.

## 2. How Does the Reconciliation Loop Work?

The reconciliation loop is a recurring cycle of reading the target, observing the system, identifying drift, and acting to reduce that drift. After each action, the platform observes again because results may take time to appear or may differ from expectations.

```mermaid
flowchart TD
    A[Read desired state] --> B[Observe actual state]
    B --> C[Compare and compute drift]
    C --> D{Converged?}
    D -- Yes --> E[Record state and keep monitoring]
    E --> A
    D -- No --> F[Execute corrective action]
    F --> G[Wait for system update]
    G --> B
```

A specific cycle typically includes these steps:

1. **Read target:** the controller or orchestrator fetches the desired configuration, such as replica count, image version, network settings, and health check policy.
2. **Observe reality:** the system inspects existing resources, process statuses, running versions, health check results, and published endpoints.
3. **Compute drift:** compares each attribute to identify what is missing, excess, or different from the specification. For example: three replicas are needed, but only two are ready.
4. **Select action:** creates missing replicas, replaces failed instances, updates configuration, or waits for a dependency to become ready. Actions must respect resource limits and deployment policies.
5. **Re-observe:** after an action is issued, the system does not assume it succeeded. It continues checking the outcome in subsequent loops.

The cycle continues until the actual state satisfies the desired conditions, or the platform identifies an error or blocking condition requiring human intervention. The reconciliation loop also continues after a deployment completes to detect and handle drift arising during operations.

## 3. Convergence: When the Two States Align

**Convergence** is the process by which the actual state moves closer to and eventually satisfies the desired state. Once converged, managed attributes match the declared configuration. For example, the service has all three replicas at the right version, replicas pass readiness checks, and valid endpoints are published.

Convergence rarely happens instantaneously. Pulling images, provisioning machines, starting processes, loading configuration, and checking dependencies all take time. A deployment request may first be accepted, then transition through statuses such as `Progressing`, `Available`, or `Degraded` depending on the platform. Specific labels vary, but the common principle is distinguishing an acknowledged request from an achieved result.

Not all attributes converge at the same time. For example, a new instance may have been created but not yet ready; the running replica count may be right, but the load balancer has not updated endpoints yet. Therefore, completion criteria must clearly define which attributes must hold and which conditions prove the application is capable of serving.

Convergence also does not mean the system stays static forever. Nodes can fail, processes can crash, or dependency configurations can change. The reconciliation loop detects new drift and continues steering the system back toward the requested state.

## 4. Example: Maintaining Three Replicas of a Service

Suppose the operations team declares that `orders-api` requires three replicas of the image `orders-api:2.3.1`:

```yaml
service: orders-api
desiredReplicas: 3
image: orders-api:2.3.1
port: 8080
readinessProbe:
  path: /ready
```

This is an illustrative configuration example showing attributes to maintain, not a complete manifest for a specific platform.

Initially, the actual state might be three replicas of version `2.3.0`. When the desired configuration changes to `2.3.1`, the controller detects version drift and starts updating according to the rollout policy. A new replica is created and started. While the application has not passed its readiness check, that replica is not considered ready to receive traffic.

Once the new replica passes its check, the controller or orchestrator continues updating the remaining replicas within rollout limits. If an old replica stops before a new one is ready, available capacity may temporarily drop. The platform observes that state and continues reconciling within configured `maxUnavailable` or equivalent policy limits.

When the rollout finishes, the actual state has three replicas of `2.3.1`, all meeting readiness conditions, and valid endpoints are published. At that point, the relevant attributes have converged with the desired state. If a replica fails later, the reconciliation loop can create a replacement to restore the required count.

## 5. Declarative State vs. Imperative Step-by-Step Instructions

There are two common ways to describe system changes:

| Approach | Request Content | Tool Responsibility |
|---|---|---|
| Imperative | Describes actions to perform, such as running a command to add one instance or update an image | Executes the specified action; the operator or script usually has to decide the next step |
| Declarative | Describes the outcome to achieve, such as the service must have three replicas of image version 2.3.1 | Compares actual state with the target and determines actions to reduce drift |

With the declarative approach, operators focus on the outcome and let the controller decide the specific operations. This fits systems that need to maintain state over the long term, as the controller can handle crashed instances or drifted configuration after the initial deployment.

Both approaches can appear in the same workflow. A pipeline can run an imperative command to update the desired configuration; thereafter, the controller continuously reconciles actual resources to match that configuration. The update command is the initiating action, while the reconciliation loop sustains the result.

## 6. Drift: When Actual State Diverges from Configuration

**Drift** is a discrepancy between the actual state and the desired state or managed configuration. Drift can arise from manual operations, out-of-band changes outside the pipeline, infrastructure failures, crashed processes, deleted resources, or unexpected updates to dependent systems.

For example, the configuration requires three replicas, but an operator manually deletes one instance to investigate an incident. On the next observation cycle, the controller detects only two replicas remaining and may create a replacement instance. Another example is someone modifying an environment variable directly on a host; if the declarative configuration still holds the old value, the controller or configuration management tool may restore the declared value.

Automated drift remediation needs a clear policy. Some changes should be automatically reverted to standard configuration; others may be emergency mitigations that need to be preserved for investigation. If the platform immediately overwrites every manual change, operators can lose the ability to mitigate incidents. If the platform ignores drift, the system can silently run with the wrong configuration. Therefore, you must define the source of truth, modification permissions, exceptions, and drift logging.

Measures to curb drift include storing configuration in version control, restricting direct change permissions, logging actions, running periodic drift detection, and requiring changes to flow through a controlled pipeline. When emergency actions are needed, the team should document the change and sync the canonical configuration afterward.

## 7. Retries, Idempotency, and Limits of the Reconciliation Loop

In distributed environments, an action can fail transiently because a node disconnects, a registry is unreachable, or a resource is not yet ready. Controllers often need to retry on the next cycle. This makes **idempotency** critical: applying the same request multiple times must not produce unintended side effects.

For example, the requirement "ensure there are three replicas" can be re-evaluated many times. If three replicas already exist, the next loop should not create a fourth. Conversely, a non-idempotent command like "add one more replica" sent repeatedly can keep increasing the instance count. Controller design must be based on target state and safely repeatable operations.

The reconciliation loop also has limits:

- **Unreachable targets:** insufficient resources, non-existent images, or invalid configurations prevent convergence. The platform must surface error conditions rather than retrying infinitely without feedback.
- **Unready dependencies:** databases, DNS, networking, or external services can prevent an application from passing readiness checks. Controllers must observe dependency readiness and avoid shifting traffic prematurely.
- **Multiple controllers writing concurrently:** two systems managing the same attribute with conflicting target values can continuously overwrite each other, creating an oscillation loop. Each attribute needs a single clear owner.
- **Non-reversible changes:** database schema updates or data mutations may not be undone simply by reverting the image version. Separate data compatibility and rollback/roll-forward plans are required.
- **High-impact corrective actions:** automated deletion, replacement, or traffic shifting can cause outages if policies do not bound scope and rate.

A well-designed controller rate-limits retries, logs actionable errors, applies appropriate timeouts or failure thresholds, and exposes observable status. When intervention is needed, operators must be able to see the current target, existing drift, the latest action taken, and why convergence has stalled.

## 8. Observing Reconciliation Progress and Confirming Completion

To know whether a deployment has converged, the operations team needs to track both desired and actual states. Useful information typically includes:

- Requested version and configuration, along with the timestamp or revision of the change.
- Desired resource count, current resource count, and ready resource count.
- Rollout status, readiness, health checks, and endpoints currently receiving traffic.
- Resource creation, replacement, restart, or deletion events.
- Controller errors, retry counts, wait durations, and reasons for non-convergence.
- Operational metrics after shifting traffic, such as error rate, latency, and resource utilization.

Completion criteria should combine resource state with actual serving capability. For example, "three containers created" is not enough if one container is crash-looping or cannot reach the database. You must confirm that replicas pass readiness, traffic is routed properly, and key metrics remain within acceptable bounds.

When state fails to converge within the expected timeframe, the team should inspect the desired configuration, actual differences, recent events, and dependencies. If the root cause is a bad release, the rollout can be halted and rolled back or rolled forward per plan. If the cause lies in resources, networking, or data, the failing layer must be addressed before proceeding.

Desired state, actual state, and the reconciliation loop form the foundation of the declarative deployment model. They enable systems to self-heal from handleable drift while providing operators with evidence to confirm that a deployment has met its target and is safe to continue serving users.
