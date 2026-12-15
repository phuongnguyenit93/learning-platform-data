# Troubleshooting Metadata, Signature, or Timing Errors

A SAML flow can halt before the user sees the login page, after they have authenticated successfully, or only on certain nodes of the system. The same generic message such as "invalid response" can stem from stale metadata, wrong signing keys, wrong bindings, clock skew, or inconsistent public endpoints.

An effective approach is pinpointing where failure occurs, gathering just-sufficient evidence, and checking each layer in order. Never change multiple settings at once or drop signature and timing validation just to get logins working again.

This lesson presents a diagnostic workflow for Keycloak in both the IdP role and the SP role when acting as an identity broker. The procedures and principles apply to SAML systems in general, regardless of application language or framework.

## 1. Identify the exact relationship and rejecting party

Before reading an error message, sketch the trust relationship being tested.

```text
Case A:
SP Application → Keycloak IdP → SP Application

Case B:
Keycloak SP/broker → External IdP → Keycloak SP/broker
```

A realm can participate in both relationships. Within it, the SAML client for an application and the external SAML identity provider are two separate configurations.

| Question | Why it matters |
|---|---|
| Who issued the rejected message? | Determines which signing key and metadata to inspect |
| Who is verifying the message? | Determines where trust, algorithms, and clock skew are configured |
| Did failure happen at request, response, or logout? | Different message types can use different endpoints and bindings |
| Is Keycloak IdP or SP in that step? | Avoids editing the wrong client or broker |
| Does it fail for all users or a small subset? | Separates global config errors from user-specific data or mappings |
| Does it fail on all nodes or intermittently? | Points to clocks, caches, keys, or inconsistent cluster config |

For example, Keycloak rejecting an `AuthnRequest` with an invalid signature usually means checking the SP's public key in the client configuration. If the application rejects a Response signed by Keycloak, check the IdP key trusted by the application. The two scenarios do not use the same key set merely because both involve Keycloak.

## 2. Isolate by point of failure

```mermaid
flowchart TD
    A[SAML integration fails] --> B{Where does it fail?}
    B -->|Cannot fetch or import metadata| C[Check network, TLS, XML, and right role]
    B -->|Cannot process login request| D[Check Issuer, binding, endpoint, and request signature]
    B -->|Authenticated yet no SP session| E[Check response, trust, conditions, and timing]
    B -->|Only intermittently or on some nodes| F[Check clocks, caches, keys, and proxies across cluster]
    C --> G[Change one verified root cause]
    D --> G
    E --> G
    F --> G
    G --> H[Test fresh flow and rejection cases]
```

Not every failure after the login page is a password or MFA error. The IdP may authenticate the user completely successfully, and then the SP rejects the response.

Similarly, metadata loading in a personal browser does not prove the Keycloak server can fetch it. Network paths, DNS, trusted CAs, or proxies of the two environments can differ.

## 3. Collect evidence without exposing credentials

A diagnostic record should include:

- Timestamp in UTC and display timezone if different.
- Relevant realm, client, or identity provider alias.
- Component versions and processing node.
- Failure stage, binding, and actual endpoint.
- Original error message plus correlation ID if provided by the system.
- Entity ID, public key fingerprint, and metadata update timestamp.
- Request ID, Response ID, or Assertion ID needed for correlation, within protected bounds.
- Timestamps inside test messages.

Never place into tickets or public channels:

- Passwords, private keys, or administrative credentials.
- Full session cookies or tokens.
- Real, still-valid SAML Responses without appropriate protections.
- Personal data beyond diagnostic necessity.

SAML Responses can contain identity details and participate in creating sessions during their validity window. Unapproved public decoding tools are not an appropriate place to upload real messages.

If log verbosity must be raised, limit scope and duration, protect access permissions, and check whether logs capture sensitive data. Afterwards, return log levels to normal operational policy.

### 3.1. Keep raw originals separate from redacted copies

Masking names, altering timestamps, or reformatting XML can alter the signed portion. Edited copies are suitable for discussing structure, not for concluding whether the original signature is valid.

