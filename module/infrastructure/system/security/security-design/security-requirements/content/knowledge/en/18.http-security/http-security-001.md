# Mandatory HTTPS

## 1. What does mandatory HTTPS mean?

HTTPS is HTTP transmitted over a connection protected by TLS. When properly established and verified, this connection protects confidentiality, data integrity in transit, and server authentication for the client.

A "mandatory HTTPS" requirement does not just mean the login page has a secure connection icon. It must clearly answer:

- Which endpoints, hostnames, and communication flows must use HTTPS.
- Which network hops the data may traverse after TLS is decrypted.
- Which component verifies the certificate and identity of the peer.
- How plain HTTP requests are handled.
- When a handshake, certificate, or configuration error occurs, whether the system fails safely or falls back to a weaker connection.
- Who is responsible for configuration, renewal, and verification.

In a security requirements module, the goal is to achieve a testable implementation contract, rather than merely stating "the system uses SSL".

### 1.1. Three main objectives

| Objective | Meaning |
|---|---|
| Confidentiality in transit | A network observer cannot read protected HTTP content simply by capturing traffic |
| Integrity in transit | Data tampered with inside the connection is detected by TLS protection mechanisms |
| Server authentication | The client checks that it is connecting to a server whose identity matches its certificate and trust policy |

This is transport-layer protection. If the client machine, server machine, or TLS termination point is compromised, data can be read where it exists in plaintext.

HTTPS also does not hide all network metadata. IP addresses, timing, sizes, and other connection details may still be observable depending on the protocol and infrastructure. It should not be specified that HTTPS makes traffic completely invisible.

### 1.2. What HTTPS does not replace

HTTPS does not on its own:

- Verify that the caller has permission to read an object.
- Prevent SQL injection or XSS.
- Verify that a website is not phishing.
- Protect data that has already been written to logs.
- Encrypt data in the database.
- Make tokens time-bound or revocable.
- Control destination URLs to prevent SSRF.

An untrusted server can still possess a valid certificate for its domain. Domain authentication and business trust are two separate concerns.

## 2. From threat model to HTTPS scope

### 2.1. Scenarios to prevent

Example assets:

- Credentials, session cookies, and access tokens.
- Personal data in API responses.
- Document contents or payment information.
- Administrative commands and configuration changes.
- Integrity of JavaScript, CSS, and UI assets.

Typical threat scenarios:

| Scenario | Risk-inducing condition | Derived requirement |
|---|---|---|
| Observing credentials on the network | Client sends login over HTTP | Do not send credentials before the HTTPS connection is verified |
| Tampering with page content | HTML or scripts loaded over HTTP | Documents and assets must traverse an appropriately protected channel |
| Interception when calling APIs | Client skips certificate checks | Verify the trust chain and hostname |
| Plaintext data after load balancer | TLS only protects the external hop | Identify and protect internal hops according to the threat model |
| Spoofing HTTPS indicators | Backend trusts headers from any client | Only trust metadata provided by a verified proxy |
| Downgrade on error | Client falls back to HTTP | No fallback for flows requiring HTTPS |

Even a response containing no secret data may still need HTTPS to protect integrity. For example, JavaScript modified in transit can later operate inside the user's session.

### 2.2. Inventory by flow, not just by page

The scope to review includes:

- The main website and all APIs.
- Login, logout, account recovery, and callback pages.
- Administrative, health, or diagnostic endpoints containing sensitive data.
- Uploads, downloads, and links to object storage.
- Inbound and outbound webhooks.
- Mobile apps, CLIs, SDKs, and server-to-server integrations.
- Redirects through identity or payment services.
- Subdomains and secondary hostnames.
- Staging environments or internal tools using real data.

A route that does not appear in the UI can still be called directly. Requirements should not rely solely on the links that the frontend currently generates.

### 2.3. What data must not be sent over HTTP?

A clear rule can be:

> Clients must not send credentials, tokens, session cookies, or sensitive business data over plain HTTP. The rule applies before the first request, before sending a body, and before automatically following redirects.

The "before the first request" point is critical. If the client sends a password over HTTP and only then receives a redirect to HTTPS, the initial data has already traveled across the network in plaintext. A redirect does not undo that exposure.

## 3. Policy for plain HTTP

### 3.1. Public websites and APIs have different needs

For websites, an HTTP hostname may be kept to redirect users to the HTTPS version.

For APIs, clients should be configured with HTTPS from the start. Automatically redirecting an insecure API request to HTTPS can create the impression that sending credentials over HTTP is acceptable.

An illustrative contract:

| Request type | Policy |
|---|---|
| Public GET/HEAD navigation with no sensitive data | May redirect to a fixed HTTPS hostname |
| Login request or request with credentials over HTTP | Do not process business logic; client must use HTTPS from the start |
| POST/PUT/PATCH/DELETE over HTTP | Do not forward to business services |
| Internal API not needing an HTTP port | Block access path or do not open an HTTP listener |
| Health check with infrastructure exception | Dedicated restriction, minimal data, not used as an application entry point |

This is a policy example, not a single HTTP rule for every system. What is mandatory is defining appropriate behavior and ensuring plain HTTP does not become an entry path for using sensitive application features.

A server receiving a sensitive HTTP request and rejecting it only prevents further processing; it does not make the data already transmitted to the server confidential. Clients must also comply with the requirement.

### 3.2. Redirect is not the sole control

Redirects are useful for navigation but have limitations:

- The first request may already have been observed or tampered with.
- API clients may not follow redirects.
- Some clients change the method or body depending on the redirect code and configuration.
- Credentials may be forwarded unintentionally if the client handles them improperly.
- Redirects may be constructed from an untrusted Host header or parameters.

Therefore, do not write:

> Every HTTP request is redirected so data is always encrypted.

Write:

> Clients are configured to use HTTPS directly. The HTTP listener, if retained, only performs public redirect behavior or rejects per policy; it does not serve sensitive flows.

### 3.3. Redirect targets must be controlled

HTTPS targets should be based on a configured origin or a list of valid hostnames. Do not concatenate an unverified Host header verbatim into Location.

Conceptual example:

```text
Fixed target:
https://portal.example + policy-valid path

Do not use arbitrarily:
"https://" + any Host value sent by the request
```

Nested redirect parameters must also be controlled. Redirecting to an arbitrary HTTPS URL can still lead the user to an out-of-policy destination.

If a URL contains sensitive data in the query, redirecting does not resolve the risk of data appearing in logs, history, or URL-recording locations.

## 4. TLS termination and subsequent hops

### 4.1. Where does HTTPS terminate?

A common architecture:

```mermaid
flowchart LR
    A["Browser / client"] -->|"TLS"| B["CDN / reverse proxy"]
    B -->|"Hop to origin"| C["Load balancer / gateway"]
    C -->|"Hop to application"| D["Service"]
    D -->|"Data connection"| E["Database / other services"]
```

TLS may be decrypted at the CDN, load balancer, or application. Each termination point sees plaintext HTTP content to perform its function.

Therefore, the statement "end-to-end HTTPS" needs to be defined. An HTTPS connection from the browser to the CDN does not mean data is encrypted all the way to the application without the CDN being able to read it.

### 4.2. Specifying each hop

A table can be used:

| Hop | Transport requirement | Identity to verify | Owner |
|---|---|---|---|
| Client → edge | Mandatory HTTPS | Public hostname and trust chain | Edge and application teams |
| Edge → origin | Policy-protected channel | Appropriate origin identity | Infrastructure team |
| Gateway → service | TLS or an evaluated mechanism for that boundary | Service identity | Platform team |
| Service → partner API | HTTPS and endpoint verification | Partner hostname | Integration team |
| Service → data system | Data-protocol-specific transport policy | Data system identity | Data team |

