# Writing an Operational Runbook for an HTTP Request HMAC Authentication System

## 1. Project Assignment and Target Outcomes

In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, integrating clients sign HTTP requests using **HMAC** with a shared secret. The backend or gateway verifies the signature against a **canonical request** per contract: HTTP method, URI/query, signed headers, and body or body digest. The system must prevent replay via timestamp/nonce, manage key rotation, test proxies/gateways, and clearly separate **authentication** from **authorization**.

Getting a Java verifier working in development **is not enough for operations**. On a Monday morning when `401`s jump tenfold, the nonce store times out, one region still accepts a revoked secret, or a gateway deploy alters URI rewriting, on-call responders must know **what to inspect, what to do first, what must never be done, who approves actions, and when service can safely reopen**.

The **Writing an operational runbook** exercise in the **Hands-On Project** chapter tasks you with building a **drill-ready runbook** for an HMAC authentication system. This is not merely an architecture overview: learners must produce procedures with explicit triggers, execution steps, decision points, verification criteria, and escalation paths.

**Expected deliverable:** a runbook document for on-call/SRE/Security/API owners, complete with operational conditions, incident response guides, drill evidence, and a test matrix. The material below provides a simulated system, document templates, practice scenarios, and acceptance criteria so learners can build their own complete runbook.

After this project, you will be able to:

- State the **scope, owners, trust boundaries, dependencies, SLOs, and blast radius** of an HMAC service.
- Write daily health checklists, pre/post-deployment checklists, and post-incident recovery procedures.
- Author runbook branches for **signature mismatch, replay spike, nonce store outage, clock skew, key rotation/compromise, gateway rewrite, and authorization denial**.
- Distinguish `401`/`403`/`503` to avoid misdiagnosing the failing layer.
- Provide commands and procedures **containing no secrets**, with clear approval gates and safe stop points.
- Design dashboards, alerts, audit evidence, and authorized failure-injection drills.
- Prove the system **fails closed** rather than "fixing" incidents by disabling MAC or nonce checks.

## 2. Lab Scope: A Simulated HMAC API

Suppose the `orders-integration` system exposes two endpoints:

| Endpoint | Behavior | Required Authority |
| --- | --- | --- |
| `POST /integrations/orders` | Creates an order, has side effects | `ORDER_CREATE` |
| `GET /integrations/orders/{id}` | Reads tenant-owned order status | `ORDER_READ` and ownership check |

Two clients use independent credentials:

| Registered Client | Tenant | Permissions | Example Key Versions |
| --- | --- | --- | --- |
| `partner-reporting` | `tenant-a` | `ORDER_READ` | `reporting-2026a` RETIRING, `reporting-2026b` ACTIVE |
| `partner-fulfillment` | `tenant-b` | `ORDER_READ`, `ORDER_CREATE` | `fulfillment-2026a` RETIRING, `fulfillment-2026b` ACTIVE |

**Lesson assumptions:**

- Traffic traverses TLS and an organization-controlled API gateway.
- **The Spring Security backend verifies HMAC** over the request-target it receives. Here the gateway **does not rewrite signed paths/queries** on HMAC routes; if real infrastructure requires rewrites, update the trust boundary or verify prior to rewrite under a dedicated ADR/version—**never blindly trust Internet-supplied `X-Original-URI` headers**.
- Spring MVC can use `OncePerRequestFilter`/`AuthenticationProvider`; WebFlux uses `AuthenticationWebFilter`/`ReactiveAuthenticationManager`.
- The credential registry maps **key ID → secret reference, algorithm, client, tenant, status, and validity window**.
- Actual secrets reside in a secret manager; the nonce store performs atomic claims with consistency spanning all ingresses; authorization policy lives on the server.
- This exercise **never** uses production keys, sends mutating requests to live systems, or alters organizational production configs.

### 2.1. Dependency Diagram

```mermaid
flowchart LR
    C["Partner HMAC client"] --> G["TLS / API Gateway\nsanitize + routing"]
    G --> V["Spring HMAC Authentication"]
    V --> R["Trusted key registry"]
    R --> S["Secret manager / key provider"]
    V --> N["Shared atomic nonce store"]
    V --> A["Spring Authorization\nprincipal + tenant + authorities"]
    A --> B["Orders service / idempotency ledger"]
    V -. "audit / metrics" .-> O["Monitoring, log, on-call"]
    N -. "health / error" .-> O
    R -. "revocation / policy version" .-> O
```

**Core operational lesson:** runbooks must cover the entire path from client signer to business side effects. A `MAC_MISMATCH` dashboard does not tell you whether transactions duplicated; a `403` does not prove the signer is broken.

## 3. Locking Down the Signing Contract as a Runbook Baseline

For consistent drills, use an **illustrative `HMAC-REQ-V1` profile** for `POST /integrations/orders`:

| Field | Contract in This Article | Security Checks |
| --- | --- | --- |
| `X-Hmac-Version` | `hmac-req-v1`, exact one | Parser must match domain prefix `HMAC-REQ-V1` |
| `X-Key-Id` | Single ASCII key version ID | Registry resolves exact one key |
| `X-Timestamp` | UTC ISO-8601, second precision | Server clock ±5 minutes **assumed** |
| `X-Nonce` | Random, client-scoped uniqueness | Inside MAC and atomic nonce claim |
| `Content-Type` | `application/json` | Signed |
| `X-Content-SHA256` | SHA-256 of **raw body bytes**, lowercase hex | Compare digest against actual bytes |
| `Idempotency-Key` | Opaque operation ID for POST | Signed, used for business deduplication |
| `X-Signature` | Standard Base64 of 32-byte HMAC-SHA-256 | Output only; excluded from MAC input |

Illustrative canonical text uses UTF-8, **LF `0x0A`** between lines, and no trailing LF:

```text
HMAC-REQ-V1
POST
/integrations/orders
content-type:application/json
idempotency-key:operation-17
x-content-sha256:<64-hex-of-exact-body>
x-key-id:fulfillment-2026b
x-nonce:<signed-nonce>
x-timestamp:2026-11-28T03:15:00Z
```

