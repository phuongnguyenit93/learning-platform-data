# Static Registration and Dynamic Client Registration

Before an application begins using OAuth 2.0 or OpenID Connect (OIDC), the authorization server needs to know which client the application is and which configurations it is permitted to use. The process of declaring the application's identity along with its configuration is called **client registration**. The result typically includes a `client_id`, accepted redirect addresses, allowed flow types, how the client authenticates at the token endpoint, and related metadata.

There are two common ways to organize this. With **static client registration**, an administrator or trusted provisioning workflow creates the client configuration before the application uses it. With **dynamic client registration**, a client or automated system sends metadata to a registration endpoint to request creating a new configuration. Dynamic registration helps automate onboarding, but it does not automatically prove that the software sending the request is trustworthy. The authorization server still needs to decide who is allowed to register, which metadata is accepted, and how much permission the new client is granted.

In the SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC module, client registration is the step of managing application identity at the protocol level. It relates to OAuth authorization and OIDC authentication, yet **is not the user login step**. Obtaining a `client_id` also does not mean the user has consented or the application has been granted permission to read business data.

## What Does Client Registration Solve?

A client is an application requesting the authorization server to perform an OAuth/OIDC flow. For example, a web application wants users to sign in via an OpenID Provider and then call a calendar API. Before accepting requests, the provider needs to determine:

- Which application is sending the request (`client_id`)?
- Which address is the browser permitted to return to after the user authenticates (`redirect_uri`)?
- Which grant types and response types is the client allowed to use?
- Is the client public or confidential, and how does it authenticate with the token endpoint?
- Which scopes, signing algorithms, public keys, metadata addresses, or OIDC features are configured?

Client registration creates a configuration record so the authorization server enforces those rules consistently. The record may be managed via an administrative UI, internal API, provisioning system, or standardized registration endpoint.

Several terms to distinguish:

| Term | Meaning |
| --- | --- |
| `client_id` | Client identifier issued by the authorization server. This value is typically sent in authorization requests and is not a password. |
| `client_secret` | Secret used by a confidential client to authenticate with the authorization server per the registered method. Not every client has a secret. |
| Client metadata | Attributes describing the client, such as redirect URIs, display name, grant types, response types, scopes, authentication method, and keys. |
| Registration endpoint | Endpoint receiving requests to dynamically create client configurations. |
| Initial access token | Token used to control access to the registration endpoint when required by the server. |
| Registration access token | Token protecting permission to read/update/delete a client record via the client configuration endpoint if the server supports RFC 7592 management. |
| Software statement | A metadata assertion about the software, typically a JWT signed by the software publisher and trusted by the authorization server. |

`client_id` can appear in URLs or logs because it is a public identifier, though unnecessary logging of sensitive metadata should still be avoided. `client_secret`, private keys, and registration access tokens are authentication credentials; they must be protected as secrets.

## Static Client Registration

In static registration, a trusted person or system declares the application before the application sends OAuth/OIDC requests. For example, the operations team creates a client for an internal portal in the identity provider's admin console, declares the production callback URL, selects Authorization Code, configures PKCE, and sets the token endpoint authentication method.

The process typically has these steps:

1. The application owner supplies information about purpose, environment, domain, redirect URIs, client type, and APIs to be accessed.
2. An administrator or provisioning pipeline verifies the owner, deployment environment, and declared URLs.
3. The authorization server creates the client record, issues a `client_id`, and, if it is a confidential client needing a secret, issues authentication credentials or configures keys.
4. The application owner receives the configuration over a protected channel, stores the secret/key in an appropriate secret vault, and configures the application.
5. When changing redirect URIs, keys, grant types, or environments, the application owner submits an update request per governance procedures.

Static registration suits situations where the number of clients can be managed in advance, owners are known, and explicit approval is needed. It is commonly useful for first-party applications, internal systems, contractual partner integrations, or environments with change control processes. Administrators can inspect each client and precisely limit enabled features.

