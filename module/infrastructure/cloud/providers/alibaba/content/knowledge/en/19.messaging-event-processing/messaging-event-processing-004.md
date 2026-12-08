# Private Endpoints, Authentication, and Broker Authorization on Alibaba Cloud

## 1. Context: A Private Broker Does Not Mean a Secure Broker

A learning platform running **Spring Boot on ECS, ACK, or SAE** emits an `AssignmentSubmitted` event when a learner submits an assignment. Consumers asynchronously handle grading, notifications, and analytics. The engineering team uses **ApsaraMQ for RocketMQ 5.x** or **ApsaraMQ for Kafka**, with event routing potentially connected to **EventBridge** and some queues via **Simple Message Queue (SMQ, formerly MNS)**.

Suppose a broker has a VPC endpoint, yet every application in the VPC can publish to the `grade-events` topic, or a shared credential has permission to read all topics. If one service is compromised, an attacker can emit fake grading events, read private data, flood messages to choke consumers, or drive up costs. A **private network** reduces exposure, but it does not replace **identity authentication, authorization, transport encryption, message validation, and auditing**.

This lesson belongs to the **Messaging and Event Processing** chapter of the **CLOUD_PROVIDERS_ALIBABA** module. The module guides you in designing and operating Alibaba Cloud applications across accounts/RAM, VPC/ECS/OSS/RDS, and container/serverless/event-driven workloads, with goals spanning security, scaling, monitoring, and cost management.

### 1.1. Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish **VPC/private endpoints**, public endpoints, PrivateLink, vSwitches, Security Groups, IP whitelists, and TLS.
2. Explain **authentication (AuthN)**, **authorization (AuthZ)**, and **encryption in transit** separately.
3. Differentiate the **RAM control plane** from **broker data-plane ACLs** in RocketMQ 5.x/Kafka; avoid misapplying permissions across versions.
4. Build a **least-privilege** model for producers and consumers by topic, consumer group, action, and network source.
5. Choose the right endpoint/protocol/port: RocketMQ gRPC 5.x and Kafka `PLAINTEXT`/`SASL_PLAINTEXT`/`SASL_SSL`.
6. Organize the credential lifecycle using a secret store, rotation, revocation, and auditing; never hard-code root accounts.
7. Verify **denied-by-default** behavior in a lab environment, including negative tests.
8. Understand RAM/signature characteristics of SMQ/MNS and EventBridge flows without treating them as Kafka broker ACLs.
9. Distinguish network/DNS/TLS/AuthN/AuthZ/business message errors and establish an investigation runbook.
10. Evaluate the impact on reliability, retries, consumer lag, PrivateLink cost, and sensitive data.

### 1.2. Scope and How to Read Examples

The focus is **ApsaraMQ for RocketMQ 5.x** and **ApsaraMQ for Kafka**. RocketMQ 4.x/ONS SDK, other Kafka instance editions, SMQ/MNS, and EventBridge are compared to prevent confusion. Consoles, editions, regions, SDKs, and entitlements may change: always retrieve endpoints, ports, ACL options, and policy constraints from **the actual instance you use**. All topic names, addresses, and usernames in the examples are **placeholders or synthetic data**.

## 2. Three Independent Defense Layers: Network, Identity, and Resource Permissions

~~~mermaid
flowchart LR
    APP["Spring Boot Producer / Consumer<br/>ECS · ACK · SAE"] --> NET{"VPC + Routes + SG<br/>IP whitelist"}
    NET --> TLS{"TLS / certificate<br/>transport protection"}
    TLS --> AUTH{"AuthN<br/>SASL / broker user"}
    AUTH --> ACL{"AuthZ<br/>Topic · Group · Action"}
    ACL --> BROKER[("ApsaraMQ Broker")]
    RAM["RAM Role / User"] --> CONTROL["Console / OpenAPI<br/>Create topic, ACL, manage instance"]
    CONTROL --> BROKER
    SM["Secrets Manager / secure injection"] -. "Credentials, rotation" .-> APP
    MON["CloudMonitor / application logs"] -. "Metrics, audit" .-> BROKER
~~~

Each condition must be verified separately:

| Layer | Question | Policy example | Cannot substitute for |
| --- | --- | --- | --- |
| Network reachability | Can the client open TCP/gRPC to the broker? | VPC-only, SG, IP whitelist | Username/password, ACL |
| Encryption | Are payloads/credentials protected in transit? | TLS, CA, hostname verification | AuthZ |
| Authentication (AuthN) | Who is the client? | RocketMQ ACL user, Kafka SASL user | Publish/subscribe permissions |
| Authorization (AuthZ) | What actions are allowed on which resources? | Producer topic WRITE, consumer topic+group READ | Network segmentation |
| Cloud management | Who can create/delete topics/instances and modify ACLs? | Custom RAM policy | SDK data-plane permissions (in 5.x) |
| Message trust | Is content from a valid caller trustworthy? | Schema validation, signatures, idempotency, business AuthZ | TLS and broker ACLs |
| Detection/recovery | Who accessed the system and how are errors handled? | Metrics, logs, tracing, incident runbook | Other preventive controls |

**Pragmatic Zero Trust model:** do not assume a client running inside a VPC automatically has permission to read all data. Never grant `*` on topics or groups to a service that only uses a single resource.

## 3. Choosing Private Endpoints, Public Endpoints, and Network Paths

### 3.1. Service Endpoints Are Not Management API Endpoints

**Broker endpoint / data-plane endpoint:** where producers and consumers connect to publish, subscribe, commit offsets, send heartbeats, fetch metadata, and so on.

**OpenAPI / control-plane endpoint:** where management SDKs or the console send calls to create instances/topics/groups, change policies, and read configurations. **These two endpoint types may have different hostnames, AuthN mechanisms, and RAM permissions.** Do not take an administrative API address such as `rocketmq-vpc.<region>.aliyuncs.com` and plug it into the RocketMQ gRPC SDK; that is not necessarily the broker data-plane endpoint.

### 3.2. Connection Path Selection Scenarios

| Where the producer/consumer runs | Preferred connection | What to verify |
| --- | --- | --- |
| ECS in the same VPC/region | Instance **VPC endpoint** | vSwitch/SG/route/DNS/ACL |
| ACK workers in the same VPC | VPC endpoint | Pod egress, node/pod source IP, network policy |
| SAE application in the same VPC | VPC endpoint | SAE vSwitch, SG, routing, credentials |
| On-premises with VPN/Express Connect/CEN | Private connection to VPC endpoint | Bidirectional routes, DNS resolver, CIDR overlaps |
| Workloads in another VPC | VPC peering/CEN/PrivateLink when supported by the product | Cross-VPC routing/DNS/fees, source IP seen by broker |
| Developer laptop outside the cloud | Restrict public endpoint; prefer VPN/jump service | Do not open to all Internet, ephemeral access, audit |
| Workload forced to use the Internet | Public endpoint with TLS/AuthN/ACL/IP allowlist | Internet egress fees, certificate, least privilege |

**A VPC endpoint does not automatically guarantee smooth cross-VPC requests.** A client in another VPC may fail to resolve the hostname properly or lack a reverse route; PrivateLink also requires product-supported endpoint services/zones. Verify according to the specific region/edition and network documentation.

### 3.3. RocketMQ 5.x VPC and Internet Endpoints

According to **Create RocketMQ resources** and **Manage instances** in 2026:

- A **VPC endpoint** is available for 5.x instances for use from a private network.
- A **Public endpoint** only appears when public access is enabled according to instance capabilities.
- Many 5.x gRPC instances use endpoints shaped like `<instance>-vpc.<region>.rmq.aliyuncs.com:8080`; **do not guess hostnames/ports**—always retrieve them from **Instance Details → TCP Endpoint**.
- **VPC ID/vSwitch** may be attributes that cannot be modified directly after instance creation, especially in serverless deployments; choosing the wrong VPC may require creating/migrating the instance.
- The private access model of some RocketMQ 5.x instances uses **Alibaba Cloud PrivateLink**, which can incur **separate charges** in addition to broker pricing.

A VPC endpoint is not proof that TLS or ACLs are enabled. Verify the protocol/SDK version, authentication mode, and source allowlist.

### 3.4. ApsaraMQ for Kafka Has Multiple Endpoints with Different Semantics

According to the **Kafka Endpoints and Protocols** page updated **2026-03-11**:

| Path | Endpoint | Common port | Kafka `security.protocol` | AuthN | TLS |
| --- | --- | ---: | --- | --- | --- |
| Default VPC | Default | 9092 | `PLAINTEXT` | No | No |
| VPC with SASL | SASL | 9094 | `SASL_PLAINTEXT` | SASL | No |
| VPC with both SASL/TLS | SSL | 9095 | `SASL_SSL` | SASL | Yes |
| Internet | SSL | 9093 | `SASL_SSL` | SASL | Yes |

**The ports above reflect the 2026 documentation mapping; not all four ports are open on every instance.** The SASL endpoint only works when ACL is enabled; the VPC TLS endpoint depends on configuration and edition. Read Endpoint Information and use **the exact matching hostname, port, and protocol**. By default, VPC `PLAINTEXT` has no client authentication even though it resides inside a private network.

**Do not conclude "a Kafka VPC endpoint is secure because nobody outside the VPC can read it."** Compromised workloads inside the same VPC can send messages if there is no data-plane ACL. Choose VPC `SASL_SSL` when both **SASL authentication and TLS encryption** are needed. `SASL_SSL` does not inherently imply mutual TLS (mTLS) client certificate authentication.

### 3.5. Kafka DNS and Advertised Brokers

A Kafka client opens a **bootstrap connection**, fetches metadata, and may then connect to **multiple broker endpoints**. Testing only a single bootstrap hostname/port over TCP is insufficient:

- DNS must resolve the broker names returned in metadata.
- Routes, SGs, and whitelists must allow connections to all endpoints the client actually uses.
- VPC/Internet hostnames must correspond to the client's location.
- Do not hard-code broker IPs or arbitrarily override DNS with private hosts entries.
- For clients over VPN or on-premises, confirm DNS forwarding and network paths to **all** advertised endpoints.
- Avoid letting Internet clients receive unreachable VPC-only broker addresses.

### 3.6. IP Whitelists and Security Groups Work Together

**Security Groups** control ingress/egress for ECS/ACK/SAE depending on topology; the **broker IP whitelist** determines permitted source IPs/CIDRs. RocketMQ 5.x documentation notes that whitelists apply to both VPC and Internet endpoints and may default to `0.0.0.0/0`. That **does not mean the instance is exposed to the public Internet** if no public endpoint or route exists, but it is a permissive setting that should be hardened.

With NAT/SNAT, Pod IPs and node IPs differ, so the broker may see the **post-NAT source IP** rather than the Pod CIDR you expect. Observe the actual network path before configuring the tightest possible allowlist so you do not accidentally lock out running applications.

### 3.7. RocketMQ 5.x Ports and Security Groups

The **Manage RocketMQ instances** documentation illustrates SG rules requiring TCP **8080 and 8081** in certain deployments. However, this is a requirement specific to the product guide/instance type, **not permission to open 8080/8081 to the entire VPC or Internet**. Only open the ports matching the actual endpoint/transport of your instance, from approved egress CIDRs, as required by the console.

## 4. RAM Control Plane Differs from Broker Data Plane

### 4.1. Two Identities in One System

A Spring Boot application may require:

1. A **RAM role** to call Alibaba Cloud OpenAPI (for example, authorized resource management, secret retrieval, or log shipping) governed by a Resource/Action policy.
2. A **broker credential** to send/receive messages over gRPC/SASL, governed by resource-level ACLs.

These two identities have separate lifecycles. **RAM is used to restrict who can create/delete topics or groups or manage instances; it cannot replace application ACLs in RocketMQ 5.x or Kafka.**

### 4.2. Control-Plane vs. Data-Plane Matrix

| Operation | Target | Primary control |
| --- | --- | --- |
| Create/Delete RocketMQ instance/topic/group via console/OpenAPI | Cloud resource | RAM policy |
| Update RocketMQ ACL user/whitelist via console | Instance config | RAM management permission + approval |
| RocketMQ 5.x producer sends messages to a topic | Broker data plane | Broker user authentication/ACL |
| RocketMQ 5.x consumer subscribes to a topic/group | Broker data plane | Broker topic/group ACL |
| Create Kafka topic, ACL user via console/API | Cloud resource | RAM + operator control |
| Kafka producer/consumer via SASL endpoint | Broker data plane | SASL user + Kafka ACL |
| Manage SMQ/MNS queue and send/receive | Service API | RAM/service auth/signature per API |
| Publish EventBridge event or manage rules | Event bus/OpenAPI | RAM/service identity + rule/target grants |

**Do not reuse the exact same JSON policy across all services**: RAM action names, resource ARNs, and conditions differ. When authoring production policies, take the action/resource schema from the **Alibaba Cloud RAM authorization reference for the exact service/edition**, test with a low-privilege identity, and then roll out.

### 4.3. RAM Least Privilege

Core principles:

- CI/CD deployers may only create/update resources in approved instances and regions.
- Platform operators have read access to metrics and logs; DELETE operations require approval and a separate role.
- Application data-plane identities only receive minimal Publish/Subscribe ACLs; do not grant console access to runtime workloads unless required.
- Secrets Manager identities may only read their own application's secret and cannot modify secrets belonging to other services.
- Never grant `AliyunRocketMQFullAccess` or `AliyunKafkaFullAccess` to all apps just to fix `AuthorizationException`.
- Use role-based temporary credentials when calling supported **Cloud APIs**, rather than long-lived AccessKeys.

### 4.4. RocketMQ 4.x Is Not the Same as 5.x

Some RocketMQ **4.x/ONS** documentation uses RAM/AccessKey pairs for sending and receiving messages. For **5.x broker user authentication**, 2026 documentation describes **instance username/password** or **ACL username/password**, while **RAM applies to console/OpenAPI**. Do not copy ONS TCP 1.x/4.x code that uses AccessKeys and assume it is valid for 5.x gRPC.

## 5. RocketMQ 5.x: Intelligent Authentication and Granular ACLs

### 5.1. Intelligent Authentication (Instance Credentials)

According to **User authentication** updated **2026-10-20**:

- When using **Intelligent Authentication**, the instance has a **username/password** for client authentication.
- This credential holds **full publish/subscribe permissions across all topics and groups** on the instance.
- By default, **Authentication-free in VPCs** is disabled; if enabled, connections through the VPC endpoint may proceed without credentials.
- Internet clients always require credentials in this mode.
- Intelligent Authentication and ACL-based authentication can coexist depending on client credentials.

**This default is convenient for getting started, not ideal when multiple microservices share an instance.** If the credential leaks, the blast radius spans every topic and group.

### 5.2. ACL-Based Authentication

For multi-team or multi-service environments:

1. Switch to or enable **ACL-based Authentication** if supported by the instance/console.
2. **Create an ACL User** per application or team.
3. Newly created users have **zero grants** by default.
4. Grant permissions on **TOPIC** or **GROUP** with **Publish/Subscribe** actions.
5. Exact match or pattern/prefix matching may be available depending on the console; **prefer exact resource names**.
6. Attach source IP/CIDR restrictions or Deny/Allow policies if supported.
7. **Deny precedence**: when both Allow and Deny apply to the same resource, Deny takes precedence.
8. Clients authenticate with the **ACL user's** username/password rather than the instance-wide credential.
9. Test both allowed actions and actions that must be denied.

According to documentation, the user authentication feature may **not be enabled by default on all instances**; if Access Control does not appear in the console, check entitlement or file a support ticket rather than assuming the broker is already ACL-protected.

### 5.3. Least-Privilege Permission Matrix for the Learning Platform

| Principal | TOPIC `assignment-submitted` | TOPIC `grade-computed` | GROUP `grading-worker` | GROUP `notification-worker` |
| --- | --- | --- | --- | --- |
| `submission-api` | **Publish** | No | No | No |
| `grading-worker` | **Subscribe** | **Publish** | **Subscribe** | No |
| `notification-worker` | No | **Subscribe** | No | **Subscribe** |
| `ops-readonly` | No | No | No | No |

**GROUP Subscribe** is generally required alongside **TOPIC Subscribe** for consumers, depending on the messaging model and actual ACL configuration. Operations permissions to read metrics or control-plane state should go through a separate RAM role; do not grant broker Subscribe merely to view dashboards.

A service that does not need to publish to multiple topics should not hold a `TOPIC=*` wildcard. Avoid sharing one ACL user between `submission-api` and `grading-worker`.

### 5.4. How to Configure in the RocketMQ 5.x Console

The **User authentication** documentation describes the workflow:

1. Open the **ApsaraMQ for RocketMQ Console** and select the right region and instance.
2. Open **Access Control**.
3. Go to **ACL User → Create ACL User**; create user `submission-api-pub` with a random secret meeting policy strength requirements.
4. Go to **ACL Permissions → Add Permissions**.
5. Select `TOPIC`, exact resource `assignment-submitted`, action `Publish`, decision `Allow`; add a Source IP restriction if needed.
6. Create `grading-worker-sub` and grant `TOPIC Subscribe` for the topic it needs to consume.
7. Grant `GROUP Subscribe` for group `grading-worker`.
8. Record the ACL and owner in a change ticket and store credentials in a secret store.
9. Verify negative tests before admitting real traffic.
10. Maintain a separate audited break-glass management path.

Labels and menus may vary by console and edition. **Do not bulk-import ACL policies from another environment without reviewing them**, as bulk overwrites can alter active permissions.

### 5.5. Wildcards and Deny

A rule like `topic_*` may match more topics than the team intends to expose. Risks include:

- A developer later adds `topic_sensitive`, which unintentionally matches the allowed prefix.
- A `*` rule on TOPIC or GROUP widens the blast radius.
- A Deny rule taking precedence causes an app to lose access despite having another Allow rule.
- Leaving the ACL source IP whitelist empty may allow connections from any IP at the ACL layer; network-layer restrictions are still required.

Align resource names with **environment/service boundaries** and prefer exact matching for sensitive workloads.

### 5.6. Do Not Treat Authentication-Free in VPCs as a Default Convenience

If VPC authentication-free mode is enabled, workloads can send and receive without presenting broker credentials along the configured path. This may fit tightly isolated infrastructure, but **it prevents distinguishing which app lost or abused access by credential**. When multiple applications or tenants share a broker, prefer per-user ACLs instead of disabling authentication to bypass SDK configuration errors.

### 5.7. Authentication Flow

~~~mermaid
sequenceDiagram
    participant APP as Spring Boot Producer
    participant NET as VPC route / whitelist
    participant BROKER as RocketMQ 5.x broker
    participant ACL as Broker ACL
    APP->>NET: TCP/gRPC to private endpoint
    NET->>BROKER: Forward if network allowed
    APP->>BROKER: Present ACL username/password
    BROKER->>ACL: Validate identity + Publish(topic)
    alt AuthN and AuthZ granted
        ACL-->>BROKER: Allow
        BROKER-->>APP: Send receipt / message ID
    else Invalid identity or missing grant
        ACL-->>BROKER: Deny
        BROKER-->>APP: Authentication/authorization error
    end
~~~

**Takeaway:** opening a socket does not mean a message can be sent. A send receipt only proves protocol-level broker acceptance, not that consumers have processed the business logic accurately.

## 6. RocketMQ 5.x Java SDK: Endpoints, Credentials, and TLS

### 6.1. Pick the SDK Matching Your Version

Alibaba Cloud's **Version guide** updated **2026-08-27** recommends:

| SDK | Artifact | Protocol | Best for |
| --- | --- | --- | --- |
| RocketMQ 5.x gRPC | `rocketmq-client-java` | gRPC v2 | **Preferred for new projects** |
| RocketMQ 5.x Remoting | `rocketmq-client` | Remoting | Compatibility with legacy apps |
| RocketMQ Spring Boot 5.x | `rocketmq-v5-client-spring-boot-starter` | gRPC | Spring Boot integration |
| RocketMQ ONS TCP/HTTP 4.x | Separate SDK | Older protocols | Only matching legacy systems |

Do not mix Spring Boot 5.x gRPC configuration with ONS 4.x snippets using RAM AccessKeys. Check Java version, SDK BOM/dependencies, and feature support before copying code.

### 6.2. Building a Client with Per-Application Credentials

The snippet below uses the **Apache RocketMQ 5.x gRPC SDK** (artifact `rocketmq-client-java`) and `StaticSessionCredentialsProvider` per official examples. This is a **Java main** example for lab use, not a pattern for hard-coding production credentials.

~~~java
import java.nio.charset.StandardCharsets;
import org.apache.rocketmq.client.apis.*;
import org.apache.rocketmq.client.apis.message.Message;
import org.apache.rocketmq.client.apis.producer.Producer;
import org.apache.rocketmq.client.apis.producer.SendReceipt;

public class PrivateRocketMqProducer {
    public static void main(String[] args) throws Exception {
        String endpoint = requireEnv("ROCKETMQ_ENDPOINT");
        String topic = requireEnv("ROCKETMQ_TOPIC");

        ClientConfigurationBuilder builder =
            ClientConfiguration.newBuilder().setEndpoints(endpoint);

        // ACL username/password are required for apps using ACL-based auth.
        String username = System.getenv("ROCKETMQ_USERNAME");
        String password = System.getenv("ROCKETMQ_PASSWORD");
        if (username != null && password != null &&
            !username.isBlank() && !password.isBlank()) {
            builder.setCredentialProvider(
                new StaticSessionCredentialsProvider(username, password));
        }

        ClientServiceProvider provider = ClientServiceProvider.loadService();
        ClientConfiguration config = builder.build();

        try (Producer producer = provider.newProducerBuilder()
                .setClientConfiguration(config)
                .setTopics(topic)
                .build()) {
            Message message = provider.newMessageBuilder()
                .setTopic(topic)
                .setKeys("lab-submission-101")
                .setBody("{\"eventId\":\"lab-101\"}"
                    .getBytes(StandardCharsets.UTF_8))
                .build();
            SendReceipt receipt = producer.send(message);
            System.out.println("Accepted messageId=" + receipt.getMessageId());
        }
    }

    private static String requireEnv(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing " + key);
        }
        return value;
    }
}
~~~

With a 5.x broker using **ACL-based Authentication**, the app must supply matching credentials and hold a `Publish` grant for the topic. Only omit credentials when **Authentication-free in VPCs** is intentionally enabled; never equate "VPC endpoint" with "authentication-free." For serverless or public endpoints, also check **namespace, minimum SDK version, and credential requirements** on the exact instance. Never put real learner PII in lab message bodies.

A Spring Boot application should manage a single `Producer` bean with a proper shutdown lifecycle and injected secrets rather than instantiating a new producer per HTTP request.

