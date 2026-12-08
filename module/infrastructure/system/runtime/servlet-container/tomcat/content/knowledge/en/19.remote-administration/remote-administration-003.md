# Administrative Roles, Accounts, and Access Source Restrictions

Apache Tomcat is a **servlet container** for Java web applications, and a Tomcat instance can also provide **remote administration** interfaces. When the **Manager** or **Host Manager** applications are installed and enabled, operators can inspect status, deploy or stop WARs, inspect JVM information, and manage virtual hosts. These capabilities are highly useful operationally, but they also create a high-privilege attack surface: a compromised admin account can lead to modifying running applications, leaking system information, or gaining execution within the Tomcat process scope.

This lesson belongs to the **Remote Administration** chapter of the `RUNTIME_SERVLET_CONTAINER_TOMCAT` module: exploring Apache Tomcat architecture and operations, from Connectors, lifecycle, and WAR deployment to TLS, logging, monitoring, performance, and production troubleshooting. The core focus is **role-based access control for Manager/Host Manager, account management, source access restrictions, and designing trusted administrative paths**.

**Core principle:** only specifically authorized individuals and systems may access administrative interfaces, over controlled network paths, using least-privilege accounts, valid TLS, and audit trails. **Never expose Manager/Host Manager to the Internet and rely solely on passwords.**

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish the Manager application, Host Manager, and other platform management interfaces.
2. Explain the `manager-gui`, `manager-script`, `manager-jmx`, `manager-status`, `admin-gui`, and `admin-script` roles.
3. Design accounts for operators, deployment pipelines, and monitoring following the **least privilege** principle.
4. Distinguish Realm authentication mechanisms from network access controls and role authorization.
5. Configure IP/CIDR source restrictions using `RemoteCIDRValve` or `RemoteAddrValve` in the right Context.
6. Explain risks when Tomcat runs behind a reverse proxy and how client addresses can be reinterpreted.
7. Propose administrative paths over VPN/bastion/SSH tunnel or internal networks with appropriate TLS and logging.
8. Test allow and deny scenarios without disrupting production.
9. Troubleshoot 401/403 errors, wrong roles, wrong IP addresses, TLS, access logs, and credentials.

## 2. What Is Tomcat Remote Administration?

Remote administration here refers to accessing Tomcat management endpoints from a browser, HTTP tool, pipeline, or network other than the server itself. Multiple mechanisms exist:

| Component | Purpose | Risk Surface |
|---|---|---|
| **Manager web application** | View status, deploy/undeploy/start/stop/reload apps; text API and JMX proxy by role | Direct ability to affect WARs/Contexts and runtime |
| **Host Manager web application** | Manage virtual hosts in the Engine by role | Alters application serving availability by Host |
| **JMX/RMI or monitoring agent** | Retrieve/control MBeans and metrics, depending on endpoint | Can be very powerful; not a Manager URL |
| **SSH/RDP/terminal on server** | Manage OS files, services, and processes | OS privileges; requires separate IAM, network policy, and audit |
| **CI/CD deployment API** | Calls text Manager API or external deployment platform | Service account can deploy code into the container |

This lesson focuses on the **HTTP management web applications** bundled with some Tomcat distributions. These applications typically have context paths:

~~~text
/manager
/host-manager
~~~

They are not a mandatory part of the Servlet specification and are not necessarily installed in every image or distribution. If remote administration is unnecessary, **not installing or undeploying/not deploying** these management webapps per organizational procedure reduces the attack surface far more effectively than hiding links on a homepage.

### 2.1. Application Management vs. OS Administration

An account with `manager-script` is not inherently a Windows/Linux account with server admin privileges. Conversely, if a user can deploy a WAR containing arbitrary code, that code can run with the privileges of the **Tomcat process**. Therefore, deployment rights are sensitive privileges and must be protected on par with the ability to deploy code into the runtime environment.

Restricting the OS permissions of the Tomcat service user, read access to secrets/keystores, outbound network connections, and file write permissions limits blast radius if the management channel is abused. Tomcat's role system **does not replace** OS and container platform hardening.

### 2.2. Simultaneous Defense Layers

~~~mermaid
flowchart TD
    U[Administrator or CI/CD] --> ID[Identity and approval]
    ID --> N[VPN / private network / bastion]
    N --> F[Firewall + management listener policy]
    F --> TLS[HTTPS with certificate validation]
    TLS --> V[Context remote address restriction]
    V --> R[Tomcat Realm authentication]
    R --> P[Manager / Host Manager role check]
    P --> A[Authorized management action]
    A --> LOG[Audit logs + change records]
~~~

This diagram illustrates recommended control layers. Depending on architecture, some layers may reside at a VPN gateway or reverse proxy, but that must be proven by trust boundaries and actual configuration. **No layer should be omitted simply because another layer appears to be working.**

## 3. Manager Interfaces and Their Corresponding Roles

Tomcat Manager provides multiple interfaces for different audiences. **The role determines which interface may be used**, not merely "whether someone can log into Manager."

| Role | Typical Privileges / Interface | Should Be Granted To |
|---|---|---|
| `manager-gui` | HTML Manager interface and status pages accessible from GUI | Operators using a browser under approved procedures |
| `manager-script` | Text-based Manager API, deploy/undeploy, and script actions | Approved CI/CD service accounts |
| `manager-jmx` | Manager's JMX proxy over HTTP | Specialized JMX admin tools; highly sensitive privilege |
| `manager-status` | Server status page/API within supported scope | Monitoring accounts needing read-only observation |

Do not interpret `manager-status` as "view everything" or `manager-jmx` as "read-only metrics." JMX proxy can permit actions beyond read-only depending on the MBean and operation invoked. `manager-script` can alter deployments and must likewise be treated as high privilege.

### 3.1. Representative Paths

| Interface | Example URL (if installed at default path) | Role |
|---|---|---|
| HTML Manager | `/manager/html` | `manager-gui` |
| Text Manager | `/manager/text/list` | `manager-script` |
| JMX proxy | `/manager/jmxproxy/` and corresponding query | `manager-jmx` |
| Server status | `/manager/status` or `/manager/status/all` per interface | `manager-status` or a role with status privilege |

These URLs are examples of **interfaces**, not an exhaustive list of all endpoints/actions. Tomcat may apply combined role rules on certain paths; check documentation for your exact version to confirm capabilities. Context paths can also be customized per deployment. Before using an API in practice, verify the endpoints and privilege requirements of the running version.

### 3.2. Why Separate `manager-gui` from `manager-script`?

