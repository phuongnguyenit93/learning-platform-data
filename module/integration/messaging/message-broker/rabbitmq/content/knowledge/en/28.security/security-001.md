# Separating Authentication, Authorization, and Management Access in RabbitMQ

## 1. Context and Objectives

This lesson belongs to the **Security** chapter of the **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ** module: building asynchronous messaging systems with exchanges, queues, bindings, and routing via Java or Spring AMQP; implementing publisher confirms, consumer acks, retries, dead-lettering, quorum queues, load limiting, and cluster operations. Reliability mechanisms are only useful if the broker **verifies identity accurately** and **permits only the intended actions**.

Some typical mistakes:

- A publisher account has permissions to create and delete all queues, even though it only needs to send `orders.created`.
- A payment consumer can read a DLQ or queues containing data from other services.
- A metrics-viewing account is assigned `administrator` and can modify users/vhosts/permissions.
- An `ACCESS_REFUSED` error leads developers to grant `".*"` for all three permissions without identifying the denied operation.
- Clients use `guest/guest` over the network or hardcode passwords in `application.yml`.
- Staff who can log into the Management UI assume they are allowed to consume/publish any message.

### 1.1. Three Distinct Questions

1. **Authentication (authn):** *Who is connecting?* RabbitMQ checks a password, access token, or client certificate and maps it to an identity.
2. **Authorization (authz):** *What is the authenticated identity allowed to do?* RabbitMQ checks virtual host access, resource permissions `configure/write/read`, and topic permissions if configured.
3. **Management access:** *Is the identity allowed to access the UI/HTTP API and administer what?* RabbitMQ uses tags or scopes such as `management`, `policymaker`, `monitoring`, and `administrator`.

**A user with AMQP permissions does not necessarily have Management UI access; a user with a high management tag does not automatically have AMQP permissions on every queue/exchange.**

After this lesson, you will be able to:

- Describe the authentication flow, vhost selection, operation-level permission grants, and management restrictions.
- Design separate identities for publishers, consumers, topology provisioners, monitoring, and admins following least privilege.
- Use `rabbitmqctl` to grant permissions, read regexes, inspect topic permissions, and troubleshoot missing permissions.
- Configure Spring Boot runtime so it does not automatically grant topology creation permissions.
- Distinguish TLS transport protection from client certificate authentication and the `EXTERNAL` mechanism.
- Explain when to use the internal backend, LDAP, HTTP backend, or OAuth 2.0/JWT.
- Set up positive/negative tests, credential rotation/revocation procedures, and incident observability.

> **Scope:** Primarily RabbitMQ AMQP 0-9-1 and the Management Plugin on RabbitMQ 4.x. Some rules change across versions; check the documentation for your exact release before deploying.

## 2. Three Check Layers and One Business Layer

```mermaid
flowchart TD
    A["Application / Operator"] --> N["Network and TLS listener"]
    N --> B{"Authentication valid?"}
    B -- No --> X["Reject login"]
    B -- Yes --> C{"Allowed to access vhost?"}
    C -- No --> Y["Reject opening vhost"]
    C -- Yes --> D{"Connection type?"}
    D -- "AMQP / STOMP / MQTT" --> E{"Resource and topic permissions?"}
    E -- No --> F["ACCESS_REFUSED / operation blocked"]
    E -- Yes --> G["Messaging operation executed"]
    D -- "Management UI / HTTP API" --> H{"Appropriate tag / scope?"}
    H -- No --> I["Management functionality denied"]
    H -- Yes --> J["Restricted by tag and vhost/resource permissions"]
    G --> K["Application must still check business permissions on payload"]
```

| Layer | Data Evaluated | Example |
| --- | --- | --- |
| Network/TLS | Can the client reach the listener and is the server certificate valid? | Services can only reach AMQPS port 5671 |
| Authentication | Username/password, JWT token, client certificate | `svc_order_pub` has a valid identity |
| Vhost authorization | Permission entry in namespace | `svc_order_pub` enters `/shop`, not `/finance` |
| Resource authorization | `configure/write/read` regexes for operations | Publishing to `shop.events` allowed; consuming `finance.payments` blocked |
| Topic authorization | Topic exchange routing key regex when configured | `orders.created` allowed; `payments.refunded` blocked |
| Management authorization | Tags/scopes via UI/API | `ops_monitor` views metrics but does not manage users |
| Business authorization | Permissions on user data, tenant, orders | Do not allow user A to forge a payment for user B |

RabbitMQ **does not automatically know** whether a `tenantId` inside a JSON message belongs to the sending user. The broker enforces identity and resource/topic access; business content checks still belong to the application.

## 3. Authentication: Proving Identity

### 3.1. A User Is Not Permissions

A user created in the RabbitMQ internal database **is not guaranteed to be able to connect**. A new user needs a permission entry on the intended virtual host. When a client opens a connection, the broker checks identity first, then the vhost, and then each operation may undergo further permission checks.

```text
User: svc_order_pub
Credential: valid
Vhost: /shop
configure: ^$
write:     ^shop\.events$
read:      ^$

=> Login: succeeded
=> Open /shop: succeeded
=> basic.publish to shop.events: allowed
=> basic.consume shop.orders.work: denied
=> Management UI: no access because there is no tag
```

Do not use a single shared account like `backend` for all services: it is hard to audit, cannot be rotated independently, and expands blast radius if credentials leak.

### 3.2. Authentication Mechanisms

| Mechanism | Practical Approach | Key Considerations |
| --- | --- | --- |
| Internal user/password | Separate account per workload | TLS, secret manager, rotation, and vhost permissions |
| LDAP | Users/groups in enterprise directory | External dependency, caching, permission mapping |
| HTTP authentication backend | Integrate an IAM service via API | Latency, timeout, fail-closed, and logs |
| OAuth 2.0/JWT | Tokens from IdP/OIDC, claims/scopes | Signature, issuer, audience, expiry, scopes |
| x.509 client certificate + `EXTERNAL` | Client has certificate/key, broker maps identity | Plugin, mTLS, CA, renewal/revocation, and mapping |

