# STS AssumeRole and temporary credential lifecycle

## 1. Problem: applications need to call cloud APIs without holding long-term keys

In an application deployed on Alibaba Cloud, a backend may need to upload files to Object Storage Service (OSS), query ECS information, write messages, or automate resources. To call protected Alibaba Cloud APIs, the application must prove its **identity** and **permissions**. A simple yet risky approach is creating a long-term AccessKey, storing it in a configuration file, and granting broad permissions to avoid errors.

If that AccessKey leaks into Git, container images, logs, or developer machines, external parties can continue using it until the key is disabled. The broader the permissions and the longer the lifetime, the larger the blast radius. **Security Token Service (STS) with `AssumeRole`** solves a crucial part of this problem by issuing a **set of temporary credentials** for a RAM role usage session, with defined permissions and expiration timestamp.

In the **CLOUD_PROVIDERS_ALIBABA** module, learners deploy and operate Alibaba Cloud applications from accounts, RAM, VPC, ECS, OSS, and databases to containers, serverless, events, monitoring, and costs. This lesson in the **RAM Identity and Access Management** chapter focuses on how an application obtains, uses, renews, and troubleshoots temporary credentials; this is a foundational component of secure architecture when scaling or automating deployments.

After this lesson, learners can:

- Explain the differences between **RAM role**, **trust policy**, **permission policy**, **STS AssumeRole**, and **session credential**.
- Describe the conditions for a principal to assume a role, including cross-account scenarios.
- Identify the meaning of `AccessKeyId`, `AccessKeySecret`, `SecurityToken`, and `Expiration` in STS responses.
- Design the credential lifecycle from issuance, caching, usage, refresh, and expiration to exposure response.
- Choose an appropriate authorization model for ECS, containers, serverless, CI/CD, and browser upload flows.
- Diagnose `AccessDenied`, expired tokens, clock skew, wrong policies, and credential refresh failures.

## 2. Core concepts

| Component | Role | Notes |
|---|---|---|
| **Alibaba Cloud account** | Boundary of resource ownership and RAM governance | Can be source account or target account in cross-account scenarios |
| **RAM user** | Identity typically intended for a human user or specific agent | Can have long-term credentials, but should be avoided when a short-term mechanism fits |
| **RAM role** | Identity that eligible principals can assume for a session | A role does not have a fixed AccessKey pair to distribute to applications |
| **Trust policy / AssumeRole policy** | Specifies **who** is allowed to assume the role | Applied to the role in the target account; inspect principals and conditions |
| **Permission policy** | Specifies **what the role can do** on resources | Effective permissions are also constrained by related policies |
| **STS `AssumeRole`** | API to request a session using a RAM role | STS verifies the request and returns short-term credentials if permitted |
| **Session policy** | Policy further restricting a session's permissions, if passed | Cannot expand beyond the role's existing permissions |
| **Temporary credentials** | `AccessKeyId` + `AccessKeySecret` + `SecurityToken` + expiration | **All three credential values** must be used when signing/calling supported APIs |

**Critical distinction:** AssumeRole is an **operation to acquire a temporary identity**; a role is an **existing IAM entity**; an STS token is a **session credential component**, not a database password, an end-user login token, or a refresh token.

For example, a backend needs `oss:PutObject` to write images into a bucket. A RAM role carries restricted object-write permissions; STS issues credentials using that role; Alibaba Cloud OSS checks the request signature, session token, and permissions when the backend calls the API. Using STS does not replace authenticating users logged into the website.

## 3. Conditions for AssumeRole to succeed

For principal A to assume role B, **two sides** must be examined:

1. **Role B trusts A:** B's trust policy/assume-role policy identifies the principal accurately and satisfies all conditions.
2. **A has permission to call `sts:AssumeRole` on B:** when the principal belongs to a type requiring caller-side permission policies, the policy must permit the action on the target role; organization/account-level blocking mechanisms must also allow it.

After AssumeRole succeeds, **permission policies attached to B** decide which API operations the session can perform, combined with any session policy (if supported and provided), resource policies, and other applicable constraints. Succeeding at AssumeRole **does not mean** arbitrary access to resources is granted.

