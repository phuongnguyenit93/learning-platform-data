# Replacing Long-Lived Secrets with Workload Identity When Infrastructure Supports It

In a machine-to-machine (M2M) model, a service typically needs to authenticate with an authorization server (AS) to obtain an access token before calling another API. The legacy approach often puts a static `client_secret` in environment variables, config files, or a secret store. Even when protected, a secret remains a long-lived secret that must be distributed, rotated, and revoked; if copied from a runtime host, pipeline, or log, an attacker can impersonate the workload until the credential is disabled.

When underlying infrastructure supports it, long-lived secrets can be replaced with **workload identity**: an identity issued to a running workload, bound to its execution environment, and provable via short-lived assertions or credentials. The AS or a security token service (STS) verifies that identity, maps it to an authorized client/workload, and issues a short-lived access token with minimal audience, scopes, and permissions. The application does not need to carry a long-lived static client secret.

In the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC` module, this model helps services, background jobs, containers, and CI/CD workloads authenticate with one another more securely. Note clearly that workload identity is not a single OAuth feature: how an identity is obtained and exchanged for a token depends on the platform, IdP, and AS. The principles below apply broadly across web, mobile, and service workloads, independent of Java, Spring, or Spring Security.

## 1. What is workload identity?

A workload identity is an identifier representing a process or workload, such as a service, container, pod, virtual machine, function, or automated job. The identity is typically tied to platform-managed attributes such as:

- Organization or trust domain.
- Cluster, namespace, service account, or workload name.
- Deployment environment such as production, staging, or development.
- Project, subscription, account, or resource group.
- Workload identity within a deployment pipeline.

The workload proves its identity through a platform-controlled mechanism, such as an automatically issued service account token, a virtual machine identity endpoint, a workload certificate, or a token/assertion from a trusted identity provider (IdP). This credential is usually short-lived and provisioned at runtime rather than baked permanently into application artifacts.

### How does workload identity differ from a client ID?

`client_id` is the registration identifier of an OAuth client at the AS. It is not a secret and does not prove on its own that the client calling the token endpoint is a valid workload. Workload identity is proof of a workload running inside a trusted environment. The AS can map that workload principal to a registered `client_id` or apply policies directly to the workload principal.

Example:

| Component | Example | Role |
| --- | --- | --- |
| Workload principal | `cluster-a/namespace-orders/service-account/order-worker` | Runtime identity verified by the platform. |
| OAuth `client_id` | `order-worker-client` | Client registration managed by the AS. |
| Resource/audience | `https://inventory.api.example` | API where the access token is permitted to be used. |
| Scope | `inventory.read` | Minimum permissions required by the workload. |

Never assume knowing `client_id` is enough to obtain a token. The AS must verify the credential or workload assertion and check the corresponding mapping/policy.

## 2. Why replace long-lived secrets?

Static secrets typically must be generated, stored in a secret store, distributed to workloads, rotated periodically, and revoked during incidents. Every copy of a secret introduces another exposure point. In multi-instance or autoscaling environments, secret updates can fall out of sync, creating windows where both old and new secrets coexist.

Workload identity mitigates these issues when supported by the platform:

- The runtime obtains short-lived credentials under the assigned identity.
- No need to embed long-lived secrets in images, source code, or environment variables.
- Credentials are renewed automatically along the platform lifecycle.
- Permissions are bound to a specific workload, namespace, service account, or trust policy.
- A workload's binding can be revoked or disabled without hunting down every copy of a static secret.
- Audit logs can record the actual workload principal instead of seeing only a shared secret.

Workload identity does not eliminate all credentials. The system may still use private keys, certificates, or short-lived assertions to prove identity. The difference is that the root credential is provisioned and managed by the platform according to the workload's lifecycle, rather than a manually embedded and shared long-lived secret.

## 3. Common workload identity models

| Model | How the workload identifies itself | How identity enters OAuth/APIs | Best suited for |
| --- | --- | --- | --- |
| Managed workload identity | Cloud platform attaches an identity to a VM, container, function, or service. | Workload fetches an assertion/token from an identity endpoint or platform SDK, then exchanges it for a resource token. | Workloads running on infrastructure with built-in identity services. |
| Workload identity federation | AS/STS trusts an external issuer and validates short-lived assertions issued by runtime/IdP. | Token exchange or custom federation protocol exchanges the assertion for an access token. | Kubernetes, CI/CD, and multi-cloud or multi-trust-domain workloads. |
| Service account token | Runtime issues a token with a specific issuer, subject, and audience for a service account. | AS verifies the token via issuer/JWKS or configured federation mechanisms. | Container orchestrators and platforms with service account identity. |
| SPIFFE/SPIRE or workload certificates | Workload receives a short-lived SVID/certificate bound to the workload identity. | Used directly for mTLS or integrated with an STS/AS to exchange for API tokens. | Service systems requiring cryptographic identity between workloads. |

