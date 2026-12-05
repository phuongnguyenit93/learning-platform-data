# Isolating Clients with Virtual Hosts, Accounts, or Brokers in Spring AMQP

A multi-tenant platform can use RabbitMQ to receive requests, emit events, and process jobs via `RabbitTemplate` and `@RabbitListener`. If every tenant shares the same exchanges, queues, and RabbitMQ account, a single misconfiguration can cause the application to read the wrong message, route messages to the wrong customer, or let one customer's backlog degrade another's experience.

In the **Multiple Brokers and Clients** chapter of **SPRING_AMQP**, the three isolation mechanisms to distinguish are:

1. **Virtual host (vhost):** creates a separate namespace for exchanges, queues, bindings, and permissions.
2. **Accounts and access permissions:** restricts which vhost an application/client can connect to, and which resources it can configure, publish to, or consume from.
3. **Dedicated broker or cluster:** separates RabbitMQ infrastructure to increase resource isolation, blast-radius containment, and administrative boundaries.

These approaches can be combined. A common architecture gives **each tenant its own vhost and its own user**, while placing tenants with stricter isolation requirements on dedicated brokers/clusters. This lesson clarifies the actual guarantees, limits of each approach, and how to configure multiple `ConnectionFactory` beans in Spring AMQP without cross-wiring tenants.

## 1. What Needs to Be Isolated?

Suppose a platform serves customers **Alpha** and **Beta**. Each customer has order-created events and worker processing:

```text
Alpha: order.created -> process Alpha's order
Beta : order.created -> process Beta's order
```

Common requirements:

| Aspect | Question to answer | Relevant RabbitMQ mechanism |
|---|---|---|
| **Data and routing** | Can Alpha's worker read Beta's queue? | Vhost, queue/exchange, binding, permissions |
| **Access control** | Can Alpha's credentials publish to or create Beta's queue? | Users, permissions per vhost and resource name |
| **Resources** | Does a spike in Beta's queue slow down Alpha's broker? | Limits, monitoring, dedicated broker/cluster |
| **Incidents** | How many customers are affected when one broker loses connectivity? | Infrastructure partitioning, recovery, failover |
| **Administration** | Who can create users, change policies, or view operational metrics? | User tags, admin permissions, infrastructure RBAC |
| **Business logic** | Could Alpha's message trick code into updating Beta's data? | App-level tenant checks, database authorization, idempotency |

**Isolation in RabbitMQ only protects the message broker layer.** An application using Alpha's vhost can still write to Beta's database if application code routes data improperly. Therefore, validate the tenant across request intake, connection selection, payload handling, and business data access.

## 2. Virtual Hosts Are Namespace and Permission Boundaries

A RabbitMQ vhost is a **logical namespace**. Exchanges, queues, and bindings inside `tenant_alpha` are distinct from exchanges, queues, and bindings of the same name inside `tenant_beta`.

For example, both vhosts might have:

```text
Exchange: tenant.events
Queue:    tenant.requests
Binding:  routing key = created
```

They remain completely separate resources. A message published to `tenant.events` inside Alpha's vhost never appears automatically in the same-named queue in Beta's vhost.

```mermaid
flowchart TB
    subgraph BR["One RabbitMQ broker or cluster"]
        subgraph A["vhost tenant_alpha"]
            AX["exchange tenant.events"] -->|created| AQ["queue tenant.requests"]
        end
        subgraph B["vhost tenant_beta"]
            BX["exchange tenant.events"] -->|created| BQ["queue tenant.requests"]
        end
    end
    CA["Alpha app / Alpha credentials"] --> AX
    CB["Beta app / Beta credentials"] --> BX
```

An AMQP connection is opened against **one specific virtual host**. An application cannot switch vhosts by changing a routing key or a message header on an outgoing message. Working with a different vhost requires a connection configured for that vhost with valid credentials.

### What Does a Vhost Protect?

- Separates exchange, queue, and binding names: identical names do not collide across two vhosts.
- Evaluates `configure`, `write`, and `read` permissions **within each vhost's scope**.
- Consumers on one vhost cannot subscribe to queues in another vhost.
- Topology declarations such as queues, exchanges, and bindings occur inside the vhost of the connection that created them.

### What Does a Vhost Not Protect?

