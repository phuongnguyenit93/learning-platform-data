# Policy Priority and Rules for Applying Policies to Resource Groups

## Lesson Objectives

After this lesson, you will be able to:

1. Explain what a **RabbitMQ policy** is and how it selects resources using `vhost`, regular expression (`pattern`), and `apply-to`.
2. Accurately predict the **effective policy** when multiple user policies match the same queue/exchange; distinguish highest priority from the rule that user policies **do not stack**.
3. Distinguish **user policies**, **operator policies**, and `x-arguments` declared directly from Java/Spring AMQP applications.
4. Apply policies to control TTL, queue length limits, dead-lettering, and operational parameters without changing publisher/consumer code.
5. Use the RabbitMQ CLI or Management UI to declare, update, verify active policies, and roll back in a **test virtual host**.
6. Recognize fields that **cannot be set via policies**, such as queue type or classic queue message priority levels, avoiding confusion between *policy priority* and *message priority*.

This lesson belongs to the **Configuration and Policies** chapter of the `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ` module. The module targets asynchronous messaging systems with RabbitMQ—exchanges, queues, bindings, routing, Java/Spring AMQP, publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limits, security, and cluster operations. As resource counts grow, a `queueDeclare` call in code is no longer the right place to tune every operational limit; policies let you govern **an entire set of queues/exchanges** with consistent rules.

## 1. What Is a Policy and Where Does It Apply?

A policy is a **per-virtual-host** configuration stored by RabbitMQ as a runtime parameter. A policy consists of:

| Attribute | Meaning | Example |
| --- | --- | --- |
| `name` | Administrative name of the policy, not the queue name | `orders-defaults` |
| `pattern` | Regular expression matching queue or exchange **names** | `^lab\.orders\.` |
| `definition` | JSON object containing applicable parameters | `{"message-ttl":120000,"max-length":5000}` |
| `priority` | Integer used to pick the winning policy when multiple matches exist **of the same policy kind** | `0`, `10`, `20` |
| `apply-to` | Restricts which resource types are targeted | `queues`, `quorum_queues`, `exchanges` |
| `vhost` | Configuration scope; same-named resources in another vhost are not automatically affected | `policy-lab` |

Example policy `orders-defaults` applying to queues whose names start with `lab.orders.` in vhost `policy-lab`:

~~~bash
rabbitmqctl set_policy -p policy-lab \
  orders-defaults '^lab\.orders\.' \
  '{"message-ttl":120000,"max-length":5000}' \
  --priority 0 --apply-to queues
~~~

Here `message-ttl` is in **milliseconds**, meaning 120,000 ms = 2 minutes; `max-length` limits the queue's message count, not consumer count or RAM bytes.

**A policy is not a new queue or exchange.** It neither creates resources nor creates bindings. RabbitMQ selects matching policies when a resource is declared and re-evaluates them when a policy changes. Existing queues/exchanges also pick up new policies; under heavy load some changes can take a few seconds to take effect.

~~~mermaid
flowchart LR
    A["Vhost: policy-lab"] --> P["List of user policies<br/>pattern + priority + apply-to"]
    A --> O["List of operator policies<br/>guardrails"]
    Q["Queue/exchange name + type"] --> M["Filter policies by vhost, regex, and type"]
    P --> M
    M --> W["Select ONE user policy<br/>highest priority"]
    O --> OP["Select matching operator policy<br/>independently"]
    W --> E["Resolve parameters with x-arguments"]
    OP --> E
    E --> F["Effective configuration<br/>on the resource"]
~~~

### When Should You Use a Policy?

- Change **TTL**, queue length, dead-letter exchange, or supported configs without editing/redeploying every service.
- Apply a uniform set of rules to dozens of queues owned by multiple applications.
- Set shared **operational limits** to prevent backlogs from consuming excessive resources.
- Configure certain exchange or plugin features such as **alternate exchange** or **federation** when supported by policies.
- Establish guardrails via **operator policies** so applications cannot accidentally exceed thresholds.

**Not every queue argument can be applied via policy.** Some parameters are decided solely at queue creation; check documentation for your exact RabbitMQ version and queue type.

## 2. Matching Mechanism: vhost + pattern + apply-to

RabbitMQ does not scan policy names at random. For each resource, RabbitMQ finds policies that:

1. Reside in the **same vhost**.
2. Have a regular expression `pattern` matching the **resource name**.
3. Have an `apply-to` compatible with the **resource type**.

Only then does it use `priority` to choose the winning policy.

