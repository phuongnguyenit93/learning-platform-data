# Runbooks for Overload, Expired Certificates, and Downstream Outages

## 1. Purpose: Resolving Incidents Without Breaking the REST Contract

At 09:00, `POST /v1/orders` slows down and some customers click pay repeatedly. Simultaneously, the gateway returns `503`, the app logs `SSLHandshakeException` calling the payment gateway, and open connection counts surge. On-call responders must determine whether this is **overload, an expired TLS certificate, or an unresponsive downstream**—sometimes all three occur in a cause-and-effect chain.

A runbook is a structured sequence: **signals → scope isolation → hypothesis testing → mitigation → recovery verification → postmortem tracking**. It is never a blind list of commands to run unconditionally. In a REST API, a "quick fix" like disabling TLS verification, enabling unbounded retries, returning `200` from stale caches, or dropping authorization can **turn an availability incident into a security breach or duplicate payments**.

This lesson belongs to the **Deployment and Operations** chapter of the **INTEGRATION_API_REST** module: designing resources/URIs, HTTP methods and statuses, data contracts, pagination/caching, idempotency, OpenAPI, authN/authZ, error handling, and Java/Spring testing. The focus is an **executable set of runbooks with explicit stop and rollback criteria** for three recurring incidents.

### 1.1. Three Scenarios at a Glance

| Incident | Typical symptoms | First differentiating checks | Mitigation direction |
|---|---|---|---|
| **Overload** | p95/p99 spikes, queues/connections full, 429/503/timeouts | CPU, DB pool, queues, retry amplification, traffic mix | Prioritized load shedding, bounded admission, scale if capacity allows |
| **Expired/invalid TLS cert** | `SSLHandshakeException`, `PKIX path building failed`, gateway HTTPS failures | Which cert? Ingress/server or client → downstream? SAN/chain/clock? | Issue/deploy valid cert, reload/restart the right layer |
| **Downstream outage** | Dependency timeouts, connection refused, DNS failures, 502/503/504 | Measure direct dependency health/latency and trace each hop | Timeout budgets, circuit breakers, bulkheads, conditional fallbacks |

A `503` alone never pinpoints the root cause: it may come from ingress lacking healthy upstreams, pods shedding load, or a broken dependency. Similarly, `SSLHandshakeException` does not automatically prove the server cert expired: it could be a missing chain intermediate, hostname mismatch, client cert error, clock skew, or TLS protocol issue.

### 1.2. Invariants Never to Break to Restore Availability

1. **Never disable certificate/hostname verification**, and never install trust-all managers in the JVM.
2. **Never drop authentication/authorization/tenant scoping** just to make GETs return 200.
3. **Never retry side-effecting POSTs with a new key** after timeouts; preserve idempotency keys and reconcile outcomes.
4. **Never emit SUCCEEDED status before business side effects commit**; `202 Accepted` requires clear operation/status tracking.
5. **Never serve stale caches for data/permissions requiring strict freshness**, and never leak tokens/PII via logs, traces, or errors.
6. **Never overload the system further with diagnostics**: cap timeouts, bound query/trace ranges, and avoid unbounded dumps.

## 2. Unified Runbook Framework: Who, When, What, and When to Stop

Every production runbook needs structured metadata beyond shell commands:

| Field | What to record | Illustrative example |
|---|---|---|
| Owner & backup | Teams owning API and dependencies | API on-call; platform/SRE; security/PKI |
| Trigger | Alert/SLO or user report | 5xx exceeds threshold, p99 surge, cert < 14 days |
| Severity/impact | How many requests/tenants/operations affected? | `orders.create` failing in one region |
| Baseline context | Env/region, version, ingress, DB, dependency map | `prod-ap-southeast-1`, release `v42` |
| Operational authority | Who can scale, rotate certs, flip feature flags? | Role-based RBAC, change record |
| Effectiveness metrics | User and system metrics | Success rate, p95, queue depth, TLS handshakes |
| Rollback/stop condition | What forces an immediate halt if things worsen? | Duplicate charges, auth bypass, rising errors |
| Postmortem | Timeline, root cause, corrective actions | Assigned owners and due dates |

**Separate observation from action:** never rotate a cert based on one dashboard screenshot before confirming which layer serves that cert; never blindly add pods when the bottleneck is a 50-connection DB pool and the cluster lacks capacity.

### 2.1. Roles When an Incident Escalates

An **incident commander** owns the timeline and recovery priorities; operators execute changes; a communications lead reports scope/status; business-integrity owners reconcile orders, payments, and permissions. In smaller teams one person may wear multiple hats, yet you must still record **who approved risky actions**.

Never paste secrets, raw JWTs, private keys, card numbers, or PII-bearing responses into public incident chats/tickets. Record **correlation IDs, trace IDs, route templates, standardized error codes, and release versions**; store sensitive records inside access-controlled audit systems.

### 2.2. Diagnostic Order: From Customer Impact to Dependencies

~~~mermaid
flowchart TD
    A["Alert or user report"] --> B["Confirm request/error/latency by route, region"]
    B --> C{"Mainly TLS handshake failures?"}
    C -->|Yes| D["Check cert/chain/SAN/time: ingress or outbound"]
    C -->|No| E{"Capacity/pool/queue saturated?"}
    E -->|Yes| F["Overload runbook; shed load safely"]
    E -->|No| G["Check dependency status, DNS, connect/read timeouts"]
    G --> H["Downstream runbook; breakers/fallbacks/retry budget"]
    D --> I["Verify live responses & recovery"]
    F --> I
    H --> I
    I --> J["Reconcile business outcomes, roll back if invariants violated"]
~~~

Branches are not mutually exclusive: downstream timeouts fill thread pools causing `503`s; expired dependency certs cause handshake failures triggering retry storms. **Hunt the root cause while first mitigating customer impact** via reversible actions preserving invariants.

## 3. Standard First 10 Minutes

### 3.1. Establish Scope Before Changing Anything

1. **Detection baseline:** record UTC time, environment, recent releases/feature flags, impacted endpoints, 4xx/5xx/timeout rates, and p95/p99 against SLOs. Check absolute request volume, not just percentages at low traffic.
2. **Isolate blast radius:** single instance, one availability zone, one region, one tenant, or the entire API? Gateway-only or internal calls too? Correlate with deploys, cert renewals, DNS/route changes, traffic spikes, and dependency incidents.
3. **Cross-check four signals:** traffic/errors/latency/saturation plus dependency latency/health, Kubernetes readiness/restarts, and TLS handshake categories. Never extrapolate system-wide 5xx counts from sampled traces.
4. **Contain blast radius:** pause correlated rollouts; enforce prioritized rate limits/load shedding as traffic climbs—**never widen retries**.
5. **Check business invariants:** for timed-out POSTs, reconcile ledgers/idempotency/operation statuses rather than recreating orders; for auth errors, ensure zero fail-open behavior.

### 3.2. Bounded Diagnostic Commands

Commands below are **illustrative**; run only in authorized environments with verified context/namespace and bounded queries. Never run `kubectl get secrets -o yaml` to "inspect a cert", as it prints private keys.

~~~bash
# Verify context first; never guess production clusters.
kubectl config current-context
kubectl -n orders get deploy,pods,svc
kubectl -n orders get hpa
kubectl -n orders describe deploy orders-api
kubectl -n orders logs deploy/orders-api --since=10m --tail=120

