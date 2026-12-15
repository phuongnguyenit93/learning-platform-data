# Required Actions for Email Verification or Profile Updates

A user may enter the correct password and still need to complete an additional step before continuing into an application. Keycloak models many such steps using required actions: mandatory actions during the account lifecycle or login process. Email verification and profile updates are two common cases.

Required actions attach a requirement to the proper identity context. They do not replace authorization checks in APIs, do not automatically revoke all previously issued tokens, and are not a way to bypass a misconfigured profile schema. This lesson explains how to trigger, execute, and verify these actions in an application realm.

## 1. Where Do Required Actions Sit in the Flow?

In a typical interactive login flow, the user authenticates first and then completes any pending required actions. Only once those conditions are met does Keycloak proceed with the protocol response for that transaction.

```mermaid
flowchart TB
    Start[Application initiates login]
    Auth[User completes authentication steps]
    Check{Any required actions pending?}
    Profile[Update or confirm profile]
    Email[Verify email]
    Continue[Continue flow and return to client per protocol]
    Start --> Auth
    Auth --> Check
    Check -->|Yes: profile data| Profile
    Check -->|Yes: email| Email
    Profile --> Check
    Email --> Check
    Check -->|No| Continue
```

The diagram illustrates the concept and does not guarantee every realm always executes actions in one fixed order. Order and conditions depend on provider, flow, and version configuration.

Required actions differ from password or MFA verification steps in an authentication flow. One proves the principal via an authentication method; the other compels the principal to complete an account requirement within a supported context. The two mechanisms work together, but do not serve the same role.

## 2. Actions Covered in This Lesson

| Action | Goal | Prerequisites |
| --- | --- | --- |
| `VERIFY_EMAIL` | Verify control over an email address | Accurate email, SMTP, public URL, and active action |
| `UPDATE_PROFILE` | Require user to update profile within provided capabilities | Data fields, edit permissions, and proper validation |
| Verify Profile or equivalent mechanism in supported versions | Check whether profile still complies with current requirements | User Profile schema and clear evaluation conditions |

Display names and available action sets can vary by version. Identifiers passed to APIs must be identifiers supported and enabled in the actual deployment as needed.

`UPDATE_PROFILE` and dynamic profile verification mechanisms should not be treated as identical actions across all versions. One action may be assigned explicitly, while another mechanism evaluates data and schema to decide whether an update prompt is needed.

## 3. How Required Actions Are Triggered

### 3.1. Assigned Directly to a User

Administrators can add a required action to a specific account through the UI or supported Admin REST API.

For example, after a data audit, account `learner01` needs email verification. Assigning `VERIFY_EMAIL` to that user handles it individually rather than changing realm-wide policy.

### 3.2. Configured as a Default Action

In the realm's required actions configuration, a provider may have enabled and default action states depending on version.

Distinguish:

- **Enabled:** the action is turned on so it can be used via corresponding mechanisms.
- **Default action:** applied via default mechanisms, typically associated with new accounts and supported provisioning flows.

Enabling a default action is not a bulk-assignment operation for all existing users. Separately verify each user creation path: self-registration, admin creation, import, or external federation.

### 3.3. Triggered by Realm or Profile Policies

A realm's email verification requirement or a User Profile schema containing required attributes can trigger handling steps when the corresponding conditions are unmet.

Consequently, a user showing no items in their static required actions list is not guaranteed to have no dynamic requirements. Run the actual flow and compare data state against configuration.

### 3.4. Sending an Action Email

Administrators can send an action email via the API or corresponding UI feature. This directs the user into a time-limited flow to complete the requested tasks.

Successfully sending the email does not mean the user has completed the action. Confirm account state after the user acts.

## 4. Preparing the Lab Realm

Examples use:

```text
Realm: workforce-lab
User: learner01
Client: lab-web
Issuer: https://id.auth-lab.test:8443/realms/workforce-lab
Redirect URI: https://app.auth-lab.test:3443/callback
```

Prepare:

- A client with a working interactive login flow.
- A user with an appropriate credential.
- A user browser profile separate from the admin browser profile.
- A lab mailbox capable of receiving emails.
- Verified SMTP and HTTPS hostname settings.
- A User Profile schema clear enough for users to fill in editable fields.

Do not use a fake non-receiving email address to evaluate verification flows. Do not alter real users or platform management flows just to test this lesson's actions.

## 5. Assigning Actions in the Admin Console

### 5.1. Check the Provider

In the realm's Authentication or Required Actions section:

1. Confirm you are in `workforce-lab`.
2. Check whether the needed action is provided by the version.
3. Verify enabled status and related configuration.
4. Do not make it a realm-wide default if the goal is only one lab user.

### 5.2. Assign to a Specific User

Open `learner01` and locate the field similar to `Required user actions`:

1. Note existing actions.
2. Add the action to test.
3. Preserve other actions that are still needed.
4. Save and read back the state.

To test email verification only, add `VERIFY_EMAIL`. To test profile updates, select the corresponding action per version and schema.

