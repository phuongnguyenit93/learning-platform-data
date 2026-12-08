# Distinguishing Authentication, Authorization, Certificate, and Connectivity Errors

When an application fails to reach Elasticsearch, a generic “connection failed” or “security exception” message is not enough to identify the cause. The fault could lie in DNS/firewalls, HTTP or transport ports, TLS certificates, credentials, or index/API permissions. Each layer has distinct symptoms and checks; troubleshooting the wrong layer prolongs outages—such as changing passwords when the actual error is a certificate hostname mismatch.

An effective workflow inspects from the outside in: **TCP connection → TLS handshake → HTTP request → authentication → authorization → specific resource privileges**. Once each layer is confirmed, you can isolate the exact failure and change only the required configuration.

## 1. Distinguishing the Four Error Groups

| Group | Question to Answer | Common Symptoms | Layer to Check |
|---|---|---|---|
| Connectivity | Can the client open a connection to the right host and port? | DNS lookup failed, connection refused, timeout, no route | DNS, routing, firewall, listener, port, proxy/load balancer |
| TLS/certificate | Can both ends establish an encrypted channel and trust certificates? | Certificate verify failed, hostname mismatch, expired certificate, TLS handshake failure | CA chain, SAN, validity dates, SNI, protocol/cipher, client certificate |
| Authentication | Can Elasticsearch identify the client? | HTTP `401`, `missing authentication credentials`, credential-related `security_exception` | Username/password, API key, token, realm, expired or revoked credentials |
| Authorization | Does the authenticated identity have permission for the action? | HTTP `403`, `security_exception`, `unauthorized` on index/API | Roles, role mappings, API key privileges, index/cluster privileges |

These layers have strict ordering dependencies. If DNS does not resolve or TCP cannot connect, requests never reach authentication. If the TLS handshake fails, the client never receives a valid HTTP response. If Elasticsearch returns `401`, TCP/TLS and HTTP worked well enough for the server to reply; inspect authentication first. If it returns `403`, the identity was generally recognized but lacks required privileges.

```mermaid
flowchart TD
    A[Client calls Elasticsearch] --> B{Do DNS and TCP connect?}
    B -->|No| N[Check DNS, routing, firewall, host, and port]
    B -->|Yes| C{Does TLS handshake succeed?}
    C -->|No| T[Check CA, SAN, expiry, SNI, and client certificate]
    C -->|Yes| D{What is the HTTP response?}
    D -->|401| U[Authentication: credentials, token, realm]
    D -->|403| P[Authorization: roles and privileges]
    D -->|2xx| O[Check business outcome and shard/index]
    D -->|502/503/504| G[Check proxy, load balancer, and upstream]
    D -->|Other| X[Read response body, headers, and Elasticsearch logs]
```

## 2. First Step: Confirm the Endpoint and Protocol

Elasticsearch uses two primary network channels:

| Channel | Common Default Port | Used For |
|---|---:|---|
| HTTP | `9200` | REST APIs from applications, Kibana, curl, and admin tools |
| Transport | `9300` | Node-to-node communication, cluster coordination, and cross-cluster connections |

Ports can be customized in configuration or remapped by containers/orchestration. Never assume every environment uses default ports. HTTP clients must call the HTTP endpoint; never treat the transport port as a REST endpoint. Conversely, Elasticsearch nodes connect to peer nodes over transport, not HTTP.

Inspect the exact target used by the application: hostname, port, scheme (`http` or `https`), path prefix, proxy, and DNS view inside the application's runtime environment. An address that works from a laptop may fail from a container or application server due to differing network namespaces, DNS, or firewalls.

Inspect HTTP listener and transport publish addresses from Elasticsearch:

```http
GET _nodes/http,transport?filter_path=nodes.*.name,nodes.*.http,nodes.*.transport
```

This reveals the addresses nodes advertise for HTTP and transport traffic. In NAT/container setups, ensure published addresses are reachable by clients or peer nodes along the actual network path.

## 3. Diagnosing Connectivity: DNS, TCP, and Firewalls

### DNS

Verify the hostname resolves to expected IP addresses from the exact machine or container running the application:

```bash
nslookup es-prod.internal
```

If multiple IPs are returned, verify all belong to the right load balancer or node pool. Stale DNS, split-horizon DNS, or outdated records can cause intermittent request failures.

### TCP Port

On Windows PowerShell:

```powershell
Test-NetConnection es-prod.internal -Port 9200
```

On Linux:

```bash
nc -vz es-prod.internal 9200
```

Quick interpretation:

- **Connection refused:** hostname resolved and the target host responded, yet no listener exists on that port or a firewall/reverse proxy actively rejected it.
- **Connection timed out:** packets are likely dropped by a firewall, route, or security group, or the endpoint is unresponsive.
- **Name resolution failure:** DNS or hostname configuration error.
- **No route to host:** inspect routing, network policies, subnets, and target machine status.

If the TCP port is open yet the application still fails, continue checking TLS and HTTP. TCP success proves only socket reachability, not that the endpoint is Elasticsearch or that the client is authorized.

### Distinguishing Proxy/Load Balancer Errors

If traffic passes through a reverse proxy or load balancer, compare calls through the proxy against a permitted internal endpoint. `502`, `503`, or `504` responses often suggest an unavailable or timed-out upstream/proxy, though you must check response bodies, headers, and logs to identify which component emitted the error.

Verify the proxy:

- Properly forwards `Host` and `Authorization` headers.
- Supports HTTPS/TLS to upstream according to trust configuration.
- Preserves the path or path prefix of Elasticsearch APIs.
- Sets timeouts suited for long queries and snapshot/restore operations on admin endpoints.
- Never routes HTTP requests to the transport port or transport traffic to the HTTP port.

Never expose transport port `9300` to the public Internet. It is an internal node/cluster channel and must remain restricted to trusted networks.

## 4. Diagnosing TLS and Certificates

When Elasticsearch uses HTTPS, clients must verify the server certificate. TLS errors happen before HTTP authentication/authorization runs. Common causes:

- The CA certificate is untrusted by the client or an intermediate CA is missing.
- The certificate has expired or is not yet valid due to clock skew.
- The client's hostname is absent from the certificate's Subject Alternative Name (SAN).
- The client connects by IP while the certificate lists only DNS SANs, or vice versa.
- SNI/hostname sent to the proxy or server mismatches the virtual host/certificate.
- Incompatible TLS protocols/ciphers, or TLS termination at a proxy with misconfigured upstream trust.
- Server requires a client certificate (mTLS), yet the client sends none, an invalid one, or one signed by an untrusted CA.

### Testing HTTPS with the Proper CA

Example using `curl` and an internal CA bundle:

```bash
curl --cacert /etc/company-ca/elastic-http-ca.crt \
  --connect-timeout 5 --max-time 15 \
  https://es-prod.internal:9200/
```

If the CA chain, hostname, and TLS are valid, the client receives an HTTP response. If Elasticsearch requires authentication, a `401` response still proves TLS validation succeeded on the client.

Never use `-k` or `--insecure` as a production solution. That option disables certificate verification, hides trust/hostname errors, and exposes clients to man-in-the-middle attacks. It may be used solely in an isolated test to confirm a certificate validation issue before fixing the CA/SAN properly.

### Inspecting Certificate Chains and Hostnames

Use OpenSSL to inspect the presented server certificate and validate the CA:

```bash
openssl s_client -connect es-prod.internal:9200 \
  -servername es-prod.internal \
  -CAfile /etc/company-ca/elastic-http-ca.crt \
  -verify_return_error -showcerts
```

Check:

- `Verify return code: 0 (ok)` confirms chain validation succeeded against the specified CA.
- Subject/SAN contains the hostname used by the client.
- `notBefore` and `notAfter` cover the current time.
- Server sends all required intermediate certificates.
- TLS handshake completes with a protocol/cipher supported by the client.

This OpenSSL command verifies chain and handshake; hostname verification still depends on client policy. `curl --cacert` is a better test of real HTTPS verification behavior in curl.

### Distinguishing HTTP TLS and Transport TLS

Elasticsearch configures TLS separately for HTTP and transport. Example common settings:

```yaml
# HTTP layer: REST clients connecting to nodes
xpack.security.http.ssl.enabled: true
xpack.security.http.ssl.keystore.path: certs/http.p12

# Transport layer: node connecting to node
xpack.security.transport.ssl.enabled: true
xpack.security.transport.ssl.verification_mode: certificate
xpack.security.transport.ssl.keystore.path: certs/transport.p12
xpack.security.transport.ssl.certificate_authorities: ["certs/transport-ca.crt"]
```

This is an illustrative config; `verification_mode`, certificates/keys, and CAs depend on topology, certificate issuance, and version. In production, use appropriate verification, preferring full node identity verification per PKI design. Never set `verification_mode: none` to bypass certificate errors.

