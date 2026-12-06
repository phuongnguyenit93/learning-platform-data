# Cloud Secrets Engines and Short-Lived Credentials in Spring Vault

## 1. Why Do Java Applications Need Short-Lived Cloud Credentials?

A Java application running on Kubernetes might need to read an AWS bucket, call a Google Cloud API, or access an Azure resource group. A simple yet risky approach is creating an access key or service principal secret valid for months and placing it in `application.yml`, static environment variables, or CI/CD secrets. If that secret leaks, an attacker can exploit it until an operator manually detects and revokes it.

In the **SPRING_VAULT** module, applications use **HashiCorp Vault** via `VaultTemplate`/`VaultOperations`, authenticating with a workload identity and adhering to Vault ACLs. **Cloud secrets engines** extend Vault's capabilities: the application requests a set of credentials from Vault for a **configured role**, uses those credentials to call cloud APIs for a bounded period, and then renews or replaces them according to each credential type's rules.

For example, `report-worker` only needs to read reports from S3 for about an hour. Instead of issuing a long-lived AWS IAM access key, the platform can configure Vault's AWS secrets engine to generate temporary AWS STS credentials for an S3 read role. The worker retrieves credentials from Vault, passes them to the AWS SDK, and obtains fresh credentials before the session expires.

### Learning Outcomes

After this lesson, you will be able to:

- Distinguish **Vault authentication** from **cloud secrets engines**; identify where workload authentication occurs versus where AWS/Azure/GCP access permissions are created.
- Understand common cloud credential types, TTLs, and practical revocation mechanisms.
- Use `VaultOperations.read(...)` to receive dynamic secrets along with lease metadata; distinguish **leased** responses from **non-leased** responses.
- Design the credential lifecycle in Java applications: issuance, replacement, renewal when permitted, revocation, and error handling.
- Establish least privilege, observability, and meaningful integration tests.

## 2. Issuance Flow and Two Independent Identities

```mermaid
sequenceDiagram
    participant A as report-worker (Java)
    participant V as HashiCorp Vault
    participant C as AWS / Azure / GCP
    A->>V: Authenticate workload (Kubernetes / AppRole / cloud auth)
    V-->>A: Vault token + policy
    A->>V: GET /v1/aws/creds/report-reader
    V->>C: Request credentials for cloud role
    C-->>V: Cloud credential / session
    V-->>A: Credential + lease metadata (if any)
    A->>C: Call cloud API using received credentials
    Note over A,V: Before expiration: renew (if supported) or request a new set
    V->>C: Revoke cloud credential when lease expires/is revoked (if supported)
```

In this flow, there are **two layers of authentication**:

| Layer | Role | Examples | Result |
| --- | --- | --- | --- |
| Authentication **to Vault** | Proves the Java application's identity | Kubernetes service account, AppRole, AWS IAM auth, Azure MSI auth, GCP auth | **Vault token**, bound to policies and its own TTL |
| **Cloud secrets engine** | Grants cloud service access to an authorized Vault workload | `aws/creds/report-reader`, `azure/creds/report-reader`, `gcp/roleset/report-reader/token` | **Cloud credential**, with a lifetime managed by Vault or the cloud provider depending on type |

For instance, an application running on AWS may log into Vault via AWS IAM auth, yet still read from the AWS secrets engine to receive *different* credentials for reading S3. Successfully authenticating to Vault **does not automatically grant** S3 access to the application.

Vault policies control **which endpoints** the workload can call. Cloud provider IAM/RBAC controls **what the credential can do at the provider**. Both layers must be tight: Vault ACLs restrict which roles can be requested, and cloud policies restrict permitted actions and target resources.

## 3. Comparing Three Cloud Secrets Engines

