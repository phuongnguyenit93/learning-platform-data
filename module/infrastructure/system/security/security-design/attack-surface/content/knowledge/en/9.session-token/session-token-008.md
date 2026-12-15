# API Keys: Identity, Authorization, and Secure Lifecycle Management

An API key is a credential that an application, service, or integrator sends with a request so the system can identify an authorized client or integration. API keys are commonly used for server-to-server integrations, vendor APIs, automated tasks, telemetry, or development environments. Because a key can authorize access to resources without interactive user login, it is an important part of the **session and token attack surface**.

An exposed API key can be used like a bearer credential: anyone holding a valid value can send requests on behalf of the issued client, within the permissions the system attaches to that key. Impacts can include reading data, creating or modifying resources, consuming quotas, incurring costs, calling internal services, or exposing customer data. Therefore, API keys must be inventoried, least-privileged, protected in storage and transit, bounded in lifetime, rotatable and revocable, and monitored throughout their lifecycle.

Within module `SECURITY_SECURITY_DESIGN_ATTACK_SURFACE`, API keys must be examined alongside workload identities, API endpoints, secret managers, deployment pipelines, logging systems, and the services accessible to the key. The objective is to identify which keys exist, who owns them, what purpose they serve, what permissions they hold, and how far an attack path could reach if a key is compromised.

## 1. What is an API Key and How Does It Differ from a Session Token?

An API key is typically a long secret string issued to a client or integration. The client sends the key in requests; the server looks up or verifies the value to identify the integration and enforce policy. Keys can outlive a user session and are often used in automated workflows.

| Credential Type | Typical Purpose | Lifecycle Characteristics |
|---|---|---|
| **API key** | Identify an application, client, or integration calling an API | Can be long-lived; requires owner, scope, quota, rotation, and revocation management |
| **Session ID** | Link browser requests to a server-side login session | Typically tied to a user and session duration; requires timeout, rotation, and revocation |
| **Access token** | Grant API access within a defined time window or scope | Usually shorter-lived than API keys; can be opaque or self-contained such as JWT |
| **Refresh token** | Mint new access tokens without requiring immediate user re-authentication | High value; typically uses rotation and reuse detection |
| **OAuth client secret** | Authenticate a confidential client to an authorization server | Client secret; not an access token and should not be used in public apps |
| **Webhook signing secret** | Verify signatures of events sent by another system | Used to verify origin and integrity; not an arbitrary API-calling key |

Systems may call a string an "API token" or "API key" even when underlying mechanisms differ. When inventorying, document the verification method, lifetime, permissions, and revocation method rather than relying solely on the label.

API keys typically identify an application or integration, not necessarily a specific human user. If multiple users share one key, logs cannot attribute actions to individuals and revoking the key disrupts multiple parties. For actions requiring user identity, use an appropriate user authentication mechanism such as OAuth/OIDC or sessions, then combine user permissions with application permissions.

## 2. API Keys Authenticate the Client; Authorization Decides Permissions

An API key can help the server identify a client, but a valid key does not mean the client is permitted to perform every operation. The server must still enforce authorization for each API, resource, tenant, and action.

For example, a reporting service key might be permitted to read aggregate data, yet prohibited from reading personal profiles, modifying billing settings, or creating administrative users. If the server only checks whether "the key exists" and allows every route, a key issued for a low-risk task can turn into a broad access path when exposed.

Clearly separate three layers:

1. **Authentication:** Is the key valid, active, and which client does it belong to?
2. **Authorization:** Which endpoints, actions, tenants, and resources is that client permitted to call?
3. **Usage policy:** Is the key within allowed quotas, rate limits, time windows, and operating conditions?

Permissions must be enforced server-side on every request. Do not trust a `scope`, `tenant_id`, role, or client name sent by the caller in the body or headers unless those values are bound to the authenticated key. Identity and permissions must come from a trusted server-side record or verified token.

## 3. Types of API Keys and Usage Contexts

### 3.1. Server-to-Server Integration Keys

