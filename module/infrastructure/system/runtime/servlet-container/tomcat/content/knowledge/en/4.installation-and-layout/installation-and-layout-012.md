# Running Multiple Instances with Independent Ports and Directories

## 1. When Is Running Multiple Tomcat Instances Needed?

A server may run multiple Tomcat instances when separating applications by environment, service group, maintenance schedule, or resource profile. For example, a single Linux host can run one instance for a storefront application and another for an internal API. Each instance maintains its own configuration, listening ports, logs, deployment directory, and process lifecycle.

In Tomcat, distinguish two organizational patterns:

- **Multiple Hosts in one instance:** virtual hosts and applications run inside the same JVM, sharing Connectors and most process resources.
- **Multiple instances:** each instance is a separate Tomcat/JVM process with its own `CATALINA_BASE`, configuration, and ports. Instances can share one Tomcat installation via `CATALINA_HOME`.

Multiple instances isolate startup, shutdown, deployment lifecycles, and resource limits. However, they still share CPU, RAM, disk, kernel, and network interfaces of the physical or virtual machine. If one instance exhausts CPU or memory, other instances can still be impacted. Separating `CATALINA_BASE` also does not create OS-level security isolation like containers or virtual machines.

## 2. Distinguishing `CATALINA_HOME` and `CATALINA_BASE`

Tomcat supports sharing one installation across multiple instances via two environment variables:

| Component | Meaning | Example |
|---|---|---|
| `CATALINA_HOME` | Tomcat installation directory holding startup scripts, libraries, and shared executables. | `/opt/apache-tomcat` |
| `CATALINA_BASE` | Data and configuration directory for a specific instance. | `/srv/tomcat/instance-a` |

If `CATALINA_BASE` is unset, Tomcat scripts normally default to `CATALINA_HOME` as the base. When running multiple instances, assign a separate `CATALINA_BASE` to each process. Never let multiple instances share one base because they will contend over config files, logs, working directories, PIDs, and deployment state.

One `CATALINA_HOME` can serve multiple `CATALINA_BASE` instances if they run the same Tomcat version and shared library set. When different Tomcat versions are needed, use a dedicated `CATALINA_HOME` per version to avoid binary and shared-library conflicts.

## 3. Directory Structure for Multiple Instances

Suppose Tomcat is installed at `/opt/apache-tomcat` and we create two instances:

```text
/opt/apache-tomcat/                 # Shared CATALINA_HOME
├── bin/
├── lib/
└── ...

/srv/tomcat/
├── instance-a/                     # CATALINA_BASE of instance A
│   ├── bin/                        # optional setenv.sh
│   ├── conf/                       # server.xml, web.xml, context...
│   ├── lib/                        # instance-specific libraries (if needed)
│   ├── logs/                       # dedicated logs
│   ├── temp/                       # temp files and PID if configured
│   ├── webapps/                    # WARs and deployed apps
│   └── work/                       # working data / compiled JSPs
└── instance-b/                     # CATALINA_BASE of instance B
    ├── bin/
    ├── conf/
    ├── lib/
    ├── logs/
    ├── temp/
    ├── webapps/
    └── work/
```

The `conf`, `logs`, `temp`, `webapps`, and `work` directories must be separated per instance. `lib` inside `CATALINA_BASE` can hold extra instance-specific libraries; globally shared libraries live in `CATALINA_HOME/lib`. The base's `bin` directory can hold `setenv.sh` or `setenv.bat` for instance-specific environment settings. You do not need to copy all of `CATALINA_HOME` into each base.

Separating directories prevents processes from overwriting configs and logs, while allowing independent backups and deployments per instance. It does not automatically isolate files from other OS users: OS permissions must still be configured properly.

## 4. Preparing `CATALINA_BASE`

Example creating two bases on Linux. Run under an administrative account, then assign ownership to the Tomcat runtime account:

```bash
export CATALINA_HOME=/opt/apache-tomcat

for INSTANCE in instance-a instance-b; do
    BASE="/srv/tomcat/${INSTANCE}"
    install -d "${BASE}"
    cp -a "${CATALINA_HOME}/conf" "${BASE}/"
    install -d "${BASE}/bin" "${BASE}/lib" "${BASE}/logs" \
        "${BASE}/temp" "${BASE}/webapps" "${BASE}/work"
done

chown -R tomcat:tomcat /srv/tomcat/instance-a /srv/tomcat/instance-b
```

The `cp` command assumes each base does not yet have a `conf` directory. If a base is already initialized, never overwrite blindly or you risk losing active instance configuration. Back up and merge changes carefully.

After copying, each base holds its own `conf/server.xml`. Configuration inside `CATALINA_BASE/conf` governs that instance. Check any relative paths inside configurations—such as `appBase`, `keystoreFile`, `Valve` logs, and other resources—since they resolve relative to the base or per component rules.

## 5. Assigning Unique Ports per Instance

Instances bound to the same IP address cannot share an identical address/port/protocol tuple. Plan a port table before starting:

| Port Type | Instance A | Instance B | Purpose |
|---|---:|---:|---|
| Shutdown | 8005 | 8006 | Receives Tomcat shutdown command; should bind only to loopback. |
| HTTP | 8080 | 8081 | Receives HTTP requests. |
| HTTPS (if enabled) | 8443 | 8444 | Receives direct HTTPS requests at Tomcat. |
| AJP (if enabled) | 8009 | 8010 | AJP connections from a trusted reverse proxy. |
| JMX/RMI (if enabled) | Dedicated port | Dedicated port | Remote management/monitoring; configure both registry and server ports if using RMI. |

This table is illustrative, not a requirement to enable every protocol. If AJP is unused, remove or disable the AJP Connector instead of opening unnecessary ports. When TLS terminates at a reverse proxy that speaks HTTP to backends, each instance may need only an internal HTTP port.

`redirectPort` attributes on HTTP Connectors also need adjusting per instance. `redirectPort` merely specifies the target port when Tomcat redirects a request requiring transport security; the attribute itself **does not create an HTTPS Connector**. If direct HTTPS is required, configure a corresponding TLS Connector.

Port conflicts also depend on bind addresses. Two processes can bind the same port number on two distinct local IP addresses if configuration and OS allow, though the simplest and most maintainable pattern is assigning distinct port numbers across instances on the same IP. Also check for unrelated processes occupying ports before deploying.

## 6. Configuring `server.xml` per Instance

In each instance's `CATALINA_BASE`, open `conf/server.xml` and update ports on the `Server` element and Connectors. Example for instance A:

```xml
<Server port="8005" address="127.0.0.1" shutdown="SHUTDOWN">
    <Service name="Catalina">
        <Connector
            port="8080"
            address="127.0.0.1"
            protocol="org.apache.coyote.http11.Http11NioProtocol"
            connectionTimeout="20000"
            redirectPort="8443" />

        <!-- Add HTTPS Connector here if the instance terminates TLS. -->
        <!-- Configure AJP only if needed and restrict allowed source hosts. -->

        <Engine name="Catalina" defaultHost="localhost">
            <Host name="localhost" appBase="webapps"
                  unpackWARs="true" autoDeploy="false" />
        </Engine>
    </Service>
</Server>
```

Instance B uses a similar structure but needs shutdown port `8006`, HTTP `8081`, and `redirectPort="8444"` if HTTPS is configured on `8444`. If an HTTPS Connector exists, Connector B's actual port must also be `8444`, with certificates/keystores configured per that instance's policies.

`address="127.0.0.1"` in the example limits shutdown and HTTP ports to loopback. This works when a reverse proxy runs on the same machine. If the proxy runs on another host, bind the HTTP Connector to an appropriate private network address and restrict firewall rules to proxy source IPs. Do not bind backends to all interfaces unnecessarily.

