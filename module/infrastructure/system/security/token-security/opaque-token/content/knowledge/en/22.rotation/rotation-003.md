# Client Secret Rotation

## Learning Objectives

After the **"Client secret rotation"** lesson in the **Rotation** chapter, you will be able to:

- Explain that a **client secret** is the authentication credential of a confidential OAuth Client with the Authorization Server (AS), distinct from an **opaque access token**, refresh token, and JWT signing key.
- Distinguish scheduled rotation (**planned rotation**) from **emergency revocation** when a secret is leaked, and why the two situations have different transition procedures.
- Design the secret lifecycle: **generate new secret → activate at AS → distribute securely → switch Client to new secret → verify → disable old secret → monitor and clean up**.
- Understand the conditions for implementing **zero-downtime rotation**, the limits of the dual-secret overlap phase, and options when the AS does not support multiple active secrets for the same client_id.
- Apply a secret manager, versioning, least privilege, auditing, multi-instance deployment, and rollback procedures without exposing credentials.
- Diagnose **invalid_client** errors at the token endpoint; distinguish them from **invalid_grant**, **invalid_token**, **insufficient_scope**, and opaque token verification errors via **RFC 7662 introspection**.
- Analyze the impact of client secret rotation on **issued access tokens, refresh tokens, grants, scopes, audiences, revocation, and caches**: which factors change automatically and which do not.
- Distinguish the OAuth Client's secret for requesting tokens from the **Resource Server's credential for calling introspection**, and plan rotation for both in an appropriate architecture.
- Write runbooks, test matrices, alerts, and incident response plans for safe secret rotation.

## 1. What is a client secret and why must it be rotated?

In OAuth 2.0, a **confidential Client** capable of keeping credentials secret may be issued a **client_id** along with a Client authentication method by the Authorization Server, for example **client_secret_basic** or **client_secret_post**.

System example:

- **Authorization Server:** auth.example.test.
- **Confidential Client:** billing-worker, running on the backend.
- **Resource Server:** payments-api.
- **Access token:** opaque Bearer token issued by the AS.
- **Client authentication:** billing-worker uses its client_id and client secret when calling the token endpoint.

**client_id** is an identifier; **client secret** is secret information used by the AS to verify whether the party calling the token endpoint is authorized to represent that Client. If the secret is leaked, an attacker can attempt to impersonate billing-worker and request access tokens within the scope allowed for the Client, depending on the grant and additional controls.

**Client secret rotation** is the process of replacing the old credential with a new credential, deploying it to the right Client, and then invalidating the old credential. The purpose is to **reduce the lifetime of an exposed secret**, enable replacement during an incident, and maintain stable token issuance capability.

> **Core principle:** Changing a secret **does not automatically change the Client's OAuth permissions**, nor does it **by default revoke issued access tokens or refresh tokens**. These are separate lifecycles and must be handled according to AS policy.

### 1.1. Four commonly confused types of credentials/data

| Component | Who owns/uses it? | Purpose | Does it change automatically when rotating the client secret? |
|---|---|---|---|
| **client_id** | Registered by the AS, used by the Client for identification. | Selects the Client record and policy. | **Usually no**, if it remains the same client registration. |
| **client_secret** | Confidential Client and AS. | Authenticates the Client at the token endpoint or corresponding required endpoints. | **Yes**, this is the object being replaced. |
| **Opaque access token** | Issued by the AS, held by the Client, and received by the RS. | Credential to call APIs; the RS verifies active/scope/audience. | **Not by default**; remains valid according to AS state and policy. |
| **Refresh token** | Issued by the AS, granted to and held by the Client. | Requests a new access token via the refresh grant when permitted. | **Not rotated/revoked by default**, but the refresh grant may require client authentication with the new secret. |
| **AS signing key/JWKS** | Used by the AS to sign tokens/responses; the RS may verify JWTs. | Proves the signature of signed data. | **No**; this has a separate key lifecycle. |
| **RS introspection credential** | Used by the RS to authenticate itself with the AS when introspecting. | Allows querying token status according to RFC 7662. | **Only changes if that credential itself is rotated**, not inherently tied to billing-worker's secret. |

If a Client uses **private_key_jwt** or **mTLS** instead of a client secret, the rotation method is rotating the corresponding **key/certificate**; one should not mechanically apply the client_secret string replacement procedure to every authentication method.

### 1.2. Opaque tokens do not contain the client secret

An opaque access token may look like a random string:

~~~text
access_token = opq_h4S9pX2rD8wQ6vN1kY3zM7tB5fL0cP
~~~

This is an illustrative value; there is no mandatory standard opaque token prefix. The Resource Server **does not use billing-worker's client secret to decrypt or verify the token**. In an introspection architecture, the RS communicates with the AS to receive trusted metadata.

Therefore:

- Secret rotation **does not alter the structure** of an opaque access token.
- Tokens issued before rotation **may remain active** if the AS has not revoked them or the tokens have not expired.
- If the goal is to invalidate tokens requested by an attacker, it is necessary to **revoke the tokens/grants/sessions** or apply another stateful mechanism, not just change the secret.
- The RS must still check **active, audience, scope, expiration, sender constraints (if any), and subject/object permissions**.

## 2. Why does a confidential client need a rotation plan?

A client secret can be leaked through common channels:

| Cause | Example | Consequence |
|---|---|---|
| Source repository | Secret is hardcoded and committed to Git. | Anyone with read access to code/history can obtain the credential. |
| Pipeline/CI-CD | Secret appears in build logs or artifacts. | A secondary operational environment can expose the secret. |
| Container/runtime | Secret is in environment/debug dumps collected outside proper scope. | Anyone with permission to read processes/containers can extract the secret. |
| Logging/tracing | Authorization header or token endpoint request body is logged. | The credential can be spread through observability systems. |
| Operators | Secret is sent via email/chat or stored in shared documents. | Loss of control over where the credential is copied. |
| Third-party compromise | A service, agent, or library with permission to read the secret is compromised. | An attacker can use the secret from an external environment. |
| Credential lives too long | No replacement schedule, owner, or runbook. | If leaked without detection, the exposure window is prolonged. |

**Scheduled rotation reduces the usable lifetime of an old secret**, but does not by itself prevent all abuse if an attacker has already used the secret to request still-valid tokens. It does not replace defense at the source: restricting secret read permissions, avoiding hardcoding, preventing log exposure, monitoring, and limiting scope/audience.

### 2.1. Two types of rotation requiring different policies

