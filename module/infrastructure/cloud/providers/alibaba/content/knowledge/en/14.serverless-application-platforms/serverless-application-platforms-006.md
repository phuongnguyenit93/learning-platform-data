# Execution Permissions and Secret Management in Functions

## 1. Context: Running Serverless Does Not Eliminate Security Needs

A store deploys **Alibaba Cloud Function Compute (FC)** to process images when customers upload them to **Object Storage Service (OSS)**, generating thumbnails and saving status to another store. Even a few dozen lines of code may need permission to read one OSS prefix, write to an output prefix, call another service's API, and use partner keys. If an AccessKey is embedded in source code or account-wide admin rights are granted to the function, any vulnerability in image parsing or a third-party library can lead to unauthorized cloud access.

Function Compute manages servers and scaling; it **does not automatically decide what your code is permitted to access**, who may call the function, or how application database passwords rotate. Serverless security needs at least two mechanisms: **identity/authorization** for cloud operations and **secret management** for sensitive values the app must use.

In the **CLOUD_PROVIDERS_ALIBABA** module, learners build and operate Alibaba Cloud applications from accounts, RAM, VPC, ECS, OSS, and databases to containers, serverless, and events—focusing on security, scaling, monitoring, and cost. This lesson in **Serverless and Application Platforms** covers **Execution Permissions and Secret Management in Functions** using examples across FC, RAM, Security Token Service (STS), KMS Secrets Manager, and Java/Spring Boot.

After this lesson, learners can:

- Distinguish **deployer**, **service-linked role**, **function execution role**, **trigger role**, **HTTP/API caller**, and **KMS key/secret policies**.
- Explain how FC uses **AssumeRole** to supply **temporary STS credentials** to code instead of embedding long-lived AccessKeys.
- Author a RAM trust policy for FC and permission policies with exact **Action/Resource** scopes following **least privilege**.
- Distinguish **environment variables**, **KMS encryption keys**, **KMS Secrets Manager**, and **dynamic vs. generic secrets**.
- Design workflows to fetch secrets via KMS, restrict `kms:GetSecretValue`/`kms:Decrypt`, cache/refresh, and rotate without downtime.
- Control function VPC/network access, HTTP trigger permissions, and event trigger permissions.
- Practice on a test account, verify **expected AccessDenied errors**, inspect logs/audits, and respond to secret-leak incidents.

> **Scope of application:** This lesson references Function Compute 3.0, RAM, KMS, and OSS guidance updated in 2026. APIs, credential delivery, network gateways, and Console UI vary across runtimes, regions, function types, SDK versions, and accounts. Examples use **hypothetical** resources, grant no production rights, and contain no real secrets.

## 2. Four Permission Layers Commonly Conflated

In FC, the question "What permissions does the function have?" cannot be answered by a single RAM policy.

| Principal | Identity / mechanism | Required permissions | Common misconception |
|---|---|---|---|
**Deployer or CI/CD** | RAM user, RAM role, federated identity | Create/edit functions, attach roles, create triggers, read configs per duty | Deploy permissions **do not imply** runtime code gets those rights |
**Function Compute service** | Service-linked role, e.g., `AliyunServiceRoleForFC` | FC infra features like logging, VPC access, async invocation | Not a business permission policy for application code |
**Function execution role** | RAM role attached at **Function Role** | APIs that **function code** calls (OSS, KMS, Tablestore) | Not the identity of the user sending an HTTP request |
**Event trigger / caller source** | Trigger-level role and event source permissions | OSS/EventBridge/API Gateway invoking the function per trigger type | Trigger role does not replace execution role |
**HTTP/API caller** | HTTP trigger auth/JWT/signature or RAM identity | Rights to call the endpoint and business operations | Being able to invoke the function does not imply permission to read any secret |
**KMS key/secret policy** | Identity-based policy and key/secret resource policy | Read a specific secret or use a specific key | Having FC RAM rights does not automatically grant KMS access |

### 2.1. Permission Boundary Diagram

```mermaid
flowchart TB
    DEV["Deployer / CI-CD"]
    DEPLOY["RAM: manage FC & attach role"]
    FC["Function Compute"]
    SLR["FC Service-linked role"]
    TRIGGER["OSS upload / EventBridge / HTTP caller"]
    TR["Trigger role/permissions + HTTP auth"]
    ROLE["Function execution role"]
    STS["Temporary STS credentials"]
    CODE["Function code / Java or Python runtime"]
    KMS["KMS Secrets Manager"]
    OSS["OSS bucket/prefix"]
    DEV --> DEPLOY --> FC
    SLR -. "Supported FC infra actions" .-> FC
    TRIGGER --> TR --> FC
    FC -->|"AssumeRole when configured"| ROLE
    ROLE --> STS --> CODE
    CODE -->|"kms:GetSecretValue"| KMS
    CODE -->|"oss:GetObject / PutObject"| OSS
```

**Bad example:** an administrator grants `AliyunOSSFullAccess` to an execution role just to read one image and write a thumbnail. If the code is exploited, an attacker gains access across many buckets rather than only relevant data. Similarly, granting `kms:*` across all secrets/keys expands the attack surface needlessly.

### 2.2. Function Management Permissions Differ from Execution Permissions

A release pipeline may need:

- Permissions to create/update function configuration, publish versions, or update aliases.
- Permission to attach/select allowed RAM roles (e.g., `ram:PassRole` where required).
- Permissions to register triggers or configure logging as needed.

However, the pipeline **should not by default** read production secret values or decrypt across the whole account. Conversely, the execution role **does not need** rights to modify live function code/configs, create roles, or alter its own RAM policies.

This distinction supports **separation of duties**: the app publisher, security administrator, and running service may be three distinct principals. Anyone permitted to edit live function code while attaching broader roles can escalate impact; enforce code review and `PassRole` constraints.

## 3. How Does a Function Execution Role Work?

When a **Function Role** is configured, Alibaba Cloud Function Compute calls **STS AssumeRole** to obtain **temporary** AccessKey ID, AccessKey Secret, and SecurityToken scoped to that role's policy. The runtime receives those credentials via context, headers, or environment variables depending on runtime/version, and uses them to sign requests to OSS, KMS, or other APIs.

```mermaid
sequenceDiagram
    autonumber
    participant T as HTTP/OSS Trigger
    participant FC as Function Compute
    participant RAM as RAM/STS
    participant CODE as Function Runtime
    participant KMS as KMS Secrets Manager
    participant OSS as OSS
    T->>FC: Invoke event/HTTP
    FC->>RAM: AssumeRole(execution role)
    RAM-->>FC: STS access key + secret + security token
    FC->>CODE: Invocation + temporary credentials
    CODE->>KMS: GetSecretValue signed by STS
    KMS-->>CODE: Permitted secret
    CODE->>OSS: GetObject/PutObject signed by STS
    OSS-->>CODE: Response per RAM/bucket policy
    CODE-->>FC: Business result, containing no secret
```

**Three kinds of values to keep distinct:**

| Value | Source | Purpose | Management |
|---|---|---|---|
**STS** `AccessKeyId` + `AccessKeySecret` + `SecurityToken` | STS via function execution role | Sign Alibaba Cloud APIs | Temporary credentials; narrow scope and never log |
**Business secrets**: DB passwords, partner API tokens, webhook signing keys | KMS Secrets Manager or approved secret store | Authenticate to DBs/partners or sign business payloads | Versioning, rotation, caching, access policies |
**KMS encryption key** | KMS | Encrypt/decrypt secrets or data | Key policies, independent key lifecycle/rotation |

For current FC, the `Use a function role to access other cloud services` doc notes STS credentials injected for an invocation have a **fixed 36-hour validity**, while max single-invocation execution timeout is **24 hours**. This is **per 2026 FC docs** and must not be assumed for STS tokens on ECS, ACK, or self-called `AssumeRole`. If reusing clients across invocations in warm containers, verify how credentials are supplied/refreshed by the runtime and never store them permanently.

## 4. Trust Policy and Permission Policy: Two Different Questions

**Trust policy:** "Who is allowed to assume this role?" For Function Compute, the service principal is typically `fc.aliyuncs.com`.

```json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Service": ["fc.aliyuncs.com"]
      },
      "Action": "sts:AssumeRole"
    }
  ]
}
```

This trust policy applies to a **role trusted by Function Compute**; it does not grant access to read OSS, KMS, or RDS. Do not substitute `ecs.aliyuncs.com` if FC assumes the role. Create the role in RAM Console with **Principal Type: Cloud Service**, select **Function Compute/FC**, and verify the trust document.

**Permission policy:** "Which APIs may the role call, on which resources?" Example for a function that only reads input images, writes thumbnails, and fetches one specific secret:

```json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["oss:GetObject"],
      "Resource": [
        "acs:oss:*:*:shop-media-test/incoming/*"
      ]
    },
    {
      "Effect": "Allow",
      "Action": ["oss:PutObject"],
      "Resource": [
        "acs:oss:*:*:shop-media-test/thumbnails/*"
      ]
    },
    {
      "Effect": "Allow",
      "Action": "kms:GetSecretValue",
      "Resource": "acs:kms:<REGION_ID>:<ACCOUNT_ID>:secret/shop/partner-api-test"
    },
    {
      "Effect": "Allow",
      "Action": "kms:Decrypt",
      "Resource": "acs:kms:<REGION_ID>:<ACCOUNT_ID>:key/<KMS_KEY_ID>"
    }
  ]
}
```

