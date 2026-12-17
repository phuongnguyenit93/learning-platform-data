# Correlating Certificate Rotations, Deployments, and Route Changes

A payment system experiences intermittent HTTPS errors after 10:00: roughly 2–3 out of 20 requests fail, some returning `502` and others throwing `SSLHandshakeException`. In the same window, the PKI team renewed an Ingress certificate, the app team deployed a new revision, and the network team updated VPN/BGP route advertisements to shift traffic to a backup data center. Each team sees "our change completed cleanly" on its dashboard, yet no team has proven **which exact certificate, Pod, and next-hop a single failing request traversed**.

One engineer notes `10:00:04` as the certificate update timestamp, spots the first error at `10:00:05`, and concludes "certificate renewal caused the outage." However, clients holding prior TLS connections **did not perform new handshakes**, or DNS shifted to another IP serving an older certificate; sometimes backend HTTP `503`s from unready Pods happen in the exact same minute. Conversely, if fresh TCP connections to Ingress B emit `certificate_unknown` and inspection shows B's certificate lacks the hostname SAN while Ingress A serves a valid cert, certificate rotation **could indeed be a real cause**—provided you bind the destination and presented certificate to **the exact failing handshake**.

This lesson belongs to the **Intermittent Failures** chapter of the `NETWORK_TROUBLESHOOTING` module. The module trains systematic diagnosis from identifying symptoms/blast radius through checking DNS, IP, routing, TCP, TLS, and HTTP using measurement and packet/log evidence instead of editing config by guesswork. Here we learn how to **correlate certificate rotations, application deployments, and route changes with intermittent connection failures**, isolating each cohort's causal chain rather than concluding from matching time-series curves.

> **Scope and safety:** All hostnames, request IDs, public IPs in documentation ranges `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, and private CIDRs here are hypothetical. Investigate only authorized systems. TLS, proxy, cloud, Kubernetes, and certificate logs can reveal internal identities, service topology, or customer metadata. **Never** share private keys, tokens, Authorization headers, session tickets, TLS key logs, full packet bodies, or secret YAML. Default to read-only commands and bounded checks; never roll back, restart, force route failover, delete Secrets/Pods, disable certificate checks, open firewalls, alter BGP, or shift traffic without owner, approval, rollback plan, and impact assessment.

---

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why **three simultaneous changes**—certificate rotation, rolling deployment, and route/DNS change—do not prove which one caused an intermittent failure.
2. Build a unified UTC event table separating event time from log ingestion time, measuring clock offsets and propagation lag.
3. Map an individual request to the **TLS endpoint/certificate fingerprint, server IP, backend Pod/version, proxy hop, routing path, and TCP connection** it actually used.
4. Separate **TCP connect**, **TLS handshake/certificate validation**, **mTLS**, **HTTP/proxy 502/503/504**, and application errors.
5. Distinguish leaf certificate, intermediate CA, root trust, SAN, SNI, EKU, NotBefore/NotAfter, OCSP/revocation, and hot-reload mechanics.
6. Explain why certificate rotation can break **only new TLS connections** while existing pooled/keepalive connections keep succeeding.
7. Inspect rollout state, Ready/available replicas, EndpointSlices, LB target health, termination/draining, and version differences.
8. Inspect route selection by **actual source/destination IP**, BGP route convergence, NAT/ECMP, primary/backup tunnels, and asymmetric return paths.
9. Distinguish DNS resolution, TTL/cache, and weighted answers from IP-level route changes; recognize hostnames backed by multiple A/AAAA/edge addresses.
10. Use read-only `openssl s_client`, `curl --resolve`, `dig`, `ss`, `ip route get`, `kubectl rollout history/status`, and bounded logs/captures.
11. Design control matrices comparing before/after, edge A/B, old/new Pods, v4/v6, new/reused connections, and old/new mTLS clients without bypassing security.
12. Identify false correlations, concurrent causes, causal ordering, cache/reuse effects, and sampling bias.
13. Write hypotheses with **predicted observations** and falsifying checks, marking boundaries lacking evidence.
14. Produce incident reports, remediation criteria, rollbacks, and multi-window/multi-region post-change checks without overclaiming.

## 2. Three Change Categories, Three Distinct Failure Mechanisms

| Category | Control-Plane/Config Event | Possible Data-Plane/App Impact | Key Signals |
|---|---|---|---|
| **Certificate rotation** | Secret/cert store/cert reference updated | New TLS handshakes hit old/wrong cert, missing intermediate CA, out-of-sync mTLS trust | Peer cert chain, SNI, fingerprint, handshake alert |
| **Deployment** | Deployment revision/ReplicaSet/Pod/image/config changed | Upstream shifts to buggy Pod, wrong port, premature readiness, bad connection drain | Pod UID/version/EndpointSlice, LB target, HTTP status |
| **Route/path change** | BGP advertisement, route table, DNS target, LB algorithm, VPN preference changed | TCP timeouts, asymmetric return, shifted edge/proxy/TLS endpoint, convergence loss | Selected route, actual source/dest, next-hop, packet/flow evidence |

These three categories **are not mutually exclusive**. A route change can steer clients to an LB holding the wrong certificate. A new Ingress rollout can update both certificates and backend selection. A bad certificate reload can make a proxy bounce its listener, emitting `502` that mimics an app deploy. Investigations must establish **request-level linkage** rather than slapping on generic labels like "TLS error" or "network error."

### 2.1. Every Change Has Two Timestamps

- **Configuration accepted:** API/platform recorded the desired state.
- **Effective on data plane:** listener/router/Pod/proxy actually applies the new setting to live traffic.

For example, `kubectl apply` succeeding at `10:00:00` does not prove every Ingress proxy reloaded the certificate at `10:00:00`. A BGP policy commit on a controller does not prove remote peers selected the new route. An incremented Deployment revision does not prove new Pods are Ready or serving traffic. Always inspect both **control plane** and **request outcome**.

## 3. Boundary Chain to Reconstruct for Every Request

```text
Client A / request ID / clock A
    |
    +-- Resolver: A / AAAA / DNS cache / service discovery
    |
    +-- TCP destination? Direct origin, explicit proxy or egress gateway
    |                  TLS SNI/hostname, client truststore, certificate state
    v
Public LB / CDN / Cloud edge / clock B
    |  certificate chosen by SNI, TLS negotiation and session reuse
    v
Ingress / reverse proxy / service mesh / clock C
    |  upstream selection, retries, ready target pool, mTLS client identity
    v
Kubernetes Service -> EndpointSlice -> Pod UID / revision / node
    |  app port, pod readiness, handler, downstream HTTP status
    v
Backend / DB / network CNI / clock D

Possible path overlay:
  ISP -> BGP/transit/VPN/NAT/ECMP -> chosen edge or region
  Return route may differ from forward route
