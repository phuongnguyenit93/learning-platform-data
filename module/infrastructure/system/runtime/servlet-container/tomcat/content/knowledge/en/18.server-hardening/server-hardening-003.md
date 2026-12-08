# Reducing Default Applications and the Management Surface

An Apache Tomcat server may already have TLS configured properly, Java updated, and web applications running stably, yet still expose unnecessary access paths: example pages, bundled documentation, Tomcat Manager, Host Manager, the AJP port, the shutdown port, or remote JMX. These components do not necessarily contain vulnerabilities, but **every active application, endpoint, account, and network port increases the surface that must be protected**.

The goal of *server hardening* is not to delete as many files as possible. The goal is to identify the exact components serving the business, remove or isolate unnecessary ones, apply least privilege to the remainder, and **verify from both outside and inside** that the management surface is not exposed. This lesson focuses on Tomcat's default applications and administrative interfaces; steps like patching versions, securing TLS, and application code security remain complementary layers of defense.

## 1. Understanding Tomcat's "attack surface" correctly

The *attack surface* is the set of entry points through which an actor can interact with the system. For Tomcat, it can be grouped into four categories:

| Category | Examples | Risk if unneeded yet enabled |
|---|---|---|
| Web applications | `/examples`, `/docs`, welcome app at `/`, test apps | Runtime information disclosure; increases features requiring updates and monitoring |
| Management applications | `/manager`, `/host-manager` | Deployment/virtual host management can be abused if accounts are compromised or ACLs misconfigured |
| Management/infrastructure ports and protocols | AJP, shutdown listener, remote JMX | Creates extra entry points outside controlled HTTP/HTTPS |
| Accounts, permissions, and metadata | Admin users/roles, Realms, Context descriptors, config files | Over-privileged access, secret leaks, or unauthorized app changes |

For effective hardening, answer:

1. Which applications and ports are **actually** active?
2. Who can reach them from outside and from the internal network?
3. Which capabilities are needed for production operations?
4. If a capability is removed, what is the replacement workflow?
5. What evidence confirms the removal or restriction has taken effect?

Deleting a directory inside `webapps` while leaving a Context descriptor pointing to an application elsewhere is not sufficient verification.

## 2. Applications commonly bundled with Tomcat distributions

Depending on version and packaging, a Tomcat distribution may include several sample applications. Do not assume every system has all of the following applications.

| Common context path | Application | Production assessment |
|---|---|---|
| `/` | Default ROOT page or an actual business application | Identify owner clearly; remove welcome page if not serving business needs |
| `/docs` | Tomcat documentation | Usually unnecessary to expose publicly on application servers |
| `/examples` | Servlet/JSP/WebSocket examples and demos | Should generally be excluded from production artifacts |
| `/manager` | Tomcat Manager | Keep only when a verified management need exists, with strong controls |
| `/host-manager` | Tomcat Host Manager | Keep only if remote Host management is genuinely required |
| Custom-added apps such as `/test` or `/debug` | Test endpoints, internal tools | Audit like business apps; do not trust implicitly because they are non-stock Tomcat |

**ROOT is not always a default application.** In many systems, `ROOT.war` is the actual product served at `/`. Do not delete a production ROOT application just because its name matches Tomcat's welcome app.

There is no universal "default Manager password" enabled on every fresh Tomcat installation. A system may have no administrative accounts configured at all. Even so, audit every account/Realm source the actual instance uses.

## 3. Distinguishing "file exists" from "Context is deployed"

Operational terms to distinguish:

- `appBase`: where a Catalina Host looks for WARs and application directories, which may not be the default `webapps`.
- `docBase`: the actual WAR or content directory used by a Context.
- `Context descriptor`: an XML file that can define an application, typically under `CATALINA_BASE/conf/<Engine>/<Host>/`.
- `deployOnStartup`: policy for deploying applications when the Host starts.
- `autoDeploy`: policy for detecting changes while the server is running.
- `unpackWARs`: policy for unpacking WARs or serving from archives.

For example, a Context may be declared via `orders.xml` outside `appBase` and reference another WAR via `docBase`. In that case, merely listing files in `webapps` will not reflect all deployed applications.

