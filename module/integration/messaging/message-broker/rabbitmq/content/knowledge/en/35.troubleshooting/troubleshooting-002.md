# ACCESS_REFUSED and Inspecting Users, Virtual Hosts, and Permissions in RabbitMQ

A newly deployed Java/Spring Boot service reports `ACCESS_REFUSED`. The operations team rotates the password several times, yet the error persists; the AMQP connection already succeeded, and only the consumer fails to read queue `orders.billing`. In another case, a new user is created, yet the application cannot open a connection to vhost `orders`. Both are **access control failures**, but they occur at **different layers** and cannot be fixed the same way.

This lesson belongs to the **Troubleshooting** chapter of the RabbitMQ module: from exchanges, queues, bindings, and routing to Java Client/Spring AMQP, reliability, and cluster operations. The focus is distinguishing **authentication** (verifying identity), **virtual host access**, **resource authorization** (`configure/write/read`), and **topic authorization**; collecting evidence from broker/client; and resolving `403 ACCESS_REFUSED` using **least-privilege** permissions instead of granting `.* .* .*` to all users.

**Scope:** RabbitMQ **4.4 / AMQP 0-9-1** and Spring Boot 3.x or compatible Java Client. Some permission checks, especially **passive declarations**, changed in RabbitMQ 4.3.1; if running an older version, consult the docs for your actual version. Commands below that modify users/vhosts/permissions are strictly for an **isolated lab with admin rights**—never run them directly in production or alter someone else's permissions just to "test."

## 1. Learning Objectives

After this lesson, you can:

1. Read logs and distinguish **TCP/TLS connectivity failure**, **bad login credentials**, **missing vhost access**, and **insufficient resource permissions**.
2. Understand AMQP `403 ACCESS_REFUSED` when a channel is closed and distinguish it from `404 NOT_FOUND`, `405 RESOURCE_LOCKED`, and `406 PRECONDITION_FAILED`.
3. Inspect `username`, auth backend, password/secret, effective vhost, host/port/TLS, and permissions of a service account.
4. Use `rabbitmqctl` commands to list users, vhosts, user permissions, topic permissions, and check logs **without altering configuration**.
5. Explain the exact meaning of the three regular expressions `configure`, `write`, and `read` for each AMQP 0-9-1 operation.
6. Design separate users for publishers, consumers, and topology deployers with minimal permissions.
7. Spot failures caused by `RabbitAdmin`/Spring AMQP auto-declaring exchanges, queues, or bindings when a user only has publish/consume rights.
8. Distinguish RabbitMQ Management UI tags from permissions to execute AMQP operations.
9. Diagnose URI issues for vhost `/`, URL percent-encoding, and the difference between a vhost name and a routing key/queue name.
10. Reproduce the error in a lab with the Java Client and handle closed channels properly.
11. Account for cached authorization decisions, credential rotation, LDAP/OAuth2/mTLS, and application reconnects.
12. Write a remediation runbook with evidence, post-change verification, and without over-privileging accounts.

## 2. Four-Gate Access Control Model

```mermaid
flowchart TD
    A["Java / Spring AMQP<br/>host, port, TLS, username, secret, vhost"] --> T{"TCP/TLS<br/>connected?"}
    T -->|"No"| N["DNS, TLS, firewall, port<br/>not a resource 403 ACL"]
    T -->|"Yes"| AUTH{"Authentication<br/>identity verified?"}
    AUTH -->|"No"| F1["Login refused<br/>connection closed"]
    AUTH -->|"Yes"| VH{"User allowed into<br/>requested vhost?"}
    VH -->|"No"| F2["access to vhost refused<br/>connection closed"]
    VH -->|"Yes"| RES{"configure/write/read<br/>match resource?"}
    RES -->|"No"| F3["403 ACCESS_REFUSED<br/>usually closes channel"]
    RES -->|"Yes"| TOPIC{"Topic authorization?<br/>routing key allowed?"}
    TOPIC -->|"No"| F4["Topic access refused<br/>channel/operation fails"]
    TOPIC -->|"Yes"| OK["AMQP operation permitted"]
```

**Four questions must be separated:**

- **AuthN:** Does the broker know who the user is? Are username/password, X.509+EXTERNAL, OAuth2 token, or LDAP valid?
- **Vhost access:** Is the authenticated user allowed to **enter** vhost `orders`? Does the vhost exist?
- **Resource AuthZ:** Inside that vhost, is the user permitted to run `queue.declare`, `basic.publish`, `basic.consume`, `queue.bind` on **that specific resource name**?
- **Topic AuthZ:** For a topic exchange with topic permissions, is the routing key allowed?

Never treat "login success" as proof that `basic.publish` or `basic.consume` will succeed. A successful AMQP connection only proves AuthN and vhost access passed; resource permissions are typically checked **when the operation runs**.

## 3. Identifying Errors by Stage and Reply Code

| Client-Side Symptom | Typical Stage | Cause to Check | Next Step |
| --- | --- | --- | --- |
| `UnknownHostException`, `Connection refused` | Before AMQP handshake | DNS, broker not listening, Service/port, firewall | Network/listeners; do not edit permissions |
| `SSLHandshakeException` | TLS negotiation | CA/truststore, hostname, mTLS/client cert, TLS protocol | Check TLS/listener; do not disable verification |
| `AuthenticationFailureException` or login refused | AMQP authentication | Username/password, disabled/deleted user, backend, SASL mechanism | Broker logs + identity backend |
| `PossibleAuthenticationFailureException` or EOF at start | Early connection handshake | Auth failure notification unsupported, network/protocol mismatch | Broker logs are decisive |
| `access to vhost 'orders' refused` | `connection.open` | User lacks permission entry on vhost, wrong vhost | `list_user_permissions` and vhost |
| `403 ACCESS_REFUSED - access to queue ...` | Channel operation | `read/write/configure` regex does not match queue | Find exact operation + resource |
| `403 ACCESS_REFUSED - access to exchange ...` | Channel operation | Publish, declare, bind, DLX/AE, or topic ACL | Identify verb/target exchange |
| `404 NOT_FOUND` | Channel operation | Queue/exchange does not exist in **vhost** | Check topology instead of granting permissions |
| `405 RESOURCE_LOCKED` | Channel operation | Exclusive queue owned by another connection | Check queue lifecycle; do not loosen ACL |
| `406 PRECONDITION_FAILED` | Channel operation | Queue/exchange redeclared with different args/type/durability | Compare existing properties; do not edit permissions |
| HTTP `401`/`403` from Management API | HTTP API/UI | HTTP authentication, user tags, endpoint permissions | Separate from AMQP `403` |

RabbitMQ classifies channel protocol errors such as `403`, `404`, `405`, and `406` as **channel exceptions**. The broker closes the offending channel; the underlying connection can stay alive and open new channels. Continuing to send on a **closed channel** causes secondary errors that clutter logs. <https://www.rabbitmq.com/docs/channels>

### 3.1. Do Not Assume `ACCESS_REFUSED` Always Means Wrong Password

AMQP 0-9-1 allows RabbitMQ to report authentication errors when opening a connection via **`connection.close ACCESS_REFUSED`** if the client supports the `authentication_failure_close` extension. Older clients may only see the TCP connection drop and report "possible authentication failure." Meanwhile, when an already logged-in user is denied an operation on a queue/exchange, you typically see **`channel.close reply-code=403`**.

Therefore, read **reply code + channel/connection + reply text + AMQP operation + broker logs**, rather than relying solely on the string `ACCESS_REFUSED`. <https://www.rabbitmq.com/docs/auth-notification>

### 3.2. Reading the Key Parts of a Channel Exception

**Hypothetical** example modeled after broker log format:

```text
Channel error on connection ... (vhost: 'orders', user: 'orders_reader'),
channel 1:
operation basic.consume caused a channel exception access_refused:
access to queue 'orders.billing' in vhost 'orders'
refused for user 'orders_reader'
```

Meaning:

1. User `orders_reader` already connected to vhost `orders`.
2. The rejected command is `basic.consume`, not login.
3. The resource lacking permission is **queue `orders.billing`**, not an exchange.
4. Check the user's **`read` regex** on **vhost `orders`**, rather than granting cluster-wide permissions.
5. Because the broker closed the channel, after fixing the ACL you must create a **new channel/consumer** or let the listener container recover; do not reuse the closed channel.

### 3.3. A Different Log for Missing Vhost Access

```text
Error on AMQP connection ... (user: 'orders_reader', state: opening):
access to vhost 'orders' refused for user 'orders_reader'
```

This is a failure **while opening the connection**, with no resource operation such as `queue.declare` or `basic.consume`. Either the user has not been assigned any permission entry for that vhost, or it only has permissions on `/`. An appropriate `set_permissions -p orders` command can allow the user into the vhost, **only after verifying the right account and business need**.

## 4. First 5–10 Minutes Triage Procedure

### 4.1. Record Evidence First, Do Not Mutate Yet

| Item to Collect | Example | What to Redact |
| --- | --- | --- |
| UTC time + instance | `2026-11-28T07:00:00Z`, `orders-worker-02` | Omit unrelated personal IPs |
| RabbitMQ version/node | `rabbit@rmq1`, 4.4.x | None |
| Protocol, listener | AMQP 0-9-1 `5672` / AMQPS `5671` | None |
| Client-configured username | `orders_reader` | Never print secrets |
| Vhost requested by client | `orders` or `/` | None |
| Resource + operation | `queue.declare orders.billing` | Never print payload/credentials |
| Reply code/text | `403 ACCESS_REFUSED` | Strip sensitive content if any |
| Backend in use | Internal, LDAP, OAuth2, mTLS | Never log raw JWT/cert private keys |
| Change timeline | Deploy, password rotation, migration, topology change | Keep secrets out of incident tickets |

**Do not** enable full DEBUG logging containing sensitive frames/properties and paste it into public chat. In production, trace using **vhost/user/resource/operation/time window** and service correlation IDs—never log raw passwords, SASL responses, JWTs, or message bodies.

### 4.2. Quick Decision Tree

```mermaid
flowchart TD
  START["App sees ACCESS_REFUSED?"] --> C{"TCP/TLS to broker succeeds?"}
  C -->|"No"| NET["Check listener/DNS/TLS<br/>do not edit RabbitMQ ACL"]
  C -->|"Yes"| L{"Broker log: login refused?"}
  L -->|"Yes"| IDENT["Check auth backend, user,<br/>secret, guest loopback"]
  L -->|"No"| V{"Broker log: vhost refused<br/>state opening?"}
  V -->|"Yes"| HOST["Check vhost exists<br/>+ user permissions in vhost"]
  V -->|"No"| M{"channel.close 403<br/>+ operation/resource?"}
  M -->|"Yes"| REG["Map operation → permission<br/>check regex and topic ACL"]
  M -->|"No"| OTHER["Check 404/405/406,<br/>Management HTTP, broker logs"]
  REG --> FIX["Minimal fix, reconnect,<br/>and verify end-to-end"]
  HOST --> FIX
  IDENT --> FIX
```