**This is an illustrative policy, not copy-paste production ready:** replace `<REGION_ID>`, `<ACCOUNT_ID>`, `<KMS_KEY_ID>`, and test buckets/prefixes; verify Resource ARN syntax, actual SDK APIs called, key/secret policies, and KMS conditions. `kms:Decrypt` is needed when secrets use a customer-managed key (CMK) per KMS docs; outside that case, never grant `kms:Decrypt` on `*`.

This policy **does not** grant rights to delete objects, create buckets, list the account, read other secrets, modify secrets, create roles, or alter IAM. If the app needs to check file existence, verify the exact request/permission required rather than granting `oss:*`.

### 4.1. Resource-Scoped Least Privilege

| Need | Action to evaluate | Resource scope | Avoid |
|---|---|---|---|
Read OSS images | `oss:GetObject` | Single input bucket/prefix | Account-wide `AliyunOSSFullAccess` |
Write thumbnails | `oss:PutObject` | Output prefix distinct from input | Bucket-wide delete/ACL update rights |
Read one secret | `kms:GetSecretValue` | Specific secret ARN | `kms:GetSecretValue` on `*` |
Use secret encryption key | `kms:Decrypt` if conditions require | Specific key ARN | `kms:*` across all keys |
Write Function logs | Configured SLS/service-linked role or supported role | Permitted Project/Logstore | Unlimited SLS admin rights |
Read RDS over private IP | DB account/privileges + VPC network | Specific DB/schema and security group | Attaching unnecessary RAM `AdministratorAccess` |

**RAM API authorization and database accounts are separate layers.** Entering a VPC with a RAM policy does not log the function into MySQL. You still need a DB user/password or supported DB auth method and `SELECT/INSERT/UPDATE` grants on exact tables.

## 5. Service-Linked Role vs. Function Role

Alibaba Cloud FC provides a **service-linked role** so infrastructure features work (e.g., logging, VPC access, asynchronous invocation). A function can also have its own **Function Role** granting permissions to user code. Current FC docs note FC uses the service-linked role by default for certain capabilities; if code accesses other services or needs scoped permissions, configure a function role.

Always verify:

1. **Service-linked role** is service-managed and does not replace business code permission policies.
2. **Function Role** is the role FC assumes to supply temporary credentials to code.
3. **Trigger-level role** may be attached by OSS/EventBridge to **invoke** FC, without granting the function permission to read all of OSS.
4. **Deployment role** belongs to the person/CI calling FC admin APIs, and should not be reused as an execution role for convenience.

Never delete the service-linked role while VPC/logging/async features still depend on it. If role changes trigger `AccessDenied`, check which role actually failed rather than loosening every policy at once.

## 6. Environment Variables: Encrypted at Rest, Not a Secret Manager

Function Compute supports setting environment variables per function. Per FC docs updated **2026-04-15**:

- Values on create/update are **encrypted at rest with AES-256**, decrypted, and injected into the process environment at instance initialization.
- Total size of environment variables is capped at **4 KB**.
- Variable names start with a letter and may contain letters/digits/underscores; the **`FC_*`** prefix is reserved.
- FC injects system variables like `FC_FUNCTION_NAME`, `FC_REGION`, and variables holding temporary credentials.
- Environment variables can vary by **function version**; editing `LATEST` does not automatically alter published versions.

Example **recommended** for non-sensitive configuration:

```json
{
  "OUTPUT_BUCKET": "shop-media-test",
  "OSS_ENDPOINT": "https://oss-cn-hangzhou-internal.aliyuncs.com",
  "KMS_SECRET_NAME": "shop/partner-api-test",
  "APP_ENVIRONMENT": "test",
  "THUMBNAIL_WIDTH": "320"
}
```

Here `KMS_SECRET_NAME` is a **reference**, not the secret value. The endpoint merely illustrates China (Hangzhou); real functions and buckets must pick matching endpoints/regions and verify connectivity.

Example **not** to store in plaintext config/source/IaC:

```yaml
# ANTI-PATTERN — DO NOT deploy:
EnvironmentVariables:
  DATABASE_PASSWORD: "a-production-password"
  PARTNER_API_TOKEN: "a-real-long-lived-token"
  ALIBABA_CLOUD_ACCESS_KEY_SECRET: "real-secret-key"
```

Although FC encrypts environment variables at rest, **the runtime process sees plaintext**, users with config-read/edit access pose exposure risks, and debug logs/crash dumps can leak values. While FC docs mention env vars for sensitive data in certain workflows, high-security designs should prefer **KMS Secrets Manager** for versioning, rotation, and minimizing plaintext copies in environments.

### 6.1. Credential System Variables Are Not for User Keys

FC may supply `ALIBABA_CLOUD_ACCESS_KEY_ID`, `ALIBABA_CLOUD_ACCESS_KEY_SECRET`, and `ALIBABA_CLOUD_SECURITY_TOKEN` carrying **temporary execution credentials**. This is **not** a place to manually paste long-lived RAM user AccessKeys. Code/SDKs should obtain credentials from context or a supported provider chain; never dump all of `os.environ` or `System.getenv()` when debugging.

## 7. Reference Design: Function Compute + RAM + KMS + OSS

```mermaid
flowchart LR
    UP["Client uploads image"]
    INPUT["OSS incoming prefix"]
    T["OSS event trigger<br/>Role invokes FC"]
    FC["Function Compute image-worker"]
    RAM["Execution role: scoped to OSS prefix & secret"]
    KMS["KMS Secrets Manager<br/>shop/partner-api-test"]
    OUT["OSS thumbnails prefix"]
    SLS["Redacted SLS logs/metrics"]
    UP --> INPUT --> T --> FC
    RAM -. "STS authorization" .-> FC
    FC -->|"GetSecretValue if needed"| KMS
    FC -->|"GetObject source"| INPUT
    FC -->|"PutObject output"| OUT
    FC -->|"request-id and status"| SLS
```

Secure flow:

1. Clients upload objects to `incoming/` via policy or controlled signed uploads.
2. Event source sends notification using an invoke-authorized trigger; **never** use the trigger role to sign OSS/KMS calls in code.
3. FC launches the function with a least-privilege execution role and temporary STS.
4. Runtime reads the secret name from env (not the password) and calls KMS only if needed.
5. Code reads only permitted objects and writes thumbnails to a separate prefix; validates incoming object keys/events before use.
6. Logs record only request ID, processed/anonymized object key per policy, outcome, and latency—never tokens or secrets.
7. When secrets rotate, SDK/cache refreshes by version/TTL without redeploying code purely to change a password when supported.

## 8. KMS Secrets Manager: Secrets, Keys, Versions, and Stages

**Key Management Service (KMS)** provides more than encryption keys. **Secrets Manager** inside KMS manages **secret values** such as database passwords, partner API keys, OAuth client secrets, or webhook signing keys. Secrets are encrypted at rest with a KMS key, carrying a name/ARN, metadata, and **versions**. Runtimes fetch needed secrets via API/SDK with zero plaintext in images or source repos.

| Component | Example | Purpose |
|---|---|---|
Secret name | `shop/partner-api-test` | Logical identifier for apps to look up the secret |
Secret ARN | `acs:kms:<REGION>:<ACCOUNT>:secret/shop/partner-api-test` | Resource-level authorization |
Encryption key ID | `<KMS_KEY_ID>` | Key protecting the secret value |
Secret version ID | `v1`, `v2` | Tracks each value update |
`ACSCurrent` | Stage label on active version | Default version returned by `GetSecretValue` |
`ACSPrevious` | Stage for prior version | Used in certain rollback/dual-key patterns |
`ACSPending` | Stage during rotation | Supports rotation workflows per secret type |
Secret value | Sensitive password/token | **Never log, never return in APIs** |
Metadata | Name/type/tags/key/stages | **Not all metadata is encrypted by KMS** |

**Stage labels are pointers to versions**, not duplicate copies of secrets. When a new version becomes `ACSCurrent`, the prior version takes `ACSPrevious` per KMS management rules. Default `GetSecretValue` calls retrieve the new value without changing the secret name in app config.

### 8.1. Generic, Database, RAM, and ECS Secrets

| Secret type | Example | Rotation mechanism |
|---|---|---|
**Generic secret** | Third-party API token, webhook signing key | No built-in periodic auto-rotation; requires FC/CloudFlow workflow or custom tooling |
**Database secret** | ApsaraDB RDS access account | Managed/auto-rotation per supported secret type and mode |
**RAM secret** | Legacy RAM user AccessKey if still required | KMS rotation supported; prefer migrating to roles/STS |
**ECS secret** | Supported ECS-targeted secrets | Rotation matching secret type and environment |

Alibaba Cloud describes **dynamic rotation** for RAM, database, and ECS secrets in supported modes; zero-downtime transitions often require using the **Secrets SDK** with refresh handling. Never assume turning on rotation makes every DB client in every language swap connection pools automatically without code support.

