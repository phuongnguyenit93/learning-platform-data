# Engine and Virtual Host Selection

Apache Tomcat can serve multiple websites or web applications on the same IP address and port. To achieve this, Tomcat uses **Engine** and child **Host** components to determine which virtual host a request belongs to. After selecting the Host, Tomcat continues routing by URL path to the corresponding Context and Servlet.

Understanding the roles of Engine, Host, aliases, and default host helps configure multiple domain names on a single Tomcat, resolve bugs where requests hit the wrong application, and control boundaries between websites.

## 1. Where Does Engine Sit in Tomcat's Architecture?

Tomcat's main component tree can be represented as follows:

```text
Server
└── Service
    ├── Connector(s)
    └── Engine
        ├── Host: shop.example.com
        │   ├── Context: /
        │   │   ├── Wrapper: servlet mapping
        │   │   └── ...
        │   └── Context: /api
        │       └── ...
        └── Host: admin.example.com
            └── Context: /
                └── ...
```

Each component has a distinct responsibility:

| Component | Role |
|---|---|
| `Server` | Represents the entire Tomcat instance; manages Services and top-level lifecycle |
| `Service` | Connects one Engine with one or more Connectors |
| `Connector` | Listens on network ports, receives data, and passes requests into the container |
| `Engine` | Top-level Container that processes requests from the Service's Connectors and selects a Host |
| `Host` | Represents a virtual host, usually associated with one or more domain names |
| `Context` | Represents a web application deployed inside a Host |
| `Wrapper` | Represents a specific Servlet inside a Context |

In a typical Tomcat configuration, `Engine` is declared inside `Service`. A Service has one Engine and can have multiple Connectors. Those Connectors all feed requests into the Service's Engine. A Server can contain multiple Services, each with its own Engine.

Engine is a Container in Catalina. The default implementation typically uses `org.apache.catalina.core.StandardEngine`. Engine organizes child Hosts and participates in the request-processing pipeline at the highest level. It is not a separate process or network port.

## 2. What Is a Virtual Host?

A virtual host allows a single physical server or a single Tomcat instance to serve multiple domain names. For example, the same IP and port can serve:

- `shop.example.com` for the e-commerce storefront.
- `admin.example.com` for the administration portal.
- `api.example.com` for system APIs.

DNS for these domain names can all point to the same IP address. When a client sends a request, the hostname carried in the HTTP information tells Tomcat which website is being requested.

Tomcat primarily performs name-based virtual hosting. The `Host` component is the logical representation of each virtual host. It does not necessarily have its own IP, TCP port, or JVM.

One Host can contain multiple web applications. For example, Host `shop.example.com` can host applications at `/`, `/api`, and `/reports`. Another Host can deploy a completely different application also at path `/`.

This means the same context path can exist on multiple Hosts. Requests to `https://shop.example.com/` and `https://admin.example.com/` can reach two different applications even though both paths are `/`.

## 3. How Does Tomcat Select a Host?

Host selection takes place during request routing. It can be broken down into the following steps:

1. **DNS:** the domain name is resolved into an IP address. DNS helps the client find the network server, but does not by itself select an application inside Tomcat.
2. **Connection:** the client establishes a TCP connection to the Connector's IP address and port.
3. **TLS (if HTTPS is used):** during the TLS handshake, the client usually sends SNI (*Server Name Indication*) to inform the server which hostname it wants to reach. Tomcat can use this name to choose the matching TLS certificate configuration.
4. **HTTP request:** after establishing the connection, the client sends a request containing the `Host` header in HTTP/1.1. In HTTP/2, the hostname information is conveyed via the `:authority` pseudo-header.
5. **Engine and Mapper:** Tomcat uses the hostname in the request to find a Host whose name or alias matches.
6. **Host and Context:** after selecting the Host, Tomcat uses the URI path to find the Context, and then uses mapping rules to choose the Wrapper/Servlet.

High-level diagram:

```mermaid
flowchart TD
    A[Client accesses URL] --> B[DNS resolves domain name]
    B --> C[Connect to Connector IP and port]
    C --> D{HTTPS?}
    D -- Yes --> E[TLS SNI selects certificate config]
    D -- No --> F[Read HTTP request]
    E --> F
    F --> G[Read Host or :authority]
    G --> H[Engine / Mapper searches for Host]
    H --> I{Matching Host name or alias?}
    I -- Yes --> J[Select matching Host]
    I -- No --> K[Select defaultHost]
    J --> L[Map URI to Context]
    K --> L
    L --> M[Map URL to Wrapper / Servlet]
    M --> N[Filter and Servlet process request]
```

SNI and HTTP Host are related but operate at two different moments. SNI is sent during the TLS handshake, before the HTTP request is transmitted. The HTTP Host field is used to route the request at the HTTP layer. Configuring an alias on a Host does not automatically create a TLS certificate for that alias; certificates must cover the required domain names and be properly configured on the Connector.

### Host name, alias, and defaultHost

These three concepts need to be distinguished:

- **Host name:** the primary name of the virtual host, declared via the `name` attribute of the `Host` element.
- **Alias:** additional domain names accepted and mapped to the same Host. An Alias does not create a new Host or a new web application.
- **defaultHost:** the fallback Host of the Engine. When the hostname in a request does not match any declared Host or alias, the Engine can route the request to the default Host.

The Engine's `defaultHost` value must point to the name of a Host configured inside that Engine. Choose a default Host that behaves safely when receiving unexpected requests; do not let requests with an unknown Host header accidentally reach a sensitive website.

## 4. Configuring Multiple Hosts in server.xml

The example below declares a Service with one HTTP Connector and one Engine with two virtual hosts:

```xml
<Service name="Catalina">
    <Connector
        port="8080"
        protocol="HTTP/1.1"
        connectionTimeout="20000"
        redirectPort="8443" />

    <Engine name="Catalina" defaultHost="shop.example.com">
        <Host
            name="shop.example.com"
            appBase="webapps/shop"
            unpackWARs="true"
            autoDeploy="false"
            deployOnStartup="true">

            <Alias>www.shop.example.com</Alias>
            <Alias>shop.example.net</Alias>
        </Host>

        <Host
            name="admin.example.com"
            appBase="webapps/admin"
            unpackWARs="true"
            autoDeploy="false"
            deployOnStartup="true">
        </Host>
    </Engine>
</Service>
```

Meaning of key configurations:

| Attribute/Element | Meaning |
|---|---|
| `Engine name` | Identifying name of the Engine in the configuration |
| `defaultHost` | Name of the Host used when no matching Host is found |
| `Host name` | Primary name of the virtual host |
| `Alias` | Additional domain name mapped to the same Host |
| `appBase` | Directory containing web applications deployed for the Host |
| `unpackWARs` | Allows unpacking WAR files upon deployment |
| `deployOnStartup` | Allows deploying applications when Tomcat starts up |
| `autoDeploy` | Allows the Host to monitor and deploy applications while Tomcat is running |

In the example, relative `appBase` paths are resolved relative to the Tomcat instance's base directory (`CATALINA_BASE`). Absolute paths can be used if the deployment architecture requires them. Having separate deployment directories for two Hosts makes managing WARs, configurations, and application lifecycles clearer.

When `autoDeploy="false"`, the Host does not automatically watch for changes to deploy applications while Tomcat is running. `deployOnStartup="true"` still deploys existing applications at startup. Choose these two attributes according to your system's release process.

In production environments, manage `server.xml` with version-controlled configuration, validate the configuration before restarting, and monitor deployment logs. Avoid ad-hoc edits on a running machine because an XML syntax error or wrong Host name can affect the entire Service.

## 5. Host, Context, and Application Paths

After the Engine selects a Host, Tomcat still has to pick the web application. This happens at the Context level.

Example of a Host with a deployment layout:

```text
webapps/shop/
├── ROOT.war
├── catalog.war
└── reports/
    ├── WEB-INF/
    └── ...
```

In a typical deployment:

| Application | Context path | Example URL |
|---|---|---|
| `ROOT.war` | `/` | `https://shop.example.com/` |
| `catalog.war` | `/catalog` | `https://shop.example.com/catalog` |
| `reports` directory | `/reports` | `https://shop.example.com/reports` |

The directory or WAR name is normally used to determine the context path according to Tomcat's deployment rules. A Context descriptor can provide more detailed deployment configuration.