```mermaid
flowchart LR
    A["Principal A: user, app, or pipeline"]
    Q["Call STS AssumeRole"]
    T{"Does role B's trust policy allow?"}
    P{"Are sts:AssumeRole permission and other conditions met?"}
    C["STS issues temporary credentials of role B"]
    E{"Is resource API permitted?"}
    R["OSS / ECS / other services"]
    X["Deny"]
    A --> Q --> T
    T -- "Yes" --> P
    T -- "No" --> X
    P -- "Yes" --> C --> E
    P -- "No" --> X
    E -- "Yes" --> R
    E -- "No" --> X
```

### 3.1. Caller-side policy example

Suppose a pipeline in the source account is allowed to assume exactly one deploy role in the target account. The following policy illustrates the intent to restrict the **calling principal's** permissions:

```json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["sts:AssumeRole"],
      "Resource": [
        "acs:ram::<TARGET_ACCOUNT_ID>:role/commerce-deploy-test"
      ]
    }
  ]
}
```

`<TARGET_ACCOUNT_ID>` values are **placeholders** and must be replaced with real account/role details. This is an illustrative policy; verify ARNs, action names, conditions, and policy attachment methods against the documentation of the service in use. Do not use `*` to open AssumeRole permissions across all roles without a genuine need.

### 3.2. Target role trust policy

The target account must configure the role to trust only the designated principal. The example below depicts the **shape** of a trust policy when trusting an identified RAM user from the source account:

```json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "RAM": [
          "acs:ram::<SOURCE_ACCOUNT_ID>:user/ci-deploy"
        ]
      },
      "Action": "sts:AssumeRole"
    }
  ]
}
```

In practice, the principal may belong to another type such as a RAM role, an account, or a federated identity type supported by Alibaba Cloud. Syntax, trust conditions, and delegation across different principal types must be verified for the specific scenario. If trusting an entire account, e.g., using an account-level principal, recognize that the trust scope can be broader than one user; in that case **checking caller-side policies** and additional conditions is essential.

### 3.3. Target role permission policy

Trust only answers "who can receive the role." The role also needs a policy allowing the exact business operations, for example uploading objects into a specific directory of a bucket:

```json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["oss:PutObject"],
      "Resource": [
        "acs:oss:*:*:commerce-media/uploads/*"
      ]
    }
  ]
}
```

This example grants object-write permissions under the `uploads/` prefix of bucket `commerce-media`. It grants no permission to list the bucket, read objects, delete objects, or change bucket settings. Before real-world use, verify **whether the action supports the intended Resource scope and conditions**, bucket policies, encryption requirements, and characteristics of the OSS API being called. If an SDK needs auxiliary operations, add them under control after verifying via logs.

## 4. AssumeRole flow from request to service call

```mermaid
sequenceDiagram
    autonumber
    participant App as App / CI
    participant Base as Valid identity source
    participant STS as Alibaba Cloud STS
    participant RAM as RAM & policies
    participant OSS as OSS Service

    App->>Base: Obtain source credentials via provider
    Base-->>App: Source identity/credentials
    App->>STS: AssumeRole(RoleArn, RoleSessionName, DurationSeconds...)
    STS->>RAM: Verify trust, permissions, and conditions
    RAM-->>STS: Allow / deny
    STS-->>App: AccessKeyId, AccessKeySecret, SecurityToken, Expiration
    App->>OSS: Signed API request with SecurityToken
    OSS-->>App: Result or AccessDenied
    Note over App,STS: Before expiry: request new session, swap active credentials
```

Explanation:

1. The application initializes a trusted **initial identity source**, such as a RAM role attached to compute resources, federated sign-in, or a principal for a CI system. If the platform already provides the desired role via an automatic credential provider, the application may **not need to call AssumeRole itself**.
2. The principal sends a validly signed STS request specifying the target role and session name.
3. STS checks trust, permissions, and relevant conditions.
4. If successful, STS returns temporary credentials and `Expiration` in UTC.
5. The client uses those credentials to call APIs within the role's scope. Those APIs continue performing authorization checks, including resource/bucket policies if relevant.
6. Before expiration, the client/provider must obtain a new session and switch to the new credentials. Old credentials expire naturally; old values are not directly renewed via a separate "refresh token."

