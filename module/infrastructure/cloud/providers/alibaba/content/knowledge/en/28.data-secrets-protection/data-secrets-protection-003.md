# Secrets Manager and Application Secrets Lifecycle

## 1. Context and Learning Outcomes

In the **CLOUD_PROVIDERS_ALIBABA** module, learners build and operate applications on Alibaba Cloud spanning RAM, VPC, ECS, OSS, RDS/PolarDB, ACK, containers, serverless, event integration, and monitoring. In the **Data and Secrets Protection** chapter, a fundamental requirement is removing passwords, tokens, and authentication keys from source code and managing their **entire lifecycle**.

Suppose `orders-api` is written in Java/Spring Boot and deployed on ACK. The application uses an RDS password to create orders, calls a partner API using a client secret, and may access OSS. If the password is in `application.yml`, an AccessKey is written into a Dockerfile, or a token appears in CI logs, attackers can harvest it from Git history, image layers, manifests, build machines, or monitoring tools. Once a key is compromised, changing one config line does not ensure all running Pods have stopped using the old credential.

Alibaba Cloud **Key Management Service (KMS) – Secrets Manager** stores secret values in encrypted form, lets applications with an appropriate identity retrieve them at runtime, supports versions/stages, supports rotation for certain credential types, and integrates auditing. This raises key questions: **Who can read? When must rotation happen? How do apps receive the new version? What happens when KMS or the database is unavailable? When is deletion permitted?**

After this lesson, learners can:

- Distinguish **secret**, **encryption key**, **RAM role**, **STS token**, and regular application configuration.
- Choose the right secret type: generic, RAM, managed database (RDS, PolarDB, Redis/Tair), or ECS.
- Design inventory, least-privilege permissions, network restrictions, auditing, and secret retention policies.
- Retrieve secrets from Java using **Secrets Manager Client SDK v2**, without embedding long-lived AccessKeys in images.
- Compare **ACK RRSA**, KMS Agent, Secrets Store CSI, and direct SDK calls from the application.
- Manage `ACSCurrent`, `ACSPrevious`, cache TTL, refresh, rotation, revocation, and JDBC connections.
- Build runbooks for KMS outages, rotation failures, leak incidents, and scheduled deletion.
- Measure operations, set alerts, control costs, and practice on test resources.

**Technical scope:** Java 17/21, Spring Boot 3.x, Alibaba Cloud KMS, ECS, and ACK. API names, SDKs, console menus, network endpoints, and pricing may vary by region, edition, instance type, and release date. Always verify documentation for the **actual environment** before performing administrative or rotation tasks.

## 2. Commonly Confused Concepts

| Component | Role | Example | Note |
| --- | --- | --- | --- |
| **Secret value** | Sensitive value used to authenticate to a target system | RDS password, OAuth client secret, API key | Never put in Git, images, logs, dumps, or responses. |
| **KMS encryption key** | Key that encrypts the secret value in KMS | Symmetric key in KMS instance | Not synonymous with a password; key and secret must belong to the same KMS instance under the current model. |
| **RAM role + STS** | Application identity and permissions for Alibaba Cloud APIs | ECS instance RAM role, ACK RRSA | Prefer temporary credentials over long-lived AccessKeys. |
| **Secret name/ARN** | Identifier of a managed secret | `prod/orders/rds-application` | Metadata, not the secret value; avoid names/tags that expose sensitive info. |
| **Stage label/version** | Selects which secret version is used | `ACSCurrent`, `ACSPrevious`, `ACSPending` | Labels point to versions; they do not prove the credential is still valid at the provider. |
| **Regular configuration** | Non-credential parameters | JDBC hostname, region, secret name, retry timeout | Can be stored in ConfigMap/IaC per policy. |

**Secrets Manager does not replace RAM.** Applications must still prove their identity to call `GetSecretValue`. If calling OSS with a RAM role/STS is already sufficient, **do not create another long-lived RAM user AccessKey to store in KMS** and then use that AccessKey to call OSS. Moving a secret from `application.yml` to KMS while hardcoding another "root" AccessKey to read KMS merely shifts the problem.

### 2.1. Why Common Secret Storage Methods Still Carry Risk

| Storage Method | Benefits | Limitations |
| --- | --- | --- |
| Hardcoded in Java/`application.yml` | Easy for demos | Value persists in Git history, binaries, code reviews, and artifacts; rotation requires code/config edits and redeployment. |
| Plaintext environment variables | Easy container integration | Can leak via CI logs, process env, debug dumps, or manifests; running processes do not automatically pick up new values. |
| Kubernetes Secret | Convenient Pod volumes and RBAC | **Base64 is not encryption**; must protect etcd/backups, RBAC, kubelet, and secret encryption. |
| Plaintext file | Fits legacy apps | Can leak via image layers, snapshots, volumes, or file permissions. |
| KMS Secrets Manager + workload identity | Centralized retrieval, audit, rotation/versioning | Requires designing IAM/network, caching, refresh, and outage handling; plaintext still exists in memory during use. |

No mechanism prevents a secret from ever appearing in plaintext: the application must receive the real value to authenticate to the DB/provider. A secrets management system reduces exposure scope and value lifetime; **it does not replace process/host hardening, CVE patching, network isolation, and least privilege**.

## 3. Components of KMS Secrets Manager

A typical deployment requires:

1. **KMS instance**: purchased/enabled and in the Enabled state, with an appropriate region, secret quota, gateway, and capacity tier.
2. **Symmetric encryption key**: protects secret values; the key and secret belong to the **same KMS instance**. Verify key state, key policy, and backup/recovery procedures.
3. **Secret metadata**: name, type, ARN, tags, encryption key, creation time, and rotation policy. Per KMS documentation, metadata **is not encrypted by the same mechanism as the secret value**; never put tokens/passwords in tags/descriptions.
4. **Secret versions**: each updated value is written to a version with a version ID and stage labels.
5. **RAM and secret/key policies**: define which principals can read, update, rotate, modify policies, or delete.
6. **Client SDK/Agent**: the application receives plaintext secrets over an authenticated, encrypted connection using policy-defined caching/refresh.
7. **ActionTrail/observability**: tracks administrative actions and recorded accesses, while observing errors/latency in the application.

