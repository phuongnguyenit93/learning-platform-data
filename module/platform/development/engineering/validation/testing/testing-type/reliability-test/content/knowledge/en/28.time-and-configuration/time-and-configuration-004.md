# Token, Certificate, or Credential Expiration During Operation

*Chapter: Time and Configuration*

In the VALIDATION_TESTING_TYPE_RELIABILITY_TEST module, reliability testing must verify that a service continues operating when tokens, digital certificates, or credentials expire, are revoked, or are rotated while the system is under load. These authentication artifacts are typically issued with bounded lifetimes. A service may run steadily for hours and then suddenly fail to call a database, broker, external API, or secret manager when a credential expires. If many instances refresh credentials simultaneously, the refresh process can also cause traffic spikes, cascading authentication failures, or service disruption.

This lesson focuses on understanding the lifecycle of access tokens, refresh tokens, certificates, and service credentials; distinguishing expiration from revocation and rotation; identifying impacts on in-flight requests and long-lived connections; designing safe refresh mechanisms; and building controlled tests to verify the service recovers before users are impacted.

The goal is not merely proving the application receives a new token. The team must prove that the new credential carries the right identity and permissions, is distributed to the right components, connections and tasks transition safely, in-flight operations are neither lost nor duplicated, and the system stops using the old credential after the mandatory cutoff time.

## 1. Distinguishing Expiration, Revocation, Rotation, and Authentication Errors

These events often surface as 401, 403, or TLS errors, yet their causes and handling differ.

| Concept | Meaning | Example | Primary handling |
|---|---|---|---|
| Expiration | Credential has passed its validity deadline | Access token expired, certificate past notAfter | Refresh or reissue credential |
| Revocation | Credential is invalidated before or at its expected expiry | Refresh token revoked, certificate placed on revocation list | Stop using credential, reissue per policy, and investigate cause |
| Rotation | Replacing an old credential with a new one via a process | Rotating DB password, rotating signing key, issuing new certificate | Distribute, verify, and transition with appropriate overlap |
| Invalid credential | Value or structure is rejected | Bad token signature, wrong password, untrusted certificate chain | Check issuer, configuration, and integrity |
| Authorization failure | Identity is authenticated but lacks required permissions | Valid token missing required scope or role | Fix permissions per least privilege; do not retry indefinitely |
| Clock skew | Clocks across components diverge | Client thinks token is valid while server treats it as expired | Synchronize clocks and apply bounded leeway |

Do not handle every authentication error by immediately refreshing the token. For example, a 403 due to missing permissions is usually not fixed by refreshing; a revoked token may require re-authentication or re-issuance from scratch; signature errors may stem from bad JWKS/key configuration. Proper error classification prevents retry storms and avoids masking misconfigurations.

### 1.1. Expiration Is a Time-Based Event

Credentials usually contain or come with an expiration boundary. For JWTs, the **exp** claim denotes the time after which the token is no longer accepted; current time must precede this boundary, optionally with a small leeway per policy. In OAuth token responses, **expires_in** indicates the validity duration starting from issuance according to the provider's convention.

Certificates have a validity interval from **notBefore** to **notAfter**. Passwords or API keys may not embed timestamps themselves; their lifetimes are managed by the issuing system, policy, or secret manager.

Applications must know the time source and validity rules for each credential type. Do not assume all credentials can be refreshed the same way.

### 1.2. Rotation Is Not the Same as Expiration

Rotation is a process of replacing a credential, which can happen before the old credential expires. The goal is to limit how long a secret stays in use, satisfy security policies, or rotate keys periodically.

A safe rotation process typically includes an overlap phase:

1. Issue the new credential.
2. Deliver the new credential to consumers or workloads.
3. Verify the new credential works.
4. Shift traffic or connections to the new credential.
5. Monitor errors and confirm no consumer still uses the old credential.
6. Revoke the old credential after transition completes.

If the old credential is revoked before consumers receive the new one, the system may lose connectivity. Conversely, keeping the old credential active too long increases exposure time for a secret slated for replacement. Overlap duration should match distribution speed, cache TTLs, and connection lifetimes.

### 1.3. Revocation Requires More Urgent Handling Than Normal Expiration

A credential may be revoked due to suspected compromise, employee departure, permission changes, or security incidents. In such cases, continuing to use the old credential just to preserve overlap may be inappropriate.

The design must distinguish scheduled rotation from emergency revocation:

- Scheduled rotation can use overlap and gradual transition.
- Emergency revocation must stop use of the affected credential per policy, even if disruption occurs.
- New credentials must be issued from a trusted source and permissions re-verified.
- Determine whether existing sessions or connections authenticated by the old credential must be closed or re-evaluated.

## 2. Credential Types and Where They Are Used

Credentials can exist across many layers of a distributed system. A test plan must inventory broadly enough so it does not test only user tokens while overlooking service-to-service or background tasks.

