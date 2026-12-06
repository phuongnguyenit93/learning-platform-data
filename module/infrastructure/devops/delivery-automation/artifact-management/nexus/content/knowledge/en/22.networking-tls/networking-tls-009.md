# Verifying Multiple Repository Protocols Over the Same Network Infrastructure

## 1. Objective: One Network Path, Multiple Protocols

A single Nexus Repository instance commonly serves multiple client types simultaneously: Maven/Gradle resolving dependencies, npm downloading and publishing packages, Docker/OCI pulling images, `curl` fetching Raw files, or Terraform/Helm accessing registries. These clients may share the same HTTPS hostname and reverse proxy, yet their request paths, authentication, uploads, redirects, and repository routing differ.

Consequently, opening the Nexus UI in a browser is not enough to prove every protocol works. A reverse proxy might allow `GET` on UI pages while blocking `PUT`/`POST`, stripping `Authorization` headers, mis-rewriting paths, or timing out on large layers. Docker also needs dedicated registry routing via connectors, host mapping, or path-based routing.

This lesson belongs to the **Networking and TLS** chapter of the Sonatype Nexus Repository operations module. The goal is to design and verify end-to-end network paths across multiple repository protocols, covering inbound TLS, outbound TLS, reverse proxies, connectors/routing, firewalls, DNS, and client trust stores.

After this lesson, you will be able to:

1. Diagram request paths from clients to Nexus and from Nexus to upstreams.
2. Distinguish inbound TLS from outbound TLS.
3. Verify certificate chains, SANs, expiration, SNI, and trust stores.
4. Configure reverse proxies and forwarded headers.
5. Distinguish URL path routing for Maven/npm/Raw from Docker routing.
6. Verify HTTP methods, body sizes, timeouts, redirects, and authentication.
7. Run independent smoke tests for Maven, npm, Docker, and Raw.
8. Diagnose DNS, firewall, TLS, proxy, and protocol issues using evidence.

> **Principle:** A single HTTPS endpoint can serve multiple formats, yet each protocol must be tested with a real client. Separately verify DNS/TCP, TLS, routing, HTTP behavior, authentication, authorization, and uploads/downloads.

## 2. Network Architecture Elements to Distinguish

A common deployment places a reverse proxy in front of Nexus. Clients know only the public hostname; the reverse proxy terminates TLS and forwards requests to Nexus over an internal network. Nexus may need an outbound HTTP/HTTPS proxy to reach upstreams.

~~~mermaid
flowchart LR
  subgraph Clients["Client networks"]
    M["Maven / Gradle"]
    N["npm"]
    D["Docker / OCI"]
    R["curl / Raw"]
  end
  subgraph Edge["Ingress / DMZ"]
    LB["DNS / Firewall"]
    RP["Reverse proxy - TLS termination"]
  end
  subgraph Nexus["Repository network"]
    NX["Nexus Repository"]
    DB["Database"]
    BS["Blob store"]
  end
  subgraph Egress["Outbound network"]
    OP["HTTP / HTTPS proxy"]
    UP["Maven Central / npm / registries"]
  end
  M --> LB
  N --> LB
  D --> LB
  R --> LB
  LB --> RP
  RP -->|Internal HTTP or HTTPS| NX
  NX <--> DB
  NX <--> BS
  NX --> OP --> UP
~~~

There are two independent TLS flows:

- **Inbound TLS:** client → reverse proxy or Nexus. Certificates must be trusted by clients and hostnames must match SANs.
- **Outbound TLS:** Nexus → upstream or TLS-inspecting proxy. The trust store used by Nexus must trust the remote/proxy certificate chain.

Do not confuse the reverse proxy's public certificate with the CA Nexus needs for outbound connections. They protect opposite ends.

### 2.1. Connectivity Matrix

| Flow | Source | Destination | Protocol | What to verify |
|---|---|---|---|---|
| Client to Nexus | Developer/CI runner | Reverse proxy | TCP 443/HTTPS | DNS, route, certificate, SNI |
| Reverse proxy to Nexus | Reverse proxy | Nexus listener | Internal TCP | Forwarded headers, path, timeouts |
| Docker registry | Docker daemon | Connector or Docker route | HTTPS | Routing, certificate, registry API |
| Nexus to upstream | Nexus node | Remote registry/repository | HTTPS | Egress firewall, proxy, JVM trust |
| Nexus to HTTP proxy | Nexus node | Corporate proxy | HTTP/HTTPS | Proxy host/port, auth, bypass list |
| Nexus to database | Nexus node | Database | TCP/TLS per config | Network policy, trust, latency |
| Nexus to blob store | Nexus node | Storage endpoint | HTTPS/TCP per backend | Endpoint, credentials, timeouts |
| Admin access | Admin workstation | Nexus UI/API | HTTPS | VPN/allowlist, auth, least exposure |