### 2.1. Regex Matches **Names**, Not Routing Keys

Suppose these names exist:

~~~text
lab.orders.created.q
lab.orders.retry.q
lab.orders.critical.q
lab.payments.events.q
lab.orders.events.x
prelab.orders.retry.q
~~~

Regex `^lab\.orders\.` means:

- `^`: start of name.
- `lab`: literal `lab`.
- `\.`: a **literal** dot, not any character.
- `orders\.`: the prefix `orders.`.

This regex matches the four names beginning with `lab.orders.` (including `lab.orders.events.x`). However, if declared with `--apply-to queues`, the policy **applies only to queues**; exchange `lab.orders.events.x` is unaffected.

| Resource | Matches `^lab\.orders\.`? | Selected When `apply-to=queues`? |
| --- | --- | --- |
| `lab.orders.created.q` (queue) | Yes | **Yes** |
| `lab.orders.retry.q` (queue) | Yes | **Yes** |
| `lab.orders.critical.q` (queue) | Yes | **Yes** |
| `lab.payments.events.q` (queue) | No | No |
| `lab.orders.events.x` (exchange) | Yes | **No** |
| `prelab.orders.retry.q` (queue) | No because of `^` | No |

**Regex pitfall:** `^lab.orders.` is not the same as `^lab\.orders\.`. Unescaped dots match **any single character**. Overly broad patterns such as `.*` can affect new queues created by other apps. Always test every regex against a sample list of names before deploying to production.

### 2.2. Values of `apply-to`

| `--apply-to` | Target |
| --- | --- |
| `queues` | **All queue types**, including classic, quorum, and streams |
| `classic_queues` | Classic queues only |
| `quorum_queues` | Quorum queues only |
| `streams` | RabbitMQ streams only |
| `exchanges` | Exchanges only |
| `all` | All exchanges and all queue types |

If `--apply-to` is omitted, the default is `all`. If `--priority` is omitted, the default is `0`.

Do not confuse **policies with `apply-to=streams`** with AMQP 0-9-1 classic queues. A parameter supported on classic/quorum may be unsupported on streams or follow different precedence rules. Pick a specific resource type and compatible keys rather than applying `all` everywhere.

### 2.3. Vhost Is a Separate Boundary

A policy defined in `policy-lab` does not automatically apply to a same-named queue in `orders-prod`. Likewise, a policy placed in the `/` vhost does not apply to a newly created vhost.

Resources and policies live in the **same cluster**, yet that does not make policies cluster-wide independent of vhost. To enforce a standard across multiple vhosts, manage policies per vhost through automation or configuration deployment pipelines.

## 3. Precedence Rule: Highest Wins, NO Merging Across User Policies

Suppose the same vhost has three **user policies**:

| Policy | Regex | Priority | Definition |
| --- | --- | ---: | --- |
| `orders-defaults` | `^lab\.orders\.` | 0 | `{"message-ttl":120000,"max-length":5000}` |
| `orders-retry` | `^lab\.orders\.retry\.` | 10 | `{"message-ttl":30000}` |
| `orders-critical` | `^lab\.orders\.critical\.` | 20 | `{"max-length":300}` |

All three have `apply-to=queues`.

For `lab.orders.retry.q`, both `orders-defaults` and `orders-retry` match. **`orders-retry` wins because priority 10 is greater than 0.**

Common misconception: the queue does **not** get `message-ttl=30000` from `orders-retry` **plus** `max-length=5000` from `orders-defaults`. RabbitMQ picks **one user policy** per queue; it does not combine two matching user policy definitions.

| Queue | Matching User Policies | Selected User Policy | Keys Provided by User Policy |
| --- | --- | --- | --- |
| `lab.orders.created.q` | `orders-defaults` | `orders-defaults` (0) | `message-ttl=120000`, `max-length=5000` |
| `lab.orders.retry.q` | `orders-defaults`, `orders-retry` | **`orders-retry` (10)** | `message-ttl=30000`; **no** `max-length=5000` inherited from defaults |
| `lab.orders.critical.q` | `orders-defaults`, `orders-critical` | **`orders-critical` (20)** | `max-length=300`; **does not** inherit TTL 120000 |
| `lab.payments.events.q` | None | None | No keys from these three policies |

~~~mermaid
flowchart TD
    Q["Queue: lab.orders.retry.q"] --> A{"Matches user policies?"}
    A --> P1["orders-defaults<br/>priority 0"]
    A --> P2["orders-retry<br/>priority 10"]
    P1 --> D{"Compare priority"}
    P2 --> D
    D --> W["Select orders-retry (10)"]
    W --> F["message-ttl=30000"]
    W -.-> N["DOES NOT take max-length=5000<br/>from losing policy"]
