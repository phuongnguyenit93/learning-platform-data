# Starting Standalone ActiveMQ Classic and Identifying `activemq.xml`

> **Chapter:** Lab Setup  
> **Scope:** Apache ActiveMQ **Classic** running standalone (*standalone broker*) and verifying which configuration is actually in effect. Classic and Artemis are two different broker lines; `activemq.xml` in this guide belongs to Classic, not Artemis's `broker.xml`.

ActiveMQ Classic is an intermediary message broker where **producers** send messages to **queues/topics** and **consumers** connect to receive and acknowledge messages. Before practicing acknowledgment, transactions, redelivery, or dead-letter queues (DLQ), you need a running broker and must know **precisely which configuration file it loaded**. The difference between "`conf/activemq.xml` exists on disk" and "the Java process is actually using that file" is the focus of this guide.

This lab uses the Apache ActiveMQ Classic `.zip`/`.tar.gz` distribution running directly on the host without Docker, plus a Java/JMS client for end-to-end verification.

## 1. Learning Outcomes

After completing this guide, you will be able to:

1. Distinguish `ACTIVEMQ_HOME` (installation directory), `ACTIVEMQ_BASE` (instance directory, if separated), and `ACTIVEMQ_CONF` (configuration directory used by the launcher).
2. Start and stop ActiveMQ Classic in `console` mode; understand how it differs from background `start`.
3. Locate `activemq.xml` and verify **which file the broker actually loaded**.
4. Cross-check the **OpenWire/JMS** port and the **web console** port from configuration, logs, and sockets.
5. Run a Java/JMS program that sends a message to a queue, receives it, and acknowledges it.
6. Troubleshoot wrong directories, port conflicts, incompatible JVMs, credentials, and locked data stores.

## 2. Lab Environment Diagram

```mermaid
flowchart LR
    P["Java/JMS client<br/>producer + consumer"] -->|"tcp://127.0.0.1:61616"| B["ActiveMQ Classic broker"]
    X["activemq.xml<br/>broker + connector"] -.->|"loaded at startup"| B
    B --> Q["Queue: lab.classic.quickstart"]
    B --> T["Topic: subsequent lessons"]
    W["Browser<br/>127.0.0.1:8161/admin"] -->|"HTTP if console is enabled"| B
```

| Common value | Role | Where to verify |
|---|---|---|
| `tcp://127.0.0.1:61616` | **OpenWire** endpoint for ActiveMQ Classic JMS clients. | `transportConnectors` in the running broker config, logs, and sockets. |
| `http://127.0.0.1:8161/admin/` | Web console if configured and enabled. | Web/Jetty component (typically `conf/jetty.xml`), logs, and HTTP response. |
| `conf/activemq.xml` | Default broker configuration file typically included in the Classic distribution. | Must be cross-checked against the launcher/instance and configuration loading logs. |
| `data/` | Persistent data storage area, plus logs depending on version and configuration. | `dataDirectory`, persistence adapter, instance directory. |

**Ports 61616 and 8161 do not serve the same function.** One port can be active while the other is disabled. Values can also differ if an operator has customized the configuration.

## 3. Preparing the Environment

### 3.1. Requirements

- **Java:** A JDK compatible with the ActiveMQ Classic version in use. For the Maven/Java example below, you can use **JDK 17** with a compatible Classic **5.18.x** release. Check the Java requirements for your **specific release** before running.
- **Broker:** Apache ActiveMQ **Classic** binary distribution, such as the 5.18.x branch for the lab. Use patched and supported versions in real deployment environments.
- **Maven:** Maven 3.x for the Java/JMS smoke test.
- **Network:** No other process occupying the ports defined in `activemq.xml`, typically 61616 and 8161.
- **Write permissions:** The user running the broker has write permission to the data and log directories.

Check Java and Maven in a terminal:

```bash
java -version
javac -version
mvn -version
```

If the launcher's `java` differs from the JVM used by Maven, check `JAVA_HOME` and `PATH`. `UnsupportedClassVersionError` usually comes from a mismatch between bytecode version and runtime.