The `Server` shutdown port is a control port, not an HTTP port. It listens for the configured shutdown string and can stop the instance. Tomcat typically defaults to loopback if no address is set; keep this port off public networks and never treat the shutdown string as strong authentication. Setting `port="-1"` disables the TCP shutdown port; processes must then be stopped via the service manager or OS process controls.

If enabling AJP, assign each instance its own port, allow only trusted proxies to connect, and configure secrets per Tomcat version rules. Never expose AJP directly to the Internet. For remote JMX/RMI, assign fixed ports, authentication, encryption, and firewall rules; avoid exposing unsecured JMX on public addresses.

## 7. Starting and Stopping Multiple Instances on Linux

Each script invocation passes the shared `CATALINA_HOME` and an instance-specific `CATALINA_BASE`. You can run in foreground to watch logs during testing:

```bash
export CATALINA_HOME=/opt/apache-tomcat

# Instance A
export CATALINA_BASE=/srv/tomcat/instance-a
export CATALINA_PID="${CATALINA_BASE}/temp/tomcat.pid"
export CATALINA_OPTS="-Xms512m -Xmx1024m"
"${CATALINA_HOME}/bin/catalina.sh" run
```

Open a separate terminal or service for instance B:

```bash
export CATALINA_HOME=/opt/apache-tomcat
export CATALINA_BASE=/srv/tomcat/instance-b
export CATALINA_PID="${CATALINA_BASE}/temp/tomcat.pid"
export CATALINA_OPTS="-Xms512m -Xmx1024m"
"${CATALINA_HOME}/bin/catalina.sh" run
```

Each process receives its own environment at startup. Do not mutate `CATALINA_BASE` within a shared service environment managing multiple processes without ensuring each process gets the right value. If running in background with `catalina.sh start`, pass the matching `CATALINA_BASE` and `CATALINA_PID` when stopping via `catalina.sh stop`.

In production, manage each instance with a dedicated systemd service or a parameterized template unit. Example simple template `/etc/systemd/system/tomcat@.service`:

```ini
[Unit]
Description=Apache Tomcat instance %i
After=network.target

[Service]
Type=simple
User=tomcat
Group=tomcat
Environment=CATALINA_HOME=/opt/apache-tomcat
Environment=CATALINA_BASE=/srv/tomcat/%i
Environment=CATALINA_PID=/srv/tomcat/%i/temp/tomcat.pid
ExecStart=/opt/apache-tomcat/bin/catalina.sh run
ExecStop=/opt/apache-tomcat/bin/catalina.sh stop
SuccessExitStatus=143
Restart=on-failure
TimeoutStopSec=60
UMask=0027

[Install]
WantedBy=multi-user.target
```

With the prepared directory layout, both services can be managed independently:

```bash
systemctl daemon-reload
systemctl enable --now tomcat@instance-a
systemctl enable --now tomcat@instance-b

systemctl status tomcat@instance-a
systemctl status tomcat@instance-b
```

When stopping or restarting, target the exact instance service. If OS-level file isolation between instances is required, create separate user/group accounts per instance and adjust units and directory permissions accordingly; the template above uses a shared `tomcat` user for operational simplicity.

## 8. Running Multiple Instances on Windows

On Windows, the principle remains identical to Linux: each process or Windows service must receive the shared `CATALINA_HOME` and its own `CATALINA_BASE`. You can open two Command Prompt windows:

```bat
set "CATALINA_HOME=C:\apache-tomcat"
set "CATALINA_BASE=D:\tomcat\instance-a"
call "%CATALINA_HOME%\bin\catalina.bat" run
```

In the second window:

```bat
set "CATALINA_HOME=C:\apache-tomcat"
set "CATALINA_BASE=D:\tomcat\instance-b"
call "%CATALINA_HOME%\bin\catalina.bat" run
```

Both bases must have separate `conf/server.xml` files and unique ports. When running as Windows Services, each instance needs a unique service name and service wrapper (Procrun) settings pointing to its exact `CATALINA_HOME`, `CATALINA_BASE`, Java runtime, and JVM flags. Never install two services with the same name or point two services to the same base. Service installation/update syntax depends on the Tomcat distribution and bundled Procrun version; use `service.bat` and documentation for the exact release rather than copying flags from another server.

