# Enrolling, replacing, and deleting authentication methods

An MFA system is only trustworthy when the entire authentication-method lifecycle is protected. If someone hijacking an old session can add their own key or delete the second factor, a strong login screen alone cannot protect the account.

In Keycloak, you must manage allowed credential types, how credentials bind to users, the flows using them, and already-issued sessions together. This lesson establishes system-level processes for enrolling, replacing, and deleting authentication methods, independent of application programming languages or frameworks.

## 1. Methods, credentials, and devices are not the same object

| Object | Examples | Meaning on change |
|---|---|---|
| Authentication method | Password, OTP, WebAuthn | How the system verifies proof |
| User credential | A specific OTP setup or registered WebAuthn credential | Concrete binding attached to an account |
| Authenticator/device | Phone, security key, passkey platform | Where proof is generated or used |
| Policy and flow | Rules allowing, requiring, and selecting methods | Decides when a credential may be used |
| Sessions and tokens | SSO, app sessions, refresh tokens | Access state already created from prior authentication |

A user can have multiple credentials of the same type. A phone can hold multiple credentials for different accounts or services. Synced passkeys can also appear on multiple devices while the RP still sees one credential.

Therefore, "remove old phone" must be translated into precise operations: which credential of which user, in which realm, and whether sessions or device-side state must also be handled?

Renaming or reordering a credential does not mean revoking it. Display labels help humans recognize items, not provide cryptographic proof of a physical device.

## 2. Operational lifecycle to track

Use this model to design procedures:

```mermaid
flowchart LR
    A[Enrollment request] --> B[Verify requester]
    B --> C[Create and prove new credential]
    C --> D[Verify usability]
    D --> E[Active]
    E --> F[Planned replacement]
    F --> C
    E --> G[Reported lost or suspected compromise]
    G --> H[Disable per incident procedure]
    E --> I[Delete on valid request]
```

This is an operational model, not Keycloak's default database state list. What matters is evidence for every transition: who requested it, how they were verified, which credential was created or removed, and post-change state.

