# Separating the Shared Installation from Per-Instance Configuration

Apache Tomcat can run multiple instances on the same host. Each instance is an independent JVM process with its own listening ports, configuration, applications, logs, and working directories. Those instances can share a single Tomcat installation through two concepts: **CATALINA_HOME** and **CATALINA_BASE**.

`CATALINA_HOME` holds Tomcat's binaries and foundational libraries. `CATALINA_BASE` holds the configuration and operational data of a specific instance. Separating these two directories allows deploying multiple applications or environments on one server, managing resources individually, backing up configurations, and upgrading in a planned manner.

This lesson explains how to organize both directory layers, how to launch individual instances, how to avoid port and data conflicts, and operational and upgrade workflows in real-world environments.

## 1. Why Separate the Installation and Instances?

If you run only one Tomcat using the default installation layout, `CATALINA_HOME` and `CATALINA_BASE` usually point to the same directory. This is simple for a developer machine or a small application. When a server needs to run multiple Tomcat instances, placing binaries, configs, and data for all instances inside one directory causes problems:

- Instances can overwrite configs or share log, temp, and work directories.
- Each application needs different ports, thread limits, heap sizes, TLS settings, and deployment policies.
- It is hard to start, stop, back up, or restore a single application independently.
- Binary upgrades can affect multiple applications simultaneously without a controlled plan.
- It is hard to isolate operator permissions per instance.

The `HOME` and `BASE` separation model solves this by using one shared binary installation and multiple isolated instance directories.

### 1.1. Distinguishing `CATALINA_HOME` and `CATALINA_BASE`

| Concept | Meaning | Typical Contents |
|---|---|---|
| **CATALINA_HOME** | Installation directory of the Tomcat binaries | `bin/`, `lib/`, documentation, and distribution files |
| **CATALINA_BASE** | Data and configuration directory of a single instance | `conf/`, `logs/`, `temp/`, `webapps/`, `work/`, optionally its own `lib/` and `bin/` |

You can remember them as:

- `HOME` answers the question: *which Tomcat software installation is being used?*
- `BASE` answers the question: *where are this instance's configs, applications, and runtime data stored?*

When `CATALINA_BASE` is unset, Tomcat scripts normally default to using `CATALINA_HOME` as `BASE`. Thus a simple single-instance installation runs without needing a multi-instance structure.

When multiple instances are needed, set a distinct `CATALINA_BASE` for each process and keep `CATALINA_HOME` pointing to the shared installation.

### 1.2. One Instance Is One Independent Process

Each Tomcat instance normally runs in its own JVM. Each process has:

- Its own heap memory and garbage collector.
- Its own thread pools and Connectors.
- Its own `Server`, `Service`, `Engine`, `Host`, `Context`, and `Wrapper` hierarchy.
- Its own configuration, applications, sessions, logs, `temp`, and `work`.
- Its own startup, shutdown, and deployment lifecycle.

Multiple instances sharing binaries on disk do not share a JVM or sessions. To share state across instances, design an explicit mechanism at the application or infrastructure layer.

~~~text
Server
│
├── CATALINA_HOME
│   ├── bin/       Tomcat scripts and tools
│   └── lib/       Foundational libraries
│
├── CATALINA_BASE/orders
│   ├── conf/      orders instance config
│   ├── webapps/   orders application
│   ├── logs/      orders logs
│   ├── temp/      orders temporary files
│   └── work/      orders runtime-generated files
│
└── CATALINA_BASE/catalog
    ├── conf/      catalog instance config
    ├── webapps/   catalog application
    ├── logs/      catalog logs
    ├── temp/      catalog temporary files
    └── work/      catalog runtime-generated files
~~~

Both instances share `CATALINA_HOME` but do not share `CATALINA_BASE`.

## 2. Directory Structure of the Two Layers

### 2.1. The Shared Installation

An extracted Tomcat installation has a typical structure:

~~~text
/opt/tomcat/apache-tomcat-10.1
├── bin/
│   ├── catalina.sh
│   ├── startup.sh
│   ├── shutdown.sh
│   ├── configtest.sh
│   └── version.sh
├── lib/
│   ├── catalina.jar
│   ├── servlet-api.jar
│   └── ...
├── LICENSE
├── NOTICE
└── RELEASE-NOTES
~~~

The `bin` directory contains startup, shutdown, config-test, and administrative scripts. `lib` contains Tomcat's foundational libraries. This is the shared part across instances using the same installed version.

Do not directly modify foundational libraries in `HOME` to serve a single application. If an instance needs shared libraries scoped only to that instance, consider `CATALINA_BASE/lib` and appropriate classloader configuration.

### 2.2. Per-Instance Directories

Example structure for two instances:

~~~text
/srv/tomcat/
├── instances/
│   ├── orders/
│   │   ├── bin/
│   │   │   └── setenv.sh
│   │   ├── conf/
│   │   │   ├── server.xml
│   │   │   ├── web.xml
│   │   │   ├── context.xml
│   │   │   ├── catalina.properties
│   │   │   ├── logging.properties
│   │   │   └── Catalina/
│   │   │       └── localhost/
│   │   │           └── orders.xml
│   │   ├── lib/
│   │   ├── logs/
│   │   ├── temp/
│   │   ├── webapps/
│   │   └── work/
│   │
│   └── catalog/
│       ├── bin/
│       │   └── setenv.sh
│       ├── conf/
│       │   ├── server.xml
│       │   ├── web.xml
│       │   ├── context.xml
│       │   ├── catalina.properties
│       │   └── logging.properties
│       ├── lib/
│       ├── logs/
│       ├── temp/
│       ├── webapps/
│       └── work/
~~~

The `bin/` and `lib/` directories inside `BASE` can be optional depending on organization:

- `BASE/bin/setenv.sh` or `setenv.bat` can store instance-specific environment variables such as heap and JVM options.
- `BASE/lib/` can store libraries shared within the scope of that instance.
- If `BASE/bin` or `BASE/lib` does not exist, Tomcat uses the corresponding components in `HOME` per the running version's classloader behavior and configuration.

### 2.3. Role of Directories in `CATALINA_BASE`

| Path | Role | Must Be Separated Between Instances? |
|---|---|---|
| `conf/` | `server.xml`, logging, Context descriptors, and container configs | Yes |
| `webapps/` | Default `appBase` holding WARs or exploded apps | Yes |
| `logs/` | Catalina logs, access logs, and instance logs | Yes |
| `temp/` | Temporary files during runtime | Yes |
| `work/` | Generated contents, such as compiled JSP classes | Yes |
| `lib/` | Additional libraries scoped to the instance | As needed |
| `bin/` | Custom scripts or `setenv` | As needed |

Separating `logs`, `temp`, and `work` is especially critical. If multiple processes write to one directory, filename collisions, accidental deletion of temp files, generated-file conflicts, or tangled logs can occur.

## 3. Declaring `CATALINA_HOME` and `CATALINA_BASE`

### 3.1. On Linux or macOS

Suppose the installation is at `/opt/tomcat/apache-tomcat-10.1`, while the `orders` instance is at `/srv/tomcat/instances/orders`.

Set the environment in a terminal:

~~~bash
export JAVA_HOME=/usr/lib/jvm/java-21
export CATALINA_HOME=/opt/tomcat/apache-tomcat-10.1
export CATALINA_BASE=/srv/tomcat/instances/orders
export CATALINA_PID=/run/tomcat-orders.pid
~~~

Launch Tomcat in foreground to observe logs:

~~~bash
"$CATALINA_HOME/bin/catalina.sh" run
~~~

To run the `catalog` instance, set a separate `BASE` and `PID`:

~~~bash
export CATALINA_BASE=/srv/tomcat/instances/catalog
export CATALINA_PID=/run/tomcat-catalog.pid
"$CATALINA_HOME/bin/catalina.sh" run
~~~

Each terminal or service needs its own environment. Do not change `CATALINA_BASE` for an already running process expecting it to switch instances; environment variables are read when the process starts.

