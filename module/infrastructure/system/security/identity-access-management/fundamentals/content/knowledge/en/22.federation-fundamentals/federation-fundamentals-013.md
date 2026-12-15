# Federation Failure

## 1. What Is a Federation Failure?

A **federation failure** is a situation where an identity federation flow fails to complete as expected or fails to produce a valid access outcome. Users may fail to reach the Identity Provider — IdP, fail to authenticate, fail to return to the application, have identity evidence rejected, or finish signing in yet still be unable to use the resource.

In a federation flow, multiple components participate together: the browser, the application acting as Relying Party — RP or Service Provider — SP, the IdP, account sources, the network, signing keys, and lifecycle data. Therefore, a "login failed" screen is not enough to conclude the IdP is broken.

Three situations must be distinguished:

| Situation | Example | Meaning |
|---|---|---|
| Operational or integration error | Unreachable endpoint, misconfiguration, lost transaction state | Valid path needs to be restored |
| Valid rejection per controls | Evidence with wrong audience, expired, or out-of-scope account | System is protecting trust boundaries |
| Authentication succeeded but access denied | User lacks a role or is disabled at the application | Authorization and account lifecycle need inspection |

The goal of troubleshooting is not to make every sign-in succeed. The goal is to restore valid cases while continuing to reject invalid ones.

## 2. Breaking the Flow into Observable Stages

The following flow illustrates an OIDC sign-in under the Authorization Code Flow at a conceptual level:

```mermaid
flowchart TD
    A[Application creates sign-in transaction] --> B[Browser goes to IdP]
    B --> C[IdP handles authentication and policy]
    C --> D[Browser returns to callback]
    D --> E[Application correlates transaction]
    E --> F[Exchange authorization code per client config]
    F --> G[Verify ID token and related evidence]
    G --> H[Map identity, account, and organization]
    H --> I[Create application session]
    I --> J[Check permissions at resource]
```

SAML has different messages, bindings, and verification methods, yet stages still need identification: initiation, authentication, response delivery, evidence verification, mapping, and session creation.

When troubleshooting, the first question is **which valid stage completed last?** If no callback event ever reached the application, do not start by fixing role mappings. If the callback arrived yet no sign-in transaction was found, rotating signing keys may be irrelevant.

Correlation IDs sufficient to link events across components should be present. Parties may use different identifiers; maintain proper cross-reference relationships rather than expecting a single request ID to travel unchanged through every protocol.

## 3. Identify Blast Radius Before Changing Configuration

An error impacting all users usually points to a different problem than an error occurring on a single account. However, that is an investigation signal, not a root-cause conclusion.

Useful questions include:

- Are all applications affected, or only one client or SP?
- All organizations, or only one tenant or one trust relationship?
- Are only new sign-ins failing, or are existing sessions failing too?
- Does the error occur on all replicas or concentrate on a single node?
- Only one browser type, one network path, or one authentication method?
- Did errors start after changes to keys, certificates, proxies, clients, mappings, or policies?
- Do new users fail while existing users succeed, or vice versa?
- Is the error steady, or intermittent by rate and timing?

For example, only one replica rejecting tokens after key rotation may relate to caching or differing configuration versions. Only new users lacking internal profiles may relate to provisioning. Errors occurring only after opening multiple tabs over time may relate to transaction lifecycles, though concrete evidence is still required.

Do not use initial impressions to widen trust or loosen authentication conditions. Before each change, write down the hypothesis, the evidence to test, and the exact configuration scope involved.

## 4. Common Failure Categories

### 4.1. Unable to Reach the IdP or Backend Endpoints

Causes may include DNS, TLS, routing, firewalls, proxies, timeouts, or IdP service unavailability. Distinguish the path from the browser to the IdP from the path from the application backend to the token endpoint or metadata source.

The browser opening a sign-in page does not prove the application backend can exchange a code. The two network paths may use different proxies, DNS, or TLS trust configurations.

Verify hostnames, actual endpoints, connection errors, and occurrence timestamps from the exact component. Do not disable TLS certificate verification "just to make it run" in user-serving environments.

### 4.2. Wrong Client Registration or Receiving Endpoint

A redirect URI mismatch with registration can cause the IdP to reject the request or prevent the response from reaching the right place. With SAML, mismatched entity IDs, receiving endpoints, and bindings can also cause responses to be rejected.

Dev, test, and production environments must be kept separate. Do not use credentials or application identifiers from one environment and deliver results to another environment.