### 6.3. TLS

The 2026 **Message storage encryption / Client setup** documentation states that with **gRPC v2 Java**, TLS **is enabled by default**; newer SDK versions may allow `enableSsl(false)` depending on the release. **Never disable TLS just to bypass certificate errors** in production. Instead:

- Verify you selected the right VPC/gRPC endpoint and SDK.
- Check TLS hostname/SNI, CA trust, JDK truststore, TLS versions, and cipher suites.
- Do not replace the broker endpoint with a raw IP when the certificate is issued to a hostname.
- Ensure system clocks are accurate and no proxy interferes with the TCP path.
- Only adjust TLS configuration if permitted by both product documentation and security policy.

### 6.4. Keep Usernames and Passwords Out of Git and Logs

Approved secret sources include:

- KMS Secrets Manager with a scoped IAM/RAM role and proper runtime secret injection.
- ACK secret mounts or environment injection governed by organizational protection and rotation mechanisms.
- SAE application secret/encrypted environment settings where supported by the edition.
- ECS process environments managed by a secret agent rather than stored in public startup scripts.

Environment variables can still leak via logs, crash dumps, or privileged process/container inspection. Only use environment variables as **credential delivery in a lab**; production requires a proper secrets lifecycle, runtime ACLs, and regular rotation.

## 7. Kafka: SASL AuthN, ACL AuthZ, and TLS Across Endpoints

### 7.1. Do Not Conflate SASL, ACLs, and TLS

- **SASL** authenticates the client. Depending on endpoint/edition, the mechanism may be `PLAIN` or `SCRAM-SHA-256`.
- **ACLs** determine which operations an identity may perform on which resources.
- **TLS/SSL** encrypts the channel and authenticates the server; it does not grant topic permissions by itself.
- **VPC/SG/IP whitelists** restrict network reachability; they do not inspect SASL usernames.
- **RAM** governs Alibaba Cloud console/OpenAPI administrative access for Kafka.

When a client uses `SASL_PLAINTEXT`, it **is authenticated**, but traffic is **not TLS-encrypted**. For encryption inside a VPC, select a supported `SASL_SSL` endpoint, commonly port **9095** per 2026 docs.

### 7.2. ApsaraMQ for Kafka ACL Availability

According to **Enable an access control list** updated **2026-09-21**:

- **Professional Edition and Serverless Edition** support ACLs.
- **Standard Edition does not support ACLs** within the documented feature scope; do not assume topic-level SASL ACLs exist just because the instance sits in a VPC.
- Enabling ACLs can change the client connection path: the broker **requires the SASL endpoint** for ACL-protected data-plane access.
- The default SASL user holds broad permissions before ACLs are enabled; once ACLs are enabled, **those default permissions become invalid** according to the documentation.
- Enabling ACLs on a live instance serving traffic is a **security change requiring a migration plan**, not a toggle to flip without updating Kafka clients first.

Per **Enable an access control list** (updated 2026-09-21), enabling ACLs on an existing Kafka instance may transition it to the **Upgrading** state for roughly **30 minutes or longer on larger clusters**. This duration is indicative rather than guaranteed; wait for the `Running` state and verify SASL clients afterward.

If your edition lacks fine-grained ACLs, consider **upgrading editions or isolating instances** by business security boundary; **RAM FullAccess does not replace data-plane ACLs**.

### 7.3. Creating SASL Users and Grants

1. Use a Kafka **Professional/Serverless** instance that supports ACLs.
2. Open **Manage SASL Users** and create users for `submission-api`, `grading-worker`, and `notification-worker`.
3. Select the SASL mechanism supported by the client and endpoint.
4. Under **Manage SASL User Permissions → Grant Permission**, choose resource type/topic/group, exact match, and operation.
5. Review **source IP restrictions**, Allow/Deny rules, and wildcard grants.
6. For consumers, grant **READ topic** and **READ consumer group**.
7. For producers, grant **WRITE topic** plus required metadata/cluster permissions per SDK; for idempotent producers, check **IDEMPOTENT_WRITE on Cluster**.
8. Migrate applications to the SASL endpoint and verify both allowed and denied operations.
9. Provide a rollback/rotation window before revoking default credentials/users.
10. Record audit approval, owner, and access policy version.

Per Kafka ACL documentation, granting WRITE/READ/DELETE/ALTER **may implicitly include DESCRIBE** under service semantics; do not assume a client can list the entire cluster merely because it can READ one topic.

### 7.4. Kafka ACLs Go Beyond Simple "Read" and "Write"

| Resource type | Notable operations | Example |
| --- | --- | --- |
| Topic | READ, WRITE, DESCRIBE, CREATE, DELETE | Consumer only READs `grade-computed` |
| Group | READ | Consumer only uses `grading-worker` |
| Cluster | IDEMPOTENT_WRITE per SDK/version | Producer idempotence |
| Transactional ID | Permissions for transactional producer features | Exactly-once pipeline with transactional IDs |
| Prefix/wildcard resource | Matches multiple resources | Only use with clear scope and ownership |
| Source IP condition | Restricts ACL usage by source IP | Actual ECS/SAE egress CIDR |

**Consumers must have Group READ permission**; without it, they can encounter `GroupAuthorizationException` even when Topic READ is granted. Conversely, missing Topic READ causes `TopicAuthorizationException`.

**Producer idempotence:** 2026 Kafka ACL documentation states that with Kafka client 3.0+ and `enable.idempotence=true`, **IDEMPOTENT_WRITE** must be granted on the Cluster resource. However, **an idempotent producer does not guarantee exactly-once business processing** if consumer side effects in RDS or OSS run multiple times.

### 7.5. Per-Environment Kafka ACL Rules

~~~yaml
# Permission matrix specification, NOT a Kafka ACL CLI/API payload.
broker: "learning-kafka-staging"
principals:
  submission-api:
    authentication: "SASL SCRAM-SHA-256"
    topics:
      assignment-submitted: ["WRITE"]
    groups: []
    clusterPermissions: ["IDEMPOTENT_WRITE"]
  grading-worker:
    authentication: "SASL SCRAM-SHA-256"
    topics:
      assignment-submitted: ["READ"]
      grade-computed: ["WRITE"]
    groups:
      grading-worker: ["READ"]
    clusterPermissions: ["IDEMPOTENT_WRITE"]
  notification-worker:
    authentication: "SASL SCRAM-SHA-256"
    topics:
      grade-computed: ["READ"]
    groups:
      notification-worker: ["READ"]
    clusterPermissions: []
network:
  privateVPC: true
  tlsExpected: true
  internetEndpointEnabled: false
~~~

This matrix is a **policy design worksheet**, not a payload directly importable into the Kafka console. Verify DESCRIBE/cluster/transactional ID requirements and exact grants for your producer version and flow.

### 7.6. A Kafka Consumer Group Name Is Not a Harmless Arbitrary String

A service with Topic READ permission that uses Group `admin-audit` can disrupt another team's offsets and consumption if Group ACLs are missing. Assign dedicated groups scoped by workload, environment, and purpose:

~~~text
learning.staging.grading-worker
learning.staging.notification-worker

Do not use:
  "*"
  "production-admin-group" for every consumer
~~~

A group name is part of both the **authorization boundary** and consumer semantics; sharing a group across incompatible applications causes unintended partition rebalances and splits.

## 8. Java/Spring Boot Kafka Client with SASL_SSL

### 8.1. Configuring Spring Kafka for the Right Endpoint

For an ApsaraMQ for Kafka instance with ACLs enabled and a supported private SSL endpoint, for example:

~~~yaml
spring:
  kafka:
    bootstrap-servers: "${KAFKA_BOOTSTRAP}"
    properties:
      security.protocol: SASL_SSL
      sasl.mechanism: SCRAM-SHA-256
      # Never store sasl.jaas.config containing passwords directly in Git.
    producer:
      key-serializer: org.apache.kafka.common.serialization.StringSerializer
      value-serializer: org.apache.kafka.common.serialization.StringSerializer
      acks: all
      properties:
        enable.idempotence: true
    consumer:
      group-id: "learning.staging.grading-worker"
      auto-offset-reset: earliest
      key-deserializer: org.apache.kafka.common.serialization.StringDeserializer
      value-deserializer: org.apache.kafka.common.serialization.StringDeserializer
~~~

**Note that this YAML omits user/password and truststore settings, so it is not a complete runnable configuration.** In production, the SASL JAAS string is typically constructed at runtime via secret injection or Kafka client configuration, and the truststore/CA must match the broker/JVM certificates. Avoid putting `sasl.jaas.config` with passwords into version control or exception logs.

### 8.2. Configuring a Kafka Client with Java Properties

This example uses the **Apache Kafka Java client** to set SASL/SSL parameters per documentation. Use only in a **lab environment** with the proper dependencies imported:

~~~java
package com.example.learning.kafka;

import java.util.Properties;

public final class KafkaSecuritySettings {
    private KafkaSecuritySettings() {}

    public static Properties privateSaslSsl() {
        Properties p = new Properties();
        p.put("bootstrap.servers", required("KAFKA_BOOTSTRAP"));
        p.put("security.protocol", "SASL_SSL");
        p.put("sasl.mechanism", "SCRAM-SHA-256");

        String user = required("KAFKA_USERNAME");
        String password = required("KAFKA_PASSWORD");

        // For lab: construct JAAS at runtime, and NEVER log Properties.
        // In production, use a secret provider / JAAS integration.
        p.put("sasl.jaas.config",
            "org.apache.kafka.common.security.scram.ScramLoginModule " +
            "required username=\"" + escapeJaas(user) +
            "\" password=\"" + escapeJaas(password) + "\";");

        // Only specify a truststore if the broker CA is not trusted by the JVM by default.
        // p.put("ssl.truststore.location", required("KAFKA_TRUSTSTORE"));
        // p.put("ssl.truststore.password", required("KAFKA_TRUSTSTORE_PASSWORD"));

        return p;
    }

    private static String required(String name) {
        String val = System.getenv(name);
        if (val == null || val.isBlank()) {
            throw new IllegalArgumentException("Missing env " + name);
        }
        return val;
    }

    private static String escapeJaas(String v) {
        return v.replace("\\", "\\\\").replace("\"", "\\\"");
    }
}
~~~

This snippet illustrates client configuration and does not instantiate a producer or consumer itself. Before using **SASL PLAIN**, switch the login module to `PlainLoginModule` and use the matching user type/endpoint; you cannot keep `ScramLoginModule` and merely change the mechanism string.

In real applications, **secret rotation** generally requires recreating clients/connections to pick up new credentials depending on SDK capabilities; updating environment variables inside a running process usually **does not refresh** existing Kafka clients.

### 8.3. Simple Java Producer (Using the Properties Above)

~~~java
package com.example.learning.kafka;

import java.util.Properties;
import org.apache.kafka.clients.producer.KafkaProducer;
import org.apache.kafka.clients.producer.ProducerConfig;
import org.apache.kafka.clients.producer.ProducerRecord;
import org.apache.kafka.common.serialization.StringSerializer;

