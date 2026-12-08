# Host Manager and Virtual Host Management

A single Apache Tomcat process can serve multiple websites or Java applications under different **domain names (virtual hosts)** without needing a separate JVM for each domain. In Tomcat's architecture, the `Engine` component routes a request to a `Host` based on the hostname, while `Context` identifies a web application within that host. **Host Manager** is an administrative application bundled with some Tomcat distributions that allows operators to view, create, start, stop, and remove virtual hosts according to granted permissions.

Remote management capabilities are powerful: adding a host can alter application deployment directories, while stopping or removing a host can disrupt multiple web applications. Therefore, learning Host Manager must go hand in hand with protecting the administrative interface, controlling accounts, understanding host selection via the HTTP Host header, distinguishing TLS/SNI, filesystem permissions, and durable configuration change workflows.

This lesson uses terminology and examples from Tomcat 9/10/10.1/11 at a general conceptual level. **Host Manager parameters, Host defaults, and APIs may vary across Tomcat branches**; in real operations, always cross-check the Host Manager documentation and `server.xml` of the running version. The `*.example.test` domains are illustrative domains, not production systems.

## 1. Objectives and Learning Scope

After this lesson, you will be able to:

- Explain Tomcat's `Service → Engine → Host → Context` hierarchy.
- Distinguish a **virtual host** from a **context path**, Connector port, and an independent Tomcat instance.
- Understand how DNS, the HTTP Host header, `defaultHost`, and `Alias` determine the selected host.
- Know what Host Manager HTML and Text API do, which roles they require, and their security risks.
- Create an illustrative Host configuration, organize `appBase`, and deploy WARs into the appropriate host.
- Distinguish temporary runtime configuration changes from persistently saved configurations.
- Verify routing with `curl`, inspect logs, and troubleshoot 401/403/404/500 errors.
- Build an administration process with network restrictions, MFA/VPN or bastion, auditing, and rollback.

**Do not treat Host Manager as an application that must be publicly exposed to the Internet.** Remote administration needs do not mean allowing arbitrary clients to connect directly to the host management endpoint.

## 2. Service, Engine, Host, and Context Architecture

Tomcat organizes web-serving responsibilities into logical components:

| Component | Primary Responsibility | Example |
|---|---|---|
| `Server` | Top-level component managing instance lifecycle | A single Tomcat process |
| `Service` | Connects Connectors and one Engine | Service `Catalina` |
| `Connector` | Accepts TCP/TLS, parses HTTP, passes requests into container | 8080 or 8443 |
| `Engine` | Selects a Host based on the request hostname | Engine `Catalina` |
| `Host` | Represents a virtual host, manages the set of Contexts for that hostname | `shop.example.test` |
| `Context` | Represents a specific web application and context path | `/orders`, `/` |

Simplified model:

```mermaid
flowchart TB
    C["HTTP client"]
    CONN["Connector :8080 / :8443"]
    E["Engine Catalina"]
    H1["Host shop.example.test"]
    H2["Host api.example.test"]
    D["defaultHost localhost"]
    A1["Context / (ROOT.war)"]
    A2["Context /orders"]
    A3["Context /v1"]
    C --> CONN --> E
    E --> H1
    E --> H2
    E --> D
    H1 --> A1
    H1 --> A2
    H2 --> A3
```

Hosts inside the same Engine typically share the Service's Connectors. **Adding a Host does not automatically open a new TCP port**, does not create a new JVM, and does not create DNS records. A Host is a unit of routing and application deployment within Tomcat, not an operating-system isolation boundary.

## 3. How Does a Virtual Host Differ from a Context Path?

The following two URLs do not differ only in context path:

```text
http://shop.example.test:8080/orders
http://api.example.test:8080/orders
```

They have different hostnames, so the Engine can route them to **two different Hosts**. Each Host can in turn have an application mapped to `/orders`, independent in deployment and lifecycle.

Meanwhile:

```text
http://shop.example.test:8080/
http://shop.example.test:8080/orders
```

share the same hostname; the Engine selects the same Host, and the Host then selects the root Context (`/`) or the `/orders` Context.

| Scenario | Which Layer Changes? |
|---|---|
| Different hostname, same port | Can select a different Host |
| Same hostname, different context path | Selects a different Context within one Host |
| Different port | May enter a different Connector; not necessarily a different Host |
| Adding an `Alias` to a Host | Multiple hostnames point to one Host |
| Adding a `Host` | Creates a new virtual host container |
| Adding `orders.war` to appBase | Can create Context `/orders` in the deployed Host |

A virtual host can contain multiple webapps. Conversely, the same WAR can be deployed on multiple Hosts, though these are usually separate Contexts with their own configurations, sessions, and lifecycles.

## 4. Tomcat Selects the Host by HTTP Host Header

When an HTTP/1.1 request enters a Connector, Tomcat uses the hostname from the request to select a virtual host in the Engine. For example:

```http
GET /orders HTTP/1.1
Host: shop.example.test:8080
```

General sequence:

1. The Connector receives the request and determines the hostname from protocol information.
2. The Engine looks for a Host with a matching `name` or `Alias`.
3. If no matching Host is found, the Engine may route the request to the Host declared as `defaultHost`.
4. Within the selected Host, the mapper looks up the Context by request path.
5. The Context passes the request through the appropriate pipeline, Filters, Servlets, authentication, and authorization.

