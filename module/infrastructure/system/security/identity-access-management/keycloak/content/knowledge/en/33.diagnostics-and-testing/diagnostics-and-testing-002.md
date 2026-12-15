# Wrong issuer when placed behind a reverse proxy

## 1. Why is the issuer security-critical information?

Keycloak often sits behind a reverse proxy, ingress, or load balancer. Users access a public address like `https://sso.example.com`, while the proxy connects to Keycloak via an internal address like `http://keycloak:8080`.

This difference is normal. The problem arises when Keycloak advertises the internal address or an incorrect URL as the identity of the token issuer.

In OpenID Connect, the **issuer** identifies the issuing party and is part of the trust relationship between the application and the identity system. For a realm named `partners`, the public issuer typically has the form:

```text
https://sso.example.com/realms/partners
```

This value appears in OIDC discovery metadata and in the `iss` claim of relevant tokens. Applications or APIs must validate the issuer according to trust configuration and corresponding protocol rules.

If a token has `iss` equal to `http://keycloak:8080/realms/partners`, an API configured to trust `https://sso.example.com/realms/partners` must reject that token, even if the signature is valid.

This lesson helps learners diagnose the source of a wrong issuer, fix the boundary between public URLs and internal connections, and verify across actual locations in the system. The content applies to all client and API types, independent of programming language.

## 2. Distinguishing commonly confused URLs

| Component | Role | Example |
|---|---|---|
| Public base URL | Public address the identity system advertises for itself | `https://sso.example.com` |
| Realm issuer | OIDC identity of the realm | `https://sso.example.com/realms/partners` |
| Discovery URL | Address to fetch the realm's OIDC metadata | `https://sso.example.com/realms/partners/.well-known/openid-configuration` |
| Authorization endpoint | Where the browser starts authentication and authorization | URL under the realm's OIDC path |
| Token endpoint | Where the client exchanges codes or runs permitted token grants | URL advertised by metadata |
| JWKS URI | Where public keys are published for signature verification | URL pointed to by the `jwks_uri` field |
| Upstream URL | Address the proxy uses to connect to Keycloak | `http://keycloak:8080` |
| Application redirect URI | Address where the application receives the login response | `https://portal.example.com/callback` |

The issuer is not the redirect URI, not the JWKS URI, and not the IP address of a Keycloak node.

The domain used by a client to download keys also does not by itself determine the trusted issuer. Successfully fetching the right keys and verifying the signature only resolves part of token validation; issuer, audience, expiration, and other required conditions must still be validated.

### 2.1. Exact string comparison of issuer

Do not fix the issuer on the API side by stripping scheme, port, or path and performing a "close match." The following values represent distinct strings:

```text
https://sso.example.com/realms/partners
http://sso.example.com/realms/partners
https://sso.example.com:8443/realms/partners
https://sso.example.com/auth/realms/partners
https://sso.example.com/realms/employees
```

Trailing slashes and URL representation must also follow the issuer rules of the protocol and library in use. Do not add custom normalization to mask a configuration error.

Two different realms may reside on the same Keycloak cluster yet remain two distinct issuers. Do not expand the issuer allowlist simply because they share infrastructure or their keys are reachable from the same host.

## 3. Correct model when terminating TLS at the proxy

A common architecture:

```mermaid
flowchart LR
    B[Browser or client] -->|HTTPS sso.example.com| P[TLS-terminating reverse proxy]
    P -->|HTTP on private network| K[Keycloak]
    K --> D[(Database)]
    A[Token-validating API] -->|Discovery and JWKS per config| P
```

In this model:

- The outside sees HTTPS and the public domain.
- The proxy may connect over HTTP to Keycloak inside a protected network.
- Keycloak must still advertise URLs matching the chosen public identity.
- Only trusted proxies are permitted to supply forwarding information that Keycloak consumes.

HTTP on the internal hop does not mean the issuer should use HTTP. Similarly, upstream port `8080` is not the port that should appear in the public issuer.

If TLS passes through the proxy untouched or is re-encrypted to Keycloak, the configuration differs. Before changing anything, determine clearly whether the proxy terminates TLS, passes TLS through, or establishes a new TLS session to upstream.

