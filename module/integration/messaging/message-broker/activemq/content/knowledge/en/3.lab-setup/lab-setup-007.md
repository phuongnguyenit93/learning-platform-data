# Managing Configuration, Secrets, and Image Versions for Reproducible ActiveMQ Environments

> **Chapter:** Lab Setup  
> **Scope:** Apache ActiveMQ Classic and Apache Artemis in asynchronous messaging systems using queues, topics, and Java Messaging Service (JMS/Jakarta Messaging). This lesson builds a reproducible Docker Compose lab, separating Git-managed configuration from secrets and broker operational state.

## 1. Learning Outcomes

After this guide, you will be able to:

1. Pin exact **broker image versions, digests, CPU platforms, JDKs, and JMS libraries** so subsequent environment builds do not silently alter software.
2. Place queue, routing, redelivery, DLQ, and network port settings under version-controlled files instead of editing inside containers by hand.
3. Supply passwords through Docker Compose secrets, understand the account initialization limits of the official Artemis image, and keep secrets out of Git, shell commands, and shared config files.
4. Separate **configuration** (reproducible), **secrets** (provisioned independently), and **broker data** (journals, messages, bindings; preserved/restored intentionally).
5. Verify the lab with a Java/JMS program, test rebuilding with a fresh volume, and record evidence of versions, configs, and message behavior.

In practice, saying "we used the same Compose file" **is not enough** to claim two environments are identical. A `latest` tag may point to a different image; `broker.xml` may have been edited after startup; an old volume may retain passwords and queues created weeks ago; or the application may resolve a different JMS library version.

## 2. Management Model: What Must Be Pinned vs. Kept Separate?

| Component | Example | Proper management | When rebuilding the environment |
|---|---|---|---|
| Broker image | `apache/artemis:2.57.0-alpine` | Pick a release tag, then **pin by `sha256` digest** | Docker pulls the exact image matching that digest |
| Runtime platform | `linux/amd64` or `linux/arm64` | Record architecture and Docker Engine/Compose versions tested | Avoids comparing results without architecture context |
| Broker configuration | `broker.xml`, `activemq.xml`, memory limits, addresses, redelivery, and DLQ | Plaintext files in Git, diff-reviewed, tagged to commits | Mounted into the exact path used by the broker |
| Non-sensitive config vars | Lab username, ports, service names, config paths | `compose.yaml` or lock file, containing no secrets | Applied identically |
| Passwords, TLS keys | Broker password, private keys, truststore password | Compose secrets, secret manager, or Git-ignored local files with restricted permissions | Provisioned per environment; **not** required to share identical secret values |
| Runtime state | Artemis journal/bindings, Classic KahaDB, pending queues | Named volumes/snapshots/backups; explicit reset rules | Explicitly decide between "clean lab" and "restored data" |
| Java client | `artemis-jakarta-client:2.57.0`; JDK 17 | Record dependency versions and JDK; lock transitive dependencies if needed | Compile and run with the pinned stack |

**Reproducible configuration** means producing a broker with expected behavior from the same config source, software versions, and valid inputs. **Reproducible data** is a separate problem: if you need to keep pending messages, transactions, durable subscriptions, or delivery history, you must follow proper backup and restore procedures. Creating a clean volume will not recreate prior backlog.

### Three Layers Affecting Test Outcomes

```text
Git commit + image digest + JMS/JDK versions
                  │
                  ▼
       Declared broker configuration
  (queues, topics, routing, DLQ, ACL, TLS)
                  │
      Independently provisioned secrets
                  │
                  ▼
     Broker instance and data volume
                  │
                  ▼
   Java producer/consumer + test suite
                  │
                  ▼
    Behavioral and version evidence
```

## 3. Selecting the Right Product Image and Pinning Versions

Apache ActiveMQ **Classic** and **Artemis** are two distinct brokers. They have different configuration mechanisms, storage engines, and native clients. A Classic `activemq.xml` cannot simply be renamed `broker.xml` for Artemis to understand.

| Characteristic | ActiveMQ Classic | Apache Artemis |
|---|---|---|
| Official reference image | `apache/activemq`; check available tags on Docker Hub | `apache/artemis`; e.g., tag `2.57.0-alpine` |
| Illustrative release | Classic 6.4.0 | Artemis 2.57.0 |
| Broker JDK | Classic 6.4.0 documents Java 17, 21, 25 | Artemis 2.57.0 requires Java 17 or higher |
| Typical config | `conf/activemq.xml`, JAAS, property files | `etc/broker.xml`, `bootstrap.xml`, `artemis-users.properties`, `artemis-roles.properties` |
| Persistence | Typically KahaDB; configured via `persistenceAdapter` | Journal, bindings, paging, etc. in instance data directory |
| Java API in examples | Classic 6.x uses `jakarta.jms`, OpenWire `activemq-client` | Artemis Jakarta client `artemis-jakarta-client`, typically Core protocol |