### 8.2. Avoid Sensitive Data in Secret Metadata

KMS encrypts the **secret value**, while docs note **secret names, tags, and version labels** are metadata and not necessarily encrypted. Naming a secret `prod/customer-123456789-ssn` or putting passwords in tags is bad design. Use non-PII names like `commerce/payments/partner-token-prod` and enforce access at the ARN level.

## 9. Secret Read Permissions: `kms:GetSecretValue` and `kms:Decrypt`

A function that **reads** secrets has no reason to update, delete, or rotate them. Minimum permissions are `kms:GetSecretValue` on the **exact secret ARN**; for secrets encrypted with a **customer-managed key (CMK)**, the caller also needs `kms:Decrypt` on that key per KMS docs.

Scoped policy example:

```json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["kms:GetSecretValue"],
      "Resource": [
        "acs:kms:<REGION_ID>:<ACCOUNT_ID>:secret/shop/partner-api-test"
      ]
    },
    {
      "Effect": "Allow",
      "Action": ["kms:Decrypt"],
      "Resource": [
        "acs:kms:<REGION_ID>:<ACCOUNT_ID>:key/<KMS_KEY_ID>"
      ]
    }
  ]
}
```

**Do not** blindly copy `kms:Decrypt` into every policy if the secret does not use a customer-managed key. In some environments, **KMS key policies, secret policies**, or account/cross-account boundaries can also block access even when the role policy says `Allow`. Keys and secrets may need to reside in the same KMS instance depending on type and gateway. Verify exact resources/conditions against KMS docs.

### 9.1. Why Avoid `kms:*` on `*`?

`kms:*` can allow modifying policies, reading/writing other secrets, creating or deleting keys, and managing key lifecycles within policy scope. Running a function with those rights turns a single HTTP handler vulnerability, compromised dependency, or careless log statement from **one API token** into **many secrets across the account**.

Instead:

- One role for **image-worker**, reading just one secret if truly needed.
- A separate role for **rotate-secret**, with tightly scoped `PutSecretValue`/rotation permissions.
- An IaC deploy principal **without `GetSecretValue` on production** if it only references secret names/ARNs.
- Add resource policies only for explicit cross-account cases, controlling principals/trust and auditing.

### 9.2. Key Management Permissions Differ from Key Usage Permissions

A role holding `kms:Decrypt` on a key should not hold `kms:ScheduleKeyDeletion` or key-policy edit permissions. Accidental deletion or misconfiguration of a secret-protecting key can cause **permanent loss of decryption capability**. Separating key custodians, secret managers, and read-only apps is fundamental.

## 10. Function Networking: RAM Policies Do Not Replace VPC Access

FC is a serverless runtime with configurable network paths. Per FC guidance updated **2026-10-15**, functions can reach public networks by default but have no automatic route to private resources in your VPC. To reach a private RDS IP, NAS, or internal ECS, configure **Allow VPC Access**, VPC, vSwitches, and security groups, subject to region/zone/quota rules.

| Network setting | Reachability | When to use |
|---|---|---|
Public access **Yes**, VPC **No** | Public network and supported FC internal paths; no custom VPC access | Public endpoints/SaaS without private RDS |
| Public **No**, VPC **Yes** | VPC access; Internet depends on VPC routing/NAT if configured | Private DB access, egress restricted by routes |
| Public **Yes**, VPC **Yes** | Public network via FC plus organization VPC | Workloads needing both partner APIs and private DB |
| Public **No**, VPC **No** | Restricted outside both paths; internal FC paths per feature | Functions needing no external outbound APIs |

**Never interpret "Public No + VPC Yes" as guaranteed zero Internet:** if the VPC has a NAT Gateway/Internet route, egress can still leave the VPC. Inspect security groups, NAT, route tables, private endpoints, DNS, and real requirements. FC also warns enabling VPC can **increase cold start latency**.

### 10.1. KMS Endpoints and Gateway Types

KMS can be reached via a **shared gateway** or **dedicated gateway** depending on plan and deployment. Dedicated gateways typically look like:

```text
<KMS_INSTANCE_ID>.cryptoservice.kms.aliyuncs.com
```

Ensure the function has network paths/routes/DNS/CA certificates to reach the configured gateway. A function that accesses OSS fine yet times out on `GetSecretValue` likely has a **KMS gateway network issue**, not a missing RAM policy. Conversely, an HTTP 403/AccessDenied from KMS over a working HTTPS link usually points to identity/policy/secret/key permissions.

### 10.2. Separating Networking and Authorization

A workload can simultaneously:

- Hold a **RAM role** with `kms:GetSecretValue` on the right secret.
- Fail to reach the KMS endpoint due to network/CA/DNS.
- Have VPC access to RDS port 3306.
- Still be rejected by the database due to wrong user/password or database grants.

These are **three independent failure layers**. Never open `0.0.0.0/0` on all ports, disable certificate checks, or grant RAM admin to "fix" connectivity.

## 11. Using Execution Credentials in Python Function Compute

The example below uses the **Python built-in runtime** with the `oss2` library packaged for the function. The SDK takes STS credentials injected by FC in `context.credentials`. The code **contains no long-lived AccessKey** and **constrains object keys** to prevent user-controlled arbitrary path writes.

```python
import json
import os
import re
import oss2

def handler(event, context):
    request = json.loads(event)
    doc_id = request.get("document_id", "")

    # Input validation: short alphanumeric/hyphen file ID only.
    if not isinstance(doc_id, str) or not re.fullmatch(r"[a-zA-Z0-9-]{1,64}", doc_id):
        raise ValueError("invalid document_id")

    # These values are CONFIG, not secrets.
    bucket_name = os.environ["OUTPUT_BUCKET"]
    oss_endpoint = os.environ["OSS_ENDPOINT"]

    # Temporary STS credentials injected into context by FC.
    creds = context.credentials
    auth = oss2.StsAuth(
        creds.access_key_id,
        creds.access_key_secret,
        creds.security_token
    )
    bucket = oss2.Bucket(auth, oss_endpoint, bucket_name)

    # Force writing into the prefix permitted for this role.
    object_key = "thumbnails/" + doc_id + ".json"
    payload = json.dumps({
        "document_id": doc_id,
        "status": "ready"
    }, separators=(",", ":")).encode("utf-8")
    bucket.put_object(object_key, payload)

    # Never log creds, secret payloads, full env, or KMS responses.
    return json.dumps({"ok": True, "object_key": object_key})
```

This example only shows **how to consume execution credentials** and OSS permissions; it neither resizes images nor calls KMS. Production code must authenticate event sources, handle replay/idempotency, bound payloads, check object size/type, and enforce bucket policies. With OSS event triggers, **do not blindly trust** keys/buckets in events if the role has broader permissions than required.

**Input trust boundary:** `context.credentials` only represents the **function execution role**. It does not prove the event sender is a customer authorized to access an object. Application-level user authorization must still be checked separately.

### 11.1. Why Never Hardcode Keys in Functions?

```python
# ANTI-PATTERN: NEVER put real secrets in source code.
# auth = oss2.Auth("LTAI_REAL_ACCESS_KEY_ID", "REAL_ACCESS_KEY_SECRET")
```

Long-lived RAM user AccessKeys persist for long periods and easily leak through code reviews, build artifacts, logs, and Git history. With STS execution roles, lifetimes and permission scopes are governed in RAM. Yet STS tokens are still **secrets**—never print them to logs or send them in requests to attacker-controlled URLs.

## 12. Java Function Compute: Context, STS, and Spring Boot Integration

Alibaba Cloud's Java runtime supplies `com.aliyun.fc.runtime.Context`. `getExecutionCredentials()` returns temporary STS credentials; `getRequestId()` aids correlation without exposing keys. This fits Java handlers running directly on FC.

### 12.1. Java Handler Example Using OSS STS

```java
package example;

import com.aliyun.fc.runtime.Context;
import com.aliyun.fc.runtime.Credentials;
import com.aliyun.fc.runtime.StreamRequestHandler;
import com.aliyun.oss.OSS;
import com.aliyun.oss.OSSClientBuilder;

import java.io.InputStream;
import java.io.OutputStream;
import java.io.IOException;
import java.io.ByteArrayInputStream;
import java.nio.charset.StandardCharsets;

public class WriteStatus implements StreamRequestHandler {
    @Override
    public void handleRequest(
            InputStream input, OutputStream output, Context context) throws IOException {

        String bucketName = System.getenv("OUTPUT_BUCKET");
        String endpoint = System.getenv("OSS_ENDPOINT");

        // Temporary credentials from FC; NEVER log Credentials.
        Credentials credentials = context.getExecutionCredentials();
        OSS oss = new OSSClientBuilder().build(
            endpoint,
            credentials.getAccessKeyId(),
            credentials.getAccessKeySecret(),
            credentials.getSecurityToken()
        );

        try {
            byte[] content = "{\"status\":\"ok\"}".getBytes(StandardCharsets.UTF_8);
            oss.putObject(
                bucketName,
                "thumbnails/lab-status.json",
                new ByteArrayInputStream(content)
            );
            byte[] body = "{\"ok\":true}".getBytes(StandardCharsets.UTF_8);
            output.write(body);
        } finally {
            oss.shutdown();
        }
    }
}
```