**TLS is not authn:** A TLS connection can **still use username/password**. To authenticate with a certificate, you must configure the `EXTERNAL` mechanism and an appropriate identity-mapping plugin.

### 3.3. SASL PLAIN and Credential Protection

The `PLAIN` mechanism in AMQP 0-9-1 **does not encrypt passwords on its own**; TLS is required to protect authentication data in transit. For runtime services, you should:

- Use AMQPS/TLS, verifying CA and hostname.
- Never store passwords in Git, images, logs, or stack traces.
- Provide secrets via a protected secret manager/runtime environment.
- Separate publish/consume identities from administrative and CI identities.
- Have a rotation/revocation procedure that does not lose in-flight messages.

### 3.4. The `guest` Account Is Only for Default Environments

An empty RabbitMQ node may create the `/` vhost and the `guest` user with the default password `guest`. By default protection, this account **can only connect from loopback/localhost**.

**Do not fix the "guest can only connect via localhost" error by setting `loopback_users = none` in production.** Create dedicated accounts with system-issued passwords. With boot-time definitions import, do not assume the guest user/default vhost are always created.

## 4. Vhost-Based Authorization

`/shop`, `/finance`, and `/analytics` are separate namespaces. Two queues with the same name in two vhosts **are not the same resource**.

```text
RabbitMQ Cluster
  +-- vhost /shop
  |      shop.events
  |      shop.orders.work
  +-- vhost /finance
  |      finance.events
  |      finance.payments.work
  +-- vhost /analytics
         analytics.audit.stream
```

Vhost authorization is a useful logical boundary, but it **does not** physically isolate CPU, memory, disk, or network between tenants in the same cluster. If stronger security/load isolation is required, consider separate clusters combined with network controls.

A user needs a permission entry on a vhost to connect, after which the broker still checks permissions on specific resources. Do not infer "can read every queue" from "has vhost access."

## 5. `configure`, `write`, and `read` on Resources

### 5.1. The Regex Trio

`rabbitmqctl set_permissions` takes arguments in this order:

```text
rabbitmqctl set_permissions -p VHOST USER CONFIGURE_REGEX WRITE_REGEX READ_REGEX
```

- **`configure`:** declaring, deleting, and certain modification operations on exchanges/queues.
- **`write`:** publishing to an exchange or certain binding operations on a destination.
- **`read`:** consuming/getting/purging a queue and certain binding operations on a source.

These are **regular expressions matching resource names**, not API/method names, JSON payloads, or routing key lists.

| Regex | Meaning | Risk |
| --- | --- | --- |
| `^$` | Matches no normal queue/exchange name | Common way to express granting no resource permission |
| `.*` | Matches almost any name | Overly broad, very easy to abuse |
| `^shop\.events$` | Only the exchange named `shop.events` | Good for a publisher sending to a single exchange |
| `^shop\.orders\..*$` | All resources starting with `shop.orders.` | Needs review if the namespace contains DLQs/admin resources |
| `^shop.events$` | Unescaped `.` matches any character | Not as strict as intended |

**Prefer regexes anchored with `^...$` and escaped dots `\.`.** Never grant `.*` to every account just because of a startup error.

### 5.2. Which Permissions Do AMQP 0-9-1 Operations Require?

| Operation | `configure` | `write` | `read` |
| --- | --- | --- | --- |
| `exchange.declare` / `exchange.delete` | Exchange | — | — |
| `queue.declare` / `queue.delete` | Queue | — | — |
| `basic.publish` | — | Target exchange | — |
| `basic.consume` / `basic.get` | — | — | Queue |
| `queue.purge` | — | — | Queue |
| `queue.bind` / `queue.unbind` | — | Destination queue | Source exchange |
| `exchange.bind` / `exchange.unbind` | — | Destination exchange | Source exchange |
| Declare queue with DLX argument | Queue | DLX exchange | Queue |
| Declare exchange with Alternate Exchange | Exchange | Alternate exchange | Exchange per AE semantics |

This table follows RabbitMQ AMQP 0-9-1 permission checks. It explains why a service that reads a queue fine **does not have permission to create bindings or self-declare queues**. Do not solve that by granting full `configure` to runtime consumers if topology can be pre-provisioned.

### 5.3. Passive Declaration and Version Differences

`queue.declare(passive=true)` only checks existence and does not create a new queue. Starting from **RabbitMQ 4.3.1**, passive declarations require at least **one** of `configure`, `write`, or `read` on the resource, whereas active declaration still requires `configure`.

- Do not treat a successful passive declare as proof of permission to create/delete queues.
- Check the broker version in integration tests.
- If a framework checks queue existence with a passive declaration, a runtime consumer with `read` usually satisfies the requirement on newer releases.
- On older releases, verify the semantics in the documentation for that exact version instead of guessing.

### 5.4. The Default Exchange

The default exchange has an empty AMQP name `""`. During permission checks, RabbitMQ uses the name `amq.default` to represent the default exchange.

A publisher with `write` only on `shop.events` **does not automatically gain** permission to call `basicPublish("", "shop.orders.work", ...)`. This prevents bypassing intended routing paths when direct publishing by queue name is not needed.

## 6. Topic Authorization: Controlling Routing Keys Too

Suppose topic exchange `shop.events` receives `orders.created`, `orders.cancelled`, and `payments.authorized`. `write` permission on the exchange allows publishing, but is not enough if you want to prevent the order service from forging payment events.

RabbitMQ provides topic permissions as an additional layer:

```bash
# Topic permissions use regular expressions, not binding wildcards.
rabbitmqctl set_topic_permissions \
  -p /shop \
  svc_order_pub \
  shop.events \
  '^orders\..*$' \
  '^$'

rabbitmqctl list_topic_permissions -p /shop
```

