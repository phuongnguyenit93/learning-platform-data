# Auditing Privileged Configurations and Unnecessary Features

An Apache Tomcat server can run Java web applications reliably while still exposing unnecessary capabilities: overly broad OS account privileges, management interfaces reachable from the Internet, AJP or JMX listening outside internal networks, uncontrolled hot-deploy features, or a Context granted privileges solely due to legacy configs. These capabilities may not cause immediate outages, yet they expand the attack surface and blast radius if an account, WAR, or network component is compromised.

**Server hardening** is the process of reducing privileges and features down to what the workload requires, then verifying the application continues functioning properly. It does not mean turning everything off or copying a "universally secure" `server.xml`. A Connector serving health checks, a Realm managing identities, or a protected Manager serving CI/CD may all be necessary. What matters is having a **business justification, owner, access boundary, and verification test** for every enabled capability.

This lesson belongs to the **Server Hardening** chapter of the `RUNTIME_SERVLET_CONTAINER_TOMCAT` module. Across the path of understanding Apache Tomcat as a Java servlet container—from Connectors, lifecycles, classloaders, WARs, sessions, and JNDI to TLS, logging, monitoring, performance, and production troubleshooting—this lesson focuses on auditing special privileges and unused features: discovery, risk assessment, minimal changes, verification, and rollback.

## 1. Distinguishing attack surface, privileges, and features

Three dimensions to audit in parallel:

| Concept | Tomcat examples | Consequence if weakly managed |
|---|---|---|
| Attack surface | HTTPS/HTTP/AJP/JMX connectors, Manager, Host Manager, debug endpoints | Gives attackers extra paths to send requests or trigger actions |
| Privileges | JVM execution user, write access to `appBase`, Manager accounts, JMX rights, `privileged` Context | A flaw or leaked credential enables actions far beyond requirements |
| Unnecessary features | Example apps, remote deployment, `autoDeploy`, TRACE, listings, debug listeners | Adds complexity and more components to patch, monitor, and protect |

A practical approach pairs **least privilege** with **minimum functionality** (enabling only needed capabilities). Instead of asking only "Does this feature exist?", ask "Who needs it, when, from which address, with what rights, and what breaks if disabled?"

### 1.1. Minimalist threat model

Suppose an Inventory service runs on Tomcat, receives HTTPS via a load balancer, uses a JNDI DataSource, and deploys WARs via a pipeline. Objectives:

- Users access APIs only over published HTTPS routes.
- Deployment pipelines write only approved artifacts and trigger approved rollouts.
- Operators view logs/metrics without implicitly holding rights to deploy WARs or execute code.
- Tomcat's JVM lacks root/Administrator privileges and arbitrary system-wide write access.
- AJP, debug ports, remote JMX, and Manager pages stay disabled unless used.
- Secrets, private keys, and sensitive configs never leak via web root or logs.

If a system has different needs—such as Apache httpd speaking AJP or operators using Manager over VPN—design matching safeguards rather than disabling critical components.

### 1.2. Boundary diagram

~~~mermaid
flowchart TD
    U[Internet Client] --> L[Load balancer / reverse proxy]
    L --> C[Tomcat HTTP(S) Connector]
    C --> W[Inventory Application]
    W --> D[(Database)]
    O[Operator / CI over management network] --> M[Manager or management API when permitted]
    M --> T[Tomcat management plane]
    S[Unprivileged service account] --> P[Tomcat process]
    P --> R[Read-only required WARs/configs/keys]
    P --> X[Write-only permitted logs/temp/work]
~~~

Arrows depict responsibility boundaries, not a requirement to enable every path on one system. The management plane requires dedicated access controls. Databases and secret stores must authenticate the application via issued identities rather than trusting Tomcat's IP address alone.

## 2. Inventory workflow before making changes

Hardening should begin with an evidence-backed inventory. For each instance:

1. Identify Tomcat version, Java runtime, and security patch schedule.
2. Identify `CATALINA_HOME`, `CATALINA_BASE`, PID, JVM account, and startup mechanism (systemd, Windows Service, container).
3. List listening TCP ports and the exact processes holding them.
4. Identify Engine/Host/Context, WARs, Manager/Host Manager, and still-needed operational endpoints.
5. Record HTTP/HTTPS/AJP Connectors, shutdown port, remote JMX, and debugging options.
6. Identify accounts, roles, Realms, directory ACLs, TLS private keys, and JNDI credentials.
7. Document how CI/CD deploys, who can replace WARs, and how rollback works.
8. Capture baseline health, login/sessions, TLS, real traffic, and monitoring.

Do not edit configs by looking at one `server.xml` file if Tomcat uses a separate `CATALINA_BASE` or runs multiple instances. Settings can also originate from environment/system properties, deployment descriptors, app frameworks, reverse proxies, or container runtimes.

### 2.1. Sample inventory record

| Item | What to record | Illustrative example |
|---|---|---|
| Instance | Environment name and `CATALINA_BASE` path | `inventory-prod-01` |
| Runtime | Running Tomcat/JDK builds | Record actual version, never infer from folder name |
| Account | Service user and OS groups | `tomcat-svc`, no sudo |
| Listeners | Bind addresses and ports | `127.0.0.1:8080`, no AJP |
| Management | Manager/JMX/SSH, permitted sources and users | VPN only or unused |
| Deployment | WAR release mechanism and write rights | Pipeline with immutable artifacts |
| TLS | Where TLS terminates, certs, and key owner | Load balancer or Tomcat |
| Configuration | `server.xml`, `context.xml`, `web.xml`, JVM flags | Version-controlled with rollback |

Populate this table from live system inspection rather than copying illustrative examples as final settings.

## 3. Running Tomcat with minimal OS privileges

Tomcat is a JVM executing application code, libraries, and potentially newly loaded WARs. If the process runs as `root` or Windows `Administrator`, a remote code execution flaw in the app inherits those privileges.

### 3.1. Dedicated service account

Principles:

- Use a dedicated user/service account without interactive login rights unless needed.
- Never grant sudo/Administrator to the service account for convenience.
- Grant read access only to needed binaries, configs, WARs, and certificates/keys.
- Grant write access only to directories genuinely required, typically `logs`, `temp`, `work`, and explicitly defined data folders.
- Never share one omnipotent account across CI runners, Tomcat, and database administration.
- Separate **deployment** rights (replacing artifacts) from **execution** rights (running the JVM).

A target directory layout might be:

~~~text
/opt/tomcat/current/               binaries, read-only for service
/srv/tomcat/inventory/conf/         configs, read-only for service
/srv/tomcat/inventory/webapps/      WARs, writable only via pipeline
/srv/tomcat/inventory/logs/         writable by service
/srv/tomcat/inventory/temp/         writable by service
/srv/tomcat/inventory/work/         writable by service
/srv/tomcat/inventory/secrets/      keys/secrets, restricted read
~~~

This is a target model. Where `unpackWARs=true` or `autoDeploy` is enabled, Tomcat may need write access to expanded app directories; confirm deployment mechanisms and live state before tightening ACLs so bulk `chmod` changes do not break WAR deployments.

### 3.2. Never run the JVM as root just to bind port 443

Low ports like 443 may require elevated privileges depending on the OS. Options include:

- Terminating at a reverse proxy/load balancer on 443 while Tomcat listens on an unprivileged port behind it.
- Using scoped capabilities and OS-supported initialization mechanisms if available.
- Using network-managed port forwarding rules.

Never grant full root privileges to a web application solely for port 443. If using a Linux capability such as `CAP_NET_BIND_SERVICE`, scope it strictly to the exact process, drop other capabilities, and verify how the runtime/JVM receives privileges.

### 3.3. Windows Services and containers

On Windows, use a dedicated service account rather than `LocalSystem` unless strictly required; configure separate ACLs for binaries, logs, keystores, and deployment folders. In containers, run non-root when possible, use read-only root filesystems, and mount writable volumes only where needed. Rootless containers or Kubernetes `securityContext` do not replace auditing Tomcat's own settings.

### 3.4. Preventing privilege escalation via file permissions

Audit periodically:

- Can any untrusted user write to WARs, `WEB-INF/lib`, or Common lib directories?
- Can any untrusted user edit `server.xml`, `catalina.properties`, Realms, or Context XMLs?
- Are certificate private keys or password files world-readable?
- Do symlinks inside app directories point to sensitive areas outside `appBase`?
- Do backups containing passwords sit inside directories Tomcat serves over HTTP?

Write access to `appBase` or Common lib is equivalent to altering code executed by the JVM. Write access to Realm/Manager configs can grant unauthorized administrative access. Treat these as **code-deployment privileges**, not routine file maintenance rights.

## 4. Auditing Connectors and network ports

Every open port is an input interface. Not every Tomcat port belongs on public networks:

| Interface | Purpose | If unneeded | If needed |
|---|---|---|---|
| HTTP Connector | Web app/health or proxy traffic | Remove config or block from untrusted nets | Bind right IP, restrict firewall, enforce TLS at appropriate hop |
| HTTPS Connector | Direct TLS termination | Remove if proxy terminates all TLS with no upstream TLS | Proper certs, TLS versions, hostname/SNI, private key ACLs |
| AJP Connector | Connections from AJP front-ends | Remove or disable | Bind private interface, enforce secret and trusted net |
| Shutdown listener | Traditional Tomcat TCP shutdown | Consider `port=-1` if using another stop mechanism | Restrict to loopback and host privileges |
| Remote JMX | Management / JVM monitoring | Keep disabled | Authentication, TLS, restricted bind address and firewall |
| JDWP debug | Remote JVM debugging | Never leave permanently enabled in prod | Maintenance window only, network isolation, restricted access |

### 4.1. Bind interfaces rather than trusting firewalls alone

Example Connector accepting traffic only from loopback:

~~~xml
<Connector
    address="127.0.0.1"
    port="8080"
    protocol="HTTP/1.1"
    connectionTimeout="20000" />
~~~

If the proxy sits on another host, loopback blocks the proxy; bind the private backend IP alongside firewall/network policies instead. Never set `port="8080"` assuming Tomcat listens internally only: leaving `address` unset can bind multiple interfaces depending on the environment.

### 4.2. Do HTTP and HTTPS both need to be enabled?

If a proxy already terminates HTTPS and forwards HTTP over a protected internal network, Tomcat may need only an internal HTTP Connector. If compliance mandates encrypted proxy–Tomcat hops, use HTTPS/mTLS between hops. Never open a default HTTPS Connector on 8443 simply because sample guides show one.

If Tomcat serves HTTPS directly, evaluate whether an HTTP Connector is genuinely required for redirects. Every open port needs a justification, firewall policy, and monitoring.

### 4.3. Inspecting listening ports

Linux:

~~~bash
ss -ltnp
~~~

Windows PowerShell:

~~~powershell
Get-NetTCPConnection -State Listen |
    Select-Object LocalAddress,LocalPort,OwningProcess
~~~

Match ports against the exact Tomcat instance PID. Elevated privileges may be needed to view owning processes. Inside containers, internal listening addresses do not reveal which ports are published externally.

## 5. AJP: remove if unused

AJP integrates with specific reverse proxies/web servers. It is not a standard browser HTTP endpoint. When systems use HTTP/HTTPS Connectors exclusively, there is no reason to keep an AJP port open.

### 5.1. Risks and principles

AJP allows front-ends to pass requests along with special metadata to Tomcat. If configured to listen broadly and reachable by untrusted networks, attackers can abuse the AJP surface, bypass proxy assumptions, or exploit disclosed vulnerabilities in older Tomcat releases. Patching Tomcat is mandatory, yet **isolating AJP from the Internet remains essential**.

When AJP is unused, remove the Connector from effective configs and confirm the port stops listening after restart. Never merely hide the port behind a security group while leaving unneeded functionality active indefinitely.

### 5.2. When AJP is strictly required

Illustrative structure for a co-located front-end:

~~~xml
<Connector
    protocol="AJP/1.3"
    address="127.0.0.1"
    port="8009"
    secretRequired="true"
    secret="REPLACE_WITH_INJECTED_SECRET" />
~~~

`REPLACE_WITH_INJECTED_SECRET` is **only a placeholder**, never a real password. Inject secrets via controlled config/secret management; never commit secrets to source. When the front-end runs on another machine, bind the private IP and enforce firewalls/network policies on both ends instead of loopback.

In Tomcat 10.1, `secretRequired` defaults to `true`. When active, the Connector must set an appropriate secret and the front-end must send the matching secret. Never flip `secretRequired` to `false` merely to fix AJP connection errors without formal risk review and approval.

Additional checks:

- The front-end genuinely speaks AJP rather than plain HTTP proxying.
- AJP listens only on the intended interface.
- Secrets are stored, rotated, and read-restricted properly.
- Firewalls admit only valid front-ends.
- No AJP route is exposed via load balancers or port publishing.
- Tomcat stays patched against security advisories for its branch.

## 6. Shutdown port and Tomcat stopping methods