To run in the background, use the startup script or let systemd manage the process. In production, select a unified lifecycle manager and track PIDs, exit statuses, logs, and health checks.

### 3.2. On Windows PowerShell

Suppose the installation is at `C:\Tomcat\apache-tomcat-10.1` and `BASE` for `orders` is at `D:\Tomcat\instances\orders`:

~~~powershell
$env:JAVA_HOME = "C:\Java\jdk-21"
$env:CATALINA_HOME = "C:\Tomcat\apache-tomcat-10.1"
$env:CATALINA_BASE = "D:\Tomcat\instances\orders"

& "$env:CATALINA_HOME\bin\catalina.bat" run
~~~

The `catalog` instance uses its own `BASE`:

~~~powershell
$env:CATALINA_BASE = "D:\Tomcat\instances\catalog"
& "$env:CATALINA_HOME\bin\catalina.bat" run
~~~

When running as a Windows Service, each service needs its own service name, JVM options, configuration paths, and instance directory. Service registration syntax depends on the installer and Tomcat version; verify the service points to the right `HOME`/`BASE` before making changes or upgrading.

### 3.3. Default `CATALINA_BASE` and Common Mistakes

If `CATALINA_BASE` is unset, scripts normally default to `CATALINA_HOME`. This is suitable for a simple single instance.

Common mistakes when moving to multiple instances:

- Setting `CATALINA_BASE` to a wrong path or a `BASE` missing `conf/server.xml`.
- Launching two instances with the same `CATALINA_BASE`.
- Setting variables in a terminal while the service runs under a different account or environment.
- Updating `setenv` in `HOME` while the instance prioritizes the file in `BASE`.
- Running scripts from a different working directory with invalid relative paths.
- Sharing `CATALINA_PID`, causing stop commands or process checks to target the wrong instance.

At startup, inspect logs and Tomcat's reported paths to confirm the right `HOME` and `BASE`.

## 4. Per-Instance Configuration

Each `CATALINA_BASE` has its own `conf` directory. Therefore instances can share binaries while running different configurations.

### 4.1. `server.xml` and Ports

`conf/server.xml` defines the instance's `Server`, `Service`, `Connector`, `Engine`, `Host`, and container settings.

Abbreviated example for `orders`:

~~~xml
<Server port="8105" shutdown="SHUTDOWN" address="127.0.0.1">
    <Service name="Catalina">
        <Connector
            port="8081"
            protocol="HTTP/1.1"
            connectionTimeout="20000"
            redirectPort="8444" />

        <Engine name="Catalina" defaultHost="localhost">
            <Host
                name="localhost"
                appBase="webapps"
                unpackWARs="true"
                autoDeploy="true">
            </Host>
        </Engine>
    </Service>
</Server>
~~~

Example for `catalog` using different ports:

~~~xml
<Server port="8205" shutdown="SHUTDOWN" address="127.0.0.1">
    <Service name="Catalina">
        <Connector
            port="8082"
            protocol="HTTP/1.1"
            connectionTimeout="20000"
            redirectPort="8445" />

        <Engine name="Catalina" defaultHost="localhost">
            <Host
                name="localhost"
                appBase="webapps"
                unpackWARs="true"
                autoDeploy="true">
            </Host>
        </Engine>
    </Service>
</Server>
~~~

The ports in the examples are illustrative:

- `Server port` is the port listening for the instance's shutdown command.
- `Connector port` is the port accepting HTTP connections.
- `redirectPort` is the HTTPS port some security configs use to redirect requests.
- If enabling an HTTPS Connector, AJP, or remote JMX, each instance also needs non-conflicting ports.

You can set `Server port="-1"` to disable the shutdown port when the architecture stops the process via OS mechanisms. If keeping the shutdown port, bind it only to loopback or a controlled management network; never expose it to the Internet.

### 4.2. `appBase` and Context Descriptors

Each Host can use its own `appBase`. With `appBase="webapps"`, the path is normally resolved relative to `CATALINA_BASE`. Thus both instances have `webapps/`, yet they are physically distinct directories.

