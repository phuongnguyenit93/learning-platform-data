# Controlling Auto-Declare, shouldDeclare, and Responsible Admins

In **Spring AMQP** (RabbitMQ integration via AMQP 0-9-1), creating **exchanges**, **queues**, and **bindings** can be declared via Spring beans and then automatically applied to RabbitMQ. This mechanism makes development environments convenient to spin up, yet when an application connects to multiple brokers, multiple virtual hosts, or shares resources managed by another service, **uncontrolled automatic declaration** can create resources in the wrong place or fail when declaration properties mismatch.

This lesson belongs to the **Resource Declarations** chapter, focusing on three questions:

1. **When** does Spring AMQP automatically declare resources on the broker? This is the responsibility of **RabbitAdmin** and the **auto-declare** mechanism.
2. **Which resources** are allowed to be auto-declared? This is the role of **Declarable.shouldDeclare()** and **setShouldDeclare(false)**.
3. **Which RabbitAdmin** is responsible for declaring a given resource? This is the role of **setAdminsThatShouldDeclare(...)** and **RabbitAdmin.setExplicitDeclarationsOnly(true)**.

These settings control RabbitMQ **topology**. They do not replace **RabbitTemplate** for sending messages, **@RabbitListener** for receiving messages, delivery confirmations, retries, dead-lettering, or account permissions granted by the broker.

## 1. Seeing the Resource Declaration Lifecycle Clearly

A Java bean of type **Queue** only describes the desired queue in the **ApplicationContext**; instantiating the bean does not guarantee the queue already exists in RabbitMQ. To turn that description into an actual resource, the application needs a suitable administrative component, typically **RabbitAdmin**.

~~~mermaid
flowchart TD
    A["Spring ApplicationContext"] --> B["Queue / Exchange / Binding<br/>or Declarables"]
    A --> C["RabbitAdmin"]
    B --> D{"Filter declarations"}
    C --> D
    D -->|"shouldDeclare = false"| X["Skip resource"]
    D -->|"Does not belong to this admin<br/>or strict mode with no owner"| Y["Skip for this admin"]
    D -->|"Conditions met"| E["ConnectionFactory<br/>of RabbitAdmin"]
    E --> F[("RabbitMQ broker<br/>corresponding vhost")]
    F --> G["Exchange, Queue, Binding<br/>declared"]
~~~

Typical sequence:

1. Spring creates **Exchange**, **Queue**, **Binding**, or **Declarables** beans.
2. **RabbitAdmin** collects declarations from the same ApplicationContext.
3. When a matching connection opens, the admin inspects each resource's declaration flag and designated admins.
4. Valid objects are sent as declaration commands to RabbitMQ through the **ConnectionFactory** used by that admin.
5. RabbitMQ creates new resources if missing, or verifies compatibility of existing resources.

With the common setup using **CachingConnectionFactory** in **CHANNEL** cache mode and RabbitAdmin auto-startup enabled, Spring AMQP performs declarations *lazily*: execution can begin when the first AMQP connection opens, and can repeat when the connection is restored. Therefore, **do not conclude solely from ApplicationContext startup completing that all queues already exist on the broker**.

**Example:** an application registers the **orders.created.queue** bean, yet the broker is unavailable or no connection has been established yet. The bean still exists in the JVM; the corresponding queue has not necessarily appeared in RabbitMQ Management.

### Distinguishing code declaration objects from broker resources

| In Spring | On RabbitMQ | Meaning |
| --- | --- | --- |
| **new Queue("orders.created")** | Queue **orders.created** | Bean describes properties; RabbitAdmin or another operation must declare it on the broker. |
| **new DirectExchange("orders.events")** | Exchange **orders.events** | An exchange in code does not create queues or bindings by itself. |
| **BindingBuilder.bind(...).to(...)** | Binding between exchange and queue | Requires target queue/exchange to exist and be declared properly. |
| **new Declarables(exchange, queue, binding)** | Trio of resources inspected by admin | A declaration group for RabbitAdmin to discover; not a message publish call. |
| **RabbitTemplate.convertAndSend(...)** | Message enters exchange | Sends a message; does not substitute for topology management. |
| **@RabbitListener(queues = "...")** | Consumer registers to listen on queue | Only names the queue to consume from; queue must exist or be declared via an appropriate mechanism. |