public final class SecureProducerLab {
    public static void main(String[] args) throws Exception {
        Properties p = KafkaSecuritySettings.privateSaslSsl();
        p.put(ProducerConfig.KEY_SERIALIZER_CLASS_CONFIG,
              StringSerializer.class.getName());
        p.put(ProducerConfig.VALUE_SERIALIZER_CLASS_CONFIG,
              StringSerializer.class.getName());
        p.put(ProducerConfig.ACKS_CONFIG, "all");
        p.put(ProducerConfig.ENABLE_IDEMPOTENCE_CONFIG, "true");

        String topic = System.getenv().getOrDefault(
            "KAFKA_TOPIC", "assignment-submitted-lab");

        try (KafkaProducer<String, String> producer = new KafkaProducer<>(p)) {
            ProducerRecord<String, String> record =
                new ProducerRecord<>(topic, "lab-event-101",
                    "{\"eventId\":\"lab-event-101\",\"kind\":\"SUBMITTED\"}");
            producer.send(record).get();
            producer.flush();
            System.out.println("Broker accepted lab message");
        }
    }
}
~~~

This **requires** appropriate Spring/Kafka dependencies plus Topic WRITE and IDEMPOTENT_WRITE permissions (where applicable); it does not yet handle business event deduplication or retry policy. For real messages carrying learner data, add schema validation, tenant authorization, and avoid logging full payloads.

### 8.4. Consumer with Topic READ + Group READ

~~~java
package com.example.learning.kafka;

import java.time.Duration;
import java.util.List;
import java.util.Properties;
import org.apache.kafka.clients.consumer.ConsumerConfig;
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.apache.kafka.clients.consumer.KafkaConsumer;
import org.apache.kafka.common.serialization.StringDeserializer;

public final class SecureConsumerLab {
    public static void main(String[] args) {
        Properties p = KafkaSecuritySettings.privateSaslSsl();
        p.put(ConsumerConfig.GROUP_ID_CONFIG,
              "learning.staging.grading-worker");
        p.put(ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
              StringDeserializer.class.getName());
        p.put(ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
              StringDeserializer.class.getName());
        p.put(ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG, "false");

        try (KafkaConsumer<String, String> consumer = new KafkaConsumer<>(p)) {
            consumer.subscribe(List.of("assignment-submitted-lab"));

            long deadline = System.nanoTime() +
                Duration.ofSeconds(30).toNanos(); // lab only
            while (System.nanoTime() < deadline) {
                for (ConsumerRecord<String, String> record :
                     consumer.poll(Duration.ofSeconds(1))) {
                    // DRY-RUN: do not execute business logic or write to RDS.
                    System.out.println("offset=" + record.offset());
                }
                // Lab commit after dry-run read succeeds.
                consumer.commitSync();
            }
        }
    }
}
~~~

**Do not copy this `commitSync` logic into production without examining the business transaction boundary.** Only commit offsets after side effects are safe and idempotent; committing before the DB transaction succeeds risks losing event processing. Crashing after writing to RDS but before committing means the event may be redelivered; use idempotency keys and unique constraints.

### 8.5. Configuring Truststore and TLS Verification

Steps:

1. Obtain the CA/truststore from the Kafka SSL endpoint documentation or an authoritative CA chain.
2. Store the truststore file with permissions readable only by the app user; never commit secrets.
3. Configure `ssl.truststore.location` and `ssl.truststore.password` when required.
4. Keep certificate hostname validation enabled; never disable `ssl.endpoint.identification.algorithm` by default.
5. Verify the TLS handshake from the Java runtime using the intended JDK and truststore.
6. Test that invalid certificates or hostname mismatches are rejected.
7. Rotate truststores/certificates on schedule and check long-lived pods.

`SASL_SSL` is **SASL user authentication over a TLS channel**; it does not automatically provide client mTLS certificates, end-to-end payload encryption at rest, or business message signatures.

## 9. Network Isolation Does Not Mean Broker Permissions Are Locked Down

### 9.1. Same-VPC Workloads Can Still Be Compromised

If a workload suffers from SSRF/RCE or a container leaks credentials, an attacker already has a network path to the broker. Apply:

- Service-specific broker credentials (never shared across an entire team).
- Exact-match, default-deny topic/group ACLs.
- Least-privilege SG egress and egress proxy/network policies where supported.
- Broker IP whitelists aligned with actual source addresses.
- TLS and broker certificate validation.
- Secret rotation/revocation without printing sensitive payloads.
- Separate production and non-production brokers or genuinely isolated namespaces.
- Client-level quotas, concurrency limits, and rate limits where available to curb floods.

### 9.2. Setting Ingress/Egress Rules by Responsibility Boundary

Example:

~~~text
ECS API (10.12.1.0/24)  -- TCP 9095 --> Kafka VPC SSL endpoint
ACK worker source SNAT  -- TCP 9095 --> Kafka VPC SSL endpoint

Do not:
  Allow inbound 0.0.0.0/0 on every port
  Allow egress ANY to the Internet when unnecessary
  Expose 9092 PLAINTEXT for "quick debugging"
~~~

CIDRs above are illustrative. **The IP observed by the broker may be a SNAT IP**, so whitelists must reflect verified network paths. On ACK, Kubernetes `NetworkPolicy` enforcement also depends on the CNI and controller; applying YAML that the plugin does not enforce provides no real protection.

### 9.3. Cross-VPC and Private Endpoints

For a producer in VPC A and a broker in VPC B:

~~~mermaid
flowchart LR
    APP["ECS / ACK in VPC A"] --> RTE["Route + DNS + SG"]
    RTE --> LINK["VPC peering / CEN<br/>or product-supported PrivateLink"]
    LINK --> EP["Private broker endpoint<br/>VPC B / service endpoint"]
    EP --> AUTH["TLS / SASL / Broker ACL"]
    AUTH --> BR[("ApsaraMQ broker")]
~~~

Verify:

- **Bidirectional** paths, including TCP responses and advertised broker metadata endpoints.
- DNS name resolution, which may return private addresses valid only in the source VPC.
- Non-overlapping CIDRs and product-supported peering/CEN/endpoint zones.
- Allowed source IPs after NAT or cross-VPC traversal.
- VPC traffic, PrivateLink, and egress charges.
- AuthN and ACL behavior remaining intact once cross-VPC routing works.

Do not use `curl https://broker-endpoint` to "test RocketMQ" if the broker speaks its own gRPC/TCP protocol; HTTP syntax is incompatible with the application protocol. A TCP connect test only verifies **network reachability**, not AuthN/AuthZ.

## 10. Comparing SMQ/MNS and EventBridge: Do Not Map Kafka ACLs onto API Services

### 10.1. Simple Message Queue (SMQ, Formerly MNS)

SMQ/MNS exposes **queue/topic APIs and endpoints**; authentication typically uses service API/RAM identity and request signatures depending on the SDK and access method. It is **not a Kafka broker SASL endpoint**.

- VPC endpoints are suited for internal workloads.
- The public endpoint can be **disabled or restricted via IP allowlists** depending on current feature and region availability.
- RAM policies govern actions on queues and topics, unlike Kafka broker ACLs.
- HTTP/HTTPS request signing, STS credentials, and SDK retries must follow MNS conventions.
- When consumers run on ECS, ACK, or SAE, use controlled identity/credential rotation.
- Queue visibility timeout, delivery retries, and DLQs affect delivery outcomes and are unrelated to Kafka Group READ.

SMQ **Access control** documentation updated **2026-09-21** describes **disabling the public endpoint** to allow VPC-only access or restricting public access to specific CIDRs. Check region and feature availability on your account, as older documentation pages may list a narrower set of supported regions.

### 10.2. EventBridge Is Not a RocketMQ/Kafka Broker

EventBridge provides **event buses, event sources, event rules, and event targets** to route events. Applications may use SDKs/OpenAPI or custom event sources:

- **RAM permissions** govern publishing events and managing buses/rules via Alibaba Cloud APIs.
- **Service-linked roles / service permissions** allow EventBridge to read sources or invoke targets in workflows.
- **HTTP webhook URLs** for custom HTTP event sources are entry points requiring authentication, source validation, rate limiting, and protection so URLs are never treated as public secrets.
- **EventBridge → MNS/RocketMQ/Function Compute/SAE** routes have their own identity and cross-service authorization flows.
- Never blame Kafka `SASL_PLAINTEXT` or `GroupAuthorizationException` for EventBridge `PutEvents` errors when the transport is OpenAPI.

### 10.3. One System Can Span Multiple Trust Boundaries

~~~mermaid
flowchart LR
    API["Spring Boot Submission API"] --> RMQ[("RocketMQ<br/>Topic: submitted")]
    RMQ --> W["Grading Worker"]
    W --> RDS[("RDS score table")]
    W --> EB["EventBridge custom bus"]
    EB --> MNS[("SMQ queue notification")]
    MNS --> N["Notification service"]
    API -. "Broker ACL Publish" .-> RMQ
    W -. "Broker ACL Subscribe/Publish" .-> RMQ
    W -. "EventBridge RAM/OpenAPI" .-> EB
    EB -. "Service role/target permission" .-> MNS
    N -. "MNS queue RAM/action" .-> MNS
~~~

**Each arrow has a distinct AuthN/AuthZ mechanism.** Never pass the same AccessKey or root broker password across the entire chain. During EventBridge fan-out, a single event reaching multiple targets also requires schema validation, tenant ACLs, and data minimization.

### 10.4. Mechanism Selection Table

| Service | Private access | Client identity | Fine-grained resource permission |
| --- | --- | --- | --- |
| RocketMQ 5.x | VPC endpoint, IP whitelist, optional PrivateLink | Intelligent user or ACL user | Broker TOPIC/GROUP Publish/Subscribe ACL |
| Kafka Professional/Serverless | VPC bootstrap/`SASL_SSL` | SASL PLAIN or SCRAM | Topic/Group/Cluster/Transactional ID ACL |
| Kafka Standard | VPC default and configured endpoints | Depends on endpoint; no ACL feature per docs | Isolate via instance/network/edition; RAM does not replace data-plane ACL |
| SMQ/MNS | VPC endpoint, public endpoint restriction | RAM/service API signature/credentials | RAM/service resource policies |
| EventBridge | Event API/event buses/endpoints per feature | RAM identity, linked roles, webhook security | Event bus/rule/target permissions, not broker topic/group ACL |

## 11. Secrets Lifecycle: Creation, Distribution, Rotation, and Revocation

### 11.1. Assign One Identity per Trust Boundary

Each broker principal needs an explicit inventory record:

~~~yaml
# Credential inventory worksheet, NOT an Alibaba Cloud SDK payload.
identity:
  name: "submission-api-rmq-publisher"
  owner: "learning-platform-team"
  environment: "production"
  broker: "rocketmq-prod"
  allowedNetwork: ["app-vpc-approved-cidrs"]
  resources:
    topics:
      assignment-submitted: ["Publish"]
    groups: {}
  secretReference: "secret://learning/production/rmq/submission-api"
  reviewCadence: "quarterly"
  rotationMethod: "dual-user rollout"
  revokeOnOwnerChange: true
~~~

The `secret://...` value is solely a **reference path notation**, not an actual API. Never record raw credentials in inventory sheets.

### 11.2. Rotation Without Downtime

**Prefer the dual-identity pattern** when the broker supports multiple users:

1. Create a **new ACL user** with grants matching the old user, without widening wildcards.
2. Publish the new secret through the secret manager.
3. Deploy staging clients with the new user and run positive/negative tests.
4. Perform a rolling restart/reload of production clients within a change window; monitor connection/auth failures.
5. Verify all producers and consumers have switched, including batch/cron/job workers.
6. Disable/revoke the old user.
7. Monitor stale connections, auth failures, retries, and lag.
8. Delete the old credential only after evidence, a rollback window, and approval.

**Changing a password in place** can disconnect live producers and consumers immediately. Never rotate broker credentials in a single step without a plan to update running applications.

