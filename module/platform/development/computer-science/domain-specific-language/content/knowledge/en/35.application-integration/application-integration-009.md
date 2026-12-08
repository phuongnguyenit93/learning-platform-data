# Host Configuration

In application integration, a host is the environment or connection endpoint that a software component uses to provide or access services. Host configuration describes how the application is placed in that environment and how other components locate, connect to, authenticate with, and exchange data with it.

For an *application integration DSL*, host configuration can declare service names, hostnames, bind addresses, ports, protocols, base URLs, TLS, proxies, routes, authentication, timeouts, health checks, and environment-dependent settings. The DSL turns these values into a structured model for the compiler, integration runtime, or deployment tools to validate and use.

Example:

~~~text
host "catalog-api" {
    environment = "staging"
    endpoint {
        scheme = "https"
        hostname = "catalog.staging.example.com"
        port = 443
        basePath = "/api"
    }
    tls {
        enabled = true
        trustProfile = "internal-ca"
    }
    healthCheck {
        path = "/health/ready"
        interval = 15s
        timeout = 3s
    }
}
~~~

This is illustrative syntax. A real DSL may use a different structure, yet it must clarify which host is configured, which address is bound, which endpoint is advertised, and which security rules apply.

## 1. Hosts in Application Integration

The word "host" has multiple meanings depending on context. In application integration, distinguish at least three concepts:

- **Host application:** the host application or platform housing, invoking, or extending the integration component.
- **Network host:** the server or network address on which a service runs.
- **Hostname in a URL:** the hostname portion of the address used to locate an endpoint.

For example, a DSL plugin may run inside a host application such as an order management system. The plugin calls the network host `catalog.internal.example.com` over an HTTPS endpoint with base path `/api`.

### 1.1. Host Application

A host application is the larger application providing the environment for modules, plugins, adapters, or extensions to operate. The host application may manage lifecycles, configuration, logging, security contexts, and dependency injection.

~~~text
Host application: Order Management System
Extension:        Pricing DSL adapter
Runtime:          Integration runtime
External service: pricing.internal.example.com
~~~

In this case, host application configuration can determine how extensions are loaded, which settings are inherited, which services are registered, and which permissions are granted.

### 1.2. Network Host

A network host is a machine or address an application can connect to. Hosts can be identified by DNS names, IP addresses, or service discovery names.

~~~text
catalog.internal.example.com
10.20.5.18
catalog-api.service.local
~~~

Hostnames are typically more stable than IPs because DNS or service discovery can map a hostname to the current address.

### 1.3. Hostname in a URL

~~~text
https://catalog.example.com:8443/api/v2/items?limit=20
        |       |              |   |             |
        scheme  host           port path          query
~~~

The hostname identifies the target host; the port identifies the service port; the path identifies the resource or route. Good host configuration avoids merging all of them into a single hard-to-validate string when components must vary independently.

### 1.4. Hosts and Services

A host is the location or address connected to; a service is the functionality an application provides. One host can expose multiple services across different ports or paths. Conversely, one service can run across multiple host instances for fault tolerance and scaling.

## 2. Goals of Host Configuration

Host configuration must help the system answer:

1. Which host application does the integration component run in?
2. Where is the service located and by what name is it identified?
3. Which interface and port does the application bind to?
4. Which protocol do clients use to connect?
5. Do public and internal endpoints differ?
6. Which TLS and trust policies apply?
7. How are proxies, gateways, and routing configured?
8. How do clients authenticate with the host?
9. What limits apply to timeouts, retries, and connection pools?
10. How does the system determine whether the host is healthy?
11. Which values differ across development, staging, and production?
12. How is configuration validated before running?

### 2.1. Reusable Configuration

~~~text
hostProfile "internal-api" {
    scheme = "https"
    port = 443
    tlsProfile = "internal-ca"
}

client "catalog-client" {
    host = hostProfile("internal-api")
    hostname = "catalog.internal.example.com"
}
~~~

Reuse reduces duplicated config, though avoid stuffing a shared profile with so many exceptions that effective values become hard to trace.

### 2.2. Static vs. Runtime Configuration

Some values are known at build or deploy time, such as service names and default ports. Others exist only at runtime startup, such as secrets, DNS results, or dynamically assigned ports.

The DSL must define the resolution phase for each value to avoid reading secrets or making network calls during compilation unnecessarily.

## 3. Host Model in a DSL

A host model can be divided into parts:

~~~text
HostConfiguration
├── Identity
├── ApplicationContext
├── Binding
├── AdvertisedEndpoint
├── Protocol
├── TLS
├── ProxyAndRouting
├── Authentication
├── ConnectionPolicy
├── Health
└── EnvironmentOverrides
~~~

### 3.1. Identity

Identity holds the logical name, ID, namespace, or service name. It allows modules to reference a host without repeating hostnames and ports everywhere.

### 3.2. Binding

Binding specifies the interface and port on which the server listens on a machine or container.

### 3.3. Advertised Endpoint

The advertised endpoint is the address clients use to reach the service. It may differ from the binding address due to reverse proxies, load balancers, NAT, or service meshes.

### 3.4. Protocol and Security

This section governs HTTP, HTTPS, gRPC, WebSockets, or other protocols, along with TLS, certificates, and authentication.

### 3.5. Connection Policy

Connection policies control timeouts, retries, pooling, keep-alive, circuit breakers, and resource limits.

### 3.6. Environment

Environment specifies profiles and effective values for local, test, staging, or production.

## 4. Hostnames and DNS