~~~

### 3.1. The Right Way to Combine Attributes

If the retry queue **also** needs a message count limit, add that key to the **winning policy itself**:

~~~bash
rabbitmqctl set_policy -p policy-lab \
  orders-retry '^lab\.orders\.retry\.' \
  '{"message-ttl":30000,"max-length":5000}' \
  --priority 10 --apply-to queues
~~~

This **updates** the existing policy by name; RabbitMQ re-evaluates it. Do not add a fourth policy just to "merge" `max-length`, because RabbitMQ still picks only one user policy.

### 3.2. What If Two Policies Have the Same Priority?

When **two user policies match the same resource and have equal priority**, the chosen winner is **non-deterministic**; never rely on alphabetical policy name, CLI execution order, creation time, or regex length to predict it.

For example, never keep both simultaneously:

~~~bash
rabbitmqctl set_policy -p policy-lab \
  bad-a '^lab\.orders\.' \
  '{"message-ttl":120000}' \
  --priority 10 --apply-to queues

rabbitmqctl set_policy -p policy-lab \
  bad-b '^lab\.orders\.retry\.' \
  '{"max-length":500}' \
  --priority 10 --apply-to queues
~~~

For `lab.orders.retry.q`, both `bad-a` and `bad-b` match with priority 10. **There is no stable winner guarantee.** Delete both test policies `bad-a` and `bad-b` after observing, before continuing the lab.

**Recommendation:** design an intentional priority ladder (e.g., defaults 0, functional 10, exceptions 20) ensuring no ties occur on the same resource type and vhost. Add CI validation for expected patterns and priorities.

### 3.3. Negative Priority and Blanket Policies

A blanket policy often uses `.*` to match every queue in a vhost; setting a **negative** priority lets specific policies with non-negative priorities take precedence:

~~~bash
rabbitmqctl set_policy -p policy-lab \
  lab-safety-net '.*' \
  '{"max-length":20000}' \
  --priority -10 --apply-to queues
~~~

**Note:** this is a blanket user policy, not an operator policy. It can still be **completely replaced** by a specific user policy (priority 0/10/20), so it does not guarantee a limit is always enforced. To impose an overload ceiling regardless of which user policy apps use, use an **operator policy**.

## 4. Precedence of User Policy, `x-arguments`, and Operator Policy

Effective configuration cannot be deduced from priority alone. After RabbitMQ selects a user policy, you must also consider:

1. **Client-provided optional arguments**: `x-*` parameters passed when the app calls `queueDeclare` (Java Client) or `QueueBuilder` (Spring AMQP).
2. **User policy**: the single winning policy by priority, pattern, and `apply-to`.
3. **Operator policy**: administrative resource policy with its own matching and priority, empowered to enforce guardrails.

### 4.1. User Policy and `x-arguments`

For **most queue arguments**, if the same key is declared in both a user policy and application `x-arguments`, **`x-arguments` wins**. For example:

~~~java
// RabbitMQ Java Client: declare a classic queue with hard-coded TTL in code.
import java.util.Map;

Map<String, Object> args = Map.of("x-message-ttl", 15000);
channel.queueDeclare(
    "lab.orders.created.q", true, false, false, args
);
~~~

If this queue matches `orders-defaults` with `message-ttl=120000`, the queue's effective TTL is typically **15,000 ms declared by the application**, not 120,000 ms from the user policy.

**Exceptions by queue/argument type:** stream configurations and quorum queue `overflow` have dedicated precedence rules where policies can beat client arguments. Never mechanically apply "x-arguments always win" across all RabbitMQ versions/types; read the docs for each specific parameter.

**Specifically for `max-length`/`max-length-bytes`**, RabbitMQ's Queue Length Limit documentation notes that when set by both policy and client arguments, the **smaller limit** applies. Thus, load limits should be verified per **specific key**, rather than generalizing TTL's client-wins rule to every limit type.

Therefore, for parameters intended to change flexibly in operations (TTL, DLX, length limits), **avoid hard-coding `x-arguments` if you plan to control them via user policies**. Conversely, declaration-fixed parameters (such as queue type) must still be decided through the appropriate mechanism.

### 4.2. Operator Policy Is a Separate Guardrail Layer

An operator policy has its **own** matching and priority pass, after which it is combined with user policies and client arguments per resource-protection rules. It is **not a user policy with a larger priority**.