```mermaid
flowchart LR
    ADM["Security admin / IaC"] -->|"Create + policy + rotate"| K["KMS instance<br/>Secrets & symmetric key"]
    ID["ECS RAM role / ACK RRSA<br/>STS temporary credentials"] --> APP["Java/Spring Boot"]
    APP -->|"GetSecretValue over TLS"| K
    K -->|"ACSCurrent plaintext response"| APP
    APP -->|"DB credential"| DB["RDS / PolarDB"]
    APP -->|"API token"| API["Partner service"]
    K -. "Audit events" .-> AT["ActionTrail → SLS/OSS"]
    APP -. "Redacted metrics" .-> MON["ARMS / Prometheus"]
```

KMS encrypts data at rest, but after authentication and authorization checks, the API returns plaintext to the application **over TLS**. Never log the `SecretInfo` response object as it may contain the secret value. Secret read permissions must be separated from instance administration or encryption key modification permissions.

### 3.1. Distinguishing Secrets Manager from KMS Key Rotation

Changing an **encryption key** and changing a **credential value** are two different operations. If an RDS password leaks, rotating only the encryption key in KMS **does not prevent** the old password from logging into RDS. Conversely, when rotating a password, secret versions and consumers must be updated even if the KMS encryption key does not change.

Do not disable/delete an encryption key to "lock out a user" without understanding the consequences: applications could lose access to every secret protected by that key. To revoke a workload's access, usually edit the RAM/secret policy; to revoke a compromised credential, rotate/revoke that credential at the target system.

## 4. Choosing the Appropriate Secret Type

| Type | Content | Rotation | Key Points |
| --- | --- | --- | --- |
| **Generic secret** | API keys, OAuth keys, self-managed service passwords, strings/binary | Store new version via console/`PutSecretValue`; periodic rotation requires custom automation, e.g., Function Compute | KMS does not change passwords at external providers automatically; generic secrets support custom stage labels. |
| **RAM secret** | AccessKey pair of a RAM user | KMS managed rotation on schedule or manually | Prefer roles/STS whenever possible instead of managing long-lived AccessKeys. |
| **RDS database secret** | RDS account/password | KMS managed, single-account or dual-account mode | Dual-account suits HA workloads; single-account may cause a brief disruption. |
| **PolarDB database secret** | PolarDB MySQL/PostgreSQL account/password | KMS managed **dual-account** per current guidance | Does not by default have single-account/import modes like RDS. |
| **Redis/Tair database secret** | Redis/Tair account/password | Managed dual-account | Must verify consistent permissions on both accounts. |
| **ECS secret** | ECS login password or SSH key pair | KMS managed rotation | Not a replacement for RAM roles when calling Alibaba Cloud APIs. |

**Important note:** for managed RAM/database/ECS secrets, once handed over to KMS management, perform rotations **through KMS**. Manually changing or deleting accounts/passwords directly in RDS/RAM/ECS can desynchronize KMS versions and cause subsequent rotations to fail.

### 4.1. Generic Secrets Do Not Automatically Update Target Systems

Suppose partner credentials are stored in secret `prod/orders/partner-api`:

```json
{
  "clientId": "partner-orders",
  "clientSecret": "DUMMY_EXAMPLE_ONLY"
}
```

This is a **dummy string**. If you change `clientSecret` in KMS to `DUMMY_B` while the partner still only accepts `DUMMY_A`, API calls will be rejected. Generic rotation requires coordination: issue credential B **at the partner**, test it, update KMS `ACSCurrent`, switch consumers, and then revoke A. If the provider does not support two active keys concurrently, a different maintenance/overlap strategy is needed.

For self-managed databases on ECS, a generic secret likewise **does not execute SQL password changes automatically**. Use managed database secrets when RDS/PolarDB is KMS-supported and automated credential rotation is desired, while still verifying the application's connection pool picks up the new value.

### 4.2. Distinguishing RDS Single-Account and Dual-Account

| Model | Rotation Mechanism | Consequence |
| --- | --- | --- |
| **Single-account** | KMS changes the password of **the same account** | During transition, the old password may stop working before the app picks up the new password; requires retry/refresh and readiness for brief disruption. |
| **Dual-account** | KMS alternates **two accounts** with equivalent permissions | Reduces disruption during credential swaps, but consumers must adopt **both the new username and password**; never hardcode the username. |

Per KMS documentation, RDS supports both methods, while PolarDB supports dual-account. Do not bind **the same RDS account** to multiple independent RDS secrets: when one secret rotates, the remaining secrets may hold stale passwords.

## 5. Secret Lifecycle from Inventory to Deletion

```mermaid
flowchart TD
    I["Inventory / owner / data classification"] --> C["Create KMS instance + key + secret"]
    C --> P["Configure RAM + key/secret policies"]
    P --> D["Distribute name / identity, not plaintext"]
    D --> A["Application reads ACSCurrent"]
    A --> U["Use with cache + refresh monitoring"]
    U --> X{"Scheduled rotation<br/>or suspected compromise?"}
    X -->|Schedule| N["Issue new credential/version"]
    X -->|Incident| Q["Contain → revoke / rotate urgently"]
    N --> T["Validate new credential / overlap"]
    Q --> T
    T --> S["Switch consumers to new credential"]
    S --> R["Revoke old credential safely"]
    R --> U
    U --> E{"No consumers left?"}
    E -->|Yes| Z["Revoke access, schedule deletion"]
    Z --> F["Recovery period / final deletion"]
```

### 5.1. Inventory Must Include Runtime Consumers

| Attribute | Example | Reason |
| --- | --- | --- |
| Name/type | `prod/orders/rds-app` / RDS dual-account | Identifies rotation policy and access API. |
| Owner/team | `orders-platform` | Identifies on-call responders, approvers, and remediation owners. |
| Region/instance | `ap-southeast-1` / KMS ID | Prevents clients from pointing to the wrong KMS instance. |
| Consuming workloads | ACK namespace, service account, ECS role, Jobs | Identifies who must refresh upon rotation. |
| Next/last rotation | Per approved policy | Alerts on overdue or failed rotations. |
| Access policy and review | Authorized reader roles, admins | Least-privilege audit; avoids lingering old permissions. |
| Retention/deletion status | Active, Retiring, DeletionScheduled | Prevents deleting a secret while a CronJob still runs. |

