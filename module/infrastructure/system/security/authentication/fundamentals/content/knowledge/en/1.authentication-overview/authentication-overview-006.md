# Outputs of an Authentication Flow

## 1. Why Define the Outputs of Authentication?

In a security system, *authentication* is the process of verifying whether a subject genuinely controls the identifying factors they claim. A subject can be a user, device, or service. Inputs can be a password, OTP code, passkey, certificate, or evidence delivered by an Identity Provider (IdP). However, an application **should not treat the credential itself as the login result**.

For example, after a user enters the right password, the system may still require MFA. After verifying sufficient factors, the system may create a session for the browser, issue tokens for an API, or send an assertion to a federated application. Each approach produces a different output, yet all must answer three questions:

1. **Who** was authenticated? The subject must be represented by a stable identifier within a trusted scope.
2. **How, when, and at what level of assurance was authentication performed?** The result needs enough context to apply MFA, re-authentication, and risk control policies.
3. **How will the relying party use this result?** The result must be conveyed or maintained via a verifiable session, token, or assertion.

Within authentication fundamentals, this bridges credentials, passwords, MFA, passkeys, and certificates with tokens, sessions, identity linking, and account recovery. Explicitly designing outputs avoids common bugs like treating email as identity proof, using an access token for the wrong audience, or issuing a session when a user has only passed one step of a flow.

## 2. Modeling Outcomes: Success, Continuation, Rejection

Not every authentication request ends immediately in "login succeeded" or "wrong password." A flow typically has three primary outcome categories:

| State | Meaning | Data That May Be Returned | What Must Not Be Done |
| --- | --- | --- | --- |
| **Authenticated** | Satisfied all authentication requirements applicable at that moment | Subject identifier, authentication context, session reference or appropriate token/assertion | Do not automatically grant all access permissions |
| **Continue / Challenge** | Passed some checks but requires a next step, such as TOTP, passkey, or step-up | `flowId`, challenge type, expiration, minimal display info | Do not issue a full login session while mandatory factors are still missing |
| **Rejected / Expired / Throttled** | Invalid evidence, expired flow, or rate-limited due to risk | Safe error code for UX handling, `retryAfter` if appropriate, event correlation ID | Do not reveal whether the account exists, which password was right, or fraud-detection details |

An internal contract can be represented as follows (this is a **conceptual model**, not a standard API):

```ts
type AuthenticationOutcome =
  | {
      kind: "authenticated";
      principal: { issuer: string; subject: string; tenantId?: string };
      authContext: {
        authenticatedAt: string;
        methods: string[];       // Example: ["pwd", "otp"]
        assuranceContext?: string;
      };
      continuation: { kind: "session" | "token" | "assertion"; ref: string };
    }
  | {
      kind: "challenge";
      flowId: string;
      nextStep: "totp" | "passkey" | "reauthenticate";
      expiresAt: string;
    }
  | {
      kind: "rejected";
      code: "INVALID_CREDENTIALS" | "EXPIRED" | "RATE_LIMITED";
      retryAfterSeconds?: number;
    };
```

`continuation.ref` represents an internal reference in the example; in real applications, session cookies or tokens are typically conveyed via appropriate headers/cookies/redirects rather than embedded arbitrarily in JSON. `flowId` is a reference ID to server-controlled flow state, **not proof of authentication**. Passwords, OTPs, private keys, and recovery codes must never appear in the output.

```mermaid
flowchart TD
    A[Receive request and evidence] --> B[Check bindings and risk]
    B --> C{Authentication requirements met?}
    C -- Not yet, can continue --> D[Challenge: MFA / passkey / step-up]
    D --> E[Verify next step]
    E --> B
    C -- Invalid / expired --> F[Rejected or Throttled]
    C -- Sufficient --> G[Build Authentication Context]
    G --> H[Issue session, token, or assertion]
    H --> I[Authenticated]
```

The critical control point lies **before issuance**: all required factors must be verified, and the challenge must be unexpired and bound to the right flow, right subject, and right requester. A flow authenticated at a low level may still need *step-up authentication* when performing a sensitive operation.

## 3. Components of a Successful Authentication Result

