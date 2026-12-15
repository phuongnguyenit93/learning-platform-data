# Preparing Test Domains, Browsers, and HTTP Tools

A verifiable Keycloak lab environment requires stable addresses, a browser with controllable state, and an HTTP tool to observe responses outside the UI. If a different hostname is used on every test run, issuer, redirect URI, or cookie errors can be mistaken for authentication configuration errors.

This lesson prepares the foundational layer before running realm and client configuration lessons. The expected outcome is a set of test domains with clear conventions, an appropriate HTTPS plan, a dedicated browser profile, and the ability to verify name resolution, connectivity, TLS, and HTTP in order. These steps apply to Keycloak-integrated systems in general, regardless of programming language.

## 1. Finalize the addressing scheme before creating a client

Assume all lab components run on a personal machine. We choose three domains under `.test` and use high ports to easily separate services:

| Component | External URL used by the learner | Role |
| --- | --- | --- |
| Keycloak | `https://id.auth-lab.test:8443` | Sign-in, OIDC endpoints, and lab administration UI |
| Test application | `https://app.auth-lab.test:3443` | Initiate sign-in, receive callback |
| Test API | `https://api.auth-lab.test:9443` | Receive access tokens and return resources |

The `.test` suffix is reserved for testing, avoiding the use of another organization's domain. The names in the table do not automatically have services behind them; they need to be mapped and require a process listening on the exact address and port.

The realm in later examples is `lab`, so the expected issuer has the form:

```text
https://id.auth-lab.test:8443/realms/lab
```

A redirect URI of the application can be:

```text
https://app.auth-lab.test:3443/callback
```

These values form the lab's contract. When configuring Keycloak, the application, and the API, use the hostname, scheme, port, and actual path consistently.

### 1.1. How do URL, origin, and issuer differ?

- **URL** identifies a full address, which may include a path and query.
- **Origin** consists of scheme, hostname, and port; it does not contain a path.
- **Issuer** is the identifier of the token issuer; the API must match against the trusted value and actual metadata.

For example, the application's origin is `https://app.auth-lab.test:3443`, while the redirect URI also includes `/callback`. Declaring an origin does not replace registering a redirect URI, and allowing CORS does not make an arbitrary redirect URI valid.

The following addresses should not be used interchangeably at will within the same lab:

```text
http://localhost:8080
http://127.0.0.1:8080
https://id.auth-lab.test:8443
```

They differ in hostname, scheme, or port. Such differences can affect the issuer, origin, cookies, certificates, and redirect URIs.

## 2. Map the domains to the lab machine

For a personal machine, the following records can be added to the `hosts` file:

```text
127.0.0.1 id.auth-lab.test
127.0.0.1 app.auth-lab.test
127.0.0.1 api.auth-lab.test
```

Common locations:

| Operating system | File to edit |
| --- | --- |
| Windows | `C:\Windows\System32\drivers\etc\hosts` |
| Linux or macOS | `/etc/hosts` |

Writing to system files usually requires administrator privileges on the machine. Only add or adjust the lines belonging to the lab and keep all other content intact. Do not save the file as `hosts.txt`.

`127.0.0.1` always points to the machine initiating the connection. If the lab runs on another server, the lines must use a reachable IP of that server, and network policies must be adjusted for the learner's scope.

Only add the IPv6 mapping `::1` if the service actually listens on IPv6 loopback. Adding a name to both IPv4 and IPv6 while the process only supports one side can cause hard-to-read connection errors.

### 2.1. Verify using the operating system's resolver

On PowerShell, you can check with:

```powershell
[System.Net.Dns]::GetHostAddresses('id.auth-lab.test')
```

The output in a single-machine setup must include `127.0.0.1` according to the configured record. On Linux, a suitable tool is:

```bash
getent hosts id.auth-lab.test
```

Direct DNS query tools may not reflect the `hosts` file the way applications use the operating system resolver. Therefore, an empty result from a public DNS lookup command is not enough to conclude that the browser cannot resolve the lab name.

If you just edited `hosts` and the application still uses the old address, check the cache of the operating system, browser, and any active proxy. Closing old connections or restarting the browser profile may be necessary, depending on the environment.

### 2.2. Be careful with containers and virtual machines

The `hosts` file on a personal machine only affects environments that use that file. It does not automatically update containers, virtual machines, or another device.

```mermaid
flowchart LR
    B[Browser on personal machine]
    H[Name resolution on personal machine]
    P[Proxy / service published on loopback]
    K[Keycloak in container or process]
    A[Application in another container]
    B --> H
    H --> P
    P --> K
    A -->|Needs separate network path and name resolution| K
```