A reverse proxy can cause an application to compute the wrong public URL, such as the wrong scheme, host, or path. Base URLs must be configured and forwarded headers accepted only from trusted proxies. Never trust host or forwarding headers sent arbitrarily by clients.

Do not fix this by opening redirect URIs to an arbitrary wildcard scope. Receiving endpoints are part of the trust boundary.

### 4.3. IdP Denies Authentication or Policy Is Unmet

An account may be locked, expired, unauthorized for the application, fail MFA, or fail sign-in conditions. A user canceling the operation is also not an infrastructure outage.

Check outcomes and policies from authoritative sources while protecting privacy. Never ask users to give passwords or MFA codes to support personnel to "test on their behalf."

If an account has been offboarded or blocked due to an incident, denial is the outcome that must hold. Do not re-enable accounts merely to make the federation flow succeed.

### 4.4. Lost Correlation with the Sign-In Transaction

The application may fail to locate state created before redirecting to the IdP. Causes can include unshared session stores, unsent cookies, expired transactions, rotated cookie-protection secrets, or multiple tabs overwriting transaction data.

In multi-replica clusters, check where transaction state is stored and how nodes access it. Sticky sessions can change error symptoms yet do not solve all synchronization or node-loss issues.

Cookies must fit HTTPS, domain, path, and how responses travel through the browser. Different response modes or bindings can create different cross-site request behavior; evaluate `SameSite` against the live flow. Do not disable all cookie or CSRF controls to bypass correlation errors.

State, nonce, and related mechanisms serve different purposes. When mandatory correlation conditions fail, the application must reject; after fixing the root cause, initiate a fresh transaction.

### 4.5. Authorization Code Exchange Fails

In the OIDC Authorization Code Flow, the application must exchange the code using the exact client, redirect URI, and transaction protection mechanisms. Mismatched client credentials, PKCE, or endpoint configuration can make this step fail.

Authorization codes have a limited lifetime and are used per flow rules. A reused, expired, or differently bound code is not fixed by infinitely retrying the same request.

If a timeout occurs, understand processing state and protocol behavior. Do not assume every code-exchange operation is safely retryable like a data-read command. In some cases, a new sign-in must be initiated instead of reusing the old code.

Do not log codes, code verifiers, or client secrets for manual comparison.

### 4.6. Invalid Signature, Issuer, or Audience

The receiving party may fail to find the right key, use the wrong issuer configuration, or receive evidence intended for another application. A passing signature check does not substitute for the remaining conditions.

Questions to keep separate:

- Is the issuing source in an approved trust relationship?
- Does the verification key belong to that source and remain accepted?
- Do the algorithm and evidence type match the configured profile?
- Do audience and receiving destination match the current receiving party?
- Is an ID token being misused for an API requiring an access token?

Do not fetch keys from an arbitrary URL inside an untrusted message. When evidence fails verification, reject and investigate the cause rather than disabling signature checks.

### 4.7. Time Mismatches or Validity Conditions

Clock skew, processing latency, or transactions left open too long can render evidence not yet valid or expired under its conditions.

Compare system times and synchronize clocks across components. Distinguish event occurrence time, evidence issuance time, user authentication time, and message reception time.

Clock skew tolerance, if permitted by the profile, needs bounds and justification. Do not raise tolerance to huge values to mask misconfigured clocks or overly slow delivery flows.

### 4.8. Identity, Organization, or Permission Mapping Fails

Valid evidence may omit required attributes, carry a subject changed by a new configuration, or fail to match an internal account. Group claims may also be missing due to sharing scopes or issuance limits.

If the system cannot link the identity, do not automatically merge into an existing account merely because emails match. Preserve issuer scope, subject scope, and identity-linking procedures.

After authentication, a user may not have an account provisioned, have a blocked account, or lack resource permissions. Determine whether this is a provisioning error, mapping error, or authorization decision; do not add admin roles by default for testing.

## 5. Key Rotation, Caching, and Partial-System Incidents

A common scenario is the IdP starting to sign with a new key while some receiving parties do not yet have the updated verification data.

Suppose four application replicas serve sign-ins. Three replicas update keys properly, while one replica keeps a stale cache and fails to fetch new data. Users may see sign-ins intermittently succeed or fail depending on which node handles the request.

Compare:

1. When the IdP changed signing keys.
2. Key sources configured at each replica.
3. Metadata or JWKS fetch outcomes and last successful update time.
4. Key ID used, configuration version, and handling node.
5. Acceptance conditions for old keys, new keys, and evidence lifetimes.

In OIDC, an unknown `kid` can signal a need to check key-set updates from the configured source. It is not a reason to trust a key source self-designated by the sender. Reloading must also be rate-controlled so a stream of bogus values does not flood the IdP with requests.

Valid caches can help verify evidence signed with known keys when the key source is temporarily unreachable, if validity policies permit. Caches cannot verify a key never yet seen and must not extend trust indefinitely.

Planned key rotation differs from a compromised key. If a key is compromised, continuing to accept it to preserve sign-in success rates can perpetuate forgery risks. Recovery must follow incident response decisions and update keys, configurations, and related sessions as needed.

## 6. Collecting Evidence Without Exposing Secrets

Diagnostic data should suffice to pinpoint the failed stage and condition, without turning the logging system into a credential store.

Illustrative log record:

```yaml
eventType: FEDERATION_LOGIN_REJECTED
correlationId: login-correlation-482
occurredAt: "2026-11-26T03:20:00Z"
applicationId: partner-portal
trustId: partner-b
protocol: OIDC
phase: ID_TOKEN_VALIDATION
reasonCode: SIGNING_KEY_UNAVAILABLE
replicaId: portal-node-04
configurationVersion: 18
nextAction: INVESTIGATE_CONFIGURED_KEY_SOURCE
```

This is an illustrative internal schema and error code, not mandatory standard error names. Reason codes should distinguish missing key, invalid signature, issuer mismatch, and other causes, rather than collapsing everything into "token invalid."

Processing duration, sanitized response codes, or appropriately protected user identifiers may also need recording. Collect only fields needed for investigation purposes.

Do not place into routine logs:

- Passwords, MFA codes, client secrets, or private keys.
- Authorization codes and PKCE code verifiers.
- Intact tokens, session cookies, or assertions containing sensitive data.
- Full personal claims just to spot one mismatched field.

A HAR file, screenshot, or callback capture can also contain credentials and personal data. If collection is genuinely required, control access, redact sensitive data, and manage retention periods appropriately. Do not paste real tokens into public decoding tools.

User screens should display appropriate messages and support codes, while technical details remain restricted to authorized personnel. Do not arbitrarily expose account status or tenant details to unauthenticated parties.

## 7. Investigation Process with Clear Hypotheses and Scope

### Step 1 — Identify Symptoms and Timing

Record the application, trust relationship, user category, timestamp, and failed stage. Distinguish consistent failures from intermittent ones, user cancellations from system timeouts, and legitimate rejections from broken configurations.

### Step 2 — Trace a Single Transaction

Follow correlation IDs from the application to the IdP and involved components. Identify the last stage with evidence of success; do not rely solely on browser messages.

### Step 3 — Compare Actual Configurations

Check exact issuer, client or entity ID, receiving endpoint, key source, mapping version, and referenced secrets. Compare across replicas and environments without exposing secret values.

If errors began after a deployment, examine specific changes. A change near the failure time is a hypothesis worth testing, not yet proof of causality.

### Step 4 — Test Hypotheses with Minimal Evidence

For example, to test key caching, check key-fetch results at the failing node. To test lost transactions, inspect the session store and cookies of that exact flow. Do not change multiple variables simultaneously, as it obscures whether the cause was fixed or merely masked.

### Step 5 — Recover Within Permitted Scope

Apply the identified fix, update configuration, or roll back when appropriate. If a rollback could restore a trust, mapping, or credential revoked for security reasons, assess that impact; never treat rollback as universally harmless.

### Step 6 — Verify Both Acceptance and Rejection Cases

Verify new sign-ins across involved nodes, accurate identity mapping, and properly scoped permissions. Simultaneously confirm that evidence from wrong sources, wrong targets, or expired windows continues to be rejected.

If the issue involves tenants or groups, test both authorized subjects and out-of-scope subjects. Success with an administrator account does not prove normal user flows are restored.

## 8. Controlled Recovery and Maintaining Availability

### Do Not Open Permissions to Mask Verification Errors

When identity cannot be verified as required, the system must not create new sessions with unproven identities. "Fixes" such as dropping signatures, accepting any issuer, assigning broad default roles, or turning off MFA for all users alter controls without solving the error cause.

A fallback to another IdP also requires a pre-designed trust relationship and identity mapping. Do not switch sources and link accounts by email merely because the primary source is down.

