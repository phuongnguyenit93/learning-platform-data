# Request Signing and Clock Skew Diagnosis in the Alibaba Cloud Java SDK/OpenAPI

## 1. Context, Scope, and Learning Outcomes

In the **CLOUD_PROVIDERS_ALIBABA** module, learners build and operate applications on Alibaba Cloud: VPC, ECS, OSS, RDS/PolarDB, ACK, serverless, messaging, and management systems. A Java/Spring Boot application may need to call **OpenAPI** to:
- List ECS resources and supported regions.
- Inspect VPCs, vSwitches, and Security Groups during deployment.
- Query MSE, RDS, ApsaraMQ, or Function Compute status via product SDKs.
- Automate operations with appropriate RAM role permissions.
- Access OSS using the **OSS SDK and its dedicated signing mechanism**, without confusing it with OpenAPI V3.

Resource-control APIs require authentication. For APIs using Alibaba Cloud OpenAPI Signature V3, the client computes a **cryptographic signature** over a canonical representation of the HTTP request; the gateway verifies both the signature and **the request timestamp**. A request can be rejected even with syntactically valid Java code if the client clock is skewed, the timestamp format is wrong, the request is altered after signing, the STS security token is missing, or the wrong AccessKey is used.

**Direct topic:** **Request signing and clock skew diagnosis**. This lesson analyzes the mechanism, proper Java SDK usage, and a workflow to distinguish clock skew from signature/auth/permission errors. Cost, security, monitoring, and operations are framed in the Alibaba Cloud context.

### 1.1. After This Lesson, Learners Can

1. Explain **AccessKey ID, AccessKey Secret, STS SecurityToken**, signature, nonce, timestamp, and replay protection.
2. Distinguish **authentication**, **authorization/RAM permissions**, and **request validation**.
3. Identify differences among **OpenAPI Signature V3 (ACS3-HMAC-SHA256)**, **RPC Signature V1 (HMAC-SHA1)**, **OSS signatures**, and service-specific API gateways.
4. Describe the structure of **CanonicalRequest, CanonicalQueryString, CanonicalHeaders, SignedHeaders, payload SHA-256, and Authorization**.
5. Explain why **UTF-8, HTTP method, path, query, headers, body bytes, and Content-Type** must remain consistent between signing and sending.
6. Generate valid UTC timestamps using **`java.time.Instant`/`DateTimeFormatter`**, never attaching `Z` directly to local Vietnam time.
7. Explain the **15-minute** time window in OpenAPI V3 documentation and why clock skew triggers failures.
8. Use **Alibaba Cloud Java SDK V2 + Credentials provider** to let the SDK sign requests, preferring RAM roles/OIDC/STS over hardcoded credentials.
9. Diagnose **timestamp expired/invalid, nonce used, `SignatureDoesNotMatch`, `InvalidAccessKeyId`, `InvalidSecurityToken`, and `AccessDenied`/RAM forbidden** by service.
10. Inspect time sources on **Linux ECS (chrony), Windows ECS (W32time), ACK/ECI containers, and local dev**.
11. Write offline test vectors to verify **canonicalization, SHA-256, and HMAC**, avoiding live requests solely for debugging.
12. Design **NTP/clock offset metrics, safe logging, idempotent retries, SDK maintenance, and incident runbooks**.

**Version boundaries:** Content is cross-referenced with official documentation as of **29/11/2026**, covering Alibaba Cloud SDK Java V2, OpenAPI Signature V3, ECS NTP, and 2026 OSS docs. Do not assume every Alibaba Cloud endpoint uses the same signature or identical error codes. Examples use placeholders containing no real credentials; canonicalization illustrations are not a production library replacing the official SDK.

## 2. Why Do APIs Need Signatures Instead of Just HTTPS?

**HTTPS/TLS** primarily protects the transport between client and endpoint: encryption, endpoint identity, and in-transit integrity. **Request signing** authenticates the caller and binds a specific request to a credential:
- **AccessKey ID:** tells the server which credential identity is calling.
- **AccessKey Secret:** secret key used to compute HMAC; **never sent** in the request.
- **Signature:** HMAC computed over the canonicalized request.
- **Timestamp:** marks when the request was created, limiting staleness.
- **Nonce:** per-request unique value supporting replay protection within service scope.
- **SecurityToken (STS):** token accompanying temporary credentials, binding role/session and lifetime.

An attacker without the secret cannot easily forge a valid signature for a modified request. However, a signature **does not decide whether the caller is allowed to create ECS/RDS resources**: RAM policies/roles are still evaluated during authorization.

### 2.1. Signed Request Flow

~~~mermaid
sequenceDiagram
    participant APP as Spring Boot / Java worker
    participant CRED as RAM Role / STS / Credentials Provider
    participant SIGN as OpenAPI SDK V2 signer
    participant GW as Alibaba Cloud OpenAPI Gateway
    participant RAM as AuthN / RAM AuthZ
    participant SVC as ECS / RDS / MSE control API
    APP->>CRED: Get valid AK pair + optional STS token
    CRED-->>APP: Temporary or scoped credentials
    APP->>SIGN: Method/path/query/body + fresh UTC time and nonce
    SIGN->>SIGN: CanonicalRequest -> Hash -> HMAC
    SIGN->>GW: HTTPS request + headers + Authorization
    GW->>RAM: Check time, signature, credential/token and permissions
    alt Valid and authorized
        GW->>SVC: Forward verified operation
        SVC-->>APP: Response + RequestId
    else Rejected
        GW-->>APP: Error code/message + RequestId if available
    end
~~~

Actual gateways for specific services may execute steps in slightly different orders; this diagram shows **architectural boundaries**, not internal Alibaba Cloud logs.

### 2.2. Authentication vs. Authorization

| Question | Mechanism | Typical Error |
| --- | --- | --- |
| Who signed the request? | AccessKey ID / STS identity | AccessKey does not exist or is disabled |
| Does the signature match the request? | HMAC over canonical request | `SignatureDoesNotMatch` / `InvalidSignature` |
| When was the request created? | `x-acs-date`/Timestamp/Date | `InvalidTimeStamp.Expired` / `RequestTimeTooSkewed` |
| Was the request replayed? | Nonce/request timestamp/replay controls | `SignatureNonceUsed`, when checked by the service |
| Is the caller permitted to act? | RAM permissions/resource policy | `Forbidden.RAM`/`AccessDenied` |
| Is the request API-valid? | Action/version/parameters/endpoint | `InvalidParameter`, `UnsupportedAPIVersion` |
| Is quota sufficient? | Product throttling/quota | Throttling, rate limit |

**Do not adjust the clock simply because you got HTTP 403**: read the **error code**, because 403 can mean permissions, token, signature, or time depending on the product.

## 3. Four Signing Families to Distinguish

| Scope | Signing / Timestamp | Characteristics | What to Use |
| --- | --- | --- | --- |
| **Alibaba Cloud OpenAPI Signature V3** | **ACS3-HMAC-SHA256**, **x-acs-date** (UTC ISO 8601) | Canonical HTTP request, SignedHeaders, and payload hash | Compatible SDK V2 or V3 docs for native HTTP |
| **Legacy RPC Signature V1** | **HMAC-SHA1**, query **Timestamp**, `SignatureNonce`, `SignatureVersion=1.0` | Percent-encode and sort query per RPC V1 rules | Only for legacy APIs requiring V1; never mix with V3 |
| **OSS data-plane API** | **OSS V4** or legacy OSS scheme; **x-oss-date/Date**, presigned URLs | OSS-specific canonical resource/headers and key derivation | OSS SDK and OSS signature version docs |
| **Service-specific gateways** | May differ in auth/signature/Date | E.g., SLS signs requests per its own contract | Official docs of the actual service/endpoint |

### 3.1. Do Not Misread "V2"

Two independent concepts:
- **Alibaba Cloud Java SDK V2.0**: Java OpenAPI library generation.
- **Signature V3**: version of the **HTTP signing protocol**.

Using "SDK V2" does not mean signing with "Signature V2"; newer SDKs support/sign V3 per product capabilities.

### 3.2. OpenAPI V3 Does Not Apply Directly to Every OSS Operation

OSS uses **Signature V4 (OSS4-HMAC-SHA256)** for data-plane operations per OSS docs, and certain APIs have specific date/expiration/URL-signature rules. Do not use **x-acs-date, x-acs-action, ACS3-HMAC-SHA256** to hand-sign `GetObject`/`PutObject` expecting OSS to accept it. For OSS, use the **OSS SDK**, V4/presigned URL methods, and verify bucket/region docs.

### 3.3. Legacy RPC: Why Still Know It?

Some older codebases or legacy product docs:
- Put **AccessKeyId, Timestamp, SignatureNonce, SignatureMethod, SignatureVersion** in query params.
- Use **HMAC-SHA1** and RFC3986-style encoding.
- Use timestamp format **`yyyy-MM-dd'T'HH:mm:ss'Z'`** in UTC.
- Sort parameters before signing.

Migrating to V3 requires replacing the **entire canonicalization/headers/signature protocol**, not just swapping HMAC-SHA1 for HMAC-SHA256.

## 4. Required Fields of OpenAPI Signature V3

Per **Alibaba Cloud Request syntax and signature method V3**, common headers mainly include:

| Header | Meaning | Secret-Free Example |
| --- | --- | --- |
| **host** | Region/product-specific endpoint | `ecs.cn-shanghai.aliyuncs.com` |
| **x-acs-action** | OpenAPI operation name | `DescribeRegions` |
| **x-acs-version** | Product API version | `2014-05-26` |
| **x-acs-date** | Current UTC ISO 8601 time | `2026-11-29T04:00:00Z` (illustrative) |
| **x-acs-signature-nonce** | Fresh nonce per request | UUID/random |
| **x-acs-content-sha256** | Hex SHA-256 of body bytes | `e3b0c4...` for empty body |
| **Authorization** | `ACS3-HMAC-SHA256 Credential=...,SignedHeaders=...,Signature=...` | Never log in full |
| **x-acs-security-token** | STS SecurityToken when using temporary credentials | Never log token |
| **content-type** | Media type if body/form requires it | `application/json` or `application/x-www-form-urlencoded` |

**Timestamp:** V3 docs require **x-acs-date** to be within **15 minutes before the time of sending**. Format is **`yyyy-MM-ddTHH:mm:ssZ`**, where **Z represents UTC**, not a decorative suffix pasted after local time.

**Nonce:** must be fresh per request. Per V3 docs, nonces protect against replay especially on HTTP; on HTTPS, fresh nonces are still required by the protocol. Do not mistake the nonce for a business idempotency mechanism.

### 4.1. What Is in the Authorization Header?

~~~text
Authorization: ACS3-HMAC-SHA256
  Credential=EXAMPLE_ACCESS_KEY_ID,
  SignedHeaders=host;x-acs-action;x-acs-content-sha256;x-acs-date;x-acs-signature-nonce;x-acs-version,
  Signature=EXAMPLE_LOWERCASE_HEX_SIGNATURE
~~~