| Type | Where used | Expiration/invalidity symptoms |
|---|---|---|
| OAuth access token | API gateway, service-to-service, external APIs | 401, invalid_token, token expired |
| OAuth refresh token | Client or service requesting new access token | invalid_grant, refresh denied, token reuse |
| Internally signed JWT | API, worker, service mesh, or job | exp exceeded, invalid signature/key ID |
| mTLS client certificate | Service-to-service, broker, database connections | TLS handshake or client authentication failure |
| Server TLS certificate | Ingress, API, load balancer | Client rejects expired certificate or invalid chain |
| Database credential | Connection pool, migration, batch job | Authentication failed, login denied |
| Broker credential | Producer, consumer, connector | SASL/authentication error, connection rejected |
| Cloud short-lived credential | SDK, workload identity, object storage | Token expired, signature/authentication rejected |
| API key or service secret | External API, webhook, integration | 401/403 or credential invalid |
| Signing/encryption key | Signing tokens, decrypting secrets or backups | Signature verification/decryption failure |

A single service can hold multiple credentials simultaneously. For example, an API accepts user JWTs, uses workload identity to call a secret manager, uses mTLS to call internal services, and uses a database password to open connections. Each credential has its own issuer, lifetime, cache, and rotation mechanism.

### 2.1. Building a Credential Inventory

For each credential, record non-sensitive attributes:

- Credential ID or reference, without recording the secret value.
- Credential type and purpose.
- Issuer or issuing system.
- Principal/service account and scope/role.
- Consumers or workloads using it.
- Issuance time and lifetime.
- Refresh, rotation, or revocation mechanism.
- Storage location and distribution mechanism.
- Related caches, connection pools, or sessions.
- Owner and remediation runbook.
- Pre-expiration metrics/alerts.

The inventory must include scheduled jobs, infrequently active workers, connectors, integrations, and break-glass accounts. A credential used only once every few days can still trigger unexpected failures when its schedule fires.

## 3. Lifecycle of Access Tokens and Refresh Tokens

### 3.1. Access Tokens

An access token is sent by a client to a resource server to prove access rights for a limited period. The token may be a signed JWT verified via signature or an opaque token requiring introspection at the authorization server.

For JWTs, a resource server typically checks:

- Signature and allowed algorithms.
- Issuer (iss).
- Audience (aud).
- Expiration (exp) and optionally nbf.
- Required scopes, roles, or claims.
- Key ID (kid) and matching verification key.
- Additional policies such as tenant, client, or token type.

A JWT with a valid signature but wrong audience must still be rejected by that API. An unexpired token missing the required scope must also not be permitted to execute the operation.

For opaque tokens, the resource server may call an introspection endpoint or cache results per policy. When a token is revoked, introspection caching can delay enforcement. Understand the cache window and revocation limits.

### 3.2. Refresh Tokens

A refresh token is used to obtain a new access token without requiring interactive re-authentication by the user or workload. It typically has a longer lifetime than an access token and must be protected more strictly.

Some systems enforce refresh token rotation: upon each successful refresh, the authorization server issues a new refresh token and invalidates the old one. If a client reuses an old refresh token, the server may treat it as token theft and revoke the entire token family.

This creates a concurrency risk: two instances refreshing the same old token simultaneously can cause one to succeed and the other to trigger reuse detection. Clients must coordinate refreshes so only one refresh is in flight for the same session/token family.

### 3.3. When to Refresh an Access Token

Do not wait until the exact second of expiration to refresh. Refresh ahead by a safety margin sufficient to cover:

- Latency calling the authorization server.
- Bounded retries.
- Clock skew.
- Time to distribute the token to workers.
- Pending or queued requests.
- Temporary authorization server slowdowns.

Refresh timing can be computed as expires_at minus refresh_margin, plus jitter so instances do not all refresh at once. With expires_in, record the receipt time and compute the deadline with an appropriate clock; do not rely on parsing the token unless the provider guarantees JWT format.

### 3.4. Keeping the Old Token During Temporary Refresh Failures

If the refresh endpoint fails transiently, the old access token may still be valid. The application can continue using the old token for its remaining lifetime per policy while retrying the refresh with backoff and jitter.

Do not continue using an expired token. Do not retry refresh indefinitely. If the refresh token is revoked or expired, transition to a state requiring re-authentication/re-issuance, emit actionable errors, and avoid futile request loops.

## 4. Credential Expiration Mid-Request or Mid-Transaction

### 4.1. When Is a Request Authenticated?

Typically, a resource server validates an access token upon receiving a request. Once a request is authenticated and begins processing, token expiration while the transaction runs does not necessarily abort the transaction automatically. Actual behavior depends on architecture, re-validation policy, and processing duration.

For streaming requests, WebSockets, long polling, or long-running tasks, define clearly whether the token is checked once at setup or re-evaluated throughout the session. For sensitive operations, the system may require reauthorization prior to a commit step or critical action.

### 4.2. Failure Windows

| Window | Situation | Risk |
|---|---|---|
| Before request is authenticated | Token already expired | Request rejected; client must refresh |
| After authentication, before processing | Token expires or is revoked | Policy may require stopping or allowing already-accepted request |
| Mid-transaction | Credential expires while operation is running | Transaction should not silently auto-rollback by default |
| After commit, before response | Connection or auth session drops | Client does not know outcome, may retry |
| During refresh | Multiple workers refresh concurrently | Token rotation race or refresh storm |
| Opening a new connection | Credential expired | New connections fail even while old connections still work |
| Job resuming after idle period | Credential expired long ago | Batch/consumer fails immediately on startup |

