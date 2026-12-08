# Containment When a Token or API Key Is Exposed

When a token or API key is exposed, the risk does not stop at a secret string appearing in the wrong place. That credential may allow reading data, modifying resources, calling APIs on behalf of a service, minting other tokens, or maintaining access after the user has logged out. The time from detection to revoking the credential's usability often determines the extent of the damage.

The response must both block continued use of the credential and preserve sufficient evidence to determine who used it, which resources were accessed, and whether persistence exists. Specific actions depend on the credential type: access token, refresh token, JWT signing key, API key, personal access token, service account secret, mTLS certificate, or webhook secret. Revoking an API key does not automatically invalidate already-issued JWTs; rotating a signing key can also affect multiple services simultaneously.

Within the `SECURITY_API_SECURITY` module, this lesson focuses on ordered containment based on credential type and blast radius. The process must have clear owners, execution permissions, verification criteria, and a recovery plan. Do not put raw secrets into logs, tickets, or incident reports.

## Learning Objectives

After this lesson, learners can:

- Identify signs of token/API key compromise and distinguish them from credentials appearing in test environments.
- Triage the credential type, owner, scope, audience, expiry, and where the credential is used.
- Choose the appropriate revoke, disable, rotate, or invalidate action for each credential type.
- Contain access tokens, refresh tokens, JWT signing keys, API keys, service credentials, mTLS certificates, and webhook secrets.
- Assess blast radius via audit logs, API gateways, identity providers, and downstream services.
- Preserve evidence without spreading the secret further.
- Restore consumers/services in a controlled manner and verify that the old credential no longer works.
- Write verifiable timelines, incident records, communications, and post-incident actions.

## 1. When Is It Considered a Credential Exposure Incident?

### 1.1. Credential Compromise

A credential is considered potentially compromised when unauthorized parties can read, copy, or use it. Do not wait to see malicious requests before starting containment. Common scenarios include:

- An access token or API key appears in a public Git repository, commit, issue, or pull request.
- A secret is present in CI/CD logs, build artifacts, crash dumps, support bundles, or terminal recordings.
- A token is sent over an improper chat/email channel or attached to a widely viewable ticket.
- A credential is embedded in a mobile/web bundle, source map, JavaScript config, or image/container layer.
- A secret is written to application logs, tracing attributes, analytics events, or URL query strings.
- Control is lost over a laptop, runner, workload, or service account holding the credential.
- Audit logs show the credential being used from an inappropriate source, at an unusual time, or with abnormal behavior.
- A refresh token is replayed, an API key is used outside its schedule, or a certificate private key is accessed without authorization.

If only a token-like string is seen and it is unclear whether it is a real secret, still treat it as a lead. Check the issuer, key ID, credential ID, or fingerprint using safe internal tooling; do not paste the string into public token-decoding or inspection websites.

### 1.2. Distinguishing Exposure and Confirmed Misuse

| Status | Meaning | Action |
|---|---|---|
| Suspected exposure | The credential may have leaked outside the trust boundary | Triage quickly, identify owner/scope, and prepare to revoke |
| Confirmed exposure | There is evidence an unauthorized party could read/copy the credential | Contain according to risk level; typically revoke/rotate immediately |
| Confirmed misuse | There are signs the credential has been used without authorization | Emergency containment, investigate blast radius and persistence |
| False positive | The value is a dummy, already expired/inactive, or not a credential | Record verification evidence and close the lead per procedure |

Do not delay revocation just to reach "confirmed misuse" if the credential has high privileges and exposure is clear. An active secret in a public repository should be treated as compromised even if no abnormal requests have been observed yet.

### 1.3. Signs of Unauthorized Use

Signals may include:

- Requests from an ASN, network, region, or device never seen in the baseline.
- Out-of-hours API calls or sudden traffic spikes tied to a credential ID.
- Endpoints, scopes, or audiences that do not match the workload owning the key.
- Multiple `401` responses, introspection failures, or refresh token reuse.
- Changes to roles, permissions, webhook destinations, OAuth clients, or service configurations.
- Creation of new API keys, service accounts, tokens, or additions of credentials to a secret store.
- Large data downloads/exports, access across many tenants/objects, or enumeration.
- Calls to admin endpoints, billing/payment, user management, or key management outside normal workflows.

An unusual IP is a signal, not a conclusion. NAT, proxies, VPNs, cloud egress, and workload autoscaling can change request sources. Correlate further with credential ID, actor, route, scope, device/workload identity, request ID, and business behavior.

## 2. Containment Principles

### 2.1. Block Usage First, Investigate in Parallel

When a credential is at risk of exploitation, prioritize preventing new requests from authenticating with that credential. Evidence preservation should happen in parallel if possible, but do not let log collection or report completion extend the window in which an attacker retains access.

