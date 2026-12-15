# Short-lived credential

## 1. What is a short-lived credential?

A **short-lived credential** is an authentication credential or access token with a short usable lifetime whose expiration is actually enforced by the receiving party. After expiration, the credential must not continue to be used to establish new access under the system's contract.

For example:

- Access tokens with an expiration timestamp.
- Temporary credentials issued by a credential service to a workload.
- Client certificates or SSH certificates issued for a bounded interval.
- Dynamic database accounts or passwords with managed leases.
- Credentials issued after activating privileged access for a limited duration.

There is no fixed number of minutes at which every credential type is considered short-lived. The appropriate duration depends on risk, granted actions, refresh capability, availability of the issuer, and how recipients enforce expiration.

A string carrying an `expires_at` field that the API never checks does not create an actual validity boundary.

Credential lifetime must be distinguished from identity lifetime. A service may exist for years while each of its credentials remains valid for only a short window. Granted permissions can also change between credential issuances.

## 2. Distinguishing expiration, refresh, rotation, and revocation

| Concept | Meaning | What it does not automatically guarantee |
| --- | --- | --- |
| Expiration | Credential is no longer accepted after the specified timestamp | Does not invalidate before that timestamp |
| Refresh or re-issuance | Obtaining a new credential through an allowed mechanism | Does not automatically prove old permissions remain valid |
| Rotation | Transitioning to a new credential or key version | Does not guarantee the old credential was revoked immediately |
| Revocation | Invalidating a credential, grant, or session via a system mechanism | Does not take effect instantaneously across all components until propagated and enforced |
| Session expiration | Ending a login or access context | Does not automatically cause every issued token to be rejected by every API |

An access token might expire after ten minutes while a user session lasts several hours and a refresh grant has a separate lifecycle. These numbers are only illustrative; do not use access token lifetime to infer the lifetime of the entire session.

For certificates, distinguish certificate lifetime from private key lifecycle. Issuing short-lived certificates for the same key does not turn that key into a short-lived key.

For dynamic database accounts, lease limits work properly only if the issuing system and database execute appropriate expiration or revocation workflows. Do not assume a timestamp in a management system automatically closes all open connections.

## 3. What risks does it reduce and what limits remain?

### 3.1. Limiting the usage window of a stolen credential

Suppose a credential is leaked at 10:08:

```text
Credential A expires at 10:10.
Credential B expires the next day.
```

If all recipients check expiration properly and unauthorized re-issuance is prevented, credential A has a shorter remaining window than credential B.

This is the primary benefit: reducing the window during which a leaked credential can be used for new access.

Nevertheless, someone holding the credential can still perform granted actions immediately while it remains valid. Therefore, short-lived credentials must be paired with:

- Least privilege.
- Explicit tenant, API, and resource scopes.
- Protection in transit and at storage locations.
- Monitoring and revocation capabilities where supported.
- Controls over issuing or refreshing subsequent credentials.

A credential with a very short lifetime that carries system-wide administrative rights can still cause major damage.

### 3.2. Does not solve all forms of misuse

Short-lived credentials do not automatically prevent:

- Using the credential immediately after theft.
- Attackers capturing the refresh token or permission to call the credential-issuing service.
- A compromised workload continuously requesting new credentials.
- Secrets being written to logs on every re-issuance.
- Overly broad permissions in another tenant or environment.
- Impacts that already occurred, such as downloaded data.

Bearer tokens can generally be used by whoever possesses them within the scope accepted by the API. Short lifetime limits duration, but does not by itself prove the sender is the original workload or device.

Mechanisms binding a credential to a sender's key, if supported and properly enforced by the system, can add protection. They still do not replace permission limits and protecting the component holding the key.

### 3.3. Expiration does not undo prior side effects

A request accepted before credential expiration may have spawned a job or opened a long-lived connection. Further handling depends on the protocol and policy.

It is necessary to clarify:

```text
Does expiration block new requests?
Are open connections re-evaluated?
Do already-accepted jobs keep running?
Who has permission to retrieve job results?
Are checks repeated before steps causing sensitive side effects?
```

Do not infer from an expiration field that all running tasks will automatically halt at the exact same moment.

## 4. Lifecycle of issuing short-lived credentials

A common model:

```mermaid
sequenceDiagram
    participant W as User or workload
    participant I as Credential-issuing service
    participant P as State and policy source
    participant R as Resource or API

    W->>I: Request credential for specific scope
    I->>I: Authenticate requester
    I->>P: Check current grant and permissions
    P-->>I: Permitted scope and time limit
    I-->>W: Credential with bounded validity
    W->>R: Send request with credential
    R->>R: Verify credential, permissions, and lifetime
    R-->>W: Result within granted scope
    W->>I: Request new credential when permitted
```