## 2. How Does Auto-Declare Work by Default?

**RabbitAdmin** implements the **AmqpAdmin** interface. It can automatically declare **Declarable** beans in the same ApplicationContext and also provides imperative APIs such as **declareExchange**, **declareQueue**, **declareBinding**, and **deleteQueue**.

In many Spring Boot projects using RabbitMQ AMQP 0-9-1 integration, auto-configuration creates **AmqpAdmin/RabbitAdmin** when conditions are met. The Boot property **spring.rabbitmq.dynamic** typically defaults to **true** and controls whether Boot automatically creates **AmqpAdmin**. If you configure custom admins or connection factories, inspect the actual beans in the context rather than assuming Boot always creates exactly one admin.

Example of an application with these beans:

~~~java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class BasicTopology {

    @Bean
    DirectExchange orderExchange() {
        return new DirectExchange("demo.orders.events", true, false);
    }

    @Bean
    Queue orderQueue() {
        return QueueBuilder.durable("demo.orders.email").build();
    }

    @Bean
    Binding orderBinding(Queue orderQueue, DirectExchange orderExchange) {
        return BindingBuilder.bind(orderQueue)
                .to(orderExchange)
                .with("order.created");
    }
}
~~~

If the ApplicationContext has an active **RabbitAdmin** and the application opens a connection successfully, the three beans can be used to create the exchange, queue, and binding on the broker. The example uses parameter names **orderQueue** and **orderExchange** for Spring resolution; in an application with multiple Queues/Exchanges, use **@Qualifier** to avoid selecting the wrong bean.

### Easily confused control switches

| Setting | Applies To | Purpose |
| --- | --- | --- |
| **spring.rabbitmq.dynamic=false** | Spring Boot auto-configuration | Does not auto-create **AmqpAdmin** via Boot's dynamic mechanism; does not forbid creating an admin manually. |
| **RabbitAdmin.setAutoStartup(false)** | One RabbitAdmin | Does not register that admin's auto-declaration on connection open; you can explicitly call **initialize()** or use the admin imperatively. |
| **queue.setShouldDeclare(false)** | One Queue | Excludes this queue from **auto-declaration** by admins. |
| **exchange.setShouldDeclare(false)** | One Exchange | Same for an exchange. |
| **binding.setShouldDeclare(false)** | One Binding | Same for a binding. |
| **setAdminsThatShouldDeclare(admin)** | Individual Declarable resource | Selects one or more admins permitted to auto-declare the resource. |
| **admin.setExplicitDeclarationsOnly(true)** | One RabbitAdmin | This admin only processes resources that **explicitly name** that admin. |
| **container.setAutoDeclare(false)** | Listener container | Disables the **listener container**'s behavior of asking an admin to redeclare missing queues at startup. |

**Note:** **RabbitAdmin**'s **autoStartup** flag and the **message listener container**'s **autoDeclare** flag are **two separate mechanisms**. Disabling one mechanism does not automatically stop every other mechanism from creating queues.

## 3. shouldDeclare: Excluding Individual Resources from Auto-Declaration

**Queue**, **Exchange**, and **Binding** implement **Declarable**. The interface provides **shouldDeclare()** so RabbitAdmin can decide whether to auto-declare the object. Standard implementation classes provide **setShouldDeclare(boolean)**.

Default:

~~~text
shouldDeclare() == true
~~~

If you want the application to **reference but not own creation** of a queue managed by another service or deployment pipeline:

~~~java
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class ExternallyManagedQueueConfig {

    @Bean
    Queue partnerOrdersQueue() {
        Queue queue = QueueBuilder.durable("partner.orders.inbound").build();
        queue.setShouldDeclare(false);
        return queue;
    }
}
~~~

Practical implications:

- **partnerOrdersQueue** remains a bean that can be injected, referenced by name, or used when configuring listeners.
- RabbitAdmin will **not auto-create** this queue when scanning declarable beans.
- **setShouldDeclare(false)** **does not delete** the queue if it already exists on the broker.
- **setShouldDeclare(false)** **does not grant permissions** to the AMQP user and **does not prevent** other code from directly calling the admin API or another system from creating the queue.
- If the responsible party has not created the queue yet, a listener pointing to that queue name may fail when trying to consume.

