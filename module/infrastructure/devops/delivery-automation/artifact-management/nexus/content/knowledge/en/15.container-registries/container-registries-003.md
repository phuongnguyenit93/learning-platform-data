# Choosing an Endpoint Strategy via Port, Domain Name, or Reverse Proxy

> **Chapter:** Container  
> **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS — learn to operate Sonatype Nexus Repository to manage and distribute artifacts across build/release pipelines, including hosted/proxy/group repositories, Maven, npm, Docker registry, access permissions, retention policies, CI/CD integration, backup, and troubleshooting.

## Learning Objectives

After this lesson, you will be able to:
1. Explain the endpoints Docker/OCI clients use to access a registry.
2. Compare Docker connector ports, hostnames/virtual hosts, and reverse proxies.
3. Choose an approach based on DNS, TLS, firewalls, CI runners, and Kubernetes.
4. Configure routing, authentication, and privileges for pull/push.
5. Test endpoints and diagnose DNS, TLS, 401/403, 404, and timeout errors.
6. Plan a controlled endpoint migration.

## 1. What Is a Registry Endpoint?

Docker images are typically referenced as follows:

~~~text
registry.example.com/team/inventory-api:2.4.0
~~~

`registry.example.com` is the registry endpoint; the remainder identifies the image and tag. When a stable content identifier is required, consumers can use a digest such as `registry.example.com/team/inventory-api@sha256:<digest>`.

With Sonatype Nexus Repository, a Docker repository can be hosted, proxy, or group. Clients must connect to an endpoint properly mapped to the repository under the **Docker Registry HTTP API**. UI page URLs or Maven URLs like `/repository/maven-public/` do not automatically act as a Docker registry.

| Component | Example | Responsibility |
| --- | --- | --- |
| Nexus repository | `docker-internal` | Hosted/proxy/group logical configuration |
| Connector/listener | Dedicated port for the Docker repository | Accepts requests and binds to the repository |
| Public endpoint | `registry.example.com:5443` | Address used by Docker clients |

The public endpoint can connect directly to the connector or pass through a reverse proxy/load balancer. A proxy does not replace a repository recipe; it routes requests to the appropriate listener.

~~~mermaid
flowchart LR
    C["Docker / OCI client"] --> D["DNS resolve"]
    D --> T["TCP + TLS"]
    T --> R["Connector or reverse proxy"]
    R --> N["Nexus Docker repository"]
    N --> B["Blob store and metadata"]
    N --> U["Upstream registry when proxy needs to fetch"]
~~~

Pulling from hosted returns stored images; proxy may need to reach upstream on cache misses/revalidation; group resolves across same-format members per configuration.

## 2. Three Approaches to Exposing Endpoints

Three common deployment approaches are:
- **Docker connector port:** Nexus listens for the repository on a dedicated port; clients use hostname plus port.
- **Hostname/virtual host:** clients use dedicated hostnames; DNS and routing mechanisms map hostnames to repositories.
- **Reverse proxy:** a proxy/load balancer receives requests, handles TLS, and forwards to the corresponding connector/repository.

UI field names and support capabilities vary by Nexus version/edition. Always verify documentation for the actual version; do not assume every release supports every virtual-host routing style.

| Criterion | Connector port | Hostname / virtual host | Reverse proxy |
| --- | --- | --- | --- |
| Client endpoint | `registry.example.com:5443` | `docker-internal.example.com` | Hostname/port exposed by proxy |
| DNS | Can use one hostname with multiple ports | One record per host or wildcard | DNS points to proxy/LB |
| TLS | Certificate must match hostname | Appropriate SAN/wildcard certificate for host | Usually terminates TLS at proxy; upstream TLS optional |
| Repository distinction | Dedicated port | Hostname route | Host/path rules to connector |
| Advantages | Direct, easy to understand | Memorable endpoints, convenient port 443 usage | Centralizes TLS, routing, ACLs, and logs |
| Limitations | Must open/manage multiple ports | Requires DNS, certs, and mapping | Adds timeout/body-size/header layers to configure |

No single approach is optimal for every environment. Repository count, firewall policies, DNS/PKI management capabilities, and CI/Kubernetes locations determine the choice.

## 3. Approach A — Docker Connector Port

Example mapping:

| Repository | Format/type | Illustrative Port | Endpoint |
| --- | --- | ---: | --- |
| `docker-internal` | Docker hosted | 5443 | `registry.example.com:5443` |
| `docker-proxy` | Docker proxy | 5444 | `registry.example.com:5444` |
| `docker-all` | Docker group | 5445 | `registry.example.com:5445` |