```mermaid
flowchart TD
    REQ["HTTP request to Connector"]
    NAME["Read request host name"]
    MATCH{"Matching Host name/Alias?"}
    HOST["Select matching Host"]
    DEFAULT["Select Engine defaultHost"]
    CONTEXT["Find Context by URI path"]
    SERVLET["Process application"]
    REQ --> NAME --> MATCH
    MATCH -->|"Yes"| HOST --> CONTEXT
    MATCH -->|"No"| DEFAULT --> CONTEXT
    CONTEXT --> SERVLET
```

**The Host header is client-supplied data** and can be spoofed. Therefore, Host mapping does not replace authentication/authorization. Applications also should not build password-reset URLs, absolute redirects, or sensitive links from an unvalidated/unnormalized Host header; doing so can cause **Host header injection**.

## 5. `defaultHost` and `Alias`: Two Different Mechanisms

`defaultHost` is an Engine attribute specifying the default Host name when a request does not match any configured virtual host. It is not a mechanism for blocking unknown hostnames.

`Alias` is an alternate name attached to **a specific Host**. Aliases route requests to that same Host.

Example:

```xml
<Engine name="Catalina" defaultHost="localhost">
    <Host name="localhost" appBase="webapps"
          unpackWARs="true" autoDeploy="true" />

    <Host name="shop.example.test"
          appBase="webapps-shop"
          unpackWARs="true"
          autoDeploy="false"
          deployOnStartup="true">
        <Alias>www.shop.example.test</Alias>
    </Host>
</Engine>
```

In this example:

- `shop.example.test` and `www.shop.example.test` go to the same Host.
- `unknown.example.test` may fall through to Host `localhost` because the Engine uses `defaultHost="localhost"`.
- `Alias` does not automatically create DNS records or a valid TLS certificate for the alias name.
- Ensure the default Host does not inadvertently host administrative applications or sensitive functions.

If you want to reject unsupported hostnames, configure the reverse proxy/gateway, Host/alias mapping, and appropriate application policy rather than relying solely on `defaultHost`.

## 6. Important Host Attributes in `server.xml`

Host attributes commonly reviewed by operators:

| Attribute | Effect | Notes |
|---|---|---|
| `name` | Primary hostname | Must match request hostname; typically uses FQDN |
| `appBase` | Base directory for deploying applications | Can be relative to `CATALINA_BASE` or absolute |
| `autoDeploy` | Controls checking/hot-deploy while server is running | Disable when enforcing pipeline-controlled changes |
| `deployOnStartup` | Allows deploying applications when the Host starts | Different from runtime `autoDeploy` |
| `unpackWARs` | Controls unpacking WARs on deploy | Affects write permissions and resource behavior |
| `deployXML` | Controls using context descriptors inside applications per config | Review carefully with untrusted WARs |
| `xmlBase` | Location of the Host's context descriptors | Defaults according to Engine/Host config structure |
| `createDirs` | Controls creating needed deployment directories | Depends on filesystem permissions |
| `Alias` | Defines one or more secondary hostnames | Requires synchronized DNS/TLS |

Do not rely on a memorized default value from another Tomcat version for security decisions. Verify the exact branch version, global `conf/context.xml`, application behavior, and trust level of the WAR.

**Permission note:** `unpackWARs="true"` combined with dynamic deployment may require Tomcat to write to `appBase`. An immutable model placing WARs/Contexts under deployer ownership usually separates unpacking/deployment steps and avoids granting write access to all code to the Tomcat runtime account.

## 7. How Do DNS, Virtual Hosts, and the HTTP Host Header Relate?

DNS helps clients resolve the IP to connect to, but **DNS is not Tomcat Host configuration**. A DNS record `shop.example.test → 192.0.2.10` only directs the client to the right network address. Tomcat still needs a matching Host name/alias to route the request.

Flow:

```mermaid
flowchart LR
    DNS["DNS: shop.example.test → IP"]
    CLIENT["HTTP client"]
    CONN["Connector TCP :8080"]
    ENGINE["Engine: map host"]
    HOST["Host shop.example.test"]
    CONTEXT["Context /orders"]
    DNS --> CLIENT --> CONN --> ENGINE --> HOST --> CONTEXT
```

Distinctions to keep clear:

- **DNS A/AAAA/CNAME** determines how a client reaches an IP or another name.
- **HTTP Host header** indicates the logical hostname the client wants to access.
- **Tomcat Host name/Alias** determines the logical virtual host inside the Engine.
- **TLS SNI** is the name sent by the TLS client during the handshake to select a certificate/TLS configuration before the HTTP request is decrypted.

For example, if a DNS record has changed yet Tomcat still serves content from the default Host, check the Host header, aliases, Host mapper, and proxy rather than continuing to tweak DNS.

## 8. Virtual Host Does Not Automatically Mean TLS Virtual Host

When a Connector accepts HTTPS directly, the TLS handshake occurs **before** Tomcat processes the HTTP Host header. Therefore, selecting a server certificate based on TLS SNI/`SSLHostConfig` is a separate step from selecting the `Host`.