| Criterion | **Planned rotation** | **Emergency rotation** |
|---|---|---|
| Trigger | Scheduled, environment change, internal policy compliance. | Secret suspected leaked, exposed in logs/repo, unauthorized access detected. |
| Primary goal | Replace secret **without disrupting** token issuance. | **Stop the ability to use the leaked credential as early as safely possible**. |
| Overlap of old and new secrets | Can be allowed **short-term** for rolling deployment. | Usually must **disable the old secret early**, not maintain overlap solely for uptime. |
| Rollback to old secret | Conditionally possible if not suspected compromised and allowed by policy. | **Never** revert to a secret suspected of being compromised. |
| Impact on issued tokens | Does not automatically invalidate, unless AS policy dictates. | Must evaluate/revoke tokens or grants that an attacker may have used. |
| Coordination | Runbook, deployment schedule, audit/alerts. | Incident response, containment, revocation, log/issuer investigation, and impact verification. |

**There is no single mandatory cycle** such as 30/60/90 days in OAuth 2.0 itself. Organizations need to choose based on risk, system capabilities, Client type, credential lifetimes issued by the AS, and compliance policies.

## 3. Client authentication at the token endpoint

### 3.1. client_secret_basic

In the **client_secret_basic** mechanism, a confidential Client presents its credentials using HTTP Basic Authentication to the **token endpoint** over TLS. Condensed example:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <gia-tri-Base64-cua-client-id-va-client-secret-duoc-encode-dung>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=client_credentials&scope=payments%3Aread
~~~

HTTP Basic **Base64 is not secure encryption**; TLS is mandatory and headers must be protected from logs/traces. RFC 6749 Section 2.3.1 requires encoding client_id and client_secret according to **application/x-www-form-urlencoded** rules before forming the Basic string; do not simply concatenate arbitrarily when credentials contain special characters.

**The example above does not contain a real secret.** In production, let a vetted OAuth/HTTP library perform the encoding rather than manipulating Base64 manually with ad-hoc logic.

### 3.2. client_secret_post

An AS may support sending credentials in the form body:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&client_id=billing-worker&client_secret=<secret-form-encoded>
~~~

This method also requires TLS, but is easily exposed if systems log the **request body**. RFC 6749 permits this mechanism but discourages it compared to HTTP Basic when available. Prefer a method supported by the AS and approved by the organization, and do not assume a secret in the body is non-sensitive.

**Do not send the client secret in the query string**. URLs can leak into access logs, history, monitoring, proxies, and telemetry.

### 3.3. AS rejects old credential after rotation

When a Client still uses a disabled secret, the token endpoint may return an OAuth error:

~~~http
HTTP/1.1 401 Unauthorized
Content-Type: application/json
Cache-Control: no-store
WWW-Authenticate: Basic realm="oauth2-token"

{"error":"invalid_client"}
~~~

This is an **illustrative** response when the Client uses HTTP Basic; HTTP status codes and challenge details follow RFC 6749 rules and the actual AS. Requests using other authentication methods may receive other appropriate codes.

**invalid_client does not mean a user's access token is inactive.** It refers to **authentication of the party requesting a token**, not the state of a Bearer token at the Resource Server.

### 3.4. Not every OAuth Client can keep a secret

**Public clients** such as JavaScript SPAs or widely distributed mobile applications **cannot protect a static client secret like a confidential backend**. If a secret is embedded into a browser bundle or mobile binary, users can extract it; rotation only replaces one public value with another public value.

Public clients typically use **Authorization Code + PKCE** and corresponding controls, and must not be “promoted to confidential” merely by hardcoding a client_secret. For SPAs that need to keep tokens/credentials server-side, consider the **Backend-for-Frontend (BFF)** pattern.

## 4. Conditions for zero-downtime client secret rotation

Zero-downtime rotation means **valid token issuance requests continue to succeed** while Client instances transition from the old secret to the new secret. To achieve this, the AS and Client need clear mechanisms.

### 4.1. Does the AS support multiple active secrets?

Some Authorization Servers allow the same **client_id** to temporarily have:

~~~text
Client registration: billing-worker

Secret S1: active (old, cần ngừng sau cutover)
Secret S2: active (new, đang rollout)
~~~

The AS accepts **S1 or S2** during the transition window, allowing both old and new Client instances to obtain tokens successfully. Once all instances use S2, the AS disables S1.

**OAuth 2.0 does not require every AS to support two concurrent client secrets**. This is an implementation/product-specific feature, which may be managed via an admin console, management API, or a provider's secret-rotation endpoint.

If the AS only allows **one secret per client_id**, immediately replacing S1 with S2 can cause **invalid_client** errors for instances not yet updated. Verify AS capabilities before promising zero downtime.

### 4.2. Other conditions

1. **Secret manager** capable of distributing the new version securely without hardcoding.
2. **Inventory** knowing all Client instances, worker jobs, tenants/environments, cron tasks, and integrations using S1.
3. **AS registration** allowing S2 activation before cutover, or another approved rollout plan.
4. **Applications have a secret reload mechanism** or rolling restart without losing active sessions or running tasks.
5. **Observability paths** distinguishing token requests by credential version or deployment configuration, **without logging raw secrets**.
6. **Clear rollback policy**: when reverting to S1 is permitted, and when it is strictly forbidden.
7. **Timebound overlap** and automatic expiration of S1 so the old secret does not remain alive indefinitely.
8. **Scope limits for the same secret**: do not share the same credential across dev/staging/prod or multiple unnecessary Clients.

### 4.3. Diagram of two secrets in the transition window

~~~mermaid
sequenceDiagram
    autonumber
    participant Ops as Nhóm vận hành
    participant SM as Secret Manager
    participant AS as Authorization Server
    participant Old as Client instance cũ
    participant New as Client instance mới
    Ops->>AS: Tạo và kích hoạt S2, tạm giữ S1
    AS-->>Ops: Hai secret được chấp nhận theo policy
    Ops->>SM: Phân phối S2 vào secret version mới
    SM-->>New: Instance mới tải S2
    Old->>AS: Xin token bằng S1
    AS-->>Old: Token response thành công
    New->>AS: Xin token bằng S2
    AS-->>New: Token response thành công
    Ops->>Ops: Kiểm tra toàn bộ instance đã dùng S2
    Ops->>AS: Vô hiệu hóa S1
    New->>AS: Xin token bằng S2
    AS-->>New: Thành công
    Old->>AS: Một instance sót vẫn dùng S1
    AS-->>Old: invalid_client
~~~

**The diagram intentionally shows an error on a leftover instance**. Even in planned rotation, the work cannot be considered complete just because one instance succeeded in obtaining a token with the new secret.

## 5. Phased planned rotation runbook

### Phase 0 — Inventory and change preparation

Before generating S2, list:

- The exact **client_id/issuer/AS environment** of the Client to be rotated.
- **Token endpoints, grant types**, and Client authentication method in use.
- **Runtimes** using the secret: API instances, workers, scheduled jobs, BFFs, deployment pipelines, and external integrations.
- **Owners** authorized to change credentials at the AS, secret manager, and deployment.
- **Scopes/audiences** granted to the Client for post-rotation testing, without inadvertently expanding permissions.
- **Refresh token state** and active sessions/grants if the Client uses the refresh grant.
- **SLO/rollback plan** and impact severity if invalid_client occurs.

