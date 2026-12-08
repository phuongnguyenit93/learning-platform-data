# Setting Up Two Independent Tomcat Instances on the Same Machine

Apache Tomcat allows running multiple instances on the same host. A common layout is to share a single Tomcat installation via `CATALINA_HOME` and create a separate `CATALINA_BASE` for each instance. Each instance has its own configuration, network ports, logs, temporary directory, deployed applications, and independent JVM process.

In this lab, we create two instances, `tomcat-a` and `tomcat-b`, from the same Tomcat distribution. Instance A serves HTTP on port `8080`, and instance B serves HTTP on port `8081`. The examples cover both Linux and Windows, showing how to prepare the directory structure, edit `server.xml`, configure the JVM, start, stop, and verify each instance.

The desired outcome is to be able to start or stop one instance without affecting the other, accurately identify the configuration being used by a running process, and troubleshoot common errors caused when two instances contend for resources.

## 1. Understanding the CATALINA_HOME and CATALINA_BASE Model

Tomcat separates the installation binaries from per-instance data using two environment variables:

- `CATALINA_HOME` points to the Tomcat installation directory, containing the scripts in `bin`, shared libraries in `lib`, and the distribution's runtime components.
- `CATALINA_BASE` points to the data directory of a specific instance, containing that instance's configuration, applications, logs, temporary files, and working data.

When running two instances from the same distribution, the directory layout may look like this:

```text
/opt/tomcat/apache-tomcat-10.1.x/       # shared CATALINA_HOME
|-- bin/
|-- lib/
|-- conf/                              # initial template configuration
|-- webapps/
|-- logs/
|-- temp/
`-- work/