These models are not mutually exclusive. For instance, a SPIFFE SVID can authenticate mTLS between services; if an API requires an OAuth access token, the organization needs an explicit integration or token exchange mechanism. Not every SVID or service account token is automatically an OAuth access token.

## 4. Workload identity federation and token exchange

A common implementation is for the AS/STS to trust an external issuer. The workload obtains a short-lived assertion from the runtime or IdP, then sends the assertion to the STS to exchange it for an access token targeting an API.

Conceptual workflow:

1. An administrator configures a trust relationship between the AS/STS and the platform's issuer.
2. Policy specifies the issuer, subject, audience, and permitted workload conditions.
3. The workload obtains a short-lived assertion from the runtime identity provider.
4. The workload sends the assertion to the STS/AS via token exchange or a platform-supported federation endpoint.
5. The STS verifies signature, issuer, audience, expiration, subject, and trust conditions.
6. The STS maps the workload principal to a registered client/resource/policy.
7. The STS issues a short-lived access token with allowed audience and scopes.
8. The workload calls the resource server with the access token; the API verifies the token and permissions.

```mermaid
sequenceDiagram
    participant W as Workload
    participant IdP as Runtime identity provider
    participant STS as STS / Authorization server
    participant API as Resource server
    W->>IdP: Request workload assertion
    IdP-->>W: Short-lived assertion
    W->>STS: Token exchange + subject_token
    STS->>STS: Verify issuer, signature, aud, sub, exp, and trust policy
    STS-->>W: Short-lived access token
    W->>API: API request with access token
    API->>API: Verify token, audience, and scope
    API-->>W: Allowed result or rejection
```

RFC 8693 defines OAuth 2.0 Token Exchange, in which a client can submit `subject_token` and related parameters to exchange tokens per AS policy. However, using token exchange for workload federation must be supported and configured under the proper profile at the AS. Some platforms use proprietary endpoints or grants; never assume every token endpoint accepts the same assertion type.

Example token-exchange body (real values redacted):

```http
POST /token HTTP/1.1
Host: identity.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=urn:ietf:params:oauth:grant-type:token-exchange&
subject_token=<short-lived-workload-assertion>&
subject_token_type=urn:ietf:params:oauth:token-type:jwt&
audience=https%3A%2F%2Finventory.api.example&
scope=inventory.read
```

Accepted parameters and client authentication depend on AS configuration. If the workload exchanging the token is also a confidential OAuth client, the AS may require additional client authentication such as mTLS or `private_key_jwt`; a workload assertion does not automatically replace all forms of client authentication.

## 5. Trust policies must bind the exact workload

Overly broad federation setups can allow an unrelated workload to obtain tokens on behalf of an authorized workload. Trust policies must bind multiple attributes rather than checking only the issuer's signature.

Conditions typically checked:

| Condition | Security question |
| --- | --- |
| Issuer (`iss`) | Did the assertion come from the exact approved IdP/runtime issuer? |
| Subject (`sub`) | Does the assertion represent the exact service account, workload, or pipeline? |
| Audience (`aud`) | Was the assertion issued for the exact STS/AS, not another service? |
| Lifetime (`exp`, `iat`, `nbf`) | Is the assertion still valid with reasonable timestamps? |
| Tenant/namespace/project | Is the workload within an allowed environment boundary? |
| Runtime attributes | Does it meet constraints on service account, cluster, image, or deployment environment? |
| Client/resource mapping | Which exact client and API is the workload allowed to receive tokens for? |

Do not use broad wildcards like "any subject from this issuer" when only one service account needs access. Avoid allowing development workloads to obtain production tokens simply because both share an issuer. Separate trust policies by environment and by workloads with distinct privileges.

### Assertion audience vs. access token audience

These two audiences serve different purposes:

- The input assertion must be issued for the STS/AS verifying it.
- The output access token must target the resource server/API the workload needs to call.

Do not use an assertion whose audience is another API to exchange for a token, and do not issue access tokens with overly broad audiences. The STS must verify the input audience per trust configuration; the resource server must verify the output audience of the access token.

## 6. Mapping workload identity to an OAuth client and least privilege