Typical order:

1. Open an incident record and assign an incident commander and credential owner.
2. Verify the credential type and identify the issuer/system with authority to revoke it.
3. Capture necessary metadata and audit context without copying the raw secret.
4. Revoke/disable the credential or apply an appropriate temporary blocking measure.
5. Verify the old credential is rejected on the actual authentication path.
6. Assess requests that already occurred, accessed resources, and persistence.
7. Issue a new credential following the least-privilege principle and deploy it to legitimate consumers.
8. Monitor errors, retries, continued attempts to use the old credential, and signs of re-entry.

For high-privilege credentials, active abuse, or public exposure, the revoke step may need to execute immediately after identifying the credential ID/owner, without waiting to complete all triage steps.

### 2.2. Revoke and Rotate Are Two Different Actions

- **Revoke/disable:** renders the current credential no longer accepted.
- **Rotate:** creates a new credential, switches legitimate consumers to the new credential, and removes the old credential.
- **Invalidate:** renders old tokens/sessions or signatures no longer accepted by the verification mechanism.
- **Quarantine:** isolates a workload/consumer or route when immediate revocation cannot be performed without causing a major outage.

Creating a new key while leaving the old key active indefinitely is not containment. Revoking the old key without updating consumers can cause a service outage. The incident plan must document both parts and the cutover order.

### 2.3. Prioritize by Blast Radius

Rank credentials by:

- Privilege: read, write, admin, key management, impersonation.
- Scope/audience: a single API or multiple services/tenants.
- Lifetime and refresh/renewal capability.
- Whether it can mint other credentials or modify trust policies.
- Accessible data and workflows.
- Exposure level: public, broad internal access, restricted channel.
- Evidence of misuse and how long the credential may have been exposed.

A JWT signing key or root/service account can affect far more workloads than a key that only reads a single resource. If the scope has not yet been determined, temporarily assume the highest privilege granted to that credential until proven otherwise.

### 2.4. One Incident, One Coordination Source

Assign a single incident commander or containment coordinator. Credential owners, IAM/platform, service owners, SOC, and privacy/legal (if needed) coordinate by role. Avoid having multiple teams independently rotate the same key or change trust policies simultaneously without a shared timeline.

Record the requester, approver, executor, and verifier for critical actions. Break-glass access must be audited and revoked after the incident.

## 3. Triage in the First Minutes

### 3.1. Collect Metadata Before Making Changes

Record the following fields if available:

| Field | Purpose |
|---|---|
| Credential type | Access/refresh token, API key, signing key, certificate, webhook secret… |
| Credential ID / `kid` / key alias | Identify the exact credential to revoke |
| Issuer / owner | Responsible identity provider, team, or workload |
| Subject / client ID / service account | Principal represented by the credential |
| Audience / resource server | Which APIs accept the credential |
| Scope / roles / permissions | Actual granted permissions |
| Issued at / expiry / last rotation | Time window the credential is valid |
| Created/used timestamps | Time range to investigate |
| Consumer inventory | Services, jobs, runners, mobile/web clients using the credential |
| Exposure source | Git, CI log, laptop, support bundle, telemetry… |
| Detection evidence | Alert, audit event, reporter, and timestamp |

Do not put raw tokens, private keys, or secret values into the incident ticket. Use a system-assigned ID, alias, or safe fingerprint.

### 3.2. Determine Whether the Credential Is Still Valid

Check via the issuer, secret manager, API management console, or metadata registry. For JWTs, `iss`, `aud`, `sub`, `scope`, `kid`, `iat`, and `exp` can be inspected with approved internal tooling; do not send the token to external decoder websites. Do not treat a distant `exp` as the sole condition: the token may already be revoked, the key may have been rotated, or the audience may no longer be accepted.

For API keys, check the key ID, status, last-used time, allowed scopes, IP/network restrictions, and owner. For certificates, check the subject/SAN, issuer, serial number, validity, and where the trust bundle is installed.

### 3.3. Determine the Exposure Window

Estimate the earliest time the credential could have been read and the time of containment. For example, if a secret appeared in a public commit at 09:00 and was deleted at 09:15, clones, forks, or caches could have retrieved it before deletion. Deleting the file does not make the secret safe again.

If the exposure start is unknown, use the earliest plausible time and expand audit queries back before that point according to log retention. State the uncertainty clearly rather than picking an exact timestamp without evidence.

### 3.4. Select Incident Severity

Classify based on privilege, exposure, and misuse:

- **Critical:** signing/root/admin credential, public exposure, confirmed misuse, or ability to impersonate multiple workloads/tenants.
- **High:** production credential with write/admin scope, sensitive data access, or refresh capability.
- **Medium:** narrow-scope, read-only credential with limited internal exposure and no signs of misuse.
- **Low/Informational:** dummy value, revoked/expired before exposure, or verified unusable for authentication.

