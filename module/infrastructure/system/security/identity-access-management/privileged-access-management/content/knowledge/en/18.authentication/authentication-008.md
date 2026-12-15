# Authentication context in PAM

## Lesson Objectives

In Privileged Access Management (PAM), knowing that someone "is logged in" is insufficient to decide whether they can perform a privileged action. The system also needs to know which identity was authenticated, by whom, using which method, when, and to which session that result is bound.

**Authentication context** is the set of information that helps interpret and evaluate an authentication event. When collected from a trusted source and used with accurate semantics, it enables PAM to distinguish an old SSO session from a fresh authentication that meets the requirements of a sensitive operation.

After this lesson, you will be able to:

- Distinguish authentication context from permissions, approvals, and risk context.
- Identify necessary attributes, provenance, and limits of evidence.
- Interpret method, assurance level, and authentication timestamp information.
- Normalize context across multiple IdPs without inadvertently elevating trust levels.
- Bind context to the right person, session, audience, and action.
- Preserve evidence to explain a privileged access decision.

Data models, profile names, and lifetimes in this lesson are illustrative. They are not product configurations or a universally mandated classification system.

## 1. A login result needs explanation

An and Binh both open the PAM portal at 10:00. Both hold valid sessions.

- An just authenticated using a method meeting organizational requirements.
- Binh received a new token from an SSO session authenticated since 07:00.
- An's device meets current administrative conditions.
- Binh's device lacks sufficiently fresh posture data.

If PAM only checks a `logged_in=true` flag, these cases look identical. If PAM understands context, the system can require Binh to provide fresh authentication evidence or resolve device conditions before a privileged operation.

That does not mean An is automatically allowed to administer every asset. Good context helps evaluate authentication trustworthiness; permissions must still be verified separately.

## 2. Distinguishing four groups of information

| Group | Primary question | Example |
|---|---|---|
| Identity | Which subject is being referenced? | PAM principal mapped from issuer and subject |
| Authentication context | How and when was the subject authenticated? | Method, authenticator/verifier, timestamp, associated session |
| Access and risk context | What are the current conditions of the request? | Device, connection source, compromise signals, asset, and action |
| Authorization and approval | What is the subject permitted to do? | Roles, JIT grants, tickets, and owner decisions |

In an architecture, these groups may be passed together into one evaluation object. However, they have different sources, validity periods, and meanings.

For example, "approved by manager" is not an authentication method. "Coming from the corporate network" also does not prove MFA was used. A successful MFA event does not prove a ticket is still valid.

In federated protocols, the term authentication context may refer to specific fields regarding the authentication event or assurance class. In PAM policy, an organization may incorporate additional device and risk data. Record this boundary clearly so an authentication claim does not turn into a conclusion about the entire environment.

## 3. Essential components of authentication context

### 3.1. Subject and trust domain

Identify the subject within the exact issuing domain. Identical subjects from two IdPs are not necessarily the same person.

Useful details may include:

- Issuer or authentication source.
- Subject identifier at that source.
- Controlledly mapped internal principal.
- Authentication event identifier or correlation ID.
- PAM session that the result establishes or strengthens.

Do not use display names or emails alone to prove context belongs to the right privileged account. Those attributes can change, collide, or be reused.

### 3.2. Authentication method

Context may describe the use of passwords, one-time codes, hardware authenticators, or other methods.

A list of methods alone does not answer everything:

- Were the methods actually verified by the IdP?
- Do they belong to the same relevant authentication event?
- Do they meet phishing-resistance or other requirements?
- Did the user just perform the required method or merely reuse an old session?
- Do recovery or fallback mechanisms alter the trust level?

Do not count the number of strings in an array and conclude there are that many independent factors. Similarly, an "MFA" label requires an agreed meaning with the issuing source.

### 3.3. Assurance level or profile

An authentication profile can represent a set of requirements on methods and processes. PAM must know what that profile means within a specific trust relationship.

Do not assume a profile named `level-3` from IdP A equals a similarly named profile from IdP B. Do not compare values lexicographically or numerically without semantic rules.

An illustrative internal profile like `privileged-human-strong` can map from evaluated values of each source. That mapping table is security configuration requiring versioning and change control.

### 3.4. Authentication timestamp

Distinguish:

| Timestamp | Meaning |
|---|---|
| Authentication time | When the relevant authentication event occurred per an authoritative source |
| Evidence issuance time | When the assertion or token was created |
| PAM receipt time | When the application received the result |
| Evaluation time | When PAM makes a decision for an action |
| Evidence expiration time | Usage limit per protocol or policy |