### 3.1. Principal: The Authenticated Subject

*Principal* is the representation the system trusts as authenticated. Commonly needed fields are:

- **`subject` (`sub`)**: a stable identifier within the issuer's scope; display names or emails should not be used as unique keys.
- **`issuer` (`iss`)**: the party responsible for authenticating or issuing the assertion/token. The `(issuer, subject)` pair is typically required when linking multiple IdPs.
- **Tenant or realm context**: needed in multi-tenant or multi-realm systems; must verify membership in the expected context.
- **Subject type**: user, service account, workload, or device, depending on the system.

`user@example.test` can change emails or appear across two different IdPs. Therefore, automatically merging two accounts based solely on email address can lead to identity hijacking. *Account linking* requires a proper verification and consent workflow, never assuming two matching emails represent the same subject.

### 3.2. Authentication Context: What Assurance Level Did the Evidence Reach?

The flow output should retain information to support subsequent security decisions, such as:

| Attribute | Question It Answers | Example |
| --- | --- | --- |
| `authenticatedAt` / `auth_time` | Did the user authenticate recently or long ago? | `2026-11-22T04:00:00Z` |
| Authentication methods / `amr` | Which methods were actually used? | `pwd`, `otp`, `hwk` depending on IdP and applicable standard |
| Assurance context / `acr` | Which policy or assurance class was met? | Value agreed upon by the IdP and relying party |
| Session / device / risk context | Are additional checks needed before a sensitive operation? | New session, different device, significant change |
| `issuer`, `audience`, expiration | Who is permitted to trust this evidence, and for how long? | Designated client or API |

In OpenID Connect (OIDC), `amr` and `acr` are claims with distinct meanings: `amr` describes **methods used**, while `acr` describes the **assurance class/context**. Do not assume an arbitrary `amr` value always equates to a fixed assurance level. MFA via SMS or OTP also does not provide the same phishing resistance as origin-bound authentication like WebAuthn/passkeys.

An often-overlooked detail: **recent authentication** and **strong authentication** are two orthogonal dimensions. A newly created session using one weak factor may be insufficient to change a bank account; a session that used strong MFA long ago may require re-authentication.

### 3.3. Continuation Mechanisms for Reusing the Result

After authentication, an application needs a way for subsequent requests to recognize the authenticated state. That mechanism may be a random session ID, a signed token, or an assertion sent to a trusted party. This mechanism has its own scope and lifetime; it is **not a password**, nor a guarantee that every subsequent request has permission to execute.

## 4. Common Output Formats

| Mechanism / Artifact | Primary Recipient | Purpose and Usage Conditions |
| --- | --- | --- |
| **Session ID + cookie** | Session-managing backend for browsers | Cookie holds an unpredictable session ID; server looks up state, lifecycle, and authentication context |
| **Access token** | Resource server / API | Lets the API evaluate access within `aud`, `scope`, expiration, and policy; may not describe an end user |
| **ID token (OIDC)** | OIDC client / relying party | Conveys identity confirmation and authentication event details to the right client (`aud`); do not use in place of an access token for APIs |
| **Refresh token** | Authorized client and token endpoint | Obtains new access tokens per policy; not appropriate evidence to send directly to a resource server |
| **SAML assertion** | Designated Service Provider | Transfers identity claims and usage conditions in SSO; must verify signature, issuer, recipient/audience, and expiration |
| **Identity from mTLS / certificate** | Connection verifier, gateway, or backend | Verifies certificate, private-key possession, and maps identity to a trusted principal |

**Distinguishing input evidence from outputs:** WebAuthn/passkeys produce a signed *authentication assertion* for the relying party to verify challenge and origin. That assertion is **evidence during authentication**; after verifying it, the application still typically creates its own session or token. Similarly, OTPs and passwords are verification inputs and should not be copied into tokens or sessions.

### 4.1. Example: Login Session via Cookie

Suppose a user completes password and TOTP on a web app. The server generates a new session ID using a cryptographic random generator, stores the mapping session → principal + authentication context, and returns:

```http
HTTP/1.1 302 Found
Set-Cookie: __Host-session=<opaque-session-id>; Path=/; Secure; HttpOnly; SameSite=Lax
Location: /app
Cache-Control: no-store
```