An organization's backend calls a vendor API, or an internal service calls another service. This is a more suitable context for long-lived keys because the secret can be stored in a secret manager or secure server-side configuration system. Still, separate permissions must be issued per environment and per integration.

### 3.2. Automation and Operational Tooling Keys

Scheduled jobs, CI/CD pipelines, administrative scripts, or migration tools may use API keys. These keys often carry impactful permissions and can easily be leaked accidentally into pipeline logs or configuration files. Issue dedicated keys per job, restrict permissions and lifetimes, and revoke them when jobs finish or are replaced.

### 3.3. Public or Publishable Keys

Some services provide keys designed to appear in frontend code, such as project identification keys or keys restricted to public operations. These must not be treated as high-privilege secrets. Confirm explicitly which keys the provider permits to be public, along with origin restrictions, quotas, and callable functions.

Never place secret keys, administrative keys, or keys with read access to private data into frontend JavaScript, mobile apps, desktop clients, or public repositories. Code running on user devices can be inspected and extracted; obfuscation does not turn an embedded string into a server-side secret.

### 3.4. Internal Keys

Internal API keys are sometimes used to simplify microservice communication. However, if multiple services share a single key or a key holds system-wide privileges, compromising one workload can spread across many services. Consider workload identity, mTLS, OAuth client credentials, or short-lived token issuance to reduce static secrets.

## 4. Designing Least-Privilege Permissions for API Keys

A key should hold just enough permissions for a single specific purpose. Avoid granting "full access" keys merely to make an integration work faster.

Dimensions of restriction to apply:

- **Scope/permission:** only necessary actions such as read, write, upload, or a specific API group.
- **Resource:** only a specific project, workspace, bucket, tenant, account, or resource group.
- **Environment:** separate development, staging, and production.
- **Network/source:** restrict IPs or networks when calling sources are stable and an update process exists.
- **Time:** start date, expiration date, or allowed execution windows.
- **Quota/rate limit:** maximum requests, records, volume, or cost.
- **Operation constraints:** limit transaction types, resource states, or value thresholds that can be manipulated.

Example permission matrix:

| Integration | Required Permissions | Permissions Not to Grant |
|---|---|---|
| Report export job | Read aggregate data of a single workspace | Modify data, manage users, read secrets |
| Image upload service | Create objects within a designated upload prefix | List or delete the entire bucket |
| Deployment pipeline | Read artifacts and deploy a specific application | Administer the entire cloud account |
| Monitoring system | Read metrics and health statuses | Read customer data or change configuration |

If an API key does not support sufficiently granular scopes, reduce privileges by creating separate clients/projects, isolating endpoints, or placing a policy-enforcing gateway layer in front. Document missing constraints and accepted risks; never assume a key named "read-only" is actually read-only unless the server enforces it.

## 5. Generating High-Entropy API Keys

API keys must be generated using a cryptographically secure pseudorandom number generator (CSPRNG). Do not use application names, timestamps, sequence numbers, emails, unsuitable UUIDs, or hashes of public data as secrets. Length and entropy must be large enough that online guessing is infeasible, even under repeated attempts.

Example key generation in Python:

```python
import secrets

api_key = "ak_live_" + secrets.token_urlsafe(32)
```

A prefix like `ak_live_` only helps identify key type and environment; it is not secret material and does not substitute for random-part entropy. Real formats should support separating the key ID from secret material for convenient record lookup and revocation.

A common design includes:

- **Public key ID/prefix:** non-secret identifier for fast lookup, e.g., `key_7F3A...`.
- **Secret portion:** long random segment shown only once to the key creator.
- **Server-side metadata:** owner, integration, scope, resource, status, creation date, expiration date, last used timestamp, and hash/HMAC of the secret.

Do not include the secret portion in URLs, filenames, branch names, commit messages, or public metadata fields. Avoid sharing the same key across multiple environments or multiple customers.

## 6. Storing and Verifying API Keys

### 6.1. Do Not Store Raw Keys Unless Retrieval Is Required