Traditionally Tomcat can open a TCP shutdown listener on the `Server` element to receive shutdown commands from local scripts. Example:

~~~xml
<Server port="8005" shutdown="SHUTDOWN">
    <!-- Service and Connectors -->
</Server>
~~~

Do not treat the shutdown command as a secure management protocol for public networks. If the TCP shutdown mechanism is unused, configure:

~~~xml
<Server port="-1">
    <!-- Other Server components -->
</Server>
~~~

`port="-1"` disables the shutdown listener. However, **the shutdown workflow must adapt accordingly**: sending shutdown commands over that port will no longer work. Use your service manager/orchestrator to send appropriate signals or lifecycle API calls, ensuring Tomcat receives a graceful shutdown window.

After changing, test the lifecycle:

1. Start Tomcat and confirm the TCP shutdown port is closed.
2. Trigger stop via systemd/Windows Service/container orchestrator as designed.
3. Observe Context cleanup, thread shutdown, in-flight request draining, and connection closure.
4. Restart and verify readiness.

Never set `port="-1"` and expect `catalina.sh stop` to still function identically without verification. Nor should you expose the shutdown port over a network merely to let remote scripts stop Tomcat.

## 7. Management plane: Manager, Host Manager, JMX, and debug

A common operational mistake is letting customer-serving endpoints share the same exposure as WAR deployment, virtual Host management, JMX operations, or remote debuggers. Management interfaces carry far higher privileges and risk than business APIs.

### 7.1. Manager and Host Manager

Tomcat Manager supports deploy, undeploy, start, stop, status checks, and app admin operations. Host Manager manages virtual hosts. Some distributions bundle these webapps in `appBase`; being on disk does not prove they are public, yet routes and access rights must be verified.

Recommendations:

- If CI/CD or operators **do not use** Manager/Host Manager, remove them from deployed apps or ensure they are unreachable.
- If needed, permit access only via management networks/VPNs, over TLS, with network-layer restrictions.
- Never expose Manager/Host Manager to the Internet protected only by a strong password.
- Never reuse Tomcat management accounts as business user accounts.
- Grant only task-specific management roles, track deployers, and revoke promptly when unneeded.
- Avoid granting multiple admin roles to one account without a clear requirement.

Typical roles:

| Role | Core capability | Risk |
|---|---|---|
| `manager-gui` | Access HTML Manager UI | Web-based application management |
| `manager-script` | Access Manager text API | Automated deployment; swaps running code |
| `manager-jmx` | Access JMX proxy via Manager | Invokes administrative operations |
| `manager-status` | View status | Lower privilege yet still discloses runtime metadata |
| `admin-gui` / `admin-script` | Host Manager permissions | Modifies virtual host configuration |

An account able to deploy WARs must be treated as capable of loading executable code into the JVM—not merely "UI admin access."

### 7.2. Address restriction via Valve does not replace a firewall

Example restricting a management app to loopback:

~~~xml
<Context privileged="true">
    <Valve
        className="org.apache.catalina.valves.RemoteAddrValve"
        allow="127\.0\.0\.1|::1" />
</Context>
~~~

This example is **for Tomcat's dedicated management Context**, not a reason to put `privileged=true` on the Inventory app. Test `allow` patterns against the IP Tomcat actually sees behind any proxy. With an upstream proxy, Tomcat may see the proxy's IP instead of the client's, making rules overly permissive or accidentally blocking operators.

Never rely solely on `RemoteAddrValve`. Pair it with firewalls, management networks, and authentication/authorization. If original client IPs from forwarded headers are needed, configure `RemoteIpValve` to trust only approved proxies; client-supplied headers from the Internet are never trustworthy.

### 7.3. Accounts in tomcat-users.xml

If the instance uses `MemoryRealm`/`UserDatabaseRealm` with a local user file, inspect declared roles/users and file read permissions. Remove sample accounts and guessable passwords. Never store passwords in web root, repositories, or logs.

Prefer identity systems with auditing, rotation, and revocation at scale. Wherever accounts live, grant minimal roles and verify which endpoints actually accept each role.

### 7.4. Remote JMX

JMX exposes metrics and MBean operations, some capable of mutating runtime state. For read-only metrics, prefer local exporters/agents with tightly scoped permissions and networks over exposed remote JMX.

If remote JMX is enabled:

- Enable supported authentication and authorization mechanisms.
- Protect with TLS and verify certificates across untrusted networks.
- Bind to a management network and restrict firewalls.
- Control all associated RMI ports, not only the registry port.
- Never disable auth/SSL in production following temporary debug snippets.

`jcmd` or local JMX suffices for operators with appropriate OS access; never open remote JMX simply to inspect heaps/threads on the Tomcat host itself.

### 7.5. Java remote debugging (JDWP)

JVMs can launch with Java Debug Wire Protocol enabled for IDE attachment. Debug interfaces can inspect or alter JVM execution state, so they must never stay permanently enabled in production.

Audit JVM options for flags such as:

~~~text
-agentlib:jdwp=transport=dt_socket,server=y,...
~~~

If rare production debugging is strictly unavoidable, use an approved maintenance window, isolated network, short duration, access auditing, and remove it immediately afterward. Never assume JDWP has HTTPS-grade protection.

## 8. Context privileged, crossContext, and Resource access

Several Context attributes directly govern boundaries between applications and the container.

### 8.1. What is `privileged`?

A Context's `privileged` attribute allows the application to be treated as privileged with respect to container-provided servlets in specific cases.

~~~xml
<Context privileged="false">
</Context>
~~~

`false` is the right default for ordinary web applications. Tomcat's own management apps may require dedicated `privileged` configs; **never copy `privileged=true` into a business WAR** to "grant more rights" when debugging errors.

`privileged` on Context does not mean the JVM runs as root. It is a **container-internal** privilege that must still be audited because it unlocks capabilities not meant for normal apps.

### 8.2. `crossContext`

`crossContext` lets an application call `ServletContext.getContext` to access another Context on the same virtual host per Servlet container rules:

~~~xml
<Context crossContext="false">
</Context>
~~~

Unless Servlet API cross-context communication is required, keep `false`. Enabling `crossContext` is not a secure way to share authentication, sessions, or Java objects between apps. For inter-service communication, prefer APIs/messaging with explicit identity and authorization controls.

### 8.3. `allowLinking` on WebResourceRoot

Tomcat WebResources can be configured to follow symbolic links for application resources:

~~~xml
<Context>
    <Resources
        className="org.apache.catalina.webresources.StandardRoot"
        allowLinking="false" />
</Context>
~~~