| Construct | Syntax | Meaning |
| --- | --- | --- |
| Binding on a topic exchange | `orders.*` | One word after `orders.` |
| Binding on a topic exchange | `orders.#` | Zero or more words after `orders.` |
| Topic permission | `^orders\..*$` | Regex for routing keys starting with `orders.` |
| Resource permission | `^shop\.events$` | Regex for the **exchange name** |

Topic authorization with the internal backend is an **optional** layer; if topic permissions are not configured, do not assume routing keys are locked down. With AMQP 0-9-1, consumers read queues via `read`; topic permissions do not replace queue permissions. Checking binding routing keys to a topic exchange can also enforce topic authorization depending on the backend.

## 7. Management Tags Differ from Resource Permissions

The Management Plugin provides a web UI and HTTP API, typically on HTTP port `15672` or HTTPS when configured. A user must authenticate successfully **and** have a tag/scope for administrative functions.

| Tag | Basic Management Capabilities | Important Limitations |
| --- | --- | --- |
| **No tag** | No access to Management UI/API via standard user tags | Can still publish/consume if granted AMQP permissions |
| `management` | View objects/metrics in permitted vhosts; manage own connections/channels | Does not inherently grant user/policy administration |
| `policymaker` | Adds ability to create/edit/delete policies and runtime parameters in permitted vhosts | Does not automatically grant cluster-wide monitoring or user admin |
| `monitoring` | Adds ability to observe node/cluster metrics, connection info, and vhosts | Does not automatically grant publish/consume/delete queue |
| `administrator` | Combines policymaker and monitoring; manages users, vhosts, permissions, connections | **Does not automatically grant full AMQP access on every resource** |

`policymaker` and `monitoring` are two separate capability branches extending from `management` and do not always imply each other; `administrator` includes both.

**Warning:** Although `administrator` does not directly grant `write/read/configure`, an admin user **can manage permissions**, so its privilege level is very high. Never use administrator credentials as the credentials of a Spring Boot service.

### 7.1. Monitoring-Only Needs No Consume Permission

```text
User: ops_monitor
Tag: monitoring
Vhost /shop:
  configure = ^$
  write     = ^$
  read      = ^$

=> Can access monitoring features of the management plugin.
=> Has no permission to consume, publish, or declare queues in vhost /shop.
```

Management visibility and AMQP resource privileges must be tested independently on your exact broker/plugin version. Monitoring accounts used by Prometheus may be implemented differently, but the least-privilege principle remains the same.

## 8. Five-Account Separation-of-Duties Model

### 8.1. Illustrative Topology

```text
                   svc_order_pub
                        |
                write: shop.events
                        |
             Topic Exchange shop.events
                        |
                 orders.created binding
                        |
                 Quorum queue shop.orders.work
                        |
                  read: svc_order_cons

svc_shop_topology -> declare/bind (restricted resource permissions)
ops_monitor       -> Management UI monitoring
ops_platform_admin-> Management UI administrator
```

| Identity | Responsibility | AMQP Permissions | Management Tag |
| --- | --- | --- | --- |
| `svc_order_pub` | Publish order events | `write` `shop.events`; no `configure/read` | None |
| `svc_order_cons` | Process order queue | `read` `shop.orders.work`; no `configure/write` | None |
| `svc_shop_topology` | Provision exchanges/queues/bindings/DLX | `configure/write/read` only on required objects | None if via CLI; or minimum needed for API |
| `ops_monitor` | View monitoring | `^$` for all three permissions | `monitoring` |
| `ops_platform_admin` | Manage users/vhosts/policies | Can restrict AMQP permissions separately | `administrator` |

**There is no built-in RabbitMQ "publisher/consumer" role with preset permissions.** These are application-design roles implemented via identities, regexes, and tags.

### 8.2. Separating Provisioning and Runtime

```mermaid
flowchart LR
    CI["IaC / Provisioning Job"] -->|"identity with configure + bind permissions"| B["Broker topology"]
    B --> Q["shop.orders.work"]
    P["Order Publisher"] -->|"write shop.events"| B
    C["Order Consumer"] -->|"read"| Q
    MON["Ops Monitor"] -->|"monitoring tag"| UI["Management UI"]
    ADM["Platform Admin"] -->|"administrator tag"| UI
```

Create the topology using a job with the necessary privileges before running runtime services. Runtime publishers/consumers do not hold elevated credentials for months. With a DLX, `queue.declare` may require additional permissions on the dead-letter exchange; with bindings, `queue.bind` requires `write` on the destination queue and `read` on the source exchange.

## 9. RabbitMQ CLI: Setting Up Least-Privilege Permissions

**The commands below are instructions for an isolated LAB broker**—do not run them on production without change approval and proper backups. Enter passwords via prompt or secret workflow; never commit passwords to repositories or terminal history.

### 9.1. Create the Virtual Host and Identities

```bash
rabbitmqctl add_vhost /shop

# Omit password argument when using an interactive CLI that prompts for passwords.
rabbitmqctl add_user svc_order_pub
rabbitmqctl add_user svc_order_cons
rabbitmqctl add_user svc_shop_topology
rabbitmqctl add_user ops_monitor
rabbitmqctl add_user ops_platform_admin
```

In non-interactive automation, use a secure secret/definitions provisioning workflow instead of hardcoding passwords in shell arguments.

### 9.2. Grant Resource Permissions