A newly issued token does not necessarily rest on a fresh authentication. Reloading a page or refreshing a cookie also does not reset authentication age to zero.

If a policy requires freshly performed MFA, timing data must suffice to prove it under the IdP contract. A single combined timestamp does not by itself tell when each factor was performed.

### 3.5. Audience and session binding

Authentication evidence must match the exact audience and transaction. An ID token meant for another application or another person's context must not be used for the current PAM session.

When passing context between components, know how it is protected, which service it is intended for, and for how long it may be used.

A client-sent HTTP header named `X-MFA-Verified` is not evidence. If the architecture uses a gateway to forward context, only trusted components may set that data and receiving services must have proper verification, anti-spoofing, and binding mechanisms.

Encrypted connections protect transit but do not automatically make every field on the wire accurate regarding user identity.

## 4. Semantics in OIDC and SAML

PAM should use maintained libraries and integration mechanisms to validate evidence. The fields below only aid semantic understanding and do not replace full protocol verification procedures.

### 4.1. Example with OpenID Connect

Claims commonly relevant to context:

| Claim | Conceptual interpretation |
|---|---|
| `iss` and `sub` | Issuer and subject within that domain |
| `auth_time` | Time of user authentication asserted by the IdP per protocol semantics |
| `amr` | Authentication methods represented by the issuer |
| `acr` | Authentication context class or reference |
| `aud` | Audience to which the evidence is directed |
| `iat`, `exp` | Issuance and expiration times of the token |

Not every response includes all of the above claims. PAM must specify mandatory information per flow and how to request or handle missing values.

`iat` does not substitute for `auth_time`. `amr` does not automatically supply individual timestamps for each method. `acr` has no universal "higher" ordering across all IdPs.

Before using claim contents, verify evidence against protocol, issuer, audience, lifetimes, and transaction bindings. Being able to decode a token's contents does not prove the token is trustworthy.

### 4.2. Example with SAML

In SAML, context information may appear in the authentication statement, such as authentication instant and context class reference.

Know which values the IdP emits, which values the SP requests or accepts, and how they map to PAM policy.

An assertion with a valid signature that fails to meet the required context level may still be insufficient for a privileged action. Conversely, having a desired profile name inside an unverified portion of data creates no valid evidence.

### 4.3. Normalization must not erase provenance

When normalizing data across multiple protocols, preserve:

- Relevant source values, at a level that does not expose secrets.
- Issuing source and trust configuration used.
- Normalized value.
- Mapping rule version.
- Verification timestamp and outcome.

Do not coerce every unknown value into "MFA satisfied." An unknown or unsupported value must be represented as undetermined or unmet per policy.

## 5. Designing a verifiable context model

A useful design separates **an authentication event that occurred** from **the current evaluation for an action**.

The original event explains history. The current evaluation combines that event with current permissions and fresh signals. Do not alter an old authentication timestamp to make it appear fresher when a session is renewed.

### 5.1. Verified authentication event

```yaml
authentication_event:
  event_id: PAM-AUTHN-401
  source:
    trust_configuration: corp-idp-trust-01
    issuer_reference: corp-idp
    provider_event_reference: IDP-EVT-882
  subject:
    external_subject: subject-7258
    pam_principal: person-041
  authentication:
    occurred_at: "2026-12-05T10:00:00+07:00"
    source_context_class: provider-profile-A
    source_methods:
      - provider-method-reference
    normalized_profile: privileged-human-strong
    mapping_version: authn-map-v4
  binding:
    relying_party: pam-console
    pam_session_reference: PAM-SESSION-903
  verification:
    verifier: federation-component
    verified_at: "2026-12-05T10:00:03+07:00"
    result: accepted
  evidence_reference: protected-authn-evidence-401
```

This is an illustrative structure, not raw protocol claims. Values like `accepted` must be produced by a trusted verification component, not fields taken verbatim from a browser.

`evidence_reference` is a protected reference; do not turn it into a place storing raw tokens in standard logs.

### 5.2. Evaluation for an action

```yaml
access_evaluation:
  evaluation_id: EVAL-614
  evaluated_at: "2026-12-05T10:07:00+07:00"
  subject: person-041
  session_reference: PAM-SESSION-903
  authentication_event_reference: PAM-AUTHN-401
  action:
    type: reveal_credential
    asset_reference: database-prod-02
    secret_reference: secret-ref-182
  current_conditions:
    identity_status: active
    approval_reference: APPROVAL-912
    jit_grant_reference: GRANT-522
    device_assessment_reference: DEVICE-ASSESS-740
    risk_assessment_reference: RISK-ASSESS-311
  policy:
    version: pam-action-policy-v6
    required_profile: privileged-human-strong
    maximum_authentication_age_seconds: 120
  result:
    decision: reauthenticate
    reason: authentication_too_old
```

