# Network Restrictions, Proxies, and Protecting Administrative Endpoints

Securing Elasticsearch begins with restricting who can open connections to nodes, and then controlling which REST APIs they may invoke. The HTTP interface serves REST APIs for applications and operational tools; the transport interface handles binary communication between cluster nodes. These two interfaces differ in purpose, protocol, and client groups. Open only the necessary network paths, encrypt connections, authenticate callers, and grant least privilege to every role.

This lesson belongs to the **Security** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. It covers separating HTTP and transport networks, configuring bind and publish addresses, firewalls/security groups, TLS for clients and node-to-node traffic, placing reverse proxies/load balancers/ingress, preventing client sniffing from bypassing proxies, restricting privileges on administrative REST APIs, and verifying access across network zones.

Elasticsearch does not expose a separate REST port dedicated solely to administration. Search, indexing, cluster settings, node information, security, snapshot, and other administrative APIs all share the HTTP interface. Therefore, network policy, proxy routing, and role-based access control (RBAC) must work together. A proxy reduces exposure, but Elasticsearch permissions remain the decisive layer governing whether a caller can execute an operation.

## 1. Goals and Threat Model

A cluster can be exposed through several vectors:

- The HTTP port is open to the Internet or untrusted user networks.
- The transport port is exposed beyond the nodes that need to communicate.
- A reverse proxy forwards all REST APIs to applications without authorization checks.
- Clients can bypass the proxy by connecting directly to node addresses.
- Nodes advertise internal publish addresses or addresses unreachable from clients.
- TLS is disabled, certificates are unverified, or credentials travel over unencrypted connections.
- Applications use the `elastic` account or a role with cluster administrative privileges.
- Administrative endpoints are protected by a URL allowlist without Elasticsearch RBAC.
- Load balancers unsafe-retry write requests or cache responses containing sensitive data.

The defense model must answer four questions:

1. **Who can connect?** Firewalls, security groups, private networks, VPNs, ingress, and IP filtering.
2. **Which interface receives the connection?** HTTP REST or internal transport.
3. **Is the connection authenticated and encrypted?** TLS, mTLS, username/password, API keys, or identity providers.
4. **What can the caller do after connecting?** Cluster privileges, index privileges, and permissions on specific data streams/indices.

Never treat "having no public URL" as sufficient security. A service reachable only on a private network still requires authentication, TLS, and least privilege because internal workloads can be compromised.

## 2. Target Network Architecture

A common self-managed model has three zones:

~~~mermaid
flowchart TB
    subgraph TRUSTED_CLIENTS["Client networks"]
      APP["Application services"]
      KIB["Kibana / operators"]
      ING["Ingest agents"]
    end
    subgraph EDGE["Edge / access zone"]
      LB["Firewall + reverse proxy / load balancer"]
      VPN["VPN / bastion for administrators"]
    end
    subgraph ES_HTTP["Elasticsearch HTTP subnet"]
      ES1["Node 1 HTTP :9200"]
      ES2["Node 2 HTTP :9200"]
    end
    subgraph ES_TRANSPORT["Elasticsearch transport subnet"]
      T1["Node 1 transport :9300"]
      T2["Node 2 transport :9300"]
    end
    APP --> LB
    KIB --> LB
    ING --> LB
    VPN --> LB
    LB --> ES1
    LB --> ES2
    ES1 <--> T1
    ES2 <--> T2
    T1 <--> T2
~~~

Principles:

- Applications and tools access the REST API via the HTTP interface, usually through a private endpoint or reverse proxy.
- Only Elasticsearch nodes and configured remote-cluster systems need connectivity to the transport interface.
- Administrators connect from a VPN/bastion or dedicated management network.
- Never route the Internet directly to Elasticsearch nodes.
- If applications are permitted to reach HTTP nodes directly on a private network, still enforce TLS, authentication, and RBAC.
- Do not use one broad network rule for both HTTP and transport merely because they reside on the same host.

You can place a reverse proxy at the edge zone and an internal load balancer in front of HTTP nodes. For small clusters, the proxy can forward directly to nodes; for larger clusters, consider health checks, connection reuse, and load distribution.

## 3. Distinguishing the HTTP Interface and Transport Interface

Each Elasticsearch node has two primary network interfaces:

| Interface | Protocol | Common Default Port | Used For |
| --- | --- | ---: | --- |
| HTTP | HTTP/HTTPS | 9200 | REST APIs from applications, Kibana, Logstash, Elastic Agent, and operational tools |
| Transport | TCP with Elasticsearch binary protocol | 9300 | Inter-node communication within the cluster |
| Remote cluster client | Per configured connection mode | May use 9443 in corresponding mode | Remote cluster connections when the feature is configured |

The HTTP interface and transport interface are not interchangeable. An HTTP reverse proxy does not proxy the transport protocol. Never forward port 9300 through a standard HTTP reverse proxy.

Default ports are starting points, not reasons to open wide firewall rules. Elasticsearch can use port ranges by configuration; in production, specify exact ports and permitted sources. For master-eligible nodes, configure transport.port as a single explicit port per deployment guidelines.

### 3.1. Network Flows to Allow

| Source | Destination | Port | Policy |
| --- | --- | ---: | --- |
| Application subnet | Reverse proxy/API endpoint | 443/TCP | Allow from application sources |
| Kibana/ingest subnet | HTTP endpoint | 443 or 9200/TCP | Allow only required sources |
| Reverse proxy | Elasticsearch HTTP nodes | 9200/TCP | Allow within private subnet |
| Elasticsearch node | Elasticsearch node | 9300/TCP | Allow between cluster member nodes |
| Admin VPN/bastion | Admin proxy or HTTP endpoint | 443/9200/TCP | Allow for administrative groups |
| Untrusted Internet | Elasticsearch nodes | 9200/9300/TCP | Deny |
| Application subnet | Elasticsearch transport | 9300/TCP | Deny when applications do not use transport protocol |