Testing must distinguish authentication failures from business errors. If the server committed but the client received a 401/connection reset at a downstream layer, retries require idempotency to avoid duplicate side effects.

### 4.3. Rules for In-Flight Operations

The design should define:

- Are already-authenticated requests allowed to finish after exp?
- Does revocation take effect immediately or on the next check?
- Do long-running tasks require dedicated tokens or credential delegation?
- If a credential expires before commit, is the operation canceled or continued?
- If the client loses the response, can it query status via an operation ID?
- Do retries preserve the same idempotency key?

Do not apply one blanket rule to every operation. A long read report may be allowed to finish after token expiry if authenticated at request start; a privileged administrative action may require re-checking permissions before commit.

## 5. TLS and mTLS Certificate Expiration

### 5.1. Certificates Have a Validity Interval

An X.509 certificate typically includes notBefore and notAfter timestamps, issuer, subject, subject alternative name (SAN), public key, and CA signature. Clients verify the chain, hostname/SAN, validity period, and trust policy.

An expired certificate causes new TLS connections to fail. With mTLS, both client and server may need valid certificates; expiration on either side causes handshake rejection.

### 5.2. Open Connections and New Handshakes

An important nuance: certificates are normally verified during the TLS handshake. An already-established TLS connection does not necessarily drop at the exact instant a certificate expires; many systems keep using the existing connection until it closes or another policy intervenes. New connections, reconnects, or session resumption may require re-verifying the certificate depending on the TLS stack and deployment policy.

Thus, a service can keep running on an old connection pool while every new connection fails. The outage only surfaces when the pool needs to open a new connection, an instance restarts, or traffic spikes.

Testing must actively create these scenarios:

- New connections after certificate expiration.
- Connection pool needing to scale up new connections.
- A connection closing and requiring reconnect.
- New instances starting after the old certificate expires.
- Certificate rotation while connections remain open.
- One side updating its certificate while the other side has not updated its trust chain.

### 5.3. Verifying the Certificate Chain

Do not check only the leaf certificate's expiration date. Verify:

- Leaf certificate is valid.
- SAN matches hostname.
- Intermediate certificates are complete.
- Root CA is trusted.
- Key usage and extended key usage are appropriate.
- New certificate matches its private key.
- New chain is trusted by consumers.
- Certificate revocation policy is properly enforced if the system uses OCSP/CRL or equivalent.

A new certificate with valid dates but a missing intermediate or wrong SAN will still break handshakes.

### 5.4. Zero-Downtime Certificate Rotation

A typical process includes:

1. Issue new certificate and verify chain.
2. Distribute certificate and private key over a secure channel.
3. Update trust store if CA/chain changed.
4. Reload or restart components per supported capability.
5. Open new connections and verify handshakes.
6. Shift connection pools or traffic.
7. Monitor TLS errors and connection success rates.
8. Revoke old certificate once consumers have migrated.
9. Confirm no instances or connectors still use the old certificate.

If the CA changes, a trust overlap period may be needed: consumers trust both old and new CAs during transition, then remove the old CA as planned. For emergency revocation, prioritize security policy and verify impact scope.

## 6. Database, Broker, and Cloud Credential Expiration

### 6.1. Database Credentials

Database passwords or tokens may be used at connection establishment. Many connection pools authenticate when opening a connection and keep connections open long-term.

When a password expires or rotates:

- Existing connections may keep working depending on database and policy.
- New connections from the pool may fail.
- The pool can gradually drain as old connections close.
- App restarts can force all new connections to require the updated credential.
- Migrations or batch jobs waking after idle periods can fail before the main API shows symptoms.

Testing must force the pool to open new connections after rotation, verify secret reloading, retry limits, and recovery time. Do not test only a single query over an existing connection.

### 6.2. Broker Credentials

Producers and consumers may authenticate via SASL, OAuth, mTLS, or username/password. Credential expiration can affect:

- New connections.
- Reauthentication on existing connections if supported by broker/client.
- Consumer group membership or heartbeats.
- Producer publishing and acknowledgements.
- Connectors, schema registries, or admin clients.

If a consumer loses authorization and leaves the group, message backlog can grow. Once a new credential is issued, the consumer must rejoin the right group, resume from a valid offset, and avoid duplicate effects on message redelivery.

### 6.3. Cloud Short-Lived Credentials

Workload identity or STS typically issues short-lived credentials. SDKs may auto-refresh from a metadata endpoint or identity provider. Risks include:

- Credential cache fails to refresh properly.
- Instances cannot reach the metadata endpoint.
- Clock skew causes credentials to be treated as expired early.
- Refresh token/role assumption denied by policy.
- Some workers hold stale credentials in memory.
- SDK or custom code lacks automatic refresh support.

Testing must verify both the credential issuance path and the consumer using the credential. One successful call to the metadata endpoint does not prove all workers replaced old credentials.

## 7. Clocks, Leeway, and Safety Margins

### 7.1. Clock Skew