Do not clear the entire required actions list just to unblock login. There may be password change or account security requirements assigned by another workflow.

## 6. Assigning via Admin REST API with Reconciliation

Read the user first:

```http
GET /admin/realms/workforce-lab/users/<user-id> HTTP/1.1
Host: identity.example.com
Authorization: Bearer <admin-access-token>
```

A relevant slice of the representation may look like:

```json
{
  "requiredActions": ["VERIFY_EMAIL", "UPDATE_PROFILE"]
}
```

This illustrates the desired list state, not an instruction to overwrite every user blindly. When updating via the user endpoint, preserve still-needed actions and follow the contract of the version in use.

Automation logic should include:

```text
Read exact User ID in exact realm
    -> Read current actions
    -> Merge new action without duplicates
    -> Update via supported API
    -> Read back and verify
```

Handle concurrent modifications. If another process recently added an account protection requirement, do not let a stale list overwrite and accidentally remove it.

## 7. Email Verification Lab

### 7.1. Prepare the State

The user needs an accurate email and verification status matching the scenario. To test the unverified path, use a lab user whose email is not yet marked verified.

Do not manually mark verified and conclude the required action worked. That is an administrative state change, not evidence the user received and used the link.

### 7.2. Initiate a New Login

Use the user browser profile to open the application and begin logging in. After authenticating, observe the email verification prompt in the flow.

Check:

- Does the instruction page reference the expected address per display policy?
- Is email delivery configured to send?
- Does the message arrive in the lab mailbox?
- Does the link use the right HTTPS hostname and realm?
- Is the link valid when opened?

### 7.3. Complete and Read Back State

After the user follows the valid link:

- Confirm email verified status on the exact user.
- Confirm the corresponding requirement cleared per the version's mechanism.
- Check that the user proceeds through the flow or sees an appropriate completion message.
- Try a fresh login to ensure the step does not repeat unexpectedly.

A verified email proves control over that address in that context. It does not by itself prove legal identity, employee status, or completion of MFA.

### 7.4. When Email Changes

If the email is edited before the action completes, verify how old links and the new state are handled per policy. A link tied to an old address must not cause an unproven new address to be treated as trusted.

For users federated via an identity provider or LDAP, determine which source owns email and verification status. If trusting status supplied by an external source, ensure a valid trust basis and matching mapping configuration exist.

## 8. Profile Update Lab

### 8.1. Choose a Requirement the User Can Complete

For example, require the user to supply a missing contact field or name. Before assigning the action, check:

- The field exists in the User Profile schema.
- The `user` context is allowed to view and edit it per policy.
- Data is not marked read-only by an external provider in a conflicting way.
- Validation can be satisfied by the user.
- Error messages are clear enough for the user to correct input.

If an attribute is admin-only editable yet required from the user in this step, the flow can get stuck. Provision the data via the right source or revise the workflow.

### 8.2. Observe Form and Validation

Log in via a fresh transaction. When the update form appears:

1. Check that only fields within user scope are editable.
2. Test a controlled invalid input to observe server-side validation.
3. Enter a valid value.
4. Complete the action.
5. Read back the profile to confirm the data actually persisted.

A form disappearing is not enough to prove the data is right. Values may be normalized, overwritten by a provider, or stored elsewhere than where the application reads.

### 8.3. Verify Profile and Schema Changes

In versions supporting schema-driven profile verification, adding a required attribute may cause legacy users to be prompted to supply data when passing through the corresponding flow.

This helps roll out new profile requirements, though it requires a migration plan. Do not test only with a new user who already has all fields filled and assume existing accounts are unaffected.

## 9. Sending an Email for Multiple Actions

The Admin REST API provides an endpoint of the form:

```text
PUT /admin/realms/{realm}/users/{user-id}/execute-actions-email
```

An illustrative request:

```http
PUT /admin/realms/workforce-lab/users/<user-id>/execute-actions-email?client_id=lab-web&redirect_uri=https%3A%2F%2Fapp.auth-lab.test%3A3443%2Fcallback&lifespan=900 HTTP/1.1
Host: identity.example.com
Authorization: Bearer <admin-access-token>
Content-Type: application/json

["VERIFY_EMAIL", "UPDATE_PROFILE"]
```

Values must fit the version, enabled providers, user, and environment policies. `lifespan` in the example specifies duration in the unit required by the endpoint; for this endpoint it is seconds, so `900` corresponds to 15 minutes.

Verify:

- `client_id` is the intended client.
- Redirect URI belongs to the client's allowed list.
- URL query parameters are properly encoded.
- The user's mailbox receives the email.
- All requested actions can be completed in the environment.

Do not forward an arbitrary redirect URI provided by an untrusted caller into an administrative tool. Action email workflows must also constrain return destinations.

### 9.1. The Action List Is Not an Arbitrary Flow

Do not rely on array position in the request as a guarantee that every version will execute steps in an inferred order. Actual execution order depends on the required action engine and related conditions.