# Query only public/authorized endpoints; never print access tokens.
curl --silent --show-error --connect-timeout 2 --max-time 5 \
  -o /dev/null -w '%{http_code} %{time_connect} %{time_appconnect} %{time_total}\n' \
  https://api.example.com/health
~~~

A passing `/health` **does not prove business operations succeed**; liveness endpoints deliberately avoid checking every dependency to prevent restart loops. Readiness reflects traffic acceptance, yet must not drop all pods over non-essential services. Verify with **safe synthetic transactions** and per-operation dashboards as needed.

When reading error logs, bound queries by time/thresholds; never enable debug request-body logging or `Authorization` wiretapping in production. If repetitive errors flood logs, lean on metrics, trace IDs, and budgeted sampling.

### 3.3. Before Every Change: Document Verification and Rollback Criteria

Example when throttling `GET /v1/search` or scaling replicas:

~~~text
Hypothesis: expensive search queries exhaust DB connection pool.
Action: cap search concurrency, preserve checkout priority.
Expected within observation window:
  checkout 5xx/timeouts drop; DB active connections drop;
  search returns bounded 429/503 without triggering retry storms.
Rollback if:
  payment duplicates appear; JWT/tenant checks bypassed;
  checkout p99 or errors rise further; queues fail to drain.
~~~

**Change one thing at a time where possible**, or timestamp grouped changes cleanly so causality remains clear. Log who changed what, when, and before/after values; never tweak dozens of resources blindly without knowing how to revert.

## 4. Runbook A — API Overload: Prioritize Mitigation and Prevent Retry Storms

### 4.1. Triggers and Bottleneck Differentiation

**Trigger** when p95/p99 latency, error-budget burn, queue waits, thread/pool saturation, or request timeouts climb abnormally. An RPS spike is not an incident if capacity holds; conversely, a slow downstream can overload the API even at flat RPS.

| Signal | Hypothesis to test | Bounded diagnostic action |
|---|---|---|
| Saturated CPU/pods, growing GC pauses | Serialization, crypto, CPU-bound code, excessive logging | CPU usage/throttling, bounded profiling, recent deploys |
| High Tomcat busy threads/queues | Blocking downstreams/DB, missing timeouts | Thread pools, dependency latencies, connection waits |
| Rising HikariCP pending, DB max connections hit | Slow/N+1 queries or pool oversized for DB | Pool active/idle/pending, query p95, lock contention |
| 429s rising at gateway | Rate/quota policy throttling | Policy version, per-route/tenant tier, false positives |
| Ingress 503s while pods see zero traffic | Readiness/endpoint count/rollout/capacity | EndpointSlices, Ready pods, ingress upstream health |
| Outbound requests far exceed inbound | Retry/hedging amplification | Retries per original request, timeout budgets |
| Queue backlogs/consumer lag growing | Slow workers, poison messages, failing downstreams | Oldest message age, processing rate, DLQ by error code |

For HTTP REST, separate **requests accepted but slow**, **actively rejected under control**, and **never reaching the app**. The last leaves zero application traces; rely on gateway/ingress telemetry and external probes.

### 4.2. Mitigation Actions

1. **Throttle expensive routes first:** cap heavy exports/reports/searches per authenticated route/tenant/user while dedicating separate budgets to checkout/auth. Ensure throttling one abusive client does not lock out other tenants.
2. **Cap concurrency and queues:** reject early when saturated rather than queuing indefinitely. Enforce deadlines/cancellation so timed-out client calls stop holding server slots.
3. **Stop retry amplification:** temporarily lower retry counts, enforce exponential backoff + jitter + retry budgets, disable unnecessary hedged requests. Never blindly retry side-effecting writes.
4. **Scale only the real bottleneck:** add replicas if CPU is saturated and DB/downstreams have headroom; if the DB pool is maxed out, scaling API pods **multiplies DB connections** and crashes the DB faster.
5. **Isolate background work:** reduce consumer concurrency or pause non-critical resumable jobs; never delete queues/operations to "clear backlog numbers".
6. **Temporarily roll back new releases** if tightly correlated with regressions and safe against schema/event versions; avoid rollbacks incapable of reading newly written data.

**Stop condition:** if any mitigation increases duplicate business operations, drops auth checks, loses events, or violates stale-data contracts, halt and restore safe policies immediately. Never disable mandatory audit logging to save CPU; protect audit pipelines via durable channels and trim debug logging instead.

### 4.3. Choosing 429 vs. 503 and Retry-After

~~~http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Retry-After: 15
Cache-Control: no-store

{"type":"https://api.example.com/problems/rate-limit",
 "title":"Too Many Requests","status":429,
 "code":"RATE_LIMIT_EXCEEDED"}
~~~

`429` fits **callers/scopes/operations exceeding quotas**. When the **API itself cannot serve due to system overload**, return:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Retry-After: 3
Cache-Control: no-store

{"type":"https://api.example.com/problems/overloaded",
 "title":"Service temporarily unavailable","status":503,
 "code":"SERVICE_OVERLOADED"}
~~~

`Retry-After` is delay-seconds or an HTTP-date, **not a command forcing retries**. On 429/503, clients retry only while deadlines/budgets remain and operations are retry-safe. For order creation POSTs, use scoped `Idempotency-Key`s and outcome ledgers; **never generate a new key** on response timeouts. When the edge rejects before reaching the app, the app writes no ledger; test carefully to ensure no side effects happen after returning 503.

Never return `200 {"error":"busy"}`, which misleads clients and monitoring; omit node names, internal cluster capacity, SQL, tokens, or other tenants from error bodies. Since gateways may generate `503`s too, align schemas per **originating layer**.

### 4.4. Spring Boot — Concurrency Cap for Expensive Operations

~~~java
@Service
class ReportQueryService {
    // Local bulkhead on ONE instance; not a cluster-wide quota.
    private final Semaphore slots = new Semaphore(24, true);
    private final ReportRepository reports;

    ReportQueryService(ReportRepository reports) {
        this.reports = reports;
    }

    ReportView query(Actor actor, ReportFilter filter) {
        if (!slots.tryAcquire()) {
            throw new OperationOverloadedException();
        }
        try {
            // reports.queryScoped must keep tenant/authorization predicates.
            return reports.queryScoped(actor, filter);
        } finally {
            slots.release();
        }
    }
}

@RestControllerAdvice
class OverloadErrorAdvice {
    @ExceptionHandler(OperationOverloadedException.class)
    ResponseEntity<ProblemDetail> overloaded() {
        var p = ProblemDetail.forStatus(HttpStatus.SERVICE_UNAVAILABLE);
        p.setTitle("Service temporarily unavailable");
        p.setProperty("code", "SERVICE_OVERLOADED");
        return ResponseEntity.status(503)
            .header(HttpHeaders.RETRY_AFTER, "3")
            .cacheControl(CacheControl.noStore())
            .body(p);
    }
}
~~~

This is a **simple Java/Spring MVC pattern**, where `ReportRepository`, `Actor`, `ReportFilter`, `ReportView`, and the exception are application types. It bounds **concurrency on one service method inside one JVM**; 10 pods permit up to 240 concurrent queries theoretically. Layer per-tenant gateway/shared-store quotas and real DB bounds on top.