Tokens and certificates rely on time. If issuer, client, and resource server clocks diverge, tokens can be treated as not yet valid or prematurely expired.

Sources of skew:

- Unsynchronized NTP/chrony.
- VM or container host drift.
- Sudden clock adjustments.
- Timezone bugs when parsing timestamps.
- Code using local time instead of UTC.
- Using wall-clock time for duration measurements.

Use UTC timestamps to store absolute instants. Use monotonic clocks for timeouts and durations within a process. Synchronize clocks across hosts and monitor drift.

### 7.2. Leeway Is Not a Fix for Broken Clocks

Some JWT validators allow a small clock tolerance or leeway to absorb clock differences. Excessive leeway extends acceptance of expired tokens or weakens revocation policies. Set values based on measured skew and security policy.

Do not widen leeway to hide NTP drift. If a node is off by several minutes, fix the time source and re-verify.

### 7.3. Refresh Margin and Jitter

Can be defined as:

**refresh_at = expires_at - safety_margin - random_jitter**

Where:

- safety_margin covers token issuance latency, network delay, and clock skew.
- random_jitter spreads refreshes across instances.
- expires_at must be computed from a trusted time source matching the issuer's semantics.

Do not pick a margin too short to finish refresh in time; nor refresh too early causing unnecessary load on the authorization server. Monitor refresh latency and remaining credential lifetime to tune it.

## 8. Designing a Safe Refresh Mechanism

### 8.1. Refreshing Before Expiration

A service can check credential lifetime before sending requests or via a background schedule. A common pattern is refreshing when remaining lifetime drops below a threshold. Handle races when multiple requests concurrently detect an expiring token.

### 8.2. Single-Flight or Refresh Locks

If 100 requests simultaneously notice a token is about to expire, do not issue 100 refresh calls. Use in-process single-flight or appropriate distributed coordination so one refresh is shared across requests using the same credential.

Design considerations:

- Locks must have timeouts and leases.
- Refresh results must be published atomically.
- Waiting workers must not hold unbounded resources.
- If refresh fails, workers must not retry all at once.
- Across multiple instances, do not use local locks if token rotation has shared state requiring cross-instance coordination.
- Do not let a lock expire while an older worker can still overwrite a newer token.

### 8.3. Refresh Token Rotation and Concurrency

When the authorization server rotates refresh tokens, the client must durably persist the new token before using it for the next refresh. If the process crashes after the server issues a new token but before the client persists it, the client may retain only the invalidated old token.

Check:
- Is the refresh response durably persisted before reporting completion?
- Can two instances refresh the same token simultaneously?
- Is the old token subject to reuse detection?
- If the response is lost, does the client have a session recovery path?
- If the token family is revoked, what is the re-authentication workflow?

For critical credentials, store refresh state with concurrency control and auditing. Never write refresh token values into logs or traces.

### 8.4. Distributing New Credentials

Once a new credential is issued, all consumers must receive the new version. Options include secret manager watches, polling, sidecars, mounted volumes, SDK refreshes, or deployment rollouts.

Check:

- How quickly do consumers detect a new version?
- When a mounted file updates, does the process actually reload it?
- Does the connection pool open new connections using the new credential?
- Do old workers keep stale credentials cached?
- Can normal rotation roll back to the old credential?
- During emergency revocation, how is rollback prevented from reusing the revoked credential?

A secret file changing on disk does not guarantee the application loaded the new value. Use metrics or probes confirming the active version/reference without logging secret values.

## 9. Behavior When Refresh Fails

### 9.1. Classifying Refresh Errors

| Error | Interpretation | Action |
|---|---|---|
| Timeout/5xx | Authorization or secret service transiently failing | Retry with backoff/jitter within deadline |
| 429/rate limit | Exceeded refresh quota | Respect Retry-After, reduce concurrency |
| invalid_grant | Refresh token expired, revoked, or reused | Stop repeated refreshes; require session re-issuance per policy |
| invalid_client | Client authentication/config incorrect | Check client credentials and config |
| invalid_scope | Requested scope not granted | Fix config/permissions; do not retry verbatim |
| Signature/key error | JWKS or signing key mismatch | Refresh key set per policy and investigate issuer |
| Certificate validation error | Invalid chain, hostname, validity, or trust | Fix certificate/trust; do not disable TLS verification |
| Clock-related error | Token not yet valid or expired due to drift | Check time sync and leeway |

### 9.2. Using the Old Credential While Still Valid

If refresh fails transiently and the current credential is not yet expired, the service may keep using it per policy. Bound the duration and retry attempts, and alert when remaining lifetime gets low.

Do not use a credential after expiration just to preserve availability if the resource server will reject it or policy forbids it. Never bypass signature, certificate, or audience checks to work around transient failures.

### 9.3. Graceful Degradation

When credentials cannot be refreshed, the system can:

- Continue features that do not require the affected dependency.
- Pause accepting new tasks on flows requiring that credential.
- Buffer requests in a bounded queue if semantics allow.
- Return retryable errors with an appropriate Retry-After header.
- Mark dependency state as degraded.
- Safely pause consumers while preserving offsets/checkpoints.
- Serve reads from cache if freshness policy permits.