### Existing Sessions Must Be Handled According to Root Cause

If only the token endpoint is temporarily unavailable, valid existing application sessions may continue per their own policies and lifecycles. Operations requiring step-up authentication may still be blocked.

If the cause is a compromised IdP, leaked signing key, or over-permissive mapping, already-created sessions may also fall within investigation and revocation scope. Do not apply the same session handling to every incident type.

### Retries and Load Limits

Bounded retries can suit some transient connectivity errors, yet must respect operation semantics. Do not infinitely retry sign-in or exchange an old code. A deterministic verification failure will not be fixed by retrying with the same evidence.

Timeouts, backoff, and circuit breaking for calls to failing services can prevent request storms. Design them to report failures clearly and never accidentally bypass authentication steps.

### Emergency Access

If an organization maintains break-glass procedures, managed identities and credentials, narrow scope, monitoring, and post-use audits are required. This is a pre-prepared mechanism, not an ad-hoc login path added during an outage.

Resilience also requires assessing the impact of concentrating many applications onto the same IdP, directory source, DNS, metadata source, or authentication infrastructure. Redundancy helps only when tested against real dependencies.

## 9. End-to-End Scenario: Failure After Key Rotation

A partner portal application starts experiencing sign-in errors after a planned key rotation. Existing sessions still read data, while a portion of new sign-ins fail.

Investigation process:

1. The IdP records successful authentication; the browser returned to the callback.
2. The application exchanges the code successfully, yet one replica reports lacking a matching key to verify the ID token.
3. Remaining replicas use the same issuer and possess the new key set.
4. The failing node cannot reach the JWKS source due to egress configuration differing from the other nodes.
5. Operations fixes connectivity to the exact configured source and updates via the supported mechanism.
6. Retesting shows the failing node has received the matching key and verifies new sign-ins.

The fix scope is connectivity and key data at that node. There is no need to open other issuers, drop audience checks, or alter user mappings.

After recovery, confirm:

- All replicas run the desired configuration version.
- New sign-ins succeed for valid subjects.
- Evidence from other issuers or intended for other applications remains rejected.
- Expired codes or transactions cannot be reused.
- Alerting triggers when a node fails to update from the key source.

If the old key had been compromised rather than rotated on schedule, response must add incident response measures. Never restore trust in a compromised key merely to get old flows working again.

## 10. Monitoring and Preventing Recurring Failures

Failures should be tracked by stage rather than only total failed sign-ins:

| Stage or Signal Group | Operational Value |
|---|---|
| Initiation and redirect | Detects wrong public URLs, clients, or routes to IdP |
| Authentication at IdP | Distinguishes user cancellations, policy denials, and service errors |
| Callback and transaction | Detects lost state, sessions, or cookies |
| Code exchange | Detects endpoint, credential, PKCE, or code-lifecycle errors |
| Evidence verification | Distinguishes key, signature, issuer, audience, and time issues |
| Mapping and provisioning | Detects missing attributes, wrong tenants, or missing accounts |
| Session creation and access | Detects session errors and separate authorization denials |

Rates should be segmented by application, trust, node, and appropriate time windows. Do not treat every mistyped password or lack of permission as a federation outage; simultaneously, do not ignore spikes in rejections that may reflect misconfiguration or attack behavior.

Preventive measures may include:

- Versioned configuration management and change control for trust.
- Drills for key rotation, metadata failures, and connectivity recovery.
- Checking clock synchronization and consistency across replicas.
- Appropriate test accounts to verify flows without arbitrarily using personal identities.
- Testing wrong issuer, audience, time, and transaction cases in permitted environments.
- Runbooks with owners, check stages, evidence protection, and rollback conditions.
- Reconciling accounts or permissions created during mapping errors.

Synthetic checks should not create production privileges merely to probe sign-in health. Choose minimal permissions and avoid turning test accounts into unmanaged access paths.

## 11. Self-Check

1. Why does "IdP recorded success" not prove the application sign-in succeeded?
2. What checks does an error occurring on only one replica after key rotation suggest?
3. Why must state or nonce checks not be dropped just to work around lost-transaction errors?
4. When is initiating a new sign-in required instead of retrying the same authorization code?
5. Why must existing sessions be handled differently between a network outage and a signing-key compromise?
6. After fixing a sign-in error, which rejection cases should be tested to confirm trust boundaries remain intact?