The session name (`RoleSessionName`) can appear in assumed-principal information and audits. Pick names that aid traceability such as `commerce-api-prod` or `deploy-build-1842`; **do not** place emails, tokens, card numbers, or sensitive data there.

## 5. AssumeRole parameters and response

### 5.1. Key fields to pay attention to

| Request field | Meaning | Safe usage |
|---|---|---|
| `RoleArn` | ARN of the RAM role to assume | Fixed/allowlisted per environment; never let users pass arbitrary ARNs |
| `RoleSessionName` | Session identifier name | Short, structured, supports auditing, contains no secrets |
| `DurationSeconds` | Desired duration of the session | Within STS/role limits and workload traits; do not default to requesting the maximum |
| `Policy` *(if used)* | Session policy further restricting permissions | Only narrows, never elevates; check size/syntax/applicable limits |
| `ExternalId` *(applicable scenarios)* | Additional value per trust constraint to reduce confused deputy risk | Use in third-party integrations when trust design requires it; do not treat as a standalone credential |

Granted session duration can be capped by role configuration, principal type, endpoint/service, or Alibaba Cloud policies. Do not hardcode rules like "always 1 hour" or "always 12 hours"; read the **actual `Expiration` value in the response** and check session limits for the service in use.

### 5.2. Illustrative response shape

```json
{
  "Credentials": {
    "AccessKeyId": "<TEMP_ACCESS_KEY_ID>",
    "AccessKeySecret": "<TEMP_ACCESS_KEY_SECRET>",
    "SecurityToken": "<TEMP_SECURITY_TOKEN>",
    "Expiration": "<ISO_8601_UTC>"
  },
  "AssumedRoleUser": {
    "Arn": "<ASSUMED_ROLE_SESSION_ARN>"
  }
}
```

This is a **condensed** structure to explain key fields, not the complete real SDK/API JSON. Real responses usually contain additional metadata and session identifier fields. If an application signs requests with the temporary `AccessKeyId` and `AccessKeySecret` yet **forgets `SecurityToken`**, authentication can fail. Never log or send these credentials into analytics systems, frontend errors, issue trackers, or traces.

### 5.3. Effective permissions of a session

You can reason using set operations:

```text
Permissions usable by the session
  = permissions allowed by the role
    ∩ session policy (if declared)
    ∩ constraints from relevant resource policies / guardrails
    - permissions blocked by explicit deny or blocking mechanisms
```

This is a mental model, **not an official policy calculation formula** for every service. A session policy only restricts further; do not assume it can grant an operation not granted by the role's permission policy. For complex authorization, verify via real requests using the role session and audits rather than just reading policy names.

## 6. Credential lifecycle: issuance, usage, refresh, and expiration

An STS credential is a **time-bounded** object. An application can run for months while a single session is valid only for its granted window; therefore a refresh strategy is a mandatory operational requirement.

```mermaid
stateDiagram-v2
    [*] --> Absent: Startup
    Absent --> Requesting: Need permission to call API
    Requesting --> Active: STS issues session successfully
    Requesting --> Backoff: STS transient error
    Backoff --> Requesting: Bounded retry
    Active --> RefreshDue: Approaching Expiration
    RefreshDue --> Requesting: Request new session
    Active --> Expired: Window elapsed
    Expired --> Requesting: Request new session
    Requesting --> Failed: Denied / retries exhausted
    Failed --> [*]: Report error and alert
```

The diagram depicts logical states. When a refresh fails yet the old credential **has not expired**, the application can continue using the valid session until the threshold defined by application policy; do not unconditionally drop into an unauthenticated state. Once expired, never reuse the old token.

### 6.1. Milestones to manage

| Milestone | What to do | Why |
|---|---|---|
| Before first call | Obtain credentials via provider/STS | Avoid assuming config files always contain keys |
| During validity period | Reuse safely if role and scope are unchanged | Avoid calling STS for every request |
| Before `Expiration` | Refresh with a buffer window and jitter | Prevent expiration mid-burst or during transient network glitches |
| After successful refresh | Swap credentials atomically for new requests | Avoid mixing old session AK with new session SecurityToken |
| When refresh fails transiently | Retry with backoff, alert near expiry, still honor TTL | Avoid STS throttling and continuous error loops |
| When expired | Do not use old credentials; retry via provider for a valid session | Requests using expired tokens will be rejected |
| When exposure suspected | Stop issuance source, assess active sessions, restrict permissions, and follow STS/RAM guidance | Limit damage; do not assume a just-issued token can be universally "revoked" by one generic call |