Do not let queues grow unbounded or keep accepting requests the system cannot process. Once new credentials become available, ramp traffic back in a controlled way to avoid backlog bursts.

### 9.4. Do Not Retry Every 401/403 Error

Some clients have a rule to refresh whenever receiving a 401. Constrain this behavior:

- Refresh at most once per request/token generation.
- Distinguish expired/invalid token from permission denied.
- Do not refresh and resend requests whose payload or operation cannot be safely retried without idempotency.
- Preserve the same idempotency key across retries.
- If refresh succeeds yet the request still gets 401, stop retrying and investigate issuer/audience/scope.
- If the server committed before the error response, query transaction status before resending.

## 10. Credential Rotation Without Disrupting Connection Pools

### 10.1. Connection Pools Can Retain Old Credentials

A pool may create hundreds of connections using a single password or token. When a new credential is issued, existing connections do not necessarily update their authentication state automatically. If the server revokes the old credential, existing connections may be closed or rejected by policy depending on the platform.

A transition process may include:

1. Load the new credential into the secret store.
2. Verify a test connection using the new credential.
3. Update runtime configuration/reference.
4. Create new connections or roll the pool via a rolling strategy.
5. Route requests to new connections.
6. Close old connections per drain policy.
7. Verify no connections still use the old credential.
8. Revoke the old credential.

### 10.2. Pool Rotation and In-Flight Transactions

Do not close all connections at once if transactions are in flight. Drain or wait for transactions to finish within a deadline. If emergency closure is required due to compromise, the system must handle unknown transaction outcomes and reconcile by operation ID.

Testing must observe:
- Pool active/idle/waiting counts.
- Connection creation failures.
- In-flight transactions.
- Drain duration.
- Retried or failed request counts.
- Duplicate/missing business effects.
- Time until all new connections use the new credential version.

### 10.3. Long-Lived Connections

Brokers, databases, WebSockets, and gRPC streams can hold long-lived connections. Expiration of the credential used at handshake does not necessarily close open connections. However, reconnects or reauthentication may fail once the credential expires.

Clarify for each protocol:
- Is authentication performed only on initial connection or periodically re-evaluated?
- Does credential expiry affect existing connections?
- Does the server actively close sessions upon revocation?
- Can the client refresh/re-authenticate without losing offsets or state?
- Upon reconnect, can it resume safely?

Do not extrapolate HTTP behavior to brokers or databases. Test against the real protocol and client library.

## 11. Designing Controlled Expiry and Rotation Tests

### 11.1. Selecting Environment and Credential Type

Start in local, integration, or staging environments with dedicated test credentials. Do not intentionally expire production credentials or revoke shared credentials without explicit approval.

Record:
- Test issuer/secret manager/certificate authority.
- Credential ID/reference and version.
- Affected consumers/services.
- Current TTL and expiration timestamp.
- Clock source and leeway.
- Refresh/rotation mechanism.
- Related connections/sessions.
- Scope and stop conditions.

Never store real secrets in test artifacts.

### 11.2. Using Short TTLs or Controlled Time Providers

To test expiration, use short token TTLs from a test issuer, short-lived test certificates, or an application-level time provider/fake clock. The goal is to test timing logic without waiting long in real time.

Keep in mind:
- An application fake clock does not alter the clock of an authorization server or database.
- If testing both client and resource server, both must have compatible time control.
- The TLS stack's certificate validation may use the OS clock rather than an application fake clock.
- Never distort shared system clocks to simulate expiry.
- When testing real TLS, use test certificates with appropriate validity periods or a test CA environment.

### 11.3. Scenarios to Cover

| ID | Situation | What to verify |
|---|---|---|
| EXP-01 | Token nears expiry under normal traffic | Pre-expiry refresh, no wave of 401s |
| EXP-02 | Token expired before a new request | Client refreshes and sends request safely |
| EXP-03 | Token expires during a long request | Behavior matches policy; transaction is not lost |
| EXP-04 | Refresh endpoint timeout/5xx | Backoff, jitter, valid old token still used |
| EXP-05 | Refresh token revoked/expired | Retries stop, transitions to re-auth state |
| EXP-06 | Multiple workers refresh concurrently | Single-flight/coordination prevents races |
| EXP-07 | Refresh response lost after new token issued | State recovers per contract, no false reuse |
| EXP-08 | Certificate expires when opening new connections | TLS handshake fails cleanly with alerts |
| EXP-09 | Certificate rotated while pool is active | New connections use new cert, old connections drain safely |
| EXP-10 | DB password changes while pool holds old connections | Pool transitions gradually, no business flow disruption |
| EXP-11 | Broker credential expires and consumer reconnects | Consumer rejoins, offset and dedup remain accurate |
| EXP-12 | Cloud short-lived credential expires | SDK/workload identity refreshes and maintains access |
| EXP-13 | Clock skew | Bounded leeway, drift alerts, overly skewed tokens rejected |
| EXP-14 | Emergency revocation | Old credential stops being used per policy, new credential verified |

### 11.4. Execution Procedure