| Engine | Typical Credentials | Read Endpoint | Lifetime / Revocation Management |
| --- | --- | --- | --- |
| **AWS** | IAM user access key; AWS STS `assumed_role`, `federation_token`, `session_token` | `aws/creds/{role}` or `aws/sts/{role}` | IAM user is deleted by Vault on revoke; STS uses AWS session expiration and is generally non-renewable |
| **Azure** | Dynamic service principal or new password for an existing principal | `azure/creds/{role}` | Lease-backed: Vault deletes the generated principal or password on revoke; credentials are usually renewable within limits |
| **Google Cloud (GCP)** | OAuth2 access token or service account key | `gcp/roleset/{name}/token`, `gcp/roleset/{name}/key` | **OAuth2 tokens have no lease** and expire naturally; service account keys carry a Vault lease and can be deleted by Vault on revoke |

The mount names in the table (`aws`, `azure`, `gcp`) are defaults in examples. A system may mount an engine under another name such as `aws-prod`. In that case, paths must be adjusted accordingly; never guess the real mount name from the cloud provider's name.

### How Does Dynamic Differ from Static?

- **Dynamic role:** a new request creates a fresh credential or session with a lifecycle independent of previous requests. For example, Vault creates a new IAM user/key or a new Azure service principal; STS creates a new time-bounded session.
- **Static role/account:** Vault manages credentials for a pre-existing cloud identity, typically rotating its secret on a schedule. For example, an AWS static role uses a fixed IAM user; Azure supports static role mechanisms depending on Vault version/edition.
- **GCP roleset:** typically creates/manages a service account when the roleset is configured, then issues **tokens or keys** from that service account. Do not assume every secret fetch creates a new service account.

Choosing among them depends on cloud APIs, RBAC, quotas, and revocation capabilities—not just the `ttl` property in Vault.

## 4. AWS Secrets Engine: IAM Users and STS Sessions

### 4.1. Credential Types

Vault's AWS secrets engine supports these primary types:

| `credential_type` | How It Is Created | Typical Returned Data | Notes |
| --- | --- | --- | --- |
| `iam_user` | Creates a new IAM user and access key | `access_key`, `secret_key` | Has a Vault lease; deletes IAM user/key on revoke, subject to AWS IAM API |
| `assumed_role` | Calls `sts:AssumeRole` | Access key, secret key, `session_token` | Session expires naturally via AWS STS; suitable for cross-account access |
| `federation_token` | Calls `sts:GetFederationToken` | Three STS credential fields | Subject to Vault's root credential and IAM policy constraints |
| `session_token` | Calls `sts:GetSessionToken` | Three STS credential fields | Inherits caller's permissions; examine underlying privileges carefully |

**Prefer `assumed_role`** for many AWS workloads because it avoids creating long-lived IAM users/keys for every task. Use `iam_user` when a specific service requires an IAM user access key and ensure a reliable cleanup process is in place.

With AWS STS, credentials have an **AWS session** TTL. A `vault lease revoke` operation should not be treated as guaranteed proof that every active AWS STS session is immediately invalidated. Rely on the STS type, AWS-supported mechanisms, and actual expiration time; if compromised, have an incident response playbook ready.

### 4.2. Administrator Configuration Example

Suppose an administrator has set up IAM permissions and a trust policy so Vault can call `sts:AssumeRole` on the `ReportsReadOnly` role in the specified AWS account:

```bash
# Executed by an administrator, once during deployment.
vault secrets enable -path=aws aws

# Configure region; the source credential mechanism for Vault
# (IAM role/workload identity or appropriate method) is already prepared.
vault write aws/config/root region=ap-southeast-1

# Allow this Vault role to receive STS credentials
# only for the approved AWS IAM role.
vault write aws/roles/report-reader \
  credential_type=assumed_role \
  role_arns="arn:aws:iam::111122223333:role/ReportsReadOnly"
```

The ARN and account ID in the example are placeholders and must be replaced with real resources. IAM permissions attached to `ReportsReadOnly` should only allow reading the required report bucket/prefix; the IAM trust policy must allow Vault's identity to assume the role. Never attach `AdministratorAccess` to avoid configuring RBAC.

A workload granted the appropriate Vault policy can request:

```bash
vault read aws/creds/report-reader
```