Suppose the operator declares:

~~~bash
rabbitmqctl set_operator_policy -p policy-lab \
  orders-guard '^lab\.orders\.' \
  '{"max-length":1000,"message-ttl":60000}' \
  --priority 50 --apply-to queues
~~~

For these numeric limit keys, RabbitMQ uses the **stricter** (smaller) value between the app/user-policy config and the operator policy:

| Queue / Scenario | User Policy / Client Args | Operator Guard | Expected Effective Value |
| --- | --- | --- | --- |
| `lab.orders.created.q` | `max-length=5000`, `message-ttl=120000` | 1000, 60000 | `max-length=1000`, `message-ttl=60000` |
| `lab.orders.retry.q` | `message-ttl=30000` (retry policy) | 1000, 60000 | `max-length=1000`, `message-ttl=30000` |
| `lab.orders.critical.q` | `max-length=300` | 1000, 60000 | `max-length=300`, `message-ttl=60000` |
| App hard-codes `x-max-length=200` | 200 | 1000 | `max-length=200`, keeping the **stricter** limit |
| App hard-codes `x-max-length=2000` | 2000 | 1000 | `max-length=1000`, operator prevents exceeding cap |

**Note:** the example uses only `max-length` and `message-ttl`, which are limits supported by operator policies on classic/quorum queues. Other parameters have different rules: `overflow`, for instance, resolves to the operator policy value rather than simply taking a minimum; and not every optional argument is allowed in operator policies.

~~~mermaid
flowchart TD
    C["Application: x-max-length=2000"] --> M{"Resolution"}
    U["User policy: max-length=5000"] --> M
    O["Operator policy: max-length=1000"] --> M
    M --> R["Effective limit: 1000"]
    R --> E["Queue cannot exceed operator cap"]
~~~

### 4.3. Do Not Use Operator Policies for Everything

Operator policies primarily support a **constrained set of guardrail keys** such as TTL, `expires`, `max-length`, `max-length-bytes`, and certain quorum/stream parameters depending on version. They are not the place for general DLX/alternate-exchange/federation configs. For routing features like DLX, use **user policies** or other official configuration methods.

Moreover, an operator policy can alter business semantics (for example, lowering TTL from 2 minutes to 30 seconds causes messages to expire early). Before applying broad guardrails, assess which queues hold critical messages, processing SLAs, dead-letter capability, and permissions.

## 5. Things That Cannot Be Changed via Policies

Not every parameter passed to `queueDeclare` is a policy key.

| Parameter | Settable via Policy? | Reason / How to Handle |
| --- | --- | --- |
| `x-queue-type=classic/quorum/stream` | **No** | Queue type is fixed at declaration; changing requires a new name/migration, not redeclaring a different type. |
| `x-max-priority` on classic queue | **No** | Priority level count on a classic queue is fixed at creation and cannot be changed dynamically via policy. |
| `durable`, `exclusive`, `autoDelete` | **No** | Queue declaration flags, not runtime policies. |
| `message-ttl` | **Yes** for supported queue types | Updatable via policy, subject to precedence with `x-message-ttl` and operator limits. |
| `max-length`/`max-length-bytes` | **Yes** on supported queue types | Tightening limits can affect existing messages; check `overflow` and DLX. |
| `dead-letter-exchange`, `dead-letter-routing-key` | **Yes** on supported queues | Points to DLX only; DLX, bindings, and target queue must actually exist. |
| `alternate-exchange` | **Yes** on supported exchanges | Redirects unroutable messages; distinct from queue DLX. |
| `routing key` of a specific binding | **No** | Create/delete bindings rather than attempting to set binding keys with policy regexes. |

**Do not confuse policy priority with message priority:** policy priority picks **which configuration applies**; message priority is a per-message property prioritizing delivery on supporting queues. Quorum queues since RabbitMQ 4.3 have 32 fixed message priority levels, whereas classic queues use `x-max-priority` at declaration. You cannot use `--priority 50` on a policy to boost delivery priority for an order message.

## 6. End-to-End Lab: Set Priorities and Predict Effective Policy

> **Practice only in a lab broker/vhost.** Policy commands can **immediately affect running queues**, including existing messages. Never test on production vhosts or someone else's queues.

### 6.1. Create a Separate Vhost

A lab environment administrator runs:

~~~bash
rabbitmqctl add_vhost policy-lab
~~~

The connecting account declaring queues must have appropriate `configure`, `write`, and `read` permissions on `policy-lab`. If using the Management UI, grant least-privilege permissions. These `rabbitmqctl` commands are node-admin operations; they are not runnable by default from an application container.