HTTP TLS protects REST client connections to nodes/proxies. Transport TLS protects node-to-node and remote-cluster transport. One layer working does not prove the other layer is configured properly.

### Mutual TLS (mTLS)

If the HTTP endpoint requires client certificates, clients must supply a matching certificate and private key:

```bash
curl --cacert /etc/company-ca/elastic-http-ca.crt \
  --cert /etc/app-certs/client.crt \
  --key /etc/app-certs/client.key \
  https://es-prod.internal:9200/
```

The server must trust the CA that issued client certificates and configure client authentication appropriately. Depending on config, a TLS client certificate may only secure the TLS channel or map to an identity via a PKI realm. Therefore, successful mTLS does not automatically grant index read/write access; you must still check authentication mapping and authorization.

## 5. Authentication: Verifying Client Identity

Authentication answers “who is the client?”. Elasticsearch can authenticate via native realm, LDAP/Active Directory, SAML/OIDC, Kerberos, PKI, or API keys depending on configuration and license/version.

Common authentication errors:

- No credentials sent when the endpoint requires authentication.
- Wrong username/password, or user modified/disabled.
- Expired, invalidated, or improperly encoded API key.
- Expired token or mismatched issuer/audience.
- Realm down, user missing, or broken identity provider role mapping.
- Reverse proxy stripping or failing to forward the `Authorization` header.

### Recognizing HTTP 401

Example response:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="security" charset="UTF-8"
Content-Type: application/json
```

```json
{
  "error": {
    "type": "security_exception",
    "reason": "missing authentication credentials for REST request [/orders/_search]"
  },
  "status": 401
}
```

`401` indicates the request failed authentication. Read `WWW-Authenticate`, the response body, and logs to see which mechanism the server expects. Do not assume every `401` means a wrong password; the request might omit headers, a proxy might strip headers, or a token/API key may be invalid.

### Checking the Identity Recognized by Elasticsearch

After sending credentials, call:

```http
GET _security/_authenticate
```

The response reports the current identity's username, roles, authentication type, realm, and metadata. Call this API through the exact endpoint and credential mechanism the application uses. If it returns `401`, authentication is still failing.

### Basic Authentication

Example API call with username/password:

```bash
curl --cacert /etc/company-ca/elastic-http-ca.crt \
  -u "$ES_USER:$ES_PASSWORD" \
  https://es-prod.internal:9200/_security/_authenticate
```

Environment variables here illustrate runtime passing; never hardcode passwords in scripts, shell history, CI logs, or public configs. In production, retrieve credentials from a secret manager or platform secret injection.

### API Key Authentication

Applications can use API keys instead of user passwords. API keys are created in Elasticsearch and their `encoded` value is passed in the header:

```bash
curl --cacert /etc/company-ca/elastic-http-ca.crt \
  -H "Authorization: ApiKey $ES_API_KEY" \
  https://es-prod.internal:9200/_security/_authenticate
