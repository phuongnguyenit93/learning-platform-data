# Failure Policies When Revocation Sources Are Unreachable in Java

> **Module:** Java 8 — **Application Cryptography**. This lesson addresses the scenario where an application must verify an X.509 certificate's revocation status yet cannot reach the checking source. The focus is distinguishing **revoked certificate**, **reported unrevoked**, **status unknown**, **invalid response**, and **unreachable source**; selecting a risk-aligned hard-fail/soft-fail policy; using Java 8's `PKIXRevocationChecker`; and designing OCSP/CRL fallback, timeouts, caching, monitoring, and testing. All presented APIs remain supported in current Java.

## 1. The Scenario: Server Cannot Reach OCSP or CRL

A client receives a server's X.509 certificate. The signature is valid, the validity window is current, the hostname matches, and the certificate chain leads to a trusted anchor. Yet when the client attempts to verify the certificate has not been revoked, it cannot connect to the OCSP responder or download the CRL.

At this point there are two distinct questions:

1. **Has the certificate been revoked?** This is the certificate's security status.
2. **Can the client obtain evidence of that status?** This is the availability of the data source.

Losing connectivity does not prove the certificate is revoked; equally, **it does not prove the certificate is safe**.

For example, a certificate whose private key was leaked may have been revoked by the CA. If the OCSP server is temporarily down, the client cannot infer the certificate remains valid merely because no reply arrived.

A policy must define behavior when verification cannot be completed:

- **Hard-fail / fail-closed:** if status cannot be determined per policy, reject authentication.
- **Bounded soft-fail / fail-open:** permit continuing under narrowly defined transient retrieval errors while emitting alerts and recording risk.
- **Retry / fallback:** perform bounded retries or switch to another checking source before deciding.

No single choice fits every application. Decisions must reflect resource sensitivity, risk appetite, and availability requirements.

## 2. Certificate Revocation Is Part of PKIX Validation

An X.509 certificate can be revoked by the CA prior to expiration. Common reasons:

- The private key was compromised or suspected copied.
- The subject or identifying information is no longer trustworthy.
- The certificate was mis-issued or had an issuance process error.
- The subject is no longer authorized to use the certificate.
- The CA must revoke the certificate due to a security incident.

When checking a certificate chain, the application must also evaluate:

1. Each certificate's signature and issuer/subject relationship.
2. Trust anchor and certificate path.
3. `notBefore`/`notAfter` validity periods.
4. Basic constraints, key usage, extended key usage, and related policies.
5. Hostname/service identity in TLS.
6. Acceptable algorithms and key sizes.
7. Revocation status per policy.

**Revocation checking does not replace the other steps.** A certificate with OCSP `good` can still be expired, fail hostname matching, have wrong usage, fail to chain to a trust anchor, or use a forbidden algorithm. Conversely, a path valid in signatures and dates can still contain a revoked certificate.

### 2.1. `GOOD` Does Not Mean "Everything Is Trustworthy"

In OCSP, `good` means the responder reports no indication that the certificate is revoked within the queried scope/status. It does not replace full PKIX validation, prove the private key was never leaked, or act as independent proof that every certificate attribute is valid.

### 2.2. An Unreachable Source Is Not a Certificate Status

Distinguish:

~~~text
Certificate status:
    GOOD / REVOKED / UNKNOWN

Retrieval or validation result:
    RESPONSE_RECEIVED / NETWORK_UNAVAILABLE / INVALID_RESPONSE
~~~

`NETWORK_UNAVAILABLE` describes a data-retrieval failure. `UNKNOWN` is a status result a responder can return. Neither should ever be collapsed into `GOOD`.

## 3. Two Common Mechanisms: CRL and OCSP

### 3.1. CRL — Certificate Revocation List

A CRL is a list of revoked certificates, issued and digitally signed by a CA or authorized CRL issuer. Each entry typically identifies a certificate by serial number within the issuer's context.

Conceptual flow:

~~~text
Client
  |
  | download CRL from distribution point / repository
  v
CRL issuer
  |
  | digitally signed CRL
  v
Client verifies:
  - CRL signature and issuer
  - thisUpdate / nextUpdate
  - scope and distribution point
  - certificate serial number
  |
  +-- present in CRL --> REVOKED
  |
  +-- absent from CRL and CRL has full coverage --> not listed as revoked
  |
  +-- CRL missing, stale, or unverifiable --> no trustworthy conclusion
~~~

**Advantages:**

- Can be downloaded once and used to check many certificates issued by the same issuer.
- Can be cached locally and distributed via repositories.
- Avoids sending individual per-certificate status queries to a responder.

**Limitations:**

- CRLs can be large, especially for CAs issuing many certificates.
- CRLs update periodically; a fresh revocation may not yet appear in a cached CRL.
- Downloading CRLs can consume bandwidth and time.
- If a CRL is expired or does not cover the target certificate, the result must not be treated as current evidence.

Under RFC 5280, `thisUpdate` and `nextUpdate` describe issuance time and expected deadline for the next CRL. Applications must check freshness and scope before relying on the result.

### 3.2. OCSP — Online Certificate Status Protocol

OCSP lets a client query a certificate's status through a responder.

~~~text
Client
  |
  | OCSP request (certificate identifier)
  v
OCSP responder
  |
  | signed OCSP response
  v
Client verifies:
  - response matches queried certificate
  - responder signature is valid and authorized
  - response is still fresh
  - GOOD / REVOKED / UNKNOWN status
~~~

Primary statuses in RFC 6960:

| OCSP Status | Meaning | Typical Action |
| --- | --- | --- |
| `good` | Responder reports no evidence that the certificate is revoked | May proceed with other PKIX checks |
| `revoked` | Certificate has been revoked or placed in revoked status per response | Reject certificate |
| `unknown` | Responder cannot determine status | Try another source if policy allows; if still unknown, apply policy |

An OCSP response is signed data. Clients must verify the signature, responder identity/authorization, certificate identifier, and validity timestamps. Never accept a response simply because HTTP 200 arrived or parsing succeeded.

**Advantages:**

- Answers per certificate, typically reducing download size compared to large CRLs.
- Can reflect status updates faster than CRL issuance cycles.
- Responses can be cached for their validity interval.

**Limitations:**

- Depends on networking and responder availability.
- Clients may generate many queries across many certificates or connections.
- Requires verifying signatures, responder authorization, and freshness.
- May reveal to the responder which certificate a client is checking, depending on architecture and query pattern.

### 3.3. OCSP and CRL Can Serve as Fallbacks for Each Other

Java's PKIX revocation checker supports both mechanisms. The `PKIXRevocationChecker` API docs state it defaults to preferring OCSP with CRL as fallback; `PREFER_CRLS` reverses preference, and `NO_FALLBACK` disables fallback.