Find the **first error** before a retry storm causes the app to print hundreds of `AlreadyClosedException`/`Channel shutdown` lines. The initial error usually names the exact failing operation and target resource.

## 5. Reading Logs and Checking Users/Vhosts with **Observation-Only Commands**

RabbitMQ 4.4 provides CLI tools to inspect identities, vhosts, and permissions. Commands must be run from a host with the RabbitMQ CLI and matching Erlang cookie, or inside an authorized broker container/Pod. The commands below **do not modify data or users**.

```bash
# On a RabbitMQ node or LAB container:
rabbitmq-diagnostics status
rabbitmq-diagnostics listeners
rabbitmqctl list_users
rabbitmqctl list_vhosts

# List all vhosts + regex permissions for one user:
rabbitmqctl list_user_permissions orders_reader

# List users and the 3 permission regexes in one vhost:
rabbitmqctl list_permissions -p orders

# Check topic permissions if using topic exchanges:
rabbitmqctl list_topic_permissions -p orders
rabbitmqctl list_user_topic_permissions orders_reader
```

Illustrative sample output:

```text
rabbitmqctl list_user_permissions orders_reader

Listing permissions for user "orders_reader" ...
orders   ^$   ^$   ^orders[.]billing$
```

Correct reading: The user can **connect to vhost `orders`**, has no configure or publish permissions, and only has `read` on the exact queue `orders.billing`. If the app tries to use `orders.billing.retry`, this regex **does not match** and `basic.consume` will be denied—which may be the intended policy rather than a broken config.

### 5.1. With Docker/Kubernetes

```bash
# Docker Compose lab (service named rabbitmq):
docker compose logs --tail=150 rabbitmq
docker compose exec rabbitmq rabbitmqctl list_user_permissions orders_reader

# Kubernetes: replace POD_NAME with actual Pod; do not print secrets:
kubectl logs -n messaging POD_NAME --since=20m
kubectl exec -n messaging POD_NAME -- rabbitmqctl list_permissions -p orders
```

If there are multiple nodes, logs on the **node receiving the connection** are usually the most helpful. When apps go through a load balancer, identify the backend node from broker connection logs/monitoring rather than assuming all errors land on whichever node you SSH'd into.

### 5.2. Reading Broker Logs by Three Patterns

```text
# A. Wrong identity/secret at authentication stage:
PLAIN login refused: user 'orders_reader' - invalid credentials

# B. User authenticated, but lacks access to vhost:
access to vhost 'orders' refused for user 'orders_reader'

# C. Connection opened, resource operation denied:
operation queue.declare caused a channel exception access_refused:
access to queue 'orders.billing' in vhost 'orders'
refused for user 'orders_reader'
```

All three patterns can make a Java app print "access refused," yet their causes differ. When escalating to SRE/security, provide the **error type and resource**, never raw passwords for them to "try logging in for you."

### 5.3. What `list_users` Does **Not** Prove

- That a user exists does not prove the **current password/token is right**.
- Having the `administrator` tag does not automatically grant all **vhost resource permissions**.
- Having permissions on vhost `/` does not grant permissions on vhost `orders`.
- Users listed in RabbitMQ's internal backend may not represent all identities from **LDAP/OAuth2/X.509**.
- Even if regexes look right, external auth backends, topic ACLs, cached connections, and the actual user configured on the failing instance can still differ.

Always correlate CLI output with **the broker log of the failing connection attempt** rather than concluding from a single command.

## 6. Checking Virtual Hosts: Right Name, Right URL, Right Permissions

A **virtual host** is an isolated namespace for resources and permissions. Exchange `orders.events` in vhost `orders` and an exchange also named `orders.events` in vhost `/` are **two different resources**.

### 6.1. Three Questions in Order

1. Does the actual vhost requested by the application **exist** on the target broker/cluster?
2. Does the username in use have a **permission entry in that exact vhost**?
3. After the connection opens, do the `configure/write/read` regexes match the resource and operation?

```bash
# List existing vhosts:
rabbitmqctl list_vhosts

# Compare permissions for the same user across two DIFFERENT vhosts:
rabbitmqctl list_permissions -p /
rabbitmqctl list_permissions -p orders
rabbitmqctl list_user_permissions orders_reader
```

A connection using `virtualHost = "/"` does not automatically switch to `orders` just because the queue name starts with `orders.`. Likewise, a service connecting to the wrong cluster that happens to have a same-named vhost may log in and see a different topology.

### 6.2. URI Pitfall: The `/` Character in a Vhost Must Be Encoded

Per the RabbitMQ AMQP URI Specification:

| Desired Vhost | Correct URI Path | Explanation |
| --- | --- | --- |
| Default vhost `/` | `amqp://broker.example/%2F` | The slash in the vhost name must be percent-encoded |
| `orders` | `amqp://broker.example/orders` | Vhost name is `orders` |
| `team/orders` | `amqp://broker.example/team%2Forders` | Slash **inside** the name must be encoded |
| No path specified | `amqp://broker.example` | Default vhost per client/config, not an empty vhost |

**Do not** write `amqp://broker.example//` for vhost `/`; that is a multi-segment path URI that violates the AMQP URI spec. **Usernames/passwords inside URIs** also require percent-encoding special characters like `@`, `:`, `/`, `%`; better yet, inject secrets separately instead of writing URIs with passwords into logs/CI.

### 6.3. Wrong Vhost Does Not Always Show `403`

A **non-existent** vhost can cause connection open failure such as `NOT_ALLOWED`/connection closure depending on protocol and client version; a vhost that **exists but is unauthorized for the user** logs `access to vhost '...' refused`. Do not assume every vhost failure shows `channel 403`. Always read **server reply text** and broker logs to classify accurately.

### 6.4. Deployment Environment Differences from Local

- Local docker-compose creates `/` while staging creates `orders` via definitions import.
- The pod uses the secret for **user A**, while `spring.rabbitmq.username` in config specifies **user B**.
- One Spring Boot profile sets `spring.rabbitmq.virtual-host`, whereas production `spring.rabbitmq.addresses` points to another cluster.
- The RabbitMQ cluster was restored from old definitions containing queues/vhosts but missing grants for a newly created user.
- A vhost was deleted/recreated; permissions from the old vhost **must not be assumed to remain**.

Always inspect **effective configuration** without exposing passwords/tokens. When multiple sources exist—environment variables, Kubernetes Secrets, Helm values, and Spring profiles—list the **override order** instead of guessing.

## 7. The `configure/write/read` Permission Matrix: Is the Check on the Queue or Exchange?

RabbitMQ uses **three regexes**, scoped **per vhost and per user**:

| Permission | Approximate Meaning | Example Resource |
| --- | --- | --- |
| `configure` | Create, delete, or alter definitions | Declare/delete exchange or queue |
| `write` | Publish/route or write permission in bind | Exchange for publish; **destination queue** in binding |
| `read` | Consume/get or read permission in bind | Queue for consume; **source exchange** in binding |

For AMQP 0-9-1, the table below lists **key operation→permission mappings** from RabbitMQ 4.4 documentation:

| AMQP Operation | `configure` | `write` | `read` |
| --- | --- | --- | --- |
| `exchange.declare` | Exchange declared | — | — |
| `exchange.delete` | Exchange deleted | — | — |
| `queue.declare` | Queue declared | — | — |
| `queue.delete` | Queue deleted | — | — |
| `basic.publish` | — | **Target exchange** | — |
| `basic.consume` / `basic.get` | — | — | **Consumed queue** |
| `queue.purge` | — | — | Purged queue |
| `queue.bind` / `queue.unbind` | — | **Destination queue** | **Source exchange** |
| `exchange.bind` / `exchange.unbind` | — | Destination exchange | Source exchange |
| Declare queue with `x-dead-letter-exchange` | Queue | **DLX exchange** | Queue |
| Declare exchange with `alternate-exchange` | Exchange | **AE exchange** | Source exchange |

**Common surprise:** `queue.bind` **is not simply "configure queue"** in the AMQP 0-9-1 AuthZ table. It requires **write on the destination queue** and **read on the source exchange**. If a deployer only has `configure` without the matching `write/read`, binding fails with `ACCESS_REFUSED`. <https://www.rabbitmq.com/docs/access-control>

### 7.1. Publishing to the Default Exchange Has Special Permission Rules

In AMQP 0-9-1, `basic.publish("", "orders.billing", ...)` sends to the **default exchange** whose AMQP name is empty, with the routing key as the queue name. RabbitMQ **maps the empty exchange name to `amq.default`** during permission checks. Therefore:

- A user with `write` on `^orders[.]billing$` is **not enough** to publish via the **default exchange**.
- `write` must match `amq.default` (e.g., `^amq[.]default$`) in the corresponding vhost.
- This does **not** mean administering the queue; `write` checks the exchange, not a separate "send straight to queue" permission.

A publisher granted `write` only on `orders.events` will be denied if Spring code calls `convertAndSend("orders.billing", payload)` using the **default exchange**, even though the same user can publish via `convertAndSend("orders.events", "orders.created", payload)`.

### 7.2. Passive Declarations Differ from Active Declarations

- `queueDeclare("orders.billing", durable, ...)` is an **active declaration**, requiring `configure` on the queue; if DLX is set, extra checks apply.
- `queueDeclarePassive("orders.billing")` checks whether the queue exists without altering its definition.
- **Since RabbitMQ 4.3.1**, passive `queue.declare`/`exchange.declare` only requires **at least one** of `configure/write/read` on the resource, not necessarily `configure`.
- If the broker is **older than 4.3.1**, do not apply this new assumption to explain passive declare denials.

This is especially helpful for a **consumer that only has `read` on a queue**: passive checks are allowed on modern RabbitMQ, whereas **active re-declaration is still denied**. To avoid requiring `configure` on clients, separate topology creation into an approved infrastructure user/step.

### 7.3. Be Careful with DLX and Alternate Exchanges

A queue using `x-dead-letter-exchange` may require:

- `configure` on the queue;
- `read` on the queue;
- `write` on the **DLX exchange**.

Changing a queue declaration in code to add a DLX without granting the needed permissions causes `ACCESS_REFUSED` (or `PRECONDITION_FAILED` if args differ from the existing queue), even if the listener still has `read`. **Recommendation:** configure DLX via policies/infra-owned topology where appropriate rather than letting each app listener define the entire topology.

