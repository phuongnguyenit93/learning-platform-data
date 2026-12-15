# Client, Client Authentication, and Service Account

## 1. Three concepts answering three different questions

When integrating an application with Keycloak, you need to distinguish the registered entity, how the application proves its identity, and the identity used for automated work:

| Concept | Question | Example |
|---|---|---|
| Client | Which application or service interacts with the identity system? | `customer-web`, `shipping-worker` |
| Client authentication | How does the client prove it is the registered client? | Secret or configured key-based mechanism |
| Service account | When a client accesses resources under its own identity, which principal are permissions attached to? | Service account attached to `shipping-worker` |

A user logging in and a client authenticating are two distinct events. An application may participate in a user login flow while also having to prove the application's own identity at another step. Meanwhile, a background job can obtain a token using a service identity without any user logged in.

This lesson covers OIDC/OAuth clients in Keycloak. The general application concepts are still helpful for SAML, but you must not apply OAuth client credentials or token endpoint mechanisms directly to SAML clients.

## 2. A client is a configured registration

A client is neither a computer's IP address nor synonymous with a user. It is a configuration object in a realm that describes the interacting party and its permitted capabilities.

A registration may include information such as:

- `client_id` to identify the client in the protocol.
- Protocol type and permitted flows.
- Redirect URIs when the application uses browser-based flows.
- Client authentication method if the client can securely store credentials.
- Client scopes and mappings of information into tokens.
- Client-specific roles if the authorization model requires them.

