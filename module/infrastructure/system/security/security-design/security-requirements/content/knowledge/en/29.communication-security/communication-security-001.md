# Service-to-service authentication — Service-to-service authentication specification

## 1. Security objective and scope

**Service-to-service authentication** is the verification by a service of the identity of the service or workload communicating with it, based on evidence accepted by a trust domain.

An internal address, DNS name, or header carrying a service name does not by itself prove the calling principal. If a system simply trusts that every connection inside the internal network is valid, a compromised workload or an unintended access path can impersonate another service.

In the module on translating information security objectives and threat models into security requirements, the specification must answer:

> Which workload is issued an identity, what evidence does the recipient verify, which issuing authority is trusted, how long is authentication valid, and how must the system behave when the evidence is invalid or no longer valid?

After this lesson, readers will be able to:

- Distinguish service identity, instance identity, and user identity.
- Specify identity verification at the channel layer and via application-layer credentials.
- Identify trust boundaries when gateways, proxies, or messaging systems are present.
- Write requirements for credential issuance, rotation, revocation, and observability.
- Link requirements to business permissions and evidence-backed test cases.

The time thresholds in this lesson belong to a hypothetical system. They illustrate how to write measurable requirements, not default values for every product.

## 2. Identity, authentication, and authorization are distinct decisions

| Concept | Question | Example |
|---|---|---|
| Service identity | Which logical service is calling? | `orders-service` in production. |
| Workload or instance identity | Which deployment or running instance holds issued evidence? | An instance permitted by the platform to run under the `orders-service` identity. |
| Authentication | Has the caller proved that identity according to policy? | Proof of key possession and a valid certificate or an accepted token. |
| Authorization | What is the authenticated identity allowed to do on which resource? | `orders-service` is allowed to create invoices but not adjust balances. |
| User delegation | On whose behalf is the service acting, and within what bounds? | Creating an invoice for a tenant that the user is authorized to operate on. |

An authenticated service is not implicitly permitted to call every endpoint. Likewise, a service that is authorized to invoke an operation is not free to choose any arbitrary tenant or user.

At least two principal layers must be kept separate:

- **Technical calling principal:** which workload is responsible for creating the request.
- **Represented business principal:** which user, tenant, or system task is the basis for business authorization.

Collapsing both layers into a single "caller" field easily leads to using the service's broad privileges to execute requests that the user is not permitted to perform.

## 3. From threat model to requirements

Suppose `orders-service` calls `billing-service` to create an invoice, while `notification-service` only needs to receive the result to send notifications.

| Risk scenario | Impact | Direction for requirement specification |
|---|---|---|
| Workload self-declares the name `orders-service` | Impersonation of a higher-privilege service. | Identity must be derived from verified evidence, not from an arbitrary header. |
| Token issued for another service is used at `billing-service` | Use of evidence outside its intended scope. | Verify issuer, intended audience, and token purpose. |
| Workload in a test environment calls production | Cross-environment boundary violation. | Separate trust domains, identities, and acceptance policies. |
| Credential exposure | Another actor can call as a legitimate service. | Limit scope, lifetime, storage permissions, and revocation time. |
| Disabling server verification to work around connection errors | Client may send data to an impersonated destination. | Authenticate the target and reject when verification fails. |
| Proxy obscures the original identity | Application sees only the proxy yet trusts a client-supplied header. | Establish a proxy identity-propagation contract and block bypass paths. |
| Service forwards its own privileges for an unauthorized user request | Confused deputy; using strong service privileges instead of user permissions. | Verify both service identity and delegation context simultaneously. |
| Credential is revoked but an existing connection remains in use | Continued acceptance of a principal that is no longer permitted. | Enforce validity on every decision, including reused connections. |

The traceability chain should follow the form:

> Risk → authentication or authorization requirement → verification point → test case → evidence.

"Encryption enabled" does not answer who is connecting. "mTLS enabled" also does not answer which principal an identity maps to or what that principal is permitted to do.

## 4. Designing the identity namespace and trust relationships

### 4.1. Policy-stable identities

Identities should express meaningful boundaries such as environment, operational domain, and service. For example:

~~~text
workload:prod:orders-service
workload:prod:billing-service
workload:prod:notification-service
workload:test:orders-service
~~~

