# Mutual Channel Authentication

## 1. Encrypted channels that still connect to the wrong party

A learning platform runs a submission API, a grading service, and a transcript export worker. Teams turned on HTTPS to "protect traffic in transit." One developer writes an HTTP client to call the grading system:

```ts
// ANTI-PATTERN: disabling server verification in a Node.js HTTPS client.
import https from "node:https";
https.request("https://grades.internal.example", {
  rejectUnauthorized: false // NEVER use in real deployments.
});
```

In another environment, `grades-api` accepts all requests from the internal network; simply reaching the right port causes the service to treat the caller as a trusted worker. The result is two distinct vulnerabilities:

1. **The worker is unsure it is talking to the right server** because server identity verification was disabled.
2. **The server is unsure which workload is calling** because it relies solely on the request arriving from the internal network or carrying self-asserted headers.

Encryption helps, but it is not enough. Sending sensitive data to a spoofed endpoint, or letting an unauthenticated client hit an internal API, still risks exposing grades and manipulating results.

**Mutual channel authentication** means both sides of a communication must verify **the exact identity of the opposite party according to role, purpose, and threat model**, rather than trusting IP addresses, DNS, network location, or strings sent inside a request. In TLS, server authentication is standard; with **mutual TLS (mTLS)**, both client and server present proof of identity during the TLS handshake. For typical browser/API clients, the client side can be authenticated **at the application layer** via sessions or tokens over a server-authenticated TLS channel.

This lesson belongs to the **Secure communication** chapter of module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`. It supports applying **least privilege, secure defaults, defense in depth, and fail-secure error handling**, while identifying trust boundaries, reducing attack surfaces, and evaluating architecture before deployment.

### Learning objectives

After this lesson, you can:

1. Explain the difference between **channel encryption**, **mutual identity authentication**, and **business authorization**.
2. Describe how TLS authenticates servers and how mTLS adds client authentication, as well as when to use each model.
3. List certificate verification conditions: **trust anchor, certificate chain, expected identity, SAN, validity period, key usage, and revocation policy**.
4. Analyze risks when TLS terminates at a proxy, service mesh, or API gateway and forwards requests to a backend.
5. Design workload identity, service-to-service authorization, certificate lifecycles, and fail-secure behavior.
6. Build a test matrix proving that callers with wrong identity, wrong audience, invalid certificate, or missing permissions are blocked before any sensitive side effect.

## 2. First determine who "both ends" are

Not every channel has the same type of client and server. Map the actual connections:

| Channel | Initiating end | Receiving end | What must be authenticated? |
| --- | --- | --- | --- |
| Browser → Learning API | Browser | HTTPS API | Browser verifies server; API authenticates user/session per business logic |
| Mobile app → API | Mobile app | HTTPS API | Mobile verifies server; API authenticates user or device when needed |
| Export worker → Grades API | Export workload | Grades workload | Both workloads by issued identity; worker's permissions on the API |
| API → Job broker | API producer | Broker | API verifies broker; broker verifies producer and publish rights |
| Worker → Database | Worker | DB server | Client verifies DB; DB authenticates client/workload and grants |
| Webhook partner → Gateway | Partner system | Gateway | Partner verifies gateway; gateway verifies partner via appropriate mechanism |
| CI/CD → Artifact registry | Build/deploy runner | Registry | Both ends authenticate the right endpoint and workload/credential |
| Download service → Object storage | Download service | Storage API | TLS endpoint and workload IAM; object access permissions |

In practice there can be multiple **hops**: browser → load balancer → gateway → backend → worker → DB. **Each hop is a separate trust relationship.** Strong authentication on browser → gateway does not prove gateway → backend is also protected.

### Four mandatory questions for a connection

1. **Which identity** does the caller intend to connect to, not just which address?
2. By what proof does the receiver know **who is calling**, and can that proof be forged?
3. Once authenticated, **which actions on which resources** is the caller allowed to perform?
4. When proof is missing, a certificate expires, or verification fails, does the channel **close/deny** or grant access automatically?

## 3. Three properties that must not be conflated

### 3.1. Confidentiality: secrecy in transit

Encryption stops passive path observers from reading content. It does not answer "is the receiver actually the intended service?"

### 3.2. Integrity: message integrity on the channel

Modern TLS detects unauthorized tampering on a properly established connection. Yet an authenticated server can still receive **business-invalid payloads** sent by a client.

### 3.3. Authentication: opposite party identity

Server authentication lets the client verify it is connected to an endpoint with valid proof for the requested name. Client authentication lets the server know which principal/workload opened the channel.

### 3.4. Authorization: permission to act

After authentication, `export-worker` might be allowed to call `grades.readForExport` but not `grades.edit`. A service with a valid identity **does not automatically gain permission** to perform every operation.

| Claim | May be true | Must not be inferred |
| --- | --- | --- |
| HTTPS channel is encrypted | Traffic on the hop is TLS-protected | Server identity was checked if verification is disabled |
| Server cert valid for hostname | Client reached the policy-matching hostname identity | Data API lacks authorization bugs |
| mTLS client authenticated | Caller possesses key matching an accepted certificate | Allowed to read every tenant |
| User token verified | Server knows the principal per protocol | Principal may edit every grade sheet |
| Mesh mTLS is working | Sidecar proxies authenticate workloads on the hop | Backend only accepts mesh traffic or checks business authz |

**Mutual authentication is the foundation of a trust boundary, not a substitute for actor–action–resource–context checks.**

## 4. How does TLS server authentication work?

When a browser or HTTP client connects to `https://grades.example.test`, the client must verify the server's proof per configured policy:

1. Perform a TLS handshake with the server.
2. Receive the server certificate and associated chain.
3. Verify a trust path to a **trust anchor** accepted by the client.
4. Check certificate validity dates and allowed purpose.
5. Verify the **expected server name** matches an identity in the certificate per applicable rules, usually **Subject Alternative Name (SAN)** for DNS/IP.
6. Complete verification via proof of private key possession during the handshake, then use the established TLS channel.

Handshake details vary across TLS versions, yet the principle holds: **never merely check that a certificate was signed by some CA; verify the exact name and purpose of the endpoint being reached**.

```mermaid
sequenceDiagram
    participant C as Export worker (TLS client)
    participant S as Grades API (TLS server)
    participant T as Client trust configuration
    C->>S: Connect to grades.internal.example
    S-->>C: Server certificate + handshake proof
    C->>T: Check chain, trust anchor, SAN/hostname, validity
    T-->>C: Accept or reject
    alt Verification valid
        C->>S: Send API request over authenticated channel
    else Wrong identity or certificate
        C-->>S: Send no sensitive data; close connection
    end
```

A DNS record pointing to the right IP does not prove the server. Likewise, a certificate valid for `reports.example.test` is not valid for `grades.example.test`.

## 5. SAN, hostname, and trust anchors: what is actually trusted?

A **trust anchor** is the root of trust configured on the client or supplied by the OS. For public servers, browsers usually rely on system/browser-trusted root CAs. For internal services, an organization may use a private CA or workload identity issuer.

### Checks to separate