Do not check only Deployments: overnight CronJobs, init containers, sidecars, CI scripts, background workers, and older app versions may also consume credentials. Every secret must have an **owner** and alert recipient; never leave "orphaned" secrets in the registry.

### 5.2. Steps to Create a Secret

1. Purchase/enable a KMS instance in the right **region/secret quota/VPC**; confirm status is Enabled.
2. Create a symmetric key in the same instance, configure key permissions per policy, and determine the secret type.
3. In the KMS console → **Resources → Secrets**, select generic/RAM/database/ECS, assign an environment-clear name, and add **non-sensitive** tags and description.
4. For managed types, specify the source resource and configure rotation mode/interval per the **secret type documentation**; e.g., RDS has single/dual-account.
5. Attach RAM/secret policies: runtime reads only specific secrets; rotation worker has update permissions; admin manages policies.
6. From a test workload, call `GetSecretValue` and verify **actual login to the DB or partner API**, not merely HTTP 200 status.

### 5.3. `ACSCurrent`, `ACSPrevious`, and `ACSPending`

```text
Initially:
  secret / version v1  <- ACSCurrent (credential A)

During rotation:
  version v2            <- ACSPending (during transition phase)
  version v1            <- ACSCurrent

After completion:
  version v2            <- ACSCurrent (credential B)
  version v1            <- ACSPrevious (credential A)
```

Stage labels are **pointers**, not copies of secret values. `GetSecretValue` defaults to returning the version labeled `ACSCurrent` per KMS documentation. **Only generic secrets** support custom stage labels. An old version still existing in KMS does not guarantee the old password still works at the database/provider: the provider may have already revoked A.

Generic secrets have a version count limit (current documentation states **10**); older versions without stage labels may be automatically purged when exceeding the limit. Do not treat `ACSPrevious` as a permanent backup; plan rotation rollback around **target system state**, not KMS labels alone.

### 5.4. Controlled Revocation and Deletion

1. Verify all consumers, Jobs, and backup scripts have migrated off the secret or stopped running.
2. Revoke RAM permissions and provider credentials in an order matching expiration windows.
3. Obtain approval for deletion; where supported, use **scheduled deletion of 7–30 days** for a recovery window, and restrict Delete Immediately permissions.
4. During the recovery window, monitor that no application fails due to the pending deletion; finalize deletion only after verification.
5. Record audit evidence: owner, reason, date, source resource, and approver.

**Deleting an RDS/PolarDB secret in KMS does not automatically delete the account/password in the database**; a separate procedure is needed to clean up remaining accounts. Do not cancel a KMS instance or disable an encryption key while secrets still require retrieval.

## 6. Networking, Identity, and Access Permissions

### 6.1. Workload Identity Instead of Long-Lived AccessKeys

**ECS:** use an instance RAM role and temporary STS credentials from instance metadata via a supported credential provider. Never hardcode a primary account AccessKey in images, source code, or environment variables. An ECS instance typically binds only one RAM role, so carefully manage permissions across applications sharing an instance.

**ACK:** prefer **RAM Roles for Service Accounts (RRSA)**, using OIDC/STS to grant permissions per Pod/ServiceAccount. Verify trust policy, OIDC provider, role ARN, and resource permissions for the **exact** KMS secret. Do not let all Pods inherit read permissions to all secrets from a node RAM role by default.

**Function Compute:** use a dedicated execution identity/role for rotation automation; do not reuse the application's read-only role. For systems outside Alibaba Cloud, evaluate OIDC federation/STS or controlled connectivity rather than defaulting to long-lived AccessKeys.

```text
Anti-pattern:
  App wants to avoid hardcoding DB password
  → puts DB password into KMS
  → hardcodes ALIBABA_CLOUD_ACCESS_KEY_SECRET in Dockerfile
  → merely shifts the root secret to another type!

Better:
  App has workload identity (ECS RAM role / ACK RRSA)
  → temporary STS + scoped RAM policy
  → GetSecretValue for exact secret
  → DB/API uses credential fetched at runtime
```

### 6.2. Shared and Dedicated Gateways

| Gateway | Access Path | When Used | Notes |
| --- | --- | --- | --- |
| **Shared public endpoint** | Public network | Administration or workloads outside VPC when permitted | TLS, RAM auth, egress protection, and auditing. |
| **Shared VPC endpoint** | Alibaba Cloud VPC in supported regions | ECS/ACK in same region, standard retrieval needs | Check regional availability and network access rule config. |
| **Dedicated KMS instance gateway** | KMS private network | VPC workloads requiring strict control and throughput | Per-instance endpoint; use **instance CA certificate** to verify TLS. |

Example address formats:

```text
Shared public:  kms.<region>.aliyuncs.com
Shared VPC:     kms-vpc.<region>.aliyuncs.com
Dedicated:      <kms-instance-id>.cryptoservice.kms.aliyuncs.com
```

**Do not guess URLs by pattern**: obtain actual endpoints from the KMS console and documentation for your region/instance. Shared gateways support management OpenAPI; dedicated gateways support designated data-plane APIs such as secret retrieval, but do not replace shared gateways for all create/update/delete secret tasks. With a dedicated gateway, download and trust the **instance CA certificate**; never disable TLS validation as a "quick fix" for handshake errors.

When the KMS instance is in a different VPC from the Pod/ECS, check **VPC binding, routes, PrivateZone/DNS, NetworkPolicies, and security groups**. A Pod having outbound Internet access does not mean it can reach a dedicated private endpoint.

### 6.3. Least-Privilege RAM Permissions

| Identity | Needs Only | Avoid Granting |
| --- | --- | --- |
| **Application** | `GetSecretValue` for ARNs of one or a few secrets in the same environment | Create/Delete/Rotate, reading secrets across all services, KMS admin. |
| **Rotation worker** | Read/Put/Rotate secret and update credentials at allowed providers | Global KMS instance admin, root AccessKeys. |
| **Security/platform admin** | Manage keys/secrets/permissions and approve deletions | Using admin identities directly inside Pods or routine CI pipelines. |