This is an illustrative convention, not a mandatory format. Names must be compared using explicit rules, never substring matching for a similar-looking word to grant permissions.

IPs, instance addresses, or display names can change across deployments. They are network or operational data, not a substitute for a stable security identity.

If multiple instances share the same service identity, an appropriate instance identifier must also be recorded for investigation. Do not infer that all requests carrying the same service identity originate from the same process.

### 4.2. Who is eligible to be issued an identity?

The identity issuer must verify that a workload is entitled to receive the specific identity, based on evidence from the platform or a trusted registration process.

Do not allow a workload to self-select a privileged name and obtain the corresponding credential merely because it can reach the issuance endpoint. Environment values, deployment labels, or self-declared parameters are only valid once reconciled against an authoritative source.

The bootstrap specification must clarify:

- The source of initial evidence and who is authorized to create it.
- How the evidence is bound to the workload requesting the credential.
- The scope and validity duration of the evidence.
- Conditions preventing workloads in other tenants or environments from receiving the same identity.
- Re-issuance procedures when an instance is replaced.
- Auditing for registration, issuance, denial, and mapping changes.

### 4.3. Allowed-call matrix

| Caller | Recipient | Permitted capability in the example |
|---|---|---|
| `orders-service` production | `billing-service` production | Create and query invoices within permitted context. |
| `notification-service` production | `billing-service` production | Only receive or read status for notification delivery according to policy. |
| `orders-service` test environment | `billing-service` production | Not permitted. |
| Unregistered identity | Any production API | Not permitted. |

The matrix is an authorization input, separate from verifying a certificate or token. Evidence with a valid signature from an issuer must not be accepted for every scope simply because the signature verifies.

## 5. Verification mechanisms and conditions

### 5.1. Channel authentication with mTLS

With mutual TLS, peers can verify certificate evidence and key possession according to the channel configuration. The design must specify who authenticates whom at each channel termination point.

Requirements must include:

- The trust chain and permitted issuers for the exact environment.
- Certificate validity period and appropriate key usage.
- The target identity expected by the client.
- How the server maps the client certificate to a workload identity.
- Policy for unregistered identities, expired certificates, or certificates no longer permitted.
- Key lifecycle and credential renewal capability.

Do not merely check that the connection is encrypted or that a certificate is "readable". The client must reject a target lacking the expected identity; the server must reject a client lacking sufficient evidence under policy.

mTLS authenticates the peer at the TLS termination point. If the channel terminates at a proxy, the downstream application does not automatically have evidence that the direct connection to it came from the original workload.

### 5.2. Service access tokens

A service may use a token issued for a specific recipient and purpose. The token may be verified locally by the recipient or via an introspection/verification service, depending on the design.

If using signed tokens with claims, verify:

| Condition | Requirement |
|---|---|
| Issuer | Belongs to the configured issuer set for the environment and token type. |
| Integrity | Signature or token authentication mechanism is verified using trusted keys. |
| Type and purpose | Token is permitted for service access, not confused with evidence for another purpose. |
| Audience | Audience matches `billing-service` under defined matching rules. |
| Subject | Subject maps to an accepted workload. |
| Time | Validity window, not-before time if present, and lifetime satisfy the profile. |
| Scope | Permissions or scopes are checked against business policy, not expanded from client input. |
| Revocation status | Credential, key, or identity is not revoked under the validity requirements. |

Decoding token contents is not signature verification. A self-declared claim has no validity before all required verification conditions are satisfied.

Algorithms and key sources must be restricted by server policy. Do not let a token specify an arbitrary URL from which the server fetches keys, or downgrade the verification level.

### 5.3. Bearer tokens and proof of key possession

A valid bearer token can be used by whoever holds the token within its validity window. It does not by itself prove that the sender holds the private key of a specific instance.

A requirement may bind a token to a key or channel using an approved mechanism, but the recipient must actually verify that binding. Merely sending a bearer token over a TLS connection does not automatically create token binding.

Nor is an access token inherently a one-time token. If replay protection per business command is required, a dedicated identifier, expiration, and deduplication state are needed. Caller authentication does not replace operation idempotency.

### 5.4. Shared credentials

API keys or shared secrets may be a mechanism within a chosen scope. In that case, specify the identity bound to the secret, permissions, storage location, distribution, rotation, and revocation capability.