However, **provider default configuration** also plays a role. For the Oracle/SUN provider using the default revocation mechanism, security property `ocsp.enable` defaults to `false`; Oracle's configuration table describes CRL-only when revocation is enabled while OCSP is off. Enabling `ocsp.enable=true` activates OCSP with potential CRL fallback on failure. When attaching an explicit `PKIXRevocationChecker`, consult the exact contract of the checker and running provider; never infer behavior from a single property alone.

### 3.4. Never Fall Back Once a `REVOKED` Verdict Is Obtained

If a valid, authenticated, and fresh status source confirms a certificate is revoked, another source temporarily returning `good` or being unreachable must never downgrade the verdict and allow the certificate through. When sources conflict, apply a conservative policy, record evidence, and investigate freshness/provider configuration.

## 4. Classifying Outcomes Before Deciding

This is the most important part of this lesson. Do not collapse all errors into a boolean `valid` / `invalid`.

| Outcome | Example | Security Meaning | Handling Direction |
| --- | --- | --- | --- |
| `GOOD` | Valid OCSP response reports `good`; fresh CRL covers certificate | Evidence of non-revoked status within checked scope | Proceed with remaining certificate validation steps |
| `REVOKED` | Valid OCSP/CRL indicates serial is revoked | Certificate must not be accepted | Reject, never soft-fail |
| `UNKNOWN` | OCSP responder does not know status | Inconclusive | Try another source per policy; if still unknown, never turn into `good` |
| `NETWORK_UNAVAILABLE` | DNS, connect, timeout, proxy, or routing error | Could not retrieve status evidence | Retry/fallback; then hard-fail or bounded soft-fail |
| `TRY_LATER` / `INTERNAL_ERROR` | OCSP responder temporarily unable to process request | Responder reports transient error | Can retry/fallback; Java `SOFT_FAIL` covers specific conditions |
| `INVALID_RESPONSE` | Bad signature, wrong certificate identifier, stale response, parse failure | No valid evidence | Reject or try another trusted source; do not skip like a network error |
| `UNAUTHORIZED` | Responder refuses request or lacks authority to answer | No status evidence | Inspect config/permissions; do not soft-fail by default |
| `STALE_DATA` | CRL/OCSP response is expired | Insufficient basis to trust freshness | Fetch fresh data or apply unresolved policy |

### 4.1. `UNKNOWN` Differs from `NETWORK_UNAVAILABLE`

- `UNKNOWN` means the responder replied, yet does not know the status.
- `NETWORK_UNAVAILABLE` means the client received no proper response due to retrieval failure.
- `INVALID_RESPONSE` means the client received data that cannot be trusted or verified.

These three cases differ in cause and trust level. A soft-fail policy must not turn all three into "accept."

### 4.2. Stale Is Not `Good`

An OCSP response whose `thisUpdate` is too far in the past or whose `nextUpdate` has passed may no longer be trustworthy. Likewise, an expired CRL cannot be assumed current by default.

Never adopt a rule like "once a `good` response was cached, cache forever." Once a cache entry expires, status must be re-evaluated against policy and updated sources.

### 4.3. Certificate Errors Are Not Status-Source Errors

A certificate with an invalid signature, expired validity, hostname mismatch, or no path to a trust anchor must be rejected even when OCSP/CRL servers are up and returning `good`. Soft-fail adjusts only the **inability to retrieve revocation status under defined conditions**; it never relaxes other certificate checks.

## 5. Hard-Fail, Soft-Fail, and Fail-Open / Fail-Closed

### 5.1. Hard-Fail (Fail-Closed)

Hard-fail means that if revocation status cannot be verified, the certificate is rejected for the protected operation.

~~~text
GOOD + other PKIX checks valid --> ACCEPT
REVOKED                        --> REJECT
unresolved UNKNOWN             --> REJECT
NETWORK_UNAVAILABLE            --> REJECT
INVALID_RESPONSE               --> REJECT
STALE_DATA                     --> REJECT or fetch fresh source; do not use old data
~~~

Advantages:

- Never opens a door to a revoked certificate just because the status source lost connectivity.
- Clear policy, easy to audit.
- Suited where authentication carries high risk and revocation checking is mandatory.

Trade-offs:

- A CA/OCSP/CRL, DNS, or network egress outage can disrupt legitimate traffic.
- Requires well-operated data sources, proxies, timeouts, and fallback to reduce false outages.

### 5.2. Bounded Soft-Fail

Soft-fail can allow proceeding when **status cannot be obtained due to specific transient retrieval errors**. It does not mean accepting every unverified certificate.

An application-layer policy might express:

~~~text
GOOD                  --> ACCEPT
REVOKED               --> REJECT
NETWORK ERROR         --> try fallback source
OCSP internalError /
tryLater              --> retry/fallback
all sources still
network-failing       --> may ACCEPT_WITH_WARNING if policy allows
UNKNOWN               --> never convert automatically to GOOD
INVALID RESPONSE      --> REJECT or try another trusted source
~~~

Java's `PKIXRevocationChecker.Option.SOFT_FAIL` has a specific contract: it permits the revocation check to succeed when status cannot be determined due to network errors fetching CRL/OCSP or certain OCSP responder errors like `internalError`/`tryLater`. When fallback remains enabled, the Java API specifies the check may succeed only if **both mechanisms** fail for one of the permitted reasons. Setting `NO_FALLBACK` changes fallback behavior.

**`SOFT_FAIL` does not ignore `REVOKED`, does not validate badly signed responses, and is not a "trust all" mode.**

### 5.3. Fail-Open Is a Risk-Acceptance Decision

Fail-open can maintain availability during brief outages, yet extends the window during which a revoked certificate might still be accepted. Risk rises if private keys are compromised, certificates protect sensitive access, or a revocation source outage persists.

If a product chooses soft-fail, define:

- Which errors count as transient and skippable.
- Which certificate/service types may use soft-fail.
- Maximum duration allowed to continue with undetermined status.
- Retry counts, timeouts, and fallback rules.
- Alerting, auditing, and conditions to revert to hard-fail.
- Who owns the risk-acceptance decision and how changes are approved.

Never enable soft-fail globally merely to silence connection errors.

### 5.4. Risk-Based Selection Table

| Context | Commonly Appropriate Policy to Evaluate | Reason |
| --- | --- | --- |
| Payments, critical transaction signing, privileged access | Prefer hard-fail when status is undetermined | High impact of accepting a revoked certificate |
| Internal service authentication with managed status sources | Hard-fail or very narrow, bounded, monitored soft-fail | HA sources, caching, and controlled network paths can be engineered |
| Non-sensitive tasks where availability dominates | May consider soft-fail for transient network errors | Risk may be acceptable if scope and duration are bounded |
| Signature/document verification needing long-term audit | Apply status policy at signing time with archival evidence | May need historical validation, timestamps, and archival proofs |