KMS supports identity-based RAM policies and resource-based policies; effective permissions depend on role trust, actions, ARNs, key/secret policies, and conditions. Never copy `Resource: "*"` policy examples into production. System policies granting administrative permissions for **provisioning** should not be granted to read-only applications.

## 7. Java/Spring Boot Retrieving Secrets via Secrets Manager Client SDK v2

For Java applications, Alibaba Cloud provides the **Secrets Manager Client** with caching, refresh, and retry capabilities. SDK v2 supports Java 8+ and cloud-native identities such as ECS RAM role, OIDC role ARN, or the default credential chain. It reads secret values and **does not** replace management SDKs when creating/deleting secrets. Methods in the example below are cross-checked against the Alibaba Cloud SDK v2 repository.

### 7.1. Maven Dependency

```xml
<dependency>
    <groupId>com.aliyun</groupId>
    <artifactId>alibabacloud-secretsmanager-client-v2</artifactId>
    <version>2.0.2</version>
</dependency>
```

**Version 2.0.2 is only an example cited in the SDK README**, not necessarily the latest release at all times. Pin an organization-tested version, review CVEs, and check Java SDK docs. Some doc pages show a `V2.0` package representation in snippets while the actual repository uses `com.aliyuncs.kms.secretsmanager.client.v2`; follow the actual downloaded artifact in your IDE and never mix SDK v1 and v2.

### 7.2. Config Contains Only References, Not Passwords

```yaml
app:
  kms:
    region: ${ALIBABA_CLOUD_REGION:ap-southeast-1}
    partner-secret-name: ${PARTNER_SECRET_NAME:prod/orders/partner-api}
```

Example `secretsmanager.properties` for an **ECS instance RAM role** via shared VPC gateway when that endpoint is supported in the region:

```properties
credentials_type=ecs_ram_role
credentials_role_name=orders-kms-read-role
cache_client_region_id=[{"regionId":"ap-southeast-1","endpoint":"kms-vpc.ap-southeast-1.aliyuncs.com","vpc":"true"}]
```

Region, endpoint, and role name values **are illustrative only**; for ACK RRSA/OIDC, use `credentials_type=oidc_role_arn` or the properly configured default credential chain per SDK v2—**do not** blindly copy `ecs_ram_role` into arbitrary Pods. The properties file above contains identity/endpoint info but **contains no AccessKey Secret**. Verify the actual runtime credential provider to ensure it does not fall back to a long-lived key from a development environment.

### 7.3. Spring Boot Adapter Without Printing Secret Values

Suppose `prod/orders/partner-api` holds a generic JSON secret with `clientSecret`:

```java
import com.aliyuncs.kms.secretsmanager.client.v2.SecretCacheClient;
import com.aliyuncs.kms.secretsmanager.client.v2.SecretCacheClientBuilder;
import com.aliyuncs.kms.secretsmanager.client.v2.model.SecretInfo;
import com.aliyuncs.kms.secretsmanager.client.v2.service.BaseSecretManagerClientBuilder;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.stereotype.Component;

@Configuration
class KmsClientConfiguration {
    @Bean
    SecretCacheClient secretCacheClient(
            @Value("${app.kms.region}") String region) throws Exception {
        return SecretCacheClientBuilder.newCacheClientBuilder(
                BaseSecretManagerClientBuilder.standard()
                        .withRegion(region)
                        .build()
        ).build();
    }
}

@Component
class PartnerCredentialReader {
    private final SecretCacheClient client;
    private final ObjectMapper json;
    private final String secretName;

    PartnerCredentialReader(
            SecretCacheClient client,
            ObjectMapper json,
            @Value("${app.kms.partner-secret-name}") String secretName) {
        this.client = client;
        this.json = json;
        this.secretName = secretName;
    }

    String getCurrentSecret() throws Exception {
        SecretInfo info = client.getSecretInfo(secretName);
        // DO NOT log info or info.getSecretValue().
        JsonNode node = json.readTree(info.getSecretValue());
        String token = node.path("clientSecret").asText();
        if (token.isBlank()) {
            throw new IllegalStateException("Invalid credential schema");
        }
        return token;
    }
}
```

This snippet illustrates a **secret-reading adapter**, excluding the partner API caller. `ObjectMapper` must be provided by Spring Boot/Jackson; `token` should only be used inside an HTTP adapter with endpoint allowlisting, TLS, and request deadlines. The snippet handles **text/JSON secrets**; for binary secrets, check `SecretDataType` and SDK byte-reading methods. Reuse **one** client across the application lifecycle rather than creating a new client per HTTP request; on shutdown, release resources using the lifecycle API available in your **actual SDK version**.

**Crucial note:** many SDK examples print `SecretInfo` to prove retrieval succeeded. In production, **never use `System.out.println(secretInfo)`**, serialize it into logs, or include it in exception bodies; `SecretInfo` can contain the full plaintext value.

### 7.4. Dedicated Gateway and Certificates

With a dedicated KMS gateway, the SDK must be configured with the instance endpoint and **CA certificate**:

```properties
credentials_type=ecs_ram_role
credentials_role_name=orders-kms-read-role
cache_client_region_id=[{"regionId":"ap-southeast-1","endpoint":"<kms-instance-id>.cryptoservice.kms.aliyuncs.com","caFilePath":"/var/run/kms/instance-ca.pem"}]
```

Mount the CA from a trusted source and verify ownership, file permissions, and CA update mechanisms. Never set `ignoreSslCerts=true` or `insecure` mode to bypass production handshake errors. Nor should you confuse the KMS instance CA with the **encryption key** encrypting secrets: the CA serves **TLS endpoint authentication**.

### 7.5. Errors the Application Must Handle

- `AccessDenied`/`403`: verify RAM role, trust policy, and secret ARN/key policy; do not retry forever with invalid permissions.
- `SecretNotFound`/`404`: check region, secret name, deletion status, and version; do not fall back to another secret automatically.
- Network timeouts, 5xx, or throttling: retry **with bounds, backoff, and jitter**, avoiding request storms.
- Malformed secret JSON schema: fail closed and notify the owner; never return plaintext to clients.
- App fetched the new secret, yet DB/API auth still fails: check rotation at the **provider**, cached credentials, and stale pools/connections.