These attributes have specific meanings:

- `Secure`: only send the cookie over HTTPS connections.
- `HttpOnly`: page JavaScript cannot directly read the cookie, helping limit certain consequences of XSS.
- `SameSite`: helps reduce certain CSRF risks; choose `Lax` or `Strict` per actual flow, and apply additional CSRF protections when needed.
- `__Host-` prefix: supporting browsers require `Secure`, `Path=/`, and no `Domain`; helps restrict cookie scope.

The server must **rotate the session ID upon login or authentication step-up** to prevent session fixation; enforce idle and absolute timeouts, and support revocation on logout or anomaly detection. The cookie carries only a secret reference; data proving MFA completion is verified and stored where the server controls it. `SameSite` and `HttpOnly` do not replace XSS/CSRF defenses or backend authorization checks.

### 4.2. Example: OIDC and Token Types

In the OIDC Authorization Code Flow with PKCE:

1. The application redirects the user to the Authorization Server/IdP with required transaction-binding parameters such as `state`, `nonce` (when using OIDC appropriately), and `code_challenge`.
2. The IdP authenticates the user using a password, MFA, or passkey per policy.
3. The IdP returns a short-lived **authorization code** to the registered redirect URI. This code is **not yet** an access token or final login proof the application should trust immediately.
4. The client exchanges the code at the token endpoint, proving PKCE with `code_verifier`, and receives `id_token`, `access_token`, and potentially `refresh_token` depending on grant/policy.
5. The client validates the ID token per OIDC rules (signature, `iss`, `aud`, `exp`, `nonce` where applicable, etc.); the API validates the access token per the contract between Authorization Server and Resource Server.

Illustrative payload of a **decoded ID token** (untrusted until the token is verified):

```json
{
  "iss": "https://id.example.test",
  "sub": "usr_7f31c",
  "aud": "client-web-123",
  "iat": 1795320000,
  "exp": 1795320300,
  "auth_time": 1795319900,
  "amr": ["pwd", "otp"],
  "acr": "urn:example:assurance:mfa",
  "nonce": "random-request-bound-value"
}
```

This is **sample data**, not a signed token or globally standardized `acr` value. Never trust a JSON string, decoded JWT, or sender-asserted `alg` header without verifying the signature, allowed algorithms, trusted issuer key, and all contextual bindings. **JWT is only a format**: an access token can be a JWT or an opaque token; whether an API accepts it depends on verification and the API's policy.

Note two trust boundaries: **ID tokens are for the client** to confirm the login event, whereas **access tokens are for the API** with a designated audience. Clients should not infer user identity solely from an arbitrary access token; APIs should not accept ID tokens in place of access tokens. `scope` and granted permissions help the recipient **authorize access**, not replace authentication.

### 4.3. Example: Service Authentication with Certificates

In a service-to-service connection using mTLS, the endpoint can verify the certificate chain, validity, key usage/purpose, allowed identifier names, and proof that the peer holds the private key during the TLS handshake. The result can be mapped to `service:payments-worker` in the gateway's trust context. The backend may then issue a short-lived token bound to the service identity or use the verified identity directly within the connection.

Crucially, **a valid certificate does not mean permission to call every API**. Identity mapping and permission policies must be checked separately. If a proxy/gateway forwards identity, the backend needs a mechanism guaranteeing identity headers cannot be forged directly by external clients.

## 5. What Does a Complete Flow Produce?

Consider an account management app with a policy: password + TOTP to log in, and recent authentication required to change the recovery email.

| Milestone in Flow | What Has Been Verified | Correct Result | Why? |
| --- | --- | --- | --- |
| Entering email | No proof of account control yet | Continue flow; neutral UI | Email is a claimed identifier, not authentication |
| Correct password | One factor satisfied | `challenge` requiring TOTP | Policy requires full MFA before login |
| Valid, unexpired TOTP | Both factors satisfied per policy | `authenticated` + new session + `auth_time`/methods | Authenticated session may begin |
| Calling profile read API | Valid session/token at API | Corresponding principal and authorization decision | API must check both authentication and permission |
| Requesting recovery email change hours later | Session exists, but authentication may be stale | `challenge` for re-authentication / step-up | Protects sensitive operations via *freshness* |
| Submitting wrong OTP repeatedly | Additional challenge incomplete | `rejected` or `throttled`, with audit event | Prevents code guessing and flow abuse |