The default for `allowLinking` is `false`. Enable only when strictly needed after checking path boundaries, file permissions, and static-resource impact. On case-insensitive filesystems, enabling symlinks increases the risk of bypassing resource or path checks.

Never symlink into secret/config directories outside the web app to "conveniently download files" via `DefaultServlet`. Public assets and confidential data belong in separate storage with separate ACLs and authorization.

### 8.4. JNDI resource configuration and secrets

A Context may define `Resource` entries for DataSources or mail services; configuration files sometimes hold passwords. Verify:

- Only authorized owners/services can read secrets.
- Real usernames/passwords are never committed to Context XMLs.
- Resources never point from staging to production systems.
- Connection pools do not use overly privileged DB accounts when limited CRUD suffices.
- When secrets are injected via environment, protect logs, env inspection, and secret stores.

Putting a DataSource in JNDI does not automatically secure database credentials; database account privileges must still follow least privilege.

## 9. WAR deployment: curbing code execution outside release pipelines

A WAR is an executable artifact containing servlets, filters, listeners, and libraries. If an untrusted actor can write a WAR into `appBase` while automatic deployment is enabled, code can be loaded into Tomcat without needing Manager credentials.

### 9.1. autoDeploy, deployOnStartup, and reloadable

Controlled deployment example:

~~~xml
<Host
    name="localhost"
    appBase="webapps"
    deployOnStartup="true"
    autoDeploy="false"
    unpackWARs="true">
</Host>
~~~

With `deployOnStartup=true`, Tomcat deploys artifacts when the Host starts. With `autoDeploy=false`, the Host stops polling continuously for runtime file changes. This suits pipelines or orchestrators driving controlled rollouts.

**Do not assume `autoDeploy=false` makes a world-writable `appBase` safe.** On the next restart, malicious artifacts will still be picked up. File permissions and controlled release pipelines are the stronger boundary.

For Context, `reloadable` defaults to `false`. When enabled, Tomcat monitors class/JAR changes and reloads the app; handy in development, usually unneeded in production:

~~~xml
<Context reloadable="false">
</Context>
~~~

Do not disable `reloadable` or `autoDeploy` without verifying how updates currently ship. Environments relying on automatic deployment will stop picking up newly copied WARs if disabled prematurely.

### 9.2. deployXML and copyXML

Host attributes such as `deployXML` and `copyXML` govern how Tomcat processes Context descriptors packaged inside WARs and copies them to the XML base during deployment.

Points to inspect:

- Does the app actually need `META-INF/context.xml` inside the WAR?
- Are external Context descriptors managed separately by operations?
- Do embedded configs request privileged attributes or JNDI Resources?
- Who can replace WARs and thereby alter Context metadata?
- If embedded descriptors are disallowed, will deployments lose required JNDI Resources or settings?

Restricting Context metadata from untrusted WARs can be worthwhile, yet never blindly set `deployXML=false` if apps rely on embedded metadata. Favor clear governance: immutable artifacts, operator-managed Context descriptors, and full testing after changes.

### 9.3. unpackWARs and exploded directories

`unpackWARs` controls whether Tomcat extracts WARs or serves directly from archives where supported. It is a deployment/performance choice, not a standalone hardening switch. With `unpackWARs=true`, the exploded folder is recreated on redeploy; never patch classes directly inside it as an official release method.

Before disabling `unpackWARs`, test JSPs, static resources, classloading, and libraries that assume filesystem layout. Even when running straight from WARs, letting untrusted users replace the WAR file remains a critical risk.

### 9.4. Permissions on webapps, conf, and Common lib

Simple matrix:

| Target | Tomcat service account | Deployment pipeline/operator | Other users |
|---|---|---|---|
| Released WARs | Read, and write only when deploy model truly requires | Write per release workflow | No write |
| `CATALINA_HOME/lib`, `CATALINA_BASE/lib` | Read | Approved changes / restarts | No write |
| `server.xml`, Realms, Context XML | Read | Controlled edits | No arbitrary read/write |
| Private keys/secrets | Read only required files | Rotation per policy | No read/write |
| `logs`, `temp`, `work` | Write as needed | Controlled monitoring reads | No write |

In containers or read-only filesystems, mount dedicated writable volumes for `logs`/`temp`/`work`. For exploded WARs, map out every writable path before tightening permissions to prevent startup failures.

## 10. Default features and sample applications

Tomcat distributions may include `docs`, `examples`, Manager, or Host Manager depending on packaging. Never assume every production install includes them, nor that everything on disk is publicly reachable.

### 10.1. Docs and examples

The `examples` app demonstrates Servlet/JSP/endpoint behavior unrelated to production business logic. `docs` can expose version or reference details. When unneeded in production, exclude them from deployed artifacts. If teams need docs, rely on offline copies or official documentation with proper access controls.

Never accidentally delete a production `ROOT` app. A Context named `ROOT` may be the primary business application. Verify artifacts, ownership, and routes before removing.

### 10.2. DefaultServlet and directory listings

Tomcat's `DefaultServlet` serves static resources and provides attributes such as `listings` and `readonly`. For typical setups:

- Keep `listings` disabled unless intentionally publishing directory indexes.
- Keep `readonly=true` so HTTP methods cannot modify static resources via `DefaultServlet`.
- Never place sensitive upload folders inside static resource trees served directly without authorization.

Conceptual Servlet configuration example:

~~~xml
<servlet>
    <servlet-name>default</servlet-name>
    <servlet-class>org.apache.catalina.servlets.DefaultServlet</servlet-class>
    <init-param>
        <param-name>listings</param-name>
        <param-value>false</param-value>
    </init-param>
    <init-param>
        <param-name>readonly</param-name>
        <param-value>true</param-value>
    </init-param>
    <load-on-startup>1</load-on-startup>
</servlet>
~~~

This is **not a requirement to add a second `DefaultServlet`** to every `web.xml`. Tomcat normally defines `DefaultServlet` in global `conf/web.xml` with sensible defaults. Inspect effective configs before editing to avoid conflicting mappings or dropping existing settings.

### 10.3. HTTP TRACE

HTTP TRACE is not a normal business application feature. On Tomcat's HTTP Connector, `allowTrace` defaults to `false`:

~~~xml
<Connector
    port="8080"
    protocol="HTTP/1.1"
    allowTrace="false" />
~~~

Never enable TRACE without an approved diagnostic requirement. Also inspect upstream proxies or API gateways, as each layer may treat TRACE differently. If requests return 405 or 403, identify which layer rejected them rather than relying on one config line alone.

### 10.4. HTTP server headers and error pages

