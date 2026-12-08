# OSS Returning Signature, URL Expiration, or Access Errors: Diagnosis and Remediation

## 1. Context and Objectives

A Spring Boot application may access Alibaba Cloud Object Storage Service (OSS) smoothly from ECS yet fail when running on ACK. For the exact same image file, user A downloads it while user B gets HTTP 403; a newly generated URL works for a few minutes then stops; or direct browser uploads fail even though the backend issued a presigned URL. The symptoms look identical at the HTTP level, yet the root cause can lie in **signatures, clock/timing, STS credentials, RAM policies, bucket policies, object ACLs, CORS, endpoints, or CDN**.

This lesson sits in the **Troubleshooting** chapter of module `CLOUD_PROVIDERS_ALIBABA`, the hands-on Alibaba Cloud operations module covering accounts and RAM, VPC, ECS, OSS, RDS, containers, serverless, monitoring, security, and cost optimization. It centers on an **evidence-based** investigation workflow for three problem classes:

1. **Signatures:** `SignatureDoesNotMatch` or invalid V4 signature.
2. **Expiration:** expired presigned URL, clock skew, or expired STS credentials.
3. **Permissions:** `AccessDenied`, explicit deny, missing `oss:GetObject`/`oss:PutObject` permissions, network access restrictions, or public access blocks.

After this lesson, learners can:

- Read OSS XML error responses, recognizing `Code`, `Message`, `RequestId`, `HostId`, `EC`, and authorization details when present.
- Distinguish **identity authentication**, **signature verification**, **time validation**, **operation authorization**, and **browser CORS**.
- Analyze `x-oss-*` parameters on V4 signed URLs and actual expiration rules.
- Fix common issues involving HTTP methods, signed headers, URI encoding, endpoints/regions, STS tokens, and proxies/CDNs.
- Inspect RAM/Bucket Policies to spot missing Allows or explicit Denies without granting broad permissions just to silence errors.
- Safely generate and test presigned URLs using the OSS SDK for Java/Spring Boot, with logging/tracing that never leaks URLs or secrets.
- Build a runbook for production failures, rehearse reproduction in a lab bucket, and verify recovery.

**Running scenario:** the `order-api` service on ACK issues URLs to download invoices from a private OSS bucket. Everything worked in staging; after moving to production, some users hit 403. The team must determine whether URLs have invalid signatures, expired, or are blocked by access policies—without switching the bucket to `public-read` as a "quick fix."

> **Safety principle:** a presigned URL is a **bearer capability**: anyone holding the valid URL can execute the signed action during its validity window, subject to active policies. Never share complete URLs, query strings containing signatures/tokens, AccessKeys, or customer-data responses in public tickets.

## 2. Which Layers Inspect an OSS Request?

```mermaid
flowchart TD
    U[Client / Browser / Backend] --> D[DNS, TLS, endpoint, region]
    D --> R[OSS receives HTTP request]
    R --> M{Authentication mode?}
    M -->|Authorization header| H[Verify header signature]
    M -->|Presigned URL| Q[Verify query signature]
    M -->|Anonymous| A[Evaluate public access]
    H --> T[Time / credential / token validity]
    Q --> T
    T --> P[RAM, STS session, bucket policy, ACL, conditions]
    A --> P
    P --> O{Operation permitted?}
    O -->|Yes| S[GetObject, PutObject, HeadObject...]
    O -->|No| E[4xx + OSS error XML]
    H -. mismatch .-> E
    Q -. mismatch .-> E
    T -. expired/clock skew .-> E
```

This diagram is an **analytical model**; it does not assert OSS always runs every check sequentially in this exact order—the service may evaluate conditions in parallel or fail fast. What matters is identifying the **first failing condition** rather than guessing from the HTTP status code alone.

### 2.1. Five Frequently Confused Layers

| Layer | Question | Signals |
| --- | --- | --- |
| **Target addressing** | Are bucket/key/region/endpoint/Host right? | `NoSuchBucket`, redirect, `SignatureDoesNotMatch`, TLS/DNS |
| **Identity & signature** | Are credential, algorithm, method, headers, and canonical request right? | `SignatureDoesNotMatch`, `InvalidAccessKeyId` |
| **Timing** | Are request date, URL expiry, and STS token still valid? | `RequestTimeTooSkewed`, expiry/token errors |
| **Authorization** | Does principal have `Allow`, and is any `Deny`/condition blocking? | `AccessDenied` and diagnostic detail |
| **Browser/gateway** | Did CORS, redirects, proxies, or CDN alter the request or mask the original error? | Browser CORS error, CDN 403, altered Host/query |

**HTTP 403 is not a root cause.** Signature mismatches, expired URLs, and permission denials can all return 403. Read the XML response body or SDK exception to capture the exact `Code`.

## 3. Reading OSS Errors Properly

A typical XML error when OSS rejects a request looks like this (illustrative example, not a live response):

```xml
<?xml version="1.0" encoding="UTF-8"?>
<Error>
  <Code>SignatureDoesNotMatch</Code>
  <Message>The request signature does not match.</Message>
  <RequestId>EXAMPLE-REQUEST-ID</RequestId>
  <HostId>examplebucket.oss-ap-southeast-1.aliyuncs.com</HostId>
  <EC>0002-00000040</EC>
</Error>
```

Fields to record in the incident log:

| Field | Role | Recording Rule |
| --- | --- | --- |
| HTTP status | Indicates HTTP error class | Do not treat 403 as a full root cause |
| `Code` | OSS error name, e.g., `SignatureDoesNotMatch` | Always preserve verbatim |
| `Message` | Supplemental error text | May include technical details needing review |
| `RequestId` | ID for log lookup and support cases | Preserve verbatim with UTC timestamp and region |
| `HostId` | Actual OSS endpoint handling the request | Keep to distinguish region/domain |
| `EC` | Detailed subcode (if returned) | Look up exact documented scenario |
| `AccessDeniedDetail` | Principal/action/policy/deny explanation (when present) | Share internally only per permissions, redacted |
| `StringToSign` / `SignatureProvided` | Signature debug info in specific cases | Never post to public logs/tickets; never derive secrets from it |

HTTP response headers may include `x-oss-request-id` for correlation. When traffic goes through CDN, distinguish the CDN ID from the OSS origin ID; an HTTP 403 might be served from CDN cache **without hitting OSS at all**.

### 3.1. Example Symptom Mapping

| HTTP/Code | Common Meaning | First Investigation Path |
| --- | --- | --- |
| `403 SignatureDoesNotMatch` | Client signature differs from OSS-computed signature | Method, signed headers, key/encoding, credential, endpoint |
| `403 RequestTimeTooSkewed` | Request timestamp drifts beyond allowed window | Signer and client clocks/NTP/UTC |
| V4 expiry, `EC 0002-00000236` | Request arrived after `x-oss-date + x-oss-expires` | Timestamp, TTL, cached URL, STS expiry |
| V4 not yet valid, `EC 0002-00000235` | Request arrived too early relative to sign date | Signer clock running fast / skew |
| `403 AccessDenied` | Principal or anonymous request denied | RAM, bucket policy, ACL, conditions, Block Public Access |
| `InvalidAccessKeyId` | Invalid or unrecognized AK ID | Credential source and exact account |
| STS token error/expired | Missing, mismatched, or expired token | STS session, role, SDK refresh |
| `NoSuchKey` | Key/version absent or URL targets wrong path | Object key, case sensitivity, `versionId`, prefix |
| CORS `AccessForbidden`/browser blocked | CORS preflight/rule mismatch | Origin, OPTIONS, allowed methods/headers |
| `400 Bad Request` | Malformed request/body/header | HTTP structure, operation, SDK |

Actual `Code`/`EC` values can vary by API, V1 vs V4 signatures, proxy paths, and product updates. **Always prioritize the actual returned response** rather than forcing all HTTP 403s into one bucket.

## 4. What Is V4 Signing on OSS?

Alibaba Cloud recommends **OSS Signature Version 4 (V4)** and the OSS SDK for request signing. A signature lets OSS verify that a request was crafted by a holder of valid credentials bound to the signed HTTP fields; however, **a valid signature does not grant permissions** to a bucket or object.

