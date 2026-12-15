# Short-lived credentials in workload identity

## 1. What problem do short-lived credentials solve?

An invoice-processing service needs to call an accounting API and read data from a storage repository. If the service uses an API key with no expiration date, a leaked copy in logs or backups can continue to be used until the organization discovers and disables that key. Every key rotation also requires redistributing it to all consumers.

A **short-lived credential** is authentication evidence with a short validity period that is reissued through a controlled process. Instead of keeping a secret used for months in configuration, the workload receives credentials usable for a limited period, then obtains new credentials when it needs to keep operating.

In IAM, a workload can be a service, container, virtual machine, CI/CD job, or scheduled job. Short-lived credentials help workloads prove identity without relying entirely on static secrets distributed manually.

Three concepts must be separated:

- **Workload identity:** who the workload is, such as `invoice-reader` in the production environment.
- **Credential:** the evidence the workload presents to the authenticating party, such as an access token or certificate paired with the ability to prove possession of the corresponding private key.
- **Access permission:** what that identity is allowed to do with which resources, under what conditions.

An expired credential does not mean the identity has been deleted. A new credential also does not automatically carry broader permissions than the old credential. Permissions must be determined by issuance policy and target service policy.

## 2. Common credential forms

| Credential form | How workloads use it | Key considerations |
| --- | --- | --- |
| Expiring access token | Sent when calling APIs | A copied bearer token can be reused while still valid unless additional bindings exist |
| Temporary access credential set | Uses identifier, secret, and session info per system mechanism | Must replace the whole set from issuance output; do not mix components from two separate issuances |
| Short-lived certificate | Used with private key in authentication protocols like mTLS | Public certificate is not secret; protecting the private key and renewal process is central |
| Leased database account | Uses a temporary account managed by an issuance system | Lease expiration or login expiration may not terminate already-open connections |
| Time-limited signed URL | Accesses a signed-for resource or operation | URL can act as a capability; whoever holds the URL can use it under signing conditions |

“Short-lived” describes lifetime, not a requirement that credentials use JWT. An opaque token can also be short-lived. A JWT has a signature, yet its payload can usually still be read; do not place secrets into the payload simply because the token is signed.

A token used to prove identity to an issuance system may also not work with a target API. For example, an ID token or assertion used in identity federation does not automatically become a valid access token for every service. The receiving party must check token type, issuer, audience, and protocol bindings.

## 3. Issuance flow for workloads

A typical design has four parties:

1. The workload wants to access a resource.
2. A platform or trusted source provides evidence about the workload.
3. The issuance system verifies the evidence and mints appropriate credentials.
4. The target service authenticates the credential and evaluates access permissions.

```mermaid
sequenceDiagram
    participant W as Workload
    participant P as Trusted platform
    participant I as Issuance system
    participant R as Resource service
    W->>P: Request workload evidence
    P-->>W: Evidence with scope and lifetime
    W->>I: Present evidence, request target resource access
    I->>I: Verify identity and issuance policy
    I-->>W: Short-lived credential with expiration timestamp
    W->>R: Call API using credential
    R->>R: Authenticate and check permissions
    R-->>W: Result
    Note over W,I: Obtain new credential before current copy expires
```

The evidence source can be a VM-attached identity mechanism, a service account token, a CI/CD job identity, or a platform-managed attestation mechanism. The issuance system should not blindly trust self-declared fields from the workload such as `service=invoice-reader` or `environment=production`.

For example, a deployment job can supply evidence about its repository, workflow, branch, and environment. Issuance policy needs to check attributes confirmed by the trusted source. Checking only the repository name while ignoring branch or environment can allow a job outside the intended scope to receive production permissions.

### The initial trust problem

To receive short-lived credentials, a workload needs a way to authenticate initially. This is the **bootstrap trust** problem. Replacing a static API key with a short-lived token while still using a permanent secret in the same config file to request the token leaves a long-lived point of risk in the system.

Platform-provided identities or identity federation can reduce the need to hold this secret directly. However, identity issuance endpoints, source tokens, and agent access permissions still need protection. An attacker controlling the workload can continue requesting new credentials even though each individual credential has a short lifetime.