A readable client name such as `customer-web` aids administration but does not itself grant permissions. `client_id` is an identifier used in requests, not a secret proving ownership of the client. The public/confidential distinction and the role of the client identifier are defined in [RFC 6749](https://www.rfc-editor.org/rfc/rfc6749.html#section-2).

### Example of splitting registrations

A hypothetical e-commerce platform has:

| Component | Illustrative registration | Purpose |
|---|---|---|
| Browser-based application | `customer-spa` | User login using a flow suited for applications that cannot hold secrets |
| Support portal backend | `support-web` | Employee login with a server component able to manage credentials |
| Shipping sync job | `shipping-worker` | Access using a service identity |
| Orders API | `orders-api` | Target resource and role namespace per design |

This is an architectural example, not a rule that "every API must have a client with the exact same configuration." Registering APIs, setting audiences, and representing permissions must follow the chosen integration model.

You should separate clients that have different trust boundaries, credential storage methods, or deployment lifecycles. If a browser app and a background job share the same administrative secret, it becomes very difficult to restrict permissions and trace which component caused an incident.

## 3. Client authentication differs from user authentication

In a flow with a user:

```text
The user proves their identity to Keycloak
The application receives the protocol outcome
If it is a confidential client, the application also authenticates itself at the appropriate request step
```

Client authentication answers "does the caller possess valid proof for this client?". It does not answer "which user is sitting in front of the browser?" and does not yet determine all API access permissions.

In the current Keycloak UI, enabling **Client authentication** corresponds to a confidential client; disabling it corresponds to a public client. Enabling **Service account roles** is a separate option that enables obtaining tokens for the client via client credentials. See the client management section in the [Server Administration Guide](https://www.keycloak.org/docs/latest/server_admin/index.html).

There are three things to avoid conflating:

1. Enabling client authentication does not automatically assign business roles to the service account.
2. Enabling a service account does not mean all other login flows should be enabled.
3. Successful client authentication does not guarantee a token will be accepted by any arbitrary API.

## 4. Public client and confidential client

### 4.1. Public clients cannot reliably hold a shared secret

Application code running in a browser is delivered to the user's device. A secret placed in code or configuration delivered to the browser can be extracted. Applications installed on user devices should also not treat an embedded static secret as confidential proof across all installations.

Therefore, configuring a public client does not mean "removing all protections." It requires an appropriate flow, controlled redirect URIs, and protocol safeguards. With Authorization Code, PKCE is an important mechanism; **PKCE does not turn a browser application into a place capable of holding a shared client secret**. Updated OAuth flow security requirements are specified in [RFC 9700](https://www.rfc-editor.org/rfc/rfc9700.html).

If a website has a backend and the backend is the component exchanging the authorization code and holding tokens, that backend can be designed as a confidential client. Determine which component actually owns credentials and executes the protocol, rather than classifying solely based on whether the product has a web UI.

### 4.2. Confidential clients have a place to manage credentials

A server-side service can use a secret or key protected in its operational environment. This capability must be paired with access control, provisioning, and credential rotation.

Authentication can use a secret or a public/private key pair as supported and configured. [Keycloak's OIDC guide](https://www.keycloak.org/securing-apps/oidc-layers) distinguishes client authentication capabilities from the client credentials case where access occurs on behalf of the client itself.

A secret is not the only method, nor is it a user password. If a signed JWT assertion is used to authenticate the client, that assertion is proof sent to the identity system; it does not itself become an access token for calling business APIs.

## 5. Service accounts represent the service itself

Suppose `shipping-worker` runs every ten minutes to update tracking numbers. No specific employee clicks a button on each run. The task needs the service's own permissions:

```mermaid
sequenceDiagram
    participant W as Shipping worker
    participant K as Keycloak
    participant A as Orders API
    W->>K: Client credentials and client authentication proof
    K->>K: Validate client, configuration, and service account permissions
    K-->>W: Access token for the service identity
    W->>A: Update shipment with access token
    A->>A: Verify token, audience, and operation permissions
    A-->>W: Allow or deny
```

The Client Credentials Grant is used when a client accesses resources under its own identity rather than on behalf of a user. This is an OAuth flow; it is not an OIDC user login method. [Source: Keycloak OIDC guide](https://www.keycloak.org/securing-apps/oidc-layers).

A service account does not carry the meaning "employee Lan approved updating this order." If business logic requires acting on behalf of Lan, you must design an appropriate user or delegation flow rather than substituting a service token for a user token and treating the two identities as equivalent.

## 6. Obtaining a token at the protocol level

In a hypothetical realm named `commerce`, an illustrative HTTP request looks like:

```http
POST /realms/commerce/protocol/openid-connect/token HTTP/1.1
Host: identity.example.com
Authorization: Basic <client-credentials-encoded-for-this-method>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials
```

Values in `<...>` are placeholders, not sample secrets that can be used directly. With HTTP Basic, the client identifier and secret are encoded according to the protocol rules. Base64 is not security encryption; a TLS channel must still protect data in transit.

This token endpoint and grant are described in [Keycloak's service account guide](https://www.keycloak.org/docs/latest/server_admin/index.html) and [RFC 6749 §4.4](https://www.rfc-editor.org/rfc/rfc6749.html#section-4.4).

An illustrative response:

```json
{
  "access_token": "<access-token>",
  "token_type": "Bearer",
  "expires_in": 300
}
```

`300` is only an illustrative number. The application must read the actual expiration, manage the token in memory or an appropriate store, and request a new token according to configuration. Do not assume client credentials always return a refresh token; RFC 6749 states that a refresh token should not be included in the response for this grant.

When calling the API:

```http
PATCH /orders/order-92/shipment HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Content-Type: application/json

{"trackingCode":"TRACK-EXAMPLE-92"}
```

The client secret is used with the identity system via the configured authentication mechanism. The access token is used with the appropriate API. Never send the secret to every API in place of a token.

## 7. Service account roles and token scope

Having a service account does not grant administrative permissions by default. You must assign permissions needed for the specific job and limit the permission information allowed to appear in tokens.

Keycloak describes the roles included in an access token as the intersection between the service account's roles and the role scope mappings applied to the client, including mappings from linked client scopes. [Source: Server Administration Guide](https://www.keycloak.org/docs/latest/server_admin/index.html).

Example of hypothetical sets:

```text
Roles assigned to the service account:
  shipment:update, order:read, refund:approve

Roles allowed by role scope mappings:
  shipment:update, order:read

Intersection that can be included in the token via matching mappers:
  shipment:update, order:read
```

In this example, you should review why the shipping service account was assigned `refund:approve` in the first place. Token scope can reduce what permissions are exposed, but least-privilege assignment still lowers the risk that future configuration changes accidentally broaden permissions.

Additionally, the API must verify that the token is intended for it and understand the configured claim structure. Assigning a client role, putting roles into a token, and defining an audience are related steps, not identical ones.

For instance, the name `orders-api` might be where roles are defined in a learning model. Do not infer that merely having a role appear means every token automatically has the correct audience for the API. You must inspect the actual issued output and verification policy.

## 8. Separating clients by responsibility

An illustrative design might restrict capabilities as follows:

| Client | Required permissions | Permissions not serving the task |
|---|---|---|
| `shipping-worker` | Update shipping information within business scope | Realm administration, refunds |
| `reporting-worker` | Read permitted data for reporting | Editing users, changing passwords |
| `identity-provisioner` | Specific account administration operations actually needed | Full admin permissions if only a small subset of operations is required |

Separating clients for different jobs helps track secret lifecycles, limit blast radius when credentials leak, and trace requests. Test environments must be separated from production so test secrets and permissions do not become an access path to real data.

If a job needs to call the Admin REST API, grant administrative permissions corresponding to the actual function. Being able to obtain a token and being authorized to invoke an administrative operation remain two separate control layers.

## 9. Credential lifecycle management

A server-side client needs an owner or team responsible for its entire lifecycle:

- Provision secrets or keys to the right workload.
- Restrict where credentials can be read.
- Rotate credentials on a schedule and verify jobs after rotation.
- Lock or remove permissions when the service is decommissioned.
- Investigate leaks of secrets, keys, or access tokens according to incident type.

Rotating a secret prevents a party holding only the old secret from requesting new tokens through that mechanism, but it does not automatically prove that already-issued access tokens become invalid immediately. This must be coordinated with token lifetimes, how APIs verify tokens, and an appropriate incident response plan.

If using signed assertions, manage both the client's private key and the public key trust configuration. Never write secrets, private keys, or full tokens into logs as identifiers; use client IDs, correlation IDs, and appropriately scoped metadata instead.

## 10. Diagnosing errors at the right layer

| Symptom | Direction to check |
|---|---|
| Token endpoint rejects the client | Right realm, right client ID, client enabled, matching authentication method and credentials? |
| Valid client, but grant is rejected | Are service account / client credentials capabilities properly enabled? |
| Token issued, but missing roles | Service account roles, role scope mappings, and corresponding protocol mappers |
| API rejects the token | Signature, issuer, audience, expiration, and token type per API policy |
| Valid token, but operation is rejected | Business permissions, tenant, data scope, and resource state |

Specific error codes can depend on configuration and libraries; do not fix issues by enabling every flow or granting full admin permissions. Identify the failing step first, then inspect the inputs to that exact step.

## 11. Self-check with three scenarios

**A browser application wants to run administrative jobs itself using a secret embedded in code:** the secret is no longer secret. Move privileged work to a protected server component and design permissions around the task.

**A backend already has client authentication and user login working, but cannot obtain a service token:** check the service account capability and corresponding grant; client authentication does not automatically enable every capability.

**A worker obtains a token, but the refund API rejects it:** this may be the expected result. A shipping service identity should have permissions only for shipping tasks, not implicitly perform every operation simply because the token was issued by the same Keycloak instance.

Understanding these three concepts clearly helps determine which application is calling, how the application proves its identity, and where the service identity's permissions are bounded.