## 4. Collecting evidence before making changes

Record a specific failing transaction and its timestamp. There is no need to copy entire tokens into tickets or logs.

Useful data includes:

1. Keycloak version and distribution.
2. Failing realm, client, or API.
3. The issuer the client/API is configured to trust.
4. The `issuer` field in discovery when accessed externally.
5. The `iss` claim of a newly issued token in the failing transaction.
6. Actual public domain, scheme, port, and path.
7. Upstream URL and how the proxy handles path prefixes.
8. Effective hostname and proxy headers configuration on each node.
9. Most recent changes: ingress, TLS, DNS, image, realm, or client config.

If you need to inspect token claims, use a local tool or an organization-approved tool. Decoding a payload to read `iss` does not validate token integrity. Do not submit real tokens to public web decoders.

A short comparison table is usually enough to identify the mismatch type:

| Source | Observed issuer |
|---|---|
| API configuration contract | `https://sso.example.com/realms/partners` |
| Public discovery | `http://keycloak:8080/realms/partners` |
| Newly issued token | `http://keycloak:8080/realms/partners` |
| A client's cached metadata | `https://sso-old.example.com/realms/partners` |

This example shows both an incorrect advertised URL and stale metadata at a client simultaneously. Fixing one side may not make every error vanish immediately.

## 5. Checking discovery from the outside in

Discovery is a useful observation point because no user token is needed to read the realm's public URL fields.

The following example is for an environment with `curl` and `jq`; replace the domain and realm with values for your test environment:

```bash
curl --fail --silent --show-error \
  'https://sso.example.com/realms/partners/.well-known/openid-configuration' \
  | jq '{issuer, authorization_endpoint, token_endpoint, jwks_uri}'
```

Compare:

- Does `issuer` have the right scheme, host, port, and prefix?
- Is `authorization_endpoint` reachable from the browser?
- Are `token_endpoint` and `jwks_uri` appropriate for the network location of consuming clients?
- Does any endpoint inadvertently point to an internal service name?

Not every endpoint must always share the same host as the issuer in every architecture. If there is an intentional difference, it must align with the protocol, Keycloak configuration, client capabilities, and network policy. An unexpected difference is a signal to investigate.

### 5.1. Do not mask TLS errors when diagnosing issuer

TLS certificates and hostnames must be validated normally. Do not add flags that skip certificate verification just to make the command succeed and treat the result as passing.

If you need to test a new address before changing DNS, preserve the intended hostname and SNI using the tool's temporary resolution mechanism. For example:

```bash
curl --fail --silent --show-error \
  --resolve 'sso.example.com:443:203.0.113.10' \
  'https://sso.example.com/realms/partners/.well-known/openid-configuration' \
  | jq '.issuer'
```

`203.0.113.10` is an illustrative address for documentation. In practice, substitute an appropriate test address. The key point is keeping the public URL when testing a specific network target, rather than changing the URL to an IP and encountering a different set of problems.

### 5.2. Testing from multiple locations

Run the same check from:

- A machine outside the system, similar to a user's browser.
- The backend or API network.
- A position close to the proxy or ingress being diagnosed.

If the same URL returns different metadata, inspect split DNS, caching, multiple ingresses, multiple clusters, or nodes with divergent configuration.

Hitting upstream directly via an internal URL may return different results if URL construction still depends on the request. That result is evidence for understanding how the server derives addresses; it is not a reason to change the system-wide trusted issuer to an internal URL.

## 6. Diagnostic tree by mismatch pattern

| Symptom | Cause to check first |
|---|---|
| `http` instead of `https` | Server unaware of external scheme; hostname not sufficiently pinned; proxy headers wrong or unused |
| Host is `keycloak`, pod name, or internal IP | Public host not configured; proxy forwards internal Host; URL derived from unexpected request |
| Port `8080` or upstream port appears | Hostname has wrong port; wrong `X-Forwarded-Port`; inconsistent multi-tier proxy config |
| Missing or extra `/auth` | Public prefix, server context path, and proxy rewrite do not align |
| Wrong realm | Client fetches metadata/tokens from another realm or issuer configured in wrong place |
| Only partial requests fail | Multiple nodes, ingresses, caches, or inconsistent config versions |
| New discovery is right, active token still wrong | Token was issued before the fix or comes from another endpoint/cluster |
| New token is right, client still reports old issuer | Static client configuration or stale metadata cache |

