# Securing AJP with Network Restrictions, Authentication, and Allowed Attributes

## 1. What is AJP and why does it need dedicated protection?

AJP (*Apache JServ Protocol*) is a binary protocol for web servers or reverse proxies to forward requests to Tomcat. A common architecture places Apache HTTP Server facing the Internet, handling TLS and static content, and forwarding dynamic requests over AJP to Tomcat.

In Tomcat, AJP is provided by the AJP Connector, typically using the `AJP/1.3` protocol and default port `8009`. This Connector is an entry point into the container: requests arriving over AJP are still routed to Engine, Host, Context, and Servlet just like ordinary HTTP requests. Therefore, any machine able to reach the AJP port must be treated as capable of submitting requests to the application.

AJP is typically deployed over trusted backend networks. The protocol does not natively provide a TLS encryption layer for the connection; a shared secret authenticates requests from the proxy but does not encrypt data on the wire. If AJP traverses an untrusted network, protect it with a VPN or encrypted tunnel, or consider HTTP/HTTPS between the proxy and Tomcat.

An AJP Connector exposed to the public Internet or an overly broad internal network creates a large attack surface. Tomcat's history includes the Ghostcat vulnerability (CVE-2020-1938), where insecure AJP configurations on affected versions could allow arbitrary file reads or unauthorized file includes. That incident is a major reason to keep Tomcat patched, restrict AJP at the network layer, and control request attributes forwarded by proxies.

## 2. Verify whether AJP is actually needed

Before enabling the Connector, check which backend protocol your reverse proxy uses. Nginx, HAProxy, ingress controllers, or Apache HTTP Server can forward requests using HTTP/1.1 or HTTPS to Tomcat. AJP should only be kept when there is a specific compatibility requirement or operational benefit.

If no proxy or application requires AJP, remove or comment out the AJP Connector in `server.xml`, restart Tomcat, and verify the AJP port is no longer listening. Disabling an unused protocol reduces entry points and prevents forgotten default configurations.

If AJP is required, clearly define:

- Which proxy host or group of proxy hosts may connect.
- Which private IP/interface Tomcat will bind to.
- How the shared secret is managed and rotated.
- Which request attributes the proxy genuinely needs to forward.
- Who handles TLS on the client–proxy and proxy–Tomcat legs.
- How access is monitored, revoked, and updated when proxies are replaced.

## 3. Restricting the AJP Connector bind address

Do not let AJP listen on all interfaces if only a reverse proxy needs access. Bind to loopback when the proxy runs on the same machine, or bind to a dedicated backend private IP when the proxy is on another host.

Example with proxy and Tomcat on the same machine:

```xml
<Connector
    protocol="AJP/1.3"
    address="127.0.0.1"
    port="8009"
    secret="REPLACE_WITH_A_LONG_RANDOM_SECRET"
    secretRequired="true" />
```

If the proxy is on a separate host, for example proxy IP `10.20.0.5` and Tomcat backend IP `10.20.0.10`, bind the Connector to the backend IP:

```xml
<Connector
    protocol="AJP/1.3"
    address="10.20.0.10"
    port="8009"
    secret="REPLACE_WITH_A_LONG_RANDOM_SECRET"
    secretRequired="true" />
```

`address` restricts which interface the Connector opens its socket on. That is the first layer of defense, but it does not replace a firewall. Binding only to a private IP does not make every machine in the subnet trustworthy; continue restricting source IPs at the host firewall, network firewall, or security group.

Tomcat releases following the 2020 security updates changed several AJP defaults, including defaulting toward loopback binding and requiring secret configuration. Do not rely on defaults since behavior varies across versions or distributions. Explicitly declare `address`, `secret`, and the request attributes policy in your deployed config.

## 4. Restricting access sources with firewalls

Firewalls should allow only authorized proxies to reach TCP/8009. Example with UFW on the Tomcat host:

```bash
sudo ufw allow from 10.20.0.5 to 10.20.0.10 port 8009 proto tcp
sudo ufw status numbered
```

If the proxy runs on the same host and the Connector binds only `127.0.0.1`, do not open the AJP port on external network interfaces. When using cloud or data center firewalls, create the equivalent rule: source is the approved proxy IP/subnet, destination is Tomcat's backend IP, protocol TCP, destination port 8009.