## 4. How much does short lifetime reduce risk?

Suppose a credential is valid from 10:00 to 10:15. If stolen at 10:12, the remaining scheduled time is about three minutes. If stolen at 10:01, that interval is fourteen minutes. Actual usability also depends on whether the service enforces expiration, revocation, and additional bindings.

The basic bound can be expressed as:

```text
Remaining validity time = max(0, expiration time - current time)
```

Do not interpret this formula as “short-lived credentials guarantee small damage.” An attacker can read large volumes of data, create other accounts, or alter policies within that short window. If the credential has permission to create long-lived secrets, the impact can extend well beyond the initial credential's lifetime.

Three layers of control must work together:

- **Lifetime:** reduces how long an exposed credential can continue being used.
- **Permission scope:** limits accessible resources, operations, tenants, and environments.
- **Protecting the issuance path:** prevents attackers from continuously obtaining new credentials.

Short-lived credentials do not replace least privilege. A token with system-wide admin permissions for five minutes is still a high-impact credential.

## 5. Choosing TTL based on practical needs

TTL, or time to live, generally refers to how long a credential is permitted to remain valid from issuance. There is no single right TTL for every workload.

| Factor | Design question |
| --- | --- |
| Privilege level | Can the credential only read data, write data, or modify IAM permissions? |
| Workload pattern | Is this a continuously running API, a short job, or a multi-hour task? |
| Renewal capability | Does the application have an automated credential provider or does it read config once? |
| Issuer availability | How long can the system tolerate temporarily failing to obtain new credentials? |
| Issuance cost | Are there rate limits, signing costs, verification load, or attestation requirements? |
| Revocation mechanism | Can credentials be blocked early or do they rely mainly on expiration? |
| Target service behavior | Is expiration checked per request, at handshake, or per session? |

An excessively long TTL increases exposure duration when a credential leaks. An excessively short TTL increases issuance frequency and operational demands, especially when thousands of instances start up or renew simultaneously.

Illustrative example: a test service might receive a fifteen-minute token and start renewing when about three minutes remain. These numbers explain the mechanism, not a fixed recommendation for production. Actual renewal timing must account for latency, clock skew, issuance rate limits, and error handling.

Lifetime is controlled by the issuer and enforced by the receiver. A workload cannot extend validity by editing the expiration field in its cache. If policy requires a maximum TTL, the issuance system must enforce that limit even if the workload requests a longer lifetime.

## 6. Lifecycle management inside the application

Long-running applications should use a **credential provider** responsible for fetching and managing credentials. Business logic requests usable credentials from the provider, rather than reading a token at startup and holding it forever in a fixed variable.

The basic lifecycle includes:

1. Fetching the initial credential using a trusted identity source.
2. Storing the credential in memory along with necessary metadata.
3. Supplying the credential to requests with the matching scope.
4. Proactively fetching a new credential before the current one expires.
5. Atomically swapping the entire credential set after receiving and validating the new issuance result.
6. Retiring the old copy upon expiration or upon receiving an appropriate revocation signal.

### Renewal does not mean extending the old copy

A renewal usually creates a new credential with a new expiration time. The old credential may remain valid until its own expiration. Replacing the credential in cache does not automatically invalidate a copied old version.

Additionally, a short-lived access token does not mean the refresh token is also short-lived. If the system uses refresh tokens, the refresh token is a credential that must be protected, with its own lifetime, rotation, and revocation policy. Some workload models do not need refresh tokens; the workload re-presents identity evidence to obtain a new access token.

### Renew early with staggered timing

Do not wait until the exact last second to call the issuance system. Choose a buffer and a small random amount so instances do not renew simultaneously:

```text
Renewal time
    = expiration time
    - operational buffer
    - bounded random jitter
```

The buffer must cover the issuance process and expected clock skew. Jitter spreads load; it does not extend credential validity. If the issued lifetime is shorter than expected, the provider must adjust its schedule to the actual received lifetime.