The Tomcat Manager HTML interface has **CSRF** mitigation mechanisms for state-changing actions. By contrast, **the text API and JMX proxy generally lack HTML-style CSRF protection** because they are designed for scripts and machine clients. If **the same browser-used account** holds both `manager-gui` and `manager-script` or `manager-jmx`, a malicious request could attempt to exploit the unprotected text/JMX interface while the browser holds an active HTTP authentication/session.

Accordingly, Tomcat documentation recommends **not granting `manager-script` or `manager-jmx` to users who hold `manager-gui`**. Account separation is a **critical security boundary**, not merely role organization for easier auditing.

Organizational example:

~~~text
human-ops-gui     -> manager-gui
ci-deployer       -> manager-script
metric-observer   -> manager-status
controlled-jmx    -> manager-jmx (only when clearly needed)
~~~

Do not combine `manager-gui,manager-script,manager-jmx` into a single "all-in-one admin" account for convenience.

## 4. Host Manager: `admin-gui` and `admin-script`

**Host Manager** differs from Manager:

- Manager administers web applications/Contexts within its configured scope.
- Host Manager administers **virtual hosts** (Host) within the Engine and can alter request-serving topology.

Two common roles:

| Role | Interface | Risks to Consider |
|---|---|---|
| `admin-gui` | HTML Host Manager | Users can manage Hosts within allowed scope |
| `admin-script` | Text Host Manager API | Automation can add/remove/modify Hosts; high impact |

Example URLs:

~~~text
/host-manager/html
/host-manager/text/list
~~~

You should also **separate GUI accounts from script accounts** to avoid CSRF bridges and simplify auditing. In most WAR-deploying CI/CD pipelines, Host Manager roles are **not needed**: the pipeline only needs `manager-script` scoped to the planned Tomcat/Host. Do not grant `admin-script` just because a pipeline encounters an application deploy error.

Having Host Manager privileges also does not mean the container can modify DNS records, firewalls, external certificates, or reverse proxy routes. A Host is a component inside Tomcat's structure; external networking and routing still require separate administration.

## 5. Authentication Sources: Realm and UserDatabase

Manager and Host Manager typically rely on **Tomcat Realms** to verify accounts and retrieve roles. A default installation may use `UserDatabaseRealm` or another Realm configured at Engine/Host/Context level.

| Component | Role |
|---|---|
| `tomcat-users.xml` | Users, roles, and mappings per corresponding user database config |
| `UserDatabase` resource | Supplies the account store for `UserDatabaseRealm` |
| `UserDatabaseRealm` | Authenticates users and returns roles via the user database resource |
| `JNDIRealm` / `DataSourceRealm` / other Realms | Can integrate external identity stores per policy |
| `CredentialHandler` | Verifies credentials using the configured algorithm/format |
| Manager application security constraints | Uses roles to decide which interfaces a user may call |

**Important:** declaring a user in `tomcat-users.xml` only takes effect if the active Realm actually reads that user store. If the application runs in a Context/Host with a different Realm, this XML file may not be the authentication source for the request.

### 5.1. Sample `tomcat-users.xml` for Lab Environments Only

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<tomcat-users>
    <role rolename="manager-gui" />
    <role rolename="manager-script" />
    <role rolename="manager-status" />

    <user username="lab-operator"
          password="REPLACE_IN_ISOLATED_LAB"
          roles="manager-gui" />

    <user username="lab-deployer"
          password="REPLACE_IN_ISOLATED_LAB"
          roles="manager-script" />

    <user username="lab-monitor"
          password="REPLACE_IN_ISOLATED_LAB"
          roles="manager-status" />
</tomcat-users>
~~~

**This is not a production configuration.** Illustrative passwords are placeholders; never create these accounts on live systems. With the corresponding Realm/credential handler, passwords should be stored in a supported hashed form meeting organizational policy; configurations need proper file permissions, rotation, auditing, and revocation mechanisms. High-privilege admin accounts must not share passwords or reuse personal accounts.

### 5.2. Roles Are Not Arbitrary User Groups

`manager-script`, `manager-gui`, `manager-jmx`, `manager-status`, `admin-gui`, and `admin-script` are the role names recognized by the management webapps. Business roles such as `ORDER_ADMIN` from an orders application **do not automatically grant** access to Manager. Prevent uncontrolled IAM group syncs or role mappings from accidentally granting Tomcat admin privileges to business accounts.

### 5.3. Placing the Realm at Engine, Host, or Context Level

A Realm at a higher level can be inherited by child components when no dedicated Realm is configured. You can separate administrative authentication sources from business applications using appropriate Realms or topologies.

- **Engine-level Realm:** multiple Hosts/Contexts may share it; changes have broad impact.
- **Host-level Realm:** scoped to a Host in Tomcat's structure.
- **Context-level Realm:** allows a single application to use its own Realm when configured.

Do not assume every account in a Realm works in every application: each webapp's deployment descriptor still controls roles/constraints. However, **misplaced Realm scope** can make administrative privileges broader than intended.

### 5.4. Do Not Treat `tomcat-users.xml` as a Secret Manager

The account configuration file is part of Tomcat's operational configuration. Never store plaintext passwords in repositories or bundle the file into WARs or public artifacts. Environments with IAM/LDAP/credential stores generally require account lifecycle management, MFA at the access layer, and password/rotation policies independent of deployment.

Maintain records of: who requested the account, who approved it, which roles, which IP/network sources, validity dates, and revocation procedures.

## 6. Designing Accounts with Least Privilege

An easy-to-operate separation scheme:

| Subject | Account | Required Role | Access Channel | Scope |
|---|---|---|---|---|
| Operator checking GUI | Individual user account | `manager-gui` | VPN + HTTPS + gateway MFA | Assigned Tomcat instances |
| Application deploy pipeline | Dedicated service account | `manager-script` | Private CI runner + HTTPS/mTLS | Controlled deploy endpoint |
| Read-only monitoring | Observer account | `manager-status` if needed | Monitoring subnet; dedicated metrics preferred where suitable | Status, no deploy |
| JMX administration | Dedicated account | `manager-jmx` only when truly needed | Dedicated admin channel, detailed logging | Approved MBeans |
| Virtual host operator | Individual human account | `admin-gui` | Bastion/VPN + HTTPS | Host Manager per permission |
| Host automation | Dedicated service account | `admin-script` only when managing Hosts | Network-restricted CI/IaC runner | Host-management API |