### 6.2. Safe refresh algorithm

Suppose the actual session expires at `expiration`, and the application sets a buffer `refreshWindow` according to session lifetime and error tolerance. **Pseudocode** logic:

```text
current() -> TemporaryCredentials:
    snapshot = cache.read()
    now = clock.utcNow()
    if snapshot exists AND now + refreshWindow < snapshot.expiration:
        return snapshot

    acquire refreshLock
    try:
        snapshot = cache.read()          # re-check after acquiring lock
        if snapshot exists AND clock.utcNow() + refreshWindow < snapshot.expiration:
            return snapshot

        next = sts.assumeRole(configuredRoleArn, sessionName, requestedDuration)
        verify next has AccessKeyId, AccessKeySecret, SecurityToken, Expiration
        verify next.expiration > clock.utcNow() + minimumUsableWindow
        cache.publishAtomically(next)     # replace all 3 credentials + expiry together
        return next
    catch temporaryError:
        if snapshot exists AND clock.utcNow() < snapshot.expiration - safetyMargin:
            schedule bounded retry with jitter
            return snapshot               # only when policy and lifetime allow
        raise CredentialUnavailable
    finally:
        release refreshLock
```

Implementation notes:

- **Synchronize refreshes:** multiple threads/requests must not call AssumeRole concurrently when the cache nears expiration. Use single-flight or a lock; if multiple pods/instances exist, each instance can manage its own short-term credentials while keeping aggregate rate bounded.
- **Do not calculate TTL via an unverified self-incrementing clock:** use the `Expiration` timestamp from STS, a synchronized system clock, and sufficient buffer for network delay/clock skew.
- **Do not mix credential fields:** replace the entire tuple of AccessKey ID, secret, security token, and expiry atomically; a mismatched pair causes signature errors.
- **Do not refresh on every 403 error:** `AccessDenied` due to policy or bucket policy is not fixed by repeating AssumeRole.
- **Prefer auto-refreshing credential providers** from the Alibaba Cloud SDK when compatible with your runtime; build manual caches only when there is a verified need.

## 7. Usage with Java / Spring Boot applications

A Spring Boot backend typically has two ways to obtain credentials:

**Approach A — Workload already has an attached role:** when running on ECS (instance RAM role), in a container/orchestrator with an appropriate workload identity mechanism, or a role-supporting serverless environment, use the SDK's **credential provider chain** to automatically obtain and refresh credentials. Verify the SDK, role setup, and credential retrieval method of the runtime in use. Do not add a manual AssumeRole layer if the current role already has the right permissions.

**Approach B — Need a different target role or cross-account role:** use source credentials from a pre-configured provider and call STS AssumeRole to obtain the target role session. SDK clients calling OSS/ECS/other providers must be initialized with a **refresh-capable STS credentials provider** or an equivalent session management layer.

Example business configuration in Spring Boot (no secrets stored):

```yaml
# application.yml: example configuration, property names are application-defined
cloud:
  alibaba:
    oss:
      bucket: commerce-media
      key-prefix: uploads/
    sts:
      target-role-arn: ${ALIYUN_TARGET_ROLE_ARN:}
      role-session-prefix: commerce-api
      refresh-skew-seconds: 180
```

This snippet is **not an active Spring Cloud Alibaba auto-configuration**; the application must map these properties to code or the provider in use. Also never hardcode `AccessKeySecret` in YAML, even separated by `prod` or `test` profiles.

### 7.1. Layered credential delivery architecture

```text
Spring Boot service
  -> BusinessService (e.g., upload image)
     -> OSS client
        -> RefreshingCredentialsProvider
           -> runtime role credentials (if used directly)
           -> or STS AssumeRole(target role)
              -> source credentials provider
```