- **CPU, RAM, disk, network, and node/cluster resources** remain shared. One tenant building a huge backlog can put pressure on the shared broker.
- Broker outages, disk alarms, or network partitions can impact multiple vhosts simultaneously.
- A vhost does not replace broker admin permissions, secret management, or database isolation.
- RabbitMQ does not automatically transfer messages between vhosts. Cross-vhost communication requires an intentional bridge (such as Shovel/Federation or an application relay) with controlled permissions.

A vhost is a strong boundary for **logical routing and permission isolation**, not an independent physical resource boundary.

## 3. Users, Permissions, and Limits of Sharing a Vhost

A RabbitMQ user is an identity configured on a broker/cluster. **Users and vhosts are not technically one-to-one**: one user can be granted permissions on multiple vhosts, and one vhost can have multiple users.

Standard AMQP permissions are assigned via three regular expressions:

| Permission | Typical effect |
|---|---|
| `configure` | Declare, delete, or modify resources such as queues/exchanges per permission rules |
| `write` | Publish to exchanges and perform certain write/binding operations requiring write access |
| `read` | Read/consume from queues and perform read operations requiring read access |

These permissions apply to **resource names**, not a security filter inspecting `tenantId` inside a JSON body. Binding operations check permissions on both source and destination resources; when granting permissions, verify publish, consume, and topology declaration use cases alike.

### 3.1. Dedicated Vhost + Dedicated User: The Baseline Option

Example provisioning steps once the two users are securely created:

```bash
rabbitmqctl add_vhost tenant_alpha
rabbitmqctl add_vhost tenant_beta

# Assume app_alpha and app_beta already have separate accounts/secrets.
# The three regexes are configure, write, and read respectively.
rabbitmqctl set_permissions -p tenant_alpha app_alpha \
  '^tenant\..*' '^tenant\..*' '^tenant\..*'
rabbitmqctl set_permissions -p tenant_beta app_beta \
  '^tenant\..*' '^tenant\..*' '^tenant\..*'

rabbitmqctl list_user_permissions app_alpha
rabbitmqctl list_user_permissions app_beta
```

`set_permissions` illustrates rules for resources prefixed with `tenant.`. The sample resources `tenant.events` and `tenant.requests` match this pattern. In deployment, let secret management/IaC pipelines create users, declare vhosts, and assign permissions; avoid passing real passwords directly on the command line or storing them in documentation.

A critical security rule is **never grant `app_alpha` permissions on `tenant_beta`**. If Alpha's username or secret leaks, anyone using those credentials must not automatically access Beta merely because both vhosts live on the same broker.

In production, many systems further separate:

- **Provisioning identity**: holds the `configure` permission needed to create exchanges, queues, and bindings.
- **Runtime identity**: holds only `write` or `read` permissions needed for publishing/consuming once topology is pre-provisioned.

If the application uses `RabbitAdmin` to auto-declare resources, the admin's credentials must have appropriate `configure` permissions. You cannot strip all declare rights from the runtime identity while expecting runtime `RabbitAdmin` to create exchanges/queues.

### 3.2. Multiple Users in the Same Vhost

You can also place Alpha and Beta in one vhost, separated by name:

```text
alpha.events, alpha.requests
beta.events,  beta.requests
```

And grant matching regexes per user. This helps when minimizing vhosts, yet is **harder to administer securely**:

- Broad `.*` grants can let an application accidentally access another tenant's resources.
- Shared queues/exchanges, the default exchange, bindings, and auto-topology tools must all be accounted for across all three permissions.
- Client-controlled resource names easily violate naming conventions or break permission regexes.
- A misconfiguration in a shared vhost can add a binding that misroutes traffic.

Do not treat queue-name prefixes as a security boundary if every service uses **a single over-privileged user**. When isolating tenants by permissions, dedicated vhosts paired with dedicated users are much easier to audit and operate.

### 3.3. Administrators Are a Separate Scope

RabbitMQ uses user tags and administrative permissions. A normal application does not need broker admin privileges just to send/receive messages. Administrative privileges should be scoped by role and controlled separately.

Never share the same admin credentials across all tenants. If one user holds permissions across multiple vhosts or overly broad admin tags, **vhosts cease to be an access boundary for that identity**.

## 4. When Do You Need a Dedicated Broker or Cluster?

When requirements go beyond routing isolation, consider **one dedicated RabbitMQ deployment per tenant**, or grouping tenants onto brokers/clusters with tailored operational policies.