DNS maps a hostname to one or more IP addresses. Applications should generally connect by hostname rather than hardcoding an IP if the environment supports stable DNS.

### 4.1. Fully Qualified Domain Names

An FQDN is a complete domain name, for example:

~~~text
catalog.api.example.com
~~~

Domain names must be managed in the appropriate DNS zone. Configurations should avoid relying on hostnames that exist only on a single developer's machine.

### 4.2. Internal vs. Public Hostnames

~~~text
Public:   catalog.example.com
Internal: catalog.service.local
~~~

Public hostnames are accessed from the Internet or public networks per policy. Internal hostnames resolve only inside private networks or internal service discovery.

Never use public endpoints for internal traffic if doing so increases attack surface or routes unnecessarily outside the private network path.

### 4.3. DNS Resolution

When a client connects, the DNS resolver may return one or more IPs. Results may be cached according to TTL. Host configuration must account for IP changes and never cache indefinitely.

### 4.4. DNS Failures

Common scenarios:

- Hostname does not exist.
- DNS server does not respond.
- Record has not been updated yet.
- Client uses a different resolver or search domain than expected.
- Split-horizon DNS returns different answers inside vs. outside the private network.

Diagnostics should distinguish DNS errors from TCP connection, TLS handshake, or HTTP response errors.

### 4.5. DNS and Failover

DNS can return multiple addresses or update records to support failover. However, TTLs, resolver caches, and client connection pools can prevent failover from being instantaneous.

### 4.6. Host Aliases

Aliases let a stable name point to a service or environment. Manage alias lifecycles and avoid reusing aliases in ways that could accidentally connect clients to the wrong system.

## 5. Bind Addresses and Advertised Addresses

Servers need a local address to bind and listen for connections. Clients need an address reachable from their network. These two addresses can differ.

### 5.1. Bind Address

~~~text
server {
    bindAddress = "0.0.0.0"
    port = 8080
}
~~~

`0.0.0.0` typically means listening on all IPv4 interfaces. It is not an address remote clients should use to connect.

### 5.2. Loopback

~~~text
bindAddress = "127.0.0.1"
~~~

Loopback accepts connections only from the same host. It suits services accessed exclusively via a local proxy or sidecar, and will not accept direct connections from other machines.

### 5.3. Binding to a Specific Interface

~~~text
bindAddress = "10.20.5.18"
~~~

Binding to a specific interface limits the listening scope. However, this configuration depends on that network interface existing in the target environment.

### 5.4. Advertised Address

~~~text
server {
    bindAddress = "0.0.0.0"
    port = 8080
    advertisedHost = "catalog.example.com"
    advertisedPort = 443
    advertisedScheme = "https"
}
~~~

For example, the server listens on HTTP port 8080 behind a reverse proxy, while clients connect over HTTPS on port 443. If the application builds absolute URLs or redirects, it needs to know the advertised endpoint.

### 5.5. IPv4 and IPv6

A host may support IPv4, IPv6, or both. Configuration must define how addresses are parsed, interfaces chosen, and IPv6 represented in URLs. IPv6 literals in URLs are typically enclosed in square brackets.

### 5.6. Ports

A port is an integer from 1 to 65535. Low port numbers may require special OS privileges. Port 0 typically asks the OS to pick an available port; if using dynamic ports, the runtime must publish the actual port to clients or service discovery.

## 6. Endpoints and URLs

An endpoint is the address plus details needed to call a service. In HTTP integrations, an endpoint usually consists of scheme, hostname, port, and base path.

~~~text
https://catalog.example.com:8443/api/v2
~~~

### 6.1. Splitting Endpoints into Components

~~~text
endpoint "catalog" {
    scheme = "https"
    host = "catalog.example.com"
    port = 8443
    basePath = "/api/v2"
}
~~~

Splitting components lets validators check scheme, port, hostname, and path individually.

### 6.2. Default Ports

HTTP defaults to port 80 and HTTPS defaults to port 443 if omitted. The DSL must define whether to materialize default ports or leave resolution to the URL resolver.

### 6.3. Base Path

A base path allows clients to call multiple resources on the same API:

~~~text
basePath = "/api/v2"
~~~

When joining paths, define slash handling rules to avoid producing double slashes or accidentally dropping segments.

### 6.4. Query Parameters

Query parameters typically belong to specific requests and should not be baked into host identity if they vary per operation. For example, `page=2` is a query parameter, not part of the host.

### 6.5. URL Normalization

Hostnames can be normalized to lowercase and default ports resolved. Paths have specific semantics, so avoid changing case or encoding/decoding arbitrarily.

### 6.6. Endpoint Validation

Validators should check that the scheme is supported, hostname or IP format is valid, port is in range, base path syntax is valid, URLs do not embed raw credentials, and protocol/TLS settings are compatible.

## 7. Protocols and Transport

Host config must define which protocol clients and servers use to exchange data.

### 7.1. HTTP and HTTPS

HTTP is the standard request-response protocol for web APIs. HTTPS is HTTP over TLS to protect data in transit and authenticate the server.

### 7.2. HTTP/1.1, HTTP/2, and HTTP/3

HTTP versions differ in framing, multiplexing, and transport. Clients and servers must agree on supported versions and protocol negotiation.

### 7.3. gRPC

gRPC typically uses HTTP/2 and message schemas defined in Protocol Buffers. Host config may require authority, TLS, service names, and deadlines.

### 7.4. WebSockets