The trade-off is that creating and updating configurations can be time-consuming. If there are thousands of tenants, test environments, or partners needing self-service onboarding, manual processes can become a bottleneck. Static registration can be automated via pipelines or internal admin APIs; automating administrative actions does not necessarily turn that process into standard Dynamic Client Registration.

## Dynamic Client Registration

The Dynamic Client Registration Protocol is described in RFC 7591. A client sends metadata to the authorization server's registration endpoint. If the request is accepted, the server creates a record and returns `client_id` along with accepted or adjusted metadata. Managing client configuration after registration is described separately in RFC 7592; support for this management API depends on the system.

A general flow may proceed as follows:

```mermaid
sequenceDiagram
    participant App as Application / onboarding system
    participant Reg as Registration endpoint
    participant Store as Client configuration store
    participant Auth as Authorization endpoint
    App->>Reg: POST metadata (+ initial access token if required)
    Reg->>Reg: Verify registration permission and validate metadata
    Reg->>Store: Create client record per policy
    Store-->>Reg: client_id and saved configuration
    Reg-->>App: client_id, metadata, credentials if any
    App->>Auth: OAuth/OIDC request with client_id
    Auth->>Store: Look up and validate client configuration
```

Detailed steps:

1. **Discover the registration endpoint.** The client or onboarding system identifies the authorization server's endpoint via trusted configuration or metadata discovery. Do not take the endpoint address from unverified sources.
2. **Prepare metadata.** The client declares required attributes such as `redirect_uris`, `grant_types`, `response_types`, `token_endpoint_auth_method`, and application name. With OIDC, additional metadata for authentication and logout can be declared.
3. **Obtain permission to register.** The authorization server applies policy: whether the endpoint is open to every client or requires an initial access token, software statement, administrator account, trusted publisher list, or another authorization mechanism.
4. **Validate and create the record.** The server authenticates registration permission, validates metadata syntax and policy, restricts allowed values, and then creates the client. The server may reject certain attributes, change defaults, or accept only a subset of metadata.
5. **Receive the result.** The client receives `client_id` and response metadata. If the client is confidential and the server issues a secret, the secret is typically returned only at creation time; the client must store it safely. If client management under RFC 7592 is available, the response may include a registration access token and registration client URI for managing configuration.
6. **Use the registered client.** The application uses `client_id` and the accepted configuration in OAuth/OIDC requests. Every request must still obey the registered redirect URIs, grant types, authentication method, PKCE, and scope policies.

Dynamic registration can be protected or allow open registration. RFC 7591 does not mean every registration endpoint must be open to the Internet. In many systems, only a set of clients issued a valid initial access token or software statement can create records. If open registration is allowed, the server must strictly control abuse, record counts, domains, metadata, and consumed resources.

## Common OAuth Client Metadata

Metadata describes the configuration the authorization server needs to know. Not every field is mandatory in every implementation; specific requirements depend on the standard used and server policy.

| Metadata | Purpose and notes |
| --- | --- |
| `redirect_uris` | List of permitted callback URIs. The server must match against the URI in the authorization request according to strict rules. |
| `grant_types` | Grant types the client is allowed to use, such as `authorization_code` or `client_credentials`. |
| `response_types` | Supported response types, such as `code` in the Authorization Code Flow. |
| `token_endpoint_auth_method` | How a confidential client authenticates at the token endpoint, such as `client_secret_basic`, `private_key_jwt`, or `tls_client_auth`; public clients typically use `none`. |
| `scope` | Scopes the client expects to request or is permitted to use per server policy. This is not user access approval. |
| `client_name`, `client_uri`, `logo_uri` | Application identification and display details. The server must handle external URLs and content safely. |
| `contacts` | Technical or administrative contact details for the client. |
| `jwks_uri` or `jwks` | Public key source used for mechanisms such as `private_key_jwt` or message signing/verification. Private keys must not be sent in metadata. |
| `software_id`, `software_version` | Software identifier and version per system conventions or applicable standard profiles. |

An illustrative registration request might look like this:

```http
POST /register HTTP/1.1
Host: id.example.org
Content-Type: application/json

{
  "client_name": "Calendar Web",
  "redirect_uris": [
    "https://calendar.example.com/oidc/callback"
  ],
  "grant_types": ["authorization_code"],
  "response_types": ["code"],
  "token_endpoint_auth_method": "client_secret_basic",
  "scope": "openid profile calendar.read"
}
```

This is a metadata example to explain structure, not a production configuration to copy verbatim. The server may apply defaults, reject scopes, require PKCE, or accept only certain authentication methods. For a web client with a backend, `client_secret_basic` may be suitable if the secret is stored and rotated securely. For an SPA or mobile app, do not assume a shared secret can be kept; these clients are typically public clients and require Authorization Code with PKCE.

The response might contain fields similar to the following:

```json
{
  "client_id": "c_7f3a_example",
  "client_id_issued_at": 1790000000,
  "client_name": "Calendar Web",
  "redirect_uris": [
    "https://calendar.example.com/oidc/callback"
  ],
  "grant_types": ["authorization_code"],
  "response_types": ["code"],
  "token_endpoint_auth_method": "client_secret_basic"
}
```

If the server issues a `client_secret`, the response may also contain `client_secret` and `client_secret_expires_at`. The example above intentionally omits the secret. Avoid saving full responses into logs or analytics systems if the response contains authentication credentials.

## Additional Metadata for OpenID Connect

OIDC uses OAuth client registration mechanisms and adds metadata to describe authentication behavior. Several common attributes:

| OIDC Metadata | Purpose |
| --- | --- |
| `application_type` | Application type, typically `web` or `native`; affects how certain URIs and client rules are handled. |
| `subject_type` | Requested subject identifier type, such as `public` or `pairwise`, depending on provider capabilities. |
| `sector_identifier_uri` | JSON document fetched by the provider to identify the domain group used when generating pairwise subject identifiers. The URL must be tightly controlled. |
| `id_token_signed_response_alg` | ID token signing algorithm supported or required by the client per provider policy. |
| `userinfo_signed_response_alg` | Signing algorithm for UserInfo responses if the implementation supports signed responses. |
| `request_uris` | URIs containing Request Objects that the client may reference, if this feature is used. |
| `post_logout_redirect_uris` | URIs permitted to receive redirects after completing logout per supported OIDC mechanisms. |
| `default_max_age`, `require_auth_time` | Policy on authentication freshness and requiring the `auth_time` claim. |
| `default_acr_values` | Default authentication levels or contexts requested by the client as agreed with the provider. |

OIDC metadata does not change the boundary between ID tokens and access tokens. `id_token_signed_response_alg` relates to how the provider signs ID tokens; it is not an API access permission. `post_logout_redirect_uris` only restricts where the provider redirects the browser after logout; it does not automatically sign out of all applications or instantaneously revoke all tokens.

## Client Registration by Application Type

Classifying public and confidential clients is based on the ability to keep secrets in the runtime environment, not merely on platform names.

| Client type | Registration and operational characteristics |
| --- | --- |
| **Web with backend** | The backend is typically a confidential client. Register exact HTTPS callbacks, enable Authorization Code + PKCE, and configure the token endpoint authentication method. Secrets or private keys are stored only in the backend/secret vault. |
| **SPA** | Typically a public client because code runs in the browser where users can inspect it. Register exact redirect URIs, use Authorization Code + PKCE, and do not embed a client secret. A BFF may be used to keep tokens server-side. |
| **Native mobile app** | A public client. Use the system browser and Authorization Code + PKCE. Declare redirect URIs following native app rules; prefer claimed HTTPS links when supported by the platform. For loopback redirects on desktop/native apps, some rules allow dynamic ports within the loopback scope; do not expand this exception into arbitrary wildcards. |
| **Service-to-service** | Typically a confidential client or workload identity. Register only suitable grant types such as `client_credentials`, narrow audience, and narrow scopes; protect keys/certificates or workload credentials. |

When registering a native client, do not treat a generic custom URI scheme as proof that a single application exclusively receives the callback. Another application can register a similar scheme on the device. Claimed HTTPS links and OS app-domain association mechanisms bind callbacks more reliably. For web apps, redirect URIs should exactly match registered values; avoid domain wildcards, path wildcards, or arbitrary user-supplied redirect URIs.