## 9. Configuring Separate JVM Resources

Each Tomcat instance is an independent JVM, so heap and JVM options can be tuned individually. For example, instance A can use `-Xms512m -Xmx1024m`, while instance B uses `-Xms256m -Xmx768m`, depending on load and available RAM.

Options are typically set via `CATALINA_OPTS` or separate `setenv.sh`/`setenv.bat` files in `CATALINA_BASE/bin`. `CATALINA_OPTS` applies to the Tomcat JVM; `JAVA_OPTS` is used more broadly by scripts, including some management commands. Avoid declaring the same option in multiple places where values override each other or become ambiguous.

Example `setenv.sh` inside instance A's base:

```bash
#!/bin/sh
CATALINA_OPTS="${CATALINA_OPTS} -Xms512m -Xmx1024m"
export CATALINA_OPTS
```

Instance B's corresponding file can configure a different heap. Ensure files have appropriate permissions if required by the environment/scripts. With systemd, environment variables can also be managed via per-instance units or environment files instead of modifying shared scripts in `CATALINA_HOME/bin`.

Never allocate combined `-Xmx` across instances exceeding host RAM capacity. Reserve memory for the OS, page cache, reverse proxies, monitoring agents, and other processes. Beyond heap, every JVM uses metaspace, thread stacks, direct buffers, and native memory. Monitor RSS and actual memory usage rather than merely summing `-Xmx`.

Other limits must also be budgeted separately: `maxThreads`, `maxConnections`, file descriptor limits, application threads, database connection pools, and I/O limits. Two instances are isolated in configuration yet still compete for physical hardware resources.

## 10. Deploying Applications and Data per Instance

Applications are placed in each Host's `webapps` or configured `appBase`. Example:

```text
/srv/tomcat/instance-a/webapps/
├── ROOT.war
└── orders.war

/srv/tomcat/instance-b/webapps/
├── ROOT.war
└── reporting.war
```

`ROOT.war` in instances A and B are completely independent applications. Each instance has its own `conf/server.xml`, Context descriptors, logs, `work`, and `temp` directories. If both apps share a library, explicitly decide whether it belongs in shared `CATALINA_HOME/lib` or per-instance `CATALINA_BASE/lib`.

Never assign the same `appBase`, `work`, `temp`, or `logs` directory to two running instances. Sharing these directories causes collisions during WAR extraction, JSP compilation, temporary file creation, logging, or application reloads. When business data must be shared, use external storage designed for concurrency such as a database or object storage; never share Tomcat internal directories to synchronize state.

## 11. Verifying Instances After Startup

After startup, verify each process runs against the intended base and listens on the intended ports. On Linux, check services and sockets:

```bash
systemctl status tomcat@instance-a
systemctl status tomcat@instance-b

ss -ltnp | grep -E ':(8080|8081|8443|8444|8005|8006)\b'
```

Inspect separate logs:

```bash
tail -n 100 /srv/tomcat/instance-a/logs/catalina.out
tail -n 100 /srv/tomcat/instance-b/logs/catalina.out
```

Test requests to each backend port:

```bash
curl -i http://127.0.0.1:8080/
curl -i http://127.0.0.1:8081/
```

If apps route by `Host` header, test with the expected domain names:

```bash
curl -i -H "Host: shop.example.com" http://127.0.0.1:8080/
curl -i -H "Host: api.example.com" http://127.0.0.1:8081/
```

On Windows, use `Get-NetTCPConnection -State Listen` or `netstat -ano` to check ports and PIDs; match PIDs to the corresponding Java processes or services. Inspect logs inside each base's `logs` directory.

During checks, do not rely solely on an open port. Confirm responses originate from the right instance and app, logs write to the right base, and each service can stop and restart independently without impacting sibling instances.

## 12. Common Errors and Troubleshooting