1. Select a test credential and list every consumer using it.
2. Record credential reference/version, issuer, expiry, scope, and initial state.
3. Run baseline workload and business probes.
4. Confirm refresh, authentication, and connection pool metrics are active.
5. Configure a short TTL or prepare the expiry window in the test environment.
6. Start a workload covering new requests, long requests, and background jobs.
7. Observe pre-expiry refresh and new credential distribution time.
8. Inject controlled refresh faults if required by the scenario.
9. Inspect requests, transactions, messages, and connections during the transition window.
10. Verify all required consumers adopt the new credential version.
11. Revoke the old credential per rotation or revocation scenario.
12. Verify no consumers still use the old credential and no bypass path exists.
13. Reconcile data, backlog, and in-flight tasks.
14. Remove faults, restore test configuration, and archive evidence.

### 11.5. Stop Conditions

Abort the test if:
- Credentials are injected/revoked outside the intended scope.
- Out-of-scope services are impacted.
- New credentials cannot be issued or distributed.
- A refresh storm exceeds quotas or degrades dependencies.
- Connection pool exhausts and business flows breach safety thresholds.
- Business operations are lost or duplicated outside criteria.
- Certificates/secrets leak into logs or artifacts.
- Telemetry cannot identify which consumers still use the old credential.
- Original configuration or trust store cannot be restored.

Before running, know how to reissue credentials, reload consumers, and restore connections. Never start without a stop path and an accountable owner.

## 12. Observability and Pre-Expiration Alerting

### 12.1. Recommended Metrics

| Metric | Meaning |
|---|---|
| credential_expiry_seconds | Remaining time until expiry by credential reference |
| credential_refresh_attempts_total | Total refresh attempts |
| credential_refresh_failures_total | Refresh failures by error class |
| credential_refresh_duration_seconds | Refresh latency |
| credential_version_in_use | Version/reference currently used by consumers |
| auth_failures_total | Authentication failures by dependency and error class |
| tls_handshake_failures_total | TLS handshake failures |
| connection_pool_wait_seconds | Connection wait duration |
| connections_created_total | Newly created connections |
| stale_credential_consumers | Consumers not yet switched to new version |
| token_refresh_inflight | In-flight refresh operations |
| clock_offset_seconds | Clock offset relative to reference source |

Never attach token values, passwords, or private keys as labels. Use only safe IDs/references and avoid excessive cardinality.

### 12.2. Threshold-Based Alerting on Remaining Time

Alert across tiered thresholds:
- Approaching expiry: sufficient lead time for routine rotation.
- Near expiry: confirm refresh/rotation has started.
- Critical: no new credential exists or consumers still use the old credential.
- Expired: authentication or TLS failures are occurring.

Thresholds depend on issuance and distribution lead time. Certificates requiring manual issuance/approval need earlier alerts than access tokens that auto-refresh in seconds.

### 12.3. Avoiding Credential Leakage in Telemetry

Logs should capture:
- Credential reference/version.
- Issuer or dependency.
- Error class and status code.
- Refresh timestamp.
- Remaining time until expiry.
- Consumer/service ID.
- Correlation/run ID.

Never log:
- Full access/refresh tokens.
- Passwords or API keys.
- Private keys.
- Authorization headers.
- Secret response bodies.

For investigation, use controlled hashes/references, never the credential itself as a correlation ID.

## 13. Example: Access Token Expiration in Service-to-Service Calls

Suppose the Order service calls the Inventory service using OAuth client credentials. The access token has a short TTL; each Order instance caches and refreshes its token independently.

### 13.1. Scenario

- 6 Order instances are serving traffic.
- All share the same client identity but cache tokens locally.
- The token is about to expire shortly.
- The authorization server slows down for several seconds.
- Some requests need to open new connections to Inventory.

### 13.2. Risks

If all 6 instances refresh simultaneously right as the token nears expiry, the authorization server gets hit by a burst. If refresh fails, some instances keep using the old token until expiry, after which new requests fail with 401. If every 401 triggers its own refresh, a refresh storm can erupt. If the client retries reservation creation with a new key, inventory may be reserved multiple times.

### 13.3. Expected Behavior

- Refresh begins ahead of expiry with jitter.
- Each instance runs at most one in-flight refresh per token generation.
- Transient refresh failures retry with backoff.
- The old token is used only while valid and permitted by policy.
- Upon receiving a new token, the instance verifies audience/scope and updates the cache atomically.
- Request retries preserve the same operation ID/idempotency key.
- Inventory reservation produces at most one side effect.
- Metrics identify any instance that has not updated its token version.
- Once the old credential expires or is revoked, no new requests use it.

### 13.4. Measurement Criteria

| Metric | Target outcome to prove |
|---|---|
| Refresh burst | Does not exceed concurrency/quota limits |
| Auth error rate | Within defined threshold |
| Refresh latency | Completes before expiry margin |
| Stale consumers | Drops to 0 within deadline |
| API p95/p99 | Meets SLO or degraded target |
| Reservation count | One reservation per operation ID |
| Retry amplification | Within retry budget |
| Recovery time | From refresh error until all instances hold valid credentials |

Specific numbers must be set from the test environment's actual SLOs and quotas.

## 14. Example: mTLS Certificate Expiration in a Connection Pool

