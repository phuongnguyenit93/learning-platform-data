# Enabling Self-Registration and Control Conditions

Self-registration allows a person to create an account without an administrator manually entering each user. On an open learning platform, this can be the primary onboarding path. In an internal or multi-tenant system, however, it can also become a path for unintended account creation if it is not tied to data controls, verification, and initial permissions.

Enabling User Registration in Keycloak only answers whether users are allowed to self-create an account through the realm's registration path. It does not answer which organization that person belongs to, which tenant they may enter, or which resources they are authorized to use. This lesson establishes how to open registration in a verifiable way at the identity platform level, independent of application language or framework.

## 1. Choose the onboarding model before flipping the switch

| Model | Suitable audience | Conditions to clarify |
|---|---|---|
| Public self-registration | External users permitted to join | Initial permissions, anti-abuse controls, and contact verification |
| Invitation-based registration | People invited by an authorized party | Scope, expiration, recipient binding, and granted permissions |
| Pre-provisioned accounts | Personnel or entities already present in a managed source | Provisioning workflow, synchronization, and identity linking |
| Login via IdP | Users authenticated at a federated provider | First-time user creation conditions and post-creation permissions |
| Registration pending approval | Entities requiring business review | Pending state and blocking resource access prior to approval |

Multiple models may be combined, but each path must be inventoried. Do not describe the system as "invitation-only" if a public self-registration path still exists that can grant the same permissions.

If business approval is required, enabling self-registration does not automatically create a complete approval workflow. You must define where the system holds the pending state, who is authorized to approve, and where that state is checked before granting usage permissions.

## 2. Enable self-registration in the right realm