In real HTTP, **Authorization is a single-line header**; line breaks above are for readability only. When using STS, **x-acs-security-token** must also be present in the request and included in the signed headers set per V3 rules.

### 4.2. Identify Endpoint/Action/Version Before Signing

Read the **operation's API metadata**:
- HTTP method: GET/POST/PUT...?
- RPC-style or ROA-style?
- What is the URI path?
- Are parameters placed in **query**, **formData**, or **body**?
- What Content-Type is required?
- Which region does the product endpoint belong to?
- Which API version is supported?

If a parameter belongs in the body yet the client puts it in the query string, the signature may be mathematically valid for a **contract-violating request**, and the gateway or product will still reject it.

## 5. V3 CanonicalRequest Construction Rules

`CanonicalRequest` is a consistent representation of the HTTP request so both sides compute the same message digest.

~~~text
CanonicalRequest =
  UPPERCASE_HTTP_METHOD + "\n" +
  CanonicalURI + "\n" +
  CanonicalQueryString + "\n" +
  CanonicalHeaders + "\n" +
  SignedHeaders + "\n" +
  HashedRequestPayload
~~~

Components:
1. **HTTP method:** exact method sent, uppercase.
2. **CanonicalURI:** RFC3986-encoded URL path; RPC-style is usually **/**; ROA-style uses the path in metadata.
3. **CanonicalQueryString:** query parameters with individually encoded names/values, sorted and joined by **&**.
4. **CanonicalHeaders:** lowercase sorted header names with trimmed values; each entry ends with a **newline**.
5. **SignedHeaders:** lowercase signed header names separated by **;**.
6. **HashedRequestPayload:** lowercase hex SHA-256 of the **actual body bytes**.

### 5.1. CanonicalQueryString

Per V3 docs:
- Use UTF-8 and RFC3986 encoding.
- Sort ascending by **parameter name**.
- Join encoded **`name=value`** with **&**.
- If a parameter has no value, use an empty value.
- Flatten arrays/objects per API metadata.

Example:

~~~text
Query input: RegionId=cn-shanghai, PageNumber=1
CanonicalQueryString:
PageNumber=1&RegionId=cn-shanghai
~~~

**Never** rely on arbitrary `HashMap` iteration order for signing. Do not double-encode percent signs, and do not treat Java `URLEncoder`'s space **+** as equivalent to RFC3986's **%20**.

### 5.2. CanonicalURI

- For RPC-style OpenAPI V3, the canonical path is typically **/**.
- For ROA-style, the API path such as **/api/v1/clusters** per metadata.
- Path separator **/** differs from encoded **%2F** inside data.
- The signed encoded URI must **match the exact wire representation**; proxies can alter paths, trailing slashes, or encoding.

### 5.3. CanonicalHeaders and SignedHeaders

Include **host**, **content-type** (if present), and headers starting with **x-acs-**, excluding **Authorization**; lowercase and sort them.

~~~text
host:ecs.cn-shanghai.aliyuncs.com
x-acs-action:DescribeRegions
x-acs-content-sha256:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
x-acs-date:2026-11-29T04:00:00Z
x-acs-signature-nonce:EXAMPLE_NONCE
x-acs-version:2014-05-26
~~~

Every line must end with **LF**, and the `CanonicalHeaders` block ends with LF before `SignedHeaders`. Canonicalize header values per docs (trim leading/trailing whitespace); a single wrong **LF**, header order, space, or Unicode character produces a different HMAC.

### 5.4. Body Hash

An empty body has SHA-256 hex:

~~~text
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
~~~

A body of **{}** (two brace bytes) has SHA-256 hex **`44136fa355b3678a1146ad16f7e8649e94fb4fc21fe77e8310c060f61caaff8a`**. These two cases are not identical. Computing SHA over serialized JSON bytes with one spacing/key order and letting the HTTP client re-serialize later causes a signature mismatch.

### 5.5. Content-Type Is Part of the Signature

If you sign **`content-type:application/json`** but the HTTP transport actually sends **`application/json; charset=utf-8`**, canonical headers differ. Know whether your HTTP client modifies `Content-Type`, and compute the signature **after finalizing headers**.

## 6. From CanonicalRequest to the V3 HMAC Signature

Let **C** be the `CanonicalRequest` string and **K** be the AccessKey Secret.

\[
H = \operatorname{SHA256}(C_{\mathrm{UTF8}})
\]

\[
\mathrm{StringToSign}=\text{ACS3-HMAC-SHA256}\,\Vert\,\text{LF}\,\Vert\,\operatorname{hexLower}(H)
\]

\[
\mathrm{Signature}=\operatorname{hexLower}\!\left(
\operatorname{HMAC\!-\!SHA256}(K,\mathrm{StringToSign}_{\mathrm{UTF8}})
\right)
\]

Do not compute HMAC directly on the request body; HMAC uses **StringToSign**, which contains the hash of the **entire CanonicalRequest**. Do not pre-hash or derive the AccessKey Secret out of AWS SigV4 habit: per docs, **ACS3 V3 uses the raw AccessKey Secret as the HMAC-SHA256 key**.

### 6.1. Invariance Principle

Same canonical bytes + same key → same signature. Yet **each new HTTP request must have a new timestamp/nonce**, so `CanonicalRequest` and the signature change even when business parameters stay constant.

### 6.2. Do Not Confuse HMAC with Payload Encryption

SHA-256/HMAC provides signature integrity/authenticity, **not encryption of query/body contents**. Therefore:
- Use **HTTPS**.
- Never put secrets into query parameters.
- Never log full payloads/tokens.
- Never treat `SignedHeaders` as encryption.

## 7. What Are UTC Timestamps and Clock Skew?

**Clock skew** is the difference between the real time when the client generates the timestamp and the time the server uses for validation.

\[
\Delta t = t_{\mathrm{client}} - t_{\mathrm{server}}
\]

Illustrative example at a point in time:
- Server UTC: **2026-11-29T04:00:00Z**.
- Client UTC: **2026-11-29T04:17:00Z**.
- Client is **17 minutes fast**.

\[
\Delta t=17\times60=1020\ \text{seconds}
\]

Per the V3 limit stated in docs, timestamps outside the **15-minute** window are invalid. Distinguish requests that are **too old** from requests timestamped in the **future**: exact behavior/messages depend on the product/gateway; do not assume all return the exact same error code.

### 7.1. Time Zone Is Not Clock Skew

A machine in Vietnam using timezone **Asia/Ho_Chi_Minh (UTC+07:00)** displays:
- Local: **11:00 +07:00**.
- UTC: **04:00 Z**.

These represent the **same instant** with zero skew. A local timezone different from UTC **is not an error**. The bug occurs when an application appends **Z** to local 11:00 without converting time zones, turning 11:00+07 into 11:00Z — off by 7 hours.

### 7.2. Producing Proper UTC Time in Java

Use **`Instant.now()`** or `OffsetDateTime.now(ZoneOffset.UTC)`, formatted to the API standard, never manually adding/subtracting 7 hours.

~~~java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;

public final class UtcTimestampDemo {
    public static void main(String[] args) {
        Clock utcClock = Clock.systemUTC();
        Instant instant = utcClock.instant();

        String acsDate = DateTimeFormatter
            .ofPattern("yyyy-MM-dd'T'HH:mm:ss'Z'")
            .withZone(ZoneOffset.UTC)
            .format(instant);

        System.out.println("UTC instant: " + instant);
        System.out.println("x-acs-date candidate: " + acsDate);
    }
}
~~~

**Key point:** **`Instant.now()` reads from the OS clock**. It prevents timezone conversion errors, **not an OS clock running 17 minutes fast/slow**. Use NTP/chrony/W32time to sync real time; never hard-code timestamps in production.

## 8. The 15-Minute Window and Replay Protection

OpenAPI Signature V3 requires **x-acs-date** within 15 minutes before sending the request. OSS data plane also reports clock-skew errors **`RequestTimeTooSkewed`** when request/server time differs by over 15 minutes, though it uses **OSS-specific signing/time headers**.

### 8.1. Request Time Window Is Not Every Token's Expiry

Three separate lifetimes:

| Lifetime | Example | Meaning |
| --- | --- | --- |
| **Request timestamp validity** | `x-acs-date` within V3 bounds | Request is fresh enough to verify |
| **STS token expiration** | Token has `Expiration` from STS | Temporary identity remains valid |
| **Business request deadline** | Checkout API 2s timeout | How long the user can wait |

A request with a fresh timestamp **still fails** if the STS token has expired. A valid token **still fails** if `x-acs-date` is older than allowed. HTTP timeouts do not extend tokens.

### 8.2. Timestamps Do Not Replace Nonces

A request signed at 04:00 can be replayed by an adversary **while the timestamp remains valid** if transport/protections allow. **A fresh nonce per request** supports replay defense when the service checks it. Use UUIDs/secure random values; **never** use the timestamp itself as the unique nonce when multiple threads/Pods can issue requests concurrently.

### 8.3. Nonces Do Not Replace Idempotency Keys

Distinguish:
- **SignatureNonce:** prevents replay at the auth/protocol layer; **fresh per HTTP attempt**.
- **ClientToken / IdempotencyToken** (where supported by the API): stays **fixed for the same logical operation** across retries to avoid creating duplicate resources.
- **RequestId:** returned by the server to trace one API request; may differ on every retry.

**Never use a nonce as `ClientToken`**, and never reuse an old signature when retrying to send a new HTTP request.

## 9. How Timestamps Go Wrong in Practice

1. **OS clock drift:** NTP/chrony/W32time stopped; instance suspend/migrate/resume.
2. **Wrong timezone conversion:** local time gets `Z` appended directly.
3. **Using `LocalDateTime.now()` with literal `'Z'`** instead of `Instant`/UTC.
4. **Stale signing time:** request was signed, then queued or retried >15 minutes later.
5. **Serializing and caching the whole `Authorization` header:** retries resend stale date/nonce/signature.
6. **Mock test clock leaking to production:** `Clock.fixed` or mocked time left active.
7. **NTP blocked:** firewall blocks UDP/123 to NTP servers.
8. **Host/container time drift:** container/ECI runs on a node with an unsynced clock.
9. **NTP step while app is running:** sudden system clock jumps disrupt signing/sessions/metrics.
10. **Laptop clock drift after long sleep:** offline/hibernation/VM snapshot.
11. **Second-level gaps from queueing/network:** pre-signing requests too early before slow sends, especially in batch jobs.
12. **Wrong Date field across APIs:** confusing OSS/SLS RFC822/GMT Date headers with ISO8601 `x-acs-date` V3.

### 9.1. Do Not "Fix" by Subtracting a Fixed Offset

A workaround like **`Instant.now().minusSeconds(600)`** to avoid "future timestamps" can cause requests to:
- Be rejected during slow network transfers.
- Lose 10 minutes of valid window.
- Mask broken NTP.
- Introduce replay risks and distorted timing metrics.

**Fix the OS clock** and signing timing rather than faking timestamps.

### 9.2. Check Signing Time vs. Send Time

An SDK wrapper might pre-sign requests and enqueue them:
- 04:00 creates headers.
- 04:18 worker sends HTTP.
- `x-acs-date` is already 18 minutes old.

Fix: **sign at send time**; on retries, let the **SDK re-sign a fresh request** (new timestamp/nonce) instead of reusing raw `Authorization`.

## 10. Distinguishing Time Errors from Signature Errors

| Symptom | Likely Cause | First Action |
| --- | --- | --- |
| **InvalidTimeStamp.Expired / InvalidTimeStampExpired** | Timestamp too far from server time (API-specific code) | Check OS UTC/NTP, `x-acs-date` or `Timestamp` |
| **InvalidTimeStamp.Format / InvalidTimeStampFormat** | Invalid ISO8601 or time field | Check formatting/UTC; do not blindly append `Z` |
| **RequestTimeTooSkewed** | Especially OSS: skew exceeds 15 minutes | Check client clock & OSS time header |
| **RequestTimeExpired** | E.g., SLS timestamp expired | Check `Date` header and system time |
| **SignatureDoesNotMatch / SignatureNotMatch** | HMAC/canonicalization or AK secret | Compare `CanonicalRequest`/headers/body with server |
| **SignatureNonceUsed** | Nonce already used per API | Generate a fresh nonce per attempt |
| **InvalidAccessKeyId / DisabledAccessKey** | Wrong/deleted/disabled key | Check credential source, rotation |
| **InvalidSecurityToken / ExpiredToken** | STS token wrong/expired/mismatched with AK | Refresh role credentials, token header |
| **Forbidden.RAM / AccessDenied** | Signature may be valid, but permissions missing | Check RAM policy, action/resource/conditions |
| **UnsupportedAPIVersion / InvalidAction** | Wrong version/action/endpoint | Check OpenAPI metadata |
| **Throttling** | Exceeded QPS/quota | Backoff/rate limit; do not change AK/date |

**There is no single fixed HTTP status across all services.** The same 400/403 status can wrap different errors. Read **Code, Message, RequestId, response Date**, and the real product's docs.

### 10.1. An OSS Error Example

~~~xml
<!-- Illustrative format, NOT an actual received response. -->
<Error>
  <Code>RequestTimeTooSkewed</Code>
  <Message>The difference between the request time and the current time is too large.</Message>
  <RequestId>EXAMPLE_REQUEST_ID</RequestId>
</Error>
~~~

Do not confuse this with the OpenAPI V3 **`x-acs-date`** header. OSS requires fixing the clock, yet its **signature algorithm/headers** differ.

### 10.2. A Signature Error Is Not Proof of Clock Skew

In V3, `x-acs-date` is part of `CanonicalHeaders`; modifying a header after signing causes a signature mismatch even with a fresh timestamp. For example:
- Client signs `x-acs-date` `04:00:00Z`.
- Proxy rewrites `Date` to `04:00:05Z` without recomputing HMAC.
- Server computes the signature on the received headers → mismatches client signature.

Check **both timestamp and canonicalization** systematically before concluding.

## 11. Safe Incident Troubleshooting Workflow

~~~mermaid
flowchart TD
    ERR["OpenAPI returns 400/403"] --> META["Collect Code, Message, RequestId, local UTC, endpoint"]
    META --> CL{"Code reports time expired/format/skew?"}
    CL -->|Yes| CLOCK["Check UTC Instant, host NTP/chrony/W32time"]
    CLOCK --> FMT["Check x-acs-date/Date/Timestamp format"]
    FMT --> REGEN["Sync clock, build fresh request and re-sign"]
    CL -->|No| SIG{"Signature mismatch?"}
    SIG -->|Yes| CANON["Compare method/path/query/header/body hash; AK/token"]
    SIG -->|No| AUTH{"Invalid credential/token/RAM?"}
    AUTH -->|Yes| ROLE["Check credential chain, STS expiry, IAM policy"]
    AUTH -->|No| API["Check API version, endpoint, parameters, throttling"]
    CANON --> FIX["Fix signer/proxy/transport, test offline vector"]
    ROLE --> FIX2["Refresh creds/grant right permission, never hard-code"]
    REGEN --> VERIFY["Retry boundedly with idempotency"]
    FIX --> VERIFY
    FIX2 --> VERIFY
    API --> VERIFY
    VERIFY --> AUDIT["Observe outcome, record incident metadata and prevention"]
~~~

### 11.1. The First Ten Minutes

1. Save **HTTP status, Code, Message, and RequestId** if present.
2. Record the **UTC time of the sending host**, not just timezone display.
3. Identify **SDK/version, service endpoint/region, action/API version**.
4. Check whether the issue affects **all calls or one host/Pod**.
5. Inspect the redacted **`x-acs-date`/Timestamp** or `Date` header from the failing request.
6. Check **clock offset** against a trusted time source (NTP status).
7. Classify **signature, expired time, invalid credential, RAM, or quota**.
8. Never turn on full debug logging that leaks AK/SecurityToken/bodies in production.
9. If system-wide NTP changes are needed, go through runbook/owner rather than silently tweaking timestamps.
10. Retest a **low-impact request** (read/list) via SDK using an authorized identity, monitoring RequestId and SLO.

### 11.2. One Successful Request Does Not Prove Cluster-Wide NTP Health

If 1 out of 30 ACK Pods is 20 minutes off:
- Requests hitting 29 Pods still succeed.
- Only one Pod intermittently fails.
- Upon rescheduling, the bad node breaks other Pods.

Inspect **per ECS node/ACK worker/ECI instance**, not just by service name.

## 12. Alibaba Cloud Java SDK V2: Let the SDK Sign Requests

**Alibaba Cloud SDK Java V2** provides product SDKs generated by OpenAPI Explorer/SDK Center. Instead of building a manual signer in production, the safe flow is:
1. Choose the right product/operation and API version.
2. Add Maven artifacts per SDK Center.
3. Instantiate the **Credentials provider** once and reuse it.
4. Pass the provider into **Tea OpenAPI Config** with a verified endpoint.
5. Build request models per API metadata and invoke client methods.
6. Let the SDK handle serialization, signing, STS tokens, HTTP transport, and error mapping.
7. The application still manages **RAM authorization, idempotency, retry budgets, and auditing**.

### 12.1. Distinct Java Layers

| Component | Responsibility | Must NOT |
| --- | --- | --- |
| **com.aliyun.credentials.Client** | Fetch/cache/refresh credentials | Print AccessKey Secret or Token |
| **com.aliyun.teaopenapi.models.Config** | Endpoint, credential, proxy, timeout | Put secrets into URLs |
| **Product SDK client** | Typed API operations and models | Guess actions/versions |
| **Internal signing logic** | Appropriate canonicalization and HMAC | Alter headers after signing |
| **Application service** | Business logic, exceptions, idempotency | Infinitely auto-retry mutations |

### 12.2. Maven Dependencies: Choose Tested Versions

~~~xml
<!-- Illustrative POM; replace PIN_* with versions from SDK Center
     and pin dependencies in a tested BOM. -->
<dependencies>
    <dependency>
        <groupId>com.aliyun</groupId>
        <artifactId>credentials-java</artifactId>
        <version>PIN_TESTED_VERSION</version>
    </dependency>
    <dependency>
        <groupId>com.aliyun</groupId>
        <artifactId>ecs20140526</artifactId>
        <version>PIN_ECS_SDK_VERSION</version>
    </dependency>
</dependencies>
~~~

This is **not a complete buildable POM**. Product Java SDKs may require additional artifacts/dependencies; use exact code generated by OpenAPI Explorer. Do not pin a cryptography library version from an old tutorial without verifying compatibility.

### 12.3. Java V2 Client Using the Default Credential Chain

~~~java
import com.aliyun.credentials.Client;
import com.aliyun.teaopenapi.models.Config;
import com.aliyun.ecs20140526.models.DescribeRegionsRequest;
import com.aliyun.ecs20140526.models.DescribeRegionsResponse;

public class EcsReadOnlyDemo {
    public static void main(String[] args) throws Exception {
        // Provider resolves credentials from runtime; DO NOT hard-code AK.
        Client credentialProvider = new Client();
        Config config = new Config()
            .setCredential(credentialProvider)
            .setEndpoint("ecs.cn-shanghai.aliyuncs.com");

        com.aliyun.ecs20140526.Client ecs =
            new com.aliyun.ecs20140526.Client(config);

        DescribeRegionsRequest request = new DescribeRegionsRequest();
        DescribeRegionsResponse response = ecs.describeRegions(request);
        System.out.println("DescribeRegions call completed");
    }
}
~~~

This Java snippet is an **API structure template** for SDK V2. Running it for real requires pinned SDK versions, RAM read permission, and allowed networking. This lesson **does not invoke live APIs** and requires no learner AccessKeys.

### 12.4. The Default Credential Chain Can Pick the Wrong Identity

Per **Manage Credentials, 06/2026**, the chain can search:
- Java system properties.
- Environment variables **ALIBABA_CLOUD_ACCESS_KEY_ID / ALIBABA_CLOUD_ACCESS_KEY_SECRET**.
- **ALIBABA_CLOUD_SECURITY_TOKEN** when using STS.
- OIDC RAM role provider.
- CLI/config profiles per package.
- ECS instance RAM role via metadata.
- Credentials URI and version-supported providers.

Exact chain order **must be checked against your `credentials-java` version**. A test system property may outrank production env vars, causing the app to sign with an **unintended AK** and hit `AccessDenied`. **Never log secrets** to verify; use allowed provider/principal metadata and mask AccessKey IDs.

### 12.5. Credentials Clients Should Be Reused

Creating a new Credentials Client per request can:
- Cause redundant calls to STS/metadata.
- Exhaust quotas/trigger throttling.
- Create races when refreshing temporary tokens.
- Add latency and connection overhead.

Per 2026 docs, prefer a **singleton/reused client** to cache/refresh credentials; if a provider does not support self-refresh, manage expiration and reloading per the SDK contract.

## 13. Credential Strategy by Alibaba Cloud Environment

| Environment | When Supported | Avoid |
| --- | --- | --- |
| **ECS** | ECS RAM role, IMDSv2, Credentials provider | Root AK in JAR |
| **ACK Pod** | Supported OIDC/Workload Identity or RAM role integration | Shared AK in image/ConfigMap |
| **ECI/SAE/FC** | Product-specific identity/temporary credential mechanism | Assuming ECS IMDS exists everywhere |
| **Local developer** | Least-privilege RAM or CLI profile/STS | Prod AK committed to Git |
| **CI/CD** | Workload federation/AssumeRole, scoped credentials | Printing AccessKey/STS in logs |
| **Third-party service** | STS AssumeRole with ExternalId if appropriate | Handing out long-lived root credentials |

### 13.1. STS Token vs. Request Timestamp

Temporary credentials contain:
- Temporary AccessKey ID.
- Temporary AccessKey Secret.
- **SecurityToken**.
- Expiration and role policy scope.

**The SecurityToken must belong to the same session as the signing AK pair.** A request with a fresh `x-acs-date` still fails if the token expired; a valid token still fails if the request timestamp is too old.

### 13.2. Refresh Must Not Duplicate Side Effects

If a token expires mid-request:
- The provider may refresh and construct a new request.
- **Timestamp/nonce/signature must be regenerated.**
- For mutating APIs, the prior request's outcome may be UNKNOWN; use **ClientToken/idempotency parameters** where supported.
- Never blindly retry Create/Modify/Delete solely on a network timeout.

### 13.3. RAM Authorization Is an Independent Layer

A valid HMAC proves credential/signature authenticity, **not** default permission. For example, `DescribeRegions` needs its corresponding permission; **`Forbidden.RAM`** requires checking:
- Action.
- Resource ARN.
- Policy conditions.
- Region/account context.
- STS role session policy.

Never change timestamps to fix missing RAM permissions.

## 14. Offline Signature V3 Test Vector, No Network Calls

OpenAPI V3 docs provide a **fixed test vector for auditing the algorithm**:
- Method POST, path **/**.
- Host **ecs.cn-shanghai.aliyuncs.com**.
- Action **RunInstances**, API Version **2014-05-26**.
- `x-acs-date` **2023-10-26T10:22:32Z**.
- Nonce **3156853299f313e23d1673dc12e1703d**.
- Query `ImageId`/`RegionId`, **empty body**.
- **YourAccessKeyId/YourAccessKeySecret** are doc placeholders, not real secrets.