A service uses mTLS to call a broker. The client certificate is mounted from a secret manager. The broker maintains long-lived connections; the client opens new connections only when the pool scales out or an existing connection drops.

### 14.1. Scenario

- The current certificate is nearing expiration.
- A new certificate is issued and mounted into some instances.
- One instance fails to reload the file and retains the old certificate in memory.
- Existing connections keep working, masking the fault initially.
- When the broker closes a connection, the client reconnects with the old certificate and the handshake fails.

### 14.2. What to Check

- Does the secret manager distribute the new version to all instances?
- Does the process reload both certificate and private key?
- Are the certificate chain/SAN/issuer valid?
- Do new connections complete the handshake successfully?
- Are old connections drained without losing in-flight messages?
- Does the consumer group retain or restore membership?
- Do offsets/checkpoints and inbox state prevent lost or duplicate side effects?
- Do alerts detect instances still holding the old certificate?

### 14.3. Acceptance Criteria

- All instances requiring mTLS transition to the new certificate version.
- New connections pass chain and hostname validation.
- Old connections close per drain policy.
- Consumers resume from valid offsets.
- Zero duplicate or missing business effects.
- No certificates/private keys written to logs.
- Old certificate is revoked after transition completes, per policy.

## 15. Recovery After Credential Expiration or Revocation

A recovery workflow must identify the cause, issue new credentials, distribute them, transition consumers, and reconcile.

### 15.1. Execution Sequence

1. Identify credential reference, type, issuer, and affected consumers.
2. Classify as expiration, revocation, invalid signature, permission failure, or clock skew.
3. Determine whether it is a security incident or a scheduled rotation.
4. Issue new credential from an approved source.
5. Verify scope, audience, role, certificate chain, and validity.
6. Distribute the new credential to consumers.
7. Reload token caches, secret caches, or connection pools per policy.
8. Verify new requests/connections succeed.
9. Close or drain old sessions if needed.
10. Monitor stale consumers, auth errors, and retry backlog.
11. Reconcile operations processed during the error window.
12. Revoke the old credential and close the incident once criteria are met.

### 15.2. Assessing Data Impact

Credential failures can fail a request before writing data, or occur after a side effect has already committed. Therefore, for write operations:

- Record operation IDs and idempotency keys.
- Query transaction state after timeouts or connection resets.
- Verify acknowledged writes persist.
- Check whether messages were redelivered.
- Reconcile duplicate effects.
- Do not retry with a new key while outcome is unknown.

### 15.3. Failback and Revoking Old Credentials

After service recovery, do not automatically restore an old credential if it was revoked for security reasons. Normal rotation may allow rollback during the overlap window; emergency revocation must keep the old credential disabled.

Record:
- New version used by each consumer.
- Time when the last consumer stopped using the old version.
- Revocation result.
- Whether old sessions/connections remain open or closed.
- Which credentials require upcoming rotation.
- Temporary or break-glass permissions that must be revoked.

## 16. Expiry/Rotation Test Specification Template

The YAML template below describes a test run. Use safe references and metadata only; never include token values, passwords, or private keys in the file.

~~~yaml
experiment:
  run_id: "<unique-run-id>"
  service: "<service-name>"
  scenario: "<credential-expiry-or-rotation>"
  environment: "<approved-test-environment>"
  build: "<commit-or-version>"

credential:
  reference: "<secret-or-certificate-reference>"
  type: "access_token | refresh_token | certificate | database | broker | cloud"
  issuer: "<issuer-or-secret-manager>"
  consumer_scope: ["<service-or-worker>"]
  version_before: "<version-reference>"
  issued_at_utc: "<timestamp>"
  expires_at_utc: "<timestamp>"
  refresh_margin: "<duration>"
  clock_leeway: "<duration>"
  revocation_mode: "normal_rotation | emergency_revoke | not_applicable"

rotation:
  version_after: "<new-version-reference>"
  overlap_window: "<duration>"
  distribution_method: "<watch-poll-reload-rollout>"
  reload_method: "<sdk-refresh-signal-restart>"
  connection_policy: "<reuse-drain-recreate>"
  old_credential_retire_condition: "<all-consumers-confirmed>"

fault:
  type: "expiry | refresh_timeout | refresh_5xx | revoke | tls_expiry | clock_skew"
  trigger: "<controlled-test-trigger>"
  duration: "<bounded-duration>"
  fault_id: "<unique-fault-id>"

workload:
  request_rate: "<rate>"
  long_running_operations: "<count>"
  background_jobs: "<count>"
  connection_pool_size: "<count>"
  retry_policy: "<attempts-backoff-jitter-deadline>"

expected:
  auth_error_rate: "<threshold>"
  stale_consumers_after_deadline: 0
  duplicate_business_effects: 0
  missing_acknowledged_effects: 0
  refresh_concurrency_limit: "<limit>"
  service_restored_criteria: "<business-probe-and-sli>"

evidence:
  credential_version_in_use: "<safe-reference>"
  refresh_metrics: "<metric-reference>"
  auth_tls_logs: "<redacted-log-reference>"
  connection_pool_state: "<artifact-reference>"
  transaction_inventory: "<artifact-reference>"
  reconciliation_report: "<artifact-reference>"