Place bulkheads **after proper authentication and authorization**, never replacing `queryScoped`'s permission checks. If operations have async stages, hold slots until real work finishes; with `Mono`/`CompletableFuture`, never release immediately upon pipeline construction like the synchronous snippet above. `Semaphore.tryAcquire()` fails fast without silent queuing; calibrate capacity 24 from measurements rather than treating it as a universal default.

### 4.5. Verify Recovery and Rollback

Post-mitigation, verify across the observation window:

- Error rates/timeouts and p95/p99 for **critical operations** drop, not just average dashboards.
- Waiting connections/GC/queue lag and retry amplification subside; intentional 429/503 rates stabilize.
- Zero rise in **business duplicates**, 401/403/404 remain accurate, caches never serve private data across callers.
- Synthetic idempotent POSTs, immediate read-after-write GETs, and downstream flows complete per contract.

Once load clears, **reopen limits gradually** rather than unleashing the entire backlog at once. Post-incident, find root causes—autoscaling, capacity, N+1 indexes, timeouts, rate limits, or retry storms—and create action items and game-day tests.

## 5. Operating Kubernetes Under Overload: Readiness, Autoscaling, Rollouts

A Spring Boot deployment can use dedicated Actuator probes and Kubernetes resource bounds:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  replicas: 3
  selector:
    matchLabels: {app: orders-api}
  template:
    metadata:
      labels: {app: orders-api}
    spec:
      containers:
        - name: api
          image: registry.example.com/orders-api:1.8.0
          ports: [{containerPort: 8080}]
          resources:
            requests: {cpu: "500m", memory: "512Mi"}
            limits: {memory: "1Gi"}
          readinessProbe:
            httpGet: {path: /actuator/health/readiness, port: 8080}
            periodSeconds: 5
            timeoutSeconds: 2
          livenessProbe:
            httpGet: {path: /actuator/health/liveness, port: 8080}
            periodSeconds: 10
            timeoutSeconds: 2
~~~

This is an **illustrative manifest**, not a complete production template: still configure Spring `management.endpoint.health.probes.enabled`/ports, graceful shutdown, startup probes for slow boots, PodDisruptionBudgets, anti-affinity, security contexts, limits/requests, HPA, config/secrets, and policies. **Readiness** governs whether pods receive traffic; **liveness** must never probe arbitrary external dependencies lest one downstream outage restart-loop all pods.

Check commands against verified cluster/namespace:

~~~bash
kubectl -n orders get pods -o wide
kubectl -n orders get hpa
kubectl -n orders get endpointslices
kubectl -n orders rollout status deployment/orders-api --timeout=120s
kubectl -n orders describe pod <pod-name>
~~~

`<pod-name>` is a placeholder. `kubectl describe` can reveal environment/config metadata; never paste unreviewed output publicly. Scale/roll back under approved change records and RBAC—**never reflexively run `kubectl scale` merely because requests are slow**. Inspect HPA for pending pods/node capacity, CPU throttling, DB max connections, downstream QPS caps, and startup duration.

**Critical pitfall:** if ingress points to one service and a rollout marks all pods NotReady because readiness probes a failing downstream, fix readiness semantics around critical dependencies rather than flipping pods to "always Ready". Retain safe load shedding rather than letting broken pods accept traffic.

## 6. Runbook B — Expired TLS Certificates or Handshake Failures

### 6.1. Pinpoint Which TLS Leg Failed

HTTPS traffic typically spans **multiple independent TLS legs**:

~~~text
Browser/partner
  | TLS #1: public certificate, SAN api.example.com
  v
CDN / Load balancer / Ingress
  | TLS #2: ingress -> service (when using TLS/mTLS)
  v
Spring REST API
  | TLS #3: API -> payment.example.net
  v
Downstream payment provider
~~~

**Never assume `api.example.com` expired** when Spring logs outbound `PKIX path building failed`. Failures can lie on API → payment, private CAs, missing intermediate chains, SAN hostname mismatches, clock skew, or truststores/JDKs lacking new CAs. An ingress `502` can also stem from TLS handshake errors between ingress and pods even when browser certs look fine.

| Symptom | Check first | Notes |
|---|---|---|
| Browser/curl reports expired cert for `api.example.com` | Which cert the public edge/CDN/ingress is **actually serving** | Updated Secret might not yet be reloaded by ingress |
| Java `CertificateExpiredException` calling partner | Outbound peer cert or active mTLS client cert | Check clocks, chains, hosts, mTLS |
| Java `PKIX path building failed` | Issuer chain, CA/truststore, TLS interception | Do not jump straight to "cert expired" |
| `No subject alternative DNS name matching ...` | Endpoint/SNI/hostname settings | Never disable hostname verification |
| `bad_certificate`, `certificate_required` | Mutual TLS client cert | Server may be rejecting client cert |
| Mass handshake failures post-rollover | Cert/trust bundle versions, key usage, protocols/ciphers | Diff before/after deployment on the affected leg |

### 6.2. Commands to Inspect Served Certs Without Reading Private Keys

From an authorized diagnostic host:

~~~bash
# Fetch leaf certificate with explicit SNI; send no bearer tokens.
echo | openssl s_client \
  -connect api.example.com:443 -servername api.example.com \
  -showcerts 2>/dev/null |
  openssl x509 -noout -dates -subject -issuer -ext subjectAltName

# Verify chain/hostname against real peer (depends on OpenSSL version).
echo | openssl s_client \
  -connect api.example.com:443 -servername api.example.com \
  -verify_return_error -verify_hostname api.example.com \
  -brief

# TLS handshake/HTTP timings without auth headers or sensitive bodies.
curl --silent --show-error --connect-timeout 2 --max-time 5 \
  -o /dev/null -w '%{http_code} %{time_appconnect} %{time_total}\n' \
  https://api.example.com/health
~~~

Inspect **Not Before**, **Not After**, SANs, issuer, full chain/trust, and SNI rather than checking `Not After` on an old cert file in a repo. `curl` may fail before any HTTP response returns, printing `http_code=000` meaning no HTTP response arrived—**not a real HTTP 000 status**. Verify chains against production-supported trust roots and DNS; never add `-k`/`--insecure` just to "get a green test".

Across multi-node/multi-region edges, check representative ingresses/POPs: load balancers can serve mixed cert versions mid-rotation. When a host serves SNI-based certs, probing without `-servername` sees the **default certificate** and misleads diagnosis.

### 6.3. Inbound Certificate Recovery Procedure

1. **Confirm impact:** which clients fail TLS, which host/SNI, which region, and which cert is currently served? Record serial/fingerprint and expiry **without saving private keys**.
2. **Check issuer/CA:** did ACME/cert-manager/enterprise PKI fail renewal due to DNS/HTTP challenges, DNS records, rate limits, IAM, clock skew, or CA chain updates? Never spam cert requests past CA quotas.
3. **Issue/select valid cert:** matching SANs, key usage, algorithm/key policy, chain, and validity; keep private keys in secret managers/HSMs/PKI per policy.
4. **Deploy to exact termination point:** update the secret/bundle read by ingress/CDN/server; verify controllers reload or roll out as required—**never assume updating a mounted file automatically updates live listeners**.
5. **Verify externally:** run TLS verification and synthetic requests against real hostnames per region; confirm handshake success, HTTP statuses, SNI, full chains, and updated cert fingerprints.
6. **Retire old config:** once verified and within rollback policy, retire expired certs, sweep stale nodes, document the ticket, and add pre-expiry alerts.

