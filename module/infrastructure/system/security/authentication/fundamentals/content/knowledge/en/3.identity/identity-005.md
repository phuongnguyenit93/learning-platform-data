# Workload identification

When a human logs in, the system needs to know which account a request comes from. In distributed systems, a similar question arises thousands of times without any human directly operating: **which service is calling this API, which job is reading data, or which process is requesting secrets?** That is the problem of **workload identification**.

For example, `checkout` needs to call `orders` to look up order status. Relying solely on IP address, DNS name, or an `X-Service-Name: checkout` header does not prove the caller is truly `checkout`: those values can change, be forwarded, or be spoofed. Secure design requires a **workload identity issued by a trusted source**, cryptographic evidence bound to that identity, and explicit policies restricting what the workload is allowed to do.

This lesson belongs to the **Identity** section of authentication fundamentals: it focuses on identifying and verifying subjects that are applications, services, containers, jobs, or machines; while connecting to credentials, certificates, tokens, sessions, phishing/replay defenses, and trust boundaries in multi-component systems.

## 1. What is a workload? Why does it need its own identity?

A **workload** is running software performing a task: an API service, container, Pod, serverless function, batch job, VM process, or CI/CD task. **Workload identity** is the identifier infrastructure and trusted services use to recognize that workload when it communicates or accesses resources.

A workload may have many replicas running across multiple machines. The system must decide whether they share one identity by *role* or require distinct identities per *deployment version, instance, or environment*. This choice directly affects blast radius if an instance is compromised.

| Concept | Example | Note |
| --- | --- | --- |
| Workload | Container running the `checkout` service | Actual running process, short-lived and replaceable |
| Workload identity | `spiffe://prod.example/ns/payments/sa/checkout` | Subject name within a defined trust domain |
| Credential | Short-lived token, mTLS key pair/certificate | Evidence to prove control of the identity; must be protected and rotated |
| Identity issuer | Kubernetes control plane, CA, workload identity system | Trusted only per configuration and specific authority scope |
| Verifier | `orders` API, gateway, or STS | Verifies credential before constructing principal |
| Access permission | `orders.read` for permitted tenants | An **authorization** concern, separate from identifying who is calling |

**Identity is not synonymous with credential.** A workload can retain a stable identifier across restarts while tokens or certificates are rotated frequently. When a workload is removed or changes roles, the system must stop issuing credentials and handle any still-valid credentials per policy.

### Do not confuse workload identity with user identity

If user An calls `checkout`, and `checkout` then calls `orders`, there are at least two subjects:

- **User An:** the subject initiating the business action, typically proven via user session or access token.
- **Service `checkout`:** the technical subject representing the software calling `orders`, typically proven via workload credential.

`orders` may need to check **both**: whether `checkout` is allowed to call the API and whether An is allowed to view that order. Never infer "An" solely because `checkout` sends `userId=An`; conversely, never grant An all system privileges held by the service.

## 2. Identification, authentication, authorization, and environment attestation

These concepts are related yet answer different questions:

1. **Identification:** which subject does the workload claim or get assigned, and in what scope? E.g., service account `payments/checkout`.
2. **Authentication:** does the presented evidence confirm the caller controls the credential bound to that identity? E.g., valid signature from the client certificate's private key.
3. **Attestation (environment/workload attestation):** which properties did infrastructure verify before issuing the identity? E.g., Pod created by Kubernetes in a specific namespace, running on a trusted node, matching expected selectors or metadata.
4. **Authorization:** which APIs or secrets may the authenticated identity call or read? E.g., `checkout` can read orders, but cannot export all customer data.

Attestation depends on infrastructure capabilities and configuration. Attesting a node **does not automatically prove** source code, container image, process integrity, or the identity of the workload operator. A Kubernetes ServiceAccount token proves authority to use the ServiceAccount identity under token issuance rules; **it does not inherently verify the running image or code**. Deployment policies, admission controls, image signing, or stronger attestation mechanisms are needed when business requirements demand them.

### An explicit identity model

In practice, a short name like `checkout` is usually insufficient. At minimum, consider:

| Attribute | Question to answer |
| --- | --- |
| Trust domain / issuer | Which system or organization issued the identity? |
| Environment | Production or staging? Is cross-environment use allowed? |
| Namespace / tenant / project | Which governance domain does the workload belong to? |
| Service account / role | Which function does the identity represent? |
| Instance / deployment (if needed) | Must individual Pods, jobs, or deployments be distinguished? |
| Lifecycle | When the workload disappears, how are credentials invalidated or expired? |

For example, `spiffe://prod.example/ns/payments/sa/checkout` and `spiffe://staging.example/ns/payments/sa/checkout` are two distinct identities issued in two different trust domains. Never allow production access merely by matching the trailing `/sa/checkout` segment.

