# Messaging Topology Operator and Provisioning Resources via Manifests

> **Chapter:** Deployment  
> **Technologies:** RabbitMQ, Kubernetes, RabbitMQ Cluster Kubernetes Operator, RabbitMQ Messaging Topology Operator, AMQP 0-9-1, and Spring AMQP.  
> **Goal:** Declare exchanges, queues, bindings, virtual hosts, policies, users, and permissions using controlled manifests; verify reconciliation status and prevent accidental data deletion.

## 1. Problem: What Are the Limits of Applications Creating Topology at Startup?

An ordering system has three microservices:

- `order-api` publishes `orders.created` events to a topic exchange.
- `order-worker` consumes the main queue and ACKs after committing the database transaction.
- `order-ops` monitors the dead-letter queue for unprocessable messages.

Early on, each app calls `exchangeDeclare`, `queueDeclare`, `queueBind`, or lets Spring AMQP `RabbitAdmin` auto-declare `Exchange`, `Queue`, and `Binding` beans on connect.

That model suits small setups, yet moving into Kubernetes with many services raises tough questions:

1. Who **owns** each queue, exchange, binding, and policy?
2. Which applications get `configure` permissions to create or modify broker resources?
3. When scaling to 10 replicas, should all 10 replicas try to redeclare the same topology?
4. If an incompatible queue type or parameter changes, who validates it before rollout?
5. When a microservice is removed or a Helm release is deleted, should queues holding messages stay or be deleted?
6. How do you review, version, audit, and redeploy topology via GitOps without manual clicks in the UI?

The **RabbitMQ Messaging Topology Operator** solves most **declarative messaging resource management** needs on Kubernetes. Instead of running admin commands inside every app, you declare Custom Resources (CRs) with `apiVersion: rabbitmq.com/v1beta1`. The Operator watches desired state and talks to RabbitMQ to bring actual resources into alignment.

### Expected Outcomes After This Lesson

- Distinguish the **RabbitMQ Cluster Operator** from the **Messaging Topology Operator**.
- Author valid `Vhost`, `Exchange`, `Queue`, `Binding`, `Policy`, `User`, and `Permission` manifests.
- Target topology objects to the right `RabbitmqCluster` via `spec.rabbitmqClusterReference`, including cross-namespace setups.
- Apply manifests in proper phase order and verify `status.conditions`/`Ready`.
- Understand reconciliation, drift handling, immutable fields, finalizers, and `deletionPolicy`.
- Use secrets/RBAC, least privilege, and TLS to protect the management API.
- Pair Java/Spring AMQP apps with pre-provisioned topology, publisher confirms, ACKs, retries, and DLQs without auto-declaring on every replica.
- Practice updating policies, testing routing, safe rollbacks, and diagnosing Operator errors.

## 2. Two Separate Operators: Cluster vs. Topology

RabbitMQ provides **two Operators** with distinct responsibilities:

| Component | Representative Resources | What It Manages | What It Does Not Solve Automatically |
| --- | --- | --- | --- |
| **RabbitMQ Cluster Kubernetes Operator** | `RabbitmqCluster` | Pods/StatefulSet, Services, RabbitMQ node configs, storage, rollouts, cluster health | Business routing design for individual services |
| **RabbitMQ Messaging Topology Operator** | `Queue`, `Exchange`, `Binding`, `Vhost`, `Policy`, `User`, `Permission`… | Declares and reconciles internal RabbitMQ topology via Management API | Provisioning CPU/disk capacity, fixing consumer logic, guaranteeing exactly-once |
| **Spring AMQP/Java Application** | `RabbitTemplate`, `@RabbitListener`, channels | Publish/consume, confirms/returns, ACKs, idempotency, and business transactions | Creating broker resources without proper permissions/configs |

```mermaid
flowchart TD
    Git["GitOps / reviewed YAML"] --> API["Kubernetes API server"]
    API --> CR1["RabbitmqCluster CR"]
    API --> CR2["Queue / Exchange / Binding / Policy / Vhost CRs"]
    CR1 --> CO["RabbitMQ Cluster Operator"]
    CO --> Cluster["RabbitMQ Pods, Service, PVC, Cluster"]
    CR2 --> TO["Messaging Topology Operator"]
    TO -->|"Management HTTP API + credentials"| Cluster
    App["Java / Spring AMQP services"] -->|"AMQP/TLS publish + consume"| Cluster
```

**Two distinct connection paths:**

- Operator → RabbitMQ: uses the **Management HTTP API** (HTTP/HTTPS), needing admin credentials to manage resources.
- Application → RabbitMQ: typically uses **AMQP 0-9-1** (TCP/TLS) with accounts granted narrow `write`/`read` rights.

Working with a `Queue` CR does not turn the Kubernetes API into an AMQP broker. RabbitMQ still handles routing, storage, publisher confirms, consumer acknowledgements, quorum, and replication.

**Important scope note:** The Messaging Topology Operator also supports `Federation`, `Shovel`, `OperatorPolicy`, `TopicPermission`, and additional version-dependent CRDs. Those CRDs *declare RabbitMQ resources*; they do not replace installing broker plugins or designing compatible topology/networking.

## 3. Reconciliation Mechanism and Source of Truth

A Custom Resource looks like:

```yaml
apiVersion: rabbitmq.com/v1beta1
kind: Queue
metadata:
  name: orders-work
  namespace: messaging-lab
spec:
  name: orders.work
  vhost: orders
  type: quorum
  durable: true
  rabbitmqClusterReference:
    name: rabbit-lab
```

In this example:

| Field | Meaning |
| --- | --- |
| `metadata.name: orders-work` | **Kubernetes CR name** for `kubectl`, RBAC, and GitOps |
| `metadata.namespace: messaging-lab` | Namespace where the CR resides |
| `spec.name: orders.work` | **Actual queue name** inside RabbitMQ |
| `spec.vhost: orders` | Real RabbitMQ virtual host, separate from Kubernetes namespace |
| `spec.type: quorum` | Created queue type; replication is not implied if omitted |
| `spec.rabbitmqClusterReference.name` | Target `RabbitmqCluster` name |
| `status.conditions` | Reconciliation outcome updated by Operator; **never** written in manifest |

The two names do not have to match. If you rename the K8s CR while keeping `spec.name`, do not assume the Operator treats it as the same owned object: deleting the old CR can delete the real queue depending on policy.

### 3.1. Path from Git to RabbitMQ

```mermaid
sequenceDiagram
    participant Dev as Dev / GitOps
    participant K as Kubernetes API
    participant O as Topology Operator
    participant R as RabbitMQ Management API
    Dev->>K: kubectl apply Queue/Exchange/Binding
    K->>K: Validate CRD / admission webhook
    K-->>Dev: Kubernetes objects accepted
    K-->>O: Watch create/update events
    O->>R: Create/update topology
    R-->>O: HTTP result
    O->>K: Update status.conditions / observedGeneration
    Dev->>K: kubectl get / describe
    K-->>Dev: Ready=True or reconcile error
```

**`kubectl apply` succeeding only confirms the Kubernetes API accepted the CR**, not that the broker created the queue. Always inspect each CR's `Ready` condition, Operator logs when needed, and the live RabbitMQ broker.

**Event-driven reconciliation:** Per Topology Operator docs, by default the Operator reconciles when CRs are created/updated/deleted. `SYNC_PERIOD` enables periodic reconciliation, yet never assume manual edits in the RabbitMQ UI will be reverted **instantly**. Periodic reconciliation costs API/CPU load, and restoring metadata cannot bring back lost messages.

## 4. Prerequisites and Version Selection

The lab assumes:

1. A test Kubernetes cluster and `kubectl` with permissions for the needed CRDs.
2. RabbitMQ Cluster Operator running.
3. A healthy `RabbitmqCluster` named `rabbit-lab` in namespace `messaging-lab`.
4. Messaging Topology Operator installed with working webhooks/CRDs.
5. Operator can reach RabbitMQ Management API using the credential secret from the Cluster Operator.
6. Nodes have enough CPU/RAM/PVC/network; three-replica quorum queues require enough members and live majority.
7. CR creation permissions scoped by team/service, not granting `cluster-admin` to every developer.
8. Never target production queues/vhosts/clusters in this lab.

### 4.1. Checking Environment Before Applying

```bash
# Verify CRDs and Operator deployment (read-only).
kubectl get crds | grep 'rabbitmq.com'
kubectl -n rabbitmq-system get deployment messaging-topology-operator
kubectl -n messaging-lab get rabbitmqcluster rabbit-lab

# Check existing topology CRs to avoid name/ownership collisions.
kubectl -n messaging-lab get queues.rabbitmq.com
kubectl -n messaging-lab get exchanges.rabbitmq.com
kubectl -n messaging-lab get bindings.rabbitmq.com
kubectl -n messaging-lab get vhosts.rabbitmq.com
```

The `grep` command is for Bash/Linux/macOS/WSL; in PowerShell use `Select-String` or plain `kubectl get crds`. Operator Deployment/namespace names vary if installed via Helm/Kustomize; inspect your real environment.

### 4.2. Controlled Operator Installation

RabbitMQ supports installing via the release manifest (with cert-manager installed and webhook certs configured):

```bash
# INSTALL EXAMPLE: run only after reviewing release/permissions,
# with cert-manager present, on the right test cluster.
kubectl apply -f \
  https://github.com/rabbitmq/messaging-topology-operator/releases/latest/download/messaging-topology-operator-with-certmanager.yaml
```

**Production:** Never deploy `latest` arbitrarily. Pin a release version/digest and review RBAC, ServiceAccount, webhook certs, network access, and the Kubernetes/Cluster Operator/RabbitMQ compatibility matrix. Operator docs require a compatible Cluster Operator; minimum versions stated on different pages may differ due to doc updates, so check the **compatibility matrix of your exact release** rather than mixing two different versions' docs.

**Version-specific behaviors to watch:**

- From Messaging Topology Operator **1.17**, `deletionPolicy: retain` is supported on `Queue`, `Vhost`, `Federation`, and `Shovel`.
- From **1.20**, Secrets referenced by Custom Resources must carry label `rabbitmq.com/topology-operator: "true"`.
- With `importCredentialsSecret`, from **1.20** the Operator watches password/hash changes and supports direct rotation; randomly generated Secrets have a different lifecycle.
- Non-Cluster-Operator-managed RabbitMQ via `connectionSecret` is supported from **1.4**; verify release-specific limits/labels.
- `v1alpha1` fields or CRDs may be experimental: inspect the installed CRD schema in your cluster instead of copying YAML from newer releases.

## 5. Designing Business Topology Before Writing Manifests

Lab goal: events `orders.created` enter topic exchange `orders.events` and route to **quorum queue** `orders.work`. When poison messages exceed retry limits, a policy routes them to dead-letter exchange `orders.dlx` and queue `orders.failed`.

```mermaid
flowchart LR
    P["Order API producer"] -->|"routing key orders.created"| E{{"orders.events (topic)"}}
    E --> B["Binding orders.created"]
    B --> Q[("orders.work (quorum)")]
    Q -->|"deliver"| C["Order worker"]
    C -->|"ACK after DB commit"| Q
    Q -. "DLX on dead-letter" .-> D{{"orders.dlx (fanout)"}}
    D --> F[("orders.failed")]
    S["Topology Operator"] -. "declared from CRD" .-> E
    S -. "declared from CRD" .-> Q
    S -. "declared from CRD" .-> D
```

Objects to declare:

| CRD | Kubernetes Name | RabbitMQ Object | Purpose |
| --- | --- | --- | --- |
| `Vhost` | `orders-vhost` | Vhost `orders` | Logical isolation of names, permissions, and policies |
| `Exchange` | `orders-events` | Topic `orders.events` | Routes events by routing key |
| `Queue` | `orders-work` | Quorum `orders.work` | Work queue with in-cluster replication |
| `Binding` | `orders-work-binding` | `orders.events` → `orders.work` | Receives only `orders.created` |
| `Exchange` | `orders-dlx` | Fanout `orders.dlx` | Receives dead-lettered messages |
| `Queue` | `orders-failed` | Quorum `orders.failed` | Holds failed messages for investigation |
| `Binding` | `orders-dlx-binding` | `orders.dlx` → `orders.failed` | Routes DLX into DLQ |
| `Policy` | `orders-work-retry-policy` | Policy on `orders.work` | Caps redeliveries and attaches DLX |
| `User` | `orders-app-user` | Dedicated user credentials | Avoids using cluster admin account |
| `Permission` | `orders-app-permission` | Grants on vhost `orders` | Least-privilege publish/consume |

**Important boundary:** a RabbitMQ `Vhost` is **not** a Kubernetes namespace. Two K8s namespaces can target the same vhost if permitted. Designers need ownership rules so two teams never manage conflicting CRs for the same queue/policy name.

## 6. Organizing Manifest Sources in a Repository

In real projects, split manifests by clear responsibility:

```text
infra/
  rabbitmq/
    base/
      vhost.yaml
      exchanges.yaml
      queues.yaml
      bindings.yaml
      policies.yaml
      users-and-permissions.yaml
    overlays/
      dev/
      staging/
      prod/
```

This is a **suggested layout for the learner's own repo**; no files are generated by this lesson. You can compose manifests with Kustomize, Helm, or a GitOps controller. Never commit plaintext secrets into the repo; secret data must come from External Secrets/Vault/SOPS/Sealed Secrets or an approved secret manager.

Alternatively for labs, combine CRs into **one multi-document YAML separated by `---`**. The next sections show CRs individually for readability; in production, split by owner and deployment phase.

**Desired order:** healthy cluster → vhost → exchanges/queues → bindings/policies → users/permissions → applications. Kubernetes does not infer a DAG across multiple CRs in one YAML file; consecutive applies run concurrently across controllers. While the Operator retries transient dependency errors, release pipelines should wait for `Ready` with clear failure gates before advancing phases.

## 7. Complete Manifests: Vhost, Exchanges, and Queues

The examples below target `RabbitmqCluster` `rabbit-lab` in the **same namespace `messaging-lab`**. The cluster must **already exist** with at least three nodes for the quorum lab. These are **lab** manifests, not production storage/CPU recommendations.

### 7.1. Vhost

```yaml
apiVersion: rabbitmq.com/v1beta1
kind: Vhost
metadata:
  name: orders-vhost
  namespace: messaging-lab
spec:
  name: orders
  deletionPolicy: retain
  rabbitmqClusterReference:
    name: rabbit-lab
```

- `metadata.name` is the CR name; `spec.name` is the actual RabbitMQ vhost.
- `deletionPolicy: retain` applies on supporting Topology Operator versions (from 1.17). It **does not guarantee backups/data recovery**; it only controls CR deletion behavior.
- A newly created vhost does not grant permissions to app accounts automatically; separate User/Permission CRs are needed.

### 7.2. Event Exchange and DLX

```yaml
apiVersion: rabbitmq.com/v1beta1
kind: Exchange
metadata:
  name: orders-events
  namespace: messaging-lab
spec:
  name: orders.events
  vhost: orders
  type: topic
  durable: true
  autoDelete: false
  rabbitmqClusterReference:
    name: rabbit-lab
---
apiVersion: rabbitmq.com/v1beta1
kind: Exchange
metadata:
  name: orders-dlx
  namespace: messaging-lab
spec:
  name: orders.dlx
  vhost: orders
  type: fanout
  durable: true
  autoDelete: false
  rabbitmqClusterReference:
    name: rabbit-lab
```

