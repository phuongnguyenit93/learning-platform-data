# Assertion lifetime

## 1. How long can an assertion be used?

In SAML federated sign-in, the Identity Provider (IdP) issues an assertion so the Service Provider (SP) has a basis to authenticate the user. **Assertion lifetime** is the time window during which the assertion can be accepted for that purpose. The SP must verify timing alongside signature, issuer, recipient, and sign-in flow constraints.

For example, the HR portal receives an assertion at 09:00:20 to create a session for an employee. The design may allow presenting the assertion for a few minutes, while the application session persists longer under a separate policy. The assertion expiring afterward does not automatically cause every request using the application session to be rejected.

For an IAM platform, three separate questions must be answered:

- Is this assertion still eligible to establish a sign-in?
- How long ago did the user's authentication occur?
- Does the current access session still satisfy the application's policy?

Collapsing all three questions into a single time value can cause the system to allow reusing sign-in evidence for too long while handling sessions unexpectedly.

## 2. Timestamps that must be distinguished

Fields in SAML do not share the same meaning:

| Location or field | Meaning when reading an assertion |
| --- | --- |
| `Assertion/@IssueInstant` | Time the assertion was issued; does not express an expiration deadline on its own |
| `Conditions/@NotBefore` | Start bound of assertion validity, if present |
| `Conditions/@NotOnOrAfter` | End bound of assertion validity, if present |
| `SubjectConfirmationData/@NotOnOrAfter` | Expiration of subject confirmation under the corresponding method |
| `AuthnStatement/@AuthnInstant` | Time when the user was authenticated |
| `AuthnStatement/@SessionNotOnOrAfter` | Instant marking the end of the session between subject and issuer described in the statement, if present |