Values in angle brackets are **placeholders**, not computed vectors. Real protocols must also specify path/query encoding, duplicate headers/OWS, body size limits, how empty GET bodies are signed, malformed signatures, and version compatibility. **Runbooks must link to the reviewed spec and golden vectors**, never guessing canonicalization from post-gateway requests.

For GET, the team must author a dedicated fixture with its method/path/query and header/body rules; never blindly reuse POST canonicalization across every method.

### 3.1. Actions the Runbook Must Strictly Forbid

1. Disabling signature, timestamp, nonce, or key-status checks to "save the SLA".
2. Trying other secrets or canonical versions sequentially until one matches when the declared key's MAC fails.
3. Trusting caller-supplied `X-Client-Id`, `X-Tenant-Id`, or `X-Verified-Client` headers as an authenticated principal.
4. Expanding the freshness window indefinitely or wiping the nonce store to resolve `401`s.
5. Printing shared secrets, raw `X-Signature`, sensitive raw bodies/queries, or expected MACs into tickets or metrics.
6. Continuing to accept a `REVOKED` key simply because its secret remains cached.
7. Treating a valid HMAC signature as blanket permission to invoke any endpoint or tenant.

Forbidden actions belong inside every incident branch because restoration pressure frequently tempts responders into unsafe "quick fixes".

## 4. Project Deliverables

Learners should assemble a documentation set, optionally centered on **one primary Markdown runbook** with supporting links:

| Component | Minimum Contents | Verification Method |
| --- | --- | --- |
| Primary runbook | Owners, scope, dependencies, symptoms, triage, containment, recovery, escalation | Someone else can execute drills from it |
| HMAC contract | Spec version, signed bytes, key/nonce/time rules, error semantics | Golden vectors and negative tests |
| Dashboard/alert catalog | Metrics, PromQL or equivalent queries, thresholds, sources/owners | Alerts tested against real data |
| Key rotation procedure | Planned/emergency flows, overlap/cutoff, propagation, rollback limits | Valid old MAC fails after cutoff |
| Replay incident procedure | Atomic nonces, TTL, multi-instance behavior, idempotency | Zero double side effects |
| Gateway troubleshooting | Request-target, signed headers/body, trusted ingress | E2E through proxy |
| Incident evidence template | Timeline, verified impact, audit refs, approvals | Zero leaked credentials |
| Exercise report | Test cases, expected/actual, time-to-diagnose, action items | Peer-reviewed results |

Suggested artifact filenames for the **practice project** are `runbook-hmac-auth.md`, `hmac-alert-catalog.md`, and `exercise-report.md`; these are **example filenames learners may create in their own project**, not instructions to modify other module files.

## 5. Writing Runbooks That Work Under Incident Stress

An operational runbook differs from knowledge articles by enabling **someone who did not write the service** to act safely under pressure.

Every procedure should specify:

- **Trigger:** what alert or symptom opens this procedure?
- **Scope and impact:** which routes, regions, clients, and business side effects are at risk?
- **Prerequisites:** access to dashboards, audits, configs, incident channels, and execution environments.
- **Diagnostic signals:** what evidence separates `401`, `403`, and dependency outages?
- **Read-only checks first:** metrics, trace metadata, policy versions, health checks, redacted logs.
- **Decision points:** if A do X, if B do Y, and when to stop?
- **Containment:** throttling sensitive traffic and preserving protection without bypasses.
- **Recovery:** technical and business preconditions required before reopening.
- **Verification:** both positive and negative probes; never rely solely on dashboards returning to green.
- **Rollback/escalation:** who approves, and which decisions are irreversible?
- **Evidence to preserve:** UTC timestamps, request correlation IDs, deploy/policy revisions, and side-effect audits.

**Gate dangerous actions behind checks and approvals.** Responders must never encounter cache-wipe or key-re-enable commands right at the top of a page without context.

## 6. Runbook Cover Page: Owners, Environment, and Action Authority

Header template for the learner to complete:

```markdown
# RUNBOOK: HMAC HTTP Request Authentication

Runbook ID: OPS-HMAC-001
Status: Draft / Approved / Retired
Last reviewed (UTC): <date>
Service: orders-integration
Environment: <staging/production>
Auth contract: <HMAC-REQ-V1 + spec revision>
Canonical verify boundary: backend, no signed-path rewrite

Service owner: <role/on-call group>
Security owner: <role/security escalation>
Gateway owner: <role/edge on-call>
Credential owner: <role/key management>
Business owner: <role/orders/finance>

Dashboards: <approved internal reference>
Logs/audit: <restricted internal reference>
Runbook for key rotation: <section/link>
Runbook for replay incident: <section/link>
Escalation: <approved paging policy>
Change/incident records: <system reference>

Allowed without approval:
- Read monitoring, metrics, redacted logs, config versions
- Execute test-only non-mutating probes in staging

Requires change/incident approval:
- Revoke key; change allowlist, cutoff or gateway routing
- Pause sensitive routes; restart/restore nonce-store topology
- Change clock policy or rollback a security-affecting release

Never permitted as an emergency shortcut:
- Skip HMAC / replay check / authorization
- Accept revoked key or any MAC when secret provider is down
- Expose secret/signature/PII in chat, logs or tickets
```

Fill bracketed placeholders with real internal systems/roles **prior to approval**. Never put unpublished personal phone numbers or emails into public docs. Escalation routes should target maintained on-call rotations rather than single individuals who may move teams.

## 7. Operational Responsibility Matrix

| Role | Authority / Responsibility | Must Never Do Alone |
| --- | --- | --- |
| On-call SRE | Triaging, health checks, approved technical rollbacks, recovery coordination | Disable auth to protect SLO |
| Security incident lead | Compromise triage, containment, revocation approval | Alter business side effects without reconciliation |
| API/Spring owner | Diagnose canonicalizer/filter/provider bugs, ship fixes | Distribute raw secrets broadly |
| Gateway owner | Inspect rewrites, TLS termination, forwarding, rate limits | Trust Internet-supplied forwarded identity |
| Credential owner | Provision/rotate/revoke per policy, vault audits | Paste secrets into tickets or CI logs |
| Client/partner owner | Fix signers, sync clocks/retries, check key versions | Unconditionally fall back to legacy auth |
| Business owner | Reconcile orders/transactions and idempotency | Delete ledger entries to hide duplicates |