Each flow requires an owner, hostname, port, DNS zone, network segment, and verification method. Never open database/blob-store ports to client networks just to work around repository access errors.

## 3. DNS, Routing, and Firewalls Before Checking TLS

A TLS handshake cannot succeed if the client connects to the wrong address or cannot reach the port.

### 3.1. DNS

~~~bash
nslookup nexus.example.org
nslookup docker.example.org
~~~

Cross-check results from developer workstations, CI runners, Kubernetes nodes/container runtimes, the Nexus server when calling upstreams, and external/VPN segments if supported.

Split-horizon DNS can return different IPs internally versus externally. Record the hostname, resolver, and returned IP; do not generalize from a single machine.

### 3.2. Port Reachability

Windows PowerShell:

~~~powershell
Test-NetConnection nexus.example.org -Port 443
Test-NetConnection nexus.example.org -Port 18443
~~~

Linux:

~~~bash
nc -vz nexus.example.org 443
nc -vz nexus.example.org 18443
~~~

A successful port check proves only TCP connectivity to the endpoint. It does not prove the certificate is valid, the reverse proxy routes accurately, or Nexus serves the intended repository.

### 3.3. Firewalls and Network Policies

For each request path, verify source CIDR/runner subnets, destination IP/port, reverse proxy to backend, Nexus egress to upstream, security groups/firewalls/Kubernetes `NetworkPolicy`, and return paths. Check MTU, idle timeouts, and connection tracking during long uploads/downloads.

Do not open entire port ranges just for testing. Identify the exact source/destination/port tuple from firewall logs and open the minimum required.

## 4. Inbound TLS: Which Endpoint Do Clients Trust?

There are two main ways to terminate inbound TLS:

1. **TLS termination at the reverse proxy:** the proxy accepts HTTPS and forwards to Nexus over internal HTTP or HTTPS.
2. **Nexus serving HTTPS directly:** the Nexus listener directly presents the certificate to clients.

Sonatype recommends a reverse proxy in many production deployments to centralize certificate management and minimize JVM keystore customization. Both models require clients to trust the CA chain and hostnames to match the certificate.

### 4.1. What Must the Certificate Satisfy?

| Field | Meaning | Common error |
|---|---|---|
| Subject Alternative Name (SAN) | DNS/IP identities attested by the certificate | Hostname used by client is absent from SAN |
| Not Before / Not After | Validity window | Certificate not yet valid or expired |
| Issuer/chain | CA and intermediates signing the certificate | Missing intermediate or untrusted CA |
| Key Usage / Extended Key Usage | Intended certificate usage | Certificate lacks server authentication usage |
| SNI | Hostname sent by client in TLS ClientHello | Proxy selects wrong certificate/default vhost |
| Private key | Key paired with the certificate | Mismatched key or improper permissions |

A certificate for `nexus.example.org` is not automatically valid for `docker.example.org`. If multiple subdomains are used, ensure complete SAN coverage or carefully managed wildcards.

### 4.2. Checking Chain and Hostname

~~~bash
openssl s_client \
  -connect nexus.example.org:443 \
  -servername nexus.example.org \
  -showcerts \
  -verify_return_error </dev/null
~~~

Check expiration and SAN:

~~~bash
openssl s_client -connect nexus.example.org:443 \
  -servername nexus.example.org </dev/null 2>/dev/null |
  openssl x509 -noout -subject -issuer -dates -ext subjectAltName
~~~

Check HTTP after handshake:

~~~bash
curl --fail --show-error --head \
  https://nexus.example.org/
~~~

Inspect the verify return code, subject/issuer, chain/intermediates, SANs, `NotBefore`/`NotAfter`, and which certificate is served for the given SNI. Never use flags that skip certificate verification as a production configuration. In a lab, if you need to separate routing errors from trust issues, pass a verified test CA via `--cacert`.