NIST treats binding, loss/theft, replacement, and revocation as authenticator lifecycle events; binding a credential to an account grants future authentication capability that must be managed and audited. See [Authenticator Event Management](https://pages.nist.gov/800-63-4/sp800-63b/events/).

## 3. Three operation paths in Keycloak

| Operation path | Operator | Responsibilities to control |
|---|---|---|
| Account Console | Users managing their own accounts | Session, re-authentication, remaining methods, and confirmation UX |
| Required Actions | Realm or admin requiring user completion | Target audience, enrollment policy, and completion conditions |
| Admin Console / Admin REST API | Administrators or support workflows | Admin permissions, request verification, exact user/credential selection, and audit |

Account Console provides a sign-in management area; visible options depend on realm config and credential types. Required actions such as Configure OTP or WebAuthn registration actions drive enrollment. See [Keycloak Account Console and required actions](https://www.keycloak.org/docs/latest/server_admin/).

Do not treat regular application access as permission to administer every user's credentials. In particular, never ship a Keycloak admin token to the browser so an app page can call credential-deletion APIs directly.

If an app needs to direct users to a Keycloak action, use supported mechanisms and keep verification responsibility inside Keycloak. Never collect OTP seeds or private keys into the application just to build a custom management UI.

## 4. Verify the requester before making changes

Adding a method grants future login capability. Removing a method can weaken or lock out an account. Both require appropriate verification, not merely an unexpired cookie.

A policy should clearly state:

```text
Adding a method to an account with MFA:
  must prove control using appropriate existing factor

Replacing a method while old one still works:
  fresh verification, add new, verify new, then revoke old

All required methods lost:
  go through dedicated recovery workflow

Admin-initiated request:
  verify admin privilege and user-verification evidence
```

Keycloak supports authentication recency settings for required actions / AIA; with proper step-up, adding or removing credentials can demand verification matching existing credentials. Verify against your running flow and version. See [Re-authentication during AIA](https://www.keycloak.org/docs/latest/server_admin/).

Do not equate "just opened the security page" with "just performed strong re-authentication." An SSO session may have been reused. Conversely, re-authentication rules must give users who lost factors a clear recovery path rather than tempting support staff to turn off protections ad hoc.

## 5. Enrolling a new method

### Pre-enrollment readiness

Before asking users to enroll, confirm:

1. The method type is supported by the realm and appropriate policies are set.
2. The corresponding required action or Account Console path is enabled.
3. A flow actually uses the credential after enrollment.
4. Rules exist for new users, existing users, and IdP-linked accounts.
5. Fallback handling exists if the user cancels or their device is incompatible.

Allowing enrollment does not make MFA mandatory. If the flow asks for a second factor only when already configured, unenrolled users can still log in. Conversely, turning on a mandatory requirement without enrollment/recovery readiness can lock users out.

### Confirming usability of the new credential

| Credential type | Enrollment evidence to observe |
|---|---|
| Password | Server accepts value under password policy and updates the right user |
| OTP | Setup flow confirms the user can generate a valid code from the new config |
| WebAuthn | Registration ceremony verified; credential bound to right account and meets policy |
| Recovery codes if deployed | User can store them securely and lifecycle is managed by policy |

Do not treat displaying a QR code as successful OTP enrollment. Do not treat opening a passkey dialog as creating a credential.

For OTP, QR codes usually contain secrets capable of generating codes. Never put QR images, seeds, or screenshots in logs or support tickets. For WebAuthn, use the browser/authenticator ceremony; apps never need users to export private keys.

### Post-enrollment verification

After success, read back the credential list via the appropriate interface and test an actual authentication with the new method in a controlled context. Record reference metadata like type, label, timestamp, and credential ID—never store secrets in records.

NIST recommends giving users backup authentication options and verifying newly bound authenticators work. Independent notifications about added methods also help detect unauthorized binding. See [Binding an Additional Authenticator](https://pages.nist.gov/800-63-4/sp800-63b/events/#binding-an-additional-authenticator).

## 6. Planned replacement: add new, verify, then remove old

Suppose a user moves to a new phone while still controlling the old phone:

```mermaid
sequenceDiagram
    participant U as User
    participant K as Keycloak
    participant N as New authenticator
    U->>K: Request to add/replace method
    K->>U: Verify with existing method per policy
    U->>K: Complete verification
    K->>N: Perform new credential enrollment
    N-->>K: Valid registration proof
    U->>K: Test login with new credential
    K-->>U: Confirm target flow passes
    U->>K: Select exact old credential to delete
    K->>K: Delete and log change
```

This sequence prevents deleting a working method before confirming the replacement works. This is an illustrative operational flow; parallel additions and exact steps must match credential type and Keycloak version.

### Replacing OTP is not merely cloning the app

Copying the same seed to a new phone still lets the old phone generate codes from that seed. That does not revoke the old device's capability.

When the goal is eliminating authentication from the old setup, generate a new credential/secret and remove the old credential on the server. Verify the exact behavior of your setup workflow instead of equating "installed new app" with "replaced OTP."

### Synced passkeys do not necessarily create a new credential

A passkey can appear on a new machine via a sync provider. That can be the same credential used at another endpoint, not an independent credential record in Keycloak.

Therefore, before deleting a credential labeled with an old device name, understand whether other devices rely on that same credential. User-chosen labels do not define sync boundaries.

### Passwords follow a different replacement model

Changing a local password is not like holding two WebAuthn keys in parallel. Replacement uses password policies and appropriate verification; never implement an ad hoc grace period accepting both old and new passwords without clear requirements and supported mechanisms.

## 7. Lost or suspected compromise: prioritize disabling and recovery

Planned replacement must not be applied verbatim to a credential suspected of compromise. Do not leave a risky credential active merely waiting until the user finds time to enroll a new one.

An incident procedure can include:

```text
Receive and verify report
→ identify affected credentials/subjects
→ disable based on urgency
→ handle related sessions and tokens
→ run recovery if needed
→ enroll and verify new method
→ notify and audit
```

This decision belongs in operational policy beforehand. Organizations must define response SLAs, authorized operators, and how to evaluate fraudulent reports.

If the user no longer has enough methods to authenticate, use an approved recovery workflow. Never treat public facts like name, department, or date of birth as sufficient sole proof for support staff to strip MFA.

Recovery codes or backup methods also have their own lifecycles. If used or suspected exposed, handle them via corresponding mechanisms rather than letting them become permanent secondary passwords.

## 8. Deleting the right credential while preserving policy

Before deleting, confirm at minimum:

| Item | Why it matters |
|---|---|
| Realm and user ID | Avoid acting on the wrong account, especially in multi-tenant setups |
| Credential type | Distinguish OTP, two-factor WebAuthn, and passwordless |
| Credential ID | Target the exact record instead of list position |
| Label and timestamp | Help users cross-check, without replacing primary IDs |
| Remaining methods | Confirm user can still log in and meet policy afterward |
| Reason for deletion | Retiring old device, handling theft, or policy migration? |

Never delete by "first credential" or non-unique labels. Display ordering can shift and one user can assign identical labels to multiple credentials.

### Deleting the last factor has two kinds of consequences

If MFA is mandatory and no suitable recovery exists, the account can become locked out. If the flow enforces MFA only when configured, deleting the last credential can cause the MFA step to be skipped.

Both outcomes must be evaluated upfront. Do not assume the UI automatically enforces all business policies. Test last-credential deletion rules, re-enrollment paths, and whether users can self-downgrade assurance.

If the goal is migrating fully to another method, check all flows and clients still accepting the old type. Deleting one specific user credential is not equivalent to disabling that method realm-wide.

## 9. AIA: sending users to an action does not prove completion

Application Initiated Actions let an OIDC client request a Keycloak action via the `kc_action` parameter—for instance, `UPDATE_PASSWORD` or `CONFIGURE_TOTP`. This is a Keycloak-specific mechanism, not a general OIDC or SAML standard capability. See [Application initiated actions](https://www.keycloak.org/docs/latest/server_admin/).

Illustrative parameter example:

```text
kc_action=CONFIGURE_TOTP
```

It must be embedded in a valid OIDC authorization request with proper client, redirect URI, state, and flow protections. Never piece together an arbitrary URL and skip binding outcomes back to the active transaction.

A user may cancel the action or tamper with parameters. Browser return to the application does not prove OTP was registered. Callback state must also be handled in a valid context; never grant sensitive privileges based solely on query parameters.

If policy requires users to have and use MFA, verify appropriate authentication assurance outcomes while distinguishing them from "has a registered credential." Having a credential does not mean every login used it.

For credential deletion, Keycloak supports an action with a credential-identifier parameter; using Account Console typically avoids re-implementing credential management inside applications. Never assign an untargeted delete action to all users as an ordinary required action.

## 10. Administration and automation: separate from end-user privileges

The Admin REST API provides operations to list and delete specific credentials:

```http
GET /admin/realms/{realm}/users/{user-id}/credentials
DELETE /admin/realms/{realm}/users/{user-id}/credentials/{credentialId}
```

These illustrate endpoint scope, not commands to run blindly against production. See [User credentials in Keycloak Admin REST API](https://www.keycloak.org/docs-api/latest/rest-api/index.html).

The credential deletion endpoint differs from user deletion. Operations also exist for labels, ordering, or credential types, each with distinct scope. Never substitute disabling an entire credential type when the intent is deleting one lost key.

An administrative workflow must:

1. Identify the user by ID in the right realm, not merely display email.
2. Read state and select target credential based on evidence.
3. Verify admin privilege and justification for the request.
4. Execute the exact scoped action.
5. Re-read state, verify effect, and record outcome.

Never run bulk deletions based solely on a report containing duplicate emails. If source data lacks IDs or tenant scope, resolve identity before acting.

Admin tokens must reside in protected components with scoped permissions. Actions from public apps should never proxy into full-privilege admin APIs merely because a user logged into that app.

## 11. Credentials, sessions, and tokens must be handled separately

| Action | Must not automatically assume |
|---|---|
| Deleting OTP/WebAuthn credential | All SSO and application sessions are gone |
| Changing password | All existing access tokens are immediately rejected by APIs |
| Browser logout | Credential or passkey was deleted |
| Deleting credential record in Keycloak | All secret/credential copies on devices or providers were deleted |
| Deleting seed from phone | Server revoked the credential and other copies |
| Replacing a login method | Offline access was revoked |

For example, an API may validate JWTs locally until expiration. A user deletes a lost key in Keycloak, yet previously issued app sessions still require separate handling per business rules.

When acting on an incident, define scope explicitly:

```text
Block future authentications using this credential
Terminate existing sessions as scoped
Revoke related refresh or offline access
Stop API access within committed mechanisms and windows
```

Never promise "all access has been invalidated" after completing only the first step. Routine device replacement may not require broad revocation; suspected takeover usually requires wider containment.

## 12. Federated identities and methods at source systems

A Keycloak account may link to an external IdP or use a user directory. Determine which system owns each credential.

| Case | Correct understanding |
|---|---|
| Local credential in Keycloak | Managed via Keycloak operations and policies |
| Password managed by federated directory | Change/delete behavior depends on provider and source policy |
| Passkey/MFA used at external IdP | Changes in Keycloak do not alter IdP authenticators |
| Unlinking an IdP account | Removes the link; does not delete the account or credentials at the IdP |

If an application allows login via multiple paths, deleting a local method does not block other paths by design. Conversely, unlinking the sole IdP without an alternative method can lock the user out.

In multi-tenant setups, preserve issuer/realm scope during identity lookup. Never turn "delete key for account in tenant A" into an operation across every account sharing an email.

## 13. Auditing and change notifications

Every important event should capture enough data for investigation:

```text
Timestamp and correlation ID
Actor: user, administrator, or service
Target: realm, user ID
Action: add, verify, rename, replace, delete, recovery
Credential: ID/reference and appropriate type
Verification basis and relevant level/recency
Outcome, errors, or remaining follow-up
```

Never log OTP seeds, QR codes, passwords, PINs, recovery codes, or tokens. Metadata also needs access controls; do not expose every user's method list on an open support dashboard.

Notifications should use controlled channels and enable the account owner to contest unauthorized changes. Never treat an attacker's newly updated contact address as proof to trust credential-addition requests.

Notifications do not replace pre-change verification. They serve as detection and response for unauthorized or mistaken actions.

## 14. Lifecycle test matrix

| Test case | What to confirm |
|---|---|
| New user required to enroll | Cannot complete outside enrollment policy |
| Existing user adds method | Requires sufficiently fresh and strong verification |
| Cancel enrollment or close tab | Not mistakenly recorded as having new method |
| New method created | Usable in an authentication matching flow |
| Normal replacement while old method works | No lockout; old credential subsequently rejected |
| Report lost/suspected compromise | Credential handled promptly; recovery follows workflow |
| Delete one of multiple credentials | Only target credential affected |
| Delete last credential | Matches policy; does not silently drop MFA |
| Two credentials with identical labels | Wrong one not deleted via name or position |
| AIA canceled or parameters stripped | App does not falsely mark enrollment complete |
| Old SSO session prior to change | Not treated as fresh enough for sensitive actions |
| Credential deleted while session/token active | Scope accurately reflected and supplemental steps run if needed |
| Federated provider | Correct credential-owning system targeted |
| Two tenants with matching attributes | No cross-account impact |
| Under-privileged admin operation | Rejected; no browser API call path to bypass privilege |

Test both with and without SSO sessions, with backup methods, and with total method loss. One "delete succeeded" response proves only that specific API call—not subsequent availability or assurance.

## 15. Scenario exercise

A user gets a new phone. Support deletes the current OTP first, then sends a Configure OTP action. The user fails to finish because the new phone errors out. The flow prompts for OTP only if already configured, so the account can log in with password alone. Support assumes the user remains protected because the required action was sent.

Identify the issues and how to fix the workflow.

An appropriate solution is that sending a request does not prove enrollment succeeded. Deleting first destroys the working method; the "user configured" condition turns missing OTP into an MFA bypass. For normal replacement, verify the user, provision and verify the new method per supported capabilities, then delete the exact old credential. For lost or suspected compromised methods, use a dedicated disablement and recovery process.

After changes, test actual login behavior and policy for unenrolled users. Never solve lockout risk by silently dropping MFA requirements for a group that must enforce MFA.