Real incident workflows must clarify **who serves as incident commander** when multiple teams engage. "SRE handles it" is insufficient when thousands of orders, fraud, or breach notifications may be involved.

## 8. Operational Goals and Illustrative SLOs

Define what is measured before picking alert thresholds:

| Metric | Definition | Illustrative Drill Target |
| --- | --- | --- |
| Authentication availability | Fraction of valid attempts processed per contract while dependencies are healthy | `≥ 99.9%` over SLO period |
| Verification latency | From credential parse through HMAC + freshness claim completion | p95 `< 100 ms` in staging lab |
| Dependency health | Key registry / nonce store serving requests | Zero sustained errors |
| Replay safety | Count of repeated nonces **accepted** violating policy | **0** |
| Revocation safety | Count of `REVOKED` keys still accepted | **0** |
| Authorization safety | Count of out-of-scope / cross-tenant accesses permitted | **0** |
| Audit coverage | Fraction of failures carrying proper reason enums and correlation | Per organizational observability standard |

Figures like 99.9% and 100 ms are **examples only**, not rigid universal mandates. Separate **valid** requests from attacker traffic sending bad MACs: attack-driven `401`s do not automatically mean authentication availability dropped. Measured SLOs require data sources able to distinguish traffic classes and understand their blind spots.

Never set a target of "every request returns `200`": a `401` blocking replay or `403` blocking cross-tenant access is the system working safely.

## 9. Minimum On-Call Dashboard

```mermaid
flowchart TD
    A["HMAC on-call dashboard"] --> B["Auth outcomes\nsuccess / failure / error"]
    A --> C["Reason codes\nMAC, timestamp, nonce, key"]
    A --> D["Dependency\nkey registry, nonce store"]
    A --> E["Latency\np95/p99 by route"]
    A --> F["Deployment/policy\nrevision + region"]
    A --> G["Business effects\norders + idempotency"]
```

Example metric names:

| Metric | Recommended Labels | What It Investigates |
| --- | --- | --- |
| `hmac_auth_attempts_total` | `service,environment,route,outcome` | Total attempts and outcome ratios |
| `hmac_auth_failures_total` | `service,reason,route` | `mac_mismatch`, `nonce_replay`, `timestamp_invalid`, `key_unusable` |
| `hmac_nonce_claims_total` | `service,result` | `claimed/replayed/error` |
| `hmac_auth_dependency_errors_total` | `service,dependency` | Are key/secret providers or nonce stores failing? |
| `hmac_auth_verification_seconds_bucket` | `service,route,le` | p95/p99 authentication latency |
| `http_server_requests_seconds_count` | `service,route,status` if supported | Server statuses outside the HMAC layer |
| `orders_created_total` | `service,route` | Business side effects |

**Never use high-cardinality values or credentials as metric labels.** Raw `X-Key-Id`, nonce, signature, request ID, trace ID, arbitrary client ID, and full URI/query do not belong in Prometheus labels. Use `route template`, reason enums, contract versions, and finite environments. To isolate a specific client, query **access-controlled audits** and trust only post-MAC verified client references.

### 9.1. Authentication Failure Rate with Minimum Sample Floor

```promql
(
  (
    sum by (service, environment) (
      rate(hmac_auth_attempts_total{
        environment="prod", outcome="failure"
      }[5m])
    )
    /
    clamp_min(
      sum by (service, environment) (
        rate(hmac_auth_attempts_total{environment="prod"}[5m])
      ), 0.001
    )
  ) > 0.05
)
and on(service, environment)
(
  sum by (service, environment) (
    increase(hmac_auth_attempts_total{environment="prod"}[5m])
  ) > 100
)
```

This example flags services exceeding a `5%` failure ratio with more than `100` attempts over 5 minutes. Tune to your baseline, traffic scale, and client mix; at low traffic, one bad request could spike the ratio to `100%` without signaling a broad outage.

### 9.2. Nonce Store Errors and Replay Spikes

```promql
sum by (service, environment) (
  rate(hmac_auth_dependency_errors_total{
    environment="prod",
    dependency="nonce_store"
  }[5m])
)
```

```promql
sum by (service, environment) (
  rate(hmac_auth_failures_total{
    environment="prod",
    reason="nonce_replay"
  }[5m])
)
```

Rising replay failures may reflect an **SDK retrying exact requests** while the nonce guard works properly. Conversely, zero replay failures **does not prove** replays are blocked; a disabled guard emits zero failures too. Run active probes and monitor `auth.success`, nonce claims, and side effects.

### 9.3. Missing Data Is an Alertable State

Configure alerts for down exporters/scrape targets, disappearing series/regions, and stalled audit pipelines. Never treat an "all-zeros dashboard" as proof of health when telemetry stopped arriving.

## 10. Periodic On-Call Shift Checklist

Start-of-shift sequence (read-only unless explicitly approved):

1. **Verify telemetry** arrives from every region/instance; check scrape and audit lag.
2. **Inspect auth outcomes** by route, active protocol version, and deploy revision; compare against same-hour/same-day baselines.
3. **Compare failure reasons:** `mac_mismatch`, `timestamp_invalid`, `nonce_replay`, `key_unusable`, dependency errors.
4. **Inspect the nonce store:** atomic op health, latency, evictions, failover events, and storage saturation.
5. **Inspect key registry/secret provider:** availability, policy versions, revoked-key probes, upcoming credential expirations.
6. **Confirm clock sync** across nodes; clock drift causes false `401`s or shifts freshness bounds.
7. **Review gateway changes:** route rewrites, forwarding, HTTP protocol changes, signed header preservation.
8. **Check business signals:** order error rates, idempotency conflicts, duplicate order effects.
9. **Record handoff:** UTC timestamps, anomalies, incident/change IDs, pending reviews.

If a revoked key is still accepted or a replay succeeds, **never declare the service healthy** even when latency and `2xx` look normal. Treat it as a security control failure and escalate per risk level.

## 11. Quick Triage Routing Table