If S1 is used by multiple unmanaged applications, that is **architectural debt**: separate client registrations or access permissions per system to reduce the blast radius, rather than maintaining a permanent shared secret.

### Phase 1 — Generate S2 with entropy and a trusted source

Generate a **new independent secret using a CSPRNG** or let the AS generate it through a secure management mechanism. General requirement example:

~~~text
S1 = OLD_SECRET_VERSION_1 (giá trị đã được bảo vệ)
S2 = NEW_RANDOM_SECRET_VERSION_2 (tạo độc lập)

Không tạo S2 bằng:
    S1 + "-2026"
    SHA256(S1)
    timestamp()
    Math.random()
~~~

Predictable transformations from S1 are not a good rotation strategy. If S1 is leaked, S2 must be an **independent secret**. Depending on the AS, length, character set, or secret generation method may be constrained by the system; use strong entropy aligned with security standards and implementation requirements.

### Phase 2 — Activate S2 at the AS

If the AS supports multiple active secrets:

1. Create S2 in the record of the **exact client_id**.
2. Keep S1 during a **timebound** overlap phase if there is no evidence of compromise.
3. Verify the AS accepts S2 without changing scope, audience, redirect URI, or grant policy.
4. Ensure secrets/credentials from **staging are not accepted in production**.
5. Record an audit event: actor, timestamp, ticket/change ID, secret version; **do not log the secret value**.

