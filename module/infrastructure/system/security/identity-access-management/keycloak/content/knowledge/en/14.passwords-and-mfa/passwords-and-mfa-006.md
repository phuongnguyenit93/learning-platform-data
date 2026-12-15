# RP ID, origin, and how hostnames affect WebAuthn

A Keycloak system can authenticate normally with WebAuthn on an old domain yet lose usability of existing credentials after changing its hostname. DNS still points to the right server, the TLS certificate is still valid, and passwords still log in. That is not enough for WebAuthn to keep working, because credentials are bound to an **RP ID** and authentication responses must be validated against the **origin** where the ceremony executes.

The identity platform's hostname is therefore part of security design and credential lifecycle. Before rolling out passkeys or security keys to users, establish a stable public domain, reverse proxy configuration, and a plan for any address changes.

This lesson explains these constraints in Keycloak, applicable to applications and infrastructure across languages without depending on integration frameworks.

## 1. Two different meanings of Relying Party

In an OIDC login system, the application is typically the relying party to the identity provider. For example, a learning portal trusts the login result returned by Keycloak.

During a WebAuthn ceremony performed on Keycloak pages, **Keycloak is the WebAuthn relying party**. It requests creation or use of public-key credentials and verifies responses from the browser and authenticator. Keycloak documentation explicitly defines this role. [WebAuthn in Keycloak](https://www.keycloak.org/docs/latest/server_admin/).

Example:

```text
Learning application: https://learn.example.com
Keycloak:             https://sso.example.com
```

Users are redirected from the application to Keycloak. When the WebAuthn API is invoked on Keycloak's page at `https://sso.example.com`, the relevant origin is that page's origin—not automatically `https://learn.example.com`.

Confusing the two roles leads to configuring RP ID to the application's domain even though the ceremony executes on a different domain.

```mermaid
flowchart LR
    App[OIDC Application\nlearn.example.com] --> KC[Keycloak Page\nsso.example.com]
    KC --> Browser[WebAuthn API in browser]
    Browser --> Auth[Authenticator or passkey platform]
    Auth --> Browser
    Browser --> KC
    KC --> App
```

## 2. Origin is scheme, host, and port

For the URL:

```text
https://sso.example.com:8443/realms/academy/account
```

the corresponding origin is:

```text
https://sso.example.com:8443
```

The path `/realms/academy/account` is not part of the origin. Query strings and fragments are not part of the origin either.

| URL | Origin by structure |
|---|---|
| `https://sso.example.com/login` | `https://sso.example.com` |
| `https://sso.example.com/realms/academy` | `https://sso.example.com` |
| `https://sso.example.com:8443/login` | `https://sso.example.com:8443` |
| `https://login.example.com/login` | `https://login.example.com` |
| `http://sso.example.com/login` | `http://sso.example.com` |

Two URLs with the same host but different schemes or ports do not automatically share an origin. For default ports of a scheme, compare using normalized URL forms and how browsers serialize origins rather than naive string comparison on typed URLs.

In WebAuthn, client data includes the origin. The verifier must confirm the ceremony's origin falls within trusted bounds. A valid signature under a public key is insufficient if source and execution context are ignored.

## 3. RP ID defines credential scope

An RP ID is a domain name identifying the WebAuthn relying party. It **has no scheme, port, or path**.

Syntactically valid RP ID examples:

```text
sso.example.com
example.com
```

These values are not valid ways to enter an RP ID:

```text
https://sso.example.com
sso.example.com:8443
sso.example.com/realms/academy
```

Under baseline WebAuthn rules, the RP ID must equal the effective domain of the calling origin or be a valid registrable domain suffix. For origin `https://sso.example.com`, `sso.example.com` or `example.com` can be valid, whereas `com` or `login.example.com` are not valid under that baseline rule. A credential created for an RP ID remains tied to that RP ID during use. [WebAuthn Level 3 specification](https://www.w3.org/TR/webauthn-3/).

### Parent domain does not mean public suffix

A valid parent domain must fall under control of the relying party. You cannot choose a public suffix such as `com` or `co.uk` as a shared credential scope for every organization underneath it.

For `sso.example.co.uk`, `example.co.uk` may be evaluated as the relevant registrable domain, but you must not simply strip labels one by one and treat whatever remains as valid.

Never write custom checks like `hostname.endsWith(rpId)` in place of standard rules. That can accept names outside proper domain-label relationships or ignore public suffixes.

### Browser secure context

WebAuthn on the web requires an appropriate context, typically HTTPS. Local development exceptions like localhost are handled specially by standards and browsers; do not treat localhost success as proof that arbitrary HTTP hostnames will work in real deployments.

## 4. RP ID and origin are bound at two layers

In a WebAuthn authentication, authenticator data contains a value derived from the hash of the RP ID. Client data contains the challenge and origin; both components feed into the protocol's signature and verification mechanism.

Keep this model in mind:

```text
RP ID
  → credential scope and value verified inside authenticator data

Origin
  → where the ceremony was invoked; must belong to origins accepted by verifier

Challenge
  → binds the response to the current request
```

Verification also checks the signature, registered credential, and required user presence or user verification flags. Never build a verifier that simply reads the origin and trusts the outcome.

A credential has a public key stored at the relying party and a private key used by the authenticator or credential platform. WebAuthn does not send the private key back to Keycloak during ceremonies. Sync mechanisms in passkey platforms do not remove the credential's RP ID binding.

### The two checks do not replace each other

Allowing an extra origin on the server does not make the browser accept an invalid RP ID for that origin. Conversely, a browser allowing an API call with an RP ID does not mean Keycloak should accept every origin sharing a parent domain.

For a valid ceremony, both browser/authenticator rules and Keycloak's server-side checks must pass.

## 5. RP ID options in Keycloak

Keycloak configures Relying Party ID per realm in WebAuthn policies. Documentation notes that when left empty, Keycloak uses the base URL's host as RP ID. Relying Party Entity Name is a human-readable display name, not a domain constraint replacing RP ID. [Keycloak WebAuthn policy](https://www.keycloak.org/docs/latest/server_admin/).

Design example A:

```text
Public hostname: https://sso.example.com
RP ID:           sso.example.com
```

Scope tracks the SSO hostname tightly. Moving to `login.example.com` means the old RP ID no longer satisfies baseline domain rules for the new hostname unless a supported extension mechanism is explicitly deployed.

Design example B:

```text
Initial public hostname: https://sso.example.com
RP ID:                   example.com
Future hostname:         https://login.example.com
```

The RP ID can remain valid under domain rules at both hostnames. However, you still must keep the RP ID consistent, configure trusted origins, and verify other integration requirements. Picking a parent domain does not complete a migration by itself.

### Broader scope requires domain governance

Choosing `example.com` over `sso.example.com` widens which origins satisfy browser domain rules. That makes subdomain governance, scripts running on trusted pages, and relying party origin policies more critical.

Do not pick the parent domain merely "to avoid thinking about it later." Weigh ownership boundaries, subdomain takeover risks, test environments, and actual hostname-change plans.

### Check the right policy type

A deployment may use WebAuthn for second factor or for passwordless/passkeys under corresponding policies. When diagnosing or migrating hostnames, confirm the exact policy and credential type used by the login path. Editing one policy does not prove the other was updated as intended.

## 6. Public hostname differs from internal hostname

Typical reverse proxy diagram:

```text
Browser
  https://sso.example.com
        ↓
TLS-terminating reverse proxy
        ↓
Internal Keycloak
  http://keycloak.internal:8080
```

The origin where users perform ceremonies is the public origin. `keycloak.internal` is an infrastructure transport address, not an RP ID to pick just because it is a container or service name.

If Keycloak misidentifies scheme, host, or port due to hostname/proxy settings, generated requests or origin checks may mismatch what the browser sees.

Keycloak's hostname documentation recommends explicit hostname configuration and describes using a full URL when scheme, port, or context path must be fixed. [Keycloak hostname configuration](https://www.keycloak.org/server/hostname).

Example relevant configuration snippet for a topology specifically using a TLS-terminating proxy:

```text
hostname=https://sso.example.com
proxy-headers=xforwarded
http-enabled=true
```

This illustrates parameters relevant to that topology, not a complete production configuration. `http-enabled=true` here serves internal traffic from the proxy; browsers still access HTTPS publicly.

Ensure the proxy overwrites trusted headers and clients cannot inject forged headers to skew how Keycloak identifies requests. Other proxy modes, such as TLS passthrough, have different requirements; do not copy header configs across dissimilar topologies. [Keycloak reverse proxy configuration](https://www.keycloak.org/server/reverseproxy).

### Never use dynamic hostnames to dodge errors

If credentials fail because the public hostname is inconsistent, allowing the system to trust arbitrary `Host` or `X-Forwarded-Host` headers destroys trust boundaries rather than fixing the root cause.

Establish one canonical public address, actual proxy path, and trusted header sources. Then verify from both browser and server configuration rather than checking only what the internal process sees.

## 7. Which changes alter origin or RP ID?

| Change | Origin | Credential-bound RP ID | What to handle |
|---|---|---|---|
| Changing IP behind same hostname | Usually unchanged | Unchanged | DNS, TLS, routing, and service |
| Renewing certificate with same valid SAN | Unchanged | Unchanged | TLS trust chain |
| Changing path from `/auth` to `/` | Unchanged if scheme-host-port unchanged | Unchanged | Keycloak URL, issuer/clients, and proxy config |
| Changing public port | Changes if port differs under origin rules | Domain RP ID can stay same | Trusted origins and URL settings |
| Changing `sso` to `login` under same parent domain | Changes | Old credentials keep old RP ID | Evaluate if old RP ID stays valid and usable |
| Moving to a different registrable domain | Changes | Does not auto-migrate to new RP ID | Credential plan or supported extension |
| Changing only RP Entity Name | Unchanged | Unchanged | Display label, not credential migration |

A CNAME from a new hostname to an old hostname does not merge two origins into one. Two names resolving to the same IP or sharing a TLS certificate do not share an RP ID either.

Realm paths are not part of RP ID. Changing `/realms/academy` to `/realms/other` does not create a distinct RP ID by path alone. User and credential isolation across realms remains Keycloak's management and verification responsibility.

## 8. Changing RP ID vs. changing where public keys live

Suppose a credential was registered with RP ID `sso.example.com`. The authenticator scopes that credential to `sso.example.com`. Changing the realm's RP ID field to `example.com` does not rewrite the credential inside the authenticator.

Even if a server record were altered, that would not convert the old credential into one scoped for the new value. Cryptographic binding and authenticator credential-selection behavior still apply.

An RP ID change plan generally requires registering new credentials while users still hold an acceptable authentication path. Verify new credentials actually work in the target environment before removing old ones.

### Keeping the old hostname can be an architectural choice

If an organization only wants to rebrand application domains, it can keep a stable SSO hostname for Keycloak. New apps still redirect users to the existing identity hostname; there is no need to change RP ID just because an app's brand or domain changed.

If changing the identity hostname is unavoidable, evaluate RP ID continuity and trusted origins separately. Never bundle application domain change, OIDC issuer change, RP ID change, and credential replacement into one monolithic cutover.

## 9. Extra Origins, CORS, and Related Origin Requests

These three mechanisms are not equivalent.

### Web Origins or client CORS

CORS settings govern allowed web requests at the HTTP layer. They do not replace validating `clientDataJSON.origin` in WebAuthn and do not change the RP ID bound to credentials.

Similarly, adding a Valid Redirect URI on an OIDC client only permits protocol redirect targets; it does not expand authenticator WebAuthn scope.

### Extra Origins in WebAuthn policy

Keycloak offers Extra Origins configuration to allow additional accepted origins within feature capabilities, including non-pure-web platform integration needs. Adding an origin here does not bypass browser rules governing permitted RP IDs. [Keycloak Extra Origins feature notes](https://www.keycloak.org/docs/latest/release_notes/).

Do not add wildcards or broad domain lists just because a new hostname is not yet working. Know what the real origin is and why it belongs inside the trust boundary.

### Related Origin Requests

Newer WebAuthn specifications define a mechanism for related origins subject to explicit conditions and client support. This is an extension requiring verification across browser, platform, and relying party; do not assume Extra Origins alone implements the entire mechanism. [Related origins in WebAuthn Level 3](https://www.w3.org/TR/webauthn-3/#sctn-related-origins).

Even when an extension lets a new origin use a credential belonging to an older RP ID, that still differs from changing the credential's RP ID to a new value. Keep two questions distinct: which RP ID is the credential bound to, and which origins are permitted to run ceremonies for that RP ID.

## 10. Planning a hostname migration

An auditable plan should include:

1. **Inventory current state**: public hostname, actual credential RP IDs, active policies, trusted origins, proxies, and dependent clients.
2. **Classify the change**: backend-only infrastructure change, origin change keeping a valid RP ID, or mandatory RP ID change.
3. **Design the transition login path**: retain old hostname, reuse existing credentials where valid, or enroll new credentials via chosen mechanism.
4. **Test old and new credentials**: registration, authentication, passwordless/second factor, and backup methods.
5. **Prepare recovery and rollback**: decide how non-migrated users proceed; rollback must account for credentials created during the new phase.
6. **Roll out gradually and monitor**: pilot with a test group and track errors and completion before full cutover.

Do not assume rolling back a hostname automatically restores every credential. If a user registered a credential under a new RP ID, that credential will not work under the old RP ID after reverting.

Test fixtures must distinguish credentials created before vs. after the change. Testing only new users on the new hostname misses all risks for users with existing credentials.

## 11. Layer-by-layer error diagnosis

First, capture three values:

```text
Actual origin of the page invoking WebAuthn
RP ID sent in credential creation or assertion options
Origin/RP ID expected and accepted by Keycloak
```

Then isolate where the failure occurs:

| Symptom | Layer to inspect |
|---|---|
| Browser rejects before producing an assertion | Secure context, RP ID validity for origin, API permissions, and client support |
| No matching credential found | RP ID, credential type, device, or selection UI |
| Response produced but Keycloak rejects origin | Public hostname, origin policy, and proxy |
| Response produced but credential verification fails | Credential-bound RP ID, public key, challenge, and related policies |
| Fails only through proxy | Perceived scheme-host-port and trusted headers |
| Only old credentials fail | RP ID or parameter mismatch before vs. after change |
| Second factor works but passwordless fails | Correct policy, credential, and flow for each path |

A `NotAllowedError` does not prove a hostname mistake. User cancellation, missing eligible credentials, timeouts, and client restrictions can throw at the same layer. Use context and evidence instead of guessing causes from an exception name.

Never "fix" errors by disabling origin or RP ID checks. Those checks are part of the binding that prevents credentials from being misused from arbitrary origins.

When collecting logs, avoid capturing full personal data or unnecessary ceremony payloads. Use correlation IDs, configured origin/RP ID, old/new credential cohort, and categorized error codes for diagnostics.

## 12. Hostname and WebAuthn test matrix

| Scenario | What to prove |
|---|---|
| Register and authenticate at canonical hostname | Expected RP ID and origin work |
| Change backend IP keeping URL | Credentials are not tied to internal IPs |
| Change public path | WebAuthn and protocol URLs stay consistently configured |
| Change port | RP ID matches, new origin validated properly |
| Switch subdomain when RP ID is old host | Do not assume old credentials work under baseline rules |
| Switch subdomain keeping valid parent-domain RP ID | Satisfies both browser checks and server validation |
| Untrusted hostname | Not accepted merely because it routes to the server |
| Forged proxy header from untrusted source | Does not alter perceived origin unintentionally |
| Credentials created before and after migration | Each cohort validated within its proper scope |
| Passwordless and second-factor WebAuthn | Both policies and flows verified |
| Roll back to old hostname after partial cutover | Clear usage or recovery path for both new and old credentials |
| Out-of-scope origin or wrong RP ID | Rejected; no new login session created |

In multi-realm or multi-tenant deployments, add cases with users and credentials from another realm. Sharing a hostname and RP ID never allows skipping Keycloak's checks on the right account, credential, and realm request context.

A stable hostname, well-chosen RP ID, and controlled origins are three decisions tied directly to the WebAuthn lifecycle. When decided upfront and tested with real credentials, infrastructure or domain changes become a verifiable migration plan instead of a DNS cutover followed by locked-out users.