**Tags and digests are different:**

- `apache/artemis:2.57.0-alpine` identifies a **tag that a registry can update**; better than `latest` for identifying the software line, yet not an immutable lock.
- `apache/artemis@sha256:<digest>` identifies image content by the registry-assigned digest. If that exact digest is unavailable, image pulling fails rather than silently pulling a newer image.
- A digest may represent a multi-arch manifest or a single-architecture manifest. When investigating discrepancies, record both the digest **and** `linux/amd64`/`linux/arm64`.

**How to create a lock file safe to commit to Git:**

```bash
# Initially pull the chosen release tag.
docker pull apache/artemis:2.57.0-alpine

# Read the actual repo digest after pulling.
docker image inspect apache/artemis:2.57.0-alpine \
  --format '{{index .RepoDigests 0}}'
```

If the output is `apache/artemis@sha256:...`, copy **the entire string** into `.env.lock`:

```dotenv
# .env.lock — contains NO passwords; safe to store in Git.
# Replace <ACTUAL_DIGEST> with the 64 hex characters from inspect.
ARTEMIS_IMAGE=apache/artemis@sha256:<ACTUAL_DIGEST>
```

Do not run with the placeholder string above; replace it with the retrieved digest. When upgrading versions, create a Git change containing both the new digest and test results. In strict environments, also pin the JDK/build-tool image, Maven dependencies, and platform; the broker digest alone does not pin the JDK running on the developer's machine.

## 4. Lab Structure

All code blocks in the following sections are **sample contents for you to create in a separate lab project**. The filenames in the tree below illustrate the intended layout; there is no need to store broker runtime data in the repository.

```text
activemq-repro-lab/
├── compose.yaml                    # safe to commit
├── .env.lock                      # safe to commit: IMAGE digest, no secrets
├── .gitignore                     # safe to commit
├── config/
│   └── artemis/
│       └── broker.xml            # safe to commit: full reviewed file
├── secrets/
│   └── artemis_admin_password    # DO NOT commit
└── app/
    ├── pom.xml                   # pins Java dependencies and Maven plugins
    └── src/main/java/lab/
        └── RoundTrip.java        # JMS integration smoke test
```

Minimal `.gitignore`:

```gitignore
/secrets/
/runtime/
/.env
/.env.local
*.key
*.p12
*.jks
```

If `secrets/` was ever committed previously, adding `.gitignore` **does not** remove the secret from Git history. You must revoke/rotate the exposed secret, clean history per team policy, and prevent CI/logs from continuing to leak that value. For TLS keys, also ensure backups and pipeline artifacts do not expose private keys.

## 5. Hands-On Compose: Artemis with Pinned Image and File-Based Secret

This example **runs on a lab machine** and is not a default production template. It uses the official Artemis image, a single broker instance with a state volume, ports published only on localhost, mounted configuration files, and a password provisioned via a Compose secret.

**`compose.yaml`:**

```yaml
name: activemq-repro-lab

services:
  broker:
    image: ${ARTEMIS_IMAGE:?ARTEMIS_IMAGE must be set by .env.lock}
    environment:
      ARTEMIS_USER: labadmin
      ANONYMOUS_LOGIN: "false"

    # The Artemis image expects ARTEMIS_PASSWORD, and does not have
    # ARTEMIS_PASSWORD_FILE by default. The wrapper reads the secret file at startup.
    entrypoint: ["/bin/sh", "-eu", "-c"]
    command:
      - |
        ARTEMIS_PASSWORD="$$(cat /run/secrets/artemis_admin_password)"
        [ -n "$$ARTEMIS_PASSWORD" ] || {
          echo "Empty broker password" >&2
          exit 1
        }
        export ARTEMIS_PASSWORD
        exec /docker-run.sh run

    secrets:
      - artemis_admin_password

    ports:
      - "127.0.0.1:61616:61616"   # messaging: localhost of lab machine only
      - "127.0.0.1:8161:8161"     # management console: localhost only

    volumes:
      - artemis_instance:/var/lib/artemis-instance
      - ./config/artemis:/var/lib/artemis-instance/etc-override:ro

    restart: unless-stopped

secrets:
  artemis_admin_password:
    file: ./secrets/artemis_admin_password

volumes:
  artemis_instance:
```