```

When a request fails, record **how far it got**. If TCP SYN doesn't reach the LB, start at IP/routing/firewalls. If TCP connects and gets a TLS alert, inspect the exact TLS peer and certificate. If TLS validates yet HTTP `503` reports no healthy upstream, check backend/service pools. SDKs and proxies can wrap exceptions, so read nested causes, request IDs, connection 5-tuples, and the HTTP responder's identity.

## 4. Why Is "Sometimes Works, Sometimes Fails" Harder Than Continuous Failure?

Intermittent failures usually depend on a hidden variable:

- Clients use different DNS caches or weighted DNS answers pointing to edge A vs. B.
- TLS connection pools or session resumption: old sockets keep working while fresh handshakes fail.
- One of several Ingress replicas still serves an old certificate.
- A subset of Pods on the new revision fails while the LB splits traffic proportionally.
- Traffic from one AZ/ISP takes the new route while another stays on the old path.
- IPv4 and IPv6 route to different edges/certificates.
- Gateway proxies retain stale upstream keepalive connections after deploy/drain.
- mTLS client certificates expire on only one job/sidecar cohort.
- Brief BGP convergence/flapping lasts seconds, affecting only overlapping calls.
- Retries mask errors: logical request gets HTTP 200 after one attempt hit TCP reset.
- Metric sampling or log ingestion lag distorts observed failure rates.

**First question: not "who changed something?"—rather, "which cohort of requests fails, and what shared condition differs from the PASS cohort?"**

### 4.1. Defining Meaningful Cohorts

| Cohort | What Difference Can It Explain? |
|---|---|
| New TLS connection vs. reused connection | Rotation/reload/trust affects fresh handshakes |
| Edge A vs. Edge B / specific LB IP | Drifted certificates/routes/LB targets |
| Old vs. new revision | Code/config/deployment regression |
| Client version/truststore/cert serial | CA/certificate compatibility |
| IPv4 vs. IPv6 | Dual-stack DNS/route/policy differences |
| Primary vs. backup VPN/region | BGP/route failover |
| Namespace/AZ/node | CNI/SG/EndpointSlice/route scope |
| HTTP/2 vs. HTTP/3 | TCP/TLS vs. QUIC/UDP paths |
| Cold connection vs. pooled | DNS, TCP, TLS, LB distribution |
| Failed attempt vs. successful retry | SDK retries masking lower-layer failures |

Cohorts must rest on **observed facts**—never invent an `edge=bad` label before proving which endpoint handled the call.

## 5. Temporal Correlation Does Not Prove Causality

A hypothetical sequence:

```text
10:00:00.000  Certificate Secret updated
10:00:00.500  Deployment new revision rollout starts
10:00:01.000  Network controller accepts new BGP route policy
10:00:01.300  Proxy A reloads new certificate
10:00:02.200  Proxy B has not reloaded
10:00:03.000  BGP route selected via backup region
10:00:03.100  First failing TLS handshake to proxy B
10:00:04.000  Some requests receive HTTP 503 from new Pods
10:00:07.000  Route stabilizes but mixed cert/Pod states remain
```

Here **two independent faults may coexist**: stale cert on proxy B and backend 503s from new Pods. The route change may simply have shifted more traffic toward B, surfacing the latent cert issue—or the route change itself selected B. Never force "one single root cause" when evidence reveals multiple mechanisms.

### 5.1. Four Milestones to Log for Every Change

1. Who/what initiated the change, change ID, and scope.
2. When desired state was accepted (control plane).
3. When **each specific instance** applied the effective state.
4. When live traffic/cohorts shifted—and when any rollback/completion truly took effect.

Account for startup/drain/reload delays, DNS TTLs, routing convergence, and LB health intervals. Never equate an API `updated_at` field with the instant wire packets switch.

## 6. Standard Evidence Table and Clock Alignment

Build a structured table:

| UTC Event Time | Clock Source | Component | ID / Version | Event | Certainty |
|---|---|---|---|---|---|
| 03:00:00.000 | API audit | TLS Secret | secret generation 8 | Updated | API accepted |
| 03:00:01.200 | Proxy A | cert fingerprint F2 | proxy-a | Reloaded | Instance observed |
| 03:00:02.000 | Proxy B | cert fingerprint F1 | proxy-b | Still old | Instance observed |
| 03:00:03.100 | Client A | trace req-17 | edge B | TLS alert | Request observed |
| 03:00:04.000 | Kubernetes | Pod new-7 | revision 12 | Ready | Readiness flag |
| 03:00:04.120 | Backend log | req-18 | Pod new-7 | HTTP 503 | Request observed |
| 03:00:05.000 | Network | route X | nexthop changed | Route selected | Plane evidence |

**Timezones:** client logs at `10:00:03+07:00` equal `03:00:03Z`; convert everything to UTC. **Log ingestion:** collector arrival 20 seconds later is not event time. **NTP/PTP offsets:** document clock sources, precision, offsets, and drift; a 2 ms difference across two hosts cannot establish order if uncertainty is ±10 ms.

### 6.1. Accurate Yet Low-Resolution Timestamps

A Cloud Audit log showing minute `10:00` alongside an app error at `10:00:07` does not prove the change preceded the error. A proxy logging whole seconds vs. a client logging milliseconds can invert apparent sequence. Without sufficient precision, write **"within the same observation window"** rather than "change occurred 7 ms before failure."

## 7. What Does Certificate Rotation Actually Involve?

Certificate rotation is never just replacing one PEM file. Typical moving parts:

| Component | Before/After State | What to Verify |
|---|---|---|
| **Leaf certificate** | Serial/fingerprint, validity, SAN, issuer | Exact hostname match and active validity window |
| **Intermediate CA** | Issuer chain, AIA, bundle | Does the server send full required intermediates? |
| **Root CA / trust anchor** | Client truststore version | Does the client trust the new CA per policy? |
| **Private key** | Matches leaf public key | Did the listener load the key? Never export/store keys |
| **SNI mapping** | Hostname → certificate | Which edge/revision serves which certificate? |
| **TLS terminator** | LB/Ingress/Envoy/Apache/etc. | Did reload succeed on **every instance**? |
| **mTLS client cert** | Client identity/trust chain | Does server verify client cert, EKU, and CA? |
| **Revocation/OCSP** | Status, stapling, client check policy | Any client/network/time-dependent failures? |
| **Session tickets/cache** | TLS resumption state | How do fresh vs. resumed connections behave? |
| **Certificates across hops** | External LB, mesh upstream, backend | Which exact hop actually rotated certs? |

Never conclude "certificate rotated successfully" simply because a Secret object updated. Listener reload, truststores, and **client/server pair compatibility** must be verified at the TLS boundary.

## 8. Leaf, SAN, Issuer, Chain, Validity, and Key Usage

Typical failure modes:

- **Hostname/SAN mismatch:** client calls `api.shop.example`, yet the cert lists only `api-alt.shop.example`. Modern clients ignore Common Name without a matching SAN; follow library hostname verification rules.
- **NotBefore/NotAfter:** newly issued certificate is not yet valid against the client's clock, or the old certificate expired.
- **Missing/wrong intermediate:** server sends leaf without the needed intermediate; some clients pass using cached intermediates while others fail.
- **Stale truststore:** new CA chain isn't trusted by the client; Java truststores often differ from the OS CA bundle used by `curl`.
- **EKU/KeyUsage:** cert lacks `serverAuth` or `clientAuth` for mTLS.
- **Key–cert mismatch:** proxy fails to load the key/cert pair and either keeps serving the old cert or fails listener startup depending on implementation.
- **Issuer/cross-sign differences:** old and new clients build trust paths differently during CA transitions.
- **Revocation/OCSP stapling:** policies enforcing revocation vary across clients and network reachability to OCSP responders—never generalize from one TLS alert.

**Never use `--insecure`/`-k` or a trust-all `SSLContext` as "TLS fixed."** Disabling validation hides the exact bug and weakens security.

### 8.1. Fingerprints Are Public Identifiers, Not Private Keys

Use SHA-256 fingerprints of **public leaf certificates** to distinguish presented versions. Do not rely on MD5/SHA-1 fingerprints for security trust. A SHA-256 fingerprint helps **compare instances**, yet does not replace checking SAN, validity, chain, or revocation per policy.

## 9. Hot Reload Behavior and the Impact of Connection Reuse

Some Ingresses/LBs/proxies hot-reload certificates without dropping existing TCP connections; others cycle listeners or worker processes. Separate these outcomes:

```text
10:00:00  proxy-a presents leaf fingerprint OLD
10:00:01  Secret updated to NEW
10:00:02  proxy-a hot-reloads NEW successfully
10:00:03  Existing TLS connection established at 09:59 continues
10:00:03  New TCP+TLS handshake to proxy-a presents NEW
10:00:04  proxy-b still presents OLD due to failed/stale reload
```

**Existing TLS connections** do not re-run full server certificate validation per HTTP request, especially with HTTP/2 multiplexing. Session resumption may also omit full certificate chains depending on TLS version/mode. Therefore, test certificates with **fresh full handshakes where possible, matching SNI and endpoint**—never conclude from a single call on a pooled socket.

### 9.1. Completed Rotation Does Not Prove Every Instance Synced

Kubernetes projected Secret volumes update with eventual propagation delay, and apps may not watch files for reload. Environment-variable-mounted Secrets generally **never update inside running processes** when the Secret changes. TLS terminators vary in reload mechanisms; check runtime configs and instance logs instead of guessing.

## 10. Checking Certificate Fingerprints at the Exact TLS Endpoint

An authorized check setting SNI and verifying hostname:

```bash
# Open a fresh TCP/TLS handshake with the exact hostname.
# IP 192.0.2.20 is an example endpoint; never scan arbitrarily.
openssl s_client \
  -connect 192.0.2.20:443 \
  -servername api.shop.example \
  -verify_hostname api.shop.example \
  -verify_return_error \
  -showcerts </dev/null
```

**How to read output:**

1. `-connect` picks the **remote socket address**; passing a hostname lets DNS/routing pick another IP.
2. `-servername` sets **SNI**, ensuring the LB selects the right vhost certificate.
3. `-verify_hostname` enforces hostname validation (on OpenSSL versions supporting it).
4. `-verify_return_error` exits non-zero on verification failures per local OpenSSL trust config.
5. `-showcerts` prints peer-sent certificates; multiple PEM blocks alone do not prove the chain is valid.
6. `Verify return code: 0` reflects **OpenSSL's local trust store and options on the test host**, not necessarily Java/JVM/other clients.
7. Output can expose internal hostnames/chains; filter needed fields and restrict sharing.
8. One fresh handshake tests only one endpoint; multi-VIP/edge/Pod deployments need a probe matrix.

**Never** assume a clean handshake proves HTTP backends are healthy. TLS terminating at the LB can still return `502/503` from upstream deploy bugs.

### 10.1. Inspecting Public Certificates Locally

If authorized to read a *public certificate* file (never private keys):

```bash
openssl x509 -in server-public-cert.pem -noout \
  -subject -issuer -serial -dates -fingerprint -sha256

# SAN extension (modern OpenSSL syntax)
openssl x509 -in server-public-cert.pem -noout -ext subjectAltName
```

Check `notBefore` and `notAfter` alongside timezones and client clocks; verify SANs rather than just CN. When inspecting a server chain, separate leaf from intermediate—never compare a CA fingerprint against a leaf fingerprint as if they were the same cert.

## 11. Keeping SNI/Host Intact When Pinning a Specific IP

Compare edge A and B **using identical hostname and TLS trust policy**. With `curl`:

```bash
# Use authorized endpoints; pin IP while preserving URL hostname:
curl --resolve 'api.shop.example:443:192.0.2.20' \
  --verbose --connect-timeout 5 --max-time 15 \
  'https://api.shop.example/health'

curl --resolve 'api.shop.example:443:192.0.2.21' \
  --verbose --connect-timeout 5 --max-time 15 \
  'https://api.shop.example/health'
