# Recovery control mapping

## 1. The problem to solve

A development team may have implemented single-use tokens, MFA verification, and recovery logs yet still struggle when asked: "Which requirement does this control satisfy, which flows does it apply to, and where is the evidence?". The reverse also happens frequently: a compliance matrix marks "satisfied" while linking only to design documentation, whereas helpdesk still has permission to bypass identity verification.

**Recovery control mapping** is establishing verifiable relationships between requirements, risks, controls, and the actual behavior of the account recovery system. A good mapping allows the reader to trace in both directions:

```text
Versioned and scoped requirement
    → risk to address
    → control objective
    → enforcement points in the system
    → tests and operational evidence
    → conclusion along with the limits of that conclusion

A change to a recovery endpoint
    → affected controls
    → requirements needing re-evaluation
    → evidence that must be re-collected
```

Within the scope of `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY`, the mapping must cover loss of password, MFA, passkey, or authentication device, while also examining anti-abuse, identity verification, and post-recovery sessions. Checking only the "Forgot password" page misses most paths that can lead to account takeover.

After this lesson, the reader should be able to build a recovery control matrix, distinguish source requirements from internal design decisions, identify appropriate evidence, and accurately express the level of satisfaction. A technical matrix supports compliance assessment; by itself, it does not produce a certification or legal conclusion for the entire organization.

## 2. Distinguishing artifacts that are often conflated

| Artifact | Question it answers | Example in recovery |
| --- | --- | --- |
| Source requirement | What is required in the applicable context? | A requirement from the selected standard version |
| Risk | What could cause harm? | Someone controlling the mailbox uses password reset to disable MFA |
| Control objective | What protective property must be maintained? | Password recovery does not automatically grant permission to replace MFA factors |
| Implementation mechanism | How does the system maintain that property? | Recovery grant has a dedicated purpose; MFA endpoint rejects password-reset grants |
| Evidence | What data allows verifying the claim? | Policy version, test results, deployment configuration, redacted event samples |
| Test result | What behavior was observed? | Password-reset grant was rejected when calling the MFA replacement endpoint |
| Assessment conclusion | What can be affirmed and within what scope? | The web flow in the tested release meets this objective; the helpdesk flow lacks evidence |

"Uses JWT" is a technology description. "Password reset permission cannot be used to replace MFA" is a control objective. "Tests on release X rejected cross-purpose operations" is a piece of evidence. The three statements are not interchangeable.

One control may relate to multiple requirements; one requirement may also need multiple controls. This relationship is usually many-to-many. Do not force the table into one requirement mapping to exactly one API or one test.

## 3. Lock down scope before filling the matrix

### 3.1. Enumerate all recovery paths and granted permissions

An application may have the following paths:

| Path | Trust points to examine | End-of-flow permissions to verify |
| --- | --- | --- |
| Forgot password, MFA intact | Evidence used to allow setting a new password | Set password; do not implicitly remove MFA |
| Lost MFA, other factor intact | Which factor policy allows replacing, based on which combination of evidence | Enroll replacement factor and handle the lost factor |
| Lost a device with a passkey | Whether another valid authenticator remains; who manages credential recovery | Manage credentials for the right account and right scope |
| Lost all authentication methods | Pre-established recovery mechanism and re-verification conditions | Bind a new authenticator once conditions are met |
| Helpdesk assistance | Staff permissions, verification sources, approval, and decision recording | Scoped recovery permission, not arbitrary login permission |
| Accounts via IdP | Which part the IdP enforces, which part the application enforces | Synchronize account state, credentials, and sessions per contract |
| Recovery under suspected compromise | Which channels or sessions may already be controlled by an adversary | Restore control and block continued unauthorized access |

Do not assume passkeys are always synced or always bound to a single device. Implementation properties affect whether "losing a phone" actually causes loss of authentication capability. When the model has not yet been determined, record the condition as unknown rather than assuming all passkeys share the same recoverability.

### 3.2. Lock down scope dimensions

Each assessment should identify at least the product, release, environment, account class, tenant, access channel, and authoritative decision component. In a multi-tenant system, "tenant A has enabled the policy" does not prove tenant B is protected.