Some deployments also use multiple Hosts, each with a different `appBase`, or use container images with stripped-down distributions. **Gather real state from the exact instance** rather than inferring solely from directory names.

## 4. Inventory before making changes

Before removing an application, build a minimal inventory table:

| Attribute | Question to answer |
|---|---|
| Instance | Which `CATALINA_HOME` and `CATALINA_BASE` are running? |
| Host | Which Engine/Host serves the domain; are there Aliases? |
| Context | Which context paths are actually deployed? |
| Artifact | WAR, exploded directory, or `docBase` outside `appBase`? |
| Owner | Which team is responsible for the application? |
| Need | Do any requests, batch jobs, or operational workflows depend on it? |
| Public exposure | How do DNS, reverse proxy, firewall, and LB route to it? |
| Administrative rights | Who is allowed to deploy, undeploy, or change configuration? |
| Alternative | If Manager is removed, how will CI/CD deploy? |

You can inspect an instance's configuration on Linux using read-only commands:

~~~bash
# Run in an authorized administrative environment.
printf 'CATALINA_HOME=%s\n' "$CATALINA_HOME"
printf 'CATALINA_BASE=%s\n' "$CATALINA_BASE"

# Example when appBase is actually "$CATALINA_BASE/webapps".
ls -la "$CATALINA_BASE/webapps"
~~~

The paths above are examples, **not** an exhaustive inventory method. Compare against Hosts in `server.xml`, Context descriptors outside `appBase`, deployment logs, and runtime state. If Tomcat runs under systemd/Windows Service, environment variables in an operator's terminal may differ from the service's environment.

## 5. Deciding to remove, isolate, or keep

A reasonable production baseline is usually:

- Remove demo and documentation apps on servers receiving public traffic unless specifically needed.
- Remove the stock ROOT welcome page if the domain only serves other business Contexts and has no dependency on ROOT.
- Do not install Manager/Host Manager on production nodes if deployments and Hosts are managed by external pipelines/configs.
- If Manager must be kept, allow access only over a dedicated operational channel with strong authentication.
- Do not open AJP, remote JMX, or the shutdown listener when unused.
- Restrict unnecessary error detail and version disclosure.

Decision matrix:

| Component | Not needed | Genuinely needed |
|---|---|---|
| `examples`, `docs` | Exclude from production image/artifact | Better moved to a separate documentation/lab environment |
| ROOT welcome page | Remove default page or replace with approved app | Keep business ROOT; test routing and health checks |
| Manager | Do not deploy | Separate management channel, restrict network, roles, and audit |
| Host Manager | Do not deploy | Open only to admins approved for virtual host management |
| AJP | Remove Connector | Bind private interface, firewall, and valid secret |
| Remote JMX | Do not enable | Isolated management channel, authentication/TLS, and firewall |
| Shutdown listener | Consider disabling | Keep only per operational need, bind locally, and control |

Not every system should apply the exact same configuration; avoid breaking release, health check, rollback, or incident-handling capabilities by deleting the wrong component.

## 6. Removing default applications during build/release

**Prefer building a minimized Tomcat distribution/image before deployment** instead of manually editing individual production servers while applications are serving traffic.

Safe workflow:

1. Inventory the Contexts genuinely serving business traffic.
2. Confirm that `docs`, `examples`, Manager, or Host Manager have no dependent users/automation.
3. Prepare a new installation or container image containing only approved WARs/Contexts in `appBase`.
4. Check both WARs **and** exploded directories of the same name; avoid leaving two copies in unintended states.
5. Check whether Context descriptors or `docBase` outside `appBase` might continue deploying an app slated for removal.
6. Deploy to staging and verify business endpoints, health checks, and deploy/rollback.
7. Roll out instance by instance and monitor errors; keep a rollback path to a verified build.
8. Make the minimized state an **immutable baseline** in automation so future upgrades do not reinstall default apps.

Example inspecting application directories before building a minimized installation:

~~~bash
# Example listing only; does not delete data.
ls -ld "$CATALINA_BASE/webapps/docs" \
       "$CATALINA_BASE/webapps/examples" \
       "$CATALINA_BASE/webapps/manager" \
       "$CATALINA_BASE/webapps/host-manager"