### 4.1. Two Ways to Attach a Signature

1. **Authorization header:** backend/ECS/ACK SDK signs requests on send, suited for server-to-server calls. V4 scope takes the form `date/region/oss/aliyun_v4_request`.
2. **Presigned URL:** backend issues a URL with `x-oss-*` query parameters so browsers or third-party clients can GET/PUT directly for a short window; clients **do not** need the AccessKey secret.

**Never sign a URL for GET and then send HEAD**: the HTTP method is part of the canonical request. Running `curl -I` (which sends HEAD) can return `SignatureDoesNotMatch` even when GET works with the same URL.

### 4.2. Canonical Request and Mismatch Causes

In V4, the signature depends on a canonical representation of request components:

```text
CanonicalRequest =
  HTTP Method + "\n" +
  Canonical URI + "\n" +
  Canonical Query String + "\n" +
  Canonical Headers + "\n" +
  Additional Signed Headers + "\n" +
  Hashed Payload
```

This is a simplified model based on V4 signature docs. Exact canonicalization, sorting, encoding, payload hashing, and mandatory headers must follow the exact **signature/SDK specification**. When hand-rolling signers, any mismatch in method, query, host, UTF-8 bytes, whitespace, header casing, or URL encoding causes OSS to compute a different signature.

**Example:** backend signs `PUT /invoices/2026-11/report%20A.pdf` with `Content-Type: application/pdf`, yet the browser uploads using `POST multipart/form-data` to that URL. A PUT signature cannot authenticate a POST request; fix the **upload method**, not RAM permissions.

### 4.3. Signature V1 and V4 Use Different Parameters

| Feature | V1 (Legacy) | V4 (Recommended) |
| --- | --- | --- |
| URL markers | `OSSAccessKeyId`, `Expires`, `Signature` | `x-oss-signature-version=OSS4-HMAC-SHA256` and `x-oss-*` |
| Expiry format | `Expires` as Unix timestamp | `x-oss-date` plus `x-oss-expires` seconds |
| Signing scope | Per V1 canonicalization spec | Scope includes date + region + `oss` + `aliyun_v4_request` |
| Remediation path | Check V1 docs for legacy systems | Prefer upgrading SDK to V4 |

Do not look for `Expires` in a V4 URL, and do not interpret `x-oss-expires` as a Unix timestamp. When migrating to a newer SDK, explicitly confirm V4 signing and test URLs consumed by legacy clients.

## 5. Reading V4 Presigned URLs and Computing Expiration

An illustrative URL with signature/token redacted:

```text
https://examplebucket.oss-cn-hangzhou.aliyuncs.com/invoices/sample.pdf
?x-oss-signature-version=OSS4-HMAC-SHA256
&x-oss-credential=AKID_REDACTED%2F20261129%2Fcn-hangzhou%2Foss%2Faliyun_v4_request
&x-oss-date=20261129T100000Z
&x-oss-expires=600
&x-oss-additional-headers=host
&x-oss-signature=SIGNATURE_REDACTED
```

Line breaks are for readability only, not a literal usable URL. For V4:

| Parameter | Role |
| --- | --- |
| `x-oss-signature-version` | Algorithm, normally `OSS4-HMAC-SHA256` |
| `x-oss-credential` | AK ID and date/region/service scope; contains no AK secret |
| `x-oss-date` | UTC signing timestamp, format `yyyyMMdd'T'HHmmss'Z'` |
| `x-oss-expires` | URL lifetime in **seconds**, counted from `x-oss-date` |
| `x-oss-signature` | Computed signature; **must not be modified** |
| `x-oss-additional-headers` | Extra headers included in signing; may include `host` |
| `x-oss-security-token` | Required when signing with STS temporary credentials |

For the sample URL:

```text
Signed at:       2026-11-29 10:00:00 UTC
x-oss-expires:   600 seconds
URL expiry:      2026-11-29 10:10:00 UTC
```

Per OSS V4 documentation updated September 2026:

- With an AccessKey pair, `x-oss-expires` ranges from **1–604,800 seconds (7 days)**.
- With STS temporary credentials, the URL parameter allows up to **43,200 seconds (12 hours)**; **the token itself may expire sooner**.
- Basic request arrival validity window: `x-oss-date - 15 minutes <= request arrival time <= x-oss-date + x-oss-expires`.
- Requests arriving too early or too late receive the corresponding V4 timing error code.

### 5.1. Effective Lifetime of STS-Signed URLs

For URLs signed with STS, usability is also bounded by the **STS session** expiration. Practical model:

```text
effective_expiry = min(
  x_oss_date + x_oss_expires,
  STS_credential_expiry
)
```

Example:

| Timestamp | Value |
| --- | --- |
| 09:00 UTC | Signer fetches STS credentials expiring at 09:20 |
| 09:10 UTC | Signer issues V4 URL with `expires=3600` (60 min) |
| 09:20 UTC | STS credentials expire |
| 10:10 UTC | Declared URL expiration |

Although the URL carries a one-hour TTL, **it can stop working at 09:20 UTC** because the underlying credentials expired. On retry, the backend must obtain/refresh valid credentials and generate a new URL; never try to "extend" it by editing `x-oss-expires` on the old URL.

### 5.2. Newly Generated URL Already Expired?

Common causes:

- Signer server clock runs slow/fast, or custom code confuses local timezone with UTC.
- Issuing a URL right before the STS credential expires.
- API/browser/CDN caches a short-TTL URL and serves it minutes later.
- Frontend stores a URL from a database/queue and reuses it much later.
- URL was signed for one region/host/path yet redirected/rewritten to another host/path.
- Query parameters get altered by URL encoding/decoding in JSON, HTML, or proxies.

**Never edit timestamps/query strings manually.** Generate fresh signed URLs via SDK with short TTLs suited to actual client needs and bounded by STS lifetime. If work sits in a queue, sign **close to execution time** rather than pre-signing URLs that can age out before a worker picks them up.

## 6. 10-Step Investigation Workflow for 403 Errors

```mermaid
flowchart TD
    A[Client gets 4xx error] --> B[Read OSS Code, EC, RequestId, HostId]
    B --> C{Which error?}
    C -->|SignatureDoesNotMatch| D[Check method, signed headers, path, query, host, region]
    C -->|Expired/TimeSkew| E[Check UTC, x-oss-date, TTL, STS expiration]
    C -->|AccessDenied| F[Check principal, action, resource, policy/ACL/conditions]
    C -->|CORS/browser| G[Check OPTIONS preflight, Origin, allowed headers]
    D --> H[Mint new URL via SDK, keep request intact]
    E --> H
    F --> I[Apply minimal reviewed policy fix]
    G --> J[Fix exact CORS rule and retest]
    H --> K[GET/PUT test in lab bucket]
    I --> K
    J --> K
    K --> L{Succeeded and policy sound?}
    L -->|No| B
    L -->|Yes| M[Verify SLO, logs, notify, and close incident]
```

Detailed sequence:

1. **Record scope:** affected users, environment, OSS bucket/key (redact sensitive details), region, UTC timestamp, operation, and business impact.
2. **Locate responder:** browser, CDN, WAF/proxy, API backend, or OSS origin; capture raw XML response if present.
3. **Save minimal evidence:** status, `Code`, `EC`, `RequestId`, `HostId`, method, endpoint, user agent, app version, and correlation ID. Never copy signature-bearing URLs.
4. **Verify addressing:** bucket region, `oss-<region>.aliyuncs.com` vs `-internal` endpoint, and any CNAME/proxy host rewrites.
5. **Verify identity:** which RAM user/role the signer uses, whether AK/STS belongs to the right account, and refresh behavior.
6. **Inspect signature and timing:** V1/V4, method, signed headers, encoding, `x-oss-date`/`Expires`, STS expiration window.
7. **Inspect permissions:** policy actions/resources, bucket policy, ACL, explicit Denies, source IP/VPC conditions, Block Public Access.
8. **Test on a lab object:** identical method, endpoint, and headers with a freshly generated URL—never loosen production permissions to diagnose.
9. **Fix with control:** change one variable at a time with owner/change ID and rollback; never wipe all policies.
10. **Verify recovery:** GET/PUT, browser flow, tenant isolation, latency/error rate, audit trail, and token auto-refresh.