This is risk-evaluation guidance, not a universal mandate across industries. System standards, contracts, regulations, and architecture must be weighed.

## 6. Java 8: `PKIXRevocationChecker` and Its Options

`java.security.cert.PKIXRevocationChecker`, available since Java 8, is the PKIX checker for OCSP/CRL revocation status.

Options:

| Option | Effect | Note |
| --- | --- | --- |
| `SOFT_FAIL` | Ignores specified network and OCSP responder errors | Does not ignore `revoked` or arbitrary errors |
| `PREFER_CRLS` | Prefers CRL over OCSP | Fallback depends on provider/options |
| `NO_FALLBACK` | Disables fallback mechanism | Understand impact when the preferred source is unreachable |
| `ONLY_END_ENTITY` | Checks only the end-entity certificate | Skips intermediate CAs; use only when policy permits |

### 6.1. Obtaining the Checker from PKIX `CertPathValidator`

~~~java
CertPathValidator validator =
        CertPathValidator.getInstance("PKIX");

PKIXRevocationChecker checker =
        (PKIXRevocationChecker) validator.getRevocationChecker();
~~~

This is a Java 8 snippet. The PKIX provider supplies the checker. If a provider does not support the required API/algorithm, handle configuration errors or choose an appropriate provider; never silently disable revocation.

### 6.2. Configuring `SOFT_FAIL`

~~~java
checker.setOptions(EnumSet.of(
        PKIXRevocationChecker.Option.SOFT_FAIL));
~~~

This snippet only configures the option. It has not validated any certificate or made a business decision yet. Execution happens once the checker is attached to `PKIXParameters` or `PKIXBuilderParameters` and passed to a validator/builder.

### 6.3. Preferring CRLs While Keeping Fallback

~~~java
checker.setOptions(EnumSet.of(
        PKIXRevocationChecker.Option.PREFER_CRLS));
~~~

This configuration prioritizes CRLs per checker contract. Omit `NO_FALLBACK` if policy allows the provider to try the remaining mechanism. Provider fallback details should be tested against real certificates, CRLs, and OCSP endpoints.

### 6.4. Disabling Fallback Is an Intentional Choice

~~~java
checker.setOptions(EnumSet.of(
        PKIXRevocationChecker.Option.PREFER_CRLS,
        PKIXRevocationChecker.Option.NO_FALLBACK));
~~~

Then, if the preferred CRL source is unreachable, the provider will not switch to OCSP. This can fit environments accepting only a single controlled status source, at the cost of reduced availability.

### 6.5. `ONLY_END_ENTITY` Is Not a Default Optimization

~~~java
checker.setOptions(EnumSet.of(
        PKIXRevocationChecker.Option.ONLY_END_ENTITY));
~~~

This option checks revocation only on the leaf certificate. Intermediate CA certificates can also be revoked; skipping them can open policy gaps. Use only when the application's trust model and regulations explicitly permit it.

### 6.6. Combining Options

~~~java
checker.setOptions(EnumSet.of(
        PKIXRevocationChecker.Option.PREFER_CRLS,
        PKIXRevocationChecker.Option.SOFT_FAIL));
~~~

This example combines CRL preference and soft-fail. It **does not** mean unreachable CRLs always accept immediately; when fallback is enabled, the Java API dictates `SOFT_FAIL` succeeds only after both CRL and OCSP fail for listed reasons.

## 7. Attaching the Checker to `PKIXParameters` and Validating a Certificate Path

The following is a **method fragment** for an application that already has:

- `CertPath path`: certificate chain to verify.
- `Set<TrustAnchor> trustAnchors`: application-managed trust anchors.
- A PKIX provider supporting the revocation checker.

~~~java
CertPathValidator validator =
        CertPathValidator.getInstance("PKIX");

PKIXRevocationChecker checker =
        (PKIXRevocationChecker) validator.getRevocationChecker();

checker.setOptions(EnumSet.of(
        PKIXRevocationChecker.Option.SOFT_FAIL));

PKIXParameters params = new PKIXParameters(trustAnchors);

// Attach checker before validating.
params.addCertPathChecker(checker);

// Custom PKIXRevocationChecker is still used once attached to params.
params.setRevocationEnabled(false);

CertPathValidatorResult result =
        validator.validate(path, params);
~~~

**Important note:** When a `PKIXRevocationChecker` is added to `PKIXParameters`, the checker is cloned. Therefore configure all options before calling `addCertPathChecker`; mutating the original object afterward does not affect the added checker. The checker is also not thread-safe per API contract; never share a mutable instance across concurrent validations.

### 7.1. Why Does the Example Set `setRevocationEnabled(false)`?

Once a `PKIXRevocationChecker` is added to parameters, it performs revocation checking regardless of the `RevocationEnabled` flag. Oracle's examples set `false` to avoid running the provider's default mechanism alongside the custom checker. **`false` here does not disable the attached checker.**

Without an explicit checker, `PKIXParameters` defaults `revocationEnabled` to `true`; the default provider decides the actual mechanism from its configuration.

### 7.2. Validating a Path Does More Than Call the Checker

`validator.validate(path, params)` executes PKIX certification path validation with all corresponding checks. If the path is invalid due to signature, trust anchor, dates, critical extensions, or policy-enforced revocation, the method throws `CertPathValidatorException`.

Never catch all exceptions and return "valid." Classify causes and preserve certificate validation failure semantics.

### 7.3. Integrating with `CertPathBuilder`

If the application needs to discover and build the certificate path as well, `PKIXRevocationChecker` can be configured on `PKIXBuilderParameters` and passed to `CertPathBuilder.build`. That is a distinct path from validating a pre-built `CertPath`.

### 7.4. Controlling Checker Lifecycle

- Instantiate a checker per configuration/validation context as appropriate.
- Configure options and OCSP responder before adding to parameters.
- Do not modify the checker after adding it.
- Do not share mutable checkers across threads.
- Record soft-fail exceptions/metrics per actual provider and lifecycle.
- Verify behavior on the exact deployed JDK/provider, not solely on one development environment.

`getSoftFailExceptions()` exposes the list of suppressed exceptions when `SOFT_FAIL` is active. However, because `parameters` clones the checker when added, do not assume the original reference you hold is always the internal executing instance. Design telemetry around the API/provider lifecycle and verify with integration tests.

## 8. Distinguishing Explicit `PKIXRevocationChecker` from Oracle Provider Defaults

This is a frequent source of misconfiguration because multiple configuration layers exist.

### 8.1. When Using an Explicit `PKIXRevocationChecker`

Java SE documentation describes the checker as supporting OCSP and CRL, defaulting to OCSP first with CRL fallback. This can be changed via `PREFER_CRLS` or fallback disabled via `NO_FALLBACK`.

### 8.2. When Using the Oracle/SUN Provider Default Revocation Mechanism

Oracle documentation states:

- `PKIXParameters` has revocation enabled by default.
- Security property `ocsp.enable` defaults to `false`.
- If revocation is enabled and OCSP is not enabled, the provider's default mechanism uses CRLs.
- When OCSP is enabled and an eligible failure occurs, the provider can fall back to CRLs.
- If OCSP definitively answers `revoked` or `good`, the provider does not fall back just to try another source.

`ocsp.enable` is a **security property**, not a boolean to guess from hostnames. It can be configured in `java.security` or via `Security.setProperty` per runtime rules.

### 8.3. Do Not Mix Configurations Without Understanding the Provider

An application may simultaneously involve:

1. Default revocation behavior of the PKIX provider.
2. Custom `PKIXRevocationChecker`.
3. TLS/JSSE revocation configuration.
4. OCSP responder URLs and CRL distribution points inside certificates.

Toggling a single property does not prove the entire validation path enforces the intended policy. Identify which code path actually runs and test it with concrete chains and responses.

## 9. TLS and OCSP: Configuring at the Right Layer

Certificate revocation checking frequently occurs during TLS handshakes. However, a program might use `CertPathValidator` directly or use JSSE `TrustManager`; configuring those two paths is not completely identical.

### 9.1. Client-Driven OCSP in Java 8

Oracle notes support for client-driven OCSP in TLS starting in **JDK 8u261**. Thus "Java 8" here must specify update level; never assume every old JDK 8 build has identical TLS behavior.

Per Oracle's JSSE guide, both revocation checking and OCSP must be enabled accordingly. Default configuration must not be assumed to enable OCSP merely because the application uses HTTPS.

### 9.2. OCSP Stapling

With stapling, the server sends a pre-fetched OCSP response during the handshake. The client must still verify the response, signature, certificate identifier, and freshness; the server attaching a response does not automatically make it trustworthy.

OCSP stapling reduces direct responder access by every client, yet does not eliminate the need to handle missing, stale, invalid, or absent stapled status.

### 9.3. Never Fix Revocation Errors with a Trust-All `TrustManager`

This is a severe anti-pattern:

~~~java
// ANTI-PATTERN: never use a TrustManager that accepts every certificate.
TrustManager[] trustAll = new TrustManager[] {
    new X509TrustManager() {
        public X509Certificate[] getAcceptedIssuers() {
            return new X509Certificate[0];
        }
        public void checkClientTrusted(
                X509Certificate[] chain, String authType) {
        }
        public void checkServerTrusted(
                X509Certificate[] chain, String authType) {
        }
    }
};
~~~

The snippet above skips certificate chain validation entirely; it is not a fix for OCSP outages. Never replace trust validation with an empty trust manager, disable hostname verification to bypass status failures, or catch exceptions and default to success.

## 10. Timeouts, Retries, and Fallback When Sources Are Unreachable

### 10.1. Connect Timeout and Read Timeout Are Two Separate Limits

- **Connect timeout:** maximum time to establish a connection to the OCSP/CRL endpoint.
- **Read timeout:** maximum time waiting for data after connecting.

With only a connect timeout and no read timeout, an opened connection that returns no bytes can hold resources far longer than expected.

### 10.2. Current Oracle JDK Provides Timeout Properties for CRL/OCSP

Oracle JDK 26 documentation lists provider-specific system properties:

| Property | Effect | Default in Oracle JDK 26 Docs |
| --- | --- | --- |
| `com.sun.security.ocsp.timeout` | OCSP connect timeout | 15 seconds |
| `com.sun.security.ocsp.readtimeout` | OCSP read timeout | Matches connect timeout |
| `com.sun.security.crl.timeout` | CRL connect timeout | 15 seconds |
| `com.sun.security.crl.readtimeout` | CRL read timeout | 15 seconds |
| `com.sun.security.cert.timeout` | Certificate AIA connect timeout | 15 seconds |
| `com.sun.security.cert.readtimeout` | Certificate AIA read timeout | 15 seconds |

These are Oracle/SUN implementation properties, **not all of them are portable Java SE APIs**. Verify the exact production JDK/provider before configuring.

A value of `0` in these timeout properties is documented by Oracle as unlimited time. Never use infinite timeouts on a network-facing service; a hanging endpoint can pin threads and exhaust resources.

### 10.3. Retries Must Be Bounded

An operational strategy can include:

1. One attempt to the preferred source.
2. On transient failure, wait briefly with backoff/jitter.
3. Retry up to a configured bound.
4. Switch to fallback source if policy/provider permits.
5. If still undetermined, apply approved hard-fail or soft-fail.

Never retry indefinitely. Never fire hundreds of simultaneous requests the instant an OCSP responder recovers; use bounded concurrency and backoff to prevent overload.

### 10.4. Never Retry After a `REVOKED` Verdict

A valid `REVOKED` response is a security conclusion, not a transport error. Never retry hoping to receive `GOOD` and discard the revoked response. If sources conflict, record and investigate freshness, issuer, certificate identifier, and response timestamps.

### 10.5. Distinguishing DNS, Proxy, Firewall, and Responder Errors

When unreachable, log sufficient operational context to classify:

- DNS lookup failure.
- TCP connection timeout/refused.
- TLS/proxy/network egress failure if the endpoint uses HTTPS or requires a proxy.
- Read timeout.
- OCSP responder returning `tryLater`/`internalError`.
- Invalid HTTP status or ASN.1 response.
- Unverifiable responder certificate.

Never emit sensitive tokens or entire certificate chains into public logs; retain serial/issuer/endpoint and error codes per audit policy.

## 11. Freshness and Caching: Never Use Old Status Indefinitely

### 11.1. OCSP Responses Have Validity Timestamps

Key timing fields in OCSP:

- `thisUpdate`: most recent time the responder knew status was accurate.
- `nextUpdate`: time at or before which newer info will be available.
- `producedAt`: time the response was created/signed.
- `revocationTime`: revocation timestamp if status is `revoked`.

Clients must confirm the response matches the certificate and remains fresh per policy. A response with `nextUpdate` in the past or `thisUpdate` in the future relative to a valid clock may not be trustworthy.

### 11.2. CRLs Also Have `thisUpdate` and `nextUpdate`

CRLs must be verified for signature, issuer, scope, and freshness. Never treat an expired CRL as a `GOOD` result merely because the serial does not appear in the list.

### 11.3. Cache Keyed by Issuer and Certificate Identity

Never cache by serial number alone: a serial number is meaningful only within an issuer's scope. Cache keys should properly identify both certificate and issuer using appropriate identifiers.

### 11.4. `GOOD` Cache Entries Must Expire

A `GOOD` status at time `T` does not guarantee the certificate remains unrevoked at `T + 1`. Caches must respect response validity intervals, freshness policy, and approved staleness bounds. Never extend a cached status by ignoring `nextUpdate`.