| Symptom | First Diagnostic Split | Runbook Branch |
| --- | --- | --- |
| `401` spike after SDK release | Reason `mac_mismatch` vs. `timestamp_invalid`/`nonce_replay`? | `12`, `13`, or `15` |
| `401` spike after gateway deploy | Were signed URI/headers/body rewritten? | `16` |
| `401` on old key at cutoff | Is old key actually `RETIRING` or `REVOKED`? | `17` |
| `403` spike while auth success steady | Does client hold authority and matching tenant? | `18` |
| `503`/`5xx` on nonce store fault | Are all requests failing closed? | `14` |
| Rapid `401` replay rise | Any auth successes with duplicate nonces or duplicate side effects? | `13` |
| One region accepts revoked key | Cache/policy revision and ingress path? | `17` + incident escalation |
| Signature mismatch only via proxy | Did boundary canonicalization change? | `16` |
| Suspected shared secret leak | Which key, permissions, and blast radius? | `17` emergency |

**Priority order:** verify security posture and business side effects before trying to flatten error graphs. A policy-compliant `401`/`403` may be actively protecting the platform from abuse.

## 12. Procedure A — Signature Mismatch or Sudden `401` Spike

**Trigger:** `mac_mismatch` spikes after an SDK, gateway, server, or key rotation change; partners report valid requests failing `401`.

### 12.1. Read-Only Triage

1. Check error ratios against baseline by **route template**, region, and deploy revision; never attribute to a client solely from self-declared `X-Key-Id`.
2. Confirm `401` originates from **HMAC credential validation** rather than the HTTP parser, expired timestamps, or replay.
3. In a **test environment**, send a request with an `ACTIVE` test key, fresh timestamp/nonce, and golden vector to verify signer and verifier produce identical canonical bytes.
4. Inspect `X-Hmac-Version`, `X-Key-Id`, and signature encoding; confirm the key version is active and free of duplicate headers.
5. Inspect raw URI/query, percent-encoding, query ordering, signed `Content-Type`, and body SHA-256 before/after the gateway.
6. Compare policy/secret provider revisions; never paste raw secrets into tickets.
7. Check whether SDK retries re-serialize the body or alter bytes relative to what was signed.

### 12.2. Decision and Containment

| If | Action |
| --- | --- |
| Only one client deployed a broken signer | Pause client rollout, have them fix signer against test vectors |
| Gateway altered the signed representation | Halt rollout / roll back approved gateway change or fix trust boundary |
| Key version has not propagated in registry | Verify activation/cutoff and safely sync policy |
| Brute-force traffic with unknown keys | Rate-limit at edge policy; never reveal key existence |
| Bad MAC due to genuinely tampered requests | Keep rejecting; investigate source and signed fields |

**Never try all old keys**, never remove URI/body from MAC, and never widen the timestamp window to hide `mac_mismatch`. Permitting an approved client-side signer rollback before cutoff when a legacy key remains valid is completely different from the backend auto-falling back on every bad MAC.

### 12.3. Recovery Criteria

Close the incident only when positive tests with the target key/suite pass, tampered requests keep returning `401`, authorized requests reach the right controller, audit reasons reflect exact failures, and anomalous side effects stop.

## 13. Procedure B — Replay Spike and Suspected Duplicate Side Effects

**Trigger:** `nonce_replay` surges; two authenticated attempts share one nonce reference; or business logic creates two orders for one intent.

### 13.1. Ask Four Distinct Questions

| Question | Meaning |
| --- | --- |
| Are attempts repeating? | Client/attacker/gateway resending one message multiple times |
| Are replays blocked? | `NONCE_REPLAY` emitted and controller never runs |
| Did a replay get accepted? | Two attempts with the same nonce passed auth + claim violating invariant |
| Did business effects duplicate? | Two commits, outbox events, or downstream calls occurred |

Rising replay `401`s can mean the defense is **blocking properly**. Conversely, two duplicate orders do not automatically prove a nonce-store failure: a client can sign two new requests with fresh nonces for the same business intent, which requires idempotency.

### 13.2. Triage and Containment

1. Preserve audits and timelines using **UTC server receipt time**.
2. Inspect `claimAtomically` outcomes by verified client and nonce reference; never log raw nonces into metrics.
3. Check for **check-then-set** races or pod-local caches; check multi-region replication/failover.
4. Compare marker TTL against the timestamp acceptance window. Under `abs(now - signedTs) <= skew`, markers must outlive when the signed timestamp **stops being valid**; a fixed TTL from first claim must typically cover roughly `2 × skew + margin` when an early request arrives.
5. Audit SDK/gateway retry policies: exact previously signed requests may be retried on timeouts.
6. Check whether key rotation accidentally scoped replay by `keyId` instead of verified client.
7. Reconcile business idempotency ledgers, DB commits, outbox records, and downstream jobs.

If a replay **was accepted** or sensitive side effects duplicated, escalate as a security/business incident and consider selectively throttling affected routes. **Never wipe all nonce records.** Never disable nonce checks to cut `401`s.

### 13.3. Recovery and Evidence

Run sequential and concurrent identical signed requests across at least two instances; **at most one atomic nonce claim succeeds**, yielding at most one side effect per contract. Retries carrying a fresh nonce and the same `Idempotency-Key` must authenticate cleanly without duplicating business work. If a multi-region setup lacks global consistency, fix routing/claim architecture or restrict ingress until safety is restored.

## 14. Procedure C — Nonce Store, Key Registry, or Secret Provider Unavailable

**Trigger:** `hmac_auth_dependency_errors_total` spikes, key/nonce store timeouts occur, or HMAC endpoints return elevated `503`s.

### 14.1. Immediate Checks

1. Confirm a real outage versus dropped metrics; compare regions and network/DNS/TLS/permission errors.
2. Verify the **security decision**: are requests whose freshness or secret cannot be verified **blocked before side effects**?
3. Check dependency client libraries for unbounded retries, thread exhaustion, or event-loop blocking.
4. Determine whether key caches could be stale post-revocation; use caches strictly within approved consistency policies.
5. If a nonce `SET NX PX` times out, the store may have committed while the response dropped; **never treat it as a fresh nonce and allow the request**.
6. Assess replica/failover recovery under tested consistency guarantees rather than failing over blindly to an isolated nonce store.