This fits when a service needs to **use existing resources** while a single system manages topology.

### Each component has its own flag

Suppose both the queue and exchange are created by an external system, yet the code still declares a binding:

~~~java
Queue queue = QueueBuilder.durable("partner.orders.inbound").build();
DirectExchange exchange = new DirectExchange("partner.orders.events");
Binding binding = BindingBuilder.bind(queue)
        .to(exchange)
        .with("order.created");

queue.setShouldDeclare(false);
exchange.setShouldDeclare(false);
// binding still has shouldDeclare=true if not adjusted!
~~~

RabbitAdmin may **still try to declare the binding** even though the other two objects are skipped. This succeeds only if the exchange and queue already exist and broker permissions allow creating bindings. If the entire topology is managed externally, consider:

~~~java
binding.setShouldDeclare(false);
~~~

**Rule:** control all of **Exchange + Queue + Binding**. Setting the flag on a queue **does not automatically propagate** to related bindings or exchanges.

## 4. Choosing Allowed Admins with setAdminsThatShouldDeclare

When multiple **RabbitAdmin** instances exist in the same ApplicationContext, those admins may use different **ConnectionFactory** beans pointing to different brokers or virtual hosts.

Without specifying responsible admins, by default **every RabbitAdmin** is allowed to consider declaring resources with **shouldDeclare=true**, provided the admin is active and does not have **explicitDeclarationsOnly=true**. With multiple brokers, this can accidentally create domain A's queues on broker B.

To assign ownership directly in the topology:

~~~java
Queue queue = QueueBuilder.durable("billing.orders.inbound").build();
queue.setAdminsThatShouldDeclare(billingAdmin);

DirectExchange exchange = new DirectExchange("billing.orders.events");
exchange.setAdminsThatShouldDeclare(billingAdmin);

Binding binding = BindingBuilder.bind(queue)
        .to(exchange)
        .with("order.created");
binding.setAdminsThatShouldDeclare(billingAdmin);
~~~

In this example, **billingAdmin** is an existing **RabbitAdmin** bean. During automatic scanning of Declarables, only the designated admin processes these declarations. If two admins need to take responsibility for the same definition, you can pass both:

~~~java
queue.setAdminsThatShouldDeclare(billingAdmin, backupBillingAdmin);
~~~

This makes sense when two admins genuinely need to declare resources at different targets; it **does not replicate messages from one broker to another**. Auto-declaring identically named queues on two brokers only creates **two independent queues**; it does not set up replication/federation.

### Relationship between bean name and resource name

You may have a **@Bean("billingQueue")** managing an actual queue named **billing.orders.inbound**. These two names serve different purposes:

- **Spring bean name:** used for injection, **@Qualifier** references, or identifying the object in ApplicationContext.
- **RabbitMQ queue name:** used in declare commands and when listeners/publishers actually talk to the broker.
- **Responsible admin:** one or more RabbitAdmin beans that the declarable links to via **setAdminsThatShouldDeclare**.

Do not assume RabbitAdmin knows who owns a resource just because bean and queue names share a prefix.

## 5. explicitDeclarationsOnly: Ignoring "Unowned" Resources by Default

**RabbitAdmin.setExplicitDeclarationsOnly(true)** is a per-admin policy: **only declare Declarables that explicitly named that admin** via **setAdminsThatShouldDeclare(...)**.

~~~java
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitAdmin;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class AdminConfig {

    @Bean("billingAdmin")
    RabbitAdmin billingAdmin(
            @Qualifier("billingConnectionFactory") ConnectionFactory connectionFactory) {

        RabbitAdmin admin = new RabbitAdmin(connectionFactory);
        admin.setExplicitDeclarationsOnly(true);
        return admin;
    }
}
~~~

This snippet assumes **billingConnectionFactory** is pre-defined with the appropriate broker/vhost and credentials.

With the configuration above:

- Resources with **shouldDeclare=true**, yet **no admin specified**, are **ignored by billingAdmin**.
- Resources calling **setAdminsThatShouldDeclare(billingAdmin)** with **shouldDeclare=true** will be auto-declared by this admin when connection conditions permit.
- Resources with **shouldDeclare=false** are still ignored, **even if** billingAdmin was assigned.
- If the context contains another admin with **explicitDeclarationsOnly=false**, that other admin **can still** declare unowned resources. Enabling strict mode on one admin alone is not enough to control the remaining admins.

### Decision matrix

Suppose there are two connected RabbitAdmins, **A** and **B**; **A.explicitDeclarationsOnly=true**, **B.explicitDeclarationsOnly=false**. Both have **autoStartup** enabled unless noted otherwise:

| shouldDeclare | adminsThatShouldDeclare | Does A auto-declare? | Does B auto-declare? | Explanation |
| --- | --- | --- | --- | --- |
| **true** | Unspecified | No | Yes | A accepts only explicitly assigned resources; B accepts unspecified declarations. |
| **true** | **A** | Yes | No | Resource belongs to A. |
| **true** | **B** | No | Yes | Resource belongs to B. |
| **true** | **A, B** | Yes | Yes | Both admins are specified. |
| **false** | Unspecified | No | No | Resource flag blocks all auto-declaration. |
| **false** | **A, B** | No | No | Assigning admins does not override **shouldDeclare=false**. |

If **B.explicitDeclarationsOnly=true** as well, the row with unspecified admin is ignored by **both A and B**. If either A or B sets **setAutoStartup(false)**, it does not automatically run the declaration pass on connection callback; the table above only describes **eligibility**, not guaranteed execution timing.

### When to use strict mode?

It suits multi-application or multi-broker systems where you want every resource to have **a clear owner**. This configuration makes topology reviews easier: a queue accidentally added to ApplicationContext without an assigned admin will not silently appear on brokers managed by strict-mode admins.

## 6. Complete Configuration Example for a Responsible Admin

Suppose an application receives order-creation events and owns the topology **demo.orders.events → demo.orders.email**. The same application needs to know about **partner.orders.inbound**, yet that queue is pre-created by a partner.

Assume Spring Boot has configured RabbitMQ (host, port, username, password, vhost), providing the **ConnectionFactory** bean and a compatible **spring-rabbit** library.

~~~java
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

@Configuration(proxyBeanMethods = false)
public class OwnedTopologyConfiguration {

    @Bean("ordersAdmin")
    RabbitAdmin ordersAdmin(ConnectionFactory connectionFactory) {
        RabbitAdmin admin = new RabbitAdmin(connectionFactory);
        admin.setExplicitDeclarationsOnly(true);
        return admin;
    }

    @Bean
    Declarables ownedOrderDeclarations(
            @Qualifier("ordersAdmin") RabbitAdmin ordersAdmin) {

        DirectExchange exchange =
                new DirectExchange("demo.orders.events", true, false);
        Queue queue = QueueBuilder.durable("demo.orders.email").build();
        Binding binding = BindingBuilder.bind(queue)
                .to(exchange)
                .with("order.created");

        exchange.setAdminsThatShouldDeclare(ordersAdmin);
        queue.setAdminsThatShouldDeclare(ordersAdmin);
        binding.setAdminsThatShouldDeclare(ordersAdmin);

        return new Declarables(exchange, queue, binding);
    }

    @Bean
    Queue partnerQueue() {
        Queue external = QueueBuilder.durable("partner.orders.inbound").build();
        external.setShouldDeclare(false);
        return external;
    }
}
~~~

In Spring Boot, once you define your own **RabbitAdmin** bean, auto-configuration usually does not create a second default admin if default bean conditions no longer match. Even so, **inspect all admins present** in ApplicationContext if using extra library or custom configurations.

Expected flow:

~~~mermaid
flowchart LR
    C["ApplicationContext"] -->|"ownedOrderDeclarations"| A["ordersAdmin<br/>explicitDeclarationsOnly=true"]
    A -->|"declare"| E["demo.orders.events"]
    A -->|"declare"| Q["demo.orders.email"]
    A -->|"declare"| B["Binding: order.created"]
    C -->|"partnerQueue<br/>shouldDeclare=false"| P["Do not auto-declare<br/>partner.orders.inbound"]
~~~

**Cross-check in RabbitMQ Management** after the application opens a connection:

| Resource | Expectation After Auto-Declare |
| --- | --- |
| Exchange **demo.orders.events** | Present, direct type, durable. |
| Queue **demo.orders.email** | Present, durable. |
| Binding key **order.created** | Present, connecting exchange to queue. |
| Queue **partner.orders.inbound** | Not created **by ordersAdmin**; if it already existed beforehand, it remains there. |

If publishing:

~~~java
rabbitTemplate.convertAndSend(
        "demo.orders.events",
        "order.created",
        "O-1001"
);
~~~

The message routes to **demo.orders.email** once the binding exists. This publish call **does not change** responsible admin configuration or the shouldDeclare flag.

### Option when another queue needs to be managed by the same admin

To add **demo.orders.audit** to the resource group owned by **ordersAdmin**, create the queue and its matching binding and assign the admin to **both objects** before placing them into **Declarables**. Do not create just the queue and forget the binding, or assign the admin only to the queue while forgetting the exchange and binding.

## 7. Multi-Broker Scenarios: Avoiding Misdirected Declarations

Suppose a service maintains two independent connections:

- **ordersConnectionFactory** points to the RabbitMQ serving orders.
- **auditConnectionFactory** points to the RabbitMQ serving the audit system.

Each ConnectionFactory must be configured separately with its broker's host, port, user, and vhost. The example below focuses on admin coordination; it assumes these two ConnectionFactory beans are already registered:

~~~java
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

@Configuration(proxyBeanMethods = false)
public class MultiBrokerDeclarations {

    @Bean("ordersAdmin")
    RabbitAdmin ordersAdmin(
            @Qualifier("ordersConnectionFactory") ConnectionFactory factory) {
        RabbitAdmin admin = new RabbitAdmin(factory);
        admin.setExplicitDeclarationsOnly(true);
        return admin;
    }

    @Bean("auditAdmin")
    RabbitAdmin auditAdmin(
            @Qualifier("auditConnectionFactory") ConnectionFactory factory) {
        RabbitAdmin admin = new RabbitAdmin(factory);
        admin.setExplicitDeclarationsOnly(true);
        return admin;
    }

    @Bean
    Declarables ordersDeclarations(
            @Qualifier("ordersAdmin") RabbitAdmin admin) {
        DirectExchange exchange =
                new DirectExchange("orders.events", true, false);
        Queue queue = QueueBuilder.durable("orders.notifications").build();
        Binding binding = BindingBuilder.bind(queue)
                .to(exchange).with("order.created");

        exchange.setAdminsThatShouldDeclare(admin);
        queue.setAdminsThatShouldDeclare(admin);
        binding.setAdminsThatShouldDeclare(admin);
        return new Declarables(exchange, queue, binding);
    }

    @Bean
    Declarables auditDeclarations(
            @Qualifier("auditAdmin") RabbitAdmin admin) {
        DirectExchange exchange =
                new DirectExchange("audit.events", true, false);
        Queue queue = QueueBuilder.durable("audit.log").build();
        Binding binding = BindingBuilder.bind(queue)
                .to(exchange).with("audit.recorded");

        exchange.setAdminsThatShouldDeclare(admin);
        queue.setAdminsThatShouldDeclare(admin);
        binding.setAdminsThatShouldDeclare(admin);
        return new Declarables(exchange, queue, binding);
    }
}
~~~

Expectation:

| Broker/vhost | Owning Admin | Resources Appearing After Auto-Declare |
| --- | --- | --- |
| Orders | **ordersAdmin** | **orders.events**, **orders.notifications**, binding **order.created** |
| Audit | **auditAdmin** | **audit.events**, **audit.log**, binding **audit.recorded** |

If another admin connects to the same or a different broker without **explicitDeclarationsOnly=true**, ensure all resources have **explicitly assigned admins**. The example above assigns the admin to each exchange, queue, and binding, avoiding cross-declaration during auto-declare passes by these admins.

### Do not forget consumers and publishers must also target the right broker

**setAdminsThatShouldDeclare(ordersAdmin)** only controls **who declares the topology**. It **does not automatically switch** RabbitTemplate or @RabbitListener to ordersConnectionFactory.