This code follows the interfaces and OSS SDK patterns in **September 2026** FC Java docs. It is a **lab handler** writing a fixed key with no business secrets, no AccessKeys, and no dependence on caller body input. In production, lock down OSS SDK/FC runtime dependency versions, handle API exceptions properly, and reuse clients cleanly across lifecycle boundaries instead of recreating them every invocation.

### 12.2. Spring Boot on Custom Container/Web Function

When packaging Spring Boot as a **Custom Container** on FC:

- HTTP lifecycles and entrypoints differ from built-in `StreamRequestHandler`; do not paste Java handlers straight into an MVC Controller.
- Temporary FC credentials may be delivered via **system environment variables** or internal FC runtime headers depending on runtime and image; check version documentation before using.
- Never forward `x-fc-access-key-id`, `x-fc-access-key-secret`, or `x-fc-security-token` headers into API responses, traces, or downstream proxies.
- SDKs/providers must support STS with `SecurityToken`; supplying only AccessKey ID/Secret causes signature/auth errors.
- If Spring Boot serves multiple requests in one warm instance, design safe credential refresh/providers rather than caching one STS session forever.
- KMS secrets can be fetched on startup or with a TTL; account for cold starts, concurrency, dependency availability, and rotation.

Each runtime flavor injects context differently. For example, Custom Runtime docs mention `x-fc-access-key-id`/`x-fc-security-token`, while noting certain Debian 11 runtimes **do not support `x-fc-security-token` in headers** and instruct reading environment variables instead. **Never pick a mechanism from the generic label "custom runtime"**—verify the exact image and FC version.

## 13. Fetching Secrets in Apps Without Leaking Plaintext

Best practice follows **fetch on demand or controlled caching**:

```mermaid
sequenceDiagram
    autonumber
    participant APP as Function code / SDK
    participant ROLE as FC temporary STS credentials
    participant KMS as KMS Secrets Manager
    participant EXT as Partner API / Database
    APP->>ROLE: Obtain credentials via runtime/provider
    APP->>KMS: GetSecretValue(shop/partner-api-test), STS-signed
    KMS->>KMS: Verify RAM + secret/key policy; decrypt
    KMS-->>APP: ACSCurrent secret value over HTTPS
    APP->>APP: Hold only in protected memory/cache
    APP->>EXT: Use secret for business authentication
    EXT-->>APP: Result
```

### 13.1. Use Supported SDKs Instead of Hand-Rolling HTTP Signing

Alibaba Cloud **Secrets Manager Client SDK 2.0** (per docs dated 2026-09-21) provides built-in caching, refresh, and retries. It supports Java, Python, Go, and Node.js across published versions; Java requires at least Java 8. Java Maven dependency snippet:

```xml
<!-- Pick an actual stable release per SDK 2.0 docs; do not use x.x.x when building. -->
<dependency>
    <groupId>com.aliyun</groupId>
    <artifactId>alibabacloud-secretsmanager-client-v2</artifactId>
    <version>x.x.x</version>
</dependency>
```

This is a **dependency template** from the docs, not a directly resolvable version. Use a verified release and a provider capable of reading **FC temporary credentials** or the runtime's default credential chain. An SDK supporting credential providers does not guarantee every version auto-detects roles inside every FC custom runtime; test in the target environment.

If an SDK does not natively support a specific FC runtime's credential injection, build a secure **credentials provider adapter** over context/STS with refresh—never revert to long-lived RAM user AccessKeys just to make a demo compile.

### 13.2. Java Pseudocode Keeping Secrets Out of Logs

```java
// PSEUDOCODE: replace with exact KMS/Secrets Manager Client V2 interfaces.
String secretName = System.getenv("KMS_SECRET_NAME");
CredentialProvider temporaryCredentials = fcRuntimeCredentialsProvider();
SecretClient secrets = secretClientFactory.create(temporaryCredentials);

SecretValue secret = secrets.getCurrent(secretName); // ACSCurrent
try {
    String partnerToken = secret.asText();
    partnerApi.callWithToken(partnerToken);           // Never print token.
    metrics.increment("partner_api.success");
} finally {
    secret.closeOrClearIfSupported();                 // Optional API to shorten plaintext lifetime.
}
```

This pseudocode **will not compile directly**, as client classes and memory clearing depend on the exact SDK. Its purpose is clarifying boundaries: env holds only the **secret name**, the role grants read access, the SDK keeps values briefly in memory, and business logic uses the token while **logs/responses/metrics never include it**.

### 13.3. Should Every Invocation Fetch Secrets?

Avoid calling `GetSecretValue` on **every single request** for rarely changing secrets, as it adds latency/cold-start overhead, KMS API QPS, cost, and coupled failure risk. Use caching with an appropriate TTL, jitter, and background refresh if supported by the runtime. Yet **never cache infinitely**: once rotation happens or a secret is revoked, long-lived warm containers would keep using stale values.

TTL length reflects risk: daily-rotated partner tokens may refresh every few minutes, whereas static test secrets can last longer. For managed dynamic secrets, follow their TTLs and dedicated SDKs rather than guessing expiry from secret names.

## 14. Secret Rotation: Swapping Values Without Breaking Functions

**Rotation** is more than "creating v2 in KMS." A complete rollout prepares the new credential on the target system, promotes the KMS stage to the new version, lets functions refresh, monitors errors, and **revokes the old credential** after an overlap window.

### 14.1. Generic Secrets Do Not Auto-Rotate Periodically by Default

Per **KMS Manage generic secrets** docs updated 2026-09-15, generic secrets can be updated via `PutSecretValue` or the console. **KMS does not include built-in periodic auto-rotation directly for generic secrets**; automation can be built with **Function Compute + CloudFlow** or custom tooling.

By contrast, RAM/RDS/ECS dynamic secrets support built-in rotation modes. For database credential rotation, prefer managed KMS/DB capabilities where applicable rather than writing a function holding broad DBA/admin privileges.

### 14.2. Phased Generic Secret Rotation Workflow

Suppose `shop/partner-api-test` stores a third-party API token. To rotate safely:

1. **Inventory:** secret ARN, owner, reader roles, function versions/aliases reading it, cache TTL, target service, and dual-token overlap window.
2. **Issue new token at partner:** keep the old token active if overlap is supported. Never paste the new token into tickets or chat messages.
3. **PutSecretValue:** store v2 in KMS; confirm stage `ACSCurrent` points to the new version per supported workflow.
4. **Refresh consumers:** invalidate or wait for TTL; run a canary test under the role, confirming partner API calls succeed without logging plaintext.
5. **Observe:** 401/403 auth errors from partner, KMS `GetSecretValue` failures, cache refresh failures, QPS/latency.
6. **Full rollout:** ensure warm containers picked up the new token before cutting off the old one, or use dual-token verification for webhook keys.
7. **Revoke old token at partner** once zero consumers still use it; update runbooks and audit records.
8. **Controlled rollback:** if v2 fails, keep the ability to revert temporarily, coordinated with target token state; flipping a stage label in KMS will not resurrect an already-revoked partner token.

```mermaid
flowchart TD
    A["Token v1 active"]
    B["Issue token v2 at target system"]
    C["KMS stores secret version v2, ACSCurrent"]
    D["Canary function refreshes v2"]
    E{"API and metrics healthy?"}
    F["Roll out across function consumers"]
    G["Revoke token v1, close overlap"]
    R["Fix v2 / coordinated target rollback"]
    A --> B --> C --> D --> E
    E -- "Yes" --> F --> G
    E -- "No" --> R --> B
```

### 14.3. Stage Labels Are Not Credential Expiry

`ACSCurrent` is merely a KMS stage pointer and does not guarantee the partner still accepts that token. Likewise, `ACSPrevious` does not guarantee rollback works if the credential was revoked or a DB password was already changed. Applications must separate **secret version** from **actual credential validity**.

### 14.4. Serverless-Specific Rotation Challenges

Function Compute has **cold starts, warm container reuse, and concurrency**. An instance created before rotation may hold v1 in memory while a fresh instance fetches v2. If the target accepts only a single active password, the overlap window can cause partial failures.

Mitigations:

- Use secret/DB modes supporting **dual-account/dual-token rotation** where available.
- Keep cache TTLs short enough for security goals with jittered refresh retries.
- Canary across versions/aliases with auditing instead of assuming all instances refresh simultaneously.
- On auth failure caused by an older secret, perform a **controlled single refresh**—never retry infinitely or log the secret.
- Cut over/revoke the old credential only after consumers have switched; monitor KMS and target APIs.

## 15. Function Invocation Permissions: HTTP Triggers vs. Event Triggers

Execution roles govern **what code can access**; trigger authorization governs **who or what service may run the function**. A function whose RAM role reads highly sensitive secrets can still be abused if its HTTP trigger is open to unauthenticated callers or its event trigger processes untrusted input.

### 15.1. HTTP Triggers

Function Compute supports multiple HTTP trigger auth modes depending on version/UI:

- **No Authentication:** anyone with the endpoint URL can send requests unless blocked at another layer.
- **Signature Authentication:** callers must sign requests per FC rules.
- **JWT Authentication:** gateway/trigger validates JWTs per configuration.
- **Bearer/Basic or other version-supported modes:** verify setup against current docs.

**Never treat an "unguessable URL" as authentication.** If an HTTP trigger must be public-facing, enforce explicit authentication/authorization at the gateway or inside code, plus rate limiting and validation. A user permitted to invoke a function **must not automatically** be able to make it read arbitrary KMS secrets or OSS objects.

| Use case | Controls to apply |
|---|---|
Public thumbnail API | Customer auth, rate limits, file/type restrictions, minimal role |
Partner webhook receiver | Verify webhook signature/token, replay protection, keep key in KMS |
Internal admin operation | Signature/JWT/VPC access or gateway auth per design |
Backend SDK invocation | Scoped RAM policy + caller identity |
Console test function | Restricted to principals with test/invoke rights; avoid daily account-owner use |

**Note:** Enabling "Disable Internet URL" on an HTTP trigger blocks the default public function URL, yet **does not automatically disable custom domains and other routes**; consult FC/Ingress/gateway docs. Defense in depth is vital whenever code can read secrets.

### 15.2. OSS Event Triggers Have Their Own Role

Per FC documentation updated **2026-09-18**, OSS triggers use a **trigger-level RAM role** allowing OSS to deliver events to FC; for instance, system policy `AliyunOSSEventNotificationRolePolicy` grants the event source permission to invoke FC via integration.

```mermaid
flowchart LR
    OSS["OSS incoming/*"]
    EVENT["OSS ObjectCreated event"]
    TR["Trigger-level RAM role"]
    FC["Function Compute"]
    ROLE["Function execution role"]
    KMS["KMS / OSS API"]
    OSS --> EVENT --> TR -->|"Invoke"| FC
    FC --> ROLE -->|"STS permission"| KMS
```

These two roles serve **two distinct actions**. If the event source is denied invocation, adding `oss:GetObject` to the execution role will **not** fix trigger invoke permissions. Conversely, if invoked code cannot read the image, widening the trigger role will **not** give code the right permissions.

### 15.3. Preventing Infinite Self-Triggering Event Loops

If a function listens for `ObjectCreated` on `incoming/` and writes thumbnails back into the **same unfiltered bucket/prefix**, outputs re-trigger the function indefinitely, inflating costs and latency.

Design:

```text
OSS bucket: shop-media-test
  incoming/<id>.jpg     -> trigger: oss:ObjectCreated (input)
  thumbnails/<id>.webp  -> DOES NOT match input trigger
```

Set explicit prefixes/suffixes and event types. FC docs stress **prefixes must not start with `/`**; a prefix like `/incoming` may never match anything. Also check multipart/post/put upload events and duplicate deliveries for **idempotency**.

### 15.4. Event Bodies Are Also Untrusted Data

Cloud service events still carry user-supplied filenames, metadata, or content. Applications must validate:

- Bucket/key against allowlists; event region and account match expected sources.
- Object size/MIME/magic bytes, bounding image-processing resource usage.
- Never pass object keys directly into shell commands or local file paths.
- If fetching URLs from object metadata, block SSRF/private endpoints.
- Enforce idempotency keys per event/version/object to stop duplicate side effects on retry.

## 16. Least Privilege Across Configuration and Deployment Lifecycles

A common security lapse is getting tests green with broad permissions and leaving those policies in production. Treat permissions as a **reviewable contract**, just like APIs and data schemas.

### 16.1. Identity Matrix by Environment

| Environment | Function role | OSS permissions | KMS secret | Deployer |
|---|---|---|---|---|
Dev | `fc-image-worker-dev` | Dev bucket/prefix | `shop/partner-api-dev` | Approved dev CI |
Test | `fc-image-worker-test` | Test bucket/prefix | `shop/partner-api-test` | Approved test CI |
Prod | `fc-image-worker-prod` | Prod bucket/prefix | `shop/partner-api-prod` | Reviewed release role, tight scope |
Rotation | `fc-rotate-partner-secret-prod` | May need no OSS | Write exact secret + target system rights | Dedicated security automation |

Never attach production roles to dev functions just to test quickly. Never store prod secrets in `.env` files on developer laptops. To guard against **privilege escalation**, restrict the deployer's `ram:PassRole` permission solely to **reviewed roles**.

### 16.2. Policy Change Workflow

1. Start with the **narrowest actions/resources** actually called by the app.
2. Attach the role to a **canary/test** function.
3. Test allowed actions: OSS GetObject/PutObject on exact prefixes, KMS GetSecretValue on the exact secret.
4. Test **negative cases**: reading outside the prefix, deleting objects, reading another secret, altering policies, deleting secrets.
5. Confirm logs and audits show AccessDenied in the expected spots; separate policy denies from runtime/network errors.
6. Apply via IaC/version control; avoid unaudited manual production edits.
7. Monitor drift and review permissions as features evolve; prune obsolete grants.

**Never leave `AliyunOSSFullAccess` or `AliyunKMSFullAccess` as production defaults** just because quickstart tutorials use broad policies for demos. Learning exercises may briefly examine broad concepts, but always switch to scoped custom policies before handoff.

## 17. CI/CD, IaC, and Off-Runtime Secret Leak Vectors

Even when the runtime uses KMS, pipelines can still leak secrets through:

- Committed `application.yml`, `.env`, or `s.yaml` files containing plaintext.
- Terraform/ROS state files or plans recording secret values in text; not every field is masked.
- CI logs printing `echo $TOKEN`, shell tracing, or stack traces containing HTTP authorization headers.
- Container image layers or cached build outputs retaining build-time secrets.
- ZIP/JAR artifacts bundling production config files.
- Secrets passed in query strings, request IDs, public responses, or monitoring labels.
- Principals with function source-edit rights injecting log/HTTP exfiltration lines and redeploying.

### 17.1. Recommended Deployment Pattern

```text
Git repository:
  code/...
  function-config.json:
    OUTPUT_BUCKET = "shop-media-prod"
    KMS_SECRET_NAME = "shop/partner-api-prod"
    OSS_ENDPOINT = "<approved-OSS-endpoint>"

CI/CD:
  Authenticate via federated identity / short-lived role
  Build package containing no secrets
  Deploy function version + execution role ARN
  No need to download plaintext secrets into CI

Function runtime:
  Receive FC temporary STS credentials
  Call GetSecretValue from KMS per role policy
  Use secret in memory, never log
```

### 17.2. Why a Secret Reference Alone Is Not Enough

If code reads `KMS_SECRET_NAME` while the role still holds `kms:GetSecretValue` on `*`, a code flaw can swap the secret name and read other secrets. **Config references** are inputs, whereas **ARN-scoped RAM policies** enforce cloud boundaries. Both must align.

### 17.3. Managing Access When Rolling Back Function Versions

Rolling an alias back to v1 does not automatically revert secret values from v2 back to v1. Both old and new code usually read `ACSCurrent`. If secret schemas changed (e.g., JSON keys), preserve backward compatibility or pin versions carefully. Never assume publishing a function version snapshots the secret store at deploy time.

## 18. Threat Model: What Happens When Function Code Is Exploited?

FC removes host-patching chores, yet application code can still suffer command injection, deserialization flaws, dependency supply-chain attacks, SSRF, insecure webhooks, or parser bugs from crafted images.

```mermaid
flowchart TB
    ATT["Malicious caller/event input"]
    CODE["Vulnerable function code"]
    STS["Temporary STS of execution role"]
    KMS["Readable KMS secret"]
    OSS["Accessible OSS resources"]
    LOG["SLS logs, traces"]
    ATT --> CODE
    CODE -->|"If code compromised"| STS
    STS -->|"KMS GetSecretValue"| KMS
    STS -->|"OSS Get/PutObject"| OSS
    CODE -->|"If logging uncontrolled"| LOG
```

**Corresponding defenses:**

| Risk | Defense |
|---|---|
Anonymous HTTP trigger abuse | Auth, rate limits, WAF/gateway, business authorization |
| Event recursion or retry storms | Prefix/suffix filters, idempotency, concurrency/quotas |
| Code RCE/SSRF | Input validation, dependency scanning, egress restrictions, least-privilege roles |
| Exposed STS credentials | Never log headers/env/context; scoped roles; audit and revoke/shrink permissions per runbook |
| Secret value returned in response | Response sanitization, code reviews, integration tests |
| Overbroad KMS secret policy | Exact secret/key ARNs, denies/permission boundaries where suitable, reviews |
| Supply-chain attack | Image digest pinning, dependency audits, SBOM, signing |
| Deployer holding admin rights | Scoped deploy roles, MFA/federation, `PassRole` constraints |
| Overbroad VPC egress | Restricted routes/SGs/NAT, HTTPS TLS validation, private endpoints |
| Compromised partner token | Rotate token at partner and KMS, monitor abnormal API usage |