## Trust Controls and Securing the Registration Endpoint

Dynamic registration turns client-submitted metadata into configuration data that directly affects the security of OAuth/OIDC flows. The authorization server must treat incoming metadata as untrusted input until authenticated and validated against policy.

**Control who can register.** The registration endpoint can require an initial access token, a software statement, or an approved onboarding workflow. Initial access tokens must have appropriate scope and lifetime, be issued over trusted channels, and not be placed in public applications. If self-service registration is permitted, rate limiting, quotas, client limits per owner, contact verification mechanisms, and abuse handling workflows are required.

**Verify software statements.** A software statement is typically a JWT signed by the software publisher containing metadata or references to verified metadata. The authorization server must verify the signature using keys of a trusted publisher, issuer, audience, expiration, software identifier, and applicable policies. Do not accept a JWT merely because it is syntactically valid; explicitly define which publishers are trusted and which keys represent them. Software statements bind metadata to a recognized software source, but do not replace checking each redirect URI, grant type, and API permission.

**Validate redirect URIs.** Accept only schemes and domains appropriate for the client type; verify callbacks are under the application owner's control; normalize and match according to strict rules. Disallow redirect URIs pointing to open redirectors, lookalike spoofed domains, URLs containing unnecessary user information, or endpoints outside the approved scope. Secure redirect URI configuration is one of the most important controls to prevent authorization code and token theft.

**Validate metadata URLs and prevent SSRF.** Fields such as `logo_uri`, `client_uri`, `jwks_uri`, `sector_identifier_uri`, or `request_uris` may cause the server to fetch external resources. If the server fetches these URLs itself, restrict schemes, block loopback/private/link-local addresses and internal metadata endpoints, check DNS/IP after resolution, limit redirects, size, fetch timeout, and content types, and apply egress policies. Never feed arbitrary URLs from metadata into a fetch process with internal network privileges.

**Restrict allowed configurations.** The server should maintain allowlists for grant types, response types, token endpoint authentication methods, signing algorithms, and scopes. Do not enable legacy grant types or algorithms merely because a client requests them. For modern applications, prefer Authorization Code + PKCE; do not grant Implicit Flow or Resource Owner Password Credentials Grant unless there is a specifically evaluated compatibility rationale.

**Protect secrets and keys.** Client secrets are solely for confidential clients capable of keeping secrets. A public client does not become confidential just because the server issues a secret to it. When using `private_key_jwt` or mTLS, private keys/certificates must be protected and covered by rotation and revocation plans. Never send private keys in `jwks`; `jwks` or `jwks_uri` metadata publishes public keys only.

**Mitigate impact of malicious registrations.** Limit client counts, rate, metadata size, and storage resources; record audit logs of creator, timestamp, software identity, and configuration changes. Do not place secrets, private keys, initial access tokens, or registration access tokens in logs. Monitor sensitive changes such as adding redirect URIs, changing grant types, swapping keys, or adding scopes.

## Post-Registration Configuration Management

Client registration is a lifecycle, not a one-time operation. Applications may change domains, add environments, rotate keys, or be decommissioned. Metadata changes can alter security boundaries and therefore must be controlled as authorized configuration changes.

RFC 7592 describes the Client Management Protocol, in which a registration access token protects the client configuration management endpoint. If supported by the server, the client can use the registration client URI to read or update metadata and delete the record. The registration access token carries strong privileges over client configuration, so it must be stored as a high-value credential, scoped narrowly, rotated, or revoked if exposure is suspected. Do not confuse this token with an access token used to call business APIs.

In some systems, updates are performed solely by administrators or provisioning services; clients cannot modify metadata themselves. This is a valid policy choice. If an update API exists, the server must authenticate the caller's permissions and re-validate all metadata after every change, especially redirect URIs, keys, grant types, scopes, and authentication methods.