### 4.3. Internal CAs and Client Trust Stores

If your organization uses a private CA, install the root/intermediate CA into each client/runtime's trust store:

- Browser/OS trust store.
- Maven/Gradle Java trust store.
- Docker daemon trust configuration.
- Node.js/npm trust configuration.
- Python/pip or `curl` CA bundle.
- Container runtime on Kubernetes nodes.
- Terraform/Helm/Go if using dedicated trust stores.

Installing a CA into the OS does not guarantee every tool uses it. Java processes can use a separate trust store; the Docker daemon can use per-registry CA directories; container build processes do not necessarily inherit host CAs.

## 5. Reverse Proxy: Forwarding Requests and Responses Accurately

The reverse proxy must preserve hostnames/paths per design, pass forwarded headers, and permit required HTTP methods. Conceptual Nginx example:

~~~nginx
server {
    listen 443 ssl;
    server_name nexus.example.org;

    ssl_certificate     /etc/nginx/tls/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/privkey.pem;

    client_max_body_size 4g;

    location / {
        proxy_pass http://nexus-internal:8081;
        proxy_http_version 1.1;

        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Host $host;

        proxy_request_buffering off;
        proxy_buffering off;
        proxy_read_timeout 300s;
        proxy_send_timeout 300s;
    }
}
~~~

This is an illustrative template, not a drop-in configuration for every deployment. Tune body limits, timeouts, buffering, and upstream TLS to match policy/network needs. If the proxy connects to the backend over HTTPS, validate the backend certificate and pass the proper SNI/Host.

### 5.1. Headers to Verify Regularly

| Header | Purpose |
|---|---|
| Host | Expected request hostname |
| X-Forwarded-Host | External hostname |
| X-Forwarded-Proto | External scheme, typically `https` |
| X-Forwarded-For | Client IP across proxy chains |
| X-Real-IP | Client IP per proxy config |

Nexus or downstream components may use forwarded info to construct absolute URLs, redirects, or metadata. If `X-Forwarded-Proto` is wrong, clients may receive redirects to HTTP or URLs containing internal hostnames.

Trust forwarded headers only from controlled reverse proxies. The proxy must overwrite client-supplied headers rather than forwarding them untouched.

### 5.2. Base URL and Base Path

When Nexus is published at the root hostname:

~~~text
https://nexus.example.org/
~~~

Repository URLs typically take the form:

~~~text
https://nexus.example.org/repository/maven-public/
https://nexus.example.org/repository/npm-group/
https://nexus.example.org/repository/raw-releases/
~~~

If published under a base path such as `/nexus/`, check the Base URL capability/property and reverse proxy rewrites so Nexus generates valid URLs. Never rewrite URIs solely at the proxy while ignoring URLs Nexus emits in responses, redirects, or metadata.

Base paths also impact certain clients/formats and Docker routing. Verify with live requests and inspect URLs inside metadata.

### 5.3. HTTP Methods and Uploads

A reverse proxy might allow `GET`/`HEAD` while blocking `PUT`/`POST`/`PATCH`/`DELETE`. Test the methods each workflow needs:

| Protocol/workflow | Common methods | Purpose |
|---|---|---|
| Browser/UI | `GET`/`POST` | UI pages/APIs |
| Maven | `GET`/`HEAD`, `PUT`/`POST` per endpoint/client | Resolve and deploy |
| npm | `GET`, `PUT`, `POST` | Metadata, tarballs, publish |
| Docker Registry | `GET`, `HEAD`, `POST`, `PATCH`, `PUT`, `DELETE` per flow | Manifests and blobs |
| Raw | `GET`/`HEAD`, `PUT` | File downloads/uploads |
| REST API | `GET`/`POST`/`PUT`/`PATCH`/`DELETE` per endpoint | Administration and components |

Do not open all methods across all paths indiscriminately. For resumable Docker uploads, test `POST` initiation, `PATCH` chunk uploads, and `PUT` upload completion.

### 5.4. Body Size, Buffering, and Timeouts

- HTTP 413: body size limit.
- HTTP 408/499: request timeout or client disconnect.
- HTTP 502/504: proxy failed to connect/wait on upstream.
- Mid-upload stalls: buffering, temp disk space, connection resets, or idle timeouts.
- Slow downloads: proxy buffering, storage latency, or upstream throttling.