## 7. `SignatureDoesNotMatch`: Checking Every Component

### 7.1. Wrong AccessKey or Mixed Credentials

If the signer uses the wrong AccessKey ID/secret, OSS rejects the signature. With STS, all three pieces—**AccessKey ID, AccessKey Secret, SecurityToken**—must originate from the **same session**. Mixing environment AccessKeys with a token from another role breaks signing.

Especially on ECS/ACK:

- A container with a stale `OSS_ACCESS_KEY_ID` env var can override RRSA/instance roles in the SDK's provider chain.
- Two Pod revisions may resolve different credential providers.
- Baking old credentials into a container image is a severe security flaw; never fix it by hardcoding new credentials.
- Inspect credential sources via safe metadata without logging `AccessKeySecret` or STS tokens.

**Action:** verify identity via RAM/RRSA/STS session metadata and active provider chain; remove stray static credentials, use supported SDK providers, and retest on a test object.

### 7.2. Wrong Region, Endpoint, or Host

V4 embeds **region** in the signing scope. If the bucket lives in `ap-southeast-1` yet code signs with `cn-hangzhou`, requests fail. Likewise, sending the signed request to a different hostname alters the canonical request, especially when `host` is signed.

Valid structural alignment:

```text
Bucket region:  ap-southeast-1
Public host:    examplebucket.oss-ap-southeast-1.aliyuncs.com
Internal host:  examplebucket.oss-ap-southeast-1-internal.aliyuncs.com
V4 sign region: ap-southeast-1
```

Never swap between public and internal URLs by string-replacing the hostname after signing. To use a different endpoint, **re-sign for the exact endpoint you will call** via SDK/algorithm, accounting for network policies and client reachability. Internet clients generally cannot reach internal endpoints meant for same-region cloud resources.

### 7.3. HTTP Method Differs from Signed Method

| Signed Method | Actual Request | Expected Result |
| --- | --- | --- |
| `GET` | `GET` | Succeeds if unexpired and authorized |
| `GET` | `HEAD` | Fails signature match |
| `PUT` | `PUT` | Succeeds if headers/body rules match |
| `PUT` | `POST multipart/form-data` | Different operation; typically fails |
| `DELETE` | `GET` | Mismatched permission/method |

A classic debugging trap is running `curl -I "<signed-GET-url>"` to "check headers." `-I` sends HEAD, altering the method. To test a GET signed URL, **send GET** (redirecting body to a safe file); never use HEAD to test a GET signature.

### 7.4. Signed Headers Differ from Request Headers

For signed PUT uploads, if the signer includes `Content-Type`, `Content-MD5`, or `x-oss-*` headers in the signature, the client must send identical values. Common pitfalls:

- Backend signs `Content-Type: application/pdf`, browser sends `application/octet-stream`.
- SDK signs an `x-oss-meta-*` header that a proxy strips or modifies.
- `Host` header gets rewritten by a CDN/reverse proxy.
- Browser sends extra headers that fail CORS preflight; this differs from signature mismatch if the extra header is outside the signed set.
- Middleware appends `x-oss-process` or `versionId` after signing without re-signing.

**Never add/edit signed headers in production just to "test."** Compare what the signer signed against what actually went over the wire. Newer SDK presign APIs may return **method, URL, and signed headers**; pass all of them to the client per the upload contract.

### 7.5. URI Encoding, Accented Keys, and Special Characters

These object keys are all distinct:

```text
reports/2026/Q4 final.pdf
reports/2026/Q4+final.pdf
reports/2026/Q4%20final.pdf
reports/2026/q4 final.pdf
```

`+` can be parsed as a space in **query strings** under form encoding; double-encoding `%` into `%25` alters bytes. Keys are case-sensitive, and systems differ on normalizing `/`, Unicode, or path segments.

Rules:

1. Store the raw **logical** object key in the application and let the OSS SDK handle signing/encoding.
2. Never pass a **complete signed URL** through `URLDecoder.decode` or `URLEncoder.encode` and reuse it.
3. Never append `?download=...` or `&x-oss-process=...` manually to an already signed URL.
4. When embedding URLs in JSON, HTML, QR codes, or emails, prevent HTML entity escaping or double-encoding of `&`/`%`.
5. For keys with Unicode, spaces, `+`, `%`, `#`, or `?`, write round-trip tests through client/proxy/CDN.
6. If users copy URLs through chat, email, or link shorteners, verify the tool does not strip, reorder, or alter query parameters.

Even though canonicalization sorts query parameters, **do not rely on manually reordering/rewriting signed URLs**. Keep SDK-generated URLs verbatim to eliminate an entire class of bugs.

### 7.6. IP/VPC Conditional Signing and Proxies

Some signing mechanisms or access policies restrict source IP, CIDR, or VPC. If a user switches mobile networks, goes through NAT/CDN, or presents a different source IP to OSS than expected, requests can fail.

Distinguish:

- **Conditions inside the signature** per API: can yield `SignatureDoesNotMatch`.
- **Conditions inside RAM/bucket policies**: can yield `AccessDenied`.
- **Referrer/anti-hotlink, CORS, WAF/CDN access policies**: fail differently at different layers.

Never disable bucket-wide whitelists to fix one client. Identify the exact **source address seen by OSS** and the active signing/policy condition, then apply the minimal update.

## 8. Expired URLs and `RequestTimeTooSkewed`

### 8.1. Compare UTC Rather Than Local Wall Clocks

When designing signers, standardize on UTC:

```text
Signer time (UTC):     2026-11-29T10:00:00Z
URL TTL (seconds):     600
Expected end (UTC):    2026-11-29T10:10:00Z
Client request (UTC):  2026-11-29T10:11:00Z
Result:                expired
```

A machine in Vietnam shows 17:00 in UTC+7 for the same instant `10:00Z`; **timezone differences are not clock drift**. Errors arise when code treats local time as UTC or the hardware clock actually drifts. OSS docs describe `RequestTimeTooSkewed` when request time drifts past roughly **15 minutes**.

Read-only OS clock checks:

```bash
# Linux host or inside a container if utilities exist.
date -u +"%Y-%m-%dT%H:%M:%SZ"
date -R
timedatectl status
```

Not every container image includes `timedatectl`; containers share the host kernel clock, so check NTP sync **on the underlying node/host** rather than just changing TZ inside a Pod. On Linux ECS, configure NTP/chrony per org policy; never jump production clocks arbitrarily without checking certificate, DB, and logging impacts.

### 8.2. Separating Three Timing Scenarios

| Case | Characteristics | Action |
| --- | --- | --- |
| URL expiry | `now > x-oss-date + expires` | Issue new URL using valid credentials |
| URL "not yet valid" | `now` precedes `x-oss-date` beyond allowance | Fix signer clock / UTC handling |
| `RequestTimeTooSkewed` | Date header/request time too far from OSS server time | Sync NTP and check request timestamps |

If only one Pod issues bad URLs while peers succeed, compare node clocks, SDK versions, credential sources, and `x-oss-date` across revisions. If all users fail after 20 minutes, suspect **STS session TTL** or **signed URL caching** before changing RAM policies.

### 8.3. Misusing Caches for Presigned URLs

Never cache signed URLs in CDNs, browsers, or application databases as long-lived immutable assets. Separate two caching layers:

- **Caching public file bytes**: appropriate for CDN with Cache-Control and access policies.
- **Caching signed bearer URLs**: valid only until deadline and risks leaking capabilities across users.

Backends can cache object keys/metadata and mint short-lived URLs **on demand**, rather than storing URLs for days. If caching briefly to ease signer load, keep cache TTL well below effective expiry and account for revocation, tenant authorization, STS source, and clock skew.

### 8.4. Does "Setting `expires` to 7 Days" Fix It?

Not necessarily. If an STS-signed URL's token has 12 minutes left, bumping `expires` from 600 to 604,800 both **exceeds credential limits** and fails to extend STS validity. Even with long-lived AccessKeys, 7-day URLs widen exposure and hinder revocation.

**Recommended practice:** issue task-scoped short TTLs (e.g., 5–15 minutes for normal downloads/uploads), mint fresh URLs as needed, and authenticate users on the backend before signing. For long transfers, design resume/retry with fresh signatures per part rather than sharing long-lived access links.