**Strictly never send an HTTP `RunInstances` call with this test vector:** that API has side effects and charges. Only build strings/hashes offline in the JVM.

### 14.1. JDK 17 Test for Canonical SHA-256 and HMAC

~~~java
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.HexFormat;

public class V3OfflineVector {
    static String sha256(String s) throws Exception {
        byte[] h = MessageDigest.getInstance("SHA-256")
            .digest(s.getBytes(StandardCharsets.UTF_8));
        return HexFormat.of().formatHex(h);
    }

    static String hmac(String secret, String text) throws Exception {
        Mac m = Mac.getInstance("HmacSHA256");
        m.init(new SecretKeySpec(
            secret.getBytes(StandardCharsets.UTF_8), "HmacSHA256"));
        return HexFormat.of().formatHex(
            m.doFinal(text.getBytes(StandardCharsets.UTF_8)));
    }

    public static void main(String[] args) throws Exception {
        String payloadHash = sha256(""); // Empty body bytes.
        String query =
            "ImageId=win2019_1809_x64_dtc_zh-cn_40G_alibase_20230811.vhd"
            + "&RegionId=cn-shanghai";

        // Lowercase/sorted headers; block ends with LF.
        String headers = String.join("\n",
            "host:ecs.cn-shanghai.aliyuncs.com",
            "x-acs-action:RunInstances",
            "x-acs-content-sha256:" + payloadHash,
            "x-acs-date:2023-10-26T10:22:32Z",
            "x-acs-signature-nonce:3156853299f313e23d1673dc12e1703d",
            "x-acs-version:2014-05-26") + "\n";
        String signedHeaders =
            "host;x-acs-action;x-acs-content-sha256;"
            + "x-acs-date;x-acs-signature-nonce;x-acs-version";

        String canonical = String.join("\n", "POST", "/", query,
            headers, signedHeaders, payloadHash);
        String stringToSign = "ACS3-HMAC-SHA256\n" + sha256(canonical);
        String signature = hmac("YourAccessKeySecret", stringToSign);

        System.out.println("Body hash: " + payloadHash);
        System.out.println("Canonical hash: " + sha256(canonical));
        System.out.println("Test-only signature: " + signature);

        // Official: compare against the digest published on the V3 page.
        String expectedCanonicalHash =
            "7ea06492da5221eba5297e897ce16e55f964061054b7695beedaac1145b1e259";
        if (!sha256(canonical).equals(expectedCanonicalHash)) {
            throw new AssertionError("Canonical mismatch");
        }
    }
}
~~~