After verifying a workload, the AS needs to determine which OAuth client it may represent and which permissions it is granted. Explicit mappings can be used:

```text
Issuer:   https://runtime-id.example
Subject:  system:serviceaccount:orders:order-worker
Audience: https://sts.example.com
Mapping:  client_id = order-worker-client
Resource: https://inventory.api.example
Scopes:   inventory.read
```

Mappings should be explicit and governed as part of security configuration. Never let a workload submit arbitrary `client_id`, `scope`, or audience values and have the AS accept them without policy checks. Client ID may serve as a lookup parameter, but final permissions must come from trust bindings and authorization policy.

Apply least privilege:

- Grant minimal scopes for the task, e.g., `inventory.read` instead of `inventory.*`.
- Restrict resource/audience to a specific API.
- Separate identities among read workloads, write workloads, and deployment workloads.
- Isolate production, staging, development, and individual tenants.
- Use short-lived access tokens suited to risk and renewal capability.
- Do not grant platform admin privileges to a workload that only needs to call a business API.

## 7. Protecting assertions and access tokens

Both workload assertions and access tokens are bearer credentials if their holder can use them without additional proof of possession. If stolen, they can be replayed while still valid.

Protective measures:

- Fetch assertions only via platform-protected identity endpoints or runtime APIs; never write assertions into logs or pipeline outputs.
- Request specific audiences and short TTLs when supported by the runtime.
- Never store assertions in images, source code, long-lived config files, or build artifacts.
- Restrict which processes and users can read token files or call metadata endpoints.
- Never pass tokens via query strings; use the `Authorization` header over TLS.
- Keep access tokens in memory or an appropriately protected store; limit sharing across workloads.
- Use `jti`/replay protection if supported by the assertion profile and checked by the AS; do not assume every JWT has replay protection.
- Never write `subject_token`, access tokens, or refresh tokens into logs, traces, crash dumps, or monitoring systems.

If the platform provides tokens as files mounted into containers, restrict file read permissions, secure mounts, and ensure tokens refresh safely. If using a metadata service, block unauthorized access from processes or containers outside the workload; inspect network configurations and SSRF mitigations per platform guidance.

## 8. Short-lived lifecycle, renewal, and revocation

Workload identity typically relies on short-lived credentials re-issued by the runtime. Separate the lifecycles of three objects:

| Object | Lifecycle | Action upon expiration or revocation |
| --- | --- | --- |
| Runtime assertion | Short-lived, issued by IdP/runtime | Obtain a new assertion via the provisioned identity mechanism. |
| OAuth access token | Per TTL issued by AS | Request a new token via supported federation/token exchange or grant mechanism. |
| Trust binding/workload principal | Long-lived configuration managed by administrators | Disable the binding, service account, or workload identity when no longer trusted. |

Long-lived refresh tokens are not necessarily needed for a workload if the runtime can issue fresh assertions and the workload can re-exchange them. This reduces credentials that persist after a workload stops running. If the AS issues refresh tokens, there must be a clear rationale, client binding, and appropriate rotation/revocation.

Locally verified JWT access tokens may continue to be accepted until `exp` if the API performs no status checks or lacks additional revocation controls. When early invalidation is required, organizations can use shorter token lifetimes, introspection, denylists/session versions, token revocation, or rapid policy propagation depending on system capabilities.

## 9. Deployment on containers, VMs, and CI/CD

### Containers and Kubernetes-like runtimes

Workloads can use service account identities issued runtime tokens with bounded audience and lifetime. Best practices:

- Create separate service accounts for workloads with distinct permissions.
- Do not attach high-privilege service accounts to every pod.
- Use projected/short-lived tokens when supported by the platform; avoid long-lived static service account tokens.
- Bind federation by issuer, namespace, service account, and audience.
- Do not mount credentials into containers that do not need access.
- Control who can create pods or alter service accounts, since those permissions can allow running workloads under a stronger identity.

### Virtual machines and managed runtimes

Attach dedicated managed identities per workload or task group. Restrict access to identity endpoints and verify audience/resource when acquiring tokens. Avoid sharing one administrative identity across all VMs in the same subnet.

### CI/CD pipelines

Pipelines can receive short-lived identity tokens from the CI system and exchange them to access cloud or deployment APIs. Trust policies should bind repository/project, workflow, branch/tag, environment, and issuing principal. Do not grant production privileges to every pipeline or branch; require approvals and separate build permissions from deploy permissions when needed.

For example, a pipeline may deploy to production only when the workflow runs from an approved repository and the environment has passed an approval gate. Tokens from untrusted pull requests should not receive the same privileges as release pipelines.