```mermaid
sequenceDiagram
    participant B as Browser
    participant T as HTTPS Connector
    participant E as Engine
    participant H as Host
    B->>T: TLS ClientHello, SNI=shop.example.test
    T-->>B: Certificate for matching name
    B->>B: Verify CA, SAN, validity period
    B->>T: GET /orders, Host: shop.example.test
    T->>E: HTTP request after TLS handshake
    E->>H: Map hostname and Context
    H-->>B: HTTP response over TLS
```

Adding a Host with Host Manager **does not automatically**:

- Issue a new certificate for the hostname.
- Configure SNI or the Connector's `SSLHostConfig`.
- Add a trust anchor to clients.
- Ensure the alias name is in the Subject Alternative Name (SAN).
- Configure backend HTTPS if a proxy sits in front of Tomcat.

If TLS terminates at a reverse proxy, the certificate seen by the browser belongs to the proxy; adding a Host in Tomcat only affects routing behind the proxy if the Host header is forwarded appropriately.

## 9. What Is Host Manager?

Host Manager is Tomcat's **virtual host administration web application**. It is distinct from the **Manager** application used to manage web applications/Contexts within a Host.

Common endpoints if the application is installed:

- `/host-manager/html`: HTML interface for managing Hosts.
- `/host-manager/text/`: text command interface for automation.
- `/manager/html` and `/manager/text/`: manage web applications/Contexts, **not** Host Manager.

Host Manager can provide operations such as:

| Operation | Meaning |
|---|---|
| **List** | View known virtual hosts |
| **Add** | Add a new virtual host and related attributes |
| **Start** | Start a Host currently in a stopped state |
| **Stop** | Stop a Host, affecting applications inside that Host |
| **Remove** | Remove a Host from the container runtime |
| **Persist** | Attempt to save Host configuration changes to Tomcat config where supported |

**Host Manager is not an OS control panel**: it does not replace DNS, firewall, JDK, service account, proxy, PKI, or CI/CD management.

The Host Manager application may not be installed in minimal images/containers. Receiving a 404 for `/host-manager/html` is not necessarily a Tomcat bug: the application may simply not be distributed/deployed.

## 10. Host Manager Roles: `admin-gui` and `admin-script`

Host Manager distinguishes two primary administrative roles:

| Role | Purpose | Risk When Abused |
|---|---|---|
| `admin-gui` | Use the HTML interface | User can manipulate Hosts via browser |
| `admin-script` | Use the Text API/automation | Scripts or API clients can automatically modify Hosts |

These roles are **different from** the `manager-gui` and `manager-script` roles of the Manager application.

Apply least privilege:

- Do not grant both `admin-gui` and `admin-script` to the same account unless necessary; use separate accounts for human operators and automation.
- Do not use `admin-script` on accounts used for everyday web browsing: this reduces the risk of CSRF or credential exposure affecting the automation endpoint.
- Do not grant `manager-script` just because a user needs to view Hosts.
- Maintain approval, credential rotation/revocation, and auditing processes for admin accounts.
- Do not use business application credentials or default accounts for Host Manager.

Illustrative user/role example in Tomcat UserDatabase (not production credentials):

```xml
<tomcat-users>
    <role rolename="admin-gui" />
    <role rolename="admin-script" />
    <user username="host-operator"
          password="REPLACE_USING_APPROVED_CREDENTIAL_PROCESS"
          roles="admin-gui" />
    <user username="host-automation"
          password="REPLACE_USING_APPROVED_CREDENTIAL_PROCESS"
          roles="admin-script" />
</tomcat-users>
```

This example is not a complete Realm configuration; roles only take effect when Tomcat's Realm actually references the right user/role store. Do not use sample passwords or store plaintext passwords in repositories. Follow the environment's actual credential hashing, secret management, and authentication policies.

## 11. Default Host Manager Protection: Source IP Restriction

Many Tomcat distributions configure the Host Manager application to allow access only from loopback via a Context Valve, preventing exposure of the admin interface on the network.

Illustrative Context example:

```xml
<Context privileged="true">
    <Valve className="org.apache.catalina.valves.RemoteAddrValve"
           allow="127\.\d+\.\d+\.\d+|::1|0:0:0:0:0:0:0:1" />
</Context>
```

Exact expressions and configuration locations depend on the Tomcat version. A `RemoteAddrValve` policy evaluates the source address seen by Tomcat; if Tomcat sits behind a reverse proxy, that address may be the proxy rather than the real user.

**Do not simply delete the Valve for remote access.** Safer administration methods typically use a bastion, SSH tunnel, VPN, or heavily restricted management channel, while preserving source restrictions along with HTTPS and proper authorization.

Example SSH tunnel from an authenticated admin workstation to an authorized bastion/Tomcat host when Tomcat listens only on loopback on the target machine:

```bash
ssh -L 18080:127.0.0.1:8080 ops@example-bastion.test
```

Once the tunnel is established and permitted, the browser on the admin workstation accesses `http://127.0.0.1:18080/host-manager/html`. Depending on topology, `127.0.0.1:8080` at the far end of the tunnel is the loopback **of the SSH endpoint host**, not automatically the loopback of a Tomcat node on another host. Configure the tunnel destination according to actual topology and do not open local forwarding to untrusted networks.

If a proxy forwards the `X-Forwarded-For` header, do not trust client-supplied headers as the basis for whitelisting. Only configure `RemoteIpValve` with trusted proxies and anti-spoofing policies if using client addresses from the proxy is genuinely required.