### 11.3. Emergency Revocation

When a secret leaks:

- Isolate affected users, topics, groups, and CIDRs.
- Provision a replacement credential and distribute it to uncompromised workloads.
- **Disable the user or revoke grants** based on severity and SLOs.
- Cut off the public endpoint or tighten whitelists with incident owner approval if needed.
- Inspect message ingress, read topics, consumer offsets, lag, and logs.
- Check for event poisoning, replay, and potential data leakage.
- Rotate related secrets and roles; check for attacker persistence.
- Re-enable only after containment and acceptance tests pass.

According to RocketMQ 5.x documentation, **disabling or deleting an ACL user can disconnect clients using that credential immediately**; this is intentional during compromise containment, though it affects availability. Never quietly "restore the user" before investigating the root cause of the leak.

### 11.4. Rotating a RAM AccessKey Does Not Rotate a Broker Password

A Kafka application using a SASL user will not receive a new password when you rotate an EC2/ECS **RAM role**. Conversely, rotating a Kafka SASL user grants no new permissions to CI/CD calling OpenAPI.

Your inventory must explicitly track:

- Broker usernames and passwords.
- RAM users, roles, scopes, and temporary STS tokens.
- KMS Secrets Manager permissions.
- TLS certificates and CA chains.
- MNS/EventBridge API identities.
- Any webhook signing keys or tokens.
- The owner and revocation procedure for each credential type.

### 11.5. Never Leak Secrets Through Monitoring

- Do not log `sasl.jaas.config` or full Kafka `Properties`.
- Do not print RocketMQ instance credentials or ACL user passwords.
- Do not store raw message payloads containing PII in broad-access traces.
- Mask `Authorization` headers, tokens, and URLs containing query-string secrets.
- Enforce retention and least privilege on SLS, CloudMonitor, APM, and message traces.
- During incident triage, store only **redacted hashes or IDs** required for correlation.

## 12. Broker ACLs Do Not Replace Business Authorization or Event Validity

### 12.1. An Authorized Producer Can Still Send Bad Data

Once `submission-api` has Publish permission on `assignment-submitted`, the broker verifies its identity and topic name, yet **has no knowledge** of which learner is allowed to submit which assignment. Example event:

~~~json
{
  "eventId": "a4b85e64-f8f0-4d04-b741-8a1f70a02e8c",
  "eventType": "AssignmentSubmitted",
  "eventVersion": 1,
  "tenantId": "school-42",
  "studentId": "student-1001",
  "assignmentId": "assignment-101",
  "createdAt": "2026-11-29T05:00:00Z"
}
~~~

Broker ACLs do not verify:

- The HTTP caller's authorization for `assignmentId`/`tenantId`.
- Whether the event has a valid schema/version or an oversized payload.
- Whether the event duplicates an already succeeded processing run.
- Whether business state allows the transition.
- Whether personal data is minimized, encrypted, or access-controlled.

Therefore, Spring Security/business authorization on producers, consumer-side validation, idempotency, and schema registry/versioning remain mandatory.

### 12.2. At-Least-Once Delivery and Idempotency

~~~mermaid
sequenceDiagram
    participant A as Submission API
    participant B as RocketMQ / Kafka
    participant W as Grading worker
    participant DB as RDS
    A->>B: Publish eventId E1
    B->>W: Deliver E1
    W->>DB: Commit grade, mark E1 processed
    DB-->>W: Success
    Note over W,B: Worker crashes before ACK/offset commit
    B->>W: Redeliver E1
    W->>DB: Try process E1 again
    DB-->>W: Already processed; no duplicate grade
    W-->>B: ACK / commit offset
~~~

For a minimal event-processing system:

~~~sql
-- MySQL/RDS lab schema; run ONLY on a test database.
CREATE TABLE processed_event (
    consumer_name VARCHAR(100) NOT NULL,
    event_id VARCHAR(128) NOT NULL,
    processed_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (consumer_name, event_id)
);

CREATE TABLE student_grade (
    grade_id BIGINT NOT NULL PRIMARY KEY AUTO_INCREMENT,
    submission_id BIGINT NOT NULL,
    score DECIMAL(6,2) NOT NULL,
    CONSTRAINT uk_submission_grade UNIQUE (submission_id)
);
~~~

Claim `(consumer_name, event_id)` and write the grade **inside the same database transaction**; on a duplicate-key retry, inspect the current state to confirm safe acknowledgment. If side effects occur outside RDS (email/OSS/EventBridge), the SQL transaction **does not cover them automatically**; use transactional outbox or reconciliation.

Kafka producer idempotence prevents duplicate writes caused by producer retries **within the Kafka log for the supported feature scope**, and does not automatically ensure exactly-once business transactions in RDS.

### 12.3. Poison Messages and Dead-Letter Queues

- Configure retry counts and backoff; separate transient faults from permanent schema errors.
- Use a DLQ or quarantine topic where supported by the broker/edition; restrict access separately to operators or repair workers.
- Never allow every consumer to read or purge the entire DLQ.
- Assign an owner, retention, TTL, replay audit, and PII redaction.
- Never replay millions of events into RDS without a concurrency and backpressure budget.
- Alert when DLQ backlog grows and expected business state is not reached.

### 12.4. Topic/Group Naming Is Part of the Security Boundary

~~~text
Topics:
  prod.learning.submission.submitted.v1
  prod.learning.grading.computed.v1

Groups:
  prod.learning.grading-worker
  prod.learning.notification-worker

Never lump all applications into a topic or group named "*".
~~~

If Kafka ACLs use **Prefix Match**, creating a new topic under an allowed prefix can silently expand an older user's permissions. Review naming policies and permission grants whenever adding resources.

## 13. Monitoring Broker AuthN/AuthZ and Intrusion Signals

### 13.1. Multi-Layer Dashboard

| Layer | Metrics to observe | Purpose |
| --- | --- | --- |
| Network | DNS failures, TCP timeouts, connection resets | Routes/VPC/SG/whitelist |
| TLS | Handshake errors, certificate expiry | Trust/hostname |
| AuthN | SASL/credential failures, disabled users | Secret/identity |
| AuthZ | Topic/Group authorization exceptions | ACL/Deny/resource |
| Broker | Publish/consume OPS, throttling, storage | Capacity and abuse |
| Consumer | Lag, rebalance count, retries, DLQ | Downstream processing progress |
| Governance | ACL/RAM user/whitelist changes | Audit and drift |
| Security | Unexpected source IPs, unauthorized attempts | Credential leak |
| Business | Duplicate event rejects, processing errors | Business correctness |
| Cost | VPC/PrivateLink/Internet egress, log storage | FinOps |

Example key signal: a consumer hits `GroupAuthorizationException`, causing **lag to climb** even while broker CPU stays low and Topic READ is granted. Investigate the **group grant** before scaling broker capacity.

### 13.2. Sanitized Logs

~~~json
{
  "timestamp": "2026-11-29T05:00:00Z",
  "service": "grading-worker",
  "environment": "staging",
  "brokerType": "Kafka",
  "topic": "assignment-submitted-lab",
  "group": "grading-worker-lab",
  "action": "SUBSCRIBE",
  "result": "DENIED",
  "errorCategory": "GROUP_AUTHORIZATION",
  "correlationId": "lab-trace-001"
}
~~~

Never log broker passwords, `sasl.jaas.config`, STS tokens, full payloads containing PII, or private certificate keys. Auth failure logs are essential for troubleshooting, so never "fix" visibility by dumping entire `Properties` or headers.

### 13.3. Auditing Goes Beyond Enabling CloudMonitor

Changes that must be audited:

- Public access toggles, VPC endpoint/PrivateLink changes, whitelists, and SGs.
- RAM roles/policies and access to secret stores.
- Kafka SASL users, RocketMQ ACL users, permissions, and wildcard rules.
- Topic/group creation, deletion, and retention changes.
- Certificate rotation and password/user disabling or revocation.
- EventBridge custom bus, rule, and target authorizations.
- MNS queue policies and public endpoint access.

ActionTrail tracks certain **OpenAPI/control-plane operations**; do not assume it records every individual message publish or consume. Collect broker metrics, application traces, and policy audit trails according to what your product and edition support.

### 13.4. Sample SLOs

~~~text
Publish success rate          >= 99.9% / 15 minutes
Publish p99                   < 200 ms (hypothetical)
Unexpected AUTHORIZATION deny = 0 in steady state
Grading processing lag age    < 60 seconds
DLQ backlog                   = 0 or alert threshold
Secret rotation failures      = 0
Public exposure on private-only broker = 0
~~~

These targets are **hypothetical learning SLOs**, not Alibaba Cloud SLAs. A broker send receipt proves broker acceptance, **not that grading completed**.

## 14. Runbook for Separating Network, TLS, AuthN, AuthZ, and Business Errors

### 14.1. Diagnostic Flow

~~~mermaid
flowchart TD
    START["Producer/Consumer failed"] --> DNS{"DNS resolves private endpoint?"}
    DNS -->|"No"| N1["Fix endpoint/DNS/VPC"]
    DNS -->|"Yes"| TCP{"TCP reachable?"}
    TCP -->|"No"| N2["SG, route, broker IP whitelist, correct port"]
    TCP -->|"Yes"| TLS{"TLS handshake valid?"}
    TLS -->|"No"| N3["Protocol, certificate CA, hostname/SNI"]
    TLS -->|"Yes"| AUTH{"AuthN success?"}
    AUTH -->|"No"| N4["SASL/ACL credential, mechanism, rotated secret"]
    AUTH -->|"Yes"| ACL{"Topic/Group ACL grants?"}
    ACL -->|"No"| N5["Exact resource/action, Deny priority, group"]
    ACL -->|"Yes"| APP{"Consumed and processed?"}
    APP -->|"No"| N6["Subscription, lag, retry/DLQ, SDK"]
    APP -->|"Yes"| DONE["Verify business idempotency and data"]
~~~

### 14.2. Checking from the Actual Runtime

~~~bash
# Run ONLY on an authorized ECS/ACK/SAE lab node.
BROKER_HOST="<kafka-private-host-from-console>"
BROKER_PORT="9095"  # VPC SASL_SSL in this example

nslookup "$BROKER_HOST"
nc -vz "$BROKER_HOST" "$BROKER_PORT"

# TLS check; do not apply to a PLAINTEXT endpoint.
openssl s_client -connect "$BROKER_HOST:$BROKER_PORT" \
  -servername "$BROKER_HOST" -verify_return_error
~~~

TCP tests and TLS certificate tests **do not prove** SASL authentication or Topic/Group ACLs. In Kafka, check all broker hostnames returned in metadata rather than only one bootstrap endpoint.

### 14.3. Error Table