- **RabbitTemplate** sends messages through the template's own connection factory.
- **@RabbitListener** uses the selected listener container factory (default or via **containerFactory**), which must also point to the broker/vhost being consumed from.
- **RabbitAdmin** manages topology through the connection factory passed at instantiation.

If the admin points to the Orders broker while the listener container points to the Audit broker, the listener can still report **queue not found**, even though the queue was created properly on Orders. When building a multi-broker system, consistently pair **admin + connection factory + RabbitTemplate + listener container factory**.

Having identically named queues/exchanges on two brokers also **does not synchronize messages between brokers**. Passing events across brokers requires a dedicated integration solution, not merely enabling auto-declare.

## 8. Four Ways to Disable or Defer Auto-Declaration: Choosing the Right Layer

### Approach A: Disable Spring Boot's default AmqpAdmin creation

In projects using RabbitMQ auto-configuration that supports this property:

~~~yaml
spring:
  rabbitmq:
    dynamic: false
~~~

This controls **whether Boot auto-creates the AmqpAdmin bean**. If the ApplicationContext contains a **user-defined RabbitAdmin** bean, the setting above **does not remove or disable** that bean. Boot and starter versions can differ, so check the auto-configuration behavior of your active version.

Suitable when topology is managed by **Terraform, Helm, RabbitMQ definitions, infrastructure pipelines**, or a dedicated management service and the app only publishes/consumes.

### Approach B: Disable auto-startup on a specific admin

~~~java
@Bean
RabbitAdmin deferredAdmin(ConnectionFactory connectionFactory) {
    RabbitAdmin admin = new RabbitAdmin(connectionFactory);
    admin.setAutoStartup(false);
    return admin;
}
~~~

Then the admin does not register declaration callbacks on normal connection opens. You can explicitly call **initialize()** once the right moment is reached and a broker connection exists. Do not confuse with **RabbitAdmin.declareQueue(queue)**: that is an imperative admin command, not an automatic bean-scanning pass.

A listener container that redeclares missing queues may also interact with RabbitAdmin in some configurations. If the requirement is **never allow the application to create topology**, audit the admin, listener containers, and any direct admin API calls.

### Approach C: Block a specific resource

~~~java
Queue queue = QueueBuilder.durable("external.reports").build();
queue.setShouldDeclare(false);
~~~

When the application owns other queues while **external.reports** is externally managed, this keeps auto-declare active for application-owned resources.

### Approach D: Accept only explicitly assigned resources

~~~java
admin.setExplicitDeclarationsOnly(true);
queue.setAdminsThatShouldDeclare(admin);
~~~

This strictly controls **the relationship between resources and admins** without turning off declaration entirely.

## 9. Distinguishing RabbitAdmin.autoStartup and Listener Container autoDeclare

This is a common misinterpretation: seeing a listener recreate a queue at startup and concluding that **shouldDeclare** or **RabbitAdmin.autoStartup** was ignored. In reality, multiple trigger paths exist:

| Scenario | Potentially Involved Mechanism | What to Check |
| --- | --- | --- |
| First AMQP connection opens | **RabbitAdmin** auto-declares Declarable beans | Admin bean exists, **autoStartup**, **shouldDeclare**, owning admin, cache mode. |
| Broker loses connection then recovers | RabbitAdmin can redeclare topology after connection restores | Resource durable/auto-delete flags, whether admin config is still valid. |
| Listener container starts when one of its queues is missing | Listener container may ask **RabbitAdmin** to redeclare | Container **autoDeclare**, designated admin, and queue list. |
| Application calls **amqpAdmin.declareQueue(queue)** | **Imperative** admin call | Who calls the API, when it runs, whether queue-creation permissions exist. |
| Another service deploys topology | Tool/process outside Spring | RabbitMQ Management, logs/audit, and deployment service configuration. |

On a listener container, **autoDeclare** typically defaults to **true**; when it detects a missing queue at startup, it can ask RabbitAdmin to redeclare the relevant AMQP objects. To use this mechanism in a context with **multiple RabbitAdmins**, the listener container must be pointed to the appropriate admin per your Spring AMQP version's configuration. Recovery also depends on whether the listened queue exists and the listener container type; do not assume every missing queue is always recreated successfully.