Size body limits and timeouts according to the largest artifact, concurrent upload count, and bandwidth. Do not set unlimited values if doing so introduces DoS or disk exhaustion risks.

## 6. Outbound HTTPS: Nexus Connecting Upstream

Proxy repositories require Nexus to reach remote hosts. Outbound traffic can go direct or through a corporate HTTP/HTTPS proxy. This is a distinct flow from the inbound reverse proxy.

### 6.1. Configuring Nexus HTTP/HTTPS Proxy

In Nexus HTTP/Proxy Settings:

1. Enable HTTP Proxy or HTTPS Proxy per network topology.
2. Enter the proxy hostname/IP in the Host field—never a full URL.
3. Enter the port.
4. Configure authentication if required by the proxy.
5. Configure Hosts to exclude so Nexus connects directly to approved targets.
6. Save and test a specific upstream.

Distinguish clearly:
- Reverse proxy: receives client requests and forwards them to Nexus.
- Outbound proxy: receives requests emitted by Nexus heading upstream.

A server can both sit behind a reverse proxy and use an outbound proxy, yet logs and configurations for the two flows must stay separate.

### 6.2. TLS-Intercepting Proxies and PKIX Errors

Corporate proxies may decrypt HTTPS and re-sign certificates with an internal CA. Nexus trusts CAs in JVM `cacerts` by default; certificates issued by an internal proxy may not be trusted.

Common error:

~~~text
PKIX path building failed
unable to find valid certification path to requested target
SunCertPathBuilderException
~~~

Resolution:

1. Confirm whether the HTTPS proxy intercepts TLS.
2. Obtain the official root/intermediate CA from the network/security team.
3. Verify the fingerprint and CA origin via a trusted channel.
4. Add the CA to the trust store used by Nexus per version/deployment docs.
5. Check outbound requests and `nexus.log`.
6. Document owner, expiry, and CA rotation procedure.

Never grab an arbitrary certificate from a failing connection and trust it without verifying its fingerprint. Trusting an internal CA broadly is a security decision, not merely a bug fix.

### 6.3. Nexus Trust Store and JVM Trust Store

Nexus provides an interface to manage SSL Certificates/Trust Store depending on version. When installing a CA:

- Identify the exact trust store used by the outbound feature.
- Verify the CA chain and remote hostname.
- Avoid adding leaf certificates instead of the CA if remote certs rotate frequently.
- Track expiration of internal CAs.
- Never overwrite Java `cacerts` with an unverified file.
- After upgrades, verify that trust stores/custom JVM options remain applied.

## 7. Docker Is an Important Routing Exception

Maven, npm, and Raw typically use HTTP URL paths containing the repository name:

~~~text
https://nexus.example.org/repository/maven-public/
https://nexus.example.org/repository/npm-group/
https://nexus.example.org/repository/raw-releases/
~~~

Docker clients do not use `/repository/<repo-name>` paths in traditional image references. A Docker image reference consists of `hostname:port` and `namespace/image`. Consequently, Nexus requires a dedicated Docker routing method.

### 7.1. Docker Routing Methods

| Method | How it works | Key considerations |
|---|---|---|
| Reverse proxy | Maps ports/subdomains to Docker repository base paths | Avoids per-repo connector ports; mapping resides at proxy |
| Path-based routing | Repository name appears in the URL path | New in Nexus 3.83.0; verify version and client support |
| Port connectors (legacy) | Assigns an HTTP/HTTPS port per Docker repository | Keep connector count low; Sonatype recommends fewer than 20 |

Per Docker Registry documentation, use only one routing method at a time. Do not mix port connectors, reverse proxy mapping, and path routing outside supported designs/migration guides.

### 7.2. Docker via Reverse Proxy

Host mapping example:

~~~text
https://docker.example.org
        |
        v
Reverse proxy
        |
        v
http://nexus-internal:8081/repository/docker-hosted
~~~

Client:

~~~bash
docker login docker.example.org
docker pull docker.example.org/team-a/payment-api:4.8.1
docker push docker.example.org/team-a/payment-api:4.8.2
~~~

The reverse proxy must map accurately to the base repository path and preserve required headers. Multiple repositories require unique hostnames/subdomains or port mappings managed centrally.

### 7.3. Docker via Port Connector

Example:

~~~text
docker-hosted: 18443
docker-proxy: 18444
docker-group: 18445
~~~

Client:

~~~bash
docker login registry.example.org:18445
docker pull registry.example.org:18445/team-a/payment-api:4.8.1
~~~

A Nexus connector can listen on HTTPS directly or HTTP behind reverse-proxy SSL termination. When the proxy terminates TLS, the Docker client still connects over HTTPS to the proxy, which forwards HTTP to the internal connector.

### 7.4. Docker Certificate Trust

The Docker daemon must trust the certificate for the exact hostname and port the client uses. On Linux engines, the CA directory follows the form:

~~~text
/etc/docker/certs.d/registry.example.org:18445/ca.crt
~~~

On Windows/macOS Docker Desktop, CA trust locations and methods vary by version/engine; follow the corresponding Docker documentation. Installing a CA into a browser/OS does not prove the Docker daemon trusts the certificate.

### 7.5. Testing the Docker Registry API

~~~bash
curl --fail --show-error --include \
  https://docker.example.org/v2/
~~~

The endpoint may return `200` or `401` with a `WWW-Authenticate` challenge depending on authentication. What matters is accurate TLS/routing and a reachable challenge URL/realm. If the realm returns an internal hostname or wrong HTTP scheme, `docker login` can fail even when `/v2/` responds.

Additional tests:

~~~bash
docker login docker.example.org
docker pull docker.example.org/team-a/network-smoke-test:0.1.0
docker push docker.example.org/team-a/network-smoke-test:0.1.1
~~~

Use lab images/tags; never overwrite real releases.

## 8. Smoke Tests Over the Same Infrastructure

A test suite must prove both read and write for every format.

### 8.1. Maven

Resolve a dependency via group:

~~~bash
mvn -U dependency:get \
  -Dartifact=com.acme:network-smoke-test:1.0.0 \
  -DremoteRepositories=nexus::default::https://nexus.example.org/repository/maven-public/
~~~

To test deploy, use a lab hosted repo and configured server credentials; never use a production release repository unless dedicated smoke-test artifacts/versions exist.

### 8.2. npm

Check metadata:

~~~bash
npm view @acme/network-smoke-test version \
  --registry=https://nexus.example.org/repository/npm-group/
~~~

Publish a lab package to the hosted endpoint:

~~~bash
npm publish --registry=https://nexus.example.org/repository/npm-hosted/
~~~

npm may use auth tokens in `.npmrc`. Redact output and never print config files containing secrets.

### 8.3. Docker

~~~bash
docker login docker.example.org
docker pull docker.example.org/team-a/network-smoke-test:0.1.0
docker push docker.example.org/team-a/network-smoke-test:0.1.1
~~~

Verify the manifest digest after pushing and pull back by digest.

### 8.4. Raw

~~~bash
curl --fail --show-error --head \
  https://nexus.example.org/repository/raw-releases/network-smoke-test/manifest.json

curl --fail --show-error \
  --upload-file ./manifest.json \
  https://nexus.example.org/repository/raw-releases/network-smoke-test/manifest.json
~~~

Uploads require credentials if the repository is private. After uploading, download again and compare SHA-256 checksums.

### 8.5. End-to-End Matrix

| Protocol | DNS/TLS | Read | Write | Evidence |
|---|---|---|---|---|
| Maven | Valid hostname/chain | Resolve via group | Deploy to lab hosted | Artifact resolved/deployed |
| npm | Valid hostname/chain | Metadata/tarball | Publish lab package | Version in hosted |
| Docker | Valid registry hostname/port & challenge | Pull image | Push image | Manifest/layer digest |
| Raw | Correct HTTPS/path | GET/HEAD file | PUT file | SHA-256 matches |
| Terraform/Helm/other | Format-specific hostname/CA/protocol | Client command | Publish if workflow supports | Client output/server logs |

If one protocol fails, do not assume the entire TLS infrastructure is broken. Classify by layer: DNS, TCP, TLS, HTTP, reverse proxy routing, Nexus repository mapping, authentication, authorization, format semantics, or storage.

## 9. Redirects, URLs, and Response Headers

Package managers may follow redirects or receive metadata pointing to secondary URLs. Thus, the UI may work while clients call an un-allowlisted host/port.

~~~bash
curl -sS -D - -o /dev/null \
  https://nexus.example.org/repository/npm-group/
~~~

