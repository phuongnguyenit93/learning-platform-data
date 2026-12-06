# Patch Tracking, Security Advisories, and Administrative Audit Logs

> **Chapter:** Security  
> **Module:** `INTEGRATION_MESSAGING_MESSAGE_BROKER_ACTIVEMQ` — Apache ActiveMQ Classic and Artemis in asynchronous communication using queues, topics, routing, and JMS; Java producers/consumers, acknowledgments, transactions, redelivery, DLQs, security, and reliable broker operations.  
> **Scope:** Procedures for tracking advisories, identifying affected versions, deploying patches safely, and retaining evidence of **who performed which administrative action, on which broker, and when**. Examples focus on Artemis 2.x and Classic 5.x with logging configs and Java/JMS. Configuration snippets must be verified against your running broker version.

## 1. Patching and Auditing Solve Two Halves of an Incident

An ActiveMQ Artemis cluster has queue `payments.commands` paused and its backlog growing. On the same day, a deployment changed the broker image and security roles. Operations needs to answer simultaneously:

- **What version is actually running?** Release, image digest, JVM, plugins, client libraries, and effective config.
- **Are any advisories relevant?** Affected/fixed version ranges, protocols, and management endpoints actually enabled.
- **Who changed what?** Who paused the queue, created/deleted destinations, modified roles/ACLs, or triggered the redeploy?
- **Is patching/rolling back safe?** Are the broker store/journal, HA/cluster, JMS client compatibility, and unACKed messages preserved?

Tracking CVEs without recording administrative actions makes it hard for incident responders to tell unauthorized activity apart from legitimate changes. Keeping `audit.log` without a runtime version inventory makes it hard to prove a patch was actually deployed.

~~~mermaid
flowchart LR
    A["Asset inventory + SBOM"] --> B["Apache advisories / CVE / vendor"]
    B --> C["Triage scope + exposure"]
    C --> D["Patch plan + staging + backup"]
    D --> E["Rollout + verify running versions"]
    E --> F["Update inventory / close risk"]
    G["Broker admin + security audit"] --> H["SIEM + immutable evidence"]
    I["Git / CI-CD / OS / K8s audit"] --> H
    H --> C
    H --> E
~~~

**Rule:** A "patched" ticket requires **runtime version evidence and regression tests**. An "audited" ticket requires **evidence across multiple control planes**, not just a single log file.

## 2. Inventory Must Cover Brokers, Clients, and the Control Plane

| Asset | What to Record | Why It Is Needed |
|---|---|---|
| **Artemis broker** | Release, build/image digest, JVM, HA topology, protocols/acceptors | Advisories may affect Core, AMQP, security managers, management, journal, or dependencies |
| **Classic broker** | Release, image/package, JVM, OpenWire/other connectors, KahaDB, plugins | Codebase and patching mechanics differ from Artemis |
| **Java JMS clients** | Resolved Maven GAV, `jakarta.jms`/`javax.jms`, wire protocol | Patching the broker does not automatically upgrade clients embedded in apps |
| **Spring Boot services** | Starters, BOMs, dependency trees, SBOMs, runtime JREs | Transitive libraries may require independent patching |
| **Management** | Web console, Jolokia, JMX, CLI, reverse proxies, RBAC, network reachability | Many privileged actions sit outside the JMS data plane |
| **Configuration** | `broker.xml`/`activemq.xml`, login modules, roles/ACLs, TLS/secret refs, Git revision | Patches do not replace least privilege or valid certificates |
| **Persistence** | Journal/KahaDB, page/large-message stores, HA replication, backup policies | Upgrades/rollbacks affect retained data |

**Never equate Classic with Artemis.** An advisory naming ActiveMQ Classic does not automatically apply to Artemis; however, a Classic client or shared library might still require attention. Conclude only after reading exact **product, component, affected versions, exploitation prerequisites, and fixed versions**.

### 2.1. Triage-Ready Inventory Schema

~~~yaml
# Illustrative inventory schema, NOT a broker configuration.
asset_id: mq-orders-prod-01
environment: production
product: apache-artemis
runtime_version: "<verified-runtime-version>"
container_digest: "sha256:<verified-digest>"
jvm_version: "<runtime-jvm-version>"
protocols_enabled: [CORE, AMQP]
management_exposure: "private-network-behind-auth-gateway"
data_store: "journal+paging+large-message"
owner_team: platform-messaging
security_baseline_revision: "<git-commit>"
last_verified_at_utc: "<timestamp>"
~~~

Never infer the broker version from a producer's `pom.xml`. During rolling deployments, verify the **running version on every node**, not just an updated deployment manifest.

## 3. Security Advisory Sources and Monitoring Cadence

| Source | What It Provides | What to Cross-Check |
|---|---|---|
| **Official Apache ActiveMQ security advisories** | Affected scope, remediation, upstream references | Artemis vs. Classic, affected/fixed releases |
| **Apache release notes / announce mailing list** | Published patches, incompatibilities, upgrade paths | Whether release artifacts are actually published |
| **CVE / NVD** | Vulnerability IDs, descriptions, references, severity scores | NVD records update over time; never look only at the score |
| **Vendor JDK, OS, base images, and distros** | Backported patches and package dependency updates | Version strings may not reflect vendor backports |
| **SBOM/SCA tooling** | Clients, transitive dependencies, present libraries | False positives, shaded JARs, reachability |
| **SIEM / pentests / incident evidence** | Exploitation attempts or policy flaws | May require immediate action even without a CVE |

