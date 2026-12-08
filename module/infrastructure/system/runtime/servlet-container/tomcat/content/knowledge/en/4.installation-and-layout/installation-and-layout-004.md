# CATALINA_HOME and CATALINA_BASE

When installing Apache Tomcat, the two paths `CATALINA_HOME` and `CATALINA_BASE` determine where Tomcat loads its program binaries, which instance's configuration it reads, and where it writes operational data. Understanding these two concepts correctly enables structured Tomcat installations, running multiple instances on the same host, separating configurations across environments, and safer version upgrades.

In operating Java web applications, Tomcat is more than a directory of executables. Each instance also has Connector, Host, and Context configurations, WAR applications, logs, temporary files, compiled JSPs, and other runtime data. `CATALINA_HOME` and `CATALINA_BASE` divide these two sets of responsibilities.

## 1. The Two Concepts and Their Roles

### 1.1. `CATALINA_HOME`: The Tomcat Installation

`CATALINA_HOME` points to the Tomcat installation directory, which holds the program components used to launch and run the container. This is where scripts, core libraries, and files from the Tomcat distribution are stored.

Example:

~~~text
/opt/apache-tomcat-11.0.x
~~~

This directory typically contains:

- `bin`: scripts to start, stop, inspect, and manage Tomcat.
- `lib`: core Tomcat libraries such as bootstrap, Catalina, Coyote, Jasper, and bundled foundational libraries.
- `LICENSE`, `NOTICE`, `RELEASE-NOTES`, and distribution documentation.

You can think of `CATALINA_HOME` as the program software of a Tomcat version. On a production server, operations teams typically manage this directory as an explicitly versioned installation and restrict write access from the service account.

### 1.2. `CATALINA_BASE`: Configuration and Data of an Instance

`CATALINA_BASE` points to the directory holding the configuration and runtime data of a specific Tomcat instance.

Example:

~~~text
/srv/tomcat/shop-instance
~~~

This directory typically contains:

- `conf`: instance-specific configuration, especially `server.xml`.
- `logs`: instance logs.
- `webapps`: deployed web applications.
- `work`: working data generated during execution, such as compiled JSPs.
- `temp`: temporary files for the JVM and applications.
- `lib`: additional libraries shared within the scope of this instance.
- `bin`: instance-specific launch scripts or configuration, if needed.

`CATALINA_BASE` separates instance configuration and operational data from the Tomcat installation. As a result, a single Tomcat binary installation can launch multiple instances with separate configurations, ports, applications, and logs.

### 1.3. Relationship Between the Two Paths

| Property | `CATALINA_HOME` | `CATALINA_BASE` |
|---|---|---|
| Role | Tomcat program installation | Instance configuration and data |
| Sharing scope | Can be shared across multiple instances of the same version | Each instance should have its own base |
| Typical contents | `bin`, core `lib` | `conf`, `logs`, `webapps`, `work`, `temp` |
| Common changes | Installing a new Tomcat version | Port settings, deploying WARs, logs |
| Access permissions | Primarily read-only at runtime | Read config, write to required runtime areas |

If a separate `CATALINA_BASE` is not set, Tomcat defaults to using `CATALINA_HOME` as `CATALINA_BASE`. In that case, a single directory acts as both the installation and the instance's configuration/data location. This is a simple setup common in development environments or standalone single-instance deployments.

When `CATALINA_BASE` is set differently from `CATALINA_HOME`, Tomcat loads program binaries from `HOME` and instance configuration/data from `BASE`. Do not assume editing files in `HOME/conf` will affect an instance running with a separate `BASE`; the active configuration of that instance resides in `BASE/conf`.

## 2. Directory Structure When HOME and BASE Are Separated

A newly extracted Tomcat distribution contains several directories, including `conf`, `logs`, `temp`, and `webapps`. However, when running with a separate `CATALINA_BASE`, Tomcat uses the corresponding instance directories under `BASE`.

Example layout:

~~~text
/opt/
└── apache-tomcat-11.0.x/       # CATALINA_HOME
    ├── bin/
    ├── lib/
    ├── conf/                   # Initial sample configs from the distribution
    ├── logs/
    ├── temp/
    ├── webapps/
    └── work/