The ports are examples; choose unused ports and configure listeners according to Nexus version capabilities. Workflow:
1. Create the repository with the right type: hosted for internal pushes, proxy for upstream fetches, group for consolidated pulls if needed.
2. Configure the appropriate Docker connector for the repository.
3. Open the port from allowed networks via host firewall, security groups, and load balancers.
4. Set up HTTPS/certificates matching the hostname.
5. Configure the authentication realm and pull/push privileges.
6. Test Docker login, push a lab image to hosted, and pull through the intended endpoint.

Client example:

~~~bash
docker login registry.example.com:5443
docker tag inventory-api:2.4.0 registry.example.com:5443/team/inventory-api:2.4.0
docker push registry.example.com:5443/team/inventory-api:2.4.0
docker pull registry.example.com:5443/team/inventory-api:2.4.0
~~~

Pushes target the hosted endpoint where the account holds permissions. Pulls can use hosted or group. Do not assume a group is a push target. Connector ports fit labs or internal networks permitting custom ports; if the edge only opens 443, hostname/reverse proxy may be more suitable.

## 4. Approach B — Hostname or Virtual Host

Example endpoints:

~~~text
docker-internal.example.com
docker-proxy.example.com
docker-all.example.com
~~~

DNS needs to point the hostnames to a proxy/load balancer or infrastructure capable of routing to the right Docker connector. A hostname alone does not select a repository; there must be Host header/SNI mapping or a virtual-host mechanism supported by Nexus.

| Public Hostname | Example Internal Target | Repository | Purpose |
| --- | --- | --- | --- |
| `docker-internal.example.com` | Connector 5443 | `docker-internal` | Internal push/pull |
| `docker-proxy.example.com` | Connector 5444 | `docker-proxy` | Pull/cache upstream |
| `docker-all.example.com` | Connector 5445 | `docker-all` | Consolidated pull |

The advantage is clean endpoints, clear repository distinction, and standard HTTPS port usage. In return, DNS, certificates, SNI, and routes must be managed. When changing hostnames, update Docker logins, image references, CI variables, Kubernetes manifests, `imagePullSecrets`, and allowlists.

Creating a DNS record alone is not enough. Verify that requests for each hostname actually reach the intended connector/repository.

## 5. Approach C — Centralized Reverse Proxy

A reverse proxy/ingress accepts connections and forwards them to Docker connectors. It can terminate TLS at the edge, enforce ACLs, restrict sources, generate access logs, and route by hostname.

~~~mermaid
flowchart TD
    C["CI / Developer / Kubernetes node"] -->|"HTTPS 443"| LB["Reverse proxy / load balancer"]
    LB -->|"Host: docker-internal"| H["Nexus connector :5443"]
    LB -->|"Host: docker-proxy"| P["Nexus connector :5444"]
    LB -->|"Host: docker-all"| G["Nexus connector :5445"]
    H --> N["Nexus Repository"]
    P --> N
    G --> N
~~~

The reverse proxy must preserve protocol elements:
- HTTP methods required by the registry, such as GET, HEAD, POST, PATCH, PUT, and others per operation/API.
- `/v2/`, manifest, blob, and upload session paths; do not arbitrarily rewrite prefixes.
- `WWW-Authenticate`, `Authorization`, and bearer token challenge/response.
- Proper Host/scheme/forwarded headers so URLs and redirects are generated accurately.
- Large streaming/bodies, read/write timeouts, and proper redirect/range behavior.
- TLS hostname, SNI, and certificate chain; if using upstream TLS, verify the Nexus certificate.

If proxy timeouts are too short or large layers are buffered into memory/temp disk, push/pull can fail even when login succeeds.

### Illustrative Nginx Example

The snippet below only illustrates a virtual host; do not use verbatim in production. Adjust upstream, TLS, forwarded headers, timeouts, body size, logging, and auth to match the actual architecture:

~~~nginx
server {
    listen 443 ssl;
    server_name docker-internal.example.com;
    ssl_certificate /etc/ssl/certs/docker-internal.crt;
    ssl_certificate_key /etc/ssl/private/docker-internal.key;
    client_max_body_size 0;
    proxy_read_timeout 900s;
    proxy_send_timeout 900s;
    location / {
        proxy_pass http://nexus.example.internal:5443;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Real-IP $remote_addr;
    }
}
~~~