If signature verification is needed, use the original stored in an access-controlled location per organizational data procedures. Shared copies should note which parts were replaced.

## 4. Check metadata across five layers

### 4.1. Network and TLS layer

First confirm the server consuming metadata can reach the published URL:

- Does DNS resolve accurately?
- Is the endpoint reachable from the environment actually running Keycloak or the SP?
- Are firewalls, egress proxies, or network policies blocking it?
- Is the TLS certificate chain trusted?
- Does the endpoint hostname match the certificate?
- Does it redirect to another hostname or a login page?

Example check using a command-line tool in an environment with `curl`:

```sh
curl --fail --show-error --silent --max-time 15 \
  'https://sso.example.org/realms/workforce/protocol/saml/descriptor'
```

The illustrative command does not disable TLS verification. Never add flags skipping certificate checks to turn a trust failure into a false success.

Inspect the actual response body. HTTP success whose body is an HTML login page, proxy notice, or branded error page is still not valid SAML metadata.

### 4.2. XML and metadata structure layer

Check whether the document is well-formed SAML metadata XML. The root may be an `EntityDescriptor` or an `EntitiesDescriptor` collection depending on document type.

Common errors:

- Pasting an incomplete XML snippet.
- Wrong namespaces.
- Using SP metadata where IdP metadata is required.
- Importing a metadata bundle yet selecting the wrong entity inside.
- Document corrupted with proxy-injected HTML or truncated contents.
- Tool lacking support for an element or document variant provided by the partner.

XML parsers must be configured securely, including external entity handling and product resource limits. Never enable unsafe XML expansion features just to get past an import error.

### 4.3. Identifier and endpoint layer

Cross-check at least:

| Metadata field | What to confirm |
|---|---|
| `EntityDescriptor/@entityID` | Right partner and right environment |
| `IDPSSODescriptor` or `SPSSODescriptor` | Right role in the relationship |
| `SingleSignOnService` | Right SSO endpoint and binding |
| `AssertionConsumerService` | Right ACS, binding, and endpoint selection |
| `SingleLogoutService`, if used | Right logout endpoint and dedicated binding |
| `KeyDescriptor` | Key serving the right purpose per metadata and policy |

Never use the metadata URL as Entity ID or ACS merely because they share a hostname.

Also inspect scheme, context path, and trailing slashes. If metadata advertises internal addresses while partners use public addresses, fix hostname or proxy configuration per platform instead of relaxing message checks.

### 4.4. Key and trust-anchor layer

Metadata can contain public certificates for SAML signature verification. Know how that document itself is trusted.

A certificate appearing inside unverified metadata does not automatically become a trusted key. If metadata is signed, the metadata-signing verification key must also be established through an appropriate trust anchor.

Cross-check fingerprints or public keys with the partner over an authenticated channel when required by process. Never choose to trust a new key merely because logins are failing after a key change.

### 4.5. Metadata validity and cache layer

Metadata can carry attributes like `validUntil` or `cacheDuration`. These relate to metadata validity or caching, not user assertion lifetimes.

Check whether the integration uses:

- A one-time imported file.
- A saved configuration copy from a previous import.
- A URL refreshed via a version-supported mechanism.
- Or a manual update workflow.

Never assume every product automatically re-fetches metadata and keys after the source URL changes contents. New metadata on the server and the key the receiver is actively using may not match yet.

## 5. Distinguishing errors containing "certificate" or "signature"

| Issue type | Involved component | Example causes |
|---|---|---|
| HTTPS certificate error | TLS channel to endpoint | Untrusted CA, hostname mismatch, expired certificate |
| Metadata signature error | Partner description document | Missing right trusted key or altered document |
| AuthnRequest signature error | Message sent from SP to IdP | Wrong SP key, wrong binding, or altered signature |
| Response/Assertion signature error | Result sent from IdP to SP | SP still trusts old key, wrong element signed, or modified payload |
| Assertion decryption error | Data encrypted for receiver | Wrong decryption private key or incompatible algorithm |