Custom Context descriptors are typically placed under:

~~~text
CATALINA_BASE/conf/Catalina/localhost/
~~~

For example:

~~~text
orders/conf/Catalina/localhost/orders.xml
catalog/conf/Catalina/localhost/catalog.xml
~~~

Each descriptor can configure resources, `docBase`, and appropriate Context attributes. Do not point two instances to the same deployed application directory without explicitly designing write permissions, deployment workflows, and runtime state isolation.

### 4.3. Logging, `temp`, and `work`

Logging configuration usually lives in `conf/logging.properties`; access logs can be configured via `AccessLogValve` in the container hierarchy. Each instance should have separate log files and paths so operators can distinguish:

- Which instance started up or shut down.
- Which application received a request.
- Which WAR encountered a deployment error.
- Which instance's log rotation and retention policies apply.

`temp` and `work` must also be separate. `work` typically stores runtime-generated contents such as compiled JSP classes. Never share these directories across `BASE`s, and do not delete contents while an instance is running without understanding the impact on applications.

## 5. Customizing the JVM per Instance

Each instance runs in a separate JVM, so heap size, garbage collector, system properties, and resource limits can be tailored independently.

### 5.1. `CATALINA_OPTS` and `JAVA_OPTS`

Two variables commonly used in Tomcat scripts:

- `CATALINA_OPTS`: options for the JVM running Tomcat; typically used for server heap, GC, and system properties.
- `JAVA_OPTS`: options used for Java commands invoked by scripts, which may also affect admin or shutdown commands depending on the script.

For instance-specific settings, put options in `CATALINA_BASE/bin/setenv.sh` or `setenv.bat` when using standard scripts and supported versions. Each instance can maintain its own file.

Example `setenv.sh` for `orders`:

~~~bash
#!/bin/sh
CATALINA_OPTS="-Xms1g -Xmx2g -Dapp.instance=orders"
export CATALINA_OPTS
~~~

Example for `catalog`:

~~~bash
#!/bin/sh
CATALINA_OPTS="-Xms512m -Xmx1g -Dapp.instance=catalog"
export CATALINA_OPTS
~~~

These heap sizes are examples only. Measure real application needs, server RAM limits, number of running JVMs, native memory, thread stacks, and load before choosing settings.

Do not assign a large `-Xmx` to every instance without totaling memory consumption. If two JVMs both specify `-Xmx2g`, the host still needs extra RAM for metaspace, direct buffers, thread stacks, OS cache, and other processes.

### 5.2. Shared Libraries vs. Application Libraries

Tomcat uses a classloader hierarchy to load libraries at multiple scopes. `CATALINA_HOME/lib` holds shared foundational libraries; `CATALINA_BASE/lib` can hold extra libraries for one instance; `WEB-INF/lib` holds libraries private to a single web application.

| Location | Visibility Scope | Use Case |
|---|---|---|
| `CATALINA_HOME/lib` | Instances using that `HOME`, per loader config | Core Tomcat libraries or truly globally shared libraries |
| `CATALINA_BASE/lib` | Applications within the corresponding instance, per loader config | Additional libraries shared across applications in one instance |
| `WEB-INF/lib` | The web application containing the JAR | Application-specific dependencies |

Do not bundle Servlet APIs or core Tomcat libraries inside a WAR as ordinary runtime dependencies. Avoid placing multiple versions of the same library across different classloader levels, as this can cause `ClassCastException`, `NoSuchMethodError`, or `LinkageError`.

## 6. Deploying and Operating Multiple Instances

### 6.1. Each Instance Has Its Own Lifecycle

Suppose a server hosts two applications:

| Attribute | `orders` | `catalog` |
|---|---|---|
| `CATALINA_HOME` | `/opt/tomcat/apache-tomcat-10.1` | `/opt/tomcat/apache-tomcat-10.1` |
| `CATALINA_BASE` | `/srv/tomcat/instances/orders` | `/srv/tomcat/instances/catalog` |
| HTTP port | 8081 | 8082 |
| Shutdown port | 8105 | 8205 |
| Logs | `BASE` `orders/logs` | `BASE` `catalog/logs` |
| `appBase` | `BASE` `orders/webapps` | `BASE` `catalog/webapps` |
| Illustrative JVM heap | 1–2 GB | 512 MB–1 GB |

