# Version-Controlled Configuration and Drift Detection Across Environments

> **Chapter:** Configuration and Policies  
> **Context:** Building and operating asynchronous messaging systems with RabbitMQ on Java/Spring AMQP. This lesson focuses on keeping RabbitMQ configuration under version control, applying changes safely, and detecting differences between desired state and actual state across development, staging, and production.

## 1. Why Manage RabbitMQ Configuration as Code?

Suppose an order-processing system has three environments:

- **Development:** queue `orders.created.q` is classic, message TTL 30 seconds.
- **Staging:** queue with the same name is quorum, retry policy 3 attempts.
- **Production:** queue is quorum, but an operator edited the dead-letter exchange directly in the Management UI during an incident.

The exact same Spring Boot release can behave differently across the three environments:

- Messages expire too early in development.
- Staging works properly because retry/dead-lettering are configured.
- Production sends failed messages to an exchange with no binding, breaking error handling.

Producer/consumer Java code did not change, yet **topology and broker policies diverged**. When changes live only inside the admin UI, developers cannot tell who changed what, when, whether it was approved, or how to restore it.

**Version-controlled configuration** means storing the desired configuration specification in a version control system—typically Git—so every change has a diff, author, review, tests, and deployment trail.

**Configuration drift detection** means comparing the **running** configuration against the **approved** configuration for that environment to catch out-of-band edits, missing resources, mismatched parameters, or altered policies.

### Learning Objectives

After this lesson, learners can:

1. Categorize RabbitMQ configuration layers that belong under version control.
2. Structure a repository containing shared configuration, environment-specific values, and migration docs.
3. Export definitions and inspect effective broker configuration without leaking secrets.
4. Normalize JSON, compare topology/policies, and classify genuine drift.
5. Understand precedence among queue arguments, regular policies, and operator policies.
6. Design a review → validate → stage → apply → verify → audit workflow with bounded rollback.
7. Recognize which changes update dynamically and which require queue/vhost migration.
8. Integrate GitOps with Java/Spring AMQP, CI/CD, security, and operational monitoring.

## 2. RabbitMQ Configuration Spans Multiple Layers

A single `definitions.json` file **does not contain all RabbitMQ configuration**. Different layers are stored and applied through different mechanisms.

| Layer | Examples | Common Configuration Source | Scope |
| --- | --- | --- | --- |
| **Node/server** | listeners, TLS, memory/disk watermarks, cluster formation | `rabbitmq.conf`, `advanced.config`, env vars, Helm/operator values | Node/cluster |
| **Plugins** | `rabbitmq_management`, `rabbitmq_prometheus` | `enabled_plugins` or infrastructure manifests | Node or cluster depending on plugin |
| **Virtual hosts, users, permissions** | `/orders`, `configure/write/read` permissions | Definitions, provisioning/API, identity automation | Broker/vhost |
| **Topology** | exchanges, queues, bindings | Definitions, `RabbitAdmin`, migration scripts | Vhost |
| **Regular policies** | TTL, dead-letter exchange, max-length | Definitions/Management API/`rabbitmqctl set_policy` | Matching queues/exchanges |
| **Operator policies** | Platform-enforced safety guardrails | Broker/operator administration | Vhost; operational limits |
| **Client application** | host, vhost, prefetch, listener concurrency, confirms | Spring Boot `application.yml`, secrets, deployment values | Application |

Node-layer config files may require **restarts/reloads depending on the setting**, while many policies update dynamically. Never assume importing definitions changes TLS listeners, memory watermarks, or enabled plugins. Conversely, checking only `rabbitmq.conf` will miss a policy edited manually in the Management UI.

```mermaid
flowchart TD
    G[(Git desired state)]
    G --> B[Broker settings / deployment manifests]
    G --> D[Definitions: vhosts / topology / policies]
    G --> A[Application config: Spring Boot]
    B --> R[(RabbitMQ cluster)]
    D --> R
    A --> C[Java publisher / consumer]
    C --> R
    R --> O[Observed definitions and runtime state]
    O --> N[Normalize / compare]
    G --> N
    N --> F{Drift?}
    F -->|No| OK[Compliant]
    F -->|Yes| PR[Alert / review / reconcile]
```

**Governance principle:** every layer needs **clear ownership**. For example, the platform team owns `rabbitmq.conf`, operator policies, and user provisioning; app teams own vhost exchanges/queues/bindings; developers own `RabbitTemplate` and listener settings. If two parties modify the same queue without an ownership contract, GitOps will generate constant conflicts.

## 3. Desired State, Observed State, and Effective Behavior

Three easily confused concepts:

- **Desired state:** configuration approved in Git for that specific environment.
- **Observed state:** configuration fetched from the running broker (policies, definitions, queue arguments).
- **Effective behavior:** actual behavior once RabbitMQ combines declarations, policies, and runtime state.

For instance, Git specifies that `orders.created.q` receives regular policy `message-ttl=60000`. Yet the queue was declared with `x-message-ttl=10000`. Because **client-supplied queue arguments usually beat regular policies**, seeing the right policy does not prove the effective TTL is 60 seconds.

Certain **operator policies** can cap values and alter the resolved outcome alongside client/policy settings; for supported numeric parameters, the stricter value may apply. Always inspect **effective configuration** and docs for your exact version rather than assuming every field follows one universal precedence formula.

### Four Kinds of Drift

| Kind | Example | Impact Level |
| --- | --- | --- |
| **Missing** | Binding `orders.created` disappeared | Messages are not routed |
| **Extra** | Legacy queue absent from manifest | Consumes resources, may hold data that must be kept |
| **Value mismatch** | Desired TTL 1 hour, actual 5 minutes | Messages may expire prematurely |
| **Immutable/structural mismatch** | Git expects quorum, existing queue is classic | Cannot be fixed by ordinary redeclaration |

