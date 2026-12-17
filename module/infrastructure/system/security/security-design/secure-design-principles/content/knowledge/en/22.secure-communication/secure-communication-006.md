# Preventing Protocol Downgrade

## 1. When a connection "still works" yet loses its security properties

A learning platform has a grade-sheet export API. By design, `export-worker` must send requests to `https://grades.internal.example` using TLS and server identity verification. After a certificate swap, a developer alters the logic:

```ts
// ANTI-PATTERN — never use in real systems.
try {
  return await callGradesApi("https://grades.internal.example");
} catch {
  return await callGradesApi("http://grades.internal.example");
}
```

The goal was availability: if HTTPS fails, try HTTP. Yet an attacker able to interfere with the network or DNS can now **trigger a secure connection error** to push the client onto a protocol lacking equivalent protections. The second connection may succeed while exposing the request, grade sheets, and sensitive headers.

The issue is not that HTTP is universally "banned" in every context, but that **the system promised to protect a path with specific security properties and then automatically lowered protection on error**. Uncontrolled fallback turned an authentication or negotiation error into an attack vector.

**Protocol downgrade** in secure communication occurs when protocol selection, negotiation, or conversion causes a connection to use a **version, mode, or security property weaker than policy requires**. Downgrades can stem from compatibility settings, retry logic, proxies, STARTTLS, implementation bugs, or active adversary behavior.

**Preventing protocol downgrade** means defining the **mandatory minimum level of protection**, allowing only negotiation options meeting that floor, and **failing securely** when it cannot be reached. Never equate "connection succeeded" with "connection complied with the security contract."

This lesson belongs to the **Secure communication** chapter in module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`. It is a prime scenario for applying **secure defaults, least privilege, defense in depth, fail-secure error handling**, identifying trust boundaries, and evaluating architectural decisions before deployment.

### Learning objectives

After this lesson, you can:

1. Distinguish **protocol downgrade**, **controlled compatibility fallback**, **endpoint authentication failures**, and **business authorization failures**.
2. Explain the risks of HTTPS → HTTP, weak TLS versions, unsuitable cipher configs, skipped STARTTLS, and service meshes accepting plaintext.
3. Write a **security contract** per hop: scheme, minimum TLS, cert/hostname verification, client authentication, identities, and forwarding rules.
4. Apply HSTS within proper scope, validate TLS versions/ciphers, and understand the role and limits of `TLS_FALLBACK_SCSV` and TLS 1.3 downgrade signals.
5. Design error handling, rollouts/migrations, and legacy client exceptions without silently breaking security properties.
6. Build positive/negative/fault tests proving **paths failing the baseline are blocked before causing side effects**.

## 2. Downgrade is losing properties, not merely a lower version number

A connection carries multiple security dimensions:

- **Confidentiality:** is content protected from eavesdroppers?
- **Integrity:** is content protected from undetected tampering?
- **Authentication:** does the client verify the right server, and does the server verify the right client when needed?
- **Cryptographic strength:** do algorithms and settings satisfy cryptographic policy?
- **Authorization:** post-authentication, is the caller permitted the requested action?
- **Protocol semantics:** are mandatory controls lost across mode switches or hops?

For example:

| Change | Can become a security downgrade? | Why |
| --- | --- | --- |
| `https://` → `http://` with sensitive data | Yes | Loses hop TLS protection |
| TLS 1.3 → permitted and properly configured TLS 1.2 | Not necessarily | May still satisfy approved baseline |
| TLS 1.2 → TLS 1.0 to support legacy clients | Typically fails modern baseline | Uses deprecated mode outside policy |
| Mandatory mTLS → server-auth-only TLS | Yes, if client auth is mandatory | Loses channel client identity proof |
| TLS stays on but `verify=false` | Yes | Loses peer identity verification |
| HTTP/3 → HTTP/2 both over verified TLS | Not automatically | Changing app framing doesn't weaken security contract |
| Enabling HTTP/2 while dropping object-level authorization | Authorization flaw, not inherently a TLS downgrade | Distinguish both error classes |
| Required STARTTLS → continuing plaintext on failure | Yes | Drops mandatory protection before sensitive data |

The criterion is a **set of minimum properties**, not just a `version` number. Forcing every connection onto the newest version regardless of ecosystem support can cause needless outages; accepting a policy-approved version **differs** from re-enabling a banned protocol automatically.

## 3. Where can downgrades originate?

### 3.1. Active attackers

In the threat model, adversaries may tamper with routing, drop packets, break specific handshakes, alter unprotected traffic, or trick apps into weaker endpoints/protocols. Not every adversary holds these capabilities; document assumptions explicitly.

### 3.2. Application "convenience fallbacks"

Client tries HTTPS, hits a cert error, falls back to HTTP; tries mTLS, hits a client cert error, resends without client auth; or skips `verify` when the server changes CAs. These are **error-path design flaws** exploitable even without breaking cryptography.

### 3.3. Proxies/meshes/ingress

Edge runs HTTPS while backend links run plaintext; mesh runs permitting both mTLS and plaintext; a legacy port stays open on HTTP; health checks or special workers traverse an unprotected route.

### 3.4. Version compatibility

To keep legacy clients working, a system re-enables weak TLS/ciphers or switches a sensitive service to unauthenticated mode. A local compatibility request can inadvertently expose a weak option to all clients.

### 3.5. Interceptable protocol negotiation

Some protocols start in plaintext and invite a TLS upgrade, such as STARTTLS. If policy permits continuing in plaintext when the upgrade offer is missing or tampered with, channels needing protection can be downgraded.

## 4. Threat model: what must an attacker control?

Never just write "attacker downgrades TLS" without naming control points. A useful threat model specifies:

| Assumed capability | Example | Protection to consider |
| --- | --- | --- |
| Traffic observation | Same network or intermediate link | TLS, confidentiality within hop |
| Tampering unauthenticated traffic | Modifying HTTP/STARTTLS offers | Upgrade protection, mandatory TLS policy |
| Blocking or faulting connections | Breaking HTTPS handshakes | No plaintext fallback or skipping verification |
| Misdirecting endpoints | Misconfigured DNS/proxy/URL | Policy-based hostname and destination checks |
| Controlling legacy clients | Weak TLS support, out-of-UI requests | Server baseline, validation/authz |
| Modifying ingress config | Opening HTTP listener / mesh PERMISSIVE | Review, policy-as-code, runtime tests |
| Compromising low-privilege workload | Calling backend directly | Workload authentication and authorization |
| Changing config/feature flags | Enabling `allowInsecure` flags | Config governance, secure defaults, tests |

**No one needs to break TLS crypto to cause a downgrade.** Often it suffices to make the system **stop using** TLS or **stop verifying** one end of the channel.

## 5. Write the security contract before picking libraries

A contract for `export-worker → grades-api` can look like:

```text
CHANNEL: export-worker -> grades-api
DATA: job reference and scoped grade records
REQUIRED_SCHEME: https
ALLOWED_TLS: TLS 1.3; TLS 1.2 if approved by policy
FORBIDDEN: plaintext HTTP, TLS <=1.1, verify=false
SERVER_IDENTITY: grades-api.internal.example, exact SAN match
CLIENT_IDENTITY: export-worker (mTLS/workload identity per architecture)
CLIENT_AUTHN: mandatory for sensitive internal endpoints
SERVICE_AUTHZ: export-worker permitted only to call read-for-export
BUSINESS_AUTHZ: check job/course/tenant and execution privileges
REDIRECT: never forward credentials or data to unapproved schemes/hosts
FAILURE: reject/defer; never retry over weaker channel
EVIDENCE: TLS negotiation + authn/authz + negative/fault tests
```

This separates **protocol negotiation** from **mutual authentication** and **data authorization**. An `https` endpoint does not meet the contract if the client skips cert verification or backend paths allow other callers to bypass it.

### States to model

```text
SECURE_AND_AUTHORIZED   -> May execute action.
SECURE_BUT_UNAUTHORIZED -> Reject action.
PROTOCOL_BELOW_BASELINE -> Do not establish channel for sensitive data.
IDENTITY_UNVERIFIED     -> Do not send/receive sensitive data.
POLICY_UNAVAILABLE      -> Do not permit sensitive action.
```