**Why use `$$` in `command`?** Docker Compose interpolates a single `$` when parsing YAML. Writing `$$ARTEMIS_PASSWORD` and `$$(...)` ensures `$` is passed intact to the shell **inside** the container. Meanwhile, `${ARTEMIS_IMAGE:?...}` is intentionally interpolated by Compose from the lock file.

**Why mount those exact two paths?**

- `/var/lib/artemis-instance` contains Artemis's instance, runtime configuration, journal, and bindings; a named volume preserves data across container stops or recreates.
- `/var/lib/artemis-instance/etc-override` is the mechanism supported by the Artemis image to copy user configs into `etc` at startup. The host's `config/artemis` directory must contain a **complete `broker.xml` file**, not fragmented XML snippets. Mounting read-only prevents the broker from modifying the host original.
- The Compose secret mounts at `/run/secrets/artemis_admin_password` instead of placing the value directly in `compose.yaml` or `docker compose config`. Compose requires read permission on the host source file to mount it.

**Security limits to understand clearly:** the wrapper must transfer the secret from the file into `ARTEMIS_PASSWORD` because that is the published initialization interface of the Artemis image. The secret does not appear as a literal in Compose's `environment`, yet it can still appear in process environment variables and user initialization files; it **does not** provide the isolation of a native secret manager integration. Keep host/daemon/container access restricted, do not enable shell tracing `set -x`, and do not log environment variables. In production environments prohibiting secrets in env/process arguments, provision accounts via an approved secret manager or provisioning pipeline instead of this illustrative wrapper.

### 5.1. Preparing the Local Secret

On Bash/Linux/macOS:

```bash
mkdir -p config/artemis secrets
umask 077
read -r -s -p 'Broker admin password: ' LAB_BROKER_PASSWORD
printf '\n'
printf '%s' "$LAB_BROKER_PASSWORD" > secrets/artemis_admin_password
unset LAB_BROKER_PASSWORD
chmod 600 secrets/artemis_admin_password
```

**If running Docker Engine directly on Linux:** the Alpine Artemis image runs its process as a non-root user (often UID/GID `1001`). A Compose secret from `file:` retains source file permissions due to bind-mounting; `chmod 600` only permits the host owner to read it and can cause `Permission denied` inside the container. Before `up`, inspect the **actual UID/GID of the pinned image** and grant read permission specifically to the container UID via ACL:

```bash
# Inspect the numeric UID/GID of the default user in the exact pinned image.
docker compose --env-file .env.lock run --rm --no-deps \
  --entrypoint /bin/sh broker -c id

# Example when id reports uid=1001; requires filesystem POSIX ACL support.
setfacl -m u:1001:r secrets/artemis_admin_password
getfacl secrets/artemis_admin_password
```

If your machine lacks `setfacl`, you can grant read access to the container GID by changing the file's group (for example `sudo chgrp 1001 secrets/artemis_admin_password` and `chmod 640 secrets/artemis_admin_password`). Only apply this after confirming the UID/GID; never work around it with `chmod 644`, which lets every local host user read the password. With rootless Docker/user namespaces or Docker Desktop, UID mapping rules differ: test read permissions in your actual environment. Likewise, ensure `config/artemis` allows the container user to read configuration files.

Use a strong password dedicated to the lab. Reading in hidden mode avoids recording the password in shell history; never run `echo 'password' > ...` in a logged terminal. On Windows, create a UTF-8 file **without BOM**, inspect host ACLs on the source file, and verify Docker Desktop has read access to the shared directory. `chmod 600` is a POSIX command and does not apply literally to Windows ACLs.

A Compose secret with `file:` in local Docker Compose is bind-mounted from a host file; it does **not** mean the secret lives solely in memory or is encrypted in a centralized secret vault. Protect the development machine, backups, file permissions, and CI systems alike.

### 5.2. Starting Up and Extracting the Baseline Config from the Pinned Image

Initially, `config/artemis/` can be empty; the image creates the broker instance with its default config inside the named volume. Run from the lab root directory:

```bash
# Validate Compose structure and referenced image.
docker compose --env-file .env.lock config --quiet
docker compose --env-file .env.lock config --images

# Create instance. Read logs to see when the broker finishes starting.
docker compose --env-file .env.lock up -d
docker compose --env-file .env.lock logs --tail=100 broker

# Extract the FULL broker.xml generated by the exact running image.
docker compose --env-file .env.lock cp \
  broker:/var/lib/artemis-instance/etc/broker.xml \
  ./config/artemis/broker.xml
```

After copying, **inspect the file before committing**, especially fields related to cluster credentials, bind addresses, paths, secrets, or any insecure defaults. User/password credentials are usually stored by Artemis in other authentication files inside the instance; do not copy the entire `etc` directory containing user files and private keys into Git.

Edit `config/artemis/broker.xml` as in section 6 and apply with:

```bash
docker compose --env-file .env.lock restart broker
docker compose --env-file .env.lock logs --tail=100 broker
```

On the next startup, the `etc-override` mechanism copies mounted files into runtime `etc`. **Do not assume the broker hot-reloads every setting just because you edited the host file**; check logs and behavior after restarting. For settings only supported at initialization time, you may need a fresh instance or a separate migration step.

## 6. Declaring Reviewable Queues, Routing, and DLQ

Open **the full `broker.xml` file you extracted**. Inside `<core>`, add to or modify **the existing `<address-settings>` and `<addresses>` sections**. Do not add duplicate top-level elements when the file already contains them.

Example content for **an entry** inside `<address-settings>`:

```xml
<address-setting match="orders.#">
  <dead-letter-address>DLQ</dead-letter-address>
  <max-delivery-attempts>3</max-delivery-attempts>
  <redelivery-delay>1000</redelivery-delay>
  <auto-create-queues>false</auto-create-queues>
</address-setting>
```

Example addresses **inside** `<addresses>`:

```xml
<address name="orders.lab">
  <anycast>
    <queue name="orders.lab"/>
  </anycast>
</address>

<address name="DLQ">
  <anycast>
    <queue name="DLQ"/>
  </anycast>
</address>
```

If the generated config already has a `DLQ` address, **edit that entry only**; do not create a duplicate with the same name. In Artemis, `ANYCAST` routes to queues, whereas `MULTICAST` typically serves topic/subscription semantics. Queue `orders.lab` is declared explicitly so tests do not depend on resource auto-creation. With `max-delivery-attempts=3` and `redelivery-delay=1000`, after failed delivery attempts per broker policy, the message moves to `DLQ` rather than looping indefinitely.

Do not place passwords in `broker.xml` or `bootstrap.xml` if they can be provisioned via a separately managed secret source. Beyond queue definitions, a reliable environment needs consistent declarations across these configuration groups, depending on test scope:

| Config group | Settings to control | Why it affects outcomes |
|---|---|---|
| Acceptor/protocol | `CORE`, `OPENWIRE`, `AMQP`, ports, bind host | Java client cannot connect if protocol/port mismatches |
| Security | `security-enabled`, authentication, authorization, roles | Queue exists, yet account lacks send/receive rights |
| Address routing | `ANYCAST`/`MULTICAST`, queues, topic subscriptions | Message can route to the wrong destination type |
| Redelivery | delay, max delivery attempts, DLQ | Same program sees different delivery counts |
| Paging/memory | `max-size-bytes`, `address-full-policy` | Producer may block, fail, or trigger paging |
| Durability | Persistent messages, journal/data volume | Data loss on restart or volume deletion |
| TLS | Keystore/truststore, TLS protocol | Local plaintext connections differ from production |

Practical rule: before applying a new `broker.xml`, review the diff and validate the entire XML against **the exact Artemis version**. The fragments above describe sections to modify, not a self-contained `broker.xml`.

## 7. Java/JMS: Verifying the Broker After Rebuilding

This example uses **JDK 17**, `jakarta.jms`, and `org.apache.artemis:artemis-jakarta-client:2.57.0`. The program reads the password directly from the local file, sends a persistent message to `orders.lab` inside a transaction, and reads it back after committing. It simultaneously verifies credentials, Core protocol, destination configuration, and basic JMS transactions.

**`app/pom.xml`:**

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>lab.messaging</groupId>
  <artifactId>artemis-config-repro-lab</artifactId>
  <version>1.0.0</version>

  <properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
  </properties>

  <dependencies>
    <dependency>
      <groupId>org.apache.artemis</groupId>
      <artifactId>artemis-jakarta-client</artifactId>
      <version>2.57.0</version>
    </dependency>
  </dependencies>

  <build>
    <plugins>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-compiler-plugin</artifactId>
        <version>3.14.1</version>
      </plugin>
      <plugin>
        <groupId>org.codehaus.mojo</groupId>
        <artifactId>exec-maven-plugin</artifactId>
        <version>3.5.1</version>
        <configuration>
          <mainClass>lab.RoundTrip</mainClass>
        </configuration>
      </plugin>
    </plugins>
  </build>
