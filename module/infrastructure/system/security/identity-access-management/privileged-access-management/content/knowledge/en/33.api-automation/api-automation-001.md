# PAM API authentication

## 1. Objectives and context

A PAM system can manage administrative passwords, issue privileged access sessions, rotate credentials, and store audit trails. When these operations are exposed via an API, a deployment pipeline or an automated service has the ability to affect many sensitive resources in a very short time. API authentication is therefore the first control gate of a privileged flow.

This lesson belongs to the **API and automation** chapter, focusing on how a program proves its identity to PAM and how to operate that identity securely. After this lesson, learners will be able to:

- Distinguish between the identity calling the API, the credential used for authentication, and the credential of the target system.
- Choose an appropriate authentication mechanism for long-running services, short-lived pipelines, and operator-driven tools.
- Design a token issuance flow with identity, environment, and resource constraints.
- Handle token expiration, privilege revocation, key rotation, and credential exposure incidents.
- Retain sufficient evidence to trace automation without putting secrets into logs.

The PAM endpoints, scopes, field names, and error codes in the examples are **illustrative contracts**, not the API of a specific vendor. During implementation, it is necessary to cross-check the actual product specification, token server, and identity federation mechanism.

## 2. Three identities to separate

Consider a payment application deployment pipeline:

1. The pipeline runs under the workload identity of the CI platform.
2. The workload uses that identity to obtain permission to call PAM.
3. PAM issues or uses a database administrative credential for the permitted task.

These three layers serve three different purposes:

| Component | Question to answer | Example |
|---|---|---|
| Workload identity | Which program is performing the work? | Deployment pipeline of the payments project in the production environment |
| PAM API authentication credential | What evidence makes PAM or the token server trust that identity? | Client certificate, signature using a private key, CI platform assertion |
| Target system credential | What permissions does the task use on the managed resource? | A restricted deploy account on a database |

Do not use the database administrative password as an API key to call PAM. Do not use a PAM administrative token as the database deployment credential. Separating these layers allows revoking the pipeline's permissions without simultaneously changing every target password, while also helping identify the root cause when anomalous access occurs.

A valid token also does not mean every request is allowed. **Authentication** establishes identity; **authorization** decides whether that identity is allowed to perform a specific action on a specific resource under specific conditions.

For example, the deploy pipeline's token may be valid yet still be denied when requesting to modify PAM policies, retrieve credentials from another environment, or open a session outside the deployment window.

## 3. Components in the authentication flow

An architecture typically includes the following components:

- **API client**: the program or workload calling PAM.
- **Identity source**: the party issuing initial evidence for the workload or human user.
- **Authorization server**: the component that authenticates the client and issues access tokens.
- **PAM API**: the resource server that validates tokens and enforces policies on privileged resources.
- **Key store or signing service**: protects secrets, private keys, or certificates used for client authentication.
- **Audit system**: correlates evidence across the automation run, token issuance, and PAM request.

The authorization server may reside inside PAM or be an external service trusted by PAM. Do not assume that a token obtained from any SSO system can be used for PAM. Trust relationships, token audiences, and identity mappings must be explicitly configured.

~~~mermaid
sequenceDiagram
    participant W as Workload
    participant I as Identity source
    participant A as Token server
    participant P as PAM API
    participant L as Audit

    W->>I: Request workload identity evidence
    I-->>W: Short-lived assertion or credential
    W->>A: Authenticate and request permission to call PAM
    A->>A: Verify identity and token issuance policy
    A-->>W: Scoped access token
    W->>P: API request with access token
    P->>P: Validate token, permissions, and resource conditions
    P->>L: Log identity, action, resource, outcome
    P-->>W: Result or denial
~~~

The diagram illustrates a federated identity design. Not every PAM product supports this entire flow; for clients using direct mTLS, the assertion retrieval step may not exist.

## 4. Choosing an authentication mechanism

### 4.1. Workload identity and identity federation

For short-lived pipelines, the job execution platform can issue an assertion bound to the workload. A trusted party verifies the assertion and issues an appropriate token to call PAM.

The strength is avoiding the distribution of a static client secret for every run. However, the trust policy must specify which workloads are accepted. Checking only the organization name or issuer while omitting the project, environment, or workflow can allow an unrelated job to obtain production privileges.

An illustrative mapping:

~~~yaml
# Illustrative policy, not configuration for a specific product.
trust:
  issuer: https://ci.example.test
  audience: pam-federation
  workload:
    project: payments
    workflow: deploy
    environment: production
    protected_execution: true