```bash
# Order: configure, write, read.
rabbitmqctl set_permissions -p /shop svc_order_pub \
  '^$' '^shop\.events$' '^$'

rabbitmqctl set_permissions -p /shop svc_order_cons \
  '^$' '^$' '^shop\.orders\.work$'

# Provisioner is allowed to operate only on the whitelisted objects.
rabbitmqctl set_permissions -p /shop svc_shop_topology \
  '^shop\.(events|orders\.work|orders\.dlx|orders\.dlq)$' \
  '^shop\.(events|orders\.work|orders\.dlx|orders\.dlq)$' \
  '^shop\.(events|orders\.work|orders\.dlx|orders\.dlq)$'

# Monitor has no resource access but has a permission entry on the vhost.
rabbitmqctl set_permissions -p /shop ops_monitor \
  '^$' '^$' '^$'

# Admin has a separate management tag; AMQP can still be restricted.
rabbitmqctl set_permissions -p /shop ops_platform_admin \
  '^$' '^$' '^$'
```

The provisioner's regex set is broader than the publisher/consumer's because it needs to declare and bind a **known-named** group of resources. In real systems, review resource names, DLX, AE, and policies; split provisioning jobs into finer privilege tiers if possible.

### 9.3. Assign Management Tags

```bash
# No tags for runtime users.
rabbitmqctl set_user_tags svc_order_pub
rabbitmqctl set_user_tags svc_order_cons
rabbitmqctl set_user_tags svc_shop_topology

rabbitmqctl set_user_tags ops_monitor monitoring
rabbitmqctl set_user_tags ops_platform_admin administrator
```

`set_user_tags` **replaces** the user's current tag list rather than appending a tag. Inspect current metadata before modifying an account serving production.

### 9.4. Read-Only Verification

```bash
rabbitmqctl list_users
rabbitmqctl list_vhosts
rabbitmqctl list_permissions -p /shop
rabbitmqctl list_user_permissions svc_order_pub
rabbitmqctl list_user_permissions svc_order_cons
rabbitmqctl list_topic_permissions -p /shop
```

A clean CLI output does not prove permissions are secure. You must run actual positive/negative operations—for example, verifying the publisher can publish but cannot consume, and the consumer can consume but cannot declare queues.

## 10. Spring Boot: Runtime Accounts Should Not Self-Declare Topology

### 10.1. Sample `application.yml`

```yaml
spring:
  rabbitmq:
    host: rabbitmq.internal.example
    port: 5671
    virtual-host: /shop
    ssl:
      enabled: true

    # Provide username/password from environment properties
    # SPRING_RABBITMQ_USERNAME and SPRING_RABBITMQ_PASSWORD.
    # Never commit real passwords to configuration files.

    # Prevent Boot from auto-creating AmqpAdmin when topology is pre-provisioned.
    dynamic: false

    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

In Spring Boot, `spring.rabbitmq.dynamic=false` instructs Boot **not to auto-create the `AmqpAdmin` bean**. If application code manually declares a `RabbitAdmin` or calls `queueDeclare`, this property does not stop that declaration path. Audit application code and clearly separate provisioning job responsibilities from runtime services.

### 10.2. Publisher with Exchange Write Only

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderPublisher {
    private final RabbitTemplate template;

    public OrderPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public void send(String body) {
        template.convertAndSend("shop.events", "orders.created", body);
    }
}
```

Publishing code does not require `configure` if the exchange already exists and the account has `write` on that exchange. If topic permissions are enabled, the routing key must also be allowed. If the exchange exists without a matching binding, messages may be returned via mandatory/returns—that is a routing issue, **not authz**.

### 10.3. Consumer with Read Only on Pre-Provisioned Queue

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderConsumer {

    @RabbitListener(queues = "shop.orders.work")
    public void handle(String eventJson) {
        // Validate, commit DB/idempotency, then let the container ack.
    }
}
```

`@RabbitListener(queues="...")` only references the queue name. Conversely, `@RabbitListener(bindings=...)` or `Queue`/`Binding` beans together with `RabbitAdmin` can trigger declare/bind calls requiring extra permissions.

If a consumer has `read` and still gets `ACCESS_REFUSED` at startup, inspect the **exact operation**: the framework may be declaring resources or binding, rather than `basic.consume` being denied. Do not grant `configure=.*` before knowing the root cause.

## 11. External Auth Backends: LDAP, OAuth 2.0, and x.509

### 11.1. Authentication Backend and Authorization Backend Can Be Independent

RabbitMQ supports backends that replace or supplement the internal user database:

- **Internal:** username/password and permissions managed by RabbitMQ.
- **LDAP:** identity verification and/or authorization via directory according to plugin configuration.
- **HTTP auth backend:** calls a service that decides identity/permissions per the plugin protocol.
- **OAuth 2.0:** validates JWT access tokens and applies scopes to vhosts/resources/topics.
- **x.509/EXTERNAL:** authenticates identity via TLS certificate when the plugin and user mapping are enabled.

Backends can provide authn, authz, or both. When using an external backend, `rabbitmqctl set_permissions` on the internal database **may not be the source of truth** for all users/tokens; verify the active backend and its corresponding mapping.

### 11.2. OAuth 2.0/JWT Is Not Just "Checking a Checkbox"

Partial RabbitMQ configuration example:

```ini
# Illustrative configuration; requires the rabbitmq_auth_backend_oauth2 plugin.
auth_backends.1 = oauth2

