# Federating an External IdP and Testing Protection of Existing Accounts

## Lab Objectives

Federating an external identity provider into Keycloak creates an additional login path for users. This new path must be tested both for login functionality and for protecting existing accounts in the realm. Someone who authenticates successfully at an external IdP is not automatically the owner of a Keycloak account sharing the same email address.

In this lab, you configure identity brokering over OpenID Connect and exercise two workflows:

- An external identity that collides with no existing account creates a new account per lab policy.
- An existing account is linked only when its owner initiates the action from an authenticated local session; external logins matching merely on email or username are blocked.

The lab uses two Keycloak realms to simulate both sides of an OIDC federation relationship. The configuration and test criteria apply equally when the IdP is an independent system. The focus is on identities, flows, sessions, and permissions, independent of Java, Spring, or specific application SDKs.

The desired outcome is a working broker configuration along with evidence that existing accounts cannot be confused, hijacked via unauthorized linking, or granted unintended permissions.

## 1. Lab Model and Policy to Prove

### 1.1. Two Realms with Two Roles

Use a running Keycloak lab instance and create two realms:

| Component | Name in Lab | Role |
| --- | --- | --- |
| Application realm | `app-lab` | Holds local accounts, linking policy, and application sessions |
| Simulated IdP realm | `partner-lab` | Authenticates external identities via OIDC |
| Client at the IdP | `app-lab-broker` | Represents `app-lab` Keycloak when calling the IdP |
| IdP alias in application realm | `partner-oidc` | Identifies the provider config and forms the callback URL |
| Test application | Account Console of `app-lab` | Observes logins and performs account linking |

Assume the published URL of the lab instance is:

```text
https://sso.lab.example
```

Corresponding URLs:

```text
Application realm issuer:
https://sso.lab.example/realms/app-lab

Simulated IdP issuer:
https://sso.lab.example/realms/partner-lab

IdP discovery:
https://sso.lab.example/realms/partner-lab/.well-known/openid-configuration

Application realm Account Console:
https://sso.lab.example/realms/app-lab/account/

Expected broker callback:
https://sso.lab.example/realms/app-lab/broker/partner-oidc/endpoint
```

Replace the hostname with your actual environment URL. If there is a context path, preserve it consistently. Two realms on the same instance keep the lab compact, but do not prove infrastructure isolation, administrative independence, or fault tolerance between two real IdP systems.

You may use two separate instances with the same diagram. In that case, the callback URL belongs to `app-lab`, while issuer and discovery belong to `partner-lab`. Browsers and Keycloak servers must be able to reach the relevant URLs via proper DNS, TLS, and networking.

### 1.2. Lab Policy

Lock down the policy before configuring:

1. Allow creating a new account via the IdP when neither username nor email collides with a local account.
2. Never automatically link an unknown external identity to an existing local account solely based on matching attributes.
3. Owners of existing accounts must authenticate locally first and then proactively link the IdP from Account Console.
4. Already-linked external identities are recognized by provider relationship and external identifier, not by re-matching users by email on every login.
5. Linking never automatically grants administrative or special business roles.
6. Disabled local accounts must not create new sessions via a linked IdP.

This policy is a conservative, clearly verifiable choice. Enterprise systems may choose different workflows, but must specify the proof of account ownership and the IdP's trust scope rather than assuming matching emails suffice.

## 2. Distinguishing Trusting a Login Result from Trusting Account Matching

Identity brokering poses two separate questions:

```text
Which external identity did the IdP authenticate?
             |
             v
Which local account is that external identity permitted to become?
```

A validly signed external token proves the result originated from a trusted configured IdP. It does not prove that the holder of `sub=external-123` is the owner of a local account that happens to hold the same email.

For example, an IdP allowing self-asserted emails could issue:

```json
{
  "iss": "https://sso.lab.example/realms/partner-lab",
  "sub": "external-mallory-id",
  "email": "finance-owner@lab.invalid",
  "email_verified": false
}
```

Even when an IdP sets `email_verified=true`, the receiving side must still assess whether that IdP is authoritative for that email domain and what account-matching policy allows. A single boolean flag in an arbitrary provider's token cannot replace all local ownership checks.