Example of a sufficiently specific scope statement:

> Assess the self-service recovery flow on web and the helpdesk flow for customer accounts belonging to test tenant T-A, illustrative release R-42. The external IdP is assessed under the shared responsibility split; employee accounts and the mobile app are out of scope for this test sample.

This is an illustrative scope, not evidence that an actual assessment took place. When using it in practice, replace it with real data and separately record what has not been tested.

## 4. Selecting sources and managing requirement versions

### 4.1. Different source types serve different roles

| Source type | How to use in mapping | What to avoid |
| --- | --- | --- |
| Applicable laws and regulations | Identify obligations along with applicability conditions | Inferring specific obligations solely from the name of a statute |
| Selected standard or assessment framework | Take requirements with the exact committed version and scope | Labeling the entire standard as satisfied based on a few controls |
| Technical guidance | Support design, testing, and gap analysis | Calling every recommendation a legal obligation |
| Contracts and customer commitments | Identify additional requirements for a service or tenant | Applying one customer's clause to all customers |
| Internal policy | Record organizational decisions and approver | Retroactively attributing internal decisions as verbatim standard requirements |

A requirement to "revoke all old sessions after suspected-compromise recovery" may be an internal policy suited to the product's risk. When a source only requires providing an option to revoke, do not record that the source mandates automatic revocation in all cases.

### 4.2. Selected cross-checked reference points

The following points were checked on 2026-11-24. The interpretations are for educational purposes; when preparing formal records, read the conditions and terminology of the source directly.