/srv/tomcat/instance-a/                 # CATALINA_BASE for A
|-- bin/
|   `-- setenv.sh
|-- conf/
|   |-- server.xml
|   |-- web.xml
|   |-- context.xml
|   |-- catalina.properties
|   |-- logging.properties
|   `-- Catalina/localhost/
|-- logs/
|-- temp/
|-- webapps/
`-- work/

/srv/tomcat/instance-b/                 # CATALINA_BASE for B
|-- bin/
|   `-- setenv.sh
|-- conf/
|   |-- server.xml
|   |-- web.xml
|   |-- context.xml
|   |-- catalina.properties
|   |-- logging.properties
|   `-- Catalina/localhost/
|-- logs/
|-- temp/
|-- webapps/
`-- work/
```

`CATALINA_HOME` is the shared installation. Do not modify libraries or default configuration files in this directory to configure an individual instance. Differences between A and B must reside in their respective `CATALINA_BASE` directories. When `CATALINA_BASE` is set, Tomcat reads the instance configuration from that base directory.

The `conf`, `logs`, `temp`, `webapps`, and `work` directories must be kept separate. This prevents the two JVMs from overwriting each other's configuration, logs, temporary files, or deployment contents. The `bin` directory inside the base can be used to place `setenv.sh` or `setenv.bat`; there is no need to copy all startup scripts from `CATALINA_HOME`.

Each instance is a separate JVM process. Therefore, the two instances have independent PIDs, heaps, threads, connections, ports, and lifecycles. They still share physical machine resources such as CPU, RAM, disk, and network interfaces.

## 2. Planning Before Setup

Before creating directories, agree on the Tomcat version, JDK, instance names, ports, and data storage locations. Applications must be compatible with the Servlet/Jakarta Servlet version supported by that Tomcat release. For example, applications using `javax.servlet` generally belong to the Servlet generation prior to Tomcat 10; applications using `jakarta.servlet` require the corresponding Jakarta platform. Check the compatibility matrix for your exact Tomcat and JDK versions before deploying.

The table below shows an illustrative port set. Check that these ports are not already occupied by other processes before using them.

| Component | Instance A | Instance B | Notes |
|---|---:|---:|---|
| HTTP Connector | 8080 | 8081 | Port receiving HTTP requests |
| HTTPS Connector if enabled | 8443 | 8444 | Each instance has its own TLS connector |
| Shutdown port | 8005 | 8006 | Port receiving Tomcat's internal shutdown command |
| AJP if actually needed | 8009 | 8010 | Should remain disabled by default if the architecture does not use it |
| JMX Remote if enabled | 9010 | 9011 | Must restrict access and configure security |

The shutdown, HTTP, HTTPS, AJP, and JMX ports must all be reviewed. Changing only the HTTP port while forgetting the shutdown port can still prevent the second instance from starting. The `redirectPort` on the HTTP Connector must also point to the corresponding HTTPS Connector if HTTPS redirection is configured.

Choose clear directory names, such as `instance-a` and `instance-b`. Do not place the two bases inside `CATALINA_HOME`; keeping the installation and runtime data separate makes upgrades, backups, and permissions easier to manage.

## 3. Preparing the Shared Environment

### 3.1. Checking Java and the Tomcat Installation

Identify the JDK that both instances will use:

```bash
java -version
echo "$JAVA_HOME"
```

On Windows PowerShell:

```powershell
java -version
$env:JAVA_HOME
```

If `JAVA_HOME` is not set, configure it to point to a JDK suitable for the installed Tomcat version. Do not point `JAVA_HOME` to the JDK's `bin` directory; this variable must point to the JDK root directory.

Linux example:

```bash
export JAVA_HOME=/usr/lib/jvm/java-21
export CATALINA_HOME=/opt/tomcat/apache-tomcat-10.1.x
```

Windows PowerShell example:

```powershell
$env:JAVA_HOME = 'C:\Program Files\Java\jdk-21'
$env:CATALINA_HOME = 'C:\apps\apache-tomcat-10.1.x'
```

The version directory names in the examples are illustrative only. Replace them with the actual installation paths and confirm that `CATALINA_HOME` contains `bin`, `lib`, and the Tomcat distribution directories.

### 3.2. Creating Service Accounts and Access Permissions

In a Linux production environment, run Tomcat under a service account without system administrator privileges. That account needs read access to `CATALINA_HOME`, read access to the configuration in the base, and write access to the required runtime directories such as `logs`, `temp`, `work`, and the deployment directory if Tomcat unpacks WARs automatically.

Do not run Tomcat as `root` just to let it bind to low ports or write files. If you need to receive traffic on ports 80/443, let a reverse proxy or load balancer handle the public ports and forward requests to the internal HTTP Connectors.

The two instances can share the same service account in a lab environment, but they must still have separate permissions and directories. Production environments may use a dedicated account per instance to limit the blast radius if an application is compromised.

## 4. Creating Two CATALINA_BASE Directories on Linux

Assume the installation resides at `/opt/tomcat/apache-tomcat-10.1.x`. Create the two bases and copy the initial configuration directory:

```bash
export CATALINA_HOME=/opt/tomcat/apache-tomcat-10.1.x

sudo mkdir -p /srv/tomcat/instance-a
sudo mkdir -p /srv/tomcat/instance-b

sudo cp -a "$CATALINA_HOME/conf" /srv/tomcat/instance-a/
sudo cp -a "$CATALINA_HOME/conf" /srv/tomcat/instance-b/

sudo mkdir -p /srv/tomcat/instance-a/{bin,logs,temp,webapps,work}
sudo mkdir -p /srv/tomcat/instance-b/{bin,logs,temp,webapps,work}
```

If the commands were run with an administrator account, assign ownership to the Tomcat service account. For example, when both the service user and group are named `tomcat`:

```bash
sudo chown -R tomcat:tomcat /srv/tomcat/instance-a
sudo chown -R tomcat:tomcat /srv/tomcat/instance-b
```

Ensure the service account has read and execute permissions for the necessary files in `CATALINA_HOME`. You do not need to grant write permission to the entire installation if instances do not update libraries there.

Verify the structure:

```bash
find /srv/tomcat/instance-a -maxdepth 2 -type d | sort
find /srv/tomcat/instance-b -maxdepth 2 -type d | sort
```

Each base must have its own `conf` directory and its own runtime directories. Do not run commands that overwrite configuration from A to B after you have begun customizing each instance.

## 5. Creating Two CATALINA_BASE Directories on Windows

The example below uses PowerShell. Open a terminal with sufficient privileges to create directories at the chosen location:

```powershell
$env:CATALINA_HOME = 'C:\apps\apache-tomcat-10.1.x'
$baseA = 'C:\tomcat\instance-a'
$baseB = 'C:\tomcat\instance-b'

