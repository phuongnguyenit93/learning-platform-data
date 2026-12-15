# Terms of Use and Appropriate Required Actions

Within the **Registration and Recovery** chapter, a successfully created account is not enough to conclude the account is ready to use the service. The user may not yet have verified their mailbox, configured an additional authentication method, or accepted applicable terms. Keycloak provides **required actions** to insert missing tasks into the authentication journey.

This lesson falls within `SECURITY_IDENTITY_ACCESS_MANAGEMENT_KEYCLOAK`: designing centralized identity policies across multiple applications, login methods, and user groups. Examples apply to web apps, mobile devices, and OIDC or SAML systems; they do not depend on an application's programming language or framework.

After this lesson, learners should be able to:

- Distinguish terms of use, privacy notices, client consent, and account security requirements.
- Select required actions based on account state and risk level.
- Place acceptance steps at registration or login without creating pointless loops.
- Design re-acceptance when terms change, including evidence and existing sessions.
- Verify paths through external IdPs, account recovery, and multi-tenant environments.

## 1. Four decisions to keep separate

A screen full of checkboxes often hides several distinct decision types. Before configuring Keycloak, define what each decision means.

| Component | Question to answer | Example |
|---|---|---|
| Terms of use | Does the user accept the service conditions? | Accept learning platform terms version `2026-11` |
| Privacy notice | What information is provided about data processing? | Notice covering purpose, retention period, and contact point |
| Client consent | Which data and access scopes may a client receive or use? | Partner application requesting profile details |
| Security required action | Which step must the account complete before continuing? | Email verification, replace temporary password, enroll OTP |

Do not infer that a user agreed to marketing emails simply because they accepted terms of use. Likewise, granting access consent to a client does not prove the user read and accepted a specific terms document.

Every consent request must tie to an explicit purpose. Optional choices, such as newsletters, should maintain independent state and never become mandatory merely because they appear on the registration page. Which items require acceptance, notice only, or revocability must be defined upfront by policy owners; the IAM team faithfully implements those decisions.

## 2. Where do required actions sit in the authentication journey?

Think of a required action as a pending task waiting to be completed by the account. There are three independent questions:

1. **Availability:** is the action type enabled in the realm?
2. **Applicability:** is this account required to perform the action?
3. **Completion:** have the action's success criteria been met?