MFA is typically enforced at the VPN/SSO/proxy or IdP; **do not assume** Tomcat Manager BASIC authentication natively includes MFA. If policy requires MFA for human operators, an actual MFA enforcement layer or verified integrated auth mechanism must exist.

### 6.1. Service Accounts Are Not Regular User Accounts

A service account needs:

- An accountable owner/team, with no shared human identities.
- Only the minimum role needed for the approved task.
- Credentials stored in a CI secret store, never hardcoded in scripts or passed in URLs.
- Tested rotation and revocation.
- Access restricted by runner/network source and TTL if supported by infrastructure.
- Auditing distinguishing pipeline, application, environment, and release ID.

If a script only needs status, do not grant `manager-script`. If a pipeline only deploys one app on a Host, do not grant `admin-script`.

### 6.2. Environment Separation

Never share accounts/credentials across dev, staging, and production. A credential leaked in a test environment must never unlock production deployment rights. Each environment should have distinct network boundaries, Realms/credential stores, and privilege levels commensurate with risk.

### 6.3. Privilege Approval and "Emergency" Access

Break-glass accounts may be necessary for incident response, but should:

- Be protected by a secret vault and two-person approval where appropriate.
- Have access logs, limited validity duration, and rotation after the event.
- Never be used for routine daily deployments.
- Have a revocation runbook, accountable owner verification, and post-incident review.

Do not create an unaudited "permanent superuser" simply to avoid dealing with roles.

## 7. Restricting Access Sources with IP and CIDR

Role authorization answers **"what is the user allowed to do?"**; source address restriction answers **"from which connections/networks can requests reach the admin interface?"**. Someone holding valid credentials but connecting from the public Internet must not be allowed to reach Manager if policy permits only VPN or admin subnets.

Tomcat supports request address control Valves:

- `org.apache.catalina.valves.RemoteCIDRValve`: CIDR-based list of addresses/subnets.
- `org.apache.catalina.valves.RemoteAddrValve`: regular expression matching the address seen from the request.

They can be configured at Context level to restrict only Manager or Host Manager, rather than accidentally applying to every WAR.

### 7.1. `RemoteCIDRValve` Example for Manager

Suppose a lab environment allows these sources:

- IPv4 loopback: `127.0.0.0/8`.
- IPv6 loopback: `::1/128`.
- One management workstation represented by documentation IP: `198.51.100.10/32`.

In **the Manager application's Context descriptor**:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<Context>
    <Valve className="org.apache.catalina.valves.RemoteCIDRValve"
           allow="127.0.0.0/8,::1/128,198.51.100.10/32" />
</Context>
~~~

`198.51.100.10` belongs to a documentation example range, **not a real operational address**. Replace it with approved addresses/VPN egress CIDRs. Networks absent from the allowlist are rejected by the Valve; Realm/role checks still apply to requests from allowed networks.

Place the Valve in Manager's own Context, such as an organization-managed descriptor at:

~~~text
$CATALINA_BASE/conf/Catalina/localhost/manager.xml
~~~

The path above is the default form for Engine `Catalina`/Host `localhost`; actual Host or Engine names may differ. External Context descriptors must follow Tomcat deployment rules; verify `docBase`/`appBase` and avoid accidentally creating duplicate deployments of Manager. Do not blindly copy an example descriptor onto a server that already has an external descriptor with other Resources/Valves: policies must be **merged** carefully.

### 7.2. Restricting Host Manager Separately

Host Manager is a separate Context. If installed, apply separate restrictions for Host Manager:

~~~xml
<Context>
    <Valve className="org.apache.catalina.valves.RemoteCIDRValve"
           allow="127.0.0.0/8,::1/128,198.51.100.20/32" />
</Context>
~~~

The descriptor usually lives at the corresponding path:

~~~text
$CATALINA_BASE/conf/Catalina/localhost/host-manager.xml
~~~

Allowed accounts and sources for Host Manager should be narrower than or equal to its high privilege level. **Restricting Manager IPs does not automatically protect Host Manager**; check both Contexts and every other deployed admin endpoint individually.

### 7.3. `RemoteAddrValve` Using Regular Expressions

If policy requires pattern matching instead of CIDR:

~~~xml
<Context>
    <Valve className="org.apache.catalina.valves.RemoteAddrValve"
           allow="127\.\d+\.\d+\.\d+|::1" />
</Context>
~~~

This example prioritizes loopback only. For standard IPv4/IPv6 subnets, `RemoteCIDRValve` is generally clearer and less error-prone than regex. Verify Java regex behavior, IPv4-mapped IPv6 addresses, and the actual address format seen by Tomcat.

**Do not set overly broad allow regexes** like `.*`, do not rely on unanchored IP prefix string matches, and do not assume the source IP is always the workstation address when NAT/proxies sit in between.

### 7.4. At Which Level Should the Valve Be Placed?

| Location | Impact Scope | When to Consider |
|---|---|---|
| Manager Context | `/manager` | Restricting only the Manager webapp |
| Host Manager Context | `/host-manager` | Restricting only Host Manager |
| Host | All Contexts under Host | When the Host is dedicated entirely to administration |
| Engine | Multiple Hosts | Only when policy genuinely applies Engine-wide |

Applying a deny-by-default Valve to a shared Host containing both public APIs and Manager can accidentally block business application users. **Apply policy at the right scope** rather than assuming "higher is safer."

### 7.5. Blocking at the Network Layer Before Reaching the Valve

A Valve only runs after a request reaches Tomcat; it does not replace firewalls, security groups, or ingress policies. Stronger defense includes:

1. Never publishing management ports to the public Internet.
2. Allowing only approved VPN/bastion/CI runner subnets.
3. Using a reverse proxy with authentication/MFA or mTLS where appropriate.
4. Finally, having the Context Valve check the source seen by Tomcat.

These layers can coexist without opening an extra public admin port.

## 8. How Does a Reverse Proxy Change the "Source Address"?

This is a common reason IP allowlist rules appear to fail:

~~~mermaid
flowchart LR
    W[Admin workstation 198.51.100.10]
    W --> VPN[VPN / trusted proxy 10.0.0.5]
    VPN --> TC[Tomcat Manager]
    TC --> V[RemoteCIDRValve]
~~~

When a proxy establishes the TCP connection to Tomcat, the peer address initially seen by Tomcat is normally **the proxy's IP**, not the workstation's IP. Consequently:

- Allowing only `198.51.100.10/32` without proper forwarded-source validation can block requests arriving via the proxy.
- Allowing the entire `10.0.0.0/8` range as a "quick fix" may permit any other source sharing that infrastructure network through the IP layer, depending on topology.
- Unconditionally trusting `X-Forwarded-For` from clients allows attackers to attempt source IP spoofing.