## 12. Distinguishing Authentication from Network Authorization

Protecting Host Manager requires multiple layers:

```mermaid
flowchart TD
    ADMIN["Operator/Automation"]
    NET{"In allowed network/VPN/bastion?"}
    TLS{"Secure HTTPS or tunnel channel?"}
    VALVE{"Passes IP restriction Valve?"}
    AUTH{"Realm authenticates identity?"}
    ROLE{"Has appropriate admin-gui or admin-script?"}
    ACTION["Host Manager action"]
    DENY["Deny/record audit"]
    ADMIN --> NET
    NET -->|"No"| DENY
    NET -->|"Yes"| TLS
    TLS -->|"No"| DENY
    TLS -->|"Yes"| VALVE
    VALVE -->|"No"| DENY
    VALVE -->|"Yes"| AUTH
    AUTH -->|"No"| DENY
    AUTH -->|"Yes"| ROLE
    ROLE -->|"No"| DENY
    ROLE -->|"Yes"| ACTION
```

**Roles do not replace firewalls; firewalls do not replace roles.** An operator on VPN still needs the right role, and a script with valid credentials still should not be able to run from any Internet address.

Where strict auditing is required, combine Host Manager logs, reverse proxy/bastion access logs, change request records, and application logging, while never logging passwords or raw Authorization headers.

## 13. Using the Host Manager HTML Interface

If the application is installed and the account has `admin-gui`, the HTML interface lets you view the host list and perform supported actions.

Safe workflow in a **staging environment**:

1. Ensure connection to Host Manager goes through a protected management channel such as an SSH tunnel or VPN.
2. Access `/host-manager/html` on the management endpoint.
3. Authenticate with a user holding the `admin-gui` role.
4. Review the host list, names, aliases, `appBase`, and status.
5. Compare current configuration with the expected configuration in the change request.
6. Test adding a new virtual host only in a test environment.
7. Verify routing and deployment of the new host.
8. If using the Persist action, verify the config file was updated properly and backed up beforehand.
9. Clean up the test host per procedure and verify the host is no longer routed.

Do not perform Stop/Remove on a host receiving production traffic without a maintenance/canary/rollback plan. A Host can contain multiple Contexts, so the blast radius is larger than a single WAR.

The HTML interface may have CSRF protection and session management depending on the Tomcat version. Even so, do not open admin sessions in the same regular browser session used to visit untrusted websites if you can separate browser profiles or operator workstations.

## 14. Text API: Listing Hosts

The Text API suits controlled automation. Common commands live under `/host-manager/text/`. Start with a **read-only** task:

```bash
# Run over a protected internal/tunneled management channel.
# curl will prompt for password, keeping it out of shell history.
curl --fail-with-body --basic --user host-automation \
  http://127.0.0.1:18080/host-manager/text/list
```

`--fail-with-body` is available in newer curl versions; with older curl, use `-i` and check the HTTP status yourself. The command assumes a tunnel to Host Manager at `127.0.0.1:18080` is already established. This management endpoint should not be accessed over HTTP across untrusted networks.

Output is typically text indicating success/error status, followed by the list of hosts and attributes/states formatted per the Tomcat version. **Automation should not parse based on unverified sample output**. Inspect the real response of the target Tomcat version and check both status and result message.

When a script account lacks `admin-script`, HTTP 403 may be returned even with valid username/password.

## 15. Text API: Controlled Virtual Host Addition

Host Manager typically supports an `add` operation to add a Host dynamically. **Illustrative staging example**, do not run directly on production:

```bash
curl --basic --user host-automation \
  --get \
  --data-urlencode 'name=preview.example.test' \
  --data-urlencode 'appBase=/srv/tomcat-preview/webapps' \
  --data-urlencode 'aliases=www.preview.example.test' \
  --data-urlencode 'autoDeploy=off' \
  --data-urlencode 'deployOnStartup=on' \
  --data-urlencode 'unpackWARs=off' \
  http://127.0.0.1:18080/host-manager/text/add
```

Key parameters:

| Parameter | Meaning |
|---|---|
| `name` | Primary virtual host name |
| `appBase` | Host deployment directory |
| `aliases` | List of alternate names, separated per the API version format |
| `autoDeploy` | Controls deployment during runtime |
| `deployOnStartup` | Controls deployment on Host startup |
| `deployXML` | Controls context XML deployment per policy |
| `unpackWARs` | Controls WAR unpacking |
| `manager` | Depending on API/version, relates to creating/deploying Manager for the new host |

The parameters and `on/off` values above are common patterns in the Host Manager Text API; always verify the exact interpretation, defaults, and syntax variants for **the running version**. Some versions have extra parameters or do not support options as shown. Do not treat a bare HTTP 200 response as proof of success: the Text API can return a business status message inside the response body.

**Risk point:** the `add` operation may require Tomcat to create `appBase` or write files per configuration. If the service account lacks required permissions, failure is normal in an immutable model. In production, configuring Hosts via managed artifacts and deploying through pipelines may be more appropriate than granting broad write permissions to Host Manager.

## 16. Start, Stop, Remove, and Persist: Distinct Actions

Administrative tasks have very different effects:

| Command/Concept | Primary Impact | Caution |
|---|---|---|
| `list` | Observe list of Hosts | Normally read-only |
| `start` | Start an existing Host's lifecycle | May start Contexts and open services |
| `stop` | Stop a Host | Applications in that Host stop serving requests |
| `remove` | Remove Host from container runtime | Affects mapping; does not delete all disk data by default |
| `persist` | Attempt to save runtime Host config to supported config file | May require write permission on `server.xml` and Tomcat persistence support |

Conceptual Text API URL examples:

```text
/host-manager/text/start?name=preview.example.test
/host-manager/text/stop?name=preview.example.test
/host-manager/text/remove?name=preview.example.test
/host-manager/text/persist
```

These are **state-changing** endpoints. Do not place them in image tags, public links, uncontrolled cron jobs, or health checks. Do not use `curl` to send host-modifying commands without an approved change request and proper test environment.

**Stop does not mean Remove**; **Remove does not mean deleting `appBase` on disk**; **Persist does not mean synchronized rollout across all Tomcat nodes**. After each operation, check the response, Host list, HTTP routing, and logs.

## 17. Runtime Configuration vs. Persistent Configuration

Host changes via Host Manager may exist only in **Tomcat's runtime memory**, while `server.xml` remains unchanged. On restart, Tomcat rebuilds Hosts from persistent configuration, losing dynamically created hosts if they were not persisted.

```mermaid
flowchart TD
    ADD["Host Manager: add"]
    LIVE["Host added in runtime"]
    PERSIST{"Persist succeeded?"}
    FILE["Configuration written to persistent source"]
    TEMP["Exists in runtime only"]
    RESTART["Tomcat restart"]
    KEEP["Host recreated from config"]
    GONE["Host may disappear"]
    ADD --> LIVE --> PERSIST
    PERSIST -->|"Yes"| FILE --> RESTART --> KEEP
    PERSIST -->|"No/not done"| TEMP --> RESTART --> GONE
```

**Do not grant `server.xml` write permission to the Tomcat user just to make Persist convenient** if your hardening model forbids Tomcat from modifying its own config. A better-controlled approach can be:

1. Use Host Manager to test changes in staging.
2. Record the corresponding `Host` configuration in the infrastructure repository.
3. Have CI/CD validate the change and deploy the configuration file.
4. Perform a planned restart/rolling restart of Tomcat.
5. Verify routing, TLS, Contexts, and access logs.
6. Keep the previous configuration for rollback.

Some versions/setups may reject Persist due to permission limits or persistence capabilities. Log the exact error rather than loosening config ACLs in production.

## 18. Static Host Configuration via `server.xml`

For systems requiring repeatability and auditability, static Host configuration in `server.xml` is usually easier to manage via IaC.

Illustrative **configuration snippet**, not a complete `server.xml`:

```xml
<Engine name="Catalina" defaultHost="localhost">

    <Host name="localhost"
          appBase="webapps"
          autoDeploy="false"
          deployOnStartup="true"
          unpackWARs="false" />

    <Host name="shop.example.test"
          appBase="/srv/tomcat-shop/webapps"
          autoDeploy="false"
          deployOnStartup="true"
          unpackWARs="false">
        <Alias>www.shop.example.test</Alias>
    </Host>

    <Host name="api.example.test"
          appBase="/srv/tomcat-api/webapps"
          autoDeploy="false"
          deployOnStartup="true"
          unpackWARs="false" />

</Engine>
```

Check the following:

- `defaultHost` points to a declared Host.
- Host names/aliases do not accidentally collide.
- `appBase` exists, paths are accurate, and permissions fit the Tomcat runtime account.
- Applications needing `getRealPath()` or unpacked resources are compatible with `unpackWARs=false`.
- XML/Context deploy policies, access logging, and TLS are clearly designed.
- When editing configuration, take backups, validate XML, and perform an appropriate restart.

Do not try to place a `Host` outside an `Engine` or treat a Host as a Connector. Container hierarchy in Tomcat must remain consistent.

## 19. `appBase`: Where a Host's Applications Are Found

`appBase` defines the directory a Host uses to deploy applications, not a directory for DNS records or TLS private keys.

Example:

```text
/srv/tomcat-shop/webapps/
  ROOT.war
  orders.war

/srv/tomcat-api/webapps/
  ROOT.war
  v1.war
```

In Host `shop.example.test`:

- `ROOT.war` typically maps to the root Context `/`.
- `orders.war` typically maps to `/orders`.

In Host `api.example.test`, `v1.war` typically becomes Context `/v1`. Identical WAR filenames in two `appBase` directories are not the same Context object.

**Do not arbitrarily nest one host's `appBase` inside another host's `appBase`.** Tomcat may scan or deploy unexpectedly when directory trees overlap. Deployment directories should be separate with clear ownership and permissions.

## 20. Per-Virtual-Host Context Descriptors

Tomcat can manage separate Context descriptors by Engine and Host, typically following this pattern:

```text
CATALINA_BASE/conf/
  Catalina/
    shop.example.test/
      orders.xml
    api.example.test/
      v1.xml
```

`Catalina` is the Engine name in this example; the next directory name is the Host name. Per-Context descriptor files help manage a specific application, such as `docBase`, JNDI Resources, or per-application session configuration.

Simplified descriptor example:

```xml
<Context docBase="/srv/releases/orders-2026-11.war"
         reloadable="false">
    <!-- Context resources and configuration are managed here. -->
</Context>
```

In this model, the descriptor filename determines the context path according to Tomcat's rules. Do not arbitrarily set `path` in external Context descriptors assuming Tomcat will use it as desired. Follow the deployment naming rules of your Tomcat version.

For controlled deployment, distinguish:

- **Host configuration:** logical hostname, appBase, autoDeploy, aliases.
- **Context configuration:** specific app, docBase, JNDI, session/loader.
- **Application artifact:** WAR and dependencies.
- **Proxy/DNS/TLS configuration:** user-facing access path.

## 21. Manager vs. Host Manager: Avoiding Mixed-Up Operations

The two administrative applications have different privileges:

| Criterion | Tomcat Manager | Tomcat Host Manager |
|---|---|---|
| Managed target | Web application/Context | Virtual host/Host |
| Common HTML UI | `/manager/html` | `/host-manager/html` |
| Common Text API | `/manager/text/` | `/host-manager/text/` |
| GUI role | `manager-gui` | `admin-gui` |
| Script role | `manager-script` | `admin-script` |
| Typical actions | Deploy/undeploy/reload WAR | Add/remove/start/stop Host |

A `Manager deploy` into one Host may not affect other Hosts. Conversely, a `Host Manager stop` can stop every application inside the target Host.

Do not grant all Manager and Host Manager roles to the same service account unless genuinely needed; separate by function and auditability.

## 22. Reverse Proxy and Host Header Forwarding

Production typically places Nginx, Apache httpd, an ingress, or a load balancer in front of Tomcat:

```mermaid
flowchart LR
    C["Browser"]
    P["Reverse proxy :443"]
    T["Tomcat Connector :8080"]
    E["Engine"]
    S["Host shop.example.test"]
    A["Host api.example.test"]
    C -->|"HTTPS"| P
    P -->|"HTTP/HTTPS backend"| T --> E
    E --> S
    E --> A
```

The proxy needs to forward the **logical host** to Tomcat according to routing policy. If the proxy always sends `Host: 127.0.0.1:8080`, the Engine may select `defaultHost` instead of the intended Host. Conversely, blindly forwarding every Host value from the Internet without validation can cause Host header injection or expose internal Hosts.

Principles:

1. The edge proxy only accepts approved hostnames.
2. Each hostname is routed to the appropriate backend.
3. The proxy sends a validated/route-fixed Host header if Tomcat is expected to select the Host.
4. Edge TLS certificates match the public hostnames.
5. Backend networks accept connections only from trusted proxies.
6. `Forwarded`/`X-Forwarded-*` headers are trusted only from authenticated proxies with anti-spoofing.
7. Host Manager is never routed publicly just because business hosts share the same Connector.

If an API has multiple logical Hosts while the reverse proxy routes each to a separate backend, you still need to check Host selection and `defaultHost` to prevent tenant data mix-ups.

## 23. Verifying Mapping with `curl` Before Changing DNS

When testing Hosts on a staging Tomcat listening on `127.0.0.1:8080`, you can send the Host header directly:

```bash
curl -i -H 'Host: shop.example.test' \
  http://127.0.0.1:8080/

curl -i -H 'Host: api.example.test' \
  http://127.0.0.1:8080/v1/
```

This test verifies HTTP Host mapping in Tomcat; **it does not test DNS or TLS hostname verification**.

To test HTTPS directly with both hostname/SNI and target IP (with configured certificates and trusted CA), use:

```bash
curl -i --resolve shop.example.test:8443:127.0.0.1 \
  https://shop.example.test:8443/

curl -i --resolve api.example.test:8443:127.0.0.1 \
  https://api.example.test:8443/
```

`--resolve` tells curl to use the specified IP while preserving the URL hostname to verify the certificate/SNI per TLS configuration; do not use `-k` to skip certificate verification and conclude HTTPS is secure.

Tests must compare Context-specific responses and logs; HTTP 200 does not prove a client was routed to the right Host if both Hosts return identical content. Use an internal diagnostic endpoint or header that does not leak sensitive data to tell them apart.

## 24. Verifying Actual Host and Context in Logs

When Host routing fails, inspect multiple layers:

- Edge/proxy access log: public hostname, selected backend, status.
- Tomcat access log: request host, URI, virtual host, and Context if supported by the log pattern.
- Catalina/Host deploy logs: whether the Host started, `appBase` scanned properly, and WAR/Context deployed.
- Host Manager Text API `list`: registered Hosts and status.
- Network: Connector bind, DNS, proxy route, and firewall.
- TLS: SNI/certificate at edge or corresponding Connector.

An `AccessLogValve` can be placed at Engine, Host, or Context level with different logging scopes. Example configuring a dedicated access log for one Host:

```xml
<Host name="shop.example.test"
      appBase="webapps-shop"
      autoDeploy="false"
      deployOnStartup="true">

    <Valve
        className="org.apache.catalina.valves.AccessLogValve"
        directory="logs"
        prefix="shop_access"
        suffix=".log"
        pattern="%h %l %u %t &quot;%r&quot; %s %b" />

</Host>
```

Log directories must be writable by the Tomcat runtime account, with appropriate rotation/retention. If placing multiple Valves, avoid unintended duplicate logs. Do not log credentials, session IDs, or Authorization headers.