### 14.2. Safe Actions

- **Fail closed**: return an appropriate server error (usually `503`), never issue an authenticated principal or invoke business handlers.
- Pause sensitive routes or shed traffic per approved plans while the dependency cannot serve.
- Restore connectivity, permissions, quotas/capacity, and cluster topology per the dependency's runbook.
- Client retries must use **fresh timestamps/nonces/MACs**, backoff, and contract-compliant idempotency keys.
- Never re-enable revoked secrets; never write `catch(Exception) { return true; }` or reactive `onErrorReturn(true)`.

### 14.3. Reopening Criteria

Positive probes (MAC + key + fresh nonce) pass, negative replay/MAC-tamper probes fail, cross-region failovers reject duplicate nonces, dependency latency stabilizes, and business side effects match expectations. If nonce state was lost during a restore or failover, establish a plan ensuring **messages inside the freshness window cannot be re-accepted** before reopening.

## 15. Procedure D — Clock Skew or Malformed Timestamp Format

**Trigger:** `timestamp_invalid` spikes following a client release, server deploy, NTP outage, or region/timezone change.

### 15.1. Checks

- Is the request timestamp signed in the exact UTC/format/precision specified by the contract?
- What are server receipt times and NTP sync status on each node?
- Is the client sending **epoch seconds** or **milliseconds**? Did it mis-parse local time as UTC?
- What is the verifier's allowed skew, and does it match across regions?
- Is the timestamp covered by the MAC? Altering timestamp while keeping the old MAC must fail.
- Does the nonce TTL cover the full timestamp acceptance window?

**Never treat client-sent timestamps as truth for when a request reached the server.** Use only server receipt time for incident timelines.

### 15.2. Remediation

Fix clock sources, client timestamp formatting, parser configs, or gateway delays after identifying root cause. Changing allowed skew requires risk review and approval; wider windows **extend the exposure window for captured messages** if nonce controls fail. Never disable freshness simply because one partner mishandled timezones.

**Verification:** test `now ± allowedSkew` boundaries for inclusive/exclusive behavior per spec, verify out-of-window requests still return `401`, and verify nonce TTL outlives request validity.

## 16. Procedure E — Gateway/Proxy Distorting the Canonical Request

**Trigger:** `mac_mismatch` spikes after route, HTTP library, TLS termination, reverse proxy, or gateway changes.

Example:

```text
SDK signs:     POST /integrations/orders?source=partner
Gateway:       rewrites /integrations → /internal
Backend sees:  POST /internal/orders?source=partner

If the verifier uses the post-rewrite internal path, canonical bytes fail to match.
```

### 16.1. Triage

1. Confirm the **intended verification point** per ADR/spec; here the backend verifies and HMAC routes must not rewrite signed request-targets.
2. Compare gateway configs before/after the incident, HTTP/1.1 ↔ HTTP/2/3 behavior, header normalization, duplicate headers, request-target, and exact body bytes.
3. Check whether `Content-Type`, `Content-Encoding`, `X-Key-Id`, `X-Timestamp`, `X-Nonce`, or `X-Content-SHA256` changed post-signer.
4. Check whether `Connection: X-Signature` or hop-by-hop stripping removed authentication headers; malformed inputs must be rejected.
5. Never trust Internet-supplied forwarded/original-URI headers; enforce a protected trust boundary if internal metadata is used.
6. Send golden test requests through a **controlled staging gateway**; never dump secrets or canonical requests carrying sensitive data into production logs.

### 16.2. Valid Remediations

Roll back breaking route rewrites where approved; preserve the signed representation, or ship a versioned contract / pre-rewrite gateway verification architecture emitting authenticated internal assertions. **Never drop URI/query, signed headers, or body from the MAC** just to "reduce mismatches".

**Verification:** positive requests pass across every ingress, tampered method/path/body fail, direct backend bypasses are blocked, and external `X-Verified-Client` headers never forge principals.

## 17. Procedure F — Planned/Emergency Key Rotation and Revoked-Key Acceptance

### 17.1. Key States Must Be Explicit

```mermaid
flowchart LR
    P["PREPARED\nprovisioned, not accepted"] --> A["ACTIVE\naccepted"]
    A --> R["RETIRING\nbounded overlap"]
    R --> X["REVOKED\nreject even valid MAC"]
    A -. "compromise / emergency" .-> X
```

Planned rotation requires a **genuinely distinct new key ID and secret**. Clients switching to key B must sign with secret B rather than just changing the header ID. The server selects one key version by key ID and policy; never try other secrets when the MAC fails.

### 17.2. Planned Rotation Runbook

| Stage | Action | Passing Evidence |
| --- | --- | --- |
| Preparation | Inventory keys/clients/routes, approvals, UTC cutoff, owners, fallback policy | Approved change record |
| Provision B | Generate high-entropy secret via secret manager, state `PREPARED` | Provisioning audit, zero leaked material |
| Activate B | B `ACTIVE` at all verifiers, A `RETIRING` with cutoff | Positive MAC B succeeds |
| Switch client | SDK moves primary signer A → B per contract/key ID | Verified B traffic rises |
| Observe | Monitor `401`, `mac_mismatch`, nonces, latency, business SLOs | Zero regressions |
| Cut off A | Revoke A per **server clock**, invalidate caches/regions | Valid MAC A returns `401` at all ingresses |
| Cleanup | Handle old key material per retention, close change | Zero paths remain accepting A |

Schedules and overlap periods require situational approval; there is no universal rule to "always keep old keys for seven days".

### 17.3. Emergency Rotation Runbook

When shared secret compromise is suspected:

1. Declare a **security incident**, identifying key version, client permissions, tenants/routes, and exposure window.
2. Preserve forensic evidence and block the at-risk credential server-side per severity; do not leave an overlap window by default.
3. Close bypass paths across gateways/backends/regions; verify revocation propagation and cache freshness.
4. Generate/deliver a new secret over an **uncompromised channel**; never paste raw keys into tickets or CI logs.
5. Restore client signers and business traffic cleanly; verify anti-replay and idempotency.
6. Investigate freshly signed valid requests the attacker may have sent; **the nonce store cannot stop an attacker holding the secret from minting new nonces**.
7. Close the incident only once old valid MACs are rejected everywhere and business impact is reconciled.

