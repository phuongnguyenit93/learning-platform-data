# Host and the Collection of Applications Belonging to a Virtual Host

## 1. What Is a Host in Tomcat's Architecture?

In Apache Tomcat, a `Host` is an application-layer virtual host. A `Host` represents a hostname or a group of domain names served by Tomcat. Each Host can contain multiple web applications (`Context`), each with its own context path, configuration, and deployment lifecycle.

For example, the same Tomcat can serve two domain names:

- `shop.example.com` containing the e-commerce storefront and store admin application.
- `api.example.com` containing APIs for mobile applications.

Both domains can point to the same IP address and enter the same Tomcat Connector. Tomcat uses the hostname information in the request to pick the corresponding `Host`, and then selects the application inside that Host.

`Host` in Tomcat is not the operating system's computer hostname, not a DNS server, and not a separate Tomcat process. It is a component in Catalina's container tree. Therefore, multiple Hosts can run inside the same JVM, sharing Connectors, heap memory, garbage collector, and some operational resources.

## 2. Position of Host in the Container Tree

An important portion of Tomcat's structure looks like this:

```text
Server
└── Service
    ├── Connector (HTTP/1.1, HTTPS, ...)
    └── Engine
        ├── Host: shop.example.com
        │   ├── Context: /             (ROOT application)
        │   ├── Context: /catalog
        │   └── Context: /admin
        └── Host: api.example.com
            ├── Context: /             (API ROOT)
            └── Context: /v1
                └── Wrapper (Servlet)
```

Each component has a different role:

| Component | Role |
|---|---|
| `Server` | Represents the Tomcat Server in one process; manages Services and top-level lifecycle. |
| `Service` | Connects one Engine with one or more Connectors. |
| `Connector` | Accepts network connections, decodes HTTP protocols, and creates requests to pass into Catalina. |
| `Engine` | Receives requests from Connectors and selects the matching Host. |
| `Host` | Represents a virtual host; manages web applications belonging to that hostname. |
| `Context` | Represents a web application, with its own context path, configuration, and classloader. |
| `Wrapper` | Represents a specific servlet inside an application. |

An Engine can contain multiple Hosts. A Host can contain multiple Contexts. A Context can contain multiple Wrappers corresponding to servlets declared or registered in the application. The same context path, such as `/`, can exist on two different Hosts because the domain name distinguishes the two application spaces.

## 3. How Does Tomcat Select a Host and Application?

With HTTP/1.1, the browser sends the domain name in the `Host` header. For example:

```http
GET /catalog/products?id=42 HTTP/1.1
Host: shop.example.com
Accept: application/json
```

Tomcat processes the request in the following general order:

1. The Connector accepts the TCP connection and parses the HTTP request.
2. Engine extracts the hostname from the request and finds a Host with a matching `name` or `Alias`.
3. Host finds the Context matching the path portion of the request. For example, `/catalog/products` belongs to Context `/catalog` if that Context is deployed.
4. Context uses servlet mapping configuration to choose a Wrapper to handle the remaining path, then invokes the corresponding servlet.

Routing diagram:

```text
Request: Host=shop.example.com, Path=/catalog/products
                         |
                         v
                    Connector
                         |
                         v
                       Engine
                         |
              Host shop.example.com
                         |
                Context /catalog
                         |
                Servlet mapping
                         |
                  ProductServlet
```

Host is selected by hostname; Context is selected by context path; servlet is selected by servlet mapping. These three steps answer three distinct questions. If the domain is right but the context path is wrong, the request can still enter the right Host yet return 404 because there is no matching application or resource.

In the example above, the request `https://shop.example.com/catalog/products` is routed to Host `shop.example.com`, Context `/catalog`, and then to the servlet whose mapping matches `/products`. If a Context has an empty context path, it is the ROOT application and handles paths starting directly from `/`.

## 4. Host Name, Alias, and defaultHost

A Host has a primary name declared via the `name` attribute. Multiple alternative names can be declared using `Alias` elements:

```xml
<Engine name="Catalina" defaultHost="shop.example.com">
    <Host name="shop.example.com" appBase="webapps-shop">
        <Alias>www.shop.example.com</Alias>
        <Alias>shop.example.net</Alias>
    </Host>
</Engine>
```

In this configuration, `shop.example.com`, `www.shop.example.com`, and `shop.example.net` are all routed to one Host. They can all access the Contexts deployed inside that Host.

The Engine's `defaultHost` attribute indicates the fallback Host. When a request does not match any configured Host name or Alias, Engine can route the request to the default Host. Therefore, `defaultHost` should be chosen deliberately. If the default Host contains a real website, requests with an unknown Host header might inadvertently display that website.