You can start, stop, or deploy `orders` without touching `catalog`'s `CATALINA_BASE`. However, because both share one `HOME`, replacing binaries in `HOME` affects the next restart of both instances.

### 6.2. Placing Behind a Reverse Proxy

In production, instances can listen on loopback or an internal network while a reverse proxy handles external traffic:

~~~text
Client
  |
  v
Reverse proxy :443
  |
  +---- /orders/*  ----> 127.0.0.1:8081 (Tomcat orders)
  |
  +---- /catalog/* ----> 127.0.0.1:8082 (Tomcat catalog)
~~~

Clarify whether the proxy preserves or strips path prefixes, and which context path the application expects. If TLS terminates at the proxy, configure forwarded headers and trusted proxies properly so the application sees the accurate scheme, host, and client IP.

Do not expose internal Connectors or management ports to the Internet simply because the reverse proxy needs access. Allow only the required network flows between proxy and backend.

### 6.3. Accounts and Permissions

Instances can run under the same OS account or separate accounts depending on isolation requirements. Even when sharing an account, restrict read/write permissions by directory and deployment workflow. When using separate accounts, ensure each account only has required access to:

- `CATALINA_HOME`: read and execute permissions.
- `CATALINA_BASE`: read config and write to `logs`, `temp`, `work`, plus deployment directories per workflow.
- Secret, keystore, truststore, and credential files: restricted read permissions.
- Backup directories: role-based operational access.

Never run Tomcat under an OS administrative account if the application does not require it. Separating permissions reduces blast radius if an application is compromised.

## 7. Managing Upgrades When Multiple Instances Share HOME

Separating `HOME` and `BASE` clarifies the scope of change:

- Modifying `conf/server.xml` in one `BASE` affects only that instance.
- Replacing a WAR in `webapps` of one `BASE` affects only the app in that `BASE`.
- Modifying `setenv` in one `BASE` changes JVM options only for that instance.
- Replacing binaries or libraries in `HOME` can affect all instances using that `HOME` after they restart.

### 7.1. Upgrading Within the Same Tomcat Version

An upgrade workflow should include:

1. Record each instance's Tomcat version, Java, `CATALINA_HOME`, and `CATALINA_BASE`.
2. Back up configs, Context descriptors, environment files, and application artifacts.
3. Read release notes and verify compatibility for apps, Servlet/Jakarta APIs, Java, and libraries.
4. Prepare the new `HOME` in a separate directory; never overwrite the running installation.
5. Test a representative instance using a test `BASE` or controlled config copy.
6. Switch each instance to the new `HOME` on schedule, restart, and verify health checks.
7. Retain the old `HOME` for the defined rollback window alongside matching backups.

### 7.2. When Multiple Tomcat Versions Are Needed

If two applications require different Tomcat versions, create two separate `CATALINA_HOME` directories:

~~~text
/opt/tomcat/
├── apache-tomcat-9.x/
└── apache-tomcat-10.1.x/

/srv/tomcat/instances/
├── legacy-app/
└── modern-app/
~~~

For example:

- `legacy-app` uses Tomcat 9's `HOME` and its own `BASE`.
- `modern-app` uses Tomcat 10.1's `HOME` and its own `BASE`.

Do not attempt to share one `HOME` across instances needing different binary or API versions. Check `javax.servlet` vs. `jakarta.servlet` namespaces, frameworks, dependencies, and config compatibility before upgrading.

## 8. Startup, Shutdown, and Verification Procedures

### 8.1. Pre-Start Checks

For each instance, confirm:

- `CATALINA_HOME` exists and matches the right version.
- `CATALINA_BASE` has a valid `conf` structure.
- `server.xml` parses cleanly and ports are not occupied by other processes.
- The runtime account can read configs and write `logs`/`temp`/`work`.
- `JAVA_HOME` points to a compatible JDK/JRE.
- JVM options and memory limits are appropriate.
- WARs and dependencies match expected versions.

Standard Tomcat distributions include a configuration test command such as `configtest`. Example:

~~~bash
export CATALINA_HOME=/opt/tomcat/apache-tomcat-10.1
export CATALINA_BASE=/srv/tomcat/instances/orders
"$CATALINA_HOME/bin/catalina.sh" configtest
~~~

This command helps catch some configuration errors before startup, though it does not substitute for application tests or external dependency checks.

### 8.2. Post-Start Checks

After starting:

1. Verify the JVM process corresponds to the right instance and `BASE`.
2. Inspect startup logs for Connector, Context, or servlet initialization errors.
3. Verify listening ports.
4. Call the application's health endpoint.
5. Inspect access logs and application logs.
6. Check heap, threads, connection pools, and CPU via monitoring.

Do not assume an instance is healthy solely because the JVM process exists. The JVM may be running while a Context failed to deploy, servlet initialization threw errors, or the database is unreachable.

### 8.3. Stopping the Right Instance

When stopping, verify the exact `CATALINA_BASE` and PID. When using `catalina.sh stop`, invoke it with the same `HOME`/`BASE` used at startup and the instance's PID file. When managed by a service manager, target the exact service name.

Never share a PID file or shutdown port across multiple instances. If a stop command fails, check logs and PID before sending a force kill; abruptly terminating the JVM can corrupt in-flight writes or skip application shutdown hooks.

## 9. Common Errors When Separating Multiple Instances

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Second instance fails to start | Duplicate HTTP/HTTPS/AJP/shutdown port | Inspect `server.xml` and listening processes |
| Both write to the same log | Same `CATALINA_BASE` or logging configs pointing to the same path | Check process environment and logging configs |
| Instance runs the wrong app | `CATALINA_BASE` not set in the service | Check service environment and `appBase` |
| Stopped the wrong instance | Shared PID file or shutdown port | Verify PID, `BASE`, and service name |
| Config changes have no effect | Edited wrong `BASE` or service uses a different path | Cross-check command line, environment, and startup logs |
| Missing libraries after splitting `BASE` | Libraries previously lived in old `HOME` or `BASE` | Inspect `CATALINA_HOME/lib`, `CATALINA_BASE/lib`, `WEB-INF/lib`, and classloaders |
| Heap exceeds host memory | Sum of `-Xmx` across multiple JVMs is too large | Evaluate RAM, heap, metaspace, direct memory, and thread stacks |
| JSP or temp file errors | Multiple instances sharing `temp`/`work` or wrong write permissions | Check `BASE`, `CATALINA_TMPDIR`, and directory permissions |
| Upgrade breaks multiple apps | Multiple instances share an incompatible new `HOME` | Check release notes, APIs, Java, and rollback plan |

### 9.1. Quick Diagnostic Checklist

When an instance malfunctions, proceed in order:

1. Identify the JVM's PID and command line.
2. Confirm the process's `CATALINA_HOME` and `CATALINA_BASE`.
3. Confirm the service manager passes the expected environment variables.
4. Read logs from the right `BASE`.
5. Check ports and file permissions.
6. Check deployment state of the Context and application.
7. Check JVM memory, threads, and downstream services.
8. Compare the failing instance's config with a healthy instance, changing only one identified factor at a time.

Do not copy an entire `conf` directory from another instance as a quick fix. Two `BASE`s can have different ports, Hosts, resources, credentials, and paths.

## 10. Lab Exercise: Running Two Instances Sharing One Installation

The objective is to run two Tomcat processes using the same `CATALINA_HOME` with separate `CATALINA_BASE` directories.

### Step 1: Prepare Directories

Create the shared installation and two instance directories:

~~~text
/opt/tomcat/apache-tomcat-10.1
/srv/tomcat/instances/orders
/srv/tomcat/instances/catalog
~~~

You can initialize both `BASE` directories from the distribution's template structure, copying required config directories into each `BASE`. Keep `conf` separate and create dedicated `logs`, `temp`, `webapps`, and `work`. Never share a `BASE` directory concurrently between two processes.

### Step 2: Configure Ports

In the `orders` `BASE`, set HTTP port `8081` and shutdown port `8105`. In the `catalog` `BASE`, set HTTP port `8082` and shutdown port `8205`. If using HTTPS, AJP, or remote JMX, assign separate ports or disable unneeded services.

### Step 3: Validate Configuration

Set `HOME` and `BASE` for `orders` and run `configtest`. Repeat for `catalog`. Confirm configuration logs show no errors and ports do not overlap.

### Step 4: Launch Both Instances

Open two separate terminals. In the first terminal:

~~~bash
export CATALINA_HOME=/opt/tomcat/apache-tomcat-10.1
export CATALINA_BASE=/srv/tomcat/instances/orders
"$CATALINA_HOME/bin/catalina.sh" run
~~~

In the second terminal:

~~~bash
export CATALINA_HOME=/opt/tomcat/apache-tomcat-10.1
export CATALINA_BASE=/srv/tomcat/instances/catalog
"$CATALINA_HOME/bin/catalina.sh" run
~~~

Each terminal holds an independent process. Do not alter environment variables in a running terminal expecting that process to switch to another `BASE`.

### Step 5: Verify Independence

- Access `http://localhost:8081` and `http://localhost:8082`.
- Verify each instance writes logs to its respective `BASE`.
- Stop `orders` and confirm `catalog` continues serving requests.
- Change a specific setting in `catalog`'s `BASE` and verify it does not affect `orders`'s `BASE`.
- Verify the two instances have distinct PIDs and shutdown ports.

### Step 6: Simulate a Controlled Failure Scenario

In the lab environment, intentionally configure duplicate HTTP ports and try starting the second instance. Observe the bind error in logs, identify the process occupying the port, and fix the port in the right `BASE`. Then restart and confirm both instances operate cleanly.

Never perform intentional port-conflict or process-stop experiments in production.

## 11. Per-Instance Backup and Restore

Separating `BASE` gives backups a clear scope. For each instance, identify what to back up:

- `conf/`: server configs, logging, Context descriptors, and security settings.
- `setenv` files or service configs: JVM options, environment variables, and startup parameters.
- WARs or release artifacts: keep the exact deployed application version.
- Keystores, truststores, and secrets: back up per security, encryption, and access control policies.
- Data outside Tomcat: databases, uploaded files, session stores, or other external resources used by the app.

`logs`, `temp`, and `work` normally do not belong in config-restore backups, though logs may be archived separately for audit and investigation. `work` contains regenerable data; never treat it as the canonical source of an application.

When restoring:

1. Prepare the right `CATALINA_HOME` and compatible Java version.
2. Restore `CATALINA_BASE` to the proper location.
3. Verify ownership and read/write permissions.
4. Check that ports do not collide with running instances.
5. Verify keystore, resource, and secret paths.
6. Run `configtest`, start up, hit health endpoints, and inspect logs.

Never overwrite a running `BASE` during restore without first stopping the process and preparing a rollback plan.

## 12. Expected Learning Outcomes

After completing this lesson, learners should be able to:

- Explain the distinct roles of `CATALINA_HOME` and `CATALINA_BASE`.
- Organize a shared Tomcat installation with multiple separate `BASE` directories.
- Declare environment variables and launch the right instance on Linux, macOS, or Windows.
- Isolate configurations, applications, `logs`, `temp`, `work`, libraries, and JVM options per instance.
- Avoid conflicts across ports, PIDs, shutdown endpoints, and permissions.
- Plan `HOME` upgrades, multi-version Tomcat setups, and rollbacks.
- Back up, restore, and diagnose one instance without disrupting unaffected instances.

In production operations, always document the mapping between binaries, Java version, `CATALINA_HOME`, each `CATALINA_BASE`, service name, ports, and artifact versions. This is the minimum map needed to know where a process runs from, which configuration it uses, and what scope any action affects.
