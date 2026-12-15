# Certificate Validation

## 1. HTTPS requires verifying the right peer

An encrypted connection alone is insufficient to prove the client is communicating with the intended service. If the client accepts any certificate presented by the other side, an intermediary can present its own certificate and receive data over a channel that is still encrypted.

Certificate validation is the process of evaluating a certificate and trust conditions to decide whether to accept the other party's identity in a connection. For HTTP clients using HTTPS, two questions must be separated: does the certificate satisfy trust policy, and does the identity presented by the certificate match the service the client intends to call?

In the security requirements module, the goal is to translate "use HTTPS" into verifiable obligations: which client verifies, which trust source is used, which name is matched against, how errors are handled, and what evidence proves invalid cases are rejected.

After this lesson, learners can:

- Distinguish certificate validation, hostname verification, and TLS channel establishment.
- Identify reference identity, trust anchors, and connection boundaries in HTTP architecture.
- Specify behavior for certificates with wrong names, expired validity, untrusted chains, or non-compliant revocation status.
- Avoid troubleshooting methods that disable checks.
- Build acceptance criteria, certificate replacement plans, and safe recovery procedures.

## 2. Threat model and assets to protect

Suppose the learning service calls the notification API to send course enrollment information. The request contains service credentials and learner data. The service calls over HTTPS, but client configuration accepts all certificates because the test environment previously used a private CA.

When that configuration enters operations, an actor controlling a point on the network path or a redirected target can present an invalid certificate and the client will still proceed. Threatened assets include credentials, personal data, response integrity, and actions the client executes based on that response.

Scenarios that must be included in the model:

- A certificate with a valid trust chain but issued for a different service name.
- A certificate with the right name but not chaining to a client-approved trust anchor.
- A certificate or authentication conditions no longer valid by time and policy.
- A proxy or service mesh adding another TLS hop without a clear verification owner.
- A client changing targets after redirect or failover while reusing trust assumptions from the previous target.
- An operational hotfix enabling skip-verification mode that is never removed.

Certificate validation protects the identity of the TLS endpoint in the chosen model. It does not prove the application on the other side has no vulnerabilities, that returned content is business-valid, or that the caller is authorized to perform every action.

## 3. Trust chain and endpoint identity are two separate layers

### 3.1. Certificate chain

A simple model includes the service certificate, one or more intermediate CA certificates, and a trust anchor configured as trusted by the client. The server sending along a self-signed certificate does not automatically make it a trust anchor.