| Symptom | Possible Cause | Inspection and Resolution |
|---|---|---|
| Second instance fails to start, reporting address already in use | Duplicate HTTP, HTTPS, shutdown, AJP, or JMX port. | Check all ports in `server.xml`, inspect listening PIDs, and assign unique ports. |
| Instance reads wrong config or logs to wrong directory | `CATALINA_BASE` unset or misconfigured in service. | Check environment of the exact process/service and `conf`, `logs`, `temp`, `work` paths. |
| Stopping one instance impacts another | Two services share `CATALINA_BASE`, PID file, or control script pointing to wrong base. | Separate base, PID, and service names; verify stop command targets the right instance. |
| App appears in both instances | WAR copied to both `appBase` paths or proxy routes to wrong backend. | Inspect `appBase`, artifacts, and proxy upstreams. |
| Cannot write logs or unpack WAR | Improper ownership/write permissions on base directories. | Grant minimal permissions to the exact instance's user; check disk space and mounts. |
| Instance frequently OOMs or host runs out of RAM | Combined heap and native memory exceed host budget. | Lower heap, cap threads/pools, inspect heap dumps and RSS; consider splitting hosts. |
| Service stopped yet Java process remains | Wrong/disabled shutdown port, stop targeted wrong base, or app blocked shutdown. | Inspect `Server port`, `CATALINA_BASE`, shutdown logs, and service manager stop timeouts. |
| Proxied request hits wrong instance | Misconfigured upstream, port, or `Host` header. | Inspect proxy access logs, backend ports, `Host` header, and test backend ports directly. |

When encountering port errors, check all management ports and optional protocols, not just HTTP. When encountering base errors, inspect the running process's environment; terminal values do not prove the service received the same configuration.

## 13. Security and Operational Principles

- Run each instance under a least-privilege OS account; consider separate users when file-level isolation is required.
- Grant read/write access strictly to the appropriate `CATALINA_BASE`; prevent applications from modifying shared binaries in `CATALINA_HOME`.
- Bind backend ports to loopback or private interfaces; restrict firewalls strictly to needed sources.
- Keep the shutdown port on loopback or disable it when using external process management; never expose control ports publicly.
- Disable AJP/JMX unless needed; when enabled, restrict allowed sources and configure version-appropriate protections.
- Budget heap, threads, and connection pools per instance within total host capacity.
- Back up `conf`, deployment artifacts, and necessary data separately per base; never treat logs or `work` as application backups.
- Monitor logs, disk space, open connections, busy threads, heap, GC, and service status per instance.
- When upgrading a shared `CATALINA_HOME`, plan testing and restarts for all dependent instances; validate compatibility before production rollout.
- When independent instance upgrades or mixed Tomcat versions are needed, maintain separate `CATALINA_HOME` installations per version group.

## 14. Checklist for Creating a New Instance

1. Select `CATALINA_HOME` and verify Tomcat/Java version compatibility.
2. Create a dedicated, absolute `CATALINA_BASE` path for the new instance.
3. Initialize `conf` from the matching distribution and create `logs`, `temp`, `webapps`, `work`, `lib`, and `bin` as needed.
4. Set directory permissions for the instance's runtime user.
5. Assign unique shutdown, HTTP, HTTPS, AJP, and JMX ports; disable unused protocols.
6. Verify `redirectPort`, bind addresses, keystores, and relative paths in configuration.
7. Configure heap, JVM options, PID, and unique service name.
8. Place WARs/Context descriptors in the right `appBase` and verify context paths.
9. Start the instance, inspect sockets, logs, and requests to the right application.
10. Test stopping and restarting the new instance while verifying sibling instances stay unaffected.

The multi-instance model allows one server to host multiple Tomcat processes with independent configurations and lifecycles. For stable operation, each process needs its own `CATALINA_BASE`, port allocation, PID, service definition, application directory, and resource budget; `CATALINA_HOME` should only be shared when instances genuinely share the same Tomcat version.