## 8. Integrating KMS with ACK: SDK, Agent, or CSI?

All three options require proper identity and authorization. Which option fits best depends on application language, hot-reload support, and whether plaintext in files/Kubernetes Secrets is acceptable:

| Approach | How Secret Reaches App | Pros | Considerations |
| --- | --- | --- | --- |
| **Java SDK + ACK RRSA** | KMS returns over TLS into Java memory | Fine-grained control over refresh/caching; avoids writing Secrets to Kubernetes API | Must design lifecycle code and proper STS credential provider. |
| **KMS Agent sidecar + RRSA** | Local HTTP from agent (agent caches secrets in memory) | Fits polyglot microservices, reduces custom SDK boilerplate | Secure local API, restrict Pod/sidecar access, monitor agent metrics. |
| **Secrets Store CSI provider** | Mounted files in Pod; optionally synced to Kubernetes Secret | Minimal code changes for legacy apps, fits file-based config | Must verify file permissions, rotation polling, Kubernetes Secret RBAC, and app reload. |
| **Inject Kubernetes Secret as ENV** | Plaintext in process environment | Easy framework integration | **ENV does not update dynamically** when source secret changes; usually requires restart/rollout. |

For ACK, the [CSI Secrets Store provider for Alibaba Cloud](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/security-and-compliance/use-csi-secrets-store-provider-alibabacloud-to-import-alibaba-cloud-kms-service-credentials) provides guidance on using **RRSA** (within supported Kubernetes cluster versions) or other authorization mechanisms. Prefer per-Pod permissions; do not grant worker nodes read access to every secret just to run a CSI provider.

**Important warning:** when mounting secrets as files, the application may still need to **reopen the file, reload configuration, refresh connection pools, or restart** before the new value takes effect. CSI rotation or Kubernetes Secret updates alone **do not cause** Java `System.getenv` or passwords already locked into a Spring DataSource to change automatically. When syncing to Kubernetes Secrets, protect **etcd encryption, RBAC, backups, audits, and namespace boundaries**.

### 8.1. What to Check Inside a Pod

```bash
# Status-only inspection commands; do not print Secret values.
kubectl -n orders get serviceaccount orders-api -o yaml
kubectl -n orders get pods -l app=orders-api -o wide
kubectl -n orders describe pod <orders-api-pod>

# Verify the deployment points to the intended ServiceAccount:
kubectl -n orders get deploy orders-api \
  -o jsonpath='{.spec.template.spec.serviceAccountName}'
```

Never run `kubectl get secret ... -o yaml` and paste it into tickets/chat: data is Base64-encoded and trivially decoded. When debugging CSI/agent issues, collect only exit statuses, resource names, filtered trace IDs, and error categories; never enable full secret-value logging.

## 9. Rotation with JDBC and Connection Pools

KMS can complete a managed rotation, yet the **Java process continues using the old username/password** if JDBC settings are read once at startup. This is especially critical with Spring Boot + HikariCP.

```mermaid
sequenceDiagram
    participant K as KMS
    participant D as RDS/PolarDB
    participant A as Java app
    participant H as HikariCP
    K->>D: Rotate credential / switch account
    K->>K: ACSCurrent -> new version
    Note over A,H: SDK cache or pool may still hold old credential
    A->>K: GetSecretValue (refresh)
    K-->>A: New username + password
    A->>H: Refresh connection acquisition strategy
    H->>D: Test new login
    D-->>H: Success
    H->>H: Drain old connections safely
```

### 9.1. Distinguish Secret Refresh from DB Pool Refresh

**`getSecretInfo(...)` returning new data does not mean all JDBC connections switch credentials.** A pool can:

- Keep connections already authenticated before rotation; connection lifetime then depends on the database.
- Continue opening new connections with the old password from initial startup config.
- Trigger authentication failures once the old account is revoked, even while a naive health check stays green on existing connections.
- Hold active in-flight transactions; abruptly closing all connections causes rollbacks and business errors.

Alibaba Cloud provides a **Secrets JDBC client** supporting RDS credentials and generic secrets in specific database JSON formats (e.g., `{"AccountName":"...","AccountPassword":"..."}`), compatible with documented connection pools/frameworks. **Do not assume every version of HikariCP is automatically refreshed by the SDK**; check the support matrix and test rotation explicitly. For pools lacking native integration, a reliable strategy is building and validating a new pool with current credentials, switching traffic to the new pool, and then **draining the old pool** within a controlled timeout.

### 9.2. Safe RDS Rotation Procedure

1. Choose **dual-account** when supported and high uptime is needed; verify both DB accounts hold required business privileges.
2. Read **both username and password** from the managed secret; never hardcode the username because dual-account alternates accounts across rotations.
3. Capture baseline metrics: active/pending connections, authentication errors, p95 SQL latency, and transaction failures.
4. Test rotation in **staging** via KMS while running a workload generating real transactions against test RDS.
5. Observe when `ACSCurrent` switches, when the application refreshes its cache, when the pool opens new connections, and any auth error counts.
6. Enable retries **only for safe, idempotent operations**. Avoid blindly retrying write transactions of unknown commit state, risking duplicate orders.
7. Confirm all replicas use the new credential, update the runbook, and enable production rotation only once tests meet SLOs.

With **single-account**, KMS resets that single account's password and there may be a brief window where new connections are rejected before the app refreshes; zero-downtime cannot be guaranteed merely by shrinking cache TTL. For **PolarDB managed secrets**, current documentation describes dual-account; do not assume single-account is available if the edition does not support it.

## 10. Generic Rotation and Overlap Windows

Generic secrets may store partner API keys, internal tokens, or self-managed DB passwords. Because KMS does not update external providers automatically, coordinate in sequence:

1. **Prepare B:** issue new credential B **at the provider**. If two concurrent keys are supported, keep A active during transition.
2. **Test B:** verify endpoint, least-privilege permissions, quotas, and the new value via integration tests without logging plaintext.
3. **Publish B:** write version v2 in KMS via console/`PutSecretValue`, pointing `ACSCurrent` to B.
4. **Refresh consumers:** refresh caches, reload files/SDKs, or perform rolling restarts according to the actual integration method.
5. **Observe:** monitor auth success rate, error rates, cache age, and consumer transition progress; do not treat "new version saved" as completion.
6. **Revoke A:** once transition is evidenced and the overlap window has elapsed, revoke key A at the provider; invalidate caches/copies of A.
7. **Audit:** record commit/ticket/version IDs, test results, and revocation timestamp.

If a provider allows only **one** active credential at a time, plan for scheduled maintenance, graceful retries, or shifting to short-lived tokens rather than promising zero downtime. For **scheduled** generic rotation, **Function Compute** can be used, but automation must update the provider, test, update KMS, and handle rollback/compensation on failure; merely creating a new KMS version on a schedule is insufficient.

## 11. Caching, Refresh, and KMS Outages

Reading KMS on every request increases latency, API call counts, and network dependency; caching too long leaves apps using revoked credentials. Secrets Manager Client supports caching/refresh, but **check configuration options for your exact SDK version**.

| Decision | Question | Illustrative Policy for Testing |
| --- | --- | --- |
| **Cache TTL / refresh** | How often does the app check for a new version? | E.g., 5–15 minutes, must be shorter than the overlap window; not a mandatory default. |
| **Startup** | KMS unreadable at startup? | Typically fail closed if no valid credential exists; avoid hardcoded fallbacks. |
| **Stale cache** | Use old cached value during transient KMS outage? | Only while provider still accepts it and security permits, with bounded TTL/grace. |
| **Retry** | Which errors are recoverable? | Retry 5xx/throttling/network with backoff/jitter; do not retry 403/404 forever. |
| **Refresh concurrency** | Many Pods refreshing simultaneously causing spikes? | Jitter, caching, and rate control to avoid thundering herds. |
| **Revocation** | When compromise is suspected, should stale cache remain valid? | No; invalidate/refresh and revoke per incident procedure. |

### 11.1. There Is No Universal Safe "Stale Secret" Rule

A temporary KMS timeout while API key A remains valid differs fundamentally from A being revoked due to compromise. A brief stale grace window can ride out a network glitch in the first case; in the second case, extended stale caching creates exposure or authentication failures. Policies must define **security criteria, deadlines, alerts, and fail-safe behavior**—never infinite caching.

Secrets in the JVM heap are still **plaintext in memory**, potentially appearing in heap/core dumps. Restrict heap dumps in production, control APM/diagnostic access, and limit retention of sensitive data. Java `String` objects are immutable, so immediate erasure of every copy cannot be guaranteed; harden process/host access and minimize holding tokens in application object caches.

### 11.2. Errors That Should Be Classified

| Error / Symptom | Possible Cause | Diagnostic Checks |
| --- | --- | --- |
| `AccessDenied` or HTTP 403 | Missing STS role/secret policy/key policy permissions, wrong RRSA trust | Actual identity, role ARN, resource ARN, region, audit logs. |
| `SecretNotFound`/404 | Wrong name/region, uncreated or deleted secret | Secret inventory and stage, namespace/env config. |
| Timeout from Pod | VPC routing, endpoint, DNS/PrivateZone, network policy, instance gateway | Connectivity from inside the Pod, KMS instance status, routes/SGs. |
| TLS handshake failure | Missing/wrong dedicated CA, certificate/hostname mismatch | Truststore, CA, endpoint, and SDK version. |
| `Rejected.Disabled` | KMS encryption key/instance disabled | Key state, subscription expiry, and audit change history. |
| DB auth error after rotation | Stale SDK cache, Hikari not refreshed, dual-account username changed | `ACSCurrent`, pool connection creation, DB users, rotation logs. |
| SDK v2 rejects ClientKey | SDK v2 uses different credential types than v1 | Use RAM/STS/OIDC/instance role matching the SDK version. |
| Rising KMS calls and costs | Creating a client per request, overly short TTL, retry storm | Cache hit/miss, QPS, error distribution, billing. |
| Secret changed but Java uses old one | Environment not reloaded, mounted file not reread, pool retains password | Integration method, refresh logic, rolling restart. |

### 11.3. Controlled Recovery Drills

In a **test environment**, simulate KMS timeouts using test network policies or mock clients; never intentionally sever production networking. Measure: startup failures, request failures, cache age, KMS latency, retry rates, and recovery time. Also test **KMS recovering after the DB password rotated during the outage**; simply reading the secret again is insufficient if new JDBC connections still use an old username.

## 12. Auditing, Security Events, and Operational Metrics

KMS integrates with **ActionTrail** for management events and certain recorded API operations, which can be delivered to **Simple Log Service (SLS)** for search or **Object Storage Service (OSS)** for audit archival. Actual event coverage depends on API/gateway/trail configuration; generate a test request and verify event coverage rather than assuming all SDK/agent reads appear in the same log.

### 12.1. Events to Monitor

- Creating, modifying policies, rotating, scheduling deletion, or deleting production secrets outside change windows.
- `GetSecretValue` calls from unexpected roles, sudden query spikes, or repeated `AccessDenied` errors.
- Failed rotation jobs, missing new versions, or failed managed account verifications.
- Disabled keys/instances, approaching subscription expiration, or throttled secret quotas / KMS QPS.
- Spikes in Hikari/DB authentication failures and partner API 401/403 responses after rotation.

### 12.2. Recommended Metrics

| Internal Metric | Goal |
| --- | --- |
| `secret_fetch_total` by result/error category | Successes, permission errors, timeouts, or missing secrets. |
| `secret_fetch_duration_seconds` | Track cache misses and KMS latency. |
| `secret_cache_age_seconds` | Detect overly stale caches or insufficient rotation overlap. |
| `secret_rotation_last_success_timestamp_seconds` | Alert on missed schedules or failed rotations. |
| `db_auth_failures_total`, Hikari active/pending/max | Measure database impact during account transitions. |
| `secret_consumer_refresh_lag_seconds` | Lag between KMS stage switch and consumers adopting the new version. |

Never put plaintext, secret tokens, full authorization headers, or high-cardinality `userId`/`requestId` values in metric labels. If correlation is needed, use access-controlled traces/logs containing operation, permitted secret identifier, and request ID—**never** log `SecretInfo`. Even secret names can be sensitive metadata and should be reviewed before exposing them in organization-wide labels.