If any instance still accepts a `REVOKED` key A after cutoff, treat it as a security defect requiring immediate containment and escalation. "Nobody used key A today" does not prove A is blocked; **actively test a valid MAC A** against an approved test/ingress path.

### 17.4. Can We Roll Back to the Old Key?

In a **planned** migration before cutoff when secret A is uncompromised, you may temporarily revert clients to A within an approved policy window. After cutoff or during an **emergency compromise**, re-enabling A is **invalid** without formal security sign-off. You may roll back application code deploying B while keeping **A blocked** if the architecture supports it.

## 18. Procedure G — `403` Spikes While HMAC Remains Valid

A request with a valid MAC proves key/client authentication; it does not grant permission for arbitrary operations.

| Scenario | Authentication | Authorization | Expected HTTP |
| --- | --- | --- | --- |
| Bad MAC, revoked key, replay | Fails | Does not run | `401` |
| Valid MAC for `partner-reporting` calling `POST /orders` | Succeeds | Lacks `ORDER_CREATE` | `403` |
| Valid MAC for `partner-fulfillment` accessing tenant A | Succeeds | Wrong tenant/ownership | `403` or `404` per policy |
| Valid MAC, valid permissions and tenant | Succeeds | Allowed | `2xx` / business response |

**Triage:** inspect verified principal/tenant/authorities in Spring Security, policy revisions, route matchers, ownership lookups, token principal mappings, and side effects. Never escalate privileges or weaken MAC checks to make `403`s go away.

**Verification:** `@WithMockUser` is not a valid positive control for HMAC-required endpoints. Use `MockMvc`/`WebTestClient` running the real security filter chain with test keys and valid nonces; assert authentication succeeded yet authorization denied per policy.

## 19. Audits, Forensics, and Secret Protection

A failure record can use a schema like:

```json
{
  "event": "hmac.auth.failure",
  "timeUtc": "2026-11-28T03:15:18Z",
  "requestId": "req-demo-017",
  "route": "orders.create",
  "region": "region-b",
  "contract": "HMAC-REQ-V1",
  "stage": "freshness",
  "outcome": "failure",
  "reason": "NONCE_REPLAY",
  "verifiedClientRef": null,
  "status": 401,
  "policyVersion": "policy-demo-2"
}
```

This is **dummy data**, not a production log. `verifiedClientRef` may be logged once MAC and key status pass, if the audit schema separates "MAC verified" from "authentication completed"; for unverified requests, leave it unknown/null rather than trusting caller-declared client IDs.

A success audit should link request correlation, verified client reference, **log-safe** key version, contract version, endpoint template, and outcome. Avoid storing signed headers/bodies or raw nonces unnecessarily. If linking repeated requests sharing a nonce is strictly needed for investigations, compute an **opaque nonce reference** with an audit-specific key and unambiguous encoding under reviewed access controls and retention.

**Never log:**

- Shared secrets, key material, or full `System.getenv()`.
- Full `X-Signature`, expected MACs, or raw vault secret responses.
- Raw HTTP bodies, queries holding PII, user tokens, or payment details.
- Unbounded key IDs/nonces/request IDs in metric labels.
- Trace baggage or tickets containing enough material to reconstruct a replayable request.

If sensitive evidence is required for forensics, store it in an authorized, encrypted forensic vault with chain-of-custody controls. Never send raw secrets in incident chat.

## 20. Incident Card Template: One-Page Runbook Copy

```markdown
## INCIDENT: <short description>

Severity: <according to approved matrix>
Opened UTC: <server-time>
Incident commander: <on-call role>
Security lead: <role>
Affected service/route/region: <scope>
Change/deploy revision: <version>
Verified customer/business impact: <known/unknown>

Symptoms:
- <alert + observed graph>
- <HTTP outcome and internal reason enum>
- <side effects if any>

Initial evidence (read-only):
- <dashboard/query reference>
- <redacted audit event references>
- <key policy / gateway revision, no secrets>
- <nonce-store health and clock status>

Hypotheses:
1. <supported by evidence>
2. <not yet confirmed>

Safety constraints:
- Keep MAC, timestamp/nonce, key status and authz enabled
- Never accept unknown/revoked secret; no blind fallback
- Do not erase nonce history or expose raw credentials

Containment:
- <approved action, approver, UTC time>
- <blast-radius limit>

Recovery validation:
- <positive HMAC control>
- <negative replay/tampered/revoked-key control>
- <business effects / idempotency check>
- <regions/gateway coverage>

Communications:
- <confirmed facts>
- <unconfirmed risks>
- <escalation/partner update path>

Closeout:
- Root cause: <evidence>
- Tests/alerts added: <references>
- Action owners + dates: <references>
```

Store cards in an access-controlled incident system; never paste credentials into templates. Every claim of "zero impact" must rest on business/audit reconciliation; until verified, mark **unverified**.

## 21. Pre/Post-Deploy Change Checklist for HMAC Verifier, Gateway, or SDK

| Phase | Check | Passing Criteria |
| --- | --- | --- |
| Pre-change | Ticket, approver, scope, canary, rollback plan | Clear owner |
| Spec | Canonical contract / key binding unchanged unless intended | Golden vectors PASS |
| Security | Unknown key, MAC tamper, replay, revoked key, authz tests | Negative tests PASS |
| Dependency | Vault/registry/nonce store health and timeout behavior | Fail-closed verified |
| Gateway | URI/query, signed headers/body, H1/H2/H3 if supported | E2E contract PASS |
| Clock | Format and cross-region skew | Freshness boundaries PASS |
| Key rotation | Key activation/revocation windows | No acceptance post-cutoff |
| Canary | Verified successes, `401/403/503`, latency, business SLOs | Zero unexplained regressions |
| Post-deploy | Audit/policy revision across all pods/regions | Zero stale instances |
| Rollback | Never re-enables revoked keys or banned algorithms | Security policy remains enforced |