**Unbreakable boundaries:** never downgrade credential/PII endpoints from HTTPS to plaintext HTTP; never disable hostname verification; never paste private keys into chat/tickets; never substitute another tenant's cert as a "temporary fix". If a new cert fails while the old cert **is still valid and uncompromised**, rollback may work. If a cert/key **leaked or was revoked**, never roll back to it.

### 6.4. Kubernetes/cert-manager: Inspect State Without Exposing Secrets

~~~yaml
apiVersion: cert-manager.io/v1
kind: Certificate
metadata:
  name: orders-api-tls
  namespace: orders
spec:
  secretName: orders-api-tls
  dnsNames:
    - api.example.com
  issuerRef:
    name: trusted-issuer
    kind: ClusterIssuer
  renewBefore: 336h # 14 days; illustrative value
~~~

This example assumes **the cluster already has cert-manager CRDs and a real configured issuer**. TTL/duration, `renewBefore`, validation methods, and Secret access must match CA policy. The Certificate resource manages cert lifecycle, not Ingress setup itself; `Ingress.spec.tls[].secretName` must reference the exact secret in the same namespace.

~~~bash
kubectl -n orders get certificate orders-api-tls
kubectl -n orders describe certificate orders-api-tls
kubectl -n orders get certificaterequests
kubectl -n orders get challenges,orders.acme.cert-manager.io
kubectl -n orders describe ingress orders-api
~~~

`challenges`/`orders.acme.cert-manager.io` exist only for ACME issuers and are absent on enterprise CAs. **Never run `kubectl get secret orders-api-tls -o yaml`**, because base64 **is not encryption** and outputs private keys. To inspect expiry/fingerprints inside Secrets, use approved tooling extracting **only the public certificate** without printing `tls.key`; verify the **actively served** cert before closing the incident.

### 6.5. Pre-Expiry Alerting

Monitor **remaining validity** both at live endpoints and in cert managers; set staggered thresholds (e.g., 30/14/7 days per workflow). Also alert on auto-renewal failures, stuck challenges, Secrets failing to update ahead of expiry, ingresses serving stale serials, and rising TLS handshake errors. Monitor **intermediate CA chains and mTLS client certs**, not just public leaf certs.

Avoid alerting only 24 hours before expiry: PKI approvals, DNS propagation, multi-region rollouts, and rollbacks take longer. Rehearse renewals at least on staging, checking **clock skew** and `Not Before` windows so new certs are not deployed before taking effect.

## 7. Java/Spring: TLS Termination, Client Trust, and Safe Rotation

### 7.1. Clear Termination Ownership

In Kubernetes, public TLS usually terminates at ingress/CDN; Spring Boot receives internal HTTP under network policies **or internal TLS/mTLS** per threat model. Never assume cluster networks are inherently trusted. When the app terminates TLS itself, use Spring Boot SSL bundles where supported:

~~~yaml
# Spring Boot 3.x with SSL bundle (verify applicable version).
spring:
  ssl:
    bundle:
      pem:
        api:
          keystore:
            certificate: file:/etc/orders/tls/tls.crt
            private-key: file:/etc/orders/tls/tls.key
server:
  ssl:
    bundle: api
  port: 8443
~~~

Paths point to **least-privilege mounted files**, never keys committed to images/Git. **Do not assume every Boot version hot-reloads SSL bundles**: check release docs, and if unsupported, perform a graceful rollout/restart so listeners pick up new keys/certs; verify the live served cert afterward. When ingress terminates TLS, never try to "fix" the ingress cert by editing `server.ssl` on pods that do not terminate external TLS.

### 7.2. Outbound TLS: Verify Peers and Truststores

Java calls via `RestClient`, `WebClient`, or JDK `HttpClient` must verify **chains and hostnames** by default. For enterprise CAs, configure explicit **trust bundles**/SSLContexts or connector certificate bundles per policy; adding any new CA requires review and rotation planning. Never use:

~~~java
// ANTI-PATTERN — never ship to production:
// TrustManager trusting every certificate;
// HostnameVerifier returning true for all hostnames;
// WebClient / HttpClient configured with insecure TLS.
~~~

When hitting `SSLHandshakeException`, distinguish server certificates from **mTLS client certificates** via safe error logs, chains/SANs, key usage, trust anchors, clocks, SNI, and TLS negotiation. Log only **error categories, allowed service hostnames, request IDs, and cert fingerprints** if policy permits; never log private keys, PKCS12 passwords, full keystores, or bearer tokens.

**Outbound recovery verification:** run real handshakes against partner endpoints per route/region, execute synthetic read-only or sandbox calls, confirm p95/errors normalize, circuit breakers close, and queues drain. If cert errors caused mass timeouts, throttle retries before reopening so the freshly fixed cert is not slammed by a backlog storm.

## 8. Runbook C — Downstream Outages, Timeouts, or Mass Errors

### 8.1. Separate Broken Downstreams from Caller Bottlenecks

An order API may call Inventory, Payment, Fraud, and Shipping. Users see one `POST /v1/orders`; root causes can hide in any dependency. First map **which operations depend on which services**, whether valid fallbacks exist, and whether side effects might already have occurred unbeknownst to clients.

| Observed error | Inspect | What not to infer |
|---|---|---|
| DNS failure / unknown host | DNS resolvers, records, network policies, service discovery | Not an expired certificate |
| Connection refused/reset | Destination listeners, service endpoints, LBs, networks | If reset post-send, cannot assume request went unprocessed |
| Connect timeout | Networks/firewalls/routing/destination saturation | Does not prove the whole target service is "down" |
| Read/response timeout | Upstream latency, queues, databases, slow responses | **Cannot assume side effects rolled back** |
| `SSLHandshakeException` | Peer/client certs, chains, SANs, SNI, trust, clocks | Never disable TLS to work around |
| Downstream `429` | Provider/client quota hit | Stop spamming retries; obey budgets and policies |
| Downstream `503` | Provider temporarily unavailable | Never assume provider dropped the request |
| Downstream `400/403/404` | Request input/permissions/resource truly invalid | Never auto-retry as transient errors |
| Circuit breaker OPEN | Recent errors crossed threshold or manually isolated | Does not prove dependency is still down; needs half-open probes |

Compare **inbound request counts** against **outbound request counts**. If one request hits 3 downstreams and each layer retries 3 times, outages trigger **exponential traffic multiplication**. Never call 200 inbound RPS "light" if retries push outbound over 1,000 RPS.

### 8.2. Mitigation Steps

1. **Classify failures:** separate DNS/connect/TLS/read timeouts/HTTP 429/5xx/business 4xx via metrics and controlled request IDs; check dependency status pages/owning teams via authorized channels rather than relying solely on unverified rumors.
2. **Relieve downstream pressure:** cap concurrency, queue depths, and retries; tune/trip circuit breakers from telemetry, avoiding multiple uncoordinated retry layers.
3. **Categorize operations by safety:** public catalog GETs can serve bounded stale caches if contracted; `POST /payments` must never fail-open as `SUCCEEDED` without upstream confirmation.
4. **Keep operation state durable:** persist idempotency keys/outboxes/operation states on side-effecting calls; on ambiguous timeouts, reconcile via provider inquiry rather than retrying with a new key.
5. **Return accurate HTTP errors:** let clients distinguish temporary unavailability from bad auth/input, emitting `Retry-After` when grounded, leaking zero internals.
6. **Recover gradually:** allow bounded half-open probes, ramp concurrency/rates step by step, drain backlogs within budget, and verify business outcomes before closing.