For systems requiring encryption on every network link, the table must specify TLS or approved equivalent protection at each hop, rather than leaving a generic "internal" cell.

If the threat model allows a plaintext hop within a very narrow boundary, the exception must state the location, rationale, access rights, and compensating controls. Do not automatically assume private networks are always trustworthy.

### 4.3. No bypass paths to origin

If the origin remains public over HTTP or another listener without the same controls, callers can bypass the HTTPS edge.

Requirements may include:

- Origin only accepts traffic from authorized components.
- Unnecessary listeners and ports are closed or restricted.
- No secondary hostname serves the same data over HTTP.
- Health checks do not become a path for regular API calls.
- Environment configurations do not automatically create unprotected routes.

Verification must test actual network paths, not just inspect a single proxy configuration file.

### 4.4. Internal TLS still requires peer verification

An encrypted connection that skips certificate checks does not provide the intended identity assurance. For internal origins or services, appropriate trust anchors, valid service names, and certificate issuance policies are needed.

mTLS can authenticate both client and server when required by the design. It does not replace authorization on its own: a service with a valid certificate is not necessarily permitted to call every function or read every tenant.

## 5. Certificates and identity verification

### 5.1. Encryption is not enough without knowing who you are talking to

The client needs to verify according to the chosen stack and policy, including:

- Certificate matches the endpoint name intended for connection.
- Certificate chain terminates at an accepted trust anchor.
- Validity period is appropriate.
- Key usage and certificate constraints per the verification mechanism.
- Additional checks required by system policy.

Certificate revocation handling depends on the environment, library, and policy. If there are specific revocation requirements, enforcement and behavior when status cannot be fetched must be specified, rather than assuming all clients behave identically by default.

### 5.2. Configurations that break assurances

Practices that must be strictly controlled:

- Trust managers that accept all certificates.
- Hostname verifiers that always return true.
- Disabling certificate error checks in SDKs.
- Using skip-verification options when calling real endpoints.
- Automatically falling back to HTTP when the TLS handshake fails.
- Adding a CA or certificate of unknown origin into a shared trust store.

Requirements should not allow these configurations to run against real data under the label "temporary for integration".

If a test environment uses an internal CA, the proper approach is to provision and trust the test CA within scope while still checking hostname and validity period. There is no need to disable all verification simply because a public CA is not used.

### 5.3. Hostnames, IP addresses, and URLs

Certificates are verified against the identity the client intends to connect to. Changing a URL from a hostname to an IP address may cause the identity to no longer match.

Do not resolve this by disabling hostname verification. Use the correct name or a certificate with an identity matching the connection contract.

If the client resolves DNS itself or attaches a custom Host header, you must understand how the library uses the hostname for SNI, certificate verification, and routing. Do not treat changing the Host header as a way to fix certificate errors.

### 5.4. Certificate lifecycle management

Mandatory HTTPS creates operational requirements:

- Track expiration dates and alert before expiry.
- Automated or verified renewal process.
- Install all required intermediate certificates.
- Distribute new certificates to all termination points.
- Store private keys in an appropriate secret management mechanism.
- Restrict people and processes permitted to read keys.
- Have a key/certificate replacement process when compromise is suspected.
- Verify newly added hostnames are properly covered.

A certificate renewed in the secret store but not yet loaded on a node can still cause a portion of requests to fail. Operational evidence must observe the actual serving endpoints, not just the renewal job status.

## 6. TLS policy must be managed

HTTPS requirements must be tied to an organizational or product TLS baseline:

- Allowed protocol versions.
- Accepted cipher suites and configurations.
- Key and certificate policies.
- Client compatibility level to support.
- Process for updating and removing weak configurations.
- Exceptions with owners and expiration dates.

Do not write "use strong configuration" without a baseline to check against. Conversely, do not copy a static list of algorithms into many applications and fail to update them when policy changes.

