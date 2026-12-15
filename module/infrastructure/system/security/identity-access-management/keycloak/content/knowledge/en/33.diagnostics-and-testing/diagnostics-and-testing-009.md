# SAML invalid signature, metadata, audience, or timing errors

## 1. Objectives and approach

A SAML transaction can fail even after the user authenticated successfully at the identity provider. The application may report an invalid signature, an assertion not intended for it, an expired response, or no matching login request.

These errors occur at distinct validation layers. Rotating keys does not fix a wrong audience; increasing clock skew does not fix stale metadata; disabling signature verification merely hides the error by breaking the trust relationship.

This lesson helps learners:

- Determine whether Keycloak is acting as the Identity Provider or ingesting SAML from an external IdP.
- Distinguish Response signatures, Assertion signatures, encryption, and binding-specific signatures.
- Compare metadata, entity IDs, endpoints, and trusted keys.
- Verify audience, recipient, destination, and request/response correlation.
- Analyze validity windows, clocks, and replay prevention.
- Build valid test cases and cases that must be rejected.

The content uses general SAML models and IAM configurations, independent of programming language or application framework.

## 2. Identifying the issuer and the verifier

In SAML, the Identity Provider (IdP) authenticates the user and issues authentication assertions; the Service Provider (SP) consumes that evidence to create an application session.

Keycloak can participate in different roles:

| Situation | Keycloak role | Party whose evidence/checks to inspect |
|---|---|---|
| App uses a SAML client in Keycloak | IdP | App SP validating response/assertion issued by Keycloak |
| Keycloak federates an external SAML IdP | SP in broker transaction | Keycloak validating external IdP response/assertion |
| SP signs AuthnRequest sent to Keycloak | IdP receiving signed request | Keycloak validating request signature per config |
| Keycloak sends signed AuthnRequest to external IdP | SP issuing request | External IdP validating Keycloak's request signature |

Before editing, explicitly record: **what object was rejected, who issued it, and who is validating it?**

A "signature invalid" message in an application is not automatically a Keycloak broker bug. Conversely, if Keycloak rejects an assertion from an external IdP, rotating the key the app SP uses to trust Keycloak may be irrelevant.

## 3. SAML flow and checkpoints

```mermaid
sequenceDiagram
    participant B as Browser
    participant S as Service Provider
    participant I as Identity Provider
    B->>S: Access protected resource
    S-->>B: AuthnRequest and transaction state
    B->>I: Send AuthnRequest per binding
    I->>I: Validate request and authenticate user
    I-->>B: SAMLResponse containing Assertion
    B->>S: Post response to ACS
    S->>S: Validate structure, trust, signature, and conditions
    S->>S: Validate request correlation and replay protection
    S-->>B: Establish application session or reject
```

ACS is the Assertion Consumer Service, the SP endpoint receiving authentication responses. The IdP SSO endpoint and SP ACS serve distinct roles.

A SAMLResponse carrying a protocol success status does not guarantee SP acceptance. The SP must still verify cryptography and all required conditions before trusting information inside the assertion.

## 4. Collecting diagnostic data safely

A SAML response typically contains user identity details and attributes. Base64 is a data encoding, not security encryption. Never paste real responses into public decoding websites.

Collect within strict bounds:

- Keycloak version and distribution.
- Relevant realm, client, or Identity Provider alias.
- Expected Entity IDs of the IdP and SP.
- Binding used in each direction.
- Actual SSO endpoint, ACS, and public URLs.
- Transaction or request IDs handled per data policy.
- First error from the validating party, timestamp, and handling instance.
- Trusted metadata and its most recent update timestamp.
- Expected key/certificate fingerprints, never private keys.
- Recent changes to keys, proxies, hostnames, time sync, or versions.

Browser network tools help trace form POSTs or redirects. HAR files and logs can contain assertions, cookies, RelayState, and personal attributes; share only sanitized copies within authorized scope.

To verify signatures, preserve the raw payload and use the chosen SAML library/tool. Pretty-printed XML edited for readability should only be used for inspection, not in place of the original payload for signature checks.

## 5. Metadata as the federation contract

Metadata describes identifiers, roles, endpoints, bindings, and keys used by both parties to establish trust. Having a syntactically valid XML metadata file does not prove its contents are accurate or trustworthy.

Elements to compare:

| Information | What to check |
|---|---|
| `entityID` | Matches the IdP/SP entity per contract? |
| IdP/SP role | Does metadata describe the exact role being configured? |
| Endpoints | Are host, scheme, port, path, and environment accurate? |
| Bindings | Do both sides support the chosen bindings? |
| ACS and endpoint selection | Using right address, index, or default per configuration? |
| Signing keys | Contains keys authorized to verify active signatures? |
| Encryption keys | Right key intended for the decrypting recipient? |
| Metadata expiration or refresh policy | Is metadata still current and refreshed per policy? |