Tomcat can emit server identity or stack traces in responses depending on configuration. Trimming unneeded details is good hygiene, though **hiding versions never replaces patching vulnerabilities**.

Host example:

~~~xml
<Host name="localhost" appBase="webapps">
    <Valve
        className="org.apache.catalina.valves.ErrorReportValve"
        showReport="false"
        showServerInfo="false" />
</Host>
~~~

This Valve governs container-generated error output; it does not strip sensitive data written directly by application controllers. Ensure application exception handlers never send stack traces, credentials, SQL, or internal paths to clients.

Connectors also offer attributes for the HTTP `Server` header and `xpoweredBy`. Never treat custom banners as a primary defense; document which headers Tomcat emits vs. what the proxy adds, and test live endpoints.

## 11. TLS, forwarded headers, and reverse proxy trust zones

When TLS terminates at a reverse proxy, Tomcat sees HTTP backend traffic even though clients connect over HTTPS. When relying on forwarded headers to infer scheme, client IP, or redirect URLs, strictly limit accepted header sources.

### 11.1. RemoteIpValve

`RemoteIpValve` lets Tomcat adopt client/scheme metadata from proxy headers under configured trust rules. Risk arises when Internet clients can forge `X-Forwarded-For` or `X-Forwarded-Proto` and Tomcat trusts them as authentic.

Principles:

- Trust headers only from proxies matching configured addresses under network control.
- Proxies must strip/overwrite untrusted forwarded headers from clients.
- Backend Connectors must not be publicly reachable to bypass proxies.
- Test redirect URLs, `Secure` session cookies, and HTTPS checks both directly and through the proxy.
- Never use unverified header IPs as a primary authorization mechanism.

### 11.2. Protecting session cookies

Session cookies act as bearer credentials. In HTTPS environments:

- Enable `Secure` so cookies travel only over HTTPS.
- Use `HttpOnly` appropriately to curb unnecessary JavaScript access.
- Choose `SameSite` to fit application/SSO needs and CSRF defenses.
- Rotate session IDs on privilege elevation or post-login per auth design.
- Enforce appropriate session timeouts and invalidation.

Cookie security attributes depend on Context, `web.xml`, frameworks, Tomcat version, and proxy scheme. Never assume `Secure` is set properly merely because browsers hit the proxy over HTTPS.

### 11.3. Security response headers

Applications or Tomcat's `HttpHeaderSecurityFilter` can emit headers like `X-Content-Type-Options`, `X-Frame-Options`, and `Strict-Transport-Security`. Still:

- Enable HSTS deliberately on HTTPS matching domain/subdomain readiness.
- Design CSP around the application's actual scripts and resources.
- Align `X-Frame-Options` and CSP `frame-ancestors` with legitimate embedding flows.
- Prevent proxy and Tomcat from emitting conflicting or duplicated header values.

Assign a single clear owner (proxy or application) for security headers to minimize drift. Never paste a "maximum-score" header bundle without testing login, legitimate iframes, and external APIs.

## 12. Resource limits and abuse-prone configurations

Even an instance exposing only required Connectors can suffer thread, connection, memory, or log-disk exhaustion from abnormal traffic. Hardening reviews Connector and app limits while avoiding arbitrary one-size-fits-all numbers.

### 12.1. Request sizes, parameter counts, and timeouts

Key setting groups to audit on Tomcat HTTP Connectors:

| Group | Representative attributes | Risk if misconfigured |
|---|---|---|
| Concurrent connections | `maxConnections`, `acceptCount` | Socket or queue backlog exhaustion; dropping valid traffic |
| Worker threads | `maxThreads` or shared Executor | Thread exhaustion or memory bloat under load |
| Header sizes | `maxHttpRequestHeaderSize` | Oversized headers inflate memory/CPU and invite abuse |
| Form parameters | `maxParameterCount`, `maxPostSize` | Huge forms or parameter floods spike parsing cost |
| Timeouts | `connectionTimeout`, `keepAliveTimeout` | Idle connections tie up resources too long |
| Error body handling | `maxSwallowSize` | Affects connection reuse when bodies are rejected |
| Uploads | `MultipartConfig`, app limits, proxy limits | Large files exceed disk/temp/memory budgets |

Each attribute has specific units, defaults, edge cases, and protocol-dependent behavior. Read documentation for your exact Tomcat version before editing. For instance, form-encoded POST caps do not cap JSON bodies universally; multipart uploads use dedicated limits.

Setting timeouts too low breaks slow networks or valid uploads. Setting `maxThreads` too high with blocking JDBC calls can overload both JVM and database. Size thresholds using load tests, error budgets, and real traffic distributions.

### 12.2. Uploads and temp directories

If the application permits uploads:

- Restrict file types, sizes, and counts per use case.
- Store files outside paths served directly by `DefaultServlet` when protection is needed.
- Never use client-supplied filenames to construct absolute paths unvalidated.
- Enforce quotas, capacity limits, and cleanup for temp directories.
- Scan files per content/malware policy.
- Protect upload directory permissions so no path leads into WARs, `WEB-INF/lib`, or `conf`.

Disabling directory listings while saving public uploads at predictable URLs is not data protection. Enforce authorization on downloads and proper storage controls.

### 12.3. Never disable all limits to resolve errors

A request rejected for too many parameters or oversized headers is not automatically a reason to set extreme or unlimited caps. First check the endpoint, client, valid sizes, and abuse risk. Align limits across reverse proxy, Tomcat, and frameworks; mismatched limits give clients unpredictable errors.

## 13. Logging, metrics, and sensitive data

Hardening is not just blocking requests; it also requires detecting anomalous access without creating new data leaks.

### 13.1. Access logs

Tomcat's `AccessLogValve` logs methods, paths, statuses, durations, and remote addresses per chosen pattern. This helps spot 401/403/404 spikes, hits to management routes, or traffic anomalies.

Structural example:

~~~xml
<Host name="localhost" appBase="webapps">
    <Valve
        className="org.apache.catalina.valves.AccessLogValve"
        directory="logs"
        prefix="localhost_access_log"
        suffix=".txt"
        pattern="%h %l %u %t &quot;%r&quot; %s %b %D" />
</Host>
~~~

This is a sample for controlled internal environments; paths and retention must match logging policies. A request path can carry private data if apps misuse query parameters. Never log `Authorization` headers, raw cookies, passwords, tokens, or bodies by default.

Behind proxies, distinguish real client IPs from nearest-hop IPs. Forwarded IP metadata must come from trusted proxies; never trust arbitrary `X-Forwarded-For` values for accountability or policy decisions.

### 13.2. Auditing privilege changes