**There is no state "unverified so temporarily use HTTP to preserve functionality"** for channels required to preserve confidentiality, integrity, or identity.

## 6. Diagram: downgrades can happen across multiple hops

```mermaid
flowchart LR
    C["Browser / Mobile"] -->|"Verified HTTPS"| E["Edge / Ingress"]
    E -->|"Hop 2: must define contract"| G["API gateway"]
    G -->|"mTLS or policy TLS"| A["Grades API"]
    W["Export worker"] -->|"HTTPS/mTLS, no HTTP fallback"| A
    A -->|"TLS matching DB identity"| DB[("Grade DB")]
    A -->|"Authn + TLS"| Q[("Job broker")]
    C -.->|"Legacy HTTP: receives no sensitive data"| H["Legacy HTTP listener"]
    H -.->|"Cannot bypass"| A
```

A protected hop 1 does not imply hop 2 and hop 3 are protected. When assessing downgrades, **map every route capable of reaching the asset**, including legacy ports, health/admin endpoints, batch job connections, and failure shortcuts.

## 7. HTTPS stripping: starting on HTTP and never reaching HTTPS

A classic case occurs when a user visits an HTTP URL first. The server intends to return a redirect to HTTPS:

```http
GET /login HTTP/1.1
Host: learning.example.test
```

```http
HTTP/1.1 301 Moved Permanently
Location: https://learning.example.test/login
```

Yet if the initial HTTP message is unprotected, an on-path attacker can intercept, block, or rewrite the redirect. The user may remain on a spoofed interface or a flow lacking channel protection.

### Why redirects alone are not enough

HTTP-to-HTTPS redirects help users who mistype URLs, yet **a redirect sent over unauthenticated HTTP** does not prove first-visit protection against an active network attacker.

### Related measures

- Sensitive paths use HTTPS URLs from the start.
- Servers emit **HTTP Strict Transport Security (HSTS)** on appropriate HTTPS responses.
- Consider HSTS preloading once operational and domain conditions are satisfied.
- Never load scripts, credentials, or sensitive data over HTTP; eliminate mixed content.
- Session cookies use protective attributes such as `Secure`, `HttpOnly`, and `SameSite` per design.
- Minimize or eliminate unneeded HTTP endpoints; if any remain, serve only approved safe behavior.

**Never treat `Secure` cookies, redirects, or HSTS individually as replacements for application authentication/authorization.**

## 8. What does HSTS protect, and what does it not?

Example header delivered over HTTPS:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

In supporting user agents, HSTS instructs the browser to use HTTPS only for that host during the validity window; `includeSubDomains` extends scope to subdomains per HSTS rules. Browsers generally **honor HSTS policies only when received over valid HTTPS connections**, ignoring HSTS headers sent over HTTP.

### Critical limitations

1. **First-visit gap:** before a browser has seen a valid HSTS header, the first HTTP request may lack that policy's protection.
2. **Preload:** browser-bundled preload lists reduce first-visit exposure for supporting user agents, yet require meeting registration and lifecycle conditions.
3. **Domain scope:** `includeSubDomains` requires every related subdomain to support HTTPS; turning it on recklessly can break subsystems.
4. **HSTS does not protect all HTTP clients:** many scripts, backend clients, database drivers, and brokers do not enforce browser HSTS mechanisms.
5. **HSTS does not protect hops behind proxies:** browser → edge HTTPS does not prove edge → backend uses TLS/mTLS.
6. **HSTS does not replace permission checks:** a browser can still send a TLS-valid yet unauthorized request.

### Notes on preload

A common preload header includes a sufficiently long `max-age`, `includeSubDomains`, and the `preload` directive. However, sending the directive **does not automatically place the domain on preload lists**; submission/acceptance and operational criteria are set by the browser ecosystem. Never copy a sample header without auditing every subdomain.

## 9. Redirects, cookies, and mixed content are common downgrade spots

### Redirects can move data out of a protected channel

A client sending `Authorization` or tokens that blindly follows a redirect from HTTPS to HTTP or an unfamiliar host can leak secrets if library/credential logic is faulty.

Design accordingly:

- Never auto-follow redirects down to `http://` for sensitive requests.
- Allow redirects only to business-approved schemes, hosts, and ports.
- Never forward tokens, client credentials, cookies, or secrets to unauthorized destinations.
- For internal APIs, consider **disabling automatic redirects**, as endpoints are usually fixed in config.

### Mixed content

An HTTPS page loading scripts or active content over HTTP weakens page integrity. Modern browsers block or upgrade mixed content depending on resource type, yet designs should never rely on browsers fixing broken URLs.

### Cookies and browser policies

`Secure` cookies restrict browsers from sending them over unprotected connections as defined by the platform. Systems still need XSS/CSRF defenses, session fixation protections, permission checks, and zero plaintext API paths handling sensitive data.

### A sign of misconfiguration

If `http://learning.example.test/api/grades` still processes requests instead of rejecting or redirecting safely, verify whether the API accidentally serves data or triggers side effects before upgrading to HTTPS.

## 10. TLS version negotiation: enforce a baseline, never infinite fallback

In modern TLS, client and server negotiate mutually allowed versions and algorithms. A client may support multiple versions for compatibility, yet **only versions meeting both sides' security baselines may be used**.

Example with a policy allowing TLS 1.2 and 1.3:

```text
Client supports: TLS 1.3, TLS 1.2
Server supports: TLS 1.3, TLS 1.2
Expected: TLS 1.3 (if negotiation succeeds)

Server supports only: TLS 1.2
Allowed: TLS 1.2 when baseline accepts and authn is complete

Server supports only: TLS 1.0
Required: fail; never enable TLS 1.0 to continue sensitive requests
```

### System-defined baseline

- Prefer TLS 1.3 where appropriately supported.
- TLS 1.2 may remain permitted when policy-approved and strongly configured.
- TLS 1.0/1.1 and deprecated modes should never be re-enabled to fix client errors in modern systems.
- Cipher strength, certificate validation, client identity, and app permissions must still be verified.

**Never write a retry loop stepping down versions until connection succeeds.** Handshake failures can stem from certs, clocks, ciphers, CAs, or identities; lowering the version rarely fixes root causes and opens attack paths.

## 11. Cipher downgrade: not just TLS versions

Even within an allowed TLS version, algorithm and mode choices govern protection properties. For TLS 1.2, enforce strict policies for cipher suites, key exchange, and authentication; avoid weak/deprecated modes failing organizational security requirements.

### Cases requiring review

| Situation | Issue |
| --- | --- |
| Server re-enables weak ciphers for one old device | Exposes sub-baseline options to other clients if mis-scoped |
| Library disables cert verification on cipher negotiation failure | Loses peer authentication instead of fixing ciphers |
| Old TLS terminator sitting behind modern edge | Downstream hop may still run weak crypto config |
| Checking only `https://` in logs | Does not prove negotiated protocol/cipher meets baseline |
| Applying TLS 1.2 cipher config to all versions | TLS 1.3 configures cipher suites differently depending on library |

**Prefer maintained TLS libraries and standard configurations**, never custom crypto implementations. TLS 1.3 removes many legacy options from older versions, yet still requires valid certs, identities, proper configuration, and error checks.

### Forward secrecy

When long-term data confidentiality is required, verify **forward secrecy** in TLS policy. An encrypted connection using a "strong"-sounding cipher name does not guarantee forward secrecy across every configuration/version.

## 12. What do TLS protocol downgrade defenses mean?

**Downgrade prevention does not rely solely on application code.** Protocol-level TLS mechanisms help detect forced version drops, each with explicit limits.

### 12.1. `TLS_FALLBACK_SCSV`

This is a Signaling Cipher Suite Value in TLS fallback handling allowing servers to detect when **a client intentionally retries with a lower version than it supports**. If the server supports a higher version than the fallback version advertised, it can reject with `inappropriate_fallback`.

This mitigates attacks that break handshakes to trigger version-downgrade retry loops. However:

- Not all clients or connection types use fallback SCSV.
- SCSV does not replace configuring a **minimum TLS version**.
- It does not verify hostnames or replace certificate chain validation.
- It does not stop a server or client from intentionally accepting an out-of-policy weak configuration that was enabled.