This test uses only literal example keys from docs and makes **no network calls**. If the SHA mismatches, inspect newlines, query order, headers, URI, and body bytes. If the canonical hash matches yet HMAC fails, check raw secret, algorithm, UTF-8 encoding, and lowercase hex.

### 14.2. Why Not Use the Sample Signer as a Production Library?

The snippet above:
- Does not percent-encode arbitrary queries/URIs.
- Does not flatten nested arrays/objects.
- Does not handle STS tokens.
- Does not guarantee final HTTP client headers/body bytes.
- Has no retries, timeouts, credential refresh, or security hardening.

**Use the official SDK in production.** Offline vectors exist only to understand signing errors and verify existing implementations.

## 15. Three-Layer Diagnosis of `SignatureDoesNotMatch`

When a service returns an error containing **server `CanonicalRequest`/`StringToSign`** (if supported by the product), compare carefully against client output in a **debug sandbox**.

### 15.1. If `CanonicalRequest` Differs

Check:
- **HTTP method:** GET vs. POST.
- **CanonicalURI:** `/` vs. resource path, slash encoding.
- **CanonicalQueryString:** sorting, RFC3986 percent encoding, array flattening.
- **CanonicalHeaders:** lowercase, header order, LF, trimmed values.
- **SignedHeaders:** exact set of required header names?
- **Payload bytes:** empty body vs. `{}`, JSON whitespace, charset.
- **Content-Type:** did the HTTP library insert a charset?
- **STS SecurityToken:** present, right session, included in signature?

### 15.2. If `CanonicalRequest` Matches but `StringToSign` Differs

- SHA-256 must be computed over UTF-8 bytes of the canonical string.
- Hex must be lowercase.
- `StringToSign` must start with **ACS3-HMAC-SHA256**, LF, then canonical SHA.
- Do not add trailing newlines or carriage returns outside the contract.

### 15.3. If `StringToSign` Matches but Signature Differs

- Wrong or rotated AccessKey Secret.
- Mixing AK ID from one account with Secret from another.
- STS temporary pair/token from different sessions.
- HMAC key hashed/transformed incorrectly.
- Using V1/OSS signature algorithm instead of V3.
- SDK/transport version mismatch.

### 15.4. Proxies Can Break Valid Signatures

If a proxy/load balancer or HTTP client **modifies `host`, `Content-Type`, path, query, or `x-acs-date` after signing**, the gateway computes HMAC over the altered received request. Never inspect only "pre-send" logs; compare the on-wire representation safely, **redacting `Authorization`/tokens/bodies**.

## 16. Endpoint, Action, and API Metadata Must Align

| Factor | Example | Where to Verify |
| --- | --- | --- |
| Product | ECS | SDK Center |
| Endpoint/region | `ecs.cn-shanghai.aliyuncs.com` | Official endpoints |
| Action | `DescribeRegions` | OpenAPI operation metadata |
| API version | `2014-05-26` | API reference |
| HTTP method | GET/POST per operation | API metadata |
| Parameter placement | query/formData/body | Metadata `in` field |
| Signature type | ACS3 V3 or other | Product authentication docs |
| RAM identity | ECS read-only role | RAM policy/STS |
| Time header | `x-acs-date` / other | Protocol docs |

When troubleshooting, test a **read-only operation with least-privilege RAM permissions** in a sandbox rather than calling `RunInstances`/`CreateInstance`/`DeleteResource` and incurring charges.

## 17. ECS Linux: Checking Clocks and NTP

**Alibaba Cloud ECS Synchronize clocks with NTP servers** updated **15/05/2026** notes that many public ECS images ship with **chrony** by default; older images use `ntpd`. Chrony/NTP is the primary mechanism to minimize clock drift.

### 17.1. Read-Only Commands

~~~bash
# Check UTC time and displayed timezone.
date -u
date -R
timedatectl status

# If the system uses chrony:
chronyc tracking
chronyc sources -v

# Service name varies by distribution:
systemctl status chronyd
# or
systemctl status chrony
~~~

What to read:
- **`date -u`:** UTC time according to the OS; does not prove accuracy.
- **`date -R`:** local time and timezone offset.
- **`timedatectl`:** NTP service and whether the system clock is synchronized if supported by distro.
- **`chronyc tracking`:** last offset, RMS offset, frequency, reference, leap status.
- **`chronyc sources -v`:** selected NTP sources and reachability.
- **`systemctl`:** whether the daemon is active.

### 17.2. Alibaba Cloud NTP Servers

Per 2026 ECS docs:
- **VPC/internal:** **`ntp.cloud.aliyuncs.com`**, **`ntp7.cloud.aliyuncs.com`**, **`ntp8.cloud.aliyuncs.com`**, etc. per supported list.
- **Internet/public:** **`ntp.aliyun.com`**, **`ntp1.aliyun.com`**, **`ntp2.aliyun.com`**, etc.

Use sources **matching your network and organizational policy**, verifying UDP/123, VPC routes, security groups/NACLs, and DNS. ECS docs describe Alibaba Cloud's NTP service as **free**, though not all external networks can reach internal VPC NTP endpoints.

### 17.3. When Offset Is Large

Never fix time by changing the timezone. Runbook:
1. Identify the exact failing host.
2. Record NTP source, offset, logs, and last sync time.
3. Check DNS/UDP 123 and daemon config.
4. Check host image/customized networking.
5. Obtain owner/approval before modifying system clocks.
6. Fix NTP source/daemon per distro and maintenance window.
7. Let chrony adjust (slew/step) per policy.
8. Verify offset shrinks and fresh SDK requests succeed.
9. Check event timestamps, scheduled jobs, STS expiry, DBs, and metrics.
10. Conduct a post-incident review.

**Do not blindly run `date -s`, `timedatectl set-time`, or `chronyc makestep` in production.** Stepping clocks can disrupt the host and running workloads.

## 18. ECS Windows: Proper W32time Diagnostics

Per ECS NTP docs, Windows uses **Windows Time Service (W32time)**.

### 18.1. Read-Only Commands

~~~powershell
w32tm /query /status
w32tm /query /configuration
w32tm /query /peers

Get-Date
(Get-Date).ToUniversalTime()
Get-TimeZone
~~~

Fields to inspect:
- **Source:** active NTP source; if **Local CMOS Clock**, investigate.
- **Last Successful Sync Time:** timestamp of last sync.
- **Leap Indicator, Stratum, Root Delay, Root Dispersion:** quality signals, not always a direct offset measurement.
- **`Get-Date`/`ToUniversalTime`:** local and UTC per OS, not proof of external accuracy.
- **`Get-TimeZone`:** display timezone.

### 18.2. Remediation Commands Require Approval

ECS docs list **`w32tm /config /manualpeerlist`**, restarting W32time, and **`w32tm /resync`**, which are **system-modifying commands**. On domain-joined Windows hosts, Group Policy/time hierarchy may override NTP sources; never apply manually in production without checking governance.

### 18.3. Local Windows Laptops

After sleep/hibernate, clocks occasionally fail to sync; check W32time and automatic time settings. If a laptop displays 11:00 Vietnam time while UTC is 04:00, that is normal. **Never set the OS timezone to UTC** just to "fix timestamps" when the actual clock time is wrong.