The response contains fields like `access_key`, `secret_key`, `session_token`, and metadata `lease_id`, `lease_duration`, `lease_renewable` depending on the credential type. In a real application, never print this response to logs, save it as a plain text file, or include it in HTTP outputs.

You can use `vault write aws/sts/report-reader ttl=20m` when the role/credential type supports the `ttl` parameter for STS. The final TTL also depends on AWS STS, the Vault role, and IAM role maximums; clients must observe the returned TTL/expiry rather than assuming `20m` is guaranteed.

## 5. Azure Secrets Engine: Lease-Backed Service Principals

The Azure secrets engine can create **new service principals** with role assignments scoped to a subscription/resource group/resource. Another option is managing passwords for an existing service principal. In both cases, dynamic credentials are tied to a lease for Vault cleanup.

### 5.1. Role Example for a Resource Group

Illustrative example for an administrator (the `azure` engine is already connected to Microsoft Entra ID with the required Graph/Azure RBAC permissions):

```bash
# Administrator defines a role scoped to the target resource group.
# Example uses the Reader role to inspect metadata.
vault write azure/roles/report-reader \
  ttl=1h \
  azure_roles=-<<EOF
[
  {
    "role_name": "Reader",
    "scope": "/subscriptions/<subscription-id>/resourceGroups/Reports"
  }
]
EOF

# Workload reads from the authorized endpoint.
vault read azure/creds/report-reader
```

This snippet describes only the role and read call; connecting the Vault plugin to Azure, configuring admin permissions, and setting tenant/subscription belong to infrastructure deployment. Replace `<subscription-id>` with the real subscription ID.

The response from `azure/creds/report-reader` typically contains:

```text
lease_id        azure/creds/report-reader/<lease-id>
lease_duration  1h
lease_renewable true
client_id       <generated-app-id>
client_secret   <generated-secret>
```

`client_id` and `client_secret` are **Azure credentials**, not a Vault token. A Java application can pass them to the Azure Identity SDK to acquire access tokens for Azure APIs. When the lease is revoked or expires, Vault deletes the dynamic service principal or Vault-created password depending on the role config; the cloud may experience **permission propagation delay**. Do not assume IAM/RBAC changes take effect instantaneously across all Azure regions.

**Distinction:** Azure static role endpoints and direct OAuth token issuance may depend on Vault version/edition. Do not confuse the lifecycle of an **OAuth access token** (which usually expires naturally without a Vault lease) with that of a leased **Azure dynamic service principal credential**.

## 6. Google Cloud Secrets Engine: Tokens and Service Account Keys Differ

The GCP engine can manage a **roleset**, **static account**, or **impersonated account**. Once a Vault role/roleset is set up with appropriate scopes and IAM bindings, applications can obtain OAuth2 tokens or service account private keys.

### 6.1. OAuth2 Access Tokens: Expire Naturally, No Lease

With a roleset configured as `secret_type=access_token`, the workload reads:

```bash
vault read gcp/roleset/report-reader/token
```

The response `data` contains fields like:

```json
{
  "token": "<short-lived-oauth2-token>",
  "expires_at_seconds": 1893459600,
  "token_ttl": 3599
}
```

The `expires_at_seconds` example is an illustrative Unix timestamp, not a guaranteed expiration time for an actual issuance. **This GCP access token is not renewable, not revocable, and has no Vault lease**; it typically has a maximum lifetime of around one hour per GCP API policy. The application must fetch a fresh token before expiration. Never call `vault lease renew` or `vault lease revoke` on a fabricated `lease_id`, because the token response does not contain a lease like a key response does.

Important security point: revoking the Vault token or removing endpoint read permissions **prevents obtaining new GCP tokens**, but does not guarantee that already-issued OAuth2 tokens are immediately invalidated. Risk persists until the token expires or the provider enforces revocation through its own mechanisms.

### 6.2. Service Account Keys: Vault Lease Manages Cloud Keys

With a roleset configured as `secret_type=service_account_key`, read:

```bash
vault read gcp/roleset/report-key/key
```