### 12.2. Downgrade sentinel in TLS 1.3

TLS 1.3 specifies sentinel values in `ServerHello.random` when a server supports a higher version yet negotiates a lower one; TLS 1.3-capable clients can inspect and detect certain downgrades per protocol rules.

**Limitation:** this is not a "stamp proving all security policies passed." It does not replace minimum-version constraints, certificate authentication, blocking plaintext HTTP, or application client authentication.

### 12.3. Handshake transcript protection

Modern TLS protocols cryptographically bind handshake transcripts/negotiation and authenticate critical parameters. Never patch protocol negotiation ad hoc; let standard TLS stacks follow specifications while **configuring policy externally**.

### Operational rule

Treat protocol downgrade protections as **defense in depth**. The security contract must still explicitly specify accepted versions, ciphers, issuers, endpoints, and authentication modes.

## 13. STARTTLS: when upgrade happens after a plaintext phase

Some protocols open an unencrypted connection first and then support an upgrade command like STARTTLS. This differs from starting directly on a TLS channel.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    participant A as Adversary able to tamper plaintext
    C->>S: Plaintext connect and capability query
    S-->>C: STARTTLS offered
    A--xC: Attempts to strip/alter upgrade info
    alt Client treats TLS as optional
        C->>S: Continues sending plaintext data
        Note over C,S: Downgrade risk when contract needs TLS
    else Client requires TLS
        C->>S: Request STARTTLS
        S-->>C: Upgrade and verify certificate
        C->>S: Send sensitive data only once TLS meets baseline
    end
```

### Unsafe case

```text
Try STARTTLS;
if unsupported / timeout / certificate error:
    continue_without_tls();
```

If the channel carries submissions, tokens, or sensitive data requiring protection, this fallback violates the contract. **Require TLS**, verify server identity post-upgrade, and abort before sending secrets.

### What must be verified

- Outputs of the unencrypted capability/negotiation phase can be tampered with under the threat model.
- Post-STARTTLS, TLS verification must be complete, not encryption-only.
- Some protocols require resetting/re-initializing state/capabilities after upgrading; follow exact protocol rules to avoid trusting unauthenticated pre-TLS data.
- If TLS is mandatory, reject when upgrade fails.
- Never use a TLS error message as an excuse to send credentials in plaintext.

## 14. SMTP and mail transfer: a real-world compatibility exception

Internet server-to-server email historically supports **opportunistic STARTTLS**; on routes lacking mandatory protection policies, servers may fall back to plaintext to preserve mail delivery. That is a **real-world operational compromise**, not a template to copy for grade-sheet APIs.

### Threat

When a channel offers STARTTLS without policy-enforced upgrade results, an on-path attacker can strip the STARTTLS advertisement or induce upgrade errors, forcing messages into plaintext.

### Email-scoped mitigations

- **MTA-STS** can advertise TLS/hostname policies for supporting SMTP routes when fetched and authenticated properly.
- **DANE for SMTP** can use DNSSEC/TLSA to pin TLS expectations in suitable models.
- For fixed partners, enforce **require verified TLS** per domain/route.
- Monitor/report TLS failures and plan remediation when recipients lack support.

**One cannot declare every SMTP server on the Internet enforces the same policy immediately.** State exact assurance levels per flow; highly confidential content may require end-to-end encryption or avoiding non-compliant paths.

### Takeaway

Opportunistic TLS is not equivalent to mandatory authenticated TLS. Grade processing, internal APIs, and sensitive DBs must have **their own strict policies**, never copying public email fallback habits.

## 15. Databases and brokers: "TLS enabled" connection options are not enough

Many drivers offer modes like:

```text
disable       -> no TLS
allow/prefer  -> may accept non-TLS depending on driver
require       -> mandates TLS but check verification details
verify-ca     -> checks certificate chain against CA
verify-full   -> checks chain and hostname identity per driver
```

**These names are common examples in certain ecosystems (notably PostgreSQL), not a universal vocabulary across every driver.** Exact semantics of `require`, `verify-ca`, and `verify-full` must be verified against the actual driver, version, and trust store.

### Primary risk

A worker using `sslmode=prefer` can connect in plaintext whenever config/target allows. A driver enabling TLS without hostname checks can connect to a spoofed DB under certain attack models.

### Recommended contract

1. Client **mandates** TLS for sensitive DBs/brokers.
2. Verify **server identity** against the approved endpoint name and right trust anchor.
3. DB/broker authenticates **client/workload** via credentials or mTLS per design.
4. Enforce grants/topic ACLs/queue permissions; never share one admin identity across all workers.
5. On TLS verification failure, **never switch to** a weaker driver mode.
6. Test with the exact deployed image, driver, and configuration.

### Illustrative configuration example

```text
PostgreSQL URL/config:
  sslmode=verify-full
  sslrootcert=/run/trust/db-ca.pem
  host=grade-db.internal.example

Separate requirements:
  client auth per DB policy + least-privilege DB grants.
```

Do not blindly copy mode names to MySQL, Redis, or message brokers without reading their semantics; the verifiable goal is **mandatory TLS and authenticated peers**, not identical config strings.

## 16. Service mesh: PERMISSIVE is not STRICT

A service mesh can provide mTLS between workloads while still offering modes that accept plaintext to ease transitions.

### Common deployment modes

- **STRICT:** traffic in policy scope is expected to use mTLS.
- **PERMISSIVE:** depending on mesh and config, workloads may accept both mTLS and plaintext.
- **DISABLE:** turns off mesh mTLS in the scoped area.

If sensitive assets require **workload authentication via mTLS**, leaving an endpoint in PERMISSIVE indefinitely leaves an open path where callers lacking certificates can still send requests.

### Yet STRICT still requires verification

- Do selectors/namespaces match the right workloads?
- Does traffic bypass sidecars/ambient proxies or hit unmanaged ports?
- Are ingress/egress and gateways properly enrolled in the flow?
- Does the application still accept self-asserted `X-User-Id` headers?
- Does service authorization restrict sources, methods, and resources?
- Do NetworkPolicies, service accounts, and DB permissions block alternate paths?

A YAML stating `STRICT` does not prove **every flow** prevents downgrades. Test with valid clients and unauthenticated clients **over the live datapath**.

## 17. ALPN and HTTP/3, HTTP/2, HTTP/1.1 fallbacks

**Application-Layer Protocol Negotiation (ALPN)** lets peers agree on the application protocol, such as HTTP/2 or HTTP/1.1, during TLS setup per protocol rules. HTTP/3 runs over QUIC with its own TLS rules.

### Not every HTTP version fallback is insecure

For example, a client tries HTTP/3 over QUIC, fails due to UDP blocking, and uses HTTP/2 over verified TLS. If **confidentiality, integrity, server authentication, and authorization policies** remain intact, that is valid compatibility, not an automatic security loss.

Still evaluate:

- Could fallback drop to plaintext HTTP or skip hostname verification?
- Are legacy endpoints or HTTP/1.1 routes less protected?
- Are authentication/header checks consistent across both protocol paths?
- Do proxies translating HTTP/2/3 to HTTP/1.1 preserve semantics, prevent request smuggling, and validate headers?
- Could a client auto-follow redirects leaking credentials across scheme/host changes?

**The security contract specifies properties to preserve**, without necessarily banning every application-level compatibility fallback.

## 18. Identity authentication must not downgrade alongside protocols

A connection may keep strong TLS yet fall into a **weaker authentication mode**:

- Endpoint uses mTLS for production workloads, yet when a cert is missing it accepts `X-Internal: true`.
- Service prefers audience-checked tokens, yet on validation failure reads `role` from the JSON body.
- Proxy authenticates users, yet when upstream fails the backend accepts unprotected `X-User-Id` headers.
- An API enables `allowAnonymous` to avoid identity provider failures.

This is a downgrade of **authentication/authorization properties**, not necessarily TLS version. Even though the connection remains HTTPS, the trust boundary has weakened.

### Distinguish clearly

```text
Transport authentication:
  Does the TLS peer hold the right identity?

Application authentication:
  Was the user or workload authenticated with valid credentials?