### 6.2. Declare Three User Policies

~~~bash
# Default for all lab.orders.* queues
rabbitmqctl set_policy -p policy-lab \
  orders-defaults '^lab\.orders\.' \
  '{"message-ttl":120000,"max-length":5000}' \
  --priority 0 --apply-to queues

# Exception for retry queues (priority higher than 0)
rabbitmqctl set_policy -p policy-lab \
  orders-retry '^lab\.orders\.retry\.' \
  '{"message-ttl":30000}' \
  --priority 10 --apply-to queues

# Exception for critical queues
rabbitmqctl set_policy -p policy-lab \
  orders-critical '^lab\.orders\.critical\.' \
  '{"max-length":300}' \
  --priority 20 --apply-to queues

rabbitmqctl list_policies -p policy-lab
~~~

**Predicted result:** `lab.orders.retry.q` gets user policy `orders-retry` even though `orders-defaults` also matches; `lab.orders.critical.q` gets `orders-critical`; `lab.orders.created.q` gets `orders-defaults`.

### 6.3. Create Queues via Java Client

Here is an illustrative Java class runnable with a compatible `com.rabbitmq:amqp-client` dependency and a ready lab broker:

~~~java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

public class PolicyLabQueues {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setVirtualHost("policy-lab");
        factory.setUsername("policy_lab_user");
        factory.setPassword(
            System.getenv("RABBITMQ_POLICY_LAB_PASSWORD"));

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            for (String name : new String[]{
                    "lab.orders.created.q",
                    "lab.orders.retry.q",
                    "lab.orders.critical.q",
                    "lab.payments.events.q"}) {
                // null arguments: do not hard-code TTL/max-length.
                channel.queueDeclare(name, true, false, false, null);
                System.out.println("Declared " + name);
            }
        }
    }
}
~~~

**Before running**, create user `policy_lab_user` (or substitute an existing lab account), put the secret in the environment variable, and grant permissions on `policy-lab`. Never commit passwords into source. These queues are durable classic queues under matching vhost settings; if your broker/vhost uses a different default queue type, declare the type explicitly or align queue types in your lab plan.

Do not declare `x-message-ttl` or `x-max-length` in code at this step, so you can observe **user policies taking effect** without being shadowed by client arguments.

### 6.4. Inspect Policies and Effective Configuration

~~~bash
# List user policies in the vhost
rabbitmqctl list_policies -p policy-lab

# Inspect the selected policy and operator policy for each queue
rabbitmqctl list_queues -p policy-lab \
  name type policy operator_policy arguments effective_policy_definition

# If exchange policies exist, inspect matches and exchange types
rabbitmqctl list_exchanges -p policy-lab name type policy
~~~

Column meanings:

| Column | Meaning |
| --- | --- |
| `policy` | **Name of the winning user policy**, not a list of all matching policies |
| `operator_policy` | Name of the active operator policy, if any |
| `arguments` | Optional arguments **declared by the client** on the queue |
| `effective_policy_definition` | Resolved keys from user + operator policies per CLI; read alongside `arguments` to analyze client `x-arguments` overrides |
| `type` | Actual queue type: `classic`, `quorum`, or `stream` |

**Proper verification:** do not look only at `list_policies` because it shows declared policies, **not** which policy wins on each queue. Use `list_queues ... policy operator_policy effective_policy_definition` or open the queue details in the Management UI to inspect the active policy and actual arguments.

### 6.5. Add an Operator Policy and Predict the Limits

~~~bash
rabbitmqctl set_operator_policy -p policy-lab \
  orders-guard '^lab\.orders\.' \
  '{"max-length":1000,"message-ttl":60000}' \
  --priority 50 --apply-to queues

rabbitmqctl list_operator_policies -p policy-lab
rabbitmqctl list_queues -p policy-lab \
  name policy operator_policy effective_policy_definition
~~~

Key outcomes to explain:

- `lab.orders.created.q`: TTL drops from 120,000 to 60,000; max-length drops from 5,000 to 1,000.
- `lab.orders.retry.q`: keeps TTL 30,000 (already stricter than operator's 60,000), gains max-length 1,000 from operator.
- `lab.orders.critical.q`: keeps max-length 300 (stricter than operator's 1,000), gets TTL 60,000 limit from operator.
- `lab.payments.events.q`: does not match `^lab\.orders\.` and is unaffected by the guard.

This is not "operator policy 50 beats user policy 20 because 50 is larger." Each policy kind has its **own** selection pass, and then effective key values are resolved per parameter rules.

### 6.6. Update and Roll Back

To modify a policy, re-set the **same name** with the full desired definition:

~~~bash
rabbitmqctl set_policy -p policy-lab \
  orders-retry '^lab\.orders\.retry\.' \
  '{"message-ttl":30000,"max-length":5000}' \
  --priority 10 --apply-to queues
~~~

Updated policies apply to existing queues shortly afterward; do not assume a full cluster restart is needed, nor assume propagation occurs on every node within the exact same millisecond.

At the end of the lab, remove policies with the proper admin commands:

~~~bash
rabbitmqctl clear_operator_policy -p policy-lab orders-guard
rabbitmqctl clear_policy -p policy-lab orders-critical
rabbitmqctl clear_policy -p policy-lab orders-retry
rabbitmqctl clear_policy -p policy-lab orders-defaults
~~~

**Do not delete user/operator policies outside the lab.** If deleting the lab vhost afterward, confirm **no data needs to be kept**, since deleting a vhost removes all queues, exchanges, and messages inside it. The rollback commands above only clear policies, not queues.

## 7. How Do Policies Affect Messaging Flows?

Policies are **operational configurations**, yet changing a policy can create very real business effects:

### 7.1. TTL and Dead-Lettering

A queue holding messages whose TTL is lowered may immediately qualify many messages as expired. With a DLX, the broker can dead-letter expired messages per queue semantics; without a valid destination, messages can be discarded.

Example user policy attaching a DLX to error queues; keep JSON on **one line** for valid Bash syntax:

~~~bash
rabbitmqctl set_policy -p policy-lab orders-errors \
  '^lab\.orders\.errors\.' \
  '{"dead-letter-exchange":"lab.orders.dlx","dead-letter-routing-key":"order.failed"}' \
  --priority 30 --apply-to queues
~~~

If `orders-errors` beats another policy on `lab.orders.errors.q`, `message-ttl` and `max-length` keys from the losing policy **are not inherited**. To have both TTL and DLX apply, put all required keys in the **winning policy itself** or apply operator limits where supported.

### 7.2. Queue Length and Overflow

Lowering `max-length` does not magically "increase capacity" when a queue backlog is large. Depending on `overflow`, RabbitMQ can drop older messages (`drop-head`) or reject new publishes (`reject-publish`); with a DLX, discarded items may be dead-lettered per broker rules.

In Java/Spring AMQP designs using publisher confirms, **the broker can emit a NACK for rejected publishes** under overflow semantics. Therefore, test publisher confirms, mandatory returns, queue depth, DLX routing, and error metrics after adjusting limits.

### 7.3. Retry and Dead-Letter Queues

Policies can configure TTL/DLX for retry queues, allowing delay tuning without redeploying consumers. However:

- The retry queue must have the **right binding to the retry exchange**, and the DLX routing back to the work exchange must exist.
- Message TTL is not a precision timer; never assert exact millisecond expiry in integration tests.
- An unintended blanket TTL policy can match **parking/DLQ** queues and purge messages needed for investigation prematurely.
- If multiple user policies match a retry queue, only the winning policy takes effect; keys from a "base TTL" policy and a "DLX policy" do not combine automatically.

### 7.4. Policies Do Not Replace Publisher Confirms or Consumer ACKs

A queue matching a policy does not prove a publisher sent successfully or a consumer finished processing. You still need:

- Publisher confirms (broker ACK/NACK) and mandatory returns for unroutable messages.
- Consumer acknowledgements (`AUTO` or `MANUAL` in Spring) after business processing succeeds.
- Bounded retries, DLQ/parking, and idempotency to handle redeliveries.
- Monitoring of queue depth, expired/rejected counts, DLX routing, and connection health.

## 8. How Policies Differ Across Classic, Quorum, and Streams

| Aspect | Classic Queue | Quorum Queue | Stream |
| --- | --- | --- | --- |
| Select target type via `apply-to` | `classic_queues` | `quorum_queues` | `streams` |
| `x-queue-type` via policy? | No | No | No |
| `message-ttl` | Supported on appropriate type/config | Supported with quorum semantics | Do not assume classic/quorum behavior; use stream retention keys |
| Message count limit | `max-length`/bytes per feature | `max-length`/bytes per feature | Primarily uses stream size/retention limits |
| Storage and error handling | FIFO/priority, ACK, DLX | Replication/quorum, delivery limit, DLX | Offsets/retention; standard queue consumer ACK mechanisms do not apply the same way |
| Message priority | `x-max-priority` set at declare | 32 fixed levels from RabbitMQ 4.3, no `x-max-priority` needed | Not used as a priority queue |

Using `queues` can unintentionally match streams if your regex is broad. For features supported only on classic or quorum, choose the specific `apply-to`; using unsupported keys can be rejected, ignored, or behave differently by version.

**Do not interpret a policy's `priority` column as message delivery priority.** These are independent concepts:

~~~text
Policy priority 20     -> which configuration wins on lab.orders.critical.q?
Message priority 20    -> which message is delivered to consumers first on a supporting queue?
Consumer priority 20   -> which consumer gets dispatch preference?
~~~

These three priority systems are not interchangeable.

## 9. Safe Policy Deployment Workflow

### Step 1: Inventory

List actual queues/exchanges in the vhost, queue types, `x-arguments`, and existing policies. Test pattern matches before applying:

~~~bash
rabbitmqctl list_queues -p policy-lab \
  name type arguments policy operator_policy
rabbitmqctl list_exchanges -p policy-lab name type policy
rabbitmqctl list_policies -p policy-lab
rabbitmqctl list_operator_policies -p policy-lab
~~~

For production, capture a **snapshot** of configs and resource lists (e.g., audited definitions export), avoiding exposing sensitive credentials in CI logs.

### Step 2: Design Priority and Ownership

- Define who owns user policies per domain and who manages operator guardrails.
- Use `^`-anchored regexes, escaped dots, narrow `apply-to`, and non-overlapping priorities on shared resources.
- Identify the **single winning policy** for each critical queue; build a resource → expected policy table.
- Include all needed keys in the **winning policy's definition**, rather than expecting other policies to merge.

### Step 3: Assess Impact

Ask before lowering TTL/max-length: what happens to existing queued messages? Is the DLX right? Will parking queues match? Does processing SLA change? Does adjusting an operator policy alter app behavior even when the app declares different `x-arguments`?

### Step 4: Test in Lab/Staging Vhost

Apply the policy, create representative queues, and verify with `list_queues ... effective_policy_definition`. Publish test messages with publisher confirms/mandatory, consume them, and verify DLX, TTL, and overflow if configured.

### Step 5: Gradual Rollout and Monitoring

For production, prefer small queue groups/canary rollouts while monitoring:

- `messages_ready`, `messages_unacknowledged`, and message age.
- Publisher confirm latency/NACKs, mandatory returns.
- Expired, rejected, dead-lettered message counts, and DLQ backlog.
- Memory/disk pressure, queue leaders, throughput, and connection health.
- Whether the policy actually applied across running queues after the update.

If results deviate from expectations, **roll back to the saved policy definition** instead of deleting blindly. Reverting a policy does not restore messages already expired by TTL or dropped by prior limits.

## 10. Diagnosing Common Issues

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Policy created, but queue is unaffected | Wrong vhost, regex mismatch, `apply-to` doesn't match queue/exchange type | Check `list_policies -p ...`, queue name, type, and `policy` column. |
| Effective TTL differs from user policy | App declared `x-message-ttl` or operator policy caps it | Inspect `arguments`, `policy`, `operator_policy`, effective definition. |
| `orders-defaults` has max-length, retry queue lacks it | Higher-priority `orders-retry` does not inherit keys from losing policy | Add max-length to `orders-retry` or use an appropriate operator guard. |
| Behavior flips unpredictably with no policy edits | Two matching policies have **equal priority** | Fix patterns or priorities; eliminate ties. |
| Operator limit cannot be exceeded despite high user policy priority | Operator policy is a separate tier; doesn't lose due to smaller priority number | Check operator policies; never compare priorities across the two kinds. |
| Classic queue didn't turn into quorum after policy edit | `x-queue-type` is not dynamically supported | Plan a new queue and migration; never redeclare with a different type. |
| Set `x-max-priority` via policy, queue isn't prioritized | Classic priority levels are set only at queue declaration | Create a new queue with proper client args. |
| DLQ stays empty despite configured policy | Wrong DLX exchange/binding, unroutable key, losing policy, or `x-arguments` override | Verify source queue, DLX, target queue, mandatory/confirms, and `x-death`. |
| Backlog disappeared after policy change | Lowered TTL/max-length or lossy overflow | Check message loss/DLX, roll back, and revise rollout workflow. |
| Regex matched unintended queues | Unescaped dots, `.*` pattern, or overly broad `apply-to=all` | Anchor with `^`/`$`, test against name lists, restrict `apply-to`/vhost. |
| New queues pick up policy, old queues seem unchanged | Reapplication propagation delay, busy queue, or app hard-coded args | Inspect effective policy, allow brief propagation, check precedence. |
| Policy sets DLX, but routing fails | Policies do not create bindings/exchanges for the app | Declare complete topology via Java/Spring/`RabbitAdmin` or broker admin. |
| Tried adding TTL alone via another policy to a winning policy | RabbitMQ does not merge two user policies | Update the full definition of the winning policy. |

## 11. Practice Exercises and Self-Assessment Questions

### Practice Exercises

1. Create vhost `policy-lab`, grant permissions to the lab account, and declare the four queues from section 6; omit TTL/max-length from client args.
2. Create `orders-defaults` (priority 0) and `orders-retry` (priority 10); predict which policy applies to `lab.orders.retry.q` and explain why `max-length=5000` from defaults is absent.
3. Create `orders-critical` (priority 20) and verify with `list_queues name policy effective_policy_definition`.
4. Add an operator policy capping `max-length=1000` and `message-ttl=60000`; explain why the retry queue keeps TTL 30000.
5. Declare a separate Java queue with `x-message-ttl=15000`; verify precedence with user policy and operator cap.
6. Create two user policies with equal priority matching the same queue in a **test environment**, observe non-deterministic winner behavior, and delete both policies immediately afterward.
7. Create a policy with `--apply-to exchanges` for a supported exchange parameter; prove queues with the same prefix are **not** affected.
8. Update `orders-retry` to add `max-length`, verify config after reapplication; roll back the policy and verify the queue still exists.
9. Write a simple script/contract test over your list of policy regexes + priorities + resources that fails on ties or if critical queues fail to match expected policies.
10. Attempt changing queue type via policy and explain why it is unsupported; **never delete production queues** to test this.

### Questions

1. If two user policies match one queue—one with priority 5 and one with priority 20—which policy takes effect?
2. If the priority-20 user policy specifies only `message-ttl`, does it inherit `max-length` from the priority-5 user policy?
3. Why doesn't `--apply-to queues` affect an exchange even when the pattern matches its name?
4. When two matching policies share the same priority, can creation order be relied upon to determine the winner?
5. Why can application `x-message-ttl` shadow a user policy TTL while an operator policy can still cap it?
6. Is an operator policy equivalent to a "user policy with infinite priority"?
7. Why can't a classic queue be converted to quorum via `set_policy`?
8. Does policy priority control the order in which messages are delivered to consumers?

**Completion criteria:** given a list of queues/exchanges, vhost, regexes, `apply-to`, and priorities, you can predict the **single winning user policy**, distinguish operator guardrails, calculate effective limits, and verify via CLI/Management UI before deploying to real environments.

## 12. References

- [RabbitMQ — Policies](https://www.rabbitmq.com/docs/policies): regex, `apply-to`, policy priority, operator policies, precedence, and unsupported parameters.
- [RabbitMQ — rabbitmqctl Manual](https://www.rabbitmq.com/docs/man/rabbitmqctl.8): `set_policy`, `list_policies`, `set_operator_policy`, `clear_policy`, `list_queues`.
- [RabbitMQ — HTTP API Reference](https://www.rabbitmq.com/docs/http-api-reference): `/api/policies/{vhost}`, `/api/operator-policies/{vhost}`, and HTTP methods.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): client optional arguments, policy precedence, queue types, and declaration equivalence.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): defining `dead-letter-exchange` via policy, dead-letter events, and routing paths.
- [RabbitMQ — Time-to-Live and Expiration](https://www.rabbitmq.com/docs/ttl): `message-ttl`, queue expiration, impact on messages and broker.
- [RabbitMQ — Queue Length Limit](https://www.rabbitmq.com/docs/maxlength): `max-length`, `max-length-bytes`, and overflow.
- [RabbitMQ — Priority Support in Queues](https://www.rabbitmq.com/docs/priority): distinguishing message priority from policy priority and queue-type constraints.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): delivery limit, replication, TTL, and queue-type capabilities.

> **Key takeaway:** RabbitMQ selects **one user policy with the highest priority** among policies matching the **same vhost, regex, and `apply-to`**. User policy definitions **do not stack**; equal priorities can produce non-deterministic selection. **Operator policies** are a separate guardrail tier, and client `x-arguments` have precedence rules that must be checked. Always inspect the **effective configuration on each specific queue**, not just the list of declared policies.
