# HTTPS in the Browser

> **Chapter:** HSTS and TLS  
> **Lesson:** HTTPS in the browser — how the browser establishes and verifies a secure connection  
> **Module scope:** **SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY** — analyzing the security boundaries between the browser, origins, cookies, and web applications to understand the Same-Origin Policy (SOP), CORS, and isolation mechanisms; practicing defense against XSS, CSRF, and clickjacking with CSP, Trusted Types, security headers, and real-world verification.

## Learning Objectives

After this lesson, you will be able to:

1. Explain that HTTPS is HTTP running over TLS and state the primary guarantees of the connection.
2. Describe at a high level the TLS handshake process between the browser and the server.
3. Explain how the browser verifies digital certificates, domain names, the CA chain, and validity periods.
4. Distinguish between TLS encryption, server authentication, and the security of the web application itself.
5. Understand why HTTP and HTTPS are two different origins, and how this affects cookies, storage, SOP, and browser APIs.
6. Identify mixed content and how the browser handles HTTP resources on an HTTPS page.
7. Distinguish between HTTPS, secure context, Secure cookies, HSTS, and CSP.
8. Use DevTools to inspect certificates, protocols, mixed content, and cookies.
9. Handle common certificate errors in production and local development environments.

## 1. What Is HTTPS?

**HTTPS** is HTTP transmitted over a connection protected by **Transport Layer Security (TLS)**. The browser uses TLS to establish an encrypted and integrity-checked channel between the client and the service's TLS endpoint.

When accessing:

```text
https://shop.example/
```

the browser typically performs these high-level steps:

1. Resolves the domain name and establishes a network connection to the server or TLS termination point.
2. Negotiates the TLS session and verifies the server's digital certificate.
3. Establishes session keys to encrypt transmitted data.
4. Sends the HTTP request inside the TLS channel.
5. Receives the HTTP response and subsequent resources over the protected channel.

With HTTP/1.1 and HTTP/2, TLS typically runs over a TCP connection. HTTP/3 runs over QUIC, in which TLS 1.3 is integrated into the connection setup process. Transport details differ, but the browser still needs to authenticate the endpoint and protect application data.

### 1.1. What Guarantees Does HTTPS Provide?

| Guarantee | Meaning |
|---|---|
| Confidentiality | An observer on the network path cannot easily read the encrypted request/response content |
| Integrity | Modifications to data in transit will be detected |
| Server authentication | The browser verifies that the server has a valid certificate for the hostname being accessed and a trusted certificate chain |
| Session key protection | Session keys are established via the handshake and used for data encryption |

These guarantees help protect against eavesdropping and data tampering in transit, for example when users connect over public Wi-Fi.

### 1.2. What Does HTTPS Not Guarantee?

HTTPS alone does not prove that:

- The website is a legitimate business or that the content on the page is accurate.
- The server has not been compromised or does not contain malware.
- The application's JavaScript is free of XSS.
- The API properly enforces user authorization checks.
- The application is free of CSRF, IDOR, or business logic flaws.
- The user is visiting the authentic brand rather than a lookalike domain with a valid certificate.
- All connection metadata is kept secret.

TLS protects the transport path to the authenticated endpoint. If the endpoint is a CDN or reverse proxy, TLS typically terminates there; the path from the proxy to the backend must be protected separately according to the architecture.

## 2. How Does the Browser Establish a TLS Connection?

The TLS handshake is the process by which the browser and server agree on the TLS version and cryptographic algorithms, exchange keys, and authenticate the server's identity before exchanging HTTP data.

### 2.1. TLS 1.3 Handshake at a High Level

```mermaid
sequenceDiagram
    participant B as Browser
    participant S as Server
    B->>S: ClientHello: version, cipher suites, key share, SNI, ALPN
    S->>B: ServerHello: selected parameters and key share
    S->>B: EncryptedExtensions + Certificate
    S->>B: CertificateVerify + Finished
    B->>S: Finished
    Note over B,S: Both sides have session keys and begin transmitting HTTP over TLS
    B->>S: Encrypted HTTP request
    S->>B: Encrypted HTTP response
```

Key components:

- **ClientHello:** the browser sends the TLS versions, cipher suites, key share, and extensions it supports.
- **SNI (Server Name Indication):** the browser typically informs the server of the hostname being accessed so the server can select the appropriate certificate. ECH can further protect part of the ClientHello information in supported environments.
- **ALPN (Application-Layer Protocol Negotiation):** the browser and server agree on the application protocol such as HTTP/2 or HTTP/1.1; HTTP/3 uses QUIC and the corresponding ALPN.
- **ServerHello:** the server selects TLS parameters and provides its key share.
- **Certificate:** the server sends its certificate and usually the required intermediate certificates.
- **CertificateVerify:** the server proves it possesses the private key corresponding to the certificate.
- **Finished:** both parties verify the handshake and the agreed parameters.

After the handshake, HTTP data is protected using symmetric session keys. TLS 1.3 encrypts most handshake messages after ServerHello; some initial metadata may still be observable depending on configuration and ECH support.

### 2.2. TLS 1.2 and TLS 1.3

TLS 1.3 simplifies the handshake, removes many legacy algorithms, and reduces the number of round trips for new connections. TLS 1.2 remains widely supported in many environments and can be secure when configured properly.

Applications should:

- Prefer TLS 1.3 and maintain TLS 1.2 if compatibility is required.
- Disable SSL and outdated legacy TLS versions.
- Use modern cipher suite configurations supported by the TLS platform/browser.
- Keep TLS libraries, operating systems, reverse proxies, and load balancers updated.
- Never implement custom cryptographic algorithms or protocols.

There is no need to configure individual cipher suites in the frontend. TLS is typically configured at the web server, CDN, ingress, or load balancer.

### 2.3. Session Resumption and 0-RTT

The browser and server can use session tickets or pre-shared keys to resume a TLS session faster, reducing handshake overhead.

TLS 1.3 can support **0-RTT early data** in certain resumptions. Early data can be replayed under certain conditions, so servers should not allow non-idempotent or sensitive operations to execute based on 0-RTT without appropriate anti-replay mechanisms.

This is an infrastructure-layer decision. Application users do not need to change how forms are submitted simply because the server enables session resumption.

## 3. How Does the Browser Verify a Certificate?

A TLS certificate is a digital certificate binding a public key to one or more identities, typically a hostname. The browser does not merely check whether the server sent a certificate file; it evaluates the certificate and trust chain according to the browser/platform PKI policy.

### 3.1. Certificate Chain

A common structure:

```text
Website certificate
        |
        v
Intermediate CA certificate
        |
        v
Trusted Root CA certificate
        |
        v
Browser / operating system trust store
```

- **Leaf certificate:** the certificate for the hostname the browser is accessing.
- **Intermediate CA:** an intermediate CA that signs the website certificate or subordinate CA certificates.
- **Root CA:** a trust anchor trusted by the browser or operating system.
- **Trust store:** the list of root CAs and trust policies used by the browser.

The server typically sends the leaf certificate and intermediate certificates. The Root CA is usually already present in the trust store, so the server does not need to send it for the browser to trust it.

### 3.2. Key Checks

The browser may check:

| Check | Question |
|---|---|
| Hostname | Does the SAN in the certificate match the hostname in the URL? |
| Chain | Can a signature chain be built to an accepted trust anchor? |
| Validity | Is the certificate currently valid and not yet expired? |
| Signature | Are the signature and algorithm valid and strong enough according to policy? |
| Key usage | Does the certificate have the appropriate intended usage for server authentication? |
| Revocation/status | Is there revocation information or untrusted status enforced by the browser? |

Modern hostname verification is checked primarily via the **Subject Alternative Name (SAN)**. Do not rely on the legacy Common Name when configuring new certificates.

A certificate for `www.example.com` is not automatically valid for `api.example.com`, unless an explicit SAN or valid wildcard covers that hostname.

### 3.3. CAs and Level of Trust

A CA signs a certificate after verifying identity according to the certificate type and its procedures. For common DV certificates, verification primarily proves control over the domain according to the CA's process; it does not prove that the business is reputable or that the website content is trustworthy.

Browsers and operating systems manage trust stores, algorithm policies, certificate constraints, and revocation lists via their own mechanisms. Applications should not blindly accept every certificate just because it was signed by some CA.

### 3.4. Certificate Revocation Is Not Always a Live Query

PKI includes mechanisms such as CRL, OCSP, and OCSP stapling to distribute revocation status. Browsers may also use vendor-specific lists or update mechanisms.

Not every browser performs a live OCSP query for every connection; behavior can vary by browser, platform, privacy policy, and network conditions. Therefore, do not treat an unexpired certificate as the sole proof that it is still trusted.