## 8. Permission Regexes: Exact Resource Names, Not Naive Wildcards

`rabbitmqctl set_permissions -p <vhost> <user> <configure-regex> <write-regex> <read-regex>` attaches three regular expressions within the chosen vhost.

| Regex | Meaning | Caution |
| --- | --- | --- |
| `.*` | Matches every resource name | Too broad for production service users |
| `^$` | Matches empty string only; **grants no permission on named resources** | Used to express "no permissions" |
| `^orders[.]events$` | Matches only exchange named `orders.events` | Dot escaped via `[.]` |
| `^orders[.]billing$` | Matches only queue `orders.billing` | Does not match `orders.billing.retry` |
| `^orders[.]billing([.]retry)?$` | Main queue and matching retry queue | Add only if the client truly needs it |
| `^orders[.].*$` | **Every resource** starting with `orders.` | Easily broader than intended |
| `^(amq[.]default\|orders[.]events)$` | Default exchange and business exchange | Only when both publish paths are required |
| `^orders.billing$` | Unescaped dot | Matches **any single character**, imprecise |

**Each position in `set_permissions` has a distinct meaning.** The mandatory order is `configure, write, read`; swapping `write` and `read` can block a publisher from publishing while giving a consumer unnecessary rights.

### 8.1. Do Not Equate Resource Regexes with Routing Key Patterns

- Resource regex `^orders[.]events$` matches the **exchange name**, not routing key `orders.created`.
- A `topic exchange binding key` like `orders.*` or `orders.#` uses **AMQP topic routing rules**.
- `set_topic_permissions` uses **regular expressions** on routing keys, not AMQP `*`/`#` wildcards.

Do not put `orders.#` into a topic ACL regex expecting it to mean "all sub-branches" like a binding key. To allow the exact key `orders.created`, use `^orders[.]created$`.

### 8.2. Do Not Grant Cluster-Wide Permissions Arbitrarily

RabbitMQ provides global permission tools for special cases, but the **safe practice for service accounts is per-vhost grants**, never `set_permissions_globally` as a quick fix. A user may be allowed to publish in `orders` while barred from `payments`; that is an important **multi-tenancy and security boundary**.

## 9. Lab: Three Users, One Vhost, and Least Privilege

Verification scenario in an **isolated lab cluster**:

```mermaid
flowchart LR
  ADMIN["orders_topology<br/>deploy exchange/queue/binding"] --> X{{"orders.events<br/>topic exchange"}}
  PUB["orders_pub<br/>write exchange only"] -->|routing key: orders.created| X
  X --> Q[("orders.billing<br/>durable queue")]
  Q --> CON["orders_consumer<br/>read queue only"]
```

**Vhost:** `orders_lab`. **Exchange:** `orders.events`. **Queue:** `orders.billing`. **Binding key:** `orders.created`.

| User | `configure` regex | `write` regex | `read` regex | Role |
| --- | --- | --- | --- | --- |
| `orders_topology` | `^(orders[.]events\|orders[.]billing)$` | `^orders[.]billing$` | `^orders[.]events$` | Declare exchange/queue and binding |
| `orders_pub` | `^$` | `^orders[.]events$` | `^$` | Publish to exchange only |
| `orders_consumer` | `^$` | `^$` | `^orders[.]billing$` | Consume from queue only |

### 9.1. Creating the Vhost/Users in an **Isolated Lab**

```bash
# Run ONLY with admin access on a LAB broker. NEVER run in production.
rabbitmqctl add_vhost orders_lab

# RabbitMQ 4.4 CLI prompts interactively for password when omitted
# from the command line (avoids exposing secrets in process args).
rabbitmqctl add_user orders_topology
rabbitmqctl add_user orders_pub
rabbitmqctl add_user orders_consumer

# Grant exact three permissions in configure/write/read order.
rabbitmqctl set_permissions -p orders_lab orders_topology \
  '^(orders[.]events|orders[.]billing)$' \
  '^orders[.]billing$' \
  '^orders[.]events$'

rabbitmqctl set_permissions -p orders_lab orders_pub \
  '^$' '^orders[.]events$' '^$'

rabbitmqctl set_permissions -p orders_lab orders_consumer \
  '^$' '^$' '^orders[.]billing$'

# Verify permission columns were not swapped:
rabbitmqctl list_permissions -p orders_lab
rabbitmqctl list_user_permissions orders_pub
rabbitmqctl list_user_permissions orders_consumer
```

**Note:** `add_vhost`/`add_user` may report "already exists" on a reused lab. Do not delete existing users/vhosts arbitrarily; only use **names you own** with idempotent test setup. Passwords should be randomly generated and entered securely. Avoid `rabbitmqctl add_user user plaintextpassword` on shared shells where passwords land in shell history/process lists.

### 9.2. Declaring Topology with the **Right Topology User**

With user `orders_topology`, a deployer app/AMQP client can run (Java):

```java
// ch is a Channel from a connection using orders_topology on vhost orders_lab.
ch.exchangeDeclare("orders.events", "topic", true);
ch.queueDeclare("orders.billing", true, false, false, null);
ch.queueBind("orders.billing", "orders.events", "orders.created");
```

**Why does it succeed?**

1. `exchangeDeclare` requires `configure` on `orders.events`.
2. `queueDeclare` requires `configure` on `orders.billing`.
3. `queueBind` requires `write` on `orders.billing` and `read` on `orders.events`.

If `x-dead-letter-exchange` or alternate exchange is added to declarations, additional permissions are checked and the topology differs from this example; expand permissions only after analyzing operations rather than defaulting to `.*`.

### 9.3. Expectations for the Publisher

`orders_pub` is permitted to:

- Connect to vhost `orders_lab`.
- Run `basic.publish("orders.events", "orders.created", ...)` because it has `write` on the exchange.

`orders_pub` is **denied**:

- `exchangeDeclare("orders.events", ...)` due to missing `configure`.
- `queueDeclare("orders.billing", ...)` due to missing `configure`.
- `basicConsume("orders.billing", ...)` due to missing `read`.
- Publishing via the default exchange (`""`) because `amq.default` is not in its write regex.

Note that `mandatory=true` + publisher confirms verify routing/durability per contract; **permission to publish to an exchange** does not prove messages route into a queue. Never confuse `basic.return NO_ROUTE` (routing) with `ACCESS_REFUSED` (authorization).

### 9.4. Expectations for the Consumer

`orders_consumer` is permitted to:

- Connect to `orders_lab`.
- Run `basic.consume` or `basic.get` on queue `orders.billing`.
- On RabbitMQ 4.3.1+, `queueDeclarePassive("orders.billing")` usually succeeds thanks to `read` on that resource.

But it is denied:

- Active `queueDeclare`/`queueDelete` due to missing `configure`.
- `basicPublish` due to missing `write`.
- `queueBind` due to missing `write` on the queue and `read` on the exchange.
- Consuming queue `orders.billing.retry` because the regex matches only `orders.billing`.

**This is the right setup when infrastructure owns topology.** Do not grant `configure` to a consumer just to make it start; adjust how the **client declares the queue** (passive vs active) if the listener container or framework tries to create resources itself.

### 9.5. How to Safely Test a Permission Change

1. Back up/audit the current permission state before changing anything: `list_user_permissions` and `list_permissions`.
2. Expand **only the regex for the denied operation/resource**; leave the other two columns untouched unless needed.
3. Apply in the lab, run publisher/consumer integration tests, and compare against broker logs.
4. Reconnect the service to avoid cached authorization decisions.
5. Re-verify that **disallowed operations are still denied**.
6. Codify the change through IaC/definitions/approved change management to prevent drift on future deploys.

## 10. Topic Permissions: The Fourth Authorization Gate

For topic exchanges, RabbitMQ can also check **routing keys**. This mechanism **does not replace** `write` on the exchange, and AMQP 0-9-1 consumers reading from a queue still need `read` on the queue.

### 10.1. Admin Syntax

```bash
# On lab vhost only. Allow orders_pub to publish key orders.created,
# disallow other keys via exchange orders.events.
rabbitmqctl set_topic_permissions -p orders_lab \
  orders_pub orders.events \
  '^orders[.]created$' '^$'

# Inspect:
rabbitmqctl list_topic_permissions -p orders_lab
rabbitmqctl list_user_topic_permissions orders_pub
```

The argument order for `set_topic_permissions` is `user, exchange, write-key-regex, read-key-regex`. Here, the second regex `^$` disallows consuming topic keys through paths requiring topic-read, not queue `read`. When removing *topic permissions* for a user/exchange, use `clear_topic_permissions` **under approved change control**—removing a topic ACL can make rules **less restrictive**, not merely "delete permissions."

### 10.2. What If Topic Permissions Are Not Configured?

With RabbitMQ's default internal authorization backend, **topic authorization is opt-in**: when an exchange/user has no topic permission rules, topic checks pass by default while **resource-level write/read are still always enforced**. Hence:

- `write=^orders[.]events$` allows the publisher to use exchange `orders.events`.
- To further restrict to key `orders.created`, set `set_topic_permissions` as shown above.
- Do not think `write=^orders[.]created$` checks the routing key; it checks the **exchange name**.
- For MQTT/STOMP, topic authorization participates according to each protocol's semantics; verify with a client using that protocol.

**Binding trap:** On a topic exchange, `queue.bind` can also be checked by topic authorization on the **binding key**, in addition to resource permissions. A topology installer trying to create binding `orders.#` while restricted to key regex `^orders[.]created$` can be denied. Resolving this requires a dedicated topology user and topic ACL matching the contract, not granting business publishers rights to create wildcard bindings.

### 10.3. When Using External Authentication/Authorization Backends

If RabbitMQ uses **LDAP**, **OAuth2**, or an **HTTP auth backend**, permission interpretation and cache lifetimes differ from the internal DB. OAuth2 typically extracts scopes from JWT/access tokens; LDAP uses groups/queries. Internal `rabbitmqctl set_permissions` **is not necessarily the final authority** for an external backend.

Inspect active `rabbitmq.conf`/backend configuration, issuer/scopes or LDAP group mappings, token expiration, clock skew, and caches. **Never log raw JWTs** to "check scopes" in tickets; extract only non-sensitive claims permitted by security policy.

## 11. User Tags and Management UI: HTTP 401/403 Differs from AMQP 403

RabbitMQ separates:

| Layer | Mechanism | Meaning |
| --- | --- | --- |
| AMQP resource access | `configure/write/read` per vhost | Declare queues, publish/consume, bindings |
| Topic authorization | Routing key regex on topic exchange | Restrict allowed routing keys |
| Management plugin/UI | User tags such as `management`, `monitoring`, `policymaker`, `administrator` | Access and actions in **Management UI/API** |

