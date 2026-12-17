# Do Not Use One Token for Every API or Every Environment

An access token is a credential carrying access permissions within a specific context. A token issued for the Calendar API should not be used to call the Billing API; likewise, a token intended for a staging environment must not be accepted in production. Restricting tokens by target resource, client, subject, scope, and environment reduces the blast radius when a token is leaked or a service is misconfigured.

In OAuth 2.0, the authorization server issues tokens according to defined grants and policies. The client sends the access token to a resource server; the resource server verifies the token and enforces permissions on the API and specific resources. OpenID Connect (OIDC) adds identity authentication for the client, yet an ID token does not replace an access token when calling APIs. This lesson focuses on binding access tokens to the exact API and environment in web, mobile, and service applications.

## Why Should One Token Not Be Reused Everywhere?

Suppose a platform has the following APIs:

- `profile-api`: reads user profiles.
- `calendar-api`: reads and updates calendar events.
- `billing-api`: views invoices and payment information.

If the authorization server issues a broadly scoped access token and all APIs accept it, leaking the token from one component can open access to multiple services. A configuration flaw at one API can also expose data beyond the client's original purpose. This risk stems from overly broad tokens and resource servers failing to verify the intended recipient.

Binding tokens per resource server establishes clear boundaries:

1. **Audience restriction:** the token is intended solely for the designated API or resource server.
2. **Scope restriction:** the token carries only operations needed at that API.
3. **Subject and client restriction:** the token binds to the user or workload, along with the authorized client.
4. **Environment restriction:** tokens for development, test, staging, and production belong to isolated trust domains.
5. **Time restriction:** the token has an appropriate lifetime, shortening the usable window if the credential is compromised.

These boundaries complement one another. A narrow scope does not compensate for a wrong audience; a correct audience does not compensate for overly broad scopes or missing permission checks on specific resources.

## Audience Identifies Who the Token Is For

Audience (`aud`) indicates which resource server is permitted to receive the token per the agreed token profile. With JWT access tokens, the `aud` claim typically contains one or more resource identifiers. With opaque tokens, audience information may be returned via introspection. Representation and matching rules must follow the contract between the authorization server and resource server.

Illustrative example of two separate access tokens:

```json
{
  "iss": "https://identity.example.com/",
  "sub": "user-4821",
  "aud": "https://api.example.com/calendar",
  "scope": "calendar.events.read",
  "exp": 1796400900
}
```

```json
{
  "iss": "https://identity.example.com/",
  "sub": "user-4821",
  "aud": "https://api.example.com/billing",
  "scope": "billing.invoices.read",
  "exp": 1796400900
}
```

The two payloads above illustrate the concept, not real tokens. The first token is intended for the Calendar API with the read-events scope; the second is intended for the Billing API with the read-invoices scope. A client may need both permissions, yet the authorization server should issue appropriate tokens per resource instead of creating a generic token and leaving every API to guess.

The resource server must verify that the token's `aud` matches the current resource server identifier per exact profile rules. If the Calendar API receives a token whose audience is solely for the Billing API, the Calendar API must reject it. A token must not be accepted merely because its signature is valid or a scope has a similar name.

Some formats and profiles allow `aud` to hold multiple values. However, putting multiple APIs into one audience increases the number of places where the token can be used. Use multiple audiences only when architecture and contract genuinely require it, all resource servers share compatible policies, and risks are evaluated. By default, restrict tokens to the exact resource being called.

## Scope Does Not Replace Audience

Scope describes the types of actions the client is allowed to request or has been granted. Audience identifies where the token is used. The two fields answer two different questions:

| Component | Question | Example |
|---|---|---|
| Audience | Which API is the token sent to? | `https://api.example.com/calendar` |
| Scope | What is the client allowed to do at that API? | `calendar.events.read` |
| Subject/client | Who or which workload is represented in the request? | `sub=user-4821`, `client_id=calendar-mobile` |
| Lifetime | During which window is the token valid? | `exp` or `expires_in` per contract |

One should not use scope to guess audience. Two APIs may both use the scope name `read`, yet reading permissions at each API have different semantics and data. Conversely, a correct audience does not mean the token is permitted to perform every operation on that API. The resource server must verify the token, scope, subject/client, and permissions on the specific object.