The response includes `private_key_data` (a **Base64** string of the service account private key JSON), `lease_id`, `lease_duration`, and `renewable`. When the lease expires or is revoked, Vault instructs GCP to **delete the corresponding service account key**.

A service account has a quota on the number of keys it can hold; continuously creating new keys without revoking old ones can trigger quota errors. Prefer short-lived tokens or workload identity federation whenever possible, and only use keys when the SDK/workflow truly requires them. If you must decode `private_key_data`, do so in memory with secure lifecycle handling; never write the private key JSON to a shared filesystem.

### 6.3. Choosing the Right Credential Endpoint

| Case | Endpoint | Lifetime Indicator |
| --- | --- | --- |
| GCP roleset issuing OAuth token | `gcp/roleset/{name}/token` | `token_ttl`, `expires_at_seconds`, **no lease** |
| GCP static-account issuing OAuth token | `gcp/static-account/{name}/token` | Same, no lease |
| GCP impersonated account issuing OAuth token | `gcp/impersonated-account/{name}/token` | Same, no lease |
| GCP roleset issuing service account key | `gcp/roleset/{name}/key` | `lease_id`, `lease_duration`, `renewable` |
| GCP static-account issuing service account key | `gcp/static-account/{name}/key` | Has a Vault lease |

Older paths such as `gcp/token/{roleset}` and `gcp/key/{roleset}` are legacy/deprecated in the current API. Prefer endpoints explicitly specifying `roleset`, `static-account`, or `impersonated-account` to avoid confusion.

## 7. Reading Credentials with Spring Vault

Spring Vault provides `VaultOperations.read(String path)`, implemented by `VaultTemplate`. This is the general way to interact with cloud engines when there is no provider-specific `opsForCloud()` API. The `VaultResponse` returns `data` and lease metadata.

Assume the application already has a `VaultOperations` bean, TLS, Vault namespace (if applicable), and appropriate workload authentication. The following Java 17 code illustrates fetching AWS STS credentials and metadata without logging secrets.

### 7.1. Service Reading AWS STS Credentials

```java
import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

import java.time.Duration;
import java.util.Map;

@Service
public class AwsReportCredentialsService {

    private static final String PATH = "aws/creds/report-reader";
    private final VaultOperations vaultOperations;

    public AwsReportCredentialsService(VaultOperations vaultOperations) {
        this.vaultOperations = vaultOperations;
    }

    public AwsCredentials fetch() {
        VaultResponse response = vaultOperations.read(PATH);
        if (response == null || response.getData() == null) {
            throw new IllegalStateException("Vault returned no AWS credentials");
        }

        Map<String, Object> data = response.getData();
        String accessKey = requiredString(data, "access_key");
        String secretKey = requiredString(data, "secret_key");
        String sessionToken = requiredString(data, "session_token");

        return new AwsCredentials(
                accessKey,
                secretKey,
                sessionToken,
                response.getLeaseId(),
                Duration.ofSeconds(response.getLeaseDuration()),
                response.isRenewable()
        );
    }

    private static String requiredString(Map<String, Object> data, String key) {
        Object value = data.get(key);
        if (!(value instanceof String) || ((String) value).isBlank()) {
            throw new IllegalStateException("Missing Vault field: " + key);
        }
        return (String) value;
    }

    public record AwsCredentials(
            String accessKey,
            String secretKey,
            String sessionToken,
            String leaseId,
            Duration leaseDuration,
            boolean renewable
    ) {
        // Override default record.toString() to avoid leaking secrets in logs.
        @Override
        public String toString() {
            return "AwsCredentials[redacted]";
        }
    }
}
```

In this example, the AWS role **must** be configured as `assumed_role` or an STS type that returns `session_token`. If switched to `credential_type=iam_user`, there is normally **no** session token and you must use a different DTO; never fabricate a dummy string for that field.

`leaseId` is metadata for managing the lease in Vault—**it is not a cloud access key** and not a Vault login token. `leaseDuration` is the lease duration from issuance, not an absolute timestamp; the application must subtract network latency, client initialization time, and a safety margin when scheduling refreshes.