Not every difference is an error. `ready/unacked` message counts fluctuate with traffic and are **not configuration drift**; different RabbitMQ versions may emit extra runtime metadata or new JSON fields. Your comparator must ignore non-contract fields while **never ignoring critical properties** like queue type, `durable`, bindings, or policy pattern/priority.

## 4. Designing a Configuration-as-Code Repository

Illustrative structure:

```text
rabbitmq-config/
  README.md
  base/
    exchanges.json
    queues.json
    bindings.json
    policies.json
  environments/
    dev/
      values.yaml
      desired-definitions.json
    staging/
      values.yaml
      desired-definitions.json
    prod/
      values.yaml
      desired-definitions.json
  broker/
    rabbitmq.conf.template
    enabled_plugins
  schemas/
    definitions-expected.schema.json
  migrations/
    2026-11-15-switch-orders-quorum.md
  checks/
    normalize-definitions.jq
    verify-topology.sh
  approvals/
    change-policy.md
```

This is an **organizational pattern**, not files required in the current task. Small projects can start with just `environments/<env>/desired-definitions.json` and verification docs, splitting into base/overlays as complexity grows.

Principles:

1. **Git is the source of truth for desired state**, not whatever arbitrary export was last pulled from production.
2. Keep a shared baseline to reduce duplication; each environment defines **explicit** overlays with no hidden divergence.
3. Valid environmental differences (retention, replica count, resource limits) are documented intentionally.
4. Changes go through PRs, reviewers, issue/migration plans, manifest versions, and apply evidence.
5. Never store plaintext passwords, tokens, Erlang cookies, or private keys in Git.
6. Dynamically created runtime resources (temporary/exclusive queues) need explicit drift exclusion rules.
7. For queues holding critical data, **deleting resources is never the default "auto-remediation" step**.

### Logically Consistent Without Identical Values

The goal is not forcing production and development to share identical numbers everywhere. The goal is ensuring **each environment matches its own approved configuration**.

Example:

| Property | Development | Staging | Production |
| --- | --- | --- | --- |
| Vhost | `/orders-dev` | `/orders-stg` | `/orders` |
| Queue type | Quorum to test primary path | Quorum | Quorum |
| DLX | `orders.dlx` | `orders.dlx` | `orders.dlx` |
| TTL | 10 minutes | 1 hour | 24 hours per business requirement |
| Quorum replicas | Per approved lab resources | 3 on a 3-node cluster | Per production topology |
| Retention/overflow | Small limits for testing | Production-like | Reviewed against SLO/capacity |
| App permissions | Dedicated test user | Dedicated staging user | Least privilege, secret rotation |

Quorum replica counts must be verified on **running queues**; cluster node count alone does not guarantee replica counts on every queue.

## 5. Example Desired Definitions for a Vhost

The JSON below illustrates minimal configuration for an `orders.created` flow. In real systems, definitions may also include users, permissions, parameters, policies, and additional vhosts.

```json
{
  "vhosts": [
    { "name": "/orders" }
  ],
  "exchanges": [
    {
      "name": "orders.events",
      "vhost": "/orders",
      "type": "topic",
      "durable": true,
      "auto_delete": false,
      "internal": false,
      "arguments": {}
    },
    {
      "name": "orders.dlx",
      "vhost": "/orders",
      "type": "direct",
      "durable": true,
      "auto_delete": false,
      "internal": false,
      "arguments": {}
    }
  ],
  "queues": [
    {
      "name": "orders.created.q",
      "vhost": "/orders",
      "durable": true,
      "auto_delete": false,
      "arguments": { "x-queue-type": "quorum" }
    },
    {
      "name": "orders.created.dlq",
      "vhost": "/orders",
      "durable": true,
      "auto_delete": false,
      "arguments": { "x-queue-type": "quorum" }
    }
  ],
  "bindings": [
    {
      "vhost": "/orders",
      "source": "orders.events",
      "destination": "orders.created.q",
      "destination_type": "queue",
      "routing_key": "orders.created",
      "arguments": {}
    },
    {
      "vhost": "/orders",
      "source": "orders.dlx",
      "destination": "orders.created.dlq",
      "destination_type": "queue",
      "routing_key": "orders.failed",
      "arguments": {}
    }
  ],
  "policies": [
    {
      "vhost": "/orders",
      "name": "orders-work-ttl-dlx",
      "pattern": "^orders\\.created\\.q$",
      "apply-to": "queues",
      "definition": {
        "message-ttl": 600000,
        "dead-letter-exchange": "orders.dlx",
        "dead-letter-routing-key": "orders.failed"
      },
      "priority": 20
    }
  ]
}
```

**Important notes:**

- This is an **example of managed configuration fields**, not a complete export across all RabbitMQ versions. Import tools/definitions APIs may require specific structures, extra fields, or metadata. Validate against the target broker's schema/version first.
- `x-queue-type=quorum` is a **queue declaration argument**, not a policy that converts an existing classic queue into quorum.
- The TTL policy here applies solely to `orders.created.q`; the DLQ does not get a TTL from that pattern.
- `message-ttl=600000` is in **milliseconds** (10 minutes). If the business requires 24 hours, production uses a different approved value.
- Durable queues and DLX policies **do not guarantee exactly-once processing**. Producers still need confirms/returns, and consumers need ACKs and idempotency.
- Lowering TTL from a large value to a small one can make existing queued messages immediately eligible for expiration; that is a data-impacting change, not just "a one-line config tweak."