A secret shared across multiple services reduces principal distinguishability and increases the blast radius upon exposure. The specification must reflect that limitation rather than recording every request as having proved a distinct workload.

Do not embed production credentials in source code, deployment images, or logs. Credential retrieval must pass through a controlled source with appropriate permissions.

## 6. Illustrative authentication profile

In the production example, `orders-service` calls `billing-service` over an mTLS channel and sends a service access token intended for `billing-service`.

| Attribute | Illustrative policy |
|---|---|
| Caller identity | `workload:prod:orders-service` or an identity permitted by the matrix. |
| Target identity | `workload:prod:billing-service` per target configuration. |
| Credential issuer | Approved production identity-issuing domain. |
| Token audience | `billing-service` production, matched against a configured list. |
| Token lifetime | Maximum five minutes from issuance. |
| Allowed clock skew | Maximum 30 seconds per defined time-checking rules. |
| Two-layer identity relationship | Token subject must match the workload identity authenticated on the channel or trusted proxy context. |
| Identity revocation | Stop accepting new requests within at most two minutes from when the revocation decision takes effect. |
| Revocation state staleness | No older than 60 seconds at the acceptance decision for protected operations. |

This is a choice for a hypothetical system, not a requirement that every system use both mechanisms simultaneously. Each layer has its own purpose and verification point.

A five-minute token lifetime does not by itself satisfy two-minute revocation. The design must include an additional mechanism to meet the revocation bound, even when the token has not expired or the connection is already established.

Clock-skew rules must state explicitly how skew is applied at validity boundaries. Skew is not permission for a client to set a longer lifetime than the profile allows or to skip time checks when clocks fail.

## 7. Proxies, user delegation, and asynchronous messaging

### 7.1. Identity at the channel termination point

Consider the path:

~~~text
orders-service -> orders-side proxy -> billing-side proxy -> billing-service
~~~

If the billing-side proxy terminates mTLS, it is the point that verifies the peer identity on that channel. `billing-service` needs a trust contract to receive the verified context rather than blindly trusting any service-name field on the request.

The minimum contract must clarify:

- Which proxies are authorized to assert identity context.
- How the application authenticates the proxy or binds the transport path from the proxy.
- Which fields are generated by the proxy and which input fields must be stripped or overwritten.
- Which request, session, or time window the context applies to.
- How direct access to the application that bypasses the proxy is prevented.
- How missing, conflicting, or unverifiable context is handled.

A header becomes trusted input only when its issuance and transmission path are protected under the contract. A header name by itself creates no trust.

If the application still exposes another port that allows clients to set the same context headers themselves, the architecture has not preserved the specified boundary. All entry paths must be checked, including administrative or relevant internal paths.

### 7.2. Acting on behalf of a user

In the example, `orders-service` has the technical permission to invoke invoice creation. However, a user-initiated request must have evidence that the user or task is permitted to create an invoice for the specific tenant and object.

Define the source of user context, verification method, delegation scope, and intended audience. Do not assume that a token issued for `orders-service` may be forwarded verbatim to `billing-service`.

An appropriate token exchange or delegation-evidence issuance mechanism may be used. Whichever approach is chosen, the recipient must know:

1. Which service is actually calling.
2. Which user or task is being represented, if any.
3. The permitted scope of actions.
4. Which tenant and resources are in scope.
5. The evidence validity and revocation policy.

A valid service token does not make every `user_id` or `tenant_id` value sent by the caller truthful. Authorization responsibility at each boundary must be documented explicitly.

### 7.3. Queues and brokers

Producer-to-broker and consumer-to-broker authentication protect two separate relationships. They do not by themselves prove to the consumer that every field in the payload accurately reflects the original producer.

If the business logic requires proof of message origin, use trusted broker-asserted metadata or message-layer evidence under an approved profile. Specify who is allowed to set that metadata and how the consumer verifies it.

Checking message origin also does not replace deduplication, business authorization checks, or reconciliation. A legitimate producer can still send the same command more than once.

## 8. Credential lifecycle and behavior on dependency failure

### 8.1. Issuance and renewal

Credentials must be issued for the right principal, scope, and lifetime. A new instance must not obtain another service's secret via an overly permissive store or distribution path.