Enabling an action type does not mean every user immediately sees that screen. Setting it as default for new users is also not a rollout plan for all existing accounts. In Keycloak, action types are configured under **Authentication → Required actions**; the UI may vary slightly across versions. Inspect the deployed version rather than copying screenshots from another release. [Keycloak Administration Guide](https://www.keycloak.org/docs/latest/server_admin/).

Conceptual flow for an interactive user:

```mermaid
flowchart TD
    A[Application starts login] --> B[Authenticate identity at Keycloak or IdP]
    B --> C[Evaluate policy and missing steps]
    C --> D{Mandatory action present?}
    D -- Yes --> E[Display and process action]
    E --> F{Validly completed?}
    F -- Yes --> C
    F -- Rejected or failed --> G[Journey into application not completed]
    D -- No --> H[Complete login response to application]
```

This diagram shows business decisions rather than locking internal ordering of every flow. Self-service registration can collect acceptance right on the form, whereas pre-provisioned accounts may complete the action on subsequent login.

Nor is a required action a license to access data. A user who completes all actions still needs appropriate roles, groups, or authorization policies. Conversely, holding an administrative role is never a reason to skip account-protection steps.

## 3. Select actions from the risks to address

Display names in the table are common actions. Do not enable all of them just to make the policy appear strict.

| Action | When is it useful? | What to verify before applying |
|---|---|---|
| Terms and Conditions | Service terms acceptance is required | Which content, which version, and for whom |
| Verify Email | Mailbox serves as contact or recovery channel | Mail sendability and reliability of email source |
| Update Password | Temporary password or forced password rotation | Whether password lives in Keycloak or an external IdP |
| Configure OTP | OTP enrollment needed as an additional factor | Supported devices, user support, and recovery paths |
| Update Profile / Verify Profile | Profile incomplete or non-compliant | Require only needed data; verify profile settings |

This table offers design guidance, not a universal default set for every realm. For example:

- A learner logging in via a corporate IdP may need to accept learning platform terms without creating an additional local password.
- An administrator needs strong authentication and commensurate recovery workflows; requiring email verification alone does not address admin account takeover risk.
- Passkey-based accounts must not be forced to create a local password solely because a shared onboarding config assumes everyone has a password.
- Users with complete profiles should not have to resubmit the entire form at every login.

**Enrolling an MFA method and enforcing MFA are two different things.** An OTP configuration action creates a credential. The authentication flow decides when that credential must be used. Verify both sides; completing the OTP registration screen does not prove subsequent logins always require a second factor.

## 4. Place acceptance at registration or at login

### 4.1. Acceptance directly at registration

This fits when users self-create accounts and terms must be presented before completing the form. Users must clearly recognize the action they are taking: creating an account, accepting terms, and continuing.

When configuring a **Terms and Conditions** execution in the registration flow, the corresponding action must be enabled, and the execution set to required in the realm's active registration flow. If customizing flows, use an appropriate copy and check the effective binding. [Keycloak registration guide](https://www.keycloak.org/docs/26.8.0/server_admin/).

Good form design needs:

- A link to the exact text being accepted.
- Visible version or effective date in user-understandable form.
- No pre-checked acceptance boxes.
- Optional choices separated from mandatory acceptance.
- Readable content on small screens and via keyboard navigation.
- Clear error feedback when unaccepted.

Avoid collecting the same acceptance twice in a row by enabling both a registration execution and a default action for all new users. Test post-registration state to see whether actual settings create duplicate prompts.

### 4.2. Acceptance on next login

This fits accounts created by administrators, imported from external sources, or provisioned via enterprise workflows. Users had no interaction opportunity at provisioning time, so acceptance must occur when they appear.

Check external-IdP users separately. Accepting an IdP's terms does not substitute for the current service's terms. Policies must define which conditions belong to the IdP and which belong to the target realm or application.

### 4.3. Existing users

For an existing user population, roll out through a criteria-driven campaign:

```text
target = users within policy scope
missing = target lacking valid acceptance for required version
action = require acceptance for the missing set
```

Do not use account age as proof that a user agreed. Nor treat an admin adding an action as proof of acceptance: it is merely a pending obligation state.

## 5. Trustworthy terms content and UI

An acceptance screen only has operational value when displayed content matches recorded content.

For Keycloak UI, deploy customizations via an operations-managed login theme. Keep changes in versioned artifacts; minimize copying entire templates since that increases upgrade diffing. Templates, translations, and links must be tested against the actual Keycloak version in use. [Keycloak themes guide](https://www.keycloak.org/ui-customization/themes).

A terms content package should include:

| Property | Purpose |
|---|---|
| Document ID and version | Pinpoint the exact active revision |
| Effective date | Show when the policy took effect |
| Archived content | Retrieve historical versions |
| Approved translations | Prevent on-the-fly translation from altering meaning at login |
| Applicable scope | Realm, tenant, service, or user group |
| Content owner | Point of decision for changes and dispute handling |

If `/terms/current` always points to the latest document, that URL alone cannot prove what a past user saw. Provide stable links like `/terms/2026-11/vi` while archiving corresponding snapshots.

In a multi-node Keycloak cluster, ensure every node serves the exact same theme and terms version. If one node renders version A while the system records version B, high success event counts still do not prove a valid acceptance flow.

Do not inject unsanitized user-entered data into terms HTML. Screens on the identity domain carry user trust; malformed content or links can turn the protection step itself into a phishing vector.

## 6. One-time acceptance vs. versioned acceptance

A completed action is normally not meant to repeat at every login. However, policy may require the action again when new conditions arise. For terms, the trigger is typically that the **required version changed**.

Changing UI text and enforcing re-acceptance are two separate tasks. Do not assume built-in actions automatically deliver a full ledger supporting multiple versions, tenants, and consent types. Verify your version's capabilities and design extensions when requirements exceed them.

A decision model can be:

```text
required_version = published policy for access scope
acceptance = user's latest evidence within same scope

if acceptance does not exist
  or acceptance.version != required_version
  or acceptance is no longer valid per policy:
    require acceptance
else:
    do not prompt again
```

This is a design algorithm, not an automatic feature of a single built-in Keycloak field.

### 6.1. Evidence to record

The example below describes a **custom-designed system schema**, not a default Admin REST API JSON payload:

```json
{
  "subject": "keycloak-user-id",
  "realm": "learning",
  "tenant": "training-company-a",
  "document": "platform-terms",
  "version": "2026-11",
  "locale": "vi",
  "acceptedAt": "2026-11-30T08:15:00Z",
  "documentDigest": "sha256:<digest-of-approved-content>",
  "evidenceId": "acceptance-opaque-id"
}
```

A stable user ID is better than email as a reference key since emails can change. `documentDigest` aids content verification, though a hash alone does not prove who accepted or when. Timestamps should be recorded server-side.

Clearly define which system is the system of record: a dedicated evidence store, policy service, or approved extension. A profile attribute may assist fast lookups, yet if users can edit that attribute themselves, it cannot serve as trustworthy evidence.

Write permissions, read permissions, retention periods, and deletion request handling must be designed alongside the evidence model. Do not collect extra IPs, device details, or full session data without a clear purpose.

### 6.2. Recording and completion must stay consistent

A dangerous failure occurs when a user clicks agree, the action is marked complete, yet the evidence store fails to write. On subsequent access, the system may let them through while being unable to explain why.

Designs should specify a suitable consistency mechanism—such as a shared transaction if feasible, or durable writes with controlled idempotent retries. Repeated requests from page reloads should not create conflicting records. Use a composite key of user, scope, document, and version to identify the same decision.

Never transition state to "accepted" merely because a page rendered, an email was sent, or an admin assigned an action.

## 7. Existing sessions and non-browser applications

Adding an action to a user must not be assumed to block all active access immediately. An account may hold:

- An active SSO session.
- Local application sessions.
- Already-issued access tokens.
- Ability to obtain new tokens per session and client settings.
- Another uninspected login path.

When publishing new terms, policy must define when enforcement applies: next interactive login, after a grace period, or before a specific operation. If requirements must take effect immediately on APIs, appropriate enforcement checks must coordinate with session management and token lifecycles. Do not infer already-issued tokens change automatically because a user gained a required action.

For instance, a learning service might allow reading enrolled courses during a grace period while requiring acceptance before purchasing new courses. Another service might halt access after a deadline. These are policy decisions to enforce consistently across apps and IAM.

Machine accounts using service accounts have no human to read acceptance screens. Inter-organizational agreements belong in corresponding governance workflows. Assigning an interactive action to a machine account breaks integrations without producing meaningful consent.

## 8. Required actions during account recovery

Recovery helps the right person regain access. Every added step must be justified, as the user may have lost their phone, lost mailbox access, or suffered password exposure.

Typical decisions:

| Situation | Handling direction to consider |
|---|---|
| Admin-issued temporary password | Require setting a personal password before continuing |
| Forgotten local password | Pass through configured recovery workflow; never send new password in cleartext |
| Lost OTP device | Verify recovery evidence and support authorization before re-enrolling factor |
| Corporate IdP account | Recover credentials where those credentials are managed |
| New terms appear during recovery | Avoid letting acceptance block regaining identity control; enforce at service entry point |

Never create a loop of "to recover OTP, log in using the lost OTP." Nor solve it by disabling MFA indefinitely. Once verified under recovery policy, provide a factor re-enrollment path and check revocation of old credentials where appropriate.

### 8.1. Action emails

The Admin REST API provides an endpoint to send an email containing a link to execute a set of actions. The protocol example below illustrates a password reset request for one user; it is not an executed command:

```http
PUT /admin/realms/learning/users/{user-id}/execute-actions-email?client_id=learning-web&lifespan=900&redirect_uri=https%3A%2F%2Flearn.example.com%2Faccount
Authorization: Bearer <appropriately-scoped-admin-token>
Content-Type: application/json

["UPDATE_PASSWORD"]
```

`redirect_uri` must be valid for the specified client. Lifespan parameters should reflect risk and email delivery latency. A successful mail-send response does not mean the user finished the action. [Admin REST API docs](https://www.keycloak.org/docs-api/latest/rest-api/).

Action links carry power to perform sensitive operations. Keep them out of standard logs, traffic analytics, and public support tickets. Test expired links, reopened links, and application return paths. Action token reuse characteristics can change across versions; read the target version's upgrade guide. [Keycloak Upgrading Guide](https://www.keycloak.org/docs/latest/upgrading/index.html).

## 9. Example: learning platform with two tenants

Suppose the `learning` realm serves tenants A and B. Each tenant has its own terms, while the admin app requires higher protection than the learning app.

An initial design of "Terms and Conditions as default for everyone" fails to answer which tenant's terms a user accepted. Someone belonging to both tenants may need two independent decisions.

A clearer policy table:

| Scope | Conditions to enter service | Evidence recording scope |
|---|---|---|
| Learning at A | Minimal profile and current tenant A terms | User + A + document + version |
| Learning at B | Minimal profile and current tenant B terms | User + B + document + version |
| Platform administration | Admin permissions and auth methods per policy | Permissions, credential state, and auth outcome |
| Data sync integration | Client authorized per integration contract | Integration governance record, not user checkbox |

The realm is a critical configuration boundary; do not assume one default action can natively express every tenant-specific exception. When sharing a realm, you need a mechanism to evaluate tenant context accurately and control that context's source. Never trust a query parameter like `tenant=A` merely because a browser sent it.

If each tenant uses a separate realm, policy isolation becomes clearer, though configurations, themes, events, and update campaigns multiply. This belongs to multi-tenant architecture design; required actions do not dictate the tenant model in place of system architecture.

## 10. Pre-deployment test scenarios

Tests should examine end-user behavior, not just toggle states in the Admin Console.

| Scenario | Outcome to observe |
|---|---|
| New user declines mandatory terms | Does not complete service access per policy; clear feedback shown |
| User successfully accepts | Right version recorded and not pointlessly re-prompted |
| Existing user accepted previous version | New-version policy applies at the right time |
| Pre-provisioned or externally imported user | Not skipped just because they bypassed the registration form |
| User via OIDC IdP or SAML IdP | Journey still enforces conditions belonging to current service |
| User loses second factor | Valid recovery path exists without locking into loops |
| Pending action while old access token remains valid | API behavior matches session and enforcement-timing policy |
| User switches tenant | One tenant's terms are not mistakenly reused for another tenant |
| Evidence store temporarily fails | Does not report completion while recording is unassured |
| Two nodes serve consecutive page loads | Identical document, version, and translation |
| Mail link expired or reused | Predictable behavior, no unintended permission grants |
| Client with no browser UI | Not routed into interactive flows impossible to finish |

When debugging failures, pinpoint the failure point first: action unavailable, account outside applicability scope, wrong flow binding, unmet completion criteria, or application still using a stale session. All five can manifest identically as "screen not shown" yet require different fixes.

Monitor action start/completion rates, completion duration, mail failures, and support ticket volume after every change. Slice metrics by action type and audience group to spot policies stalling IdP users or specific tenants. Keep credentials, tokens, and sensitive data out of observability streams.

## 11. Design exercise

In a test realm, build a table for three groups: self-registered learners, employees provisioned via IdP, and platform administrators. For each group, define:

1. Which terms apply and where published revisions are stored.
2. Required actions, trigger conditions, and who resolves blockers.
3. Recovery paths when users lose email or MFA methods.
4. Handling of existing accounts and open sessions when policies change.
5. Proof of completion data, including limits of that evidence.

Next, simulate a terms version bump. A passing plan answers simultaneously: who must re-accept, what text they see, when access is blocked, where evidence resides, and how support handles workflow failures. A required-action configuration should enter operations only once those answers align with the real user journey.