WebSockets provide long-lived bidirectional connections. Configuration must address handshakes, proxy upgrades, idle timeouts, and connection limits.

### 7.5. TCP and UDP

An integration may use transport-layer protocols directly. Configuration then requires host, port, TLS if used, framing, encoding, and read/write timeouts.

### 7.6. Protocol Compatibility

Never assume hostname and port alone suffice. Clients and servers must align on protocol, version, serialization, and authentication schemes.

## 8. TLS and Certificates

TLS protects data transferred between clients and servers. Host config must specify when TLS is enabled and which certificates clients trust.

### 8.1. TLS for Outbound Connections

When the DSL configures a client calling a host:

~~~text
client "catalog-client" {
    endpoint = "https://catalog.internal.example.com"
    tls {
        verifyServerCertificate = true
        trustStore = secretRef("internal-ca-bundle")
    }
}
~~~

The client verifies the certificate chain and hostname against the trust policy.

### 8.2. TLS for Inbound Servers

A server may require a certificate and private key to serve HTTPS:

~~~text
server "catalog" {
    listenPort = 8443
    tls {
        certificate = secretRef("catalog-cert")
        privateKey = secretRef("catalog-key")
    }
}
~~~

Private keys must be fetched from a secret manager or secure volume. Never store plaintext private keys in DSL files or source control.

### 8.3. Certificate Chains

Certificates may be signed by an intermediate CA and root CA. Clients need the right trust anchors and full chain. Missing intermediate certificates can break handshakes even when the leaf certificate is unexpired.

### 8.4. Hostname Verification

Certificates must match the hostname the client connects to, typically via Subject Alternative Name. Disabling hostname verification weakens server authentication and must never be used to bypass configuration bugs.

### 8.5. Mutual TLS

mTLS requires both client and server to present certificates to authenticate each other. Host config may require a client certificate, key reference, and server trust profile.

### 8.6. Certificate Rotation

Certificates expire. Maintain rotation processes, overlap periods for old/new certificates, reloading, and pre-expiry alerts.

### 8.7. TLS Version and Cipher Policies

Restrict TLS versions and cipher suites per security policy. Never enable outdated protocols purely for compatibility with an unpatched client without assessing risk.

### 8.8. TLS Termination

TLS may terminate at the application, load balancer, API gateway, or reverse proxy. If a proxy terminates TLS and forwards internal HTTP, protect the internal network segment and accurately detect forwarded schemes/hosts.

## 9. Reverse Proxies and Load Balancers

A reverse proxy receives client requests and forwards them to one or more backend services.

~~~text
Client
  |
  | HTTPS :443
  v
Reverse Proxy / Load Balancer
  |
  | HTTP or HTTPS :8080
  v
Application Host
~~~

### 9.1. Why Use a Reverse Proxy?

- Expose a stable public endpoint.
- Terminate TLS centrally.
- Route requests across multiple backends.
- Balance load.
- Enforce rate limits or request filtering.
- Hide internal topology.
- Collect access logs and metrics.

### 9.2. Forwarded Headers

Proxies may send headers such as `Forwarded`, `X-Forwarded-For`, `X-Forwarded-Host`, and `X-Forwarded-Proto`.

Applications should trust forwarded headers only from trusted proxies. Accepting spoofed headers from arbitrary clients can cause the application to build wrong URLs or log forged source IPs.

### 9.3. Trusted Proxy Ranges

Host config can specify IP addresses or network ranges of proxies permitted to supply forwarded metadata. Keep this list aligned with network infrastructure.

### 9.4. Load Balancing

Load balancers distribute requests via round-robin, least connections, weighted routing, or consistent hashing. Health checks must remove unhealthy backends from the pool.

### 9.5. Sticky Sessions

Sticky sessions pin a client to one backend for a period. Necessary for applications keeping session state in memory, though they reduce scaling and failover flexibility.

### 9.6. Proxy Timeouts

Client, proxy, and backend timeouts must align. If a proxy timeout is shorter than valid processing time, requests get cut off even while the backend continues working.

## 10. Virtual Hosts and Routing

One server can serve multiple applications or domains on the same IP and port. Virtual hosts or routing rules determine which service receives each request.

### 10.1. Host-Based Routing

~~~text
route {
    host = "catalog.example.com"
    backend = service("catalog")
}

route {
    host = "orders.example.com"
    backend = service("orders")
}
~~~

### 10.2. Path-Based Routing

~~~text
route {
    pathPrefix = "/catalog/"
    backend = service("catalog")
}

route {
    pathPrefix = "/orders/"
    backend = service("orders")
}
~~~

### 10.3. Route Precedence

If multiple routes match, the DSL must define ordering or specificity. For example, more specific path prefixes normally take precedence over broader prefixes.

### 10.4. Rewrites

Proxies may rewrite paths before forwarding to backends. Define whether rewrites occur before or after route matching and how query strings are preserved.

### 10.5. Redirects

Redirecting HTTP to HTTPS or switching hostnames must avoid redirect loops. If the application sits behind a proxy, it must reliably detect the external scheme.

### 10.6. Default Routes

A default route catches unmatched requests. In secure environments, default routes should generally reject or return a clear error rather than forwarding arbitrary requests to an unintended backend.

## 11. Service Discovery

In dynamic environments, instance addresses change during scaling, restarts, or rescheduling. Service discovery lets clients locate current endpoints by service identity.

### 11.1. Static Endpoints

~~~text
endpoint = "https://catalog.internal.example.com"
~~~

Static endpoints are simple and fit rarely changing systems.