When decommissioning an application, disable or delete the client registration per operational procedures, revoke client credentials and associated registration access tokens, and handle issued refresh tokens/authorization grants per policy. Deleting a client record can block new requests, while the effect on already-issued access tokens still depends on how resource servers verify tokens and the system's revocation mechanisms.

## Client Registration Is Neither Consent Nor API Authorization

The following three steps serve different purposes and are often confused:

| Step | Question answered | Outcome |
| --- | --- | --- |
| **Client registration** | Which application is participating and what OAuth/OIDC configuration is it allowed to use? | `client_id`, metadata, credentials/authentication method, and client policy. |
| **User authentication** | Who is the user and under what policy have they authenticated? | Authentication result; with OIDC, the client can receive an ID token after verification. |
| **Authorization and consent** | What permissions is the client requesting, do the user/policy approve, and what actions does the API allow? | Authorization code/tokens and authorization decisions per scope, audience, and resource policy. |

For example, an application registered with the `calendar.read` scope does not mean every user has consented to let the application read their calendar. Scopes in metadata may only describe scopes the client expects to request or limits permitted by the server. When a user starts the Authorization Code Flow, the authorization server still handles authentication and consent according to policy. When an API receives an access token, the API must still verify the token, audience, scopes, and permissions on the specific data.

## Practical Scenario: Partner Application Onboarding

A platform provides an orders API for multiple partners. Each partner has its own web application and needs users to sign in via the platform's OpenID Provider.

With static registration, the operations team verifies the partner's legal entity and technical owner, approves the callback domain, creates a confidential client, issues a `client_id`, configures keys or a secret, and enables necessary scopes. When the partner changes domains, they submit an update request and the operations team approves it before the new configuration takes effect.

With protected dynamic registration, the platform issues an initial access token to the onboarding system after completing partner vetting. The system sends metadata, possibly accompanied by a software statement signed by the partner platform. The registration endpoint verifies registration authorization, checks the signature and issuer of the software statement, verifies callbacks belong to approved domains, permits only Authorization Code + PKCE and policy-approved scopes, and then creates the client. The partner receives `client_id` and credentials according to client type. If registration management is enabled, the registration access token is stored in a secret vault to update or revoke the configuration.

When a user signs in, the client uses the registered configuration to initiate the OIDC Authorization Code Flow. The user authenticates and consents to permissions per policy. The client verifies the ID token to establish identity, then uses an access token whose audience targets the orders API. The API checks the token and per-order access permissions. Registration, sign-in, and authorization work together without replacing one another.

## Common Design Mistakes

- **Opening the registration endpoint without controls.** Attackers can create massive numbers of clients, supply malicious metadata, or exhaust resources. Define the trust model clearly, authenticate registration requests, enforce quotas, and audit.
- **Treating `client_id` as a secret.** `client_id` is an identifier; do not use it in place of client authentication. Protect secrets, private keys, and registration access tokens.
- **Issuing a client secret to an SPA/mobile app and treating it as confidential.** Code running on user devices cannot keep shared secrets. Register them as public clients and use PKCE.
- **Accepting wildcard redirect URIs.** Overly broad callbacks open pathways to steal authorization codes or tokens. Use exact URIs and tightly bounded exception rules for native apps.
- **Trusting metadata or software statements without verification.** Metadata is untrusted input; JWTs must be verified for signature, issuer, audience, expiration, and publisher policy.
- **Letting the server fetch arbitrary metadata URLs.** Can create SSRF vulnerabilities. Control DNS, target IPs, redirects, schemes, sizes, and network access rights.
- **Treating scopes in registration as consent.** Client registration only configures what may be requested; the authorization server still processes consent and APIs still enforce permissions.
- **Not managing the client lifecycle.** Secrets, keys, redirect URIs, and owners can change. Establish update, audit, revocation, and decommissioning processes.

When designing a system, choose static or dynamic registration based on client volume, trust level, self-service requirements, and operational capacity. Whichever approach is chosen, verify application owners, restrict redirect URIs, choose the right public/confidential client type, enable appropriate flows, protect credentials, and manage changes with audit trails. Dynamic registration automates configuration creation; security still depends on trust policies and how the authorization server validates metadata.