```

`$ES_API_KEY` must contain the exact `encoded` value returned when creating the key. Store keys in a secret manager, set expirations where appropriate, scope privileges by index/action, and maintain rotation/revocation processes. Do not confuse the encoded API key with its ID or name.

## 6. Authorization: Checking Roles and Privileges

Authorization answers “what is this identity allowed to do?”. A user may authenticate successfully yet lack permission to read an index, write documents, view cluster health, or call an admin API. This typically returns HTTP `403 Forbidden` with a `security_exception`.

Example:

```http
HTTP/1.1 403 Forbidden
Content-Type: application/json
```

```json
{
  "error": {
    "type": "security_exception",
    "reason": "action [indices:data/read/search] is unauthorized for user [orders-reader]"
  },
  "status": 403
}
```

In this example, `orders-reader` was recognized yet lacks permission to run searches on the target index.

### Determining Required Privileges

Never grant `superuser` as a quick fix for 403 errors. Identify the exact API/action and resource the application needs, then grant least privilege:

| Requirement | Privileges Typically Needed |
|---|---|
| Search documents | `read` on matching indices |
| Inspect index mappings/metadata | `view_index_metadata` when required by the API |
| Index/update documents | `index` or write privileges matching the API/action |
| Create new documents only | `create_doc` or create-matching privileges |
| Delete documents | `delete` or write privileges covering the action |
| View cluster health/monitoring | `monitor` at cluster scope or API-specific privileges |
| Index administration | Required index management privileges scoped by index pattern |

Exact privilege names and requirements depend on the called API. Consult the security privilege reference for your endpoint rather than guessing broad permissions.

### Checking Effective Privileges

The `_has_privileges` API checks whether the current identity holds required permissions:

```http
POST _security/user/_has_privileges
{
  "cluster": ["monitor"],
  "index": [
    {
      "names": ["orders-*"],
      "privileges": ["read", "view_index_metadata"]
    }
  ]
}
```

The response returns booleans for cluster and index privileges. Call this API using the application's actual identity to verify effective rights; checking with a separate admin account proves nothing about application permissions.

### Checking Role Mappings

With LDAP, Active Directory, SAML, or OIDC, users may authenticate yet fail to map to expected roles. Check:

- Does the identity provider return the expected username, groups, or claims?
- Do role mapping rules match the actual groups/claims?
- Are realms ordered and configured correctly?
- Do assigned roles grant the right index patterns and privileges?
- Have role mapping changes been applied on the cluster?

For the native realm, inspect user and role assignments via the Security API or Kibana Security UI using an appropriately privileged account. Never make production apps use admin accounts to bypass broken role mappings.

### API Keys and Effective Privileges

API keys can carry their own role descriptors. Effective key permissions are the intersection of the creating user's privileges and the key's declared descriptors; an API key cannot escalate privileges beyond its creator. When an API key authenticates yet requests return `403`, inspect the role descriptor, index names, privileges, and key status.

## 7. Distinguishing Errors Across Elasticsearch Logs and Clients

HTTP responses reflect the client view; Elasticsearch server logs reveal realm, certificate, or authorization decisions. During investigations, record:

- Request timestamp and timezone.
- Target host/port and endpoint.
- HTTP status, response body, and headers (excluding credentials/tokens).
- Request ID or correlation ID if present.
- Masked username/API key name or identity.
- Receiving node, proxy/load balancer, and source IP.
- Matching logs from Elasticsearch, proxies, identity providers, and clients.

Never enable request body or header logging in ways that expose passwords, API keys, bearer tokens, or sensitive documents. Redact `Authorization`, cookies, tokens, and sensitive fields when sharing logs in tickets.

Common signals:

| Log/Client Message | Investigation Direction |
|---|---|
| `UnknownHostException`, DNS lookup failed | DNS, search domains, resolvers, and hostnames |
| `Connection refused` | Listener, port, service health, firewall reject |
| `Connect timed out`, `No route to host` | Firewall drop, routing, security groups, network policies |
| `PKIX path building failed`, `unable to find valid certification path` | CA trust, chain, and client truststore/CA bundle |
| `No subject alternative DNS name matching` | Certificate SANs and hostname used by client |
| `certificate has expired` | Certificate validity, rotation, and clock sync |
| `Received fatal alert: bad_certificate` | mTLS, client certificate, CA trust, and extended key usage |
| HTTP `401` / `missing authentication credentials` | `Authorization` header, credentials, tokens, and realms |
| HTTP `403` / `action ... is unauthorized` | Roles, role mappings, and index/API privileges |
| HTTP `502/503/504` | Proxy/upstream health, timeouts, and routing |

## 8. Layer-by-Layer Isolation Workflow

When an application reports connection or index access failures, proceed in this sequence:

1. **Verify endpoint:** check scheme, hostname, port, path prefix, and client runtime environment.
2. **Check DNS:** resolve the hostname from the exact application host/container.
3. **Check TCP:** confirm socket connectivity to the HTTP port; if failing, inspect routes/firewalls/listeners.
4. **Check TLS:** test HTTPS with the CA bundle; check SANs, expiry, SNI, and client certs if required.
5. **Check HTTP:** call root or a simple endpoint; record status, headers, and body.
6. **Check authentication:** call `/_security/_authenticate` with the application's actual credentials.
7. **Check authorization:** call `/_security/user/_has_privileges` for the application's actual indices and privileges.
8. **Check resources:** verify the index exists, is open, aliases/data streams target properly, and the right endpoint is called.
9. **Correlate logs:** match timestamps/request IDs across Elasticsearch, proxies, and identity providers.
10. **Fix one layer at a time:** update the CA, credentials, roles, or network rules per root cause; rerun the same check afterward.

Sample verification sequence:

```bash
# 1. Check DNS
nslookup es-prod.internal

# 2. Check TCP port
nc -vz es-prod.internal 9200