**Never hardcode fixed CVE lists or "latest versions" into training materials.** During triage, consult current advisory sources and record **verification date**, artifact/version, and deployment evidence—especially for fast-releasing software.

### 3.1. A Clear Operational Cadence

- **Automated or daily:** ingest advisories/releases and scan assets/SBOMs; alerts with plausible exploit paths enter the security queue.
- **Scheduled, e.g., weekly:** review all open advisories, unpatched exceptions, and unverified clients/brokers.
- **Emergency:** trigger incident/patch SLAs per risk assessment without waiting for normal cycles.
- **Pre-rollout:** finalize affected/fixed versions, patch test plans, backups, and rollbacks.
- **Post-rollout:** verify binaries/runtime, security regressions, messaging/HA recovery, and update evidence.

Subscribing to a mailing list is not a process unless someone owns triage and closure.

### 3.2. Advisory Triage Ticket Template

~~~text
Advisory ID / source / publication date:
Product, component, affected version range:
Fixed release or vendor backport:
Affected broker nodes / Java clients:
Protocol, management endpoint, network exposure:
Exploitation preconditions (authn, roles, config):
Scanning/incident evidence if any:
Conclusion: AFFECTED / NOT_AFFECTED / INVESTIGATING
Priority, SLA, owner:
Temporary mitigation and expiration date:
Patch window, HA/store compatibility, rollback:
Test IDs and post-deploy runtime verification:
Approvals, tickets, and audit evidence references:
~~~

**CVSS is never the sole answer.** An Internet-exposed management interface carries vastly different risk from the same component locked inside a private segment with strong auth. Yet "internal only" does not erase a critical flaw either, given credential theft and lateral movement risks.

## 4. Verifying Exact Broker Versions and Java Dependencies

### 4.1. Runtime Broker Differs from Image Tag and Client Version

In Artemis, use the bundled `artemis` CLI tool to check versions when the subcommand is supported:

~~~powershell
# Run on the instance or via an authorized admin toolset.
# Verify syntax supported by your exact Artemis version.
./artemis version
~~~

Corroborate with broker startup banners, management APIs, or distribution release metadata per organizational tooling. For containers, record the **image digest**, never mutable tags like `latest` or `stable`.

In Classic, inspect the actual version from startup/management and distribution images/packages—**never infer a Classic server version from an Artemis client version**.

**Evidence must align:** runtime process/version, image digest, broker node ID, config revision, and measurement timestamp.

### 4.2. Maven Dependency Tree for Applications

In a Maven project using Spring Boot Artemis/Classic starters:

~~~powershell
mvn dependency:tree "-Dincludes=org.apache.activemq"
~~~

When output differs from expectations, inspect BOMs, `dependencyManagement`, exclusions, overrides, and actually packaged JARs. `spring-boot-starter-artemis` and `spring-boot-starter-activemq` are separate branches; Spring Boot 3 uses `jakarta.jms`, while legacy Classic clients may use `javax.jms`.

### 4.3. Generating an SBOM with Maven for CVE Triage

Example using a pinned plugin version for this lesson:

~~~powershell
mvn -DskipTests org.cyclonedx:cyclonedx-maven-plugin:2.9.1:makeBom
~~~

Depending on plugin config, output is typically `target/bom.xml` or `target/bom.json`; verify the actual output file and store it with the build. **An application SBOM does not cover broker images, JVMs, or OS packages** deployed separately. Both sides require SBOMs/inventories.

If SCA flags a library CVE, evaluate whether the library exists in runtime artifacts, its exact version, component reachability, vendor backports, and specific advisory preconditions. Never ignore a finding simply because "no exception has occurred yet."

### 4.4. Supply-Chain Evidence

Once a target release is chosen, retain:

~~~text
Package SHA-256 or OCI image digest
Release notes and advisory references
Source/signature/provenance verification per policy
Effective Broker/JVM/plugin versions
Git config revision and image rollout revision
Backup/restore rehearsal ID
Staging test and canary results
Change approver, window, rollback decision
Post-patch runtime version and audit sample
~~~

Checksums are only as strong as the **trustworthiness of their source**; if your organization uses release signatures, verify signatures/chains from trusted sources rather than comparing a hash against values pulled from a suspected compromised host.

## 5. Triaging Vulnerabilities Against the Broker's Real Surface

When an advisory drops, evaluate in sequence:

1. **Product:** Artemis, Classic, console, management, client, or transitive dependency?
2. **Affected version:** does the running version fall in range? Are vendor backports present?
3. **Entry point:** CORE/OpenWire/AMQP/STOMP/MQTT, HTTP/Jolokia, JMX, or local action?
4. **Reachability:** is the acceptor enabled, who can reach it from where, is TLS/gateway/firewall in place?
5. **Permissions:** does it require a regular user, admin, unauthenticated access, or destination creation rights?
6. **Impact:** data disclosure, message tampering/loss, DoS, admin privilege escalation, or code execution?
7. **Remediation:** fixed release, temporary mitigation, restart/rolling rollout, and compatibility?
8. **Evidence:** how will you verify the patch is running and the attack path is blocked?