# Resource server and issuer must match the actual IdP configuration.
auth_oauth2.resource_server_id = rabbitmq
auth_oauth2.issuer = https://idp.example.internal/realms/messaging
```

Required verification layers:

| Component | Why It Matters |
| --- | --- |
| JWT signature and verification key set | Blocks forged tokens |
| `iss`/issuer | Token must be issued by a trusted IdP |
| `aud`/audience | Token is actually intended for the RabbitMQ resource server |
| `exp` and validity window | Prevents expired tokens from being accepted indefinitely |
| Scope/role mapping | Restricts `read/write/configure`, vhosts, topics, and tags |
| Token revocation/rotation | Limits how long a leaked credential remains usable |
| TLS to IdP/JWKS | Prevents tampering with traffic and key metadata |

**Do not disable audience validation** via `auth_oauth2.verify_aud=false` just to bypass a token audience error; fix the token or resource server configuration properly.

### 11.3. OAuth 2.0 on AMQP and Management UI Are Two Separate Config Surfaces

A service using a JWT to connect via AMQP **is not automatically** allowed to log into the Management UI. The UI requires a dedicated OAuth/OIDC login flow per the plugin documentation—for example, Authorization Code Flow + PKCE—and the token needs appropriate scopes/tags.

Do not use an access token belonging to an admin user to run a background consumer. Separate client credentials for machines from interactive user auth for operators, with independent auditing and revocation.

### 11.4. TLS and Certificate-Based Authentication

**TLS server authentication** lets the client know it is talking to the right broker; **mTLS** adds verification of the client's certificate. To use a certificate as a **RabbitMQ identity**, you need the `rabbitmq_auth_mechanism_ssl` plugin and SASL `EXTERNAL`.

Example broker setup (for understanding; never place private keys in a repository):

```ini
# AMQPS listener configuration.
listeners.ssl.default = 5671
ssl_options.cacertfile = /etc/rabbitmq/ca.pem
ssl_options.certfile = /etc/rabbitmq/server.pem
ssl_options.keyfile = /etc/rabbitmq/server.key

# Require client certificates signed by a trusted CA.
ssl_options.verify = verify_peer
ssl_options.fail_if_no_peer_cert = true

# Only use if the rabbitmq_auth_mechanism_ssl plugin is enabled.
auth_mechanisms.1 = EXTERNAL
ssl_cert_login_from = common_name
```

If `ssl_cert_login_from=common_name`, the broker extracts the CN from the certificate as the identity per plugin rules. In production, consider mapping via Subject DN/SAN and PKI naming policies; do not assume CN is always unique and trustworthy across all certificate issuers.

**mTLS does not grant vhost, queue, exchange, or management tags.** A user mapped from a certificate must still pass authz checks.

### 11.5. Which Backend Should You Choose?

| Scenario | Approach | What to Verify |
| --- | --- | --- |
| 3 internal microservices, well-managed secrets | Dedicated internal users + TLS | Rotation, vhost resource regexes |
| Enterprise with LDAP/AD and consistent policies | LDAP backend | Group mapping, latency, cache, outage behavior |
| Centralized IAM/OIDC across many workloads | OAuth 2.0/JWT | Scopes, claims, signature, issuer/audience, UI flow |
| Service mesh/PKI supporting mTLS | x.509 + EXTERNAL | Certificate mapping, CA, expiry, revocation |
| Highly specialized internal policies | HTTP auth backend | Fail-closed, rate limiting, audit, and availability |

Never change the backend across all nodes without testing behavior with the exact users/credentials. In a cluster, nodes must stay consistent in plugins/configuration and permission lookup behavior.

## 12. Protecting the Management API and Connection Channels

### 12.1. Common Listeners

| Port (Common) | Protocol | Purpose |
| --- | --- | --- |
| `5672` | AMQP 0-9-1 without TLS by default | Dev/lab or controlled networks |
| `5671` | AMQP over TLS (when configured) | Production Java/Spring AMQP |
| `15672` | HTTP Management UI/API (plugin enabled) | Administration/observability |
| `15671` | HTTPS Management UI/API (when configured) | Administration over TLS |

Ports are **common conventions**, not mandatory on every cluster. AMQP clients do not use the management port, and browsers do not send HTTP to the AMQP port.

### 12.2. Blocking Unnecessary Access Paths

- Only authorized namespaces/services may connect to the AMQPS listener.
- Restrict Management UI/API to VPN, bastion, private network, or protected administrative ingress.
- Use HTTPS for Management UI/API with valid server certificates and strict TLS policies.
- Restrict firewall rules, Kubernetes NetworkPolicies, and published endpoints.
- Enforce proper IAM/SSO/MFA and change audit logs for administrators.
- Do not expose the Management API directly to the Internet just because username/password auth is enabled.
- Restrict scope for accounts exporting/importing definitions: files can contain password hashes and sensitive runtime parameters.

**Kubernetes RBAC does not automatically translate into RabbitMQ permissions.** Access to Kubernetes `Secret` or `Pod` resources must be protected separately, while RabbitMQ vhost/resource permissions are checked by the broker's backend.

### 12.3. Does Managing via HTTP API Require AMQP Permissions?

It depends on the endpoint:

- The user needs the appropriate management tag/scope to access the UI/API.
- If the endpoint acts on exchanges/queues, resource permissions on the vhost may still be checked.
- The `administrator` tag allows managing users/vhosts/permissions and effectively escalating its own privileges, so strict guardrails are needed.

For example, `GET /api/overview` checks HTTP monitoring permissions, **not** whether the user can publish to an exchange:

```bash
# BASE_URL must be an HTTPS endpoint; credentials from a secure source.
curl --fail --silent --show-error \
  --user "$RABBIT_MONITOR_USER:$RABBIT_MONITOR_PASSWORD" \
  "$BASE_URL/api/overview"
```

Do not interpret an HTTP `403` as a queue `basic.consume` error, or an AMQP `ACCESS_REFUSED` as a missing management tag. Those two layers are independent.

## 13. Secrets, Rotation, and Permission Revocation

### 13.1. Never Store Secrets in Source Code

```text
DON'T:
  spring.rabbitmq.password = "hardcoded-password"
  RabbitMQ URLs containing credentials logged verbatim
  Committing backup definitions containing password_hash to public Git

DO:
  Secret manager / Kubernetes Secret protected by RBAC
  Source code references only the config/secret name
  TLS for connections, encryption at rest, and least-privilege secret read access
  Distinct permissions per service/tenant