### 5.1. Entity ID is not a display name

Entity ID is a protocol identifier. It may look like a URL, yet must not be guessed from application names, homepage URLs, or realm names.

When Keycloak acts as IdP for a SAML client, the Client ID typically needs to match the entity ID used by the SP per federation config. When Keycloak acts as SP in a broker, take the SP entity ID and endpoints from that integration's configuration/metadata.

Do not assume a SAML entity ID always equals an OIDC issuer or a specific login endpoint. Use the exact value published and trusted by both parties for the SAML integration.

### 5.2. Metadata must come from a trusted source

Do not fetch metadata from an untrusted request-supplied URL and immediately trust keys inside it. Metadata import or refresh workflows must authenticate the source via a chosen mechanism, such as a protected admin channel or signed metadata verified with a trusted key.

If importing metadata only snapshots configuration at a point in time, metadata changes at the publisher will not automatically update the consumer. Know whether the deployment uses static imports or automated refresh, with what schedule and failure policy.

Multi-entity metadata files also require selecting the exact entity. Do not grab the first key in the file and assume it belongs to the partner under check.

## 6. Response signatures vs. Assertion signatures

A SAMLResponse can wrap one or more Assertions. Response and Assertion are distinct objects and can carry independent signatures.

| Signed object | Meaning to evaluate |
|---|---|
| Response | Protects the Response object per signature reference and rules |
| Assertion | Protects the specific signed Assertion |
| Both | Each signature must be processed per policy and library in use |

Both parties must agree on what needs signing and what the verifier requires. If the SP requires a signed Assertion while the IdP only signs the Response, the failure is not necessarily a wrong key; it may be a mismatched signing policy.

Conversely, "found a valid signature somewhere in the XML" is insufficient. The library must ensure the data the application consumes is the exact signed object verified, preventing reference confusion or signature-wrapping attacks.

Do not build custom XML Signature validators by scanning for a `Signature` tag and validating an arbitrary substring. Use a maintained SAML library, configure it securely, and restrict accepted message types.

### 6.1. Certificates inside messages do not establish trust

A message can carry key material inside `KeyInfo`. That can assist key selection, but does not mean any embedded certificate should be trusted.

The verifier must identify valid keys from trusted metadata or configured trust stores. Relying solely on a key supplied by the message itself without trust verification lets an unauthorized party self-sign its own messages.

### 6.2. Encryption and signing serve different goals

Assertion encryption restricts who can read the contents. Signatures authenticate origin and integrity under established trust.

Successful decryption does not replace signature verification and assertion condition checks. Encryption/decryption keys are also not automatically the signing/verification keys required by active config.

## 7. Bindings affect how signatures are verified

### 7.1. HTTP-POST

In common flows, SAMLResponse is Base64-encoded and sent via form POST to the ACS. Embedded XML signatures are processed per XML Signature and the relevant SAML profile.

Base64 decoding makes XML readable, not validated. Do not edit contents, re-serialize, and use the modified copy to claim the original signature was invalid.

XML Signature relies on specified transforms and canonicalization. Changes to content, namespaces, or XML processing can affect verification; formatting changes do not always behave identically. Use original bytes with tools implementing exact rules rather than eyeballing XML.

### 7.2. HTTP-Redirect

For messages signed under the HTTP-Redirect binding, the signature covers query parameters per binding rules, including SAML payload, `RelayState` if present, and `SigAlg` in specified order/encoding.

Example signed payload structure:

```text
SAMLRequest=...&RelayState=...&SigAlg=...
```

This is not a string you can arbitrarily decode and re-encode. If a proxy or middleware alters URL encoding, mutates `+`, spaces, percent signs, or parameter forwarding, the signature may no longer match.

Do not apply POST's XML signature verification logic to Redirect query signatures. First identify the binding and exact object being rejected.

## 8. Diagnosing signature errors in order

1. **Right message and issuer:** Did the response truly come from the IdP configured for this transaction?
2. **Right signed-object policy:** Does the verifier require a signed Response, signed Assertion, or other requirement?
3. **Right trusted key:** Does metadata/configuration include the issuer's active signing key?
4. **Right permitted algorithms:** Do signature and digest algorithms match both parties' policies?
5. **Right binding:** Verifying an XML Signature or a Redirect query signature?
6. **Data unmodified outside protocol:** Did a proxy, WAF, or middleware alter the message?
7. **Secure library and config:** Does it support the profile in use and is it up to date?

Do not re-enable weak algorithms just because one legacy system still uses them. If compatibility is needed, conduct an assessment and migration plan satisfying organizational policy.

### 8.1. Key rotation is a common cause