## 13. Runbook for Suspected Secret Compromise

A suspected secret compromise is a **security incident**, not a mere config bug:

1. **Contain:** restrict permissions/access paths of the suspect credential, coordinating with SRE and security to keep services within risk limits.
2. **Identify:** locate the leak source (Git, Docker layer, CI logs, SLS, heap dump, employee workstation), secret type, permission scope, and exposure window.
3. **Revoke/rotate:** replace credentials at the source and in KMS by **secret type**; use KMS managed rotation for RDS/RAM/ECS, while generic secrets must be swapped at the provider before/after per the overlap plan.
4. **Propagate:** refresh SDK caches, mounted files, database pools, and Pods/Jobs; confirm no consumer still uses the old credential.
5. **Investigate:** review ActionTrail, DB logs, provider API logs, and VPC audits for unauthorized actions; preserve access-controlled evidence.
6. **Verify:** verify login with the new credential, `p95/p99`, error rates, queue backlogs, and security policies; confirm the old secret is invalid.
7. **Prevent:** fix the leak root cause (secret scanning in CI, Dockerfiles, RBAC, debug logging), add alerts, and schedule periodic reviews.

**Removing a secret from the latest commit is insufficient**: values may remain in Git history, image layers, caches, and logs, so the **actual credential must be revoked**. If a primary account Alibaba Cloud AccessKey leaks, prioritize high-severity incident response and audit cloud actions across the exposure window rather than merely swapping a secret name.

## 14. Costs, Data, and Infrastructure Security

KMS Secrets Manager pricing depends on **KMS instance, secret quotas, resources/gateways, retrieval volume, and regional billing policies**, with no single flat fee fitting every account. Estimate secrets per service/environment, Pod counts, refresh frequency, peak KMS QPS, audit log retention, instance HA, and renewal terms.

**Do not cut costs via infinite caching** that bypasses rotation. Nor should you create separate generic secrets per request if an application uses a single API credential: design naming/ownership and granularity to balance least privilege, quotas, and cost.

Audit every place plaintext may appear:

- Git, Terraform/ROS state, CI/CD variables, build caches, Docker image layers.
- Kubernetes Secrets, etcd backups, mounted volumes, and process environments.
- Java heap/thread/core dumps, APM agent snapshots, SLS logs, tracing attributes.
- Database drivers, connection strings, URL query parameters, and HTTP headers.
- Tickets/screenshots, Slack/IM chats, and personal laptops.

When using IaC, prefer managing secret **metadata/policies** as code while injecting values via a secure channel; if state contains plaintext, encrypt and strictly isolate state access, limiting who can download state. Never put real secrets into Terraform plan output, test fixtures, or shared dashboards.

## 15. Hands-on Labs

Perform labs only on **test KMS instances/ECS/ACK/DB resources** using **dummy credentials**. Never expose real secrets in console screenshots, terminal recordings, or Git. Before enabling billable services, check quotas, deletion procedures, and organizational policies.

### Lab A — Generic Secrets and Versioning

1. Create a test KMS instance/symmetric key in a test region; create generic secret `lab/orders/partner-api` with JSON `{"clientId":"demo","clientSecret":"dummy-A"}`.
2. Create a RAM role permitted only to call GetSecretValue on the test secret; verify other roles cannot read it.
3. Use Java SDK v2 to read the secret and validate schema **without printing the value**; make a test call to a mock partner service.
4. Store version v2 with `dummy-B` and confirm `ACSCurrent`/`ACSPrevious` stage labels shift.
5. Measure how long it takes the application/SDK cache to receive B; explain why rotating a generic secret in KMS **does not** automatically revoke A at the provider.
6. Design overlap, test, switch, and revoke A; capture non-plaintext evidence.

### Lab B — ECS RAM Role or ACK RRSA

1. Use an ECS instance RAM role or ACK RRSA in a test cluster; grant least-privilege access to `lab/orders/partner-api`.
2. Run Spring Boot with no long-lived AccessKey in the image, source code, or environment.
3. Test GetSecretValue with SDK v2, verifying metadata (version/operation) without logging `SecretInfo`.
4. In the test, temporarily revoke read permission and observe AccessDenied and alerts; confirm the app has no hardcoded fallback.
5. Restore permissions and verify retry/backoff recovers without causing a refresh storm.

### Lab C — Managed Database Rotation and HikariCP

1. Create a **test RDS instance** with two low-privilege accounts if the engine/edition supports dual-account managed secrets.
2. Have the application read the DB secret from KMS and initialize the JDBC pool, recording Hikari active/pending counts and authentication errors.
3. Run bounded SQL load; trigger **Rotate Now** in test KMS without manually altering the DB password.
4. Observe the new stage and which account/password the app uses for new connections; measure refresh/pool drain latency.
5. Compare single-account vs. dual-account disruption and choose a safe refresh mechanism.

### Lab D — Secrets Store CSI or KMS Agent

1. Choose a mechanism supported in test ACK; enable RRSA and grant dedicated permissions to the service account.
2. If using CSI, mount the dummy secret as a protected file; verify only the Pod can read it and no public file is exposed.
3. If syncing to a Kubernetes Secret, verify RBAC/etcd encryption and backup permissions.
4. If using KMS Agent, ensure only apps in the same Pod can access the local API, without exposing external Services/Ingresses.
5. Rotate the secret and compare **refreshed files** against **unchanged ENV variables** and **when the Java app receives the new value**.

### Lab E — Incident and Deletion Drill

1. Simulate dummy token A leaking into a test log—never use real secrets.
2. Write a timeline for containment, issuing B, updating `ACSCurrent`, refreshing consumers, revoking A, and verifying audits and SLOs.
3. Simulate a controlled KMS outage: observe how the app behaves while cached data is valid versus expired.
4. Audit Jobs/Pods inventory before scheduling deletion; explain recovery windows and risks of immediate deletion.
5. Clean up lab resources per policy and confirm no ongoing quota usage or unexpected charges remain.

### Acceptance Criteria

