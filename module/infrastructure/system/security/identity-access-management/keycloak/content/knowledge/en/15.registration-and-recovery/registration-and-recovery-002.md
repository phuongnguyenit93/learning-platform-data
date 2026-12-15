# Verifying Email Before Granting Full Access

A user can enter a syntactically valid email address without controlling that mailbox. If the system immediately grants full functionality, data and notifications may be sent to the wrong party, recovery paths may be unusable, or an account may be created under someone else's address.

Email verification establishes a checkpoint between **declaring an address** and **trusting that the user has proven control of the address according to the chosen workflow**. In Keycloak, this involves email state, the Verify Email policy, required actions, verification links, and how applications enforce permissions after login.

This lesson focuses on designing full access after verification, applicable to a centralized identity platform and integrated applications across any language.

## 1. What does a verified email prove?

In OIDC, `email_verified=true` indicates that the provider has taken affirmative steps to determine that the address was controlled by the user at the time of verification. The exact mechanism depends on the trust framework. The claim does not mean mailbox control will persist forever. [Definition of email_verified in OIDC Core](https://openid.net/specs/openid-connect-core-1_0.html).

Keep the following boundaries in mind:

| Conclusion | Can it be inferred solely from a verified email? |
|---|---|
| The address passed a trusted verification process | Yes, within the scope of that process's meaning |
| The user's legal identity matches the declared name | No |
| The user is a current employee of an organization | Not automatically |
| The account has completed MFA | No |
| The user has roles or permissions for all resources | No |
| The mailbox still belongs to the same person at a later time | Not guaranteed |
| Two accounts sharing the same email are definitely the same subject | No |

An email domain can be an additional business condition, but controlling an address under that domain does not replace any required membership, invitation, or organizational relationship checks.

Email verification is one condition in an access policy, not a broad administrative privilege.

## 2. Define "full access" in terms of concrete capabilities

If a requirement merely states "do not allow use if unverified," components may interpret it differently. Explicitly list which actions are allowed and which are not yet allowed.

Example for a learning portal:

| Capability | Before verification | After verification |
|---|---|---|
| View public content | May be allowed | May be allowed |
| View verification instructions | Must be allowed via appropriate path | No longer a waiting step |
| Resend email within limits | May be allowed under protection mechanisms | According to account needs |
| Fix a mistyped address | Appropriate path available | Requires protected email change workflow |
| Enroll in private courses | Not allowed under sample policy | Must also check permissions and other conditions |
| Submit content, invite others, or export data | Not allowed under sample policy | Not automatically granted; depends on permissions |
| System administration | No | Not automatically granted merely from email verification |

This is a sample policy, not a default Keycloak configuration. Each product must define its own capabilities and enforcement points.

### Two architectural patterns to distinguish

**Blocking login completion at Keycloak:** the user must complete Verify Email before receiving a normal login result for the application on the policy-enforced path. Keycloak's pages handle waiting, resending, or continuing the action.

**Providing a limited onboarding experience:** the system has its own limited permission or session model that only permits actions needed to finish onboarding. This model requires dedicated client, flow, and backend design; do not assume you can enable Verify Email realm-wide and still receive a normal unverified login session.

Clearly choosing one pattern avoids expecting Keycloak to block the result while writing an application that relies on tokens that flow will not issue.

## 3. Baseline flow when Keycloak requires Verify Email

```mermaid
sequenceDiagram
    actor U as User
    participant A as Application
    participant K as Keycloak
    participant M as Email system
    U->>A: Start registration or login
    A-->>U: Redirect to Keycloak
    U->>K: Provide required data and evidence
    K->>K: Determine email does not meet policy
    K->>M: Send verification link
    K-->>U: Waiting page to complete action
    U->>M: Open email
    M-->>U: Email containing link
    U->>K: Follow link and supported confirmation step
    K->>K: Check action permission and update state
    K-->>U: Continue or prompt restart depending on context
    U->>A: Return with valid protocol result when eligible
```

Keycloak documentation describes Verify Email as a required action that sends a verification link and only lets login proceed once the workflow is completed. [Keycloak Verify Email](https://www.keycloak.org/docs/latest/server_admin/).

These milestones must be distinguished:

```text
Account created
≠ email sent
≠ email delivered to mailbox
≠ user opened email
≠ verification workflow completed
≠ user has all application permissions
```

Do not set `emailVerified=true` just because SMTP returned success. Mail transmission and proving control of the address are two distinct events.

## 4. Configure the Keycloak policy with the right scope

An implementation must verify the following configuration areas in the selected realm:

1. Email is required in the relevant onboarding contexts and checked for proper syntax.
2. The realm has a working outbound email configuration.
3. The Verify Email policy is enabled for the login paths to protect.
4. The Verify Email required action is available and applied according to the policy mechanism.
5. User creation, broker, import, or admin paths do not unintentionally mark emails as verified.

In the Admin Console, mail sending settings belong to the realm's Email configuration; depending on version, the Verify Email policy sits under the realm's login or email settings. Cross-check option names against the running version rather than copying screenshots from an older release.

### Do not confuse enabling an action, default action, and realm policy

| Configuration | Meaning to verify |
|---|---|
| Action enabled | Provider for the action is available |
| Required action assigned to a user | Specific account has a pending obligation to fulfill |
| Default action for new users | Applied by default across supported user creation paths |
| Realm Verify Email | Verification policy evaluated on relevant authentication paths |
| Email Verified flag | Address status currently trusted according to the managed source |

Setting an action as default does not act as a retroactive campaign for all existing accounts. Enabling a provider also does not prove the entire login policy is configured.

For accounts that already hold application sessions or tokens before a policy change, create a separate plan to bring them into compliance. A configuration change does not automatically revoke already-issued token copies.

### Test actual account creation paths

Self-registration, admin-created accounts, API creation, and first broker login may have different contexts. Test each path used by the product, especially cases with default roles or automated business permission grants.

## 5. Permission restrictions must be enforced on a trusted side

If the requirement is "unverified users cannot enroll," the check must live where enrollment is processed or in an appropriate server-side protection layer. Hiding the Enroll button alone does not block direct requests.

Access decision pseudocode:

```text
principal = verify authentication credentials per appropriate protocol
check issuer, audience, and baseline conditions

if capability requires verified email:
    read status from trusted source per contract
    if status does not meet requirement:
        do not perform operation
        return response guiding user to complete verification

check roles, resources, and other business conditions
perform operation if all conditions pass
```

This is responsibility logic, not a token verifier meant to replace standard libraries.

### If using the email_verified claim

Only trust the claim after the token or protocol result has been verified for the right issuer and context. A boolean field in a request body, localStorage, or a client-submitted field is not proof.

Verify which mapper/client scope actually provides the data where the backend/API consumes it. Having a claim in the ID token does not mean every access token carries the same claim. Some architectures may need another properly designed trusted server source.

If a capability requires proof and the claim is missing, do not assume missing means true. Also distinguish a missing claim caused by issuance configuration from an address that is genuinely unverified during diagnosis.

### Email is not a stable identity key

Use the appropriate issuer and subject to link identity to application data. Email can change and should not be used as a unique key to auto-merge accounts or transfer data ownership.

Even a verified email does not justify skipping the account-linking workflow when encountering another account with the same address.

## 6. Verification links are time-limited action capabilities

Anyone holding the link may exercise the capability the system attaches to that link. Therefore, protect it in emails, proxies, logs, and processing.

A design must define:

| Property | Question to verify |
|---|---|
| Account | Which user and realm does the link belong to? |
| Target address | Which address does it verify, and is it still the requested address? |
| Expiration | After the allowed window, how does the system behave? |
| Reuse | Does reopening the link cause unintended side effects or misconfirmation? |
| Multiple requests | How does resending or changing the address affect old links? |
| Redirect | Can it be altered to return to an unauthorized destination? |
| Browser context | How are opening in the same tab, another tab, or another device handled? |

Use Keycloak-supported workflows and action tokens. Do not replace them with an endpoint like `/verify?userId=...` that blindly sets the verified flag from a parameter without validating action authorization.

### Do not log full links

URLs can contain credential-like authorization data. Access logs, error trackers, email analytics, and traces must be reviewed to avoid creating unnecessary copies.

The system can log a protected transaction ID, action type, outcome, and timestamp. It does not need to retain the full verification token to know whether the user completed the step.

### Resending must not rely on assumptions

Do not assume every click of Resend invalidates all previous links, or that all old links always remain valid. Check actual behavior on the deployed version and workflow, especially after the target address changes.

The security requirement is that an old link must not be usable to mark a new, unproven address as verified.

## 7. Email changes must keep the address and status paired correctly

Verified status belongs to a specific address and verification result, not a permanent badge on the account regardless of what the email is.

Typical mistake:

```text
Old address verified
        ↓
User changes to new address
        ↓
Application keeps verified=true without re-evaluating
```

Keycloak provides an Update Email workflow with the `UPDATE_EMAIL` action. When verification is required, the documentation describes sending a link to the new address and only updating the email after confirmation; email changes also have re-authentication policies. [Keycloak Update Email workflow](https://www.keycloak.org/docs/26.5.7/server_admin/index.html).

Do not directly overwrite the email via an application API while copying over the existing verification status. If multiple management sources exist such as IdP, user federation, and Admin API, define which source is authoritative for updating that pair of fields.

### Existing sessions and tokens

An already-issued token may still contain the old email and old status. Verifying or changing an address does not automatically rewrite tokens already held by applications.

Align on:

- How do applications fetch fresh data?
- Which actions are permitted based on a still-valid snapshot?
- When must current state be checked from a server source?
- Must sessions be terminated or refreshed in sensitive change scenarios?

Do not blindly hit Keycloak admin endpoints on every request, nor treat old tokens as permanently current account data. Base the choice on sensitivity and access architecture.

## 8. Emails from external IdPs and the Trust Email setting

When federating identity providers, the verified state may come from upstream rather than an email sent by Keycloak.

Evaluate:

- Does the provider check control over the email?
- Does it emit verification data via the protocol?
- Is the data verified from the right issuer?
- When email changes upstream, how are local status and data synchronized?
- Is a mapper forcing verified to true regardless of source data?

Keycloak has a Trust Email setting and handles claims like `email_verified` from OIDC IdPs according to configuration and sync settings. Therefore test true, false, and missing claim cases rather than assuming logging in through an IdP always proves the email is verified. [Trust Email in Keycloak identity brokering](https://www.keycloak.org/docs/latest/server_admin/).

Trust Email is a trust-source decision. It should not be enabled merely to skip an inconvenient screen without understanding the provider's policy.

For multi-tenant or multi-organization systems, verify IdP provenance and membership separately from email verification. A verified address does not allow a user to join any tenant simply by changing a display domain.

## 9. Mail operations are part of the access path

If the product requires verification before full access, email failures can stall onboarding. Test end-to-end, not just the Test SMTP button.

| Operational point | What to observe |
|---|---|
| SMTP connectivity | Can the Keycloak server send in the real environment? |
| Channel protection and SMTP credentials | TLS configuration, permissions, and proper secret storage |
| Sender address | Users recognize the source and have a support path |
| Templates | Realm/product name, instructions, and links using the right public hostname |
| Deliverability | Latency, rejected mail, spam folders, and transient errors |
| Resending | Rate-limited to prevent unintended mass mailings |
| Observability | Distinguish send requested, send succeeded, and verified |

Hostnames in emails must point to where users actually access the service. Do not let links use an internal container name or an address different from Keycloak's public configuration.

Do not "fix" an SMTP outage by bulk-marking users verified manually. That changes the security meaning of the policy. If an exception support path exists, it requires evidence, authorization, and logging per dedicated policy.

### Mitigate onboarding abuse

Open registration can be used to create many unverified accounts or send mail to other people's addresses. Appropriate controls are needed for registration rate, resend rate, transaction volume, and resources provisioned before verification.

An account may already exist in the identity store while verification is incomplete. Therefore, review quotas, default roles, and resources allocated at account creation. Do not pre-provision expensive resources or full permissions solely because the user record has been created.

## 10. User experience must accurately reflect state

A clear waiting page should state:

- The address pending verification in an appropriately masked form.
- What to do next.
- How to resend within limits.
- How to correct a mistyped address through a protected workflow.
- How to restart if the link or session has expired.
- A support channel if mail does not arrive.

Do not show a "verified" message merely because the user returned from an email app. Only state from a verified server process determines the outcome.

Opening the email on another device may verify the address without automatically completing the application session on the original device. The page should guide the user according to supported behavior—such as returning or starting a fresh login—rather than asking users to copy internal URLs across browsers.

Some email systems automatically scan links. Test the confirmation flow with supported email infrastructure to distinguish automated fetches from workflow completion actions. Do not treat "link opened" analytics from a mail provider as proof that the user verified the address.

## 11. Full-access testing matrix

| Scenario | Result to prove |
|---|---|
| New user, unverified email | Does not gain full access via blocked paths |
| SMTP sends successfully but link not clicked | Status is still not treated as verified |
| Valid link completed | Correct address/account is verified |
| Expired link | No unauthorized state update, appropriate path to continue |
| Reopening completed link | Causes no wrong side effects or identity changes |
| Multiple resends | Rate limits work and old-link behavior is clear |
| Email changed before using old link | Old link does not mistakenly verify the new address |
| Another account uses link data | Does not mistakenly update another account or realm |
| Login from another device/tab | Verification outcome and session are handled properly in each context |
| Client calls API directly while unverified | API does not rely on UI button hiding |
| Missing or client-asserted claim | Not trusted as server evidence |
| Old token after email change | Behavior matches snapshot and current-state check policy |
| IdP returns true, false, or missing claim | Status follows trust source and configuration |
| Pre-existing accounts before policy change | Plan and enforcement results are verified |
| Admin/import marks verified | Only authoritative sources with proper evidence can do so |
| Verified user lacking roles | Does not automatically receive business permissions |

Criteria should be observed on both Keycloak and application resources. Merely viewing the Email Verified flag in the Admin Console does not prove all APIs blocked access beforehand or received updated data afterward.

If a report uses the outcome "not logged in," clarify whether login at Keycloak did not finish or whether the application has a limited onboarding state. The two models are tested differently.

## 12. Diagnosing common failures

| Symptom | Points to check |
|---|---|
| No verification prompt | Realm policy, provider, IdP verified source, and actual flow |
| Mail does not arrive | SMTP, hostname/template, delivery errors, and send rate limits |
| Link opens but app status does not change | Authentication transaction, token snapshot, and session refresh mechanism |
| Email changed yet permissions not re-evaluated | Email change workflow and the data source the API reads |
| One account creation path skips verification | Admin/import/broker and that path's mappers |
| UI blocks action yet API still works | Missing enforcement point in backend/API |
| Different users with same email auto-linked | Identifier rules and account linking |
| Resend breaks across multiple tabs | Transaction state, link lifecycle, and callback |

Email verification achieves its goal when full access depends on status confirmed by a trusted source, that status is bound to the exact current address, and all relevant access paths enforce the policy. Sending an email is only a transport step; the protective boundary lies in the system withholding conditional actions until the workflow is genuinely complete.