`client_max_body_size 0` disables body limits in Nginx; consider this only when appropriate quotas/limits exist at another layer and resource risks are understood. The example uses HTTP upstream; if proxy-to-Nexus encryption is required, configure HTTPS upstream and verify the CA rather than skipping certificate checks. For multiple repositories, use separate server blocks/rules or a verified virtual-host mechanism.

## 6. Choosing an Approach by Environment

| Condition | Typically Suitable Approach | Reason |
| --- | --- | --- |
| Small lab, network allows custom ports | Connector port | Fewer layers, easy to verify |
| Only HTTPS 443 open, DNS/PKI available | Hostname + reverse proxy | Uses standard port |
| Many Docker hosted/proxy/group repos | Hostname or reverse proxy | Easy to distinguish routes |
| Kubernetes already has managed ingress | Reverse proxy/ingress | Shares TLS, monitoring |
| CI runners outside internal network | Public/partner HTTPS endpoint | Avoids opening multiple direct ports |
| Centralized egress/audit requirement | Centralized proxy | Edge ACLs and logging |

Before finalizing, answer: are clients on laptops, cloud runners, or Kubernetes nodes? Does the network permit custom ports? Who manages DNS/certificates? Does the proxy support large streaming uploads? How many repositories are there? Are URLs generated by the token realm reachable from clients? Which image references and secrets are impacted by endpoint changes?

## 7. DNS, TLS, and Firewalls

**DNS:** create A/AAAA/CNAME records per architecture; test from the exact runners/nodes; with split-horizon DNS, test both internal and external networks. Low DNS TTL helps cutover, but does not guarantee all resolvers update immediately.

**TLS:** certificates must contain the public hostname in the SAN and be trusted by the Docker engine/container runtime. With connector ports, the port is not in the SAN, but the hostname must match. If TLS terminates at the proxy, clients verify the proxy certificate; the proxy must verify the Nexus certificate when upstream TLS is used.

Do not use `--tls-verify=false`, insecure registry, or disable certificate verification as a default workaround. For internal CAs, install the CA into the appropriate trust store of Docker/container runtime and the OS.

**Firewall:** open only required sources/ports. Example:

| Source | Destination | Port | Purpose |
| --- | --- | ---: | --- |
| Developer workstation | Public endpoint | 443 or connector port | Pull/push per permissions |
| CI runner | Registry endpoint | 443/exposed port | Pull base images, push images |
| Kubernetes node/runtime | Registry endpoint | 443/exposed port | Pull images when starting Pods |
| Reverse proxy | Nexus connector | Internal port | Forward requests to right repository |
| Nexus proxy | Upstream registry | 443 | Fetch manifests/layers |

Kubernetes nodes/container runtimes may pull images before a container starts; Pod network policies are insufficient to prove nodes can reach the registry.

## 8. Authentication, Tokens, and Repository Privileges

Docker login typically uses the registry hostname/port. Nexus requires an appropriate realm for the Docker bearer token flow depending on version; if behind a reverse proxy, the challenge must be reachable by clients.

- Token realm/auth challenge must advertise a realm/service URL that clients can resolve.
- Preserve `WWW-Authenticate`, `Authorization`, `Host`, and scheme through the proxy.
- Enable anonymous pull only when the organization explicitly accepts it; never open anonymous push.
- CI publishers use service accounts with write permissions to required Docker hosted repositories.
- Kubernetes pull secrets or credential providers only need read permissions.
- Verify tokens are not redirected or sent to unexpected hosts/paths.

Example hosted push:

~~~bash
docker login docker-internal.example.com
docker tag inventory-api:2.4.0 docker-internal.example.com/team/inventory-api:2.4.0
docker push docker-internal.example.com/team/inventory-api:2.4.0
~~~

Example group pull:

~~~bash
docker login docker-all.example.com
docker pull docker-all.example.com/team/inventory-api:2.4.0
~~~

Illustrative hostnames must have proper DNS/TLS/routing configured. If using a connector port, include the actual port in login and image references.

## 9. Testing Registry HTTP API and Endpoints

Basic request:

~~~bash
curl -i https://docker-internal.example.com/v2/
~~~

The endpoint may return `200 OK` or `401 Unauthorized` with a `WWW-Authenticate` challenge depending on anonymous/auth policies. **A 401 before logging in can be normal behavior**; verify the challenge points to a reachable token realm and subsequent login/pull succeeds.