**Least privilege does not stop compromised code from reading a secret the function genuinely requires.** It limits the **blast radius**, while required secrets must still be treated as accessible to the runtime. Never bundle unrelated secrets into one JSON blob if they have different owners, policies, or lifecycles.

### 18.1. Splitting Functions by Responsibility

Instead of one monolithic function holding `oss:*`, `kms:*`, DB admin, and universal API access, split into:

- `image-preview-worker`: only reads source objects and writes thumbnails.
- `invoice-sender`: only reads permitted invoices and the mail/API secret.
- `audit-exporter`: only writes logs/audits to a dedicated bucket.
- `secret-rotator`: only holds management rights for the specific secret type, runs on a secure schedule, with no public HTTP endpoint.

Splitting functions adds resource entries while cleanly isolating roles, logs, concurrency, quotas, and release workflows. When multiple functions share one secret, still audit every reader principal and separate environments.

## 19. Performance, Cold Starts, and Secret Retrieval Costs

In serverless, each new instance runs **initializer/cold start**, while warm instances are reused across invocations per runtime rules. If every cold start calls KMS and every request also calls KMS, total request volume and latency can spike sharply during bursts.

### 19.1. Latency and Cost Model

```text
Latency of an invocation needing a secret:
  T_total ≈ T_runtime_init
          + T_get_secret (on cache miss)
          + T_business
          + T_network/dependency

Operational cost (conceptual):
  Function Compute requests + vCPU/memory/duration
  + KMS instance/secret/API usage per pricing
  + OSS/API calls + transfer + logging/monitoring
  + NAT/VPC resources and other services if used
```

Not every `GetSecretValue` call shares identical pricing or separate billing across all KMS editions. Check **pricing by region/instance type** and current API rate limits. Conversely, never set an overly long TTL solely to save pennies if security rotation SLOs demand fast propagation.

### 19.2. Sensible Caching and Refresh

| Pattern | Benefit | Risk |
|---|---|---|
Fetch every invocation | Always reads fresh `ACSCurrent`, simple | Raises latency/QPS, couples every request to KMS |
| Fetch on cold start | Zero overhead when warm | Warm instances may hold stale secrets too long |
| TTL cache with expiry refresh | Balances freshness and QPS | Adds state/concurrency logic; needs retry/backoff |
| Secrets Manager Client SDK V2 | Built-in caching/refresh/retries as supported | Still requires credential, CA/gateway, and lifecycle setup |
| Config push/force redeploy on rotation | Forces fresh instances | Not standalone; triggers cold starts and downtime risk |

**Jitter** prevents warm instances from refreshing simultaneously when a fixed TTL expires. Using a slightly stale secret **for a brief controlled window** can be acceptable if security policy permits and the old secret remains active; never keep using a stale secret indefinitely after a known compromise.

### 19.3. Cold Starts with VPC Enabled

FC documentation warns **enabling VPC access can increase cold start latency**. Before blaming KMS for slow functions, measure separately:

- Init/runtime/container image loading.
- VPC networking and DNS/gateway connections.
- STS provider initialization.
- KMS `GetSecretValue` latency/cache hit rate.
- DB/partner API connection setup.

If Java apps suffer long cold starts, tune initialization, dependencies, package sizes, and supported provisioned instances within budget—never hardcode secrets just to skip one KMS call.

## 20. Monitoring and Auditing Permissions/Secrets

| Signal | Source | Meaning |
|---|---|---|
Function invocation count/errors/duration | FC Monitoring / CloudMonitor | Deploy errors, timeouts, cost, retries |
Function request ID | FC context/logs | Correlate each invocation without logging secrets |
OSS AccessDenied | App SDK, OSS/API logs, ActionTrail where supported | Role missing permissions or bucket policy block |
GetSecretValue success/fail & latency | KMS audit/monitoring, **redacted** app metrics | Role, network, quota, disabled key issues |
Secret rotation events | KMS metadata/audit | Version/stage updates, refresh policy |
Function role changes | FC config changes + RAM/ActionTrail | Detect role widening or unauthorized swaps |
Secret/key policy changes | RAM/KMS audit | Detect new readers or key admins added |
HTTP trigger invocations denied | FC/gateway/HTTP logs | Anonymous/untrusted probing |
Unexpected outbound traffic | VPC flow/security logs per config | Potential exfiltration |
SLS log ingestion | Simple Log Service | Watch for debug logs leaking secrets or cost spikes |
Secret cache hit/miss/refresh errors | App metrics | Track freshness and KMS load |
Budget by function and KMS | Billing/Cost Management | Spikes in invocations, retrievals, or logging |

### 20.1. Log Only What Is Needed for Investigation

Safe logging example:

```json
{
  "event": "secret_fetch",
  "request_id": "example-request-id",
  "function": "image-worker",
  "secret_alias": "partner-api-test",
  "result": "success",
  "duration_ms": 28
}
```

Never log `SecretData`, `SecurityToken`, `AccessKeySecret`, raw Authorization headers, full KMS JSON responses, or stack traces containing sensitive request bodies. Since even a secret name can hint at architecture, log a **less sensitive alias** if required by policy.

### 20.2. Appropriate Alerts

- Spike in `AccessDenied` reading KMS secrets after a deployment.
- Sustained `GetSecretValue` timeouts/5xx while cache TTL nears expiry.
- Secret `ACSCurrent` changed followed by rising auth errors against target systems.
- Function execution role modified, or `kms:*` / `oss:*` on `*` detected.
- Abnormal burst on anonymous HTTP triggers; unexpected concurrency/charge increases.
- SLS logs matching key/token patterns (DLP, secret scanning) triggering incident response.
- KMS key disabled/scheduled for deletion or secret policy altered outside change windows.

Never stop at "function failed"; tag the **layer**—RAM permissions, secret/key, network, external target, runtime, or event trigger—to dispatch remediation cleanly.

## 21. Diagnosing Errors Across Permission Layers

| Symptom | Common cause | Investigation path |
|---|---|---|
Console test works, OSS returns `AccessDenied` | Execution role lacks `oss:GetObject`/`PutObject` or bucket policy blocks | Verify **actually attached** Function Role, action/resource prefixes, bucket ACL/policy |
| `GetSecretValue` returns `AccessDenied` | Role lacks `kms:GetSecretValue`, wrong ARN, or key/secret policy denies | Inspect RAM role, secret ARN, and KMS authorization |
| Has `GetSecretValue` yet lacks `kms:Decrypt` | Secret uses a CMK and principal lacks decrypt permission | Check KMS key ID and `kms:Decrypt` on that exact key |
| Function cannot reach private RDS endpoint | VPC access off, or bad vSwitch/SG/route/DNS | Check FC network, VPC, security groups, routes, and IPs |
| KMS times out while OSS still works | KMS endpoint/gateway/CA/DNS unreachable | Separate shared vs. dedicated gateway, TLS, VPC |
| KMS returns `ResourceNotFound` or unavailable | Wrong secret name/region, secret deleted/disabled, key unusable | Check region, secret/key status, version/stage |
| Secret rotated, function still sends old token | Cache TTL too long or warm instances haven't refreshed | Check `ACSCurrent`, cache age, refresh/invalidation |
| Function receives 401 from partner after rotation | Secret changed before partner activated new token or old revoked too soon | Align dual-sided workflow; never roll back only one side |
| OSS event fails to trigger function | Trigger role lacks invoke, event type/prefix mismatch | Check trigger config, OSS source, role, filters, logs |
| OSS event triggers itself infinitely | Output matches input trigger filter | Separate prefix/suffix, idempotency, concurrency cap |
| HTTP endpoint hit anonymously unexpectedly | HTTP trigger set to No Authentication | Enable auth/gateway protection, audit, rate-limit |
| Runtime cannot read STS credentials | Function Role not attached, or different runtime context/header/env | Check FC config and credential injection for that version |
| Custom Runtime has AccessKey ID/Secret but no token | Reading wrong headers/runtime variant | Check `ALIBABA_CLOUD_SECURITY_TOKEN` or Context per docs |
| STS expires in long-lived warm containers | Temporary credentials cached without runtime refresh | Ensure provider refreshes/re-initializes; never cache forever |
| Function only fails during scale bursts | KMS QPS, init/network latency, concurrency, FC quotas | Check metrics and retry/backoff/jitter |
| Works in dev, fails in prod | Different role/secret ARN/key policy/region/endpoint | Compare environment configs **without printing secrets** |
| Logs contain tokens | Dumping `context.credentials`, env, or full request exceptions | Stop sensitive logging, rotate secrets/roles per incident plan |

### 21.1. Investigation Decision Tree

```mermaid
flowchart TD
    A["Function fails when using secret"]
    B{"Did FC invocation reach the handler?"}
    C["Check trigger auth/role, timeout, and function logs"]
    D{"Did handler receive temporary execution credentials?"}
    E["Check Function Role, runtime context/env/headers"]
    F{"Is KMS HTTPS endpoint reachable?"}
    G["Check VPC, SG, NAT, DNS, CA/gateway"]
    H{"Is KMS GetSecretValue permitted?"}
    I["Check RAM policy, secret/key policy, region"]
    J{"Does target service accept the fetched value?"}
    K["Check ACSCurrent, cache, rotation workflow"]
    L["Check business logic / OSS / target API"]
    A --> B
    B -- "No" --> C
    B -- "Yes" --> D
    D -- "No" --> E
    D -- "Yes" --> F
    F -- "No" --> G
    F -- "Yes" --> H
    H -- "No" --> I
    H -- "Yes" --> J
    J -- "No" --> K
    J -- "Yes" --> L
```

