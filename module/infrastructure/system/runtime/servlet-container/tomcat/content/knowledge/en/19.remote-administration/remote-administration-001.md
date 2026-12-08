# Manager and Application Management Operations

In Apache Tomcat, the **Manager web application** is an administrative tool for managing web applications deployed on a Host. Operators can use the browser interface to inspect status or use the HTTP API to deploy WARs, list applications, start, stop, reload, undeploy, and view certain diagnostic information. Manager is very useful for release workflows, but if access permissions are exposed, it can also become an entry point for deploying arbitrary code into the container.

To use it safely, you must simultaneously understand **Manager's permission scope**, **the consequences of each operation**, and **how to protect administrative endpoints**. For example, the `stop` command only stops a running Context; `undeploy` can also delete the WAR and application directories in `appBase`. The `reload` command restarts the web application, but it does not equate to restarting the entire Tomcat JVM or guaranteeing that a WAR deployed directly from an archive will be re-read.

This lesson applies to operating Apache Tomcat as a servlet container in Java web applications, especially when deploying, monitoring, troubleshooting, and automating releases for production environments.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish the Manager web application from the `Manager` that manages `HttpSession` and from Host Manager.
- Properly access the `/manager/html`, `/manager/text`, `/manager/status`, and `/manager/jmxproxy` interfaces.
- Explain the four roles `manager-gui`, `manager-script`, `manager-jmx`, `manager-status`, and the CSRF issue.
- Restrict access to Manager using HTTPS, a VPN/private network, `RemoteCIDRValve`, and least-privilege accounts.
- Safely perform list, deploy, reload, start, stop, and undeploy operations; know when a Tomcat restart is required.
- Understand the `path`, `version`, `update`, and `war` parameters as well as the parallel deployment mechanism.
- Monitor session counts and TLS, thread, and JVM diagnostic features; recognize risky operations.
- Design a WAR deployment pipeline with verification, health checks, rollback, and auditing.
- Diagnose 401/403/404 errors, `FAIL` responses, Context conflicts, WAR/classloader issues, and administrative connection errors.

## 1. Where Does the Manager Web Application Reside?

A standard Tomcat installation includes the Manager application under the `/manager` Context path, provided the distribution does not remove this application. Manager runs **inside Tomcat itself**, using the Host/Context management privileges granted by the container to perform operations. It is not a business REST API of a WAR you developed.

```text
Administrator / CI runner
          |
          | HTTPS via private network, VPN, or bastion
          v
Reverse proxy / Firewall / Access control
          |
          v
Tomcat HTTP(S) Connector
          |
          v
Host: app.internal.example.test
          |
          +-- Context /manager
          |      |
          |      +-- HTML, text, status, JMX proxy
          |      +-- Manager servlet -> manage Contexts
          |
          +-- Context /catalog      (application WAR)
          +-- Context /reports      (application WAR)
          +-- Context /admin-api    (application WAR)
```

Manager is bound to **the Host that contains it**. If Tomcat runs multiple virtual Hosts, a Manager on Host A does not automatically manage applications on Host B. Installing Manager for additional Hosts must be configured separately and only performed when needed.

### 1.1. Three Easily Confused Concepts

| Name | Function | Example |
|---|---|---|
| **Manager web application** | Manages deployment and status of web applications | `/manager/html`, `/manager/text/list` |
| **Catalina Session Manager** | Manages `HttpSession` for each Context | `StandardManager`, `PersistentManager`, `DeltaManager` |
| **Host Manager web application** | Manages Tomcat virtual Hosts | `/host-manager/html`, role `admin-gui` |

Do not use the `manager-script` role as a substitute for Host Manager roles. Manager is also not an OS administration tool, not a server shell window, and does not directly replace restarting the JVM when changing Server/Service/Connector-level configurations.

## 2. Four Interfaces of the Manager Application

Tomcat divides Manager by interface and usage needs:

| Default Path | Purpose | Intended User |
|---|---|---|
| `/manager/html` | HTML interface for viewing and operating applications | Operators with GUI permissions |
| `/manager/text/*` | HTTP text API with simple responses for scripts | CI/CD or automation granted deploy permissions |
| `/manager/status`, `/manager/status/all` | JVM, memory, Connector, and thread information | Monitoring or read-only operators |
| `/manager/jmxproxy/*` | Proxy to JMX/MBeans capable of reading **and modifying** internal state | Highly trusted administrators in isolated environments |

Example URLs when running locally on port 8443:

```text
https://localhost:8443/manager/html
https://localhost:8443/manager/text/list
https://localhost:8443/manager/status
https://localhost:8443/manager/jmxproxy/
```

Paths may differ if the Manager application is deployed under a different Context; do not assume Manager is always available in an embedded Tomcat or a hardened distribution. Some production environments deliberately **do not deploy** Manager and only deploy WARs through separate pipelines or infrastructure tooling.

### 2.1. Manager Is Not Like a Standard CRUD API