Topic exchanges route by routing key; the fanout DLX sends dead-lettered messages to every bound queue regardless of routing key. In production, consider separate DLXs by error type/tenant so sensitive data is never routed into unauthorized queues.

### 7.3. Quorum Queues

```yaml
apiVersion: rabbitmq.com/v1beta1
kind: Queue
metadata:
  name: orders-work
  namespace: messaging-lab
spec:
  name: orders.work
  vhost: orders
  type: quorum
  durable: true
  autoDelete: false
  deletionPolicy: retain
  rabbitmqClusterReference:
    name: rabbit-lab
---
apiVersion: rabbitmq.com/v1beta1
kind: Queue
metadata:
  name: orders-failed
  namespace: messaging-lab
spec:
  name: orders.failed
  vhost: orders
  type: quorum
  durable: true
  autoDelete: false
  deletionPolicy: retain
  rabbitmqClusterReference:
    name: rabbit-lab
```

**Be careful with queue types:**

- `type: quorum` is a **declaration-time property**. Never expect an in-place change from classic to quorum on a queue holding data.
- `durable: true` and persistent publishes should pair with publisher confirms, consumer ACKs, and idempotent processing; neither creates exactly-once alone.
- Quorum queues need enough live replicas for availability; `Ready=True` on the CR does not replace monitoring quorum leaders, replica health, and majority.
- `deletionPolicy: retain` reduces the risk of deleting the queue when intentionally removing the CR, yet does not block someone with broker permissions from deleting the queue directly via the RabbitMQ API; keep backups, migrations, and runbooks.
- Changing queue type requires creating a new queue, cutting over, migrating/backfilling data, and handling duplicates—never editing `spec.type` hoping for zero disruption.

**Why not set every `x-argument` directly on the Queue?** RabbitMQ recommends **policies** for tunable parameters; optional arguments set at declaration time may be immutable or take precedence over policies, making rollouts harder. `type` must be declared intentionally; DLX/delivery-limit are configured via Policy below.

## 8. Next Manifests: Bindings and Policy

### 8.1. Main Queue Binding

```yaml
apiVersion: rabbitmq.com/v1beta1
kind: Binding
metadata:
  name: orders-work-binding
  namespace: messaging-lab
spec:
  vhost: orders
  source: orders.events
  destination: orders.work
  destinationType: queue
  routingKey: orders.created
  rabbitmqClusterReference:
    name: rabbit-lab
```

Here `source` and `destination` are the **actual RabbitMQ names** (from Exchange/Queue `spec.name`), not Kubernetes `metadata.name`. On a topic exchange, `routingKey` is a binding pattern. Only `orders.created` routes here; `orders.cancelled` does not.

### 8.2. Binding DLX to DLQ

```yaml
apiVersion: rabbitmq.com/v1beta1
kind: Binding
metadata:
  name: orders-dlx-binding
  namespace: messaging-lab
spec:
  vhost: orders
  source: orders.dlx
  destination: orders.failed
  destinationType: queue
  routingKey: ""
  rabbitmqClusterReference:
    name: rabbit-lab
```

`orders.dlx` is a **fanout exchange**, so the binding routing key does not control routing; an empty string makes the intent explicit.

### 8.3. Policy Limiting Retry Lifecycle on the Quorum Queue

```yaml
apiVersion: rabbitmq.com/v1beta1
kind: Policy
metadata:
  name: orders-work-retry-policy
  namespace: messaging-lab
spec:
  name: orders-work-retry
  vhost: orders
  pattern: "^orders\\.work$"
  applyTo: queues
  priority: 10
  definition:
    dead-letter-exchange: orders.dlx
    delivery-limit: 5
  rabbitmqClusterReference:
    name: rabbit-lab
```

In YAML **double-quoted strings**, backslashes must be escaped as `\\`. `"^orders\\.work$"` parses to regex `^orders\.work$`. With single quotes, write `'^orders\.work$'`. An unescaped `.` in regex matches **any character**, risking accidentally matching other queues.

**Explanation:**

- `applyTo: queues`: applies only to queues, not exchanges.
- `pattern`: narrow regex matching only `orders.work`.
- `priority: 10`: resolves precedence when multiple user policies overlap; check effective policies on the broker to avoid overrides.
- `dead-letter-exchange: orders.dlx`: broker forwards dead-lettered messages to this exchange once eligible.
- `delivery-limit: 5`: caps redeliveries per the **quorum queue** semantics of your RabbitMQ version.

**Version warning:** Never assume "every `basic.nack(requeue=true)` increments `delivery-count` and hits the limit after exactly five attempts" across every RabbitMQ release. `delivery-count` accounting changed across versions—notably RabbitMQ 4.3 adjusted how failed attempts are tracked. Always verify your exact version using message headers/metrics when testing poison messages.

**DLX does not guarantee zero-loss transfer:** Quorum queues support default dead-lettering or explicit at-least-once dead-lettering depending on policy; default mode must not be assumed lossless if the DLX target is unavailable. If higher DLX reliability is needed, explicitly design `dead-letter-strategy`, overflow/at-least-once semantics, and verify broker version, DLQ capacity, and failure modes.

**Policy hygiene:** Never use `pattern: ".*"` in production when targeting one queue. Verify policies do not hit queues with different SLAs. User policies and operator policies have distinct merge rules; Topology Operator `Policy` CR **is not** `OperatorPolicy` CR.

## 9. Permission Manifests: Users and Permissions Without Passwords in Git

A runtime user only needs to:

- Publish to exchange `orders.events`.
- Consume/ACK from queue `orders.work`.
- **Not** modify topology, since the Operator creates and manages it.
- Not hold management tag `administrator`.

In RabbitMQ, permissions are `configure`, `write`, and `read` regexes per **vhost**, distinct from Kubernetes RBAC. Configure both independent permission systems properly.

### 9.1. Operator Generates Random Credentials

```yaml
apiVersion: rabbitmq.com/v1beta1
kind: User
metadata:
  name: orders-app-user
  namespace: messaging-lab
spec:
  usernameFromMeta: true
  rabbitmqClusterReference:
    name: rabbit-lab
```

With `usernameFromMeta: true`, the RabbitMQ username becomes `orders-app-user` (from `metadata.name`), with an Operator-generated random password stored in Kubernetes Secret `orders-app-user-user-credentials` in the same namespace. No password is written to YAML or committed to Git.

**Do not hand-edit the generated Secret expecting the Operator to keep RabbitMQ synced.** Operator-generated Secrets do not have the same rotation loop as `importCredentialsSecret`. For rotation, use Operator-supported User/Secret workflows or External Secrets/Vault per your deployed version.

### 9.2. Granting Permissions via User Reference

```yaml
apiVersion: rabbitmq.com/v1beta1
kind: Permission
metadata:
  name: orders-app-permission
  namespace: messaging-lab
spec:
  vhost: orders
  userReference:
    name: orders-app-user
  permissions:
    configure: "^$"
    write: "^orders\\.events$"
    read: "^orders\\.work$"
  rabbitmqClusterReference:
    name: rabbit-lab
```

Here `userReference.name` is the **Kubernetes `User` CR name**. The Operator resolves the matching RabbitMQ username, which works cleanly even with randomly generated credentials.

**Regex explanation:**

- `configure: "^$"`: grants no permission to create/modify non-empty resources. Never grant `configure: ".*"` to non-admin apps.
- `write: "^orders\\.events$"`: allows publishing only to `orders.events`. Alternate exchange/DLX declarations remain owned by the Operator account.
- `read: "^orders\\.work$"`: allows consuming only from `orders.work`. The app cannot read `orders.failed`.
- Permissions are **vhost-specific grants**. A user does not gain rights across other vhosts or Kubernetes admin access.

**Note:** This lab shares **one user for publisher and consumer** for brevity. Production normally splits `orders-publisher` (write-only) and `orders-consumer` (read-only), scoped to exact exchanges/queues with separate secrets and per-service auditing.