```

Password hashes must also be protected: they are sensitive data that can be attacked offline or used to infer account structure. Shovel/Federation runtime parameters or exported definitions can contain URIs and credentials; do not treat every exported JSON file as safe to share.

### 13.2. Changing a Password Does Not Immediately Disconnect Active Connections

When rotating an internal user:

1. Plan the secret rotation with the application owner.
2. Generate the new credential and update the trusted secret source.
3. Update the password in the broker/IdP in the proper rollout order.
4. Ensure applications reopen connections with the new credential.
5. If immediate revocation of the old credential is needed, **close existing connections** per the runbook.
6. Verify application reconnects, publisher confirms, consumer redelivery, DLQs, and backlog impact.
7. Record audit logs and handle any instance still using the old credential.

**Changing a password does not necessarily sever all previously authenticated connections.** Similarly, modifying permissions may not take immediate effect on existing connections/channels due to authorization caching.

### 13.3. Revoking a Compromised User

If credential compromise is suspected:

- Identify which vhosts, resource regexes, topic permissions, and management tags the user holds.
- Temporarily block network ingress if needed to stop ongoing activity.
- Delete/revoke the user or use the formal revocation mechanism, ensuring old connections are closed.
- Issue new credentials with narrower permissions; update applications and verify connectivity.
- Audit for forged publishes, abnormal consumes/purges, or altered queues/exchanges/policies.
- Rotate any other related credentials if anything was shared.
- Preserve evidence/audit logs per policy without recording plaintext secrets.

With external auth backends, revocation/rotation may need to happen in LDAP/IdP rather than the RabbitMQ internal user database. Check token lifetimes and caching.

## 14. Security Testing: Test Both Allow and Deny

### 14.1. Test Matrix

| ID | Identity | Operation | Expected |
| --- | --- | --- | --- |
| AUTHN-01 | Publisher with right password | Connect `/shop` | Succeeded |
| AUTHN-02 | Publisher with wrong password | Connect | Authentication failed |
| VHOST-01 | Valid publisher | Connect `/finance` | Denied |
| PUB-01 | Publisher | Publish `shop.events` | Allowed |
| PUB-02 | Publisher | Publish `finance.events` | Denied |
| PUB-03 | Publisher | Publish default exchange `""` | Denied without `amq.default` permission |
| PUB-04 | Publisher | Publish `payments.refunded` when topic permission allows only `orders.*` | Denied by topic policy |
| CON-01 | Consumer | Consume `shop.orders.work` | Allowed |
| CON-02 | Consumer | Consume `shop.orders.dlq` | Denied |
| CON-03 | Consumer | Declare or delete queue | Denied |
| BIND-01 | Consumer | Queue bind to `shop.events` | Denied |
| TOP-01 | Topology account | Declare/bind whitelisted resources | Succeeded |
| TOP-02 | Topology account | Declare queue outside whitelist | Denied |
| MGMT-01 | Runtime publisher | Login Management UI | Denied due to no tag |
| MGMT-02 | Monitor | View metrics | Allowed by tag |
| MGMT-03 | Monitor | Publish/consume/delete queue | Denied by resource permissions |
| MGMT-04 | Platform admin | Manage user/vhost via UI/API | Allowed by tag |
| MGMT-05 | Platform admin with `read=^$` | Basic consume on queue | Still denied |
| ROT-01 | User just rotated password | New connection with old password | Denied |
| REV-01 | Revoked user | New connection | Denied |

**Testing only "can publish" is insufficient:** an account granted `.*` passes positive tests while remaining a severe security flaw. Always include negative tests proving a service **lacks** privileges beyond its needs.

### 14.2. Java Client Test Probe

The code below focuses on auth/vhost and publishing. It is **not** a complete standalone production program, as it requires configuring a TLS trust store and securely injecting runtime credentials.

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;

public class RabbitPermissionProbe {

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();

        factory.setHost(System.getenv("RABBITMQ_HOST"));
        factory.setPort(5671);
        factory.setVirtualHost("/shop");
        factory.setUsername(System.getenv("RABBITMQ_USERNAME"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        // Example: SSL enabled; configure CA/hostname verification
        // according to policy and the Java Client version in use.
        factory.useSslProtocol();

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {
            System.out.println("AUTHN_AND_VHOST_ACCESS_OK");

            channel.basicPublish(
                "shop.events",
                "orders.created",
                null,
                "{\"eventId\":\"E-101\"}".getBytes(
                    StandardCharsets.UTF_8
                )
            );
            System.out.println("PUBLISH_SUBMITTED");
        }
    }
}
```

**Code limitations:** `factory.useSslProtocol()` only illustrates the TLS connection API; production requires an explicit trust store/CA and hostname verification rather than accepting any certificate. Furthermore, `basicPublish` generally sends commands asynchronously: not throwing **does not mean** the broker routed the message; check publisher confirms/returns separately.

### 14.3. Do Not Confuse Denial Errors with Routing Errors

Observed behaviors:

```text
1. Invalid authn: connection closed during handshake.
2. Wrong/unauthorized vhost: error opening vhost/connection.
3. Missing exchange write: ACCESS_REFUSED, AMQP operation/channel rejected.
4. Exchange exists but no matching binding:
   => publish may be acked, while mandatory=true produces a NO_ROUTE return.
5. No consumer or application stopped:
   => message may sit Ready in the queue even though publisher routing succeeded.
```

These branches have different root causes. Never grant administrator privileges to "fix" a `NO_ROUTE` error, because administrative permissions do not create missing bindings.

### 14.4. The Async Channel Close Issue

An AMQP command like `basic.publish` may be rejected asynchronously by the broker; the channel close/error arrives after the Java call returns. Integration tests should:

- Use a dedicated connection/channel for tests intentionally triggering `ACCESS_REFUSED`.
- Register a shutdown listener/inspect the cause, or wait for a subsequent AMQP RPC confirming the channel was closed.
- Use a bounded timeout rather than only wrapping a single publish method in `assertThrows`.
- Prevent a channel error in one test from breaking other tests sharing a cached connection.