Tomcat's text API has commands that use HTTP **GET** yet modify state, such as `/start`, `/stop`, `/reload`, and `/undeploy`. This is a characteristic of Tomcat's administrative interface, **not REST design advice**. Do not allow crawlers, browsers, proxy caches, or untrusted pages to freely call those URLs.

Because text and JMX proxy **do not have the same level of CSRF protection as the HTML interface**, only allow automation accounts to call these endpoints from controlled management environments.

## 3. Manager Access Permissions

A default installation usually **does not grant any `manager-xxx` role to any account** in `$CATALINA_BASE/conf/tomcat-users.xml`. Even if the Manager URL exists, users must still be authenticated and hold the appropriate role.

| Role | Allowed Permissions | Recommendation |
|---|---|---|
| `manager-gui` | HTML interface and status pages | Use for direct human operators |
| `manager-status` | Status information pages only | Use for read/monitoring needs, if truly necessary |
| `manager-script` | Text API and status pages | Dedicated to CI runners/service accounts |
| `manager-jmx` | JMX proxy and status | Very powerful privilege; restrict to the minimum |

**Do not combine `manager-gui` with `manager-script` or `manager-jmx` on the same account.** Tomcat documentation recommends separating these roles because the HTML interface has CSRF protections whereas text/JMX cannot be protected in an equivalent way. If a user logs into text/JMX using a browser, the browser's session/credentials can create risks when visiting other pages.

### 3.1. Example of Separate Accounts for a Lab

Example in `$CATALINA_BASE/conf/tomcat-users.xml` when the Realm uses UserDatabase/MemoryUserDatabase:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<tomcat-users>
    <role rolename="manager-gui" />
    <role rolename="manager-script" />
    <role rolename="manager-status" />

    <user username="lab-operator"
          password="REPLACE_WITH_VALID_HASH"
          roles="manager-gui" />

    <user username="lab-deployer"
          password="REPLACE_WITH_VALID_HASH"
          roles="manager-script" />

    <user username="lab-observer"
          password="REPLACE_WITH_VALID_HASH"
          roles="manager-status" />
</tomcat-users>
```

The `REPLACE_WITH_VALID_HASH` strings **are not usable credentials**. Hashes must be generated and verified according to the `CredentialHandler` actually used by the Realm. Do not change the Realm's algorithm/hash without a migration plan. In production, use named accounts or dedicated service accounts, a secret manager, and policy-driven rotation/revocation mechanisms.

If Tomcat uses `DataSourceRealm` or `JNDIRealm`, users/roles reside in a DB/LDAP rather than necessarily in `tomcat-users.xml`. You must still assign the right `manager-xxx` roles and verify which Realm the `/manager` Context actually uses.

### 3.2. 401 vs. 403

- **401 Unauthorized**: credentials not provided or invalid; Manager typically uses an HTTP BASIC challenge.
- **403 Forbidden**: identity is authenticated but lacks the proper role, or access is blocked by a Valve/security condition.
- **404 Not Found**: Manager application may not exist, wrong Host/Context path, or the target application is stopped.

Do not try to "fix" a 403 by granting all roles to one user. Check logs and each layer of IP, Realm, role, and Connector/proxy controls before changing permissions.

## 4. Lock Down Network Access Before Opening Manager

An administrative API that allows deploying WARs can lead to code execution inside the Tomcat JVM. Therefore, **do not expose `/manager` directly to the public Internet**. A practical setup should use a private interface, VPN, bastion, or authenticated management reverse proxy, combined with a firewall/allowlist and TLS.

```text
Internet
   |
   +--> Public load balancer --> /catalog (public application)
   |
   X   /manager  (no public route)

Admin VPN / CI subnet
   |
   +--> Management proxy --> TLS --> /manager
                         (IP allowlist + authentication)
```

Do not use hard-to-guess URL paths as a substitute for access control. A reverse proxy/WAF can add a layer of defense, but Tomcat roles and IP allowlists still need to be maintained.

### 4.1. Restricting Addresses with RemoteCIDRValve

For the Manager Context, Tomcat documentation illustrates:

```xml
<Context privileged="true">
    <Valve className="org.apache.catalina.valves.RemoteCIDRValve"
           allow="127.0.0.0/8,::1/128" />