These are triage suggestions and do not replace the organization's severity policy. When information is incomplete, choose a cautious temporary level and update it as evidence arrives.

## 4. General Containment Playbook

### 4.1. In 0–15 Minutes

1. Open the incident and record detection time, reporter, service, and environment.
2. Identify the credential ID/alias, owner, issuer, and privilege.
3. Determine where the secret appeared and who could access that source.
4. Capture a minimal metadata/audit snapshot before logs rotate or retention expires.
5. Revoke/disable the credential or block the principal/route using an approved method.
6. Verify that new requests using the old credential are rejected.
7. If misuse occurred, isolate the related consumer/workload and preserve runtime evidence per procedure.

### 4.2. In 15–60 Minutes

- Inventory consumers, services, jobs, and environments using the credential.
- Find the last use and all activity since the exposure window.
- Check for changes to permissions, keys, users, webhooks, secret stores, and persistence.
- Identify data, objects, or tenants that may have been accessed or modified.
- Rotate the credential or signing/certificate material according to its type.
- Update consumers in waves; monitor authentication failures and retries.
- Notify affected service owners through the approved incident channel.

### 4.3. In 1–4 Hours and the Recovery Phase

- Complete the inventory and blast-radius assessment.
- Correlate audit logs, gateway logs, application traces, and data access logs.
- Restore services with a new, least-privilege credential and secure secret injection.
- Verify the old credential is rejected across all relevant verifiers, caches, and regions.
- Monitor for continued attacker attempts with the old key or use of other credentials.
- Document findings, proven impact, unknowns, and remediation owners.
- Prepare the post-incident review and regression tests.

Timeframes are reference targets. The incident commander adjusts them based on severity, revocation capability, and availability impact.

## 5. Containment by Credential Type

### 5.1. Opaque OAuth Access Token

Opaque access tokens are typically verified by resource servers via introspection or an internal lookup mechanism. If a token is exposed:

1. Use the token ID/reference or session record to identify the exact token; do not paste the raw token into tickets.
2. Revoke the token at the authorization server or mark it inactive through the supported mechanism.
3. If the token is tied to a compromised client, session, or device, consider revoking all related tokens per policy.
4. Check introspection caches and resource server caches; reduce TTL or purge caches if revocation does not propagate immediately.
5. If a refresh token is still valid, revoke the corresponding refresh token or token family.
6. Verify introspection returns `active=false` and the resource server rejects new requests.

If introspection results are cached too long, the token may still be accepted during the cache TTL. The incident record must log actual propagation time, not just the time revoke was clicked.

### 5.2. Signed JWT Access Token

JWT access tokens are typically verified offline using a public key. Therefore, revoking an individual token does not automatically stop every resource server from accepting it.

Containment options depend on the architecture:

- Use a denylist by `jti` or token fingerprint for the exposed token; the store must be protected and kept with a TTL until token expiry.
- Check session/token version or user/client status on every request or via a short-lived cache.
- Revoke the refresh token/session so no new access tokens can be issued.
- Shorten the acceptance window via policy or enforce introspection on sensitive routes.
- If the signing key is compromised, follow the signing-key playbook rather than just revoking a single JWT.

A JWT cannot be "deleted from the client" after issuance. If the resource server only checks signature and expiry, an issued token remains valid until `exp` unless a revocation/denylist mechanism or key invalidation exists. Explicitly document this limitation in the containment plan.

### 5.3. Refresh Token

A refresh token can mint new access tokens and typically has a longer lifetime than an access token. If exposed:

- Revoke the refresh token or the entire token family/session according to the authorization server's semantics.
- With refresh token rotation, check reuse detection; an old token being reused can signal replay.
- Revoke descendant tokens issued from that family if supported by the provider.
- Force re-authentication for affected users/clients when needed.
- Check password resets, MFA/session recovery, and account changes near the exposure time.
- Verify old refresh attempts fail and cannot issue new access tokens.

Revoking only the current access token is insufficient if the refresh token remains active.

### 5.4. JWT Signing Key or Issuer Private Key

Signing key compromise has a large blast radius: an attacker can sign forged tokens from the issuer for every audience/resource server that trusts that key. This is an identity-platform-level incident.

Containment:

1. Identify the `kid`, algorithm, issuer, key alias, and the time the key may have been exposed.
2. Stop using the compromised private key to sign new tokens.
3. Generate a new key pair inside a protected HSM/KMS or key management boundary.
4. Publish the new public key via JWKS or the trust distribution mechanism.
5. Remove the old public key from the accepted key set per emergency policy; determine cache/refresh behavior across all resource servers.
6. Revoke/invalidate tokens signed with the compromised `kid`, including tokens with a distant `exp`.
7. Check for forged tokens, impersonated issuers/audiences, and identity/role changes within the exposure window.
8. Verify every verifier rejects signatures from the old key.

