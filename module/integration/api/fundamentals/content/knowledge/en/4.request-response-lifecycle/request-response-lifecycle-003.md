# Distinguishing Network Addresses, Service Addresses, and Resource Identifiers

When an application calls an API, we often see a URL like `https://api.warehouse.example/v1/warehouses/WH-HCM/inventory/SKU-101` and casually say "the client calls the warehouse server." In reality, **three types of information must be kept separate**: the address used to connect over the network, the address used to access a service, and the identifier of the business resource the client wants to operate on. Confusing these layers causes API designs to couple to machine addresses, misroute calls, leak internal details, or mishandle errors.

In the **INTEGRATION_API_FUNDAMENTALS** module, an API is viewed as a **communication contract between systems**. This lesson belongs to the chapter **Request–Response Lifecycle and Network Failure Boundaries** and helps you accurately read request–response paths and identification data in HTTP, as well as make sound integration choices around security, reliability, performance, and compatibility.

Running example: a **sales application** asks the **warehouse service** for the available stock of item code `SKU-101` at warehouse `WH-HCM`. The `.example` domain names and illustrative IP addresses below are not live infrastructure.

## 1. Three distinct concepts

| Concept | Question it answers | Example | Who typically uses it? |
| --- | --- | --- | --- |
| **Network address** | To which network endpoint do packets or connections go? | IPv4 `203.0.113.10`, IPv6 `2001:db8::10`; with TCP add port `:443` | Operating system, network, proxies, load balancers |
| **Service address/endpoint** | Which API capability do we want to access, and through which entry point? | `https://api.warehouse.example/v1` or internal name `inventory.internal.example:8080` | Integrating applications, service discovery config, gateways |
| **Resource identifier** | Which business entity is being queried or acted upon? | `/v1/warehouses/WH-HCM/inventory/SKU-101`; code `SKU-101` in business data | API consumer, API provider, data model |

**Core relationships:**

- A network address specifies a **connection destination** at the transport layer; it does not by itself describe business logic.
- A service address specifies **how to locate a capability** according to system conventions, and may point to a gateway or a pool of instances.
- A resource identifier specifies **what is being accessed** within the identifier space published by the API contract.

An HTTP URL typically **combines information to locate the service and the resource** in the same string. Therefore, separating them here means separating **roles and levels of abstraction**, not demanding that each layer have a completely independent string.

### Example of reading a call layer by layer

```text
Client wants: view stock of SKU-101 at WH-HCM

Business identifiers:      warehouseId = WH-HCM; sku = SKU-101
Resource path:             /v1/warehouses/WH-HCM/inventory/SKU-101
API access address:        https://api.warehouse.example
Selected network endpoint: 203.0.113.10:443 (illustrative)
Internal routing path:     inventory-service -> 10.20.1.24:8080
```

Values on each line can **change independently within contract boundaries**. Moving the service to instance `10.20.1.25` does not turn `SKU-101` into a different resource. Changing the public network route does not require the client to change SKU codes. Conversely, changing the meaning of `SKU-101` can break business logic even if the IP and URL do not change at all.

## 2. Network address: where connections are established

### 2.1. IP, port, and transport protocol

An **IP address** identifies a destination at the network layer within a routing context. IPv4 is typically written in dotted-decimal notation, e.g., `203.0.113.10`; IPv6 is typically written with colons, e.g., `2001:db8::10`. Both examples belong to ranges reserved for technical documentation.

With TCP or UDP connections, a **port** selects the appropriate listener on that IP address:

```text
203.0.113.10:443           Illustrative IPv4 and TCP/UDP port
[2001:db8::10]:443        IPv6 in brackets when paired with a port
10.20.1.24:8080           Internal address of a service instance
```