Place refresh policy inside a shared credential provider layer; `uploadImage()` business logic does not need to know when a token expires. If the SDK manages credential rotation itself, avoid creating a new client for every HTTP request. Test the refresh flow using simulated clocks, short-lived STS responses, and transient failures.

### 7.2. Pseudocode for using STS in Java

```java
// Pseudocode showing operation order, NOT directly runnable Java SDK API.
var source = credentialProviderChain.forCurrentRuntime();
var assumeRole = stsProvider(source)
    .roleArn(configuredRoleArn)
    .roleSessionName("commerce-api-prod")
    .refreshBeforeExpiry();

var oss = ossClient()
    .endpoint(configuredOssEndpoint)
    .credentialsProvider(assumeRole)
    .build();

oss.putObject(configuredBucket, "uploads/image-42.jpg", imageBytes);
```

In real implementation, check the Alibaba Cloud SDK version and corresponding credential provider signatures. In production applications, endpoints and buckets must point to the designated environment, roles must have exact trust/permissions, requests to OSS must be signed with the session token, and uploads must restrict file type/size.

**STS differs from RDS authentication:** STS tokens authorize signing **Alibaba Cloud APIs** within the role's scope; they do not automatically replace the username/password or authentication mechanism of MySQL/PostgreSQL protocols. If an application connects to RDS, use the appropriate database authentication method and manage DB secrets separately.

## 8. Design pattern 1: backend issuing scoped OSS upload credentials

An e-commerce application wants to let users upload avatars/product images to OSS without passing long-term AccessKeys down to the browser.

```mermaid
sequenceDiagram
    autonumber
    participant U as Browser/mobile
    participant API as User-authenticated Backend
    participant STS as Alibaba Cloud STS
    participant OSS as OSS
    U->>API: Request file upload permission
    API->>API: Verify user, tenant, size, and prefix
    API->>STS: AssumeRole with bounded scope and TTL
    STS-->>API: Temporary credentials
    API-->>U: Credentials + permitted bucket/endpoint/prefix
    U->>OSS: Signed upload with SecurityToken
    OSS-->>U: Upload result
    U->>API: Confirm object key
    API->>API: Verify metadata, ownership, and business linkage
```

Mandatory principles:

1. **The user must be authenticated and authorized by the backend before requesting a token.** STS does not natively understand your product's per-tenant/per-user permissions.
2. Tokens may only write within the appropriate bucket and prefix, e.g., `uploads/tenant-42/user-17/`, without granting read/delete permissions for the whole bucket.
3. Restrict duration, scope, file size, content type, and token issuance rate limits. Enforcing size/content type may require policies, upload techniques, or backend verification depending on the OSS API; do not treat `PutObject` permission as automatically enforcing all constraints.
4. Deliver tokens only over HTTPS; never store them in persistent localStorage or logs. Browsers still face XSS risks, so keep permissions and TTL minimal.
5. Configure OSS CORS for the exact origins and methods actually needed; CORS is **not** an access authorization mechanism.
6. The server verifies the uploaded object before attaching it to an account/order, preventing object key spoofing or overwriting data belonging to another user.

**Alternative option:** the backend can issue a **presigned URL or policy-protected POST form** so the browser uploads directly without seeing STS credentials. Choose the model based on features, SDK, security limits, and upload experience; signed URLs are also time-bounded capabilities and must be protected.

## 9. Design pattern 2: cross-account AssumeRole for CI/CD pipelines

Suppose the `build-platform` account runs the pipeline, while the `commerce-prod` account owns the application. Requirement: the pipeline holds no long-term production AccessKeys and deploys only necessary resources.

```mermaid
flowchart LR
    PIPE["CI/CD in build-platform account"]
    SRC["Source principal or role"]
    STS["STS AssumeRole"]
    DST["Deploy RAM role in commerce-prod"]
    DEP["Deploy APIs / update allowed image, config"]
    AUDIT["Audit: who assumed role, which session, what changed"]
    PIPE --> SRC --> STS --> DST --> DEP
    STS -. "Log event when configured" .-> AUDIT
    DEP -. "Log operations when configured" .-> AUDIT
```

**Conditions to verify:**