In routine rotation, the old public key may be kept during an overlap window to verify previously issued tokens. In a compromise, that overlap lets the attacker keep signing forged tokens; the decision to retain or remove the key must follow emergency containment, accepting re-authentication or service disruption if necessary.

Do not simply delete the private key from a filesystem and consider the incident closed. Check backups, CI variables, HSM/KMS access, signing services, developer workstations, and replicas/regions.

### 5.5. API Key

API keys typically represent a client, integration, or workload. Keys may be verified directly, via database lookup, or at a gateway. Containment should rely on key IDs rather than searching for and copying raw values.

1. Identify the key ID, owner, consumer, scopes, environment, and last-used timestamp.
2. Disable/revoke the old key at the authoritative verification point (API management, gateway, or application key registry).
3. If the key can be used across multiple regions/caches, purge or reduce cache TTLs and verify propagation.
4. Create a new key with minimal scopes, resource restrictions, and network restrictions.
5. Update consumers from the secret manager; do not send the new key via chat or tickets.
6. Verify legitimate consumers work with the new key and the old key receives `401/403` per contract.
7. Permanently revoke the old key after consumers have migrated; do not keep overlap beyond the approved deadline.

If the key is a master key with permission to create/revoke other keys, check descendant keys and administrative actions. If the key lacks a separate ID or consumers cannot be identified, consider revoking all keys in the affected namespace and coordinating an outage plan.

### 5.6. Personal Access Token (PAT) and Developer Token

PATs can be tied to a user and live for a long time. When exposed:

- Revoke the specific PAT from the identity/developer portal.
- Identify accessible repositories, packages, APIs, and organization scopes.
- Check whether the token created deploy keys, webhooks, OAuth apps, or new credentials.
- If the user account shows signs of compromise, handle sessions/passwords/MFA per the account incident playbook.
- Check remaining tokens belonging to the same user if they share the same exposure source.

Do not assume changing a password revokes PATs. Verify the status of each credential type at the issuer.

### 5.7. Service Account Secret / Client Secret

Service account/client secrets can be used to obtain new access tokens. Containment must address both the underlying secret and already-issued tokens:

- Disable the exposed secret/client credential at the identity provider.
- Revoke active sessions/tokens if supported by the provider and required by policy.
- Rotate to a new secret or migrate to workload identity/federation.
- Update workloads, scheduled jobs, autoscalers, and disaster recovery deployments.
- Check whether the client has permission to impersonate or issue other credentials.
- Verify old instances, replicas, and runners are no longer using the old secret.

If a service account is shared across multiple services, inventory each consumer before switching so the new credential does not continue to be distributed as broadly as before.

### 5.8. mTLS Certificate and Private Key

Certificate compromise can allow client authentication or server impersonation depending on where the certificate is used. Distinguish between an exposed public certificate file and an exposed private key; if the private key could have been copied, treat the certificate identity as compromised.

- Identify the certificate serial, subject/SAN, issuer, EKU, trust store, and workloads using it.
- Revoke the certificate via CA/OCSP/CRL or trust registry according to the architecture.
- Issue a new certificate with a new key pair; do not reuse the exposed private key.
- Update the trust bundle and verify that verifiers actually check revocation/expiry per policy.
- Check connection pools and long-lived TLS sessions; close or drain sessions that may continue to be trusted.
- If a CA/intermediate key is exposed, handle at the broader PKI scope and coordinate with the CA owner.

OCSP/CRL caching and client behavior can prevent revocation from taking effect immediately. Verify on every verifier/region and record propagation delay.

### 5.9. Webhook Signing Secret

An exposed webhook secret can allow an attacker to forge payloads with valid signatures or verify incoming payloads. Determine the direction of secret usage:

- Secret used to sign outbound webhooks: rotate at the sender and update the receiver.
- Secret used to verify inbound webhooks: rotate at the provider/sender and receiver.
- Secret shared across multiple endpoints/partners: identify each consumer and avoid changing only one side and breaking legitimate webhooks.

If the system supports two secrets during transition, keep the overlap short, record the key ID/version clearly, and remove the old secret after verification. Do not accept a payload solely because it has a signature header; still validate timestamp, replay window, event ID, and endpoint binding.

## 6. Controlling Caches and Propagation After Revocation

### 6.1. Revoking at the Issuer Does Not Guarantee Revocation at the Resource Server

A credential may be cached at CDNs, API gateways, sidecars, application memory, or token introspection layers. Identify every authentication decision point and the data sources they rely on.

Record:

- Affected cache key/credential ID or `kid`.
- TTL and invalidation mechanism.
- Regions/replicas/clusters that have received invalidation.
- Cache purge/refresh timestamp.
- Test results for the old credential after propagation.