## 10. Handling a compromised workload

If a pod, VM, runner, or service account is compromised, an attacker can ask the runtime to issue fresh assertions while the workload is still considered valid. Therefore, simply waiting for tokens to expire may be insufficient.

Response workflow should:

1. Identify the affected workload principal, issuer, subject, client mapping, resources, and scopes.
2. Stop or isolate the compromised workload/runner.
3. Disable the associated service account, managed identity assignment, or federation trust binding.
4. Revoke related access tokens/refresh tokens if supported by the AS and API; shorten token lifetimes and update policies as needed.
5. Inspect STS/AS token issuance and resource server audit logs to determine which APIs, data, and timestamps were accessed.
6. Rotate additional credentials if private keys, certificates, or other secrets were also exposed.
7. Recreate the workload identity or recover from a clean environment with reviewed policies.
8. Document the incident and evaluate whether the workload held broader permissions than required.

If you only delete a public key or federation config while old tokens remain valid, APIs may continue accepting those tokens until expiration. Know the propagation times for policies, JWKS caches, introspection, and revocation in your platform.

## 11. Example: order-processing worker calling Inventory API

An `order-worker` running in namespace `orders` needs to read inventory. Previously, the operations team stored a static client secret in the deployment's environment variables. When infrastructure supports workload identity federation, the team can migrate to the following flow:

1. The platform issues the `orders/order-worker` service account a short-lived assertion with issuer and audience targeting the STS.
2. The AS has trust configured to accept only subject `system:serviceaccount:orders:order-worker` from the production cluster issuer.
3. The worker retrieves the assertion via the runtime, keeping no long-lived secret in images or manifests.
4. The worker sends the assertion to the STS to exchange for an access token for audience `https://inventory.api.example` with scope `inventory.read`.
5. The STS verifies signature, issuer, subject, audience, lifetime, and workload mapping, issuing only inventory read permissions.
6. The worker calls the Inventory API with the access token over TLS.
7. When the token nears expiration, the worker obtains a fresh assertion from the runtime and exchanges it again per policy.
8. If the service account is compromised, operations disables the trust binding, stops the workload, and handles issued tokens.

In this design, static secrets are removed from application configuration. Identity is bound to the runtime and scopes are constrained to the task. If a workload runs in another namespace or uses another service account, the STS rejects the exchange unless a dedicated trust binding is approved.

## 12. When workload identity is not yet available

Not every environment has a suitable identity provider or federation endpoint. For legacy systems or providers lacking workload identity support, traditional client credentials may remain necessary during transition.

When unable to transition yet:

- Use an appropriate client authentication method for confidential clients, preferring mechanisms with strong lifecycle management.
- Store secrets/private keys in a secret manager or KMS/HSM; do not bake into images.
- Issue separate credentials per workload and environment.
- Rotate secrets periodically with overlap and monitoring.
- Constrain scopes, audience, and access token TTLs.
- Plan migration to workload identity once supported by the platform.

Never build an unprotected metadata endpoint and call it workload identity. Without a trusted runtime identity source and controlled trust policy, renaming a secret to "identity token" does not make the model safer.

## 13. Workload identity design checklist

- [ ] Define specific workload principals for each service, job, namespace, and environment.
- [ ] Assertion/credential sources are issued by a trusted runtime or IdP; no long-lived secrets embedded in artifacts.
- [ ] Federation trust strictly binds issuer, subject, audience, and environment attributes.
- [ ] Assertion audience targets the STS/AS; access token audience targets the target API.
- [ ] Mappings from workloads to OAuth clients and resources are explicitly governed.
- [ ] Scopes and permissions are sufficient only for the task; separate read/write/admin and production/non-production.
- [ ] Assertions and access tokens have appropriate TTLs and refresh via trusted channels.
- [ ] Do not assume workload assertions automatically replace all client authentication or serve directly as access tokens.
- [ ] Protect token files, metadata endpoints, network paths, and logs.
- [ ] Maintain an audit trail tracing workload principal, token exchange, and API access.
- [ ] Have procedures to disable workload identity, revoke tokens, and isolate runtimes on compromise.
- [ ] Where workload identity is unsupported, protect and rotate current credentials; never build untrusted custom federation mechanisms.

Replacing long-lived secrets with workload identity ties access to the workload actually running and reduces manually distributed secrets. The model is only secure when issuer, subject, audience, and trust policy are tightly bound, tokens are short-lived with minimal permissions, and the organization can revoke workload identity if the runtime is compromised.