| Check | Evidence |
| --- | --- |
| DNS | Hostname resolves to expected IP/LB |
| TCP | Port open from client network |
| TLS | Valid certificate, matching SAN/chain |
| Registry API | `/v2/` returns expected response |
| Auth challenge | `WWW-Authenticate` has reachable realm/service |
| Pull hosted | Lab image pulls and digest matches |
| Push hosted | CI publisher pushes lab image successfully |
| Pull group/proxy | Image retrieved through expected endpoint |
| Logging | Requests appear properly at edge and Nexus |

Inspect manifest if Buildx is available:

~~~bash
docker buildx imagetools inspect docker-all.example.com/team/inventory-api:2.4.0
~~~

After pushing, record the registry-confirmed digest and use `image@sha256:...` in production when content pinning is needed.

## 10. Common Endpoint Errors

| Symptom | Possible Cause | Investigation Steps |
| --- | --- | --- |
| `no such host` | Wrong DNS record/resolver/split DNS | Check DNS from the exact runner/node |
| `connection refused` | Wrong port or listener not open | Check connector, firewall, service |
| Timeout | Firewall drop, routing, or slow proxy/Nexus | TCP probe, LB/Nexus logs, latency |
| Certificate mismatch | Hostname mismatches SAN or wrong SNI route | Check certificate and virtual host |
| `x509: certificate signed by unknown authority` | CA not trusted by Docker runtime | Install CA in proper trust store |
| `401 Unauthorized` | Missing/wrong token or wrong realm/challenge | Read `WWW-Authenticate`, auth logs |
| `403 Forbidden` | Authenticated user lacks privilege | Check read/write roles |
| `404` via group | Wrong image path/tag or group missing member | Check hosted directly and group |
| `manifest unknown` | Tag/digest does not exist | Verify image path, tag, digest |
| Large layer push fails | Body limit, timeout, buffering, or storage | Check proxy and blob store |
| Login works but push denied | User has read-only or wrong target | Check hosted endpoint and write privilege |
| `/v2/` works but pull fails | Wrong route, redirect, auth, or layer path | Trace manifest/token/blob requests |
| Routed to wrong repository | Wrong Host header/virtual host mapping | Check proxy rules and connectors |

Troubleshooting sequence: record image reference/command/timestamp → check DNS → TCP/port → TLS/SNI → `/v2/` and challenge → login with least-privilege user → repository route/member → manifest/digest/blob store → compare edge and Nexus logs. Do not disable TLS, open anonymous write, or grant admin to test.

## 11. Safe Endpoint Migration

Switching from a connector port to a hostname/reverse proxy can impact Dockerfiles, CI variables, Kubernetes manifests, Helm values, `imagePullSecrets`, allowlists, and documentation. Follow this sequence:

1. **Inventory:** find all old endpoints and credentials tied to those hostnames.
2. **Stand up new endpoint in parallel:** DNS, routes, certificates, connectors, and auth; do not stop the old endpoint yet.
3. **Test pull:** pull hosted images and proxy/group images; compare digests.
4. **Test push:** push a new lab image to hosted; verify manifest/digest.
5. **Migrate in waves:** update developers, CI, clusters, and secrets; confirm node runtimes have access.
6. **Monitor:** watch 401/403, 404, timeouts, latency, and push/pull success rates.
7. **Decommission old endpoint:** only after no legitimate traffic remains; retain a DNS/route rollback plan.

Do not rebuild images solely to change the registry hostname if the goal is to preserve identical content. You can pull, retag, and push the same content to the new endpoint, then verify digests/manifests with supported tools. DNS TTL affects resolver caching but does not guarantee all clients switch simultaneously.

## 12. Kubernetes and CI/CD

Kubernetes requires valid credentials via `imagePullSecrets` or a cluster-supported credential provider. Example:

~~~yaml
spec:
  containers:
    - name: inventory-api
      image: docker-internal.example.com/team/inventory-api@sha256:<approved-digest>
  imagePullSecrets:
    - name: nexus-registry-pull
~~~

This is an illustrative Pod spec; the Secret must be in the right namespace, properly formatted, and securely managed. Nodes/container runtimes must trust the certificate and reach the endpoint; `ImagePullBackOff` errors can happen before the container starts.

CI typically pulls base images via proxy/group and pushes built images to hosted. Example:

~~~bash
set -eu
printf '%s' "$REGISTRY_TOKEN" | docker login docker-internal.example.com -u "$REGISTRY_USER" --password-stdin
docker build -t docker-internal.example.com/team/inventory-api:"$IMAGE_VERSION" .
docker push docker-internal.example.com/team/inventory-api:"$IMAGE_VERSION"
docker buildx imagetools inspect docker-internal.example.com/team/inventory-api:"$IMAGE_VERSION"
~~~