### 11.5. Cache `REVOKED` Conservatively

A verified `revoked` status must be handled conservatively. Never evict a `revoked` cache entry simply because another request failed or another source lacked data. If a legitimate CA status change occurs (such as release from `certificateHold` in a delta CRL), handle it per RFC and provider semantics rather than ad-hoc cache mutation.

### 11.6. System Clocks Are a Security Dependency

Incorrect clocks can cause clients to misjudge freshness or validity windows. Reliable time synchronization, clock-drift monitoring, and clock-skew testing are integral to PKI operations.

## 12. Policy-Driven Decisions Instead of Catch-All Exceptions

A business layer should classify check results before deciding.

~~~text
                 Inspect certificate path
                           |
                           v
                 Gather revocation status
                           |
           +---------------+----------------+
           |               |                |
         GOOD           REVOKED       Inconclusive
           |               |                |
           v               v                v
     PKIX checks       REJECT         Classify cause
      continue                             |
                               +------------+-------------+
                               |            |             |
                           NETWORK       UNKNOWN       INVALID
                               |            |             |
                         Retry/fallback  Try other   Reject / other
                               |        source per   trusted source
                               |          policy
                               v
                      Still unreachable?
                               |
                    +----------+----------+
                    |                     |
                 HARD-FAIL             SOFT-FAIL
                    |                     |
                  REJECT         Accept with warning
                                  only if policy allows
~~~

This diagram depicts application policy. A real PKIX provider may execute OCSP/CRL fallback internally; avoid layering an extra query pass without understanding its ordering and semantics.

### 12.1. Return Meaningful Results

Instead of a plain boolean, use a domain enum/result type:

~~~java
enum RevocationDecision {
    GOOD,
    REVOKED,
    UNKNOWN,
    UNAVAILABLE,
    INVALID_RESPONSE
}
~~~

This is an **illustrative domain model**, not a built-in Java SE enum. It enables callers to distinguish outcomes instead of returning `true` simply because an exception was not caught.

### 12.2. Separate Status Determination from Availability Policy

One function can determine status (`GOOD`/`REVOKED`/`UNKNOWN`). Another policy decides whether `UNAVAILABLE` causes rejection or soft-fail. Keeping these two steps separate makes security reviews clearer and allows testing each independently.

### 12.3. Never Turn Errors into `null` and Continue

~~~java
// ANTI-PATTERN:
try {
    return checkRevocation(certificate);
} catch (Exception ex) {
    return null; // Callers may misinterpret as "no error."
}
~~~

This loses the root cause and introduces an ambiguous state. Return an explicit result type or throw an appropriately categorized exception; callers must implement explicit policies for `UNAVAILABLE`/`UNKNOWN`.

## 13. Monitoring and Operations During Revocation Source Outages

Soft-fail is safe only when operators know it is happening. A system should track:

1. OCSP request successes/failures.
2. CRL fetch successes/failures.
3. Fallback rate from OCSP to CRL.
4. Count of `UNKNOWN` statuses.
5. Count of stale or invalid responses.
6. Count of `SOFT_FAIL` network-error bypasses.
7. p50/p95/p99 latency of revocation checks.
8. Count of hard-fail authentication rejections.
9. CRL/OCSP cache age and remaining time until `nextUpdate`.
10. Which endpoints time out and which DNS/proxy/firewall layers fail.

### 13.1. Soft-Fail Alerts Must Be Visible

Do not write one debug log line and forget it. When a certificate is accepted despite undetermined revocation status due to network errors, emit metrics/counters and contextual logs. If the soft-fail rate climbs, trigger threshold and duration alerts.

### 13.2. Avoid Excessive Logging on Every Retry

A repeated endpoint failure across thousands of requests can flood logs. Use rate-limited logging, aggregated metrics, and correlation IDs to maintain outage visibility without exhausting log pipelines.

### 13.3. Circuit Breakers Must Preserve Security Semantics

A circuit breaker can stop calling a failing responder to shed load. However, an open circuit **is not `GOOD`**. While a circuit is open, policy must still dictate hard-fail, fallback to another source, or approved soft-fail.

### 13.4. Network Paths to CA/OCSP/CRL Are Part of the System

Operations must verify DNS, proxies, firewalls, egress allowlists, endpoint TLS trust, and reachability of URIs in certificate extensions. A network policy change can break certificate validation even when certificates themselves are unchanged.

## 14. Testing Failure Policies

Do not test only the happy path where the OCSP server responds normally. A minimal test suite should cover:

| Scenario | Expected Outcome |
| --- | --- |
| OCSP `GOOD`, valid and fresh response | Revocation check passes |
| OCSP `REVOKED` | Reject |
| OCSP `UNKNOWN` | Try another source per policy; never auto-accept |
| OCSP connect timeout, CRL `GOOD` and fresh | Can pass after fallback |
| OCSP timeout, CRL also timeout, hard-fail | Reject |
| OCSP timeout, CRL also timeout, soft-fail enabled | Can pass only if error qualifies for `SOFT_FAIL` and provider handles it |
| OCSP `internalError`/`tryLater` | Retry/fallback; `SOFT_FAIL` per contract |
| Invalid response signature | Reject or use another trusted source; do not treat as network error |
| Response for wrong certificate identifier | Reject |
| Stale response | Fetch fresh source or apply unresolved policy |
| Invalid CRL signature | Reject |
| CRL past `nextUpdate` | Do not treat as current data |
| Expired certificate | Reject even if OCSP is `GOOD` |
| Revoked intermediate certificate | Reject if policy checks full chain |
| Wrong hostname | TLS identity validation rejects even if revocation is `GOOD` |
| DNS/proxy/firewall failure | Classified as retrieval failure |
| Large clock skew | Freshness check fails or triggers appropriate alert |
| Concurrent requests | No infinite retries or thread exhaustion |
| Different providers/JDKs | Verify fallback and timeout behavior per runtime |
| Soft-fail triggered | Metrics, logs, and alerts emitted |

### 14.1. Test Status Separately from Transport

Configure mock OCSP/CRL responders to emit `GOOD`/`REVOKED`/`UNKNOWN` alongside transport errors. Mocking only HTTP timeouts leaves `UNKNOWN` semantics and response signature verification untested.

### 14.2. Test Ordered Fallback

Force the preferred source to fail and make the secondary source return `GOOD`/`REVOKED`/`UNKNOWN`. Verify the configured provider order. With `PREFER_CRLS`, verify CRLs are tried first per actual provider; with `NO_FALLBACK`, verify the second source is never contacted.

### 14.3. Test Stale Caches

Create CRL/OCSP responses with `nextUpdate` in the past alongside fresher responses. Verify code never treats a stale response as proof of `GOOD` solely because its signature is valid.

### 14.4. Test Certificate Path Independently from Revocation Sources