## 6. Distinguishing Regular Policies from Operator Policies

RabbitMQ lets policies apply to groups of queues/exchanges by regex pattern—key for changing behavior without modifying every producer directly.

Example command updating a regular policy on a **test vhost**:

```bash
rabbitmqctl set_policy -p /orders-dev \
  orders-work-ttl-dlx \
  "^orders\\.created\\.q$" \
  '{"message-ttl":600000,"dead-letter-exchange":"orders.dlx","dead-letter-routing-key":"orders.failed"}' \
  --apply-to queues \
  --priority 20
```

`rabbitmqctl set_policy` syntax and flags can vary by CLI version. Verify `rabbitmqctl help set_policy` and read back the policy after applying; never run illustrative commands directly in production without approval.

**Factors determining effective policy:**

- Regex `pattern`: which queues/exchanges match.
- `apply-to`: matching resource types.
- `priority`: selects which regular policy wins when multiple match.
- `definition`: policy keys supported by the broker.
- **Queue arguments** at declare time: many keys take precedence over regular policies.
- **Operator policies**: platform-imposed limits acting as guardrails; how they combine with client arguments and regular policies depends on the key.

### Why Review Both Policies and Queue Arguments?

Suppose desired policy sets TTL 600000 ms, while the existing queue carries arguments:

```json
{
  "x-message-ttl": 30000,
  "x-queue-type": "quorum"
}
```

Even though `message-ttl=600000` matches Git verbatim, effective TTL may remain 30000 ms because the queue argument wins. A drift detector checking only `policies` would falsely report "compliant." Inspect queue arguments alongside active policies, or verify effective behavior in a test environment.

**Operator policies differ from regular policies:** platform operations may impose safety caps, and application teams should not alter operator policies to "fix drift" outside their ownership. When platform guardrails and application desires conflict, notify the owning teams and evaluate consequences.

## 7. Exporting Definitions: Capturing Observed Broker State

RabbitMQ can export definitions via CLI or the Management HTTP API. CLI example on a test broker:

```bash
rabbitmqctl export_definitions /tmp/rabbitmq-observed.json
```

With the Management plugin enabled, common endpoints are:

```text
GET /api/definitions
GET /api/definitions/{vhost}
```

Vhosts in URLs must be percent-encoded—for example, `/orders` follows HTTP path-segment encoding rules. Restrict endpoint access appropriately; production application accounts should not hold read access to cluster-wide definitions unnecessarily.

**Security warning:** definitions exports may contain user records, permission entries, sensitive runtime parameters, or password hashes. Never push raw exports into repositories, public CI artifacts, or chat logs. Restrict access, minimize retention, and generate a **sanitized copy** before storing as evidence.

### Definitions Are Not Message Backups

Definitions export captures metadata for vhosts, queues, exchanges, bindings, users/policies, etc., depending on version and scope. It **does not contain message payloads sitting inside queues**, and cannot replace database backups, disk snapshots, quorum replication, or disaster recovery plans. Importing definitions will not "restore thousands of lost messages."

### Definitions Do Not Capture Every Runtime State

To inspect what lies outside definitions, you may also need:

- Broker version and enabled plugins.
- Effective node configuration (inspect only in authorized environments while protecting secrets).
- Current queue types/arguments/leaders/membership.
- Operator policies, client properties, and runtime constraints.
- Actual service account permissions.
- Consumer counts, alarms, and availability—observability metrics rather than desired topology.

`rabbitmq-diagnostics environment` reveals effective node configuration, but **risks exposing secrets**; never forward raw output into shared logging pipelines.

## 8. Canonicalizing Observed JSON Before Comparing

Definitions exports can vary in metadata by version and array ordering even when logically identical. Raw text comparison easily produces **false positives**.

Example of two equivalent bindings in different array order:

```json
[
  {"source":"a","destination":"b","routing_key":"x"},
  {"source":"a","destination":"c","routing_key":"y"}
]
```

and

```json
[
  {"source":"a","destination":"c","routing_key":"y"},
  {"source":"a","destination":"b","routing_key":"x"}
]
```

A raw `diff` flags noisy line changes even with zero logical difference. You need **canonicalization**: select managed fields, sort arrays by stable keys, sort object keys, and normalize permitted data types.

### Illustrative `jq` Script for Normalizing Definitions

```jq
{
  vhosts: (
    [(.vhosts // [])[] | {name}]
    | sort_by(.name)
  ),
  exchanges: (
    [(.exchanges // [])[] |
      {
        vhost, name, type, durable, auto_delete, internal,
        arguments: (.arguments // {})
      }
    ] | sort_by(.vhost, .name)
  ),
  queues: (
    [(.queues // [])[] |
      {
        vhost, name, durable, auto_delete,
        arguments: (.arguments // {})
      }
    ] | sort_by(.vhost, .name)
  ),
  bindings: (
    [(.bindings // [])[] |
      {
        vhost, source, destination, destination_type, routing_key,
        arguments: (.arguments // {})
      }
    ] | sort_by(.vhost, .source, .destination,
                .destination_type, .routing_key)
  ),
  policies: (
    [(.policies // [])[] |
      {
        vhost, name, pattern, priority,
        apply_to: (.["apply-to"] // .apply_to),
        definition: (.definition // {})
      }
    ] | sort_by(.vhost, .name)
  )
}
```

Saving the `jq` filter as `normalize-definitions.jq`, you can run:

```bash
jq -S -f normalize-definitions.jq desired-definitions.json > desired.normalized.json
jq -S -f normalize-definitions.jq observed-definitions.json > observed.normalized.json
diff -u desired.normalized.json observed.normalized.json
```

This workflow is illustrative; in production CI, store observed exports in a **secure temporary path** rather than a public workspace and delete them afterward. The filter above compares only vhosts, exchanges, queues, bindings, and regular policies; it **excludes** users, permissions, parameters, operator policies, and node config. If those layers are in scope, build dedicated filters/validators for them.

### Choosing the Right Identity Keys

| Resource | Logical Identity Key for Diffing |
| --- | --- |
| Virtual host | `name` |
| Exchange | `vhost + name` |
| Queue | `vhost + name` |
| Binding | `vhost + source + destination + destination_type + routing_key + arguments` |
| Regular policy | `vhost + name`, then compare pattern/`apply-to`/priority/definition |
| Permission | `vhost + user`, compare configure/write/read |
| Operator policy | `vhost + name`, compare pattern/`apply-to`/priority/definition |

For bindings, `arguments` is also part of identity/equivalence. Sorting without including canonicalized `arguments` can still reorder two bindings that match on all other fields. Production comparators should canonicalize `arguments` and include its canonical string as an extra sort key.

### Avoid Over-Normalizing

Never blindly strip or collapse critical fields:

- `queue arguments`: `x-queue-type`, TTL, DLX, quorum-related settings.
- `durable` and `auto_delete` on queues and exchanges.
- `routing_key` and binding arguments.
- Policy `pattern`, `priority`, and `definition`.
- Virtual host names and application permissions.
- Keys whose semantics differ across broker versions.

Whenever a field is excluded to reduce noise, document **why it is outside the contract**. A drift report is trustworthy only when reviewers know exactly what was and wasn't compared.

## 9. Intra-Environment Drift vs. Cross-Environment Differences

There are **two distinct comparisons**:

1. **Desired-vs-observed within one environment:** verify whether production matches `environments/prod` in Git.
2. **Cross-environment comparison:** inspect how staging and production differ and whether those differences are explicitly authorized.

Never diff raw JSON across staging and production and scream "drift" merely because vhosts or TTLs were intentionally designed differently. Compare **logical resources** after applying explicit environment mappings, while still verifying **actual vhost names** against each environment's desired state.

Example findings:

| Property | Desired Staging | Observed Staging | Conclusion |
| --- | --- | --- | --- |
| Queue type | `quorum` | `quorum` | Match |
| Policy TTL | `3600000` | `3600000` | Match |
| Dead-letter exchange | `orders.dlx` | `orders.legacy.dlx` | **Drift** |
| Queue `orders.old.q` | Absent | Holds 7,000 messages | Extra resource; **do not auto-delete** |
| Exchange type | `topic` | `direct` | Immutable mismatch; migration needed |
| Permissions | App-scoped read/write | User granted `configure=.*` | **Security drift** |

Cross-environmentally, a 1-hour staging TTL vs. 24-hour production TTL can be a **valid intentional difference** recorded in overlays. If production suddenly drops to 10 minutes outside Git, that is genuine drift requiring investigation.

## 10. Turning Diffs into Actionable Reports

A useful drift detector does more than print "two files differ." It should state **resource, field, severity, and remediation**.

Illustrative output format:

```text
ENV=production
CONFIG_COMMIT=7c5f9e2
OBSERVED_AT=2026-11-28T08:00:00Z

CRITICAL:
  /orders queues/orders.created.q
  expected.arguments.x-queue-type = quorum
  actual.arguments.x-queue-type   = classic
  ACTION = migration required; do not redeclare in place

HIGH:
  /orders policies/orders-work-ttl-dlx
  expected.definition.dead-letter-exchange = orders.dlx
  actual.definition.dead-letter-exchange   = orders.legacy.dlx
  ACTION = review routing and DLQ before policy change

REVIEW:
  /orders queues/orders.old.q
  desired = absent
  actual  = exists; contains backlog
  ACTION = assess ownership/retention; no auto-delete
```

This sample illustrates **report formatting**, not actual RabbitMQ CLI output.

### Suggested Drift Severities

| Kind | Reference Severity | Action |
| --- | --- | --- |
| Wrong queue type, wrong DLX route, broadened permissions | High/Critical | Block risky deployments; investigate immediately |
| TTL/overflow/delivery-limit differs from contract | High | Evaluate message loss and retries before fixing |
| Missing binding/queue | High | Verify topology and producer returns |
| Extra resource still holding messages | Review | Identify owner and migrate before deleting |
| Runtime metadata or array ordering changed | Ignore | Exclude from main diff |
| Naming/label discrepancy without behavioral effect | Low/Review | Fix on schedule within ownership scope |

Severity should reflect **business criticality and SLOs**. A TTL mismatch on a cache-warming queue is less severe than on a payment settlement queue.

## 11. CI/CD and GitOps: Putting Configuration Through Review

```mermaid
flowchart LR
    DEV[Change in Git] --> PR[Pull request + review]
    PR --> V[Schema / syntax / security validation]
    V --> S[Apply to isolated test broker]
    S --> T[Smoke tests and invariant checks]
    T --> ST[Deploy staging]
    ST --> GD{Approval gate}
    GD -->|Approve| PROD[Deploy production]
    PROD --> OBS[Export observed + compare]
    OBS --> AUD[Audit commit / result]
    OBS -->|Drift| ALERT[Alert / reconcile PR]
```

A pipeline can include:

1. **Pull request:** diffs per exchange, queue, binding, policy, and node config; identify owner, compatibility, and blast radius.
2. **Lint/schema:** valid JSON/YAML, no secrets, valid policy regexes, resource naming conventions met.
3. **Semantic checks:** bindings point to right queues, DLXs exist, DLQs have matching bindings, right queue types, retention respects guardrails.
4. **Integration test:** import/provision onto an isolated test broker, send/receive via Java or Spring AMQP.
5. **Staging:** apply changes, measure producer returns, confirms, consumer ACKs, and retry/DLQ behavior.
6. **Production gate:** review data impact, deployment window, rollback plan, and accountable owner.
7. **Apply:** execute via logged, least-privilege automation and verify API results.
8. **Post-deploy:** export observed state, normalize/diff, verify running invariants.
9. **Audit:** record Git commit SHA, approver, apply timestamp, environment, and outcome.

**Do not equate GitOps with running `rabbitmqctl import_definitions` and assuming complete synchronization.** Importing definitions can create/update some objects, yet **is not a universal reconciler capable of deleting extra resources, altering immutable properties, or recovering messages**. Understand exact semantics for your RabbitMQ version/tooling and use migration plans for structural changes.

### Dry-Run and What "Plan" Means

If your current tooling lacks a true dry-run, the pipeline can:

- Compare desired manifests against observed state (read-only).
- Generate a **change plan**: create/update/review/delete proposals.
- Validate the plan against a compatible test broker.
- Require human approval for destructive changes.
- Apply only if preconditions on commit/version and observed state still hold.

A "dry-run" that merely echoes commands to stdout does not prove commands will succeed on the broker; supplement with integration tests and post-apply verification.

## 12. Changes That Must Not Be Auto-Applied

RabbitMQ has both easily mutable attributes (many policy values) and attributes that **cannot be changed safely in place**.

| Change | Safe to Apply Directly? | Proper Handling |
| --- | --- | --- |
| Add a new binding | Usually yes, if exchange/queue exist | Apply, smoke-test routing, unbind to roll back if safe |
| Adjust regular policy `message-ttl` | Dynamically updatable | Assess impact on existing backlog |
| Change policy pattern/priority | Updatable | List affected queues before and after |
| Switch queue type classic ↔ quorum | **No** via standard redeclare | New queue, migration/dual routing, cutover |
| Change certain queue declaration arguments | Many are **immutable** once queue exists | Create new resource or run specialized procedure |
| Delete a queue holding messages | **Destructive** | Drain/back up per policy; explicit approval |
| Delete an exchange used by publishers | Causes unroutable/errors | Migrate producers/bindings first |
| Tighten permissions | Dynamically changeable | Audit dependent clients/services |
| Change TLS listeners/cluster settings | Often requires restart/rolling change | Coordinate platform/operator and HA plan |

### Why Can "Auto-Remediation of Drift" Lose Data?

Suppose observed queue is classic while Git specifies quorum. An unguarded reconciler might:

1. Delete the classic queue.
2. Create a quorum queue with the same name.
3. Report "drift fixed."

If the old queue held 100,000 messages, deleting it **wipes the entire backlog**. That is why every resource needs a risk classification: **never auto-delete or auto-recreate** just to make JSON match.

### Sample Queue Migration

1. Create `orders.created.v2.q` with the new queue type/settings.
2. Design controlled routing/dual-publishing or cutover steps preventing message loss and duplicate effects.
3. Ensure consumers use a stable idempotency key; monitor both old and new queues.
4. Drain old messages per plan and reconcile event IDs/business side effects.
5. Move bindings/publishers/consumers to the new resource.
6. Delete the old queue only after meeting retention, rollback window, and approval criteria.

This is a general blueprint; pick a cutover strategy matching your SLA, topology, and downtime tolerance. There is **no** single redeclare command that migrates messages across queue types automatically.

## 13. Safe Production Policy Rollout

Even dynamically updatable policies require staged rollouts to contain blast radius.

**Scenario:** lowering `message-ttl` from 24 hours to 1 hour.

Recommended workflow:

1. Assess age of existing messages, backlog size, and SLA impact.
2. Preview which queues match the pattern before applying; also inspect operator policies and queue arguments.
3. Test the new policy against similar workload/TTL on a test broker.
4. Apply in staging, measuring expired/dead-letter rates and DLQs.
5. Schedule production inside an appropriate change window with active monitoring.
6. After applying, export policies, verify effective TTL, and watch message state transitions.
7. If issues arise, remember rolling back the policy **does not restore messages already expired or discarded**.

```mermaid
flowchart TD
    A[Review policy diff] --> B[Inspect affected queues]
    B --> C[Test in staging]
    C --> D[Approve production rollout]
    D --> E[Apply policy]
    E --> F[Observe effective state and metrics]
    F --> G{Safe?}
    G -->|Yes| H[Record deployment]
    G -->|No| I[Pause / rollback configuration]
    I --> J[Reconcile data consequences separately]
```

### Rolling Back Config Does Not Roll Back Data

Examples:

- Deleting and recreating a binding: messages published while the binding was missing **may have been returned or dropped**; recreating the binding does not replay them.
- Lowering message TTL and rolling back: expired messages do not return.
- Changing a dead-letter exchange and rolling back: messages sent down the wrong route must be located/reconciled separately.
- Changing permissions causing publish denials: producers may have `IN_DOUBT` attempts requiring confirms/outbox for controlled retries.
- Deleting and recreating a queue: old messages **do not resurrect**.

Track **data correctness** alongside **config correctness**: a Git revert restores only desired state, without reversing broker side effects.

## 14. Spring AMQP and the "Two Sources of Truth" Problem

A Spring Boot application often auto-declares topology via Spring beans:

```java
@Configuration
public class OrderTopology {

    @Bean
    public TopicExchange orderExchange() {
        return new TopicExchange("orders.events", true, false);
    }

    @Bean
    public Queue orderQueue() {
        return QueueBuilder.durable("orders.created.q")
                .withArgument("x-queue-type", "quorum")
                .build();
    }

    @Bean
    public Binding orderBinding(Queue orderQueue,
                                TopicExchange orderExchange) {
        return BindingBuilder.bind(orderQueue)
                .to(orderExchange)
                .with("orders.created");
    }
}
```

With imports `org.springframework.amqp.core.*` and `org.springframework.context.annotation.*`. When `RabbitAdmin` auto-declaration is active, the app declares these resources upon connecting to the broker.

If the same queue is also managed via definitions/GitOps:

- **Aligned:** works, though you still need clear ownership of values and deployment ordering.
- **Different `durable`/type/arguments:** can raise `PRECONDITION_FAILED` on declare, breaking listener startup and recovery.
- **App hard-codes arguments** while GitOps adjusts policies: effective behavior depends on precedence; policies may not produce the intended effect.

### Three Common Ownership Models

| Model | Who Owns Topology? | Pros | Risks |
| --- | --- | --- | --- |
| App-owned | `@Bean Queue/Exchange/Binding` and `RabbitAdmin` | Devs deploy topology alongside code | Easy divergence when multiple apps declare |
| Platform-owned | Definitions/operator/GitOps apply beforehand | Centralized review, controlled rollout | Apps depend on topology already existing |
| Shared contract | Apps declare immutable topology; platform owns policies/permissions | Clear separation of concerns | Requires discipline not to overwrite each other |

An explicit ownership model answers:

1. Who creates/updates/deletes exchanges, queues, and bindings?
2. Which queue arguments live in code vs. platform-managed policies?
3. During migrations, does the app deploy first or does broker provisioning run first?
4. When drift stems from app declarations, is it resolved via a code PR or platform change?
5. Who approves changes to retention, DLX, quorum settings, and permissions?

**Never disable auto-declaration carelessly** if the app relies on it to create queues. When shifting to platform-owned topology, provision ahead of startup and add health checks confirming resources exist. Spring's `spring.rabbitmq.dynamic=false` controls `AmqpAdmin` auto-configuration; exact behavior varies by Boot version, so inspect factories and custom beans in your project.

## 15. Secrets, Permissions, and Audit Trails

Version-controlled configuration can easily become a secret leak vector if mishandled.

**Never commit:**

- Plaintext RabbitMQ passwords for admin or service accounts.
- Erlang cookies and cluster join secrets.
- Private keys or TLS bundles containing private keys.
- LDAP/OAuth backend credentials or sensitive plugin parameters.
- Unsanitized raw definitions exports containing password hashes or credential-bearing parameters.

Use a secret manager, CI secrets, or Kubernetes Secrets with strict access policies. Store only **secret references**, expected schemas, and desired permission models in Git; inject actual secrets at deploy time. Also manage rotation and auditing when a secret changes without any Git diff.

### Permission Separation

- Credentials to **observe drift**: minimal read-only/monitoring permissions scoped to managed resources.
- Credentials to **apply topology/policies**: create/update rights only on designated vhosts, never cluster-wide superuser by default.
- Credentials to **manage vhosts/users/operator policies**: dedicated admin accounts, never given to message-consuming apps.
- **Producer/consumer** credentials: strictly required configure/write/read permissions per vhost and naming pattern.

In Spring apps, never use `guest/guest` in production; use dedicated users and vhosts, TLS where required, and rotation policies. RabbitMQ permissions are security policy—any drift expanding permissions must be treated as a security incident, not mere config drift.

### Auditing a Deployment

A minimal deployment record:

```text
environment: production
git_commit: 7c5f9e2
change_request: CHG-2049
approved_by: platform-owner / service-owner
applied_at: 2026-11-28T08:00:00Z
broker_version: recorded-from-cluster
desired_manifest_digest: sha256:...
observed_digest_before: sha256:...
observed_digest_after: sha256:...
validation: passed
data_impact: reviewed
rollback_reference: CHG-2049-rollback
```

These values illustrate audit structure, not an actual record. When storing observed snapshots, ensure secrets and unnecessary metadata are stripped.

## 16. Testing Configuration as a Product Artifact

A configuration change **is not complete simply because import succeeded**. Verify true runtime semantics.

### Unit / Static Validation

- Valid JSON parsing and schema compliance.
- Unique queue/exchange names within each vhost.
- Bindings reference declared exchanges and destinations.
- DLX exists and DLQ has a matching routing-key binding.
- Policy regexes and `apply-to` do not match unintended resources.
- Queue type, TTL, retention, and delivery limits satisfy business contracts.
- Zero plaintext secrets or unauthorized admin accounts.

### Integration Tests on Real RabbitMQ

Use a dedicated test broker (Testcontainers or an appropriate lab cluster) to provision desired topology:

1. Apply definitions/policies.
2. Have a Java producer or `RabbitTemplate` publish a payload with a message ID.
3. Verify the message routes to the expected queue.
4. Intentionally send an unroutable routing key with `mandatory=true` and verify returned messages.
5. Have a consumer succeed and verify ACK after business commit.
6. Inject bad data, reject without requeue, and verify DLQ arrival.
7. For TTL/delivery-limit, verify asynchronously using eventually assertions rather than fixed sleeps.
8. Export test broker state, normalize, and diff against desired; ensure zero unexpected drift.
9. For quorum queues/clusters, claim HA only after verifying replica counts and fault tests on a real cluster.