| Model | Routing/permission isolation | Resource and incident isolation | Cost and complexity |
|---|---|---|---|
| Same vhost, multiple users and regexes | Relies on strict ACL hygiene | Very low | Minimal infrastructure; easy to misconfigure permissions |
| **Dedicated vhost + user per tenant** | Strong at namespace and permission level | Still shares broker/cluster resources | Must manage many vhosts, users, and connections |
| Multiple brokers/clusters, a few vhosts per tenant group | Strong if permissions are right | Better between independent groups | Extra operational, routing, and observability overhead |
| **Dedicated broker/cluster per tenant** | Very clear when infrastructure is separated | Strongest among these options | Higher cost for resources, backups, HA, and operations |

Note that a RabbitMQ **cluster** is not simply independent servers: nodes in one cluster share configuration and logical state. Pointing clients to two different nodes **of the same cluster** does not equal two completely isolated brokers/clusters. If strong failure and resource boundaries are the goal, consider independent deployments/clusters.

Situations that commonly justify separating brokers/clusters:

- One customer has outsized throughput, queue backlog, or storage demands.
- Separate SLOs, maintenance windows, deployment regions, or resource quotas are required.
- Operational incidents and RabbitMQ version upgrades must be isolated.
- Data policies, contracts, or security mandates require strong infrastructure boundaries.

Even a dedicated deployment still needs proper HA, backups, security, quotas, and delivery acknowledgments. A "dedicated broker" does not automatically turn delivery into exactly-once or eliminate application bugs.

## 5. Spring AMQP: Isolating with Multiple ConnectionFactory Beans

A typical Spring Boot app has one default `ConnectionFactory` and one `RabbitTemplate`. When serving multiple tenants across different vhosts or brokers, create **a separate `CachingConnectionFactory` per AMQP target**, then bind each `RabbitTemplate` and listener container factory to the matching connection factory.

The example below uses:

- Vhost `tenant_alpha`, user `app_alpha`.
- Vhost `tenant_beta`, user `app_beta`.
- The same names—exchange `tenant.events`, queue `tenant.requests`, routing key `created`—in **each vhost**.
- The same RabbitMQ host in this demo. Change one tenant's host/port when using separate brokers.

```mermaid
flowchart LR
    S[Spring Boot application] --> TA[alphaTemplate]
    S --> TB[betaTemplate]
    TA --> CFA[alphaConnectionFactory]
    TB --> CFB[betaConnectionFactory]
    CFA --> VA["tenant_alpha vhost"]
    CFB --> VB["tenant_beta vhost"]
    VA --> LA[alphaListenerFactory]
    VB --> LB[betaListenerFactory]
```

### 5.1. Dependencies and Configuration

With Gradle:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-amqp'
}
```

Example `application.yml`:

```yaml
app:
  amqp:
    alpha:
      host: localhost
      port: 5672
      virtual-host: tenant_alpha
      username: app_alpha
      password: ${AMQP_ALPHA_PASSWORD}
    beta:
      host: localhost
      port: 5672
      virtual-host: tenant_beta
      username: app_beta
      password: ${AMQP_BETA_PASSWORD}