## 15. Troubleshooting Permissions in Java and Spring AMQP

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| `PLAIN login refused` | Wrong password, nonexistent user, remote `guest` | Users/backends/credentials/server logs |
| `access to vhost refused` | No permission entry for target vhost | `list_user_permissions USER` |
| `ACCESS_REFUSED - access to exchange refused` | Missing `write` on exchange or topic authz | `list_permissions -p VHOST`, `list_topic_permissions` |
| `ACCESS_REFUSED - access to queue refused` | Missing `read`, `configure`, or `write` depending on operation | Identify the exact operation in logs |
| Consumer has `read` but fails on startup | Spring `RabbitAdmin` auto-declaring/binding | Check `spring.rabbitmq.dynamic` and bean declarations |
| Management UI login fails | No management tag/scope or auth error | `list_users`, IdP token, UI logs |
| Monitor sees metrics but cannot publish | Expected monitoring-only behavior | Do not change unless there is a real business need |
| Admin tag cannot consume | Management tag differs from AMQP resource permission | Check `read` on queue |
| Topic permissions do not block messages | Not configured on the right topic exchange/backend | Verify exchange type, regex, and routing permissions |
| Publisher test sees empty queue | Wrong binding/routing; not necessarily authz | Mandatory returns, confirms, bindings |
| Permissions updated yet app still denied | Cache/long-lived connection or deployment using old credentials | Reconnect and log identity |
| Quorum queue/stream declare refused | Missing `configure` or feature/type mismatch | Distinguish authorization from `PRECONDITION_FAILED` |
| OAuth token rejected | Invalid signature, issuer, audience, expiry, or scopes | IdP/JWKS configuration and broker logs |
| TLS handshake failed | Server cert, client cert, CA, hostname, protocol mismatch | TLS logs and certificate chain |
| Password rotated yet client still running | Existing AMQP connections not closed | Runbook to close connections and recycle client |

### 15.1. Runbook When Encountering `ACCESS_REFUSED`

1. Confirm the **actual** broker node, user, vhost, and operation type from logs/client, not just by reading the source YAML file.
2. Determine whether it is an authn error, vhost denial, resource denial, or HTTP management tag error.
3. Run `rabbitmqctl list_user_permissions USER` and `rabbitmqctl list_permissions -p VHOST`.
4. For topic exchanges, inspect `list_topic_permissions -p VHOST` and the routing key.
5. Check queue/exchange names, regex anchors, dot escaping, and the default exchange `amq.default`.
6. Check whether the application is calling `queueDeclare`, `exchangeDeclare`, or `queueBind` itself.
7. Grant only the **missing operation permission** on the right resource; avoid temporary `.*` grants that get forgotten.
8. If permissions were changed while connections stayed open, perform a controlled reconnect and evaluate caching behavior.
9. Re-run positive and negative tests, checking publisher confirms/returns if the issue is messages not reaching the queue.
10. Record IAM changes and add regression tests to prevent recurrence.

## 16. Hands-On Practice: Building Least Privilege from Scratch

### 16.1. Goal

A test broker with:

- Vhost `/shop`, topic exchange `shop.events`, and queue `shop.orders.work`.
- Binding `orders.created` from the exchange to the queue.
- A publisher user that can publish only to the chosen exchange.
- A consumer user that can consume only from the chosen queue.
- A monitor user that can observe via UI without publishing/consuming/deleting.
- An admin user with management privileges whose resource permissions are still controlled separately.

### 16.2. Steps

**Step 1:** Create the vhost, exchange, queue, and binding using an approved provisioning identity. Do not use the publisher/consumer to self-declare topology.

**Step 2:** Create separate usernames/credentials as in Section 9, storing secrets in a management system. Verify `list_users` and `list_permissions`.

**Step 3:** Use `svc_order_pub` to publish `orders.created`. Observe the publisher confirm and verify there is no return when the binding is right.

**Step 4:** With the same user, attempt `basic.consume` or `queue.delete`; verify the operation is denied. Do not just observe that the client lost connection; inspect the reason.

**Step 5:** Use `svc_order_cons` to read the message and ack after business work; attempt to publish to the main exchange and confirm it is denied.

**Step 6:** Add topic permission `^orders\..*$` for the publisher; test an allowed routing key and verify `payments.authorized` is blocked.

**Step 7:** Assign `monitoring` to `ops_monitor` with resource permissions `^$`; verify read-only UI visibility and denial when attempting to publish/consume.

**Step 8:** Test the `administrator` tag on a separate account; observe management privileges and try AMQP queue consume while `read=^$`.

**Step 9:** Run the Spring Boot publisher/consumer with runtime credentials and `dynamic=false`, verifying the apps work with pre-created topology.

**Step 10:** Change/rotate passwords in the test environment; inspect old/new connections, permission cache, and reconnect behavior before applying to production.

### 16.3. Completion Criteria

- Successfully execute at least **5 positive/negative operation pairs** (publish, consume, declare, vhost access, UI access).
- Prove that `svc_order_pub` and `svc_order_cons` cannot escalate their own privileges.
- No runtime user has any management tag.
- The monitoring user has no queue message permissions.
- Admin tag and resource permissions are verified as two independent mechanisms.
- Authn/authz/routing/consumer ack error paths are clearly distinguished in logs.
- No passwords, JWTs, private keys, or sensitive payloads are leaked in test artifacts.

## 17. Pre-Production Checklist