### 8.1. `RemoteIpValve` and Forwarded Headers

Tomcat provides `RemoteIpValve` to process certain forwarded headers from **trusted proxies**. It can rewrite the remote address presented to downstream components, depending on Valve placement and configuration.

Illustrative Host-level example in an **environment with a single trusted proxy**:

~~~xml
<Valve className="org.apache.catalina.valves.RemoteIpValve"
       remoteIpHeader="x-forwarded-for"
       protocolHeader="x-forwarded-proto"
       internalProxies="10\.0\.0\.5" />
~~~

Addresses/regexes are illustrative. In practice, you must determine the complete list of internal/trusted proxies, hop chains, how proxies overwrite or strip client-supplied headers, and Valve execution order.

**Principle:** only trust source addresses derived from forwarded headers when **Tomcat accepts requests exclusively from trusted proxies**, proxies sanitize/control headers, and the network blocks direct client connections to the backend. Otherwise, allowlists based on forged headers can be bypassed.

### 8.2. Valve Order and Trust Layers

`RemoteCIDRValve` evaluates the address presented on the request **at the moment it executes**. If `RemoteIpValve` has already resolved the client IP and runs earlier in the appropriate pipeline, it can change the address checked against the CIDR list. Otherwise, the IP check may see the proxy peer.

Do not assume placing Valves at Engine/Host/Context yields identical results. Test actual execution order and observe `request.getRemoteAddr()` in staging. Behavior can differ behind multiple proxies or service meshes.

### 8.3. Minimal Threat Model Matrix

| Entry Path | Recommended Controls |
|---|---|
| Admin laptop via VPN | VPN/SSO with MFA, allow admin subnet only, HTTPS to endpoint |
| CI runner in private network | `manager-script` service account, fixed egress IP, TLS/mTLS, audit |
| Management reverse proxy | Only proxy can reach backend; proxy sanitizes forwarded identity/IP headers |
| Public Internet to Connector | Do not route `/manager` or `/host-manager`; better yet, do not deploy these webapps |
| Loopback SSH tunnel | Block external listener, controlled SSH account, allow loopback at Context |

Blocking `/manager` only on the proxy **is not enough** if clients still have a direct TCP path to the Tomcat backend and the webapp remains deployed. Test for bypass paths and verify firewalls.

## 9. Designing Administrative Paths via VPN, Bastion, or SSH Tunnel

### 9.1. Recommended Model

~~~mermaid
flowchart TD
    O[Human operator]
    O --> MFA[SSO / VPN with MFA]
    MFA --> B[Bastion or management gateway]
    B --> F[Private firewall]
    F --> T[Tomcat Manager on private interface]
    C[Approved CI runner] --> F
    T --> R[Realm + Manager role]
    R --> L[Audit + release records]
~~~

Using a **separate management plane** isolates admin endpoints from public application traffic. Do not serve admin endpoints as convenient paths on the application's public domain.

### 9.2. SSH Local Port Forwarding (Lab)

With valid SSH access and Tomcat allowing only loopback access on the host:

~~~bash
ssh -N -L 18443:127.0.0.1:8443 ops@bastion.example.test
~~~

This opens a local tunnel from workstation port `18443` to `127.0.0.1:8443` **on the SSH termination host**. That only works if the target Tomcat or proxy runs on `bastion.example.test`; if the bastion is a separate jump box, replace the destination with the backend's private hostname/IP reachable from the bastion.

Accessing an HTTPS endpoint over a tunnel can trigger certificate hostname errors if the certificate was issued for a management hostname while the URL uses `localhost`. **Do not disable certificate validation in production**. Configure access methods that preserve the proper hostname/SNI or appropriate truststore and tunnel to genuinely verify the server.

Port forwarding restricts the network path but **does not replace** Realm roles/passwords. SSH credentials must be protected and accounts with port-forwarding rights audited.

### 9.3. Note on Connector Bind Address

Tomcat Connectors support an `address` attribute to bind the socket to a specific interface, e.g., loopback in test environments:

~~~xml
<Connector address="127.0.0.1"
           port="8443"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           SSLEnabled="true">
    <!-- SSLHostConfig / Certificate must be fully configured. -->
</Connector>
~~~

This is an **abbreviated sample** and is insufficient for an HTTPS listener without certificates. More importantly: **Connectors are shared across Contexts in the Engine/Host**, so adding a loopback-bound Connector does not guarantee Manager is unreachable via **another public Connector** on the same Engine. Protect Contexts, Hosts, proxies, and firewalls; for strong isolation, use a **dedicated Tomcat instance for the management plane** or do not deploy Manager in public-facing instances.

### 9.4. TLS and mTLS

Administrative paths typically use HTTP Basic authentication or browser sessions. Never transmit credentials over cleartext HTTP. Use HTTPS with valid certificates, proper hostname/SNI, and modern TLS. When using mTLS at a proxy/gateway or Tomcat, verify both the client certificate and account mapping policy; do not confuse "client has a cert" with "authorized to deploy."

If TLS terminates at a proxy, secure the proxy→Tomcat hop according to your threat model, and never treat the `X-Forwarded-Proto` header as proof of identity authentication.

## 10. Layer-by-Layer Testing of Roles, Accounts, and Allowlists

Test at least four outcome categories:

1. **Client outside allowed networks** cannot reach the management endpoint (firewall) or is rejected by the Valve.
2. **Client on allowed network without credentials** receives a challenge or cannot view protected content.
3. **Client with valid credentials lacking the role** cannot use the interface.
4. **Client on allowed network with proper credentials and role** can use only the policy-allowed interface.

Test matrix:

| Source | Account | Endpoint | Expected Result |
|---|---|---|---|
| Public Internet | None | `/manager/html` | Unreachable or denied |
| Approved VPN | None | `/manager/html` | Prompted for authentication |
| Approved VPN | `lab-operator` / `manager-gui` | `/manager/html` | Can access GUI |
| Approved VPN | `lab-operator` / `manager-gui` | `/manager/text/list` | Denied text API access |
| Approved CI subnet | `lab-deployer` / `manager-script` | `/manager/text/list` | Can list applications |
| Approved CI subnet | `lab-deployer` / `manager-script` | `/host-manager/text/list` | Denied Host Manager access |
| Monitoring subnet | `lab-monitor` / `manager-status` | Status endpoint | Can view permitted info |
| Monitoring subnet | `lab-monitor` / `manager-status` | Text deploy endpoint | Denied |
| Source outside CIDR | Valid admin account | Any Manager endpoint | Blocked by network/Valve |