## 25. Filesystem Permissions and Hardening When Creating Hosts

A Host may require its own `appBase`. If the Tomcat runtime account has overly broad write permissions, a compromised WAR could overwrite WARs or create new deployment resources.

Recommended model for CI/CD-controlled production:

| Path | Ideal Owner | Tomcat Permissions |
|---|---|---|
| `CATALINA_HOME/bin`, `lib` | root/installer/deployer | Read/execute only as needed |
| `CATALINA_BASE/conf`, `server.xml` | ops/deployer | Read, no write |
| Approved `appBase`/WARs | CI/deployer | Read; no write for immutable deployments |
| `logs`, `work`, `temp` | Service account or dedicated policy | Write as needed |
| TLS keystore/private key | PKI/ops | Read only required files |
| Host Manager app | Package/deployer | Do not write artifacts |
| Application file uploads | Separate data partition | Write to dedicated area, not inside `appBase` |

If you want Host Manager to auto-create `appBase`, create Manager for new hosts, or Persist config, operations may conflict with a read-only model. This is an **architectural trade-off**: do not elevate Tomcat to root or grant write access to `server.xml` just to make Host Manager more convenient.

If dynamic administration is required, provide a control plane with RBAC, auditing, and approved workflows rather than expanding permissions of the web-facing JVM.

## 26. Multiple Tomcat Nodes: Host Manager Does Not Auto-Sync Clusters

In a system with three Tomcat nodes behind a load balancer, Host Manager on **node A** only operates on node A's container unless an external system actively deploys/configures the other nodes.

```mermaid
flowchart TB
    LB["Load balancer"]
    A["Tomcat node A<br/>Host shop"]
    B["Tomcat node B<br/>Host shop"]
    C["Tomcat node C<br/>Host shop"]
    CFG["GitOps / IaC / CI-CD"]
    LB --> A
    LB --> B
    LB --> C
    CFG -. "Sync config + WAR" .-> A
    CFG -. "Sync config + WAR" .-> B
    CFG -. "Sync config + WAR" .-> C
```

If a Host is added only on node A while the load balancer continues sending requests to B/C, users may experience inconsistent results: default Host, 404, certificate mismatch, or another application.

Elements that must be deployed consistently:

- DNS and edge/load-balancer routes.
- Host name/alias and `defaultHost` on each node.
- Matching `appBase`/Context/WAR versions.
- TLS/SNI where HTTPS actually terminates.
- Session strategy: sticky sessions, replication, or external session store if needed.
- Per-host access logging and monitoring.
- Proxy trust configuration and firewalls.

**Host Manager is not a distributed control plane.** For production clusters, prefer pipelines that apply configuration per node with drift checks and rollback.

## 27. Symptom-Based Troubleshooting

| Symptom | Possible Cause | Investigation Path |
|---|---|---|
| `/host-manager/html` returns 404 | Host Manager not installed/deployed, wrong Context, or not started | Check package/webapp and deploy logs |
| Returns 401 or login prompt | Credentials not provided or Realm did not authenticate | Realm/user credentials, authentication flow |
| Returns 403 | Missing `admin-gui`/`admin-script` or blocked by IP restriction Valve | Roles and actual source IP |
| Host appears in list but requests hit `defaultHost` | Wrong Host header, missing alias, or proxy not forwarding properly | `curl -H 'Host: ...'`, proxy route, Engine config |
| Adding Host reports `appBase` error | Path does not exist, lacks create/read/write permission, or invalid parameter | Filesystem, ACL, Tomcat logs |
| Runtime Host add succeeds, disappears after restart | Not persisted or persistent config differs from runtime | `server.xml`, IaC workflow |
| Stopping Host breaks access to multiple apps | Host contains multiple Contexts | Review Host scope before Stop |
| Removed Host yet files remain on disk | Removing runtime host does not delete artifacts/data | `appBase`, backups, and separate cleanup process |
| HTTP hits right Host but HTTPS fails certificate check | TLS SNI/certificate is separate from HTTP Host mapping | TLS endpoint, `SSLHostConfig`, SAN |
| `curl --resolve` works, DNS still wrong | DNS record, TTL, or proxy not updated | Authoritative/cached DNS and edge route |
| 502 from reverse proxy | Backend down, wrong port, TLS, or timeout | Proxy logs and Connector status |
| Host Manager works on node A but not node B | Inconsistent configuration or roles/manager across nodes | IaC rollout, deploy, and node inventory |
| Persist fails | Lacks file write permission or Tomcat does not support desired write path | Logs, `server.xml`, filesystem policy |
| Host added but app returns 404 | No Context at path, WAR not deployed, or wrong `docBase` | `appBase`, `deployOnStartup`/`autoDeploy`, context logs |
| Alias works on HTTP but not HTTPS | Missing DNS/proxy/certificate SAN/SNI for alias | Cert chain, edge routing, and `SSLHostConfig` |
| GUI login succeeds but Text API is denied | Account only has `admin-gui` | Distinguish `admin-gui` vs. `admin-script` |

Distinguish **HTTP codes returned by the proxy** from **codes returned by Host Manager/Tomcat**. Always cross-check logs at the proper layer; do not weaken security settings to "clear a 403" before determining whether the request was blocked by role or network policy.