**Halt automatic rollbacks** if older versions cannot parse new event/operation schemas or might replay charges. When failing over to provider B, check **whether idempotency is shared across providers**: normally each provider keeps its own ledger, so routing an already-timed-out logical payment to provider B can **double-charge**.

### 8.3. Use Fallbacks Only When Business Outcomes Stay Sound

| Endpoint and effect | Potentially valid fallback | Dangerous fallback |
|---|---|---|
| Public `GET /v1/catalog` | Stale cache ≤ SLA, attach freshness metadata if needed | Returning another tenant's catalog |
| Private `GET /v1/orders/{id}` | Primary/replica meeting RYW and auth | Serving cached order by URL without checking permissions |
| `GET /v1/shipping-rates` | Estimate clearly flagged "estimate" if contracted | Treating stale estimate as finalized payment |
| `POST /v1/payments` | Durable PENDING/202 + reconciliation | Returning `200 PAID` on gateway timeout or blindly trying provider B |
| `POST /v1/exports` | Bounded queue + `202` after durable enqueue | `202` when queue publish failed and no job exists |
| Auth/permission checks | Deny/fail closed per policy | Skipping auth or trusting indefinitely stale ACL caches |

Every fallback needs a **valid data source, bounded staleness, access control, reversibility, and observable counters**. A circuit breaker returning fallback `200`s can make availability SLOs look deceptively healthy; therefore also track **degraded mode ratio** and domain correctness.

### 8.4. Testing One Real Hop

Keep real tokens out of shell history. When checking authorized public or side-effect-free synthetic endpoints:

~~~bash
# DNS and routing only narrow scope; they do not prove business health.
nslookup inventory.example.internal

# Bounded HTTP probe on an endpoint without side effects.
curl --silent --show-error --connect-timeout 2 --max-time 5 \
  -o /dev/null -w '%{http_code} %{time_connect} %{time_appconnect} %{time_total}\n' \
  https://inventory.example.internal/health
~~~

When internal endpoints require mTLS/auth, use the **environment's secure credential mechanism**, never hardcoding keys/passwords in commands. Wrong-identity probes can get 401/403 **even when healthy**; a 200 on `/health` also does not prove inventory queries succeed. Run authorized, side-effect-free synthetic business requests in sandboxes when needed.

## 9. HTTP Contracts on Downstream Errors and Timeout/Retry Budgets

### 9.1. Define Statuses by Responding Layer Role

| HTTP code | REST/gateway meaning | Example |
|---|---|---|
| **400/422** | Caller request malformed or fails contract validation | Never auto-retry |
| **401/403** | Caller unauthenticated/unauthorized | Never hide policy errors behind 503 |
| **409/412** | Business conflict/optimistic precondition | Never treat as transient |
| **429** | Caller scope exceeded rate/quota | `Retry-After` within budget |
| **502 Bad Gateway** | Gateway/proxy received invalid upstream response | TLS/protocol error mapped by gateway policy |
| **503 Service Unavailable** | Service unavailable/shedding load/breaker OPEN | Bounded retry if safe |
| **504 Gateway Timeout** | Gateway/proxy timed out awaiting upstream response | Timeout may leave side effects ambiguous |
| **500** | Unexpected service error | Neutral public Problem Details, alert |

There is no single rigid mapping for every app: a gateway-acting REST API maps dependency faults to 502/503/504, whereas direct domain services may emit domain errors. **Document status and error-code policies in OpenAPI**, synchronized across gateway and app. Never return `200` with `{"error":"upstream_timeout"}`, confusing caches, retries, and monitoring.

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Retry-After: 5
Cache-Control: no-store
X-Request-Id: req-71f

{"type":"https://api.example.com/problems/dependency-unavailable",
 "title":"Service temporarily unavailable",
 "status":503,"code":"DEPENDENCY_UNAVAILABLE",
 "requestId":"req-71f"}
~~~

`requestId` aids log correlation, validated for length/characters or server-generated. Never expose private provider URLs, mTLS details, stack traces, secret payment references, raw JWTs, or SQL errors. For pre-MVC auth failures, Spring Security filters write responses outside `@RestControllerAdvice`; verify both entry points and gateways.

### 9.2. Timeouts Form an End-to-End Budget, Never Arbitrary Per-Hop Bumps

Suppose the client has a **4-second** deadline; the API needs budget for auth, DB, and writing the response. You cannot give every downstream `readTimeout=10s`, retry 3 times, and still meet 4 seconds.

~~~text
Client total deadline:             4.0 s
  Gateway / network overhead:      0.3 s
  Authentication / domain checks:  0.3 s
  Inventory upstream attempt:      1.5 s
  DB/commit + response reserve:    1.1 s
  Margin / jitter:                 0.8 s
----------------------------------------
Total budget:                      4.0 s
~~~

Numbers are **illustrative allocation examples**, not production defaults. Connect timeouts, TLS handshake timeouts, response timeouts, total request timeouts, and client deadlines **all differ**; depending on HTTP clients/frameworks, several timeouts exclude queue waits or DNS. Base timeouts on measured dependency p95/p99 and retry budgets rather than blindly raising limits, which pins connection pools longer.

### 9.3. Safe Retry Rules

~~~text
Retry when:
  - Failure is classified transient (connect/read timeout, 429/503/504
    per contract) AND operation is retry-safe or deduplicated.
  - Deadline remains, retry budget and concurrency capacity allow.
  - Delay = backoff + jitter, capped attempt count.

NEVER blindly retry when:
  - 401/403, 400/422 input/permission errors, 409 business conflicts.
  - Payment/order POSTs lacking idempotency/reconciliation.
  - Circuit is OPEN or overloaded downstream is shedding load.
  - Client canceled and no longer wants execution.
~~~

**Which layer retries?** If gateway, SDK, and app all retry independently, attempts multiply. Assign one **retry owner**, propagate deadlines/correlation IDs, and track `attempts_per_original_request`. Enable hedged GETs only when operations are safe, downstream headroom exists, and sensitive data/logs are not duplicated; never blindly hedge POSTs.

### 9.4. Idempotency with External Side Effects

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as Orders API
    participant D as DB + ledger
    participant P as Payment
    C->>A: POST /v1/orders + Idempotency-Key K
    A->>D: Commit order PENDING + outbox + K
    D-->>A: COMMIT
    A-->>C: 202 + operation URI
    A->>P: Charge with stable provider key P-K
    P--xA: Timeout; outcome unknown
    Note over A,P: Reconcile or retry with same P-K
    A->>P: Query status / idempotent retry
    P-->>A: CHARGED once
    A->>D: Commit PAID, idempotent outbox event
~~~