identity:
  pam_principal: payments-deployer-prod
permissions:
  actions:
    - credential.checkout
  resources:
    - database/payments-prod/deploy
~~~

The attributes must come from evidence signed by the platform and from governed trust configuration, not directly from caller-asserted data. The meaning of branch, environment, or protected execution varies across platforms; policies must rely on the documented claims of the actual platform.

### 4.2. OAuth 2.0 client credentials

Client credentials are suitable for confidential clients capable of protecting their credentials and acting with permissions granted to the client itself. This flow does not represent a recently logged-in human user. According to [RFC 6749, Section 4.4](https://www.rfc-editor.org/rfc/rfc6749.html#section-4.4), the client authenticates at the token endpoint and receives an access token; a refresh token should not be issued for this flow.

Conceptual HTTP example when the client is registered to use mTLS:

~~~http
POST /oauth2/token HTTP/1.1
Host: identity.example.test
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=client_credentials&client_id=payments-deployer-prod&scope=pam.checkout
~~~

The TLS connection of the request above must present a client certificate and prove possession of the corresponding private key. The `client_id` field identifies the client; sending this field alone is not authentication proof.

Illustrative response:

~~~json
{
  "access_token": "<REDACTED>",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "pam.checkout"
}
~~~

The 300-second lifetime is an illustrative design choice, not a protocol-mandated value. The client uses the actual lifetime returned by the server and system policy to schedule re-issuance.

### 4.3. mTLS and certificate-bound tokens

mTLS adds client identity verification to the TLS connection using a certificate. The system still needs to map the accepted certificate to the correct client, check expiration, and enforce trust policies.

Two capabilities must be distinguished:

- **mTLS client authentication**: using a certificate to authenticate the client at the token server.
- **Certificate-bound access token**: the token is bound to a certificate, and PAM verifies that binding when receiving a request.

Using mTLS at the token endpoint does not automatically turn the token into a certificate-bound token. These two capabilities are defined separately in [RFC 8705](https://www.rfc-editor.org/rfc/rfc8705.html).

If TLS terminates at a gateway, the design must protect the leg from the gateway to PAM and the authenticity of forwarded certificate data. PAM must not trust a self-asserted identity header sent by an Internet client. The authority to add that header must belong to an authenticated intermediary; duplicate headers of the same name from outside must be stripped or rejected by design.

### 4.4. Asymmetric key client authentication

A client can sign proof with a private key and let the verifying party check it with a registered public key. This mechanism reduces the need to share the same secret between the client and the server.

Even though the private key is not sent over the network, it remains a privileged asset. When the key resides in a file that can be copied, anyone who obtains the file can impersonate the client within the key's validity scope. If infrastructure supports it, use a signing service or appropriate key protection mechanism to restrict key exportability.

Signed proof must be validated according to the chosen profile, including audience, expiration, identity, and the replay-prevention measures of that profile. Do not invent a custom signature format if the product already supports a vetted protocol.

### 4.5. Client secret or API key

Some integrations only support client secrets, API keys, or proprietary API login mechanisms. When they must be used:

- Provision separately per integration and environment, with an accountable owner.
- Restrict permissions directly in PAM rather than granting admin and expecting the program to self-limit.
- Store in an appropriate secret vault; do not embed in repositories, images, or shared templates.
- Establish clear expiration, rotation schedules, and revocation paths.
- Transmit over properly verified TLS channels; avoid URLs and locations likely to record secret values.
- Monitor last-used timestamps and revoke inactive integrations.

An API key can simultaneously act as an identifier and proof of possession. It does not inherently carry scopes, expiration, sender-binding capabilities, or a delegation model like an access token.

### 4.6. Interactive operator tools

Human-operated tools must preserve the identity of the actor and organizational authentication requirements, such as SSO, MFA, or step-up verification before privileged actions. Do not move personal passwords and OTP codes into a background script as a long-term automation mechanism.

For interactive applications, choose a flow supported by the identity system for the right client type. Machine accounts should have separate policies; the fact that they do not perform human MFA interactions must be compensated by workload evidence, privilege restrictions, key protection, and execution environment controls.

| Context | Design direction to evaluate | Deciding condition |
|---|---|---|
| Short-lived CI job | Workload identity federation | Sufficiently strict claims, token used with the right audience |
| Backend service with stable identity | mTLS or key-based authentication | Operational lifecycle of certificates, keys, and trust |
| Product only supports shared secret | Separate secret per client | Rotation, privilege restriction, owner, and revocation |
| CLI used by administrators | Interactive login flow | Accurate user attribution, user policies enforced |

The choice depends on the capabilities of both ends and operational maturity. A key-based mechanism without controls over key read permissions can still be less secure than a well-governed secret.

## 5. From identity to PAM permissions

Authentication should resolve to a stable principal traceable to an owner. PAM then applies restrictions by action and resource.

Example business requirement:

> The payments production pipeline may only check out the payments database deploy credential within an approved deployment window.

From this requirement, an illustrative policy can be formed:

~~~yaml
principal: payments-deployer-prod
owner: team-payments-platform
environment: production
allowed:
  action: credential.checkout
  resource: database/payments-prod/deploy
conditions:
  deployment_approval_required: true
  maximum_lease_seconds: 600
denied_capabilities:
  - policy.admin
  - identity.admin
  - audit.delete
  - credential.checkout.other-resources
~~~

Do not treat the scope string in a token as the entire authorization model. A scope can be relatively broad, while resources, environments, JIT windows, and approvals must be checked by PAM at request time.

A ticket label or correlation ID sent by the client only aids evidence correlation. It does not prove by itself that an approval exists. If policy requires approval, the system must verify approval status through a trusted source or a controlled PAM workflow.

Similarly, an unexpired token does not mean the JIT window or target credential lease is still valid. These are distinct conditions.

## 6. Validating tokens in the right place, for the right purpose

An access token may be an opaque string or a structured token such as a JWT. Clients should not assume every token can be decoded locally.

For opaque tokens, PAM uses the verification or introspection mechanism supported by the product. For JWTs, validation must follow the token profile and trust configuration of the deployment. Reading a JWT payload is merely decoding data, not authenticating the token.

Points that must be explicitly designed:

| Check | Purpose | Pitfall to avoid |
|---|---|---|
| Trusted issuer | Accept tokens only from configured sources | Taking a self-asserted issuer from the token and trusting any issuer |
| Signature or token state | Verify the token is valid under the chosen mechanism | Reading claims only and skipping verification |
| Audience | Token must be issued for use at the corresponding PAM | Using another service's token at PAM |
| Expiration and validity time | Limit the usage window | Using an overly wide clock skew that accepts old tokens |
| Client or subject identity | Map to a governed principal | Assigning permissions from a self-asserted name in the request |
| Sender binding, if present | Limit use of copied tokens | Assuming mTLS at token issuance suffices for all subsequent calls |
| Permissions and resource conditions | Control the requested action | Checking only whether a token exists |

The specific list of claim names depends on the profile and token type. Do not require an arbitrary claim simply because another system's example has that field, nor omit mandatory fields prescribed by the actual profile.

In particular, an ID token used for login is not a default access token for calling PAM. PAM must only accept token types designed and configured for its API.

## 7. Protecting access tokens and initial credentials

### 7.1. Short-lived tokens are still secrets

A copied bearer token can be used by another party if no sender-binding mechanism is enforced. A short lifetime reduces the exploitation window; it does not prevent unauthorized use immediately after a leak.

Common areas that expose tokens include:

- HTTP logs from clients, gateways, or debug mechanisms.
- Exception messages containing the full request.
- Automatic tracing capturing the Authorization header.
- Pipeline artifacts, temporary config files, and long-retained outputs.
- Support tools capturing full diagnostic bundles.
- Command history or process arguments if secrets are passed on the command line.

If possible, keep tokens in process memory and use an HTTP library with explicit secret-redaction settings. If temporary files are unavoidable, restrict read permissions, enforce short lifetimes, and verify cleanup mechanisms. Do not treat simple file deletion as a guarantee that data cannot be recovered.

### 7.2. The bootstrap problem

A common question is: "If the credential to call PAM is also inside PAM itself, how does the program obtain the first credential?"

A root of trust outside that secret-retrieval flow is required, for example:

- Workload identity provided by the platform running the program.
- Machine certificate issued through a controlled provisioning mechanism.
- A key protected by a signing service that only valid workloads can use.
- An initial secret distributed from an independent store under organizational policy.

Do not solve bootstrapping by copying a shared administrative account onto every job runner. Every root of trust must have an owner, an initial issuance process, and a replacement procedure when lost or exposed.

### 7.3. Do not arbitrarily redirect with credentials attached

Clients must pin trusted endpoints and validate TLS. Do not disable certificate verification to "quick-fix" connection errors. Do not allow arbitrary input to select the host receiving client credentials or access tokens.

If an HTTP client follows redirects, configure it so credentials are not forwarded to another origin; for sensitive endpoints, reject out-of-design redirects. Enterprise proxies terminating TLS must also be evaluated within the actual trust model.

## 8. Illustrative API call flow

Assume the client has obtained an access token through a supported mechanism. Illustrative checkout request:

~~~http
POST /api/v1/credential-checkouts HTTP/1.1
Host: pam.example.test
Authorization: Bearer <ACCESS_TOKEN>
Content-Type: application/json
X-Correlation-ID: deploy-payments-prod-1042

{
  "resource": "database/payments-prod/deploy",
  "purpose": "approved deployment",
  "approval_reference": "DEPLOY-1042",
  "requested_lease_seconds": 600
}
~~~

On the PAM side, a sound processing order is:

1. Validate the connection and authentication proof per the contract.
2. Determine the client's principal.
3. Check permissions on the requested resource.
4. Check that approval, JIT, and policy conditions remain valid.
5. Issue the checkout or lease within actual limits.
6. Write the decision audit, then return the minimum necessary data.

The API token may live for 300 seconds while the granted lease has a different limit. The system must define what happens when the token expires while the job still holds the target credential: the job may need to re-authenticate to make subsequent API calls, but an already-issued target credential does not vanish merely because the access token expired.

Similarly, revoking an API client blocks new calls per the system's mechanism; it does not guarantee termination of all active sessions or all issued copies of target credentials. Revocation procedures must handle those objects separately.

## 9. Managing tokens in an automated program

A resilient client should separate three responsibilities:

- **Token provider**: acquires, holds, and replaces tokens on time.
- **PAM client**: sends business requests and handles responses.
- **Operation policy**: decides which requests may be retried and how to prevent duplicate execution.

The pseudocode below illustrates the design, not a runnable SDK:

~~~text
function runApprovedDeployment(context):
    identity = workloadIdentityProvider.obtain()
    token = tokenProvider.obtain(identity, requiredPamAudience, requiredScope)

    response = pamClient.checkout(
        token = token,
        resource = configuredDeploymentResource,
        approval = context.approvalReference,
        correlationId = context.runId
    )

    if response indicates invalid_token:
        tokenProvider.invalidate(token)
        newToken = tokenProvider.obtainFresh(identity)

        if checkoutOutcomeIsKnownNotCreated(response):
            response = pamClient.checkout(
                token = newToken,
                sameOperationContext = context
            )
        else:
            response = reconcileCheckoutOutcome(context)

    if response is successful:
        useGrantedCredentialForApprovedTask(response)
        closeOrReleaseLeaseAsSupported(response.leaseId)
    else:
        recordSanitizedFailure(response, context.runId)
        stopWithControlledError()
~~~

Points to note:

- Re-authentication does not imply unlimited retries of an operation that creates a checkout or rotates a password.
- If the connection drops after the server has executed the operation, the client might not know the outcome. Query the status or use idempotency per the exact API contract, if available.
- Do not arbitrarily add an "idempotency" header and assume the server will deduplicate.
- Token caches must be partitioned by principal, environment, audience, scope, and relevant credential bindings.
- When multiple threads need a new token simultaneously, use coordination to avoid hundreds of concurrent token issuance requests.
- Set bounded timeouts and retries; do not turn an authentication error into a loop that overloads PAM.

One way to schedule token replacement is based on the time of acquisition and `expires_in`, leaving an appropriate buffer for latency and clock skew. For process clocks, account for system clock adjustments; never extend token validity on the client.

## 10. Handling errors by root cause

HTTP codes and detailed error codes depend on the API. The following table gives common interpretations to verify against the implementation contract:

| Situation | Client action | Information to check |
|---|---|---|
| TLS handshake failure | Stop request, report secure connection error | Trusted CA, hostname, certificate expiration, client certificate |
| Token endpoint reports invalid_client | Do not continuously retry with the same credential | Client registration, key, certificate, activation state |
| Token endpoint reports invalid_scope | Fix request configuration or policy via governance process | Supported scopes and actual client permissions |
| PAM reports invalid or expired token | Re-issue token with limits, consider operation state | Audience, issuer, expiration, certificate binding |
| PAM reports insufficient permissions | Stop operation and cross-check policy | Resource, action, approval, JIT, environment |
| Rate limited | Back off per server guidance, limit concurrency | Quota, token issuance count, token cache |
| Timeout or server error | Controlled retry when safe | Outcome of prior operation, idempotency capability |

Do not "fix" an authorization error by automatically trying other API keys in sequence or falling back to a shared admin account. That breaks the identity model and can mask an authorization misconfiguration that needs fixing.

For 401 or 403, do not look only at the HTTP status number. Inspect the product's standardized error code, while redacting sensitive data before logging. Some systems intentionally withhold whether a resource exists from unauthorized clients.

## 11. Client, key, and certificate lifecycle

### 11.1. Provisioning

A client record should include:

- Principal name and integration purpose.
- Technical owner and incident response contact.
- Environment, execution platform, and permitted target resources.
- Authentication mechanism and credential storage location.
- Expiration, review schedule, and revocation method.
- Audit, alerting, and rate limit requirements.

Production permissions must be separated from test permissions. Separation can rely on distinct clients, policies, and trust scopes; not solely on a caller-selected `environment` parameter.

### 11.2. Overlapping credential rotation

When a product supports two valid credentials simultaneously, rotation can proceed sequentially:

1. Create a new key or certificate inside the chosen protection mechanism.
2. Register the new credential and retain the old one for a bounded transition period.
3. Deploy the workload using the new credential.
4. Verify success of the new token and PAM call under the expected identity.
5. Confirm live instances, runners, or jobs have switched over.
6. Revoke the old credential and verify it is no longer accepted.

The overlap window must have an end time. If the product does not support simultaneous credentials, design an appropriate cutover window instead of assuming zero-downtime is always possible.

With certificate-bound tokens, a token bound to the old certificate typically cannot be used with the new certificate. The client must manage matching token-certificate pairs during the transition per the system's actual mechanism.

### 11.3. Revocation

At least three actions must be distinguished:

| Action | Affected target | Additional verification required |
|---|---|---|
| Disable client credential | New authentications | How long already-issued tokens remain accepted |
| Revoke or block access token | API calls using the token | Cache latency, introspection, or gateway policy |
| Close lease, session, or rotate target credential | Privileges already granted by PAM | Blast radius and whether tasks can continue running |

Locally verified JWTs may still be accepted until expiration if the architecture lacks an early-blocking mechanism. Conversely, introspection also has latency and caching that must be characterized. Do not claim "immediate revocation" without evidence across the entire request path.

## 12. Valuable audit without exposing secrets

Audit logs should answer: which workload, which run, which identity, which requested action, on which resource, allowed under which policy, and what the outcome was.

Illustrative record:

~~~json
{
  "event": "pam.api.request",
  "principal": "payments-deployer-prod",
  "authentication_method": "mtls",
  "credential_reference": "client-cert-version-7",
  "operation": "credential.checkout",
  "resource_reference": "database/payments-prod/deploy",
  "correlation_id": "deploy-payments-prod-1042",
  "approval_reference": "DEPLOY-1042",
  "decision": "allow",
  "policy_reference": "payments-deployment-policy",
  "result": "checkout_created",
  "lease_reference": "lease-example-1042"
}
~~~

Do not log access tokens, client secrets, private keys, target passwords, or responses containing secrets. Certificate or credential reference info serves only to identify the version, not the credential material.

Synchronize time across the identity source, token server, PAM, and audit system to correlate events. Correlation IDs are tracing data, not authentication proof; caller-supplied values must be format-validated and never used directly to grant permissions.

Useful alerts include:

- Client calling the API from an unapproved execution environment or network path.
- Rapid spike in token issuances or authentication failures.
- Client requesting scopes, actions, or resources outside its historical baseline.
- Credential nearing expiration with no planned replacement.
- Old credential still in use past the cutover milestone.
- Long-dormant identity suddenly performing bulk checkouts.
- Token issued for a test environment appearing on the production API.

Alerts must map to specific responses: contact owner, block client, revoke token, stop job, or inspect lease. Collecting logs without an accountable responder limits control value.

## 13. Practical scenario: token exposed in pipeline logs

### Context

A pipeline is permitted to check out the deploy credential for the payments database. During debugging, the HTTP library prints the entire `Authorization` header into the log. The log is readable by multiple project members; the token has not expired and can be used from the runner's network.

### Analysis

The exposed point is the PAM access token, with no evidence yet that the root authentication key was leaked. Still, the token could have been used to create additional checkouts, and target credentials could have been issued. Investigation scope must follow the privilege grant chain, not stop at deleting the log line.

### Response

1. Stop the secret-logging path and restrict log access per incident procedures.
2. Record timestamps and references needed for investigation without copying the token into tickets.
3. Block the affected token or identity using mechanisms supported by the system.
4. Correlate token issuance, checkout, session, and database activity audits.
5. Close invalid leases or sessions; rotate target credentials if there is risk they were retrieved.
6. Rotate initial credentials if there is evidence they were also exposed or exposure cannot be ruled out.
7. Restore the pipeline after verifying secret-redaction configuration and access policies.

Do not assume rotating the client secret invalidates already-issued tokens. Do not assume access token expiration automatically terminates an active database session.

### Design improvements

Restrict tokens to the PAM audience, narrow checkout permissions, maintain appropriate lifetimes, and prevent logs from capturing `Authorization`. If both sides support and can operate it, evaluate sender-bound tokens to reduce reuse of copied tokens. That control itself still requires protecting keys and the workload environment.

## 14. Acceptance tests for integration

Execute in a test environment with appropriate mock resources and credentials. Do not retrieve production credentials just to prove an authentication test.

| Test | Observed outcome required |
|---|---|
| Workload with valid identity, permissions, and approval | Request succeeds; audit binds correct principal and run |
| Missing or invalid authentication proof | Denied; no checkout created |
| Expired or not-yet-valid token | Denied per time policy |
| Token for another service | Denied due to mismatched audience |
| Valid token but wrong resource | Denied by resource authorization |
| Test job requesting production privilege | Does not receive production privilege |
| Certificate-bound token used with a different certificate | Denied when binding mechanism is supported and enabled |
| Old credential after revocation time | Cannot perform new authentication with that credential |
| Revoke client when token already issued | Actual behavior matches revocation latency commitment |
| Timeout after sending state-changing operation | Client checks outcome before retrying |
| Normal and error logging modes enabled | No token or target credential appears |
| Multiple threads needing a token concurrently | Token issuance request count remains controlled |

Save evidence as statuses, redacted error codes, audit references, and resource outcomes. Do not put tokens into test reports.

These are verification suggestions when implementing an integration. Completing one successful call only proves the happy path works; negative tests are what verify privilege boundaries.

## 15. Common misconceptions to avoid

**"Having TLS means the client is authenticated."** One-way TLS generally helps the client verify the server and protects the channel. API caller identity still requires an appropriate authentication mechanism.

**"`client_id` is a secret."** `client_id` is primarily an identifier. The verifier must check the credential or proof bound to that identifier.

**"If a JWT can be read, it can be used."** Reading the payload does not verify signature, audience, issuer, or expiration.

**"Short-lived tokens don't need log redaction."** Tokens can be exploited immediately while still valid.

**"Using mTLS when getting a token means the token is copy-protected."** True only when the token carries proper binding and the receiving side enforces binding checks.

**"API clients need admin privileges so automation runs reliably."** Permissions must derive from business actions and resources, not a desire to avoid authorization errors.

**"Disabling the API client closes all target privileges."** Tokens, leases, sessions, and target credentials have separate lifecycles that must be handled.

**"Having a ticket ID in the request is sufficient approval."** Caller-supplied references must be verified against trustworthy approval evidence.

## 16. Knowledge self-check

1. If a client secret has been disabled but an unexpired access token can still call PAM, which mechanism should be checked before concluding revocation is broken?
2. A valid token has the `checkout` scope but is denied when accessing a different database. What does this denial say about resource authorization?
3. Why shouldn't a pipeline from the same organization but a different project automatically be allowed to use the production deploy identity?
4. What else must be verified when a gateway terminates mTLS and forwards the request to PAM?
5. After a token is exposed and used to check out a password, why is revoking only the token insufficient?
6. When a timeout occurs after a checkout creation request, what evidence helps decide whether retrying is safe?

Hints: separate new authentication from issued tokens; distinguish scope from resource policy; bind trust to specific workloads; protect the identity-forwarding chain; trace leases and target credentials; verify operation outcome rather than guessing from network errors.

## 17. References

The following sources explain the protocols; PAM endpoints and policies in this lesson remain illustrative designs:

- [RFC 6749 — OAuth 2.0, client credentials flow](https://www.rfc-editor.org/rfc/rfc6749.html#section-4.4).
- [RFC 8705 — mTLS client authentication and certificate-bound access tokens](https://www.rfc-editor.org/rfc/rfc8705.html).
- [RFC 9700 — OAuth 2.0 security best current practice](https://www.rfc-editor.org/rfc/rfc9700.html): see guidance on client authentication, restricting token privileges, and reducing replay risk; applicability depends on profile and product.