If a profile update can change the email address, inspect the interaction between updating and verifying. The end goal is that the current email holds the right status and the profile satisfies the schema—not simply seeing two screens in a preferred order.

### 9.2. Action Emails Are Sensitive Inputs

Links may grant recipients ability to perform actions within the issued lifetime and context. Protect them from logs, analytics tools, or out-of-scope sharing channels.

Do not set excessively long lifetimes just to avoid resending emails. Choose a duration aligned with email delivery latency and action risk.

## 10. Required Actions Do Not Replace Session and Token Revocation

Assigning a required action must not be treated as a guarantee that a user currently calling an API is immediately blocked. Distinguish:

| Path | What Must Be Verified |
| --- | --- |
| New interactive login | Action is evaluated and prompted properly |
| Existing SSO session | When the flow actually re-evaluates conditions |
| Refresh token | Behavior per deployment policy and token type |
| API performing local JWT verification | Issued tokens may continue according to lifetime and enforced revocation |
| Client Credentials | Service identity, not an interactive end-user action form |
| Non-browser flows | Cannot be assumed capable of rendering or completing required action forms |

If the goal is immediate permission revocation or forcing everyone to re-authenticate, design explicitly across sessions, tokens, clients, and APIs. Do not add `UPDATE_PROFILE` and assume Keycloak blocks all active requests.

Similarly, flows passing passwords directly to the token endpoint are not suited to completing interactive steps like email verification or profile updates. Use flows supported for those respective goals.

## 11. Diagnosing Loops or Missing Actions

### User Logs In Without Seeing the Action

Verify the right realm, right user, whether the action was actually assigned or dynamic conditions apply. Check whether the provider is enabled, whether profile state is already satisfied, and whether the attempt went through the interactive flow under test.

### Action Keeps Reappearing

Inspect persisted data after saving, remaining required actions, and current schema. A federated source may be overwriting data, or an automated job may be repeatedly re-assigning the action.

### Form Requires a Field the User Cannot Edit

Review User Profile permissions, required rules, and data sources. Resolve the conflict in the workflow; do not grant edit rights on authorization-affecting attributes just to get past the form.

### Verification or Action Email Link Fails

Check expiration, hostname, realm, user state, current email, and whether the action was already processed. Use controlled error outcomes and logs; never paste raw links into public support channels.

### Email Never Arrives

Distinguish SMTP connection failures, mail authentication, sender policies, and mailbox filtering/blocking. SMTP acceptance does not prove the user saw the message.

### Action Removed Yet Flow Still Requests Profile Completion

The requirement may originate from the schema or dynamic verification mechanisms rather than only the user's static list. Check both layers.

### Completed Yet Application Still Reports Missing Info

Check whether the application is reading a fresh token or stale claims, and whether mappers emit the needed fields. Saving profile data does not mutate tokens issued earlier.

## 12. Test Matrix

| Scenario | Expected Outcome to Confirm |
| --- | --- |
| Unverified user with `VERIFY_EMAIL` | Guided through the appropriate action |
| User completes valid link | Right status updated on the right account |
| Expired link | Does not complete as a valid link |
| Email changed before completion | Evidence from old address is not confused with new address |
| Profile missing user-editable field | User can supply it and complete |
| Malformed profile value | Server rejects invalid data |
| Required field is admin-only editable | Conflict detected and workflow resolved before broad rollout |
| User already meets conditions | Prompt does not repeat contrary to policy |
| Other actions already assigned | Adding new requirement does not drop existing ones |
| Legacy users after schema change | Handled per migration plan |
| Action email with disallowed redirect | Does not redirect to out-of-policy destination |
| API holding old access token | Behavior matches designed lifetimes and revocation |

Record trace IDs, action states, and needed verification evidence. Never put passwords, tokens, cookies, or raw action links into shared reports.

## 13. Broad Rollout Across Many Accounts

When requiring many users to verify emails or complete profiles:

1. Identify the exact target user set and data sources.
2. Verify SMTP capacity, deliverability, and support channels.
3. Assess which users have read-only data or cannot self-complete.
4. Test on a representative cohort in an appropriate environment.
5. Assign actions while preserving existing requirements.
6. Monitor completion counts, pending users, and errors.
7. Handle exceptions via authoritative workflows.

Do not treat finishing a batch email send as the end of rollout. The goal is users actually reaching the desired profile or verification state without getting trapped in the flow.

## 14. Completion Criteria

Learners should be able to demonstrate:

- Actions selected match the purpose and are provided by the version.
- Distinction among enabled, default action, per-user assignment, and dynamic conditions.
- Users can complete email verification or profile updates in an interactive flow.
- Schema and edit permissions do not create impossible requirements.
- Action links are time-limited, realm-scoped, and use valid return targets.
- Post-action state is read back without losing other protective requirements.
- Existing sessions and tokens are evaluated separately for access revocation goals.

Required actions are valuable when an account condition must be fulfilled before proceeding. Combined properly with SMTP, User Profile, and session lifecycles, they form a verifiable workflow rather than simply slapping a "required" flag onto a user and hoping the system handles every edge case.