Having the `administrator` Management UI tag is **never** a valid reason to bypass `write` on an exchange or `read` on a queue. Conversely, a service publisher with `write` on the right exchange **can publish normally** yet fail to log in to the Management UI because it **lacks a management tag**—which can be good security design.

### 11.1. Inspecting User Tags

```bash
rabbitmqctl list_users

# Illustrative output:
# orders_pub       []
# orders_consumer  []
# ops_monitor      [monitoring]
# ops_admin        [administrator]
```

Never grant `administrator` just because a publisher hit AMQP `403`. What needs fixing is the **regex matching the operation + vhost** or auth backend, not UI admin rights.

### 11.2. Same Status Code 403, Different Protocol

- AMQP: Broker returns `channel.close reply-code=403 ACCESS_REFUSED`; the channel closes.
- Management HTTP API: `HTTP 403 Forbidden` when an authenticated user lacks permission for an endpoint; check tag, vhost permissions, and resource restrictions.
- HTTP `401 Unauthorized` usually indicates an identity/credential failure for the HTTP endpoint.
- If accessing Management API remotely, a reverse proxy, OAuth gateway, or CORS layer may return `401/403` **before the request reaches RabbitMQ**. Compare response headers/proxy logs with broker logs to see which layer rejected it.

When filing a bug, always specify the **protocol** and **endpoint/operation**. Saying "got 403" without knowing whether it was HTTP or AMQP is insufficient to fix it.

## 12. Java Client: Probing Effective Permissions and Reading Channel Close Reasons

`rabbitmqctl list_user_permissions` shows the **configured ACL**; an integration probe using the **service's actual user/vhost/endpoint** proves whether that ACL takes effect. In the RabbitMQ Java Client, protocol exceptions typically appear as `ShutdownSignalException` or an `IOException` wrapping it, and are not necessarily thrown synchronously during `basicPublish` because publishing is asynchronous.

Java 17+ example (`com.rabbitmq:amqp-client` dependency), assuming the topology in section 9 **has already been created by the topology user**. Lab use only:

**`AccessProbe.java`**

```java
package example.rabbitmq.troubleshooting;

import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;
import com.rabbitmq.client.ShutdownSignalException;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicBoolean;

public final class AccessProbe {
    private static final String EXCHANGE = "orders.events";
    private static final String QUEUE = "orders.billing";

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Usage: AccessProbe publish|consume|declare");
        }

        String user = requiredEnv("RABBITMQ_USER");
        String password = requiredEnv("RABBITMQ_PASSWORD");

        ConnectionFactory f = new ConnectionFactory();
        f.setHost("127.0.0.1");           // RabbitMQ LAB only
        f.setPort(5672);
        f.setVirtualHost("orders_lab");
        f.setUsername(user);
        f.setPassword(password);
        f.setConnectionTimeout(5_000);

        try (Connection conn = f.newConnection("acl-probe-" + args[0]);
             Channel ch = conn.createChannel()) {

            ch.addShutdownListener(signal -> {
                if (!signal.isInitiatedByApplication()) {
                    describeShutdown(signal);
                }
            });

            switch (args[0]) {
                case "publish" -> publish(ch);
                case "consume" -> consumeOneAndRequeue(ch);
                case "declare" -> ch.queueDeclare(
                        QUEUE, true, false, false, null);
                default -> throw new IllegalArgumentException(
                        "Unsupported operation");
            }
            System.out.println("OPERATION_COMPLETED=" + args[0]);
        } catch (Exception e) {
            // Do not print username/password, URIs containing secrets, or payload.
            System.err.println("PROBE_FAILED=" +
                    e.getClass().getSimpleName());
            for (Throwable cause = e; cause != null;
                    cause = cause.getCause()) {
                if (cause instanceof ShutdownSignalException signal) {
                    describeShutdown(signal);
                    break;
                }
            }
            throw e;
        }
    }

    private static String requiredEnv(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(
                    "Missing environment variable: " + name);
        }
        return value;
    }

    private static void publish(Channel ch) throws Exception {
        ch.confirmSelect();
        AtomicBoolean returned = new AtomicBoolean(false);
        ch.addReturnListener((code, reply, exchange, routingKey,
                props, body) -> returned.set(true));

        AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
                .messageId("acl-probe-lab-001")
                .contentType("application/json")
                .deliveryMode(2)
                .build();

        ch.basicPublish(EXCHANGE, "orders.created", true,
                props,
                "{\"eventId\":\"acl-probe-lab-001\"}"
                        .getBytes(StandardCharsets.UTF_8));
        ch.waitForConfirmsOrDie(5_000);
        if (returned.get()) {
            throw new IllegalStateException(
                    "Message returned: check routing/bindings");
        }
    }

    private static void consumeOneAndRequeue(Channel ch)
            throws Exception {
        // basic.get requires READ on the queue, even when the queue is empty.
        GetResponse response = ch.basicGet(QUEUE, false);
        if (response == null) {
            System.out.println("QUEUE_EMPTY_BUT_READ_ALLOWED");
            return;
        }
        // Lab only: do not process message; return it to queue so it is not deleted.
        ch.basicNack(response.getEnvelope().getDeliveryTag(),
                false, true);
        System.out.println("READ_ALLOWED_AND_REQUEUED");
    }

    private static void describeShutdown(ShutdownSignalException signal) {
        Object reason = signal.getReason();
        if (reason instanceof AMQP.Channel.Close close) {
            System.err.println("CHANNEL_CLOSE_CODE="
                    + close.getReplyCode());
            System.err.println("CHANNEL_CLOSE_TEXT="
                    + close.getReplyText());
        } else if (reason instanceof AMQP.Connection.Close close) {
            System.err.println("CONNECTION_CLOSE_CODE="
                    + close.getReplyCode());
            System.err.println("CONNECTION_CLOSE_TEXT="
                    + close.getReplyText());
        } else {
            System.err.println("CLOSE_REASON_TYPE="
                    + (reason == null
                    ? "unknown" : reason.getClass().getSimpleName()));
        }
    }
}
```

**Code limitations:**

- For `publish`, confirm ACK + no `basic.return` proves the routing path at test time, not consumer DB commit.
- `basicPublish` is asynchronous; some channel errors arrive via the shutdown listener/confirm timeout. Once a channel closes, you must **open a new channel** after fixing the cause.
- `consume` **can alter ordering/redelivery markers** because it gets and requeues a message. Run only on a **test queue**, never on a real business queue.
- When an auth failure happens before `newConnection` completes, the exception may not contain `AMQP.Channel.Close`. Broker logs are the primary evidence in that case.
- `describeShutdown` may print `reply text` containing **resource/user names**; write it only to internal logs with proper access controls, never as a Prometheus label.

### 12.1. Expected Results for the Three Lab Accounts

| Credential | `publish` | `consume` | `declare` |
| --- | :---: | :---: | :---: |
| `orders_pub` | PASS | 403 | 403 |
| `orders_consumer` | 403 | PASS | 403 |
| `orders_topology` | 403 under current policy | 403 under current policy | PASS |

**Interpretation:** `orders_topology` has `read` on the exchange for binding, **not `read` on the queue**; it has `write` on the queue for binding, **not `write` on the exchange** to publish. If an app deployer also needs to run a smoke publish, grant only the **specific narrow permission** or use a separate publisher user—do not turn the topology account into a superuser.

### 12.2. Wrong Credentials and Wrong Vhost

Replace `RABBITMQ_PASSWORD` with a dummy value in the lab and run `publish`:

- Connection fails, typically with an authentication failure on the client.
- Broker log shows `invalid credentials` or corresponding backend error.
- No `queue.declare`/`basic.publish` resource-level channel error occurs because the session never opened.

Change `f.setVirtualHost("orders_lab")` to another vhost the user has no access to:

- Password may be valid, yet `connection.open` is rejected.
- Inspect broker log `access to vhost ... refused` and `list_user_permissions`.
- Do not create a new vhost or grant broad production permissions just to make the test PASS.

## 13. Spring Boot/Spring AMQP: ACL Errors When Applications **Self-Declare Topology**

A Spring Boot publisher has `write` on `orders.events`. However, its code also declares:

```java
@Bean
Queue billingQueue() {
    return QueueBuilder.durable("orders.billing").build();
}
```

When `RabbitAdmin` auto-declares the queue upon opening a connection, the app sends `queue.declare`, which requires **`configure`**. Because the publisher lacks that permission, the broker returns `ACCESS_REFUSED`. The team might think "it can't publish," even though the first error actually happened **before publishing**, during automatic topology creation.

### 13.1. Separating Topology Permissions from Runtime

Recommended design:

1. **Deploy/Operator/IaC** creates vhosts, exchanges, queues, bindings, DLXs, and policies using an approved topology account.
2. **Publisher runtime account** has only `write` on the required exchange.
3. **Consumer runtime account** has only `read` on its assigned queue.
4. Runtime applications **do not actively declare resources** if they lack `configure`.
5. Spring listeners reference existing queues; if a queue was deleted, treat it as a topology incident rather than granting admin rights to the app.

### 13.2. Spring Boot 3.5 Application Configuration

Example `application.yml` for a **publisher app**:

```yaml
spring:
  rabbitmq:
    host: rabbitmq.lab.internal
    port: 5672
    virtual-host: orders_lab
    username: ${RABBITMQ_USER}
    password: ${RABBITMQ_PASSWORD}
    # Do not auto-create AmqpAdmin when topology is infra-managed.
    dynamic: false
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

In Spring Boot 3.5, `spring.rabbitmq.dynamic=false` prevents auto-configuration from creating an `AmqpAdmin` bean (default `true`). If the app **manually defines a `RabbitAdmin` bean**, this property will not disable that bean. Check the actual application context and topology declaration mechanism.

Example producer code (with corresponding Spring AMQP imports):

```java
@Component
public class OrderEventPublisher {
    private final RabbitTemplate rabbit;

    public OrderEventPublisher(RabbitTemplate rabbit) {
        this.rabbit = rabbit;
    }