A management API advisory cannot be considered resolved merely because the **JMS listener** enforces TLS. Audit management ports, JMX/Jolokia/consoles, identity providers, and admin authorization separately.

### 5.1. Hypothetical Scenario Example, Not a Real CVE

~~~text
Affected broker version: YES
Vulnerable management path enabled: YES
Directly reachable from Internet: NO
Reachable from bastion/admin network: YES
Mitigation: network restriction + MFA + admin role controls
Owner & exception expiry: assigned
Permanent remediation: fixed release after staging tests
Evidence: node versions, gateway rules, auth deny tests, audits
~~~

Never mark `NOT_AFFECTED` solely because management sits in a private subnet. Record `AFFECTED_WITH_MITIGATION` until properly patched and verified.

## 6. Patching Brokers Can Affect Durability, HA, and Rollback

~~~mermaid
flowchart TD
    A["Advisory + fixed version"] --> B["Review compatibility + data store format"]
    B --> C["Backup/restore rehearsal"]
    C --> D["Staging: security + JMS + persistence tests"]
    D --> E{"PASS?"}
    E -->|No| F["Revise plan; do not roll out"]
    E -->|Yes| G["Canary or maintenance window"]
    G --> H["Runtime version + broker health + audit"]
    H --> I{"Results healthy?"}
    I -->|Yes| J["Close advisory + update inventory"]
    I -->|No| K["Rollback per store compatibility plan"]
~~~

### 6.1. Pre-Upgrade Checks

- Identify the **broker family**: Classic uses a different store/config model from Artemis; never point one family's binaries at the other's data directory.
- Read upgrade guidance: store/journal schemas, serialization, TLS/client protocols, `broker.xml`/`activemq.xml`, security plugin compatibility.
- Inspect queues, durable subscriptions, in-flight messages, DLQs, scheduled messages, prepared transactions, and disk headroom.
- Take consistent backups **with tested restores**, rather than copying live changing data directories while the broker runs.
- Plan downtime or rolling upgrades per actual topology; never assume every release supports rolling upgrades.
- Account for producer retries and consumer idempotency: broker restarts can create ambiguous send/ACK states.

### 6.2. Required Staging Regressions

| Test | Evidence Needed |
|---|---|
| Authentication | Valid user accepted; wrong password rejected |
| Authorization | Writer sends, reader consumes, regular user cannot administer |
| TLS | Valid certificate chain/SAN, truststores, and policy-compliant ciphers |
| Queues/topics | Accurate routing, durable subscriptions, and destinations |
| JMS transactions | Commit/rollback, redelivery, DLQs, zero loss of persistent messages |
| Storage | Journal/paging/large-message recovery across broker restarts |
| HA/failover | Backup/replication/reconnect per active topology |
| Management | Console/JMX/Jolokia do not expand privileges; auditing works |
| Client compatibility | Existing Java clients/Spring Boot handshake and process normally |
| Rollback | Verified ability of old version to read store/config or restore |

### 6.3. Why Downgrades Can Be Unsafe

New broker releases may alter store structures, journal files, or config formats. Once the new version writes data, **reverting the container image does not guarantee the older broker can read the store**. Rollback plans must specify whether downgrades are supported or require restoring a consistent backup, and state acceptable RPO data loss.

After rollout, close tickets only with **per-node runtime versions + digests**, smoke tests, HA/storage, ACL/TLS checks, and audit evidence; a Git merge alone is insufficient.

## 7. Log Taxonomy: Application Logs Are Not Complete Audits

| Log Type | Purpose | Typical Blind Spot |
|---|---|---|
| Broker application/error log | Restarts, journal errors, failover, exceptions | May lack the actor for successful JMX calls |
| Authentication/security log | Login failures, authz denials, TLS errors | May not log every successful admin operation |
| Management/resource audit | Who created/deleted/paused queues, admin calls, time/outcome | Cannot see who edited files outside the broker |
| Message audit | Broker-level send/receive observation if enabled | Does not prove business DB transactions committed |
| HTTP console/proxy access | HTTP requests, source IPs, gateway authentication | Not all changes go through the console |
| Git/CI-CD/Kubernetes/OS audit | Who changed binaries, deployments, configs, secrets/certs | Does not record individual published JMS messages |

For example, if an operator edits `broker.xml` and restarts: the broker logs the restart, yet **does not automatically log "operator changed role X to Y"** like a management method call would. You need **Git change reviews, deployment logs, Kubernetes API audits, or OS file audits** accordingly.

### 7.1. Normalized Audit Record for SIEM

~~~json
{
  "timestamp": "2026-11-17T08:30:00Z",
  "assetId": "mq-orders-prod-01",
  "category": "BROKER_ADMIN",
  "actor": "operator-id",
  "source": "management-api",
  "operation": "pauseQueue",
  "target": "queue:orders.work",
  "outcome": "SUCCESS",
  "changeTicket": "CHG-0142"
}
~~~