### 9.3. Passing the Secret to Application Pods

Mount or reference the Operator-generated Secret from Pods in the **same namespace** per Kubernetes policy. Example `env` snippet for a Java Deployment (fragment, not a complete Deployment):

```yaml
env:
  - name: SPRING_RABBITMQ_USERNAME
    valueFrom:
      secretKeyRef:
        name: orders-app-user-user-credentials
        key: username
  - name: SPRING_RABBITMQ_PASSWORD
    valueFrom:
      secretKeyRef:
        name: orders-app-user-user-credentials
        key: password
```

Spring Boot maps these environment variables to `spring.rabbitmq.username` and `spring.rabbitmq.password`. Kubernetes Secrets are **only base64-encoded in YAML**, not encrypted by default; enable etcd encryption at rest, RBAC, restrict log dumps, and evaluate platform secret injection/rotation.

If you use Secret Manager or Vault, prefer `importCredentialsSecret` with the label required in recent Operator versions, paired with a rotation policy and Pod rollout strategy. Never mix auto-generated Secrets and externally managed Secrets without an explicit source-of-truth rule.

## 10. Applying Manifests in Phases to Avoid Race Conditions

In the lab, save the YAML sections from 7–9 and apply in phases:

```bash
# Assumes snippets were saved into separate files in your LAB repo.
# These commands are examples; no files are created automatically.

kubectl apply -f infra/rabbitmq/base/vhost.yaml
kubectl -n messaging-lab wait \
  --for=condition=Ready vhosts.rabbitmq.com/orders-vhost \
  --timeout=180s

kubectl apply -f infra/rabbitmq/base/exchanges.yaml
kubectl apply -f infra/rabbitmq/base/queues.yaml

kubectl -n messaging-lab wait \
  --for=condition=Ready exchanges.rabbitmq.com/orders-events \
  --timeout=180s
kubectl -n messaging-lab wait \
  --for=condition=Ready queues.rabbitmq.com/orders-work \
  --timeout=180s

kubectl apply -f infra/rabbitmq/base/bindings.yaml
kubectl apply -f infra/rabbitmq/base/policies.yaml
kubectl apply -f infra/rabbitmq/base/users-and-permissions.yaml
```

Also wait for `orders-dlx`, `orders-failed`, `orders-dlx-binding`, `orders-work-binding`, `orders-work-retry-policy`, `orders-app-user`, and `orders-app-permission` before starting the app. These waits check `condition=Ready` per Topology Operator status; if your CRD version reports different condition names, inspect `kubectl get ... -o yaml` and wait on the **real condition** rather than faking success.

**Why apply in phases?** The RabbitMQ Management API fails if a binding is declared before its source exchange, destination queue, or vhost exists. The Operator retries eventually, yet CI pipelines should clearly separate transient ordering errors from permission, naming, or incompatibility failures.

### 10.1. Never Treat `kubectl get` as Proof a Queue Is Ready

```bash
# Check CR exists in Kubernetes.
kubectl -n messaging-lab get queues.rabbitmq.com orders-work

# Inspect reconciliation state and error reasons.
kubectl -n messaging-lab describe queues.rabbitmq.com orders-work
kubectl -n messaging-lab get queues.rabbitmq.com orders-work -o yaml

# When authorized, inspect live RabbitMQ resources via UI/API/CLI.
# Run this CLI command on a test RabbitMQ node:
rabbitmqctl list_queues -p orders name type durable messages_ready messages_unacknowledged
```

Expected outcome: CR is `Ready=True` **and** RabbitMQ shows quorum queue `orders.work` in vhost `orders`; only then run publish/consume tests.

### 10.2. Essential Gates in a GitOps Pipeline

1. CRD/operator version and Kubernetes API compatibility verified.
2. Manifests peer-reviewed and schema-validated (server-side dry-run with active webhooks).
3. Secret references exist and are readable in the right namespace.
4. No destructive/immutable changes to queue type, vhost, queue name, or clusterRef.
5. Apply vhosts and exchanges/queues first; wait for `Ready`.
6. Apply bindings/policies/users/permissions; wait for `Ready`.
7. Run AMQP smoke test with app credentials, producer confirms, and consumer ACKs.
8. Monitor lag, Ready/Unacked, DLQ, alarms, and Operator logs; roll back if SLOs fail.
9. Record Git commit, target cluster, Operator version, and check outcomes.

## 11. End-to-End Routing Verification Once CRs Are Ready

### 11.1. Spring Boot Publishes and Consumes Only—It Does Not Manage Topology

When Topology Operator owns exchanges/queues, never let every Java replica try to redeclare them with potentially conflicting attributes.

Example `application.yml` for Spring Boot 3.5 (adjust host, vhost, credentials/TLS per environment):

```yaml
spring:
  rabbitmq:
    host: rabbit-lab.messaging-lab.svc.cluster.local
    port: 5672
    virtual-host: orders
    dynamic: false
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 20
        concurrency: 2
```

- `spring.rabbitmq.dynamic: false` **prevents Spring Boot from auto-creating an `AmqpAdmin` bean** under standard auto-configuration, stopping default `RabbitAdmin` declarations.
- If the app explicitly defines a `RabbitAdmin` bean or calls Java client `queueDeclare`, declarations still run—audit code too, not just YAML.
- If the lab broker uses TLS, switch to port 5671, configure CA trust/hostname verification, and apply NetworkPolicies; never treat plaintext `5672` as production config.
- Your Kubernetes Service name may differ; check `kubectl get svc -n messaging-lab`.

### 11.2. Spring AMQP Producer

```java
import java.util.UUID;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderEventPublisher {
    private final RabbitTemplate template;

    public OrderEventPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public CorrelationData sendCreated(String orderId) {
        String eventId = UUID.randomUUID().toString();
        CorrelationData data = new CorrelationData(eventId);

        template.convertAndSend(
            "orders.events",
            "orders.created",
            "eventId=" + eventId + ";orderId=" + orderId,
            message -> {
                message.getMessageProperties().setMessageId(eventId);
                message.getMessageProperties().setDeliveryMode(
                    org.springframework.amqp.core.MessageDeliveryMode.PERSISTENT);
                return message;
            },
            data
        );

        // Caller must await/inspect future and handle NACK, returned, timeout.
        return data;
    }
}
```

This **publishing snippet** demonstrates the topology. Production code must handle `CorrelationData.getFuture()`, `getReturned()`, and retry/outbox on ambiguous confirms. `convertAndSend` returning normally **does not** prove the consumer succeeded.