An authentication at 10:00 is seven minutes old at 10:07, so it does not meet the example's two-minute threshold. A token issued at 10:06 does not change that if it is still based on the 10:00 authentication.

Approval and grant codes are only references. The decision component must verify actual status rather than treating the presence of a string ID as sufficient authorization.

### 5.3. Unknown data differs from unmet data

Distinguish states such as:

- Verified and satisfied.
- Verified and not satisfied.
- Missing data.
- Stale data.
- Untrusted source.
- Conflicting or uninterpretable.

If `auth_time` is missing, one cannot assume the authentication just occurred. If a source method is unmapped, one cannot promote it to a required profile.

Handling unknown states depends on action policy. For mandatory conditions, additional evidence or denying the action is usually required; do not convert missing information into a favorable result.

## 6. Checking context quality before use

### 6.1. Provenance

Did the data come from a configured IdP, a verification component, or a client-asserted field? If fetched from a supplementary API, is that API the right provider and for the right subject?

A trustworthy-sounding field name does not make data trustworthy. Trace the trust path from source to decision point.

### 6.2. Integrity

Can context be altered while traversing proxies, queues, or intermediary services? Which components can create or modify normalized data?

If signatures or message-protection mechanisms are used, manage keys, audiences, lifetimes, and related bindings. A valid signature does not replace checking whether the issuer is permitted to assert that attribute.

### 6.3. Freshness

Different data types can have different lifetimes:

| Data | What to check |
|---|---|
| Authentication event | Age of evidence satisfying the required method |
| Account status | Any recent lockouts or offboarding updates? |
| Device conditions | When was the assessment performed; is it still valid? |
| Risk signals | Are there newer signals or collection latency? |
| Approvals and grants | Still valid at the exact time the action executes? |

Do not use remaining token lifetime as a universal lifetime for all data.

Synchronize clocks and define allowed skew. An implausible future authentication timestamp should not produce a negative age and make evidence look perpetually fresh.

### 6.4. Binding

Check that context belongs to the exact person, session, application, and action policy is evaluating. When a user switches assets, elevates privileges, or opens a new session, determine whether existing evidence may be reused.

One authentication event can serve multiple decisions if policy allows, yet each decision still requires checking current permissions and conditions. Context should not become an all-access pass.

### 6.5. Explainability

A decision should point to the relevant data and rules:

> Checkout denied because the authentication source does not have an accepted profile for this action.

or:

> Reauthentication required because the event meeting the required profile has exceeded its age limit.

Sensitive raw data need not be exposed on the UI. Operational logs can be more detailed while remaining protected.

## 7. From context to decision in PAM

A reference flow:

```text
Action request
       |
       v
Identify subject, session, and action scope
       |
       v
Retrieve verified authentication evidence
       |
       v
Check source, method, profile, timing, and bindings
       |
       +--> Insufficient freshness/profile --> Prompt appropriate reauthentication
       |
       +--> Invalid source --> Deny
       |
       v
Check permissions, approvals, JIT, and current conditions
       |
       +--> Conditions unmet --> Deny / handle per policy
       |
       v
Execute exact action and record evidence
```

Implementation order may vary, though unnecessary authentication challenges should be avoided for actions that are certainly unauthorized.

### 7.1. Portal login differs from secret disclosure

One profile may suffice to establish a PAM portal session while remaining insufficient to reveal administrative credentials. Disclosure may require fresher or different evidence, alongside separate approvals and limits.

Even with an appropriate profile, scope the exact secret, asset, and usage count per policy. Not displaying passwords and instead establishing sessions via a vault reduces secret exposure, yet does not eliminate the need to control execution permissions.

### 7.2. Reauthentication creates a new event

When reauthentication is required, keep the old event to explain history and link a new event to the new evaluation.

After the user completes it, re-check conditions that could have changed during authentication: identity locked, ticket canceled, grant expired, or device flagged.

Do not treat a successful authentication result as grounds to skip these checks.

### 7.3. Strong methods do not prove intent for every action

A phishing-resistant method reduces risk of use at an impostor service. It does not by itself prove the user reviewed and approved every detail of a downstream operation.

If transaction content confirmation is required, provide dedicated display and content-binding mechanisms. Do not assume one authenticator tap equals consent for every administrative command in a session.

### 7.4. Risk changes while a session is running