/srv/tomcat/
└── shop-instance/              # CATALINA_BASE
    ├── bin/                    # Custom scripts, if any
    ├── conf/                   # Active configuration of the instance
    │   ├── Catalina/
    │   ├── catalina.properties
    │   ├── context.xml
    │   ├── logging.properties
    │   ├── server.xml
    │   ├── tomcat-users.xml
    │   └── web.xml
    ├── lib/                    # Additional libraries for the instance
    ├── logs/                   # Instance logs
    ├── temp/                   # Temporary files
    ├── webapps/                # WARs and deployed applications
    └── work/                   # Working data / compiled JSPs
~~~

The directories serve the following roles:

| Directory | Function | Where Used When BASE Is Separated |
|---|---|---|
| `bin` | Tomcat runtime scripts and custom scripts | `HOME/bin`; `BASE/bin` can hold instance-specific scripts |
| `lib` | Core libraries and additional libraries | `HOME/lib` for distribution libraries; `BASE/lib` for instance-specific shared libraries |
| `conf` | Container, Host, Context, and logging configuration | `BASE/conf` |
| `logs` | Catalina logs, localhost logs, access logs, and related logs | `BASE/logs` |
| `temp` | Temporary files during runtime | `BASE/temp` |
| `webapps` | WAR applications and application directories | `BASE/webapps` per default `appBase` |
| `work` | Runtime-generated files, such as servlets compiled from JSPs | `BASE/work` |

Some paths can be changed via Tomcat configuration, such as a Host's `appBase` or log locations. The table above describes the common default layout, not a rigid limit for every configuration.

### 2.1. Why Does BASE Need Its Own `conf` Directory?

`server.xml` defines critical components such as `Server`, `Service`, `Connector`, `Engine`, and `Host`. Two instances may need different HTTP ports, different virtual hosts, or different TLS settings. If both read the same `server.xml`, they normally cannot be configured independently.

Other files in `conf` also serve specific roles:

- `catalina.properties`: system properties and Tomcat class loader configuration.
- `web.xml`: default configuration for web applications in the container.
- `context.xml`: default Context configuration.
- `logging.properties`: Tomcat JULI logging configuration.
- `tomcat-users.xml`: users and roles for administrative features configured to use this Realm file.
- `Catalina/localhost`: can contain per-application Context descriptors.

When creating a new `BASE`, initialize the instance's configuration from a configuration set compatible with the Tomcat version. Do not let two instances modify the same set of `conf` files.

### 2.2. `BASE/lib` and `HOME/lib`

`HOME/lib` contains libraries from the Tomcat distribution. `BASE/lib` can hold additional libraries shared among applications within one instance according to class loader configuration.

Distinguish three common locations:

| Location | Typical Visibility Scope |
|---|---|
| `CATALINA_HOME/lib` | Libraries tied to the installation; may be shared across multiple instances |
| `CATALINA_BASE/lib` | Additional libraries scoped to a single instance |
| `WEB-INF/lib` | Libraries private to a single web application |

Do not place all application dependencies into `HOME/lib`. Doing so can cause different applications or instances to unexpectedly share a library version, creating classloader conflicts or making upgrades hard to control. Libraries serving a single application should be packaged inside `WEB-INF/lib` per standard deployment practice.

## 3. Setting Up an Instance with Separate HOME and BASE

Suppose Tomcat is installed at `/opt/apache-tomcat-11.0.x` and you want to run the `shop` application in a separate instance at `/srv/tomcat/shop-instance`.

### 3.1. Prepare the Installation

Extract the Tomcat distribution into an explicitly versioned directory:

~~~text
/opt/apache-tomcat-11.0.x
~~~

This directory becomes `CATALINA_HOME`. Keep the distribution structure intact and do not mix files from multiple Tomcat versions inside the same `HOME`.

### 3.2. Create the BASE Directory

On Linux, example preparation commands might be:

~~~bash
export CATALINA_HOME=/opt/apache-tomcat-11.0.x
export CATALINA_BASE=/srv/tomcat/shop-instance