Events to audit:

- Who modified `server.xml`, Context descriptors, Realms, or secret files?
- Who deployed/undeployed WARs and which artifact versions?
- Who logged into Manager/Host Manager or JMX?
- When did Connector, AJP, JDWP, and remote JMX configurations change?
- When were service-account users/groups/ACLs or directory permissions altered?
- When were certificates/private keys renewed or replaced?

On a standalone JVM, Tomcat does not log every one of these events. Combine OS, CI/CD, secret manager, repository, and control-plane audits for a trustworthy trail.

### 13.3. Log permissions

Logs may contain hostnames, IPs, system paths, queries, or exceptions. Restrict readers and writers, configure rotation/retention, and prevent disk exhaustion from blocking Tomcat temp/work files. When shipping logs centrally, encrypt transport and restrict log-aggregator access.

Never leave verbose debug tracing permanently enabled in production. Use approved windows and targeted instances for diagnostics, then revert loggers to baseline.

## 14. Runtime and supply chain: privileges extend beyond server.xml

A malicious or vulnerable library inside `WEB-INF/lib` still runs with Tomcat's privileges even when every Connector is spotless. Hardening therefore includes bytecode and runtime governance.

### 14.1. Patching Tomcat, JDK, and dependencies

Inventory and track:

- Supported Tomcat branches and security releases.
- The exact JDK version running Tomcat processes.
- Container libraries in `CATALINA_HOME/lib` and `CATALINA_BASE/lib`.
- JARs inside every WAR, framework, and logging provider.
- Container/base images and OS packages.

Do not rely only on folder version labels or `build.gradle`. Verify the live running binary and deployed WAR artifacts. An instance might boot from a different `CATALINA_BASE` or hold an unexpectedly old JDK.

### 14.2. Do not rely on legacy SecurityManager as the sole safeguard

The Java Security Manager is a legacy mechanism progressively restricted and removed in modern Java releases. Do not rely on enabling Security Manager as a primary shield for modern Tomcat; use unprivileged users, OS/container isolation, firewalls, ACLs, application policies, and patch management.

If older systems still use Security Manager policies, plan migration per target JDK/Tomcat versions before upgrading. Never copy policies granting `AllPermission` just to make an app run.

### 14.3. Provenance and artifact immutability

In pipelines:

1. Build artifacts from reviewed source code.
2. Record WAR/image versions, checksums, and dependency manifests.
3. Scan for secrets accidentally packaged into artifacts.
4. Scan dependencies and container images per organizational policy.
5. Approve privileged configuration changes alongside releases.
6. Deploy verified artifacts using restricted deployment accounts.
7. Keep rollback records for known-good artifacts/configs.

Never permit live patching of class/JAR files directly on production instances without traceability. After manual hot-edits, pipeline records and WAR checksums no longer reflect the bytecode running in the JVM.

## 15. Evidence-based auditing methodology

"Hardened" cannot be concluded just because checkboxes are ticked. Collect evidence across three layers:

1. **Configuration:** effective settings, file permissions, roles, ports, and policies in configuration management.
2. **Runtime:** actual listening ports, JVM execution user, and deployed Contexts on live processes.
3. **Behavior:** permitted clients succeed and disallowed clients fail as designed; health and integration tests pass.

### 15.1. Checking ports and processes

On Linux, standard read-only inspection commands:

~~~bash
# Identify listening ports.
ss -ltnp

# Inspect Java processes under current permissions.
ps -ef | grep '[j]ava'

# Check permissions on specific known files or directories.
stat /srv/tomcat/inventory/conf/server.xml
stat /srv/tomcat/inventory/webapps
~~~

With JDK tools and proper privileges, inspect the Tomcat process command line:

~~~bash
jcmd ACTUAL_PID VM.command_line
~~~

Replace `ACTUAL_PID` with the live process PID. Command lines can expose sensitive paths or environment flags; never paste raw output containing secrets into public tickets.

These read-only local checks do not replace verifying network security groups, Kubernetes Services/Ingresses, or external firewalls.

### 15.2. Intentional HTTP endpoint checks

Examples in an authorized test environment:

~~~bash
# Headers on a public business endpoint.
curl -I https://inventory.example.test/health

# Verify management route is not unintentionally public.
curl -I https://inventory.example.test/manager/html

# Only in authorized staging: probe TRACE method.
curl -i -X TRACE https://inventory.example.test/
~~~

These commands are **recommended actions** for authorized operators, not executed inside this lesson. When checking Manager, never pass passwords or tokens on the command line. Interpret responses accurately: 404 can come from proxy routing, missing Context, or intentional hiding; 403 may originate from proxy or Tomcat; 401 shows authentication is requested, not that the management UI is safe against all threats.

### 15.3. Audit evidence template

| Control | Desired state | Evidence | Owner |
|---|---|---|---|
| JVM account | Non-root, least privilege | OS process owner, ACLs | Platform |
| AJP | Disabled when unneeded | `server.xml`, runtime port list | Platform |
| Shutdown port | Not public; disabled if service-managed | Server config, socket scan, stop test | Platform |
| Manager | Not public; scoped roles/rights | Routes/firewalls, Realms, audit logs | DevOps |
| JDWP/JMX | Disabled unless needed | JVM options, open ports | SRE |
| Context `privileged` | `false` for business WARs | Effective Context XML | App owner |
| `crossContext` | `false` outside approved cases | Context config | App owner |
| App deployment | Cannot accept untrusted WARs | File permissions, pipeline, Host config | Release |
| Private keys | Readable only by right account | ACLs and secret rotation records | Security |
| Logging | Audited without leaking credentials | Log samples, retention rules | SRE |

For any control marked PASS, record verification date, instance, and version. Configs drift after upgrades or redeploys, so automate recurring audits wherever possible.

## 16. Risk prioritization and safe changes

Not every change belongs in the same batch. Weigh:

- **Exploitability:** public vs. private endpoint, authenticated vs. unauthenticated, known CVEs.
- **Blast radius:** single Context, entire Tomcat instance, or whole cluster.
- **Potential privilege gain:** read status, alter config, deploy code, or OS control.
- **Change safety:** immediate toggle vs. requiring CI/monitoring migration.
- **Misconfiguration impact:** broken health checks, stalled deploys, dropped sessions, slow rollback.

### 16.1. Reference priority matrix