Another Host can have its own `ROOT.war` inside its `appBase`. Thus, two requests:

- `https://shop.example.com/`
- `https://admin.example.com/`

can both map to context path `/` while belonging to two independent Contexts on two different Hosts.

After selecting the Context, Tomcat maps the path and HTTP method using servlet mapping rules, then passes the request to the matching Wrapper. Engine does not directly decide which servlet runs; it is responsible for Host-level routing.

## 6. Placing a Valve on Engine or Host?

Tomcat supports Valves in Container pipelines. The placement of the declaration determines its scope of application:

- **Engine Valve:** applies at the Engine level, potentially affecting requests across all child Hosts.
- **Host Valve:** applies to requests belonging to a specific Host.
- **Context Valve:** applies within the scope of a single web application.

For example, placing an `AccessLogValve` inside a Host separates access logs per virtual host:

```xml
<Host
    name="shop.example.com"
    appBase="webapps/shop"
    unpackWARs="true"
    autoDeploy="false">

    <Alias>www.shop.example.com</Alias>

    <Valve
        className="org.apache.catalina.valves.AccessLogValve"
        directory="logs"
        prefix="shop_access"
        suffix=".log"
        pattern="%h %l %u %t &quot;%r&quot; %s %b" />
</Host>
```

This configuration writes access logs in the pipeline of the shop Host. You can place a Valve on the Engine if you want a common policy across all Hosts, but understand the pipeline order and avoid unintended duplicate logging.

## 7. Do Virtual Hosts Create Independent Security Boundaries?

Hosts separate routing and application deployment scopes. However, multiple Hosts within the same Tomcat still share the JVM process and server-level resources. They can all be affected by:

- Heap exhaustion or JVM crashes.
- Exhaustion of the Connector/Executor thread pool.
- Bottlenecks in a shared database or service.
- Misconfigured TLS, logging, or global resources.
- Vulnerabilities or malicious code running inside the same process.

Giving each Host its own `appBase` is not equivalent to operating-system-level security isolation. Web applications have per-Context ClassLoaders according to Tomcat's model, but that should not be treated as a security boundary equivalent to separate containers or virtual machines.

If websites belong to different trust boundaries, require strong resource isolation, have independent maintenance schedules, or need fault containment, consider running multiple Tomcat instances or separate containers/VMs. Each instance has its own `CATALINA_BASE`, ports, configuration, and resources. A reverse proxy or load balancer can sit in front to route domain names to each instance.

### Controlling the Host header

The Host value in an HTTP request is sent by the client, so applications and infrastructure should not trust every value by default. If an application uses the Host header to construct absolute links, redirects, password-reset URLs, or cache keys, a spoofed Host can cause security issues such as malicious URL generation or cache poisoning.

Some operational measures:

- Configure the reverse proxy to forward only allowed hostnames.
- Ensure the proxy preserves or explicitly rewrites the Host header as intended.
- Do not trust `Forwarded` or `X-Forwarded-*` headers directly from clients; process them only when requests come through a trusted proxy.
- Choose a safe `defaultHost` and avoid placing sensitive admin applications as the catch-all for unknown hostnames.
- Validate hostnames at the application layer when business logic requires domain restrictions.

## 8. Reverse Proxy and Virtual Hosts

In production, clients usually connect to Nginx, Apache HTTP Server, a load balancer, or an ingress in front of Tomcat. The proxy can terminate TLS and forward HTTP requests to an internal Connector.

The flow can look like:

```mermaid
flowchart LR
    C[Browser] -->|HTTPS shop.example.com| P[Reverse proxy]
    P -->|HTTP + Host shop.example.com| T[Tomcat Connector]
    T --> E[Engine]
    E --> H1[Host shop.example.com]
    E --> H2[Host admin.example.com]
```

If the proxy forwards the original Host header intact, Engine can select the Host by the original domain name. If the proxy replaces Host with an internal name such as `tomcat.internal`, Tomcat may select `defaultHost` or a different Host. Align the rules between the proxy and Tomcat.

When TLS is terminated at the proxy, SNI is used to select the certificate at the proxy. Tomcat behind it might only receive plain internal HTTP; in that case, Tomcat does not see the initial TLS handshake. If the application needs to know the original request used HTTPS, the proxy and Tomcat must configure a trustworthy mechanism to pass scheme/secure metadata, such as proper proxy settings or `RemoteIpValve`. This is distinct from Host selection via the HTTP Host header.