Inspect status code, `Location`, `Content-Type`, `Content-Length`, `WWW-Authenticate`, hostnames/ports inside absolute URLs, redirect schemes, and whether internal URLs leak.

Never use `curl -k` to conclude a certificate is valid. To separate routing from trust in a lab, pass a verified test CA via `--cacert`.

## 10. Observability and Logging

When a client fails, collect logs with aligned timestamps/timezones across all layers:

| Layer | Data |
|---|---|
| Client | Command, version, endpoint, exit code, sanitized stderr |
| DNS | Resolver, hostname, IP |
| TCP/firewall | Source/destination IP, port, allow/deny/reset |
| TLS | SNI, issuer/SAN/expiry, handshake error |
| Reverse proxy | Access/error logs, upstream status/time, method/path |
| Nexus | `nexus.log`, request/access/audit logs per config |
| Outbound proxy | `CONNECT`, upstream host, proxy auth, TLS inspection |
| Upstream | HTTP status, rate limit, availability, redirects |
| Storage | Blob store latency/capacity, I/O errors |

Protect logs from secret exposure. `Authorization` headers, npm tokens, Docker credentials, and query parameters can hold secrets. Redact before attaching to incidents/tickets.

### 10.1. Distinguishing Error Codes

| Error | Suggested layer to investigate |
|---|---|
| DNS NXDOMAIN | DNS record/resolver |
| Connection refused | Service not listening or wrong port mapping |
| Timeout | Firewall drop, routing, overloaded upstream, or proxy |
| TLS unknown CA / PKIX | Trust chain or TLS inspection |
| Hostname mismatch | SAN/SNI/certificate |
| HTTP 301/302 | Base URL, forwarded scheme/host, redirects |
| HTTP 401 | Authentication/realm/credentials |
| HTTP 403 | Authorization, repository policy, or WAF |
| HTTP 404 | Path/repository routing or missing artifact |
| HTTP 413 | Proxy/request body limit |
| HTTP 429 | Rate limit at proxy/upstream |
| HTTP 502/504 | Reverse proxy cannot reach/wait on Nexus |
| Docker unauthorized | Registry challenge/realm/connector/auth |
| Maven PKIX | Java trust store/JVM egress path |
| npm ECONNRESET | Proxy, TLS, connection reuse, or network reset |

HTTP statuses are clues, not root-cause conclusions. Compare client responses, reverse proxy logs, and Nexus logs to find where the request stopped.

## 11. Certificate Rotation and Network Changes

Working TLS today does not guarantee certificates remain valid after rotation. Maintain an inventory of hostnames/SANs, issuers/intermediates, `NotAfter` dates, private key owners, endpoints/clients, trust stores, responsible owners, and overlap/rollback windows.

### 11.1. Certificate Rotation Procedure

1. Issue the new certificate with valid SANs/chain.
2. Verify certificate/key pair and expiration.
3. Install on the reverse proxy or Nexus listener per architecture.
4. Reload services using supported product/proxy procedures.
5. Inspect SNI and the live certificate presented by the endpoint.
6. Test browser, Maven, npm, Docker, and `curl`.
7. Verify upstream trust if outbound CAs also changed.
8. Once all clients pass, revoke/retire the old certificate per policy.

With private CAs, distribute the new CA before servers swap certificates. Never delete the old trust anchor before all endpoints have finished transitioning.

### 11.2. Changing Reverse Proxies or Hostnames

When changing hostnames, ports, base paths, or routing, update DNS and SANs; Maven settings/POMs, `.npmrc`, Docker daemon trust, and registry addresses; CI variables; firewall allowlists; Docker routing; redirects; and metadata URLs. Record old/new endpoints and a rollback map.

## 12. Production Deployment Checklist

| Group | Pass condition |
|---|---|
| DNS | Endpoints resolve accurately from every required network |
| Firewall | Only required sources/destinations/ports open |
| Inbound TLS | SAN, chain, expiry, and SNI valid |
| Client trust | Browser, Java, Docker, Node, and other tools trust the CA |
| Reverse proxy | Preserves `Host`, forwarded headers, and paths |
| Request methods | `GET`/`HEAD`/`PUT`/`POST`/`PATCH` verified per workflow |
| Upload | Body limits, buffering, and timeouts match artifact sizes |
| Docker routing | Single routing method chosen and tested |
| Outbound proxy | Nexus reaches upstreams via intended egress path |
| Outbound TLS | Nexus trust store trusts upstream/proxy CAs |
| Auth | Challenges/realms/redirects work, secrets never leak |
| Read/write | Maven/npm/Docker/Raw smoke tests all pass |
| Observability | Client, proxy, Nexus, and firewall logs collected |
| Certificate lifecycle | Owner, expiry monitor, rotation, and rollback in place |
| Recovery | Endpoint/route rollback plan and assigned owner |