- The production deploy role **trusts the exact** source principal; avoid overly broad trust of all principals from another account when unnecessary.
- The source principal is allowed `sts:AssumeRole` on the exact prod role. If using OIDC/federated identity, the role-assumption workflow and trust differ from traditional RAM credentials; configure the provider and verify claims.
- The target role grants only application deploy permissions and related status reads; do not implicitly permit modifying RAM, deleting RDS, opening public buckets, or altering networking.
- Testing, approval, account ID/region verification, artifact digest checks, and rollback procedures occur **before** the step that exercises production permissions.
- The session name includes a safe build/release identifier for investigations; auditing is enabled by account/region and stored in a protected location.

If integrating with a third-party vendor serving multiple customers, consider `ExternalId` alongside a trust condition to reduce **confused deputy** risks (an authorized party tricked into acting on behalf of the wrong customer). ExternalId does not replace assume-role permissions, is not a standalone token sufficient to access an account, and is not always necessary for internal pipelines.

## 10. Design pattern 3: roles for ECS, ACK, and serverless

| Runtime environment | Preferred way to receive permissions | What must be verified |
|---|---|---|
| **ECS** | Instance-attached RAM role and compatible credential provider | Role attached to right machine, metadata credentials protected, least privilege |
| **ACK/Kubernetes** | Workload/service-account identity mechanism, such as RRSA if cluster/SDK supports | Service account → role mapping, token projection, trust and namespace boundary |
| **SAE or managed app services** | Platform-supported role/service identity mechanism | Runtime permissions, credential provider type, and refresh behavior |
| **Function Compute** | Function/resource role with runtime-supported provider | Separate execution business role from function management permissions |
| **CI/CD outside Alibaba Cloud** | OIDC federation or AssumeRole via secure source credentials depending on integration | Audience/issuer, trust, short sessions, exact target deploy permissions |

Do not assume all platforms use the same metadata endpoint or the same role configuration API. Look up the exact identity mechanism for your runtime and version. If a role attached directly to the workload meets the need, adding another AssumeRole step in code may only add complexity and failure points.

In Kubernetes, do not place a shared AccessKey in a Secret across all namespaces merely to simplify deployment. Use proper workload authorization; Kubernetes RBAC and RAM are **two different authorization systems**, and both must be checked.

## 11. Systematic troubleshooting

| Symptom | Common cause | Investigation method |
|---|---|---|
| `AccessDenied` at AssumeRole | Trust policy rejects principal; missing `sts:AssumeRole`; condition unmet | Check source principal ARN, role ARN, trust, caller policy, and blocking policies |
| AssumeRole succeeds yet OSS returns `AccessDenied` | Role/session lacks `oss:PutObject`, bucket policy, or prefix mismatch | Check action/resource/condition, object key, and request logs |
| Token expires while running | No refresh, refresh too late, clock skew | Compare current UTC time with `Expiration`, inspect provider and refresh metrics |
| Request reports missing/invalid session token | Client uses only AK/SK without `SecurityToken`, or mixes sessions | Check credential adapter; always swap the entire tuple |
| Signature error | Wrong secret/token, endpoint, signing config, or clock skew | Check client config and time synchronization; never log secrets |
| Multiple STS errors under load | Calling AssumeRole per request, quota exhaustion, or throttling | Use cache/refreshing provider and backoff with jitter |
| Role works in dev but fails in prod | Different trust, ARN, account ID, resource/bucket policy | Compare minimal policies per environment and test with the real identity |
| Permission changes do not take effect as expected | Existing session, policy cache, or config propagation delay | Measure propagation, consult official docs, cap TTL, and follow incident procedure |

**Classify errors before retrying:**

- Connectivity/throttling/transient errors: bounded retry, exponential backoff, and jitter; alert if refresh is impacted.
- Authorization/wrong policy errors: stop pointless retry loops, return an appropriate error to callers, and request a reviewed permission fix.
- Expired credentials: refresh via provider; if a new session cannot be obtained, fail closed for privileged operations.
- Suspected leak: trigger incident response; never respond by silently increasing token lifetime or granting an admin role.

Specific error codes and detailed semantics may vary by API, SDK, and target service; look up `RequestId` and Alibaba Cloud error messages during investigation. Log at minimum `requestId`, operation type, safe role/session identifier, expiration timestamp, account/region, and result. **Never log `AccessKeySecret`, `SecurityToken`, or signing headers.**