Use a valid chain and a chain with invalid signature/trust anchor/hostname to prove soft-fail never causes other validation steps to pass.

## 15. Standalone Runnable Java 8 Example: Configuring Checker and Simulating Policy

The following program has two explicit goals:

1. Obtain `PKIXRevocationChecker` from the PKIX provider and configure real `SOFT_FAIL` via Java API.
2. Exercise a **policy decision function** against simulated outcomes: `GOOD`, `REVOKED`, `UNKNOWN`, network error after fallback, `tryLater`, and invalid response.

The program **does not send live OCSP requests or download real CRLs**, as doing so requires certificate chains, responders/repositories, and network fixtures. It verifies API availability on the runtime and tests application decision logic; real integration tests must use dedicated test CAs/OCSP/CRLs.

Save as **`RevocationPolicyDemo.java`**:

~~~java
import java.security.cert.CertPathValidator;
import java.security.cert.PKIXRevocationChecker;
import java.util.EnumSet;

public final class RevocationPolicyDemo {
    enum Status {
        GOOD,
        REVOKED,
        UNKNOWN,
        NETWORK_UNAVAILABLE_AFTER_FALLBACK,
        RESPONDER_TRY_LATER_AFTER_FALLBACK,
        INVALID_RESPONSE
    }

    enum Policy {
        HARD_FAIL,
        SOFT_FAIL
    }

    enum Decision {
        ACCEPT,
        ACCEPT_WITH_WARNING,
        REJECT
    }

    static Decision decide(Status status, Policy policy) {
        switch (status) {
            case GOOD:
                return Decision.ACCEPT;
            case NETWORK_UNAVAILABLE_AFTER_FALLBACK:
            case RESPONDER_TRY_LATER_AFTER_FALLBACK:
                return policy == Policy.SOFT_FAIL
                        ? Decision.ACCEPT_WITH_WARNING : Decision.REJECT;
            case REVOKED:
            case UNKNOWN:
            case INVALID_RESPONSE:
            default:
                return Decision.REJECT;
        }
    }

    public static void main(String[] args) throws Exception {
        CertPathValidator validator =
                CertPathValidator.getInstance("PKIX");
        PKIXRevocationChecker checker =
                (PKIXRevocationChecker) validator.getRevocationChecker();
        checker.setOptions(EnumSet.of(
                PKIXRevocationChecker.Option.SOFT_FAIL));

        System.out.println("PKIX validator available = "
                + "PKIX".equals(validator.getAlgorithm()));
        System.out.println("SOFT_FAIL configured = "
                + checker.getOptions().contains(
                        PKIXRevocationChecker.Option.SOFT_FAIL));
        System.out.println("soft-fail exceptions before validation = "
                + checker.getSoftFailExceptions().size());

        System.out.println("good + hard-fail = "
                + decide(Status.GOOD, Policy.HARD_FAIL));
        System.out.println("revoked + soft-fail = "
                + decide(Status.REVOKED, Policy.SOFT_FAIL));
        System.out.println("network unavailable + hard-fail = "
                + decide(Status.NETWORK_UNAVAILABLE_AFTER_FALLBACK,
                        Policy.HARD_FAIL));
        System.out.println("network unavailable + soft-fail = "
                + decide(Status.NETWORK_UNAVAILABLE_AFTER_FALLBACK,
                        Policy.SOFT_FAIL));
        System.out.println("tryLater + soft-fail = "
                + decide(Status.RESPONDER_TRY_LATER_AFTER_FALLBACK,
                        Policy.SOFT_FAIL));
        System.out.println("unknown + soft-fail = "
                + decide(Status.UNKNOWN, Policy.SOFT_FAIL));
        System.out.println("invalid response + soft-fail = "
                + decide(Status.INVALID_RESPONSE, Policy.SOFT_FAIL));
    }
}
~~~

Compile and run on a JDK supporting target Java 8:

~~~bash
javac --release 8 RevocationPolicyDemo.java
java RevocationPolicyDemo
~~~

Directly on JDK 8, use `javac RevocationPolicyDemo.java`. The source uses only Java 8 APIs.

**Actual verified stdout after compiling and running:**

~~~text
PKIX validator available = true
SOFT_FAIL configured = true
soft-fail exceptions before validation = 0
good + hard-fail = ACCEPT
revoked + soft-fail = REJECT
network unavailable + hard-fail = REJECT
network unavailable + soft-fail = ACCEPT_WITH_WARNING
tryLater + soft-fail = ACCEPT_WITH_WARNING
unknown + soft-fail = REJECT
invalid response + soft-fail = REJECT
~~~

### 15.1. Why Is `revoked + soft-fail` Still `REJECT`?

`SOFT_FAIL` applies only to specified transient status-retrieval errors allowed by the Java API. A valid `REVOKED` status is not in that category; the application must reject the certificate.

### 15.2. Why Does `network unavailable` Yield `ACCEPT_WITH_WARNING` in One Policy?

That is the simulated business function's decision after both preferred and fallback sources failed due to permitted errors. Under `HARD_FAIL`, the same situation yields `REJECT`.

### 15.3. Why Is `UNKNOWN` Still `REJECT`?

`UNKNOWN` means the responder replied without knowing the status. It is not `GOOD` evidence and does not automatically fall into the network-error set skipped by Java `SOFT_FAIL`. Another source can be tried; if still unresolved, policy must decide explicitly rather than turning `UNKNOWN` into `GOOD`.

### 15.4. Why Does `invalid response` Not Soft-Fail?

A response with a bad signature, wrong certificate identifier, or stale timestamps is not trustworthy evidence. Allowing continuation merely because the parser/network received bytes weakens protection. Another trusted source can be consulted per policy, yet an invalid response must never be treated as `GOOD`.

### 15.5. Limitations of the Demo

- Does not generate CA/test leaf certificates.
- Does not execute PKIX validation against a real chain.
- Does not open OCSP connections or download CRLs.
- Does not verify provider fallback/timeouts across every JDK.
- Is not a benchmark.
- Does not replace integration tests with a controllable test CA and responder.

It only verifies the Java 8 API and illustrative decision logic. Actual network behavior must be tested on the exact deployment JDK/provider.

## 16. Common Mistakes and Fixes

### Mistake 1 — Unreachable OCSP Means the Certificate Is Valid

Missing response is not `GOOD`. **Fix:** classify as `NETWORK_UNAVAILABLE` and apply approved hard-fail/soft-fail.

### Mistake 2 — Unreachable OCSP Means the Certificate Is Revoked

Network loss does not prove `REVOKED`. **Fix:** separate certificate status from retrieval outcome.

### Mistake 3 — Using a Boolean for All Outcomes

Fails to distinguish `UNKNOWN`, `INVALID`, and `UNAVAILABLE`. **Fix:** use a domain result enum/type carrying cause.

### Mistake 4 — Enabling `SOFT_FAIL` and Catching All Exceptions