~~~

If a path does not exist, `ls` may return an error; that is not an issue by itself. When removal is needed, perform it during the **build stage or planned maintenance** on verified paths, never with wildcard deletion across the `webapps` tree.

### Why not hot-delete while autoDeploy is enabled?

Tomcat can detect changing WARs/directories and start undeploy/redeploy. Deleting files piecemeal can leave half-old, half-new state, disrupting active sessions or in-flight requests. In production, prefer replacing via a new artifact/image through a controlled rollout or an official undeploy workflow validated by the organization.

If an application must be moved out of `appBase`, any backup must reside **outside `appBase`** so Tomcat does not treat it as a new application. Do not rename a WAR file to another `.war` name inside `appBase` as a "backup"—Tomcat may deploy it as a new Context.

## 7. What capabilities do Manager and Host Manager provide?

**Tomcat Manager** allows authorized users to inspect application status and, depending on roles, deploy, stop, reload, or undeploy Web Applications. Common paths:

- `/manager/html`: browser-based management UI.
- `/manager/text`: text/API interface for automation.
- `/manager/jmxproxy`: Manager's JMX proxy feature if deployed and authorized.
- `/manager/status`: status information via the corresponding function.

**Host Manager** manages virtual host configurations via its supported functions:

- `/host-manager/html`: Host management UI.
- `/host-manager/text`: text/API function if configured and authorized.

Exposing deploy/undeploy or Host management capabilities carries consequences far beyond ordinary requests: someone with high privileges can replace applications running inside the container. Therefore, do not place these endpoints within the same access scope and account set as business users.

An administrative URL returning inaccessible at the public proxy **does not necessarily** mean the application has been removed. Check backend paths and other ports/Hosts as well.

## 8. Manager and Host Manager roles

Tomcat uses a role-based authorization model for administrative functions. Common names:

| Role | Primary purpose | Notes |
|---|---|---|
| `manager-gui` | Browser Manager UI | Not needed for CI/CD text deployment |
| `manager-script` | Text interface for automation | Highly sensitive privilege; do not grant broadly |
| `manager-jmx` | Manager JMX proxy | Can reach runtime/admin operations |
| `manager-status` | Manager status view | Grant only to those who need read access |
| `admin-gui` | Host Manager UI | Only for approved Host administrators |
| `admin-script` | Host Manager text interface | For controlled automation |

User configurations can come from `tomcat-users.xml` or another **Realm**, such as a database/LDAP depending on deployment. Checking `tomcat-users.xml` alone is therefore insufficient to prove no administrative accounts exist.

**Do not grant both `manager-gui` and `manager-script` to the same account.** The browser interface has different CSRF protections than the text API; separating accounts and roles reduces risk if a browser session account is abused.

Operational rules:

- Never use generic accounts like `admin/admin` or test passwords.
- Do not assign all Manager/Host Manager roles to every admin out of convenience.
- Separate GUI operator accounts, pipeline accounts, and read-only status accounts.
- Use strong secrets stored in a secret manager and rotate per policy.
- Lock or revoke accounts no longer needed.
- Audit administrative activities, role changes, and deployments.

## 9. Network restrictions for management applications

Even when Manager/Host Manager must be kept, the safer approach is **not allowing direct access from the Internet**. Combine defensive layers:

1. Expose only via VPN, bastion, or a dedicated management network.
2. Administrative reverse proxy/gateway with authentication and, where suitable, mTLS.
3. IP allowlist/denylist at the firewall or proxy.
4. Minimal roles and credentials inside Tomcat.
5. Access restrictions at Context/Valve if suited to the topology.
6. Access logs, alerts, and incident response procedures for unauthorized access.

Example `RemoteAddrValve` illustrating loopback-only access on a Context:

~~~xml
<Context>
    <Valve
        className="org.apache.catalina.valves.RemoteAddrValve"
        allow="127\.0\.0\.1|::1" />
</Context>
~~~