```

On direct connections, `--resolve` binds host:port→IP for curl while URL hostname preserves Host, SNI, and cert validation. **If curl traverses an HTTP forward proxy**, the proxy may control resolution/CONNECT legs; inspect proxy paths and actual remote sockets rather than assuming `--resolve` pinned the origin behind the proxy. Never bypass required proxies or use `curl -k` for a false PASS.

### 11.1. Valid Comparisons

| Probe | Result | Maximum Valid Inference |
|---|---|---|
| Edge A fresh TLS, cert fingerprint NEW, HTTPS 200 | TLS+HTTP to A works for this test client |
| Edge B fresh TLS, cert fingerprint OLD, TLS hostname fail | B serves a different cert; inspect SAN/validity/trust |
| Existing HTTP/2 socket to A keeps returning HTTP 200 | Proves nothing about fresh TLS handshakes on A |
| Curl via proxy gets `CONNECT 200` | Proxy opened tunnel; origin TLS/HTTP still needs checking |
| Edge B TCP timeout | Never reached cert check; prioritize route/firewall/listener |
| Edge B TLS verified, HTTP 503 | TLS healthy; suspect upstream readiness/routing/app |

Servers may hold wildcard certs valid for multiple hostnames; differing fingerprints **are not automatically broken** if both are valid and approved for the FQDN/trust store. Conversely, identical fingerprints do not prove identical proxy configs/versions.

## 12. mTLS Rotation: Failures Can Lie in Client Certificates

In mutual TLS, the gateway/server verifies the **client certificate** in addition to the client verifying the **server certificate**. During client cert rotation:

- Some Pods/VMs continue presenting expired old client certs.
- Server trust bundles swap CAs without retaining the old CA during the overlap window.
- SAN/subject identity or SPIFFE ID violates authorization policy.
- EKU lacks `clientAuth` or certificate constraints mismatch.
- One sidecar reloaded the new cert while another didn't.
- Session reuse hides mTLS failures until new handshakes happen.
- A proxy terminates TLS/mTLS and forwards identity; failures sit at proxy trust, not backend TCP.

### 12.1. Don't Confuse HTTP 401/403 with mTLS Handshake Failures

mTLS handshake rejections normally occur **before any HTTP request** reaches the app handler, leaving zero backend access log lines. HTTP `401/403` post-handshake reflects app authorization/policy despite valid mTLS. Proxies can translate client-cert errors into HTTP error pages, so inspect **who generated the response** alongside TLS event logs.

**Never export client private keys for manual testing.** Use only PKI-owner-authorized hosts/agents and approved test tools protecting secrets. Never paste private keys into terminals or tickets.

## 13. Time-Varying TLS Errors

| Symptom/Log | Priority Layer/Boundary | Falsifier |
|---|---|---|
| `certificate has expired` | `NotAfter` and client clock | Peer cert still valid and clock synced |
| `certificate is not yet valid` | `NotBefore`, clock skew | Peer cert active and client clock synced |
| Hostname mismatch | SAN/SNI/vhost selection | Fresh handshake with right SNI matches cert |
| `unable to get local issuer certificate` | Intermediate/truststore | Real client verifies full chain/trust |
| `unknown_ca` / `certificate_unknown` alert | Trust/mTLS/cert config | Peer cert and trust config valid in logs |
| `bad_certificate` | mTLS client cert/validation | Client identity and CA chain valid |
| `handshake_failure` | Multiple causes: protocol/cipher/SNI/clientAuth | Never blame rotation alone without details |
| TCP reset mid-handshake | Proxy reload, firewall, listener, peer crash | Capture shows peer sent cert alert |
| TLS verified, HTTP 502/503 | Upstream/service health | App/backend success/path data |
| Only new connections fail | Rotation/trust/load selection | Fresh handshakes across all replicas PASS |

Alert text and exception wrapping vary by TLS version/library; Java `SSLHandshakeException` can wrap timeouts or refusals. Inspect nested causes, peer identity, actual remote IP, and packet/TLS logs in the same window.

## 14. Rolling Deployments Have Mixed Live States

In Kubernetes, a Deployment defines desired replica counts and templates; ReplicaSets and Pods reflect runtime state. Rolling updates bring up new Pods gradually while old and new Pods serve side by side.

```text
Desired revision R12 accepted
    |
    +--> new Pod n1 created -> started -> readiness false -> true
    +--> new Pod n2 created -> startup error, readiness false
    +--> old Pod o1 still serving, keepalive connections exist
    +--> old Pod o2 terminating, drain timeout varies
    |
    +--> EndpointSlice/Service endpoint pool updates asynchronously
    +--> LB/Ingress routes new requests to eligible targets
```

Never equate `Deployment Progressing=True` or `kubectl apply succeeded` with "100% of requests now hit the new revision." Mixed replica readiness, termination timing, and connection reuse create proportional or time-varying errors.

### 14.1. Rollout Milestones to Collect

- Deployment change ID, commit/image digest, manifest/revision.
- `metadata.generation` vs. `status.observedGeneration`, updated/ready/available replicas.
- Pod UID, image ID, node/AZ, creation/start times, readiness transitions.
- EndpointSlice `ready`/`serving`/`terminating` conditions per Kubernetes version.
- LB target registration/deregistration, health checks, and when **new requests** stopped.
- App startup, listener bind, TLS/mTLS cert reload, and upstream dependency logs.
- Connection draining, HTTP/2/gRPC streams, and retry behavior.
- 5xx/timeout/TLS failures tied to request ID/Pod/edge.

A Ready Pod does not guarantee business paths like `POST /checkout` work; readiness probes often query only `/health` or a management port.

## 15. Read-Only Kubernetes: Revisions and Endpoint Pools

Run against an authorized cluster/namespace:

```bash
kubectl config current-context
kubectl get deployment checkout -n shop -o wide
kubectl rollout history deployment/checkout -n shop
kubectl rollout status deployment/checkout -n shop --timeout=5s

kubectl get pods -n shop -o wide --show-labels
kubectl get endpointslice -n shop \
  -l kubernetes.io/service-name=checkout -o yaml
kubectl get events -n shop --sort-by=.lastTimestamp
kubectl get service checkout -n shop -o yaml
kubectl get ingress -n shop
```

Read-only outputs can expose internal IPs/labels/annotations; extract only needed fields. `rollout status` waits up to timeout and does not reconstruct historical traffic. Events expire quickly, so missing events don't prove Pods never failed. In multi-cluster setups, verify `current-context` first.

### 15.1. Which Revision Served the Request?

Strongest evidence is an app log containing request ID plus Pod UID/revision/image build ID, or an LB log showing upstream `IP:port`/target ID and timestamp. Otherwise, correlate proxy targets, historical EndpointSlices, and Pod UIDs/audits rather than guessing from recreated Pod names. Never paste Secrets or credential-bearing Pod manifests into reports.

## 16. Readiness, Liveness, Startup, and LB Health Differ

| Probe/State | Function | Misconception |
|---|---|---|
| Startup | Lets slow apps boot before liveness fires | PASS means all downstream APIs are healthy |
| Readiness | Controls whether Pod joins Service endpoints | One health route represents every handler |
| Liveness | Decides when to restart a container | Failures are purely network, unrelated to app |
| LB target health | Selects upstream targets | Health path/port always matches live traffic |
| Pod Ready | Kubernetes Pod status condition | Guarantees TLS/DB/HTTP business paths work |
| SLO / error rate | Outcome of real traffic | Single metric without sampling/retry caveats |

A Pod turning Ready at 10:00:10 and the LB routing traffic at 10:00:12 are distinct timestamps. Sidecar readiness and app readiness can diverge, and `localhost` health probes can pass while external Service paths fail.

### 16.1. Drain/Termination Causes Intermittent Failures

When an old Pod gets a deletion timestamp, controllers update endpoint/target pools, the app runs `preStop`/graceful shutdown, and proxies drain open sockets. Exact ordering depends on CNI, controller, Ingress, mesh, and app. Stale upstream keepalives cause `502 upstream reset`; long-lived HTTP/2/gRPC streams see `GOAWAY`/RST. Never assume TCP terminates instantaneously at `Terminating`.

Verify using matched request IDs, target Pod UIDs, endpoint `terminating` timestamps, TCP FIN/RST, and proxy retry/drain logs—never `kubectl delete pod` in production just to reproduce.

## 17. Ingress Rollouts Can Change Both Certs and Backends

An Ingress has separate **downstream TLS** (client→proxy) and **upstream connections** (proxy→backend). During a rollout, one replica may fail to load the new leaf cert, misroute a Service, fail to update upstream mTLS trust CAs, or keep stale pooled backend sockets.

- Client handshake fails **pre-HTTP**: inspect downstream SNI/cert/CA/handshake.
- Client TLS passes, proxy logs `upstream reset before response`: inspect upstream Pod/drain/network/mTLS.
- Proxy emits HTTP `503 no healthy upstream`: inspect EndpointSlice/readiness/LB health.
- Backend app logs HTTP `503`: inspect app/dependencies.
- Client TCP SYN times out: pre-TLS; inspect routing/listeners/firewalls.

A 502 can be generated by the reverse proxy rather than the backend. Record proxy instance ID, config version, request ID, and upstream target.

## 18. Canary/Weighted Routing and Proportional Errors

Suppose R12 gets 10% and R11 gets 90%, and post-deploy ~10% of logical requests fail. The percentage is only **a clue**. Sticky sessions, consistent hashing, retries to R11, HTTP/2 reuse, and zone affinity skew observed rates. Compute conditional probabilities `P(error | revision=R12)` and `P(error | revision=R11)` within identical source/path/cert cohorts instead of trusting traffic-weight math alone.

**Falsifier:** R12 requests on the same path/cert pass, while all failures land on edge B's old cert (which also serves R11). That weakens the release-regression hypothesis. If all R12 Pods sit in zone west and all R11 sit in zone east, revision and route are **confounded**, requiring a different control.

## 19. DNS Changes Are Not the Same as Route Changes

| Event | Mechanism | What to Observe |
|---|---|---|
| DNS A/AAAA change | Hostname points to a different VIP/IP | Per-client resolver, TTL/cache, actual socket IP |
| Weighted DNS answers | Some clients get A, others B | DNS view/geo/resolver differences |
| Connection reuse | Keeps dialing old IP after DNS swap | Pool lifetime, remote IP |
| BGP route update | Same VIP via different next-hop/edge | FIB/route choice, transit logs |
| Policy routing / VRF | Source/netns uses a different table | IP rules, source-bound route lookup |
| NAT/egress failover | Outer source IP/port shifts | NAT mappings and stateful firewalls |
| LB backend update | VIP unchanged, upstream Pod shifts | Proxy target logs, EndpointSlices |

DNS TTL never forces open HTTP sockets to re-open on the dot; pooled sockets stick to the old IP. Conversely, BGP can steer an unchanged anycast VIP to a different edge without touching DNS. **Always record actual remote IP and selected path** rather than inferring from a post-incident `dig`.

## 20. Forward and Return Paths of a Request

```text
Client 10.10.4.20:51872 ------> 203.0.113.25:443
        forward route: subnet -> gateway -> VPN/ISP -> LB
        return route:  LB -> NAT/firewall -> ISP/VPN -> client