**NIST SP 800-63B-4:** Section 4.2 distinguishes recovery from authenticator replacement when authentication capability still remains. Section 4.2.2 specifies conditions by IAL/AAL; Section 4.2.3 addresses recovery notifications. Do not infer that "having email OTP" suffices for every assurance level. See [NIST — Authenticator Event Management](https://pages.nist.gov/800-63-4/sp800-63b/events/) and [the SP 800-63B-4 publication](https://csrc.nist.gov/pubs/sp/800/63/B/4/final).

**OWASP ASVS 5.0.0:** `6.4.3` relates to password reset not bypassing MFA; `6.4.4` relates to identity evidence levels when an MFA factor is lost; `6.4.6` restricts administrators' ability to choose user passwords. `6.3.7` relates to credential change notifications. These are reference points, not the entirety of the chapter's requirements. See [ASVS 5.0.0 — Authentication](https://github.com/OWASP/ASVS/blob/v5.0.0/5.0/en/0x15-V6-Authentication.md).

**OWASP ASVS 5.0.0 on sessions:** `7.4.3` requires providing an option to terminate other sessions after changing or removing an authentication factor; `7.5.1` relates to re-authentication before modifying sensitive attributes that affect recovery. See [ASVS 5.0.0 — Session Management](https://github.com/OWASP/ASVS/blob/v5.0.0/5.0/en/0x16-V7-Session-Management.md).

**OWASP Forgot Password Cheat Sheet:** recommends responses that avoid account enumeration, protection against excessive automated requests, and random, expiring, single-use tokens. This document focuses on password reset. See [OWASP — Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html).

**GDPR, when within scope of applicability:** Article 5 concerns data processing principles, including minimization and storage limitation; Article 25 concerns data protection by design and by default; Article 32 concerns security of processing appropriate to risk and evaluating the effectiveness of measures. These articles do not themselves prescribe a fixed recovery token TTL or a fixed log retention period for all systems. See [Regulation (EU) 2016/679 on EUR-Lex](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng).

### 4.3. Recording provenance of each requirement

A source record should include document name, version, requirement ID or section, URL, verification date, internal interpretation, and the owner responsible for confirming applicability. Linking to a repository's `master` branch can change content over time; for records using ASVS 5.0.0, linking to the `v5.0.0` tag preserves the exact context.

If two sources use different terminology or conditions, keep two independent requirements and analyze their relationship. Do not merge a sentence from the first source with a threshold from the second source and present it as a single unified requirement.

## 5. Risk-driven mapping workflow

### Step 1 — Describe the harm scenario

Write it as an observable action: "Someone who compromised the mailbox requests a password reset, then uses the newly obtained permission to replace the victim's MFA". This sentence specifies the asset at risk, the privilege the adversary already has, and the privilege they aim to gain.

Do not use "insecure recovery" as the sole scenario. It is too broad to decide tests or select evidence.

### Step 2 — Write the control objective as an invariant

For example: "A grant issued for password reset must not be permitted for MFA replacement or passkey binding operations". This is a proposition verifiable in the backend, independent of UI button labels.

A good objective states the subject, action, condition, and outcome to prevent or maintain. Words such as "secure", "strong", and "appropriate" must be made concrete in policy or evaluation criteria.

### Step 3 — Identify all enforcement points

List web endpoints, mobile endpoints, admin console, helpdesk tools, background jobs, and partner calls that can produce the same effect. If the customer UI blocks MFA replacement while a support tool still allows doing it directly, the objective is not fully covered.

### Step 4 — Choose tests capable of falsifying the claim

Try wrong-purpose grants, another account, another tenant, expired proof, replay, concurrent requests, and operations by under-privileged staff. A test that only confirms the valid case is usually insufficient to prove authorization boundaries.

### Step 5 — Bind results to configuration and release

A test report that omits commit, policy, feature flags, and environment cannot establish whether the deployed system matches the tested system. Bind evidence to versions; record which changes require re-evaluating prior results.

### Step 6 — Conclude based on what was observed

If only design evidence exists, record "design reviewed". If integration tests have run without operational data, record that limitation explicitly. Do not promote the status to "operating effectively" merely because code was merged.

## 6. Illustrative internal recovery control catalog

The `RC-*` IDs below are defined by this lesson to organize the matrix. They are not official IDs from NIST, OWASP, or law. The mechanisms and tests are technical proposals that must be adapted to the product's threat model and scope.

| ID | Control objective | Enforcement points to identify | Key evidence and tests |
| --- | --- | --- | --- |
| RC-01 | Only subjects satisfying policy receive recovery permissions | Policy engine, verification service, helpdesk | Versioned policy; tests with missing, wrong, stale, and account-type-mismatched proof |
| RC-02 | Each proof or grant is used only in its issued context | Token store, recovery backend, consuming endpoints | Account/tenant/purpose binding; cross-context usage tests |
| RC-03 | Single-use permissions do not create multiple effective changes | Transactions, anti-replay mechanisms, workflow state | Sequential and concurrent replay tests; durable state observation |
| RC-04 | Resetting one factor does not grant permission to change another | Password, MFA, passkey, and admin endpoints | Policy-bypass path tests, including support tools |
| RC-05 | Limit code guessing, enumeration, and abuse via recovery | Public APIs, rate limiters, message queues | Response inspection, multi-dimensional limits, and load tests on test accounts |
| RC-06 | Recovery changes can be detected and responded to | Notification service, contact channels, fraud reporting flow | Delivery records, error handling, dispute path tests |
| RC-07 | Old sessions and tokens are handled per policy after recovery | Session store, refresh token service, API gateway, IdP | Tests per session type and service with old credentials or tokens |
| RC-08 | Manual recovery has bounded permissions and traceable decisions | Helpdesk, IAM, approval service | Permission lists, approval logs, tests for unauthorized staff and self-approval |
| RC-09 | Identity evidence and logs have controlled data scope | Evidence store, log pipeline, observability tools | Field catalog, read permissions, redaction and policy-based deletion tests |
| RC-10 | Recovery does not cross tenant boundaries | Authorization backend, DB queries, provider callbacks | Same-email cross-tenant tests, swapped IDs, and mis-tagged tenant callbacks |
| RC-11 | Dependency failures do not degrade into weaker recovery paths | Workflows, provider adapters, circuit breakers | Fault injection; timeout, retry, delayed callback, and fail-safe tests |
| RC-12 | Policy changes do not leave stale mappings treated as valid | Change management, CI, control registry | Version history; list of affected controls and evidence |

This matrix intentionally separates RC-02 and RC-03: a token may match the right account and purpose yet still be consumed twice due to a race condition. Separating RC-06 and RC-07 is also necessary: sending an alert email does not invalidate the adversary's session.

## 7. Mapping sources to controls: recording relationships and limits

A mapping row must explain **why** a control relates to a requirement. Putting only a framework name in a column is not enough.

| Source reference | Related internal controls | Proposed relationship | What still needs assessment |
| --- | --- | --- | --- |
| NIST SP 800-63B-4, Section 4.2.2 | RC-01, RC-04 | Supports reviewing recovery policy per defined assurance level | Must determine IAL/AAL and conditions for the exact account; cannot conclude from method name alone |
| NIST SP 800-63B-4, Section 4.2.3 | RC-06 | Supports verifying notifications in the recovery flow | Must also evaluate scenarios where contact channels or providers fail |
| ASVS 5.0.0, 6.4.3 | RC-02, RC-04 | Checks authorization boundary between password reset and MFA | Must cover all modification channels, including support tools |
| ASVS 5.0.0, 6.4.6 | RC-08 | Checks limits on assisted reset functionality | Must verify actual permissions and all paths to choose passwords on a user's behalf |
| ASVS 5.0.0, 7.4.3 | RC-07 | Checks session revocation capability per source requirement | Automatic revocation policy is a separate decision if chosen by the organization |
| GDPR, Articles 5, 25, 32 when applicable | RC-09 and related protection controls | Contributes evidence for recovery data processing assessment | Does not cover all personal data obligations of the service |

These are **proposed relationships**, not a compliance attestation table. Source references and supporting links are listed in Section 4.2. An actual assessment must confirm each relationship within the locked scope.

Internal relationship values can be used such as:

- `supports`: the control contributes to the requirement, without claiming full coverage.
- `direct`: has specific criteria corresponding to the requirement; still requires satisfaction evidence.
- `partial`: covers only a portion or a subset of flows.
- `inherited`: relies on another component; requires evidence of responsibilities and configuration.

Do not use `equivalent` simply because two sources both mention recovery. Equivalence requires comparing conditions, subjects, assurance levels, and protective outcomes, not just comparing keywords.

## 8. Deep dive into one control: recovery permission consumed only once

### 8.1. Testable control statement

For RC-03, an internal objective could be:

> Within a single recovery transaction, each valid grant allows only one effective state transition according to its issued purpose. Repeated or concurrent requests do not create additional credentials, additional privilege effects, or additional recovery completions.

The definition of "once" must be tied to business effects. If two requests both return `200` because idempotency returns the prior result while only a single durable change was created, that is not necessarily a replay bug. Conversely, a request returning an error after already creating a credential may conceal a second effect.

### 8.2. Enforcement points and state

A simple state model for discussion:

```text
ISSUED → VERIFIED → CONSUMED
   │         │
   ├─────────┴──→ EXPIRED
   └────────────→ REVOKED
```

State transitions must be controlled by an authoritative backend. The client must not self-assert `verified=true` to gain transition permission. Expiration must be checked when performing the effective action, not only when opening the password entry page.

In a database, a conditional update or suitable transaction mechanism can ensure only one process acquires the right to perform the change. The condition must include the context to protect and the unconsumed state. The count of updated rows is a signal to determine which request actually has the right to proceed.

If credentials reside in another service, one must not promise that a local database transaction makes the entire chain atomic. An idempotency protocol must be designed, storing durable decision records, handling retries, and managing intermediate states. If using an outbox for notifications, distinguish "send intent persisted" from "recipient received the message".

### 8.3. Evidence set for RC-03

| Evidence | What it helps verify | What it does not prove |
| --- | --- | --- |
| Invariant and state machine documentation | The team has a clear definition of desired behavior | That the backend enforces it correctly |
| Review of grant consumption point | Code has state checks and contention handling | That all deployments use the right configuration |
| Sequential replay tests | Old grants create no further effects in tested cases | That no race exists across multiple workers |
| Concurrency tests | Behavior when multiple requests contend for the same grant | That all distributed failure conditions have been tested |
| Crash and retry tests | Recoverability after selected failure points | That external providers are bug-free or always correct |
| Redacted event samples | Traceability of transactions and outcomes | That the sample represents the entire operating period |

A meaningful test should verify the number of credential changes, number of state transitions, and privileges obtained after the operation. Checking only HTTP status codes misses side effects.

## 9. Sample control record for internal team use

The YAML below illustrates an independent control record. It is not the schema of the lesson metadata file and not a recovery deployment configuration. All values are sample data; the status is intentionally left unassessed.

```yaml
controlId: RC-04
title: Password reset cannot authorize MFA replacement
scope:
  service: SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY
  flows:
    - self-service-password-reset
    - helpdesk-password-reset
  accountClasses:
    - customer
  tenantCoverage: not-yet-assessed

objective: >-
  A password-reset grant cannot authorize removal or replacement
  of an MFA factor or registration of a new passkey.

sourceMappings:
  - source: OWASP ASVS
    version: 5.0.0
    requirement: "6.4.3"
    relation: supports
    sourceUrl: https://github.com/OWASP/ASVS/blob/v5.0.0/5.0/en/0x15-V6-Authentication.md

implementation:
  enforcementOwner: identity-platform
  points:
    - password-reset-consumer
    - mfa-management-authorization
    - helpdesk-recovery-authorization
  policyVersion: pending-selection

verificationPlan:
  - reject-password-grant-at-mfa-endpoint
  - reject-password-grant-at-passkey-enrollment
  - verify-helpdesk-has-no-direct-mfa-bypass
  - verify-current-mfa-remains-after-password-reset

evidence:
  designReview: null
  deploymentSnapshot: null
  testReport: null
  operatingSample: null

assessment:
  implementationState: unknown
  designAssessment: not-assessed
  operatingAssessment: not-assessed
  openGaps: []
  assessedRelease: null
  assessor: null
  assessedAt: null
```

`null` in the evidence section indicates no evidence exists yet. It is better than a fake path that looks like a report already exists. Listing test names in `verificationPlan` does not mean those tests have been implemented or passed.

`relation: supports` is also not a satisfaction conclusion. Even with sufficient evidence, the record still needs to state the conclusion, scope, and assessor. If helpdesk has not been tested, do not promote the conclusion for the entire control based only on self-service tests.

## 10. Distinguishing design, implementation, and operating effectiveness

An internal tracking model can use three independent axes:

| Axis | Example values | Meaning |
| --- | --- | --- |
| Implementation state | Not implemented / partial / implemented | At which points does the mechanism exist |
| Design assessment | Not assessed / adequate / has gaps | Is the design capable of meeting the objective within the selected scope |
| Operating assessment | Not assessed / supported by evidence / failed | What does observed data say about how the mechanism actually works |

For example, the notification service is implemented and integration tests pass. However, operational data shows one tenant has notifications disabled due to a legacy configuration. The implementation axis may say "implemented", but the operating conclusion for a scope including that tenant must reflect the gap.

Do not use a single `status: PASS` column across all layers. That misleads readers between "code exists", "tests exist", and "properly protecting in operations".

### 10.1. Evidence needs context

An evidence record should indicate:

- Which control and criteria are being checked.
- Relevant application version, policy, and configuration.
- Environment, tenant, or sample set checked.
- Timestamp or observation window.
- Person or system generating the evidence and the assessor.
- Results, exceptions, and links to issues requiring remediation.

Evidence paths must have access control. Do not put reset tokens, OTPs, recovery codes, session cookies, or ID document images into summary files just to make the record look complete. An event record with a reference ID and outcome is usually more useful than a screenshot containing secrets.

### 10.2. Integrity and correctness are two distinct properties

Checksums help detect whether a file has changed since it was recorded. They do not prove the file describes the truth, do not prove the sampling method was sound, and do not themselves prove who created the file. Evidence still requires provenance, access control, collection methodology, and linkage to the assessed system.

Similarly, immutable logs can still miss recording a recovery path. Log protection and log coverage are two separate questions that must be answered individually.

## 11. Negative testing, failures, and shared responsibility

### 11.1. Path-based test matrix

| Test scenario | Related controls | Required observations |
| --- | --- | --- |
| Use password-reset grant to replace MFA | RC-02, RC-04 | Backend rejects; existing MFA remains intact; no stronger grant is created |
| Send two concurrent requests using the same grant | RC-03 | One effective transition per policy definition; no extra credential appears |
| Swap tenant in request or callback | RC-02, RC-10 | Cannot read or modify accounts in another tenant |
| Rate limit probed from multiple IPs | RC-05 | Evaluates per-account or per-transaction limits and impact on legitimate users |
| Email provider times out after accepting request | RC-06, RC-11 | Controlled retry; distinguishes unknown delivery outcome from certain non-delivery |
| Risk evaluation service returns no result | RC-01, RC-11 | Behavior matches failure policy; does not auto-grant permission from missing result |
| Helpdesk operates outside authorized scope | RC-08 | Backend rejects and logs decision reason |
| Old session calls API after revocation point | RC-07 | Observed at each component within the committed validity window |
| Verification data reaches policy deletion deadline | RC-09 | Due objects are processed and retained objects are explained under valid exceptions |

Tests must use authorized test accounts and test data. For anti-abuse limits, also test whether an adversary can cause denial of service by deliberately pushing a victim's account over thresholds. Overly sensitive limits can create an additional risk of locking users out.

### 11.2. Controls inherited from providers

When an IdP performs recovery, the application still must know what that outcome authorizes within its own system. Provider evidence can contribute to the portion they enforce, but tenant configuration, service scope, and the application's integration must still be verified.

Example responsibility split:

| Component | Responsibility to document | Appropriate evidence |
| --- | --- | --- |
| IdP | Verification workflow and authenticator management within the IdP service | Tenant configuration records, responsibility documentation, appropriately scoped assessment evidence |
| Application | Internal permissions granted after a recovery event | Authorization policy, integration tests, and decision logs |
| Gateway or session service | Enforcing revocation state on tokens/sessions | Configuration, old-token replay tests, latency measurements |
| Helpdesk | Executing human steps and approvals | Guidelines, permissions, redacted decision record samples |

Do not write `inherited` to make a hard-to-assess row disappear. An inherited row must specify who provides evidence and which parts the implementing team still has to verify.

### 11.3. Session revocation in distributed systems

Recovery may change the password in one service, invalidate refresh tokens in another service, and leave already-issued access tokens valid at a gateway. The matrix must record each token type, where it is checked, and acceptable revocation latency.

Internal policy may define a specific cutoff or enforcement window. Testing must then measure behavior from that point at every enforcement location, including caches and IdPs if in scope. Do not treat "deleted session in database" as sufficient to conclude all API calls are blocked.

## 12. Mapping personal data without unbounded collection

Recovery may process contact addresses, device signals, IP addresses, identity proof documents, and support agent decisions. The data inventory must link each data category to its purpose, access permissions, and retention rules.

An internal technical analysis template:

| Data category | Purpose to identify | Risk-reduction measures to consider |
| --- | --- | --- |
| Account and tenant identifiers | Bind decisions to the right subject | Use appropriate internal IDs; restrict query permissions |
| OTPs, reset tokens, recovery codes | Prove authorization to execute a step | Protect in transit and at rest; exclude from logs or analytics tools |
| Verification documents or data | Support identity decisions in authorized flows | Separate evidence store, restrict readers, define deletion rules |
| Risk signals | Anomaly analysis and anti-abuse | Collect only needed fields; record purpose and usage limits |
| Decision logs | Trace impact and investigate | Log policy, outcome type, reason codes; avoid copying raw data |

This is a data governance proposal for the recovery problem. When mapping to laws, legal scope, processing bases, and actual organizational obligations must be determined; do not infer them solely from this technical table.

Retention periods for verification data may differ from retention periods for redacted decision records. Do not apply a single period to all data types merely because they were created in the same recovery transaction. If retention exceptions exist, record the basis, approver, scope, and review mechanism rather than retaining indefinitely via an unmanaged flag.

Recovery events, security incidents, and data breaches also require separate classification. A user forgetting their password does not itself prove a data breach occurred; incident processes must evaluate actual indicators and corresponding obligations if they arise.

## 13. Managing gaps and exceptions

When a control is missing or fails, the gap record should describe observed behavior, affected flows, impact, owner, remediation plan, and retest criteria. "Need to improve recovery" is insufficient to assign work or verify remediation.

Example of an illustrative gap:

```text
GAP: GAP-RC-07-EXAMPLE
Control: RC-07
Observation: Old refresh tokens are blocked, but old access tokens are still
             accepted by one service beyond the sample policy's revocation window.
Scope: Post-suspected-compromise recovery flow in the test environment.
Impact: A subject holding an access token can continue calling that service.
Owner: Session platform together with the affected service's owner.
Remediation: Fix revocation status check mechanism and cache configuration.
Retest: Test old tokens at all enforcement points within the stated scope.
Assessment: Open; cannot yet conclude the control operates effectively.
```

If the organization temporarily accepts risk, the record must show the authorizing role, rationale, expiration, stop conditions, and compensating controls. Internal risk acceptance does not automatically waive applicable legal or contractual obligations.

A compensating control must be evaluated against actual risk. For example, increased monitoring may aid early detection but does not prevent an unauthorized MFA replacement. Do not describe a detective control as if it has the same effect as an authorization boundary.

Do not let exceptions silently become permanent policy. Upon expiration or when underlying assumptions change, re-evaluation is required. A `not applicable` status also needs justification: a flow that does not exist in the product is different from an existing flow the team has not yet wanted to test.

## 14. Keeping the mapping synchronized with system changes

The following changes can render old evidence insufficient:

- Adding a mobile recovery channel or partner API.
- Allowing helpdesk to perform an action previously limited to self-service.
- Changing verification methods, grant types, or MFA conditions.
- Adding an IdP, changing notification providers, or changing retry mechanisms.
- Changing caches, gateways, or token revocation methods.
- Splitting tenants, changing the identity model, or adding privileged account classes.
- Changing data retention rules or read permissions on the evidence store.

A change request should link to affected `controlId`s. If impact has not yet been determined, record an analysis requirement rather than automatically marking "no compliance impact".

Automation can help detect controls missing owners, sources missing versions, broken evidence paths, or an unlisted flow. These structural checks do not evaluate whether the evidence is strong enough to prove the objective. Reviewers still must read the results and check for omitted branches.

Periodic review cadence is a decision based on the organization's risk and applicable obligations. Do not take an arbitrary number from an example and call it a mandatory cycle for every framework. Beyond periodic schedules, major changes or incidents must trigger re-examination of related mappings.

## 15. Practical scenario: dashboard is all green while helpdesk still bypasses policy

Suppose a product has web recovery, a mobile app, and helpdesk. The team only tests web. Reset emails allow setting a new password, MFA is not disabled, and tokens are consumed only once. The matrix marks RC-02, RC-03, and RC-04 as satisfied for the entire product.

During an inspection, the team discovers the helpdesk tool has a "reset all authentication" function. A support role can use this function after marking a ticket resolved; the backend does not enforce the corresponding verification policy. Afterward, the caller can enroll a new MFA factor.

### 15.1. Which conclusions need correction?

RC-04 is not proven for the whole-product scope. Web evidence remains valid within the web scope, but does not cover helpdesk. RC-08 also has gaps regarding authority and decision records. If helpdesk can operate across improper tenants, RC-10 also needs evaluation; do not conclude a tenant bug without testing.

This is a mapping coverage error and likely an implementation bug. Changing a cell color in a spreadsheet only updates the record; changing permissions and backend enforcement addresses the technical root cause.

### 15.2. Verifiable remediation steps

1. Record the exact operation, permissions, and conditions observed in an authorized environment.
2. Bound the scope of potentially affected roles, tenants, and versions.
3. Determine the legitimate permissions helpdesk actually needs; fix backend enforcement points per approved policy.
4. Test under-privileged users, missing proof, cross-purpose actions, and approval branches if present.
5. Verify impacts on existing MFA, lost authenticators, and sessions per the flow's policy.
6. Update evidence and conclusions for web, mobile, and helpdesk; untested parts must be explicitly recorded.

The goal is not to turn all rows green as quickly as possible. The goal is for each conclusion to reflect verified behavior within the declared scope.

## 16. Common mapping mistakes that create a false sense of security

| Mistake | Why the conclusion fails to hold | How to fix |
| --- | --- | --- |
| Listing standard name without version or requirement ID | Impossible to know what the team evaluated | Record source, version, requirement, and applicability conditions |
| One happy-path test representing all flows | Does not test permission boundaries or alternative paths | Add negative tests and recovery path inventory |
| Provider configured so control is assumed effective | Configuration may target wrong tenant or go unenforced | Cross-check deployment and observe behavior |
| Validly signed token assumed anti-replay | Signature does not itself limit consumption count | Verify state, context, and concurrent contention |
| Alert sent so account assumed protected | Detection does not itself revoke adversary access | Assess notification, response, and sessions separately |
| Vendor has a report so entire integration is inherited | Report does not cover application config and code | Establish shared responsibility and test what you enforce |
| Collecting more documents makes compliance easier to prove | Increases sensitive data and management liability | Lock down purpose, necessity, and decision evidence |
| No evidence so marked `not applicable` | Confuses missing evidence with non-applicability | Mark unassessed or gap with rationale |
| All rows assigned the same expiration date | Obscures differences between changes and evidence scope | Define re-evaluation triggers per control type |

## 17. Self-check questions

**Question 1:** Password reset via web passes all selected tests. Helpdesk has not been tested. Can we conclude RC-04 is satisfied for the entire product?

No. The conclusion can be bounded to the web flow, release, and tested conditions. Helpdesk is an out-of-coverage scope lacking evidence; it must be assessed before broadening the conclusion.

**Question 2:** A source requirement mentions the capability to terminate sessions; the organization chooses to automatically revoke all sessions during suspected-compromise recovery. How should the mapping record this?

Preserve the meaning and conditions of the source requirement; record the auto-revocation policy as a separate internal decision. Test both the capability cited by the source and the additional behavior committed by the organization, without turning the addition into a quote of the source.

**Question 3:** Two requests using the same grant both return success. Is this definitely a replay bug?

Not enough data. Check whether they created two effective transitions or merely returned the same idempotent result. Evaluate based on business invariants, durable state, and granted permissions.

**Question 4:** A test report file has a checksum and is stored in a read-only location. Does that prove the control operates effectively?

Not yet. It supports checking file integrity, but provenance, scope, test methodology, deployment configuration, and operational data matching the claim are still required.

**Question 5:** The system has email OTP and document checks at helpdesk. Can a NIST assurance level be assigned to the whole recovery flow?

Assurance level cannot be inferred from the names of two mechanisms. Account models, policies, corresponding requirement conditions, and execution evidence must be established; undetermined parts must remain unassessed.

## 18. Deliverables of a good mapping effort

A recovery control mapping record is ready for handoff when a reader can identify scope, requirement sources, recovery path catalog, risks, controls, owners, enforcement points, test plans, evidence, and bounded conclusions. Gaps and exceptions must have explicit statuses rather than being hidden in general notes.

Before using the record to support decisions, check these final questions:

- Are any recovery paths or support tools missing from the inventory?
- Can every conclusion trace back to version-accurate requirements and evidence?
- Do tests verify effects on MFA, passkeys, and post-recovery sessions?
- Are vendor-enforced controls and application-responsible parts clearly separated?
- Is data used as evidence protected and limited by purpose?
- Will a policy or deployment change alert someone that the record needs re-evaluation?

The value of mapping lies in the ability to explain and verify each account protection decision. A clean table is only useful when it guides the reader to the exact behavior, exact evidence, and exact limits of what has been confirmed.