This snippet is only meaningful when Tomcat **actually sees the client IP** as loopback. If Tomcat sits behind a reverse proxy, the remote address seen by the Valve may be the proxy's IP. Do not apply a sample loopback rule or regex to production topology without testing.

If the proxy supplies `X-Forwarded-For`, configure `RemoteIpValve` or handling logic to trust only designated internal proxies. **Do not let external Internet clients choose their own source IP by sending arbitrary headers.**

An IP allowlist does not replace credentials; credentials do not replace a firewall; TLS does not replace application permissions. These layers serve different purposes.

## 10. Why 401, 403, and 404 must be interpreted differently

When testing administrative endpoints:

| HTTP status | Common interpretation | What cannot yet be concluded |
|---|---|---|
| 200 | Content returned; verify whether it is actually Manager | Does not prove the endpoint is secure |
| 302/303 | May redirect to login or another page | Does not prove the management app does not exist |
| 401 | Authentication required | Does not prove the endpoint cannot be abused via credentials |
| 403 | Forbidden by ACL/role/policy | App may still be deployed and reachable elsewhere |
| 404 | Route not found along the tested path | Does not prove the app was removed across all Hosts/Connectors/backends |
| 502/503 | Proxy/backend did not serve request | Does not prove the configuration is hardened |

**The goal when removing Manager is verifying the Context is not deployed on the target instance/Host**, not merely making the public proxy return 404. Conversely, if Manager is intentionally kept, 403 for unauthorized clients is a good result, though authentication, auditing, and testing from the management network are still required.

## 11. HTTP/HTTPS Connectors: reducing exposed ports

Tomcat can have multiple Connectors. Sample installations often suggest HTTP port `8080`, HTTPS `8443`, or AJP `8009`, though those values are not guaranteed across every installation.

Principles:

- Open only Connectors actually used.
- If HTTPS terminates at a reverse proxy, the backend Connector can bind loopback or a private IP only.
- Do not bind `0.0.0.0` arbitrarily when only an internal proxy needs access.
- Use firewalls or security groups to restrict connection sources.
- If Tomcat serves HTTPS directly, verify TLS policy, certificates, and chains via a dedicated process.
- Avoid leaving a public "fallback" HTTP Connector open without clear redirect/protection rules.

Example where Tomcat accepts HTTP only from a reverse proxy on the same machine:

~~~xml
<Connector
    address="127.0.0.1"
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    connectionTimeout="20000" />
~~~

This example is unsuitable when the reverse proxy runs on another host. In that topology, bind to the required private IP and use network ACLs/firewalls. Backend HTTP on an internal network still needs assessment against eavesdropping or request tampering; if required by the environment, deploy TLS/mTLS on the proxy → Tomcat hop as well.

## 12. AJP: enable only with a clear justification

AJP is a protocol used in some reverse proxy ↔ Tomcat topologies. If the system already uses HTTP/HTTPS upstream and has no need for AJP, **do not configure an AJP Connector**.

If AJP must be used:

- Bind to a private/loopback interface, never expose to the Internet.
- Allow only authorized proxies at the firewall.
- Use a securely managed secret and enforce secret authentication requirements per version.
- Inspect allowed request attributes and corresponding protocol policies.
- Patch Tomcat and test configurations; do not copy old AJP examples lacking network controls.

Example AJP restricted to a proxy on the same host (verify attributes against your running version):

~~~xml
<Connector
    protocol="AJP/1.3"
    address="127.0.0.1"
    port="8009"
    secretRequired="true"
    secret="REPLACE_WITH_STRONG_SHARED_SECRET" />
~~~

This example is illustrative only. `REPLACE_WITH_STRONG_SHARED_SECRET` **is not an actual operational password**; proxy and Tomcat must share a secret provisioned from a secure source.

Systems that do not use AJP are safer when **the Connector does not exist** rather than leaving the port open and relying on an untested ACL.

## 13. Shutdown listener and internal control ports

Some Tomcat configurations include a `Server` shutdown listener, historically often using a local port such as 8005. This is **not an HTTP endpoint** and cannot be protected solely by a web application Filter/Realm.

Example disabling the shutdown listener when the process management model permits:

~~~xml
<Server port="-1">
    <!-- Service and other components -->