    public void publish(String json) {
        // Publish to exchange; requires WRITE on orders.events.
        rabbit.convertAndSend("orders.events", "orders.created", json);
        // Returning does not mean confirm arrived: production must observe
        // CorrelationData.getFuture() and handle basic.return.
    }
}
```

For the **consumer app**, switch credentials to `orders_consumer` and use the same vhost. With only `read`, prevent `RabbitAdmin` from actively declaring resources. Listener:

```java
@Component
public class BillingListener {
    @RabbitListener(queues = "orders.billing")
    public void process(String json) {
        // Invoke business service with its own idempotency/transaction.
        // Spring container AUTO acks after listener succeeds per
        // configuration; different from RabbitMQ Java Client autoAck=true.
    }
}
```

On RabbitMQ 4.3.1+, **passive queue declaration** requires any one of `configure/write/read`; with `read` on the queue, passive checks can succeed. On older brokers, check the version docs and actual operations. **Do not grant `configure=.*` to fix a startup check before knowing which method was denied.**

### 13.3. Mapping Spring Errors to RabbitMQ Errors

| Spring Log or Root Cause | Likely Underlying Cause | What to Check |
| --- | --- | --- |
| `AmqpAuthenticationException` | AuthN login, user/secret | Authentication logs |
| `PossibleAuthenticationFailureException` | Handshake unclear whether auth or network | Logs + TLS/port/auth backend |
| `ShutdownSignalException: 403 ... queue.declare` | Missing `configure` on queue, if active | `RabbitAdmin` and user regex |
| `ACCESS_REFUSED: basic.consume` | Missing `read` on queue | `list_user_permissions` |
| `404 NOT_FOUND: no queue ...` | Queue missing / wrong vhost | IaC/topology state |
| `406 PRECONDITION_FAILED: inequivalent arg` | Existing queue has different args/type/durability | Existing queue definition |
| `ACCESS_REFUSED: basic.publish` | Missing `write` on exchange / topic ACL | Exchange, routing key, and permissions |

Spring listener containers have their own retry/recovery when connections or queues are unavailable. `possibleAuthenticationFailureFatal` can be configured differently by listener container type/version. **Never retry a fixed ACL error indefinitely**; it creates log storms and connection churn without fixing permissions.

### 13.4. What If One Service Both Publishes and Consumes?

If publisher and consumer share a `ConnectionFactory`/account, grant the **union** of needed permissions (e.g., `write` on `orders.events` and `read` on `orders.billing`), while still keeping `configure=^$` if topology is managed externally. When a domain needs stronger separation of duties, use **two ConnectionFactories or two services** with distinct credentials and verify callbacks/containers bind to the right factory.

## 14. Auth Backends Outside the Internal DB: Do Not Edit the Wrong Permission Source

RabbitMQ can use the **internal user database**, **LDAP**, **OAuth 2.0**, an **HTTP auth backend**, or **TLS X.509 + SASL EXTERNAL**. Authentication and authorization may even be handled by different backends; adding a user to the internal database will not help a client authenticating via token or LDAP.

### 14.1. LDAP

- User/password may be verified against a directory server.
- Vhost/resource authorization may rely on **LDAP groups/queries** rather than the internal regexes shown by `rabbitmqctl`.
- Check bind DN/configuration, group mapping, TLS to LDAP, cache duration, and directory health.
- When the LDAP backend is temporarily unavailable, symptoms can look like auth failures/timeouts rather than "missing user" in the internal DB.

### 14.2. OAuth 2.0/JWT

- Check token expiration (`exp`), matching `iss`/`aud`, Resource Server ID, scopes, and clock skew.
- Scopes encode `configure/read/write` on vhosts/resources, optionally including routing key patterns for topic authorization.
- If a new token is issued while the service keeps using an old connection/token, old permissions may persist until reconnect/refresh.
- Never print raw bearer tokens into logs or paste them into tickets; extract only minimal allowed claims.

### 14.3. X.509 Certificate and `EXTERNAL`

- RabbitMQ requires an appropriate TLS listener and the `rabbitmq_auth_mechanism_ssl` plugin enabled when using X.509 identity via SASL `EXTERNAL`.
- The client must send the right **SASL mechanism**. Having a valid certificate while still sending PLAIN with a wrong username/password is a different flow.
- Verify CA trust, certificate subject mapping, expiry, hostname verification, and vhost permissions of the mapped identity.
- **Never disable TLS verification** to troubleshoot `ACCESS_REFUSED`; if the client fails the TLS handshake, troubleshoot trust/certs separately.

### 14.4. Standardizing the Investigation Flow

Before editing any ACL, ask: **Which authn backend actually authenticates this connection? Which authz backend decides resource permissions?** You could have internal authn + LDAP authz or another combination. Inspect active `rabbitmq.conf` and enabled plugins through authorized admin channels; never edit config files or enable plugins solely to probe in production.

## 15. Permissions Fixed, Yet Existing Connections Still Get `403`

RabbitMQ can **cache authorization decisions on connections/channels**. Therefore, after updating regexes or token scopes, an already open connection might not reflect the new permissions immediately; conversely, revoking permissions might not immediately block every operation on an existing connection. Exact behavior varies by backend and version.

Verification procedure:

1. Verify `list_user_permissions` shows the right vhost/regex and check the actual auth backend.
2. Stop/close the connection/channel **of the authorized service/instance** or perform a controlled rolling restart of the app.
3. Open a new connection/channel after secrets/permissions have updated; avoid hammering retries before permission propagation finishes.
4. Re-test the previously denied operation with the service credentials.
5. Run a **negative test** to verify permissions were not broadened unintendedly.
6. Watch broker logs/churn and ensure production data is not unexpectedly consumed or published during testing.

**Do not reset the RabbitMQ cluster** or delete queues to "refresh ACLs." For emergency revocation, RabbitMQ recommends **deleting the user** (which closes associated connections) or rotating credentials and closing matching connections under change management. With external backends, revocation depends on the issuer/LDAP/cache and must be tested empirically. <https://www.rabbitmq.com/docs/access-control>

## 16. Typical Incident Matrix and Targeted Investigation

| Case | Context | Key Symptom | What to Check First | Right Fix |
| --- | --- | --- | --- | --- |
| A | Laptop connects with `guest/guest`; Pod is denied | `guest can only connect via localhost` | Username, source IP, broker log | Create a new service user; do not remove loopback restriction |
| B | Newly created user cannot open vhost `orders` | `access to vhost 'orders' refused` | `list_user_permissions` | Grant entry on the right vhost |
| C | Publisher can publish, yet startup fails with 403 | `queue.declare ACCESS_REFUSED` | Spring `RabbitAdmin` or topology bean | Move declarations to deployment user |
| D | Consumer connects, yet receives no messages | `basic.consume ACCESS_REFUSED` | `read` regex on queue | Grant `read` on exact queue or fix queue name |
| E | Publisher via default exchange is denied | `basic.publish amq.default` | Does `write` regex match `amq.default`? | Publish via business exchange or grant default exchange explicitly |
| F | Topic exchange publishes some keys OK, others 403 | Topic authorization | `list_user_topic_permissions` | Adjust routing key ACL under control |
| G | Auto-binding at deploy fails | `queue.bind access_refused` | `write` dest queue + `read` source exchange | Grant both permissions to topology user |
| H | Vhost `/` works, vhost `team/orders` fails | Wrong URL path | `%2F` in AMQP URI | Encode path; do not widen ACL blindly |
| I | Passive declare behaves differently after upgrade | 403 on passive `queue.declare` | RabbitMQ version and method flags | Check 4.3.1+ semantics, active vs passive |
| J | OAuth token valid, yet scope is wrong | Access refused by backend | Token scopes/issuer/audience | Fix policy/issuer/scope, refresh token |
| K | User can log into UI, yet app fails AMQP | Management tag ≠ AMQP ACL | `list_permissions -p vhost` | Fix resource permissions; do not add UI admin |
| L | Auth user valid, yet host/port differs by deploy | Wrong broker/vhost/secret | Effective env, DNS, LB endpoint | Fix client config |
| M | Some instances succeed, others fail | Different secret versions, caching | Per-instance effective user/host/age | Synchronize rollout/rotation, reconnect |
| N | Consumer reads main queue, yet retry queue fails | Regex matches original queue only | Queue name in `read` and listener config | Add the exact needed auxiliary queue |
| O | Management HTTP API returns 403 while AMQP is fine | HTTP tag/endpoint gate | Response source, UI tag, proxy | Fix HTTP access separately |
| P | `ACCESS_REFUSED` followed by repeated "channel already closed" | Retrying on a closed channel | The first channel error | Stop useless retries, fix ACL, open a new channel |

### 16.1. Questions That Cut Investigation Time

1. **Which operation was denied?** `queue.declare`, `exchange.declare`, `basic.publish`, `basic.consume`, or `queue.bind`?
2. **Which resource?** Does the exact queue/exchange name in the broker log match the app config?
3. **Which vhost?** Are `/`, `orders`, `team/orders` spelled and URL-encoded properly?
4. **Which user is actually logging in?** Do secrets/users match across every Pod?
5. **Which auth backend?** Internal DB, LDAP, OAuth2, or EXTERNAL?
6. **Which permission?** Do the `configure/write/read` regexes or topic routing key regex match?
7. **After the fix, did the client reconnect?** Are ACL caches/connection pools holding old sessions?
8. **Is the privilege architecturally justified?** Or is the app trying to self-declare infra-owned resources?

## 17. Runbook: Handling `ACCESS_REFUSED` Safely in Production

### 17.1. Phase 1 — Triage (Without Changing Config)

1. Confirm impact: how many services/Pods, publish failure rate, consumer outage, message backlog, and DLQ.
2. Record UTC time, broker node, AMQP/HTTP protocol, vhost, user, operation, error code, and reply text.
3. Inspect broker logs on the node receiving connections; compare `state: starting`, `opening`, and `channel error`.
4. Check client effective config **with secrets redacted**: host/addresses, vhost, username, SASL/TLS settings.
5. Run `list_vhosts`, `list_users`, `list_user_permissions`, `list_permissions`, and topic permission commands as appropriate.
6. Identify whether the fault is **AuthN, vhost AuthZ, resource AuthZ, topic AuthZ, HTTP UI, or outside ACLs**.

**Stop condition:** Until you know the failing user/vhost/resource, do not alter production ACLs. Granting `.* .* .*` before identifying the denied operation can turn a config mistake into a security vulnerability.

### 17.2. Phase 2 — Choose the Narrowest Remediation

| Root Cause | Remediation | What **Not** to Do |
| --- | --- | --- |
| Wrong password/secret | Fix true secret source, rotate per runbook, reconnect | Log passwords to debug |
| Remote `guest` | Create dedicated service user | Set `loopback_users = none` to open `guest` remotely |
| Wrong vhost/URI | Fix vhost config/path encoding | Create extra vhosts randomly |
| Missing vhost permission | Grant entry on the **exact** vhost with minimal regex | `set_permissions_globally .* .* .*` |
| Missing exchange `write` | Allow **the target exchange** | Grant write on all exchanges |
| Missing queue `read` | Allow **the consumed queue** | Grant read on all queues |
| App self-declaring | Move topology to infra account or scope configure to exact objects | Assign `administrator` role to runtime user |
| Topic key blocked | Fix topic regex/scope per routing contract | Remove all topic rules unconditionally |
| External authz wrong | Fix LDAP group/issuer scope/HTTP policy | Add internal ACL assuming it takes effect |
| New permission not reflected | Reconnect affected sessions after checking policy | Restart the entire cluster |

### 17.3. Phase 3 — Positive **and Negative** Testing

**Positive test:** The right user executes the exact business operation, publisher gets ACK + no return, consumer receives events, and no 403 appears in broker logs.

**Negative test:** The user still **cannot** create queues, delete exchanges, consume other queues, publish to other exchanges, or use routing keys outside the allowlist.

**Why both?** With only a positive test, `set_permissions -p orders user '.*' '.*' '.*'` also turns every check green while opening dangerous access. Negative testing confirms the fix **preserves least privilege**.

### 17.4. Phase 4 — Post-Remediation Monitoring

- Authentication/authorization failures drop back to baseline over a 5–15 minute window.
- Connection/channel churn and startup retries return to normal.
- Publisher confirms, mandatory returns, queue ingress/consumer ACKs, and retry/DLQ behave normally.
- No unexpected backlog growth or resource alarms.
- IAM/permission changes are saved in IaC with owner and audit trail.
- If consumers were disrupted, check **oldest message age** and backlog drain; restoring ACLs does not mean business catch-up is finished.

When a publisher fails due to auth/ACL, **never discard committed logical events**. With a transactional outbox, they must be replayed once permissions recover. If a producer lacked a publisher confirm before channel failure, classify it as **UNKNOWN** and retry idempotently rather than assuming it was never sent.

## 18. How Permission Errors Affect Publisher Confirms, Retries, and Consumers

### 18.1. Publish Authorization Failure

When an app runs `basic.publish` to an unauthorized exchange:

- The broker may close the **channel** with `ACCESS_REFUSED`.
- The client may not get an exception synchronously on `basicPublish` because sending can be asynchronous.
- Pending confirms on that channel may become **unknown**; handle per client semantics and audit.
- Do not retry infinitely with the same bad permissions; halt publishing/trip a circuit breaker, alert the ACL owner, and keep events in the outbox.

**Note:** `basic.return NO_ROUTE` means the publish had permission on the exchange but **no valid route matched** (barring alternate exchanges). That is a **topology/routing error**, not AuthZ.

### 18.2. Consumer Authorization Failure

If `basic.consume` is denied, the listener receives no new messages and queue backlog can grow. That differs from a consumer receiving a message whose handler throws an exception and NACKs/requeues or dead-letters it.

Therefore, inspect:

- Is `messages_ready` growing? Are there active consumers?
- Which queue is the consumer container reporting `403 ACCESS_REFUSED` for?
- Are there leftover prefetch/unacked items on an old connection?
- After fixing permissions, does the listener create a **new consumer registration**?
- Are retry/DLQ counts rising due to business errors **after** the consumer connected?

Never increase prefetch or concurrency to "fix" `403`: if a consumer lacks read permission, throughput remains zero regardless of thread count.

### 18.3. Topology Declaration Failure and Deploy Loops

When multiple Spring Boot replicas start up at once and each tries to declare the same queue with a user lacking `configure`:

```text
Replica-1: connection OK -> queue.declare -> 403 -> channel closed
Replica-2: connection OK -> queue.declare -> 403 -> channel closed
Replica-3: connection OK -> queue.declare -> 403 -> channel closed
... retries ...
```

Solution: provision topology beforehand via an infra user, start runtime apps only after topology readiness is met, and bound retry/log noise. If a queue **does not exist**, fix deployment order/IaC—do not turn the runtime account into a topology admin.

### 18.4. DLX, Delay Queues, and Retry Topology

A service may be able to read its main queue yet fail to read a retry/DLQ due to an overly narrow ACL regex. However, consumers do not always need read access to the DLQ: a **dedicated recovery worker** should own the DLQ and its permissions. RabbitMQ's **internal broker dead-lettering** does not necessarily require every consumer to have DLQ consume rights. Assign permissions based on **who actually executes each AMQP operation**.

### 18.5. Preserving Message Safety While Fixing ACLs

- Do not purge queues just to clear "stuck" messages; that loses data.
- Do not enable auto-ack or disable publisher confirms to make errors disappear.
- Do not create a duplicate queue in another vhost and blindly shift traffic.
- After fixing at-least-once workloads, check for redeliveries and ensure idempotent consumers.
- Keep event ID audits to reconcile any publishes with inconclusive outcomes.

## 19. Passwords, Secrets, Rotation, and Bootstrap Credentials

### 19.1. `guest` and Local Loopback Rights

By default, RabbitMQ creates user `guest`/password `guest` in a fresh database, allowed only from the **broker node's localhost**. Another Pod or remote laptop using `guest` is rejected with `guest can only connect via localhost`.

**Right fix:** create an application user with a random password, assign exact vhost/regexes, and restrict network/TLS. **Never** set `loopback_users = none` to allow remote `guest` access, as that exposes a default user with a well-known password.

### 19.2. Passwords with Special Characters

Characters like `!`, `&`, `$`, `%`, `@`, `:` can be misinterpreted by shells/YAML/URI/parsers:

- Bash history expansion can interpret `!` depending on shell mode.
- Passwords in URIs must percent-encode `@`, `:`, `/`, `%`; do not double-encode.
- Kubernetes Secrets do not prevent an app from reading the **wrong key** or running before the secret rolls out to the container.
- When migrating from Java `setUsername/setPassword` to `setUri`, check vhost and encoding.
- Avoid printing full `SPRING_RABBITMQ_PASSWORD`/env vars into logs or pasting them into issues.

### 19.3. Bootstrap Credentials Do Not Automatically Update on Restart

In Docker/Helm deployments, `RABBITMQ_DEFAULT_USER`/`RABBITMQ_DEFAULT_PASS` are normally used **when a node initializes a new database**. With an existing metadata volume/PVC, changing bootstrap env vars and restarting **does not change passwords of already-created users**. Manage users against RabbitMQ/the real secret backend and synchronize client credentials via a rotation procedure.

### 19.4. Safe Rotation

1. Identify the credential source of truth and all client applications using it.
2. Prepare a new user or password change using a zero/minimal-downtime strategy.
3. Grant minimal permissions and test login/vhost/resource/negative cases.
4. Roll out the secret to clients and verify reconnection.
5. Revoke the old user/secret and close old sessions as needed per policy.
6. Confirm no connections remain on old credentials; keep audit logs without logging password values.

Never change a production password just to reproduce an error already proven by broker logs.

## 20. Advanced Diagnostic Commands and Their Limits

For systematic investigation, separate commands that **inspect state** from those that **test identity** and those that **mutate ACLs**. Never confuse CLI access via Erlang cookie with AMQP authentication of an application user.

### 20.1. Safe Observation Commands

```bash
# Inspect RabbitMQ node and listeners:
rabbitmq-diagnostics status
rabbitmq-diagnostics listeners