With AWS SDK for Java v2, you can construct a credentials provider from the result above:

```java
import software.amazon.awssdk.auth.credentials.AwsSessionCredentials;
import software.amazon.awssdk.auth.credentials.StaticCredentialsProvider;

// credentials obtained from AwsReportCredentialsService.fetch().
var aws = AwsSessionCredentials.create(
        credentials.accessKey(),
        credentials.secretKey(),
        credentials.sessionToken());

var provider = StaticCredentialsProvider.create(aws);

// Attach provider to the AWS SDK client. When credentials expire,
// rebuild/swap the provider or client according to your rotation strategy.
```

**Attention:** `StaticCredentialsProvider` does not automatically fetch new credentials from Vault upon expiration. For long-running workloads, you need a provider capable of safe refreshing or a client lifecycle that swaps atomically. Avoid re-issuing credentials on every business request; each call to `VaultOperations.read(PATH)` on a dynamic endpoint can create **a new secret/lease**.

### 7.2. Reading Non-Leased GCP Access Tokens

In a GCP token response, expiration data lives in `data.expires_at_seconds`, not in `response.getLeaseId()`.

```java
import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

import java.time.Instant;
import java.util.Map;

@Service
public class GcpAccessTokenService {

    private final VaultOperations vaultOperations;

    public GcpAccessTokenService(VaultOperations vaultOperations) {
        this.vaultOperations = vaultOperations;
    }

    public GcpToken fetch() {
        VaultResponse response = vaultOperations.read(
                "gcp/roleset/report-reader/token");

        if (response == null || response.getData() == null) {
            throw new IllegalStateException("Vault returned no GCP token");
        }

        Map<String, Object> data = response.getData();
        Object token = data.get("token");
        Object expiresAt = data.get("expires_at_seconds");

        if (!(token instanceof String) || ((String) token).isBlank()
                || !(expiresAt instanceof Number)) {
            throw new IllegalStateException("Invalid GCP token response");
        }

        return new GcpToken(
                (String) token,
                Instant.ofEpochSecond(((Number) expiresAt).longValue()));
    }

    public record GcpToken(String token, Instant expiresAt) {
        @Override
        public String toString() {
            return "GcpToken[redacted]";
        }
    }
}
```

This code **does not look for `lease_id`** because the access token endpoint does not issue a Vault lease. Check `expiresAt` before every critical phase of work; fetch a new token with a safety buffer (for example, a few minutes early) rather than waiting for the first cloud API call to fail with `401`. Application host clocks must be synchronized.

### 7.3. Reading Azure Dynamic Client Secrets

For Azure, the Spring Vault operation is similar:

```java
VaultResponse response = vaultOperations.read("azure/creds/report-reader");

if (response == null || response.getData() == null) {
    throw new IllegalStateException("Azure credential response is empty");
}

Map<String, Object> data = response.getData();
String clientId = (String) data.get("client_id");
String clientSecret = (String) data.get("client_secret");

String leaseId = response.getLeaseId();
long leaseTtlSeconds = response.getLeaseDuration();
boolean renewable = response.isRenewable();

// Validate clientId/clientSecret before passing to the Azure Identity SDK.
// Manage lease and credential replacement via the application lifecycle.
```

This example is abbreviated to show the schema; production code must verify `clientId`/`clientSecret` are non-null/non-blank, handle config errors, and synchronize credential replacement with the Azure client. The Azure Identity SDK may also mint **its own access tokens** from the client secret: those access tokens may have a different lifetime than the service principal credential lease, so never conflate the two lifetimes.

## 8. TTL, Lease, Renew, Revoke, and Rotation

### 8.1. Key Fields

A leased dynamic secret is typically returned by Vault in the form:

```json
{
  "lease_id": "azure/creds/report-reader/<opaque-id>",
  "lease_duration": 3600,
  "renewable": true,
  "data": {
    "client_id": "<id>",
    "client_secret": "<secret>"
  }
}
```