</Server>
~~~

Setting `port="-1"` disables Tomcat's shutdown port via its supported mechanism. However, some workflows using `catalina.sh stop` may depend on the shutdown listener. Before changing:

1. Confirm the system uses systemd, Windows Service, or orchestration to control the process.
2. Verify that stop/graceful shutdown still works under the new method.
3. If keeping the shutdown listener, ensure the port binds locally only and is restricted to authorized users/processes.
4. Test normal startup and shutdown in staging.

Never allow the shutdown listener to accept connections over external networks for administrative convenience. **Disabling the port while breaking clean service shutdown** is also not successful hardening.

## 14. Remote JMX and high-privilege monitoring APIs

JMX helps observe the JVM, ThreadPool, Session Manager, and Tomcat resources. However, remote JMX can also expose runtime control privileges far exceeding read-only metrics.

Notes:

- A Tomcat instance does not need remote JMX/RMI exposed externally by default.
- Remote JMX over RMI can involve more than one port and an advertised hostname; do not check only a single port.
- Never disable authentication/TLS just so an exporter can connect conveniently.
- Restrict JMX to a dedicated management channel or use properly secured exporter/agent models.
- If using Manager's JMX proxy, it remains a sensitive surface dependent on the Manager app being deployed.
- Protect access to MBeans with operations that alter configuration or runtime state.

If only telemetry is needed, prefer metrics exporters with restricted permissions and network access rather than exposing the full JMX management interface to the Internet.

## 15. Reducing information leakage from errors and banners

Default error pages can disclose versions, stack traces, or deployment details if misconfigured. Distinguish **reducing displayed information** from **patching root vulnerabilities**: hiding a banner does not make an old Tomcat version safer.

Example `ErrorReportValve` at Host scope:

~~~xml
<Host name="shop.example.com" appBase="webapps">
    <Valve
        className="org.apache.catalina.valves.ErrorReportValve"
        showReport="false"
        showServerInfo="false" />
</Host>
~~~

These attributes restrict default error report contents in scenarios handled by this Valve. Applications must still implement safe error handling of their own; Tomcat cannot replace a controller that directly returns stack traces in HTML/APIs.

Also check:

- The HTTP `Server` header and proxy override/hiding mechanisms.
- `X-Powered-By` headers if enabled.
- 400/404/500 error pages free of filesystem paths, configs, tokens, or SQL.
- Debug endpoints and exception logs appearing only on internal channels.
- Not logging sensitive request headers/cookies into access logs.

Banner reduction settings are supplementary controls, **not core security measures** replacing version updates, ACLs, and permission management.

## 16. DefaultServlet options to keep safe

Tomcat includes `DefaultServlet` to serve static resources. In most applications, note several behaviors:

- **Directory listing:** do not enable directory listings unless required by the application.
- **Read-only:** `DefaultServlet` should not accept write/create/delete resource operations from HTTP clients.
- **Static assets:** legitimate CSS/JS/images of the application must still be served.
- **WEB-INF and META-INF:** container-protected paths must not be directly exposed.

Example init-params inside an existing `DefaultServlet` declaration:

~~~xml
<init-param>
    <param-name>listings</param-name>
    <param-value>false</param-value>
</init-param>
<init-param>
    <param-name>readonly</param-name>
    <param-value>true</param-value>
</init-param>
~~~

This is a **configuration snippet inside an existing Servlet declaration**, not top-level XML to paste directly. Check exact defaults on the running Tomcat version, and do not modify servlet mappings in ways that break static resources or JSPs.

If a business API uses HTTP PUT/DELETE, that **does not mean** `DefaultServlet` needs write permissions enabled. Implement those methods in business Servlets/controllers with dedicated authentication, authorization, and validation.

## 17. ROOT Context and default virtual host

`ROOT` has an empty context path, usually serving URL `/`. Three situations exist:

1. ROOT is only Tomcat's welcome page: usually unneeded on production domains.
2. ROOT is a valid business application: must be kept and protected like any other Context.
3. No ROOT Context exists: requests to `/` may return 404 depending on mappings and configuration.