| Error / symptom | Common cause | Resolution |
| --- | --- | --- |
| DNS NXDOMAIN | Wrong private endpoint or DNS forwarding | Copy hostname directly from the console |
| Connection refused/timeout | Wrong port/VPC/SG/whitelist | Fix networking; do not change passwords |
| Kafka `SSLHandshakeException` | Wrong truststore/CA/hostname/protocol | Fix TLS config and cert validation |
| Kafka `SaslAuthenticationException` | Wrong username/password/mechanism | Check SASL user and secret version |
| Kafka `TopicAuthorizationException` | Missing topic READ/WRITE | Grant exact Topic ACL |
| Kafka `GroupAuthorizationException` | Missing Group READ | Grant Group READ to the right user |
| Kafka producer idempotence denied | Missing `IDEMPOTENT_WRITE` | Grant Cluster ACL per version |
| Bootstrap OK, message send times out | Advertised broker endpoints unreachable | Fix DNS + SGs to all brokers |
| RocketMQ unauthorized publish | Missing TOPIC Publish or Deny present | Review ACL user and resource |
| RocketMQ unauthorized subscribe | Missing TOPIC/GROUP Subscribe | Review ACL user and group |
| Some ACK Pods succeed, others blocked | Inconsistent source SNAT/IP | Inspect actual egress IP |
| Failures right after rotation | Client has not reloaded credentials | Rolling update; revoke old after verification |
| Message sent but not consumed | Wrong group/subscription/offset/lag | Check consumer metrics and traces |
| Message processed twice | Non-idempotent retry/ack/commit | Use RDS unique keys or outbox |
| Unexpected bill spike | Public egress/PrivateLink/retries/logs | Review billing itemization |

### 14.4. Reactions to Avoid

- Switching `SASL_SSL` to `PLAINTEXT` after seeing a handshake error.
- Disabling certificate validation instead of fixing CA or hostname issues.
- Opening `0.0.0.0/0` or all ports to "test quickly."
- Granting RAM FullAccess to cure Kafka `TopicAuthorizationException`.
- Granting wildcard TOPIC/GROUP permissions to all microservices.
- Sharing a full-privilege broker instance user between production and staging.
- Putting SASL JAAS strings with passwords into Git, SLS, or tickets.
- Testing `DELETE` on a production topic as a negative test.
- Revoking all credentials before deploying new clients (except emergency containment).
- Retrying publishes infinitely, inflating OPS and duplicate events.

## 15. Estimating Costs and Availability Impact of Private Networking

### 15.1. Cost Items to Forecast

| Item | Cost driver |
| --- | --- |
| RocketMQ instance | Edition, throughput/request units, message storage, retention per billing plan |
| Kafka instance | Edition, partitions/topics, storage, instance traffic per plan |
| PrivateLink | Private endpoint/processing traffic where used by the product |
| Public connectivity | Internet data transfer/endpoint capacity and security exposure |
| VPN/CEN/Express Connect | Cross-VPC and on-premises private network paths |
| TLS | Client/server CPU overhead and certificate lifecycle |
| Observability | CloudMonitor/SLS/ARMS ingestion and retention |
| Secret rotation | Secret storage/operations and rolling deployments |
| DLQ/retries/backlog | Extra operations, retention/storage, and compute |
| Multi-env/DR | Staging, prod, disaster recovery instances, and standby egress |

**Private does not mean free.** For RocketMQ 5.x private networking over Alibaba Cloud PrivateLink, billing can occur independently of the broker. Always check the exact **region, instance family, throughput model, and billing console** before choosing a network topology.

### 15.2. Throughput Across Multiple Consumer Groups

Assume synthetic numbers:

~~~text
Input rate                 = 8,000 messages/second
Average payload            = 2 KiB
Raw ingress                = 16,000 KiB/s ≈ 15.625 MiB/s

Three independent groups each receive all messages:
Raw total consume payload  ≈ 3 × 15.625 = 46.875 MiB/s
Aggregate raw transfer     ≈ 62.5 MiB/s
~~~

This excludes headers, RPC overhead, broker replication, retries, compression, message-count quantization, batch processing, and multi-AZ traffic/costs. **Do not convert raw MiB/s directly into a monthly price** without the product's actual billing formula.

### 15.3. Availability Risks of Private Endpoints

- Misconfigured DNS/routing can block all producers even while the broker stays `Running`.
- An overly narrow IP whitelist or missing ACK node IP can block a subset of traffic.
- Abruptly revoking a SASL user disconnects all consumers sharing that identity.
- Expired CAs/truststores break TLS handshakes simultaneously.
- A wildcard ACL Deny can inadvertently block every topic.
- Cross-VPC peering/CEN/PrivateLink becomes a dependency of the service SLO.

**Never fall back to public `PLAINTEXT`** as an HA workaround for an internal broker. Maintain an equally secure fallback approved by architecture and the incident owner.

### 15.4. Connection Optimization

- Producers/consumers should use SDK connection pooling/multiplexing; never open a new broker connection per REST call.
- Use batching and compression where appropriate, while verifying throughput and ordering impacts.
- Bound retries with exponential backoff so credential rotation does not trigger a retry storm.
- Upgrade SDKs, JDKs, and TLS ciphers ahead of certificate rollouts.
- Never set timeouts shorter than actual network/handshake latency, which causes continuous reconnect loops.
- Evaluate data residency and cross-region egress before relocating a broker across regions.

## 16. Lab A: RocketMQ 5.x VPC + ACL

### 16.1. Objective

On a **test RocketMQ 5.x instance** with a VPC endpoint and supported user authentication/ACL, create a producer that can only Publish and a consumer that can only Subscribe, then verify that all other operations **are denied**.

| Resource | Example |
| --- | --- |
| Region/VPC | Region supporting RocketMQ 5.x, dedicated lab VPC |
| Public access | Disabled |
| Instance | RocketMQ 5.x with ACL support |
| Topic | `assignment-submitted-lab`, Normal message |
| Group | `grading-worker-lab` |
| Producer ACL user | `lab-submission-pub` |
| Consumer ACL user | `lab-grading-sub` |
| Producer permissions | TOPIC exact Publish |
| Consumer permissions | TOPIC exact Subscribe + GROUP exact Subscribe |
| Test data | Synthetic `eventId`, no real learner data |
| Monitoring | App logs, send receipts, consumer group lag |
| Guardrails | Time/budget cap, approval, cleanup ticket |

### 16.2. Step A1 — Select the Right Endpoint and Test Networking

1. Create or reuse an approved test instance; select VPC/vSwitch/SG and disable public access.
2. Under **Instance Details → TCP Endpoint**, note the data-plane VPC hostname and port.
3. Verify DNS and TCP from an **ECS/ACK/SAE node in the same VPC**, not the administrative OpenAPI endpoint.
4. Confirm network whitelists/SGs against the actual source IP.
5. Check TLS mode and SDK version without disabling certificate validation.
6. Note PrivateLink costs if the instance uses that networking model.

### 16.3. Step A2 — Create ACL Users

1. Open **Access Control** after confirming the feature is enabled.
2. Create users `lab-submission-pub` and `lab-grading-sub` with distinct passwords.
3. Grant the producer **TOPIC=`assignment-submitted-lab` / Publish**.
4. Grant the consumer **TOPIC=`assignment-submitted-lab` / Subscribe** and **GROUP=`grading-worker-lab` / Subscribe**.
5. Do not grant `*` wildcards and do not use instance-wide Intelligent Authentication in this least-privilege lab.
6. Inject secrets via a protected lab environment; do not paste them into reports.
7. Capture a redacted grant list for review.

### 16.4. Step A3 — Positive Tests

- Run the RocketMQ 5.x gRPC Java producer from Section 6.2 using the publisher user.
- Verify the broker send receipt and message ID.
- Run a consumer on the matching group and topic using the authorized consumer user.
- Confirm the consumer receives the event and ACKs after successful handling.
- Never print raw credentials or sensitive payloads.
- Record timestamp, message ID, and SDK version.

### 16.5. Step A4 — Negative Tests

| Test | Principal | Operation | Expected |
| --- | --- | --- | --- |
| R1 | Publisher | Publish to allowed topic | ALLOW |
| R2 | Publisher | Publish to another topic | DENY |
| R3 | Publisher | Subscribe to allowed topic/group | DENY |
| R4 | Consumer | Subscribe to allowed topic/group | ALLOW |
| R5 | Consumer | Publish to allowed topic | DENY |
| R6 | Consumer | Subscribe to unauthorized group | DENY |
| R7 | Wrong password | Publish | AuthN failure |
| R8 | Valid user from disallowed IP | Connect | Network/ACL deny |
| R9 | Outside VPC without public endpoint | Connect | Network failure |
| R10 | Disabled user | Renew connection/send | AuthN failure |

A network timeout in R9 **does not prove** topic ACLs work; R2/R3/R5/R6 must run over an **allowed** network path to isolate AuthZ behavior.

### 16.6. Step A5 — Save Evidence

~~~yaml
# Lab report worksheet, NOT a RocketMQ config.
labA:
  networkEndpoint: "<redacted-vpc-endpoint>"
  sdk: "rocketmq-client-java"
  positive:
    publisherAllowed: "<measured>"
    consumerAllowed: "<measured>"
  negative:
    unauthorizedTopicDenied: "<measured>"
    unauthorizedGroupDenied: "<measured>"
    wrongPasswordDenied: "<measured>"
    externalNoPublicEndpointDenied: "<measured>"
  audit:
    credentialsLogged: false
    permissionsReviewed: "<reviewer>"
  cleanupApproved: false
~~~

Only mark tests as passed after running actual checks with matching logs/screenshots. Never assume `credentialsLogged=false` without inspecting the logs.

## 17. Lab B: Kafka VPC SASL_SSL + ACL

### 17.1. Prerequisites

Use a **test Kafka Professional/Serverless instance** supporting ACLs and a VPC `SASL_SSL` endpoint when enabled. Use `SCRAM-SHA-256` as the example mechanism; `PLAIN` may be chosen if policy and endpoint allow it over proper TLS.

| Resource | Example |
| --- | --- |
| Kafka endpoint | `<private-host>:9095` from Endpoint Information |
| `security.protocol` | `SASL_SSL` |
| `sasl.mechanism` | `SCRAM-SHA-256` |
| Producer topic | `assignment-submitted-lab` |
| Consumer topic | `assignment-submitted-lab` |
| Consumer group | `learning.staging.grading-worker` |
| Producer ACL | WRITE Topic + Cluster `IDEMPOTENT_WRITE` when needed |
| Consumer ACL | READ Topic + READ Group |
| Certificate | Validated CA/truststore |
| Network | Private VPC + allowlisted source IP |
| Guardrails | No production topics, budget cap |

### 17.2. Step B1 — Verify Endpoint

1. Enable ACLs per the edition's Kafka procedure, using a maintenance window if the instance already serves traffic.
2. Select the actual displayed **VPC `SASL_SSL` endpoint**, not the default `PLAINTEXT` endpoint.
3. Read port/hostname and client protocol; per 2026 documentation mapping, this is commonly **9095**.
4. Verify DNS, TCP, and the TLS certificate chain from an ECS/ACK/SAE lab host.
5. Verify all advertised brokers resolve and are reachable from the VPC.
6. Configure the CA/truststore per docs without disabling hostname verification.

### 17.3. Step B2 — Users and Grants

1. Create SASL users `lab-submission-pub` and `lab-grading-sub`.
2. Grant the producer WRITE on the topic, plus Cluster `IDEMPOTENT_WRITE` if `enable.idempotence=true`.
3. Grant the consumer READ on the topic and READ on the group.
4. Avoid default all-topic superusers or wildcard permissions.
5. Verify existing users and clients after changing the ACL mode.
6. Store secrets within the proper scope and set the group ID in the app.

### 17.4. Step B3 — Run Java Clients

- Run `SecureProducerLab` from Section 8.3 inside the VPC.
- Run `SecureConsumerLab` from Section 8.4 using the authorized group.
- Observe producer ACKs, consumer offsets, lag, and logs.
- With manual consumer commits, commit only after processing and verification.
- Verify no Kafka properties containing passwords are printed.

### 17.5. Step B4 — Negative Tests