Credentials must come from a secret manager, without shell tracing enabled and without logging tokens. Runners must have DNS/TLS/firewall verified from their own networks; a laptop having access does not prove a runner has access.

## 13. Practical Exercise: Choosing Endpoints for Three Registry Types

**Context:** There is a Docker hosted `docker-internal`, proxy `docker-proxy`, and group `docker-all`. Developers use VPN; CI runners are in a dedicated subnet; production Kubernetes pulls images in a private network. The edge firewall only opens HTTPS 443, while internal networks can open connector ports.

### Task A — Select Approaches
1. Propose an endpoint for developers pushing to hosted.
2. Propose endpoints for CI pulling base images via proxy and pushing application images.
3. Choose how Kubernetes nodes pull production images by digest.
4. Compare connector port, hostname/virtual host, and reverse proxy across DNS, firewall, certificate, and routing.

### Task B — Design the Mapping

| Public Endpoint | Target Listener/Proxy | Nexus Repository | Permissions | Clients |
| --- | --- | --- | --- | --- |
| ? | ? | `docker-internal` | ? | ? |
| ? | ? | `docker-proxy` | ? | ? |
| ? | ? | `docker-all` | ? | ? |

Diagram the path covering DNS, TLS, connector/proxy, auth challenge, and repository. Clearly mark which endpoint is for pushing and which is for pulling.

### Task C — Lab Testing
1. Check DNS and TCP from a laptop, CI runner, and Kubernetes node.
2. Call `/v2/`, record status and `WWW-Authenticate` (redact sensitive info).
3. Pull a lab image and push a new tag to hosted.
4. Cross-check manifest/digest; confirm CD uses the digest.
5. Test a wrong port or read-only user in the lab to distinguish connection errors from privilege errors.
6. Simulate timeout/body limits in the lab and identify edge/Nexus logs.
7. Test Pod image pull via `imagePullSecret` in a production-like environment.

### Acceptance Report

| Field | Data to Record |
| --- | --- |
| Nexus version/edition | Actual version |
| Repository | Name, format, type |
| Endpoint | Hostname, port, scheme |
| Routing | Connector, virtual host, or reverse proxy rule |
| DNS/TLS | Record, SAN/CA, expiry |
| Firewall | Source/destination/port |
| Authentication | Realm, token challenge, identity |
| Authorization | Pull/push permissions per hosted/group |
| Test | `/v2/`, login, pull, push, digest |
| Clients | Developer, CI runner, Kubernetes node |
| Operations | Logs/metrics, owner, rollback |

### Self-Assessment Questions
1. Why does Docker need a Registry API endpoint instead of a Maven repository URL?
2. Where do connector port and hostname/virtual host differ in mapping?
3. Which paths/headers must a reverse proxy preserve for the bearer token flow to work?
4. When is `/v2/` returning 401 a normal auth challenge?
5. Why must DNS/TLS be verified from Kubernetes nodes?
6. Why can login succeed while push still returns 403?
7. Why should production CD use digests instead of mutable tags?
8. Why should connector ports not be exposed or TLS disabled on public networks?
9. When changing endpoints, what configurations must be updated besides Docker CLI?
10. Why can proxy timeouts/body limits cause large layer pushes to fail?
11. If a hostname routes to the wrong repository, how do you inspect Host/SNI and connectors?
12. Which mappings and credentials must a rollback plan preserve?

## 14. Key Takeaways

- Docker/OCI clients require a **registry endpoint** properly routed per the Docker Registry API; Nexus repository names and public hostnames are two distinct concepts.
- **Connector ports** are direct but require managing multiple ports; **hostnames/virtual hosts** are easy to remember but require DNS/certificates/routes; **reverse proxies** centralize TLS and routing but must preserve protocol, auth challenges, paths, bodies, and timeouts.
- Choose an approach based on firewalls, DNS/PKI, Nexus version, repository count, CI runner locations, and Kubernetes nodes.
- TLS, DNS, connector mappings, Docker bearer token realm, and privileges must work in sync. Hosted typically accepts publishes; group/proxy serve pulls.
- Test from the exact network locations using `/v2/`, auth challenge, login, pull, push, and digests. A 401 on an unauthenticated endpoint can be a normal challenge.
- During migration, stand up parallel endpoints, verify digests, migrate consumers in waves, monitor logs/metrics, and shut down old endpoints only after confirming zero remaining traffic.