Additionally, Engine has `defaultHost`. If the HTTP hostname does not match a Catalina Host/Alias, Tomcat may select the default Host. Configure fallback intentionally and avoid exposing an administrative application or sensitive tenant when accessed via an arbitrary hostname.

Also inspect:

- SNI certificate selection during the TLS handshake.
- HTTP `Host` or `:authority` selecting the Catalina Host.
- Engine `Alias`/`defaultHost`.
- Context path and mapping of ROOT.
- Reverse proxy behavior when clients send unknown `Host` headers.

HSTS, SNI, and valid certificates do not automatically restrict arbitrary `Host` headers. Those are separate processing layers.

## 18. OS permissions and artifact immutability

An exposed management application is especially dangerous when the Tomcat process has overly broad write access to configs, WARs, and system directories.

Principles:

- Tomcat runs under a dedicated service account, not root/Administrator unless strictly required.
- The Tomcat account has read-only access to artifacts and configs that do not need runtime edits.
- Grant write access only to `logs`, `temp`, `work`, and locations genuinely required by the app.
- Deployment pipelines have separate accounts and audits; never share credentials with browser management accounts.
- Never store private keys and database passwords inside WARs or locations readable by all local users.
- Update files via controlled images/config management/CI-CD, avoiding live manual edits.
- Separate `CATALINA_HOME` (installation) from `CATALINA_BASE` (instance config/runtime).

Example permission layout:

~~~text
/srv/tomcat/
├── installation/       (CATALINA_HOME, read-only for user tomcat)
└── instance1/
    ├── conf/           (read-only for tomcat if no write needed)
    ├── webapps/        (artifacts from approved pipeline)
    ├── logs/           (writable by tomcat)
    ├── temp/           (writable by tomcat)
    └── work/           (writable by tomcat)
~~~

Do not apply `chmod -R 777` to fix deployment errors. The Tomcat account usually still needs write access to `work`/`temp` for JSPs and runtime operations; do not make all of `CATALINA_BASE` read-only without assessing impact.

## 19. Updating Tomcat and dependency control

Reducing the management surface does not replace patching. A system with `examples` removed yet still running a Tomcat/JDK version with disclosed vulnerabilities remains at risk.

Maintain a process to:

1. Track security advisories and support lifecycles for the active Tomcat/JDK branches.
2. Verify the actual deployed version on every instance, not just the image tag string.
3. Prepare patched artifacts/images and test in staging.
4. Check Servlet namespace, WAR, Connector, TLS, and library compatibility.
5. Roll out with monitoring and rollback readiness.
6. Verify post-rollout that no default apps or admin roles were reinstalled.

When updating distributions, if stock files get copied back into `appBase`, the hardening baseline must **automatically reapply**. Use pipeline/image checks to prevent unintended reappearance of `manager`, `host-manager`, `docs`, or `examples`.

## 20. Testing endpoints from outside and inside

Do not just check files on disk. Test routes against exact hostnames, ports, and network sources.

Example requests from an authorized testing machine:

~~~bash
# Replace hostname with the actual staging domain.
curl -sS -o /dev/null -w 'root=%{http_code}\n' \
  https://shop.example.com/

curl -sS -o /dev/null -w 'examples=%{http_code}\n' \
  https://shop.example.com/examples/

curl -sS -o /dev/null -w 'docs=%{http_code}\n' \
  https://shop.example.com/docs/

curl -sS -o /dev/null -w 'manager=%{http_code}\n' \
  https://shop.example.com/manager/html

curl -sS -o /dev/null -w 'host-manager=%{http_code}\n' \
  https://shop.example.com/host-manager/html
~~~

Do not use `--insecure` to mask TLS certificate errors during production checks. If using an internal CA, provide `--cacert` accordingly.

Next, test **the backend directly** per authorized workflow. If the proxy returns 404 while the backend still serves `/manager` over HTTP 8080 from another network, risk remains.

You can use `curl --resolve` to direct an HTTPS request to a specific node while preserving a valid hostname/SNI:

~~~bash
# 192.0.2.10 is a documentation example IP; replace with staging IP.
curl --resolve shop.example.com:443:192.0.2.10 \
  -sS -o /dev/null -w '%{http_code}\n' \
  https://shop.example.com/manager/html
