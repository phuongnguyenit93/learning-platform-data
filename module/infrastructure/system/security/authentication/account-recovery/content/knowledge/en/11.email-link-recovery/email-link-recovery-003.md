# Secure destination of an account recovery link

## 1. What is a recovery link destination?

In the **Email Link Recovery** chapter, a link sent via email directs the user to a system page to continue account recovery. The **recovery link destination** is the target URL that the link opens, together with how the system controls navigation from that page to the next step.

Three concepts must be distinguished:

| Concept | Question | Example |
|---|---|---|
| Email recipient address | Which mailbox is the notification sent to? | Registered and verified recovery email |
| Link destination | Which origin and path does clicking the link open? | https://accounts.example.invalid/account-recovery/email |
| Post-completion destination | Where is the user taken when the operation finishes? | Fixed sign-in page of the product |

Sending to the right mailbox does not guarantee the link is safe. If the server builds the URL from a forged Host or accepts an arbitrary callback, a valid token can still be routed to an attacker's system.

Conversely, opening the right domain does not mean the person opening the link is allowed to perform every operation. The token must be bound to a specific account, tenant, purpose, and transaction; the workflow may also require additional proof.

After this lesson, learners can:

- Identify trusted data sources for building recovery URLs.
- Prevent Host spoofing and open redirects.
- Design a landing page that does not leak tokens via resources, logs, or navigation.
- Distinguish page open via GET, confirmation via POST, and recovery completion.
- Apply these principles across multiple tenants, multiple interfaces, and lost password, MFA, or passkey scenarios.

Domains ending in `.invalid` in this lesson are illustrative addresses, not live services.

## 2. Scenario: right email, wrong URL

Minh forgets their password. An attacker sends a recovery initiation request for Minh's email and attempts to make the service use an attacker-controlled domain when constructing the link.

A dangerous construction method is:

~~~text
link = "https://" + request.headers["Host"]
       + "/account-recovery/email?token=" + token
~~~

If the request handler trusts an unvalidated Host, the email sent to Minh may contain:

~~~text
https://attacker.example.invalid/account-recovery/email?token=SECRET
~~~

When Minh clicks, the token is sent to the attacker's server. Having a random, short-lived, or single-use token does not stop the first unauthorized use after it is stolen.

Another variant uses the right product domain but passes through a redirect endpoint:

~~~text
https://accounts.example.invalid/go
    ?next=https://attacker.example.invalid/collect
    &token=SECRET
~~~

If the redirect endpoint carries the token to an external destination, the right domain at the front of the URL still fails to protect the secret.

Therefore, both **the initially generated URL** and **every subsequent redirect step** must be controlled.

## 3. Trust boundaries when selecting a destination

The authoritative source deciding the destination should be system-managed configuration or a registry. A server-validated tenant identifier and recovery purpose select a registered entry.

~~~text
valid tenant + recovery purpose
                |
                v
system-managed destination registry
                |
                v
fixed HTTPS origin + fixed recovery path
                |
                v
URI builder appends token per contract
~~~

The following values must never automatically become the recovery origin:

- Client-supplied `Host`, `Forwarded`, or `X-Forwarded-Host`.
- `callbackUrl`, `redirectUri`, `returnTo`, or `next` in the payload.
- A domain extracted by splitting the user's email string.
- An address taken from email content or a parameter of a prior link.
- An unvalidated tenant ID or a configuration entry modified by someone without administrative authority.

In infrastructure with a reverse proxy, forwarded information is only trustworthy when the proxy is explicitly identified, strips or replaces client-set headers, and passes data per a configured contract. Even then, dedicated recovery origin configuration generally keeps the token's path easier to control than inferring the origin per request.

If no registered destination is found, halt link issuance for that flow and raise an internal operational error. Do not automatically fall back to the current Host or a client-supplied destination.

## 4. Structure of a permitted destination

An illustrative web destination is:

~~~text
https://accounts.example.invalid/account-recovery/email?token=OPAQUE_TOKEN
|-----| |----------------------| |---------------------| |----------------|
 scheme          host                  path                  query