### 11.2. DNS-Based Discovery

Clients resolve service names via DNS. DNS may return one or more addresses.

### 11.3. Registry-Based Discovery

A service registry tracks active instances and metadata. Clients or proxies query the registry to find backends.

### 11.4. Platform Service Names

Container orchestrators can provide stable service names, for example:

~~~text
http://catalog-api.namespace.svc.cluster.local
~~~

Exact naming depends on the platform and namespace.

### 11.5. Discovery Health

Not every registered instance is ready for traffic. Discovery must combine readiness/health status with mechanisms to evict stale instances.

### 11.6. Discovery Caching

Clients may cache discovery results to reduce queries. Overly long TTLs slow failover; overly short TTLs overload registries or DNS.

## 12. Outbound Client and Inbound Server Configuration

Host configuration must distinguish connection direction.

### 12.1. Outbound Clients

An outbound client initiates connections to other services. Configuration typically covers remote endpoint, TLS trust, authentication credentials, proxy, connect timeout, request timeout, retries, circuit breakers, and connection pools.

Example:

~~~text
client "inventory" {
    endpoint = "https://inventory.internal.example.com"
    connectTimeout = 2s
    requestTimeout = 8s
    tlsProfile = "internal-ca"
    auth = credentialRef("inventory-client")
}
~~~

### 12.2. Inbound Servers

An inbound server accepts requests from other components. Configuration typically covers bind address and listen port, protocol and TLS certificate, virtual hosts or routes, authentication/authorization policies, request size limits, idle timeout, graceful shutdown, and health endpoints.

Example:

~~~text
server "catalog" {
    bindAddress = "0.0.0.0"
    port = 8080
    requestLimit = 10MB
    gracefulShutdown = 30s
}
~~~

### 12.3. Applications Acting as Both Client and Server

An integration service often both receives webhooks and calls external APIs. Model inbound listeners and outbound clients as separate configurations, even when sharing a host identity or TLS profile.

## 13. Authentication and Authorization

Reaching a host does not mean requests are permitted. Authentication verifies identity; authorization determines what that identity may do.

### 13.1. API Keys

API keys are typically sent in headers or a dedicated mechanism. Keys must live in a secret manager with scoped permissions and rotation.

### 13.2. Basic Authentication

Basic authentication sends Base64-encoded username/password, which is encoding, not encryption. Use only over TLS and prefer stronger schemes when available.

### 13.3. OAuth 2.0

Clients can obtain access tokens from an authorization server and send them to resource servers. Host config must distinguish token endpoint, resource endpoint, client identity, scopes, and credential sources.

### 13.4. JWT

JWTs carry signed claims. Resource servers must verify signature, issuer, audience, expiry, and relevant claims.

### 13.5. Mutual TLS Identity

mTLS authenticates clients at the TLS layer. Authorization must still decide which resources a certificate identity may access.

### 13.6. Authorization Policies

Servers can declare route-level policies:

~~~text
route "/admin/**" {
    requireRole("catalog-admin")
}

route "/items/**" {
    requireScope("catalog.read")
}
~~~

### 13.7. Never Hardcode Credentials

Never place API keys, passwords, tokens, or private keys in DSL source, repositories, logs, or artifacts. DSLs should reference secrets by logical names or secret references.

## 14. Secrets and Sensitive Configuration

Host configurations frequently involve sensitive data such as passwords, client secrets, certificate private keys, or tokens.

### 14.1. Secret References

~~~text
auth {
    type = "oauth2-client-credentials"
    clientId = "catalog-integration"
    clientSecret = secretRef("catalog/oauth-client-secret")
}
~~~

A secret reference only identifies which secret to fetch. The runtime uses an authorized identity to retrieve the secret from a secret manager.

### 14.2. Separating Secrets from Regular Config

Hostnames, ports, and timeouts are usually non-secret. Credentials and private keys must be managed separately so they can rotate and have restricted access.

### 14.3. Secret Injection

Secrets can be injected via file mounts, environment injection, or secret provider APIs. Keep secrets out of process listings, crash dumps, and debug outputs.

### 14.4. Rotation

When secrets change, clients must refresh credentials or reconnect per policy. Rotation should avoid downtime and may support overlap windows accepting both old and new credentials.

### 14.5. Redaction

Diagnostics can report missing secrets or unresolvable references, but must never print secret values.

## 15. Timeouts and Connection Management

Host integrations must bound time and resources so one slow service cannot exhaust client capacity.

### 15.1. Connect Timeout

Limits the time allowed to establish a TCP or transport connection.

### 15.2. TLS Handshake Timeout

TLS handshakes may need their own bound, particularly during certificate checks or client authentication.

### 15.3. Request Timeout

Limits total wait time for a request's response. Distinguish from connect timeout.

### 15.4. Read and Write Timeouts

Read timeouts cap waiting for incoming data; write timeouts cap sending data. For long streams, idle timeouts often fit better than fixed total deadlines.

### 15.5. Connection Pools

Connection pools reuse connections to cut handshake and transport setup costs. Configure total connection caps, per-host limits, idle timeouts, and maximum lifetimes.

### 15.6. Keep-Alive

Keep-alive enables connection reuse. Clients and proxies must coordinate idle timeouts to avoid reusing connections closed by peers.

### 15.7. Deadline Propagation

In nested service calls, request deadlines should propagate downward. Never let each tier wait for a full timeout independently, exceeding the caller's overall budget.

## 16. Retries, Backoff, and Circuit Breakers