Do not allow an entire subnet when only one or a few proxies need access. If proxies span multiple nodes or change IPs via autoscaling, manage source lists with clearly owned security groups or network groups. When replacing proxies, update ACLs in step with the cutover and revoke old node rules once traffic drains.

On Windows Firewall, create an inbound rule permitting TCP/8009 only from the proxy's IP address. Check both Windows Firewall on the Tomcat host and any network firewalls in between. One properly configured firewall layer cannot compensate for another overly permissive layer.

## 5. Using a shared secret to authenticate the proxy

The `secret` attribute configures a shared secret for the AJP Connector. The proxy must send the matching secret in AJP requests; Tomcat rejects requests if the secret does not match. Secrets must have high entropy, sufficient length, differ across environments, and be stored as sensitive credentials.

You can generate a random secret with OpenSSL:

```bash
openssl rand -hex 32
```

Do not use guessable strings like `tomcat`, `password`, application names, or default secrets shared across servers. Never commit real secrets to Git, tickets, guides, or logs. Restrict read permissions on files holding secrets to only the service accounts running Tomcat and the proxy.

`secret` and `secretRequired` serve different roles:

| Attribute | Meaning | Notes |
|---|---|---|
| `secret` | Shared secret value that AJP requests must supply when the Connector has a secret configured. | This value is checked against incoming requests. |
| `secretRequired` | Controls whether the Connector may start when `secret` is unconfigured. | `true` enforces declaring a secret at startup; by itself it is not a request-authentication switch. |

In production configs, keep `secretRequired="true"` and set a real `secret`. Setting `secretRequired="false"` without configuring `secret` lets the Connector start without a shared secret; that is not how to enable authentication. Only consider secretless operation in specially isolated environments with other controls and an explicit risk assessment.

The secret must match at both ends of the connection, yet should not live in unprotected shared config files. With Apache `mod_jk`, a worker can receive the secret via `worker.<name>.secret` in `workers.properties`. Example:

```properties
worker.list=tomcatA

worker.tomcatA.type=ajp13
worker.tomcatA.host=10.20.0.10
worker.tomcatA.port=8009
worker.tomcatA.secret=REPLACE_WITH_THE_SAME_RANDOM_SECRET
```

This is an example for `mod_jk`; if using `mod_proxy_ajp` or another proxy, configure secret transmission per the syntax supported by your module version. Do not assume every reverse proxy uses identical syntax or secret storage.

## 6. The allowedRequestAttributesPattern attribute

AJP can transfer request attributes from the web server to Tomcat. These attributes differ from HTTP headers, query parameters, and cookies. Left uncontrolled, a proxy could send attribute names unexpected by the application or container.

`allowedRequestAttributesPattern` is a regular expression defining which request attribute names the AJP Connector accepts. If no pattern is configured, forwarded request attributes over AJP are disallowed by default in versions implementing this safeguard. When specific attributes are needed, add only the exact verified names.

Example allowing several attributes commonly used to pass client port and TLS metadata from a proxy:

```xml
<Connector
    protocol="AJP/1.3"
    address="10.20.0.10"
    port="8009"
    secret="REPLACE_WITH_A_LONG_RANDOM_SECRET"
    secretRequired="true"
    allowedRequestAttributesPattern="AJP_REMOTE_PORT|AJP_LOCAL_ADDR|AJP_SSL_PROTOCOL|AJP_SSL_CIPHER" />
```

The pattern above is only an example. Actual attribute names depend on the web server/module and integration settings. Document which request attributes the proxy sends, which applications read them, and why they are necessary before adding them to the list. Do not use a broad pattern like `.*` just to stop errors; doing so defeats the allowlist.

This attribute controls **request attribute names over AJP**. It is not an IP allowlist, does not filter HTTP headers, does not filter URLs, and does not replace shared-secret authentication. These three layers address distinct risks:

- Firewall and `address`: which machines can open connections to the Connector.
- `secret`: whether the AJP request supplies valid authentication.
- `allowedRequestAttributesPattern`: which attributes a request is allowed to carry.

If an application or proxy requires a custom attribute, pick a pattern matching that exact name. Avoid overly permissive expressions; test how Java regular expressions are evaluated on your running Tomcat version using both valid names and names that should be rejected.

## 7. Other AJP attributes to review