## 12. Credential lifecycle security and incident response

### 12.1. Reducing risk before issuance

Name roles by function and environment: `commerce-upload-prod`, `commerce-readonly-prod`, `ci-deploy-prod`. Grant only needed actions/resources, cap session duration, and add trust conditions and session policies when appropriate. For multi-tenant uploads, the tenant prefix must be derived from the backend-authenticated identity, not blindly trusted from client-supplied strings.

The initial credential source must also be secure: instance/workload role, federated identity, or secret manager; if a long-term key is unavoidable for a legacy system, it must have lifecycle management, rotation, scoped permissions, and a replacement plan. Never place a prod account's source AccessKey in environment variables on dev machines.

### 12.2. Protection during use

- Keep temporary credentials in runtime memory or an appropriate provider, avoiding unintended writes to files, crash dumps, and logs.
- Restrict debug APIs, APM, exception serializers, or `toString()` methods from exposing credential objects.
- Use HTTPS/TLS and appropriate endpoints; protect metadata endpoints/identity tokens from unintended access via application code or SSRF.
- Do not pass credentials from backend to frontend unless it is an explicitly designed, scoped, and tested direct-authorization architecture.
- Collect metrics for **successful/failed refresh counts, STS latency, and seconds remaining until expiration**, without collecting token contents.

### 12.3. When credentials are exposed

1. Identify the leaked credential type: temporary STS or long-term source AccessKey; which role, which environment, which permissions.
2. Prevent further credential issuance from the compromised source, revoking/adjusting input permissions per incident response workflow.
3. Restrict risky access permissions (role policy, trust policy, or resource policies) and handle active sessions via **revocation/mitigation mechanisms supported by Alibaba Cloud**. Do not assume deleting a role or editing trust instantly invalidates every request from already-issued tokens.
4. Use audit logs to determine APIs called, resources accessed, network paths, and affected time window.
5. Restore secure source credentials/identity, issue new least-privilege permissions, verify data integrity, and add alerts and regression tests.

Limited lifetime shrinks the exploitation window, yet temporary credentials **remain valuable secrets** until they expire or become invalid.

## 13. Monitoring, auditing, and operational cost

AssumeRole is a critical control point of the identity system. Connect it with **ActionTrail**, application logs, CloudMonitor/SLS, or equivalent observability services per your chosen architecture. Whether events are sufficiently recorded depends on audit enablement, account/region scope, and retention policies.

An operations dashboard can track:

| Metric or trace | Meaning | Example alert |
|---|---|---|
| STS AssumeRole success/failure rate | Availability of the authorization path | Error spike over 5 minutes |
| Credential retrieval latency | Impact on cold starts/refreshes | p95 higher than measured baseline |
| Seconds remaining to expiration | Detects missed refreshes | Token near expiry unable to refresh |
| STS requests per second | Detects clients calling repeatedly or stampede bugs | Unusual spike relative to application traffic |
| AssumeRole calls into sensitive roles | Investigates privileged access | Prod role used outside deploy schedule |
| `AccessDenied` count at target resources | Misconfigured permissions or exploitation attempt | Deny rate increases by role/prefix |

Regarding cost, STS requests may be subject to usage limits/constraints and incur indirect costs due to retries, logs, or APIs enabled by the credentials; review current pricing schedules for each service rather than assuming zero cost. Calling STS on every HTTP request increases latency and throttling risk even at low request volumes.

## 14. Hands-on practice: issuing short-lived OSS upload permissions

**Context:** a Spring Boot application stores product images in OSS. APIs run in isolated dev/test/prod environments. Only the backend may request STS. Browsers may upload via signed URLs or prefix-restricted temporary credentials; never deliver long-term RAM AccessKeys.

### 14.1. Tasks