**Technical rollback does not mean rolling back security policy.** When deploying older code, confirm key revocations and active canonical contracts remain enforced.

## 22. Project Drills: Generating Evidence Before Runbook Approval

Use only **authorized local/staging labs**, dummy tenants/keys, traffic/byte caps, and test-data endpoints. Never run brute-force tests or destructive changes against production to "test a runbook".

### Lab 1 — Positive HMAC and Bad MAC

Provision an `ACTIVE` key B in the test registry with a fixed `Clock`. Send a POST carrying full canonical method/URI/signed headers/body and a fresh nonce. Verify HTTP success, verified client/tenant, authorities, and one created order. Flip **one byte of the body or key ID** keeping the old MAC: must return `401`, with no second order.

**Evidence to save:** expected/actual HTTP status, internal reason code, redacted correlation ID, and side-effect count.

### Lab 2 — Sequential and Concurrent Replay

Resend the **exact same signed request** after the first attempt succeeds. Verify `401` replay and zero duplicate side effects. Run two concurrent attempts across two instances sharing the nonce store: at most one atomic claim succeeds. Also test TTL boundaries near both edges of the time window.

**Evidence:** `NONCE_REPLAY` audit, nonce-store result counters, order/ledger record counts, and traces from both instances. Omit raw production nonces from reports.

### Lab 3 — Nonce Store Unavailable

In staging, simulate a timeout/connection failure against the test nonce store. Requests with valid MACs must **fail closed**, return an appropriate server error, and skip the handler. Restore the store, verify fresh positive requests pass, and confirm old replays stay blocked.

**Evidence:** `hmac_auth_dependency_errors_total` increments, zero `auth.success` for unclaimed requests, zero new orders.

### Lab 4 — Rotation and Revocation

Key A is `RETIRING` before cutoff, B is `ACTIVE`. Sign valid requests with A and B using two distinct secrets; verify policy compliance. Advance `Clock.fixed` past cutoff; requests with a **valid MAC for A** must return `401`, while B stays valid. Simulate a stale cache on region B and verify invalidation/fail-closed kicks in.

**Evidence:** tests before/at/after cutoff, verified key reference for B, `KEY_RETIRED`/`KEY_UNUSABLE` errors for A.

### Lab 5 — Gateway Rewrites and HTTP Header Handling

Send real HMAC-signed requests through the test gateway. Test path rewrites or out-of-contract signed headers; requests must either reject or verify at the designed boundary. Test duplicate `X-Key-Id`, stripped `X-Signature`, and HTTP/1.1 vs. HTTP/2 where supported.

**Evidence:** correlation between ingress/egress tests, non-sensitive expected canonical byte hashes, and statuses; never drop signed fields to turn tests green.

### Lab 6 — Authentication vs. Authorization

Client `partner-reporting` signs a GET validly with `ORDER_READ` and reads only tenant A orders. The same client validly signs a POST without `ORDER_CREATE` → `403`. Client `partner-fulfillment` validly signs a POST → creates an order in tenant B; accessing tenant A resources → `403`/`404` per policy.

**Evidence:** registry-backed verified principal, authorities, ownership checks, and presence/absence of side effects.

### Lab 7 — Blind Drill with a New Responder

The runbook author prepares one scenario **without revealing the fault type upfront**; another responder uses the runbook to:

1. Classify `401` vs. `403` vs. `503`.
2. Identify three signals narrowing down root cause.
3. Propose containment without lowering protections.
4. Identify owners/approvals and rollback preconditions.
5. Specify positive/negative tests before closing the incident.

Never grade drills on speed at all costs. **Recognizing when to stop and escalate to Security** is a passing outcome.

## 23. Test Suites Backing the Runbook: Java, MockMvc, WebTestClient

A credible runbook points to test suites capable of proving its claims. Interfaces below are **project assumptions**, not built-in Spring APIs:

```java
@SpringBootTest
@AutoConfigureMockMvc(addFilters = true)
class HmacOperationsSmokeTest {
    @Autowired MockMvc mockMvc;

    @Test
    void oldValidMacRejectedAfterRevocation() throws Exception {
        // Fixture: Clock.fixed past cutoff,
        // registry still holds key A in REVOKED state,
        // testSigner creates valid MAC A using test secret.
        SignedRequest signed = testSigner.signedPost(
                "fulfillment-2026a",
                "/integrations/orders",
                "operation-17",
                "nonce-revoked-test-001");

        mockMvc.perform(post("/integrations/orders")
                .headers(signed.headers())
                .content(signed.body()))
            .andExpect(status().isUnauthorized());

        // Assert orderRepository: zero side effects.
        // Assert internal audit reason: KEY_RETIRED/KEY_UNUSABLE.
    }
}
```

A `401` test using a fake placeholder signature **does not prove** policy blocked the revoked key; it requires a **mathematically valid MAC** for key A plus a positive control for B. `SignedRequest`/`testSigner` are project-authored test helpers.

In WebFlux:

```java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@AutoConfigureWebTestClient
class HmacWebFluxOperationsSmokeTest {
    @Autowired WebTestClient webTestClient;

    @Test
    void malformedDuplicateKeyIdIsRejected() {
        webTestClient.post()
            .uri("/integrations/orders")
            .header("X-Key-Id", "fulfillment-2026b", "reporting-2026b")
            .header("X-Hmac-Version", "hmac-req-v1")
            .header("X-Timestamp", "2026-11-28T03:15:00Z")
            .header("X-Nonce", "nonce-test-0001")
            .header("X-Signature", "malformed-test-signature")
            .contentType(MediaType.APPLICATION_JSON)
            .bodyValue("{\"orderId\":\"O-17\"}")
            .exchange()
            .expectStatus().value(code ->
                assertTrue(code == 400 || code == 401));
    }
}
```

This is a **parser-negative example**; real tests must assert rejection specifically for **duplicate key IDs** via test hooks/audit codes and include a positive control supplying full `X-Content-SHA256`/`Idempotency-Key`. Otherwise `400/401` might stem from missing headers or placeholder signatures. Some HTTP clients coalesce multi-valued headers; test wire-level duplicates against the real server/gateway parser in a controlled environment. In WebFlux, compose verification and nonce claims within the reactive chain; never call `.block()`/`.subscribe()` manually, which could let handlers run prior to authentication.