`lab-*` are example accounts, not real accounts. Exact HTTP status may be `401`, `403`, or a network-layer failure depending on the blocking point. When the HTML interface uses redirect/login flows, inspect both Location and WWW-Authenticate; do not rely solely on "HTTP 200 or not" to confirm permissions.

### 10.1. Using `curl` to Test Read-Only Endpoints

Testing the Text Manager API with a `manager-script` account in a lab:

~~~bash
curl --show-error --silent --user lab-deployer \
  "https://tomcat-admin.example.test/manager/text/list"
~~~

When passing only the username to `--user`, curl prompts interactively for the password; avoid putting passwords after `:` in commands saved to shell history. In automation tools, retrieve credentials from a secret store and pass them through an audited secure mechanism. Do not enable verbose tracing that leaks Authorization headers in CI logs.

On success, the text API typically returns output like:

~~~text
OK - Listed applications for virtual host [localhost]
/:running:0:ROOT
/orders:running:12:orders
~~~

These lines are **illustrative**; format and session counts depend on the Tomcat version and state. Do not hardcode text output parsing under invariant assumptions if deployment tooling must support multiple Tomcat versions.

### 10.2. Do Not Test GUI Permissions with Script Credentials

For `manager-gui` operators, log in via browser or a separate test flow. **Do not use the CI/CD account** to test GUI access, as this violates the separation between `manager-gui` and `manager-script`.

When using a browser, verify that Manager HTML enforces CSRF protection on state-changing actions; do not take an arbitrary GET/POST and treat it as a full simulation of the user workflow.

### 10.3. Avoid Running Destructive Operations in Tests

To verify roles, prefer status/list endpoints in a lab environment. Never invoke actions like deploy, undeploy, stop, delete, or modify Hosts directly in production just to prove an account has permissions. For write tests, use an isolated Tomcat instance and a dummy application.

## 11. Important Limitations of Manager Roles

Good administration design knows not only what roles exist, but **what they cannot restrict**.

### 11.1. `manager-script` Is Not Permission for One Specific WAR

`manager-script` grants access to the Text Manager API per the Manager application's policy. It **does not natively** express permissions like:

~~~text
CI account A may only deploy /orders
CI account B may only deploy /reports
~~~

If two WARs belong to the same Host and the same Manager can administer those Contexts, `manager-script` can have broader scope than a single application. Never claim "the pipeline can only deploy `/orders`" unless a component actually enforces path/operation restrictions.

When per-application isolation is needed, you can:

- Run sensitive workloads on separate Tomcat instances/Hosts with dedicated Manager endpoints.
- Use a deployment controller/platform with per-application authorization policies and auditing, rather than letting pipelines call arbitrary Manager actions directly.
- Scope CI runners, credentials, and approvals by environment.
- Test that direct paths to Manager are locked down when a gateway enforces per-app policy.

A proxy blocking a few action URLs does not automatically guarantee the entire Text/JMX/HTML capability set is restricted; policies must cover all HTTP methods, query parameters, and equivalent endpoints.

### 11.2. `manager-jmx` Is Not a Read-Only Monitoring Account

JMX proxy can allow invoking operations or modifying attributes depending on the MBean. Therefore, **do not grant `manager-jmx` just to read heap/threads** when a metrics API or `manager-status` already suffices. For genuine administrative JMX, separate networks, accounts, audits, and approved operation lists.

### 11.3. `manager-status` Still Needs Restriction

The status interface can disclose server version, configuration details, session/application statistics, or other operational metadata depending on the Tomcat release. Such data is useful to both operators and attackers. Do not make status pages public merely because they "cannot deploy WARs."

If a public health check is needed, the application can expose a minimal health endpoint without exposing Manager. Health endpoints should return only required status; place sensitive metrics behind authentication/network policies.

### 11.4. Host Manager Privileges Can Cascade

Creating/deleting Hosts and modifying virtual host configuration can affect many applications; treat `admin-script` as an infrastructure-modifying privilege, not an add-on for ordinary WAR pipelines. Actual isolation at Engine/Host/instance level must be verified against the deployed Tomcat architecture.

## 12. Hardening Manager and Host Manager

### 12.1. Disable or Omit Unnecessary Interfaces

Ask: "If Manager is absent from production, does the pipeline have another way to deploy?" Many organizations use orchestration, immutable images, or rolling replacements and **do not need the Manager webapp** in production.

If unused:

1. Do not deploy Manager/Host Manager from the distribution into released runtime images.
2. Remove management endpoint routes from ingress and reverse proxies.
3. Verify `/manager` and `/host-manager` contexts no longer serve requests.
4. Keep needed admin/monitoring tools on separate channels with dedicated policies.

If used:

1. Enable only the required management apps/interfaces.
2. Restrict access at network, proxy, Context Valve, and Realm layers.
3. Keep no default/demo accounts or guessable passwords.
4. Separate GUI/script/JMX/Host Manager accounts.
5. Maintain Tomcat and dependency patches, and monitor failed logins.

Do not merely rename the context path from `/manager` to `/secret-manager` and consider it protected. Renaming URLs only reduces guessability; it is not access control.

### 12.2. Proper Version and Patch Level

Manager/Host Manager are applications within the Tomcat ecosystem. When vulnerabilities involving HTTP handling, deployment, or authentication are disclosed, review security advisories and upgrade to supported releases.

Do not assume taking Manager from another Tomcat branch lets you "patch just the UI" without affecting the runtime. Use vendor-supported distributions and versions; test in staging before upgrading production.

### 12.3. File and Keystore Permissions

The OS account running Tomcat needs only minimal permissions on:

- `conf/` and credential/user database files.
- TLS private keys/keystores.
- Logs, temp, work, `appBase`, and deployment directories.
- Secret directories or JNDI resources.

Do not run Tomcat as `root`/Administrator unless required. Do not grant arbitrary write permissions to executable code paths (JARs, WARs, shared libraries). If a remote admin account is compromised, OS permissions constrain part of the fallout.

### 12.4. Login Brute Force and MFA

Realms can support protections such as `LockOutRealm` depending on configuration, alongside:

- Rate limiting at the gateway/proxy.
- MFA on human operator access paths.
- Alerts on bursts of incorrect passwords.
- Credential revocation and reset procedures.
- Evaluation of lockout DoS risk: attackers may try to lock out operator accounts.