### 11.3. Spring AMQP Consumer

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderWorker {
    private final OrderService service;

    public OrderWorker(OrderService service) {
        this.service = service;
    }

    @RabbitListener(queues = "orders.work")
    public void consume(String payload) {
        // Application service must parse schema and store eventId for idempotency.
        service.commitOrderIdempotently(payload);
        // acknowledge-mode=AUTO: container ACKs once method completes normally.
    }
}
```

`OrderService` is an application service you implement, not a RabbitMQ library class. ACK must happen **after** the business transaction commits. If DB commit succeeds yet ACK fails in a network drop, the event may redeliver; the consumer must be idempotent.

### 11.4. Functional Verification Test

1. Confirm all CRs are `Ready=True` and broker topology matches.
2. Connect as `orders-app-user` on vhost `orders`.
3. Publish event `orders.created` with a unique `eventId` and persistent delivery.
4. Await publisher confirm ACK and verify zero mandatory returns.
5. Consume from `orders.work` with the controlled consumer, finish business logic, and ACK.
6. Publish key `orders.unknown`; with no matching binding, verify returned/unroutable behavior under `mandatory=true`.
7. Verify least privilege: runtime account fails if attempting to declare an exchange/queue or read `orders.failed`.
8. Observe queue Ready/Unacked and dead-lettering on errors **in the lab**.

**Never use Management API `GET messages` or `basic.get` on production queues just to "peek" at payloads**, as that consumes/requeues messages. Use metrics/tracing or dedicated test queues.

## 12. Schemas and Policies: Changes You Must Not Apply Directly

Not every YAML edit updates safely on a live broker.

| Change | Safety Level / How to Handle |
| --- | --- |
| Edit CR annotations/labels | Usually safe; may trigger reconcile |
| Edit `delivery-limit`/DLX policy | May affect in-flight messages; test first and watch DLQ |
| Change binding routing key | Immediately alters routing for new messages; roll out carefully |
| Change `Queue.spec.name` | **Blocked by webhook** (immutable field); create new queue/migrate |
| Change `Queue.spec.vhost` | **Blocked by webhook**; vhost is a resource boundary |
| Change `rabbitmqClusterReference` | **Blocked** on many CRs; not a data migration mechanism |
| Change classic → quorum by editing Queue CR | Cannot convert in-place; queue type cannot change this way |
| Change exchange type direct → topic under same name | RabbitMQ returns `PRECONDITION_FAILED`; plan cutover |
| Switch owner from app auto-declare to Operator | Verify matching names/types/arguments and disable old declarations |
| Delete Queue/Vhost CR | May **delete real queue/vhost and all messages** per `deletionPolicy` |

### 12.1. Immutable Fields and Validating Webhooks

The RabbitMQ Messaging Topology Operator uses admission webhooks to reject invalid updates. For example, `Queue.spec.name`, `spec.vhost`, and `spec.rabbitmqClusterReference` cannot be mutated in place; `kubectl apply` rejects them.

**Even when a webhook permits a field edit, the RabbitMQ API may still reject it due to incompatible attributes or active usage.** Always inspect server-side validation, status conditions, and live broker state.

### 12.2. Changing Queue Type Without Losing Data

Suppose `orders.work` is classic and must become quorum:

1. **Do not edit `type` on the same queue name** expecting in-place conversion.
2. Create a new quorum queue `orders.work.v2` in the same vhost/cluster via a new CR.
3. Prepare new bindings, producer routing cutover, and message/backlog migration (Shovel or verified migration app).
4. Keep message IDs stable; ensure new consumers handle duplicates idempotently.
5. Monitor unacked/backlog on old queue, new queue, and DLQ; decide when to retire old consumers.
6. Only once all data is drained/reconciled per contract, consider removing the old CR alongside backup/retention policies.
7. Verify post-cutover end-to-end SLOs and rollback readiness.

**Shovel** moving messages does not create a cross-queue transaction. Publisher confirms, consumer ACKs, retries, and reconciliation remain mandatory. Never delete the old queue CR merely because `kubectl get queues` shows the new queue.

## 13. Cross-Namespace: Topology in Application Namespaces

Suppose the infra team runs `RabbitmqCluster rabbit-prod` in `rabbitmq-system`, while the Orders team wants to manage topology CRs in namespace `orders-team`.

By default, the Topology Operator only lets topology CRs reference a `RabbitmqCluster` in the **same namespace**. Cross-namespace requires:

1. The `RabbitmqCluster` owner adds an allowlist annotation.
2. Each topology CR explicitly sets `spec.rabbitmqClusterReference.namespace`.

### 13.1. Allowlist Managed by Cluster Owner

**Illustrative `RabbitmqCluster` snippet**—do not overwrite a live cluster without reviewing the full spec:

```yaml
apiVersion: rabbitmq.com/v1beta1
kind: RabbitmqCluster
metadata:
  name: rabbit-prod
  namespace: rabbitmq-system
  annotations:
    rabbitmq.com/topology-allowed-namespaces: "orders-team"
spec:
  replicas: 3
  # Production needs resources, persistence, affinity, TLS...
```

`rabbitmq.com/topology-allowed-namespaces` accepts a comma-separated list with no spaces. `"*"` permits all namespaces and is **unsuitable** by default in multi-tenant environments.

### 13.2. Queue CR in App Namespace, Broker in Another Namespace

```yaml
apiVersion: rabbitmq.com/v1beta1
kind: Queue
metadata:
  name: orders-team-work
  namespace: orders-team
spec:
  name: orders.work
  vhost: orders
  type: quorum
  durable: true
  rabbitmqClusterReference:
    name: rabbit-prod
    namespace: rabbitmq-system
```

The `Queue` CR lives in `orders-team`, yet the real queue still resides in **vhost `orders` on RabbitMQ cluster `rabbit-prod`**. The app namespace does not create a separate RabbitMQ cluster or isolated queue namespace.

**Three independent permission layers:**

- **Kubernetes RBAC:** who may create/edit/delete Topology CRs in the namespace?
- **RabbitMQ permissions:** which vhosts/resources can runtime AMQP users publish/consume on?
- **`RabbitmqCluster` allowlist:** which namespaces does the Operator allow to reference this cluster?

Never substitute one layer for another. Developers holding `delete Queue` CR rights can delete real queues depending on `deletionPolicy`, so CR deletion rights must be governed like data-manipulation rights.

### 13.3. Cross-Namespace Ownership Collisions Can Destroy Data

If `team-a` and `team-b` manage two differently named K8s CRs both targeting `orders.work` on the **same cluster and vhost**, both CRs point to **one real RabbitMQ queue**. Deleting `team-a`'s CR can delete the queue `team-b` relies on.

**Rule:** Each `(cluster, vhost, RabbitMQ resource type, RabbitMQ name)` tuple must have **exactly one manifest owner**. Enforce naming conventions, code reviews, and admission policies to prevent conflicts.

## 14. Brokers Not Created by the Cluster Operator: `connectionSecret`

On supported versions, the Topology Operator can manage RabbitMQ brokers/clusters not deployed by the Cluster Operator via a `connectionSecret`.

The admin connection Secret must provide:

- `username` and `password` with permissions to manage topology.
- `uri` pointing to the **Management HTTP API URL**, e.g. `https://rabbit-admin.internal.example:15671`, not `amqp://broker:5672`.
- Label `rabbitmq.com/topology-operator: "true"` when referenced by CRs on versions requiring it (from 1.20).
- Matching TLS CA/hostname trust and namespace access.

**Illustrative Secret skeleton** (passwords are placeholders, never commit production passwords):

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: rabbitmgmt-credentials
  namespace: messaging-lab
  labels:
    rabbitmq.com/topology-operator: "true"
type: Opaque
stringData:
  username: REPLACE_WITH_SECRET_PROVIDER
  password: REPLACE_WITH_SECRET_PROVIDER
  uri: https://rabbit-admin.internal.example:15671
```

Use External Secrets/Vault/SOPS/Sealed Secrets or an approved secret manager instead of putting passwords in Git. Strings like `REPLACE_...` are non-functional placeholders.

Referencing CR:

```yaml
apiVersion: rabbitmq.com/v1beta1
kind: Queue
metadata:
  name: ext-orders-queue
  namespace: messaging-lab
spec:
  name: ext.orders.work
  vhost: orders
  type: quorum
  durable: true
  rabbitmqClusterReference:
    connectionSecret:
      name: rabbitmgmt-credentials
```

**Never** set both `rabbitmqClusterReference.name` and `connectionSecret` on one CR. Cross-namespace Secrets have separate allowlist conditions; keeping the Secret in the same namespace is simpler and safer for labs.

**Limitation:** Managing exchanges/queues/vhosts on an external broker via Topology Operator **does not** manage that broker's Pods, PVCs, CPU/RAM/disk, quorum placement, or HA.

## 15. GitOps, Drift, and Source of Truth

```mermaid
flowchart LR
    Repo["Git: reviewed desired topology"] --> CD["GitOps controller"]
    CD --> K["Kubernetes topology CRs"]
    K --> Operator["Messaging Topology Operator"]
    Operator -->|"Management API"| Broker["RabbitMQ topology"]
    Broker -. "status/metrics" .-> Monitor["Monitoring / smoke tests"]