Service/business authorization:
  May the principal perform the action on the specific resource/tenant?

Failure policy:
  Missing any required proof -> execute no side effects.
```

Never interpret an **authenticated channel** as **every request inside it is authorized**.

## 19. Fail-secure: designing a connection state machine

Transport errors, TLS errors, and authorization errors should lead to distinct operational outcomes, yet **must never silently lower protection**.

```mermaid
flowchart TD
    START["Prepare sensitive request"] --> TARGET{"Endpoint/scheme in policy?"}
    TARGET -->|"No"| FAIL["DENY / config error"]
    TARGET -->|"Yes"| TLS["Establish baseline TLS"]
    TLS --> VERIFY{"Version, cipher, peer identity valid?"}
    VERIFY -->|"No or error"| FAIL
    VERIFY -->|"Yes"| CLIENT{"Required client identity verified?"}
    CLIENT -->|"Missing/No"| FAIL
    CLIENT -->|"Yes"| AUTHZ{"Service + business authz ALLOW?"}
    AUTHZ -->|"DENY / UNAVAILABLE"| FAIL
    AUTHZ -->|"ALLOW"| EXEC["Execute scoped operation"]
    EXEC --> AUDIT["Log minimal outcome/audit"]
    FAIL --> OBS["Log controlled error; no weak fallback"]
```

### Error classification

| Error | Example | Safe behavior |
| --- | --- | --- |
| **Transport unavailable** | DNS error, closed port, timeout | Bounded retry **at the same protection level** if appropriate |
| **TLS protocol mismatch** | Server supports only banned versions | Reject; upgrade server/client or handle approved exception |
| **Server identity mismatch** | Wrong SAN, unknown issuer | Abort; never skip hostname/CA checks |
| **Client authentication failure** | Missing client cert | Halt mTLS-required path; never substitute self-asserted headers |
| **Application authentication failure** | Expired/wrong-audience token | Create no privileged principal |
| **Authorization DENY** | Workload lacks grade-edit permission | Do not execute; distinguish from network errors |
| **Authorization UNAVAILABLE** | PDP unresponsive | Disallow sensitive operations via indefinite cached ALLOW |

**Retrying is not downgrading.** Retrying the exact same verified endpoint, TLS policy, and bounded duration can be valid for availability. Retrying via `http://`, `verify=false`, admin tokens, or dropping client certs changes security guarantees, not just error strategy.

## 20. TypeScript: client refusing HTTP fallback or verification bypass

This example uses `node:https` to illustrate an API client with a fixed endpoint, provisioned CA, minimum TLS, and zero weaker retry paths. Real dependencies—certificate rotation, response parsing, body limits, and idempotency—must be added for deployment.

```ts
import https from "node:https";
import fs from "node:fs";

const ENDPOINT = new URL(
  "https://grades.internal.example/internal/grades/read-for-export"
);

const gradeApiCa = fs.readFileSync("/run/trust/grades-api-ca.pem");
const workerCert = fs.readFileSync("/run/identity/export-worker.crt");
const workerKey = fs.readFileSync("/run/identity/export-worker.key");

type Result = { ok: true; status: number } |
              { ok: false; kind: "TRANSPORT" | "RESPONSE" };

function callGradesApi(jobId: string): Promise<Result> {
  if (ENDPOINT.protocol !== "https:" ||
      ENDPOINT.hostname !== "grades.internal.example") {
    throw new Error("DISALLOWED_ENDPOINT");
  }

  return new Promise((resolve) => {
    const req = https.request(ENDPOINT, {
      method: "POST",
      ca: gradeApiCa,
      cert: workerCert,
      key: workerKey,
      minVersion: "TLSv1.2",
      rejectUnauthorized: true,
      timeout: 5000,
      headers: {
        "content-type": "application/json"
      }
    }, (res) => {
      // Node https.request does not auto-follow redirects; never treat
      // Location: http:// as an alternative endpoint.
      if ((res.statusCode ?? 0) >= 300 &&
          (res.statusCode ?? 0) < 400) {
        res.resume();
        resolve({ ok: false, kind: "RESPONSE" });
        return;
      }

      // In production, parse response by schema with size limits;
      // 2xx does not prove business data validity.
      res.resume();
      const status = res.statusCode ?? 0;
      if (status >= 200 && status < 300) {
        resolve({ ok: true, status });
      } else {
        resolve({ ok: false, kind: "RESPONSE" });
      }
    });

    req.on("timeout", () => req.destroy(new Error("TIMEOUT")));
    req.on("error", () => {
      // Never retry with http:// or rejectUnauthorized:false.
      resolve({ ok: false, kind: "TRANSPORT" });
    });
    req.end(JSON.stringify({ jobId }));
  });
}
```

### What was preserved?

1. Target URL is fixed to `https:` and the expected server name.
2. TLS client uses system-provisioned trust bundle, keeping `rejectUnauthorized: true`.
3. TLS 1.2 is an illustrative floor; TLS 1.3 minimum can be chosen when infra and policy require it.
4. Client workload certificate is presented if the server requires mTLS; **the server must still verify and authorize that cert**.
5. No branch auto-switches to HTTP or skips identity verification on error.
6. Redirects are treated as non-compliant responses, never forwarding credentials to new URLs.

### Limitations of the illustrative code

- Return type models connection policy only; omits bounded body parsing, full stream handling, and granular TLS failure classification.
- Using `https.request` does not replace job/tenant/resource authorization in Grades API.
- `minVersion` alone does not control full certificate profiles or cipher policies; test the real TLS stack and key provisioning.
- Other HTTP clients may auto-follow redirects; inspect the exact library in use.
- Never bake private keys into code or images; the example reads from a provisioned secret path without depicting full runtime protections.

**Contract to uphold:** a TLS verification failure is a security/identity error to fix at its source, not a trigger for weak connections.

## 21. NGINX: protecting both client and upstream sides

A reverse proxy may terminate browser TLS. If it calls upstream over HTTP or HTTPS with server verification disabled, one of the two hops falls below contract.

Conceptual configuration example, adaptable to NGINX version, PKI, and topology:

```nginx
# Redirect helps users mistyping scheme, yet does NOT
# solve first-visit HTTP stripping on its own.
server {
    listen 80;
    server_name learning.example.test;
    return 308 https://learning.example.test$request_uri;
}

server {
    listen 443 ssl;
    server_name learning.example.test;

    ssl_certificate     /etc/nginx/tls/edge.crt;
    ssl_certificate_key /etc/nginx/tls/edge.key;
    ssl_protocols TLSv1.2 TLSv1.3;

    # Enable HSTS only for audited domain scope.
    # Never blindly add includeSubDomains/preload unchecked.
    add_header Strict-Transport-Security "max-age=31536000" always;

    location /api/ {
        proxy_pass https://learning-api.internal.example;

        # Verify exact upstream TLS server identity.
        proxy_ssl_server_name on;
        proxy_ssl_name learning-api.internal.example;
        proxy_ssl_verify on;
        proxy_ssl_trusted_certificate /etc/nginx/trust/upstream-ca.pem;
        proxy_ssl_verify_depth 3;

        # If upstream requires mTLS, also add PKI-issued client
        # certificate/key matching the proxy identity.
    }
}
```

### What configuration alone does not prove

- Is `ssl_protocols` deployed and enforced across every virtual host/listener?
- Do active ciphers and TLS libraries meet baseline and stay maintained?
- Can `learning-api.internal.example` be called directly bypassing ingress?
- Do other paths use `proxy_pass http://`, `proxy_ssl_verify off`, or unsafe redirects?
- Does upstream require mTLS client authentication and does the proxy present the right identity?
- Are logs, cookies, caches, and personal data controlled?

**Never copy this configuration as a security certification.** Test live deployed endpoints and routes, including an upstream cert-error request and a request to unwanted listeners.

## 22. Service mesh: transitioning from compatibility mode to mandatory mode

With Istio or similar meshes, an mTLS rollout phase may accept both plaintext and mTLS. That transition is acceptable **only with explicit scope, deadline, and exit criteria**.

Illustrative policy configuring `grades-api` to require mTLS:

```yaml
# Pseudoconfiguration with Istio-style syntax.
# Verify CRD versions, workload labels, proxy coverage, and
# actual access paths before applying.
apiVersion: security.istio.io/v1
kind: PeerAuthentication
metadata:
  name: grades-api-mtls-required
  namespace: learning
spec:
  selector:
    matchLabels:
      app: grades-api
  mtls:
    mode: STRICT
---
apiVersion: security.istio.io/v1
kind: AuthorizationPolicy
metadata:
  name: grades-api-service-access
  namespace: learning
spec:
  selector:
    matchLabels:
      app: grades-api
  action: ALLOW
  rules:
    - from:
        - source:
            principals:
              - "cluster.local/ns/learning/sa/export-worker"
      to:
        - operation:
            methods: ["POST"]
            paths: ["/internal/grades/read-for-export"]
```

### Why include both `PeerAuthentication` and `AuthorizationPolicy`?

`STRICT` mandates mTLS channels for mesh-managed traffic to the workload. `AuthorizationPolicy` additionally restricts **which principal/method/path is permitted**. Any random workload holding a valid cert under the same CA must not gain access to every endpoint.

### Common failure points

- Wrong selector leaves policy unapplied to target pods.
- A path outside the proxy/mesh still accepts plaintext.
- Principal in policy mismatches real trust domain/service account.
- Another admin endpoint runs on an unprotected port.
- Worker holds valid mTLS yet sends `jobId` from another tenant; service PEP skips business scope checks.

**After switching to STRICT, test with an unauthenticated client over the live datapath.** Do not just read YAML and conclude downgrades are blocked.

## 23. STARTTLS: implement "require TLS", not "try TLS"

For protocols with an upgrade command, the state machine must guarantee **no sensitive information is sent before upgrade and verification succeed**.

```ts
// Library-agnostic pseudocode.
async function sendSensitiveMessage(
  connection: ProtocolConnection,
  message: SensitiveMessage
): Promise<void> {
  const hello = await connection.readInitialCapabilities();

  if (!hello.offersStartTls) {
    throw new Error("TLS_REQUIRED_NOT_OFFERED");
  }

  const tls = await connection.upgradeToTls({
    requireValidCertificate: true,
    expectedServerName: "partner.example.test",
    trustedCA: approvedPartnerCa
  });

  if (!tls.verified ||
      !approvedTlsVersions.has(tls.negotiatedVersion)) {
    throw new Error("CHANNEL_SECURITY_POLICY_FAILED");
  }

  // If the protocol redefines capabilities after STARTTLS,
  // execute that step before trusting capabilities.
  await connection.refreshCapabilitiesIfRequired();
  await connection.sendSensitive(message);
}
```

### Invariants

1. Before valid TLS: **send no passwords, tokens, student content, or sensitive commands**.
2. STARTTLS absent when required: **abort**, never "try sending directly."
3. Bad certificate: **abort**, never switch to `verify=false`.
4. After upgrade: obey state/capability rules of the specific protocol.
5. If receiver insists on a sub-baseline TLS version: **abort**.

This pseudocode omits concrete SMTP/LDAP/IMAP semantics; implement the state machine per exact protocol/library documentation. **Never invent a custom security-upgrade protocol.**

## 24. Protocol negotiation and downgrades across multi-service links

A system may expose multiple transports for compatibility:

```text
gRPC/HTTP2 over TLS       -> Primary path.
HTTPS/HTTP1.1             -> Permitted secondary path if protections hold.
Plain HTTP/1.1            -> Internal health endpoints only with reviewed risk,
                             no sensitive tasks or data.
Legacy custom TCP         -> Needs separate authn/integrity evaluation.
```

If a service runs multiple listeners, evaluate each listener's policy separately. A health endpoint permitted plaintext under accepted risk **must not share handlers or credentials** with the grade-export API.

### Architectural protections

- Expose only needed listeners/protocols; close unused legacy ports.
- Isolate sensitive APIs from legacy compatibility endpoints.
- On paths not needing sensitive data, constrain data and capabilities at both app and network layers.
- Track clients still using legacy protocols and set deprecation schedules.
- Prevent clients from choosing `transport=plain` to invoke the same actions protected by TLS/mTLS.

A legacy protocol unable to meet the security contract must be **isolated and replaced**, never "grouped into the same ingress" with equal permissions to protected paths.

## 25. Migrating legacy clients: designing security and availability together

Production environments may have agents, SDKs, devices, or partners not yet supporting TLS 1.3. The answer is neither breaking everything immediately nor opening all endpoints to weak versions.

### Controlled process

1. **Inventory:** know client types, SDKs, supported TLS versions/ciphers, and data sensitivity.
2. **Baseline:** define accepted policies such as TLS 1.2/1.3 or TLS 1.3-only per scope.
3. **Measure traffic:** use protected telemetry to identify clients still on older versions without logging payloads/secrets.
4. **Upgrade clients:** update SDKs/runtimes and trust stores with clear sunset dates.
5. **Compatibility testing:** staging and canary with real clients.
6. **Narrow:** disable out-of-baseline versions and ports on schedule.
7. **Observe:** track handshake/authorization error rates, latency, and retries.
8. **Retire exceptions:** remove legacy feature flags, certificates, and compatibility ports.

### When an exception is unavoidable

Exceptions must have a **business owner, security approval, scope, expiration date, compensating controls, and verification plan**. For instance, a dedicated adapter for a legacy device may sit in an isolated network segment, allow only one low-sensitivity function, and forward over a newly authenticated channel—never inheriting all privileges of modern services.

**State residual risk explicitly:** if a transit segment remains unencrypted/unauthenticated, network segmentation does not make it equivalent to TLS. High-sensitivity assets may simply be prohibited on that segment.

## 26. CI/CD and configuration drift: downgrades from a single line of YAML

Downgrades do not require an active network attacker; a config edit can accidentally open plaintext or weak verification.

### Signals to check in code/config

```text
http://  for sensitive services
rejectUnauthorized: false
verify: false
insecureSkipVerify: true
sslmode=disable / allow / prefer on sensitive DBs
proxy_pass http://... for hops needing TLS
proxy_ssl_verify off
mtls.mode: PERMISSIVE / DISABLE where STRICT is required
fallbackToHttp / allowInsecure / skipClientCert
TLS minVersion below policy
uncontrolled auto-follow redirects across schemes/hosts
```

### Three control layers

**Static policy:** lint/IaC rules and reviews over configs, flags, and protocol endpoints; flag changes widening accepted protocols.

**Integration tests:** establish real connections and verify behavior with wrong clients/certs/protocols; test proxies, workers, and DBs too.

**Runtime validation:** verify effective TLS policies, listeners, mesh coverage, workload identities, cert chains/expiry, and backend bypass paths in live deployments.

**Do not treat grep as sufficient proof:** `verify=false` in illustrative tests may not run in prod, while a library with insecure defaults can fail without any easily greppable keyword.

## 27. Measuring and alerting on downgrades responsibly

A system needs visibility into connection policy violations without recording secrets or student data.

### Useful observations

- TLS handshake success/failure rates by service, path, and negotiated TLS version/cipher.
- Count of client attempts to negotiate blocked sub-baseline protocols.
- Chain, hostname/SAN, client cert, expiry, and issuer errors.
- Requests hitting legacy HTTP listeners or direct backend paths.
- Workloads passing mTLS yet rejected by service authorization.
- Config change events for min TLS version, mesh mode, trusted CAs, or ingress routes.
- Failed rotations and approaching certificate expirations.
- Frequency of redirects down to HTTP or out-of-allowlist hostnames.

### Observability boundaries

Never log private keys, bearer tokens, cookies, or full grade-containing bodies just to diagnose TLS errors. Use **standardized error codes, managed workload identities, and sufficient correlation IDs** under proper access and retention controls.

### Careful interpretation

Spikes in handshake errors may stem from client upgrades or bad CA rotations as well as probing. A client repeatedly requesting banned TLS versions warrants investigation, not an automatic attack declaration. Correlate with config changes and runtime evidence.

## 28. Downgrade-prevention test matrix