</project>
```

**`app/src/main/java/lab/RoundTrip.java`:**

```java
package lab;

import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSContext;
import jakarta.jms.Queue;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.UUID;

public class RoundTrip {
    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                "Usage: RoundTrip <password-file>");
        }

        // File provided by caller; do not hardcode password in code.
        String password = Files.readString(
            Path.of(args[0]), StandardCharsets.UTF_8);
        if (password.isEmpty()) {
            throw new IllegalArgumentException("Password file is empty");
        }

        String payload = "order-" + UUID.randomUUID();
        ActiveMQConnectionFactory factory =
            new ActiveMQConnectionFactory("tcp://localhost:61616");

        try {
            try (JMSContext context = factory.createContext(
                    "labadmin", password, JMSContext.SESSION_TRANSACTED)) {
                Queue queue = context.createQueue("orders.lab");

                context.createProducer()
                    .setDeliveryMode(DeliveryMode.PERSISTENT)
                    .send(queue, payload);

                // Messages in a local transaction take effect only after commit.
                context.commit();

                String received = context.createConsumer(queue)
                    .receiveBody(String.class, 5_000L);
                if (!payload.equals(received)) {
                    context.rollback();
                    throw new IllegalStateException(
                        "Message mismatch or timeout: " + received);
                }

                // Acknowledge the received message in the transacted session.
                context.commit();
                System.out.println("PASS: " + payload);
            }
        } finally {
            factory.close();
        }
    }
}
```

Run from the **lab root directory** after broker logs indicate readiness:

```bash
java -version
mvn -version
mvn -f app/pom.xml -q compile exec:java \
  -Dexec.args=secrets/artemis_admin_password
```

The secret path in the command is on the host, **not** `/run/secrets/...` inside the container. If you run Java from another container, provision the secret to that container via Compose and change the URI to `tcp://broker:61616` on the same Docker network. This example uses the admin user to minimize role-setup steps in the lab; real systems require separate producer/consumer accounts with least-privilege permissions.

A single `PASS: order-...` output proves the queue and transaction happy path, **not** redelivery/DLQ, durable topic subscriptions, TLS, heavy load, or broker crash recovery. Those require separate integration tests.

### 7.1. Testing Redelivery and DLQ After the Smoke Test

Create a consumer using `JMSContext.SESSION_TRANSACTED`, read a message, and call `rollback()` instead of `commit()`. Send a new message, receive and roll back repeatedly, record `JMSXDeliveryCount` and the interval between deliveries, and then use a consumer on queue `DLQ` to confirm the message moved there. With the config in section 6, verify at minimum:

- The message does not disappear immediately after the first rollback.
- Delays and delivery counts match expectations from `redelivery-delay` / `max-delivery-attempts`.
- The message appears in `DLQ` and does not cycle endlessly in `orders.lab`.
- Restarting the broker with the volume preserved does not lose committed persistent messages.

Ensure the broker has proper permissions/definitions for `DLQ`, and generate unique identifiers in tests so they do not accidentally consume messages from other tests. Do not use `AUTO_ACKNOWLEDGE` to evaluate rollback: that mode does not create a transaction.

## 8. Distinguishing Initial Secrets from Account Changes After an Instance Exists

This point is easily overlooked when evaluating whether an environment is "reproducible."

1. The **first time** the Artemis image creates `/var/lib/artemis-instance`, `ARTEMIS_USER` and `ARTEMIS_PASSWORD` are used to create the initial admin user.
2. Subsequent containers reuse the named volume containing the existing instance; changing `secrets/artemis_admin_password` in Compose **does not** update the password stored inside the broker's authentication store.
3. If the host secret file changes without updating the user in the instance, the Java smoke test can fail with an authentication error even though Compose restarted cleanly.
4. To actually rotate passwords, follow Artemis's user-management procedure (update credentials in the auth backend, update secrets in a safe order, verify new clients, revoke old credentials). Never delete data to "reset a password" in an environment that needs message preservation.

When building a **brand-new** lab environment, you can use a new project name/volume and run the provisioning step once. In long-lived environments, treat identity stores and broker data as assets requiring controlled backups and migrations.