### Testing the Drift Detector

Inject deliberate faults on a test broker:

| Mutation | Expected Detector Result |
| --- | --- |
| Delete a test binding | Reports missing binding |
| Change policy TTL 600000 → 30000 | Reports value drift and retention impact |
| Change policy priority | Reports priority mismatch |
| Create an extra queue | Reports extra resource, **does not auto-delete** |
| Grant an unapproved permission | Reports security drift if within scope |
| Reorder JSON elements on export | Reports **no** false drift |
| Add non-contract runtime field | Ignored with documentation |
| Change `x-queue-type` in desired | Reports migration-required when actual differs |

A good detector also has **negative tests**: two logically equivalent states produce zero alerts. Conversely, never "silence false alarms" by dropping business-critical queue arguments or policies from comparison.

## 17. Drift Monitoring and Alerting System

Drift detection matters only when paired with a response loop. Run it:

- After every configuration deployment.
- Before or after major application releases.
- Periodically via CI, scheduler, or platform controller.
- When administrative activity occurs outside change windows.
- After broker recovery/restore to ensure topology did not revert to an older state.

Suggested metrics/reports:

| Metric | Meaning |
| --- | --- |
| `rabbitmq_config_drift_resources` | Count of resources diverging from desired state |
| `rabbitmq_config_drift_critical` | Drift risking message loss, wrong routing, or escalated permissions |
| `rabbitmq_config_last_verified_timestamp` | Timestamp of last successful reconciliation check |
| `rabbitmq_config_apply_failures_total` | Count of failed apply runs |
| `rabbitmq_config_policy_change_total` | Recorded policy changes |
| `rabbitmq_config_unmanaged_resources` | Resources lacking an owner/desired record |
| `rabbitmq_config_secret_exposure_findings` | Secrets detected in artifacts/configs |

These are **illustrative metric names**, not built-in RabbitMQ metrics. If exporting to Prometheus/Grafana, instrument from the reconciliation controller and avoid adding queue/vhost names as high-cardinality labels.

### What to Do When Drift Is Detected?

```mermaid
flowchart TD
    D[Drift detected] --> O{Known owner / approved exception?}
    O -->|Yes| E[Validate expiry and document]
    O -->|No| I[Investigate who/when/why]
    E --> R{Change safe to reconcile?}
    I --> R
    R -->|Non-destructive| P[PR / approved automation]
    R -->|Potential data impact| M[Migration / change window]
    P --> V[Post-change verify]
    M --> V
    V --> A[Close alert and audit]
```

Never build a bot that blindly deletes every queue absent from Git. An "extra" queue could be a valid temporary queue, owned by another app, or holding critical backlogs. Require scope/owner classification and **explicit approval** for destructive actions.

## 18. Break-Glass: Emergency Changes While Preserving Traceability

Occasionally production suffers an incident requiring an immediate broker policy fix before a normal PR cycle can finish. That is a **break-glass change**, not an excuse to abandon version control.

Minimum workflow:

1. Record incident ID, operator, reason, and start time.
2. Securely back up/snapshot the **relevant configuration section** (without leaking secrets).
3. Assess message-loss risk—especially TTL, overflow, DLX, and policy priority.
4. Apply the fix narrowly to the target vhost/resource without broad edits.
5. Watch confirms/returns/ACKs, DLQs, and backlogs; roll back if harmful.
6. Open a PR updating desired state or a PR reverting the emergency change.
7. Give the exception an **expiration**; once expired, normal reconciliation resumes.
8. Post-incident review: why was a manual fix needed, and can it be captured in a runbook/automation?

Avoid **prolonged silent drift**: observed state changed while Git still holds old config, causing the next deploy to overwrite the fix and re-trigger the incident.

## 19. Practical Lab: From Git to Drift Detection

**Context:** `order-service` uses RabbitMQ exchange `orders.events`, work queue `orders.created.q`, and a DLQ. Dev, staging, and production each have dedicated manifests.

### Part A — Create Desired State

1. Choose a test vhost, e.g., `/orders-dev`.
2. Author a manifest defining the topic exchange, quorum queue, DLX, DLQ, and bindings.
3. Configure policy `orders-work-ttl-dlx` matching only the work queue via start/end anchors.
4. Commit the manifest to Git with commit SHA and owner metadata.
5. Define staging/prod overlays, explicitly documenting legitimate TTL/replica/capacity differences.

### Part B — Provision in Test Environment

1. Start a test RabbitMQ broker or lab cluster with separate permissions.
2. Apply the manifest using version-compatible provisioning tooling.
3. Verify queue type/arguments, bindings, policy priority, and DLX.
4. Publish event `evt-100` and verify routing to the work queue.
5. Reject a test message with `requeue=false` and verify DLQ arrival given a valid DLX.

### Part C — Intentionally Introduce Drift

1. Change the TTL policy on the test broker **without updating Git**.
2. Delete one test binding.
3. Create a queue `orders.unmanaged.q` containing a few test messages.
4. Export observed definitions and normalize them.
5. Diff against desired state for the **same vhost/environment**.
6. Write a drift report: resource, field, expected, actual, severity, owner, and remediation.

### Part D — Classify and Remediate Safely

1. For the missing binding, propose reapplying after confirming no out-of-scope side effects.
2. For TTL drift, assess impact on expired messages before rolling back the policy.
3. For the extra queue holding messages, **do not auto-delete**; identify owner and retention.
4. Verify zero remaining drift afterward and log audit commit/timestamp.
5. Re-run publish/consume/reject/DLQ integration tests.