TLS certificates and SAML signing certificates play different roles. A SAML signing key configured directly as trusted or taken from trusted metadata does not necessarily use the same trust-chain mechanism as HTTPS browsers.

Similarly, signing keys and encryption keys can differ. If a message cannot be decrypted, updating the signature verification key will unlikely solve the root cause.

Policies on SAML certificate expiration also depend on product and settings. Do not assume every library behaves like a browser, nor use that as an excuse to skip certificate lifecycle management. Check actual behavior and rotate keys per plan.

## 6. Diagnosing signatures by binding

### 6.1. HTTP-Redirect

With the Redirect binding, query signatures are checked over the parameter string prescribed by the binding. Components such as `SAMLRequest`, `RelayState` if present, and `SigAlg` must be handled with exact representation and order.

Typical causes:

- Proxy alters query encoding.
- Intermediary tool decodes and rebuilds the URL differently.
- A parameter is dropped or truncated.
- SP signs with a key different from the one Keycloak trusts.
- Algorithm is outside permitted policy.
- System checks it like an XML Signature instead of a binding query signature.

Successfully decoding the XML does not prove the query signature is valid. Two URLs can yield identical-looking XML yet produce different byte strings for signature verification.

### 6.2. HTTP-POST

In standard POST binding, check XML signatures according to the message configuration.

Key questions:

1. Does policy require signing `Response`, `Assertion`, or another element?
2. Is the signed element the exact one the application uses to authenticate?
3. Does the signature reference point to the right ID?
4. Does the verification key match the right partner and rotation phase?
5. Are signing, digest, and canonicalization algorithms supported by both parties?
6. Was XML modified, given extra namespaces, or altered in transit?

Never use edited or reformatted XML to reproduce a signature without understanding the impact. XML canonicalization has strict rules; not every change made "just for readability" is harmless.

If detailed errors mention digest or signature verification, use them to narrow scope. Still, do not infer a single cause solely from a generic message; verify against raw data, keys, and settings.

### 6.3. Do not trust self-declared keys inside messages

A `KeyInfo` element can aid key selection or provide hints, yet must never turn every key present inside a message into a trust anchor.

The receiver must verify against the partner's trusted key per configuration or appropriate metadata model. Otherwise, a sender can sign with its own key and attach that key.

## 7. Checking after a key rollover

Signature errors starting right after a rollover usually require reconciling three states:

```text
Key the issuer is genuinely signing with right now
        ↕
Key published by current metadata
        ↕
Key the receiver is genuinely using to verify right now
```

These three states can diverge due to caches or unsynchronized updates.

A verification workflow includes:

1. Identify the fingerprint or public key of a freshly signed test message.
2. Read fresh metadata from a trusted source.
3. Inspect the receiver's actual configuration and caches.
4. Confirm whether other nodes share the same state.
5. Check the planned overlap window of old and new keys.
6. Test one fresh login and one old test message to evaluate the defined policy.

With Keycloak as IdP, check realm key settings and the key SAML is actually using. Do not infer purely from a key name in the UI.

With Keycloak as broker SP, check how the external IdP verification key was imported or refreshed. Rotating a key at the IdP does not by itself prove the broker knows the new key.

If the old key was compromised, never restore trust in that key just to get logins working again. This is a key incident requiring revocation and trust updates per corresponding procedures.

## 8. Checking timing errors across distinct timestamps

A message can carry multiple timestamps:

| Field | How to read it |
|---|---|
| `IssueInstant` | Time the corresponding message was issued |
| Conditions `NotBefore` | Assertion may not be used before this instant per that condition |
| Conditions `NotOnOrAfter` | From this instant onward the assertion is no longer valid per that condition |
| SubjectConfirmationData `NotOnOrAfter` | Expiration of the corresponding confirmation |
| `AuthnInstant` | Time of the described authentication event |
| `SessionNotOnOrAfter` | Limit related to the described session when applicable |

Never use a future `SessionNotOnOrAfter` to accept an expired bearer confirmation.