## 9. `AccessDenied`: Valid Signature Yet Rejected Permissions

After OSS authenticates a request, authorization evaluates **RAM policies, STS role/session policies, bucket policies, bucket/object ACLs, conditions, and Block Public Access**. A signer can generate a URL locally **without calling OSS to check permissions**; OSS only denies it later when the client runs GET/PUT.

### 9.1. Identify Required Operations and Resources

| Task | Typical API | RAM Action to Check | Example Resource |
| --- | --- | --- | --- |
| Download a file | GetObject | `oss:GetObject` | `acs:oss:*:*:examplebucket/invoices/*` |
| Upload a file | PutObject | `oss:PutObject` | `acs:oss:*:*:examplebucket/uploads/*` |
| Delete a file | DeleteObject | `oss:DeleteObject` | Exact object/prefix |
| List a prefix | ListObjects/ListObjectsV2 | `oss:ListObjects` or matching API action | Bucket-level ARN, prefix conditions |
| Read bucket info | GetBucketInfo/Stat | Specific bucket action | `acs:oss:*:*:examplebucket` |
| Edit ACL/policy | PutObjectAcl/PutBucketPolicy | Admin-specific action | Grant only to admin roles |

Depending on version/API, **ListBucket/ListObjects** uses different actions and resource scopes than GetObject. Permission to read `invoices/a.pdf` does not grant listing all object keys in the bucket.

### 9.2. Example Policy Granting Read Access to One Prefix

Illustrative RAM policy allowing a role to read invoices in a lab bucket:

```json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "oss:GetObject"
      ],
      "Resource": [
        "acs:oss:*:*:examplebucket/invoices/*"
      ]
    }
  ]
}
```

This is an **example policy** only—it does not create roles or buckets by itself. A role with this policy can `GetObject` inside the prefix, not `ListObjects`, upload, delete, or read outside the prefix. Cross-account scenarios may require bucket policies, trust policies, and extra conditions.

**Never grant `oss:*` on `acs:oss:*:*:*` to production apps** just to debug. An Allow in one policy can also still be blocked by an **explicit Deny** in another policy.

### 9.3. Explicit Deny Takes Precedence

Per current OSS RAM Policy docs, when a matching Deny exists, Deny overrides Allow. Places to inspect:

1. RAM user/role policies and group policies for the active identity.
2. STS session policies if using temporary tokens.
3. Bucket Policies, including cross-account, IP, VPC, TLS/HTTPS, or prefix conditions.
4. Organization-level Service Control Policies (SCPs) if enabled.
5. Bucket/object ACLs and Block Public Access for anonymous/public requests.
6. KMS key policies or dependent service policies if objects are encrypted and require decryption.

Some OSS errors return `AccessDeniedDetail`:

```xml
<AccessDeniedDetail>
  <PolicyType>AccountLevelIdentityBasedPolicy</PolicyType>
  <NoPermissionType>ExplicitDeny</NoPermissionType>
  <AuthAction>oss:GetObject</AuthAction>
  <EncodedDiagnosticMessage>REDACTED</EncodedDiagnosticMessage>
</AccessDeniedDetail>
```

This is a structural example; not every response contains it. `PolicyType`/`NoPermissionType` and `AuthAction` help pinpoint **which layer blocked the call** rather than randomly toggling bucket ACLs. If `EncodedDiagnosticMessage` is present, only authorized users (per RAM diagnostic decode permissions) should decode it via official troubleshooting tools; never publish it openly.

### 9.4. Bucket/Object ACLs and Block Public Access

A `private` ACL does not block valid signed URLs from an **authorized identity**; it blocks unauthorized anonymous access. Failures commonly happen when an app calls an **unsigned URL** expecting `public-read`.

Alibaba Cloud provides **Block Public Access** at account, bucket, and access-point levels. When enabled, public permissions from ACLs/bucket policies are ignored per scope and precedence. Thus, even a `public-read` object can reject anonymous GETs.

**Safe fix:** for private invoices, keep Block Public Access enabled and bucket ACL private; authenticate users in the backend and issue short-TTL presigned GET URLs via an authorized role. Never disable account-wide Block Public Access just to make a static URL work.

### 9.5. Source IP, Referer, and Network Path Conditions

Bucket policies can enforce `SourceIp`/`SourceVpc` or similar conditions. A URL minted on an allowed VPC ECS still fails with `AccessDenied` if the Internet client's IP does not match. Behind NAT or CDN, check which address **OSS actually evaluates** on the wire.

**Hotlink protection (Referer whitelist)** is a separate feature: browsers may attach `Referer`, while CLI/curl may omit it; blocking empty Referers or wrong whitelists produces inconsistent results. Never rely on `Referer` to protect sensitive data, as non-browser clients forge headers trivially.

### 9.6. Does the Object Not Exist, or Is Read Denied?

`NoSuchKey` typically means the object key is missing; `AccessDenied` means policy denies access, and some setups restrict probing nonexistent keys. When debugging:

- Check exact bucket/key/version with an **authorized admin identity**.
- Never enable public bucket listing or widen `ListObjects` just to debug one error.
- Check casing, prefixes, leading `/`, Unicode normalization, object versions, and delete markers when OSS versioning is enabled.
- Behind CDN, verify origin path and rewrite rules point to the exact object.

## 10. STS, RAM Roles, and RRSA on ACK

For Spring Boot on ACK, prefer **RAM roles/STS** over long-lived AccessKeys. When the cluster supports **RAM Roles for Service Accounts (RRSA)**, a ServiceAccount receives temporary credentials via OIDC federation, isolating permissions strictly to `order-api`.

```mermaid
sequenceDiagram
    participant API as order-api Pod
    participant STS as RAM/STS
    participant OSS as OSS
    participant B as Browser
    API->>STS: Credential provider fetches temporary credentials
    STS-->>API: AK ID + AK Secret + SecurityToken + Expiration
    API->>API: Authenticate user, mint V4 presigned URL
    API-->>B: Short-lived GET/PUT URL
    B->>OSS: HTTP request with exact method + URL
    OSS->>OSS: Verify signature, token, and policies
    OSS-->>B: File or XML error
```

When signing with STS:

- The URL must include `x-oss-security-token` per V4 spec.
- Token, AccessKey ID, and AccessKey Secret must belong to the same STS session.
- Both RAM role policy and session policy must permit the operation on the object.
- Effective URL expiry cannot outlive the STS session.
- Once the token expires, **mint a fresh URL with fresh credentials**; never edit query strings on old URLs.

### 10.1. Common ACK Configuration Mistakes

| Mistake | Symptom | Fix |
| --- | --- | --- |
| Pod not bound to the right ServiceAccount | Cannot obtain STS or assumes unexpected identity | Check SA/annotations/cluster RRSA trust |
| OIDC provider/subject/audience mismatch | STS `AssumeRoleWithOIDC` rejected | Check RAM role trust policy and token audience |
| SDK caches temporary credentials too long | Failures start only after some uptime | Use an auto-refreshing credentials provider |
| Env vars hold stale static AccessKeys | Some Pods sign with another account | Remove static credentials and check provider chain |
| Role lacks `oss:GetObject` or `oss:PutObject` | Presigned URL builds locally yet client gets 403 | Grant scoped bucket/prefix/operation permissions |
| STS nearly expired when signing | 10-min URL fails after 1 minute | Refresh before signing and cap effective TTL |
| Pod switches between internal and public endpoints | Host/signing scope/route mismatch | Sign using the exact host, region, and network path |
| Missing KMS key permission | OSS rejects encrypted object reads/writes | Fix KMS policy; never make bucket public |

Also remember **ACR image-pull credentials** differ from Pod runtime OSS credentials. Pulling an image from ACR successfully does not prove the ServiceAccount can read OSS buckets.

## 11. Browser Reports CORS: Do Not Equate with `AccessDenied`

Browsers enforce the same-origin policy. JavaScript on `https://shop.example.com` calling `https://examplebucket.oss-ap-southeast-1.aliyuncs.com` is cross-origin. OSS must return matching CORS headers for browsers to read responses; CORS **never replaces RAM/bucket authorization**.