An old authentication event remains an event that happened, yet may no longer suffice to permit continuation. Upon receiving signals that a session or device is compromised, the system must evaluate and enforce current policy.

Depending on protocol and architecture, PAM may block subsequent actions, deny further privilege grants, or terminate the session. Do not assume every protocol supports prompting for MFA before each command.

Terminating a session also does not automatically stop every task or revoke every token on target machines. Verification mechanisms and handling of related states are needed.

## 8. Practical scenario: same new token, different decisions

### 8.1. Illustrative policy

A production credential-reveal action requires:

- Valid identity and PAM session.
- Internal authentication profile `privileged-human-strong`.
- Evidence meeting requirements no older than two minutes.
- Device meeting current conditions.
- Valid approval and JIT grant.
- Outcome bound to the exact subject, session, secret, and action.

None of these conditions substitutes for another.

### 8.2. Four cases

| Case | Observed data | Appropriate decision |
|---|---|---|
| A | Authenticated at 10:00 from trusted source, profile met; requested at 10:01; other conditions valid | May permit exact action after final checks |
| B | Token issued at 10:01, yet actual authentication occurred at 08:00 | Freshness unmet; require reauthentication |
| C | Same method label as A, yet issuer outside trust relationship | Do not accept source as evidence for the action |
| D | Fresh authentication, profile met, yet approval was revoked | Deny action due to insufficient authorization |

B and A may both possess new tokens. C and A may both display an "MFA" label. D and A may both have strong authentication evidence. Context must be interpreted alongside source, timing, and current permissions to yield distinct decisions.

### 8.3. Event sequence for case B

1. PAM receives a checkout request and finds the 08:00 authentication event.
2. Policy requires two-minute freshness, so PAM initiates a reauthentication context.
3. Context binds to user, session, secret reference, and checkout action.
4. The IdP returns a fresh result meeting the integration contract.
5. PAM verifies the result and records a new authentication event.
6. PAM re-checks grant, approval, device, and scope.
7. If conditions are met, PAM performs the exact checkout and logs the outcome.

If at step 4 the IdP merely returns evidence based on the 08:00 event without meeting the requirement, the flow has not succeeded. Do not update the authentication timestamp to the hour PAM received the response.

### 8.4. Switching assets mid-flow

The user starts authenticating for secret A, then submits an execution request for secret B.

PAM must cross-check the bound scope. A's result does not automatically unlock B. A new evaluation or context may need to be created per policy.

Do not put secret values into logs or messages to "bind securely." Use controlled reference identifiers.

### 8.5. Context is fresh, yet the device has issues

Suppose the authentication event is one minute old, yet a security source confirms the device is under unauthorized control.

Authentication context still accurately describes the event that occurred. However, that evidence does not erase current risk conditions. Block or handle per policy, evaluating related sessions and grants.

## 9. Passing and caching context across components

A PAM system may separate UI, policy service, vault, and session broker. Decide which component verifies evidence and which components may consume the outcome.

### 9.1. Contract between producer and consumer

The contract should define:

- Identity of the producing component.
- Exact meaning of each field.
- Audience and intended usage.
- Integrity protection, source authentication, and lifetime.
- Bindings to user, session, request, or action.
- Handling of duplicate responses, missing data, and policy changes.
- How obsolete evaluations are revoked or invalidated.

An internal service calling over a protected connection does not allow that service to assert arbitrary user attributes. It should only emit information within its assigned responsibility and trusted source.

### 9.2. Caching evidence differs from caching decisions

An authentication event may be retained for reuse within its permitted lifetime. However, a cached access decision can hold permissions, approvals, and risk signals that have changed.

Decision cache keys must cover dimensions that alter outcomes, such as subject, session, asset, action, profile, policy version, and relevant state. Appropriate expirations and invalidation mechanisms are needed.

Do not use a `user_id -> trusted` cache for all actions. Also do not read an old device assessment and attach the current timestamp upon cache read.

When distributed systems have latency, document revocation bounds and final check points at enforcement sites. Do not claim changes take effect immediately if architecture does not guarantee it.

### 9.3. Asynchronous tasks

If a request enters a queue, the task might execute after evidence expires or permissions are canceled. Define task execution permissions, deadlines, and conditions requiring re-verification.

Do not turn a short-lived authentication result into unbounded privileged execution capability merely because a task was created.

For automated workloads, a separate identity and authentication model is required. Do not simulate human MFA context with a static flag or retain an administrator's cookie for long-lived use.

## 10. Evidence and protecting information

A decision can be traced along the chain:

```text
Trusted source + authentication event
    -> Identity and profile mapping
    -> PAM session
    -> Asset/action request
    -> Permission and risk evaluation
    -> Decision
    -> Actual grant/session/operation
    -> Expiration or revocation
```