# Inspect user/vhost/resource ACLs:
rabbitmqctl list_users
rabbitmqctl list_vhosts
rabbitmqctl list_user_permissions orders_pub
rabbitmqctl list_permissions -p orders_lab
rabbitmqctl list_topic_permissions -p orders_lab

# Which users/vhosts currently have active connections?
rabbitmqctl list_connections name user vhost state channels
```

`list_connections` is helpful when a post-rollout service connects as a **different user** than expected. However, a user with valid permissions having **no active connection** may simply mean the service has not connected yet, hit a network/TLS/authn error, or reconnected to another cluster—do not conclude "wrong permissions" solely from an absent connection.

### 20.2. How Does `authenticate_user` Test Passwords?

`rabbitmqctl authenticate_user` takes a username and password to test authentication against the configured backend:

```text
rabbitmqctl authenticate_user <username> <password>
```

This is **descriptive syntax**, not a command to paste verbatim in production. Passing a password on the command line can expose it in **shell history, process arguments, and terminal transcripts**; use only under approved security procedures in a lab, and never share output containing secrets. For a production application, **testing via a secure client and inspecting broker auth logs** is preferable to putting passwords into tickets/shared shells.

**Limitation:** `authenticate_user` verifies **AuthN**, not whether the user can access `orders_lab` or run `basic.consume` on a queue. A successful authentication check must be followed by `list_user_permissions` and an integration test on the target vhost/resource.

### 20.3. Do Not Confuse the Erlang Cookie with AMQP Credentials

`rabbitmqctl` uses Erlang distribution/cookie to contact the control node. If the CLI reports `nodedown`, `unable to perform operation on node`, or a cookie mismatch, that is a **CLI→broker node auth/connectivity error**, not an application user's AMQP `ACCESS_REFUSED`.

Check via approved internal channels:

```bash
rabbitmq-diagnostics erlang_cookie_sources
rabbitmq-diagnostics resolve_hostname rmq1
```

Never print cookie values. A working cluster CLI **does not** prove Java/Spring AMQP usernames/passwords are valid; they are completely separate credentials.

### 20.4. Mutating Commands Must Go Through Change Management

| Command | Impact | When Used |
| --- | --- | --- |
| `add_vhost` | Creates a new namespace | Approved IaC/deployment |
| `add_user` | Creates an identity | Service onboarding |
| `set_permissions` | Writes **three regexes** for user/vhost | Fixing exact required permissions |
| `clear_permissions` | Revokes vhost entry/access | Planned revocation |
| `set_topic_permissions` | Changes routing-key ACL | Topic policy change |
| `clear_topic_permissions` | Removes topic ACL, potentially loosening access | Only after policy analysis |
| `change_password` | Changes credential | Coordinated client rotation |
| `delete_user` | Deletes user and closes matching connections | Incident/security revocation |

**Never treat any command in this table as "read-only debugging."** Changes can impact multiple services sharing a user; ensure inventory, ACL state backup, owner approval, and post-change verification.

## 21. Observing ACL Failures Across Broker, Application, and Operations

A dashboard showing only `connection count` will not explain `ACCESS_REFUSED`. Combine logs/metrics across three layers:

| Layer | What to Observe | Avoid |
| --- | --- | --- |
| Broker logs | Authentication failures, vhost refused, channel ACL errors, node/time | Logging raw tokens/passwords |
| Broker metrics | Connection/churn, channel closures, queue ready/unacked, publish/consume rates | Assuming every channel close is an ACL error |
| Java/Spring app | Exception class, AMQP reply code, method, vhost, logical service | Printing full URIs with credentials |
| Deployment | Secret version/rollout time, auth backend change, topology diff | Printing Kubernetes Secret values |
| Business | Outbox pending age, consumer backlog, DLQ, business commits/s | Equating an open broker port with business health |

### 21.1. Suggested Application-Instrumented Metric Names

```text
app.rabbitmq.connection.failures{stage="authentication"}
app.rabbitmq.connection.failures{stage="vhost_open"}
app.rabbitmq.channel.closures{reason="access_refused"}
app.rabbitmq.channel.closures{reason="not_found"}
app.rabbitmq.channel.closures{reason="precondition_failed"}
app.rabbitmq.publisher.outcomes{outcome="unknown"}
app.rabbitmq.listener.start.failures{reason="resource_acl"}
```

These are **suggested logical names**, not built-in RabbitMQ/Micrometer meters. Keep labels low-cardinality (`service`, `environment`, `stage`, `reason`). Never use **full reply-text**, passwords, tokens, user-specific IPs, `eventId`, or dynamic queue names as unbounded metric labels.

### 21.2. Time-Based Correlation

```text
14:02  Deployment changes RabbitMQ username in Secret
14:03  New Pod opens connection, authn succeeds
14:03  AmqpAdmin calls queue.declare => channel 403
14:04  12 Pods retry consumer startup, connection churn spikes
14:05  orders.billing queue ready grows
14:11  Disable auto-declare, keep topology from IaC
14:12  Listener reconnects, consume succeeds
14:20  Backlog returns to baseline
```

This is a **hypothetical** scenario. Business flow RTO does not stop the moment "the ACL was updated" if consumers have not yet drained the backlog within SLO. `403` error counts may drop while business processing stays stalled if clients fail to reconnect.

### 21.3. Appropriate Alerts

- Sudden spike in authentication/vhost failures for a service after rollout.
- Rising channel closures from `403` alongside dropping active listener consumers.
- Dropping publisher confirmed throughput while outbox pending grows.
- Dropping consumer acknowledgements while `messages_ready`/oldest message age rises.
- Permissions broadened outside baseline/IaC policy, especially runtime accounts gaining broad `configure` or remote default users.

ACL alerts should page on-call only when service/SLO impact is material; a single negative access test properly denied by policy **is not** a production incident.

## 22. Lab Exercises to Verify `ACCESS_REFUSED`

**Mandatory conditions:** Dedicated lab broker or vhost, dedicated service accounts, test data without PII, admin authority over that environment, and zero impact on real queues. Record **user, vhost, operation, expected result, actual log, before/after permission state** for every exercise. Use the `orders_lab` topology from section 9.

### Lab A — Wrong Password (AuthN)

1. Create `orders_pub` on the lab RabbitMQ with a random secret.
2. Run Java `AccessProbe publish` with the right password: connection to `orders_lab` should succeed.
3. Run with a wrong password: expect `AuthenticationFailureException`/connection failure, broker log `invalid credentials`.
4. Verify there is no `queue.declare` or `basic.publish` channel error because the connection never finished opening.
5. Restore the right secret and reconnect.

**Pass:** Learner does not edit `configure/write/read` to fix a password error.

### Lab B — Right Password, Missing Vhost Permission

1. Create a user **`new_reader`** in the lab **without assigning any permissions** in `orders_lab`.
2. Check `list_users` shows the user while `list_user_permissions new_reader` has no entry for the vhost.
3. Connect using the Java Client with valid username/password and `setVirtualHost("orders_lab")`.
4. Observe broker log `access to vhost 'orders_lab' refused`.
5. Grant `read` specifically on `orders.billing` with `^$` for the other two regexes; reconnect.

**Pass:** Distinguishes **user exists** from **user authorized for vhost**.

### Lab C — Producer Permitted Only to Publish to Exchange

1. `orders_pub` has `configure=^$`, `write=^orders[.]events$`, `read=^$`.
2. Run `AccessProbe publish`: expect **PASS** (exchange exists and binding is valid).
3. Run `AccessProbe declare`: expect **403 `queue.declare`**.
4. Run `AccessProbe consume`: expect **403 `basic.get`**.
5. Confirm the permission list was not broadened after testing.

**Pass:** Positive publish and negative configure/read all behave as expected.

### Lab D — Read-Only Consumer and Passive Declaration

1. With `orders_consumer`, run `AccessProbe consume`: reading is allowed.
2. Try `queueDeclarePassive("orders.billing")` in Java Client on RabbitMQ 4.3.1+: expected to pass if the queue exists.
3. Try active `queueDeclare("orders.billing", ...)`: expect `ACCESS_REFUSED` due to missing configure.
4. On RabbitMQ prior to 4.3.1, note the version and check actual semantics rather than assuming the code is broken.

**Pass:** Distinguishes active vs passive declare and version dependency.

### Lab E — Default Exchange `amq.default`

1. Use `orders_pub` with `write` only on `orders.events`.
2. Send `basicPublish("", "orders.billing", ...)`: expect missing write on `amq.default` and channel 403 error.
3. Send `basicPublish("orders.events", "orders.created", ...)`: expect PASS.
4. Only if business requirements demand the default exchange, evaluate `^(amq[.]default|orders[.]events)$`; confirm negative publish to other exchanges still fails.

**Pass:** Explains why a routing key matching a queue name does not determine publish permissions.

### Lab F — Binding Requires **Two** Resource Permissions

1. Use the topology user with `configure` on exchange/queue, but temporarily **omit `read`** on the source exchange.
2. Run `queueBind("orders.billing","orders.events","orders.created")` in the lab: expect access refused.
3. Grant `read` on the source exchange while keeping `write` on the destination queue, and retry: expect success.
4. Restore permissions after the lab per saved policy without affecting other service accounts.

**Pass:** Does not assume `queue.bind` only needs `configure`.

### Lab G — Topic Routing-Key ACL

1. Use `set_topic_permissions` for `orders_pub` and exchange `orders.events` allowing only key `orders.created`.
2. Publish with the allowed key: PASS.
3. Publish `orders.cancelled`: expect topic authorization denial even though resource `write` on the exchange matches.
4. Inspect broker logs, `list_user_topic_permissions`, and confirm consumer queue ACLs remained untouched.

**Pass:** Verifies that `write on exchange` and `topic key` are two separate checks.

### Lab H — Spring Boot Auto Declaration

1. Use `spring-boot-starter-amqp` connecting as `orders_pub` (publish permission, no configure).
2. Add a `@Bean Queue` with `RabbitAdmin` active; observe `queue.declare 403` during startup/connection initialization.
3. Move topology to an infra step, set `spring.rabbitmq.dynamic=false`, and remove any manually defined `RabbitAdmin` bean.
4. Re-run the publisher targeting the exchange/routing key: verify publish success via confirms/returns.
5. Never grant `configure` to the runtime account.

**Pass:** Fixes **topology ownership architecture** instead of needlessly widening ACLs.

### Lab I — UI Administration Differs from AMQP

1. Keep `orders_pub` without management tags, with `write` on the right exchange.
2. The Java publisher runs fine, yet the user cannot access the UI without a suitable tag.
3. Create a separate monitor account with tag `monitoring` and proper permissions; verify UI access.
4. Never grant `administrator` to business publishers.

**Pass:** Does not equate HTTP `403` with AMQP channel `403`.

### Lab J — Caching and Reconnect

1. Open a connection for a lab user with `read` regex on a queue.
2. In the lab, tighten the regex in a controlled way and note the timestamp.
3. Compare operations on the **already open** connection/channel vs a **new connection**; record any caching differences.
4. Restore policy, reconnect, and run negative tests.

**Pass:** Understands why permission changes may not immediately affect active sessions and how to revoke safely without restarting the whole broker.

### 22.1. Sample Results Recording Table

| Case | User/Vhost | Operation | Expected | Actual | Evidence |
| --- | --- | --- | --- | --- | --- |
| A | `orders_pub` / `orders_lab` | authenticate wrong password | connection fail | (fill in) | broker login log |
| B | `new_reader` / `orders_lab` | `connection.open` | vhost refused | (fill in) | `list_user_permissions` |
| C | `orders_pub` / `orders_lab` | `queue.declare` | channel 403 | (fill in) | broker channel error |
| D | `orders_consumer` / `orders_lab` | `basic.get` | pass | (fill in) | Java probe |
| E | `orders_pub` / `orders_lab` | `basic.publish` default | channel 403 | (fill in) | AMQP method + regex |
| F | `orders_topology` / `orders_lab` | `queue.bind` | fail → pass after narrow fix | (fill in) | ACL diff |
| G | `orders_pub` / `orders_lab` | topic publish wrong key | denied | (fill in) | topic perms |
| H | `orders_pub` / `orders_lab` | Spring `RabbitAdmin` declare | fail → pass after topology split | (fill in) | app/broker logs |

**"Expected" values are not executed test results.** Complete the lab by checking actual logs/client/permissions; if your environment differs by version or backend, document **the explained difference** rather than fudging expected values.

## 23. Sustainable ACL Design and Preventing Recurrence

An `ACCESS_REFUSED` fix is truly finished only when user/permission creation, secret rollouts, and topology are **codified as a repeatable process**. Manual edits on a single cluster can revert the next time Helm/IaC imports old definitions.

### 23.1. Role-Based Account Guidelines

| User Type | Permissions to Grant | Permissions to Avoid |
| --- | --- | --- |
| Publisher | `write` on exact exchanges, topic keys if needed | Vhost-wide `configure`, `read` on all queues |
| Consumer | `read` on exact queues | `write` on all exchanges, broad `configure` |
| Topology deployer | Exact `configure` on resources, `write/read` needed for binds, DLX/AE | Using as runtime credentials for business apps |
| DLQ/retry worker | `read` on target DLQ, `write` on replay exchange | `read` on unrelated queues or delete/purge |
| Monitoring user | Minimal tag/rights for Management API/monitoring | Business services using `administrator` |
| Emergency admin | Break-glass policy, MFA/vault/audit | Routine use in application config |

**Every user/vhost ACL is part of the architectural contract.** Renaming an exchange/queue or adding retry/DLX requires corresponding updates to **ACLs and integration tests**. Flag any `.*` regex appearing for a runtime account during PR review.

### 23.2. Infrastructure as Code and Permission Drift

A controlled GitOps/definitions workflow should:

1. Maintain a resource inventory: `exchange`, `queue`, `binding`, vhost, queue type, and routing key.
2. Define service identities and their matching **ACL allowlists**.
3. Provision topology before rolling out applications.
4. Inject secrets via Secret Manager/External Secrets; never store raw passwords in Git.
5. Verify users are bound to the right vhost before enabling publisher/listener traffic.
6. Run **positive/negative ACL integration tests** in staging.
7. Monitor for config drift from Management UI or manual CLI edits.
8. When rotating credentials, update clients and handle existing connections proactively.

If startup must create temporary reply queues (e.g., RPC using `amq.gen-...`), do not blindly grant `configure=.*`. Check the actual resource names generated by the framework and consider restricted regexes like `^amq[.]gen.*` on the right vhost with matching operation rights. Server-named queues have a different lifecycle from durable business queues; verify API behavior carefully.

### 23.3. Multiple Vhosts vs a Single Vhost?

A vhost is RabbitMQ's **namespace security boundary**:

- Same-named resources across two vhosts are not the same queue.
- Users can be granted **different permissions per vhost**.
- An AMQP `queue.bind` cannot cross two vhosts directly because both exchange and queue belong to one vhost.
- Federation/Shovel across vhosts or clusters requires separate credentials/permissions per endpoint.
- When cloning vhost `orders` to `orders-dr`, configure the **right permissions and secrets** for the DR endpoint; never assume grants copy over automatically.

Separating vhosts by environment/tenant limits blast radius, though vhosts do not isolate CPU, disk, or node-level resource alarms. Security and capacity must still be monitored at the broker/cluster level.

### 23.4. Do Not Administer Using User `guest`

In a local lab `guest` is convenient for learning RabbitMQ, but in production you should:

- Delete or lock the default user per approved policy.
- Create dedicated **service identities** with random passwords or a rotatable credential backend.
- Prevent applications from sharing credentials with human admins or CI topology deployers.
- Restrict AMQP/Management listeners to authorized networks and enable TLS/mTLS per policy.
- Monitor authentication failures and anomalous permission changes.

## 24. Checklist for Closing an `ACCESS_REFUSED` Investigation

| Check | Considered Met When |
| --- | --- |
| Protocol | Known whether error came from AMQP 0-9-1, Management HTTP, TLS, or another source |
| Broker node | Identified the actual node/cluster/endpoint that received the connection |
| Error type | Captured first error code/exception and reply text, not just downstream "already closed" |
| Identity | Actual user identified without exposing credentials |
| Backend | Active authn/authz backend and policy source of truth identified |
| Vhost | Vhost exists, URI properly encoded, user has a permission entry |
| Resource | Related exchange/queue/binding/routing key identified |
| Permission | `configure/write/read` match the exact operation/resource |
| Topic policy | For topic exchanges, key regex and protocol semantics verified |
| Spring declarations | Runtime app does not self-declare topology beyond its permissions |
| Passive/version | RabbitMQ 4.3.1+ changes accounted for where relevant |
| Management | HTTP tags/API permissions kept separate from AMQP ACLs |
| Cache/reconnect | New connection actually uses the updated credentials/ACLs |
| Security | Remote `guest` disabled; no `.* .* .*` granted to runtime accounts |
| Validation | Both positive and negative tests pass |
| Reliability | Publisher confirms/returns, consumer ACK, outbox/DLQ operate normally |
| Recovery | Backlog/oldest message age and business commits recovered |
| Audit | Permission change has owner, timestamp, evidence, and rollback plan |
| Prevent recurrence | IaC/definitions, secret rotation/runbooks, and integration tests updated |

**A good issue summary format in a ticket:**

```text
Incident: RabbitMQ AMQP ACCESS_REFUSED
Service: orders-billing-consumer
Time UTC: 2026-11-28T07:00:00Z
RabbitMQ node/version: rabbit@rmq1 / 4.4.x
Vhost: orders_lab
Authenticated user: orders_consumer
AMQP method: basic.consume
Resource: queue orders.billing
Broker reply: channel.close 403 ACCESS_REFUSED
Observed ACL before: read ^other[.]queue$
Required least privilege: read ^orders[.]billing$
Change: reviewed ACL only, no other verbs changed
Verification: new connection, consume passes;
              publish/declare remain denied