```

GitOps syncs **Kubernetes CRs** to Git; Topology Operator syncs **RabbitMQ topology** to CRs. These two reconciliation loops own different boundaries.

If someone edits a policy manually in the RabbitMQ Management UI, the broker can diverge temporarily. Per documentation, the Topology Operator reconciles **event-driven** on CR changes by default; `SYNC_PERIOD` can add periodic checks in supporting versions, yet never assume manual UI edits vanish instantaneously. Periodic syncing across thousands of CRs generates substantial Management API load; tune it against drift SLOs and Operator capacity.

Example partial configuration on the **Topology Operator Deployment** (not a `Queue` CR field):

```yaml
env:
  - name: SYNC_PERIOD
    value: 5m
```

`5m` is only an example.

**Reconcile is not data recovery:** If a queue was deleted in RabbitMQ, the Operator may recreate an empty queue with the same name, **never restoring lost messages**.

### 15.1. What GitOps Pull Requests Must Inspect

| Change | Risk |
| --- | --- |
| Changing `spec.name`/`vhost`/clusterRef | Immutable fields, ownership mismatch, creating a separate queue |
| Changing queue type or exchange type | Cannot safely update in-place |
| Changing policy pattern/priority | Accidentally applying TTL/DLX/delivery-limit to unintended queues |
| Changing User/Permission regexes | Accidentally widening publish/consume rights |
| Changing cross-namespace allowlist | Exposing topology control unexpectedly |
| Deleting YAML files or Helm releases | GitOps prune deletes CRs and potentially real RabbitMQ resources |
| Changing `deletionPolicy` | Controls whether queues/vhosts survive CR deletion |
| Changing TLS/Secret references | Breaks Operator Management API access |
| Changing CRD/API version | Manifests incompatible with older webhook/Operator |

**Never enable blind automated GitOps pruning of Queue/Vhost CRs as if they were stateless ConfigMaps.** Deleting/renaming resources requires data-owner approval and cutover runbooks.

## 16. Deleting a CR Can Delete the Real Queue: Finalizers and `deletionPolicy`

The Topology Operator uses **Kubernetes finalizers** to delete RabbitMQ resources when their Custom Resources are deleted. By default, deleting a CR can **delete the actual resource**, including the queue and any messages inside it.

Starting from Messaging Topology Operator **1.17**, `spec.deletionPolicy` is supported on `Queue`, `Vhost`, `Federation`, and `Shovel`:

| Value | Behavior | Notes |
| --- | --- | --- |
| `delete` (default) | Deletes the RabbitMQ resource when CR is deleted | Queue loses messages; vhost deletion removes everything inside that vhost |
| `retain` | Keeps the RabbitMQ resource, removing only the K8s CR | Resource becomes **orphaned**, no longer managed by GitOps/CR |

**Do not assume `deletionPolicy` exists on every kind** such as `Exchange`, `Binding`, `Policy`, or `Permission`; check the exact schema/version.

### 16.1. Retaining a Queue Does Not Save It If the Vhost Is Deleted

Even if a Queue sets `deletionPolicy: retain`, deleting Vhost `orders` causes RabbitMQ to delete **all resources inside that vhost**. A retain policy on the Queue CR cannot preserve messages once the parent vhost disappears. That is why the lab sets `retain` on both `Vhost` and `Queue`.

`retain` does not replace backups, immutable object protections, or RabbitMQ permissions; anyone with broker admin rights can still delete the queue.

### 16.2. Safe Decommission Procedure

1. Identify ownership, producers/consumers, and connected queues/DLQs.
2. Stop incoming messages or cut over routing to a replacement queue per plan.
3. Verify Ready=0, Unacked=0, no pending confirms, DLQ drained, and event IDs reconciled.
4. Preserve backups/retention per RPO/RTO; use `retain` if the broker object should outlive the CR.
5. Explicitly approve `kubectl delete`, Helm uninstall, or GitOps prune actions.
6. Clean up bindings/policies/consumers in order; never remove DLX before handling failed messages.
7. Delete CRs only once you know exact deletion semantics for your Operator version.
8. Verify broker state and inventory any orphaned resources afterward.

### 16.3. Never Manually Strip Finalizers to "Unstick" Deletion

If a CR stays `Terminating`, the Operator may be unable to reach the broker, lack credentials, or fail cleanup. Never manually remove the finalizer just to force Kubernetes to delete the CR—doing so leaves unmanaged resources behind or violates retention rules. Inspect logs/status and follow an approved break-glass procedure only when truly necessary.

## 17. Diagnosing `Ready=False`, Webhook Errors, and Permissions

### 17.1. Layered Investigation Commands

```bash
# How did Kubernetes accept the CR, and what are its status/events?
kubectl -n messaging-lab get queues.rabbitmq.com orders-work -o yaml
kubectl -n messaging-lab describe queues.rabbitmq.com orders-work

# Is the Operator controller healthy and reporting reconcile errors?
kubectl -n rabbitmq-system get deploy messaging-topology-operator
kubectl -n rabbitmq-system logs \
  -l app.kubernetes.io/name=messaging-topology-operator --tail=200

# Is the RabbitMQ cluster/Service reachable?
kubectl -n messaging-lab get rabbitmqcluster rabbit-lab
kubectl -n messaging-lab get svc
```

The log selector above comes from official examples; if it matches no Pods, inspect the actual labels of your Operator Deployment.

| Symptom | Possible Cause | Where to Check |
| --- | --- | --- |
| `no matches for kind Queue` | CRD missing, wrong apiVersion, Operator uninstalled | `kubectl get crds`, release compatibility |
| Webhook timeout on apply | Webhook Service/certificate/network broken | cert-manager, webhook config, API connectivity |
| `Ready=False`, HTTP 401/403 | Wrong Operator credentials or missing RabbitMQ rights | Cluster default-user Secret, Operator logs |
| `Ready=False`, 404 vhost | Vhost not Ready yet or wrong `spec.vhost` | Vhost CR, namespace, RabbitMQ API |
| Binding error "exchange not found" | Exchange not Ready yet or `source` used CR name instead of RabbitMQ name | `Exchange.spec.name` and phase ordering |
| Permission error "user not found" | User CR not Ready yet, wrong `userReference` | User status, generated credential secret |
| Cross-namespace rejected | Missing allowlist annotation or wrong namespace | ClusterRef, annotation, and namespace |
| Secret missing/unlabeled | Referenced Secret missing required label on newer version | Name/namespace/`rabbitmq.com/topology-operator` |
| `x509 unknown authority` | Operator doesn't trust CA or SAN/hostname wrong | CA trust, TLS certificate, connection URI |
| `PRECONDITION_FAILED` | Real queue/exchange exists with different type/durable/args | Compare live broker topology |
| CR Ready yet app gets `ACCESS_REFUSED` | Runtime user lacks RabbitMQ permissions/vhost access | User/Permission CRs and app config |
| CR Ready yet quorum queue unavailable | Node/replica/leader lost majority | Quorum health, cluster status |
| CR stuck `Terminating` | Finalizer cannot reach/clean up broker | Operator logs; never strip finalizers carelessly |
| UI policy edit not reverted to CR | Default reconciliation is event-driven | Configure `SYNC_PERIOD` if needed |

**Distinguishing 403 across two systems:** Kubernetes API returning `Forbidden` when creating a CR is Kubernetes RBAC; RabbitMQ Management API returning HTTP 403 in Operator logs is RabbitMQ permissions. Same status code, different system and fix.

### 17.2. `Ready` Does Not Replace a Business Smoke Test

`Ready=True` means the Operator reconciled the topology CR; it **does not** prove:

- Quorum queues have replica majority or healthy leaders.
- Publishers get confirms/returns or are free of memory/disk alarms.
- Consumers are subscribed, ACK after DB commit, or handle duplicates idempotently.
- DLQs receive failed messages without loss/duplication across network drops.
- App Pods received the right secret/vhost or meet p95/p99 latency.

**Go-live needs two checks:** Topology CRs `Ready` **and** an end-to-end message smoke test using real app credentials, producer confirms, consumer ACKs, and business receipt.

## 18. Advanced CRDs: `Federation`, `Shovel`, `OperatorPolicy`, `TopicPermission`

The Messaging Topology Operator supports additional CRDs depending on version. Never turn them all on "just in case."

| Kind | Purpose | Key Conditions |
| --- | --- | --- |
| `Federation` | Upstream connecting two independent brokers/clusters | Requires Federation plugin; URI secret; needs a **Policy** to activate |
| `Shovel` | Consumes from source, republishes to destination | Requires Shovel plugin; URI secret; handle duplicates/retries/migration |
| `OperatorPolicy` | Broker operator guardrails on resources | Supports a narrower set of definition keys than regular `Policy` |
| `TopicPermission` | Restricts routing keys on topic exchanges | Does not replace baseline vhost permissions |
| `SuperStream` (if supported) | Partitioned super streams | CRD may be `v1alpha1`; requires stream capabilities |
| `SchemaReplication` (if supported) | Replicates config/schema from upstream | Requires plugin, secret, and matching auth |

### 18.1. A `Federation` Upstream CR Alone Moves Zero Messages

Example for a **separate lab** with Federation enabled and Secret `fed-upstream-uri` holding key `uri` with the upstream AMQP URI and label `rabbitmq.com/topology-operator: "true"`:

```yaml
apiVersion: rabbitmq.com/v1beta1
kind: Federation
metadata:
  name: orders-fed-upstream
  namespace: messaging-lab