Port `443` is the typical default for HTTPS and `80` for HTTP; applications may use other ports. **IP + port still does not tell whether this is the warehouse API or the billing API**, because a gateway can route by HTTP host/path or TLS information. Alongside IP/port, the **transport protocol** (TCP vs. UDP/QUIC) must also be considered when describing a connection endpoint; the same port number on two protocols does not mean the same connection.

### 2.2. One IP does not correspond to one service

In practice, there are many **one-to-many** relationships:

- **One IP, multiple services:** a reverse proxy accepts HTTPS on one IP and routes by host such as `api.warehouse.example` or `api.billing.example`, or by path `/inventory` and `/payments`.
- **One service, multiple IPs:** a domain name can return multiple addresses; a load balancer or service discovery can select among multiple nodes/instances.
- **One service, multiple internal instances:** pods/containers or hosts change addresses during deployments, autoscaling, and failure replacement.
- **One public IP, multiple backend machines:** NAT, proxies, load balancers, or CDNs hide internal addressing structure.

```mermaid
flowchart LR
    C["Client"]
    N["DNS:<br/>api.warehouse.example"]
    E["Edge / gateway<br/>203.0.113.10:443"]
    I1["Warehouse - instance A<br/>10.20.1.24:8080"]
    I2["Warehouse - instance B<br/>10.20.1.25:8080"]
    P["Payment service<br/>different processing path"]
    C -->|"Service name"| N
    N -->|"Entry point IP"| E
    E -->|"host/path: /v1/warehouses/..."| I1
    E -->|"Load balancing"| I2
    E -->|"host/path of another API"| P
```

Addresses in the diagram are illustrative. A public IP does not always have a single gateway or two instances: the path depends on actual architecture and configuration.

### 2.3. Why should an API contract not be tied to a specific machine IP?

An instance's IP can change on deploy, autoscale, failover, or environment switches. If a consumer hardcodes `10.20.1.24:8080` instead of a stable name/endpoint, an internal deployment can break the integration. Calling an IP directly can also bypass the gateway where authentication, rate limiting, logging, and security policies are enforced.

In some infrastructures, fixed IPs or IP allowlists are still required by network policy. **An IP allowlist is a connectivity constraint**, not a substitute for application identity and business authorization.

## 3. Service address: the access point for a capability

### 3.1. Domain, service name, base URL, and endpoint

A **service address** is usually expressed as a DNS name or a **base URL** in application configuration:

```text
Public base URL:          https://api.warehouse.example/v1
Internal service name:    inventory.internal.example
Specific endpoint:        GET /v1/warehouses/WH-HCM/inventory/SKU-101
```

In this example, `https://api.warehouse.example` is the HTTP **origin** (scheme + host + effective port). `/v1` may be a routing/version prefix in the base URL defined by the contract. The phrase "service address" is not a single standardized HTTP data type: depending on the document, it may mean a **hostname**, **origin**, **base URL**, or an **endpoint URL**. When communicating across teams, state clearly which meaning you are using.

An API endpoint is typically described by **method + path** (plus header/body requirements), such as `GET /v1/warehouses/{warehouseId}/inventory/{sku}`. The method specifies the **action**, while the URI identifies the **target/resource**; the method is not part of the URI.

### 3.2. DNS and service discovery decouple logical names from where code runs

In a typical HTTPS call, the client relies on DNS to resolve the hostname to the edge/gateway IP and then opens a connection. However, DNS does not interpret the meaning of `SKU-101` and does not necessarily point directly to the instance holding that data.

```text
api.warehouse.example
       | DNS / cached result
       v
203.0.113.10 (entry point IP)
       | HTTP routing / load balancing
       v
inventory-service (internal logical name)
       | service discovery / instance selection
       +--> 10.20.1.24:8080
       +--> 10.20.1.25:8080
```

In container/service mesh systems, service discovery may use internal DNS, a registry, or platform-specific mechanisms. **Internal service names** may not be reachable from the Internet. External consumers only need to know the published endpoint and authentication mechanism, not pod addresses.

### 3.3. One hostname can lead to multiple APIs