## 19. ACK, ECI, and Container Time

Linux containers on ACK normally share the **host node's kernel clock**, though they may display different timezones. A Pod with **`TZ=UTC`** will still be 20 minutes off if the node clock is 20 minutes off.

### 19.1. ACK Inspection Procedure

1. Identify which Pod/service hits API signature errors.
2. Retrieve the `nodeName` for each failing Pod.
3. Inside containers with shell tools, run **`date -u`**.
4. On the node, SRE checks **`chronyc tracking`/`sources`**.
5. Compare errors on Pods on the same node vs. other nodes.
6. Check node autoscaling/replacement, custom images, and NTP networking.
7. If one node is faulty, cordon/replace the node per runbook; never kill the entire cluster.
8. After fixing the clock, issue **a new request with a fresh signature**.
9. Enable **per-node** offset monitoring and credential refresh tracking.
10. Record root cause: NTP daemon, DNS, UDP 123, IAM, proxy, or app cache.

### 19.2. ECI Serverless Runtime

Alibaba Cloud **ECI NTP service** docs updated **01/04/2026** provide an **`NtpServer.N`** parameter when creating container groups via API. Do not assume you can SSH onto the underlying host to tune chrony; use product-supported options or ops tickets. Changing `TZ` inside a Pod does not fix NTP.

### 19.3. Dockerfile Example Only Changes Display Timezone

~~~dockerfile
FROM eclipse-temurin:17-jre
ENV TZ=UTC
COPY app.jar /app.jar
ENTRYPOINT ["java", "-jar", "/app.jar"]
~~~

This lesson does not build images. The `TZ` line makes logs easier to compare in UTC; **it runs no NTP daemon** and does not synchronize the host clock.

### 19.4. Requests Failing from Only One Node

If 1 out of 12 Pods sends bad `x-acs-date` values:
- API errors appear intermittently rather than across all requests.
- Container restarts do not fix the clock.
- Fixing node/system NTP makes more sense than applying Java time offsets.
- Correlate **pod UID, `nodeName`, `RequestId`, and source clock offset** to prove it.

## 20. Java: Viewing UTC and Local Time for the Same Instant

~~~java
import java.time.Instant;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;

public final class TimeViews {
    public static void main(String[] args) {
        Instant now = Instant.now();
        System.out.println("UTC: " + now);
        System.out.println("Asia/Ho_Chi_Minh: " +
            now.atZone(ZoneId.of("Asia/Ho_Chi_Minh")));

        String xAcsDate = DateTimeFormatter
            .ofPattern("yyyy-MM-dd'T'HH:mm:ss'Z'")
            .withZone(ZoneOffset.UTC)
            .format(now);
        System.out.println("x-acs-date candidate: " + xAcsDate);
    }
}
~~~

Both the UTC and Vietnam lines represent **one instant**. Comparing them against each other does not measure NTP offset; a trusted time reference is needed.

### 20.1. Comparing Against Reference Time

**`chronyc tracking`** or trusted NTP monitoring reports offset and status. Never use an arbitrary website's HTTP **`Date`** header to adjust production clocks, because proxies/CDNs/caches and 1-second resolution introduce inaccuracy.

With a trusted reference time, an estimate from send time $t_0$, receive time $t_1$, and server response time $t_s$ is:

\[
\widehat{\Delta t}=\frac{t_0+t_1}{2}-t_s
\]

This is only a **diagnostic estimate**, subject to asymmetric network latency, and does not replace NTP.

### 20.2. Collecting Time Metrics in the Application

You can record:
- UTC timestamps of request creation and send start.
- Duration between creation→send (monotonic timer where appropriate).
- NTP offset measured by node monitoring.
- Count of requests failing time windows.
- Error distribution by node/container/region.

Never log full `Authorization` headers or secrets to compute offsets.

## 21. Retrying and Re-Signing Requests with Fresh Time/Nonce

When a request is first signed:
- **Attempt 1:** `x-acs-date=T1`, `nonce=N1`, `signature=S1`.
- **Attempt 2:** must have fresh `T2`/`N2`/`S2` per protocol, even if business parameters are unchanged.

### 21.1. Wrong: Queueing Raw Signed HTTP Requests

~~~text
signedRequest = sign(body, timestamp=T1, nonce=N1)
queue(signedRequest)
wait 20 minutes
send(signedRequest)      # Request timestamp has expired the window
~~~

### 21.2. Right: Queue Intent and Sign at Send Time

~~~text
queue(logicalOperation)
when ready:
    credentials = credentialsProvider.getFresh()
    request = sdk.serializeAndSign(logicalOperation)
    send(request)
    # On retry, SDK creates a fresh signature per supported retry flow.
~~~

Do not manually tweak `x-acs-date` after the SDK signs. If making raw HTTP calls without an SDK, generate a fresh timestamp/nonce on **every send/retry** and canonicalize the final bytes.

### 21.3. Retrying Requests with Side Effects

If `CreateInstance`/`ModifySecurityGroup` was accepted server-side yet timed out client-side, retrying with a fresh signature **does not prevent re-executing the business action**. Require:
- **`ClientToken`/idempotency keys** supported by each API operation.
- Resource/`RequestId` state verification after timeouts.
- Bounded retries/backoff and an `UNKNOWN` outcome policy.
- Never invoke production mutations just to debug a signer.

### 21.4. Action Table

| Error | Auto-Retry? | Resolution |
| --- | --- | --- |
| Time expired/skewed | Never loop endlessly | Fix NTP and sign fresh request |
| Invalid timestamp format | No | Fix UTC serialization |
| Signature mismatch | No | Compare canonical/hash/credential |
| `InvalidAccessKeyId` | No | Check identity/rotation |
| Expired STS token | Possibly after refreshing credentials | Preserve idempotency for mutations |
| `Forbidden.RAM` | No | Fix policy/action/resource |
| Throttling/429 | Yes, bounded | Backoff, jitter, quota |
| Transient 5xx | Depends on operation | Idempotency, retry budget |
| Network timeout after mutation | Uncertain | Reconcile before retrying |
| Nonce used | Generate fresh nonce | Check for reused signed objects |

## 22. Debug Logs and RequestId Without Leaking Credentials

### 22.1. What to Log

- **UTC request created/sent/response timestamps**.
- Product, action/API version, endpoint/region.
- HTTP status, redacted service error Code/Message.
- Returned **RequestId** if available.
- SDK/credentials package versions.
- Credential provider **type**, not secrets.
- Source node/pod/container, p95, retry count.
- Measured NTP offset and last successful sync.

### 22.2. What Never to Log

- AccessKey Secret.
- STS SecurityToken.
- Full `Authorization`.
- Cookies/JWTs and credential URLs.
- Raw queries/bodies containing PII/secrets.
- Production `CanonicalRequest`/`StringToSign` if unredacted sensitive fields are present.

The Java SDK FAQ illustrates server `CanonicalRequest` in error messages, which **may contain request parameters**. Debug that only in access-restricted sandboxes/log sinks with redaction and short retention.

### 22.3. Suggested Metrics

| Custom Metric | Meaning |
| --- | --- |
| `openapi_requests_total` | Total calls/response codes |
| `openapi_auth_failures_total` | Breakdown of signature/credential/RAM errors |
| `openapi_timestamp_errors_total` | Clock/date format errors |
| `node_clock_offset_seconds` | Offset measured by chrony/agent |
| `ntp_source_unreachable` | NTP source unreachable |
| `credential_refresh_errors_total` | STS/metadata provider failures |
| `sts_token_seconds_until_expiry` | Remaining token lifetime |
| `sdk_retry_attempts_total` | Retry pressure |
| `openapi_client_latency_seconds` | Latency p50/p95/p99 |
| `openapi_request_id_missing_total` | Missing RequestId for tracing |

Metric names are **suggestions**, not assumed CloudMonitor/ARMS built-ins. Use reasonable label cardinality; never put full `RequestId` values into metric labels to prevent cardinality explosion.

### 22.4. Support Ticket Evidence Sufficient for Correlation

Provide:
- `RequestId`.
- UTC timestamps and incident window.
- Product/action/endpoint/region.
- SDK version + Java/OS.
- Error Code/Message + HTTP status.
- Filtered NTP status/offset.
- List of affected nodes/pods and steps tried.
- **Never** send root AKs or STS tokens.

## 23. Distinguishing Clock Skew from Other Security Failures

| Symptom | Other Causes to Rule Out | Difference |
| --- | --- | --- |
| HTTP 403 | RAM deny, role trust, resource policy | Correct NTP still gets denied |
| `SignatureDoesNotMatch` | Wrong body/method/headers, AK secret | Fixing clock alone won't help |
| `InvalidSecurityToken` | Expired token/wrong session | Fresh timestamp won't help |
| SSL/TLS handshake failed | Root CA, expired cert, proxy | Fails before/outside signing layer |
| DNS resolution failure | VPC DNS, endpoint typo | Request never reaches signing verification |
| `RequestTimeout` | Network/proxy/backend | Not `RequestTimeTooSkewed` |
| `TooManyRequests`/Throttling | QPS/quota | Fix rate/backoff, not clock |
| `SignatureNonceUsed` | Reused nonce | Clock is fine, nonce is stale |
| 404/`UnsupportedAPIVersion` | Wrong action/endpoint/version | Not timestamp |
| OSS presigned URL 403 | Expiry, method/header mismatch, wrong region | Must consult OSS V4 docs specifically |

### 23.1. TLS Certificate Dates and Clock Skew

If the OS clock is severely wrong, **TLS certificate `NotBefore`/`NotAfter` validation** can also fail, occurring **before OpenAPI signature verification**. So when a host suffers both TLS errors and expired timestamps, checking **host NTP** becomes doubly urgent.

### 23.2. Security Warning for Multi-Hour Clock Skew

Drifts of several hours can:
- Break STS/certificate validity conditions.
- Corrupt audit/event ordering.
- Break schedulers/signed URLs.
- Create vulnerabilities if a team accidentally disables time checks.
- Cause delayed or duplicated retries.

**Never disable signature verification or widen client-side time windows** as a fix. Fix the time source and the code properly.

## 24. Hypothetical Incident: One ACK Worker Node Drifts by 21 Minutes

### 24.1. Context

A team deploys a Java/Spring Boot service on ACK:
- 10 Pods running the exact same Docker image.
- 9 Pods run on ECS nodes with healthy chrony.
- 1 Pod runs on a newly autoscaled node where NACL blocks NTP egress UDP 123.
- Pods call ECS **`DescribeRegions`** via Java SDK V2 with RAM role identity.
- Gateway rejects timestamps per signing rules.
- Only a fraction of requests fail under load balancing.

These parameters are **for educational simulation**, not a real Alibaba Cloud outage.

### 24.2. Timeline Signals