```

A route edit can send forward packets over VPN-B while replies return via firewall-A, dropping at stateful inspection lacking session state. Check: exact source IP/namespace/VRF, remote IPv4/IPv6, longest-prefix/policy rule, whether FIB installed the new next-hop, BGP withdrawal/convergence loss, NAT mapping shifts, and whether SYN-ACK reached the client.

Control-plane route updates do not guarantee instant forwarding convergence. Inspect effective route lookups and hop flow/packet logs—and remember a route shift can also redirect traffic to an edge holding a **broken cert**, creating an indirect link.

## 21. Read-Only Linux Checks: Routes, Sockets, DNS, Interfaces

```bash
# Local interfaces, rules, and routes.
ip -br addr
ip -4 rule show
ip -4 route show
ip -6 route show

# Route lookup for destination, with source if local to this host.
ip -4 route get 203.0.113.25 from 10.10.4.20
ip -6 route get 2001:db8:abcd::25

# Live TCP sockets/listeners; process names may require privileges.
ss -tnpi
ss -ltnp

# Shell DNS; does not reflect application caches/resolvers.
dig +short A api.shop.example
dig +short AAAA api.shop.example

# NIC counters; compare deltas across two snapshots without editing config.
ip -s link show
```

If the source IP belongs to another namespace, `ip route get ... from ...` errors or misrepresents the app—run inside the exact Pod/netns. `ss` snapshots miss short-lived connections; pair with request-correlated logs and bounded captures. Never install `dig` into production containers without approval.

### 21.1. Traceroute Is Supporting Evidence Only

`traceroute`/`tracepath`/`mtr` use ICMP/UDP/TCP probes that can take different ECMP paths than HTTPS, hit router ICMP rate limits, or get masked by VPNs/cloud overlays. Run only against authorized targets; `* * *` does not prove data-plane drops, and post-incident traceroutes cannot reconstruct past routing.

## 22. BGP, VPN, and Route Convergence

In hybrid/cloud setups, BGP peer flips, advertised/accepted prefixes, route preference, and VPN tunnel health shift flows across next-hops.

```text
10:00:00  Operator commits desired route policy
10:00:01  BGP update sent to peer
10:00:03  Peer selects best path B
10:00:04  FIB forwarding actually uses B (observed)
10:00:04  Existing connections may be disrupted by stateful path switch
10:00:06  TCP retransmits stop; HTTPS resumes
```

Timings are illustrative, **not convergence guarantees**. BGP `Established` does not prove the service prefix was accepted/selected; more-specific static routes can win, and return routes can differ.

Collect peer/tunnel IDs, prefix/old-new next-hops, route-maps/policies, accepted/selected routes, FIB state, interface counters, NAT/stateful firewall logs, and pre/post packet evidence from network owners. Never bounce BGP or VPNs in production just to recreate an active outage.

### 22.1. A New Path Can Lead to a Different Certificate

```text
VIP api.shop.example = 203.0.113.25 (DNS unchanged)

Before route change:   region east, edge A, cert fingerprint F2 valid
After BGP selection:   region west, edge B, cert fingerprint F1 expired
New TCP+TLS to same VIP after failover: TLS cert validation fails
```

An accurate conclusion connects two links: **the route change selected edge B**, and **edge B held an invalid certificate/trust state**. Neither DNS changes nor app rollbacks alone would reliably cure it.

## 23. ECMP, Anycast, CDN, and Affinity

Route shifts may affect only one ISP/ASN, source subnet, AZ, IPv6 path, anycast PoP, or ECMP member. CDN/Ingress edges can hold differing cert revisions and backend pools while LB session affinity pins clients to old targets. A single passing `curl api.shop.example` proves nothing globally.

Record **actual remote IP, source IP, selected edge/PoP telemetry if available, TLS leaf fingerprint, request ID, source zone, protocol, and connection creation time**. Unverified region headers are only hints; rely on authorized controller/edge logs or packets.

### 23.1. Same IP Does Not Guarantee Same Physical Machine

Anycast sends the same VIP to different edges based on network path, so even pinned-IP tests require recording route/ISP/region context. Use provider diagnostic headers/endpoints/logs with permission to identify edges—never tweak BGP or override production routes to force traffic onto an edge.

## 24. IPv4/IPv6 and Proxies Shift Failure Cohorts

A hostname publishes A + AAAA; a Java client prefers IPv6 and hits a v6 edge missing the new cert, while `curl -4` passes over IPv4. Or a client uses an IPv4 forward proxy that dials the origin over IPv6: `curl -4` proves only client→proxy IPv4.

Controls:
- Identify actual socket destinations and IP families for **the exact app process**.
- Compare A/AAAA from the same resolver, TTL/cache, and Happy Eyeballs/fallback behavior.
- Inspect IPv4 vs. IPv6 routes, ACLs, and NetworkPolicies separately.
- Compare SNI/cert/vhost and HTTP outcomes per endpoint.
- With proxies, split client→proxy and proxy→origin into separate logged legs.

Never disable IPv6 fleet-wide or delete AAAA records simply because one CLI check failed.

## 25. Retries, Pooled TLS, and Stale Routes

```text
09:59   Client pool established TLS conn to edge A (cert OLD valid)
10:00   Cert NEW hot-loaded on A, B still OLD/expired
10:01   Existing HTTP/2 stream on A -> HTTP 200, no new TLS handshake
10:01   Fresh TCP+TLS to edge B -> certificate error
10:02   SDK retry to edge A -> HTTP 200; logical request appears successful
10:03   Backend deployment adds independent 503 cohort on new Pods
```

One logical HTTP request spans multiple **attempts**, where retries can change DNS IP, connection, and backend. Monitoring only final status hides real failures. TLS session resumption can also skip full chain checks done in fresh handshakes; log handshake mode and connection age when correlating certs.

Log safely: logical request ID, attempt ID, connection ID, remote IP, TLS version/resumed flag (if exposed), public leaf fingerprint, backend target, and outcome. **Never** log session tickets, key logs, private keys, or raw Authorization headers.

## 26. Why Certificate Configurations Drift Across Instances

Common causes:

- Certificate Secret updated, yet Ingress-controller worker B failed to reload.
- Volume-mounted Secret propagates slowly, and the app read PEMs once at startup.
- Certs injected via environment variables never update in running processes.
- External LB cert updated while sidecar mTLS trust bundles stayed stale.
- A secondary region uses a separate certificate object that wasn't rotated.
- Intermediate bundles differ across two proxy instances.
- An SNI ingress rule falls back to a default certificate due to missing route/host mapping.
- mTLS client cert refresh works on only a subset of Pods.

**Never delete/recreate Secrets or restart all controllers while gathering evidence.** Inspect metadata `resourceVersion`/observed configs, proxy reload logs, and the certificate **actually presented** by each endpoint. If old and new certs are both valid for the hostname, differing fingerprints alone aren't an error—prove incompatibility first.

## 27. Control Matrix

| Variable to Isolate | PASS Cohort | FAIL Cohort | Falsifying Test |
|---|---|---|---|
| Cert endpoint | Edge A/F2 | Edge B/F1 | Are both chains valid, or is F1 broken? |
| TLS connection | Reused old | Fresh handshake | Do errors hit fresh handshakes only? |
| Deploy revision | Pod R11 | Pod R12 | With identical cert/route, does R12 still fail? |
| Route | Primary tunnel | Backup tunnel | SYN/return loss vs. different TLS edge? |
| DNS | VIP A | VIP B | Which IP did real client requests dial? |
| IPv4/IPv6 | IPv4 edge | IPv6 edge | Did the client traverse a proxy? |
| mTLS client identity | Client cert old CA | Client cert new CA | Which server CA bundle/peer policy is active? |
| Proxy | Ingress A | Ingress B | HTTP 502 from upstream vs. client TLS? |
| Request attempt | Attempt 1 fail | Retry 2 PASS | Did retry change connection or target? |
| AZ/node | Zone east | Zone west | CNI/SG/route vs. revision placement? |

Hold other variables steady wherever possible. If all R12 sits in west and all R11 in east, never blame R12 code blindly: **deployment and route/AZ are confounded**.

## 28. Classifying Failures by Layer Using Exceptions and Packets

| Observation | Priority Boundary | Do Not Jump to Conclusion |
|---|---|---|
| `UnknownHostException`/`NXDOMAIN` | DNS view/resolver/cache | Certificate expired |
| TCP SYN retries, no SYN-ACK | Route/firewall/VPN/LB listener | TLS validation wrong |
| TCP RST before ClientHello | Listener/reload/firewall/proxy | Definitely cert SAN mismatch |
| TLS alert/mTLS failure | Peer cert/SNI/chain/clientAuth | App already processed request |
| TLS verified + HTTP 401/403 | App/authorization/WAF/proxy | Should disable cert checks |
| TLS verified + HTTP 502 | Reverse proxy/upstream socket | Origin definitely emitted 502 |
| TLS verified + HTTP 503 | Unhealthy targets/app overload | BGP definitely dropped |
| TCP connect OK, large body stalls | MTU/MSS/proxy buffering/flow control | Only cert rekey failed |
| Existing conn PASS, new conn FAIL | TLS rotation/edge choice/listener | All old requests are safe |
| Fails only on revision R12 | Release/config/placement | Cert/route unrelated |

Frameworks wrap exceptions (e.g., Java `SSLHandshakeException` wrapping nested causes); confirm how far the TLS handshake progressed before labeling.

## 29. Tools Are Not Equivalent Even with the Same URL

```text
A. curl URL via HTTPS_PROXY       -> TCP to corporate proxy
B. Java HTTP client DIRECT       -> TCP to origin
C. curl --resolve specific IP     -> direct endpoint if no forward proxy
D. openssl s_client -connect IP   -> one new TLS connection, no HTTP
E. curl -4/-6                     -> family of curl socket (may be proxy)
F. existing HTTP/2 pool request  -> no new TLS handshake
G. Kubernetes readiness probe    -> may use different path/port
H. traceroute or ICMP ping       -> not necessarily HTTPS path
```

In your matrix, log tool, runtime, namespace, proxy choice, DNS, remote socket, truststore, and TCP/TLS/HTTP outcome. Whenever any factor differs, Test A passing cannot refute Test B failing.

## 30. Flow Logs and Packet Captures Provide Slices Only

Cloud flow logs aggregate over windows and record hook verdicts; `ACCEPT` does not prove the app handler received the request. Captures across hosts suffer clock offsets/offloads and may catch different packet events. Across an L7 proxy, TCP terminates and re-originates with fresh sequence numbers.

To join cleanly:
1. Request/trace ID and app attempt timestamp.
2. Source actual 5-tuple and route/selected target.
3. NAT mappings and proxy downstream/upstream connection IDs.
4. TCP SYN/SYN-ACK/RST/FIN/retransmissions per leg.
5. TLS peer fingerprint/SNI on the exact handshake.
6. HTTP request ID/status/origin proxy or backend Pod/revision.
7. Event time vs. ingest time, capture drops, and sampling.

Never claim "the firewall let request 503 through" purely from a 60-second aggregated `ACCEPT` flow log.

## 31. Safe Packet Capture: Separating TCP Failures from TLS Failures

Inside an authorized namespace/host:

```bash
# Example TCP 443 capture for one test IP (capped at 100 packets).
sudo tcpdump -ni eth0 -tttt -s 128 -c 100 \
  'host 203.0.113.25 and tcp port 443'