For measuring intervals and retry delays, use a monotonic clock where possible. For absolute timestamps in credentials, synchronized system clocks and bounded clock-skew policies are needed. Do not fix clock errors by allowing long-expired tokens to still be accepted.

### Preventing multiple threads from requesting credentials concurrently

When multiple requests detect an expiring credential at once, they should not generate hundreds of identical issuance requests. The provider needs to coordinate per cache key so only one renewal task runs; other requests use the shared result or the current copy if it remains valid and has enough time for the intended operation.

Cache keys must reflect the full usage context, such as:

```text
(workload identity, tenant, audience, role or permission set, session conditions)
```

Using only the service name as a key can cause requests for one tenant to accidentally receive credentials for another tenant. Do not reuse a token issued for the accounting API to call the admin API simply because the same workload holds both permission types.

The following pseudocode illustrates coordination flow, not a complete authentication library:

```text
getCredential(context):
    key = buildCacheKey(context)
    current = cache.read(key)

    if current is still valid and renewal time not reached:
        return current

    return singleFlight(key, function():
        current = cache.read(key)
        if current is still valid and does not need renewal yet:
            return current

        try:
            issued = issuer.obtain(trustedEvidence(), context)
            validateIssuanceResponse(issued, context)
            cache.atomicReplace(key, issued)
            return issued
        catch issuance error:
            if current is still valid and has enough time for intended request:
                scheduleBoundedRetry(key)
                return current
            raise CredentialUnavailable
    )
```

Credential verification at the target service remains mandatory. Client-side checks only help the application manage credentials properly; clients have no authority to declare that a token must be accepted by the server.

## 7. Authentication and authorization at the target service

For signed tokens, the service must use a trusted verification mechanism rather than merely decoding the payload. Depending on the protocol, verification covers signature, allowed algorithms, trusted key source, issuer, audience, lifetime, and other required conditions. For opaque tokens, the service can rely on lookup or introspection per system design.

After successful authentication, the service must still decide permissions. For example:

```text
Identity: production invoice-reader
Audience: accounting-api
Granted operation: read invoices
Resource scope: tenant-42
Actual request: delete invoice belonging to tenant-77
Result: denied despite valid credential
```

Audience restricts the intended recipient; it does not replace per-resource permission checks. Conversely, an `invoice:read` permission is insufficient if the token was issued for a different audience.

## 8. Expiration, revocation, and existing connections

The following events have different meanings:

| Event | Impact to understand correctly |
| --- | --- |
| Stopping new credential issuance for workload | Blocks subsequent issuances; already issued credentials may still work |
| Credential expires | Receiving party must reject usage per authentication mechanism rules |
| Early credential revocation | Requires an enforcement mechanism observable by the receiver, such as status lookup or blocklists |
| Permission policy change | Impact depends on where permissions are evaluated and caching; permissions embedded in credentials may not auto-update |
| Stopping the workload | Does not guarantee credential copies exfiltrated outside also become invalid |

A self-contained JWT does not automatically know that the issuer changed its mind. If a service only verifies signature and expiration, the token can continue being accepted until it expires. Achieving early revocation requires designing additional appropriate mechanisms, while weighing sync latency and behavior when status checks fail.

Credential lifetime and connection lifetime also do not always match. An authenticated database connection or an established mTLS channel may continue living under the service's own policy. Explicitly define whether and when the system re-checks, caps session age, or closes connections, rather than assuming every connection terminates at the exact moment the credential expires.

If the application maintains a connection pool, credential rotation plans must also account for how new connections are created, maximum connection lifetime, and behavior for in-flight transactions.

## 9. Handling errors while preserving security boundaries

### Issuance system temporarily unreachable

If the current credential is still valid, the application can continue using it within allowed limits and retry issuance with backoff and jitter. Retry counts and total wait time must be bounded, respecting rate-limit signals if provided by the protocol.

If no valid credential remains, the application must fail or defer operations that depend on authentication. Do not switch to a pre-stored administrative API key or bypass permission checks to keep the service running.

### Request rejected on authentication