### 11.1. Two Browser Request Flows

| Scenario | What Browser Sends | CORS to Inspect |
| --- | --- | --- |
| Simple GET | GET with `Origin` | Origin, allowed methods, exposed response headers |
| Signed PUT upload | Preflight `OPTIONS`, then `PUT` | Allowed origins, methods, request headers |
| POST with custom headers | Preflight then POST | Allowed methods/headers, POST policy signing |
| Server-side Java API call | Exempt from browser same-origin policy | OSS auth/policies still apply |

Preflight test with curl **against a test bucket** (no presigned PUT URL needed):

```bash
curl -sS -i -X OPTIONS \
  'https://examplebucket.oss-cn-hangzhou.aliyuncs.com/lab/upload.txt' \
  -H 'Origin: https://shop.example.com' \
  -H 'Access-Control-Request-Method: PUT' \
  -H 'Access-Control-Request-Headers: content-type,x-oss-meta-origin'
```

Verify response includes `Access-Control-Allow-Origin` matching the origin, `Access-Control-Allow-Methods` including PUT, and matching `Access-Control-Allow-Headers`. If preflight fails with 403 `AccessForbidden`, **the actual PUT may never have been sent**; tweaking PUT signatures will not fix CORS.

**Never set CORS `Origin: *` for all methods/headers on sensitive buckets as a production fix.** Whitelist only needed origins, methods, and headers, and keep real authorization intact. Add `Vary: Origin` when supporting multiple origins with CDN/proxy caching per docs.

### 11.2. CDN Can Mask True CORS State

When responses traverse CDN, check whether CDN injects CORS headers or passes them from OSS. If CDN cached a response lacking `Access-Control-Allow-Origin`, browsers keep failing even after updating OSS CORS rules; inspect cache keys, invalidations, and `Vary` headers.

Distinguish:

- **OSS returns 403 in Network tab:** read XML body for signature/policy errors.
- **Preflight OPTIONS returns 403:** check OSS CORS rules, origin/method/headers.
- **OSS returns 200 yet browser blocks response:** missing/mismatched CORS headers or browser policy, not OSS rejecting GET authorization.
- **CDN returns 403:** inspect CDN error codes and origin status before blaming OSS.

## 12. Uploading via Signed PUT URL: Specific Pitfalls

### 12.1. PUT Is Not `multipart/form-data`

Presigned PUT URLs expect **raw HTTP PUT of object bytes**, not default browser `FormData` multipart uploads. Form-based POST uploads use OSS's separate **POST policy/signature** mechanism. Never swap HTTP methods after signing to reuse a URL.

### 12.2. Signing Contract and Upload Must Match

Example backend API contract issuing an upload URL:

```json
{
  "method": "PUT",
  "url": "<PRESIGNED_URL_REDACTED>",
  "headers": {
    "Content-Type": "application/pdf"
  },
  "expiresAtUtc": "2026-11-29T10:10:00Z",
  "objectKey": "uploads/tenant-123/example.pdf"
}
```

This JSON is an illustrative payload, not an official OSS response format. The backend must authenticate the user/tenant, issue a server-controlled `objectKey`, and sign the exact method/headers. If `Content-Type` was signed, the frontend must send that exact header; even if unsigned, enforce validation per system contract.

Simple frontend example:

```javascript
// Signer API returns approved method, url, and headers.
const signed = await fetch("/api/uploads/presign", {
  method: "POST",
  credentials: "include",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ fileName: "example.pdf", size: file.size })
}).then(r => {
  if (!r.ok) throw new Error("Cannot get upload authorization");
  return r.json();
});

const response = await fetch(signed.url, {
  method: signed.method,
  headers: signed.headers,
  body: file
});

if (!response.ok) {
  throw new Error("OSS upload failed: " + response.status);
}
```

This assumes `file` is a valid `File` and the backend signer enforces auth, quotas, and file type checks. **Never log `signed.url` or send it to analytics.** For large uploads, evaluate official OSS multipart uploads instead of one giant presigned PUT bounded by client timeouts and body limits.

### 12.3. Content-Type, Content-MD5, Metadata, and Checksums

If signed with `Content-MD5` or metadata headers, clients must supply exact matching values. `Content-MD5` verifies payload integrity per API rules rather than acting as the OSS signature itself. In browsers, custom `x-oss-*` headers trigger CORS preflight.

Never skip backend validation of file size/type/checksums merely because PUT is signed; a presigned URL authorizes the storage operation, not file safety or validity. Post-upload verification, malware/content scanning, and object ACL/metadata enforcement may still be necessary.

## 13. Custom Domains, CDN, and Sources of 403

### 13.1. Default OSS URLs Differ from CDN URLs

Systems often involve two flows:

```mermaid
flowchart LR
    B[Browser] -->|GET signed OSS URL| OSS[Private OSS bucket]
    B -->|GET CDN domain| CDN[CDN Edge]
    CDN -->|Origin fetch| OSS
    API[Spring Boot signer] -->|Generate V4 signed URL| B
```

**Presigned OSS URLs** and **CDN URL authentication** are distinct mechanisms. A URL signed for the default OSS hostname may fail if you merely swap the domain to a CDN CNAME. If CDN enables its own URL auth, signing parameters, lifetimes, and validation follow CDN documentation.

### 13.2. Failure Scenarios

| Scenario | Symptom | Analysis |
| --- | --- | --- |
| CDN rewrites `Host` or query | OSS origin returns `SignatureDoesNotMatch` | Capture origin-bound request; inspect signed host/query and CDN origin settings |
| CDN caches 403 from an old URL | Users still fail despite new backend URL | Inspect cache key/TTL/invalidation and response source |
| Private OSS origin yet CDN lacks access | CDN gets 403 on cache miss | Check origin authorization / OSS bucket policy per architecture |
| CDN signed URL expired | Fails at edge; no new request hits OSS | Check CDN's separate auth expiry |
| HTTP → HTTPS redirect changes hostname | Host/path mismatches signature | Sign directly against the target HTTPS endpoint |
| `x-oss-process` appended post-signing | Breaks canonical query | Include processing params when signing |

**Never make an OSS bucket public just to fix CDN errors** when data is private. Configure CDN-to-origin access using supported product capabilities matching data sensitivity.

### 13.3. CNAMEs and Signing Host

V4 supports `x-oss-additional-headers`; when `host` is included in the signed header set, altering the domain post-signing invalidates signed data. Even without `host` signed, URL rewrites can alter canonical URIs. Always **sign for the exact endpoint/domain actually called** and test along the live network path—never string-replace domains on signed URLs.

## 14. Spring Boot: Minting Presigned URLs with OSS Java SDK V4

Avoid hand-rolling HMAC/canonicalization; use the OSS SDK. The snippet below reflects **Alibaba Cloud OSS SDK for Java 3.x** idioms per OSS docs, not every Java SDK generation; check your project's dependency versions and imports.

### 14.1. Basic Java Example

```java
import com.aliyun.oss.ClientBuilderConfiguration;
import com.aliyun.oss.HttpMethod;
import com.aliyun.oss.OSS;
import com.aliyun.oss.OSSClientBuilder;
import com.aliyun.oss.common.auth.CredentialsProviderFactory;
import com.aliyun.oss.common.auth.EnvironmentVariableCredentialsProvider;
import com.aliyun.oss.common.comm.SignVersion;
import com.aliyun.oss.model.GeneratePresignedUrlRequest;

import java.net.URL;
import java.time.Duration;
import java.util.Date;

public final class OssSignedUrlExample {
    public static void main(String[] args) {
        String region = "ap-southeast-1";
        String endpoint = "https://oss-ap-southeast-1.aliyuncs.com";
        String bucket = "examplebucket";
        String key = "invoices/lab/test.pdf";

        // Demo: provider reads OSS_ACCESS_KEY_ID / OSS_ACCESS_KEY_SECRET.
        // In ACK production, use a provider supporting RAM role/RRSA.
        EnvironmentVariableCredentialsProvider provider =
            CredentialsProviderFactory.newEnvironmentVariableCredentialsProvider();

        ClientBuilderConfiguration config = new ClientBuilderConfiguration();
        config.setSignatureVersion(SignVersion.V4);

        OSS client = OSSClientBuilder.create()
            .endpoint(endpoint)
            .credentialsProvider(provider)
            .clientConfiguration(config)
            .region(region)
            .build();

        try {
            GeneratePresignedUrlRequest req =
                new GeneratePresignedUrlRequest(bucket, key, HttpMethod.GET);
            req.setExpiration(new Date(
                System.currentTimeMillis() + Duration.ofMinutes(10).toMillis()));

            URL url = client.generatePresignedUrl(req);
            // Return URL only to authenticated/authorized users.
            // Never write full URLs into application logs or traces.
            System.out.println("Signed GET URL generated (redacted)");
        } finally {
            client.shutdown();
        }
    }
}
```