| UTC Time | Event | Symptom |
| --- | --- | --- |
| 04:00 | Node autoscales up | Lacks sufficient NTP references |
| 04:05 | Worker on node calls OpenAPI | Portion of HTTP calls fail |
| 04:08 | SRE sees auth failure alert | Error rate rises ~10% |
| 04:10 | Check `chronyc tracking` | Faulty node is +21 minutes fast |
| 04:12 | Inspect VPC rules | UDP 123/NTP unreachable |
| 04:20 | Fix network/chrony per runbook | Offset returns within budget |
| 04:23 | SDK constructs fresh requests | Timestamp errors drop |
| 04:30 | Reconciliation | Zero mutations since calls were read-only |

### 24.3. Why Restarting the Pod Does Not Fix It

Pods share the **host kernel clock**. Restarting on the same node retains the skew. Only fixing node NTP or rescheduling onto healthy nodes per SOP resolves the root cause. Simply increasing HTTP retries can trigger **throttling and log inflation**.

### 24.4. Detection and Prevention

- NTP health checks in ECS node bootstrap/AMI.
- CloudMonitor/agent **clock offset** metrics where supported by tooling.
- Alert on offset **before** reaching 15 minutes; pick an internal budget like <60 seconds with margin.
- Break down error alerts by **`nodeName`**.
- Never put node-clock-fixing privileges into application containers.
- Never leave signed requests sitting in queues.
- Distinguish time skew from `Forbidden.RAM` to avoid granting excess permissions.

## 25. Hypothetical Incident: Java Appends `Z` to Vietnam Local Time

### 25.1. Bug in Code

~~~java
// WRONG: generates LocalDateTime in machine timezone then appends 'Z' as if UTC.
// If local time is 11:00 +07, output "11:00Z" is off by 7 hours.
String wrong = java.time.LocalDateTime.now()
    .format(java.time.format.DateTimeFormatter
        .ofPattern("yyyy-MM-dd'T'HH:mm:ss'Z'"));
~~~

This runs without throwing exceptions and outputs a **syntactically valid string**, yet the instant is badly wrong.

### 25.2. Correct Approach

~~~java
// RIGHT: always format an Instant explicitly in UTC.
java.time.Instant instant = java.time.Instant.now();

String correct = java.time.format.DateTimeFormatter
    .ofPattern("yyyy-MM-dd'T'HH:mm:ss'Z'")
    .withZone(java.time.ZoneOffset.UTC)
    .format(instant);
~~~

### 25.3. Test Across Multiple Timezones

Unit tests should run/verify against:
- `Asia/Ho_Chi_Minh`.
- `UTC`.
- `America/Los_Angeles` (with DST).
- `Europe/Berlin` (with DST).
- Fixed `Clock` in tests.

Using **`Instant`** ensures UTC output is unaffected by the machine's default `ZoneId`. Using `LocalDateTime` couples output to the default timezone and typically breaks V3 `x-acs-date`.

### 25.4. Do Not Confuse Format Errors with Skew

Timestamp **`2026-11-29T11:00:00Z`** is valid ISO8601 yet wrong if local time was 11:00+07. The failure surfaces as "expired/future timestamp" rather than `InvalidTimeStamp.Format`. Always verify **instant semantics**, not just regexes.

## 26. Hypothetical Incident: Signing Before Queueing

A scheduled batch job:
1. Creates `SignedRequest` at **04:00 UTC**.
2. Pushes raw request onto an internal queue.
3. Downstream pool slows down; worker dequeues at **04:19 UTC**.
4. HTTP send reuses old **`Authorization` and `x-acs-date`**.
5. Gateway rejects the stale timestamp.

### 26.1. Architectural Fix

~~~mermaid
flowchart TD
    CREATE["Business task created"] --> Q["Durable queue: operation intent only"]
    Q --> WORK["Worker picks item"]
    WORK --> TOKEN["Credentials provider obtains valid role token"]
    TOKEN --> SERIAL["SDK serializes operation now"]
    SERIAL --> SIGN["Generate fresh x-acs-date, nonce, signature"]
    SIGN --> SEND["Send HTTPS request promptly"]
    SEND --> RESULT{"Outcome known?"}
    RESULT -->|Yes| DONE["Persist result and RequestId"]
    RESULT -->|Unknown| REC["Reconcile resource / retry with business idempotency"]
~~~

**Never queue raw `Authorization` or STS Tokens.** Store permission-scoped operation metadata, never full credentials.

### 26.2. Retrying After a Network Timeout

A protocol-compliant retry requires a fresh signature. However, a mutating API that already executed may time out due to a lost response. Use an **operation-specific `ClientToken`** (if supported) and query state before retrying.

### 26.3. Measuring Delay

Metrics:
- **`queued_at`**.
- **`dequeued_at`**.
- **`request_signed_at`**.
- **`http_send_started_at`**.
- **`http_completed_at`**.

If **`signed_at`→`send_started_at`** is large, the cause is queueing architecture rather than NTP. Adjusting clocks will not help.

## 27. Lab A: Offline V3 Signature and Canonicalization

**Objective:** master canonicalization and Hash/HMAC **without calling live OpenAPI**.

### 27.1. Preparation

- JDK 17+.
- Offline Java test file from section 14 (**do not create extra files outside lesson scope during STEP4**; learners create it in their own lab).
- No AccessKeys, RAM, cloud account, or networking needed.
- Official V3 test vector from references.

### 27.2. Steps

1. Copy `V3OfflineVector` into the learner's IDE/test project.
2. Run offline.
3. Verify empty payload SHA256 against the official digest.
4. Verify canonical request SHA256 matches the test vector.
5. Change method **POST → GET**; observe canonical hash changes.
6. Change query order; observe hash changes if raw string is not re-canonicalized.
7. Change `Content-Type` and add it properly to `SignedHeaders`; observe hash changes.
8. Change one character in `x-acs-date`; observe hash changes.
9. Test body **{}** instead of empty body; verify hashes differ.
10. Restore the vector so the test passes.
11. Explain why secrets must never be logged.
12. Turn assertions into unit tests without calling live APIs.

### 27.3. Sample Result Table

| Experiment | Expected | Actual | Pass? |
| --- | --- | --- | --- |
| Empty payload SHA256 | `e3b0c4...` | ... | ... |
| Canonical hash from official vector | `7ea064...` | ... | ... |
| Change method | Different hash | ... | ... |
| Change `x-acs-date` | Different hash | ... | ... |
| Change body empty → `{}` | Different hash | ... | ... |
| Reset test vector | Original hash | ... | ... |

Never fabricate Actual values before running the lab.

### 27.4. Advanced Exercise: Percent-Encoding