Business impact: queue backlog recovered in 8 minutes
Evidence: internal log + CLI + metrics links
Secret values: NEVER ATTACHED
```

This is a **report template**, not a real observed incident. Avoid putting personal hostnames, passwords, JWTs, or message bodies in broadly accessible tickets.

## 25. Self-Check Questions

1. At which step of the AMQP handshake do authentication and authorization differ?
2. Is a successfully authenticated user guaranteed access to every vhost?
3. How does `ACCESS_REFUSED` on `connection.close` differ from `ACCESS_REFUSED` on `channel.close`?
4. Why can older clients see EOF/possible auth failure instead of reply code `403` on bad login?
5. Which broker log indicates a wrong password? Which indicates a vhost access failure?
6. When logs report `operation basic.consume ... access to queue X refused`, which permission column must you inspect?
7. For active `queue.declare`, which permission is mandatory?
8. For `basic.publish` to exchange `orders.events`, which resource is permission-checked?
9. Which exchange name does `basicPublish("", "orders.billing", ...)` check `write` permission against?
10. Why does `queue.bind` require both `write` on the destination queue and `read` on the source exchange?
11. Does `queue.purge` check `configure` or `read` in the RabbitMQ 4.4 permission matrix?
12. Declaring a queue with `x-dead-letter-exchange` requires checking which additional permission?
13. How do passive declarations differ from active declarations regarding permissions starting in RabbitMQ 4.3.1?
14. Does `^orders.billing$` differ from `^orders[.]billing$`? Why?
15. What is `^$` commonly used for in RabbitMQ ACLs?
16. What is the order of the three regexes in `set_permissions`?
17. How must vhost `/` be represented in an AMQP URI?
18. Why is `amqp://broker/team/orders` not the right representation for vhost `team/orders`?
19. Which question does `rabbitmqctl list_user_permissions` answer?
20. Does `rabbitmqctl authenticate_user` check resource permissions on a queue?
21. How does the RabbitMQ CLI Erlang cookie differ from an application user's password?
22. Why is `guest` blocked on remote connections? What is the safe fix?
23. Is a user with the Management tag `administrator` automatically allowed to publish to any exchange?
24. Why might a Java publisher succeed via a named exchange yet fail via the default exchange?
25. What does a topic permission regex check, and how does it differ from routing pattern `orders.#`?
26. How can `RabbitAdmin` trigger `403 queue.declare` during application startup?
27. What does Spring Boot 3.5 `spring.rabbitmq.dynamic=false` do, and when is it insufficient?
28. Can a Spring consumer with only `read` on a queue use `@RabbitListener`, and under what topology conditions?
29. After a broker closes a channel with 403, should the app keep sending on that same channel?
30. Why might ACL edits not take effect immediately on existing connections?
31. If RabbitMQ uses an LDAP/OAuth2 authz backend, will internal `rabbitmqctl set_permissions` update effective rights?
32. Why can an expired JWT or wrong audience look like a bad password error?
33. When using mTLS X.509 with `EXTERNAL`, how are PLAIN username/password handled?
34. If a consumer is denied `basic.consume`, will increasing prefetch help?
35. Why must `set_permissions .* .* .*` never be used as a quick fix for `ACCESS_REFUSED`?
36. Which negative tests should be run for a publisher granted `write` on only one exchange?
37. How does `404 NOT_FOUND` differ from `403 ACCESS_REFUSED` and `406 PRECONDITION_FAILED`?
38. Why is `basic.return NO_ROUTE` not a permission denial?
39. When a publisher channel closes before a confirm arrives, what is the publish outcome and how are events protected?
40. After fixing a consumer ACL, beyond `403` disappearing, which SLIs/business metrics must be checked?

