# Knowledge proofing deprecation — Phasing Out Personal Q&A for Account Recovery

A legacy service allows users to answer school name, former address, or invoice details to reset passwords and remove MFA. When the service adds passkeys or recovery codes, the old Q&A path may still exist in mobile apps, APIs, or support workflows. An attacker only needs to find one path still accepting answers to continue bypassing the newer protections.

**Knowledge proofing deprecation** is the controlled process of stopping reliance on personal Q&A evidence, migrating users to appropriate options, and eliminating remaining privilege-granting paths. The work spans policy, backend, in-flight cases, support tools, stored data, and user experience.

## 1. Distinguishing deprecation, disabling authorization, retirement, and deletion

In the software lifecycle, a feature can be marked deprecated while still running. For recovery, that state is insufficient if the feature can still grant account control.

| Concept | Meaning in this lesson | What is not yet guaranteed |
| --- | --- | --- |
| Deprecate | Announce phase-out, stop new rollouts, and define a migration roadmap | Old privilege-granting paths have been blocked |
| Disable authorization | Q&A results no longer satisfy requirements to grant recovery authority | Legacy code, integrations, and old data have been cleaned up |
| Retire | Remove from user flows, disconnect integrations, and end method support | All data copies have passed retention periods |
| Delete data | Delete data with no remaining retention purpose per defined policy | Users already have appropriate new recovery options |

For example, hiding the "security questions" item from settings only changes the UI. If the legacy endpoint still accepts answers and issues reset tokens, authorization has not been disabled.

The scope of this lesson is KBA/KBV based on knowledge about a user's personal life or history. Retiring that mechanism does not mean deleting passwords, random recovery codes, or profile attributes that still serve a legitimate business purpose.

## 2. Why Q&A mechanisms must be phased out

Personal answers have inherent limits that UI changes cannot fix:

- Can be known by relatives, colleagues, or shared-service users.
- Can appear in data breaches, emails, and compromised records.
- Can have low entropy, even when the question sounds very private.
- Hard to rotate once exposed: users cannot change their hometown like rotating a recovery code.
- Can be reused across multiple services.
- Can be misremembered or written differently by legitimate users years later.

Asking more questions does not create independent authentication factors. Asking a new detail from an invoice is also not independent of the mailbox if the attacker already read that invoice.