## 13. Scenario-Based Troubleshooting

### 13.1. Browser Opens Nexus, Yet Maven Reports PKIX

Maven may use a Java trust store distinct from the browser. Inspect Maven's actual JVM, configured trust store, CA chain, and TLS inspection. Import the CA into the exact trust store used by the JVM—not solely into the OS store.

### 13.2. npm GET Works, Yet Publish Fails

The proxy may permit only `GET`/`HEAD` or block large bodies, tokens may be stripped, publish paths may not route properly, or the hosted role may lack permissions. Compare methods/paths/statuses in proxy and Nexus logs; test `PUT`/`POST` with a lab package.

### 13.3. Docker /v2/ Responds, Yet Login Fails

Inspect the `WWW-Authenticate` challenge, realm URL, scheme, hostname, connector/routing, and Docker CA trust. The realm may return an internal URL or HTTP; clients fail if they cannot reach the token endpoint.

### 13.4. Docker Pull Works, Yet Push Times Out

Layer pushes are large and resumable. Check `POST`/`PATCH`/`PUT`, request buffering, body size, idle timeouts, connectors, and blob store throughput. Inspect every upload route rather than just `/v2/`.

### 13.5. Nexus Proxy Cannot Fetch Upstream, Yet curl Works on Admin Workstation

The Nexus process has its own egress context. Inspect HTTP/HTTPS proxy settings, proxy auth, Hosts to exclude, JVM trust store, node DNS/network policies, and `nexus.log`. Workstation `curl` does not prove the Nexus server shares the same route/trust.

### 13.6. Clients Receive Redirects to HTTP or Internal Hostnames

Inspect `X-Forwarded-Proto`, `X-Forwarded-Host`, `Host` preservation, Nexus Base URL, and base paths. Verify the proxy overwrites client-supplied forwarded headers and Nexus generates valid absolute URLs.

### 13.7. One Format Works, Another Fails

Compare routing methods, connectors, HTTP methods, body sizes, auth realms, and client trust. Docker uses distinct routing; Maven/npm/Raw typically use repository paths. Never substitute a homepage `curl` for format-specific smoke tests.

## 14. Lab Exercise: Verifying Multiple Protocols Over Shared Infrastructure

### Part A — Verify Inbound TLS

1. Identify Nexus and Docker endpoint hostnames.
2. Run DNS lookups from a workstation and CI runner.
3. Check port 443 and connector ports if applicable.
4. Run OpenSSL/`curl` with exact SNI.
5. Record SAN, issuer, expiry, and verification results.
6. Confirm Java and the Docker daemon trust the CA.

### Part B — Verify Reverse Proxy

1. Inspect reverse proxy logs for UI `GET`.
2. Send `GET` to a repository endpoint.
3. Test `PUT`/`POST` against a lab repository.
4. Verify `Host`, `X-Forwarded-Proto`, and paths.
5. Upload a small file and a file near the expected size limit.
6. Check timeouts, 413, 502, and 504.
7. Correlate proxy upstream statuses with Nexus logs.

### Part C — Verify Outbound Proxy/TLS

1. Configure the outbound proxy in lab Nexus.
2. Verify DNS and TCP from Nexus to the proxy.
3. Request an uncached component through a proxy repository.
4. If TLS inspection is active, add the verified CA to the appropriate trust store.
5. Check `nexus.log` and upstream responses.
6. Compare behavior when the hostname is listed in Hosts to exclude.

### Part D — Per-Protocol Smoke Tests

1. Maven resolve via group and deploy to lab hosted.
2. npm view metadata via group and publish a lab package.
3. Docker login/pull/push via the selected routing method.
4. Raw `GET`/`HEAD`/`PUT` on a lab manifest.
5. Re-download and compare checksums/digests.
6. Record results by protocol, endpoint, client version, and timestamp.