**Example limits:** running requires a compatible OSS SDK for Java version. The environment-variable provider targets AK pairs and may need different configuration for STS or RRSA; **never** manually mix `OSS_ACCESS_KEY_ID`, `OSS_ACCESS_KEY_SECRET`, and temporary tokens unless supported by the provider. In ACK production, configure an auto-refreshing RAM/OIDC provider and unit-test near-expired STS tokens.

### 14.2. Backend URL Issuance Must Enforce User Authorization

The Spring Boot controller/service must:

1. Authenticate user/token and verify access to the specific **invoice ID**.
2. Look up the stored `objectKey` in the database scoped to the tenant; never let clients pass arbitrary objectKeys to sign.
3. Select the exact `GET` or `PUT` method for the flow; keep buckets/prefixes private.
4. Choose a TTL shorter than remaining temporary credential lifetime and actual client need.
5. Generate the URL via SDK; return it only over HTTPS and prevent caching of the response containing the URL.
6. Emit audit events with only `tenantId`/`invoiceId`/`objectKeyHash`, requested method, expiry timestamp, signer identity reference, and correlation ID—never log the full query string.

For upload APIs, enforce file type/size, partition object keys per tenant, prevent unintended overwrites, and scan uploads afterward. The backend must sign strictly for checked actions.

### 14.3. Logging SDK Exceptions Without Leaking Credentials

For Java SDK `OSSException`, capture useful fields:

```java
try {
    // Call ossClient.getObject(...) or appropriate operation.
} catch (com.aliyun.oss.OSSException ex) {
    // Evidence safe to store after applying redaction policy:
    System.err.println("OSS code=" + ex.getErrorCode());
    System.err.println("OSS requestId=" + ex.getRequestId());
    System.err.println("OSS hostId=" + ex.getHostId());
    System.err.println("OSS status=" + ex.getStatusCode());
    // Never print AccessKey secret, token, full signed URL, or object data.
    throw ex;
}
```

In production, use a structured logger with trace IDs and PII/object-key scrubbing. If an SDK message might embed URLs, query parameters, or sensitive fields, inspect content rather than logging raw `ex.getMessage()` straight to SLS/ARMS. Avoid leaving HTTP wire DEBUG logs enabled on signed traffic.

## 15. Safe Testing Commands: Do Not Alter the Method

### 15.1. Using a Lab Bucket Sample URL

Test on **non-sensitive lab objects** without sharing query strings:

```bash
# Read signed GET URL securely; never commit it in scripts/Git.
# -s: suppress echo while typing, -r: preserve backslashes.
read -r -s -p "Paste signed GET URL (lab only): " SIGNED_URL
printf '\n'

# Send an actual GET; avoid -I because -I sends HEAD.
# --globoff: prevent curl from treating [] and {} in URLs as globs.
# --path-as-is: prevent unintended path normalization while debugging.
curl --globoff --path-as-is -sS \
  -D ./oss-lab-headers.txt \
  -o ./oss-lab-body.bin \
  -- "$SIGNED_URL"

unset SIGNED_URL
```

Store `oss-lab-body.bin` and header files only in a **permission-restricted** lab folder. On 403, the body holds the XML error; on success, it holds the **actual file** (so never run this on live production invoices). Avoid default `curl -v` on token-bearing URLs since verbose mode prints the full request URL.

**Warning:** for signed PUT URLs, send a PUT matching the signed bytes and headers; testing with GET will fail differently. Presigned PUTs may also require passing signed headers returned by the signer API.

### 15.2. Correlating URLs Without Exposing Signatures

Record **redacted metadata**:

```text
oss_error_code:       SignatureDoesNotMatch
http_method:          GET
sign_version:         V4
bucket:               examplebucket
region:               ap-southeast-1
endpoint_type:        public OSS
object_key_hash:      sha256:REDACTED
signed_at_utc:        2026-11-29T10:00:00Z
expires_seconds:      600
token_expiry_utc:     2026-11-29T10:05:00Z
request_time_utc:     2026-11-29T10:06:00Z
request_id:           EXAMPLE-REQUEST-ID
app_version:          order-api:v2
```

From metadata alone, it is obvious the URL **failed because STS expired at 10:05**, even though `x-oss-expires` runs to 10:10—no tokens or signatures needed.

### 15.3. Checking Server Clocks and Endpoints

```bash
date -u +"%Y-%m-%dT%H:%M:%SZ"

# Checks only DNS/TLS/reachability of the public endpoint;
# an unsigned request may return 403 yet still proves OSS is reachable.
curl -sS -o /dev/null -w 'http=%{http_code}\n' \
  'https://examplebucket.oss-cn-hangzhou.aliyuncs.com/'
```

An HTTP 403 on anonymous bucket root access **does not prove bad credentials**; it simply reflects a private bucket. Never use `ping` to test OSS API health: ICMP differs from HTTPS. For AK/RAM checks, run an explicitly permitted API against a lab object using the active provider.

## 16. Symptom Troubleshooting Matrix

| Symptom | Possible Cause | Checks to Run | Avoid Doing |
| --- | --- | --- | --- |
| Pasted URL in browser immediately gets `SignatureDoesNotMatch` | URL encoded/decoded, wrong method, altered host/query | Compare raw URL vs actual request, key/signed headers | Broadening bucket permissions |
| Signed GET passes via curl yet `curl -I` fails | HEAD differs from GET | Test with true GET | Blaming OSS instability |
| Browser PUT gets 403 while object GET works | Signer only has GetObject; wrong Content-Type or PUT method | Check `oss:PutObject`, signed headers, CORS | Enabling public-write |
| URL works 10 min then returns 403 | URL TTL or STS token expired | Compare `x-oss-date`/`expires` and STS expiry | Manually editing `x-oss-expires` |
| 60-min TTL URL fails after 15 min | STS session nearly expired or URL cached | Check credential session expiry and URL age at use | Increasing TTL to 7 days |
| Only one ACK Pod issues bad URLs | Different credential source, node clock, or SDK version | Compare revisions, nodes, provider chain, sign scope | Blindly restarting all Pods |
| `RequestTimeTooSkewed` | Clock drift > ~15 minutes | UTC time/NTP and request date | Randomly shifting production timezones |
| OSS SDK gets 403 despite RAM policy Allow | Bucket policy/SCP Deny or resource condition | `AccessDeniedDetail`, policy evaluation | Granting account-wide `oss:*` |
| Private bucket, anonymous URL gets 403 | Unsigned request on non-public object | Issue presigned URL after auth | Turning invoices `public-read` |
| `public-read` still gets 403 | Block Public Access, bucket policy, anti-leech | Account/bucket public blocks, policies, referer | Disabling all public access blocks |
| Browser CORS fails while curl GET returns 200 | Browser Origin/preflight/headers mismatch | Network tab OPTIONS, CORS rules/CDN | Signing every request blindly |
| Fails only via CDN, direct OSS works | Origin Host/query rewrite, CDN auth/cache | CDN logs, origin response, cache status | Making OSS bucket public |
| Keys with `+`/spaces fail | URL encoding/path normalization | Byte-level diff, test special keys | Manual `+`/`%` replacements |
| Cross-account fails on one bucket | Trust, RAM role, bucket policy, or SCP | Caller account, exact action/resource, explicit deny | Using root AK |
| Encrypted object read fails | Missing KMS decryption rights per config | OSS error detail, KMS policy/key state | Removing encryption |
| Upload succeeds yet app misses file | Wrong key/prefix/bucket/version or async workflow | Check response, actual object key, DB metadata | Changing bucket ACL blindly |