According to Keycloak documentation, open **Realm Settings → Login**, enable **User Registration**, and save according to the UI of the version in use. The login flow will then provide a Register link. See [Allowing users to self-register](https://www.keycloak.org/docs/latest/server_admin/).

Before making changes, confirm:

```text
Target realm
Allowed user types to create
Clients using the realm
Currently bound registration flow
Default roles/groups
Email and credential requirements
Other identity onboarding paths
```

Do not accidentally enable it in the administration realm or an internal realm intended only for UI testing. For testing, use a realm and client with a clearly defined scope.

This is a realm-level configuration, not automatically a self-registration permission for a single client. If multiple applications share a realm, a user created from application A is still a user of that realm. Application B needs its own access policy; "already having an account in the realm" must not be treated as "authorized to use B."

Hiding the Register button via a theme is also not a sufficient control. Decisions must be enforced on the server, along with any registration request paths that a client can initiate.

## 3. Disabling self-registration does not block every way a new user can appear

Keycloak notes that administrators can still create users and identity brokering can still create new users even when self-registration is turned off. User creation conditions through an IdP are a separate configuration. See [User Registration scope in Keycloak](https://www.keycloak.org/docs/latest/server_admin/).

Create an onboarding inventory table:

| Path | Control question |
|---|---|
| Self-registration form | Who is allowed to submit requests, and which conditions must be met? |
| Admin Console/Admin API | Who has permission to create users and assign roles/permissions? |
| First broker login | Which IdPs are allowed to trigger creation of new users? |
| Federated user sources | Which users are recognized and synchronized into the system? |
| Invitation or provisioning workflows | Who issues invitations/provisions accounts, and within which tenant scope? |

For example, a realm that has Register turned off but allows anyone to log in with a public IdP and automatically creates users on first login still has a new-account onboarding path. If the goal is only pre-provisioned employees, you must inspect both the broker path and linking with existing users.

Do not flip one switch and conclude the system has closed all onboarding. Criteria must explicitly describe each allowed and denied path.

## 4. Account creation and granting usage permissions are two separate decisions

A basic model:

```mermaid
flowchart TD
    A[Registration request] --> B[Data validation and anti-abuse checks]
    B --> C[Create account state per flow]
    C --> D[Complete verification and required credentials]
    D --> E[Baseline permissions controlled]
    E --> F{Business conditions met?}
    F -->|Yes| G[Grant properly scoped resource permissions]
    F -->|No| H[Restrict access or hold as pending]
```

The diagram illustrates responsibilities; it does not claim that every step is a separate native state in Keycloak. The application system may manage part of onboarding and entitlement.

An authenticated user only proves they have completed the corresponding authentication requirements. It does not by itself prove:

- Being an employee of a company.
- Being a member of the tenant entered on the form.
- Having access to a paid course.
- Having permission to manage other users.
- Having been approved for a sensitive function.

Permission-granting decisions must rely on an authoritative source and be enforced by the application/API. A signed token does not turn a user-declared attribute into a verified business fact.

## 5. Default roles and groups determine the impact of open registration

When opening registration, review the permissions a new user will receive immediately, including default roles, groups, composite roles, and onboarding automations.

A business baseline can look like this:

```text
New user:
  only has permission to manage their own account
  only accesses the area for new users
  does not yet have admin rights, data export rights, or arbitrary tenant selection

Additional permissions:
  granted from a valid invitation, approval, or business source
```

Do not leave a sensitive role in default roles or a default group for testing purposes and forget to remove it before opening to the public.

If a workflow or integration automatically assigns roles based on an attribute such as `membership=approved`, check who can write that attribute. If a registrant can submit the value `approved` themselves, the form data itself can trigger privilege assignment.

For multi-tenant systems, do not use a `tenantId` sent by the browser as the sole basis for attaching a user to a tenant. That field may only be a claim or a request to join; membership must be confirmed by an appropriate mechanism.

## 6. Controlling User Profile and incoming data

The registration profile should collect only the fields needed for usage and validate them on the server.

| Field type | Example | Write permissions to review |
|---|---|---|
| Self-declared profile | Display name, language | User may edit subject to validation |
| Contact | Email | Subject to appropriate verification and change workflows |
| Management data | Personnel classification, approval status | Authoritative source only, not arbitrary self-declaration |
| Permission data | Tenant membership, role, MFA exemption level | Prevent users from lowering or elevating privileges themselves |
| System metadata | Source link, verification status | Managed according to system semantics |

Keycloak User Profile allows managing schemas, validation, and view/edit permissions for attributes in contexts such as registration and the Account Console. Both managed attributes and the policy for unmanaged attributes must be checked. See [Managing user attributes](https://www.keycloak.org/docs/latest/server_admin/).

A field hidden on a form can still be submitted directly in a request. Therefore:

1. Allow only designed attribute names.
2. Check write permissions and values on the server.
3. Limit length, quantity, and data format appropriately.
4. Do not use self-declared data to grant privileges without verification.
5. Test requests that inject extra fields outside the UI.

Do not store large documents or unnecessary data in user attributes just because the form can submit them. Profile data can also flow through caches, logs, tokens, and synchronization systems; limiting scope from the outset makes operations easier to control.

## 7. Email verification: verifying a contact, not automatically verifying status

The OIDC claim `email_verified` indicates that the OP has taken steps to confirm control of the email address in the verification context. It does not by itself prove the user is an employee, authorized representative, or tenant member. See [OpenID Connect Core Standard Claims](https://openid.net/specs/openid-connect-core-1_0.html#StandardClaims).

Even if only corporate domains are allowed, you must still consider email control and business conditions. Entering an address with the right suffix does not prove ownership. A verified email also does not guarantee access to every resource of the organization.

### Prepare mail before enforcing verification

Check:

```text
SMTP configuration and sender details
Mail deliverability to target user domains
Public hostname and URLs in links
Expiration and link reuse behavior
Resending email, fixing mistyped email, and transaction recovery
Sending rate limits to prevent abuse
```

If mail fails, do not automatically mark the email as verified just to unblock the flow. Define a pending state and how the user can proceed without weakening requirements.

URLs sent in emails must point to the correct trusted hostname. Keycloak explains the risks if URLs are derived from headers controlled by untrusted parties. See [Keycloak hostname configuration](https://www.keycloak.org/server/hostname).

### Credential setup order may differ by version

Current Keycloak documentation states that when self-registration is combined with Verify email, by default the password is set after the user verifies their email; there is a legacy compatibility option to keep the password on the initial form. Therefore, do not use flow screenshots from older versions as proof of the current order. See [Clarification on verify email](https://www.keycloak.org/docs/latest/server_admin/).

When designing, also test abandoning registration and returning later. Do not let someone who enters another person's email retain a credential path that conflicts with the system's verification goals.

## 8. Username, email, and existing accounts

Choices such as using email as username, allowing login with email, or allowing duplicate emails must be decided based on the identity model, not merely form convenience.

A test case table should cover:

| Case | Question |
|---|---|
| Username already exists | What is the message and the transition path to login/recovery? |
| Email already exists | Can another account be created, and what are the linking consequences? |
| Email differing in case | Are uniqueness and lookup behavior consistent? |
| Email with aliases or special characters | Do not blindly normalize using rules specific to only some providers |
| User previously logged in via IdP | Does local registration create a duplicate or link incorrectly? |
| User changes email later | Do identity and permissions depend on a mutable field? |

Do not automatically strip dots, remove everything after a plus sign, or transform emails according to a single provider's rules across all domains. Doing so can merge addresses that the source system treats as distinct.

For account linking, do not treat a matching email claimed by an untrusted party as sufficient to link to an existing account. Proof of control via a supported linking workflow is required.

For resource permissions, prefer a stable identifier within the issuer/realm scope and the system's user model. Email is mutable contact information; it should not act as a switch allowing a user to claim someone else's permissions.

## 9. Preventing automated registration and resource abuse

A public form can be used to create junk accounts, squat on usernames, fill up the database, or send emails to numerous victims. The email verification path can also become a source of repeated outbound emails.

Do not equate login brute-force protection with controls across all registration traffic. Evaluate separately:

| Point | Type of control to consider |
|---|---|
| Registration form submission | Rate limiting and appropriate bot checks |
| Email resend requests | Limits by target and sender indicators |
| Profile data | Input size, count, and values |
| Incomplete accounts | Observability and backlog handling policy |
| IdP or API sources | Controls on the corresponding onboarding path |

Keycloak integrates reCAPTCHA in the registration flow according to version capabilities. If used, enable the appropriate execution in the flow that is actually bound and configure the keys/domains for the right environment. A UI displaying a challenge does not by itself prove the backend verified the result.

With reCAPTCHA, the provider requires verifying the response token on the server; tokens have usage and time limits. That is why you must test missing, expired, or reused responses, not just a user checking the box. See [Verifying the user's response](https://developers.google.com/recaptcha/docs/verify).

CAPTCHA does not prove membership and does not replace rate limiting. Meanwhile, IP-only limits can affect many legitimate users sharing NAT. Choose thresholds and handling paths based on target traffic, then test realistic scenarios.

## 10. Registration flow, required actions, and initial credentials

Distinguish three layers:

```text
Registration flow:
  onboarding and validation steps during registration

Required actions:
  tasks the user must complete according to configuration

Authorization at the application:
  which resources the user can access after onboarding
```

If modifying the registration flow, copy or version it according to the system's change process and verify the binding. Editing an unused flow will not affect the live form.

Password policy must be prepared before allowing password setup. If choosing passwordless, an appropriate enrollment design is needed rather than simply removing the password field from the theme.

If enforcing MFA for a group, decide when the user enrolls and when they must use that factor. Having a credential and having satisfied MFA during an authentication event are two different states.

### Terms and other confirmations

If users must accept product terms, configure the proper action or execution and verify the active flow. Adding a checkbox via a theme does not by itself prove the server recorded the action according to system requirements.

Do not collapse agreement to a legal document and business permissions into the same state. Accepting terms does not automatically grant an administrative role, tenant permissions, or access to sensitive data.

## 11. Design example for a multi-tenant learning platform

Suppose the platform has public materials, invitation-only courses, and a tenant administration area.

A policy model could be:

| Stage | Business state | Permissions |
|---|---|---|
| Request just created | Verification incomplete | Only continue onboarding per flow |
| Contact verified and credential set | Basic account | Own profile and area for new users |
| Valid invitation accepted | Member of specific tenant | Resources allowed by the invitation and policy |
| Administrative role granted | Sensitive account | Requires dedicated permissions and corresponding authentication requirements |

This is an illustrative application model, not four default states automatically provided just by enabling User Registration.

A form may let users enter an invitation code. The code must be validated for scope, target recipient, expiration, and reusability per design. Do not merely check that the string "has the right format" and then let the user pick a tenant from the request.

Tenant administration should not be a default role for new users. If a user creates a new tenant as a product feature, clearly ensure they only administer the tenant newly created by that workflow and cannot arbitrarily select an existing tenant.

## 12. Operating incomplete accounts and onboarding incidents

Registration can be abandoned at many points: email not received, link expired, device does not support the credential, or the browser loses the initial transaction.

Observe each outcome instead of only counting new users:

```text
Request started
Request rejected by data or bot control
Account/pending state created
Verification completed
Credential configured
Business onboarding completed
Account stalled, abandoned, or handled per policy
```

Do not bulk-delete users simply because they have not logged in recently without distinguishing accounts pending verification, pre-provisioned accounts, or users experiencing mail failures. A backlog cleanup policy needs clear targets, retention periods, and recovery options.

Useful metrics include completion rate, email delivery time, resend rate, count of unverified accounts, and anomalous spikes by source. Do not put passwords, verification tokens, OTP seeds, or excessive profile data into logs.

If temporarily closing self-registration during abuse, verify that other paths remain controlled and users mid-registration have a handling path. Turning off the switch does not automatically delete already created accounts or revoke already granted permissions.

## 13. Pre-launch testing matrix before opening registration

| Test case | What to prove |
|---|---|
| User Registration off | Self-registration path is properly handled at the server, not just link hidden |
| User Registration on | Only intended realm is open, correct flow is used |
| Valid new user | Completes required conditions before receiving desired permissions |
| Unverified email | Cannot use resources requiring a verified email |
| Email not received or link expired | Path exists to proceed without auto-marking verified |
| Reused link or wrong transaction | Does not produce unintended validity |
| Duplicate username/email | Outcome aligns with uniqueness and recovery model |
| Submitting extra sensitive attributes | Does not self-assign roles, tenant, or MFA exemption |
| Submitting overly long/excessive data | Appropriately bounded on the server |
| Default roles/groups | New user receives no permissions beyond baseline |
| Application APIs after registration | Enforce actual permissions, do not accept every user in the same realm |
| Missing or invalid bot/CAPTCHA | Check cannot be bypassed merely by dropping the widget |
| Account creation via IdP | Follows its own conditions regardless of self-registration toggle state |
| Another client in the same realm | Not granted access solely because account was just created on client A |
| Two tenants with similar profile fields | Cannot self-enter or hijack another tenant's membership |
| Multiple nodes and email service | URLs, flows, and outcomes are consistent across the deployment topology |

For permission test cases, test both UI and direct API requests within authorized testing scope. A hidden button does not prove the server rejects the corresponding operation.

Record the Keycloak version, realm configuration, flows, user profile, default roles/groups, and test data. During upgrades, re-test behaviors such as email verification/credential setup order and bot control integration.

## 14. Case study exercise

A platform enables User Registration on a shared realm. The form has a hidden `tenantId` field, and users receive a default group with report-reading permissions. The application only checks that the user is logged in. The team believes corporate email domains and CAPTCHA are enough to ensure only the right employees can enter the tenant.

Identify the flawed assumptions.

A sound answer is that a hidden field is still data a user can attempt to submit or tamper with. The default group immediately grants permissions to every user passing through the applicable path; being logged in does not replace checking membership and report permissions. An email domain entered on a form does not prove control, and even a verified email does not by itself prove tenant status. CAPTCHA is only an anti-automation layer, not an authorization mechanism.

You must narrow initial permissions, protect the data used to grant membership, and enforce authorization in the application/API. Then test requests that alter the tenant, unverified accounts, and accounts created via other paths. Enabling self-registration should be only one part of an onboarding workflow with explicit conditions.