If the product must support legacy clients, impact must be evaluated and a replacement plan established. Do not let a rare client pull all sensitive endpoints down to a non-compliant configuration.

Successfully negotiating a TLS session also does not prove baseline compliance. You must verify that prohibited configurations are no longer accepted.

### 6.1. No fallback when a secure connection fails

A client might handle errors like:

```text
Try https://...
If error then try http://...
```

For flows requiring HTTPS, this is a violation even if the initial goal is improving availability.

The correct behavior is to halt the request, report a controlled error, and observe the cause. Certificate or network incidents must be handled without silently losing transport protection.

TLS protects the connection, but some optimization capabilities such as early data may have specific replay characteristics. If infrastructure enables such capabilities, state-changing operations must be evaluated against anti-replay policy; do not assume HTTPS automatically makes every request non-replayable.

## 7. HSTS and browser behavior

### 7.1. HSTS complements redirects

HTTP Strict Transport Security allows a server to inform supporting browsers that a hostname must be accessed over HTTPS for a specified duration.

Illustrative header for a short probing phase:

```http
Strict-Transport-Security: max-age=300
```

This number only illustrates the mechanism and is not a default production configuration.

Once the policy is in effect, the browser can upgrade HTTP accesses to the hostname according to the HSTS policy instead of sending an HTTP request first and waiting for a redirect.

### 7.2. Limitations to understand

- HSTS must be received over a valid HTTPS connection to provide the intended assurance.
- An HTTP response carrying HSTS does not replace that trust-establishment step.
- The first visit may not yet be protected by a stored policy.
- Not all HTTP clients or SDKs enforce HSTS.
- Policy is typically tied to the hostname and client-side state, and does not replace origin network configuration.

There is a preload mechanism to help some browsers know a domain's policy in advance. Participation must be evaluated against the current procedures and requirements of the relevant ecosystem; it should not be treated as an option to add arbitrarily.

### 7.3. includeSubDomains has broad scope

A header can request application to subdomains:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

This is a syntax example, not an instruction to apply immediately.

Before using includeSubDomains, subdomains must be inventoried to ensure they can satisfy HTTPS per policy. A legacy subdomain that is not ready may become inaccessible to clients that have received the policy.

A long duration also makes changes difficult to reverse immediately for clients that have cached the policy. A rollout, observation, and incident-handling plan is needed before expanding scope.

### 7.4. HSTS does not replace API client requirements

A backend application calling an HTTP URL must not be considered safe just because the hostname has HSTS for browsers.

API clients must be configured with HTTPS directly and verify endpoints. HSTS is an additional layer for supporting clients, not a universal enforcement mechanism for all software.

## 8. Proxy headers and recognizing secure requests

### 8.1. The backend may not receive TLS directly

If TLS terminates at a gateway, the backend may see a different connection and need metadata indicating whether the external request used HTTPS.

Systems often have forwarding headers containing protocol or host information. The security concern is who is authorized to set those values.

An external request can send a header looking like:

```http
X-Forwarded-Proto: https
```

If the backend trusts this value verbatim from any source, callers can spoof the "secure request" assessment.

### 8.2. Trust proxy contract

Requirements must define:

- Which proxies are trusted and over which network paths.
- How the proxy strips or overwrites forwarding headers from clients.
- Whether the backend can be called directly bypassing the proxy.
- How multi-proxy chains are handled.
- How absolute URLs and redirects are constructed from verified host/protocol.

Do not simply enable a "trust proxy" option across all addresses without cross-checking the deployment architecture.

This metadata can affect Secure cookies, callback URLs, redirects, and scheme checks. Misconfiguration can cause redirect loops or make the application generate insecure links.

### 8.3. Cookies and page assets

Session cookies should have the Secure attribute per policy so they are not sent over plain HTTP. HttpOnly and SameSite attributes address different goals and must be designed separately.

Secure does not encrypt cookie values in storage, does not control object permissions, and does not replace HTTPS.