**setShouldDeclare(false)** does not guarantee the application can consume a non-existent queue; it simply tells the admin **not to auto-create** that queue. If the listener starts before the queue exists on the broker, provision the topology onto the broker first or adjust startup ordering accordingly.

## 10. Real-World Mistakes When Controlling Declarations

### Mistake 1: PRECONDITION_FAILED due to mismatched properties

The broker already has a non-durable queue **orders.jobs**, while new code declares:

~~~java
Queue queue = QueueBuilder.durable("orders.jobs").build();
~~~

RabbitMQ does not allow redeclaring the same queue name with inequivalent properties; it can close the channel and return **PRECONDITION_FAILED**. **shouldDeclare=true** does not mean you can arbitrarily update an existing queue's properties.

Resolution: identify the topology owner, compare durable, auto-delete, arguments, and queue type. Design an appropriate change (such as creating a newly named queue and shifting traffic). Never automatically delete a queue containing data just to make the declare command succeed.

### Mistake 2: Assigning an admin to the queue but forgetting the binding

~~~java
queue.setAdminsThatShouldDeclare(ordersAdmin);
// binding and exchange not yet assigned to an admin
~~~

If the admin runs in strict mode, the queue gets declared while the exchange/binding may be skipped. When a publisher sends messages, the queue receives nothing due to the missing route. Assign ownership **across all three resource types**.

### Mistake 3: Calling setShouldDeclare(false) and expecting the queue to vanish

Declaration flags only affect **subsequent auto-declare** passes. They are not reconciliation tools to delete old resources; RabbitMQ retains existing queues until an explicit deletion or lifecycle policy runs.

### Mistake 4: Disabling RabbitAdmin auto-startup yet the queue still appears

The queue may be created by another admin, container recovery, or direct **declareQueue** calls. Check **all RabbitAdmin beans**, listener container configuration code, and external topology sources.

### Mistake 5: Having two brokers and accidentally declaring on both

If two admins both scan beans without **setAdminsThatShouldDeclare**, the same topology can be declared on both brokers. Apply **explicitDeclarationsOnly=true** to each admin and explicitly assign ownership to every resource.

### Mistake 6: Using ignoreDeclarationExceptions to hide topology errors

~~~java
admin.setIgnoreDeclarationExceptions(true);
~~~

This setting allows the admin to **log the error and continue** other declarations, yet it **does not fix** permission errors, incompatible configurations, or broken bindings. Use only with clear justification and active monitoring; when early detection of invalid topology is needed, keep fail/raise behavior intact.

### Mistake 7: Connecting to the wrong virtual host or lacking permissions

A queue in **/** and an identically named queue in **/orders** are two separate objects. RabbitAdmin uses the broker/vhost from its **ConnectionFactory**, not from the @Bean name. The AMQP account must have sufficient permissions to declare structures; **setAdminsThatShouldDeclare** is an application-side decision, not a RabbitMQ ACL grant mechanism.

## 11. Verifying with RabbitMQ Management and Logs

To verify this lab, use a local RabbitMQ instance and a connected Spring Boot application. Follow sequentially:

1. Ensure the broker does not already hold resources prefixed with **demo.orders.** used in the example, or pick a fresh set of names to avoid colliding with prior topologies.
2. Run **OwnedTopologyConfiguration** with **ordersAdmin** in strict mode and open a RabbitMQ connection via a publisher, listener, or configured API.
3. In RabbitMQ Management, inspect **Exchanges**, **Queues**, and **Bindings** to confirm the three admin-owned objects were created as expected.
4. Confirm **partner.orders.inbound** was not created simply because the **partnerQueue** bean exists with **shouldDeclare=false**. If the queue already existed, verify via logs or test in a clean environment rather than guessing from the queue name.
5. Temporarily remove the admin assignment on a test queue in a clean environment while keeping **explicitDeclarationsOnly=true**; confirm that queue is not created by the strict admin.
6. Re-assign the admin with **setAdminsThatShouldDeclare(ordersAdmin)**; safely open/trigger the connection or explicitly invoke **ordersAdmin.initialize()** to verify declaration.
7. If two brokers exist, inspect **each broker separately** to ensure topology appears in the exact intended location.

Observations should include:

| Inspection Source | Question to Answer |
| --- | --- |
| **Spring ApplicationContext / logs** | How many RabbitAdmins and ConnectionFactories exist? Which admin is active? |
| **RabbitMQ Management → Exchanges** | Is the exchange declared with the right type, durability, and vhost? |
| **RabbitMQ Management → Queues** | Which queues were created? Were any out-of-scope queues created by mistake? |
| **RabbitMQ Management → Bindings** | Does the binding have the right source, destination, and routing key? |
| **Broker logs / application logs** | Are there any NOT_FOUND, ACCESS_REFUSED, or PRECONDITION_FAILED errors? |
| **Publisher and consumer** | Once topology is valid, do messages enter the right exchange and reach the intended queue? |

**Do not use successful message sending to conclude the topology is declared properly.** An exchange may exist while a binding is missing, leaving messages unrouted. Publisher confirms also do not guarantee consumers finished processing; delivery quality requires verifying ack, retry, dead-letter, and idempotency per business needs.

## 12. Scenario Exercises

**Scenario A:** Queue **invoice.inbound** is already created by infrastructure; the application needs `@RabbitListener` yet must not create this queue. How do you configure it?

**Hint:** define the Queue bean or reference the queue by name, using **setShouldDeclare(false)** if the bean participates in auto-declare; ensure infrastructure creates the queue before the consumer starts.

**Scenario B:** An application has two admins: **adminA** and **adminB**, both with **explicitDeclarationsOnly=true**. Queue **q1** has **shouldDeclare=true** with no assigned admin. Queue **q2** is assigned **adminA**. Which admin creates each queue?

**Answer:** **q1** is not auto-declared by either admin during scanning; **q2** is auto-declared by **adminA** if that admin is active and connected successfully.

**Scenario C:** A queue is assigned **adminA**, yet has **setShouldDeclare(false)**. Does assigning an admin "re-enable" auto-declare?

**Answer:** No. **shouldDeclare=false** blocks auto-declaration of the resource.

**Scenario D:** You called **exchange.setShouldDeclare(false)**, yet a binding to that exchange is still declared by the admin. What should you watch out for?

**Answer:** Flags do not propagate across objects. The admin may still attempt to declare the binding and fail if the exchange does not exist yet. Decide declaration ownership for every part of the topology.

**Scenario E:** A strict-mode admin declared the queue correctly on the Orders broker, yet `@RabbitListener` still reports queue not found. What cause should you check first?

**Answer:** The listener container may be using a ConnectionFactory pointing to a different broker/vhost; next check the queue name, account permissions, connection state, and listener autoDeclare mechanism.

## 13. Checklist When Designing Production Topologies

| Question | Decision to Document Clearly |
| --- | --- |
| Who owns the queue, exchange, and binding? | Current app, another app, or infrastructure platform? |
| Which broker/vhost stores the resources? | The corresponding admin's ConnectionFactory. |
| Is auto-declare allowed? | **shouldDeclare** on each Declarable; autoStartup on RabbitAdmin. |
| Which admins are authorized to auto-declare? | **setAdminsThatShouldDeclare** for queues, exchanges, and bindings. |
| Should unowned declarations be blocked? | **explicitDeclarationsOnly=true** on admins requiring strict mode. |
| Can the listener recreate a missing queue? | Check listener container **autoDeclare** and selected admin. |
| What if declaration fails? | Review failure behavior, logs, **ignoreDeclarationExceptions**, and monitoring. |
| When changing topology holding existing data? | Plan migration; auto-declare does not arbitrarily alter existing queue/exchange properties. |

**Operational principle:** describe topology clearly in code; designate **one responsible owner** for declaring each resource; select the right admin/ConnectionFactory; verify actual broker resources before evaluating RabbitTemplate and @RabbitListener flows. This is the foundation for implementing subsequent parts of **Spring AMQP**: routing, publisher confirms, consumer acks, retries, dead-lettering, transactions, and reliable system observability.

### References

- [Spring AMQP – Configuring the Broker (Automatic and Conditional Declaration)](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html)
- [Spring AMQP – Message Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html)
- [Spring Boot – Common Application Properties (spring.rabbitmq.dynamic)](https://docs.spring.io/spring-boot/appendix/application-properties/)