</Context>
```

Insert this `Valve` into **the Manager Context descriptor actually in use** (which may be in the application's `META-INF/context.xml` or `$CATALINA_BASE/conf/Catalina/localhost/manager.xml` depending on packaging). Do not replace an existing descriptor wholesale if it also contains CSRF protection, cookie/session settings, or other required attributes.

The example allows only loopback. In remote management infrastructure, maintain a private network or trusted proxy rather than changing the allowlist to `0.0.0.0/0`. When a proxy sits in front of Tomcat, you must know whether the IP seen by `RemoteCIDRValve` is the proxy IP or the client IP; if using `RemoteIpValve`/`X-Forwarded-For`, only trust headers generated by an authenticated proxy. Evaluate the actual configuration before widening the allowlist.

### 4.2. HTTPS and HTTP BASIC

The Manager text API uses BASIC authentication. BASIC transmits credentials in a decodable form in the header; relying solely on Base64 does not protect passwords. Use **HTTPS with certificate verification** from the client to the management endpoint, and encryption/trusted networks on every hop carrying credential headers.

Do not use `curl -k`, disable certificate verification, or pass usernames/passwords in URLs in production. Do not log `Authorization` headers, administrative cookies, secrets, or full JMX responses containing sensitive information.

### 4.3. Should Manager Be Removed from Production?

If operations teams **do not need to manage via Manager**, not deploying the Manager web application on that instance reduces the attack surface. If the pipeline must use Manager, install it only on appropriate administrative Hosts/instances and restrict permissions. Base the decision on operational requirements, not on the fact that Tomcat ships with the Manager application bundled.

## 5. HTML Interface: Manual Administration

Open an authorized internal address, for example:

```text
https://admin.internal.example.test/manager/html
```

After authenticating with a `manager-gui` account, the interface typically displays applications in the Host along with running status, session counts, and administrative actions:

- View `Context path`, running/stopped state, and session count.
- Select `Start`, `Stop`, `Reload` for the appropriate application.
- Deploy a WAR from the admin machine or from a prepared source according to the modes Manager supports.
- Undeploy an application; this may delete artifacts in `appBase`.
- View server/status information and certain diagnostic functions.

Before clicking any state-changing operation, verify the **Host**, **Context path**, **application version**, and environment (lab/staging/production). One accidental click on `Undeploy` is very different from `Stop`: it can delete the WAR and deployment directory.

The HTML interface has dedicated CSRF protection, but it should not be considered safe access if accounts are shared, workstations are compromised, or the transport channel is unprotected.

## 6. Text API: Interface for Scripts and CI/CD

The Text API uses URLs under `/manager/text`. Standard operations return plain-text bodies starting with `OK -` on success or `FAIL -` on error:

```text
OK - Listed applications for virtual host localhost
/catalog:running:12:catalog
/reports:stopped:0:reports
/:running:4:ROOT
```

Or:

```text
FAIL - Application already exists at path /catalog
```

**Automation must check both the HTTP status and the response body content**, rather than just checking that `curl`'s exit code is 0. Many Manager business-level errors are reported via a `FAIL -` line in the body. Avoid parsing output by assuming every version shares the exact same detail format; rely on the success/failure prefix and test against the target Tomcat version.

### 6.1. Common Parameters

| Parameter | Meaning | Notes |
|---|---|---|
| `path` | Context path with a leading `/` | The ROOT application uses `path=/` |
| `version` | Version for parallel deployment | Combining `path` and `version` uniquely identifies a versioned Context |
| `war` | WAR or deployment directory on Tomcat's filesystem, depending on the deploy variant | A `file:` path is a **path on the server**, not on the client |
| `config` | Context XML descriptor URL used for certain deploy modes | Powerful privilege; the XML source must be controlled |
| `update=true` | Replaces an existing application via undeploy/deploy | Can cause downtime/session loss; not an automatic rollback |
| `tag` | Label for an artifact deployed via tag-supporting features | Used to redeploy from a WAR saved by Manager, depending on storage location |

Do not pass arbitrary Context paths from untrusted user input into a deploy pipeline. Validate against an allowlist of path/Host/version; avoid letting automation accidentally operate on `/`, `/manager`, or another application.

### 6.2. How to Authenticate from the Command Line

In a lab with a valid TLS port:

```bash
# curl prompts for a password if only the username is passed in a terminal.
curl --basic --user lab-deployer \
  "https://localhost:8443/manager/text/list"
```

In non-interactive CI/CD, retrieve secrets from a vault/secret manager via a supported runner mechanism, or use a temporary `.netrc` file with appropriate permissions created by the pipeline. **Do not** put passwords into shell history, URLs, source code, build logs, or variables printed by `set -x`.

Examples with state-changing operations in this lesson are **for learning or running only in approved environments**; they were not executed while authoring this lesson.

## 7. Read-Only Information Commands Before Deployment

The first prerequisite of a release is knowing the current state of the deployment target.

### 7.1. Listing Contexts

```bash
curl --basic --user lab-deployer \
  "https://localhost:8443/manager/text/list"
```

Example response:

```text
OK - Listed applications for virtual host localhost
/catalog:running:12:catalog
/reports:stopped:0:reports
/manager:running:1:manager
/:running:0:ROOT
```

Each line contains the Context path, `running`/`stopped` state, active session count, and application display name; exact formatting/version details may vary with parallel deployment.

### 7.2. Server Info and Status

```bash
# Text API: Tomcat, JVM, and operating system versions.
curl --basic --user lab-deployer \
  "https://localhost:8443/manager/text/serverinfo"

# Status endpoint: server, connector, memory, and thread information.
# An account with only manager-status can use this feature.
curl --basic --user lab-observer \
  "https://localhost:8443/manager/status?JSON=true"