~~~

In this design:

- Scheme must be HTTPS.
- Host and port come from allowed configuration.
- Path is a dedicated route for receiving recovery links.
- Query contains only contract-defined data, such as an opaque token.
- No userinfo credentials appear in the URL.
- No external redirect destinations or scripts appear in parameters.

**Origin** consists of scheme, effective host, and effective port. Comparing only host while ignoring scheme or port can accept a different service than intended.

### 4.1. Comparing URLs structurally, not by intuition

The table below assumes the system permits only the origin `https://accounts.example.invalid` with the default HTTPS port and path `/account-recovery/email`.

| URL or component | Decision | Explanation |
|---|---|---|
| https://accounts.example.invalid/account-recovery/email | Valid configured destination | Matches origin and route |
| http://accounts.example.invalid/account-recovery/email | Reject as issued link | Tokens must not be sent over HTTP |
| https://accounts.example.invalid.attacker.example.invalid/collect | Reject | Actual host differs from registered host |
| https://accounts.example.invalid@attacker.example.invalid/collect | Reject | Portion before @ is userinfo; host is attacker's domain |
| https://attacker.example.invalid/?site=accounts.example.invalid | Reject | Domain string appearing in query does not define origin |
| //attacker.example.invalid/collect | Reject as input destination | Scheme-relative URL reference, not a fixed registered destination |
| https://accounts.example.invalid:8443/account-recovery/email | Reject unless separately registered | Different port creates a different origin |
| https://accounts.example.invalid/redirect?next=... | Reject as default recovery route | Redirect route is not equivalent to token-intake route |

Do not use rules like "string contains product domain" or "starts with https://accounts.example.invalid" to determine safety.

If multiple configured URLs are accepted, parse them with a proper URI/URL library and check each component. The set of allowed origins must be exact, small, and have clear ownership. A wildcard across all subdomains can send tokens to a forgotten subdomain or one delegated to another system.

### 4.2. Normalization with an explicit contract

Domains, default ports, and encodings can have multiple representations. Normalization rules must be defined at configuration registration time, not via ad-hoc string replacements in the recovery endpoint.

Do not lowercase the entire URL: paths and token data may be case-sensitive. Do not percent-decode repeatedly or splice URL segments decoded by different parsers.

For internationalized domain names, configuration needs a verified and consistent domain representation for both comparison and operations. Avoid situations where two components interpret the same string as two different destinations.

## 5. Building links from a fixed registry

The Java example below illustrates a minimal registry. The destination already includes both origin and path, not taken from the HTTP request.

~~~java
import java.net.URI;
import java.net.URISyntaxException;
import java.util.Map;

public final class RecoveryLinkFactory {
    private static final Map<String, URI> TARGETS = Map.of(
        "tenant-blue",
        URI.create(
            "https://accounts-blue.example.invalid/account-recovery/email"
        ),
        "tenant-green",
        URI.create(
            "https://accounts-green.example.invalid/account-recovery/email"
        )
    );

    public static URI build(String trustedTenantId, String token) {
        URI target = TARGETS.get(trustedTenantId);
        if (target == null) {
            throw new IllegalArgumentException("No registered recovery target");
        }

        // This example uses a 32-byte token, URL-safe Base64 without padding.
        if (token == null || !token.matches("[A-Za-z0-9_-]{43}")) {
            throw new IllegalArgumentException("Invalid token representation");
        }

        try {
            return new URI(
                target.getScheme(),
                null,
                target.getHost(),
                target.getPort(),
                target.getPath(),
                "token=" + token,
                null
            );
        } catch (URISyntaxException e) {
            throw new IllegalStateException("Invalid recovery target", e);
        }
    }
}
~~~

The representation constraint in the example corresponds to a 32-byte token encoded in URL-safe Base64 without padding. A system using another representation must have a matching contract. Matching a format pattern does not prove a token is valid; token verification must check the record, purpose, expiration, and state.