Beyond the core security attributes, several Connector settings affect exposure and request handling:

| Attribute | Effect | Recommendation |
|---|---|---|
| `address` | Local address the AJP Connector binds to. | Specify loopback or a specific backend IP. |
| `port` | AJP TCP port. | Choose a dedicated port and do not expose publicly. |
| `secret` | Shared secret authenticating AJP requests. | Use a random secret, protect it, and rotate on a schedule. |
| `secretRequired` | Requires a secret before the Connector starts. | Keep `true` in standard deployments. |
| `allowedRequestAttributesPattern` | Allowlist of request attribute names passed over AJP. | Allow only strictly required names. |
| `tomcatAuthentication` | Determines whether Tomcat performs container authentication or trusts user identity passed by the web server. | Disable only when proxy-level authentication is thoroughly designed and trusted. |
| `packetSize` | Maximum AJP packet size. | Raise only for measured needs; align config with the proxy. |
| `maxConnections` | Limit on concurrent connections managed by the endpoint. | Size per capacity and proxy node count. |
| `connectionTimeout` | Data wait timeout on connections per Connector rules. | Align with proxy and backend timeouts. |

`tomcatAuthentication="false"` lets Tomcat trust the remote user forwarded by the web server over AJP. Use it only when the AJP Connector is strictly restricted to trusted proxies, the proxy authenticates users properly, and external clients cannot overwrite user identity. Without an explicit auth delegation requirement, keep the default so Tomcat handles authentication per application config.

Do not raise `packetSize` to work around an undiagnosed error. If you must forward client certificates or large TLS metadata over AJP, check limits on both the proxy and Tomcat and set matching values per docs. Larger packets increase per-request data volume and do not replace attribute controls.

## 8. TLS and the trust boundary between proxy and Tomcat

In a classic AJP architecture, clients connect over HTTPS to Apache HTTP Server; Apache decrypts TLS and forwards requests over AJP to Tomcat. Backend AJP traffic is therefore normally plaintext. The shared secret does not encrypt URLs, headers, cookies, bodies, or application data on the backend network.

If the backend runs only over loopback or a tightly controlled private network, plaintext may fit your assessed threat model. If traffic traverses shared networks or untrusted zones, use a VPN/encrypted tunnel, dedicated network isolation, or switch to an HTTPS backend. Never treat setting a secret as equivalent to TLS.

When a proxy terminates TLS, Tomcat still needs accurate scheme/secure state and client metadata if the app generates absolute URLs, redirects, or secure cookies. Configure the proxy and Connector consistently, trusting forwarded data only from authorized proxies. If clients can reach AJP or backend HTTP directly, they can forge metadata the application assumes came from the proxy.

## 9. Least-privilege configuration example

Suppose a single proxy at `10.20.0.5` forwards requests to Tomcat at `10.20.0.10`. Tomcat opens AJP only on the backend address, requires a secret, and accepts only four verified request attributes:

```xml
<Connector
    protocol="AJP/1.3"
    address="10.20.0.10"
    port="8009"
    secret="REPLACE_WITH_A_LONG_RANDOM_SECRET"
    secretRequired="true"
    allowedRequestAttributesPattern="AJP_REMOTE_PORT|AJP_LOCAL_ADDR|AJP_SSL_PROTOCOL|AJP_SSL_CIPHER"
    maxConnections="200"
    connectionTimeout="20000" />
```

On Tomcat's firewall, allow only source `10.20.0.5` to TCP/8009. On the proxy, point the backend to `10.20.0.10:8009` and send the matching shared secret. All requests reaching Tomcat must traverse the managed proxy.

The addresses, connection limits, and attributes in this example are illustrative. In multi-node proxy environments, add only the approved backend source IPs. If `AJP_REMOTE_PORT` or TLS attributes are unnecessary, omit them from the pattern. Never copy example configurations to production without verifying the actual list of required attributes.

## 10. Safe secret deployment and rotation

The AJP secret is a shared credential between Tomcat and the proxy. Its lifecycle process should define ownership, storage, and a rotation schedule:

1. Generate unique random secrets per environment or backend cluster.
2. Store secrets in a secret manager or encrypted config store with restricted read access.
3. Deliver secrets to Tomcat and the proxy through secure deployment mechanisms; avoid exposing them in logs or public command lines.
4. Audit permissions on config files, backups, and service accounts.
5. During rotation, plan a coordinated dual-end update so the proxy does not send a new secret while Tomcat still expects the old one.
6. Verify connectivity via logs and metrics, then retire the old secret from stores and unused configs.