```

`/manager/status` is also available in HTML, XML, or JSON depending on parameters/version. The endpoint exposes operational data that may be sensitive; provide it only to authorized monitoring networks/tools. Do not open status publicly just because it does not directly deploy a WAR.

### 7.3. Listing Global JNDI Resources

```text
/manager/text/resources
/manager/text/resources?type=javax.sql.DataSource
```

This command lists global-level JNDI resources matching the requested type. It is useful when checking DataSources/Realms, but **does not** replace checking datasources visible to an application via `ResourceLink`. Nor should internal resource lists be exposed to every monitoring account.

## 8. Deploying a WAR from an Admin Machine via HTTP PUT

This is the most important feature of the Manager text API. The client sends the WAR bytes via **HTTP PUT**, and Manager installs the artifact into the Host's `appBase` and starts the Context.

Example with a built and verified WAR:

```bash
# LAB/STAGING ONLY. Do not run if context /catalog already exists
# without a plan for handling the existing state.
curl --basic --user lab-deployer \
  --upload-file ./catalog.war \
  "https://localhost:8443/manager/text/deploy?path=/catalog"
```

`curl --upload-file` uses HTTP PUT by default. If the deploy succeeds, the body usually looks like:

```text
OK - Deployed application at context path /catalog
```

If `/catalog` already exists, deploying without `update=true` typically returns `FAIL`. Do not immediately auto-undeploy the old application just to bypass the error. Before replacing a running release, you must decide how to preserve sessions, prepare rollback, monitor requests, and account for acceptable downtime.

### 8.1. Distinguishing Local Path vs. Remote Upload

| Method | Request | Where Is the WAR Located? |
|---|---|---|
| Remote upload | HTTP `PUT /manager/text/deploy?path=/catalog` with WAR bytes | On **the machine running curl**, then uploaded to Tomcat |
| Server-local deploy | HTTP `GET /manager/text/deploy?war=file:/.../catalog.war` | On **the filesystem of the machine running Tomcat** |
| Context XML deploy | HTTP GET with `config=file:/.../context.xml` | Descriptor resides on the Tomcat machine |
| Deploy from `appBase` | HTTP GET with relative `war` or supported WAR name | Artifact is already in the Host's appBase |

The GET variants above can **modify configuration/deployments**, not act as read-only queries. In particular, allowing deployment from a file URL outside `appBase` can expand filesystem access for the Tomcat account. The Host `deployXML` attribute and deployment source configuration require security review.

### 8.2. Pre-PUT Checklist

1. The WAR has a verified checksum/build source; never use artifacts of unknown origin.
2. The WAR matches the Tomcat/JDK target: Tomcat 9 uses `javax.servlet`, Tomcat 10+ uses `jakarta.servlet`.
3. The Context path is correct and no unexpected running deployment exists.
4. Dependencies in `WEB-INF/lib`/`WEB-INF/classes` and `WEB-INF/web.xml` are properly packaged.
5. Secrets, JNDI, database schemas, and environment configurations are ready.
6. The previous artifact, release tag, change record, and rollback procedure are in place.
7. The CI runner has `manager-script` permission, without `manager-jmx` or `manager-gui`.

## 9. Replacing an Application with `update=true`

`update=true` allows a new deploy to replace an existing Context:

```bash
# MAY CAUSE DOWNTIME AND SESSION LOSS.
# Run only when approved in the correct environment.
curl --basic --user lab-deployer \
  --upload-file ./catalog-v2.war \
  "https://localhost:8443/manager/text/deploy?path=/catalog&update=true"
```

According to the Manager How-To, when `update=true` is selected, the old application may be **undeployed before** installing the new version. Therefore:

- Do not treat this as a non-disruptive rolling update.
- In-memory sessions of the old version may be lost; persistent/distributed sessions must be tested for serialization and compatibility.
- The old artifact may be deleted from `appBase`; backups must reside outside paths manipulated by Manager.
- If the new deploy fails, you may have to actively redeploy the previous version.
- Do not store uploaded files or long-lived user data inside a directory that will be undeployed.

For systems requiring continuity, prefer canary/blue-green releases, a load balancer with multiple instances, or consider Tomcat's parallel deployment within the limits it actually supports.

## 10. Parallel Deployment: Multiple Versions on the Same Context Path

Tomcat supports **parallel deployment**: multiple versions of the same Context path deployed side by side. The WAR naming convention uses two hash marks `##`:

```text
catalog##20261128-01.war
catalog##20261128-02.war
```

Text API example:

```bash
# Deploy a specific version of /catalog
curl --basic --user lab-deployer \
  --upload-file ./catalog-v2.war \
  "https://localhost:8443/manager/text/deploy?path=/catalog&version=20261128-02"
```

With `path=/catalog` and `version=20261128-02`, the resulting Context name is `catalog##20261128-02` under Tomcat's naming rules. Under standard deployment behavior, new requests can be routed to the newer version, while requests still carrying a session ID from the older version can continue on the older version until that session ends.

**This is not an automatic zero-downtime guarantee**:

- The server must have enough memory/CPU to run multiple classloaders and session managers concurrently.
- Both versions may interact with the same DB; schema migrations must be forward/backward compatible.
- Not all pending requests/connections are guaranteed to transition seamlessly.
- You must observe session counts per version and only remove the old version after a drain/expiration decision.
- A rollback convention is needed: shift new traffic/sessions, re-test, then clean up unneeded versions.