| Component | What to verify | Common error |
| --- | --- | --- |
| Certificate chain | Valid path to an accepted root/anchor | Trusting any self-signed CA or skipping chain checks |
| Endpoint name | SAN matches expected DNS/IP | Skipping hostname verification or comparing only connection IP |
| Validity window | `notBefore`, `notAfter`, and accurate clock | Allowing expired certificates |
| Key usage / EKU | Certificate purpose matches policy | Accepting a `clientAuth` cert as a server cert unchecked |
| CA constraints | Root/intermediate CAs authorized to sign within chain | Treating every certificate in chain as a CA |
| Revocation/rotation | Mechanism suited to system requirements | Using revoked certificates/keys indefinitely |
| Trust anchor set | Only CAs/issuers the system truly needs | Adding broad uncontrolled CAs to all workloads |

**Do not use Common Name (CN) as an arbitrary substitute for SAN.** For modern HTTPS connections, systems should rely on standard TLS library hostname checks and avoid writing naive string comparisons.

### A private CA does not confer business permissions

If an internal CA issues certificates for multiple services, a valid certificate under that CA is not enough to call every endpoint. The receiver must bind the client's certificate identity to an **authorized principal/workload allowlist and specific policies**.

## 6. What does Mutual TLS (mTLS) add?

Standard TLS authenticates the **server** at the channel layer; the client can be authenticated via sessions, OAuth tokens, or application mechanisms. With **mTLS**, during the handshake:

- The server presents its certificate so the client verifies the right server.
- The client also presents a certificate and proves possession of the corresponding private key.
- The server verifies the client certificate against trust anchors/issuers, validity, purpose, and identity policies.
- Both sides proceed to exchange data only when required verifications succeed.

```mermaid
sequenceDiagram
    participant A as Export worker / TLS client
    participant B as Grades API / TLS server
    participant CA as Trust configurations
    A->>B: ClientHello, appropriate SNI/ALPN
    B-->>A: Server certificate + handshake proof
    A->>CA: Verify server identity & certificate policy
    CA-->>A: Server verified
    B-->>A: Request client certificate
    A->>B: Client certificate + proof of private key
    B->>CA: Verify client certificate, issuer, usage, identity
    CA-->>B: Client verified
    Note over A,B: Both sides verified identities on the hop
    A->>B: Request action=grades.readForExport
    B->>B: Service policy + business authz
    B-->>A: Response per effective permissions
```

This diagram is conceptual: real message ordering in TLS 1.3 differs from TLS 1.2. The key point is that **mTLS protects both identities at the channel layer but does not decide object permissions**.

### When is mTLS useful?

- Communication between microservices with managed workload identities.
- Connections to databases or brokers requiring certificate-based client authentication.
- Certain webhook/B2B integrations capable of managing partner certificates.
- Channels requiring caller restrictions before HTTP processing begins.

### When is mTLS not necessarily suitable?

Student browsers typically use server-authenticated HTTPS alongside application-layer authentication. Issuing, storing, and revoking client certificates for every user/device carries high cost and does not solve login, sessions, roles, or access permissions.

**Mutual authentication** can be built at different layers depending on the threat model. Never force every system onto mTLS merely for a security badge.

## 7. Channel authentication differs from end-user authentication

In the chain:

```text
User browser -> API Gateway -> Grades API -> Grade DB
```

the gateway may verify an **instructor's session**, while Grades API receives requests from the **gateway workload** via mTLS.

Two parallel identities:

1. **Workload identity:** Is the connecting component `api-gateway`, `export-worker`, or another service?
2. **End-user identity:** On behalf of which student, instructor, or staff member is the request made?

```text
mTLS authenticates:
  peer workload = api-gateway

Application authentication:
  end user = teacher-7

Authorization:
  grades.export on course-42 of school-a?
```

Never turn "the gateway has mTLS" into "all requests via the gateway are authorized." If the gateway forwards user context, the source of that context must be protected and the backend must know what the gateway **is authorized to assert**.

### Services calling on behalf of users

A backend should not blindly forward a user's bearer token to every downstream service, especially services with different audiences. Design trusted user-context propagation, token exchange, or delegation with explicit **audience, scope, lifetime, and resource** when needed, alongside independent service-to-service authentication.

## 8. The private key is part of identity, not metadata

Certificates are generally public; the **private key** is the secret proving ownership of the corresponding identity. If a workload's private key leaks, an attacker can impersonate that workload within the scope and lifetime still accepted by the system.

### Protecting private keys

- Never place keys in source code, image builds, URLs, logs, or telemetry.
- Issue certificates/keys per workload; do not reuse one private key across multiple services for convenience.
- Restrict file/secret read permissions or signer/KMS call permissions.
- Maintain processes for issuance, rotation, revocation, and suspected key compromise response.
- Avoid copying entire key sets into queues, jobs, or all sidecar containers.
- Monitor expiring certificates and renewal capability before connections break.

For automated workload identity systems (such as service meshes or certificate managers), verify **who can request/issue which identities**. A component allowed to mint certificates for arbitrary names is a control-plane privilege escalation risk.

## 9. Mutual authentication and trust boundaries across hops

Real paths are not necessarily end-to-end:

```mermaid
flowchart LR
    C["Browser / client"] -->|"TLS 1: server auth"| L["Load balancer / edge"]
    L -->|"TLS 2 or mTLS"| G["API gateway"]
    G -->|"mTLS 3"| A["Grades API"]
    A -->|"TLS/mTLS 4"| DB[("Grade DB")]
    W["Export worker"] -->|"mTLS 5"| A
```

**Each number is a distinct hop.** When TLS terminates at a load balancer:

- The load balancer can view plaintext at the TLS termination point.
- Connections behind it require dedicated protection policies (TLS/mTLS, private network, identity/authorization).
- If the backend can be called directly bypassing the gateway, gateway-only controls can be bypassed.
- A proxy may authenticate the peer on its hop, yet the backend needs trustworthy proof of identity via a designed mechanism.

Never say "we have HTTPS" when you only know browser → edge uses TLS and do not know how edge → app, app → DB, or worker → app are protected.

## 10. Propagating identity after TLS termination: do not trust self-asserted headers

A gateway might add `X-Client-Identity`, `X-User-Id`, or `X-Forwarded-Client-Cert`. If clients can send identical headers, the backend can be spoofed.

```http
GET /internal/grades/export HTTP/1.1
X-Client-Identity: export-worker
X-User-Id: administrator
X-Internal: true
```

**A header without a signature or trusted transport path is not a certificate.** You must:

1. Verify the gateway is a trusted endpoint on the downstream hop.
2. Strip/overwrite client-sent headers with matching names before generating fresh identity headers.
3. Block direct access from external networks or unauthorized workloads to the backend.
4. If using headers carrying certificate/identity info, normalize and validate per policy rather than parsing loosely and treating as admin.
5. The backend trusts only claims the gateway is truly authorized to provide, and continues with business authorization.

### Separating two questions

- **Is a trusted gateway calling the backend?** → mTLS/identity/network.
- **Does the request's user have permission to edit class X's grade sheet?** → policy by actor, action, resource, tenant.

Answering the first does not excuse skipping the second.

## 11. Service identities must be narrow enough for least privilege

An anti-pattern is sharing one `platform-service` certificate or `internal` token across all services. The server then cannot distinguish the export workload from notification or parser workloads.

### Designing identities by workload

| Workload | Intended identity | Needed permissions | Must not be allowed |
| --- | --- | --- | --- |
| `upload-api` | `upload-api` | Write upload jobs within scope | Edit grades, fetch admin KMS secrets |
| `document-parser` | `document-parser` | Read job input and write temp output | Read entire Grade DB |
| `grading-worker` | `grading-worker` | Submit results for valid jobs | Manage IAM, edit arbitrary tenants |
| `export-worker` | `export-worker` | Read grades for granted reports | Approve/edit grades |
| `notification-worker` | `notification-worker` | Access notification API | Access grade-editing API |
| `admin-console` | Separate ops principal | Specific audited capabilities | Bypass all default constraints |