In protocols with specific authentication errors, the application can evict the exact cache entry, fetch a new credential, and retry within bounds when the cause warrants it. Avoid infinite token-issuance loops when the real error is wrong audience, wrong issuer, or invalid trust configuration.

Do not assume every `401` is caused by an expired token, or every `403` can be solved by refreshing. Rely on the service's error contract. A missing-permission error typically requires fixing the request or policy, not fetching more credentials with the same permissions.

For write operations like creating invoices or transferring funds, do not automatically replay a request without knowing whether the prior request executed. Retry only when the operation is idempotent, server-enforced idempotency exists, or the prior result has been verified.

### Clock skew

If multiple instances report tokens as not yet valid or unexpectedly expired, check time synchronization, token fetch latency, and renewal schedules. Widening clock-skew tolerance excessively can undermine the value of short TTLs.

## 10. Protecting credentials and the issuance path

Short-lived credentials remain sensitive data while in use. Several practical principles:

- Prefer in-memory caching and platform or SDK credential interfaces; avoid embedding credentials in source code, images, or CI/CD artifacts.
- Do not write tokens, private keys, session secrets, or full signed URLs into logs, traces, error messages, or test outputs.
- Protect transport channels and authenticate the issuer; do not disable TLS certificate verification when encountering connection errors.
- Restrict which processes or containers can access identity endpoints, agent sockets, and credential files. Short lifetimes do not replace OS-level permissions.
- When files are unavoidable, limit read permissions, lifetime, and mount scope; prevent files from entering backups or diagnostic bundles.
- Restrict permissions of the source identity and credential-requesting permissions. A workload allowed to read one data store does not need permission to request credentials for every role.

Environment variables do not automatically form a secure secret store; depending on the environment, they can appear in dumps, diagnostic tools, or process info. Evaluate not just where credentials are stored, but every component capable of observing or copying them.

## 11. Observability, auditing, and incident response

Monitor at least two event streams: **credential issuance** and **resource usage**. A successful issuance does not prove the workload only performs valid operations afterward.

Useful metrics include issuance failure rate, issuance latency, renewals per instance, remaining validity time at request start, and expiration rejection rate. Abnormal spikes can indicate clock errors, refresh storms, or crash-looping workloads.

Logs should include correlation IDs, workload identifiers, audience, issuance outcome, and expiration time when compliant with data policies. Do not use the full credential as a correlation ID; also do not log arbitrary payloads since claims may contain sensitive data.

When suspecting a credential leak, address simultaneously:

1. Block the new-issuance path if the workload or source evidence has been compromised.
2. Revoke or block already-issued credentials using mechanisms supported by the target service.
3. Audit executed actions, especially permission changes and creation of other credentials.
4. Clean up leak sources and restore the workload from a trusted state.
5. Handle remaining active sessions or connections per resource policy.

Waiting for tokens to expire is insufficient if the attacker can still request new tokens or has established another persistent access path.

## 12. Design example for the invoice-reading service

The `invoice-reader` service serves tenant-42 in production. Each instance obtains identity evidence from the platform and exchanges it for an access token usable only with `accounting-api`.

The policy is described conceptually as follows, not as configuration syntax for a specific product:

```text
Trusted source: platform-confirmed production identity
Allowed workload: invoice-reader
Token recipient: accounting-api
Operation: invoice:read
Resource: invoices of tenant-42
Lifetime: finite, capped by issuer-side maximum TTL
Permission to create or modify IAM credentials: not granted
```

The provider caches credentials separately by tenant and audience context, proactively renews before expiration, staggers timing across instances, and runs only one active refresh per key. The accounting API verifies both the token and tenant access permissions on every request per the authentication design.

If a token leaks, someone holding it is not permitted to read other tenants or pivot to the admin API merely because the token has not expired. If the workload itself is compromised, block the issuance mechanism and respond at the workload level; short TTL only limits each individual issued credential.

Through this example, short-lived credentials are part of access lifecycle management: identity is verified at issuance, permissions are scoped to the job, credentials are rotated automatically, and every use remains governed by target resource controls.