spec:
  name: orders-origin
  vhost: orders
  uriSecret:
    name: fed-upstream-uri
  ackMode: on-confirm
  rabbitmqClusterReference:
    name: rabbit-lab
---
apiVersion: rabbitmq.com/v1beta1
kind: Policy
metadata:
  name: orders-fed-policy
  namespace: messaging-lab
spec:
  name: orders-fed-policy
  vhost: orders
  pattern: "^orders\\.events$"
  applyTo: exchanges
  definition:
    federation-upstream: orders-origin
  rabbitmqClusterReference:
    name: rabbit-lab
```

`Federation` creates the upstream runtime parameter, while `Policy` selects which exchanges actually federate. Creating `Federation` alone transfers nothing. **Do not apply this to the section 7 lab broker without a matching upstream broker, Secret, and accounts/permissions.**

Federation runs AMQP between independent brokers, potentially across regions or trust boundaries, requiring TLS, data residency compliance, network limits, backpressure, and link/buffer monitoring. Exchange federation does not retroactively replay messages published before links/bindings existed.

### 18.2. Using `Shovel` for Controlled Migrations

Shovel can move messages from a classic queue to a quorum queue, or between brokers. It consumes from the source queue, republishes to the destination queue/exchange, and acknowledges per the configured mode.

**Never assume Shovel gives cross-broker exactly-once transactions.** Across network failures, handle duplicates/losses, publisher confirms, consumer ACKs, pre/post message counts, backlogs, event IDs, and draining. When changing queue types, producer routing cutover and consumer idempotency remain mandatory runbook steps.

### 18.3. `Policy` vs. `OperatorPolicy`

A team-managed RabbitMQ `Policy` supports broad optional arguments. `OperatorPolicy` is a broker-admin guardrail supporting only specific policy keys with queue-type-specific merge/precedence rules.

Never copy a `Policy` CR's `definition` directly into an `OperatorPolicy` CR assuming all keys work. Check your RabbitMQ version's schema, verify effective policies on the broker, and measure overflow/TTL/retention impacts before applying.

## 19. Eight Hands-On Exercises with Acceptance Criteria

> **Safety boundary:** Execute only on Kubernetes/RabbitMQ labs you own. Never delete queues, alter policies, enable federation/shovel, inject network faults, or run GitOps prunes on production or shared brokers.

### Exercise A — Identify CRDs, Cluster, and Vhost

1. Run `kubectl get crds` and verify `queues.rabbitmq.com`, `exchanges.rabbitmq.com`, and `bindings.rabbitmq.com`.
2. Confirm `RabbitmqCluster rabbit-lab` is healthy in `messaging-lab`.
3. Run `kubectl explain queue.spec` and `kubectl explain exchange.spec` to inspect the live schema.
4. Read a manifest and distinguish `metadata.name`, `spec.name`, and `spec.vhost`.
5. Identify who manages Pods/PVCs, who manages queues/exchanges, and who publishes/consumes.

**Pass:** Never confuse Kubernetes namespace, RabbitMQ vhost, and `RabbitmqCluster`.

### Exercise B — Vhost, Quorum Queues, and Policy

1. Apply `Vhost orders` in the lab and wait for `Ready=True`.
2. Apply quorum queues `orders.work` and `orders.failed`.
3. Verify the real queue types inside RabbitMQ, not just `kubectl get`.
4. Apply `Policy orders-work-retry` and check the effective policy.
5. Inspect quorum replica/leader health in the test environment.

**Pass:** Resources exist in RabbitMQ with exact queue types and the policy matches only the intended queue.

### Exercise C — Bindings and Topic Routing

1. Apply `Exchange orders.events` and `Exchange orders.dlx`.
2. Apply bindings from section 8 and wait for CRs `Ready`.
3. Publish `orders.created` with a unique message ID and `mandatory=true`.
4. Verify `orders.work` receives the message and the consumer ACKs after processing.
5. Publish `orders.unknown`; observe the publisher return for unroutable messages.

**Pass:** Distinguish `Binding.source/destination` as real RabbitMQ names and explain topic vs. fanout behavior.

### Exercise D — Least-Privilege Users and Permissions

1. Apply `User orders-app-user` with `usernameFromMeta: true`.
2. Verify Secret `orders-app-user-user-credentials` **exists** without printing the password to logs.
3. Apply `Permission` using `userReference`.
4. Connect with the lab account, publish `orders.created`, and consume `orders.work`.
5. Try declaring a new queue or consuming `orders.failed` with that account and confirm rejection.
6. Contrast RabbitMQ permissions with Kubernetes RBAC.

**Pass:** Runtime app holds minimum permissions; the Operator owns topology.

### Exercise E — Phased Deployment and `Ready` Gates

1. Save the manifests as files in your lab repo.
2. Run server-side dry-run against a cluster with active CRDs/webhooks.
3. Apply `Vhost` first and wait for `Ready`; then apply `Queue`/`Exchange`.
4. Apply `Binding`/`Policy`/`User`/`Permission` and wait for `Ready`.
5. Run a real AMQP smoke test rather than relying solely on `kubectl apply` exit code 0.

**Pass:** Pipeline halts app deployment if any CR is unready or the message flow smoke test fails.

### Exercise F — Cross-Namespace Rejected Then Authorized

1. Create a lab namespace distinct from the `RabbitmqCluster` namespace.
2. Apply a `Queue` CR with `rabbitmqClusterReference.namespace` set before configuring an allowlist.
3. Inspect Topology Operator status/errors.
4. As lab owner, add the namespace to `rabbitmq.com/topology-allowed-namespaces`.
5. Reconcile the CR if required by version/behavior and wait for `Ready`.
6. Revert the lab allowlist once the test finishes if no longer needed.

**Pass:** Explain the three layers: Kubernetes RBAC, namespace allowlist, and RabbitMQ permissions.

### Exercise G — Immutable Fields, `retain`, and GitOps Prune Risk

1. Create a **brand-new, empty, test-only** `Queue` CR with `deletionPolicy: retain`.
2. Attempt changing `spec.name` via `kubectl apply --dry-run=server` and record the validating webhook error.
3. Inspect broker state and message count before any deletion.
4. In the lab, delete that CR and confirm the RabbitMQ queue is retained per your Operator version.
5. Identify the orphaned resource and outline how to re-adopt it under management.
6. Never test deleting a vhost holding real data.

**Pass:** Understand `delete`/`retain`/finalizers and why `retain` is not a backup.

### Exercise H — Diagnosing `Ready=False` and Writing a GitOps Report

1. In the lab, declare a `Binding` pointing to a nonexistent exchange.
2. Inspect CR status, Operator logs, and Management API errors.
3. Fix `source` to match the real RabbitMQ exchange name and wait for reconciliation.
4. Document commit/tag, Operator version, namespace, timestamps, error, and resolution.
5. Run a publisher confirm + consumer ACK smoke test afterward.
6. Produce a `PASS/FAIL/PENDING` report for every pipeline gate.

**Pass:** Another engineer can repeat the run and verify both CRs and message flow.

## 20. Checklist Before Enabling GitOps for Production Topology

- [ ] Cluster Operator and Topology Operator pinned to compatible versions.
- [ ] Manifests reviewed against the actual CRD schema, never deployed from `latest` examples.
- [ ] Every real RabbitMQ resource has **exactly one manifest owner**.
- [ ] Kubernetes namespace, RabbitMQ vhost, and `ClusterRef` clearly separated.
- [ ] RBAC restricted; developers do not hold blanket rights to delete Queue/Vhost CRs.
- [ ] Cross-namespace allowlist opened only to required namespaces.
- [ ] Operator reaches Management API only over authorized networks/TLS.
- [ ] Referenced Secrets carry required labels; passwords absent from Git/logs.
- [ ] Runtime apps hold minimal read/write permissions without admin/declare rights when unneeded.
- [ ] Vhosts/Queues/Exchanges reach `Ready` before Bindings/Policies/Permissions.
- [ ] Queue types, replica health, PVC/disk budgets, and quorum availability verified.
- [ ] Policy regexes and priorities audited against all queues in the vhost.
- [ ] DLX, DLQ, retry/delivery limits, and duplicate/loss behavior tested.
- [ ] Spring Boot `dynamic=false` set if Topology Operator owns resources; no conflicting code declarations.
- [ ] Apps implement publisher confirms/returns, consumer ACKs, and idempotency/outbox per SLO.
- [ ] `deletionPolicy` approved for queues/vhosts; Helm uninstall/GitOps prune never assumed safe.
- [ ] Immutable type/name/vhost/clusterRef changes have explicit migration plans.
- [ ] Runbooks exist for stuck finalizers, unreachable brokers, credential rotation, rollbacks, and orphan cleanup.
- [ ] Monitoring covers Operator reconcile errors and RabbitMQ message/cluster health.
- [ ] Go-live gated on both CR `Ready` **and** end-to-end AMQP smoke test passing.
- [ ] Audit logs, repo commits, owners, and RPO/RTO data recovery plans in place.

## 21. Self-Check Questions

1. How do the responsibilities of the RabbitMQ Cluster Operator and Messaging Topology Operator differ?
2. Why doesn't a `Queue` CR directly store messages?
3. How do `metadata.name` and `spec.name` differ in a `Queue` manifest?
4. Is a Kubernetes namespace the same as a RabbitMQ vhost?
5. Does the Topology Operator use AMQP or the Management HTTP API to create resources?
6. Why doesn't `kubectl apply` exiting 0 guarantee the broker has created the queue?
7. Does `Ready=True` guarantee a quorum queue has replica majority?
8. Why must `Binding.spec.source` be the real exchange name?
9. Can a quorum queue's `type` be changed in-place from classic?
10. Why should optional queue settings generally go in `Policy` instead of hardcoded `arguments`?
11. How does regex `'^orders\.work$'` differ from `'^orders.work$'`?
12. Does `Policy.applyTo: queues` affect exchanges?
13. Why can the broker still lose messages if a dead-letter target fails?
14. Why must `delivery-limit` behavior be checked against your exact RabbitMQ version?
15. How does `User` with `usernameFromMeta: true` generate credentials?
16. Does `Permission.userReference.name` point to the K8s CR or the RabbitMQ username?
17. Why shouldn't an application account have `configure: ".*"`?
18. Why split publisher and consumer users in production?
19. Do Operator-generated Secrets behave identically to `importCredentialsSecret` for rotation?
20. Starting in Topology Operator 1.20, which label must referenced Secrets carry?
21. What allowlist annotation and `rabbitmqClusterReference.namespace` are needed for cross-namespace CRs?
22. How can two `Queue` CRs in different namespaces target the exact same RabbitMQ queue?
23. Does `connectionSecret.uri` use the Management API port or the AMQP port?
24. How does event-driven reconciliation differ from periodic `SYNC_PERIOD`?
25. Why doesn't the Operator recreating a queue recover lost messages?
26. What happens if GitOps prunes a `Queue` CR under default settings?
27. Which kinds support `deletionPolicy: retain` starting in version 1.17?
28. Why won't retaining a Queue preserve data if its parent Vhost is deleted?
29. Why should you not strip finalizers manually without knowing broker state?
30. How does a 403 from the Kubernetes API differ from a 403 from the RabbitMQ Management API?
31. If a `Binding` reports exchange not found, what steps should you check?
32. Why set `spring.rabbitmq.dynamic=false` in Spring Boot?
33. When apps do not auto-declare queues, how do you prevent consumers from starting prematurely?
34. Does a publisher confirm ACK prove the consumer committed to its DB?
35. Does creating a `Federation` CR alone link all queues/exchanges? Why?
36. What delivery/duplicate risks exist when migrating with `Shovel`?
37. How do `OperatorPolicy` and regular `Policy` differ in supported keys and precedence?
38. What symptoms distinguish webhook TLS errors from Management API credential errors?
39. What evidence beyond CR `Ready` is needed to mark a deployment `PASS`?
40. How should a multi-team GitOps strategy prevent conflicting ownership?

## 22. References

- [RabbitMQ — Kubernetes Operators Overview](https://www.rabbitmq.com/kubernetes/operator/operator-overview)
- [RabbitMQ — Installing Messaging Topology Operator](https://www.rabbitmq.com/kubernetes/operator/install-topology-operator)
- [RabbitMQ — Using Messaging Topology Operator](https://www.rabbitmq.com/kubernetes/operator/using-topology-operator)
- [RabbitMQ — Messaging Topology Operator Source and Examples](https://github.com/rabbitmq/messaging-topology-operator)
- [RabbitMQ — Messaging Topology Operator API Reference](https://github.com/rabbitmq/messaging-topology-operator/blob/main/docs/api/rabbitmq.com.ref.asciidoc)
- [RabbitMQ — Using RabbitMQ Cluster Operator](https://www.rabbitmq.com/kubernetes/operator/using-operator)
- [RabbitMQ — Policies and Operator Policies](https://www.rabbitmq.com/docs/policies)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Access Control](https://www.rabbitmq.com/docs/access-control)
- [RabbitMQ — Publisher Confirms and Consumer Acknowledgements](https://www.rabbitmq.com/docs/confirms)
- [Spring Boot — AMQP Messaging](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
- [Spring Boot — Application Properties: rabbitmq.dynamic](https://docs.spring.io/spring-boot/3.5/appendix/application-properties/)
- [Spring AMQP — Queue and Exchange Declaration](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html)
- [Kubernetes — Custom Resources and CRDs](https://kubernetes.io/docs/concepts/extend-kubernetes/api-extension/custom-resources/)
- [Kubernetes — Finalizers](https://kubernetes.io/docs/concepts/overview/working-with-objects/finalizers/)