These are hypotheses to verify, not automatic conclusions. An outage can have multiple concurrent causes, especially after changing domains or migrating ingress.

## 7. Hostname and proxy headers serve different roles

In Keycloak versions using the current hostname configuration, the public hostname can be declared as a full URL. Example configuration intent:

```yaml
environment:
  KC_HOSTNAME: "https://sso.example.com"
  KC_PROXY_HEADERS: "xforwarded"
  KC_HTTP_ENABLED: "true"
```

This is a configuration snippet for a specific model: TLS terminates at the proxy and the proxy connects over HTTP to Keycloak. It is not a complete deployment manifest.

Before use, confirm option names and behavior on the exact running version and distribution. Older guides may use proxy or hostname options that have changed; do not mix settings across different Keycloak generations.

Design meaning:

- `KC_HOSTNAME` expresses the intended public URL.
- `KC_PROXY_HEADERS` selects the proxy header family the server interprets, per supported mechanism.
- `KC_HTTP_ENABLED` in the example permits an HTTP hop to the server; this port must sit behind an appropriate network boundary.

A full pinned hostname helps prevent advertised URLs from changing per request. Nevertheless, proxy configuration still needs to be right because forwarding information can also affect origin handling, addresses, and other behaviors.

Do not enable internal HTTP just while fixing an issuer if the actual architecture requires end-to-end TLS to Keycloak. Keep transport settings aligned with the chosen model.

### 7.1. Do not mix the two header families arbitrarily

Two common families are:

```text
Forwarded: proto=https;host=sso.example.com
```

and:

```text
X-Forwarded-Proto: https
X-Forwarded-Host: sso.example.com
X-Forwarded-Port: 443
```

Server configuration must match the header family produced by the trusted proxy. Do not inspect a single header in isolation while other fields remain conflicting.

In Keycloak's `xforwarded` handling, `X-Forwarded-Port` can dictate the port instead of any port embedded in `X-Forwarded-Host`. Therefore, a setup retaining an incorrect port value may continue generating wrong URLs even when the host is correct.

### 7.2. The proxy must regenerate trusted information

Do not directly trust forwarding headers sent by external Internet clients. The proxy at the trust boundary must overwrite or process the header chain according to a defined policy.

With multiple proxy tiers, know which tier is the authoritative source for external scheme and host. An inner proxy must not overwrite `https` with `http` simply because the connection it received from the outer tier was HTTP, if the forwarding contract requires preserving original access attributes.

Mechanisms restricting trusted proxy addresses, if supported by the version and enabled, must match the network topology. Even with such settings, direct connections from untrusted sources to Keycloak must remain blocked.

## 8. Single-tier proxy example, public URL at root

The following example illustrates the proxy block inside a virtual host that already has TLS and a valid certificate for `sso.example.com`:

```nginx
location / {
    proxy_pass http://keycloak:8080;

    proxy_set_header Host sso.example.com;
    proxy_set_header X-Forwarded-Host sso.example.com;
    proxy_set_header X-Forwarded-Proto https;
    proxy_set_header X-Forwarded-Port 443;
    proxy_set_header X-Forwarded-For $remote_addr;

    proxy_set_header Forwarded "";
}
```

The example uses fixed host and scheme values to express the public contract. It assumes NGINX is the sole entry proxy receiving direct client connections. When a CDN or upstream proxy sits in front, client address resolution and header chains must be redesigned for that topology.

Do not copy the snippet verbatim into every virtual host or path. Listeners, certificates, network restrictions, and required environmental operational configs must be added.

Once applied, the expected issuer for realm `partners` is:

```text
https://sso.example.com/realms/partners
```

Requests to hostnames outside the served scope must be handled according to proper virtual host policy. Do not let a catch-all configuration inadvertently become a source for generating public identity URLs.

## 9. Diagnosing path prefixes such as `/auth`

Many errors occur when a legacy system uses:

```text
https://sso.example.com/auth/realms/partners
```