If using remote clusters, open only paths matching the selected connection mode and actual publish addresses. Never open transport or remote-cluster ports to the entire client subnet.

### 3.2. Why Never Expose the Transport Port to Applications?

The transport interface uses an internal protocol with sensitive capabilities in the cluster architecture. Transport connections can participate in shard communication, cluster coordination, and internal operations. An untrusted entity capable of connecting to or interfering with transport traffic can severely impact data and the cluster.

Modern applications should use the Elasticsearch REST API over HTTP(S). Open transport only to cluster nodes and designed cluster-to-cluster use cases.

## 4. Bind Address and Publish Address

These two concepts answer distinct questions:

- **Bind address**: which network address the node listens on for connections.
- **Publish address**: which address the node advertises for clients or other nodes to connect to.

A node can bind to a wildcard address while publishing a specific address. It can also bind and publish different addresses when the host has multiple network interfaces.

### 4.1. Common Settings

| Setting | Role |
| --- | --- |
| `network.host` | Configures addresses for both HTTP and transport in simple cases |
| `http.host` | Configures HTTP address independently |
| `transport.host` | Configures transport address independently |
| `http.bind_host` | Address the node listens on for HTTP |
| `http.publish_host` | HTTP address the node advertises |
| `transport.bind_host` | Address the node listens on for transport |
| `transport.publish_host` | Transport address the node advertises |
| `http.port` | HTTP port |
| `transport.port` | Transport port |

`network.host` is concise when both interfaces share the same address. When HTTP and transport sit on different subnets, use separate settings for each interface.

### 4.2. Example: Node with Two Network Interfaces

Example node with HTTP IP `10.20.10.11` and transport IP `10.20.20.11`:

~~~yaml
# elasticsearch.yml - example for one node
http.host: 10.20.10.11
http.port: 9200

transport.host: 10.20.20.11
transport.port: 9300
~~~

In this configuration:

- Reverse proxies or allowed clients reach the HTTP subnet at `10.20.10.11:9200`.
- Elasticsearch nodes reach the transport subnet at `10.20.20.11:9300`.
- Firewalls must still restrict sources; binding to a private IP does not replace a firewall.
- Publish addresses must resolve and be reachable from the exact client/node groups that use them.

### 4.3. Avoid Uncontrolled Wildcard Binding

`0.0.0.0` means listening on all IPv4 interfaces. It does not automatically enable authentication or TLS and can expose the service on more networks than intended.

Elasticsearch security auto-configuration can add `http.host: 0.0.0.0` to `elasticsearch.yml`. Therefore, inspect the effective configuration and actual firewall rules; never assume it always binds only to localhost after installation.

If wildcard binding is needed in containers or Kubernetes, control exposure with Services, NetworkPolicies, security groups, ingress, and TLS. Never use wildcard binding as a substitute for network design.

### 4.4. Publish Address and Client Sniffing

Some Elasticsearch clients can sniff the cluster to retrieve the node list and connect directly to publish addresses. This is useful when clients are permitted to connect directly to nodes, but can break proxy/load balancer architectures.

If clients may only go through a reverse proxy, publish addresses returned by Elasticsearch can cause clients to bypass the proxy and connect directly to nodes. In this case:

- Use a stable proxy/load balancer endpoint.
- Disable sniffing in the client.
- Do not advertise internal node addresses to clients outside.
- Re-check client configuration after changing topology or DNS.

If you want to use sniffing, design the network so clients can reach all advertised HTTP publish addresses while still enforcing firewalls and TLS on every node. Never enable sniffing merely to make clients automatically "find healthy nodes."

## 5. Firewalls, Security Groups, and Network Policies

Network ACLs should be defined by source, destination, port, protocol, and purpose. Use specific subnets or security groups instead of broad IP ranges.

### 5.1. Segmentation Rules

- The HTTP subnet receives traffic only from proxies, Kibana, ingest services, or approved applications.
- The transport subnet receives traffic only from cluster member nodes and required remote cluster connections.
- The admin subnet receives traffic only from VPN/bastion.
- Cloud/Kubernetes management planes are controlled separately.
- Egress from Elasticsearch nodes must also be reviewed, especially for remote repositories, monitoring, remote clusters, or external services.

### 5.2. Host Firewalls and Cloud Firewalls

You can use host firewalls, cloud security groups, VPC firewalls, Kubernetes NetworkPolicies, or a layered combination. A host rule cannot compensate for an overly permissive security group; conversely, a tight security group does not protect lateral traffic inside a subnet if host networking is too open.

Illustrative firewall logic:

~~~text
ALLOW app-subnet -> proxy-subnet TCP/443
ALLOW proxy-subnet -> elasticsearch-http-subnet TCP/9200
ALLOW elasticsearch-node-subnet -> elasticsearch-node-subnet TCP/9300
ALLOW admin-vpn-subnet -> admin-proxy TCP/443
DENY  untrusted-networks -> elasticsearch-subnets TCP/9200,9300
DENY  app-subnet -> elasticsearch-transport-subnet TCP/9300
~~~

This policy is illustrative; translate it into security group/firewall rules matching your platform. For multi-NIC nodes, verify both IPv4 and IPv6. A firewall blocking only IPv4 may still leave services exposed over IPv6.

### 5.3. Network Policies in Kubernetes

With Kubernetes/ECK:

- Use a ClusterIP service to keep the HTTP endpoint inside the cluster when public access is unnecessary.
- Expose via Ingress/LoadBalancer only when explicitly required.
- Use NetworkPolicy to restrict which pods can call the Elasticsearch HTTP service.
- Restrict transport traffic between Elasticsearch pods.
- Do not allow all namespaces to connect to port 9200 or 9300.
- Keep ECK-managed TLS and use the proper CA/certificate when clients connect.