- `lease_id`: lease identifier used for management, auditing, and renew/revoke when permitted.
- `lease_duration`: TTL **in seconds** at the moment of return.
- `renewable`: whether **Vault** permits requesting a lease renewal. It does not guarantee indefinite renewal: `max_ttl`, credential type, provider, and token status still apply.
- `data`: the cloud credential, which must be protected as a secret. Do not infer the presence of a lease simply because `data` contains a token/key.

Beyond the lease, an application may have **at least three lifetimes** to track: (1) Vault login token, (2) Vault secret lease, and (3) cloud session/token enforced by AWS/Azure/GCP. The **shortest remaining valid lifetime** generally governs how long work can proceed.

### 8.2. Inspecting and Managing Leases via CLI

The following commands require appropriate permissions on `sys/leases` and should only be used on **leases in test environments or belonging to jobs you own**:

```bash
# Obtain lease_id from a secret read; do not invent placeholder strings.
vault lease lookup "$LEASE_ID"

# Only attempt renewal when the response has renewable=true
# and the credential type supports renewal.
vault lease renew "$LEASE_ID"

# Proactively revoke a secret before expiration.
vault lease revoke "$LEASE_ID"
```

For STS or **non-renewable** GCP OAuth2 tokens, the right approach is to **request a new credential set** before expiration. For dynamic credentials with renewable leases, renewal can keep the same credential active within configured limits; when reaching `max_ttl` or if renewal fails, switch to a new credential.

**Do not treat `vault lease revoke` as absolute proof that every cloud API rejects the credential at that exact millisecond.** Providers may have IAM propagation delays, independent session/token lifecycles, or revocation constraints. Verify cloud behavior per credential type.

### 8.3. Practical Refresh Schedule for a Java Service

A safe lifecycle for long-running jobs:

1. **Acquire:** read the secret via Vault, recording acquisition time and TTL/lease metadata; validate schema and perform a lightweight access check if appropriate.
2. **Use:** build the cloud SDK client/provider from credentials **only in memory**, limit cloud permissions, and never share via logs.
3. **Refresh early:** as expiration approaches, try renewing if renewable per contract; otherwise **request new credentials**.
4. **Cutover:** construct a new cloud SDK client/provider, verify it can invoke the service, and safely route new requests to the new client.
5. **Cleanup:** close or retire the old client; revoke the old lease when appropriate, understanding cloud provider revocation limits.
6. **Error handling:** use bounded retries with backoff/jitter, avoid spawning floods of new leases in a loop, and alert if insufficient time remains before expiration.

To prevent multiple threads from calling Vault concurrently, centralize credential management and use single-flight/locking during refresh. Refresh timing must account for **clock skew**, credential issuance latency, IAM propagation, and network jitter. For applications using Spring Vault lifecycle management, `SecretLeaseContainer` can help track and renew/rotate dynamic leased secrets as configured; verify supported backends and credential types, and do not blindly apply it to non-leased GCP OAuth tokens.

Note that `VaultTemplate.read()` is a one-shot read API. Calling this method alone **does not schedule refreshes**, does not renew cloud credentials, and does not update AWS/Azure/GCP SDK providers.

### 8.4. How Does Vault Token Expiration Affect Leases?

Dynamic leases are typically tied to the session/token that requested the secret. When the parent token is revoked or expires, associated leases may be revoked by Vault under lease ownership rules. **Already-issued cloud credentials** remain subject to provider-specific revocation behavior; for instance, non-leased GCP tokens continue working until natural expiration.

Configure Spring Vault session management (e.g., Kubernetes auth/AppRole re-authentication as needed, valid TLS) instead of embedding static Vault root tokens in the application. In jobs running for many hours, test both Vault login expiration and cloud credential expiration together.

## 9. Least Privilege for Workloads

A Vault HCL policy allowing the Java report worker to read only the **administrator-approved** AWS, Azure, and GCP roles:

```hcl
path "aws/creds/report-reader" {
  capabilities = ["read"]
}

path "azure/creds/report-reader" {
  capabilities = ["read"]
}

path "gcp/roleset/report-reader/token" {
  capabilities = ["read"]
}
```

In production, keep **only the paths actually used by the application**. Never grant `list` or `update` across all of `aws/*`, `azure/*`, or `gcp/*` just because one role is needed. Avoid granting workloads engine configuration permissions such as `aws/config/root`, `azure/config`, or `gcp/config`.

A useful permission separation model:

| Identity | Vault Permissions | Cloud Permissions |
| --- | --- | --- |
| Platform administrator | Manage mounts, roles, cloud integration configs, and policies | Permissions to create/govern IAM/RBAC per procedure |
| `report-worker` | Read-only on credential issuance endpoints for `report-reader` | Read-only on report resources via issued credentials |
| Lease operations job | Renew/revoke only target leases if permitted | No cloud admin privileges from the app |
| QA engineer | Dedicated test roles and test cloud resources | No access to production data |

Response wrapping can be used to reduce credential exposure across intermediary handoffs if required by the architecture. Regardless of mechanism, Vault tokens, AWS secret keys, Azure client secrets, GCP service account keys, and GCP OAuth tokens **must all be treated as sensitive secrets**. Never send these values into logs, traces, exceptions, URL query parameters, metric labels, commits, or public API outputs.

## 10. Error Handling and Monitoring

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| Vault `403 permission denied` | Wrong Vault role/policy, workload auth token lacks path permission | Verify Vault identity/policy and endpoint; never replace with a root token |
| Vault `404` or empty data | Wrong mount, unconfigured role, or legacy endpoint path | Cross-check mount/role names and secret type |
| Vault `429`/`5xx` or timeout | Rate limiting, Vault HA/network issue, or cloud provider error | Bounded retries with backoff/jitter and alerting |
| Vault returns secret but AWS `AccessDenied` | Faulty AWS IAM role policy, trust policy, bucket policy, or session constraint | Inspect actual cloud permissions; do not escalate privileges blindly |
| AWS `ExpiredToken` / GCP `401` | Cloud credential expired, clock skew, or SDK caching old credential | Refresh earlier, swap provider/client, synchronize clocks |
| Azure credential issued but API rejects | Slow RBAC propagation or wrong scope/role assignment | Verify scope; use bounded retries for newly created roles, never infinite loops |
| GCP key issuance fails | Key quota reached or missing service account key admin permission | Revoke unused keys; reconsider using tokens instead of keys |
| `lease renew` fails | Lease is non-renewable, expired, past max TTL, or missing ACL | Do not loop renewals infinitely; request new credentials if supported |
| Cloud still accepts credential after revoke | STS/OAuth does not revoke immediately, or IAM propagation delay | Account for cloud revocation limits; rely on TTL and incident response playbooks |

Metrics to track:

- Secret read count by **engine and role** (never attach access keys/client secrets).
- Issuance success/failure rates, Vault and cloud latency, retry counts.
- Remaining time until token/lease expiration, successful renewals, failed rotations.
- Uncleaned credentials/keys, cloud quotas, and failed revocation events.
- `401`/`403` errors from cloud APIs immediately after issuance or refresh.

In particular, a retry on `aws/creds/report-reader` or `azure/creds/report-reader` can **create an additional dynamic credential**. If the first request succeeded on Vault but the response was lost due to a timeout, the retry creates another lease. To prevent credential leaks and quota exhaustion, bound retry attempts, track issued leases, manage cleanup, and use sensible retry intervals.

## 11. Integration Testing with Vault and Cloud Sandboxes

Test Java applications against a real Vault instance in an isolated environment and a cloud sandbox/test account with limited resources. Combine Vault response contract tests with a minimal-privilege cloud API call; mocking `VaultOperations` alone will not catch wrong IAM trust policies, RBAC propagation delays, or real token lifetimes.