Data worth storing includes:

- Event ID, source, subject, and associated session.
- Authentication, verification, evaluation, and execution timestamps.
- Source profile, normalized profile, and mapping version.
- Policy, decision conditions, and reasons.
- Approval, grant, asset, and action references.
- Missing or stale data status when applicable.
- Reauthentication, denial, revocation, and reconciliation results.

Do not log raw tokens, cookies, OTPs, passwords, private keys, or recovery codes in standard logs. Device and behavioral attributes may also be sensitive, requiring purpose-bound collection and access controls.

Evidence must be protected from unauthorized modification or deletion. When updating mapping rules, preserve history to explain why the same source value was previously interpreted under a different profile.

Do not rewrite old records to the new profile and use them to justify past decisions. If adding annotations or investigation findings, maintain an audit trail linking back to the original data.

## 11. Verifying the design

Execute within permitted scope and environments.

| Test | Expected result |
|---|---|
| Client self-sends `mfa=true` or a fresh auth timestamp | Not used as trusted evidence |
| Decodable but invalid token content | Does not create verified context |
| Fresh token based on old authentication | Authentication age still reflects the old event |
| Missing mandatory timestamp | Not automatically replaced by token receipt time |
| Unmapped source profile | Not promoted to a default privileged profile |
| Same profile name from two different issuers | Evaluated per individual trust relationship |
| Person A's context used for person B's session | Rejected |
| Evidence intended for another application | Not accepted outside audience |
| Implausible future authentication timestamp | Does not create favorable negative age for decisions |
| Permissions or approvals change during reauthentication | Final check reflects updated state |
| Cache retains decision after emergency lock | Invalidation or re-check mechanism works per design |
| Internal header sent from untrusted path | Cannot spoof context |
| Queued task runs after allowed deadline | Does not use stale context to grant out-of-policy access |
| Strong auth yet device confirmed compromised | Current block condition is not bypassed |
| Mapping version change | Can explain both old and new decisions |
| Succeeds at policy layer yet fails at target | Records accurate execution state; does not treat permission as used successfully |

Test both valid cases and time boundaries. Actual limitations of protocols, products, or signal sources must be documented rather than hidden behind a "trusted" label.

## 12. Common mistakes

**Turning authentication context into a single flag.** A "logged in" boolean erases source, method, timing, and bindings.

**Using token issuance time to prove fresh MFA.** Issuance time is not necessarily when the required factor was performed.

**Comparing profiles by number or name.** Only meaningful if classes were defined and mapped within the exact trust domain.

**Trusting claims before verifying evidence.** Readable contents are not yet trusted contents.

**Conflating missing data with satisfied conditions.** Represent unknown states explicitly and apply corresponding policies.

**Refreshing data age on cache reads.** Freshness depends on when the source evaluated or authenticated, not when the application last read a record.

**Using strong context to bypass permissions.** A trusted identity still needs the right asset, approvals, and grants.

**Equating authentication with transaction intent.** Dedicated action-binding mechanisms are needed to prove the user approved specific content.

## 13. Self-check

1. Which questions does authentication context answer that a "logged in" flag cannot?
2. Why does a newly issued token not prove a fresh authentication?
3. Are two IdPs emitting the same `acr` value guaranteed to be equivalent?
4. If the method claim is missing, should a default privileged profile be assigned?
5. Why must source and mapping version be preserved during normalization?
6. Does fresh authentication evidence override a revoked grant?
7. How does an authentication event differ from a current access evaluation?
8. What must happen when valid context is used for a different asset or session?

### Suggested answers

1. Who authenticated, which source verified it, which method and profile, when, and for which audience and session.
2. A token may be reissued or refreshed from an old session.
3. No. The semantics and trust relationship of each source must be understood.
4. No. Require additional evidence or handle unmet status per policy.
5. To reconstruct how the system interpreted data at decision time and detect unintended changes.
6. No. Authentication does not replace authorization and approvals.
7. The event records what occurred; evaluation combines it with the action and current conditions.
8. Verify bindings, reject out-of-scope usage, and create a new evaluation if appropriate.

## Conclusion

Authentication context enables PAM to use authentication evidence with its true meaning: right source, right subject, right method, right time, and right session. Normalization must preserve provenance and avoid turning unknown data into high trust.

When context is combined with least privilege, JIT/JEA, approvals, a vault, and session controls, each privileged access decision can be explained with concrete data. Authentication evidence forms one part of that decision, while current permissions and risks must still be checked at enforcement points.