HTTPS pages must also avoid loading resources over HTTP. Insecure scripts, stylesheets, images, or APIs can cause mixed content or create integrity risks depending on resource type and how browsers handle them.

Do not rely on a single browser's default blocking or upgrading behavior as the application contract. URLs generated by the application must be compliant from configuration.

## 9. Java example: calling a partner over HTTPS without skipping verification

The example below illustrates Java HttpClient on Java 17 and above. The endpoint is a constant controlled by the application, not receiving arbitrary URLs from requests.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public final class PartnerEventsClient {
    private static final URI ENDPOINT =
            URI.create("https://partner.example/api/events");

    private final HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(5))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

    public int sendEvent(String json)
            throws IOException, InterruptedException {
        requireHttpsEndpoint(ENDPOINT);

        HttpRequest request = HttpRequest.newBuilder(ENDPOINT)
                .timeout(Duration.ofSeconds(10))
                .header("Content-Type", "application/json")
                .POST(HttpRequest.BodyPublishers.ofString(
                        json,
                        StandardCharsets.UTF_8
                ))
                .build();

        HttpResponse<Void> response = client.send(
                request,
                HttpResponse.BodyHandlers.discarding()
        );

        int status = response.statusCode();

        if (status >= 300 && status < 400) {
            throw new IOException("Unexpected partner redirect");
        }

        return status;
    }

    private static void requireHttpsEndpoint(URI endpoint) {
        if (!endpoint.isAbsolute()
                || !"https".equalsIgnoreCase(endpoint.getScheme())
                || endpoint.getHost() == null
                || endpoint.getRawUserInfo() != null
                || endpoint.getRawFragment() != null) {
            throw new IllegalArgumentException(
                    "Invalid HTTPS endpoint configuration"
            );
        }
    }
}
```

Design points:

- The HTTPS scheme is checked before sending the body.
- There is no trust manager that accepts all certificates.
- The hostname verifier is not replaced with an always-allow function.
- Does not automatically follow redirects to another destination.
- Does not retry over HTTP when sending fails.
- Includes connection and request timeouts per the illustrative configuration.

The client still depends on trust store, certificate, and runtime environment configurations. These configurations must be properly managed; looking at the code snippet alone does not prove the actual endpoint is verified according to the desired policy.

The example does not yet implement full retries, partner authentication, or status-based business handling. If sending events has side effects, retries need an appropriate idempotency or deduplication policy.

If URLs are obtained from users or dynamic configuration, destination policies, redirect policies, and SSRF controls are also needed. The `requireHttpsEndpoint` function only checks certain syntactic properties, not whether the destination is authorized to be called.

### 9.1. Integration client redirects

A request sent to HTTPS may receive a Location pointing to HTTP or a different host. Do not assume all redirects are permitted just because the initial request used HTTPS.

If the feature genuinely requires redirects, each target must be checked against policy before sending credentials or body, including scheme, allowed origins, and hop limits.

Do not forward credentials to a different origin outside the contract. For some integrations, a simpler and more verifiable approach is disabling redirect support and requiring exact endpoint configuration.

## 10. Turning decisions into security requirements

### 10.1. From vague statements to clear contracts

Vague statement:

> The website must use HTTPS.

Specific statement:

> All routes serving application content, authentication, APIs, and UI assets on inventoried hostnames must be accessed over HTTPS. Clients must not send credentials or sensitive data before TLS is verified. The HTTP listener, if present, must not forward sensitive business requests to the origin and must only perform defined public behavior.

Certificate requirement:

> Clients must verify the endpoint identity and certificate chain according to trust policy. When verification fails, the request halts with a controlled error; there must be no trust-all mode, disabled hostname checking, or HTTP fallback in flows handling real data.

Internal hops requirement:

> Every link after TLS termination must be documented in the data flow diagram along with its protection policy, identity to verify, and owner. The origin must have no uncontrolled access path bypassing the edge.

Proxy requirement:

> The backend only uses forwarded protocol/host from verified proxies; the edge overwrites incoming metadata per policy and the backend does not accept direct traffic outside defined paths.

### 10.2. Traceability requirement template

```text
ID: HTTP-TLS-01
Assets: credentials, sessions, and business data
Scope:
    website, APIs, callbacks, and inventoried hostnames