If the system does not support accepting two secrets simultaneously, changing the secret requires a coordinated deployment window or simultaneous update via supported mechanisms. Never paste new secrets into chat, public issues, or commits for convenience.

## 11. Verifying AJP configuration after deployment

Verify layer by layer rather than merely loading a web page:

**Check socket and bind address**

```bash
ss -ltnp | grep ':8009'
```

Confirm the Java process listens only on the intended address, such as `127.0.0.1:8009` or `10.20.0.10:8009`, rather than `0.0.0.0:8009` or an unintended public address.

**Check firewall**

From the proxy host, confirm connectivity to the backend IP/port. From an unauthorized machine, confirm connections are refused or timed out per network policy. Perform tests only from authorized administrative hosts.

**Check secret and request attributes**

Send requests through the proxy configured with the secret and confirm Tomcat processes them properly. Then verify logs when the proxy uses a wrong secret or sends an attribute outside the allowlist; requests should be rejected and logs should contain enough detail to investigate without leaking the secret.

**Check the end-to-end path**

Access the application through the proxy's public URL, inspect proxy and Tomcat access logs, and confirm Host, scheme, client address, and authentication state are passed accurately. Ensure no unexpected direct access paths exist to AJP or backend HTTP.

## 12. Troubleshooting common issues

| Symptom | Possible cause | What to check |
|---|---|---|
| Tomcat fails to start AJP Connector | `secretRequired=true` with missing `secret`, nonexistent bind address, or port already in use. | Check startup logs, secret injection, bind IP, and process holding the port. |
| Proxy connects to AJP but Tomcat rejects requests | Secret mismatch or proxy not sending secret with valid syntax. | Compare configs on both ends, module version, and Connector logs; do not print secrets to logs. |
| Requests rejected when passing SSL attributes | Attribute name not permitted by `allowedRequestAttributesPattern`. | Identify exact name sent by proxy and add only that needed name. |
| Proxy cannot connect to port 8009 | Connector bound to wrong IP, firewall blocking, routing, or wrong port. | Check socket on Tomcat, source ACLs, and connectivity from proxy. |
| AJP works in staging but fails in production | Differing Tomcat/proxy versions, secrets, source IPs, or attribute allowlists. | Compare deployed configs and logs across both environments. |
| App receives wrong scheme or user info | Proxy not forwarding expected attributes, `tomcatAuthentication` misset, or direct backend access. | Check trust boundaries, auth config, and proxy-generated headers/attributes. |
| AJP port appears on public interface | Connector bound to all interfaces or legacy version defaults. | Bind to loopback/private IP, enforce firewall rules, and re-check sockets. |

When errors occur, never resolve them by removing the secret, setting `allowedRequestAttributesPattern=".*"`, or opening the firewall to the whole network. Pinpoint the exact layer rejecting traffic: TCP connection, shared secret, request attributes, or application routing.

## 13. Production AJP hardening checklist

- Confirm AJP is genuinely needed; disable the Connector if unused.
- Keep Tomcat updated with supported security patches.
- Bind the Connector to loopback or a specific private IP via `address`.
- Allow only approved proxy IPs to access TCP/8009 via firewalls/security groups.
- Configure a random, environment-unique `secret` and keep `secretRequired="true"`.
- Configure the matching secret on the proxy module and protect credential files.
- Set `allowedRequestAttributesPattern` to a minimal allowlist; avoid `.*`.
- Disable `tomcatAuthentication` only after verifying the proxy is a trusted authentication point.
- Never treat a shared secret as encryption; protect backend transport with private networks or tunnels/TLS when needed.
- Monitor connection failures, secret mismatches, rejected requests, and Connector config changes.
- Test both valid and rejected cases before deploying to production.
- Maintain procedures to rotate secrets and revoke access for decommissioned proxies.

AJP should be exposed only to trusted reverse proxies when genuinely required. Combining bind address, firewall, shared secret, and a request attribute allowlist reduces the attack surface layer by layer; keeping Tomcat patched, protecting transport, and monitoring configuration maintains that trust boundary in production operations.