This clearly separates **authentication result at login time** from **conditions needed to authorize individual operations**. An already logged-in subject may still lack administrative permissions or fail to meet a re-authentication requirement.

### What Changes When Using a Passkey?

With WebAuthn/passkeys, the server generates a random challenge bound to the flow, relying party, and expiration. The authenticator signs relevant data with a private key that does not leave the device/key manager. The server verifies the challenge, `origin`, RP ID, and signature against the registered public key, along with relevant WebAuthn flags/policies. Only then does the server issue a session/token.

Passkeys bind to the origin and offer stronger phishing resistance than OTP codes that can be relayed to fake sites. Yet **passkeys do not automatically decide access permissions**, and the system still must manage sessions, lost devices, enrolling new methods, and secure account recovery.

### What About Identity Linking or Account Recovery?

When a user logs in via another IdP, the IdP's authentication result must map to the internal account through a **verified link**. Matching email alone is insufficient to attach accounts automatically. Verify the issuer, subject, linking conditions, and appropriate control over the existing account.

During account recovery, a reset email or recovery code only opens a **bounded recovery flow**. Accessing a reset link should not be treated as equivalent to a full session with every privilege. After recovery or changing authentication factors, the system should evaluate revoking/rotating existing sessions and tokens, sending security notifications, and requiring re-login based on risk. Recovery codes must be single-use or policy-verified secrets with attempt limits and appropriate expiration.

## 6. Authentication and Authorization: Two Different Outcomes

**Authentication** confirms that a principal passed an accepted authentication process. **Authorization** decides whether that principal is allowed to perform an action on a specific resource. Authentication output is a key input to authorization, but cannot replace the authorization outcome.

```mermaid
flowchart LR
    A[Credential / Assertion] --> B[Authentication]
    B --> C[Principal + Auth Context]
    C --> D[Authorization]
    E[Resource + action + policy] --> D
    D --> F{Allowed?}
    F -->|Yes| G[Execute request]
    F -->|No| H[Deny]
```

For example, `sub=usr_7f31c` with a valid session may view their own data, yet must not be allowed to delete other users. For HTTP APIs, `401 Unauthorized` is commonly used when authentication is missing/invalid (the status name is slightly misleading), while `403 Forbidden` is commonly used when the subject is recognized but not permitted. Some systems intentionally hide resource existence, so exact status codes still depend on security requirements and the API contract.

Systems must also avoid treating a `role=admin` claim inside an arbitrary token as fact without verifying issuer, signature, audience, expiration, and whether the claim aligns with policy at the resource server. Permission data can change while a token has not yet expired; hence expiration, revocation mechanisms, and appropriate permission checks must be designed.

## 7. Trust Boundaries and Pitfalls to Avoid

Authentication output has value because **the recipient has grounds to trust that result**. Crossing browsers, IdPs, reverse proxies, or APIs introduces a new trust boundary at every interface.

| Boundary | What to Verify Before Trusting | Risk If Omitted |
| --- | --- | --- |
| Browser → Authentication Server | Credential/challenge, CSRF, rate limit, flow state, `origin` for WebAuthn | Phishing, replay, brute force, login CSRF |
| IdP → OIDC client | `state`, PKCE, ID token `iss`/`aud`/`exp`/`nonce` per context, redirect URI | Code/token injection, issuer confusion, replay |
| Client → Resource Server | Audience, signature/introspection, expiration, scope, binding if present, permission policy | Token misuse, unauthorized access |
| Gateway → Backend | Source of identity headers, channel authentication, and proxy policy | Principal spoofing via headers |
| Session store → Application | Active session validity, session rotation, device/step-up per policy | Session fixation, hijacking, post-revocation use |

Key principles:

1. **Replay protection:** challenges/nonces must be random, time-bounded, and transaction-bound; authorization codes, OTPs, recovery codes, or assertions must follow single-use rules when required by the protocol. Stolen bearer tokens can be replayed until expiration or revocation; when appropriate, use sender-constrained tokens (such as DPoP or mTLS) to reduce risk.
2. **Phishing resistance:** prefer origin-bound methods such as passkeys/WebAuthn when possible; do not treat SMS OTP or TOTP as phishing-resistant simply because they add an extra factor.
3. **Secret protection:** never place passwords, OTPs, private keys, recovery codes, session IDs, or tokens in logs, URLs, error messages, or analytics tools; log event reference IDs and minimal metadata instead.
4. **Login abuse limiting:** multi-signal rate limiting, MFA/reset attempt limits, credential stuffing monitoring; avoid permanently locking out accounts merely because an adversary sends repeated wrong logins.
5. **Lifecycle control:** bound TTLs, rotate sessions after authentication level changes, revoke when needed, re-authenticate before sensitive actions, and synchronize logout state per architectural characteristics.
6. **No account enumeration:** login and recovery responses should limit inferring whether an email/account exists. Detailed investigative data belongs in secure audit channels.

`Authenticated` is a conclusion **bounded in time and scope**. A structurally valid session or token may still have to be rejected due to revocation, wrong audience, missing permissions, device risk, or step-up policies.

## 8. Observable Outputs and Operational Outputs

Developers must separate two layers:

- **Outputs for the consumer:** success/continue/failure status; cookies, tokens, or assertions and minimal required UI info.
- **Internal side effects:** recording the session, updating authentication timestamp, anti-abuse counters, audit events, notification policies, or token revocation. This data does not necessarily return to the browser or client.

A secure audit event might record: `eventType=authentication.succeeded`, internal principal ID, completed methods, timestamp, assurance level, IP processed per retention policy, and correlation ID. There is no need to store passwords, WebAuthn signatures, OTPs, or full tokens. Auditing helps detect abuse and investigate incidents, but **an audit event is not authentication evidence that replaces a session**.

If a flow fails, you can return a user message like "Unable to sign in with the provided credentials" alongside a correlation ID, while the internal system distinguishes causes for operations. Clients should not infer authentication state from message text; they must rely on the API contract and authoritative server results.

## 9. Criteria for Reviewing an Authentication Output Design

When reviewing a new flow, check from **identification** through **result consumption**:

| Review Question | Sign of Sound Design |
| --- | --- |
| Who is the subject and who authenticated them? | Principal has a stable identifier, clear issuer/tenant; not based solely on email |
| Were all required factors completed? | `challenge` state does not grant a full session; result is issued only once authentication finishes |
| Can evidence be reused or substituted? | Challenge/code/nonce is flow-bound, time-limited, and consumed/verified per protocol |
| Is the recipient the intended target of the token/assertion? | Checks issuer, audience, expiration, signature, and protocol bindings |
| Are login and access permissions separated? | API checks authorization against actual resources and actions |
| Can MFA be bypassed via a side path? | Reset, linking, enrollment, and recovery flows enforce sufficiently strong policies |
| What if a session/token is leaked? | Appropriate TTL, storage protection, revocation/rotation, abuse detection, and step-up |
| What gets logged or returned to the browser? | No sensitive secrets; safe errors; audit sufficient for investigation |

Scenarios requiring dedicated testing include: right password but wrong TOTP; replaying a consumed WebAuthn challenge; changing token `aud` or `iss`; expired OIDC code or wrong PKCE; reusing a pre-login session ID after login; linking two accounts solely on matching email; and requesting sensitive operations from an overly stale session. Every test must have a clear **expected outcome** for both authentication state and access permissions.

## 10. Takeaways

An authentication flow only completes when the system has sufficient evidence, determines a trustworthy **principal** and **authentication context**, and provides an appropriate continuation mechanism such as a session, token, or assertion. If conditions are not yet met, the right output is a **challenge** or **rejection**, never a "temporary login" session with full privileges.

When implementing, always ask: *who authenticated, by what method, when, for whom to trust, valid for how long, and what will the recipient check?* Thoroughly answering these questions enables designing flows resilient against phishing, replay, login abuse, identity linking flaws, and account recovery bypasses.