Retries handle temporary errors, yet improper retries amplify outages.

### 16.1. Retryable Failures

Failures potentially safe to retry depending on context:

- Connection resets.
- Temporary DNS failures.
- HTTP 429 following retry guidance.
- Certain HTTP 5xx errors.
- Temporary service unavailability.

Authentication errors or invalid requests should never retry indefinitely.

### 16.2. Exponential Backoff

~~~text
delay(n) = min(maxDelay, baseDelay * 2^n)
~~~

Jitter adds randomness so multiple clients do not retry simultaneously.

### 16.3. Retry Budgets

Cap retry attempts, total retry duration, and additional requests generated. Retry budgets prevent a single request from creating excessive load.

### 16.4. Idempotency

Retrying a GET is typically far safer than retrying an order creation or payment charge. Operations with side effects need idempotency keys or deduplication.

### 16.5. Circuit Breakers

~~~text
Closed
  | errors exceed threshold
  v
Open
  | wait duration elapsed
  v
Half-open
  | probe succeeds --> Closed
  | probe fails -----> Open
~~~

Circuit breakers pause calls to unhealthy hosts to protect both callers and backends.

### 16.6. Coordinating Retries and Circuit Breakers

Retries handle transient faults on individual requests; circuit breakers stop hammering an unhealthy dependency. Define application order, retry counts, and how failures are counted.

## 17. Health Checks and Readiness

Health checks tell platforms whether a host or service is alive and ready to accept traffic.

### 17.1. Liveness

Liveness indicates the process is alive and not deadlocked. Repeated liveness failures prompt orchestrators to restart the process.

### 17.2. Readiness

Readiness indicates the service is ready for requests. A service can be alive yet unready while loading configs, warming caches, or waiting for dependencies.

### 17.3. Startup Checks

Startup checks give slow-initializing applications time before liveness checks begin enforcing restarts.

### 17.4. Health Endpoints

~~~text
healthCheck {
    livenessPath = "/health/live"
    readinessPath = "/health/ready"
    interval = 10s
    timeout = 2s
    failureThreshold = 3
}
~~~

### 17.5. Dependency Health

Readiness can verify databases or mandatory services. However, failing liveness whenever any downstream dependency flickers can trigger cascading restarts. Identify which dependencies truly govern serviceability.

### 17.6. Health Checks Must Not Leak Information

Public health endpoints must never expose stack traces, connection strings, secrets, or internal topology details. Detailed diagnostics can live behind access-controlled endpoints.

## 18. Per-Environment Configuration

Hosts and endpoints typically differ across local, test, staging, and production.

~~~text
environment "development" {
    catalogHost = "localhost"
    catalogPort = 8080
}

environment "staging" {
    catalogHost = "catalog.staging.example.com"
    catalogPort = 443
}

environment "production" {
    catalogHost = "catalog.example.com"
    catalogPort = 443
}
~~~

### 18.1. Base Configuration

Defines shared defaults such as timeouts, protocols, or default routes.

### 18.2. Environment Overrides

Each environment overrides only what differs. Define clear precedence across defaults, config files, environment variables, secret providers, and command-line overrides.

### 18.3. Never Hardcode Production Secrets

Production credentials must come from secret managers or identity providers. Never place secrets in committed environment files.

### 18.4. Controlling Environment Selection

Deployment pipelines must specify target environments explicitly. Avoid defaults that accidentally select production or deploy local settings.

### 18.5. Profile Validation

Validators can enforce that production profiles require HTTPS, certificate verification, authentication, health checks, and appropriate timeouts.

## 19. Configuration Precedence and Environment Variables

Systems commonly combine configuration from several sources:

~~~text
Built-in defaults
       <
Shared host profile
       <
Environment config
       <
Environment variables / secret provider
       <
Explicit runtime overrides
~~~

Higher-priority sources override earlier ones. Exact precedence must be documented and tested.

### 19.1. Naming Conventions

Environment variables should carry clear prefixes:

~~~text
CATALOG_HOST=catalog.internal.example.com
CATALOG_PORT=443
CATALOG_CONNECT_TIMEOUT=2s
~~~

### 19.2. Type Conversion

Environment variables are strings. The runtime must parse ports as integers, timeouts as durations, and booleans under strict rules. Invalid values must emit clear diagnostics.

### 19.3. Missing Variables

If a mandatory variable is missing, the runtime should report the missing setting name and expected source without printing secrets or sensitive values.

### 19.4. Effective Configuration

An inspect command can show effective values and the provenance of each setting:

~~~bash
dsl host inspect catalog --environment staging
~~~

Output must redact secrets and never leak credentials.

## 20. Host Applications and Extension Lifecycles

When a DSL is embedded inside a host application, configuration also covers how extensions are loaded and operated.

### 20.1. Registration

The host application can register adapters, connectors, or DSL modules:

~~~text
hostApplication "order-platform" {
    extensions {
        load("pricing-adapter")
        load("catalog-connector")
    }
}
~~~

### 20.2. Lifecycle

Extensions may have `initialize`, `start`, `ready`, `stop`, and `dispose` phases. Host config must define initialization order and inter-extension dependencies.

### 20.3. Configuration Injection

The host application can supply configuration contexts or service registries to extensions. Extensions must declare their required settings and reasonable defaults.

### 20.4. Dependency Injection

An adapter may require an HTTP client, logger, or credential provider. The host application supplies these dependencies per contract.

### 20.5. Version Compatibility

Extensions must specify supported host API versions. The runtime should reject or warn when an extension requires an incompatible API.