`SOFT_FAIL` covers only API-defined conditions. **Fix:** never swallow `CertPathValidatorException` wholesale; classify failures properly.

### Mistake 5 — Allowing `SOFT_FAIL` to Pass Revoked Certificates

Wrong. Revoked is not a network error. **Fix:** strictly preserve `REJECT` for `revoked` status.

### Mistake 6 — Treating OCSP `UNKNOWN` as `GOOD`

`UNKNOWN` means the responder could not determine status. **Fix:** try another source or reject per policy if unresolved.

### Mistake 7 — Treating Invalidly Signed Responses as Connection Errors

An unverifiable response is untrusted data. **Fix:** reject or consult another trusted source; never soft-fail.

### Mistake 8 — Skipping Freshness Checks

An old `GOOD` response may no longer reflect current status. **Fix:** inspect `thisUpdate`/`nextUpdate` and staleness policy.

### Mistake 9 — Using an Expired CRL

Absence of a serial in a stale CRL does not prove non-revocation. **Fix:** fetch a fresh CRL or apply unresolved policy.

### Mistake 10 — Using Serial Number Alone as a Cache Key

Serials are meaningful only within an issuer's scope. **Fix:** combine certificate and issuer identity.

### Mistake 11 — Falling Back After the First Source Already Returned `REVOKED`

Never use another source to override a valid `revoked` verdict. **Fix:** treat conflicts conservatively and investigate.

### Mistake 12 — Disabling Fallback Without Understanding Consequences

Failure of the preferred source leaves no backup. **Fix:** set `NO_FALLBACK` only when required by policy and tested.

### Mistake 13 — Enabling `ONLY_END_ENTITY` and Skipping Intermediates

Intermediate CAs can also be revoked. **Fix:** use only when policy scope explicitly allows it.

### Mistake 14 — Configuring the Checker After Adding to `PKIXParameters`

Parameters clone the checker on add; later edits to the original do not update the installed copy. **Fix:** configure completely before adding.

### Mistake 15 — Sharing One Checker Across Multiple Threads

`PKIXRevocationChecker` is not thread-safe. **Fix:** create instances per validation context or synchronize properly.

### Mistake 16 — Thinking `setRevocationEnabled(false)` Disables an Attached Custom Checker

Custom checkers run regardless of the `RevocationEnabled` flag. **Fix:** understand the distinction between default mechanisms and explicit checkers.

### Mistake 17 — Thinking `ocsp.enable=true` Automatically Enables Full Revocation

OCSP settings take effect only when revocation checking is also enabled on the right provider path. **Fix:** verify both settings.

### Mistake 18 — Mixing Explicit Checkers with Provider Defaults Without Testing

Can produce unexpected behavior or unintended configurations. **Fix:** establish one clear validation path, read provider docs, and integration-test.

### Mistake 19 — Omitting Read Timeouts

A responder can stall a connection after TCP connect completes. **Fix:** configure separate connect and read timeouts where supported by the provider.

### Mistake 20 — Setting Timeout to Zero to Avoid Errors

In Oracle JDK, zero means infinite timeout. **Fix:** pick finite bounds aligned with SLAs.

### Mistake 21 — Retrying Infinitely During a CA Outage

Exhausts threads and adds load to responders. **Fix:** bounded retries, backoff/jitter, and fallback.

### Mistake 22 — Treating an Open Circuit Breaker as `GOOD`

A circuit breaker reflects connectivity only. **Fix:** still enforce status policy for `UNAVAILABLE`.

### Mistake 23 — Caching `GOOD` Forever

A certificate can be revoked after a response was cached. **Fix:** honor freshness and `nextUpdate`.

### Mistake 24 — Failing to Monitor Soft-Fail

Systems may silently accept certificates without operator awareness. **Fix:** metrics, rate-limited logs, and alerts for all soft-fails.

### Mistake 25 — Skipping Path Checks When Status Is `GOOD`

Revocation `GOOD` does not guarantee valid hostname, chain, expiration, or algorithms. **Fix:** run full PKIX/TLS validation.

### Mistake 26 — Using a Trust-All `TrustManager` to Work Around Outages

Drops all trust validation. **Fix:** preserve proper trust managers and handle revocation policy at the proper layer.

### Mistake 27 — Using CRL/OCSP Status Instead of Hostname Verification

An unrevoked certificate can still belong to a different hostname. **Fix:** verify endpoint identity separately.

### Mistake 28 — Ignoring Clock Drift

Skewed clocks can treat fresh responses as stale or vice versa. **Fix:** synchronize time and test clock skew.

### Mistake 29 — Testing Only Successful OCSP Lookups

Misses outage/unknown/invalid/stale scenarios. **Fix:** test every outcome and fallback path.

### Mistake 30 — Ignoring JDK Update Levels

Certain TLS/OCSP features depend on JDK update level. **Fix:** record runtime versions and test exact deployment builds.

## 17. Production Policy Design Checklist

| Question | What to Define |
| --- | --- |
| Which provider validates certificate paths? | Active PKIX implementation |
| Is revocation checking enabled? | Flags and configuration path used |
| Explicit `PKIXRevocationChecker` or provider default? | Avoid mixing behaviors |
| Is OCSP or CRL preferred? | `PREFER_CRLS`/provider default |
| Is fallback enabled? | `NO_FALLBACK` and policy |
| Which errors permit soft-fail? | Only specifically approved conditions |
| Is `REVOKED` always rejected? | Invariant rule |
| How is `UNKNOWN` handled? | Try another source or reject |
| Are `INVALID` responses rejected? | Signature/identity/freshness |
| Are CRL/OCSP responses fresh? | `thisUpdate`/`nextUpdate` |
| Are connect and read timeouts set? | Finite SLAs |
| Are retries bounded with backoff? | Prevent retry storms |
| Does cache key include issuer identity? | Never key by serial alone |
| Does `GOOD` cache have TTL/freshness? | Never cache indefinitely |
| Are soft-fail alerts configured? | Availability never hides security |
| Are provider/endpoint/status logged? | Debugging and auditing |
| Is the checker ever shared across threads? | Never share mutable instances |
| Is TLS hostname verified separately? | Never replaced by revocation |
| Are real outages tested? | DNS/connect/read/proxy |
| Are invalid/stale responses tested? | Never soft-fail improperly |
| Are revoked certificates tested? | Always rejected |
| Are intermediate CAs tested? | Full-chain scope |
| Are JDK updates/runtimes tested? | Provider-specific behavior |
| Is there an owner for fail-open decisions? | Explicit risk acceptance |

## 18. Self-Check Questions

**Question 1.** Does an unreachable OCSP responder prove a certificate is unrevoked?

**Answer:** No. That is `NETWORK_UNAVAILABLE`, not `GOOD`.

**Question 2.** What is a CRL?