Ingress handles HTTP(S) only. Never use a standard HTTP Ingress to forward the transport protocol.

## 6. TLS for HTTP and Transport

Network isolation limits connection sources; TLS protects data in transit and authenticates endpoints. Elasticsearch has two TLS layers corresponding to the two interfaces.

### 6.1. HTTP TLS

HTTP TLS protects the REST API between Elasticsearch and clients. Protected data includes:

- Usernames/passwords, API keys, and bearer tokens.
- Search queries that may contain sensitive data.
- Responses containing documents or aggregations.
- Administrative operations and configuration changes.

In production, use HTTPS from clients to the proxy and from the proxy to Elasticsearch. If the proxy terminates TLS at the edge, re-encrypt upstream rather than forwarding cleartext HTTP over untrusted networks.

Clients must trust the issuing CA and verify the hostname in the Subject Alternative Name (SAN). Never disable certificate verification merely to ignore connection errors.

### 6.2. Transport TLS and Mutual TLS

Transport TLS protects node-to-node communication. In multi-node clusters, mutual TLS (mTLS) authenticates both ends: each node must present a certificate signed by a trusted CA. This is a critical defense ensuring only valid nodes participate in transport connections.

In Elasticsearch security auto-configuration, transport TLS and certificates can be set up automatically. In manual configurations, ensure every node uses compatible trust chains, certificates, and verification modes. Never disable transport TLS to troubleshoot cluster join issues.

### 6.3. Key TLS Settings

| Setting | Purpose |
| --- | --- |
| `xpack.security.enabled` | Enables security features |
| `xpack.security.http.ssl.enabled` | Enables TLS for the HTTP interface |
| `xpack.security.http.ssl.keystore.path` or certificate/key settings | HTTP server certificate |
| `xpack.security.transport.ssl.enabled` | Enables TLS for the transport interface |
| `xpack.security.transport.ssl.client_authentication` | Client certificate authentication policy |
| `xpack.security.transport.ssl.truststore.path` or CA settings | CA used to authenticate peer certificates |

Setting names and certificate configuration methods can vary by installation method and version. Consult the security settings documentation for your exact version. Never copy a sample TLS configuration into a running cluster without verifying CAs, SANs, file permissions, and a rolling restart plan.

### 6.4. Verifying TLS

Check the HTTP certificate from a client host:

~~~bash
openssl s_client -connect search.internal.example:443 \
  -servername search.internal.example \
  -CAfile company-root-ca.pem
~~~

Verify an HTTP request with the CA:

~~~bash
curl --cacert company-root-ca.pem \
  -H "Authorization: ApiKey <encoded-api-key>" \
  https://search.internal.example/
~~~

Never use `-k` or `--insecure` in production tests; they skip certificate validation and can mask TLS misconfigurations.

## 7. Role of Reverse Proxies and Load Balancers

A reverse proxy provides a stable endpoint for HTTP clients and can enforce edge policies:

- TLS termination or TLS passthrough.
- IP allowlists, rate limiting, and request size limits.
- Routing to a pool of Elasticsearch HTTP nodes.
- Access logging and correlation IDs.
- Separating application endpoints from administrative endpoints.
- Health checks and connection management.

Proxies do not fully understand the business authorization of every Elasticsearch API. Authentication and authorization must still be enforced by Elasticsearch. If a proxy relies solely on URL paths to allow or block APIs, an incomplete route configuration can expose new or lesser-known endpoints.

### 7.1. Proxies Forward the HTTP Interface Only

A standard HTTP reverse proxy forwards HTTP/HTTPS to Elasticsearch's HTTP port, typically 9200. It does not replace the transport protocol and must not be used to expose port 9300 to applications.

For remote clusters, Elasticsearch provides dedicated connection modes such as sniff or proxy mode. Remote cluster proxy mode is a cluster-to-cluster connection setting; it is not the same as placing Nginx in front of the REST API.

### 7.2. Requests Proxies Must Preserve

When configuring a proxy, verify:

- Required HTTP methods: GET, POST, PUT, DELETE, HEAD.
- URI, path, query parameters, and URL encoding.
- Authorization, Content-Type, Accept, and required headers.
- Request bodies, especially Bulk API using NDJSON.
- Intact response statuses and bodies.
- Keep-alive and connection reuse.
- Timeouts suited to queries/reporting while remaining bounded.
- Request body size limits compatible with Elasticsearch and the proxy.

Do not cache search responses by default at a reverse proxy without designing cache keys, authorization boundaries, freshness, and invalidation. A shared cache can leak results across users/tenants if the key omits proper permission context.

### 7.3. Never Arbitrarily Retry Writes at the Proxy

If a proxy automatically retries a write request after a timeout, the first request may have already executed in Elasticsearch while the response was lost in transit. A second retry can create duplicates or overwrites depending on the API and ID.

Retry automatically only when idempotent semantics are established. For event ingestion, use stable IDs and create semantics where appropriate; for updates, use optimistic concurrency or application-level retry logic.

### 7.4. TLS Termination and Re-Encryption

Recommended pattern:

~~~text
Client -- HTTPS --> Reverse proxy -- HTTPS --> Elasticsearch HTTP
~~~

The proxy must trust Elasticsearch's backend CA and verify the certificate hostname. Edge TLS protects only the client-to-proxy leg; if upstream uses plain HTTP, proxy-to-Elasticsearch traffic can still be read or altered by any entity on that network.

## 8. Nginx Reverse Proxy Example

The example below illustrates an internal endpoint forwarding to an Elasticsearch HTTP node. This is a skeleton explaining the components; adjust hostnames, certificates, timeouts, request sizes, and health checks for your environment.