## 4. When a Certificate Is Invalid

If the browser cannot verify a certificate, it may display a warning page such as “Your connection is not private” or a similar message. This is a critical signal: the browser cannot confirm the endpoint's identity under the current trust model.

### 4.1. Common Certificate Errors

| Error | Common Cause | Proper Remediation |
|---|---|---|
| Hostname mismatch | SAN does not cover the hostname in the URL | Issue a certificate for the right hostname or fix DNS/URL |
| Certificate expired | Certificate has expired or client/server clock is wrong | Check system time, renew, and deploy the new certificate |
| Not yet valid | System clock is wrong or certificate was issued with a future start date | Synchronize clock and inspect the certificate |
| Unknown issuer / authority invalid | Missing intermediate, untrusted CA, or self-signed certificate | Install the full chain and use a trusted CA |
| Weak signature / key | Algorithm or key does not meet browser policy | Reissue the certificate and key using modern configuration |
| Revoked | Certificate has been marked revoked by the CA or browser | Stop using the certificate and reissue after addressing the root cause |

### 4.2. Do Not Bypass Certificate Warnings on Real Websites

Do not instruct users to click “Proceed”, add an exception, or disable certificate checks to continue accessing a real website. A warning may be caused by misconfiguration, a captive portal, a TLS inspection proxy, or a man-in-the-middle attack.

How to handle it:

1. Verify that the entered URL and hostname are accurate.
2. Check the device's date, time, and time zone.
3. Try another trusted network if a captive portal is suspected.
4. Inspect the certificate chain and SAN using DevTools or administrative tools.
5. Contact your system administrator if the device belongs to an organization with TLS inspection.
6. Wait for the website owner to fix the certificate if the issue is on the server side.

In enterprise environments, a TLS inspection proxy may re-sign certificates using an internal CA. Devices should trust that CA only when the organization deploys and manages it through a trusted administrative process.

### 4.3. Self-Signed Certificates in Development

Self-signed certificates are not trusted by browsers by default. In development environments, you can create a local CA and install that CA into the development machine's trust store using an appropriate tool, such as `mkcert`.

High-level example workflow:

1. Install the local certificate tool following its official instructions.
2. Create and install a local development CA into the development machine's trust store.
3. Issue a certificate for a local hostname such as `localhost` or a chosen dev hostname.
4. Configure the local server to use that certificate and private key.
5. Open the HTTPS URL and verify that the browser no longer reports a certificate error.
6. Do not commit private keys or the local CA root to repositories or deploy them to production.

Using local HTTPS makes it possible to test secure contexts, Secure cookies, service workers, and browser APIs that require a secure context. Do not disable certificate verification in the browser as a long-term workaround.

## 5. How Does HTTPS Create an Origin?

Browsers normally determine an origin based on **scheme, host, and port**. Therefore, HTTP and HTTPS are two distinct origins even when they share the same hostname.

Examples:

| URL | Origin |
|---|---|
| `http://app.example` | `http://app.example:80` |
| `https://app.example` | `https://app.example:443` |
| `https://app.example:8443` | `https://app.example:8443` |
| `https://api.example` | `https://api.example:443` |

Origins are normalized with their respective default ports. Changing the scheme, host, or port can produce a different origin.

### 5.1. HTTP and HTTPS Do Not Share Same-Origin Privileges

Suppose a user opens:

```text
http://app.example
https://app.example
```

These two pages are cross-origin. SOP does not allow an HTTP page to read the DOM or same-origin data of an HTTPS page merely because the hostname is identical.

Browser-side storage areas are also bound to origins or sites according to their own rules:

- `localStorage` and IndexedDB are partitioned by origin.
- Service workers require a secure context in modern browsers and are scoped by origin/path.
- Cache Storage and other web APIs follow their respective rules.
- Cookies do not use the same origin rules as `localStorage`: cookies are scoped by domain/path/flags, so they must be evaluated separately.

Do not assume that migrating from HTTP to HTTPS will automatically carry over all client-side state. Applications must design appropriate migration, redirect, and session handling.

### 5.2. CORS Still Applies Over HTTPS

HTTPS does not automatically allow one origin to read responses from another origin. If JavaScript from `https://app.example` calls an API at `https://api.example`, the browser still enforces CORS.

The API server must return appropriate CORS headers if it intends to allow the calling origin to read the response. TLS protects the connection; CORS determines cross-origin response read permissions in the browser.