## 3. Chain of trust: from running workload to accepted identity

In automated environments, each Pod cannot type a password to log in. Systems typically use an **identity issuance and verification chain**: infrastructure identifies the workload, an issuer grants a credential, the workload presents evidence, and the target service verifies it before enforcing policy.

```mermaid
sequenceDiagram
    participant W as Workload checkout
    participant P as Platform/orchestrator
    participant I as Issuer/CA or STS
    participant O as orders API
    P->>P: Check workload identity and attributes
    P->>I: Request credential per policy
    I-->>W: Short-lived token or certificate + private key
    W->>O: Call API with workload evidence
    O->>O: Verify issuer, signature/channel, expiry, audience, subject
    O->>O: Apply policy: is subject allowed to call API?
    alt Valid identity and authorized
        O-->>W: Return permitted result
    else Missing evidence or unauthorized
        O-->>W: Deny
    end
```

The diagram depicts the logical flow; in practice, certificates and tokens present evidence differently, and an issuance system may use node agents or federation protocols. **Trust boundaries** to identify include:

- **Workload ↔ platform:** for which subjects can a process request credentials? A Pod must not arbitrarily choose a high-privilege identity bypassing issuance policy.
- **Platform ↔ issuer:** does the issuer truly trust evidence about the node, Pod, environment, or role? Who manages signing keys and issuance policies?
- **Workload ↔ target service:** does the target service verify the credential independently? Caller-supplied values in HTTP headers are not authentication evidence.
- **Target service ↔ resource:** after authenticating the workload, are permissions restricted to the designated action and resource?

### Invariants to preserve

1. **Only valid subjects receive credentials:** token/certificate issuance must bind to a verified workload and environment.
2. **Credentials belong to the right subject:** receivers never take `serviceName` from body, headers, or URL parameters as an authenticated identity.
3. **Evidence is scoped and time-bound:** check expiration, issuer, key usage, intended recipient (`aud` for tokens), trust domain, and revocation status where supported.
4. **Identity propagates consistently:** proxies, gateways, and downstream services must never silently swap subjects or skip verification.
5. **Least privilege:** workloads receive only permissions matching their duties; production and staging never share permissions just because application names match.

## 4. Three common workload identification mechanisms

### 4.1. Client certificates and mTLS

In **mutual TLS (mTLS)**, both sides authenticate each other with certificates during the TLS handshake. The workload holds the private key matching a certificate issued by a trusted CA; the target service verifies the certificate chain, expiration, certificate usage constraints, and the identity encoded in the certificate.

In the **SPIFFE** ecosystem, a workload can carry a URI-formatted SPIFFE ID, for example:

```text
spiffe://prod.example/ns/payments/sa/checkout
```

The SPIFFE ID specifies a subject within the **trust domain** `prod.example`; in an X.509-SVID, the identifier resides in the certificate's URI Subject Alternative Name field. During verification, the server applies the configured trust bundle for that trust domain and an allowlist matching the exact SPIFFE ID or approved ID set. Do not trust just `Common Name`, DNS name, or "signed by any CA."

**Strengths:** evidence is bound to the TLS connection; short-lived certificates can be automatically issued and rotated, reducing static shared secrets. **Limits:** if the private key is stolen, an attacker can impersonate the workload until the credential expires or is invalidated; mTLS only identifies the connection peer and does not itself perform business authorization or prove end-user identity.

### 4.2. Kubernetes ServiceAccount tokens

Kubernetes provides **ServiceAccount** identities for workloads inside Pods to use when interacting with trusted parties. A properly issued token includes claims like `iss` (issuer), `sub` (subject), `aud` (intended audience), and `exp` (expiration). The subject typically takes the form `system:serviceaccount:<namespace>:<name>`.

Minimal example of a **projected ServiceAccount token** scoped specifically to the `orders` API:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: checkout
  namespace: payments
---
apiVersion: v1
kind: Pod
metadata:
  name: checkout-demo
  namespace: payments
spec:
  serviceAccountName: checkout
  automountServiceAccountToken: false
  containers:
    - name: checkout
      image: registry.example.invalid/checkout:1.0
      volumeMounts:
        - name: orders-token
          mountPath: /var/run/workload-identity
          readOnly: true
  volumes:
    - name: orders-token
      projected:
        sources:
          - serviceAccountToken:
              path: token
              audience: orders-api
              expirationSeconds: 3600