When using parallel deployment, many Manager operations require both `path` **and** `version` to select the exact version; passing only the path can be ambiguous or affect the wrong version. Always confirm `/manager/text/list` output before stopping or undeploying.

## 11. Comparing `reload`, `start`, `stop`, and `undeploy`

This is the most critical section for avoiding accidental artifact deletion.

| Operation | Text API Path | Consequence | Risk Level |
|---|---|---|---|
| `list` | `/list` | Reads Context states | Low, though it can expose metadata |
| `reload` | `/reload?path=/catalog` | Stops and reinitializes the webapp/Context to pick up eligible class/config changes | Medium–high; causes disruption |
| `stop` | `/stop?path=/catalog` | Stops the Context, **keeping deployed artifacts** | High; users receive 404 while app is stopped |
| `start` | `/start?path=/catalog` | Starts a stopped Context again | Medium; startup may fail |
| `undeploy` | `/undeploy?path=/catalog` | Removes the Context **and may delete the WAR, directory, and Context XML** in appBase/xmlBase | **Very high; destroys artifacts** |
| `deploy update` | `/deploy?path=/catalog&update=true` | Removes the old version then installs the new one per Manager rules | Very high without rollback |

### 11.1. What Is `reload`?

```bash
# LAB: request Context /catalog reload.
curl --basic --user lab-deployer \
  "https://localhost:8443/manager/text/reload?path=/catalog"
```

`reload` is mainly useful when the application is deployed as an **unpacked directory** and you replace files in `WEB-INF/classes` or `WEB-INF/lib`. Tomcat stops and starts the webapp lifecycle, creates a new appropriate classloader, and re-runs lifecycle callbacks. Threads/pools created by the app must be properly cleaned up in `contextDestroyed` and equivalent hooks.

**Warning:** The Manager How-To states that reloading to pick up class/`web.xml` changes **is not supported when the webapp is deployed directly from an unpacked-disabled WAR**. In that case you must redeploy the WAR or use an appropriate `update`. Reload also does not re-read `server.xml` or refresh classes loaded by Tomcat's Common loader.

### 11.2. Does `stop`/`start` Lose Sessions?

`stop` prevents the application from receiving requests; the Manager How-To notes that clients may receive **404** while the Context is stopped. When started again, whether sessions are restored depends on `StandardManager`/`PersistentManager`, persistence configuration, serializability, and the actual lifecycle. Do not assume `stop`/`start` preserves sessions by default.

Example:

```bash
# Run only during an approved maintenance window.
curl --basic --user lab-deployer \
  "https://localhost:8443/manager/text/stop?path=/catalog"

# After verifying conditions to serve traffic again.
curl --basic --user lab-deployer \
  "https://localhost:8443/manager/text/start?path=/catalog"
```

### 11.3. `undeploy` Is More Dangerous Than `stop`

```bash
# DESTRUCTIVE: illustrative only, DO NOT run blindly on a real machine.
curl --basic --user lab-deployer \
  "https://localhost:8443/manager/text/undeploy?path=/catalog"
```

Per Tomcat documentation, `undeploy` can delete artifacts located in the Host's `appBase`, including the WAR, the unpacked directory, and the corresponding XML descriptor in `xmlBase`. If the webapp directory contains data written directly by the application, that data can be lost. **Do not** use `undeploy` merely to block access temporarily; use `stop` if the goal is simply to take the application offline.

For Contexts with a `docBase` outside `appBase`, deletion rules differ; you must still verify the specific deployment model before proceeding. Keep backups outside areas Manager can delete.

## 12. Managing Sessions via Manager

Manager can display session counts and timeout statistics for an application:

```bash
curl --basic --user lab-deployer \
  "https://localhost:8443/manager/text/sessions?path=/catalog"
```

The output typically reports the default session inactive interval and session distribution across idle intervals. This helps decide when to clean up an old version in parallel deployment or assess the impact of `stop`/`reload`.

### 12.1. Expiring Sessions by Idle Time

```text
/manager/text/expire?path=/catalog&idle=30
```

The `idle=30` parameter means expiring sessions inactive for longer than 30 minutes per Manager semantics. **`idle=0` can expire all sessions** of the Context, logging users out or causing state loss. This is a state-changing operation requiring approval.

According to the Manager How-To, `/sessions` and `/expire` share the statistics/expiration function; the key difference is **the presence of the `idle` parameter**. Do not add `idle=0` just to view statistics. Expiring sessions does not replace logout/token revocation in external identity systems.

### 12.2. Do Not Equate Sessions with Online Users

One user can have multiple sessions across multiple devices, a session may be unauthenticated, and clusters may replicate sessions. Active session count is an operational signal, not an exact count of online users.

## 13. Additional Diagnostics from the Text API

Manager provides several useful diagnostic endpoints:

| Endpoint | Purpose | Warning |
|---|---|---|
| `/manager/text/serverinfo` | Tomcat/OS/JVM versions | Sensitive system metadata |
| `/manager/text/resources` | Global JNDI resources | Do not expose configuration details to regular users |
| `/manager/text/threaddump` | Captures a thread dump | Large output containing internal class names/stacks |
| `/manager/text/vminfo` | VM information | Can expose environment/properties |
| `/manager/text/sslConnectorCiphers` | Configured TLS ciphers | Verify against version and cipher policy |
| `/manager/text/sslConnectorCerts` | Configured certificate chains | Useful when preparing certificate rotation |
| `/manager/text/sslConnectorTrustedCerts` | Certificates used for trust | Check mTLS/trust chains |
| `/manager/text/sslReload` | Reloads TLS certificate/key files | **Changes state**; does not re-parse `server.xml` |
| `/manager/text/findleaks` | Looks for webapp classloader leak signs | **Triggers full GC**; can impact latency |

Do not let CI call `findleaks` on a default schedule in production; a full GC can stall service depending on heap/JVM. Results are only indicators and must be verified with a profiler/heap analysis and GC roots. `sslReload` only reloads eligible TLS configuration files after certificates have been updated; it does not make Tomcat re-read all attributes in `server.xml`.

### 13.1. Saving Configuration Is Also a Sensitive Operation

`/manager/text/save` can request writing out server or Context configuration if the StoreConfig MBean/`StoreConfigLifecycleListener` is configured. It **can modify configuration files** and create backups as supported by Tomcat. Do not treat this as a harmless "save progress" button. In Git/IaC-managed configurations, prefer editing the official source, reviewing, and redeploying rather than mutating configuration out-of-band.

## 14. JMX Proxy: Very Powerful Access

`/manager/jmxproxy` provides an HTTP interface to MBeans/JMX. It can read state, invoke operations, and modify internal attributes if the MBean permits. Tomcat documentation describes this privilege as equivalent to very high administrative access.

Do not grant `manager-jmx` to regular deployment accounts. If monitoring via JMX is needed, consider a **read-only or scoped metric exporter**, protected by network and secrets, rather than broadly opening JMX proxy. An MBean can alter configuration, trigger GC, or perform internal operations beyond the scope of a single Context.

In particular, Manager JMX proxy is a **webapp HTTP endpoint**, not the JVM's remote JMX/RMI port. Opening JMX/RMI separately is a distinct security topic requiring its own TLS/auth/firewall controls.

## 15. Secure CI/CD Workflow Using the Manager Text API

A good pipeline does not stop at receiving `OK` from deploy. It must verify the artifact, Context state, and application behavior before declaring a release successful.

```text
Source -> Build -> Tests -> Security/SBOM -> WAR checksum
                                        |
                                        v
                              Approval/Change record
                                        |
                                        v
                           CI runner (private network)
                                        |
                             Manager text deploy
                                        |
                                        v
                                Verify /list + logs
                                        |
                                        v
                             Health checks + smoke tests
                              |                 |
                             PASS              FAIL
                              |                 |
                             v                  v
                          Promote          Rollback plan
```

### 15.1. Checking Body and Exit Code

Illustrative Bash script using a netrc file protected by the CI runner. Credential files must be generated from a secret manager, never committed:

```bash
#!/usr/bin/env bash
set -euo pipefail

manager_url="https://admin.internal.example.test/manager/text"
war="./catalog.war"
netrc="/secure/ci/manager.netrc" # Example file readable only by the runner.

# Deploy only when Context /catalog does not yet exist; do not use update here.
response="$(
  curl --silent --show-error --fail-with-body \
    --netrc-file "$netrc" \
    --upload-file "$war" \
    "$manager_url/deploy?path=/catalog"
)"

case "$response" in
  "OK - "*) printf '%s\n' "$response" ;;
  *)
    printf 'Manager failed: %s\n' "$response" >&2
    exit 1
    ;;
esac

# Separate health/smoke tests are required before declaring the release PASS.
```

`--fail-with-body` requires a curl version that supports this option; it helps detect HTTP error statuses but does not replace checking the `OK -` body. If an error occurs inside `$(...)` under `set -e`, the shell should stop the pipeline; a real pipeline must also handle secrets, idempotent retries, and error reporting per organizational standards.

Before putting the script into CI, test it on staging and avoid logging the full body if it might contain sensitive metadata. The script above is not a complete release solution: it lacks health probes, no-op detection, artifact promotion, or executable rollback.

### 15.2. Do Not Retry Deployments Blindly

If the client times out during PUT, Tomcat may have already finished installing the WAR. Retrying with the same `path` may return `FAIL` because the application already exists. Before retrying:

1. Call `/manager/text/list` to determine existing Contexts/paths/versions.
2. Check deploy logs and the released artifact checksum/name.
3. Run a smoke test to see which version is currently serving.
4. Only redeploy once the target state is clearly known.

Do not unconditionally add `update=true` to retries. That could disrupt a healthy running application due to a client-side timeout.

## 16. Rollback and Post-Release Cleanup

Rollback must rely on artifacts stored in an immutable repository, not on whether the old WAR happens to remain in `webapps`. One strategy:

1. Tag each WAR with a version/checksum and record release history.
2. Store old artifacts in an artifact repository outside `appBase`.
3. Before release, verify whether database migrations are rollback-compatible.
4. If using parallel deployment, keep the old version until the new version meets health metrics and appropriate session draining.
5. If using update-in-place, prepare a tested procedure to redeploy the old version and estimate downtime.
6. On rollback, verify that sessions, DB schema, security policies, and classloaders do not retain thread/resource leaks.
7. Only after verification is complete should you clean up old WARs and update the change record.

Do not use `/undeploy` as a "clear cache" action. Removing the wrong Context can delete the live serving WAR or affect all users in that Context.

## 17. Distinguishing Manager from Other Deployment Methods

| Deployment Method | When Appropriate | Limitations/Warnings |
|---|---|---|
| Tomcat Manager HTML | Manual administration, labs, approved operations | Depends on account/browser; endpoint must be protected |
| Manager text API | Simple CI/CD, servers with controlled Manager | Endpoint has deploy rights; secrets and network must be controlled |
| Copy WAR to Host `appBase` | Configuration/automation workflows with filesystem access | `autoDeploy`/`deployOnStartup` and Context naming rules affect deploy timing |
| Context descriptor/XML | Deployments with managed `docBase`/Resource/Context config | Untrusted users should not specify arbitrary XML/file paths |
| Blue-green multiple Tomcat instances | Systems needing minimal downtime/risk | Requires load balancer, rollout, DB/schema checks |
| Embedded Tomcat in application | Packaged application running as its own process | Usually **has no** default Manager webapp; deployed via process release |

Do not equate a Manager WAR deploy with a JVM restart in the sense of one operation fully replacing the other. Changes to `server.xml`, Connectors, the Common classloader, native libraries, or JVM system properties generally require restarting at the appropriate server scope. Reloading a Context does not update parent-tier components.

## 18. Common Errors and Diagnosis

| Symptom | Possible Cause | How to Check |
|---|---|---|
| `/manager/html` returns 404 | Manager not installed, wrong Host/Context path | Check Host application list and deployment path |
| Repeated BASIC challenge (401) | Wrong password, Realm/credential hash mismatch | Check Realm, auth logs, and account without printing passwords |
| 403 when calling text API | Has `manager-gui` but lacks `manager-script`, or blocked by IP Valve | Check roles, actual source IP, and manager Context |
| GUI rejects action due to CSRF token | HTML token invalid/expired or wrong session | Reopen Manager page to get a fresh token; keep GUI accounts separate from text/JMX |
| Response `FAIL - Application already exists` | Context path already in use | Call `list`; choose version/update per release plan |
| WAR deploy succeeds but app fails to start | Wrong Servlet/Jakarta API, missing classes, `web.xml`/listener error | Read Catalina/Host/Context logs and stack trace |
| Reload does not pick up new classes | App deployed directly from WAR, or classes in Common | Redeploy WAR or restart container at proper scope |
| Stopped app returns 404 | Manager `stop` made the Context unavailable | Check `list`; only `start` after approval |
| Start fails | DB/Resource unavailable, JNDI, class loading, config | Check root cause of Context startup failure |
| Undeploy deletes data | Files located inside `appBase`/document root | Restore backup and move durable state outside deploy area |
| PUT timeout | Unstable network or slow backend deploy | Check `list`/logs before retrying; do not update blindly |
| Version mismatch | Wrong `path`/`version` with parallel deployment | Check `##version` names in `list` |
| CI reports OK but app is broken | No health/smoke test, response not parsed properly | Check `OK` prefix and test API post-deploy |
| Status returns unexpected data | Wrong Host, different version, status permission | Check Host header, version, and account |
| `findleaks` causes latency | Command triggers full GC | Do not invoke under high load; use profiling in staging |

### 18.1. Concrete Investigation Flow When a Deploy Fails

1. Confirm the exact base URL, Host, Context path, and Tomcat version.
2. Distinguish HTTP `401/403/404` errors from Manager text `FAIL` errors.
3. Call `/manager/text/list` to see whether the Context exists and in what state.
4. Verify the WAR file and checksum; know whether it is server-side `file:` or client-side PUT.
5. Read Host/Catalina/Context logs right at the deploy timestamp.
6. Check Servlet version compatibility, `WEB-INF/web.xml`, `WEB-INF/lib`, JNDI, DB, and environment.
7. If an old Context exists, decide rollback/parallel/update per runbook; do not delete manually.
8. Once the app starts, call health/smoke tests and monitor error rate/latency/sessions.
9. Record the root cause, recovery steps, and deployed artifact version.

## 19. Hands-On Lab on Tomcat

**Preparation:** an isolated lab Tomcat instance, Manager deployed, trusted TLS certificate in the lab, separate `manager-gui` and `manager-script` accounts, and Manager accessible only from localhost/VPN. Prepare a small `catalog.war` with a `/health` endpoint and no real data.

Steps:

1. Verify `/manager/html` works and `RemoteCIDRValve` allows only lab addresses.
2. Access `/manager/text/list` with the script account; verify it is not mixed with the GUI account.
3. Deploy the WAR via PUT at `path=/catalog`; save the response body.
4. Call `/catalog/health` and `/manager/text/list` to confirm the Context is `running`.
5. View `/manager/text/sessions?path=/catalog` and note the initial session count.
6. In the lab with a backup, try `stop` then `start`; record state, HTTP response, and lifecycle logs.
7. Modify a class in an unpacked version, try `reload`, and compare with a non-unpacked WAR.
8. Deploy `catalog##v2.war` in parallel using `path` and `version`; observe the versions in `list`.
9. When no sessions need to be kept and a backup exists, try `undeploy` on a single test version; inspect which artifacts are deleted.
10. Intentionally deploy with a duplicate `path`, observe the `FAIL` response, and practice handling it without immediately using `update=true`.
11. Write a release/rollback record and delete the lab accounts, WAR, and secret files upon completion.

The expected outcome is a comparison table distinguishing `deploy`, `reload`, `stop`, `start`, and `undeploy`, along with evidence from text responses, logs, and health checks. The lab does not require exposing Manager to the Internet.

## 20. Safe Operations Checklist

- [ ] Manager is only on a management network/VPN/bastion; not exposed to the Internet.
- [ ] Management endpoints use HTTPS, clients verify certificates, and every hop to Tomcat is protected.
- [ ] `RemoteCIDRValve` or network allowlist grants only required IPs.
- [ ] `manager-gui`, `manager-script`, `manager-status`, and `manager-jmx` follow least privilege and separate accounts.
- [ ] `manager-gui` is not combined with `manager-script`/`manager-jmx` on one account.
- [ ] Secrets live in a secret manager/CI credential store; BASIC headers or passwords are never logged.
- [ ] Target virtual Host, Context path, and `version` are verified before acting.
- [ ] `update=true` and `undeploy` are used only with rollback/backup plans and approval.
- [ ] Applications do not write durable data into WAR/webapps directories that could be deleted.
- [ ] Parallel deployment verifies session draining and DB schema compatibility.
- [ ] Pipelines verify HTTP status, the `OK/FAIL` prefix, and health/smoke tests.
- [ ] Deployments are not retried blindly after a timeout.
- [ ] `findleaks`/full GC is not run on an uncontrolled schedule in production.
- [ ] TLS certificates, deploy logs, JMX/status access, and error rates are monitored.
- [ ] Rollback runbooks, audit trails, artifact checksums, and reviewer/deployer separation exist.
- [ ] Manager Context is not confused with Host Manager, session Manager, or a JVM restart.

## 21. Key Takeaways

- Tomcat Manager is a **web application with privileged Context administration**, not a harmless feature safe to expose to the Internet.
- `/manager/html` suits human operators; `/manager/text` is for automation; `/manager/status` is for observation; `/manager/jmxproxy` is very powerful and must be restricted.
- The four roles `manager-gui`, `manager-status`, `manager-script`, and `manager-jmx` serve distinct purposes; do not combine GUI roles with text/JMX.
- `deploy` via HTTP PUT uploads a WAR from the client; the file URL variant runs on the Tomcat machine's filesystem.
- `reload` restarts the webapp; `stop` preserves artifacts while halting service; `undeploy` can delete the WAR/directory/Context descriptor.
- `update=true` may remove the old version before installing the new one, so it does not guarantee zero-downtime.
- Parallel deployment requires specifying `path + version`, monitoring sessions, and checking compatibility.
- `findleaks` triggers GC; `sslReload` does not re-parse `server.xml`; Manager does not replace a JVM restart.
- Operational outcomes must be confirmed via logs, health checks, Context state, and artifact identity, not solely by an `OK` line.

## References

- [Apache Tomcat 11 — Manager App How-To](https://tomcat.apache.org/tomcat-11.0-doc/manager-howto.html)
- [Apache Tomcat 10.1 — Manager App How-To](https://tomcat.apache.org/tomcat-10.1-doc/manager-howto.html)
- [Apache Tomcat 9 — Manager App How-To](https://tomcat.apache.org/tomcat-9.0-doc/manager-howto.html)
- [Apache Tomcat 11 — Deployer How-To](https://tomcat.apache.org/tomcat-11.0-doc/deployer-howto.html)
- [Apache Tomcat 11 — Virtual Hosting and Context Configuration](https://tomcat.apache.org/tomcat-11.0-doc/virtual-hosting-howto.html)
- [Apache Tomcat 11 — Security Considerations](https://tomcat.apache.org/tomcat-11.0-doc/security-howto.html)
- [Apache Tomcat 11 — RemoteCIDRValve](https://tomcat.apache.org/tomcat-11.0-doc/config/valve.html)

Effective remote administration is not just knowing Manager command paths. When you understand **roles, Host/Context scope, the consequences of each operation, session state, artifact verification, and network protection layers**, you can automate Tomcat deployments and troubleshooting without accidentally losing applications or opening a high-privilege attack surface.