foreach ($base in @($baseA, $baseB)) {
    New-Item -ItemType Directory -Force -Path $base | Out-Null
    Copy-Item -Path "$env:CATALINA_HOME\conf" -Destination $base -Recurse
    New-Item -ItemType Directory -Force -Path `
        "$base\bin", "$base\logs", "$base\temp", `
        "$base\webapps", "$base\work" | Out-Null
}
```

This snippet assumes the two new base directories do not yet contain `conf`. If they already exist, back up and inspect the configuration before copying to avoid overwriting instance-specific changes.

Verify the result:

```powershell
Get-ChildItem 'C:\tomcat\instance-a'
Get-ChildItem 'C:\tomcat\instance-b'
```

The account running Tomcat needs read access to `CATALINA_HOME` and `conf`, as well as write access to `logs`, `temp`, `work`, and `webapps` according to the chosen deployment method. If running as a Windows Service, configure permissions for the actual service account rather than checking only the currently logged-in user's permissions.

## 6. Configuring Separate server.xml Files for Each Instance

Each base has its own `conf/server.xml` file. Open instance A's file and locate the `Server`, `Connector`, and `Engine` elements.

Example of the main configuration elements for instance A:

```xml
<Server port="8005" shutdown="SHUTDOWN">
    <Service name="Catalina">
        <Connector
            port="8080"
            protocol="org.apache.coyote.http11.Http11NioProtocol"
            connectionTimeout="20000"
            redirectPort="8443" />

        <Engine name="Catalina" defaultHost="localhost">
            <Host name="localhost"
                  appBase="webapps"
                  unpackWARs="true"
                  autoDeploy="true">
            </Host>
        </Engine>
    </Service>
</Server>
```

Example of the main configuration elements for instance B:

```xml
<Server port="8006" shutdown="SHUTDOWN">
    <Service name="Catalina">
        <Connector
            port="8081"
            protocol="org.apache.coyote.http11.Http11NioProtocol"
            connectionTimeout="20000"
            redirectPort="8444" />

        <Engine name="Catalina" defaultHost="localhost">
            <Host name="localhost"
                  appBase="webapps"
                  unpackWARs="true"
                  autoDeploy="true">
            </Host>
        </Engine>
    </Service>