```

Both environment variables must be supplied by a secret manager or equivalent mechanism. Never share `guest/guest` in multi-tenant production. If each tenant has its own broker, add TLS, certificate verification, timeouts, DNS, credentials, and connection settings matching each tenant's infrastructure.

### 5.2. Declaring Two ConnectionFactory and RabbitTemplate Beans

```java
import org.springframework.amqp.rabbit.connection.CachingConnectionFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class TenantConnectionConfig {

    @Bean("alphaConnectionFactory")
    public CachingConnectionFactory alphaConnectionFactory(
            @Value("${app.amqp.alpha.host}") String host,
            @Value("${app.amqp.alpha.port}") int port,
            @Value("${app.amqp.alpha.virtual-host}") String virtualHost,
            @Value("${app.amqp.alpha.username}") String username,
            @Value("${app.amqp.alpha.password}") String password) {
        return newFactory(host, port, virtualHost, username, password);
    }

    @Bean("betaConnectionFactory")
    public CachingConnectionFactory betaConnectionFactory(
            @Value("${app.amqp.beta.host}") String host,
            @Value("${app.amqp.beta.port}") int port,
            @Value("${app.amqp.beta.virtual-host}") String virtualHost,
            @Value("${app.amqp.beta.username}") String username,
            @Value("${app.amqp.beta.password}") String password) {
        return newFactory(host, port, virtualHost, username, password);
    }

    private static CachingConnectionFactory newFactory(
            String host, int port, String vhost,
            String username, String password) {
        CachingConnectionFactory factory =
                new CachingConnectionFactory(host, port);
        factory.setVirtualHost(vhost);
        factory.setUsername(username);
        factory.setPassword(password);
        return factory;
    }

    @Bean("alphaTemplate")
    public RabbitTemplate alphaTemplate(
            @Qualifier("alphaConnectionFactory") ConnectionFactory factory) {
        return new RabbitTemplate(factory);
    }

    @Bean("betaTemplate")
    public RabbitTemplate betaTemplate(
            @Qualifier("betaConnectionFactory") ConnectionFactory factory) {
        return new RabbitTemplate(factory);
    }
}
```

In this example, each template has a fixed connection factory and vhost. **Do not send Beta's requests using `alphaTemplate`** hoping a routing key or a `tenantId=beta` header will make RabbitMQ switch to Beta's vhost.

Once multiple `ConnectionFactory` and `RabbitTemplate` beans exist, other Spring Boot beans may fail to resolve a single default bean. Every injection point should use explicit `@Qualifier`; only add `@Primary` if the application genuinely defines and governs a default tenant. When manually constructing factories like this, configure connection timeouts, TLS, metrics, and publisher confirms on **each** factory as required rather than assuming `spring.rabbitmq.*` properties apply automatically.

### 5.3. RabbitAdmin Must Declare Topology in the Right Vhost

`RabbitAdmin` uses its connection factory to declare exchanges, queues, and bindings. If two admins both auto-declare every topology bean, resources can end up declared in the wrong vhost or duplicated unexpectedly.

One way to control this is enabling **explicit declarations only** on each admin and tagging each resource with its owning admin:

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitAdmin;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class TenantTopologyConfig {
    public static final String EXCHANGE = "tenant.events";
    public static final String QUEUE = "tenant.requests";
    public static final String ROUTING_KEY = "created";

    @Bean("alphaAdmin")
    public RabbitAdmin alphaAdmin(
            @Qualifier("alphaConnectionFactory") ConnectionFactory factory) {
        return admin(factory);
    }

    @Bean("betaAdmin")
    public RabbitAdmin betaAdmin(
            @Qualifier("betaConnectionFactory") ConnectionFactory factory) {
        return admin(factory);
    }

    private static RabbitAdmin admin(ConnectionFactory factory) {
        RabbitAdmin admin = new RabbitAdmin(factory);
        admin.setExplicitDeclarationsOnly(true);
        return admin;
    }

    @Bean("alphaTopology")
    public Declarables alphaTopology() {
        return topologyFor("alphaAdmin");
    }

    @Bean("betaTopology")
    public Declarables betaTopology() {
        return topologyFor("betaAdmin");
    }

    private static Declarables topologyFor(String adminName) {
        DirectExchange exchange = new DirectExchange(EXCHANGE);
        Queue queue = QueueBuilder.durable(QUEUE).build();
        Binding binding = BindingBuilder.bind(queue)
                .to(exchange).with(ROUTING_KEY);

        exchange.setAdminsThatShouldDeclare(adminName);
        queue.setAdminsThatShouldDeclare(adminName);
        binding.setAdminsThatShouldDeclare(adminName);

        return new Declarables(exchange, queue, binding);
    }
}
```

`setExplicitDeclarationsOnly(true)` tells the admin to declare only resources explicitly bound to it; `setAdminsThatShouldDeclare(...)` records declaration ownership. Thus, even though both topology sets have **identical RabbitMQ names**, each `RabbitAdmin` operates strictly inside its own vhost.

**Security note:** this example lets the app auto-declare topology, so the app user needs appropriate `configure` permissions. In production environments aiming to minimize runtime privileges, pre-create topology via pipeline/IaC with dedicated credentials; then adjust `RabbitAdmin`'s declaration strategy accordingly and give consumers/publishers more restricted credentials.

### 5.4. Two Independent Listener Container Factories

`@RabbitListener` selects its container factory by bean name. A container factory backed by a dedicated connection factory creates consumers inside the matching vhost:

```java
import org.springframework.amqp.rabbit.annotation.EnableRabbit;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableRabbit
public class TenantListenerConfig {

    @Bean("alphaListenerFactory")
    public SimpleRabbitListenerContainerFactory alphaListenerFactory(
            @Qualifier("alphaConnectionFactory") ConnectionFactory factory) {
        return listenerFactory(factory);
    }

    @Bean("betaListenerFactory")
    public SimpleRabbitListenerContainerFactory betaListenerFactory(
            @Qualifier("betaConnectionFactory") ConnectionFactory factory) {
        return listenerFactory(factory);
    }

    private static SimpleRabbitListenerContainerFactory listenerFactory(
            ConnectionFactory factory) {
        SimpleRabbitListenerContainerFactory result =
                new SimpleRabbitListenerContainerFactory();
        result.setConnectionFactory(factory);
        result.setConcurrentConsumers(2);
        result.setPrefetchCount(10);
        return result;
    }
}
```

Two listeners both subscribe to the queue name `tenant.requests`, yet **in two different vhosts**:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class TenantListeners {

    @RabbitListener(
            id = "alpha-orders",
            queues = TenantTopologyConfig.QUEUE,
            containerFactory = "alphaListenerFactory")
    public void processAlpha(String eventId) {
        // Validate and persist business state within tenant Alpha's scope.
        System.out.println("Alpha event: " + eventId);
    }

    @RabbitListener(
            id = "beta-orders",
            queues = TenantTopologyConfig.QUEUE,
            containerFactory = "betaListenerFactory")
    public void processBeta(String eventId) {
        // Validate and persist business state within tenant Beta's scope.
        System.out.println("Beta event: " + eventId);
    }
}
```

If these two methods used the **same** connection factory and the same physical queue, they would become competing consumers—meaning RabbitMQ would distribute messages across both methods. Using two vhost-specific factories makes them read from completely independent queues.

### 5.5. Selecting the Right Template on the Sending Side

Place tenant selection in an explicit layer based on **authenticated and authorized** tenant info—never trust an arbitrary `tenantId` string from a message body to switch credentials:

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
public class TenantEventPublisher {
    private final RabbitTemplate alphaTemplate;
    private final RabbitTemplate betaTemplate;

    public TenantEventPublisher(
            @Qualifier("alphaTemplate") RabbitTemplate alphaTemplate,
            @Qualifier("betaTemplate") RabbitTemplate betaTemplate) {
        this.alphaTemplate = alphaTemplate;
        this.betaTemplate = betaTemplate;
    }

    public void publishCreated(Tenant tenant, String eventId) {
        if (eventId == null || eventId.isBlank()) {
            throw new IllegalArgumentException("eventId is blank");
        }
        RabbitTemplate template = switch (tenant) {
            case ALPHA -> alphaTemplate;
            case BETA -> betaTemplate;
        };

        template.convertAndSend(
                TenantTopologyConfig.EXCHANGE,
                TenantTopologyConfig.ROUTING_KEY,
                eventId);
    }

    public enum Tenant { ALPHA, BETA }
}
```

For example, calling `publishCreated(Tenant.ALPHA, "evt-123")` sends to `tenant.events` in Alpha's vhost; `publishCreated(Tenant.BETA, "evt-456")` sends to the same-named exchange in Beta's vhost. The code receives a validated tenant from an authenticated business layer; the enum restricts destinations to registered tenants.

This example uses `SimpleMessageConverter` with a String payload. When sending JSON/DTOs, configure compatible converters on each tenant's template and listener, alongside schema versioning and error contracts.

## 6. Multiple Brokers: What Changes in Code?

From Spring AMQP's standpoint, **a vhost on the same broker and a vhost on a different broker are both selected via `ConnectionFactory`**. If Beta moves to an independent broker, update `host`/`port`, TLS, credentials, and `virtual-host` on `betaConnectionFactory`; Beta's template, admin, and listener factory continue referencing that bean.

However, moving to a separate broker introduces infrastructure work that code alone does not handle:

- Exchanges, queues, bindings, policies, users, and permissions must be provisioned on the target broker/cluster.
- Old and new queues do not automatically synchronize messages merely because they share a name.
- In-flight and unacked messages may need draining, cutover, or recovery procedures; business-state reconciliation is mandatory for critical workflows.
- Switching producers while messages are still arriving on the old broker can cause gaps or duplicates without a cutover plan.
- DLQs, publisher confirms, and replay procedures must be accounted for during migration.

Never build an "automatically try another broker when publish fails" mechanism for tenant data unless the standby broker is engineered to hold **the same topology, data, and state**. Ad-hoc failover to another broker can cause a tenant to lose track of messages or process duplicates.