Rules:
    clients use HTTPS from the first request
    verify server identity
    no HTTP fallback
Enforcement points:
    client, edge, origin, and integration service configurations
Plain HTTP:
    does not execute sensitive business logic
Certificates:
    have owners, alerts, and a renewal process
Evidence:
    connection checks, certificate error checks, HTTP checks, and origin path checks
Owners:
    infrastructure team together with application team per hop
```

The template must be filled in according to the actual architecture. A requirement without a hostname list or management contacts will be difficult to verify completely.

### 10.3. Risk, requirement, and evidence matrix

| Risk | Requirement | Acceptance evidence |
|---|---|---|
| Credentials sent over initial HTTP | Client uses HTTPS before sending data | No credentials/sensitive bodies on plaintext hops |
| Fake or wrong-name certificate | Verify chain and endpoint | Connection rejected before application request |
| HTTP origin bypasses edge | Block bypass paths | Cannot access business logic via out-of-policy listeners |
| Unprotected internal hops | Inventory and protect each link | Actual connections match approved architecture |
| Spoofed X-Forwarded-Proto | Scoped proxy trust | Client-set headers do not alter security decisions |
| Redirect to HTTP | Check each target | Client does not continue sending data to disallowed targets |
| Expired certificate | Lifecycle management and alerts | Renewals deployed to all nodes on time |
| Mixed content | Appropriate asset URLs | UI does not generate out-of-policy HTTP requests |
| Downgrade fallback | Fail closed on TLS errors | TLS errors do not lead to HTTP attempts |
| Weak configuration still accepted | Version-managed TLS baseline | Prohibited connections fail to negotiate |

## 11. Acceptance criteria

The scenarios below form a basis for test design, not test results already run for a specific system.

### 11.1. Positive path checks

Must verify:

- All hostnames and routes in scope use HTTPS.
- The served certificate matches the endpoint and trust chain.
- Real clients can connect without disabling verification.
- Valid redirects preserve scheme and target per policy.
- Session cookies and asset URLs are generated appropriately.
- Callback, file transfer, and API flows do not revert to HTTP.
- Different nodes, regions, or CDN paths consistently meet policy.

One successful call to the homepage does not prove secondary endpoints are covered.

### 11.2. Negative rejection checks

In an appropriate controlled environment, must cover:

| Scenario | Expected result |
|---|---|
| Untrusted certificate | Client rejects per policy |
| Certificate mismatching endpoint name | Client rejects |
| Certificate outside validity period | Client rejects per verification policy |
| HTTP request to sensitive API | Business logic not executed |
| HTTPS redirect to HTTP | Client does not continue sending data outside policy |
| Invalid forwarded host | Arbitrary redirect or callback not generated |
| Client-spoofed protocol header | Does not make backend believe request was protected |
| Origin called via unauthorized path | Blocked or rejected |
| TLS failure | No HTTP fallback |
| Prohibited protocol configuration | Fails to negotiate |

Negative certificate checks should use controlled test endpoints or environments. Do not change production clients to trust-all to "confirm functionality still works".

### 11.3. Checking HTTP without real credentials

HTTP listener behavior can be checked with a public request containing no tokens, cookies, or sensitive body.

Illustrative command examples, not executed in this lesson:

```bash
curl --head --max-redirs 0 http://portal.example/
curl --head --max-redirs 0 https://portal.example/
```

The HTTPS command must retain certificate verification. Do not add a skip-verification flag and use the result as evidence the requirement passed.

HEAD only reflects the HEAD handling path at that endpoint. If policy differs by method, separate cases are needed for the relevant methods and routes using appropriate test data.

### 11.4. Observing the actual path

Evidence may include:

- Versioned listener and routing configurations.
- TLS handshake results from supported client types.
- Actual certificates on each termination point.
- Direct origin callability checks.
- Request observation between edge and backend in a test environment.
- Inspection of URLs, cookies, and headers generated behind proxies.
- Certificate renewal and reload lifecycle test results.

A browser padlock screenshot proves very little about the overall architecture. Configuration and behavioral evidence must be combined.

## 12. Operations, incidents, and exceptions

### 12.1. Observing meaningful errors

Useful metrics and alerts:

- Handshake errors by endpoint and failure reason.
- Remaining validity duration of currently served certificates.
- Hostname or chain errors in integration clients.
- HTTP requests to sensitive routes.
- Anomalous redirects or unexpected schemes.
- TLS configuration drift from baseline across nodes.
- Key/certificate renewal or reload failures.
- Origin access outside allowed paths.

Do not log access tokens, private keys, or full sensitive HTTP data for TLS diagnostics. Enough information to locate the error is needed without creating another data exposure point.

### 12.2. When HTTPS encounters an incident

If a certificate expires or is misconfigured, the response must not be reopening HTTP for all users.

The procedure should include:

1. Identify affected endpoints and scope.
2. Check certificates, chains, hostnames, and system time.
3. Restore policy-compliant configuration or deploy a valid certificate.
4. Verify actual nodes and clients.
5. Monitor remaining errors and update the root cause.

If an emergency exception is required, it must be processed through the system's risk governance mechanism with defined scope and expiration. Do not allow a skip-verification option to persist silently after an incident.

### 12.3. Development and testing environments

A local application not using real data may run differently from production. However, that exception must have boundaries:

- Must not automatically apply to staging or production.
- Must not send real credentials or sensitive data over HTTP.
- Must not commit trust-all configurations as a shared default.
- Have checks to prevent insecure endpoints from leaking into live environments.
- Security tests need to represent production TLS configurations.

If testing only over local HTTP, issues with Secure cookies, redirects behind proxies, certificates, and callbacks may go undetected.

## 13. Mistakes to avoid

### 13.1. Protecting only the login page

After login, cookies, tokens, and data still require protection. The entire session and related assets must follow HTTPS policy.

### 13.2. Treating a redirect as making the initial request safe

Data already sent over HTTP is not retroactively protected. Clients must use HTTPS before sending data.

### 13.3. Encrypting while skipping server verification

An encrypted connection to an unauthenticated endpoint does not achieve the identity objective. Do not disable hostname or chain validation to bypass errors.

### 13.4. Trusting everything in the internal network

An internal network boundary may contain multiple systems, administrative domains, and compromised points. Each hop and peer identity must be evaluated instead of relying solely on the private network label.

### 13.5. Assuming HSTS applies to every client

HSTS depends on supporting clients and policy state. SDKs and backend applications must still use HTTPS directly.

### 13.6. Trusting forwarding headers from any source

Scheme metadata is only trustworthy when supplied through a verified proxy chain. Values self-declared by external requests do not prove transport protection.

### 13.7. Using HTTPS as proof of comprehensive API security

HTTPS protects transport; it does not prove proper authentication, authorization, validation, or secret management. Each requirement needs its own evidence.

## 14. Key takeaways

"Mandatory HTTPS" is a requirement across the entire data flow: clients use a protected connection from the start, verify endpoints properly, do not fall back, and have no HTTP paths bypassing controls.

Design must define TLS termination points, every downstream hop, proxy trust, certificate policies, and operational responsibilities. Redirects, HSTS, and Secure cookies support specific objectives but do not replace the full contract.

Acceptance evidence must show both that valid connections work and that non-compliant connections are rejected before sensitive data or business logic is transmitted. A requirement with clear scope and owners ensures configuration, renewal, and incident response maintain the designed level of protection.