Inside a container, `localhost` is that container itself. A backend application running in one container cannot use `localhost` by default to reach Keycloak in another container.

At the same time, the public issuer must remain consistent. If the browser sees the issuer as `https://id.auth-lab.test:8443/realms/lab`, the backend should not replace it with an issuer carrying an internal service name just for connection convenience. Appropriate name resolution and access routing must be designed, or a supported backend access mechanism must be configured while keeping the issuer contract accurate.

## 3. Prepare HTTPS for the test domains

HTTPS enables practicing behaviors closer to a real environment: secure cookies, certificate verification, redirects, and browser features that require a secure context.

Pointing `.test` to loopback does not make HTTP on that name automatically treated as HTTPS by the browser. The secure context exception for certain addresses like `localhost` should not be arbitrarily extrapolated to every custom hostname.

A suitable option for a personal machine is generating a certificate signed by a trusted local CA. The certificate must have Subject Alternative Names containing the actual hostnames; the port is not part of the names in the certificate.

### 3.1. Example of creating a certificate with a local CA tool

If `mkcert` is available in the environment, an illustrative command sequence is:

```text
mkcert -install
mkcert -cert-file auth-lab.pem -key-file auth-lab-key.pem id.auth-lab.test app.auth-lab.test api.auth-lab.test
```

The first command registers the local CA in the trust stores supported by the tool and the operating system; this process may require administrator privileges. The next command creates a certificate valid for the listed names along with that certificate's private key.

Another tool or internal CA can be used if the environment already has an equivalent workflow. The conditions to verify remain matching hostnames, a valid trust chain, and the HTTPS process using the right certificate.

The files have different roles:

- `auth-lab.pem`: server certificate.
- `auth-lab-key.pem`: server private key, which must be protected and not placed into a public source repository.
- Root CA certificate: used to establish trust for clients.
- Root CA private key: capable of signing new certificates, requiring stricter protection and never distributed to clients.

A group of learners does not need to share the root CA private key to trust the same environment. Trusting a CA is a decision that impacts the device, so use a CA dedicated to the lab within a controlled scope.

### 3.2. Where to terminate TLS

There are two common approaches:

1. Each service serves HTTPS directly on its chosen port.
2. A reverse proxy serves HTTPS and forwards traffic to the lab service behind it.

Either approach must make the external URLs in the address table work properly. With a reverse proxy, Keycloak's hostname and forwarded header configuration must be appropriate so that generated URLs and the issuer do not point to internal addresses.

This lesson prepares names, certificates, and tools. When services are started in subsequent lessons, the learner attaches the certificate to the right listener or proxy and re-verifies the entire path.

### 3.3. Check each client's trust store

Browsers and HTTP tools do not necessarily use the same CA store. A browser may accept a certificate while a `curl` build reports an error, or vice versa.

After setting up the CA:

- Check that the names appearing in the certificate match the hostname being accessed.
- Check the system clock and certificate validity period.
- Confirm that the browser or HTTP library trusts the corresponding CA.
- Restart necessary applications if they only load the trust store at startup.

Do not use disabling certificate verification as the standard lab configuration. If you only turn off verification, learners will fail to catch hostname or trust-chain mismatches that can cause failures in real integrations.

## 4. Prepare dedicated browser profiles

Creating a browser profile dedicated to the lab helps separate user sessions from administrator sessions and avoids cookies from previous tests.

A simple way to organize:

| Profile or session | Purpose |
| --- | --- |
| `Keycloak Lab Admin` | Administering realms and clients |
| `Keycloak Lab User` | Testing application user sign-in |
| Private session or third profile | Testing another user, fresh sign-in, or sessionless behavior |

Profile names are only an organizational convention. Private profiles usually still apply browser TLS policies, proxy settings, and other preferences; they are not a mechanism to bypass security checks.

### 4.1. Tools to use in Developer Tools

Open Developer Tools and get familiar with:

- **Network:** observe requests, HTTP status codes, redirects, and called endpoints.
- **Application or Storage:** inspect cookies and data stored in the lab origin.
- **Console:** view JavaScript, CORS, or secure context errors.
- **Security or certificate info:** view HTTPS status and certificate names.

In the Network tab, enable preserving records across page navigations when you need to observe a redirect chain. The option name is usually similar to `Preserve log`, depending on the browser.

Distinguish between types of errors:

```text
Name resolution fails
    -> Has not reached the service connection step

Connection refused or timed out
    -> Check listener, port, firewall, and network path

Certificate error
    -> Connection reached TLS, but trust is not configured properly

HTTP 404, 401, or 403
    -> Received an HTTP response; inspect the endpoint and policy

CORS in the browser
    -> Inspect the origin and the preflight or related request's response
```

A CORS error does not prove the server is down. An HTTP command outside the browser can help separate browser-enforced errors from connection or endpoint errors.

### 4.2. Managing state between test runs

When you want to test a fresh sign-in, clearly identify where state needs to be cleared: the application, Keycloak cookies, or the server-side session as well. Clearing the application's local storage does not automatically terminate all SSO sessions at Keycloak.

When you want to observe SSO, preserve state intentionally. When you want to test another user, use a separate profile instead of modifying an already signed-in session back and forth without tracking.

HAR files, Network screenshots, and `Copy as cURL` commands may contain cookies, authorization codes, tokens, or sensitive headers. Before sharing, redact these values. Do not paste lab tokens onto an external website just to decode them.

## 5. Prepare HTTP tools

A command-line tool like `curl` is sufficient to test multiple communication layers. If you prefer a graphical interface, you can use an equivalent HTTP client, provided it lets you control method, URL, headers, body, TLS, and redirects.

On Windows PowerShell, invoke `curl.exe` to explicitly call the cURL executable and avoid confusion with the shell alias. Verify it runs:

```powershell
curl.exe --version
```

On other operating systems:

```bash
curl --version
```

Version output helps identify the tool build and TLS library in use. Do not include this output in logs that contain tokens.

### 5.1. A bounded-time test request

Once Keycloak is started and the `lab` realm exists, you can use:

```powershell
curl.exe --connect-timeout 3 --max-time 10 --include "https://id.auth-lab.test:8443/realms/lab/.well-known/openid-configuration"
```

Meaning:

- `--connect-timeout 3` limits the time allowed to establish the connection.
- `--max-time 10` limits the total time for the operation.
- `--include` displays response headers together with the body.

In this preparation lesson, if no process is running yet, a connection error is the expected result. Do not mark the endpoint as passing just because the name resolves properly; re-run the check when the service is ready.

### 5.2. Specify a CA for the HTTP tool

If the cURL build does not yet trust the local CA via its own store, you can specify the public CA certificate:

```powershell
curl.exe --cacert "<CA_DIR>\rootCA.pem" --connect-timeout 3 --max-time 10 --include "https://id.auth-lab.test:8443/realms/lab/.well-known/openid-configuration"
```

Replace `<CA_DIR>` with the actual directory. With `mkcert`, the following command shows the CA directory:

```text
mkcert -CAROOT
```

The `--cacert` parameter expects the CA certificate, not the CA private key. Never copy the CA private key into an application directory just so an HTTP tool can verify the server.

### 5.3. Test a temporary name mapping

You can use `--resolve` to test a hostname against a specific IP without further editing the `hosts` file:

```powershell
curl.exe --resolve "id.auth-lab.test:8443:127.0.0.1" --connect-timeout 3 --max-time 10 --include "https://id.auth-lab.test:8443/realms/lab/.well-known/openid-configuration"
```

The URL still uses the hostname being tested, so the server name in TLS and certificate validation still applies to `id.auth-lab.test`. This differs from changing the URL to `https://127.0.0.1:8443`, which can trigger a certificate name mismatch and alter host information.

`--resolve` only affects that command. The browser and other processes still require their own name resolution mechanism.

### 5.4. Observe redirects before following them automatically

When testing sign-in, inspect the redirect response and the `Location` header to see where the request goes. Only enable automatic redirect following once you understand the target chain and how the tool forwards credentials.

An HTTP client does not by default reproduce the full JavaScript, cookies, and interactive experience of a browser. Successfully fetching the login page with cURL does not mean an OIDC, MFA, or SSO flow has been completed.

## 6. Prepare the HTTP client workspace

A lab workspace can contain the following variables:

```text
identity_base = https://id.auth-lab.test:8443
realm = lab
issuer = https://id.auth-lab.test:8443/realms/lab
app_origin = https://app.auth-lab.test:3443
redirect_uri = https://app.auth-lab.test:3443/callback
api_base = https://api.auth-lab.test:9443
```

These variables describe addresses and contain no credentials yet. With tools that have environment or collection features, separate address values from tokens and secrets.

When later lessons require a client secret or token:

- Store them in the tool's private area or secret mechanism if available.
- Do not include them in exports shared with a class or pushed to source repositories.
- Do not sync them to accounts or workspaces outside the authorized scope.
- Use synthetic user data and credentials dedicated to the lab.

If using the built-in OAuth feature in an HTTP client, the redirect URI used by the tool must be treated as a separate client choice. Do not add broad wildcard redirects just to stop the tool from reporting an error.

## 7. Check in order: DNS, TCP, TLS, HTTP, and protocol

When an error occurs, checking in order helps reduce misdirected configuration changes.

| Layer | Question to answer | Example evidence |
| --- | --- | --- |
| Name resolution | Does the hostname point to the right IP in the calling environment? | OS resolver output or `--resolve` mapping |
| Connectivity | Is a process accepting connections at that IP and port? | Connection succeeds or refused/timeout error |
| TLS | Are the certificate names and chain valid? | Tool reports no certificate error; SAN matches hostname |
| HTTP | Does the route exist and what does it return? | Status, headers, and body |
| OIDC/SAML | Do metadata and messages match the contract? | Issuer, endpoints, redirect URI, and flow test results |

For example, receiving HTTP `404` on discovery may occur because the `lab` realm has not been created yet or the path is wrong. That differs from a name resolution failure. Receiving an HTML page from a proxy instead of JSON also does not prove Keycloak discovery is working.

Once the realm is ready, a successful discovery check must examine the content as well:

```text
issuer returns the exact chosen URL
endpoints use the expected hostname and scheme
jwks_uri points to the realm's public key endpoint
no container addresses or internal ports leak unexpectedly
```

Do not look only for status `200`, because a proxy may return a default page with the same status code.

## 8. Common issues in the lab

### Name resolves properly but connection is refused

Check whether the process is running, whether the port is right, and whether the listener is bound to the appropriate address. If the service is in a container, verify that the port is published to the host as expected.

### Browser connects successfully but HTTP tool reports a certificate error

Compare the CA store and proxy configuration of the two clients. Provide the right public CA certificate to the HTTP tool when needed. Do not conclude the server must change its certificate solely because two programs have different trust stores.

### HTTP client works but browser reports CORS

Check the full origin of the application, including the port. Inspect which request is blocked, whether there is a preflight, and the response of the corresponding endpoint. HTTP clients outside the browser typically do not enforce CORS policies the way browsers do.

### Callback goes back to `localhost` even though opened with the lab domain

Check the application URL, the redirect URI sent in the authorization request, and the hostname or proxy configuration. A stale value in an environment can cause the application to mix two sets of addresses.

### Backend cannot reach discovery

Determine whether the backend runs on the host machine, in a container, or in a virtual machine. Verify name resolution and network path from within that exact environment. Access results from a browser on the personal machine do not represent connectivity from inside a container.

### Mixing up sign-in state between user and admin

Use the prepared profiles and clearly note which profile serves which role. Before each test, decide whether you want to reuse SSO or start a fresh session.

### Lab traffic unexpectedly goes through a corporate proxy

Check proxy settings in the operating system, browser, and HTTP tool environment variables. If you need to bypass the proxy for lab hostnames, apply an exception with the proper scope and in accordance with environment policy. Do not disable all networking mechanisms on the device to handle a test domain.

## 9. Preparation completion criteria

Before services are deployed, the learner should have:

- A unified address table for Keycloak, the application, and the API.
- A way to resolve the three hostnames in every environment that will make requests.
- Certificates and a CA trust plan for clients using HTTPS.
- Separate browser profiles for administrator and user roles.
- A working HTTP tool with address environment variables configured.
- Clear awareness of which services are not yet running, so connection errors are not mistaken for authentication errors.

After deploying Keycloak and creating the realm in subsequent lessons, complete verification:

| Item | Pass condition |
| --- | --- |
| Browser accessing Keycloak | Valid HTTPS, correct hostname |
| HTTP client accessing discovery | Receives JSON for the correct realm |
| Issuer | Matches the agreed URL |
| Endpoints in metadata | No unintended internal address leakage |
| Application redirect | Returns to the exact registered URI |
| Browser state | Admin session and user session are clearly separated |
| Shared artifacts | Contain no real passwords, secrets, cookies, or tokens |

A stable lab environment gives every error clear context. When domains, HTTPS, browsers, and HTTP tools are prepared consistently, learners can focus on observing how Keycloak issues tokens, manages sessions, and protects resources instead of continually changing addresses by trial and error until something works.