The parameter name `trustedTenantId` expresses the function's precondition: the caller has already identified a valid tenant and selected a transaction belonging to that tenant. A client-sent string does not become trustworthy simply by being named that way.

In real systems, the registry may come from deployment configuration. In that case, validate configuration at load time: HTTPS, allowed host and port, allowed path, no userinfo, and no out-of-contract query or fragment. Changing destinations must carry controls commensurate with the authority to redirect where recovery secrets are received.

Beyond building the URI, when placing the URL into an HTML email, context-appropriate HTML attribute escaping must be used. URL encoding and HTML escaping solve two different problems. Do not place a raw untrusted string into an `href` attribute.

## 6. The landing page must continue the right transaction

The token in the link is a secret capable of granting scoped privileges. The landing page must look up the server-created relationship rather than picking an account from UI-supplied data.

A related record may contain:

~~~text
recovery_request_id
tenant_id
account_id
purpose
token_verifier
expires_at
status
account_security_version
~~~

`token_verifier` is token verification data according to the storage design; it does not mean the raw secret token must be stored.

Upon receiving the token, the server checks:

1. The token has a valid representation and length.
2. The token matches stored verification data.
3. The transaction belongs to the tenant and route being handled.
4. The token purpose matches the operation to be executed.
5. The token is not expired, revoked, or previously used.
6. The account's security state still permits continuing.
7. Additional proof, if required by policy, has been satisfied before sensitive operations.

Do not pick `account_id` from an email parameter and only check that the token "exists somewhere." Those two conditions do not prove the token belongs to the account being acted upon.

Similarly, a password reset link must not open an MFA removal route merely because the same token can be parsed at both places. Lost MFA or passkeys may require additional workflows; destination control does not lower that verification requirement.

## 7. Opening the link does not equal consuming recovery privilege

Email systems, anti-malware scanners, previewers, or pre-fetch mechanisms may access the link before the user. Therefore, a GET request to the recovery page is not proof of intent to complete.

The design should clearly separate:

| Step | Behavior | Permitted effect |
|---|---|---|
| GET landing page | Open page, optionally run checks that do not alter privilege state | Display continuation step or generic error |
| Confirmation POST | User actively continues per UI and contract | Verify and exchange token for a restricted recovery grant if design uses an exchange step |
| Action POST | Submit new password or authorized recovery action | Modify scoped credentials after verifying all prerequisites |

Do not change passwords, delete MFA, register passkeys, or create a full sign-in just because the URL was loaded. Also do not mark the token used during a GET merely to record that the link "was opened."

An illustrative flow:

~~~mermaid
sequenceDiagram
    participant B as Browser or previewer
    participant R as Recovery page
    participant S as Recovery service
    B->>R: GET link with token
    R-->>B: Continuation page, token not consumed
    Note over B,R: User actively confirms
    B->>R: POST continue with request protection
    R->>S: Verify token and policy
    S-->>R: Restricted recovery grant
    R-->>B: Redirect to clean URL
    B->>R: POST authorized action
    R->>S: Atomically verify and consume grant
    S-->>R: Action result
~~~

The confirmation step only reduces side effects from ordinary pre-fetching. It does not guarantee every bot is blocked and does not replace proof verification. Do not write JavaScript to auto-POST immediately after page load and treat it as active confirmation.

### 7.1. Exchanging the token and using the privilege are two separate states

If using a mechanism that exchanges the token for a restricted recovery session, the exchange must be atomic: an unused token may only be exchanged for the privilege allowed by policy. After exchange, the old token must not be usable to mint additional independent privileges.

The new privilege must be short-lived and apply only to the corresponding transaction and purpose. If placed in a cookie, the cookie needs appropriate protective attributes such as `Secure`, `HttpOnly`, and `SameSite` per design. It must not be used as a regular sign-in session.

At the final step, re-verify the privilege, validity window, and account state; update credentials and consume the privilege within the same consistency boundary. Two parallel requests must not both complete from a single-use privilege.

Another mechanism may retain the token until the final POST and consume it directly, but it still must address token leakage and pre-fetching. You cannot simply rename a cookie to "recovery session" and drop the constraints above.