If the server only needs to verify keys sent in requests, store a hash of the secret portion rather than the raw secret. For randomly generated high-entropy keys, a cryptographic hash such as SHA-256 is typically suitable for reference comparison; this differs from human-chosen passwords, which require slow password hashing algorithms like Argon2id, scrypt, or bcrypt.

Example hash calculation:

```python
import hashlib

key_hash = hashlib.sha256(api_key.encode("utf-8")).hexdigest()
```

When a request arrives, the server identifies the key ID/prefix, retrieves the corresponding record, hashes the received secret, and compares safely. An HMAC with a server-side secret key (pepper) can be used if the architecture requires an extra layer of protection for stored hashes. HMAC keys must be stored in a secret manager or suitable HSM with a rotation plan.

The example above illustrates hashing a high-entropy key. Do not use plain SHA-256 to store user passwords. If the system needs to display the secret to users again after initial creation, reconsider the design; normally it is shown only once, requiring creating a new key if lost.

### 6.2. When the Secret Must Be Used Server-Side

Some systems must call third-party APIs and send the original key. In those cases, hashing is insufficient because the client must retrieve the secret to authenticate to the vendor. Store the encrypted secret in a secret manager or vault, restrict read access to required workloads, and enforce auditing. Never store it in source code, committed `.env` files, container images, build artifacts, or logs.

Database encryption alone does not replace secret management. Control who can decrypt, which applications can access, how backups protect secrets, and how to revoke when credentials are exposed.

### 6.3. Constant-Time Comparison and Error Handling

Hash or signature comparisons should use an appropriate constant-time function when possible. Responses for invalid keys should be generic, revealing no key IDs, owners, internal statuses, or scopes. Logs should record only a non-secret key ID/prefix, verification result, and necessary metadata.

Never log full `Authorization` headers, `X-API-Key` headers, or request URLs containing keys. Verify redaction at reverse proxies, API gateways, APM, traces, crash reports, and request-replay tools.

## 7. Transmitting API Keys in Requests

Prefer sending keys over HTTPS in a header specified by the provider. Illustrative example:

```http
GET /v1/reports HTTP/1.1
Host: api.example.test
X-API-Key: REDACTED_SECRET
```

Some APIs use `Authorization: Bearer ...` or custom mechanisms. Follow the API contract rather than switching headers arbitrarily if the server does not support them.

Avoid transmitting API keys in query strings:

```http
GET /v1/reports?api_key=SECRET_VALUE
```

URLs frequently appear in browser history, access logs, proxy logs, analytics, monitoring, referrers, or error reports. Headers can also be logged, yet they are easier to redact by field name and do not appear in ordinary URL histories.

Transmission principles:

- Send only over HTTPS and verify TLS certificates.
- Never send keys in URLs, fragments, public forms, or redirect targets.
- Never send keys to hostnames supplied by untrusted user data or responses.
- Never automatically forward authentication headers across redirects to different domains.
- Use header allowlists when proxies forward requests; strip unnecessary sensitive headers.
- Do not let client debug or tracing tools print key values.

## 8. API Keys in Frontends, Mobile Apps, and Client Environments

JavaScript running in browsers, mobile apps installed on user devices, and distributed desktop apps can all be inspected. Secrets embedded in bundles, binaries, resources, or client configurations can be extracted. Encryption or obfuscation only raises analysis effort; it creates no reliable confidentiality boundary.

If a provider supplies a publishable key, verify via documentation that the key is designed to be public and its permissions are appropriately restricted. Never infer a key is safe merely because its name contains `public`, `client`, or `publishable`.

For functionality requiring private data or write privileges, design a backend intermediary:

1. Client authenticates the user via an appropriate mechanism.
2. Backend verifies the user's identity, permissions, and context.
3. Backend uses server-side credentials to call the third-party service.
4. Backend returns only the data or results the user is permitted to receive.

Do not place administrative keys or keys accessing private data inside mobile apps assuming certificate pinning, obfuscation, or secure storage makes them unextractable. Secure storage can protect device data under certain conditions, yet it cannot turn a shared secret embedded in a publicly distributed app into a server-side secret.