Without tolerance, a `Conditions` interval means:

```text
NotBefore <= current time < NotOnOrAfter
```

At exact `NotOnOrAfter`, that interval has ended.

### 8.1. Record enough data to recalculate

A redacted diagnostic record might look like:

```text
Verifying node:                   kc-node-02
Receipt time at node, UTC:        2026-11-30T06:05:40Z
Conditions NotBefore:             2026-11-30T06:00:00Z
Conditions NotOnOrAfter:          2026-11-30T06:05:00Z
Confirmation NotOnOrAfter:        2026-11-30T06:05:00Z
Configured clock skew:            30 seconds
```

Under typical tolerance models, this message still falls outside the expiration window extended by 30 seconds. Verify clocks and latency rather than assuming having clock skew guarantees the response will be accepted.

Exact skew handling must be verified against the product and version in use.

### 8.2. Check clocks at both issuer and verifier

Confirm:

- Nodes run an appropriate time synchronization service.
- No single node drifts significantly from the rest.
- Whether logs display UTC or local time.
- Tools do not interpret `Z` as local time without conversion.
- Servers or VMs have no issues after pause, restore, or host migration.

Never adjust production clocks to "match" an assertion. Fix time synchronization sources and infrastructure procedures per design.

### 8.3. Check latency and reused messages

Messages can become stale because users lingered on intermediate pages, networks lagged, queues backed up, or tools replayed old responses.

Start a fresh login flow with test data. Never reuse an already processed `Response` to evaluate a timing setting you just adjusted.

If clock skew must be raised, base it on measured drift and approved limits. Large tolerance widens the acceptance window, not a substitute for accurate clocks.

## 9. Errors that look like signature or timing issues yet have other causes

### 9.1. Wrong Audience, Recipient, or Destination

An SP may bundle multiple validation failures into a single generic message. Also check:

```text
Issuer      ↔ Trusted IdP Entity ID
Audience    ↔ SP Entity ID
Recipient   ↔ Permitted ACS for confirmation
Destination ↔ Receiving endpoint per message
```

Changing hostnames, reverse proxies, or metadata can break these values even when signing keys and clocks are accurate.

### 9.2. Unable to correlate AuthnRequest

Mismatched `InResponseTo`, timed-out requests, or lost browser state can cause post-authentication errors.

Check pending requests, browser sessions, cookies, node routing, and correlation policies. Never fix this by accepting every response lacking a matching request by default.

### 9.3. Replay protection

A re-submitted response can be rejected even while still within its time window. That may be the intended behavior of replay protection.

Distinguish an error in a fresh flow from a tester re-submitting the same form or using an old capture. In clusters, verify replay protection and request state work accurately across nodes.

### 9.4. Wrong binding decoding

Redirect usually uses DEFLATE, Base64, and URL encoding. Standard POST carries Base64 XML in a form without Redirect's DEFLATE step.

If a diagnostic tool applies the wrong decoding chain, it may report corrupt data when the original message is valid. Transport decoding and signature verification are two separate stages.

## 10. Fix errors with one evidence-backed change

A troubleshooting cycle should follow:

```text
Specific hypothesis
  → evidence confirming or refuting
  → one appropriate configuration change
  → fresh login flow
  → verify both success and rejection
  → document outcome
```

Example:

```text
Hypothesis:
SP still uses old signing key after Keycloak rollover.

Evidence:
Test message is signed with new key; current metadata holds new key;
SP trusts only old key fingerprint.

Change:
Update trust per verified metadata and rollover plan.

Verification:
Valid new messages accepted;
messages signed with untrusted keys still rejected.
```

Avoid simultaneously changing ACS, changing binding, raising skew, and disabling signature checks when evidence points to a single key issue. Changing many variables destroys the ability to identify what fixed the root cause.

For changes impacting multiple SPs, coordinate owners and test a representative group before broad rollout.

## 11. Post-remediation verification suite

One successful login is necessary yet insufficient. Confirm the system still properly rejects invalid cases.