~~~

In multi-instance deployments, check every node and every relevant Catalina Host. An HTTP 404 is only one signal; to conclude an app is gone, cross-check runtime deployed Context lists and artifact configs.

## 21. Checking open ports

On Linux, inspect listening sockets:

~~~bash
ss -ltnp
~~~

On Windows PowerShell:

~~~powershell
Get-NetTCPConnection -State Listen |
    Select-Object LocalAddress, LocalPort, OwningProcess
~~~

Do not look solely at port numbers: correlate PIDs, bound interfaces, firewalls/security groups, and actual functionality.

| Example port | May correspond to | Decision required |
|---|---|---|
| 8080 | HTTP Connector | Public only if intended; usually private/backend only |
| 8443 | HTTPS Connector | Verify TLS and access sources |
| 8009 | AJP | If unused, do not enable |
| 8005 | Shutdown listener | Consider `port=-1` or local bind per need |
| JMX/RMI ports | Remote JVM management | Only on management network with secure auth |
| Other ports | Monitoring agents, debug, application-specific | Inventory and restrict each endpoint |

These ports are illustrative. Actual ports may differ or not exist. Some ports may belong to other processes; do not attribute every socket on the machine to Tomcat.

## 22. Logging and detecting access to the management surface

Even after hardening, maintain visibility into abnormal access attempts against endpoints. Data sources:

- Reverse proxy/load balancer access logs.
- Tomcat access logs and application logs.
- Context deploy, reload, and undeploy logs.
- Audits of pipeline, secret manager, and administrative account actions.
- Firewall/IDS events for connections to AJP, JMX, or unexpected ports.
- Periodic artifact and configuration drift inventories.

Signals worth alerting on:

- Repeated calls to `/manager/html`, `/manager/text`, or `/host-manager` from unauthorized networks.
- Requests to `/examples` or `/docs` on production instances after baseline.
- New admin users/roles created outside change approval processes.
- Appearance of a new Context absent from the deployment manifest.
- Connector/JMX ports starting to listen on public interfaces.
- Host Manager or Manager re-enabled after an upgrade.

Do not log `Authorization` headers, passwords, session cookies, or raw tokens. Use a separate request ID or audit event ID for correlation. Alerts may have many false positives from bot scans; the objective is distinguishing external probing from genuine administrative state changes.

## 23. Rollback procedure when removing default applications

A hardening change needs a clear rollback path in case it impacts operations:

1. Freeze the current Tomcat version and configuration manifest.
2. Check who uses Manager/Host Manager for deploy, stop/reload, log access, or status checks.
3. Prepare replacement deployment pipelines before removal.
4. Build the minimized artifact/image and test in staging.
5. Verify all routes and business functions, especially health checks and the ROOT path.
6. Perform a rolling deployment per instance while keeping sufficient serving capacity.
7. Watch 4xx/5xx rates, login/sessions, deployment logs, and operational tooling.
8. If rollback is required, revert to **an approved configuration**, without reopening all management apps out of policy.
9. Record the root cause and update the baseline/pipeline.

**Do not restore management apps simply because a team lost manual click-ops access** without reviewing roles, network isolation, and auditing. If valid deployment processes still depend on Manager, provide an alternative or keep Manager on a properly protected management network.

## 24. Common misconceptions

| Misconception | Reality |
|---|---|
| "Returning 404 means Manager is deleted" | Proxy may block it; backend or another Host may still have it deployed |
| "Deleting `manager.war` is enough" | Manager often has an exploded directory/Context descriptor; packaging also varies |
| "Tomcat always has default admin/admin" | There is no universal default account to assume; audit the actual Realm |
| "Status-only role carries no risk" | Status can disclose metadata; still requires restriction and audit |
| "VPN alone secures all Manager rights" | Credentials, roles, endpoints, and internal activity still need controls |
| "AJP is HTTP so a Filter protects it" | AJP has its own protocol and surface; restrict Connector/network |
| "Disabling shutdown port makes Tomcat unstoppable" | Service managers provide stop mechanisms; choose and test compatibility |
| "Hiding the version patches security bugs" | Must apply patches and reduce actual privileges/surface |
| "Deleting examples after deploy is enough" | `autoDeploy`, upgrades, or new images can recreate them |
| "Scanning from the Internet is enough" | Backend, internal hosts, and management networks must also be verified |