### 20.6. Isolation

Extensions should not implicitly access all host application files, networks, or credentials. Apply least privilege and clear boundaries.

## 21. Host Configuration for Multi-Tenancy

Multi-tenant integration applications may require per-tenant host profiles or endpoints.

### 21.1. Tenant Context

Tenant identity must be obtained from a trusted source and bound to the request context. Never let clients arbitrarily pick tenants if doing so enables cross-tenant data access.

### 21.2. Tenant-Specific Endpoints

Some SaaS platforms issue dedicated endpoints per tenant or region. The host resolver can map tenant IDs to registered endpoints.

### 21.3. Tenant-Specific Credentials

Credentials must be separated by tenant and scope. Avoid sharing a single token with access to all tenants unless strictly needed.

### 21.4. Isolation

Connection pools, caches, and retry state may need per-tenant isolation to prevent data leakage or noisy-neighbor issues.

### 21.5. Configuration Drift

When a tenant's host profile changes, version and audit it so you know which configuration earlier requests used.

## 22. Host Configuration in Containers and the Cloud

In container/cloud environments, a host may be a service name, pod, VM, load balancer, or managed endpoint.

### 22.1. Container Ports vs. Service Ports

A container may listen on port 8080 while its service exposes port 80 or 443. Distinguish container port, service port, and external port.

### 22.2. Environment Variable Injection

Orchestrators can inject hosts, ports, or secret references into containers. Configuration must validate injected values and avoid baking environment specifics into container images.

### 22.3. Service Mesh

A service mesh can handle mTLS, routing, retries, and telemetry in sidecars or the data plane. Clarify which responsibilities belong to the application and which belong to the mesh to avoid conflicting configs.

### 22.4. Ingress and Gateways

Ingress controllers or API gateways provide external entry points. Host config must align hostnames, certificates, routes, and backend services.

### 22.5. Cloud Endpoints

Managed databases, queues, or APIs typically have dedicated endpoints. Avoid inferring endpoints from resource naming conventions when cloud providers can change formats; use official outputs or service discovery.

## 23. Validating Host Configuration

Host configuration must be validated before deployment or before starting clients/servers.

### 23.1. Structural Validation

Check allowed fields, required fields, and nested block schemas.

### 23.2. Type Validation

Examples:

- Port must be an integer.
- Timeout must be a positive duration.
- Enabled must be a boolean.
- Hostname must be a valid string or host type.

### 23.3. Constraint Validation

Ports within valid range; non-negative timeouts; properly formatted paths; pool sizes within bounds.

### 23.4. Cross-Field Validation

Examples:

- HTTPS requires an appropriate TLS profile or certificate.
- mTLS requires client certificates and trust configuration.
- Port 443 alone does not prove TLS is enabled.
- If proxy TLS termination is enabled, the backend protocol must be declared.
- If health checks are enabled, paths and intervals must be valid.

### 23.5. Environment Validation

Verify production does not use `localhost`, does not disable certificate verification, and contains no literal credentials in source.

### 23.6. Reachability Checks

Reachability is a runtime or preflight check: DNS resolves, TCP connects, and the endpoint responds. This is not static schema validation because results depend on the network and timing.

### 23.7. Validation Phases

~~~text
Parse DSL
   |
   v
Validate schema and types
   |
   v
Resolve environment and secrets
   |
   v
Validate cross-field policy
   |
   v
Optional network preflight
   |
   v
Start integration
~~~

## 24. Diagnostics and Effective Configuration

Error messages must report which field failed, what value was received, what was expected, and the configuration source when possible.

Example:

~~~text
host/catalog/tls.verifyServerCertificate:
  production profile must not disable certificate verification

host/catalog/endpoint.port:
  expected integer between 1 and 65535; found 70000

host/catalog/auth.clientSecret:
  secret reference could not be resolved
~~~

### 24.1. Source Locations

If an invalid value came from a DSL file, diagnostics should point to the line and column. If from an environment variable, show the variable name and profile.

### 24.2. Config Provenance

An effective value may originate from defaults, a shared profile, an environment file, or a runtime override. Recording provenance explains why a host uses a particular port or timeout.

### 24.3. Redaction

Inspect commands and diagnostics must never print passwords, tokens, private keys, or secret values.

### 24.4. Warnings and Errors

A missing hostname or invalid port may be an error. Using a legacy hostname or an expiring TLS certificate may be a warning per policy. Severities should be consistent.

## 25. Observability for Host Integration

Once hosts are configured, connection quality and operational behavior must be observable.

### 25.1. Logging

Logs can record host identity, route, status code, latency, and correlation ID. Never log Authorization headers or secrets.

### 25.2. Metrics

Useful metrics:

- Connection attempts and failures.
- DNS lookup latency.
- TLS handshake failures.
- Request latency.
- HTTP status code distribution.
- Active connections.
- Retry counts.
- Circuit breaker state.
- Health check status.

### 25.3. Distributed Tracing

Trace spans can capture service name, destination host, protocol, and request correlation. Avoid placing PII or credentials in span attributes.

### 25.4. Host Identity in Telemetry

Use stable logical service names rather than dynamic IPs as primary labels. IPs can be captured in detailed traces when needed for debugging, while high-cardinality metric labels waste resources.

### 25.5. Alerting

Alerts can trigger on error rates, latency percentiles, TLS expiry, DNS failures, or circuit breaker open durations.

## 26. Troubleshooting Host Connections