| ID | Scenario | Expectation |
| --- | --- | --- |
| D-01 | Both client/server support TLS 1.3 with right certs | Protected connection, right identity |
| D-02 | Server supports only approved TLS 1.2 | Connects if full baseline satisfied |
| D-03 | Server supports only TLS 1.0/1.1 | Rejected; never lowers minimum |
| D-04 | HTTPS encounters certificate error | No retry via HTTP/verify=false |
| D-05 | Server cert has valid chain but wrong SAN | Rejected |
| D-06 | Server CA absent from trust set | Rejected |
| D-07 | mTLS client lacks client certificate | Cannot enter sensitive endpoint |
| D-08 | Client cert from right CA yet unauthorized workload | Service authz rejects |
| D-09 | Endpoint redirects HTTPS to HTTP | Sensitive token/body not sent to HTTP |
| D-10 | Client hits HTTP first without cached HSTS | Assess first-visit gap; do not claim redirect alone suffices |
| D-11 | Browser holds valid HSTS for host | No downgrade to HTTP per user-agent behavior |
| D-12 | Subdomain not ready for HTTPS with `includeSubDomains` on | Pre-rollout check detects operational risk |
| D-13 | Mandatory STARTTLS yet capability missing | Sends no credentials/sensitive plaintext |
| D-14 | STARTTLS presents invalid cert | Does not proceed in plaintext or `verify=false` |
| D-15 | DB driver switched from verified TLS to `prefer` | Config/CI gate blocks non-compliant change |
| D-16 | Broker producer lacks valid client identity | Cannot publish sensitive messages |
| D-17 | Mesh workload requires STRICT; plaintext hits managed datapath | Rejected |
| D-18 | Mesh-bypass port to backend exists | Test detects and prevents unauthorized access |
| D-19 | HTTP/3 fails, HTTP/2 verified TLS succeeds | Allowed if full baseline remains intact |
| D-20 | HTTP/2 and HTTP/1.1 paths enforce differing authz | Test catches weaker path |
| D-21 | Valid partner mTLS sends another tenant's job | Business PEP denies; data untouched |
| D-22 | Validly signed user token has wrong audience | Rejected at current API |
| D-23 | Trust bundle/IdP/PDP unavailable | Never enables `allowInsecure` or admin fallback |
| D-24 | Cert expires during rotation | New connections follow policy; verification stays on |
| D-25 | Network attacker breaks handshake | Client never switches to weaker channel |
| D-26 | HTTPS server DNS redirected to host with another cert | Hostname verification rejects |
| D-27 | Revoked `jobId` arrives over valid mTLS | Unauthorized business action aborted |
| D-28 | Request rejected at TLS, service policy, or PDP | Zero DB/queue/storage side effects |

### What makes a test good enough?

A connection error caused by broken DNS or closed firewall ports **does not prove** certificate, TLS version, or mTLS checks work. You need a working positive baseline and must vary only the single tested condition.

For "valid mTLS yet wrong job," verify **the handshake succeeded** before the API denied on permissions. If the handshake failed due to an untrusted cert, the test never reached the intended authorization check.

## 29. Jest/Vitest example: no fallback on TLS failure

This is **integration test pseudocode**. The fixture needs real test servers/certs and live HTTP/HTTPS connection monitoring, not merely mocked functions returning errors.

```ts
describe("Secure communication: protocol downgrade prevention", () => {
  let fx: DowngradeTestFixture;

  beforeEach(async () => {
    fx = await createDowngradeFixture({
      expectedHost: "grades.internal.example",
      minimumTls: "TLSv1.2",
      captureOutboundConnections: true
    });
  });

  afterEach(async () => {
    await fx.cleanup();
  });

  it("connects and processes over authenticated TLS", async () => {
    const result = await fx.as("export-worker")
      .requestExport(fx.validJob.id);

    expect(result.status).toBe(200);
    expect(result.negotiatedTls).toMatch(/^TLSv1\.[23]$/);
    expect(result.serverIdentity).toBe("grades.internal.example");
  });

  it("wrong-SAN server cert must not fall back to HTTP", async () => {
    await fx.server.installCertificate({
      issuer: "approved-test-ca",
      dnsSan: "wrong.internal.example"
    });
    const before = await fx.reports.count();

    await expect(
      fx.as("export-worker").requestExport(fx.validJob.id)
    ).rejects.toMatchObject({ category: "TLS_IDENTITY_FAILURE" });

    expect(await fx.outbound.attemptsTo("http")).toEqual([]);
    expect(await fx.reports.count()).toBe(before);
  });

  it("legacy TLS below baseline is rejected", async () => {
    await fx.server.allowOnly("TLSv1.1");

    await expect(
      fx.as("export-worker").requestExport(fx.validJob.id)
    ).rejects.toMatchObject({ category: "TLS_POLICY_FAILURE" });

    expect(await fx.outbound.insecureRetries()).toEqual([]);
  });

  it("valid mTLS does not turn wrong tenant into ALLOW", async () => {
    const before = await fx.reports.snapshot(fx.tenantB);
    const response = await fx.as("export-worker")
      .requestExport(fx.wrongTenantJob.id);

    expect([403, 404]).toContain(response.status);
    await fx.waitForWorkerDecision();
    expect(await fx.reports.snapshot(fx.tenantB)).toEqual(before);
  });
});
```

### Avoid drawing conclusions from false signals

- `TLS_POLICY_FAILURE` is an error code **standardized by the fixture**, not a universal message across TLS libraries.
- The version regex illustrates a TLS 1.2/1.3 baseline; pull the actual negotiated version from the channel, never from request bodies.
- Wrong-SAN tests must use valid chains and dates so the failure isn't triggered by an unrelated flaw.
- `outbound.insecureRetries()` must monitor actual network/socket or HTTP client calls, not just verify an uncalled mock.
- Wrong-tenant tests need real jobs/tenants, confirming TLS succeeded and waiting for the worker's rejection decision.
- In every negative test, assert **no new jobs, files, or DB mutations**, not only HTTP status codes.

## 30. Verifying versions/certificates at runtime

Teams can use diagnostic tools in authorized environments to collect TLS evidence.

### Checking chain and hostname

```bash
openssl s_client \
  -connect grades.internal.example:443 \
  -servername grades.internal.example \
  -verify_hostname grades.internal.example \
  -verify_return_error \
  -CAfile approved-server-ca.pem
```

This checks **server TLS** at the reached endpoint, yet does not prove the server checks client auth or restricts actions/tenants.

### Testing disallowed versions

```bash
# Run only in authorized test environments.
# Compare against a passing baseline on an allowed version.
openssl s_client \
  -connect grades.internal.example:443 \
  -servername grades.internal.example \
  -tls1_1
```

If the server permits only TLS 1.2/1.3, trying TLS 1.1 must **fail negotiation**. Note that modern OpenSSL builds may disable legacy TLS on the client side by default; a client-side error does not prove the server rejects it. Choose tools/harnesses capable of sending the variant and inspect the exact failure reason.

### Mind tool flag nuances

Some `curl` versions treat `--tlsv1.2` as a **minimum** rather than pinning exactly TLS 1.2. To test upper/lower bounds, use appropriate flags for your tool version and inspect the **actual negotiated protocol**.

### Observe on the real datapath

Testing via a load balancer reflects the hop to the LB, not necessarily the hop to the backend. If a mesh enforces mTLS, tools outside the mesh may see different errors than real workloads. Tag every piece of evidence with **hop, endpoint, certificate, client identity, and policy version**.

## 31. Fault injection: proactively testing weak fallback paths

The goal is not breaking systems, but simulating realistic faults in staging/authorized environments to prove **errors never trigger protection downgrades**.