# IPv6 path when destination is actual IPv6:
sudo tcpdump -ni eth0 -tttt -s 128 -c 100 \
  'ip6 and host 2001:db8:abcd::25 and tcp port 443'
```

Filter on the **exact actual remote IP** or post-NAT/proxy peer, not blindly on a DNS answer. `-c` caps packets yet can hang if traffic is sparse; pair with a timeout per runbook. `-s 128` still captures sensitive metadata—enforce privacy/RBAC/retention. Never capture/decrypt TLS plaintext or private keys. Missing packets can stem from wrong interface/netns, NAT, QUIC/UDP, IPv6, capture loss, or traffic falling outside the window.

### 31.1. TCP Handshake Precedes Certificate Presentation

If TCP SYN gets no SYN-ACK, TLS never started to present any certificate. Do not use an expired cert on another instance as the sole explanation. If TCP connects and emits a TLS alert, inspect certs/auth by SNI, ALPN, TLS version, and peer endpoint.

## 32. One Timeline Can Contain Two Parallel Causes

```text
UTC       Change/event                     Request effect
03:00:00  Secret NEW accepted              Not yet a peer handshake fact
03:00:01  R12 rollout starts               New pods joining
03:00:02  Route selected backup region     Some clients reach edge B
03:00:03  Edge B still has expired OLD cert New TLS handshake errors on edge B
03:00:04  R12 Ready and in endpoint pool   Backend HTTP 503 for R12 cohort
03:00:05  Existing HTTP/2 on edge A PASS   Reuse hides handshake problem
03:00:06  SDK retries R12->R11 PASS        Logical success masks attempt failure
```

Two evidenced causes exist side by side: **edge B cert state** explains TLS handshake failures; **R12 backend behavior** explains post-TLS HTTP 503s. The route change acted as a trigger steering traffic onto B. Never collapse everything into "03:00 DNS/cert/BGP outage."

## 33. Rules for Causal Attribution Across Changes and Symptoms

A hypothesis is strong only with:

1. **Temporal precedence:** effective change preceded failure after clock-skew correction.
2. **Mechanism:** the change explains the exact packet/TLS/HTTP error type.
3. **Flow mapping:** failing requests actually traversed the changed instance/route/revision.
4. **Controls:** unexposed cohorts had zero/minimal errors under comparable conditions.
5. **Falsifier:** explicit evidence that would refute the hypothesis.
6. **Post-fix validation:** correcting the state resolves errors in that exact cohort without weakening security.

"BGP changed 2s before TLS errors" has precedence yet lacks mechanism if BGP still pointed to the same LB with a valid cert—you need actual edge/cert evidence.

## 34. 18-Step Investigation Workflow

1. Lock request ID, endpoint/hostname, time window, source Pod/IP, cohort, and exact error.
2. Convert to UTC; note NTP offsets, log ingestion lag, resolution, and sampling limits.
3. Inventory changes: certificates, deployments, routes/BGP/DNS, LBs/proxies, firewalls, feature flags.
4. Separate desired-state accepted time from per-instance effective time.
5. Confirm actual remote socket `IP:port`, IPv4/IPv6 family, and proxy choice.
6. If TCP fails, check SYN/SYN-ACK/RST, routes, and return firewalls before TLS.
7. If TLS fails, capture SNI, leaf fingerprint, SAN/validity/issuer, truststore, and TLS alert.
8. Separate mTLS client CA/identity from server cert validation.
9. Check fresh handshakes vs. reused/resumed connections.
10. Verify cert/config/reload state across every edge/Ingress replica.
11. Inspect Deployment revisions, Pod UIDs, Ready/available replicas, and EndpointSlices.
12. Join proxy upstream targets and request IDs to exact backend Pod versions.
13. Inspect LB backend draining/health, HTTP 502/503/504 provenance, and retries.
14. Check DNS A/AAAA TTL/caches and pre/post route selection across BGP/VPN/NAT/ECMP.
15. Check both forward and return paths, post-NAT sources, and tunnels.
16. Build a control matrix (edge/revision/path/family/new vs. pooled).
17. Document observations, competing hypotheses, falsifiers, and missing evidence.
18. Owners approve remediation/rollback; re-verify affected cohorts, end-to-end TLS/HTTP, and security controls.

Never start by **rolling back all three changes simultaneously**: it masks root cause, widens outage risk, and forfeits learning which link failed.

## 35. Metrics Need Accurate Denominators

```text
Total logical HTTPS requests:    10,000
Retries/attempts:                10,650
TLS handshake failure attempts:  120
HTTP 503 attempts:               310
Final logical request failures:  210
```

Never compute `120/10,000` as "TLS handshake failure rate" when total handshake attempts are unknown; and never sum `120 + 310` as total user failures due to retries and overlap. Separate **attempt error rate, unique logical request failure rate, handshake failure rate, and revision-specific 5xx**, accounting for sampling and traffic mix. Cross-cluster p95 tables won't tell you a request's certificate fingerprint.

### 35.1. Cohort Breakdown

```text
                       Requests      Fails      Rate
Edge A, fresh TLS          1000          0      0.0%
Edge B, fresh TLS           200         50     25.0%
Edge B, reused TLS          400          0      0.0%
Revision R11, TLS OK       2000          4      0.2%
Revision R12, TLS OK        500         40      8.0%
```

These illustrative rows **can overlap** (edge and revision co-occur), so never sum their totals. They suggest **two distinct mechanisms**: fresh handshakes on B and R12 HTTP backends. Confirm with per-request/attempt IDs, adequate sample sizes, and confounder checks.

## 36. Safety Rules for Post-Investigation Changes

Commonly proposed actions that **must not** be done recklessly:

| Situation | Prohibited Shortcut During Investigation | Prerequisite Before Remediation |
|---|---|---|
| Expired cert on one edge | `curl -k`, trust-all, stripping CA checks | PKI owner verifies chain/SAN, approves rotation/reload |
| mTLS trust bundle drift | Accepting all client certificates | Overlap CA/trust plan, identity policy, rollback |
| Rollout R12 503s | Mass-deleting Pods or blind rollbacks | Deploy owner checks cohort, data/schema compatibility |
| BGP route blackhole | Forced withdrawals, resetting BGP peers | Network owner proves prefix/next-hop/return path |
| Firewall blocking packets | Opening `0.0.0.0/0` or disabling NetworkPolicies | Matched drop rule, least-privilege change |
| TLS proxy upstream resets | Restarting all Ingress replicas together | Prove failing target/drain/config, rolling plan |
| DNS returning old IP | Disabling caches or flushing fleet-wide resolvers | Actual socket/cache/TTL evidence |
| Capture misses TLS | Enabling TLS keylogs / full payload capture everywhere | Security/privacy approval, bounded metadata alternatives |

When parallel changes overlap, assign a **coordinator** tracking change windows, owners, rollback dependencies, and success criteria. Rolling back a cert may restore an expired cert; rolling back an app may break DB schemas; rolling back a route may hit a firewall lacking flow state. Never say "just revert" without checking those dependencies.

## 37. Hypothesis Matrix and Falsifying Evidence

| Hypothesis | Testable Prediction | Weakening / Falsifying Evidence |
|---|---|---|
| Wrong cert on edge B | Fresh TLS handshakes to B fail; A passes with identical trust/SNI | Fresh handshakes to B from real client pass |
| Client truststore unrotated | Old clients fail new chain; new clients pass | Same truststore/cert passes TLS, fails only in backend HTTP |
| Expired mTLS client cert | TLS `clientAuth` fails pre-HTTP | TLS passes, request hits handler and gets 503 |
| R12 rollout regression | Fails by Pod UID/revision on identical path/cert | R12 passes on all paths; only edge B fails TLS |
| Bad endpoint drain | Upstream resets align with terminating targets | Zero terminating targets or retries in window |
| Route switch drops TCP | SYN/reply drops align with path switch | TCP/TLS connect on that path, only app returns HTTP 500 |
| Route switch hits old cert | Same VIP switches selected edge and leaf fingerprint | Edge unchanged, cert valid everywhere |
| DNS cache keeps old VIP | Actual socket uses old IP while resolver returns new A | Client sockets already use new VIP |
| IPv6 path fails | Only v6 connects fail; v4 stable | No family difference and v4 fails too |
| Proxy emits 502 | Proxy logs upstream connection/reset error | Backend app actually emitted 502 with request ID |
| Coincidental change | Failures occur outside exposed cohort/path | Causal packet/cert/version linkage confirmed |

Testing one hypothesis isn't about "beating" another team. One incident often involves **multiple causal mechanisms** surfaced by a single deploy or route event.

## 38. Per-Request/Attempt Template Joining All Sources

```text
incident_id: INC-example
event_time_utc: 2026-12-08T03:00:03.120Z
request_id: req-001 (redacted)
attempt_id: req-001/a1
source:
  client_version=3.4, PodUID=pod-abc, zone=east
  inner_ip:port=10.10.4.20:51872
  protocol=HTTPS/TCP, IP family=IPv4
