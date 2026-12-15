# Federation Assertion Test

## 1. What Does Federation Assertion Testing Prove?

A **federation assertion test** checks that an application accepts identity evidence only from a trusted source, intended for the right recipient, within the right flow, and while usage conditions remain valid.

In federation, the application does not perform every authentication step directly. It relies on another system to receive subject information and authentication events. Therefore, the receiving boundary must verify both the message and the context in which the message is used.

An assertion with a valid signature might still be intended for a different application, be expired, belong to another request, or carry attributes that must not map to local privileges.

The test goal is to prove that entire boundary. A single "SSO login succeeded" case only confirms the happy path works; it does not prove the application rejects messages with the wrong recipient, wrong context, or replayed evidence.

"Assertion" in this lesson refers to identity evidence within a federation flow. Different formats and profiles have distinct rules; never mechanically apply the same field set across every protocol.

## 2. Distinguishing SAML Assertions from OIDC Authentication Evidence

In SAML, an assertion holds statements attested by the issuer along with related conditions and profile protections. In OIDC, an ID token carries authentication event and subject info for the client; the flow also involves requests, responses, code exchanges, and transaction state.

Both integration styles share related goals but differ in format and verification procedures.

| Aspect | SAML in Applicable Context | OIDC in Applicable Context |
|---|---|---|
| Issuing source | Issuer and IdP trust configuration | Issuer and OpenID Provider trust configuration |
| Subject | Subject and identifiers per contract | Subject alongside issuer context |
| Recipient and usage scope | Audience, recipient, destination, or profile-related conditions | ID token audience, related client, and flow constraints |
| Timing | Assertion and subject confirmation time conditions if present | Lifetime and required time claims per flow or profile |
| Transaction binding | Request ID, InResponseTo, and state per applicable flow | State, nonce, and corresponding flow constraints |
| Message protection | Signatures and encryption if required by profile or contract | ID token validation and protections for corresponding flow steps |

Do not accept an access token in place of an ID token where client authentication evidence is required simply because it is also a JWT. Likewise, an ID token is not automatically an access token for business APIs.

State, nonce, and request-binding mechanisms do not replace signatures or issuer trust. They address distinct parts of the authentication contract.

## 3. Writing the Acceptance Contract Before Building Tests

Test expectations must derive from a defined contract, including:

- Protocols, flows, bindings, or profiles supported by the application.
- Allowed issuers and tenants permitted to connect to the corresponding client or service provider.
- Key sources, metadata, algorithms, and accepted message-protection conditions.
- Configured recipients, callbacks, or target endpoints.
- Timing rules, clock skew, and authentication freshness when needed.
- How requests, browser transactions, and responses are correlated.
- How replay detection or duplicate callbacks are handled per contract.
- Required claims, claim semantics, and account-linking rules.
- Failure behavior when a required dependency or configuration is unavailable.

For instance, a system supporting only service-provider-initiated SAML flows has different request-binding rules from a configuration allowed to accept certain IdP-initiated responses. Do not write tests requiring every case to share the same InResponseTo expectation while ignoring actually supported flows.

Conversely, if a path may only accept responses for initiated requests, never open unrequested response acceptance simply to let a login fixture succeed.

The contract must also distinguish identity evidence from local authorization. An IdP trusted to verify employees is not automatically trusted to grant application admin roles through any claim it sends.

## 4. Building a Controllable Environment and Fixtures

Use a test IdP or test message emitter, test keys, and synthetic accounts in an authorized environment. Never use production credentials or profiles to evaluate acceptance conditions.

A fixture set should include:

| Component | Purpose |
|---|---|
| Trusted Issuer-A for the app | Generate valid messages and properly signed variants to isolate single conditions |
| Untrusted Issuer-B | Test issuer trust boundary |
| Second client or service provider | Generate validly signed evidence intended for a different recipient |
| Current key, upcoming rotation key, and untrusted key | Test config updates and trust scope |
| Two subjects with easily confused identifiers or emails | Test source- and context-aware account linking |
| Controllable clock and transaction state | Test timing, correlation, and replay deterministically |