When an integration fails to connect to a host, isolate the failing layer instead of changing multiple settings at once.

~~~text
Configuration
    |
    v
DNS resolution
    |
    v
Network route / Firewall
    |
    v
TCP connection
    |
    v
TLS handshake
    |
    v
HTTP / Application protocol
    |
    v
Authentication
    |
    v
Authorization / Business response
~~~

### 26.1. DNS Errors

Check hostname, DNS zones, resolvers, search suffixes, and record TTLs. Never "fix" DNS misconfigurations by hardcoding IPs.

### 26.2. Connection Refused

Usually means the host is reachable, but no process is listening on that port or a firewall actively rejects packets. Check bind address, listen port, and service status.

### 26.3. Connection Timeouts

May stem from routing, firewalls silently dropping packets, unresponsive endpoints, or network congestion. Distinguish connect timeouts from request timeouts.

### 26.4. TLS Handshake Failures

Check certificate chains, expiry, hostnames/SANs, trust stores, TLS versions, client certificates, and system clock time.

### 26.5. HTTP 401 and 403

401 typically indicates missing or invalid authentication. 403 indicates the identity was recognized but lacks permissions. Inspect token issuer, audience, scopes, roles, and policies.

### 26.6. HTTP 404

May be caused by wrong base paths, routes, API versions, or reverse proxy rewrites.

### 26.7. HTTP 502, 503, and 504

These typically involve gateway or backend availability. Inspect upstream health, proxy routes, timeouts, and service discovery.

### 26.8. Wrong Advertised Host

The application may emit redirects or absolute URLs pointing to an internal hostname unreachable from clients. Inspect forwarded headers and advertised endpoints.

## 27. Security Considerations

Host configuration dictates where applications connect and which ports open. Misconfiguration can expose internal services, connect to unintended hosts, or weaken authentication.

### 27.1. Minimal Binding

Bind only to required interfaces. Do not listen on all interfaces by default if a service only needs local access.

### 27.2. TLS Verification

Never disable certificate verification in production. If a certificate is untrusted, fix the trust chain or certificate deployment.

### 27.3. Egress Allowlists

Outbound integrations can restrict allowed hosts or domains. This mitigates SSRF and unintended endpoint connections.

### 27.4. SSRF

If hostnames or URLs come from untrusted input, attackers may force services to call localhost, metadata endpoints, or internal networks. Validate schemes, hostnames, resolved IPs, redirects, and network egress.

### 27.5. DNS Rebinding

A hostname can resolve to different addresses over time. For sensitive flows, check both DNS resolution results and the actual connected address per policy.

### 27.6. Credential Scope

Credentials should carry least privilege for the required host and API. Never reuse an administrative credential across all integrations.

### 27.7. Configuration Injection

Never concatenate untrusted values into DSL source or shell commands. Use parsers and typed APIs; escape/validate according to context.

### 27.8. Network Segmentation

Internal services should live in appropriate network segments. Internal hostnames do not replace firewalls, authorization, or workload identity.

## 28. Host Configuration Lifecycle

Host configuration follows a lifecycle from declaration to operations:

1. Define: declare the host in the DSL.
2. Resolve: combine profiles, environment settings, and secret references.
3. Validate: verify schemas, policies, and cross-field constraints.
4. Provision: create network resources or listeners if needed.
5. Start: initialize clients/servers and connection pools.
6. Observe: monitor health, latency, and errors.
7. Rotate: update certificates, credentials, or endpoints.
8. Drain: stop accepting new requests and finish running requests.
9. Stop: close listeners, connections, and resources.

### 28.1. Graceful Shutdown

Servers should stop accepting new requests, wait for active requests within a window, close connections, and release resources. Shutdown timeouts must align with orchestrator termination grace periods.

### 28.2. Dynamic Reload

Some settings can reload safely, such as log levels or endpoint profiles. Others require a restart, such as bind addresses or certain TLS providers. The DSL/runtime must specify which fields support hot reload.

### 28.3. Atomic Configuration Updates

When changing interrelated values, apply them together as a consistent configuration version. Avoid half-old, half-new states such as a new certificate paired with an outdated trust profile.

### 28.4. Configuration Versioning

Tagging host profiles with versions or revisions tracks which configuration an instance runs and supports configuration rollback.

## 29. Comprehensive Example: Host Client and Server

An integration service both accepting inbound requests and calling a catalog API:

~~~text
application "order-integration" {
    environment = env("APP_ENV", default = "development")

    server "inbound" {
        bindAddress = "0.0.0.0"
        port = 8080
        advertisedEndpoint = "https://orders.example.com"
        tlsTermination = "gateway"

        route "/webhooks/orders" {
            handler = "orderWebhook"
            authentication = "signed-webhook"
        }

        healthCheck {
            liveness = "/health/live"
            readiness = "/health/ready"
        }
    }

    client "catalog" {
        endpoint {
            scheme = "https"
            hostname = env("CATALOG_HOST")
            port = 443
            basePath = "/api/v2"
        }

        tls {
            verifyServerCertificate = true
            trustProfile = "internal-ca"
        }

        auth {
            type = "oauth2-client-credentials"
            clientId = "order-integration"
            clientSecret = secretRef("catalog/client-secret")
            scope = ["catalog.read"]
        }

        connection {
            connectTimeout = 2s
            requestTimeout = 8s
            maxConnections = 40
            keepAlive = true
        }

        retry {
            maxAttempts = 3
            initialDelay = 200ms
            maxDelay = 2s
            retryOn = ["TIMEOUT", "HTTP_503"]
        }
    }
}
~~~