A gateway may expose:

| URL | Receiving logical service |
| --- | --- |
| `https://api.business.example/v1/inventory/...` | Inventory service |
| `https://api.business.example/v1/orders/...` | Order service |
| `https://api.business.example/v1/payments/...` | Payment service |

These URLs share an origin but have different routes. If the Inventory service moves to a different machine group, the gateway simply updates its internal target; **clients continue using the old public contract** if behavior is unchanged.

Conversely, multiple public names can resolve to the same gateway/IP while carrying different authentication policies, tenants, or versions. Do not infer that two URLs represent the same API just because DNS returns the same IP.

### 3.4. Service addresses across environments

```text
Development: https://api.dev.warehouse.example
Staging:     https://api.staging.warehouse.example
Production:  https://api.warehouse.example
```

All hostnames are fictional. Each environment may have **separate data, credentials, policies, and limits**. Choosing the wrong base URL can create test data in an unintended place or expose credentials. Configure URLs per environment and deployment, verify TLS/hostname, and grant appropriate permissions; never hardcode internal IPs or secrets in source code.

## 4. Resource identifier: the entity the API refers to

### 4.1. A resource is not synonymous with a physical record

An **HTTP resource** is an object or concept identified by a URI for which the API provides representations and behavior. It can be a product, a shopping cart, a stock reservation, a search result set, or the status of a task; it does not have to correspond one-to-one with a database row.

Example resource for "available stock of an SKU at a warehouse":

```text
/v1/warehouses/WH-HCM/inventory/SKU-101
             |                     |
             +-- warehouseId       +-- sku
```

In the context of this example's contract, the pair `(warehouseId, sku)` determines **a specific inventory resource**. Meanwhile, `SKU-101` is the **business identifier of the item code**, which may be used across many systems, warehouses, and URIs. Passing only `SKU-101` cannot automatically indicate which warehouse is being queried unless the contract specifies a default warehouse context.

### 4.2. Distinguishing business ID, URI, and URL

| Form | Example | Meaning |
| --- | --- | --- |
| **Business ID** | `SKU-101` or `res_8472` | Code/key managed by the business domain; by itself it is not necessarily a URL. |
| **Resource path** | `/v1/warehouses/WH-HCM/inventory/SKU-101` | Path within a URL space; requires a corresponding origin to form a full URL. |
| **Absolute URI** | `https://api.warehouse.example/v1/warehouses/WH-HCM/inventory/SKU-101` | Full resource identifier in HTTPS URI form. |
| **URL** | Same HTTPS example above | A type of URI that also provides a means of locating/accessing the resource via the indicated mechanism. |
| **Relative URI reference** | `../inventory/SKU-101` | Must be resolved against a base URI to determine the final target. |
| **URN** | `urn:example:product:SKU-101` | Illustrates a namespace-based identifier URI, which does not automatically provide an HTTP endpoint to call. |

URI is the general concept of a **resource identifier**. A URL is typically a URI that specifies how to locate/access it; a URN identifies by name. Do not assume every URI can be called via HTTP. For HTTP APIs, providers typically publish HTTPS URLs; **changing the IP serving the URL** does not change the resource URI.

### 4.3. A resource may have multiple reference paths

A data source may be accessible via an alias, versioned path, another gateway route, or links returned by the API. However, **two different URIs do not automatically refer to the same resource**. The API must declare that relationship, using redirects or canonical links where appropriate.

Fictional example:

```text
/v1/products/SKU-101
/v1/catalog/items/SKU-101
```

The two paths might be designed to reference the same item, or they might be two different business views. Sharing `SKU-101` is not enough to conclude they are completely equivalent.

**Stable IDs** help integrations avoid coupling business logic to volatile data such as display names, record ordering, or IP addresses. If a business code can be reused or changed over time, the contract must specify the rules and how to reference older records.

## 5. Parsing a URL: which part belongs to the service, and which to the resource?