### 5.3. Secure Context

A **secure context** is an environment that the browser considers trustworthy enough to expose certain sensitive APIs. HTTPS is the standard way to establish a secure context on production websites.

Certain loopback/local origins such as `http://localhost` are treated by browsers as potentially trustworthy to support development, even without a public certificate. Exact rules may vary by API and browser.

Some APIs that commonly require a secure context:

- Service Worker.
- Geolocation.
- `getUserMedia` for camera/microphone.
- Web Crypto API for sensitive operations.
- Certain Clipboard APIs and hardware APIs.
- Certain features requiring cross-origin isolation.

Having a secure context does not mean the user has granted camera/location permission; the browser still enforces permission prompts and corresponding policies.

### 5.4. Checking Secure Context in JavaScript

```js
if (window.isSecureContext) {
  console.log('The page is running in a secure context');
} else {
  console.log('The page is not considered a secure context');
}
```

Use this value to check the runtime environment. Do not infer it solely from a lock icon or from a URL string in a log; inspect it directly in the target browser.

## 6. Mixed Content: HTTPS Pages Loading HTTP Resources

**Mixed content** occurs when a document loaded over HTTPS attempts to load a resource over unprotected HTTP. In that case, the page's content is mixed between a secure channel and an insecure one.

Example:

```html
<!-- Main page is https://app.example -->
<script src="http://cdn.example/library.js"></script>
<img src="http://images.example/banner.jpg" alt="Banner">
<iframe src="http://legacy.example/"></iframe>
```

An attacker can modify HTTP resources in transit. If that resource is a script, stylesheet, or embedded document, the impact can extend to the HTTPS page.

### 6.1. Blockable Mixed Content

Modern browsers block many types of mixed content that can alter page behavior or structure, for example:

- Scripts loaded over HTTP.
- Stylesheets loaded over HTTP.
- iframes/documents loaded over HTTP.
- Fetch/XHR and similar connections over HTTP.
- Unencrypted WebSockets over `ws://`.
- Certain workers or other active resources.

Category names and exact behavior have evolved across specification/browser versions, but the implementation rule should be: **every resource on an HTTPS page must be loaded over HTTPS or a secure mechanism supported by the browser**.

### 6.2. Upgradable Mixed Content

Some passive resources such as images, audio, or video can be automatically upgraded by the browser from HTTP to HTTPS in supported cases.

For example, a page contains:

```html
<img src="http://images.example/banner.jpg" alt="Banner">
```

The browser may attempt to load:

```text
https://images.example/banner.jpg
```

If the host does not serve HTTPS or the resource does not exist at the HTTPS URL, the resource will fail to load. Do not rely on browser auto-upgrading to leave HTTP URLs in source code.

### 6.3. Why Is Mixed Content Dangerous?

When the main page uses HTTPS while a script or iframe uses HTTP:

- An attacker on the network path can modify the downloaded code or content.
- A modified script can execute in the context of the HTTPS page.
- Framed content can spoof the UI or redirect users.
- The browser may block the resource, breaking the application.
- A `Secure` cookie does not make an HTTP script request secure.

A page showing an HTTPS indicator that still depends on insecure resources needs to be fixed.

### 6.4. Fixing Mixed Content

Prioritize:

1. Changing resource URLs to actual HTTPS URLs.
2. Verifying the certificate and HTTPS configuration of the resource host.
3. If the host does not support HTTPS, moving the resource to a CDN/origin controlled by your organization.
4. Never arbitrarily proxying user-supplied URLs; any proxy requires allowlisting and SSRF protection.
5. Checking CSS because stylesheets can indirectly reference HTTP images/fonts.
6. Checking iframes, workers, media, and dynamically generated requests.
7. Using DevTools Console/Network to confirm no mixed content remains.

## 7. HSTS: Instructing the Browser to Always Use HTTPS

**HTTP Strict Transport Security (HSTS)** is a response header instructing the browser to access a hostname only over HTTPS for a specified duration. HSTS complements HTTPS by enabling the browser to upgrade known HTTP navigations to HTTPS before sending an HTTP request.

Example:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

The browser only accepts HSTS from a valid HTTPS response. Headers sent over HTTP are ignored to prevent an intermediary from arbitrarily setting or clearing the policy.

### 7.1. How Does HSTS Work?

When the browser receives HSTS from a hostname:

1. The browser stores the policy along with its `max-age` duration.
2. Subsequent visits to that hostname over HTTP are upgraded to HTTPS before the HTTP request is sent.
3. If the HTTPS certificate is invalid, the browser displays a hard error rather than letting the user easily bypass it like an ordinary HTTP page.
4. When `max-age` expires, the browser stops enforcing the stored policy unless it receives a fresh header.

HSTS helps reduce the risk of SSL stripping/downgrade attacks on subsequent visits once the browser knows the policy.

### 7.2. HSTS Directives

| Directive | Meaning |
|---|---|
| `max-age` | Duration in seconds for which the browser caches the policy |
| `includeSubDomains` | Applies the policy to subdomains of the hostname |
| `preload` | Signal indicating the site owner wishes to submit the domain to the preload list; does not automatically add the domain to browsers |

Example:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains; preload
```

Only use `includeSubDomains` when every subdomain within scope reliably serves HTTPS. A legacy HTTP-only subdomain can become inaccessible to users after the policy takes effect.

`preload` is not a mechanism where browsers automatically add a domain simply from seeing the header. The site owner must meet the preload program's requirements and submit a request through its process. Removing a domain from the preload list also takes time to propagate to browser releases.

### 7.3. First Visit and HSTS Preload

Dynamic HSTS is only learned by the browser after receiving an HTTPS response with a valid header. Prior to that, a new user can still start on HTTP if no other upgrade mechanism is present.

The **HSTS preload** list built into browsers enables HTTPS enforcement starting from the very first visit for included domains. Preloading is a long-term operational decision; all hostnames/subdomains and certificates must be prepared before submission.

### 7.4. How HSTS Differs from HTTP-to-HTTPS Redirects

Servers commonly transition HTTP to HTTPS using a 301 or 308 redirect:

```text
HTTP request
    |
    v
301/308 redirect
    |
    v