## 9. Lifecycle Management: Provisioning, Usage, Rotation, and Revocation

API keys require a clear lifecycle from request to deletion. Keys lacking an owner or review date easily persist long after an integration ends.

### 9.1. Provisioning

When creating a key, record:

- Requester or requesting team and risk-appropriate approver.
- Application/integration that will use the key.
- Environment, scopes, resources, and quotas.
- Creation timestamp, expiration date, or review date.
- Secure secret distribution method and approved storage location.
- Owner and team responsible for rotation/revocation.

Never send keys over public chat, unrestricted tickets, or unprotected email. Display the secret only once upon creation if the design permits; the user must save it into an approved location immediately.

### 9.2. Usage and Review

Monitor last used time, calling source, endpoints, scopes exercised, and quota consumption. Review inactive keys, overly privileged keys, unowned keys, and keys used from unusual environments. Do not rely on "last used" alone if logs are incomplete; missing telemetry does not prove a key is unused.

### 9.3. Rotation

Rotation replaces an old key with a new key to reduce the time an exposed secret remains usable. A safe transition process typically includes:

1. Create a new key with equivalent or narrower scopes and permissions.
2. Update the client's secret manager/configuration to use the new key.
3. Verify new requests succeed and logs confirm the client has switched.
4. Maintain a brief overlap window if the system must support both keys concurrently.
5. Revoke the old key after confirming no legitimate clients still use it.
6. Recheck jobs, workers, deployments, and configuration backups that might still hold the old key.

Do not rotate by replacing the key value in one place and assuming all clients updated. Monitor usage rates of the old key and maintain a bounded rollback plan if changes cause disruption.

### 9.4. Revocation

Revoke when a key is exposed, no longer needed, an owner leaves the team, an integration ends, permissions change, or anomalous usage appears. The server must reject revoked keys immediately according to the system's consistency model. If key status is cached, define maximum latency and an emergency cache invalidation method.

After revocation, review places where the key might have appeared: repositories, CI/CD logs, images, artifacts, config files, workstations, secret managers, tickets, and observability systems. If the key may have been used unauthorizedly, inspect activity by key ID and execute appropriate incident response.

## 10. API Keys and Alternative Mechanisms

Long-lived keys are convenient yet can create significant risk if copied. For sensitive or large-scale flows, consider shorter-lived identity and token mechanisms.

| Mechanism | Suitable When | Key Considerations |
|---|---|---|
| Long-lived API key | Simple server-to-server integration, narrow rights, manageable secret | Requires rotation, revocation, quotas, and monitoring |
| OAuth 2.0 Client Credentials | Workload needs short-lived access tokens with specific scopes | Client secret/private key still needs protection; tokens and auth server must be properly configured |
| Workload identity | Services running in cloud or platforms with trusted workload identity | Requires strict trust relationship and audience configuration |
| mTLS | Two services require mutual authentication at the connection layer | Must manage certificates, private keys, rotation, and identity mapping |
| Signed requests | API requires verifying integrity and request origin per custom protocol | Requires replay protection, key management, and exact canonicalization |

No mechanism is automatically secure if granted overly broad permissions or poor key management. Choose methods based on platform capabilities, risk levels, operational requirements, and revocability.

## 11. Inventorying API Keys in the Attack Surface Inventory

API keys should be recorded as identity assets capable of opening paths to APIs and dependent systems. The inventory does not store raw secrets; it stores sufficient metadata to identify the key, owner, permissions, and control evidence.