Do not assume configuration deployment is complete just because the control plane reports success. Test the data plane using safe test requests across each route/region.

### 6.2. JWKS Cache and Key Rotation

Resource servers often cache JWKS. During an emergency key revocation, determine whether verifiers refresh JWKS based on TTL, `Cache-Control`, forced refresh, or redeployment. Some verifiers continue accepting the cached old public key until TTL expires.

If immediate containment is needed, apply a `kid` deny at the verifier/policy layer or a distributed emergency denylist. Test that tokens signed with the old key are rejected across all regions, rather than only checking that the JWKS endpoint dropped the key.

### 6.3. Introspection and Session Cache

If a resource server caches `active=true`, revocation may not take effect immediately. You can reduce TTL, purge cache, or temporarily disable the client/resource route. Weigh the trade-off between availability and identity provider load; avoid clearing the entire cache and causing an authentication storm without a capacity plan.

### 6.4. Long-Lived Connections and Background Work

Requests authorized before revocation may continue running. WebSockets, gRPC streams, database sessions, queue consumers, and background jobs may retain old context. Define a policy for in-flight operations: drain, cancel, re-authorize at sensitive steps, or allow completion if safe.

Credential revocation does not automatically stop every process that used the credential to initialize a connection or job. Check connection pools, worker leases, scheduled jobs, and downstream token exchanges.

## 7. Assessing Blast Radius and Hunting for Persistence

### 7.1. Identify Uses of the Credential

Query by credential ID, client ID, subject, key ID, API key ID, or certificate serial across:

- Identity provider authentication/token issuance logs.
- API gateway/WAF access logs.
- Application authorization/audit events.
- Service mesh/egress/proxy logs.
- Database/object storage access logs.
- Cloud control plane and secret manager audit logs.
- CI/CD runner, deployment, and repository audits.
- Webhook delivery and queue producer/consumer logs.

If the system does not log raw tokens (per policy), use token ID, `jti`, key ID, client ID, or issuer-generated fingerprint. Do not include raw secrets in log queries.

### 7.2. Time Scope

Search for activity from before the exposure window through after revocation/propagation. For credentials lacking `iat` or last-used metadata, rely on audit retention and signs of usage source changes. Explicitly document periods with missing logs or expired retention.

### 7.3. Priority Activities to Inspect

- Token issuance, refresh, introspection, and revoke events.
- Creation/deletion of API keys, client secrets, users, roles, or service accounts.
- Changes to OAuth redirect URIs, allowed scopes, audiences, or trust policies.
- Unusual reads/exports of objects, files, reports, or database records.
- Changes to payment, billing, payout, beneficiary, or webhook destinations.
- Additions of SSH/deploy keys, CI variables, runners, or repository integrations.
- Creation of new scheduled tasks, queue consumers, access policies, or cloud roles.
- Disabling of logging, alerts, WAF rules, or audit trails.

### 7.4. Check for Persistence

An attacker may create new credentials before the old key is revoked. After containment, check for:

- New API keys/client secrets or unfamiliar credential aliases.
- New OAuth apps, consent grants, or service principals.
- Modified role bindings, group memberships, tenant admins, or policies.
- Altered webhook URLs, callback endpoints, or trusted origins.
- Modified deployment images, startup scripts, CI workflows, or secret mounts.
- New token families, sessions, or device registrations.
- Abnormal KMS/HSM policies, signing key aliases, or certificate enrollments.

Do not stop the investigation once the old credential stops working. Verify the attacker has no independent access path remaining.

### 7.5. Identify Affected Data and Actions

Map requests to resources, actions, tenants, and data classifications. Distinguish between:

- Confirmed access/read.
- Confirmed modification or side effect.
- Request observed, but outcome unknown due to missing telemetry.
- No requests observed in available log sources.

Do not conclude "no exfiltration occurred" merely because no download event appears if response bodies, database queries, or downstream exports are not logged. Clearly state visibility gaps.

## 8. Preserving Evidence Without Spreading Secrets

### 8.1. Do Not Copy Secrets Into Incident Tickets

Record credential ID, key alias, issuer, scope, expiry, and source location. If a specific secret must be identified, use secret manager metadata or an HMAC fingerprint in internal tooling. Do not paste raw tokens or private keys into Slack, email, issue trackers, terminal output, or responder chat.

If a secret is already in logs, restrict access to the log artifact, retain a forensic copy per policy, and create a redacted version for sharing. Remove it from widely visible sources after recording its location, timestamp, and access permissions; removal does not replace revocation.

### 8.2. Preserve Logs and Timeline

Record:

- Detection time and discoverer.
- Exposure source, URL/path/commit/job ID, or artifact ID.
- Credential alias/ID and owner.
- Revoke/disable request time, operator, and approval.
- Completion time of propagation across issuer, gateway, and verifiers.
- Related request IDs, trace IDs, and audit event IDs.
- Snapshots/hashes of critical logs/evidence.
- Configuration changes, deployments, or cache purges.

Prefer exporting logs via read-only mechanisms, recording the source and timezone. Do not alter original logs to hide the exposure. If redaction is necessary, keep the original in a restricted evidence store per retention policy and log the transformation.

### 8.3. Evidence Access Control

Only incident participants and personnel with an investigative need should access raw evidence. Separate evidence viewing permissions from credential rotation/revocation permissions when possible. Use encrypted storage, access auditing, and appropriate retention; delete temporary copies on runners/workstations once evidence is safely stored.

## 9. Recovery and Issuing New Credentials

### 9.1. Issue New Credentials with Least Privilege

A new credential should:

- Have a clear owner and inventory record.
- Have only the required scopes and audiences.
- Have an expiry and rotation policy.
- Be restricted by environment, resource, network, or workload identity where feasible.
- Be stored in an appropriate secret manager, KMS/HSM, or identity provider.
- Emit audit events for issuance, use, rotation, and revocation.
- Never reuse the old private key or secret value.

Do not create an over-privileged credential merely to restore service quickly. If temporary elevation is required, set a short expiry, formal approval, and dedicated alerts.

### 9.2. Controlled Consumer Cutover

Inventory all consumers before rotating. Deploy the new credential in order: secret store, workload config, canary instance, remaining instances, scheduled jobs, and disaster recovery environments. Verify consumers use the new credential via key ID/identity metadata without printing secret values.

If the provider supports overlap, record the start/end times and owner of the overlap. Once overlap ends, revoke the old credential and test from a test consumer to prove the old key is rejected.

### 9.3. Monitor Authentication Failures

After rotation, monitor:

- Spikes in `401/403` on related services/routes.
- Secret version mismatches or workloads failing to mount secrets.
- Token refresh failures, `invalid_client`, `invalid_grant`, or certificate validation failures.
- Consumers still using the old credential.
- Retry storms, queue backlogs, or latency from overloaded identity providers.

Do not roll back by re-enabling the compromised credential just to clear errors. Fix the consumer or issue a new credential with the appropriate scope.

### 9.4. Re-enable Service

Return services/routes to normal operation only when:

- The old credential has been revoked/invalidated at the authoritative issuer.
- Relevant caches, regions, and verifiers have updated or have compensating denies in place.
- The new credential is deployed and verified with a positive control test.
- Auditing and logging are operational.
- No unhandled persistence remains that could use the same trust path.
- Owners accept residual risk and the incident commander documents the decision.

## 10. Specific Scenarios by Exposure Source

### 10.1. Secret Exposed in a Git Repository

1. Revoke/rotate the credential immediately; do not wait to rewrite Git history.
2. Identify repository visibility, forks, clones, mirrors, packages, and CI integrations that could have access.
3. Inspect commits, pull requests, code reviews, secret scanning alerts, and repository audits.
4. Remove the secret from the working tree and history per repository procedure after the credential is invalidated.
5. Check artifacts, build caches, and source maps containing old versions.
6. Search usage by credential ID starting from the time of public/internal exposure.
7. Add secret scanning, pre-commit, and CI guards, and re-test.

Rewriting history only reduces ongoing exposure; it cannot recall clones or caches already fetched by others. Revocation is what renders the credential unusable.

### 10.2. Secret Exposed in CI/CD Logs or Artifacts

- Disable the job/runner if there are signs of runner compromise.
- Revoke credentials appearing in logs/artifacts.
- Determine log retention, who has view access, artifact download access, and forked pipelines.
- Check command echo, shell tracing, debug mode, and environment dumps.
- Delete/rotate artifacts containing secrets per retention and evidence policies.
- Move secrets to protected variables, secret stores, or workload federation.
- Add log masking, but do not rely solely on masking regexes.

CI masking may miss encodings, substrings, multiline values, or secret variants. Do not treat `***` in logs as proof the raw value was never emitted elsewhere.

### 10.3. Secret Exposed in a Browser/Mobile Client

If a key is embedded in a JavaScript bundle, mobile binary, source map, or public config, treat it as a public credential. There is no way to keep an API key secret inside a user-controlled client.

- Revoke the key and inspect usage.
- Determine whether the key was used to call privileged APIs or is only a public identifier.
- Move privileged operations to the backend; issue user/session tokens with appropriate scopes, audiences, and expiries.
- Use app attestation and rate limits as supplementary signals, not as secret storage.
- If a key only identifies a project/public client, restrict APIs, quotas, origin/app restrictions, and abuse monitoring.

Do not ship a new key with the same privileges into another bundle and consider the issue resolved.