## 9. Testing and Troubleshooting Host Routing

When a request goes to the wrong website or returns the default page, check from the outside in.

### Testing the Host header with curl

For internal HTTP, you can send the Host header directly to test mapping:

```bash
curl -i -H "Host: shop.example.com" http://127.0.0.1:8080/
curl -i -H "Host: admin.example.com" http://127.0.0.1:8080/
curl -i -H "Host: unknown.example.com" http://127.0.0.1:8080/
```

The third request lets you observe `defaultHost` behavior when the hostname does not match. Perform tests in authorized environments without sensitive data.

With HTTPS, both SNI and Host need testing. `curl --resolve` lets you keep the hostname in the URL while forcing resolution to a test IP:

```bash
curl -i --resolve shop.example.com:8443:127.0.0.1 \
  https://shop.example.com:8443/
```

This command makes curl use `shop.example.com` for both TLS SNI and HTTP Host while connecting to the loopback address. The certificate must be valid for the domain name and the test machine must trust the issuing CA; avoid bypassing certificate validation in production checks.

### Quick diagnosis table

| Symptom | Possible Cause | Where to Check |
|---|---|---|
| Request hits default website | Host header does not match Host/Alias | Request through proxy, `Host name`, `Alias`, `defaultHost` |
| Two domains display the same app | Both names are aliases of one Host or proxy overwrites Host | Host/Alias declarations and proxy configuration |
| HTTPS returns wrong certificate | SNI does not match SSLHostConfig or certificate missing for domain | TLS Connector and SNI config at proxy/Tomcat |
| Right Host but returns 404 | Context path or servlet mapping does not exist | `appBase`, WAR, Context descriptor, URL mapping |
| A Host fails to deploy apps | Wrong `appBase`, `deployOnStartup`/`autoDeploy`, or deploy error | Startup logs and deployment logs |
| Accessing with an unknown domain still shows website | Request falls back to `defaultHost` | Default Host and hostname blocking policy at proxy |

When diagnosing, inspect startup logs to confirm that Hosts and applications have deployed. Then inspect access logs at the Engine/Host, the actual request Host, and reverse proxy configuration. Do not rely solely on DNS results because DNS determines the target IP, whereas Host selection inside Tomcat relies on the request's hostname information.

## 10. Process for Choosing a Deployment Model

Not every system needs multiple Hosts inside a single Tomcat. Choose based on requirements:

| Requirement | Suitable Deployment Approach |
|---|---|
| Multiple domains with the same trust level, moderate load, shared maintenance schedule | Multiple Hosts in one Tomcat instance |
| Multiple apps sharing a JVM but needing separate contexts and deployment paths | Multiple Contexts in one or more Hosts |
| Need independent deploys, restarts, and resource limits | Multiple Tomcat instances |
| Need domain routing, TLS termination, load balancing, or WAF | Reverse proxy/load balancer in front of Tomcat |
| Need strong isolation between tenants or mutually untrusted app groups | Separate instances/containers/VMs combined with network and OS policies |

Before adding a Host, determine which domains are allowed to point to the server, where TLS certificates are managed, whether the proxy preserves the Host header, which `appBase` applications are deployed into, and how `defaultHost` handles unmatched requests.

## 11. Remembering the Roles of Engine and Host

Engine receives requests from the Service's Connectors and selects the matching virtual host. Host represents a domain or group of domains via Host name and Aliases. After choosing Host, Tomcat maps the path to Context and then to Servlet.

When analyzing a request, ask in sequence:

1. Which Connector did the client connect to?
2. Which certificate configuration did TLS SNI select?
3. What name does HTTP Host or `:authority` carry?
4. Does the Engine have a matching Host or Alias, and what is `defaultHost`?
5. Does that Host have a Context corresponding to the path?
6. Does that Context have a Servlet mapping handling that URL?

Answering in this order distinguishes DNS, TLS, virtual host, application deployment, and servlet mapping issues. This provides the foundation for operating multiple websites on Apache Tomcat in a controlled manner and diagnosing misrouted requests.