</Server>
```

These are illustrative elements to highlight the values that must differ; when editing the real file, keep all Realm, Valve, Listener, SSLHostConfig, and application configurations required by your environment. Do not replace an entire production `server.xml` with only the abbreviated snippet above.

Values to verify:

1. `Server port`: the shutdown port must be different if both instances use the shutdown port mechanism. Tomcat's stop command sends the shutdown string over this port.
2. `Connector port`: every enabled HTTP Connector must use a distinct port. If each instance has multiple Connectors, each corresponding pair of ports must also differ.
3. `redirectPort`: if HTTPS is configured, this value must point to the HTTPS Connector of that same instance.
4. AJP Connector: if the architecture genuinely uses AJP, assign distinct ports, configure a secret, and restrict access addresses. Otherwise, leave the AJP Connector disabled.
5. JMX Remote: if enabled for remote monitoring, assign a distinct port for each JVM and protect it with authentication, encryption, firewall rules, or an appropriate management tunnel.

The shutdown port is not an application-serving port. Do not expose it to the Internet or user networks. You can disable the shutdown port with `port="-1"`, but in that case `catalina.sh stop`/`catalina.bat stop` cannot send a command over that port; the process must be stopped in a controlled manner via systemd, Windows Service, or a process manager.

If the HTTP Connector only receives traffic from a reverse proxy on the same machine, you can bind the Connector to loopback using the `address="127.0.0.1"` attribute. If the proxy is on another machine, select the private interface address and allow only the expected source via firewall rules. Avoid exposing administrative or AJP Connectors to public networks.

## 7. Separating Logs, Temporary Files, and Deployment Directories

Because each instance has a different `CATALINA_BASE`, Tomcat writes default logs into the corresponding `logs` directory. The `conf/logging.properties` file is also separate, allowing handlers, log levels, and filenames to be tuned independently.

Example:

```text
/srv/tomcat/instance-a/logs/catalina.2026-11-28.log
/srv/tomcat/instance-a/logs/localhost.2026-11-28.log
/srv/tomcat/instance-b/logs/catalina.2026-11-28.log
/srv/tomcat/instance-b/logs/localhost.2026-11-28.log
```

Exact filenames depend on the logging configuration and runtime date. What you need to confirm is that A and B do not write to the same file where logs could be overwritten or rotated out of sync.

`temp` is used for temporary instance data; `work` holds working data generated by Tomcat, such as files compiled from JSPs. Do not configure two instances to share a `temp` or `work` directory. Sharing these directories can cause file conflicts, permission errors, or inconsistent compiled data.

Each instance has its own `webapps` directory. If both run the same application, deploy the artifact into each base according to your release process. Do not have two instances unpack a WAR into a shared directory. Context descriptors placed in `conf/Catalina/localhost` must also be kept separate.

## 8. Configuring Separate JVM Options for Each Instance

The two instances are two JVMs, so each can use its own memory sizing and JVM arguments. Place runtime options in the base's `setenv.sh` on Linux or `setenv.bat` on Windows.

Example `/srv/tomcat/instance-a/bin/setenv.sh`:

```bash
#!/bin/sh
CATALINA_OPTS="$CATALINA_OPTS -Xms512m -Xmx1024m -Dinstance.name=tomcat-a"
export CATALINA_OPTS
```

Example `/srv/tomcat/instance-b/bin/setenv.sh`:

```bash
#!/bin/sh
CATALINA_OPTS="$CATALINA_OPTS -Xms512m -Xmx768m -Dinstance.name=tomcat-b"
export CATALINA_OPTS
```

Set appropriate execute permissions if required:

```bash
chmod 750 /srv/tomcat/instance-a/bin/setenv.sh
chmod 750 /srv/tomcat/instance-b/bin/setenv.sh
```

Tomcat looks for `setenv.sh` or `setenv.bat` in `CATALINA_BASE/bin` first, allowing each instance to load its own options. `CATALINA_OPTS` is intended for the JVM running Tomcat; `JAVA_OPTS` can also affect auxiliary Java commands such as the stop command. Avoid putting distinct heap options into a machine-wide shared environment variable when the two instances need separate configurations.

Example `C:\tomcat\instance-a\bin\setenv.bat`:

```bat
@echo off
set "CATALINA_OPTS=%CATALINA_OPTS% -Xms512m -Xmx1024m -Dinstance.name=tomcat-a"
```

Example `C:\tomcat\instance-b\bin\setenv.bat`:

```bat
@echo off
set "CATALINA_OPTS=%CATALINA_OPTS% -Xms512m -Xmx768m -Dinstance.name=tomcat-b"
```

The heap values above are examples only. Total machine RAM must be sufficient for both heaps plus Metaspace, direct memory, thread stacks, native memory, OS caches, and other services. Two instances each configured with `-Xmx2g` does not mean the machine only needs exactly 4 GB of RAM. Start with realistic load, measure RSS and GC, and tune each instance accordingly.

If using TLS, JMX, or native libraries, verify the paths to keystores, truststores, and configuration files in each base. Sharing the same keystore is acceptable only when security policy permits and read permissions are controlled; never store passwords in repositories or logs.

## 9. Starting Both Instances on Linux

To observe logs easily during the first run, use `run` so the process stays in the foreground. Open the first terminal:

```bash
export CATALINA_HOME=/opt/tomcat/apache-tomcat-10.1.x
export JAVA_HOME=/usr/lib/jvm/java-21
export CATALINA_BASE=/srv/tomcat/instance-a
"$CATALINA_HOME/bin/catalina.sh" run
```

Open a second terminal and set `CATALINA_BASE` for B:

```bash
export CATALINA_HOME=/opt/tomcat/apache-tomcat-10.1.x
export JAVA_HOME=/usr/lib/jvm/java-21
export CATALINA_BASE=/srv/tomcat/instance-b
"$CATALINA_HOME/bin/catalina.sh" run
```

The two terminals have separate environments. When using `run`, press `Ctrl+C` in the corresponding terminal to send a termination signal according to the script's handling; in production, stop instances through a process manager and a graceful shutdown procedure.

Once configuration is verified, you can run them in the background with `start`:

```bash
export CATALINA_HOME=/opt/tomcat/apache-tomcat-10.1.x
export JAVA_HOME=/usr/lib/jvm/java-21