| Test | Simulation | Expected |
| --- | --- | --- |
| K1 | Kafka `security.protocol=PLAINTEXT` to port 9095 | Protocol/TLS error |
| K2 | Wrong SASL password | `SaslAuthenticationException` |
| K3 | SASL user without Topic WRITE | `TopicAuthorizationException` |
| K4 | Consumer with Topic READ but missing Group READ | `GroupAuthorizationException` |
| K5 | Idempotent producer missing Cluster grant | Authorization error per SDK |
| K6 | SASL user attempting to read another topic | `TopicAuthorizationException` |
| K7 | Wrong SSL truststore/CA | `TLSHandshake`/PKIX error |
| K8 | Source IP not in allowlist | Network/ACL deny |
| K9 | Bootstrap reachable but one broker unreachable | Metadata/connect timeout |
| K10 | Kafka ACL disabled on lab VPC default endpoint | Demonstrates lack of broker AuthN risk; never use in production |

Never perform K10 by disabling ACLs on an instance shared with other services; provision a **separate** environment strictly to contrast security posture.

### 17.6. Step B5 — Evaluation Results

~~~yaml
labB:
  edition: "<Kafka Professional or Serverless>"
  endpointType: "VPC SSL"
  securityProtocol: "SASL_SSL"
  mechanism: "SCRAM-SHA-256"
  authorization:
    topicWritePositive: "<pass/fail>"
    topicReadPositive: "<pass/fail>"
    groupReadNegative: "<pass/fail>"
    otherTopicNegative: "<pass/fail>"
  transport:
    tlsCertificateVerified: "<pass/fail>"
    privateDnsVerified: "<pass/fail>"
  operations:
    lagMeasured: "<value>"
    clientErrorsCaptured: true
  cleanupApproved: false
~~~

Only record results after actually testing them; never prefill `pass`. If Standard Edition lacks ACL support, do not misinterpret `AliyunKafkaFullAccess` as a SASL topic-level permission.

## 18. Lab C: Broker → EventBridge → SMQ/MNS

### 18.1. Scenario

A `GradeComputed` event from the grading worker is forwarded through EventBridge to an SMQ/MNS queue for notifications. There are **at least three trust boundaries**:

1. Grading worker → RocketMQ/Kafka topic: broker ACL.
2. EventBridge custom event bus/source: IAM/RAM, source identity, rule/target permissions.
3. EventBridge → SMQ/MNS queue: service role/cross-service authorization and queue API policies per target capabilities.

### 18.2. Diagram

~~~mermaid
sequenceDiagram
    participant W as Grading worker
    participant B as Message Broker
    participant EB as EventBridge
    participant Q as SMQ Queue
    participant N as Notification worker
    W->>B: Publish grade-computed event via ACL
    B-->>W: Broker ACK
    EB->>B: Read event as authorized event source
    B-->>EB: Event
    EB->>EB: Match filter and authorized routing rule
    EB->>Q: Send queue message using service authorization
    Q->>N: Receive / pull by authorized consumer
    N->>N: Validate eventId, tenant, schema, deduplicate
    N->>Q: ACK/delete after processing
~~~

**The integration path depends on the exact provider and target supported in EventBridge.** Do not treat this diagram as an automatic API recipe valid in every region or instance type.

### 18.3. Safe Lab Steps

1. Provision test broker, test topics/groups, and worker principals with ACLs.
2. Provision an EventBridge custom event bus/source and rule in a supported region.
3. Provision a test SMQ queue with RAM/service permissions per docs.
4. Use an appropriate **service-linked role**/authorized identity for EventBridge to read the source and invoke the target; never embed root credentials in payloads.
5. Define an event pattern matching only `GradeComputed` with supported schema/versions.
6. Publish a synthetic event from the authorized worker.
7. Confirm EventBridge matched the rule, SMQ received the message, and the worker processed it idempotently.
8. Run negative tests: unauthorized producer is DENIED; non-matching events do not reach the queue; revoking target permission in the lab raises an alerted routing error.
9. Log by `correlationId` and `eventId` without real learner grades.
10. Restore test policies, stop/remove lab resources after approval, and verify billing.

### 18.4. Preventing "Confused Deputy"

A service holding broad permissions to call EventBridge or queues must not be tricked into routing events to another tenant's target:

- Restrict source event buses and target ARNs/resource scopes.
- Validate schema and tenant ID before publishing.
- Never take arbitrary destination topics/queues from untrusted client payloads.
- Restrict who can create or edit EventBridge rules.
- Audit rule changes and maintain an event target allowlist.
- Consumers must enforce tenant-level authorization and data protection independently.

### 18.5. Expected Verification Outcomes

| Check | Expected |
| --- | --- |
| Authorized broker ACL user sends event | Message accepted |
| Unauthorized broker ACL user | Send denied |
| Missing EventBridge source permission | Source delivery failure; event not silently marked succeeded |
| Rule matches event | Message routed to target queue |
| Rule does not match event | No target delivery |
| Wrong target service permission | Target delivery failure with alert/retry handling |
| SMQ consumer lacks permissions | Receive/delete denied |
| Duplicate delivered event | Idempotency rejects repeated business effect |

Verify retries, DLQ/dead-letter targets, and duplicate handling according to **each service's policy**, rather than assuming the entire chain is exactly-once.

## 19. Threat Modeling, Security Reviews, and Production Changes

### 19.1. Typical Attack Vectors

| Threat | Attack vector | Appropriate control |
| --- | --- | --- |
| Publicly exposed broker | Public endpoint + broad whitelist | VPC-only, approved IP whitelist, TLS |
| Leaked credentials | Committed/logged secret or shared password | Secret store, rotation, per-app ACL user |
| Lateral movement | An ECS/Pod in the VPC reaches another team's broker | Topic ACL, SG egress, network policy |
| Producer spoofing | Authorized service emits forged events | Business AuthZ, schema, producer ownership |
| Consumer exfiltration | ACL user granted Subscribe on too many topics | Topic/Group READ least privilege |
| Event poisoning | Authorized but compromised producer sends malicious payload | Schema validation, size limits, DLQ |
| Offset sabotage | Unauthorized group access disrupts consumption | Group ACLs and group naming |
| Resource destruction | Broad RAM role deletes topics/groups | Scoped RAM, approval, backups |
| Replay/duplicate | Retried events cause double grading/emails | Idempotency, outbox, dedupe keys |
| Cost abuse | Compromised producer floods messages | Rate quotas, alerts, per-service budgets |
| Data exposure via logs | Payloads/certs/passwords written to SLS | Redaction, retention, log ACLs |
| Cross-service confused deputy | Unrestricted EventBridge rule targets | Target resource allowlist/RAM scope |

### 19.2. Approving an Endpoint or ACL Change

Before any production change:

1. Confirm instance, region, edition, and exact broker protocol.
2. Snapshot existing endpoint, port, VPC, SG, and allowlist settings.
3. Export the current permission matrix and active principals.
4. Assess impact on publishers, consumers, group offsets, and secret lifecycles.
5. Create new grants under **least privilege** and test in staging.
6. Roll out client and secret updates progressively.
7. Revoke old grants only after observing healthy metrics.
8. Monitor auth failures, consumer lag, 5xx errors, and DLQ counts.
9. Prepare a rollback plan that never downgrades TLS or opens public endpoints.
10. Record change ticket, approvals, audit evidence, and costs.

During an active incident, **revoke immediately** for containment and accept availability impact as approved by the incident owner; dual-rollout applies to planned rotations, not as a blocker during incident response.

### 19.3. Rollback Runbook

| Change type | Rollback action | Constraint |
| --- | --- | --- |
| Wrong SG/whitelist | Restore previously approved CIDR/route | Never open to all IPs |
| Wrong Kafka SASL endpoint | Revert to verified endpoint matching TLS/ACL | Never fall back to production PLAINTEXT |
| Wrong Topic/Group ACL | Reapply prior scoped rules | Rolling client reconnects may still be required |
| Broken password rotation | Roll back secret **only if old user is uncompromised** | Never re-enable a compromised credential |
| Enabling Kafka ACLs | Fix clients/permissions per rollout plan | Disabling ACLs lowers security; requires approval |
| DNS/PrivateLink issue | Restore network config/private route | May incur added fees/propagation delay |
| EventBridge target permission | Restore scoped role/grant | Audit and replay failed events |
| Unauthorized event injection | Disable principal, quarantine, reconcile | Never delete uninvestigated business events blindly |

## 20. Common Misconceptions

**"Putting a broker inside a VPC is secure enough."** False. You still need identity, ACLs, TLS, and payload validation aligned with risk.

**"VPC endpoints and private API endpoints are the same."** No. Broker data-plane endpoints and OpenAPI management endpoints can have different hostnames, protocols, and identities.

**"RAM FullAccess fixes Kafka `GroupAuthorizationException`."** No. That error comes from a broker data-plane ACL on the consumer group.

**"RocketMQ 4.x and 5.x use the same credential model."** No. 4.x/ONS and 5.x gRPC have different authentication paths; do not copy AccessKeys from legacy samples.

**"A RocketMQ instance username only has permission for one topic."** Under Intelligent Authentication, the default credential may carry **full permissions across all instance topics and groups**.

**"Creating an ACL user grants default access automatically."** Newly created users can have zero grants; explicit TOPIC/GROUP grants are required.

**"Allow overrides Deny."** In RocketMQ ACLs, Deny takes precedence over Allow on the same resource per documentation.

**"Authentication-free in VPCs is mandatory."** No; it is typically disabled by default. Only consider it based on security architecture.

**"Opening a TCP socket proves broker authorization passes."** No. TCP, TLS, AuthN, and AuthZ are separate stages.

**"Kafka VPC port 9092 is protected by SASL."** Not per endpoint comparisons: default VPC port 9092 is `PLAINTEXT` without AuthN.

**"`SASL_PLAINTEXT` means traffic is encrypted."** No; SASL AuthN does not mean TLS encryption.

**"`SASL_SSL` means client mTLS certificates."** No; it is SASL over TLS, not mutual TLS by default.

**"Kafka Standard Edition supports the same ACLs as Professional."** 2026 docs state Standard Edition does not support the ACL feature.

**"Enabling Kafka ACLs leaves the default user unaffected."** Per docs, once ACLs are enabled, the default SASL user's permissions become invalid.

**"A Kafka consumer only needs Topic READ."** It also needs **Group READ** when ACLs are enabled.

**"An idempotent producer needs no cluster grants."** Relevant Kafka ACL versions can require `IDEMPOTENT_WRITE`.

**"If one Kafka bootstrap endpoint is reachable, the entire broker works."** Clients also connect to advertised brokers; DNS and SGs must allow all of them.

**"If TLS handshake fails, disable hostname verification."** No; fix the CA, hostname, or JDK TLS configuration.

**"Passwords in environment variables can never leak."** False. High-privilege runtime inspection, logs, processes, or debug dumps can expose them; use a proper secrets lifecycle.

**"Changing a RAM role rotates the Kafka SASL password."** No; those are completely separate identity stores.

**"Broker message ACK means the consumer finished grading."** No; ACK only proves protocol-level broker acceptance.

**"At-least-once delivery never produces duplicates."** False; handlers must be idempotent.

**"EventBridge uses Kafka Topic ACLs."** No; EventBridge uses its own buses, rules, targets, and IAM/service permissions.

**"SMQ/MNS receives queue messages using Kafka SASL users."** No; SMQ uses a service API/RAM/signature model.

**"PrivateLink is always free and has static IPs."** No. Pricing and endpoint lifecycle depend on the service.