destination:
  FQDN=api.shop.example, DNS answer=203.0.113.25
  actual_remote_socket=203.0.113.25:443, via_proxy=no
  selected_edge=edge-B, selected_nexthop=VPN backup
tls:
  connection=fresh, resumed=no, SNI=api.shop.example
  peer_leaf_fingerprint_SHA256=F1 (example, not a real digest)
  validation_result=SAN mismatch
application:
  HTTP_response=not_received (handshake failed)
  backend_revision=not_applicable
change_context:
  cert Secret generation accepted at 03:00:00
  effective cert edge B still F1 at 03:00:03
  route selected backup at 03:00:02
evidence:
  client TLS error + edge-B certificate observation
  matching route/flow logs; known clock uncertainty
unverified:
  edge-B cert reload error root cause not yet observed
```

Keep clear that **HTTP never ran** when TLS handshake failed: never assign a backend revision to a request blocked at Ingress TLS. For separate HTTP 503s, record another entry with proxy request ID and actual Pod UID. Use `unknown` when evidence is absent rather than guessing from topology.

## 39. Case Study A — One Ingress Replica Still Serves an Old Certificate

**Context:** three Ingress replicas sit behind one LB. A new Secret applies at `03:00:00Z`; clients hit TLS hostname mismatch on ~1/3 of fresh connections.

**Evidence:** proxies A/C serve SHA-256 leaf fingerprint F2 (valid SAN); proxy B still serves F1 (missing hostname SAN). Proxy B reload logs show a cert path read error, and failing request IDs/handshakes match B.

**Hypothesis:** cert propagation/reload failed only on B. **Falsifier:** if fresh handshakes to B with exact SNI and client trust pass, look elsewhere. Never delete the Secret or disable TLS checks; PKI/Ingress owner fixes reload, verifies B serves F2, then re-checks SNI/TLS and HTTP.

## 40. Case Study B — Missing Intermediate CA After Rotation

**Symptom:** browsers pass via cached intermediates; Java services with strict truststores immediately throw `PKIX path building failed` post-rotation.

**Data:** leaf has valid SAN/`NotAfter` and new issuer; listener omitted a needed intermediate. `openssl s_client -showcerts` shows an incomplete peer chain against the test client's trust path.

**Analysis:** never dismiss every PKIX error as "new root CA untrusted": separate missing peer intermediates from client trust anchors and policies. Test against approved CA bundles/JVM truststores in a lab—never import random CAs into production or enable trust-all.

## 41. Case Study C — Old mTLS Client Cert on a Subset of Pods

**Context:** server sidecars rotate the trusted client CA; 20% of worker Pods keep presenting old client certs due to a credential reload failure. Those workers hit TLS alerts with zero backend access logs.

**Evidence:** public peer identity/serial metadata shows old client certs rejected during handshake; Pods that reloaded new client certs succeed on the exact same endpoint/route.

**Falsifying check:** if TLS handshakes with old certs succeed yet the app returns 403, investigate authorization rather than CA rotation. PKI/mesh owners plan proper CA overlap instead of accepting arbitrary client identities.

## 42. Case Study D — New Certificate `NotBefore` Ahead of Client Clock

**Context:** a cert issued with validity starting `03:10Z` deploys at `03:05Z`; clients with varying clocks throw "not yet valid" until passing after `03:10Z`.

**Analysis:** validity window and clock skew issue, not necessarily routing. Inspect leaf `NotBefore`/`NotAfter`, client/server UTC offsets, and per-request TLS errors. Never turn back/forward system clocks just to pass tests. PKI owner adjusts effective cert deployment timing and rotation procedures.

## 43. Case Study E — Connection Reuse Masks a Broken New Certificate

**Context:** HTTP/2 connections opened at 09:59 keep returning HTTP 200 through edge B. Fresh TLS handshakes after 10:00 fail because B serves an expired cert.

**Analysis:** existing TLS sessions don't re-verify the leaf on every request, creating two separate cohorts. Never use an HTTP GET over keepalive as proof edge B has the new cert. **Check:** fresh handshake with SNI/cert verification to the exact endpoint, logging connection age/resumption and proxy F1/F2 instance logs. Never drop all production app pools just "to test."

## 44. Case Study F — New Pod Turns Ready Before Business Dependencies Warm Up

**Data:** R12 Pods report Ready at `03:00:04Z` via `/health`; `POST /checkout` routes to R12 at `03:00:05Z` and gets 503 while DB pool init is still running. R11 keeps succeeding.

**Hypothesis:** readiness probe misses true dependency state. **Falsifier:** if fully initialized R12 Pods on the exact path/DB still return 503, inspect code/feature flags/downstreams. Log Pod UID/revision/request ID and readiness timings; app owner improves startup/readiness or rollout gating via change control without blind rollbacks ignoring schema compatibility.

## 45. Case Study G — Terminating Pod Emits 502 via Stale Upstream Keepalive

**Context:** R12 replaces R11; proxy keeps TCP keepalive sockets to terminating old Pod `o2`, causing some requests to hit `502 upstream reset`.

**Evidence:** proxy upstream target `o2`, TCP RST/FIN near deletion timestamp, and zero handler logs for that request; retries to fresh healthy Pods pass.

**Analysis:** draining and endpoint propagation can lag. **Falsifier:** if 502 is a backend response with a request ID from a new Pod, don't blame drain. Inspect `preStop`, termination grace, proxy upstream pool/drain policies, routes, and listeners—never delete Pods to reproduce.

## 46. Case Study H — Release Regression Appears Only After TLS Verification

**Data:** TLS handshakes and cert verification pass across all edges. R11 returns HTTP 200 while R12 returns HTTP 500 on one endpoint/feature flag; proxy logs show request ID and Pod UID.

**Analysis:** R12 app config/code/dependency bug fits better than CA mismatch. Confirm matching source/path/cert/DB cohorts; if R12 runs in only one AZ with a different route, confounding remains. Never report "TLS failed" when the 500 occurred post-handshake.

## 47. Case Study I — Backup Route Sends Same VIP to an Edge with an Expired Cert

**Context:** DNS `api.shop.example` is unchanged at VIP `203.0.113.25`. BGP selects the backup region at `03:00:02Z`. A cohort of fresh TLS handshakes begins failing because edge B serves expired F1; primary edge A still serves valid F2.

**Chain:** route change **switched the active endpoint** → edge B missed rotation → TLS validation failed. Check selected route/edge, actual remote socket, per-edge fingerprints, and packet/TLS logs. **Falsifier:** if routes changed yet flows still hit A, or B's cert is valid, this chain fails. Fix B's cert before sending more traffic, then verify safe failover.

## 48. Case Study J — BGP Flap Causes SYN Timeouts, Not Cert Rotation

**Context:** clients throw `ConnectTimeoutException`, captures show SYN retransmissions with no `ServerHello`. A BGP peer withdrew a `/24` for ~4 seconds while a cert Secret also updated.

**Analysis:** without TCP establishment, no cert was ever presented—so SAN/CA cannot be the direct cause. Check pre/post route/FIB, SYNs across client/transit/server, return paths, and BGP event timestamps. **Falsifier:** if TCP established and TLS alerts preceded loss, prioritize TLS over routing.

## 49. Case Study K — Asymmetric Return Path After Route Change

**Data:** client SYNs reach backend B over VPN-B; B sends SYN-ACK back over VPN-A through another stateful firewall lacking NAT/conntrack state, dropping replies. TLS listener and certs are completely valid.

**Analysis:** forward path works while **return path** fails. Capture both directions, check effective post-NAT return routes, firewall session logs, and VPN tunnel selection. Never disable firewalls or force BGP failover in production without owner approval. **Falsifier:** if SYN-ACK reached the client and a TLS alert happened afterward, return SYN-ACK drop cannot explain it.

## 50. Case Study L — DNS Cache Holds Old VIP After Cutover

**Context:** DNS A now points to `203.0.113.26`. Several Java processes keep pooled connections to `203.0.113.25`, where the old LB has zero healthy backends and emits 503.

**Analysis:** shell `dig` returning the new A record does not prove Java sockets switched. Inspect actual remote IPs, DNS/cache TTLs, client pool/resolver versions, and LB target health. **Falsifier:** if Java sockets already connect to the new VIP and still see 503, don't blame caching. Never restart the fleet to flush caches without change assessment.

## 51. Case Study M — IPv6 Edge Lacks the New Certificate

**Data:** IPv4 `203.0.113.25:443` serves valid F2; IPv6 `[2001:db8:abcd::25]:443` serves F1 lacking the SAN; IPv6 clients fail TLS while IPv4 passes.

**Analysis:** TLS config mismatch by IP family/edge, not pure IPv6 routing. Confirm IPv6 TCP established and SNI/cert on that endpoint. If IPv6 SYNs go unanswered, TLS hasn't started yet—check IPv6 routes/firewalls separately. Never delete AAAA as a quick fix.

## 52. Case Study N — Proxy Returns 502 Due to Upstream mTLS Trust Change

**Context:** client→Ingress TLS cert check passes and the proxy receives the HTTP request. Proxy→backend mTLS handshake fails because backend server CA or proxy client cert trust rotated out of sync; proxy returns 502.

**Analysis:** TLS failed on the **upstream TLS leg**, not the client-facing certificate. Check proxy `upstream_tls_error`, backend identity/cert/CA, Pod revision, and request ID. **Falsifier:** if upstream TLS succeeded and the backend returned 502, look elsewhere. Never use `curl -k` on the client to "fix" upstream mTLS.

## 53. Case Study O — Forward Proxy `CONNECT 403` Mistaken for Backend Cert Error

**Data:** client HTTP library uses a corporate proxy; the proxy returns `403 CONNECT forbidden` before any TLS `ClientHello` reaches the origin, right during origin cert rotation.

**Analysis:** forward-proxy/egress policy failure before reaching origin certificates. Join proxy access logs and actual client remote address; absent origin TLS handshakes leave zero evidence against the origin leaf cert. Owner checks allowlists/routes/proxy permissions—never bypass proxies on a guess.

## 54. Case Study P — OCSP/Revocation Behavior Differs Across Clients

**Context:** after chain rotation, one client group enforces strict OCSP/revocation checks and fails when the responder is unreachable, while another passes. SAN and `NotAfter` are valid for both.

**Hypothesis:** differing chain/revocation policies or responder reachability—passing local OpenSSL never guarantees all clients pass. Inspect client-specific validation logs, OCSP stapling status, cert chains, and network policies. **Never** disable revocation/verification as a shortcut.

## 55. Case Study Q — Retries Mask Two Concurrent Failures

**Context:** final logical request returns 200, yet attempt 1 fails TLS on edge B, attempt 2 passes TLS on edge A then gets upstream 503 on R12, and attempt 3 hits R11 for 200.

**Analysis:** final success **does not disprove earlier failures**. Log attempt IDs, connection IDs, edge cert fingerprints, and Pod revisions to expose both causes: B TLS and R12 backend. Never merge attempt errors into user failures or credit edge B with a 200.

## 56. Case Study R — Deployment and Route Change Are Confounded

**Data:** R12 deployed only to zone west; simultaneously BGP shifted 40% of users to west. West requests fail 8%, east <0.2%. Team blames an R12 bug because "only west runs R12."

**Analysis:** revision and route/zone **changed together** and cannot be separated cleanly. Safe checks: compare R11/R12 inside the same zone/path if overlap cohorts exist, or inspect telemetry separating TLS/HTTP/routes per attempt; never shift production traffic manually just to build a control. Without cohort overlap, report "unable to isolate a single cause" and ask owners for staged validation.

## 57. Self-Practice Exercises with Answers

### Exercise 1 — Do three changes in the same minute prove which caused the failure?

**Answer:** No. You need **per-instance effective times**, which cert/revision/route each failing request/attempt used, failure mechanics, and control cohorts. Same-minute API audit events show correlation only.

### Exercise 2 — Does updating a cert Secret prove Ingress serves the new cert?

**Answer:** No. Controllers/proxies must detect, reload, and apply it to active listeners/SNI. Verify fingerprints/SANs/chains on **each endpoint** plus reload logs; a new Secret `resourceVersion` is desired/config state only.

### Exercise 3 — Why do existing HTTP/2 connections pass while fresh TLS fails?

**Answer:** Pre-rotation established sessions stream HTTP without running fresh full handshakes/leaf checks per request. Fresh handshakes hit the current cert/trust state; check connection age/resumption and selected edge.

### Exercise 4 — How can `openssl s_client -connect IP:443` without SNI mislead?

**Answer:** The LB may serve a **default certificate** instead of the requested hostname's cert. Pass `-servername api.shop.example` and hostname verification where supported, checking exact endpoint IPs and client truststores.

### Exercise 5 — Do two differing leaf SHA-256 fingerprints mean one is broken?

**Answer:** No. Both may be valid for the hostname, trust chain, and validity window. Fingerprints identify versions/instances; proving failure requires a specific validation error or policy mismatch.

### Exercise 6 — Does `NotBefore` in the future reflect network delay?

**Answer:** Mainly **certificate validity and client wall clocks**. Using a cert before `NotBefore` or with skewed clocks fails TLS despite a healthy TCP path. Check validity bounds, UTC clocks, and peer certificates.

### Exercise 7 — Leaf has right SAN yet Java PKIX fails: what to inspect?

**Answer:** Intermediate chain, issuer/trust anchor, JVM truststore, path building, expiry, EKU, and client PKI policy. `curl` passing with OS truststores does not guarantee Java clients match.

### Exercise 8 — Stale mTLS client cert: does the backend handler receive the request?

**Answer:** If `clientAuth` fails pre-HTTP, handlers typically never see the request—though a proxy terminating mTLS may emit an HTTP error page. Identify **which TLS terminator** validates client certs and which hop failed.

### Exercise 9 — TLS verified, proxy returns HTTP 503: should you rotate the root CA?

**Answer:** No evidence supports that. With downstream TLS valid, inspect proxy/Service/backend ready targets, quotas, dependencies, and request IDs. Upstream mTLS could still fail separately, so inspect proxy logs.

### Exercise 10 — Does Deployment `Updated`/`Ready` prove all traffic hits the new release?

**Answer:** No. Existing sockets, LB updates, endpoint propagation, traffic weights, sticky sessions, and canaries affect distribution. Verify per-request upstream Pod UIDs/revisions or proxy target IDs.

### Exercise 11 — Why can a Ready Pod return 503 on a business route?

**Answer:** Readiness probes may check only process liveness or a trivial route while a dependency or handler isn't ready. Inspect the business endpoint, startup/DB/mTLS logs, Pod revision, and readiness timestamps.

### Exercise 12 — How does a terminating Pod trigger proxy 502s?

**Answer:** Stale upstream pooled sockets or unsynced draining: the proxy sends a request onto a closing/RST socket and emits 502 or retries. Inspect proxy upstream targets, TCP FIN/RST, EndpointSlice conditions, and termination timestamps.

### Exercise 13 — 10% R12 canary, 10% error rate: enough to blame an R12 bug?

**Answer:** Not yet. Sticky sessions, retries, AZ/routes, edge certs, and traffic mix can yield identical percentages. Compare error rates conditional on revision within the **same source/path/cert cohort** and track attempts.

### Exercise 14 — DNS A record unchanged: can a route change still happen?

**Answer:** Yes. BGP/anycast/ECMP/VPN preferences shift next-hops toward the same VIP. Check selected routes/FIBs, edge IDs/peer certs, and packet evidence—not just `dig`.

### Exercise 15 — DNS points to VIP B yet Java calls VIP A: is DNS broken?

**Answer:** Could be DNS caching, reused connection pools, custom resolvers, or hardcoded endpoints—don't jump to blaming the resolver. Inspect **actual remote socket IPs**, pool lifetimes, cache TTLs, and runtime config.

### Exercise 16 — BGP shifts clients to an edge with an expired cert: whose bug is it?

**Answer:** **Trigger is route selection**, while **failure mechanism is invalid TLS cert on the new edge**. Report both links and both owners instead of forcing one team to take all blame.

### Exercise 17 — SYN retransmits with no TLS ClientHello: is an expired cert the direct cause?

**Answer:** No evidence handshakes ever reached certificates. Prioritize routes, firewalls, VIP listeners, and NAT/stateful return paths; certs elsewhere matter only if tied to a proven shared event.

### Exercise 18 — Can `curl -k` validate a fix?

**Answer:** No. `-k` skips certificate checks, masking root causes and weakening security. Preserve hostname/SNI and proper truststores; inspect public cert metadata safely when diagnosing chains.

### Exercise 19 — Does `curl --resolve` always pin the origin IP behind an HTTP forward proxy?

**Answer:** Not reliably. The proxy may resolve/connect to the origin itself while the client connects only to the proxy. Check proxy behavior and proxy logs rather than bypassing mandatory proxies.

### Exercise 20 — Same VIP, different source AZ, errors only in west: what to check?

**Answer:** Source/return routes, VPN tunnels, ECMP/anycast edge choice, IPv4/IPv6, SG/NACL/egress proxies, and revision placement. Build cohorts sharing app/revision/cert to separate path from deploy.

### Exercise 21 — Does a successful retry prove earlier attempts didn't fail?

**Answer:** No. SDKs can retry across different edges/backends. Log both logical request ID **and attempt IDs**, remote IPs, cert fingerprints, and upstream targets/statuses per attempt without inflating user failure counts.

### Exercise 22 — Does a 60s flow log `ACCEPT` prove the request reached the backend?

**Answer:** No. It is an aggregated hook verdict, not end-to-end delivery confirmation. Use captures, proxy logs, and backend request IDs per flow, noting sampling and ingestion lag.

### Exercise 23 — Two changes sit close together with ±10s clock skew: can you say A preceded B by 2s?

**Answer:** Insufficient precision. Normalize UTC, measure offsets/drift and event semantics, or report "within the same observation window" instead of creating false precision from ingestion timestamps.

### Exercise 24 — Why not roll back cert, app, and BGP simultaneously to find root cause?

**Answer:** Simultaneous rollbacks risk downtime, schema/trust/security mismatches, lost state, and **make it impossible to tell which variable caused errors**. Owners need dependency/rollback plans and controlled phased validation.

### Exercise 25 — When is root cause genuinely verified?

**Answer:** When you have request/attempt identity, proof the flow hit the changed edge/revision/path, effective change precedence within clock bounds, a matching TLS/TCP/HTTP failure mechanism, tested falsifiers/competing causes, and post-change verification showing the affected cohort recovers with security intact. Without peer logs/captures/revision mappings, report a bounded hypothesis instead of "confirmed."

## 58. Incident Report Template, Post-Change Criteria, and Final Checklist

### 58.1. Request-, Change-, and Boundary-Linked Report

```text
Incident:
  Intermittent HTTPS TLS error + HTTP 503 during cert/deploy/route changes