sudo install -d -o tomcat -g tomcat "$CATALINA_BASE"
sudo cp -a "$CATALINA_HOME/conf" "$CATALINA_BASE/"
sudo install -d -o tomcat -g tomcat \
  "$CATALINA_BASE/bin" \
  "$CATALINA_BASE/lib" \
  "$CATALINA_BASE/logs" \
  "$CATALINA_BASE/temp" \
  "$CATALINA_BASE/webapps" \
  "$CATALINA_BASE/work"

sudo chown -R tomcat:tomcat "$CATALINA_BASE"
~~~

These commands illustrate initializing a new `BASE`. Only copy `conf` when `BASE` does not yet hold configuration you need to preserve. If `BASE` is already in use, back up and merge changes deliberately to avoid overwriting an active `server.xml` or other running config files.

The `tomcat` account is an example service account. Create an OS account conforming to server policies and grant write access to the required runtime directories.

### 3.3. Set Environment Variables and Run

In a Linux shell:

~~~bash
export CATALINA_HOME=/opt/apache-tomcat-11.0.x
export CATALINA_BASE=/srv/tomcat/shop-instance

"$CATALINA_HOME/bin/catalina.sh" run
~~~

The `run` command keeps the Tomcat process in the foreground, useful under systemd or inside containers. When a background startup script is needed, `catalina.sh start` can be used; ensure environment variables are properly set in the service execution environment.

On Windows Command Prompt, for example:

~~~bat
set "CATALINA_HOME=C:\apps\apache-tomcat-11.0.x"
set "CATALINA_BASE=D:\tomcat-instances\shop-instance"

"%CATALINA_HOME%\bin\catalina.bat" run
~~~

The `set` commands above only set variables for the current Command Prompt window and child processes launched from it. If running Tomcat as a Windows Service, configure the service instance and corresponding `HOME`/`BASE` paths using Tomcat's service installation tool.

### 3.4. Verify Tomcat Uses the Expected HOME and BASE

You can use the `version` script to inspect the version and paths recognized by the script:

~~~bash
"$CATALINA_HOME/bin/catalina.sh" version
~~~

Inside the Java process, Tomcat also sets system properties:

~~~java
String home = System.getProperty("catalina.home");
String base = System.getProperty("catalina.base");

System.out.println("CATALINA_HOME = " + home);
System.out.println("CATALINA_BASE = " + base);
~~~

The `CATALINA_HOME` and `CATALINA_BASE` environment variables are used by the script to configure the runtime environment. Inside the JVM, you can inspect the `catalina.home` and `catalina.base` properties.

If an instance unexpectedly reads the wrong `server.xml` or writes logs to another directory, check these two values before editing configs.

## 4. Running Multiple Instances from One `CATALINA_HOME`

A major advantage of separating `HOME` and `BASE` is being able to use a single Tomcat installation to run multiple instances on the same host.

Example:

~~~text
/opt/apache-tomcat-11.0.x/          # One CATALINA_HOME
/srv/tomcat/
├── shop-instance/                  # First CATALINA_BASE
│   ├── conf/
│   ├── logs/
│   ├── temp/
│   ├── webapps/
│   └── work/
└── admin-instance/                 # Second CATALINA_BASE
    ├── conf/
    ├── logs/
    ├── temp/
    ├── webapps/
    └── work/
~~~

Both instances share the core libraries in `HOME` while keeping separate configurations, applications, and writable data directories.

### 4.1. Configure Separate Ports per Instance

Each instance generally needs its own set of ports. For example:

| Component | `shop-instance` | `admin-instance` |
|---|---:|---:|
| Shutdown port | 8005 | 8105 |
| HTTP Connector | 8080 | 8180 |
| HTTPS Connector if enabled | 8443 | 8543 |
| AJP Connector if configured | 8009 | 8109 |

The values above are only examples. Check ports already in use and configure the actual Connectors in each `BASE/conf/server.xml`. AJP does not need to be enabled if the architecture does not use it.

It is not just the HTTP port that must avoid conflicts. Shutdown, HTTPS, AJP, JMX, or custom management ports if present must also be accounted for. If two instances attempt to bind the same port, one process may fail to start and logs typically show a bind / address already in use error.

### 4.2. Launch Each Instance

Each instance needs its own process environment. Example running `shop-instance`:

~~~bash
export CATALINA_HOME=/opt/apache-tomcat-11.0.x
export CATALINA_BASE=/srv/tomcat/shop-instance
"$CATALINA_HOME/bin/catalina.sh" run
~~~

And in another service or shell running `admin-instance`:

~~~bash
export CATALINA_HOME=/opt/apache-tomcat-11.0.x
export CATALINA_BASE=/srv/tomcat/admin-instance
"$CATALINA_HOME/bin/catalina.sh" run
~~~

The two processes must receive different `CATALINA_BASE` paths. Never run two Tomcat processes concurrently against the same `BASE` because they will overwrite each other's logs, `work`, `temp`, deployment state, and attempt to bind the same configured ports.

In production, create a separate service manager unit per instance. Each unit specifies the same `CATALINA_HOME` but a different `CATALINA_BASE`. Example of a minimal systemd service:

~~~ini
[Unit]
Description=Tomcat Shop Instance
After=network.target

[Service]
Type=simple
User=tomcat
Group=tomcat
Environment=CATALINA_HOME=/opt/apache-tomcat-11.0.x
Environment=CATALINA_BASE=/srv/tomcat/shop-instance
WorkingDirectory=/srv/tomcat/shop-instance
ExecStart=/opt/apache-tomcat-11.0.x/bin/catalina.sh run
Restart=on-failure
SuccessExitStatus=143

[Install]
WantedBy=multi-user.target
~~~

The second instance can use the same service template while changing the unit name, `CATALINA_BASE`, `WorkingDirectory`, and description. Adjust user/group, resource limits, Java environment variables, and restart policies according to your actual OS setup.

### 4.3. Why Must `logs`, `temp`, `work`, and `webapps` Be Separated?

If multiple instances share a runtime directory, they can overwrite or misread each other's data:

- `logs`: logs get interleaved, making it hard to identify the failing instance and apply separate retention policies.
- `temp`: temporary files may be deleted or altered while another instance is using them.
- `work`: compiled JSPs and working data can collide.
- `webapps`: instances may deploy different application versions; sharing a deployment directory breaks independence.
- `conf`: Connector and Host configs cannot be tuned separately.

Separating `BASE` gives each instance an independent deployment and operational lifecycle. Data that applications need to share should reside in a database, object storage, or dedicated service rather than sharing Tomcat's internal directories to exchange state.

## 5. Scope of Configuration and Libraries

### 5.1. `server.xml` Belongs to `BASE`

When running with a separate `BASE`, the active configuration file is:

~~~text
$CATALINA_BASE/conf/server.xml
~~~

For example, the HTTP Connector can be configured in each instance's `server.xml`:

~~~xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    connectionTimeout="20000"
    redirectPort="8443" />
~~~

The second instance can use port `8180` in its own `server.xml`. Do not edit `HOME/conf/server.xml` expecting to affect both instances if each instance runs with a separate `BASE`.

### 5.2. Shared Libraries vs. Application Libraries

Deciding whether to place a library in `HOME/lib`, `BASE/lib`, or `WEB-INF/lib` affects class loader visibility and upgradability.

- Core Tomcat libraries belong in `HOME/lib`, supplied by the distribution.
- Additional libraries truly shared across applications of a single instance can be placed in `BASE/lib` if class loader configuration allows.
- Application-specific libraries normally reside in `WEB-INF/lib` inside the WAR.

Avoid replacing core Tomcat libraries by copying different JAR versions into `HOME/lib`. Also avoid placing multiple versions of the same library at different levels without understanding class loader order. When encountering `NoSuchMethodError`, `ClassCastException`, or `LinkageError`, inspect the dependency tree and which JARs are being loaded.

### 5.3. JVM Options and Startup Configuration

Each instance may require different JVM settings, such as heap, GC logging, system properties, or environment variables. These can be configured through the service manager or `setenv` scripts matching how Tomcat is launched.

Common variables include:

- `JAVA_HOME`: location of the JDK/JRE used by the scripts.
- `JAVA_OPTS`: JVM options applied to Java invocations by the scripts, including some non-server commands.
- `CATALINA_OPTS`: options specifically for the Tomcat process on `start`/`run`.
- `CATALINA_HOME` and `CATALINA_BASE`: specify the installation and instance.