This is a **recommended schema when parsing/enriching into a SIEM**, **not a mandatory native JSON log format from Artemis/Classic**. Some fields like source IP, ticket ID, or SSO identity must be joined from gateways/identity/CI-CD rather than coming directly from every broker event. Never fabricate fields absent from the source.

### 7.2. Action Groups Requiring Audits

- Queue/address create, delete, purge, move/expire messages, pause/resume.
- Changes to DLQ, redelivery, expiry, max size, paging, or routing policies.
- Adding/removing users, roles, ACLs, TLS certificates, and management access.
- High-privilege JMX/Jolokia/web console actions.
- Changes to acceptors/connectors, protocol exposure, or network policies.
- Disabling audit loggers, altering log retention, or stopping log collectors.
- Changing broker images/configs/secrets, deploys/restarts, downgrades.

The last two lines typically require **control-plane audits outside the broker**. Even a detailed `audit.log` cannot replace them.

## 8. Artemis: Audit Loggers and Log4j2

Artemis organizes audit logging into common categories across supported versions:

- `org.apache.activemq.audit.base` — baseline/management activity per broker mechanisms.
- `org.apache.activemq.audit.resource` — activity on resources like queues/addresses.
- `org.apache.activemq.audit.message` — message events; can be very high volume.

**Important:** check documentation and **the logging config actually loaded at runtime** for your running Artemis version. Older releases may use `logging.properties` or another format; `log4j2.properties` snippets do not apply verbatim to all versions.

### 8.1. Log4j2 Configuration Fragment for Audit Files

Add/merge into `etc/log4j2.properties` **when the broker uses Log4j2**:

~~~properties
# Config FRAGMENT—DO NOT replace the whole file.
# Add audit_file to the appenders list if required by the file.
# Add audit_base/audit_resource/audit_message to the loggers list
# without deleting existing logger/appender configs.

appender.audit_file.type = RollingFile
appender.audit_file.name = AUDIT_FILE
appender.audit_file.fileName = ${sys:artemis.instance}/log/audit.log
appender.audit_file.filePattern = ${sys:artemis.instance}/log/audit-%d{yyyy-MM-dd}-%i.log.gz
appender.audit_file.layout.type = PatternLayout
appender.audit_file.layout.pattern = %d{ISO8601} %-5p [%c] %m%n
appender.audit_file.policies.type = Policies
appender.audit_file.policies.size.type = SizeBasedTriggeringPolicy
appender.audit_file.policies.size.size = 20MB
appender.audit_file.strategy.type = DefaultRolloverStrategy
appender.audit_file.strategy.max = 10

logger.audit_base.name = org.apache.activemq.audit.base
logger.audit_base.level = INFO
logger.audit_base.additivity = false
logger.audit_base.appenderRef.audit_file.ref = AUDIT_FILE

logger.audit_resource.name = org.apache.activemq.audit.resource
logger.audit_resource.level = INFO
logger.audit_resource.additivity = false
logger.audit_resource.appenderRef.audit_file.ref = AUDIT_FILE

# Do not enable full message auditing without sizing volume/PII impact.
logger.audit_message.name = org.apache.activemq.audit.message
logger.audit_message.level = OFF
logger.audit_message.additivity = false
logger.audit_message.appenderRef.audit_file.ref = AUDIT_FILE
~~~

**Configuration notes:**

- `${sys:artemis.instance}` is Log4j2 system-property substitution in this example; verify the property/path is set in your real deployment.
- If the file maintains `appenders` and `loggers` lists, append these names using the file's syntax rather than replacing lists and dropping system logs.
- `audit_message` can generate huge record volumes, impacting performance/disk and privacy; kept **OFF** by default here and enabled only with targeted scope and duration.
- Ensure proper permissions/ownership, rotation, and retention on audit files; avoid sharing a volume that could fill up journal/paging storage.
- Verify the broker actually loads the new loggers after reload/restart; reading the file on disk proves nothing by itself.

### 8.2. What Broker Audits Do Not Record Automatically

~~~text
Admin via management API/JMX/Jolokia:
    broker operation -> audit logger (if enabled and covered)

Admin edits ConfigMap/broker.xml, secrets, images:
    Git / CI-CD / Kubernetes API / OS audit
    -> broker restart/reload may appear in application logs
    -> no default "who edited ACL" record in broker audit
~~~

An audit category might record method/resource without full source IP or SSO identity. Correlate access logs, JMX gateways, deployment change logs, and identity providers when building investigable evidence.

### 8.3. Testing the Audit Logger on a Lab Broker

1. Record UTC timestamp, broker node ID, config revision, and initial `audit.log` size.
2. Use an **authorized** management console/API to list queues; inspect logs if the operation is covered.
3. Create test queue `lab.audit.ephemeral` using an authorized admin.
4. Check the audit event for operation, resource, outcome, and available identity; if fields are missing, identify enrichment sources.
5. With an account **lacking admin rights**, try managing the lab queue and confirm DENIED in security/audit paths.
6. Delete the lab queue only after verifying it holds zero messages.
7. Verify rotation and central collector delivery; never purge logs to "clean up."