~~~nginx
server {
    listen 443 ssl;
    server_name search.internal.example;

    ssl_certificate     /etc/nginx/tls/search-proxy.crt;
    ssl_certificate_key /etc/nginx/tls/search-proxy.key;

    location / {
        proxy_pass https://es01.internal.example:9200;
        proxy_http_version 1.1;

        proxy_set_header Host $host;
        proxy_set_header Authorization $http_authorization;
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header X-Forwarded-Proto https;

        proxy_ssl_server_name on;
        proxy_ssl_name es01.internal.example;
        proxy_ssl_verify on;
        proxy_ssl_trusted_certificate /etc/nginx/tls/elasticsearch-http-ca.crt;

        proxy_connect_timeout 5s;
        proxy_send_timeout 60s;
        proxy_read_timeout 60s;

        client_max_body_size 100m;
        proxy_request_buffering off;
    }
}
~~~

Explanation:

- listen 443 ssl: clients access only the HTTPS endpoint.
- proxy_pass: forwards to Elasticsearch's HTTP interface.
- Authorization: preserves the authentication header so Elasticsearch authenticates the user/API key.
- X-Forwarded-For and X-Forwarded-Proto: provide path information for downstream logs/apps. The example uses $remote_addr to overwrite client-supplied headers at the trusted edge; if upstream proxies exist, trust only declared proxy IPs and configure an explicit real-IP chain.
- proxy_ssl_verify on: verifies the backend certificate.
- proxy_ssl_name: hostname used for certificate/SNI verification must match the backend SAN.
- proxy_read_timeout: long enough for permitted queries, yet bounded.
- client_max_body_size: sized for permitted bulk payloads; do not raise arbitrarily.
- proxy_request_buffering off: can help with large/streaming request bodies; test proxy behavior and retry effects.

When using an upstream pool or internal load balancer, backend certificates must validate against the hostname/SAN used by the proxy. Never drop proxy_ssl_verify merely because the backend uses an internal CA; install the internal CA into the proxy's trust store.
## 9. Client Sniffing Can Bypass the Proxy

Sniffing allows a client to query Elasticsearch for cluster nodes and send requests directly to discovered publish addresses. When architecture requires all traffic to flow through a load balancer/reverse proxy, sniffing can make clients bypass that endpoint.

Example:

~~~text
Application
    |
    v
search.internal.example:443 (proxy)
    |
    v
Elasticsearch HTTP node
    |
    +-- response advertises es01.private:9200
    +-- response advertises es02.private:9200

Sniffing client may connect directly to es01/es02.
~~~

When using an HTTP proxy/load balancer:

- Disable sniffing in the client.
- Configure only the proxy endpoint as the connection address.
- Ensure the proxy can route to all required backends.
- Do not expose node publish addresses to clients not permitted direct access.
- Re-check clients after topology or DNS changes.

If you want to use sniffing, design the network so clients can reach all advertised HTTP publish addresses while maintaining firewalls and TLS on every node. Never enable sniffing simply so clients automatically "discover healthy nodes."

## 10. Protecting Administrative Endpoints

Elasticsearch REST APIs share the HTTP interface. There is no separate built-in port for administrative endpoints such as cluster settings, node information, security, snapshots, or task management.

Therefore, protect administrative endpoints in two layers:

1. **Network/edge**: only management networks, VPNs, or bastions can reach administrative endpoints.
2. **Elasticsearch RBAC**: only roles with appropriate cluster/index privileges can execute operations.

Examples of sensitive endpoint groups:

| API Path | Impact | Privilege Group to Control |
| --- | --- | --- |
| `/_cluster/settings` | Read/update cluster settings | Cluster monitoring/management |
| `/_cluster/reroute` | Alter shard allocation | Cluster management |
| `/_nodes/*` | Read node info, stats, hot threads | Cluster monitoring |
| `/_security/*` | Manage users, roles, API keys, and security | Security administration |
| `/_snapshot/*` | Manage repositories/snapshots | Snapshot/cluster administration |
| `/_tasks/*` | View/cancel tasks | Task monitoring/cancel privilege |
| `/_ilm/*`, `/_slm/*` | Manage lifecycle policies | Lifecycle/snapshot management |
| `/_cat/*` | Tabular operational info | Cluster/index monitoring |

This table shows example groups. Actual permissions are governed by API privilege requirements in your running Elasticsearch version. Do not rely on this path list to infer what a user can call.

### 10.1. Do Not Rely Solely on URL Path Blocking

A proxy can block certain administrative paths on an application virtual host, but this is only an additional layer. Do not rely on a URL denylist as your sole authorization control because:

- New APIs may be added in future versions.
- Aliases or path variants exist.
- Query APIs might trigger administrative effects via other endpoints.
- An overly strict route allowlist can accidentally break Kibana or integrations.
- Clients might access HTTP nodes directly if firewalls do not block them.

Use Elasticsearch RBAC to protect actual actions. Separating administrative and application endpoints at the proxy reduces exposure, but does not replace cluster-level privileges.

### 10.2. Separating Admin Endpoints and Application Endpoints

You can create two virtual hosts:

| Endpoint | Permitted Sources | Purpose |
| --- | --- | --- |
| `search-api.internal.example:443` | Application subnets | Search/index per service privileges |
| `search-admin.internal.example:443` | VPN/bastion | Kibana Dev Tools and administrative REST APIs |

Both endpoints can route to the same Elasticsearch HTTP interface while enforcing separate firewalls, proxy policies, and identities. Application users still lack administrative cluster privileges; admins still require dedicated accounts with matching privileges.

## 11. Role-Based Access Control for REST APIs

Elasticsearch Security separates permissions into multiple scopes:

- Cluster privileges: cluster operations such as monitoring, settings, reroute, snapshots, or security.
- Index/data stream privileges: reading, writing, creating documents, managing mappings or indices.
- Application privileges: custom privileges defined by integrated applications.
- Run-as: allows impersonation when configured and authorized.

Never grant `all` or `manage` just so an application can search. `manage` includes broad index/cluster administrative powers; `manage_security` is for security operations like managing users and roles. `all` is extremely broad.

### 11.1. Read-Only Catalog Role

~~~http
PUT /_security/role/catalog_search_reader
Content-Type: application/json

{
  "cluster": [],
  "indices": [
    {
      "names": [
        "catalog-products-*"
      ],
      "privileges": [
        "read"
      ]
    }
  ]
}
~~~

This role allows only reading data on the designated index group. If the application needs to read mapping/settings metadata, evaluate whether `view_index_metadata` is needed; do not add it merely because a helper request failed.

### 11.2. Create-Only Document Ingest Role

~~~http
PUT /_security/role/logs_ingest_writer
Content-Type: application/json

{
  "cluster": [],
  "indices": [
    {
      "names": [
        "logs-app-*"
      ],
      "privileges": [
        "create_doc",
        "auto_configure"
      ]
    }
  ]
}
~~~

`create_doc` limits writes to new-document creation semantics, without granting overwrite permissions like `index` or `write`. `auto_configure` allows Elasticsearch to automatically create indices/data streams or dynamically update mappings when index/bulk operations target nonexistent targets or new fields within the granted name scope. This permission is not equivalent to calling arbitrary administrative APIs to explicitly create indices/data streams. If indices/templates are pre-created and mappings are fixed, check whether the producer truly needs `auto_configure`.

### 11.3. Read-Only Monitoring Role

An operator viewing only health and stats may need the `monitor` cluster privilege, not `manage`:

~~~http
PUT /_security/role/cluster_observer
Content-Type: application/json

{
  "cluster": [
    "monitor"
  ],
  "indices": []
}
~~~

If they need to read index data, add the `read` index privilege for the exact pattern. Separating monitoring from cluster modification reduces impact if credentials leak.

### 11.4. Checking Current Permissions

~~~http
POST /_security/user/_has_privileges
Content-Type: application/json

{
  "cluster": [
    "monitor",
    "manage",
    "manage_security"
  ],
  "index": [
    {
      "names": [
        "catalog-products-*"
      ],
      "privileges": [
        "read",
        "write",
        "delete"
      ]
    }
  ]
}
~~~

The API returns booleans per privilege. Use it to verify the actual roles of the authenticated user. Do not test by calling destructive endpoints in production.

## 12. API Keys for Applications and Service Accounts

Backend applications should typically use API keys or service account tokens instead of shared administrative accounts. API keys can be issued with scoped permissions and explicit expirations.

### 12.1. Creating a Scoped API Key

The user creating the key needs appropriate privileges, typically `manage_own_api_key` or `manage_api_key`. Example creating a key with read-only access to the catalog:

~~~http
POST /_security/api_key
Content-Type: application/json

{
  "name": "catalog-search-service",
  "expiration": "30d",
  "role_descriptors": {
    "catalog_search": {
      "cluster": [],
      "indices": [
        {
          "names": [
            "catalog-products-*"
          ],
          "privileges": [
            "read"
          ]
        }
      ]
    }
  }
}
~~~

API key role descriptors bound the key's permissions according to the declared roles, while effective permissions are also bounded by the creating user's permissions. An API key cannot escalate beyond the caller.

The response returns the secret key. Display/store the secret in a secret manager immediately upon creation; never commit it to source code, shared config files, or logs.

### 12.2. Using an API Key over HTTPS

~~~http
GET /catalog-products-*/_search
Authorization: ApiKey <encoded-api-key>
~~~

The `encoded-api-key` value follows the format returned by Elasticsearch or the API key authentication guide. Never send an API key over cleartext HTTP; an API key itself does not replace TLS.

### 12.3. Rotation and Revocation

- Create the new key before revoking the old key.
- Update the secret manager and roll out applications.
- Confirm new requests use the new key.
- Invalidate the old key.
- Monitor authentication failures after rotation.
- Set expirations and a schedule to review unused keys.

By default, API keys may not expire automatically if expiration is omitted. Never leave administrative or service keys active indefinitely without an owner and rotation workflow.

## 13. Protecting Credentials and Headers at the Proxy

Proxies must forward authentication headers to Elasticsearch without recording secrets in access logs.

- Never log `Authorization`, `Cookie`, or API key headers.
- Never pass API keys in query strings.
- Never send credentials in URLs or across untrusted redirects.
- Never share one key across unrelated applications.
- Separate keys by service, environment, and privilege scope.
- Use a secret manager and restrict read access to secrets.
- Never treat `X-Forwarded-For` as an authenticated identity; this header is trustworthy only when set/overwritten by a trusted proxy and network controls prevent client spoofing.
- Limit request rates and body sizes per client while avoiding breaking legitimate bulk ingestion.

In multi-tier proxy chains, identify which proxies are trusted to report client IPs. Never trust arbitrary `X-Forwarded-For` values sent directly by clients.

## 14. Protecting Kibana and Administrative Tools

Kibana is a separate web endpoint, typically running on port 5601. Securing Kibana is equally critical because users can open Dev Tools and call Elasticsearch APIs under their permissions.

- Expose Kibana over HTTPS only.
- Use SSO/realms and group-based role mappings.
- Restrict Kibana access via VPN, private ingress, or IP allowlists where appropriate.
- Never use a cluster admin user for every operator.
- Separate dashboard viewing permissions from Dev Tools and stack administration permissions.
- Keep Kibana's service account permissions aligned with your version and deployment.
- Do not block Elasticsearch APIs required by Kibana at the reverse proxy without testing actual workflows.