Under the PKIX model, evaluating a certification path is not merely reading the issuer name. It includes signatures, validity periods, constraints, and appropriate key usages; the trust anchor is an input to trust policy. [RFC 5280 on certificates and certification path validation](https://www.rfc-editor.org/rfc/rfc5280.html).

Do not replace the validator with a few `issuer == subject` comparisons or a single `notAfter` check. Specify the required policy outcome; the execution mechanism should be the platform's standard verification component properly configured and tested.

### 3.2. Service identity the client intends to call

The client must have a reference identity: the service identity the application intends to connect to. With standard HTTPS, the starting point is the host of the target URL approved by the application, not a name the certificate self-declares and asks the client to trust.

RFC 9525 specifies matching DNS via SAN `dNSName`, not using Common Name as a fallback identity; IP uses SAN `iPAddress`. Wildcards are restricted to the entire leftmost label and match a single label. For example, `*.learning.example` matches `api.learning.example`, not `learning.example` or `a.api.learning.example`. [RFC 9525, service identity verification rules](https://www.rfc-editor.org/rfc/rfc9525.html#section-6).

A system with stricter requirements may restrict wildcards or require a very specific set of names. This is a system policy choice, which must be explicitly stated and tested, not inferred from the fact that a CA issued the certificate.

### 3.3. Combining the two decisions

| Trust chain | Endpoint identity | Decision under illustrative HTTPS policy |
| --- | --- | --- |
| Valid | Matches | Proceed with remaining checks and handshake |
| Valid | Mismatch | Reject |
| Invalid | Matches | Reject |
| Unverifiable | Undetermined | Do not treat as an authenticated connection |

One condition must not compensate for the other. "Certificate issued by a well-known CA" does not fix a wrong-endpoint error. "Name looks right" does not fix the lack of an appropriate trust source.

## 4. Determining the right reference identity from the start

### 4.1. URL, DNS, SNI, and HTTP Host have different roles

An application may intend to call `https://api.learning.example`. DNS helps find the address to connect to; SNI helps the server select a configuration or certificate for the service name; HTTP Host or authority participates in routing at the HTTP layer. None of these components on their own replace the certificate identity verification decision.

SNI conveys the service name during TLS setup so the server can choose the appropriate service. It is not a verification result proving the server is trustworthy. [RFC 6066, Server Name Indication](https://www.rfc-editor.org/rfc/rfc6066.html#section-3).

Do not change the reference identity to an arbitrary name taken from the certificate just to make the match succeed. Nor should you modify HTTP Host and assume hostname verification has been properly updated; the HTTP layer and TLS authentication layer need consistent design.

### 4.2. Calling by IP address

If a feature is configured to call an IP instead of a DNS name, certificate issuance and acceptance requirements must match that IP identity. Do not fix this by disabling hostname verification simply because the existing certificate was issued for a DNS name.

Another option is configuring the application to use a stable service name while letting infrastructure resolve where that name routes. This decision must align with routing, SNI, failover, and the system's allowed-destination controls.

### 4.3. Redirects and failover

A redirect response can send the client to a different authority. A valid certificate on the initial target does not prove the new target is allowed. Each new connection must satisfy its verification policy; whether that target is authorized to be called or receive credentials is an additional decision.

Requirements for integration clients may choose not to follow redirects automatically, or only follow within a defined target scope. Do not automatically switch from HTTPS to HTTP to continue business logic upon a verification error.

Failover must also be designed upfront: what identity, trust policy, and data-receiving permissions does the backup endpoint have? Do not pick an uncatalogued backup address just because the primary endpoint is experiencing a certificate error.

## 5. Trust policy must have a source and scope

### 5.1. Public CA and private CA

An HTTP client calling Internet services can use a platform-managed trust anchor source per organizational policy. Clients calling internal services may need a separate CA set. Both require a trustworthy provisioning source and a change process.

Do not fetch a trust anchor from the unverified connection itself and automatically add it to make the connection succeed. Initial trust establishment must use an administrative channel or appropriate authentication mechanism.

Private CA does not mean skipping checks for name, validity period, or purpose. "Internal" describes the environment; it does not prove that any certificate inside the network has the right to represent every service.

### 5.2. Truststore and keystore do not share the same purpose

In Java configuration context, trust material is used to decide whether to trust a peer; key material is used when a side must present an identity and prove possession of the corresponding private key. One file format can contain multiple entry types, but the roles of the data in configuration must still be separated.

Requirements should specify which component loads trust material, who is allowed to modify it, which clients it applies to, and how it is deployed across instances. Do not replace the process-wide truststore to fix one integration without evaluating other affected connections.

### 5.3. Limiting trust scope

Adding a CA expands the set of certificates a client accepts. Therefore, changing a truststore is a security policy change, not merely a file copy operation.

If an integration only needs to trust one specific internal PKI, a dedicated client configuration can be provisioned rather than putting all development CAs into the shared trust source. Scoping choices depend on architecture, but must have an owner and evidence that they do not broaden trust unintentionally.

### 5.4. Development and testing environments

Testing environments can use a test CA and certificates issued for the exact names in that environment. This keeps verification mechanisms active and helps detect configuration errors before deployment.

Do not use "trust all in dev" as the sole configuration path. If the production mechanism differs completely from the test environment, test evidence may not reflect actual client behavior once deployed.

## 6. Time, revocation, and verifiability

### 6.1. Time is a security input

Certificates have a validity period; clients need a sufficiently reliable time source for their policy. Clock skew can cause valid certificates to be rejected or an invalid temporal state to be accepted.

Operational requirements must define synchronization, drift detection, and time error handling. Do not fix clock incidents by disabling certificate validity checks.

Upcoming expiration alert thresholds are an operational choice. They should be chosen based on re-issuance, deployment, and rollback times, not an arbitrary default number with no owner.

### 6.2. Revocation cannot be inferred from a successful handshake

OCSP is a mechanism for querying certificate status, returning results such as `good`, `revoked`, and `unknown`; it has specific rules regarding responder source and status freshness. `unknown` does not mean the certificate is confirmed unrevoked. [RFC 6960 on OCSP](https://www.rfc-editor.org/rfc/rfc6960.html).

Systems need a revocation policy matching actual clients and PKI: which mechanism is used, maximum freshness, timeout, caching, and behavior when qualifying information is unavailable. Do not write "has OCSP" without knowing whether the client requests, checks, and handles results per policy.

### 6.3. Hard fail and soft fail must be decided intentionally

If policy requires halting when revocation status cannot be verified, availability of the status source and behavior during network disruption must be factored in. If certain cases without fresh information are accepted, the conditions and remaining risk must be explicitly stated.

Do not equate soft fail due to an unreachable status source with accepting a result verified as revoked. These are two different scenarios requiring separate acceptance test cases.

### 6.4. Caching, connection reuse, and policy change timing

Do not assume every HTTP request performs a brand new certificate verification. Clients may use connection pools or TLS session resumption by design.

If revocations, truststore changes, or policy updates must take effect within a specific timeframe, how open connections, sessions, caches, and un-updated instances are handled must be defined. Updating a configuration file does not prove existing connections have been re-evaluated.

## 7. Multi-hop architectures must specify who verifies whom

### 7.1. TLS termination creates a new boundary

Having HTTPS in the browser does not prove every hop from edge to backend or from backend to integrated services is authenticated. If TLS terminates at an intermediate component, the subsequent connection is a separate trust relationship.

| Illustrative hop | Peer verifier | Target identity to identify | Trust source to manage |
| --- | --- | --- | --- |
| Browser to edge | Browser | Website name user accesses | Browser environment trust policy |
| Edge to learning service over TLS | HTTP client at edge | Configured backend service name | Trust policy for backend connection |
| Learning service to notification API | Learning service HTTP client | Approved integration endpoint | Integration client trust policy |

If a hop does not use TLS by architectural decision, its protection boundary and risks must be documented separately. Do not attach the "end-to-end HTTPS" label to the whole flow based solely on the edge certificate.

### 7.2. TLS inspection and enterprise proxies

A proxy may terminate TLS and present a certificate issued by the organization's PKI. When the client trusts that PKI, the peer directly authenticated on the client hop is the proxy per the deployment model, not an unterminated channel to the origin server.

If an organization uses this model, scope, allowed data types, proxy permissions, and how the proxy verifies upstream must be explicitly specified. Do not add an interception tool's CA to all environments just to make a diagnostic session work.

### 7.3. mTLS still requires application authorization

In mTLS, the server also verifies the client's certificate against client identity policy. Rules mapping client identity and permissions must be defined separately; do not copy server hostname matching rules indiscriminately for all client certificates.

A client with a valid certificate is not implicitly permitted to invoke every function. After channel and identity authentication, the application still needs function, object, and business scope authorization.

### 7.4. Certificate pinning is an additional decision

If the threat model requires further restricting the set of accepted keys or certificates, pinning can be evaluated. What is pinned, which targets it applies to, distribution mechanisms, backups, key rotation, and recovery from configuration drift must be clearly stated.

Do not add a fingerprint comparison and skip all chain and identity checks without an explicitly defined equivalent trust model. Nor should you auto-learn a pin from the first unverified connection if the contract does not permit trust-on-first-use establishment.

An overly rigid pin lacking a change process can cause service outages. Security requirements must cover the full lifecycle, not just matching conditions at coding time.

## 8. Java HTTP client examples

### 8.1. Use platform mechanisms, retain identity checks

Java `HttpClient.Builder` allows configuring `SSLContext`, TLS parameters, and redirect policies. When no custom context is provided, the client uses the default context. These are configuration points to control in client design. [Java HttpClient.Builder](https://docs.oracle.com/en/java/javase/25/docs/api/java.net.http/java/net/http/HttpClient.Builder.html).

Illustrative example:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import javax.net.ssl.SSLParameters;

public final class NotificationHealthClient {
    public static void main(String[] args) throws Exception {
        SSLParameters parameters = new SSLParameters();
        parameters.setEndpointIdentificationAlgorithm("HTTPS");

        HttpClient client = HttpClient.newBuilder()
            .sslParameters(parameters)
            .connectTimeout(Duration.ofSeconds(5))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("https://api.learning.example/health"))
            .timeout(Duration.ofSeconds(10))
            .GET()
            .build();

        HttpResponse<Void> response = client.send(
            request,
            HttpResponse.BodyHandlers.discarding()
        );

        System.out.println(response.statusCode());
    }
}
```

The address in the example is an illustrative name, not a real service to call. Timeouts are example values and must be replaced with the product's time budget. The snippet does not fully configure revocation policies, private CAs, algorithms, or connection lifecycles.

`setEndpointIdentificationAlgorithm` selects the endpoint verification mechanism during handshake when the algorithm is set appropriately. It is not where trust anchors are loaded. [Java SSLParameters, endpoint identification](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/net/ssl/SSLParameters.html#setEndpointIdentificationAlgorithm(java.lang.String)).

Do not infer that this example automatically proves all conditions of the chosen certificate profile. If SAN-only or stricter revocation policies than runtime behavior are required, support in the exact version and provider must be verified, appropriate mechanisms configured, and dedicated acceptance cases written. The algorithm name `HTTPS` is not an automatic guarantee of every service identity standard revision.

### 8.2. Raw TLS sockets require special attention

JSSE documentation clearly distinguishes using `SSLSocket` or `SSLEngine` directly: these classes do not automatically guarantee the hostname matches identity information unless the application enables or performs appropriate endpoint identification. [JSSE guide on endpoint identification](https://docs.oracle.com/en/java/javase/25/security/java-secure-socket-extension-jsse-reference-guide.html).

Partial configuration example, with `socket` already created for the right target from a managed context:

```java
SSLParameters parameters = socket.getSSLParameters();
parameters.setEndpointIdentificationAlgorithm("HTTPS");
socket.setSSLParameters(parameters);
socket.startHandshake();
```

This is not a complete HTTP client. When the function is HTTP, an appropriate HTTP client should be chosen instead of re-implementing parsing, redirects, and protocol rules unnecessarily.

### 8.3. Private CAs must be provisioned via appropriate trust material

If an internal API uses a private CA, the design approach is preparing properly sourced trust material, creating a context with a standard trust manager per policy, and attaching it to the client that needs it. Do not replace the trust manager with a callback that always accepts certificates.

Loading trust material must produce clear startup or configuration errors when missing, malformed, or improperly sourced. Do not catch truststore loading errors and fall back to skip-verification mode.

Within the same process having multiple integrations, avoid unintentionally changing global defaults. A dedicated client configuration helps express scope, but how that client is instantiated and reused still needs control.

## 9. Specifying verifiable security requirements

### 9.1. Explicitly state subject, target, and conditions

Weak requirement:

> Every API must use SSL and a valid certificate.

This sentence does not specify who verifies, which CAs are trusted, which name is matched, which connection segments are covered, or how failures are handled when the checking mechanism yields no result.

Clearer requirement:

> The learning service's HTTP client must only send credentials and business data to the notification endpoint after successfully verifying TLS identity according to the chosen profile. The profile must define the reference identity, trust anchor source, validity conditions, revocation policy, and platform constraints. Any failure to meet the profile must prevent sending business requests to the unauthenticated peer; checks must not be automatically disabled or switched to HTTP.

For a requirement to be executable, the profile must be an owned configuration and set of criteria, not an empty label.

### 9.2. Illustrative requirement set

| ID | Requirement | Expected evidence |
| --- | --- | --- |
| CV-01 | Every outbound HTTP connection with in-scope data must have an owner, allowed target, and verification profile | Client, endpoint, and configuration catalog |
| CV-02 | Reference identity must come from an approved target, not inferred from the certificate sent by the peer | Wrong-identity tests and target configuration |
| CV-03 | Client must enforce chain and identity verification using a standard profile-compliant mechanism | Untrusted certificate and wrong-endpoint cases |
| CV-04 | Trust material must have a verified governance source, scope, and change process | Distribution records, change permissions, and configuration readback |
| CV-05 | No fallback path disables checks or switches to HTTP on verification failure | Failure testing and error-branch inspection |
| CV-06 | Revocation behavior, timeout, and freshness must be defined; revoked results must not pass | Revoked, unknown, stale data, and unavailable status source cases |
| CV-07 | Redirects and failover must follow target policy and verify on each new connection | Authority change and backup endpoint cases |
| CV-08 | Trust policy updates must have published effective bounds across instances, pools, and TLS state | Update tests and convergence timing |
| CV-09 | Certificate or CA rotation must have rollout and rollback plans preserving verification | Rotation drills with real clients |
| CV-10 | Verification errors must be observable without logging secrets or unnecessary data | Log schema, metrics, and access control checks |
| CV-11 | Every TLS hop through proxies, edge, or mesh must have clear verification responsibility | Connection map and per-hop evidence |
| CV-12 | When network revocation status is needed, queries must have bounded resources and appropriate targets | Egress config, timeouts, and controlled failure tests |

These IDs only illustrate how to structure a specification. Profiles, time limits, and coverage must be defined for the actual system.

### 9.3. Traceability from asset to evidence

```text
Asset: integration credentials and learner data
    ↓
Threat: client sends request to peer with wrong-identity certificate
    ↓
Requirements: CV-02, CV-03, and CV-05
    ↓
Design: centrally managed client per profile; no skip-check override
    ↓
Evidence: peer with trusted chain but wrong endpoint is rejected;
no credentials or business HTTP body received
```

A wrong-name certificate case is particularly useful because it separates hostname verification from trusting a CA. If tests only use an untrusted self-signed certificate, the client might fail at the chain step without proving it checked the target identity.

## 10. Acceptance criteria and test data

This section describes evidence needed when implementing requirements, not a claim that a system has already been tested just because the document lists test cases.

### 10.1. Use real clients in a controlled environment

Testing must use an HTTP client and configuration close to actual deployment: corresponding runtime, provider, truststore, proxy, container, and configuration loading mechanism.

A command-line tool verifying successfully does not prove the Java application uses the same truststore or policy. Conversely, a browser trusting an internal CA does not prove a JVM in a container trusts that CA.

Purposefully create test data: test CAs, certificates with matching names, mismatched names, expired dates, or other policy scenarios. Do not use real credentials and do not interfere with infrastructure outside test scope.

### 10.2. Case matrix

| Case | Setup | Result under illustrative profile |
| --- | --- | --- |
| Valid | Endpoint and authentication data meet full profile | Business request permitted |
| Wrong endpoint | Trusted chain but certificate does not represent target | Reject, send no credentials or business body |
| Untrusted source | Right name but does not chain to approved trust anchor | Reject |
| Expired or not yet valid | Controlled test time and corresponding condition | Do not accept outside profile |
| Missing path-building component | No valid certification path in isolated test environment | Reject rather than skipping checks |
| Inappropriate usage or constraints | Certificate created to violate profile conditions | Reject per verification mechanism |
| SAN-only | Only matching Common Name, failing profile SAN requirement | Do not fall back outside chosen policy |
| Out-of-scope wildcard | Target name outside profile-allowed set | Reject |
| Revoked | Verified status source reports revoked | Do not accept that certificate |
| Qualifying status unavailable | Timeout, unknown, or overly stale info | Execute published policy properly |
| Redirect | New target unapproved or non-compliant with profile | Do not send data to out-of-policy target |
| Rotation | New certificate or CA deployed per plan | Client continues verifying properly; no trust-all needed |
| Trust material load error | Missing or malformed config | Report error and do not fall back to skip checks |
| Multiple instances | Some instances still have old configuration | Detect and remediate within chosen convergence bounds |

Missing-intermediate tests need to control auxiliary sources or validator caches. If the client already has the required intermediate, the server omitting it may not produce a path-building failure. Tests must be set up for the exact property being verified.

### 10.3. Verify no data is sent before conditions are met

Do not only observe exceptions on the client. The test peer must be observed to confirm it receives no business HTTP requests carrying credentials or in-scope bodies when verification fails.

This evidence does not require zero network bytes. TCP establishment and TLS exchange may have occurred. What must be proven is that in-scope application data is not transmitted to a peer that has not satisfied defined authentication conditions.

If the product uses session resumption or special data-sending optimizations, incorporate them into a separate model. A fresh connection case does not automatically prove all state-reuse paths follow the same policy effective timing.

### 10.4. Check error-handling branches

Timeout, truststore read error, status source error, and handshake error branches must be exercised. Confirm these branches do not instantiate another client with relaxed configuration to retry.

Retries may help transient errors per policy, but cannot fix a wrong-identity certificate. Retry loops need limits and must retain the same verification requirements; do not relax acceptance on each failure.

### 10.5. Insufficient evidence

- A URL starting with `https://` does not prove the client verifies properly.
- A completed handshake does not prove all additional profile conditions are met.
- Having a truststore does not prove the exact truststore is loaded by the running client.
- One valid endpoint working does not prove invalid endpoints are rejected.
- Checking with another tool does not prove application runtime behavior.
- A new certificate installed on the server does not prove all client instances can connect.

Evidence should record reference identity, configuration version, runtime/provider, trust material set, involved proxies, and whether connections are fresh or reused. Secrets need not be logged for traceability.

## 11. Operations and certificate lifecycle

### 11.1. Inventory from the consumer side

A service may use clients across multiple libraries: calling APIs, downloading documents, sending webhooks, health checks, or background jobs. Inventorying certificates only at ingress fails to cover outbound connections.

Each consumer needs an owner, endpoint, trust source, and profile. If a library creates its own separate client, that behavior must enter the catalog and acceptance evidence.

### 11.2. Preparing certificate and CA rotation

A rotation plan may include:

1. Check names and purposes of the new certificate against real consumers.
2. Confirm required trust material is present or securely distributed.
3. Test on supported runtimes and proxy paths.
4. Roll out in controlled scope, monitoring handshake and business errors.
5. Complete cutover, handling old pools or state per policy.
6. Revoke or remove old configuration when no longer needed, per approved lifecycle.

Overlap windows between old and new configurations must have purpose and expiration. Rollback must not mean enabling trust-all or accepting any hostname.

### 11.3. Observing errors without exposing secrets

Logs may record the client, policy-redacted endpoint, verification error type, trust policy version, and correlation ID. Certificate fields used for diagnostics must be restricted by sensitivity, as internal names or identities may also be data not meant for broad distribution.

Do not log private keys, tokens, truststore passwords, or full business payloads just to explain a TLS error. Log access rights and retention periods must be managed.

### 11.4. Incident handling

When connections fail, investigate in evidence-based order: configured target, reference identity, time, actual trust material, presented chain, runtime profile, and proxy path.

If a compromised certificate or CA is discovered, evaluate consumers trusting it and when the new policy takes effect. Do not limit remediation to the certificate-issuing server while overlooking clients, pools, and distribution configs.

Business continuity should rely on approved backup endpoints or policy-compliant queues, rather than downgrading authentication on the failing connection.

## 12. Mistakes to recognize

### 12.1. Always-accept trust manager

A callback returning success for every chain eliminates the trust decision the application needs. It is not a long-term solution for private CAs or deployment errors.

### 12.2. Hostname verifier always returning true

This allows a certificate not representing the endpoint to still be accepted if other layers permit. It erases the boundary between trusting a CA and confirming the right service.

### 12.3. Adjusting target name to match the received certificate

If the client uses data supplied by an unverified peer to pick the reference identity, the check can become self-validating. Targets must come from application intent and approved configuration.

### 12.4. Importing every certificate that fails

Not every error is caused by a missing CA, and not every collected certificate should be trusted. Origin and role must be determined before modifying trust policy.

### 12.5. Checking expiration date alone is sufficient

An unexpired certificate can still have the wrong identity, wrong constraints, or be untrusted. A full profile-compliant verification mechanism is needed; no single check replaces the entire policy.

### 12.6. Handling every error with retries

Wrong names or wrong trust sources do not disappear after multiple attempts. Unbounded retries can also add load and mask configuration incidents. Error behaviors must be categorized and bounded.

## 13. Sample specification for an integration HTTP client

```text
ID: SEC-HTTP-NOTIFICATION-CERTIFICATE-VALIDATION

Assets:
Integration credentials, learner data, and response integrity.

Scope:
All HTTPS calls of the notification client, including background jobs,
health checks, redirects, or failover permitted by the product.

Identity and trust source:
Endpoints come from approved configuration. Reference identity is
determined before receiving a certificate. Trust material has a
verified governance source and applies only within the assigned client scope.

Acceptance conditions:
Chain and identity meet the chosen profile, including validity conditions,
usage constraints, algorithms, and corresponding revocation policy.
Additional conditions such as SAN-only must be enforced and explicitly tested.

Failure behavior:
Do not send credentials or business HTTP bodies to non-compliant peers.
Do not disable checks, change reference identity based on received certificates,
switch to HTTP, or fall back to a relaxed client.

Changes and effective timing:
Define how trust material updates, pools/sessions, and instances are handled.
Have alert thresholds, rotation plans, and rollbacks that retain verification.

Acceptance evidence:
Real client accepts profile-compliant certificates; rejects wrong endpoints,
untrusted chains, and profile violations. Test error branches, confirm no
application data sent, redirects, rotation, and configuration updates.

Owners:
Integration team manages client and endpoints; platform team manages
mechanism and trust material; operations team manages rollout, alerts, and recovery.
```

Certificate validation binds an encrypted channel to the exact identity the application intends to trust. A testable requirement must clearly state the trust source, reference identity, acceptance profile, enforcement timing, and failure behavior; while preserving those assurances across proxies, certificate rotations, and operational incidents.