- [ ] Each service or role has a dedicated identity and owner; `guest/guest` is not used.
- [ ] Vhosts are separated by domain/tenant with matching network isolation models.
- [ ] Publishers have only `write` on required exchanges.
- [ ] Consumers have only `read` on required queues.
- [ ] `configure` is granted only to provisioning identities or controlled deployment steps.
- [ ] Bindings, DLX, and Alternate Exchanges have all required source/destination permissions accounted for.
- [ ] All permission regexes are anchored/escaped, avoiding `.*`.
- [ ] Topic permissions are used when routing-key control is needed and supported by the backend.
- [ ] `management`/`administrator` tags are not attached to runtime accounts that do not need the UI.
- [ ] Monitoring-only accounts have the right management tag and no message permissions.
- [ ] `administrator` accounts are limited, audited, strongly authenticated, and covered by revocation procedures.
- [ ] AMQPS/TLS and Management HTTPS operate with proper certificate verification.
- [ ] Management APIs are accessible only from authorized operator networks/zones.
- [ ] Secrets are injected via a secret manager and never committed/hardcoded in source code.
- [ ] Rotation/revocation procedures account for open connections and authz caching.
- [ ] Integration tests cover both **allowed** and **denied** actions on the target broker version.
- [ ] Spring Boot services do not auto-declare topology when running with identities lacking `configure`.
- [ ] `NO_ROUTE` returns, publisher confirms, `ACCESS_REFUSED`, and consumer errors are clearly distinguished.
- [ ] Business data authorization is enforced in the application, not only in RabbitMQ.
- [ ] Scheduled reviews audit permissions, tags, orphan accounts, and changes in IAM backends.

## 18. Self-Check Questions

1. **How does authentication differ from authorization?** — One proves identity; the other decides permissions.
2. **Is creating a RabbitMQ user enough to connect to any vhost?** — No, a permission entry on the target vhost is required.
3. **In AMQP 0-9-1, what resource does `write` apply to for publishing?** — The target exchange.
4. **What resource does `read` apply to for `basic.consume`?** — The queue being consumed.
5. **What permissions are needed to bind a queue to an exchange?** — `write` on the destination queue and `read` on the source exchange.
6. **What is `configure` typically used for?** — Declaring/deleting queues and exchanges, plus certain resource modification operations.
7. **Is regex `^shop.events$` equivalent to `^shop\.events$`?** — No; an unescaped dot can match any other character.
8. **Does a user with the `administrator` tag automatically gain permission to consume any queue?** — No. Resource permissions are still checked separately.
9. **Can a user without a management tag publish/consume?** — Yes, if authn and AMQP permissions are valid.
10. **How do `policymaker` and `monitoring` differ?** — One manages policies/parameters; the other monitors cluster/node-wide metrics.
11. **Does `rabbitmqctl set_user_tags` append or replace tags?** — It replaces the current tag set.
12. **Do topic permissions and topic bindings share the same syntax?** — No. Topic permissions use regexes; bindings use topic exchange wildcards.
13. **Do topic permissions automatically inspect `tenantId` inside a JSON body?** — No; application-level business authorization is required.
14. **Does simply enabling TLS turn a client certificate into a RabbitMQ user?** — No, `EXTERNAL` plus the mapping plugin/config is required for cert auth.
15. **Does SASL PLAIN encrypt passwords on its own?** — No; TLS is required.
16. **Does changing a password automatically close all already-authenticated connections?** — Not guaranteed; existing connections must be managed.
17. **Why can a read-only consumer still fail during Spring startup?** — `RabbitAdmin` or listener code may be actively declaring/binding resources.
18. **Starting in RabbitMQ 4.3.1, what does a passive declare require?** — At least one of `configure/write/read` on the resource, unlike an active declare.
19. **Does a monitor need to read messages to view metrics?** — No; a management tag with empty resource permissions can be used.
20. **Do quorum queues replace authorization or idempotency?** — No; replication, acks, and ACLs are separate responsibilities.

## 19. Conclusion

RabbitMQ security must be separated into layers with clear responsibilities:

- **Authentication** verifies identity when opening a connection or logging into management.
- **Authorization** enforces vhost access, operation-level `configure/write/read` permissions, and topic permissions when configured.
- **Management tags/scopes** restrict UI/API capabilities such as monitoring, policies, users, and vhosts.

High administrative privileges **do not automatically grant full AMQP permissions**, yet an `administrator` can modify users/vhosts/permissions and must be tightly protected. A service that only publishes/consumes should never use administrative credentials, hold `.*` permissions, or retain topology declaration privileges throughout its runtime lifecycle.

Combine **separate identities, least privilege, TLS, secret rotation, separate provisioning, and positive/negative integration tests** to prevent abuse or out-of-scope access. Once an action is authorized, publisher confirms, consumer acknowledgements, retries, DLX, and idempotency remain essential to ensure reliable data processing.

## References

- [RabbitMQ — Authentication, Authorisation, Access Control](https://www.rabbitmq.com/docs/access-control): authn/authz, vhosts, resource/topic permissions, passive declarations, and revocation.
- [RabbitMQ — Management Plugin](https://www.rabbitmq.com/docs/management): `management`, `policymaker`, `monitoring`, `administrator` tags and API/UI restrictions.
- [RabbitMQ — rabbitmqctl CLI](https://www.rabbitmq.com/docs/man/rabbitmqctl.8): user lifecycle, `set_permissions`, `set_topic_permissions`, and introspection.
- [RabbitMQ — Credentials and Passwords](https://www.rabbitmq.com/docs/passwords): passwords, password hashes, credential rotation, and EXTERNAL identity.
- [RabbitMQ — TLS Support](https://www.rabbitmq.com/docs/ssl): TLS verification, mutual TLS, cert mapping, and auth mechanisms.
- [RabbitMQ — OAuth 2.0 Authentication Backend](https://www.rabbitmq.com/docs/oauth2): JWT audience/issuer/scopes, resource server, and management UI integration.
- [RabbitMQ — Virtual Hosts](https://www.rabbitmq.com/docs/vhosts): namespace isolation and vhost management.
- [RabbitMQ — Production Deployment Guidelines](https://www.rabbitmq.com/docs/production-checklist): network, TLS, security, and observability.
- [Spring Boot — Common Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/): `spring.rabbitmq.dynamic`, username/password, SSL, publisher confirms/returns.
- [Spring AMQP — Reference](https://docs.spring.io/spring-amqp/reference/): `RabbitTemplate`, `RabbitAdmin`, `@RabbitListener`, and topology lifecycle.