## 17. Case Study: Presigned Invoice GET Fails After ACK Migration

### 17.1. Scenario

`order-api` migrated from ECS to ACK. ECS previously signed URLs using a long-lived RAM user AccessKey (not a recommended design); ACK uses RRSA for short-lived STS credentials. The API issues invoice URLs with `x-oss-expires=3600`; post-migration, URLs often start failing ~10 minutes after creation.

### 17.2. Hypothetical Timeline

| UTC | Event | Evidence |
| --- | --- | --- |
| 10:00 | Pod obtains STS credentials expiring at 10:20 | Redacted STS provider metadata |
| 10:10 | Backend issues signed GET URL with TTL 3600 | `x-oss-date` and `x-oss-expires` |
| 10:13 | Browser GET succeeds | OSS 200, RequestId |
| 10:21 | Browser reuses URL and gets 403 | OSS `Code` indicating token/expiry |
| 10:23 | Ops confirms URL hasn't reached 11:10 yet STS ended at 10:20 | Compared both deadlines |
| 10:30 | Signer updated to refresh credentials and cap effective TTL | Change PR, tested near token expiry |
| 10:38 | Browser receives fresh URL and GET succeeds | OSS 200, app metrics |

**Diagnosis:** code ignored STS lifetime and returned URLs whose TTL exceeded remaining session time. No extra RAM permissions are needed; access policies were already right.

**Remediation:** use an auto-refreshing credential provider, enforce minimum remaining credential lifetime before signing, cap user URL TTL with a safety margin, and stop caching signed URLs across long intervals. Test near expiry boundaries and after long Pod uptimes.

**Recurrence prevention:** alert on OSS 403 rates by `Code`/revision, unit-test TTL calculation, add integration tests with expiring STS tokens, and enforce guidelines barring URLs/tokens in SLS.

### 17.3. Variant: URL Fails Immediately with `SignatureDoesNotMatch`

After fixing TTL, the frontend appended `download=1` to customize the filename. Altering the query string post-signing broke the original canonical query match. Fix by **passing `response-content-disposition` or supported OSS params into the SDK request before signing**, never appending arbitrary query params client-side.

### 17.4. Variant: `AccessDenied` Despite Valid Signature

The backend role held:

```text
Allow oss:GetObject on examplebucket/public/*
```

while invoices live under `examplebucket/invoices/*`. The signer produced a cryptographically valid URL that OSS rejected because the role lacked permission on the target key. Scope policy to the **authorized invoices prefix**, enforce tenant auth in the signer API, and avoid granting unneeded `ListObjects`/Write/Delete rights.

## 18. Hands-On Lab: Distinguishing Four Causes of 403

**Goal:** using a private OSS bucket in an authorized lab account/region, create a non-PII file and run a Java/Spring Boot signer or SDK tool; prove learners diagnose from responses instead of flipping policies randomly.

### 18.1. Preparation

1. Pick a private test bucket and object `lab/hello.txt` or `lab/demo.pdf`; enable logging/monitoring per permissions and budget.
2. Create a RAM role with `oss:GetObject` on the exact prefix; never use a root AccessKey.
3. Configure a V4 signer with exact endpoint/region, method `GET`, and 300s TTL.
4. Test via test browser or curl, capturing `RequestId` and `Code`. Never put complete URLs in reports.
5. Prepare an extra lab role or policy lacking `PutObject` permission to induce 403 safely.

### 18.2. Four Scenarios

| Scenario | Lab Action | Expected Result | Evidence to Save |
| --- | --- | --- | --- |
| **A — Valid URL** | GET with valid URL, method, and window | HTTP 200, intact file | Status, request ID, sample checksum |
| **B — Bad signature** | On a copy of the lab URL, alter one path/query char (no real files) | Signature error or different key depending on edit | Error Code/EC, redacted before/after |
| **C — Expired URL** | Mint a very short-TTL URL, wait past expiry, and GET | Timing/expiry error | `x-oss-date`, expires, UTC request time |
| **D — Denied access** | Sign GET with an identity lacking `oss:GetObject` on test prefix | `AccessDenied` | Principal/role, action, policy, error detail |

**Optional E — CORS:** `https://lab.example.com` PUTs a lab object with a mismatched Origin; observe `OPTIONS` blocked, then update CORS strictly for the exact origin and retest. Never open `Origin: *` in production.

### 18.3. Short-Lived STS Scenario

If an authorized STS environment is available:

1. Obtain a session token per lab policy and record `expirationUtc` (never record the token).
2. Mint a signed GET URL whose `expires` outlasts **remaining session time** while staying within V4/STS limits.
3. Run GET before session expiry, then retry after expiry.
4. Verify the error and update signer logic to issue fresh URLs against fresh sessions.

Do not request elevated STS privileges if org policy forbids it. You may write **time-mocked unit tests** instead of waiting on live sessions.

### 18.4. Signer Unit Test Design

| Test | Input | Expected |
| --- | --- | --- |
| Expiry within bounds | TTL 300s, STS 900s left | URL TTL 300s |
| STS nearly expired | TTL 900s, STS 120s left, 30s margin | URL <= 90s or refresh session |
| STS already expired | STS expiration before now | Refuse URL; refresh/error |
| Cross-tenant user | User A requests invoice B | HTTP 403 at **signer API**, no URL issued |
| Method mismatch | Sign GET, test HEAD | Test catches method-bound signature difference |
| Special characters | Keys with spaces/`+`/Unicode | SDK round-trips exact object |
| Signed header mismatch | PUT signed for PDF Content-Type, client sends text/plain | Detects mismatch and points to fix |
| Host rewrite | Sign OSS host, client swaps host | Controlled failure test, no string replace |

### 18.5. Acceptance Report Template

```text
SERVICE_NAME:           CLOUD_PROVIDERS_ALIBABA
Lesson:                 OSS signature, signed URL expiration and access
Environment/region:     <lab, no secrets>
Bucket classification:  private / lab only
Signature version:      V4
SDK version:            <version>
Endpoint type:          public / internal / custom domain
Credential source:      RAM role / STS / RRSA (reference only)
Operation:              GET / PUT / HEAD
Object key reference:   <redacted or hash>
URL issued at UTC:      <time>
URL TTL seconds:        <time>
STS expiry UTC:         <time or N/A>
HTTP status + OSS Code: <value>
EC/RequestId/HostId:    <redacted per policy>
Principal/action/policy:<scope, no secrets>
Diagnosis:              <signature / time / permission / CORS>
Fix:                    <code/policy change>
Validation:             <success, failure cases, SLO>
Security review:        <least privilege, no URL leak>
Outcome:                PASS / PARTIAL / FAIL
```

**Passing criteria:** distinguishes signature/expiration/permission errors via `Code` and metadata; proves effective STS lifetime; keeps SDK URLs intact; applies minimal policy fixes; isolates browser CORS separately; never logs or exposes URLs/secrets.

## 19. Operations, Alerting, and Security

### 19.1. Metrics/Alerts to Track

| Signal | Purpose | Source |
| --- | --- | --- |
| OSS 4xx by `Code` | Separate signature/expired/access | SLS access logs, structured app logs |
| Presign error rate | Catch signer failures before client calls | Spring Boot metrics |
| Signed URL age at use | Spot stale URL caching | Client telemetry without raw URLs |
| STS credential remaining lifetime | Spot sessions near expiry | Signer metrics, never log tokens |
| Errors isolated by revision/node | Spot Pods with drifted clocks/providers | ARMS/SLS + ACK labels |
| CDN 403 vs OSS origin 403 | Separate edge vs origin | CDN/OSS logs |
| CORS OPTIONS failures | Spot browser policy issues | Browser Network + OSS logs |
| `AccessDenied` by action/prefix | Detect policy drift or anomalous behavior | OSS/RAM audit, SLS, ActionTrail where supported |

When building dashboards, avoid `full_url`, `signature`, `security_token`, or PII-bearing `object_key` as metric labels—that explodes cardinality and leaks secrets. Use bounded labels like `error_code`, `operation`, `region`, `bucket_classification`, and `service_version`.