Tomcat Manager supports only what is configured in the auth layer; **do not treat a password-protected HTML interface as satisfying MFA**.

### 12.5. HTTP and Session Layers

GUI administration may use HTTP authentication, cookies, or sessions depending on configuration. Apply:

- End-to-end HTTPS or properly secured connection segments.
- `Secure`, `HttpOnly`, `SameSite` cookie attributes per flow if admin cookies exist.
- GUI CSRF controls and strictly never mix script/JMX roles into browser accounts.
- HSTS when domains and subdomains meet HTTPS policy.
- Prevent caching sensitive responses in shared proxies/browsers per config.
- Never log Authorization headers, passwords, cookies, or tokens in access logs.

If a reverse proxy performs SSO, verify that Tomcat Manager **genuinely accepts** the authenticated principal via a trusted mechanism; simply adding an `X-User` header does not automatically integrate with a Realm. Proxy authentication and Tomcat's Realm remain independent unless an appropriate connector/Valve/authenticator is configured.

## 13. Logging, Auditing, and Observability

Any deployment-modifying action from Manager should be tied to **who**, **from where**, **when**, **which endpoint**, **what result**, and **which release**.

| Recommended Field | Illustrative Example | Purpose |
|---|---|---|
| UTC Timestamp | `2026-11-28T10:00:00Z` | Investigation and cross-system correlation |
| Request ID / trace ID | `mgmt-a92d` | Correlate proxy, Tomcat, and CI |
| Principal / service account | `ci-deployer` | Accountability |
| Trusted source IP | `198.51.100.10` | Verify network policy |
| HTTP method + endpoint pattern | `GET /manager/text/list` | Classify read vs. action |
| Outcome | `SUCCESS`, `DENIED`, `AUTH_FAILURE` | Alerting |
| Target app/Host | `/orders` | Identify blast radius |
| CI build/release identifier | `release-2026.11` | Artifact traceability |

Do not log sensitive values such as passwords, HTTP Authorization headers, session IDs, or private keys. Restrict log read permissions, set retention periods, and forward logs to a centralized system.

### 13.1. `AccessLogValve`

Tomcat has `AccessLogValve` to record request metadata. Illustrative example placed inside a dedicated management Host:

~~~xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="management_access"
       suffix=".log"
       pattern="%a %u %t &quot;%r&quot; %s %D" />
~~~

This pattern uses `%a` (remote IP), `%u` (authenticated user if any), `%t` (timestamp), `%r` (request line), `%s` (status), and `%D` (duration) per Tomcat AccessLogValve formatting. Verify syntax against the running version.

**URL query note:** `%r` may include the request target and query string. Some management actions pass sensitive details in the query (e.g., path/config parameters). Do not log full request lines if URLs can carry secrets or sensitive data; design log patterns and redaction per actual policy.

### 13.2. Are Logs Alone Enough to Confirm a Deploy?

An access log may show a Text API request returning HTTP 200, yet **that does not guarantee** application-level deployment success. The Text Manager API can return an error message body or `FAIL` result even though transport succeeded. Combine:

1. Response body/status from the Manager action.
2. Context/Host deploy logs.
3. Deployed artifact version/checksum.
4. Application health/readiness.
5. Audit records from CI/CD.

Do not allow pipelines to mark a release "successful" solely because a Manager URL returned HTTP status 200 if the API body indicates the operation failed.

### 13.3. Meaningful Alerts

Alert on:

- Multiple authentication failures from one source or on one account.
- Successful logins from previously unapproved networks.
- `manager-script` accounts used outside expected hours/pipelines.
- Deploy/undeploy/stop endpoints called without a change request.
- Modifications to roles or user lists.
- Unexpected appearance of Manager/Host Manager on an instance where it is disallowed.
- Changes to source IP allowlists or trusted proxy settings.

Establish baselines to reduce false positives when legitimate monitoring frequently queries status.

## 14. Account and Credential Lifecycle Management

### 14.1. Provisioning Access

Every new account needs:

1. A clear owner and purpose.
2. Allowed environments and instances.
3. Least-privilege role after risk review (GUI/script/JMX/Host).
4. Source IP/network and access method.
5. Credential store, MFA/approval, and expiration or review date.
6. Testing confirming allowed endpoints work and interfaces outside the role are denied.

### 14.2. Revoking Access

When personnel leave, CI runners are replaced, or credentials are suspected compromised:

- Disable/remove the account or role in the identity store **actually used by the Realm**.
- Rotate secrets/credentials and update the CI secret store safely.
- Revoke VPN/bastion/SSH access, certificates, and SSO sessions as needed.
- Check caches/Realm reloads, HTTP authentication, and existing sessions/connections: **do not assume editing a user file immediately terminates all active sessions**.
- Verify a request using the old credentials fails.
- Audit deployments and Host changes during the suspected window.

### 14.3. Migrating to Hashed Passwords

When using password-based Realms, configure a `CredentialHandler` and supported hashed password storage format to avoid plaintext. Algorithms and parameters (cost, salt, iterations) must fit policy/JDK and auth load; do not invent custom hash functions.

Do not copy sample hashes from documentation into live environments. Generate unique credentials, manage rotation, and test the entire flow with the active Realm.

### 14.4. Inconsistent Account Config Across Nodes?

When running multiple Tomcat nodes in a cluster, differing accounts/passwords/roles across nodes can cause random 401/403 responses depending on the load balancer. Manage configs from a single authoritative source or centralized identity backend, while keeping intentional per-environment/instance scoping.

This does not mean sharing one password across every node and environment. Use consistent IAM policy with separate secrets and verified rollout pipelines.

## 15. Troubleshooting: 401, 403, and Access Errors

### 15.1. Understanding HTTP Codes in an Admin Context

| Symptom | Common Interpretation | First Check |
|---|---|---|
| TCP connection refused/timed out | Firewall, route, listener/Connector closed, VPN unreachable | Host/IP/port, network policy, Connector bind |
| TLS handshake/certificate error | SNI, hostname, chain, expired certificate, incompatible client TLS | Certificate validation, TLS logs, correct endpoint |
| `401 Unauthorized` and `WWW-Authenticate` | Missing credentials or authentication failed | Which Realm, account, password, auth scheme |
| `403 Forbidden` | Missing role or denied by Valve/network policy | Role mapping, source IP, `RemoteCIDRValve` logs |
| `404 Not Found` | Manager not deployed, wrong context path, or proxy not routing | Deployed Context list, proxy route |
| `405 Method Not Allowed` | Wrong HTTP method called | API docs for exact Tomcat version |
| HTTP 200 but text body `FAIL` | Text Manager API reports application-level operation failure | Response content and deploy logs |
| GUI works but Text API gives 403 | Account only has `manager-gui` | Separate script account per design |
| Text API works but GUI gives 403 | Account only has `manager-script` | Use dedicated account for GUI |
| Works over VPN, fails through proxy | Visible IP is proxy or header trust chain is wrong | `RemoteIpValve`, `RemoteCIDRValve`, and firewall |
| Only one node denies access | Realm, credentials, Valve, or deployment differs on that node | Compare configs and logs per instance |