**Do not assume the AS has a universal standard rotation API**. [RFC 7592](https://www.rfc-editor.org/rfc/rfc7592) describes dynamic Client registration management when supported, but does not guarantee every AS has dual-secret overlap or the same management endpoint. Follow the interface and procedure supported by the provider.

### Phase 3 — Distribute the new secret securely

A secret manager model:

~~~yaml
# Pseudoconfiguration minh họa, không phải file triển khai thật
oauthClient:
  clientId: billing-worker
  tokenEndpoint: https://auth.example.test/oauth2/token
  authMethod: client_secret_basic
  secretRef:
    path: secret/prod/oauth/billing-worker
    version: "S2"
~~~

The application loads the value of **S2 from the secret vault at runtime**. Source/config files should only contain **non-sensitive references and versions**.

Restrictions:

- Do not put S2 into Git, container images, frontend bundles, or publicly exposed config files.
- Do not transmit S2 via plaintext chat/email/tickets.
- Do not print S2 for “debugging” and do not store credentials in CLI shell history.
- Do not share one secret across multiple environments.
- Restrict read access to S2 to the **exact runtime/service identity**, and audit access.
- Avoid using environment variables as an excuse to ignore crash dump, debug endpoint, or process inspection risks; evaluate according to your threat model.

### Phase 4 — Rolling deploy and canary

First update a small group of Client instances and verify:

- S2 loads successfully from the secret manager;
- The token endpoint accepts S2 and grants remain valid;
- The token response has the expected type, scope, and resource;
- New opaque tokens call the RS successfully after introspection;
- No unexpected increase in invalid_client/invalid_grant errors;
- Unmigrated instances can still operate using S1 **within the approved overlap**.

If stable, roll out to the remaining instances. A system with weekly cron jobs is easily forgotten: that job may only discover S1 was disabled on its next scheduled run. Inventorying and simulating/testing infrequently run jobs is a critical requirement.

### Phase 5 — Quantify the cutover process

Do not treat “90% of deployments updated” as sufficient. Verify:

- All pods/VMs/workers/crons have been deployed with version S2;
- Long-running jobs have reloaded the secret or been drained/restarted per policy;
- All required regions/tenants/environments have switched;
- Token requests succeed via S2 across actual grants;
- No requests still use S1 over a reasonable observation window;
- The secret manager no longer has old aliases pointing to S1 on workloads not yet switched;
- Owners confirm cutover/rollback criteria are clear.

If the AS provides metrics on the **credential version used**, record by version ID or a secure internal hash without logging raw credentials. If the AS does not expose the secret version, inferences from deployment/telemetry must be evaluated cautiously without claiming certainty for something unmeasured.

### Phase 6 — Disable S1 and close the overlap window

Once cutover conditions are met, the AS **revokes/disables S1** and keeps S2 active. Next:

1. Verify S1 **is no longer accepted by the AS** via a dedicated test in a controlled environment, strictly without logging the secret.
2. Verify S2 still obtains tokens successfully.
3. Monitor invalid_client across all Clients and remaining schedules.
4. Revoke read permissions for S1 from the secret manager, and clean up stale configs, old versions, and backups per retention policy.
5. Record the change/audit result and the S1 disablement timestamp.

**Disabling S1 does not automatically revoke tokens already issued with S1**. If the goal is solely planned rotation, previously valid tokens may continue serving APIs until the AS deems them inactive.

### Phase 7 — Post-check and preparation for the next rotation

Record the current version, secret expiry/policy, owner, runbook, incidents encountered, missed integrations, and drill plan. Avoid keeping documents containing secret values; recording version identifiers and audit references is sufficient.

## 6. When the AS does not support two active secrets

Not every AS allows S1 and S2 to operate in parallel. If replacing credentials in a **single active secret** model, the process requires tighter coordination:

~~~text
Trước cutover:
   AS chấp nhận S1.
   Client instances dùng S1.

Tại cutover:
   AS chuyển sang S2.
   Client instances phải dùng S2.

Instance chưa được đổi:
   Gọi token endpoint bằng S1 -> invalid_client.
~~~

Design options:

| Option | When suitable | Trade-off |
|---|---|---|
| **Coordinated maintenance window/cutover** | Single Client with few instances; brief token issuance disruption acceptable. | Brief window of invalid_client errors if not strictly synchronized. |
| **Runtime config change synchronized with AS** | Platform has a sufficiently reliable atomic cutover mechanism. | Hard to achieve strictly across multiple nodes/regions; requires testing. |
| **Second client registration** | AS allows adding a new client_id with the same approved permissions. | Not equivalent to rotating a single client_id's secret; access/refresh tokens and grants may be tied to the old Client. |
| **Switch Client authentication method** | Capable of using private_key_jwt/mTLS for long-term needs. | Requires AS support, key/certificate management, and a separate migration. |

**Do not assume refresh tokens issued for the old client_id can be used by the new client_id.** Per OAuth, refresh tokens are typically bound to the Client they were issued to; changing Client ID may require re-authorization or an AS-supported migration plan.

If zero downtime cannot be achieved, communicate the impact window and choose an appropriate schedule; **do not keep S1 forever just to hide a lack of rollout capability**.

## 7. Emergency rotation: suspected client secret leak

**Emergency rotation** has a different goal from planned rotation: it must **prevent the suspected leaked credential from continuing to be used** as quickly as possible, even if availability impact must be accepted.

Example: billing-worker's S1 appears in broadly accessible logs or a public source repository. It is impossible to know for sure whether an attacker has already copied S1, so it must be treated as a compromised credential according to the organization's risk level.

### 7.1. Incident response sequence

1. **Confirm scope:** client_id, issuer, production/staging environments, services sharing S1, granted scopes, audiences, grant types, and potential exposure window.
2. **Stop further use of the old secret:** disable S1 at the AS as soon as feasible; consider temporarily locking the Client if S2 is not ready and risk is high.
3. **Generate an independent S2:** use CSPRNG/AS-managed secret generation; do not derive S2 from S1.
4. **Distribute S2 via protected channels:** authorized runtimes only, audit access; replace exposed configuration copies.
5. **Evaluate issued access tokens:** there may be tokens requested by an attacker using S1 before disablement.
6. **Evaluate refresh tokens/grants:** depending on incident severity, revoke at-risk grants/refresh tokens or apply AS-supported measures.
7. **Check RS/AS caches:** if tokens were revoked, the Resource Server may still hold active introspection cache results within the TTL; calculate the risk window and use invalidation if implemented.
8. **Collect evidence safely:** log token issuance metadata, client_id, IP/actor risk, scope, audience, timestamps, request correlation IDs; do not copy secrets into reports.
9. **Recover and post-review:** verify S1 fails, S2 succeeds, scope of abuse is addressed; remediate the original leak source.

Do not declare **“done because the secret was rotated”** before evaluating tokens that may have been issued to an attacker.

### 7.2. When must overlap not be kept?

If **S1 is known or suspected to be leaked**, a phase where the AS accepts S1 and S2 in parallel extends the time an attacker can use S1. Therefore:

- Prioritize **disabling S1 immediately** according to incident severity.
- If the Client cannot yet move to S2, **accept controlled token issuance errors** or shut down the at-risk service rather than keeping a leaked credential active.
- Do not configure automatic fallback from S2 to S1.
- Do not retain S1 for rollback using the same mechanism as planned rotation.
- It may be necessary to **lock the client registration completely**, restrict grants/scopes, or cut off the token endpoint route per security policy.

Decisions on load shedding and availability must be documented by the security owner, rather than letting an application error branch automatically reactivate S1.

### 7.3. Secret exposed in a repository

Removing the secret line from the current commit **is not enough** because the secret may still exist in Git history, artifacts, forks, or CI caches. The decisive action is to **revoke the secret at the AS**, then replace it and audit where copies exist.

If cleaning repository history, S1 must still be considered leaked and already needing revocation; rewriting history cannot guarantee that anyone who previously downloaded the repository will forget the secret.

## 8. How does secret rotation affect opaque access tokens?

This is the most important point within the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module: the client secret belongs to **Client authentication to request tokens**, whereas an opaque access token has its **own issuance/authorization/verification lifecycle**.

### 8.1. OAuth and introspection flow

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Confidential Client
    participant AS as Authorization Server
    participant TS as AS Token Store
    participant RS as Resource Server
    C->>AS: POST /token + client authentication bằng S1
    AS->>AS: Kiểm tra S1, grant và scope/audience
    AS->>TS: Persist Token A, trạng thái active
    AS-->>C: Opaque Access Token A
    C->>RS: Bearer Token A
    RS->>AS: Introspection Token A, RS authentication riêng
    AS->>TS: Tra cứu Token A
    AS-->>RS: active=true, aud/scope/exp theo quyền RS
    RS-->>C: Kết quả API theo policy
    Note over C,AS: AS xoay S1 thành S2
    C->>AS: POST /token + client authentication bằng S2
    AS->>TS: Persist Token B
    AS-->>C: Opaque Access Token B
    C->>RS: Bearer Token B
    RS->>AS: Introspection Token B
    AS-->>RS: active=true và metadata của Token B
~~~

After rotation, **Token A is not automatically inactive**; **Token B does not automatically have new or broader scopes**. Both must be evaluated by the AS according to current state and checked by the RS for audience/scope.

### 8.2. State comparison

| Subject | Before rotation | After planned rotation | After emergency rotation, policy-dependent |
|---|---|---|---|
| S1 | Accepted. | No longer accepted after overlap. | Must be disabled as early as aligned with risk. |
| S2 | Does not exist or not yet active. | Accepted. | Used if distributed securely and not exposed via the same leak source. |
| client_id | billing-worker | Remains billing-worker if same registration. | May remain, or be locked/registration replaced if isolation is needed. |
| Issued Access Token A | May be active. | May remain active until expiration or revocation. | May need revocation due to suspected attacker possession. |
| Issued Refresh Token R | May still be usable. | Depends on grant and client authentication; not auto-rotated. | May require revoking the grant/family or reauthorization. |
| AS token store | Holds Token A record. | Adds Token B; state of A follows policy. | Revoked/grant state changes when AS executes response actions. |
| RS introspection cache | May cache active for A. | Cache does not invalidate itself just because S1 is deleted. | May require invalidation/short TTL to shorten revocation lag. |

### 8.3. Do not use client secret to verify tokens at the RS

A Resource Server should not implement logic like:

~~~text
if request.headers["X-Client-Secret"] == configuredSecret:
    allowProtectedApiRequest()
~~~

This is not a valid way to verify an opaque access token and creates yet another place to expose the secret. The RS must receive the access token over an appropriate channel, query the AS/introspection or use a trusted verification source, and then check permissions.

Similarly, replacing S1 **does not require every RS to update a shared secret to “decrypt new tokens”**. Opaque tokens do not necessarily have a signature or format that the RS decrypts using a client secret.

### 8.4. Scope and audience do not increase with rotation

Suppose billing-worker previously had:

~~~json
{
  "active": true,
  "client_id": "billing-worker",
  "scope": "payments:read",
  "aud": ["payments-api"]
}
~~~

After S2 is used at the token endpoint, the AS still evaluates grants/policies. There is no rule that using a “newer” secret grants additional **payments:refund** or another audience.

**Client credential rotation is replacing a credential; it is not a privilege escalation procedure.** If scope/audience needs to change, that is a separate authorization change requiring testing and approval.

### 8.5. Revocation lag at the RS

Example:

~~~text
10:00:00 RS introspect Token A, cache active trong 30 giây.
10:00:05 AS xác nhận S1 bị lộ, vô hiệu S1.
10:00:06 AS thu hồi Token A.
10:00:10 RS còn cache Token A active theo TTL.
10:00:30 RS cache hết hạn, hỏi AS, nhận active=false.
~~~

Even if secret S1 is disabled at 10:00:05 and the AS revokes A at 10:00:06, the RS **may continue accepting Token A within an approved cache window**.

Systems must measure **AS propagation, AS cache, gateway, RS instances, invalidation time, and in-flight requests**. Changing the secret does not immediately resolve tokens still being permitted from stale caches.

## 9. What about refresh tokens during client secret rotation?

A refresh token and a client secret are two different credentials. Confidential Clients typically must **authenticate themselves** when using the refresh token grant. This creates a common point of confusion:

~~~text
Client có Refresh Token R1 (cấp khi S1 còn dùng).
AS đã chuyển Client authentication sang S2.

POST /token:
    grant_type=refresh_token
    refresh_token=R1
    client_authentication=S2
~~~

If the AS keeps the same client_id, the refresh grant remains valid, and the AS accepts S2, using R1 **may** remain valid depending on policy. Not every system forces a Client to obtain a new refresh token solely because the client secret changed.

### 9.1. Client secret rotation differs from refresh token rotation

| Property | **Client secret rotation** | **Refresh token rotation** |
|---|---|---|
| Target replaced | Authentication credential of a confidential Client with the AS. | Refresh token of a grant/session. |
| Managing party | AS/Client registration and the Client's secret manager. | AS/token endpoint and the Client's token storage. |
| Trigger condition | Planned or emergency security rotation. | When a refresh token is used, if the AS supports rotation. |
| Protects against | Abuse of an old secret to impersonate the Client when requesting tokens. | Refresh token replay/reuse via AS detection mechanisms. |
| Makes old access tokens inactive? | Not automatically. | Not automatically, unless AS policy dictates. |
| Error when using old credential | Typically invalid_client. | Typically invalid_grant; may revoke the token family on reuse. |

**Do not confuse** the event of billing-worker switching S1 → S2 with a user rotating refresh token RT1 → RT2.

### 9.2. Concurrent rotation failures across two layers

If an organization simultaneously:

- Changes client secret S1 → S2;
- Rotates refresh token RT1 → RT2;
- Deploys a multi-instance BFF;

there is a risk that instance A uses S2 with RT2, instance B uses S1 with RT1, and instance C has updated to S2 while holding an outdated RT1. **Secret version** and **refresh-token family/generation** must be kept separate, with coordinated cutover and consistent token bundle storage.

**Do not handle invalid_grant by unconditionally rolling back the client secret.** invalid_grant may indicate a reused or expired refresh token or a revoked grant; rolling back the secret will not restore access and can dangerously reopen S1.

## 10. Does the Resource Server's introspection credential need rotation?

Yes, **if the RS uses a credential to authenticate with the AS** at the introspection endpoint. However, this is a **different account/Client registration or role** compared to billing-worker in the example.

Suppose:

~~~text
billing-worker:
    client_id = billing-worker
    secret    = S1 / S2
    purpose   = xin access token cho payments-api

payments-api:
    introspection_client_id = payments-rs
    introspection_secret    = R1 / R2
    purpose                 = truy vấn trạng thái opaque token
~~~

Rotating S1/S2 does not require payments-api to change R1/R2. Conversely, if **introspection credential R1 is revoked while the RS is not yet using R2**, the RS may fail to introspect any token even though Clients are presenting valid access tokens.

### 10.1. HTTP 401 in two completely different directions

| Error source | Caller | Cause | What may be concluded |
|---|---|---|---|
| **AS token endpoint** returns 401 invalid_client | billing-worker requesting a new token | Secret S1 expired or invalid Client auth. | **Client authentication failed**; do not automatically conclude issued tokens are inactive. |
| **AS introspection endpoint** returns 401 | payments-api introspecting | RS credential R1 is wrong/expired or AS rejects the caller. | **RS lacks a trusted token result**; do not infer the access token is inactive. |
| **RS** returns 401 invalid_token to billing-worker | Client calling payments-api | Token rejected by RS after validation. | Token is invalid/expired/revoked/wrong audience in the RS context. |
| **RS** returns 403 insufficient_scope | Client calling a privileged endpoint | Token is active but lacks required scope. | Not a client secret error; requires permission policy review. |

**When introspection fails because the RS credential was mis-rotated**, the RS must **fail closed** when no valid cache exists, typically returning a dependency error such as 503 rather than mislabeling it as invalid_token for the user.

### 10.2. Procedure for rotating the introspection credential

- Create version R2 in the AS configuration for the exact RS caller.
- Distribute it to RS/gateways authorized to introspect; do not put it into browsers or regular Clients.
- Directly test introspection for an active token and an inactive token.
- Verify the AS returns metadata matching **the current RS caller's policy**, without leaking token data belonging to other RSs.
- Rolling deploy all RS instances/regions; monitor 401/403 at introspection and 503 at the API.
- Disable R1 after cutover (or immediately if suspected leaked).
- Verify inactive tokens remain blocked and audience/scope are still fully checked.

**Do not let the RS “temporarily skip introspection” when failing to rotate the secret in time**, as doing so turns a system authentication error into an authorization vulnerability.

## 11. Managing secret versions and multi-instance deployment

### 11.1. Reference configuration

A model can store a **reference** to the secret in deployment config:

~~~yaml
oauth:
  issuer: https://auth.example.test
  client_id: billing-worker
  token_endpoint: https://auth.example.test/oauth2/token
  token_endpoint_auth_method: client_secret_basic
  client_secret:
    provider: secret-manager
    path: prod/oauth/billing-worker/client-secret
    version: "2"
  resource: https://api.example.test/payments
  scopes:
    - payments:read
~~~

This is only an **illustrative configuration**. Do not put a plaintext secret value in the client_secret field inside YAML source, and do not mix secrets between staging and production.

### 11.2. Version and readiness

A service can safely report status **without exposing the secret**:

~~~json
{
  "service": "billing-worker",
  "deploymentVersion": "2026.12.05-rc3",
  "oauthCredentialVersion": "S2",
  "tokenEndpointProbe": "pass",
  "issuer": "auth-prod",
  "resource": "payments-api"
}
~~~

This is an example of observability data; management endpoints should not be exposed publicly or leak internals to the Internet. A **Version ID** is not a secret, but should still only be displayed in access-controlled monitoring.

A useful probe is a real token request within a small scope allowed by the AS and verifying the token response **without logging the access token**. If probing every instance is not possible, reliable telemetry and policies for checking infrequently run jobs are needed.

### 11.3. Rollback plan for planned rotation

If rolling out S2 causes errors but there is no evidence of S1 compromise:

1. **Do not destroy S1 immediately when starting the canary.**
2. Pause the rollout and triage the error (config, credential, token endpoint, scope, network).
3. If policy permits, revert failing instances to S1 within the short overlap window to keep the service running.
4. Fix the configuration and verify S2, then resume cutover.
5. Update the S1 disablement milestone, still keeping a **mandatory deadline** to avoid prolonging it indefinitely.

If S1 is **suspected leaked**, rolling back to S1 **is no longer permitted** as a recovery measure. S2 must be used, or the service must be degraded safely.

### 11.4. Do not use uncontrolled automatic fallback

Code such as:

~~~text
try secret S2
if invalid_client:
    retry with S1 forever
~~~

can turn the old secret into a **persistent backdoor**, hiding broken rollouts and undermining the purpose of rotation.

If fallback is truly needed during **planned overlap**, it must be bounded by time, count, context, versioned logs, and a flag to disable it permanently after cutover; **do not allow fallback during a secret leak incident**.

## 12. Token manager pseudocode example during rotation

The pattern below is for a **confidential backend**. The secret is loaded from a secure secret vault; never send it out to a Client/browser.

~~~text
getAccessToken(context):
    cached = tokenCache.get(context)
    if cached exists and cached.hasSafeRemainingLifetime():
        return cached.accessToken

    // Cache miss hoặc token gần hết hạn.
    // Shared lock/single-flight có thể cần trên mỗi client+resource+scope.
    version = approvedCredentialVersionFromDeployment()
    secret = secretManager.getSecret(
        path = configuredClientSecretPath,
        version = version
    )

    response = tokenEndpoint.request(
        grant = permittedGrantForContext(context),
        client_id = configuredClientId,
        client_secret = secret,
        authentication_method = "client_secret_basic",
        resource = context.resource,
        scopes = context.allowedRequestedScopes,
        TLS = verified,
        timeout = finite
    )

    if response.error == "invalid_client":
        emitAlert("oauth_client_auth_failure", version)
        // Không tự fallback sang secret cũ sau cutover/compromise.
        failWithConfigurationOrCredentialError()

    if response.error == "invalid_grant":
        handleGrantOrRefreshTokenFailureSeparately()

    if response.isTemporaryError():
        retryWithBoundedBackoffOnlyWhenSafe()

    validateTokenResponse(response)
    // Không log access_token/refresh_token.
    tokenCache.store(context, response, boundedLifetimePolicy)
    return response.access_token
~~~

**This is pseudocode** and does not fully handle refresh token race conditions, retries with ambiguous outcomes, certificates/mTLS, session changes, or AS metadata security. In production, use an appropriate OAuth library and specific AS policies.

**Do not treat the AS returning a token as a conclusion that the API allows the request.** The RS still introspects the opaque token and enforces audience/scope/business permissions.

## 13. Operational observability and alert thresholds

A rotation can look “successful” on the AS screen while failing on an intermittently running workload. Measurement across multiple layers is needed.

| Metric | Source | Purpose |
|---|---|---|
| **Token endpoint invalid_client rate** | AS, Client token manager | Detect instances using an old/wrong secret. |
| **Token issuance success rate** | AS/client per version | Verify S2 works across grants. |
| **Secret version rollout coverage** | Deployment/secret manager | Know which runtimes are not yet using S2. |
| **Last use of S1 (if AS supports)** | AS audit by credential version | Decide when to disable S1. |
| **Refresh token invalid_grant rate** | AS/Client | Detect separate grant/rotation errors and avoid blaming the secret. |
| **Introspection 401/403** | AS/RS | Detect mis-rotated RS credentials. |
| **API 401/403/503** | RS | Distinguish invalid token, insufficient scope, and unavailable dependency. |
| **AS latency and 429/5xx** | AS/infra | Avoid blaming AS overload on the secret. |
| **Token revocation visibility lag** | AS/RS test | Measure time for RS to recognize a revoked token after an incident. |
| **Unexpected issuance after cutoff** | AS audit | Verify no tokens are issued with a disabled credential. |

### 13.1. What audit data is needed and not needed

Should record:

- client_id, issuer/environment, credential **version ID**, grant type, and timestamp;
- request correlation ID, outcome success/invalid_client/5xx;
- deployment ID, runtime/region, cutover and S1 disablement timestamps;
- scope/audience category when permitted and needed for abuse investigation;
- approver, ticket/incident ID, revocation scope after compromise.

**Do not log S1/S2 values, raw access tokens, refresh tokens, Authorization headers, or token endpoint request bodies containing secrets**. Restrict audit access and retention duration according to data policy.

### 13.2. Distinguishing three failure cause groups

1. **Wrong client secret:** AS returns invalid_client at the token endpoint; check secret version, Client auth method, issuer/client_id, and change time.
2. **Wrong refresh/grant:** AS returns invalid_grant, which may be a reused/expired refresh token or invalid grant.
3. **Opaque token validation failure:** RS may receive active:false or hit introspection errors; check revocation, expiration, audience, scope, RS caller credential, and cache.

Each group requires different action. **Changing the client secret again will not fix an RS request lacking scope**, nor will it fix a token expired due to AS-set expiry.

## 14. Case study: zero-downtime client secret rotation for billing-worker

### Context

A company has a payment system:

- **AS:** auth.example.test.
- **Confidential Client:** billing-worker, with 12 instances running across two regions.
- **RS:** payments-api, protecting payment-viewing APIs.
- **Grant:** client credentials.
- **Granted scope:** payments:read.
- **Audience:** payments-api.
- **Access token:** opaque Bearer token living for 10 minutes.
- **RS introspection cache:** maximum TTL of 15 seconds and not exceeding exp.
- **Secret manager:** stores versions S1/S2, granting read access only to billing-worker's service identity.
- **AS:** supports two active secrets simultaneously for a configurable duration.

**Requirement:** planned rotation without causing a significant spike in token issuance errors; after cutover, the AS must not accept S1. These are **exercise assumptions**, not standard OAuth configurations.

### Illustrative rotation schedule

| Time | Step | Verification |
|---|---|---|
| **09:00** | Check all 12 instances, cron jobs, environments, and permissions. | Complete inventory; AS and secret manager ready. |
| **09:05** | AS creates and activates S2 while S1 remains accepted. | Token endpoint probe with S2 succeeds without exposing secret. |
| **09:10** | Secret manager publishes version S2, canary 1 instance. | New token has expected audience/scope; RS introspection succeeds. |
| **09:15** | Roll out remaining 11 instances via rolling deployment. | No increase in invalid_client; each instance reports version S2. |
| **09:30** | Check long-running jobs, regions, and S1 call counts. | No expected workloads still using S1. |
| **09:40** | AS disables S1. | Controlled negative probe S1 fails, S2 succeeds. |
| **09:45** | Post-check, clean up S1 references, and update audit. | Normal token issuance; no S1 remaining in runtime. |

**Access tokens requested by S1 at 09:39 may still exist and remain valid until 09:49** if the AS has not revoked them. Stopping acceptance of S1 at 09:40 only prevents creating **new access tokens using S1**, and does not by default make existing tokens inactive.

### End-to-end testing after cutover

1. billing-worker uses S2 to request an opaque access token with client credentials.
2. AS returns a token with policy-compliant lifetime and scope.
3. billing-worker calls payments-api with the Bearer token.
4. payments-api introspects the token using **the RS's own credential**, receiving active:true and permitted audience/scope.
5. payments-api continues checking tenant, data permissions, and action; returns 200 if sufficient.
6. Test S1 at the token endpoint in a controlled environment: receives invalid_client.
7. Revoked or expired tokens remain rejected at the RS; rotation does not weaken security checks.

### What if S1 is found still in use after 09:40?

Do not re-enable S1 immediately. Locate the leftover workload via deployment version, AS audit, and token request timestamps; fix the secret reference or restart the exact instance. If this is a planned rotation with no signs of compromise, any decision to roll back or extend overlap (if possible) must go through change control. If it is an emergency rotation, **do not re-enable S1**.

## 15. Case study: secret leaked in logs and revocation scope

Another scenario: billing-worker's S1 was written to broadly accessible debug logs. An unauthorized party may have used S1 to request `payments:read` tokens.

### Decision sequence

~~~mermaid
flowchart TD
    A["Phát hiện secret S1 nghi bị lộ"] --> B["Khoanh vùng client_id, issuer, môi trường, scope"]
    B --> C["Ngừng chấp nhận S1 tại AS"]
    C --> D["Tạo/phân phối secret S2 độc lập"]
    D --> E["Khôi phục Client xin token bằng S2"]
    E --> F{"Có nguy cơ attacker đã xin access/refresh token?"}
    F -->|"Có / không loại trừ"| G["Đánh giá revoke token/grant/phiên và sự kiện bất thường"]
    F -->|"Không đủ bằng chứng bị dùng"| H["Đánh giá phạm vi theo incident policy"]
    G --> I["Kiểm tra AS state + RS cache/revocation lag"]
    H --> I
    I --> J["Xác minh S1 thất bại, S2 thành công, API policy còn nguyên"]
    J --> K["Làm sạch nguồn lộ, audit và hậu kiểm"]
~~~

**Trade-off:** If there is no way to distinguish attacker-requested access tokens from legitimate tokens, the AS may need to perform a **broader** revocation (e.g., grants/tokens associated with the Client during the exposure window). This impacts active workloads, whereas ignoring issued tokens can leave access open to the attacker.

### What must be measured after the incident

- Time window during which the secret could have been exposed;
- Anomalous token requests for the affected client_id;
- Maximum scope and audience that could have been abused;
- Access tokens issued during the risk window and their maximum lifetimes;
- Which refresh tokens/grants remain usable;
- Time from S1 disablement until revoked tokens are no longer accepted by the RS;
- Whether the token/credential appears in other logs, backups, or analytics systems;
- Whether the AS/RS accidentally logged the secret when running negative probes.

**Do not publish reports containing raw tokens or secrets**. Use internal identifiers, versions, and redacted metadata instead.

## 16. Client secret rotation operational checklist

A practical checklist that can be used before, during, and after the change:

### Before rotation

- [ ] Identify the exact client_id, issuer, environment, and grants/endpoints used.
- [ ] Confirm the Client is **truly confidential**, not an SPA/mobile app embedding a secret.
- [ ] Confirm whether the AS supports **dual-secret overlap**.
- [ ] Specify planned or emergency rotation; assess whether S1 rollback is allowed.
- [ ] Inventory all instances, jobs, regions, integrations, and owners.
- [ ] Verify the secret manager, read permissions, audit, and how secrets are reloaded.
- [ ] Prepare S2 from a trusted CSPRNG/AS source, independent of S1.
- [ ] Prepare metrics for token endpoint invalid_client, success rate, and credential version.
- [ ] Prepare opaque token tests at the RS with real audience/scope.
- [ ] Plan handling of refresh tokens/grants and issued tokens if compromise is detected.

### During rotation

- [ ] Activate S2 at the right AS and client registration.
- [ ] Distribute S2 without going through source/repos/tickets containing plaintext secrets.
- [ ] Canary before full rollout.
- [ ] Test the token endpoint with the actual client authentication method.
- [ ] Distinguish invalid_client from invalid_grant, 5xx, and network errors.
- [ ] Verify new tokens are introspected by the RS and fully checked for permissions.
- [ ] Roll out to all instances, crons, tenants, and regions.
- [ ] Do not automatically fall back to S1 indefinitely.
- [ ] For emergencies, disable S1 early per policy even if service degradation is required.

### After rotation

- [ ] AS has disabled S1; negative probe yields rejection.
- [ ] S2 continues succeeding across all workloads.
- [ ] No configurations or secret aliases pointing to S1 remain in active runtimes.
- [ ] At-risk refresh tokens/grants and access tokens have been evaluated/revoked if needed.
- [ ] RS introspection credentials were not mistakenly changed or broken by rotation.
- [ ] Revocation visibility lag at the RS is within the approved SLO.
- [ ] Logs, metrics, and traces contain no secrets or raw tokens.
- [ ] Audit includes actor, timestamp, version, scope, and post-check.
- [ ] Clean up old S1 versions/backups per retention and secret-handling policy.

## 17. Client secret rotation test matrix

| Scenario | Expectation |
|---|---|
| **AS accepts S1 before rotation** | Token endpoint operates according to registered Client permissions. |
| **AS accepts S2 during planned overlap** | New instances obtain tokens successfully. |
| **Old instances still use S1 during overlap** | Works until the AS disables S1 per policy. |
| **AS has disabled S1** | Requests using S1 are rejected, typically invalid_client. |
| **S2 remains active after cutover** | Requests using S2 obtain tokens successfully. |
| **Canary uses wrong Client ID even with another version's valid secret** | AS rejects; secrets from another registration do not work. |
| **Secret manager lacks read permission for S2** | Client reports a configuration error, does not print the secret, and does not skip authentication. |
| **An infrequently run cron job still uses S1** | Detected via inventory/testing, updated before cutover or accepted as controlled failure. |
| **Secret contains special characters** | Standard HTTP Basic/form encoding applied; requests do not fail due to parser issues. |
| **Token endpoint is slow or returns 5xx** | Appropriate bounded retry/backoff, not misclassified as invalid_client. |
| **Token endpoint returns invalid_client** | Classify credential/registration/auth method; do not change scope to “fix” it. |
| **Token endpoint returns invalid_grant on refresh** | Investigate RT/grant; do not unconditionally roll back the secret. |
| **Refresh token remains valid after S1→S2 switch** | Can be used with S2 per AS policy/same client_id; do not assume automatic revocation. |
| **AS supports only one secret** | Planned cutover; do not promise dual-secret zero downtime. |
| **New Client ID used in place of old Client ID** | Re-check grants, refresh token binding, and resource/scope; do not treat as merely changing a secret. |
| **Secret S1 suspected leaked** | Disable S1 early, no rollback to S1, evaluate issued tokens. |
| **Attacker requests opaque token with S1 before S1 is locked** | That token may still be active if not revoked; AS/RS must handle state separately. |
| **S1 disabled while already-issued Token A remains active** | RS handles via introspection/policy; do not infer inactive from secret rotation alone. |
| **AS revokes Token A after compromise** | New introspection returns active:false once AS has updated state; measure RS cache lag. |
| **Token active, scope payments:read, but endpoint requires payments:refund** | RS rejects with 403 insufficient_scope. |
| **Token active with valid scope but wrong audience** | RS rejects token for the current API. |
| **Token valid audience/scope but wrong tenant/object** | RS rejects per business rules. |
| **RS uses disabled introspection credential R1** | Introspection may return 401; RS fails closed if no valid cache exists. |
| **RS has valid introspection cache during AS outage** | Uses cache per policy and TTL without expanding permissions. |
| **RS cache expired, AS returns 401/5xx due to RS authentication** | Do not grant access and do not conclude token is inactive; may return 503. |
| **Public SPA embeds client secret** | Design considered a secret protection boundary flaw; switch to public client flow/BFF. |
| **Secret appears in logs/traces** | Alert, redact leak source, and handle as potentially compromised credential. |
| **AS signing key changes on the same day** | Do not confuse with client secret rotation; follow separate JWT/JWKS procedure. |
| **Planned rollback attempted while S1 already marked compromised** | Disallow rollback to S1. |
| **Secret S2 only written in one region** | Other regions may hit invalid_client; verify rollout coverage. |

## 18. Common misconceptions

| Misconception | Correct understanding |
|---|---|
| “Changing the client secret means all old opaque tokens expire.” | **False.** Tokens have their own state; invalidating them requires revoking/changing AS policy. |
| “The client secret is the signing key for opaque tokens.” | Opaque tokens are typically handles; the client secret authenticates the Client, not by default signing tokens. |
| “The RS must know every Client's secret to verify tokens.” | The RS should verify via AS/introspection or a trusted source; do not collect Client secrets. |
| “A client_id can always keep two secrets.” | Only if the AS supports it; not a mandatory standard behavior. |
| “The longer the dual-secret overlap, the safer it is.” | Overlap extends the time S1 can be used; it must be bounded. |
| “When S1 is leaked, just keep overlap until deployment finishes.” | In an emergency, prioritize disabling S1 and handling the risk. |
| “S2 can be generated from SHA256(S1).” | The new secret should be independent, strongly random, and unpredictable from S1. |
| “Just change the environment variable on one pod.” | Must update all instances, jobs, regions, tenants, and secret consumers. |
| “Token endpoint returning invalid_client means the current access token is invalid.” | invalid_client is a **Client authentication** error, not an introspection state. |
| “invalid_grant means the client secret is wrong.” | invalid_grant relates to grant/refresh/code; Client auth errors are typically invalid_client. |
| “Client secret rotation and refresh token rotation are the same thing.” | Two different credential types, lifecycles, and detection mechanisms. |
| “Changing the secret automatically increases scope or changes audience.” | Scope/audience must be approved by the AS per grant/policy, not determined by secret version. |
| “HTTP Basic Base64 encrypts the secret.” | Base64 is encoding; TLS and log protection are what is required. |
| “If the AS only has one secret, zero downtime is still achieved by default.” | May require cutover/maintenance or a different architectural option. |
| “A new Client ID can surely use old refresh tokens.” | Refresh tokens are usually bound to the Client; AS migration support is needed. |
| “If RS introspection gets 401, the user's token was revoked.” | The RS credential may have been mis-rotated; token status cannot yet be verified. |
| “When AS introspection fails, the RS can just allow requests through.” | **Fail closed** when there is no valid, trusted evidence. |
| “Just rotate S1 after a leak without addressing issued tokens.” | An attacker may have already obtained valid Bearer tokens before S1 was disabled. |

## 19. Self-check questions

1. What problem does the client secret solve at the token endpoint? How does it differ from a Bearer access token?
2. Why is client_id not considered a secret?
3. Can a public client keep a static client secret as securely as a confidential backend? Why?
4. Distinguish planned rotation from emergency rotation: how do overlap and rollback phases change?
5. If the AS does not support two concurrent secrets, what cutover options exist? Why should zero downtime not be promised unconditionally?
6. Outline the steps to generate S2, activate, distribute, canary, roll out, verify, disable S1, and audit.
7. Why can updating the secret version only on new pods while ignoring cron jobs cause an incident days later?
8. Token A issued with S1 has 5 minutes remaining; the AS disables S1. Does Token A automatically become inactive?
9. When S1 is suspected leaked, why must issued access tokens and refresh tokens also be evaluated, not just locking S1?
10. An RS caches active introspection for 30 seconds; the AS revokes the token 5 seconds after caching. How many seconds of risk remain in the simple case?
11. Why is rotating refresh token RT1 → RT2 not the operation of rotating client secret S1 → S2?
12. Distinguish invalid_client and invalid_grant at the token endpoint.
13. If the AS returns HTTP 401 for the RS's introspection credential, can the RS return 401 invalid_token to the Client solely because of that error?
14. Why should S2 not be generated by appending the year or taking an unkeyed hash of S1?
15. Why must automatic fallback to S1 indefinitely not happen when S2 returns invalid_client?
16. For a multi-instance backend, what evidence is needed before disabling S1?
17. When a new client_id must be registered, what grant, refresh token, and scope/audience bindings need to be reviewed?
18. How does a client secret in the request body differ from an Authorization Basic header regarding logging risk?
19. Design an emergency rotation case when the secret of a workload with scope payments:refund is leaked, describing how to limit damage.
20. State monitoring and testing mechanisms confirming that the OAuth Client's secret was rotated properly while **not breaking the Resource Server's introspection authentication**.

**Remember:** **Client secret rotation** replaces the **authentication credential of a confidential Client with the Authorization Server**, not extending/revoking opaque access tokens and not refresh token rotation. Planned rotation may use a **short, AS-supported** overlap to reduce disruption; emergency rotation must prioritize **locking the leaked secret** and investigating issued access/refresh tokens. The new secret must be strongly random, kept in a secret manager, deployed across all instances, and verified with real token requests. **The Resource Server continues verifying opaque tokens via introspection, scope, audience, expiry, and business permissions**; RS introspection credential errors and revocation caches must be handled independently under the fail-closed principle.

## References

- [RFC 6749 — The OAuth 2.0 Authorization Framework, Section 2.3 Client Authentication](https://www.rfc-editor.org/rfc/rfc6749#section-2.3)
- [RFC 6750 — The OAuth 2.0 Authorization Framework: Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7523 — JWT Profile for OAuth 2.0 Client Authentication and Authorization Grants](https://www.rfc-editor.org/rfc/rfc7523)
- [RFC 7591 — OAuth 2.0 Dynamic Client Registration Protocol](https://www.rfc-editor.org/rfc/rfc7591)
- [RFC 7592 — OAuth 2.0 Dynamic Client Registration Management Protocol](https://www.rfc-editor.org/rfc/rfc7592)
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)