Example:

~~~bash
export CATALINA_OPTS="-Xms1g -Xmx2g"
~~~

In a multi-instance environment, avoid using a single global variable indiscriminately if processes need different heap sizes or GC policies. Set variables per unit, environment file, or `setenv` inside each `BASE` per administrative procedures.

## 6. Upgrading Tomcat When HOME and BASE Are Separated

Separating `HOME` from `BASE` supports controlled upgrades. You can install a new Tomcat version into a new `HOME` while keeping the existing `BASE` as the source of instance configs and data. However, configurations and libraries are not automatically compatible across every version.

Example versioned layout:

~~~text
/opt/
├── apache-tomcat-10.1.x/
└── apache-tomcat-11.0.x/

/srv/tomcat/
└── shop-instance/
    ├── conf/
    ├── logs/
    ├── webapps/
    ├── temp/
    └── work/
~~~

An upgrade process should follow these steps:

1. **Document the current version.** Record Tomcat version, Java, `CATALINA_HOME`, `CATALINA_BASE`, JVM variables, and service configs.
2. **Back up BASE.** Back up `conf`, applications, external config files, and required data. Logs can be retained per separate retention policy.
3. **Install the new HOME.** Extract the new Tomcat version into a separate versioned directory; do not overwrite the running `HOME`.
4. **Compare configurations.** Diff the new `conf` set against the current `conf`; check changes in `server.xml`, `web.xml`, `context.xml`, `catalina.properties`, and `logging.properties`.
5. **Check compatibility.** Verify Java version, Servlet/Jakarta namespace, application libraries, JDBC drivers, TLS, and Connectors.
6. **Test with a separate BASE.** Create a cloned `BASE` or staging environment to test with the new `HOME`. Adjust ports and auxiliary endpoints to avoid collisions.
7. **Controlled cutover.** Stop the old instance, apply tested configs, then start with the new `HOME` and target `BASE`.
8. **Verify post-upgrade.** Inspect startup logs, deployments, health endpoints, app access, database, sessions, TLS, and logs.

A `BASE` can be reused for a new version after compatibility review, but never run two Tomcat versions simultaneously against the same `BASE`. If parallel testing or quick rollback is needed, create a separate `BASE` for the test instance.

The `work` and `temp` directories typically contain regenerable data. When troubleshooting post-upgrade issues, consider clearing these directories while the instance is stopped according to operational procedures. Do not arbitrarily delete them while the JVM is running, and never delete application data treated as persistent.

## 7. Access Permissions and Operational Safety

Separating `HOME` and `BASE` also helps restrict access rights:

- The Tomcat service account typically only needs read permission on `HOME` and write permission on required runtime directories inside `BASE`.
- Do not grant application or service accounts write access to core libraries in `HOME`.
- Restrict write access to `BASE/conf`; only administrators or controlled deployment pipelines should modify configs.
- Do not store passwords, private keys, or secrets in repositories or public `webapps` directories.
- Protect management endpoints and do not expose management ports to untrusted networks.
- Apply log rotation and size limits so logs do not fill the filesystem.
- Monitor disk usage of `logs`, `temp`, `work`, and `webapps`; alert before partitions fill up.
- Avoid sharing one `BASE` between two processes, even if they run under different user accounts.

If `HOME` is updated by an installation workflow, ensure running instances do not have libraries modified beneath an active JVM. Deploy the new `HOME` to a separate directory and switch instances after testing.

## 8. Common Errors When Configuring HOME and BASE

| Symptom | Common Cause | How to Check |
|---|---|---|
| Tomcat runs the wrong version | `CATALINA_HOME` points to old directory or script invoked from another `HOME` | Check `catalina.sh version` and process command line |
| Reads the wrong `server.xml` | `CATALINA_BASE` not set or points to wrong path | Check `catalina.base` and `BASE/conf/server.xml` |
| Logs appear in unexpected directory | `BASE` not set or logging path configured explicitly | Check `catalina.base` and `logging.properties` |
| Cannot write `logs`/`work`/`temp` | Tomcat account lacks write permissions | Check owner, group, and permissions on `BASE` |
| Port bind failed | Two instances share the same port | Inspect Connectors and ports in each `server.xml` |
| Application not found | WAR placed in another `BASE` or `appBase` changed | Check Host `appBase` and deployment logs |
| Class or library errors | JAR placed in wrong scope or version conflict | Inspect `HOME/lib`, `BASE/lib`, `WEB-INF/lib`, and class loader |
| Fails to start after changing `HOME` | Incompatible Java or incompatible `BASE/conf` | Read startup logs, check Java, and compare configs |
| Two instances interfere with each other | Shared `BASE` or shared writable runtime directory | Verify each process has its own `catalina.base` |