The issuing service may be an authorization server, credential broker, workload identity system, or appropriate provisioning service. Not every product supports the same credential types and revocation mechanisms.

### 4.1. Authenticate the request source before issuing

Do not issue credentials merely because a request self-declares:

```json
{
  "workload": "report-exporter",
  "tenant_id": "tenant_a",
  "permissions": ["reports:read"]
}
```

The fields above describe intent; they do not prove the caller is that workload or has permissions in tenant A.

The issuer must authenticate using a trusted mechanism, check grants, restrict client-requested permissions, and check current state. For workloads, environment or platform identity can support bootstrapping when configured properly. Do not assume a request from an internal network has the right to request any credential.

### 4.2. Lifetime must not exceed grant limits

Issuance limits can be expressed conceptually:

```text
expires_at must be no later than:
  current time + policy-allowed duration,
  grant expiration time,
  underlying session or delegation context expiration time
  if those limits apply to this credential type.
```

If a privileged grant only has three minutes remaining, do not issue a credential allowing that permission for another hour without corresponding constraints.

Granted permissions must also fall within the intersection of principal permissions, client limits, tenant, and target resources. Shortening lifetime is not a reason to widen scope.

### 4.3. Protect the credential-issuing component

The issuer typically holds the power to mint many valuable credentials. Control access to it, signing keys or root secrets, trust configuration, and its auditing.

Issuing short-lived tokens with a long-lived signing key does not eliminate the need to protect the signing key. If the issuer is compromised, an attacker can keep minting new credentials within whatever scope the receiving systems accept.

## 5. Recipients must enforce lifetime and scope

### 5.1. Verify contents before trusting them

For JWT access tokens, the API must verify according to its contract, for example:

- Accepted token type.
- Allowed signature, algorithm, and key.
- Issuer within trusted sources.
- Audience matching the API.
- Relevant time conditions.
- Tenant and scope matching the request.
- Revocation status or current permissions if the model requires checking.

Merely decoding the payload to read the expiration timestamp is insufficient. A forged token can self-declare a long lifetime and broad permissions.

For opaque tokens or server-looked-up credentials, verification must use a trusted state source. For certificates or dynamic passwords, recipients enforce per the corresponding protocol and product mechanism, rather than mechanically applying a JWT workflow.

A credential that is not expired yet carries the wrong tenant or wrong audience must still be denied.

### 5.2. Clocks and clock-skew tolerance

Distributed systems need sufficiently consistent time to check expiration. A clock-skew tolerance may be configured per practical mechanisms, but must be small, justified, and controlled.

Do not add an unbounded "grace period" whenever a client sends an expired token. If every API extends validity differently, credential lifetime loses consistent meaning.

A client's early refresh window to proactively obtain a new credential differs from the skew tolerance a server uses during verification.

```text
Client refreshes early:
  reduces the probability of sending a nearly expired credential.

Server checks expiration:
  decides whether the credential is still accepted.
```

Clients can use the received lifetime to schedule refresh, while the server remains the authority deciding request validity.

### 5.3. Evaluate enforcement points accurately

Components requiring attention include APIs, gateways, downstream services, databases, file stores, and long-lived connections.

If a gateway verifies tokens but an API has another unprotected entry path, TTL at the gateway does not protect that shortcut.

If a database authenticates only at connection open, credential expiration may only block new connections. Check actual behavior of the specific system and manage connection age or session revocation if requirements demand it.

A time-limited file download URL must also be understood under the file server's contract. URL expiration does not revoke already-downloaded data and does not by itself prove the user of the URL is the original recipient.

## 6. Securely refreshing credentials

### 6.1. Re-issuance must have a still-valid authorization basis

Users may use a refresh grant to receive a new access token if supported by the system. Workloads may use platform identity or a broker session to request the next credential.

The common requirement is that the issuer must check applicable conditions at re-issuance time. Do not copy old permissions forever merely because the previous issuance succeeded.

If membership is revoked or a workload is no longer granted permissions in a tenant, the re-issuance chain must stop per designed mechanisms and validity targets.

An access token lasting only minutes paired with an unprotected refresh token can still enable prolonged access. Root credentials enabling onward issuance typically need special protection.

### 6.2. Proactively refresh before expiration

A process can refresh before the current credential expires, leaving buffer time for network handling and retries.

Principles:

- Choose a buffer aligned with lifetime and actual latency.
- Add jitter so multiple instances do not request re-issuance simultaneously.
- Use a single-flight mechanism per context where needed so only one thread refreshes.
- Retry with bounded attempts and backoff, rather than hammering continuously.
- Do not continue using an expired credential merely because refresh failed.

Pseudocode:

```java
Credential credentialFor(AccessScope scope) {
    Credential current = cache.current(scope);

    if (current != null
            && current.isUsableNow(clock.now())
            && !current.needsRefreshSoon(clock.now())) {
        return current;
    }

    return refreshCoordinator.singleFlight(scope, () -> {
        Credential latest = cache.current(scope);

        if (latest != null
                && latest.isUsableNow(clock.now())
                && !latest.needsRefreshSoon(clock.now())) {
            return latest;
        }

        try {
            Credential issued = issuer.issueForCurrentGrant(scope);
            credentialChecks.requireValidForScope(issued, scope);
            cache.replace(scope, issued);
            return issued;
        } catch (TemporaryIssueFailure failure) {
            Credential fallback = cache.current(scope);

            if (fallback != null
                    && fallback.isUsableNow(clock.now())
                    && policy.allowsUseUntilExpiry(scope)) {
                return fallback;
            }

            throw new CredentialUnavailable(failure);
        }
    });
}
```

This is illustrative code, not a complete program. `isUsableNow` must reflect conditions the system knows it must check, not merely comparing timestamps if the credential is known to be revoked.

The example only permits continued use of the current credential when it remains valid and policy allows it. Do not reuse expired credentials, self-extend TTL, or fall back to an unintended long-lived secret.

Every cache key must preserve the right principal, tenant, audience, scope, or other dimensions affecting the credential. Do not let a credential issued for tenant A be retrieved while the process handles tenant B.

### 6.3. Transitioning when two credentials are simultaneously valid

An overlap window may exist between old and new credentials to avoid disruption. This window needs clear limits and rules.

For example:

```text
Old credential: valid until 10:10.
New credential: issued at 10:08.
From 10:08 to 10:10: may coexist per policy.
```

During updates, prevent race conditions where a late re-issuance response overwrites a newer credential. Architecture-appropriate versioning, issuance IDs, or atomic replacement may be needed.

If the credential type supports revoking the old credential after transition, define the right timing relative to in-flight requests. Do not assume receiving a new credential automatically invalidates the old one.

### 6.4. Choosing lifetime balanced against operability

Overly long lifetimes increase exposure windows upon credential theft. Very short lifetimes increase re-issuance frequency and dependency on the issuing service.

Factors to weigh:

| Factor | Impact on design |
| --- | --- |
| Sensitivity and granted permissions | Strong permissions typically require tighter limits and controls |
| Revocation capability | Without early revocation, expiration carries a larger burden |
| Issuer availability | Outages may prevent workloads from receiving new credentials |
| Latency and rate limits | Refresh needs buffers and load distribution |
| Long-running tasks | Must define renewal or mid-task re-checking |
| Connectivity | Not every workload can continuously reach a broker |
| Operational goals | Must know which tasks halt when a valid credential cannot be obtained |

Do not pick a TTL merely from an example value in documentation or to reduce calls to the issuer.

## 7. Early revocation and controlling the re-issuance chain

### 7.1. Expiration is a bound, not the entire revocation mechanism

If a token expires at 11:00 but is known compromised at 10:50, immediate blocking may be needed rather than waiting ten minutes.

System-dependent mechanisms can include:

- Server-side token state checks.
- Revoking sessions or grants and propagating state to enforcement points.
- Blocked credential lists when the resource server actively checks them.
- Disabling accounts or identities within the required scope.
- Revoking dynamic accounts, certificates, or onward issuance rights per product capabilities.

A locally verified JWT can continue being accepted until expiration if the API lacks a state source or corresponding update mechanism.

Do not assume rotating a signing key is the way to revoke a single token. Changing signing keys can affect many tokens and depends on key distribution, caches, and recipient acceptance policies.

### 7.2. Onward-issuance credentials can be the bigger risk point

When a refresh token or bootstrap credential is leaked, an attacker can obtain many consecutive short-lived credentials.

Consider the entire chain:

```text
Root identity or credential
  → granted authorization
  → refresh or broker session
  → short-lived access credential
  → resource access.
```

Revoking only the current access token without addressing compromised onward-issuance rights allows new credentials to keep appearing.

Depending on the mechanism, you can use grant lifetime limits, idle timeouts, re-authentication requirements, refresh token rotation, or reuse detection. These capabilities must be supported by the issuer and client; they are not automatic properties of every refresh token.