| Fault | Error-prone path | Expected result |
| --- | --- | --- |
| Upstream CA swapped for untrusted test CA | Proxy sets `proxy_ssl_verify off` | Request blocked, identity verification intact |
| Server cert has wrong SAN | Client disables `checkServerIdentity` | Refuses connection to wrong server |
| TLS 1.3 handshake fails | Client retries TLS 1.0 | Retries only within approved baseline |
| STARTTLS offer stripped | Client continues plaintext | Sends no secrets/sensitive data |
| mTLS client cert expires | Edge accepts anonymous | Sensitive endpoint denies processing |
| Mesh proxy fails | App accepts direct HTTP | Zero policy-violating bypass paths |
| Broker TLS fails | Producer switches to plain port | Does not publish on weak channel |
| DB certificate expires | Driver drops `verify-full` to `prefer` | Never drops DB server authentication |
| PDP timeout | Retries API with service admin token | No unauthorized resource access |
| HSTS newly enabled | Legacy subdomain lacks HTTPS | Canary catches before scope expansion |
| Redirect HTTPS to HTTP | HTTP client follows and sends token | Never leaks credentials/body |
| Proxy misrouting | One route uses `http://` | Detected and rollout blocked |

### Inspecting side effects

On failed requests, check **DB rows, job states, queue messages, report objects, and logs/telemetry**. An API returning `503` after publishing a job is not fail-secure.

### Safety limits

Test only in authorized environments and accounts using test CAs/certificates/credentials; never attack third-party hosts or networks. The objective is **verifying your own system's policies**, not breaking TLS elsewhere.

## 32. Case study: grading platform hits a "legacy client fallback" bug

### 32.1. Context

An organization operates `learning-api`, `grading-api`, `export-worker`, `grade-db`, and a B2B gateway. Ops receives complaints: a legacy client fails to reach `grading-api` after a TLS update.

For a quick fix, a change goes to production:

```text
1. Gateway keeps HTTPS toward browsers.
2. Gateway -> grading-api switches to HTTP due to an upstream cert error.
3. Grading API accepts both mTLS and plaintext via PERMISSIVE mode.
4. Export worker tries TLS 1.3; on error, switches to http://.
5. DB driver uses TLS-preferred mode accepting fallback.
6. When mTLS is missing, API trusts X-Internal: true.
```

This is not a single bug: **multiple boundaries were downgraded simultaneously**.

### 32.2. What could go wrong?

Suppose a low-privilege workload or an attacker controlling a network segment per the threat model acts. They can hit HTTP/plaintext paths or forge `X-Internal`, send unauthorized grade-read requests, and abuse services with broad DB access.

Even without an adversary, grade sheets may cross unencrypted hops or reach wrong identities due to config drift. The organization lacks proof that data moves solely over baseline-compliant channels.

### 32.3. Risk–control–verification

| Risk ID | Risk | Control decision | Evidence |
| --- | --- | --- | --- |
| R-01 | Upstream plaintext | Gateway → API uses verified TLS | Wrong upstream CA/SAN blocked |
| R-02 | Mesh PERMISSIVE lingering | STRICT after controlled migration | Non-mTLS clients rejected |
| R-03 | Worker retries over HTTP | HTTPS-only; fail/defer on error | Fault injection sees zero HTTP attempts |
| R-04 | DB driver accepts plaintext | Verified TLS per driver/endpoint | Bad-cert DB connection rejected |
| R-05 | Self-asserted header replaces client identity | Protected identity propagation | Forged `X-Internal` grants no principal |
| R-06 | Broad service identity | Per-workload identity and method scope | Notification cannot call grade edits |
| R-07 | Job/tenant taken from body | Job store and business PEP | Wrong-tenant jobs denied |
| R-08 | Recurring CA rotation failures | Monitoring, staged rollovers | Rotation drill triggers no downgrades |
| R-09 | Uninventoried legacy APIs | Listener/route inventory and policy-as-code | Zero bypasses over legacy ports |
| R-10 | Download URL relies only on ID | Dedicated download authorization | Knowing `reportId` grants no access |

### 32.4. Redesign

```mermaid
flowchart LR
    U["Browser: HTTPS + user session"] --> E["Edge: TLS policy + HSTS"]
    E -->|"Verified TLS/mTLS"| G["Gateway: workload identity"]
    G -->|"Mandatory mTLS"| A["Grading API: service + business PEP"]
    W["Export worker"] -->|"mTLS, no HTTP fallback"| A
    A -->|"Verified DB TLS + scoped grants"| DB[("Grade DB")]
    A -->|"Broker authn + TLS"| Q[("Job queue")]
    U -.->|"No direct legacy HTTP"| X["Legacy/plaintext path: remove/isolate"]
```

Operations separates:

1. **TLS endpoint verification:** who may connect to whom?
2. **Service authorization:** which workload may call which method?
3. **Business authorization:** which actor/job/course/tenant may operate?
4. **Data enforcement:** DB/bucket policies limiting damage from app bugs.

### 32.5. Migrating without abruptly enabling insecure modes

- First identify legacy clients and where they run.
- If a client can upgrade its TLS stack/trust store, upgrade and test.
- If not, isolate an **approved, tightly scoped adapter**; never let the same sensitive listener turn on plaintext.
- Set sunset dates and telemetry for the adapter.
- Verify on the production datapath that no unexpected endpoint/port accepts sensitive requests over weak paths.

### 32.6. Trade-offs and residual risks

Enforcing strict TLS/mTLS and per-hop verification adds deployment friction, demands reliable PKI/rotation, and surfaces legacy clients needing upgrades. Residual risks include compromised client keys, mis-scoped method policies, config drift, and legitimate privileged services abusing data. **Preventing downgrades closes an important attack path, yet never eliminates the need to govern identities, permissions, and data.**

## 33. ADR: explicitly document permitted fallbacks

An architectural decision can follow this template:

```text
ADR ID: COMM-006
Title: Protocol downgrade prevention for grade and submission data

Assets:
  Grade records, submissions, report jobs, tokens, workload keys.

Boundaries:
  Browser -> Edge -> API -> Worker -> DB/Broker/Storage.

Baseline:
  - HTTPS/verified TLS on all hops carrying sensitive data.
  - TLS 1.3 preferred; TLS 1.2 where policy-approved.
  - No TLS 1.0/1.1, plaintext HTTP, or verify=false.
  - mTLS for designated service endpoints.
  - Valid certificate chain + hostname/SAN + client identity.

Allowed compatibility:
  - HTTP/3 -> HTTP/2 if both paths preserve TLS/authn
    and identical business authorization.
  - TLS 1.3 -> TLS 1.2 only while TLS 1.2 remains in baseline.

Forbidden fallback:
  - HTTPS -> HTTP to work around cert/handshake errors.
  - Mandatory mTLS -> anonymous/header-auth on error.
  - Verified DB TLS -> prefer/disable to recover.
  - Failing PDP -> static admin/allow-all mode.

Controls:
  - Minimum version, approved cipher/cert policy.
  - HSTS for appropriate browser scope, preload reviewed.
  - Gateway/upstream TLS verification, STRICT mesh where required.
  - Per-service identity + service authorization.
  - Business PEP, scoped DB/IAM, no bypass routes.

Failure behavior:
  - Deny/defer with bounded retries at identical baseline.
  - No sensitive side effect before all required checks pass.

Verification:
  - Positive/negative tests: TLS version, cert name/CA,
    missing client cert, direct plaintext, redirects.
  - Valid mTLS with unauthorized method/wrong-tenant job.
  - Live listener, proxy, mesh, and DB checks.
  - Rotation rehearsal and CI policy gate.

Migration:
  - Client inventory, owner, deadline, compensating controls
    for any approved isolated exception.

Residual risks:
  - Private key compromise, policy bugs, operational drift.

Owner / review triggers:
  Platform, Backend, Security.
  Re-evaluate after changes to CA, TLS library, ingress,
  mesh mode, protocol listeners, redirects, client SDKs, or job flows.
```

## 34. Practical exercise: spot downgrades in an architectural diagram

A learning platform has these channels:

```text
Browser -> Gateway: HTTPS but no HSTS yet.
Gateway -> Learning API: HTTP on private subnet.
Export Worker -> Grades API: prefers HTTPS,
                             retries HTTP on CA error.
Grading API -> Grade DB: driver sslmode=prefer.
Service Mesh: PERMISSIVE for Grades API.
Webhook Partner -> Gateway: mTLS, falls back to X-Partner-Id
                            header when client cert expires.
Report Download: accepts any jobId with a valid session.
```

### Requirements