## 7. Do Not Conflate AMQP Permissions with Business Identity

A RabbitMQ user authenticates **a connection**; it does not validate individual payload fields. A message containing:

```json
{
  "tenantId": "beta",
  "eventId": "evt-123",
  "orderId": "ORD-55"
}
```

does not mean the sender is authorized to act on Beta. If a message arrives over Alpha's connection or queue, Alpha's consumer must enforce the tenant contract—it must never blindly use `tenantId=beta` to update Beta's database.

Additional safeguards:

1. **Route by authenticated tenant:** the API/service layer verifies the allowed tenant before choosing a `RabbitTemplate`.
2. **Bind listeners explicitly to a tenant:** Alpha's listener executes only Alpha's logic and accesses only Alpha's data; never treat payload tenant fields as the sole authorization source.
3. **Tenant-scoped unique keys:** e.g., unique key `(tenant_id, event_id)` when multiple tenants share a database, preventing ID collisions and supporting idempotency.
4. **Treat headers purely as metadata:** `tenantId`, `correlationId`, or `messageId` headers help observability, not authentication proof.
5. **For sensitive data:** enforce TLS, secret management, permission audits, and appropriate retention policies.

A proper operational sequence:

```mermaid
sequenceDiagram
    participant U as Authenticated request
    participant S as Tenant routing service
    participant A as Alpha RabbitTemplate
    participant B as Beta RabbitTemplate
    participant RA as Alpha Vhost
    participant RB as Beta Vhost
    U->>S: Send event with specific tenant authority
    S->>S: Verify allowed tenant
    alt Tenant Alpha
        S->>A: publishCreated(ALPHA, eventId)
        A->>RA: basic.publish
    else Tenant Beta
        S->>B: publishCreated(BETA, eventId)
        B->>RB: basic.publish
    end
```

If an application serves thousands of tenants, pre-creating thousands of `CachingConnectionFactory` beans can exhaust connections, channels, listener threads, and memory. In that case, design lifecycle management, connection caps, and tenant-to-broker/vhost sharding strategies; never instantiate a new connection factory per HTTP request.

## 8. Publisher Confirms, ACKs, Retries, and Dead-Lettering per Tenant

Tenant isolation does not waive RabbitMQ's fundamental reliability rules.

| Stage | What to do |
|---|---|
| Publish | Enable publisher confirms on **the right connection factory**; use `CorrelationData` if tracking individual publishes |
| Routing | Verify exchanges/queues/bindings in **that exact vhost**; consider mandatory/returns to detect unroutable publishes |
| Consumer | Configure proper ACKs; only acknowledge after required processing finishes |
| Retry | Bound retries and backoff per tenant profile; distinguish message-processing errors from connection errors |
| Dead-letter | Create DLX/DLQ inside the tenant's vhost; messages never auto-route to another vhost's DLQ |
| Idempotency | Include tenant in business keys where needed; guard against repeated side effects after redeliveries or retries |
| Recovery | Each listener container has its own reconnect/backoff policy; one broker disconnecting must not make code misroute messages to another tenant |

When publisher confirms are enabled, remember that `RabbitTemplate.convertAndSend()` returning does not mean the broker or consumer finished processing. A confirm `ack` only confirms broker handling of the publish; consumer ACK and business commit are separate steps.

Even when Alpha and Beta have separate vhosts, both can still suffer from an overloaded shared broker. Enforce rate limits, quotas, or dedicated brokers when a tenant generates high volume; check limits of your RabbitMQ version and infrastructure.

## 9. Testing Permissions and Isolation in Practice

Do not test only two isolated Java methods. Test **against a real RabbitMQ broker**, covering both allowed and forbidden cases.

| Scenario | Expected outcome |
|---|---|
| Alpha publishes to `tenant.events` in `tenant_alpha` | Only Alpha's consumer receives the message |
| Beta publishes to the same exchange name in `tenant_beta` | Only Beta's consumer receives the message |
| Connecting with `app_alpha` to `tenant_beta` | Rejected unless Beta permissions were explicitly granted |
| Alpha user tries consuming Beta's queue over Alpha's connection | Cannot reach Beta's queue despite identical resource names |
| Runtime user lacks `configure` while app auto-declares queue | Declaration fails; requires proper permissions or separate provisioning |
| Beta's `containerFactory` mistakenly changed to Alpha | Integration test catches reading from wrong vhost or competing on queue |
| Two admins declare topology | Only the assigned admin declares in its corresponding vhost |
| Shared broker overloaded | Both tenants may be impacted; do not assume vhosts isolate physical resources |
| Independent Beta broker loses connection | Alpha continues running when Alpha's infrastructure is truly independent |
| Producer times out then retries | No duplicate side effects thanks to event ID/idempotency |
| Failed message lands in DLQ | Verify DLQ is in the right vhost and does not leak another customer's payload |