For example, a token intended for the Calendar API with scope `calendar.events.read` still does not automatically let a user read another organization's calendar. The API must check the relationship between the subject and the requested calendar, workspace, or tenant. Skipping object-level checks can expose the system to Broken Object Level Authorization (BOLA), commonly known as IDOR.

## Requesting Tokens for the Right Resource

Clients need to state the target resource clearly in the manner supported by the authorization server. A standard mechanism is Resource Indicators for OAuth 2.0 (RFC 8707), where the client can send the `resource` parameter to specify the resource for which the access token is needed. The authorization server decides whether to accept that resource and may constrain scopes and audience per client registration, consent, and policies.

Illustrative example of an authorization request:

```text
GET https://identity.example.com/authorize?
    response_type=code&
    client_id=work-app&
    redirect_uri=https%3A%2F%2Fapp.example.com%2Fcallback&
    scope=openid%20calendar.events.read&
    resource=https%3A%2F%2Fapi.example.com%2Fcalendar&
    state=<random-state>&
    code_challenge=<pkce-challenge>&
    code_challenge_method=S256
```

The `resource` parameter is an example per RFC 8707; not every authorization server supports it or uses the same policy. Clients must check the issuer's metadata and documentation. If resource indicators are unsupported, the client must use the resource configuration mechanism published by the provider; do not add unsupported parameters or assume the server will bind the audience as desired.

For token requests, how the resource is specified also depends on the grant and authorization server support. Clients should use a registered and trusted resource identifier rather than taking arbitrary URLs from user input. The authorization server must check that the client is allowed to request a token for that resource, then issue a token with the appropriate audience and permissions.

## Each Environment Is a Separate Trust Domain

Development, test, staging, and production environments have different data, users, keys, clients, and operational goals. Sharing tokens or trust configurations across environments can let test tokens access real data, or leak production credentials through test pipelines.

For example, a system might isolate environments as follows:

| Environment | Authorization server / issuer | Resource server | Clients and data |
|---|---|---|---|
| Development | Dedicated dev issuer | Dev API | Test client ID and test data |
| Staging | Dedicated staging issuer or tenant | Staging API | Staging client ID, callback, and data |
| Production | Strictly controlled production issuer | Production API | Production client ID, callback, and real data |

The domains above are illustrative. The core principle is that each environment must have independently managed trust configuration. A production API should not trust dev or staging issuers; a production issuer should not issue tokens with a staging API audience unless there is an explicitly approved integration case.

Configurations that must be separated include:

- Issuer, tenant, or authorization server; the resource server must verify the exact issuer for its environment.
- Client registration, `client_id`, redirect URI, client authentication, and corresponding secrets/keys.
- Audience/resource identifiers and granted scopes for each API in each environment.
- Signing keys, JWKS, certificates, DPoP keys, or mutual TLS; do not share secret keys across environments without an evaluated trust design.
- Tokens, refresh tokens, consent, and user sessions; do not copy production credentials into test environments.
- Discovery, token, revocation, and introspection endpoints; prevent staging configuration from mistakenly pointing to production or vice versa.

Separation is not merely using different hostnames. The resource server must verify issuer, audience, and keys against its own environment's configuration. If a staging API accepts a production token, or a production API accepts a staging token, the environment boundary has been broken.

## Do Not Arbitrarily Forward Tokens to Other APIs

In microservices architectures, a service may receive a request from a client and need to call a downstream service. A common mistake is forwarding the raw incoming access token to every downstream service. This is only appropriate when the token was actually issued for the next receiving resource server and the contract permits forwarding. If the token's audience is the API gateway or service A, service B should not accept that token merely because service A already verified it.

There are three common design approaches:

1. **Separate token per API:** the client obtains an access token with the right audience for each resource server it needs to call. This is a simple option when the client can interact directly with the authorization server.
2. **Backend obtains tokens on behalf of workload or user:** the backend authenticates with the authorization server using an appropriate grant and obtains a token with the downstream service's audience. Ensure delegation semantics and granted permissions remain clear.
3. **Token exchange:** if the authorization server supports OAuth 2.0 Token Exchange (RFC 8693), the service can exchange an incoming token for a new token with a restricted audience and permissions for the downstream service. Token exchange must obey the authorization server's trust and delegation policies.