```

This example configures **issuing and mounting the token into the Pod**; it does not automatically configure the `orders` API to accept it. Kubernetes manages issuing and refreshing the projected token in the volume; the application must read the current token rather than caching an expired one forever. In production deployments, configure namespaces, images, permission policies, and Pod security controls appropriately.

Upon receiving the token, `orders` must validate it via **TokenReview** with the expected audience or a trusted issuer/signature verification mechanism, performing full checks on expiration, audience, and token lifecycle. It must then accept only authorized subjects such as `system:serviceaccount:payments:checkout`, never trusting client-decoded JSON without signature verification. A ServiceAccount token scoped to one audience **must not be accepted by default** at another service. When checking the status of the bound object (such as Pod or ServiceAccount) is required, TokenReview may be preferable to pure JWT verification depending on architecture and Kubernetes version.

**Limitation to remember:** two Pods sharing ServiceAccount `checkout` typically look identical at the ServiceAccount identity level. Distinguishing specific Pods, deployments, or images requires additional issuer-verified attributes and corresponding controls; reading Pod name from a header is insufficient.

### 4.3. Workload identity federation and token exchange

A workload running in system A may need to access cloud APIs in system B. Instead of placing long-lived access keys for B inside containers, systems can use **federation**:

1. The workload obtains a short-lived token issued by issuer A, bound to the appropriate identity and audience.
2. The workload sends that token to B's **security token service (STS)** or token exchange endpoint.
3. B verifies the signature, issuer, audience, expiration, subject, and configured trust conditions; it then issues short-lived credentials for a permitted role.
4. The workload uses the new credentials to call B's resources within that role's scope.

For example, only `system:serviceaccount:payments:checkout` from the **exact Kubernetes cluster/issuer** is allowed to exchange a token for read access to a queue. Never configure trust policies like "any token from this issuer gets admin rights." Constrain the exact attributes STS actually verifies, and prevent tokens meant for another service from being accepted by validating `aud` and the exact trusted partner.

### Quick comparison

| Mechanism | Typical evidence | What must be protected |
| --- | --- | --- |
| Static secret/API key | Caller knows secret | Hard to rotate, easy to copy and share; does not prove which instance is running |
| mTLS with workload cert | Possession of private key and cert from trusted CA | Private key, certificate lifecycle, trust domain, and ID allowlist rules |
| ServiceAccount token | Cluster-issuer-signed token with subject and audience | Token storage, audience/issuer verification, ServiceAccount permissions |
| Workload federation | Source issuer token exchanged by STS for target credential | STS trust conditions, role mapping, audience, and short-lived tokens |

These mechanisms can be combined. Selection depends on infrastructure, threat model, workload lifecycle, and automated credential issuance/revocation capabilities.

## 5. From authenticated identity to access decision

Suppose `orders` allows only the `checkout` workload in namespace `payments` to read order status; payment updates belong to a different workload. The system must separate the **authenticated principal** from self-asserted request fields.

```text
# Illustrative pseudocode: not a complete token validation implementation.
request -> verifier:
    credential = extract from mTLS or Authorization header
    principal = verifyCredential(
        credential,
        trustedIssuer = "issuer-prod",
        expectedAudience = "orders-api",
        allowedAlgorithmsAndKeys = configuredTrust,
        checkExpiration = true
    )
    if principal invalid: DENY

    if principal.subject != "system:serviceaccount:payments:checkout": DENY
    if principal.environment != "production": DENY
    if request.action != "orders.read": DENY
    if !policyAllows(principal, request.resource): DENY

    ALLOW