Separate identities support **service-level authorization** and reduce blast radius. If everyone shares one cert/identity, mTLS only confirms "a member of the system," unable to tell which service is calling.

### Avoid trusting namespaces or DNS names alone

A workload in the same Kubernetes namespace is not automatically a trusted caller. DNS names, namespaces, IPs, or deployment labels can assist routing and policy, yet identities used to grant access must come from an authoritative, runtime-protected mechanism.

## 12. Client certificate Subject/SAN: how to map to an identity

Once the server verifies a client certificate, the next step is **mapping the checked certificate** to an accepted workload identity.

For example, an internal PKI may define a URI SAN for a workload:

```text
spiffe://learning.example/ns/production/sa/export-worker
```

This is an **example identity format**, not a requirement that every system use SPIFFE. Real rules must follow the organization's trust domain/issuer and certificate profile.

### What not to do

- Accept every certificate signed by the same private CA for all actions.
- Use `CN=admin` strings without checking issuer, usage, and issuance source.
- Trust a client-sent `X-Client-Cert` header as if it were the TLS handshake cert.
- Map certificate identities via substring matching, such as `subject.includes("worker")`.
- Grant permissions to a principal absent from inventory merely because the SAN string looks valid.

### Mapping contract

```text
Verified TLS peer:
  trusted issuer/chain = PASS
  client certificate purpose = PASS
  SAN identity = export-worker in approved trust domain
  certificate current = PASS

Service policy:
  may export-worker call grades.readForExport?

Business policy:
  which tenant/course does job J belong to; may it be exported now?
```

**Peer identity is a verified input to authorization, not the authorization result itself.**

## 13. Designing the certificate lifecycle: issuance, renewal, revocation

A mutually authenticated channel remains sound only if identities are managed throughout their lifecycle.

| Stage | Decision needed | Risk if omitted |
| --- | --- | --- |
| **Enrollment** | Which workload may request which identity? | Low-privilege workload obtains high-privilege cert |
| **Issuance** | CA, profile, SAN, EKU, TTL | Issuing wrong-purpose or cross-tenant certs |
| **Storage** | Where keys live, read/sign permissions? | Secrets copied and leaked |
| **Distribution** | Which workload receives which cert/key over what channel? | Provisioning key to wrong service |
| **Rotation** | Zero-downtime key/cert swap, controlled overlap | Expired certs cause outages |
| **Revocation** | Response when key leaks, service removed, or rights lost | Impersonated identity remains accepted |
| **Removal** | Revoke permissions, delete keys and trust metadata | "Ghost workload" retains access |
| **Monitoring** | Alerts for expiry, unknown issuers, auth failures | Outages or spoofing go undetected |

**Short-lived certificates** reduce the exposure window if a key is compromised, yet do not replace revocation when immediate blocking is required. Conversely, revocation via CRL/OCSP or private PKI mechanisms has availability/freshness limitations; policies must fit the environment rather than claiming instant blocking everywhere.

## 14. An unexpired certificate does not mean still authorized

An `old-export-worker` service was removed from production, yet its old certificate has not expired. If the server checks only chain and SAN validity, it can keep accepting the decommissioned workload.

Distinguish:

- **Certificate validity:** channel-layer identity proof remains valid under applied checks.
- **Identity lifecycle:** whether the workload still belongs to the managed principal set.
- **Authorization lifecycle:** whether the workload is still allowed to perform this action.

Ways to mitigate risk include managing short-lived identities, controlling renewals, updating policies for removed workloads, using revocation mechanisms supported by infrastructure, and evaluating policy at access time.

**Never use `certificate.notAfter` as the sole expiration for business permissions.**

## 15. Fail-secure when channel authentication encounters errors

A secure channel must specify failure behavior clearly before deployment.

| Situation | Anti-pattern | Appropriate behavior |
| --- | --- | --- |
| Untrusted server certificate | `rejectUnauthorized=false` to connect | Send no sensitive data; fix CA/hostname properly |
| Hostname mismatches SAN | Skip hostname checks | Reject and investigate endpoint configuration |
| Missing/expired client certificate | Allow because "internal network" | Reject or permit only designed public endpoints |
| Wrong client cert issuer | Trust because SAN matches service name | Reject if issuer/trust domain is unauthorized |
| Valid workload identity but unauthorized | Treat every mTLS peer as admin | Service authz `DENY`; no side effects |
| IdP/PDP unavailable | Trust self-asserted role/tenant headers | Do not execute sensitive actions |
| Certificate rotation error | Enable temporary plaintext | Halt operation or use a backup path that remains protected |
| Trust anchor store error | Accept all certs | Never arbitrarily widen the trust set |
| Gateway/backend auth failure | Call backend directly bypassing proxy | Never use uncontrolled bypass paths |
| Clock skew | Disable validity checks indefinitely | Fix clock and handle error per policy |

**Rejecting an untrusted connection differs from making the system permanently unavailable.** Design availability, expiry monitoring, and rollout/rotation ahead of incidents, never using plaintext fallbacks or disabled verification to meet KPIs.

## 16. Channel authentication at gateways, service meshes, and applications

In a service mesh, sidecar/ambient proxies or gateways can perform mTLS on behalf of the application. When doing so:

- The proxy takes responsibility for authenticating peers per mesh config.
- The application may see only HTTP over a local hop.
- Verified identity can be passed via metadata/headers/internal paths under a strict contract.
- Mesh policies can restrict **which workload calls which workload**, while the app keeps business permissions.

**Common mistake:** seeing "mTLS enabled" in config and assuming every path to the application is protected. Check:

1. Is the workload forced through the proxy?
2. Are there non-mesh ports, `hostNetwork`, special jobs, or ingress bypasses?
3. Does the policy select the right namespace/workload/port?
4. Is the mode mandatory authentication or still accepting plaintext on some paths?
5. Does service-level authorization restrict required peers and methods?
6. Can the identity result be spoofed on the proxy → app hop?

**Declarative configuration is not proof of effectiveness.** Test with a workload lacking a certificate, one with a wrong certificate, and one with a valid but unauthorized identity.

## 17. Node.js example: server requiring client certificates

The code below illustrates **where to place channel authentication and service authorization**. This is TypeScript pseudocode based on `node:https`; `resolveVerifiedWorkload`, `policy`, `readReport`, and certificate management must be implemented for real use.

```ts
import https from "node:https";
import fs from "node:fs";
import type { TLSSocket } from "node:tls";

const server = https.createServer({
  key: fs.readFileSync("/run/secrets/grades-api.key"),
  cert: fs.readFileSync("/run/secrets/grades-api.crt"),
  ca: [fs.readFileSync("/run/trust/client-ca.crt")],
  requestCert: true,
  rejectUnauthorized: true,
  minVersion: "TLSv1.2"
}, async (req, res) => {
  const socket = req.socket as TLSSocket;

  // Normally invalid clients are blocked during the TLS handshake.
  // Extra check to guard the application-layer contract.
  if (!socket.authorized) {
    res.writeHead(401).end();
    return;
  }

  // Map identity ONLY from the VERIFIED client certificate.
  // The helper must match SAN/trust domain and inventory strictly;
  // never allow "CN contains worker" or client-asserted headers.
  const peer = socket.getPeerCertificate();
  const workload = resolveVerifiedWorkload(peer);
  if (!workload) {
    res.writeHead(403).end();
    return;
  }

  if (req.method !== "POST" ||
      req.url !== "/internal/grades/read-for-export") {
    res.writeHead(404).end();
    return;
  }

  let allowed = false;
  try {
    allowed = await policy.mayCallEndpoint({
      workloadId: workload.id,
      action: "grades.readForExport"
    });
  } catch {
    res.writeHead(503).end();
    return;
  }

  if (!allowed) {
    res.writeHead(403).end();
    return;
  }

  // Downstream must still verify job, tenant, resource, and
  // business permission scope before reading data.
  await readReportWithAuthorizedJob(req, res, workload);
});

server.listen(8443);
```