### 10.4. Secret Exposed in Logs, Traces, or Support Bundles

- Identify all sinks: application logs, gateway logs, tracing backends, analytics, APM, support archives, backups, and exports.
- Revoke the credential before cleaning up logs.
- Restrict read, export, and retention permissions on artifacts containing the secret.
- Create a redacted copy for broad investigation; keep raw evidence separately per policy.
- Fix instrumentation, exception mapping, HTTP wire logging, and redaction filters.
- Verify the log pipeline does not decode/rehydrate secrets after redaction.

Redaction should be tested using sentinel secrets in a test environment. Do not put real secrets into tests just to check masking.

### 10.5. Lost Laptop/Workstation or Runner

Determine which credentials were stored/cached on the device, which session/SSH/VPN/device certificates could be used, and when control over the device was lost. Revoke device sessions, PATs, SSH/deploy keys, cloud sessions, and runner registrations per inventory. Isolate the device/runner under endpoint security policy and investigate local secret stores, shell history, build caches, and mounted workspaces.

Do not merely change the user's password if the device holds workload credentials or standalone long-lived tokens.

## 11. Communication and Coordination

### 11.1. Information Needed in an Incident Update

A brief update should state:

- Incident ID, temporary severity, and affected service/credential alias.
- What is known and what remains undetermined.
- Containment taken, timestamp, and verification results.
- Services/consumers that may experience disruption.
- Owner handling rotation/recovery.
- Next update milestone and official communication channel.

Do not include raw tokens, private keys, secret URLs, or customer data in updates. Do not send details on unauthorized access methods to audiences without a need to know.

### 11.2. Role Assignment

| Role | Responsibility |
|---|---|
| Incident commander | Prioritization, containment decisions, coordination, and timeline |
| Credential owner | Identify owner/consumers, rotate, and verify usage |
| IAM/API platform | Revoke tokens/keys, update issuer/JWKS/introspection and policies |
| Service owner | Update workloads, test business functions, and manage recovery |
| SOC/security | Triage, threat hunting, evidence, and impact assessment |
| SRE/operations | Traffic, caches, regions, availability, and rollback plans |
| Privacy/legal/compliance | Assess notification obligations per policy/law when data is involved |

One person may hold multiple roles in small teams, but decisions and executors must still be recorded.

### 11.3. When External Notification Is Required

Notifying customers, partners, regulators, or providers depends on data type, contracts, jurisdiction, and verified impact. Route the assessment to privacy/legal/compliance per organizational procedure. Do not infer notification obligations solely from a token appearing in a repository.

## 12. Post-Containment Monitoring

### 12.1. Create Detections by Credential ID

Monitor the old credential after revocation:

- Attempts to use the revoked key/token.
- Denied token `jti` or `kid`.
- Old API key ID continuing to appear at the gateway.
- Refresh token reuse or client secret authentication failures.
- Revoked certificate serial still appearing in handshakes.
- Webhook signatures from the old key version.

These attempts may come from un-updated consumers or an attacker continuing to try. Classify by source/consumer and do not automatically assume all attempts are malicious.

### 12.2. Monitor New Credentials

Alert when new credentials are created outside workflows, scopes increase abnormally, owners change, secrets are read from unfamiliar locations, or key rotations are rolled back. Monitor secret manager/KMS access and identity provider administrative events.

### 12.3. Telemetry Quality

Ensure audit events include credential ID, actor/client, audience, scope, result, UTC timestamp, request ID/trace ID, and verified source metadata. Do not log raw credentials. If logs are sampled or have retention gaps, document them to avoid false conclusions.

### 12.4. Containment Closure Criteria

Containment is considered complete only when:

- The old credential is rejected at the authoritative issuer/verifier.
- Caches, regions, and long-lived connections have been addressed or have explicit risk acceptance.
- Legitimate consumers have moved to the new credential or the service is safely disabled.
- No unhandled descendant tokens/keys remain.
- Audit searches show no successful usage after the revocation point; any exceptions are explained.
- Persistence and unauthorized changes have been checked within current visibility.
- Evidence and residual risks are documented.

## 13. Post-Incident Review and Prevention

### 13.1. Root Cause

Investigate why the credential appeared in an unauthorized place:

- Secret stored in source code/config or client bundle.
- CI job echoing environment or enabling debug tracing.
- Logging middleware recording Authorization headers or bodies.
- Overly broad repository, artifact, or log permissions.
- Credential shared across multiple services/tenants.
- Long-lived token/key or overly broad scopes.
- Missing owner, inventory, or rotation schedule.
- Lack of isolation on secret manager access or workload identity.
- Revocation failing to propagate to verifiers/caches.

Distinguish the direct cause (e.g., debug log printing a token) from contributing factors (e.g., the token had admin rights and lacked a short expiry).