A `202 Accepted` only says the request was accepted for processing, **not that payment finished**. Operation state must be durable with an authorized query path. If a provider lacks idempotency/reconciliation, no internal ledger alone guarantees zero double charges; build business safeguards and explicit ambiguity handling. Under at-least-once queue/outbox delivery, consumers must be idempotent and tested with duplicate events.

## 10. Java/Spring: Outbound Timeouts, Circuit Breakers, and Public Errors

This example uses **Java 17+, Spring Boot 3.x/Spring WebFlux WebClient + Reactor Netty, and Resilience4j Reactor**. It applies to a Spring MVC service **calling WebClient asynchronously**, or Spring WebFlux; never call `.block()` on an event loop. Domain classes are illustrative; include imports/dependencies matching your Spring Boot version.

### 10.1. HTTP Client with Explicit Timeouts and TLS Enabled

~~~java
@Configuration
class InventoryHttpConfig {
    @Bean("inventoryClient")
    WebClient inventoryClient(WebClient.Builder builder) {
        HttpClient netty = HttpClient.create()
            .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 500)
            .responseTimeout(Duration.ofSeconds(2));

        return builder
            .baseUrl("https://inventory.example.internal")
            .clientConnector(new ReactorClientHttpConnector(netty))
            .build();
    }
}
~~~

`connect timeout=500ms` and `response timeout=2s` are examples; tune per network/region. Adding `Mono.timeout` downstream caps total logical call time, yet **does not cover all queue waits everywhere** when acquiring pooled connections, awaiting schedulers, or hitting unconfigured DNS timeouts. Test connect, handshake, response timeout, and client cancellation failures separately.

Netty must stay configured to **verify TLS peers**; never plug in `InsecureTrustManagerFactory` or disable hostname verification. For private CAs/mTLS, configure approved SSL bundles/trust managers; **never pass certificates/secrets in URI queries**. Cap HTTP client connection pools and pending acquisitions to dependency capacity so memory cannot grow unbounded.

### 10.2. Circuit Breaker Counts Only Appropriate Errors, Never Business 404s

~~~java
@Configuration
class InventoryResilienceConfig {
    @Bean
    CircuitBreakerRegistry inventoryCircuitBreakers() {
        CircuitBreakerConfig policy = CircuitBreakerConfig.custom()
            .slidingWindowSize(20)
            .minimumNumberOfCalls(10)
            .failureRateThreshold(50)
            .waitDurationInOpenState(Duration.ofSeconds(15))
            .permittedNumberOfCallsInHalfOpenState(3)
            .recordException(error ->
                error instanceof DependencyUnavailableException
                || error instanceof WebClientRequestException
                || error instanceof TimeoutException)
            .build();
        return CircuitBreakerRegistry.of(policy);
    }
}

@Component
class InventoryGateway {
    private final WebClient webClient;
    private final CircuitBreaker breaker;

    InventoryGateway(
        @Qualifier("inventoryClient") WebClient client,
        CircuitBreakerRegistry registry) {
        this.webClient = client;
        this.breaker = registry.circuitBreaker("inventory");
    }

    Mono<StockView> getStock(String sku) {
        return webClient.get()
            .uri("/v1/stocks/{sku}", sku)
            .retrieve()
            .onStatus(status -> status.value() == 404,
                response -> Mono.error(new StockNotFoundException()))
            .onStatus(HttpStatusCode::is5xxServerError,
                response -> Mono.error(new DependencyUnavailableException()))
            .bodyToMono(StockView.class)
            .timeout(Duration.ofMillis(2500))
            .transformDeferred(CircuitBreakerOperator.of(breaker));
    }
}
~~~

`DependencyUnavailableException`, `StockNotFoundException`, and `StockView` are application types; imports are omitted. Requires Spring/Reactor-compatible **resilience4j-reactor** and `reactor-netty-http` for custom Netty connectors per your approved BOM. `recordException` deliberately **excludes business 404s**, while 429/408, DNS/TLS, and wrapper exceptions need explicit classification per system. Never let circuit breakers count `IllegalArgumentException` or `403` as upstream failures, which lets bad client input trip breakers OPEN.

**Control ordering matters:** circuit breakers shed load based on health; bulkheads cap concurrency; timeouts cut slow calls; retries apply only to allowed failures/operations. If adding retries in Reactor, add a bounded **jitter/deadline** policy outside this snippet and track total attempts; **never write `retryWhen(Retry.max(Long.MAX_VALUE))`** or blindly retry payment POSTs. `CircuitBreakerOperator` fails fast with `CallNotPermittedException`, which should map safely to 503.

### 10.3. Public Problem Details Without Mirroring Provider Errors

~~~java
@RestControllerAdvice
class DependencyErrorAdvice {
    @ExceptionHandler({
        DependencyUnavailableException.class,
        CallNotPermittedException.class
    })
    ResponseEntity<ProblemDetail> unavailable() {
        ProblemDetail p = ProblemDetail.forStatus(
            HttpStatus.SERVICE_UNAVAILABLE);
        p.setTitle("Dependency temporarily unavailable");
        p.setProperty("code", "DEPENDENCY_UNAVAILABLE");
        return ResponseEntity.status(HttpStatus.SERVICE_UNAVAILABLE)
            .header(HttpHeaders.RETRY_AFTER, "5")
            .cacheControl(CacheControl.noStore())
            .body(p);
    }
}
~~~

This handles exceptions reaching the **Spring MVC error pipeline**. In reactive controllers, propagate exceptions cleanly with Reactor context/cleanup. `WebClientResponseException`, network timeouts, and security filters may need separate handlers; never assume `@RestControllerAdvice` covers ingress or Spring Security errors occurring before MVC.

**Never return raw provider error bodies**, certificate details, or SQL text to clients. Internal telemetry logs error category `DNS/TLS/CONNECT_TIMEOUT/RESPONSE_TIMEOUT/HTTP_5XX/BREAKER_OPEN`, route template, logical dependency name, and correlation ID—omitting outbound `Authorization`, credentials, PII bodies, and signed URLs. Clients see stable public error codes, while on-call engineers diagnose via access-controlled audits/traces.

### 10.4. When to Return HTTP 202 for Durable Work

When clients call `POST /v1/exports`, the app must durably persist the operation and enqueue/outbox **before returning `202`**. A controller calling `CompletableFuture.runAsync(...)` and immediately returning 202 **loses work when pods restart**. For payments, state machines must express `PENDING/UNKNOWN/SUCCEEDED/FAILED` per verified data, never turning a timeout into FAILED when the charge may have succeeded.

When a breaker is OPEN and **no valid fallback exists**, returning 503 fits; if durable enqueue succeeds, 202 with an operation URI can fit. Returning 202 when nothing was persisted/queued breaks the contract rather than mitigating failures.

## 11. Verifying Recovery: Technical, HTTP, and Business Checks

An incident closes only after **verifying from the caller's perspective**, not merely seeing pods Ready or a fresh cert generated.

### 11.1. Verification Criteria by Incident Type

| Type | Technical checks | Business checks |
|---|---|---|
| **Overload** | p95/p99, pools, queues, 5xx/timeouts, retry amplification back to baseline | Checkout/auth succeed, zero duplicates, 429 policies do not lock out normal traffic |
| **TLS** | External handshake verification across edges/regions; SAN/chain/dates/serial valid | Authenticated HTTPS login/API GETs work; outbound client mTLS calls provider sandbox |
| **Downstream** | Breakers CLOSED or stable half-open; latencies/errors/queues/fallbacks down | PENDING operations reconciled, zero double charges, order/item states accurate |