### Layer-by-layer breakdown

1. `key`/`cert`: the server presents its certificate to the client.
2. `ca`: trust anchor set used to verify **client** certificates per server config; never place uncontrolled CAs here.
3. `requestCert: true`: server requests a client certificate.
4. `rejectUnauthorized: true`: refuses to continue the channel when client certificate verification fails.
5. `resolveVerifiedWorkload`: maps the verified certificate to a managed principal; never trusts self-asserted headers.
6. `policy.mayCallEndpoint`: checks **which service is allowed to call which API**.
7. `readReportWithAuthorizedJob`: enforces **business authorization by job/tenant/resource**, never assuming all requests from a method-authorized workload are permitted.

### Important limitations

- Setting `minVersion` alone does not constitute a full TLS policy. Protocols, ciphers, certificate profiles, key management, and supported/updated libraries must be configured for the environment.
- `getPeerCertificate()` exposes certificate details; parsing SANs and mapping principals require thoroughly tested functions. Avoid unvetted string searches.
- The example omits full body parsing, quotas, timeouts, auditing, use-case exception handling, and shutdown/rotation.
- If TLS terminates at a service mesh/proxy, the application may not receive client certificates directly. In that case use the appropriate proxy/identity contract rather than copying this snippet where no real TLS peer exists.

## 18. Node.js example: client verifying the right server and presenting identity

The client must use the trust anchor meant for the **server** and the exact endpoint name, while keeping the client private key secure.

```ts
import https from "node:https";
import fs from "node:fs";

const options: https.RequestOptions = {
  hostname: "grades.internal.example",
  port: 8443,
  path: "/internal/grades/read-for-export",
  method: "POST",
  ca: [fs.readFileSync("/run/trust/server-ca.crt")],
  cert: fs.readFileSync("/run/secrets/export-worker.crt"),
  key: fs.readFileSync("/run/secrets/export-worker.key"),
  rejectUnauthorized: true,
  minVersion: "TLSv1.2",
  timeout: 5000,
  headers: {
    "content-type": "application/json"
  }
};

const req = https.request(options, (res) => {
  // Response must be size-limited and validated for status/schema.
  // Server authn and mTLS do not make a response business-valid.
  res.resume();
});

req.on("timeout", () => req.destroy(new Error("TIMEOUT")));
req.on("error", (err) => handleTransportFailure(err));
req.end(JSON.stringify({ jobId: "example-job-reference" }));
```

The client uses the real hostname in the URL/connection so the TLS library checks **hostname/SAN** by default; never override `checkServerIdentity` or `rejectUnauthorized` to disable it. If connecting by IP while verifying a different DNS name, configure `servername` and proper hostname verification per the library; never fix it by skipping name checks.

### When the endpoint fails certificate checks

If the CA is misconfigured, the server certificate expired, or the SAN mismatches, **the client must raise a verification error**. The right fix is correcting the certificate, trust bundle, or endpoint name per policy—not switching to `http://` or `verify=false`.

### Requirements beyond TLS

- Bound connections, response body sizes, redirects, and timeouts.
- Validate status codes and response schemas before treating data as trustworthy.
- Prevent the client from accepting arbitrary URLs from requests and calling unauthorized internal endpoints (SSRF risk).
- Never log private keys/tokens in exceptions.
- Implement safe retry strategies, idempotency, and sensible error observability.

## 19. Service mesh policy example (illustrative, not a complete config)

In an Istio-compatible deployment, these two resources express the idea: **require mTLS** to workload `grades-api` and **allow only workload `export-worker` to call a specific endpoint**.

```yaml
# Illustrative example for a properly configured Istio environment.
# Namespace, trust domain, proxy injection, and other policies
# must be verified against the actual version and deployment.
apiVersion: security.istio.io/v1
kind: PeerAuthentication
metadata:
  name: grades-api-strict-mtls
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
  name: grades-api-export-reader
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

### Accurate interpretation

- `PeerAuthentication` in `STRICT` mode aims to require mTLS for mesh-managed traffic matching the selector.
- `AuthorizationPolicy` admits only requests matching the described principal/method/path to the selected workload; principal syntax depends on the trust domain and mesh identity model.
- Selecting the wrong workload label or namespace, or leaving a non-proxy bypass path, can prevent the policy from protecting the intended API.
- NetworkPolicy, RBAC/IAM, ingress configuration, and DB permissions still need separate evaluation.
- Most importantly, this policy **only controls service-to-service calls**; it does not answer whether `jobId` belongs to the requester and an authorized tenant.

**Never copy manifests to production without verifying** CRD versions, workload identity models, ports, trust domains, proxy coverage, and negative test results inside that exact cluster.

## 20. Databases, brokers, and object storage must also authenticate both sides

HTTP APIs are not the only boundaries needing mutual authentication.

### Worker → Database

The DB client must verify the right DB server to avoid connecting to a spoofed host. The DB must also authenticate the workload/client via a designed mechanism: certificates, dedicated passwords, IAM DB auth, or another method. Even then, appropriate **grants, schema/row scoping, and SQL permissions** are required.

```text
TLS client:
  "Am I talking to the DB server with the right identity?"

DB authentication:
  "Which workload is logging in?"

DB authorization:
  "Which resources may this workload SELECT/UPDATE?"
```

Enabling TLS for a DB **does not guarantee** the client verified the server certificate if the driver remains in a mode skipping hostname/chain checks. Inspect driver configuration, trust bundles, and actual test results.

### API → Queue/Broker

The broker must have an endpoint identity for producers/consumers to verify; the broker authenticates the principal publishing/consuming and restricts permissions by topic/queue. If every workload shares the same producer/admin credential, connection encryption does not restrict who can create forged jobs.

### Workload → Object storage

The storage endpoint authenticates via TLS; the workload proves its identity via IAM/appropriate credentials. Object read/write permissions, prefixes, and bucket policies must be scoped. `https://` does not replace object storage permissions.

### Proxy effects

A database proxy or broker gateway can terminate TLS and introduce another hop. Identities on both hops must be made explicit; never assume the final DB sees the client's certificate.

## 21. Partner webhooks: mTLS, HMAC, or payload signatures?

Suppose a grading partner calls `POST /grading/webhook` to update results.

Three layers serve distinct purposes:

| Mechanism | Verifies | Scope/limitation |
| --- | --- | --- |
| HTTPS server authentication | Partner verifies the platform's right gateway | Platform does not know the caller from HTTPS alone |
| mTLS client certificate | Gateway verifies client/partner identity per PKI | Does not prove payload/job authorization |
| HMAC/payload signature | Verifies payload source and integrity per protocol, supports replay resistance when properly designed | Does not replace object/business authorization |