Renewal must start early enough under policy to prevent disruption, but old credentials must not be automatically extended beyond their validity. When renewal fails, the system must surface an error and preserve authentication requirements rather than switching to an uncontrolled fallback secret.

Issuance, identity-mapping changes, renewal, and denial events must be audited. Private keys or full tokens must not appear in routine operational evidence.

### 8.2. Routine rotation and incident revocation

Planned rotation may require an overlap window so still-valid evidence can be verified within the defined window. The design must identify which key is used for issuance and which key is kept only for verification.

If a credential or key is compromised, revocation policy may require terminating trust before natural expiration. Do not let routine-rotation overlap rules inadvertently allow continued use of a revoked credential.

Revocation can apply at multiple scopes:

| Scope | Example target |
|---|---|
| A single credential | Exclude an exposed certificate or token within system capabilities. |
| A single instance | Stop accepting a specific deployed instance. |
| A service identity | Block all instances carrying that service identity. |
| An issuing key or trust domain | Stop trusting evidence within the affected scope. |

Specify which scopes the system supports and the effective propagation time. A "revoke" button in a UI does not prove that every verifier has stopped accepting the credential.

### 8.3. Long-lived connections and caching

Credentials are often checked at channel establishment or upon receiving a token. If a connection is reused over a long period, there must be a way to enforce validity bounds for subsequent requests.

In the illustrative profile, new requests must be blocked within at most two minutes after service-identity revocation, including on previously opened connections. The design may re-evaluate context, push policy updates to proxies, or enforce appropriate session limits; evidence must measure the outcome at the request-acceptance point.

Do not extend identity validity merely because a connection remains open. Resumed sessions must also be subject to the same policy and not become a revocation bypass path.

Caching verified keys can support token verification within permitted bounds. However, "still having a key to verify a signature" is different from "the identity is still permitted". Key, credential, and identity states must each be applied in their proper role.

### 8.4. Unavailability of the identity service

| Situation | Required specified behavior |
|---|---|
| Unable to issue a new token | Do not synthesize a replacement token from self-declared data; fail appropriately. |
| Token is still valid and sufficient local evidence exists | May continue within policy scope if revocation status and other conditions are still met. |
| Token's key cannot be identified | Query only the trusted configured source within limits; do not accept while unverified. |
| Revocation status is too stale | Do not accept protected operations based on an insufficiently fresh determination. |
| Clock is not trustworthy enough to verify validity | Do not disable time checks to let requests pass. |
| Proxy fails to supply verified context | Do not substitute a client-supplied header. |

In the example, revocation data used for acceptance decisions must be no older than 60 seconds. If that condition cannot be maintained, protected operations must be temporarily denied.

This rule can reduce availability when the identity-management dependency fails. Factor that impact into service requirements, redundancy capacity, and tests; never silently alter authentication objectives to mask an outage.

## 9. Sample service-to-service authentication requirement set

### SR-STA-001 — Authoritative identity issuance and mapping

Every production workload must be issued credentials for a registered identity after the issuing authority verifies permitted bootstrap evidence.

Identities must distinguish environment and deployment scope according to policy. Workloads must not select another service identity via self-declared fields. Recipients must map principals only from verified evidence or protected proxy context.

Acceptance evidence includes wrong-environment workloads, unregistered workloads, and altered self-declared names. None may receive or exercise the privileges of `orders-service` production without authorization.

### SR-STA-002 — Mutual verification of the channel

Production call paths in the profile must use an mTLS channel meeting the approved security configuration. Clients must verify the target identity; channel termination points must verify client credentials and map to the right workload.

Disabling certificate checks, falling back to an unauthenticated path, or using another transport path to complete the same operation after a verification failure is forbidden.

Evidence must cover wrong target identity, missing client certificate, issuer outside the trust set, not-yet-valid or expired credentials, and alternate access paths. No sensitive business data may be sent to a target not verified under policy.

### SR-STA-003 — Token matches issuer, audience, subject, and validity

`billing-service` must verify integrity, issuer, token type, audience, subject, time window, and scope according to the profile.

Tokens may live at most five minutes from issuance; clock skew at most 30 seconds per defined rules. Tokens intended for another service or environment must be rejected. In the example, the token subject must match the workload identity verified on the channel or via trusted proxy context.