**"Having ACLs removes the need to validate event content."** No. The broker authorizes message transmission, not business authorization.

## 21. Production Deployment Checklist

### 21.1. Endpoints, Networking, and TLS

- [ ] Identified exact product, instance edition, version, region, and SDK protocol.
- [ ] Using the **broker data-plane endpoint** from instance details, not the OpenAPI endpoint.
- [ ] **VPC-only** access enabled for internal workloads; public access disabled unless required.
- [ ] Network path to all broker endpoints and advertised addresses verified.
- [ ] VPC/vSwitch/routes, peering/CEN/PrivateLink, and DNS resolution verified.
- [ ] Security Groups/allowlists restricted to actual post-NAT source IPs/CIDRs.
- [ ] No unapproved wildcard public ingress rules exist.
- [ ] Correct Kafka port (9092/9094/9095/9093) selected for the actual configuration.
- [ ] Kafka VPC `SASL_SSL` chosen where both AuthN and TLS are required and supported.
- [ ] RocketMQ Java 5.x gRPC SDK version verified with TLS active.
- [ ] TLS CA/truststore and hostname verification left enabled.
- [ ] Alerts configured for certificate expiry, DNS/connection errors, and PrivateLink dependencies.

### 21.2. Identity, ACLs, and Secrets

- [ ] RAM control plane separated from broker data-plane rights.
- [ ] Each producer/consumer service has dedicated credentials and an owner.
- [ ] RocketMQ ACL topic Publish/Subscribe and group Subscribe properly scoped.
- [ ] Kafka SASL Topic WRITE/READ, Group READ, and Cluster `IDEMPOTENT_WRITE` granted as needed.
- [ ] Default instance credentials and wildcard grants avoided as standing practice.
- [ ] Deny/Allow precedence, prefix matching, and ACL source IPs reviewed.
- [ ] Newly created users granted only required permissions, never instance-wide access by mistake.
- [ ] Secrets stored in an appropriate store, never hard-coded in Git or logs.
- [ ] Rotation/revocation runbook, client reload/restart plan, and periodic access reviews exist.
- [ ] Emergency revocation process includes notifications and consumer lag/data risk assessment.
- [ ] MNS/EventBridge IAM and service authorizations configured per hop.
- [ ] Audit trails capture change approvals, resource owners, and timestamps.

### 21.3. Reliability, Monitoring, and Cost

- [ ] Message schemas/versions, tenant authorization, and payload sizes validated.
- [ ] Producer publish retries bounded to prevent retry storms.
- [ ] Consumer ACK/commits occur only after safe business processing.
- [ ] Idempotency keys and transactional outbox/reconciliation implemented where needed.
- [ ] DLQ/quarantine access controls, retention, and replay audits in place.
- [ ] Monitoring tracks AuthN failures, AuthZ failures, producer errors, consumer lag, and DLQ counts.
- [ ] Logs redacted so passwords, SASL configs, and PII never appear.
- [ ] Positive and negative tests executed from the actual VPC and principals.
- [ ] Capacity budgeted for retries, fan-out consumer groups, and network throughput.
- [ ] PrivateLink, Internet, VPN, and monitoring fees reviewed.
- [ ] DR and rollback plans never rely on bypassing TLS or ACLs.
- [ ] Lab resource cleanup approved without affecting production.

## 22. Self-Assessment Questions

1. Why is a VPC endpoint insufficient on its own to secure a broker?
2. Distinguish AuthN, AuthZ, and TLS.
3. Why is a broker endpoint different from an OpenAPI endpoint?
4. How do RAM policies differ from RocketMQ 5.x ACLs?
5. How do RocketMQ 4.x AccessKeys differ from 5.x usernames/passwords?
6. What drawback does Intelligent Authentication have when multiple services share an instance?
7. Why might a newly created ACL user fail to publish or subscribe?
8. In RocketMQ, what action does a producer need and which resource types does a consumer need?
9. How are conflicting Deny and Allow rules resolved on the same resource?
10. What convenience and risks come with Authentication-free in VPCs?
11. How do Kafka ports 9092, 9094, 9095, and 9093 differ in security?
12. Does `SASL_PLAINTEXT` encrypt traffic?
13. Does `SASL_SSL` automatically turn client identity into an mTLS certificate identity?
14. Why shouldn't Kafka Standard Edition be evaluated under the same ACL requirements as Professional/Serverless?
15. Why can a Kafka consumer with Topic READ still hit `GroupAuthorizationException`?
16. What permission might an idempotent Kafka producer require?
17. Why can a Kafka client bootstrap successfully yet still time out on publish?
18. Where should TLS certificate errors be fixed, and what workaround must be avoided?
19. How should secret rotation be structured to minimize downtime?
20. How can revoking a user impact consumer lag?
21. Why doesn't a message broker ACL guarantee business-valid events?
22. What risk does at-least-once delivery create for grading?
23. What identity mechanisms do SMQ/MNS and EventBridge use instead of Kafka SASL?
24. Why can PrivateLink increase private messaging costs?
25. Does a negative test failing at the network layer prove topic ACLs are correct?
26. Which metrics indicate that a security change broke a service?
27. When should permissions be scoped separately between topics and consumer groups?
28. What risk do wildcard/prefix ACLs pose when new topics are added?
29. During a credential-leak incident, what takes priority over standard planned rotation?
30. What evidence is required before concluding a private endpoint and broker ACL setup are secure?

**Hints:** (1) Lateral movement and compromised workloads remain. (2) Identity, allowed actions, encrypted channel. (3) Different protocols, identities, and purposes. (4) Cloud management vs. data-plane send/receive. (5) Different versions and credential models. (6) Overly broad instance-wide credential. (7) Zero grants initially. (8) Publish on TOPIC; Subscribe on TOPIC/GROUP. (9) Deny takes precedence. (10) Easy connectivity, harder client attribution. (11) VPC no-auth/no-TLS, VPC SASL no-TLS, VPC SASL_SSL, Internet SASL_SSL. (12) No. (13) No. (14) Standard lacks ACL support. (15) Missing Group READ. (16) `IDEMPOTENT_WRITE`. (17) Advertised broker unreachable. (18) CA/hostname/truststore; never disable verification. (19) Dual user, deploy, verify, revoke old. (20) Disconnections and backlog. (21) Unaware of tenant/business semantics. (22) Duplicate side effects. (23) RAM/service authorization/signatures. (24) Endpoint/processing fees. (25) No. (26) AuthN/AuthZ errors, lag, p99, 5xx, DLQ. (27) Ensuring consumers only use their own groups. (28) Silent permission expansion. (29) Containment, revocation, impact review. (30) Positive/negative tests per layer, monitoring, auditing, secret management, and security review.

## 23. Official Documentation and References

Documentation references reflect public versions from **2026**. Before applying in production, re-verify **region, instance edition, product generation, SDK version, and console feature availability**, as security capabilities evolve with rollouts.

### 23.1. ApsaraMQ for RocketMQ 5.x

- [RocketMQ: Access control overview](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/security-and-compliance/access-control-overview) — RAM control plane, whitelists, and broker ACLs.
- [RocketMQ: User authentication](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/security-and-compliance/user-identification) — Intelligent/ACL users, TOPIC/GROUP grants, Deny precedence; updated 2026-10-20.
- [RocketMQ: Configure IP address whitelist](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/security-and-compliance/ip-whitelist) — VPC/Internet client allowlist; updated 2026-07-09.
- [RocketMQ: Manage instances](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/user-guide/manage-instances) — VPC/vSwitch, public endpoint, PrivateLink, and SG port examples.
- [RocketMQ: Create resources](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/getting-started/step-2-create-resources) — instance endpoints and credentials.
- [RocketMQ: Custom RAM policies](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/security-and-compliance/policies-and-examples) — RAM actions, resources, and ACL differences; updated 2026-07-09.
- [RocketMQ: SDK version guide](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/release-notes-10) — Java 5.x gRPC and Spring Boot starter; updated 2026-08-27.
- [RocketMQ: Normal messages Java examples](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/normal-messages) — gRPC Producer/Consumer and client configuration.
- [RocketMQ: Message storage encryption](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/security-and-compliance/message-storage-encryption) — TLS client behavior by SDK version.
- [RocketMQ: Troubleshooting](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/user-guide/troubleshooting) — broker credentials, message errors, and protocol/version differences.

### 23.2. ApsaraMQ for Kafka

- [Kafka: Endpoints and protocols](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/product-overview/comparison-among-endpoints) — 9092/9093/9094/9095, SASL, TLS; updated 2026-03-11.
- [Kafka: View endpoints](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/user-guide/view-endpoints) — endpoint domain names and legacy broker IP migration.
- [Kafka: Enable ACL](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/user-guide/enable-the-acl-feature) — edition availability, source IP, Topic/Group/Cluster permissions; updated 2026-09-21.
- [Kafka: Use ACL for access control](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/security-and-compliance/untitled-document-1689562840615) — Topic/Group/Transactional ID/`IDEMPOTENT_WRITE` grants and user lifecycle.
- [Kafka: Connect clients by endpoint](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/developer-reference/use-the-sdk-for-java-to-connect-to-the-default-endpoint-to-send-and-receive-messages) — Java security config and SASL/SSL users.
- [Kafka: SDK overview](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/developer-reference/sdk-overview) — supported clients and endpoint selection.

### 23.3. SMQ/MNS and EventBridge

- [SMQ/MNS: Public endpoint access control](https://www.alibabacloud.com/help/en/mns/user-guide/access-control) — disable public endpoint or configure IP allowlists; updated 2026-09-21.
- [EventBridge: Activate and grant RAM permissions](https://www.alibabacloud.com/help/en/eventbridge/getting-started/activate-eventbridge-and-grant-permissions-to-a-ram-user) — RAM/service permissions; updated 2026-08-28.
- [EventBridge: Event source overview](https://www.alibabacloud.com/help/en/eventbridge/user-guide/event-source-overview) — cloud service/custom sources, HTTP webhooks, and event routing.
- [EventBridge: Connect custom event source](https://www.alibabacloud.com/help/en/eventbridge/getting-started/connect-a-custom-event-source-to-eventbridge) — bus/rule/target integration.
- [EventBridge: Publish an event](https://www.alibabacloud.com/help/en/eventbridge/user-guide/publish-an-event) — console custom bus publish workflow.

### 23.4. Java and Spring

- [Apache Kafka: Security documentation](https://kafka.apache.org/documentation/#security) — SSL/SASL/ACL semantics.
- [Apache Kafka Java client configuration](https://kafka.apache.org/documentation/#producerconfigs) — producer idempotence/retries/transport settings.
- [Spring Kafka Reference](https://docs.spring.io/spring-kafka/reference/) — producer/consumer configuration, acknowledgments, and error handling.

**Conclusion:** A **private endpoint** only protects the network path to the broker; securing messaging on Alibaba Cloud also requires **TLS**, **broker AuthN**, **topic/group AuthZ**, **least-privilege RAM control-plane policies**, secret rotation, event/schema validation, and layer-by-layer denial testing. In RocketMQ 5.x, distinguish Intelligent Authentication from ACL users; in Kafka, select the `SASL_SSL` endpoint paired with edition-appropriate Topic/Group ACLs. SMQ/MNS and EventBridge rely on their own RAM/service authorization models. Secure operations depend on measuring connectivity, ACL failures, consumer lag, retries, business correctness, and total cost across the entire lifecycle of event-driven architectures on Alibaba Cloud.