Not every integration needs both mTLS and HMAC. Choose based on the threat model, partner infrastructure, TLS termination points, and the need to protect payloads across hops.

### A clear scenario

Partner A has a valid client certificate and sends:

```json
{
  "jobId": "job-of-partner-b",
  "tenantId": "school-b",
  "submissionId": "submission-b-9",
  "score": 100
}
```

The gateway **successfully authenticates Partner A at the channel**. Yet the worker must check the job store: Partner A was not assigned B's job. Relying solely on mTLS to permit writing the score turns the service into a **confused deputy** exercising its privileges for an unauthorized caller.

### What is needed to handle this right?

1. Partner verifies the right server via TLS.
2. Server verifies the partner via client cert/credential/signature per protocol.
3. Message is replay-checked, schema-validated, and size-limited.
4. Look up the authoritative job and verify exact partner, tenant, submission, and state.
5. Allow updates only when business policy permits.
6. Worker uses narrow DB permissions and appropriate idempotent operations.

## 22. Browser and mobile: at which layer is client authentication?

For typical web applications, the browser verifies the server certificate/hostname over HTTPS, while the API authenticates **the user** via session cookies or tokens.

### Cookies and sessions

The server must manage valid sessions, expiration, revocation, and action/resource authorization. Cookies can configure `Secure`, `HttpOnly`, and `SameSite` as needed. When browsers send cookies automatically, evaluate and enforce **CSRF** defenses for state-changing operations.

### Bearer tokens

APIs must verify issuer, audience, expiry, signature/algorithm, scope, and current permissions appropriately. A properly signed token issued for a different API is not automatically valid.

### CORS is not authentication

CORS is a **browser** mechanism governing cross-origin response reads; it does not authenticate users across arbitrary API clients and does not replace object-level authorization. Never use CORS instead of channel authentication or authorization.

### Mobile apps and certificate pinning

Pinning can reduce certain risks in specific threat models, yet increases the risk of breaking client connectivity during key/certificate rotation. Do not treat pinning as a universal requirement for every app. If used, manage backup pins, update lifecycles, and recovery procedures while continuing to verify TLS certificates per policy.

**Never embed a server private key/secret in frontend/mobile apps** as an exclusive secret to authenticate all clients. Software distributed to users is not a place to store server private keys.

## 23. Verifying target endpoints and SSRF risks

Even proper TLS verification can send a server to a **business-unauthorized endpoint** if the caller is allowed to choose arbitrary URLs.

For instance, an API accepts `callbackUrl` from a client and sends student data to that URL. TLS may successfully verify an attacker-controlled hostname, yet the application still leaks data because **the destination was never approved**.

### Outbound connection contract

- Targets must come from configuration/trust registries or purpose-built allowlists.
- Check scheme, host, port, redirects, and DNS resolution under an SSRF model.
- Block access to internal/metadata destinations via network policies and proper routing.
- Verify the TLS hostname against **the approved target name**, not an arbitrary self-asserted string.
- Never send bearer tokens, cookies, or broad-privilege client certificates to unauthorized endpoints.
- Bound timeouts, response sizes, and redirect counts.

**TLS answers "does this endpoint own this hostname identity?"; outbound authorization answers "is the application allowed to send data to this hostname?"**

## 24. Downgrade risks and "dev-convenience" shortcuts

Shortcuts that bypass channel authentication commonly appear during development:

```text
verifyTLS=false
rejectUnauthorized=false
insecureSkipVerify=true
curl -k
http:// instead of https://
"accept any certificate"
"skip hostname verification"
"trust all internal IPs"
```

Some tools offer flags like these for diagnostics; **never treat them as safe production settings** and never use them as permanent fixes for certificate errors.

### How to handle private CAs in test environments

1. Issue server certificates with SANs matching the exact names clients use.
2. Configure clients to trust the **approved CA** or suitable trust bundle.
3. Keep hostname verification and chain validation enabled.
4. If using mTLS, issue client certs matching the workload and trust domain.
5. Check clocks, certificate chains, rotation, and lifetimes.
6. Run tests from actual workloads/images/networks, not just a laptop.

### Configuring TLS versions

Prefer TLS versions and cipher suites supported by current environments/security standards; remove weak legacy versions/configs. Where supported by the ecosystem, TLS 1.3 is usually a strong choice, while TLS 1.2 may remain necessary for policy-approved compatibility. Never implement custom crypto protocols or use "temporarily accept plaintext" as a fallback.

## 25. Threat model for mutual channel authentication

### Assets

Grades, submissions, student info, login sessions, certificate keys, export/grading jobs, and multi-tenant data access privileges.

### Adversary capabilities to consider

- Controlling DNS, a proxy, or a network segment within the threat model's scope.
- Writing custom clients to call reachable internal APIs.
- Stealing the certificate/private key or token of a low-privilege workload.
- Sending direct requests bypassing gateways/proxies if paths are open.
- Exploiting misconfigured SANs/hostnames/CAs or forwarded identity headers.
- Replaying messages/webhooks or abusing policies lacking object scope.
- Exploiting rotation or outage windows to trigger insecure fallback paths.

### Risk–control–verification

| Risk | Design control | Evidence needed |
| --- | --- | --- |
| Spoofed server | Certificate chain + hostname/SAN validation | Client rejects wrong-name/issuer cert |
| Spoofed client | Appropriate mTLS/credential, principal mapping | Server rejects missing/wrong client cert |
| Cert with right CA but wrong purpose | EKU/usage, identity policy | Wrong-profile cert rejected |
| Legitimate service overreaches | Workload authorization + business PEP | Notification worker cannot edit grades |
| Proxy bypass | Block direct paths; protected identity propagation | Direct backend request has no privileges |
| Overly broad trust domain | CA/issuer/identity allowlist | Cert from unrelated domain blocked |
| Leaked key or removed service | Rotation/revocation/identity inventory | Access revoked per contract |
| TLS failure falls back to plaintext | Fail-secure | No requests/side effects over unprotected path |
| mTLS on hop 1 but plaintext on hop 2 | Per-hop review and matching policies | Runtime observations/scenarios cover each hop |
| Job message treats producer cert as business authz | PEP by job, tenant, state | Signed/mTLS-valid but wrong-job rejected |
| Cert/key exposed in logs | Secret handling and log allowlists | Traces/errors contain no private keys |
| Rotation causes outage | Controlled cert monitoring/overlap | Rehearsal with both old/new keys per policy |

## 26. Positive, negative, and fault test matrix