### 8.1. Inspecting Properties Inside the JVM

If you have access to the Java process, use `jcmd` to inspect system properties:

~~~bash
jcmd <PID> VM.system_properties | grep -E 'catalina.home|catalina.base|java.home'
~~~

On Windows, run `jcmd` from the JDK's `bin` directory and filter output with `findstr`:

~~~bat
jcmd <PID> VM.system_properties | findstr "catalina.home catalina.base java.home"
~~~

Replace `PID` with the process ID of the instance to inspect. When multiple Tomcat processes exist on a server, verify the exact PID before reading from or signaling a process.

### 8.2. Checking Configuration Before Startup

You can use `catalina.sh configtest` to validate configuration with the configured `HOME`/`BASE` environment:

~~~bash
export CATALINA_HOME=/opt/apache-tomcat-11.0.x
export CATALINA_BASE=/srv/tomcat/shop-instance
"$CATALINA_HOME/bin/catalina.sh" configtest
~~~

This command is useful for catching basic syntax or configuration issues before startup. It does not replace testing the application, database connections, TLS, or external dependencies.

## 9. Instance Layout Design Checklist

Before putting Tomcat into operation, confirm:

1. `CATALINA_HOME` points to the correct explicitly versioned Tomcat distribution.
2. `CATALINA_BASE` points to the instance's dedicated directory.
3. `BASE/conf` contains all required configs and has been verified.
4. `BASE/logs`, `BASE/temp`, `BASE/webapps`, and `BASE/work` exist with appropriate permissions.
5. No other process uses the same `BASE`.
6. Each instance has dedicated HTTP/HTTPS, shutdown, and auxiliary ports.
7. Libraries are placed in the proper scope: `HOME/lib`, `BASE/lib`, or `WEB-INF/lib`.
8. JVM options and environment variables are scoped per instance as needed.
9. The service manager launches the right `catalina.sh` or `catalina.bat` from the chosen `HOME`.
10. Log rotation, config backups, and disk usage monitoring are configured.
11. Upgrade workflow uses versioned `HOME` directories and a test environment.
12. `catalina.home` and `catalina.base` values are verified on the actual running process.

## 10. Conclusion

`CATALINA_HOME` is the Tomcat program installation; `CATALINA_BASE` is an instance's configuration and data area. When no separate `BASE` is set, Tomcat uses `HOME` as `BASE`. When the two paths are separated, a single `HOME` can serve multiple instances, each with its own `server.xml`, applications, `logs`, `temp`, and `work`.

This design separates administrative privileges, deploys multiple applications independently, and enables versioned Tomcat upgrades. For stable operations, ensure each process has its own `BASE`, ports do not collide, libraries sit in the proper scope, configs match the version, and runtime directories have appropriate permissions.

## References

- [Apache Tomcat 11 – Introduction](https://tomcat.apache.org/tomcat-11.0-doc/introduction.html): introduces Tomcat's structure and components.
- [Apache Tomcat 11 – RUNNING.txt](https://tomcat.apache.org/tomcat-11.0-doc/RUNNING.txt): guide to installing, setting `CATALINA_HOME`, `CATALINA_BASE`, and launching Tomcat.
- [Apache Tomcat 11 – Configuration Reference](https://tomcat.apache.org/tomcat-11.0-doc/config/): reference for `Server`, `Service`, `Connector`, `Engine`, `Host`, and `Context` configurations.
- [Apache Tomcat 11 – Class Loader HOW-TO](https://tomcat.apache.org/tomcat-11.0-doc/class-loader-howto.html): explains class loader scopes, order, and library placement.