`NotBefore` is inclusive of the start instant; `NotOnOrAfter` is exclusive of the end instant. Timestamps use UTC. Definitions are in SAML Core, Sections 1.3.3, 2.3.3, 2.4.1.2, 2.5, and 2.7.2. [OASIS SAML Core 2.0](https://docs.oasis-open.org/security/saml/v2.0/saml-core-2.0-os.pdf)

From the table above, one can envision an assertion issued right now yet attesting to an authentication that happened earlier. To require recent authentication for sensitive operations, looking solely at `IssueInstant` is insufficient.

## 3. Reading the validity interval in Conditions

The following XML snippet illustrates only part of an assertion, not a complete SAML message ready for operations:

```xml
<saml:Conditions
    xmlns:saml="urn:oasis:names:tc:SAML:2.0:assertion"
    NotBefore="2026-11-20T09:00:00Z"
    NotOnOrAfter="2026-11-20T09:03:00Z">
  <saml:AudienceRestriction>
    <saml:Audience>https://hr.example.test/saml/sp</saml:Audience>
  </saml:AudienceRestriction>
</saml:Conditions>
```

Temporarily ignoring clock skew, the time interval in the example is:

```text
09:00:00Z <= SP check time < 09:03:00Z
```

| SP check time | Result of time condition alone |
| --- | --- |
| `08:59:59Z` | Not yet valid |
| `09:00:00Z` | Meets start bound |
| `09:02:59Z` | Within interval |
| `09:03:00Z` | Expired |
| `09:03:01Z` | Expired |

Passing the time condition only permits continuing to evaluate other conditions. For example, the assertion in the example must still be rejected if presented to an SP outside the permitted audience.

A common boundary bug is using `now <= NotOnOrAfter`. In that case, software accepts at the exact instant that the field name requires excluding. Intervals should be represented using `[start, end)` notation in documentation and test cases to prevent misunderstanding.

## 4. Expiration of bearer SubjectConfirmation

In the Web Browser SSO Profile, bearer `SubjectConfirmationData` must have `Recipient` and `NotOnOrAfter`, and must not have `NotBefore`; for responses to `AuthnRequest`, `InResponseTo` must match the request. When using HTTP POST, the SP must prevent replay by storing used assertion IDs for the duration the assertion remains acceptable. [OASIS SAML Profiles 2.0, Sections 4.1.4.2–4.1.4.5](https://docs.oasis-open.org/security/saml/v2.0/saml-profiles-2.0-os.pdf)

Illustrative snippet for an SP-initiated sign-in flow:

```xml
<saml:SubjectConfirmation
    xmlns:saml="urn:oasis:names:tc:SAML:2.0:assertion"
    Method="urn:oasis:names:tc:SAML:2.0:cm:bearer">
  <saml:SubjectConfirmationData
      Recipient="https://hr.example.test/saml/acs"
      InResponseTo="_request-example-01"
      NotOnOrAfter="2026-11-20T09:02:00Z" />
</saml:SubjectConfirmation>
```

Combining this snippet with `Conditions` from the previous section gives two upper bounds:

```text
Conditions end:                      09:03:00Z
Bearer confirmation end:             09:02:00Z
```

In this example with this single bearer confirmation, timestamp `09:02:30Z` is no longer suitable for bearer confirmation, even though `Conditions` is still valid. Do not pick the later timestamp to ignore a failed constraint.

With data containing multiple methods or multiple `SubjectConfirmation` elements, the library must evaluate a suitable and complete confirmation option. Do not take one field from the first option and combine it with a field from the second option to fabricate a supposedly valid option.

## 5. Clock skew: allowing bounded clock drift

Suppose the IdP clock runs 15 seconds faster than the SP. The IdP just issued an assertion with `NotBefore` equal to its current time; the SP may see the assertion as lying in the future. Conversely, a faster SP might think an assertion just expired.

**Clock skew allowance** is the configured tolerance to handle this drift. It is an operational decision, not a default number to copy blindly across all systems.

An illustrative calculation model where `N` is check time, `B` is start bound, `E` is end bound, and `Δ` is non-negative tolerance:

```text
Start bound check:  N + Δ >= B
End bound check:    N - Δ < E
```

With `Δ = 30 seconds`, the example's Conditions window is accepted time-wise from `08:59:30Z` until before `09:03:30Z`. For the chosen bearer confirmation, the corresponding upper bound is before `09:02:30Z`. This is a consequence of the model above, not a mandatory SAML configuration value.

The larger the tolerance, the wider the effective acceptance window. Time must be synchronized across the IdP, SP nodes, and related infrastructure; drift should be monitored; and tolerance should be chosen based on operational data and security requirements. Increasing skew to hide clocks off by tens of minutes undermines the purpose of short lifetimes.

When integrating a library, determine where it already applies skew. If both an adapter and the library add a tolerance to the same check, the actual window can be wider than expected. Furthermore, maximum-age policies must specify whether separate tolerance is allowed.

## 6. Time limits from the SP side

The SP should not merely ask "Did the IdP put an expiration somewhere?". An integration policy can add the following constraints:

| SP constraint | Issue to control |
| --- | --- |
| Max age from `IssueInstant` | Avoid accepting assertions issued too long ago per local policy |
| Future issuance limit | Detect skewed clocks or unreasonable messages |
| Sign-in request timeout | Do not accept responses tied to a closed transaction |
| Max age of authentication | Require user authentication sufficiently close to the operation |
| Mandatory time fields per integration contract | Do not turn missing data into infinite validity |

These are examples of SP policy design; they must be configured according to profile, library, and agreement with the IdP. An attribute being optional in the general schema does not mean the SP must accept its absence in every integration.

A simple example's upper bound can be modeled as:

```text
Acceptance deadline = earliest of the applicable upper bounds:
  - Conditions.NotOnOrAfter, if present;
  - SubjectConfirmationData.NotOnOrAfter of the selected option;
  - IssueInstant + max age permitted by the SP;
  - pending sign-in transaction deadline.
```

Each bound may have its own tolerance rule. Do not add skew to the entire expression if policy only allows skew for timestamps sent by the IdP.

For privilege-elevation operations, assertion age and authentication age must be evaluated separately. For example, an assertion issued at 09:00 may carry an `AuthnInstant` of 07:00. A policy requiring authentication within 10 minutes is not satisfied simply because the assertion was freshly issued.

## 7. Short lifetime and anti-replay solve two different problems

Suppose an attacker obtains a copy of an assertion presentable for two minutes. Shrinking lifetime to 30 seconds shortens the attack window, yet within those 30 seconds reusing an already-consumed assertion must still be blocked.

Designing a replay cache for an SP cluster must consider:

1. Identifier keys bound to assertion ID and appropriate issuer or tenant scope, rather than relying only on username.
2. Marking as used is atomic, before successfully creating a session. Two concurrent requests must not both observe an "unused" state.
3. Nodes handling the same integration share the ability to detect replay; per-node local caches can be bypassed when requests hit another node.
4. Records persist at least until the end of the window in which the assertion can still be accepted, including actual applicable tolerance.
5. When the replay store is unavailable, handle according to predefined error policy; do not silently skip the check and create a session.

For example, bearer confirmation expires at `09:02:00Z` but the validator may accept until before `09:02:30Z`. Deleting the anti-replay record right at `09:02:00Z` creates a 30-second gap. Once the cache forgets the ID, a copy of the assertion can still pass the time condition.

Do not extend TTL using arbitrary timing data from an untrusted message. Before writing to the cache, the system must complete cryptographic checks and corresponding policy limits to avoid letting forged data occupy storage long-term.

## 8. Separating assertion lifetime from application session

Consider an illustrative design:

```text
09:00:00  IdP issues assertion
09:00:20  SP verifies and consumes assertion, creates application session
09:02:00  Bearer confirmation expires
09:30:00  Session may hit idle timeout if user is inactive
10:00:20  Session reaches absolute timeout per example policy
```

These timestamps belong to different control mechanisms. Once the session is created, business requests typically carry the SP's session cookie. The SP must control cookies, session state, idle time, absolute expiration, and the user's current access permissions.

`SessionNotOnOrAfter` must be integrated according to the product's session semantics and policy; it does not automatically replace all SP timeouts. In a design requiring SP sessions to be bounded by this timestamp, the SP must enforce that bound explicitly and may still set shorter local limits.

Similarly, an employee whose permissions are revoked after signing in may still hold a session. Reducing assertion lifetime does not solve revoking sessions or permissions stored in the session. IAM needs mechanisms to update permissions, invalidate sessions, or require re-authentication commensurate with business risk.

## 9. Illustrative verification flow

The pseudocode below shows where lifetime sits in the authentication flow, not full implementation code for a SAML validator:

```text
receive Response at ACS
  -> parse with SAML library using secure XML configuration
  -> verify structure, signature, and binding to exact assertion used
  -> verify issuer, audience, recipient, and corresponding transaction
  -> select and fully validate an appropriate subject confirmation
  -> verify all time constraints and authentication age policy
  -> verify remaining Conditions
  -> atomically mark assertion ID as used
  -> create application session per SP policy
```

Only values from integrity-verified content may be used as grounds for trust. Parsing a syntactically valid timestamp does not prove that timestamp was issued by a trusted IdP.

In time verification, capture a single `now` value for the relevant evaluation, use a time type representing an absolute instant, and reject unparseable data. Comparing date-time strings or converting timestamps to local time while dropping timezone info is error-prone.

When multiple nodes process traffic, apply the exact same lifetime and skew policy. If node A accepts an assertion while node B rejects it at the same instant, users will encounter node-dependent errors that are hard to distinguish from network or browser issues.

## 10. Testing and operational observability

Test suites can be built with a controllable clock instead of waiting for real time to elapse:

| Scenario | Expectation to verify |
| --- | --- |
| Just before, at, and just after `NotBefore` | Correct start-bound and chosen skew rules |
| Just before, at, and just after `NotOnOrAfter` | Correct exclusive end-bound rule |
| Conditions valid, bearer confirmation expired | Do not create session with expired confirmation |
| Fresh assertion yet authentication too old | Authentication age policy operates independently |
| Missing required field or malformed timestamp | Reject with clear reason, do not grant infinite validity |
| Two concurrent submissions of same assertion to two nodes | Only one can consume the assertion successfully |
| Replay after original expiration but within skew | Replay cache still blocks it |
| Assertion expires after session was created | Session handled per designed session policy |

When analyzing timing errors, log specific error codes such as `ASSERTION_NOT_YET_VALID`, `ASSERTION_EXPIRED`, `SUBJECT_CONFIRMATION_EXPIRED`, or `AUTHENTICATION_TOO_OLD`. These names are internal error code examples, not mandatory status codes of the SAML standard.

Logs can contain receipt time, processing node, verified issuer, necessary time bounds, and configured skew. Minimize identifying data; do not log full SAML Responses, assertions, or sensitive details just to investigate expiration errors.

## 11. Applying to IAM design

When onboarding a new IdP, responsible teams should agree on allowed assertion delivery time, max age accepted by the SP, clock skew, request timeout, authentication age for sensitive operations, and post-sign-in session policy. Example values in this article do not substitute for that agreement process.

A system that controls lifetime well will reject evidence arriving too early, too late, or reused, while maintaining consistent session policies and permission lifecycles. For privileged accounts, coordinate lifetime with MFA or re-authentication requirements, session limits, and permission revocation mechanisms; do not treat an unexpired assertion as unconditional access.