Consider the illustrative URL:

```text
https://api.warehouse.example:443/v1/warehouses/WH-HCM/inventory/SKU-101?include=reservations#availability
```

| Component | Value | Role |
| --- | --- | --- |
| **Scheme** | `https` | Selects HTTP access over a secure connection. |
| **Host** | `api.warehouse.example` | Name of the service entry point, used in resolution/routing and TLS verification. |
| **Port** | `443` | Destination port; can be omitted because it is the default port for HTTPS. |
| **Path** | `/v1/warehouses/WH-HCM/inventory/SKU-101` | API route and resource identification information per the contract. |
| **Query** | `include=reservations` | Parameter adjusting the representation or read operation per the contract. |
| **Fragment** | `availability` | Client-side reference to part of a representation; **not sent in the HTTP request target**. |

Crucially, **each component has a distinct responsibility**:

- Scheme, host, and port help the client determine the **origin** and establish the access channel; DNS/transport determines which network endpoint to connect to.
- Path and query are interpreted by the application/gateway according to the **contract** to locate the resource, select the operation, or adjust returned data.
- The fragment belongs to client-side referencing and is not sent to the HTTP server.

An actual HTTP/1.1 request sent by a client typically contains the **request target** in path + query form, while the host appears separately:

```http
GET /v1/warehouses/WH-HCM/inventory/SKU-101?include=reservations HTTP/1.1
Host: api.warehouse.example
Accept: application/json
Authorization: Bearer <access-token>
```

For example, `:443` may appear in the URL, yet the `Host` header does not need to include the default port; for non-default ports, the authority usually includes the port. HTTP/2 and HTTP/3 use **pseudo-headers** such as `:method`, `:scheme`, `:authority`, and `:path` instead of the HTTP/1.1 request line. The same logical URL may be represented differently across HTTP versions.

### 5.1. Queries can affect identification or just presentation

There is no universal rule that **every query is only for filtering** or **every query always creates a completely different resource**. The contract must define the semantics:

- `?include=reservations` may only request an expanded representation of the inventory resource.
- `?warehouseId=WH-HCM` on a list endpoint may restrict the result set by warehouse.
- `?cursor=abc&limit=100` may select a page of data.

Even so, the query is **part of the URI**: different strings may be cached, logged, and routed differently according to policy. When defining caching or HTTP request signing, you must account for URI normalization and matching per the contract; do not arbitrarily assume all query variants are equivalent.

### 5.2. Special characters and URI encoding

Path parameters and query parameters must be **properly encoded** according to URI syntax. For example, if an item code contains `/`, concatenating it directly into the path can alter the segments; use a proper URI builder / percent-encoding library rather than manual string concatenation. Servers and gateways may handle `%2F` or path normalization differently; contracts should avoid designing ambiguous identifiers containing delimiter characters.

Hostnames are generally case-insensitive per DNS, but **paths and IDs must not be assumed case-insensitive**. Whether `SKU-101` differs from `sku-101` must be explicitly defined. Queries may be recorded in history and intermediary logs; never pass passwords, tokens, or secrets in the URL.

## 6. Traversing the network while preserving resource meaning

Here is a logical flow for an inventory read call:

```mermaid
sequenceDiagram
    autonumber
    participant C as Sales application
    participant D as DNS
    participant G as Gateway 203.0.113.10:443
    participant S as Inventory service
    participant B as Data store
    C->>D: Look up api.warehouse.example
    D-->>C: 203.0.113.10 (example)
    C->>G: HTTPS GET /v1/warehouses/WH-HCM/inventory/SKU-101
    Note over G: Select service based on host/path
    G->>S: Forward request to selected instance
    Note over S: Read warehouseId + sku per contract
    S->>B: Query available stock for WH-HCM, SKU-101
    B-->>S: availableQuantity = 12
    S-->>G: 200 OK + JSON
    G-->>C: 200 OK + JSON
```