```

`environment` in the example must come from a verified issuer/claim or trusted config mapping—**never** from `request.body.environment`. With mTLS, replace JWT validation with certificate, trust domain, and peer identity verification. The snippet expresses **policy intent** and does not replace proper token verification libraries, CAs, or authorization engines.

If the request also acts on behalf of a human user, store workload identity and user identity separately and verify the delegation context. A service using machine privileges to act for a user must enforce explicit rules on who is authorized and which actions are allowed; this is a common site of **confused deputy** vulnerabilities (a high-privilege service tricked into acting on behalf of an unauthorized party).

## 6. Workload identification mistakes that create vulnerabilities

| Mistake | Consequence | Defense |
| --- | --- | --- |
| Trusting client-sent `X-Service-Name: checkout` | Attacker claims to be a trusted service | Assign principal only after mTLS/token verification; proxies must strip client-supplied identity headers |
| Allowing access based on internal IP or DNS | Any workload on the same network can spoof a trusted location | Require identity authentication per connection/request; treat IP as supplementary signal only |
| Two environments sharing credentials or issuers without constraints | Staging token accepted in production | Separate trust domains/issuers, audiences, and environment policies |
| Many services sharing one high-privilege account | Hard to trace; one compromise exposes the entire system | Distinct identities per role, least-privilege separation |
| Token read from logs, secret volumes, or metadata endpoints | Attacker replays token within validity window | Restrict token access, short TTL, never log credentials, block SSRF/metadata access, consider proof-of-possession or channel binding where supported |
| Decoding JWT without verifying signature and `aud` | Accepting forged tokens or tokens meant for other services | Verify issuer, algorithm, key, signature, expiration, audience, and subject |
| Attacker deploys Pod with privileged ServiceAccount | Obtains valid credentials for a high-privilege identity | RBAC and admission policies restricting Pod creation / ServiceAccount selection, restrict credential issuance |
| Skipping credential revocation/rotation | Deleted workload's credentials remain usable | Short-lived credentials, automated rotation, revocation and invalidation where needed |

**Replay does not disappear just because a token is signed.** A signature proves issuer and integrity; a stolen bearer token can still be replayed while unexpired. Keep lifetimes short, restrict `aud` and scopes, protect tokens from exposure; where stronger protection is needed, use proof-of-possession or channel binding.

**Phishing-like attacks as mis-issuance:** unlike humans typing passwords into fake sites, workloads typically face spoofed token endpoints, request redirection, secret theft, or metadata API abuse. Trusted issuer configuration, DNS/TLS protection, egress controls, and metadata access restrictions must all be evaluated in the threat model.

## 7. Designing a secure workload identity lifecycle

A system should treat workload identity as a **lifecycle-managed resource**, not a static name configured once:

1. **Declare:** define the identity needed for each service, job, environment, and tenant scope. Avoid a single global identity for unrelated tasks.
2. **Provision:** the issuer checks workload attributes from trusted sources and issues credentials only per policy. Never let apps choose arbitrary subjects.
3. **Use:** the workload presents credentials over a protected channel; the verifier validates everything before assigning a principal and enforcing policy.
4. **Renew:** automatically rotate short-lived tokens/certificates; apps reload credentials without extended downtime. Never log credentials or bake them into images.
5. **Update/revoke:** when roles, namespaces, workloads, or trust relationships change, update issuance policies and token permissions; handle already-issued credentials via TTL and practical revocation mechanisms.
6. **Observe:** log the **authenticated subject**, issuer/trust domain, action, allow/deny decision, timestamp, and correlation ID; avoid logging raw tokens, private keys, or secrets.

### Pre-production verification questions

| Question | Expectation |
| --- | --- |
| Will another Pod on the same network sending `X-Service-Name: checkout` be accepted? | No; valid workload authentication evidence is required |
| Can a validly signed token with `aud=metrics-api` call `orders-api`? | No; audience must match target service |
| Is a certificate from the staging CA accepted as production? | No, unless an explicit trust relationship and policy permit it |
| Can an expired token or revoked credential (where supported) still be used? | No; verifier and issuance system enforce proper lifecycle |
| Can job `reporting` sharing a ServiceAccount with `checkout` be distinguished? | Not via ServiceAccount alone; issue separate identities or verify additional attributes |
| Can authenticated `checkout` perform admin operations? | No; access permissions are independent of authentication |
| What if a workload is compromised while holding a valid token? | Requires least privilege, short TTL, anomaly detection, isolation, and revocation; authentication alone does not detect all malicious behavior |

## 8. Practice scenario

**Context:** a company has three workloads in a cluster: `checkout`, `orders`, and `billing`. All three share the same static secret `API_KEY`, the gateway logs `X-Service-Name`, and `orders` lets any internal request read order data by default.

**Requirement:** redesign the flow so `checkout` can read orders, `billing` can only update payment status, and a rogue Pod or test-environment workload cannot impersonate either service.

**Solution approach:**

- Issue separate identities for `checkout`, `orders`, and `billing`, separating trust domains or issuers per environment. Bind dynamic credentials to each workload using projected tokens/federation or mTLS.
- Have the gateway or target service verify credentials and extract the principal from verification output; use service name headers only for non-sensitive purposes if handled safely.
- Define policies `checkout -> orders.read`, `billing -> payment.update`; deny out-of-scope operations even when credentials are valid.
- Protect credential issuance, prevent unauthorized Pods from borrowing ServiceAccounts, limit credential lifetimes, and handle token exposure.
- Test with requests from rogue Pods, wrong-audience tokens, staging credentials, expired tokens, and valid subjects requesting unauthorized actions.

### Self-check

1. **Why are DNS names or IP addresses insufficient to identify a workload?** Because they describe network paths/locations, not proof that the caller controls credentials issued to the right subject.
2. **What does a ServiceAccount token prove, and what does it not prove?** A valid token proves issuer-asserted claims about the ServiceAccount identity within token scope; that token alone does not inherently prove the container image or full process integrity.
3. **Should a validly signed token sent to the wrong API be accepted?** No. Audience and context binding are part of authentication.
4. **If mTLS authentication succeeds, is authorization still needed?** Yes. Authentication tells you which peer is communicating; authorization decides what that peer may do.

**Key takeaway:** Secure workload identification is a control chain: **running workload → trusted identity issuer → credential bound to right subject → context-aware verifier → least-privilege authorization**. Only when every link is verified consistently can a system trust that an inter-service request came from a recognized workload rather than a self-asserted name or address.