A **KMS permission error** cannot be fixed by changing VPC settings if requests already reach KMS and get AccessDenied. Conversely, if DNS cannot resolve a dedicated gateway, adding `kms:*` increases risk without fixing connectivity.

### 21.2. Prioritize Safe Error Telemetry Over Printing Secrets

Log request ID, target service, operation name, error class, HTTP code, and timing, for example:

```json
{
  "function": "image-worker",
  "request_id": "example-request-id",
  "dependency": "KMS",
  "operation": "GetSecretValue",
  "result": "AccessDenied",
  "secret_alias": "partner-api-test",
  "retryable": false
}
```

Avoid patterns like `logger.error("kms failed", fullRequest, fullResponse)` if fullRequest/fullResponse may carry tokens, SecretData, or headers. Never grant extra permissions just to log raw KMS payloads.

## 22. Incident Response When Execution Credentials or Secrets Leak

Scenario: after a deploy, you discover the function wrote all of `os.environ` to SLS, exposing temporary STS credentials; some request logs also printed partner tokens fetched from KMS.

### 22.1. Classifying the Exposure

| Exposed value | Primary consequence | Remediation |
|---|---|---|
Execution role STS | Can call APIs within role scope until expiry or policy/revocation takes effect | Shrink role permissions, audit calls, check active sessions |
Long-lived RAM user AccessKey (if any) | Cloud rights abusable long-term | Disable/rotate key per runbook, migrate to roles |
Partner API token secret | Can call external partner APIs outside KMS | Revoke/rotate token at partner, save new KMS version |
Database password | DB access within network and grants | Rotate user/password/dual-user and audit DB access |
KMS key material / key privilege | Broad data impact if misused | Isolate key/permissions, investigate KMS, preserve data integrity |
Secret name/ARN without plaintext | Reveals topology/metadata | Assess sensitivity, reduce metadata exposure |

**Never assume disabling FC or deleting a KMS secret instantly invalidates every already-issued credential.** Partner tokens keep working until the partner revokes them; STS tokens have their own lifecycle; copies in logs or backups survive until handled under retention rules.

### 22.2. Prioritized Runbook

1. **Stop the leak:** roll back or disable sensitive logging, lock down abusable HTTP triggers, and prevent generating more secret-bearing logs.
2. **Scope:** identify affected function/alias/version, role ARN, request IDs, time window, secrets, and log destinations.
3. **Reduce blast radius:** tighten execution role, remove unneeded secret reads, disable unapproved HTTP/egress paths.
4. **Rotate/revoke:** replace tokens/passwords at target systems; update `ACSCurrent`, caches, and consumers in coordination.
5. **Audit:** review ActionTrail/FC/KMS/OSS logs and API usage for unauthorized actions during and after exposure.
6. **Handle copies:** inspect SLS, traces, CI logs, build artifacts, and backups per retention/compliance rules; do not destroy forensic evidence needed for investigation.
7. **Restore and verify:** run negative permission tests, confirm requests emit no secrets, and verify OSS/KMS rights and rotation canaries.
8. **Postmortem:** add secret scanning, policy reviews, logging code reviews, tabletop drills, and leak-detection alerts.

If the leak involved **temporary STS**, rotating the root account AccessKey does not automatically stop session abuse; focus on role/session validity, policies, and API trails. If a **partner API secret** leaked, tightening `kms:GetSecretValue` stops future reads but **does not revoke** the already-copied secret.

## 23. Hands-On Lab: Function Reading Exact OSS Prefix and One KMS Secret

### 23.1. Scenario

An FC event function in a **test account**, named `image-worker-lab`, processes simulated user image uploads to OSS. Its role `fc-image-worker-test` is permitted to:

- Read `shop-media-test/incoming/*`.
- Write `shop-media-test/thumbnails/*`.
- Read KMS secret `shop/partner-api-test` (which may hold a non-sensitive dummy value).
- **Cannot** read `shop/partner-api-prod`, delete OSS objects, or modify IAM policies.

**Never use real production secrets**, never create resources in shared accounts without lab admin approval, and never test exfiltration to external endpoints. The goal is mastering IAM/Secrets Manager, not attacking cloud services.

### 23.2. Setup

| Resource | Recommended lab setup | Security focus |
|---|---|---|
OSS bucket | `shop-media-test` in test region | Private ACL, separated input/output prefixes |
KMS instance/secret | `shop/partner-api-test` and approved key | Dummy secret value, scoped policies |
FC function | `image-worker-lab`, Python or Java | Dedicated function role, reasonable timeout/memory |
RAM execution role | `fc-image-worker-test` | Trust FC, action/resource-scoped policy |
OSS event trigger | ObjectCreated on `incoming/` | Dedicated trigger role, anti-recursion |
Environment variables | `OUTPUT_BUCKET`, `OSS_ENDPOINT`, `KMS_SECRET_NAME` | No plaintext tokens |
Logging | Test SLS project/logstore | Redacted logs, short retention per policy |
Cost controls | Invocation/burst/concurrency/budget alerts | Prevent runaway loops |

### 23.3. Steps

1. **Create test resources:** private bucket with a sample image, test KMS secret, FC function with a simple status-writing handler.
2. **Create execution role:** RAM Console → Roles → Create Role → Cloud Service → Function Compute/FC; verify trust principal `fc.aliyuncs.com`.
3. **Grant least-privilege policy:** OSS read input/write output; `kms:GetSecretValue` on the test secret ARN and `kms:Decrypt` on the key if using CMK.
4. **Attach Function Role:** under function Configuration → Permissions → Function Role; deploy config and test. Confirm code contains no hardcoded RAM AccessKey.
5. **Environment variables:** set bucket, region endpoint, and test secret name. Never put secret values in `.env`, JSON configs, or source.
6. **Positive OSS test:** invoke with a valid document ID; verify object appears under `thumbnails/` without printing STS credentials.
7. **Negative OSS test:** attempt deleting an object or writing to an unauthorized prefix in the lab. **Expect AccessDenied**; never widen permissions just to turn the test "green."
8. **Positive KMS test:** call `GetSecretValue` via SDK under the test function role; return only `success/failure` and non-sensitive version metadata.
9. **Negative KMS test:** attempt reading a different secret or calling `PutSecretValue` from the execution role; confirm denial.
10. **Create event trigger:** grant proper trigger-level role, filter `incoming/` only, confirm writing to `thumbnails/` does not re-trigger the function.
11. **Test secret rotation:** create dummy v2 in KMS, flip `ACSCurrent` per workflow; measure cache refresh and confirm the function adopts the new value without printing tokens.
12. **Test networking:** if using a KMS dedicated gateway or private RDS, configure required VPC/routes/SGs; verify timeouts vs. AccessDenied separately.
13. **Test observability:** confirm request IDs, function success, and KMS/OSS operation outcomes with zero STS/secrets in logs.
14. **Cleanup:** delete only the lab function/trigger/objects/secret/role after checking retention, KMS key usage, and billing; never delete shared keys or required audit evidence.

### 23.4. Positive/Negative Test Matrix

| Test | Input / operation | Expectation |
|---|---|---|
Function context STS | Read credentials from runtime/provider | Signs OSS APIs, **value never logged** |
OSS read input | `GetObject` on `incoming/a.jpg` | Succeeds |
OSS write output | `PutObject` on `thumbnails/a.webp` | Succeeds |
OSS write outside prefix | `PutObject` on `private/a.webp` | **AccessDenied** |
OSS delete | `DeleteObject` on any test key | **AccessDenied** |
KMS right secret | `GetSecretValue(shop/partner-api-test)` | Succeeds within policy |
KMS other secret | `GetSecretValue(shop/partner-api-prod)` | **AccessDenied** |
KMS modify version | `PutSecretValue` via read-only role | **AccessDenied** |
Rotation v2 | `ACSCurrent` shifted to new version | Function refreshes after TTL/flow |
Event source | Upload `incoming/a.jpg` | Trigger fires once per test event, no loop |
Output event | Upload `thumbnails/a.webp` | Does not match input trigger |
Invalid HTTP caller | Protected HTTP trigger per policy | 401/403 or rejected before execution |
KMS gateway blocked in controlled test | No network path | Timeout/connection failure, not misdiagnosed as IAM |

**Exact invocation counts are not strictly guaranteed due to event delivery/retry semantics:** design idempotency. Tests must log evidence with request ID, object key, timestamp, and error class rather than just a "PASS" label.

### 23.5. Submission Checklist