**Audit coverage must be proven with a concrete administrative operation**, not just checking that a file exists.

## 9. ActiveMQ Classic: Do Not Confuse Broker Logging with Complete Auditing

Classic uses plugins, `activemq.xml`, and distribution-specific logging systems. **Never copy Artemis logger categories and Log4j2 snippets** assuming they capture Classic operations.

One plugin helpful for observing broker/connection events is `loggingBrokerPlugin`. XBean fragment inside `<plugins>` of Classic:

~~~xml
<!-- Lab fragment: verify syntax and support on your running Classic version. -->
<loggingBrokerPlugin
    logAll="false"
    logConnectionEvents="true"
    logConsumerEvents="true"
    logProducerEvents="true"
    logInternalEvents="false"/>
~~~

**Critical limitation:** this plugin mainly logs broker/client activities it supports. It **does not guarantee** complete logging of all JMX calls, web console actions, `activemq.xml` edits, JAAS file changes, binary swaps, or deployments. Nor is it tamper-proof audit storage.

When operating Classic, correlate multiple sources:

| Action Type | Source to Inspect |
|---|---|
| Connections, consumers, producers | Broker application/plugin logs |
| Authentication/authorization failures | Authentication/JAAS/ACL/security logs |
| Web console | Jetty/reverse proxy access logs and identity provider |
| JMX management | JMX gateway/instrumentation or appropriate management audits |
| Edits to `activemq.xml`, TLS, or users | Git, CI/CD, OS filesystem audits |
| Binary upgrades, restarts, image swaps | Runtime/container/orchestrator logs and change records |

Never enable `logAll=true` across all production brokers just for "better auditing": it can produce massive log throughput, I/O overhead, and metadata leaks while still leaving control-plane gaps. Every source needs **tests proving coverage**.

### 9.1. Classic Permissions and Management Paths

Classic ACLs usually categorize `read`, `write`, and `admin` via appropriate authorization plugins/entries. Artemis separates `send`, `consume`, `browse`, and address/queue create/delete permissions. Therefore:

- A rejected JMS action must record the **product-accurate permission**.
- Never assume Classic `read` equals a browse-only audit user like Artemis `browse`.
- Service accounts needing only send/receive should never receive queue admin permissions.
- Console/JMX may use separate security realms/permissions; verify explicitly rather than inspecting JMS ACLs alone.

## 10. Java/JMS Lab: Generating Allowed and Denied Events

The goal of the program below is generating **authentication/authorization evidence** to cross-check against broker security logs. It is **not** a JMX management tool; to test admin operation audits, perform the lab in Section 8.3.

Example uses Artemis **2.40.0**, Java 17, and Jakarta JMS 3.1. The lab broker has address/queue `lab.security.audit` and two users:

- `lab-writer` in role `lab-audit-writer`, allowed to send.
- `lab-reader` in role `lab-audit-reader`, not allowed to send.

### 10.1. Test Queue and Permissions in Artemis

`broker.xml` fragment placed under existing `<addresses>`:

~~~xml
<address name="lab.security.audit">
    <anycast>
        <queue name="lab.security.audit" durable="true"/>
    </anycast>
</address>
~~~

Fragment under `<security-settings>`:

~~~xml
<security-setting match="lab.security.audit">
    <permission type="send" roles="lab-audit-writer"/>
    <permission type="consume" roles="lab-audit-reader"/>
</security-setting>
~~~

Provision roles/users using the broker's real security backend (JAAS/properties/LDAP...) and **verify the effective matching rule**. If a user still holds an admin role or a permissive wildcard, `DENIED` tests may not reflect the intended config. Never alter production queue permissions just to run a lab.

### 10.2. Maven Dependencies

Structure:

~~~text
artemis-security-audit-lab/
├── pom.xml
└── src/main/java/lab/AuditSecurityProbe.java
~~~