Do not confuse hiding Dev Tools in the UI with revoking REST API privileges. Users can call APIs with curl or custom clients if networking and Elasticsearch privileges still permit them.

## 15. Deployment Patterns

Network configuration responsibilities differ by deployment model:

| Deployment | How Access Is Restricted |
| --- | --- |
| Self-managed VM/bare metal | Host firewalls, VPC security groups, private subnets, reverse proxies, TLS, and RBAC |
| Docker Compose | Private container networks, selective port publishing, never map transport port to host unnecessarily |
| Kubernetes/ECK | ClusterIP services, NetworkPolicies, ingress/load balancers, ECK-managed TLS |
| Elastic Cloud Hosted | IP filtering, private connectivity, and endpoint configuration per cloud provider |
| Elastic Cloud Serverless | Network security policies, IP filtering, and private connectivity per supported features |

Do not apply self-managed `network.host` or firewall configurations directly to deployments where Elastic manages infrastructure. On Cloud, use the network security controls and private connectivity provided in the deployment/project.

### 15.1. Docker

Do not publish the transport port to the host when running a single development node. For multi-node clusters, containers communicate over a private Docker network; never expose the transport port to the Internet.

A Compose example can bind HTTP solely to host loopback:

~~~yaml
services:
  elasticsearch:
    ports:
      - "127.0.0.1:9200:9200"
    # Keep transport port inside the Docker network.
~~~

This illustrates network exposure only; production still requires security features, TLS, credentials, and proper persistent storage. Do not bind `127.0.0.1` if legitimate clients reside on other hosts or networks and need access through a proxy.

### 15.2. Kubernetes/ECK

With ECK, the HTTP service typically uses TLS and an internal service endpoint. Follow these practices:

- Use internal services instead of exposing pod IPs directly.
- Create Ingress/LoadBalancer resources only when external cluster access is required.
- Ensure TLS certificate SANs match ingress hostnames.
- Use NetworkPolicies to restrict namespace/pod sources.
- Allow transport traffic between Elasticsearch pods per cluster policy.
- Verify readiness/liveness probes and rolling upgrade behavior after policy changes.

### 15.3. Elastic Cloud Hosted and Serverless

Elastic Cloud can provide IP filtering and private connectivity. Choose network controls matching your cloud provider and deployment type; supported features may differ between Hosted and Serverless. Check current feature availability before designing firewalls or private links.
## 16. CORS Is Not an Elasticsearch Security Control

CORS is purely a browser policy governing which origins' JavaScript may read responses. It does not stop curl, backend services, or other clients from calling the REST API. CORS also does not replace authentication, TLS, firewalls, or RBAC.

If browsers need search functionality, a safer architecture has browsers call an application backend; the backend authenticates the user and uses dedicated Elasticsearch credentials. Enable CORS on Elasticsearch only for evaluated direct-browser-access use cases, restricting origins explicitly. Avoid wildcard origins combined with credentials.

## 17. Observability and Access Auditing

Network protections must be verified continuously. Monitor:

- Connection attempts blocked by firewalls/security groups.
- Authentication failures and API key failures.
- HTTP 401/403 and 429 responses.
- Requests to administrative endpoints originating from application subnets.
- TLS certificate expiration and handshake failures.
- Elasticsearch node join/leave events and transport connection errors.
- Proxy access logs with Authorization headers redacted.
- Changes to roles, users, API keys, and cluster settings.
- Credential invalidation and rotation events.

Elasticsearch audit logging can record security-relevant events depending on license/deployment and configuration. On self-managed, check current audit settings; on Elastic Cloud, check which audit trails are provided. Do not assume all deployments share identical auditing capabilities.

### 17.1. Correlation IDs

Attach safe request IDs at the gateway/proxy and application logs for investigation. Avoid logging raw queries or document sources containing sensitive data in access logs. Apply log redaction and appropriate retention.

### 17.2. Recommended Alerts

- Unexpected source attempting connections to port 9200 or 9300.
- Application key calling cluster/security management APIs.
- High volume of 401/403 responses in a short window.
- API keys nearing expiration or expiring unexpectedly.
- Transport TLS handshake or certificate errors.
- Proxy detecting requests to admin paths on the application listener.
- Elasticsearch HTTP endpoint suddenly reachable from a subnet outside the allowlist.

## 18. Verifying Configuration and Connectivity

Perform verification from every network zone, not just from the Elasticsearch host itself.

### 18.1. Checking Listening Ports

On Linux:

~~~bash
ss -lntp | grep -E ':(9200|9300)\\b'
~~~

Confirm HTTP and transport listen only on expected interfaces. On Windows, you can use `Get-NetTCPConnection` or `netstat -ano`.

### 18.2. Testing the Endpoint from a Valid Client

~~~bash
curl --cacert company-root-ca.pem \
  -H "Authorization: ApiKey <encoded-api-key>" \
  https://search.internal.example/
~~~

A successful result proves HTTP/TLS routing and credentials work; it does not prove the role holds only the necessary permissions. Test privileges and negative cases as well.

### 18.3. Checking Node Publish Addresses

~~~http
GET /_nodes/http,transport
~~~

The Nodes Info API response contains HTTP and transport publish addresses. Compare advertised addresses against actual network routing. If clients use a proxy without sniffing, HTTP publish addresses do not necessarily need to be reachable from the application subnet; transport publish addresses must still be reachable among cluster nodes.

### 18.4. Verifying Identity and Privileges

~~~http
GET /_security/_authenticate
~~~

~~~http
POST /_security/user/_has_privileges
Content-Type: application/json

{
  "cluster": [
    "monitor",
    "manage_security"
  ],
  "index": [
    {
      "names": [
        "catalog-products-*"
      ],
      "privileges": [
        "read",
        "write"
      ]
    }
  ]
}
~~~