Token exchange is not automatically available in every OAuth server. Never forge new tokens or modify the `aud` claim of an old token yourself. The resource server must verify tokens issued by a trusted issuer, and the new token must accurately reflect the subject, actor, audience, scope, and delegation chain per contract.

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Service A
    participant AS as Authorization server
    participant B as Service B
    C->>A: Request + token with aud=A
    A->>A: Verify token for A
    A->>AS: Token exchange (if supported)
    AS-->>A: New token with aud=B and limited scopes
    A->>B: Request + token with aud=B
    B->>B: Verify token intended for B
    B-->>A: Result
    A-->>C: Appropriate result
```

The diagram illustrates policy-governed token exchange. If the authorization server does not support or permit delegation, the service needs to use a purpose-built service-to-service authentication mechanism; do not forward tokens with the wrong audience.

## What Must the Resource Server Verify?

Before processing a request, the resource server needs to perform steps per the token profile and issuer contract:

1. Verify the token was issued by a trusted issuer of the current environment.
2. Verify the audience matches the resource server or API receiving the request.
3. Verify token expiration and status; for JWTs, verify signature and claims per profile; for opaque tokens, use introspection or an agreed mechanism.
4. Check required scopes for the endpoint and action.
5. Check whether the subject, client, or workload has permissions on the requested object, tenant, and workspace.
6. Apply additional policies such as account status, risk level, token holder binding, and rate limits if appropriate.

If a token is invalid, expired, or has the wrong audience, the API typically returns `401 Unauthorized` with an appropriate challenge. If the token is valid yet lacks scopes or object permissions, the API typically returns `403 Forbidden`. Responses should not expose tokens or internal details of the verification workflow.

## Example: Task Management App Calling Multiple APIs

Lan uses a web application to manage tasks. The application needs to read profiles, read calendar events, and view invoices. Three APIs sit on three separate resource servers.

1. The application requests required permissions per resource, or uses a mechanism supported by the authorization server to obtain appropriate tokens for each audience.
2. The authorization server issues a profile token with the Profile API audience and scope `profile.read`.
3. The application receives a calendar token with the Calendar API audience and scope `calendar.events.read`.
4. When the billing feature needs to view invoices, the application obtains another token with the Billing API audience and scope `billing.invoices.read` per consent/policy.
5. Each API accepts only tokens intended for itself, verifies issuer and expiration, checks scope, and then checks whether Lan has permissions on the specific profile, calendar, or invoice.
6. When deploying to staging, the application uses staging client registration, issuer, tokens, and APIs. Production APIs trust only the configured production issuer and audience.

If the calendar token is leaked, it must not open access to viewing invoices. If a staging token is leaked, it must not access production data. These boundaries contain incident blast radius and reduce risks from misconfiguration.

## Design Principles

- Issue tokens for the exact resource server and audience; avoid shared tokens across multiple APIs without a clear architectural justification.
- Grant minimal scopes per API; do not use broad scopes to replace object-level permission checks.
- Separate issuers, clients, keys, redirect URIs, audiences, and data across dev, test, staging, and production.
- Resource servers must verify issuer, audience, expiration, status, scope, and resource permissions before processing requests.
- Do not forward tokens to another service if the audience is not intended for that service; use separate tokens or token exchange when supported and permitted.
- Do not alter claims or self-issue tokens to change audience; only a trusted authorization server issues tokens.
- Keep token lifetimes reasonable, protect refresh tokens, and maintain revocation workflows when credentials are compromised.
- Log authentication/authorization decisions at a level sufficient for investigation without logging token values or secrets.

These principles apply to web apps, SPAs, mobile apps, API gateways, and microservices. Implementation technologies may differ, yet audience, scope, and environment boundaries must be enforced at the resource server and in the authorization server's trust configuration.

## Self-Check

1. How do audience and scope answer two different questions?
2. Why must the Calendar API reject a token whose audience is solely for the Billing API, even if the token signature is valid?
3. Why should a staging token never be accepted in production?
4. When Service A needs to call Service B yet the incoming token has audience A, what safe design options exist?
5. Does token exchange allow a service to modify `aud` on an old token itself? Explain.

Learners master this lesson when they can design tokens tailored to the right API and environment, explain how audience differs from scope, and describe safe ways to handle a service calling downstream services.