| Finding | Typical priority | Rationale |
|---|---|---|
| Public Manager with weak deploy credentials | Very high | Direct path to deploy code via management UI |
| AJP or JDWP exposed to untrusted networks | Very high | High-privilege surfaces never intended for arbitrary clients |
| JVM running as root without justification | High | App flaws can escalate to OS-level impact |
| WAR/`appBase` or Common lib writable by untrusted users | Very high | Can inject new bytecode into the JVM |
| Overly broad read access to secrets/private keys | High | Risks credential exposure and service impersonation |
| `autoDeploy` on in immutable-artifact pipelines | Medium, depends on ACL | Expands app mutation surface; check write permissions |
| `crossContext` enabled with no use case | Medium | Widens inter-app interaction paths |
| `examples`/`docs` publicly reachable | Medium, depends on content | Unnecessary surface or info disclosure |
| Error pages exposing stack traces | Medium to high depending on data | Discloses implementation details and sometimes secrets |
| Headers containing Tomcat name/version | Low absent other flaws | Information disclosure; never replaces patching |

This is an illustrative classification, not a CVE severity score. For vulnerabilities with active advisories, prioritize by actual exploitability, exposure, and organizational policy.

### 16.2. Phased changes with rollback

A generally safe sequence:

1. **Prepare:** inventory, back up configs, capture artifact checksums and baselines.
2. **Shrink exposure:** tighten firewalls, proxy access, and Manager/JMX/JDWP if quick toggles aren't ready.
3. **OS/file permissions:** separate accounts and tighten ACLs; test required write paths.
4. **Connectors:** remove unused ports, fix bind addresses, enforce AJP secrets if needed.
5. **Internal privileges:** audit Context `privileged`/`crossContext`/`allowLinking` and Resources.
6. **Deployment:** shift `autoDeploy`/`reloadable`/`deployXML` to intentional managed workflows.
7. **Disclosures and limits:** harden error reports, directory listings, headers, and resource caps.
8. **Verify:** run integration tests, endpoint security checks, metrics, and stop/start tests.
9. **Canary/rolling rollout:** apply per instance and shift traffic per plan.

Each batch needs an owner, test cases, PASS/FAIL criteria, and a rollback path. If a security control breaks application availability, diagnose from evidence rather than stripping all protections just to get `health=200`.

### 16.3. Distinguishing reloadable configs from restart-required configs

Edits to `server.xml`, Context XML, Realms, certificates, and `web.xml` do not reload uniformly. Adding/removing Connectors and altering Server/Service elements generally requires restarting the instance. Context edits may trigger redeploy or reload depending on Host/`autoDeploy`. Certificate updates may use TLS reload on supporting versions, yet that **does not** re-read `server.xml`.

Before rollout, determine:

- Stop scope: single Context or entire instance.
- Impact on active sessions and in-flight requests.
- Whether nodes can perform rolling restarts one by one.
- Where and when configuration is loaded.
- Whether service stop/start privileges and mechanisms work when shutdown port is disabled.

Marking "file edited" is insufficient. Prove the live process/Context picked up the new config and security tests reflect the updated state.

## 17. Case study: auditing an Inventory Tomcat server

Suppose a Tomcat node runs an Inventory application in this architecture:

~~~text
Internet
   |
HTTPS Load Balancer
   |
Private network
   |
Tomcat Inventory :8080
   |
Inventory WAR -> JNDI DataSource -> Database
~~~

During inventory, operations uncovers (**hypothetical** findings):

- Tomcat service runs under the same user as the deployment pipeline.
- HTTP Connector on 8080 is open publicly even though only the LB should connect.
- AJP 8009 remains open despite no front-end speaking AJP.
- Manager app is installed and reachable via public routes.
- Inventory Context sets `privileged=true` copied from an old template.
- `autoDeploy=true` and `appBase` has overly broad write permissions.
- JDWP remains enabled from an earlier debugging session.

### 17.1. Analyzing each finding

| Finding | Planned remediation | Verification |
|---|---|---|
| Shared broad-privilege account | Create unprivileged service account, separate deploy pipeline | JVM owner and file ACLs; app still writes `logs`/`temp`/`work` |
| Public port 8080 | Restrict firewall and bind matching private interface | LB connects; direct Internet access blocked |
| Unused AJP | Remove AJP Connector | Socket 8009 gone; app healthy |
| Public Manager | Remove if unneeded or restrict to management net | Public route denied; authorized ops access via VPN if kept |
| `privileged=true` on Inventory | Set `false` after checking dependencies | Listeners/Servlets/JNDI work normally |
| `autoDeploy` and broad `appBase` writes | Separate write permissions; consider `autoDeploy=false` | CI deploys per workflow; out-of-band files rejected |
| JDWP left enabled | Remove JVM debug flags | Debug port closed; use metrics instead |

### 17.2. Post-hardening verification

For each change, confirm:

- Health/ready APIs and business endpoints work normally.
- Login, sessions, authorization, and database connections stay intact.
- LB-to-backend routing works and redirects preserve right URLs.
- Management interfaces are reachable only from approved zones.
- AJP/JDWP/shutdown ports are closed per policy.
- CI/CD still deploys and rolls back within granted permissions.
- Tomcat stops and restarts cleanly.
- No `Permission denied` errors appear in logs, `work`/`temp`, or certificate loading.

Success is not merely fewer open ports: the system must keep operating with **lower privileges, fewer mutation paths, and clearer observability**.

## 18. Practical hardening checklist

### 18.1. Accounts and operating system

- [ ] Tomcat runs under a dedicated service account, never root/Administrator without approved justification.
- [ ] Service account has no interactive shell/sudo or writes outside functional scope.
- [ ] `CATALINA_HOME`, Common lib, WARs, and configs cannot be written by untrusted users.
- [ ] `logs`, `temp`, `work`, and data areas have minimal yet sufficient write permissions.
- [ ] TLS private keys, Realm passwords, and JNDI secrets are protected.
- [ ] Account/secret owners and rotation procedures are documented.

### 18.2. Network and management

- [ ] Only genuinely required Connectors are enabled.
- [ ] Every Connector binds the right interface, firewall, and proxy route.
- [ ] AJP is disabled if unused; if used, enforces secrets and connects only from trusted front-ends.
- [ ] Shutdown listener is disabled or restricted by design; new stop mechanism tested.
- [ ] Manager/Host Manager do not exist on public routes unless required.
- [ ] Manager roles are separated and assigned minimally.
- [ ] Remote JMX is non-public, authenticated, and TLS-protected if genuinely required.
- [ ] JDWP/debug interfaces are never permanently enabled in production.
- [ ] Forwarded headers are trusted only from configured proxies; backends are non-public.

### 18.3. Context and deployment