## 28. Controlled Production Change Process

A safe Host management process can be implemented as follows:

1. **Capture request:** hostname/aliases, purpose, owner, `appBase`, Context URLs, and operational lifetime.
2. **Verify domain:** DNS ownership, certificate/SNI, proxy routes, and Host collision risk.
3. **Design permissions:** who uses GUI/Text API; whether Host Manager is needed or CI/CD config suffices.
4. **Prepare artifacts:** WAR, Context descriptor, JNDI Resources, and file permissions.
5. **Test in staging:** Host mapping with `curl -H 'Host: ...'`, TLS with `--resolve`, business smoke tests.
6. **Prepare rollback:** old `server.xml`, old artifacts, proxy config, and DNS.
7. **Roll out incrementally:** apply config changes on controlled nodes; avoid Stop/Remove on loaded hosts without draining traffic.
8. **Verify:** Host state, Contexts, TLS, access logs, 4xx/5xx errors, and health checks.
9. **Check persistence:** restart/canary restart to ensure the Host genuinely survives startup.
10. **Complete audit:** record timestamp, actor, change ID, test results, and final configuration.

If administrative hostnames must be accessed remotely, use VPN/bastion/SSH tunnels, MFA (at the appropriate control layer), separate accounts, and network restrictions. Never turn Host Manager into a public route merely to avoid SSH steps.

## 29. Lab Exercise: Creating and Verifying a Virtual Host on Staging

This lab focuses on **observing routing** without exposing administrative interfaces publicly.

### Preparation

- A staging Tomcat with a working default Host.
- Two test names `shop.example.test` and `api.example.test`.
- Two simple WARs with endpoints returning distinguishing markers, e.g., `name=shop` and `name=api`.
- An operator authorized to modify staging configuration, without using production credentials.
- If Host Manager is not installed, configure two `Host` elements in `server.xml` rather than installing a new admin interface.

### Execution

1. Inspect the staging `Engine name` and `defaultHost`.
2. Create separate `appBase` directories for the two Hosts via pipeline/deployer.
3. Configure two Hosts with distinct hostnames and planned `autoDeploy`/`deployOnStartup`.
4. Restart staging if using static configuration; if testing Host Manager, use it only over loopback/tunnel with the proper role.
5. Deploy different `ROOT.war` files into each `appBase`.
6. Send two `curl -H 'Host: ...'` requests to the same Connector 8080.
7. Send a request with a nonexistent hostname to observe `defaultHost` behavior.
8. Add an `Alias` for shop, then retry with the alias hostname.
9. If HTTPS is available, use `curl --resolve` to check hostname/certificate/SNI separately.
10. Inspect the Host list through an authorized interface, deploy logs, and access logs.
11. Rehearse a restart to confirm Hosts persist from durable configuration.
12. Remove test configuration, verify files/routing return to their initial state, and record results.

**Expected outcome:** the same IP/port can serve two different applications because the Host header selects the Host; both Host Manager and static config can manage Hosts; adding a Host does not auto-provision DNS or certificates; and runtime-only changes can disappear after a restart if not persisted.

## 30. Production Checklist for Host Manager and Virtual Hosts

- [ ] Distinguish Connector, Engine, Host, and Context; understand Host vs. Context path.
- [ ] Engine has a valid `defaultHost` that does not inadvertently expose sensitive content.
- [ ] Every hostname/alias is approved and DNS/proxy routes are consistent.
- [ ] Host header is never used as proof of user identity.
- [ ] TLS SNI/`SSLHostConfig` is separated from HTTP virtual host mapping.
- [ ] Certificate SANs cover all hostnames/aliases clients actually access.
- [ ] Host Manager exists only when needed; never exposed directly on the Internet.
- [ ] IP restriction Valve is kept and allows only controlled bastion/VPN/tunnels.
- [ ] `admin-gui` and `admin-script` accounts are separated by task.
- [ ] Manager/Host Manager roles are not granted beyond actual need.
- [ ] Audit logging/correlation and administrative credential protection are in place.
- [ ] Host `appBase` directories are separated with proper ownership/permissions and no overlapping deploy trees.
- [ ] `autoDeploy`, `deployOnStartup`, `unpackWARs`, and `deployXML` are explicitly decided.
- [ ] Write access to `server.xml` is not casually granted to Tomcat just to enable Persist.
- [ ] Host Manager is distinguished from Manager, and Stop/Remove impact on multiple Contexts is understood.
- [ ] Runtime configuration and persistent configuration are verified after restart.
- [ ] Host/Context/WAR/edge configurations are consistent across all Tomcat nodes.
- [ ] Staging tests cover Host header, `--resolve`, and HTTP/TLS checks.
- [ ] Traffic drain, canary, rollback plans, and change approvals are in place.
- [ ] Only required administrative endpoints remain on the trusted network surface.

**A Host is Tomcat's unit of virtual hosting; Host Manager is the tool for managing those units.** Understanding how the Engine selects a Host from a hostname, how a Host contains Contexts, how configurations persist, and how DNS/TLS/proxies sit outside Host Manager makes operating multiple websites on one Tomcat straightforward. Combined with network restrictions, least-privilege roles, file permissions, and audited change processes, remote administration can be carried out without turning Host Manager into a server-wide vulnerability.