HTTPS request
```

A redirect occurs only after the browser has already sent the initial HTTP request. If that first request contains sensitive data, that data has already traveled over HTTP.

HSTS on a browser that already knows the policy upgrades the URL before any HTTP request is sent. Preload helps protect the first visit for domains already on the list. Therefore, redirects are still necessary for compatibility, but they do not replace HSTS.

### 7.5. Phased HSTS Rollout

1. Verify that all required hostnames serve HTTPS with valid certificates.
2. Redirect HTTP to HTTPS on the server.
3. Start with a short `max-age` on an appropriate scope for testing.
4. Only increase the duration after verifying subdomains and operational flows.
5. Add `includeSubDomains` after confirming all subdomains are compatible.
6. Only consider preloading once requirements are met and the removal process is understood.
7. Monitor certificate errors and reachability after deployment.

Do not enable a long duration and `includeSubDomains` across an entire domain without first inventorying subdomains, legacy environments, and third-party systems.

## 8. Cookies and HTTPS

Cookies have attributes controlling how browsers store and send them. HTTPS is an essential prerequisite for session cookies, though each flag addresses a distinct goal.

Example session cookie:

```http
Set-Cookie: __Host-session=opaque-value; Path=/; Secure; HttpOnly; SameSite=Lax
```

### 8.1. Secure

`Secure` instructs the browser to send the cookie only over channels considered secure, typically HTTPS. It reduces the risk of cookies being transmitted over unencrypted HTTP.

However, `Secure` does not automatically convert all HTTP URLs to HTTPS. If a user accesses a hostname without HSTS over HTTP, the `Secure` cookie will not be sent on that HTTP request, yet other content can still be downgraded or tampered with.

### 8.2. HttpOnly

`HttpOnly` prevents JavaScript from reading the cookie via `document.cookie`. It helps reduce the risk of an XSS script directly extracting the session cookie value.

`HttpOnly` does not prevent an XSS script from issuing same-origin requests; the browser can still automatically attach the matching cookie. Therefore, XSS prevention and server-side action controls remain mandatory.

### 8.3. SameSite

`SameSite` controls whether cookies are sent in cross-site contexts:

- `Strict` restricts cookies across many cross-site navigation flows.
- `Lax` allows certain safe top-level navigations while restricting many other cross-site requests.
- `None` allows cookies in cross-site contexts, but the cookie must include `Secure` under modern rules.

`SameSite` assists with CSRF defense but does not replace CSRF tokens, Origin checks, or authorization for sensitive actions.

### 8.4. The `__Host-` Cookie Prefix

The `__Host-` prefix enforces stricter conditions in supporting browsers:

- The cookie must have `Secure`.
- The cookie must have `Path=/`.
- The cookie must not have a `Domain` attribute.

This binds the cookie to the specific host and reduces the risk of another subdomain overwriting a cookie of the same name at a broader domain scope.

### 8.5. Flags Do Not Replace One Another

| Attribute | Primary Goal |
|---|---|
| `Secure` | Send the cookie only over a secure channel |
| `HttpOnly` | Prevent JavaScript from directly reading the cookie |
| `SameSite` | Control cookie transmission in same-site/cross-site contexts |
| `Path` / `Domain` | Restrict cookie scope by URL/host |
| HSTS | Instruct the browser to use HTTPS for a hostname with a recorded policy |

Use the appropriate flags alongside HTTPS/HSTS. Never rely on a single flag to protect login sessions.

## 9. CSP and Upgrading HTTP Resources

CSP provides the `upgrade-insecure-requests` directive to instruct the browser to upgrade insecure resource URLs to HTTPS before loading them.

Example:

```http
Content-Security-Policy: upgrade-insecure-requests
```

This directive is useful when an application still contains legacy HTTP resource URLs and the destination hosts already support HTTPS. However:

- It does not replace fixing URLs in source code and stored data.
- It does not guarantee that the resource exists or has a valid certificate over HTTPS.
- It is not a mechanism to redirect all user top-level HTTP navigations.
- It does not replace HSTS.

Do not rely on `block-all-mixed-content` as a new deployment solution; its behavior is obsolete in modern browsers. Fix resource URLs and use current browser policies.

## 10. Observing HTTPS in DevTools

DevTools helps verify that the browser actually used HTTPS, which certificate was received, and which resources were blocked.

### 10.1. Network Panel

Open DevTools → Network, reload the page, and check:

- Request URLs start with HTTPS.
- The Protocol column indicates `HTTP/1.1`, `h2`, or `h3` where displayed by DevTools.
- Status codes and redirect chains.
- Request/response headers such as HSTS, CSP, and `Set-Cookie`.
- Which resources are still being requested over HTTP.
- Which cookies were blocked or rejected by the browser, along with the reason shown in DevTools.

### 10.2. Security Panel and Certificate Viewer

In browsers with a Security panel or certificate viewer, inspect:

- Whether the connection is secure or has certificate errors.
- Hostnames in the certificate.
- Issuer and certificate chain.
- Validity period.
- TLS version and connection details if displayed by the browser.
- Mixed content or insecure resources.

Menu names may vary by browser/version. If there is no Security panel, open site information from the address bar or inspect the certificate using appropriate administrative tools.

### 10.3. Console

Look for messages such as:

- Mixed content blocked or upgraded.
- Certificate/network errors.
- Resources blocked by CSP.
- APIs requiring a secure context.
- Cookies rejected due to missing `Secure`/`SameSite` or third-party cookie policies.

The Console serves as a diagnostic signal. Open the corresponding request in the Network panel to determine the actual URL and response.

## 11. Common HTTPS Deployment Mistakes

### 11.1. Redirecting HTTP to HTTPS While Still Accepting Sensitive Data Over HTTP

If a login page accepts a POST request over HTTP before redirecting, credentials may have already traveled over an unencrypted network. Redirect users to HTTPS before displaying forms and never process credentials/sessions over HTTP.

HSTS enables browsers that have recorded the policy to upgrade before sending the request; preloading can protect the first visit for registered domains. Servers still need HTTP redirects for compatibility, but redirects cannot protect data sent in the initial HTTP request.

### 11.2. Certificate Valid for Root Domain Only, Not Subdomains

A certificate for `example.com` does not implicitly cover `www.example.com` or `api.example.com`. Check SANs, wildcards, and the actual hostnames in URLs. A wildcard certificate covers only a single subdomain level according to wildcard matching rules; do not assume it covers every hostname level.

### 11.3. Missing Intermediate Certificate

A server may send its leaf certificate while omitting the intermediate CA. Some browsers may find the intermediate via cache or other mechanisms, whereas others report a chain error.

Configure the server to send the complete chain following the CA's instructions. Never instruct users to manually install intermediate/root certificates to fix a production website.

### 11.4. HTTPS Enabled, Yet Mixed Content Remains

A main page loaded over HTTPS can still request images, scripts, CSS, iframes, or APIs over HTTP. Check dynamically constructed URLs, CSS imports, fonts, workers, and third-party resources.

Fix the underlying URLs and configure resource hosts. CSP `upgrade-insecure-requests` can assist during migration, but does not replace resolving dependencies.

### 11.5. Confusing HTTPS with CORS or CSRF Protection

HTTPS encrypts the transport path; it does not allow other origins to read responses, nor does it stop another site from triggering credentialed requests.

- CORS controls whether cross-origin JavaScript can read a response.
- CSRF protection controls requests sent on behalf of an authenticated user.
- `SameSite` cookies help mitigate CSRF.
- XSS protection controls untrusted data entering execution sinks.
- TLS protects data in transit.

These mechanisms complement one another.

### 11.6. Enabling Overly Broad HSTS Too Early

`includeSubDomains` can make subdomains that are not yet HTTPS-ready inaccessible. Long durations make recovering from misconfigurations harder because browsers cache the policy.

Start with a controllable scope and duration, inventory all subdomains, and only then increase the duration or submit for preloading.

## 12. Lab A — Inspecting Certificates and TLS in the Browser

Use an HTTPS website you are authorized to test or your own staging environment.

1. Open DevTools → Network and reload the page.
2. Select the main document request.
3. Verify the URL uses HTTPS and check the protocol if displayed by the browser.
4. Open certificate information from the Security panel or site information.
5. Check the hostname/SAN, issuer, validity period, and certificate chain.
6. Check the Console for certificate errors, mixed content, or blocked resources.
7. Record relevant response headers such as HSTS and CSP.

Expected result: the browser verifies the certificate for the hostname, the main request uses HTTPS, and there is no unexpected mixed content.

## 13. Lab B — Observing Mixed Content

Perform this on staging or two test hosts you control. Do not introduce malicious HTTP resources onto a production website.

1. Serve the main page over HTTPS.
2. Add a test reference to an HTTP image and a reference to an HTTP script.
3. Open the page and observe the Console.
4. Inspect the Network panel to see whether the browser blocked or upgraded each resource.
5. Change the resource URLs to HTTPS with valid certificates.
6. Reload and confirm that the warnings disappear.

Expected result: the browser blocks or upgrades resources depending on the mixed content type and current policy. After fixing, all dependencies load over HTTPS.

## 14. Lab C — Inspecting Secure, HttpOnly, and SameSite Cookies

On a staging application with a test account, configure a session cookie:

```http
Set-Cookie: __Host-session=test-value; Path=/; Secure; HttpOnly; SameSite=Lax
```

Then:

1. Open DevTools → Application/Storage → Cookies.
2. Verify the cookie shows the expected `Secure`, `HttpOnly`, and `SameSite` flags.
3. In the Console, try reading `document.cookie` and confirm the `HttpOnly` cookie does not appear.
4. Verify in Network that HTTPS requests send the cookie when within scope.
5. Verify that HTTP requests do not send the `Secure` cookie.
6. Test cross-site navigation flows in the test environment to observe the effect of `SameSite`.

Do not use real cookie values or share screenshots containing session identifiers. Clean up test data upon completion.

## 15. Lab D — Testing Secure Context Locally

You can use a tool like `mkcert` to generate local certificates trusted by the development machine:

```bash
mkcert -install
mkcert localhost 127.0.0.1 ::1
```

Configure the local development server to use the generated certificate and private key. Then:

1. Open the page over HTTPS on `localhost`.
2. Check `window.isSecureContext`.
3. Test APIs that require a secure context in the target browser.
4. Compare with a local HTTP host that is not covered by the potentially trustworthy exception.
5. Verify that the browser shows no certificate warning.
6. Do not commit private keys or the local CA root into the repository.

`localhost` is treated as potentially trustworthy by browsers in many cases; this lab helps distinguish a secure context from a production website having a public CA certificate.

## 16. Lab E — Observing HSTS on a Test Hostname

Perform this only on an isolated staging hostname you control. Do not test long-duration HSTS or preloading on uninventoried production domains.

On the test hostname's HTTPS response, configure:

```http
Strict-Transport-Security: max-age=300
```

1. Open the hostname over HTTPS so the browser receives the header.
2. Reopen the hostname using HTTP.
3. Observe the browser automatically upgrading to HTTPS once the policy is cached.
4. Verify that the HTTPS response still has a valid certificate.
5. Wait for the policy to expire or clear HSTS state via browser tools intended for test environments.
6. Retry and note the difference.

HSTS cannot be learned from an HTTP response. The test must begin with a valid HTTPS response.

## 17. Browser HTTPS Review Checklist

| Item | Question to Answer |
|---|---|
| URL | Do login forms and sensitive pages always start on HTTPS? |
| TLS | Does the server support TLS 1.2/1.3 with modern configuration? |
| Certificate | Does the SAN match the hostname, is the chain complete, and is the certificate valid? |
| Trust | Is the certificate accepted by the appropriate CA/trust store? |
| Redirect | Is HTTP redirected to HTTPS before users enter sensitive data? |
| HSTS | Is `max-age` appropriate? Has `includeSubDomains` been fully evaluated? |
| Preload | Is preloading truly needed, and are the submission/removal processes understood? |
| Mixed content | Do scripts, CSS, iframes, fetch, workers, and media use HTTPS? |
| CSP | Is `upgrade-insecure-requests` needed during a migration phase? |
| Cookie | Do session cookies have appropriate `Secure`, `HttpOnly`, and `SameSite` flags? |
| Origin | Is it understood that HTTP and HTTPS are two distinct origins? |
| CORS | Do cross-origin APIs have clear policies, without confusing them with TLS? |
| Secure context | Are sensitive APIs tested over HTTPS/localhost? |
| DevTools | Are Network, Security, and Console free of unexpected errors? |
| Infrastructure | Does TLS terminate at a CDN/proxy? Is the proxy-to-backend path protected? |
| Operations | Are certificate auto-renewal and pre-expiration alerts in place? |

## 18. Self-Check Questions

**1.** What is HTTPS?  
**Answer:** HTTP transmitted over TLS to protect the confidentiality, integrity, and server authentication of the connection.

**2.** Does a TLS certificate prove that a website is a legitimate business?  
**Answer:** No. A certificate authenticates a hostname under PKI; it does not prove that the content or website owner is trustworthy.

**3.** Which field in a certificate does the browser primarily check for the hostname?  
**Answer:** Primarily the Subject Alternative Name (SAN).

**4.** Why does a server need to send intermediate certificates?  
**Answer:** So the browser can construct a trust chain from the leaf certificate to an accepted root CA.

**5.** Are HTTP and HTTPS on the same hostname same-origin?  
**Answer:** No. Different schemes mean different origins.

**6.** Does HTTPS replace CORS?  
**Answer:** No. TLS protects the connection; CORS determines whether cross-origin JavaScript can read the response.

**7.** What is mixed content?  
**Answer:** An HTTPS page loading one or more resources over HTTP, making page content depend on an insecure channel.

**8.** Why do browsers block HTTP scripts on HTTPS pages?  
**Answer:** Scripts can be modified in transit and execute within the HTTPS page's context, compromising the integrity of the application.

**9.** How does HSTS differ from an HTTP-to-HTTPS redirect?  
**Answer:** A redirect happens after the initial HTTP request; HSTS on a browser that knows the policy upgrades the URL before sending an HTTP request.

**10.** Does a `Secure` cookie replace `HttpOnly` and `SameSite`?  
**Answer:** No. `Secure` restricts the transmission channel; `HttpOnly` prevents direct JavaScript reads; `SameSite` controls cross-site sending contexts.

**11.** Why should certificate warnings not be bypassed?  
**Answer:** The browser cannot verify the endpoint's identity; proceeding could cause the user to send data to a spoofed or intercepted server.

**12.** Does HTTPS prevent XSS and CSRF?  
**Answer:** No. HTTPS protects the transport path; XSS and CSRF require defenses at the application, browser policy, and server layers.

## Key Takeaways

**HTTPS is HTTP over TLS; browsers should send sensitive data only after verifying the connection and the hostname's certificate.** TLS provides encryption, integrity, and endpoint authentication, but does not prove that an application is secure or that a website owner is trustworthy.

HTTP and HTTPS are two distinct origins. Browsers block many types of mixed content, require a secure context for certain APIs, and enforce cookie flags for their respective goals. HSTS allows browsers that have recorded the policy to automatically upgrade HTTP navigations; redirects remain necessary for compatibility but cannot protect the initial HTTP request. Inspect certificates, response headers, cookies, and resources in DevTools, while maintaining CORS, CSRF protection, XSS prevention, and authorization as independent layers of defense.