Here:

1. **DNS** only helps find the IP of the access point; it does not understand `warehouseId` or `sku`.
2. **TLS** protects the client–gateway leg and allows the client to verify the target name against a valid certificate; gateway–service hops have their own connection policies.
3. **The gateway** uses hostname, route/path, and other rules to forward the request; it may reject the call itself for auth/quota reasons before the service runs.
4. **The service** understands the resource model, checks permissions, validates data, and retrieves the business result.
5. **The response** returns along the logical path established by the proxy; the client usually does not know the IP of the instance that read the database.

An illustrative response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store
ETag: "inv-WH-HCM-SKU-101-v9"

{
  "sku": "SKU-101",
  "warehouseId": "WH-HCM",
  "availableQuantity": 12,
  "self": "https://api.warehouse.example/v1/warehouses/WH-HCM/inventory/SKU-101"
}
```

The `self` field is a link this example API chooses to provide, **not a mandatory HTTP field**. It gives the consumer a URL to reference the resource without knowing internal IPs and ports. Here, `ETag` is an example of a representation validator; it is not the gateway version or a network address. Cache policies should be verified against privacy requirements and stock volatility.

### 6.1. Creating a new resource: letting the server assign the URI

When creating a reservation, the client usually does not know the server-assigned ID beforehand:

```http
POST /v1/reservations HTTP/1.1
Host: api.warehouse.example
Content-Type: application/json
Authorization: Bearer <access-token>
Idempotency-Key: checkout-0042

{
  "externalOrderId": "checkout-0042",
  "warehouseId": "WH-HCM",
  "sku": "SKU-101",
  "quantity": 2
}
```

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/reservations/res_8472

{
  "id": "res_8472",
  "externalOrderId": "checkout-0042",
  "status": "reserved"
}
```

`Location` in a `201` response may be a relative URI reference or a valid absolute URL. The client should resolve relative URIs against the request URI according to standard rules, rather than assuming `Location` is an IP address or file path. For example, the system should publish URLs/URIs reachable from the consumer; do not put `http://10.20.1.24:8080/...` in `Location` for an Internet client if that address exists only internally.

`externalOrderId` belongs to the sales side, while `res_8472` is issued by the warehouse side. They may correspond one-to-one per contract or have a more complex relationship; **do not share a single ID simply because both systems call it an "order code."**

## 7. When one layer changes, which layers should stay stable?

| Event | Network address | Service address | Resource identifier | What the consumer should do |
| --- | --- | --- | --- | --- |
| Autoscale / instance replacement | Backend IP/port may change | Public URL usually stays the same | Resource URI stays the same | Keep calling the contract URL; do not hardcode instance IPs |
| Switch gateway/CDN | Public IP may change, DNS updates | Hostname and base URL can stay the same | URI stays the same if origin/path unchanged | Respect DNS, connection lifecycle, TLS; do not pin old addresses |
| Change public domain name | IP may stay or change | Base URL changes | Absolute URI may also change | Plan migration, redirects/links, update clients and certificate policies |
| Release `/v2` | Backend may stay the same | Route or version changes | `v2` endpoint URI differs from `v1` | Check semantics/schema and compatibility |
| Rename product display name | Unrelated | Unrelated | ID/URI ideally remains stable | Use durable IDs, do not use display names as keys |
| Merge or split resources | Does not necessarily change | Does not necessarily change | May require new IDs/URIs | Publish mapping, lifecycle, and handling of old links |

"Staying the same" is a **design goal**, not an automatic guarantee. If an API uses hostnames inside absolute URIs, changing the hostname can indeed change URIs. Therefore, API providers need policies for aliases, redirects, version lifecycles, or canonical references to maintain compatibility.

### Reliability when DNS or instance addresses change

DNS has TTLs and multiple caching layers. A client may keep a connection pool open longer than the TTL or continue using previously resolved addresses. During region failovers or migrations, do not expect every client to immediately connect to the new IP the moment DNS records change. Design appropriate HTTP client reconnection, DNS refresh, timeouts, and bounded retries.