assessment:
  refresh_result: "pass | fail | inconclusive"
  consumer_rollout_result: "pass | fail | inconclusive"
  data_integrity_result: "pass | fail | inconclusive"
  rto_observed: "<duration>"
  limitations: ["<known-evidence-gap>"]
~~~

Fields that do not apply must be recorded as not_applicable; unmeasurable fields must be marked unavailable with a reason. Never mark pass before evidence exists.

## 17. Common Mistakes

- **Waiting until a token expires to refresh:** the first requests after expiry may fail. Refresh ahead by a safety margin.
- **All instances refreshing at once:** creates a burst on the authorization server. Use jitter and single-flight.
- **Issuing a new refresh token without durable persistence:** a process crash can lose the new token, leaving only the invalidated old one.
- **Refreshing on every 401/403 error:** masks scope, audience, or permission errors. Classify errors before refreshing.
- **Using an old token after expiration:** resource servers reject it or policies are violated. Only use old tokens while valid and permitted by policy.
- **Checking only certificate expiration:** chain, SAN, EKU, or trust store may still be wrong. Run full certificate validation.
- **Assuming certificate expiry drops existing connections:** established connections may persist until reconnect or re-validation policy triggers. Force new connections in tests.
- **Updating only the secret file:** processes or connection pools may retain old credentials. Verify active versions and actual reloads.
- **Revoking the old credential before consumers transition:** causes unnecessary outages during normal rotation. Use controlled overlap.
- **Keeping a compromised credential for availability:** emergency revocation must follow security policy, then reissue and recover.
- **Ignoring clock skew:** tokens get rejected as not-yet-valid or expired early. Monitor clocks and set small justified leeway.
- **Overlooking infrequently active workers:** batch jobs can fail with expired credentials when waking up. Inventory all consumers.
- **Not draining connection pools:** in-flight transactions may drop with unknown outcomes. Use drain policies and reconciliation.
- **Retrying without idempotency:** committed operations may execute twice after auth/connection errors. Keep operation IDs and keys stable.
- **Logging tokens or private keys:** increases credential exposure risk. Log only references/versions and error classes.
- **Not checking stale consumers:** an old instance may still use a credential about to be revoked. Track versions per consumer.

## 18. Checklist Confirming Credential Expiry Is Handled Safely

- [ ] Credential inventory lists APIs, workers, jobs, brokers, databases, and integrations.
- [ ] Every credential has an issuer, owner, consumers, scope, expiry, and rotation policy.
- [ ] Expiration, revocation, rotation, and authorization failures are distinguished.
- [ ] Refresh starts ahead of expiry with justified margin and jitter.
- [ ] Refresh token rotation is coordinated, avoiding unintended concurrent reuse.
- [ ] New credentials are persisted and distributed durably.
- [ ] All required consumers confirm the new version is in use.
- [ ] Tokens have valid issuer, audience, scope, signature, and lifetime.
- [ ] Certificates have valid chain, SAN, EKU, trust, and validity period.
- [ ] Connection pools open new connections after rotation.
- [ ] Long-lived connections drain/reconnect per protocol.
- [ ] Clock synchronization and leeway are controlled.
- [ ] Failed refreshes use backoff, jitter, retry limits, and deadlines.
- [ ] TLS verification is never bypassed and expired credentials are not used.
- [ ] In-flight requests and transaction outcomes follow policy.
- [ ] Retries preserve idempotency keys and produce no duplicate effects.
- [ ] Stale consumers reach 0 before revoking old credentials in normal rotation.
- [ ] Emergency revocation is not rolled back outside policy.
- [ ] Metrics/alerts contain no secret values.
- [ ] Data, backlog, RTO, and fully recovered status are reconciled.

## 19. Conclusion Criteria

A test passes when it proves:

1. Credentials expire or rotate at the designed time and scope.
2. Refresh/rotation detects the event and acts before business flows breach thresholds.
3. New credentials carry valid issuer, principal, audience, scope, validity, and trust chain.
4. All required instances, workers, jobs, and connection pools adopt the new credential.
5. No consumers use the old credential past the transition deadline or revocation point.
6. In-flight requests are neither lost nor produce duplicate side effects.
7. Refresh failures do not cause retry storms or exhaust quotas.
8. Alerts and telemetry detect near-expiry credentials, refresh failures, and stale consumers without leaking secrets.
9. Service restored and fully recovered states are verified by probes, SLIs, backlog, and reconciliation.
10. RTO/RPO are measured if expiry caused disruption or required data recovery.

Outcome classification:

- **PASS:** credentials transition per policy; business flows continue or recover within thresholds; zero lost/duplicated data; all consumers use valid versions.
- **FAIL:** credential expiration causes disruption exceeding thresholds, consumers continue using revoked credentials, refresh triggers cascading errors, or side effects are lost/duplicated.
- **INCONCLUSIVE:** insufficient telemetry to identify consumer/version, unknown transaction outcomes, or inability to verify certificate/credential state.

Credential expiration is a predictable operational event. With a complete inventory, coordinated refresh and rotation, synchronized clocks, controlled connection transitions, and data reconciliation, systems can handle expiry without turning routine credential changes into service outages.