- [ ] Can distinguish secret values, encryption keys, RAM roles/STS, and metadata.
- [ ] Chooses the right generic/RAM/RDS/PolarDB/ECS secret; does not assume generic secrets rotate automatically on a schedule.
- [ ] Maintains an inventory with owner, environment, consumers, region, rotation, permissions, and retention.
- [ ] Java/ACK/ECS accesses KMS via temporary identity, without hardcoding root/long-lived AccessKeys.
- [ ] Enforces single-secret read policies with separate admin and rotation roles.
- [ ] Uses `ACSCurrent` and bounded cache refresh without logging plaintext/`SecretInfo`.
- [ ] Tests real JDBC rotation with a Hikari pool; knows when reconnection/draining/restart is needed.
- [ ] Understands differences across SDK, KMS Agent, CSI, and Kubernetes Secret ENV/files.
- [ ] Alerts exist for failed reads, stale caches, missed rotations, DB auth failures, and anomalous deletions.
- [ ] Has a revocation/incident response plan and scheduled deletion procedure.
- [ ] Zero secret values in Git, Docker images, logs, metrics, tickets, or public Terraform state.

## 16. Review Questions

1. Why does moving a DB password into KMS while hardcoding a RAM AccessKey to read KMS still fail the least-privilege principle?
2. What is the difference between a KMS encryption key and an RDS secret value? Is metadata encrypted the same way as the secret value?
3. What roles do `ACSCurrent`, `ACSPrevious`, and `ACSPending` play? Why might an old version no longer log in at the provider?
4. Why does `PutSecretValue` on a generic secret not automatically change the password on the target system?
5. How do RDS single-account and dual-account differ? Why must dual-account consumers read the new username as well?
6. Why might Spring Boot read the new password while HikariCP keeps opening connections with the old password?
7. A Pod uses CSI to sync a Kubernetes Secret into an ENV variable. When KMS rotates, does the Java process receive it immediately? What is needed?
8. When a KMS gateway uses a private CA, why should TLS verification never be disabled?
9. Why is an `up` KMS Agent status or HTTP 200 from GetSecretValue insufficient to prove RDS login succeeds?
10. When can stale cached credentials be used? When must the app fail closed?
11. Why must secret tags/names, CI logs, and Terraform state also be protected?
12. A secret is scheduled for deletion while a nightly CronJob still exists. What risk arises and which inventory step was missed?
13. If KMS times out for 5 minutes right during rotation, how do you reduce cascading failures and avoid a retry storm?
14. An AccessKey leaked in Git history: why is amending only the latest commit insufficient?
15. Why is rotating a KMS encryption key not equivalent to rotating an RDS password?

## 17. References

Cross-check documentation against your exact **SDK version, region, KMS instance, and edition**:

1. [Alibaba Cloud KMS — Secret management overview](https://www.alibabacloud.com/help/en/kms/key-management-service/user-guide/secret-management-overview) — secret types, versions/stages, and lifecycle.
2. [Alibaba Cloud KMS — Getting started with Secrets Manager](https://www.alibabacloud.com/help/en/kms/key-management-service/product-overview/getting-started-with-secrets-manager) — creating generic/RAM/database/ECS secrets.
3. [Alibaba Cloud KMS — Manage generic secrets](https://www.alibabacloud.com/help/en/kms/key-management-service/user-guide/manage-and-use-generic-secrets) — creating versions, rotation, and limits.
4. [Alibaba Cloud KMS — RDS secrets](https://www.alibabacloud.com/help/en/kms/key-management-service/user-guide/manage-and-use-apsaradb-rds-secrets) — single-account/dual-account and operating rotation.
5. [Alibaba Cloud KMS — PolarDB secrets](https://www.alibabacloud.com/help/en/kms/key-management-service/user-guide/apsaradb-polardb-secrets) — PolarDB dual-account and lifecycle.
6. [Alibaba Cloud KMS — RAM secrets](https://www.alibabacloud.com/help/en/kms/key-management-service/user-guide/manage-and-use-ram-secrets) — AccessKey management and rotation.
7. [Alibaba Cloud KMS — Credentials SDK integration](https://www.alibabacloud.com/help/en/kms/key-management-service/developer-reference/secrets-manager-sdk/) — Secrets Manager Client, Secrets JDBC client, and caching.
8. [Alibaba Cloud KMS — Secrets Manager Client](https://www.alibabacloud.com/help/en/kms/key-management-service/developer-reference/secrets-manager-client) — SDK v2, ECS role/OIDC, endpoints, and configuration.
9. [Alibaba Cloud — Secrets Manager Client Java v2 repository](https://github.com/aliyun/alibabacloud-secretsmanager-client-java-v2) — Maven and v2 package examples.
10. [Alibaba Cloud KMS — Application integration overview](https://www.alibabacloud.com/help/en/kms/key-management-service/application-access) — shared/dedicated gateways, RAM auth, and KMS Agent.
11. [Alibaba Cloud KMS — How KMS works with RAM](https://www.alibabacloud.com/help/en/kms/key-management-service/security-and-compliance/how-kms-works-with-ram) — identity/resource policies and STS.
12. [Alibaba Cloud ACK — Secrets Store CSI provider for KMS](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/security-and-compliance/use-csi-secrets-store-provider-alibabacloud-to-import-alibaba-cloud-kms-service-credentials) — mounting KMS secrets into containers.
13. [Alibaba Cloud KMS — Deploy KMS Agent in ACK](https://www.alibabacloud.com/help/en/kms/key-management-service/use-cases/deploy-kms-agent-in-ack-container-environment-to-obtain-credentials) — sidecar, local HTTP API, and RRSA.
14. [Alibaba Cloud KMS — Audit events](https://www.alibabacloud.com/help/en/kms/key-management-service/security-and-compliance/key-management-service-support-audited-event-description) — ActionTrail/SLS/OSS logs.
15. [Alibaba Cloud KMS — Purchase and enable a KMS instance](https://www.alibabacloud.com/help/en/kms/key-management-service/user-guide/purchase-and-enable-a-kms-instance) — quota, region, networking, and billing.
16. [Alibaba Cloud RAM — RAM role overview](https://www.alibabacloud.com/help/en/ram/user-guide/ram-role-overview) — STS and workload identities.