1. Identify the account, source role, and target role for the **test** environment. Write down clearly why dev/prod do not share roles or buckets.
2. Create role `commerce-upload-test` with a permission policy allowing only `oss:PutObject` in the test upload prefix of the test bucket. Specify the trusted principal in the trust policy.
3. Configure the source principal to only `sts:AssumeRole` this role. Test an AssumeRole request with a session name containing a test ID but no sensitive data.
4. Read the actual expiration value; test uploading an object inside the granted prefix and test out-of-scope operations such as writing to another prefix or deleting an object.
5. Integrate a credential provider into Spring Boot or a test client. Verify the token refreshes before expiration without logging secrets.
6. Simulate network errors during refresh, expired tokens, and missing `SecurityToken`; verify retry and alerting behavior.
7. Enable appropriate auditing, confirm session and operation traceability, and clean up test objects/roles via approved workflow.

### 14.2. Expected results table

| Test | Expectation |
|---|---|
| Authorized caller calls AssumeRole | STS returns all three credential fields and expiration |
| Untrusted caller or missing AssumeRole permission | Request is denied |
| Upload to right bucket and prefix | Succeeds if related OSS policies and settings allow |
| Delete object or upload outside prefix | Denied when lacking corresponding permissions |
| Client omits `SecurityToken` | Temporary authentication fails |
| Refresh before expiration | New session has new values and expiry; requests continue succeeding |
| STS transient error | Bounded retry occurs; no infinite loop and no fallback to admin key |
| Expired token unable to refresh | Privileged request fails safely, with message/metric |

**Testing note:** use test buckets and objects, avoiding real user data; never expose payloads containing credentials in screenshots, terminal logs, or reports.

## 15. Common misconceptions

| Misconception | Correct understanding |
|---|---|
| "Succeeding at AssumeRole gives full permissions." | Permissions at target resources are determined by role, session/resource policies, and guardrails. |
| "STS only needs AccessKeyId and AccessKeySecret." | Temporary sessions also include `SecurityToken` and an expiration timestamp. |
| "Temporary tokens work like OAuth refresh tokens." | STS temporary credentials do not have an OAuth-style refresh token mechanism; clients must acquire a new session via permitted flows. |
| "A role is like a RAM user with a fixed AccessKey." | A role is an assumable identity; session credentials are issued dynamically. |
| "If a role exists, the application must always call AssumeRole itself." | Many runtimes/SDKs support workload roles/providers that automatically obtain and refresh credentials. |
| "Limiting TTL alone makes it secure." | Permissions, trust, data scope, token storage, and auditing must all be constrained. |
| "Session policies allow temporary privilege escalation." | Session policies only restrict within permissions already granted to the role. |
| "STS tokens can be used as MySQL connection passwords on RDS." | STS is for cloud API authentication, not a default replacement for database protocol credentials. |
| "Changing a trust policy immediately invalidates all old tokens." | Verify session validity/revocation mechanisms and handle incidents per Alibaba Cloud guidance. |
| "Every AccessDenied error means a new token should be requested." | Distinguish token expiration from wrong policy, scope, or resource configuration. |

## 16. Review questions and design decisions

1. Why do short-TTL temporary credentials still need least-privilege permission scope?
2. How do trust policies and permission policies differ in a cross-account AssumeRole flow?
3. What are the roles of `RoleArn`, `RoleSessionName`, `DurationSeconds`, `Policy`, and `ExternalId`?
4. If STS returns a session with `Expiration`, what must a continuously running application do to avoid failures when the session expires?
5. Why should AssumeRole not be called at the start of every HTTP request? How should caching and refreshing be organized?
6. What error might a client encounter if it uses temporary AK/SK yet omits `SecurityToken`?
7. Design trust and permission policies for an account A pipeline deploying only one application into account B.
8. Why must the backend check user permissions before issuing an OSS upload STS token?
9. When should a role attached to ECS/ACK/Function Compute be used instead of storing a source AccessKey?
10. When token leakage is suspected, which sessions, issuance sources, logs, and permissions must be checked before recovery?

**Practical takeaway:** STS AssumeRole is the mechanism for obtaining a time-bounded RAM role session. A sound production design must combine **exact principal trust, restricted permission policies, auto-refreshing credential providers, environment isolation, token protection, and sufficient audit traceability**. That enables Alibaba Cloud applications to invoke services like OSS, ECS, and management APIs with only the required permissions for the required time, lowering risk during scaling, automated deployments, and long-term operations.