**Retries must account for operation semantics.** Automatically retrying a read-only `GET` typically carries less side-effect risk than a transaction-creating `POST`, though rate and load limits still apply. If a `POST` times out after the server commits, changing IPs on retry does not tell you whether the transaction already occurred; you need idempotency or result lookup per the contract.

## 8. Failure boundaries: a wrong address differs from a nonexistent resource

The same phrase "cannot reach the API" can stem from completely different problems.

| Client symptom | Likely layer involved | What to check next |
| --- | --- | --- |
| Cannot resolve `api.warehouse.example` | DNS / service name | Is the name right for the environment, internal/public DNS, resolver and cache |
| Resolves IP but `connection refused` or connect timeout | Network path, port, firewall, upstream | IP/port, routes, connectivity, access allow rules |
| TLS certificate hostname mismatch | Secure connection / service name | Hostname used by client, certificate, SNI, proxy/TLS termination |
| Receives `404 Not Found` | Route mismatch or nonexistent resource | Did the gateway match the right service, are path/version/ID correct, application logs |
| Receives `401` or `403` | Identity / permissions | Credentials, audience/scope, object-level permissions; do not switch IPs to "bypass" errors |
| Receives `502`, `503`, `504` | Proxy/gateway or service/dependencies | Upstream health, gateway–service connectivity, timeouts, logs/traces across hops |
| Receives `200` but data from another warehouse | Resource identifier / business semantics | `warehouseId`, mapping, tenant context, permission and data checks |
| Client times out after sending `POST` | Response hop or server processing | Outcome **unknown**; look up status/idempotency before retrying |

In particular, **`404` does not mean "the IP does not exist"**: if an HTTP `404` is received, an HTTP component processed the request and returned a response. It may be that the gateway did not recognize the route or the service did not find the resource. Tracking IDs, logs, and correlation are needed to distinguish the source.

### 8.1. How to investigate a routing issue

In a real environment with proper access, diagnostic steps typically include:

1. Confirm the exact URL the application is using, including scheme, hostname, port, path, query, and version.
2. Check whether DNS returns a valid address for the **intended environment**; verify whether there is a proxy/VPN or internal service discovery.
3. Test connectivity and TLS to the published hostname; inspect certificate errors, timeouts, and redirects.
4. Correlate HTTP status, headers, and request ID/trace ID across client, gateway, and service.
5. Verify that the business resource actually exists, the client has permission, and the ID belongs to the right tenant/warehouse.

Illustrative commands showing what questions to ask (`.example` hostnames are reserved for documentation, not live endpoints):

```bash
# Check name resolution from the client's runtime environment
nslookup api.warehouse.example

# Inspect TLS connection, request, response, and headers when testing
curl --verbose --include \
  --header 'Accept: application/json' \
  'https://api.warehouse.example/v1/warehouses/WH-HCM/inventory/SKU-101'
```

When sharing `curl --verbose` output, redact tokens, cookies, personal data, and sensitive infrastructure details. Diagnostic results from **your workstation** may differ from the application server due to different DNS, proxies, firewalls, and network configurations. DNS returning an IP does not prove the application or business endpoint is healthy.

## 9. Security and compatibility at each layer

### 9.1. Domain names and TLS are not business guarantees

HTTPS protects the established connection leg and enables verifying the certificate against the target name. With multiple websites sharing one IP, TLS/SNI and the HTTP `Host`/`:authority` header help the respective layers choose the right hostname/virtual host. However, a valid TLS connection **does not prove the caller is authorized to read `SKU-101` of `WH-HCM`**. The server must still authenticate, authorize per resource, and restrict returned data.

When using a reverse proxy, headers such as `Forwarded`, `X-Forwarded-Host`, and `X-Forwarded-For` can tell the application about the external request. **Do not trust values sent directly by the client**: use them only per trusted-proxy configuration to avoid host/client IP spoofing and generating incorrect response URLs.