| Scenario | Outcome to Verify |
| --- | --- |
| Valid workload reads `aws/creds/report-reader` | Returns the three required AWS STS fields and lease metadata; cloud SDK reads test resource |
| Workload uses another Vault role | Vault denies reading the ACL-protected endpoint |
| AWS role restricted to S3 prefix `reports/` | Allowed objects can be read; write/delete or out-of-scope prefixes are denied |
| Azure dynamic principal created | `client_id`/`client_secret` work within scope; out-of-scope roles are denied |
| Azure lease revoked in sandbox | Vault-created cloud principal/password is cleaned up per contract; check actual delay |
| GCP access token | Has `expires_at_seconds`, **no lease**; system proactively fetches a fresh token before expiration |
| GCP service account key | Has `lease_id`; after revoke, key is deleted and rejected by cloud API per GCP behavior |
| Clock near TTL | Java service swaps credential/provider before cloud requests fail |
| Network error mid-fetch | Application performs bounded retries and exposes no secrets in errors/logs |
| Concurrent refresh threads | No burst of duplicate leases created and no expired credentials used |

A sequential AWS test could: (1) configure a Vault role that only reads a test bucket; (2) issue STS credentials and call S3 successfully; (3) verify write operations are denied; (4) shorten TTL appropriately in the sandbox; (5) wait for the old credential to expire, then have the service fetch a new one and confirm S3 reads succeed again. Never test expiration by altering clocks on production hosts.

For GCP, write **two separate tests**: the token endpoint must handle `expires_at_seconds` without a lease; the key endpoint must handle `lease_id`, renewal/revocation, and key quotas. Merging both cases into a single `if (response.getLeaseId() != null)` branch easily overlooks cloud provider constraints.

## 12. Self-Check Questions

1. An application successfully logs into Vault using Kubernetes auth. Why is that not enough to access S3?
2. When using AWS `iam_user` versus `assumed_role`, how do they differ in IAM identity creation, session tokens, and revocation mechanisms?
3. Why do GCP OAuth2 access tokens have an expiration time but **no Vault lease**? Which field should the application use to schedule refreshes?
4. If an Azure dynamic secret has `renewable=true`, does that guarantee the credential can be used indefinitely?
5. A Java client using `StaticCredentialsProvider` fetched AWS STS credentials once at startup. What happens if it never swaps the provider after the credentials expire?
6. If a Vault call already created a secret but the HTTP response was lost, why can unbounded retries inflate the number of active leases/keys?

## References

- [HashiCorp Vault — AWS secrets engine](https://developer.hashicorp.com/vault/docs/secrets/aws): IAM users, AssumeRole/STS, static roles, and AWS permissions.
- [HashiCorp Vault — AWS Secrets Engine HTTP API](https://developer.hashicorp.com/vault/api-docs/secret/aws): `aws/creds`, `aws/sts` endpoints, and TTL parameters.
- [HashiCorp Vault — Azure secrets engine](https://developer.hashicorp.com/vault/docs/secrets/azure): dynamic service principals, role assignments, leases, and limits.
- [HashiCorp Vault — Google Cloud secrets engine](https://developer.hashicorp.com/vault/docs/secrets/gcp): rolesets, non-leased OAuth access tokens, and leased service account keys.
- [HashiCorp Vault — Lease, Renew and Revoke](https://developer.hashicorp.com/vault/docs/concepts/lease): dynamic secrets and token lifecycles.
- [Spring Vault — VaultOperations](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultOperations.html): `read(String)` and `VaultTemplate`.
- [Spring Vault — VaultResponseSupport](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/support/VaultResponseSupport.html): `getData()`, `getLeaseId()`, `getLeaseDuration()`, `isRenewable()`.
- [Spring Vault — Credential Rotation](https://docs.spring.io/spring-vault/reference/vault/credential-rotation.html): `SecretLeaseContainer`, token/session lifecycle, and rotation rules.

**Key Takeaway:** Cloud secrets engines let Java workloads receive cloud access **by role and for a bounded time**. Proper design treats the **Vault token**, **Vault lease**, and **cloud credential lifetime** as separate lifecycles, selecting refresh/revocation strategies according to the **actual credential type**.