# 3. Check TLS and HTTP; a 401 still proves the server replied
curl --cacert /etc/company-ca/elastic-http-ca.crt \
  --connect-timeout 5 --max-time 15 \
  -i https://es-prod.internal:9200/

# 4. Check identity with application credentials
curl --cacert /etc/company-ca/elastic-http-ca.crt \
  -u "$ES_USER:$ES_PASSWORD" \
  https://es-prod.internal:9200/_security/_authenticate
```

Run commands from the application runtime or a diagnostic container sharing identical network policies. Never paste real passwords into docs, shell history, or shared outputs.

## 9. Real-World Scenarios

### Scenario A: curl Returns 401 Yet Browsers Succeed

Browsers may hold session cookies or use SSO while `curl` sends neither cookies nor tokens. Inspect `WWW-Authenticate`, call `/_security/_authenticate` with the application's credential mechanism, and verify proxies forward the `Authorization` header. Do not use browser access as proof that a service password or API key is valid.

### Scenario B: Authentication Succeeds Yet Search Returns 403

`/_security/_authenticate` returns the expected username and roles, yet searches on `orders-*` are denied. Call `_has_privileges` for `read` and `view_index_metadata`, then inspect role descriptors or role mappings. Grant the exact index-pattern privileges needed rather than `superuser`.

### Scenario C: curl Reports Certificate Verify Failed

TCP connects cleanly, yet HTTPS fails trust-chain verification. Run `openssl s_client` to inspect the chain, identify the signing CA, and supply the right CA bundle via `--cacert`. If hostnames mismatch, issue a certificate with matching SANs or call the matching DNS name; never rely on `--insecure` permanently.

### Scenario D: Only Some App Instances Can Connect

DNS may return multiple IPs, load balancers may route to nodes with differing certificates, or subnet network policies may block a port. Test from each instance, comparing destination IPs, certificate fingerprints/SANs, and proxy logs. If some Elasticsearch nodes hold older certificates, complete certificate rotation across all nodes.

### Scenario E: Node Fails to Join Cluster While HTTP API Remains Reachable

The HTTP listener may work while transport connections fail. Check transport ports, transport certificates, CAs, node roles, publish addresses, and inter-node firewalls. Never treat REST API success on port `9200` as proof that transport on port `9300` is healthy.

## 10. Practices to Avoid

| Practice | Risk | Alternative |
|---|---|---|
| Using `curl -k` long-term | Skips server identity checks, invites MITM attacks | Install the proper CA and fix SANs/hostnames |
| Setting TLS verification mode to `none` | Disables transport certificate validation | Fix CA chains, SANs, and trust configuration |
| Granting `superuser` to silence `403` | Over-privileged access, severe blast radius if leaked | Grant least privilege per API and index |
| Sharing one admin user across all apps | Breaks auditing, rotation, and scoping | Issue dedicated service identities/API keys per workload |
| Committing passwords/API keys to YAML or Git | Secrets persist in history and build artifacts | Use secret managers and keystores/runtime secret injection |
| Exposing transport port to the Internet | Widens cluster attack surface | Restrict inter-node/cluster access to private networks |
| Retrying infinitely on `401`/`403` | Generates load and log noise without fixing permissions | Stop retrying bad credentials; fix identity/privileges first |

## 11. Production Operational Checklist

- [ ] Confirm HTTP and transport endpoints separately; check schemes and ports.
- [ ] Verify DNS resolves cleanly from the application runtime.
- [ ] Verify TCP connectivity and ensure firewalls/security groups allow only required sources.
- [ ] Ensure HTTPS certificates are unexpired, chains are trusted, and SANs match hostnames.
- [ ] Verify mTLS configuration if the endpoint requires client certificates.
- [ ] Verify transport TLS independently of HTTP TLS.
- [ ] Verify identity and realm via `/_security/_authenticate`.
- [ ] Verify real API/index permissions via `_has_privileges`.
- [ ] Scope API keys/tokens with expirations, least privilege, and rotation plans.
- [ ] Verify proxies forward `Authorization` headers and surface clear upstream errors.
- [ ] Correlate logs by timestamp/request ID with secrets redacted.
- [ ] Maintain separate runbooks for DNS/TCP, TLS, authentication, and authorization.

Separating connectivity, TLS, authentication, and authorization enables disciplined layer-by-layer troubleshooting. Once DNS/TCP connects, certificates verify, identity authenticates, and privileges are tested with the application's actual credentials, Elasticsearch access failures become well-scoped and fixable with small, safe, verifiable changes.