| ID | Scenario | Expectation |
| --- | --- | --- |
| C-01 | Client with right CA, server with right SAN, valid client cert | Channel established and only granted actions allowed |
| C-02 | Server cert from right CA but SAN for another hostname | Client rejects connection |
| C-03 | Server cert signed by untrusted CA | Client rejects |
| C-04 | Server cert expired or not yet valid | Client rejects per policy |
| C-05 | Missing client cert on mTLS-required endpoint | Does not enter sensitive use case |
| C-06 | Self-signed client cert or wrong issuer | No valid workload identity |
| C-07 | Valid client cert but identity absent from allowlist | Rejected at service authorization |
| C-08 | Valid client cert of notification worker calls grade-edit API | Does not modify DB |
| C-09 | Forged header `X-Client-Identity: export-worker` | Does not replace real identity |
| C-10 | Call backend directly bypassing gateway/proxy | No privilege-granting bypass path |
| C-11 | API gateway has TLS only on hop 1, hop 2 uncontrolled | Config checks detect missing protection |
| C-12 | Validly signed user token with wrong audience | Rejected at this API |
| C-13 | Valid partner mTLS but `jobId` belongs to another partner | Grades not updated |
| C-14 | Client cert expires for new connections | New connections rejected per policy |
| C-15 | Missing trust bundle/CA or failed PDP connection | Does not enable `verify=false` or admin fallback |
| C-16 | Valid certificate rotation with overlap | New connections work; revoked certs disallowed per policy |
| C-17 | Tenant A worker submits tenant B course | Business PEP and DB block out-of-scope read |
| C-18 | Signed report download URL still valid after permission revocation | Behavior matches designed revocation contract |
| C-19 | Direct HTTP/plaintext to TLS-only endpoint | Rejected, request unprocessed |
| C-20 | Request rejected at TLS or authorization | No job/DB/storage side effects |
| C-21 | Forged cert header forwarded behind reverse proxy | Backend derives no identity from unprotected header |
| C-22 | Workload with valid identity calls different API path/action | Service authz rejects ungranted route |

### Positive baseline is mandatory

A connection test failing because DNS failed to resolve, a port was closed, or the backend was down **does not prove certificate authentication** works. You must prove:

1. In the same environment, the **right** identity actually connects.
2. Only the tested cert/name/identity changes, with all other conditions identical.
3. Failure occurs at the expected verification layer, not from timeouts or random errors.
4. Authenticated channels are still rejected by service/business authorization when unauthorized.
5. Zero side effects occur after rejected cases.

## 27. TypeScript contract testing example

This is **Jest/Vitest-style pseudocode**, not a runnable suite without test fixtures and a test PKI. Helpers must perform real handshakes in an isolated test environment.

```ts
describe("Mutual channel authentication", () => {
  let fx: MtlsTestFixture;

  beforeEach(async () => {
    fx = await createMtlsFixture({
      serverIdentity: "grades.internal.example",
      trustedClientIdentities: ["export-worker"]
    });
  });

  afterEach(async () => {
    await fx.cleanup();
  });

  it("accepts right identities on both ends and right action", async () => {
    const res = await fx.connectAs("export-worker")
      .requestGradesForJob(fx.authorizedJob.id);

    expect(res.status).toBe(200);
    expect(res.scope).toEqual(fx.authorizedJob.scope);
  });

  it("rejects wrong-name server cert", async () => {
    await fx.replaceServerCertificate({
      issuer: "trusted-server-ca",
      dnsSan: "wrong.internal.example"
    });

    await expect(
      fx.connectAs("export-worker")
        .requestGradesForJob(fx.authorizedJob.id)
    ).rejects.toMatchObject({ category: "TLS_IDENTITY_FAILURE" });
  });

  it("valid client cert with wrong principal is rejected", async () => {
    const before = await fx.grades.snapshot(fx.tenantA);
    const res = await fx.connectAs("notification-worker")
      .tryEditGrade(fx.gradeA.id, 100);

    expect([401, 403]).toContain(res.status);
    expect(await fx.grades.snapshot(fx.tenantA)).toEqual(before);
  });

  it("partner with valid mTLS but wrong job cannot edit grades", async () => {
    const before = await fx.grades.snapshot(fx.tenantB);
    await fx.connectAs("partner-a")
      .postGradingResult({
        jobId: fx.jobOfPartnerB.id,
        score: 100
      });
    await fx.waitForGradingConsumerDecision();

    expect(await fx.grades.snapshot(fx.tenantB)).toEqual(before);
  });
});
```

### Conditions for tests to be valid

- Fixtures must intentionally issue valid certs and wrong-name/wrong-issuer certs—never use an expired cert for a hostname test case.
- Authorization tests require the TLS connection to succeed first; if the client cert wasn't trusted, the result does not prove service policy.
- Partner wrong-job tests must use a real job of another partner and A's valid certificate.
- Do not check only HTTP status; inspect jobs, DB, queues, storage, and logs.
- If a mesh/proxy handles mTLS, tests must traverse the **actual deployed datapath**, not just a localhost mock.

## 28. Manual TLS inspection: useful, yet no substitute for integration tests

An operator can use TLS tools to inspect certificate chains, names, and verification policies. Illustrative example, run in an authorized environment:

```bash
openssl s_client \
  -connect grades.internal.example:443 \
  -servername grades.internal.example \
  -verify_hostname grades.internal.example \
  -verify_return_error \
  -CAfile trusted-server-ca.pem
```

This command helps inspect the **server certificate chain and hostname** against the configured CA. It does not prove the server verifies client certs/identities, does not prove business authorization, and does not show whether every route/proxy enforces policy.

If the endpoint requires mTLS, a **test** client certificate/key may be needed for isolated testing. Never pass production private keys to diagnostic commands and share transcripts; handle tool/log outputs appropriately.

### Do not use false signals to declare PASS

- `CONNECTED` only means a socket opened; it does not prove hostname/chain correctness if checks were skipped.
- Printing a certificate does not prove server policy authenticates clients.
- A connection blocked by a firewall does not prove mTLS rejected the wrong principal.
- A successful connection to a read API does not prove write APIs are authorized.

**Good evidence** links configuration, handshake identity, service policy, and behavior of the exact protected API.

## 29. Case study: Export worker and Grades API in a multi-tenant platform

### 29.1. Context

A platform serves multiple schools. Students submit work via API, instructors request grade-sheet exports, and `export-worker` calls `grades-api` to read grades and save CSVs to private storage.

Initial design:

```text
Web API creates job by courseId, tenantId from request.
Export worker -> Grades API: HTTPS but skips hostname verification.
Grades API accepts all IPs on the internal network.
Workers share a single "internal" token across grading/notification.
Grades API lets any internal token read multiple tenants.
Private report URLs are downloaded using jobId alone.
```

### 29.2. Trust boundary flaws

| Risk | Issue | Impact |
| --- | --- | --- |
| R1 | Worker skips hostname verification | Can connect to spoofed endpoints |
| R2 | Grades API trusts IP/network instead of identity | Unauthorized internal clients can be accepted |
| R3 | Shared token/cert across workers | Cannot distinguish individual workload capabilities |
| R4 | mTLS or HTTPS treated as business `ALLOW` | Worker reads out-of-job/out-of-tenant data |
| R5 | Self-asserted tenant from request | Caller uses worker to export another school's data |
| R6 | Job not verified at runtime | Expired/revoked permissions keep executing |
| R7 | Download URL relies solely on `jobId` | Data leakage on secondary download path |
| R8 | Manual cert rotation, unmonitored | Outages or temporary `verify=false` configs |

### 29.3. Target design

```mermaid
flowchart LR
    U["Instructor / Client"] -->|"HTTPS + session"| API["Export API: authn + PEP"]
    API -->|"Scoped job"| JOB[("Job store")]
    API -->|"jobId"| Q[("Queue")]
    Q --> W["Export worker: dedicated identity"]
    W -->|"mTLS client/server + service authz"| G["Grades API"]
    G -->|"Business authz by job/tenant"| JOB
    G --> DB[("Grade DB")]
    W -->|"TLS + IAM scope"| S[("Private storage")]
    U -->|"HTTPS + download authz"| DL["Download API"]
    DL --> S
```

**Conditions for a sound flow:**