- [ ] Business WARs never set `privileged=true` without explicit, verified justification.
- [ ] `crossContext` defaults to `false` outside evaluated cases.
- [ ] `allowLinking` is never enabled casually; no symlinks expose secrets.
- [ ] File uploads never write into `appBase`, `WEB-INF/lib`, or executable deploy paths.
- [ ] `autoDeploy`, `deployOnStartup`, `deployXML`, `copyXML`, and `reloadable` align with the release pipeline.
- [ ] WAR deployment privileges are separated from JVM runtime privileges and audited.
- [ ] Artifacts are verified with checksums/versions, pipelines, and rollback plans.
- [ ] No unneeded `docs`/`examples` or sample applications remain in production.

### 18.4. HTTP, TLS, and sensitive data

- [ ] TRACE is disabled unless an approved diagnostic need exists.
- [ ] Directory listings are off; `DefaultServlet` disallows resource writes unless explicitly designed.
- [ ] Error pages never expose stack traces, secrets, SQL, or internal paths.
- [ ] TLS protocols/ciphers, certificates, and trust chains match real clients.
- [ ] Session cookies are protected consistently with HTTPS, reverse proxies, and threat models.
- [ ] Security headers have clear owners and are tested without conflicts/duplication across tiers.
- [ ] Request size, parameter count, timeout, thread, and connection limits are grounded in measurements.
- [ ] Access logs support auditing without recording credentials/tokens and have defined retention.

### 18.5. Post-deployment maintenance

- [ ] Tomcat, JDK, OS, and dependencies are tracked for security updates.
- [ ] Vulnerability scanning and container/WAR component inventories are active.
- [ ] Open ports and file permissions are checked periodically for drift.
- [ ] Any exception for privileged features has an owner, rationale, and review date.
- [ ] Changes are tested in staging/canary before rollout.
- [ ] Tests prove both valid functions still work and out-of-scope access is denied.
- [ ] Stop/start, secret management, and rollback runbooks are practiced.

## 19. Misconceptions to avoid

**"Turning off every Connector except HTTPS is always safest."** If Tomcat sits behind a proxy or needs a dedicated health endpoint, the right listening topology differs. The goal is opening only genuinely needed ports on the right interfaces and trust boundaries.

**"Manager with a strong password can sit on the public Internet."** Manager wields administrative and deployment power; add network isolation, role separation, and auditing. One leaked credential can still cause severe impact.

**"Just disabling `autoDeploy` prevents malicious WARs."** `appBase` write permissions and pipeline privileges still govern who can swap artifacts. Startup deployments or Manager can still load unwanted WARs.

**"`privileged=false` protects the entire OS."** That is a Context attribute and never replaces unprivileged service accounts, container isolation, or ACLs.

**"Hiding the `Server` header means Tomcat is patched."** Reducing information disclosure does not fix CVEs; patch software and remove risky endpoints.

**"Editing `server.xml` means runtime already changed."** Many Connector/Server changes take effect only after restart; Contexts have their own deploy/reload lifecycles. Verify live behavior.

**"Without Security Manager, hardening is impossible."** The legacy Security Manager was never the sole mechanism nor the recommended defense for modern JVMs. Hardening relies on multiple independent, verifiable layers.

**"Set every request limit as low as possible."** Overly tight caps break valid traffic, while overly loose caps invite DoS. Base limits on workloads, proxy caps, and load testing.

## 20. Official references

- [Apache Tomcat 10.1 - Security Considerations](https://tomcat.apache.org/tomcat-10.1-doc/security-howto.html): guidance on reducing Tomcat operational risks, default apps, management, and configs.
- [Apache Tomcat 10.1 - HTTP Connector](https://tomcat.apache.org/tomcat-10.1-doc/config/http.html): `address`, `allowTrace`, timeouts, request, connection, and thread limits.
- [Apache Tomcat 10.1 - AJP Connector](https://tomcat.apache.org/tomcat-10.1-doc/config/ajp.html): AJP config, `secretRequired`, `secret`, and listen addresses.
- [Apache Tomcat 10.1 - Server Component](https://tomcat.apache.org/tomcat-10.1-doc/config/server.html): shutdown port and Server lifecycle.
- [Apache Tomcat 10.1 - Host Component](https://tomcat.apache.org/tomcat-10.1-doc/config/host.html): `appBase`, `autoDeploy`, `deployOnStartup`, and deployment controls.
- [Apache Tomcat 10.1 - Context Component](https://tomcat.apache.org/tomcat-10.1-doc/config/context.html): `privileged`, `crossContext`, `reloadable`, JNDI, and Context settings.
- [Apache Tomcat 10.1 - Web Resources](https://tomcat.apache.org/tomcat-10.1-doc/config/resources.html): `StandardRoot`, `allowLinking`, and application resource boundaries.
- [Apache Tomcat 10.1 - Default Servlet](https://tomcat.apache.org/tomcat-10.1-doc/default-servlet.html): directory listings, `readonly`, and static resources.
- [Apache Tomcat 10.1 - Manager Application](https://tomcat.apache.org/tomcat-10.1-doc/manager-howto.html): management roles and Manager capabilities.
- [Apache Tomcat 10.1 - Host Manager Application](https://tomcat.apache.org/tomcat-10.1-doc/host-manager-howto.html): permissions and virtual Host management.
- [Apache Tomcat 10.1 - Realm Configuration](https://tomcat.apache.org/tomcat-10.1-doc/realm-howto.html): Realms and user/role mapping.
- [Apache Tomcat 10.1 - Valve Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/valve.html): `RemoteAddrValve`, `RemoteIpValve`, `ErrorReportValve`, and access logs.
- [Apache Tomcat 10.1 - Logging](https://tomcat.apache.org/tomcat-10.1-doc/logging.html): JULI, log configuration, and observability.
- [Apache Tomcat 10.1 - SSL/TLS Configuration](https://tomcat.apache.org/tomcat-10.1-doc/ssl-howto.html): certificates, TLS versions, and HTTPS deployment.

Examples here illustrate Tomcat 10.1 architecture. Defaults, configuration attributes, and APIs can vary across Tomcat/JDK releases or OS/container packaging. Base every decision on documentation for your exact version, effective runtime parameters, and measurements/tests on your live topology.

**Conclusion:** Hardening Tomcat is an **evidence-based reduction of privileges and features**. Start with JVM accounts and ACLs, then Connectors/management ports, privileged Context attributes, WAR deployment workflows, information disclosure, and resource limits. Every retained feature needs an owner and justification; every disabled feature must be verified both for security and operations. Inventory, exposure reduction, testing, rollout, and drift monitoring keep the attack surface small without sacrificing application availability.