In this example:

- The server binds port 8080 and is exposed by a gateway over HTTPS.
- The webhook route uses its own authentication scheme.
- The `catalog` client calls an outbound endpoint over HTTPS.
- TLS certificate verification is enabled.
- The OAuth client secret is fetched from a secret manager.
- Timeouts, connection pool settings, and retries are declared explicitly.
- Liveness and readiness endpoints are separated.

Before running, the validator resolves the environment, checks hostnames, ports, secret references, TLS profiles, and timeout values. Runtime preflight checks can verify DNS and reachability if policy requires.

## 30. Example: Environment-Specific Host Profiles

Shared host profiles can be separated from environment-specific values:

~~~text
hostProfile "catalog-default" {
    scheme = "https"
    port = 443
    basePath = "/api/v2"
    connectTimeout = 2s
    requestTimeout = 8s
    verifyServerCertificate = true
}

environment "development" {
    host "catalog" extends hostProfile("catalog-default") {
        hostname = "localhost"
        port = 8443
        trustProfile = "developer-ca"
    }
}

environment "production" {
    host "catalog" extends hostProfile("catalog-default") {
        hostname = "catalog.internal.example.com"
        trustProfile = "production-ca"
        auth = credentialRef("catalog-production")
    }
}
~~~

When inheritance or profile composition exists, the DSL must define which values override, whether collections replace or append, which mandatory fields cannot be omitted, whether secret references inherit, and how to inspect the effective configuration.

## 31. Common Mistakes

**Confusing bind address with advertised address.** A server may listen on `0.0.0.0:8080` while clients must connect to an HTTPS domain on port 443.

**Using localhost in deployment configs.** `localhost` inside a container or host refers to that container/host itself, not a developer machine or another service.

**Hardcoding dynamic IPs.** IPs change on restarts, scaling, or regional shifts; hostnames or service discovery are usually better.

**Packing everything into an unvalidated URL.** Separating scheme, hostname, port, and base path catches errors early and simplifies overrides.

**Disabling TLS verification to fix certificate errors.** This hides trust-chain bugs and permits connecting to spoofed hosts.

**Trusting forwarded headers from arbitrary clients.** Attackers can spoof hosts or source IPs if the application does not restrict trusted proxies.

**Not distinguishing connect timeout from request timeout.** A request may connect rapidly yet take a long time to process, or vice versa.

**Retrying non-idempotent operations.** Retrying order creation or charges can duplicate side effects without idempotency keys.

**Leaving credentials in DSL source.** Secrets can be committed, copied into artifacts, or leaked in logs.

**Treating health checks as business APIs.** Health endpoints should stay simple, stable, and leak no internal details.

**Ignoring config precedence.** Effective values can differ from expectations when environment variables override profiles.

**Ignoring route precedence.** Two overlapping routes can steer requests to the wrong backend.

**Not recording effective configuration.** During incidents, operators cannot tell which profile/revision an instance is running.

## 32. Key Takeaways

- "Host" can refer to a host application, network host, or URL hostname; clarify meaning by context.
- Host configuration describes identity, binding, advertised endpoints, protocols, TLS, routing, authentication, and connection policies.
- The bind address is where a server listens; the advertised address is what clients connect to.
- DNS and service discovery locate dynamic hosts; TTLs and caches affect failover.
- Endpoints should be modeled with scheme, hostname, port, and base path.
- Outbound clients and inbound servers have distinct configuration groups.
- TLS requires certificate chains, hostname verification, trust policies, and rotation processes.
- Reverse proxies and load balancers affect routing, forwarded headers, timeouts, and advertised URLs.
- Authentication verifies identity; authorization governs access permissions.
- Secrets must be referenced from a secret manager, never hardcoded in DSLs.
- Timeouts, retries, circuit breakers, and connection pools must coordinate to bound resources.
- Liveness, readiness, and startup checks serve different purposes.
- Environment profiles and configuration precedence must be clear and traceable.
- Static validation must be separated from environment-dependent network preflight checks.
- Host configuration must guard against SSRF, DNS rebinding, credential exposure, and network misconfiguration.
- Host configurations have a lifecycle: resolve, validate, start, observe, rotate, drain, and stop.

## 33. Self-Check Questions

1. What meanings can "host" have in application integration?
2. Distinguish host application, network host, and hostname in a URL.
3. How do bind addresses and advertised addresses differ?
4. Why should `localhost` not be used by default in production configs?
5. How do DNS resolution, TTL, and service discovery affect connectivity?
6. What components make up an HTTP endpoint?
7. How does HTTPS differ from HTTP, and how are TLS certificates verified?
8. Whose certificates are used in Mutual TLS?
9. What problems do reverse proxies and load balancers solve?
10. Why should forwarded headers be trusted only from trusted proxies?
11. Distinguish inbound server and outbound client configuration.
12. How do authentication and authorization differ?
13. Why should secrets be referenced rather than hardcoded in a DSL?
14. How do connect timeout, request timeout, read timeout, and idle timeout differ?
15. How do retries, exponential backoff, idempotency, and circuit breakers coordinate?
16. What different purposes do liveness and readiness checks serve?
17. What problem does configuration precedence solve when multiple config sources exist?
18. Which validations can run statically, and which checks require network preflight?
19. List security risks when hostnames or URLs originate from untrusted input.
20. Design a host configuration for an API that both receives webhooks through a gateway and calls an internal service using OAuth and mTLS.