In production environments, dedicate the default Host to a rejection page or minimal application, while validating allowed domain names at the reverse proxy or application layer. Never rely solely on an unvalidated Host header for authentication, authorization, or tenant identification. The Host header is client-supplied and can be spoofed if the system does not validate it.

DNS and Host configuration are related but separate tasks:

- DNS must resolve public domain names to the IP of the server or load balancer.
- Tomcat must have a Host `name` or `Alias` matching the domain name sent in the request.
- If a reverse proxy is present, the proxy must forward or rewrite the Host header according to the designed routing model.

Creating a DNS record alone without configuring the corresponding Host in Tomcat can cause requests to fall back to `defaultHost`. Conversely, declaring a Host in Tomcat does not make the domain name automatically resolve on the Internet.

## 5. Configuring Multiple Hosts in server.xml

Hosts are typically declared inside the `Engine` element of `conf/server.xml`. Connectors are sibling elements to Engine inside Service. The example below illustrates a single Tomcat serving two domains using two separate deployment directories:

```xml
<Service name="Catalina">
    <Connector
        port="8080"
        protocol="org.apache.coyote.http11.Http11NioProtocol"
        connectionTimeout="20000" />

    <Engine name="Catalina" defaultHost="shop.example.com">
        <Host
            name="shop.example.com"
            appBase="webapps-shop"
            unpackWARs="true"
            deployOnStartup="true"
            autoDeploy="false">
            <Alias>www.shop.example.com</Alias>
        </Host>

        <Host
            name="api.example.com"
            appBase="webapps-api"
            unpackWARs="true"
            deployOnStartup="true"
            autoDeploy="false" />
    </Engine>
</Service>
```

This is an illustrative fragment placed inside an existing Server configuration; when applying it, preserve the valid XML structure and the Services/Connectors in use. `appBase` is the directory containing deployed applications for that Host. Relative paths are resolved from `CATALINA_BASE`; absolute paths may also be used.

With the example above, the directory layout might be:

```text
$CATALINA_BASE/
├── conf/
│   └── server.xml
├── webapps-shop/
│   ├── ROOT.war
│   ├── catalog.war
│   └── admin.war
└── webapps-api/
    ├── ROOT.war
    └── v1.war
```

Both Hosts share the Connector on port `8080`, yet each has its own `appBase`. `ROOT.war` in `webapps-shop` is the application at `/` on `shop.example.com`; `ROOT.war` in `webapps-api` is the application at `/` on `api.example.com`. The two ROOT applications do not conflict because they belong to different Hosts.

## 6. Host Manages Web Applications (Context)

Each web application is deployed by Tomcat as a Context. A Host can manage multiple Contexts with different context paths. For example:

| Artifact Name in appBase | Typically Derived Context Path | Example URL |
|---|---|---|
| `ROOT.war` or `ROOT/` directory | `/` | `https://shop.example.com/` |
| `catalog.war` or `catalog/` directory | `/catalog` | `https://shop.example.com/catalog/` |
| `admin.war` or `admin/` directory | `/admin` | `https://shop.example.com/admin/` |
| `v1.war` in API Host's appBase | `/v1` | `https://api.example.com/v1/` |

Artifact names affect the context path when a Host deploys applications automatically from `appBase`. Therefore, renaming a WAR file can change the application's public URL. If URLs need to remain stable, review artifact naming conventions and Context declaration methods before deployment.

Context path `/` is a special case, typically deployed via a `ROOT` artifact. Other context paths start with `/`. A Host should not have two applications claiming the same context path; deploying duplicate paths can cause conflicts or load an unexpected application.

Each Context has its own web configuration such as `WEB-INF/web.xml`, filters, listeners, servlet mappings, sessions, and application resources. An application can be deployed from a WAR or an unpacked directory. Having a Host manage multiple Contexts groups applications by domain name while maintaining configuration boundaries at the application level.

## 7. appBase, docBase, and Context Descriptors

`appBase` specifies the Host's application deployment directory. The common default is `webapps`. Tomcat's `HostConfig` uses this directory to discover WARs or application directories according to the deployment policy.

`docBase` specifies the actual location of a Context's content. In typical deployments from `appBase`, Tomcat infers this location from the WAR or application directory. When an application needs to reside in a different location, a Context descriptor can be declared according to the Host's configuration structure.

With an Engine named `Catalina` and Host `shop.example.com`, the default Context descriptor directory is typically:

```text
$CATALINA_BASE/conf/Catalina/shop.example.com/
```

Example descriptor `orders.xml`:

```xml
<Context docBase="/srv/tomcat-apps/orders" />
```

This descriptor declares a Context whose path corresponds to the name `orders`, i.e., `/orders`, with application content located at `/srv/tomcat-apps/orders`. The descriptor filename is part of the context path mapping convention; for the ROOT application, the descriptor name is `ROOT.xml`.

Avoid placing the same application in multiple deployment locations arbitrarily or having multiple configuration sources declare the same Context. Clearly define where artifacts, Context descriptors, and `docBase` are managed to prevent duplicate deployments, loading the wrong version, or unpredictable states upon Tomcat restart.

## 8. How Host Deploys and Loads Applications

Host typically uses the `HostConfig` deployment component to detect and manage applications in `appBase`, along with configured Context descriptors. Important attributes include:

| Host Attribute | Meaning | Operational Impact |
|---|---|---|
| `appBase` | Directory containing WARs and application directories. | Defines the scope of applications managed by the Host. |
| `unpackWARs` | Whether to unpack WARs into application directories. | Can make accessing unpacked files easier; requires considering disk space and write permissions. |
| `deployOnStartup` | Whether to deploy discovered applications when Tomcat starts. | Controls loading applications from `appBase` during startup. |
| `autoDeploy` | Whether to automatically detect changes and deploy applications while Tomcat is running. | Convenient for development environments; production usually requires a controlled release process. |
| `deployXML` | Whether to allow using Context descriptors packaged inside applications. | Requires evaluating the artifact source and configuration authority granted to applications. |
| `xmlBase` | Directory containing Context descriptors for the Host. | Allows organizing application configurations per virtual host. |

In the example configuration, `deployOnStartup="true"` loads applications on startup, while `autoDeploy="false"` prevents automatically detecting and deploying changes while Tomcat is running. This setup suits workflows where artifacts are updated via controlled releases; development environments might choose `autoDeploy="true"` for convenience.

`unpackWARs="true"` instructs Tomcat to unpack WARs upon deployment. If disabled, Tomcat can run applications directly from the WAR depending on configuration and version. Either way, ensure the account running Tomcat has read access to artifacts and write access to directories actually needed during deployment.

Do not alter deployment attributes without understanding their impact on application lifecycles. Modifying a WAR, unpacked directory, or Context descriptor can cause the Context to reload or redeploy, interrupting in-flight requests and affecting in-memory sessions.

## 9. Host, TLS, and Reverse Proxy

HTTP-layer Host routing and TLS certificate selection happen at two different times.

When a client connects via HTTPS, the TLS handshake occurs before Tomcat receives the full HTTP request. The client typically sends the domain name in the SNI (*Server Name Indication*) extension so the server can select the matching certificate configuration. After the TLS handshake completes, the HTTP request carries the `Host` header for Engine to select the application Host.

Therefore, declaring `<Host name="shop.example.com">` does not automatically create a TLS certificate for that domain. If Tomcat terminates TLS directly, configure the appropriate certificate and `SSLHostConfig` on the HTTPS Connector according to the Tomcat version. If TLS is terminated at Nginx, Apache HTTP Server, or a load balancer, that device is responsible for choosing the certificate; Tomcat receives backend requests using the protocol and Host header forwarded by the proxy.

In a reverse proxy setup, clearly determine whether the proxy preserves the original Host or replaces it with a backend name. For instance, if the proxy forwards a request for `shop.example.com` to Tomcat but replaces the Host header with `localhost`, Tomcat may select `defaultHost` instead of `shop.example.com`. Proxy settings must forward the domain name expected by Engine, or the system must have another explicitly designed mapping rule.

Never blindly trust headers like `X-Forwarded-Host` sent directly by clients. Accept forwarded headers only from trusted proxies, configure the proxy to overwrite incoming values, and restrict valid Hosts. This prevents routing bugs and security issues related to Host header injection or generating absolute URLs from untrusted Hosts.

## 10. Application Boundaries, Classloader, and Session

A Host groups Contexts by domain name; each Context remains an independent web application at the Catalina level. Tomcat creates a classloader for each application according to its web application class loading mechanism. As a result, two Contexts can use different library versions inside `WEB-INF/lib` without necessarily conflicting directly.

However, applications within the same Tomcat still share the JVM and many process-level resources. Libraries placed in `$CATALINA_BASE/lib` or on the shared classpath can be visible to multiple applications. Realms, JNDI resources, logging, thread pools, and shared components can also create coupling between applications. Manage library versions and resource access permissions deliberately.