### PASS Criteria

| Criterion | Evidence |
|---|---|
| Network path | DNS, TCP, and firewall routes verified |
| Inbound TLS | Chain/SAN/SNI/expiry valid |
| Client trust | Java/Node/Docker/curl trust the CA |
| Reverse proxy | Headers, paths, methods, and body size accurate |
| Outbound TLS | Nexus trusts upstream/proxy CAs |
| Docker routing | Connector/reverse proxy/path routing matches version |
| Maven/npm/Raw | Read and write smoke tests succeed |
| Observability | Logs across layers correlate by timestamp |
| Certificate lifecycle | Rotation/rollback plan has an owner |
| Security | Secrets redacted, TLS verification never disabled |

## 15. Self-Check Questions

1. **How do inbound TLS and outbound TLS differ?** Inbound protects clients to Nexus; outbound protects Nexus to upstreams/proxies.
2. **Does opening the UI in a browser prove Maven/Docker work?** No; each client/protocol must be tested separately.
3. **With TLS termination at a reverse proxy, which certificate must clients trust?** The certificate presented by the proxy for the hostname clients use.
4. **Why can Maven fail with PKIX even when browsers have no error?** Maven's JVM may use a different trust store than the OS/browser.
5. **How does a TLS-inspecting proxy cause PKIX errors?** The proxy re-signs certificates using an internal CA that Nexus does not yet trust.
6. **What does `X-Forwarded-Proto` do?** Passes the external scheme so the backend generates accurate URLs/redirects.
7. **Does Docker use `/repository/<name>` paths like Maven?** No; Docker requires connectors, reverse proxy mapping, or path-based routing.
8. **How many Docker port connectors should be opened?** Sonatype recommends fewer than 20 connectors/repositories per instance; consider a reverse proxy.
9. **Which version introduced Docker path-based routing?** 3.83.0 per current documentation.
10. **Can all Docker routing methods be used simultaneously?** No; documentation permits only one method at a time.
11. **Why might `GET` succeed while `PUT` fails?** A proxy/WAF may block the method, request body, or upload timeout.
12. **How does an outbound proxy differ from a reverse proxy?** Outbound carries Nexus out to upstreams; reverse proxy carries clients in to Nexus.
13. **What does HTTP 413 typically indicate?** Body/request size limit exceeded at a proxy/gateway.
14. **Is Docker `/v2/` returning 401 always an error?** No; it can be a valid auth challenge as long as the realm is reachable.
15. **What must be tested after rotating a certificate?** SNI, SAN, chain, client trust, and smoke tests for all protocols.

## Official References

- [Sonatype – Configuring SSL](https://help.sonatype.com/en/configuring-ssl.html): inbound TLS and SSL termination.
- [Sonatype – Run Behind a Reverse Proxy](https://help.sonatype.com/en/run-behind-a-reverse-proxy.html): reverse proxies, forwarded headers, base URL, and production considerations.
- [Sonatype – Docker Registry](https://help.sonatype.com/en/docker-registry.html): Docker routing methods, path-based routing from 3.83.0, and port connectors.
- [Sonatype – Docker Repository Reverse Proxy Strategies](https://help.sonatype.com/en/docker-repository-reverse-proxy-strategies.html): port mapping, host mapping, and routing limits.
- [Sonatype – HTTP Request and Proxy Settings](https://help.sonatype.com/en/http-request-and-proxy-settings.html): outbound HTTP/HTTPS proxies, authentication, and excluded hosts.
- [Sonatype – Trust SSL Certificate Issued by HTTP Proxy](https://support.sonatype.com/hc/en-us/articles/23899141705363-Repository-How-to-trust-the-SSL-certificate-issued-by-the-HTTP-proxy-server-in-Nexus-Repository-3): TLS interception and PKIX, updated 2026-03-24.
- [Sonatype Support – Docker Repository Configuration and Client Connection](https://support.sonatype.com/hc/en-us/articles/115013153887-Docker-Repository-Configuration-and-Client-Connection): Docker connectors, direct TLS, and reverse proxy TLS termination.

*Hostnames, ports, repositories, certificate paths, artifacts, and credentials in examples are illustrative. Verify UI/API behavior, routing options, and trust-store behavior against your exact Nexus version/edition and Docker client version. Before production, run complete smoke tests using real clients in every network segment and archive redacted evidence.*