### 3.2. Downloading and Extracting Classic

Download the archive from the [official Apache ActiveMQ Classic download page](https://activemq.apache.org/components/classic/download/). Choose the `.zip` or `.tar.gz` matching your desired version.

**Linux/macOS:**

```bash
# Replace the filename with the actual downloaded archive.
tar -xzf apache-activemq-5.18.x-bin.tar.gz
cd apache-activemq-5.18.x
pwd
```

**Windows PowerShell:**

```powershell
# Replace the archive name and directory with the actual version.
Expand-Archive -LiteralPath .\apache-activemq-5.18.x-bin.zip -DestinationPath .
Set-Location .\apache-activemq-5.18.x
Get-Location
```

`5.18.x` is only a **placeholder**: do not paste this name literally when the actual file has a concrete version number like `5.18.4`. From this point on, commands using relative paths assume the terminal is in the root directory of the distribution.

### 3.3. Structure to Recognize

A typical Classic distribution has a structure similar to:

```text
apache-activemq-<version>/
├── bin/
│   ├── activemq                   # Unix-like launcher
│   └── activemq.bat               # Windows launcher in releases that include this file
├── conf/
│   ├── activemq.xml               # default broker configuration
│   └── jetty.xml                  # web console configuration, if present
├── data/                          # data and logs depending on configuration
├── lib/
└── webapps/                       # web applications, depending on version
```

Some Windows distributions include additional scripts under `bin/win64`. If you do not see `bin/activemq.bat`, check the launcher for the exact release you downloaded; do not substitute the Artemis startup command.

## 4. Starting the Standalone Broker in Console Mode

For the lab, running in **foreground console** mode makes startup logs, error messages, and the shutdown process clearly visible. Open a terminal at the root of the Classic distribution.

**Linux/macOS:**

```bash
./bin/activemq console
```

**Windows PowerShell:**

```powershell
Test-Path .\bin\activemq.bat
.\bin\activemq.bat console
```

If `Test-Path` returns `False`, locate the right packaged launcher before running. Upon successful startup, the console displays broker information, initialized transport connectors, and a message equivalent to **broker started**. The exact log wording varies by version; read the content and exceptions rather than relying on a single fixed string.

While this terminal remains attached to the broker:

1. Keep the console terminal open.
2. Open **another** terminal to check ports and run the Java/JMS client.
3. When you want to stop, return to the broker terminal and press **Ctrl+C**, waiting for the broker and data store to close completely.

### 4.1. Running in the Background After Testing Console Mode

The Classic launcher on Unix-like systems typically provides:

```bash
./bin/activemq start
./bin/activemq status
./bin/activemq stop
```

The `start` mode runs in the background, so it does not display all logs in real time like `console`. On Windows, background execution/service installation depends on the scripts and Windows service wrapper of each release; for this guide, `console` is all you need. Do not run a console process and a background process on the same ports/data directory.

A "start invoked" message only shows that the launcher command was called; check logs and ports before considering the broker ready.

## 5. Identifying the Effective `activemq.xml`

You must answer three questions in order: **Where is the file located? Which configuration directory does the launcher choose? Which exact file did the broker load?**

### 5.1. Inspecting the Default Configuration File

**Linux/macOS:**

```bash
pwd
ls -l conf/activemq.xml
grep -nE 'brokerName|transportConnector|dataDirectory' conf/activemq.xml
```

**Windows PowerShell:**

```powershell
Get-Location
Get-Item .\conf\activemq.xml
Select-String -Path .\conf\activemq.xml `
    -Pattern 'brokerName|transportConnector|dataDirectory'
```

These commands confirm the **file exists** and show several key XML tags. They are **not enough** to prove that the JVM is using that file.

### 5.2. Distinguishing HOME, BASE, and CONF

| Variable/Component | Meaning |
|---|---|
| `ACTIVEMQ_HOME` | Classic installation directory; usually contains `bin` and `lib`. |
| `ACTIVEMQ_BASE` | Instance-specific state directory when separated from HOME; can contain `conf`/`data`. |
| `ACTIVEMQ_CONF` | Configuration directory used by the launcher script; may be derived from BASE. |
| `activemq.xml` | XML broker resource via Spring/XBean; can come from the default directory or a custom URI. |

Check current environment variables.

**Linux/macOS:**

```bash
printf 'ACTIVEMQ_HOME=%s\n' "$ACTIVEMQ_HOME"
printf 'ACTIVEMQ_BASE=%s\n' "$ACTIVEMQ_BASE"
printf 'ACTIVEMQ_CONF=%s\n' "$ACTIVEMQ_CONF"
```

**Windows PowerShell:**

```powershell
$env:ACTIVEMQ_HOME
$env:ACTIVEMQ_BASE
$env:ACTIVEMQ_CONF
```

**Do not equate a new terminal's environment variables with the configuration of a Windows Service, a `systemd` unit, or an already-running broker.** A service may start with a different environment and working directory.

### 5.3. Verifying from the Launcher and Actual Logs

Proceed in order:

1. Stop your **lab-specific** instance if it was already running, to avoid mistaking an old broker for the current one.
2. Re-run `console` from the intended directory.
3. Observe the beginning of the log, looking for a message equivalent to `Loading message broker from ...`, an `xbean:...` URI, or the `conf` path passed by the launcher.
4. Cross-check the URI/path against HOME, BASE, CONF, the current working directory, and the filename `activemq.xml`.
5. If the log only shows a relative path like `xbean:activemq.xml`, check how the launcher resolves the classpath/resource in **that specific instance**; do not draw conclusions from the filename alone.

For custom configurations, Classic releases may use an XBean URI such as:

```text
xbean:file:/absolute/path/to/custom-activemq.xml
```

This is an **example of a configuration URI format**, not a runnable command line. How the URI is passed to the launcher depends on scripts, service wrappers, and versions; an introductory lab should start with the default file and console logs.

### 5.4. Verifying with an Observable Change

Once you have confirmed which configuration is in use, you can perform a test **on a lab instance you are allowed to modify**: back up the config, stop the broker, change the `brokerName` attribute of the existing `broker` element to `classic-lab-002`, and restart. Observe the new name in logs/JMX, then revert it after the exercise. Do not add a second `broker` element.

If the change has no effect, check:

- Is another broker holding the port or running from a different path?
- Is `ACTIVEMQ_BASE` pointing to a different instance than the directory you just edited?
- Does the launcher have a custom `xbean:...` URI?
- Was the process actually restarted and did it reload the XML?
- Did an XML error cause the new startup to fail while the log you are reading is an old log?

**A file timestamp cannot replace evidence from logs and the running broker.**

## 6. Reading Key Sections of `activemq.xml`

Classic typically uses **Spring/XBean** XML configuration. The actual file may contain namespaces, beans, imports, and multiple configuration groups. Do not delete sections you do not understand and replace the entire file with a minimal snippet.

| Configuration | Role | What to observe |
|---|---|---|
| `broker` / `brokerName` | Declares the instance and identifier name. | Broker name matches logs/JMX. |
| `transportConnectors` / `transportConnector` | Endpoints and protocols for client connections. | `tcp://...` URI, connector name, and bound port. |
| `persistenceAdapter` | Message store. | For example KahaDB depending on the specific configuration. |
| `dataDirectory` | Data directory. | Writable and not shared with another instance. |
| `destinationPolicy` / `policyEntry` | Queue/topic policies. | Pending limits, resources, redelivery/DLQ depending on configuration. |
| `plugins` / security settings | Authentication/authorization. | Connect, send, and consume permissions; avoid exposing the broker to the network. |
| `networkConnectors` | Broker-to-broker connections. | Not needed for a basic standalone lab. |

Example of **a sub-section** that can be placed inside an existing broker:

```xml
<transportConnectors>
    <!-- OpenWire dedicated to local clients -->
    <transportConnector name="openwire"
                        uri="tcp://127.0.0.1:61616"/>
</transportConnectors>
```

This snippet **is not a complete `activemq.xml` file**. When testing edits, modify the connector already present in the actual file; do not add a second connector using the same port, as that can cause `Address already in use`.

### 6.1. Loopback and Bind Addresses

- `127.0.0.1:61616`: listens only on IPv4 loopback on the lab machine, suitable when clients run on the same machine.
- `0.0.0.0:61616`: listens on all IPv4 interfaces; remote access still depends on firewalls/routing/security.
- `localhost:61616`: hostname may resolve to IPv4 or IPv6 depending on OS configuration.

When the lab has no remote access requirement, prefer loopback. For shared environments, account for TLS, authentication, authorization, and firewalls.

### 6.2. Port 8161 Belongs to Web Configuration

Classic's web console typically runs on Jetty, may use `conf/jetty.xml`, and is wired into the broker via web configuration. Therefore:

- Seeing `61616` in `transportConnector` does not prove the web page on `8161` works.
- Not seeing the string `8161` in `activemq.xml` does not prove the web console has been removed.
- A broken web console does not necessarily break JMS clients over OpenWire.

A JMS smoke test can succeed without accessing the web UI.

## 7. Verifying the Broker Is Actually Listening

### 7.1. Checking Sockets and Processes

**Linux (if `ss` is available):**

```bash
ss -ltn | grep -E ':(61616|8161)([[:space:]]|$)'
```

**macOS (if `lsof` is available):**

```bash
lsof -nP -iTCP:61616 -sTCP:LISTEN
lsof -nP -iTCP:8161 -sTCP:LISTEN
```

**Windows PowerShell:**

```powershell
Get-NetTCPConnection -State Listen |
    Where-Object { $_.LocalPort -in 61616, 8161 } |
    Select-Object LocalAddress, LocalPort, OwningProcess
```

When you see a port in LISTEN state, verify that **the PID actually belongs to the lab's Classic broker**. On Windows, use `Get-Process -Id <PID>` (replace `<PID>` with the real number). On Linux, you can use `ss -ltnp` if your user has permission to view processes. Any application could occupy port 61616; LISTEN state **does not prove the OpenWire protocol or the right broker**.

### 7.2. Checking TCP/HTTP Connectivity

**PowerShell:**

```powershell
Test-NetConnection 127.0.0.1 -Port 61616
Test-NetConnection 127.0.0.1 -Port 8161
```

**Linux/macOS if `nc` is installed:**

```bash
nc -vz 127.0.0.1 61616
nc -vz 127.0.0.1 8161
```

If the web console is enabled, open `http://127.0.0.1:8161/admin/`. An HTTP 401 or login form indicates the **web server** responded, not that JMS works. Do not assume sample usernames/passwords are always enabled across all distributions; web and JMS authentication can be configured at different layers.

There are three levels of verification:

1. **Process:** The JVM is running and logs show broker startup.
2. **Socket:** The endpoint has a listener and the TCP handshake succeeds.
3. **JMS round-trip:** A client sends a message, the broker routes it, and a consumer receives and acknowledges it.

The third level is the most meaningful test for a basic integration flow.

## 8. Writing a Practical Java/JMS Smoke Test

The following code uses ActiveMQ Classic **5.x** and the `javax.jms` API common to this client line. It uses a **queue**, creates a persistent message, sends it to the standalone broker, receives it using a `JMSCorrelationID` selector, and calls `acknowledge()`. The selector helps separate each run's message from old backlog.

For **Jakarta Messaging** or the Artemis-corresponding client, choose the appropriate dependency/namespace; do not change only the `import` statements while keeping a library for a different API.

Create a Maven project on the lab machine in a directory **outside the broker installation directory**:

```text
classic-smoke-test/
├── pom.xml
└── src/main/java/lab/ClassicStandaloneSmokeTest.java
```

### 8.1. `pom.xml`

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>lab.activemq</groupId>
    <artifactId>classic-smoke-test</artifactId>
    <version>1.0-SNAPSHOT</version>

    <properties>
        <maven.compiler.release>11</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.apache.activemq</groupId>
            <artifactId>activemq-client</artifactId>
            <version>5.18.4</version>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.11.0</version>
            </plugin>
            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>3.2.0</version>
            </plugin>
        </plugins>
    </build>
</project>
```

`5.18.4` is an **example client version for reproducing the source code**, not a claim that it is the latest or suitable for production. When changing the broker version, check the compatibility matrix and update the client library accordingly. The `maven.compiler.release=11` property sets the target bytecode language level; the actual JDK running Maven must still support this level.

### 8.2. `ClassicStandaloneSmokeTest.java`

```java
package lab;

import java.util.UUID;
import javax.jms.Connection;
import javax.jms.DeliveryMode;
import javax.jms.Message;
import javax.jms.MessageConsumer;
import javax.jms.MessageProducer;
import javax.jms.Queue;
import javax.jms.Session;
import javax.jms.TextMessage;
import org.apache.activemq.ActiveMQConnectionFactory;

public final class ClassicStandaloneSmokeTest {
    private ClassicStandaloneSmokeTest() {
    }

    public static void main(String[] args) throws Exception {
        String brokerUrl = System.getenv("ACTIVEMQ_BROKER_URL");
        if (brokerUrl == null || brokerUrl.trim().isEmpty()) {
            brokerUrl = "tcp://127.0.0.1:61616";
        }

        // Authentication depends on lab broker configuration.
        // Do not hardcode credentials in source code.
        String username = System.getenv("ACTIVEMQ_USER");
        String password = System.getenv("ACTIVEMQ_PASSWORD");
        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(brokerUrl);

        Connection connection = null;
        try {
            connection = (username == null || username.isEmpty())
                    ? factory.createConnection()
                    : factory.createConnection(username, password);

            Session session = connection.createSession(
                    false, Session.CLIENT_ACKNOWLEDGE);
            Queue destination =
                    session.createQueue("lab.classic.quickstart");

            // Each run uses a unique token to avoid picking up stale messages.
            String correlationId = UUID.randomUUID().toString();
            String selector =
                    "JMSCorrelationID = '" + correlationId + "'";
            MessageConsumer consumer =
                    session.createConsumer(destination, selector);

            MessageProducer producer = session.createProducer(destination);
            producer.setDeliveryMode(DeliveryMode.PERSISTENT);
            connection.start();

            TextMessage outgoing = session.createTextMessage(
                    "Hello from ActiveMQ Classic standalone");
            outgoing.setJMSCorrelationID(correlationId);
            outgoing.setStringProperty("lab", "setup-002");
            producer.send(outgoing);
            System.out.println("SENT: " + outgoing.getText());

            Message incoming = consumer.receive(10000);
            if (!(incoming instanceof TextMessage)) {
                throw new IllegalStateException(
                        "Did not receive TextMessage within 10 seconds");
            }
            if (!correlationId.equals(incoming.getJMSCorrelationID())) {
                throw new IllegalStateException(
                        "JMSCorrelationID does not match this run");
            }

            System.out.println("RECEIVED: "
                    + ((TextMessage) incoming).getText());
            System.out.println("JMSMessageID: "
                    + incoming.getJMSMessageID());

            // Simulate business processing completion; acknowledge afterward.
            incoming.acknowledge();
            System.out.println("ACKNOWLEDGED");

            producer.close();
            consumer.close();
            session.close();
        } finally {
            if (connection != null) {
                connection.close();
            }
        }
    }
}
```

Run from the `classic-smoke-test` project directory while the broker is still running:

**Linux/macOS:**

```bash
mvn -q compile exec:java -Dexec.mainClass=lab.ClassicStandaloneSmokeTest
```

**Windows PowerShell:**

```powershell
mvn -q compile exec:java "-Dexec.mainClass=lab.ClassicStandaloneSmokeTest"
```

Expected output is similar to:

```text
SENT: Hello from ActiveMQ Classic standalone
RECEIVED: Hello from ActiveMQ Classic standalone
JMSMessageID: ID:...
ACKNOWLEDGED
```

The actual `JMSMessageID` is assigned by the JMS provider. If the broker requires authentication, set `ACTIVEMQ_USER`/`ACTIVEMQ_PASSWORD` environment variables in your test terminal session following your environment's security practices; if the broker uses TLS, the URL and truststore/client configuration must match.

**Explaining the output:**

- `factory.createConnection` and `connection.start()` prove the JMS connection path is established and message delivery has started.
- `producer.send` sends the message to the queue via the broker; although sent as persistent, retention duration still depends on TTL/quota/storage policies.
- `receive(10000)` waits up to 10 seconds; if no message matches the selector, it returns `null`.
- `incoming.acknowledge()` confirms the message was consumed in the **session** under `CLIENT_ACKNOWLEDGE` semantics. If a session has received multiple messages, this call can acknowledge all previously consumed messages on that session, not just one message.
- If the client fails after receiving but before acknowledging, the message can be redelivered. Lessons on transactions/redelivery explore this in more depth.

A `JMSCorrelationID` selector does not prevent messages from failed test runs from remaining in the queue. When practicing repeatedly, check backlog and dead-letter policies; do not purge a shared queue used by other applications. Another consumer on the same queue could also compete for messages if it does not use a compatible selector; keep labs isolated.

## 9. Experiment to Identify Configuration via Observable Signs

After the Java/JMS smoke test passes:

1. Record the full path to `activemq.xml` verified in section 5 and the current `brokerName` value.
2. Stop the `console` broker with Ctrl+C and wait for shutdown.
3. **Back up the file** of the lab instance so you can restore it.
4. Change the **`brokerName` attribute of the existing broker element** to `classic-lab-002`, without deleting other beans/namespaces.
5. Restart `console` and confirm the new broker name appears properly in logs/JMX.
6. Re-run the Java smoke test. If OpenWire still uses the right endpoint, the output must continue showing `SENT`, `RECEIVED`, and `ACKNOWLEDGED`.
7. Stop the broker, revert the configuration, and restart if needed.

If `brokerName` does not change after restart, you may be editing **a different file than the runtime one** or observing an old process. Recheck the XBean URI, BASE/CONF, PID, and logs. This experiment only modifies a **lab broker** you are authorized to manage; do not apply it to production or another team's broker.

## 10. Port Conflicts and Locked Data Directories

If the broker reports:

```text
java.net.BindException: Address already in use
```

then one of the ports the broker wants to bind is already used by another process. Do not check only 61616: if the config enables another connector or web port 8161, the conflicting port may be there.

**Linux:**

```bash
ss -ltnp | grep ':61616'
```

**Windows PowerShell:**

```powershell
Get-NetTCPConnection -State Listen |
    Where-Object { $_.LocalPort -eq 61616 } |
    Select-Object LocalAddress, LocalPort, OwningProcess
```

Do not terminate a PID before knowing what service it is. If it is indeed an old lab instance, stop it by stopping the corresponding launcher/service.

Another error comes from the **KahaDB/store lock**: two brokers on different ports pointing to the same `dataDirectory` will still contend for the data lock. If you want two independent instances, separate the **ports, broker name, and data directory**. Do not arbitrarily delete journal/lock files to "force" a broker to start while another process still holds the store.

## 11. Quick Diagnostic Table

| Symptom | Possibility | How to verify |
|---|---|---|
| `java` not found | `PATH`/`JAVA_HOME` is incorrect. | `java -version`, `javac -version`, environment variables. |
| `UnsupportedClassVersionError` | Runtime JDK does not match broker/client bytecode. | Compare Java requirements of the Classic/JMS client version with the actual JVM. |
| Missing `bin/activemq.bat` | Wrong directory or Windows scripts are in a different location in this distribution. | Locate the launcher in `bin` of the exact distribution downloaded. |
| Broker exits immediately after start | XML error, write permissions, Java, port, store, or plugin issue. | Read the first exception in the console log, not just the last line. |
| `Address already in use` | A connector conflicts with another process. | Cross-check ports in config with PIDs in LISTEN state. |
| KahaDB lock error | Two brokers are using the same data store. | Check `dataDirectory` and still-running instances. |
| TCP 61616 is open but JMS client fails | Wrong broker/protocol, authentication, or TLS mismatch. | Cross-check transport URI, client stack trace, and server logs. |
| Java reports `not authorized` | Client lacks connect/send/consume permission. | Check security plugin, user, and destination permissions. |
| `receive` times out | Wrong queue, selector, competing consumer, or message not stored/routed. | Check queue count, selector, producer logs, and destination. |
| Editing XML has no effect | Wrong BASE/CONF, URI override, or forgot to restart. | Cross-check process, loaded config URI, and `brokerName` after startup. |
| Cannot open web 8161 while JMS works | Web console disabled, port changed, or firewall blocked. | Check web/Jetty separately; OpenWire does not depend on the HTTP port. |
| Message reappears | Not acknowledged/committed, lost connection, or redelivery. | Check acknowledgment rules, logs, and `JMSRedelivered`. |

When troubleshooting, record the **timestamp**, **PID**, **`brokerName`**, **connector URI**, **runtime config path**, **queue/topic name**, and **stack trace**. These facts help prevent editing the wrong file or diagnosing a different process.

## 12. Safety and Operational Principles for Labs

- **Open only necessary ports:** In a single-machine lab, bind OpenWire to `127.0.0.1` if clients from other machines are not needed. In shared environments, use firewalls, TLS, and authorization.
- **Do not trust default credentials:** Some sample distributions include demo accounts; do not use defaults in exposed environments. Never write passwords into source code or commit them to a repository.
- **Do not misunderstand persistence:** `DeliveryMode.PERSISTENT` does not mean data is stored indefinitely; TTL, quotas, store limits, and DLQ policies still apply.
- **Do not share a data directory:** Separate stores across instances to prevent lock contention and data corruption assumptions.
- **Stop cleanly:** Stop the broker via console/launcher and wait for the store to shut down before replacing or moving the data directory.
- **Distinguish products:** Classic uses `activemq.xml` with Spring/XBean; Artemis has its own address/routing type/queue model and broker configuration. The `activemq console` command here is Classic's launcher.

## 13. Lab Completion Checklist

- [ ] Recorded Java, Maven, and Apache ActiveMQ Classic versions.
- [ ] Identified the installation directory and absolute path to `activemq.xml`.
- [ ] Started `console` and observed broker started without fatal errors.
- [ ] Verified the **loaded** configuration, not merely that a file exists on disk.
- [ ] Verified the OpenWire port from config file, logs, and actual listener.
- [ ] Distinguished JMS port 61616 from web console port 8161.
- [ ] Ran the Java/JMS smoke test `SENT` → `RECEIVED` → `ACKNOWLEDGED`.
- [ ] Stopped/restarted the broker and confirmed observable `brokerName` changes in the lab instance.

### Self-Check Questions

**1. There are two Classic installations A and B, each with its own `conf/activemq.xml`. What happens if you edit A while the broker runs from B?**  
Broker B does not automatically read A's file. You must verify the launcher, BASE/CONF, and XBean logs to find the actual runtime file.

**2. Is TCP 61616 in LISTEN state enough to conclude Java/JMS works?**  
No. You must verify the broker PID, OpenWire protocol, connection permissions, and perform a message send/receive test.

**3. Does changing OpenWire to port 8161 turn it into the web console?**  
No. OpenWire is a JMS transport, whereas the web console uses HTTP/Jetty. Using the same port number does not make the two protocols interchangeable.

**4. Can two brokers on different ports sharing the same KahaDB be considered two independent instances?**  
No. Store locks and persistence state will conflict. Separate data directories for independent instances, unless designing a controlled shared-store HA architecture.

## 14. Key Takeaways

A solid workflow with standalone ActiveMQ Classic is: **verify JDK and distribution → run the right launcher → identify the loaded `activemq.xml` → verify connectors and ports → send/receive/acknowledge with Java/JMS**. `conf/activemq.xml` is the usual starting point, but only the runtime path and startup evidence prove it is in effect. Once this foundation is stable, lessons on queues/topics, acknowledgment, transactions, redelivery, DLQ, and security will have an observable, easy-to-debug lab environment.