### 7.2. Protecting POST in browser context

When relying on cookies or browser sessions, apply CSRF protection and request-origin checks per application architecture. The confirmation step can be bound to an initiation context and a server-managed nonce.

Do not use the recovery token as a default solution for all CSRF or account-confusion issues. A user signed in to account A who opens a link for account B must be guided through a clear workflow; never silently apply B's new credentials onto A.

## 8. Reducing where the token appears

Tokens placed in a URL can enter browser history, CDN/proxy/application logs, observability tools, and page-recording systems. HTTPS protects transit between respective endpoints; it does not automatically erase tokens from these sinks.

### 8.1. Minimal landing page

The link-handling page should have as few resources and dependencies as possible. Avoid behavioral analytics scripts, session replay tools, support widgets, and third-party resources that can read the URL.

Illustrative headers:

~~~http
Cache-Control: no-store
Referrer-Policy: no-referrer
Content-Security-Policy: default-src 'self'; form-action 'self'; frame-ancestors 'none'
~~~

`Referrer-Policy` reduces sending the source URL via the referrer mechanism. It does not stop a script running on the page from reading the URL itself and exfiltrating it. Content Security Policy must be tailored to actual resources; same-origin does not guarantee every script should be exposed to the token.

Do not put the token in the page title, error messages, behavioral analytics attributes, or customer support data. When configuring error reporting, inspect the infrastructure layers sitting in front of the application, not only loggers inside business code.

### 8.2. Query and fragment have different trade-offs

| Token carrier | Characteristics | Must be handled |
|---|---|---|
| Query, e.g. ?token=... | Sent along with the HTTP request to the target origin | Filter data in logs, avoid referrers and unnecessary resources |
| Fragment, e.g. #token=... | Fragment is not included in the HTTP request the browser sends to the server | Client-side JavaScript must read and pass the token safely; still carries risk from scripts, history, and page recorders |

Fragments do not turn the URL into an unconditionally safe secret store. They change which components touch the token and increase responsibility on client-side code.

After validly exchanging the token for a restricted recovery privilege, the server can return a redirect to a clean URL, such as a 303 response to `/account-recovery/continue`. Do not put the token into `Location` or parameters of the subsequent destination page.

Cleaning the URL or calling `history.replaceState` only reduces exposure from the moment it executes. It does not delete tokens already stored in proxies, logs, synced history, or other systems earlier.

### 8.3. Do not add click-tracking strings to the secret's path

If the email sending system supports link wrapping to measure clicks, consider disabling this mechanism for links containing tokens when configurable. Every intermediary receiving the full URL becomes another place exposed to the secret.

Do not use public URL shorteners or advertising routes as default bridges for recovery links. If the recipient's email infrastructure rewrites links itself, the design must still handle pre-fetching without consuming tokens via GET.

## 9. Post-recovery destination and open redirects

The completion page often wants to return the user to the product. Do not accept an arbitrary `returnTo` from the initial URL just for this UX requirement.

The simple design is using a fixed destination. If several valid options exist, use destination codes mapped server-side:

~~~text
SIGN_IN  -> https://app.example.invalid/sign-in
HELP     -> https://help.example.invalid/account-recovery
~~~

Destination codes select only from a predefined set; they do not contain an arbitrary URL. The destination is bound to the transaction on the server, checked against the tenant, and used only at the appropriate stage.

If the business strictly requires dynamic URLs, parse, normalize, and validate origin and route under a strict contract. Checking merely that a string starts with `/` is not enough to prove a URL is a safe internal path: `//` forms, encoded delimiters, and differing handling by proxies or frameworks can cause surprises.

A signature on `returnTo` only proves the data was not modified since signing. If the server signs a malicious destination without validating it, a valid signature still accompanies a dangerous destination.

Navigation principles to uphold:

- Do not forward the token to another origin.
- Do not place the token in the query or fragment of the post-completion destination.
- Do not use permanent cacheable redirects for URLs containing secrets.
- Do not automatically create a full sign-in session merely because a redirect occurred.
- Enforce session controls according to the policy of the completed action, not according to navigation parameters.