The test harness must explicitly track which actor, issuer, client, tenant, and request are active. Never let a lingering admin session in the HTTP client distort login outcomes.

For browser tests, isolate cookies, state, and sessions per case. For callback tests, know whether the case passed through real transaction initiation or is only testing a lower-level component.

## 5. Positive Controls and the Single-Condition Variation Principle

Before running invalid variants, establish a baseline traversing the real flow and creating the expected local identity.

Positive controls should verify:

- Right issuer and subject link to the right local account.
- Mapped attributes carry expected values and sources.
- Session is created in the flow's expected state.
- Local privileges do not exceed approved mappings.
- Transaction trace suffices to distinguish the test case from other runs.

When testing a wrong audience, do not merely flip audience bytes inside a signed message and conclude the system checks audience well. Breaking the signature can cause rejection before audience checks ever run.

To isolate that condition, have the test emitter mint a new message validly signed under established trust, but with an audience not belonging to the app. Remaining conditions must still satisfy the contract for the case to be meaningful.

Similarly, replay tests must begin with a message validly accepted the first time. If it always fails due to a bad signature, the test has not proven replay detection works.

## 6. Testing Issuer, Signatures, and Data Actually Consumed

### 6.1. Issuer Trust

Include cases for trusted sources, unregistered sources, valid sources disallowed for the current client, and source configs with lookalike names.

Never let a self-declared issuer or an untrusted embedded key establish new trust. If a message includes hints for locating keys, use them only within configured and governed mechanisms and scope.

An issuer may be read to look up an allowed configuration entry, but must never grant privileges before required verifications finish.

### 6.2. Signatures and Algorithms

Cases can include invalid signatures, modified data, missing required protection, untrusted keys, or algorithms outside the allowed set.

In SAML, do not assume every deployment signs both Response and Assertion identically. Tests must follow the specific profile and contract, and prove the data the application actually consumes sits inside the properly protected element.

A dangerous bug occurs when a library validates one valid element while application code extracts identity from another unprotected element. The test suite must verify consistency between **verified content** and **content used to construct the principal**.

Synthetic XML messages with ambiguous structure, duplicate element IDs, or disallowed extra elements can verify parser and library behavior within profile scope. Never write custom element selectors to replace properly designed protocol verification.

Parsers must also be safely configured regarding unnecessary XML features. Verification cases must remain isolated without triggering network access or resource fetches outside the authorized test environment.

### 6.3. Encryption Does Not Replace Source Authentication

If the contract mandates encrypted assertions, tests must verify unencrypted or undecryptable variants are rejected per defined rules. If encryption is not required by the active profile, do not mark missing encryption as a bug across all cases.

A successfully decrypted message does not prove a valid issuer. Signature, issuer, and context conditions must still be evaluated per contract.

## 7. Testing Recipient, Destination, and Time Conditions

### 7.1. Right Recipient

A message intended for another application must be handled per the current app's acceptance contract, even if it comes from the same IdP with a valid signature.

In SAML, check audience, recipient, destination, and assertion consumer endpoint conditions applicable to the profile. Do not inspect one field while ignoring other profile-required fields or relationships.

In OIDC, clients check audience and client/authorized-party conditions per flow, profile, and token structure. Do not share one global client list allowing any token in that list into every app.

Callback and recipient configs must match according to defined semantics. Substring domain checks or accepting arbitrary suffixes can widen scope beyond approved configuration.

### 7.2. Timing and Boundary Checks

Cases must cover valid-window messages, not-yet-valid messages, expired messages, and boundary timestamps at the system's resolution.

An assertion may carry multiple time conditions with different meanings. Do not verify "not expired" on one field and assume all other timing constraints hold.

Accepted clock skew must be bounded. Tests must verify both inside and outside limits per each field's and profile's exact semantics, rather than simply increasing skew until tests pass.

For recent authentication requirements, verify authentication time or context per contract. A fresh token issuance time does not by itself prove the user just completed strong re-authentication.

Control time at the right test layer rather than sleeping for minutes. In integration tests, know which components use wall-clock time and the corresponding reconciliation bounds.

## 8. Correlation Across Request, Response, and Browser Session

A valid message for one transaction must not attach to another transaction simply because of the same browser or email.