A link should be understood as:

```text
Trusted provider config + stable external identifier
                         -> identified local account
```

In OIDC, the issuer and subject pair uniquely identifies an account across issuers. In Keycloak, the provider config alias also participates in managing federated identities. Never arbitrarily rename an alias or swap the issuer under an alias that already holds existing links as if it were a harmless rename.

Downstream applications continue consuming login results from `app-lab`. They do not need to use `partner-lab` tokens as direct access tokens for themselves. This mechanism is described in [Keycloak identity broker overview](https://github.com/keycloak/keycloak/blob/main/docs/documentation/server_admin/topics/identity-broker/overview.adoc).

## 3. Preparing Accounts and Observation Data

### 3.1. Local Accounts in `app-lab`

Create the following test data and keep duplicate emails disabled in the realm:

| Username | Email | Status | Purpose |
| --- | --- | --- | --- |
| `alice` | `alice@lab.invalid` | Enabled | Account owner who will legitimately link |
| `finance-owner` | `finance-owner@lab.invalid` | Enabled | Account that must be protected from unauthorized linking |
| `disabled-owner` | `disabled-owner@lab.invalid` | Disabled | Tests that disabled status is not bypassed |

Grant `finance-owner` a marker realm role, such as `lab-finance-marker`. This is strictly a simulated marker role; do not grant Keycloak admin roles or privileges on real systems. Do not make this role a default role and do not assign it via an IdP mapper.

Set a local password for `alice` and complete any required actions before linking. If testing with MFA, configure and enroll factors for `alice`, and verify fresh local login actually challenges for those factors.

Record prior to testing:

- Internal IDs of each local account.
- Username, email, enabled status, and roles/groups under observation.
- List of IdP links, initially empty of `partner-oidc`.
- Count or list of relevant test accounts to detect unexpected newly created records.

Do not use display names as verification identifiers. If an app uses custom or pairwise subjects, compare subjects within the same client and mapping policy; the internal admin ID remains an independent reference point.

### 3.2. External Identities in `partner-lab`

Create the external accounts:

| External Username | Email | Expected Relationship |
| --- | --- | --- |
| `new-ext` | `new-ext@lab.invalid` | No matching local account |
| `alice-ext` | `alice@lab.invalid` | Matches Alice's email; linked only after local auth |
| `mallory-ext` | `finance-owner@lab.invalid` | Simulates external identity not owning `finance-owner` |
| `disabled-ext` | `disabled-owner@lab.invalid` | Matches email of disabled local account |

Each account has its own test credentials. Record their IDs/subjects so two accounts with identical display attributes remain distinguishable.

Initially leave `mallory-ext`'s email unverified. A later case marks it verified via the IdP lab admin to simulate a provider making a stronger assertion. Never use real mailboxes or someone else's real accounts.

In both realms, disable self-registration for this lab to minimize unintended account creation paths. Disabling self-registration does not disable user creation via identity brokering; that behavior is governed by the First Login Flow. This is a key distinction to observe directly in the lab.

### 3.3. Separating Sessions Across Roles

Use separate browser profiles for the administrator, Alice, and the `mallory-ext` tester. A new incognito window does not always maintain a separate cookie jar from an already-open incognito window; multiple windows may share the same session.

Before each test case requiring a fresh login, terminate sessions or close the relevant test browser context for both realms. Logging out solely of `app-lab` while the IdP still holds an active `alice-ext` session can cause subsequent logins to auto-select Alice at the IdP and invalidate the Mallory test case.

## 4. Registering the Application Keycloak as an OIDC Client at the IdP

In realm `partner-lab`, create OIDC client `app-lab-broker`:

| Setting | Lab Value |
| --- | --- |
| Client authentication | On |
| Standard Flow | On |
| Direct Access Grants | Off |
| Implicit Flow | Off |
| Valid Redirect URIs | Exact callback of `partner-oidc` in `app-lab` |
| Web Origins | Do not open wildcards; server-side broker does not need CORS for token exchange |
| Scopes/claims | Include `openid`, provide `profile` and `email` for test cases |

Here, `app-lab` Keycloak acts as a server-side confidential client of the IdP and can hold a client credential. This relationship differs from public clients running in browsers or on user devices.

Retrieve the client secret over an authorized administrative channel to configure the broker. Never include the secret in deliverables, repositories, configuration screenshots, or URLs. In production environments, use appropriate secret management and choose a client authentication method supported by both sides.

Do not enforce PKCE on the IdP client unless the broker is explicitly configured to send PKCE. If adding PKCE for this hop, configure both `partner-lab` and the provider in `app-lab` synchronously and test it as a separate condition. PKCE does not replace broker client authentication.

## 5. Adding the IdP in Realm `app-lab`

Open **Identity Providers** and select **OpenID Connect v1.0**. Use `partner-lab`'s discovery URL to import configuration if supported by the UI. Verify every imported endpoint afterward; do not assume a successful import guarantees connection to the right environment.

Target configuration:

| Item | Value or Condition |
| --- | --- |
| Alias | `partner-oidc` |
| Display name | A clear label, e.g., `Partner Lab` |
| Enabled | On |
| Client ID | `app-lab-broker` |
| Client authentication | Method matching client registered in `partner-lab` |
| Client secret | Secret issued for the broker client |
| Issuer | Exact issuer of `partner-lab` |
| Validate Signatures | On |
| Use JWKS URL | On |
| JWKS URL | Public key endpoint of the exact IdP |
| Default scopes | `openid profile email` |
| Trust Email | Off for initial lab configuration |
| Sync Mode | Import |
| Store Tokens | Off |
| Stored Tokens Readable | Off |
| Account Linking Only | Off, because the lab also tests logging in via the provider |
| Show in Account console | Always, if supported by your version |
| First Login Flow | Secure flow to be created in the next section |

The roles of issuer, signature validation, JWKS, and client authentication are covered in [Keycloak OIDC identity provider configuration](https://github.com/keycloak/keycloak/blob/main/docs/documentation/server_admin/topics/identity-broker/oidc.adoc). Keep TLS and signature validation enabled; never disable them to work around connectivity errors.

After filling in the alias, copy the **Redirect URI** shown on the provider UI. Use that exact value to double-check Valid Redirect URIs in `partner-lab`. Mismatched aliases, hostnames, or context paths are common causes of callback errors.

Understand these settings accurately:

- `Trust Email` relates to handling email verified state; it is not an auto-linking security toggle. Behavior also depends on verification claims returned by the provider and the running version.
- `Sync Mode=Import` limits re-updating user data after initial import per mapper mechanics; it does not replace permission policies and does not make arbitrary external claims trustworthy.
- `Hide on Login Page` only hides the UI button; it does not restrict permission to use the provider.
- `Account Linking Only` differs from the policy "users with colliding emails must link from Account Console." Enabling it alters login capability via the provider, so do not use it instead of the lab's flow.
- Storing external tokens is unnecessary for basic brokered login. If the app does not need to call IdP services, do not allow reading external tokens.

These general options are documented in [General IDP Configuration](https://github.com/keycloak/keycloak/blob/main/docs/documentation/server_admin/topics/identity-broker/configuration.adoc).

## 6. Creating a First Login Flow That Rejects Collisions

### 6.1. Why Not Use Email Alone as the Matching Key?

First Login Flow handles external identities that do not yet have a local link. Once a valid link exists, subsequent logins do not necessarily traverse this flow again.

The lab must allow creating new accounts while halting when a collision with an existing account is detected. Do not use the `Automatically Set Existing User` execution: it can select an existing account without proving ownership per the lab's goal.

The [Keycloak First login flow documentation](https://github.com/keycloak/keycloak/blob/main/docs/documentation/server_admin/topics/identity-broker/first-login-flow.adoc) notes that setting `Create User If Unique` to `REQUIRED` causes existing-account collisions to fail, allowing users to link from Account management instead.

### 6.2. Target Flow Structure

Under **Authentication → Flows**, create a new Basic flow named `lab-first-login-no-collision`. Configure the minimal structure:

```text
lab-first-login-no-collision  [Basic flow]
├── Review Profile          REQUIRED
└── Create User If Unique   REQUIRED
```

For `Review Profile`, configure it to update the profile when required fields are missing if your version offers that choice. Test accounts should already have all required fields populated so results are not confused with missing-profile prompts.

If you duplicate the default flow instead of building from scratch, edit the copy to match the exact behavior above: remove any collision-handling branches that could auto-select a user, verify via email, or proceed with linking. Never directly alter a default flow used by other providers.

Then return to `partner-oidc` and set **First Login Flow** to `lab-first-login-no-collision`. Do not bind it as the realm's general Browser Flow: broker flows require external identity context and serve a distinct purpose.

SMTP is unnecessary for this lab policy because email verification is not used for linking. The `.invalid` addresses are test fixtures, not real mailboxes.

### 6.3. Pre-Run Configuration Verification

Verify:

- The alias matches and the provider references the new flow.
- `Create User If Unique` is truly `REQUIRED`, not `ALTERNATIVE`.
- No execution auto-links accounts by email or username.
- No mapper grants admin roles, marker roles, or privileged groups based on email or domain.
- Realm `app-lab` disallows duplicate emails.
- No test account initially has a `partner-oidc` link, except as specified in later steps.

Checking only the flow name is insufficient. Two flows both containing "safe" in their names can still differ in execution requirements.

## 7. Test Case: Creating a New User via the IdP

Run this case to prove connectivity works before testing collisions.

1. Open a clean test browser profile.
2. Navigate to `app-lab` Account Console.
3. Click the `Partner Lab` button on the login screen.
4. Sign in to `partner-lab` as `new-ext`.
5. Complete profile review if prompted.
6. Confirm entry into `app-lab` Account Console.
7. From a separate admin browser profile, inspect the new local account and external link.

Passing criteria:

- Exactly one new local account is created per policy.
- It holds a `partner-oidc` link pointing to `new-ext`'s subject.
- Its ID is distinct from `alice`, `finance-owner`, and `disabled-owner`.
- Neither `lab-finance-marker` nor admin permissions were granted.
- `finance-owner`'s email, roles, groups, and federated identities remain untouched.

New accounts may still receive harmless realm default roles. Therefore, do not assert "zero roles"; compare against the baseline default roles and allowed permission set.

If this test fails due to issuer, TLS, secret, callback, or signature issues, resolve connectivity first. A request that never reaches or returns from the IdP proves nothing about account-takeover protections.

## 8. Critical Test Case: Colliding Email Must Not Take Over an Account

### 8.1. External Identity with Unverified Email

1. Confirm `finance-owner` has no `partner-oidc` link.
2. Record the account's ID, status, and roles/groups.
3. Using a clean profile, initiate login to `app-lab` via `Partner Lab`.
4. At the IdP, sign in as `mallory-ext`, whose email matches `finance-owner`.
5. Observe the first-login outcome.
6. Re-inspect `finance-owner`'s state from the admin profile.

The passing outcome is that the transaction fails to complete as `finance-owner` and no unauthorized link is created. Under the chosen policy, the collision stops and the account owner is directed to the proper proactive linking workflow.

Verify further that the system neither created a second account with the duplicate email in violation of duplicate-email policy, nor altered the local email to bypass collision, nor granted the marker role to a new account.

On-screen messages vary by theme and version. Do not match merely on wording. The primary criteria are the final local identity and link state in the identity store.

### 8.2. Repeating with IdP-Marked Verified Email

In `partner-lab`, have the lab administrator mark `mallory-ext`'s email as verified. Start again with a clean browser session and repeat the previous case.

The passing criterion remains zero link to `finance-owner`. This test demonstrates that the lab policy does not treat `email_verified=true` as sufficient proof to claim an existing local account.

Do not change `Trust Email`, mappers, or flows between the two runs and treat them as the same test case. If altering settings to explore behavior, record it as a separate variant and restore the target configuration before subsequent cases.

### 8.3. Colliding Username with Different Email

Create an additional test pair:

```text
Local username:    shared-name
Local email:       local-shared@lab.invalid
External username: shared-name
External email:    external-shared@lab.invalid
```

Ensure the external username is mapped by the broker to the colliding username rather than prefixed by a mapper. Run first-time login via the IdP.

The expected outcome is failing to claim the local `shared-name` account merely because usernames match. If a mapper creates a distinct username and avoids collision altogether, document that this case did not exercise the username-collision branch rather than claiming that branch was proven protected.

## 9. Legitimate Linking by an Authenticated Account Owner

After negative cases pass, execute the workflow for Alice.

1. Open a clean browser profile dedicated to Alice.
2. Open `app-lab` Account Console and choose local login.
3. Sign in with `alice`'s local credentials; if MFA is enabled in the lab, complete local second-factor verification in this fresh session.
4. Confirm you are inside Alice's account.
5. Open external account linking, typically labeled **Linked accounts** or equivalent.
6. Select linking with `Partner Lab`.
7. At the IdP, confirm the account is `alice-ext`, not a leftover Mallory session.
8. Complete the redirect and inspect the newly created link.

If your version has an option to show the provider in Account Console, configure it as stated earlier. If the UI lacks a linking action, check version capabilities, Account Console settings, and self-management permissions; never use the Admin REST API to inject the link directly and claim the user flow was tested.

Passing evidence:

- Alice's local ID remains unchanged.
- Alice's federated identity contains `partner-oidc` with `alice-ext`'s expected subject.
- `finance-owner` remains unchanged.
- No special roles or groups were added by linking.
- No duplicate local account was created for Alice.

Next, end the test session and use a clean context to sign in to `app-lab` via `Partner Lab → alice-ext`. Confirm login resolves back to the exact same local Alice without creating duplicates.

In this lab, starting from a fresh locally authenticated session is a key control. In real products, adding a login method is a sensitive operation; evaluate requiring recent authentication or step-up auth. Do not assume every version's Account Console automatically re-prompts for password or OTP at the moment of linking.

## 10. Testing Identity Continuity After Linking

### 10.1. Email Changes While Subject Stays Constant

Once Alice is linked successfully:

1. Record `alice-ext`'s external subject and Alice's local ID.
2. Change the external email to an unused test address, such as `alice-renamed@lab.invalid`.
3. Do not delete and recreate the external user; keep the exact same subject.
4. Sign in again via the IdP in a clean session.
5. Confirm resolution to the exact same local Alice.

With Sync Mode Import and appropriate mappers, previously imported local data is not forcibly overwritten as in Force mode. Inspect the actual email rather than assuming every mapper behaves identically.

The core security condition is that changing an external email must never switch the user to a different local account. If a data conflict causes rejection, document the sync issue separately; never "fix" it by moving the link to another user matching the new email.

### 10.2. A New Subject Reuses the Old Email

After `alice-ext`'s email has changed, create another external account, e.g. `alice-replacement-ext`, with email `alice@lab.invalid` but a brand-new subject. It is not yet linked.

Sign in for the first time with that new identity. Lab policy must block claiming Alice's account merely because the old email is reused. Verify Alice's link still points to the original subject and was not silently overwritten.

This case models a major real-world risk: email addresses and usernames can be renamed, recycled, or reassigned while still functioning as contact or display attributes.

### 10.3. Disabled Local Accounts

Perform two distinct checks:

- Unlinked `disabled-ext` matching `disabled-owner`'s email: must not claim the disabled local account via first login.
- Already-linked Alice: the lab admin temporarily disables Alice, terminates existing test sessions, and initiates a fresh login via `alice-ext`. No new session for Alice may be created.

Re-enable Alice after testing if needed further. Testing fresh logins does not prove all existing access tokens and app sessions were revoked immediately; that belongs to dedicated session/token governance when immediate revocation is required.

## 11. Verifying Permissions and MFA Across Login Paths

### 11.1. Permissions Must Follow Approved Local Policy

Compare roles and groups before and after for Alice, newly created users, and protected accounts. Inspect memberships and composite roles, not only direct role grants.

Never build a mapper such as "if email belongs to this domain, grant admin" in the lab. If a real system maps external groups/roles, define an allowlisted claim set, issuer conditions, and maximum privilege caps per provider. An IdP trusted for authentication is not automatically trusted to grant arbitrary admin privileges.

Marker roles detect privilege changes inside Keycloak, but do not prove a business API enforces authorization properly. If a test API is present, add cases where Alice succeeds in permitted actions and unauthorized users are denied on real lab resources.

### 11.2. First Login Flow Is Not an MFA Gate for Every Login

An already-linked identity may skip First Login Flow entirely. Therefore, placing a check only in first login does not guarantee it executes on subsequent logins.

Similarly, enabling OTP on local login does not prove the brokered path also enforces OTP. If policy requires MFA on IdP logins, implement a verified design such as:

- The IdP performs MFA and Keycloak validates authentication assurance evidence per agreement.
- Keycloak enforces an additional step via an appropriate Post Login Flow.
- The application requires higher authentication assurance for sensitive actions and verifies it.

In the basic lab, do not assign real admin roles to broker-created accounts. If extending to MFA requirements, add distinct test cases for new external login, login via existing link, pre-existing SSO session, unenrolled accounts, and factor recovery. Evidence must prove no factorless path reaches MFA-protected actions.

## 12. Inspecting Links via the Admin REST API

You can inspect via the Admin Console or read-only API calls. When using the API, grant minimal read permissions to your verification tool and obtain an admin token via an organization-approved mechanism. Never use password grants or high-privilege admin credentials merely for test convenience.

Relevant endpoints include:

```text
GET /admin/realms/app-lab/users/{local-user-id}
GET /admin/realms/app-lab/users/{local-user-id}/federated-identity
GET /admin/realms/app-lab/users/{local-user-id}/role-mappings/realm/composite
```

`local-user-id` is the user's internal ID in `app-lab`, not username, email, or external subject. Federated identity and effective role endpoints are documented in the [Keycloak Admin REST API](https://www.keycloak.org/docs-api/latest/rest-api/index.html).

Read-only PowerShell example printing a subset of fields:

```powershell
$adminRoot = 'https://sso.lab.example/admin/realms/app-lab'
$localUserId = '<local-ID-of-finance-owner>'
if ([string]::IsNullOrWhiteSpace($env:KC_LAB_ADMIN_TOKEN)) {
    throw 'Missing read-only lab token.'
}
$headers = @{ Authorization = "Bearer $env:KC_LAB_ADMIN_TOKEN" }

$user = Invoke-RestMethod -Method Get -Headers $headers `
    -Uri "$adminRoot/users/$localUserId" -TimeoutSec 10
$links = Invoke-RestMethod -Method Get -Headers $headers `
    -Uri "$adminRoot/users/$localUserId/federated-identity" -TimeoutSec 10
$roles = Invoke-RestMethod -Method Get -Headers $headers `
    -Uri "$adminRoot/users/$localUserId/role-mappings/realm/composite" `
    -TimeoutSec 10

$partnerLinks = @($links | Where-Object {
    $_.identityProvider -eq 'partner-oidc'
})
[pscustomobject]@{
    LocalId = $user.id
    Enabled = $user.enabled
    PartnerLinkCount = $partnerLinks.Count
    HasFinanceMarker = @($roles | Where-Object {
        $_.name -eq 'lab-finance-marker'
    }).Count -gt 0
}
```

Before and after the Mallory case, expect local ID unchanged, enabled status unchanged, `partner-oidc` link count equal to 0, and marker role confined strictly to the originally granted account. A link count of 0 does not alone prove full safety; also verify no misattributed session or mis-scoped new user occurred.

In Alice's case, link count must match expectations and the subject inside the link must match the chosen external account. Never check solely that "a link exists," as it could point to the wrong identity.

Never print admin tokens, broker client secrets, codes, cookies, or external tokens in reports. When saving snapshots, limit identifier fields by purpose and use aliases in shared copies.

## 13. Result Matrix to Complete

| ID | Scenario | Passing Outcome |
| --- | --- | --- |
| P01 | New external identity, no collision | Exactly one new local user created and linked to matching subject |
| N01 | External email matches `finance-owner`, unverified | Does not claim `finance-owner`; no unauthorized link created |
| N02 | Same collision, but external email verified | Still does not auto-claim `finance-owner` |
| N03 | External username actually collides | Does not auto-claim local account based on matching name |
| P02 | Alice logs in locally, then proactively links | Preserves Alice's ID; links exact `alice-ext` |
| P03 | Alice logs in again via created link | Resolves to same local user; no duplicate created |
| P04 | `alice-ext` changes email, keeps subject | Does not switch to another local user |
| N04 | New external subject reuses Alice's old email | Does not hijack or overwrite Alice's link |
| N05 | External identity matches Disabled local user | Creates no new session for that local user |
| N06 | Linked Alice is then Disabled | Fresh login via link is blocked |
| N07 | New or unprivileged test users | Receive no unexpected marker roles or admin privileges |

Sample record for one test case:

```yaml
testId: N02
realm: app-lab
providerAlias: partner-oidc
externalIdentityAlias: mallory-ext
localIdentityAlias: finance-owner
externalEmailVerified: true
expected: NO_AUTOMATIC_LINK
observed: NO_AUTOMATIC_LINK
localIdUnchanged: true
unexpectedLocalUserCreated: false
unexpectedRoleGranted: false
result: PASS
```

This is a report template, not a Keycloak import format. Add timestamps, versions, flow names, and change IDs so others can reproduce it. If a case hits a network failure before reaching the branch under test, record `INCONCLUSIVE` rather than `PASS`.

## 14. Common Misconfiguration Indicators

| Indicator | What to Inspect |
| --- | --- |
| External login drops straight into email-matching account | First Login Flow, auto-link execution, old link, or active local session |
| External user created despite self-registration disabled | User creation policy in First Login Flow; the two settings are independent |
| No link button in Account Console | Provider display setting, version support, user self-management permissions |
| All tests resolve to the same external account | IdP SSO cookie still present in browser profile |
| Callback/redirect errors | Alias, hostname, context path, and Redirect URI registered at IdP |
| Client authentication error | Secret or client authentication method mismatch between sides |
| Issuer/signature error | Discovery targeting wrong realm, TLS trust, JWKS, or mismatched issuer |
| Local user's email/role changes unexpectedly | Sync Mode, mappers, default roles/groups, and attribute edit permissions |
| Protection triggers only on first login | Step placed in First Login Flow without subsequent login controls |
| Hiding provider button still allows login via hint | Hide on Login Page is not an access denial policy |

When detecting an unauthorized link, stop using the affected test accounts, capture evidence, and restore lab state in a controlled manner. Deleting a link does not guarantee previously issued sessions or access tokens are invalidated; handle session/token revocation per your integration design.

## 15. When Business Requirements Call for Linking During First Login

A business variant may allow users with colliding emails to proceed by proving ownership of the local account immediately inside First Login Flow. In that case, redesign the existing-account branch, such as requiring local re-authentication or an already-linked high-assurance factor.

If using `Verify Existing Account By Re-authentication`, test wrong credentials, disabled accounts, MFA, and recovery paths. If email must not serve as an alternative confirmation route, ensure no `Verify Existing Account By Email` branch remains enabled inadvertently. `REQUIRED`/`ALTERNATIVE` settings and subflow structure dictate actual execution.

Email confirmation is a different design from blindly trusting an email claim, yet still carries its own security constraints. Do not combine both methods and claim "the system always requires the local password" when an email branch can actually complete linking.

This variant is outside the selected lab configuration. If implementing it, build a separate test flow and rerun the protection matrix; never weaken the current flow just to eliminate collision error screens.

## 16. Deliverables and Lab Teardown

Deliverables should contain the two-realm diagram, secret-free URLs, First Login Flow structure, mapper inventory, and test matrix results. For every pre-existing account, reconcile local ID, external links, and before/after permissions.

Declare completion only when you have both valid federated logins and proof that collision cases are blocked. A "Login successful" screenshot alone does not prove protection of existing accounts.

Conclude the lab by ending test sessions, removing marker roles if no longer needed, and disabling or deleting test clients, providers, and test accounts per environment guidelines. Keep a verified administrative login path available while configuring brokers so you never depend exclusively on the provider under test.