NIST SP 800-63-4 does not consider KBA based on answers assumed known only to the user an acceptable secret for digital authentication within its guidance scope. [NIST SP 800-63-4, Authenticators](https://pages.nist.gov/800-63-4/sp800-63.html#authenticators)

For identity verification, NIST SP 800-63A-4 does not allow KBV or KBA. When referencing older documents, check the edition instead of carrying conditions from a prior version into the current one. This is a requirement of the guideline, not a claim that all services face identical legal obligations. [NIST SP 800-63A-4, Identity Verification Methods](https://pages.nist.gov/800-63-4/sp800-63a.html#identity-verification-methods)

OWASP explicitly notes its guidance on choosing security questions serves legacy purposes. Examples of "better questions" in that document should not be interpreted as a reason to deploy a new KBA system. [OWASP Choosing and Using Security Questions](https://cheatsheetseries.owasp.org/cheatsheets/Choosing_and_Using_Security_Questions_Cheat_Sheet.html)

## 3. Inventorying everywhere legacy evidence can grant authority

A migration roadmap must start from the impact of Q&A outcomes. Do not just look for the table storing questions or the account settings page.

| Surface | Examples to identify | Privileges that could be affected |
| --- | --- | --- |
| Web and mobile apps | Forgot password, lost phone, no passkey screens | Password reset, opening new-factor enrollment branch |
| Legacy APIs | Answer-submission endpoints, old SDKs, routes still forwarded by gateways | Issuing recovery tokens despite UI removal |
| Recovery decision engine | Point-summing rules or `verified` flags from KBA | Compensating for missing mandatory evidence |
| Manual support | Call scripts and case-approval buttons | Changing email, removing MFA, or resetting recovery methods |
| External providers | Challenges, callbacks, and cached results | Recording a stale outcome as valid evidence |
| Asynchronous processing | Pending jobs, retries, queued events | Completing a case after the cutoff time |
| Tokens and sessions | Issued reset tokens, restricted sessions, or recovery login sessions | Continuing to exercise authority derived from a retired method |
| Fallback workflows | Fallback when providers or new methods fail | Automatically re-enabling KBA during operational incidents |

Every path should have an owner, policy enforcement point, and final executable action. A crucial question is: "If the requester answers right, which component is permitted to modify the account?"

Watch out for generic field names like `identityVerified`, `supportApproved`, or `riskPassed`. If they can receive values from multiple sources, determine the true source before treating a case as meeting recovery requirements.

## 4. Choosing replacement options before migrating users

No single replacement fits every account. Risk level, registered authenticators, prior verified identity, and loss scenarios all affect the decision.

| Situation | Migration direction to consider | Limits to preserve |
| --- | --- | --- |
| User still has an eligible authenticator | Require appropriate authentication to set up extra factors or recovery codes | An open session is not automatically enough for sensitive actions |
| User has pre-issued recovery codes | Use code-verification workflow per account policy | Do not merely ask whether the user remembers receiving a code |
| Established recovery contact exists | Use defined mechanism for that contact type | Do not accept an arbitrary new address supplied by the requester |
| Account has been identity-proofed | Consider repeated identity proofing and matching prior binding | An ID with a matching name does not itself prove account ownership |
| User has no eligible option remaining | Route to support or an exception workflow with clear evidence and scope | Do not use personal questions as the default fallback path |

NIST SP 800-63B-4 describes recovery categories such as pre-stored codes, issued codes, recovery contacts, and repeated identity proofing. Eligibility depends on account and assurance level; they are not always interchangeable options. [NIST SP 800-63B-4, Account Recovery](https://pages.nist.gov/800-63-4/sp800-63b.html#account-recovery)

A particular migration risk is letting someone who only passed KBA immediately register a new passkey. The new secret could then be bound to the attacker. From that point on, the service sees a valid cryptographic factor while the party initially issued the factor was wrong.

Therefore, **setting up replacement options must be protected by independent, eligible evidence**. Do not use the mechanism being retired to approve its own replacement.

## 5. A migration roadmap with explicit states

The model below is a design example, not mandatory state names from a standard:

```mermaid
flowchart TD
    A[Identify existing KBA and KBV paths] --> B[Stop new enrollment]
    B --> C[Block Q&A results at authorization points]
    C --> D[Migrate users to eligible options]
    D --> E[Remove legacy APIs, integrations, and workflows]
    E --> F[Delete data per retention policy]
    F --> G[Prevent the method from being re-enabled]
```

Steps can be rolled out concurrently. Once a KBA path is confirmed to allow password resets or MFA removal with insufficient assurance, do not wait for user migration percentages to hit an attractive target before blocking that privilege-granting path.

### 5.1. Stop creating new obligations

Stop asking new users to enroll security questions. Stop presenting them as a way to strengthen account protection. Stop creating new provider challenges for purposes removed from policy.

Signed-in users can be guided to set up additional recovery options. Setup must require authentication suited to the action, address session-compromise risk, and notify via established channels per policy.

Do not require re-entering old answers to "confirm deleting questions". Once a user has completed an eligible authentication step, old questions do not need their control role revived just to finish migrating.

### 5.2. Block at authorization boundaries

The backend must remove KBA/KBV from accepted evidence types for defined recovery operations. UIs and APIs return migration guidance, yet the final constraint must live where sensitive authority is issued or consumed.

Do not allow workarounds such as:

- High KBA scores lowering requirements for other evidence.
- Support agents selecting "verified" after asking the old question set.
- Mobile apps calling a previous-version endpoint to complete recovery.
- A provider returning `PASS` and a callback automatically triggering passkey enrollment.
- A timeout or fallback branch returning a default allow state.

### 5.3. Migrate by cohorts without keeping weak paths

Guidance, UIs, and support can roll out by user cohort to manage load. However, cohorting should not preserve KBA authorization capability for unmigrated cohorts.

Cohorts without suitable options yet must route to the designed support branch. They may have to wait or supply additional evidence; this should be clearly explained rather than solved with an unbounded Q&A exception.

## 6. Policy versions and in-flight cases

A policy change does not affect only requests created after deployment. Prior cases, callbacks, and tokens may still be active.

Each recovery case should record the method, evidence source, timestamp, and applied policy version. These details let the service re-evaluate cases when a method is retired.

| Existing artifact | Handling in the illustrative design |
| --- | --- |
| Unanswered Q&A challenge | Close challenge and guide toward still-supported methods |
| Answered challenge before authorization | Do not use that outcome to satisfy new recovery requirements |
| Late-arriving callback | Authenticate source for safe handling, but grant no authority from disabled method |
| Unused token based solely on KBA | Revoke or reject at consumption; require eligible method |
| Case holding both KBA and other evidence | Evaluate remaining evidence under policy; do not assume the whole case is automatically valid or invalid |
| Legacy result with only a `verified` flag | Do not guess the source; require additional grounding before sensitive actions |
| Session issued via weak recovery | Handle by session origin and risk assessment, including potential compromise |

It is unnecessary to revoke every token or log out every user merely because a policy version name changed. Impact scope should follow method, evidence provenance, and actual risk. Conversely, sessions previously created via KBA must not be treated as strong enough to self-approve migration to new authenticators.

If an account change already completed before blocking the method, revoking unused tokens cannot undo it. Where takeover indicators exist, handle the incident, registered authenticators, and related sessions through appropriate procedures.

### 6.1. Avoiding race conditions at policy cutover

For example:

1. A KBA job is processing under the old policy.
2. The service stops accepting KBA to remove MFA.
3. The old job returns success.
4. If the worker checks only the success result, it may issue a token after the cutoff time.

To prevent this, the authorization component must re-check the method against the policy in effect at grant time. The grant-consuming component must also be able to reject revoked or no-longer-eligible authority.

Checking and writing sensitive changes require transaction bounds or equivalent concurrency controls. Reading a stale cached flag and proceeding to modify the account can leave a gap right when policy changes.

### 6.2. Example authorization-disabling policy

The JSON block below is server-managed illustrative configuration, not a payload accepted from clients:

```json
{
  "policyVersion": "recovery-demo-v8",
  "legacyKnowledgeProofing": {
    "allowNewEnrollment": false,
    "allowNewChallenge": false,
    "acceptAsRecoveryEvidence": false,
    "acceptLateResultForAuthorization": false
  },
  "migration": {
    "requireIndependentEvidenceForNewMethod": true,
    "fallbackToKnowledgeProofing": false
  }
}
```

Do not turn off `allowNewChallenge` alone while leaving `acceptLateResultForAuthorization` active. Already-created challenges can still become authorization paths. Likewise, correct config is insufficient if a legacy service ignores it or holds direct account-modification rights.

## 7. Migrating users and support workflows

Notices should describe the change, actionable steps, and valid support paths. Never include old answers in emails to "remind users of registered information".

Example in-account notice after signing in:

> The service no longer uses security questions for account recovery. Please set up a supported recovery option in Security settings. Setup may require re-authentication. If you have lost access to your sign-in methods, use the service's Account Recovery workflow.

This is a sample message for the lesson, not a notice sent to real users.

Points to maintain in the migration experience:

- Clearly indicate which options fit the current account state.
- Distinguish users who can still sign in from those who have lost all factors.
- Never ask users to send passwords, OTPs, or old answers to support agents.
- Provide accessible instructions when users cannot use a specific device or channel.
- Avoid pre-verification notices that reveal whether an account exists or which options it has configured.

Support scripts must also change. Agents must not replace preset questions with improvised ones like workplace or relatives' names and approve cases by gut feel.

If exception workflows exist, specify evidence types, action scope, authorized personnel, and audit logging. "The customer is in a hurry" is not a new recovery method.

## 8. Disconnecting integrations and handling answer data

Stopping use of evidence does not mean keeping data indefinitely. Answers can continue causing harm if leaked, because users may have reused the same data elsewhere.

### 8.1. Identifying what must be cleaned up

Data categories to review include:

- Questions, answers, normalized variants, and answer hints.
- Hashes, salts, and comparison data serving the legacy mechanism.
- Open challenges, cached outcomes, and KBA-only tokens.
- Content in tickets, conversation transcripts, or data exports.
- Backups, analytics copies, and data held by providers.

Hashing does not automatically render data harmless. Answers with small value domains can still be guessed if an attacker obtains hashes. There is no need to decrypt or recover answers in order to delete them from stores whose purpose has ended.

Removing KBA does not automatically require deleting date of birth or address from all systems if those attributes still serve another valid business purpose. Data used for Q&A mechanisms must be distinguished from profile attributes governed by separate policies.

### 8.2. Retaining minimal operational evidence

It may be necessary to retain that an account was migrated, cutoff timestamp, removed method, and reason code. Typically, verbatim answers do not need to be kept to prove the migration event.

If a record has a separately defined retention requirement, scope the data, authorized viewers, and duration accordingly. Retention exceptions must not turn into exceptions to keep using answers for authorization.

For backups that cannot be edited per record, set expiration schedules and re-apply deletion state upon restoration. Restoring an old database backup must not resurrect retired questions, endpoints, or recovery privileges.

### 8.3. Terminating provider integrations

Stop creating new challenges, revoke unneeded integration credentials, and confirm data deletion at the receiving party. During connection shutdown, handle late callbacks within bounds and avoid logging full answers on errors.

Do not keep the provider as a silent fallback when a new method fails. If the replacement service is unavailable, switch to an accepted backup option or inform users the request cannot be completed yet; never re-enable the weak route automatically.

## 9. Measuring to detect leftover privilege-granting paths

The rate of users removing questions from profiles does not prove KBA lost recovery-granting power. Signals are needed at authority issuance, authority consumption, and support paths.

| Metric or evidence | What to interpret accurately |
| --- | --- |
| Count of recovery grants with KBA/KBV provenance after cutoff | Must no longer occur in prohibited scope; any occurrence requires investigation |
| Requests to legacy endpoints | May still come from old clients or API scanners; confirm they no longer grant authority |
| Rejected KBA callbacks or jobs | Shows legacy traffic remains; does not mean every request is an attack |
| Users with eligible recovery options | Distinguish configured options from still-usable, policy-compliant options |
| Cases needing support after migration | Use to improve guidance and support capacity, not to relax evidence requirements |
| KBA data remaining in stores | Track actual retention footprint, including providers and backups |

Do not put answers or question contents into metric labels. Method codes, policy versions, client types, and non-PII outcomes suffice.

If the system does not record provenance of recovery authority, a zero count may merely reflect a lack of observability. Fix the provenance gap rather than declaring completion.

## 10. Illustrative scenario of the phase-out process

Suppose a service has three KBA paths: web forgot-password, legacy mobile API, and support tools. This is a fictional scenario for design analysis.

### Initial phase: new UI while legacy authority remains

Web removed the question screen and encourages creating passkeys. The mobile API still issues reset tokens on right answers. Support agents also have an MFA-removal button after a phone call.

The service has not disabled KBA authorization. Users with passkeys can still suffer account takeover through the old recovery branch.

### Authorization-blocking phase

The authorization component stops accepting KBA as evidence. Legacy endpoints no longer issue tokens; support tools cannot use Q&A results to remove MFA. Unused KBA-only tokens are canceled or rejected on consumption.

A late-arriving successful callback is handled solely under integration-shutdown policy. It does not move the case into an authorized state.

### User-migration phase

Users with remaining eligible authenticators are guided to re-authenticate and set up recovery options. Users who lost access are routed to supported methods or justified exception workflows.

Users passing old questions are not allowed to enroll a passkey directly. Doing so would package a weak approval into a seemingly trustworthy new credential.

### Completion phase

The service removes unused routes and integrations, updates support docs, completes policy-based data cleanup, and enforces constraints so older software versions cannot re-enable the method.

Recovery completion rates may shift during migration. Operations teams should investigate causes such as confusing guidance, missing options, or higher support load—never using a dip in completion rate as grounds to automatically restore KBA.

## 11. Exit criteria and rollback principles

A deprecation plan can be considered complete within its defined scope when:

1. No new enrollments or new challenges occur for the retired purpose.
2. KBA/KBV results cannot grant authority, compensate for missing evidence, or bypass through support to alter accounts.
3. Affected cases, tokens, callbacks, and sessions have been handled according to provenance and risk.
4. Users have guidance and handling options suited to their account state.
5. Legacy integrations, access permissions, and data have been cleaned up or given defined retention bounds.
6. Backup restores, software rollbacks, or provider outages do not automatically re-enable the method.

A rollback may fix a confusing UI, expand support capacity, or repair bugs in a new method. It should not restore KBA authorization capability just to bring success rates back to prior levels.

If an older application build is redeployed, authorization-disabling constraints must still be enforced at the access-control layer. That protective configuration must have proper governance and change auditing—not exist solely as a temporary frontend flag.

Successfully retiring knowledge proofing means all recovery authority rests on still-accepted methods with clear provenance. Removing the question screen is only one part of that outcome.