To prevent false greens, synthetic tests must use real **authorized routes and principals** with cleanable/reconcilable fixtures; `GET /health` cannot replace `POST /orders` and payment flows. If only one region recovered, never announce "full service recovery".

### 11.2. Backlog Recovery Must Be Budgeted

After a downstream outage, queues may hold thousands of operations. Snapping breaker/consumer concurrency straight from 0 to max immediately re-overloads the provider with 429s. Use a **controlled ramp-up** preserving idempotency and timeouts while watching oldest job age, throughput, reconciliation backlog, provider 429/503s, and connection saturation. Separate live traffic from replay/backlogs when priority rules require.

Never delete DLQs to "clean dashboards". Triage poison messages into bad input, incompatible versions, transient timeouts, or authorization failures; replay with deduplication and audits. If an event already caused side effects, operators must never rerun it under a fresh key/payment intent.

### 11.3. Rollback Does Not Undo Side Effects

Deploying an older app version reverts code, **not already-charged payments** or leaked private data. Before rolling back, check schema compatibility, event formats, idempotency ledgers, active jobs, and truststore/certificate versions. If an old cert expired or leaked, **never recover by rolling back to the old cert**. When dependencies fail, rolling back the app fixes nothing and can double traffic.

### 11.4. Concise Incident Update Template

~~~text
09:02 UTC | Detection: orders.create 503 errors spiking in region A.
09:05 UTC | Scope: 8% of requests, no leaks or duplicates seen in sample.
09:08 UTC | Suspected cause: inventory response timeouts, retry fan-out.
09:12 UTC | Mitigation: capped outbound concurrency + reduced retries.
09:18 UTC | Result: p95 2.4s -> 0.9s; 503s dropping, queue draining.
09:25 UTC | Verification: synthetic order + idempotent replay OK.
Next: keep watching backlog drain; root cause/provider timeline pending confirmation.
~~~

Timestamps, percentages, and measurements above are **purely illustrative**, not a real incident. Updates must separate **verified vs. unverified** facts, state next actions and rollback readiness, and avoid claiming root cause from mere correlation. Keep PII and credentials out of incident broadcasts.

## 12. Game Days and Testing Runbooks Before Incidents Hit

A runbook is useful only when responders can **execute it safely in sandbox/staging** and the system responds as documented. Never test by breaking production or pulling real certificates without change approvals and tested rollbacks.

### 12.1. Mandatory Drill Matrix

| Case | Fault injection or condition | Expectation to verify |
|---|---|---|
| G01 | Drive GET/search traffic to app limits | Caller `429` or capacity `503` with accurate Retry-After; checkout stays unstarved |
| G02 | DB pool near full, add pods | Avoids connection storms; on-call spots DB bottleneck |
| G03 | Thread pool saturates from slow downstream | Bulkhead/deadline rejects early, no unbounded queues |
| G04 | Gateway + app retry multiplier | Outbound attempts bounded, errors drop when retries lowered |
| G05 | Expired public cert on test ingress | External TLS check fails; runbook pinpoints exact leg |
| G06 | New cert stored yet ingress un-reloaded | Monitoring detects stale **served serial** |
| G07 | Wrong outbound CA/chain/SAN | Java handshake fails; never skips verification for fake success |
| G08 | Skewed node clock in lab | Correctly diagnoses `Not Before/Not After` instead of rotating blindly |
| G09 | Dependency returns 503 for 5 minutes | Breaker opens per policy; API avoids hanging all workers |
| G10 | Dependency returns valid 404 | Never counted as transient failure or opens breaker |
| G11 | Provider charges then drops response | Zero double charges; stable provider key, reconciliation works |
| G12 | Worker restarts mid-PENDING job | Operation/outbox recovers without duplicate events/side effects |
| G13 | Dependency recovers with huge backlog | Bounded ramp-up avoids fresh retry storm |
| G14 | User B GETs Tenant A order while cached | Still 403/404 per policy; zero private cache leaks |
| G15 | Cert rotation while long connections live | New connections get new cert without mass SLO-breaking drops |
| G16 | App rollback mid-outbox processing | Zero lost jobs, zero duplicate side effects, compatible schemas |

### 12.2. Spring MVC Unit/Integration Test: Overload Must Return 503

Assuming the service uses `OperationOverloadedException` and `OverloadErrorAdvice` from Section 4:

~~~java
@WebMvcTest(ReportController.class)
@Import({OverloadErrorAdvice.class, ApiSecurityConfig.class})
class OverloadContractTest {
    @Autowired MockMvc mvc;
    @MockitoBean ReportQueryService reports;
    @MockitoBean JwtDecoder jwtDecoder; // If required by security config

    @Test
    void overloadedReportReturns503WithoutLeakingDetails()
            throws Exception {
        when(reports.query(any(), any()))
            .thenThrow(new OperationOverloadedException());

        mvc.perform(get("/v1/reports")
                .with(jwt().authorities(
                    new SimpleGrantedAuthority("SCOPE_reports.read"))))
            .andExpect(status().isServiceUnavailable())
            .andExpect(header().string("Retry-After", "3"))
            .andExpect(jsonPath("$.code").value("SERVICE_OVERLOADED"))
            .andExpect(content().string(not(
                containsString("secret"))));
    }

    @Test
    void anonymousRequestDoesNotBypassSecurityUnderLoad()
            throws Exception {
        mvc.perform(get("/v1/reports"))
            .andExpect(status().isUnauthorized());
        verifyNoInteractions(reports);
    }
}
~~~

`ReportController`, `ApiSecurityConfig`, routes, and fixtures are **illustrative components** to match your real app; add JUnit, Mockito, Spring MVC/Security Test, and Hamcrest imports. `jwt()` mocks a principal **without verifying real signatures/issuers/audiences**. This test verifies 503/error schemas on rejection and preserved 401 behavior; it does not prove the semaphore holds under 100 concurrent requests. Pair with direct service concurrency tests using barriers or load tests.

### 12.3. Java TLS Client Checks Must Target a Real TLS Test Endpoint

Spin up an isolated test server with an expired/hostname-mismatched/self-signed-CA cert **only in test environments**, connect the Java HTTP client over TLS, and assert handshakes fail against a production-like truststore. Swap in a valid cert with matching trust chain and SAN, and assert success. **Never** treat a unit test throwing a mocked `SSLHandshakeException` as proof of real TLS verification.

In Kubernetes staging with cert-manager, rehearse rotation using a test CA and approved issuer flow, confirming Secrets/Ingresses update and the **externally served certificate** changes. Never copy production private keys into fixtures. Run synthetic TLS probes across platforms/JDK versions used by clients.

### 12.4. Mocking Downstreams for Timeouts and Circuit States

In integration tests, use an HTTP stub server or network fault proxy to:

1. Return `503`/`429` with varied delays and `Retry-After`; assert clients **never retry infinitely** and breakers classify errors accurately.
2. Trigger connect timeouts, read timeouts, DNS failures, or TLS handshake failures; assert safe public error codes and zero logged tokens.
3. Return business `404`s; assert breakers ignore them per policy.
4. Transition from failures to successes; confirm half-open permits only **bounded probes** before closing cleanly.
5. On POST, have the provider **commit side effects then cut the response**, retry with the same key, and assert **actual charges equal one**, not merely HTTP call counts.