CATALINA_BASE=/srv/tomcat/instance-a "$CATALINA_HOME/bin/catalina.sh" start
CATALINA_BASE=/srv/tomcat/instance-b "$CATALINA_HOME/bin/catalina.sh" start
```

Each command sets `CATALINA_BASE` specifically for the invoked process. When stopping, you must use the matching base:

```bash
CATALINA_BASE=/srv/tomcat/instance-a "$CATALINA_HOME/bin/catalina.sh" stop
CATALINA_BASE=/srv/tomcat/instance-b "$CATALINA_HOME/bin/catalina.sh" stop
```

Do not change `CATALINA_BASE` and run stop from memory. Check the PID and logs before stopping to avoid acting on the wrong instance.

## 10. Starting Both Instances on Windows

Open two independent Command Prompt windows. In window A:

```bat
set "CATALINA_HOME=C:\apps\apache-tomcat-10.1.x"
set "JAVA_HOME=C:\Program Files\Java\jdk-21"
set "CATALINA_BASE=C:\tomcat\instance-a"
"%CATALINA_HOME%\bin\catalina.bat" run
```

In window B:

```bat
set "CATALINA_HOME=C:\apps\apache-tomcat-10.1.x"
set "JAVA_HOME=C:\Program Files\Java\jdk-21"
set "CATALINA_BASE=C:\tomcat\instance-b"
"%CATALINA_HOME%\bin\catalina.bat" run
```

Each window maintains separate environment variables for the launched process. Using `run` lets you see configuration errors immediately in the console. When switching to background execution, use `start` in the window with the matching `CATALINA_BASE`:

```bat
"%CATALINA_HOME%\bin\catalina.bat" start
```

To stop an instance, open a new window, set `CATALINA_HOME`, `JAVA_HOME`, and `CATALINA_BASE` accurately, and run:

```bat
"%CATALINA_HOME%\bin\catalina.bat" stop
```

If installing as Windows Services, each instance needs a distinct service name, and its service configuration must point to the exact `catalina.home`, `catalina.base`, JVM, and options for that instance. Do not install two services with the same default name. After installation, inspect the Procrun/service wrapper configuration to confirm each service actually uses its own base; setting environment variables in a Command Prompt window does not automatically update the saved parameters of a Windows Service.

## 11. Deploying an Application and Verifying Instance Independence

To easily tell the results apart, deploy two small test applications or the same application with an endpoint returning the instance name. For example, if the application reads the `instance.name` system property, A returns `tomcat-a` and B returns `tomcat-b`.

Place the WAR in each separate directory:

```text
/srv/tomcat/instance-a/webapps/demo.war
/srv/tomcat/instance-b/webapps/demo.war
```

Or deploy two WARs with different contents to observe the difference. Wait for Tomcat to finish deploying and inspect the logs of each base. With the default `appBase="webapps"`, the URLs are typically:

```text
http://localhost:8080/demo/
http://localhost:8081/demo/
```

Verify with curl:

```bash
curl -i http://127.0.0.1:8080/demo/
curl -i http://127.0.0.1:8081/demo/
```

If the application exposes a health endpoint, call it on both ports and verify the response body. Check the logs to make sure requests to A are logged in `instance-a/logs` and requests to B are logged in `instance-b/logs`.

A useful test is to stop A and call B. B must continue responding. Restart A and verify that both work. This test proves that the two instances are isolated in terms of processes and ports, though it does not prove fault tolerance if the entire host fails.

## 12. Verifying Processes, Ports, and CATALINA_BASE

### 12.1. Checking JVM Processes

On Linux:

```bash
ps -ef | grep '[o]rg.apache.catalina.startup.Bootstrap'
```

If `jcmd` is available, grab each PID and inspect the system properties of each JVM:

```bash
jcmd <PID> VM.system_properties | grep -E 'catalina\.(home|base)|instance.name'
```

The output must show two PIDs with the same `catalina.home` but different `catalina.base` values. If `instance.name` is set in `setenv`, that value also helps identify the JVM.

On Windows, use Task Manager's Details tab or PowerShell:

```powershell
Get-CimInstance Win32_Process -Filter "Name = 'java.exe'" |
    Select-Object ProcessId, CommandLine