## References

- [RabbitMQ 4.4 — Authentication, Authorisation, Access Control](https://www.rabbitmq.com/docs/access-control): authn, vhost access, three regexes, operation/permissions table, topic authorization, `guest`, revocation/caching.
- [RabbitMQ — Authentication Failure Notifications](https://www.rabbitmq.com/docs/auth-notification): AMQP `authentication_failure_close`, `ACCESS_REFUSED` at handshake, and legacy connection closure.
- [RabbitMQ — Channels](https://www.rabbitmq.com/docs/channels): `403 ACCESS_REFUSED`, `404 NOT_FOUND`, `405 RESOURCE_LOCKED`, `406 PRECONDITION_FAILED`, and channel lifecycle.
- [RabbitMQ — rabbitmqctl CLI Reference](https://www.rabbitmq.com/docs/man/rabbitmqctl.8): `list_users`, `list_user_permissions`, `list_permissions`, `set_permissions`, `set_topic_permissions`, `authenticate_user`.
- [RabbitMQ — AMQP URI Specification](https://www.rabbitmq.com/docs/uri-spec): vhost `/`, path encoding, credentials percent-encoding.
- [RabbitMQ — Virtual Hosts](https://www.rabbitmq.com/docs/vhosts): namespaces, vhost deletion/creation, multi-tenancy.
- [RabbitMQ — Management Plugin](https://www.rabbitmq.com/docs/management): tags, HTTP API access, management permissions.
- [RabbitMQ — Credentials and Passwords](https://www.rabbitmq.com/docs/passwords): password hashing, user credentials, and security administration.
- [RabbitMQ — OAuth 2.0 Authentication Backend](https://www.rabbitmq.com/docs/oauth2): JWT scopes, resource server, token authorization.
- [RabbitMQ — LDAP Authentication Backend](https://www.rabbitmq.com/docs/ldap): directory-backed authentication/authorization and mappings.
- [RabbitMQ — TLS Support](https://www.rabbitmq.com/docs/ssl): X.509, truststore/CA, and TLS listener diagnostics.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): distinguishing published/returned/acked and unknown outcomes when a channel closes.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): broker logs, connection/channel health, and operational metrics.
- [Spring Boot 3.5 — Common Application Properties](https://docs.spring.io/spring-boot/3.5/appendix/application-properties/): `spring.rabbitmq.dynamic`, `virtual-host`, user/password, publisher confirms.
- [Spring AMQP — Connections and Resource Management](https://docs.spring.io/spring-amqp/reference/amqp/connections.html): `CachingConnectionFactory`, `RabbitAdmin`, and lifecycle.
- [Spring AMQP — Listener Container Attributes](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): listener startup/recovery and authentication failure behavior.
- [RabbitMQ Java Client — Channel API](https://rabbitmq.github.io/rabbitmq-java-client/api/current/com/rabbitmq/client/Channel.html): active/passive queue declaration, confirms, consume/get.

**Key takeaway:** Never fix `ACCESS_REFUSED` by **opening all permissions**. Find the **AMQP method + user + vhost + resource + auth backend** in broker logs, determine whether the failure is at **login**, **vhost open**, or **channel resource operation**, inspect the exact `configure/write/read` regexes and topic ACLs, apply the narrowest fix, and then **reconnect and verify both allowed and denied cases**. In Spring AMQP, `RabbitAdmin` self-declaring topology is a frequent source of `403 queue.declare` when runtime users only have publish/consume permissions. Finally, verify publisher confirms, consumer ACKs, and business backlog to ensure the flow has genuinely recovered.