### 23.1. Testing Independently of HTTP Status

| Case | Positive Control | Negative Outcome + Side Effects |
| --- | --- | --- |
| MAC and body digest | Valid-MAC request `2xx` | Body tamper `401`, no order created |
| Freshness | Valid timestamp `2xx` | Expired/future `401` |
| Nonce | Fresh nonce `2xx` | Replay `401`, zero side effects |
| Key lifecycle | Active B `2xx` | Revoked A with valid MAC `401` |
| Authz | Fulfillment POST `2xx` | Reporting POST `403` |
| Tenant | Matching tenant `2xx` | Cross-tenant `403/404` |
| Dependency error | Healthy store `2xx` | Outage server error, fail closed |
| Gateway | Valid signed route `2xx` | Mutated signed path rejected |

**Never use `@WithMockUser` to fake a positive control on HMAC-only endpoints**; that tests authorization with a mock user without proving HMAC authentication.

## 24. Project Acceptance Criteria (100 Points)

| Category | Points | Minimum Requirement |
| --- | ---: | --- |
| Scope, architecture, owners, trust boundaries | 10 | On-call knows where verification occurs and what it depends on |
| HMAC contract, key/version, freshness, authN/authZ | 15 | Explicit invariants, zero fallback |
| Daily health & dashboards/alerts | 10 | Sourced metrics, baselines/volume-floored thresholds |
| Runbooks for signature mismatch/gateway/timestamp | 15 | Conditional triage and negative tests |
| Runbooks for replay and dependency outages | 15 | Atomic nonces/TTL/consistency and fail-closed |
| Planned/emergency key rotation | 15 | Bounded overlap, revocation, active old-key rejection |
| Audit, privacy, and escalation | 10 | Zero secret leakage; clear owners/approvals |
| Drills and incident closeout evidence | 10 | Positive/negative controls, business impact reconciliation |
| **Total** | **100** | |

**Automatic disqualifiers regardless of score:** runbooks instructing responders to turn off MAC/nonce/authorization to recover, allowing requests through when key/nonce stores cannot verify, continuing to accept revoked keys without formal risk approval, or embedding production secrets in documentation. Such flaws defeat core security protections.

## 25. Final Pre-Approval Checklist for the Runbook

| Question | Complete? |
| --- | --- |
| Are owners, environment, routes, contract version, and review date listed? |  |
| Is there a diagram of gateway/backend/registry/secret manager/nonce store/business? |  |
| Are dashboards, audit queries, and escalation routes **live and verified**? |  |
| Are `401` credentials, `403` authorization, and `503` dependency outages distinguished? |  |
| Do read-only investigation steps precede state-changing actions? |  |
| Are alerts and actions defined for nonce-store consistency/TTL failures? |  |
| Are planned and emergency rotation workflows defined with server-clock cutoffs? |  |
| Is there an absolute prohibition against accepting revoked keys or falling back? |  |
| Is guidance included for gateway rewrites, signed headers, and bodies? |  |
| Are secrets, signatures, and sensitive bodies/queries protected in logs/tickets? |  |
| Are business idempotency and post-replay side effects checked? |  |
| Do positive/negative tests exist for every triage and recovery branch? |  |
| Was a blind drill run with a new responder and ambiguities documented? |  |
| Do action items have owners and review dates? |  |

Incomplete rows require an assigned owner and **Draft** status; never mark a runbook "production-ready" merely because the Markdown text is written.

## 26. Self-Check Questions

**1. When `401`s spike, should the runbook recommend trying all old secrets to find a match?** No. The server must select exact one key ID/version per registry; fallbacks cause key confusion and break cutoffs.

**2. Do high `NONCE_REPLAY` counts automatically mean duplicate transactions occurred?** No. Cross-check auth successes, atomic nonce claims, and business effects. High replay rejections can prove the control is working.

**3. When the nonce store times out, should requests be allowed through for 30 seconds?** No. Fail closed; if freshness cannot be verified, handlers must not execute.

**4. Why shouldn't `403` errors be fixed by rotating HMAC secrets?** `403` indicates authorization denial after identity succeeded; the issue lies in permissions or tenant ownership.

**5. Why is a valid-MAC test with the old key required after cutoff?** To prove policy actively blocks revoked keys, not merely that clients stopped sending them.

**6. When a gateway rewrites signed URIs, can we remove the URI from the canonical request?** No. Align representations and trust boundaries, or verify prior to rewrite per a reviewed design.

**7. Why must we never wipe all nonce records after an incident?** Wiping enables replay of requests whose timestamps are still valid.

**8. What must a client do when retrying a POST after a timeout?** Per contract, typically mint a new nonce/timestamp/MAC while preserving the business idempotency key; never resend the old signed message and ask the server to skip anti-replay.

**9. What happens if a runbook has PromQL queries yet no alert for missing scrape data?** When monitoring stops receiving data, near-zero errors can simply mean zero visibility; monitor target health and data absence.

**10. When is an operational runbook considered strong?** When someone else can use it to classify incidents accurately, act safely, recognize stop/escalation gates, and prove security invariants and business effects remained intact.

## 27. Key Takeaways

**Writing an operational runbook turns an HMAC design into actionable, verifiable decisions during both normal operations and incidents.** Strong documentation starts from trust boundaries, owners, and the canonical request contract, then builds into health checks, alerts, triage, containment, recovery, and tests. "Restart the service and watch" can never substitute for procedures safeguarding credentials, freshness, and business side effects.

In HTTP HMAC systems, these invariants belong in every runbook: **method/URI/signed headers/body are protected, key IDs select exact valid secret versions, timestamp/nonce prevent replay via an atomic store, gateways never break the signing contract, dependency outages fail closed, and authentication never replaces authorization**.

During drills, prove both that **valid requests succeed** and that **tampered, replayed, revoked-key, or unauthorized requests are rejected**. Close an incident only after verifying business effects, all ingresses/regions, and proper audit evidence. A runbook is complete not because its table of contents looks full, but because **on-call responders can rely on it to restore service without weakening security**.