Construct a query containing:
- Spaces.
- Vietnamese characters.
- Asterisk **\***.
- Tilde **~**.
- Slash **/** inside a value.
- Empty value.

Write an RFC3986 percent-encoder for each name/value, sort properly, and cross-check docs. Verify how **`java.net.URLEncoder`** differs from RFC3986 (space becomes **+**) and convert per OpenAPI rules without double encoding.

## 28. Lab B: Simulating Timezones and Clock Skew in Java

**Objective:** demonstrate the "appending Z to local time" bug and requests older than 15 minutes.

### 28.1. Using `Clock.fixed` to Test

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;

public class ClockSkewLab {
    public static void main(String[] args) {
        Instant serverNow = Instant.parse("2026-11-29T04:00:00Z");

        Clock correct = Clock.fixed(serverNow, ZoneOffset.UTC);
        Clock fast = Clock.offset(correct, Duration.ofMinutes(17));
        Clock slow = Clock.offset(correct, Duration.ofMinutes(-17));

        long correctSkew =
            Duration.between(serverNow, correct.instant()).getSeconds();
        long fastSkew =
            Duration.between(serverNow, fast.instant()).getSeconds();
        long slowSkew =
            Duration.between(serverNow, slow.instant()).getSeconds();

        System.out.println("correct=" + correctSkew);
        System.out.println("fast=" + fastSkew);
        System.out.println("slow=" + slowSkew);

        if (correctSkew != 0 || fastSkew != 1020 || slowSkew != -1020) {
            throw new AssertionError("Unexpected clock offsets");
        }
    }
}
~~~

**This simulation does not modify the OS clock**, making it safer than running `set-time` commands on production ECS.

### 28.2. Scenarios to Reason About

| Scenario | Offset | Expected per V3 Window |
| --- | ---: | --- |
| Accurate clock | 0 s | Passes time check |
| Clock 4 minutes slow | -240 s | Within 15-minute window if other conditions hold |
| Clock 17 minutes slow | -1020 s | Too old, invalid |
| Clock 17 minutes fast | +1020 s | Time invalid per gateway policy |
| Valid timestamp, nonce reused | 0 s | May be rejected for nonce reuse |
| Valid timestamp, wrong secret | 0 s | Signature mismatch |
| Valid timestamp, missing RAM | 0 s | `Forbidden.RAM` |

**Note:** table is an explanatory model; it makes no live gateway calls and does not guarantee a single uniform error code for future times. Verify product behavior via docs/logs.

### 28.3. Timezone Test

1. Use fixed `Instant` **2026-11-29T04:00:00Z**.
2. Format in `Asia/Ho_Chi_Minh`: local result **11:00+07**.
3. Format in UTC: result **04:00Z**.
4. Create `LocalDateTime` 11:00 and append `Z`: it represents **11:00 UTC**, off by 7 hours.
5. Explain why merely switching OS timezone to UTC does not fix clock drift.
6. Add a unit test catching wrong formatting.

## 29. Lab C: Time Synchronization on an ECS Sandbox

**Prerequisites:** authorized Linux or Windows **ECS sandbox** for inspection; dedicated RAM instance role/credentials if testing read-only APIs; never alter production NTP or run mutating APIs.

### 29.1. Linux Branch

1. Run **`date -u`**, record UTC.
2. Run **`timedatectl status`**.
3. Run **`chronyc tracking`**.
4. Run **`chronyc sources -v`**.
5. Check whether the selected NTP source is reachable.
6. Read offset/leap status/last update.
7. Check UDP 123 firewall policy only if errors occur.
8. Run Java `TimeViews` to prove UTC/local consistency.
9. If NTP needs fixing in the sandbox, follow ECS docs with admin permissions and approval.
10. Re-test offset and read-only SDK API if permitted.
11. Record before/after `RequestId`/error rates.
12. Clean up credentials/temp resources.

### 29.2. Windows Branch

1. Run **`w32tm /query /status`**.
2. Run **`w32tm /query /peers`**.
3. Read Source / Last Successful Sync Time.
4. Run **`Get-Date`**, **`ToUniversalTime`**, **`Get-TimeZone`**.
5. Verify W32time uses an approved source.
6. If sync fails, have the owner check config/UDP 123/GPO; never reset prod directly.
7. After sandbox fix, re-run diagnostics and Java UTC test.
8. Save results without secrets.

### 29.3. Verification Log Template

| Host | OS | UTC observed | NTP source | Offset | OpenAPI Code | RequestId |
| --- | --- | --- | --- | --- | --- | --- |
| `ecs-sandbox-a` | Linux | ... | ... | ... | ... | ... |
| `ecs-sandbox-b` | Windows | ... | ... | ... | ... | ... |

Never invent offsets or `RequestId` values.

## 30. Lab D: Read-Only Java SDK and Error Handling

**Prerequisites:** Alibaba Cloud sandbox account, **read-only RAM role**, ECS Java SDK per SDK Center, region-matched ECS endpoint, VPC/network, and wired credentials. If no cloud account is available, stop at unit tests; never create new AKs just to finish the lab.

### 30.1. Safe Workflow

1. Create a Java test project with SDK V2 and **`credentials-java`**, pinning versions.
2. Pick **`DescribeRegions`** or another authorized read-only API.
3. Initialize the Credentials provider (RAM role/OIDC/STS) per runtime.
4. Initialize Tea Config with a documented product/region endpoint.
5. Call the API and save **`Code`/`RequestId`/latency** if returned.
6. In the sandbox, test an **under-privileged role** to observe RAM denial.
7. Test a controlled invalid region/operation (non-mutating).
8. Never intentionally put bad AKs or real secrets into code.
9. To simulate time skew, use a **fake HTTP gateway/mock signer**, never adjust production clocks.
10. Compare error classification against section 10.
11. Observe transient 429/5xx responses via mocks, applying bounded retries.
12. Clean up test identities and confirm no AccessKeys in logs.

### 30.2. No Need to Disable Signature Validation to Test

Many labs skip signature checks or use root credentials "for simplicity," defeating the security purpose. Without cloud permissions, learners can complete the lab using the **offline signature test vector**, local mock responses, and Java unit tests.

### 30.3. Evaluation Table

| Test | Expected | Actual | Pass? |
| --- | --- | --- | --- |
| Valid provider, read permission | Read-only request succeeds | ... | ... |
| Valid signature, RAM denied | Permission error | ... | ... |
| Mock signature mismatch | Error properly classified | ... | ... |
| Mock time expired | Diagnostics point to NTP | ... | ... |
| Simulated STS expired | Credential refresh logic | ... | ... |
| Simulated timeout | Reconciliation/idempotency logic | ... | ... |
| Logs | Zero secrets/tokens | ... | ... |

## 31. Fault-Injection Matrix for Request Signing

| Test ID | Simulation | Expected Result |
| --- | --- | --- |
| S01 | Accurate UTC clock | Valid timestamp |
| S02 | Local timezone UTC+7 | UTC serialization preserves instant |
| S03 | Wrongly append `Z` to `LocalDateTime` | 7h-skewed timestamp caught by unit test |
| S04 | Client 17 minutes fast | Time validity fails |
| S05 | Client 17 minutes slow | Expired timestamp |
| S06 | Reuse signed request after 20 minutes | Request rejected |
| S07 | Reuse nonce | Nonce uniqueness violation per product |
| S08 | Missing STS token | Auth fails |
| S09 | Expired STS token | Refresh/new request, not clock change |
| S10 | Mismatched AK ID/Secret | Signature fails |
| S11 | RAM deny | Forbidden; not fixed by re-signing |
| S12 | HTTP method altered post-signing | Signature fails |
| S13 | Wrong query order/percent encoding | Canonical mismatch |
| S14 | Proxy alters Host/Content-Type | Canonical mismatch |
| S15 | Empty body vs. `{}` | Different SHA |
| S16 | Java body serialization changes after signing | Mismatch |
| S17 | ECS chrony source unreachable | Clock offset alert |
| S18 | ACK Pod on skewed node | Errors localized to `nodeName` |
| S19 | Retry mutation with fresh nonce | Business idempotency still required |
| S20 | SDK version/product signature mismatch | Cross-check SDK metadata |
| S21 | OSS V4 request signed with ACS3 | Wrong protocol; read OSS docs |
| S22 | SDK app logs full `Authorization` | Security FAIL |
| S23 | Valid request time, wrong API version | Metadata error |
| S24 | NTP fixed, retry old raw signed request | Can still fail; must re-sign |

### 31.1. What Counts as PASS?

Not merely "HTTP 200." A thorough test must prove:
- Correct UTC timestamps matching real time.
- Identical request bytes yield matching hashes/HMACs.
- SDK picks the right credential provider and refreshes tokens.
- Errors classify accurately across time/auth/authorization/API.
- Zero secrets leaked.
- Zero unintended side effects or costs.
- Retries bounded and idempotent per contract.
- Incidents/traces retain `RequestId`.

## 32. Production Runbook: Mass Timestamp and Signature Errors

### 32.1. Stabilize Before Remediating

When 400/403 error rates spike after a rollout:
1. Open an incident; identify owner/on-call and blast radius.
2. **Halt the rollout** of any newly changed SDK/node image/proxy if correlated.
3. Throttle retries to avoid throttling storms, log bloat, and cost.
4. Never disable TLS verification, signing, or RAM authorization.
5. Mark timed-out mutating APIs as **UNKNOWN** until reconciled.
6. Never grant a root AK to "retry."

### 32.2. Gather Evidence

| Evidence | What to Collect |
| --- | --- |
| UTC incident window | Start time, correlation with deployments |
| Product/Action/Version | API metadata and endpoint |
| Code/Message/HTTP status | Time, signature, credential, RAM, or quota error |
| RequestId | Correlate requests and support tickets |
| SDK/Credentials versions | Java SDK and provider runtime |
| Host/Pod/nodeName | Node-specific or fleet-wide errors |
| Current UTC, `x-acs-date` | Formatting or expiry issues |
| NTP source/offset/last sync | `chrony` or `W32time` |
| Credential provider type | AK, STS, RAM role/OIDC |
| STS expiry | Whether token is still valid |
| Proxy/header changes | Whether Host/path/content-type/body mutated |
| Retry attempts | System and cost impact |

### 32.3. Branch-by-Branch Investigation

**Clock/time:**
- Compare current UTC with the actual `x-acs-date` sent.
- Check `chronyc tracking`/`sources`; Windows `w32tm`.
- Distinguish timezone conversion bugs from OS clock drift.
- After fixing NTP per runbook, **send a newly signed HTTP request**.

**Signature:**
- Compare `CanonicalRequest` and `StringToSign` if error details provide them.
- Check query sorting, header inclusion, and body SHA-256.
- Verify SDK/proxy and the exact AccessKey Secret source.
- Use **offline vectors**, never live production mutations.

**Authorization:**
- Check RAM Action/Resource/Condition.
- Check role trust/STS token/session expiry.
- Check endpoint/action/API version.
- Never alter clocks to fix **`Forbidden.RAM`**.

### 32.4. Recovery Verification

- Per-host clock offset back inside internal SLO.
- Previously failing Pods re-sign fresh requests and succeed on read-only ops.
- Signature and STS refresh errors return to baseline.
- Zero duplicate cloud resources or billing anomalies.
- Retry backlog/throttling under control.
- Logs contain zero secrets; ticket records `RequestId`, time source, and root cause.
- Action items filed for NTP/network/SDK/CI to prevent recurrence.

## 33. OSS and Presigned URLs: Similar Clock Errors, Different Signing

A Java backend may call **ECS OpenAPI** while also generating **OSS presigned URLs**:
- OpenAPI V3 uses **ACS3-HMAC-SHA256** and header **`x-acs-date`**.
- OSS data plane uses its own signature; docs recommend **OSS Signature V4** with **`x-oss-date`**, **OSS4-HMAC-SHA256**, credential scope, and expiration.
- OSS returns **`RequestTimeTooSkewed`** when request time violates OSS limits.

### 33.1. Causes of OSS 403s

- The machine **generating the signature/URL** has clock skew.
- The URL expired or is not yet valid.
- Signed as GET then sent as HEAD/PUT.
- Signed headers mismatch the actual request.
- Bucket/region/endpoint mismatch.
- AK/STS session expired or lacks permissions.
- Invalid OSS V4 signing fields.

**Never fix OSS `SignatureDoesNotMatch` using ACS3 OpenAPI V3 code.** Use the OSS SDK and OSS docs.

### 33.2. Browser Timezone Is Not Always the Deciding Factor

If the backend creates a presigned URL using the server clock and a browser sends that URL, OSS evaluates the time/fields **signed into the URL** and the incoming request, not the browser's display timezone. Investigate **who generated the timestamp**, who sent it, and when the URL was used; never blame every 403 on a customer's laptop clock.

### 33.3. Never Modify URLs After Signing

URL query parameters hold a signature computed over exact fields. Altering `x-oss-date`, `expires`, paths, or re-encoding arbitrarily invalidates the signature. When a URL expires, generate a **new** URL via the SDK with valid credentials and verified business permissions.

## 34. Security and Cost Control

### 34.1. Credential Protection

- Prefer **RAM role/STS/OIDC** where supported by the environment.
- Never hard-code AccessKey Secrets in JARs, repos, Dockerfiles, or Nacos Config.
- Grant least-privilege RAM permissions.
- Use singleton/reused Credentials providers with temporary auto-refresh.
- Protect ECS instance metadata with IMDSv2 where supported.
- Prevent untrusted Pods from accessing node role credentials.
- Use Secrets Manager/KMS for credentials unobtainable via RAM roles.
- Rotate/revoke credentials per policy; audit actions on suspected leaks.
- Never print `Authorization`, STS tokens, or private signing keys in logs.

### 34.2. Networking, TLS, and NTP

- Use official HTTPS endpoints.
- Never disable TLS hostname/certificate verification when clocks are skewed.
- Ensure proxies do not rewrite signed methods/paths/headers/bodies.
- VPC SGs/NACLs/DNS must permit traffic to appropriate NTP sources, typically UDP 123.
- Do not use public NTP domains on private networks when internal NTP is supported.
- Lock down security on CI jobs authorized to create signed requests.

### 34.3. Cost from Retry Storms

A permanent signing error can trigger:
- Thousands of OpenAPI retries.
- Throttling and token refresh overhead.
- Bloated SLS/ARMS logs and traces.
- Elevated CPU/connections on ECS/ACK.
- Duplicate resources/requests for non-idempotent mutations.

Therefore: bound retries, classify nonretryable errors, attach budgets/tags/alerts, and never dispatch raw signed requests from delayed queues.

### 34.4. Illustrative SLOs

An operations team might set:
- Normal node clock offset **under 30 seconds**, alert before 60 seconds.
- 99.99% of signed requests carry timestamps within the permitted window.
- 0 AccessKey Secrets/STS tokens in logs.
- Zero duplicate cloud mutations from retries.
- Alert on rising time skew before hitting 15 minutes.
- Detection and remediation SLAs per incident severity.

**These are self-defined targets**, not default Alibaba Cloud SLAs or alert thresholds.

## 35. Quick Troubleshooting Table

| Question | If Not True |
| --- | --- |
| Are Endpoint/Action/API version right? | Check SDK Center/OpenAPI metadata |
| Using the right signature protocol for the product? | Do not mix OSS with OpenAPI |
| Is `x-acs-date` UTC ISO8601? | Use `Instant.now`/UTC formatter |
| Is the OS clock actually synced? | `chronyc`/`W32time`/NTP agent |
| Is the request signed right before sending? | Move signing into the send path |
| Fresh nonce per attempt? | Do not reuse raw `SignedRequest` |
| Query/headers/body identical to when signed? | Check serializer/proxy |
| Signed `Content-Type` matches wire header? | Inspect final headers |
| Body SHA computed from final bytes? | Offline hash test |
| AccessKey ID/Secret match? | Check credential provider; never log secrets |
| STS `SecurityToken` valid and same session? | Refresh provider |
| RAM Action/Resource permitted? | Check least-privilege policy |
| Is 403 due to auth or RAM? | Read Code/Message/RequestId |
| Mutation retry includes `ClientToken`? | Use API-specific idempotency |
| NTP source reachable on UDP 123? | Network/DNS/SG checks |
| Errors from a single node? | Compare `nodeName`/chrony |
| Logs free of `Authorization` leaks? | Redaction/security scan |
| `RequestId` attached to incident ticket? | Enable sanitized errors |
| SDK/node-image upgrades canaried? | Regression tests and rollback |

### 35.1. Myths to Avoid

- **Vietnam timezone +07 does not mean 7 hours of clock skew.**
- **Setting `TZ=UTC` inside a container does not fix host clock drift.**
- **Signature V3 and Java SDK V2 are two different version concepts.**
- **Old signed requests cannot be reused arbitrarily after 20 minutes.**
- **A fresh nonce does not make a mutation idempotent.**
- **An unexpired token does not prove the request timestamp is valid.**
- **A valid HMAC does not substitute for RAM permissions.**
- **Checking HTTP status alone is insufficient; read Code/Message.**
- **Not all Alibaba Cloud APIs share the same signature.**
- **Do not hash a Java object directly; hash the exact bytes sent.**
- **Signature mismatches can stem from proxy rewrites or wrong secrets, not just NTP.**
- **Having an NTP daemon installed does not prove the clock is synchronized.**
- **Restarting a Pod does not fix the node's kernel clock.**
- **Escalating to a root AK or disabling TLS is never a safe debugging step.**

## 36. Production Checklist

- [ ] Select the exact OpenAPI operation/action/region/endpoint.
- [ ] Pin product SDK versions and run security scans.
- [ ] Use a Credentials provider for RAM roles/STS/OIDC where supported.
- [ ] Reuse/cache/refresh the Credentials Client.
- [ ] Never store root AKs or STS tokens in source or logs.
- [ ] Let the SDK sign automatically; only self-sign if necessary with V3 offline test vectors.
- [ ] `x-acs-date` is UTC ISO8601 from an NTP-synced OS clock.
- [ ] Fresh nonce on every HTTP attempt.
- [ ] STS `SecurityToken` matches session and is signed per V3.
- [ ] Method/URI/query/headers/body never mutate after signing.
- [ ] RFC3986 query encoding, payload SHA256, and header sorting verified if native-signing.
- [ ] ECS Linux `chrony` and NTP sources have offset monitoring.
- [ ] ECS Windows `W32time` source/last sync are monitored.
- [ ] ACK/ECI runtime clocks tied to node/container providers are checked.
- [ ] Network access to approved NTP endpoints/UDP 123 configured.
- [ ] Clock drift alerts fire well before the 15-minute threshold.
- [ ] Never run time-altering commands in production outside runbooks.
- [ ] Never disable TLS/verification or fudge request timestamps to mask errors.
- [ ] Classify errors by Code, Message, and RequestId.
- [ ] Do not confuse `InvalidTimeStamp` with `SignatureDoesNotMatch` or `Forbidden.RAM`.
- [ ] API mutations use `ClientToken`/reconciliation on retries.
- [ ] Never queue raw `Authorization` headers or signed HTTP objects.
- [ ] Logs/traces redact secrets; avoid high-cardinality `RequestId` metric labels.
- [ ] Maintain offline signature tests, timezone tests, and clock-skew fault injection.
- [ ] Maintain canary rollout/rollback for Java SDKs, OS images, and proxies.
- [ ] Maintain cost alerts, SDK retry budgets, and owner/on-call runbooks.

## 37. Review Questions

1. What does HMAC protect that HTTPS/TLS does not handle the same way?
2. Why is the AccessKey Secret never sent in headers?
3. What are the components of V3 `CanonicalRequest`?
4. Do an empty body and `{}` share the same SHA256?
5. Why does changing `Content-Type` after signing break the signature?
6. Distinguish OpenAPI V3, legacy RPC V1, and OSS V4.
7. What format and time window does `x-acs-date` require?
8. Why doesn't the `Asia/Ho_Chi_Minh` timezone itself cause errors?
9. Does Java `Instant.now()` fix a skewed host clock?
10. List three causes of `SignatureDoesNotMatch` besides clock skew.
11. List three ways to detect an ACK node with broken NTP.
12. What do `chronyc tracking` and `sources` tell you?
13. On Windows, what does `W32time` `Source` indicate?
14. How does STS `Expiration` differ from request timestamp validity?
15. How do a nonce and `ClientToken` differ?
16. Why shouldn't you blindly retry a Create API after a request timeout?
17. If client `CanonicalRequest` differs from the server's, what do you check first?
18. Why don't you need to log AccessKeys to identify the SDK credential chain?
19. When must you use the OSS SDK instead of the Tea OpenAPI client?
20. Which fields belong in an evidence-rich incident ticket without leaking secrets?
21. How do you test clock skew in Java without altering the host clock?
22. Why shouldn't you change NTP timezone settings to fix HTTP signature failures?
23. Why is node clock monitoring still necessary even when the SDK signs accurately?
24. What is needed to ensure operation retries do not create duplicate resources?
25. Write a 10-step runbook to resolve signing errors when an ACK Pod drifts by 20 minutes.

## 38. Official Documentation References

References verified in **2026**. Re-verify product SDK/release/region/protocol before deployment.

### 38.1. Alibaba Cloud OpenAPI and Java SDK

1. [OpenAPI — Request syntax and signature method V3](https://www.alibabacloud.com/help/en/sdk/product-overview/v3-request-structure-and-signature) — **ACS3-HMAC-SHA256**, canonical request, `x-acs-date`, test vector, and FAQ; updated **28/08/2026**.
2. [Java SDK V2 — Manage access credentials](https://www.alibabacloud.com/help/en/sdk/developer-reference/v2-manage-access-credentials) — default chain, STS/RAM role/OIDC, and reusing providers; updated **21/06/2026**.
3. [Java SDK V2 — Integrate product SDK](https://www.alibabacloud.com/help/en/sdk/developer-reference/v2-java-integrated-sdk) — SDK Center, typed OpenAPI calls; updated **11/09/2026**.
4. [Alibaba Cloud SDK — Java FAQ](https://www.alibabacloud.com/help/en/sdk/developer-reference/java-faq) — `SignatureDoesNotMatch`, Server `CanonicalRequest`, and credential errors.
5. [Java SDK V2 — Common dependencies and Config](https://www.alibabacloud.com/help/en/sdk/developer-reference/v2-java-sdk/) — Tea OpenAPI `Config` and connection parameters.
6. [OpenAPI — Get RequestId](https://www.alibabacloud.com/help/en/openapi/support/how-to-get-requestid) — error response/`RequestId` troubleshooting.
7. [Legacy RPC — Common Parameters](https://www.alibabacloud.com/help/en/user-center/developer-reference/common-parameters) — `AccessKeyId`, `Timestamp`, `SignatureNonce`, HMAC-SHA1.
8. [Legacy RPC — Signature](https://www.alibabacloud.com/help/en/user-center/developer-reference/signature) — V1 canonical query and encoding.

### 38.2. NTP and Product Error References

9. [ECS — Synchronize ECS clocks with NTP](https://www.alibabacloud.com/help/en/ecs/user-guide/alibaba-cloud-ntp-server/) — `chrony`/`ntpd`/`W32time`, NTP domains; updated **15/05/2026**.
10. [ECI — Configure NTP service](https://www.alibabacloud.com/help/en/eci/user-guide/configure-the-ntp-service) — `NtpServer.N` and container time; updated **01/04/2026**.
11. [OSS — Resolve RequestTimeTooSkewed](https://www.alibabacloud.com/help/en/oss/the-the-difference-between-the-request-time-and-the-current-time-is-too-large-error-message-is-returned) — 15-minute skew limit; updated **21/06/2026**.
12. [OSS — HTTP 403 errors](https://www.alibabacloud.com/help/en/oss/user-guide/http-403-error-code) — `AccessDenied`, `RequestTimeTooSkewed`, wrong signature.
13. [OSS — POST V4 signature](https://www.alibabacloud.com/help/en/oss/developer-reference/signature-version-4-recommend) — OSS4-HMAC-SHA256 and `x-oss-date`.
14. [OSS — V1 Authorization header signatures](https://www.alibabacloud.com/help/en/oss/developer-reference/include-signatures-in-the-authorization-header) — Date/GMT and OSS-specific canonicalization.
15. [SLS — Common error codes](https://www.alibabacloud.com/help/en/sls/developer-reference/error-codes) — `RequestTimeExpired`, `InvalidRequestTime`.
16. [API Gateway — OpenAPI control-plane error codes](https://www.alibabacloud.com/help/en/api-gateway/traditional-api-gateway/support/control-openapi-error-code-table) — `InvalidTimeStamp.Expired`, `SignatureDoesNotMatch`.
17. [OSS — Signed URL FAQ](https://www.alibabacloud.com/help/en/oss/issues-related-to-the-signed-url-of-an-object) — signing/expiry/method mismatch.

**Version and scope:** Error codes and time windows are **endpoint/product-specific**. Do not apply OSS V4 or SLS signing across all OpenAPI V3 APIs. Java snippets in this lesson are educational sample code and offline unit tests, not compiled or deployed in STEP 4.

## 39. Conclusion

**Request signing** authenticates requests using canonicalized HTTP content and secret credentials. For Alibaba Cloud OpenAPI V3, the SDK computes **ACS3-HMAC-SHA256** from **HTTP method, URI, query, headers, and payload SHA-256**; header **`x-acs-date`** must express valid, sufficiently fresh UTC time, and **`nonce`** must be unique per request. **STS tokens** must accompany an unexpired temporary AK pair, while **RAM policies** decide whether resource actions are permitted.

In Java/Spring Boot, rely on **SDK V2 and Credentials providers** instead of writing custom production signers; use Java **`Instant`/UTC**, sync OS clocks via **NTP/chrony/W32time**, and never reuse stale `Authorization` headers across retries. On errors, inspect **Code, Message, RequestId**, separating time skew from canonicalization, credentials, STS expiry, and RAM denial. Look for clock skew at the **ECS host/ACK node/ECI runtime** rather than changing timezones, disabling TLS/signatures, or granting root permissions.

Combining **NTP monitoring, least-privilege credentials, token refresh, HTTPS, offline test vectors, idempotent retries, log redaction, and cost/incident alerts** keeps Java applications operating Alibaba Cloud OpenAPI securely, verifiably, and resiliently.