| Field | Information to Record |
|---|---|
| Key ID/prefix | Non-secret identifier for record lookup |
| Key type | API key, publishable key, client credential, or specific type |
| Owner | Responsible team, application, and individual |
| Consumer | Service, job, pipeline, or integration using the key |
| Environment | Development, staging, production, or other environment |
| Provider/API | Provider, hostname, and called API |
| Scope/permissions | Permitted actions and resources |
| Exposure | Server-side, CI/CD, mobile, frontend, or other usage location |
| Storage reference | Secret manager/vault reference; never store secret value |
| Creation/expiry | Creation date, expiration date, and review date |
| Rotation | Last rotation date and transition procedure |
| Revocation | Status, timestamp, and revocation method |
| Usage evidence | Last used time, source, endpoints, and quotas in safe form |
| Approval | Approval ticket and business justification |
| Risk/response | Overly broad permissions, exposure indicators, remediation plan |

Example of a secret-scrubbed record:

| Field | Illustrative Value |
|---|---|
| Key ID | `key_prod_7F3A` |
| Consumer | `report-export-worker` |
| Provider/API | `api.example.test/v1/reports` |
| Environment | Production |
| Scope | Read-only aggregate reports for workspace `ws-42` |
| Storage reference | `secret-manager://prod/report-export/api-key` |
| Owner | Data Platform Team |
| Expiry/review | Review every 90 days per example policy |
| Last used | 2026-11-20T10:30Z |
| Status | Active |

Values in the table are illustrative only. Actual inventories must pull from key issuance systems, secret managers, API gateways, and organizational operational evidence.

## 12. Monitoring Usage and Detecting Abuse

Stolen API keys may be used from new sources, at unusual hours, or to call endpoints outside their original purpose. Logs and alerts should help detect these changes without logging secrets.

Safe fields to log:

- Non-secret key ID/prefix and integration ID.
- Timestamp, endpoint, HTTP method, and response code.
- Checked scope/permission and authorization decision.
- Network source or workload identity at necessary granularity.
- Request count, quota, latency, and resource consumption.
- Rejection reason, key expired/revoked, or verification failure.
- Changes to status, scope, owner, expiry, and rotation.

Never log key values, full authentication headers, or query strings containing secrets. Redaction must be verified across gateways, reverse proxies, application logs, APM, distributed tracing, error reporting, and CI/CD.

Indicators requiring investigation:

- Key used from a previously unseen ASN, IP, region, or workload.
- A key beginning to call previously unused endpoints or scopes.
- Unusual spikes in request rate, authentication errors, or quota consumption.
- Key continuing to be used after an integration was supposedly decommissioned.
- A single key shared across multiple applications or environments outside design.
- Key holding administrative permissions despite being intended only for read access.
- Multiple keys created within a short window or unusual owner changes.

When signs of key exposure appear, prioritize determining permission scope, revoking or rotating the key, auditing performed activity, and evaluating related secrets. Do not merely delete the key from a repository while leaving the old key valid on the server.

## 13. Controlled API Key Review Process

A review cycle can proceed through these steps:

1. **Finalize scope:** identify organizations, accounts, API providers, environments, repositories, and secret management systems within authorized scope.
2. **Collect catalog:** extract key IDs, owners, consumers, scopes, statuses, and expirations from authoritative management systems.
3. **Cross-check usage locations:** search references in IaC, pipelines, runtime configurations, and deployments; never print secrets to screen or logs.
4. **Assess permissions:** compare current scopes against business needs and identify unused permissions.
5. **Assess exposure:** check whether keys appear in frontends, mobile apps, repositories, artifacts, images, logs, or tickets.
6. **Check lifecycle:** verify owner, last-used, expiry, rotation, revocation, and exposure response procedures.
7. **Prioritize remediation:** narrow permissions, move secrets into vaults, issue new keys, revoke old keys, or replace with workload identity/short-lived tokens.
8. **Verify post-change:** confirm legitimate clients still work and old keys are rejected; update the inventory with evidence.

Inspection actions must respect granted access permissions. Do not test keys found in repositories by calling live APIs without approval and a test environment. Never bulk-download secrets to personal machines to build catalogs.

## 14. Example: Narrowing Permissions of a Reporting Integration Key

A nightly job exports revenue reports for a single workspace. Initially, the job used an API key with administrative rights over the entire provider account. The key was stored in a CI/CD runner environment variable readable by multiple pipelines.