An `HttpSession` belongs to the Context handling the request. A session from `/catalog` does not automatically become a session for `/admin`. Browsers typically send session cookies scoped by domain and path; Tomcat uses that information to locate the matching session within the application. Do not equate a session with a Host or a TCP connection: a single Host can have multiple Contexts each managing separate sessions, and a single session can span multiple TCP connections.

Multiple Hosts do not establish an OS-level security boundary. If one application runs untrusted code or is compromised, it can still impact the shared heap, CPU, threads, file descriptors, or Tomcat process. Separate classloaders are not a security sandbox. When strong isolation is needed between tenants or applications of differing trust levels, use separate Tomcat instances or containers/VMs, dedicated OS accounts, and appropriate resource limits.

## 11. Per-Host Logging and Monitoring

When one Tomcat serves multiple domains, logs should help identify which Host and Context a request belongs to. You can configure `AccessLogValve` at the Host level to write separate access logs per virtual host, or at the Engine level for a combined log. Example placing the Valve in a Host:

```xml
<Host name="shop.example.com" appBase="webapps-shop">
    <Valve
        className="org.apache.catalina.valves.AccessLogValve"
        directory="logs"
        prefix="shop_access"
        suffix=".log"
        pattern="%h %l %u %t &quot;%r&quot; %s %b %D" />
</Host>
```

The example writes the Host's requests to files prefixed with `shop_access`. Verify pattern syntax, file location, and write permissions according to your Tomcat version as well as the system's log rotation policy. Never let logs grow unbounded and fill the disk.

When monitoring multiple Hosts, correlate access logs with Catalina logs, Connector metrics, JMX, and reverse proxy logs. Useful metrics include request counts per Host/Context, HTTP status codes, processing times, throughput, deployment errors, busy threads, open connections, and heap usage. Observing only aggregate metrics for a Tomcat instance can allow one application to generate heavy load while being masked by traffic from the remaining applications.

## 12. Common Mistakes When Configuring Multiple Hosts

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Accessing domain shows default website | Host header does not match `name`/`Alias`, proxy rewrites Host, or request hits `defaultHost`. | Inspect actual request Host at proxy and access logs; cross-check Host names in Engine. |
| Right website but application URL returns 404 | Context failed to deploy or context path does not match artifact/descriptor name. | Inspect `appBase`, WAR/directory, Context descriptor, and deployment logs. |
| Two apps on the same Host collide on paths | Duplicate context path or artifact named unexpectedly. | Check WAR names, directories, and descriptors; ensure each Context path has a single owning app. |
| New Host only works after restart | `autoDeploy` disabled or artifact placed in wrong `appBase`. | Check `appBase`, `autoDeploy`, `deployOnStartup`, and `HostConfig` logs. |
| HTTPS warns of certificate domain mismatch | Certificate/SNI on Connector or reverse proxy not configured for the domain. | Inspect TLS handshake, SNI, and certificate settings where TLS actually terminates. |
| Old app still served after updating WAR | Residual unpacked directory or alternate deployment source remains; update process did not redeploy Context properly. | Check artifacts, app directories, descriptors, and deploy/reload timestamps in logs. |
| One application disrupts other Hosts | Hosts share JVM and process resources. | Inspect heap, CPU, threads, file descriptors, and consider splitting instances if isolation is needed. |

When investigating, follow the routing order: DNS and proxy, Host header, Engine/Host, Context path, and then servlet mapping. This helps pinpoint whether the fault lies in the domain name, virtual host, application, or specific endpoint.

## 13. Production Deployment Checklist

- Declare `Engine.defaultHost` explicitly and choose a safe default Host for unmatched requests.
- Cross-check DNS, Host `name`, `Alias` entries, and the Host header forwarded by the reverse proxy.
- Use separate `appBase` directories when organizing artifacts by virtual host; manage read/write permissions of the Tomcat account.
- Verify context paths derived from WAR names, directories, or Context descriptors before publishing URLs.
- Choose `deployOnStartup`, `autoDeploy`, and `unpackWARs` to match your release process.
- Configure TLS/SNI on the Connector or reverse proxy that actually terminates TLS.
- Do not treat Host or separate classloaders as a security boundary for untrusted applications.
- Separate access logs by Host or record Host/Context in shared logs; set up rotation and monitor disk usage.
- Inspect deployment logs after startup/redeploy and test requests for each domain name and context path.
- Consider running multiple Tomcat instances when isolation of resources, versions, or trust levels is needed.

Host enables a single Tomcat Engine to serve multiple domain names and group web applications per virtual host. Routing works properly when DNS, Host headers, Engine/Host config, Context paths, and reverse proxies are consistent; safe operations additionally require managing deployment lifecycles, TLS, logs, and shared JVM resources.