`pom.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>lab</groupId>
  <artifactId>artemis-security-audit-lab</artifactId>
  <version>1.0.0</version>
  <properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
  </properties>
  <dependencies>
    <dependency>
      <groupId>org.apache.activemq</groupId>
      <artifactId>artemis-jakarta-client</artifactId>
      <version>2.40.0</version>
    </dependency>
    <dependency>
      <groupId>jakarta.jms</groupId>
      <artifactId>jakarta.jms-api</artifactId>
      <version>3.1.0</version>
    </dependency>
  </dependencies>
  <build>
    <plugins>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-compiler-plugin</artifactId>
        <version>3.13.0</version>
      </plugin>
      <plugin>
        <groupId>org.codehaus.mojo</groupId>
        <artifactId>exec-maven-plugin</artifactId>
        <version>3.5.0</version>
      </plugin>
    </plugins>
  </build>
</project>
~~~

### 10.3. Java: An Identifiable Send Operation for Correlation

File `src/main/java/lab/AuditSecurityProbe.java`:

~~~java
package lab;

import java.util.UUID;

import jakarta.jms.ConnectionFactory;
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSContext;
import jakarta.jms.JMSRuntimeException;
import jakarta.jms.Queue;
import jakarta.jms.TextMessage;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

public final class AuditSecurityProbe {
    private static final String DESTINATION = "lab.security.audit";

    private AuditSecurityProbe() {}

    public static void main(String[] args) {
        if (args.length != 1 || !"send".equals(args[0])) {
            throw new IllegalArgumentException("Usage: send");
        }

        String brokerUrl = System.getenv().getOrDefault(
                "BROKER_URL", "tcp://127.0.0.1:61616");
        String user = require("BROKER_USER");
        String password = require("BROKER_PASSWORD");
        String testId = "audit-lab-" + UUID.randomUUID();

        ConnectionFactory factory =
                new ActiveMQConnectionFactory(brokerUrl);

        try (JMSContext ctx = factory.createContext(
                user, password, JMSContext.SESSION_TRANSACTED)) {
            Queue queue = ctx.createQueue(DESTINATION);
            TextMessage message =
                    ctx.createTextMessage("test-audit-event");
            message.setStringProperty("testId", testId);

            ctx.createProducer()
               .setDeliveryMode(DeliveryMode.PERSISTENT)
               .send(queue, message);

            ctx.commit();  // Producer JMS commit, not a DB commit.
            System.out.println("JMS_PUBLISH_COMMITTED"
                    + " user=" + user
                    + " destination=" + DESTINATION
                    + " testId=" + testId);
        } catch (JMSRuntimeException e) {
            System.err.println("JMS_OPERATION_FAILED"
                    + " user=" + user
                    + " operation=send"
                    + " destination=" + DESTINATION
                    + " testId=" + testId
                    + " exceptionType=" + e.getClass().getSimpleName());
            throw e;
        }
    }

    private static String require(String key) {
        String result = System.getenv(key);
        if (result == null || result.isBlank()) {
            throw new IllegalArgumentException("Missing " + key);
        }
        return result;
    }
}
~~~

**Explanation:**

- A user with `send` and valid broker/queue sees `JMS_PUBLISH_COMMITTED`. That is a **producer** milestone, not consumer business completion.
- An authenticated user lacking `send` sees `JMSRuntimeException`; exact exception subtype and timing depend on the provider.
- A wrong password also raises `JMSRuntimeException`, yet at **authentication** rather than authorization; classify via broker security logs.
- `testId` is an application correlation ID. Broker audit categories might **not log custom JMS properties**, especially with message audit OFF. Do not assume `testId` appears directly in `audit.log`; correlate via timestamp, user, operation/destination, and application logs.
- If the connection drops during `commit()`, the producer may not know whether the broker committed. Retries require a stable event ID and idempotent consumers; never conclude "send definitely failed" solely from a timeout.

### 10.4. Running Three Cases

In PowerShell:

~~~powershell
$env:BROKER_URL = "tcp://127.0.0.1:61616"
mvn -q -DskipTests package

# Permitted to send.
$env:BROKER_USER = "lab-writer"
$env:BROKER_PASSWORD = "LAB_ONLY_WRITER_PASSWORD"
mvn -q exec:java "-Dexec.mainClass=lab.AuditSecurityProbe" "-Dexec.args=send"

# Valid login, but lacks send permission.
$env:BROKER_USER = "lab-reader"
$env:BROKER_PASSWORD = "LAB_ONLY_READER_PASSWORD"
mvn -q exec:java "-Dexec.mainClass=lab.AuditSecurityProbe" "-Dexec.args=send"

# Wrong password: authentication must fail.
$env:BROKER_USER = "lab-writer"
$env:BROKER_PASSWORD = "WRONG_PASSWORD"
mvn -q exec:java "-Dexec.mainClass=lab.AuditSecurityProbe" "-Dexec.args=send"
~~~

Comparison:

| Case | Application | What to Observe on Broker |
|---|---|---|
| Writer with `send` | Commit OK | Send transaction recorded; message audit if genuinely enabled/covering the action |
| Reader without `send` | Send rejected | Authorization failure with user/role/address |
| Wrong credentials | Context/connect fails | Authentication failure, distinct from missing permissions |
| Admin creates lab queue | Outside this JMS code | Management/resource audit + console/access log |

Never run against production queues or privileged real users. Clean up test messages via an approved management API on the lab queue; never delete journal files manually.

## 11. From Broker Audits to SIEM: Evidence Must Preserve Integrity

~~~mermaid
flowchart LR
    A["Artemis audit.log"] --> C["Log collector"]
    B["Classic broker + console/JMX access"] --> C
    D["Git + CI/CD + Kubernetes / OS audit"] --> C
    C --> E["Parser / enrichment"]
    E --> F["SIEM / append-only retention"]
    F --> G["Alerts / investigation timeline"]
~~~

### 11.1. Fields to Preserve

- Source timestamp and separate `ingestedAt`; synchronize **UTC/NTP** to correlate events.
- Product, broker/node ID, environment, image digest, and log source.
- Actor/role, operation, resource/destination, and outcome **when supplied by the source**.
- Client IP or SSO identity from proxies/identity systems **when available**, never guessed.
- Change ticket/deployment revision from CI/CD or management gateways.
- Parser version and integrity/checksums if required by log retention policy.

A raw Artemis audit record does not necessarily include all of these fields. The SIEM can enrich from multiple systems, while retaining the **raw record** for verification and avoiding fabricated facts.

### 11.2. Permissions, Retention, and Protecting Audits

- Broker operators must not have permission to delete SIEM archives.
- Security auditors get read access as needed without ability to alter audit sources arbitrarily.
- Prefer **append-only/WORM or tamper-evident mechanisms** when compliance/forensics require it.
- Configure rolling and retention so logs cannot fill the **journal/paging** volume. Monitor log shipping lag, dropped records, and collector uptime.
- Avoid logging raw message payloads, customer PII, passwords, truststore secrets, or tokens.
- When message auditing is required, enable it time-bounded with traffic caps and a shutoff plan.
- Alert if audit categories turn `OFF`, logging config files change, or collectors go silent.

**Absence of logs does not prove absence of actions.** A logger might be OFF, a category might not cover the operation, the collector might lag, or the change occurred outside broker management APIs.

### 11.3. Signals That Should Trigger Alerts

| Signal | Priority Investigation |
|---|---|
| Spike in authentication failures | Bad secret after deploy, credential stuffing, brute force, client misconfig |
| Authorization denied on management | Service account attempting admin calls, policy drift, or misuse |
| Queue pause/purge/delete outside change window | Change ticket, actor, business impact, incident |
| Admin role grants, wildcard ACL widening | Least-privilege review, security approval, revert if wrong |
| Audit logging disabled or log gaps | Tampering, full disk, collector outage, or config error |
| Broker still on affected version | Patch deadline, mitigation, and asset reachability |
| Unexpected restarts/failover post-patch | Compatibility, store health, performance, and rollback path |

Alert thresholds must match workload patterns. Autoscaling and health checks generate normal connection/auth events; counting raw events blindly causes false positives. Correlate with **actor, time, change ticket, source network, and baseline**.

## 12. Runbooks for Advisories and Suspicious Admin Operations

### 12.1. When a Potentially Impacting Advisory Arrives

1. Record advisory ID, publication date, affected/fixed versions, and source.
2. Locate all matching brokers/clients in inventory and verify **runtime versions**.
3. Assess protocols, management endpoints, network exposure, and preconditions.
4. Classify risk and apply time-bounded mitigations if immediate patching isn't possible.
5. Prepare a patch plan, compatibility checks, backup/restore rehearsal, and owner.
6. Test in staging: authn/authz, TLS, JMS transactions, DLQs, persistence, HA, audits.
7. Roll out via canary/change window; never blindly downgrade if store schemas changed.
8. Verify on every node and update inventory/tickets.
9. Retain linked evidence tying patch changes, logs/audits, and test results together.

### 12.2. When Signs of Unauthorized Admin Operations Appear

1. **Preserve evidence** per incident runbook; never manually delete or rotate logs.
2. Identify the broker, timestamp, operation, target queue/address, and actual user.
3. Correlate broker audits with console/JMX access, identity providers, Git, deployments, and OS/Kubernetes logs.
4. Inspect auth context, roles, sessions, IP/gateway if available, and change approvals.
5. Assess impact: queue pause/purge/delete, DLQs, message delay/loss, security ACL drift.
6. If containment or secret revocation/rotation is needed, execute via the incident owner to avoid locking out critical services.
7. Fix permissions/configs or patch components, and verify messaging safety.
8. Document timeline, root cause, detection gaps, and action items.

Never **purge queues or delete journals** to clean up evidence. Losing messages and audit trails makes incidents far worse.

## 13. Common Confusions

**"We bumped the version in `pom.xml`, so the broker no longer has the CVE."**  
False. Application client dependencies do not change the broker runtime. Conversely, upgrading the broker does not update stale client libraries inside services.

**"Private network means we aren't affected."**  
False. Internal networks still face credential compromise and lateral movement. Reachability shapes priority and mitigations, not whether an affected version is fixed.

**"If `audit.log` exists, every change is recorded."**  
False. Config changes via GitOps/Kubernetes or the OS may bypass management APIs. Control-plane auditing is required.

**"Enabling system-wide message auditing everywhere makes us safer."**  
Not necessarily. Overhead, disk exhaustion, and PII exposure introduce new risks; evaluate scope and retention carefully.

**"Rolling back just means switching the image tag back to the old version."**  
Dangerous if journal/store formats, configs, or HA states diverged in compatibility. Pre-tested rollback plans are essential.

**"No security error logs means nobody tried to access it."**  
Uncertain. Loggers/collectors might be disabled, filters overly strict, or other endpoints unmonitored.

**"We only patch CVSS scores above threshold X."**  
Insufficient. Exploitability, exposure, credentials/roles, active exploitation, and blast radius determine real priority.

## 14. Security Operations Acceptance Matrix

| ID | Test | PASS Criteria |
|---|---|---|
| PATCH-01 | Broker and client inventory | Runtime product/versions, digests, protocols, owners complete |
| PATCH-02 | Real advisory triage | Affected/not-affected backed by sources and clear rationale |
| PATCH-03 | Staging/canary broker upgrade | Runtime version, TLS/authn/authz, JMS transactions/HA PASS |
| PATCH-04 | Rollback check | Store compatibility / restore rehearsal documented |
| AUD-01 | Authorized admin creates lab queue | Audit/action evidence and change record present |
| AUD-02 | Non-admin user attempts operation | Denied with traceable identity/time/resource |
| AUD-03 | GitOps config change | CI/CD/Kubernetes audit records approver/revision |
| AUD-04 | Log rotation | No unexpected log loss; journal volume cannot fill |
| AUD-05 | Collector outage in lab | Gap/lag alert fires and recovery verified |
| AUD-06 | Log access control | Broker admins cannot delete SIEM archives |
| JMS-01 | Writer sends to `lab.security.audit` | Send/commit succeeds; distinct from admin audits |
| JMS-02 | Reader attempts send | Authorization denied |
| JMS-03 | Wrong password | Authentication denied |
| JMS-04 | Post-patch consumer crash | Redelivery/idempotency and persistent data intact |

Acceptance must rely on **real evidence**, not merely a script printing "PASS."

## 15. Self-Check Questions

**1. An advisory names only ActiveMQ Classic; the enterprise runs Artemis brokers, yet one app uses a Classic client. What should you do?**  
Check the advisory's component/version scope, inspect client artifacts in SBOMs, and assess each broker family separately. Never lump everything together or blanket-exclude based on the shared "ActiveMQ" name.

**2. The broker was patched, yet the web console still uses a shared admin account and is broadly reachable. Is the risk resolved?**  
No. Patching and hardening are separate layers; you need least privilege, network isolation, strong auth/MFA at gateways where appropriate, secret rotation, and auditing.

**3. Why can't broker audits replace Git/CI-CD audits?**  
Because binary swaps, ConfigMaps, `broker.xml`, JAAS role files, and TLS keystores change outside broker management operations.

**4. When should message auditing be enabled?**  
When a clear investigative/compliance objective exists, volume and sensitive data risks are controlled, and you have verified which events the category actually captures.

**5. After swapping an image, why verify the runtime on every node?**  
Rolling upgrades might be incomplete, stale instances might still serve traffic, image tags are mutable, or a pod might fail to restart.

**6. The audit log has no record of pausing a queue, yet deployment logs show a change. What can you conclude?**  
An admin path outside the audit category or a collector gap may have occurred. Correlate multiple sources and inspect coverage; never guess the exact actor from one incomplete log.

**7. Does a producer JMS send timeout automatically indicate an attack?**  
No. It may stem from networking, broker overload, or a lost reply. Investigate performance/security context; retry with a stable `eventId` and idempotent consumers.

**8. Why shouldn't you delete local `audit.log` immediately just because the collector appears running?**  
Verify ingestion/retention per procedure first; the collector may be lagging or lacking acknowledgments, and deleting destroys evidence.

## 16. Operations Checklist

- [ ] Separate inventories for Artemis/Classic covering broker runtime versions, image digests, JDKs, and owners.
- [ ] Actual list of JMS applications/clients and SBOMs/dependency trees.
- [ ] Tracking Apache advisories, CVEs, and vendor backports with owners/SLAs.
- [ ] Assessing affected components, protocol exposure, management endpoints, and roles.
- [ ] Patch/mitigation tickets with time-bounded exceptions if not patched immediately.
- [ ] Verified backup/restore rehearsals, compatibility checks, and rollback plans.
- [ ] Staging/canary tested authn/authz/TLS, JMS transactions, persistence, and HA.
- [ ] Version-appropriate Artemis audit categories enabled and **coverage tested**.
- [ ] Classic uses matching logs/plugins/management auditing without copying Artemis config.
- [ ] Access logs for console/JMX gateways and Git/CI-CD/OS/Kubernetes audits enabled.
- [ ] Audits capture UTC timestamps, broker nodes, actors, operations, resources, and outcomes where provided.
- [ ] Logs shipped off-host with separated retention, delete, and read permissions.
- [ ] Alerts configured for log gaps, disabled audits, unauthorized admin actions, and ACL widening.
- [ ] Secrets, private keys, and unnecessary sensitive payloads kept out of logs.
- [ ] Tested both allowed and denied operations on a lab broker.
- [ ] Updated runtime inventory and archived test/audit evidence after patching.
- [ ] Incident procedures preserve evidence before restoring or editing configs.

## 17. Conclusion

**Patch tracking** must flow from an inventory of **running** versions, sourced advisories, exposure/precondition triage, and tested staging to verified rollouts. **Administrative audit logs** must prove you can reconcile **who did what on which broker, when, and with what outcome**, rather than capturing only application errors.

Artemis provides audit categories via version-specific logging config; Classic requires plugins/management/access audits via its own mechanisms. Both require **Git/CI-CD/OS/Kubernetes audits** because many critical changes happen outside the broker. Messaging reliability demands both **patching vulnerable components** and **protecting administrative evidence from tampering/deletion**, while keeping queues, transactions, journals, redelivery, and DLQs safe throughout upgrades.