| Group | Checks to perform |
|---|---|
| Metadata | Right source, right Entity ID, right endpoints, right keys, clear update mechanism |
| Signature | Valid messages accepted; untrusted keys or invalid signatures rejected |
| Algorithms | Allowed algorithms work; out-of-policy algorithms rejected |
| Timing | In-window accepted; premature or expired beyond skew rejected |
| Endpoints | ACS, Recipient, and Destination match; out-of-scope targets blocked |
| Correlation | Response matches pending request per flow; wrong or used requests do not create unauthorized sessions |
| Cluster | Nodes share consistent trust, aligned time, and coordinated state |
| Operations | Logs expose no secrets; temporary debug levels reverted to policy |

When testing invalid conditions, use authorized environments and tools. Editing signed XML and seeing a rejection may only test a broken signature; it does not prove another constraint like Audience or timing was tested independently.

Never hand real private keys to troubleshooters just so they can "try re-signing." Test environments must have dedicated keys and accounts within permitted scope.

## 12. Recovery and incident closure rules

If a change misses its goal, roll back to a known, tested state. Rollback must cover related configs, metadata, or caches; reverting one UI field may not restore full state.

Rollback is appropriate only when the old state still meets security requirements. Never roll back to trusting a compromised key or opening an uncontrolled ACS.

Upon closure, document:

- Confirmed root cause and blast radius.
- Values or components changed.
- Post-fix verification evidence, including rejection of invalid messages.
- User and session impact, if any.
- Revocation of temporary privileges, cleanup of diagnostic data, and restoration of log levels.
- Monitoring adjustments needed for earlier detection next time.

Alerts can focus on metadata fetch failures, spikes in signature errors, per-node timing errors, or keys nearing lifecycle expiration. Never dump entire responses into monitoring systems just to have more data.

## 13. Quick symptom lookup table

| Symptom | First check | What not to do |
|---|---|---|
| Metadata URL opens yet import fails | Actual body, XML, role, and right EntityDescriptor | Assume HTTP 200 equals valid metadata |
| TLS error fetching metadata | CA, hostname, expiration, and network path from consumer host | Disable TLS verification |
| Signature error right after key change | Active signing key, current metadata, receiver trust or cache | Trust arbitrary keys self-supplied by messages |
| Redirect XML readable yet signature invalid | Raw query string, encoding, and proxies | Inspect only decoded XML payload |
| POST signature invalid after intermediary processing | Raw XML, signed portion, and payload mutations | Use edited XML to conclude original signature is invalid |
| Assertion not yet valid | `NotBefore`, UTC time across nodes, and skew | Arbitrarily extend lifetimes |
| Assertion expired | `NotOnOrAfter` of both Conditions and confirmation | Use `SessionNotOnOrAfter` to ignore assertion expiry |
| Intermittent errors behind load balancer | Nodes, clocks, trust, caches, and correlation | Assume shared config makes all nodes identical |
| Fails only when re-submitting response | Replay and already-consumed requests | Disable replay protection |

## 14. Investigation exercise

After Keycloak rotates its SAML signing key, an SP begins reporting "invalid response." Metadata at the public URL already shows the new key. The SP operator says they imported metadata six months ago. Meanwhile, logs show only one SP node reporting "assertion expired"; that node's clock is 95 seconds ahead of the organization's time source.

Build a remediation plan covering:

1. Separating at least two independent hypotheses instead of merging them into one generic error.
2. Stating the evidence needed to confirm which key the SP is actually using.
3. Explaining why updated metadata at the URL does not prove the SP updated trust.
4. Stating how to check timing without arbitrarily raising skew.
5. Identifying tests that must run across all nodes after the fix.
6. Describing how to prove invalid signatures and expired assertions are still rejected.
7. Listing what data must stay out of tickets and how to close out temporary debug logging.

A sound process pinpoints root causes with evidence and keeps all security constraints intact throughout remediation. The goal is restoring a correct, observable SAML flow—not merely making an error message disappear.