Verification keys and algorithms must come from server policy. Unverified token contents must not be used to grant permissions or choose an arbitrary key source.

### SR-STA-004 — Proxy context and business authorization cannot be spoofed

Only configured and authenticated proxies may provide originating identity context. Untrusted inputs with the same field names must be stripped, overwritten, or rejected per contract.

All paths to `billing-service` must preserve that condition or perform equivalent authentication themselves. Authenticated principals must still undergo authorization checks by action, tenant, and resource.

`notification-service` must not be allowed to create invoices merely because it holds valid credentials. When acting on behalf of a user, delegation context must be verified independently rather than relying solely on self-declared `user_id` or `tenant_id`.

### SR-STA-005 — Rotation and revocation meet time bounds

The system must support credential renewal and key replacement through an evidence-backed process. Routine overlap rules must not apply to preserve trust in a credential revoked due to an incident.

Once a service-identity revocation decision takes effect, all verifiers in scope must stop accepting new requests from that identity within at most two minutes. Test scope includes unexpired tokens, open connections, caches, and every receiving replica.

Revocation status at an acceptance decision must be no older than 60 seconds. Beyond that bound without sufficiently fresh evidence, deny protected operations. Previously accepted actions are not automatically rolled back; handling in-flight work requires a separate policy.

### SR-STA-006 — Verification failures never become valid identities

If signature, trust chain, validity, identity, or required context cannot be verified, the system must not proceed as authenticated.

In the illustrative configuration, a key or status lookup from a dependency has a 500 ms wait limit and is subject to the overall request deadline. On timeout, do not fall back to a default credential or skip checks.

Key lookups may contact only configured sources for trusted issuers. Refreshing must be resource-bounded and coordinated so unknown inputs cannot trigger unbounded lookups. External error messages must not expose tokens, keys, or sensitive internal details.

### SR-STA-007 — Auditability and decision reconciliation

Each decision must record request ID, verification point, method, outcome, reason, and verified identity if present. Issuance, mapping-change, rotation, and revocation decisions must record timestamps and the acting principal.

Claims from failed requests must not be logged as verified identities. Logs may record attempted self-declared values in a field clearly marked as untrusted and handled safely.

Do not log full tokens, private keys, or bootstrap secrets. Observability data must be sufficient to determine which replica accepted a request, under which policy, and whether it occurred before or after the revocation timestamp.

## 10. Test and evidence matrix

| Scenario | Test condition | Outcome that must be proved |
|---|---|---|
| Valid path | Production `orders-service` with complete evidence and permissions. | Correct principal authenticated; valid operation processed. |
| Wrong target | Client connects to a peer lacking the expected `billing-service` identity. | Channel rejected; no sensitive business content sent. |
| Wrong trust domain | Test-environment credential or out-of-scope issuer. | Not mapped to a production principal. |
| Wrong token audience | Token with valid signature but intended for another service. | Rejected at `billing-service`. |
| Tampered or wrong-purpose token | Modified claim or token not matching allowed type. | No identity or permission derived from its content. |
| Time boundaries | Expired, not-yet-valid, or beyond-skew token. | Profile enforced accurately; checks not skipped for clock errors. |
| Conflicting identity layers | Token claims `orders-service` while channel proves a different identity. | Rejected per the example's identity-matching rule. |
| Spoofed proxy context | Send identity header over an untrusted path or call the app directly. | Self-declared field never becomes a valid principal. |
| Missing business permission | `notification-service` calls invoice creation. | Authentication may succeed, yet the operation is denied. |
| Spoofed user delegation | Service sends a tenant or user outside allowed scope. | Service privileges cannot bypass business authorization. |
| Revocation on open connection | Keep connection and unexpired token open, revoke identity, then send more requests. | Every replica stops accepting new requests within two minutes. |
| Auth dependency failure | Slow down issuance, lookup, or status updates. | Behavior conforms to cache, staleness, and denial policy; no bypass path. |
| Planned rotation | Replace credentials and keys within the approved window. | New credentials work; old credentials accepted only within policy. |
| Brokered events | Payload self-declares a source differing from trusted evidence. | Origin identity not accepted solely from payload content. |

Example revocation acceptance test:

~~~gherkin
Feature: Identity revocation takes effect even on reused connections

  Scenario: Do not continue accepting requests using a previously authenticated session
    Given orders-service has an established connection to billing-service
    And the orders-service token has not yet expired
    When an identity revocation decision takes effect at time T0
    And requests continue to be sent over existing connections to receiving replicas
    Then no new requests from that identity are accepted after T0 plus two minutes
    And there is no fallback that skips verification or uses a shared credential
    And audit records are sufficient to distinguish decisions before and after the deadline
~~~

Tests must measure at the actual acceptance point, not merely when the management API replies that revocation succeeded. Coverage must include caches, proxies, existing connections, and low-traffic replicas.

For rotation, test both continuity of valid traffic and rejection outside the window. Proving that the new credential works does not prove the old credential stopped being accepted on time.

Test records should capture policy version, identity mappings, channel termination points, test issuers, cache configuration, timestamps, and per-path results. Use controlled test-environment credentials; never include production secrets in acceptance documents or logs.

## 11. Decision logging and observability

Distinguish authentication errors, authorization errors, and dependency errors. Collapsing everything into "unauthorized" makes it hard to spot an identity-service outage or a new trust configuration blocking all callers.

An illustrative authentication event:

~~~json
{
  "event": "service_authentication",
  "request_id": "example-request",
  "verifier": "billing-ingress",
  "method": "mtls-and-service-token",
  "principal": "workload:prod:orders-service",
  "decision": "accepted",
  "policy_version": 7,
  "revocation_state_age_seconds": 12
}
~~~

This is an illustrative structure, not a product interface. Acceptance here reflects only the authentication decision; business authorization decisions require a separate event or field.

Useful metrics include failure rate by reason, credential renewal failures, revocation data staleness, clock errors, and mismatches between channel identity and token identity. Do not use unbounded request IDs or credentials as labels on every metric.

Diagnostic details are for authorized personnel only. Responses to callers should suffice for contract-based error handling without exposing credential contents, key structures, or internal principal lists.

## 12. Phrasings that easily cause misunderstandings

| Insufficient phrasing | What is missing | How to clarify |
|---|---|---|
| "Services on the internal network are trusted." | Network location does not prove identity or permissions. | Specify issuer, evidence, and allowed-call matrix. |
| "TLS means two-way authentication." | May verify only one side or skip target checks. | State who verifies whom at which termination point. |
| "A valid certificate allows calling every API." | Authentication does not replace authorization. | Map principal and check action, tenant, and resource permissions. |
| "A decodable token is valid." | Integrity and acceptance conditions not yet checked. | Verify issuer, key, purpose, audience, time, and status. |
| "If the signature is valid, it works anywhere." | Token may belong to another service or environment. | Bind audience and trust domain. |
| "The proxy authenticated it, so the app trusts all headers." | Headers may come from clients or bypass paths. | Define a context contract and protect every entry path. |
| "Short-lived tokens automatically achieve immediate revocation." | Valid credentials or existing sessions may still be usable. | Set a revocation bound and enforce it across all verifiers. |
| "Let traffic pass temporarily when the identity service fails." | Turns missing evidence into a valid principal. | Specify caching, staleness bounds, and denial when conditions fail. |
| "Using mTLS with a bearer token binds the token to a key." | The two layers may be independent without binding verification. | If binding is required, specify the mechanism and dedicated tests. |

## 13. Maintaining requirements across the development lifecycle

During business analysis, list call paths, technical principals, and cases of acting on behalf of a user. During threat modeling, include impersonation, credential exposure, wrong audience, untrusted proxies, and uneven revocation.

During design, map each SR-STA requirement to the identity issuer, channel termination point, token verifier, authorization point, and status-update path. Never let one layer assume another layer performed a check without an explicit contract.

During development and acceptance, cover valid paths, invalid credentials, authenticated principals lacking permission, and dependency failures. In operations, monitor revocation effectiveness and renewal health, not only connection success rates.

Changing a gateway, adding a deployment region, switching issuers, exposing new endpoints, or changing delegation mechanisms can all shift trust boundaries. Update the matrix, verification profile, and evidence accordingly.

Practice exercise: an orders service calls a payment service, an inventory service, and an event broker. Identify the identities at each boundary, accepted evidence, audiences, per-tenant permissions, and how user context is propagated. Add measurable revocation requirements and a test case where the token has not expired, the connection remains open, and the identity has been revoked.