### 7.3. Compromised workloads require root remediation

If a running workload is compromised and continues proving its identity, lowering TTL will not automatically stop it from requesting new credentials.

Handle the affected workload, grant, key, or identity through incident response, then inspect remaining sessions and credentials. Restarting a process while keeping the exposed grant path intact may fail to resolve the root cause.

## 8. Applying to users and workloads

### 8.1. Privileged user access

An operator may be granted temporary administrative rights after additional authentication and satisfying an approval workflow.

The credential must accurately reflect:

```text
Who is granted?
Which environment or tenant is administered?
Which actions are allowed?
What is the approval basis?
When does it start and end?
```

Once the privileged window ends, do not keep issuing new credentials carrying those privileges merely because the regular login session remains active.

Preserve the ability to distinguish the acting identity, activated privilege, and affected resource in audit logs.

### 8.2. Service-to-service access

Workloads should receive credentials tailored to the target API and needed permissions. Do not arbitrarily forward tokens intended for API A to API B.

If a service acts on behalf of a user, clarify how user permissions constrain downstream actions. Do not let a service's broad credential turn every client request into an allowed operation.

A credential broker can issue temporary permissions per workload identity, but broker endpoints must also be protected against unauthorized callers. Metadata credentials or runtime issuance paths should not be arbitrarily forwarded outward by the application.

### 8.3. Databases and background tasks

Dynamic database credentials need coordination with connection pools. Workloads may need to use new credentials for new connections, stop reusing old connections per policy, and handle authentication errors when leases change.

Do not assume every database revokes open connections identically. Actual behavior must be verified against the active provisioning mechanism.

For background jobs, pass the job identifier, tenant, and required authorization basis rather than defaulting to placing a user access token into a long-lived payload. Consumers must have a mechanism to obtain valid credentials at execution time matching the permission model.

If a job is permitted to run longer than a user session, that authorization must be explicit in the design. Do not extend user credentials merely to avoid defining job permissions.

## 9. Credential protection and operational observability

A short-lived credential is still a secret if possessing it permits access. Protect it in transit, in memory, in storage, and across handoffs between components according to credential type.

Never write raw credentials into:

- Request or response logs.
- Error messages.
- Traces and telemetry events.
- Configuration files or source code.
- Test reports or screenshots.

Safe references and necessary metadata may be recorded:

```text
principal=service_report_exporter
tenant=tenant_a
audience=report-api
credential_ref=cred_92a
issued_at=10:00
expires_at=10:10
grant_ref=grant_41
event=CREDENTIAL_ISSUED
```

Credential identifiers must also be managed according to sensitivity and data-linkage capability; do not use the credential value itself as a correlation ID.

Useful metrics include re-issuance success rate, issuance latency, expired-credential errors, retry counts, nearly expired credentials, and revocation enforcement rate within target SLA.

When the issuing service is disrupted, you must know which workloads are about to run out of credentials and which functions will be affected. Good observability helps handle outages without creating an authentication-bypass fallback.

## 10. Required test scenarios

| Scenario | Required outcome |
| --- | --- |
| Valid, unexpired credential with matching permissions | Access strictly within granted scope |
| Expired credential at recipient | Not accepted for new access outside contract |
| Client modifies expiration timestamp | Fails verification mechanism |
| Unexpired credential with wrong tenant or audience | Denied |
| Grant revoked before re-issuance | Does not continue issuing old permissions against policy |
| Refresh token or onward-issuance right revoked | Refresh chain halts per designed mechanism and validity goal |
| Issuer temporarily fails while current credential remains valid | Behavior follows policy, bounded retries |
| Issuer fails and current credential is expired | Does not self-extend or fall back to unintended long-lived secret |
| Multiple threads detect refresh needed simultaneously | Does not trigger stampede or overwrite with stale version |
| Multiple instances refresh near the same time | Load is distributed per designed mechanism |
| Two tenants share a process | Cache never hands out cross-tenant credentials |
| Clock skew within defined tolerance | Consistent behavior around boundary timestamps |
| Credential revoked while token or cache remains valid | Reflects committed revocation capability and latency |
| Connection or job spans past expiration time | Handled per defined contract, without assuming automatic stop |
| Logging on issuance or refresh failure | Does not expose credentials or root secrets |

Short-lived credentials narrow the window during which an access right can be used without re-issuance. Effectiveness depends on the issuer scoping permissions properly, recipients enforcing validity, refresh flows maintaining authorization basis, and revocation handling scenarios that must be blocked before expiration.