Run with the application's credential to verify identity and effective permissions. Privilege results should match the designed role.

### 18.5. Negative Access Testing

Using the application credential, test ungranted read/administrative APIs, for example:

~~~http
PUT /_cluster/settings
Content-Type: application/json

{
  "persistent": {
    "cluster.routing.allocation.enable": "none"
  }
}
~~~

The request must be denied for lacking privileges. Never run configuration-mutating examples like this in production; the goal is to demonstrate that administrative privilege testing belongs in a lab environment or via privilege-checking APIs.

## 19. Lab: Separating Application, Administrative, and Transport Networks

This lab simulates a two-node self-managed cluster behind a reverse proxy. Private addresses are examples; replace them with IPs/subnets from your lab environment.

### Step 1. Map Network Flows

Record:

- App subnet: `10.10.10.0/24`.
- Admin VPN subnet: `10.10.20.0/24`.
- Proxy subnet: `10.10.30.0/24`.
- Elasticsearch HTTP subnet: `10.10.40.0/24`.
- Elasticsearch transport subnet: `10.10.50.0/24`.

Determine which sources need access to which ports before writing firewall rules.

### Step 2. Configure Separate HTTP and Transport Interfaces

On node 1:

~~~yaml
http.host: 10.10.40.11
http.port: 9200
transport.host: 10.10.50.11
transport.port: 9300
~~~

On node 2:

~~~yaml
http.host: 10.10.40.12
http.port: 9200
transport.host: 10.10.50.12
transport.port: 9300
~~~

Ensure discovery/cluster formation uses the proper transport addresses and nodes can verify each other's TLS certificates. These network settings are static; plan restarts/rolling restarts per cluster configuration.

### Step 3. Create Firewall Rules

- App subnet reaches only proxy 443.
- Admin VPN reaches only admin proxy 443.
- Proxy reaches HTTP subnet port 9200.
- Node 1 and node 2 reach each other on transport 9300.
- App subnet cannot reach the transport subnet.
- Internet cannot reach Elasticsearch HTTP/transport.

Check both IPv4 and IPv6, inbound and outbound.

### Step 4. Enable and Verify TLS

Confirm HTTP clients use HTTPS and trust the proxy/backend CA. Confirm transport TLS/mTLS works between the two nodes. Never disable verification to work around certificate errors; fix SANs, CA chains, or hostnames.

### Step 5. Deploy the Reverse Proxy

Create `search-api.internal.example` for applications and `search-admin.internal.example` strictly for VPN/bastion. Configure the proxy to re-encrypt upstream and forward the Authorization header. Do not cache search responses and do not automatically retry writes.

### Step 6. Disable Sniffing on Application Clients

Configure clients to use only `https://search-api.internal.example`. Disable sniffing when using an HTTP load balancer/proxy. Inspect connection logs to verify applications do not connect directly to node HTTP addresses.

### Step 7. Create a Role and API Key for the App

Create `catalog_search_reader` with only `read` on `catalog-products-*`; issue an API key with expiration and the matching role descriptor. Store the secret in a secret manager, never in a repository.

### Step 8. Verify Administrative Access Is Denied

Using the app API key, call `/_cluster/settings`, `/_security/user`, and `/_snapshot`. Administrative calls must be denied by RBAC. From the app subnet, attempt connecting to transport 9300 and verify the firewall blocks it.

### Step 9. Verify the Administrative Path

From VPN/bastion, use a dedicated admin account to call granted monitoring or security APIs. From the application subnet, the admin proxy endpoint must be unreachable or denied by network policy. Confirm Kibana still operates under expected user permissions.

### Step 10. Record Evidence and Re-Verify

Document:

- Firewall/security group rules.
- HTTP/transport bind and publish addresses.
- TLS certificate issuer, SANs, and expiry.
- Proxy upstreams, timeouts, body sizes, and access policies.
- Role descriptors and API key expiry.
- Positive/negative connection test results.
- Client sniffing configuration.
- Enabled alerts and log redaction.

Do not mark the lab complete simply because endpoints return HTTP 200; verify both blocked network paths and denied privileges.

## 20. Common Errors and Fixes

| Symptom | Common Cause | Fix |
| --- | --- | --- |
| Node fails to start after changing `network.host` | Bound to nonexistent address or failed bootstrap checks | Check interfaces, logs, and production settings |
| Node fails to join cluster | Transport port blocked by firewall or TLS trust error | Check transport route, certificates, and publish addresses |
| Client fails to connect via proxy | Proxy cannot reach HTTP backend or TLS SAN mismatch | Check DNS, port, CA, SNI, and backend health |
| Client bypasses load balancer | Sniffing enabled and client connects to publish addresses | Disable sniffing or design network for direct node access |
| Proxy returns 413 | Body exceeds `client_max_body_size` or upstream limit | Tune bulk batch/body size within safe limits |
| Proxy returns 502/504 | Backend unreachable, TLS handshake, or timeout | Check upstream health, certificates, and timeouts |
| Bulk request fails via proxy | Proxy alters/blocks NDJSON body or request size | Preserve body, Content-Type, and batch limits |
| App can call `/_cluster/settings` | App role has overly broad cluster privileges | Revoke role/key, recreate with least privilege, and audit |
| API key works over HTTP | TLS disabled or client bypassing HTTPS endpoint | Enable TLS and block cleartext HTTP |
| Kibana breaks after blocking admin APIs | Proxy denylist blocks APIs Kibana requires | Inspect audits/logs and design a separate admin proxy |
| One HTTP node unreachable from client | Wrong HTTP publish/bind address or firewall | Check `/_nodes/http,transport` and network paths |
| Transport port exposed to app subnet | Overly permissive firewall rule | Narrow source/destination to node subnet |
| Certificate expired | Missing alert/rotation | Monitor expiry and replace certificates via rolling plan |
| X-Forwarded-For spoofed | Proxy trusts client-sent headers | Strip/overwrite header at trusted edge and restrict proxy sources |