## 25. Staging hardening lab exercise

Suppose a Tomcat 10.1 server runs two applications `/shop` and `/api` behind a reverse proxy. The initial setup still has `docs`, `examples`, `manager`, and the welcome ROOT page.

**Objective:** aside from `/shop` and `/api`, no unneeded stock applications exist; backend HTTP is reachable only from the proxy; AJP/remote JMX are disabled; deploy and rollback still work via CI/CD.

Step-by-step practice:

1. Identify `CATALINA_HOME`, `CATALINA_BASE`, and the Tomcat service user.
2. Inventory running Hosts/Contexts/Connectors and source artifacts.
3. Confirm the WAR deployment pipeline does not need Manager; prepare an alternative rollback.
4. Build a test image/installation containing only `shop` and `api` in `appBase`; omit `docs`/`examples`/Manager/Host Manager/stock ROOT if unused.
5. Keep the backend Connector bound to the right interface with firewall rules allowing only the proxy.
6. If AJP and remote JMX are unused, confirm no corresponding listeners exist.
7. Set `ErrorReportValve` policy and verify error pages do not leak stack traces.
8. Start staging and inspect deployment logs and the Context list.
9. From an untrusted network, test `/manager`, `/host-manager`, `/docs`, `/examples` and verify access is blocked/non-existent per design.
10. From the operational network, verify approved components and deploy/rollback capability.
11. Test valid GET/POST on `/shop` and `/api`, static assets, login, sessions, and readiness.
12. Save evidence: Context manifest, open ports, HTTP results, image/config commit, test date.

If Manager is retained for operational tasks, change the objective from "complete removal" to "accessible only over a dedicated management channel with minimal roles and audit." Lab results must align with the approved architecture.

## 26. Production checklist for reducing the management surface

- [ ] Inventoried exact `CATALINA_BASE`, Engine, Host, `appBase`, `docBase`, and deployed Contexts.
- [ ] `examples` and `docs` are absent on production nodes unless approved.
- [ ] Confirmed whether ROOT is a business app or stock welcome page; did not accidentally delete a business ROOT.
- [ ] Manager and Host Manager removed from production environments not needing them.
- [ ] If Manager/Host Manager are kept, network, auth, roles, and auditing are restricted per function.
- [ ] No test accounts, weak passwords, or shared administrative credentials exist.
- [ ] GUI accounts and automation text API accounts have separated permissions.
- [ ] Connectors bind only necessary IPs/ports; backend is not unintentionally public.
- [ ] AJP is disabled if unused; if used, protected with secret and appropriate ACLs.
- [ ] Remote JMX is not public; authentication/TLS and firewalls tested if present.
- [ ] Shutdown listener handled consistently with service management and stop/start tested.
- [ ] `ErrorReportValve`/error handling does not leak stack traces, versions, paths, or tokens.
- [ ] `DefaultServlet` does not enable directory listing or writable mode unnecessarily.
- [ ] Tomcat service account is non-root with restricted write permissions.
- [ ] Hardening baseline automatically reapplies during upgrades/image rebuilds.
- [ ] Tested both public proxy and backend, across every Host/instance, not just one URL.
- [ ] Monitoring exists for reappearance of management Contexts, new ports, and role changes.
- [ ] CI/CD, health checks, deploy/rollback still function after hardening.
- [ ] Staging evidence and recovery plans for approved configurations are documented.

**Conclusion:** Reducing Apache Tomcat's attack surface combines **removing unnecessary applications**, **isolating administrative capabilities that must remain**, **restricting protocols/ports and OS permissions**, and **verifying the real state on every instance**. `/manager` blocked at the proxy does not mean it has been undeployed, and deleting `examples` does not replace patching Tomcat/JDK. A strong baseline is re-deployable via automation, auditable, rollback-ready, and preserves legitimate business functionality.