### 9.2. Do not let deployment addresses leak into the public contract

A response such as `Location: http://10.20.1.24:8080/v1/reservations/res_8472` is usually a sign of a **leaked internal URL**, which may be unreachable by external consumers. Providers should generate public links from canonical origin configuration or trusted reverse proxy mechanisms. Never blindly take the caller-supplied `Host` header to build absolute URLs without validating allowed hosts.

In multi-tenant designs, even when the resource URI is syntactically valid, the server must verify permissions on the **specific resource**. Avoid vulnerabilities where changing `warehouseId` in the path lets a caller view another partner's inventory.

### 9.3. Version and contract management

The version in `/v1` is a way to express the **API version**, and does not mean:

- the IP address or gateway is version 1;
- the inventory record is at version 1;
- every backend system has deployed the same version;
- `/v2/...` and `/v1/...` necessarily have the same semantics.

An API needs a compatibility strategy: changing IPs/instances is usually a deployment change; changing hostnames/paths/schemas can be a contract change requiring notice, testing, redirects, or parallel support. Resource IDs and error codes stored by consumers must also be considered when upgrading.

## 10. Practice: accurately classifying fields

Suppose a client sends the request:

```http
GET /v1/warehouses/WH-HCM/inventory/SKU-101?include=metadata HTTP/1.1
Host: api.warehouse.example
Accept: application/json
Authorization: Bearer <access-token>
```

At call time, DNS returns `203.0.113.10`. The gateway forwards to instance `10.20.1.25:8080`. The API returns `200 OK` with data for `SKU-101` of `WH-HCM`.

**Question 1. Which are network addresses, and which is the service address?**  
`203.0.113.10:443` is the illustrative public network connection endpoint; `10.20.1.25:8080` is the internal instance address. `https://api.warehouse.example` is the service access origin; the hostname is the input for DNS and routing.

**Question 2. Which is the resource identifier?**  
The path `/v1/warehouses/WH-HCM/inventory/SKU-101` selects the resource per the contract. The business ID pair `WH-HCM` and `SKU-101` provides semantic identification; the query `include=metadata` modifies the representation per defined rules.

**Question 3. If the instance changes to `10.20.1.26`, does the client have to change its URL?**  
No, if the service name and gateway continue routing properly per the contract. This is the benefit of decoupling logical addresses from deployment addresses.

**Question 4. If calling the URL returns `200` but for the wrong warehouse, should you fix DNS first?**  
There is no basis to prioritize DNS. Check the path, `warehouseId` mapping, tenant, authorization policies, and server-side data because the request already reached an HTTP component that returned a response.

**Question 5. If `GET` returns `404`, can you conclude the SKU does not exist?**  
Not yet. `404` could be caused by a gateway routing mismatch, wrong version/path, missing permissions causing the server to hide the resource, or the resource genuinely not existing. Cross-check the contract and logs/traces to determine which.

**Question 6. Does appending `#availability` to the URL tell the server to read only the availability section?**  
No. The fragment `#availability` is not sent in the HTTP request target. To select what data the server returns, use path, query, or headers per the contract.

## Key Takeaways

A **network address** specifies which connection endpoint a request is delivered to (IP, port, protocol). A **service address** specifies the name/endpoint through which the API is published, potentially involving DNS, gateways, and service discovery. A **resource identifier** specifies which business entity the API is reading or modifying, typically represented by a URI along with meaningful business keys.

The three layers are related but not interchangeable: **changing an IP does not mean changing a resource**, **sharing an IP does not mean sharing a service**, and **a valid URL does not guarantee valid permissions or correct business data**. A sound integration contract keeps public URLs and resource semantics stable as infrastructure changes, while clearly specifying routing, authentication, error handling, timeouts, and result verification across requests and responses.