### Compose Secrets Do Not Solve All Security Concerns

| Risk | Mitigation |
|---|---|
| Secrets leaked via Git, CI artifacts, or debug logs | Git ignore, secret scanners, never log values, never print `env`/`printenv` |
| Host secret file readable by unrelated users | ACLs/permissions, protected disks/backups, secret manager in production |
| Secret exported into process environment | Use init wrapper only in lab; production uses an appropriate credential provider |
| Broker exposes console/messaging ports on network | Bind `127.0.0.1` in lab; firewall, TLS, and role-based auth in production |
| Shared credentials across all producers/consumers | Separate users and roles; grant `send`/`consume` per address |
| Host secret rotated while broker still holds old value | Server credential update procedure and required restart/refresh; rerun smoke test |
| Backups containing private keys, user files, journals | Encrypt backups, restrict access, and enforce retention |

**TLS:** When advancing to network testing or production, ensure transport connectors/acceptors require TLS and Java clients trust certificates matching the hostname. Mount keystores/truststores with least privilege; never bake private keys into Docker images or push them to Git. Keystore passwords are also distinct secrets, not literals in YAML.

## 9. Applying the Same Principles to ActiveMQ Classic

Classic does not read `/var/lib/artemis-instance/etc-override` and does not use Artemis's `broker.xml` format. The paths to manage are `conf/activemq.xml` in the Classic distribution, along with `login.config`, `users.properties`, `groups.properties`, or whichever authentication files the setup uses.

**An illustrative `activemq.xml` snippet, placed within a complete Classic config file for the exact release:**

```xml
<broker xmlns="http://activemq.apache.org/schema/core"
        brokerName="classic-lab"
        persistent="true">
  <persistenceAdapter>
    <kahaDB directory="${activemq.data}/kahadb"/>
  </persistenceAdapter>

  <transportConnectors>
    <transportConnector name="openwire"
      uri="tcp://0.0.0.0:61616?maximumConnections=100&amp;wireFormat.maxFrameSize=10485760"/>
  </transportConnectors>
</broker>
```

In a real Classic configuration, the full file also includes Spring beans, security plugins, policies, management, and web console settings; do not replace the default file solely with the snippet above. If enabling `jaasAuthenticationPlugin`, supply `login.config`, user/role files, and proper authorization while removing default credentials. Classic may expose OpenWire unencrypted by default; use localhost ports in labs and TLS over untrusted networks.

Java client dependency for Classic:

```xml
<!-- Classic 6.4.x: uses Jakarta Messaging / jakarta.jms -->
<dependency>
  <groupId>org.apache.activemq</groupId>
  <artifactId>activemq-client</artifactId>
  <version>6.4.0</version>
</dependency>
```

```java
import jakarta.jms.JMSContext;
import org.apache.activemq.ActiveMQConnectionFactory;

ActiveMQConnectionFactory factory =
    new ActiveMQConnectionFactory("tcp://localhost:61616");
try (JMSContext context = factory.createContext("labuser", password)) {
    context.createProducer().send(
        context.createQueue("orders.lab"), "order-001");
}
```

For Classic **5.x**, the standard `activemq-client` artifact uses `javax.jms`, whereas `activemq-client-jakarta` is a separate option for Jakarta applications connecting remotely to a Classic 5.x broker. Choosing the wrong namespace causes compile/classpath errors even when the server and port are right.

When setting up a reproducible Classic lab, still pin the `apache/activemq` image by digest after confirming the tag exists; mount **the exact config path for that image**; place KahaDB in a separate volume; keep JAAS secrets out of Git; and run an OpenWire smoke test plus restart/redelivery tests. **Do not reuse Artemis Compose files/images/paths merely by changing the image name.**

## 10. Re-Running and Verifying Reproducibility

### 10.1. From a Fresh Checkout

1. Check out the exact commit containing `compose.yaml`, `.env.lock`, `config/artemis/broker.xml`, `pom.xml`, and the Java program.
2. Prepare Docker/Compose and JDK 17 matching the versions pinned by the team; confirm CPU architecture.
3. Provision a fresh secret into `secrets/artemis_admin_password` through a trusted channel; ensure the file is not tracked by Git.
4. Run `docker compose --env-file .env.lock config --quiet` and `config --images`; verify the image points to the expected digest.
5. Start the broker with a **clean volume** for a clean-room test; read startup logs without confusing "container running" with "broker ready."
6. Run `RoundTrip` and queue/topic, rollback, DLQ, and restart test suites; record results and timings.
7. Record the exact image digest, JDK, Maven dependencies, `broker.xml` hash, and Git commit in the test report.