HTTP 403 **does not prove** which specific layer blocked the request. Proxies, Tomcat Valves, and Manager's `security-constraint` can all produce similar results. Determine whether the request reached Tomcat and which component generated the response.

### 15.2. Step-by-Step Safe Troubleshooting

1. **Use an authorized path:** public IP, VPN, bastion, or CI runner? Do not test by bypassing policy.
2. **Verify hostname/port/TLS:** certificate verified, request hits the intended virtual Host.
3. **Check firewall/proxy first:** did the request reach the right Tomcat instance?
4. **Determine actual source IP:** does Tomcat see the peer or client IP after `RemoteIpValve`?
5. **Confirm Manager/Host Manager is deployed:** avoid misdiagnosing 404 as a bad password.
6. **Identify effective Realm:** `UserDatabaseRealm` or another identity source?
7. **Check role and interface:** GUI, script, JMX, or Host Manager.
8. **Inspect logs:** HTTP status, Tomcat Manager response body, Authenticator/Realm errors, and proxy deny logs.
9. **Change one layer at a time in staging:** do not change passwords, roles, VPN, and allowlists simultaneously.
10. **Regression test:** prove authorized access works at the intended level and unauthorized access stays blocked.

Do not "solve 403" by granting every management role. That can turn a minor config bug into arbitrary code deployment or broad JMX privileges.

### 15.3. Case Study: CI Deploy Receives 403 After Moving Behind a Reverse Proxy

Context:

~~~text
CI runner 10.44.1.9
       |
       v
Management proxy 10.44.0.5
       |
       v
Tomcat /manager
~~~

Previously CI called Tomcat directly and `RemoteCIDRValve` allowed `10.44.1.9/32`. After introducing the proxy, Tomcat sees `10.44.0.5` as the peer, so the Valve no longer matches.

The fix **is not** automatically allowing all of `10.0.0.0/8`. Instead:

- Confirm the proxy is a managed source and the backend only accepts traffic from the proxy.
- Choose a source-control policy at proxy and backend; if resolving client IP via `RemoteIpValve`, explicitly configure trusted proxies and test header spoofing.
- Keep the `manager-script` account dedicated to CI.
- Re-test that requests from unapproved IPs are still denied.

### 15.4. Case Study: `manager-script` Added to a GUI Account for "Convenience"

An operator holding `manager-gui` later adds `manager-script` to call the Text API from a browser test. Although it works, this combination creates risk because the text API lacks HTML-style CSRF protection.

Remediation:

1. Remove `manager-script` from the browser-used account.
2. Create a `manager-script` service account for controlled clients/automation.
3. Restrict the service account by source network and store its secret outside browser profiles.
4. Test that the GUI account is denied at the text API and the script account cannot access the GUI.
5. Review access logs covering the period when the account held overlapping roles.

### 15.5. Case Study: `manager-status` Account Used to View Sensitive Details

Monitoring has the `manager-status` role and the status URL is publicly routed by a proxy. Even though it cannot deploy WARs, status data can aid attacker reconnaissance. Restrict monitoring endpoints to a private subnet, do not expose publicly, consider exporting metrics via an agent with dedicated policy, and review which fields are actually needed.

### 15.6. Case Study: Password Reset Yet Old Credentials Still Seem to Work

Possible causes:

- Edited `tomcat-users.xml` while the effective Realm reads another LDAP/DataSource.
- `UserDatabase` did not reload immediately or credential/session caching exists.
- Browser/curl is reusing cached authentication details.
- Requests are hitting a node whose configuration has not been updated.
- A reverse proxy enforces authentication independently of Tomcat.

Investigate by identifying the **exact Realm and node handling requests**, rather than relaxing file permissions or restarting the entire cluster before knowing the source of truth.

## 16. Runbook When Admin Credentials Are Suspected Compromised

A compromised account with `manager-script` or `admin-script` can be a critical security incident. Response requires coordination across IAM, security, operations, and release engineering:

1. **Scope:** identify the account, Realm, Host/instance scope, and suspected exposure window.
2. **Contain access:** revoke/disable the account at the effective identity source, tighten network controls, and reduce management endpoint exposure; ensure a safe emergency channel remains for operations.
3. **Rotate secrets:** replace affected credentials, certificates, or tokens; avoid recording new secrets in logs/tickets.
4. **Determine actions taken:** review Text Manager/Host Manager/JMX requests, deployment history, and system logs.
5. **Verify artifacts:** compare WAR checksums/versions and Host/Context configurations against approved releases.
6. **Check for persistence:** unexpected webapps, new accounts, JARs in `lib`, altered Valves/Realms/Connectors, and unfamiliar background tasks within investigation scope.
7. **Restore trust:** redeploy from verified artifacts, apply patches, restart instances if needed, and follow incident response procedures.
8. **Monitor:** heighten auditing on admin channels, watch for anomalous activity, and verify old credentials no longer work.
9. **Postmortem:** remediate gaps in least privilege, IP restrictions, secret storage, or auditing; add regression tests to workflows.

Do not simply change the password and close the incident if the credential had deployment privileges. Verify whether running applications or configurations were altered.

## 17. Practice Exercises

These exercises are for an **isolated Tomcat lab** with dummy accounts, never production Manager/Host Manager. The goal is understanding how control layers work, not exploiting administrative endpoints.

### Exercise 1: Manager Role Matrix

Create three accounts with separate roles `manager-gui`, `manager-script`, and `manager-status` in the lab user database. For each account, test:

~~~text
GET /manager/html
GET /manager/text/list
GET /manager/status
~~~

Tabulate HTTP responses, response bodies, and role-check outcomes. Explain why both GUI and script should not be granted to one account. Do not perform deploy/undeploy in this first exercise.

### Exercise 2: Separating Host Manager