For SP-initiated SAML flows, test relationships between issued requests, responses, and profile correlation rules. Include nonexistent requests, already-completed requests, or responses bound to different transactions.

In OIDC, test `state` per flow mechanism, and `nonce` when required by the flow or request. State binds responses to client transactions; nonce binds authentication evidence per contract. Never treat one mechanism as a full substitute for the other.

In authorization code flows, verify code-exchange bindings such as client, callback, and supplementary proof when required. A callback carrying a code string is insufficient to establish a session before the flow completes properly.

A useful case group:

```text
Transaction X initiated in browser context X
Transaction Y initiated in browser context Y

Valid response for X -> processed only in context matching X
Response for X submitted to Y -> creates no cross-context session
Missing/wrong required state or nonce -> does not complete auth
Completed transaction -> duplicate callback grants no extra privileges outside contract
```

RelayState or navigation parameters must also follow the application contract. Never trust an input-supplied redirect address while bypassing established limits simply because the assertion is valid.

Do not conflate requirements across distinct flows. If IdP-initiated flows are supported, give them dedicated conditions and test cases for their acceptance boundaries.

## 9. Replay and Concurrency Handling

Replay is reusing evidence or responses in a context where they are no longer accepted. Designs may use transaction state, assertion IDs, or profile mechanisms to control reuse.

A baseline case:

1. Create a valid transaction and evidence.
2. Submit the first time; confirm success for the right subject.
3. Resubmit the exact evidence under a replay scenario in the test environment.
4. Confirm no extra sessions, account links, or privileges arise outside contract behavior.

A callback may be implemented to handle duplicates idempotently. Verify that exact behavior rather than assuming every resubmission must return the same error code. The invariant is never turning a duplicate into extra privilege grants or a different identity transaction outside contract.

Include concurrent cases: two requests arriving before consumption state is recorded. Replay controls must preserve necessary atomicity rather than working only sequentially.

In multi-instance systems, hit different receiving endpoints within the test environment. A single-node replay cache may fail to protect against the same evidence arriving at another node.

Replay-state retention must match the evidence's acceptance window, including applicable clock skew bounds. Evicting state too soon can reopen reuse of old evidence still inside its validity window.

## 10. Claim Mapping and Account Linking

Even after a message passes verification, claims carry meaning only within that issuer's authority and contract.

Test scenarios including:

- Missing required attributes or mismatched data types.
- Same subject value under a different issuer.
- Duplicate email across two sources or changed email.
- Role or group claims lacking approved mappings.
- Declared tenant mismatching integration config or local account.
- Insufficient authentication assurance level for the requested function.

Local identifiers must bind to the right source context. Never merge two accounts merely because display names or emails match.

A validly signed `admin` claim from a partner does not automatically equal admin rights in the receiving system. Positive controls verify intended mappings; negative cases prove out-of-scope claims create no new roles or entitlements.

If the system provisions accounts on first login, test that an invalid assertion leaves behind no usable account, link, or membership. If the workflow creates temporary pending states by design, those states must never become active accounts outside the contract.

A valid assertion also does not prove all current rights remain valid. Local state and policy may require extra checks before resource access.

## 11. Example Test Suite Structure

The pseudocode below illustrates keeping variants isolated and checking failure side effects. It is not a SAML or OIDC implementation:

```text
contract = loadReviewedTestContract()

for case in federationCases:
    context = createIsolatedClientTransaction(case.flow)
    before = snapshotRelevantAccountAndSessionState()

    message = trustedTestIssuer.buildMessage(
        context,
        case.claims,
        case.conditions
    )

    message = applyTestVariationUsingCorrectProtection(message, case)
    result = submitThroughBoundaryUnderTest(context, message)

    if case.expected == ACCEPT:
        assertExpectedIssuerSubjectAndLocalAccount(result)
        assertExpectedSessionAndMappedPermissions(result)
    else:
        assertFailureMatchesReviewedContract(result, case)
        assertNoUnauthorizedSessionOrAccountLink(before)
        assertNoUnexpectedRoleOrCredentialCreated(before)

    assertExpectedSecurityEvidenceWithoutCredentialDisclosure(case)
    cleanupThisTestContext()
```