### 10.2. Verifying Applied Configuration

```bash
# Confirm Compose points to the pinned image and expected mounts.
docker compose --env-file .env.lock config --images
docker compose --env-file .env.lock config --quiet

# Check logs: broker loads config, queue can be created, no auth errors.
docker compose --env-file .env.lock logs --tail=200 broker

# Hash host file to attach to test results.
sha256sum config/artemis/broker.xml

# Compare file used by the broker with the Git copy (after startup).
docker compose --env-file .env.lock exec broker \
  cmp /var/lib/artemis-instance/etc/broker.xml \
      /var/lib/artemis-instance/etc-override/broker.xml
```

`cmp` depends on utilities available in the image; if a minimal image lacks `cmp`, use `docker compose cp` to extract the runtime copy to a temporary test directory **outside Git** and compare on the host. If the host file was just edited without restarting, this discrepancy is a signal to investigate.

### 10.3. Distinguishing Restart from Clean-Room

| Operation | Can configuration change? | Do old messages/journals remain? | Purpose |
|---|---|---|---|
| `docker compose restart broker` | Reloaded per startup/override rules | **Remain** in named volume | Test restart with existing state |
| `docker compose down` then `up -d` | New container from pinned image and mounts | **Remain** because volume persists | Test container recreation |
| Running same Compose with **different project name** and fresh volume | Built from scratch using source config | **No** old messages | Clean-room verification |
| `docker compose down -v` | Deletes project named volume | **Lost** journals, bindings, initial credentials | Use only in disposable labs |

A clean way to test without disturbing the current project is to stop the project holding ports 61616/8161, then run under a new project name:

```bash
docker compose --env-file .env.lock down

# -p creates a distinct project/volume namespace even when compose.yaml sets name.
docker compose -p artemis-clean-check --env-file .env.lock up -d
docker compose -p artemis-clean-check --env-file .env.lock logs --tail=100 broker

# Run RoundTrip, verify DLQ/transactions, record results.

# Clean up the test project only after confirming no data needs to be kept.
docker compose -p artemis-clean-check --env-file .env.lock down -v
```

If the password was changed on the host after the original project's instance was created, the clean-room test using the new password works with the newly created user, while the original project may still use the old credentials. That indicates **state drift**, not a wrong image digest.

### 10.4. Reproducibility Report Template

| Artifact | Sample value to fill in | How to verify |
|---|---|---|
| Git commit | `<commit-sha>` | `git rev-parse HEAD` |
| Broker image | `apache/artemis@sha256:<digest>` | `docker compose ... config --images` |
| CPU architecture | `linux/amd64` or `linux/arm64` | `docker info` or inspect container |
| Application JDK | `17.x` | `java -version` |
| Java JMS dependency | `artemis-jakarta-client:2.57.0` | `mvn -f app/pom.xml dependency:tree` |
| Config hash | `sha256:<hash-of-broker.xml>` | `sha256sum` or `Get-FileHash` |
| Secret identity | `lab-admin-secret/v2` (**name and version** only, never the value) | Secret manager or provisioning log |
| Runtime state | `fresh-volume` / `restored-snapshot-2026...` | Record volume/snapshot |
| Smoke test | `PASS/FAIL` with message ID | `RoundTrip` output |
| Behavioral tests | ack, rollback, DLQ, restart | Logs and automated assertions |

When a teammate cannot reproduce the lab, compare in order: **image digest → architecture/JDK → config file hash → volume state → secret identity/version → client dependencies → test results**. This is faster than randomly tweaking settings until a message happens to pass through.

## 11. Upgrading Images and Configs While Controlling Risk

Every image change should be treated as a potentially behavior-changing event:

1. Record the initial state and back up data if messages/transactions must be preserved; in labs, test with a fresh volume first.
2. Pick a **new release tag**, read the release notes and migration guide for that Classic/Artemis version, and verify Java/JMS client compatibility.
3. Pull the new image, capture the actual digest, update `.env.lock`, and make required config updates in the same pull request/commit.
4. Spin up a **separate test project with a clean volume**, run smoke tests, rollback/redelivery/DLQ, TLS, and restarts; also test against a data snapshot if the upgrade must read old journals.
5. Only after passing should you plan rollout to environments with real data; avoid upgrading a broker directly on its sole volume under the assumption that the old image can still read a migrated journal.