while a new configuration advertises:

```text
https://sso.example.com/realms/partners
```

Or the proxy adds a prefix while Keycloak also adds the prefix, creating a duplicated path.

Three layers must align:

| Layer | What to know |
|---|---|
| Public URL | What prefix do users and clients see? |
| Proxy rules | Does the proxy preserve, add, or strip the prefix before forwarding upstream? |
| Keycloak context path and advertised URL | On what path does the server serve, and under what path does it build public endpoints? |

You can design the proxy to preserve the prefix and Keycloak to serve under the same context path. Another option is for the proxy to strip the prefix while the server is configured to advertise URLs with the prefix. These options have different configuration requirements; pick only an approach supported by the deployed version and test all endpoints.

Do not work around this by performing string replacement on discovery JSON. Discovery may look right while token `iss`, redirects, UI assets, or other endpoints remain wrong. Rewriting response bodies at the proxy also makes configuration harder to verify.

Likewise, do not rewrite JWT payloads at the proxy. The signature protects the payload; altering contents invalidates the signature and does not fix the wrong issuer source.

When keeping `/auth` to preserve an existing issuer, check discovery, new tokens, login flows, logout, callbacks, and UI resources. When intentionally dropping `/auth`, treat it as an issuer change if the issuer string actually changes, with a corresponding migration plan.

## 10. Internal communication does not require changing the issuer

A backend on a private network may not want to traverse the Internet to fetch discovery, call the token endpoint, or download JWKS. This requirement does not mean configuring the backend's issuer to `http://keycloak:8080/realms/partners`.

Options to consider:

- Internal DNS resolving the same public domain to an appropriate internal address.
- Private routing that preserves the URL and validates TLS against the proper hostname.
- Backchannel mechanisms supported by the exact Keycloak version and client, with verified configuration.
- Overriding endpoint addresses on the client where protocol, library, and policy allow, while still validating the designated issuer.

These options require separate evaluation. Not all clients support decoupling connection addresses from metadata or issuer in the same way.

The principle is separating **the network address to connect to** from **the trusted issuer identity**. The same issuer can be reached over different network paths while maintaining a consistent public URL.

If using dynamic backchannel capabilities, confirm precisely which URLs are allowed to vary and under what conditions. Do not enable an option simply because its name contains "backchannel" and expect every issuer problem to disappear.

## 11. Checking new tokens and caches after fixing

Correct discovery is a necessary condition, not the entire result.

After fixing:

1. Ensure the configuration has reached all intended nodes.
2. Fetch discovery again from the locations of clients and APIs.
3. Run a new authentication or token issuance flow using an authorized test account/client.
4. Check `iss` in the new token and validate the token using the application's standard mechanism.
5. Verify audience, expiration, and required permissions to avoid confusing a subsequent error with an issuer error.
6. Evaluate metadata caches, static configs, and existing client sessions.

An already issued token has immutable contents. Fixing the hostname does not rewrite the `iss` claim in old tokens. Depending on the application and session mechanism, users may need to sign in again or run an appropriate refresh process to observe the new result.

Do not randomly purge caches across every service without identifying which cache is involved. Record metadata sources, refresh intervals, and the configuration the client actually uses.

If some new tokens still carry the old issuer, trace the issuance path: an old cluster, an internal endpoint, an un-updated node, or another realm. Do not merely keep restarting the token-validating API.

## 12. Automated testing of the public issuer

A small check can be added to deployment verification to catch wrong URLs before opening traffic. The example below checks only the issuer field in discovery:

```bash
EXPECTED_ISSUER='https://sso.example.com/realms/partners'
DISCOVERY_URL='https://sso.example.com/realms/partners/.well-known/openid-configuration'

curl --fail --silent --show-error "$DISCOVERY_URL" \
  | jq --exit-status --arg expected "$EXPECTED_ISSUER" \
      '.issuer == $expected'
```

This check fails if the issuer mismatches; it does not replace end-to-end token issuance and validation testing.

A meaningful test suite should also confirm:

| Scenario | Expected result |
|---|---|
| Discovery over standard public URL | Issuer matches the contract exactly |
| New token from real flow | `iss` is right and accepted by client/API per policy |
| Token from out-of-scope realm | API rejects |
| Token with wrong issuer whose keys are verifiable | API still rejects due to trust policy mismatch |
| Routing requests across nodes | Issuer and public behavior are consistent |
| Client sends spoofed proxy headers across outer edge | Does not alter advertised URLs or identity unintentionally |
| Unserved domain or path | Handled by routing policy, does not generate unexpected issuer |
| Direct upstream access from unauthorized source | Blocked by network policy |

Spoofed header tests must run within authorized boundaries. With a full pinned hostname, unchanged discovery alone is not enough to prove all header effects are safe; proxy trust settings and network boundaries must also be checked.

## 13. Intentional issuer change is a migration

Switching `sso-old.example.com` to `sso.example.com`, changing realms, or altering prefixes can change the issuer. This is not merely a DNS change.

Assess impact on:

- Issuer and discovery configurations of every application/API.
- Redirect URIs, web origins, and related logout URLs.
- Cookies, browser sessions, and re-authentication experience.
- Tokens issued prior to the cutover.
- Metadata/JWKS caches and statically stored URLs.
- Identity provider or partner integrations referencing old endpoints.
- Realms with custom domains or tenants using distinct URL contracts.

If two issuers must be accepted during a transition window, there must be a clear policy on duration, trust sources, audiences, and how the transition ends. Do not add every old and internal URL to the trusted list and leave them indefinitely.

A reverse proxy can redirect the old URL to the new URL, but an HTTP redirect does not turn a token with an old `iss` into a token from the new issuer. Clients can also handle discovery or endpoint redirects differently. Specific behavior must therefore be tested.

## 14. Fixes that weaken the trust boundary

| Practice | Problem |
|---|---|
| Disabling issuer validation at the API | Loses a condition verifying the permitted token source |
| Trusting only the signature, ignoring issuer | May accept tokens outside the trust contract |
| Adding the internal URL to all clients to silence errors | Legitimizes misconfiguration and widens trust scope |
| Skipping TLS validation so the backend can connect | No longer authenticates the true connection target |
| Trusting all `Forwarded` or `X-Forwarded-*` from the Internet | Senders can influence data the server treats as trusted |
| Rewriting discovery JSON at the proxy | Masks symptoms while tokens and other URLs may remain wrong |
| Mixing old and new hostname options | Creates unclear effective configuration |
| Updating only one node in a cluster | Causes intermittent errors depending on routing path |
| Treating redirect URI edits as fixing issuer | Affects a different URL relationship, does not fix token origin |

The right fix aligns the issuing source, advertised URLs, proxy, and trust configuration under one explicit contract.

## 15. Diagnostic exercise

An API trusts issuer `https://login.example.com/auth/realms/vendors`. After moving Keycloak to a new cluster, users can still open the login screen, but the API reports tokens as invalid.

Collected findings:

```text
Public discovery:
  issuer = https://login.example.com/realms/vendors

Newly issued token:
  iss = https://login.example.com/realms/vendors

Proxy:
  Receives /auth/... from outside and strips /auth before forwarding upstream

API client:
  Still trusts the issuer with /auth
```

Answer:

1. Is the error in signature validation, audience validation, or the issuer contract?
2. Does the organization intend to keep the old issuer or actively migrate issuers?
3. If keeping the old issuer, how must advertised URLs, context path, and rewrites be aligned?
4. If changing the issuer, which clients and cached data must be updated?
5. Why does adding the internal URL to the issuer list fail to address the root cause?
6. What checks prove every node consistently issues tokens?

Proper handling starts with a URL contract decision. If keeping the old URL, reconfigure advertisement and routing so newly issued tokens still match the old contract. If migrating URLs, execute a controlled issuer migration plan. In either case, the API continues enforcing issuer validation according to the chosen trust policy.

## 16. Key principle to remember

The issuer is the identity of the issuing authority, whereas the upstream address is a connection detail. A reverse proxy must preserve this distinction.

When diagnosing, compare the expected issuer, discovery, new tokens, and effective configuration across real access paths. Then fix the URL source and proxy trust boundary, verify cluster-wide, and test end-to-end before concluding the incident is resolved.