## 10. Multiple tenants, multiple interfaces, and different devices

### 10.1. Custom tenant domains

If the product supports custom domains, domain registration must verify control and place the destination into a managed registry. Do not infer that someone entering a domain in a form has the right to receive tokens on that domain.

A transaction must bind the tenant on the server. A token from tenant A must not be accepted at tenant B's route merely because both routes share a database.

When changing or decommissioning a domain, consider pending transactions, already-sent emails, and DNS control. Do not blindly redirect old links containing tokens to a new domain; re-evaluate validity and the secret's path per policy.

### 10.2. Multiple interfaces and deployment regions

There may be separate origins for web, admin, or different serving regions. Every origin receiving tokens is part of the trust boundary.

The server selects the origin using valid routing data and configuration. If a region lacks configuration, do not take the origin from the request as a "temporary workaround." Admin interfaces with dedicated recovery requirements must also not silently fall back to the simpler standard user flow.

### 10.3. Opening the link on another device

A user may lose their phone and then open email on a new computer. Hard-binding the link to a cookie or the initiating device can render recovery unusable.

If policy requires device binding, there must be a clear fallback flow for lost-device situations. Device signals assist risk evaluation; the mere fact that a link opens on a new device is not enough to conclude whether the actor is the owner or an attacker.

If supporting opening in an app, use only registered app destinations and platform-appropriate link verification mechanisms. Do not treat an arbitrary custom URL scheme as proof that only the legitimate app can receive the token. There should be a controlled web path for cases where the app is uninstalled or the authenticating device is lost.

## 11. Error handling and scenarios to verify

Expired, used, revoked, or purpose-mismatched links should lead to a safe error page. The page can guide starting a new request without printing the token or account details in the message.

Do not automatically downgrade to a lower-proof flow when a token fails. If the user has lost all factors, they must enter the designed alternative workflow with its own policy.

| Scenario | Expected outcome |
|---|---|
| Client modifies Host or X-Forwarded-Host | Issued URL still comes from the valid registry |
| Payload contains external callbackUrl | Cannot alter where the token is sent |
| URL has userinfo or host merely containing the valid domain string | Fails configuration validation |
| Token contains characters altering query structure | Rejected per contract or handled by proper URI builder |
| GET performed by email scanner | Does not complete recovery or consume token |
| Page loaded with third-party resources | No unnecessary components exposed to the token |
| Tenant A token opened at tenant B | Rejected, target account unchanged |
| Password reset token submitted to MFA removal route | No privilege granted outside purpose |
| Two concurrent POSTs exchange the same token | Does not create two independent recovery privileges against policy |
| Two requests both use a single-use privilege | Only one request can complete |
| Malicious returnTo bearing a signature wrongly issued by the system | Signature is not treated as a substitute for destination validation |
| Destination domain decommissioned from config | Does not fall back to a client-chosen host |
| User has an active session for another account | Does not silently update the wrong account |
| Token expired or revoked | Generic error page with a safe path to start over |
| Operation completed and redirected onward | New URL carries no token; privileges and sessions handled per policy |

These scenarios check the entire chain of email sending, proxies, landing page, and action execution points. Looking only at the URL-building function is insufficient to know whether the token passes through a redirect route or another logging system downstream.

## 12. Practice: selecting the right destination for Minh's request

For Minh's password reset request, the server selects the tenant and account from a valid transaction, retrieves the recovery route from the registry, and builds the HTTPS URL. The email is sent via the registered channel; the link content does not depend on Host or callbacks provided by the requester.

When Minh or a previewer opens the link, the page only receives it and presents the continuation step. Recovery privilege is exercised only through a protected operation verifying the right account and purpose. The token does not enter tracking tools, external destinations, or post-completion URLs.

If the actual request is lost MFA or passkey, the same destination-selection principles apply, yet the page must proceed strictly under that purpose's policy. Possessing an email link does not automatically turn into permission to strip all remaining authentication factors.