Window:
  2026-12-08T03:00:00Z to 2026-12-08T03:20:00Z (illustrative)
Service/request:
  FQDN=api.shop.example, endpoint=/checkout, method=POST
  source client PodUID=client-abc, client build=3.4
  request_id=req-001; attempt_id=req-001/a1
  event_time_utc=03:00:03.120Z; log_ingestion_time recorded separately
  client clock offset and capture precision recorded
Network:
  original source IP:port=10.10.4.20:51872
  DNS A=203.0.113.25, AAAA not used for this attempt
  actual remote socket=203.0.113.25:443/TCP
  source namespace, selected route/next hop, tunnel/edge=backup/edge-B
  source-after-NAT and return route (known or UNKNOWN)
TLS:
  fresh handshake=yes, TLS version/SNI=api.shop.example
  edge=proxy-B, peer leaf fingerprint SHA-256=F1 (placeholder)
  peer subject/issuer/SAN/NotBefore/NotAfter; cert trust result
  error=hostname mismatch (illustrative); no HTTP request received
Changes:
  cert change_id=CHG-111, Secret desired generation 8 at 03:00:00
  edge-A effective fingerprint=F2 since 03:00:01
  edge-B effective fingerprint=F1 at error time
  deploy change_id=CHG-112, R12 rollout from 03:00:01
  network change_id=CHG-113, BGP selected backup at 03:00:02