`applyTestVariationUsingCorrectProtection` emphasizes altering only the targeted factor. Wrong-signature cases intentionally break protection; wrong-audience cases may need valid re-signing by the test IdP so signature failures do not mask them.

Expectations must come from the reviewed contract, never calling the product's own validator to build the oracle. Suites must also state which layer is tested, since a parser unit test differs from a full browser login creating a real session in the test environment.

## 12. Key Rotation, Metadata, and Dependency Failures

Federation depends on trust configs and key lifecycles. Test both valid updates and failures to fetch fresh metadata.

| Scenario | What to Confirm |
|---|---|
| Current key valid | Message processed per remaining conditions |
| Planned rotation to new key | Trust updates and acceptance timing match design |
| Old key within allowed overlap | Lifecycle contract behavior, not trusted indefinitely |
| Revoked or disallowed key | Stale cache does not extend trust past limits |
| Unknown key ID or unreachable metadata | Never skips verification or trusts arbitrary message-supplied sources |
| Transaction-state or replay service fails | Never accidentally completes auth without required conditions |

A network error is not an invalid signature, yet neither permits creating an identity when mandatory checks remain unmet. If local fallback configs exist, test their exact staleness limits and expiration bounds.

When simulating dependency failures, affect only authorized test-environment components. Also test recovery so stale replay state, old requests, or failed mappings are not restored as valid unexpectedly.

## 13. Oracles, Evidence, and Avoiding False Passes

A login page appearing or an HTTP error code does not prove an assertion was rejected for the intended reason. Errors can stem from missing routes, missing cookies, or uninitiated request fixtures.

Reconcile outcomes with appropriate evidence:

- External acceptance or rejection result per contract.
- Principal and local account actually created or used.
- Related session, transaction, and replay states.
- Resulting roles, memberships, account links, or credentials.
- Reason category in authorized internal audit logs, if available.

A rejected message must never leave a valid session via an alternate branch. A callback returning an error after creating a privileged link still fails on side effects, even if the status code looks right.

Do not log intact assertions, ID tokens, authorization codes, session cookies, or secrets in reports. Test data can itself become valid credentials in the test environment and must be protected.

Evidence should reference case ID, profile, simulated issuer, condition group, config version, and outcome. If raw messages must be kept for debugging, apply strict scope, access control, and retention rather than attaching them to all CI logs.

## 14. Coverage Matrix and Organizing Execution

A suite can trace to these boundaries:

| Boundary | Required Cases |
|---|---|
| Issuing source | Valid source, untrusted source, source disallowed for this client |
| Message protection | Valid, invalid, tampered signatures and missing required protection |
| Consumed content | Principal extracted from exact verified elements |
| Recipient | Message for right app vs. for another app |
| Timing | Not yet valid, valid, expired, and controlled boundary timestamps |
| Correlation | Right request, wrong request, missing or wrong required state/nonce |
| Replay | First use, resend, concurrent, and across multiple receiving nodes |
| Supported flows | SP-initiated, IdP-initiated, or OIDC flows per real config |
| Mapping | Missing claims, wrong types, out-of-scope roles, mismatched tenant |
| Identity linking | Same subject different issuer, duplicate or changed email |
| Trust lifecycle | Key rotation, revocation, metadata errors, and overly stale caches |
| Post-failure effects | No sessions, links, or privileges created outside contract |

Unit tests quickly check rules and data variants. Integration tests prove libraries, trust configs, transaction stores, and principal creation work together. Selected end-to-end cases traverse real flows to test state, cookies, code exchange, or callbacks per protocol.

Isolate data and state across parallel tests, especially request IDs, nonces, sessions, and replay caches. Another test reusing the same identifier can cause rejections unrelated to the condition under evaluation.

When reporting, specify profile, flow, app version, and verified configuration. Passing one flow does not automatically cover another flow or a new trust configuration.

A federation assertion test is valuable when it proves the application establishes identities only from right evidence within the right transaction and trust scope. Separately testing message protection, usage conditions, correlation, replay, and local side effects prevents seemingly valid assertions from becoming paths to unexpected sessions or privileges.