You can use the RabbitMQ Management UI/API and commands like `rabbitmqctl list_vhosts`, `rabbitmqctl list_permissions -p tenant_alpha`, and `rabbitmqctl list_user_permissions app_alpha` to verify. Metrics and queue listings must always be tagged with **vhost** or broker; queue name alone is ambiguous when two vhosts share resource names.

## 10. Multi-Tenant Observability and Operations

A system with many connections, listener containers, and vhosts must know **which tenant is failing** instead of relying on one application-wide metric:

- Broker/cluster endpoint, vhost, queue, consumer count, queue depth, and unacked count.
- Publish counts, publisher confirm `ack/nack`, returned messages, and publish latency per tenant.
- Listener throughput, retries, dead-letters, redeliveries, and processing error rates per tenant.
- Open connection/channel counts, pool/channel cache stats, and authentication/permission errors.
- Signs of one tenant consuming excessive memory, disk, or creating large backlogs.
- Recovery outcomes after broker restarts, credential rotations, and topology changes.

To keep monitoring scalable, control metric label cardinality when tenant counts are large; strip passwords, access tokens, and sensitive payloads from logs. Audit every permission change or tenant migration across brokers.

### Runbook When a Tenant Receives No Messages

1. Verify **the exact broker, vhost, and credentials** used by `RabbitTemplate`.
2. Confirm the exchange, queue, binding, and routing key inside **that same vhost**.
3. Check `@RabbitListener(containerFactory=...)` and the queue's consumer count.
4. Check `configure/write/read` permissions and declare/publish/consume errors.
5. Inspect publisher confirms/returns, queue ready/unacked counts, exceptions, and DLQ to locate where the message stopped.
6. If migrating brokers or recovering messages, reconcile event IDs and business state before replaying.

Never "fix" errors by granting `.*` across every vhost to all users: that hides configuration bugs while destroying permission isolation.

## 11. Choosing an Architecture Based on Requirements

| Context | Recommended design | Trade-offs |
|---|---|---|
| Few tenants, clear permissions, moderate load | **Dedicated vhost + user** in one broker/cluster | Shared resources; provisioning must be managed |
| A few tenants with high load or strict SLOs | Dedicated broker/cluster for those tenants | Higher cost, smaller blast radius |
| Many small tenants, tight resource budget | Group tenants by tier and enforce verified ACLs | Must evaluate risks of shared vhost/connections |
| Tenants requiring independent governance or storage | Dedicated deployment/cluster, credentials, and operations | Separate HA, backups, upgrades, and monitoring |
| One service reading from broker A and publishing to broker B | Two `ConnectionFactory` beans with separate templates/container factories | No cross-broker ACID transaction; requires outbox and idempotency if business rules demand |

### Self-Check Questions

1. Are two queues named `tenant.requests` in two different virtual hosts the same queue?
2. If you create two separate users yet grant both `.*` on the same vhost, what is the actual level of isolation?
3. Does a dedicated vhost stop tenant Beta from putting CPU or disk pressure on a shared broker?
4. In Spring AMQP, why must `RabbitTemplate`, `RabbitAdmin`, and `@RabbitListener` each be wired to the right `ConnectionFactory`?
5. Why should Alpha's `RabbitAdmin` not auto-declare Beta's topology?
6. If Beta moves to a new broker, do old queues and messages follow automatically? What must you check?
7. Why is a `tenantId` header inside a message insufficient to verify authorization to modify business data?

**Key takeaways:** **virtual hosts isolate namespaces, accounts and permissions isolate access, and dedicated brokers/clusters strengthen resource and incident isolation**. In Spring AMQP, each tenant target needs matching connection factory, template, listener factory, and topology configuration. Verify routing, least-privilege permissions, producer confirms, consumer ACKs, retries, dead-lettering, and idempotency per tenant so multi-client processing stays both secure and reliable.