### 13.2. Corrective Actions

- Migrate static secrets to workload identity/federation where feasible.
- Reduce scopes, audiences, and lifetimes.
- Enforce per-consumer API keys, key IDs, and clear revoke endpoints.
- Use refresh token rotation and reuse detection.
- Keep signing keys in HSM/KMS and separate signing permissions from private-key read permissions.
- Configure secret scanning in IDEs, pre-commit hooks, and CI.
- Redact Authorization/Cookie/secret fields in logs/traces and test with sentinels.
- Inventory credential owners, consumers, expiries, last-used timestamps, and rotation procedures.
- Verify cache/revocation propagation with periodic integration tests.
- Create runbooks and rehearse revoke/rotate per credential type.

### 13.3. Game Days and Tabletop Exercises

Rehearse using fake credentials in staging:

1. Place a sentinel API key into a private test repository.
2. Trigger a simulated alert and open an incident.
3. Revoke the key, rotate it, and update a test consumer.
4. Verify the old key is rejected across gateway and application.
5. Search usage in audit logs and complete the evidence package.
6. Measure time to detect, revoke, propagate, and recover.

Never use real production credentials in drills. Document bottlenecks: missing owners, unknown consumers, missing revoke APIs, long cache TTLs, or tests not covering multi-region setups.

## 14. Incident Record Template

```yaml
incident_id: INC-API-2026-0042
title: Suspected API credential exposure
severity: high
status: contained
detected_at: "2026-11-18T13:45:22Z"
credential:
  type: api_key
  id: key-prod-files-17
  owner: files-platform
  issuer: api-key-registry
  audience: files-api
  scopes:
    - file:read
  expires_at: "2027-01-01T00:00:00Z"
exposure:
  source: ci-artifact
  first_possible_exposure: "2026-11-18T12:00:00Z"
  confirmed_misuse: unknown
containment:
  revoke_requested_at: "2026-11-18T13:48:00Z"
  revoke_verified_at: "2026-11-18T13:49:12Z"
  replacement_credential_id: key-prod-files-18
  old_credential_rejected: true
impact:
  successful_unauthorized_requests: under-investigation
  affected_resources: synthetic-and-production-scope-review-pending
evidence:
  - ci-job-id: build-4821
  - audit-query-id: audit-search-993
  - request-id: req-opaque-example
residual_risk:
  - consumer inventory is still being confirmed
```

The values above are examples. Real incident records must use observed timestamps, IDs, and statuses; do not put raw secrets into YAML/tickets. If misuse is not yet known, record `unknown` rather than `false`.

## 15. Token/API Key Exposure Containment Checklist

- [ ] Open the incident and assign an incident commander and credential owner.
- [ ] Identify credential type, ID/alias, issuer, subject/client, and owner.
- [ ] Identify audience, scope, privilege, expiry, and consumer inventory.
- [ ] Record exposure source/window and confirmation level.
- [ ] Preserve metadata/audit evidence without copying raw secrets.
- [ ] Revoke/disable the credential or apply an appropriate compensating deny.
- [ ] Verify the old credential is rejected at actual verifiers.
- [ ] Address introspection/JWKS/session caches, regions, and long-lived connections.
- [ ] Revoke related refresh tokens/families or descendants where applicable.
- [ ] If a signing key is compromised, replace the key pair and invalidate tokens signed by the old key.
- [ ] If an API key/service secret is compromised, rotate per consumer and revoke the old key.
- [ ] If a certificate is compromised, revoke the serial and replace the private key/certificate.
- [ ] If a webhook secret is compromised, rotate both sides and limit overlap.
- [ ] Search token/key issuance, usage, data access, and administrative changes in the exposure window.
- [ ] Check persistence: new keys, roles, OAuth apps, webhooks, runners, policies.
- [ ] Assess affected data/tenants/side effects and visibility gaps.
- [ ] Issue a new least-privilege credential via secret manager/identity platform.
- [ ] Verify legitimate consumers work and the old key is no longer usable.
- [ ] Monitor auth failures, retry storms, revoked credential attempts, and key creation.
- [ ] Record timeline, operators, approvals, evidence references, and residual risk.
- [ ] Complete root cause analysis, regression tests, rotation exercises, and action owners.

## Conclusion

Containment when a token or API key is exposed requires identifying the exact credential, blocking its use, handling caches/verifiers, and migrating consumers to a new credential with minimal scope. Access tokens, refresh tokens, JWT signing keys, API keys, service secrets, certificates, and webhook secrets have different revocation mechanisms; a single generic rotation operation cannot be applied to all. Once the old credential is invalidated, continue investigating usage, accessed data, and persistence. An incident is closed only when use of the old credential is verified blocked, services are safely restored, and residual risks are clearly documented.