In a lab with Host Manager, create **separate** `admin-gui` and `admin-script` accounts. Confirm that Manager's `manager-script` account is not automatically authorized to call the Host Manager API. Analyze the risk if a WAR deployment pipeline is also given Host management privileges.

### Exercise 3: `RemoteCIDRValve` Allowlist

Place `RemoteCIDRValve` only inside the Manager Context, allowing loopback and one lab source. Test:

- Request from an allowed source, no credentials.
- Request from an allowed source, credentials with the right role.
- Request from a disallowed source, even with valid credentials.
- Whether a business WAR on the same Host is affected.

Conclude the Valve's **scope** from actual observations. Do not modify Host/Engine if policy applies only to the Manager Context.

### Exercise 4: Proxy and Source IP

Place a lab reverse proxy in front of Manager. Check the IP Tomcat logs in its access log and compare it with the workstation IP. Then configure controlled trusted-proxy handling and test a request with a forged forwarded header **strictly in the lab** to demonstrate why proxies must sanitize headers and backends must block direct entry.

### Exercise 5: Separating Human and Machine Accounts

Simulate a release pipeline using only `/manager/text/list` and an operator using `/manager/html`. Each side has its own account, role, IP source, and secret lifecycle. Describe how to revoke the pipeline account without locking out the human operator, and vice versa.

### Exercise 6: Credential Rotation Drill

In the lab, rotate the `manager-script` account's credentials; verify the old credentials are no longer accepted on all intended nodes. Record propagation latency and differences between file-based Realms and external identity stores. Verify logs contain no passwords.

### Exercise 7: Review an Insecure Architecture

Given the topology:

~~~text
Internet -> public Tomcat:8080
                |-- /orders
                |-- /manager
                |-- /host-manager

Account ops-all:
    manager-gui, manager-script, manager-jmx,
    admin-gui, admin-script
~~~

Propose an improved architecture: whether Manager should be public, how accounts should be separated, how to block untrusted networks, and how to test permissions. Evaluate whether merely changing the context path or increasing password length is sufficient.

## 18. Practical Deployment Checklist

- [ ] Remote administration has a clear business justification; unused Manager/Host Manager are not deployed.
- [ ] Exact administrative Contexts deployed on each instance are confirmed.
- [ ] Connections are permitted only from approved VPN/bastion/CI/monitoring networks.
- [ ] Firewalls and proxies prevent public clients from connecting directly to the backend.
- [ ] Manager and Host Manager Contexts have separate IP/CIDR allowlists when needed.
- [ ] `RemoteCIDRValve`/`RemoteAddrValve` is configured on the exact Context without accidentally blocking the whole Host.
- [ ] When using a proxy, `getRemoteAddr()`, `RemoteIpValve`, and Valve ordering are verified for the environment.
- [ ] Proxies strip/overwrite untrusted forwarded headers; client-crafted IP headers are never trusted.
- [ ] Valid HTTPS is used, with certificate, DNS/SNI, and renewal checks.
- [ ] Credentials are never sent over HTTP; certificate verification is never disabled in production.
- [ ] The active Realm is accurately identified; account stores, `CredentialHandler`, and secret storage are protected.
- [ ] Human GUI accounts lack `manager-script`/`manager-jmx`.
- [ ] Host Manager GUI/script accounts are separated.
- [ ] Monitoring accounts have no deploy privileges; CI accounts lack Host Manager privileges unless required.
- [ ] Effective `manager-script` scope is verified; per-app deploy permissions are not claimed unless enforced.
- [ ] Each account has an owner, review period, and rotation/revocation runbook.
- [ ] MFA/SSO/VPN policies for human administrators are enforced at the appropriate layer.
- [ ] Logs capture principal/source/method/endpoint/result with redaction; credentials are never logged.
- [ ] CI deployments verify both API results and application health plus release checksums.
- [ ] Positive and negative paths are tested: outside CIDR, wrong password, missing role, wrong interface.
- [ ] OS privileges and Tomcat/Manager patches are regularly reviewed.
- [ ] A runbook exists for compromised credentials or unauthorized WARs/Hosts.

## 19. Key Reminders

**Tomcat remote administration is a high-privilege capability, not just a utility web page.** Manager and Host Manager have distinct interfaces with distinct roles: `manager-gui` for browsers, `manager-script` for the Text API, `manager-jmx` for JMX proxy, `manager-status` for status; `admin-gui` and `admin-script` for Host Manager. Because of CSRF risks on script-oriented APIs, **do not combine GUI accounts with script/JMX**.

**Roles do not replace source access restrictions.** Keep management endpoints on private networks or behind VPN/bastion, using firewalls/proxies and `RemoteCIDRValve`/`RemoteAddrValve` at the proper scope. With a reverse proxy, Tomcat may see the proxy IP instead of the user IP: trust client IPs from forwarded headers only when the trusted proxy chain and backend network are properly configured.

For production, the rule is **fewest accounts, fewest roles, fewest source IPs, fewest management endpoints**, with TLS, audit logs, rotation, negative permission testing, and a credential-compromise response plan. If web administration is unnecessary, **not deploying Manager/Host Manager** is the preferred choice.

## References

- [Apache Tomcat – Manager App HOW-TO](https://tomcat.apache.org/tomcat-11.0-doc/manager-howto.html): Manager roles, HTML/Text/JMX interfaces, accounts, and CSRF notes.
- [Apache Tomcat – Host Manager App HOW-TO](https://tomcat.apache.org/tomcat-11.0-doc/host-manager-howto.html): `admin-gui`/`admin-script` roles and virtual host management.
- [Apache Tomcat – Valve Component](https://tomcat.apache.org/tomcat-11.0-doc/config/valve.html): `RemoteAddrValve`, `RemoteCIDRValve`, `RemoteIpValve`, and `AccessLogValve`.
- [Apache Tomcat – Realm Configuration HOW-TO](https://tomcat.apache.org/tomcat-11.0-doc/realm-howto.html): Realms, identity/role sources, and `CredentialHandler`.
- [Apache Tomcat – Security Considerations](https://tomcat.apache.org/tomcat-11.0-doc/security-howto.html): Tomcat hardening, default application notes, and operational guidance.
- [Apache Tomcat – Context Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/context.html): Context descriptor scope, deployment, and inheritance.

Reference links use the Tomcat 11 branch. When operating Tomcat 9/10.1/11 or a customized distribution, consult **the exact documentation for the running version**, how Manager/Host Manager are deployed, the active Realm, and actual Valve/Connector attributes. All IPs, hostnames, accounts, passwords, and URLs in this lesson are learning examples, not configurations to apply verbatim in production.