```

The command line typically contains the `-Dcatalina.home` and `-Dcatalina.base` properties. Match each PID to its corresponding console window or Windows Service.

### 12.2. Checking Listening Ports

Linux:

```bash
ss -ltnp | grep -E ':8080|:8081|:8005|:8006'
```

Windows:

```powershell
Get-NetTCPConnection -State Listen |
    Where-Object { $_.LocalPort -in 8080, 8081, 8005, 8006 } |
    Select-Object LocalAddress, LocalPort, OwningProcess
```

If a port is missing, check startup logs and Connector configuration. If the PID holding a port is not the expected Tomcat process, that port is already in use by another service.

### 12.3. Checking HTTP Responses

Call each instance individually and verify the status, headers, body, and response time. A successful TCP connection alone does not prove the application has finished deploying; call a real application or health endpoint.

## 13. Stopping, Restarting, and Operating Each Instance

When running via scripts, always set the right `CATALINA_BASE` for the stop command. If using systemd, create a separate unit per instance or a parameterized template unit; each service must define its own `Environment=CATALINA_HOME=...` and `Environment=CATALINA_BASE=...`. Use `ExecStart` running `catalina.sh run` so systemd tracks the foreground process directly, combined with appropriate `User`, `Group`, resource limits, and restart policy.

Before restarting, identify which instance you are operating on, check in-flight requests, and drain traffic from the instance if it sits behind a load balancer. Perform a graceful stop, wait for requests to complete within the timeout, and only then restart. Never use `kill -9` or End Process as a routine stop method, because the application can lose the chance to flush data and release resources.

If both instances serve production traffic, the reverse proxy or load balancer must route requests to the proper ports and have separate health checks for each node. Give upstreams recognizable names. Do not use a single shared health check that causes the proxy to mark both instances healthy when only one is working.

## 14. Distinguishing Instance Independence from Clustering and High Availability

Two `CATALINA_BASE` directories on the same host create two independent runtimes, but they do not automatically form a Tomcat cluster. Sessions on A do not automatically appear on B. Uploaded files, in-memory caches, schedulers, and local data are also not synchronized merely because both instances share `CATALINA_HOME`.

If a load balancer shifts requests from A to B, users may lose their sessions when the application stores sessions only in a single JVM's memory. Options to address this include session affinity (sticky sessions), a shared session store as an externalized session solution, or appropriate replication/cluster configuration. Each option requires dedicated design and testing; never assume two instances on the same host share state.

Two instances on the same machine also provide no protection against host, kernel, disk, or power failure. If the goal is high availability, nodes must be placed across different failure domains with corresponding load balancing, shared data, health checks, deployment, and failover design.

## 15. Troubleshooting Common Errors

| Symptom | Possible Cause | How to Check and Resolve |
|---|---|---|
| Instance B fails to start with `Address already in use` | HTTP, shutdown, HTTPS, AJP, or JMX port conflict | Inspect every Connector and Server in `server.xml`; find the PID holding the port; change B's port and restart |
| B runs but serves A's application or configuration | `CATALINA_BASE` is misconfigured or shared | Check command line/JVM properties and `catalina.base`; set a separate base in the process environment |
| Both instances write to the same log or work directory | Shared absolute paths in configuration or incorrect base | Check `CATALINA_BASE`, `logging.properties`, `java.io.tmpdir`, and Host/appBase configuration; separate write directories |
| Tomcat reports `conf/server.xml` not found | Base lacks configuration or was copied with the wrong structure | Confirm `CATALINA_BASE/conf/server.xml` exists, has read permissions, and is valid XML |
| Instance starts but WAR deployment fails | Write permissions, disk space, Java/Servlet compatibility, or application error | Check `catalina`/`localhost` logs, permissions on `webapps`, `temp`, `work`, the JDK, and application stack traces |
| Stopping A also stops B | Stop script ran with the wrong base or process manager merged configs | Verify PID, service name, and `catalina.base` before stopping; configure each service separately |
| One instance suffers frequent OOM or long GC pauses | Combined heap/native memory exceeds host resources or uneven load | Measure RSS, heap, GC, Metaspace, direct memory, and threads; adjust heap and concurrency limits |
| Application loses sessions when requests move between A and B | Sessions live in individual JVM memory | Use sticky sessions or a properly designed session store/replication; test failover |

When troubleshooting, start with the logs in the right `CATALINA_BASE`. Avoid deleting `work`, `temp`, or deployment directories while the JVM is still running and before verifying which files are safe to clean. If generated caches must be cleared, stop the target instance first, back up any necessary data, and delete only directories that Tomcat documentation permits to be regenerated.

## 16. Guided Lab Exercise

Perform this lab in a local or staging environment.

**Step 1: Prepare two bases.** Create `instance-a` and `instance-b`, copy `conf` from the same `CATALINA_HOME`, and create separate `logs`, `temp`, `webapps`, `work`, and `bin` directories.

**Step 2: Separate ports.** Set the shutdown ports to 8005 and 8006 respectively, and the HTTP Connectors to 8080 and 8081 respectively. If HTTPS/AJP/JMX are unused, keep those Connectors disabled.

**Step 3: Separate JVM options.** Set `-Dinstance.name=tomcat-a` and `-Dinstance.name=tomcat-b` in separate `setenv` scripts. Choose small heap sizes suitable for your lab machine's RAM.

**Step 4: Start the instances.** Launch A and B in two separate terminals with their respective `CATALINA_BASE`. Confirm both processes finish starting with no port bind errors.

**Step 5: Verify applications.** Deploy a WAR into each separate `webapps` directory and call `http://localhost:8080/...` and `http://localhost:8081/...`. Compare responses and logs.