### 19.2. Audit and Permission Lifecycle

- Every OSS permission needs an owner, purpose, bucket/prefix, and revocation path.
- API signers should use temporary RAM roles/STS lacking `oss:DeleteObject` if business flows only need GET/PUT.
- Isolate uploads under `uploads/<tenant>/*` with conditional policies and backend tenant checks.
- Keep URL TTLs short; never use long-lived URLs instead of proper sharing controls.
- If a URL leaks, mitigations include rotating the object key, updating policies, or revoking/rotating credentials per strategy—do not assume a per-URL revocation API exists.
- If an AccessKey leaks, revoke/rotate per incident response and audit logs/signed requests.
- Never flip a bucket to `public-read` or disable Block Public Access just to ease debugging.
- Ensure SLS/CDN analytics/traces do not store full token-bearing request URIs under broad-read permissions.

### 19.3. Production Incident Runbook

1. **Declare incident** when 403 or invoice-download failure rates cross thresholds; record scope, error codes, UTC, and RequestIds.
2. **Preserve evidence:** redacted XML responses/logs, deploy history, signer version, principal reference, STS expiry.
3. **Isolate scope:** only new ACK revisions or global? CDN involved or direct? GET or PUT? Fresh URLs or old URLs?
4. **Mitigate safely:** if triggered by a new signer release, roll back code/GitOps or shift traffic to stable while keeping private policies intact.
5. **Fix root cause:** fix method/headers/endpoint/TTL/clock or exact prefix policy; test in lab first.
6. **Verify:** mint fresh URL, test browser and SDK, verify tenant isolation, check SLOs and token refresh over time.
7. **Communicate:** update users/internal channels per severity without exposing auth tokens or URLs.
8. **Postmortem:** pinpoint why tests missed STS expiry, URL encoding, CDN rewrites, CORS, or explicit Denies; add automated regression tests.

## 20. Common Mistakes

1. **Seeing HTTP 403 and making the bucket public:** leaks data and usually fails to fix signature bugs.
2. **Confusing presigned GET URLs with static public URLs:** private objects require valid signatures/authorization.
3. **Using `curl -I` to test a signed GET:** HEAD and GET differ in the signed method.
4. **Appending query params after signing:** breaks the canonical request.
5. **Encoding/decoding the entire URL:** alters `+`, `%2F`, Unicode, and `&`.
6. **Checking only `x-oss-expires` and forgetting STS session expiry:** URL can die sooner.
7. **Confusing UTC with local time:** timezone display differs from clock drift, yet wrong UTC math breaks signing.
8. **Signing public host then swapping to internal/CDN:** signed host/path no longer matches.
9. **Not passing signed headers to browser uploads:** Content-Type/MD5/metadata mismatch.
10. **Using FormData POST with a PUT-signed URL:** two distinct upload protocols.
11. **Treating CORS as bucket authorization:** CORS only governs cross-origin browser behavior.
12. **Assuming RAM Allow suffices:** bucket policy/SCP/STS session Denies or conditions can still block.
13. **Not checking which credential source SDK picked:** env/role/RRSA can differ across Pods.
14. **Logging full presigned URLs to SLS/ARMS:** leaks bearer capabilities wherever logs are readable.
15. **Enabling `public-read` so CDN origin works:** use supported CDN-to-private-origin access designs.
16. **Missing RequestId/EC in incident records:** slows tracing and provider support.
17. **Skipping time-based token refresh tests:** testing GET right after deploy misses failures 20 minutes later.
18. **Assuming signed URLs enforce size/type/tenant:** validate at the signer and server-side with exact methods/prefixes/headers.

## 21. Self-Check Questions

1. Why can HTTP 403 alone not tell you the cause of an OSS error?
2. How do `RequestId`, `HostId`, and `EC` assist troubleshooting?
3. Which parts of an HTTP request does a V4 signature bind?
4. What happens if a frontend checks a signed GET URL using HEAD?
5. How do `x-oss-date` and `x-oss-expires` differ from V1 `Expires`?
6. With `x-oss-date=10:00Z` and `x-oss-expires=600`, when does the URL expire?
7. If STS expires at 10:05 while URL TTL runs to 10:10, when does the URL stop working?
8. On ACK, why can one Pod sign valid URLs while another triggers `SignatureDoesNotMatch`?
9. Why can editing `host` or `x-oss-process` after signing break requests?
10. A RAM role allows `GetObject` while a bucket policy denies the same prefix—what happens?
11. When Block Public Access is enabled, does `public-read` ACL allow anonymous GETs?
12. How do CORS preflight `OPTIONS` and an actual signed `PUT` differ?
13. Why shouldn't you use `Origin: *` as a substitute for authorization?
14. With custom domains/CDN, why can't you casually swap the hostname in a presigned OSS URL?
15. How do you guarantee users can download only their own tenant's invoices?
16. Which fields must be redacted before saving OSS errors to SLS or incident reports?
17. If a URL expires, can you edit `x-oss-expires` in the link to keep using it? Why?
18. When should you fix signer code vs RAM policy vs CORS?

## 22. Official References

Documents below reflect OSS mechanics published through **November 2026**. Verify exact SDK version, region, endpoint type, and policies before applying:

- [OSS — V4 signatures in presigned URLs](https://www.alibabacloud.com/help/en/oss/developer-reference/add-signatures-to-urls): `x-oss-*` format, canonical query/headers, and expiry.
- [OSS — Include a V4 signature in Authorization header](https://www.alibabacloud.com/help/en/oss/developer-reference/recommend-to-use-signature-version-4): region/date scope and header signing.
- [OSS — Troubleshoot SignatureDoesNotMatch](https://www.alibabacloud.com/help/en/oss/when-you-use-oss-api-or-oss-sdks-the-signaturedoesnotmatch-error-is-reported): credentials, endpoints, SDKs, and signing mismatches.
- [OSS — Error 0002-00000602](https://www.alibabacloud.com/help/en/oss/user-guide/0002-00000602): mismatch from HTTP method, headers, query, or signing IP restrictions.
- [OSS — Resolve RequestTimeTooSkewed](https://www.alibabacloud.com/help/en/oss/the-the-difference-between-the-request-time-and-the-current-time-is-too-large-error-message-is-returned): clock skew and UTC.
- [OSS — Error 0002-00000235](https://www.alibabacloud.com/help/en/oss/user-guide/0002-00000235): request arrives before URL validity window.
- [OSS — Error 0002-00000236](https://www.alibabacloud.com/help/en/oss/user-guide/0002-00000236): signed URL expired.
- [OSS — Use presigned URLs for uploads](https://www.alibabacloud.com/help/en/oss/user-guide/upload-files-using-presigned-urls): V4 Java example, PUT/POST, and signed headers.
- [OSS — RAM Policy](https://www.alibabacloud.com/help/en/oss/user-guide/ram-policy/): principal, resource, explicit deny, and policy diagnostics.
- [OSS — Access control mechanisms](https://www.alibabacloud.com/help/en/oss/how-to-control-access-permissions-on-oss): RAM, bucket policy, ACL, STS, and referer.
- [OSS — Block Public Access](https://www.alibabacloud.com/help/en/oss/user-guide/block-public-access): anonymous access and protection scopes.
- [OSS — Configure CORS](https://www.alibabacloud.com/help/en/oss/user-guide/configure-cross-origin-resource-sharing/): origins, methods, headers, and preflight.
- [OSS — HTTP 403 error codes](https://www.alibabacloud.com/help/en/oss/user-guide/http-403-error-code): mapping response codes.
- [ACK — Use RRSA for pod access](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/use-rrsa-to-authorize-pods-to-access-different-cloud-services): STS/OIDC identity on ACK.

**Key takeaway:** fixing OSS 403 requires knowing **what OSS actually rejected**: signature, timing, identity, or policy. V4 presigned URLs bind method/URI/query/headers and expire at the earlier of **URL deadline and STS deadline**, whereas `AccessDenied` requires checking actions, resources, and explicit denies. Rely on SDK V4, temporary least-privilege RAM roles, `Code/EC/RequestId` responses, redacted logs, and exact method/endpoint tests to resolve failures cleanly without compromising data security.