**Place a barrier post-commit before dropping the response**, instead of using `Thread.sleep` and assuming work committed. For network faults, `MockMvc` uses no TCP sockets; run Spring Boot on a random port behind a fault-injection proxy. Set test/proxy/container timeouts and cleanups so chaos tests never hang CI.

### 12.5. Observing Runbooks with Metrics and Alerts

| Metric/alert | Why it matters |
|---|---|
| `http.server.requests` by method, route template, status class | Surfaces user errors without exploding order-ID cardinality |
| `jvm.threads.*`, `hikaricp.connections.*`, queue depth/age | Pinpoints bottlenecks and backpressure |
| Outbound dependency latency/error/timeout categories | Separates connect/read/TLS/quota/provider 5xx |
| Circuit state/open/half-open and bulkhead rejections | Shows degraded modes clearly |
| TLS certificate expiry (served cert), renewal errors | Warns pre-expiry and catches failed reloads |
| Idempotency replays/mismatches, duplicate business intents | Verifies retry/checkout safety |
| Backlog age/reconciliation pending, DLQ counts | Tracks post-outage drain |
| Trace exporter/collector health, dropped spans | Flags missing evidence; never derive rates from sampled traces |

Never put raw `orderId`, `userId`, tokens, URLs with queries, certificate private keys, or SQL bind values into metric labels. Sampled traces can miss failing requests; **SLO error counts must come from unsampled metrics**. Alerts need severity, owners, runbook links, triage criteria, and safe rollback/containment paths.

## 13. On-Call Exercise and Production Checklist

### 13.1. Comprehensive Exercise

**Scenario:** 10:00 UTC, `POST /v1/orders` p99 climbs from 400 ms to 7 seconds. Dashboards show rising outbound `payment` timeouts, Tomcat busy threads at 98%, and some pods NotReady. An engineer notices `api.example.com`'s leaf cert has 50 days left, yet `payment.example.net` is serving an expired cert. Mobile clients retry POST three times with **different idempotency keys**.

Propose:

1. Probable causes, isolated TLS leg checks, and how they drove overload.
2. Three **reversible** mitigation steps in priority order plus actions strictly forbidden.
3. HTTP contracts for new requests while payment is down, and handling orders in uncertain states.
4. Verification steps via synthetic tests/metrics preventing duplicate payments and security gaps.
5. Preventive actions post-incident, including certificate alerts and retry policies.

### 13.2. Reference Solution

**Diagnosis:** a valid public orders cert **never rules out outbound TLS failures**. Inspect `payment.example.net` with proper SNI/trust chains, check credential-free handshake logs, and compare connect/read timeout metrics. Thread-pool exhaustion may be a **symptom of retries/outbound blocking**, not merely too few pods. Audit pod readiness logic, Hikari pools, and outbound attempt ratios before scaling.

**Mitigation:** (1) lower retries, cap outbound concurrency, isolate backlogs; (2) open the payment circuit breaker per policy, returning pending/503 rather than pinning servlet threads forever; (3) coordinate with provider/PKI to replace the right peer cert, verify truststores, and validate reloads/rollouts. Never enable trust-all TLS, disable auth, report timed-out payments `PAID`, wipe operations/outboxes, or blindly scale pods multiplying outbound connections.

**Contracts:** where durable operations are supported, `202 Accepted` + `Location: /v1/operations/{id}` works **only after committing the operation/outbox**. If unable to persist, return neutral `503` + `Retry-After` when grounded. Requests that reached the provider pre-timeout must **reconcile via stable payment attempt/provider keys**. Because mobile generated fresh keys per retry, request-level idempotency alone falls short: add business uniqueness/checkout-state guards and audit existing charges.

**Verification:** JVM and external probes confirm SAN/chain/dates, breaker closes smoothly from half-open, p99/5xx/pools drop, backlogs drain within budget; sandbox payments charge **once per logical intent**; cross-tenant callers still get 404/403. Run synthetic checkouts with idempotency replays, not merely health GETs.

**Prevention:** cert expiry alerts on both public ingress **and outbound/mTLS**, rehearsed auto-renewals, timeout/budget/resilience4j reviews, designated upstream retry owners, per-route quotas, operation ledgers/provider idempotency, non-looping readiness, runbooks, and game-day drills.

### 13.3. Final Checklist

- [ ] Runbooks document owner, trigger, severity, scope, execution authority, **stop/rollback conditions**, and comms paths.
- [ ] First steps confirm env/context, error/latency/saturation dashboards, and dependency traces without leaking PII.
- [ ] Overload: separates CPU/DB/downstream/ingress; enforces 429/503 contracts, admission/bulkheads, retry budgets, capacity plans.
- [ ] Never blindly scales API pods when DB/downstream is bottlenecked; monitors HPA, readiness, and queues.
- [ ] TLS: separates inbound/outbound/mTLS; checks served cert/chain/SAN/issuer/dates/clock/SNI; zero trust-all.
- [ ] Rotation: updates right endpoints, verifies reloads, probes externally; rollbacks use only still-valid, uncompromised certs.
- [ ] Downstream outages: classifies DNS/connect/handshake/read timeouts/429/5xx; fallbacks enforce freshness and permissions.
- [ ] Payment/POST retries enforce idempotency + ledger/outbox/provider keys; timeouts **never** imply rollback.
- [ ] `202` emitted only after durable acceptance; `503/504` reflect unavailability/timeouts with neutral RFC 9457 bodies.
- [ ] End-to-end timeout budgets, circuit breakers/bulkheads/queue caps, jitter, and retry ceilings active.
- [ ] Post-recovery re-measures p95/p99, business outcomes, breakers, backlogs, and auth/tenant checks—beyond health endpoints.
- [ ] Game-day tests cover overload, expired certs, TLS handshakes, downstream timeouts, post-commit response loss, and rollbacks.
- [ ] Logs/metrics/traces exclude credentials, private keys, raw bodies/PII; role-scoped access for responders.
- [ ] Post-incident reports record timeline/impact, verified root causes, owned corrective actions, and doc updates.

**References:** [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110), [RFC 9457 — Problem Details](https://www.rfc-editor.org/rfc/rfc9457), [RFC 6585 — 429 Too Many Requests](https://www.rfc-editor.org/rfc/rfc6585), [Spring Boot — Production-ready Features](https://docs.spring.io/spring-boot/reference/actuator/index.html), [Spring Boot — SSL](https://docs.spring.io/spring-boot/reference/features/ssl.html), [Kubernetes — Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/), [cert-manager — Certificate Resources](https://cert-manager.io/docs/usage/certificate/), [Resilience4j](https://resilience4j.readme.io/), [OpenTelemetry — Observability](https://opentelemetry.io/docs/).

**Conclusion:** Good runbooks not only bring a REST API back fast—they preserve **HTTP semantics, TLS trust, authorization, idempotency, and business consistency**. Under overload, shed pressure by priority; with certificates, isolate the exact leg and rotate safely; during downstream outages, keep timeouts/retries within budget and reconcile side effects. Always close with caller-perspective verification, gated rollbacks, and regular drills.