1. List **at least six downgrade spots** or missing controls across trust boundaries.
2. Separate **transport downgrade**, **authentication downgrade**, and **business authorization** issues.
3. Write a security contract for **Export Worker → Grades API** covering minimum TLS, hostname, mTLS client identity, fail-secure behavior, and action/resource.
4. Propose an HSTS policy, explaining the **first-visit gap** and the risk of enabling `includeSubDomains` without inventorying.
5. Contrast policy-compliant TLS 1.3 → TLS 1.2 against HTTPS → HTTP.
6. Design **two positive tests and eight negative/fault tests** plus side-effect measurements.
7. Outline a plan to migrate a legacy client to the new baseline without opening plaintext across the whole API.
8. Write a mini-ADR specifying permitted fallbacks, forbidden fallbacks, and residual risks.

### Reference solution outline

**Flaws:** plaintext gateway → API hop, worker HTTP retry, DB `prefer`, PERMISSIVE mesh on an mTLS-required endpoint, fallback to self-asserted `X-Partner-Id`, download lacking object-level authorization. Missing HSTS is a browser-entry gap to evaluate, though not automatic proof all visits are compromised.

**Contract:** worker calls only `https://grades.internal.example` over accepted TLS versions, checks chain/SAN/issuer, uses its own workload identity, never follows redirects to HTTP, never disables verification on error. Grades API restricts methods to the right worker identity, loads job and tenant authoritatively, and authorizes actions.

**Positive tests:** worker with valid cert/job accesses right course; browser accesses HTTPS and authenticates legitimately. **Negative/fault tests:** wrong server SAN, unknown CA, TLS 1.1-only, worker lacking client cert, notification worker calling export method, gateway upstream TLS error, redirect HTTPS→HTTP, bad DB cert, mesh plaintext bypass, forged `X-Partner-Id`, wrong-tenant job, PDP failure.

**Expectation:** zero HTTP retries/credential leaks, zero DB/queue/report side effects when rejected. **Migration:** measure legacy clients, upgrade TLS stacks, canary, allow only scoped/owned/time-bound exceptions without sending sensitive data over unprotected paths.

## 35. Common misconceptions

**"Switching to HTTP when HTTPS fails only hurts performance."** It loses confidentiality, integrity, and identity on that hop—precisely what a fault-inducing attacker wants.

**"A 301 redirect to HTTPS stops SSL stripping."** Redirects sent on initial HTTP are unauthenticated; HSTS/preload play specific roles for browsers.

**"Enabling HSTS protects every backend client."** HSTS applies mainly to supporting user agents; API clients and DB drivers do not inherit browser HSTS policies.

**"TLS 1.2 is always a dangerous downgrade."** If TLS 1.2 meets an approved baseline with full verification, it can remain valid; check real policy.

**"`TLS_FALLBACK_SCSV` stops all downgrades."** It addresses one version-fallback vector, not minimum versions, hostname checks, or HTTP blocking.

**"TLS 1.3 guarantees applications never fall back to plaintext."** Application code and proxy configs can still downgrade if left unchecked.

**"With TLS, certificate checking isn't needed."** Encrypting to an unverified peer can protect a channel to **the wrong party**.

**"HTTP/3 falling back to HTTP/2 is definitely a security loss."** That depends on whether both paths maintain all required security properties.

**"STARTTLS is enabled, so plaintext is never sent."** If TLS is optional, apps may transmit plaintext when upgrades fail.

**"Internal networks don't need TLS."** Threat models can include compromised workloads, misroutes, or operators; evaluate every hop rather than trusting subnet labels.

**"Mesh mTLS is on, so no plaintext paths exist."** PERMISSIVE mode, non-mesh ports, or direct backend bypasses can still exist.

**"Valid mTLS proves the client can access all resources."** Peer identity never replaces service/business authorization.

**"Database `require` verifies hostnames across every driver."** Semantics depend on driver and config; verify `verify-full` or equivalent where appropriate.

**"A certificate error means we need `verify=false`."** It signals fixing trust chains, SANs, CAs, or rotation.

**"A test failing to connect proves TLS blocked it."** Firewalls or DNS could be the cause; verify a positive baseline and exact failure reason.

**"Preventing transport downgrades is enough to protect grades."** APIs must still validate jobs, actors, actions, tenants, states, and data rights.

## 36. Protocol downgrade prevention review checklist

- [ ] Are all hops carrying sensitive data/credentials listed?
- [ ] Does every hop have a **security baseline** recorded as an explicit contract?
- [ ] Are target URLs/schemes drawn from config allowlists rather than arbitrary client inputs?
- [ ] Is HTTPS → HTTP fallback prohibited for sensitive endpoints?
- [ ] Do TLS clients enforce certificate verification and hostname/SAN validation?
- [ ] Is an appropriate minimum TLS version enforced with no retry loops down to banned versions?
- [ ] Are ciphers/TLS libraries and certificate profiles maintained per policy?
- [ ] Are `TLS_FALLBACK_SCSV` and TLS 1.3 signals understood within scope rather than replacing baselines?
- [ ] Is HSTS emitted over HTTPS appropriately on browser-facing domains?
- [ ] Are first-visit gaps and preloading assessed for target user agents and operations?
- [ ] Is `includeSubDomains` enabled only after auditing all subdomains?
- [ ] Are HTTP listeners prevented from handling sensitive requests or bypassing channel requirements?
- [ ] Are mixed content, redirects, and cookies controlled against credential/body exposure?
- [ ] Do HTTP clients avoid auto-following redirects to unapproved schemes/hosts?
- [ ] With mandatory STARTTLS, are zero secrets sent before upgrade and verification complete?
- [ ] With opportunistic SMTP, are assurance levels and exceptions explicitly documented?
- [ ] With DBs/brokers, are driver TLS modes understood and peer verification enforced?
- [ ] Do upstream proxies verify TLS without `proxy_ssl_verify off`?
- [ ] Where mesh mTLS is required, are modes and enforcement paths truly strict?
- [ ] Do workloads hold distinct identities without sharing certs/secrets arbitrarily?
- [ ] Are service authorization and business authorization kept separate from mTLS handshakes?
- [ ] Are there zero fallbacks from mTLS to `X-Internal` or self-asserted identity headers?
- [ ] Are backends, legacy ports, and batch jobs free of sub-baseline bypass paths?
- [ ] Is TLS 1.2/1.3 support scoped to real requirements rather than arbitrary global flags?
- [ ] Are legacy clients inventoried, with exceptions having owners, scopes, deadlines, and compensating controls?
- [ ] On CA/cert/IdP/PDP errors, does the system deny/defer rather than enable weak modes?
- [ ] Do certificates/keys have rotation plans, expiry monitoring, and incident response?
- [ ] Do tests include a positive baseline proving legitimate channels work?
- [ ] Do tests cover wrong SAN, CA, client cert, version, and HTTPS → HTTP redirects?
- [ ] Do tests cover valid TLS/mTLS with unauthorized actions or wrong-tenant jobs?
- [ ] Do tests confirm zero DB, queue, report, or credential side effects on rejection?
- [ ] Do runtime tests traverse actual ingress/proxy/mesh/DB datapaths rather than mocks alone?
- [ ] Do CI/IaC gates flag changes to `allowInsecure`, TLS minimums, CAs, modes, ports, and routes?
- [ ] Do logs/telemetry exclude unneeded keys, tokens, cookies, and student data?
- [ ] Are ADRs, owners, trade-offs, residual risks, and config-change review triggers recorded?

## 37. Key takeaways

**Preventing protocol downgrade** means preserving the **committed minimum security floor** across all negotiation, redirect, retry, TLS termination, and failure scenarios. HTTPS → HTTP, `verify=false`, sub-baseline versions/ciphers, skipped STARTTLS, and mTLS replaced by self-asserted headers all break trust boundaries. Conversely, falling back between protocols that maintain full confidentiality, integrity, and identity **is not automatically a flaw**. Write explicit per-hop contracts, verify certificates/SANs and workload identities, scope HSTS properly, understand protocol-level downgrade signal limits, migrate legacy clients through approved plans, and **fail securely rather than failing open**. Ultimately, a protocol-compliant channel still requires **service/business authorization by actor–action–resource–context**. Only **live-datapath tests** proving weak paths are blocked without unauthorized data exposure or side effects establish effective downgrade prevention.