1. API authenticates the user and checks `grades.export` permission on the class belonging to the verified tenant.
2. API creates a job record with actor, action, resource, scope, state, and validity per policy.
3. `export-worker` has its own certificate/workload identity and verifies `grades-api` via TLS.
4. `grades-api` authenticates the client workload and permits only principal `export-worker` to call the appropriate read method.
5. Business PEP verifies job and tenant before querying; never takes tenant from unverified clients/headers.
6. DB role/row scoping and storage IAM restrict effective permissions.
7. Download API checks the downloader's permission on the report per policy; `jobId` alone is not permission.
8. Certificates are renewed/revoked and monitored properly across their lifecycle.

### 29.4. The two most important tests

**Case A – Valid TLS but wrong permission:** `notification-worker` has a valid certificate issued by the internal CA and calls `grades-api` requesting to edit grades. The handshake may succeed since the CA is trusted, yet **service policy or PEP must reject it**. Zero DB records modified.

**Case B – Right workload but wrong tenant:** `export-worker` has valid mTLS yet processes a forged `jobId` attempting to read school-B's class from a school-A request. **Business policy and data scoping must reject it**; no cross-tenant report produced.

Running only "wrong certificate rejected" proves **the channel**, not **authorization**.

### 29.5. Trade-offs

- PKI/workload identity, cert issuance, and rotation add operational responsibility.
- mTLS adds handshake overhead and trust-bundle management; connection pooling and secure configs need attention.
- Service and business policies add check steps; scoped caching with defined freshness may be needed.
- With a mesh, troubleshooting requires understanding proxies, identities, port/traffic captures, and effective policies.
- The new design distinguishes connection origins, stops workers from becoming confused deputies, and limits compromised-workload blast radius.

## 30. Channel identity lifecycle and incident response

Suppose `export-worker`'s private key is suspected exposed. This is not merely "re-issuing a new cert."

### Response steps to consider

1. Identify affected principals, certificate serials/fingerprints, and trust domains using protected records.
2. Isolate the suspected workload/credential and restrict service/DB permissions per approved operational procedures.
3. Revoke or disable the identity/permissions per PKI and policy capabilities; do not merely wait for expiry if risk is unacceptable.
4. Issue new keys via a controlled enrollment process; never reuse a suspected leaked private key.
5. Audit access logs, anomalous requests, jobs, and side effects within the exposure window.
6. Ensure old certificates are no longer accepted per policy and live environment.
7. Review secret-exposure paths across logs/images/CI/volumes and fix root causes.
8. Re-test mTLS and service/business authorization after recovery.

### Managing safe rotation

During normal rotation, clients and servers may temporarily need to trust two generations of certificates/CAs. This period must be **bounded in time and scope**, never leaving trust bundles broadened indefinitely. After cutover, retire old CAs/keys on schedule and re-test.

**Note:** If an attacker already holds a still-valid private key, merely swapping the certificate on the server does not ensure receivers reject the old key. Trust/revocation/authorization must be addressed at the enforcement points.

## 31. Observing channel errors without leaking secrets

Logs and metrics should help distinguish:

- Failure to verify server certificate chain.
- Hostname/SAN mismatch.
- Missing, expired, wrong-issuer, or untrusted client cert.
- mTLS accepted yet service principal denied permission.
- Channel-valid user/job denied by business policy.
- Approaching certificate expiry or rotation failure.
- Unusual spikes in connection retries/timeouts.

### What to avoid logging

- Private keys, tokens, cookies, `Authorization` headers.
- Raw requests containing grades/student data unless needed.
- Full client certificates/subjects unnecessarily, as they can contain identifying details.
- Full TLS debug transcripts into widely accessible log systems.

You may log **standardized error codes, managed workload names, correlation IDs, timestamps, and configuration versions** as needed. Protect logs and apply retention/allowlists per data policy.

### Alerting on security vs. operational failures

A burst of `certificate_unknown` errors might stem from bad rotation, trust bundle config, or unauthorized connection attempts. Do not assume every TLS error is an attack; nor should spikes in client authentication errors be dismissed as normal without investigation.

## 32. Pre-deployment channel design workflow

1. **Map all hops:** browsers, LBs, gateways, meshes, APIs, queues, workers, DBs, storage, and partners.
2. **Record principals at each end:** which hostname/service identity/user/partner is expected?
3. **Define mechanisms:** server-authenticated TLS, mTLS, application credentials, sessions, workload IAM, or combinations.
4. **Select trust anchors and identities:** issuers/CAs, SANs/hostnames, client principals, certificate profiles.
5. **Set permissions:** which workload may call which actions/methods; which users/jobs/tenants have business rights?
6. **Check bypass paths:** direct backends, other ports, legacy APIs, plaintext paths, queue producers.
7. **Design private key lifecycle:** where issued, stored, rotated, revoked, and monitored.
8. **Specify errors:** bad cert, CA failure, PDP timeout, clock skew, failed rotation → fail-secure.
9. **Design observability:** troubleshooting signals without leaking keys/tokens/PII.
10. **Run positive baseline:** right certs/identities and valid actions actually work.
11. **Run negative/fault tests:** wrong SAN, wrong issuer, missing client cert, unauthorized workload, cross-tenant, policy errors.
12. **Verify runtime:** test over the real network path, TLS terminators/proxies, and actual workload identities.
13. **Record evidence:** configs, versions, test scope, residual risks, owners, rotation plans.

## 33. Sample Architecture Decision Record (ADR)

```text
ADR ID: COMM-003
Title: Mutual channel authentication Export worker -> Grades API.

Context:
  Internal channel processes multi-tenant grade sheets.
  Relying solely on private network or HTTPS lacking server verification
  is insufficient to establish peers and permissions.

Expected endpoints:
  Client identity: export-worker in production trust domain.
  Server identity: grades-api.internal.example.

Channel authentication:
  - Worker verifies server certificate chain + DNS SAN.
  - Grades API/mesh requires valid client certificate.
  - Workload identity mapped from SAN per trust policy.
  - No verify=false, plaintext fallback, or header spoofing.

Authorization:
  - Only export-worker may call the export read method.
  - Business PEP checks job, tenant, resource, and timing.
  - DB/storage enforce least-privilege workload permissions.

Certificate lifecycle:
  - Issued from approved authority.
  - Keys never emitted to logs/images.
  - Automated renewal, expiry alerts.
  - Revocation/rotation/incident procedures rehearsed.

Failures:
  - Wrong SAN, issuer, expiry, missing client cert -> deny.
  - Policy/job store unavailable -> no data access.
  - No bypass paths around gateway/proxy.

Verification:
  - TLS positive/negative tests over deployed datapath.
  - Valid peer but unauthorized action -> DENY.
  - Valid peer but wrong-tenant job -> DENY.
  - DB/queue/storage side effects checked.
  - Rotation rehearsal and effective policy checks.

Trade-offs:
  - PKI/mesh complexity, lifecycle monitoring, latency.

Residual risks:
  - Key compromise within accepted validity window.
  - Business policy bugs, config drift, leaked tokens.

Owner/review triggers:
  Platform + Backend + Security.
  When adding workloads, issuers/CAs, ingress, ports, methods,
  identity providers, token flows, or changing trust domains.
```

## 34. Practical exercise: verifying both ends of a grading chain

A system has the paths:

```text
Browser -> API Gateway -> Submission API -> Queue
Queue -> Parser worker -> Grading API -> Grade DB
Partner Grading -> Webhook Gateway -> Grading worker
```

Current design:

- Browsers use HTTPS to gateway, yet gateway → Submission API is HTTP on the internal network.
- Parser worker calls Grading API over HTTPS with `rejectUnauthorized=false`.
- Grading API treats any `X-Internal: true` as a trusted service.
- Parser, notification, and export workers share a single certificate.
- Partner webhooks use mTLS, yet the worker trusts `tenantId`/`jobId` in the payload.
- When a client certificate expires, the gateway temporarily allows requests without a client cert.
- Download endpoint returns reports given `jobId` without checking user permissions.

### Requirements

1. Map **at least six channels** and mark which end is authenticated by what.
2. Identify **seven flaws** across channel authentication, trust boundaries, and authorization in the description.
3. Propose distinct identities for parser, grading, export, notification, and partner.
4. Design certificate checks, CAs, SANs/hostnames, client policies, and fail-secure behavior for Parser → Grading.
5. Explain why partner mTLS does not authorize writing `score` for any job.
6. Write **two positive tests, eight negative/fault tests**, and side effects to measure.
7. State a rotation strategy and residual risks when a private key leaks.

### Reference solution outline

**Flaws:** plaintext gateway → API hop; worker disables server verification; spoofable `X-Internal`; shared cert; partner mTLS treated as write access to any job; expiry fallback skipping client cert; download endpoint trusting `jobId` alone. Also check DB/queue permissions, cert lifecycle, and direct bypass paths.

**Design:** all sensitive hops use protected channels and peer verification; Parser → Grading requires server-authenticated TLS and matching client identity; service authorization restricts methods; Grading worker verifies job/tenant/state via authoritative sources; DB grants/NetworkPolicies add boundaries. Browsers continue using HTTPS and app-layer user/session auth. Distinct workloads receive separate identities and privileges.

**Positive tests:** parser with right identity calls right method within scope; partner assigned a real job submits valid results and gets processed.

**Negative/fault tests:** wrong server SAN; untrusted CA; missing/expired client cert; notification worker calling Grading API; forged `X-Internal` header; direct backend plaintext; valid partner mTLS with wrong job/tenant; parser changing ID to read another tenant; PDP timeout; revoked key with cached certificate.

**Side effects:** Grade DB, job states, events, object storage, and download URLs must not change unauthorized in any rejected case. **Residual risks:** compromised key within accepted window, bad policies, config drift, or legitimate principals abusing functionality.

## 35. Common misconceptions

**"HTTPS is encryption, so certificate checking isn't needed."** Skipping server verification lets clients send data to spoofed endpoints.

**"Just having a valid CA chain is enough; hostname doesn't matter."** A cert for another name does not prove the identity of the requested server.

**"mTLS means authorization is handled."** mTLS authenticates peers; service/business authorization still needs action/resource/tenant checks.

**"There are no impersonators on the internal network."** Compromised workloads, misconfigurations, or bypass paths can issue internal requests.

**"If the internal CA signed the certificate, any cert can call the API."** You must check identity, issuer/trust domain, usage, and specific permissions.

**"The gateway uses mTLS, so the backend can trust all headers."** Headers can be forged without source contracts and protected forwarding paths.

**"The client cert is the instructor's identity."** Workload identity and end-user identity are two separate layers; never merge them.

**"Let expired client certs through temporarily so the system doesn't break."** Unauthenticated fallbacks break boundaries and are typically riskier than planned outage handling.

**"Service mesh set to STRICT means the whole system has no bypasses."** You must test traffic coverage, labels, ports, gateways, and app permissions.

**"A validly signed token works on any API."** Audience/scope/issuer/expiry and resource permissions must match.

**"CORS protects APIs from all unauthorized clients."** CORS is a browser mechanism and does not replace authentication/authorization.

**"Certificate pinning is always better."** Improper pinning causes outages and complicates rotation; apply only per threat model.

**"An unexpired certificate means the workload still has permissions."** Rights can be revoked or workloads retired before `notAfter`.

**"A failed connection test proves mTLS blocked it."** It could be DNS/firewall; you need a positive baseline and exact failure attribution.

**"Authenticating both ends once suffices for async jobs."** Permissions/jobs/tenants can change between creation, processing, and report download.

## 36. Mutual channel authentication review checklist

- [ ] Have all hops carrying sensitive data—including proxies, gateways, queues, DBs, and storage—been mapped?
- [ ] Does each channel have two expected identities and corresponding authentication mechanisms?
- [ ] Do clients verify server chain, SAN/hostname, validity, and appropriate purpose?
- [ ] Are approved trust anchors/issuers configured rather than "trust all" for convenience?
- [ ] Do TLS libraries keep certificate verification and hostname validation enabled?
- [ ] Have you determined where true mTLS is needed vs. where app-layer user auth applies?
- [ ] Does the server require and verify client certificates for the right entity when policy demands?
- [ ] Are workload identities mapped via trusted SAN/trust-domain sources?
- [ ] Are certificates/credentials kept separate across services with different privilege levels?
- [ ] Do mTLS peers have service authorization by method/action/endpoint?
- [ ] Are end-user/job/resource/tenant still checked by a business PEP?
- [ ] Are gateway identity headers protected, stripping client-asserted inputs?
- [ ] Does the backend have no direct paths bypassing gateway/mesh while still granting privileges?
- [ ] Have non-proxy traffic, legacy ports, and plaintext fallbacks been reviewed?
- [ ] Are certificates/keys issued to the right principals, stored securely, and monitored for rotation/expiry?
- [ ] Is there a key/identity revocation policy for leaked keys or removed workloads?
- [ ] Do TLS failures never fall back to `rejectUnauthorized=false`, admin tokens, or HTTP?
- [ ] Are user tokens/sessions verified for issuer/audience/expiry and CSRF when needed?
- [ ] Are CORS, mTLS, and business authorization roles clearly separated?
- [ ] Are outbound destinations/redirects restricted to prevent SSRF and misdirected data?
- [ ] Do DBs, queues, and object storage use appropriate transport auth and IAM/grants?
- [ ] Does a positive baseline prove the right identity and valid action actually work?
- [ ] Do negative tests cover wrong SAN, CA, expiry, missing client cert, and unauthorized principals?
- [ ] Are there tests for valid mTLS with wrong-tenant jobs or unauthorized business actions?
- [ ] Do negative tests verify zero DB, queue, job, or storage side effects?
- [ ] Do tests run over the actual deployed datapath, not just policy mocks or localhost?
- [ ] Have cert lifecycle, rotation rehearsals, and two-generation overlap failures been tested?
- [ ] Do logs/traces omit private keys, bearer tokens, cookies, and unneeded personal data?
- [ ] Are owners, evidence, effective configs, trade-offs, and residual risks documented?
- [ ] Do changes to CAs, trust domains, services, ingress, routes, or policies trigger re-review?

## 37. Key takeaways

**Mutual channel authentication** ensures each communicating side interacts with **the exact expected party** through a verifiable mechanism. TLS lets clients authenticate servers and protects the channel; mTLS can additionally authenticate clients/workloads at the transport layer; sessions, tokens, or app credentials can authenticate clients in other models. Yet **authentication does not equal authorization**: a service with a valid certificate does not gain permission to edit grades, read all tenants, or process another partner's jobs. Secure design requires verifying chains, SANs, issuers, and validity periods, protecting private keys, controlling proxy/gateway paths, issuing narrow workload identities, authorizing by actor–action–resource–context, and **failing securely** when verification fails. Final proof must come from **testing over real connection paths**, including **valid certificate but wrong permission** cases—not merely "HTTPS/mTLS enabled" labels on a diagram.