- [ ] Diagram distinguishing deployer, service-linked role, execution role, and trigger role.
- [ ] Function Compute trust policy and scoped OSS/KMS permission policy.
- [ ] No long-lived RAM user AccessKeys in code, config, images, or CI logs.
- [ ] Runtime obtains STS from context/provider, including `SecurityToken` in signing path.
- [ ] Environment variables store only references and non-sensitive configuration.
- [ ] KMS test secret with versions/stages, positive/negative tests, and rotation.
- [ ] Trigger filter avoids loops; idempotency and costs verified.
- [ ] Evidence of network connectivity or gateway error classification.
- [ ] Logging/metrics omit plaintext secrets and AccessKeySecret.
- [ ] Runbook for token revocation/privilege reduction, budget, and lab cleanup.

## 24. Mistakes to Avoid

| Misconception | Reality |
|---|---|
"Serverless has no servers so it needs no IAM." | Function code still calls cloud APIs and can expose data if roles are overbroad. |
"FC deploy permissions equal function runtime permissions." | Deployer principal and execution role are separate identities. |
"FC service-linked role replaces every Function Role." | Infrastructure service roles and business code permissions serve different purposes. |
"Trigger role also grants code permission to read OSS." | Trigger role mainly allows the event source to invoke; code uses the execution role. |
"Any RAM role attached to FC grants all rights." | Rights depend on permission policies, secret/key policies, and resource conditions. |
"Functions must store permanent AccessKeys in env to call OSS." | FC injects temporary STS via the Function Role and runtime/context. |
"STS SecurityToken can be omitted." | STS signing generally requires AK ID, AK Secret, and SecurityToken together. |
"Using a role makes logging tokens safe since they expire." | Temporary tokens remain valid until expiration/revocation. |
"FC env vars are unencrypted so everything must be self-encrypted." | FC encrypts at rest, **yet** values are decrypted inside the runtime and lack KMS secret lifecycles. |
"AES-256 env vars mean config viewers cannot expose secrets." | Encryption at rest is not access control or rotation. |
"KMS secret names can hold passwords because names are encrypted." | Secret metadata may not be encrypted; never store secrets/PII in names/tags. |
"`kms:GetSecretValue` on `*` is just harmless read access." | Lets callers read many secrets; huge blast radius. |
"`kms:Decrypt` must always be granted for every secret." | Only when key/CMK configs and specific APIs require it; never grant blindly. |
"Flipping `ACSCurrent` updates the partner's password automatically." | KMS stages do not update external systems without a rotation workflow. |
"Generic secrets auto-rotate on a schedule by default." | Requires FC/CloudFlow or custom automation for periodic rotation. |
"Secret caches need no TTL because functions always cold start." | Warm instances are reused; stale values can linger a long time. |
"VPC access Yes guarantees every KMS/RDS endpoint is reachable." | Routes, SGs, DNS, gateways, CAs, egress, and IAM still matter. |
"An unguessable HTTP trigger URL is secure enough." | Needs auth, rate limits, and business authorization. |
"Writing OSS trigger outputs to the same prefix is fine." | Easily creates event loops, inflated bills, and duplicate runs. |
"Fix KMS timeouts by adding `kms:*`." | Network timeouts differ from IAM AccessDenied. |
"Rolling back a function version rolls back the secret version." | Code/versions and KMS secret stages have independent lifecycles. |
"Deleting a KMS secret revokes tokens already sent to partners." | Credentials on target systems must be revoked separately. |
"Editing Function Role code never creates privilege escalation." | `PassRole` and code deploy rights must be constrained and audited. |

## 25. Review Questions

1. Why does Function Compute still need identities and permissions even without managing ECS workers?
2. Distinguish service-linked role, function execution role, trigger-level role, and deployment principal.
3. Who does trust policy `fc.aliyuncs.com` allow to assume the role? Does it grant `oss:GetObject` automatically?
4. Which fields make up STS credentials passed by FC to the runtime? Why avoid hardcoded RAM user AccessKeys?
5. For a thumbnail-only function: what are the minimal OSS actions/resources, and why avoid `AliyunOSSFullAccess`?
6. In a RAM policy, what roles do `Effect`, `Action`, `Resource`, and `Condition` play?
7. Why is a role with `kms:GetSecretValue` on one secret and `kms:Decrypt` on its key safer than `kms:*` on `*`?
8. How do KMS encryption keys, secret values, and stage `ACSCurrent` relate?
9. How are FC environment variables protected at rest, and why do they still not replace Secrets Manager?
10. Should a secret name contain a credit card number or password? Why not?
11. How do generic secrets differ from dynamic RDS/RAM/ECS secrets regarding rotation?
12. If v2 became `ACSCurrent` yet a warm function still uses v1, what factors should you inspect?
13. Why does deleting a token in KMS not automatically revoke it at a SaaS partner?
14. Distinguish HTTP trigger authentication from execution role permissions.
15. Which problem does an OSS event trigger role solve, and which problem does the execution role solve?
16. Why must `incoming/` and `thumbnails/` filters be separated within the same bucket?
17. Why can a function with VPC access Yes still fail to reach a dedicated KMS gateway?
18. How does a `GetSecretValue` `AccessDenied` differ from a KMS gateway DNS timeout?
19. How does secret caching reduce latency and KMS QPS, and what happens if the TTL is too long?
20. What paths outside the runtime can still leak secrets even when code uses KMS?
21. Why can broad code-deploy rights combined with `ram:PassRole` cause indirect privilege escalation?
22. When a public HTTP trigger is abused and the function can read partner tokens, what control layers are needed?
23. Why separate the image-processing function and the secret-rotation function into two execution roles?
24. When both STS and an RDS password may have leaked, how should investigation, privilege reduction, and rotation differ?
25. Design a suite of positive/negative tests proving `image-worker` can only read the input prefix, write the output prefix, and read only its test secret.

## 26. Official References

Main lesson sources were verified against Alibaba Cloud documentation from **2026**:

### Function Compute, RAM, and Network Access

- [FC — Use a function role to access other cloud services](https://www.alibabacloud.com/help/en/functioncompute/grant-function-compute-permissions-to-access-other-alibaba-cloud-services)
- [FC — Identity management](https://www.alibabacloud.com/help/en/functioncompute/identity-management)
- [FC — Configure environment variables](https://www.alibabacloud.com/help/en/functioncompute/environment-variables)
- [FC — Context for Java runtimes](https://www.alibabacloud.com/help/en/functioncompute/context-3-1)
- [FC — Context and log format for custom runtimes](https://www.alibabacloud.com/help/en/functioncompute/context-and-log-format-1)
- [FC — Configure network and VPC access](https://www.alibabacloud.com/help/en/functioncompute/configure-network-settings)
- [FC — Configure HTTP triggers](https://www.alibabacloud.com/help/en/functioncompute/configure-an-http-trigger-for-a-function-and-invoke-the-function-by-using-http-requests)
- [FC — Grant permissions for an event source to invoke functions](https://www.alibabacloud.com/help/en/functioncompute/grant-an-event-source-permissions-to-access-function-compute-1)
- [FC — Shared responsibilities for security and operations](https://www.alibabacloud.com/help/en/functioncompute/shared-responsibilities-1)
- [RAM — Function Compute permissions model](https://www.alibabacloud.com/help/en/ram/api-function-compute)

### KMS Secrets Manager, Policies, and Rotation

- [KMS — Secret management overview](https://www.alibabacloud.com/help/en/kms/key-management-service/user-guide/secret-management-overview)
- [KMS — Manage and use generic secrets](https://www.alibabacloud.com/help/en/kms/key-management-service/user-guide/manage-and-use-generic-secrets)
- [KMS — Custom RAM policy examples including GetSecretValue](https://www.alibabacloud.com/help/en/kms/key-management-service/security-and-compliance/sample-custom-permission-policies)
- [KMS — Grant access to keys and secrets](https://www.alibabacloud.com/help/en/kms/key-management-service/security-and-compliance/authorization-information)
- [KMS — GetSecretValue API](https://www.alibabacloud.com/help/en/kms/key-management-service/developer-reference/api-kms-2016-01-20-getsecretvalue)
- [KMS — Secrets Manager Client SDK](https://www.alibabacloud.com/help/en/kms/key-management-service/developer-reference/secrets-manager-client)
- [KMS — Rotate generic secrets by using Function Compute](https://www.alibabacloud.com/help/en/kms/key-management-service/use-cases/use-function-compute-to-rotate-generic-secrets)
- [KMS — Secrets management FAQ](https://www.alibabacloud.com/help/en/kms/key-management-service/user-guide/secrets-faq)

**Version note:** FC 3.0, FC built-in vs. custom runtime, KMS Secrets Manager Client 2.0, KMS shared/dedicated gateways, and FC HTTP triggers have varying conditions. Verify **region, runtime, API version, KMS instance, encryption key, role permissions, quotas, pricing, and rotation support** before production use. In particular, never bring demo snippets with `x.x.x` or placeholder ARNs into build/deploy pipelines without replacing them with reviewed values.

**Conclusion:** Function Compute removes much server administration, not cloud permission and secret risks. Sound designs rely on **execution roles with temporary STS, least-privilege trust and permission policies, separate trigger authentication, versioned/rotated KMS secrets, controlled network egress, lifecycle-aware caching, and logs free of plaintext**. True security comes from testing both **what is allowed and what must be denied**, rather than seeing a function run once and assuming it is safe.