Backend:
  for req-001/a1: NOT APPLICABLE (TLS failed before HTTP)
  separate request req-002/a1:
    TLS verified, HTTP 503 from proxy/upstream
    proxy upstream PodUID=new-7, revision=R12, timestamp=03:00:04
Evidence:
  cert-probe to edge-B with SNI/hostname verification
  client SSLHandshakeException and edge error log for req-001
  route selection/log proving req-001 to backup edge-B
  EndpointSlice and backend request logs for req-002
Hypotheses:
  H1: edge-B stale cert after route switch -> new TLS failures
  H2: R12 readiness or business dependency -> HTTP 503
Falsifiers:
  H1: fresh handshake to edge-B fully verifies for same client/SNI
  H2: R12 requests same route/cert all PASS while R11 FAIL
Unverified:
  selected return route during a short BGP flap
  other client truststore versions and full request population
Safety:
  no TLS bypass, proxy bypass, forced BGP reset or unapproved rollout
Owner / remediation:
  PKI+Ingress for edge-B cert; app+platform for R12 readiness
  network owner verifies failover to both edges with valid certificate
  approved change IDs, risk assessment and rollback dependencies
Post-change acceptance:
  every intended edge presents approved cert chain and SNI
  new TLS/mTLS handshakes verify from relevant client truststores
  R11/R12 or final release cohort returns expected app status
  primary/backup routes and return path pass TCP/TLS/HTTP
  repeated sample windows include non-error cohorts and error-rate trend
```

**Limits:** teaching template only, not live logs. Never assign `edge-B` or `revision=R12` solely from time proximity. Record `UNKNOWN` if upstream Pod linkage is absent. For mTLS, redact private identities/secrets; public leaf fingerprints help compare versions within data-handling policy.

### 58.2. Confidence-Calibrated Conclusion Example

> "Within the observation window, TLS failures appeared only on fresh connections traversing the backup route to edge-B. Edge-B presented leaf certificate F1 whose SAN mismatched the hostname, whereas edge-A presented valid F2. The route change increased traffic to B while edge-B's certificate state directly caused handshake failure. Separately, post-TLS HTTP 503s were logged against backend revision R12, forming a distinct issue under readiness/dependency investigation. We have not blamed all 5xxs on routing or certificates; remediations and post-change validations will be approved independently yet coordinated across PKI, application, and network owners."

This separates **trigger, failure mechanism, and independent concurrent problem**. Without direct observation of B's cert, downgrade phrasing to "suspected."

### 58.3. Incident Closure Checklist

- [ ] Documented UTC incident window, log timezones, NTP offsets/uncertainty, event times, and ingestion times.
- [ ] Captured request IDs and attempt IDs rather than only post-retry final status.
- [ ] Classified failures across DNS, TCP, TLS handshake, mTLS, proxy, HTTP, or app.
- [ ] Identified exact source Pod/VM, `IP:port`, namespace, client version, and truststore.
- [ ] Captured actual destination socket `IP:port`, IPv4/IPv6 family, and proxy leg.
- [ ] Separated current DNS answers from remote IPs of historical failing connections.
- [ ] Inventoried certificate, Deployment, route/BGP/DNS, LB/proxy changes and owners.
- [ ] Recorded both accepted time **and** per-instance/path effective time per change.
- [ ] Did not treat Secret updates or `Deployment Progressing` as proof all traffic shifted.
- [ ] Verified TLS peer leaf SHA-256 fingerprint, SAN, validity, issuer/chain, and SNI.
- [ ] Used fresh TLS handshakes to verify rotated certs instead of pooled HTTP connections.
- [ ] Checked client-specific truststores and intermediate CAs without relying solely on local OpenSSL.
- [ ] Checked mTLS client cert/identity, CA overlap, EKU, and service mesh trust reload where applicable.
- [ ] Never used `--insecure`/trust-all or exported private keys to manufacture a PASS.
- [ ] Compared certificates actually served across every Ingress/LB/CDN edge and IPv4/IPv6 endpoint.
- [ ] Inspected reload errors, cert/config versions, and where TLS alerts originated.
- [ ] Collected Deployment revisions, Pod UIDs/image IDs, Ready/available replicas, and EndpointSlices.
- [ ] Joined proxy upstream targets and request IDs to actual backend revisions.
- [ ] Checked readiness, startup, connection draining, stale upstream keepalives, and RST/`GOAWAY`.
- [ ] Separated proxy-generated HTTP 502/503s from true backend responses.
- [ ] Verified route selection for exact source/dest/VRF in both directions, not just BGP `Established`.
- [ ] For hybrid VPN/ECMP/anycast, inspected selected edge/tunnel and NAT/firewall state for the failing cohort.
- [ ] Did not substitute traceroute/ping for request TCP/TLS/HTTP checks.
- [ ] Checked DNS TTL/caching, connection pools, affinity, and proxy remote resolution.
- [ ] Compared new vs. reused connections and full handshakes vs. session resumption.
- [ ] Checked whether retries/fallbacks masked first-attempt failures.
- [ ] Built control matrices across edge/revision/route/IP family/client trust with PASS and FAIL cohorts.
- [ ] Checked confounding, especially when one revision runs in only one AZ/path.
- [ ] Correlated packet/flow/proxy/app logs on matching request/5-tuples within sampling/aggregation limits.
- [ ] Documented observations, hypotheses, falsifiers, competing causes, and evidence gaps.
- [ ] Made zero unapproved edits to certificates, routes/BGP, firewalls, proxies, Secrets, or rollouts.
- [ ] Assigned change coordinator, owners, DB/trust/traffic rollback risks, and revert plans.
- [ ] Verified post-fix TLS/mTLS with full hostname checks passes across all intended edges/paths.
- [ ] Verified post-fix business HTTP calls from real Java/apps pass on target revisions, not just health probes.
- [ ] Verified intended route failover never lands on an edge lacking valid certs or asymmetric return paths.
- [ ] Measured error rates, attempts, and logical request SLOs across multiple windows with explicit denominators.
- [ ] Confirmed security controls (mTLS trust/CA, proxy egress, segmentation, firewalls) remain intact.

### 58.4. Synthesis Takeaway

No single dashboard replaces joining **time + request + endpoint + revision + route + certificate**. A sound diagnostic flow answers five questions:

1. Where did the client **actually connect**, and did it pass TCP/TLS/HTTP?
2. Which **certificate/trust state** appeared in the failing handshake?
3. Which **Pod/Ingress/LB version** handled the request or emitted the error?
4. Which **route/next-hop** was active at that instant, including the return path?
5. What **controlled comparison** distinguishes whether a change was the cause, trigger, or pure coincidence?

**Conclusion:** intermittent HTTPS failures during certificate rotations, software deployments, and route updates do not necessarily share one single cause. A bad certificate may break only fresh TLS handshakes on one edge; a rollout may cause 503s on one revision; BGP/DNS/anycast may steer traffic to that edge or drop TCP independently. Accurate diagnosis requires correlating request/attempt IDs with presented peer certificates, Pod/Ingress revisions, actual remote IPs, forward/return paths, packets, and logs on synchronized timestamps. Only after separating correlation, triggers, and failure mechanisms—backed by falsifying evidence and approved post-change validation—should configurations be modified. That is the evidence-driven approach of the `NETWORK_TROUBLESHOOTING` module.