A review revealed three issues: overly broad permissions, usage scope not restricted to one workspace, and no review date on the key. The team remediated as follows:

- Created a new dedicated key for the production job.
- Granted read access only to required reporting endpoints and restricted it to the target workspace.
- Stored the secret in a secret manager, granting read access solely to the workload running the job.
- Updated the pipeline to fetch the secret at runtime and redact authentication headers.
- Verified the job generates reports successfully using the new key.
- Revoked the old administrative key after confirming no valid consumers remained.
- Reviewed logs and usage history of the old key during the potential exposure window.
- Updated the inventory, owner, and next review date.

As a result, if a runner is compromised, the key allows reading only a subset of reports rather than administering the entire account. Limiting permissions does not eliminate all runner risks, yet it shrinks the blast radius of the credential.

## 15. Testing and Verification Checklist

Test in staging environments or test accounts using dummy keys or tightly scoped keys. Never test with real production keys without explicit scope and approval.

| Case | Expected Result |
|---|---|
| Valid, active key with proper scope | Request accepted if other conditions pass |
| Missing, invalid, or tampered key | Request rejected with response disclosing no internal details |
| Expired or revoked key | Unable to access API |
| Read-only key calling write endpoint | Rejected at authorization layer |
| Workspace A key accessing workspace B | Rejected |
| Key used in ungranted environment | Rejected per policy if environment is bound |
| Key exceeding quota/rate limit | Throttled per policy with telemetry emitted |
| New key after rotation | Legitimate client works with new key |
| Old key after rotation/revocation | Rejected after defined transition window |
| Logs and traces | Contain no secrets or full auth headers |
| Keys in frontend bundle/repository | No secret keys; public keys confirmed as approved for public exposure |
| Redirect or proxy forwarding | Credentials not forwarded to untrusted hostnames |

After testing, verify both success paths and rejection paths. Record the test key ID, scope, endpoint, timestamp, and outcome; never store key values in evidence.

## 16. Common Mistakes

- **Treating API keys as user identities:** keys usually represent applications or integrations; actions cannot be attributed automatically to an individual.
- **Sharing one key across multiple services:** expands blast radius and complicates selective revocation.
- **Granting admin rights to read-only integrations:** turns an exposed key into a broad access path.
- **Embedding secrets in frontend or mobile apps:** users can extract secrets from the client.
- **Putting keys in query strings:** exposes secrets in URL logs, history, and telemetry.
- **Storing raw keys in databases or repositories:** increases impact upon unauthorized storage access.
- **Using password hashes for random keys or fast hashes for passwords:** confuses two data types and their protection requirements.
- **Lacking owners or expirations:** keys survive long after integrations end.
- **Rotating without revoking old keys:** leaving two keys active indefinitely defeats rotation.
- **Validating only key existence:** skipping endpoint, tenant, and resource authorization.
- **Relying on IP allowlists as sufficient:** IPs do not replace authentication, authorization, and monitoring.
- **Logging authentication headers:** creates additional secret-leakage paths.
- **Only removing secrets from source code:** exposed keys remain active until the server revokes them.

## 17. Self-Check

1. Who or what does an API key typically represent, and why shouldn't shared keys replace user identities?
2. Why does successful key authentication still require checking scope, tenant, and per-endpoint permissions?
3. Why is SHA-256 hashing acceptable for high-entropy random API keys but unsuitable alone for user passwords?
4. What risks arise when placing secret keys in frontend bundles or query strings?
5. What must a safe rotation process verify before revoking an old key?
6. When an exposed key is found in a repository, why is removing the commit or file insufficient?
7. Which inventory fields are needed so operations know who owns a key, what permissions it has, and where it is used?

Once you can answer these questions, you can treat API keys as identity assets with concrete lifecycles and permission scopes: discover usage locations, identify owners, restrict permissions, protect secrets, control requests, rotate, and revoke with evidence. Effective API key management reduces unnecessary access paths and limits the impact if an integration or workload is compromised.