**Step 6: Verify independence.** Stop A and verify B still responds. Restart A, then stop B and verify A remains operational.

**Step 7: Introduce a controlled failure.** In the lab environment, temporarily set B's HTTP Connector port to match A's. Observe the startup failure and `Address already in use` message; then restore the distinct port and verify B starts normally.

**Step 8: Verify runtime configuration.** Use `jcmd` or the process command line to confirm both JVMs share `catalina.home` while having distinct `catalina.base`, PIDs, and `instance.name` parameters.

## 17. Pre-Production Checklist

- [ ] Tomcat and JDK versions are compatible with the application.
- [ ] `CATALINA_HOME` points to the right shared installation.
- [ ] Each instance has its own `CATALINA_BASE` and a valid `conf/server.xml`.
- [ ] `logs`, `temp`, `webapps`, `work`, and Context configurations are kept separate.
- [ ] Shutdown, HTTP, HTTPS, AJP, and JMX ports do not conflict across instances or other services.
- [ ] The shutdown port and administrative ports are not exposed to public networks.
- [ ] `setenv` and heap/JVM options are configured individually per instance.
- [ ] Total RAM, CPU, file descriptors, and disk space are sufficient for both processes.
- [ ] The service account has least-privilege access; Tomcat does not run as root or Administrator without a clear operational reason.
- [ ] Each instance deploys applications independently and logs to the correct base.
- [ ] Health checks, monitoring, log rotation, configuration backups, and restart procedures are verified.
- [ ] Stopping one instance while the other continues serving has been tested.
- [ ] A session and data strategy is defined if traffic can move between the two instances.

Once complete, you have two Tomcat instances sharing an installation while remaining independent in configuration and runtime data. This layout is convenient for practicing with multiple applications, testing configurations, and isolating workloads on one machine. In production operations, continue managing total host resources and remember that two instances on the same machine still share a single infrastructure point of failure.