### Part E — Spring AMQP Interaction

1. Declare a classic `@Bean Queue` in a test app while the broker already has a quorum queue of the same name.
2. Observe the resulting declaration error and explain `PRECONDITION_FAILED`.
3. Align ownership: either unify code and manifest, or let the platform manage topology while the app only connects.
4. Check whether a TTL policy is shadowed by queue argument `x-message-ttl`.
5. Update the runbook so future releases avoid repeating the conflict.

### Completion Criteria

- Each environment has a versioned desired state with clear ownership.
- Export/normalize/diff workflow runs without leaking secrets.
- Accurately detects missing bindings, policy value drift, extra queues, and incompatible queue types.
- Produces zero false positives from JSON ordering or runtime fields.
- Never deletes queues holding messages solely to match manifests.
- Performs post-apply tests and auditing; distinguishes config rollback from irreversible data effects.

## 20. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Saving a raw production export as desired state unreviewed | Accidentally legitimizes drift | Git PRs, semantic reviews, secret hygiene |
| Version-controlling only `rabbitmq.conf` | Misses topology/policies/permissions | Manage every configuration layer |
| Version-controlling only definitions | Misses node config/plugins/TLS | Manage deployment settings separately |
| Comparing raw JSON as plain text | False positives from ordering/metadata | Canonicalize keys, arrays, and schema |
| Stripping queue arguments from diffs | Misses queue type/TTL/DLX differences | Keep semantically meaningful fields |
| Diffing staging directly against prod | False alarms on valid vhost/TTL differences | Diff each env against its own desired state; compare cross-env via approved mappings |
| Assuming matching policy implies right effective TTL | Queue arguments/operator policies may override | Verify precedence/effective state |
| Auto-deleting queues missing from Git | Risks losing backlogs | Classify extra resources and require approval |
| Redeclaring to switch classic → quorum | `PRECONDITION_FAILED` or failed migration | New queue and cutover plan |
| Treating definitions import as full reconciliation | Stale resources and immutable mismatches remain | Plan, apply, post-verify, migrate |
| Lowering TTL without assessing backlog | Messages expire unexpectedly | Impact analysis, staging, canary, monitor |
| Rolling back policy expecting messages to return | Discarded messages do not recover | Data/outbox reconciliation |
| Committing raw definitions with password hashes | Sensitive credential exposure | Sanitize, least privilege, protect artifacts |
| Spring app and GitOps both edit a queue | Declaration conflicts | Ownership contract and rollout ordering |
| Comparing manifests without routing smoke tests | Syntactically valid yet functionally broken | Publish/receive/DLQ integration tests |
| Skipping break-glass tracking | Git and broker diverge permanently | Incident ID, follow-up PR, exception expiry |
| Marking all drift as critical | Alert fatigue obscures real emergencies | Severity tied to business impact |

## 21. Self-Check Questions

1. How do `rabbitmq.conf` and RabbitMQ definitions differ?
2. Why can't definitions export replace message data backups?
3. Name four common types of configuration drift.
4. When comparing observed state, why must arrays be sorted and fields selected deliberately?
5. Why shouldn't queue `arguments` be excluded from diffs?
6. Why don't development and production need identical TTLs?
7. How do regular policies, operator policies, and client-provided queue arguments relate?
8. If policy TTL is 1 hour while queue argument TTL is 30 seconds, what must be checked?
9. Can a classic queue be converted to quorum via definitions import or redeclaration?
10. Why shouldn't an "extra" queue still holding many messages be deleted automatically?
11. How can Spring `RabbitAdmin` and GitOps tooling conflict?
12. Why doesn't rolling back a TTL policy recover already-expired messages?
13. At which steps do publisher confirms and consumer acknowledgements help test routing configs?
14. What sensitive data can appear inside a definitions export?
15. When is a break-glass workflow needed, and what must happen once the incident ends?
16. Why are integration tests and post-apply drift checks necessary even after a valid PR diff?
17. How does a Git commit SHA in an audit trail help deployment verification?
18. How should a drift detector handle legitimately created runtime resources?

## 22. Key Takeaways

**Version-controlled configuration** turns RabbitMQ changes into reviewable, testable, and traceable decisions. **Drift detection** verifies the running broker and applications match the approved desired state **for that environment**—it does not mean forcing every environment to look identical.

To do this right, govern **node config, topology, policies, permissions, and client settings with clear ownership**, export observed state safely, canonicalize JSON, and classify drift by impact. Understand precedence among queue arguments, policies, and operator policies; never treat definitions import as a magic fixer for every property. Changing queue types, deleting queues, or lowering TTL requires migration and impact review rather than blind reconciliation.

In RabbitMQ systems with Java/Spring AMQP, the reliable workflow is **Git PR → validate → integration test → stage → approve → apply → export/verify → audit**. Even with clean configuration, still use publisher confirms, consumer ACKs, retries/DLQs, and idempotency per business requirements to protect data during changes.

## References

- [RabbitMQ — Definitions and Schema](https://www.rabbitmq.com/docs/definitions)
- [RabbitMQ — Configuration](https://www.rabbitmq.com/docs/configure)
- [RabbitMQ — Parameters and Policies](https://www.rabbitmq.com/docs/parameters)
- [RabbitMQ — Access Control](https://www.rabbitmq.com/docs/access-control)
- [RabbitMQ — Virtual Hosts](https://www.rabbitmq.com/docs/vhosts)
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Management HTTP API](https://www.rabbitmq.com/docs/management)
- [Spring AMQP — RabbitAdmin and Configuring Broker](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/admin.html)
- [Spring Boot — RabbitMQ](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