An IdP may switch to a new signing key while an SP still holds only the old certificate. Conversely, new metadata may be published while one SP's cache or one node has not refreshed.

A key rotation plan should ensure:

- Verifiers learn the new key before activation via supported mechanisms.
- Old keys remain valid long enough to process valid in-flight messages during the transition window.
- All participating nodes and partners have updated.
- Active keys can be identified without exposing private keys.
- Retiring old keys follows defined lifetimes and procedures.

SAML signing certificates and website TLS certificates serve different purposes. Replacing an HTTPS certificate does not automatically update SAML keys trusted by partners.

Certificate validity and chain validation also depend on the trust model and library. Do not confuse certificate expiration with assertion `NotOnOrAfter`, nor assume every SAML setup performs PKI validation identically to an HTTPS browser.

## 9. Audience, issuer, destination, and recipient

These fields all relate to intended recipients yet are not interchangeable.

| Field | Question checked |
|---|---|
| Issuer | Who issued this Response or Assertion? |
| AudienceRestriction | Which audiences are permitted to consume the Assertion? |
| Destination | To which endpoint was the Response sent per protocol context? |
| SubjectConfirmationData Recipient | Which endpoint is the recipient of subject confirmation proof? |
| `InResponseTo` | To which AuthnRequest does this Response or confirmation correspond? |

In typical SSO federations, expected audience is normally the SP entity ID, while recipient/destination normally relate to the ACS. Do not put the ACS into audience simply because it is the URL visible in the form POST.

Conceptual example:

```text
IdP entity ID:  https://idp.example.com/entity
SP entity ID:   https://portal.example.com/saml/entity
ACS:            https://portal.example.com/saml/acs

Expected issuer:    IdP entity ID
Expected audience:  SP entity ID
Expected recipient: ACS matching transaction
```

These are illustrative contract values, not claims that every system must use these paths.

If an assertion contains multiple `AudienceRestriction` elements, apply proper SAML semantics instead of treating all audiences as a single optional list. Libraries must enforce appropriate conditions; applications should not skip restrictions just because they spotted their own name somewhere.

### 9.1. Hostnames and reverse proxies

An SP behind a proxy may send an AuthnRequest with the public ACS while computing its expected recipient from an internal URL. Or Keycloak's metadata may be generated with an old hostname, causing issuer/endpoint contract mismatches.

Compare scheme, host, port, and prefix on both sides. Do not fix by disabling destination validation or allowing all ACS URLs. Fix how each side determines its public URL and configured allowed endpoints.

## 10. Multi-layered validity windows

Time fields must be interpreted in their exact contexts:

| Field | Meaning |
|---|---|
| `IssueInstant` | When the message or assertion was issued |
| Conditions `NotBefore` | Must not be used before this instant |
| Conditions `NotOnOrAfter` | No longer valid at or after this instant |
| SubjectConfirmationData `NotOnOrAfter` | Limit for the corresponding subject confirmation method |
| `SessionNotOnOrAfter` if present | Session limit described in relevant context |
| Request age and SP transaction state | Does the SP still accept responses for that request? |

An assertion can remain within Conditions while already exceeding SubjectConfirmationData limits. Never inspect just one timestamp and accept the entire message.

Example:

```text
Conditions:
  NotBefore     = 10:00:00Z
  NotOnOrAfter  = 10:05:00Z

SubjectConfirmationData:
  NotOnOrAfter  = 10:02:00Z

SP receives at 10:03:00Z
```

You cannot conclude "the assertion is valid until 10:05" is enough for the bearer confirmation under check. Each applicable condition must be met.

### 10.1. Clock skew

Inspect actual system clocks on the IdP, SP, and relevant nodes; verify synchronization against a trusted time source. SAML timestamps follow protocol rules, typically explicit UTC; never treat a UI-displayed timezone as proof of system clock accuracy.

Small clock skew tolerances can absorb acceptable drift between systems. This tolerance must be deliberate and tested, never used to mask clocks drifting by minutes or hours.

Increasing skew widens the evidence acceptance window, so consider replay protection and lifetimes together. Do not widen skew by hours just to accept a stale response.

### 10.2. Latency and user actions

Users may leave a login form open for a long time, return to an old tab, or resubmit a POST after reloading. A message issued for an old timestamp/transaction must not be arbitrarily reused.

Determine whether latency occurs before or after assertion issuance. Not all time spent entering a password falls inside the same assertion window, as issuance timing depends on the specific flow.

## 11. Transaction correlation and replay protection

In SP-initiated SSO, the SP must track AuthnRequest state and verify responses against `InResponseTo` and related conditions. If a request expired, was already consumed, or does not exist on the receiving node, a validly signed response can still be rejected.

Common causes:

- Callback reaches an SP node lacking the transaction state.
- Session/transaction store is not shared per cluster architecture.
- Session-binding cookie is omitted on a cross-site POST.
- User resubmits a form or revisits an old response.
- Transaction lifetime is too short for realistic requirements.

IdP-initiated SSO has different acceptance rules since there may be no prior AuthnRequest. Allow it only when explicitly designed and configured; never disable correlation checks across all transactions just to make one test pass.

SPs need replay protection for assertions/responses per the applicable profile. In multi-node setups, replay caches and transaction state must operate cluster-wide; a message must never be accepted a second time simply because the retry hit a different node.

## 12. Symptom-based diagnostic table

| Symptom | Priority investigation direction |
|---|---|
| Failure right after IdP key rotation | Metadata, trusted keys, caches, and consistency across nodes |
| Error requiring assertion to be signed | Response/Assertion signing policy on both sides |
| Only Redirect requests fail signature | Query encoding, signed params, proxy/WAF, and binding |
| Audience mismatch | SP entity ID, relevant Client ID, and realm/environment |
| Wrong destination or recipient | Public ACS, proxy headers, hostname, and prefix |
| Assertion "not yet valid" | Clocks, NotBefore, and skew |
| Assertion expired | Validity bounds, latency, and stale messages |
| Request not found | InResponseTo, cookies, transaction store, or unsolicited response |
| Intermittent failures per node | Inconsistent trust configs, clocks, caches, or cluster state |
| Decryption failure | Recipient's private key and encryption key used by issuer |

Do not diagnose every failure as "SAML misconfigured." Pinpointing the exact first rejected field or condition narrows both fixes and testing.

## 13. Controlled remediation workflow

1. Identify Keycloak's role and the exact rejected object.
2. Reproduce a fresh transaction using a test account.
3. Capture necessary raw data and data-minimized error details.
4. Compare metadata, entity ID, endpoints, and bindings.
5. Verify signing policy and trusted keys for the exact object.
6. Verify issuer, audience, destination, and recipient.
7. Verify timing, correlation, and replay controls.
8. Confirm all nodes share consistent appropriate configurations.
9. Fix one evidence-backed cause, then re-run a fresh flow.
10. Run both valid cases and cases that must be rejected before expanding rollout.

Do not replay a real assertion multiple times to prove login "is stable." Assertions may be restricted in conditions and use counts; subsequent failures may be proper behavior.

## 14. Post-fix test matrix

| Test case | Expected result |
|---|---|
| Message with right key, right audience, within validity | Accepted when remaining conditions pass |
| Message tampered in signed portion | Rejected |
| Message signed with untrusted key | Rejected even if mathematically valid signature |
| Missing signature on required object | Rejected |
| Audience belonging to another SP or tenant | Rejected |
| Recipient/destination outside valid endpoints | Rejected per profile and policy |
| Before NotBefore or at/after NotOnOrAfter | Handled per configured bounds and skew |
| InResponseTo not belonging to valid transaction | Rejected in flows requiring correlation |
| Resubmitting already used message | Blocked per replay protection policy |
| Key rotation during transition window | Allowed keys work properly and retired keys no longer trusted |
| Switching across nodes | Consistent trust, timing, and state |
| Cross-site POST in target browsers | Cookies/transactions handled properly without dropping correlation checks |

If using encrypted assertions, add tests with valid/invalid decryption keys. If using both POST and Redirect, test each supported binding separately.

## 15. Analysis exercise

A SAML application uses Keycloak as IdP. After migrating to a new domain and rotating keys, the application reports intermittent errors.

Collected data:

```text
Configured SP entity ID:
  https://portal.example.com/saml/entity

Audience in new assertion:
  https://portal-old.example.com/saml/entity

Active signing key at Keycloak:
  new generation key

Metadata on SP node A:
  contains new key

Metadata on SP node B:
  contains only old key

SP clocks:
  drift within permitted policy bounds
```

Explain:

1. Why updating the key on node B alone is insufficient for all logins to succeed?
2. Which side's entity ID contract must change, and per what migration decision?
3. Why is increasing clock skew irrelevant to the two observed mismatches?
4. How do you test both nodes without disabling signature verification?
5. What plan is needed to retire the old entity ID and old key after the transition window?

A sound resolution separates the two root causes: inconsistent key trust across nodes and an audience no longer matching the SP contract. Fix each cause per the migration plan, then verify fresh transactions cluster-wide with full checks enabled.

## 16. Key principle to remember

SAML is accepted only when the trusted origin, signed object, intended recipient, transaction correlation, and validity timing all align. A valid signature is a vital condition, yet does not cover all remaining conditions.

Source metadata from trusted channels, keep entity IDs and endpoints consistent, manage key rotation, synchronize clocks, and enforce replay protection cluster-wide. When errors occur, fix the violated condition instead of disabling checks en masse to force login through.