One commonly overlooked config difference: changing `max-delivery-attempts=3` to `5` changes error-handling policy; the same producer/consumer will see messages arrive in the DLQ later. Changing `ANONYMOUS_LOGIN=false` to `true` changes the security model; it should never be treated as "just a Docker tweak."

## 12. Common Error Reference

| Symptom | Likely cause | How to check and fix |
|---|---|---|
| `docker compose config` reports missing `ARTEMIS_IMAGE` | Forgot `--env-file .env.lock` or missing key | Inspect lock file, digest value, and Compose flags |
| Broker still uses old config | Host file not copied to runtime `etc`, or setting needs restart | Read `broker.xml` inside instance, compare `etc` / `etc-override`, restart |
| Image pull fails by digest | Digest truncated/mistyped or unavailable in registry/platform | Re-fetch digest from the right registry/tag/arch; do not switch to `latest` just to "make it run" |
| Compose runs but 61616 refuses connections | Broker not ready, host port occupied, wrong acceptor protocol | Inspect logs, `ports`, Core acceptor, and Java URI |
| Java `JMSSecurityException` after editing password file | Existing instance still holds old credentials | Update broker user via admin procedure; do not delete volumes holding required data |
| `AddressDoesNotExist` or message not received | Queue undefined or wrong `ANYCAST`/`MULTICAST` routing | Check `addresses`, `auto-create-queues`, user permissions |
| Recreating container leaves old messages | Named volume persisted as designed | Use a new project/volume for clean-room tests instead of manually deleting messages |
| Removing container loses messages | Volume not mounted properly or ran `down -v` | Use volumes and backups; flag destructive commands |
| Artemis client fails connecting to Classic | Core protocol differs from OpenWire | Use matching client/protocol or an appropriate AMQP bridge/provider |
| Client throws `ClassNotFoundException` `jakarta.jms` | Mixing `javax.jms` and Jakarta `jakarta.jms` | Inspect Maven artifacts and dependency tree |

## 13. Lab Acceptance Criteria

An environment can be called **reproducible in configuration and behavior** when:

- The same commit + image digest + platform produces the exact same software and reviewed configuration; no reliance on mutable `latest` tags.
- No real passwords/private keys exist in Git, Dockerfiles, Compose files, logs, or reports; secrets are provisioned separately with proper permissions.
- Queue/topic, routing, redelivery, and DLQ configs are declared explicitly; no reliance on manual clicks in the web console.
- Java producers/consumers use pinned API/JDK/client versions, send persistent messages, and verify commit/receive success.
- Rollback, DLQ, and restart tests confirm behavior beyond the happy path.
- Testing on a **fresh volume** yields the same expected outcome; when restoring state, the snapshot source and recovery steps are recorded separately.

For ActiveMQ Classic and Artemis, this approach turns a lab from a container that "happens to run on my machine" into **an environment with clear configuration sources, inputs, versions, and test evidence that anyone else can reproduce**.

## Official References

1. [Apache Artemis – Docker](https://artemis.apache.org/components/artemis/documentation/latest/docker.html): official image, `ARTEMIS_USER`/`ARTEMIS_PASSWORD`, instance paths, and `etc-override`.
2. [Apache Artemis – Downloads](https://artemis.apache.org/components/artemis/download/): version 2.57.0, Java 17+ requirement, and distribution verification instructions.
3. [Apache Artemis – Using the Server](https://artemis.apache.org/components/artemis/documentation/latest/using-server.html): broker instance layout, `broker.xml`, and startup configuration.
4. [Docker Docs – Manage secrets securely in Compose](https://docs.docker.com/compose/how-tos/use-secrets/): mounting secrets at `/run/secrets` and per-service scoping.
5. [Apache Artemis – Message Redelivery and Undelivered Messages](https://artemis.apache.org/components/artemis/documentation/latest/undelivered-messages): retry, rollback, dead-letter addresses, and delivery attempt limits.
6. [Docker Compose – Secrets specification](https://docs.docker.com/reference/compose-file/services/#secrets): bind-mount behavior, permissions on secret files, and environment-dependent limits.
7. [Apache ActiveMQ Classic – Docker image](https://activemq.apache.org/components/classic/documentation/docker-image) and [download/Java compatibility](https://activemq.apache.org/components/classic/download/).
8. [Apache ActiveMQ Classic – default activemq.xml](https://github.com/apache/activemq/blob/main/assembly/src/release/conf/activemq.xml): broker structure, `transportConnector`, KahaDB, and security hints.