## 21. Production Checklist

- [ ] Elasticsearch security is enabled on every node.
- [ ] HTTP REST and transport interfaces are separated by purpose.
- [ ] Only required proxy/app/Kibana/ingest sources can reach the HTTP port.
- [ ] Transport port is open only between cluster nodes/approved remote endpoints.
- [ ] No Elasticsearch node is exposed directly to the Internet.
- [ ] Bind addresses match intended interfaces; no uncontrolled wildcards.
- [ ] Publish addresses are reachable from the right clients/nodes.
- [ ] HTTP TLS is enabled and clients verify certificates.
- [ ] Transport TLS/mTLS is configured for multi-node clusters.
- [ ] Proxy re-encrypts upstream or uses appropriate network encryption.
- [ ] Proxy does not log Authorization/API keys and does not cache sensitive responses.
- [ ] Proxy preserves methods, paths, bodies, and NDJSON.
- [ ] Proxy timeouts/body-size/rate limits match workload.
- [ ] Client sniffing is disabled when using proxies/load balancers.
- [ ] Admin endpoints are reachable only from VPN/bastion or management networks.
- [ ] RBAC protects cluster/security/snapshot/lifecycle APIs.
- [ ] Application roles have permissions only on required indices/data streams.
- [ ] API keys have expirations, owners, rotation, and revocation processes.
- [ ] `elastic` superuser is never used in applications.
- [ ] Kibana is secured separately and role mappings are verified.
- [ ] CORS is not misused as an authentication mechanism.
- [ ] Log redaction, auditing, and alerts for anomalous access are active.
- [ ] Negative tests prove apps cannot call admin APIs or reach the transport port.
- [ ] Re-verification occurs after every change to proxies, firewalls, certificates, or Elasticsearch versions.

## 22. Self-Check Questions

1. How do the HTTP interface and transport interface differ in protocol and purpose?
2. Why should port 9300 never be opened to the application subnet?
3. Distinguish bind address from publish address.
4. How should `network.host`, `http.host`, and `transport.host` be chosen on a two-NIC node?
5. Why is `0.0.0.0` neither a firewall nor authentication setting?
6. How can security auto-configuration affect the HTTP bind address?
7. Can an HTTP reverse proxy forward the transport protocol?
8. Why should TLS be enabled both client-to-proxy and proxy-to-Elasticsearch?
9. What does transport mTLS protect?
10. Why can client sniffing bypass a load balancer?
11. What headers and request bodies must a proxy preserve when forwarding the Bulk API?
12. Why should proxies not automatically retry writes?
13. Does Elasticsearch have a dedicated port for admin APIs?
14. Distinguish `monitor`, `manage`, `manage_security`, and `all`.
15. When should `create_doc` be used instead of `write` or `index`?
16. How do API key role descriptors bound permissions?
17. Why must API keys be used over TLS and have expirations?
18. Can a proxy path denylist replace RBAC? Why or why not?
19. What does CORS protect, and what does it not protect?
20. Design a network policy for a two-node cluster, application subnet, admin VPN, and reverse proxy.

## 23. Summary

Securing Elasticsearch requires multiple layers working together. The HTTP interface serves REST clients; the transport interface serves internal and configured remote-cluster communication. Firewalls and network policies allow only exact sources, destinations, and ports; bind addresses limit where nodes listen, while publish addresses dictate what nodes advertise. TLS protects data in transit, and transport mTLS authenticates cluster nodes.

Reverse proxies/load balancers provide stable endpoints and edge controls. When using a proxy, preserve HTTP requests, verify upstream TLS, avoid caching sensitive data, never blindly retry writes, and disable client sniffing if sniffing bypasses the proxy. Proxies do not replace RBAC: administrative REST APIs still sit on the HTTP interface and require separate cluster privileges.

Create roles and API keys per service, restrict index patterns and privileges, set expirations and rotation. Separate application endpoints from admin endpoints, allow admin access only via VPN/bastion, and verify with both positive and negative tests. Finally, monitor certificates, authentication failures, endpoint access, and privilege changes so network boundaries stay accurate as clusters, applications, and infrastructure evolve.

### References

- [Elasticsearch – Networking settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/networking-settings)
- [Elasticsearch – Security settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/security-settings)
- [Elasticsearch – Secure cluster communications](https://www.elastic.co/docs/deploy-manage/security/secure-cluster-communications)
- [Elasticsearch – Secure your cluster, deployment, or project](https://www.elastic.co/docs/deploy-manage/security/secure-your-cluster-deployment)
- [Elasticsearch – Required ports and installation networking](https://www.elastic.co/docs/deploy-manage/deploy/self-managed/installing-elasticsearch)
- [Elasticsearch – Privileges](https://www.elastic.co/docs/reference/elasticsearch/security-privileges)
- [Elasticsearch – API keys](https://www.elastic.co/docs/deploy-manage/api-keys/elasticsearch-api-keys)
- [Elasticsearch – Create API key API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-security-create-api-key)
- [Elasticsearch – Check user privileges API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-security-has-privileges)
- [Elasticsearch Python client – Sniffing for new nodes](https://www.elastic.co/docs/reference/elasticsearch/clients/python/configuration)
- [Elasticsearch – Remote cluster connection modes](https://www.elastic.co/docs/deploy-manage/remote-clusters/connection-modes)
- [Elasticsearch – ECK access to Elasticsearch](https://www.elastic.co/docs/deploy-manage/deploy/cloud-on-k8s/accessing-services)