**Answer:** A digitally signed list of revoked certificates issued by a CA/CRL issuer, containing timestamps and scope metadata.

**Question 3.** What are the primary OCSP statuses?

**Answer:** `GOOD`, `REVOKED`, and `UNKNOWN`.

**Question 4.** Does `UNKNOWN` mean a network timeout?

**Answer:** No. `UNKNOWN` means the responder replied without determining status; a timeout is a retrieval error.

**Question 5.** Does `GOOD` replace full PKIX validation?

**Answer:** No. Trust chains, signatures, dates, hostnames, usage, and other policies must still be verified.

**Question 6.** What does hard-fail mean?

**Answer:** Rejecting the certificate if revocation status cannot be determined per policy.

**Question 7.** What does soft-fail mean?

**Answer:** Allowing the check to succeed under specified status-retrieval errors, not ignoring all certificate errors.

**Question 8.** Does Java `SOFT_FAIL` ignore `REVOKED`?

**Answer:** No. `REVOKED` must still be rejected.

**Question 9.** Which errors does Java `SOFT_FAIL` cover?

**Answer:** Network errors retrieving CRL/OCSP and certain OCSP responder errors such as `internalError`/`tryLater` per the API contract.

**Question 10.** With fallback enabled, can `SOFT_FAIL` pass if only OCSP fails?

**Answer:** Not per the `Option` contract: the check may succeed only when both OCSP and CRL fail for permitted reasons.

**Question 11.** What does `PREFER_CRLS` do?

**Answer:** Changes preference order to try CRLs first in `PKIXRevocationChecker`.

**Question 12.** What does `NO_FALLBACK` do?

**Answer:** Disables fallback between revocation sources.

**Question 13.** What risk does `ONLY_END_ENTITY` carry?

**Answer:** It skips revocation checking on intermediate CAs; use only when policy permits.

**Question 14.** Why configure the checker before adding to `PKIXParameters`?

**Answer:** Because the checker is cloned on add; mutating the original afterward does not update the added copy.

**Question 15.** Should a mutable `PKIXRevocationChecker` be shared across threads?

**Answer:** No. The API does not guarantee thread safety.

**Question 16.** Does `setRevocationEnabled(false)` disable an added custom checker?

**Answer:** No. An explicit checker runs regardless of the `RevocationEnabled` flag.

**Question 17.** Why should stale responses not be treated as `GOOD`?

**Answer:** The data no longer proves current status under the freshness policy.

**Question 18.** Why must cache keys include the issuer?

**Answer:** Serial numbers are meaningful only within an issuer's scope; different issuers can share serial numbers.

**Question 19.** Why is timeout zero dangerous in Oracle JDK properties?

**Answer:** It signifies unlimited time, risking indefinitely blocked threads when a responder hangs.

**Question 20.** Does OCSP stapling allow clients to skip verifying response signatures?

**Answer:** No. Clients must still verify the response and freshness.

**Question 21.** Which Java 8 release introduced client-driven OCSP for TLS per Oracle documentation?

**Answer:** JDK 8u261 and later; do not assume every Java 8 update shares the same feature set.

**Question 22.** When should `UNKNOWN` be accepted?

**Answer:** Never automatically. Try another source; if unresolved, decide per risk policy without treating `UNKNOWN` as `GOOD`.

**Question 23.** What if one valid source reports `REVOKED` while another source is unreachable?

**Answer:** Reject the certificate and investigate; never use retrieval failures to override `revoked` evidence.

**Question 24.** Does the Java demo in Section 15 actually send an OCSP request?

**Answer:** No. It verifies checker APIs and simulates policy decisions; separate integration tests with a test CA/responder are required.

## 19. Summary

- **An unreachable revocation source does not mean a certificate is `GOOD` or `REVOKED`.** It is a status-retrieval failure and must be classified separately.
- **CRLs** are signed, timestamped, scoped lists of revoked certificates; **OCSP** returns per-certificate statuses (`GOOD`/`REVOKED`/`UNKNOWN`).
- **`UNKNOWN`, `INVALID_RESPONSE`, `STALE_DATA`, and `NETWORK_UNAVAILABLE` are distinct.** Never lump all of them into "network errors" for soft-fail.
- **Hard-fail** rejects when status cannot be determined; **soft-fail** allows only specific transient retrieval errors per policy and Java API.
- **Java 8 `PKIXRevocationChecker`** provides `SOFT_FAIL`, `PREFER_CRLS`, `NO_FALLBACK`, and `ONLY_END_ENTITY`. `SOFT_FAIL` never ignores `revoked` or other PKIX errors.
- When fallback is enabled, the Java API stipulates `SOFT_FAIL` can pass only after both OCSP and CRL fail for permitted reasons.
- **Timeouts, retries, freshness, caching, clocks, and telemetry** are part of operational policy, not minor code details.
- **Never use trust-all** or catch-all exceptions to handle OCSP outages; keep certificate chain validation and hostname verification intact.
- **Oracle provider defaults differ from an explicit `PKIXRevocationChecker`**; verify the active JDK/provider and configuration.
- **The Java 8 program compiled and ran** to verify the checker API and simulate hard/soft-fail decisions. Integration tests against real/test CA/OCSP/CRL infrastructure are still needed in deployed systems.

### Official References

- [Oracle Java SE 8 — `PKIXRevocationChecker.Option`](https://docs.oracle.com/javase/8/docs/api/java/security/cert/PKIXRevocationChecker.Option.html)
- [Oracle Java SE 8 — `PKIXRevocationChecker`](https://docs.oracle.com/javase/8/docs/api/java/security/cert/PKIXRevocationChecker.html)
- [Oracle Java SE 8 — `PKIXParameters`](https://docs.oracle.com/javase/8/docs/api/java/security/cert/PKIXParameters.html)
- [Oracle Java SE 8 — PKI Programmer's Guide](https://docs.oracle.com/javase/8/docs/technotes/guides/security/certpath/CertPathProgGuide.html)
- [Oracle JDK 26 — `PKIXRevocationChecker`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/cert/PKIXRevocationChecker.html)
- [Oracle JDK 26 — Java PKI Programmer's Guide](https://docs.oracle.com/en/java/javase/26/security/java-pki-programmers-guide.html)
- [Oracle Java 8u261+ — Client-Driven OCSP and OCSP Stapling](https://docs.oracle.com/javase/8/docs/technotes/guides/security/jsse/ocsp.html)
- [RFC 5280 — Internet X.509 PKI Certificate and CRL Profile](https://www.rfc-editor.org/rfc/rfc5280.html)
- [RFC 6960 — X.509 Online Certificate Status Protocol](https://www.rfc-editor.org/rfc/rfc6960.html)
- [RFC 5019 — Lightweight OCSP Profile for High-Volume Environments](https://www.rfc-editor.org/rfc/rfc5019.html)
